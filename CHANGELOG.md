# Changelog

All notable changes to `muos-theme-lint` are documented in this file.

## [Unreleased]

### Added
- `--preview-size` CLI flag for the SVG raster preview size; `--res` is kept as a backward-compatible alias.
- `preview-size` input for the GitHub Action (the legacy `resolution` input is still accepted).
- `docs/rules.md` reference covering all 43 rule codes with severities, triggers, and fixes.
- Russian documentation in `README.ru.md`.
- Rejection of packaged `.muxthm`, `.muxzip`, and `.muxalt` file paths passed to `validate`, with exit code `2` and an unpack hint.

### Changed
- README onboarding rewrite: immediate scope line, `pipx` quick start with sample text and JSON output, a full GitHub Action workflow example, and an exit-code table.

## [0.2.1] - 2026-12-30

### Added
- Completed the muOS 2612 (`c56a9eb`) frontend field inventory to 417 fields across 27 sections (`image_list` 12 fields and `misc.CONTENT_WIDTH`) and added `scripts/check_frontend_fields.py` to cross-check against `theme.c` (#6).
- New rule codes: `VERSION_INCOMPATIBLE`, `UNKNOWN_RESOLUTION_DIR`, `UNKNOWN_INI_KEY`, `SPLASH_VALUE`, `JSON_HEX_LENGTH`, `METADATA_TOO_LARGE`, and `PLUTOSVG_INVALID_VIEWBOX` (#6).
- Effective scheme evaluation now runs for INI-only themes as well, including `ARCHIVE_UNCHECKED` warnings for `alternate/*.muxalt` without requiring `theme.json`, and keeps winning source file provenance on emitted findings (#6).
- Recognition of all six runtime splash JSON roles (`bootlogo`, `reboot`, `shutdown`, `charge`, `load`, `reset`) at theme root and `alternate/`, matching `/opt/muos/script/var/theme.sh`, with optional `#` hex and integer/digit-string alpha validation (#6).
- `LintReport.to_dict(strict=...)` now includes `strict` and `passed` booleans (#6).
- Composite GitHub Action checks Python >= 3.12, accepts case-insensitive booleans (`true`/`1`/`yes`), and CI adds a negative Action self-test (#6).

### Changed
- **Breaking (`active.txt`):** `active.txt` now matches runtime `theme.c` behavior by reading line 1 only and rejecting `alternate/` prefixes and `.ini`/`.json`/`.muxalt` suffixes (`INVALID_ACTIVE_ALT`) (#6).
- **Breaking (`png_is_blank`):** `png_is_blank()` now returns `(bool, str)` instead of `bool`, and only reports empty/zero-size or fully transparent images (RGBA/GA, palette, grayscale/RGB `tRNS`) as blank; solid opaque fills are no longer blank (#6).
- `credits.txt` missing or empty is now a `warning` instead of an `error` (#6).
- Contrast evaluation is now alpha-aware (skips focus text alpha `0`, evaluates focus background alpha `< 128` against effective `[background] BACKGROUND`) and `GRID_NAV_SINGLE_LINE` skips disabled grids (`ROW_COUNT=0` or `COLUMN_COUNT=0`) (#6).
- PlutoSVG rules match `plutosvg.c`: plain `<!DOCTYPE>` without `<!ENTITY>` or internal subset `[` is allowed; UTF-16 BOMs, non-`<?xml` processing instructions, and prefixed roots fail `PLUTOSVG_XML_PARSE`; `viewBox` validates four finite numbers and downgrades to warning when positive `width`/`height` are present; `<text>`, `<tspan>`, `<mask>`, `<pattern>`, `<marker>`, `<switch>`, `<a>`, `<clipPath>`, `<animate>`, `<animateTransform>`, and `<set>` warn; `currentColor` honours ancestor `color` and warns when unresolved (#6).
- Fixed `tRNS` transparency handling across palette, grayscale, and RGB PNGs in `png_is_blank()` and preserved dangling `.svg` symlink reporting (`UNSAFE_SYMLINK`) (#6).
- Raster helpers reject symlinked and oversized (> 4 MiB) SVGs before invoking external tools, discover `.svg` case-insensitively, and name the renderer (`rsvg-convert` vs `plutosvg`) in `PLUTOSVG_EMPTY_RENDER` (#6).
- Updated README rule table and scope boundaries (`--res` / `resolution` sets SVG raster preview size only; 417 fields pinned to `c56a9eb`; unpacked directories only) (#6).

## [0.2.0] - 2026-12-30

### Added
- Supernova 2612 effective INI + JSON scheme load-order validation across discovered resolutions, screens, and alternatives (#3).
- Scoped `SUPERNOVA_IGNORED_KEY` warnings for ignored INI keys in 2612 (#3).
- `JSON_SHADOWED` detection when a resolution JSON replaces a root scheme without providing settings (#3).
- Recognition of partial Theme Lab splash JSON files reported as `splash_json_files` in stats (#3).
- Paired good/bad fixtures for Supernova effective schemes, ignored keys, and splash metadata (#3).
- Findings for `JSON_PARSE`, `JSON_VALUE`, `JSON_UNCHECKED`, `JSON_AMBIGUOUS`, `INI_AMBIGUOUS`, `ARCHIVE_UNCHECKED`, and `UNSAFE_SYMLINK`.
- Support for `alternate/<file>` targets in `active.txt`, with path traversal rejection.
- Fallback semantic checks for each INI file above 4096 effective scheme combinations.

## [0.1.1] - 2026-12-14

### Fixed
- Blocked symlinks and paths resolving outside the theme directory across INI and SVG scans, and enforced size limits (`stat().st_size`) before reading files.
- Tightened `PLUTOSVG_EXTERNAL_REF` to a case-insensitive allowlist (`#fragment` and `data:` only, including `url(...)` attributes) so uppercase or relative external refs are caught before rasterization.
- Added `utf-8-sig` and `=`-only INI parsing via `read_file()`, skipped binary `.muxalt` archives from INI parsing, escaped newlines in CLI findings, and passed `--` before `theme-dir` in `action.yml`.

## [0.1.0] - 2026-12-14

### Added
- Static muOS theme validator covering metadata (`name.txt`, `version.txt`, `credits.txt`), `active.txt`, INI scheme traps (`RECOLOUR` vs `COLOUR`, `#` hex prefix, quoted `COUNTER_TEXT_SEPARATOR`, alpha bounds), `[grid] NAVIGATION_TYPE=4` single-line bug, WCAG contrast checks across alternates, `EXPLORE_GRID_BLANK`, and deprecated `favourite.svg`.
- PlutoSVG glyph compatibility linter (`PLUTOSVG_XML_PARSE`, `PLUTOSVG_MISSING_VIEWBOX`, `PLUTOSVG_UNSUPPORTED_ELEMENT`, `PLUTOSVG_EXTERNAL_REF`, `PLUTOSVG_CURRENT_COLOR`, and SHA-256 deduplicated `PLUTOSVG_EMPTY_RENDER`).
- CLI (`validate`, `render`) with `--format text|json` and `--strict` modes, plus a reusable composite GitHub Action (`action.yml`).
