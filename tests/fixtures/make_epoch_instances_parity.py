"""Writes tests/fixtures/epoch-instances-parity.json (MICRO-COL5, 1e): the
instance chains s3dgraphy.spatiotemporal.epoch_instances and EMStudio's
frontend/src/epoch-instances.ts read alike. Each case: the graph as em.json
(``graph``), the unit asked (``ask``), the records (``expect``), and per unit
whether it has a proxy (``has_proxy``, proxy_status) and where
``units_without_3d`` puts it. Deterministic; tests/test_col5_istanze_spostate.py
checks that the file is what this script writes.

    python tests/fixtures/make_epoch_instances_parity.py
"""
from __future__ import annotations

import json
import pathlib

OUT = pathlib.Path(__file__).resolve().parent / "epoch-instances-parity.json"


def xf(x=0.0, rz=0.0):
    from s3dgraphy.geometry.transform import write_form
    return write_form({"position": [x, 2.0, 0.0], "rotation": [0, 0, rz]})


def N(i, t, **data):
    return {"id": i, "node_type": t, "name": i, "description": "", "data": data}


def E(s, et, t):
    return {"id": f"{s}_{et}_{t}", "source": s, "target": t, "edge_type": et}


EPOCHS = [N("roman", "EpochNode", start_time=-100, end_time=300),
          N("late", "EpochNode", start_time=300, end_time=600),
          N("today", "EpochNode", start_time=1900, end_time=2100)]


def proxy(unit, transform=None):
    """The unit's own proxy: a geometry property, a shape, its .glb."""
    shape = N(f"{unit}_shape", "semantic_shape", **({"transform": transform} if transform else {}))
    return ([N(f"{unit}_geo", "property", property_type="geometry", value=f"{unit}_shape"), shape,
             N(f"{unit}_glb", "resource", url=f"proxies/{unit}.glb", url_type="proxy_model")],
            [E(unit, "has_property", f"{unit}_geo"), E(f"{unit}_geo", "has_semantic_shape", f"{unit}_shape"),
             E(f"{unit}_shape", "has_linked_resource", f"{unit}_glb")])


def pose(unit, transform):
    """The position of a moved unit: its geometry property, a shape with only the transform."""
    return ([N(f"{unit}_pose", "property", property_type="geometry", value=f"{unit}_posed"),
             N(f"{unit}_posed", "semantic_shape", **({"transform": transform} if transform else {}))],
            [E(unit, "has_property", f"{unit}_pose"), E(f"{unit}_pose", "has_semantic_shape", f"{unit}_posed")])


def model(unit, transform, sf=False):
    """A model with the transform: a find's (_sf), or the old unit → RM."""
    end = "_sf" if sf else ""
    return ([N(f"{unit}_rm", "representation_model" + end, transform=transform)],
            [E(unit, "has_representation_model" + end, f"{unit}_rm")])


def units(*rows):
    return ([N(i, t) for i, t, _ in rows], [E(i, "has_first_epoch", e) for i, _, e in rows])


def moved(new, old):
    return ([], [E(new, "changed_from", old)])


def lanes(unit, *epochs):
    """The survivals written on a unit."""
    return ([], [E(unit, "survive_in_epoch", e) for e in epochs])


def continuity(unit, epoch):
    return ([N(f"{unit}_br", "BR")], [E(f"{unit}_br", "is_after", unit), E(f"{unit}_br", "has_first_epoch", epoch)])


def cases():
    pair = units(("US12", "US", "roman"), ("US12b", "US", "late"))
    chain = moved("US12b", "US12")
    finds = units(("VSF7", "VSF", "roman"), ("RSF7b", "RSF", "late"), ("SF7c", "SF", "today"))
    return [
        ("US → US b: the pose on the proxy of the new unit, one geometry", "US12b",
         [pair, chain, proxy("US12"), pose("US12b", xf(5, 90))]),
        ("the same chain asked from the original", "US12",
         [pair, chain, proxy("US12"), pose("US12b", xf(5, 90))]),
        ("the source's own transform stays its own", "US12b",
         [pair, chain, proxy("US12", xf(1)), pose("US12b", xf(5))]),
        ("a pose that is the identity is a pose", "US12b", [pair, chain, proxy("US12"), pose("US12b", xf())]),
        ("an older file: the pose on an RM bound to the unit", "US12b",
         [pair, chain, proxy("US12"), model("US12b", xf(5))]),
        ("both forms: the pose on the proxy comes first", "US12b",
         [pair, chain, proxy("US12"), model("US12b", xf(9)), pose("US12b", xf(5))]),
        ("the geometry on the moved unit, the pose on the original", "US12",
         [pair, chain, proxy("US12b"), pose("US12", xf(-5))]),
        ("a pose and no geometry in the chain: nothing to draw", "US12b", [pair, chain, pose("US12b", xf(5))]),
        ("a pose and, later, a geometry of its own: the pose no longer counts", "US12b",
         [pair, chain, proxy("US12"), pose("US12b", xf(5)), proxy("US12b")]),
        ("a shape with neither geometry nor pose is an empty geometry, as before", "US12b",
         [pair, chain, proxy("US12"), pose("US12b", None)]),
        ("a chain of finds: the position on the find's model", "SF7c",
         [finds, moved("RSF7b", "VSF7"), moved("SF7c", "RSF7b"), proxy("SF7c"),
          model("VSF7", xf(1), sf=True), model("RSF7b", xf(2), sf=True)]),
        ("a unit outside any chain", "US1", [units(("US1", "US", "roman")), proxy("US1")]),
        # MICRO-COL9: ``epochs`` are lived (unit_life), ``written_epochs`` written
        ("the moved unit no longer lives in the epochs still written on it", "US12",
         [pair, chain, lanes("US12", "late", "today")]),
        ("born in one epoch: the old one is there only", "US12",
         [units(("US12", "US", "late"), ("US12b", "US", "late")), chain, lanes("US12", "today")]),
        ("a virtual unit lives in its epoch: the survival written is not lived", "USV1",
         [units(("USV1", "USVs", "roman")), lanes("USV1", "late")]),
        ("closed by a continuity: the epochs between are lived", "US1",
         [units(("US1", "US", "roman")), continuity("US1", "late"), lanes("US1", "today")]),
        ("no birth epoch: what is written is its only word", "US1",
         [([N("US1", "US")], []), lanes("US1", "late")]),
        # MICRO-COL12: until then written and not lived
        ("a survival written towards an epoch without dates is lived: it is the only word", "US1",
         [units(("US1", "US", "roman")), ([N("undated", "EpochNode")], []), lanes("US1", "undated", "today")]),
    ]


def build():
    from s3dgraphy import api
    from s3dgraphy.proxy_status import has_proxy
    out = []
    for name, ask, parts in cases():
        graph = {"graph_id": "g1", "name": "g", "nodes": EPOCHS + [n for ns, _ in parts for n in ns],
                 "edges": [e for _, es in parts for e in es]}
        g, _ = api.load_emjson({"version": "1.0", "active_graph_id": "g1",
                                "graphs": {"g1": json.loads(json.dumps(graph))}})
        rows = api.epoch_instances(g, ask)
        without = api.units_without_3d(g)
        out.append({"name": name, "graph": graph, "ask": ask, "expect": rows,
                    "has_proxy": {r["id"]: has_proxy(g, r["id"]) for r in rows},
                    "units_without_3d": without})
    return {"about": "MICRO-COL5 (1e): the instance chains s3dgraphy.spatiotemporal.epoch_instances and EMStudio "
                     "epoch-instances.ts read alike. The first placement with a transform is the position in force. "
                     "MICRO-COL9: epochs are the ones the unit lives in, written_epochs the ones written on it. "
                     "Written by make_epoch_instances_parity.py.", "cases": out}


def text():
    return json.dumps(build(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    OUT.write_text(text(), encoding="utf-8")
    print(OUT)
