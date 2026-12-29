"""MICRO-CRS2 — in RDF a WKT literal follows the axis order of the EPSG
register, as GeoSPARQL 1.1 asks, and says so with ``dcterms:conformsTo``; an RDF
without the sign is read east, north. The em.json does not change (E.D. 29 Dec
2026)."""
import json
import sys
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")
from rdflib import URIRef                                                # noqa: E402
from rdflib.namespace import DCTERMS, RDF                                # noqa: E402

from s3dgraphy import Graph, api                                         # noqa: E402
from s3dgraphy.exporter.rdf_control_points import CRM                    # noqa: E402
from s3dgraphy.exporter.rdf_exporter import RDFExporter                  # noqa: E402
from s3dgraphy.exporter.rdf_geometry import GEO, REGISTER_ORDER          # noqa: E402
from s3dgraphy.geometry.axis_order import (EAST_NORTH, NORTH_EAST, TABLE,  # noqa: E402
                                           axis_order, crs_of_literal, swap_axes)
from s3dgraphy.importer.rdf_importer import RDFImporter                  # noqa: E402
from s3dgraphy.nodes.annotation_region_node import AnnotationRegionNode  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(FIXTURES))
from crs2_make_dev251 import PLACES, make                                # noqa: E402

CODES = sorted(PLACES)
NORTH_FIRST = {"EPSG:3844", "EPSG:31700", "EPSG:6708", "EPSG:4326"}
OLD = FIXTURES / "crs2-rdf-dev251.ttl"


def _export(g, tmp_path):
    exp = RDFExporter(str(tmp_path / "g.ttl"), format="turtle")
    return Path(exp.export_single_graph(g)).read_text(encoding="utf-8"), exp.report


def _read(ttl):
    imp = RDFImporter()
    return imp.parse(ttl, fmt="turtle")[0], imp.warnings


def _literals(ttl):
    """(holder, literal) of every WKT literal that is on a geometry or a place."""
    s = rdflib.Graph().parse(data=ttl, format="turtle")
    out = [(h, str(o)) for p in (GEO.asWKT, CRM.P168_place_is_defined_by)
           for h, o in s.subject_objects(p)]
    return s, out


def _coordinates(g):
    """Every coordinate of the graph, with the system it is in."""
    n = g.find_node_by_id
    return {"pos": ([float(v) for v in _numbers(n("pos").value)], n("pos").data["crs"]),
            "foot": n("foot").value,
            "line": (n("line").coords, n("line").crs),
            "points": (n("points").coords, n("points").crs),
            "surface": (n("surface").coords, n("surface").rings, n("surface").crs),
            "set": ([(p["id"], p["world"]) for p in n("set").data["points"]], n("set").data["crs"])}


def _numbers(value):
    return json.loads(value) if isinstance(value, str) else value


# ── the order of the register ────────────────────────────────────────────────

@pytest.mark.parametrize("crs, order", [
    ("EPSG:3844", NORTH_EAST), ("EPSG:31700", NORTH_EAST), ("EPSG:6708", NORTH_EAST),
    ("EPSG:4326", NORTH_EAST), ("epsg:3035", NORTH_EAST), ("EPSG:32633", EAST_NORTH),
    ("EPSG:3004", EAST_NORTH), ("EPSG:7791", EAST_NORTH), ("EPSG:3857", EAST_NORTH),
    ("EPSG:4978", EAST_NORTH),                                # geocentric: X, Y, Z
    ("EPSG:3031", None), ("EPSG:2049", None), ("EPSG:5773", None),
    ("EPSG:999999", None), ("local", None), (None, None)])
def test_the_order_of_a_code(crs, order):
    assert axis_order(crs) == order


def test_the_table_is_the_register():
    """What pyproj says today, for the codes both know."""
    pytest.importorskip("pyproj")
    from s3dgraphy.tools.epsg_axis_order import register
    wrong = [c for c, order in register().items()
             if axis_order(f"EPSG:{c}") not in (order, None)]
    assert wrong == []
    from pyproj.database import get_database_metadata
    if json.loads(TABLE.read_text(encoding="utf-8"))["epsg_version"] == \
            get_database_metadata("EPSG.VERSION"):
        from s3dgraphy.tools.epsg_axis_order import build
        assert build() == json.loads(TABLE.read_text(encoding="utf-8"))


@pytest.mark.parametrize("a, b", [
    ("<x/3844> POINT (1.50 2)", "<x/3844> POINT (2 1.50)"),
    ("<x(1 2)> POINT Z (1 2 3)", "<x(1 2)> POINT Z (2 1 3)"),
    ("MULTIPOINT Z ((1 2 3), (4 5 6))", "MULTIPOINT Z ((2 1 3), (5 4 6))"),
    ("LINESTRING Z (1 2 3, -4 5e2 6)", "LINESTRING Z (2 1 3, 5e2 -4 6)"),
    ("POLYGON ((0 1, 2 3), (4 5,6 7))", "POLYGON ((1 0, 3 2), (5 4,7 6))"),
    ("MULTIPOLYGON Z (((1 2 3), (4 5 6)), ((7 8 9)))", "MULTIPOLYGON Z (((2 1 3), (5 4 6)), ((8 7 9)))"),
])
def test_two_numbers_are_exchanged_and_nothing_else(a, b):
    assert swap_axes(a) == b and swap_axes(b) == a


# ── writing ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("crs", CODES)
def test_every_literal_is_in_the_order_of_the_register_and_says_so(tmp_path, crs):
    ttl, report = _export(make(crs), tmp_path)
    s, found = _literals(ttl)
    assert len(found) == 7                  # position, footprint, three readings, two points
    e, n = PLACES[crs]
    first, second = (n, e) if crs in NORTH_FIRST else (e, n)
    for holder, literal in found:
        assert (holder, DCTERMS.conformsTo, REGISTER_ORDER) in s
        assert crs_of_literal(literal) == crs
        a, b = [float(v) for v in literal.split(">", 1)[1].split("(")[-1 if "POLYGON" not in literal
                else (3 if "MULTI" in literal else 2)].replace(",", " ").replace(")", " ").split()[:2]]
        assert abs(a - first) < 20 and abs(b - second) < 20, literal
    assert not report and report.sentence() == ""


@pytest.mark.parametrize("crs", CODES)
def test_an_engine_that_applies_the_register_finds_the_place(tmp_path, crs):
    """PROJ in the order of the authority on the literal, against PROJ told
    east, north on the graph."""
    pytest.importorskip("pyproj")
    from pyproj import Transformer
    ttl, _ = _export(make(crs), tmp_path)
    s, found = _literals(ttl)
    literal = next(w for h, w in found if str(h).endswith("/node/pos/geometry"))
    a, b = [float(v) for v in literal[literal.index("(") + 1:-1].split()]
    lat, lon = Transformer.from_crs(crs, "EPSG:4326").transform(a, b)
    want = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform(*PLACES[crs])
    assert (lon, lat) == pytest.approx(want)
    assert 41 < lat < 46 and 12 < lon < 23


def test_the_value_of_a_footprint_stays_east_north(tmp_path):
    g = make("EPSG:3844")
    ttl, _ = _export(g, tmp_path)
    s = rdflib.Graph().parse(data=ttl, format="turtle")
    foot = next(x for x in s.subjects(GEO.hasGeometry) if str(x).endswith("/node/foot"))
    p90 = str(s.value(foot, CRM.P90_has_value))
    assert p90 == g.find_node_by_id("foot").value
    assert str(s.value(s.value(foot, GEO.hasGeometry), GEO.asWKT)) == swap_axes(p90) != p90


def test_the_local_frame_has_no_sign(tmp_path):
    g = Graph("g")
    g.add_node(AnnotationRegionNode("r", "r", geometry_kind="line", coords=[[0, 1, 2], [3, 4, 5]]))
    ttl, report = _export(g, tmp_path)
    s, [(_h, literal)] = _literals(ttl)
    assert literal.endswith("LINESTRING Z (0 1 2, 3 4 5)")
    assert not list(s.triples((None, DCTERMS.conformsTo, None))) and not report.axis_order_unknown


def test_an_unknown_order_is_not_guessed_and_is_reported(tmp_path):
    g = Graph("g")
    g.add_node(AnnotationRegionNode("r", "r", geometry_kind="line", crs="EPSG:3031",
                                    coords=[[0, 1, 2], [3, 4, 5]]))
    ttl, report = _export(g, tmp_path)
    s, [(_h, literal)] = _literals(ttl)
    assert literal.endswith("LINESTRING Z (0 1 2, 3 4 5)")
    assert not list(s.triples((None, DCTERMS.conformsTo, None)))
    assert report.as_dict()["axis_order_unknown"] == {"EPSG:3031": 1}
    assert "1 geometry in EPSG:3031" in report.sentence()
    back, warnings = _read(ttl)
    assert back.find_node_by_id("r").coords == [[0, 1, 2], [3, 4, 5]] and not warnings


# ── and back ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("crs", CODES)
def test_the_whole_way_and_back(tmp_path, crs):
    g = make(crs)
    ttl, _ = _export(g, tmp_path)
    back, warnings = _read(ttl)
    assert _coordinates(back) == _coordinates(g)
    assert warnings == []
    again, _ = _export(back, tmp_path)
    # but the position: its value comes back as the text of the list, not as
    # the list, so a second export has no geometry for it (so it was in dev251)
    first = [x for x in _literals(ttl)[1] if not str(x[0]).endswith("/node/pos/geometry")]
    assert sorted(_literals(again)[1]) == sorted(first)


@pytest.mark.parametrize("crs", CODES)
def test_the_em_json_holds_east_north(tmp_path, crs):
    g = make(crs)
    doc = json.loads(json.dumps(api.graph_to_emjson(g)))
    assert _coordinates(api.load_emjson(doc)[0]) == _coordinates(g)
    back, _ = _read(api.emjson_to_ttl(doc))
    assert _coordinates(back) == _coordinates(g)


def test_an_rdf_of_dev251_is_read_as_it_was_written():
    ttl = OLD.read_text(encoding="utf-8")
    assert "conformsTo" not in ttl
    back, warnings = _read(ttl)
    assert _coordinates(back) == _coordinates(make("EPSG:3844"))
    # one sentence for the five geometries whose numbers come from the WKT
    [w] = warnings
    assert w.startswith("5 geometries in EPSG:3844 read as east, north")


def test_without_the_sign_and_east_first_there_is_nothing_to_say(tmp_path):
    ttl, _ = _export(make("EPSG:32633"), tmp_path)
    s = rdflib.Graph().parse(data=ttl, format="turtle")
    s.remove((None, DCTERMS.conformsTo, None))
    back, warnings = _read(s.serialize(format="turtle"))
    assert _coordinates(back) == _coordinates(make("EPSG:32633")) and warnings == []


def test_the_sign_on_a_code_of_unknown_order_is_said(tmp_path):
    g = Graph("g")
    g.add_node(AnnotationRegionNode("r", "r", geometry_kind="line", crs="EPSG:3031",
                                    coords=[[0, 1, 2], [3, 4, 5]]))
    ttl, _ = _export(g, tmp_path)
    s = rdflib.Graph().parse(data=ttl, format="turtle")
    geom = next(s.subjects(RDF.type, GEO.Geometry))
    s.add((geom, DCTERMS.conformsTo, URIRef(REGISTER_ORDER)))
    back, [w] = _read(s.serialize(format="turtle"))
    assert back.find_node_by_id("r").coords == [[0, 1, 2], [3, 4, 5]] and "read as written" in w
