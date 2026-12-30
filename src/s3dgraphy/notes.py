"""The working notes of a graph (MICRO-COL8, E.D. 28 Dec 2026, 10:27).

A note is a :class:`~s3dgraphy.nodes.comment_node.CommentNode`: a text written
on the graph while it is being made, the Comment Node of the EM manual. Its text
is the node's ``description``, ``data.state`` is ``open`` or ``resolved``,
``data.date`` the day it was written. ``is_about`` ties it to what it speaks of
(any node, one or more, or none), ``has_author`` to who wrote it.

**A note is not a datum.** No calculation reads it: not the chronology, the
life, the visibility, the paradata, the provenance, the counts, the coherence,
the numbering, the cleaning. :func:`without_notes` is the graph those readers
see; ``tests/test_col8_le_note.py`` asks them the same questions with and
without notes. Whether the notes are published is the publisher's choice, one
parameter for every exporter: :data:`s3dgraphy.dissemination.INCLUDE_NOTES`.

**Removing what a note speaks of does not remove the note.** In a room the
removed node leaves its trace, and the note says what it spoke of
(:func:`notes`, ``removed``); a node taken out of the graph in memory leaves the
note attached to nothing, with a warning (:meth:`Graph.remove_node`).

The list for the warnings and the table is :func:`notes`; :func:`write_notes`
writes it to an xlsx or a csv with the same columns (:data:`COLUMNS`).
"""

from __future__ import annotations

import copy
import csv
import datetime
import hashlib
import uuid
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from .editorial import is_model, is_revision

NOTE_TYPE = "comment"
ABOUT = "is_about"
AUTHOR = "has_author"
OPEN, RESOLVED = "open", "resolved"
STATES = (OPEN, RESOLVED)

#: The kind of the warning left when a node a note spoke of is removed.
KIND_NOTE_DETACHED = "note_detached"

#: ``attributes[DRAWING]`` of a note read from a GraphML, or placed from a
#: layout: ``{box: {x, y, w, h}, beside: {node, dx, dy}, group}``. Drawing, not
#: data: the em.json leaves it out (``emjson_exporter.drawing_keys``).
DRAWING = "note_drawing"


#: ``data[IMPORTED_FROM]`` of a note an importer made (MICRO-COL12, E.D. 28 Dec
#: 2026, 17:04): ``{file, digest, yed_id}`` — the name of the file, never its
#: path; ``sha256:<hex>`` of its bytes; the id the note has there. Written by
#: the importers only: no function here takes it, and an editor shows it.
IMPORTED_FROM = "imported_from"

#: The top-level section of the em.json (specification 1.2, §2.7) with the ids
#: of the notes already taken from a GraphML, those deleted since included: a
#: note deleted by hand does not come back (:mod:`s3dgraphy.notes_recovery`).
#: In memory ``graph.imported_notes`` / ``Container.imported_notes``.
IMPORTED_NOTES = "imported_notes"


def imported_from(raw: bytes, yed_id: str, filename: Optional[str] = None) -> Dict[str, str]:
    """Where a note comes from. ``filename``: only its last part is kept, and
    nothing is written for a file whose name nobody gave."""
    name = str(filename or "").replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    return {**({"file": name} if name else {}),
            "digest": "sha256:" + hashlib.sha256(raw).hexdigest(), "yed_id": str(yed_id)}


def imported_notes(*holders: Any) -> List[str]:
    """The ids of the notes already taken, of every holder together (a graph, a
    container, an em.json document or the list itself), in a stable order."""
    out = set()
    for h in holders:
        ids = h if isinstance(h, (list, tuple, set)) else (
            h.get(IMPORTED_NOTES) if isinstance(h, dict) else getattr(h, IMPORTED_NOTES, None))
        if isinstance(ids, (list, tuple, set)):
            out.update(i for i in ids if isinstance(i, str) and i)
    return sorted(out)


# ── who is a note ────────────────────────────────────────────────────────────

def is_note(node: Any) -> bool:
    return getattr(node, "node_type", None) == NOTE_TYPE


def note_ids(graph: Any) -> set:
    return {n.node_id for n in graph.nodes if is_note(n)}


def without_notes(graph: Any) -> Any:
    """``graph`` without its notes nor their edges: the same object when it has
    none, else a shallow twin that shares the other nodes. An author who wrote
    only notes stays: a person is not a note."""
    gone = note_ids(graph)
    if not gone:
        return graph
    view = copy.copy(graph)
    view.nodes = [n for n in graph.nodes if n.node_id not in gone]
    view.edges = [e for e in graph.edges
                  if e.edge_source not in gone and e.edge_target not in gone]
    if getattr(graph, "links", None):
        view.links = [l for l in graph.links if l.get("source") not in gone]
    if hasattr(view, "_indices"):
        view._indices = None
        view._indices_dirty = True
    return view


# ── writing ──────────────────────────────────────────────────────────────────

def _state(value: Any) -> str:
    v = str(value or OPEN).strip().lower()
    if v not in STATES:
        raise ValueError(f"unknown state of a note {value!r}: one of {list(STATES)}")
    return v


def _note(graph: Any, note_id: str) -> Any:
    node = graph.find_node_by_id(note_id)
    if not is_note(node):
        raise KeyError(f"no note {note_id!r}")
    return node


def add_note(graph: Any, text: str, about: Iterable[str] = (), *,
             author: Optional[str] = None, date: Optional[str] = None,
             state: str = OPEN, note_id: Optional[str] = None) -> Any:
    """A new note with its text, about the nodes ``about`` (ids; none is
    allowed). ``author`` the id of an author node of the graph; ``date`` ISO,
    today when not given. → the node."""
    from .nodes.comment_node import CommentNode
    state = _state(state)
    about = list(dict.fromkeys(about))
    for nid in about + ([author] if author else []):
        if graph.find_node_by_id(nid) is None:
            raise KeyError(f"no node {nid!r}")
    node = graph.add_node(CommentNode(
        note_id or str(uuid.uuid4()), description=str(text or ""),
        data={"state": state, "date": date or datetime.date.today().isoformat()}))
    for nid in about:
        attach(graph, node.node_id, nid)
    if author:
        graph.add_edge(f"{node.node_id}_{AUTHOR}_{author}", node.node_id, author, AUTHOR)
    return node


def set_state(graph: Any, note_id: str, state: str) -> Any:
    """Open or resolve a note."""
    node = _note(graph, note_id)
    node.data["state"] = _state(state)
    return node


def attach(graph: Any, note_id: str, node_id: str) -> Any:
    """The note is about one more node. → the edge (the one there, if any)."""
    _note(graph, note_id)
    if graph.find_node_by_id(node_id) is None:
        raise KeyError(f"no node {node_id!r}")
    if node_id == note_id:
        raise ValueError("a note is not about itself")
    for e in graph.edges:
        if e.edge_type == ABOUT and e.edge_source == note_id and e.edge_target == node_id:
            return e
    return graph.add_edge(f"{note_id}_{ABOUT}_{node_id}", note_id, node_id, ABOUT)


def detach(graph: Any, note_id: str, node_id: Optional[str] = None) -> int:
    """The note is no longer about ``node_id`` (about anything, when None).
    → how many edges went."""
    _note(graph, note_id)
    ids = [e.edge_id for e in graph.edges if e.edge_type == ABOUT and e.edge_source == note_id
           and (node_id is None or e.edge_target == node_id)]
    graph.remove_edges(ids)
    return len(ids)


# ── the list ─────────────────────────────────────────────────────────────────

def note_title(node: Any, length: int = 60) -> str:
    """What a list calls the note: its name, else the first line of its text."""
    name = str(getattr(node, "name", "") or "").strip()
    text = str(getattr(node, "description", "") or "").strip()
    line = name or next((l.strip() for l in text.splitlines() if l.strip()), "")
    return line if len(line) <= length else line[:length - 1].rstrip() + "…"


def _person(node: Any) -> str:
    from .person_name import compose_name
    data = getattr(node, "data", None) or {}
    return (compose_name(getattr(node, "name", ""), data.get("surname"))
            or str(getattr(node, "name", "") or "") or node.node_id)


def notes(graph: Any, *, state: Optional[str] = None) -> List[Dict[str, Any]]:
    """The notes of a graph, for the warnings and the table: the open ones
    first, then by date (undated last), then by title. ``state`` keeps only
    ``open`` or ``resolved``. Each row::

        {id, title, text, state, date, authors: [{id, name}],
         about:   [{id, name, node_type, epochs: [{id, name}]}],
         removed: [{id, name, node_type}],   # it spoke of these: removed
         elsewhere: [{graph_id, node_id}],   # it speaks of a node of another graph
         attached}                           # about at least one node that is there

    ``epochs``: where the node is (its first epoch, then the others; an epoch is
    its own). A removed note is not listed. Reads only."""
    from .dissemination import is_removed_edge, is_removed_node
    from .epoch_scope import node_epochs
    if state is not None:
        state = _state(state)
    rows: List[Dict[str, Any]] = []
    out: Dict[str, List[Any]] = {}
    ids = {n.node_id for n in graph.nodes if is_note(n) and not is_removed_node(n)}
    if not ids:
        return rows
    for e in graph.edges:
        if e.edge_source in ids and e.edge_type in (ABOUT, AUTHOR) and not is_removed_edge(e):
            out.setdefault(e.edge_source, []).append(e)
    links: Dict[str, List[Dict[str, str]]] = {}
    for l in getattr(graph, "links", None) or []:
        if l.get("source") in ids and l.get("edge_type") == ABOUT:
            links.setdefault(l["source"], []).append(dict(l["target"]))

    def name_of(node):
        return note_title(node) if is_note(node) else str(getattr(node, "name", "") or node.node_id)

    seen_epochs: Dict[str, List[Dict[str, str]]] = {}

    def epochs_of(node):
        if node.node_id not in seen_epochs:
            if getattr(node, "node_type", None) == "EpochNode":
                eps = [node.node_id]
            else:
                eps = node_epochs(graph, node.node_id)["epochs"]
            seen_epochs[node.node_id] = [
                {"id": i, "name": str(getattr(graph.find_node_by_id(i), "name", "") or i)} for i in eps]
        return seen_epochs[node.node_id]

    for nid in ids:
        node = graph.find_node_by_id(nid)
        data = getattr(node, "data", None) or {}
        st = data.get("state") if data.get("state") in STATES else OPEN
        if state is not None and st != state:
            continue
        about, removed, authors, supports = [], [], [], []
        for e in out.get(nid, ()):
            other = graph.find_node_by_id(e.edge_target)
            if other is None:
                continue
            if is_revision(e):
                continue
            if e.edge_type == AUTHOR:
                (supports if is_model(other) else authors).append(
                    {"id": other.node_id, "name": _person(other)})
                continue
            ref = {"id": other.node_id, "name": name_of(other),
                   "node_type": getattr(other, "node_type", None)}
            if is_removed_node(other):
                removed.append(ref)
            else:
                about.append(dict(ref, epochs=epochs_of(other)))
        elsewhere = links.get(nid, [])
        rows.append({"id": nid, "title": note_title(node),
                     "text": str(getattr(node, "description", "") or ""),
                     "state": st, "date": data.get("date") or None, "authors": authors,
                     **({"supported_by": supports} if supports else {}), "about": about, "removed": removed, "elsewhere": elsewhere,
                     "attached": bool(about or elsewhere)})
    rows.sort(key=lambda r: (r["state"] != OPEN, r["date"] is None, str(r["date"] or ""),
                             r["title"].lower(), r["id"]))
    return rows


#: The columns of the table, the same in the xlsx and in the csv.
COLUMNS: Tuple[str, ...] = ("ID", "TEXT", "STATE", "AUTHOR", "DATE", "ABOUT_ID",
                            "ABOUT_NAME", "ABOUT_TYPE", "EPOCH", "REMOVED")


def notes_table(rows: Sequence[Dict[str, Any]]) -> List[List[str]]:
    """The rows of :func:`notes` as text, one line per note, :data:`COLUMNS`.
    Several nodes in one cell are separated by «; », in the same order in the
    four ABOUT/EPOCH columns; a node's epochs by «, »."""
    def join(items):
        return "; ".join(str(i) for i in items)
    return [[r["id"], r["text"], r["state"], join(a["name"] for a in r["authors"]), r["date"] or "",
             join([a["id"] for a in r["about"]] + [f"{l['graph_id']}/{l['node_id']}" for l in r["elsewhere"]]),
             join(a["name"] for a in r["about"]), join(a["node_type"] for a in r["about"]),
             join(", ".join(e["name"] for e in a["epochs"]) for a in r["about"]),
             join(a["name"] for a in r["removed"])]
            for r in rows]


def write_notes(graph: Any, path: str, *, state: Optional[str] = None) -> int:
    """The table of the notes in a file, ``.xlsx`` or ``.csv`` (UTF-8 with its
    mark, as Excel reads it). A file of its own: the sheets of the unified
    workbook are a template that is read back, and a note is not a datum. A
    text that begins with a formula sign is written as text. → how many notes."""
    rows = notes_table(notes(graph, state=state))
    path = str(path)
    if path.lower().endswith(".csv"):
        with open(path, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(COLUMNS)
            w.writerows([["'" + c if c[:1] in ("=", "+", "-", "@") else c for c in row] for row in rows])
        return len(rows)
    if not path.lower().endswith(".xlsx"):
        raise ValueError(f"notes are written to .xlsx or .csv, not {path!r}")
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    wb = Workbook()
    ws = wb.active
    ws.title = "Notes"
    ws.append(list(COLUMNS))
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for i, row in enumerate(rows, start=2):
        for j, value in enumerate(row, start=1):
            cell = ws.cell(row=i, column=j, value=value)
            cell.data_type = "s"
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    for col, width in zip("ABCDEFGHIJ", (14, 60, 10, 24, 12, 24, 24, 16, 24, 24)):
        ws.column_dimensions[col].width = width
    wb.save(path)
    return len(rows)


# ── the box: where a note is drawn ───────────────────────────────────────────

def note_boxes(graph: Any) -> Dict[str, Dict[str, Any]]:
    """Where the notes read from a GraphML were drawn: ``{note id: {box: {x, y,
    w, h}, beside: {node, dx, dy} | None, group: id | None}}``.

    ``box`` is in the coordinates of the yEd sheet, another frame than a layout
    engine's: what carries over is its SIZE and ``beside``, the drawn node it
    stood by (the first it is about, else the nearest) and its offset from that
    node's top-left corner. ``group`` is the group it was drawn in: a place, not
    a membership. An editor puts the note at ``positions[node] + (dx, dy)`` in
    its own layout; the em.json carries no position by itself."""
    return {n.node_id: copy.deepcopy(n.attributes[DRAWING]) for n in graph.nodes
            if is_note(n) and isinstance((getattr(n, "attributes", None) or {}).get(DRAWING), dict)}


def _corner(rect: Dict[str, Any]) -> Optional[Tuple[float, float, float, float]]:
    try:
        return tuple(float(rect[k]) for k in ("x", "y", "w", "h"))
    except (KeyError, TypeError, ValueError):
        return None


def set_note_boxes(graph: Any, positions: Dict[str, Dict[str, Any]],
                   groups: Optional[Dict[str, str]] = None) -> int:
    """Give each note its drawing from the rectangles of a sheet or of a layout
    (``{node id: {x, y, w, h}}``, a layout's ``positions``). → how many."""
    rects = {k: _corner(r) for k, r in positions.items() if isinstance(r, dict)}
    rects = {k: r for k, r in rects.items() if r is not None}
    ids = note_ids(graph)
    about: Dict[str, List[str]] = {}
    for e in graph.edges:
        if e.edge_type == ABOUT and e.edge_source in ids:
            about.setdefault(e.edge_source, []).append(e.edge_target)
    done = 0
    for nid in sorted(ids):
        if nid not in rects:
            continue
        x, y, w, h = rects[nid]
        node = graph.find_node_by_id(nid)
        by = next((t for t in about.get(nid, ()) if t in rects and t not in ids), None)
        if by is None:
            cx, cy = x + w / 2, y + h / 2
            by = min((k for k in rects if k not in ids and graph.find_node_by_id(k) is not None
                      and getattr(graph.find_node_by_id(k), "node_type", None) != "EpochNode"),
                     key=lambda k: ((rects[k][0] + rects[k][2] / 2 - cx) ** 2
                                    + (rects[k][1] + rects[k][3] / 2 - cy) ** 2, k), default=None)
        drawing: Dict[str, Any] = {"box": {"x": x, "y": y, "w": w, "h": h}, "beside": None,
                                   "group": (groups or {}).get(nid)}
        if by is not None:
            drawing["beside"] = {"node": by, "dx": round(x - rects[by][0], 3),
                                 "dy": round(y - rects[by][1], 3)}
        if not isinstance(getattr(node, "attributes", None), dict):
            node.attributes = {}
        node.attributes[DRAWING] = drawing
        done += 1
    return done


__all__ = ["NOTE_TYPE", "IMPORTED_FROM", "IMPORTED_NOTES", "imported_from", "imported_notes", "ABOUT", "OPEN", "RESOLVED", "STATES", "COLUMNS", "is_note", "note_ids",
           "without_notes", "add_note", "set_state", "attach", "detach", "note_title", "notes",
           "notes_table", "write_notes", "note_boxes", "set_note_boxes"]
