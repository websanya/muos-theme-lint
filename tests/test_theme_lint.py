from __future__ import annotations

import json
from pathlib import Path

import pytest

from muos_theme_lint import (
    contrast_ratio,
    lint_svg_tree,
    validate_theme,
)
from muos_theme_lint.cli import main


def _write_minimal_valid_theme(root: Path) -> None:
    (root / "name.txt").write_text("Demo Theme\n", encoding="utf-8")
    (root / "version.txt").write_text("1.0.0\n", encoding="utf-8")
    (root / "credits.txt").write_text("Author\n", encoding="utf-8")
    scheme = root / "scheme"
    scheme.mkdir(parents=True, exist_ok=True)
    (scheme / "global.ini").write_text(
        "[background]\nBACKGROUND = 10141C\nBACKGROUND_ALPHA = 255\n"
        "[list]\nLIST_DEFAULT_TEXT = E2E8F0\nLIST_FOCUS_BACKGROUND = F59E0B\nLIST_FOCUS_TEXT = 0B0F17\n"
        "[misc]\nCOUNTER_TEXT_SEPARATOR = /\n",
        encoding="utf-8",
    )
    glyph = root / "glyph" / "muxlaunch"
    glyph.mkdir(parents=True, exist_ok=True)
    (glyph / "explore.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        '<rect x="2" y="2" width="20" height="20" fill="#FFFFFF"/></svg>',
        encoding="utf-8",
    )


def test_valid_theme_passes(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    report = validate_theme(tmp_path, raster=False)
    assert report.ok is True
    assert report.errors == []
    assert report.warnings == []


def test_ini_spelling_and_format_traps(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text(
        "[background]\nBACKGROUND = #10141C\nBACKGROUND_ALPHA = 999\n"
        "[list]\nLIST_FOCUS_IMAGE_RECOLOR = FFFFFF\nLIST_DEFAULT_COLOUR = E2E8F0\n"
        "LIST_FOCUS_BACKGROUND = F59E0B\nLIST_FOCUS_TEXT = F4A210\n"
        "[misc]\nCOUNTER_TEXT_SEPARATOR = \"/\"\n"
        "[grid]\nNAVIGATION_TYPE = 4\nROW_COUNT = 1\nCOLUMN_COUNT = 4\n",
        encoding="utf-8",
    )
    report = validate_theme(tmp_path, raster=False)
    codes = {f.code for f in report.errors}
    assert "HEX_HASH_PREFIX" in codes
    assert "ALPHA_RANGE" in codes
    assert "SPELLING_RECOLOR_US" in codes
    assert "SPELLING_COLOUR_UK" in codes
    assert "QUOTED_SEPARATOR" in codes
    assert "GRID_NAV_SINGLE_LINE" in codes
    assert "LOW_CONTRAST_FOCUS" in codes


def test_plutosvg_security_and_compatibility_checks(tmp_path: Path) -> None:
    xxe = tmp_path / "xxe.svg"
    xxe.write_text('<!DOCTYPE svg [<!ENTITY x "1">]><svg viewBox="0 0 10 10"/>', encoding="utf-8")
    novb = tmp_path / "novb.svg"
    novb.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><circle cx="5" cy="5" r="4" fill="currentColor"/></svg>',
        encoding="utf-8",
    )
    bad = tmp_path / "bad.svg"
    bad.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        '<style>.a{fill:red}</style><filter id="f"/><image href="https://example.com/a.png"/></svg>',
        encoding="utf-8",
    )
    findings = lint_svg_tree(xxe) + lint_svg_tree(novb) + lint_svg_tree(bad)
    codes = {f.code for f in findings}
    assert "PLUTOSVG_XML_PARSE" in codes
    assert "PLUTOSVG_MISSING_VIEWBOX" in codes
    assert "PLUTOSVG_CURRENT_COLOR" in codes
    assert "PLUTOSVG_UNSUPPORTED_ELEMENT" in codes
    assert "PLUTOSVG_EXTERNAL_REF" in codes


def test_active_txt_blocks_path_traversal(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "active.txt").write_text("../../etc/passwd.ini\n", encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "INVALID_ACTIVE_ALT" for f in report.errors)


def test_deprecated_glyph_and_explore_grid_blank(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "glyph" / "muxlaunch" / "favourite.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8" fill="#fff"/></svg>',
        encoding="utf-8",
    )
    (tmp_path / "scheme" / "muxplore.ini").write_text(
        "[grid]\nCOLUMN_COUNT = 3\nROW_COUNT = 2\nCELL_DEFAULT_TEXT_ALPHA = 0\nCELL_FOCUS_TEXT_ALPHA = 0\n",
        encoding="utf-8",
    )
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "DEPRECATED_GLYPH_NAME" for f in report.warnings)
    assert any(f.code == "EXPLORE_GRID_BLANK" for f in report.errors)


def test_wcag_contrast_math() -> None:
    assert contrast_ratio("000000", "FFFFFF") == pytest.approx(21.0, abs=0.05)
    assert contrast_ratio("FFFFFF", "FFFFFF") == pytest.approx(1.0, abs=0.01)


def test_cli_validate_json_and_strict(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_minimal_valid_theme(tmp_path)
    rc = main(["validate", str(tmp_path), "--format", "json", "--no-raster"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True

    (tmp_path / "glyph" / "muxlaunch" / "favourite.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><rect width="24" height="24" fill="#fff"/></svg>',
        encoding="utf-8",
    )
    assert main(["validate", str(tmp_path), "--no-raster"]) == 0
    assert main(["validate", str(tmp_path), "--no-raster", "--strict"]) == 1


def test_v011_regressions_symlink_and_uppercase_href(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    # Uppercase HTTP:// and relative href must be caught by allowlist.
    upper_svg = tmp_path / "glyph" / "muxlaunch" / "ext.svg"
    upper_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        '<image href="HTTP://example.com/x.png"/></svg>',
        encoding="utf-8",
    )
    findings = lint_svg_tree(upper_svg)
    assert any(f.code == "PLUTOSVG_EXTERNAL_REF" for f in findings)

    # Symlink escaping theme root must be rejected as UNSAFE_SYMLINK.
    outside = tmp_path.parent / "outside.ini"
    outside.write_text("[x]\nA=1\n", encoding="utf-8")
    link = tmp_path / "scheme" / "escape.ini"
    link.symlink_to(outside)
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "UNSAFE_SYMLINK" for f in report.errors)

