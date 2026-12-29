"""The life of a unit, read from its continuity (MICRO-A-PROPRIO-EREDITATO,
E.D. 14 Nov 2026).

The rule of the Extended Matrix, said once here for every client:

* a **real** unit — the ``family`` the node datamodel declares for its subtype
  (``stratigraphic_nodes › StratigraphicNode › subtypes › <type> › family``:
  US, SF, RSF, serSU, serUSD, USD, TSU, UL, USN, USNt; ``classification.is_real``,
  MICRO-C-CORREZIONI-ED) — lives from the epoch it is born in until a **continuity** (BR) closes it; with
  no continuity it is **«still existing»** — never «unknown»;
* every other unit (the virtual family: USVs, USVn, VSF and their series) lives in its
  epoch and is **extended** by a continuity up to the continuity's epoch (the
  importer's own rule since 2026-07, ``transforms.materialize_continuity``).

So the epochs of a unit are COMPUTED, not ticked: a new phase between its birth
and its end is inherited without touching the unit. The ``survive_in_epoch``
written by hand on a unit are then either **redundant** (the rule already
implies them — «Pulisci» can take them away) or **contradicting** (the rule
does not reach there: a warning to read, never cleaned by itself).

A continuity can be **dated** (its own ``absolute_time_end`` — or
``absolute_time_start`` — PropertyNode, through the resolver); undated it says
«fine nell'epoca X, data non indicata».

**The limit of an epoch is not an end** (E.D., MICRO-C-CORREZIONI-ED): when a
unit «ends» because the epoch it lives in ends — a virtual unit, a unit closed
by an undated continuity — the year is the LIMIT OF THE EPOCH, not the end of
the unit: ``end_kind == "epoch_limit"`` and ``end_limit_of`` the epoch, said
«vive nell'epoca II A.D. (limite dell'epoca: 199)». ``end_kind == "dated"``
only when an end is really dated (a dated continuity, or the date of the cut
it is one act with).

**A unit still existing reaches today** (E.D., MICRO-LG3, 22 Nov 2026: «il
frammento in situ è la stessa US dall'antichità a oggi»): its end is OPEN —
``end_value`` None, ``end_kind == "open"`` — never the limit of the latest
epoch the graph happens to hold (until LG3 it was: the Porta Nord walls
«ended» with the 2015 campaign). Only an action that takes the unit away
closes it, and the EM language says that with a continuity (BR): a cut that
takes away only a part leaves no BR (node datamodel, BR). An undated BR that
is ONE ACT with the cut that removes the unit — the BR and the negative unit
linked by any edge, and the negative unit ``cuts`` the unit — takes the
date of the cut (its own ``absolute_time_start``, else the start of its first
epoch): :func:`removal_cut_of`.

**Survival is not birth** (MICRO-LG3): a REAL unit with no birth epoch is
not born in the epochs it ``survive_in_epoch`` — it was alive then (observed
in a campaign, say). Those epochs are its only word, neither redundant nor
contradicting; :meth:`Graph.chronology` reads them as WINDOWS of life.

**The newer unit behaves as the continuity node of the older** (E.D., MICRO-COL6,
28 Dec 2026: «fino a che non subentra la nuova, quella precedente c'è, e quando
c'è la nuova l'altra sparisce»): of two STRATIGRAPHIC units ``B changed_from A``
(or ``A changed_to B``) — the same matter, moved — A lives until B begins
(``status`` ``moved``, ``end_kind`` ``successor``, ``end_origin`` B). A rule
computed here, never a BR written. A is in every epoch before the one B is born
in, and not in that one; born both in ONE epoch, A keeps it and ends at the year
of B, if B has a date of its own (``moved_undated`` otherwise: the limit of the
epoch). A virtual unit is extended the same way, up to B. Of several units
changed from one A, the first that takes over closes it. A BR on A before B
stands (taken away, then put back: between the two A is not there); a BR after
the beginning of B contradicts, B wins and ``warnings`` says so. The rule is not
applied along a cycle, nor on an arc drawn the other way
(:func:`s3dgraphy.functional_units.changed_from_reversed`), nor when B has no
date and no dated epoch (``warnings``).

**A dated stratigraphic event dates the passage** (E.D., MICRO-COL7, 28 Dec
2026): with ``N is_after SE is_after O`` and readable dates on the SE — its own
``absolute_time_start`` / ``absolute_time_end``, one alone counts for both — the
life of O ends when the event begins and N is born when it ends; between the two
O is no longer whole and N is not there yet (:func:`unit_state`: «in corso:
<nome dell'SE>»). An event ABOVE a unit does not destroy it (an earthquake is
above many units that stand): O ends with it only when the graph already says
that O ends — ``N changed_from O`` (the same matter: the arc says WHAT, the
event says WHEN, and its date wins), or a BR of O linked to that SE by any edge.
In every other case the event is only a terminus. ``end_kind`` ``event``,
``end_origin`` the SE, ``end_event`` / ``start_event``. A date of the event
that contradicts the epoch or the date O begins in, the epoch N is born in or
the epoch of the BR is set aside with a warning (``event_outside_epoch``):
nothing is corrected. An SE without dates changes nothing. The SE itself has no
life: it is not a unit.

**The unit the event closes is there until the event** (E.D., MICRO-COL10, 28
Dec 2026, 13:53): with a dated SE that is used, O lives in every epoch that
begins BEFORE the event does — so also in the one the event falls in, though N
is born there: a ceiling destroyed in 410 is seen in the epoch 300–600. An
event that begins exactly with an epoch leaves O out of that epoch. The same by
``changed_from`` and by a BR linked to the SE. Computed: no edge is written.

**An epoch without dates** (E.D., MICRO-COL12, 28 Dec 2026, 17:04): the rule
cannot reach it, so a ``survive_in_epoch`` written towards it is the only word
there is, and it holds: the epoch is one the unit lives in, last in the list
(where it falls is not known), and the survival is neither contradicting nor
redundant — «Pulisci» leaves it. Unless the order of the epochs denies it
(:func:`_denied`): the unit ended in the epoch it was born in, the epoch is the
one the newer unit is born in, or the bounds the epoch does have — an end, the
dates of its mother — put it before the birth or after the end. Where the order
is not known, what is written holds. No date is made up; between epochs with
dates nothing changes.

The epochs are ordered by their start (the swimlane getters of the resolver); an epoch
belongs to the life when it begins between the birth and the end epoch; a
mother epoch (``has_sub_epoch``) belongs to it when one of its daughters does.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .classification import is_real as _family_is_real
from .resolvers.provenance import EdgeIndex, _ix

FIRST = "has_first_epoch"
SURVIVE = "survive_in_epoch"
SUB = "has_sub_epoch"
CHANGED_FROM = "changed_from"
CHANGED_TO = "changed_to"

#: the statuses of a unit closed by the one that takes its place (MICRO-COL6)
MOVED = ("moved", "moved_undated")


def _starts_ends(graph, ix: EdgeIndex):
    """Each epoch's start and end as the resolver reads them (a PropertyNode
    on the epoch wins over its header: ``builtin_rules._epoch_start`` /
    ``_epoch_end``) — the same values the swimlane level gives."""
    cached = getattr(ix, "_epoch_bounds", None)
    if cached is not None:
        return cached
    from .resolvers.builtin_rules import _epoch_end, _epoch_start
    starts, ends = {}, {}
    for nid, n in ix.nodes.items():
        if getattr(n, "node_type", "") != "EpochNode":
            continue
        for fn, store in ((_epoch_start, starts), (_epoch_end, ends)):
            v = fn(graph, n)
            if v is not None:
                store[nid] = float(v)
    ix._epoch_bounds = (starts, ends)
    return starts, ends


def _undated_bounds(graph, epoch: str, ix: EdgeIndex):
    """``(earliest start, latest end)`` of an epoch without a start, as far as
    the graph says: its own end, the dates of its mother (``has_sub_epoch``).
    None where nothing says it."""
    cached = getattr(ix, "_epoch_intervals", None)
    if cached is None:
        cached = ix._epoch_intervals = graph.epoch_intervals()
    iv = cached.get(epoch) or {}
    return tuple(None if iv.get(k) is None else float(iv[k]) for k in ("start", "end"))


def continuities_of(graph, unit_id: str, *, index: Optional[EdgeIndex] = None) -> List[str]:
    """The continuity nodes (BR) that close ``unit_id``: any edge from a BR to
    it (the importer's rule)."""
    ix = _ix(graph, index)
    return list(dict.fromkeys(e.edge_source for e in ix.inn.get(unit_id, ())
                              if ix.nt(e.edge_source) == "BR"))


def _continuity_date(graph, br_id: str, ix: EdgeIndex):
    from .resolvers.builtin_rules import _node_temporal_property
    node = ix.node(br_id)
    for pt in ("absolute_time_end", "absolute_time_start"):
        v = _node_temporal_property(graph, node, pt)
        if v is not None:
            return v
    return None


def _unit_start(graph, nid: str, ix: EdgeIndex):
    """A unit's own start: its ``absolute_time_start``, else the start of its
    earliest dated first epoch (no propagation: the act's own date)."""
    from .resolvers.builtin_rules import _node_temporal_property
    v = _node_temporal_property(graph, ix.node(nid), "absolute_time_start")
    if v is not None:
        return float(v)
    starts, _ends = _starts_ends(graph, ix)
    vals = [starts[t] for t in ix.targets(nid, FIRST) if t in starts]
    return min(vals) if vals else None


def removal_cut_of(graph, unit_id: str, br_id: str, *, index: Optional[EdgeIndex] = None):
    """The cut that is ONE ACT with the continuity ``br_id`` closing
    ``unit_id`` (node datamodel, BR: «when a cut takes the whole unit away,
    the BR and the USN are one act: the BR takes the date of the cut»): a
    unit that ``cuts`` ``unit_id`` and is linked to the BR by any edge
    (an excavation trench included). ``(cut_id, date)`` or None; the date may
    be None when the cut is undated (MICRO-LG3)."""
    ix = _ix(graph, index)
    cutters = [e.edge_source for e in ix.inn.get(unit_id, ()) if e.edge_type == "cuts"]
    cutters += [e.edge_target for e in ix.out.get(unit_id, ()) if e.edge_type == "is_cut_by"]
    linked = ({e.edge_target for e in ix.out.get(br_id, ())}
              | {e.edge_source for e in ix.inn.get(br_id, ())})
    for c in dict.fromkeys(cutters):
        if c in linked:
            return c, _unit_start(graph, c, ix)
    return None


# ── MICRO-COL6 · the newer unit closes the older ────────────────────────────

def _bears_life(node) -> bool:
    from .nodes.stratigraphic_node import StratigraphicNode
    return isinstance(node, StratigraphicNode) and getattr(node, "node_type", "") not in ("BR", "SE")


def moves(graph, *, index: Optional[EdgeIndex] = None) -> Dict[str, Dict[str, str]]:
    """``{older unit: {newer unit: edge_type}}`` — the ``changed_from`` /
    ``changed_to`` between two stratigraphic units along which the newer closes
    the older. Left out: an arc of a cycle, and an arc drawn the other way (the
    newer born before the older: ``changed_from_reversed`` proposes to turn
    it). Read once per index."""
    ix = _ix(graph, index)
    cached = getattr(ix, "_moves", None)
    if cached is not None:
        return cached
    arcs = []
    for edges in ix.out.values():
        for e in edges:
            if e.edge_type == CHANGED_FROM:
                new, old = e.edge_source, e.edge_target
            elif e.edge_type == CHANGED_TO:
                new, old = e.edge_target, e.edge_source
            else:
                continue
            if _bears_life(ix.node(new)) and _bears_life(ix.node(old)):
                arcs.append((new, old, e))
    out: Dict[str, Dict[str, str]] = {}
    if arcs:
        from .functional_units import changed_from_reversed
        turned = {r["edge_id"] for r in changed_from_reversed(graph)}
        older: Dict[str, List[str]] = {}
        for new, old, _e in arcs:
            older.setdefault(new, []).append(old)

        def reaches(start: str, goal: str) -> bool:
            seen, todo = set(), [start]
            while todo:
                cur = todo.pop()
                if cur == goal:
                    return True
                if cur not in seen:
                    seen.add(cur)
                    todo += older.get(cur, [])
            return False

        for new, old, e in arcs:
            if e.edge_id not in turned and not reaches(old, new):
                out.setdefault(old, {}).setdefault(new, e.edge_type)
    ix._moves = out
    return out


# ── MICRO-COL7 · the stratigraphic event dates the passage ──────────────────

EVENT = "SE"


def event_dates(graph, event_id: str, *, index: Optional[EdgeIndex] = None):
    """``(start, end)`` of a stratigraphic event as written ON it (its
    ``absolute_time_start`` / ``absolute_time_end`` properties, never its
    epoch): one date alone counts for both. ``(None, None)`` when it has none,
    or when it ends before it begins."""
    from .resolvers.builtin_rules import _node_temporal_property
    ix = _ix(graph, index)
    cache = ix.__dict__.setdefault("_event_dates", {})
    if event_id not in cache:
        s, e = (_node_temporal_property(graph, ix.node(event_id), f"absolute_time_{side}")
                for side in ("start", "end"))
        s, e = s if s is not None else e, e if e is not None else s
        cache[event_id] = (None, None) if s is None or s > e else (float(s), float(e))
    return cache[event_id]


def _sequence(ix: EdgeIndex):
    """``(below, above)`` of every event: what it ``is_after``, and what
    ``is_after`` it (``is_before`` read the other way)."""
    cached = getattr(ix, "_event_sequence", None)
    if cached is not None:
        return cached
    below: Dict[str, List[str]] = {}
    above: Dict[str, List[str]] = {}
    for edges in ix.out.values():
        for e in edges:
            if e.edge_type == "is_after":
                new, old = e.edge_source, e.edge_target
            elif e.edge_type == "is_before":
                new, old = e.edge_target, e.edge_source
            else:
                continue
            if ix.nt(new) == EVENT and old not in below.setdefault(new, []):
                below[new].append(old)
            if ix.nt(old) == EVENT and new not in above.setdefault(old, []):
                above[old].append(new)
    ix._event_sequence = (below, above)
    return ix._event_sequence


def passages(graph, *, index: Optional[EdgeIndex] = None) -> List[Dict[str, str]]:
    """``[{event, older, newer}]`` — every event that PRODUCES a unit out of
    another, dated or not: ``newer is_after event is_after older`` and
    ``newer changed_from older``. What the RDF says as A4 + AP7 is read here."""
    ix = _ix(graph, index)
    cached = getattr(ix, "_passages", None)
    if cached is not None:
        return cached
    below, above = _sequence(ix)
    out = []
    if below and above:
        for old, newer in moves(graph, index=ix).items():
            for new in newer:
                out += [{"event": se, "older": old, "newer": new} for se in below
                        if old in below[se] and new in above.get(se, ())]
    ix._passages = out
    return out


def _event_label(ix: EdgeIndex, se: str, start: float, end: float) -> Dict[str, Any]:
    name = _label(ix, se)
    return {"id": se, "name": name, "start": start, "end": end,
            "label": f"in corso: {name}", "label_en": f"in progress: {name}"}


def _event_warning(ix, unit_id, se, rule, it, en) -> Dict[str, str]:
    return {"rule": rule, "unit": unit_id, "other": se, "message": it, "message_en": en}


def _begins(graph, nid: str, ix: EdgeIndex) -> Optional[float]:
    """The year a unit begins with a date of its own: written on it, else the
    end of the event that produced it."""
    own = _own_start(graph, nid, ix)
    if own is not None:
        return own
    born = birth_event(graph, nid, index=ix)
    return born["end"] if born else None


def _undated_or_wrong(graph, ix, unit_id, se):
    """The warning of an event that ends before it begins, or None."""
    from .resolvers.builtin_rules import _node_temporal_property
    s, e = (_node_temporal_property(graph, ix.node(se), f"absolute_time_{side}")
            for side in ("start", "end"))
    if s is None or e is None or s <= e:
        return None
    n = _label(ix, se)
    return _event_warning(ix, unit_id, se, "event_ends_before_it_begins",
                          f"{n} finisce ({e:g}) prima di cominciare ({s:g}): le sue date non si usano",
                          f"'{n}' ends ({e:g}) before it begins ({s:g}): its dates are not used")


def _passage(graph, old: str, new: str, ix: EdgeIndex):
    """``({start, end, first, last, events} | None, warnings)`` — the dated events
    between ``old`` and ``new`` (``new changed_from old``): the older ends at the
    earliest beginning, the newer is born at the latest end."""
    cache = ix.__dict__.setdefault("_passage_memo", {})
    if (old, new) in cache:
        return cache[(old, new)]
    starts, ends = _starts_ends(graph, ix)
    kept, warnings = [], []
    for p in passages(graph, index=ix):
        if (p["older"], p["newer"]) != (old, new):
            continue
        se = p["event"]
        s, e = event_dates(graph, se, index=ix)
        if s is None:
            wrong = _undated_or_wrong(graph, ix, old, se)
            warnings += [wrong] if wrong else []
            continue
        n, a, b = _label(ix, se), _label(ix, old), _label(ix, new)
        begin = _begins(graph, old, ix)
        if begin is None:
            begin = starts.get(_birth_of(ix, old, starts))
        if begin is not None and s < begin:
            warnings.append(_event_warning(
                ix, old, se, "event_outside_epoch",
                f"{n} comincia ({s:g}) prima di {a} ({begin:g}): la sua data non chiude {a}",
                f"'{n}' begins ({s:g}) before '{a}' ({begin:g}): its date does not close '{a}'"))
            continue
        born = _birth_of(ix, new, starts)
        lo, hi = starts.get(born), ends.get(born)
        if (lo is not None and e < lo) or (hi is not None and e > hi):
            ep = _label(ix, born)
            warnings.append(_event_warning(
                ix, old, se, "event_outside_epoch",
                f"{n} finisce ({e:g}) fuori dall'epoca {ep}, in cui nasce {b}: la sua data non si usa",
                f"'{n}' ends ({e:g}) outside the epoch '{ep}' in which '{b}' is born: its date is not used"))
            continue
        kept.append((s, e, se))
    rec = None
    if kept:
        s, _e, first = min(kept)
        e, last = max((e, se) for _s, e, se in kept)
        rec = {"start": s, "end": e, "first": first, "last": last, "events": sorted(kept)}
        own = _own_start(graph, new, ix)
        if own is not None and own != e:
            n, b = _label(ix, last), _label(ix, new)
            warnings.append(_event_warning(
                ix, old, last, "event_and_own_start",
                f"{b} dichiara di cominciare nel {own:g}, ma {n} finisce nel {e:g}",
                f"'{b}' declares it begins in {own:g}, but '{n}' ends in {e:g}"))
    cache[(old, new)] = rec, warnings
    return cache[(old, new)]


def birth_event(graph, unit_id: str, *, index: Optional[EdgeIndex] = None) -> Optional[Dict[str, Any]]:
    """The dated event that produced ``unit_id`` (the last to end, when
    several did): ``{id, name, start, end, older, label, label_en}``, else None."""
    ix = _ix(graph, index)
    olders = dict.fromkeys(p["older"] for p in passages(graph, index=ix) if p["newer"] == unit_id)
    found = [(rec["end"], rec["last"], old) for old in olders
             for rec in [_passage(graph, old, unit_id, ix)[0]] if rec]
    if not found:
        return None
    end, se, old = max(found)
    return {**_event_label(ix, se, *event_dates(graph, se, index=ix)), "older": old}


def _continuity_event(graph, unit_id: str, br: str, ix: EdgeIndex):
    """``((event, start, end) | None, warnings)`` — the dated event a
    continuity (BR) of ``unit_id`` is linked to by any edge: the unit ends when
    it begins. Not an event the unit itself is above."""
    linked = dict.fromkeys([e.edge_target for e in ix.out.get(br, ())]
                           + [e.edge_source for e in ix.inn.get(br, ())])
    below, above = _sequence(ix)
    starts, ends = _starts_ends(graph, ix)
    kept, warnings = [], []
    for se in linked:
        if ix.nt(se) != EVENT or unit_id in above.get(se, ()):
            continue
        s, e = event_dates(graph, se, index=ix)
        if s is None:
            wrong = _undated_or_wrong(graph, ix, unit_id, se)
            warnings += [wrong] if wrong else []
            continue
        n, a = _label(ix, se), _label(ix, unit_id)
        begin = _begins(graph, unit_id, ix)
        if begin is None:
            begin = starts.get(_birth_of(ix, unit_id, starts))
        if begin is not None and s < begin:
            warnings.append(_event_warning(
                ix, unit_id, se, "event_outside_epoch",
                f"{n} comincia ({s:g}) prima di {a} ({begin:g}): la sua data non chiude {a}",
                f"'{n}' begins ({s:g}) before '{a}' ({begin:g}): its date does not close '{a}'"))
            continue
        eps = [t for t in ix.targets(br, FIRST) if ix.is_epoch(t) and t in starts]
        if eps and not any(starts[t] <= s and (ends.get(t) is None or s <= ends[t]) for t in eps):
            ep = _label(ix, max(eps, key=lambda t: starts[t]))
            warnings.append(_event_warning(
                ix, unit_id, se, "event_outside_epoch",
                f"{n} comincia ({s:g}) fuori dall'epoca {ep} del continuity di {a}: la sua data non si usa",
                f"'{n}' begins ({s:g}) outside the epoch '{ep}' of the continuity of '{a}': "
                f"its date is not used"))
            continue
        kept.append((s, se, e))
    if not kept:
        return None, warnings
    s, se, e = min(kept)
    own = _continuity_date(graph, br, ix)
    if own is not None:
        if float(own) != s:
            n, a = _label(ix, se), _label(ix, unit_id)
            warnings.append(_event_warning(
                ix, unit_id, se, "event_and_continuity",
                f"il continuity di {a} è datato {float(own):g}, ma {n} comincia nel {s:g}: vale il continuity",
                f"the continuity of '{a}' is dated {float(own):g}, but '{n}' begins in {s:g}: "
                f"the continuity is kept"))
        return None, warnings
    return (se, s, e), warnings


def closed_units(graph, *, index: Optional[EdgeIndex] = None) -> List[str]:
    """The units whose end is read from more than their own continuity: those
    another ``changed_from`` and those with a BR linked to an event. Where the
    warnings of the two rules are."""
    ix = _ix(graph, index)
    out = dict.fromkeys(moves(graph, index=ix))
    for nid in ix.nodes:
        if ix.nt(nid) != "BR":
            continue
        ends_ = ix.out.get(nid, ())
        if any(ix.nt(o) == EVENT for o in [e.edge_target for e in ends_]
               + [e.edge_source for e in ix.inn.get(nid, ())]):
            out.update(dict.fromkeys(e.edge_target for e in ends_ if _bears_life(ix.node(e.edge_target))))
    return list(out)


def _birth_of(ix: EdgeIndex, nid: str, starts) -> Optional[str]:
    firsts = [t for t in ix.targets(nid, FIRST) if ix.is_epoch(t)]
    return min(firsts, key=lambda e: starts.get(e, float("inf"))) if firsts else None


def _own_start(graph, nid: str, ix: EdgeIndex) -> Optional[float]:
    from .resolvers.builtin_rules import _node_temporal_property
    v = _node_temporal_property(graph, ix.node(nid), "absolute_time_start")
    return None if v is None else float(v)


def _label(ix: EdgeIndex, nid: str) -> str:
    return str(getattr(ix.node(nid), "name", "") or nid)


def _successor(graph, unit_id: str, ix: EdgeIndex):
    """``(successor | None, warnings)`` — the unit that takes the place of
    ``unit_id``, the first when several do: ``{unit, relation, own (its own
    start), epoch (its birth), epoch_start, value (the year the older ends),
    limit_of (the epoch the value is the limit of), together (born in one
    epoch), dated}``. ``dated`` False:
    the two are born in one epoch and nothing says when in it."""
    newer = moves(graph, index=ix).get(unit_id)
    if not newer:
        return None, []
    starts, ends = _starts_ends(graph, ix)
    birth = _birth_of(ix, unit_id, starts)
    b0, a_own = starts.get(birth), _begins(graph, unit_id, ix)
    a_start = a_own if a_own is not None else b0
    a_name = _label(ix, unit_id)
    found, warnings = [], []
    for new, relation in newer.items():
        event, said = _passage(graph, unit_id, new, ix)      # MICRO-COL7
        warnings += said
        own, epoch = _begins(graph, new, ix), _birth_of(ix, new, starts)
        if event is not None:
            own = event["start"]
        es = starts.get(epoch)
        name = _label(ix, new)
        together = epoch is not None and (epoch == birth or (es is not None and es == b0))
        if own is None and es is None and not together:
            warnings.append({
                "rule": "changed_from_undated", "unit": unit_id, "other": new,
                "message": f"{name} sposta {a_name}, ma non ha né una data né un'epoca datata: "
                           f"non si sa quando la chiude",
                "message_en": f"'{name}' changed from '{a_name}' but has neither a date nor a dated "
                              f"epoch: when it closes '{a_name}' is not known"})
            continue
        if own is not None and a_start is not None and own < a_start:
            warnings.append({
                "rule": "changed_from_too_early", "unit": unit_id, "other": new,
                "message": f"{name} sposta {a_name}, ma comincia prima ({own:g}) di {a_name} "
                           f"({a_start:g}): la regola non si applica",
                "message_en": f"'{name}' changed from '{a_name}' but starts at {own:g}, before it "
                              f"({a_start:g}): the older unit is not closed"})
            continue
        rec = {"unit": new, "relation": relation, "own": own, "epoch": epoch, "epoch_start": es,
               "together": together, "event": event}
        if own is not None:
            rec.update(value=own, limit_of=None, dated=True)
        elif together or (a_own is not None and es <= a_own):
            # somewhere in that epoch: its beginning is not the year of B
            v = ends.get(epoch)
            rec.update(value=v, limit_of=epoch if v is not None else None, dated=False)
        else:
            rec.update(value=es, limit_of=epoch, dated=True)
        found.append(rec)
    if not found:
        return None, warnings
    first = min(found, key=lambda r: (r["value"] if r["value"] is not None else float("inf"),
                                      r["own"] is None, r["unit"]))
    return first, warnings


def _before_successor(epoch: str, succ: Dict[str, Any], starts, ends) -> bool:
    """Is an epoch before the one the successor is born in? (Where a unit an
    event closes LIVES is :func:`_lives_in`.) By its epoch; with
    no dated epoch by its year (the epoch that holds the year is its own).
    None is, when the two are born in one epoch."""
    if succ["together"]:
        return False
    s = starts.get(epoch)
    if s is None:
        return epoch != succ["epoch"]
    if succ["epoch_start"] is not None:
        return s < succ["epoch_start"] and (succ["event"] is None or s < succ["own"])
    if succ["own"] is None:
        return False
    e = ends.get(epoch)
    return s < succ["own"] and (e is None or e <= succ["own"])


def _until_event(graph, unit_id: str, start: float, ix: EdgeIndex) -> float:
    """The year up to which a unit closed by a dated event is there: the
    beginning of the event, or the end written on the unit when it is earlier
    (the unit does not end with the event then: MICRO-COL10)."""
    from .resolvers.builtin_rules import _node_temporal_property
    own = _node_temporal_property(graph, ix.node(unit_id), "absolute_time_end")
    return start if own is None else min(start, float(own))


def _lives_in(epoch: str, succ: Dict[str, Any], until: Optional[float], starts, ends) -> bool:
    """Does the older unit live in ``epoch``, its birth apart? In the epochs
    before the one the successor is born in and, when a dated event closes it,
    in every epoch that begins before the event does (``until``, MICRO-COL10)."""
    return (_before_successor(epoch, succ, starts, ends)
            or (until is not None and epoch in starts and starts[epoch] < until))


def _denied(graph, unit_id: str, epoch: str, birth: Optional[str], succ: Optional[Dict[str, Any]],
            until: Optional[float], end_epoch: Optional[str], end: Optional[float],
            ix: EdgeIndex) -> bool:
    """Does the order of the epochs deny a survival written towards ``epoch``,
    which has no dates (MICRO-COL12)? Only what is known denies: with no bound
    of the epoch and no closure in the birth epoch, it does not."""
    starts, ends = _starts_ends(graph, ix)
    low, high = _undated_bounds(graph, epoch, ix)
    b0 = starts.get(birth)
    if b0 is not None and high is not None and high <= b0:
        return True                       # over before the unit is born
    if succ is not None:
        if epoch == succ["epoch"] and until is not None and not succ["together"]:
            return False                  # the event falls in it: before it, the unit may be there
        known = starts if low is None else {**starts, epoch: low}
        return not _lives_in(epoch, succ, until, known, ends)
    if any(_birth_of(ix, new, starts) == epoch for new in moves(graph, index=ix).get(unit_id, ())):
        return True                       # there the newer unit is in its place
    if end_epoch is not None and end_epoch == birth:
        return True                       # closed in the epoch it is born in
    top = starts.get(end_epoch)
    return low is not None and ((end is not None and low >= end)
                                or (until is None and top is not None and low > top))


def _continuity_side(graph, unit_id: str, br: str, succ: Dict[str, Any], ix: EdgeIndex) -> str:
    """Where a continuity of the older unit falls against the beginning of the
    newer: ``before`` (it stands), ``after`` (it contradicts), ``same`` (one
    act, or nothing says which comes first: the newer unit closes)."""
    starts, ends = _starts_ends(graph, ix)
    es = succ["epoch_start"]
    date = _continuity_date(graph, br, ix)
    if date is None:
        event = _continuity_event(graph, unit_id, br, ix)[0]
        if event is not None and succ["event"] and event[0] == succ["event"]["first"]:
            return "same"                 # one act: the event both are linked to
        cut = removal_cut_of(graph, unit_id, br, index=ix) if event is None else None
        date = event[1] if event else cut[1] if cut else None
    if date is not None:
        date = float(date)
        if succ["own"] is not None:
            return "before" if date < succ["own"] else "after" if date > succ["own"] else "same"
        if es is None or date < es:
            return "same" if es is None else "before"
        # the newer is born somewhere in its epoch: a date inside it does not
        # contradict, and it says more than the epoch does
        e = ends.get(succ["epoch"])
        return "before" if e is None or date <= e else "after"
    eps = [t for t in ix.targets(br, FIRST) if ix.is_epoch(t) and t in starts]
    if not eps:
        return "same"
    ep = max(eps, key=lambda t: starts[t])
    if _before_successor(ep, succ, starts, ends):
        return "before"
    ref = es if es is not None else succ["own"]
    return "after" if ref is not None and starts[ep] > ref else "same"


def _closing_year(graph, unit_id: str, br: str, event, ix: EdgeIndex) -> Optional[float]:
    """The year a continuity closes a unit in: its date, its event's, its cut's."""
    date = _continuity_date(graph, br, ix)
    if date is None and event is not None:
        date = event[1]
    if date is None:
        cut = removal_cut_of(graph, unit_id, br, index=ix)
        date = cut[1] if cut else None
    return None if date is None else float(date)


def closed_by(graph, unit_id: str, *, index: Optional[EdgeIndex] = None) -> Optional[str]:
    """What closes the life of a unit: its continuity (BR), or the unit that
    takes its place (``changed_from``); None for a unit nothing closes."""
    life = unit_life(graph, unit_id, index=index)
    if life["status"] in MOVED:
        return life["successor"]
    return next(iter(continuities_of(graph, unit_id, index=index)), None)


def is_real(node) -> bool:
    """The family of the datamodel, not a list written here (BR and SE have
    none: not real)."""
    return _family_is_real(str(getattr(node, "node_type", "") or ""))


def unit_life(graph, unit_id: str, *, index: Optional[EdgeIndex] = None) -> Dict[str, Any]:
    """The computed life of a unit:

    ``{unit, real, birth, end_epoch, continuity, status, epochs, why,
    declared, redundant, contradicting, end_value, end_origin, end_chain,
    end_dated, successor, warnings}``.

    ``status``: ``still_existing`` (real, no continuity), ``ended`` (a dated
    continuity), ``ended_undated`` (a continuity without a date: «fine
    nell'epoca X, data non indicata»), ``birth_only`` (not real, no
    continuity), ``undated`` (no birth epoch), ``moved`` / ``moved_undated``
    (closed by the unit that ``changed_from`` it, ``successor``: MICRO-COL6).
    ``epochs`` the epochs of the
    life, oldest first, mothers included. ``declared`` the ``survive_in_epoch``
    written on the unit; ``redundant`` those the rule implies; ``contradicting``
    those it does not reach (towards an epoch without dates: only those the
    order denies, MICRO-COL12). ``end_value`` the year the life ends, for the
    resolver (the continuity's date — or the date of the cut it is one act
    with —, else the end of its epoch; None for a unit still existing: its
    end is OPEN, it reaches today). ``end_kind`` ``dated`` (a dated
    continuity or cut), ``epoch_limit`` (the value is the limit of the epoch
    ``end_limit_of``, not an end of the unit), ``open`` (still existing) or
    ``successor`` (the beginning of the unit that takes its place;
    ``end_limit_of`` is then the epoch whose START gives the year, None when the
    successor has a date of its own: ``end_dated``). ``warnings``
    ``[{rule, unit, other, message, message_en}]``: what the rule of the
    successor could not decide or had to set aside.

    MICRO-COL7 · a dated stratigraphic event (SE) between the unit and the one
    that ``changed_from`` it, or linked to its BR, gives the year of the end:
    ``end_kind`` ``event``, ``end_origin`` the SE, ``end_event`` ``{id, name,
    start, end, label, label_en}``. ``start_event`` the event that produced the
    unit, ``start_value`` the year it ends, when the unit is born: None when no
    dated event did."""
    ix = _ix(graph, index)
    node = ix.node(unit_id)
    out: Dict[str, Any] = {"unit": unit_id, "real": is_real(node), "birth": None, "end_epoch": None,
                           "continuity": None, "status": "undated", "epochs": [], "why": "",
                           "declared": [], "redundant": [], "contradicting": [],
                           "end_value": None, "end_origin": None, "end_chain": [], "end_dated": False,
                           "end_kind": None, "end_limit_of": None,
                           "successor": None, "end_event": None, "start_event": None,
                           "start_value": None, "warnings": []}
    if node is None:
        return out
    if _bears_life(node):
        born = birth_event(graph, unit_id, index=ix)
        if born is not None:
            out["start_event"], out["start_value"] = born, born["end"]
    firsts = [t for t in ix.targets(unit_id, FIRST) if ix.is_epoch(t)]
    declared = [t for t in ix.targets(unit_id, SURVIVE) if ix.is_epoch(t)]
    out["declared"] = declared
    starts, ends = _starts_ends(graph, ix)
    brs = continuities_of(graph, unit_id, index=ix)
    succ, out["warnings"] = _successor(graph, unit_id, ix)
    if succ is not None and brs:
        side = {b: _continuity_side(graph, unit_id, b, succ, ix) for b in brs}
        for b in brs:
            if side[b] == "after":
                a, n = _label(ix, unit_id), _label(ix, succ["unit"])
                out["warnings"] = out["warnings"] + [{
                    "rule": "continuity_after_changed_from", "unit": unit_id, "other": b,
                    "message": f"il continuity di {a} è dopo l'inizio di {n}, che la sposta: vale {n}",
                    "message_en": f"the continuity of '{a}' is after the beginning of '{n}', which "
                                  f"changed from it: '{n}' closes it"}]
        brs = [b for b in brs if side[b] == "before"]
        if brs:                       # taken away before being put back
            succ = None
    until = None                          # MICRO-COL10: the year of the event that closes it
    if succ is not None:
        out["successor"] = succ["unit"]
        if succ["event"] is not None:
            until = _until_event(graph, unit_id, succ["event"]["start"], ix)

    def name(e):
        return _label(ix, e)

    def close_by_successor(since: str):
        n = name(succ["unit"])
        event = succ["event"]
        if event is not None:
            se = event["first"]
            out.update(status="moved", end_value=event["start"], end_origin=se,
                       end_chain=[unit_id, succ["unit"], se], end_dated=True, end_kind="event",
                       end_limit_of=None,
                       end_event=_event_label(ix, se, *event_dates(graph, se, index=ix)),
                       why=f"{since}, fino a {name(se)} ({event['start']:g}); poi {n}, che la sposta")
            return
        out.update(status="moved" if succ["dated"] else "moved_undated",
                   end_value=succ["value"], end_origin=succ["unit"],
                   end_chain=[unit_id, succ["unit"]], end_dated=succ["own"] is not None,
                   end_kind="successor" if succ["dated"] else
                   "epoch_limit" if succ["value"] is not None else None,
                   end_limit_of=succ["limit_of"],
                   why=f"{since}, fino a {n} che la sposta ({succ['value']:g})" if succ["dated"] else
                   f"{since}, fino a {n} che la sposta nell'epoca {name(succ['epoch'])}"
                   + (f" (limite dell'epoca: {succ['value']:g})" if succ["value"] is not None else "")
                   + ", data non indicata")

    if not firsts:
        # a real unit with no birth: its survivals are its only word (alive
        # then — observed in a campaign), not contradicting (MICRO-LG3)
        out["contradicting"] = [] if out["real"] else [d for d in declared if d in starts]
        if succ is not None:
            close_by_successor("viva")
            out["contradicting"] = [
                d for d in declared
                if (_denied(graph, unit_id, d, None, succ, until, None, None, ix) if d not in starts
                    else not out["real"] or not _lives_in(d, succ, until, starts, ends))]
            return out
        # no birth, but a BR linked to a dated event: the end is known
        for b in brs:
            event, said = _continuity_event(graph, unit_id, b, ix)
            out["warnings"] = out["warnings"] + said
            if event is not None and out["real"]:
                se, s, e = event
                out.update(continuity=b, status="ended", end_value=s, end_origin=se,
                           end_chain=[unit_id, b, se], end_dated=True, end_kind="event",
                           end_event=_event_label(ix, se, s, e),
                           why=f"chiusa da un continuity legato a {name(se)} ({s:g})")
                break
        return out
    birth = min(firsts, key=lambda e: starts.get(e, float("inf")))
    out["birth"] = birth
    end_epoch, br = None, None
    for b in brs:
        eps = [t for t in ix.targets(b, FIRST) if ix.is_epoch(t)]
        for ep in eps:
            if end_epoch is None or starts.get(ep, 0) > starts.get(end_epoch, 0):
                end_epoch, br = ep, b
    if br is None and brs:
        br = brs[0]
    out["continuity"], out["end_epoch"] = br, end_epoch
    event = None                          # MICRO-COL7: the event its BR is linked to
    if br is not None:
        event, said = _continuity_event(graph, unit_id, br, ix)
        out["warnings"] = out["warnings"] + said
        if event is not None and succ is None:
            until = _until_event(graph, unit_id, event[1], ix)

    b0 = starts.get(birth)
    if event is not None and end_epoch not in starts:
        top = event[1]
    elif end_epoch is not None:
        top = starts.get(end_epoch)
    elif out["real"]:
        top = float("inf")
    else:
        top = b0
    epochs = [birth]
    # epochs without dates: the life cannot be computed, the survivals written
    # on the unit are its only word (and neither redundant nor contradicting)
    undated_lanes = b0 is None or top is None
    if succ is not None:
        # every epoch from the birth to the one the successor is born in,
        # that one left out (the birth stays, also when it is the same); with
        # a dated event, to the one the event begins in (MICRO-COL10)
        pool = declared if b0 is None else [e for e, s in starts.items() if s >= b0]
        undated_lanes = b0 is None
        epochs += [e for e in pool if e not in epochs and _lives_in(e, succ, until, starts, ends)]
    elif undated_lanes:
        epochs += [d for d in declared if d not in epochs]
    else:
        for eid, s in starts.items():
            if b0 <= s and eid not in epochs and (
                    s <= top if event is None else s < until or (s <= top and s < event[1])):
                epochs.append(eid)
    if end_epoch is not None and end_epoch not in epochs and (
            event is None or end_epoch not in starts or starts[end_epoch] < event[1]):
        epochs.append(end_epoch)
    # a mother is there when a daughter is
    mothers = getattr(ix, "_mothers", None)
    if mothers is None:                   # read once per index
        mothers = ix._mothers = {}
        for e in ix.nodes:
            for t in ix.targets(e, SUB):
                mothers.setdefault(t, []).append(e)

    def with_mothers():
        for eid in epochs:                # it grows while it is read
            epochs.extend([m for m in mothers.get(eid, ()) if m not in epochs])

    with_mothers()
    out["redundant"] = [] if undated_lanes else [d for d in declared if d in epochs and d != birth]
    if not undated_lanes:
        # MICRO-COL12: towards an epoch without dates, what is written holds
        # until the order of the epochs denies it; never redundant
        end = _closing_year(graph, unit_id, br, event, ix) if br is not None and succ is None else None
        epochs += [d for d in declared if d not in starts and d not in epochs
                   and not _denied(graph, unit_id, d, birth, succ, until, end_epoch, end, ix)]
        with_mothers()
    epochs.sort(key=lambda e: (starts.get(e, float("inf")), e))
    out["epochs"] = epochs
    out["contradicting"] = [] if undated_lanes else [d for d in declared if d not in epochs]

    def limit(e):
        v = ends.get(e) if e else None
        return f" (limite dell'epoca: {v:g})" if v is not None else ""

    if succ is not None:
        close_by_successor(f"viva da {name(birth)}")
        out["contradicting"] = [d for d in declared if d not in epochs]
    elif br is not None:
        date = _continuity_date(graph, br, ix)
        cut = removal_cut_of(graph, unit_id, br, index=ix) if date is None and event is None else None
        if date is not None:
            out.update(status="ended", end_value=date, end_origin=br,
                       end_chain=[unit_id, br], end_dated=True, end_kind="dated",
                       why=f"viva da {name(birth)}, chiusa da un continuity datato {date:g}")
        elif event is not None:
            se, s, e = event
            out.update(status="ended", end_value=s, end_origin=se,
                       end_chain=[unit_id, br, se], end_dated=True, end_kind="event",
                       end_event=_event_label(ix, se, s, e),
                       why=f"viva da {name(birth)}, chiusa da un continuity legato a {name(se)} ({s:g})")
        elif cut is not None and cut[1] is not None:
            out.update(status="ended", end_value=cut[1], end_origin=cut[0],
                       end_chain=[unit_id, br, cut[0]], end_dated=True, end_kind="dated",
                       why=f"viva da {name(birth)}, tolta dal taglio {name(cut[0])} ({cut[1]:g}), "
                           "un solo atto con il suo continuity")
        else:
            ev = ends.get(end_epoch) if end_epoch else None
            out.update(status="ended_undated", end_value=ev, end_origin=end_epoch or br,
                       end_chain=[unit_id, br] + ([end_epoch] if end_epoch else []),
                       end_kind="epoch_limit" if ev is not None else None,
                       end_limit_of=end_epoch if ev is not None else None,
                       why=(f"viva da {name(birth)}, chiusa nell'epoca {name(end_epoch)}{limit(end_epoch)}, "
                            "data della fine non indicata"
                            if end_epoch else f"viva da {name(birth)}, chiusa da un continuity senza epoca"))
    elif out["real"]:
        # MICRO-LG3: the end is OPEN, the unit reaches today — never the limit
        # of the latest epoch the graph holds
        out.update(status="still_existing", end_value=None, end_origin=None,
                   end_chain=[unit_id], end_kind="open", end_limit_of=None,
                   why=f"viva da {name(birth)}, nessun continuity → ancora esistente, fino a oggi")
    else:
        ev = ends.get(birth)
        out.update(status="birth_only", end_value=ev, end_origin=birth,
                   end_chain=[unit_id, birth],
                   end_kind="epoch_limit" if ev is not None else None,
                   end_limit_of=birth if ev is not None else None,
                   why=f"vive nell'epoca {name(birth)}{limit(birth)}: nessun continuity la estende")
    return out


def unit_state(graph, unit_id: str, year: float, *, index: Optional[EdgeIndex] = None) -> Dict[str, Any]:
    """What a unit is in a year (MICRO-COL7): ``{state, event, label, label_en}``.

    ``state``: ``not_yet`` (before it begins), ``alive``, ``ended``,
    ``in_progress`` — the event that closes it, or the one that produces it, is
    going on: the older is no longer whole, the newer is not there yet; the
    label says «in corso: <nome dell'SE>» — or ``unknown`` (nothing dates it).
    The year an event begins closes the older; the year it ends the newer is
    there. The limit of an epoch is still inside it."""
    from .resolvers.property_resolver import get_rule
    from .resolvers.provenance import resolve_provenance
    ix = _ix(graph, index)
    node, year = ix.node(unit_id), float(year)
    said = {"not_yet": ("non ancora", "not yet"), "alive": ("c'è", "there"),
            "ended": ("non c'è più", "ended"), "unknown": ("non datata", "undated")}

    def state(kind, event=None, older=None, newer=None):
        # between two units there may be several events: the passage lasts from
        # the first beginning to the last end, and is said by the one going on
        rec = _passage(graph, older, newer, ix)[0] if event and older and newer else None
        if rec is not None and rec["start"] <= year < rec["end"]:
            now = next((x for x in rec["events"] if x[0] <= year < x[1]), None)
            event = _event_label(ix, now[2], now[0], now[1]) if now else event
        elif rec is not None or (event is not None and not event["start"] <= year < event["end"]):
            event = None
        if event is not None:
            return {"state": "in_progress", "event": event["id"],
                    "label": event["label"], "label_en": event["label_en"]}
        return {"state": kind, "event": None, "label": said[kind][0], "label_en": said[kind][1]}

    if node is None or not _bears_life(node):
        return state("unknown")
    life = unit_life(graph, unit_id, index=ix)
    start, end = (resolve_provenance(graph, node, get_rule(f"absolute_time_{side}"), index=ix)
                  for side in ("start", "end"))
    s, e = start.get("value"), end.get("value")
    if s is not None and year < float(s):
        ev = life["start_event"]
        return state("not_yet", ev if ev and start.get("origin") == ev["id"] else None,
                     (ev or {}).get("older"), unit_id)
    if e is not None:
        limit = end.get("bound") == "epoch_limit"
        if year > float(e) or (year == float(e) and not limit):
            ev = life["end_event"]
            return state("ended", ev if ev and end.get("origin") == ev["id"] else None,
                         unit_id, life["successor"])
    elif s is None:
        return state("unknown")
    return state("alive")


def lives_in(graph, unit_id: str, epoch_id: str, *, index: Optional[EdgeIndex] = None) -> bool:
    return epoch_id in unit_life(graph, unit_id, index=index)["epochs"]


def life_table(graph, *, index: Optional[EdgeIndex] = None) -> Dict[str, Dict[str, Any]]:
    """:func:`unit_life` of every life-bearing unit (stratigraphic, BR and SE
    excluded), one index."""
    from .nodes.stratigraphic_node import StratigraphicNode
    ix = _ix(graph, index)
    return {nid: unit_life(graph, nid, index=ix) for nid, n in ix.nodes.items()
            if isinstance(n, StratigraphicNode) and getattr(n, "node_type", "") not in ("BR", "SE")}
