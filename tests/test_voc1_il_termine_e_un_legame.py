"""MICRO-VOC1 (E.D., 29 Dec 2026, 16:08) · the term of a value is a relation:
property ─crm:P2_has_type→ the node of the concept (E55, id = the IRI of the term),
one a graph; the value stays the word of the source; the degree of the
correspondence is on the edge; labels, vocabulary and version on the concept."""
import json

import pytest

from s3dgraphy import api
from s3dgraphy import data_to_nodes as D
from s3dgraphy import terms as T
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

LIME = "http://vocab.getty.edu/aat/300011286"
WOOD = "http://vocab.getty.edu/aat/300011914"
OLD = {"concept": LIME, "label": "calcare", "lang": "it", "vocabulary": "getty-aat", "version": "2026-11"}


def _graph(*values):
    """A unit with one property a value, in the older form: ``(value, concept)``."""
    g = Graph(graph_id="voc1")
    g.add_node(StratigraphicUnit("u", "US1"))
    for i, (value, concept) in enumerate(values, 1):
        p = PropertyNode(node_id=f"p{i}", name="Material", property_type="material_type", value=value,
                         description=value)
        if concept is not None:
            p.data["concept"] = concept
        g.add_node(p)
        g.add_edge(f"e{i}", "u", p.node_id, "has_property")
    return g


def _links(g):
    return {(e.edge_source, e.edge_target): dict(e.attributes or {}) for e in g.edges
            if e.edge_type == T.TERM_EDGE}


def _concepts(g):
    return {n.node_id: n for n in g.nodes if T.is_concept(n)}


# ── the conversion ───────────────────────────────────────────────────────────

def test_the_older_form_becomes_one_node_a_term_and_one_edge_a_value():
    g = _graph(("calcare", dict(OLD)), ("calcare", dict(OLD)), ("legno", None))
    before = [T.term_of(n) for n in g.nodes if n.node_type == "property"]
    done = D.migrate(g)
    assert done["moved"] == {("property", "concept"): 2} and done["noted"] == []
    assert _links(g) == {("p1", LIME): {}, ("p2", LIME): {}}
    (c,) = _concepts(g).values()
    assert (c.node_id, c.node_type, c.name) == (LIME, "crm:E55_Type", "calcare")
    assert c.data == {"labels": {"it": "calcare"}, "vocabulary": "getty-aat", "version": "2026-11"}
    props = [n for n in g.nodes if n.node_type == "property"]
    assert [p.value for p in props] == ["calcare", "calcare", "legno"]
    assert all("concept" not in p.data for p in props)
    # both forms read the same
    assert [T.term_of(p, g) for p in props] == before


def test_it_converts_once():
    g = _graph(("calcare", dict(OLD)), ("una parola", {"label": "una parola"}))
    D.migrate(g)
    n, e = len(g.nodes), len(g.edges)
    assert D.migrate(g)["moved"] == {} and (len(g.nodes), len(g.edges)) == (n, e)
    # a label with no IRI is a word, not a concept: it stays, and is no loss
    assert g.find_node_by_id("p2").data["concept"] == {"label": "una parola"}


@pytest.mark.parametrize("old", [
    OLD, LIME, {"concept": LIME}, {**OLD, "label": "Calcare"}, {**OLD, "label": "limestone", "lang": "en"},
    {**OLD, "match": "close"}, {**OLD, "match": "skos:broadMatch"}, {"concept": "urn:x:lime", "label": "lime"},
    {**OLD, "version": ""}, {**OLD, "lang": ""}])
def test_nothing_is_lost(old):
    g = _graph(("calcare", json.loads(json.dumps(old))))
    before = T.term_of(g.find_node_by_id("p1"))
    D.migrate(g)
    after = T.term_of(g.find_node_by_id("p1"), g)
    for k, v in before.items():
        if v:
            assert after[k] == v or v in [x for _, x in T.concept_labels(g.find_node_by_id(after["concept"]))], k


def test_a_key_nobody_knows_stays_on_the_edge():
    g = _graph(("calcare", {**OLD, "confirmed_by": "0000-0000-0000-0000"}))
    D.migrate(g)
    assert _links(g)[("p1", LIME)] == {"confirmed_by": "0000-0000-0000-0000"}


def test_two_values_that_say_otherwise_keep_what_they_say():
    g = _graph(("calcare", dict(OLD)), ("limestone", {**OLD, "label": "limestone", "lang": "en", "version": "2027-01"}))
    D.migrate(g)
    c = _concepts(g)[LIME]
    assert c.data["labels"] == {"it": "calcare", "en": "limestone"} and c.data["version"] == "2026-11"
    assert _links(g)[("p2", LIME)] == {"version": "2027-01"}
    assert T.term_of(g.find_node_by_id("p2"), g) == {**OLD, "label": "limestone", "lang": "en", "version": "2027-01"}
    assert T.term_of(g.find_node_by_id("p1"), g) == OLD


def test_a_file_is_converted_when_opened_and_is_written_in_the_new_form(tmp_path):
    g = _graph(("calcare", dict(OLD)))
    f = tmp_path / "old.em.json"
    f.write_text(json.dumps(api.graph_to_emjson(g)), encoding="utf-8")
    first = api.load_emjson_file(str(f))[0]
    assert _links(first) == {("p1", LIME): {}}
    f.write_text(json.dumps(api.graph_to_emjson(first)), encoding="utf-8")
    assert '"concept"' not in f.read_text(encoding="utf-8")
    again = api.load_emjson_file(str(f))[0]
    assert not (getattr(again, "moved_from_data", None) or {}).get("moved")
    assert T.term_of(again.find_node_by_id("p1"), again) == OLD and _links(again) == _links(first)


def test_a_tool_of_the_older_form_that_changes_a_term_is_heard():
    """An older tool writes data.concept on a graph already converted: it is the
    last word, and takes the place of the term; a correspondence stays."""
    g = _graph(("calcare", dict(OLD)))
    D.migrate(g)
    p = g.find_node_by_id("p1")
    T.add_term(g, p, {"concept": "http://example.org/stone", "label": "stone"}, match="broad")
    p.data["concept"] = {"concept": WOOD, "label": "wood", "lang": "en"}
    p.value = "wood"
    assert T.term_of(p, g)["concept"] == WOOD
    D.migrate(g)
    assert {t["concept"]: t.get("match") for t in T.terms_of(p, g)} == {WOOD: None, "http://example.org/stone": "broad"}
    assert T.term_of(p, g)["concept"] == WOOD and LIME not in _concepts(g)


# ── writing and reading ──────────────────────────────────────────────────────

def test_the_degree_is_on_the_edge_and_the_closest_comes_first():
    g = _graph(("calcare", None))
    p = g.find_node_by_id("p1")
    T.add_term(g, p, {"concept": WOOD, "label": "wood", "lang": "en"}, match="related")
    T.add_term(g, p, OLD, match="close")
    assert [(t["concept"], t["match"]) for t in T.terms_of(p, g)] == [(LIME, "close"), (WOOD, "related")]
    assert T.term_of(p, g)["concept"] == LIME and p.value == "calcare"


def test_another_term_takes_the_place_and_the_unused_concept_goes():
    g = _graph(("calcare", dict(OLD)))
    D.migrate(g)
    p = g.find_node_by_id("p1")
    T.set_term(p, {"concept": WOOD, "label": "wood", "lang": "en"}, graph=g)
    assert p.value == "wood" and set(_concepts(g)) == {WOOD}
    assert T.clear_term(p, g) and not _concepts(g) and p.value == "wood" and T.term_of(p, g) is None


def test_a_section_of_an_emjson_reads_as_the_graph():
    g = _graph(("calcare", dict(OLD)))
    D.migrate(g)
    section = api.graph_to_emjson(g)["graph"]
    node = next(n for n in section["nodes"] if n.get("id") == "p1")
    assert T.term_of(node, section) == T.term_of(node, T.TermIndex(section)) == OLD
    # in a room, a relation taken out stays as a tombstone
    edge = next(e for e in section["edges"] if e["edge_type"] == T.TERM_EDGE)
    edge["attributes"] = {"removed": {"ts": "2027-01-02T00:00:00Z", "by": "x"}}
    assert T.term_of(node, section) is None
    g.edges[-1].attributes = dict(edge["attributes"])
    assert T.term_of(g.find_node_by_id("p1"), g) is None


def test_the_word_of_an_entity_is_not_the_term_of_a_vocabulary():
    from s3dgraphy import cidoc_entities as CE
    g = _graph(("calcare", dict(OLD)))
    D.migrate(g)
    assert CE.find_entity(g, "crm:E55_Type", "calcare") is None


def test_the_concept_is_declared_and_says_it_is_not_in_the_matrix():
    from s3dgraphy.undeclared import undeclared_data
    g = _graph(("calcare", dict(OLD)))
    T.add_term(g, g.find_node_by_id("p1"), {"concept": LIME, "label": "pietra calcarea", "lang": "it"})
    D.migrate(g)
    assert undeclared_data(g) == []
    from s3dgraphy.datamodel import JSON_CONFIG
    dm = json.loads((JSON_CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    said = dm["node_types"]["CidocEntityNode"]["vocabulary_concepts"]
    assert said["in_matrix"] is False and said["reached_by"] == T.TERM_EDGE and said["node_type"] == T.TERM_CLASS


# ── the borders ──────────────────────────────────────────────────────────────

def _ttl(g):
    rdflib = pytest.importorskip("rdflib")
    return rdflib, rdflib.Graph().parse(data=api.project_ttl(g), format="turtle")


def test_in_rdf_the_concept_is_its_own_iri():
    g = _graph(("calcare", dict(OLD)))
    D.migrate(g)
    g.edges[-1].attributes["match"] = "close"
    rdflib, rdf = _ttl(g)
    U, CRM = rdflib.URIRef, "http://www.cidoc-crm.org/cidoc-crm/"
    (p,) = rdf.subjects(U(CRM + "P2_has_type"), U(LIME))
    assert str(p).endswith("/node/p1")
    said = {(str(a), str(b), getattr(b, "language", None)) for a, b in rdf.predicate_objects(U(LIME))}
    assert (str(rdflib.RDFS.label), "calcare", "it") in said
    assert (str(rdflib.RDF.type), CRM + "E55_Type", None) in said
    assert (p, rdflib.SKOS.closeMatch, U(LIME)) in rdf
    assert not [s for s in set(rdf.subjects()) if "/node/http" in str(s)]
    assert (U(LIME), rdflib.DCTERMS.identifier, None) not in rdf


def test_the_rdf_says_all_it_said_in_the_older_form_and_comes_back():
    old, new = _graph(("calcare", dict(OLD)), ("legno", None)), _graph(("calcare", dict(OLD)), ("legno", None))
    D.migrate(new)
    _, a = _ttl(old)
    _, b = _ttl(new)
    assert set(a) - set(b) == set()
    from s3dgraphy.importer.rdf_importer import RDFImporter
    imp = RDFImporter()
    back = imp.parse(api.project_ttl(new))
    back = back[0] if isinstance(back, list) else next(iter(back.values())) if isinstance(back, dict) else back
    assert _links(back) == {("p1", LIME): {}} and _concepts(back)[LIME].data["labels"] == {"it": "calcare"}
    assert imp.warnings == [] and {e.edge_type for e in back.edges} == {"has_property", T.TERM_EDGE}


def test_the_definition_of_a_unit_comes_back_on_its_property_alone():
    g = _graph()
    p = PropertyNode(node_id="d", name="definition", property_type="definition", value="muro", description="muro")
    g.add_node(p)
    g.add_edge("ed", "u", "d", "has_property")
    T.set_term(p, {**OLD, "label": "muro"}, graph=g)
    from s3dgraphy.importer.rdf_importer import RDFImporter
    back = RDFImporter().parse(api.project_ttl(g))
    back = back[0] if isinstance(back, list) else next(iter(back.values())) if isinstance(back, dict) else back
    assert T.term_of(back.find_node_by_id("d"), back)["concept"] == LIME
    assert "definition" not in (getattr(back.find_node_by_id("u"), "data", None) or {})


def test_graphml_carries_the_concept_beside_the_drawing(tmp_path):
    from s3dgraphy.exporter.graphml.graphml_exporter import GraphMLExporter
    from s3dgraphy.importer.import_graphml import GraphMLImporter
    g = _graph(("calcare", dict(OLD)))
    D.migrate(g)
    f = tmp_path / "g.graphml"
    GraphMLExporter(g).export(str(f))
    back = GraphMLImporter(str(f), Graph(graph_id="b")).parse()
    (c,) = _concepts(back).values()
    assert c.node_id == LIME and c.data["labels"] == {"it": "calcare"} and c.data["vocabulary"] == "getty-aat"
    (pair,) = _links(back)
    assert T.term_of(back.find_node_by_id(pair[0]), back) == OLD
