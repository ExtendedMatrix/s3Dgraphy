"""The relations BETWEEN patterns and the PROPOSED life of a pattern — MICRO-PT6
(7 Dec 2026, decisions of E.D. of the same day, brain note
``decisioni/il-pattern-chiave-di-scala``, «Rappresentazione e tela»).

A pattern is a :class:`~s3dgraphy.nodes.group_node.FunctionalUnitNodeGroup`.
Four bonds join two patterns (approved by E.D.):

* **containment** — ``is_in_functional_unit`` (a network, not a tree): drawn
  as nesting, not here;
* **succession** — a transformation, the villa that becomes a castle:
  ``changed_from`` latter → former (connections 1.6.56), drawn DOTTED (rule of
  E.D., 20 Nov 2026);
* **order in time** — before / after: ``is_after`` later → earlier, and its
  companion ``has_same_time`` (both already allowed between two patterns since
  connections 1.6.56);
* **comparison** — type · variety · variant, across sites too: NO edge of the
  datamodel says it (``generic_connection`` → P130 is generic, not a
  comparison); MICRO-PT6 forbids inventing one, so nothing is computed here —
  the proposal is in the report of MICRO-PT6.

DERIVED AND DECLARED. When the patterns have units, the bonds are DERIVED
from them — computed, never written:

* the ORDER: pattern A is BEFORE pattern B when some unit of B is more recent
  than some unit of A by a direct relation of the stratigraphy (``is_after``
  and every physical relation the connections datamodel says orders two units:
  ``overlies``, ``cuts``, ``fills``, ``abuts`` and their reverses,
  :meth:`~s3dgraphy.edges.connections_loader.ConnectionsDatamodel.ordering_edges`)
  and NO unit of A is more recent than a unit of B. The units are the members
  of each pattern, its sub-patterns' included. A unit that is in BOTH patterns
  (shared) counts for neither; two patterns of which one contains the other
  are not compared (the room is not «after» its building). When relations go
  both ways the order is MIXED: no order is derived, the counts are answered;
* the CONTACT: the units the two patterns SHARE, and the physical relations
  between a unit of one and a unit of the other (any physical relation,
  contemporaneity included: ``bonded_to``, ``equals``…).

Patterns with no units (drawn from above: the city, the province) have their
bonds DECLARED, each with its source: the edge (``is_after``,
``has_same_time``, ``changed_from``) between the two patterns, with
``attributes.source`` = the id of the document or extractor that states it
(connections 1.6.63, as a USV is sourced) and ``attributes.origin``.

THE COMPARISON. When a declared bond and a derived one are there together:
the same order → ``consolidated`` (drawn solid); the opposite order, or a mixed
derivation against a declared order, or a strict derived order against a
declared contemporaneity → ``conflict`` (the panel of the warnings, «to
verify»). A declared bond with nothing derived stays ``declared`` (dashed); a
derived one with nothing declared ``derived`` (a light line).

THE PROPOSED LIFE (:func:`proposed_life`). A pattern that does not declare
its life (no ``has_first_epoch`` / ``survive_in_epoch``, no dated property)
takes the life of its sub-patterns and members AS A PROPOSAL: the earliest
known start, the latest known end. Never written: the declared life always
wins (LG2: the life of an identity is declared), the proposal is answered
beside it, marked, with the epochs that would declare it
(:func:`proposed_epochs`) for «Accept the proposed life».
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from . import functional_units as FU

Interval = Tuple[Optional[float], Optional[float]]

ORDER = "order"
SAME_TIME = "same_time"
SUCCESSION = "succession"
CONTACT = "contact"
#: the kinds of a relation between two patterns this module answers
RELATION_KINDS = (ORDER, SAME_TIME, SUCCESSION, CONTACT)

DERIVED = "derived"
DECLARED = "declared"
CONSOLIDATED = "consolidated"
CONFLICT = "conflict"
#: the statuses of a relation
STATUSES = (DERIVED, DECLARED, CONSOLIDATED, CONFLICT)

#: the declared edges between two patterns and the kind they state
DECLARED_EDGES = {"is_after": ORDER, "has_same_time": SAME_TIME, "changed_from": SUCCESSION}

#: how many edges of evidence a derived relation carries as examples
EVIDENCE_SAMPLE = 6


# ── the structure ────────────────────────────────────────────────────────────

def _ancestors(graph: Any, fu_id: str) -> Set[str]:
    out: Set[str] = set()
    todo = list(FU.parents(graph, fu_id))
    while todo:
        p = todo.pop()
        if p in out:
            continue
        out.add(p)
        todo.extend(FU.parents(graph, p))
    return out


def _units_of(graph: Any, fids: Iterable[str]) -> Dict[str, Set[str]]:
    """``{unit_id: {pattern ids}}`` — every unit (a node that is not a
    pattern) member of a pattern, its sub-patterns' members included."""
    out: Dict[str, Set[str]] = {}
    for fid in fids:
        for m in FU.members(graph, fid, recursive=True):
            out.setdefault(m, set()).add(fid)
    return out


def _ordering() -> Dict[str, bool]:
    from .edges import get_connections_datamodel
    dm = get_connections_datamodel()
    out = dict(dm.ordering_edges())
    out.setdefault("is_after", True)
    return out


def _physical() -> Set[str]:
    from .edges import get_connections_datamodel
    dm = get_connections_datamodel()
    try:
        names = set(dm.physical_relations())
    except Exception:  # noqa: BLE001 — an older loader
        names = set()
    names |= set(dm.same_time_edges())
    names |= set(dm.ordering_edges())
    names.discard("is_after")
    names.discard("is_before")
    names.discard("has_same_time")
    names.discard("changed_from")
    return names


# ── the derivation ───────────────────────────────────────────────────────────

def derived_pairs(graph: Any) -> Dict[str, Any]:
    """What the units say of every pair of patterns, computed in one pass over
    the edges: ``{"before": {(a, b): [edge ids]}, "contact": {(a, b): {shared,
    physical}}}`` — ``before[(a, b)]`` the edges by which a unit of ``b`` is
    more recent than a unit of ``a`` (a before b); ``contact`` keyed by the
    sorted pair."""
    fus = [f.node_id for f in FU.functional_units_of(graph)]
    units = _units_of(graph, fus)
    anc = {f: _ancestors(graph, f) for f in fus}

    def nested(a: str, b: str) -> bool:
        return a in anc[b] or b in anc[a]

    ordering = _ordering()
    physical = _physical()
    before: Dict[Tuple[str, str], List[str]] = {}
    contact: Dict[Tuple[str, str], Dict[str, Any]] = {}

    def touch(a: str, b: str) -> Dict[str, Any]:
        key = (a, b) if a < b else (b, a)
        return contact.setdefault(key, {"shared": [], "physical": []})

    # the shared units
    for u, owners in units.items():
        if len(owners) < 2:
            continue
        own = sorted(owners)
        for i, a in enumerate(own):
            for b in own[i + 1:]:
                if not nested(a, b):
                    touch(a, b)["shared"].append(u)

    for e in graph.edges:
        s, t = e.edge_source, e.edge_target
        if s == t or s not in units or t not in units:
            continue
        direction = ordering.get(e.edge_type)
        is_phys = e.edge_type in physical
        if direction is None and not is_phys:
            continue
        later, earlier = (s, t) if direction in (True, None) else (t, s)
        for x in units[later]:
            for y in units[earlier]:
                if x == y or nested(x, y):
                    continue
                # a unit in both patterns counts for neither
                if later in units and y in units[later]:
                    continue
                if earlier in units and x in units[earlier]:
                    continue
                if direction is not None:
                    before.setdefault((y, x), []).append(e.edge_id)
                if is_phys:
                    touch(x, y)["physical"].append(e.edge_id)
    return {"before": before, "contact": contact}


def derived_order(pairs: Dict[str, Any], a: str, b: str) -> Optional[Dict[str, Any]]:
    """The order the units give between ``a`` and ``b``: ``{before: a|b|None,
    mixed, ab, ba, evidence}`` — ``before`` the earlier pattern when the
    relations go one way only; ``mixed`` when they go both ways (no order);
    None when no relation joins their units."""
    ab = pairs["before"].get((a, b), [])
    ba = pairs["before"].get((b, a), [])
    if not ab and not ba:
        return None
    first = a if ab and not ba else b if ba and not ab else None
    return {"before": first, "mixed": bool(ab and ba), "ab": len(ab), "ba": len(ba),
            "evidence": (ab or ba)[:EVIDENCE_SAMPLE] if first else (ab[:3] + ba[:3])}


# ── the declarations ─────────────────────────────────────────────────────────

def _source_of(graph: Any, edge: Any) -> Optional[Dict[str, Any]]:
    attrs = getattr(edge, "attributes", None) or {}
    sid = attrs.get("source")
    if not isinstance(sid, str) or not sid:
        return None
    node = graph.find_node_by_id(sid)
    return {"id": sid, "name": getattr(node, "name", None) or sid,
            "type": getattr(node, "node_type", None) if node is not None else None,
            "found": node is not None}


def declared_relations(graph: Any) -> List[Dict[str, Any]]:
    """The relations written between two patterns: ``[{kind, a, b, edge_id,
    edge_type, origin, source, change_type, transformation_kind}]`` — for
    ``order`` and ``succession`` ``a`` is the EARLIER (the target of
    ``is_after``, the former of ``changed_from``), for ``same_time`` the pair
    sorted."""
    out: List[Dict[str, Any]] = []
    for e in graph.edges:
        kind = DECLARED_EDGES.get(e.edge_type)
        if kind is None:
            continue
        s, t = graph.find_node_by_id(e.edge_source), graph.find_node_by_id(e.edge_target)
        if not (FU.is_functional_unit(s) and FU.is_functional_unit(t)) or s is t:
            continue
        attrs = getattr(e, "attributes", None) or {}
        if kind == SAME_TIME:
            a, b = sorted((e.edge_source, e.edge_target))
        else:
            a, b = e.edge_target, e.edge_source
        out.append({"kind": kind, "a": a, "b": b, "edge_id": e.edge_id, "edge_type": e.edge_type,
                    "origin": attrs.get("origin"), "source": _source_of(graph, e),
                    "change_type": attrs.get("change_type"),
                    "transformation_kind": attrs.get("transformation_kind")})
    return out


# ── the comparison ───────────────────────────────────────────────────────────

def _judge(declared: Dict[str, Any], derived: Optional[Dict[str, Any]]) -> Tuple[str, Optional[str]]:
    """``(status, reason)`` of a declared relation against what the units say."""
    if derived is None:
        return DECLARED, None
    if declared["kind"] in (ORDER, SUCCESSION):
        if derived["mixed"]:
            return CONFLICT, "mixed"
        if derived["before"] == declared["a"]:
            return CONSOLIDATED, None
        return CONFLICT, "opposite"
    if declared["kind"] == SAME_TIME:
        if derived["before"] is not None:
            return CONFLICT, "ordered"
        return DECLARED, None
    return DECLARED, None


def pattern_relations(graph: Any, *, lang: str = "en") -> Dict[str, Any]:
    """Every relation between two patterns of ``graph`` (MICRO-PT6):

    ``relations`` — ``[{id, kind, a, b, status, reason, derived, declared,
    label}]``: ``order`` (``a`` before ``b``), ``same_time``, ``succession``
    (``a`` the former, ``b`` the latter), ``contact`` (sorted pair; derived
    only, ``derived = {shared, physical}``); ``derived`` what the units say
    (:func:`derived_order`), ``declared`` the edge (:func:`declared_relations`);
    ``conflicts`` — the relations in ``conflict``, with a sentence in ``lang``
    («to verify»);
    ``rule`` — the rule in words, for the legend and the report."""
    it = str(lang or "en").lower().startswith("it")
    pairs = derived_pairs(graph)
    names = {f.node_id: f.name for f in FU.functional_units_of(graph)}
    rels: List[Dict[str, Any]] = []
    judged_orders: Set[Tuple[str, str]] = set()

    for d in declared_relations(graph):
        der = derived_order(pairs, d["a"], d["b"])
        status, reason = _judge(d, der)
        judged_orders.add(tuple(sorted((d["a"], d["b"]))))
        rels.append({"id": f"{d['kind']}:{d['edge_id']}", "kind": d["kind"], "a": d["a"], "b": d["b"],
                     "status": status, "reason": reason, "derived": der, "declared": d})

    seen: Set[Tuple[str, str]] = set()
    for (x, y) in list(pairs["before"].keys()):
        key = (x, y) if x < y else (y, x)
        if key in seen or key in judged_orders:
            continue
        seen.add(key)
        der = derived_order(pairs, key[0], key[1])
        if der is None:
            continue
        if der["before"] is None:
            a, b = key
        else:
            a = der["before"]
            b = key[1] if a == key[0] else key[0]
        rels.append({"id": f"order:{a}:{b}", "kind": ORDER, "a": a, "b": b, "status": DERIVED,
                     "reason": "mixed" if der["mixed"] else None, "derived": der, "declared": None})

    for (a, b), c in sorted(pairs["contact"].items()):
        rels.append({"id": f"contact:{a}:{b}", "kind": CONTACT, "a": a, "b": b, "status": DERIVED,
                     "reason": None, "declared": None,
                     "derived": {"shared": sorted(set(c["shared"])), "physical": c["physical"][:EVIDENCE_SAMPLE],
                                 "n_physical": len(c["physical"])}})

    def nm(i: str) -> str:
        return names.get(i) or i

    conflicts = []
    for r in rels:
        if r["status"] != CONFLICT:
            continue
        d, der = r["declared"], r["derived"] or {}
        src = (d.get("source") or {}).get("name") if d else None
        if r["kind"] == SAME_TIME:
            first = der.get("before")
            other = r["b"] if first == r["a"] else r["a"]
            txt = (f"«{nm(r['a'])}» e «{nm(r['b'])}» dichiarati contemporanei, ma le loro US dicono "
                   f"«{nm(first)}» prima di «{nm(other)}» — da verificare") if it else \
                  (f"«{nm(r['a'])}» and «{nm(r['b'])}» declared contemporary, but their units say "
                   f"«{nm(first)}» before «{nm(other)}» — to verify")
        elif r["reason"] == "mixed":
            txt = (f"{'Successione' if r['kind'] == SUCCESSION else 'Ordine'} dichiarato «{nm(r['a'])}» → «{nm(r['b'])}», "
                   f"ma le US vanno nei due versi ({der.get('ab')} e {der.get('ba')}) — da verificare") if it else \
                  (f"Declared {'succession' if r['kind'] == SUCCESSION else 'order'} «{nm(r['a'])}» → «{nm(r['b'])}», "
                   f"but the units go both ways ({der.get('ab')} and {der.get('ba')}) — to verify")
        else:
            txt = (f"{'Successione' if r['kind'] == SUCCESSION else 'Ordine'} dichiarato «{nm(r['a'])}» prima di «{nm(r['b'])}», "
                   f"ma le US dicono il contrario ({der.get('ba') or der.get('ab')} relazioni) — da verificare") if it else \
                  (f"Declared {'succession' if r['kind'] == SUCCESSION else 'order'} «{nm(r['a'])}» before «{nm(r['b'])}», "
                   f"but the units say the opposite ({der.get('ba') or der.get('ab')} relations) — to verify")
        if src:
            txt += f" ({'fonte' if it else 'source'}: {src})"
        conflicts.append({"id": r["id"], "a": r["a"], "b": r["b"], "kind": r["kind"],
                          "reason": r["reason"], "text": txt})

    rule = ("A prima di B quando qualche US di B è più recente di qualche US di A per una relazione diretta "
            "(is_after, copre, taglia, riempie, si appoggia) e nessuna US di A è più recente di una di B; "
            "le US condivise non contano; un pattern non si confronta con quelli che lo contengono; "
            "nei due versi = misto, nessun ordine.") if it else \
           ("A before B when some unit of B is more recent than some unit of A by a direct relation "
            "(is_after, overlies, cuts, fills, abuts) and no unit of A is more recent than one of B; "
            "shared units do not count; a pattern is not compared with those that contain it; "
            "both ways = mixed, no order.")
    return {"relations": rels, "conflicts": conflicts, "rule": rule}


# ── the proposed life ────────────────────────────────────────────────────────

def proposed_life(graph: Any, fu_id: str, *, chronology: Optional[Dict[str, Any]] = None,
                  epoch_intervals: Optional[Dict[str, Any]] = None,
                  _seen: Optional[Set[str]] = None) -> Optional[Dict[str, Any]]:
    """The life a pattern that does NOT declare one would take from its
    sub-patterns and members — a PROPOSAL, never written: ``{life: [start,
    end], from: [ids], rule}`` or None (the pattern declares its life: the
    declared one wins; or nothing under it is dated). Each sub-pattern gives
    its declared life, else its own proposal (recursively); each member its
    life (:func:`s3dgraphy.functional_units.life`). The start is the earliest
    known start, the end the latest known end; a bound nobody knows stays open."""
    intervals = graph.epoch_intervals() if epoch_intervals is None else epoch_intervals
    if FU.declared_life(graph, fu_id, epoch_intervals=intervals) != (None, None):
        return None
    chron = graph.chronology() if chronology is None else chronology
    seen = set() if _seen is None else _seen
    seen.add(fu_id)
    starts: List[float] = []
    ends: List[float] = []
    used: List[str] = []
    for c in FU.children(graph, fu_id):
        if c in seen:
            continue
        span = FU.declared_life(graph, c, epoch_intervals=intervals)
        if span == (None, None):
            sub = proposed_life(graph, c, chronology=chron, epoch_intervals=intervals, _seen=seen)
            span = tuple(sub["life"]) if sub else (None, None)
        if span != (None, None):
            used.append(c)
            if span[0] is not None:
                starts.append(span[0])
            if span[1] is not None:
                ends.append(span[1])
    for m in FU.members(graph, fu_id):
        node = graph.find_node_by_id(m)
        if FU.is_functional_unit(node):
            continue
        span = FU.life(graph, m, chronology=chron)
        if span != (None, None):
            used.append(m)
            if span[0] is not None:
                starts.append(span[0])
            if span[1] is not None:
                ends.append(span[1])
    if not starts and not ends:
        return None
    return {"life": [min(starts) if starts else None, max(ends) if ends else None],
            "from": used, "rule": "children_and_members"}


def proposed_epochs(graph: Any, span: Interval, *,
                    epoch_intervals: Optional[Dict[str, Any]] = None) -> Dict[str, Optional[str]]:
    """The epochs that would DECLARE a proposed life (for «Accept the proposed
    life»): ``{first, last}`` — ``first`` the epoch holding the start (the
    narrowest when several do), ``last`` the epoch holding the end when it is
    another one (``survive_in_epoch``), else None. Epochs only, not horizons:
    the life of an identity is declared by its epochs (LG2)."""
    intervals = graph.epoch_intervals() if epoch_intervals is None else epoch_intervals

    def holding(v: Optional[float]) -> Optional[str]:
        if v is None:
            return None
        best: Optional[Tuple[float, str]] = None
        for eid, iv in (intervals or {}).items():
            s, e = (iv or {}).get("start"), (iv or {}).get("end")
            if s is None or e is None or not (s <= v <= e):
                continue
            width = e - s
            if best is None or width < best[0]:
                best = (width, eid)
        return best[1] if best else None

    first = holding(span[0])
    last = holding(span[1])
    if last == first:
        last = None
    return {"first": first, "last": last}


__all__ = ["RELATION_KINDS", "STATUSES", "ORDER", "SAME_TIME", "SUCCESSION", "CONTACT",
           "DERIVED", "DECLARED", "CONSOLIDATED", "CONFLICT", "DECLARED_EDGES",
           "derived_pairs", "derived_order", "declared_relations", "pattern_relations",
           "proposed_life", "proposed_epochs"]
