"""The answers s3Dgraphy and EMStudio must share about a file written with an
extension that is not here (MICRO-EXT1, 28 Dec 2026).

Reads `simx.em.json` (made by `make_fixture.py`) and writes `parity.json`: what
is counted as unknown, what the file is after a round trip, what a room keeps.
`python tests/fixtures/foreign/make_parity.py` from the root of the repository;
`tests/test_ext1_un_file_si_apre_sempre.py` checks the file is this.
"""
import copy
import json
from pathlib import Path

HERE = Path(__file__).parent


def text(value):
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def document():
    return json.loads((HERE / "simx.em.json").read_text(encoding="utf-8"))


def comparable(doc):
    """A document without what every writer writes of its own: who wrote it, the
    versions it follows, the copy of the active layout, the class `label` that
    s3Dgraphy adds to a unit."""
    doc = copy.deepcopy(doc)
    for key in ("generator", "datamodel_versions", "ontology_versions",
                "version", "schema_version", "last_editor"):
        doc["header"].pop(key, None)
    doc.pop("layout", None)
    doc.pop("version", None)
    for section in doc["graphs"].values():
        for node in section["nodes"] if isinstance(section, dict) else ():
            if node["node_type"] == "US":
                node.get("data", {}).pop("label", None)
                if not node.get("data"):
                    node.pop("data", None)
    return doc


def op_cases():
    from s3dgraphy.crdt import apply_op_to_section
    from s3dgraphy.graph import Graph
    from s3dgraphy.room_import.inventory import seed_ops
    a = {"ts": "2026-12-28T10:00:00.000Z", "author": "A"}
    b = {"ts": "2026-12-28T11:00:00.000Z", "author": "B"}
    edge = {"op": "add_edge", "id": "x", "source": "sim1", "target": "us1",
            "edge_type": "simx:simulates"}
    node = {"id": "sim1", "node_type": "simx:simulation", "name": "SIM.01"}
    empty = {"nodes": [], "edges": []}
    cases = {
        "a room is seeded: nothing of the section is lost":
            seed_ops(Graph("G1"), document()["graphs"]["G1"]),
        "the unknown keys of an edge travel in `extra`; two values settle on the greater JSON":
            [{**edge, **a, "extra": {"w": 1, "only_a": True}},
             {**edge, **b, "extra": {"w": 2, "only_b": True}}],
        "`extra` never touches the keys of the format":
            [{**edge, **a, "extra": {"source": "forged", "attributes": {"k": 1}, "ok": 1}}],
        "the unknown keys of a node survive a merge":
            [{"op": "add_node", "node": {**node, "simx_state": {"t": 1}, "a": 1}, **a},
             {"op": "add_node", "node": {**node, "simx_state": {"t": 2}, "b": 2}, **b}],
    }
    out = []
    for name, ops in cases.items():
        section = copy.deepcopy(empty)
        for op in copy.deepcopy(ops):
            apply_op_to_section(section, op)
        out.append({"name": name, "before": empty, "ops": ops, "after": section})
    return out


def parity():
    from s3dgraphy.container import build_container, parse_container
    container, _warnings = parse_container(document())
    return {
        "_comment": "MICRO-EXT1. The document is simx.em.json. `unknown` = what a reader without "
                    "the extension counts. `round_trip` = the file read and saved, without "
                    "header.generator / datamodel_versions / ontology_versions / schema_version / "
                    "last_editor, the top-level layout and version, and the class label of a US: "
                    "it equals the document without the same keys. `ops` = apply `ops` to "
                    "`before`, in this order or reversed: `after`, the order of the lists apart.",
        "unknown": container.unknown.as_dict(),
        "round_trip": comparable(json.loads(json.dumps(build_container(container)))),
        "ops": op_cases(),
    }


if __name__ == "__main__":
    (HERE / "parity.json").write_text(text(parity()), encoding="utf-8")
