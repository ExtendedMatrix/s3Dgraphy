"""MICRO-CID7 (E.D., 29 December 2026): the USD is documented, not hypothesized,
and what «first epoch» means.

* em.ttl: ``em:DocumentaryVirtualSU`` is directly an A8, its series follows it;
  neither is an ``em:VirtualSU`` nor an I4, by any road;
* what holds for the virtual units only (hypothesizedBy, reconstructsAbsent)
  does not reach it; ``em:derivedFromDocument`` is its evidence;
* the library no longer takes it for a proposition set: its existence is a
  proposition about it;
* the file of dev252, with the old type, reads the same.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")

import s3dgraphy
from s3dgraphy import classification, cidoc_registry
from s3dgraphy.exporter.rdf_exporter import RDFExporter
from s3dgraphy.exporter.rdf_genesis import PROPOSED_UNITS
from s3dgraphy.graph import Graph
from s3dgraphy.importer.rdf_importer import RDFImporter
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.utils.utils import get_stratigraphic_node_class

CFG = Path(s3dgraphy.__file__).parent / "JSON_config"
EM = rdflib.Namespace("https://w3id.org/em/ontology#")
INF = rdflib.Namespace("http://www.cidoc-crm.org/extensions/crminf/")
ARC = rdflib.Namespace("http://www.cidoc-crm.org/extensions/crmarchaeo/")
RDF, RDFS = rdflib.RDF, rdflib.RDFS
A8, I4 = ARC.A8_Stratigraphic_Unit, INF.I4_Proposition_Set
USD = {"USD": EM.DocumentaryVirtualSU, "serUSD": EM.SeriesOfDocumentarySU}
VIRTUAL = {"USVs": EM.StructuralVirtualSU, "USVn": EM.NonStructuralVirtualSU,
           "serUSVs": EM.SeriesOfStructuralVirtualSU, "serUSVn": EM.SeriesOfNonStructuralVirtualSU}


@pytest.fixture(scope="module")
def ttl():
    return rdflib.Graph().parse(str(CFG / "em.ttl"), format="turtle")


def _above(ttl, cls):
    """Every class above, in em.ttl and in the CIDOC family."""
    found = set(ttl.transitive_objects(cls, RDFS.subClassOf))
    for c in list(found):
        name = cidoc_registry.resolve(str(c))
        if name:
            found |= {rdflib.URIRef(cidoc_registry.lookup(s)["iri"]) for s in cidoc_registry.superclasses(name)}
    return found


@pytest.mark.parametrize("cls", USD.values())
def test_the_documentary_unit_is_a_unit_and_not_a_proposition(ttl, cls):
    above = _above(ttl, cls)
    assert A8 in above
    assert EM.VirtualSU not in above and I4 not in above


def test_it_is_directly_under_a8(ttl):
    assert set(ttl.objects(EM.DocumentaryVirtualSU, RDFS.subClassOf)) == {A8}


@pytest.mark.parametrize("cls", VIRTUAL.values())
def test_the_hypothesized_ones_are_both_as_before(ttl, cls):
    assert {A8, I4, EM.VirtualSU} <= _above(ttl, cls)


def test_what_is_for_the_hypothesized_units_only(ttl):
    for prop in (EM.hypothesizedBy, EM.reconstructsAbsent):
        assert set(ttl.objects(prop, RDFS.domain)) == {EM.VirtualSU}
        assert "DocumentaryVirtualSU" in str(ttl.value(prop, RDFS.comment))
    # a virtual unit may still reconstruct what a document attests
    assert ttl.value(EM.reconstructsAbsent, RDFS.range) in _above(ttl, EM.DocumentaryVirtualSU)
    assert ttl.value(EM.derivedFromDocument, RDFS.domain) == EM.DocumentaryVirtualSU


def test_the_first_epoch_is_of_the_position_and_not_of_the_making(ttl):
    text = str(ttl.value(EM.firstAttestedInEpoch, RDFS.comment))
    edges = json.loads((CFG / "s3Dgraphy_connections_datamodel.json").read_text("utf-8"))["edge_types"]
    note = edges["has_first_epoch"]["mapping"]["_comment"]
    for said in (text, note):
        assert "brought into existence" not in said
        assert "in that position" in said.lower()
        assert "coincides with its birth" in said


def test_the_event_node_is_said_to_produce_the_embedding():
    doc = json.loads((CFG / "s3Dgraphy_node_datamodel.json").read_text("utf-8"))
    rule = doc["stratigraphic_nodes"]["StratigraphicNode"]["subtypes"]["SE"]["mapping"]["projection_when_it_produces"]
    assert "A7_Embedding" in rule["_comment"] and "AP7_produced the newer" not in rule["_comment"]
    assert rule["produced"] == ["crmarchaeo:AP7_produced"]


def test_the_sets_of_the_library():
    assert not PROPOSED_UNITS & set(USD)
    assert set(VIRTUAL) | {"VSF", "serVSF"} == PROPOSED_UNITS
    # the family of the datamodel said so already: now the two agree
    assert PROPOSED_UNITS == classification.VIRTUAL_US_TYPES


def _study(tmp_path, *types):
    g = Graph(graph_id="cid7")
    for t in types:
        g.add_node(get_stratigraphic_node_class(t)(t, t, description="x"))
        g.add_node(PropertyNode("p-" + t, "existence", value="the drawing of 1764"))
        g.add_edge("h-" + t, t, "p-" + t, "has_property")
    from s3dgraphy.nodes.extractor_node import ExtractorNode
    g.add_node(ExtractorNode("x", "D.01.01", description="read in the drawing"))
    for t in types:
        g.add_edge("d-" + t, "p-" + t, "x", "has_data_provenance")
    path = tmp_path / "g.ttl"
    exporter = RDFExporter(str(path))
    exporter.export_single_graph(g)
    return path, rdflib.Graph().parse(str(path)), lambda i: exporter._node_iri("cid7", i)


@pytest.mark.parametrize("kind", ["USD", "serUSD", "USVs", "USVn", "VSF", "US"])
def test_the_existence_of_a_unit(tmp_path, kind):
    """Of a hypothesized unit the belief holds the unit; of a documented one, and
    of an observed one, a proposition about it, which keeps the words."""
    _path, store, n = _study(tmp_path, kind)
    held = [o for o in store.objects(None, INF.J4_that)]
    about = [p for p in held if (p, INF.J30_has_domain, n(kind)) in store]
    if kind in PROPOSED_UNITS:
        assert n(kind) in held and not about
    else:
        assert n(kind) not in held and len(about) == 1
        assert str(store.value(about[0], INF.J31_has_range)) == "the drawing of 1764"


@pytest.mark.parametrize("kind", USD)
def test_the_types_written_and_the_way_back(tmp_path, kind):
    path, store, n = _study(tmp_path, kind)
    types = set(store.objects(n(kind), RDF.type))
    assert USD[kind] in types and EM.VirtualSU not in types and I4 not in types
    if kind == "USD":
        assert A8 in types

    def read(p):
        g = RDFImporter().parse(str(p))[0]
        return (sorted((x.node_id, x.node_type, x.name) for x in g.nodes),
                sorted((e.edge_source, e.edge_type, e.edge_target) for e in g.edges))
    new = read(path)
    assert (kind, kind, kind) in new[0]
    # the same file as dev252 wrote it: the old type, the belief on the unit
    for i17 in list(store.subjects(INF.J30_has_domain, n(kind))):
        for belief in list(store.subjects(INF.J4_that, i17)):
            store.remove((belief, INF.J4_that, i17))
            store.add((belief, INF.J4_that, n(kind)))
        store.remove((i17, None, None))
    if kind == "USD":
        store.remove((n(kind), RDF.type, A8))
        store.add((n(kind), RDF.type, EM.VirtualSU))
    old = tmp_path / "old.ttl"
    store.serialize(str(old), format="turtle")
    assert read(old) == new
