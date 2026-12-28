"""Writes tests/fixtures/notes-parity.json (MICRO-COL8): the working notes read
alike by s3dgraphy.notes and by EMStudio. Each case is an em.json graph section
with the rows of the list (``notes``), of the open ones (``open``) and of the
table (``table``, the columns in ``columns``); ``same_without`` says that the
computed answers of the section are the same without its notes: the chronology
and the life of every unit are in ``units``. Deterministic;
tests/test_col8_le_note.py checks the file is what this writes.

    python tests/fixtures/make_notes_parity.py
"""
from __future__ import annotations

import json
import pathlib

OUT = pathlib.Path(__file__).resolve().parent / "notes-parity.json"


def node(i, t, name="", description="", **data):
    return {"id": i, "node_type": t, "name": name, "description": description, "data": data}


def edge(s, et, t, **attributes):
    e = {"id": f"{s}_{et}_{t}", "source": s, "target": t, "edge_type": et}
    return dict(e, attributes=attributes) if attributes else e


def base():
    return ([node("I", "EpochNode", "I A.D.", start_time=1, end_time=100),
             node("II", "EpochNode", "II A.D.", start_time=101, end_time=200),
             node("a", "US", "US 1"), node("b", "US", "US 2"),
             node("doc", "document", "D.01", "a drawing"), node("act", "ActivityNodeGroup", "Building site"),
             node("p", "author", "Maria", surname="Rossi")],
            [edge("a", "has_first_epoch", "II"), edge("b", "has_first_epoch", "I"), edge("a", "is_after", "b"),
             edge("a", "is_in_activity", "act")])


def note(i, text, state=None, date=None, **more):
    return node(i, "comment", "", text, **{k: v for k, v in (("state", state), ("date", date)) if v}, **more)


def cases():
    A = "is_about"
    yield "no notes", [], []
    yield "one note on a unit, with its author", \
        [note("n", "check the join", "open", "2026-12-28")], [edge("n", A, "a"), edge("n", "has_author", "p")]
    yield "one note on a unit, a document, an epoch and a group", \
        [note("n", "revise all this", "open", "2026-12-28")], [edge("n", A, t) for t in ("a", "doc", "II", "act")]
    yield "a note about nothing, without a state: open", [note("n", "a title\nand a second line")], []
    yield "a note on a note, named by its first line", \
        [note("n", "what is this?\nI do not know", "resolved", "2026-12-01"), note("m", "it is a hearth", "open", "2026-12-02")], \
        [edge("n", A, "b"), edge("m", A, "n")]
    yield "the order: the open first, by date, the undated last", \
        [note("n1", "resolved early", "resolved", "2026-01-01"), note("n2", "open, no date", "open"),
         note("n3", "open late", "open", "2026-12-28"), note("n4", "open early", "open", "2026-02-01")], []
    yield "the unit it spoke of is removed, the note stays", \
        [node("gone", "US", "US 9", removed={"ts": "2026-12-28T09:00:00Z", "by": "x"}),
         note("n", "is it a floor?", "open", "2026-12-28")], [edge("n", A, "gone")]
    yield "a removed note is not listed", \
        [note("n", "never mind", "open", "2026-12-28", removed={"ts": "2026-12-28T09:00:00Z", "by": "x"})], [edge("n", A, "a")]


def build():
    from s3dgraphy import api, notes
    from s3dgraphy.unit_life import unit_life
    out = []

    def units(g):
        chron = api.chronology(g)["chronology"]
        return {i: {"chronology": [chron.get(i, {}).get(k) for k in ("start", "end")],
                    "epochs": unit_life(g, i)["epochs"]} for i in ("a", "b")}

    for name, more_nodes, more_edges in cases():
        nodes, edges = base()
        section = {"graph_id": "g", "nodes": nodes + more_nodes, "edges": edges + more_edges}
        g, _ = api.load_emjson({"header": {"format": "em.json", "version": "1.0"}, "graph": section})
        rows = notes.notes(g)
        u = units(g)
        assert u == units(notes.without_notes(g)), name
        out.append({"case": name, "graph": section, "notes": rows,
                    "open": [r["id"] for r in notes.notes(g, state="open")],
                    "table": notes.notes_table(rows), "units": u, "same_without": True})
    return {"_about": __doc__.split("\n\n")[0], "columns": list(notes.COLUMNS), "states": list(notes.STATES),
            "cases": out}


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("written", OUT)
