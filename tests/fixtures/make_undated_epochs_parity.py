"""Writes tests/fixtures/undated-epochs-parity.json (MICRO-COL12, E.D. 28 Dec
2026, 17:04): a ``survive_in_epoch`` written towards an epoch without dates
holds until the order of the epochs denies it. Each case: the graph as em.json
(``graph``), the unit asked (``ask``) and what ``s3dgraphy.unit_life`` and
EMStudio's ``unitLife`` (frontend/src/provenance.ts) must both say
(``expect``: epochs, redundant, contradicting, status). Deterministic;
tests/test_col12_*.py checks that the file is what this script writes.

    python tests/fixtures/make_undated_epochs_parity.py
"""
from __future__ import annotations

import json
import pathlib

OUT = pathlib.Path(__file__).resolve().parent / "undated-epochs-parity.json"
KEYS = ("birth", "status", "epochs", "declared", "redundant", "contradicting")


def N(i, t, **data):
    return {"id": i, "node_type": t, "name": i, "description": "", "data": data}


def E(s, et, t):
    return {"id": f"{s}_{et}_{t}", "source": s, "target": t, "edge_type": et}


def epoch(i, start=None, end=None):
    return N(i, "EpochNode", **{k: v for k, v in (("start_time", start), ("end_time", end)) if v is not None})


EPOCHS = [epoch("roman", -100, 300), epoch("late", 300, 600), epoch("today", 1900, 2100),
          epoch("dark"), epoch("medieval")]          # the last two have no dates


def unit(i, t, born, *survives):
    return [N(i, t)], [E(i, "has_first_epoch", born)] * bool(born) + [E(i, "survive_in_epoch", e) for e in survives]


def br(unit_id, *epochs, **data):
    b = f"{unit_id}_br"
    dates = [N(f"{b}_end", "property", property_type="absolute_time_end", value=data["end"])] if data else []
    return ([N(b, "BR")] + dates, [E(b, "is_after", unit_id)] + [E(b, "has_first_epoch", e) for e in epochs]
            + [E(b, "has_property", n["id"]) for n in dates])


def event(i, start, *edges):
    p = N(f"{i}_start", "property", property_type="absolute_time_start", value=start)
    return [N(i, "SE"), p], [E(i, "has_property", p["id"])] + [E(*e) for e in edges]


def moved(new, old):
    return [], [E(new, "changed_from", old)]


def sub(mother, *epochs):
    return list(epochs), [E(mother, "has_sub_epoch", e["id"]) for e in epochs]


def cases():
    us = lambda *s: unit("US1", "US", "roman", *s)
    return [
        ("still existing: the epoch written is lived, neither redundant nor contradicting", [us("dark", "today")]),
        ("not written: nobody says it was there", [us("today")]),
        ("two epochs without dates, one written", [us("medieval")]),
        ("a virtual unit: nothing it says of its order denies it", [unit("US1", "USVs", "roman", "dark", "late")]),
        ("closed by a continuity in a later epoch: the order is not known, it holds",
         [us("dark"), br("US1", "late")]),
        ("closed by a continuity in the epoch it is born in: denied", [us("dark", "late"), br("US1", "roman")]),
        ("closed by a dated continuity in the epoch it is born in: denied",
         [us("dark"), br("US1", "roman", end=250)]),
        ("moved: the newer born in a later dated epoch, it holds",
         [us("dark", "today"), unit("US1b", "US", "late"), moved("US1b", "US1")]),
        ("moved in the epoch it is born in: denied", [us("dark"), unit("US1b", "US", "roman"), moved("US1b", "US1")]),
        ("the newer is born in the epoch without dates: denied there",
         [us("dark", "medieval"), unit("US1b", "US", "dark"), moved("US1b", "US1")]),
        ("a dated event closes it: it holds",
         [us("dark"), unit("US1b", "US", "late"), moved("US1b", "US1"),
          event("quake", 410, ("quake", "is_after", "US1"), ("US1b", "is_after", "quake"))]),
        ("a continuity linked to a dated event: it holds",
         [us("dark"), br("US1", "late"), event("quake", 410, ("US1_br", "generic_connection", "quake"))]),
        ("the mother is dated, and begins after the end: denied",
         [us("phase"), sub("today", epoch("phase")), br("US1", "late")]),
        ("the mother is dated, and is within the life: it holds",
         [us("phase"), sub("late", epoch("phase"))]),
        ("the mother is dated, and ends before the birth: denied",
         [unit("US1", "US", "late", "phase"), sub("roman", epoch("phase"))]),
        ("only the end is known, and it is before the birth: denied",
         [unit("US1", "US", "late", "old"), ([epoch("old", None, 200)], [])]),
        ("only the end is known, after the birth: it holds", [us("old"), ([epoch("old", None, 500)], [])]),
        ("born in an epoch without dates: every survival holds, as before",
         [unit("US1", "US", "dark", "late", "medieval")]),
        ("no birth epoch, a real unit: its only word", [unit("US1", "US", None, "dark", "late")]),
        ("no birth epoch, a virtual unit: the epoch without dates is not contradicted",
         [unit("US1", "USVs", None, "dark", "late")]),
    ]


def build():
    from s3dgraphy import api
    from s3dgraphy.unit_life import unit_life
    out = []
    for name, parts in cases():
        graph = {"graph_id": "g1", "name": "g", "nodes": EPOCHS + [n for ns, _ in parts for n in ns],
                 "edges": [e for _, es in parts for e in es]}
        g, _ = api.load_emjson({"header": {"format": "em.json", "version": "1.1"}, "active_graph_id": "g1",
                                "graphs": {"g1": json.loads(json.dumps(graph))}})
        life = unit_life(g, "US1")
        out.append({"name": name, "graph": graph, "ask": "US1", "expect": {k: life[k] for k in KEYS}})
    return {"about": "MICRO-COL12 (E.D. 28 Dec 2026): a survival written towards an epoch without dates holds until "
                     "the order of the epochs denies it; the epochs without dates are last in `epochs`. Written by "
                     "make_undated_epochs_parity.py.", "cases": out}


def text():
    return json.dumps(build(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    OUT.write_text(text(), encoding="utf-8")
    print(OUT)
