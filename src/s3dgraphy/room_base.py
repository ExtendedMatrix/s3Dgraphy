"""What a client and a room last agreed on: the BASE, its cursor, and the room
read as LIVE (ExtendedMatrix/s3Dgraphy#45, points 1 and 2).

EM-tools and EMStudio keep the room's em.json itself, clocks included, and the
CRDT decides every conflict. A client whose local store is a database (rows,
no clocks) cannot tell from the rows alone whether a difference with the room
is its own edit or a colleague's. It needs the room *as it was at the last
sync*: the base. This module keeps it, reads the room incrementally from it,
and moves it forward. Turning local edits into operations, and deciding
conflicts, stay with the CRDT and the client.

THE RULES

1. **The base moves only at a sync point.** After a pull, to the room that was
   pulled; after a send, by exactly what was sent (:func:`advance`). Never to
   the room's current state: that may hold others' operations the client has
   not pulled, and taking them in would make them look like local edits to
   undo.
2. **The room is read incrementally** when it can be: the base plus
   ``GET /v1/rooms/{room}/ops?after=<cursor>``, applied with
   :func:`s3dgraphy.api.apply_op` (what the node applies them with). When the
   node refuses the cursor (``granted: false``: log pruned, compaction), the
   whole document is read again. A refusal never gives a cursor: the only way
   to get one is to read the document.
3. **A removal is a tombstone.** The node or edge stays in the document, marked
   removed, so that a late edit cannot bring it back. A client comparing
   against the room reads :func:`live_document`: read raw, a relation a
   colleague removed would still be "there", and a pull would never remove it
   locally.

Where the base lives is the client's choice (:class:`BaseStore`, one folder per
key). Pure Python, no SQL, no Blender. pyArchInit has used this design since
5.15.0 (``modules/stratigraph/room_state.py``); this is that code, made generic.
"""
from __future__ import annotations

import copy
import datetime
import hashlib
import json
import os
import shutil
from typing import Any, Dict, Iterable, List, Optional, Tuple

# ── the room, live ───────────────────────────────────────────────────────────

def live_document(doc: Dict[str, Any]) -> Dict[str, Any]:
    """A copy of a room document (``{graphs: …}``) without tombstoned nodes
    and edges, and without edges left dangling on a removed node. The input is
    not changed."""
    from .crdt import live_edges, live_nodes
    doc = copy.deepcopy(doc or {})
    for section in _sections(doc):
        nodes = live_nodes(section)
        alive = {n.get("id") for n in nodes}
        section["nodes"] = nodes
        section["edges"] = [e for e in live_edges(section)
                            if e.get("source") in alive and e.get("target") in alive]
    return doc


def _sections(doc: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    graphs = doc.get("graphs") or {}
    return list(graphs.values()) if isinstance(graphs, dict) else list(graphs)


def section_of(doc: Dict[str, Any], graph_id: Optional[str]) -> Optional[Dict[str, Any]]:
    """The section of ``graph_id``; with no id, the only section of a
    one-graph room. An id the document does not have is None, never the only
    section: an operation for a graph added after the base must not land in
    another graph."""
    graphs = doc.get("graphs") or {}
    if isinstance(graphs, dict):
        if graph_id is None:
            return next(iter(graphs.values())) if len(graphs) == 1 else None
        return graphs.get(graph_id)
    if graph_id is None:
        return graphs[0] if len(graphs) == 1 else None
    return next((g for g in graphs if g.get("graph_id") == graph_id or g.get("id") == graph_id), None)


# ── where the base lives ─────────────────────────────────────────────────────

def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class BaseStore:
    """The bases of one client, under ``root``: one folder per key.

    A key is any tuple of strings that names one local copy of one room (for
    pyArchInit: database, site, node, room). Do not put secrets in it: it is
    hashed into the folder name, and also written in ``state.json``. Writes
    are atomic (``.part`` then rename), so a crash leaves the previous base.
    """

    def __init__(self, root: str):
        self.root = root

    def folder(self, key: Tuple[str, ...]) -> str:
        digest = hashlib.sha1("|".join(map(str, key)).encode("utf-8")).hexdigest()[:16]
        return os.path.join(self.root, digest)

    def load(self, key: Tuple[str, ...]) -> Optional[Dict[str, Any]]:
        """``{doc, cursor, how, saved_at, key, …extra}`` of the last sync, or None."""
        d = self.folder(key)
        try:
            with open(os.path.join(d, "state.json"), encoding="utf-8") as fh:
                state = json.load(fh)
            with open(os.path.join(d, "base.em.json"), encoding="utf-8") as fh:
                state["doc"] = json.load(fh)
        except (OSError, ValueError):
            return None
        return state

    def save(self, key: Tuple[str, ...], doc: Dict[str, Any], cursor: Optional[str], *,
             how: str, **extra: Any) -> str:
        """Write the base and its cursor. ``how``: what made it (``pull``,
        ``send``, …). ``extra``: anything JSON the client wants back on load."""
        d = self.folder(key)
        os.makedirs(d, exist_ok=True)
        state = {"key": list(key), "cursor": cursor, "how": how, "saved_at": _now(), **extra}
        for name, payload in (("base.em.json", doc), ("state.json", state)):
            tmp = os.path.join(d, name + ".part")
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False)
            os.replace(tmp, os.path.join(d, name))
        return d

    def forget(self, key: Tuple[str, ...]) -> None:
        """Drop the base: the next read is a full one, with no common history."""
        shutil.rmtree(self.folder(key), ignore_errors=True)


# ── reading the room ─────────────────────────────────────────────────────────
#
# The two HTTP calls live in the room transport (``room_import/node.py``): this
# module stays without a socket, like the rest of the semantic library.

from .room_import.node import FEED_PAGE, fetch_document, ops_after  # noqa: E402,F401


def apply_feed(doc: Dict[str, Any], operations: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, int]]:
    """A copy of ``doc`` with the feed's operations applied, and the count of
    ``applied`` / ``refused`` (stale or idempotent: a normal answer) /
    ``no_section`` (an operation for a graph the document does not have)."""
    from .api import apply_op
    doc = copy.deepcopy(doc)
    counts = {"applied": 0, "refused": 0, "no_section": 0}
    for item in operations:
        section = section_of(doc, item.get("graph_id"))
        if section is None:
            counts["no_section"] += 1
            continue
        answer = apply_op(section, item["op"])
        counts["applied" if answer.get("applied") else "refused"] += 1
    return doc, counts


def room_now(node: str, room: str, token: Optional[str],
             base: Optional[Dict[str, Any]], *, timeout: float = 60.0
             ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """``(answer, how)``: the room now, as ``{doc, cursor}`` like
    ``GET …/document`` gives it, and how it was read: ``{read: "incremental",
    operations, applied, refused, no_section}`` from the base, or ``{read:
    "full", reason}`` (``no_base``, or the node's refusal of the cursor).

    An operation for a graph the base does not have (a graph added to the room
    after the base was taken) cannot be placed: then the document is read in
    full (reason ``new_graph``) rather than returning a room without it."""
    if base and base.get("cursor") and base.get("doc") is not None:
        feed = ops_after(node, room, token, base["cursor"], timeout=timeout)
        if feed["granted"]:
            doc, counts = apply_feed(base["doc"], feed["operations"])
            if not counts["no_section"]:
                return ({"doc": doc, "cursor": feed["cursor"]},
                        {"read": "incremental", "operations": len(feed["operations"]), **counts})
            reason = "new_graph"
        else:
            reason = feed["reason"] or "refused"
    else:
        reason = "no_base"
    return fetch_document(node, room, token, timeout=timeout), {"read": "full", "reason": reason}


# ── moving the base by what was sent ─────────────────────────────────────────

#: The clock of something that never had one: the stamp of a sent operation
#: on a field, relation or node the base holds without a clock.
EPOCH_STAMP = "1970-01-01T00:00:00.001Z"


def _just_after(ts: Optional[str]) -> Optional[str]:
    """``ts`` plus one millisecond, in the CRDT's spelling; None if unreadable."""
    try:
        moment = datetime.datetime.fromisoformat(str(ts).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=datetime.timezone.utc)
    moment = moment.astimezone(datetime.timezone.utc) + datetime.timedelta(milliseconds=1)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.") + f"{moment.microsecond // 1000:03d}Z"


def _after(clocks: Iterable[Any]) -> str:
    """One millisecond after the newest of ``clocks`` (the epoch if none)."""
    from .crdt import newer, Clock
    best = Clock(ts=None, by=None)
    for c in clocks:
        if c is not None and c.stamped:
            best = newer(best, c) if best.stamped else c
    return (_just_after(best.ts) if best.stamped else None) or EPOCH_STAMP


def _stamp_for_base(section: Optional[Dict[str, Any]], op: Dict[str, Any]) -> Optional[str]:
    """The ``ts`` an unstamped SENT op takes in the base (#47): the clock of
    what it acts on plus one millisecond. Newer than what the base holds, so
    it is applied; older than anything the node stamped since, so when the
    feed replays the node's own stamp of the same op, and any colleague's
    later one, they land on top in the order the room took them. A wall clock
    would not be safe: a client whose clock runs ahead would beat, in its own
    base, the later edits of its colleagues. ``None``: the op needs no stamp
    (an ``add_*`` is taken unstamped)."""
    from .crdt import REMOVED_KEY, Clock, creation_stamp, field_clock, known_fields, node_stamp
    kind = op.get("op")
    section = section or {}
    nodes = {str(n.get("id")): n for n in section.get("nodes") or []}
    if kind == "update_field":
        node = nodes.get(str(op.get("node_id") or op.get("id") or ""))
        return _after([field_clock(node, str(op.get("field") or ""))] if node else [])
    if kind == "remove_node":
        node = nodes.get(str(op.get("id") or op.get("node_id") or ""))
        if not node:
            return EPOCH_STAMP
        # after every hand on the node: a field clock newer than the mark would
        # keep the node alive (`is_removed`), and the node stamp is at the second
        return _after([node_stamp(node), creation_stamp(node)]
                      + [field_clock(node, f) for f in known_fields(node)])
    if kind == "remove_edge":
        triple = (op.get("source"), op.get("edge_type"), op.get("target"))
        for edge in section.get("edges") or []:
            if (str(edge.get("id")) == str(op.get("id") or "")
                    or (edge.get("source"), edge.get("edge_type"), edge.get("target")) == triple):
                attrs = edge.get("attributes") or {}
                return _after([Clock(ts=attrs.get(k), by=None) for k in ("modified_at", "created_at")]
                              + [Clock.from_dict(attrs.get(REMOVED_KEY))
                                 if isinstance(attrs.get(REMOVED_KEY), dict) else None])
        return EPOCH_STAMP
    return None


def advance(doc: Dict[str, Any], sent: List[Dict[str, Any]], *,
            graph_id: Optional[str] = None, author: Optional[str] = None) -> Dict[str, Any]:
    """A copy of the base with the operations just SENT applied (rule 1).

    ``sent``: the operations as they went to the node, either bare ops (for
    ``graph_id``) or feed-shaped ``{graph_id, op}``. They are applied with the
    same :func:`~s3dgraphy.api.apply_op` as the room, so the base takes them
    exactly as the room did; when the room's log later replays them on top,
    they are refused as idempotent. The cursor is NOT moved: the next read
    starts from the old one and the feed brings those operations back,
    harmlessly, together with whatever others sent meanwhile.

    A client may send ``update_field`` / ``remove_node`` / ``remove_edge``
    UNSTAMPED and let the node stamp them on arrival. Applied unstamped to
    the base, an edit is refused as stale and a removal is refused (#47), and
    the next compare would show them again as «to send». So each unstamped one
    is stamped here, for the base only (:func:`_stamp_for_base`), with
    ``author`` as its hand (the op's own author when it has one)."""
    items = [s if "op" in s and isinstance(s.get("op"), dict) else {"graph_id": graph_id, "op": s}
             for s in sent]
    stamped = []
    for item in items:
        op = item["op"]
        if not op.get("ts"):
            ts = _stamp_for_base(section_of(doc, item.get("graph_id")), op)
            if ts:
                op = {**op, "ts": ts}
                if author and not op.get("author"):
                    op["author"] = author
        stamped.append({**item, "op": op})
    return apply_feed(doc, stamped)[0]
