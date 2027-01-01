"""MICRO-SMK5 (E.D., 1 Jan 2027, 19:35: «sì al MICRO», domanda 2 di SMK4) · the
cubic metres and the feet leave with their standard QUDT name: m3, cm3, mm3 →
unit:M3, unit:CentiM3, unit:MilliM3; ft, ft2, ft3 → unit:FT, unit:FT2, unit:FT3
(names checked on http://qudt.org/vocab/unit/ on 1 Jan 2027). Before they left
as s3d:unit_<u>. The importer reads the same IRIs back as the same units, so
em.json → RDF → em.json is the same for a volume in cm3 and a length in ft."""
import json

import pytest

rdflib = pytest.importorskip("rdflib")
from rdflib import Namespace, RDF, RDFS  # noqa: E402
from rdflib.namespace import DCTERMS  # noqa: E402

from s3dgraphy import api  # noqa: E402
from s3dgraphy.exporter.rdf_exporter import MEASURE_UNIT_IRI, QUDT_UNIT, RDFExporter  # noqa: E402
from s3dgraphy.graph import Graph  # noqa: E402
from s3dgraphy.importer.rdf_importer import RDFImporter  # noqa: E402
from s3dgraphy.nodes.property_node import PropertyNode  # noqa: E402
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit  # noqa: E402
from s3dgraphy.quantities import declare_graph_unit  # noqa: E402

CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
QUDT = "http://qudt.org/vocab/unit/"

NEW = {"m3": "M3", "cm3": "CentiM3", "mm3": "MilliM3", "ft": "FT", "ft2": "FT2", "ft3": "FT3"}


def _graph(props, unit=None):
    g = Graph(graph_id="smk5")
    g.add_node(StratigraphicUnit(node_id="US1", name="US1", description="a pit"))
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


def _units(store, node_id):
    ref = next(s for s, o in store.subject_objects(DCTERMS.identifier) if str(o) == node_id)
    return {str(u) for u in store.objects(ref, CRM.P91_has_unit)}


def _doc(g):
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


@pytest.mark.parametrize("short,local", sorted(NEW.items()))
def test_the_table_has_the_qudt_name(short, local):
    assert MEASURE_UNIT_IRI[short] == QUDT_UNIT[local]
    assert str(MEASURE_UNIT_IRI[short]) == QUDT + local


def test_the_old_units_did_not_move():
    old = {"m": "M", "cm": "CentiM", "mm": "MilliM", "km": "KiloM",
           "m2": "M2", "cm2": "CentiM2", "mm2": "MilliM2", "km2": "KiloM2"}
    for short, local in old.items():
        assert str(MEASURE_UNIT_IRI[short]) == QUDT + local


def test_a_volume_written_leaves_with_its_qudt_iri(tmp_path):
    g = _graph([("v", "volume", "1200", "cm3"), ("v2", "volume", "5", "mm3"),
                ("l", "length", "12", "ft"), ("a", "area", "40", "ft2"), ("c", "volume", "9", "ft3")])
    _, s = _export(g, tmp_path)
    assert _units(s, "v") == {QUDT + "CentiM3"}
    assert _units(s, "v2") == {QUDT + "MilliM3"}
    assert _units(s, "l") == {QUDT + "FT"}
    assert _units(s, "a") == {QUDT + "FT2"}
    assert _units(s, "c") == {QUDT + "FT3"}
    # still an E58 labelled with the unit as written; no s3d:unit_ left for them
    u = rdflib.URIRef(QUDT + "CentiM3")
    assert (u, RDF.type, CRM.E58_Measurement_Unit) in s and str(s.value(u, RDFS.label)) == "cm3"
    assert not [o for o in s.objects(None, CRM.P91_has_unit) if "unit_" in str(o)]


def test_a_volume_without_unit_leaves_in_cubic_metres(tmp_path):
    _, s = _export(_graph([("v", "volume", "3", None)]), tmp_path)
    assert _units(s, "v") == {QUDT + "M3"}


def test_a_graph_in_feet(tmp_path):
    g = _graph([("h", "height", "7", None), ("a", "area", "40", None), ("v", "volume", "3", None)], "ft")
    _, s = _export(g, tmp_path)
    assert (_units(s, "h"), _units(s, "a"), _units(s, "v")) == ({QUDT + "FT"}, {QUDT + "FT2"}, {QUDT + "FT3"})
    back = RDFImporter().parse(_export(g, tmp_path, "b.ttl")[0])[0]
    assert all("unit" not in back.find_node_by_id(n).data for n in ("h", "a", "v"))
    assert _doc(back) == _doc(g)


@pytest.mark.parametrize("unit,other", [(None, "mm3"), ("cm", "m3")])
def test_em_json_rdf_em_json_is_the_same(tmp_path, unit, other):
    """A volume in cm3 (a graph in metres) and a length in ft come back as they
    were written; in a graph in cm the volume that differs is another one (a
    "cm3" there needs no saying and does not come back: SMK4, domanda 1)."""
    vol = "cm3" if unit is None else other
    g = _graph([("v", "volume", "1200", vol), ("l", "length", "12", "ft"),
                ("o", "volume", "2", other), ("v0", "volume", "3", None)], unit)
    before = _doc(g)
    out, _ = _export(g, tmp_path)
    back = RDFImporter().parse(out)[0]
    assert back.find_node_by_id("v").data["unit"] == vol
    assert back.find_node_by_id("l").data["unit"] == "ft"
    assert "unit" not in back.find_node_by_id("v0").data
    assert _doc(back) == before


def test_cubic_metres_written_in_a_graph_in_metres_do_not_come_back(tmp_path):
    # E.D., 19:35 (SMK4, domanda 1): left as it is; now with unit:M3 too
    out, s = _export(_graph([("m", "volume", "2", "m3"), ("v0", "volume", "3", None)]), tmp_path)
    assert _units(s, "m") == _units(s, "v0") == {QUDT + "M3"}
    assert "unit" not in RDFImporter().parse(out)[0].find_node_by_id("m").data


def test_a_measured_length_in_feet_comes_back(tmp_path):
    """The E54 of a measured line (_emit_measure ↔ _measure_data) reads the
    same table: unit:FT comes back as "ft"."""
    from s3dgraphy.importer import rdf_importer
    store = rdflib.Graph()
    ref = rdflib.URIRef("https://w3id.org/em/id/x/region")
    dim = rdflib.URIRef(str(ref) + "/length")
    store.add((ref, CRM.P43_has_dimension, dim))
    store.add((dim, CRM.P2_has_type, rdflib.Literal("length")))
    store.add((dim, CRM.P90_has_value, rdflib.Literal(12.0)))
    store.add((dim, CRM.P91_has_unit, MEASURE_UNIT_IRI["ft"]))
    out = rdf_importer.RDFImporter()._measure_data(store, ref, "x")
    assert out["length"] == 12.0 and out["unit"] == "ft"
