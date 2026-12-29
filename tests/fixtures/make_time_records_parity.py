"""Writes tests/fixtures/time-records-parity.json (MICRO-WRN1): the studies on
which s3Dgraphy (`api.time_records`) and an interface that repeats it say the
same contradictions in time, the same sentences and the same cures.
Deterministic; tests/test_wrn1_legami_e_cronologie.py checks that the file is
what this script writes.

    python tests/fixtures/make_time_records_parity.py
"""

from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "time-records-parity.json")


def N(i, t="US", name=None, data=None, description=""):
    return {"id": i, "node_type": t, "name": name or i, "description": description, "data": data or {}}


def E(s, et, t, eid=None, **attributes):
    out = {"id": eid or f"{s}__{et}__{t}", "source": s, "target": t, "edge_type": et}
    if attributes:
        out["attributes"] = attributes
    return out


def units(names):
    return [N(x) for x in names.split()]


#: the study of EMStudio's check-pt150-page: unit, type, first epoch, start, end
EPOCHS = [N("EP_R", "EpochNode", "roman", {"start_time": 0, "end_time": 300}),
          N("EP_L", "EpochNode", "late", {"start_time": 300, "end_time": 600}),
          N("EP_M", "EpochNode", "medieval", {"start_time": 600, "end_time": 1400}),
          N("EP_L2", "EpochNode", "late II", {"start_time": 400, "end_time": 600}),
          N("EP_X", "EpochNode", "undated")]
DATED = [("US1", "US", ["EP_R"], 450, None), ("US2", "US", ["EP_R"], 120, None), ("US3", "US", ["EP_L"], 100, 450),
         ("US4", "US", ["EP_R"], None, 450), ("US5", "US", ["EP_L"], None, 200), ("US6", "US", ["EP_R"], 300, None),
         ("US7", "US", ["EP_X"], 450, None), ("USV8", "USVs", ["EP_R"], 5000, None),
         ("SF9", "SF", ["EP_M"], "450", None), ("US10", "US", ["EP_R"], None, None), ("SE1", "SE", ["EP_R"], 450, None),
         ("BR1", "BR", ["EP_R"], 450, None), ("US11", "US", [], 450, None),
         # several first epochs: one of them holds the date; none does
         ("US12", "US", ["EP_R", "EP_L"], 450, None), ("US13", "US", ["EP_R", "EP_L"], 900, None),
         ("US14", "US", ["EP_R"], -50.5, None)]


def dated_study():
    nodes, edges = list(EPOCHS), [E("EP_L", "has_sub_epoch", "EP_L2")]
    for u, ty, eps, s, e in DATED:
        nodes.append(N(u, ty))
        edges += [E(u, "has_first_epoch", ep) for ep in eps]
        for q, v in (("absolute_time_start", s), ("absolute_time_end", e)):
            if v is not None:
                nodes.append(N(f"{u}_{q}", "property", q, {"property_type": q, "value": v}, str(v)))
                edges.append(E(u, "has_property", f"{u}_{q}"))
    return nodes, edges


def cases():
    out = []

    def case(name, nodes, edges):
        out.append({"name": name, "graph": {"graph_id": "wrn1", "name": "wrn1",
                                            "nodes": units(nodes) if isinstance(nodes, str) else nodes,
                                            "edges": edges}})

    chain = [E("USM44", "is_after", "USM53"), E("USM46", "bonded_to", "USM44"), E("USM46", "bonded_to", "USM52"),
             E("USM36", "bonded_to", "USM52"), E("USM36", "bonded_to", "USM53")]
    case("Basilica: ordered, and bonded through three others", "USM36 USM44 USM46 USM52 USM53", chain)
    case("Aiano: the two are bonded to each other", "A B", [E("A", "is_after", "B"), E("A", "bonded_to", "B")])
    case("Aiano: a unit between two bonded ones", "X P Q R",
         [E("X", "is_after", "P"), E("R", "is_after", "X"), E("Q", "bonded_to", "P"), E("Q", "bonded_to", "R")])
    case("contemporary, and a long sequence", "A B C D",
         [E("A", "cuts", "B"), E("B", "fills", "C"), E("C", "is_after", "D"), E("D", "equals", "A")])
    case("a relation read from the older", "A B", [E("B", "is_cut_by", "A"), E("A", "has_same_time", "B")])
    case("nothing wrong", "A B C D", [E("A", "is_after", "B"), E("B", "bonded_to", "C"), E("C", "is_after", "D")])
    case("the bonds alone contradict nothing", "A B C",
         [E("A", "bonded_to", "B"), E("B", "equals", "C"), E("C", "has_same_time", "A")])
    case("contrasts_with says nothing in time", "A B", [E("A", "is_after", "B"), E("A", "contrasts_with", "B")])
    case("one step said by two edges", "A B",
         [E("A", "is_after", "B"), E("A", "cuts", "B"), E("A", "bonded_to", "B"), E("B", "bonded_to", "A")])
    case("one bond, two sequences that lean on it: one record, the other relations counted", "A B P Q",
         [E("A", "bonded_to", "B"), E("A", "is_after", "P"), E("P", "is_after", "B"),
          E("A", "is_after", "Q"), E("Q", "is_after", "B")])
    case("two orders in one set of contemporaries, each against its own bond: two records", "A B C",
         [E("A", "bonded_to", "B"), E("B", "bonded_to", "C"), E("A", "is_after", "B"), E("B", "is_after", "C")])
    case("two contradictions apart: two records", "A B C D",
         [E("A", "bonded_to", "B"), E("A", "is_after", "B"), E("C", "equals", "D"), E("D", "overlies", "C")])
    case("the order alone goes round", "A B C",
         [E("A", "is_after", "B"), E("B", "is_after", "C"), E("C", "is_after", "A")])
    case("a cycle, and a bond that hangs on it: the cycle is said, once", "A B C",
         [E("A", "is_after", "B"), E("B", "is_after", "A"), E("A", "bonded_to", "B"), E("C", "bonded_to", "A")])
    case("a removed relation is not read", "A B",
         [E("A", "is_after", "B"), E("A", "bonded_to", "B", removed=True)])
    case("the date and the first epoch (check-pt150-page)", *dated_study())
    return out


def build():
    from s3dgraphy import api
    out = []
    for c in cases():
        graph, _ = api.load_emjson({"header": {"format": "em.json", "version": "1.1"}, "graph": c["graph"]})
        out.append({**c, "expect": api.time_records(graph)})
    return {"about": "MICRO-WRN1: what api.time_records says of each study. An interface that repeats the rule "
                     "answers alike: codes, levels, chains, sentences in Italian and English, cures. Written by "
                     "make_time_records_parity.py.", "cases": out}


def text():
    return json.dumps(build(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text())
    print(OUT)
