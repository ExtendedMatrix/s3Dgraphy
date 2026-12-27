"""MICRO-MIS1 point 9 — the cases s3dgraphy.geometry.proxy_recipe and
EMStudio (MICRO-PT130) answer alike, for points 3 (conflicts), 5 (no cycle),
6 (the recipe) and 7 (the changed measure). Each case: the graph as em.json
(``graph``), the question (``ask``: the function and its arguments besides the
graph) and the answer (``expect``). Run: python tests/fixtures/make_proxy_measures_parity.py
— tests/test_mis1_misure_e_proxy.py checks the file equals what this writes."""
import itertools
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OUT = HERE / "proxy-measures-parity.json"
AT = "2026-12-26T15:00:00Z"


def _ids(prefix="n"):
    c = itertools.count()
    return lambda: f"{prefix}{next(c)}"


def _graph():
    import make_proxy_points_baseline as base
    from s3dgraphy.nodes.author_node import AuthorNode
    g = base.base_graph()
    g.add_node(AuthorNode("ada", "Ada", "Rossi"))
    return g


def _thickness(g, value, unit):
    from s3dgraphy.nodes.property_node import PropertyNode
    g.add_node(PropertyNode("th", "thickness", value=value, property_type="thickness", data={"unit": unit}))
    g.add_edge("us1_hp_th", "us1", "th", "has_property")
    g.add_edge("th_author", "th", "ada", "has_author")


def _wall(g, **kw):
    import make_proxy_points_baseline as base
    from s3dgraphy.geometry.proxy_points import proxy_from_points
    case = base.CASES["wall_axis"]
    pts = kw.pop("points", case["points"])
    return proxy_from_points(g, "us1", pts, purpose=case["purpose"], new_id=_ids(), read_at=AT, **kw)


def cases():
    import make_proxy_points_baseline as base
    from s3dgraphy.geometry.proxy_points import proxy_from_points
    from s3dgraphy.nodes.extractor_node import ExtractorNode
    out = []
    by_author = {"kind": "author", "author_id": "ada"}

    g = _graph(); _thickness(g, 60, "cm"); _wall(g)
    out.append(("3 · a different measure: the three ways", g, "measure_conflicts",
                {"unit_id": "us1", "measures": [{"quale": "thickness", "value": 0.55, "unit": "m"}]}))
    out.append(("3 · 60 cm are 0.60 m: no conflict", g, "measure_conflicts",
                {"unit_id": "us1", "measures": [{"quale": "thickness", "value": 0.60, "unit": "m"}]}))
    out.append(("3 · a measure the unit has not: no conflict", g, "measure_conflicts",
                {"unit_id": "us1", "measures": [{"quale": "height", "value": 2.5, "unit": "m"}]}))

    g = _graph(); r = _wall(g)
    from s3dgraphy.nodes.property_node import PropertyNode
    g.add_node(PropertyNode("th", "thickness", value=0.6, property_type="thickness", data={"unit": "m"}))
    g.add_edge("us1_hp_th", "us1", "th", "has_property")
    g.add_node(ExtractorNode("on_proxy", "USM1.proxy.1", "the thickness read on the proxy"))
    g.add_edge("op_ef_pg", "on_proxy", r.property_id, "extracted_from")
    g.add_edge("th_hdp_op", "th", "on_proxy", "has_data_provenance")
    out.append(("5 · the path of a measure drawn from the proxy", g, "measure_cycle",
                {"unit_id": "us1", "start_id": "th"}))
    g.add_node(ExtractorNode("reads_th", "USM1.thickness", ""))
    g.add_edge("rt_ef_th", "reads_th", "th", "extracted_from")
    g.add_edge("c_combines_rt", r.combiner_id, "reads_th", "combines")
    out.append(("5 · a graph whose proxy combines a measure drawn from it", g, "proxy_measure_cycles", {}))

    g = _graph(); _wall(g)
    out.append(("6 · a wall on its axis without thickness", g, "proxy_recipe", {"unit_id": "us1"}))
    g = _graph()
    pts = [dict(p) for p in base.CASES["wall_axis"]["points"]]
    pts[2]["annotated"] = False
    _wall(g, points=pts, measures=[{"quale": "thickness", "value": 60, "unit": "cm", "source": by_author}],
          parameters={"pivot": "center", "head_reading": {"value": "surface", "origin": "default"}})
    out.append(("6 · a wall with its thickness, its choices and a head not annotated", g, "proxy_recipe",
                {"unit_id": "us1"}))
    g, _ = base.run(proxy_from_points, base.CASES["box"])
    out.append(("6 · the seven-point box", g, "proxy_recipe", {"unit_id": "us1"}))
    g = _graph()
    proxy_from_points(g, "us1", [dict(p, annotated=False) for p in base.CASES["elevation"]["points"]],
                      purpose="from_elevation", new_id=_ids(),
                      parameters={"depth": {"value": 0.5, "origin": "default"}, "view_side": [0, 0, 1]})
    out.append(("6 · an elevation kept without annotation, its depth a default", g, "proxy_recipe",
                {"unit_id": "us1"}))
    g, _ = base.run(proxy_from_points, base.CASES["elevation"])
    out.append(("6 · an elevation without depth nor side", g, "proxy_recipe", {"unit_id": "us1"}))
    g, _ = base.run(proxy_from_points, base.CASES["areal"])
    out.append(("6 · an areal of before: its offset on the extractor", g, "proxy_recipe", {"unit_id": "us1"}))

    g = _graph()
    r = _wall(g, measures=[{"quale": "thickness", "value": 60, "unit": "cm", "source": by_author}])
    out.append(("7 · the measure as it was drawn", g, "proxy_measure_changes", {}))
    g2 = _graph()
    r = _wall(g2, measures=[{"quale": "thickness", "value": 60, "unit": "cm", "source": by_author}])
    g2.find_node_by_id(r.measure_properties["thickness"]).value = 70
    out.append(("7 · the measure changed after the drawing", g2, "proxy_measure_changes", {}))

    # MICRO-MIS2 · the unit of the value read (read_unit, node datamodel 1.6.95)
    def _drawn_then(value, unit, *, legacy=False):
        g3 = _graph()
        r3 = _wall(g3, measures=[{"quale": "thickness", "value": 60, "unit": "cm", "source": by_author}])
        prop = g3.find_node_by_id(r3.measure_properties["thickness"])
        prop.value = value
        prop.data["unit"] = unit
        if legacy:   # an extractor written before 1.6.95: no read_unit
            g3.find_node_by_id(r3.measure_extractors["thickness"]).data.pop("read_unit", None)
        return g3
    out.append(("7 · MIS2 · only the unit changed: 60 cm then 0.60 m is not a change",
                _drawn_then(0.6, "m"), "proxy_measure_changes", {}))
    out.append(("7 · MIS2 · 60 cm then 60 m is a change", _drawn_then(60, "m"), "proxy_measure_changes", {}))
    out.append(("7 · MIS2 · a reading before 1.6.95 (no read_unit): the 60 read is taken in the unit of today (60 m against 0.60 m), as before, and said",
                _drawn_then(0.6, "m", legacy=True), "proxy_measure_changes", {}))
    out.append(("6 · MIS2 · the recipe says the unit read", _drawn_then(0.6, "m"), "proxy_recipe", {"unit_id": "us1"}))
    return out


def answer(graph, ask, args):
    from s3dgraphy.geometry import proxy_recipe as pr
    fn = getattr(pr, ask)
    return json.loads(json.dumps(fn(graph, **args), default=str))


def build():
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    rows = []
    for name, g, ask, args in cases():
        doc = json.loads(json.dumps(build_emjson(g), default=str))
        back, _w = parse_emjson(doc)       # the answer is the one of the graph READ from em.json
        rows.append({"name": name, "graph": doc, "ask": ask, "args": args, "expect": answer(back, ask, args)})
    return {"about": "MICRO-MIS1 (9): the cases s3dgraphy.geometry.proxy_recipe and EMStudio answer alike "
                     "— points 3 (measure_conflicts), 5 (measure_cycle, proxy_measure_cycles), 6 (proxy_recipe), "
                     "7 (proxy_measure_changes); MICRO-MIS2: the unit of the value read (read_unit). Each case: the graph as em.json, the function asked and its "
                     "arguments besides the graph, the answer. Written by make_proxy_measures_parity.py.",
            "cases": rows}


def strip_volatile(doc):
    """the em.json header's stamps change with every run: the cases compare without them"""
    d = json.loads(json.dumps(doc))
    for row in d["cases"]:
        row["graph"].pop("header", None)
    return d


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("written", OUT)
