"""PlutoSVG compatibility linter for muOS LVGL SVG glyphs.

muOS renders theme artwork with PlutoSVG (a tiny SVG subset used by LVGL
ports), so glyphs must avoid everything PlutoSVG cannot rasterise. This
module parses SVG with :mod:`xml.etree.ElementTree` - safe without
``defusedxml`` because DOCTYPE/ENTITY declarations are rejected explicitly
*before* parsing, and the tree is never serialised back out.

Checks (finding codes):

* ``PLUTOSVG_XML_PARSE``          malformed XML, non-``<svg>`` root, or a
  forbidden ``DOCTYPE``/``ENTITY`` declaration
* ``PLUTOSVG_MISSING_VIEWBOX``    no ``viewBox`` attribute on ``<svg>``
* ``PLUTOSVG_UNSUPPORTED_ELEMENT`` ``<filter>``, ``<foreignObject>``,
  ``<script>``, ``<animate>``, ``<animateTransform>``, ``<set>``, ``<style>``
* ``PLUTOSVG_EXTERNAL_REF``       ``href``/``xlink:href`` pointing at
  ``http://``, ``https://``, ``file://`` or ``//``
* ``PLUTOSVG_CURRENT_COLOR``      ``currentColor`` somewhere (renders black
  in PlutoSVG)
* ``PLUTOSVG_EMPTY_RENDER``       optional raster check (``rsvg-convert`` or
  ``plutosvg`` on PATH) whose output PNG is fully transparent/blank;
  results are deduplicated by SHA-256 of the SVG bytes
* ``PLUTOSVG_RASTER_ERROR``       warning emitted when the raster tool
  exists but fails (the check is skipped, not guessed)
"""

from __future__ import annotations

import hashlib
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
        "animate",
        "animateTransform",
        "set",
        "style",
    }
)

_EXTERNAL_PREFIXES = ("http://", "https://", "file://", "//")

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_COLOR_TYPE_BPP = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}

_DOCTYPE_ENTITY_RE = re.compile(r"<!\s*(DOCTYPE|ENTITY)", re.IGNORECASE)


def _local_name(tag: str) -> str:
    """Strip the ``{namespace}`` prefix from an element/attribute name."""
    return tag.rsplit("}", 1)[-1]


# -- XML parsing ---------------------------------------------------------------


_MAX_SVG_BYTES = 4 * 1024 * 1024
_MAX_PNG_RAW_BYTES = 32 * 1024 * 1024


def _decode_svg_bytes(raw: bytes) -> str:
    if raw.startswith(b"\xff\xfe"):
        return raw.decode("utf-16-le", "replace")
    if raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16-be", "replace")
    return raw.decode("utf-8", "replace")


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

    text = _decode_svg_bytes(raw)
    if _DOCTYPE_ENTITY_RE.search(text):
        return None, [
            Finding(
                "error",
                "PLUTOSVG_XML_PARSE",
                "forbidden DOCTYPE/ENTITY declaration (PlutoSVG's XML "
                "parser rejects them; strip the internal subset)",
                str(path),
            )
        ]

    try:
        # Full-file DOCTYPE/ENTITY check and 4 MiB cap are enforced above.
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

    if "viewBox" not in root.attrib:
        findings.append(
            Finding(
                "error",
                "PLUTOSVG_MISSING_VIEWBOX",
                "<svg> has no viewBox attribute; PlutoSVG cannot scale it",
                shown,
            )
        )

    unsupported: dict[str, int] = {}
    external_refs: list[str] = []
    current_color: list[str] = []

    for element in root.iter():
        tag = _local_name(element.tag)
        if tag in UNSUPPORTED_ELEMENTS:
            unsupported[tag] = unsupported.get(tag, 0) + 1
        for attr, value in element.attrib.items():
            attr_local = _local_name(attr)
            if attr_local == "href":
                stripped = value.strip()
                lowered = stripped.lower()
                if stripped and not (lowered.startswith("#") or lowered.startswith("data:")):
                    external_refs.append(f"<{tag} {attr_local}={stripped!r}>")
            if "url(" in value.lower():
                for match in re.findall(r"url\(\s*['\"]?([^)'\"]+)['\"]?\s*\)", value, re.IGNORECASE):
                    m_low = match.strip().lower()
                    if m_low and not (m_low.startswith("#") or m_low.startswith("data:")):
                        external_refs.append(f"<{tag} {attr_local}=url({match.strip()!r})>")
            if "currentcolor" in value.lower():
                current_color.append(f"<{tag} {attr_local}>")

    if unsupported:
        rendered = ", ".join(
            f"<{tag}> x{count}" for tag, count in sorted(unsupported.items())
        )
        findings.append(
            Finding(
                "error",
                "PLUTOSVG_UNSUPPORTED_ELEMENT",
                f"elements PlutoSVG cannot render: {rendered}",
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
                "error",
                "PLUTOSVG_CURRENT_COLOR",
                f"currentColor usage x{len(current_color)} (renders black in "
                f"PlutoSVG): {sample}{more}",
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

    Output PNGs mirror the input tree under ``out_dir``. Returns one result
    dict per SVG::

        {"svg": Path, "png": Path, "status": "ok"|"blank"|"error", "error": str}

    ``status`` is ``"blank"`` when the tool succeeded but the PNG is fully
    transparent/solid, ``"error"`` when rasterisation itself failed (the
    ``error`` field carries the reason). Raises :exc:`NotADirectoryError`
    when ``svg_dir`` does not exist.
    """
    svg_dir = Path(svg_dir)
    out_dir = Path(out_dir)
    if not svg_dir.is_dir():
        raise NotADirectoryError(f"svg directory not found: {svg_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict] = []
    for path in sorted(p for p in svg_dir.rglob("*.svg") if p.is_file()):
        rel = path.relative_to(svg_dir).with_suffix(".png")
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        ok, error = render_svg(path, dest, size=size, timeout=timeout)
        if not ok:
            results.append({"svg": path, "png": dest, "status": "error", "error": error})
            continue
        if png_is_blank(dest.read_bytes()):
            results.append(
                {
                    "svg": path,
                    "png": dest,
                    "status": "blank",
                    "error": "rendered PNG is fully transparent/solid",
                }
            )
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


def png_is_blank(data: bytes) -> bool:
    """True when PNG bytes are undecodable, fully transparent or solid.

    Stdlib-only: walks chunks, inflates IDAT with a memory cap, reconstructs
    PNG scanline filters, and checks alpha / distinct pixels across the image.
    """
    if data[:8] != _PNG_SIGNATURE:
        return True

    position = 8
    ihdr: tuple[int, ...] | None = None
    idat = bytearray()
    saw_iend = False
    while position + 8 <= len(data):
        length = struct.unpack(">I", data[position:position + 4])[0]
        chunk_type = data[position + 4:position + 8]
        chunk = data[position + 8:position + 8 + length]
        position += 12 + length
        if chunk_type == b"IHDR":
            if length != 13 or len(chunk) != 13:
                return True
            ihdr = struct.unpack(">IIBBBBB", chunk)
        elif chunk_type == b"IDAT":
            idat.extend(chunk)
        elif chunk_type == b"IEND":
            saw_iend = True
            break

    if ihdr is None or not idat or not saw_iend:
        return True

    width, height, bit_depth, color_type = ihdr[0], ihdr[1], ihdr[2], ihdr[3]
    try:
        dec = zlib.decompressobj()
        raw = dec.decompress(bytes(idat), _MAX_PNG_RAW_BYTES)
        if dec.unconsumed_tail:
            return True
    except zlib.error:
        return True
    if not raw:
        return True

    bpp = _COLOR_TYPE_BPP.get(color_type)
    if bit_depth == 8 and bpp and width > 0 and height > 0:
        rows = _unfilter_scanlines(raw, width, height, bpp)
        if not rows:
            return True
        if color_type in (4, 6):
            alpha_index = bpp - 1
            if all(b == 0 for row in rows for b in row[alpha_index::bpp]):
                return True
        first_pixel: bytes | None = None
        for row in rows:
            for off in range(0, width * bpp, bpp):
                px = row[off:off + bpp]
                if first_pixel is None:
                    first_pixel = px
                elif px != first_pixel:
                    return False
        return True

    return len(set(raw[:65536])) <= 1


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
            if png_is_blank(out_png.read_bytes()):
                return Finding(
                    "error",
                    "PLUTOSVG_EMPTY_RENDER",
                    "rasterised PNG is fully transparent/blank (glyph renders "
                    "nothing on-device)",
                    shown,
                )
            return None
