"""PlutoSVG compatibility linter for muOS LVGL SVG glyphs.

muOS renders theme artwork with PlutoSVG (a tiny SVG subset used by LVGL
ports), so glyphs must avoid everything PlutoSVG cannot rasterise. This
module parses SVG with :mod:`xml.etree.ElementTree` - safe without
``defusedxml`` because entity expansion is impossible: ``<!ENTITY>``
declarations, DOCTYPE internal subsets, UTF-16 BOMs, non-``<?xml``
processing instructions and namespace-prefixed root elements are rejected
explicitly *before* parsing, and the tree is never serialised back out.

Checks (finding codes):

* ``PLUTOSVG_XML_PARSE``           malformed XML, non-``<svg>`` root,
  forbidden declaration (``<!ENTITY>`` or a DOCTYPE internal subset),
  UTF-16 BOM, foreign processing instruction or prefixed root element
* ``PLUTOSVG_MISSING_VIEWBOX``     no ``viewBox`` on ``<svg>``; warning
  when positive ``width``/``height`` let PlutoSVG derive a size, error
  otherwise
* ``PLUTOSVG_INVALID_VIEWBOX``     ``viewBox`` present but not four
  finite numbers with width and height > 0
* ``PLUTOSVG_UNSUPPORTED_ELEMENT`` unsupported tags (``filter``,
  ``style``, ``foreignObject``, ``script`` are errors; ``text``,
  ``tspan``, ``mask``, ``pattern``, ``marker``, ``switch``, ``a``,
  ``clipPath``, ``animate``, ``animateTransform``, ``set`` are warnings),
  fragment ``url('#id')`` paint refs, and non-PNG/JPEG base64 ``data:``
  URIs on ``<image>`` elements
* ``PLUTOSVG_EXTERNAL_REF``        ``href``/``xlink:href``/``url()``
  pointing at ``http://``, ``https://``, ``file://`` or ``//``
* ``PLUTOSVG_CURRENT_COLOR``       ``currentColor`` without an explicit
  ``color`` attribute on the element or any ancestor
* ``PLUTOSVG_EMPTY_RENDER``        optional raster check (``rsvg-convert``
  or ``plutosvg`` on PATH) whose output PNG is empty or fully
  transparent; results are deduplicated by SHA-256 of the SVG bytes
* ``PLUTOSVG_RASTER_ERROR``        warning emitted when the raster tool
  exists but fails (the check is skipped, not guessed)
"""

from __future__ import annotations

import hashlib
import math
import re
import shutil
import struct
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

from .models import Finding

UNSUPPORTED_ELEMENTS = frozenset(
    {
        "filter",
        "foreignObject",
        "script",
        "style",
        "text",
        "tspan",
        "mask",
        "pattern",
        "marker",
        "switch",
        "a",
        "clipPath",
        "animate",
        "animateTransform",
        "set",
    }
)

_UNSUPPORTED_ERROR_ELEMENTS = frozenset({"filter", "style", "foreignObject", "script"})
_UNSUPPORTED_WARNING_ELEMENTS = frozenset(
    {
        "text",
        "tspan",
        "mask",
        "pattern",
        "marker",
        "switch",
        "a",
        "clipPath",
        "animate",
        "animateTransform",
        "set",
    }
)

_PAINT_ATTRIBUTES = frozenset({"fill", "stroke", "stop-color", "style"})

_MAX_SVG_BYTES = 4 * 1024 * 1024
_MAX_PNG_RAW_BYTES = 32 * 1024 * 1024

_ENTITY_RE = re.compile(r"<!\s*ENTITY\b", re.IGNORECASE)
_DOCTYPE_INTERNAL_RE = re.compile(r"<!\s*DOCTYPE[^>\[]*\[", re.IGNORECASE | re.DOTALL)
_PI_RE = re.compile(r"<\?\s*([^\s?>]+)")
_URL_RE = re.compile(r"url\(\s*(['\"]?)([^)'\"]+)\1\s*\)", re.IGNORECASE)
_VAR_NO_FALLBACK_RE = re.compile(r"var\(\s*--[^,)]+\s*\)", re.IGNORECASE)
_LENGTH_RE = re.compile(r"([+-]?(?:\d+\.?\d*|\.\d+))(px|pt|%)?")

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_COLOR_TYPE_BPP = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def _local_name(tag: str) -> str:
    """Strip the ``{namespace}`` prefix from an element/attribute name."""
    return tag.rsplit("}", 1)[-1]


# -- XML parsing ---------------------------------------------------------------


def _root_element_name(text: str) -> str | None:
    """Return the raw name of the first real element, skipping PIs and ``<!...>``."""
    position = 0
    length = len(text)
    while position < length:
        start = text.find("<", position)
        if start < 0:
            return None
        if text.startswith("<?", start) or text.startswith("<!", start):
            end = text.find(">", start + 2)
            if end < 0:
                return None
            position = end + 1
            continue
        cursor = start + 1
        while cursor < length and text[cursor] not in " \t\r\n/>":
            cursor += 1
        return text[start + 1: cursor]
    return None


def read_svg_root(path: str | Path) -> tuple[ET.Element | None, list[Finding]]:
    """Parse an SVG file defensively.

    Returns ``(root, findings)``; ``root`` is ``None`` when the file could
    not be parsed or contained a forbidden declaration.
    """
    path = Path(path)
    try:
        st = path.stat()
    except OSError as exc:
        return None, [
            Finding("error", "PLUTOSVG_XML_PARSE", f"cannot stat file: {exc}", str(path))
        ]
    if st.st_size > _MAX_SVG_BYTES:
        return None, [
            Finding(
                "error",
                "PLUTOSVG_XML_PARSE",
                f"SVG exceeds {_MAX_SVG_BYTES} byte limit ({st.st_size} bytes)",
                str(path),
            )
        ]
    try:
        raw = path.read_bytes()
    except OSError as exc:
        return None, [
            Finding("error", "PLUTOSVG_XML_PARSE", f"cannot read file: {exc}", str(path))
        ]

    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return None, [
            Finding(
                "error",
                "PLUTOSVG_XML_PARSE",
                "UTF-16 BOM detected; PlutoSVG expects UTF-8 (or plain ASCII) SVG",
                str(path),
            )
        ]

    text = raw.decode("utf-8", "replace")

    if _ENTITY_RE.search(text):
        return None, [
            Finding(
                "error",
                "PLUTOSVG_XML_PARSE",
                "forbidden <!ENTITY> declaration (PlutoSVG's XML parser "
                "expands nothing; remove entity declarations)",
                str(path),
            )
        ]
    if _DOCTYPE_INTERNAL_RE.search(text):
        return None, [
            Finding(
                "error",
                "PLUTOSVG_XML_PARSE",
                "forbidden DOCTYPE internal subset (strip the [...] block; "
                "a plain <!DOCTYPE ...> without ENTITY or [ is accepted)",
                str(path),
            )
        ]
    for match in _PI_RE.finditer(text):
        target = match.group(1)
        if target.lower() != "xml":
            return None, [
                Finding(
                    "error",
                    "PLUTOSVG_XML_PARSE",
                    f"unsupported processing instruction <?{target} ...> "
                    "(only the <?xml ...?> declaration is allowed)",
                    str(path),
                )
            ]
    root_name = _root_element_name(text)
    if root_name is not None and ":" in root_name:
        return None, [
            Finding(
                "error",
                "PLUTOSVG_XML_PARSE",
                f"root element <{root_name}> uses a namespace prefix; "
                "PlutoSVG requires a plain <svg> root",
                str(path),
            )
        ]

    try:
        # Full-file declaration checks and the 4 MiB cap are enforced above.
        root = ET.fromstring(text)  # nosec B314
    except ET.ParseError as exc:
        return None, [
            Finding(
                "error",
                "PLUTOSVG_XML_PARSE",
                f"malformed XML: {exc}",
                str(path),
            )
        ]

    if _local_name(root.tag) != "svg":
        return None, [
            Finding(
                "error",
                "PLUTOSVG_XML_PARSE",
                f"root element is <{_local_name(root.tag)}>, expected <svg>",
                str(path),
            )
        ]
    return root, []


# -- structural checks ----------------------------------------------------------


def _parse_length(value: str) -> float | None:
    """Parse an SVG length with optional px/pt/% unit; None when malformed."""
    match = _LENGTH_RE.fullmatch(value.strip())
    if not match:
        return None
    try:
        number = float(match.group(1))
    except ValueError:
        return None
    if not math.isfinite(number):
        return None
    return number


def _viewbox_is_valid(value: str) -> bool:
    parts = [part for part in re.split(r"[\s,]+", value.strip()) if part]
    if len(parts) != 4:
        return False
    try:
        numbers = [float(part) for part in parts]
    except ValueError:
        return False
    return (
        all(math.isfinite(number) for number in numbers)
        and numbers[2] > 0
        and numbers[3] > 0
    )


def lint_svg_tree(path: str | Path) -> list[Finding]:
    """Run every PlutoSVG compatibility check on one SVG file.

    This is the entry point :mod:`rules` calls for each ``*.svg`` in a
    theme. Findings carry ``path`` set to ``str(path)`` as given.
    """
    path = Path(path)
    shown = str(path)
    root, findings = read_svg_root(path)
    if root is None:
        return findings

    viewbox = root.attrib.get("viewBox")
    if viewbox is not None:
        if not _viewbox_is_valid(viewbox):
            findings.append(
                Finding(
                    "warning",
                    "PLUTOSVG_INVALID_VIEWBOX",
                    f"viewBox {viewbox!r} must be four finite numbers with "
                    "width and height > 0",
                    shown,
                )
            )
    else:
        width = _parse_length(root.attrib["width"]) if "width" in root.attrib else None
        height = _parse_length(root.attrib["height"]) if "height" in root.attrib else None
        if (
            width is not None
            and height is not None
            and width > 0
            and height > 0
        ):
            findings.append(
                Finding(
                    "warning",
                    "PLUTOSVG_MISSING_VIEWBOX",
                    "<svg> has no viewBox but positive width/height let "
                    "PlutoSVG derive a size; add viewBox for predictable "
                    "scaling",
                    shown,
                )
            )
        else:
            findings.append(
                Finding(
                    "error",
                    "PLUTOSVG_MISSING_VIEWBOX",
                    "<svg> has no viewBox attribute and no positive "
                    "width/height; PlutoSVG cannot scale it",
                    shown,
                )
            )

    unsupported_errors: dict[str, int] = {}
    unsupported_warnings: dict[str, int] = {}
    external_refs: list[str] = []
    fragment_refs: list[str] = []
    var_refs: list[str] = []
    data_image_refs: list[str] = []
    current_color: list[str] = []

    stack: list[tuple[ET.Element, str | None]] = [(root, None)]
    while stack:
        element, color = stack.pop()
        if not isinstance(element.tag, str):
            continue
        tag = _local_name(element.tag)
        if tag in _UNSUPPORTED_ERROR_ELEMENTS:
            unsupported_errors[tag] = unsupported_errors.get(tag, 0) + 1
        elif tag in _UNSUPPORTED_WARNING_ELEMENTS:
            unsupported_warnings[tag] = unsupported_warnings.get(tag, 0) + 1

        attributes = list(element.attrib.items())
        new_color = color
        for attr, value in attributes:
            if _local_name(attr).lower() == "color":
                candidate = value.strip()
                if candidate and candidate.lower() != "currentcolor":
                    new_color = candidate

        for attr, value in attributes:
            attr_local = _local_name(attr)
            attr_low = attr_local.lower()
            lowered = value.lower()
            if "currentcolor" in lowered and new_color is None:
                current_color.append(f"<{tag} {attr_local}>")
            stripped = value.strip()
            low = stripped.lower()
            if attr_low == "href" and stripped:
                if low.startswith("#"):
                    pass
                elif low.startswith("data:"):
                    if tag == "image" and not (
                        low.startswith("data:image/png")
                        or low.startswith("data:image/jpeg")
                    ):
                        data_image_refs.append(f"<image {attr_local}={stripped[:60]!r}>")
                else:
                    external_refs.append(f"<{tag} {attr_local}={stripped!r}>")
            if "url(" in lowered:
                for quote, match in _URL_RE.findall(value):
                    target = match.strip()
                    t_low = target.lower()
                    if t_low.startswith("#"):
                        if quote and attr_low in _PAINT_ATTRIBUTES:
                            fragment_refs.append(f"<{tag} {attr_low}=url({quote}{target}{quote})>")
                    elif not t_low.startswith("data:"):
                        external_refs.append(f"<{tag} {attr_low}=url({target!r})>")
            if attr_low in _PAINT_ATTRIBUTES and "var(" in lowered:
                for var_match in _VAR_NO_FALLBACK_RE.findall(value):
                    var_refs.append(f"<{tag} {attr_low}={var_match}>")

        stack.extend((child, new_color) for child in element)

    if unsupported_errors:
        rendered = ", ".join(
            f"<{tag}> x{count}" for tag, count in sorted(unsupported_errors.items())
        )
        findings.append(
            Finding(
                "error",
                "PLUTOSVG_UNSUPPORTED_ELEMENT",
                f"elements PlutoSVG cannot render: {rendered}",
                shown,
            )
        )
    if unsupported_warnings:
        rendered = ", ".join(
            f"<{tag}> x{count}" for tag, count in sorted(unsupported_warnings.items())
        )
        findings.append(
            Finding(
                "warning",
                "PLUTOSVG_UNSUPPORTED_ELEMENT",
                f"elements PlutoSVG may drop or only partially render: {rendered}",
                shown,
            )
        )

    paint_issues: list[str] = []
    if fragment_refs:
        sample = ", ".join(fragment_refs[:5])
        more = f" (+{len(fragment_refs) - 5} more)" if len(fragment_refs) > 5 else ""
        paint_issues.append(f"fragment url('#id') paint refs x{len(fragment_refs)}: {sample}{more}")
    if var_refs:
        sample = ", ".join(var_refs[:5])
        more = f" (+{len(var_refs) - 5} more)" if len(var_refs) > 5 else ""
        paint_issues.append(f"fallback-less CSS var() paint refs x{len(var_refs)}: {sample}{more}")
    if data_image_refs:
        sample = ", ".join(data_image_refs[:5])
        more = f" (+{len(data_image_refs) - 5} more)" if len(data_image_refs) > 5 else ""
        paint_issues.append(
            f"non-PNG/JPEG base64 data: URIs on <image> x{len(data_image_refs)}: {sample}{more}"
        )
    if paint_issues:
        findings.append(
            Finding(
                "warning",
                "PLUTOSVG_UNSUPPORTED_ELEMENT",
                "; ".join(paint_issues),
                shown,
            )
        )

    if external_refs:
        sample = ", ".join(external_refs[:5])
        more = f" (+{len(external_refs) - 5} more)" if len(external_refs) > 5 else ""
        findings.append(
            Finding(
                "error",
                "PLUTOSVG_EXTERNAL_REF",
                f"external href reference(s) x{len(external_refs)}: {sample}{more}",
                shown,
            )
        )

    if current_color:
        sample = ", ".join(current_color[:5])
        more = (
            f" (+{len(current_color) - 5} more)"
            if len(current_color) > 5
            else ""
        )
        findings.append(
            Finding(
                "warning",
                "PLUTOSVG_CURRENT_COLOR",
                f"currentColor usage x{len(current_color)} with no explicit "
                f"color attribute on the element or an ancestor (renders "
                f"black in PlutoSVG): {sample}{more}",
                shown,
            )
        )

    return findings


# -- optional raster check -------------------------------------------------------


def find_raster_tool() -> str | None:
    """Return the path of ``rsvg-convert`` or ``plutosvg`` if on PATH."""
    for name in ("rsvg-convert", "plutosvg"):
        found = shutil.which(name)
        if found:
            return found
    return None


def _check_svg_for_raster(path: Path) -> str | None:
    """Guards applied before invoking the external raster tool."""
    if path.is_symlink():
        return "symlink SVG skipped before raster check"
    try:
        size = path.stat().st_size
    except OSError as exc:
        return f"cannot stat file: {exc}"
    if size > _MAX_SVG_BYTES:
        return f"SVG exceeds {_MAX_SVG_BYTES} byte limit ({size} bytes)"
    return None


def render_svg(
    svg_path: str | Path,
    out_png: str | Path,
    size: int = 48,
    tool: str | None = None,
    timeout: int = 20,
) -> tuple[bool, str]:
    """Rasterise one SVG to PNG. Returns ``(ok, error_message)``."""
    svg_path = Path(svg_path)
    out_png = Path(out_png)
    tool = tool or find_raster_tool()
    if not tool:
        return False, "no raster tool found (install rsvg-convert or plutosvg)"
    guard = _check_svg_for_raster(svg_path)
    if guard is not None:
        return False, guard
    if Path(tool).name.startswith("rsvg"):
        argv = [
            tool,
            "--width",
            str(size),
            "--height",
            str(size),
            str(svg_path),
            "-o",
            str(out_png),
        ]
    else:
        argv = [tool, str(svg_path), str(out_png)]
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return False, f"{Path(tool).name} timed out after {timeout}s"
    except OSError as exc:
        return False, f"failed to run {Path(tool).name}: {exc}"
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        return False, f"{Path(tool).name} exited {proc.returncode}: {detail[:300]}"
    if not out_png.exists() or out_png.stat().st_size == 0:
        return False, f"{Path(tool).name} produced no output"
    return True, ""


def render_svg_dir(
    svg_dir: str | Path,
    out_dir: str | Path,
    size: int = 48,
    timeout: int = 20,
) -> list[dict]:
    """Batch-preview helper: rasterise every ``*.svg`` under ``svg_dir``.

    ``.svg`` is matched case-insensitively. Output PNGs mirror the input
    tree under ``out_dir``. Returns one result dict per SVG::

        {"svg": Path, "png": Path, "status": "ok"|"blank"|"error", "error": str}

    ``status`` is ``"blank"`` when the tool succeeded but the PNG is empty
    or every pixel is fully transparent, ``"error"`` when rasterisation
    itself failed (the ``error`` field carries the reason). Raises
    :exc:`NotADirectoryError` when ``svg_dir`` does not exist.
    """
    svg_dir = Path(svg_dir)
    out_dir = Path(out_dir)
    if not svg_dir.is_dir():
        raise NotADirectoryError(f"svg directory not found: {svg_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    candidates = sorted(
        path
        for path in svg_dir.rglob("*")
        if path.name.lower().endswith(".svg") and (path.is_file() or path.is_symlink())
    )
    results: list[dict] = []
    for path in candidates:
        rel = path.relative_to(svg_dir).with_suffix(".png")
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        guard = _check_svg_for_raster(path)
        if guard is not None:
            results.append({"svg": path, "png": dest, "status": "error", "error": guard})
            continue
        ok, error = render_svg(path, dest, size=size, timeout=timeout)
        if not ok:
            results.append({"svg": path, "png": dest, "status": "error", "error": error})
            continue
        blank, reason = png_is_blank(dest.read_bytes())
        if blank:
            results.append({"svg": path, "png": dest, "status": "blank", "error": reason})
            continue
        results.append({"svg": path, "png": dest, "status": "ok", "error": ""})
    return results


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _unfilter_scanlines(raw: bytes, width: int, height: int, bpp: int) -> list[bytes]:
    stride = width * bpp
    row_bytes = stride + 1
    rows: list[bytes] = []
    prev = bytes(stride)
    offset = 0
    for _ in range(height):
        if offset + row_bytes > len(raw):
            break
        ftype = raw[offset]
        src = raw[offset + 1:offset + 1 + stride]
        offset += row_bytes
        if ftype == 0:
            cur = bytearray(src)
        elif ftype == 1:
            cur = bytearray(stride)
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                cur[i] = (src[i] + left) & 0xFF
        elif ftype == 2:
            cur = bytearray((src[i] + prev[i]) & 0xFF for i in range(stride))
        elif ftype == 3:
            cur = bytearray(stride)
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                cur[i] = (src[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            cur = bytearray(stride)
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                up = prev[i]
                up_left = prev[i - bpp] if i >= bpp else 0
                cur[i] = (src[i] + _paeth(left, up, up_left)) & 0xFF
        else:
            return []
        prev = bytes(cur)
        rows.append(prev)
    return rows


def png_is_blank(data: bytes) -> tuple[bool, str]:
    """Return ``(blank, reason)`` for a PNG.

    Blank means the image is empty/zero-sized or *every* pixel has
    alpha == 0 (RGBA/GA alpha channel, palette or grayscale/RGB ``tRNS``
    transparency). A solid opaque single-colour fill is **not** blank.
    Stdlib-only: walks chunks, inflates IDAT with a memory cap and
    reconstructs PNG scanline filters.
    """
    if data[:8] != _PNG_SIGNATURE:
        return True, "empty or undecodable PNG"

    position = 8
    ihdr: tuple[int, ...] | None = None
    plte: bytes | None = None
    trns: bytes | None = None
    idat = bytearray()
    saw_iend = False
    while position + 8 <= len(data):
        length = struct.unpack(">I", data[position:position + 4])[0]
        chunk_type = data[position + 4:position + 8]
        chunk = data[position + 8:position + 8 + length]
        position += 12 + length
        if chunk_type == b"IHDR":
            if length != 13 or len(chunk) != 13:
                return True, "empty or undecodable PNG"
            ihdr = struct.unpack(">IIBBBBB", chunk)
        elif chunk_type == b"PLTE":
            plte = chunk
        elif chunk_type == b"tRNS":
            trns = chunk
        elif chunk_type == b"IDAT":
            idat.extend(chunk)
        elif chunk_type == b"IEND":
            saw_iend = True
            break

    if ihdr is None or not idat or not saw_iend:
        return True, "no image data"

    width, height, bit_depth, color_type = ihdr[0], ihdr[1], ihdr[2], ihdr[3]
    if width <= 0 or height <= 0:
        return True, "zero-size image"
    try:
        dec = zlib.decompressobj()
        raw = dec.decompress(bytes(idat), _MAX_PNG_RAW_BYTES)
        if dec.unconsumed_tail:
            return True, "image data exceeds the decompression cap"
    except zlib.error:
        return True, "undecodable image data"
    if not raw:
        return True, "no image data"

    bpp = _COLOR_TYPE_BPP.get(color_type)
    if bpp is None:
        return True, "undecodable PNG color type"
    if bit_depth != 8:
        return False, "blank check supports 8-bit PNGs only"

    rows = _unfilter_scanlines(raw, width, height, bpp)
    if len(rows) != height:
        return True, "truncated image data"

    if color_type in (4, 6):
        alpha_index = bpp - 1
        if all(byte == 0 for row in rows for byte in row[alpha_index::bpp]):
            return True, "every pixel fully transparent"
        return False, "opaque or partially transparent image"

    if color_type == 3:
        if plte is not None and trns:
            return (
                (True, "every pixel fully transparent")
                if all(
                    row[off] < len(trns) and trns[row[off]] == 0
                    for row in rows
                    for off in range(width)
                )
                else (False, "opaque or partially transparent image")
            )
        return False, "opaque palette image"

    if color_type == 0 and trns and len(trns) >= 2:
        gray = trns[1]
        if all(byte == gray for row in rows for byte in row):
            return True, "every pixel fully transparent"
        return False, "opaque or partially transparent image"

    if color_type == 2 and trns and len(trns) >= 6:
        target = bytes((trns[1], trns[3], trns[5]))
        if all(
            row[off:off + 3] == target
            for row in rows
            for off in range(0, width * 3, 3)
        ):
            return True, "every pixel fully transparent"
        return False, "opaque or partially transparent image"

    return False, "opaque image"


class RasterCheckCache:
    """Deduplicating cache of empty-render checks keyed by SVG SHA-256."""

    def __init__(self, size: int = 48, timeout: int = 20) -> None:
        self.size = size
        self.timeout = timeout
        self._cache: dict[str, Finding | None] = {}
        self.renders = 0

    def check(self, svg_path: str | Path, display_path: str | None = None) -> Finding | None:
        """Raster-check one SVG; returns a Finding or ``None`` when clean."""
        path = Path(svg_path)
        shown = display_path if display_path is not None else str(path)
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError as exc:
            return Finding(
                "warning", "PLUTOSVG_RASTER_ERROR", f"cannot read for raster check: {exc}", shown
            )
        if digest in self._cache:
            cached = self._cache[digest]
            if cached is None:
                return None
            return Finding(cached.severity, cached.code, cached.message, shown)

        finding = self._render_and_check(path, shown)
        self._cache[digest] = finding
        return finding

    def _render_and_check(self, path: Path, shown: str) -> Finding | None:
        tool = find_raster_tool()
        renderer = Path(tool).name if tool else "plutosvg"
        with tempfile.TemporaryDirectory(prefix="muos-theme-lint-") as tmp:
            out_png = Path(tmp) / "raster.png"
            ok, error = render_svg(path, out_png, size=self.size, timeout=self.timeout)
            if not ok:
                if error.startswith("no raster tool"):
                    return None  # raster check optional; silently skip
                return Finding(
                    "warning",
                    "PLUTOSVG_RASTER_ERROR",
                    f"raster check skipped: {error}",
                    shown,
                )
            self.renders += 1
            blank, reason = png_is_blank(out_png.read_bytes())
            if blank:
                hint = (
                    "librsvg preview, not the on-device PlutoSVG renderer"
                    if renderer.startswith("rsvg")
                    else "plutosvg preview"
                )
                return Finding(
                    "error",
                    "PLUTOSVG_EMPTY_RENDER",
                    f"{renderer} preview PNG is fully transparent/blank "
                    f"({hint}): {reason}",
                    shown,
                )
            return None
