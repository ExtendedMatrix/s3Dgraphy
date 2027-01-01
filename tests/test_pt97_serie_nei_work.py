"""MICRO-PT97 (E.D., 22 Dec 2026: «concordo») · the series enter the works.

Connections 1.6.79: ``is_in_functional_unit`` admits the series of US, of USD,
of USV/s and of USV/n (serSU, serUSD, serUSVs, serUSVn) beside serVSF — the
Great Temple holds its columns, beams and plinths (USV145, USV148, USV131, all
serUSVn). A series in a work counts as the other units: members, evidence (the
one of its type), proposed life, presence, the Functional Matrix; em.json
there and back; an arc already written and read as generic comes back.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from s3dgraphy import cidoc_entities as ce
from s3dgraphy import functional_matrix as FM
from s3dgraphy import functional_relations as FR
from s3dgraphy import functional_units as FU
from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.graph import REQUESTED_EDGE_TYPE, Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.nodes.stratigraphic_node import (
    SeriesOfDocumentaryStratigraphicUnit, SeriesOfNonStructuralVirtualStratigraphicUnit,
    SeriesOfStratigraphicUnit, SeriesOfStructuralVirtualStratigraphicUnit,
    SeriesOfVirtualSpecialFindUnit, StratigraphicUnit)

CONN = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config" / \
    "s3Dgraphy_connections_datamodel.json"

#: node_type, class, the evidence of its type
SERIES = [
    ("serSU", SeriesOfStratigraphicUnit, FU.STRATIGRAPHIC),
    ("serUSD", SeriesOfDocumentaryStratigraphicUnit, FU.DOCUMENTARY),
    ("serUSVs", SeriesOfStructuralVirtualStratigraphicUnit, FU.RECONSTRUCTIVE),
    ("serUSVn", SeriesOfNonStructuralVirtualStratigraphicUnit, FU.RECONSTRUCTIVE),
    ("serVSF", SeriesOfVirtualSpecialFindUnit, FU.RECONSTRUCTIVE),
]
IDS = [s[0] for s in SERIES]


def _work(g, wid="W", name="Temple"):
    g.add_node(FunctionalUnitNodeGroup(wid, name))
    return wid


def test_the_datamodel_lists_the_series_by_their_class_names():
    d = json.loads(CONN.read_text("utf-8"))
    assert d["s3Dgraphy_connections_model_version"] == "1.6.101"
    assert "v1.6.79 (22 Dec 2026, MICRO-PT97" in d["description"]  # 1.6.80 MICRO-PT98 on top
    e = d["edge_types"]["is_in_functional_unit"]
    src = e["allowed_connections"]["source"]
    for _, cls, _ev in SERIES:
        assert cls.__name__ in src, cls.__name__
    assert "MICRO-PT97" in e["allowed_connections"]["_note"]
    assert e["scope_note"].startswith("1.6.79 (MICRO-PT97")
    # the target stays the work alone
    assert e["allowed_connections"]["target"] == ["FunctionalUnitNodeGroup"]


@pytest.mark.parametrize("ntype,cls,degree", SERIES, ids=IDS)
def test_each_series_is_a_member_with_the_evidence_of_its_type(ntype, cls, degree):
    g = Graph("pt97")
    _work(g)
    g.add_node(cls("S1", "S1"))
    assert g.find_node_by_id("S1").node_type == ntype
    e = g.add_edge("S1_in_W", "S1", "W", "is_in_functional_unit")
    assert e.edge_type == "is_in_functional_unit", "not degraded"
    assert g.warnings == []
    assert FU.members(g, "W") == ["S1"]
    assert FU.evidence_of_unit(g.find_node_by_id("S1")) == degree
    assert FU.work_evidence(g, "W") == degree
    # in a sub-work too
    g.add_node(FunctionalUnitNodeGroup("SUP", "Sanctuary"))
    g.add_edge("W_in_SUP", "W", "SUP", "is_in_functional_unit")
    assert FU.members(g, "SUP", recursive=True) == ["S1"]
    assert FU.work_evidence(g, "SUP") == degree


@pytest.mark.parametrize("ntype,cls,degree", SERIES, ids=IDS)
def test_a_series_gives_the_proposed_life_the_presence_and_the_matrix_row(ntype, cls, degree):
    g = Graph("pt97")
    g.add_node(EpochNode("EP_ROM", "Romana", 0, 400))
    _work(g)
    g.add_node(cls("S1", "S1"))
    g.add_edge("S1_fe", "S1", "EP_ROM", "has_first_epoch")
    g.add_edge("S1_in_W", "S1", "W", "is_in_functional_unit")
    p = FR.proposed_life(g, "W")
    assert p is not None and p["life"][0] == 0.0 and "S1" in p["from"]
    # the presence asks the work's declared life (as for a US): declare it
    g.add_edge("W_fe", "W", "EP_ROM", "has_first_epoch")
    assert FR.proposed_life(g, "W") is None, "the declared life wins"
    pres = FU.presence(g, "W")
    assert "S1" in pres["members_alive"] and pres["evidence"] == degree
    assert "S1" in pres["members_by_degree"][degree]
    fm = FM.functional_matrix(g)
    row = {u["id"]: u for u in fm["units"]}["W"]
    assert [m["id"] for m in row["members"]] == ["S1"]
    assert row["members"][0]["type"] == ntype
    assert row["evidence"] == degree
    assert fm["readers"].get("S1") == ["W"]


def test_the_strongest_member_wins_with_series_mixed():
    g = Graph("pt97")
    _work(g)
    g.add_node(SeriesOfNonStructuralVirtualStratigraphicUnit("USV145", "USV145"))
    g.add_edge("a", "USV145", "W", "is_in_functional_unit")
    assert FU.work_evidence(g, "W") == FU.RECONSTRUCTIVE
    g.add_node(SeriesOfDocumentaryStratigraphicUnit("USD9", "USD9"))
    g.add_edge("b", "USD9", "W", "is_in_functional_unit")
    assert FU.work_evidence(g, "W") == FU.DOCUMENTARY
    g.add_node(SeriesOfStratigraphicUnit("SU7", "SU7"))
    g.add_edge("c", "SU7", "W", "is_in_functional_unit")
    assert FU.work_evidence(g, "W") == FU.STRATIGRAPHIC


def test_written_and_read_back_in_em_json():
    g = Graph("pt97")
    _work(g)
    for ntype, cls, _ in SERIES:
        g.add_node(cls(ntype, ntype))
        g.add_edge(f"{ntype}_in_W", ntype, "W", "is_in_functional_unit")
    doc = json.loads(json.dumps(build_emjson(g)))
    g2, warnings = parse_emjson(doc)
    assert warnings == []
    assert g2.warnings == []
    for ntype, _, _ in SERIES:
        assert g2.find_edge_by_id(f"{ntype}_in_W").edge_type == "is_in_functional_unit"
    assert sorted(FU.members(g2, "W")) == sorted(IDS)


def _doc_with(edge):
    g = Graph("pt97")
    _work(g)
    g.add_node(SeriesOfNonStructuralVirtualStratigraphicUnit("USV145", "USV145"))
    doc = json.loads(json.dumps(build_emjson(g)))
    doc["graph"].setdefault("edges", []).append(edge)
    return doc


def test_an_arc_written_from_a_series_reads_right_with_the_new_version():
    # what EMStudio (or any writer) put in the file: the asked type
    doc = _doc_with({"id": "a1", "source": "USV145", "target": "W",
                     "edge_type": "is_in_functional_unit", "attributes": {}})
    g, warnings = parse_emjson(doc)
    assert g.find_edge_by_id("a1").edge_type == "is_in_functional_unit"
    assert warnings == [] and g.warnings == []
    assert FU.members(g, "W") == ["USV145"]


def test_a_generic_arc_that_remembers_the_asked_type_comes_back_when_read():
    # a file saved by an older version, where the arc became generic and
    # remembered the type asked (connections 1.6.78, requested_edge_type)
    doc = _doc_with({"id": "a1", "source": "USV145", "target": "W",
                     "edge_type": "generic_connection",
                     "attributes": {REQUESTED_EDGE_TYPE: "is_in_functional_unit",
                                    "origin": "user"}})
    g, warnings = parse_emjson(doc)
    e = g.find_edge_by_id("a1")
    assert e.edge_type == "is_in_functional_unit"
    assert e.attributes == {"origin": "user"}, "the request goes, the rest stays"
    assert FU.members(g, "W") == ["USV145"]
    # and once written again it is an ordinary member
    g2, _ = parse_emjson(json.loads(json.dumps(build_emjson(g))))
    assert g2.find_edge_by_id("a1").edge_type == "is_in_functional_unit"


def test_a_request_that_still_does_not_hold_stays_generic():
    doc = _doc_with({"id": "a1", "source": "W", "target": "USV145",
                     "edge_type": "generic_connection",
                     "attributes": {REQUESTED_EDGE_TYPE: "is_in_functional_unit"}})
    g, _ = parse_emjson(doc)
    e = g.find_edge_by_id("a1")
    assert e.edge_type == "generic_connection"
    assert e.attributes == {REQUESTED_EDGE_TYPE: "is_in_functional_unit"}


def test_a_generic_arc_without_memory_stays_generic():
    # the older library degraded a series→work arc WITHOUT remembering the
    # type (requested_edge_type is written only towards a CIDOC entity): the
    # reader cannot know what was asked, and does not guess
    doc = _doc_with({"id": "a1", "source": "USV145", "target": "W",
                     "edge_type": "generic_connection", "attributes": {}})
    g, _ = parse_emjson(doc)
    assert g.find_edge_by_id("a1").edge_type == "generic_connection"
    assert FU.members(g, "W") == []


def test_promote_takes_the_arc_back_to_the_asked_type():
    # a column catalogued as a CIDOC thing, put in the work before it was
    # read as a series: the arc remembers the type; promoting it to serUSVn
    # judges it again — with 1.6.79 it holds
    g = Graph("pt97")
    _work(g)
    ce.ensure_entity(g, "colonne", "crm:E22_Human-Made_Object", node_id="C1")
    e = g.add_edge("c_in_W", "C1", "W", "is_in_functional_unit")
    assert e.edge_type == "generic_connection"
    assert e.attributes == {REQUESTED_EDGE_TYPE: "is_in_functional_unit"}
    new, warnings = ce.promote(g, "C1", "serUSVn")
    assert new.node_type == "serUSVn" and not warnings
    e = g.find_edge_by_id("c_in_W")
    assert e.edge_type == "is_in_functional_unit" and e.attributes == {}
    assert FU.members(g, "W") == ["C1"]


def test_nothing_new_in_the_data_of_a_series():
    g = Graph("pt97")
    _work(g)
    s = SeriesOfNonStructuralVirtualStratigraphicUnit("USV145", "USV145")
    g.add_node(s)
    before = json.dumps(vars(s), default=str, sort_keys=True)
    g.add_edge("a", "USV145", "W", "is_in_functional_unit")
    FU.work_evidence(g, "W")
    FM.functional_matrix(g)
    assert json.dumps(vars(s), default=str, sort_keys=True) == before


def test_an_ordinary_unit_is_unchanged():
    g = Graph("pt97")
    _work(g)
    g.add_node(StratigraphicUnit("US1", "US1"))
    assert g.add_edge("a", "US1", "W", "is_in_functional_unit").edge_type == "is_in_functional_unit"
