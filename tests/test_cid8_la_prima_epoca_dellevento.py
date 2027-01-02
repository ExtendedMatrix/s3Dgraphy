"""MICRO-CID8 (E.D., 29 Dec 2026, 16:08).

1. ``crm:P10_falls_within`` is said of the event that put a unit in its
   position, for every genesis, and never of the unit: a statuette may be
   Roman in a medieval layer, a wall goes on after the epoch it was built in;
2. the USD is a «Documentary SU»;
3. role, content_nature and geometry are declared fields of the document.
"""

import json
import pathlib

import pytest

rdflib = pytest.importorskip("rdflib")

import s3dgraphy                                                             # noqa: E402
from s3dgraphy import api, cidoc_registry as reg                             # noqa: E402
from s3dgraphy.importer.rdf_importer import import_rdf                       # noqa: E402
from s3dgraphy.nodes import document_node as D                               # noqa: E402

from test_cid5_lunita_e_il_risultato_di_un_evento import (                   # noqa: E402
    A, ARC, BASE, CRM, SCI, back, born, edges, graph, n, rdf)

CFG = pathlib.Path(s3dgraphy.__file__).parent / "JSON_config"
EM = rdflib.Namespace("https://w3id.org/em/ontology#")
INF = rdflib.Namespace("http://www.cidoc-crm.org/extensions/crminf/")
P10, FIRST = CRM.P10_falls_within, EM.firstAttestedInEpoch
RDFS = rdflib.RDFS


def read(store):
    (out, *_), warnings = import_rdf(store.serialize(format="turtle"))
    assert not [w for w in warnings if "matches no edge type" in str(w)]
    return out


def as_before(store):
    """The file as 1.6.0.dev258 wrote it: P10 on the unit, on no genesis."""
    old = rdflib.Graph()
    for t in store:
        if t[1] != P10:
            old.add(t)
    for unit, epoch in store.subject_objects(FIRST):
        old.add((unit, P10, epoch))
    return old


# ── 1 · P10 on the event ────────────────────────────────────────────────────

@pytest.mark.parametrize("kind,klass", [
    ("US", ARC.A4_Stratigraphic_Genesis), ("USN", ARC.A4_Stratigraphic_Genesis),
    ("serSU", ARC.A4_Stratigraphic_Genesis), ("USVs", ARC.A4_Stratigraphic_Genesis),
    ("USD", ARC.A4_Stratigraphic_Genesis), ("SF", ARC.A4_Stratigraphic_Genesis),
    ("RSF", ARC.A4_Stratigraphic_Genesis), ("VSF", ARC.A4_Stratigraphic_Genesis),
    ("UL", SCI.S17_Physical_Genesis), ("FunctionalUnitNodeGroup", SCI.S17_Physical_Genesis),
    ("document", CRM.E63_Beginning_of_Existence), ("author", CRM.E67_Birth)])
def test_the_event_falls_within_the_epoch_and_the_unit_does_not(kind, klass):
    g = graph([("x", kind), ("E", "EpochNode")], [("x", "has_first_epoch", "E")])
    store = rdf(g)
    assert list(store.subject_objects(P10)) == [(born("x"), n("E"))]
    assert (born("x"), A, klass) in store and (n("x"), FIRST, n("E")) in store
    assert reg.is_a(reg.resolve(str(klass)), "crm:E4_Period")
    assert edges(back(g)) == edges(g)
    # and the file of dev258 gives the same graph
    assert edges(read(as_before(store))) == edges(g)


def test_an_arrival_is_of_the_embedding():
    g = graph([("statuette", "SF"), ("E", "EpochNode")], [("statuette", "has_first_epoch", "E")])
    store = rdf(g)
    lies = rdflib.URIRef(BASE + "embedding/statuette")
    assert (born("statuette"), ARC.AP7_produced, lies) in store
    assert (lies, ARC.AP18_is_embedding_of, n("statuette")) in store


def test_two_instances_have_each_their_own():
    g = graph([("old", "USVs"), ("new", "RSF"), ("Rome", "EpochNode"), ("today", "EpochNode")],
              [("new", "changed_from", "old"), ("old", "has_first_epoch", "Rome"),
               ("new", "has_first_epoch", "today"), ("new", "is_after", "old")])
    store = rdf(g)
    assert set(store.subject_objects(P10)) == {(born("old"), n("Rome")), (born("new"), n("today"))}
    assert edges(back(g)) == edges(g)


@pytest.mark.parametrize("kind", ["SE", "TSU", "BR", "ActivityNodeGroup"])
def test_an_event_falls_within_its_own_epoch(kind):
    g = graph([("x", kind), ("E", "EpochNode")], [("x", "has_first_epoch", "E")])
    store = rdf(g)
    assert list(store.subject_objects(P10)) == [(n("x"), n("E"))]
    assert edges(back(g)) == edges(g)


SE = [("old", "US"), ("new", "US"), ("fall", "SE"), ("E", "EpochNode"), ("F", "EpochNode")]
TIES = [("new", "is_after", "fall"), ("fall", "is_after", "old"), ("new", "changed_from", "old"),
        ("old", "has_first_epoch", "E"), ("new", "has_first_epoch", "F")]


@pytest.mark.parametrize("own", [None, "E", "F"])
def test_the_event_drawn_in_the_graph_is_reused_and_gains_no_epoch(own):
    """An SE is the arrival of the newer unit: the P10 falls on it, and reading
    the file does not give the SE an epoch nobody wrote."""
    g = graph(SE, TIES + ([("fall", "has_first_epoch", own)] if own else []))
    store = rdf(g)
    assert (n("fall"), P10, n("F")) in store and (born("old"), P10, n("E")) in store
    assert ((n("fall"), P10, n("E")) in store) == (own == "E")
    assert not list(store.triples((n("new"), P10, None)))
    assert edges(back(g)) == edges(g)


@pytest.mark.parametrize("drawn", [False, True])
def test_a_p10_somebody_drew_on_the_event_is_kept_and_none_is_invented(drawn):
    g = graph([("wall", "US"), ("building", "crmarchaeo:A4_Stratigraphic_Genesis"), ("E", "EpochNode")],
              [("building", "crmarchaeo:AP7_produced", "wall"), ("wall", "has_first_epoch", "E")]
              + ([("building", "crm:P10_falls_within", "E")] if drawn else []))
    store = rdf(g)
    assert list(store.subject_objects(P10)) == [(n("building"), n("E"))]
    assert bool(list(store.subjects(INF.J32_has_property_type, P10))) == drawn
    assert edges(back(g)) == edges(g)
    # a file of dev258: the P10 on the event can only be one somebody drew
    if drawn:
        old = as_before(store)
        for i in store.subjects(INF.J32_has_property_type, P10):
            old.remove((i, None, None))
        old.add((n("building"), P10, n("E")))
        assert edges(read(old)) == edges(g)


def test_a_lane_is_not_a_beginning():
    """The paradata group drawn in the lane of an epoch: no event, no P10."""
    g = graph([("pd", "ParadataNodeGroup"), ("E", "EpochNode")], [("pd", "has_first_epoch", "E")])
    store = rdf(g)
    assert not list(store.subject_objects(P10)) and (n("pd"), FIRST, n("E")) in store
    assert not list(store.triples((born("pd"), None, None)))
    assert edges(back(g)) == edges(g)


def test_the_epoch_alone_is_not_a_sequence_without_genesis(tmp_path):
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    g = graph([("x", "author_ai"), ("E", "EpochNode")], [("x", "has_first_epoch", "E")])
    exporter = RDFExporter(str(tmp_path / "g.ttl"))
    exporter.export_single_graph(g)
    assert exporter.stats["first_epoch_without_event"] == 1
    assert "sequence_without_genesis" not in exporter.stats


@pytest.fixture(scope="module")
def ttl():
    return rdflib.Graph().parse(str(CFG / "em.ttl"), format="turtle")


def test_the_ontology_no_longer_says_it_of_the_unit(ttl):
    above = set(ttl.objects(FIRST, RDFS.subPropertyOf))
    assert above == {CRM.P132_spatiotemporally_overlaps_with} == set(ttl.objects(EM.survivesInEpoch, RDFS.subPropertyOf))
    assert "crm:P10_falls_within" not in reg.superproperties("crm:P132_spatiotemporally_overlaps_with")
    when = json.loads((CFG / "s3Dgraphy_connections_datamodel.json").read_text("utf-8"))[
        "edge_types"]["has_first_epoch"]["mapping"]["cidoc_when"]
    assert "StratigraphicNode" in when["on_event_of"] and "ParadataNode" not in when["on_event_of"]


# ── 2 · the label ───────────────────────────────────────────────────────────

def test_the_usd_is_a_documentary_su(ttl):
    labels = {x.language: str(x) for x in ttl.objects(EM.DocumentaryVirtualSU, RDFS.label)}
    assert labels == {"en": "Documentary SU (USD)", "it": "US documentaria (USD)"}
    words = (CFG / "datamodel_translations.json").read_text("utf-8")
    assert "DocumentaryVirtual" not in words and "Documentary Virtual" not in words


# ── 3 · the three axes of the document ──────────────────────────────────────

def test_the_three_axes_are_declared_with_their_values():
    doc = json.loads((CFG / "s3Dgraphy_node_datamodel.json").read_text("utf-8"))
    entry = doc["paradata_nodes"]["ParadataNode"]["subtypes"]["DocumentNode"]
    for key, admitted in (("role", D.DOCUMENT_ROLES), ("content_nature", D.DOCUMENT_CONTENT_NATURES),
                          ("geometry", D.DOCUMENT_GEOMETRIES)):
        spec = entry["properties"][key]
        # the visual rules stay the source: a value added there is declared here
        assert set(spec["values"]) == set(admitted), key
        assert all(line and "\n" not in line for line in spec["values"].values())
        assert spec["em_json"] == f"data.{key}" and key not in entry["technical_keys"]
        for value in admitted:
            assert D.DocumentNode("d", "D.1", **{key: value}).data == {key: value}


def test_a_document_with_the_three_axes_has_nothing_undeclared():
    from s3dgraphy.graph import Graph
    from s3dgraphy.undeclared import undeclared_data
    g = Graph(graph_id="g")
    g.add_node(D.DocumentNode("d", "D.1", role="comparative", content_nature="3d_object", geometry="observable"))
    assert undeclared_data(g) == []
    (kept,) = [x for x in api.load_emjson(api.graph_to_emjson(g))[0].nodes if x.node_id == "d"]
    assert {k: kept.data[k] for k in ("role", "content_nature", "geometry")} == {
        "role": "comparative", "content_nature": "3d_object", "geometry": "observable"}
