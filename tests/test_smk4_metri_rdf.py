"""MICRO-SMK4 (E.D., 1 Jan 2027, 18:18: «sì alla proposta 1 di SMK3») · the metres
by default are seen in RDF: crm:P91_has_unit with the unit of the graph on every E54
of a quale with a default_unit that carries no unit written; em:measureUnit on the
GeoPositionNode when the graph declares one; the importer does not read that P91
back as data.unit, so em.json → RDF → em.json gives the same em.json."""
import json

import pytest

rdflib = pytest.importorskip("rdflib")
from rdflib import Namespace, RDF, RDFS, OWL, Literal  # noqa: E402

from s3dgraphy import api  # noqa: E402
from s3dgraphy.exporter.rdf_exporter import MEASURE_UNIT_IRI, RDFExporter  # noqa: E402
from s3dgraphy.graph import Graph  # noqa: E402
from s3dgraphy.importer.rdf_importer import RDFImporter  # noqa: E402
from s3dgraphy.nodes.property_node import PropertyNode  # noqa: E402
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit  # noqa: E402
from s3dgraphy.quantities import declare_graph_unit, graph_unit  # noqa: E402
from s3dgraphy.value_range import set_range  # noqa: E402

CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")


def _graph(unit=None):
    g = Graph(graph_id="smk4")
    g.add_node(StratigraphicUnit(node_id="US1", name="US1", description="a wall"))
    props = [("h", "height", "2.1", None), ("a", "area", "14.5", None), ("v", "volume", "3", None),
             ("w", "width", "600", "mm"), ("kg", "weight", "12", "kg")]
    for nid, quale, value, u in props:
        p = PropertyNode(node_id=nid, name=quale, property_type=quale, value=value, description="")
        if u:
            p.data["unit"] = u
        g.add_node(p)
        g.add_edge(f"e_{nid}", "US1", nid, "has_property")
    if unit:
        declare_graph_unit(g, unit)
    return g


def _export(g, tmp_path, name="g.ttl"):
    out = RDFExporter(str(tmp_path / name), mode="round_trip").export_single_graph(g)
    return out, rdflib.Graph().parse(out)


def _iri_of(store, node_id):
    from rdflib.namespace import DCTERMS
    return next(s for s, o in store.subject_objects(DCTERMS.identifier) if str(o) == node_id)


def _units(store, node_id):
    return {str(u) for u in store.objects(_iri_of(store, node_id), CRM.P91_has_unit)}


def _doc(g):
    """The em.json of ``g``, edges by (type, source, target): the RDF round trip
    mints its own edge ids (before this MICRO too)."""
    d = json.loads(json.dumps(api.graph_to_emjson(g), default=str, sort_keys=True))
    for gr in _graphs(d):
        gr["edges"] = sorted((e["edge_type"], e["source"], e["target"]) for e in gr.get("edges", []))
        gr["nodes"] = sorted(gr.get("nodes", []), key=lambda n: n["id"])
    return d


def _graphs(d):
    if isinstance(d, dict):
        if "nodes" in d and "edges" in d:
            yield d
        for v in d.values():
            yield from _graphs(v)
    elif isinstance(d, list):
        for v in d:
            yield from _graphs(v)


def test_a_value_without_unit_leaves_in_metres(tmp_path):
    _, s = _export(_graph(), tmp_path)
    assert _units(s, "h") == {str(MEASURE_UNIT_IRI["m"])}
    assert _units(s, "a") == {str(MEASURE_UNIT_IRI["m2"])}
    # m3 has no QUDT IRI in the table: the same s3d:unit_<u> a written m3 gets
    (v,) = _units(s, "v")
    assert v.endswith("unit_m3")
    # the unit written stays the only one; a quale without default_unit gets none
    assert _units(s, "w") == {str(MEASURE_UNIT_IRI["mm"])}
    assert len(_units(s, "kg")) == 1 and next(iter(_units(s, "kg"))).endswith("unit_kg")
    # a graph that says nothing: no em:measureUnit
    assert not [t for t in s if str(t[1]).endswith("measureUnit")]


def test_the_same_iri_as_a_unit_written(tmp_path):
    g = _graph()
    g.find_node_by_id("h").data["unit"] = "m"
    _, s = _export(g, tmp_path, "w.ttl")
    _, d = _export(_graph(), tmp_path, "d.ttl")
    assert _units(s, "h") == _units(d, "h")
    u = next(iter(d.objects(_iri_of(d, "h"), CRM.P91_has_unit)))
    assert (u, RDF.type, CRM.E58_Measurement_Unit) in d and str(d.value(u, RDFS.label)) == "m"


def test_a_graph_in_centimetres(tmp_path):
    g = _graph("cm")
    _, s = _export(g, tmp_path)
    assert _units(s, "h") == {str(MEASURE_UNIT_IRI["cm"])}
    assert _units(s, "a") == {str(MEASURE_UNIT_IRI["cm2"])}
    assert next(iter(_units(s, "v"))).endswith("unit_cm3")
    geo = _iri_of(s, f"geo_{g.graph_id}")
    assert [str(o) for o in s.objects(geo, None) if isinstance(o, Literal) and str(o) == "cm"]
    mu = [o for p, o in s.predicate_objects(geo) if str(p).endswith("measureUnit")]
    assert [str(o) for o in mu] == ["cm"]


def test_a_range_without_unit_leaves_in_metres(tmp_path):
    g = _graph()
    set_range(g.find_node_by_id("h"), min=2.7, max=3.2)
    _, s = _export(g, tmp_path)
    assert _units(s, "h") == {str(MEASURE_UNIT_IRI["m"])}


def test_a_legacy_units_key_is_not_overwritten_by_the_default(tmp_path):
    g = _graph()
    g.find_node_by_id("h").data["units"] = "cm"     # the plural of StratiMiner before 1.6.116
    _, s = _export(g, tmp_path)
    assert str(MEASURE_UNIT_IRI["m"]) not in _units(s, "h")


@pytest.mark.parametrize("unit", [None, "cm"])
def test_em_json_rdf_em_json_is_the_same(tmp_path, unit):
    g = _graph(unit)
    before = _doc(g)
    out, _ = _export(g, tmp_path)
    back = RDFImporter().parse(out)[0]
    assert graph_unit(back) == (unit or "m")
    assert "unit" not in back.find_node_by_id("h").data
    assert back.find_node_by_id("w").data["unit"] == "mm"
    assert _doc(back) == before


def test_a_p91_equal_to_the_graph_unit_comes_back_without_unit(tmp_path):
    # a unit written that needed no saying (metres in a graph in metres) is not
    # kept: data.unit only when it differs (MICRO-SMK3)
    g = _graph()
    g.find_node_by_id("h").data["unit"] = "m"
    out, _ = _export(g, tmp_path)
    back = RDFImporter().parse(out)[0]
    assert "unit" not in back.find_node_by_id("h").data
    # metres in a graph in centimetres are a unit that differs: they stay
    g = _graph("cm")
    g.find_node_by_id("h").data["unit"] = "m"
    out, _ = _export(g, tmp_path, "cm.ttl")
    assert RDFImporter().parse(out)[0].find_node_by_id("h").data["unit"] == "m"


def test_measure_unit_is_declared_in_em_ttl():
    from importlib import resources
    ttl = resources.files("s3dgraphy").joinpath("JSON_config/em.ttl").read_text("utf-8")
    o = rdflib.Graph().parse(data=ttl, format="turtle")
    EM = Namespace(next(str(n) for p, n in o.namespaces() if p == "em"))
    term = EM.measureUnit
    assert (term, RDF.type, OWL.DatatypeProperty) in o
    assert (term, RDFS.domain, EM.GeoPositionNode) in o
    assert {lab.language for lab in o.objects(term, RDFS.label)} == {"en", "it"}
    assert {c.language for c in o.objects(term, RDFS.comment)} == {"en", "it"}


def test_the_datamodel_maps_measure_unit():
    from s3dgraphy.datamodel import JSON_CONFIG
    dm = json.loads((JSON_CONFIG / "s3Dgraphy_node_datamodel.json").read_text("utf-8"))
    assert dm["reference_nodes"]["GeoPositionNode"]["properties"]["measure_unit"]["rdf"] == "em:measureUnit"
