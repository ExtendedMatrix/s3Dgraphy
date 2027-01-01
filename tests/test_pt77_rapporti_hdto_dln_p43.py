"""MICRO-PT77 (E.D., 19 Dec 2026: «concordo con tutte le proposte e con i glifi»).

1. The rapporti from the mapper: «Applica» on a pyArchInit source runs the
   subsystem the `rapporti` column is `handled_by` (s3dgraphy.rapporti), as the
   sync does — the same canonical edges, one per relation.
2. HDT-O in the namespace of its repository HEAD 9f30508; FORTH's is a read alias.
3. An HC3 that was produced is also an E22 Human-Made Object (by relation, no
   value); the admission of P108 is gone.
4. DLN (the Narrative Ontology of dlnarratives.eu) is a family of the registry.
5. has_property projects P43 has dimension only towards a measure.
6. The five HDT-O family plates are approved.
7. Mapping grammar 1.6, for the stratigraphy of an icon: a value relation
   reaches an entity the package STATES (a constant of another record); a
   stated epoch has its dates; ``link: false`` makes a stated entity unlinked.
"""
from __future__ import annotations

import collections
import json
import shutil
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "src" / "s3dgraphy" / "JSON_config"
MINI = ROOT / "tests" / "sync" / "fixtures" / "mini_volterra.sqlite"
NEW_NS = "http://ontology.culturalheritagecloud.eu/hdto/"
OLD_NS = "http://isl.ics.forth.gr/ontology/echoes/"
CRM = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")


# ── 1 · the rapporti from the mapper ─────────────────────────────────────────

def _pyarchinit_mapping():
    return json.loads((ROOT / "src/s3dgraphy/mappings/pyarchinit/pyarchinit_us_mapping.json")
                      .read_text(encoding="utf-8"))


@pytest.fixture()
def mini_copy(tmp_path):
    if not MINI.exists():
        pytest.skip("mini_volterra fixture absent")
    dst = tmp_path / "mini.sqlite"
    shutil.copy(MINI, dst)
    return dst


def test_the_mapper_apply_writes_the_rapporti(mini_copy):
    from s3dgraphy.mappings.authoring import apply_mapping
    r = apply_mapping(_pyarchinit_mapping(), str(mini_copy),
                      mapping_name="pyarchinit_us_mapping", mode="bake")
    assert r["ok"], r["errors"]
    rel = r["relations"]
    assert rel["handled_by"] == "s3dgraphy.rapporti"
    assert rel["by_type"] == {"overlies": 3, "equals": 1, "fills": 1}
    assert rel["edges_added"] == 5
    g = r["graph"]
    # one edge per relation, the sync's stable ids, never a reverse reading
    rap = [e for e in g.edges if e.edge_id.startswith("rap_")]
    assert len(rap) == 5
    assert not [e for e in g.edges if e.edge_type in ("is_overlain_by", "is_filled_by")]


def test_the_mapper_and_the_sync_give_the_same_relations(mini_copy):
    import warnings
    from s3dgraphy.mappings.authoring import apply_mapping
    from s3dgraphy.rapporti import rapporti_edge_types
    from s3dgraphy.sync.graph_projector import GraphProjector
    kinds = set(rapporti_edge_types())

    def sig(g):
        # MICRO-PT84 · the sign of a nature proposed by the genre of the sheet
        # (its has_data_provenance) is the mapper's only: the sync proposes nothing
        from s3dgraphy.layer_nature import proposal_of
        signs = {x["extractor"] for x in (proposal_of(g, n.node_id) for n in g.nodes) if x}
        nm = {n.node_id: getattr(n, "name", "") for n in g.nodes}
        return {(nm[e.edge_source], e.edge_type, nm[e.edge_target])
                for e in g.edges if e.edge_type in kinds and e.edge_target not in signs}

    import sqlite3
    sites = [s for (s,) in sqlite3.connect(mini_copy).execute("SELECT DISTINCT sito FROM us_table")]
    synced = set()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for site in sites:
            synced |= sig(GraphProjector().populate_graph(
                mini_copy, site, include_paradata=False, strict_schema=False))
    r = apply_mapping(_pyarchinit_mapping(), str(mini_copy),
                      mapping_name="pyarchinit_us_mapping", mode="bake")
    assert sig(r["graph"]) == synced and synced


def test_a_mapping_without_a_handled_column_writes_no_relation(mini_copy):
    from s3dgraphy.mappings.authoring import apply_mapping
    m = _pyarchinit_mapping()
    m["column_mappings"].pop("rapporti")
    r = apply_mapping(m, str(mini_copy), mapping_name="pyarchinit_us_mapping", mode="bake")
    assert r["ok"], r["errors"]
    assert "relations" not in r
    assert not [e for e in r["graph"].edges if e.edge_id.startswith("rap_")]


# ── 2 · the HDT-O namespace ──────────────────────────────────────────────────

def test_the_registry_reads_hdto_at_the_repository_head():
    from s3dgraphy import cidoc_registry as cr
    doc = json.loads((CONFIG / "cidoc_registry/hdto.generated.json").read_text(encoding="utf-8"))
    assert doc["namespace"] == NEW_NS
    assert doc["commit"] == "9f30508a3e5d32cc4423123213dde98936c66353"
    assert doc["aliases"] == [OLD_NS]
    assert "pending" not in doc
    assert doc["sources"][0]["sha256"] == \
        "c0fd3970991af18d37fa716480001c5b8cb72dbb6468f1a7924a3205b14ee639"
    assert doc["counts"] == {"classes": 20, "properties": 73}
    assert cr.lookup("hdto:HC3")["iri"] == NEW_NS + "HC3_Tangible_Heritage_Entity"
    # the old IRI still resolves (read alias)
    assert cr.resolve(OLD_NS + "HC3_Tangible_Heritage_Entity") == "hdto:HC3_Tangible_Heritage_Entity"


def test_the_exporter_and_the_ttls_write_the_new_namespace():
    from s3dgraphy.exporter.rdf_exporter import HDTO, HDTO_LEGACY, PREFIX_MAP
    assert str(HDTO) == NEW_NS and str(PREFIX_MAP["hdto"]) == NEW_NS
    assert [str(n) for n in HDTO_LEGACY] == [OLD_NS]
    for f in ("hdto_extension.ttl", "em.ttl"):
        assert f"@prefix hdto:      <{NEW_NS}> ." in (CONFIG / f).read_text(encoding="utf-8")


def _heritage_graph():
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.heritage_entity_node import TangibleHeritageEntityNode
    from s3dgraphy.cidoc_entities import ensure_entity, relate
    g = Graph(graph_id="pt77")
    icon = TangibleHeritageEntityNode("ICON", "Icon of the Nativity")
    g.add_node(icon)
    prod = ensure_entity(g, "Painting of the Icon", "crm:E12_Production", node_id="PROD")
    relate(g, "ICON", "crm:P108i_was_produced_by", prod.node_id)
    return g


def test_an_old_namespace_file_opens_and_is_written_back_new():
    from s3dgraphy import api
    from s3dgraphy.importer.rdf_importer import RDFImporter
    ttl = api.project_ttl(_heritage_graph())
    old = ttl.replace(NEW_NS, OLD_NS)
    assert OLD_NS in old and NEW_NS not in old
    imp = RDFImporter()
    g = imp.parse(old, fmt="turtle")[0]
    assert imp.stats.get("aliased_triples", 0) > 0
    assert [type(n).__name__ for n in g.nodes if n.node_id == "ICON"] == ["TangibleHeritageEntityNode"]
    again = api.project_ttl(g)
    assert OLD_NS not in again and NEW_NS in again


# ── 3 · an HC3 that was produced is an E22 ───────────────────────────────────

def test_a_produced_hc3_is_an_e22_and_p108_needs_no_admission():
    from s3dgraphy import api
    from s3dgraphy.cidoc_entities import admitted_properties, classes_of_type, relation_verdict
    hc3 = "hdto:HC3_Tangible_Heritage_Entity"
    assert "crm:E22_Human-Made_Object" in classes_of_type(hc3)
    assert admitted_properties("TangibleHeritageEntityNode") == {"as_domain": (), "as_range": ()}
    assert relation_verdict(hc3, "crm:E12_Production", "crm:P108i_was_produced_by")[0]
    assert relation_verdict("crm:E12_Production", hc3, "crm:P108_has_produced")[0]
    # a generic HC1 keeps its rule
    assert not relation_verdict("hdto:HC1_Heritage_Entity", "crm:E12_Production",
                                "crm:P108i_was_produced_by")[0]
    dm = json.loads((CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    mapping = dm["hdto_nodes"]["TangibleHeritageEntityNode"]["mapping"]
    assert "admitted_properties" not in mapping
    assert {r["edge"] for r in mapping["cidoc_by_relation"]} == \
        {"crm:P108i_was_produced_by", "crm:P108_has_produced"}

    g = _heritage_graph()
    rdf = rdflib.Graph().parse(data=api.project_ttl(g), format="turtle")
    icon = next(s for s in rdf.subjects(rdflib.RDFS.label, rdflib.Literal("Icon of the Nativity")))
    types = set(rdf.objects(icon, rdflib.RDF.type))
    assert CRM["E22_Human-Made_Object"] in types and CRM.E18_Physical_Thing in types


def test_an_hc3_not_produced_is_not_an_e22():
    from s3dgraphy import api
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.heritage_entity_node import TangibleHeritageEntityNode
    g = Graph(graph_id="pt77b")
    g.add_node(TangibleHeritageEntityNode("HILL", "A sacred hill"))
    rdf = rdflib.Graph().parse(data=api.project_ttl(g), format="turtle")
    assert (None, rdflib.RDF.type, CRM["E22_Human-Made_Object"]) not in rdf


# ── 4 · DLN in the registry ─────────────────────────────────────────────────

def test_dln_is_a_family_of_the_registry():
    from s3dgraphy import cidoc_registry as cr
    from s3dgraphy.cidoc_entities import relation_verdict
    head = cr.ontologies()["dln"]
    assert head["namespace"] == "https://dlnarratives.eu/ontology#"
    assert head["version"] == "2.0"
    assert head["counts"] == {"classes": 8, "properties": 20}
    src = head["sources"][0]
    assert src["url"] == "https://dlnarratives.eu/ontology/narrative-ontology.owl"
    assert src["sha256"] == "e2ad96af45b94ebe3bec519c16925d9632d0bbb4eaff78167acb2369cd27a6c8"
    assert cr.lookup("dln:Narrative")["superclasses"] == ["crm:E73_Information_Object"]
    assert cr.family_of("dln:Narrative") == "information"
    assert cr.family_of("dln:Narration") == "conceptual"
    assert cr.lookup("hdto:HP2_has_story")["range"] == ["dln:Narrative"]
    assert relation_verdict("hdto:HC4_Intangible_Heritage_Entity", "dln:Narrative",
                            "hdto:HP2_has_story")[0]
    assert relation_verdict("dln:Narration", "dln:Narrative", "hdto:HP4_narrates")[0]


def test_only_what_is_used_of_dln_goes_in_the_container():
    from s3dgraphy import api
    from s3dgraphy.cidoc_entities import ensure_entity, relate, used_classes
    g = _heritage_graph()
    assert not [c for c in used_classes(g) if c.startswith("dln:")]
    n = ensure_entity(g, "The orthodox story of Nativity", "dln:Narrative", node_id="NARR")
    hc4 = ensure_entity(g, "Orthodox beliefs", "hdto:HC4_Intangible_Heritage_Entity", node_id="HC4")
    relate(g, hc4.node_id, "hdto:HP2_has_story", n.node_id)
    assert [c for c in used_classes(g) if c.startswith("dln:")] == ["dln:Narrative"]
    rdf = rdflib.Graph().parse(data=api.project_ttl(g), format="turtle")
    narr = rdflib.URIRef("https://dlnarratives.eu/ontology#Narrative")
    assert len(list(rdf.subjects(rdflib.RDF.type, narr))) == 1
    assert (None, rdflib.URIRef(NEW_NS + "HP2_has_story"), None) in rdf


# ── 5 · P43 only for the measures ────────────────────────────────────────────

def test_has_property_gives_p43_only_to_a_measure():
    from s3dgraphy import api
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.heritage_entity_node import TangibleHeritageEntityNode
    from s3dgraphy.nodes.property_node import PropertyNode
    g = Graph(graph_id="pt77c")
    g.add_node(TangibleHeritageEntityNode("ICON", "Icon"))
    for pid, ptype, value in (("L", "length", "34"), ("T", "type", "religious icon"),
                              ("A", "alternative_label", "Object/1"),
                              ("C", "conservation_state", "fair")):
        g.add_node(PropertyNode(node_id=pid, name=ptype, property_type=ptype, value=value))
        g.add_edge(f"ICON_{pid}", "ICON", pid, "has_property")
    rdf = rdflib.Graph().parse(data=api.project_ttl(g), format="turtle")
    ids = {str(o): s for s, o in rdf.subject_objects(rdflib.URIRef("http://purl.org/dc/terms/identifier"))}
    icon = ids["ICON"]
    dims = set(rdf.objects(icon, CRM.P43_has_dimension))
    assert dims == {ids["L"]}
    has_q = rdflib.URIRef("https://w3id.org/em/ontology#hasQualia")
    assert set(rdf.objects(icon, has_q)) == {ids[k] for k in "LTAC"}
    assert (icon, CRM.P2_has_type, ids["T"]) in rdf               # the type's own predicate
    assert (icon, CRM.P1_is_identified_by, ids["A"]) in rdf       # the label's own predicate


def test_the_connections_datamodel_declares_the_guard():
    cdm = json.loads((CONFIG / "s3Dgraphy_connections_datamodel.json").read_text(encoding="utf-8"))
    hp = cdm["edge_types"]["has_property"]["mapping"]
    assert hp["cidoc"] == "P43_has_dimension"
    assert hp["cidoc_when"]["target_qualia_class"] == ["E54_Dimension"]


# ── 6 · the HDT-O family plates are approved ────────────────────────────────

FAMILIES = ("physical", "conceptual", "information", "event", "entity")


def test_the_hdto_family_plates_are_approved():
    rules = json.loads((CONFIG / "em_visual_rules.json").read_text(encoding="utf-8"))
    gl = rules["2d_glyphs"]
    for fam in FAMILIES:
        e = gl[f"hdto:{fam}"]
        assert not e.get("draft"), fam
        assert e["source"] == f"src/2D/hdto/hdto_{fam}.svg"
        svg = (CONFIG / e["source"]).read_text(encoding="utf-8")
        assert "BOZZA" not in svg
        assert not (CONFIG / f"src/2D/bozze/hdto_{fam}.svg").exists()
        fams = rules["2d_render_glyph_types"]["cidoc_glyphs"]["hdto_families"]
        assert fams[fam]["glyph"] == f"src/2D/hdto/hdto_{fam}.svg"
    # the CIDOC family glyphs of PT66 stayed drafts until 1.6.81 (MICRO-PYA13,
    # E.D. 1 Jan 2027: every draft approved)
    assert not gl["cidoc:physical"].get("draft")
    assert gl["cidoc:physical"]["source"] == "src/2D/cidoc/cidoc_physical.svg"
    assert (ROOT / "docs/glyphs/hdto-glyphs.pdf").exists()
    assert not (ROOT / "docs/glyphs/hdto-glyphs-drafts.pdf").exists()
    sheet = (ROOT / "docs/glyphs/hdto-glyphs.svg").read_text(encoding="utf-8")
    assert "Tangible Heritage Entity" in sheet and rules["version"] in sheet


# ── 7 · mapping grammar 1.6 (the stratigraphy of an icon) ──────────────────────

ICON_XML = """<?xml version="1.0" encoding="UTF-8"?>
<root><Object><Name>Icon</Name>
<Sides><Decoration><Position>Ground</Position></Decoration>
<Decoration><Position>Paint</Position></Decoration></Sides>
</Object></root>"""


def _icon_package(**epoch):
    ep = {"constant": "Painting", "node_type": "EpochNode", "is_linked_entity": True,
          "start": 1500, "end": 1699, "link": False, "notes": [{"text": "stated", "status": "to_validate"}]}
    ep.update(epoch)
    return {
        "name": "pt77_icon", "version": "1", "source_settings": {"format_type": "xml"},
        "records": [
            {"key": "object", "record_path": "/root/Object", "column_mappings": {
                "Name": {"source_path": "Name", "cidoc": "hdto:HC3_Tangible_Heritage_Entity", "is_id": True},
                "#support": {"constant": "Panel", "node_type": "US", "is_linked_entity": True,
                             "link_cidoc": "crm:P46i_forms_part_of", "link_reverse": True,
                             "notes": [{"text": "stated", "status": "certain"}]},
                "#epoch": ep}},
            {"key": "decoration", "record_path": "/root/Object/Sides/Decoration", "column_mappings": {
                "Position": {"source_path": "Position", "cidoc": "crm:E25_Human-Made_Feature", "is_id": True,
                             "class_by_value": {"Ground": "US", "Paint": "US"}}},
             "value_relations": [
                 {"source": "Paint", "target": "Ground", "edge_type": "overlies"},
                 {"source": "Ground", "target": "Panel", "edge_type": "overlies"},
                 {"source": "Ground", "target": "Painting", "edge_type": "has_first_epoch"}]}],
        "record_links": [{"source": "decoration", "target": "object", "by": "tree",
                          "cidoc": "crm:P46i_forms_part_of"}],
    }


def test_a_value_relation_reaches_what_the_package_states(tmp_path):
    from s3dgraphy import api
    from s3dgraphy.graph import Graph
    from s3dgraphy.mappings.authoring import SCHEMA_VERSION, validate_package
    assert SCHEMA_VERSION == "1.13"  # 1.9: compose (PT94); 1.8: also (PT85); 1.7: voices (PT83)
    pkg = _icon_package()
    v = validate_package(pkg)
    assert v["ok"], v["errors"]
    assert not [w for w in v["warnings"] if "value_relations" in w], v["warnings"]
    xml = tmp_path / "icon.xml"
    xml.write_text(ICON_XML, encoding="utf-8")
    g = Graph(graph_id="pt77_icon")
    r = api.mapping_apply(pkg, str(xml), graph=g, mode="bake")
    assert r["ok"], r["errors"]
    by_id = {n.node_id: n for n in g.nodes}
    named = {n.name: n for n in g.nodes}
    edges = {(by_id[e.edge_source].name, e.edge_type, by_id[e.edge_target].name) for e in g.edges}
    assert ("Paint", "overlies", "Ground") in edges
    assert ("Ground", "overlies", "Panel") in edges              # a stated stratum
    assert ("Ground", "has_first_epoch", "Painting") in edges     # a stated epoch
    epoch = named["Painting"]
    assert epoch.node_type == "EpochNode" and (epoch.start_time, epoch.end_time) == (1500, 1699)
    # link: false — the epoch is not linked to the record
    assert not any(t == "Painting" and s == "Icon" for s, _e, t in edges)
    assert not [w for w in r.get("warnings", []) if "value relation" in w], r["warnings"]


def test_the_keys_of_grammar_1_6_are_checked():
    from s3dgraphy.mappings.authoring import validate_package
    bad = [
        {"start": 1700, "end": 1600},                       # start after end
        {"start": "1500"},                                  # not a number
        {"link": True},                                     # only ever false
        {"link_cidoc": "crm:P4_has_time-span"},             # link false and a link
    ]
    for change in bad:
        v = validate_package(_icon_package(**change))
        assert not v["ok"], change
    pkg = _icon_package()
    pkg["records"][0]["column_mappings"]["#support"]["start"] = 1500   # dates on a US
    pkg["records"][0]["column_mappings"]["#support"]["end"] = 1600
    assert not validate_package(pkg)["ok"]
