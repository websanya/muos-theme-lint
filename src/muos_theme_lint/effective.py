"""Evaluate scheme overlays using the Supernova frontend's file and key order."""

from __future__ import annotations

import configparser
import math
import re
from pathlib import Path
from typing import Any

from .frontend_fields import FIELDS
from .models import Finding, LintReport

_PREFIXES = {
    "navigation": "nav_", "keyboard": "osk_", "notification": "msg_", "charging": "charger_", "date": "datetime_",
}
_METADATA = {"$schema", "name", "version", "author", "description", "metadata"}
_DIMENSION = re.compile(r"^\d+x\d+$")
_AMBIGUOUS = object()
_HEX = re.compile(r"^(?:#0[xX]|#|0[xX])?([0-9a-fA-F]{1,8})$")
_MODULE_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")

REGISTERED_RESOLUTIONS = (
    "640x480", "720x480", "720x576", "720x720", "1024x768", "1280x720", "1920x1080", "1366x768",
    "320x240", "480x320",
)


def _flatten(node: dict[str, Any], prefix: str = "", depth: int = 0) -> list[tuple[str, int, Any]]:
    result = []
    for key, value in node.items():
        name = f"{prefix}_{key}" if prefix else key
        if isinstance(value, dict):
            result.extend(_flatten(value, name, depth + 1))
        else:
            result.append((name, depth, value))
    return result


def _prefix(section: str, key: str) -> str:
    name = key.lower()
    prefix = _PREFIXES.get(section, section + "_")
    return name[len(prefix):] if name.startswith(prefix) and len(name) > len(prefix) else name


def _scheme_values(scheme: object, path: str, report: LintReport) -> dict[tuple[str, str], Any]:
    """Resolve recognized leaves with the same exact-key and shallow-path priority as frontend."""
    result: dict[tuple[str, str], Any] = {}
    if not isinstance(scheme, dict):
        report.add(Finding("warning", "JSON_UNCHECKED", "scheme must be an object", path))
        return result
    if len(scheme) > 64:
        report.add(Finding("warning", "JSON_UNCHECKED", "more than 64 scheme sections exceed frontend limits", path))
        return result
    for section, group in scheme.items():
        if section not in FIELDS or not isinstance(group, dict):
            report.add(Finding("warning", "JSON_UNCHECKED", f"unknown or invalid scheme section {section!r}", path))
            continue
        try:
            leaves = _flatten(group)
        except RecursionError:
            report.add(Finding("warning", "JSON_UNCHECKED", f"scheme section [{section}] is too deeply nested", path))
            continue
        try:
            exceeds_limits = len(leaves) > 512 or any(len(name.encode("utf-8")) >= 80 for name, _, _ in leaves)
        except UnicodeEncodeError:
            exceeds_limits = True
        if exceeds_limits:
            report.add(Finding(
                "warning", "JSON_UNCHECKED", f"scheme section [{section}] exceeds frontend limits", path
            ))
            continue
        consumed: set[int] = set()
        for key in FIELDS[section]:
            exact = [i for i, (name, depth, _) in enumerate(leaves) if name == key and depth == 0]
            matches = [i for i, (name, _, _) in enumerate(leaves) if name == _prefix(section, key)]
            consumed.update(exact + matches)
            if exact:
                selected = exact[0]
            elif matches:
                shallowest = min(leaves[i][1] for i in matches)
                best = [i for i in matches if leaves[i][1] == shallowest]
                if len(best) != 1:
                    report.add(Finding("warning", "JSON_AMBIGUOUS", f"ambiguous [{section}] {key}", path))
                    result[section, key] = _AMBIGUOUS
                    continue
                selected = best[0]
            else:
                continue
            result[section, key] = leaves[selected][2]
        if len(consumed) != len(leaves):
            report.add(Finding("warning", "JSON_UNCHECKED", f"unknown settings in [{section}]", path))
    return result


def has_scheme_settings(doc: dict[str, Any]) -> bool:
    if isinstance(doc.get("scheme"), dict) and doc["scheme"]:
        return True
    modules = doc.get("modules", {})
    return isinstance(modules, dict) and any(
        isinstance(module, dict) and isinstance(module.get("scheme"), dict) and bool(module["scheme"])
        for module in modules.values()
    )


def inspect_document(doc: dict[str, Any], path: str, report: LintReport) -> None:
    """Flag malformed scheme structure and unknown keys without mutating the document."""
    for key, value in doc.items():
        if key == "scheme":
            _scheme_values(value, path, report)
        elif key == "modules":
            if not isinstance(value, dict):
                report.add(Finding("warning", "JSON_UNCHECKED", "modules must be an object", path))
                continue
            for name, module in value.items():
                if not _MODULE_NAME.fullmatch(name):
                    report.add(Finding("warning", "JSON_UNCHECKED", f"invalid module name {name!r}", path))
                    continue
                if not isinstance(module, dict):
                    report.add(Finding("warning", "JSON_UNCHECKED", f"module {name!r} must be an object", path))
                    continue
                for part, content in module.items():
                    if part == "scheme":
                        _scheme_values(content, path, report)
                    elif part not in {"layout", "styles"}:
                        report.add(Finding("warning", "JSON_UNCHECKED", f"unknown module field {part!r}", path))
        elif key not in _METADATA:
            report.add(Finding("warning", "JSON_UNCHECKED", f"unknown document field {key!r}", path))


def _scalar(section: str, key: str, value: Any, source: str, report: LintReport) -> str | None:
    kind = FIELDS[section][key]
    if kind == "str":
        if isinstance(value, str):
            return value
    elif kind == "hex":
        if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 0xFFFFFFFF:
            return f"{value & 0xFFFFFF:06X}"
        if isinstance(value, str):
            match = _HEX.fullmatch(value.strip())
            if match:
                digits = match.group(1)
                if len(digits) != 6:
                    report.add(Finding(
                        "warning", "JSON_HEX_LENGTH",
                        f"hex digits for [{section}] {key} have length {len(digits)} after stripping "
                        f"optional '#'/'0x' prefix; expected 6",
                        source,
                    ))
                return f"{int(digits, 16) & 0xFFFFFF:06X}"
    elif kind in {"int", "uint"}:
        number = None
        if isinstance(value, int) and not isinstance(value, bool):
            number = value
        elif isinstance(value, str) and re.fullmatch(r"[+-]?[0-9]+", value.strip()):
            digits = value.strip().lstrip("+-").lstrip("0")
            if len(digits) <= 5:
                number = int(digits or "0")
                if value.strip().startswith("-"):
                    number = -number
        bounds = (-32768, 32767) if kind == "int" else (0, 65535)
        if number is not None and bounds[0] <= number <= bounds[1]:
            return str(number)
    elif kind == "float" and not isinstance(value, bool):
        if isinstance(value, float) and math.isfinite(value):
            return str(value)
        if isinstance(value, int) and abs(value) <= 10**308:
            return str(value)
    report.add(Finding("error", "JSON_VALUE", f"invalid value for [{section}] {key}", source))
    return None


def _document_values(doc: dict[str, Any], module: str, path: str) -> dict[tuple[str, str], Any]:
    # Structure and ambiguities were reported during discovery.
    ignored = LintReport(theme_dir="")
    values: dict[tuple[str, str], Any] = {}
    if "scheme" in doc:
        values.update(_scheme_values(doc["scheme"], path, ignored))
    modules = doc.get("modules", {})
    if isinstance(modules, dict):
        part = modules.get(module)
        if isinstance(part, dict) and "scheme" in part:
            values.update(_scheme_values(part["scheme"], path, ignored))
    return values


def check_effective(
    theme: Path,
    ini_files: list[Path],
    documents: dict[Path, dict[str, Any]],
    ini_contents: dict[Path, dict[tuple[str, str], str]],
    report: LintReport,
) -> set[Path]:
    from .rules import (
        _check_alpha_values,
        _check_contrast,
        _check_counter_separator,
        _check_explore_grid_blank,
        _check_grid_navigation,
        _relative,
    )

    ini = {path: ini_contents.get(path, {}) for path in ini_files}
    modules = {"", "muxplore"}
    alt_dir = theme / "alternate"
    for path in list(ini) + list(documents):
        if path.parent.name == "scheme" and path.stem.lower() not in {"global", "default"}:
            modules.add(path.stem)

    # Registered resolution directories directly under the theme base; unregistered WxH
    # directories are reported once and skipped, and dimension directories that exist only
    # under alternate/<name>/ are never evaluated on their own.
    base_dims: set[str] = set()
    try:
        base_children = sorted(theme.iterdir())
    except OSError:
        base_children = []
    for child in base_children:
        if not child.is_dir() or child.is_symlink():
            continue
        if not _DIMENSION.fullmatch(child.name):
            continue
        if child.name in REGISTERED_RESOLUTIONS:
            base_dims.add(child.name)
        else:
            report.add(Finding(
                "warning", "UNKNOWN_RESOLUTION_DIR",
                f"resolution directory {child.name!r} is not a registered muOS resolution; skipped",
                _relative(child, theme),
            ))
    dimensions: set[str] = base_dims if base_dims else {""}

    alternates = {""}
    for path in list(ini) + list(documents):
        try:
            parts = path.relative_to(alt_dir).parts
        except ValueError:
            continue
        name = path.stem if len(parts) == 1 else parts[0]
        is_splash_json = (
            len(parts) == 1
            and path.suffix.lower() == ".json"
            and name.lower().endswith(("_bootlogo", "_reboot", "_shutdown", "_charge", "_load", "_reset"))
        )
        if not is_splash_json:
            alternates.add(name)

    if alt_dir.is_dir() and not alt_dir.is_symlink():
        for archive in sorted(alt_dir.glob("*.muxalt")):
            report.add(Finding(
                "warning", "ARCHIVE_UNCHECKED", "packaged alternative contents are not checked",
                _relative(archive, theme),
            ))
    for doc in documents.values():
        module_data = doc.get("modules")
        if isinstance(module_data, dict):
            modules.update(
                name for name in module_data if isinstance(name, str) and _MODULE_NAME.fullmatch(name)
            )

    reported: set[tuple[str, str, str]] = set()
    applied_ini: set[Path] = set()
    document_cache: dict[tuple[Path, str], dict[tuple[str, str], Any]] = {}

    def emit(findings: LintReport, context: str) -> None:
        for finding in findings.errors + findings.warnings:
            identity = (finding.code, finding.message, finding.path)
            if identity not in reported:
                reported.add(identity)
                path = finding.path
                if not path or path == "effective scheme":
                    path = context
                report.add(Finding(finding.severity, finding.code, f"{finding.message} ({context})", path))

    def select_ini(base: Path, dim: str, name: str) -> Path | None:
        for directory in (base / dim / "scheme", base / "scheme") if dim else (base / "scheme",):
            matches = [path for path in ini if path.parent == directory and path.name.lower() == f"{name.lower()}.ini"]
            if len(matches) > 1:
                warning = LintReport(theme_dir="")
                warning.add(Finding(
                    "warning", "INI_AMBIGUOUS", f"multiple case variants of {name}.ini", _relative(directory, theme)
                ))
                emit(warning, "scheme selection")
                return None
            if matches:
                return matches[0]
        return None

    def selected_json(base: Path, dim: str) -> Path | None:
        resolved = base / dim / "theme.json" if dim else base / "theme.json"
        if resolved.exists() or resolved.is_symlink():
            return resolved if resolved in documents else None
        root_json = base / "theme.json"
        return root_json if root_json in documents else None

    def evaluate(dim: str, alternate: str, module: str) -> None:
        defaults = {
            ("grid", "NAVIGATION_TYPE"): "2", ("grid", "ROW_COUNT"): "0", ("grid", "COLUMN_COUNT"): "0",
            ("grid", "CELL_DEFAULT_TEXT_ALPHA"): "255", ("grid", "CELL_FOCUS_TEXT_ALPHA"): "255",
            ("grid", "CELL_FOCUS_TEXT"): "100808", ("grid", "CELL_FOCUS_BACKGROUND"): "F7E318",
            ("list", "LIST_FOCUS_TEXT"): "100808", ("list", "LIST_FOCUS_BACKGROUND"): "F7E318",
            ("background", "BACKGROUND"): "000000",
            ("grid", "CELL_FOCUS_BACKGROUND_ALPHA"): "255",
            ("list", "LIST_FOCUS_BACKGROUND_ALPHA"): "255",
            ("grid", "CURRENT_ITEM_LABEL_TEXT_ALPHA"): "0",
        }
        state: dict[tuple[str, str], str] = dict(defaults)
        sources: dict[tuple[str, str], str] = {key: "frontend defaults" for key in defaults}
        context = f"resolution={dim or 'root'}, alternate={alternate or 'none'}, module={module or 'default'}"

        def section_rel(section: str) -> str:
            distinct = {
                sources[key] for key in state
                if key[0] == section and sources.get(key, "frontend defaults") != "frontend defaults"
            }
            if len(distinct) == 1:
                return next(iter(distinct))
            return "effective scheme"

        def apply_ini(path: Path | None) -> None:
            if path is not None:
                applied_ini.add(path)
                shown = _relative(path, theme)
                for key, value in ini[path].items():
                    state[key] = value
                    sources[key] = shown

        def apply_json(path: Path | None) -> None:
            if path is None:
                return
            local = LintReport(theme_dir="")
            cache_key = (path, module)
            if cache_key not in document_cache:
                document_cache[cache_key] = _document_values(documents[path], module, _relative(path, theme))
            values = document_cache[cache_key]
            for (section, key), value in values.items():
                if value is _AMBIGUOUS:
                    state.pop((section, key), None)
                    sources.pop((section, key), None)
                    continue
                normalized = _scalar(section, key, value, _relative(path, theme), local)
                if normalized is not None:
                    state[section, key] = normalized
                    sources[section, key] = _relative(path, theme)
                else:
                    state.pop((section, key), None)
                    sources.pop((section, key), None)
            emit(local, context)

        def apply_base(base: Path) -> bool:
            loaded = False
            for name in ("global", "default", module):
                if name:
                    selected = select_ini(base, dim, name)
                    if selected is not None:
                        loaded = True
                        apply_ini(selected)
            selected = selected_json(base, dim)
            if selected is not None:
                loaded = True
                apply_json(selected)
            return loaded

        loaded_base = apply_base(theme)
        if alternate and loaded_base:
            alt_ini = next(
                (p for p in ini if p.parent == alt_dir and p.stem.lower() == alternate.lower()), None
            )
            apply_ini(alt_ini)
            apply_json(alt_dir / f"{alternate}.json" if alt_dir / f"{alternate}.json" in documents else None)
            apply_base(alt_dir / alternate)
        if alternate and not loaded_base:
            local = LintReport(theme_dir="")
            local.add(Finding("warning", "JSON_UNCHECKED", "alternative has no loaded base scheme", alternate))
            emit(local, context)
        sections: dict[str, dict[str, str]] = {}
        for (section, key), value in state.items():
            sections.setdefault(section, {})[key] = value
        local = LintReport(theme_dir="")
        for name in sorted(sections):
            _check_alpha_values(sections[name], section_rel(name), local)
        parser = configparser.ConfigParser(interpolation=None)
        parser.optionxform = str
        parser.read_dict(sections)
        if "grid" in parser:
            _check_grid_navigation(parser["grid"], section_rel("grid"), local)
            if module == "muxplore":
                alt_path = alt_dir / alternate if alternate else theme
                alt_has_grid = bool(list(alt_path.glob("catalogue/Folder/grid/default.*"))
                                    or list(alt_path.glob("Folder/grid/default.*")))
                if not alt_has_grid:
                    _check_explore_grid_blank(sections["grid"], theme, section_rel("grid"), local)
        for name in parser.sections():
            _check_counter_separator(parser[name], section_rel(name), local)
        for name in ("list", "grid"):
            if name not in parser:
                continue
            if name == "grid":
                text_alpha = state.get(("grid", "CELL_FOCUS_TEXT_ALPHA"))
                bg_alpha = state.get(("grid", "CELL_FOCUS_BACKGROUND_ALPHA"))
            else:
                text_alpha = state.get(("list", "LIST_FOCUS_TEXT_ALPHA"))
                bg_alpha = state.get(("list", "LIST_FOCUS_BACKGROUND_ALPHA"))
            _check_contrast(
                parser[name],
                name,
                section_rel(name),
                local,
                effective_bg=state.get(("background", "BACKGROUND")),
                text_alpha=text_alpha,
                bg_alpha=bg_alpha,
            )
        emit(local, context)

    if len(dimensions) * len(alternates) * len(modules) > 4096:
        report.add(Finding("warning", "JSON_UNCHECKED", "too many effective scheme combinations", ""))
        return set()
    for dim in sorted(dimensions):
        for alternate in sorted(alternates):
            for module in sorted(modules):
                evaluate(dim, alternate, module)
    return applied_ini
