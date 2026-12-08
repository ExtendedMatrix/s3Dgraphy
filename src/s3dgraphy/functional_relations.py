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
* **comparison** — type · variety · variant, across sites too, and at the
  scale of the landscape the villa and the plateau it stands on:
  ``is_comparable_to`` (connections 1.6.64, MICRO-PT8, approved by E.D. on the
  proposal of the report of MICRO-PT6), symmetric in reading, with
  ``attributes.role`` (an OPEN vocabulary, :func:`comparison_roles`) and
  ``attributes.source``. Always DECLARED: a comparison is never derived.

DERIVED AND DECLARED. When the patterns have units, the bonds are DERIVED
from them — computed, never written:

* the ORDER: pattern A is BEFORE pattern B when some unit of B is more recent
  than some unit of A by a direct relation of the stratigraphy (``is_after``
  and every physical relation the connections datamodel says orders two units:
  ``overlies``, ``cuts``, ``fills``, ``abuts`` and their reverses,
  :meth:`~s3dgraphy.edges.connections_loader.ConnectionsDatamodel.ordering_edges`)
  and NO unit of A is more recent than a unit of B. Since MICRO-PT8 (E.D. 7
  Dec 2026, «sì» to question 3 of PT6) the relation is TRANSITIVE: the
  reachability over the same temporal edges the Matrix derives its order from
  (A covers X covers B ⇒ A after B), through any node, up to ``depth`` steps
  (:data:`TRANSITIVE_DEPTH`; ``depth=1`` is the direct rule of PT6). A MIXED
  pair is then a CYCLE between the two patterns (a unit of A before one of B
  and a unit of B before one of A, or a cycle among the units themselves): an
  error, answered in ``cycles`` with its paths for the panel of the warnings. The units are the members
  of each pattern, its sub-patterns' included. A unit that is in BOTH patterns
  (shared) counts for neither; two patterns of which one contains the other
  are not compared (the room is not «after» its building). When relations go
  both ways the order is MIXED: no order is derived, the counts are answered;
* the CONTACT: the physical relations between a unit of one and a unit of
  the other (any physical relation, contemporaneity included: ``bonded_to``,
  ``equals``…) — ONLY those. Since MICRO-PT22 (E.D. 8 Dec 2026, «procedi» on
  question 2 of the report of PT20) the units the two patterns share do not
  make a contact: a unit in two patterns is instanced in each (visual rules
  1.6.64, ``shared_member.mark`` none), it is not a place where they touch.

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
COMPARISON = "comparison"
#: the kinds of a relation between two patterns this module answers
RELATION_KINDS = (ORDER, SAME_TIME, SUCCESSION, CONTACT, COMPARISON)

DERIVED = "derived"
DECLARED = "declared"
CONSOLIDATED = "consolidated"
CONFLICT = "conflict"
#: the statuses of a relation
STATUSES = (DERIVED, DECLARED, CONSOLIDATED, CONFLICT)

#: the declared edges between two patterns and the kind they state
DECLARED_EDGES = {"is_after": ORDER, "has_same_time": SAME_TIME, "changed_from": SUCCESSION,
                  "is_comparable_to": COMPARISON}

#: how many steps of the stratigraphy the derived order follows (MICRO-PT8,
#: [scelta PT8]): deep enough for the longest chain of a real Matrix seen so far
#: (Porta Nord, villa–castello), shallow enough that a far, unrelated chain does
#: not order two patterns by accident. ``depth=1`` = the direct rule of PT6.
TRANSITIVE_DEPTH = 32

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

def _temporal_adjacency(graph: Any) -> Dict[str, List[Tuple[str, str]]]:
    """``{later: [(earlier, edge_id)]}`` — the temporal edges the Matrix orders
    by (the connections datamodel's ordering edges, ``is_after`` among them,
    read in their direction), over EVERY node: a chain may pass through units
    that are in no pattern."""
    ordering = _ordering()
    adj: Dict[str, List[Tuple[str, str]]] = {}
    for e in graph.edges:
        direction = ordering.get(e.edge_type)
        if direction is None or e.edge_source == e.edge_target:
            continue
        later, earlier = (e.edge_source, e.edge_target) if direction else (e.edge_target, e.edge_source)
        adj.setdefault(later, []).append((earlier, e.edge_id))
    return adj


def _reach(adj: Dict[str, List[Tuple[str, str]]], start: str, depth: int) -> Dict[str, Tuple[str, Optional[str], int]]:
    """Breadth first from ``start`` towards the EARLIER, at most ``depth``
    steps: ``{reached: (previous node, edge id, steps)}`` (shortest paths)."""
    seen: Dict[str, Tuple[str, Optional[str], int]] = {start: (start, None, 0)}
    frontier = [start]
    d = 0
    while frontier and d < depth:
        d += 1
        nxt: List[str] = []
        for n in frontier:
            for m, eid in adj.get(n, ()):
                if m in seen:
                    continue
                seen[m] = (n, eid, d)
                nxt.append(m)
        frontier = nxt
    seen.pop(start, None)
    return seen


def _path(tree: Dict[str, Tuple[str, Optional[str], int]], start: str, end: str) -> Tuple[List[str], List[str]]:
    """``(nodes, edges)`` from ``start`` to ``end`` in a tree of :func:`_reach`."""
    nodes, edges = [end], []
    cur = end
    while cur != start and cur in tree:
        prev, eid, _d = tree[cur]
        if eid:
            edges.append(eid)
        nodes.append(prev)
        cur = prev
    return list(reversed(nodes)), list(reversed(edges))


def derived_pairs(graph: Any, *, depth: Optional[int] = None) -> Dict[str, Any]:
    """What the units say of every pair of patterns: ``{"before": {(a, b):
    [{later, earlier, steps, edges, nodes}]}, "contact": {(a, b): {physical}},
    "depth"}`` — ``before[(a, b)]`` the chains by which a unit of
    ``b`` is more recent than a unit of ``a`` (a before b), each with its
    path (MICRO-PT8: transitive, at most ``depth`` steps, default
    :data:`TRANSITIVE_DEPTH`); ``contact`` keyed by the sorted pair, from the
    DIRECT physical relations only (MICRO-PT22: never from the shared units)."""
    depth = TRANSITIVE_DEPTH if depth is None else max(1, int(depth))
    fus = [f.node_id for f in FU.functional_units_of(graph)]
    units = _units_of(graph, fus)
    anc = {f: _ancestors(graph, f) for f in fus}

    def nested(a: str, b: str) -> bool:
        return a in anc[b] or b in anc[a]

    ordering = _ordering()
    physical = _physical()
    before: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    contact: Dict[Tuple[str, str], Dict[str, Any]] = {}

    def touch(a: str, b: str) -> Dict[str, Any]:
        key = (a, b) if a < b else (b, a)
        return contact.setdefault(key, {"physical": []})

    # the contact: direct physical relations only (MICRO-PT22: a unit the two
    # patterns share is instanced in each, it is not a contact)
    for e in graph.edges:
        s, t = e.edge_source, e.edge_target
        if s == t or s not in units or t not in units or e.edge_type not in physical:
            continue
        for x in units[s]:
            for y in units[t]:
                if x == y or nested(x, y) or y in units[s] or x in units[t]:
                    continue
                touch(x, y)["physical"].append(e.edge_id)

    # the order: reachability, transitive up to `depth`
    adj = _temporal_adjacency(graph)
    for later in sorted(units):
        tree = _reach(adj, later, depth)
        for earlier, (_p, _e, steps) in tree.items():
            if earlier not in units:
                continue
            for x in units[later]:
                for y in units[earlier]:
                    if x == y or nested(x, y):
                        continue
                    # a unit in both patterns counts for neither
                    if y in units[later] or x in units[earlier]:
                        continue
                    nodes, edges = _path(tree, later, earlier)
                    before.setdefault((y, x), []).append(
                        {"later": later, "earlier": earlier, "steps": steps, "edges": edges, "nodes": nodes})
    return {"before": before, "contact": contact, "depth": depth}


def derived_order(pairs: Dict[str, Any], a: str, b: str) -> Optional[Dict[str, Any]]:
    """The order the units give between ``a`` and ``b``: ``{before: a|b|None,
    mixed, ab, ba, evidence, direct, transitive, steps, paths}`` — ``before``
    the earlier pattern when the chains go one way only; ``mixed`` when they go
    both ways (no order: a cycle, :func:`pattern_relations` ``cycles``); None
    when no chain joins their units. ``ab`` / ``ba`` count the chains (unit
    pairs) each way; ``direct`` those of one step (the rule of PT6),
    ``transitive`` the longer ones; ``evidence`` the edges of the shortest
    chains, ``paths`` their units (a sample)."""
    ab = pairs["before"].get((a, b), [])
    ba = pairs["before"].get((b, a), [])
    if not ab and not ba:
        return None
    first = a if ab and not ba else b if ba and not ab else None
    chains = sorted(ab if first == a else ba if first == b else ab + ba, key=lambda c: (c["steps"], c["later"], c["earlier"]))
    sample = chains[:EVIDENCE_SAMPLE] if first else (sorted(ab, key=lambda c: c["steps"])[:3] + sorted(ba, key=lambda c: c["steps"])[:3])
    evidence: List[str] = []
    for c in sample:
        for eid in c["edges"]:
            if eid not in evidence:
                evidence.append(eid)
    both = ab + ba
    return {"before": first, "mixed": bool(ab and ba), "ab": len(ab), "ba": len(ba),
            "direct": sum(1 for c in both if c["steps"] == 1),
            "transitive": sum(1 for c in both if c["steps"] > 1),
            "steps": min(c["steps"] for c in both),
            "evidence": evidence[:EVIDENCE_SAMPLE * 2],
            "paths": [c["nodes"] for c in sample]}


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
        if kind in (SAME_TIME, COMPARISON):
            a, b = sorted((e.edge_source, e.edge_target))
        else:
            a, b = e.edge_target, e.edge_source
        out.append({"kind": kind, "a": a, "b": b, "edge_id": e.edge_id, "edge_type": e.edge_type,
                    "origin": attrs.get("origin"), "source": _source_of(graph, e),
                    "change_type": attrs.get("change_type"),
                    "transformation_kind": attrs.get("transformation_kind"),
                    # MICRO-PT8 · the comparison: in what sense, and who drew it (the source side)
                    "role": attrs.get("role") if kind == COMPARISON else None,
                    "drawn_from": e.edge_source if kind == COMPARISON else None})
    return out


# ── the comparison ───────────────────────────────────────────────────────────

def _judge(declared: Dict[str, Any], derived: Optional[Dict[str, Any]]) -> Tuple[str, Optional[str]]:
    """``(status, reason)`` of a declared relation against what the units say."""
    if derived is None or declared["kind"] == COMPARISON:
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


def pattern_relations(graph: Any, *, lang: str = "en", depth: Optional[int] = None) -> Dict[str, Any]:
    """Every relation between two patterns of ``graph`` (MICRO-PT6):

    ``relations`` — ``[{id, kind, a, b, status, reason, derived, declared,
    label}]``: ``order`` (``a`` before ``b``), ``same_time``, ``succession``
    (``a`` the former, ``b`` the latter), ``contact`` (sorted pair; derived
    only, ``derived = {physical, n_physical}``, from the physical relations
    between their units only, MICRO-PT22); ``derived`` what the units say
    (:func:`derived_order`), ``declared`` the edge (:func:`declared_relations`);
    ``conflicts`` — the relations in ``conflict``, with a sentence in ``lang``
    («to verify»);
    ``cycles`` (MICRO-PT8) — every MIXED pair (a cycle between two patterns)
    and every cycle among the units themselves, with its path and a sentence
    for the panel of the warnings;
    ``depth`` — the steps the derived order follows;
    ``rule`` — the rule in words, for the legend and the report."""
    it = str(lang or "en").lower().startswith("it")
    pairs = derived_pairs(graph, depth=depth)
    names = {f.node_id: f.name for f in FU.functional_units_of(graph)}
    rels: List[Dict[str, Any]] = []
    judged_orders: Set[Tuple[str, str]] = set()

    for d in declared_relations(graph):
        der = derived_order(pairs, d["a"], d["b"])
        if d["kind"] == COMPARISON:
            # a comparison says nothing of time: the pair keeps its derived order
            rels.append({"id": f"comparison:{d['edge_id']}", "kind": COMPARISON, "a": d["a"], "b": d["b"],
                         "status": DECLARED, "reason": None, "derived": None, "declared": d})
            continue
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
                     "derived": {"physical": c["physical"][:EVIDENCE_SAMPLE],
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

    # MICRO-PT8 · a mixed pair is a cycle between two patterns: an error, with its paths
    cycles: List[Dict[str, Any]] = []
    for r in rels:
        der = r.get("derived") or {}
        if r["kind"] != ORDER or not der.get("mixed"):
            continue
        ab = sorted(pairs["before"].get((r["a"], r["b"]), []), key=lambda c: c["steps"])[:1]
        ba = sorted(pairs["before"].get((r["b"], r["a"]), []), key=lambda c: c["steps"])[:1]
        paths = [c["nodes"] for c in ab + ba]

        def chain(p: List[str]) -> str:
            return " → ".join(nm(x) for x in p)
        txt = (f"Ciclo tra «{nm(r['a'])}» e «{nm(r['b'])}»: le US vanno nei due versi "
               f"({der.get('ab')} e {der.get('ba')}) — percorsi: " + " · ".join(chain(p) for p in paths)) if it else \
              (f"Cycle between «{nm(r['a'])}» and «{nm(r['b'])}»: the units go both ways "
               f"({der.get('ab')} and {der.get('ba')}) — paths: " + " · ".join(chain(p) for p in paths))
        cycles.append({"id": f"cycle:{r['a']}:{r['b']}", "kind": "patterns", "a": r["a"], "b": r["b"],
                       "paths": paths, "text": txt})
    for cyc in unit_cycles(graph):
        txt = ("Ciclo tra le US: " if it else "Cycle among the units: ") + " → ".join(nm(x) for x in cyc + cyc[:1])
        cycles.append({"id": "cycle:units:" + ":".join(cyc), "kind": "units", "a": cyc[0], "b": cyc[-1],
                       "paths": [cyc + cyc[:1]], "text": txt})

    d = pairs["depth"]
    rule = (f"A prima di B quando qualche US di B è più recente di qualche US di A per una catena di relazioni "
            f"(is_after, copre, taglia, riempie, si appoggia; transitiva, al più {d} passi, anche attraverso US "
            "che non sono in nessun pattern) e nessuna US di A è più recente di una di B; "
            "le US condivise non contano; un pattern non si confronta con quelli che lo contengono; "
            "nei due versi = misto, nessun ordine: è un ciclo, un errore.") if it else \
           (f"A before B when some unit of B is more recent than some unit of A by a chain of relations "
            f"(is_after, overlies, cuts, fills, abuts; transitive, at most {d} steps, through units in no "
            "pattern too) and no unit of A is more recent than one of B; "
            "shared units do not count; a pattern is not compared with those that contain it; "
            "both ways = mixed, no order: a cycle, an error.")
    return {"relations": rels, "conflicts": conflicts, "cycles": cycles, "depth": d, "rule": rule}


def unit_cycles(graph: Any, *, limit: int = 20) -> List[List[str]]:
    """The cycles among the units of the patterns' stratigraphy: one cycle per
    strongly connected component of the temporal edges (never all the simple
    cycles: exponential, issue #27), only components that hold a member of a
    pattern; at most ``limit``."""
    try:
        import networkx as nx  # noqa: PLC0415
    except ImportError:  # pragma: no cover
        return []
    fus = [f.node_id for f in FU.functional_units_of(graph)]
    members = set(_units_of(graph, fus))
    if not members:
        return []
    G = nx.DiGraph()
    for later, outs in _temporal_adjacency(graph).items():
        for earlier, _eid in outs:
            G.add_edge(later, earlier)
    out: List[List[str]] = []
    for comp in nx.strongly_connected_components(G):
        if len(comp) < 2 or not (comp & members):
            continue
        try:
            cyc = [u for u, _v in nx.find_cycle(G.subgraph(comp))]
        except nx.NetworkXNoCycle:  # pragma: no cover
            continue
        out.append(cyc)
        if len(out) >= limit:
            break
    return out


def comparison_roles(graph: Any = None) -> List[str]:
    """The roles a client offers for a comparison (``is_comparable_to``
    ``attributes.role``): the suggested values of the connections datamodel,
    then every other word already used in ``graph`` — an OPEN vocabulary that
    grows with the study, never invented here (MICRO-PT8)."""
    # MICRO-PT10: read from the datamodel FILE — the loader's expanded edge
    # carries no `attributes`, so until PT10 this always fell back to the list
    # written here (the three of PT8; support, exposure, boundary were missed)
    from .nodes.base_node import load_json_mapping  # noqa: PLC0415
    try:
        raw = load_json_mapping("s3Dgraphy_connections_datamodel.json")
        spec = raw["edge_types"]["is_comparable_to"]["attributes"]["role"]
        out = list(spec.get("suggested_values") or [])
    except Exception:  # noqa: BLE001 — an older datamodel
        out = ["type", "variety", "variant", "support", "exposure", "boundary"]
    for e in getattr(graph, "edges", None) or []:
        if e.edge_type != "is_comparable_to":
            continue
        r = (getattr(e, "attributes", None) or {}).get("role")
        if isinstance(r, str) and r.strip() and r.strip() not in out:
            out.append(r.strip())
    return out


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


__all__ = ["RELATION_KINDS", "STATUSES", "ORDER", "SAME_TIME", "SUCCESSION", "CONTACT", "COMPARISON",
           "TRANSITIVE_DEPTH", "unit_cycles", "comparison_roles",
           "DERIVED", "DECLARED", "CONSOLIDATED", "CONFLICT", "DECLARED_EDGES",
           "derived_pairs", "derived_order", "declared_relations", "pattern_relations",
           "proposed_life", "proposed_epochs"]
