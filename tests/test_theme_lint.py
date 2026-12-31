from __future__ import annotations

import ast
import importlib.util
import json
import struct
import zlib
from pathlib import Path

import pytest

from muos_theme_lint import (
    contrast_ratio,
    lint_svg_tree,
    png_is_blank,
    validate_theme,
)
from muos_theme_lint.cli import main
from muos_theme_lint.frontend_fields import FIELDS


def _write_minimal_valid_theme(root: Path) -> None:
    (root / "name.txt").write_text("Demo Theme\n", encoding="utf-8")
    (root / "version.txt").write_text("2612_SUPERNOVA\n", encoding="utf-8")
    (root / "credits.txt").write_text("Author\n", encoding="utf-8")
    scheme = root / "scheme"
    scheme.mkdir(parents=True, exist_ok=True)
    (scheme / "global.ini").write_text(
        "[background]\nBACKGROUND = 10141C\nBACKGROUND_ALPHA = 255\n"
        "[list]\nLIST_DEFAULT_TEXT = E2E8F0\nLIST_FOCUS_BACKGROUND = F59E0B\nLIST_FOCUS_TEXT = 0B0F17\n"
        "[counter]\nCOUNTER_TEXT_SEPARATOR = /\n",
        encoding="utf-8",
    )
    glyph = root / "glyph" / "muxlaunch"
    glyph.mkdir(parents=True, exist_ok=True)
    (glyph / "explore.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        '<rect x="2" y="2" width="20" height="20" fill="#FFFFFF"/></svg>',
        encoding="utf-8",
    )


def test_supernova_ignored_keys(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    fixtures = Path(__file__).parent / "fixtures"
    scheme = tmp_path / "scheme" / "global.ini"
    scheme.write_text((fixtures / "supernova-keys-good.ini").read_text(), encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert report.ok
    # The [other] section is not a frontend section, so its three keys are
    # reported as UNKNOWN_INI_KEY (the legacy names themselves stay quiet).
    assert [f.code for f in report.warnings] == ["UNKNOWN_INI_KEY"] * 3

    scheme.write_text((fixtures / "supernova-keys-bad.ini").read_text(), encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert report.ok
    assert len(report.warnings) == 6
    assert all(f.code == "SUPERNOVA_IGNORED_KEY" for f in report.warnings)
    messages = "\n".join(f.message for f in report.warnings)
    for key in ("FONT_HEADER_PAD_TOP", "FONT_HEADER_PAD_BOTTOM", "FONT_FOOTER_PAD_TOP",
                "FONT_FOOTER_PAD_BOTTOM", "DIALOGUE_RADIUS_SELECTED", "alpha"):
        assert key in messages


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
    (tmp_path / "640x480").mkdir()
    alternate.mkdir(parents=True)
    (alternate / "theme.json").write_text('{"scheme":{"header":{"background":"#FFFFFF"}}}')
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
    # Splash files are detected by role name alone in 0.2.1: ordinary scheme
    # content inside a splash-named file is a SPLASH_VALUE warning, not a scheme.
    splash.write_text('{"scheme":{"header":{"background":"#FFFFFF"}}}')
    report = validate_theme(tmp_path, raster=False)
    assert report.stats["json_scheme_files"] == 1
    assert any(f.code == "SPLASH_VALUE" and f.path == "alternate/Dark_bootlogo.json" for f in report.warnings)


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
    # A dimension directory that exists only under an alternate is never
    # evaluated on its own (0.2.1): the alternate's own theme.json wins.
    (folder / "theme.json").write_text('{"scheme":{"grid":{"navigation_type":0}}}')
    (resolution / "theme.json").write_text('{"scheme":{"grid":{"navigation_type":4}}}')
    report = validate_theme(tmp_path, raster=False)
    assert not any(f.code == "GRID_NAV_SINGLE_LINE" for f in report.errors)
    assert not any("resolution=640x480" in f.message for f in report.errors)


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


def test_splash_role_files_are_detected_by_name(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    (alternate / "Dark_bootlogo.json").write_text('{"png_recolour":"FFFFFF","extra":1}', encoding="utf-8")
    (alternate / "Other.json").write_text('{"png_recolour":"FFFFFF"}', encoding="utf-8")
    (tmp_path / "bootlogo.json").write_text('{"scheme":{"header":{"height":40}}}', encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert report.stats["splash_json_files"] == 2
    assert report.stats["json_scheme_files"] == 1
    assert any(f.code == "SPLASH_VALUE" and f.path == "alternate/Dark_bootlogo.json" for f in report.warnings)
    assert any(f.code == "SPLASH_VALUE" and f.path == "bootlogo.json" for f in report.warnings)
    assert any(f.code == "JSON_UNCHECKED" and f.path == "alternate/Other.json" for f in report.warnings)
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


def test_active_txt_forms(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    (alternate / "Dark.ini").write_text("[header]\nHEADER_HEIGHT = 40\n", encoding="utf-8")
    active = tmp_path / "active.txt"
    for target in ("Dark", "Dark\r\nDark again\r\n"):
        active.write_text(target, encoding="utf-8")
        report = validate_theme(tmp_path, raster=False)
        assert not any(f.code == "INVALID_ACTIVE_ALT" for f in report.errors), target
    for target in ("Dark.ini", "alternate/Dark.ini", "alternate/Dark", "Dark.json", "Missing",
                   "alternate/../Dark", "alternate/../outside.ini"):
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
    assert not any(f.code in {"SUPERNOVA_IGNORED_KEY", "UNKNOWN_INI_KEY"} for f in report.warnings)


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


# -- v0.2.1 frontend field inventory and cross-check script ----------------------


def test_frontend_fields_inventory() -> None:
    assert len(FIELDS) == 27
    assert sum(len(keys) for keys in FIELDS.values()) == 417
    assert len(FIELDS["image_list"]) == 12
    assert FIELDS["misc"]["CONTENT_WIDTH"] == "int"


def test_check_frontend_fields_script(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = Path(__file__).resolve().parents[1] / "scripts" / "check_frontend_fields.py"
    assert script.is_file()
    source = script.read_text(encoding="utf-8")
    ast.parse(source)
    compile(source, str(script), "exec")

    lines = ["static const struct theme_field theme_fields[] = {"]
    for section, keys in FIELDS.items():
        for key, kind in keys.items():
            lines.append(f'    {{"{section}", "{key}", theme_{kind}, 0}},')
    lines.append("};")
    good = tmp_path / "theme.c"
    good.write_text("\n".join(lines) + "\n", encoding="utf-8")

    spec = importlib.util.spec_from_file_location("check_frontend_fields", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.main(["--theme-c", str(good)]) == 0
    output = capsys.readouterr().out
    assert "OK:" in output and "417" in output
    assert module.parse_theme_fields(good)[("misc", "CONTENT_WIDTH")] == "int"

    # Synthetic mismatch: flip one int field to str in a tmp_path theme.c.
    bad = tmp_path / "theme-mismatch.c"
    bad.write_text(
        good.read_text(encoding="utf-8").replace("theme_int,", "theme_str,", 1), encoding="utf-8"
    )
    assert module.main(["--theme-c", str(bad)]) == 1
    capsys.readouterr()
    assert module.main(["--theme-c", str(tmp_path / "absent.c")]) == 1


# -- v0.2.1 metadata, active.txt, resolution directories -------------------------


@pytest.mark.parametrize("version", ["2612_SUPERNOVA", "2612.0_SUPERNOVA", "2601.0_JACARANDA", "Edge"])
def test_version_txt_known_prefixes(tmp_path: Path, version: str) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "version.txt").write_text(version + "\n", encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert not any(f.code == "VERSION_INCOMPATIBLE" for f in report.warnings)


def test_version_txt_unknown_prefix_warns(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "version.txt").write_text("1.0.0\n", encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert report.ok
    assert any(f.code == "VERSION_INCOMPATIBLE" and f.path == "version.txt" for f in report.warnings)
    assert report.exit_code(strict=True) == 1


def test_credits_txt_is_optional_warning(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "credits.txt").unlink()
    report = validate_theme(tmp_path, raster=False)
    assert report.ok
    assert any(
        f.code == "METADATA_MISSING" and f.path == "credits.txt" and f.severity == "warning"
        for f in report.warnings
    )
    (tmp_path / "credits.txt").write_text("   \n", encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert any(
        f.code == "METADATA_EMPTY" and f.path == "credits.txt" and f.severity == "warning"
        for f in report.warnings
    )


def test_name_and_version_missing_are_errors(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "name.txt").unlink()
    (tmp_path / "version.txt").unlink()
    report = validate_theme(tmp_path, raster=False)
    assert not report.ok
    assert {f.path for f in report.errors if f.code == "METADATA_MISSING"} == {"name.txt", "version.txt"}


def test_unknown_resolution_dir_warning(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "640x840").mkdir()
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "UNKNOWN_RESOLUTION_DIR" and f.path == "640x840" for f in report.warnings)


def test_registered_resolution_dir_replaces_root_context(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "640x480").mkdir()
    (tmp_path / "scheme" / "global.ini").write_text(
        "[grid]\nNAVIGATION_TYPE = 4\nROW_COUNT = 1\nCOLUMN_COUNT = 3\n", encoding="utf-8"
    )
    report = validate_theme(tmp_path, raster=False)
    assert any(
        f.code == "GRID_NAV_SINGLE_LINE" and "resolution=640x480" in f.message for f in report.errors
    )
    assert not any("resolution=root" in f.message for f in report.errors)
    assert not any(f.code == "UNKNOWN_RESOLUTION_DIR" for f in report.warnings)


def test_alternate_only_dimension_dir_is_skipped(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "alternate" / "Dark" / "720x999").mkdir(parents=True)
    report = validate_theme(tmp_path, raster=False)
    assert not any(f.code == "UNKNOWN_RESOLUTION_DIR" for f in report.warnings)


# -- v0.2.1 effective INI-only layering ------------------------------------------


def test_ini_only_effective_layering_split_across_module(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text(
        "[grid]\nNAVIGATION_TYPE = 4\nCOLUMN_COUNT = 3\n[list]\nLIST_FOCUS_TEXT = 111111\n",
        encoding="utf-8",
    )
    (tmp_path / "scheme" / "muxplore.ini").write_text(
        "[grid]\nROW_COUNT = 1\n[list]\nLIST_FOCUS_BACKGROUND = 121212\n", encoding="utf-8"
    )
    (tmp_path / "alternate").mkdir()
    (tmp_path / "alternate" / "Dark.muxalt").write_bytes(b"packed alternative")
    report = validate_theme(tmp_path, raster=False)
    nav = [f for f in report.errors if f.code == "GRID_NAV_SINGLE_LINE"]
    assert len(nav) == 1
    assert "module=muxplore" in nav[0].message
    contrast = [f for f in report.errors if f.code == "LOW_CONTRAST_FOCUS"]
    assert len(contrast) == 1
    assert "module=muxplore" in contrast[0].message
    assert not any("module=default" in f.message for f in report.errors)
    assert any(f.code == "ARCHIVE_UNCHECKED" for f in report.warnings)


# -- v0.2.1 INI key rules ----------------------------------------------------------


def test_unknown_ini_key_warning(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    scheme = tmp_path / "scheme" / "global.ini"
    scheme.write_text("[grid]\nROW_COUNT = 2\nCOLUMN_COUNT = 2\nTOTALLY_UNKNOWN_KEY = 1\n", encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "UNKNOWN_INI_KEY" and "TOTALLY_UNKNOWN_KEY" in f.message for f in report.warnings)

    scheme.write_text("[grid]\nROW_COUNT = 2\nCOLUMN_COUNT = 2\n", encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert not any(f.code == "UNKNOWN_INI_KEY" for f in report.warnings)


def test_legacy_ignored_keys_emit_supernova_not_unknown(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text(
        "[font]\nFONT_HEADER_TEXT_PAD_TOP = 1\nFONT_HEADER_TEXT_PAD_BOTTOM = 1\n"
        "FONT_FOOTER_TEXT_PAD_TOP = 1\nFONT_FOOTER_TEXT_PAD_BOTTOM = 1\n"
        "[dialogue]\nDIALOGUE_RADIUS_BUTTON = 5\n[counter]\nCOUNTER_ENABLED = 0\n",
        encoding="utf-8",
    )
    report = validate_theme(tmp_path, raster=False)
    assert len(report.warnings) == 6
    assert {f.code for f in report.warnings} == {"SUPERNOVA_IGNORED_KEY"}


def test_dialogue_shadow_alpha_focus_range(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    scheme = tmp_path / "scheme" / "global.ini"
    scheme.write_text("[dialogue]\nDIALOGUE_SHADOW_ALPHA_FOCUS = 999\n", encoding="utf-8")
    assert any(f.code == "ALPHA_RANGE" for f in validate_theme(tmp_path, raster=False).errors)
    scheme.write_text("[dialogue]\nDIALOGUE_SHADOW_ALPHA_FOCUS = 200\n", encoding="utf-8")
    assert not any(f.code == "ALPHA_RANGE" for f in validate_theme(tmp_path, raster=False).errors)


def test_terminal_background_accepts_plain_string(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text(
        "[terminal]\nBACKGROUND = assets/terminal.png\n", encoding="utf-8"
    )
    report = validate_theme(tmp_path, raster=False)
    assert not any(f.code in {"HEX_FORMAT", "HEX_HASH_PREFIX"} for f in report.errors)

    (tmp_path / "scheme" / "global.ini").write_text(
        "[background]\nBACKGROUND = #10141C\n", encoding="utf-8"
    )
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "HEX_HASH_PREFIX" for f in report.errors)


# -- v0.2.1 grid navigation and alpha-aware contrast -------------------------------


@pytest.mark.parametrize("rows,columns", [(0, 1), (1, 0)])
def test_grid_nav_disabled_dimension_suppresses_warning(tmp_path: Path, rows: int, columns: int) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text(
        f"[grid]\nNAVIGATION_TYPE = 4\nROW_COUNT = {rows}\nCOLUMN_COUNT = {columns}\n",
        encoding="utf-8",
    )
    report = validate_theme(tmp_path, raster=False)
    assert not any(f.code == "GRID_NAV_SINGLE_LINE" for f in report.errors)


def test_grid_nav_single_line_still_errors(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "scheme" / "global.ini").write_text(
        "[grid]\nNAVIGATION_TYPE = 4\nROW_COUNT = 1\nCOLUMN_COUNT = 3\n", encoding="utf-8"
    )
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "GRID_NAV_SINGLE_LINE" for f in report.errors)


def test_alpha_aware_focus_contrast(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    scheme = tmp_path / "scheme" / "global.ini"

    scheme.write_text(
        "[background]\nBACKGROUND = 000000\n"
        "[list]\nLIST_FOCUS_TEXT = FFFFFF\nLIST_FOCUS_BACKGROUND = FFFFFF\nLIST_FOCUS_TEXT_ALPHA = 0\n",
        encoding="utf-8",
    )
    report = validate_theme(tmp_path, raster=False)
    assert not any(f.code == "LOW_CONTRAST_FOCUS" for f in report.errors)

    scheme.write_text(
        "[background]\nBACKGROUND = 000000\n"
        "[list]\nLIST_FOCUS_TEXT = FFFFFF\nLIST_FOCUS_BACKGROUND = FFFFFF\n"
        "LIST_FOCUS_BACKGROUND_ALPHA = 64\n",
        encoding="utf-8",
    )
    report = validate_theme(tmp_path, raster=False)
    assert not any(f.code == "LOW_CONTRAST_FOCUS" for f in report.errors)

    scheme.write_text(
        "[background]\nBACKGROUND = 000000\n"
        "[list]\nLIST_FOCUS_TEXT = FFFFFF\nLIST_FOCUS_BACKGROUND = FFFFFF\n"
        "LIST_FOCUS_BACKGROUND_ALPHA = 255\n",
        encoding="utf-8",
    )
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "LOW_CONTRAST_FOCUS" for f in report.errors)


# -- v0.2.1 splash JSON roles -------------------------------------------------------

SPLASH_ROLE_NAMES = ("bootlogo", "reboot", "shutdown", "charge", "load", "reset")


@pytest.mark.parametrize("role", SPLASH_ROLE_NAMES)
def test_splash_roles_good_root_and_alternate(tmp_path: Path, role: str) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / f"{role}.json").write_text(json.dumps({
        "background_colour": "#000000",
        "background_gradient_colour": "111111",
        "png_recolour": "#ffffff",
        "png_recolour_alpha": "128",
    }), encoding="utf-8")
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    (alternate / f"Dark_{role}.json").write_text(json.dumps({
        "background_colour": "000000",
        "png_recolour": "FFFFFF",
        "png_recolour_alpha": 0,
    }), encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert report.exit_code(strict=True) == 0
    assert report.stats["splash_json_files"] == 2
    assert report.stats["json_scheme_files"] == 0


def test_splash_bad_values_warn(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "charge.json").write_text(json.dumps({"png_recolour": "zzz123"}), encoding="utf-8")
    (tmp_path / "load.json").write_text(json.dumps({"png_recolour_alpha": 256}), encoding="utf-8")
    (tmp_path / "reset.json").write_text("{}", encoding="utf-8")
    (tmp_path / "reboot.json").write_text(json.dumps({"mystery": "FFFFFF"}), encoding="utf-8")
    (tmp_path / "shutdown.json").write_text(json.dumps({"png_recolour_alpha": "12x"}), encoding="utf-8")
    report = validate_theme(tmp_path, raster=False)
    assert report.stats["splash_json_files"] == 5
    assert report.stats["json_scheme_files"] == 0
    assert len(report.warnings) == 5
    assert {f.code for f in report.warnings} == {"SPLASH_VALUE"}
    assert report.exit_code(strict=True) == 1


# -- v0.2.1 JSON hex length ---------------------------------------------------------


def test_json_hex_length_warnings(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    path = tmp_path / "theme.json"
    for value in ("#fff", "#11223344"):
        path.write_text(json.dumps({"scheme": {"background": {"background": value}}}), encoding="utf-8")
        report = validate_theme(tmp_path, raster=False)
        assert any(
            f.code == "JSON_HEX_LENGTH" and f.path == "theme.json" for f in report.warnings
        ), value


def test_json_hex_length_good_values(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    path = tmp_path / "theme.json"
    for value in ("#000000", "#0x112233", "112233", 0x112233):
        path.write_text(json.dumps({"scheme": {"background": {"background": value}}}), encoding="utf-8")
        report = validate_theme(tmp_path, raster=False)
        assert not any(f.code == "JSON_HEX_LENGTH" for f in report.warnings), value
        assert report.exit_code(strict=True) == 0


# -- v0.2.1 PlutoSVG guards ---------------------------------------------------------


def test_plutosvg_plain_doctype_passes(tmp_path: Path) -> None:
    svg = tmp_path / "plain.svg"
    svg.write_text(
        '<!DOCTYPE svg>\n<svg viewBox="0 0 8 8"><rect width="8" height="8" fill="#EEEEEE"/></svg>',
        encoding="utf-8",
    )
    assert lint_svg_tree(svg) == []


def test_plutosvg_forbidden_declarations(tmp_path: Path) -> None:
    entity = tmp_path / "entity.svg"
    entity.write_text(
        '<!DOCTYPE svg [<!ENTITY x "1">]><svg viewBox="0 0 8 8"/>', encoding="utf-8"
    )
    subset = tmp_path / "subset.svg"
    subset.write_text(
        '<!DOCTYPE svg [<!ATTLIST svg x CDATA "1">]><svg viewBox="0 0 8 8"/>', encoding="utf-8"
    )
    for path in (entity, subset):
        findings = lint_svg_tree(path)
        assert any(f.code == "PLUTOSVG_XML_PARSE" and f.severity == "error" for f in findings), path


def test_plutosvg_bom_pi_and_prefixed_root(tmp_path: Path) -> None:
    bom = tmp_path / "bom.svg"
    bom.write_bytes(b"\xff\xfe" + b'<svg viewBox="0 0 8 8"/>')
    pi = tmp_path / "pi.svg"
    pi.write_text('<?xml-stylesheet type="text/css"?><svg viewBox="0 0 8 8"/>', encoding="utf-8")
    prefixed = tmp_path / "prefixed.svg"
    prefixed.write_text(
        '<svg:svg xmlns:svg="http://www.w3.org/2000/svg" viewBox="0 0 8 8"/>', encoding="utf-8"
    )
    for path in (bom, pi, prefixed):
        assert any(f.code == "PLUTOSVG_XML_PARSE" for f in lint_svg_tree(path)), path
    allowed = tmp_path / "allowed.svg"
    allowed.write_text('<?xml version="1.0"?><svg viewBox="0 0 8 8"/>', encoding="utf-8")
    assert lint_svg_tree(allowed) == []


def test_plutosvg_viewbox_rules(tmp_path: Path) -> None:
    invalid = tmp_path / "invalid.svg"
    invalid.write_text('<svg viewBox="0 0 0 0"><rect width="1" height="1"/></svg>', encoding="utf-8")
    findings = lint_svg_tree(invalid)
    assert any(f.code == "PLUTOSVG_INVALID_VIEWBOX" and f.severity == "warning" for f in findings)

    truncated = tmp_path / "truncated.svg"
    truncated.write_text('<svg viewBox="0 0 10"><rect width="1" height="1"/></svg>', encoding="utf-8")
    assert any(f.code == "PLUTOSVG_INVALID_VIEWBOX" for f in lint_svg_tree(truncated))

    derivable = tmp_path / "derivable.svg"
    derivable.write_text(
        '<svg width="24" height="24"><rect width="24" height="24" fill="#10141C"/></svg>',
        encoding="utf-8",
    )
    findings = lint_svg_tree(derivable)
    assert any(
        f.code == "PLUTOSVG_MISSING_VIEWBOX" and f.severity == "warning" for f in findings
    )

    unsizable = tmp_path / "unsizable.svg"
    unsizable.write_text('<svg><rect width="4" height="4" fill="#10141C"/></svg>', encoding="utf-8")
    findings = lint_svg_tree(unsizable)
    assert any(
        f.code == "PLUTOSVG_MISSING_VIEWBOX" and f.severity == "error" for f in findings
    )

    good = tmp_path / "good.svg"
    good.write_text(
        '<svg viewBox="0 0 24 24"><rect width="24" height="24" fill="#10141C"/></svg>',
        encoding="utf-8",
    )
    assert lint_svg_tree(good) == []


def test_plutosvg_current_color_resolution(tmp_path: Path) -> None:
    unresolved = tmp_path / "unresolved.svg"
    unresolved.write_text(
        '<svg viewBox="0 0 8 8"><circle cx="4" cy="4" r="2" fill="currentColor"/></svg>',
        encoding="utf-8",
    )
    assert any(f.code == "PLUTOSVG_CURRENT_COLOR" for f in lint_svg_tree(unresolved))

    root_color = tmp_path / "root-color.svg"
    root_color.write_text(
        '<svg viewBox="0 0 8 8" color="#FFFFFF">'
        '<circle cx="4" cy="4" r="2" fill="currentColor"/></svg>',
        encoding="utf-8",
    )
    assert lint_svg_tree(root_color) == []

    ancestor_color = tmp_path / "ancestor-color.svg"
    ancestor_color.write_text(
        '<svg viewBox="0 0 8 8"><g color="#FF0000">'
        '<rect width="4" height="4" fill="currentColor"/></g></svg>',
        encoding="utf-8",
    )
    assert lint_svg_tree(ancestor_color) == []


def test_plutosvg_unsupported_elements_warn(tmp_path: Path) -> None:
    bad = tmp_path / "unsupported.svg"
    bad.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        '<clipPath id="c"><rect width="4" height="4"/></clipPath>'
        '<text x="1" y="2">label</text>'
        '<mask id="m"><rect width="4" height="4"/></mask>'
        "<rect fill=\"url('#grad')\"/>"
        '<rect fill="var(--accent)"/>'
        '<image href="data:image/webp;base64,AAAA"/>'
        "</svg>",
        encoding="utf-8",
    )
    findings = lint_svg_tree(bad)
    warnings = [f for f in findings if f.code == "PLUTOSVG_UNSUPPORTED_ELEMENT"]
    assert warnings and all(f.severity == "warning" for f in warnings)
    message = " ".join(f.message for f in warnings)
    assert "clipPath" in message and "text" in message and "mask" in message
    assert "#grad" in message and "var(" in message and "data:" in message

    good = tmp_path / "clean.svg"
    good.write_text(
        '<svg viewBox="0 0 24 24"><rect width="24" height="24" fill="#10141C"/></svg>',
        encoding="utf-8",
    )
    assert lint_svg_tree(good) == []


# -- v0.2.1 png_is_blank semantics --------------------------------------------------


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def _solid_png(color_type: int, width: int, height: int, pixel: bytes) -> bytes:
    row = pixel * width
    raw = b"".join(b"\x00" + row for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(raw))
        + _png_chunk(b"IEND", b"")
    )


def test_png_is_blank_semantics() -> None:
    opaque = _solid_png(6, 2, 2, b"\x11\x22\x33\xff")
    assert png_is_blank(opaque) == (False, "opaque or partially transparent image")

    transparent = _solid_png(6, 2, 2, b"\x11\x22\x33\x00")
    blank, reason = png_is_blank(transparent)
    assert blank is True and "transparent" in reason

    rgb = _solid_png(2, 2, 2, b"\x11\x22\x33")
    assert png_is_blank(rgb) == (False, "opaque image")

    assert png_is_blank(b"not a png at all") == (True, "empty or undecodable PNG")

    # Palette tRNS: index >= len(trns) is opaque per PNG spec
    ihdr_p = struct.pack(">IIBBBBB", 2, 1, 8, 3, 0, 0, 0)
    plte = b"\x00\x00\x00\xff\xff\xff"
    pal_opaque = (
        b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr_p) + _png_chunk(b"PLTE", plte)
        + _png_chunk(b"tRNS", b"\x00") + _png_chunk(b"IDAT", zlib.compress(b"\x00\x00\x01"))
        + _png_chunk(b"IEND", b"")
    )
    assert png_is_blank(pal_opaque)[0] is False
    pal_clear = (
        b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr_p) + _png_chunk(b"PLTE", plte)
        + _png_chunk(b"tRNS", b"\x00") + _png_chunk(b"IDAT", zlib.compress(b"\x00\x00\x00"))
        + _png_chunk(b"IEND", b"")
    )
    assert png_is_blank(pal_clear)[0] is True

    # Grayscale 8-bit tRNS uses low byte trns[1]
    ihdr_g = struct.pack(">IIBBBBB", 2, 1, 8, 0, 0, 0, 0)
    gray_clear = (
        b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr_g) + _png_chunk(b"tRNS", b"\x00\x2a")
        + _png_chunk(b"IDAT", zlib.compress(b"\x00\x2a\x2a")) + _png_chunk(b"IEND", b"")
    )
    assert png_is_blank(gray_clear)[0] is True
    gray_opaque = (
        b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr_g) + _png_chunk(b"tRNS", b"\x00\x2a")
        + _png_chunk(b"IDAT", zlib.compress(b"\x00\x2a\x05")) + _png_chunk(b"IEND", b"")
    )
    assert png_is_blank(gray_opaque)[0] is False

    # RGB 8-bit tRNS uses low bytes (trns[1], trns[3], trns[5])
    ihdr_r = struct.pack(">IIBBBBB", 2, 1, 8, 2, 0, 0, 0)
    rgb_clear = (
        b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr_r) + _png_chunk(b"tRNS", b"\x00\x01\x00\x02\x00\x03")
        + _png_chunk(b"IDAT", zlib.compress(b"\x00\x01\x02\x03\x01\x02\x03")) + _png_chunk(b"IEND", b"")
    )
    assert png_is_blank(rgb_clear)[0] is True
    rgb_opaque = (
        b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr_r) + _png_chunk(b"tRNS", b"\x00\x01\x00\x02\x00\x03")
        + _png_chunk(b"IDAT", zlib.compress(b"\x00\x01\x02\x03\x09\x02\x03")) + _png_chunk(b"IEND", b"")
    )
    assert png_is_blank(rgb_opaque)[0] is False


def test_dangling_svg_symlink_reported(tmp_path: Path) -> None:
    _write_minimal_valid_theme(tmp_path)
    (tmp_path / "glyph" / "broken.svg").symlink_to(tmp_path / "does-not-exist.svg")
    report = validate_theme(tmp_path, raster=False)
    assert any(f.code == "UNSAFE_SYMLINK" and "broken.svg" in f.path for f in report.errors)


def test_unquoted_gradient_url_allowed(tmp_path: Path) -> None:
    ok_svg = tmp_path / "grad.svg"
    ok_svg.write_text(
        '<svg viewBox="0 0 10 10"><defs><linearGradient id="g">'
        '<stop offset="0" stop-color="#fff"/></linearGradient></defs>'
        '<rect width="10" height="10" fill="url(#g)"/></svg>',
        encoding="utf-8",
    )
    assert lint_svg_tree(ok_svg) == []


# -- v0.2.1 JSON report strict/passed ------------------------------------------------


def test_json_report_strict_and_passed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _write_minimal_valid_theme(tmp_path)
    rc = main(["validate", str(tmp_path), "--format", "json", "--no-raster"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["strict"] is False
    assert payload["passed"] is True
    assert payload["ok"] is True

    (tmp_path / "credits.txt").write_text(" \n", encoding="utf-8")
    rc = main(["validate", str(tmp_path), "--format", "json", "--no-raster", "--strict"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 1
    assert payload["strict"] is True
    assert payload["passed"] is False

    rc = main(["validate", str(tmp_path), "--format", "json", "--no-raster"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert payload["strict"] is False
    assert payload["passed"] is True


# -- CLI: preview-size/--res alias and archive-file rejection ----------------------------


def test_validate_preview_size_and_res_alias(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from muos_theme_lint import cli as cli_mod

    parsed = cli_mod.build_parser().parse_args(
        ["validate", "t", "--preview-size", "320x240"]
    )
    assert parsed.preview_size == "320x240"
    parsed = cli_mod.build_parser().parse_args(["validate", "t", "--res", "320x240"])
    assert parsed.preview_size == "320x240"

    _write_minimal_valid_theme(tmp_path)
    assert main(["validate", str(tmp_path), "--preview-size", ""]) == 2
    assert main(["validate", str(tmp_path), "--preview-size", "bad"]) == 2

    captured_raster_sizes: list[int] = []
    real_validate = cli_mod.validate_theme

    def spy(theme_dir: str, **kwargs: object) -> object:
        rs = kwargs.get("raster_size")
        if isinstance(rs, int):
            captured_raster_sizes.append(rs)
        return real_validate(theme_dir, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(cli_mod, "validate_theme", spy)
    assert main(["validate", str(tmp_path), "--preview-size", "320x240", "--no-raster"]) == 0
    assert main(["validate", str(tmp_path), "--res", "320x240", "--no-raster"]) == 0
    assert captured_raster_sizes == [240, 240]


@pytest.mark.parametrize(
    "filename,expected",
    [
        ("demo.muxthm", "unpack the archive first"),
        ("demo.muxzip", "unpack the archive first"),
        ("demo.muxalt", "unpack the archive first"),
        ("DEMO.MUXTHM", "unpack the archive first"),
        ("notes.txt", "expected an unpacked theme directory"),
    ],
)
def test_validate_rejects_archive_file_with_unpack_hint(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    filename: str,
    expected: str,
) -> None:
    archive = tmp_path / filename
    archive.write_bytes(b"demo archive")
    rc = main(["validate", str(archive), "--no-raster"])
    captured = capsys.readouterr()
    assert rc == 2
    assert expected in captured.err
