"""Writes tests/fixtures/unit-successor-parity.json (MICRO-COL6): «the newer unit
behaves as the continuity node of the older», read alike by s3dgraphy.unit_life
and by EMStudio. Each case: the graph as em.json (``graph``) and, for every
unit, its life (``life``), its chronology (``chronology``), where its end comes
from (``end``: resolvers.provenance), the units present per epoch
(``presence``), the warnings of ``attribution.dating_warnings`` (``warnings``)
and the edges «Pulisci» takes away (``clean``). Deterministic;
tests/test_col6_la_nuova_chiude_la_vecchia.py checks the file is what this writes.

    python tests/fixtures/make_unit_successor_parity.py
"""
from __future__ import annotations

import json
import pathlib

OUT = pathlib.Path(__file__).resolve().parent / "unit-successor-parity.json"


def N(i, t, **data):
    return {"id": i, "node_type": t, "name": i, "description": "", "data": data}


def E(s, et, t):
    return {"id": f"{s}_{et}_{t}", "source": s, "target": t, "edge_type": et}


EPOCHS = [N("roman", "EpochNode", start_time=-100, end_time=300),
          N("late", "EpochNode", start_time=300, end_time=600),
          N("medieval", "EpochNode", start_time=600, end_time=1400),
          N("today", "EpochNode", start_time=1900, end_time=2100),
          N("undated", "EpochNode")]


def unit(i, t="US", epoch=None, start=None, end=None, survive=()):
    nodes, edges = [N(i, t)], []
    if epoch:
        edges.append(E(i, "has_first_epoch", epoch))
    edges += [E(i, "survive_in_epoch", e) for e in survive]
    for side, v in (("start", start), ("end", end)):
        if v is not None:
            nodes.append(N(f"{i}_{side}", "property", property_type=f"absolute_time_{side}", value=str(v)))
            edges.append(E(i, "has_property", f"{i}_{side}"))
    return nodes, edges


def br(i, closes, epoch=None, date=None):
    nodes, edges = unit(i, "BR", epoch, end=date)
    return nodes, edges + [E(i, "is_after", closes)]


def moved(new, old, et="changed_from"):
    return [], [E(new, et, old) if et == "changed_from" else E(old, et, new)]


def cases():
    a, b = unit("US12", epoch="roman"), unit("US12b", epoch="late")
    far = unit("US12b", epoch="medieval")
    chain = moved("US12b", "US12")
    return [
        ("US12b changed_from US12: the older ends when the newer begins", [a, b, chain]),
        ("the same said with changed_to", [a, b, moved("US12b", "US12", "changed_to")]),
        ("the newer has a date of its own", [a, unit("US12b", epoch="late", start=450), chain]),
        ("the newer has a date and no epoch", [a, unit("US12b", start=450), chain]),
        ("an epoch between the two: the older is there too", [a, far, chain]),
        ("one epoch, the newer dated", [a, unit("US12b", epoch="roman", start=150), chain]),
        ("one epoch, no date", [a, unit("US12b", epoch="roman"), chain]),
        ("one epoch without dates", [unit("US12", epoch="undated", survive=("late",)),
                                     unit("US12b", epoch="undated"), chain]),
        ("a virtual unit is extended up to the newer", [unit("USV12", "USVs", "roman"), far, moved("US12b", "USV12")]),
        ("a virtual unit, one epoch", [unit("USV12", "USVs", "roman"), unit("US12b", epoch="roman"),
                                       moved("US12b", "USV12")]),
        ("a BR before the newer: taken away, then put back", [a, far, chain, br("BR1", "US12", "late", 400)]),
        ("an undated BR before the newer", [a, far, chain, br("BR1", "US12", "roman")]),
        ("a BR after the beginning of the newer contradicts", [a, b, chain, br("BR1", "US12", "medieval", 900)]),
        ("an undated BR in a later epoch contradicts", [a, b, chain, br("BR1", "US12", "medieval")]),
        ("an undated BR in the epoch of the newer is one act with it", [a, b, chain, br("BR1", "US12", "late")]),
        ("a dated BR in the epoch the newer is born in, no date of its own", [a, b, chain,
                                                                             br("BR1", "US12", "late", 350)]),
        ("two BR, one before and one after", [a, far, chain, br("BR1", "US12", "late", 400),
                                              br("BR2", "US12", "today", 1950)]),
        ("a virtual unit and a BR before the newer", [unit("USV12", "USVs", "roman"), far, moved("US12b", "USV12"),
                                                      br("BR1", "USV12", "late", 400)]),
        ("a chain of three: each closes the one before", [a, b, unit("US12c", epoch="today"), chain,
                                                          moved("US12c", "US12b")]),
        ("a chain of finds", [unit("VSF7", "VSF", "roman"), unit("RSF7b", "RSF", "late"), unit("SF7c", "SF", "today"),
                              moved("RSF7b", "VSF7"), moved("SF7c", "RSF7b")]),
        ("a series and the series it comes from", [unit("serUSV1", "serUSVs", "roman"),
                                                   unit("serSU1b", "serSU", "late"), moved("serSU1b", "serUSV1")]),
        ("a cycle: the rule is not applied", [a, b, chain, moved("US12", "US12b")]),
        ("the arc drawn the other way: the rule is not applied", [a, b, moved("US12", "US12b")]),
        ("one epoch, the newer dated before the older", [unit("US12", epoch="roman", start=100),
                                                         unit("US12b", epoch="roman", start=50), chain]),
        ("the newer has neither epoch nor date", [a, unit("US12b"), chain]),
        ("the newer in an epoch without dates", [a, unit("US12b", epoch="undated"), chain]),
        ("two units from one: the first closes it", [a, far, unit("US12c", epoch="late"), chain, moved("US12c", "US12")]),
        ("two units from one, one undated", [a, far, unit("US12c"), chain, moved("US12c", "US12")]),
        ("one unit from two", [a, unit("US13", epoch="late"), far, chain, moved("US12b", "US13")]),
        ("survivals written on the older: redundant before, contradicting after",
         [unit("US12", epoch="roman", survive=("late", "medieval", "today")), far, chain]),
        ("the older with no birth, observed in an epoch", [unit("US12", survive=("roman",)), b, chain]),
        ("an end written on the older, after the newer begins: kept, said",
         [unit("US12", epoch="roman", end=500), b, chain]),
        ("two phases of one epoch: the older in the first, the mother epoch holds both",
         [([N("phase1", "EpochNode", start_time=-100, end_time=100), N("phase2", "EpochNode", start_time=100, end_time=300)],
           [E("roman", "has_sub_epoch", "phase1"), E("roman", "has_sub_epoch", "phase2")]),
          unit("US12", epoch="phase1"), unit("US12b", epoch="phase2"), chain]),
        ("two functional units: the chain of identities, unchanged",
         [([N("villa", "FunctionalUnitNodeGroup"), N("castle", "FunctionalUnitNodeGroup")],
           [E("villa", "has_first_epoch", "roman"), E("castle", "has_first_epoch", "medieval")]),
          moved("castle", "villa")]),
    ]


LIFE = ("real", "birth", "status", "epochs", "why", "continuity", "successor", "redundant", "contradicting",
        "end_value", "end_origin", "end_chain", "end_dated", "end_kind", "end_limit_of")


def build():
    from s3dgraphy import api
    from s3dgraphy.attribution import dating_warnings, plan_clean
    from s3dgraphy.epoch_scope import epoch_presence
    from s3dgraphy.resolvers.provenance import provenance_table
    from s3dgraphy.unit_life import life_table
    out = []
    for name, parts in cases():
        graph = {"graph_id": "g1", "name": "g", "nodes": EPOCHS + [n for ns, _ in parts for n in ns],
                 "edges": [e for _, es in parts for e in es]}
        g, _ = api.load_emjson({"version": "1.0", "active_graph_id": "g1",
                                "graphs": {"g1": json.loads(json.dumps(graph))}})
        lives, chron = life_table(g), g.chronology()
        prov = provenance_table(g, list(lives), ("absolute_time_end",))
        out.append({
            "name": name, "graph": graph,
            "life": {u: {k: v[k] for k in LIFE} for u, v in lives.items()},
            "chronology": {u: {k: chron[u][k] for k in ("start", "end", "end_rule", "end_source", "end_relation")}
                           for u in lives if u in chron},
            "end": {u: {k: p["absolute_time_end"].get(k) for k in ("value", "level", "origin", "bound", "limit_of")}
                    for u, p in prov.items()},
            "presence": {e["id"]: {"born": sorted(p["born"]), "survive": sorted(s["id"] for s in p["survive"])}
                         for e in graph["nodes"] if e["node_type"] == "EpochNode" for p in [epoch_presence(g, e["id"])]},
            "warnings": [[w["rule"], w["id"], w["other"], w["message"]] for w in dating_warnings(g)],
            "clean": sorted(r["target"] for r in plan_clean(g)["remove"])})
    return {"about": "MICRO-COL6 (E.D. 28 Dec 2026): the newer unit behaves as the continuity node of the older. "
                     "Written by make_unit_successor_parity.py.", "cases": out}


def text():
    return json.dumps(build(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    OUT.write_text(text(), encoding="utf-8")
    print(OUT)
