"""MICRO-PT48 (E.D., 12 Dec 2026): the glyphs of PT45 approved, the crown «in attesa» redrawn.

* APPROVED (out of src/2D/bozze/, no BOZZA, no ``draft``): HC10 with the solid and
  the dashed plate, HC12, the group (E74), the full crown. The plated ones and the
  crown live in src/2D/hdto/, the group beside the author (its family).
* THE CROWN «IN ATTESA» (``crown:researcher``): the dashed pediment crumbled at
  12-16 px; now the SAME pediment as the full crown, same outer edge, as an
  OUTLINE (an even-odd ring, paper inside). Still a draft, and the only one of
  the HDT-O layer — until MICRO-PT50 (visual rules 1.6.67), which approved it
  and renamed it ``crown:pending`` (tests/test_pt50_foglio_lingua_orcid_dataset.py).
* The glyphs ship: MANIFEST.in carries ``JSON_config/src`` whole.
"""

from __future__ import annotations

import json
import pathlib
import re

from s3dgraphy.tools import glyphs_from_svg as tool

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "src" / "s3dgraphy" / "JSON_config"
HDTO_LAYER = ("graph", "hdt", "heritage_entity", "study", "project",
              "heritage_valuation", "heritage_valuation:pending",
              "heritage_declaration", "community", "crown", "crown:pending")


def _rules():
    return json.loads((CONFIG / "em_visual_rules.json").read_text(encoding="utf-8"))


def test_the_approved_glyphs_left_the_drafts_folder():
    rules = _rules()
    gl = rules["2d_glyphs"]
    assert rules["version"] in ("1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "1.6.66" in rules["_changelog"]
    for key, src in (("heritage_valuation", "src/2D/hdto/heritage_valuation.svg"),
                     ("heritage_valuation:pending", "src/2D/hdto/heritage_valuation_proposal.svg"),
                     ("heritage_declaration", "src/2D/hdto/heritage_declaration.svg"),
                     ("community", "src/2D/community.svg"),
                     ("crown", "src/2D/hdto/crown.svg")):
        assert gl[key]["source"] == src and not gl[key].get("draft"), key
        text = (CONFIG / src).read_text(encoding="utf-8")
        assert "BOZZA" not in text and "APPROVED by E.D." in text, key
        assert not (CONFIG / "src/2D/bozze" / pathlib.Path(src).name).exists(), key
    v = rules["2d_render_glyph_types"]["variant_glyphs"]
    for key in ("heritage_valuation:pending", "crown"):
        assert v[key]["glyph"] == gl[key]["source"] and not v[key].get("draft"), key
    h = rules["2d_render_glyph_types"]["hdto_glyphs"]
    assert not any(isinstance(s, dict) and s.get("draft") for s in h.values())


def test_the_crown_in_attesa_was_the_last_draft_of_the_HDT_O_layer():
    """PT48 left it the only draft; PT50 approved it (and renamed it crown:pending)."""
    gl = _rules()["2d_glyphs"]
    assert [k for k in HDTO_LAYER if gl[k].get("draft")] == []
    e = gl["crown:pending"]
    assert e["source"] == "src/2D/hdto/crown_pending.svg"
    text = (CONFIG / e["source"]).read_text(encoding="utf-8")
    assert not re.search(r"<!--[^>]*BOZZA", text)
    crown = _rules()["render_modes"]["work_crown"]
    assert "draft_glyphs" not in crown and "draft" not in crown
    assert crown["glyph_pending"] == crown["glyph_dashed"] == "2d_glyphs.crown:pending"   # the old name, an alias


def test_the_crown_in_attesa_is_the_full_pediment_as_an_outline():
    gl = _rules()["2d_glyphs"]
    full, pend = gl["crown"], gl["crown:pending"]
    assert pend["viewBox"] == full["viewBox"] and pend["aspect"] == full["aspect"] == 2.0
    # no dash: every grey layer is a filled ring (even-odd), no stroked segments
    grey = [l for l in pend["layers"] if l.get("fill") == "#6E6E6E"]
    assert grey and all(l.get("fill_rule") == "evenodd" and "stroke" not in l for l in grey)
    # the ring's outer edge IS the full crown's triangle and architrave
    full_d = {l["d"] for l in full["layers"]}
    for l in grey:
        outer = "M" + l["d"].split("M")[1]
        assert outer in full_d, outer
    # paper inside (the rim of the bubble does not show through)
    assert [l["role"] for l in pend["layers"][:2]] == ["paper", "paper"]
    # the same colours as the full crown and the HC1 façade, nothing else
    hc1 = {(l.get("fill") or l.get("stroke")) for l in gl["heritage_entity"]["layers"]}
    assert {l.get("fill") for l in pend["layers"]} <= hc1


def test_the_crown_in_attesa_says_so_in_words():
    v = _rules()["2d_render_glyph_types"]["variant_glyphs"]["crown:pending"]
    assert "pending" in v["label"]
    assert "OUTLINE" in v["description"]["en"] and "CONTORNO" in v["description"]["it"]
    assert "dashed" not in v["description"]["en"].lower()


def test_the_group_is_in_the_hdto_table_with_its_cidoc_class():
    spec = _rules()["2d_render_glyph_types"]["hdto_glyphs"]["community"]
    assert spec["class"] == "CommunityNode" and spec["hdto"].startswith("E74")


def test_every_glyph_file_ships_with_the_package():
    """MANIFEST.in carries JSON_config/src whole (include_package_data): the hdto/
    folder, the drafts and the top-level glyphs are all in the sdist and the wheel."""
    manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
    assert "recursive-include src/s3dgraphy/JSON_config/src *" in manifest
    rules = _rules()
    for key in HDTO_LAYER:
        assert (CONFIG / rules["2d_glyphs"][key]["source"]).is_file(), key
    assert tool.problems(rules) == []
