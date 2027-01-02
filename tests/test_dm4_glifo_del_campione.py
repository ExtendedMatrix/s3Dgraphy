"""MICRO-DM4 — the glyph of the sample (E.D., 15 Dec 2026, 17:14).

Open decision 1 of the report of MICRO-DM1: the SampleNode is drawn in the
GRAMMAR OF THE HDT-O LAYER — the square plate of heritage_entity.svg and
study.svg (white paper, #333333 ink, stroke 7, rx 14) with a #6E6E6E
pictogram, a test tube with the sediment in two layers. The control sample
(control_sample true) has the same plate with a DASHED outline. Visual rules
1.6.69, nodes 1.6.77 (the symbol only).
"""
import json
import pathlib

from s3dgraphy import sampling as S
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
from s3dgraphy.tools import glyphs_from_svg as tool

CFG = pathlib.Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"


def _vr():
    return json.loads((CFG / "em_visual_rules.json").read_text(encoding="utf-8"))


def _layers_by_role(entry):
    out = {}
    for layer in entry["layers"]:
        out.setdefault(layer["role"], []).append(layer)
    return out


def test_the_rules_are_1_6_69_and_say_why():
    vr = _vr()
    assert vr["version"] in ("1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82")   # 1.6.70: PT66
    assert "MICRO-DM4" in vr["_changelog"]["1.6.69"]


def test_the_sample_is_a_centred_glyph_of_the_hdto_layer():
    vr = _vr()
    table = vr["2d_render_glyph_types"]
    assert "sample" in table["types"]
    assert table["aspect"]["sample"] == 1.0 and table["aspect"]["sample:control"] == 1.0
    h = table["hdto_glyphs"]["sample"]
    assert h["class"] == "SampleNode" and h["hdto"].startswith("S13 Sample")
    assert h["description"]["en"] and h["description"]["it"]


def test_the_glyph_is_the_plate_of_study_with_a_grey_test_tube():
    vr = _vr()
    gl = vr["2d_glyphs"]
    sample, study = gl["sample"], gl["study"]
    assert sample["source"] == "src/2D/hdto/sample.svg"
    assert sample["viewBox"] == [0, 0, 128.0, 128.0] and sample["aspect"] == 1.0
    assert not sample.get("draft")
    # the same plate as the HDT-O glyphs: paper and ink layers identical to study's
    assert sample["layers"][:2] == study["layers"][:2]
    roles = _layers_by_role(sample)
    assert {l.get("fill") or l.get("stroke") for l in roles["ground"]} == {"#6E6E6E"}
    assert roles["ink"] == [study["layers"][1]]          # one ink layer: the frame


def test_the_control_sample_is_the_same_tube_in_the_dashed_plate():
    vr = _vr()
    gl = vr["2d_glyphs"]
    ctrl, sample = gl["sample:control"], gl["sample"]
    assert ctrl["source"] == "src/2D/hdto/sample_control.svg"
    # the same pictogram ...
    assert ctrl["layers"][2:] == sample["layers"][2:]
    # ... in the dashed frame of the HC10 proposal: the dashes of the layer are one
    assert ctrl["layers"][:2] == gl["heritage_valuation:pending"]["layers"][:2]
    assert ctrl["layers"][1] != sample["layers"][1]


def test_the_control_variant_is_computed_from_the_graph():
    """control_sample is a PropertyNode, not a field of data: the variant is
    `computed` (as the crown), and names the function that decides."""
    v = _vr()["2d_render_glyph_types"]["variant_glyphs"]["sample:control"]
    assert v["of"] == "sample" and v["glyph"] == "src/2D/hdto/sample_control.svg"
    assert v["computed"] == "s3dgraphy.sampling.is_control" and "when" not in v
    assert callable(S.is_control)
    g = Graph("dm4")
    g.add_node(StratigraphicUnit("US1", "1"))
    plain = S.add_sample(g, "S1", sampled_from=["US1"])
    control = S.add_sample(g, "S2", sampled_from=["US1"], control=True)
    assert not S.is_control(g, plain.node_id) and S.is_control(g, control.node_id)


def test_the_style_smp_declares_the_plate_and_no_3d_yet():
    vr = _vr()
    smp = vr["node_styles"]["SMP"]
    assert smp["2d_file_vect"] == "src/2D/hdto/sample.svg"
    assert smp["style"]["border_color"] == "#333333" and smp["style"]["fill_color"] == "#FFFFFF"
    # the 3D (a small cylinder at the point of the taking) is open work
    assert "file_3d" not in smp and "material" not in smp["style"]
    assert tool.STYLE_KEY["sample"] == "SMP"


def test_the_datamodel_names_the_glyph():
    dm = json.loads((CFG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    assert dm["s3Dgraphy_data_model_version"] == "1.6.118"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72; 1.6.78 MICRO-PT65
    s = dm["sample_nodes"]["SampleNode"]
    assert s["abbreviation"] == "SMP"
    assert "src/2D/hdto/sample.svg" in s["symbol"] and "sample:control" in s["symbol"]


def test_the_glyphs_are_in_step_with_their_svgs():
    assert tool.problems() == []
    fresh = tool.build()
    vr = _vr()
    for key in ("sample", "sample:control"):
        assert fresh[key] == vr["2d_glyphs"][key], key
    for name in ("sample.svg", "sample_control.svg"):
        svg = (CFG / "src/2D/hdto" / name).read_text(encoding="utf-8")
        assert "stroke-dasharray=" not in svg and "PROPOSTA" not in svg and "MICRO-DM4" in svg
