# Changelog

All notable changes to `muos-theme-lint` are documented in this file.

## [0.1.1], 2026-12-14

### Fixed
- Blocked symlinks and paths resolving outside the theme directory across INI and SVG scans, and enforced size limits (`stat().st_size`) before reading files.
- Tightened `PLUTOSVG_EXTERNAL_REF` to a case-insensitive allowlist (`#fragment` and `data:` only, including `url(...)` attributes) so uppercase or relative external refs are caught before rasterization.
- Added `utf-8-sig` and `=`-only INI parsing via `read_file()`, skipped binary `.muxalt` archives from INI parsing, escaped newlines in CLI findings, and passed `--` before `theme-dir` in `action.yml`.

## [0.1.0], 2026-12-14

### Added
- Static muOS theme validator covering metadata (`name.txt`, `version.txt`, `credits.txt`), `active.txt`, INI scheme traps (`RECOLOUR` vs `COLOUR`, `#` hex prefix, quoted `COUNTER_TEXT_SEPARATOR`, alpha bounds), `[grid] NAVIGATION_TYPE=4` single-line bug, WCAG contrast checks across alternates, `EXPLORE_GRID_BLANK`, and deprecated `favourite.svg`.
- PlutoSVG glyph compatibility linter (`PLUTOSVG_XML_PARSE`, `PLUTOSVG_MISSING_VIEWBOX`, `PLUTOSVG_UNSUPPORTED_ELEMENT`, `PLUTOSVG_EXTERNAL_REF`, `PLUTOSVG_CURRENT_COLOR`, and SHA-256 deduplicated `PLUTOSVG_EMPTY_RENDER`).
- CLI (`validate`, `render`) with `--format text|json` and `--strict` modes, plus a reusable composite GitHub Action (`action.yml`).
