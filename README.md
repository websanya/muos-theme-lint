# muos-theme-lint

**English** | [Русский](README.ru.md)

[![CI](https://github.com/websanya/muos-theme-lint/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/websanya/muos-theme-lint/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/websanya/muos-theme-lint)](https://github.com/websanya/muos-theme-lint/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Python: 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)](pyproject.toml)

Static theme validator and PlutoSVG glyph compatibility linter for muOS themes, shipped as a zero-dependency Python CLI and reusable GitHub Action.

Checks unpacked theme directories offline (no handheld needed, never modifies theme files), supports muOS 2606 Andromeda (INI) and muOS 2612 Supernova (INI + JSON + Theme Lab splash files), and requires Python 3.12+.

## Why

muOS renders UI themes with LVGL and PlutoSVG, which renders a subset of SVG, and parses INI schemes with strict key spelling and layout conventions. Many subtle bugs only show up after copying a `.muxthm` archive onto a handheld:

- US `RECOLOR` instead of UK `RECOLOUR`, or UK `COLOUR` outside the few keys muOS expects
- `currentColor`, `<filter>`, `<style>`, or missing `viewBox` causing glyphs to render black or blank in PlutoSVG
- `[grid] NAVIGATION_TYPE = 4` trapping single-row carousels on the first row
- Hidden grid labels without `catalogue/Folder/grid/default.*` leaving Explore Content blank
- Low contrast between focus text/icons and focus backgrounds across alternates

`muos-theme-lint` catches these issues locally and in CI before packaging. The theme directory must be unpacked first: `.muxthm` and `.muxzip` archives are never opened, and packaged `alternate/*.muxalt` files are reported with `ARCHIVE_UNCHECKED` but not inspected inside.

## Quick start

Install:

```bash
pipx install git+https://github.com/websanya/muos-theme-lint@main
```

To pin `@v0.2.1` instead, pass `--res` instead of `--preview-size`.

Validate a theme directory:

```bash
muos-theme-lint validate ./my-theme
muos-theme-lint validate ./my-theme --format json --strict
muos-theme-lint validate ./my-theme --preview-size 640x480
```

`--preview-size` sets the pixel size used for the optional SVG raster preview only. `--res` is kept as a backward-compatible alias. Neither selects which theme resolution folder is validated. Registered base resolution directories are evaluated, while unlisted `WIDTHxHEIGHT` directories emit `UNKNOWN_RESOLUTION_DIR` and alternate-only dimension directories are skipped.

Sample text output:

```text
theme: my-theme
  [error] name.txt: METADATA_EMPTY: name.txt is empty
  [warning] alternate/dark.muxalt: ARCHIVE_UNCHECKED: packaged alternative contents are not checked
  [warning] NO_SCHEMES: no base scheme settings found
summary: 1 error(s), 2 warning(s)
stats: scheme_files=0 ini_scheme_files=0 json_scheme_files=0 splash_json_files=0 base_scheme_files=0 alternate_scheme_files=0 svg_files=0 raster_renders=0 errors=1 warnings=2
RESULT: FAILED
```

Sample JSON output (includes `ok`, `strict`, and `passed`):

```json
{
  "ok": false,
  "strict": true,
  "passed": false,
  "theme_dir": "my-theme",
  "errors": [
    {
      "severity": "error",
      "code": "METADATA_EMPTY",
      "message": "name.txt is empty",
      "path": "name.txt"
    }
  ],
  "warnings": [
    {
      "severity": "warning",
      "code": "ARCHIVE_UNCHECKED",
      "message": "packaged alternative contents are not checked",
      "path": "alternate/dark.muxalt"
    },
    {
      "severity": "warning",
      "code": "NO_SCHEMES",
      "message": "no base scheme settings found",
      "path": ""
    }
  ],
  "stats": {
    "scheme_files": 0,
    "ini_scheme_files": 0,
    "json_scheme_files": 0,
    "splash_json_files": 0,
    "base_scheme_files": 0,
    "alternate_scheme_files": 0,
    "svg_files": 0,
    "raster_renders": 0,
    "errors": 1,
    "warnings": 2
  }
}
```

Render SVG glyph previews (`rsvg-convert` or `plutosvg` on `PATH`):

```bash
muos-theme-lint render ./my-theme/glyph --out ./previews --size 48
```

`ARCHIVE_UNCHECKED` and `JSON_UNCHECKED` are warnings, so they fail `--strict` runs with exit code `1`. A theme that ships packed `alternate/*.muxalt` archives or carries settings the linter could not evaluate fails strict validation. Unpack the alternates or simplify the JSON settings for a clean strict run.

## Exit codes

| Code | Meaning |
| :--- | :--- |
| `0` | Passed: no errors, and warnings are tolerated unless `--strict` is set |
| `1` | Errors found, or any warning under `--strict`; also a missing raster tool in `render` |
| `2` | Usage or input error, including passing `.muxthm`, `.muxzip`, or `.muxalt` file paths instead of an unpacked directory |

## GitHub Action

```yaml
name: theme-lint

on:
  push:
    paths:
      - "themes/**"
  pull_request:
    paths:
      - "themes/**"
  workflow_dispatch:

permissions:
  contents: read

jobs:
  lint:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: "3.12"
      - uses: websanya/muos-theme-lint@d0cd66e539d2546d2e8284a460db9d264e1647ba # v0.2.1
        with:
          theme-dir: ./themes/my-theme
          resolution: 640x480  # SVG raster preview size, not resolution folder selection
          strict: "false"
```

The `preview-size` input overrides `resolution` and is available on `@main`; it will ship in the next `v0.3.0` release.

Inputs:

| Input | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `theme-dir` | yes | | Path to the muOS theme directory to validate |
| `preview-size` | no | `""` | SVG raster preview size for the blank-render check (for example `640x480`); overrides `resolution` |
| `resolution` | no | `640x480` | Legacy alias for `preview-size`; not theme resolution folder selection |
| `format` | no | `text` | Output format (`text` or `json`) |
| `strict` | no | `false` | Fail on warnings as well as errors (`true`, `1`, or `yes`) |
| `no-raster` | no | `false` | Skip the optional `rsvg-convert`/`plutosvg` blank-render check (`true`, `1`, or `yes`) |

## Rule codes

| Group | Codes |
| :--- | :--- |
| Metadata and structure | `METADATA_MISSING`, `METADATA_EMPTY`, `METADATA_TOO_LARGE`, `VERSION_INCOMPATIBLE`, `UNKNOWN_RESOLUTION_DIR`, `INVALID_ACTIVE_ALT`, `NO_SCHEMES`, `INI_PARSE`, `INI_EMPTY`, `DEPRECATED_GLYPH_NAME`, `UNSAFE_SYMLINK`, `ARCHIVE_UNCHECKED` |
| INI traps | `SPELLING_RECOLOR_US`, `SPELLING_COLOUR_UK`, `UNKNOWN_INI_KEY`, `QUOTED_SEPARATOR`, `HEX_HASH_PREFIX`, `HEX_FORMAT`, `ALPHA_RANGE`, `ALPHA_TYPE`, `GRID_NAV_SINGLE_LINE`, `EXPLORE_GRID_BLANK`, `INI_AMBIGUOUS` |
| Supernova schemes | `SUPERNOVA_IGNORED_KEY`, `JSON_SHADOWED`, `JSON_PARSE`, `JSON_VALUE`, `JSON_HEX_LENGTH`, `SPLASH_VALUE`, `JSON_UNCHECKED`, `JSON_AMBIGUOUS` |
| Contrast | `LOW_CONTRAST_FOCUS`, `MED_CONTRAST_FOCUS`, `LOW_CONTRAST_GRID_FOCUS`, `MED_CONTRAST_GRID_FOCUS` |
| PlutoSVG | `PLUTOSVG_XML_PARSE`, `PLUTOSVG_MISSING_VIEWBOX`, `PLUTOSVG_INVALID_VIEWBOX`, `PLUTOSVG_UNSUPPORTED_ELEMENT`, `PLUTOSVG_EXTERNAL_REF`, `PLUTOSVG_CURRENT_COLOR`, `PLUTOSVG_EMPTY_RENDER`, `PLUTOSVG_RASTER_ERROR` |

All 43 rules with exact severities, triggers, and fixes are documented in [`docs/rules.md`](docs/rules.md). There is currently no per-rule inline ignore flag; use `--no-raster` to skip SVG preview rendering.

## Scope boundaries

- Unpacked theme directories only. Packaged `alternate/*.muxalt` archives are reported with `ARCHIVE_UNCHECKED` but not unpacked or inspected inside; `.muxthm` and `.muxzip` archives are not opened, and passing such file paths to `validate` exits with code `2` and an unpack hint.
- `validate` never writes to the theme directory; `render` writes PNG previews only to `--out`.
- Supernova JSON schemes are checked together with INI layers for each discovered resolution, screen, and alternative, following the frontend's file and key precedence. The linter accepts JSON colour syntax such as `#RRGGBB`.
- The blank-render preview uses `rsvg-convert` (librsvg) when available and falls back to `plutosvg`. Neither is guaranteed to match the on-device PlutoSVG rasteriser, so treat blank checks as indicative, not authoritative.
- The Supernova JSON field inventory (417 fields, muOS 2612) is pinned to frontend commit `c56a9eb` and is a runtime field list, not an official JSON schema.
- Theme Lab splash JSON files are recognized by their key names; their values are not evaluated as schemes.
- Packaged `.muxalt` contents, device overrides, Custom Colours, and JSON layout or style data are not evaluated.

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
mypy src
bandit -r src
```

## Related muOS projects

| Project | What it does |
| :--- | :--- |
| [muos-neoretro](https://github.com/websanya/muos-neoretro) | Dark and light themes for all 5 muOS resolutions |
| [muos-observer](https://github.com/websanya/muos-observer) | Self-hosted playtime, Wrapped cards, and Battery Lab sleep telemetry |
| [muos-theme-lint](https://github.com/websanya/muos-theme-lint) | Static linter for unpacked muOS themes (no handheld needed) |
| [muos-device-lab](https://github.com/websanya/muos-device-lab) | Live UI automation, input injection, and screenshot harness over SSH |
| [muos-sd-doctor](https://github.com/websanya/muos-sd-doctor) | Offline SD card layout and archive diagnostics (design phase) |

All active projects are indexed at [websanya.github.io](https://websanya.github.io/).

## Support

[Support muos-theme-lint on Boosty](https://boosty.to/websanya)

## License

MIT. See [LICENSE](LICENSE).
