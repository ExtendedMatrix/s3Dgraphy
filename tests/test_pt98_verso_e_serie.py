"""MICRO-PT98 (E.D., 22 Dec 2026, 17:48: «Per 2 3 e 4 concordo con le tue
proposte») · the arrow of ``changed_from``, the series in two more edges, the
3D model of VSF, RSF and serVSF.

Connections 1.6.80:

1. ``changed_from`` runs from the NEW position to the ORIGINAL one, everywhere,
   read as its name («RSF 120b changed from USV/s 120»). The readers and the
   writers of the library already did so; the description and the scope note
   of 22 Nov said the opposite and are corrected (translations too). An arc
   drawn the other way is found by the epochs of birth and PROPOSED for
   turning (``functional_units.changed_from_reversed``), never converted.
2. ``is_part_of`` admits serSU, serUSD, serUSVs, serUSVn as source and target;
   ``is_observed_in`` admits serSU and serUSD; ``sampled_from`` and
   ``identified_with`` stay as they are. A series as container takes no
   terminus post quem from what is part of it.
3. ``has_representation_model_sf`` admits VSF, RSF and serVSF as source.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from s3dgraphy import api
from s3dgraphy import functional_units as FU
from s3dgraphy.edges.connection_resolver import connection_allowed
from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.representation_node import RepresentationModelSpecialFindNode
from s3dgraphy.nodes.sample_node import SampleNode
from s3dgraphy.nodes.stratigraphic_node import (
    DocumentaryStratigraphicUnit, NonStructuralVirtualStratigraphicUnit, ReusedSpecialFind,
    SeriesOfDocumentaryStratigraphicUnit, SeriesOfNonStructuralVirtualStratigraphicUnit,
    SeriesOfStratigraphicUnit, SeriesOfStructuralVirtualStratigraphicUnit,
    SeriesOfVirtualSpecialFindUnit, SpecialFindUnit, StratigraphicUnit,
    StructuralVirtualStratigraphicUnit, VirtualSpecialFindUnit)
from s3dgraphy.resolvers.builtin_rules import containment_tpq, member_start

CFG = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"
CONN = CFG / "s3Dgraphy_connections_datamodel.json"
I18N = CFG / "datamodel_translations.json"

SERIES4 = [SeriesOfStratigraphicUnit, SeriesOfDocumentaryStratigraphicUnit,
           SeriesOfStructuralVirtualStratigraphicUnit,
           SeriesOfNonStructuralVirtualStratigraphicUnit]
REAL_SERIES = [SeriesOfStratigraphicUnit, SeriesOfDocumentaryStratigraphicUnit]
VIRTUAL_SERIES = [SeriesOfStructuralVirtualStratigraphicUnit,
                  SeriesOfNonStructuralVirtualStratigraphicUnit, SeriesOfVirtualSpecialFindUnit]


def _dm():
    return json.loads(CONN.read_text("utf-8"))


def _epoch(g, eid, name, start, end):
    g.add_node(EpochNode(eid, name=name, start_time=start, end_time=end))
    return eid


def _born(g, nid, eid):
    g.add_edge(f"{nid}_first_{eid}", nid, eid, "has_first_epoch")


def _rt(g):
    g2, warnings = parse_emjson(json.loads(json.dumps(build_emjson(g))))
    return g2, warnings


def _edges(g, et):
    return {(e.edge_source, e.edge_target) for e in g.edges if e.edge_type == et}


# ── 1 · the arrow of changed_from ────────────────────────────────────────────

def test_the_datamodel_says_new_to_original():
    d = _dm()
    assert d["s3Dgraphy_connections_model_version"] == "1.6.104"
    assert "v1.6.80 (22 Dec 2026, MICRO-PT98" in d["description"]  # 1.6.81 since 23 Dec 2026 (the bag of finds)
    cf = d["edge_types"]["changed_from"]
    assert "It runs from the unit in the NEW position to the unit in the ORIGINAL one" in cf["description"]
    assert "It runs from the unit in the ORIGINAL position" not in cf["description"]
    assert "«RSF 120b changed from USV/s 120»" in cf["description"]
    assert "From the NEW position to the ORIGINAL one" in cf["scope_note"]
    assert "changed_from runs from RSF 120b to USV/s 120" in cf["scope_note"]
    assert "from USV/s 120 to RSF 120b" not in cf["scope_note"]
    # the rest of the decision of 22 Nov stands
    assert "DO NOT USE for a change of FUNCTION" in cf["scope_note"]
    assert "suffix b" in cf["scope_note"]
    assert cf["ui_phrase"]["as_source"] == "{node} changed from {x}"


def test_the_translations_follow_in_every_language():
    tr = json.loads(I18N.read_text("utf-8"))
    assert tr["version"] == "1.55"
    cf = tr["edge_types"]["changed_from"]
    d = _dm()["edge_types"]["changed_from"]
    assert cf["description"]["en"] == d["description"]
    assert cf["scope_note"]["en"] == d["scope_note"]
    assert "Va dall'unità nella posizione NUOVA all'unità nella posizione D'ORIGINE" in cf["description"]["it"]
    assert "il changed_from va dalla RSF 120b alla USV/s 120" in cf["scope_note"]["it"]
    for lang in tr["languages"]:
        # the description says the correction and its example in every language
        desc = cf["description"][lang]
        assert "MICRO-PT98" in desc and "US-b changed_from US" in desc, lang
        assert desc.find("RSF 120b") < desc.find("USV/s 120", desc.find("RSF 120b")), lang
        # the narrative of the scope note ends on the original: «… RSF 120b → USV/s 120»
        note = cf["scope_note"][lang]
        assert note.rfind("RSF 120b") < note.rfind("USV/s 120"), lang
        assert "MICRO-PT98" in note or lang == "en" or "120b" in note, lang


def test_the_library_already_reads_new_to_original():
    """member_start, the instance chain, the chain between works and the RDF
    projection read the source as the NEW one."""
    g = Graph("g")
    _epoch(g, "ROM", "Roman", 1, 200)
    _epoch(g, "LATE", "5th c.", 400, 499)
    g.add_node(StructuralVirtualStratigraphicUnit("U120", "USV/s 120"))
    g.add_node(ReusedSpecialFind("R120b", "RSF 120b"))
    g.add_node(StratigraphicUnit("W", "US 7 the channel"))
    _born(g, "U120", "ROM")
    _born(g, "R120b", "LATE")
    _born(g, "W", "LATE")
    g.add_edge("cf", "R120b", "U120", "changed_from")
    g.add_edge("in", "R120b", "W", "is_part_of")
    # the reused capital dates the channel by the capital it was (epoch of the ORIGINAL)
    value, original = member_start(g, g.find_node_by_id("R120b"))
    assert (value, original.node_id) == (1.0, "U120")
    # the instance chain, oldest first
    assert [r["id"] for r in api.epoch_instances(g, "R120b")] == ["U120", "R120b"]
    assert FU.changed_from_reversed(g) == []
    # between works: latter = source
    g.add_node(FunctionalUnitNodeGroup("castle", "Castle"))
    g.add_node(FunctionalUnitNodeGroup("villa", "Villa"))
    g.add_edge("t", "castle", "villa", "changed_from")
    t = FU.transformations(g, "castle")[0]
    assert (t["latter"], t["former"]) == ("castle", "villa")


def test_rdf_writes_the_new_as_a_presence_of_the_original(tmp_path):
    import rdflib
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = Graph("cf_rdf")
    _epoch(g, "ROM", "Roman", 1, 200)
    g.add_node(StructuralVirtualStratigraphicUnit("U120", "USV/s 120"))
    g.add_node(ReusedSpecialFind("R120b", "RSF 120b"))
    _born(g, "U120", "ROM")
    g.add_edge("cf", "R120b", "U120", "changed_from")
    ttl = RDFExporter(str(tmp_path / "a.ttl"), format="turtle").export_single_graph(g)
    rg = rdflib.Graph()
    rg.parse(ttl, format="turtle")
    crm = "http://www.cidoc-crm.org/cidoc-crm/"             # MICRO-CID6: one object
    pairs = [(str(s), str(o)) for s, presence in rg.subject_objects(rdflib.URIRef(crm + "P195i_had_presence"))
             for o in rg.objects(presence, rdflib.URIRef(crm + "P195_was_a_presence_of"))]
    assert len(pairs) == 1 and pairs[0][0].endswith("R120b") and pairs[0][1].endswith("U120")
    back = RDFImporter().parse(ttl)[0]
    assert _edges(back, "changed_from") == {("R120b", "U120")}


def test_graphml_and_xlsx_keep_the_arrow(tmp_path):
    from s3dgraphy.exporter.graphml.graphml_exporter import GraphMLExporter
    from s3dgraphy.exporter.unified_xlsx_exporter import write_unified_xlsx
    from s3dgraphy.importer.import_graphml import GraphMLImporter
    from s3dgraphy.importer.unified_xlsx_importer import UnifiedXLSXImporter
    g = Graph("cf_files")
    _epoch(g, "ROM", "Roman", 1, 200)
    _epoch(g, "LATE", "Late", 400, 499)
    g.add_node(StratigraphicUnit("US12", "US12"))
    g.add_node(StratigraphicUnit("US12b", "US12b"))
    _born(g, "US12", "ROM")
    _born(g, "US12b", "LATE")
    g.add_edge("cf", "US12b", "US12", "changed_from")
    out = tmp_path / "c.graphml"
    GraphMLExporter(g).export(str(out))
    gm = GraphMLImporter(str(out), Graph(graph_id="back")).parse()
    names = {n.node_id: n.name for n in gm.nodes}
    pairs = {(names[s], names[t]) for s, t in _edges(gm, "changed_from")}
    assert pairs == {("US12b", "US12")}
    assert FU.changed_from_reversed(gm) == []
    xl = tmp_path / "c.xlsx"
    write_unified_xlsx(g, str(xl))
    gx = UnifiedXLSXImporter(str(xl)).parse()
    names = {n.node_id: n.name for n in gx.nodes}
    pairs = {(names.get(s, s), names.get(t, t)) for s, t in _edges(gx, "changed_from")}
    assert pairs == {("US12b", "US12")}


def _chain(direction="right"):
    """The capital: SF found today ← USD of the collapse ← US in its Roman place."""
    g = Graph("chain")
    _epoch(g, "ROM", "Roman", 1, 200)
    _epoch(g, "POST", "Post antiquity", 500, 1500)
    _epoch(g, "TODAY", "Today", 1900, 2026)
    g.add_node(StratigraphicUnit("A", "US 5000"))
    g.add_node(DocumentaryStratigraphicUnit("B", "USD 5000b"))
    g.add_node(SpecialFindUnit("C", "SF 5000c"))
    _born(g, "A", "ROM")
    _born(g, "B", "POST")
    _born(g, "C", "TODAY")
    if direction == "right":
        g.add_edge("e1", "B", "A", "changed_from")
        g.add_edge("e2", "C", "B", "changed_from")
    else:
        g.add_edge("e1", "A", "B", "changed_from")
        g.add_edge("e2", "B", "C", "changed_from")
    return g


def test_a_chain_written_new_to_original_is_silent():
    assert FU.changed_from_reversed(_chain("right")) == []
    assert api.changed_from_reversed(_chain("right")) == []


def test_a_chain_written_the_other_way_is_proposed_for_turning():
    g = _chain("wrong")
    rev = FU.changed_from_reversed(g)
    assert [(r["edge_id"], r["new"], r["original"]) for r in rev] == [("e1", "A", "B"), ("e2", "B", "C")]
    assert rev[0]["new_epoch"] == "ROM" and rev[0]["original_epoch"] == "POST"
    assert rev[0]["new_start"] == 1.0 and rev[0]["original_start"] == 500.0
    assert "The user decides" in rev[0]["proposal"]
    it = FU.changed_from_reversed(g, lang="it")[0]["proposal"]
    assert "girare la freccia" in it and "Decide l'utente" in it
    # nothing written by the reading
    assert _edges(g, "changed_from") == {("A", "B"), ("B", "C")}


def test_never_a_silent_conversion_at_load():
    g = _chain("wrong")
    g2, _ = _rt(g)
    assert _edges(g2, "changed_from") == {("A", "B"), ("B", "C")}
    assert len(FU.changed_from_reversed(g2)) == 2


def test_turning_the_arrow_keeps_the_edge():
    g = _chain("wrong")
    g.find_edge_by_id("e1").attributes = {"note": "anastylosis"}
    out = api.turn_changed_from(g, "e1")
    assert out == {"edge_id": "e1", "edge_type": "changed_from", "source": "B", "target": "A"}
    e = g.find_edge_by_id("e1")
    assert (e.edge_source, e.edge_target, e.edge_type) == ("B", "A", "changed_from")
    assert e.attributes == {"note": "anastylosis"}
    api.turn_changed_from(g, "e2")
    assert FU.changed_from_reversed(g) == []
    assert _edges(g, "changed_from") == _edges(_chain("right"), "changed_from")
    with pytest.raises(ValueError):
        api.turn_changed_from(g, "A_first_ROM")
    with pytest.raises(ValueError):
        api.turn_changed_from(g, "nope")


def test_changed_to_is_read_the_other_way_round():
    g = _chain("right")
    g.remove_edge("e1")
    g.add_edge("e1", "A", "B", "changed_to")          # = B changed_from A: right
    assert FU.changed_from_reversed(g) == []
    g.remove_edge("e1")
    g.add_edge("e1", "B", "A", "changed_to")          # = A changed_from B: wrong
    assert [r["edge_id"] for r in FU.changed_from_reversed(g)] == ["e1"]


def test_undecidable_cases_are_silent():
    # no epochs
    g = Graph("u")
    g.add_node(StratigraphicUnit("A", "US 1"))
    g.add_node(StratigraphicUnit("Ab", "US 1b"))
    g.add_edge("e", "A", "Ab", "changed_from")
    assert FU.changed_from_reversed(g) == []
    # one side dated only
    _epoch(g, "ROM", "Roman", 1, 200)
    _born(g, "A", "ROM")
    assert FU.changed_from_reversed(g) == []
    # both in the same epoch (the find and the USD of its collapse drawn together)
    _born(g, "Ab", "ROM")
    assert FU.changed_from_reversed(g) == []
    # two epochs starting in the same year
    g2 = Graph("u2")
    _epoch(g2, "P1", "Phase 1", 100, 150)
    _epoch(g2, "P2", "Phase 2", 100, 200)
    g2.add_node(StratigraphicUnit("A", "US 1"))
    g2.add_node(StratigraphicUnit("Ab", "US 1b"))
    _born(g2, "A", "P1")
    _born(g2, "Ab", "P2")
    g2.add_edge("e", "A", "Ab", "changed_from")
    assert FU.changed_from_reversed(g2) == []


def test_a_find_of_today_in_an_ancient_layer_is_no_false_alarm():
    """An SF carries the epoch of its finding (or deposition), never of its
    making: found today in a Roman layer, changed from the capital in its
    Roman place, it is never older than its original."""
    g = Graph("sf")
    _epoch(g, "ROM", "Roman", 1, 200)
    _epoch(g, "LATE", "Late antique", 300, 450)
    g.add_node(StructuralVirtualStratigraphicUnit("U", "USV/s 120"))
    g.add_node(SpecialFindUnit("SF", "SF 120c"))
    g.add_node(StratigraphicUnit("L", "US 40 the deposit"))
    _born(g, "U", "ROM")
    _born(g, "L", "LATE")
    _born(g, "SF", "LATE")                      # the epoch of its deposition
    g.add_edge("in", "SF", "L", "is_part_of")
    g.add_edge("cf", "SF", "U", "changed_from")
    assert FU.changed_from_reversed(g) == []


def test_the_sub_epoch_reads_its_parent():
    g = _chain("right")
    _epoch(g, "SUB", "Collapse", None, None)
    g.add_edge("sub", "POST", "SUB", "has_sub_epoch")
    g.remove_edge("B_first_POST")
    _born(g, "B", "SUB")                        # 500 through its parent
    assert FU.changed_from_reversed(g) == []


# ── 2 · the series in is_part_of and in is_observed_in ───────────────────────

@pytest.mark.parametrize("cls", SERIES4, ids=lambda c: c.node_type)
def test_is_part_of_admits_the_series_both_ways(cls):
    d = _dm()["edge_types"]["is_part_of"]["allowed_connections"]
    assert cls.__name__ in d["source"] and cls.__name__ in d["target"]
    g = Graph("p")
    g.add_node(cls("S", "series"))
    g.add_node(StratigraphicUnit("US12", "US 12"))
    g.add_node(NonStructuralVirtualStratigraphicUnit("USV146", "USV146"))
    g.add_edge("in", "S", "US12", "is_part_of")       # the series part of the wall
    g.add_edge("of", "USV146", "S", "is_part_of")     # the column part of its series
    assert _edges(g, "is_part_of") == {("S", "US12"), ("USV146", "S")}
    g2, warnings = _rt(g)
    assert _edges(g2, "is_part_of") == {("S", "US12"), ("USV146", "S")}
    assert not [w for w in warnings if "generic_connection" in str(w)]
    assert g2.find_node_by_id("S").node_type == cls.node_type


def test_is_observed_in_admits_the_real_series_only():
    from s3dgraphy.nodes.landscape_unit_node import TopographicUnitNode
    d = _dm()["edge_types"]["is_observed_in"]["allowed_connections"]
    for cls in REAL_SERIES:
        assert cls.__name__ in d["source"]
        assert connection_allowed(cls, TopographicUnitNode, "is_observed_in")
    for cls in VIRTUAL_SERIES:
        assert cls.__name__ not in d["source"]
        assert not connection_allowed(cls, TopographicUnitNode, "is_observed_in")
    g = Graph("o")
    g.add_node(TopographicUnitNode("UT3", "UT 3"))
    g.add_node(SeriesOfStratigraphicUnit("S", "the floor slabs"))
    g.add_node(SeriesOfNonStructuralVirtualStratigraphicUnit("V", "the columns"))
    g.add_edge("o1", "S", "UT3", "is_observed_in")
    g.add_edge("o2", "V", "UT3", "is_observed_in")
    assert _edges(g, "is_observed_in") == {("S", "UT3")}
    assert ("V", "UT3") in _edges(g, "generic_connection")
    g2, _ = _rt(g)
    assert _edges(g2, "is_observed_in") == {("S", "UT3")}


def test_sampled_from_and_identified_with_stay_as_they_are():
    from s3dgraphy.nodes.heritage_entity_node import HeritageEntityNode
    dm = _dm()["edge_types"]
    sf = dm["sampled_from"]["allowed_connections"]
    iw = dm["identified_with"]["allowed_connections"]
    for cls in SERIES4 + [SeriesOfVirtualSpecialFindUnit]:
        assert cls.__name__ not in sf["target"]
        assert cls.__name__ not in iw["target"]
        assert not connection_allowed(SampleNode, cls, "sampled_from")
        assert not connection_allowed(HeritageEntityNode, cls, "identified_with")
    assert "MICRO-PT98" in sf["_note"] and "physical individual" in sf["_note"]
    assert "MICRO-PT98" in iw["_note"] and "WORK that holds the series" in iw["_note"]


def test_a_series_takes_no_tpq_from_what_is_part_of_it():
    g = Graph("t")
    _epoch(g, "ROM", "Roman", 1, 200)
    _epoch(g, "REST", "Restoration", 1950, 2000)
    g.add_node(SeriesOfNonStructuralVirtualStratigraphicUnit("S", "USV145 the columns"))
    g.add_node(NonStructuralVirtualStratigraphicUnit("C1", "USV146"))
    g.add_node(NonStructuralVirtualStratigraphicUnit("C2", "USV147 restored"))
    _born(g, "S", "ROM")
    _born(g, "C1", "ROM")
    _born(g, "C2", "REST")
    g.add_edge("p1", "C1", "S", "is_part_of")
    g.add_edge("p2", "C2", "S", "is_part_of")
    assert containment_tpq(g, g.find_node_by_id("S")) is None
    # the same holds for the serVSF already admitted
    g.add_node(SeriesOfVirtualSpecialFindUnit("SV", "the tiles"))
    g.add_node(VirtualSpecialFindUnit("T", "the tile"))
    _born(g, "T", "REST")
    g.add_edge("p3", "T", "SV", "is_part_of")
    assert containment_tpq(g, g.find_node_by_id("SV")) is None


def test_a_series_as_member_still_dates_its_container():
    g = Graph("m")
    _epoch(g, "ROM", "Roman", 1, 200)
    _epoch(g, "MED", "Medieval", 900, 1100)
    g.add_node(StratigraphicUnit("US12", "US 12 the wall"))
    g.add_node(SeriesOfStratigraphicUnit("S", "the brick courses"))
    _born(g, "US12", "ROM")
    _born(g, "S", "MED")
    g.add_edge("p", "S", "US12", "is_part_of")
    value, witness = containment_tpq(g, g.find_node_by_id("US12"))
    assert (value, witness.node_id) == (900.0, "S")


def test_a_series_in_the_rdf_projection_stays_true(tmp_path):
    import rdflib
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    from s3dgraphy.nodes.landscape_unit_node import TopographicUnitNode
    g = Graph("ser_rdf")
    g.add_node(SeriesOfNonStructuralVirtualStratigraphicUnit("S", "USV145"))
    g.add_node(NonStructuralVirtualStratigraphicUnit("C", "USV146"))
    g.add_node(StratigraphicUnit("US12", "US 12"))
    g.add_node(SeriesOfStratigraphicUnit("B", "brick courses"))
    g.add_node(TopographicUnitNode("UT3", "UT 3"))
    g.add_node(SeriesOfDocumentaryStratigraphicUnit("D", "the slabs seen"))
    g.add_edge("p1", "C", "S", "is_part_of")
    g.add_edge("p2", "B", "US12", "is_part_of")
    g.add_edge("o1", "D", "UT3", "is_observed_in")
    ttl = RDFExporter(str(tmp_path / "s.ttl"), format="turtle").export_single_graph(g)
    rg = rdflib.Graph()
    rg.parse(ttl, format="turtle")
    p46i = rdflib.URIRef("http://www.cidoc-crm.org/cidoc-crm/P46i_forms_part_of")
    ap21i = rdflib.URIRef("http://www.cidoc-crm.org/extensions/crmarchaeo/AP21i_is_contained_in")
    pairs = {(str(s).rsplit("/", 1)[-1], str(o).rsplit("/", 1)[-1]) for s, o in rg.subject_objects(p46i)}
    assert {("C", "S"), ("B", "US12"), ("D", "UT3")} <= pairs
    # a series laid in a US makes it: P46i alone, AP21i is for the finds
    # (MICRO-CFP1, E.D. 1 Jan 2027; until connections 1.6.102 it had both)
    contained = {(str(s).rsplit("/", 1)[-1], str(o).rsplit("/", 1)[-1]) for s, o in rg.subject_objects(ap21i)}
    assert not contained
    back = RDFImporter().parse(ttl)[0]
    assert {("C", "S"), ("B", "US12")} <= _edges(back, "is_part_of")
    assert _edges(back, "is_observed_in") == {("D", "UT3")}


# ── 3 · has_representation_model_sf from VSF, RSF and serVSF ────────────────

FINDS = [SpecialFindUnit, VirtualSpecialFindUnit, ReusedSpecialFind, SeriesOfVirtualSpecialFindUnit]


@pytest.mark.parametrize("cls", FINDS, ids=lambda c: c.node_type)
def test_has_representation_model_sf_admits_the_finds(cls):
    d = _dm()["edge_types"]["has_representation_model_sf"]["allowed_connections"]
    assert cls.__name__ in d["source"]
    assert connection_allowed(cls, RepresentationModelSpecialFindNode, "has_representation_model_sf")
    g = Graph("r")
    g.add_node(cls("F", "the find"))
    g.add_node(RepresentationModelSpecialFindNode("RMSF", "its model", type="RM"))
    g.add_edge("m", "F", "RMSF", "has_representation_model_sf")
    assert _edges(g, "has_representation_model_sf") == {("F", "RMSF")}
    g2, _ = _rt(g)
    assert _edges(g2, "has_representation_model_sf") == {("F", "RMSF")}


def test_has_representation_model_sf_refuses_a_unit():
    for cls in (StratigraphicUnit, SeriesOfStratigraphicUnit, StructuralVirtualStratigraphicUnit):
        assert not connection_allowed(cls, RepresentationModelSpecialFindNode, "has_representation_model_sf")


def test_the_shelf_hats_an_rmsf_on_a_vsf_and_on_a_series():
    from s3dgraphy.nodes.resource_node import ResourceNode
    for cls in (VirtualSpecialFindUnit, ReusedSpecialFind, SeriesOfVirtualSpecialFindUnit):
        g = Graph("h")
        g.add_node(cls("F", "the find"))
        g.add_node(ResourceNode("res1", name="tile.glb", url="https://x/tile.glb"))
        out = api.hat_as_rmsf(g, "res1", attach_to="F")
        assert out["attached"], cls.node_type
        assert ("F", out["rmsf_id"]) in _edges(g, "has_representation_model_sf")
    g = Graph("h2")
    g.add_node(StratigraphicUnit("US1", "US 1"))
    g.add_node(ResourceNode("res1", name="x.glb", url="https://x/x.glb"))
    assert not api.hat_as_rmsf(g, "res1", attach_to="US1")["attached"]


def test_the_rmsf_of_a_series_projects_p138i(tmp_path):
    import rdflib
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = Graph("rmsf_rdf")
    g.add_node(SeriesOfVirtualSpecialFindUnit("SV", "the tiles"))
    g.add_node(RepresentationModelSpecialFindNode("RMSF", "the tile model", type="RM"))
    g.add_edge("m", "SV", "RMSF", "has_representation_model_sf")
    ttl = RDFExporter(str(tmp_path / "r.ttl"), format="turtle").export_single_graph(g)
    rg = rdflib.Graph()
    rg.parse(ttl, format="turtle")
    p = rdflib.URIRef("http://www.cidoc-crm.org/cidoc-crm/P138i_has_representation")
    pairs = {(str(s).rsplit("/", 1)[-1], str(o).rsplit("/", 1)[-1]) for s, o in rg.subject_objects(p)}
    assert ("SV", "RMSF") in pairs
    back = RDFImporter().parse(ttl)[0]
    assert _edges(back, "has_representation_model_sf") == {("SV", "RMSF")}
