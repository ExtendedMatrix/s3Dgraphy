"""MICRO-PT65 (E.D., 18 Dec 2026): «tutto CIDOC richiamabile tramite s3Dgraphy».

Every class and property of the CIDOC family is callable from the library; the
container holds only what a graph uses. A VALUE is a PropertyNode of a quale; an
ENTITY with no EM type is a CidocEntityNode that carries its class as its
node_type, one per name and class, linked by CIDOC relations, round-tripping
em.json ↔ GraphML ↔ RDF, promotable to an EM type with its identity. And the
decisions of 13 Dec: work origin, E27 → territory, E73 once, E74 not a
community by default, catalogue periods out of the lanes until validated.
"""

import collections
import csv
import json

import pytest

from s3dgraphy import cidoc_entities as ce
from s3dgraphy import cidoc_registry as cr
from s3dgraphy.graph import Graph
from s3dgraphy.mappings import authoring as A
from s3dgraphy.nodes import (CidocEntityNode, CommunityNode, EpochNode,
                             StratigraphicUnit)
from s3dgraphy.nodes.author_node import AuthorNode
from s3dgraphy.edges.edge import Edge

rdflib = pytest.importorskip("rdflib")


# ── the registry: every class has a family ─────────────────────────────────

def test_every_class_of_every_ontology_has_a_declared_family():
    ids = {f["id"] for f in cr.families()}
    for prefix in cr.PREFIXES:
        for c in cr.classes(prefix):
            assert cr.family_of(c) in ids, c


@pytest.mark.parametrize("term,family", [
    ("crm:E74_Group", "actor"), ("E21", "actor"), ("crm:E57_Material", "type"),
    ("E42", "appellation"), ("E29", "information"), ("E4", "period"),
    ("E5", "event"), ("E53", "place"), ("E54", "dimension"),
    ("crmarchaeo:A8_Stratigraphic_Unit", "feature"),       # S20 is E26 and E53: feature first
    ("crmarchaeo:A9_Archaeological_Excavation", "event"),  # through S4, renamed in CRMsci 3.2
    ("crmsci:S13_Sample", "matter"), ("crminf:I2_Belief", "belief"),
    ("crmdig:D1_Digital_Object", "information"), ("crmgeo:SP10_DeclarativeTime-Span", "time"),
])
def test_the_family_of_a_class(term, family):
    assert cr.family_of(term) == family


def test_crmarchaeo_is_inside_in_full():
    # E.D., 18 Dec, 17:55: «tutto CIDOC» is CIDOC CRM AND CRMarchaeo 2.1.1
    assert len(cr.classes("crmarchaeo")) == 10 and len(cr.properties("crmarchaeo")) == 59
    g = Graph("a")
    g.add_node(StratigraphicUnit("u1", "US1"))
    exc = ce.ensure_entity(g, "Saggio 1", "crmarchaeo:A1_Excavation_Processing_Unit")
    assert exc.node_type == "crmarchaeo:A1_Excavation_Processing_Unit" and exc.family == "event"
    # a CRMarchaeo property is an edge type: the excavation removed the unit
    edge = ce.relate(g, exc.node_id, "crmarchaeo:AP5_removed_part_or_all_of", "u1")
    assert edge.edge_type == "crmarchaeo:AP5_removed_part_or_all_of"


def test_a_property_is_not_a_class_and_a_typo_is_nothing():
    assert cr.family_of("P1") is None
    with pytest.raises(ValueError):
        CidocEntityNode("x", "x", "crmsci:S4_Observation")      # a dead name


# ── the node and the edge ─────────────────────────────────────────────────

def test_the_class_is_the_node_type_and_nothing_enters_data():
    n = CidocEntityNode("n1", "SABAP - Bologna", "E74 Group")
    assert n.node_type == "crm:E74_Group" and n.cidoc_class == "crm:E74_Group"
    assert n.family == "actor"
    assert not getattr(n, "data", None)


def test_an_edge_type_may_be_a_cidoc_property_but_a_bare_typo_is_refused():
    e = Edge("e", "a", "b", "crm:P45_consists_of")
    assert e.edge_type == "crm:P45_consists_of" and e.label == "consists of"
    with pytest.raises(ValueError):
        Edge("e", "a", "b", "P45_consists_of")                  # bare: an EM edge name
    with pytest.raises(ValueError):
        Edge("e", "a", "b", "crm:P45_made_of")


def test_a_cidoc_relation_is_judged_by_domain_and_range():
    ok, _ = ce.relation_verdict("US", "crm:E57_Material", "crm:P45_consists_of")
    assert ok
    ok, why = ce.relation_verdict("US", "crm:E29_Design_or_Procedure",
                                  "crm:P33_used_specific_technique")
    assert not ok and "crm:E7_Activity" in why
    g = Graph("v")
    g.add_node(StratigraphicUnit("u1", "US1"))
    m = ce.ensure_entity(g, "procedure", "E29")
    e = ce.relate(g, "u1", "crm:P33_used_specific_technique", m.node_id)
    assert e.edge_type == "generic_connection"           # the graph's own rule, said
    assert any("P33" in w for w in g.warnings)


def test_one_node_per_name_and_class():
    g = Graph("g")
    a = ce.ensure_entity(g, "Gilding", "E55")
    b = ce.ensure_entity(g, "Gilding", "crm:E55_Type")
    c = ce.ensure_entity(g, "Gilding", "E57")
    assert a is b and a is not c
    assert ce.used_classes(g) == {
        "crm:E55_Type": {"kind": "class", "count": 1, "family": "type"},
        "crm:E57_Material": {"kind": "class", "count": 1, "family": "type"}}


# ── the pyArchInit case of the CIDOC registry session ──────────────────────

ROWS = [("1", "SA-001", "IT-SA-0001", "SABAP - Bologna",
         "Carboni, radici, frammenti ossei animali", "stratigrafico"),
        ("2", "SA-002", "IT-SA-0002", "SABAP - Bologna", "", "stratigrafico"),
        ("3", "SA-003", "IT-SA-0003",
         "SABAP per le province di Firenze, Pistoia e Prato", "Carboni", "per tagli")]

MAPPING = {"name": "pt65", "source_settings": {"format_type": "csv"},
           "stratigraphic_type": "US",
           "column_mappings": {
               "us": {"is_id": True, "node_type": "US"},
               "n_catalogo_interno": {"property_name": "inventory_number"},
               "n_catalogo_internazionale": {"property_name": "alternative_label"},
               "soprintendenza": {"is_linked_entity": True, "cidoc": "crm:E74_Group",
                                  "link_cidoc": "crm:P49_has_former_or_current_keeper"},
               "componenti_organici": {"is_linked_entity": True, "cidoc": "crm:E57_Material",
                                       "link_cidoc": "crm:P45_consists_of", "separator": ","},
               "metodo_di_scavo": {"is_linked_entity": True,
                                   "cidoc": "crm:E29_Design_or_Procedure",
                                   "link_cidoc": "crm:P33_used_specific_technique"}}}


@pytest.fixture
def pyarchinit_graph(tmp_path):
    path = tmp_path / "us_table.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["us", "n_catalogo_interno", "n_catalogo_internazionale",
                    "soprintendenza", "componenti_organici", "metodo_di_scavo"])
        w.writerows(ROWS)
    r = A.apply_mapping(json.loads(json.dumps(MAPPING)), str(path), mode="bake")
    assert r["ok"], r["errors"]
    return r


def _signature(g):
    nodes = collections.Counter((type(n).__name__, n.node_type if isinstance(n, CidocEntityNode) else "")
                                for n in g.nodes)
    edges = collections.Counter(e.edge_type for e in g.edges)
    return nodes, edges


def test_pyarchinit_entities_carry_their_class_one_node_per_identity(pyarchinit_graph):
    g = pyarchinit_graph["graph"]
    ents = collections.Counter(n.node_type for n in g.nodes if isinstance(n, CidocEntityNode))
    assert ents == {"crm:E74_Group": 2, "crm:E57_Material": 3,
                    "crm:E29_Design_or_Procedure": 2}
    edges = collections.Counter(e.edge_type for e in g.edges)
    assert edges["crm:P49_has_former_or_current_keeper"] == 3
    assert edges["crm:P45_consists_of"] == 4          # «Carboni» twice, one node
    assert edges["generic_connection"] == 3           # P33 wants an activity: said
    assert any("P33_used_specific_technique wants a domain of crm:E7_Activity" in w
               for w in pyarchinit_graph["warnings"])
    # no community by default for an E74 (13 Dec)
    assert not [n for n in g.nodes if isinstance(n, CommunityNode)]


def test_pyarchinit_values_are_qualia(pyarchinit_graph):
    g = pyarchinit_graph["graph"]
    types = collections.Counter(getattr(n, "property_type", None) for n in g.nodes
                                if type(n).__name__ == "PropertyNode")
    assert types == {"inventory_number": 3, "alternative_label": 3}


def test_pyarchinit_rdf_projection(pyarchinit_graph, tmp_path):
    from s3dgraphy.exporter.rdf_exporter import EM, export_single_graph_to_rdf
    g = pyarchinit_graph["graph"]
    out = tmp_path / "p.ttl"
    export_single_graph_to_rdf(g, str(out))
    store = rdflib.Graph()
    store.parse(str(out), format="turtle")
    crm = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    groups = set(store.subjects(rdflib.RDF.type, crm.E74_Group))
    assert len(groups) == 2
    for s in groups:
        assert (s, rdflib.RDF.type, EM.CidocEntity) in store
    assert len(set(store.subject_objects(crm.P49_has_former_or_current_keeper))) == 3
    # the quale's own CIDOC reading, from the quale: inventory_number is an
    # E42 Identifier reached by P48 (qualia 1.6.29, MICRO-PT72: P48 was written
    # in the class slot, and the identifier came out typed with a property)
    assert len(set(store.subjects(rdflib.RDF.type, crm.E42_Identifier))) == 3
    assert len(set(store.subject_objects(crm.P48_has_preferred_identifier))) == 3
    assert not set(store.subjects(rdflib.RDF.type, crm.P48_has_preferred_identifier))


def test_pyarchinit_full_round_trip(pyarchinit_graph, tmp_path):
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.exporter.graphml.graphml_exporter import GraphMLExporter
    from s3dgraphy.exporter.rdf_exporter import export_single_graph_to_rdf
    from s3dgraphy.importer.emjson_importer import parse_emjson
    from s3dgraphy.importer.import_graphml import GraphMLImporter
    from s3dgraphy.importer.rdf_importer import import_rdf
    g = pyarchinit_graph["graph"]
    want = _signature(g)
    # em.json
    g1, warnings = parse_emjson(json.loads(json.dumps(build_emjson(g))))
    assert _signature(g1) == want
    assert warnings == ["3 connections to reconcile, 1 decision"]   # MICRO-GEN1
    # RDF
    ttl = tmp_path / "p.ttl"
    export_single_graph_to_rdf(g1, str(ttl))
    g2 = import_rdf(str(ttl))[0][0]
    assert _signature(g2) == want
    # GraphML: the entities and every edge that touches one come back
    gml = tmp_path / "p.graphml"
    GraphMLExporter(g2).export(str(gml))
    g3 = GraphMLImporter(str(gml)).parse()
    ents = {(n.node_id, n.node_type, n.name) for n in g2.nodes if isinstance(n, CidocEntityNode)}
    assert {(n.node_id, n.node_type, n.name) for n in g3.nodes
            if isinstance(n, CidocEntityNode)} == ents
    ids = {e[0] for e in ents}
    touching = lambda gr: collections.Counter(
        e.edge_type for e in gr.edges if e.edge_target in ids or e.edge_source in ids)
    assert touching(g3) == touching(g2)


# ── STARC (CS03 of PT55, in miniature) ─────────────────────────────────────

STARC = ("<STARC_collection><Collection><Title>Endangered heritage</Title>"
         "<Source>The Cyprus Institute - STARC</Source>"
         "<period_name>Byzantine period</period_name></Collection>"
         "<Object><Name>Ayios Ioannis Lampadistis Monastery</Name>"
         "<Material>stone, wood</Material><Type>Church</Type>"
         "<source>The Cyprus Institute - STARC</source>"
         "<period_name>Byzantine period</period_name></Object></STARC_collection>")


def _starc_package():
    return {"name": "starc_mini", "source_settings": {"format_type": "xml"},
            "records": [
                {"key": "collection", "record_path": "/STARC_collection/Collection",
                 "column_mappings": {
                     "Title": {"source_path": "Title", "is_id": True, "cidoc": "hdto:HC13_Project"},
                     "Source": {"source_path": "Source", "is_linked_entity": True,
                                "cidoc": "E39 Actor", "link_cidoc": "P14_carried_out_by"},
                     "period": {"source_path": "period_name", "is_linked_entity": True,
                                "cidoc": "E4 Period", "link_cidoc": "P10_falls_within"}}},
                {"key": "object", "record_path": "/STARC_collection/Object",
                 "column_mappings": {
                     "Name": {"source_path": "Name", "is_id": True, "cidoc": "hdto:HC1_Heritage_Entity"},
                     "Material": {"source_path": "Material", "is_linked_entity": True,
                                  "cidoc": "E57 Material", "link_cidoc": "P45_consists_of",
                                  "separator": ","},
                     "Type": {"source_path": "Type", "is_linked_entity": True,
                              "cidoc": "E55 Type", "link_cidoc": "P2_has_type"},
                     "source": {"source_path": "source", "is_linked_entity": True,
                                "cidoc": "E39 Actor",
                                "link_cidoc": "P49_has_former_or_current_keeper"},
                     "period": {"source_path": "period_name", "is_linked_entity": True,
                                "cidoc": "E4 Period", "link_cidoc": "P10_falls_within"}}}],
            "record_links": [{"source": "object", "target": "collection", "by": "tree",
                              "cidoc": "P46i_forms_part_of"}]}


@pytest.fixture
def starc(tmp_path):
    xml = tmp_path / "starc.xml"
    xml.write_text(STARC, encoding="utf-8")
    r = A.apply_mapping(_starc_package(), str(xml), mode="bake")
    assert r["ok"], r["errors"]
    return r


def test_starc_entities_and_relations(starc):
    g = starc["graph"]
    ents = collections.Counter(n.node_type for n in g.nodes if isinstance(n, CidocEntityNode))
    # the actor named twice is ONE node; the period too
    assert ents == {"crm:E39_Actor": 1, "crm:E4_Period": 1, "crm:E57_Material": 2,
                    "crm:E55_Type": 1}
    edges = collections.Counter(e.edge_type for e in g.edges)
    assert edges["crm:P14_carried_out_by"] == 1          # the project (E7) by the actor
    assert edges["crm:P10_falls_within"] == 1            # the project within the period
    assert edges["crm:P2_has_type"] == 1


def test_a_catalogue_period_stays_out_of_the_lanes_until_validated(starc):
    g = starc["graph"]
    assert not [n for n in g.nodes if isinstance(n, EpochNode)]
    period = next(n for n in g.nodes if n.node_type == "crm:E4_Period")
    assert period.family == "period"
    sources = ce.catalogue_period_sources(g, period.node_id)
    assert {type(s).__name__ for s in sources} == {"ProjectNode", "HeritageEntityNode"}
    before = {(e.edge_id, e.edge_source, e.edge_target) for e in g.edges
              if period.node_id in (e.edge_source, e.edge_target)}
    person = AuthorNode("au1", "E.D.")
    g.add_node(person)
    with pytest.raises(ValueError):
        ce.validate_period(g, period.node_id, 1200, 300)
    epoch, warnings = ce.validate_period(g, period.node_id, 330, 1453, validator_id="au1")
    assert isinstance(epoch, EpochNode) and epoch.node_id == period.node_id
    assert epoch.name == "Byzantine period" and (epoch.start_time, epoch.end_time) == (330, 1453)
    after = {(e.edge_id, e.edge_source, e.edge_target) for e in g.edges
             if period.node_id in (e.edge_source, e.edge_target)}
    assert before <= after
    assert g.find_edge_by_id(f"{period.node_id}__has_author__au1").edge_type == "has_author"


def test_the_package_says_why_a_link_stays_generic():
    warnings = A.validate_mapping(_starc_package())["warnings"]
    assert any("a period read from a catalogue" in w for w in warnings)
    assert any("P46i_forms_part_of" in w and "no CIDOC relation" in w for w in warnings)


# ── promotion keeps the identity ───────────────────────────────────────────

def test_promotion_to_an_em_type_keeps_id_name_and_edges():
    g = Graph("p")
    g.add_node(StratigraphicUnit("u1", "US1"))
    grp = ce.ensure_entity(g, "Fedeli del santuario", "E74", node_id="g1")
    ce.relate(g, "u1", "crm:P49_has_former_or_current_keeper", "g1")
    new, warnings = ce.promote(g, "g1", "CommunityNode")
    assert isinstance(new, CommunityNode) and new.node_id == "g1"
    assert new.name == "Fedeli del santuario" and not warnings
    assert [e.edge_type for e in g.edges if e.edge_target == "g1"] == \
        ["crm:P49_has_former_or_current_keeper"]
    with pytest.raises(ValueError):
        ce.promote(g, "u1", "CommunityNode")              # not a CIDOC entity


# ── the decisions of 13 December ───────────────────────────────────────────

def _resolved(cidoc):
    m = A.normalize_mapping({"column_mappings": {"c": {"cidoc": cidoc}}})
    return m["column_mappings"]["c"]


def test_e74_is_not_a_community_by_default():
    assert A.NOT_A_DEFAULT.get("CommunityNode")
    col = _resolved("E74 Group")
    assert col.get("cidoc_direct") and not col.get("node_type")


def test_e27_site_is_a_work_of_scale_territory():
    col = _resolved("E27 Site")
    assert col["node_type"] == "FunctionalUnitNodeGroup"
    assert col["cidoc_via"] == {"scale": "territory"}


def test_a_natural_work_is_a_physical_feature():
    col = _resolved("E26 Physical Feature")
    assert col["node_type"] == "FunctionalUnitNodeGroup"
    assert col["cidoc_via"] == {"origin": "natural"}


def test_a_natural_work_is_projected_as_e26_and_comes_back(tmp_path):
    from s3dgraphy.nodes import FunctionalUnitNodeGroup
    from s3dgraphy.exporter.rdf_exporter import export_single_graph_to_rdf
    from s3dgraphy.importer.rdf_importer import import_rdf
    g = Graph("w")
    fu = FunctionalUnitNodeGroup("fu1", "Terrazzo fluviale")
    fu.data = {"origin": "natural", "scale": "territory"}
    g.add_node(fu)
    out = tmp_path / "w.ttl"
    export_single_graph_to_rdf(g, str(out))
    store = rdflib.Graph()
    store.parse(str(out), format="turtle")
    crm = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    assert set(store.subjects(rdflib.RDF.type, crm.E26_Physical_Feature))
    back = import_rdf(str(out))[0][0].find_node_by_id("fu1")
    assert back.data.get("origin") == "natural" and back.data.get("scale") == "territory"


def test_e73_is_written_once():
    dm = A._load("s3Dgraphy_node_datamodel.json")
    text = json.dumps(dm)
    assert '"cidoc": "E73 Information Object"' not in text
    assert dm["cidoc_spelling_transitions"]["E73 Information Object"]["now"] == \
        "crm:E73_Information_Object"
    assert _resolved("E73 Information Object")["node_type"] == "GroupNode"


def test_a_place_read_from_a_record_is_a_toponym():
    from s3dgraphy.importer.base_importer import LINKED_ENTITY_REQUIRED
    assert LINKED_ENTITY_REQUIRED["LocationNodeGroup"] == {"kind": "toponym"}


def test_the_two_dead_iris_are_corrected():
    dead = [r for r in cr.audit_datamodel() if r["status"] == "dead"]
    assert dead == []
    dm = A._load("s3Dgraphy_node_datamodel.json")
    assert dm["referenced_ontology_versions"]["CRMgeo"]["version"] == "2.0.1"
    assert "S4_Observation" not in json.dumps(A._load("em_qualia_types.json")["qualia_categories"])
