"""Writes tests/fixtures/unexplained-reconstructions-parity.json (MICRO-COL6, 2):
what explains a model in the Narrative — the model, its document, a unit
visible in it; never its epoch alone. Read alike by
s3dgraphy.api.unexplained_reconstructions and EMStudio's
narrative-coverage.ts. Each case: ``graph``, ``expect`` (the rows).
tests/test_col6_la_nuova_chiude_la_vecchia.py checks the file.

    python tests/fixtures/make_unexplained_reconstructions_parity.py
"""
from __future__ import annotations

import json
import pathlib

OUT = pathlib.Path(__file__).resolve().parent / "unexplained-reconstructions-parity.json"


def N(i, t, **data):
    return {"id": i, "node_type": t, "name": i, "description": "", "data": data}


def E(s, et, t):
    return {"id": f"{s}_{et}_{t}", "source": s, "target": t, "edge_type": et}


NODES = [N("roman", "EpochNode", start_time=-100, end_time=300), N("US1", "US"), N("US2", "US"),
         N("D01", "document"), N("D02", "document"), N("RM", "representation_model"),
         N("glb", "resource", url="scene.glb", url_type="3d_model")]
EDGES = [E("roman", "has_representation_model", "RM"), E("RM", "has_linked_resource", "glb"),
         E("US1", "has_first_epoch", "roman"), E("US2", "has_first_epoch", "roman")]
SEEN = [E("US1", "has_linked_resource", "glb")]
PUBLISHED = [E("D01", "has_representation_model", "RM")]
HELD = [E("D01", "has_linked_resource", "glb")]


def cases():
    return [
        ("only the epoch is cited: not explained", ["roman"], []),
        ("the epoch and a unit the model does not show: not explained", ["roman", "US2"], SEEN),
        ("the epoch and a unit visible in the model", ["roman", "US1"], SEEN),
        ("a unit visible in the model", ["US1"], SEEN),
        ("the model itself", ["RM"], []),
        ("the document that publishes the model", ["D01"], PUBLISHED),
        ("the document that holds the model's file", ["D01"], HELD),
        ("another document", ["D02"], PUBLISHED),
        ("an older file: the unit bound to the RM", ["US1"], [E("US1", "has_representation_model", "RM")]),
        ("nothing is cited", [], SEEN + PUBLISHED),
    ]


def build():
    from s3dgraphy import api
    out = []
    for name, cited, more in cases():
        story = N("story", "narrative", chapters=[{"title": "1", "blocks": [
            {"block_type": "embed", "ref": ref, "view_type": "source"} for ref in cited]}])
        graph = {"graph_id": "g1", "name": "g", "nodes": NODES + [story], "edges": EDGES + more}
        g, _ = api.load_emjson({"version": "1.0", "active_graph_id": "g1",
                                "graphs": {"g1": json.loads(json.dumps(graph))}})
        out.append({"name": name, "graph": graph, "expect": api.unexplained_reconstructions(g)})
    return {"about": "MICRO-COL6 (E.D. 28 Dec 2026): citing an epoch does not explain its models. "
                     "Written by make_unexplained_reconstructions_parity.py.", "cases": out}


def text():
    return json.dumps(build(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    OUT.write_text(text(), encoding="utf-8")
    print(OUT)
