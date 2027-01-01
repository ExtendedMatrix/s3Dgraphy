"""MICRO-PT43 · what EMStudio's HDT panel and the Study setup read.

E.D., 11 Dec 2026 (brain ``decisioni/posizione-stratigrafia-landscape-pattern-
hdt``, third and fifth rounds): the work acts as HC1 when crowned, so it may
have a twin (HP1, connections 1.6.68); the panel shows how an HDT stands
towards the others — identities on the same object, part of (HP3, derived),
came before in the same place; the study declares its objects (HP23 main,
HP26 specific), the graph proposes candidates and the researcher confirms.

The case: a site-work «Acropoli» with a Roman temple and a medieval church
that share a wall (US1), a museum nested in the church, a crowned temple and
a church whose institutional valuation is closed by a declaration.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from s3dgraphy import heritage as H
from s3dgraphy import hdto
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

CONFIG = (pathlib.Path(__file__).resolve().parent.parent / "src" / "s3dgraphy" / "JSON_config")


def _edge(g, s, t, et):
    e = g.add_edge(f"{s}__{et}__{t}", s, t, et)
    assert e.edge_type == et, (s, t, et, e.edge_type)       # not degraded
    return e


def _acropoli():
    g = Graph("acropoli")
    for wid, name, scale in (("A", "Acropoli", "complex"), ("T", "Tempio romano", "building"),
                             ("C", "Chiesa medievale", "building"), ("M", "Museo", "room"),
                             ("X", "Altro sito", "complex")):
        g.add_node(FunctionalUnitNodeGroup(wid, name, scale=scale))
    g.add_node(EpochNode("E1", "Romana", -50, 400))
    g.add_node(EpochNode("E2", "Medievale", 900, 1400))
    g.add_node(EpochNode("E3", "Moderna", 1900, 2026))
    for u in ("US1", "US2", "US3", "US9"):
        g.add_node(StratigraphicUnit(u, u))
    _edge(g, "T", "A", "is_in_functional_unit")
    _edge(g, "C", "A", "is_in_functional_unit")
    _edge(g, "M", "C", "is_in_functional_unit")
    _edge(g, "US1", "T", "is_in_functional_unit")
    _edge(g, "US2", "T", "is_in_functional_unit")
    _edge(g, "US1", "C", "is_in_functional_unit")       # the wall reused
    _edge(g, "US3", "C", "is_in_functional_unit")
    _edge(g, "US9", "X", "is_in_functional_unit")
    _edge(g, "T", "E1", "has_first_epoch")
    _edge(g, "C", "E2", "has_first_epoch")
    _edge(g, "M", "E3", "has_first_epoch")
    _edge(g, "X", "E1", "has_first_epoch")
    H.add_valuation(g, "T", kind="researcher", start=2026, node_id="vT")
    H.add_valuation(g, "C", kind="institution", start=1950, node_id="vC")
    H.add_declaration(g, terminates=["vC"], date=1990, node_id="dC")
    H.add_valuation(g, "M", kind="community", node_id="vM")
    return g


def test_the_connections_admit_the_twin_of_a_work():
    c = json.loads((CONFIG / "s3Dgraphy_connections_datamodel.json").read_text(encoding="utf-8"))
    assert c["s3Dgraphy_connections_model_version"] == "1.6.104"
    src = c["edge_types"]["has_digital_twin"]["allowed_connections"]["source"]
    assert "FunctionalUnitNodeGroup" in src


def test_the_twin_of_a_work_is_a_part_twin():
    g = _acropoli()
    t = hdto.declare_part_twin(g, "T")
    assert t.node_type == "hdt"
    assert [e.edge_type for e in g.edges if e.edge_source == "T" and e.edge_target == t.node_id] \
        == ["has_digital_twin"]                              # not degraded
    tw = H.twins_of(g, "T")
    assert [x["id"] for x in tw] == [t.node_id] and tw[0]["state"] == "provisional"
    assert any(p["of"]["id"] == "T" for p in hdto.read_part_twins(g))
    # the same call again: the same twin, nothing new
    assert hdto.declare_part_twin(g, "T").node_id == t.node_id
    assert len(H.twins_of(g, "T")) == 1
    assert H.twins_of(g, "C") == []


def test_the_study_twin_is_not_a_work_twin():
    from s3dgraphy.nodes.hdt_node import HDTNode
    g = _acropoli()
    h = HDTNode("Hs", name="study twin")
    h.data["hdto_role"] = "twin"
    g.add_node(h)
    _edge(g, "T", "Hs", "has_digital_twin")
    assert H.twins_of(g, "T") == []


def test_identities_on_the_same_object():
    g = _acropoli()
    n = H.hdt_neighbours(g, "T")
    assert [(s["work"], s["shared"]) for s in n["same_object"]] == [("C", ["US1"])]
    assert n["same_object"][0]["crowned"] is False        # its valuation is closed
    # nesting is not identity: the museum (in the church) shares nothing, the
    # Acropoli contains the temple
    assert "A" not in [s["work"] for s in n["same_object"]]


def test_part_of_is_hp3_derived():
    g = _acropoli()
    # the museum is in the church, which is not crowned, which is in the
    # Acropoli, not crowned: no crowned work contains it
    assert H.hdt_neighbours(g, "M")["part_of"] == []
    H.add_valuation(g, "A", kind="institution", node_id="vA")
    n = H.hdt_neighbours(g, "M")
    assert [(p["work"], p["through"]) for p in n["part_of"]] == [("A", ["C"])]
    comps = {c["work"] for c in H.hdt_neighbours(g, "A")["components"]}
    assert comps == {"T", "M"}


def test_came_before_in_the_same_place():
    g = _acropoli()
    n = H.hdt_neighbours(g, "C")
    # the temple is of the same place (same highest work, a unit in common)
    # and began before; the other site began before too, but elsewhere
    assert [b["work"] for b in n["came_before"]] == ["T"]
    assert n["came_before"][0]["life"][0] == -50.0
    # the museum is nested in the church: the church is not «before» it (HP3,
    # not another identity), the temple of the same Acropoli is
    assert [b["work"] for b in H.hdt_neighbours(g, "M")["came_before"]] == ["T"]
    assert H.hdt_neighbours(g, "T")["came_before"] == []


def test_neighbours_refuse_what_is_not_a_work():
    with pytest.raises(KeyError):
        H.hdt_neighbours(_acropoli(), "US1")


def test_the_objects_of_the_study_and_the_candidates():
    from s3dgraphy.nodes.study_node import StudyNode
    g = _acropoli()
    assert H.study_objects(g) == {"study": None, "main": [], "specific": []}
    g.add_node(StudyNode("S", "Studio dell'Acropoli"))
    cands = H.study_candidates(g)
    # the crowned works first (the temple, the museum), then the highest scale
    assert [(c["work"], c["why"]) for c in cands] == [
        ("T", ["crowned"]), ("M", ["crowned"]),
        ("A", ["highest_scale"]), ("X", ["highest_scale"])]
    assert all(c["chosen"] is None for c in cands)
    _edge(g, "S", "T", "study_about_heritage")
    _edge(g, "S", "US1", "studied_specifically")
    _edge(g, "S", "M", "studied_specifically")
    o = H.study_objects(g)
    assert o["study"] == "S"
    assert [(m["id"], m["work"], m["crowned"]) for m in o["main"]] == [("T", True, True)]
    assert [s["id"] for s in o["specific"]] == ["US1", "M"]
    chosen = {c["work"]: c["chosen"] for c in H.study_candidates(g)}
    assert chosen["T"] == "main" and chosen["M"] == "specific" and chosen["A"] is None


def test_the_hdt_export_names_the_written_twin(tmp_path):
    from rdflib import ConjunctiveGraph, URIRef
    from s3dgraphy.exporter.rdf_exporter import HDTO, export_hdt_to_rdf
    g = _acropoli()
    t = hdto.declare_part_twin(g, "T")
    path = export_hdt_to_rdf(g, "T", str(tmp_path / "t.trig"), format="trig")
    cg = ConjunctiveGraph()
    cg.parse(path, format="trig")
    twins = {o for _s, _p, o in cg.triples((None, HDTO.HP1_has_digital_twin, None))}
    assert len(twins) == 1
    (iri,) = twins
    assert str(iri).endswith(t.node_id)
    assert (iri, None, None) in cg
