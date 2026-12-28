"""Writes tests/fixtures/models-showing-parity.json (MICRO-COL9, 2): the models
a unit is visible in, read alike by s3dgraphy.visible_in.models_showing and
EMStudio's «Visible in» (visible-in.ts, main.ts). A photograph is not a model.
Each case: ``graph``, ``ask`` (the unit), ``expect`` (the rows) and
``is_model`` (every resource). tests/test_col9_due_risposte_uguali.py checks
that the file is what this script writes.

    python tests/fixtures/make_models_showing_parity.py
"""
from __future__ import annotations

import json
import pathlib

OUT = pathlib.Path(__file__).resolve().parent / "models-showing-parity.json"


def N(i, t, name=None, **data):
    return {"id": i, "node_type": t, "name": name or i, "description": "", "data": data}


def E(s, et, t):
    return {"id": f"{s}_{et}_{t}", "source": s, "target": t, "edge_type": et}


LINK = "has_linked_resource"
NODES = [N("US1", "US"), N("DOC", "document"), N("RM", "representation_model"),
         N("said", "resource", url="https://example.org/viewer/12", resource_type="3d_model"),
         N("glb", "resource", url="models/wall.GLB?v=2#a"), N("held", "resource", url="models/12"),
         N("tiles", "resource", url="tiles/trench/tileset.json"),
         N("blend", "resource", url="blend://scene/wall"), N("named", "resource", name="wall.obj", url="files/77"),
         N("photo", "resource", url="photos/wall.jpg", resource_type="image"), N("bare", "resource", url="files/78"),
         N("fake", "resource", url="photos/wall.glb.jpg"), N("json", "resource", url="data/my_tileset.json"),
         N("region", "annotation_region", geometry_kind="polygon"), N("D.1", "extractor"),
         N("height", "property", property_type="height")]
READ = [E("US1", "has_property", "height"), E("height", "has_data_provenance", "D.1"), E("D.1", "extracted_from", "region")]


def cases():
    links = [n["id"] for n in NODES if n["node_type"] == "resource"]
    return [
        ("a photograph the unit links is not a model", [E("US1", LINK, "photo")]),
        ("a photograph and a model: the model only", [E("US1", LINK, "photo"), E("US1", LINK, "said")]),
        ("everything linked: a model by its type, its RM, its address or its name",
         [E("US1", LINK, x) for x in links] + [E("RM", LINK, "held")]),
        ("the unit is outlined on a photograph", READ + [E("region", "is_on_resource", "photo")]),
        ("the unit is measured on a model", READ + [E("region", "is_on_resource", "glb")]),
        ("the document holds a photograph and a model",
         [E("US1", "has_documentation", "DOC"), E("DOC", LINK, "photo"), E("DOC", LINK, "said")]),
        ("an older file: the unit bound to the RM", [E("US1", "has_representation_model", "RM"), E("RM", LINK, "held")]),
        ("nothing linked", []),
    ]


def build():
    from s3dgraphy import api
    from s3dgraphy.visible_in import is_model, models_showing
    out = []
    for name, edges in cases():
        graph = {"graph_id": "g1", "name": "g", "nodes": NODES, "edges": edges}
        g, _ = api.load_emjson({"version": "1.0", "active_graph_id": "g1",
                                "graphs": {"g1": json.loads(json.dumps(graph))}})
        out.append({"name": name, "graph": graph, "ask": "US1", "expect": models_showing(g, "US1"),
                    "is_model": {n["id"]: is_model(g, n["id"]) for n in NODES if n["node_type"] == "resource"}})
    return {"about": "MICRO-COL9: the models a unit is visible in, as s3dgraphy.visible_in.models_showing and EMStudio's "
                     "«Visible in» read them. Written by make_models_showing_parity.py.", "cases": out}


def text():
    return json.dumps(build(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    OUT.write_text(text(), encoding="utf-8")
    print(OUT)
