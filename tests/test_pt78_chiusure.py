"""MICRO-PT78 · le chiusure (E.D., 19 dic 2026: «concordo con tutte le proposte»
dei referti PT72, PT73, PT76).

1c. fusione automatica per ORCID all'importazione — mapping, pyArchInit,
    em.json (integrare un progetto) — solo con iD identico, solo le entità
    nate nell'importazione, una riga nel resoconto;
1d. ``generic_connection.attributes.requested_edge_type`` dichiarato
    (connessioni 1.6.78);
2.  il grafo nuovo del mapper prende il nome dalla sorgente;
4.  lo strumento del laboratorio (DTCDeviceNode) ammette ``has_property``.
"""

import json
import os

import pytest

from s3dgraphy import api, cidoc_entities as ce
from s3dgraphy import person_identity as pi
from s3dgraphy.container import Container, merge_into_container
from s3dgraphy.graph import REQUESTED_EDGE_TYPE, Graph
from s3dgraphy.mappings.authoring import apply_mapping, source_graph_name
from s3dgraphy.nodes import StratigraphicUnit
from s3dgraphy.nodes.author_node import AuthorNode

ANNA, BRUNO = "0000-0002-1825-0097", "0000-0001-5109-3700"
KEEPER = "crm:P49_has_former_or_current_keeper"
P48 = "crm:P48_has_preferred_identifier"
HERE = os.path.dirname(__file__)
CONN = os.path.join(HERE, "..", "src", "s3dgraphy", "JSON_config",
                    "s3Dgraphy_connections_datamodel.json")


def _conn():
    with open(CONN, encoding="utf-8") as f:
        return json.load(f)


# ── 1d · requested_edge_type dichiarato ──────────────────────────────────────

def test_1d_requested_edge_type_is_declared_on_generic_connection():
    c = _conn()
    assert c["s3Dgraphy_connections_model_version"] == "1.6.103"
    attrs = c["edge_types"]["generic_connection"]["attributes"]
    assert set(attrs) == {REQUESTED_EDGE_TYPE, "yed_line"}   # yed_line: MICRO-GEN1
    spec = attrs[REQUESTED_EDGE_TYPE]
    assert spec["type"] == "string" and spec["required"] is False
    assert "PT73" in spec["description"] and "promote" in spec["description"]


def test_1d_the_attribute_written_by_add_edge_is_the_declared_one():
    g = Graph("pt78d")
    g.add_node(StratigraphicUnit("u1", "US1"))
    ce.ensure_entity(g, "Mario Rossi", "crm:E21_Person", node_id="p1")
    e = g.add_edge("e1", "u1", "p1", "has_author")
    assert e.edge_type == "generic_connection"
    assert e.attributes[REQUESTED_EDGE_TYPE] == "has_author"
    assert REQUESTED_EDGE_TYPE in _conn()["edge_types"][e.edge_type]["attributes"]


# ── 4 · lo strumento porta le sue qualia ─────────────────────────────────────

def test_4_a_device_may_carry_a_property():
    from s3dgraphy.nodes import DTCDeviceNode
    from s3dgraphy.nodes.property_node import PropertyNode
    c = _conn()
    assert "DTCDeviceNode" in c["edge_types"]["has_property"]["allowed_connections"]["source"]
    g = Graph("pt78dev")
    g.add_node(DTCDeviceNode("dev1", name="Leica M205", dtc_kind="camera"))
    g.add_node(PropertyNode("p1", name="alternative_label", value="Device/3",
                            property_type="alternative_label"))
    assert g.validate_connection("device", "property", "has_property") or \
        g.validate_connection(g.find_node_by_id("dev1").node_type, "property", "has_property")
    e = g.add_edge("e1", "dev1", "p1", "has_property")
    assert e.edge_type == "has_property"


def test_4_the_importer_writes_the_key_of_a_device():
    from s3dgraphy.importer.base_importer import BaseImporter
    from s3dgraphy.nodes import DTCDeviceNode

    class _Imp(BaseImporter):
        def parse(self):
            return self.graph
    imp = _Imp.__new__(_Imp)
    imp.graph = Graph("pt78key")
    imp.warnings = []
    dev = DTCDeviceNode("dev1", name="Leica M205", dtc_kind="camera")
    imp.graph.add_node(dev)
    imp._write_key(dev, "http://echoes/Device/3")
    assert not [w for w in imp.warnings if "not written" in w]
    props = [e for e in imp.graph.edges if e.edge_source == "dev1" and e.edge_type == "has_property"]
    assert len(props) == 1
    assert imp.graph.find_node_by_id(props[0].edge_target).value == "http://echoes/Device/3"


# ── 1c · la fusione per ORCID: la funzione dell'aggancio ─────────────────────

def _host():
    g = Graph("pt78")
    g.add_node(StratigraphicUnit("u1", "US1"))
    g.add_node(AuthorNode("ed", name="Anna", orcid=ANNA, surname="Bianchi"))
    return g


def _person(g, pid, name, ident=None, ident_id=None):
    ce.ensure_entity(g, name, "crm:E21_Person", node_id=pid)
    ce.relate(g, "u1", KEEPER, pid)
    if ident:
        ce.ensure_entity(g, ident, "crm:E42_Identifier", node_id=ident_id or f"{pid}_id")
        ce.relate(g, pid, P48, ident_id or f"{pid}_id")


def test_1c_only_the_entities_born_in_the_import_are_merged():
    g = _host()
    _person(g, "old", "Anna Bianchi (vecchia)", f"https://orcid.org/{ANNA}", "old_id")
    before = {n.node_id for n in g.nodes}
    _person(g, "new", "A. Bianchi", ANNA, "new_id")
    out = pi.merge_on_import(g, [n.node_id for n in g.nodes if n.node_id not in before])
    assert [m["entity"] for m in out["merged"]] == ["new"]
    assert out["merged"][0]["author"] == "ed" and out["merged"][0]["orcid"] == ANNA
    assert out["lines"] == [f"'A. Bianchi' merged with the author 'Anna' by ORCID {ANNA}"]
    assert g.find_node_by_id("new") is None
    assert g.find_node_by_id("old") is not None          # left to the person


def test_1c_only_an_identical_orcid():
    g = _host()
    before = {n.node_id for n in g.nodes}
    _person(g, "p2", "Anna Bianchi", BRUNO)                # another ORCID
    _person(g, "p3", "Anna  Bianchi")                      # the name only
    out = pi.merge_on_import(g, [n.node_id for n in g.nodes if n.node_id not in before])
    assert out["merged"] == [] and out["lines"] == []
    assert g.find_node_by_id("p2") is not None and g.find_node_by_id("p3") is not None


def test_1c_only_orcid_not_another_scheme():
    g = _host()
    ce.ensure_entity(g, "viaf:12345", "crm:E42_Identifier", node_id="ed_viaf")
    ce.relate(g, "ed", P48, "ed_viaf")
    before = {n.node_id for n in g.nodes}
    _person(g, "p4", "Anna Bianchi", "https://viaf.org/viaf/12345")
    out = pi.merge_on_import(g, [n.node_id for n in g.nodes if n.node_id not in before])
    assert out["merged"] == []
    assert g.find_node_by_id("p4") is not None
    # the general rule (no schemes) would have merged it: the import is narrower
    assert pi.identify_by_persistent_id(g)[0]["merged"] is True


def test_1c_an_orcid_of_two_authors_is_said_and_not_merged():
    g = _host()
    g.add_node(AuthorNode("ed2", name="Anna", orcid=ANNA, surname="Bianchi"))
    before = {n.node_id for n in g.nodes}
    _person(g, "p5", "Anna Bianchi", ANNA)
    out = pi.merge_on_import(g, [n.node_id for n in g.nodes if n.node_id not in before])
    assert out["merged"] == [] and len(out["ambiguous_lines"]) == 1
    assert "names 2 authors" in out["ambiguous_lines"][0]


def test_1c_the_edge_asked_before_holds_on_the_author():
    g = _host()
    before = {n.node_id for n in g.nodes}
    _person(g, "p6", "Anna Bianchi", ANNA)
    g.add_edge("u1_auth_p6", "u1", "p6", "has_author")
    assert g.find_edge_by_id("u1_auth_p6").edge_type == "generic_connection"
    pi.merge_on_import(g, [n.node_id for n in g.nodes if n.node_id not in before])
    e = g.find_edge_by_id("u1_auth_p6")
    assert (e.edge_source, e.edge_target, e.edge_type) == ("u1", "ed", "has_author")
    assert REQUESTED_EDGE_TYPE not in (e.attributes or {})


# ── 1c · agganciata agli importatori ─────────────────────────────────────────

MAPPING = {"name": "pt78", "source_settings": {"format_type": "csv"},
           "stratigraphic_type": "US",
           "column_mappings": {
               "us": {"is_id": True, "node_type": "US"},
               "custode": {"is_linked_entity": True, "cidoc": "crm:E21_Person",
                           "link_cidoc": KEEPER},
               "orcid_custode": {"is_linked_entity": True, "cidoc": "crm:E42_Identifier",
                                 "link_from": "custode", "link_cidoc": P48}}}


def _csv(tmp_path, rows):
    p = tmp_path / "scavo_2026.csv"
    p.write_text("us,custode,orcid_custode\n" + "".join(f"{r}\n" for r in rows), encoding="utf-8")
    return str(p)


def test_1c_the_mapping_import_merges_by_orcid_and_says_it(tmp_path):
    g = _host()
    src = _csv(tmp_path, [f"US2,Anna Bianchi,https://orcid.org/{ANNA}",
                          f"US3,Bruno Verdi,{BRUNO}"])
    out = apply_mapping(MAPPING, src, graph=g, mode="bake")
    assert out["ok"], out["errors"]
    assert [m["author"] for m in out["persons_merged"]] == ["ed"]
    assert out["persons_merged"][0]["orcid"] == ANNA
    assert out["persons_merged_text"] == [
        f"'Anna Bianchi' merged with the author 'Anna' by ORCID {ANNA}"]
    # the mapper makes an E21 column an AuthorNode (the EM type of the class):
    # Anna is now the author already there, Bruno (no author with his iD) stays
    authors = sorted(n.name for n in g.nodes if n.node_type == "author")
    assert authors == ["Anna", "Bruno Verdi"]
    us2 = next(n for n in g.nodes if n.name == "US2")
    assert any(e.edge_source == us2.node_id and e.edge_target == "ed" for e in g.edges)
    # the iD the source carried hangs on the author that stays
    assert any(e.edge_source == "ed" and e.edge_type == P48 for e in g.edges)


def test_1c_two_rows_of_one_person_born_together_become_one(tmp_path):
    g = Graph("pt78two")
    out = apply_mapping(MAPPING, _csv(tmp_path, [f"US2,Anna Bianchi,{ANNA}",
                                                 f"US3,A. Bianchi,https://orcid.org/{ANNA}"]),
                        graph=g, mode="bake")
    assert out["ok"], out["errors"]
    authors = [n for n in g.nodes if n.node_type == "author"]
    assert [a.name for a in authors] == ["Anna Bianchi"]
    assert out["persons_merged_text"] == [
        f"'A. Bianchi' merged with the author 'Anna Bianchi' by ORCID {ANNA}"]


def test_1c_the_mapping_import_leaves_an_entity_already_there(tmp_path):
    g = _host()
    _person(g, "old", "Anna Bianchi", ANNA, "old_id")
    out = apply_mapping(MAPPING, _csv(tmp_path, [f"US2,Anna Bianchi,{ANNA}"]),
                        graph=g, mode="bake")
    assert out["ok"], out["errors"]
    # the entity already there is left to the person; the author born from
    # the row is the author already there
    assert [m["author"] for m in out["persons_merged"]] == ["ed"]
    assert g.find_node_by_id("old") is not None


def test_1c_the_em_json_import_of_a_project_merges_by_orcid():
    mine = Container()
    host = _host()
    mine.graphs[host.graph_id] = host
    theirs = Container()
    g2 = Graph("pt78")
    g2.add_node(StratigraphicUnit("u1", "US1"))
    ce.ensure_entity(g2, "Anna B.", "crm:E21_Person", node_id="p9")
    ce.ensure_entity(g2, ANNA, "crm:E42_Identifier", node_id="p9_id")
    ce.relate(g2, "p9", P48, "p9_id")
    ce.relate(g2, "u1", KEEPER, "p9")
    theirs.graphs[g2.graph_id] = g2
    report = merge_into_container(mine, theirs)
    assert [(m["graph"], m["entity"], m["author"], m["orcid"]) for m in report.persons_merged] == \
        [("pt78", "p9", "ed", ANNA)]
    assert report.as_dict()["persons_merged"][0]["author_name"] == "Anna"
    assert host.find_node_by_id("p9") is None


def test_1c_a_graph_that_arrives_whole_merges_its_own_persons():
    mine = Container()
    theirs = Container()
    g2 = _host()
    g2.graph_id = "altro"
    _person(g2, "p10", "Anna", ANNA)
    theirs.graphs["altro"] = g2
    report = merge_into_container(mine, theirs)
    assert [m["entity"] for m in report.persons_merged] == ["p10"]
    assert mine.graphs["altro"].find_node_by_id("p10") is None


# ── 2 · il nome del grafo nuovo ──────────────────────────────────────────────

def test_2_a_new_graph_from_a_table_takes_the_file_name(tmp_path):
    out = apply_mapping(MAPPING, _csv(tmp_path, ["US2,,"]), mode="bake")
    assert out["ok"], out["errors"]
    assert out["graph_name"] == "scavo_2026"
    g = out["graph"]
    assert g.name == "scavo_2026" and g.graph_id == "mapping_preview"
    doc = api.graph_to_emjson(g)
    assert doc["graph"]["name"] == "scavo_2026"


def test_2_a_graph_that_was_given_keeps_its_name(tmp_path):
    g = _host()
    g.name = "Il mio scavo"
    out = apply_mapping(MAPPING, _csv(tmp_path, ["US2,,"]), graph=g, mode="bake")
    assert out["graph_name"] is None and g.name == "Il mio scavo"


STARC = ("<STARC_collection><Collection><Title>Endangered heritage</Title></Collection>"
         "<Object><Name>Ayios Ioannis Lampadistis Monastery</Name></Object></STARC_collection>")


def test_2_a_package_takes_the_title_of_its_first_record(tmp_path):
    p = tmp_path / "cs03.xml"
    p.write_text(STARC, encoding="utf-8")
    pkg = {"name": "starc_mini", "source_settings": {"format_type": "xml"},
           "records": [
               {"key": "collection", "record_path": "/STARC_collection/Collection",
                "column_mappings": {"Title": {"source_path": "Title", "is_id": True,
                                              "cidoc": "hdto:HC13_Project"}}},
               {"key": "object", "record_path": "/STARC_collection/Object",
                "column_mappings": {"Name": {"source_path": "Name", "is_id": True,
                                             "cidoc": "hdto:HC1_Heritage_Entity"}}}]}
    out = apply_mapping(pkg, str(p), mode="bake")
    assert out["ok"], out["errors"]
    assert out["graph_name"] == "Endangered heritage"


def test_2_pyarchinit_takes_the_site():
    class _Py:
        def __init__(self, sites):
            self.sites = sites

        def _footprint_sites(self):
            return set(self.sites)
    norm = {"source_settings": {"table_name": "us_table"}}
    assert source_graph_name(norm, "sqlite", "/nowhere.sqlite", _Py(["Volterra"])) == "Volterra"
    many = _Py([f"Sito {c}" for c in "ABCDE"])
    assert source_graph_name(norm, "sqlite", "/nowhere.sqlite", many) == "Sito A, Sito B, Sito C +2"
    assert source_graph_name(norm, "sqlite", "/nowhere.sqlite", _Py([])) == "us_table"


def test_2_pyarchinit_fixture_is_named_after_its_site():
    db = os.path.join(HERE, "sync", "fixtures", "mini_volterra.sqlite")
    if not os.path.exists(db):
        pytest.skip("no mini_volterra fixture")
    from s3dgraphy.mappings import mapping_registry
    m = mapping_registry.load_mapping("pyarchinit_us_mapping", "pyarchinit")
    out = apply_mapping(m, db, mode="bake", mapping_name="pyarchinit_us_mapping")
    assert out["ok"], out["errors"]
    assert out["graph_name"] and out["graph_name"] != "mapping_preview"
    assert out["graph_name"] != "us_table"
    assert out["persons_merged"] == []


# ── 1b · the promotion says it is one, on the op ─────────────────────────────

def test_1b_promoted_from_travels_on_the_add_node():
    from s3dgraphy import crdt
    (op,) = crdt.ops_for_local_change({"op": "add_node", "ts": "2026-12-19T11:00:00Z",
                                       "node": {"id": "p1", "node_type": "author", "name": "M"},
                                       crdt.PROMOTED_FROM: "crm:E21_Person"})
    assert op[crdt.PROMOTED_FROM] == "crm:E21_Person"
    (plain,) = crdt.ops_for_local_change({"op": "add_node",
                                          "node": {"id": "p2", "node_type": "US", "name": "US1"}})
    assert crdt.PROMOTED_FROM not in plain
    # the op applies as any add_node: the marker is the op's, never the node's
    sec = {"nodes": [], "edges": []}
    assert crdt.apply_op_to_section(sec, op).applied
    assert crdt.PROMOTED_FROM not in sec["nodes"][0] and \
        crdt.PROMOTED_FROM not in (sec["nodes"][0].get("data") or {})
