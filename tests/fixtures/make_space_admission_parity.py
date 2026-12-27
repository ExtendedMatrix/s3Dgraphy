"""MICRO-COL1 point 5 — the cases s3dgraphy.photogrammetry.space_admission,
EMStudio and StratiGraph Server answer alike: may this model enter the Space?

Each case: the graph as a minimal em.json (``graph``), the question (``ask``:
``{"model": id}`` reads the placement in force of a model; ``{"transform":
{...}}`` judges a NEW placement, given as the keyword arguments of a
RegistrationTransformNode — the origins and the sensors) and the answer
(``expect``: verdict, system, state, placement, the missing components as
``[component, origin]``, the signal codes, the transform in force). The
English sentence (``message``) is not part of the contract.

Run: python tests/fixtures/make_space_admission_parity.py —
tests/test_col1_sistema_locale.py checks the file equals what this writes.
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "space-admission-parity.json"

C = ("scale", "levelling", "orientation", "position")
GEO = {"georeferenced": {"epsg": 32633, "shift_x": 2355500.0, "shift_y": 4617500.0,
                         "shift_z": 0.0},
       "local": {"shift_x": 0.0, "shift_y": 0.0, "shift_z": 0.0},
       "legacy_default": {"epsg": 4326, "shift_x": 0.0, "shift_y": 0.0,
                          "shift_z": 0.0}}


def origins(scale=None, levelling=None, orientation=None, position=None):
    out = {}
    for c, o in zip(C, (scale, levelling, orientation, position)):
        if o is not None:
            out[f"{c}_origin"] = o
    return out


def graph(study, transforms=(), with_gcp=False, model=True):
    """A room: the anchor, a document, an RM holding a glb, and the
    transforms on the glb (each ``(id, created_at, data)``)."""
    nodes = [{"id": "geo_g", "node_type": "geo_position", "name": "geo_position",
              "data": dict(GEO[study])},
             {"id": "doc", "node_type": "document", "name": "Serie US 42", "data": {}},
             {"id": "rm", "node_type": "representation_model", "name": "US 42", "data": {}},
             {"id": "glb", "node_type": "resource", "name": "US 42 · model",
              "data": {"url": "us42.glb", "url_type": "3d_model"}}]
    edges = [{"id": "e_doc_rm", "source": "doc", "target": "rm",
              "edge_type": "has_representation_model"},
             {"id": "e_rm_glb", "source": "rm", "target": "glb",
              "edge_type": "has_linked_resource"}]
    if not model:
        nodes, edges = nodes[:3], edges[:1]
    for tid, at, data in transforms:
        d = {"scale": 1.0, "translation": [0.0, 0.0, 0.0],
             "rotation": [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
             **data}
        if at:
            d["created_at"] = at
        nodes.append({"id": tid, "node_type": "registration_transform",
                      "name": "Registration", "data": d})
        edges.append({"id": f"e_glb_{tid}", "source": "glb", "target": tid,
                      "edge_type": "has_registration_transform"})
    if with_gcp:
        nodes.append({"id": "gcp", "node_type": "gcp_set", "name": "GCP",
                      "data": {"crs": "EPSG:32633", "points": []}})
        edges.append({"id": "e_t_gcp", "source": transforms[0][0], "target": "gcp",
                      "edge_type": "has_gcp_set"})
    return {"header": {"format": "em.json", "version": "1.0"},
            "graphs": {"g": {"graph_id": "g", "name": "g",
                             "nodes": nodes, "edges": edges}}}


AT1, AT2 = "2026-12-20T10:00:00Z", "2026-12-27T10:00:00Z"
FOUR_PRIOR = origins("prior", "prior", "prior", "prior")
LOCAL_FRAME = origins("prior", "prior", "arbitrary", "arbitrary")


def cases():
    out = []

    def add(name, g, ask):
        out.append({"name": name, "graph": g, "ask": ask})

    # ── a new placement (the promotion), every combination that changes it ──
    combos = [
        ("four priors", FOUR_PRIOR),
        ("four controls", origins("control", "control", "control", "control")),
        ("a local frame: scale and levelling measured, orientation and position arbitrary",
         LOCAL_FRAME),
        ("only the position arbitrary", origins("prior", "prior", "prior", "arbitrary")),
        ("only the orientation arbitrary", origins("prior", "control", "arbitrary", "prior")),
        ("orientation not declared", origins("prior", "prior", None, "arbitrary")),
        ("position not declared", origins("prior", "prior", "arbitrary", None)),
        ("scale arbitrary", origins("arbitrary", "prior", "arbitrary", "arbitrary")),
        ("scale not declared", origins(None, "prior", "arbitrary", "arbitrary")),
        ("levelling arbitrary", origins("prior", "arbitrary", "arbitrary", "arbitrary")),
        ("levelling not declared", origins("prior", None, "prior", "prior")),
        ("nothing declared", {}),
        ("a LiDAR scan: scale only", {**origins("prior", "arbitrary", "arbitrary", "arbitrary"),
                                      "sensors": {"scale": "lidar"}}),
        ("by hand, with what it rests on", {**origins("prior", "prior", "arbitrary", "arbitrary"),
                                            "sensors": {"scale": "measured_distance",
                                                        "levelling": "imu_gravity"}}),
    ]
    for study in ("georeferenced", "local", "legacy_default"):
        for label, t in combos:
            add(f"new placement · {study} · {label}", graph(study),
                {"transform": t})

    # ── the placement in force of a model ──────────────────────────────────
    for study in ("georeferenced", "local"):
        add(f"in force · {study} · four priors",
            graph(study, [("t1", AT1, FOUR_PRIOR)]), {"model": "glb"})
        add(f"in force · {study} · a local frame (signalled when georeferenced)",
            graph(study, [("t1", AT1, LOCAL_FRAME)]), {"model": "rm"})
        add(f"in force · {study} · read from the RM",
            graph(study, [("t1", AT1, FOUR_PRIOR)]), {"model": "rm"})
        add(f"in force · {study} · placed again without the scale",
            graph(study, [("t1", AT1, FOUR_PRIOR),
                          ("t2", AT2, origins(None, "prior", "prior", "prior"))]),
            {"model": "rm"})
        add(f"in force · {study} · placed again, measured, after a local frame",
            graph(study, [("t1", AT1, LOCAL_FRAME), ("t2", AT2, FOUR_PRIOR)]),
            {"model": "rm"})
        add(f"in force · {study} · a control set, nothing declared (the shape)",
            graph(study, [("t1", AT1, {})], with_gcp=True), {"model": "glb"})
        add(f"in force · {study} · an RM with no registration transform (Blender)",
            graph(study), {"model": "rm"})
        add(f"in force · {study} · an RM with no resource at all",
            graph(study, model=False), {"model": "rm"})
    return out


def answer(doc, ask):
    from s3dgraphy.importer.emjson_importer import parse_emjson
    from s3dgraphy.nodes.georeferencing_node import RegistrationTransformNode
    from s3dgraphy.photogrammetry import space_admission
    g, _ = parse_emjson(doc)
    if "transform" in ask:
        kw = dict(ask["transform"])
        t = RegistrationTransformNode("new", **kw)
        res = space_admission(g, transform=t)
    else:
        res = space_admission(g, ask["model"])
    return {"verdict": res["verdict"], "system": res["system"],
            "state": res["state"], "placement": res["placement"],
            "missing": [[m["component"], m["origin"]] for m in res["missing"]],
            "signals": [s["code"] for s in res["signals"]],
            "transform_id": res["transform_id"]}


def build():
    rows = []
    for case in cases():
        rows.append({**case, "expect": answer(case["graph"], case["ask"])})
    return {"about": ("MICRO-COL1 (5): may a model enter the Space? The cases "
                      "s3dgraphy.photogrammetry.space_admission, EMStudio and "
                      "StratiGraph Server answer alike. Georeferenced study: four "
                      "components measured. Not georeferenced: a local system — "
                      "scale and levelling measured, orientation and position "
                      "measured or declared arbitrary. No registration transform: "
                      "unsaid. ask.transform = a new placement (keyword arguments of "
                      "a RegistrationTransformNode); ask.model = the placement in "
                      "force. Written by make_space_admission_parity.py."),
            "cases": rows}


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), indent=1, ensure_ascii=False))
    print(OUT, len(build()["cases"]), "cases")
