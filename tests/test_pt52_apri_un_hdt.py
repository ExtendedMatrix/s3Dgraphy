"""MICRO-PT52 · an HDT on its own, without the stratigraphy.

E.D., 12 Dec 2026: «Come posso aprire un singolo hdto e portarlo in emstudio?
Anche senza lavorare con la stratigrafia.» An HDT opened on its own is a light
document centred on one HC1 (an HC1 from outside, or a work that acts as the
HC1): its valuations and the crown, the declarations, the components (HP3), the
studies (HP23 / HP26), the identifications, the twins. No unit, no epoch.

``heritage.hdt_view`` reads that view and the ring of nodes a light document
keeps; ``heritage.hdt_only`` says whether a graph is already such a document;
``heritage.hdt_centre`` names its centre.
"""

from __future__ import annotations

import pytest

from s3dgraphy import api
from s3dgraphy import heritage as H
from s3dgraphy.graph import Graph
from s3dgraphy.nodes import AuthorNode, HeritageEntityNode
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.graph_node import GraphNode
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.nodes.hdt_node import HDTNode
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
from s3dgraphy.nodes.study_node import StudyNode


def _edge(g, s, t, et, **attrs):
    e = g.add_edge(f"{s}__{et}__{t}", s, t, et)
    assert e.edge_type == et, (s, t, et, e.edge_type)       # not degraded
    if attrs:
        e.attributes = dict(attrs)
    return e


def _acropolis():
    """A study of an acropolis: the town T (crowned by an institution) holds
    the sanctuary S (not crowned) that holds the temple W (crowned by a
    researcher's proposal, opened by a declaration); W has two units and an
    epoch; a study is about W (HP23); an HC1 from outside is identified with
    W; W has a twin."""
    g = Graph("acro")
    for wid, name in (("T", "Città alta"), ("S", "Santuario"), ("W", "Tempio")):
        g.add_node(FunctionalUnitNodeGroup(wid, name))
    _edge(g, "S", "T", "is_in_functional_unit")
    _edge(g, "W", "S", "is_in_functional_unit")
    g.add_node(StratigraphicUnit("US1", "US1"))
    g.add_node(StratigraphicUnit("US2", "US2"))
    _edge(g, "US1", "W", "is_in_functional_unit")
    _edge(g, "US2", "W", "is_in_functional_unit")
    _edge(g, "US2", "US1", "is_after")
    g.add_node(EpochNode("E1", "Età arcaica", start_time=-600, end_time=-500))
    _edge(g, "US1", "E1", "has_first_epoch")
    g.add_node(AuthorNode("A", name="Emanuel", surname="Demetrescu"))
    g.add_node(DocumentNode("D", "Scheda"))
    H.add_valuation(g, "T", kind="institution", start=1950, node_id="VT", name="Vincolo")
    H.add_valuation(g, "W", kind="researcher", node_id="VW", name="Proposta")
    _edge(g, "VW", "A", "has_author")
    H.add_declaration(g, initiates=["VW"], date=2026, node_id="DW", name="Delibera")
    g.add_node(StudyNode("ST", "Studio dell'acropoli"))
    _edge(g, "ST", "W", "study_about_heritage")
    g.add_node(HeritageEntityNode("HC", "Tempio (catalogo)"))
    H.identify_with_work(g, "HC", "W", author="A", date="2026", source="D")
    g.add_node(HDTNode("W__hdt", "Tempio HDT"))
    _edge(g, "W", "W__hdt", "has_digital_twin")
    return g


def test_the_view_of_a_crowned_work_is_its_hdto_ring():
    g = _acropolis()
    v = H.hdt_view(g, "W")
    assert v["centre"] == {"id": "W", "name": "Tempio", "node_type": v["centre"]["node_type"],
                           "work": True}
    assert v["crowned"] is True and v["kinds"] == ["researcher"]
    assert [r["id"] for r in v["valuations"]] == ["VW"]
    assert v["declarations"] == ["DW"]
    assert [t["id"] for t in v["twins"]] == ["W__hdt"]
    assert [i["other"] for i in v["identifications"]] == ["HC"]
    assert v["studies"] == [{"id": "ST", "name": "Studio dell'acropoli", "code": None, "role": "main"}]
    # HP3 derived from the nesting: T, jumping over the uncrowned S
    assert [(p["id"], p["through"], p["crowned"]) for p in v["part_of"]] == [("T", ["S"], True)]
    assert v["components"] == []
    ring = set(v["nodes"])
    # the acts, their dates and authors, the identification's author and source
    for nid in ("W", "VW", "DW", "A", "D", "HC", "W__hdt", "ST", "T", "S", "VT"):
        assert nid in ring, nid
    # …and NO research: units, epochs
    assert not ring & {"US1", "US2", "E1"}
    # the edges keep the nesting through S, so HP3 is derivable again
    kept = {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges if e.edge_id in set(v["edges"])}
    assert ("W", "is_in_functional_unit", "S") in kept and ("S", "is_in_functional_unit", "T") in kept
    assert not any(s.startswith("US") or t.startswith("US") for s, _et, t in kept)


def test_the_view_of_a_component_and_of_an_hc1_from_outside():
    g = _acropolis()
    t = H.hdt_view(g, "T")
    assert [(c["id"], c["through"]) for c in t["components"]] == [("W", ["S"])]
    hc = H.hdt_view(g, "HC")
    assert hc["centre"]["work"] is False
    assert [i["other"] for i in hc["identifications"]] == ["W"]
    assert hc["identifications"][0]["other_name"] == "Tempio"
    assert hc["crowned"] is False and hc["valuations"] == []
    with pytest.raises(KeyError):
        H.hdt_view(g, "US1")


def test_the_light_document_of_a_study_is_hdt_only():
    """The ring of a work of a study, cut out as its own graph, is an HDT on
    its own; the study is not."""
    g = _acropolis()
    assert H.hdt_only(g)["only"] is False
    v = H.hdt_view(g, "W")
    keep_n, keep_e = set(v["nodes"]), set(v["edges"])
    light = Graph("acro-hdt")
    for n in g.nodes:
        if n.node_id in keep_n:
            light.add_node(n)
    for e in g.edges:
        if e.edge_id in keep_e:
            light.edges.append(e)
    only = H.hdt_only(light)
    assert only["only"] is True, only["outside"]
    assert only["centre"] == "W"             # the work it was cut around
    again = H.hdt_view(light, "W")
    assert again["crowned"] is True
    assert [p["id"] for p in again["part_of"]] == ["T"]


def test_an_hc1_a_valuation_and_the_graph_alone_round_trip():
    """The check of the MICRO: an em.json with only HC1 + HC10 + HC16 is an
    HDT on its own, centred on the HC1, crowned, and stays so through em.json."""
    g = Graph("solo")
    g.add_node(GraphNode("solo", "Solo HDT"))
    g.add_node(HeritageEntityNode("HC", "Ponte romano"))
    H.add_valuation(g, "HC", kind="community", start=1990, node_id="V", name="Memoria del ponte")
    only = H.hdt_only(g)
    assert only == {"only": True, "centre": "HC", "outside": []}
    v = H.hdt_view(g)
    assert v["centre"]["id"] == "HC" and v["crowned"] is True and v["kinds"] == ["community"]
    # the graph's own paradata group (EMStudio gives every graph one) is no stratigraphy
    from s3dgraphy.nodes.group_node import ParadataNodeGroup
    g.add_node(ParadataNodeGroup("solo_graph_paradata", "Graph paradata"))
    _edge(g, "solo", "solo_graph_paradata", "has_paradata_nodegroup")
    _edge(g, "geo_solo", "solo_graph_paradata", "is_in_paradata_nodegroup")
    assert H.hdt_only(g)["only"] is True
    doc = api.graph_to_emjson(g)
    back, _w = api.load_emjson(doc)
    assert H.hdt_only(back)["only"] is True
    v2 = H.hdt_view(back)
    assert (v2["centre"]["id"], v2["crowned"], v2["kinds"]) == ("HC", True, ["community"])


def test_a_stratigraphic_graph_has_no_centre_and_is_not_hdt_only():
    g = Graph("strat")
    g.add_node(StratigraphicUnit("US1", "US1"))
    assert H.hdt_centre(g) is None
    assert H.hdt_only(g) == {"only": False, "centre": None, "outside": ["US1"]}
    with pytest.raises(KeyError):
        H.hdt_view(g)
