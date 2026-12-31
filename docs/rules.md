# Rule codes

Reference for all 43 rule codes emitted by `muos-theme-lint validate` and `muos-theme-lint render`, grouped by area.

## Severity and `--strict`

`error` findings fail the run by default. `warning` findings pass by default, but `--strict` turns every warning into a failure with exit code `1`. That includes `ARCHIVE_UNCHECKED` (packaged `alternate/*.muxalt` archives whose contents are not inspected) and `JSON_UNCHECKED` (JSON settings the linter could not evaluate), so themes with packed alternates or unevaluated JSON settings fail `--strict` runs until those are resolved.

Codes with condition-dependent severities are listed per condition in the tables below.

## Metadata and structure

| Code | Severity | Trigger | How to fix |
| :--- | :--- | :--- | :--- |
| `METADATA_MISSING` | `error` for `name.txt` and `version.txt`, `warning` for optional `credits.txt` | Required or optional metadata file is missing or cannot be read | Add the file. `credits.txt` is optional, so its warning only fails `--strict` runs |
| `METADATA_EMPTY` | `error` for `name.txt` and `version.txt`, `warning` for optional `credits.txt` | Metadata file exists but contains only whitespace | Put content in the file |
| `METADATA_TOO_LARGE` | `error` for `name.txt` and `version.txt`, `warning` for optional `credits.txt` | Metadata file exceeds the `1 MiB` (`1,048,576` bytes) limit | Trim the file below `1 MiB` (`1,048,576` bytes) |
| `VERSION_INCOMPATIBLE` | `warning` | First line of `version.txt` does not start with a known `KNOWN_MUOS_VERSION_PREFIXES` entry (`2612_SUPERNOVA`, `2612.0_SUPERNOVA`, `2606.0_ANDROMEDA`, `2601.2_MIDNIGHT_JACARANDA`, `2601.1_FUNKY_JACARANDA`, `2601.0_JACARANDA`, `2508.4_LOOSE_GOOSE`, `2508.3_GOLDEN_GOOSE`, `2508.2_SILLY_GOOSE`, `2508.1_CANADA_GOOSE`, `2508.0_GOOSE`, `Edge`) | Start the first line with a known muOS version number |
| `UNKNOWN_RESOLUTION_DIR` | `warning` | A `WIDTHxHEIGHT` directory is not a registered muOS resolution and is skipped | Remove the directory or move schemes into a registered resolution directory. Registered base resolution directories are evaluated, alternate-only dimension directories are skipped |
| `INVALID_ACTIVE_ALT` | `error` | `active.txt` exceeds the `1 MiB` (`1,048,576` bytes) limit, is unreadable, or references an alternate with a path prefix or `.ini`/`.json`/`.muxalt` suffix, or the target `alternate/<name>.ini`, `.json`, or `.muxalt` does not exist | Put the bare alternate name on line 1 of `active.txt` (runtime `theme.c` reads line 1 only), with no path prefix or scheme suffix, and make sure the alternate file exists |
| `NO_SCHEMES` | `warning` | No base scheme settings found anywhere in the theme | Add at least one INI or JSON scheme file with settings |
| `INI_PARSE` | `error` | INI file exceeds the `1 MiB` (`1,048,576` bytes) limit, cannot be read, or fails to parse with strict case-sensitive `=`-only syntax | Fix the INI syntax. Use `key=value` under `[section]` headers |
| `INI_EMPTY` | `warning` | Scheme file has no sections | Add at least one `[section]` with keys |
| `DEPRECATED_GLYPH_NAME` | `warning` | `glyph/muxlaunch/favourite.svg` exists | Rename it to `collection.svg`, which muOS uses |
| `UNSAFE_SYMLINK` | `error` | A symlink is found among metadata, `active.txt`, INI files, SVG files, or directories, or a path resolves outside the theme root | Replace symlinks with regular files and directories inside the theme |
| `ARCHIVE_UNCHECKED` | `warning` | A packaged `alternate/*.muxalt` archive exists. Its contents are not unpacked or inspected | Unpack the alternate so it gets checked, or accept the warning. It fails `--strict` runs |

## INI traps

| Code | Severity | Trigger | How to fix |
| :--- | :--- | :--- | :--- |
| `SPELLING_RECOLOR_US` | `error` | Key uses US `RECOLOR` | Rename the key to UK `RECOLOUR`, which muOS requires |
| `SPELLING_COLOUR_UK` | `error` | Key uses UK `COLOUR` outside the few keys muOS expects | Use US `COLOR` everywhere except `RECOLOUR`, `ROLL`, `COUNTER`, and `SHADOW` keys |
| `UNKNOWN_INI_KEY` | `warning` | `[section] key` is not a known frontend scheme field | Remove the key or rename it to a known field |
| `QUOTED_SEPARATOR` | `error` | Separator value such as `COUNTER_TEXT_SEPARATOR` is wrapped in quotes. muOS prints the literal quotes | Drop the surrounding quotes |
| `HEX_HASH_PREFIX` | `error` | Color value includes a `#` prefix | Use bare 6-digit hex `RRGGBB`. muOS expects no prefix |
| `HEX_FORMAT` | `error` | Color value is not a 6-digit hex color | Use `RRGGBB` |
| `ALPHA_RANGE` | `error` | `*_ALPHA` or `*_ALPHA_FOCUS` is outside 0..255 | Clamp the value to 0..255 |
| `ALPHA_TYPE` | `error` | `*_ALPHA` or `*_ALPHA_FOCUS` is not an integer | Use an integer value |
| `GRID_NAV_SINGLE_LINE` | `error` | `[grid] NAVIGATION_TYPE=4` expects two even rows, so a single-row or odd-row grid traps navigation on the first row. Disabled grids (`ROW_COUNT=0` or `COLUMN_COUNT=0`) are skipped | Use a navigation type that fits the row count, or add rows to the grid |
| `EXPLORE_GRID_BLANK` | `error` | Cell labels are hidden but no `catalogue/Folder/grid/default.*` image exists | Provide the grid image or stop hiding cell labels |
| `INI_AMBIGUOUS` | `warning` | Multiple case variants of the same `.ini` name exist, for example `Theme.ini` and `theme.ini` | Keep a single filename casing |

## Supernova schemes

| Code | Severity | Trigger | How to fix |
| :--- | :--- | :--- | :--- |
| `SUPERNOVA_IGNORED_KEY` | `warning` | INI key is ignored on Supernova 2612, including `[counter] COUNTER_ENABLED` | Remove the key or use the replacement named in the message. Visibility is controlled by alpha values |
| `JSON_SHADOWED` | `warning` | A resolution JSON replaces a root scheme without providing settings | Merge the settings into the root scheme or remove the redundant JSON file |
| `JSON_PARSE` | `error` | Theme JSON exceeds the `1 MiB` (`1,048,576` bytes) limit, cannot be read, has duplicate keys, or fails to parse | Fix the JSON syntax and remove duplicate keys |
| `JSON_VALUE` | `error` | Invalid value for a `[section] key` setting | Use a value the frontend accepts for that field |
| `JSON_HEX_LENGTH` | `warning` | Hex digits for a `[section] key` have a length other than 6 after stripping the optional `#` or `0x` prefix | Use exactly 6 hex digits |
| `SPLASH_VALUE` | `warning` | A Theme Lab splash JSON file (roles `bootlogo`, `reboot`, `shutdown`, `charge`, `load`, `reset` at theme root or `alternate/`) is empty, has an unknown key, or carries a value outside integer 0..255 or 6 hex digits with optional `#` for alpha and colour keys | Fix the key names and values. Splash values are only shape-checked, not evaluated as schemes |
| `JSON_UNCHECKED` | `warning` | A setting could not be evaluated: scheme is not an object, more than 64 scheme sections, unknown or invalid section, section too deeply nested, section exceeds frontend limits (too many leaves or oversized key names), unknown settings in `[section]`, invalid or unknown module or document fields, alternative has no loaded base scheme, or too many effective scheme combinations | Simplify or reshape the JSON so the linter can evaluate every setting |
| `JSON_AMBIGUOUS` | `warning` | Ambiguous `[section] key` with no clear winning value | Make the value unambiguous with a single source or explicit precedence |

## Contrast

Contrast checks are alpha-aware: focus text with alpha `0` is skipped, and a focus background with alpha below `128` is evaluated against the effective `[background] BACKGROUND`.

| Code | Severity | Trigger | How to fix |
| :--- | :--- | :--- | :--- |
| `LOW_CONTRAST_FOCUS` | `error` | Focus text or icon contrast against the focus background is below 3:1 | Raise the contrast ratio to at least 3:1 |
| `MED_CONTRAST_FOCUS` | `warning` | Focus text or icon contrast against the focus background is at least 3.0:1 but below 4.5:1 | Raise the contrast ratio toward 4.5:1 |
| `LOW_CONTRAST_GRID_FOCUS` | `error` | Same as `LOW_CONTRAST_FOCUS`, measured on grid cells | Raise the contrast ratio to at least 3:1 |
| `MED_CONTRAST_GRID_FOCUS` | `warning` | Same as `MED_CONTRAST_FOCUS` (at least 3.0:1 but below 4.5:1), measured on grid cells | Raise the contrast ratio toward 4.5:1 |

## PlutoSVG

The blank-render preview is optional. `--no-raster` skips it, which also skips `PLUTOSVG_EMPTY_RENDER` and `PLUTOSVG_RASTER_ERROR`.

| Code | Severity | Trigger | How to fix |
| :--- | :--- | :--- | :--- |
| `PLUTOSVG_XML_PARSE` | `error` | SVG cannot be read, exceeds the `4 MiB` (`4,194,304` bytes) limit, starts with a UTF-16 BOM, contains a forbidden `<!ENTITY>` declaration or DOCTYPE internal subset (`[...]`), uses a processing instruction other than `<?xml`, has a root element with a namespace prefix, is malformed XML, or has a root that is not `<svg>`. A plain `<!DOCTYPE>` without `<!ENTITY>` or an internal subset is allowed | Save the file as UTF-8 (or plain ASCII) SVG and remove the forbidden constructs |
| `PLUTOSVG_MISSING_VIEWBOX` | `warning` when positive `width` and `height` exist, `error` otherwise | `<svg>` has no `viewBox` attribute | Add `viewBox="min-x min-y width height"`. Positive `width` and `height` let PlutoSVG infer the box, which is why that case downgrades to a warning |
| `PLUTOSVG_INVALID_VIEWBOX` | `warning` | `viewBox` is present but is not four finite numbers | Give four finite numbers in the correct order |
| `PLUTOSVG_UNSUPPORTED_ELEMENT` | `error` for elements PlutoSVG cannot render (`<filter>`, `<style>`, `<script>`, `<foreignObject>`, `<image>`); `warning` for elements it may drop or only partially render (`<text>`, `<tspan>`, `<mask>`, `<pattern>`, `<marker>`, `<switch>`, `<a>`, `<clipPath>`, `<animate>`, `<animateTransform>`, `<set>`) and for paint issues | SVG uses unrenderable elements, partially supported elements, or problematic paint constructs | Remove unrenderable elements. Replace partially supported elements and paint constructs with plain shapes and paths |
| `PLUTOSVG_EXTERNAL_REF` | `error` | External `href` reference outside the case-insensitive allowlist (`#fragment` and `data:` only, including `url(...)` attributes) | Inline the resource as `data:` or drop the external reference |
| `PLUTOSVG_CURRENT_COLOR` | `warning` | `currentColor` is used with no explicit resolvable ancestor `color` | Set `color` on an ancestor element, or replace `currentColor` with an explicit colour |
| `PLUTOSVG_EMPTY_RENDER` | `error` | The rasterised preview PNG, rendered with `rsvg-convert` or `plutosvg` and named in the message, is fully transparent or blank. Results are SHA-256 deduplicated | Fix the SVG so it renders visible content. A blank preview often means PlutoSVG-incompatible constructs |
| `PLUTOSVG_RASTER_ERROR` | `warning` | Raster check is skipped: the renderer failed, the file cannot be read, or a symlinked or oversized (over `4 MiB` / `4,194,304` bytes) SVG was rejected before invoking the external tool | Inspect the glyph manually, or install a working rasteriser. Replace symlinks with regular files or reduce the SVG below `4 MiB` (`4,194,304` bytes) |
