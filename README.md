# muos-theme-lint

[![CI](https://github.com/websanya/muos-theme-lint/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/websanya/muos-theme-lint/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/websanya/muos-theme-lint)](https://github.com/websanya/muos-theme-lint/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Python: 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB)](pyproject.toml)

Static theme validator and PlutoSVG glyph compatibility linter for muOS themes, shipped as a zero-dependency Python CLI and reusable GitHub Action.

## Why

muOS renders UI themes with LVGL and PlutoSVG, which renders a subset of SVG, and parses INI schemes with strict key spelling and layout conventions. Many subtle bugs only show up after copying a `.muxthm` archive onto a handheld:

- US `RECOLOR` instead of UK `RECOLOUR`, or UK `COLOUR` outside the few keys muOS expects
- `currentColor`, `<filter>`, `<style>`, or missing `viewBox` causing glyphs to render black or blank in PlutoSVG
- `[grid] NAVIGATION_TYPE = 4` trapping single-row carousels on the first row
- Hidden grid labels without `catalogue/Folder/grid/default.png` leaving Explore Content blank
- Low contrast between focus text/icons and focus backgrounds across alternates

`muos-theme-lint` catches these issues locally and in CI before packaging.

## Quick start

```bash
pip install -e .
```

Validate a theme directory.

```bash
muos-theme-lint validate ./my-theme --res 640x480
muos-theme-lint validate ./my-theme --format json --strict
```

`--res` (and the action's `resolution` input) sets the pixel size used for the optional SVG raster preview only. It does not select which theme resolution folder is validated. Registered base resolution directories are evaluated, while unlisted `WIDTHxHEIGHT` directories emit `UNKNOWN_RESOLUTION_DIR` and alternate-only dimension directories are skipped.

Render SVG glyph previews (requires `rsvg-convert` or `plutosvg` on `PATH`).

```bash
muos-theme-lint render ./my-theme/glyph --out ./previews --size 48
```

Supernova JSON schemes are checked together with INI layers for each discovered resolution, screen and alternative. The linter follows the frontend's file and key precedence and checks effective alpha, grid navigation, focus contrast and hidden Explore labels. It accepts JSON colour syntax such as `#RRGGBB`. INI-specific spelling and colour rules remain unchanged.

Unknown or ambiguous JSON settings and combinations that cannot be evaluated produce warnings, which fail in strict mode. Packaged `.muxalt` contents, device overrides, Custom Colours and JSON layout or style data are not evaluated. Partial Theme Lab splash JSON files are recognized by their key names, and their values are not evaluated as schemes.

## GitHub Action

```yaml
- uses: websanya/muos-theme-lint@v0.2.1
  with:
    theme-dir: ./build/my-theme
    resolution: 640x480  # SVG raster preview size, not resolution folder selection
    strict: "false"
```

## Rule codes

| Group | Codes |
|---|---|
| Metadata and structure | `METADATA_MISSING`, `METADATA_EMPTY`, `METADATA_TOO_LARGE`, `VERSION_INCOMPATIBLE`, `UNKNOWN_RESOLUTION_DIR`, `INVALID_ACTIVE_ALT`, `NO_SCHEMES`, `INI_PARSE`, `INI_EMPTY`, `DEPRECATED_GLYPH_NAME`, `UNSAFE_SYMLINK`, `ARCHIVE_UNCHECKED` |
| INI traps | `SPELLING_RECOLOR_US`, `SPELLING_COLOUR_UK`, `UNKNOWN_INI_KEY`, `QUOTED_SEPARATOR`, `HEX_HASH_PREFIX`, `HEX_FORMAT`, `ALPHA_RANGE`, `ALPHA_TYPE`, `GRID_NAV_SINGLE_LINE`, `EXPLORE_GRID_BLANK`, `INI_AMBIGUOUS` |
| Supernova schemes | `SUPERNOVA_IGNORED_KEY`, `JSON_SHADOWED`, `JSON_PARSE`, `JSON_VALUE`, `JSON_HEX_LENGTH`, `SPLASH_VALUE`, `JSON_UNCHECKED`, `JSON_AMBIGUOUS` |
| Contrast | `LOW_CONTRAST_FOCUS`, `MED_CONTRAST_FOCUS`, `LOW_CONTRAST_GRID_FOCUS`, `MED_CONTRAST_GRID_FOCUS` |
| PlutoSVG | `PLUTOSVG_XML_PARSE`, `PLUTOSVG_MISSING_VIEWBOX`, `PLUTOSVG_INVALID_VIEWBOX`, `PLUTOSVG_UNSUPPORTED_ELEMENT`, `PLUTOSVG_EXTERNAL_REF`, `PLUTOSVG_CURRENT_COLOR`, `PLUTOSVG_EMPTY_RENDER`, `PLUTOSVG_RASTER_ERROR` |

## Scope boundaries

- Unpacked theme directories only. Packaged `alternate/*.muxalt` archives are reported with `ARCHIVE_UNCHECKED` but not unpacked or inspected inside; `.muxthm` and `.muxzip` archives are not opened.
- The blank-render preview uses `rsvg-convert` (librsvg) when available and falls back to `plutosvg`. Neither is guaranteed to match the on-device PlutoSVG rasteriser, so treat blank checks as indicative, not authoritative.
- The Supernova JSON field inventory (417 fields, muOS 2612) is pinned to frontend commit `c56a9eb` and is a runtime field list, not an official JSON schema.

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
mypy src
```

## Related projects

After linting a theme, use [muos-device-lab](https://github.com/websanya/muos-device-lab) to check it on a handheld. For runtime telemetry and sleep battery tracking, see [muos-observer](https://websanya.github.io/muos-observer/). For a theme built and checked with both tools, see [NeoRetro for muOS](https://websanya.github.io/muos-neoretro/). All active projects are indexed at [websanya.github.io](https://websanya.github.io/).

## Support

[Support muos-theme-lint on Boosty](https://boosty.to/websanya)

## License

MIT. See [LICENSE](LICENSE).
