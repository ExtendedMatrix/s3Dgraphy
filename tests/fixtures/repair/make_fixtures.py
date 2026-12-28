"""The fixtures of the repairer (MICRO-RIP1): one file per fault.

Deterministic: ``python tests/fixtures/repair/make_fixtures.py`` writes the
same bytes every time. Each fixture is a small, sound em.json (``sound``
legacy single-graph, ``container`` two graphs) spoilt in ONE way; the name
says which (``<code>__<variant>.em.json``, the code with ``.`` → ``-``).
"""

from __future__ import annotations

import copy
import io
import json
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))

HEADER = {"format": "em.json", "version": "1.1", "schema_version": 3}


def _graph(gid, prefix=""):
    def nid(x):
        return f"{prefix}{x}"
    return {
        "graph_id": gid,
        "name": f"Graph {gid}",
        "nodes": [
            {"id": f"geo_{gid}", "node_type": "geo_position", "name": "Geo",
             "data": {"epsg": 4326, "shift_x": 0, "shift_y": 0, "shift_z": 0}},
            {"id": nid("us1"), "node_type": "US", "name": "US1",
             "description": "Floor in opus spicatum"},
            {"id": nid("us2"), "node_type": "US", "name": "US2",
             "description": "Levelling layer"},
            {"id": nid("us3"), "node_type": "US", "name": "US3",
             "description": "Wall foundation"},
            {"id": nid("ep1"), "node_type": "EpochNode", "name": "Roman",
             "data": {"start_time": -100, "end_time": 400}},
        ],
        "edges": [
            {"id": nid("e1"), "edge_type": "is_after", "source": nid("us1"), "target": nid("us2")},
            {"id": nid("e2"), "edge_type": "is_after", "source": nid("us2"), "target": nid("us3")},
            {"id": nid("e3"), "edge_type": "has_first_epoch", "source": nid("us1"),
             "target": nid("ep1")},
        ],
    }


def sound():
    return {"header": dict(HEADER), "graph": _graph("rip1")}


def container():
    g1, g2 = _graph("rip1"), _graph("rip2", "b_")
    g1["layout"] = {"positions": {"us1": {"x": 0, "y": 0}, "us2": {"x": 0, "y": 80}}}
    g2["layout"] = {"positions": {"b_us1": {"x": 0, "y": 0}}}
    return {"header": dict(HEADER), "graphs": {"rip1": g1, "rip2": g2},
            "active_graph_id": "rip1", "layout": copy.deepcopy(g1["layout"])}


def dump(doc, indent=2):
    return (json.dumps(doc, ensure_ascii=False, indent=indent) + "\n").encode("utf-8")


def fixtures():
    out = {}
    base = dump(sound())
    out["sound.em.json"] = base
    out["sound-container.em.json"] = dump(container())
    # ── the file ──
    out["file-empty.em.json"] = b""
    out["file-zeros.em.json"] = b"\x00" * 4096
    out["file-zero_tail.em.json"] = base[: len(base) // 2] + b"\x00" * 2048
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        info = zipfile.ZipInfo("rip1.em.json", date_time=(2026, 12, 25, 0, 0, 0))
        zf.writestr(info, base)
    out["file-zip.em.json"] = buf.getvalue()
    out["file-bom__utf8.em.json"] = b"\xef\xbb\xbf" + base
    out["file-bom__utf16.em.json"] = base.decode("utf-8").encode("utf-16")
    out["file-encoding.em.json"] = base.replace(b"opus spicatum", b"opus spicatum (\xe0 spina)")
    ours = sound()
    theirs = sound()
    ours["graph"]["nodes"][1]["description"] = "Floor in opus spicatum, burnt"
    theirs["graph"]["nodes"][1]["description"] = "Floor in opus spicatum, repaired"
    a, b = dump(ours).decode().splitlines(True), dump(theirs).decode().splitlines(True)
    i = next(k for k, (x, y) in enumerate(zip(a, b)) if x != y)
    out["file-conflict_markers.em.json"] = "".join(
        a[:i] + ["<<<<<<< HEAD\n", a[i], "=======\n", b[i], ">>>>>>> theirs\n"] + a[i + 1:]
    ).encode("utf-8")
    out["file-control_characters.em.json"] = base.replace(
        b"Levelling layer", b"Levelling\tlayer\nwith tiles")
    cut = base.index(b'"name": "US3"')
    out["file-truncated.em.json"] = base[:cut + 8]
    out["file-syntax_error.em.json"] = base.replace(b'"name": "US2",', b'"name": "US2" "', 1)
    out["file-trailing_data.em.json"] = base + b'{"header": {"format": "em.json"}}\n'
    nan = sound()
    out["file-nan.em.json"] = dump(nan).replace(b'"end_time": 400', b'"end_time": NaN')
    out["file-duplicate_keys.em.json"] = base.replace(
        b'"name": "US2",', b'"name": "US2",\n      "name": "US 2 bis",', 1)
    out["file-onedrive_conflict_copy__rip1-DESKTOP-AB12CD3.em.json"] = base
    out["file-not_a_document.em.json"] = b"[1, 2, 3]\n"
    # ── the container ──
    d = sound(); del d["header"]["format"]
    out["container-header_format.em.json"] = dump(d)
    d = sound(); d["header"]["version"] = "2.0"
    out["container-unknown_version.em.json"] = dump(d)
    d = sound(); d["header"]["schema_version"] = 99
    out["container-newer_schema.em.json"] = dump(d)
    d = container(); d["graphs"] = list(d["graphs"].values())
    out["container-wrong_block__graphs_list.em.json"] = dump(d)
    d = container(); d["graphs"]["broken"] = "not a graph"
    out["container-wrong_block__member.em.json"] = dump(d)
    d = sound(); d["graph"]["edges"] = None
    out["container-wrong_block__edges_null.em.json"] = dump(d)
    d = sound(); d["graph"]["nodes"].append("US4")
    out["container-wrong_block__node.em.json"] = dump(d)
    d = sound(); del d["graph"]["graph_id"]
    out["container-missing_graph_id.em.json"] = dump(d)
    d = container(); d["graphs"]["rip2"]["graph_id"] = "rip1"
    out["container-duplicate_graph_id.em.json"] = dump(d)
    d = container(); d["active_graph_id"] = "rip9"
    out["container-missing_active_graph.em.json"] = dump(d)
    from_ = container()
    d = copy.deepcopy(from_)
    d["version"] = {"number": 3, "id": "sha256:000000000000",
                    "was_revision_of": "sha256:111111111111",
                    "modified_at": "2026-12-24T10:00:00Z"}
    out["container-version_mismatch.em.json"] = dump(d)
    # ── the graph ──
    d = sound(); d["graph"]["nodes"].append({"node_type": "US", "name": "US4"})
    out["graph-node_without_id.em.json"] = dump(d)
    d = sound(); d["graph"]["nodes"].append({"id": "us4", "name": "US4"})
    d["graph"]["edges"].append({"id": "e4", "edge_type": "is_after", "source": "us3",
                                "target": "us4"})
    out["graph-node_without_type.em.json"] = dump(d)
    d = sound(); d["graph"]["nodes"].append(copy.deepcopy(d["graph"]["nodes"][2]))
    out["graph-duplicate_node.em.json"] = dump(d)
    d = sound(); n = copy.deepcopy(d["graph"]["nodes"][2]); n["name"] = "US2 (another)"
    d["graph"]["nodes"].append(n)
    out["graph-node_id_conflict.em.json"] = dump(d)
    d = sound(); d["graph"]["nodes"].append({"id": "us4", "node_type": "FutureUnit",
                                            "name": "US4"})
    out["graph-unknown_node_type.em.json"] = dump(d)
    d = sound(); d["graph"]["edges"].append({"id": "e4", "edge_type": "is_future_of",
                                            "source": "us1", "target": "us3"})
    out["graph-unknown_edge_type.em.json"] = dump(d)
    d = sound(); d["graph"]["edges"].append({"id": "e4", "edge_type": "is_after",
                                            "source": "us3", "target": "us9"})
    out["graph-dangling_edge.em.json"] = dump(d)
    d = sound(); d["graph"]["edges"].append({"id": "e4", "source": "us1", "target": "us3"})
    out["graph-edge_without_type.em.json"] = dump(d)
    d = sound(); d["graph"]["edges"].append(copy.deepcopy(d["graph"]["edges"][0]))
    out["graph-duplicate_edge.em.json"] = dump(d)
    d = sound(); d["graph"]["edges"].append({"id": "e1", "edge_type": "is_after",
                                            "source": "us1", "target": "us3"})
    out["graph-edge_id_conflict.em.json"] = dump(d)
    d = sound(); d["graph"]["edges"].append({"id": "e1bis", "edge_type": "is_after",
                                            "source": "us1", "target": "us2"})
    out["graph-duplicate_relation.em.json"] = dump(d)
    d = sound(); d["graph"]["edges"].append({"id": "e4", "edge_type": "is_after",
                                            "source": "us3", "target": "us1"})
    out["graph-order_cycle.em.json"] = dump(d)
    d = sound(); d["graph"]["nodes"][4]["data"] = {"start_time": 400, "end_time": -100}
    out["graph-epoch_reversed.em.json"] = dump(d)
    # ── what the file keeps outside its graphs (MICRO-EXT2) ──
    d = container(); d["graphs"]["rip1"]["links"] = [
        {"id": "l1", "edge_type": "is_after", "source": "us9",
         "target": {"graph_id": "rip2", "node_id": "b_us1"}}]
    out["graph-dangling_link.em.json"] = dump(d)
    d = sound(); d["set_aside"] = {"rip1": {"nodes": [
        {"node_type": "US", "name": "US4"}, {"id": "us5", "name": "US5"},
        {"id": "us2", "node_type": "US", "name": "US2 (another)"},
        {"id": "us6", "node_type": "US", "name": "US6"}]}}
    out["graph-set_aside_node.em.json"] = dump(d)
    d = container(); d["set_aside"] = {"rip1": {"edges": [
        {"id": "back", "edge_type": "is_after", "source": "us1", "target": "us3"},
        {"id": "gone", "edge_type": "is_after", "source": "us3", "target": "us9"},
        {"id": "across", "edge_type": "is_after", "source": "us3", "target": "b_us1"},
        {"id": "typeless", "source": "us2", "target": "us3"},
        {"id": "e1", "edge_type": "is_after", "source": "us1", "target": "us3"}]}}
    out["graph-set_aside_edge.em.json"] = dump(d)
    d = container(); d["set_aside"] = {"rip1": {"links": [
        {"id": "l1", "edge_type": "is_after", "source": "us1",
         "target": {"graph_id": "rip2", "node_id": "b_us1"}}, "not a link"]}}
    out["graph-set_aside_link.em.json"] = dump(d)
    return out


def main():
    for name, data in fixtures().items():
        with open(os.path.join(HERE, name), "wb") as fh:
            fh.write(data)
    print(f"{len(fixtures())} fixtures written to {HERE}")


if __name__ == "__main__":
    main()
