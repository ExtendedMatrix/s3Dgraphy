"""A surface with more than one ring (MICRO-RIP5, E.D. 26 Dec 2026, on the
first question of EMStudio MICRO-PT126; node datamodel 1.6.93).

What is defended:

* ``geometry_kind: "surface"`` may carry several rings, ``data.rings``:
  islands counter-clockwise and holes clockwise around the normal of the
  largest ring; ``coords`` stays the first ring, the largest, so a reader of
  before still reads an area; a surface of ONE ring is written as before,
  without ``rings``;
* the area is the islands' less the holes', the perimeter and the vertex count
  are every ring's;
* WKT ``MULTIPOLYGON Z``, glTF one LINE_LOOP per ring, a .glb above the
  threshold, RDF and em.json go and come back to the same data;
* a degenerate ring, two rings that cross, a hole in no island are refused
  with a sentence, never mended; the only thing touched is the ORDER of the
  rings (WKT's own), never a vertex nor a winding.
"""

import json
import math
import struct
from pathlib import Path

import pytest
import rdflib
from rdflib.compare import isomorphic

from s3dgraphy import api
from s3dgraphy.annotation.reading import measure, place_reading
from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.geometry.gltf import LINE_LOOP, geometry_to_gltf, gltf_to_geometry
from s3dgraphy.geometry.reading_glb import glb_bytes, parse_glb
from s3dgraphy.geometry.wkt import WktError, coords_to_wkt, wkt_to_coords, wkt_to_rings
from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.importer.rdf_importer import RDFImporter
from s3dgraphy.nodes import ExtractorNode
from s3dgraphy.nodes.annotation_region_node import (AnnotationRegionError, AnnotationRegionNode,
                                                    check_rings, ring_cross_tolerance,
                                                    ring_problems, ring_roles, rings_area,
                                                    rings_to_polygons, surface_rings)
from s3dgraphy.nodes.representation_node import RepresentationModelNode

JSON_CONFIG = Path(api.__file__).parent / "JSON_config"


def square(x0, y0, side, ccw=True, z=0.0):
    """A square in the plane z (normal +z): counter-clockwise seen from +z."""
    pts = [[x0, y0, z], [x0 + side, y0, z], [x0 + side, y0 + side, z], [x0, y0 + side, z]]
    return pts if ccw else [pts[0]] + pts[1:][::-1]


BIG = square(0.0, 0.0, 4.0)                 # the largest island, 16 m2
HOLE = square(1.0, 1.0, 1.0, ccw=False)     # a hole in it, 1 m2
ISLE = square(5.0, 5.0, 1.0)                # another island, 1 m2
RINGS = [BIG, HOLE, ISLE]                   # the order check_rings gives


def _graph():
    g = Graph(graph_id="g")
    g.add_node(RepresentationModelNode("RM1", name="RM head"))
    g.add_node(ExtractorNode("X1", name="RM head.1"))
    return g


# ── the node ─────────────────────────────────────────────────────────────────

def test_one_ring_is_written_as_before():
    before = AnnotationRegionNode("r", "r", geometry_kind="surface", coords=BIG)
    one = AnnotationRegionNode("r", "r", geometry_kind="surface", rings=[BIG])
    assert one.data == before.data
    assert "rings" not in one.data and one.rings == []


def test_islands_and_a_hole_count_in_area_perimeter_and_vertices():
    node = AnnotationRegionNode("r", "r", geometry_kind="surface", rings=[ISLE, HOLE, BIG])
    assert node.data["rings"] == RINGS
    assert node.data["coords"] == BIG          # the first ring, the largest
    assert node.data["area"] == pytest.approx(16.0 - 1.0 + 1.0)
    assert node.data["perimeter"] == pytest.approx(16.0 + 4.0 + 4.0)
    assert node.data["vertex_count"] == 12
    assert node.data["area_unit"] == "m2" and node.data["crs"] == "local"
    assert ring_roles(node.rings) == ["outer", "hole", "outer"]


def test_only_the_order_is_touched_never_a_vertex_nor_a_winding():
    for order in ([HOLE, ISLE, BIG], [ISLE, BIG, HOLE], [BIG, ISLE, HOLE]):
        out = check_rings(order)
        assert out == RINGS
        assert all(ring in [list(map(list, r)) for r in order] for ring in out)


def test_the_area_does_not_depend_on_how_the_surface_lies_in_space():
    # the same rings on a wall (plane x = 2, normal +x): y → y, x → z
    def wall(ring):
        return [[2.0, p[1], -p[0]] for p in ring]
    node = AnnotationRegionNode("r", "r", geometry_kind="surface",
                                rings=[wall(r) for r in RINGS])
    assert node.data["area"] == pytest.approx(16.0)
    assert ring_roles(node.rings) == ["outer", "hole", "outer"]


def test_an_island_in_a_hole_is_an_island():
    inner = square(1.25, 1.25, 0.5)
    node = AnnotationRegionNode("r", "r", geometry_kind="surface", rings=[BIG, HOLE, inner])
    assert node.data["area"] == pytest.approx(16.0 - 1.0 + 0.25)
    assert ring_roles(node.rings) == ["outer", "hole", "outer"]
    assert rings_to_polygons(node.rings) == [[BIG, HOLE], [inner]]


def test_a_degenerate_ring_is_refused():
    flat = [[0.5, 5.0, 0.0], [1.0, 5.0, 0.0], [1.5, 5.0, 0.0]]
    with pytest.raises(AnnotationRegionError, match="ring 1 is degenerate"):
        AnnotationRegionNode("r", "r", geometry_kind="surface", rings=[BIG, flat])
    twice = [[6.0, 6.0, 0.0], [7.0, 6.0, 0.0], [6.0, 6.0, 0.0]]
    assert ring_problems([BIG, twice]) == [
        "ring 1 is degenerate: 2 distinct vertices (a ring needs at least 3)"]


def test_two_rings_that_cross_are_refused():
    across = square(3.0, 3.0, 2.0)
    problems = ring_problems([BIG, across])
    assert len(problems) == 1 and problems[0].startswith("rings 0 and 1 cross")
    with pytest.raises(AnnotationRegionError, match="cross"):
        AnnotationRegionNode("r", "r", geometry_kind="surface", rings=[BIG, across])


def test_a_layer_in_front_does_not_cross():
    # the same footprint 10 cm in front is another layer (EMStudio PT126)
    front = square(3.0, 3.0, 2.0, z=0.10)
    assert ring_cross_tolerance() == pytest.approx(0.01)
    assert ring_problems([BIG, front]) == []
    # 5 mm in front is the same layer: they cross
    near = square(3.0, 3.0, 2.0, z=0.005)
    assert ring_problems([BIG, near])[0].startswith("rings 0 and 1 cross")


def test_two_islands_that_touch_at_a_corner_do_not_cross():
    corner = square(4.0, 4.0, 1.0)
    assert ring_problems([BIG, corner]) == []


def test_a_hole_in_no_island_is_refused():
    stray = square(6.0, 0.0, 1.0, ccw=False)
    assert ring_problems([BIG, stray]) == ["ring 1 is a hole (clockwise) that lies in no island"]


def test_coords_rings_and_vertex_count_must_agree():
    with pytest.raises(AnnotationRegionError, match="first ring"):
        AnnotationRegionNode("r", "r", geometry_kind="surface", coords=ISLE, rings=RINGS)
    with pytest.raises(AnnotationRegionError, match="vertex_count 10"):
        AnnotationRegionNode("r", "r", geometry_kind="surface", rings=RINGS, vertex_count=10)
    with pytest.raises(AnnotationRegionError, match="no rings"):
        AnnotationRegionNode("r", "r", geometry_kind="polyline", rings=RINGS)
    # what the em.json reader passes back: coords and rings, both
    node = AnnotationRegionNode("r", "r", geometry_kind="surface", coords=BIG,
                                rings=RINGS, vertex_count=12)
    assert node.data["rings"] == RINGS


def test_surface_rings_gives_every_ring_to_whoever_reads():
    node = AnnotationRegionNode("r", "r", geometry_kind="surface", rings=RINGS)
    assert surface_rings(node.data) == RINGS
    assert surface_rings(AnnotationRegionNode("s", "s", geometry_kind="surface",
                                              coords=BIG).data) == [BIG]
    assert rings_area(surface_rings(node)) == pytest.approx(16.0)


# ── WKT, glTF, the .glb above the threshold ─────────────────────────────────

def test_wkt_is_a_multipolygon_and_comes_back():
    wkt = coords_to_wkt("surface", BIG, "local", rings=RINGS)
    assert wkt.endswith(
        "MULTIPOLYGON Z (((0 0 0, 4 0 0, 4 4 0, 0 4 0, 0 0 0), "
        "(1 1 0, 1 2 0, 2 2 0, 2 1 0, 1 1 0)), ((5 5 0, 6 5 0, 6 6 0, 5 6 0, 5 5 0)))")
    assert wkt_to_rings(wkt) == ("local", "MULTIPOLYGON Z", RINGS)
    # a reader of before gets the first ring
    assert wkt_to_coords(wkt) == ("local", "MULTIPOLYGON", BIG)
    # one ring stays a POLYGON Z, a POLYGON Z with a hole is read too
    assert "POLYGON Z ((" in coords_to_wkt("surface", BIG, "local", rings=[BIG])
    with_hole = "POLYGON Z ((0 0 0, 4 0 0, 4 4 0, 0 4 0, 0 0 0), (1 1 0, 1 2 0, 2 2 0, 2 1 0, 1 1 0))"
    assert wkt_to_rings(with_hole)[2] == [BIG, HOLE]
    with pytest.raises(WktError, match="cross"):
        coords_to_wkt("surface", BIG, "local", rings=[BIG, square(3.0, 3.0, 2.0)])


def test_gltf_is_one_closed_line_per_ring():
    node = AnnotationRegionNode("r", "r", geometry_kind="surface", rings=RINGS)
    data = geometry_to_gltf(node)
    doc = json.loads(data[20:20 + struct.unpack_from("<I", data, 12)[0]])
    prims = doc["meshes"][0]["primitives"]
    assert [p["mode"] for p in prims] == [LINE_LOOP] * 3
    back = gltf_to_geometry(data)
    assert back == {"geometry_kind": "surface", "coords": BIG, "rings": RINGS}
    # the reading glb of before reads the first ring, and now all of them
    read = parse_glb(glb_bytes("surface", BIG, rings=RINGS))
    assert read["vertices"] == BIG and read["rings"] == RINGS
    assert parse_glb(glb_bytes("surface", BIG)) == {"geometry_kind": "surface", "vertices": BIG}


def test_a_big_surface_of_several_rings_goes_to_a_file(monkeypatch, tmp_path):
    import s3dgraphy.annotation.reading as R
    monkeypatch.setattr(R, "inline_max_vertices", lambda: 8)
    g = _graph()
    res = place_reading(g, "X1", "RM1", {"geometry_kind": "surface", "rings": RINGS},
                        project_root=str(tmp_path))
    region = g.find_node_by_id(res.region_id)
    assert "coords" not in region.data and "rings" not in region.data
    assert region.data["vertex_count"] == 12 and region.data["area"] == pytest.approx(16.0)
    assert "12 vertices exceed" in " ".join(res.warnings)
    m = measure(g, res.region_id, project_root=str(tmp_path))
    assert m["value"] == "16.000 m2"
    assert m["glb"]["agrees"] is True and m["glb"]["vertex_count"] == 12


# ── placing, measuring, em.json, RDF ────────────────────────────────────────

def test_placing_and_measuring_several_rings():
    g = _graph()
    res = place_reading(g, "X1", "RM1", {"geometry_kind": "surface", "rings": [ISLE, BIG, HOLE]})
    region = g.find_node_by_id(res.region_id)
    assert region.data["rings"] == RINGS and region.data["coords"] == BIG
    m = measure(g, res.region_id)
    assert m["value"] == "16.000 m2" and m["perimeter"] == pytest.approx(24.0)
    assert m["vertex_count"] == 12 and m["ring_count"] == 3


def test_one_ring_placed_as_rings_is_the_same_place_as_before():
    a, b = _graph(), _graph()
    ra = place_reading(a, "X1", "RM1", {"geometry_kind": "surface", "vertices": BIG})
    rb = place_reading(b, "X1", "RM1", {"geometry_kind": "surface", "rings": [BIG]})
    assert ra.region_id == rb.region_id
    assert a.find_node_by_id(ra.region_id).data == b.find_node_by_id(rb.region_id).data
    assert "ring_count" not in measure(a, ra.region_id)


def test_several_rings_survive_emjson():
    g = _graph()
    rid = place_reading(g, "X1", "RM1", {"geometry_kind": "surface", "rings": RINGS}).region_id
    doc = json.loads(json.dumps(build_emjson(g)))
    back, warnings = parse_emjson(doc)
    assert not [w for w in warnings if rid in w], warnings
    node = back.find_node_by_id(rid)
    assert isinstance(node, AnnotationRegionNode)
    assert node.data == g.find_node_by_id(rid).data
    assert node.rings == RINGS


def test_several_rings_survive_the_rdf_round_trip():
    g = _graph()
    rid = place_reading(g, "X1", "RM1", {"geometry_kind": "surface", "rings": RINGS}).region_id
    ttl1 = api.project_ttl(g)
    assert "MULTIPOLYGON Z" in ttl1
    importer = RDFImporter()
    back = importer.parse(ttl1)[0]
    assert not importer.warnings, importer.warnings
    assert back.find_node_by_id(rid).data == g.find_node_by_id(rid).data
    g1, g2 = rdflib.Graph(), rdflib.Graph()
    g1.parse(data=ttl1, format="turtle")
    g2.parse(data=api.project_ttl(back), format="turtle")
    assert isomorphic(g1, g2)


# ── the datamodel says it ───────────────────────────────────────────────────

def test_the_datamodel_declares_the_rings():
    dm = json.loads((JSON_CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    ar = dm["visualization_nodes"]["AnnotationRegionNode"]
    assert "rings" in ar["properties"] and "MULTIPOLYGON Z" in ar["properties"]["rings"]
    assert "rings" in ar["geometry_kinds"]["surface"]
    assert ar["coords"]["ring_cross_tolerance"] == 0.01
    assert "1.6.93" in dm["description"]


def test_a_tilted_ring_is_measured_like_a_flat_one():
    # sanity of the Newell area on a ring at 45°
    c = math.sqrt(0.5)
    tilt = lambda r: [[p[0], p[1] * c, p[1] * c] for p in r]
    node = AnnotationRegionNode("r", "r", geometry_kind="surface",
                                rings=[tilt(r) for r in RINGS])
    assert node.data["area"] == pytest.approx(16.0)


def test_a_file_whose_rings_cross_is_read_with_a_warning_and_loses_nothing():
    g = _graph()
    rid = place_reading(g, "X1", "RM1", {"geometry_kind": "surface", "rings": RINGS}).region_id
    text = json.dumps(build_emjson(g))
    isle = "[5.0, 5.0, 0.0], [6.0, 5.0, 0.0], [6.0, 6.0, 0.0], [5.0, 6.0, 0.0]"
    across = "[3.0, 3.0, 0.0], [5.0, 3.0, 0.0], [5.0, 5.0, 0.0], [3.0, 5.0, 0.0]"
    assert text.count(isle) == 1
    back, warnings = parse_emjson(json.loads(text.replace(isle, across)))
    said = [w for w in warnings if rid in w]
    assert len(said) == 1 and "cross" in said[0] and "not judged" in said[0]
    node = back.find_node_by_id(rid)
    assert node.node_type == "annotation_region"          # its type, kept
    assert across.split("], [")[0].strip("[") in json.dumps(node.data["rings"])
    again = json.dumps(build_emjson(back))
    assert again.count(across) == 1                       # written back as it was read
