"""muos-theme-lint CLI.

Subcommands:

* ``validate <theme_dir>`` - full theme lint (``--preview-size`` with
  ``--res`` kept as a backward-compatible alias, ``--format``,
  ``--strict``, ``--no-raster``)
* ``render <svg_dir> --out <dir>`` - rasterise every SVG with rsvg-convert
  or plutosvg (via :func:`muos_theme_lint.plutosvg.render_svg_dir`) and
  report blank/failed renders

Exit codes: 0 when the run is acceptable, 1 on errors (or warnings under
``--strict``), 2 on usage errors.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from . import plutosvg
from .models import LintReport
from .rules import validate_theme

EXIT_OK = 0
EXIT_FAILURE = 1
EXIT_USAGE = 2

_RES_RE = re.compile(r"^(\d+)[xX](\d+)$")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="muos-theme-lint",
        description=(
            "Static validator & PlutoSVG glyph compatibility linter for "
            "muOS themes."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser(
        "validate", help="lint a muOS theme directory"
    )
    validate.add_argument("theme_dir", help="path to the theme directory")
    validate.add_argument(
        "--preview-size",
        "--res",
        dest="preview_size",
        default="640x480",
        help=(
            "SVG raster preview size for the optional blank-render check "
            "(default: 640x480); --res is kept as an alias; does not select "
            "which theme resolution folder is validated"
        ),
    )
    validate.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="output format (default: text)",
    )
    validate.add_argument(
        "--strict",
        action="store_true",
        help="treat warnings as failures (exit 1)",
    )
    validate.add_argument(
        "--no-raster",
        action="store_true",
        help="skip the optional rsvg-convert/plutosvg empty-render check",
    )

    render = sub.add_parser(
        "render", help="rasterise SVGs to PNG and report blank renders"
    )
    render.add_argument("svg_dir", help="directory containing SVG files")
    render.add_argument("--out", required=True, help="output directory for PNGs")
    render.add_argument(
        "--size", type=int, default=48, help="raster size in px (default: 48)"
    )
    return parser


def _parse_res(value: str) -> tuple[int, int]:
    match = _RES_RE.match(value.strip())
    if not match:
        raise ValueError(f"--preview-size must look like 640x480, got {value!r}")
    return int(match.group(1)), int(match.group(2))


def _format_text(report: LintReport, theme_dir: str, strict: bool) -> str:
    lines = [f"theme: {theme_dir}"]
    for finding in report.errors:
        lines.append(f"  {finding}")
    for finding in report.warnings:
        lines.append(f"  {finding}")
    stats = " ".join(f"{key}={value}" for key, value in report.stats.items())
    lines.append(
        f"summary: {len(report.errors)} error(s), {len(report.warnings)} warning(s)"
    )
    if stats:
        lines.append(f"stats: {stats}")
    verdict = "PASSED" if report.exit_code(strict=strict) == EXIT_OK else "FAILED"
    lines.append(f"RESULT: {verdict}")
    return "\n".join(lines)


def cmd_validate(args: argparse.Namespace) -> int:
    try:
        width, height = _parse_res(args.preview_size)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    theme_path = Path(args.theme_dir)
    try:
        is_file = theme_path.is_file()
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    if is_file:
        suffix = theme_path.suffix.lower()
        if suffix in (".muxthm", ".muxzip", ".muxalt"):
            print(
                "error: muos-theme-lint checks unpacked theme directories, "
                f"not archive files ({args.theme_dir!r}); unpack the archive first",
                file=sys.stderr,
            )
        else:
            print(
                f"error: expected an unpacked theme directory, got file: {args.theme_dir!r}",
                file=sys.stderr,
            )
        return EXIT_USAGE

    raster_size = max(8, min(width, height))
    try:
        report = validate_theme(
            args.theme_dir, raster_size=raster_size, raster=not args.no_raster
        )
    except (NotADirectoryError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if args.format == "json":
        print(json.dumps(report.to_dict(strict=args.strict), indent=2, ensure_ascii=False))
    else:
        print(_format_text(report, str(Path(args.theme_dir)), args.strict))
    return report.exit_code(strict=args.strict)


def cmd_render(args: argparse.Namespace) -> int:
    svg_dir = Path(args.svg_dir)
    out_dir = Path(args.out)
    if not svg_dir.is_dir():
        print(f"error: not a directory: {svg_dir}", file=sys.stderr)
        return EXIT_USAGE
    if args.size < 1:
        print("error: --size must be >= 1", file=sys.stderr)
        return EXIT_USAGE

    tool = plutosvg.find_raster_tool()
    if not tool:
        print(
            "error: no raster tool found (install rsvg-convert or plutosvg)",
            file=sys.stderr,
        )
        return EXIT_FAILURE

    has_svg = any(
        path.suffix.lower() == ".svg" and path.is_file() for path in svg_dir.rglob("*")
    )
    if not has_svg:
        print(f"error: no SVG files under {svg_dir}", file=sys.stderr)
        return EXIT_USAGE

    results = plutosvg.render_svg_dir(svg_dir, out_dir, size=args.size)
    failures = sum(1 for result in results if result["status"] != "ok")
    for result in results:
        svg, png, status = result["svg"], result["png"], result["status"]
        if status == "ok":
            print(f"[ ok  ] {svg} -> {png}")
        elif status == "blank":
            print(f"[BLANK] {svg}: {result['error']}")
        else:
            print(f"[FAIL ] {svg}: {result['error']}")

    print(
        f"render: {len(results) - failures}/{len(results)} rendered, "
        f"{failures} failure(s) (tool: {Path(tool).name}, size: {args.size})"
    )
    return EXIT_OK if failures == 0 else EXIT_FAILURE


_HANDLERS = {"validate": cmd_validate, "render": cmd_render}


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return _HANDLERS[args.command](args)
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return EXIT_FAILURE
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
