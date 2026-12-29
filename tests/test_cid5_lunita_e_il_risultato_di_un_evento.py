"""MICRO-CID5 (E.D., 29 Dec 2026): «a unit is the result of an event».

In RDF is_after and has_same_time are said between the geneses of the units,
never between the units; the graph has no node for them, and reading the file
gives back the edges as drawn.
"""

import json
import pathlib

import pytest

rdflib = pytest.importorskip("rdflib")

from s3dgraphy import api, cidoc_registry as reg                             # noqa: E402
from s3dgraphy.exporter.rdf_exporter import RDFExporter                      # noqa: E402
from s3dgraphy.exporter.rdf_genesis import read_sequence                     # noqa: E402
from s3dgraphy.graph import Graph                                            # noqa: E402
from s3dgraphy.importer.rdf_importer import RDFImporter, import_rdf          # noqa: E402
from s3dgraphy.nodes.base_node import Node                                   # noqa: E402

CRM = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
ARC = rdflib.Namespace("http://www.cidoc-crm.org/extensions/crmarchaeo/")
SCI = rdflib.Namespace("http://www.cidoc-crm.org/extensions/crmsci/")
INF = rdflib.Namespace("http://www.cidoc-crm.org/extensions/crminf/")
BEFORE, SAME = ARC.AP28_occurs_before, ARC.AP22_is_equal_in_time_to
A = rdflib.RDF.type
BASE = "https://w3id.org/em/id/graph/g/"


def graph(nodes, edges):
    g, make = Graph(graph_id="g"), RDFImporter()
    for nid, kind, *data in nodes:
        g.add_node(make._instantiate(kind, Node.node_type_map[kind].__name__ if not kind.startswith("crm")
                                     else "CidocEntityNode",
                                     {"id": nid, "name": nid, "data": data[0] if data else {}}))
    for i, (a, kind, b, *attrs) in enumerate(edges):
        e = g.add_edge(f"e{i}", a, b, kind)
        assert e.edge_type == kind
        if attrs:
            e.attributes.update(attrs[0])
    return g


def rdf(g):
    store = rdflib.Graph()
    store.parse(data=api.project_ttl(g), format="turtle")
    return store


def n(x):
    return rdflib.URIRef(BASE + "node/" + x)


def born(x):
    return rdflib.URIRef(BASE + "genesis/" + x)


def edges(g):
    turn = {"is_before": "is_after", "changed_to": "changed_from"}
    return sorted((e.edge_target, turn[e.edge_type], e.edge_source) if e.edge_type in turn
                  else (e.edge_source, e.edge_type, e.edge_target) for e in g.edges)


def back(g):
    (out, *_), warnings = import_rdf(api.project_ttl(g))
    assert not [w for w in warnings if "matches no edge type" in str(w)]
    return out


def ends_are_events(store):
    """Both ends of every stated AP28 / AP22 are typed as a temporal entity."""
    for p in (BEFORE, SAME):
        for pair in store.subject_objects(p):
            for end in pair:
                classes = {reg.resolve(str(t)) for t in store.objects(end, A)} - {None}
                assert any(reg.is_a(c, "crm:E2_Temporal_Entity") for c in classes), (end, classes)
    return True


# ── the official definitions ────────────────────────────────────────────────

def test_the_official_files_say_what_the_projection_needs():
    assert reg.domain_of("crmarchaeo:AP28") == reg.range_of("crmarchaeo:AP22") == ["crm:E2_Temporal_Entity"]
    assert reg.domain_of("crmarchaeo:AP7") == ["crmarchaeo:A4_Stratigraphic_Genesis"]
    assert reg.range_of("crmarchaeo:AP7") == ["crmarchaeo:A8_Stratigraphic_Unit"]
    assert reg.is_a("crmarchaeo:A4_Stratigraphic_Genesis", "crmarchaeo:A5_Stratigraphic_Modification")
    assert reg.is_a("crmarchaeo:A3_Stratigraphic_Interface", "crmarchaeo:A8_Stratigraphic_Unit")
    assert reg.is_a("crminf:I17_One-Proposition_Set", "crm:E89_Propositional_Object")


# ── real units ──────────────────────────────────────────────────────────────

def test_a_wall_over_a_foundation():
    g = graph([("wall", "US"), ("foundation", "US")], [("wall", "is_after", "foundation")])
    store = rdf(g)
    for u in ("wall", "foundation"):
        assert set(store.predicate_objects(born(u))) - {(BEFORE, born("wall"))} == {
            (A, ARC.A4_Stratigraphic_Genesis), (ARC.AP7_produced, n(u))}
    assert list(store.subject_objects(BEFORE)) == [(born("foundation"), born("wall"))]
    assert edges(back(g)) == edges(g)


def test_both_spellings_say_one_thing_and_the_graph_does_not_change():
    one = graph([("a", "US"), ("b", "US")], [("a", "is_after", "b")])
    two = graph([("a", "US"), ("b", "US")], [("b", "is_before", "a")])
    before = (len(one.nodes), len(one.edges))
    assert set(rdf(one)) == set(rdf(two))
    assert (len(one.nodes), len(one.edges)) == before


@pytest.mark.parametrize("kind,klass,made", [
    ("US", ARC.A4_Stratigraphic_Genesis, ARC.AP7_produced),
    ("USN", ARC.A4_Stratigraphic_Genesis, ARC.AP7_produced),
    ("USNt", ARC.A4_Stratigraphic_Genesis, ARC.AP7_produced),
    ("serSU", ARC.A4_Stratigraphic_Genesis, ARC.AP7_produced),
    ("RSF", ARC.A4_Stratigraphic_Genesis, ARC.AP7_produced),
    ("SF", SCI.S17_Physical_Genesis, SCI.O17_generated),
    ("UL", SCI.S17_Physical_Genesis, SCI.O17_generated),
    ("document", CRM.E63_Beginning_of_Existence, CRM.P92_brought_into_existence),
    ("author", CRM.E67_Birth, CRM.P98_brought_into_life)])
def test_the_birth_has_the_most_specific_official_class(kind, klass, made):
    g = graph([("x", kind), ("u", "US")], [("x", "is_after", "u"), ("x", "has_same_time", "u")])
    store = rdf(g)
    assert (born("x"), A, klass) in store and (born("x"), made, n("x")) in store
    assert ends_are_events(store) and edges(back(g)) == edges(g)


@pytest.mark.parametrize("kind", ["SE", "TSU", "BR"])
def test_an_event_stands_for_itself(kind):
    g = graph([("e", kind), ("u", "US")], [("u", "is_after", "e"), ("u", "has_same_time", "e")])
    store = rdf(g)
    assert (n("e"), BEFORE, born("u")) in store and (born("e"), None, None) not in store
    assert ends_are_events(store) and edges(back(g)) == edges(g)


def test_what_has_no_official_beginning_stays_as_it_was():
    """An AI is no CIDOC entity: no property gives it a birth."""
    g = graph([("ai", "author_ai"), ("u", "US")], [("ai", "is_after", "u")])
    store = rdf(g)
    assert (born("u"), BEFORE, n("ai")) in store and (born("ai"), None, None) not in store
    assert edges(back(g)) == edges(g)


# ── virtual units ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("kind,made", [
    ("USVs", ARC.AP7_produced), ("USVn", ARC.AP7_produced), ("USD", ARC.AP7_produced),
    ("serUSVs", ARC.AP7_produced), ("serUSD", ARC.AP7_produced), ("VSF", SCI.O17_generated), ("serVSF", SCI.O17_generated)])
def test_the_birth_of_a_virtual_unit_is_proposed_not_stated(kind, made):
    g = graph([("v", kind), ("w", "US")], [("v", "is_after", "w"), ("v", "has_same_time", "w")])
    store = rdf(g)
    # nothing is stated of the birth: no type, no unit produced, no sequence
    assert list(store.predicate_objects(born("v"))) == []
    assert list(store.subject_objects(BEFORE)) == [] == list(store.subject_objects(SAME))
    assert (born("w"), ARC.AP7_produced, n("w")) in store           # the real one is
    said = set()
    for i17 in store.objects(n("v"), CRM.P148_has_component):
        assert (i17, A, INF["I17_One-Proposition_Set"]) in store
        said.add(tuple(store.value(i17, p) for p in (
            INF.J30_has_domain, INF.J32_has_property_type, INF.J31_has_range)))
    assert said == {(born("v"), made, n("v")), (born("w"), BEFORE, born("v")), (born("v"), SAME, born("w"))}
    assert edges(back(g)) == edges(g)


def test_two_contradicting_edges_are_two_propositions():
    g = graph([("v", "USVs"), ("w", "US")], [("v", "is_after", "w"), ("w", "is_after", "v")])
    assert edges(back(g)) == edges(g)


# ── a birth the RDF already says ────────────────────────────────────────────

def events_of(store, unit):
    births = (ARC.AP7_produced, SCI.O17_generated, CRM.P92_brought_into_existence,
              CRM.P108_has_produced, CRM.P123_resulted_in)
    return {e for p in births for e in store.subjects(p, n(unit))}


PASSAGE = [("new", "US"), ("se", "SE"), ("old", "US"), ("other", "US")]
SEQ = [("new", "is_after", "se"), ("se", "is_after", "old"), ("new", "changed_from", "old")]


@pytest.mark.parametrize("more", [
    [], [("new", "is_after", "other")], [("se", "is_after", "other")],
    [("new", "is_after", "other"), ("se", "is_after", "other")],
    [("new", "is_after", "old")], [("other", "is_after", "new")], [("new", "has_same_time", "other")]])
def test_the_event_that_produced_a_unit_is_its_birth(more):
    g = graph(PASSAGE, SEQ + more)
    store = rdf(g)
    assert events_of(store, "new") == {n("se")} and (born("new"), None, None) not in store
    assert ends_are_events(store)
    assert edges(back(g)) == edges(g)                # which of the two was drawn comes back


def test_two_units_born_of_one_event():
    g = graph([("a", "US"), ("b", "US"), ("se", "SE"), ("old", "US")],
              [("a", "is_after", "se"), ("b", "is_after", "se"), ("se", "is_after", "old"),
               ("a", "changed_from", "old"), ("b", "changed_from", "old"), ("a", "has_same_time", "b")])
    assert edges(back(g)) == edges(g)


def test_a_transformation_is_the_birth_of_the_new_identity():
    g = graph([("castle", "FunctionalUnitNodeGroup"), ("villa", "FunctionalUnitNodeGroup"),
               ("field", "FunctionalUnitNodeGroup")],
              [("castle", "changed_from", "villa", {"change_type": "transformation"}),
               ("castle", "is_after", "field")])
    store = rdf(g)
    (event,) = events_of(store, "castle")
    assert (event, A, CRM.E81_Transformation) in store and (born("field"), BEFORE, event) in store
    assert edges(back(g)) == edges(g)


def test_a_production_drawn_in_the_graph_is_the_birth():
    g = graph([("prod", "crm:E12_Production"), ("fu", "FunctionalUnitNodeGroup"), ("u", "US"), ("w", "US")],
              [("prod", "crm:P92_brought_into_existence", "u"), ("u", "is_after", "w")])
    store = rdf(g)
    assert events_of(store, "u") == {n("prod")} and (born("w"), BEFORE, n("prod")) in store
    assert edges(back(g)) == edges(g)


# ── files of others, and of before ──────────────────────────────────────────

OLD = """@prefix crmarchaeo: <http://www.cidoc-crm.org/extensions/crmarchaeo/> .
@prefix dcterms: <http://purl.org/dc/terms/> . @prefix em: <https://w3id.org/em/ontology#> .
@base <https://w3id.org/em/id/graph/g/> .
<https://w3id.org/em/id/graph/g> a em:EMGraph .
<node/a> a crmarchaeo:A2_Stratigraphic_Volume_Unit ; dcterms:identifier "a" .
<node/b> a crmarchaeo:A2_Stratigraphic_Volume_Unit ; dcterms:identifier "b" .
<node/c> a crmarchaeo:A2_Stratigraphic_Volume_Unit ; dcterms:identifier "c" .
"""


def read(ttl):
    (g, *_), _w = import_rdf(OLD + ttl)
    return edges(g)


def test_a_file_of_dev251_is_read_as_before():
    assert read("<node/b> crmarchaeo:AP28_occurs_before <node/a> . "
                "<node/b> crmarchaeo:AP22_is_equal_in_time_to <node/c> .") == [
        ("a", "is_after", "b"), ("b", "has_same_time", "c")]


def test_an_event_of_others_that_made_two_units_speaks_for_both():
    assert read("<x> crmarchaeo:AP7_produced <node/a>, <node/c> . <y> crmarchaeo:AP7_produced <node/b> . "
                "<y> crmarchaeo:AP28_occurs_before <x> .") == [("a", "is_after", "b"), ("c", "is_after", "b")]


def test_an_event_that_made_nothing_known_gives_no_edge():
    assert read("<y> crmarchaeo:AP28_occurs_before <node/a> .") == []


def test_the_names_do_not_cross():
    """An id may hold «--», the separator of the two units in a name."""
    g = graph([(x, "USVs") for x in ("a", "a--b", "b--c", "c")],
              [("c", "is_after", "a--b"), ("b--c", "is_after", "a")])
    assert edges(back(g)) == edges(g)
    names = [s for s in rdf(g).subjects(A, INF["I17_One-Proposition_Set"]) if "AP28" in s]
    assert len(names) == 2


def test_the_fixture_of_the_event_passages_loses_no_edge():
    cases = json.loads((pathlib.Path(__file__).parent / "fixtures/event-passage-parity.json")
                       .read_text(encoding="utf-8"))["cases"]
    keep = ("is_after", "has_same_time", "changed_from")
    for case in cases:
        c = api.load_container({"version": "1.6", "graphs": {"g1": case["graph"]}})[0] \
            if "graphs" not in case["graph"] else api.load_container(case["graph"])[0]
        g = next(iter(c.graphs.values()))
        store = rdf(g)
        assert [e for e in edges(back(g)) if e[1] in keep] == [e for e in edges(g) if e[1] in keep], case["name"]
        assert ends_are_events(store), case["name"]


def test_publish_and_stats(tmp_path):
    g = graph([("a", "US"), ("v", "USVn"), ("b", "US")], [("a", "is_after", "b"), ("v", "is_after", "a")])
    x = RDFExporter(str(tmp_path / "p.ttl"), mode="publish")
    x.export_single_graph(g)
    assert (x.stats["geneses"], x.stats["geneses_supposed"], x.stats["edges_emitted"]) == (2, 1, 2)


def test_a_graph_without_a_sequence_costs_nothing():
    assert read_sequence(rdflib.Graph(), {}, lambda _i: True) == ([], set())
    assert not any("/genesis/" in str(s) for s in rdf(graph([("a", "US")], [])).subjects())
