"""MICRO-RIP4 (5) · the guardian of cycles in time, for everybody.

A pure function: «would this relation (or these, written together in this
order) close a cycle in time, and by which road?». It serves whoever writes
with a GESTURE — EMStudio, EM Tools, the node, a script — before writing. It
blocks nothing by itself: an importer is never refused (a file opens with its
cycle, and :func:`s3dgraphy.diagnostics.detect_stratigraphic_cycles` and the
repairer say it).

The twin of EMStudio's ``frontend/src/no-cycle.ts`` (MICRO-PT124), the same
rule and the same answers; ``tests/fixtures/no-cycle-parity.json`` holds the
cases both must answer alike.

WHICH RELATIONS COUNT — read off the connections datamodel, never a list
written here:

* an ORDER is every name of :meth:`ConnectionsDatamodel.ordering_edges`
  (is_after, cuts, overlies, fills, abuts, their reverses read the other way
  round, the older spellings), with its «the source is more recent»;
* a CONTEMPORANEITY is ``has_same_time`` and every name of
  :meth:`ConnectionsDatamodel.same_time_edges` (bonded_to, equals and their
  other names).

Everything else (membership, epochs, paradata, ``contrasts_with``) orders
nothing in time. Edges that touch an epoch are left out (an epoch is a lane).
An edge whose ``attributes.removed`` is true is not read.

WHAT IS A CYCLE — a closed road with at least one order on it: A after B
after … after A; A contemporary with B while A already comes after … after B;
a unit with itself. A relation is refused when it would CLOSE such a road. On
a graph that already holds one (a file, an import, work done offline) the knot
is left alone: a relation between two units already tied in the same
contradictory knot creates nothing new and passes, while a road through a
relation of the same call is always new.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import (Any, Dict, Iterable, List, Mapping, Optional, Sequence,
                    Tuple, Union)

__all__ = [
    "Step", "CycleRefusal", "CycleIndex", "relation_kind", "time_relations",
    "check_relations", "would_close_cycle",
]

ORDER = "order"
SAME = "same"


def time_relations() -> Dict[str, Tuple[str, bool]]:
    """Every edge name that says something in time: ``name → ("order",
    source_is_more_recent)`` or ``name → ("same", False)``. Read off the
    connections datamodel."""
    from ..edges.connections_loader import get_connections_datamodel
    dm = get_connections_datamodel()
    out: Dict[str, Tuple[str, bool]] = {
        n: (ORDER, bool(newer)) for n, newer in dm.ordering_edges().items()}
    for n in dm.same_time_edges():
        out[n] = (SAME, False)
    # `has_same_time` is the contemporaneity itself, the edge the others imply
    out["has_same_time"] = (SAME, False)
    return out


_KINDS: Optional[Dict[str, Tuple[str, bool]]] = None


def relation_kind(edge_type: Optional[str]) -> Optional[Tuple[str, bool]]:
    """What ``edge_type`` says in time: ``("order", source_is_more_recent)``,
    ``("same", False)``, or None."""
    global _KINDS
    if _KINDS is None:
        _KINDS = time_relations()
    return _KINDS.get(edge_type) if edge_type else None


@dataclass(frozen=True)
class Step:
    """One step of a road: ``frm`` comes after ``to`` (``rel == "after"``), or
    the two are contemporary (``"same"``); ``edge`` is the relation that says
    so, as written (``id`` when it has one, ``source``, ``target``,
    ``edge_type``)."""
    frm: str
    to: str
    rel: str
    edge: Mapping[str, Any]

    def as_dict(self) -> Dict[str, Any]:
        return {"from": self.frm, "to": self.to, "rel": self.rel,
                "edge": dict(self.edge)}


@dataclass(frozen=True)
class CycleRefusal:
    """A relation the guardian refuses, and why.

    ``kind``: ``self`` (a unit with itself), ``order`` (newer after older
    while older already comes after newer), ``same`` (contemporary while one
    already comes after the other). ``newer``/``older``: for an order the unit
    the relation makes newer / older; for ``same`` the two ends, ``newer``
    being the one the road says is after. ``road``: the road already there
    (and in the relations of the same call before this one) — ``older`` …
    ``newer`` for an order, ``newer`` … ``older`` for a contemporaneity; empty
    for ``self``. ``direct``: the one relation that contradicts, when the road
    is a single order (the one a gesture may turn around)."""
    edge: Mapping[str, Any]
    kind: str
    newer: str
    older: str
    road: Tuple[Step, ...] = ()
    direct: Optional[Mapping[str, Any]] = None

    def units(self) -> List[str]:
        """The units of the road, in order."""
        if not self.road:
            return [str(self.edge["source"])]
        return [self.road[0].frm] + [s.to for s in self.road]

    def road_words(self, name=lambda i: i) -> str:
        """``A → B = C`` (→ comes after, = contemporary with)."""
        if not self.road:
            return name(str(self.edge["source"]))
        out = name(self.road[0].frm)
        for s in self.road:
            out += (" → " if s.rel == "after" else " = ") + name(s.to)
        return out

    def sentence(self, name=lambda i: i) -> str:
        """The refusal in one English sentence."""
        if self.kind == "self":
            return f"{name(self.edge['source'])} cannot be related in time to itself."
        n, o = name(self.newer), name(self.older)
        long = len(self.road) > 1 or any(s.rel == "same" for s in self.road)
        if self.kind == ORDER:
            head = f"{n} cannot come after {o}: {o} already comes after {n}"
        else:
            head = f"{n} cannot be contemporary with {o}: {n} already comes after {o}"
        return (head + (f" — {self.road_words(name)}" if long else "") + ".")

    def as_dict(self) -> Dict[str, Any]:
        return {"edge": dict(self.edge), "kind": self.kind, "newer": self.newer,
                "older": self.older, "road": [s.as_dict() for s in self.road],
                "direct": dict(self.direct) if self.direct else None}


def _get(x: Any, *names: str) -> Any:
    for n in names:
        if isinstance(x, Mapping):
            if n in x:
                return x[n]
        elif hasattr(x, n):
            return getattr(x, n)
    return None


class CycleIndex:
    """A graph read as time: units, «newer → older» arrows, contemporaries.

    Built from a :class:`~s3dgraphy.graph.Graph`, or from the nodes and edges
    of an em.json (dicts with ``id``/``node_type`` and ``id``/``source``/
    ``target``/``edge_type``). :meth:`add` reads one more edge in place."""

    def __init__(self, nodes: Iterable[Any] = (), edges: Iterable[Any] = ()):
        self.idx: Dict[str, int] = {}
        self.ids: List[str] = []
        self.out: List[List[Tuple[int, Dict[str, Any]]]] = []
        self.inn: List[List[Tuple[int, Dict[str, Any]]]] = []
        self.same: List[List[Tuple[int, Dict[str, Any]]]] = []
        self._epochs: set = set()
        self._comp: Optional[List[int]] = None
        self._knotted: Optional[List[bool]] = None
        for n in nodes:
            nid = _get(n, "node_id", "id")
            if nid is None:
                continue
            if _get(n, "node_type") == "EpochNode":
                self._epochs.add(str(nid))
                continue
            self._slot(str(nid))
        for e in edges:
            self.add(e)

    @classmethod
    def of(cls, graph: Any) -> "CycleIndex":
        """The index of a Graph, or of an em.json graph section / document."""
        if isinstance(graph, Mapping):
            sec = graph
            if "graph" in graph and isinstance(graph["graph"], Mapping):
                sec = graph["graph"]
            return cls(sec.get("nodes") or (), sec.get("edges") or ())
        return cls(getattr(graph, "nodes", ()), getattr(graph, "edges", ()))

    def _slot(self, nid: str) -> int:
        i = self.idx.get(nid)
        if i is None:
            i = len(self.ids)
            self.idx[nid] = i
            self.ids.append(nid)
            self.out.append([])
            self.inn.append([])
            self.same.append([])
            self._comp = None
        return i

    def add(self, e: Any) -> None:
        """Read one edge (nothing when it says nothing in time)."""
        attrs = _get(e, "attributes") or {}
        if isinstance(attrs, Mapping) and attrs.get("removed"):
            return
        et = _get(e, "edge_type")
        k = relation_kind(et)
        src, tgt = _get(e, "edge_source", "source"), _get(e, "edge_target", "target")
        if not k or src is None or tgt is None:
            return
        src, tgt = str(src), str(tgt)
        if src == tgt or src in self._epochs or tgt in self._epochs:
            return
        a, b = self._slot(src), self._slot(tgt)
        eid = _get(e, "edge_id", "id")
        ref: Dict[str, Any] = ({"id": str(eid)} if eid else {})
        ref.update(source=src, target=tgt, edge_type=str(et))
        if k[0] == SAME:
            self.same[a].append((b, ref))
            self.same[b].append((a, ref))
        else:
            n, o = (a, b) if k[1] else (b, a)
            self.out[n].append((o, ref))
            self.inn[o].append((n, ref))
        self._comp = None

    def is_epoch(self, nid: str) -> bool:
        return nid in self._epochs

    def _components(self) -> Tuple[List[int], List[bool]]:
        if self._comp is not None and self._knotted is not None:
            return self._comp, self._knotted
        n = len(self.ids)

        def succ(v: int) -> List[int]:
            return [w for w, _ in self.out[v]] + [w for w, _ in self.same[v]]

        index = [-1] * n
        low = [0] * n
        on = [False] * n
        comp = [-1] * n
        stack: List[int] = []
        nxt = nc = 0
        for root in range(n):
            if index[root] != -1:
                continue
            work = [[root, 0, succ(root)]]
            index[root] = low[root] = nxt
            nxt += 1
            stack.append(root)
            on[root] = True
            while work:
                top = work[-1]
                v, i, s = top
                if i < len(s):
                    top[1] += 1
                    w = s[i]
                    if index[w] == -1:
                        index[w] = low[w] = nxt
                        nxt += 1
                        stack.append(w)
                        on[w] = True
                        work.append([w, 0, succ(w)])
                    elif on[w]:
                        low[v] = min(low[v], index[w])
                else:
                    work.pop()
                    if work:
                        p = work[-1][0]
                        low[p] = min(low[p], low[v])
                    if low[v] == index[v]:
                        while True:
                            w = stack.pop()
                            on[w] = False
                            comp[w] = nc
                            if w == v:
                                break
                        nc += 1
        knotted = [False] * nc
        for v in range(n):
            for w, _ in self.out[v]:
                if comp[v] == comp[w]:
                    knotted[comp[v]] = True
        self._comp, self._knotted = comp, knotted
        return comp, knotted

    def same_knot(self, a: str, b: str) -> bool:
        """Are ``a`` and ``b`` already tied in the same contradictory knot?"""
        ia, ib = self.idx.get(a), self.idx.get(b)
        if ia is None or ib is None:
            return False
        comp, knotted = self._components()
        return comp[ia] == comp[ib] and knotted[comp[ia]]

    def knots(self) -> int:
        """How many contradictory knots the graph holds."""
        return sum(1 for k in self._components()[1] if k)


class _Overlay:
    def __init__(self) -> None:
        self.out: Dict[int, List[Tuple[int, Dict[str, Any]]]] = {}
        self.same: Dict[int, List[Tuple[int, Dict[str, Any]]]] = {}
        self.extra_ids: Dict[str, int] = {}
        self.extra_names: List[str] = []


def _road(ix: CycleIndex, ov: _Overlay, frm: int, to: int,
          need_order: bool) -> Optional[List[Step]]:
    """A road from ``frm`` to ``to`` going forward in «after» (newer → older)
    and across contemporaries; ``need_order``: at least one order on it.
    Breadth-first on (unit, «an order seen yet»): the road found is short,
    and the same one no-cycle.ts finds (same order of visit)."""
    base = len(ix.ids)
    n = base + len(ov.extra_names)

    def name(i: int) -> str:
        return ix.ids[i] if i < base else ov.extra_names[i - base]

    seen = [False] * (n * 2)
    prev = [-1] * (n * 2)
    prev_step: List[Optional[Step]] = [None] * (n * 2)
    q = [frm * 2]
    seen[frm * 2] = True
    qi = 0
    while qi < len(q):
        st = q[qi]
        v, bit = st >> 1, st & 1
        if v == to and (bit == 1 or not need_order) and qi > 0:
            steps: List[Step] = []
            x = st
            while prev[x] >= 0:
                steps.append(prev_step[x])  # type: ignore[arg-type]
                x = prev[x]
            return list(reversed(steps))
        qi += 1

        def visit(w: int, nb: int, step: Step) -> None:
            s2 = w * 2 + nb
            if seen[s2]:
                return
            seen[s2] = True
            prev[s2] = st
            prev_step[s2] = step
            q.append(s2)

        outs = (ix.out[v] if v < base else []) + ov.out.get(v, [])
        for w, e in outs:
            visit(w, 1, Step(name(v), name(w), "after", e))
        sames = (ix.same[v] if v < base else []) + ov.same.get(v, [])
        for w, e in sames:
            visit(w, bit, Step(name(v), name(w), "same", e))
    return None


Relation = Union[Mapping[str, Any], Sequence[str]]


def _rel(r: Relation) -> Dict[str, str]:
    if isinstance(r, Mapping):
        return {"source": str(r["source"]), "target": str(r["target"]),
                "edge_type": str(r.get("edge_type") or "is_after")}
    s, t, *rest = r
    return {"source": str(s), "target": str(t),
            "edge_type": str(rest[0]) if rest else "is_after"}


def check_relations(graph: Any, relations: Iterable[Relation]) -> Optional[CycleRefusal]:
    """Would these relations, written together in this order, close a cycle in
    time? The first refusal (:class:`CycleRefusal`), or None.

    ``graph`` is a :class:`CycleIndex`, a Graph, or an em.json graph section
    (``{"nodes": [...], "edges": [...]}``) or document. Each relation is a
    mapping with ``source``, ``target``, ``edge_type`` or a tuple
    ``(source, target[, edge_type])``; ``edge_type`` defaults to ``is_after``.
    Relations that say nothing in time pass. Pure: nothing is written."""
    ix = graph if isinstance(graph, CycleIndex) else CycleIndex.of(graph)
    ov = _Overlay()
    ov_edges: List[int] = []    # identities of the call's own relations

    def at(nid: str) -> int:
        i = ix.idx.get(nid)
        if i is not None:
            return i
        j = ov.extra_ids.get(nid)
        if j is None:
            j = len(ix.ids) + len(ov.extra_names)
            ov.extra_ids[nid] = j
            ov.extra_names.append(nid)
        return j

    def uses_overlay(steps: List[Step]) -> bool:
        return any(id(s.edge) in ov_edges for s in steps)

    for raw in relations:
        r = _rel(raw)
        k = relation_kind(r["edge_type"])
        if not k:
            continue
        if ix.is_epoch(r["source"]) or ix.is_epoch(r["target"]):
            continue
        ref = dict(r)
        if r["source"] == r["target"]:
            return CycleRefusal(ref, "self", r["source"], r["source"])
        a, b = at(r["source"]), at(r["target"])
        if k[0] == ORDER:
            n, o = (a, b) if k[1] else (b, a)
            back = _road(ix, ov, o, n, False)
            if back and (uses_overlay(back) or not ix.same_knot(r["source"], r["target"])):
                direct = (back[0].edge if len(back) == 1 and back[0].rel == "after"
                          else None)
                return CycleRefusal(ref, ORDER,
                                    r["source"] if k[1] else r["target"],
                                    r["target"] if k[1] else r["source"],
                                    tuple(back), direct)
            ov.out.setdefault(n, []).append((o, ref))
            ov_edges.append(id(ref))
        else:
            ab = _road(ix, ov, a, b, True)
            ba = None if ab else _road(ix, ov, b, a, True)
            back = ab or ba
            if back and (uses_overlay(back) or not ix.same_knot(r["source"], r["target"])):
                nn, oo = ((r["source"], r["target"]) if ab
                          else (r["target"], r["source"]))
                return CycleRefusal(ref, SAME, nn, oo, tuple(back), None)
            ov.same.setdefault(a, []).append((b, ref))
            ov.same.setdefault(b, []).append((a, ref))
            ov_edges.append(id(ref))
    return None


def would_close_cycle(graph: Any, source: str, target: str,
                      edge_type: str = "is_after") -> Optional[CycleRefusal]:
    """The one-relation form of :func:`check_relations`: would
    ``source —edge_type→ target`` close a cycle in time, and by which road?"""
    return check_relations(graph, [(source, target, edge_type)])
