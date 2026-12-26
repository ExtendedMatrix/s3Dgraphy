"""Writes tests/fixtures/no-cycle-parity.json (MICRO-RIP4, 5): the cases the
guardian of cycles in time answers, s3dgraphy.temporal.no_cycle in Python and
EMStudio's frontend/src/no-cycle.ts alike. Deterministic: the inputs are
written here, the answers are the Python guardian's (checked once against
no-cycle.ts, see the RIP4 report). tests/test_rip4_guardiano_dei_cicli.py
checks that the file is what this script writes.

    python tests/fixtures/make_no_cycle_parity.py
"""

from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "no-cycle-parity.json")


def U(i, t="US"):
    return {"id": i, "name": i, "node_type": t}


def E(s, t, et="is_after", eid=None):
    return {"id": eid or f"{s}_{et}_{t}", "source": s, "target": t, "edge_type": et}


UNITS = [U(x) for x in ("A", "B", "C", "D", "X", "Y")]


def cases():
    out = []

    def case(name, edges, rels, nodes=None):
        out.append({"name": name, "nodes": nodes or UNITS, "edges": edges,
                    "relations": [list(r) for r in rels]})

    case("a unit after itself", [], [("A", "A", "is_after")])
    case("a unit contemporary with itself", [], [("A", "A", "has_same_time")])
    case("direct: A after B while B after A", [E("B", "A")], [("A", "B", "is_after")])
    case("a long road", [E("B", "C"), E("C", "D"), E("D", "A")], [("A", "B", "is_after")])
    case("the same direction again", [E("A", "B"), E("B", "C")], [("A", "C", "is_after")])
    case("a sibling", [E("A", "B")], [("C", "B", "is_after")])
    case("contemporary with an older one", [E("A", "B"), E("B", "C")], [("C", "A", "has_same_time")])
    case("bonded_to between ordered units", [E("A", "B")], [("A", "B", "bonded_to")])
    case("contemporary twice", [E("A", "B", "has_same_time")], [("A", "B", "equals")])
    case("order between contemporaries", [E("A", "B", "has_same_time")], [("A", "B", "is_after")])
    case("a road across a contemporaneity",
         [E("B", "C"), E("C", "X", "has_same_time"), E("X", "A")], [("A", "B", "is_after")])
    case("is_before then is_after", [E("A", "B", "is_before")], [("A", "B", "is_after")])
    case("the same fact said twice", [E("A", "B", "is_before")], [("B", "A", "is_after")])
    case("cuts both ways", [E("A", "B", "cuts")], [("B", "A", "cuts")])
    case("is_cut_by then cuts", [E("A", "B", "is_cut_by")], [("A", "B", "cuts")])
    case("is_cut_by then overlies", [E("A", "B", "is_cut_by")], [("B", "A", "overlies")])
    case("fills / is_filled_by", [E("A", "B", "fills")], [("A", "B", "is_filled_by")])
    case("abuts both ways", [E("A", "B", "abuts")], [("B", "A", "abuts")])
    case("overlies / is_overlain_by", [E("A", "B", "overlies")], [("A", "B", "is_overlain_by")])
    case("contrasts_with orders nothing", [E("A", "B")], [("B", "A", "contrasts_with")])
    case("is_part_of orders nothing", [E("A", "B")], [("B", "A", "is_part_of")])
    case("three together, the third closes", [],
         [("A", "B", "is_after"), ("B", "C", "is_after"), ("C", "A", "is_after")])
    case("three together, no cycle", [],
         [("A", "B", "is_after"), ("B", "C", "is_after"), ("A", "C", "is_after")])
    case("through a unit not yet in the graph", [],
         [("A", "Z1", "is_after"), ("Z1", "A", "is_after")])
    case("epochs left out", [E("A", "EP")], [("EP", "A", "is_after")],
         nodes=UNITS + [U("EP", "EpochNode")])
    knot = [E("A", "B"), E("B", "A", "is_after", "BA")]
    case("inside a knot already there", knot, [("A", "B", "cuts")])
    case("elsewhere beside a knot", knot, [("C", "D", "is_after")])
    case("a new cycle through the knot", knot,
         [("B", "C", "is_after"), ("C", "A", "is_after")])
    case("a removed relation is not read",
         [dict(E("B", "A"), attributes={"removed": True})], [("A", "B", "is_after")])
    return out


def random_case():
    # the LCG of check-no-cycle.mjs, seed 7
    seed = [7]

    def rnd():
        seed[0] = (seed[0] * 1103515245 + 12345) % 2147483648
        return seed[0] / 2147483648

    ids = [f"n{i}" for i in range(40)]
    edges = []
    for i in range(70):
        a, b = int(rnd() * 40), int(rnd() * 40)
        if a == b:
            continue
        et = "has_same_time" if rnd() < 0.15 else ("is_after" if rnd() < 0.5 else "is_before")
        edges.append(E(ids[a], ids[b], et, f"e{i}"))
    rels = []
    for frm in ids[:6]:
        for to in ids:
            for et in ("is_after", "is_before", "has_same_time", "cuts"):
                rels.append([frm, to, et])
    return {"nodes": [U(x) for x in ids], "edges": edges, "relations": rels}


def answer(ref):
    if ref is None:
        return None
    return {"kind": ref.kind, "newer": ref.newer, "older": ref.older,
            "edge": [ref.edge["source"], ref.edge["target"], ref.edge["edge_type"]],
            "road": [[s.frm, s.rel, s.to, s.edge.get("id")] for s in ref.road],
            "direct": (ref.direct or {}).get("id")}


def build():
    from s3dgraphy.temporal.no_cycle import CycleIndex, check_relations
    out = []
    for c in cases():
        ix = CycleIndex(c["nodes"], c["edges"])
        c["expect"] = answer(check_relations(ix, [tuple(r) for r in c["relations"]]))
        out.append(c)
    rc = random_case()
    ix = CycleIndex(rc["nodes"], rc["edges"])
    rc["expect"] = [answer(check_relations(ix, [tuple(r)])) for r in rc["relations"]]
    return {"about": "MICRO-RIP4 (5): the cases s3dgraphy.temporal.no_cycle and "
                     "EMStudio no-cycle.ts answer alike. Each case: nodes, edges, the "
                     "relations written together (source, target, edge_type), the "
                     "expected first refusal or null. «random»: each relation is "
                     "checked alone. Written by make_no_cycle_parity.py.",
            "cases": out, "random": rc}


def text():
    return json.dumps(build(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text())
    print(OUT)
