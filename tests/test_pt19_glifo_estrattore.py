"""MICRO-PT19 (E.D., 8 Dec 2026) · the extractor in the Space is drawn with its EM glyph.

PT14 drew a diamond, PT16 a disc: forms the language does not have. Visual rules 1.6.61
name the form (`render_modes.extractors_in_space.glyph` → `2d_glyphs.extractor`) and keep
the colour of the kind off the glyph. These tests hold the declaration; EMStudio's
`scripts/check-space-glyphs.mjs` holds the drawing.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "src/s3dgraphy/JSON_config"
VR = json.loads((CFG / "em_visual_rules.json").read_text(encoding="utf-8"))
RM = VR["render_modes"]


def test_version():
    assert VR["version"] in ("1.6.61", "1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "1.6.61" in VR["_changelog"]  # 1.6.62 MICRO-PT20


def test_the_form_is_the_language_glyph():
    g = RM["extractors_in_space"]["glyph"]
    assert g["key"] == "extractor" and g["key"] in VR["2d_glyphs"]
    assert g["key"] in VR["2d_render_glyph_types"]["types"]
    style = VR["node_styles"][g["node_style"]]
    assert style["2d_file_vect"] == g["source"] == VR["2d_glyphs"]["extractor"]["source"]
    assert (CFG / g["source"]).is_file() and (CFG / style["3d_file"]).is_file()
    assert g["colours"] == "canonical"


def test_no_invented_form_left():
    ext = RM["extractors_in_space"]
    d = ext["draw_as"]
    # MICRO-PT21: no «extruded» any more (the core is the USD's)
    assert d["options"] == ["glyph"] and d["default"] == "glyph"
    assert d["aliases"] == {"circle": "glyph", "extruded": "glyph"} and "circle" not in d and "extruded" not in d
    assert ext["size_px"] == d["glyph"]["size_px"] >= 14
    # the kind's colour never on the glyph: the ground of the pictogram is not recolourable
    assert ext["colour_on"] == ["stroke"]
    roles = VR["2d_glyphs"]["_roles"]
    assert any(l["role"] == "ground" for l in VR["2d_glyphs"]["extractor"]["layers"])
    assert roles["ground"]["recolor"] is False


def test_every_shape_a_render_mode_names_is_declared():
    """A render mode that draws a node TYPE in the Space names a glyph of 2d_glyphs or a shape of
    its own declaration — the list EMStudio's check reads (the spot glyphs of PT9 are a declared
    render mode of the palaeosurface, not a form of the extractor)."""
    shapes = {v["shape"] for k, v in RM["spot_glyphs"].items() if isinstance(v, dict) and "shape" in v}
    assert shapes == {"disc", "arrow_up", "arrow_down", "square", "ring"}
    assert RM["extractors_in_space"]["glyph"]["key"] in VR["2d_glyphs"]
