"""MICRO-PT42 · the valuation, the declaration, the work as the anchor of the HDT.

E.D., 11 Dec 2026 (brain ``decisioni/posizione-stratigrafia-landscape-pattern-
hdt``, fifth round): the work acts as HC1 when CROWNED; the crown is at least
one HC10 in force; an HC12 opens or closes a valuation; «one identity – one
HDT»: the proposition set of an HDT is the SLICE of its work; HP3 is derived
from the nesting of the works. HDT-O v1.1 prevails over D7.1.

Two cases: a minimal one, and the Colosseum built here — a work-ensemble with
three works (the Flavian amphitheatre, the fortress of the Frangipane, the
place of the Christian memory) that share units; valuations of different
kinds, one terminated by an HC12.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from s3dgraphy import heritage as H
from s3dgraphy.functional_units import coherence
from s3dgraphy.graph import Graph
from s3dgraphy.nodes import (VALUATION_KINDS, HeritageDeclarationEventNode,
                             HeritageValuationNode)
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.extractor_node import ExtractorNode
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

CONFIG = (pathlib.Path(__file__).resolve().parent.parent / "src" / "s3dgraphy" / "JSON_config")


def _json(name):
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


def _edge(g, s, t, et):
    e = g.add_edge(f"{s}__{et}__{t}", s, t, et)
    assert e.edge_type == et, (s, t, et, e.edge_type)       # not degraded
    return e


# ── the minimal case ────────────────────────────────────────────────────────

def _minimal():
    g = Graph("mini")
    g.add_node(FunctionalUnitNodeGroup("w", "Tempio"))
    g.add_node(StratigraphicUnit("us1", "US1"))
    _edge(g, "us1", "w", "is_in_functional_unit")
    return g


def test_a_work_without_valuation_is_not_crowned():
    g = _minimal()
    assert H.crowned_works(g) == []
    assert not H.is_crowned(g, "w")


def test_one_valuation_in_force_crowns_the_work():
    g = _minimal()
    v = H.add_valuation(g, "w", kind="researcher", name="proposta", start=2026, node_id="v")
    assert isinstance(v, HeritageValuationNode) and v.valuation_kind == "researcher"
    cw = H.crowned_works(g)
    assert [c["work"] for c in cw] == ["w"]
    assert cw[0]["in_force"] == ["v"]
    rec = cw[0]["valuations"][0]
    assert rec["kind"] == "researcher" and rec["start"] == 2026.0 and rec["end"] is None


def test_a_declaration_that_terminates_takes_the_crown_away():
    g = _minimal()
    H.add_valuation(g, "w", kind="institution", start=2004, node_id="v")
    H.add_declaration(g, initiates=["v"], date=2004, node_id="d_open", name="listing")
    assert H.is_crowned(g, "w")
    d = H.add_declaration(g, terminates=["v"], date=2009, node_id="d_close", name="de-listing")
    assert isinstance(d, HeritageDeclarationEventNode)
    assert not H.is_crowned(g, "w")
    # asked at a year: in force between the two acts, not before, not after
    assert H.is_crowned(g, "w", at=2005)
    assert not H.is_crowned(g, "w", at=2003)
    assert not H.is_crowned(g, "w", at=2010)
    rec = H.valuations_of(g, "w")[0]
    assert [a["id"] for a in rec["initiated_by"]] == ["d_open"]
    assert [a["id"] for a in rec["terminated_by"]] == ["d_close"]
    assert rec["terminated_by"][0]["date"] == 2009.0


def test_the_start_of_a_valuation_falls_back_on_the_declaration_that_opened_it():
    g = _minimal()
    H.add_valuation(g, "w", kind="institution", node_id="v")
    H.add_declaration(g, initiates=["v"], date=1980, node_id="d")
    assert not H.is_crowned(g, "w", at=1970)
    assert H.is_crowned(g, "w", at=1990)


def test_an_own_end_closes_a_valuation_too():
    g = _minimal()
    H.add_valuation(g, "w", kind="community", start=1500, end=1700, node_id="v")
    assert not H.is_crowned(g, "w")                 # now: it has ended
    assert H.is_crowned(g, "w", at=1600)
    assert not H.is_crowned(g, "w", at=1700)


def test_a_terminating_declaration_without_date_ends_it_at_any_year():
    g = _minimal()
    H.add_valuation(g, "w", kind="community", start=1500, node_id="v")
    H.add_declaration(g, terminates=["v"], node_id="d")
    assert not H.is_crowned(g, "w", at=1600)


def test_the_kinds_are_a_filter_of_the_crown():
    g = _minimal()
    H.add_valuation(g, "w", kind="researcher", node_id="v")
    assert H.crowned_works(g, kinds=["institution", "community"]) == []
    assert [c["work"] for c in H.crowned_works(g, kinds=["researcher"])] == ["w"]


def test_the_kind_is_one_of_three():
    assert VALUATION_KINDS == ("researcher", "community", "institution")
    with pytest.raises(ValueError):
        HeritageValuationNode("x", valuation_kind="nation")
    g = _minimal()
    with pytest.raises(ValueError):
        H.add_valuation(g, "w", kind="state")


def test_the_dates_are_properties_not_data():
    """The mechanism of the temporal entities: absolute_time_start/end as
    PropertyNodes by has_property — nothing new in the node's data."""
    g = _minimal()
    v = H.add_valuation(g, "w", kind="researcher", start=2026, end=2030, node_id="v")
    assert set(v.data) == {"valuation_kind"}
    props = {g.find_node_by_id(e.edge_target).property_type
             for e in g.edges if e.edge_source == "v" and e.edge_type == "has_property"}
    assert props == {"absolute_time_start", "absolute_time_end"}


# ── the Colosseum ───────────────────────────────────────────────────────────

def _colosseo(*, crown_the_whole=True):
    g = Graph("colosseo")
    for wid, name in (("W0", "Colosseo"), ("W1", "Anfiteatro Flavio"),
                      ("W2", "Fortezza dei Frangipane"), ("W3", "Luogo della memoria cristiana")):
        g.add_node(FunctionalUnitNodeGroup(wid, name))
    for wid in ("W1", "W2", "W3"):
        _edge(g, wid, "W0", "is_in_functional_unit")
    for uid in ("US1", "US2", "US3", "US4"):
        g.add_node(StratigraphicUnit(uid, uid))
    # the shared ring of the arena (US1) carries all three identities
    for wid in ("W1", "W2", "W3"):
        _edge(g, "US1", wid, "is_in_functional_unit")
    _edge(g, "US2", "W1", "is_in_functional_unit")      # Flavian vaults
    _edge(g, "US3", "W2", "is_in_functional_unit")      # medieval walls
    _edge(g, "US4", "W3", "is_in_functional_unit")      # the cross of 1925
    _edge(g, "US3", "US1", "is_after")
    _edge(g, "US3", "US2", "is_after")                  # towards a unit outside W2
    # time and paradata of the shared unit
    g.add_node(EpochNode("E1", "Flavio", 70, 96))
    _edge(g, "US1", "E1", "has_first_epoch")
    g.add_node(PropertyNode("P1", "material", value="travertino", property_type="material"))
    _edge(g, "US1", "P1", "has_property")
    g.add_node(ExtractorNode("X1", "D.01.01"))
    _edge(g, "P1", "X1", "has_data_provenance")
    g.add_node(DocumentNode("D1", "D.01"))
    _edge(g, "X1", "D1", "extracted_from")
    # the valuations
    if crown_the_whole:
        H.add_valuation(g, "W0", kind="institution", name="UNESCO, Centro storico di Roma",
                        start=1980, node_id="V0")
    H.add_valuation(g, "W1", kind="researcher", name="proposta dello studio", start=2026, node_id="V1")
    H.add_valuation(g, "W2", kind="researcher", name="la fortezza come identità", start=2026,
                    node_id="V2")
    H.add_valuation(g, "W3", kind="community", name="memoria del martirio", start=1675,
                    node_id="V3")
    H.add_valuation(g, "W3", kind="institution", name="la Via Crucis delle edicole",
                    node_id="V4")
    H.add_declaration(g, initiates=["V4"], date=1749, name="Benedetto XIV", node_id="HD1")
    H.add_declaration(g, terminates=["V4"], date=1874, name="rimozione delle edicole",
                      node_id="HD2")
    return g


def test_colosseo_four_crowned_works_one_terminated_valuation():
    g = _colosseo()
    cw = {c["work"]: c for c in H.crowned_works(g)}
    assert set(cw) == {"W0", "W1", "W2", "W3"}
    w3 = cw["W3"]
    assert {v["kind"] for v in w3["valuations"]} == {"community", "institution"}
    assert w3["in_force"] == ["V3"]                     # V4 closed by HD2
    v4 = next(v for v in w3["valuations"] if v["id"] == "V4")
    assert not v4["in_force"] and v4["terminated_by"][0]["id"] == "HD2"
    # in 1800 the edicole stood: V4 crowned W3 too
    at_1800 = {c["work"]: c for c in H.crowned_works(g, at=1800)}
    assert set(at_1800["W3"]["in_force"]) == {"V3", "V4"}
    assert "W1" not in at_1800                          # the study is of 2026


def test_colosseo_the_slice_is_the_work_not_the_graph():
    g = _colosseo()
    sl = H.hdt_slice(g, "W2")
    assert sl["works"] == ["W2"]
    assert set(sl["members"]) == {"US1", "US3"}        # the shared unit is in
    assert "US2" not in sl["nodes"] and "US4" not in sl["nodes"]
    assert "W1" not in sl["nodes"] and "W0" not in sl["nodes"]
    assert sl["epochs"] == ["E1"]
    assert {"P1", "X1"} <= set(sl["paradata"]) and sl["documents"] == ["D1"]
    assert sl["valuations"] == ["V2"]
    edges = {(e.edge_source, e.edge_target, e.edge_type)
             for e in g.edges if e.edge_id in set(sl["edges"])}
    assert ("US3", "US1", "is_after") in edges
    assert ("US3", "US2", "is_after") not in edges      # its other end is outside
    assert ("US1", "W1", "is_in_functional_unit") not in edges
    assert ("V2", "W2", "values") in edges


def test_colosseo_the_slice_of_the_whole_holds_the_three_works():
    g = _colosseo()
    sl = H.hdt_slice(g, "W0")
    assert sl["works"] == ["W0", "W1", "W2", "W3"]
    assert set(sl["members"]) == {"US1", "US2", "US3", "US4"}
    assert sl["valuations"] == ["V0"]                   # its own; the others are its components'
    with pytest.raises(KeyError):
        H.hdt_slice(g, "US1")


def test_colosseo_hp3_is_derived_from_the_nesting_of_works():
    g = _colosseo()
    comps = {(c["component"], c["of"]) for c in H.hdt_components(g)}
    assert comps == {("W1", "W0"), ("W2", "W0"), ("W3", "W0")}
    # no edge was written for it
    assert not any(e.edge_type == "has_digital_twin_component" for e in g.edges)


def test_hp3_jumps_over_a_work_that_is_not_crowned():
    g = _colosseo()
    g.add_node(FunctionalUnitNodeGroup("WR", "Centro storico di Roma"))
    g.add_node(FunctionalUnitNodeGroup("WV", "Valle del Colosseo"))
    _edge(g, "W0", "WV", "is_in_functional_unit")
    _edge(g, "WV", "WR", "is_in_functional_unit")
    H.add_valuation(g, "WR", kind="institution", start=1980, node_id="VR")
    comp = next(c for c in H.hdt_components(g) if c["component"] == "W0")
    assert comp == {"component": "W0", "of": "WR", "through": ["WV"]}


def test_colosseo_coherence_warns_a_crowned_work_in_an_uncrowned_one():
    g = _colosseo(crown_the_whole=False)
    assert H.hdt_components(g) == []
    hc = H.heritage_coherence(g)
    assert {(c["work"], c["parent"]) for c in hc["crowned_in_uncrowned"]} == {
        ("W1", "W0"), ("W2", "W0"), ("W3", "W0")}
    it = H.heritage_coherence(g, lang="it")["warnings"]
    assert any("non è coronato" in w for w in it)
    # and the functional coherence carries the voice
    fc = coherence(g)
    assert fc["heritage"]["crowned_in_uncrowned"] and any("[heritage]" in w for w in fc["warnings"])


def test_coherence_a_valuation_without_target_and_a_declaration_without_valuation():
    g = _minimal()
    g.add_node(HeritageValuationNode("lonely", "di nessuno"))
    g.add_node(HeritageDeclarationEventNode("empty", "decreto"))
    hc = H.heritage_coherence(g)
    assert hc["valuations_without_target"] == ["lonely"]
    assert hc["declarations_without_valuation"] == ["empty"]
    assert len(hc["warnings"]) == 2


# ── the datamodel ───────────────────────────────────────────────────────────

def test_the_datamodel_declares_hc10_and_hc12_from_hdto_v11():
    dm = _json("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.118"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode);1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50
    hv = dm["hdto_nodes"]["HeritageValuationNode"]
    hd = dm["hdto_nodes"]["HeritageDeclarationEventNode"]
    assert hv["mapping"]["cidoc"] == "hdto:HC10_Heritage_Valuation"
    assert hv["em_extension"]["subclass_of"] == ["crm:E2_Temporal_Entity"]
    assert hd["mapping"]["cidoc"] == "hdto:HC12_Heritage_Declaration_Event"
    assert hd["em_extension"]["subclass_of"] == ["crm:E13_Attribute_Assignment"]
    kind = hv["properties"]["valuation_kind"]
    assert set(kind["values"]) == set(VALUATION_KINDS)
    assert kind["rdf"]["with_concept"] == "crm:P2_has_type"
    assert dm["referenced_ontology_versions"]["HDT-O"]["version"] == "1.1"
    # not a spatiotemporal entity: dates, no lanes
    assert "HeritageValuationNode" not in dm["spatiotemporal_entities"]["classes"]


def test_the_connections_declare_the_hdto_edges():
    c = _json("s3Dgraphy_connections_datamodel.json")
    assert c["s3Dgraphy_connections_model_version"] in ("1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.78", "1.6.78", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82", "1.6.83", "1.6.84", "1.6.85", "1.6.86", "1.6.87", "1.6.88", "1.6.89", "1.6.90", "1.6.91", "1.6.92", "1.6.93", "1.6.94", "1.6.95", "1.6.96", "1.6.97", "1.6.98", "1.6.99", "1.6.100", "1.6.101", "1.6.102", "1.6.103", "1.6.104", "1.6.105")  # 1.6.68 MICRO-PT43 (HP1 admits the work); 1.6.69 MICRO-PT45
    et = c["edge_types"]
    expect = {"values": ("hdto:HP14_values", ["HeritageValuationNode"],
                         ["FunctionalUnitNodeGroup", "HeritageEntityNode"]),
              # MICRO-PT45 (E.D. 12 Dec 2026): the group, no longer the provisional author
              "regards_as_origin": ("hdto:HP12_regards_as_origin", ["HeritageValuationNode"],
                                    ["CommunityNode"]),
              "initiated": ("hdto:HP16_initiated", ["HeritageDeclarationEventNode"],
                            ["HeritageValuationNode"]),
              "terminated": ("hdto:HP17_terminated", ["HeritageDeclarationEventNode"],
                             ["HeritageValuationNode"]),
              "studied_specifically": ("hdto:HP26_studied_specifically", ["StudyNode"], ["Node"])}
    for k, (iri, src, tgt) in expect.items():
        assert et[k]["mapping"]["cidoc"] == iri, k
        assert et[k]["allowed_connections"] == {"source": src, "target": tgt}, k
        assert et[k]["reverse"]["name"], k
    assert "FunctionalUnitNodeGroup" in et["study_about_heritage"]["allowed_connections"]["target"]
    for k in ("values", "initiated", "terminated", "studied_specifically"):
        assert set(et[k]["ui_phrase"]) == {"as_source", "as_target"}, k
    # MICRO-PT45: the group node exists, the menu may propose HP12
    assert set(et["regards_as_origin"]["ui_phrase"]) == {"as_source", "as_target"}
    tr = _json("datamodel_translations.json")["edge_types"]
    for k in ("values", "initiated", "terminated", "studied_specifically"):
        for d in ("as_source", "as_target"):
            assert tr[k][f"ui_phrase_{d}"]["it"], (k, d)


def test_a_study_names_its_heritage_and_its_specific_object():
    from s3dgraphy.nodes import StudyNode
    g = _colosseo()
    g.add_node(StudyNode("S", "Studio del Colosseo"))
    _edge(g, "S", "W0", "study_about_heritage")         # HP23 on the work
    _edge(g, "S", "US4", "studied_specifically")        # HP26 on a unit


def test_an_edge_the_datamodel_does_not_allow_is_not_written_as_values():
    g = _minimal()
    e = g.add_edge("bad", "us1", "w", "values")
    assert e.edge_type != "values"


# ── round trips ─────────────────────────────────────────────────────────────

def test_the_em_json_round_trip_keeps_valuations_and_declarations():
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    back, _w = parse_emjson(build_emjson(_colosseo()))
    v4 = back.find_node_by_id("V4")
    assert isinstance(v4, HeritageValuationNode) and v4.valuation_kind == "institution"
    assert isinstance(back.find_node_by_id("HD2"), HeritageDeclarationEventNode)
    assert {c["work"] for c in H.crowned_works(back)} == {"W0", "W1", "W2", "W3"}
    assert H.valuations_of(back, "W3")[1]["terminated_by"][0]["date"] == 1874.0


def test_the_rdf_of_an_hdt_carries_its_slice_and_its_hp3(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import HDTO, RDFExporter, export_hdt_to_rdf
    g = _colosseo()
    path = export_hdt_to_rdf(g, "W2", str(tmp_path / "w2.trig"), format="trig")
    ds = rdflib.Dataset()
    ds.parse(path, format="trig")
    ex = RDFExporter(str(tmp_path / "x.ttl"))
    slice_iri = ex.hdt_slice_iri("colosseo", "W2")
    hdt = ex.hdt_iri("colosseo", "W2")
    ctx = ds.graph(slice_iri)
    assert len(ctx) > 0
    node = lambda nid: ex._node_iri("colosseo", nid)  # noqa: E731
    R = rdflib.RDF
    # the crowned work acts as HC1, its HDT contains the slice
    assert (node("W2"), R.type, HDTO.HC1_Heritage_Entity) in ctx
    assert (node("W2"), HDTO.HP1_has_digital_twin, hdt) in ctx
    assert (hdt, HDTO.HP33_contains, slice_iri) in ctx
    assert (slice_iri, R.type, HDTO.HC16_Heritage_Proposition_Set) in ctx
    # HP3 towards the HDT of the whole
    assert (hdt, HDTO.HP3_is_digital_twin_component_of, ex.hdt_iri("colosseo", "W0")) in ctx
    # the slice, not the graph
    subjects = {str(s) for s in ctx.subjects()}
    assert str(node("US1")) in subjects and str(node("US3")) in subjects
    assert str(node("US2")) not in subjects and str(node("US4")) not in subjects
    assert str(node("V3")) not in subjects               # another work's valuation
    # the valuation: HC10, HP14, its kind
    assert (node("V2"), R.type, HDTO.HC10_Heritage_Valuation) in ctx
    assert (node("V2"), HDTO.HP14_values, node("W2")) in ctx
    EMNS = rdflib.Namespace("https://w3id.org/em/ontology#")
    CRM = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    assert (node("V2"), CRM.P2_has_type, EMNS.ValuationByResearcher) in ctx


def test_the_rdf_of_the_terminating_declaration(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import HDTO, RDFExporter, export_hdt_to_rdf
    g = _colosseo()
    path = export_hdt_to_rdf(g, "W3", str(tmp_path / "w3.trig"), format="trig")
    ds = rdflib.Dataset()
    ds.parse(path, format="trig")
    ex = RDFExporter(str(tmp_path / "x.ttl"))
    ctx = ds.graph(ex.hdt_slice_iri("colosseo", "W3"))
    node = lambda nid: ex._node_iri("colosseo", nid)  # noqa: E731
    assert (node("HD2"), rdflib.RDF.type, HDTO.HC12_Heritage_Declaration_Event) in ctx
    assert (node("HD2"), HDTO.HP17_terminated, node("V4")) in ctx
    assert (node("HD1"), HDTO.HP16_initiated, node("V4")) in ctx


def test_no_hdt_for_a_work_that_is_not_crowned(tmp_path):
    from s3dgraphy.exporter.rdf_exporter import export_hdt_to_rdf
    g = _minimal()
    with pytest.raises(ValueError):
        export_hdt_to_rdf(g, "w", str(tmp_path / "w.ttl"))


def test_the_ontologies_declare_the_terms():
    hdto = (CONFIG / "hdto_extension.ttl").read_text(encoding="utf-8")
    for term in ("HC10_Heritage_Valuation", "HC12_Heritage_Declaration_Event", "HP12_regards_as_origin",
                 "HP14_values", "HP16_initiated", "HP17_terminated", "HP26_studied_specifically"):
        assert f"\nhdto:{term}\n" in hdto, term
    em = (CONFIG / "em.ttl").read_text(encoding="utf-8")
    assert 'owl:versionInfo "1.6.67"' in em
    for c in ("ValuationByResearcher", "ValuationByCommunity", "ValuationByInstitution"):
        assert f"\nem:{c}\n    a crm:E55_Type" in em, c
