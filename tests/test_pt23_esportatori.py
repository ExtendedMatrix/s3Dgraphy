"""MICRO-PT23 §2–§3 (E.D., 8 Dec 2026: «procedi con tutto») — the two exporters.

§2 em.json: the EMPTY value of a field read from a table (``record_field``, e.g. AREA of
``sond.C.PMT_S5`` in the Amba table) stays ``''`` through the round trip, also when the
graph was itself read from an em.json (it came back as None: the exporter took ``''`` for
a class default). Every other empty lifted attribute keeps the old rule (left out).

§3 RDF: ``absolute_position`` (ONE value [E, N], ``data.crs``) carries its CRS on the road
the footprint and the 3D readings already take: ``geo:hasGeometry → geo:asWKT "<CRS IRI>
POINT (E N)"``; the CRS is the node's ``data.crs``, else the one the graph declares (its
geo_position EPSG); with neither, no geometry. The importer gives ``data.crs`` back
(PT19 §8b)."""
from __future__ import annotations

import json

import pytest

from s3dgraphy import readings as R
from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.geometry.wkt import WktError, position_to_wkt, wkt_point
from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.geo_position_node import GeoPositionNode
from s3dgraphy.nodes.property_node import PropertyNode

CRS = "EPSG:3004"
EPSG_IRI = "http://www.opengis.net/def/crs/EPSG/0/"


def _bench(epsg=None):
    """Two records of a table: one with AREA and CAMPAGNA filled, one with AREA
    empty (the cell there, nothing in it) — the shape of the Amba table."""
    g = Graph("PT23", name="banco PT23")
    if epsg is not None:
        geo = next((n for n in g.nodes if n.node_type == "geo_position"), None)
        if geo is None:
            geo = GeoPositionNode("geo_PT23")
            g.add_node(geo)
        geo.data.update({"epsg": epsg, "shift_x": 0.0, "shift_y": 0.0, "shift_z": 0.0, "rotation": 0})
    for doc, area, camp in (("sond.C.C04", "Sannio", "2006-2007"), ("sond.C.PMT_S5", "", "2010")):
        g.add_node(DocumentNode(doc, doc.split(".", 1)[1]))
        R.set_head(g, doc, position=[2313319.57, 4640069.51, 34.62], crs=CRS,
                   fields={"AREA": area, "CAMPAGNA": camp})
    return g


def _field(g, doc, name):
    return g.find_node_by_id(f"{doc}.field.{name}")


def _round(g):
    back, _w = parse_emjson(json.loads(json.dumps(build_emjson(g))))
    return back


# ── §2 em.json: '' stays '' ─────────────────────────────────────────────────

def test_the_bench_has_an_empty_field():
    g = _bench()
    p = _field(g, "sond.C.PMT_S5", "AREA")
    assert p is not None and p.property_type == "record_field" and p.value == ""


def test_an_empty_field_survives_two_round_trips():
    g = _bench()
    once = _round(g)
    twice = _round(once)                 # the graph read from an em.json, written again
    for gg in (once, twice):
        assert _field(gg, "sond.C.PMT_S5", "AREA").value == ""
        assert _field(gg, "sond.C.C04", "AREA").value == "Sannio"
        assert _field(gg, "sond.C.PMT_S5", "CAMPAGNA").value == "2010"
    # the head reads the fields as they were
    assert R.head_of(twice, "sond.C.PMT_S5")["fields"]["AREA"] == ""


def test_the_written_file_says_the_empty_value():
    once = _round(_bench())
    doc = build_emjson(once)
    nodes = doc["graph"]["nodes"]
    rows = [n for n in (nodes if isinstance(nodes, list) else nodes.values())
            if isinstance(n, dict) and n.get("id") == "sond.C.PMT_S5.field.AREA"]
    assert rows and rows[0]["data"]["value"] == ""


def test_other_empty_values_keep_the_old_rule():
    """'' on any other property (not read from a table) is still «not set»: left
    out of the file, as before (GraphML imports and old documents rely on it)."""
    g = Graph("PT23b")
    g.add_node(PropertyNode("p1", "note", value="", property_type="string"))
    once = _round(g)
    doc = build_emjson(once)
    nodes = doc["graph"]["nodes"]
    row = next(n for n in (nodes if isinstance(nodes, list) else nodes.values())
               if isinstance(n, dict) and n.get("id") == "p1")
    assert "value" not in (row.get("data") or {})


# ── §3 RDF: absolute_position with its CRS ─────────────────────────────────

def test_the_wkt_of_a_position():
    assert position_to_wkt([2313319.57, 4640069.51], CRS) == f"<{EPSG_IRI}3004> POINT (2313319.57 4640069.51)"
    assert position_to_wkt([1, 2, 3.5], CRS).endswith("POINT Z (1 2 3.5)")
    assert wkt_point(f"<{EPSG_IRI}3004> POINT (2313319.57 4640069.51)") == (CRS, [2313319.57, 4640069.51])
    assert wkt_point(f"<{EPSG_IRI}3004> POINT Z (1 2 3)") == (CRS, [1.0, 2.0, 3.0])
    with pytest.raises(WktError):
        position_to_wkt([1], CRS)
    with pytest.raises(WktError):
        wkt_point("LINESTRING Z (1 2 3, 4 5 6)")


def _rdf(g, tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    out = RDFExporter(str(tmp_path / "pt23.ttl"), format="turtle").export_single_graph(g)
    tg = rdflib.Graph()
    tg.parse(out, format="turtle")
    return out, tg, rdflib


def _wkts_of(tg, rdflib, suffix):
    GEO = rdflib.Namespace("http://www.opengis.net/ont/geosparql#")
    out = []
    for s, _p, geom in tg.triples((None, GEO.hasGeometry, None)):
        if str(s).endswith(suffix):
            out += [str(o) for o in tg.objects(geom, GEO.asWKT)]
    return out


def test_rdf_carries_the_crs_of_the_position(tmp_path):
    g = _bench()
    out, tg, rdflib = _rdf(g, tmp_path)
    wkts = _wkts_of(tg, rdflib, "sond.C.C04.head.absolute_position")
    assert wkts == [f"<{EPSG_IRI}3004> POINT (2313319.57 4640069.51)"]
    from s3dgraphy.importer.rdf_importer import import_rdf
    graphs, _ = import_rdf(out, fmt="turtle")
    back = next(n for gg in graphs for n in gg.nodes if n.node_id == "sond.C.C04.head.absolute_position")
    assert (back.data or {}).get("crs") == CRS


def test_rdf_takes_the_declared_crs_when_the_node_has_none(tmp_path):
    g = _bench(epsg=6708)
    p = g.find_node_by_id("sond.C.C04.head.absolute_position")
    p.data.pop("crs", None)
    _out, tg, rdflib = _rdf(g, tmp_path)
    assert _wkts_of(tg, rdflib, "sond.C.C04.head.absolute_position") == [
        f"<{EPSG_IRI}6708> POINT (4640069.51 2313319.57)"]      # north first: MICRO-CRS2
    # a node with its own CRS keeps it, the declared one does not override
    assert _wkts_of(tg, rdflib, "sond.C.PMT_S5.head.absolute_position")[0].startswith(f"<{EPSG_IRI}3004>")


def test_rdf_asserts_no_crs_nobody_declared(tmp_path):
    g = _bench()
    for doc in ("sond.C.C04", "sond.C.PMT_S5"):
        g.find_node_by_id(f"{doc}.head.absolute_position").data.pop("crs", None)
    if any(n.node_type == "geo_position" and (n.data or {}).get("epsg") for n in g.nodes):
        pytest.skip("this graph declares a CRS by default")
    _out, tg, rdflib = _rdf(g, tmp_path)
    assert _wkts_of(tg, rdflib, "head.absolute_position") == []
