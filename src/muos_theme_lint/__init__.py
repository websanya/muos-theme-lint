"""muos-theme-lint - static validator & PlutoSVG glyph linter for muOS themes."""

from .models import Finding, LintReport
from .plutosvg import (
    RasterCheckCache,
    find_raster_tool,
    lint_svg_tree,
    png_is_blank,
    render_svg,
    render_svg_dir,
)
from .rules import contrast_ratio, parse_hex_color, validate_theme

__version__ = "0.1.1"

__all__ = [
    "Finding",
    "LintReport",
    "RasterCheckCache",
    "contrast_ratio",
    "find_raster_tool",
    "lint_svg_tree",
    "parse_hex_color",
    "png_is_blank",
    "render_svg",
    "render_svg_dir",
    "validate_theme",
    "__version__",
]
