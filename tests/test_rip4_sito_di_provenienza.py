"""MICRO-RIP4 (3) · the name of the site a resource comes from.

ResourceNode.properties.origin_site (data.origin_site, em:originSite), nodes
1.6.92, em.ttl 1.6.52: the name beside the fence scope (other-HDT says only
that the site is another). Written only when known: not known stays not known.
"""

from __future__ import annotations

import json
import os
import tempfile

from rdflib import Graph as RDFGraph, Literal, Namespace, URIRef
from rdflib.namespace import OWL, RDF

from s3dgraphy.graph import Graph
from s3dgraphy.nodes.resource_node import ResourceNode

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "..", "src", "s3dgraphy", "JSON_config")
EM = Namespace("https://w3id.org/extendedmatrix/ontology/em#")


def _datamodel():
    with open(os.path.join(CFG, "s3Dgraphy_node_datamodel.json"), encoding="utf-8") as fh:
        return json.load(fh)


def test_the_datamodel_declares_it_with_its_mapping():
    dm = _datamodel()
    assert dm["s3Dgraphy_data_model_version"] == "1.6.108"
    p = dm["reference_nodes"]["ResourceNode"]["properties"]["origin_site"]
    assert p["kind"] == "node_element"
    assert p["em_json"] == "data.origin_site"
    assert p["rdf"] == "em:originSite"
    assert "other-HDT" in p["note"] and "E27_Site" in p["note"]
    assert "v1.6.92 (26 Dec 2026, MICRO-RIP4" in dm["description"]  # cumulative since 1.6.93
    assert "Before: v1.6.91" in dm["description"]
    assert dm["referenced_ontology_versions"]["CRMem"]["version"] == "1.6.62"


def _em_ttl():
    g = RDFGraph()
    g.parse(os.path.join(CFG, "em.ttl"), format="turtle")
    return g


def test_em_ttl_declares_em_origin_site():
    g = _em_ttl()
    ns = next(str(n) for p, n in g.namespaces() if p == "em")
    term = URIRef(ns + "originSite")
    assert (term, RDF.type, OWL.DatatypeProperty) in g
    onto = next(g.subjects(RDF.type, OWL.Ontology))
    assert str(next(g.objects(onto, OWL.versionInfo))) == "1.6.62"


def _resource(site=None, scope="other-HDT"):
    g = Graph(graph_id="g")
    r = ResourceNode(node_id="res1", name="Temple model", url="https://example.org/t.glb",
                     scope=scope)
    if site is not None:
        r.data["origin_site"] = site
    g.add_node(r)
    return g


def _roundtrip_rdf(graph):
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "g.ttl")
        RDFExporter(path, format="turtle").export_single_graph(graph)
        ttl = open(path, encoding="utf-8").read()
        graphs = RDFImporter().parse(path)
    return ttl, graphs[0]


def test_it_goes_to_rdf_and_comes_back():
    ttl, back = _roundtrip_rdf(_resource("Sarmizegetusa"))
    assert "originSite" in ttl and "Sarmizegetusa" in ttl
    node = back.find_node_by_id("res1")
    assert node.data["origin_site"] == "Sarmizegetusa"
    assert node.data["scope"] == "other-HDT"


def test_not_known_stays_not_known():
    ttl, back = _roundtrip_rdf(_resource(None))
    assert "originSite" not in ttl
    assert "origin_site" not in back.find_node_by_id("res1").data
    ttl, _ = _roundtrip_rdf(_resource("   "))
    assert "originSite" not in ttl


def test_it_travels_in_the_em_json():
    from s3dgraphy.container import build_container, container_of, parse_container
    doc = build_container(container_of(_resource("Sarmizegetusa")))
    c, _ = parse_container(json.loads(json.dumps(doc)))
    assert c.active().find_node_by_id("res1").data["origin_site"] == "Sarmizegetusa"


def test_the_shelf_entry_carries_it_and_only_when_given():
    from s3dgraphy.shelf.core import add_to_shelf, new_shelf
    shelf = new_shelf()
    e = add_to_shelf(shelf, "https://example.org/t.glb", resource_id="r1",
                     scope="other-HDT", origin_site=" Sarmizegetusa ")
    assert e["origin_site"] == "Sarmizegetusa" and e["scope"] == "other-HDT"
    e2 = add_to_shelf(shelf, "https://example.org/u.glb", resource_id="r2", scope="other-HDT")
    assert "origin_site" not in e2
    e3 = add_to_shelf(shelf, "https://example.org/v.glb", resource_id="r3", origin_site="")
    assert "origin_site" not in e3


def test_the_copy_into_the_corpus_keeps_it():
    from s3dgraphy.dtc.corpus import mirror_resource, new_corpus
    g = _resource("Sarmizegetusa")
    corpus = new_corpus()
    leaf = mirror_resource(corpus, g.find_node_by_id("res1"))
    assert leaf.data["origin_site"] == "Sarmizegetusa"
