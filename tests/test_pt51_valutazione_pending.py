"""MICRO-PT51 (E.D., 12 Dec 2026, «Procedi pure» on the report of MICRO-PT50).

The dashed HC10 plate is taken by a researcher's proposal AND by a valuation
of no stated kind (PT50), so its key says it: ``heritage_valuation:researcher``
→ ``heritage_valuation:pending`` (visual rules 1.6.68), with the same declared
passage as the crown in 1.6.67 (``glyph_key_aliases`` until 1.7.0). The
drawing, the ``when`` and the datum ``valuation_kind: researcher`` do not
change; the HDT-O sheet does not show the key and is not redrawn.
"""
import importlib.util
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "src" / "s3dgraphy" / "JSON_config"


def _vr():
    return json.loads((CONFIG / "em_visual_rules.json").read_text(encoding="utf-8"))


def test_the_dashed_valuation_is_called_pending():
    vr = _vr()
    assert vr["version"] in ("1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "MICRO-PT51" in vr["_changelog"]["1.6.68"]  # 1.6.69 MICRO-DM4
    t = vr["2d_render_glyph_types"]
    v = t["variant_glyphs"]["heritage_valuation:pending"]
    assert v["of"] == "heritage_valuation"
    assert v["glyph"] == "src/2D/hdto/heritage_valuation_proposal.svg"
    assert v["when"] == [{"data.valuation_kind": ["researcher"]}, {"data.valuation_kind": [""]}]
    assert t["aspect"]["heritage_valuation:pending"] == 1.0
    e = vr["2d_glyphs"]["heritage_valuation:pending"]
    assert e["source"] == v["glyph"] and not e.get("draft") and len(e["layers"]) == 4


def test_the_old_key_is_a_declared_passage_until_1_7_0():
    vr = _vr()
    t = vr["2d_render_glyph_types"]
    for table in (vr["2d_glyphs"], t["variant_glyphs"], t["aspect"]):
        assert "heritage_valuation:researcher" not in table
    al = t["glyph_key_aliases"]
    assert al["heritage_valuation:researcher"] == "heritage_valuation:pending"
    assert al["crown:researcher"] == "crown:pending"
    assert "1.7.0" in al["_comment"] and "MICRO-PT51" in al["_comment"]
    # the alias resolves to a glyph that exists, the same drawing as before
    assert al["heritage_valuation:researcher"] in vr["2d_glyphs"]


def test_the_datum_researcher_is_unchanged():
    """The key of the glyph changes, not the value a node carries."""
    v = _vr()["2d_render_glyph_types"]["variant_glyphs"]["heritage_valuation:pending"]
    assert ["researcher"] in [alt["data.valuation_kind"] for alt in v["when"]]


def test_the_glyphs_are_in_step_with_the_svgs():
    from s3dgraphy.tools import glyphs_from_svg as tool
    vr = _vr()
    assert ("heritage_valuation:pending", "src/2D/hdto/heritage_valuation_proposal.svg") in list(tool.variant_glyphs(vr))
    fresh = tool.build()
    assert "heritage_valuation:pending" in fresh and "heritage_valuation:researcher" not in fresh
    assert fresh["heritage_valuation:pending"]["layers"] == vr["2d_glyphs"]["heritage_valuation:pending"]["layers"]
    assert tool.problems() == []


def test_the_sheet_does_not_show_the_key_and_is_not_redrawn():
    svg = (ROOT / "docs/glyphs/hdto-glyphs.svg").read_text(encoding="utf-8")
    assert "heritage_valuation" not in svg and ":researcher" not in svg and ":pending" not in svg
    assert "em_visual_rules " + _vr()["version"] + "," in svg      # the drawing of 1.6.67; the footer follows the rules (MICRO-PT54)
    spec = importlib.util.spec_from_file_location("hdto_glyph_sheet", ROOT / "docs/_tools/hdto_glyph_sheet.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert ("heritage_valuation:pending", "HC10") in {(k, c) for k, c, *_ in mod.ROWS}
