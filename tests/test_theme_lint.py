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


def test_supernova_ignored_keys(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    fixtures = Path(__file__).parent / "fixtures"
    scheme = tmp_path / "scheme" / "global.ini"
    scheme.write_text((fixtures / "supernova-keys-good.ini").read_text(), encoding="utf-8")
    assert validate_theme(tmp_path, raster=False).warnings == []

    scheme.write_text((fixtures / "supernova-keys-bad.ini").read_text(), encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert report.ok
    assert len(report.warnings) == 6
    assert all(f.code == "SUPERNOVA_IGNORED_KEY" for f in report.warnings)
    messages = "\n".join(f.message for f in report.warnings)
    for key in ("FONT_HEADER_PAD_TOP", "FONT_HEADER_PAD_BOTTOM", "FONT_FOOTER_PAD_TOP",
                "FONT_FOOTER_PAD_BOTTOM", "DIALOGUE_RADIUS_SELECTED", "alpha"):
        assert key in messages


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



def test_json_schemes_and_alternatives(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "theme.json").write_text('{"modules":{"muxlaunch":{"scheme":{"background":{"BACKGROUND_ALPHA":255}}}}}')
    alternate = tmp_path / "alternate" / "Dark" / "640x480"
    alternate.mkdir(parents=True)
    (alternate / "theme.json").write_text('{"scheme":{"header":{"background":"#fff"}}}')
    (tmp_path / "active.txt").write_text("Dark")
    report = validate_theme(tmp_path, raster=False)
    assert report.ok
    assert report.stats["ini_scheme_files"] == 1
    assert report.stats["json_scheme_files"] == 2
    assert not report.warnings
    assert main(["validate", str(tmp_path), "--no-raster", "--strict"]) == 0
    assert "RESULT: PASSED" in capsys.readouterr().out
    (alternate / "theme.json").write_text('{"scheme":{"header":{"background_alpha":999}}}')
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "ALPHA_RANGE" for f in report.errors)
    assert not report.warnings
    (alternate / "theme.json").write_text('{invalid')
    assert any(f.code == "JSON_PARSE" for f in validate_theme(tmp_path, raster=False).errors)


def test_json_active_security_and_strict(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_minimal_valid_theme(tmp_path)
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    (alternate / "Dark.json").write_text('{"scheme":{"background":{"alpha":255}}}')
    (tmp_path / "active.txt").write_text("Dark")
    assert main(["validate", str(tmp_path), "--no-raster", "--strict", "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["stats"]["json_scheme_files"] == 1
    (tmp_path / "active.txt").write_text("../Dark")
    assert any(f.code == "INVALID_ACTIVE_ALT" for f in validate_theme(tmp_path, raster=False).errors)
    (tmp_path / "active.txt").write_text("Missing")
    assert any(f.code == "INVALID_ACTIVE_ALT" for f in validate_theme(tmp_path, raster=False).errors)


def test_json_alpha_fixtures_and_splash(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    fixtures = Path(__file__).parent / "fixtures"
    theme_json = tmp_path / "theme.json"
    theme_json.write_text((fixtures / "supernova-json-good.json").read_text())
    report = validate_theme(tmp_path, raster=False)
    assert report.ok and not report.warnings
    theme_json.write_text((fixtures / "supernova-json-bad.json").read_text())
    assert any(f.code == "ALPHA_RANGE" for f in validate_theme(tmp_path, raster=False).errors)
    theme_json.write_text((fixtures / "supernova-json-good.json").read_text())
    alt = tmp_path / "alternate"
    alt.mkdir()
    splash = alt / "Dark_bootlogo.json"
    splash.write_text(json.dumps({
        "background_colour": "000000", "background_gradient_colour": "111111",
        "png_recolour": "ffffff", "png_recolour_alpha": 0,
    }))
    assert validate_theme(tmp_path, raster=False).stats["json_scheme_files"] == 1
    splash.write_text('{"scheme":{"header":{"background":"#fff"}}}')
    assert validate_theme(tmp_path, raster=False).stats["json_scheme_files"] == 2


def test_effective_json_ini_alternatives_and_resolution(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text(
        "[list]\nLIST_FOCUS_TEXT = FFFFFF\n[list_other]\nIGNORE = 1\n"
        "[grid]\nROW_COUNT = 1\nCOLUMN_COUNT = 3\n", encoding="utf-8"
    )
    (tmp_path / "theme.json").write_text(json.dumps({
        "scheme": {"list": {"focus_background": "#000000"}, "grid": {"navigation_type": 0}},
    }))
    alt = tmp_path / "alternate"
    alt.mkdir()
    (alt / "Dark.json").write_text(json.dumps({"scheme": {"grid": {"navigation_type": 4}}}))
    (alt / "Meta.json").write_text('{"metadata":{"name":"Metadata"}}')
    resolution = alt / "Dark" / "640x480"
    resolution.mkdir(parents=True)
    (resolution / "theme.json").write_text(json.dumps({"scheme": {"grid": {"navigation_type": 0}}}))
    report = validate_theme(tmp_path, raster=False)
    errors = [f for f in report.errors if f.code == "GRID_NAV_SINGLE_LINE"]
    assert len(errors) == 1
    assert "alternate=Dark" in errors[0].message and "resolution=root" in errors[0].message
    assert not any(f.code == "LOW_CONTRAST_FOCUS" for f in report.errors)
    (alt / "Dark.json").write_text(json.dumps({"scheme": {"list": {"focus_text": "#000000"}}}))
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "LOW_CONTRAST_FOCUS" and "alternate=Dark" in f.message for f in report.errors)
    assert not any("alternate=Meta" in f.message for f in report.errors)


def test_json_key_precedence_and_unknown_settings(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    scheme = {"grid": {"ROW_COUNT": 1, "row_count": 2, "column_count": 3, "navigation_type": 4}}
    (tmp_path / "theme.json").write_text(json.dumps({"scheme": scheme}))
    assert any(f.code == "GRID_NAV_SINGLE_LINE" for f in validate_theme(tmp_path, raster=False).errors)
    scheme["grid"] = {"row_count": 2, "row": {"count": 1}, "column_count": 3, "navigation_type": 4}
    (tmp_path / "theme.json").write_text(json.dumps({"scheme": scheme}))
    assert not any(f.code == "GRID_NAV_SINGLE_LINE" for f in validate_theme(tmp_path, raster=False).errors)
    scheme["grid"]["not_a_key"] = 1
    (tmp_path / "theme.json").write_text(json.dumps({"scheme": scheme}))
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "JSON_UNCHECKED" for f in report.warnings)
    assert report.exit_code(strict=True) == 1


def test_json_invalid_resolution_does_not_fall_back(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "theme.json").write_text('{"scheme":{"grid":{"navigation_type":4,"row_count":1}}}')
    resolution = tmp_path / "640x480"
    resolution.mkdir()
    (resolution / "theme.json").write_text('{bad json')
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "JSON_PARSE" for f in report.errors)
    assert all("resolution=640x480" not in f.message for f in report.errors if f.code == "GRID_NAV_SINGLE_LINE")


def test_effective_json_paired_fixtures_and_input_unchanged(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text(
        "[grid]\nROW_COUNT=1\nCOLUMN_COUNT=2\n[list]\nLIST_FOCUS_TEXT=FFFFFF\n"
    )
    fixtures = Path(__file__).parent / "fixtures"
    scheme = tmp_path / "theme.json"
    for suffix in ("good", "bad"):
        source = (fixtures / f"effective-json-{suffix}.json").read_bytes()
        scheme.write_bytes(source)
        report = validate_theme(tmp_path, raster=False)
        codes = {f.code for f in report.errors}
        assert ("GRID_NAV_SINGLE_LINE" in codes) == (suffix == "bad")
        assert ("LOW_CONTRAST_FOCUS" in codes) == (suffix == "bad")
        assert scheme.read_bytes() == source


def test_json_duplicate_and_ambiguous_key_fail_closed(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    path = tmp_path / "theme.json"
    path.write_text('{"scheme":{},"scheme":{}}')
    assert any(f.code == "JSON_PARSE" for f in validate_theme(tmp_path, raster=False).errors)
    path.write_text(json.dumps({"scheme": {"grid": {
        "cell_focus": {"text_alpha": 0}, "cell": {"focus_text_alpha": 255},
    }}}))
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "JSON_AMBIGUOUS" for f in report.warnings)
    assert report.exit_code(strict=True) == 1


def test_active_alternate_assets_and_symlink_are_safe(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    alt = tmp_path / "alternate" / "Assets"
    alt.mkdir(parents=True)
    (tmp_path / "active.txt").write_text("Assets")
    report = validate_theme(tmp_path, raster=False)
    assert not any(f.code == "INVALID_ACTIVE_ALT" for f in report.errors)
    (tmp_path / "active.txt").unlink()
    external = tmp_path.parent / "outside-active.txt"
    external.write_text("Assets")
    (tmp_path / "active.txt").symlink_to(external)
    assert any(f.code == "UNSAFE_SYMLINK" for f in validate_theme(tmp_path, raster=False).errors)


def test_json_unchecked_and_archive_fail_strict(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "theme.json").write_text('{"scheme":{"header":{"unknown_property":1}}}')
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    (alternate / "Dark.muxalt").write_bytes(b"not inspected")
    result = main(["validate", str(tmp_path), "--format", "json", "--no-raster", "--strict"])
    payload = json.loads(capsys.readouterr().out)
    assert result == 1
    assert {f["code"] for f in payload["warnings"]} >= {"JSON_UNCHECKED", "ARCHIVE_UNCHECKED"}


def test_json_replaces_ini_semantics_and_metadata_does_not_hide_errors(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text(
        "[list]\nLIST_FOCUS_TEXT = FFFFFF\nLIST_FOCUS_BACKGROUND = FFFFFF\n"
        "[background]\nBACKGROUND_ALPHA = 999\n"
    )
    path = tmp_path / "theme.json"
    path.write_text(json.dumps({"scheme": {
        "list": {"focus_background": "#000000"}, "background": {"alpha": 255},
    }}))
    report = validate_theme(tmp_path, raster=False)
    assert not any(f.code in {"LOW_CONTRAST_FOCUS", "ALPHA_RANGE"} for f in report.errors)
    path.write_text('{"metadata":{"name":"Only metadata"}}')
    report = validate_theme(tmp_path, raster=False)
    assert {"LOW_CONTRAST_FOCUS", "ALPHA_RANGE"} <= {f.code for f in report.errors}


def test_metadata_only_resolution_shadows_root(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "theme.json").write_text('{"scheme":{"header":{"height":40}}}')
    resolution = tmp_path / "640x480"
    resolution.mkdir()
    (resolution / "theme.json").write_text('{"metadata":{"name":"Metadata"}}')
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "JSON_SHADOWED" for f in report.warnings)
    assert report.exit_code(strict=True) == 1


def test_theme_with_symlinked_parent_path(tmp_path: Path) -> None:
    actual = tmp_path / "actual"
    actual.mkdir()
    root = actual / "theme"
    root.mkdir()
    _write_minimal_valid_theme(root)
    alias = tmp_path / "alias"
    alias.symlink_to(actual, target_is_directory=True)
    report = validate_theme(alias / "theme", raster=False)
    assert report.ok
    assert not any(f.code == "UNSAFE_SYMLINK" for f in report.errors)


def test_alternate_all_forms_layer_in_frontend_order(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "theme.json").write_text(json.dumps({"scheme": {
        "grid": {"navigation_type": 0, "row_count": 1, "column_count": 3},
    }}))
    alt = tmp_path / "alternate"
    alt.mkdir()
    (alt / "Dark.ini").write_text("[grid]\nNAVIGATION_TYPE=4\n")
    (alt / "Dark.json").write_text('{"scheme":{"grid":{"navigation_type":0}}}')
    folder = alt / "Dark"
    (folder / "scheme").mkdir(parents=True)
    (folder / "scheme" / "default.ini").write_text("[grid]\nNAVIGATION_TYPE=4\n")
    (folder / "theme.json").write_text('{"scheme":{"grid":{"navigation_type":4}}}')
    resolution = folder / "640x480"
    resolution.mkdir()
    (resolution / "theme.json").write_text('{"scheme":{"grid":{"navigation_type":0}}}')
    report = validate_theme(tmp_path, raster=False)
    errors = [f for f in report.errors if f.code == "GRID_NAV_SINGLE_LINE"]
    assert errors and any("resolution=root, alternate=Dark" in f.message for f in errors)
    assert not any("resolution=640x480, alternate=Dark" in f.message for f in errors)
    (folder / "theme.json").write_text('{"scheme":{"grid":{"navigation_type":0}}}')
    (resolution / "theme.json").write_text('{"scheme":{"grid":{"navigation_type":4}}}')
    errors = [f for f in validate_theme(tmp_path, raster=False).errors if f.code == "GRID_NAV_SINGLE_LINE"]
    assert any("resolution=640x480, alternate=Dark" in f.message for f in errors)


def test_read_only_theme_remains_unchanged(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "theme.json").write_text('{"scheme":{"header":{"height":40}}}')
    files = [p for p in tmp_path.rglob("*") if p.is_file()]
    directories = [p for p in tmp_path.rglob("*") if p.is_dir()] + [tmp_path]
    before = {p: p.read_bytes() for p in files}
    try:
        for path in files:
            path.chmod(0o444)
        for path in directories:
            path.chmod(0o555)
        assert validate_theme(tmp_path, raster=False).ok
        assert {p: p.read_bytes() for p in files} == before
    finally:
        for path in directories:
            path.chmod(0o755)
        for path in files:
            path.chmod(0o644)


@pytest.mark.parametrize("field", [
    "background_colour", "background_gradient_colour", "png_recolour", "png_recolour_alpha",
])
def test_partial_theme_lab_splash_is_not_a_scheme(tmp_path: Path, field: str) -> None:
    _write_minimal_valid_theme(tmp_path)
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    value = 128 if field == "png_recolour_alpha" else "100912"
    for path in (tmp_path / "bootlogo.json", alternate / "Dark_bootlogo.json"):
        path.write_text(json.dumps({field: value}), encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert report.exit_code(strict=True) == 0
    assert report.stats["splash_json_files"] == 2
    assert report.stats["json_scheme_files"] == 0


def test_partial_splash_name_and_contents_must_both_match(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    (alternate / "Dark_bootlogo.json").write_text('{"png_recolour":"FFFFFF","extra":1}')
    (alternate / "Other.json").write_text('{"png_recolour":"FFFFFF"}')
    (tmp_path / "bootlogo.json").write_text('{"scheme":{"header":{"height":40}}}')
    report = validate_theme(tmp_path, raster=False)
    assert report.stats["splash_json_files"] == 0
    assert any(f.code == "JSON_UNCHECKED" and f.path == "bootlogo.json" for f in report.warnings)
    assert any(f.code == "JSON_UNCHECKED" and f.path == "alternate/Other.json" for f in report.warnings)
    assert any(f.code == "JSON_UNCHECKED" and f.path == "alternate/Dark_bootlogo.json" for f in report.warnings)
    assert report.exit_code(strict=True) == 1


def test_combination_overflow_keeps_ini_semantic_checks(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text(
        "[background]\nBACKGROUND = #10141C\nBACKGROUND_ALPHA = 999\n"
        "[list]\nLIST_FOCUS_IMAGE_RECOLOR = FFFFFF\n", encoding="utf-8"
    )
    modules: dict[str, dict[str, object]] = {f"mux{index}": {} for index in range(4100)}
    (tmp_path / "theme.json").write_text(json.dumps({"modules": modules}), encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    codes = [f.code for f in report.errors]
    assert codes.count("ALPHA_RANGE") == 1
    assert codes.count("HEX_HASH_PREFIX") == 1
    assert codes.count("SPELLING_RECOLOR_US") == 1
    assert any(f.code == "JSON_UNCHECKED" and "combinations" in f.message for f in report.warnings)


def test_active_txt_accepts_single_alternate_prefix(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    (alternate / "Dark.ini").write_text("[header]\nHEADER_HEIGHT = 40\n", encoding="utf-8")
    active = tmp_path / "active.txt"
    for target in ("Dark", "Dark.ini", "alternate/Dark.ini"):
        active.write_text(target, encoding="utf-8")
        assert validate_theme(tmp_path, raster=False).ok, target
    for target in ("alternate/../Dark", "alternate/../outside.ini", "alternate/alternate/Dark.ini"):
        active.write_text(target, encoding="utf-8")
        report = validate_theme(tmp_path, raster=False)
        assert any(f.code == "INVALID_ACTIVE_ALT" for f in report.errors), target


def test_invalid_module_name_is_unchecked_and_escaped(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_minimal_valid_theme(tmp_path)
    name = "bad\n::error::injected"
    (tmp_path / "theme.json").write_text(json.dumps({"modules": {name: {}}}), encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "JSON_UNCHECKED" and "invalid module name" in f.message for f in report.warnings)
    assert all("\n" not in f.message for f in report.errors + report.warnings)
    assert main(["validate", str(tmp_path), "--no-raster"]) == 0
    assert "\n::error::injected" not in capsys.readouterr().out


def test_dual_firmware_keys_are_not_reported_as_ignored(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text(
        "[font]\nFONT_HEADER_TEXT_PAD_TOP = 1\nFONT_HEADER_PAD_TOP = 1\n", encoding="utf-8"
    )
    report = validate_theme(tmp_path, raster=False)
    assert not any(f.code == "SUPERNOVA_IGNORED_KEY" for f in report.warnings)


def test_quoted_separator_with_theme_json_is_reported_once(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text('[misc]\nCOUNTER_TEXT_SEPARATOR = "/"\n', encoding="utf-8")
    (tmp_path / "theme.json").write_text('{"scheme":{"header":{"height":40}}}', encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert [f.code for f in report.errors].count("QUOTED_SEPARATOR") == 1


def test_unapplied_alternate_ini_still_runs_semantic_checks(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").unlink()
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    (alternate / "Dark.ini").write_text("[background]\nBACKGROUND_ALPHA = 999\n", encoding="utf-8")
    (alternate / "Other.json").write_text('{"metadata":{}}', encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "JSON_UNCHECKED" and "no loaded base scheme" in f.message for f in report.warnings)
    assert any(f.code == "ALPHA_RANGE" and f.path == "alternate/Dark.ini" for f in report.errors)
