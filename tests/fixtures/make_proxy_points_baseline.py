"""MICRO-MIS1 point 2 — the graph proxy_from_points wrote at dev245, before
measures and parameters, for the cases of tests/test_mis1_misure_e_proxy.py.

Run: python tests/fixtures/make_proxy_points_baseline.py <path of the dev245 proxy_points.py>
(``git show 895a5bed:src/s3dgraphy/geometry/proxy_points.py``). The test
builds the same graphs with today's function and compares."""
import importlib.util
import itertools
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "proxy-points-dev245.json"
STAMPS = ("created_at", "modified_at", "updated_at", "read_at")


def base_graph():
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.document_node import DocumentNode
    from s3dgraphy.nodes.extractor_node import ExtractorNode
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicNode
    g = Graph("mis1")
    g.add_node(StratigraphicNode("us1", "USM1", "US"))
    g.add_node(DocumentNode("d1", "D.01"))
    g.add_node(DocumentNode("d2", "D.02"))
    x = ExtractorNode("spot", "D.02.7", "a spot height")
    g.add_node(x)
    g.add_edge("spot_ef_d2", "spot", "d2", "extracted_from")
    return g


def P(doc, b, t, **kw):
    """a point: Blender x/y/z and the scene's coords (x, z, -y)"""
    return {"document_id": doc, "x": b[0], "y": b[1], "z": b[2], "point_type": t,
            "coords": [b[0], b[2], -b[1]], **kw}


CASES = {
    "wall_axis": dict(points=[P("d1", (0, 0, 0), "axis"), P("d1", (4, 0, 0), "axis"),
                              P("d1", (2, 0, 2.5), "head", description="quota 492,13")],
                      purpose="wall_from_plan"),
    "box": dict(points=[P("d1", p, t) for p, t in zip(
        [(0, 0, 0), (4, 0, 0), (0, 0.6, 0), (0, 0, 0), (0, 0, 2), (0.5, 0, 0), (3.5, 0, 0)],
        ["Alignment Start", "Alignment End", "Thickness", "Quota Min", "Quota Max", "Length Start", "Length End"])],
                purpose="proxy_box_creator"),
    "elevation": dict(points=[P("d1", (0, 0, 0), "face"), P("d1", (2, 0, 0), "face"),
                              P("d1", (2, 0, 2), "face"), P("d1", (0, 0, 2), "face")],
                      purpose="from_elevation", document_id="d2"),
    "areal": dict(points=[], purpose="3D drawing on surface", document_id="d1",
                  document_reading={"point_type": "surface",
                                    "attributes": {"source_rm": "RM1", "area_m2": 4.0, "offset_m": 0.002},
                                    "geometry": {"geometry_kind": "surface",
                                                 "vertices": [[0, 0, 0], [2, 0, 0], [2, 0, -2], [0, 0, -2]]}}),
    "cited": dict(points=[P("d1", (0, 0, 0), "plan"), P("d1", (1, 0, 0), "plan"), P("d1", (1, 1, 0), "plan")],
                  purpose="wall_from_plan", cited_extractors=["spot"]),
}


def snapshot(g):
    nodes = []
    for n in g.nodes:
        data = {k: v for k, v in (getattr(n, "data", None) or {}).items() if k not in STAMPS}
        nodes.append({"id": n.node_id, "type": getattr(n, "node_type", None), "name": getattr(n, "name", None),
                      "description": getattr(n, "description", None),
                      "attributes": dict(getattr(n, "attributes", None) or {}), "data": data,
                      "value": getattr(n, "value", None) if getattr(n, "node_type", None) == "property" else None})
    edges = [{"id": e.edge_id, "source": e.edge_source, "target": e.edge_target, "type": e.edge_type}
             for e in g.edges]
    return json.loads(json.dumps({"nodes": nodes, "edges": edges}, default=str))


def run(fn, case):
    g = base_graph()
    c = itertools.count()
    res = fn(g, "us1", case["points"], new_id=lambda: f"n{next(c)}",
             **{k: v for k, v in case.items() if k != "points"})
    return g, res


def main(path):
    spec = importlib.util.spec_from_file_location("s3dgraphy.geometry._proxy_points_dev245", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    out = {"about": "MICRO-MIS1 point 2: the graph s3dgraphy 1.6.0.dev245's proxy_from_points wrote for "
                    "these cases (no measure, no parameter). Written by make_proxy_points_baseline.py.",
           "cases": {k: snapshot(run(mod.proxy_from_points, v)[0]) for k, v in CASES.items()}}
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("written", OUT)


if __name__ == "__main__":
    main(sys.argv[1])
