"""The layout group: some nodes kept together on the screen (MICRO-LAY1, E.D.,
29 Dec 2026).

It is drawing and **states nothing**. It is no node and no edge: it lives in the
layout of its graph, beside ``positions`` and ``group_spaces``::

    "layout": {"groups": [{"id": "…", "name": "BLOCCHI", "members": ["<node id>", …],
                           "parent": "<id of another layout group>"}]}

``parent`` is there only for a group inside another; a ``description`` only when
the group had one. What draws it is where the layout keeps it for every other
group, under the id of the layout group: its box in ``positions``, closed or open
in ``folded_groups``, the places inside it in ``group_spaces``.

* A node is in ONE layout group; it can be in an activity at the same time.
* A node that is removed leaves its group. A group can be empty.
* No computation reads it: chronology, epochs, validation, counts, RDF.

In memory the groups are ``graph.layout_groups``: ``None`` when nobody said
anything of them (the layout of the caller is then written as it is), else the
list, which wins over the ``groups`` of the layout at the next writing. The list
is replaced and never changed in place: whoever keeps the old one can put it
back.
"""
from __future__ import annotations

import copy
import uuid
from typing import Any, Dict, Iterable, List, Optional, Set

#: the key of the layout
GROUPS_KEY = "groups"


class LayoutGroupError(ValueError):
    """A change that cannot be made. The groups are as they were."""


def _live_ids(graph: Any) -> Set[str]:
    from .dissemination import is_removed_node
    return {n.node_id for n in graph.nodes if not is_removed_node(n)}


def _name_of(graph: Any, node_id: str) -> str:
    node = graph.find_node_by_id(node_id)
    return str(getattr(node, "name", "") or node_id)


# ── reading and writing the section ──────────────────────────────────────────

def _is_section(raw: Any) -> bool:
    return isinstance(raw, list) and all(
        isinstance(r, dict) and isinstance(r.get("id"), str) and r["id"]
        and isinstance(r.get("members", []), list) for r in raw)


def _tidy(raw: Iterable[Dict[str, Any]], nodes: Set[str]) -> tuple:
    """The records with the rules applied: ``(records, twice)``, copies. A node
    that is not in the graph is nobody's member; one in two groups stays in the
    first (``twice`` lists it); a parent that is not there, or that closes a
    circle, is not a parent. The keys nobody here knows stay."""
    out: List[Dict[str, Any]] = []
    ids: Set[str] = set()
    taken: Set[str] = set()
    twice: List[str] = []
    for r in raw:
        if r["id"] in ids or r["id"] in nodes:      # a node of the graph is that node
            continue
        ids.add(r["id"])
        members: List[str] = []
        for m in r.get("members") or []:
            if m in members or not isinstance(m, str) or m not in nodes:
                continue
            if m in taken:
                twice.append(m)
                continue
            members.append(m)
        taken.update(members)
        rec = copy.deepcopy({k: v for k, v in r.items() if k != "members"})
        rec["name"] = str(r.get("name") or "")
        rec["members"] = members
        out.append(rec)
    by_id = {r["id"]: r for r in out}
    for r in out:
        if "parent" in r and (r["parent"] not in by_id or _closes(by_id, r["id"], r["parent"])):
            del r["parent"]
    return out, twice


def _closes(by_id: Dict[str, Dict[str, Any]], group_id: str, parent: Optional[str]) -> bool:
    """Would ``parent`` put the group inside itself?"""
    seen: Set[str] = set()
    while parent is not None and parent not in seen:
        if parent == group_id:
            return True
        seen.add(parent)
        parent = (by_id.get(parent) or {}).get("parent")
    return False


def groups(graph: Any) -> List[Dict[str, Any]]:
    """The layout groups of ``graph`` as they are written, copies."""
    raw = getattr(graph, "layout_groups", None)
    return _tidy(raw, _live_ids(graph))[0] if raw else []


def read(graph: Any, layout: Any) -> List[str]:
    """Take the groups of a ``layout`` just read into the graph. Returns the
    warnings. A section of a shape nobody knows is left in the layout."""
    raw = layout.get(GROUPS_KEY) if isinstance(layout, dict) else None
    if raw is None:
        return []
    if not _is_section(raw):
        return ["the layout groups of this file have a shape this version does not know: "
                "not read, left in the layout as they are"]
    graph.layout_groups, twice = _tidy(raw, _live_ids(graph))
    if not twice:
        return []
    names = ", ".join(_name_of(graph, i) for i in twice[:5]) + (", …" if len(twice) > 5 else "")
    return [f"{len(twice)} node(s) in more than one layout group, kept in the first: {names}"]


def into_layout(layout: Optional[Dict[str, Any]], graph: Any) -> Optional[Dict[str, Any]]:
    """The ``layout`` with the groups of the graph, a copy; the same object when
    nobody said anything of them."""
    if getattr(graph, "layout_groups", None) is None:
        return layout
    out = dict(layout or {})
    now = groups(graph)
    if now:
        out[GROUPS_KEY] = now
    else:
        out.pop(GROUPS_KEY, None)
    return out or None


def forget(graph: Any, node_id: str) -> None:
    """A node was removed: it leaves its group."""
    raw = getattr(graph, "layout_groups", None)
    if raw and any(node_id in (r.get("members") or ()) for r in raw):
        graph.layout_groups = [{**r, "members": [m for m in r["members"] if m != node_id]}
                               for r in raw]


def fold(mine: Any, theirs: Any) -> bool:
    """The groups of another graph join those of ``mine``, whose nodes are
    already there. What ``mine`` says stays: a group it has is not touched, a
    node it has in a group does not move. True when something came."""
    new = groups(theirs)
    if not new:
        return False
    nodes, now = _live_ids(mine), groups(mine)
    ids = {r["id"] for r in now}
    taken = {m for r in now for m in r["members"]}
    came = []
    for r in new:
        if r["id"] in ids or r["id"] in nodes:
            continue
        r["members"] = [m for m in r["members"] if m in nodes and m not in taken]
        came.append(r)
    if came:
        mine.layout_groups = _tidy(now + came, nodes)[0]
    return bool(came)


# ── asking and changing ──────────────────────────────────────────────────────

def group_of(graph: Any, node_id: str) -> Optional[Dict[str, Any]]:
    """The layout group a node is in, or None."""
    return next((r for r in groups(graph) if node_id in r["members"]), None)


def _find(now: List[Dict[str, Any]], group_id: str) -> Dict[str, Any]:
    rec = next((r for r in now if r["id"] == group_id), None)
    if rec is None:
        raise LayoutGroupError(f"no layout group {group_id!r} in this graph")
    return rec


def _named(name: Any) -> str:
    name = str(name or "").strip()
    if not name:
        raise LayoutGroupError("a layout group needs a name")
    return name


def _ids(node_ids: Iterable[str]) -> List[str]:
    return list(dict.fromkeys([node_ids] if isinstance(node_ids, str) else node_ids))


def _put(graph: Any, now: List[Dict[str, Any]], rec: Dict[str, Any],
         node_ids: Iterable[str], move: bool) -> Dict[str, str]:
    """Put the nodes in ``rec``. → ``{node id: id of the group it left}``."""
    nodes, asked = _live_ids(graph), _ids(node_ids)
    here = {r["id"]: r for r in now}
    for i in asked:
        if i in here:
            raise LayoutGroupError(f"'{here[i]['name']}' is a layout group, not a node: a group goes "
                                   f"inside another with its parent")
        if i not in nodes:
            raise LayoutGroupError(f"no node {i!r} in this graph")
    held = {m: r for r in now if r is not rec for m in r["members"]}
    elsewhere = [i for i in asked if i in held]
    if elsewhere and not move:
        first = elsewhere[0]
        more = f" (and {len(elsewhere) - 1} more)" if len(elsewhere) > 1 else ""
        raise LayoutGroupError(
            f"'{_name_of(graph, first)}' is already in the layout group "
            f"'{held[first]['name']}'{more}: a node is in one layout group only")
    left = {i: held[i]["id"] for i in elsewhere}
    for r in now:
        if r is not rec:
            r["members"] = [m for m in r["members"] if m not in left]
    rec["members"] += [i for i in asked if i not in rec["members"]]
    return left


def _set_parent(now: List[Dict[str, Any]], rec: Dict[str, Any], parent: Optional[str]) -> None:
    if parent is None:
        rec.pop("parent", None)
        return
    _find(now, parent)
    if _closes({r["id"]: r for r in now}, rec["id"], parent):
        raise LayoutGroupError(f"'{rec['name']}' cannot be inside itself")
    rec["parent"] = parent


def create(graph: Any, name: str, members: Iterable[str] = (), *, parent: Optional[str] = None,
           group_id: Optional[str] = None, move: bool = False) -> Dict[str, Any]:
    """A new layout group. Returns it."""
    now = groups(graph)
    gid = group_id or str(uuid.uuid4())
    if any(r["id"] == gid for r in now) or graph.find_node_by_id(gid) is not None:
        raise LayoutGroupError(f"{gid!r} is already the id of something in this graph")
    rec: Dict[str, Any] = {"id": gid, "name": _named(name), "members": []}
    now.append(rec)
    _put(graph, now, rec, members, move)
    _set_parent(now, rec, parent)
    graph.layout_groups = now
    return copy.deepcopy(rec)


def rename(graph: Any, group_id: str, name: str) -> Dict[str, Any]:
    now = groups(graph)
    rec = _find(now, group_id)
    rec["name"] = _named(name)
    graph.layout_groups = now
    return copy.deepcopy(rec)


def add_members(graph: Any, group_id: str, node_ids: Iterable[str], *,
                move: bool = False) -> Dict[str, Any]:
    """Put nodes in a group. A node that is in another one is refused, unless
    ``move``: then it leaves it. → ``{"group", "moved_from": {node: group}}``."""
    now = groups(graph)
    rec = _find(now, group_id)
    left = _put(graph, now, rec, node_ids, move)
    graph.layout_groups = now
    return {"group": copy.deepcopy(rec), "moved_from": left}


def remove_members(graph: Any, group_id: str, node_ids: Iterable[str]) -> Dict[str, Any]:
    """Take nodes out of a group; the group stays, empty too."""
    now = groups(graph)
    rec = _find(now, group_id)
    gone = _ids(node_ids)
    missing = [i for i in gone if i not in rec["members"]]
    if missing:
        raise LayoutGroupError(f"'{_name_of(graph, missing[0])}' is not in the layout group "
                               f"'{rec['name']}'")
    rec["members"] = [m for m in rec["members"] if m not in gone]
    graph.layout_groups = now
    return copy.deepcopy(rec)


def set_parent(graph: Any, group_id: str, parent: Optional[str]) -> Dict[str, Any]:
    """Put a layout group inside another; ``None`` takes it out."""
    now = groups(graph)
    rec = _find(now, group_id)
    _set_parent(now, rec, parent)
    graph.layout_groups = now
    return copy.deepcopy(rec)


def without(now: List[Dict[str, Any]], group_id: str, *, members_up: bool) -> Dict[str, Any]:
    """Take a record out of ``now``, in place, and return it: the groups inside
    it go to the group that held it, and with ``members_up`` its nodes too."""
    rec = _find(now, group_id)
    up = rec.get("parent")
    now.remove(rec)
    for r in now:
        if r.get("parent") == group_id:
            if up is None:
                del r["parent"]
            else:
                r["parent"] = up
        if r["id"] == up and members_up:
            r["members"] += rec["members"]
    return rec


def dissolve(graph: Any, group_id: str) -> Dict[str, Any]:
    """Take a group away; the nodes stay. What was in it goes to the group that
    held it, if there is one, as in yEd. Returns the group that was."""
    now = groups(graph)
    rec = without(now, group_id, members_up=True)
    graph.layout_groups = now
    return rec


__all__ = ["GROUPS_KEY", "LayoutGroupError", "add_members", "create", "dissolve", "fold", "forget",
           "group_of", "groups", "into_layout", "read", "remove_members", "rename", "set_parent",
           "without"]
