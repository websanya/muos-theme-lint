# Changelog

All notable changes to `muos-theme-lint` are documented in this file.

## [0.2.0], 2026-12-30

### Added
- Supernova 2612 effective INI + JSON scheme load-order validation across discovered resolutions, screens, and alternatives (#3).
- Scoped `SUPERNOVA_IGNORED_KEY` warnings for ignored INI keys in 2612 (#3).
- `JSON_SHADOWED` detection when a resolution JSON replaces a root scheme without providing settings (#3).
- Recognition of partial Theme Lab splash JSON files reported as `splash_json_files` in stats (#3).
- Paired good/bad fixtures for Supernova effective schemes, ignored keys, and splash metadata (#3).
- Findings for `JSON_PARSE`, `JSON_VALUE`, `JSON_UNCHECKED`, `JSON_AMBIGUOUS`, `INI_AMBIGUOUS`, `ARCHIVE_UNCHECKED`, and `UNSAFE_SYMLINK`.
- Support for `alternate/<file>` targets in `active.txt`, with path traversal rejection.
- Fallback semantic checks for each INI file above 4096 effective scheme combinations.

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
