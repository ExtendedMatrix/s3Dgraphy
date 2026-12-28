"""The whole case of a stratigraphic event and its simulation (MICRO-COL7), with
generic names: a ceiling (VSF1) made again out of the fragments found (SF1–SF4),
its fall (SE1, 410–415), the collapse layer that holds the fragments (USM1).
Every name, date and measure here is invented.

``graph()`` builds it with the operations of the library; ``animated_glb()`` is
the small animated ``.glb`` of the simulation: three pieces named after a find,
two that nobody found, and a floor that does not move; SF4 is left out."""
from __future__ import annotations

import json
import struct

#: the pieces of the simulation: (name of the object, seconds its fall lasts)
PIECES = (("SF1", 1.0), ("SF2", 1.5), ("SF3", 2.0), ("piece_a", 1.75), ("piece_b", 1.25))
STILL = "floor"


def animated_glb(pieces=PIECES, still=STILL) -> bytes:
    """One triangle, a node for every piece, one clip each: a fall in Y with a
    key at 0 and one at the end."""
    blob, views, accessors = b"", [], []

    def accessor(values, kind, component=5126, **extra):
        nonlocal blob
        fmt = {5126: "f", 5123: "H"}[component]
        raw = struct.pack(f"<{len(values)}{fmt}", *values)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(raw)})
        blob += raw + b"\0" * (-len(raw) % 4)
        size = {"SCALAR": 1, "VEC3": 3}[kind]
        accessors.append({"bufferView": len(views) - 1, "componentType": component,
                          "count": len(values) // size, "type": kind, **extra})
        return len(accessors) - 1

    position = accessor((0, 0, 0, 1, 0, 0, 0, 0, 1), "VEC3", min=[0, 0, 0], max=[1, 0, 1])
    index = accessor((0, 1, 2), "SCALAR", 5123)
    nodes, animations = [], []
    for i, (name, seconds) in enumerate(pieces):
        nodes.append({"name": name, "mesh": 0, "translation": [i, 3, 0]})
        times = accessor((0.0, seconds), "SCALAR", min=[0.0], max=[seconds])
        fall = accessor((i, 3, 0, i, 0, 0), "VEC3")
        animations.append({"name": f"{name}Action", "samplers": [{"input": times, "output": fall}],
                           "channels": [{"sampler": 0, "target": {"node": i, "path": "translation"}}]})
    if still:
        nodes.append({"name": still, "mesh": 0})
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}],
           "nodes": nodes, "animations": animations, "accessors": accessors, "bufferViews": views,
           "buffers": [{"byteLength": len(blob)}],
           "meshes": [{"primitives": [{"attributes": {"POSITION": position}, "indices": index}]}]}
    if not animations:
        del doc["animations"]
    js = json.dumps(doc).encode()
    js += b" " * (-len(js) % 4)
    body = struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(blob), 0x004E4942) + blob
    return b"glTF" + struct.pack("<II", 2, 12 + len(body)) + body


def _doc():
    def n(i, t, name=None, **data):
        return {"id": i, "node_type": t, "name": name or i, "description": "", "data": data}

    def e(s, et, t):
        return {"id": f"{s}_{et}_{t}", "source": s, "target": t, "edge_type": et}

    finds = ["SF1", "SF2", "SF3", "SF4"]
    nodes = [n("EP1", "EpochNode", "in use", start_time=300, end_time=400),
             n("EP2", "EpochNode", "abandoned", start_time=400, end_time=600),
             n("VSF1", "VSF"), n("SE1", "SE"), n("USM1", "US"), *(n(f, "SF") for f in finds),
             n("SE1_start", "property", "absolute_time_start", property_type="absolute_time_start", value="410"),
             n("SE1_end", "property", "absolute_time_end", property_type="absolute_time_end", value="415"),
             # what is read on the simulation, by the event and by the ceiling
             n("SE1_dynamics", "property", "dynamics", property_type="notes",
               value="the ceiling falls in one block and breaks on the floor"),
             n("VSF1_height", "property", "height it was laid at", property_type="height",
               range={"min": 2.70, "max": 3.20}, unit="m"),
             n("X1", "extractor", "D.01.01"), n("X2", "extractor", "D.01.02"),
             n("D1", "document", "D.01"),
             # the moving bodies: the shape of the event
             n("SS1", "semantic_shape", "bodies of the fall")]
    edges = [e("VSF1", "has_first_epoch", "EP1"), e("USM1", "has_first_epoch", "EP2"),
             e("USM1", "is_after", "SE1"), e("SE1", "is_after", "VSF1"), e("USM1", "changed_from", "VSF1"),
             *(e(f, "is_part_of", "USM1") for f in finds), *(e(f, "has_first_epoch", "EP2") for f in finds),
             e("SE1", "has_property", "SE1_start"), e("SE1", "has_property", "SE1_end"),
             e("SE1", "has_property", "SE1_dynamics"), e("VSF1", "has_property", "VSF1_height"),
             e("SE1_dynamics", "has_data_provenance", "X1"), e("VSF1_height", "has_data_provenance", "X2"),
             e("X1", "extracted_from", "D1"), e("X2", "extracted_from", "D1"),
             e("SE1", "has_semantic_shape", "SS1")]
    return {"version": "1.0", "active_graph_id": "event",
            "graphs": {"event": {"graph_id": "event", "name": "event", "nodes": nodes, "edges": edges}}}


PARAMETERS = {"gravity": -9.81, "friction": 0.6, "seed": 7, "step": "1/240 s", "pieces": len(PIECES), "duration": 2.0}


def graph():
    """The graph, with the files of the simulation: the working file and the
    baked motion are masters, the animated glb the copy to consult."""
    from s3dgraphy import api
    from s3dgraphy.dtc.ingest import declare_derivation
    from s3dgraphy.nodes.resource_node import ResourceNode
    from s3dgraphy.room_import.inventory import media_type_for
    g, _ = api.load_emjson(_doc())
    for i, (file, tier) in enumerate((("simulation.blend", "master"), ("simulation.abc", "master"),
                                      ("simulation.glb", "distribution")), 1):
        node = ResourceNode(f"R{i}", file)
        node.data.update(tier=tier, media_type=media_type_for(file), url=file)
        if tier == "distribution":
            node.data["url_type"] = "proxy_model"        # what moves are proxies
        g.add_node(node)
        g.add_edge(f"D1_file_{i}", "D1", f"R{i}", "has_linked_resource")
    g.add_edge("SS1_file", "SS1", "R3", "has_linked_resource")
    declare_derivation(g, outputs=["R1", "R2"], act_name="fall of the ceiling", dtc_kind="simulation",
                       technique="rigid bodies", parameters=PARAMETERS,
                       software=[{"name": "a physics engine", "version": "3.25"}])
    declare_derivation(g, "R3", ["R1"], dtc_kind="export", technique="animated glb")
    return g
