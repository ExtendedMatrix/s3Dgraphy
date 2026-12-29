"""The graph of MICRO-CRS2: a position, a footprint with a hole, a line, a
surface of two rings, a cloud of points and a control set, in one EPSG system.

``crs2-rdf-dev251.ttl`` is this graph in EPSG:3844 written by the release
1.6.0.dev251, the last that wrote every WKT east, north. It is frozen: to write
it again, run this file with the source of that release first on the path
(``git archive v1.6.0.dev251 src``)::

    PYTHONPATH=<archive>/src python tests/fixtures/crs2_make_dev251.py out.ttl
"""
import sys

from s3dgraphy import Graph
from s3dgraphy.geometry.wkt import polygon_to_wkt
from s3dgraphy.nodes.annotation_region_node import AnnotationRegionNode
from s3dgraphy.nodes.georeferencing_node import GCPSetNode
from s3dgraphy.nodes.property_node import PropertyNode

#: code → a point of it, east and north (a longitude and a latitude for 4326)
PLACES = {
    "EPSG:3844": (327274.6675, 448594.6188),      # Sarmizegetusa
    "EPSG:31700": (327274.6675, 448594.6188),
    "EPSG:6708": (291000.25, 4640500.5),          # Rome
    "EPSG:4326": (12.4806944, 41.8893056),
    "EPSG:32633": (291000.25, 4640500.5),
}


def polygons(crs):
    e, n = PLACES[crs]
    d = 0.001 if crs == "EPSG:4326" else 8.0
    outer = [[e, n], [e + 4 * d, n], [e + 4 * d, n + 3 * d], [e, n]]
    hole = [[e + 2 * d, n + d / 2], [e + 3 * d, n + d / 2], [e + 3 * d, n + d], [e + 2 * d, n + d / 2]]
    return [[outer, hole]]


def make(crs):
    e, n = PLACES[crs]
    d = 0.001 if crs == "EPSG:4326" else 8.0
    g = Graph("crs2")
    g.add_node(PropertyNode("pos", "absolute_position", value=[e, n],
                            property_type="absolute_position",
                            data={"property_type": "absolute_position", "value": [e, n], "crs": crs}))
    wkt = polygon_to_wkt(polygons(crs), crs)
    g.add_node(PropertyNode("foot", "footprint", value=wkt, property_type="footprint",
                            data={"property_type": "footprint", "value": wkt}))
    g.add_node(AnnotationRegionNode("line", "line", geometry_kind="line", crs=crs,
                                    coords=[[e, n, 494.792], [e + d, n + 2 * d, 495.5]]))
    g.add_node(AnnotationRegionNode("points", "points", geometry_kind="point", crs=crs,
                                    coords=[[e, n, 494.792]]))
    outer = [[e, n, 1.0], [e + 4 * d, n, 1.0], [e + 4 * d, n + 4 * d, 1.0], [e, n + 4 * d, 1.0]]
    hole = [[e + d, n + d, 1.0], [e + d, n + 2 * d, 1.0], [e + 2 * d, n + 2 * d, 1.0],
            [e + 2 * d, n + d, 1.0]]
    g.add_node(AnnotationRegionNode("surface", "surface", geometry_kind="surface", crs=crs,
                                    coords=outer, rings=[outer, hole]))
    g.add_node(GCPSetNode("set", name="Markers", crs=crs, points=[
        {"id": "P01", "world": [e, n, 494.792], "observations": []},
        {"id": "P02", "world": [e + d, n + 2 * d, 495.5], "observations": []}]))
    return g


if __name__ == "__main__":
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    RDFExporter(sys.argv[1], format="turtle").export_single_graph(
        make(sys.argv[2] if len(sys.argv) > 2 else "EPSG:3844"))
