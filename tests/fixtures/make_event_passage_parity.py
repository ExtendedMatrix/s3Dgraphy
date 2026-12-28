"""Writes tests/fixtures/event-passage-parity.json (MICRO-COL7): «a dated
stratigraphic event dates the passage», read alike by s3dgraphy.unit_life and by
EMStudio. Same shape as unit-successor-parity.json (MICRO-COL6), plus the event
in the life (``end_event``, ``start_event``, ``start_value``), the start in the
chronology, where the start comes from (``start``) and the state of every unit in
a few years (``states``: {year: {unit: [state, label]}}). Deterministic;
tests/test_col7_levento_stratigrafico.py checks the file is what this writes.

    python tests/fixtures/make_event_passage_parity.py
"""
from __future__ import annotations

import importlib.util
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "event-passage-parity.json"
_spec = importlib.util.spec_from_file_location("make_unit_successor_parity", HERE / "make_unit_successor_parity.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
E, unit, br, moved, EPOCHS = base.E, base.unit, base.br, base.moved, base.EPOCHS

YEARS = (290, 300, 409, 410, 412, 415, 599)


def event(i="SE1", **dates):
    return unit(i, "SE", None, **dates)


def after(*chain):
    """``after(a, b, c)``: a is_after b is_after c."""
    return [], [E(x, "is_after", y) for x, y in zip(chain, chain[1:])]


def link(s, t, et="is_after"):
    return [], [E(s, et, t)]


def cases():
    old, new = unit("VSF1", "VSF", "roman"), unit("USM2", "US", "late")
    seq, arc = after("USM2", "SE1", "VSF1"), moved("USM2", "VSF1")
    span = event(start=410, end=415)
    us = unit("US1", epoch="roman")
    return [
        ("an event without dates: as after COL6", [old, new, event(), seq, arc]),
        ("a start alone counts for both", [old, new, event(start=410), seq, arc]),
        ("an end alone counts for both", [old, new, event(end=410), seq, arc]),
        ("start and end: in progress between the two", [old, new, span, seq, arc]),
        ("a real unit is closed the same way", [us, new, span, after("USM2", "SE1", "US1"), moved("USM2", "US1")]),
        ("the sequence written with is_before, the arc with changed_to",
         [old, new, span, link("VSF1", "SE1", "is_before"), link("SE1", "USM2", "is_before"),
          moved("USM2", "VSF1", "changed_to")]),
        ("both born in one epoch, the newer undated", [unit("VSF1", "VSF", "late"), new, span, seq, arc]),
        ("no changed_from: the event destroys nothing", [old, new, span, seq]),
        ("no changed_from, a real unit: it still exists", [us, new, span, after("USM2", "SE1", "US1")]),
        ("an event above many units: only the one that changed ends",
         [us, unit("US9", epoch="roman"), new, span, after("USM2", "SE1", "US1"), link("SE1", "US9"),
          moved("USM2", "US1")]),
        ("changed_from and an event not between the two", [old, new, span, link("USM2", "SE1"), arc]),
        ("a BR linked to the event closes the unit",
         [us, span, link("SE1", "US1"), br("BR1", "US1", "late"), link("BR1", "SE1")]),
        ("a BR without epoch linked to the event", [us, span, br("BR1", "US1"), link("BR1", "SE1")]),
        ("a BR with a date of its own is kept",
         [us, span, br("BR1", "US1", "late", 450), link("BR1", "SE1")]),
        ("a BR not linked to the event", [us, span, link("SE1", "US1"), br("BR1", "US1", "late")]),
        ("a BR and changed_from, one event", [us, new, span, after("USM2", "SE1", "US1"), moved("USM2", "US1"),
                                              br("BR1", "US1", "late"), link("BR1", "SE1")]),
        ("a unit with no birth, its BR linked to the event",
         [unit("US1", survive=("roman",)), span, br("BR1", "US1"), link("BR1", "SE1")]),
        ("the event before the epoch of the newer: set aside, said", [old, new, event(start=200, end=210), seq, arc]),
        ("the event after the epoch of the newer: set aside, said", [old, new, event(start=900), seq, arc]),
        ("the event before the older begins: set aside, said",
         [unit("VSF1", "VSF", "late"), unit("USM2", epoch="medieval"), event(start=100), seq, arc]),
        ("the event outside the epoch of the BR: set aside, said",
         [us, event(start=900), br("BR1", "US1", "late"), link("BR1", "SE1")]),
        ("the event begins in one epoch and ends in the next", [old, new, event(start=290, end=305), seq, arc]),
        ("the event ends before it begins: not used, said", [old, new, event(start=415, end=410), seq, arc]),
        ("a start written on the newer is kept, and said", [old, unit("USM2", epoch="late", start=450), span, seq, arc]),
        ("an end written on the older is kept, and said", [unit("VSF1", "VSF", "roman", end=250), new, span, seq, arc]),
        ("two events between the two units", [old, new, span, event("SE2", start=412, end=420), seq, arc,
                                              after("USM2", "SE2", "VSF1")]),
        ("one event, two units from one", [old, new, unit("USM3", epoch="late"), span, seq, arc,
                                           link("USM3", "SE1"), moved("USM3", "VSF1")]),
        ("one event, one unit from two", [old, unit("VSF9", "VSF", "roman"), new, span, seq, arc,
                                          link("SE1", "VSF9"), moved("USM2", "VSF9")]),
        ("a chain: two events, three units", [old, new, unit("US3", epoch="medieval"), span, seq, arc,
                                              event("SE2", start=700, end=705), after("US3", "SE2", "USM2"),
                                              moved("US3", "USM2")]),
        ("the event with an epoch and no date: its epoch is not a date",
         [old, new, unit("SE1", "SE", "late"), seq, arc]),
        # MICRO-COL10 · the older is there in the epoch the event begins in
        ("the event begins exactly with an epoch: the older is not in it", [old, new, event(start=300), seq, arc]),
        ("the event begins with an epoch, by a BR", [us, event(start=300), br("BR1", "US1", "late"), link("BR1", "SE1")]),
        ("the event begins with an epoch, by a BR without epoch", [us, event(start=300), br("BR1", "US1"),
                                                                   link("BR1", "SE1")]),
        ("a BR of its own epoch, not linked to the event: one passage, the event closes",
         [us, new, span, after("USM2", "SE1", "US1"), moved("USM2", "US1"), br("BR1", "US1", "late")]),
        ("a survival written in the epoch of the event is implied",
         [unit("US1", epoch="roman", survive=("late", "medieval")), new, span, after("USM2", "SE1", "US1"),
          moved("USM2", "US1")]),
        ("a survival written, no birth epoch, the event closes",
         [unit("VSF1", "VSF", None, survive=("roman", "late")), new, span, seq, arc]),
        ("the newer is born two epochs later: every epoch up to the event",
         [old, unit("USM2", epoch="medieval"), event(start=410, end=700), seq, arc]),
        ("an older above the event is not closed by it", [us, span, link("US1", "SE1"), br("BR1", "US1", "late"),
                                                          link("BR1", "SE1")]),
    ]


LIFE = base.LIFE + ("end_event", "start_event", "start_value")


def build():
    from s3dgraphy import api
    from s3dgraphy.attribution import dating_warnings, plan_clean
    from s3dgraphy.epoch_scope import epoch_presence
    from s3dgraphy.resolvers.provenance import provenance_table
    from s3dgraphy.unit_life import life_table, unit_state
    out = []
    for name, parts in cases():
        graph = {"graph_id": "g1", "name": "g", "nodes": EPOCHS + [n for ns, _ in parts for n in ns],
                 "edges": [e for _, es in parts for e in es]}
        g, _ = api.load_emjson({"version": "1.0", "active_graph_id": "g1",
                                "graphs": {"g1": json.loads(json.dumps(graph))}})
        lives, chron = life_table(g), g.chronology()
        events = [n["id"] for n in graph["nodes"] if n["node_type"] == "SE"]
        dated = [*lives, *events]
        prov = provenance_table(g, dated, ("absolute_time_start", "absolute_time_end"))

        def source(side):
            return {u: {k: p[f"absolute_time_{side}"].get(k) for k in ("value", "level", "origin", "bound", "limit_of")}
                    for u, p in prov.items()}
        out.append({
            "name": name, "graph": graph,
            "life": {u: {k: v[k] for k in LIFE} for u, v in lives.items()},
            "chronology": {u: {k: chron[u][k] for k in ("start", "start_rule", "start_source", "start_relation",
                                                        "end", "end_rule", "end_source", "end_relation")}
                           for u in dated if u in chron},
            "start": source("start"), "end": source("end"),
            "states": {str(y): {u: [s["state"], s["label"]] for u in lives for s in [unit_state(g, u, y)]}
                       for y in YEARS},
            "presence": {e["id"]: {"born": sorted(p["born"]), "survive": sorted(s["id"] for s in p["survive"])}
                         for e in graph["nodes"] if e["node_type"] == "EpochNode" for p in [epoch_presence(g, e["id"])]},
            "warnings": [[w["rule"], w["id"], w["other"], w["message"]] for w in dating_warnings(g)],
            "clean": sorted(r["target"] for r in plan_clean(g)["remove"])})
    return {"about": "MICRO-COL7 (E.D. 28 Dec 2026): a dated stratigraphic event (SE) dates the passage from the "
                     "older unit to the newer. Written by make_event_passage_parity.py.", "cases": out}


def text():
    return json.dumps(build(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    OUT.write_text(text(), encoding="utf-8")
    print(OUT)
