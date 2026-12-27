"""MICRO-COL3 point 5 — a stable id born again in the second of its removal
(PT136, question 3): the cases s3dgraphy.crdt and EMStudio ``crdt.ts`` must
answer alike.

The tombstone is at the millisecond (``op.ts``), the stamps a payload carries
at the second: a node re-created by an OLD client (no field clocks of its
own) in the same second as its removal read as older than the tomb and
stayed dead in the room while it lived on that client's screen. The birth is
now compared with the tomb at the same precision — the add's clock — and the
tie rule stays the one of every resurrection: the birth must be LATER than
the tomb (the same clock: the removal stands; the same instant and two
hands: the declared ``tie-author``, the smaller iD).

Unlike the other crdt parity files these ops are applied IN THE ORDER GIVEN
(a re-creation follows the removal it saw): each case is ``{name, section,
ops, expect: {alive, digest}}`` — ``alive`` the presence of ``id`` after the
ops (a node: :func:`s3dgraphy.crdt.is_removed`; an edge: no ``removed`` mark),
``digest`` the canonical digest of the section.

Run: python tests/fixtures/make_crdt_rebirth_parity.py —
tests/test_col3_rm_epoca_e_us_visibile.py checks the file equals what this writes.
"""
import copy
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "crdt-parity-rebirth.json"
sys.path.insert(0, str(HERE.parents[1] / "src"))

from s3dgraphy import crdt  # noqa: E402
from s3dgraphy.container import content_digest  # noqa: E402

A = "0000-0000-0000-001X"   # the smaller iD
B = "0000-0000-0000-0028"
SEC = "2026-12-27T12:00:00"
RM = "representation_model.a1b2c3"


def section(*nodes, edges=()):
    return {"graph_id": "stanza", "name": "Stanza", "nodes": list(nodes), "edges": list(edges)}


def rm(**data):
    return {"id": RM, "node_type": "representation_model", "name": "Rilievo 2026",
            "description": "placed photogrammetric model", **({"data": data} if data else {})}


def add(ts, by=A, node=None):
    return {"op": "add_node", "id": RM, "node": copy.deepcopy(node or rm()), "ts": f"{SEC}.{ts}Z",
            "author": by}


def remove(ts, by=A):
    return {"op": "remove_node", "id": RM, "ts": f"{SEC}.{ts}Z", "author": by}


def edge_op(kind, ts, by=A):
    return {"op": kind, "id": "D1__has_representation_model__" + RM, "source": "D1",
            "target": RM, "edge_type": "has_representation_model", "ts": f"{SEC}.{ts}Z", "author": by}


def _digest(s):
    return content_digest({"graphs": {s["graph_id"]: s}, "active_graph_id": s["graph_id"]})


def run(sec, ops, *, of="node"):
    s = copy.deepcopy(sec)
    for op in copy.deepcopy(ops):
        crdt.apply_op_to_section(s, op)
    if of == "node":
        alive = not crdt.is_removed(next(n for n in s["nodes"] if n["id"] == RM))
    else:
        e = next(e for e in s["edges"] if e["target"] == RM)
        alive = "removed" not in (e.get("attributes") or {})
    return {"alive": alive, "digest": _digest(s)}


def cases():
    out = []
    empty = section()

    def case(name, sec, ops, of="node"):
        out.append({"name": name, "of": of, "section": sec, "ops": ops, "expect": run(sec, ops, of=of)})

    born = [add("100")]
    case("an old client re-creates it 400 ms after the removal, in the same second: alive",
         empty, born + [remove("300"), add("700")])
    case("…at the same millisecond, the same hand: the removal stands",
         empty, born + [remove("300"), add("300")])
    case("…at the same millisecond, the greater iD re-creates what the smaller removed: the removal stands",
         empty, born + [remove("300", A), add("300", B)])
    case("…at the same millisecond, the smaller iD re-creates what the greater removed: alive",
         empty, born + [remove("300", B), add("300", A)])
    case("an add older than the removal (a late copy): the removal stands",
         empty, born + [remove("300"), add("200")])
    case("a newer client clocks the birth itself (bornAfter): alive, its clocks kept",
         empty, born + [remove("300"), add("700", node=rm(field_clocks={
             "name": {"ts": f"{SEC}.301Z", "by": A}, "description": {"ts": f"{SEC}.301Z", "by": A}}))])
    case("a re-creation carrying one stale field clock and one field without: alive",
         empty, born + [remove("300"), add("700", node=rm(field_clocks={
             "name": {"ts": f"{SEC}.050Z", "by": A}}))])
    case("re-created twice (the same op again): the same state",
         empty, born + [remove("300"), add("700"), add("700")])
    case("removed again after the re-creation: dead",
         empty, born + [remove("300"), add("700"), remove("900")])
    docs = section({"id": "D1", "node_type": "document", "name": "D.01",
                    "data": {"created_at": f"{SEC}Z", "created_by": A}},
                   rm(created_at=f"{SEC}Z", created_by=A))
    case("an edge removed and added again in the same second: alive",
         docs, [edge_op("add_edge", "100"), edge_op("remove_edge", "300"), edge_op("add_edge", "700")],
         of="edge")
    case("…at the same millisecond, the same hand: the removal stands",
         docs, [edge_op("add_edge", "100"), edge_op("remove_edge", "300"), edge_op("add_edge", "300")],
         of="edge")
    return out


def payload():
    return {"note": __doc__.split("\n\n")[0].replace("\n", " ") + " (MICRO-COL3 point 5, E.D. 27 Dec 2026; "
                    "the ops in the order given, see make_crdt_rebirth_parity.py)",
            "cases": cases()}


def render() -> str:
    return json.dumps(payload(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    OUT.write_text(render(), encoding="utf-8")
    print(f"{OUT.name}: {len(payload()['cases'])} cases")
