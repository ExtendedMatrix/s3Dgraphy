"""A generic connection is an interpretation that is missing (MICRO-GEN1, E.D.,
28 Dec 2026).

``generic_connection`` is a state of waiting: whoever read the file could not
tell what the connection was, and kept it instead of losing it. A person
reconciles it, once. This module asks few questions instead of one per edge:

* :func:`to_reconcile` gathers the generic connections of a graph into
  **decisions**: one per yEd group without a role (its members are generic
  because the GROUP does not say what it is), and for the others one per pair of
  types, line drawn in yEd and type asked. It proposes something only when one
  answer alone is possible, and never applies it;
* :func:`reconcile` applies the answers of a person, each to all its
  connections, in one step; :func:`undo` takes the step back.

The answers:

========== =========== =========================================================
answer     to          what it does
========== =========== =========================================================
type       connection  gives ``edge_type`` to the connections
role       group       the group becomes a ``role`` (:data:`ROLES`), with its id;
                       its members get the membership edge of the role
layout_group group     the group only arranged the drawing: the node and its
                       generic edges leave the graph, its name and its members
                       go to ``layout.groups`` with the same id
                       (:mod:`s3dgraphy.layout_groups`, MICRO-LAY1). A group
                       drawn inside another gets it as its ``parent``
dissolve    group      the group goes, and nothing of it is kept
drop       connection  takes the connections away
leave      both        as it is, remembered: it is not asked again
ask        both        takes back a ``leave``
========== =========== =========================================================

The other way round, :func:`layout_group_to_activity` makes an activity of a
layout group.

What is left as it is stays in the graph's own ``data`` (:data:`LEFT`), not on
the nodes nor on the edges.
"""
from __future__ import annotations

import copy
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Set, Tuple

from .edges.connection_resolver import (GENERIC_CONNECTION, candidate_edge_types,
                                        connection_allowed_by_type, connection_read_only)
from .graph import REQUESTED_EDGE_TYPE
from .layout_groups import groups as layout_groups, without as without_layout_group

#: The edge attribute with what yEd drew: ``{type, width, color, arrows, label}``.
#: Written by the GraphML importer alone, on a line it could not interpret and
#: on every line with a label (MICRO-LAB1).
YED_LINE = "yed_line"

#: ``graph.data`` key: what a person left as it is, ``{groups: [ids], edges: [ids]}``.
LEFT = "left_generic"

#: What a yEd group can be: its node type → the edge of its members towards it.
#: US, USD and VSF are the containers of the palette.
ROLES = {
    "ActivityNodeGroup": "is_in_activity",
    "ParadataNodeGroup": "is_in_paradata_nodegroup",
    "TimeBranchNodeGroup": "is_in_timebranch",
    "FunctionalUnitNodeGroup": "is_in_functional_unit",
    "LocationNodeGroup": "is_in_location",
    "RepresentationModelNodeGroup": "is_in_representation_model_group",
    "US": "is_part_of",
    "USD": "is_part_of",
    "VSF": "is_part_of",
}
_CONTAINERS = ("US", "USD", "VSF")

REASONS = {
    "group_without_role": "the group has no role: the file does not say what it is",
    "waits_for_group": "one end is a group without a role: say what the group is first",
    "untyped_node": "one end is a node without a type: give the node its type first",
    "refused": "the rules do not admit the type asked between these two nodes",
    "unknown_line": "the EM palette has no such line",
    "not_said": "nothing says which relation it is",
}

ANSWERS = {"group": ("role", "layout_group", "dissolve", "leave", "ask"),
           "connection": ("type", "drop", "leave", "ask")}


class ReconcileError(ValueError):
    """An answer that cannot be applied. The graph is as it was."""


# ── reading one edge ─────────────────────────────────────────────────────────

def _is_group(node: Any) -> bool:
    from .nodes.group_node import GroupNode
    return type(node) is GroupNode


def _type_of(node: Any) -> str:
    return str(getattr(node, "node_type", "") or "?")


def _name(node: Any) -> str:
    from .edges.connection_resolver import _name_of
    return _name_of(node)


def asked_type(edge: Any) -> Optional[str]:
    """The type the edge was asked with: its ``requested_edge_type``, or, in a
    file older than that memory, the one the GraphML importer wrote in the id of
    a membership (``<source>_is_in_activity_<target>``)."""
    asked = (getattr(edge, "attributes", None) or {}).get(REQUESTED_EDGE_TYPE)
    if asked:
        return str(asked)
    eid, head, tail = str(edge.edge_id), f"{edge.edge_source}_", f"_{edge.edge_target}"
    if eid.startswith(head) and eid.endswith(tail) and len(eid) > len(head) + len(tail):
        from .foreign import edge_type_known
        name = eid[len(head):-len(tail)]
        if name != GENERIC_CONNECTION and edge_type_known(name):
            return name
    return None


def _line(edge: Any) -> Dict[str, Any]:
    line = (getattr(edge, "attributes", None) or {}).get(YED_LINE)
    return line if isinstance(line, dict) else {}


def _is_membership(edge: Any, target: Any) -> bool:
    """A node drawn INSIDE a group without a role: no line, no type asked."""
    attrs = getattr(edge, "attributes", None) or {}
    return (_is_group(target) and "original_edge_id" not in attrs and not _line(edge)
            and asked_type(edge) is None)


def left(graph: Any) -> Dict[str, List[str]]:
    """What a person left as it is: ``{"groups": [...], "edges": [...]}``."""
    raw = (getattr(graph, "data", None) or {}).get(LEFT)
    raw = raw if isinstance(raw, Mapping) else {}
    return {k: [str(i) for i in raw.get(k) or []] for k in ("groups", "edges")}


def _usable(names: Iterable[str]) -> List[str]:
    """Without the older spellings and the deprecated names."""
    from .edges import get_connections_datamodel
    dm = get_connections_datamodel()
    out = []
    for n in names:
        d = dm.get_edge_definition(n) or {}
        if not d.get("deprecated") and not d.get("spelling_of"):
            out.append(n)
    return out


def _admitted(graph: Any, src: Any, tgt: Any) -> List[str]:
    return [n for n in _usable(candidate_edge_types(src, tgt, graph=graph))
            if not connection_read_only(src, tgt, n)]


def _holds(src: Any, tgt: Any, edge_type: str) -> bool:
    return edge_type != GENERIC_CONNECTION and connection_allowed_by_type(
        _type_of(src), _type_of(tgt), edge_type)


# ── the list ─────────────────────────────────────────────────────────────────

def _live(graph: Any) -> Tuple[Dict[str, Any], List[Any]]:
    from .dissemination import is_removed_edge, is_removed_node
    edges = [e for e in graph.edges if e.edge_type == GENERIC_CONNECTION and not is_removed_edge(e)]
    if not edges:
        return {}, []
    nodes: Dict[str, Any] = {}
    for n in graph.nodes:
        if not is_removed_node(n):
            nodes.setdefault(n.node_id, n)
    return nodes, [e for e in edges if e.edge_source in nodes and e.edge_target in nodes]


def _roles_for(members: List[Any]) -> List[Dict[str, Any]]:
    """The roles whose membership edge the rules admit for at least one member,
    with how many. Not in an order of preference: the one of :data:`ROLES`."""
    from .nodes.group_node import LocationNodeGroup
    types = Counter(_type_of(m) for m in members)
    out = []
    for role, edge_type in ROLES.items():
        admits = sum(n for t, n in types.items()
                     if connection_allowed_by_type(t, role, edge_type))
        if admits or not members:
            row = {"role": role, "edge_type": edge_type, "admits": admits}
            if role == "LocationNodeGroup":
                row["needs"] = {"kind": list(LocationNodeGroup.VALID_KINDS)}
            out.append(row)
    return out


def _by_count(c: Counter) -> Dict[str, int]:
    return dict(sorted(c.items(), key=lambda kv: (-kv[1], kv[0])))


def to_reconcile(graph: Any, *, include_left: bool = False) -> Dict[str, Any]:
    """The generic connections of ``graph`` as decisions to take. Pure.

    Returns ``{connections, decisions, left}``: how many connections wait, the
    list of decisions (the groups first, then the largest first), and how many
    connections and decisions a person left as they are. ``include_left`` lists
    those too, each with ``left: true``.

    Every decision has ``key`` (what :func:`reconcile` takes), ``kind``,
    ``count``, ``edges`` (the ids), ``reason`` and ``why`` (its sentence),
    ``answers`` and ``proposal``: ``None``, unless one answer alone is possible.

    ``kind`` ``group``: ``group`` (the id), ``name``, ``members`` (by type),
    ``roles`` (each with how many members its edge ``admits``) and ``lines``
    (the keys of the decisions that touch the group). It never has a proposal: a
    group may always be there for the layout only. While ``lines`` is not empty
    something else speaks of the group, and it can become neither a layout group
    nor nothing before those decisions are taken.

    ``kind`` ``connection``: ``source_type``, ``target_type``, ``requested``,
    ``line`` (what yEd drew), ``labels``, ``allowed`` (the types the rules admit
    for ALL of its connections), ``examples`` and ``waits_for`` (the keys of the
    groups to decide first).
    """
    nodes, edges = _live(graph)
    kept = left(graph)
    left_groups, left_edges = set(kept["groups"]), set(kept["edges"])
    members: Dict[str, List[Any]] = {}
    touched: Dict[str, Set[str]] = {}
    buckets: Dict[Tuple, List[Any]] = {}
    for e in edges:
        s, t = nodes[e.edge_source], nodes[e.edge_target]
        ends = [n.node_id for n in (s, t) if _is_group(n)]
        for g in ends:
            touched.setdefault(g, set())
        if _is_membership(e, t):
            members.setdefault(t.node_id, []).append(e)
            continue
        line = _line(e)
        arrows = tuple(str(a) for a in line.get("arrows") or ())
        key = (_type_of(s), _type_of(t), asked_type(e) or "", str(line.get("type") or ""),
               arrows, e.edge_id in left_edges)
        buckets.setdefault(key, []).append(e)

    decisions: List[Dict[str, Any]] = []
    lines: List[Dict[str, Any]] = []
    for (st, tt, asked, line_type, arrows, is_left), found in buckets.items():
        pairs = [(nodes[e.edge_source], nodes[e.edge_target]) for e in found]
        cache: Dict[Any, List[str]] = {}
        allowed: Optional[List[str]] = None
        for s, t in pairs:
            # one answer per pair of classes; only extractor → property looks at
            # the graph around the two nodes
            k = (s.node_id, t.node_id) if tt == "property" else (type(s), type(t))
            if k not in cache:
                cache[k] = _admitted(graph, s, t)
            allowed = cache[k] if allowed is None else [n for n in allowed if n in cache[k]]
        allowed = allowed or []
        asked_holds = bool(asked) and all(_holds(s, t, asked) for s, t in pairs)
        groups = {n.node_id for p in pairs for n in p if _is_group(n)}
        if groups:
            reason = "waits_for_group"
        elif "Node" in (st, tt):
            reason = "untyped_node"
        elif asked:
            reason = "refused"
        elif line_type:
            reason = "unknown_line"
        else:
            reason = "not_said"
        key = f"connection:{st}>{tt}|{asked or '-'}|{line_type or '-'}|{','.join(arrows) or '-'}"
        if is_left:
            key += "|left"
        for g in groups:
            touched[g].add(key)
        drawn = {}
        if line_type:
            drawn["type"] = line_type
        if arrows:
            drawn["arrows"] = list(arrows)
        labels = Counter(str(_line(e).get("label")) for e in found if _line(e).get("label"))
        lines.append({
            "key": key, "kind": "connection", "count": len(found),
            "edges": [e.edge_id for e in found],
            "source_type": st, "target_type": tt,
            "requested": asked or None, "line": drawn, "labels": _by_count(labels),
            "reason": reason, "why": REASONS[reason], "allowed": allowed,
            "proposal": asked if asked_holds else allowed[0] if len(allowed) == 1 else None,
            "answers": [a for a in ANSWERS["connection"] if a != "ask" and (a != "type" or allowed or asked_holds)],
            "waits_for": sorted(f"group:{g}" for g in groups if g not in left_groups),
            "examples": [f"{_name(s)} → {_name(t)}" for s, t in pairs[:5]],
            "left": is_left})
    for gid in touched:
        inside = members.get(gid, [])
        who = [nodes[e.edge_source] for e in inside]
        decisions.append({
            "key": f"group:{gid}", "kind": "group", "count": len(inside),
            "edges": [e.edge_id for e in inside],
            "group": gid, "name": _name(nodes[gid]),
            "members": _by_count(Counter(_type_of(n) for n in who)),
            "examples": [_name(n) for n in who[:5]],
            "reason": "group_without_role", "why": REASONS["group_without_role"],
            "roles": _roles_for(who), "proposal": None,
            "answers": [a for a in ANSWERS["group"] if a != "ask"],
            "lines": sorted(touched[gid]), "left": gid in left_groups})
    order = lambda d: (-d["count"], d["key"])  # noqa: E731
    every = sorted(decisions, key=order) + sorted(lines, key=order)
    asked_now = [d for d in every if not d["left"]]
    put_by = [d for d in every if d["left"]]
    return {"connections": sum(d["count"] for d in asked_now),
            "decisions": every if include_left else asked_now,
            "left": {"connections": sum(d["count"] for d in put_by), "decisions": len(put_by)}}


def notice(graphs: Iterable[Any]) -> Optional[str]:
    """The one sentence at the opening of a file; None when nothing waits."""
    from .foreign import _count
    connections = decisions = 0
    for g in graphs:
        if g is not None:
            found = to_reconcile(g)
            connections += found["connections"]
            decisions += len(found["decisions"])
    if not decisions:
        return None
    return f"{_count(connections, 'connection')} to reconcile, {_count(decisions, 'decision')}"


def said_by_the_notice(graph: Any) -> Set[str]:
    """The sentences of ``graph.warning_records`` that :func:`notice` replaces:
    one per degraded connection, one per role-less group that is a decision or
    was left as it is. A role-less group no generic connection touches is not a
    decision: it keeps its own sentence."""
    from .edges.connection_resolver import KIND_DEGRADED_EDGE, KIND_UNCLASSIFIED_GROUP
    records = [r for r in getattr(graph, "warning_records", None) or []
               if r.get("kind") in (KIND_DEGRADED_EDGE, KIND_UNCLASSIFIED_GROUP)]
    if not records:
        return set()
    groups = {d["group"] for d in to_reconcile(graph, include_left=True)["decisions"]
              if d["kind"] == "group"} | set(left(graph)["groups"])
    return {r["message"] for r in records
            if r["kind"] == KIND_DEGRADED_EDGE or r["node_id"] in groups}


# ── the act ──────────────────────────────────────────────────────────────────

@dataclass
class Reconciliation:
    """What a reconciliation did, and how to take it back."""

    applied: List[Dict[str, Any]] = field(default_factory=list)
    #: connections that got their type because an end got its role
    followed: Dict[str, int] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    #: (index in the list before, before, after | None), node and edge
    nodes: List[Tuple[int, Any, Any]] = field(default_factory=list)
    edges: List[Tuple[int, Any, Any]] = field(default_factory=list)
    left_before: Dict[str, List[str]] = field(default_factory=dict)
    left_after: Dict[str, List[str]] = field(default_factory=dict)
    #: ``graph.layout_groups`` (before, after) when they changed (MICRO-LAY1)
    layout_groups: Optional[Tuple[Any, Any]] = None
    undone: bool = False

    def as_dict(self) -> Dict[str, Any]:
        out = {"applied": [dict(a) for a in self.applied], "followed": dict(self.followed),
               "warnings": list(self.warnings), "left": copy.deepcopy(self.left_after)}
        if self.layout_groups is not None:
            out["layout_groups"] = copy.deepcopy(self.layout_groups[1])
        return out

    def ops(self, *, ts: Optional[str] = None, author: Optional[str] = None
            ) -> List[Dict[str, Any]]:
        """The operations of a room (:data:`s3dgraphy.crdt.OPS`) that make the
        same change. What is left as it is (:data:`LEFT`) has no operation: it
        travels with the graph's ``data``; the layout groups have none either,
        like every position: ``layout_groups`` has them, for the layout."""
        return _ops(self.nodes, self.edges, ts, author)

    def inverse_ops(self, *, ts: Optional[str] = None, author: Optional[str] = None
                    ) -> List[Dict[str, Any]]:
        """The operations that take it back; ``ts`` later than the first ones."""
        turned = lambda rows: [(i, new, old) for i, old, new in rows]  # noqa: E731
        return _ops(turned(self.nodes), turned(self.edges), ts, author)


def _ops(nodes, edges, ts, author) -> List[Dict[str, Any]]:
    from .crdt import EDGE_EXTRA_KEY, make_op
    from .editorial import now_iso
    from .exporter.emjson_exporter import _edge_payload, _node_payload
    from . import foreign
    stamp = {"ts": ts or now_iso(), "author": author}
    gone, born = [], []
    for _i, old, new in edges:
        if old is not None:
            gone.append(make_op("remove_edge", id=old.edge_id, source=old.edge_source,
                                target=old.edge_target, edge_type=old.edge_type, **stamp))
        if new is not None:
            p = _edge_payload(new)
            op = make_op("add_edge", id=p["id"], source=p["source"], target=p["target"],
                         edge_type=p["edge_type"], **stamp)
            if p.get("attributes"):
                op["attributes"] = p["attributes"]
            if foreign.kept(new):
                op[EDGE_EXTRA_KEY] = dict(foreign.kept(new))
            born.append(op)
    # the same id with another type is an add: the room folds it on the node. Not
    # a birth, so no language is asked of it (as graph_moves does)
    signed = {k: v for k, v in stamp.items() if v}
    retyped = [{"op": "add_node", "id": new.node_id, "node": _node_payload(new), **signed}
               for _i, _old, new in nodes if new is not None]
    dead = [make_op("remove_node", id=old.node_id, **stamp)
            for _i, old, new in nodes if new is None]
    return gone + retyped + born + dead


def _with_role(old: Any, role: str, kind: Optional[str]) -> Any:
    """The group as a node of the role: same id, name, description and data."""
    from .nodes.base_node import Node
    from .nodes.group_node import LocationNodeGroup
    cls = Node.node_type_map[role]
    if cls is LocationNodeGroup:
        if kind not in cls.VALID_KINDS:
            raise ReconcileError(f"a LocationNodeGroup needs its kind: {', '.join(cls.VALID_KINDS)}")
        new = cls(old.node_id, old.name, kind, description=old.description)
    elif kind is not None:
        raise ReconcileError(f"only a LocationNodeGroup has a kind, not {role!r}")
    else:
        new = cls(old.node_id, old.name, description=old.description)
    for name in ("data", "attributes"):
        mine, theirs = getattr(new, name, None), getattr(old, name, None)
        if isinstance(theirs, dict) and theirs:
            setattr(new, name, {**copy.deepcopy(theirs), **(mine if isinstance(mine, dict) else {})})
    if role in _CONTAINERS:
        new.attributes["is_container"] = True       # as the GraphML importer writes it
    if getattr(old, "foreign", None):
        new.foreign = copy.deepcopy(old.foreign)
    return new


class _Work:
    """The graph as the answers change it: nothing is written until all hold."""

    def __init__(self, graph: Any):
        self.graph = graph
        self.nodes = {n.node_id: n for n in reversed(graph.nodes)}
        self.now: Dict[int, Any] = {id(e): e for e in graph.edges}
        self.node_now: Dict[int, Any] = {}
        self.by_id: Dict[str, Any] = {}
        self.touching: Dict[str, List[Any]] = {}
        self.said: Dict[Tuple[str, str, str], int] = {}
        for e in graph.edges:
            self.by_id.setdefault(e.edge_id, e)
            for end in {e.edge_source, e.edge_target}:
                self.touching.setdefault(end, []).append(e)
            self.said[(e.edge_source, e.edge_type, e.edge_target)] = id(e)
        self.ids = set(self.by_id)
        self.groups = layout_groups(graph)       # copies, MICRO-LAY1
        self.groups_changed = False

    def waiting(self, edge: Any) -> bool:
        """Still the generic edge it was when the answers were asked."""
        return self.now[id(edge)] is edge

    def set_node(self, old: Any, new: Optional[Any]) -> None:
        self.node_now[id(old)] = new
        if new is None:
            self.nodes.pop(old.node_id, None)
        else:
            self.nodes[old.node_id] = new

    def drop(self, edge: Any) -> None:
        self.now[id(edge)] = None

    def typed(self, edge: Any, edge_type: str, like: Any = None) -> bool:
        """Give the edge its type. False when the graph says it already: then
        the generic one goes, and nothing is said twice. ``like``: the edge whose
        attributes it takes, when they are not its own."""
        from .edges import Edge
        s, t = edge.edge_source, edge.edge_target
        if (s, edge_type, t) in self.said:
            self.drop(edge)
            return False
        # the id the importer gives to a membership; a new one also for a room,
        # where the old id stays on the relation that was taken away
        base = eid = (f"{s}_{edge_type}_{t}" if edge_type in ROLES.values()
                      else f"{s}__{edge_type}__{t}")
        n = 2
        while eid in self.ids:
            eid, n = f"{base}_{n}", n + 1
        self.ids.add(eid)
        new = Edge(eid, s, t, edge_type)
        # the line goes with the waiting, unless something is written on it
        gone = (REQUESTED_EDGE_TYPE,) if _line(like or edge).get("label") else (REQUESTED_EDGE_TYPE, YED_LINE)
        new.attributes = {k: copy.deepcopy(v) for k, v in ((like or edge).attributes or {}).items()
                          if k not in gone}
        if getattr(edge, "foreign", None):
            new.foreign = copy.deepcopy(edge.foreign)
        self.now[id(edge)] = new
        self.said[(s, edge_type, t)] = id(edge)
        return True

    def still_asking(self, edge: Any, edge_type: str) -> None:
        """A member the role does not admit: generic, with the type asked."""
        if (edge.attributes or {}).get(REQUESTED_EDGE_TYPE) == edge_type:
            return
        new = copy.copy(edge)
        new.attributes = {**(edge.attributes or {}), REQUESTED_EDGE_TYPE: edge_type}
        self.now[id(edge)] = new

    def write(self, result: Reconciliation) -> None:
        g = self.graph
        for i, n in enumerate(g.nodes):
            if id(n) in self.node_now:
                result.nodes.append((i, n, self.node_now[id(n)]))
        for i, e in enumerate(g.edges):
            if self.now[id(e)] is not e:
                result.edges.append((i, e, self.now[id(e)]))
        if result.nodes:
            g.nodes = [m for m in (self.node_now.get(id(n), n) for n in g.nodes) if m is not None]
        if result.edges:
            g.edges = [m for m in (self.now[id(e)] for e in g.edges) if m is not None]
        if self.groups_changed:
            result.layout_groups = (g.layout_groups, self.groups)
            g.layout_groups = self.groups


def _write_left(graph: Any, value: Mapping[str, Iterable[str]]) -> None:
    value = {k: sorted(set(v)) for k, v in value.items() if v}
    if value:
        graph.data[LEFT] = value
    else:
        graph.data.pop(LEFT, None)


def reconcile(graph: Any, decisions: Iterable[Mapping[str, Any]]) -> Reconciliation:
    """Apply the answers of a person, in ONE step (:func:`undo` takes it back).

    Each answer is ``{"key": <key of the decision>, "answer": …}`` with, by
    answer, ``edge_type`` (``type``), ``role`` and, for a location, ``kind``
    (``role``).
    A ``connection`` may also carry ``edges``, some of its ids, to answer for
    those only. The ids of the nodes do not change. Everything holds or nothing
    is applied: :class:`ReconcileError` says which answer does not.

    The roles come first, whatever the order given: a connection that remembers
    its type gets it when a role makes the rules admit it (``followed``). A group
    leaves the graph (``layout_group``, ``dissolve``) only when nothing else
    touches it, all the answers applied.
    """
    asked = [dict(d) for d in decisions]
    known = {d["key"]: d for d in to_reconcile(graph, include_left=True)["decisions"]}
    seen: Set[Any] = set()
    for a in asked:
        d = known.get(a.get("key"))
        if d is None:
            raise ReconcileError(f"no decision {a.get('key')!r} in this graph")
        if a.get("answer") not in ANSWERS[d["kind"]]:
            raise ReconcileError(f"{a['key']}: the answer is one of "
                                 f"{', '.join(ANSWERS[d['kind']])}, not {a.get('answer')!r}")
        chosen = a.get("edges")
        if chosen is not None:
            if d["kind"] == "group" or not set(chosen) <= set(d["edges"]):
                raise ReconcileError(f"{a['key']}: these edges are not of this decision")
        for mark in ([a["key"]] if d["kind"] == "group" else (chosen or d["edges"])):
            if mark in seen:
                raise ReconcileError(f"{a['key']}: answered twice")
            seen.add(mark)
    work = _Work(graph)
    result = Reconciliation(left_before=left(graph))
    kept = {k: set(v) for k, v in result.left_before.items()}
    first = {"role": 0, "layout_group": 2, "dissolve": 2}
    done: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []

    for a in sorted(asked, key=lambda a: first.get(a["answer"], 1)):
        d, answer = known[a["key"]], a["answer"]
        edges = [work.by_id[i] for i in (a.get("edges") or d["edges"])]
        row = {"key": a["key"], "answer": answer, "connections": len(edges)}
        if answer == "role":
            _role(work, result, d, a, edges, row)
            kept["groups"].discard(d["group"])
        elif answer == "type":
            _type(work, a, edges, row)
        elif answer == "drop":
            for e in edges:
                work.drop(e)
        elif answer in ("layout_group", "dissolve"):
            for e in edges:
                work.drop(e)
            kept["groups"].discard(d["group"])
        elif d["kind"] == "group":
            (kept["groups"].add if answer == "leave" else kept["groups"].discard)(d["group"])
        else:
            for e in edges:
                (kept["edges"].add if answer == "leave" else kept["edges"].discard)(e.edge_id)
        done.append((d, row))

    # a group leaves only when nothing else speaks of it, all the answers applied
    leaving = {d["group"]: row for d, row in done if row["answer"] in ("layout_group", "dissolve")}
    for d, row in done:
        if d.get("group") not in leaving:
            continue
        gid = d["group"]
        others = Counter(m.edge_type for m in (work.now[id(e)] for e in work.touching.get(gid, []))
                         if m is not None)
        others.update("link" for l in getattr(graph, "links", None) or []
                      if gid in (l.get("source"), (l.get("target") or {}).get("node_id")))
        if others:
            what = ", ".join(f"{n} {t}" for t, n in sorted(others.items()))
            raise ReconcileError(f"{row['key']}: the group '{d['name']}' has other connections "
                                 f"({what}): decide those first, or in the same step")
    _to_layout(work, [d for d, row in done if row["answer"] == "layout_group"],
               [d["group"] for d, row in done if row["answer"] == "dissolve"])
    for gid in leaving:
        work.set_node(work.nodes[gid], None)

    work.write(result)
    result.applied = [row for _d, row in done]
    # what is no longer generic is no longer left as it is
    changed = {old.edge_id for _i, old, _new in result.edges}
    kept["edges"] -= changed
    _write_left(graph, kept)
    result.left_after = left(graph)
    return result


def _to_layout(work: _Work, chosen: List[Mapping[str, Any]], dissolved: List[str]) -> None:
    """The groups that become layout groups, and what the layout groups lose
    with the nodes that go."""
    new = {d["group"] for d in chosen}
    inside: Dict[str, str] = {}                 # a group of this step → the one it is drawn in
    held = {m: r["id"] for r in work.groups for m in r["members"]}
    for d in chosen:
        old = work.nodes[d["group"]]
        rec: Dict[str, Any] = {"id": d["group"], "name": str(old.name or "") or d["group"], "members": []}
        if old.description:
            rec["description"] = str(old.description)
        for eid in d["edges"]:
            member = work.by_id[eid].edge_source
            if member in new:
                inside.setdefault(member, d["group"])
            elif member in dissolved or member in rec["members"]:
                continue
            elif member in held:
                other = next(r["name"] for r in work.groups if r["id"] == held[member])
                raise ReconcileError(f"group:{d['group']}: '{_name(work.nodes[member])}' is already in the "
                                     f"layout group '{other}': a node is in one layout group only")
            else:
                rec["members"].append(member)
                held[member] = d["group"]
        work.groups.append(rec)
        work.groups_changed = True
    by_id = {r["id"]: r for r in work.groups}
    for r in work.groups:
        # a group that was a member, as a node, of a group already of the layout
        for m in [m for m in r["members"] if m in new or m in dissolved]:
            r["members"].remove(m)
            if m in new:
                inside.setdefault(m, r["id"])
            work.groups_changed = True
    for child, parent in inside.items():
        up: Optional[str] = parent
        while up is not None and up != child:
            up = by_id[up].get("parent")
        if up is None:                          # never inside itself
            by_id[child]["parent"] = parent


def layout_group_to_activity(graph: Any, group_id: str) -> Reconciliation:
    """«It is an activity»: a layout group becomes an ``ActivityNodeGroup`` with
    the same id and name, its members are ``is_in_activity``. In one step, that
    :func:`undo` takes back.

    A member the rules do not admit in an activity stops everything. The layout
    groups inside it go to the group that held it, which gets the activity as a
    member; their own members are not put in the activity, and a warning says so."""
    from .edges import Edge
    from .nodes.group_node import ActivityNodeGroup
    work, result = _Work(graph), Reconciliation(left_before=left(graph), left_after=left(graph))
    rec = next((r for r in work.groups if r["id"] == group_id), None)
    if rec is None:
        raise ReconcileError(f"no layout group {group_id!r} in this graph")
    role, edge_type = "ActivityNodeGroup", ROLES["ActivityNodeGroup"]
    refused = [m for m in rec["members"]
               if not connection_allowed_by_type(_type_of(work.nodes[m]), role, edge_type)]
    if refused:
        who = ", ".join(f"'{_name(work.nodes[m])}' ({_type_of(work.nodes[m])})" for m in refused[:5])
        raise ReconcileError(f"'{rec['name']}': {len(refused)} of its members cannot be in an activity "
                             f"({who}): take them out of the group first")
    children = [r["name"] for r in work.groups if r.get("parent") == group_id]
    without_layout_group(work.groups, group_id, members_up=False)
    if rec.get("parent"):
        next(r for r in work.groups if r["id"] == rec["parent"])["members"].append(group_id)
    work.groups_changed = True
    activity = ActivityNodeGroup(group_id, rec["name"], description=str(rec.get("description") or ""))
    born = []
    for m in rec["members"]:
        base = eid = f"{m}_{edge_type}_{group_id}"
        n = 2
        while eid in work.ids:
            eid, n = f"{base}_{n}", n + 1
        work.ids.add(eid)
        born.append(Edge(eid, m, group_id, edge_type))
    before = len(graph.nodes), len(graph.edges)
    work.write(result)
    graph.nodes = [*graph.nodes, activity]
    graph.edges = [*graph.edges, *born]
    result.nodes = [(before[0], None, activity)]
    result.edges = [(before[1] + i, None, e) for i, e in enumerate(born)]
    result.applied = [{"key": f"layout_group:{group_id}", "answer": "role", "role": role,
                       "edge_type": edge_type, "connections": len(born)}]
    if children:
        result.warnings.append(f"'{rec['name']}' held {len(children)} layout group(s) ({', '.join(children[:5])}): "
                               f"their members are not in the activity")
    return result


def _role(work: _Work, result: Reconciliation, d: Mapping[str, Any], a: Mapping[str, Any],
          edges: List[Any], row: Dict[str, Any]) -> None:
    role = a.get("role")
    offered = {r["role"] for r in d["roles"]}
    if role not in offered:
        raise ReconcileError(f"{a['key']}: the rules admit {', '.join(sorted(offered)) or 'no role'} "
                             f"for the members of '{d['name']}', not {role!r}")
    edge_type = ROLES[role]
    old = work.nodes[d["group"]]
    work.set_node(old, _with_role(old, role, a.get("kind")))
    row.update(role=role, edge_type=edge_type, already_said=0, not_admitted=0)
    for e in edges:
        if not _holds(work.nodes[e.edge_source], work.nodes[e.edge_target], edge_type):
            work.still_asking(e, edge_type)
            row["not_admitted"] += 1
        elif not work.typed(e, edge_type):
            row["already_said"] += 1
    if row["not_admitted"]:
        result.warnings.append(f"'{d['name']}': {row['not_admitted']} of its members cannot be in "
                               f"a {role}; they stay generic and are asked again")
    if role in _CONTAINERS and not any(e.edge_type == "has_first_epoch"
                                       and e.edge_source == old.node_id
                                       for e in work.touching.get(old.node_id, [])):
        result.warnings.append(f"'{d['name']}' is now a {role} without an epoch")
    # the lines that touch the group and remember their type
    for e in work.touching.get(old.node_id, []):
        if e.edge_type != GENERIC_CONNECTION or not work.waiting(e):
            continue
        asked = asked_type(e)
        s, t = work.nodes.get(e.edge_source), work.nodes.get(e.edge_target)
        if asked and s is not None and t is not None and _holds(s, t, asked):
            work.typed(e, asked)
            result.followed[asked] = result.followed.get(asked, 0) + 1


def _type(work: _Work, a: Mapping[str, Any], edges: List[Any], row: Dict[str, Any]) -> None:
    edge_type = a.get("edge_type")
    if not isinstance(edge_type, str) or not edge_type:
        raise ReconcileError(f"{a['key']}: say the edge_type")
    row.update(edge_type=edge_type, already_said=0)
    for e in edges:
        if not work.waiting(e):
            now = work.now[id(e)]
            if now is not None and now.edge_type == edge_type:
                continue                    # a role gave it already
            raise ReconcileError(f"{a['key']}: {e.edge_id!r} got its type from the role of its group")
        s, t = work.nodes[e.edge_source], work.nodes[e.edge_target]
        if not _holds(s, t, edge_type) or connection_read_only(s, t, edge_type):
            raise ReconcileError(f"{a['key']}: the rules do not admit {edge_type!r} from "
                                 f"'{_name(s)}' ({_type_of(s)}) to '{_name(t)}' ({_type_of(t)})")
        if not work.typed(e, edge_type):
            row["already_said"] += 1


def undo(graph: Any, result: Reconciliation) -> Reconciliation:
    """Put the graph back as it was before the reconciliation. Twice is once."""
    if result.undone:
        return result
    for attr, rows in (("nodes", result.nodes), ("edges", result.edges)):
        if not rows:
            continue
        back = {id(new): old for _i, old, new in rows if new is not None}
        out = [y for y in (back.get(id(x), x) for x in getattr(graph, attr)) if y is not None]
        for i, old, new in rows:            # in the order they had
            if new is None:
                out.insert(min(i, len(out)), old)
        setattr(graph, attr, out)
    _write_left(graph, result.left_before)
    if result.layout_groups is not None:
        graph.layout_groups = result.layout_groups[0]
    result.undone = True
    return result


__all__ = ["ANSWERS", "LEFT", "REASONS", "ROLES", "ReconcileError", "Reconciliation",
           "YED_LINE", "asked_type", "layout_group_to_activity", "left", "notice", "reconcile", "to_reconcile", "undo"]
