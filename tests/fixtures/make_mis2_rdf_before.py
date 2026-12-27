"""MICRO-MIS2 point 4 — RDF files written BEFORE MIS2 are read as before.

Run with the library of before on the path (a ``git archive`` of the commit
before MIS2, c6cc3e1f = 1.6.0.dev246 + LF1):

    PYTHONPATH=/tmp/mis2/head/src python tests/fixtures/make_mis2_rdf_before.py

It writes, for five graphs (the wall with its measure and choices, the
elevation, the box, the areal of before, an interpolation's descriptor), the
Turtle the exporter of before wrote and what the reader of before read from it
(``mis2-rdf-before.json``). tests/test_mis2_unita_e_rdf.py reads the same
Turtle with today's reader and compares."""
import itertools
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OUT = HERE / "mis2-rdf-before.json"
AT = "2026-12-26T15:00:00Z"


def _ids():
    c = itertools.count()
    return lambda: f"n{next(c)}"


def graphs():
    import make_proxy_points_baseline as base
    from s3dgraphy.geometry.proxy_points import proxy_from_points
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.author_node import AuthorNode
    from s3dgraphy.nodes.combiner_node import CombinerNode
    from s3dgraphy import readings
    out = {}
    g = base.base_graph()
    g.add_node(AuthorNode("ada", "Ada", "Rossi"))
    pts = [dict(p) for p in base.CASES["wall_axis"]["points"]]
    pts[2]["annotated"] = False
    proxy_from_points(g, "us1", pts, purpose="wall_from_plan", new_id=_ids(), read_at=AT,
                      measures=[{"quale": "thickness", "value": 60, "unit": "cm",
                                 "source": {"kind": "author", "author_id": "ada"}}],
                      parameters={"pivot": "center", "head_reading": {"value": "surface", "origin": "default"}})
    out["wall"] = g
    g = base.base_graph()
    case = base.CASES["elevation"]
    proxy_from_points(g, "us1", case["points"], new_id=_ids(),
                      **{k: v for k, v in case.items() if k != "points"},
                      parameters={"depth": {"value": 0.5, "origin": "default"}, "view_side": [0, 0, 1]})
    out["elevation"] = g
    for name in ("box", "areal"):
        g = base.base_graph()
        case = base.CASES[name]
        proxy_from_points(g, "us1", case["points"], new_id=_ids(), **{k: v for k, v in case.items() if k != "points"})
        out[name] = g
    g = Graph(graph_id="pt18")
    g.add_node(CombinerNode("c1", "C.interp", "an interpolation"))
    readings.write_descriptor(g, "c1", "interpolation", INTERPOLATION)
    out["interpolation"] = g
    return out


INTERPOLATION = {"method": "spline_tension", "tool": "s3dgraphy", "software": {"name": "x", "version": "1"},
                 "params": {"tension": 0.4, "smoothing": 0, "normalise": True, "power": 2},
                 "params_origin": {"tension": {"origin": "calibrated", "calibration": {"rmse": 0.12},
                                               "note": "leave-one-out"},
                                   "power": {"origin": "default"}},
                 "crs": "EPSG:3004", "grid": {"cell": 11.5, "nx": 10}, "checks": ["a", "b"]}


def read(ttl):
    """what a reader makes of a Turtle: nodes (type, name, data) and edges, sorted"""
    from s3dgraphy.importer.rdf_importer import RDFImporter
    imp = RDFImporter()
    g = imp.parse(ttl)[0]
    nodes = {n.node_id: {"type": getattr(n, "node_type", None), "name": getattr(n, "name", None),
                         "data": json.loads(json.dumps(getattr(n, "data", None) or {}, default=str))}
             for n in g.nodes}
    edges = sorted([e.edge_source, e.edge_type, e.edge_target] for e in g.edges)
    return {"nodes": nodes, "edges": edges, "warnings": sorted(set(imp.warnings))}


def build():
    from s3dgraphy import api
    rows = {}
    for name, g in graphs().items():
        ttl = api.project_ttl(g)
        rows[name] = {"ttl": ttl, "read": read(ttl)}
    return {"about": "MICRO-MIS2 point 4: Turtle written by s3dgraphy before MIS2 (c6cc3e1f) and what its "
                     "reader read; today's reader must read the same. Written by make_mis2_rdf_before.py.",
            "cases": rows}


if __name__ == "__main__":
    import s3dgraphy
    assert "/tmp/" in s3dgraphy.__file__ or "--force" in sys.argv, \
        f"run with the library of before on PYTHONPATH (this is {s3dgraphy.__file__})"
    OUT.write_text(json.dumps(build(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("written", OUT)
