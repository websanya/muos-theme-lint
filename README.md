# muos-theme-lint

Static theme validator and PlutoSVG glyph compatibility linter for muOS themes, shipped as a zero-dependency Python CLI and reusable GitHub Action.

## Why

muOS renders UI themes with LVGL and PlutoSVG (a lightweight SVG subset) and parses INI schemes with strict key spelling and layout conventions. Many subtle bugs only show up after copying a `.muxthm` archive onto a handheld:
- US `RECOLOR` instead of UK `RECOLOUR`, or UK `COLOUR` outside the few keys muOS expects
- `currentColor`, `<filter>`, `<style>`, or missing `viewBox` causing glyphs to render black or blank in PlutoSVG
- `[grid] NAVIGATION_TYPE = 4` trapping single-row carousels on the first row
- Hidden grid labels without `catalogue/Folder/grid/default.png` leaving Explore Content blank
- Low contrast between focus text/icons and focus backgrounds across alternates

`muos-theme-lint` catches these issues locally and in CI before packaging.

## Quick Start

```bash
pip install -e .
```

Validate a theme directory:

```bash
muos-theme-lint validate ./my-theme --res 640x480
muos-theme-lint validate ./my-theme --format json --strict
```

Render SVG glyph previews (requires `rsvg-convert` or `plutosvg` on `PATH`):

```bash
muos-theme-lint render ./my-theme/glyph --out ./previews --size 48
```

## GitHub Action

```yaml
- uses: websanya/muos-theme-lint@v0.1.0
  with:
    theme-dir: ./build/my-theme
    resolution: 640x480
    strict: "false"
```

## Rule Codes

- **Metadata & Structure:** `MISSING_META`, `EMPTY_META`, `INVALID_ACTIVE_ALT`, `NO_SCHEMES`, `INI_PARSE_ERROR`, `DEPRECATED_GLYPH_NAME`
- **INI Traps:** `SPELLING_RECOLOR_US`, `SPELLING_COLOUR_UK`, `QUOTED_SEPARATOR`, `HEX_HASH_PREFIX`, `HEX_FORMAT`, `ALPHA_RANGE`, `ALPHA_TYPE`, `GRID_NAV_SINGLE_LINE`, `EXPLORE_GRID_BLANK`
- **Contrast:** `LOW_CONTRAST_FOCUS`, `MED_CONTRAST_FOCUS`, `LOW_CONTRAST_GRID_FOCUS`, `MED_CONTRAST_GRID_FOCUS`
- **PlutoSVG:** `PLUTOSVG_XML_PARSE`, `PLUTOSVG_MISSING_VIEWBOX`, `PLUTOSVG_UNSUPPORTED_ELEMENT`, `PLUTOSVG_EXTERNAL_REF`, `PLUTOSVG_CURRENT_COLOR`, `PLUTOSVG_EMPTY_RENDER`

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
mypy src
```

## Ecosystem

Part of a small muOS developer toolkit:
- `muos-theme-lint`: static theme & PlutoSVG glyph validator before installation.
- [`muos-device-lab`](https://github.com/websanya/muos-device-lab): automated real-hardware E2E QA on the handheld.
- [`muos-observer`](https://github.com/websanya/muos-observer): runtime telemetry, Battery Lab, and playtime monitoring.

## License

MIT. See [LICENSE](LICENSE).
