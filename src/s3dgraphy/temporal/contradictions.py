"""MICRO-WRN1 (E.D., 29 December 2026) · what a study says about time and
cannot be true together, read off the graph as it is.

:mod:`s3dgraphy.temporal.no_cycle` answers before a relation is written; a
file opens with its contradictions and nobody said them. Here they are, as
RECORDS a program can use and a person can read:

* ``time.contemporary_and_ordered`` (error) — two units are contemporary
  through ``bonded_to``, ``equals``, ``has_same_time``, and one comes after the
  other through ``is_after`` or a physical relation that implies it;
* ``time.order_cycle`` (error) — the order alone goes round in a circle;
* ``time.date_outside_first_epoch`` (warning) — a unit whose own date begins
  outside the epoch it is born in (MICRO-PT150 of EMStudio).

One record for a contradiction, with its whole chain, never one for each pair
on it. Which relations count is :func:`no_cycle.relation_kind`, so the
connections datamodel. Nothing is ever corrected: ``cures`` says which edges
can be taken away or changed, and who applies one is a person.

HOW ONE CONTRADICTION IS COUNTED. The relations in time make knots: units that
all reach one another going down the order and across the contemporaries. A
knot of the order alone is an ``order_cycle``. The order relations inside it
are then set aside (the cycle says them, whatever hangs on them is asked again
once it is cured). In each knot the chain said is a shortest closed road; its
relations are put aside and what is left of the knot is asked again, so two
records never share a relation: each one needs a correction of its own.
``others`` counts the order relations of the knot that no record says, because
they lean on a relation already said: once that is corrected, they are true or
they are the next record.
"""

from __future__ import annotations

from collections import deque
from copy import copy
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from .no_cycle import ORDER, SAME, CycleIndex, relation_kind

__all__ = ["CONTEMPORARY_AND_ORDERED", "ORDER_CYCLE", "DATE_OUTSIDE_FIRST_EPOCH",
           "time_contradictions", "units_outside_first_epoch", "time_records"]

CONTEMPORARY_AND_ORDERED = "time.contemporary_and_ordered"
ORDER_CYCLE = "time.order_cycle"
DATE_OUTSIDE_FIRST_EPOCH = "time.date_outside_first_epoch"

#: a step of a chain: (from, to, "order" | "same"), units by position in the
#: index; an order goes from the newer to the older
_Step = Tuple[int, int, str]


def _live(graph: Any) -> Tuple[List[Any], List[Any]]:
    """The nodes and edges that are there: no tombstones, no loose ends."""
    from ..dissemination import is_removed_node
    nodes = [n for n in graph.nodes if not is_removed_node(n)]
    ids = {n.node_id for n in nodes}
    return nodes, [e for e in graph.edges if relation_kind(e.edge_type)
                   and e.edge_source in ids and e.edge_target in ids]


def _knots(ix: CycleIndex) -> List[List[int]]:
    """The members of each contradictory knot, in the order of the nodes."""
    comp, knotted = ix._components()
    found: Dict[int, List[int]] = {}
    for v, c in enumerate(comp):
        if knotted[c]:
            found.setdefault(c, []).append(v)
    return sorted(found.values())


def _shortest(ix: CycleIndex, members: Sequence[int], gone: Set[_Step]) -> List[_Step]:
    """A shortest closed road of the knot with an order on it, without the
    steps ``gone``: it opens with that order. Between two as long, the first in
    the order of the nodes and of their edges. Empty when there is none."""
    inside = set(members)
    best: Optional[List[_Step]] = None
    for n in members:
        for o in dict.fromkeys(w for w, _ in ix.out[n]):
            if o not in inside or (n, o, ORDER) in gone:
                continue
            limit = len(best) - 1 if best else None     # steps the way back may take
            prev: Dict[int, Tuple[int, str]] = {}
            depth = {o: 0}
            q = deque([o])
            while q and n not in depth:
                v = q.popleft()
                if limit is not None and depth[v] + 1 >= limit:
                    break
                for w, rel in ([(w, ORDER) for w, _ in ix.out[v]]
                               + [(w, SAME) for w, _ in ix.same[v]]):
                    if w in inside and w not in depth and (v, w, rel) not in gone:
                        depth[w] = depth[v] + 1
                        prev[w] = (v, rel)
                        q.append(w)
            if n not in depth:
                continue
            back: List[_Step] = []
            x = n
            while x != o:
                p, rel = prev[x]
                back.append((p, x, rel))
                x = p
            best = [(n, o, ORDER)] + back[::-1]
            if len(best) == 2:
                return best
    return best or []


def _said_by(ix: CycleIndex, step: _Step) -> List[Dict[str, Any]]:
    """The edges that say a step: more than one when a fact is written twice."""
    a, b, rel = step
    return [e for w, e in (ix.out if rel == ORDER else ix.same)[a] if w == b]


def _name(graph: Any, nid: str) -> str:
    return str(getattr(graph.find_node_by_id(nid), "name", "") or nid)


def _edge_words(graph: Any, e: Dict[str, Any], lang: str) -> str:
    """``A — Cuts → B``; an inverse (``is_cut_by``) is read from its direct
    relation, the one that has a name in every language."""
    from ..edges.connections_loader import get_connections_datamodel
    from ..tools.datamodel_i18n import edge_label
    et, a, b = e["edge_type"], e["source"], e["target"]
    if relation_kind(et) == (ORDER, False):
        definition = get_connections_datamodel().get_edge_definition(et) or {}
        et, a, b = definition.get("canonical_name") or et, b, a
    return f"{_name(graph, a)} — {edge_label(et, lang) or et} → {_name(graph, b)}"


def _alone(ix: CycleIndex, members: Sequence[int]) -> CycleIndex:
    """One knot by itself: its units and the relations between them."""
    inside = set(members)
    out = CycleIndex([{"id": ix.ids[v]} for v in members])
    for v in members:
        a = out.idx[ix.ids[v]]
        out.out[a] = [(out.idx[ix.ids[w]], e) for w, e in ix.out[v] if w in inside]
        out.same[a] = [(out.idx[ix.ids[w]], e) for w, e in ix.same[v] if w in inside]
    return out


def _without(knot: CycleIndex, a: str, b: str, rel: str,
             instead: Optional[Tuple[str, str, str]] = None) -> CycleIndex:
    """The knot once the step ``a`` ``b`` is gone, and ``instead`` (newer,
    older, "order", or two contemporaries) is there. The knot is not touched."""
    out = copy(knot)
    out.out, out.same = list(knot.out), list(knot.same)
    out._comp = out._knotted = None
    i, j = out.idx[a], out.idx[b]
    if rel == ORDER:
        out.out[i] = [x for x in out.out[i] if x[0] != j]
    else:
        out.same[i] = [x for x in out.same[i] if x[0] != j]
        out.same[j] = [x for x in out.same[j] if x[0] != i]
    if instead:
        n, o = out.idx[instead[0]], out.idx[instead[1]]
        if instead[2] == ORDER:
            out.out[n] = out.out[n] + [(o, {})]
        else:
            out.same[n] = out.same[n] + [(o, {})]
            out.same[o] = out.same[o] + [(n, {})]
    return out


def _cures(graph: Any, ix: CycleIndex, knot: CycleIndex, chain: List[_Step]) -> List[Dict[str, Any]]:
    """What can be done on each step: take its edges away; turn an order the
    other way; say an order as a contemporaneity, or the reverse. A change is
    listed only when it breaks the chain and the datamodel admits it."""
    kind = {ix.ids[s[0]]: getattr(graph.find_node_by_id(ix.ids[s[0]]), "node_type", None) for s in chain}

    def allowed(s: str, t: str, et: str) -> bool:
        return graph.validate_connection(kind[s], kind[t], et)

    def words(said: List[Dict[str, Any]], lang: str) -> str:
        return " + ".join(f"«{_edge_words(graph, e, lang)}»" for e in said)

    out: List[Dict[str, Any]] = []
    for step in chain:
        said = _said_by(ix, step)
        a, b = ix.ids[step[0]], ix.ids[step[1]]
        base = {"edges": [e.get("id") for e in said], "units": [a, b]}
        out.append({"action": "remove", **base, "resolves": _without(knot, a, b, step[2]).knots() == 0,
                    "label": f"Togli {words(said, 'it')}", "label_en": f"Remove {words(said, 'en')}"})
        if step[2] == ORDER:
            new = [(e["target"], e["source"], e["edge_type"]) for e in said]
            then = _without(knot, a, b, ORDER, (b, a, ORDER))
            if all(allowed(*x) for x in new) and not then.same_knot(a, b):
                out.append({"action": "reverse", **base, "resolves": then.knots() == 0,
                            "label": f"Gira {words(said, 'it')}: {_name(graph, b)} viene dopo {_name(graph, a)}",
                            "label_en": f"Reverse {words(said, 'en')}: {_name(graph, b)} comes after {_name(graph, a)}"})
            # a cut that is no cut is taken away or turned; only a plain
            # sequence may be, in truth, a contemporaneity
            options = ([(a, b, "has_same_time")]
                       if all(e["edge_type"] in ("is_after", "is_before") for e in said) else [])
        else:
            options = [(a, b, "is_after"), (b, a, "is_after")]
        for s, t, et in options:
            then = _without(knot, a, b, step[2], (s, t, SAME if et == "has_same_time" else ORDER))
            if not allowed(s, t, et) or then.same_knot(a, b):
                continue
            it, en = (("sono contemporanee", "are contemporary") if et == "has_same_time"
                      else ("viene dopo", "comes after"))
            say = ((f"{_name(graph, s)} e {_name(graph, t)} {it}", f"{_name(graph, s)} and {_name(graph, t)} {en}")
                   if et == "has_same_time" else
                   (f"{_name(graph, s)} {it} {_name(graph, t)}", f"{_name(graph, s)} {en} {_name(graph, t)}"))
            out.append({"action": "change", **base, "edge_type": et, "source": s, "target": t,
                        "resolves": then.knots() == 0,
                        "label": f"Cambia {words(said, 'it')}: {say[0]}",
                        "label_en": f"Change {words(said, 'en')}: {say[1]}"})
    return out


def _sentences(code: str, names: List[str], rels: List[str], others: int) -> Tuple[str, str]:
    """``names``: the units of the chain, the first one again at the end."""
    road = names[0] + "".join((" → " if r == ORDER else " = ") + n for n, r in zip(names[1:], rels))
    if code == ORDER_CYCLE:
        if len(rels) == 1:
            it = f"{names[0]} viene dopo sé stessa: la relazione è sbagliata"
            en = f"{names[0]} comes after itself: the relation is wrong"
        else:
            it = f"La sequenza gira in tondo: {road} (→ viene dopo). Una di queste relazioni è sbagliata"
            en = f"The sequence goes round in a circle: {road} (→ comes after). One of these relations is wrong"
    else:
        first, n_order = names[0], rels.count(ORDER)
        if len(rels) == 2:
            it = f"{first} viene dopo {names[1]}, ma le due sono dette contemporanee. Una delle due relazioni è sbagliata"
            en = f"{first} comes after {names[1]}, but the two are said to be contemporary. One of the two relations is wrong"
        elif n_order == 1:
            chain = " = ".join(reversed(names[1:]))
            it = (f"{first} viene dopo {names[1]}, ma le due sono contemporanee per la catena {chain}. "
                  f"Una di queste relazioni è sbagliata")
            en = (f"{first} comes after {names[1]}, but the two are contemporary through the chain {chain}. "
                  f"One of these relations is wrong")
        elif rels.count(SAME) == 1:
            chain = " → ".join(names[:-1])
            it = (f"{first} e {names[-2]} sono dette contemporanee, ma {first} viene dopo {names[-2]} per la "
                  f"catena {chain}. Una di queste relazioni è sbagliata")
            en = (f"{first} and {names[-2]} are said to be contemporary, but {first} comes after {names[-2]} "
                  f"through the chain {chain}. One of these relations is wrong")
        else:
            it = (f"Legami e sequenza si contraddicono: {road} (→ viene dopo, = contemporanea a). "
                  f"Una di queste relazioni è sbagliata")
            en = (f"Bonds and sequence contradict each other: {road} (→ comes after, = contemporary with). "
                  f"One of these relations is wrong")
    if others:
        it += (f"; nello stesso nodo c'è un'altra relazione di sequenza" if others == 1
               else f"; nello stesso nodo ci sono altre {others} relazioni di sequenza")
        en += (f"; the same knot holds another relation of sequence" if others == 1
               else f"; the same knot holds {others} more relations of sequence")
    return it, en


def _records(graph: Any, ix: CycleIndex, members: Sequence[int], code: str) -> List[Dict[str, Any]]:
    """The contradictions of one knot: closed roads that share no relation."""
    gone: Set[_Step] = set()
    chains: List[List[_Step]] = []
    while True:
        chain = _shortest(ix, members, gone)
        if not chain:
            break
        gone.update(chain)
        gone.update((b, a, r) for a, b, r in chain if r == SAME)
        if [s[2] for s in chain].count(SAME) == 1:
            # the one contemporaneity closes the road: «A → X → B, and A = B»
            i = next(i for i, s in enumerate(chain) if s[2] == SAME)
            chain = chain[i + 1:] + chain[:i + 1]
        chains.append(chain)
    inside = set(members)
    others = sum((v, w, ORDER) not in gone for v in members
                 for w in {w for w, _ in ix.out[v]} if w in inside)
    knot = _alone(ix, members)
    return [_record(graph, ix, knot, code, c, others) for c in chains]


def _record(graph: Any, ix: CycleIndex, knot: CycleIndex, code: str,
            chain: List[_Step], others: int) -> Dict[str, Any]:
    units = [ix.ids[s[0]] for s in chain]
    names = [_name(graph, u) for u in units]
    it, en = _sentences(code, names + names[:1], [s[2] for s in chain], others)
    return {"code": code, "level": "error", "node": units[0], "nodes": units, "names": names,
            "chain": [{"from": ix.ids[a], "to": ix.ids[b], "rel": "after" if r == ORDER else "same",
                       "edges": [dict(e) for e in _said_by(ix, (a, b, r))]} for a, b, r in chain],
            "knot": list(knot.ids), "others": others,
            "message": it, "message_en": en, "cures": _cures(graph, ix, knot, chain)}


def time_contradictions(graph: Any) -> List[Dict[str, Any]]:
    """The contradictions between the relations in time of ``graph``: the
    cycles of the order first, then the contemporaries put in sequence, each
    ``{code, level, node, nodes, names, chain, knot, others, message,
    message_en, cures}``. ``chain``: the closed road, ``{from, to, rel:
    "after" | "same", edges}`` (all the edges that say the step). ``cures``:
    ``{action: "remove" | "reverse" | "change", edges, units, resolves, label,
    label_en}``, a ``change`` with its ``edge_type``, ``source``, ``target``;
    ``resolves`` is False when the knot holds another contradiction. Pure."""
    nodes, edges = _live(graph)
    out: List[Dict[str, Any]] = []
    epochs = {n.node_id for n in nodes if n.node_type == "EpochNode"}
    alone: Dict[str, List[Any]] = {}
    for e in edges:
        if (e.edge_source == e.edge_target and relation_kind(e.edge_type)[0] == ORDER
                and e.edge_source not in epochs and not (e.attributes or {}).get("removed")):
            alone.setdefault(e.edge_source, []).append(e)
    for u, said in alone.items():
        it, en = _sentences(ORDER_CYCLE, [_name(graph, u)] * 2, [ORDER], 0)
        refs = [{"id": e.edge_id, "source": u, "target": u, "edge_type": e.edge_type} for e in said]
        out.append({"code": ORDER_CYCLE, "level": "error", "node": u, "nodes": [u], "names": [_name(graph, u)],
                    "chain": [{"from": u, "to": u, "rel": "after", "edges": refs}], "knot": [u], "others": 0,
                    "message": it, "message_en": en,
                    "cures": [{"action": "remove", "edges": [r["id"] for r in refs], "units": [u, u],
                               "resolves": True,
                               "label": "Togli " + " + ".join(f"«{_edge_words(graph, r, 'it')}»" for r in refs),
                               "label_en": "Remove " + " + ".join(f"«{_edge_words(graph, r, 'en')}»" for r in refs)}]})

    order = CycleIndex(nodes, [e for e in edges if relation_kind(e.edge_type)[0] == ORDER])
    round_ = _knots(order)
    for m in round_:
        out += _records(graph, order, m, ORDER_CYCLE)
    if round_:
        edges = [e for e in edges if relation_kind(e.edge_type)[0] == SAME
                 or not order.same_knot(e.edge_source, e.edge_target)]
    both = CycleIndex(nodes, edges)
    for m in _knots(both):
        out += _records(graph, both, m, CONTEMPORARY_AND_ORDERED)
    return out


def _year(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else str(v)


def units_outside_first_epoch(graph: Any, *, index: Any = None) -> List[Dict[str, Any]]:
    """The units whose OWN date and first epoch do not agree (the rule and the
    cases of EMStudio's MICRO-PT150). The start is outside on either side; an
    end alone only when it comes BEFORE the epoch, since a unit may end in a
    later one. Several first epochs: enough that one holds the start. An epoch
    without dates holds every year. Only the dates written as properties of
    the unit; a BR and an SE are not judged.

    ``{code, level, node, nodes, names, property, year, quale, epoch, lo, hi,
    holding, message, message_en, cures}``: ``holding`` are the epochs that
    hold the year, the narrowest first; ``cures`` ``{action: "change_epoch",
    epoch}`` for each, and ``{action: "change_date", property}``."""
    from ..dissemination import is_removed_node
    from ..resolvers.builtin_rules import _dated_property
    from ..resolvers.provenance import _ix
    from ..unit_life import FIRST, _bears_life, _birth_of, _starts_ends
    ix = _ix(graph, index)
    starts, ends = _starts_ends(graph, ix)
    inf = float("inf")

    def before(e: str, y: float) -> bool:
        return y < starts.get(e, -inf)

    def holds(e: str, y: float) -> bool:
        return not before(e, y) and y <= ends.get(e, inf)

    dated = [e for e in ix.nodes if ix.is_epoch(e) and (e in starts or e in ends)
             and not is_removed_node(ix.node(e))]
    out: List[Dict[str, Any]] = []
    for nid, node in ix.nodes.items():
        if not _bears_life(node) or is_removed_node(node):
            continue
        epoch = _birth_of(ix, nid, starts)
        if epoch is None:
            continue
        quale = "absolute_time_start"
        found = _dated_property(graph, ix.out.get(nid, ()), nid, quale)
        if found is None:
            quale = "absolute_time_end"
            found = _dated_property(graph, ix.out.get(nid, ()), nid, quale)
        if found is None:
            continue
        y, prop = found
        firsts = [t for t in ix.targets(nid, FIRST) if ix.is_epoch(t)]
        begins = quale == "absolute_time_start"
        if any(holds(e, y) for e in firsts) if begins else not all(before(e, y) for e in firsts):
            continue
        holding = sorted((e for e in dated if holds(e, y)),
                         key=lambda e: ends.get(e, inf) - starts.get(e, -inf))
        name, ename, ys = _name(graph, nid), _name(graph, epoch), _year(y)
        lo, hi = starts.get(epoch), ends.get(epoch)
        span = f"{'…' if lo is None else _year(lo)}–{'…' if hi is None else _year(hi)}"
        it, en = ((f"{name} comincia nel {ys}, fuori da", f"{name} begins in {ys}, outside") if begins
                  else (f"{name} finisce nel {ys}, prima di", f"{name} ends in {ys}, before"))
        out.append({
            "code": DATE_OUTSIDE_FIRST_EPOCH, "level": "warning", "node": nid,
            "nodes": [nid, epoch], "names": [name, ename], "property": prop.node_id, "year": y,
            "quale": quale, "epoch": epoch, "lo": lo, "hi": hi, "holding": holding,
            "message": f"{it} {ename} ({span}), la sua prima epoca: cambia l'epoca o la data",
            "message_en": f"{en} {ename} ({span}), its first epoch: change the epoch or the date",
            "cures": [{"action": "change_epoch", "epoch": e, "label": f"Cambia l'epoca: {_name(graph, e)}",
                       "label_en": f"Change the epoch: {_name(graph, e)}"} for e in holding]
                     + [{"action": "change_date", "property": prop.node_id,
                         "label": f"Un'altra data al posto di {ys}", "label_en": f"Another date instead of {ys}"}]})
    return out


def time_records(graph: Any) -> List[Dict[str, Any]]:
    """Everything of this module, the errors first."""
    return time_contradictions(graph) + units_outside_first_epoch(graph)
