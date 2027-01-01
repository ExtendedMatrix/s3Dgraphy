"""MICRO-PT6 (E.D., 7 Dec 2026): the relations BETWEEN patterns (derived from
their units, declared with their source, compared), the scale «region»
above the territory, the PROPOSED life of a pattern that declares none.

- node datamodel 1.6.62: ``scale`` gains ``region`` (em.ttl 1.6.34,
  em:FunctionalScaleRegion), RDF there and back;
- connections 1.6.63: ``attributes.source`` of a declared relation between
  two patterns (is_after, has_same_time, changed_from);
- :mod:`s3dgraphy.functional_relations` and the Functional Matrix's answer
  (``relations``, ``units[].life_proposed``).
"""
from __future__ import annotations

import json
from pathlib import Path

from s3dgraphy import functional_matrix as FM
from s3dgraphy import functional_relations as FR
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.base_node import load_json_mapping
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.group_node import FUNCTIONAL_SCALES, FunctionalUnitNodeGroup
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

CFG = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"


def _epoch(g, eid, name, start, end):
    g.add_node(EpochNode(eid, name, start, end))


def _first(g, uid, eid):
    g.add_edge(f"{uid}_fe_{eid}", uid, eid, "has_first_epoch")


def _member(g, uid, fid):
    g.add_edge(f"{uid}_in_{fid}", uid, fid, "is_in_functional_unit")


def _villa_castle_strati():
    """SYNTHETIC. The villa (USM1, USM2, US3) and the castle (USM10, USM11,
    US12) stratified: the castle's walls lie ON the villa's (USM10 overlies
    USM1, USM11 cuts US3, US12 fills… USM2 abuts nothing). USM1 is reused by
    the castle too (shared: it counts for neither). The castle changed_from
    the villa (succession). A tower inside the castle (nested, not compared).
    City and Province drawn from above, no units; the Temple in the City
    declared Roman."""
    g = Graph("VCS", name="villa-castello stratificato")
    _epoch(g, "EP_ROM", "Romana", 0, 400)
    _epoch(g, "EP_MED", "Medievale", 1100, 1400)
    for uid in ("USM1", "USM2", "US3"):
        g.add_node(StratigraphicUnit(uid, uid))
        _first(g, uid, "EP_ROM")
    for uid in ("USM10", "USM11", "US12", "USM13"):
        g.add_node(StratigraphicUnit(uid, uid))
        _first(g, uid, "EP_MED")
    g.add_edge("e1", "USM10", "USM1", "overlies")
    g.add_edge("e2", "USM11", "US3", "cuts")
    g.add_edge("e3", "US12", "USM2", "overlies")
    villa = FunctionalUnitNodeGroup("VILLA", "villa", scale="building")
    castle = FunctionalUnitNodeGroup("CASTLE", "castello", scale="building")
    tower = FunctionalUnitNodeGroup("TOWER", "torre", scale="room")
    for fu in (villa, castle, tower):
        g.add_node(fu)
    _first(g, "VILLA", "EP_ROM")
    _first(g, "CASTLE", "EP_MED")
    for uid in ("USM1", "USM2", "US3"):
        _member(g, uid, "VILLA")
    for uid in ("USM1", "USM10", "USM11", "US12"):
        _member(g, uid, "CASTLE")
    _member(g, "USM13", "TOWER")
    _member(g, "TOWER", "CASTLE")
    g.add_edge("e4", "USM13", "USM10", "abuts")
    cf = g.add_edge("CASTLE_cf_VILLA", "CASTLE", "VILLA", "changed_from")
    cf.attributes.update({"change_type": "transformation", "origin": "user"})
    return g


def _from_above(g):
    """City and Province (no units), the Temple inside the City (declared
    Roman, no units either): the region's chain of PT5."""
    g.add_node(DocumentNode("D.01", "Itinerarium"))
    temple = FunctionalUnitNodeGroup("TEMPLE", "Tempio", scale="building")
    city = FunctionalUnitNodeGroup("CITY", "Città", scale="territory")
    prov = FunctionalUnitNodeGroup("PROV", "Provincia", scale="region")
    other = FunctionalUnitNodeGroup("CITY2", "Altra città", scale="territory")
    for fu in (temple, city, prov, other):
        g.add_node(fu)
    _first(g, "TEMPLE", "EP_ROM")
    _member(g, "TEMPLE", "CITY")
    _member(g, "CITY", "PROV")
    _member(g, "CITY2", "PROV")
    e = g.add_edge("CITY2_after_CITY", "CITY2", "CITY", "is_after")
    e.attributes.update({"origin": "user", "source": "D.01"})
    return g


# ── the datamodel ────────────────────────────────────────────────────────────

def test_region_is_the_widest_scale_there_and_back():
    assert FUNCTIONAL_SCALES[0] == "region" and FUNCTIONAL_SCALES[1] == "territory"
    dm = load_json_mapping("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.113"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.);   1.6.68 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà, la posizione ricavata);1.6.67 dal 8 dic 2026 (MICRO-PT16: i punti quota dall'import mappato, spot_height allargato); 1.6.66 dal 8 dic 2026 (MICRO-PT14: l'epoca a cui si riferisce l'estrattore, ExtractorNode data.refers_to); 1.6.65 dal 8 dic 2026 (MICRO-PT13: le origini dei parametri, la carta degli interri, la campagna di carotaggio); 1.6.64 MICRO-PT12; 1.6.63 MICRO-PT10: la scala insediamento
    sc = dm["group_nodes"]["GroupNode"]["subtypes"]["FunctionalUnitNodeGroup"]["properties"]["scale"]
    assert tuple(sc["values"]) == FUNCTIONAL_SCALES
    assert sc["labels"]["region"] == "region"
    assert sc["rdf"]["concepts"]["region"] == "em:FunctionalScaleRegion"
    ttl = (CFG / "em.ttl").read_text(encoding="utf-8")
    assert 'owl:versionInfo "1.6.64"' in ttl
    assert "em:FunctionalScaleRegion\n    a crm:E55_Type" in ttl
    assert dm["referenced_ontology_versions"]["CRMem"]["version"] == "1.6.64"
    assert FunctionalUnitNodeGroup("p", "Provincia", scale="region").scale == "region"


def test_region_round_trips_through_rdf(tmp_path):
    import pytest
    rdflib = pytest.importorskip("rdflib")
    from rdflib import Namespace
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = _from_above(_villa_castle_strati())
    path = tmp_path / "pt6.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    store = rdflib.Graph()
    store.parse(str(path), format="turtle")
    CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    EM = Namespace("https://w3id.org/em/ontology#")
    prov = next(s for s in store.subjects() if str(s).endswith("/node/PROV"))
    assert (prov, CRM.P2_has_type, EM.FunctionalScaleRegion) in store
    back = {n.node_id: n for n in RDFImporter().parse(str(path))[0].nodes}
    assert back["PROV"].data.get("scale") == "region"
    assert back["CITY"].data.get("scale") == "territory"


def test_the_source_of_a_declared_relation_is_in_the_connections():
    conn = load_json_mapping("s3Dgraphy_connections_datamodel.json")
    assert conn["s3Dgraphy_connections_model_version"] == "1.6.101"  #   1.6.74 MICRO-PT56 (includes_study from a StudyNode: the sub-study);  1.6.71 MICRO-DM1 (sampled_from);1.6.70 MICRO-PT46 (is_referred_to_by, HP25 to a document); 1.6.69 MICRO-PT45 (had_target, identified_with);1.6.68 MICRO-PT43 (HP1 admits the work); 1.6.67 MICRO-PT42 (archi HDT-O: values, initiated, terminated, regards_as_origin, studied_specifically);   1.6.66 dal 11 dic 2026 (MICRO-PT40: la frase di is_in_functional_unit); 1.6.65 dal 8 dic 2026 (MICRO-PT13: le origini dei parametri, la carta degli interri, la campagna di carotaggio); 1.6.64 MICRO-PT8
    assert "source" in conn["edge_types"]["changed_from"]["attributes"]
    assert "1.6.63" in conn["_relative_chronology_origin_note"]
    for name in ("is_after", "has_same_time", "changed_from"):
        ac = conn["edge_types"][name]["allowed_connections"]
        assert "FunctionalUnitNodeGroup" in ac["source"] and "FunctionalUnitNodeGroup" in ac["target"]


# ── the relations ────────────────────────────────────────────────────────────

def test_the_order_is_derived_from_the_units_and_consolidates_the_succession():
    g = _villa_castle_strati()
    out = FR.pattern_relations(g)
    rels = {r["id"]: r for r in out["relations"]}
    succ = rels["succession:CASTLE_cf_VILLA"]
    assert succ["a"] == "VILLA" and succ["b"] == "CASTLE"
    assert succ["status"] == FR.CONSOLIDATED
    # villa before castle by e1, e2, e3 (USM1 shared: e1 counts? USM1 is in both → no)
    d = succ["derived"]
    assert d["before"] == "VILLA" and not d["mixed"]
    assert d["ab"] == 2 and d["ba"] == 0          # e2, e3 — e1 touches the shared USM1
    # the tower is in the castle: never compared with it; with the villa through USM13 → USM10? no
    assert not [r for r in out["relations"] if {r["a"], r["b"]} == {"TOWER", "CASTLE"}]
    # no derived order duplicates the judged succession
    assert not [r for r in out["relations"] if r["kind"] == FR.ORDER and {r["a"], r["b"]} == {"VILLA", "CASTLE"}]
    # contact: the physical relations e2, e3 only (MICRO-PT22: the shared USM1 is no contact)
    c = rels["contact:CASTLE:VILLA"]["derived"]
    assert "shared" not in c and set(c["physical"]) == {"e2", "e3"}
    assert out["conflicts"] == []
    json.dumps(out)


def test_mixed_relations_give_no_order_and_contradict_a_declaration():
    g = _villa_castle_strati()
    g.add_edge("e9", "USM2", "US12", "overlies")    # a villa unit ON a castle unit
    out = FR.pattern_relations(g, lang="it")
    succ = {r["id"]: r for r in out["relations"]}["succession:CASTLE_cf_VILLA"]
    assert succ["status"] == FR.CONFLICT and succ["reason"] == "mixed"
    assert succ["derived"]["before"] is None and succ["derived"]["ba"] == 1
    assert len(out["conflicts"]) == 1 and "da verificare" in out["conflicts"][0]["text"]


def test_a_declared_order_against_the_units_is_a_conflict():
    g = _villa_castle_strati()
    e = g.add_edge("VILLA_after_CASTLE", "VILLA", "CASTLE", "is_after")   # villa AFTER castle: wrong
    e.attributes["origin"] = "user"
    out = FR.pattern_relations(g)
    r = {r["id"]: r for r in out["relations"]}["order:VILLA_after_CASTLE"]
    assert (r["a"], r["b"]) == ("CASTLE", "VILLA") and r["status"] == FR.CONFLICT and r["reason"] == "opposite"
    assert any("to verify" in c["text"] for c in out["conflicts"])
    # a declared contemporaneity against a strict derived order too
    g2 = _villa_castle_strati()
    g2.add_edge("ST", "VILLA", "CASTLE", "has_same_time")
    r2 = {r["id"]: r for r in FR.pattern_relations(g2)["relations"]}["same_time:ST"]
    assert r2["status"] == FR.CONFLICT and r2["reason"] == "ordered"


def test_patterns_from_above_have_declared_relations_with_their_source():
    g = _from_above(_villa_castle_strati())
    out = FR.pattern_relations(g)
    r = {r["id"]: r for r in out["relations"]}["order:CITY2_after_CITY"]
    assert r["status"] == FR.DECLARED and (r["a"], r["b"]) == ("CITY", "CITY2")
    assert r["declared"]["source"] == {"id": "D.01", "name": "Itinerarium", "type": "document", "found": True} \
        or r["declared"]["source"]["id"] == "D.01"
    assert r["derived"] is None


# ── the proposed life ────────────────────────────────────────────────────────

def test_a_pattern_without_life_gets_a_proposal_never_written():
    g = _from_above(_villa_castle_strati())
    before = len(g.edges)
    p = FR.proposed_life(g, "CITY")
    assert p["life"] == [0.0, 400.0] and p["from"] == ["TEMPLE"]
    # recursively: the province from the city's proposal
    assert FR.proposed_life(g, "PROV")["life"] == [0.0, 400.0]
    # a declared life wins: no proposal
    assert FR.proposed_life(g, "TEMPLE") is None
    # nothing under it dated: no proposal
    assert FR.proposed_life(g, "CITY2") is None
    assert FR.proposed_epochs(g, (0.0, 400.0)) == {"first": "EP_ROM", "last": None}
    assert len(g.edges) == before


def test_the_functional_matrix_answers_relations_and_the_proposed_life():
    g = _from_above(_villa_castle_strati())
    out = FM.functional_matrix(g, lang="en")
    units = {u["id"]: u for u in out["units"]}
    city = units["CITY"]
    assert city["life"] == (None, None) or list(city["life"]) == [None, None]
    lp = city["life_proposed"]
    assert lp["life"] == [0.0, 400.0] and lp["lane"] == "EP_ROM" and lp["lanes"] == ["EP_ROM"]
    assert lp["epochs"] == {"first": "EP_ROM", "last": None}
    assert units["VILLA"]["life_proposed"] is None
    assert units["CITY2"]["life_proposed"] is None
    assert {r["kind"] for r in out["relations"]["relations"]} >= {"succession", "order", "contact"}
    json.dumps(out)
