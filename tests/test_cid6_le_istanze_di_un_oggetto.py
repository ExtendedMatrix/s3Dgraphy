"""MICRO-CID6 (E.D., 29 Dec 2026): «a find is a spatio-temporal instance of the
object»; «the virtual units belong to the graph, all of them».

In RDF the sequence of an instance speaks of its arrival in that position, never
of its making; the instances tied by changed_from are one object; the virtual
units are in the sequence like the real ones.
"""

import pytest

rdflib = pytest.importorskip("rdflib")

from s3dgraphy import cidoc_registry as reg                                 # noqa: E402
from s3dgraphy.importer.rdf_importer import import_rdf                      # noqa: E402

from test_cid5_lunita_e_il_risultato_di_un_evento import (                  # noqa: E402
    A, ARC, BASE, BEFORE, CRM, OLD, SAME, SCI, back, born, edges, ends_are_events, graph, n, rdf)

INF = rdflib.Namespace("http://www.cidoc-crm.org/extensions/crminf/")
EM = rdflib.Namespace("https://w3id.org/em/ontology#")
MAKING = (SCI.O17_generated, CRM.P108_has_produced, CRM.P92_brought_into_existence, ARC.AP7_produced)
VIRTUAL = ["USVs", "USVn", "USD", "serUSVs", "serUSVn", "serUSD", "VSF", "serVSF"]


def lies(x):
    return rdflib.URIRef(BASE + "embedding/" + x)


def presence(x):
    return rdflib.URIRef(BASE + "presence/" + x)


def arrived(store, x):
    """The arrival of ``x`` is its genesis, of its embedding and not of itself."""
    assert (born(x), A, ARC.A4_Stratigraphic_Genesis) in store
    assert (born(x), ARC.AP7_produced, lies(x)) in store and (lies(x), A, ARC.A7_Embedding) in store
    assert (lies(x), ARC.AP18_is_embedding_of, n(x)) in store
    assert not any(list(store.subjects(p, n(x))) for p in MAKING)
    return True


def test_the_official_files_say_what_the_projection_needs():
    assert reg.is_a("crmarchaeo:A7_Embedding", "crmarchaeo:A8_Stratigraphic_Unit")      # so AP7 holds
    assert reg.range_of("crmarchaeo:AP18") == ["crm:E18_Physical_Thing"]
    assert reg.domain_of("crm:P195") == ["crm:E93_Presence"] and reg.range_of("crm:P195") == ["crm:E18_Physical_Thing"]
    assert reg.is_a("crm:E9_Move", "crm:E7_Activity")               # why a fall is not a Move


# ── 1 · the arrival, not the making ─────────────────────────────────────────

@pytest.mark.parametrize("kind", ["SF", "RSF", "VSF", "serVSF"])
def test_a_statuette_over_a_floor_arrived_after_the_floor(kind):
    g = graph([("statuette", kind), ("floor", "US")],
              [("statuette", "is_after", "floor"), ("statuette", "has_same_time", "floor")])
    store = rdf(g)
    assert arrived(store, "statuette") and (born("floor"), BEFORE, born("statuette")) in store
    assert (born("floor"), ARC.AP7_produced, n("floor")) in store
    assert ends_are_events(store) and edges(back(g)) == edges(g)
    assert not list(store.subjects(A, CRM.E93_Presence))            # the origin is not said


def test_the_capital_of_the_colonnade_put_up_again_today():
    g = graph([("capital", "USVs"), ("fallen", "SF"), ("again", "RSF"), ("base", "US"), ("pier", "US")],
              [("again", "changed_from", "fallen"), ("fallen", "changed_from", "capital"),
               ("capital", "is_after", "base"), ("again", "is_after", "pier")])
    store = rdf(g)
    assert arrived(store, "again") and (born("pier"), BEFORE, born("again")) in store
    # the original keeps its genesis: who made it is said there
    assert (born("capital"), ARC.AP7_produced, n("capital")) in store
    for newer, older in (("again", "fallen"), ("fallen", "capital")):
        assert set(store.predicate_objects(presence(newer))) == {
            (A, CRM.E93_Presence), (CRM.P195_was_a_presence_of, n(older))}
        assert (n(newer), CRM.P195i_had_presence, presence(newer)) in store
    assert not list(store.subject_objects(CRM.P123i_resulted_from))
    assert not any("AP4_" in p for p in store.predicates())
    assert edges(back(g)) == edges(g)


@pytest.mark.parametrize("kind", ["US", "USN", "serSU", "USVs", "USD", "UL"])
def test_a_unit_that_moved_is_an_instance_and_the_original_is_not(kind):
    g = graph([("b", kind), ("a", kind), ("u", "US")],
              [("b", "changed_from", "a"), ("b", "is_after", "u"), ("a", "is_after", "u")])
    store = rdf(g)
    assert arrived(store, "b") and (lies("a"), None, None) not in store
    assert any((born("a"), p, n("a")) in store for p in MAKING)
    assert ends_are_events(store) and edges(back(g)) == edges(g)


def test_the_reverse_spelling_says_the_same():
    one = graph([("b", "US"), ("a", "US")], [("b", "changed_from", "a"), ("b", "is_after", "a")])
    two = graph([("b", "US"), ("a", "US")], [("a", "changed_to", "b"), ("b", "is_after", "a")])
    assert set(rdf(one)) == set(rdf(two)) and edges(back(two)) == edges(one)


def test_one_becomes_two_and_two_become_one():
    g = graph([(x, "US") for x in "abcd"], [("b", "changed_from", "a"), ("c", "changed_from", "a"),
                                            ("d", "changed_from", "b"), ("d", "changed_from", "c")])
    assert edges(back(g)) == edges(g)


@pytest.mark.parametrize("more", [[], [("new", "is_after", "u")], [("se", "is_after", "u")],
                                  [("new", "is_after", "u"), ("se", "is_after", "u")]])
@pytest.mark.parametrize("kind", ["US", "RSF", "SF"])
def test_the_event_of_the_passage_is_the_arrival(kind, more):
    g = graph([("new", kind), ("se", "SE"), ("old", "VSF"), ("u", "US")],
              [("new", "is_after", "se"), ("se", "is_after", "old"), ("new", "changed_from", "old"), *more])
    store = rdf(g)
    assert set(store.subjects(ARC.AP7_produced, lies("new"))) == {n("se")}
    assert (presence("new"), CRM.P195_was_a_presence_of, n("old")) in store
    assert (born("new"), None, None) not in store
    assert not any(list(store.subjects(p, n("new"))) for p in MAKING)
    assert edges(back(g)) == edges(g)


def test_a_production_drawn_on_a_find_is_not_its_arrival():
    """Made in Rome, found over a medieval floor: two events."""
    g = graph([("made", "crm:E12_Production"), ("sf", "SF"), ("floor", "US")],
              [("made", "crm:P92_brought_into_existence", "sf"), ("sf", "is_after", "floor")])
    store = rdf(g)
    assert (born("floor"), BEFORE, born("sf")) in store and (born("floor"), BEFORE, n("made")) not in store
    assert (n("made"), CRM.P92_brought_into_existence, n("sf")) in store
    assert edges(back(g)) == edges(g)


def test_between_two_functional_units_the_identity_changes():
    fu = "FunctionalUnitNodeGroup"
    g = graph([("castle", fu), ("villa", fu)],
              [("castle", "changed_from", "villa", {"change_type": "transformation"})])
    store = rdf(g)
    assert not list(store.subjects(A, CRM.E93_Presence)) and not list(store.subject_objects(CRM.P123i_resulted_from))
    out = back(g)
    assert edges(out) == edges(g) and [e.attributes["change_type"] for e in out.edges] == ["transformation"]


# ── 2 · the virtual units, all in the graph ─────────────────────────────────

@pytest.mark.parametrize("kind", VIRTUAL)
def test_the_sequence_of_a_virtual_unit_is_stated(kind):
    g = graph([("v", kind), ("w", "US")], [("v", "is_after", "w"), ("v", "has_same_time", "w")])
    store = rdf(g)
    assert (born("w"), BEFORE, born("v")) in store and (born("v"), SAME, born("w")) in store
    assert (born("v"), A, ARC.A4_Stratigraphic_Genesis) in store
    assert not list(store.subjects(A, INF["I17_One-Proposition_Set"]))
    assert ends_are_events(store) and edges(back(g)) == edges(g)


SEQUENCE = """PREFIX a: <http://www.cidoc-crm.org/extensions/crmarchaeo/>
SELECT ?older ?newer WHERE { ?g1 a:AP28_occurs_before ?g2 .
  ?g1 a:AP7_produced/a:AP18_is_embedding_of? ?older . ?g2 a:AP7_produced/a:AP18_is_embedding_of? ?newer .
  FILTER(CONTAINS(STR(?older), "/node/") && CONTAINS(STR(?newer), "/node/")) }"""


def test_one_query_finds_the_whole_sequence_and_the_type_filters_it():
    kinds = ["US", "USN", "USNt", "serSU", "SF", "RSF", *VIRTUAL]
    g = graph([(k, k) for k in kinds], [(b, "is_after", a) for a, b in zip(kinds, kinds[1:])])
    store = rdf(g)
    found = {(str(a).rsplit("/", 1)[-1], str(b).rsplit("/", 1)[-1]) for a, b in store.query(SEQUENCE)}
    assert found == set(zip(kinds, kinds[1:]))
    # the em: type of each kind is its own
    types = {k: frozenset(t for t in store.objects(n(k), A) if str(t).startswith(str(EM))) for k in kinds if k != "US"}
    assert len(set(types.values())) == len(types)


# ── files of before, and of others ──────────────────────────────────────────

def read(ttl):
    (g, *_), warnings = import_rdf("@prefix crm: <http://www.cidoc-crm.org/cidoc-crm/> . "
                                   "@prefix crminf: <http://www.cidoc-crm.org/extensions/crminf/> .\n" + OLD + ttl)
    assert not [w for w in warnings if "matches no edge type" in str(w)]
    return edges(g)


def test_a_file_of_dev251():
    assert read("<node/b> crm:P123i_resulted_from <node/a> ; crmarchaeo:AP4_produced_surface <node/a> . "
                "<node/a> crmarchaeo:AP28_occurs_before <node/b> .") == [
        ("b", "changed_from", "a"), ("b", "is_after", "a")]


def test_a_file_written_between_cid5_and_cid6():
    assert read("""<node/b> crm:P148_has_component <genesis/AP7_produced/b>, <genesis/AP28_occurs_before/a--b> .
<genesis/a> a crmarchaeo:A4_Stratigraphic_Genesis ; crmarchaeo:AP7_produced <node/a> .
<genesis/AP7_produced/b> a crminf:I17_One-Proposition_Set ; crminf:J30_has_domain <genesis/b> ;
  crminf:J32_has_property_type crmarchaeo:AP7_produced ; crminf:J31_has_range <node/b> .
<genesis/AP28_occurs_before/a--b> a crminf:I17_One-Proposition_Set ; crminf:J30_has_domain <genesis/a> ;
  crminf:J32_has_property_type crmarchaeo:AP28_occurs_before ; crminf:J31_has_range <genesis/b> .""") == [
        ("b", "is_after", "a")]


def test_a_store_that_added_the_inverse_triples():
    assert read("<presence/b> a crm:E93_Presence ; crm:P195_was_a_presence_of <node/a>, <node/b> . "
                "<node/a> crm:P195i_had_presence <presence/b> . <node/b> crm:P195i_had_presence <presence/b> .") == [
        ("b", "changed_from", "a")]


def test_an_embedding_of_others_with_the_inverse_properties():
    assert read("<g1> crmarchaeo:AP7_produced <node/a> ; crmarchaeo:AP28_occurs_before <g2> . "
                "<x> crmarchaeo:AP7i_was_produced_by <g2> . <node/b> crmarchaeo:AP18i_is_embedded <x> .") == [
        ("b", "is_after", "a")]
