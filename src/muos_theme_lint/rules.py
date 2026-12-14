"""Generic muOS theme validator.

Validates the theme directory layout, metadata files, active-scheme pointer,
INI scheme files (parse errors, COLOR/COLOUR spelling traps, hex colour
format, alpha bounds, grid navigation bug, WCAG focus contrast, blank
explore-grid glyphs) and runs :mod:`muos_theme_lint.plutosvg` over every
``*.svg``.

Scheme INI files are read with :mod:`configparser` (no interpolation,
case-sensitive keys). Known key aliases are documented per check; when an
alias is absent the check is skipped rather than guessed.
"""

from __future__ import annotations

import configparser
import re
from collections.abc import Iterable
from pathlib import Path

from . import plutosvg
from .models import Finding, LintReport

SCHEME_SUFFIXES = (".ini",)
_MAX_INI_BYTES = 1 * 1024 * 1024

METADATA_FILES = ("name.txt", "version.txt", "credits.txt")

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
        if not path.is_file():
            report.add(
                Finding("error", "METADATA_MISSING", f"required file {filename} is missing", filename)
            )
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            report.add(Finding("error", "METADATA_MISSING", f"cannot read {filename}: {exc}", filename))
            continue
        if not content.strip():
            report.add(Finding("error", "METADATA_EMPTY", f"{filename} is empty", filename))


def _resolve_active_target(theme: Path, target: str) -> Path | None:
    theme_root = theme.resolve()
    candidates: list[Path] = []
    if target.endswith(SCHEME_SUFFIXES):
        candidates.append(theme / target)
    else:
        candidates.append(theme / "alternate" / f"{target}.ini")
        candidates.append(theme / "alternate" / f"{target}.muxalt")
        candidates.append(theme / f"{target}.ini")
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
            resolved.relative_to(theme_root)
        except (OSError, ValueError):
            continue
        if resolved.is_file():
            return resolved
    return None


def _check_active(theme: Path, report: LintReport) -> None:
    path = theme / "active.txt"
    if not path.is_file():
        return
    try:
        target = path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError as exc:
        report.add(Finding("error", "INVALID_ACTIVE_ALT", f"cannot read active.txt: {exc}", "active.txt"))
        return
    if not target:
        return
    resolved = _resolve_active_target(theme, target)
    if resolved is None:
        report.add(
            Finding(
                "error",
                "INVALID_ACTIVE_ALT",
                f"active.txt references {target!r}, but alternate/{target}.ini or .muxalt does not exist",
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
    return base, _collect(theme / "alternate")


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


def _check_color_values(items: dict[str, str], rel: str, report: LintReport) -> None:
    for key, value in sorted(items.items()):
        if not _is_color_key(key):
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
        if not key.upper().endswith("_ALPHA"):
            continue
        text = value.strip()
        try:
            number = int(text, 10)
        except ValueError:
            report.add(
                Finding(
                    "error",
                    "ALPHA_TYPE",
                    f"{key}={text!r} - *_ALPHA must be an integer 0..255",
                    rel,
                )
            )
            continue
        if not 0 <= number <= 255:
            report.add(
                Finding(
                    "error",
                    "ALPHA_RANGE",
                    f"{key}={number} - *_ALPHA must be within 0..255",
                    rel,
                )
            )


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
) -> None:
    items = _section_items(section)
    focus = _first_present(items, _FOCUS_KEY_ALIASES)
    background = _first_present(items, _BG_KEY_ALIASES)
    if focus is None or background is None:
        return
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
        code = "LOW_CONTRAST_GRID_FOCUS" if section_name.lower() == "grid" else "LOW_CONTRAST_FOCUS"
        report.add(Finding("error", code, detail, rel))
    elif ratio < 4.5:
        code = "MED_CONTRAST_GRID_FOCUS" if section_name.lower() == "grid" else "MED_CONTRAST_FOCUS"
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
    if path.is_symlink():
        return False
    try:
        resolved = path.resolve()
        resolved.relative_to(theme_root)
    except (OSError, ValueError):
        return False
    return resolved.is_file()


def lint_scheme_file(path: Path, theme: Path, report: LintReport) -> None:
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

    if not parser.sections():
        report.add(Finding("warning", "INI_EMPTY", "scheme file has no sections", rel))
        return

    # Section-level checks (checked per section so duplicate keys across sections never shadow).
    for name in parser.sections():
        section = parser[name]
        items = _section_items(section)
        lowered = name.strip().lower()
        _check_scheme_spelling(items, rel, report)
        _check_color_values(items, rel, report)
        _check_alpha_values(items, rel, report)
        _check_counter_separator(section, rel, report)
        if lowered == "grid":
            _check_grid_navigation(section, rel, report)
            if path.name.lower() == "muxplore.ini":
                _check_explore_grid_blank(items, theme, rel, report)
        if lowered in ("list", "grid"):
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
    for path in sorted(theme.rglob("*.svg")):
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
    for path in scheme_files:
        lint_scheme_file(path, theme, report)

    _check_deprecated_glyphs(theme, report)
    svg_count = _check_svgs(theme, report, raster_cache)

    report.stats = {
        "scheme_files": len(scheme_files),
        "base_scheme_files": len(base_files),
        "alternate_scheme_files": len(alt_files),
        "svg_files": svg_count,
        "raster_renders": raster_cache.renders if raster_cache else 0,
        "errors": len(report.errors),
        "warnings": len(report.warnings),
    }
    return report
