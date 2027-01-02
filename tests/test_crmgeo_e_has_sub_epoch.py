"""CRMgeo as it is served, and the direction of has_sub_epoch
(MICRO «CRMgeo dichiarato com'è servito, e il verso di has_sub_epoch»,
decisions of E.D. 25 Dec 2026, 01:31).

1. The namespace the library writes, http://www.cidoc-crm.org/extensions/crmgeo/,
   serves CRMgeo 2.0.1 (the registry, 18 Dec 2026): both datamodels declare that
   version, and every crmgeo: IRI they write is alive in it. CRMgeo is a member
   of the CIDOC family like the others (E.D., 25 Dec 2026, 07:36: «non voglio
   limitare crmgeo by design adesso che accetto tutto cidoc»): it is used wherever
   its class or property is the right one, so the tests check that what is written
   is alive, not how much of it there is.

2. ``has_sub_epoch`` runs mother epoch → phase. Its core projection is
   ``crm:P10i_contains``, the same direction as the edge (no ``rdf_subject``);
   ``em:hasSubEpoch rdfs:subPropertyOf crm:P10i_contains``. The working graph
   (em.json, GraphML) does not change. RDF written by older versions — <parent>
   P10 <sub> before connections 1.6.49, <sub> P10 <parent> from 1.6.49 to 1.6.82
   — still reads right, and the reader says which writer it recognised.
"""

import json
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")

from s3dgraphy import cidoc_registry as cr
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes import StratigraphicUnit
from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.exporter.rdf_exporter import RDFExporter
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.importer.rdf_importer import import_rdf

CONF = Path(__file__).resolve().parent.parent / "src" / "s3dgraphy" / "JSON_config"
CRM = "http://www.cidoc-crm.org/cidoc-crm/"
EM = "https://w3id.org/em/ontology#"
P10 = CRM + "P10_falls_within"
P10I = CRM + "P10i_contains"
HAS_SUB = EM + "hasSubEpoch"


def _dm(name):
    return json.loads((CONF / name).read_text(encoding="utf-8"))


# ── 1 · CRMgeo ──────────────────────────────────────────────────────────────

def _registry_version():
    return json.loads((CONF / "cidoc_registry" / "crmgeo.generated.json")
                      .read_text(encoding="utf-8"))["version"]


@pytest.mark.parametrize("name", ["s3Dgraphy_node_datamodel.json",
                                  "s3Dgraphy_connections_datamodel.json"])
def test_crmgeo_is_declared_as_the_registry_serves_it(name):
    declared = _dm(name)["referenced_ontology_versions"]["CRMgeo"]["version"]
    assert _registry_version() == "2.0.1"
    assert declared == _registry_version()


def test_no_crmgeo_iri_of_the_datamodels_is_dead():
    geo = [r for r in cr.audit_datamodel()
           if "crmgeo" in str(r.get("value")) or "crmgeo" in str(r.get("compact"))]
    assert geo, "the datamodels still write crmgeo: terms"
    assert all(r["status"] == "ok" for r in geo), geo
    # no closed list of allowed CRMgeo terms: a new use is welcome if it is alive


def test_em_ttl_crmgeo_terms_are_alive():
    # the IRIs em.ttl states, not the names its comments quote
    store = rdflib.Graph()
    store.parse(str(CONF / "em.ttl"), format="turtle")
    ns = "http://www.cidoc-crm.org/extensions/crmgeo/"
    used = {str(t)[len(ns):] for triple in store for t in triple
            if isinstance(t, rdflib.URIRef) and str(t).startswith(ns)}
    used.discard("")          # the owl:imports of the namespace itself
    assert used, "em.ttl states no crmgeo: IRI"
    for local in used:
        assert cr.exists(f"crmgeo:{local}"), local


def test_has_geoposition_names_no_extension_it_does_not_have():
    # extension_name was a CRMgeo label with no extension behind it; that alone
    # is why it is null (not a rule against CRMgeo, E.D. 25 Dec 2026, 07:36)
    m = _dm("s3Dgraphy_connections_datamodel.json")["edge_types"]["has_geoposition"]["mapping"]
    assert m["cidoc"] == "P53_has_former_or_current_location"
    assert m["extension_mapping"] is None and m["extension_name"] is None


# ── 2 · has_sub_epoch ───────────────────────────────────────────────────────

def test_the_mapping_runs_the_edge_way():
    m = _dm("s3Dgraphy_connections_datamodel.json")["edge_types"]["has_sub_epoch"]["mapping"]
    assert m["cidoc"] == "P10i_contains"
    assert "rdf_subject" not in m
    assert m["extension_mapping"] == "em:hasSubEpoch"
    assert cr.exists("crm:P10i_contains")


def test_em_ttl_has_sub_epoch_is_a_p10i():
    store = rdflib.Graph()
    store.parse(str(CONF / "em.ttl"), format="turtle")
    supers = set(store.objects(rdflib.URIRef(HAS_SUB), rdflib.RDFS.subPropertyOf))
    assert supers == {rdflib.URIRef(P10I)}


def _periodised(graph_id="ep"):
    g = Graph(graph_id=graph_id)
    g.add_node(EpochNode("EP", "Roman", -100, 400))
    g.add_node(EpochNode("PH1", "Early Roman", -100, 100))
    g.add_node(EpochNode("PH2", "Late Roman", 100, 400))
    g.add_node(EpochNode("PH2a", "Late Roman a", 100, 250))
    g.add_node(StratigraphicUnit(node_id="US1", name="US1", description=""))
    g.add_edge("s1", "EP", "PH1", "has_sub_epoch")
    g.add_edge("s2", "EP", "PH2", "has_sub_epoch")
    g.add_edge("s3", "PH2", "PH2a", "has_sub_epoch")
    g.add_edge("f1", "US1", "PH1", "has_first_epoch")
    return g


def _local(term):
    return str(term).rsplit("/", 1)[-1]


def _node_triples(path):
    store = rdflib.Graph()
    store.parse(str(path), format="turtle")
    return {(_local(s), str(p), _local(o)) for s, p, o in store
            if "/node/" in str(s) and "/node/" in str(o)}


def _edges(graph):
    return sorted((e.edge_source, e.edge_type, e.edge_target)
                  for e in graph.edges)


def _export(graph, path):
    RDFExporter(str(path), format="turtle").export_single_graph(graph)
    return path


def test_the_mother_contains_the_phase(tmp_path):
    triples = _node_triples(_export(_periodised(), tmp_path / "ep.ttl"))
    for parent, sub in (("EP", "PH1"), ("EP", "PH2"), ("PH2", "PH2a")):
        assert (parent, P10I, sub) in triples
        assert (parent, HAS_SUB, sub) in triples
        assert (sub, P10, parent) not in triples
        assert (parent, P10, sub) not in triples
    # has_first_epoch: the genesis of the unit falls within the epoch, not the
    # unit (MICRO-CID8, E.D. 29 Dec 2026)
    assert ("US1", P10, "PH1") not in triples
    assert ("US1", "https://w3id.org/em/ontology#firstAttestedInEpoch", "PH1") in triples


def test_round_trip_emjson_rdf_emjson(tmp_path):
    graph = parse_emjson(build_emjson(_periodised()))[0]
    graphs, warnings = import_rdf(str(_export(graph, tmp_path / "rt.ttl")))
    back = parse_emjson(build_emjson(graphs[0]))[0]
    assert _edges(back) == _edges(graph)
    assert not [w for w in warnings if "sub-epoch" in w or "has_sub_epoch" in w]


def test_the_working_graph_does_not_change():
    doc = build_emjson(_periodised())
    assert "P10" not in json.dumps(doc)
    subs = sorted((e["source"], e["target"]) for e in _iter_edges(doc))
    assert subs == [("EP", "PH1"), ("EP", "PH2"), ("PH2", "PH2a")]


def _iter_edges(doc):
    def walk(x):
        if isinstance(x, dict):
            if x.get("edge_type") == "has_sub_epoch":
                yield x
            for v in x.values():
                yield from walk(v)
        elif isinstance(x, list):
            for v in x:
                yield from walk(v)
    return list(walk(doc))


def test_crm_only_reads_from_p10i_alone(tmp_path):
    path = _export(_periodised("crm"), tmp_path / "crm.ttl")
    store = rdflib.Graph()
    store.parse(str(path), format="turtle")
    store.remove((None, rdflib.URIRef(HAS_SUB), None))
    store.serialize(str(path), format="turtle")
    graphs, warnings = import_rdf(str(path))
    assert _edges(graphs[0]) == _edges(_periodised("crm"))
    assert not [w for w in warnings if "sub-epoch" in w]


def _older(tmp_path, generation, with_extension):
    """An RDF as an older writer left it: P10i replaced by P10, <parent> P10
    <sub> before 1.6.49 ('old'), <sub> P10 <parent> from 1.6.49 ('mid')."""
    path = tmp_path / f"{generation}_{with_extension}.ttl"
    _export(_periodised(generation), path)
    store = rdflib.Graph()
    store.parse(str(path), format="turtle")
    for s, p, o in list(store.triples((None, rdflib.URIRef(P10I), None))):
        store.remove((s, p, o))
        if generation == "old":
            store.add((s, rdflib.URIRef(P10), o))
        else:
            store.add((o, rdflib.URIRef(P10), s))
    if not with_extension:
        store.remove((None, rdflib.URIRef(HAS_SUB), None))
    store.serialize(str(path), format="turtle")
    return path


@pytest.mark.parametrize("generation,marker", [("old", "before 1.6.49"),
                                               ("mid", "1.6.49 to 1.6.82")])
@pytest.mark.parametrize("with_extension", [True, False])
def test_older_rdf_reads_right_and_says_so(tmp_path, generation, marker,
                                           with_extension):
    path = _older(tmp_path, generation, with_extension)
    graphs, warnings = import_rdf(str(path))
    assert _edges(graphs[0]) == _edges(_periodised(generation))
    said = [w for w in warnings if "has_sub_epoch" in w and marker in w]
    assert len(said) == 3, warnings
    assert not [w for w in warnings if "matches no edge type" in w]
