"""Generic muOS theme validator.

Validates the theme directory layout, metadata files, active-scheme pointer,
INI and JSON scheme files (parse errors, INI spelling and colour traps,
alpha bounds, grid navigation bug, WCAG focus contrast, blank
explore-grid glyphs) and runs :mod:`muos_theme_lint.plutosvg` over every
``*.svg``.

Scheme INI files are read with :mod:`configparser` (no interpolation,
case-sensitive keys). Known key aliases are documented per check; when an
alias is absent the check is skipped rather than guessed.
"""

from __future__ import annotations

import configparser
import json
import os
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from . import plutosvg
from .frontend_fields import FIELDS
from .models import Finding, LintReport

SCHEME_SUFFIXES = (".ini",)
_MAX_INI_BYTES = 1 * 1024 * 1024

METADATA_FILES = ("name.txt", "version.txt", "credits.txt")

SPLASH_ROLES = ("bootlogo", "reboot", "shutdown", "charge", "load", "reset")

KNOWN_MUOS_VERSION_PREFIXES = (
    "2612_SUPERNOVA", "2612.0_SUPERNOVA", "2606.0_ANDROMEDA",
    "2601.2_MIDNIGHT_JACARANDA", "2601.1_FUNKY_JACARANDA", "2601.0_JACARANDA",
    "2508.4_LOOSE_GOOSE", "2508.3_GOLDEN_GOOSE", "2508.2_SILLY_GOOSE",
    "2508.1_CANADA_GOOSE", "2508.0_GOOSE", "Edge",
)

_LEGACY_IGNORED_KEYS = {
    "font": frozenset({
        "FONT_HEADER_TEXT_PAD_TOP", "FONT_HEADER_TEXT_PAD_BOTTOM",
        "FONT_FOOTER_TEXT_PAD_TOP", "FONT_FOOTER_TEXT_PAD_BOTTOM",
    }),
    "dialogue": frozenset({"DIALOGUE_RADIUS_BUTTON"}),
    "counter": frozenset({"COUNTER_ENABLED"}),
}

# [grid] NAVIGATION_TYPE=4 is list-style navigation; it breaks on grids
# that only have one row or one column to move through.
UK_EXACT_COLOR_KEYS = frozenset({"RECOLOUR", "ROLL_BORDER_COLOUR", "COUNTER_BORDER_COLOUR"})

_FOCUS_KEY_ALIASES = (
    "LIST_FOCUS_TEXT",
    "CELL_FOCUS_TEXT",
    "FOCUS_COLOR",
    "FOCUS_COLOUR",
    "FOCUS_FOREGROUND_COLOR",
    "FOCUS_FOREGROUND_COLOUR",
    "FOCUS_FONT_COLOR",
    "FOCUS_FONT_COLOUR",
    "FOREGROUND_COLOR",
    "FOREGROUND_COLOUR",
)
_BG_KEY_ALIASES = (
    "LIST_FOCUS_BACKGROUND",
    "CELL_FOCUS_BACKGROUND",
    "BACKGROUND_COLOR",
    "BACKGROUND_COLOUR",
    "BG_COLOR",
    "BG_COLOUR",
    "BACKGROUND",
)

_ROWS_ALIASES = ("ROWS", "ROW_COUNT", "GRID_ROWS", "ROWCOUNT")
_COLUMNS_ALIASES = ("COLUMNS", "COLS", "COLUMN_COUNT", "COLUMNS_COUNT", "GRID_COLUMNS", "GRID_COLS")

_HEX6_RE = re.compile(r"^[0-9A-Fa-f]{6}$")
_RES_DIR_RE = re.compile(r"^\d+x\d+$")

_TRUTHY = {"1", "true", "yes", "on"}
_FALSY = {"0", "false", "no", "off"}


# -- colour helpers ---------------------------------------------------------------


def parse_hex_color(value: str) -> tuple[int, int, int] | None:
    """Parse ``RRGGBB`` (or ``#RRGGBB`` / ``RGB``) into an 8-bit-per-channel tuple."""
    text = value.strip()
    digits = text[1:] if text.startswith("#") else text
    if len(digits) == 6 and all(c in "0123456789abcdefABCDEF" for c in digits):
        return (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))
    if len(digits) == 3 and all(c in "0123456789abcdefABCDEF" for c in digits):
        return (int(digits[0] * 2, 16), int(digits[1] * 2, 16), int(digits[2] * 2, 16))
    return None


def _luminance(rgb: tuple[int, int, int]) -> float:
    def channel(value: int) -> float:
        scaled = value / 255.0
        return scaled / 12.92 if scaled <= 0.04045 else ((scaled + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(value) for value in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(
    color_a: str | tuple[int, int, int],
    color_b: str | tuple[int, int, int],
) -> float:
    """WCAG 2.x contrast ratio between two RGB tuples or hex strings (1.0 .. 21.0)."""
    rgb_a = parse_hex_color(color_a) if isinstance(color_a, str) else color_a
    rgb_b = parse_hex_color(color_b) if isinstance(color_b, str) else color_b
    if rgb_a is None or rgb_b is None:
        raise ValueError(f"invalid hex color: {color_a!r}, {color_b!r}")
    lum_a = _luminance(rgb_a)
    lum_b = _luminance(rgb_b)
    lighter, darker = max(lum_a, lum_b), min(lum_a, lum_b)
    return (lighter + 0.05) / (darker + 0.05)


# -- INI helpers ------------------------------------------------------------------


def _section_items(section: configparser.SectionProxy) -> dict[str, str]:
    return {key.upper(): value for key, value in section.items()}


def _first_present(items: dict[str, str], aliases: Iterable[str]) -> tuple[str, str] | None:
    for alias in aliases:
        if alias in items:
            return alias, items[alias]
    return None


_NON_COLOR_BACKGROUND_KEYS = frozenset({
    "ANIMATED_BACKGROUND",
    "RANDOM_BACKGROUND",
    "STATIC_BACKGROUND",
})


def _is_color_key(key: str) -> bool:
    upper = key.upper()
    if upper in _NON_COLOR_BACKGROUND_KEYS:
        return False
    if upper.endswith("_ALPHA") or upper.endswith("_DIRECTION"):
        return False
    return (
        upper == "BACKGROUND"
        or upper.endswith("_BACKGROUND")
        or upper.endswith("_TEXT")
        or upper.endswith("COLOR")
        or upper.endswith("COLOUR")
        or upper.endswith("_RECOLOUR")
        or upper.endswith("_RECOLOR")
    )


def _is_uk_exception(key: str) -> bool:
    upper = key.upper()
    return upper in UK_EXACT_COLOR_KEYS or upper.endswith("_SHADOW_COLOUR")


# -- individual checks -------------------------------------------------------------


def _check_metadata(theme: Path, report: LintReport) -> None:
    for filename in METADATA_FILES:
        path = theme / filename
        optional = filename == "credits.txt"
        severity = "warning" if optional else "error"
        if path.is_symlink():
            report.add(Finding("error", "UNSAFE_SYMLINK", f"symlink {filename} skipped", filename))
            continue
        if not path.is_file():
            label = "optional file" if optional else "required file"
            report.add(Finding(severity, "METADATA_MISSING", f"{label} {filename} is missing", filename))
            continue
        try:
            if path.stat().st_size > _MAX_INI_BYTES:
                report.add(
                    Finding(severity, "METADATA_TOO_LARGE", f"{filename} exceeds {_MAX_INI_BYTES} byte limit", filename)
                )
                continue
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            report.add(Finding(severity, "METADATA_MISSING", f"cannot read {filename}: {exc}", filename))
            continue
        if not content.strip():
            report.add(Finding(severity, "METADATA_EMPTY", f"{filename} is empty", filename))
            continue
        if filename == "version.txt":
            lines = content.splitlines()
            first = lines[0].strip() if lines else ""
            if first and not first.startswith(KNOWN_MUOS_VERSION_PREFIXES):
                report.add(
                    Finding(
                        "warning",
                        "VERSION_INCOMPATIBLE",
                        f"version.txt first line {first!r} does not start with a known muOS version prefix",
                        filename,
                    )
                )


def _resolve_active_target(theme: Path, target: str) -> Path | None:
    theme_root = theme.resolve()
    clean = target
    if clean in ("", ".", "..") or "/" in clean or "\\" in clean:
        return None
    candidates: list[Path] = [
        theme / "alternate" / f"{clean}.json",
        theme / "alternate" / f"{clean}.ini",
        theme / "alternate" / f"{clean}.muxalt",
    ]
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
            resolved.relative_to(theme_root)
        except (OSError, ValueError):
            continue
        if resolved.is_file() and _is_safe_theme_file(candidate, theme_root):
            return resolved
    directory = theme / "alternate" / clean
    if (
        directory.is_dir()
        and not directory.is_symlink()
        and not (theme / "alternate").is_symlink()
    ):
        try:
            resolved = directory.resolve()
            resolved.relative_to(theme_root)
        except (OSError, ValueError):
            return None
        return resolved
    return None


def _check_active(theme: Path, report: LintReport) -> None:
    path = theme / "active.txt"
    if path.is_symlink():
        report.add(Finding("error", "UNSAFE_SYMLINK", "symlink active.txt skipped", "active.txt"))
        return
    if not path.is_file():
        return
    try:
        if path.stat().st_size > _MAX_INI_BYTES:
            report.add(
                Finding("error", "INVALID_ACTIVE_ALT", f"active.txt exceeds {_MAX_INI_BYTES} byte limit", "active.txt")
            )
            return
        with path.open("r", encoding="utf-8", errors="replace") as stream:
            target = stream.readline().strip()
    except OSError as exc:
        report.add(Finding("error", "INVALID_ACTIVE_ALT", f"cannot read active.txt: {exc}", "active.txt"))
        return
    if not target:
        return
    lowered = target.lower()
    if lowered.startswith("alternate/") or lowered.endswith((".ini", ".json", ".muxalt")):
        report.add(
            Finding(
                "error",
                "INVALID_ACTIVE_ALT",
                f"active.txt references {target!r}; use the bare alternate name (no path prefix or scheme suffix)",
                "active.txt",
            )
        )
        return
    resolved = _resolve_active_target(theme, target)
    if resolved is None:
        report.add(
            Finding(
                "error",
                "INVALID_ACTIVE_ALT",
                f"active.txt references {target!r}, but alternate/{target}.json, .ini or .muxalt does not exist",
                "active.txt",
            )
        )


def _scheme_files(theme: Path) -> tuple[list[Path], list[Path]]:
    """Return (base scheme files, alternate scheme files)."""
    def _collect(directory: Path) -> list[Path]:
        if not directory.is_dir():
            return []
        return sorted(
            path
            for path in directory.iterdir()
            if path.is_file() and path.suffix.lower() in SCHEME_SUFFIXES
        )

    base: list[Path] = []
    base.extend(_collect(theme))
    base.extend(_collect(theme / "scheme"))
    for child in sorted(theme.iterdir()):
        if child.is_dir() and _RES_DIR_RE.match(child.name):
            base.extend(_collect(child / "scheme"))
    alternate = theme / "alternate"
    alt = _collect(alternate)
    if alternate.is_dir() and not alternate.is_symlink():
        for child in sorted(alternate.iterdir()):
            if child.is_dir() and not child.is_symlink():
                alt.extend(_collect(child / "scheme"))
                for dimension in sorted(child.iterdir()):
                    if dimension.is_dir() and not dimension.is_symlink() and _RES_DIR_RE.fullmatch(dimension.name):
                        alt.extend(_collect(dimension / "scheme"))
    return base, alt


def _json_scheme_files(theme: Path) -> tuple[list[Path], list[Path]]:
    """Discover theme JSON documents and named alternatives without following directories."""
    def documents(base: Path) -> list[Path]:
        found = [base / "theme.json"] if (base / "theme.json").exists() or (base / "theme.json").is_symlink() else []
        if base.is_symlink() or not base.is_dir():
            return found
        for child in sorted(base.iterdir()):
            if _RES_DIR_RE.fullmatch(child.name) and child.is_dir() and not child.is_symlink():
                path = child / "theme.json"
                if path.exists() or path.is_symlink():
                    found.append(path)
        return found

    base_files = documents(theme)
    for role in SPLASH_ROLES:
        path = theme / f"{role}.json"
        if path.exists() or path.is_symlink():
            base_files.append(path)
    alternate = theme / "alternate"
    alt_files: list[Path] = []
    if alternate.is_dir() and not alternate.is_symlink():
        for child in sorted(alternate.iterdir()):
            if child.suffix.lower() == ".json" and (child.is_file() or child.is_symlink()):
                alt_files.append(child)
            elif child.is_dir() and not child.is_symlink():
                alt_files.extend(documents(child))
    return base_files, alt_files


def _check_json_directory_symlinks(theme: Path, report: LintReport) -> None:
    candidates = [child for child in theme.iterdir() if _RES_DIR_RE.fullmatch(child.name)]
    alternate = theme / "alternate"
    if alternate.is_symlink():
        candidates.append(alternate)
    elif alternate.is_dir():
        for child in alternate.iterdir():
            if child.is_symlink() and child.suffix.lower() not in {".json", ".ini", ".muxalt"}:
                candidates.append(child)
            elif child.is_dir() and not child.is_symlink():
                candidates.extend(part for part in child.iterdir() if _RES_DIR_RE.fullmatch(part.name))
    for candidate in candidates:
        if candidate.is_symlink():
            report.add(Finding("error", "UNSAFE_SYMLINK", "symlink directory skipped", _relative(candidate, theme)))


def _json_unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _validate_splash_values(
    data: dict[str, Any], rel: str, report: LintReport, splash_keys: frozenset[str]
) -> None:
    if not data:
        report.add(Finding("warning", "SPLASH_VALUE", "splash JSON is empty", rel))
        return
    for key, value in sorted(data.items()):
        if key not in splash_keys:
            report.add(Finding("warning", "SPLASH_VALUE", f"unknown splash key {key!r}", rel))
            continue
        if key == "png_recolour_alpha":
            if isinstance(value, bool):
                parsed = None
            elif isinstance(value, int):
                parsed = value
            elif isinstance(value, str) and re.fullmatch(r"[0-9]{1,3}", value.strip()):
                parsed = int(value.strip(), 10)
            else:
                parsed = None
            if parsed is None or not 0 <= parsed <= 255:
                report.add(
                    Finding(
                        "warning", "SPLASH_VALUE",
                        f"splash key {key}={value!r} must be an integer 0..255", rel,
                    )
                )
        elif isinstance(value, str):
            text = value.strip()
            digits = text[1:] if text.startswith("#") else text
            if not _HEX6_RE.match(digits):
                report.add(
                    Finding(
                        "warning", "SPLASH_VALUE",
                        f"splash key {key}={value!r} must be 6 hex digits (optional '#')", rel,
                    )
                )
        else:
            report.add(
                Finding("warning", "SPLASH_VALUE", f"splash key {key}={value!r} must be a 6-digit hex string", rel)
            )


def _lint_json_scheme(path: Path, theme: Path, report: LintReport) -> tuple[bool, dict[str, Any] | None]:
    rel = _relative(path, theme)
    if not _is_safe_theme_file(path, theme.resolve()):
        report.add(Finding("error", "UNSAFE_SYMLINK", "symlink or path outside theme root skipped", rel))
        return True, None
    try:
        if path.stat().st_size > _MAX_INI_BYTES:
            raise ValueError("file exceeds size limit")
        with path.open("rb") as stream:
            raw = stream.read(_MAX_INI_BYTES + 1)
        if len(raw) > _MAX_INI_BYTES:
            raise ValueError("file exceeds size limit")
        data = json.loads(
            raw.decode("utf-8-sig"), object_pairs_hook=_json_unique_object,
            parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value))
        )
        if not isinstance(data, dict):
            raise ValueError("root must be an object")
    except (OSError, UnicodeDecodeError, ValueError, RecursionError) as exc:
        report.add(Finding("error", "JSON_PARSE", f"cannot parse theme JSON: {type(exc).__name__}", rel))
        return True, None
    splash_keys = frozenset({"background_colour", "background_gradient_colour", "png_recolour", "png_recolour_alpha"})
    splash_suffixes = tuple(f"_{role}" for role in SPLASH_ROLES)
    alt_splash = path.parent.name == "alternate" and path.stem.lower().endswith(splash_suffixes)
    root_splash = path.parent == theme and path.stem.lower() in SPLASH_ROLES
    if alt_splash or root_splash:
        _validate_splash_values(data, rel, report, splash_keys)
        return False, None

    from .effective import inspect_document

    inspect_document(data, rel, report)
    return True, data


def _check_scheme_spelling(items: dict[str, str], rel: str, report: LintReport) -> None:
    for key in sorted(items):
        ku = key.upper()
        if "RECOLOR" in ku:
            report.add(
                Finding(
                    "error",
                    "SPELLING_RECOLOR_US",
                    f"{ku} uses US 'RECOLOR'; muOS requires UK 'RECOLOUR'",
                    rel,
                )
            )
        elif (
            "COLOUR" in ku
            and "RECOLOUR" not in ku
            and ku not in {"ROLL_BORDER_COLOUR", "COUNTER_BORDER_COLOUR"}
            and not ku.endswith("_SHADOW_COLOUR")
            and "_SHADOW_COLOUR_" not in ku
        ):
            report.add(
                Finding(
                    "error",
                    "SPELLING_COLOUR_UK",
                    f"{ku} uses UK 'COLOUR'; muOS requires US 'COLOR' outside RECOLOUR/ROLL/COUNTER/SHADOW keys",
                    rel,
                )
            )


def _check_color_values(section: str, items: dict[str, str], rel: str, report: LintReport) -> None:
    fields = FIELDS.get(section.lower(), {})
    for key, value in sorted(items.items()):
        if fields.get(key) != "hex":
            continue
        text = value.strip()
        if not text:
            continue
        if text.startswith("#"):
            report.add(
                Finding(
                    "error",
                    "HEX_HASH_PREFIX",
                    f"{key}={text!r} must NOT include '#' prefix (muOS expects 6-digit hex RRGGBB)",
                    rel,
                )
            )
            continue
        if not _HEX6_RE.match(text):
            report.add(
                Finding(
                    "error",
                    "HEX_FORMAT",
                    f"{key}={text!r} must be a 6-digit hex color (RRGGBB)",
                    rel,
                )
            )


def _check_alpha_values(items: dict[str, str], rel: str, report: LintReport) -> None:
    for key, value in sorted(items.items()):
        upper = key.upper()
        if not (upper.endswith("_ALPHA") or upper.endswith("_ALPHA_FOCUS")):
            continue
        text = value.strip()
        try:
            number = int(text, 10)
        except ValueError:
            report.add(
                Finding(
                    "error",
                    "ALPHA_TYPE",
                    f"{key}={text!r} - *_ALPHA and *_ALPHA_FOCUS must be an integer 0..255",
                    rel,
                )
            )
            continue
        if not 0 <= number <= 255:
            report.add(
                Finding(
                    "error",
                    "ALPHA_RANGE",
                    f"{key}={number} - *_ALPHA and *_ALPHA_FOCUS must be within 0..255",
                    rel,
                )
            )


def _check_unknown_ini_keys(section: str, items: dict[str, str], rel: str, report: LintReport) -> None:
    fields = FIELDS.get(section.lower(), {})
    legacy = _LEGACY_IGNORED_KEYS.get(section.lower(), frozenset())
    for key in sorted(items):
        if key in fields or key in legacy:
            continue
        report.add(
            Finding(
                "warning",
                "UNKNOWN_INI_KEY",
                f"[{section}] {key} is not a known frontend scheme field",
                rel,
            )
        )


def _check_supernova_ignored_keys(section: str, items: dict[str, str], rel: str, report: LintReport) -> None:
    replacements = {
        "font": {
            f"FONT_{area}_TEXT_PAD_{edge}": f"FONT_{area}_PAD_{edge}"
            for area in ("HEADER", "FOOTER")
            for edge in ("TOP", "BOTTOM")
        },
        "dialogue": {"DIALOGUE_RADIUS_BUTTON": "DIALOGUE_RADIUS_SELECTED"},
    }
    for key, replacement in replacements.get(section, {}).items():
        if key in items and replacement not in items:
            report.add(Finding(
                "warning", "SUPERNOVA_IGNORED_KEY",
                f"[{section}] {key} is ignored on Supernova; use {replacement}", rel,
            ))
    if section == "counter" and "COUNTER_ENABLED" in items:
        report.add(Finding(
            "warning", "SUPERNOVA_IGNORED_KEY",
            "[counter] COUNTER_ENABLED is ignored on Supernova; use alpha values to control visibility", rel,
        ))


def _check_counter_separator(section: configparser.SectionProxy, rel: str, report: LintReport) -> None:
    items = _section_items(section)
    found = _first_present(items, ("COUNTER_TEXT_SEPARATOR",))
    if found is None:
        return
    key, value = found
    text = value.strip()
    if text.startswith(('"', "'")) or text.endswith(('"', "'")):
        report.add(
            Finding(
                "error",
                "QUOTED_SEPARATOR",
                f"{key}={text} must NOT be wrapped in quotes (muOS prints literal quotes)",
                rel,
            )
        )


def _check_grid_navigation(section: configparser.SectionProxy, rel: str, report: LintReport) -> None:
    items = _section_items(section)
    nav_found = _first_present(items, ("NAVIGATION_TYPE",))
    if nav_found is None:
        return
    try:
        nav_type = int(nav_found[1].strip(), 10)
    except ValueError:
        return
    if nav_type != 4:
        return
    rows_found = _first_present(items, _ROWS_ALIASES)
    cols_found = _first_present(items, _COLUMNS_ALIASES)
    rows = cols = None
    if rows_found:
        try:
            rows = int(rows_found[1].strip(), 10)
        except ValueError:
            rows = None
    if cols_found:
        try:
            cols = int(cols_found[1].strip(), 10)
        except ValueError:
            cols = None
    if (rows is not None and rows == 0) or (cols is not None and cols == 0):
        return
    if (rows is not None and rows == 1) or (cols is not None and cols == 1):
        if rows == 1 and cols == 1:
            dimension = "single-row and single-column"
        elif rows == 1:
            dimension = "single-row"
        else:
            dimension = "single-column"
        report.add(
            Finding(
                "error",
                "GRID_NAV_SINGLE_LINE",
                f"[grid] NAVIGATION_TYPE=4 expects two even rows; on a "
                f"{dimension} grid Left/Right only cycle the first line (use 0)",
                rel,
            )
        )


def _check_contrast(
    section: configparser.SectionProxy,
    section_name: str,
    rel: str,
    report: LintReport,
    effective_bg: str | None = None,
    text_alpha: str | None = None,
    bg_alpha: str | None = None,
) -> None:
    items = _section_items(section)
    focus = _first_present(items, _FOCUS_KEY_ALIASES)
    background = _first_present(items, _BG_KEY_ALIASES)
    if focus is None or background is None:
        return
    lower = section_name.lower()
    if text_alpha is None:
        text_alpha = items.get("CELL_FOCUS_TEXT_ALPHA" if lower == "grid" else "LIST_FOCUS_TEXT_ALPHA")
    if text_alpha is not None and text_alpha.strip() == "0":
        return
    if bg_alpha is None:
        bg_alpha = items.get(
            "CELL_FOCUS_BACKGROUND_ALPHA" if lower == "grid" else "LIST_FOCUS_BACKGROUND_ALPHA"
        )
    if bg_alpha is not None:
        try:
            alpha_value = int(bg_alpha.strip(), 10)
        except ValueError:
            alpha_value = 255
        if alpha_value < 128:
            if effective_bg is None:
                return
            background = ("BACKGROUND", effective_bg)
    focus_rgb = parse_hex_color(focus[1])
    bg_rgb = parse_hex_color(background[1])
    if focus_rgb is None or bg_rgb is None:
        return  # malformed colours are reported by _check_color_values
    ratio = contrast_ratio(focus_rgb, bg_rgb)
    detail = (
        f"[{section_name}] focus {focus[0]}={focus[1].strip()} vs "
        f"{background[0]}={background[1].strip()} → contrast {ratio:.2f}:1 "
        f"(WCAG wants ≥ 3.0, preferably ≥ 4.5)"
    )
    if ratio < 3.0:
        code = "LOW_CONTRAST_GRID_FOCUS" if lower == "grid" else "LOW_CONTRAST_FOCUS"
        report.add(Finding("error", code, detail, rel))
    elif ratio < 4.5:
        code = "MED_CONTRAST_GRID_FOCUS" if lower == "grid" else "MED_CONTRAST_FOCUS"
        report.add(Finding("warning", code, detail, rel))


def _labels_hidden(items: dict[str, str]) -> bool:
    if (
        "CELL_DEFAULT_TEXT_ALPHA" in items
        and "CELL_FOCUS_TEXT_ALPHA" in items
        and items["CELL_DEFAULT_TEXT_ALPHA"].strip() == "0"
        and items["CELL_FOCUS_TEXT_ALPHA"].strip() == "0"
    ):
        return True
    for key, value in items.items():
        text = value.strip().lower()
        if key.upper().startswith("SHOW") and "LABEL" in key and text in _FALSY:
            return True
        if key.upper().startswith("HIDE") and "LABEL" in key and text in _TRUTHY:
            return True
    return False


def _check_explore_grid_blank(items: dict[str, str], theme: Path, rel: str, report: LintReport) -> None:
    if not _labels_hidden(items):
        return
    has_default = bool(
        list(theme.glob("catalogue/Folder/grid/default.*"))
        or list(theme.glob("Folder/grid/default.*"))
    )
    if not has_default:
        report.add(
            Finding(
                "error",
                "EXPLORE_GRID_BLANK",
                "cell labels are hidden but no catalogue/Folder/grid/default.* "
                "image exists - explore grid cells would render blank",
                rel,
            )
        )


def _is_safe_theme_file(path: Path, theme_root: Path) -> bool:
    try:
        absolute = Path(os.path.abspath(path))
        anchor = next((parent for parent in absolute.parents if parent.resolve() == theme_root), None)
        if anchor is None or anchor.is_symlink():
            return False
        relative = absolute.relative_to(anchor)
        if any((anchor / Path(*relative.parts[:i])).is_symlink() for i in range(1, len(relative.parts) + 1)):
            return False
        resolved = absolute.resolve()
        resolved.relative_to(theme_root)
    except (OSError, ValueError):
        return False
    return resolved.is_file()


def lint_scheme_file(
    path: Path,
    theme: Path,
    report: LintReport,
    *,
    semantic: bool = True,
    semantic_only: bool = False,
    parsed: dict[Path, dict[tuple[str, str], str]] | None = None,
) -> None:
    """Parse and run every INI-level check on one scheme file."""
    rel = _relative(path, theme)
    if not _is_safe_theme_file(path, theme.resolve()):
        report.add(Finding("error", "UNSAFE_SYMLINK", "symlink or path outside theme root skipped", rel))
        return
    try:
        if path.stat().st_size > _MAX_INI_BYTES:
            report.add(Finding("error", "INI_PARSE", f"INI file exceeds {_MAX_INI_BYTES} byte limit", rel))
            return
    except OSError as exc:
        report.add(Finding("error", "INI_PARSE", f"cannot stat INI: {exc}", rel))
        return
    parser = configparser.ConfigParser(interpolation=None, strict=True, delimiters=("=",))
    parser.optionxform = str  # preserve key case (*_ALPHA, COLOR/COLOUR traps)
    try:
        with path.open("r", encoding="utf-8-sig") as fh:
            parser.read_file(fh)
    except (configparser.Error, UnicodeDecodeError, OSError) as exc:
        report.add(Finding("error", "INI_PARSE", f"cannot parse INI: {type(exc).__name__}", rel))
        return

    if parsed is not None:
        parsed[path] = {
            (name.strip().lower(), key.upper()): value
            for name in parser.sections() for key, value in parser[name].items()
        }

    if not parser.sections():
        report.add(Finding("warning", "INI_EMPTY", "scheme file has no sections", rel))
        return

    # Section-level checks (checked per section so duplicate keys across sections never shadow).
    for name in parser.sections():
        section = parser[name]
        items = _section_items(section)
        lowered = name.strip().lower()
        if not semantic_only:
            _check_scheme_spelling(items, rel, report)
            _check_color_values(lowered, items, rel, report)
            _check_supernova_ignored_keys(lowered, items, rel, report)
            _check_unknown_ini_keys(lowered, items, rel, report)
        if semantic:
            _check_alpha_values(items, rel, report)
            _check_counter_separator(section, rel, report)
        if semantic and lowered == "grid":
            _check_grid_navigation(section, rel, report)
            if path.name.lower() == "muxplore.ini":
                _check_explore_grid_blank(items, theme, rel, report)
        if semantic and lowered in ("list", "grid"):
            _check_contrast(section, name.strip(), rel, report)


def _check_deprecated_glyphs(theme: Path, report: LintReport) -> None:
    deprecated = theme / "glyph" / "muxlaunch" / "favourite.svg"
    matches = [deprecated] if deprecated.is_file() else []
    if not matches:
        matches = [path for path in theme.rglob("muxlaunch/favourite.svg") if path.is_file()]
    for path in matches:
        report.add(
            Finding(
                "warning",
                "DEPRECATED_GLYPH_NAME",
                "glyph/muxlaunch/favourite.svg is deprecated; muOS uses 'collection.svg'",
                _relative(path, theme),
            )
        )


def _check_svgs(theme: Path, report: LintReport, raster: plutosvg.RasterCheckCache | None) -> int:
    svg_count = 0
    theme_root = theme.resolve()
    for path in sorted(p for p in theme.rglob("*") if (p.is_symlink() or p.is_file()) and p.suffix.lower() == ".svg"):
        if path.is_symlink() or not _is_safe_theme_file(path, theme_root):
            report.add(
                Finding("error", "UNSAFE_SYMLINK", "symlink SVG outside theme root skipped", _relative(path, theme))
            )
            continue
        svg_count += 1
        rel = _relative(path, theme)
        svg_findings = plutosvg.lint_svg_tree(path)
        for finding in svg_findings:
            report.add(Finding(finding.severity, finding.code, finding.message, rel))
        if raster is not None and not any(f.severity == "error" for f in svg_findings):
            finding = raster.check(path, display_path=rel)
            if finding is not None:
                report.add(finding)
    return svg_count


def _relative(path: Path, theme: Path) -> str:
    try:
        return path.relative_to(theme).as_posix()
    except ValueError:
        return path.as_posix()


# -- entry point ---------------------------------------------------------------------


def validate_theme(
    theme_dir: str | Path,
    *,
    raster_size: int = 48,
    raster: bool = True,
) -> LintReport:
    """Validate a muOS theme directory and return a structured report."""
    theme = Path(theme_dir)
    if not theme.is_dir():
        raise NotADirectoryError(f"theme directory not found: {theme}")

    report = LintReport(theme_dir=str(theme))
    raster_cache = (
        plutosvg.RasterCheckCache(size=raster_size) if raster else None
    )

    _check_metadata(theme, report)
    _check_active(theme, report)

    base_files, alt_files = _scheme_files(theme)
    scheme_files = base_files + alt_files

    _check_json_directory_symlinks(theme, report)
    json_base, json_alt = _json_scheme_files(theme)
    from .effective import check_effective, has_scheme_settings

    documents = {}
    json_base_count = json_alt_count = 0
    for path in json_base + json_alt:
        is_scheme, document = _lint_json_scheme(path, theme, report)
        if path in json_base:
            json_base_count += int(is_scheme)
        else:
            json_alt_count += int(is_scheme)
        if document is not None:
            documents[path] = document
    ini_contents: dict[Path, dict[tuple[str, str], str]] = {}
    for path in scheme_files:
        lint_scheme_file(path, theme, report, semantic=not documents, parsed=ini_contents)
    applied = check_effective(theme, scheme_files, documents, ini_contents, report)
    if documents:
        for path, values in ini_contents.items():
            if values and path not in applied:
                lint_scheme_file(path, theme, report, semantic_only=True)
    for path, document in documents.items():
        if path.name != "theme.json" or not _RES_DIR_RE.fullmatch(path.parent.name):
            continue
        root_json = path.parent.parent / "theme.json"
        if root_json in documents and has_scheme_settings(documents[root_json]) and not has_scheme_settings(document):
            report.add(Finding(
                "warning", "JSON_SHADOWED", "resolution JSON replaces a root scheme without providing settings",
                _relative(path, theme),
            ))
    base_has_ini = any(path.parent.name == "scheme" for path in base_files)
    base_has_json = any(has_scheme_settings(documents[path]) for path in json_base if path in documents)
    if not base_has_ini and not base_has_json:
        report.add(Finding("warning", "NO_SCHEMES", "no base scheme settings found", ""))

    _check_deprecated_glyphs(theme, report)
    svg_count = _check_svgs(theme, report, raster_cache)

    report.stats = {
        "scheme_files": len(scheme_files) + json_base_count + json_alt_count,
        "ini_scheme_files": len(scheme_files),
        "json_scheme_files": json_base_count + json_alt_count,
        "splash_json_files": len(json_base) + len(json_alt) - json_base_count - json_alt_count,
        "base_scheme_files": len(base_files) + json_base_count,
        "alternate_scheme_files": len(alt_files) + json_alt_count,
        "svg_files": svg_count,
        "raster_renders": raster_cache.renders if raster_cache else 0,
        "errors": len(report.errors),
        "warnings": len(report.warnings),
    }
    return report
