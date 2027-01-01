"""MICRO-PT96 (E.D., 22 Dec 2026) · the closed work is a node, the border
says three things: the declarations of the visual rules (1.6.75) and the
evidence of a work (s3dgraphy.functional_units.work_evidence)."""

import json
from pathlib import Path

from s3dgraphy import functional_units as FU
from s3dgraphy.graph import Graph
from s3dgraphy.nodes import FunctionalUnitNodeGroup
from s3dgraphy.nodes.stratigraphic_node import (DocumentaryStratigraphicUnit,
                                                StratigraphicUnit)

RULES = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config" / "em_visual_rules.json"


def _rules():
    return json.loads(RULES.read_text("utf-8"))


def test_the_rules_declare_the_crown_line_the_life_and_the_closed_work():
    r = _rules()
    assert r["version"] in ("1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "1.6.75" in r["_changelog"]
    rm = r["render_modes"]
    frame = rm["work_crown"]["frame"]
    assert frame["colour"] == "#c9a227" and frame["line"] == "outer" and frame["gap_px"] > 0
    # the pediment keys are untouched
    assert rm["work_crown"]["glyph_full"] == "2d_glyphs.crown"
    life = rm["work_life"]
    assert [life[k]["line_style"] for k in ("declared", "proposed", "missing")] == ["solid", "dashed", "dotted"]
    assert life["declared"]["dash_px"] == [] and len(life["proposed"]["dash_px"]) == 2
    assert life["symbol_line_ignored"] is True
    # the colour comes from the pattern's modifiers, which exist
    path = life["colour_from"].split(".")
    assert path[0] == "node_styles"
    mods = r["node_styles"][path[1]][path[2]]
    assert {"stratigraphic", "documentary", "reconstructive", "symbol"} <= set(mods)
    assert life["evidence_from"] == "s3dgraphy.functional_units.work_evidence"
    closed = rm["work_closed"]
    assert closed["relations"]["count_label"] == "×N"
    assert closed["in_between"]["colour"].startswith("#") and closed["in_between"]["line_style"] == "dashed"
    sign = closed["life_line"]["sign_from"].split(".")
    assert r["node_styles"][sign[1]]["style"]["shape"] == "diamond", "the continuity node's sign"


def test_the_evidence_of_a_work_counts_its_sub_works():
    g = Graph(graph_id="w")
    g.add_node(FunctionalUnitNodeGroup(node_id="W", name="Temple"))
    g.add_node(FunctionalUnitNodeGroup(node_id="S", name="Cella"))
    g.add_edge("S_in_W", "S", "W", "is_in_functional_unit")
    assert FU.work_evidence(g, "W") == FU.SYMBOL
    g.add_node(DocumentaryStratigraphicUnit(node_id="USD1", name="USD1"))
    g.add_edge("d", "USD1", "W", "is_in_functional_unit")
    assert FU.work_evidence(g, "W") == FU.DOCUMENTARY
    g.add_node(StratigraphicUnit(node_id="US1", name="US1"))
    g.add_edge("u", "US1", "S", "is_in_functional_unit")
    assert FU.work_evidence(g, "W") == FU.STRATIGRAPHIC, "a sub-work's unit counts"
    assert FU.work_evidence(g, "S") == FU.STRATIGRAPHIC


def test_nothing_new_in_the_data_of_a_node():
    # the guardrail: the closed state, the compact layout, the evidence are
    # never written in a node's data
    g = Graph(graph_id="w")
    g.add_node(FunctionalUnitNodeGroup(node_id="W", name="Temple"))
    before = dict(vars(g.find_node_by_id("W")))
    FU.work_evidence(g, "W")
    assert dict(vars(g.find_node_by_id("W"))) == before
