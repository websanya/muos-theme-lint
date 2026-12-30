"""Cross-check muos_theme_lint.frontend_fields.FIELDS against the frontend theme.c.

Parses every ``theme_fields[]`` entry (``theme_int``, ``theme_uint``,
``theme_hex``, ``theme_str``, ``theme_float``) plus the special-case
``misc.CONTENT_WIDTH`` int, which the frontend reads outside the table, then
compares the result with the bundled inventory. Exit code is 0 only on an
exact match.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_ENTRY_RE = re.compile(
    r'\{\s*"([A-Za-z0-9_]+)"\s*,\s*"([A-Za-z0-9_]+)"\s*,[^}]*?\btheme_(int|uint|hex|str|float)(?:\s*,[^}]*)?\s*\}'
)
_TYPE_MAP = {"int": "int", "uint": "uint", "hex": "hex", "str": "str", "float": "float"}
_EXTRA_FIELDS: dict[tuple[str, str], str] = {("misc", "CONTENT_WIDTH"): "int"}

_SRC = Path(__file__).resolve().parent.parent / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from muos_theme_lint.frontend_fields import FIELDS  # noqa: E402


def _flatten(fields: dict[str, dict[str, str]]) -> dict[tuple[str, str], str]:
    return {
        (section, key): kind
        for section, field_map in fields.items()
        for key, kind in field_map.items()
    }


def parse_theme_fields(theme_c: Path) -> dict[tuple[str, str], str]:
    text = theme_c.read_text(encoding="utf-8", errors="replace")
    parsed: dict[tuple[str, str], str] = {}
    for match in _ENTRY_RE.finditer(text):
        section, key, kind = match.groups()
        parsed[(section, key)] = _TYPE_MAP[kind]
    parsed.update(_EXTRA_FIELDS)
    return parsed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="check-frontend-fields",
        description="Compare frontend_fields.FIELDS with the frontend theme.c table.",
    )
    parser.add_argument(
        "--theme-c", required=True, type=Path, help="path to the frontend theme.c source file"
    )
    args = parser.parse_args(argv)
    theme_c: Path = args.theme_c
    if not theme_c.is_file():
        print(f"error: theme.c not found: {theme_c}", file=sys.stderr)
        return 1
    try:
        parsed = parse_theme_fields(theme_c)
    except OSError as exc:
        print(f"error: cannot read {theme_c}: {exc}", file=sys.stderr)
        return 1

    expected = _flatten(FIELDS)
    missing = sorted(expected.keys() - parsed.keys())
    extra = sorted(parsed.keys() - expected.keys())
    mismatched = sorted(
        key for key in expected.keys() & parsed.keys() if expected[key] != parsed[key]
    )

    if missing:
        print(f"missing {len(missing)} field(s) in theme.c parse:")
        for section, key in missing:
            print(f"  [{section}] {key} ({expected[section, key]})")
    if extra:
        print(f"extra {len(extra)} field(s) in theme.c parse, not in FIELDS:")
        for section, key in extra:
            print(f"  [{section}] {key} ({parsed[section, key]})")
    if mismatched:
        print(f"type mismatch on {len(mismatched)} field(s):")
        for section, key in mismatched:
            print(f"  [{section}] {key}: FIELDS={expected[section, key]} theme.c={parsed[section, key]}")

    differences = len(missing) + len(extra) + len(mismatched)
    if differences == 0:
        print(f"OK: {len(expected)} fields match across {len(FIELDS)} sections")
        return 0
    print(f"FAIL: {differences} difference(s)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
