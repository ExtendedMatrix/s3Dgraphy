"""The functional unit in time — MICRO-LG2 (21 Nov 2026).

Decisions D-LG10..14 and §15 of the brain note
``decisioni/landscape-graph-semantica`` (E.D., 20–21 Nov 2026). A
:class:`~s3dgraphy.nodes.group_node.FunctionalUnitNodeGroup` is an IDENTITY —
the villa, the castle, the temple, the ruin, the restored temple — whose life
is DECLARED (``has_first_epoch`` / ``survive_in_epoch``, absolute dates with
their paradata) and never derived from its members, which may be older (the
Roman wall reused in the castle). Nothing here writes: what is derived is
computed when asked.

* :func:`coherence` — the three checks of U3, shown beside the matrices:
  (a) a member must be ALIVE in the life of its unit; (b) the life of a child
  unit lies inside the life of its parent (the room inside the castle); (c)
  COVERAGE: the units alive in an epoch that no functional unit of that epoch
  reads — «not read», a MEASURE, not an error.
* :func:`presence` — the slice of an identity on an horizon (``crm:E93
  Presence``, D-LG14), computed and never saved: the interval (life ∩
  horizon), the members alive in it, the LOD0 footprint (the union of the
  footprints of the members alive, when they have one) and the DEGREE OF
  EVIDENCE read from what the identity is made of: US → stratigraphic; only
  USD → documentary; only USV/s, USV/n → reconstructive; no member → symbol.
* :func:`handles` — the highest identities of a graph (no functional unit
  contains them): the HANDLES of the sites in the landscape (D-LG14), the rows
  :func:`s3dgraphy.landscape.landscape_matrix` adds.

The chain of identities is ``changed_from`` with ``attributes.change_type``
``transformation`` (connections 1.6.56): :func:`transformations`. A change of
use is a dated property (``use``, ``data.valid_from`` / ``valid_to``):
:func:`uses`.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Tuple

from .nodes.group_node import FUNCTIONAL_SCALES, PATTERN_ROLES, FunctionalUnitNodeGroup
from .nodes.stratigraphic_node import (ContinuityNode, DocumentaryStratigraphicUnit,
                                       StratigraphicEventNode, StratigraphicNode,
                                       UnknownNode, VirtualStratigraphicUnit)
from .value_range import range_of, shown_value

MEMBER_EDGE = "is_in_functional_unit"
CHANGE_EDGE = "changed_from"
TRANSFORMATION = "transformation"

#: the degrees of evidence of a presence, strongest first (D-LG14, U5)
STRATIGRAPHIC = "stratigraphic"
DOCUMENTARY = "documentary"
RECONSTRUCTIVE = "reconstructive"
SYMBOL = "symbol"
EVIDENCE_DEGREES = (STRATIGRAPHIC, DOCUMENTARY, RECONSTRUCTIVE, SYMBOL)

Interval = Tuple[Optional[float], Optional[float]]


# ── what a node is ───────────────────────────────────────────────────────────

def is_functional_unit(node: Any) -> bool:
    return isinstance(node, FunctionalUnitNodeGroup)


def functional_units_of(graph: Any) -> List[FunctionalUnitNodeGroup]:
    return [n for n in graph.nodes if is_functional_unit(n)]


def scale_of(node: Any) -> Optional[str]:
    data = getattr(node, "data", None)
    value = data.get("scale") if isinstance(data, dict) else None
    return value if value in FUNCTIONAL_SCALES else None


def role_of(node: Any) -> Optional[str]:
    """The role of a pattern (node datamodel 1.6.60, ``data.pattern_role``,
    MICRO-PT2; 1.6.61 MICRO-PT3): a term of an OPEN vocabulary (``PATTERN_ROLES``:
    exemplar, type, variety, variant) — a term it does not list is answered as
    written; None = not said."""
    data = getattr(node, "data", None)
    value = data.get("pattern_role") if isinstance(data, dict) else None
    return value.strip() if isinstance(value, str) and value.strip() else None


def _is_unit(node: Any) -> bool:
    """A unit that can be ALIVE and READ: a stratigraphic node, not a
    continuity (BR), an event (SE) or an unknown."""
    return (isinstance(node, StratigraphicNode)
            and not isinstance(node, (ContinuityNode, StratigraphicEventNode, UnknownNode)))


def evidence_of_unit(node: Any) -> Optional[str]:
    """The degree a member gives: a virtual unit (USV/s, USV/n and their
    series, VSF) reconstructive; a USD (and its series) documentary; any other
    unit stratigraphic."""
    if not _is_unit(node):
        return None
    name = type(node).__name__
    if isinstance(node, VirtualStratigraphicUnit) or name.startswith("SeriesOf") and "Virtual" in name \
            or name in ("VirtualSpecialFindUnit",):
        return RECONSTRUCTIVE
    if isinstance(node, DocumentaryStratigraphicUnit) or name == "SeriesOfDocumentaryStratigraphicUnit":
        return DOCUMENTARY
    return STRATIGRAPHIC


# ── the structure ────────────────────────────────────────────────────────────

def _sources_into(graph: Any, target_id: str, edge_type: str) -> List[str]:
    return [e.edge_source for e in graph.edges
            if e.edge_type == edge_type and e.edge_target == target_id]


def _targets_of(graph: Any, source_id: str, edge_type: str) -> List[str]:
    return [e.edge_target for e in graph.edges
            if e.edge_type == edge_type and e.edge_source == source_id]


def children(graph: Any, fu_id: str) -> List[str]:
    """The functional units directly IN this one (the rooms in the castle)."""
    return [s for s in _sources_into(graph, fu_id, MEMBER_EDGE)
            if is_functional_unit(graph.find_node_by_id(s))]


def parents(graph: Any, fu_id: str) -> List[str]:
    """The functional units this one is directly in."""
    return [t for t in _targets_of(graph, fu_id, MEMBER_EDGE)
            if is_functional_unit(graph.find_node_by_id(t))]


def members(graph: Any, fu_id: str, *, recursive: bool = False) -> List[str]:
    """The UNITS tagged into a functional unit (``is_in_functional_unit``) —
    with ``recursive``, also those of the units nested in it. Each once, in
    edge order."""
    out: List[str] = []
    seen = {fu_id}
    todo = [fu_id]
    while todo:
        cur = todo.pop(0)
        for s in _sources_into(graph, cur, MEMBER_EDGE):
            node = graph.find_node_by_id(s)
            if is_functional_unit(node):
                if recursive and s not in seen:
                    seen.add(s)
                    todo.append(s)
                continue
            if node is not None and s not in out:
                out.append(s)
        if not recursive:
            break
    return out


def handles(graph: Any) -> List[str]:
    """The HIGHEST identities of the graph: functional units no functional unit
    contains (D-LG14) — at most one per site and identity, the rows of the
    Landscape Matrix."""
    return [n.node_id for n in functional_units_of(graph) if not parents(graph, n.node_id)]


def sites_of_unit(graph: Any, fu_id: str) -> List[str]:
    """The places a functional unit ``is_in_location`` (its site, D-LG14)."""
    return _targets_of(graph, fu_id, "is_in_location")


# ── MICRO-PT10 · containment without cycles ──────────────────────────────────
#
# E.D., 7 Dec 2026 (lab dev.171, Templu v14): «Fa parte di» proposed Columnade,
# Courtyard, Temple — patterns CONTAINED in TempluMare, which the new pattern
# contains: choosing one makes a cycle. A pattern may be put only inside a
# pattern that is neither itself nor one of its descendants; by default only
# inside a WIDER one (a higher scale).

class ContainmentCycle(ValueError):
    """An ``is_in_functional_unit`` that would make a pattern contain itself.
    ``path`` the chain ``[container, …, member]`` that the new edge would close
    (each one is in the next), ``[member]`` for a pattern put inside itself."""

    def __init__(self, message: str, path: Optional[List[str]] = None):
        super().__init__(message)
        self.path = list(path or [])


def scale_rank(scale: Optional[str]) -> Optional[int]:
    """The position of ``scale`` in :data:`FUNCTIONAL_SCALES` (0 = region, the
    widest); None for a scale not said or not of the vocabulary."""
    return FUNCTIONAL_SCALES.index(scale) if scale in FUNCTIONAL_SCALES else None


def wider_scale(scale: Optional[str]) -> Optional[str]:
    """The step above ``scale`` — what a pattern grouping patterns of this scale
    is PROPOSED to be (the «Group into a pattern…» of PT5: above a complex, a
    settlement). None above region, or for a scale not said."""
    r = scale_rank(scale)
    return FUNCTIONAL_SCALES[r - 1] if r else None


def pattern_descendants(graph: Any, fu_id: str) -> List[str]:
    """Every PATTERN inside ``fu_id``, recursively through
    ``is_in_functional_unit`` (its sub-patterns, theirs, …), each once, the
    nearest first. ``fu_id`` itself is never in the list, even when a cycle
    already present in the graph comes back to it."""
    out: List[str] = []
    seen = {fu_id}
    todo = [fu_id]
    while todo:
        cur = todo.pop(0)
        for c in children(graph, cur):
            if c not in seen:
                seen.add(c)
                out.append(c)
                todo.append(c)
    return out


def nesting_cycle(graph: Any, member_id: str, container_id: str) -> Optional[List[str]]:
    """The cycle ``member is_in_functional_unit container`` would close, or
    None: ``[member]`` when the two are the same pattern, else the chain
    ``[container, …, member]`` by which the container is ALREADY inside the
    member (each one is in the next)."""
    if member_id == container_id:
        return [member_id]
    prev: Dict[str, Optional[str]] = {member_id: None}
    todo = [member_id]
    while todo:
        cur = todo.pop(0)
        for c in children(graph, cur):
            if c in prev:
                continue
            prev[c] = cur
            if c == container_id:
                path = [c]
                while prev[path[-1]] is not None:
                    path.append(prev[path[-1]])
                return path
            todo.append(c)
    return None


def nest_candidates(graph: Any, member_id: str, *, higher_only: bool = True) -> List[Dict[str, Any]]:
    """The patterns ``member_id`` may be put INSIDE (``is_in_functional_unit``)
    without a cycle: every pattern of the graph except the member itself and
    ALL its descendants (:func:`pattern_descendants`).

    ``higher_only`` (the default): only patterns of a strictly HIGHER scale —
    wider, earlier in :data:`FUNCTIONAL_SCALES` (a building inside a complex,
    a settlement, a territory, a region). A scale NOT SAID cannot be judged
    [scelta PT10]: a member with no scale keeps every candidate, and a candidate
    with no scale is kept (``scale_known`` False) — excluding it would hide
    every pattern made without a scale; the cycle is excluded whatever the
    scales. ``higher_only=False``: any scale, the cycle still excluded.

    ``[{id, name, scale, scale_known, contains}]`` — ``contains`` True when
    the candidate already holds the member — the nearest step first (the
    unknown scales last), then by name."""
    member = graph.find_node_by_id(member_id)
    excluded = {member_id, *pattern_descendants(graph, member_id)}
    m_rank = scale_rank(scale_of(member)) if is_functional_unit(member) else None
    holders = set(parents(graph, member_id))
    out: List[Dict[str, Any]] = []
    for fu in functional_units_of(graph):
        if fu.node_id in excluded:
            continue
        sc = scale_of(fu)
        r = scale_rank(sc)
        if higher_only and m_rank is not None and r is not None and r >= m_rank:
            continue
        out.append({"id": fu.node_id, "name": getattr(fu, "name", None) or fu.node_id,
                    "scale": sc, "scale_known": r is not None, "contains": fu.node_id in holders})
    out.sort(key=lambda c: (scale_rank(c["scale"]) is None, -(scale_rank(c["scale"]) or 0), str(c["name"])))
    return out


def nest(graph: Any, member_id: str, container_id: str, *, edge_id: Optional[str] = None) -> Any:
    """Put ``member_id`` (a pattern or a unit) inside the pattern
    ``container_id``: the ``is_in_functional_unit`` edge, REFUSED with
    :class:`ContainmentCycle` when it would make a pattern contain itself
    (:func:`nesting_cycle`). The scale is not judged here (a narrower container
    is the person's choice; :func:`nest_candidates` only proposes the wider).
    Already inside → the edge that is there. Returns the edge."""
    member = graph.find_node_by_id(member_id)
    container = graph.find_node_by_id(container_id)
    if member is None:
        raise KeyError(f"no node {member_id!r} in the graph")
    if not is_functional_unit(container):
        raise ValueError(f"{container_id!r} is not a pattern (FunctionalUnitNodeGroup)")
    for e in graph.edges:
        if e.edge_type == MEMBER_EDGE and e.edge_source == member_id and e.edge_target == container_id:
            return e
    path = nesting_cycle(graph, member_id, container_id)
    if path is not None:
        names = [str(getattr(graph.find_node_by_id(i), "name", "") or i) for i in path]
        if len(path) == 1:
            msg = f"«{names[0]}» cannot be inside itself"
        else:
            msg = (f"«{names[0]}» is already inside «{names[-1]}» ("
                   + " ⊂ ".join(f"«{n}»" for n in names)
                   + f"): putting «{names[-1]}» inside it would make a cycle")
        raise ContainmentCycle(msg, path)
    return graph.add_edge(edge_id or f"{member_id}__{MEMBER_EDGE}__{container_id}",
                          member_id, container_id, MEMBER_EDGE)


def containment_cycles(graph: Any, *, limit: int = 20) -> List[List[str]]:
    """The cycles ALREADY in a graph's containment between patterns (a file
    written before the guard, or by hand): one per strongly connected component
    of ``is_in_functional_unit`` among patterns (a self-loop too), as the path
    ``[a, b, …, a]`` (each one is in the next), at most ``limit``."""
    import networkx as nx  # noqa: PLC0415 — a strict dependency of the library
    G = nx.DiGraph()
    for e in graph.edges:
        if e.edge_type != MEMBER_EDGE:
            continue
        if is_functional_unit(graph.find_node_by_id(e.edge_source)) \
                and is_functional_unit(graph.find_node_by_id(e.edge_target)):
            G.add_edge(e.edge_source, e.edge_target)
    out: List[List[str]] = []
    for comp in sorted(nx.strongly_connected_components(G), key=lambda c: sorted(c)):
        start = sorted(comp)[0]
        if len(comp) == 1 and not G.has_edge(start, start):
            continue
        cyc = nx.find_cycle(G.subgraph(comp), source=start)
        out.append([u for u, _v in cyc] + [cyc[0][0]])
        if len(out) >= limit:
            break
    return out


def transformations(graph: Any, fu_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """The chain of identities: ``changed_from`` between two functional units,
    ``{edge_id, latter, former, change_type, transformation_kind, note}``
    (``changed_to`` read the other way round). Only those touching ``fu_id``
    when given."""
    out = []
    for e in graph.edges:
        if e.edge_type not in (CHANGE_EDGE, "changed_to"):
            continue
        latter, former = ((e.edge_source, e.edge_target) if e.edge_type == CHANGE_EDGE
                          else (e.edge_target, e.edge_source))
        if not (is_functional_unit(graph.find_node_by_id(latter))
                and is_functional_unit(graph.find_node_by_id(former))):
            continue
        if fu_id is not None and fu_id not in (latter, former):
            continue
        attrs = getattr(e, "attributes", None) or {}
        out.append({"edge_id": e.edge_id, "latter": latter, "former": former,
                    "change_type": attrs.get("change_type"),
                    "transformation_kind": attrs.get("transformation_kind"),
                    "note": attrs.get("note")})
    return out


def uses(graph: Any, fu_id: str) -> List[Dict[str, Any]]:
    """The dated USES of a functional unit: its PropertyNodes named ``use``,
    ``{property_id, value, valid_from, valid_to}``, oldest first (undated
    last)."""
    out = []
    for pid in _targets_of(graph, fu_id, "has_property"):
        p = graph.find_node_by_id(pid)
        if p is None or "use" not in (getattr(p, "property_type", None), getattr(p, "name", None)):
            continue
        data = getattr(p, "data", None) or {}
        out.append({"property_id": pid, "value": shown_value(p, unit=True) if range_of(p) else getattr(p, "value", None),
                    "valid_from": data.get("valid_from"), "valid_to": data.get("valid_to")})
    out.sort(key=lambda u: (u["valid_from"] is None, u["valid_from"] or 0))
    return out


# ── time ─────────────────────────────────────────────────────────────────────

def declared_life(graph: Any, fu_id: str, *,
                  epoch_intervals: Optional[Dict[str, Any]] = None) -> Interval:
    """The DECLARED life of a functional unit, never its members': the castle
    is younger than its stones, and the stones outlive it (MICRO-LG3, E.D. 22
    Nov 2026: «la vita dell'unità funzionale resta dichiarata»).

    * START: its own ``absolute_time_start`` (a PropertyNode, with its
      paradata), else the earliest start of its ``has_first_epoch`` epochs
      ONLY (sub-epochs restricted by their parent). An epoch of survival is
      not a beginning: the ruin begins when the gate stops working, not with
      the first dated levelling it survives in — so a ruin with no first
      epoch has an OPEN start.
    * END: its own ``absolute_time_end``, else the latest end of ALL its
      epochs (first and survival); if ONE of them has no end, the end is OPEN
      (None) — an unknown bound stays open, never replaced by the nearest
      known one (the gate does not «end» with Trajan because its later phases
      are undated).

    :meth:`Graph.chronology` does not date a functional unit (it is not in
    ``CHRONOLOGY_TYPES``, so nothing propagates to or from it along the
    sequence); this is the reading of the same rules for it."""
    from .resolvers.builtin_rules import _node_temporal_property_found
    node = graph.find_node_by_id(fu_id)
    if node is None:
        return (None, None)
    intervals = graph.epoch_intervals() if epoch_intervals is None else epoch_intervals

    def epochs(edge_types: Tuple[str, ...]) -> List[str]:
        return [e.edge_target for e in graph.edges
                if e.edge_type in edge_types and e.edge_source == fu_id]

    out: List[Optional[float]] = []
    for side in ("start", "end"):
        found = _node_temporal_property_found(graph, node, "absolute_time_" + side)
        if found is not None and found[0] is not None:
            out.append(float(found[0]))
            continue
        if side == "start":
            values = [(intervals.get(t) or {}).get("start") for t in epochs(("has_first_epoch",))]
            values = [float(v) for v in values if v is not None]
            out.append(min(values) if values else None)
        else:
            ends = [(intervals.get(t) or {}).get("end")
                    for t in epochs(("has_first_epoch", "survive_in_epoch"))]
            out.append(None if not ends or any(v is None for v in ends)
                       else max(float(v) for v in ends))
    return (out[0], out[1])


def life(graph: Any, node_id: str, *, chronology: Optional[Dict[str, Any]] = None,
         epoch_intervals: Optional[Dict[str, Any]] = None) -> Interval:
    """The life of a node, ``(start, end)``: for a functional unit its
    DECLARED life (:func:`declared_life`), never its members'; for any other
    node the computed one of :meth:`Graph.chronology` — a unit still existing
    has an OPEN end (None): it reaches today (MICRO-LG3)."""
    if is_functional_unit(graph.find_node_by_id(node_id)):
        return declared_life(graph, node_id, epoch_intervals=epoch_intervals)
    chron = graph.chronology() if chronology is None else chronology
    entry = chron.get(node_id) or {}
    # MICRO-LG4: a real unit STILL EXISTING (no BR closes it, MICRO-LG3) has
    # an open end even when the sequence gives it a TAQ — the limit of the
    # epoch of a more recent unit pushed down (the foundations under the
    # elevation USV/s of the 2nd century) is a bound of the sequence, not a
    # removal: the foundations of the temple exist in the post-antique period.
    # MICRO-LG5: Graph.chronology says it itself now (no TAQ on a unit still
    # existing); kept for a chronology computed by an older s3Dgraphy
    if (entry.get("end_life") or {}).get("status") == "still_existing":
        return (entry.get("start"), None)
    return (entry.get("start"), entry.get("end"))


def _dated(graph: Any, node_id: str, chron: Dict[str, Any]) -> bool:
    """Is the node dated at all: a bound, or (MICRO-LG3) a WINDOW of life —
    a survival, an observation in a campaign, a membership in a dated
    functional unit (:meth:`Graph.chronology`, ``windows``). A unit known
    only through its windows has OPEN bounds: it may have been alive at any
    moment, and was at least once in each window."""
    if is_functional_unit(graph.find_node_by_id(node_id)):
        return life(graph, node_id) != (None, None)
    entry = chron.get(node_id) or {}
    return (entry.get("start") is not None or entry.get("end") is not None
            or bool(entry.get("windows")))


def _alive_in(m_life: Interval, m_dated: bool, interval: Interval) -> bool:
    """Does a unit of life ``m_life`` meet ``interval`` (both dated)? A unit
    dated only by its windows has open bounds and meets any interval."""
    from .periodization import overlaps
    if m_life == (None, None):
        return m_dated
    return overlaps(m_life, interval)


def _intersect(a: Interval, b: Interval) -> Optional[Interval]:
    """The intersection of two lives; None when they do not meet (touching is
    not meeting, as in :func:`s3dgraphy.periodization.overlaps`, except for a
    point)."""
    from .periodization import overlaps
    if a == (None, None) or b == (None, None):
        return (None, None)
    if not overlaps(a, b):
        return None
    lo = [x for x in (a[0], b[0]) if x is not None]
    hi = [x for x in (a[1], b[1]) if x is not None]
    return (max(lo) if lo else None, min(hi) if hi else None)


def _inside(child: Interval, parent: Interval) -> bool:
    """Does ``child`` lie inside ``parent``? A missing bound of the parent is
    open; a missing bound of the child is not checked."""
    cs, ce = child
    ps, pe = parent
    if cs is not None and ps is not None and cs < ps:
        return False
    if ce is not None and pe is not None and ce > pe:
        return False
    return True


# ── MICRO-MF09 · a unit in EVERY horizon its life touches ──────────────────
#
# Decision of E.D. (22 Nov 2026, 21:00): a wide epoch that touches several
# horizons (the 2nd century, 100–199, against H2 117–179; «Post antiquity»
# 200–1800) does NOT go to the one horizon it overlaps most: it is in ALL the
# horizons it touches. ONE rule, used by every view that puts a unit in an
# horizon (the Functional Matrix and its overlay, the Landscape Matrix, the
# Cube and its plan, the cube at a scale, the presence, the counts): a unit
# is present in an horizon when its LIFE (:func:`life`, LG3/LG5) has an
# intersection of positive duration with it — touching at a bound is not
# enough (:func:`s3dgraphy.periodization.overlaps`). The SHARE of the overlap
# is given for whoever wants to shade it, never to choose one horizon.


def _lane_bounds(lane: Any) -> Interval:
    if isinstance(lane, dict):
        return (lane.get("start"), lane.get("end"))
    return (lane[0], lane[1])


def _share(iv: Interval, of: Interval) -> Optional[float]:
    """|iv| / |of| when both are closed and ``of`` has a length; else None."""
    if None in iv or None in of:
        return None
    n = float(of[1]) - float(of[0])
    if n <= 0:
        return None
    return round(max(0.0, float(iv[1]) - float(iv[0])) / n, 4)


def span_horizons(span: Interval, lanes: Iterable[Any], *,
                  windows: Iterable[Any] = ()) -> List[Dict[str, Any]]:
    """THE RULE (MICRO-MF09), pure: the horizons a life ``span`` is present
    in, in the order of ``lanes`` (dicts ``{id, start, end}``).

    Each ``{id, interval, share, share_of_life, by}``: ``interval`` the life ∩
    the horizon; ``share`` the part of the HORIZON the life covers (0–1; None
    when the horizon is open); ``share_of_life`` the part of the LIFE that
    falls in it (None when the life is open); ``by`` ``life`` — or ``window``
    when only a WINDOW of the unit meets it (LG3: a survival, an observation,
    a membership in a dated functional unit: it was alive there at least
    once). An undated life and an undated horizon meet nothing; touching at
    a bound is not meeting (a point on a border is in: ``overlaps``)."""
    from .periodization import overlaps
    wins: List[Interval] = []
    for w in windows or ():
        wi = _lane_bounds(w)
        if wi != (None, None):
            wins.append(wi)
    out: List[Dict[str, Any]] = []
    for ln in lanes:
        hz = _lane_bounds(ln)
        if hz == (None, None):
            continue
        lid = ln.get("id") if isinstance(ln, dict) else None
        if span != (None, None) and overlaps(span, hz):
            iv = _intersect(span, hz)
            out.append({"id": lid, "interval": list(iv), "share": _share(iv, hz),
                        "share_of_life": _share(iv, span), "by": "life"})
            continue
        met = [_intersect(w, hz) for w in wins if overlaps(w, hz)]
        if met:
            shares = [_share(iv, hz) for iv in met]
            known = [x for x in shares if x is not None]
            best = met[shares.index(max(known))] if known else met[0]
            out.append({"id": lid, "interval": list(best), "share": max(known) if known else None,
                        "share_of_life": None, "by": "window"})
    return out


def life_for_horizons(graph: Any, node_id: str, *, chronology: Optional[Dict[str, Any]] = None,
                      epoch_intervals: Optional[Dict[str, Any]] = None) -> Tuple[Interval, List[Interval], str]:
    """What :func:`horizons_of_life` measures: ``(span, windows, rule)``.
    An EPOCH is its interval (``epoch``); a functional unit its declared life
    (``declared``); any other node the computed life of :func:`life` with its
    windows (``life``) — and, when the chronology gives it nothing, the
    interval of its epochs (``has_first_epoch`` / ``survive_in_epoch``:
    ``epochs``); ``none`` when nothing dates it."""
    from .nodes.epoch_node import EpochNode
    node = graph.find_node_by_id(node_id)
    intervals = graph.epoch_intervals() if epoch_intervals is None else epoch_intervals
    if isinstance(node, EpochNode):
        iv = intervals.get(node_id) or {}
        span = (iv.get("start", getattr(node, "start_time", None)), iv.get("end", getattr(node, "end_time", None)))
        return span, [], "epoch" if span != (None, None) else "none"
    if is_functional_unit(node):
        span = declared_life(graph, node_id, epoch_intervals=intervals)
        return span, [], "declared" if span != (None, None) else "none"
    chron = graph.chronology() if chronology is None else chronology
    span = life(graph, node_id, chronology=chron)
    windows = [(w.get("start"), w.get("end")) for w in ((chron.get(node_id) or {}).get("windows") or [])]
    if span != (None, None) or windows:
        return span, windows, "life"
    eps = [e.edge_target for e in graph.edges
           if e.edge_source == node_id and e.edge_type in ("has_first_epoch", "survive_in_epoch")]
    starts = [(intervals.get(e) or {}).get("start") for e in eps]
    ends = [(intervals.get(e) or {}).get("end") for e in eps]
    starts = [x for x in starts if x is not None]
    ends = [x for x in ends if x is not None]
    if starts or ends:
        return (min(starts) if starts else None, max(ends) if ends else None), [], "epochs"
    return (None, None), [], "none"


def horizons_of_life(graph: Any, node_id: str, lanes: Iterable[Any], *,
                     chronology: Optional[Dict[str, Any]] = None,
                     epoch_intervals: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """The horizons (``lanes``: ``{id, start, end}``) a node is present in —
    a US, a functional unit, an identity of the landscape, an epoch —
    by :func:`span_horizons` on :func:`life_for_horizons` (MICRO-MF09).
    ALL of them, in the order of ``lanes``: the first in time is where the
    view draws the master, the others its INSTANCES."""
    span, windows, _rule = life_for_horizons(graph, node_id, chronology=chronology,
                                             epoch_intervals=epoch_intervals)
    return span_horizons(span, lanes, windows=windows)


# ── MICRO-LG3 · the instance of a unit in a functional unit ─────────────────

def instances(graph: Any, unit_id: str, *, chronology: Optional[Dict[str, Any]] = None,
              epoch_intervals: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """The INSTANCES of a unit in the functional units it is a member of
    (decision of E.D., 22 Nov 2026, «il tratteggio dice lo spostamento; il
    cambio di funzione sta nello strato funzionale»): one per
    ``is_in_functional_unit``, its interval COMPUTED, never saved — the life
    of the unit ∩ the declared life of the functional unit. The Roman wall,
    as an instance of the castle, lives 1100–1400; as matter it is born in
    the 1st century and reaches today.

    NO INSTANCE NODE, as a rule (decision of E.D., 22 Nov 2026, MICRO-LG3b):
    the membership of a unit in a functional unit, at any scale and also
    through the nested functional units, already creates its presence in
    that epoch. An instance node is needed only when the instance carries an
    assertion of its own. The instance is the membership with its computed
    interval; nothing is added to the graph.

    ``[{unit, functional_unit, name, edge_id, unit_life, functional_life,
    interval, judged}]``, in edge order: ``interval`` None when the two lives
    do not meet (the member is not alive in its unit: :func:`coherence`);
    ``judged`` False when either life is unknown (the unit has no bound and
    no window, or the functional unit no declared life) — then ``interval``
    is the other life, or ``(None, None)``. A unit dated only by its windows
    has open bounds: its instance is the life of the functional unit."""
    chron = graph.chronology() if chronology is None else chronology
    intervals = graph.epoch_intervals() if epoch_intervals is None else epoch_intervals
    u_life = life(graph, unit_id, chronology=chron)
    u_dated = _dated(graph, unit_id, chron)
    out: List[Dict[str, Any]] = []
    for e in graph.edges:
        if e.edge_type != MEMBER_EDGE or e.edge_source != unit_id:
            continue
        fu_node = graph.find_node_by_id(e.edge_target)
        if not is_functional_unit(fu_node):
            continue
        f_life = declared_life(graph, e.edge_target, epoch_intervals=intervals)
        judged = u_dated and f_life != (None, None)
        if not judged:
            interval: Optional[Interval] = f_life if f_life != (None, None) else u_life
        elif u_life == (None, None):
            interval = f_life
        else:
            interval = _intersect(u_life, f_life)
        out.append({"unit": unit_id, "functional_unit": e.edge_target, "name": fu_node.name,
                    "edge_id": e.edge_id, "unit_life": u_life, "functional_life": f_life,
                    "interval": interval, "judged": judged})
    return out


# ── MICRO-LG3 · the dotted line says a displacement ──────────────────────────

#: the units whose presence at one end of a ``changed_from`` is a sign of a
#: DISPLACEMENT: the original position, reconstructed (USV/s, USV/n, VSF, a
#: USD and their series), or the new one of a repositioned find (RSF)
DISPLACEMENT_ORIGIN_TYPES = ("USVs", "USVn", "VSF", "USD", "serUSVs", "serUSVn", "serVSF",
                             "serUSD", "RSF")

import re as _re  # noqa: E402

_SUFFIX = _re.compile(r"^(?P<base>.*?\d)\s*[-_.]?\s*(?P<letter>[a-z])$", _re.IGNORECASE)


def _base_and_letter(name: str) -> Tuple[str, Optional[str]]:
    clean = (name or "").strip()
    m = _SUFFIX.match(clean)
    if not m:
        return _re.sub(r"[\s_.-]", "", clean).lower(), None
    return _re.sub(r"[\s_.-]", "", m.group("base")).lower(), m.group("letter").lower()


def _is_b_of(latter: str, former: str) -> bool:
    """Are the two names two INSTANCES of one numbered unit — the «b» of the
    other (US12 → US12b) or the letters of the instance chain of the manual
    (USD5000-B, USM5000-C, ``{TYPE}{ID}-{LETTER}``)? The numbers must match;
    the type prefix may differ."""
    lb, ll = _base_and_letter(latter)
    fb, fl = _base_and_letter(former)
    if ll is None and fl is None:
        return False
    ln, fn = _re.sub(r"^\D*", "", lb), _re.sub(r"^\D*", "", fb)
    return bool(ln) and ln == fn and (ll, lb) != (fl, fb)


def changed_from_to_review(graph: Any, *, lang: str = "en") -> List[Dict[str, Any]]:
    """The ``changed_from`` between two STRATIGRAPHIC units that carry no sign
    of a DISPLACEMENT — for the graphs drawn before the decision of E.D. (22
    Nov 2026): the dotted line between units says a change of POSITION in
    space (the capital walled up as an RSF, the block dismantled and
    rebuilt, the anastylosis), the change of function without displacement
    is said by memberships in several functional units.

    Signs of a displacement: the latter is the «b» of the former (US12 →
    US12b), or one end is a reconstructed original position or a
    repositioned find (:data:`DISPLACEMENT_ORIGIN_TYPES`: USV/s, USV/n, VSF,
    USD and their series, RSF).

    ``[{edge_id, latter, former, latter_name, former_name,
    latter_functional_units, former_functional_units, proposal}]``: only a
    PROPOSAL — the two instances are one unit that did not move, its two
    functions two memberships ``is_in_functional_unit`` — never a conversion:
    the user decides."""
    it = lang == "it"
    out: List[Dict[str, Any]] = []
    for e in graph.edges:
        if e.edge_type not in (CHANGE_EDGE, "changed_to"):
            continue
        latter, former = ((e.edge_source, e.edge_target) if e.edge_type == CHANGE_EDGE
                          else (e.edge_target, e.edge_source))
        ln, fn = graph.find_node_by_id(latter), graph.find_node_by_id(former)
        if not (_is_unit(ln) and _is_unit(fn)):
            continue
        types = {getattr(ln, "node_type", ""), getattr(fn, "node_type", "")}
        if types & set(DISPLACEMENT_ORIGIN_TYPES):
            continue
        l_name, f_name = getattr(ln, "name", latter), getattr(fn, "name", former)
        if _is_b_of(l_name, f_name):
            continue
        l_fus = [t for t in _targets_of(graph, latter, MEMBER_EDGE)
                 if is_functional_unit(graph.find_node_by_id(t))]
        f_fus = [t for t in _targets_of(graph, former, MEMBER_EDGE)
                 if is_functional_unit(graph.find_node_by_id(t))]
        proposal = (
            f"{l_name} ← {f_name}: nessun segno di spostamento (né «b» né posizione d'origine "
            f"USV/USD/RSF). Se l'unità non si è mossa, è una sola US: il cambio di funzione si dice "
            f"con due appartenenze is_in_functional_unit, non con il tratteggio. Decide l'utente."
            if it else
            f"{l_name} ← {f_name}: no sign of displacement (no «b», no USV/USD/RSF original "
            f"position). If the unit did not move it is one unit: the change of function is two "
            f"memberships is_in_functional_unit, not the dotted line. The user decides.")
        out.append({"edge_id": e.edge_id, "latter": latter, "former": former,
                    "latter_name": l_name, "former_name": f_name,
                    "latter_functional_units": l_fus, "former_functional_units": f_fus,
                    "proposal": proposal})
    return out


# ── MICRO-PT98 · the arrow of changed_from ──────────────────────────────────
#
# E.D., 22 Dec 2026: ``changed_from`` runs from the NEW position to the
# ORIGINAL one, everywhere — read as its name, «RSF 120b changed from USV/s
# 120», the sense of ``is_after``, of crm:P123i_resulted_from and of the chain
# between works (connections 1.6.80). An arc drawn the other way is found by
# the epochs of birth and PROPOSED for turning: never converted, neither at
# load nor at import; the user decides.

def _births(graph: Any) -> Dict[str, Tuple[float, str]]:
    """``{node_id: (start, epoch_id)}`` — the start of the EARLIEST epoch each
    node is born in (``has_first_epoch``), on the epochs' effective intervals
    (a sub-epoch restricted by its parent). A node without a dated first epoch
    is absent."""
    try:
        iv = graph.epoch_intervals(warnings=[])
    except Exception:  # noqa: BLE001 — a graph without the method: no reading
        iv = {}
    out: Dict[str, Tuple[float, str]] = {}
    for e in graph.edges:
        if e.edge_type != "has_first_epoch":
            continue
        start = (iv.get(e.edge_target) or {}).get("start")
        if start is None:
            continue
        cur = out.get(e.edge_source)
        if cur is None or float(start) < cur[0]:
            out[e.edge_source] = (float(start), e.edge_target)
    return out


def changed_from_reversed(graph: Any, *, lang: str = "en") -> List[Dict[str, Any]]:
    """The ``changed_from`` (or ``changed_to``) DRAWN THE OTHER WAY: the epochs
    of birth say that the node written as the NEW one (the source of a
    ``changed_from``) is OLDER than the one written as the ORIGINAL (its
    target). ``changed_from`` runs from the new position to the original one
    (connections 1.6.80, MICRO-PT98): such an arc reads «the Roman capital
    changed from the wall of the 5th century».

    Only a PROPOSAL — turn the arrow (:func:`turn_changed_from`) — never a
    conversion: the user decides. Silent when it cannot be decided: a node
    without a dated first epoch, or both born in epochs that start in the same
    year (the find of today and the USD of its collapse drawn in one epoch,
    the instances of one phase). A find carries the epoch of its finding or of
    its deposition, never of its making, so the SF found today in an ancient
    layer is never older than the original it changed from.

    ``[{edge_id, edge_type, new, original, new_name, original_name,
    new_epoch, original_epoch, new_start, original_start, proposal}]`` —
    ``new`` / ``original`` as WRITTEN (the source / target of a
    ``changed_from``, the other way round for ``changed_to``)."""
    it = lang == "it"
    births = _births(graph)
    out: List[Dict[str, Any]] = []
    for e in graph.edges:
        if e.edge_type not in (CHANGE_EDGE, "changed_to"):
            continue
        new, original = ((e.edge_source, e.edge_target) if e.edge_type == CHANGE_EDGE
                         else (e.edge_target, e.edge_source))
        bn, bo = births.get(new), births.get(original)
        if bn is None or bo is None or not bn[0] < bo[0]:
            continue
        nn, on = graph.find_node_by_id(new), graph.find_node_by_id(original)
        n_name = getattr(nn, "name", None) or new
        o_name = getattr(on, "name", None) or original
        ne, oe = graph.find_node_by_id(bn[1]), graph.find_node_by_id(bo[1])
        ne_name = getattr(ne, "name", None) or bn[1]
        oe_name = getattr(oe, "name", None) or bo[1]
        proposal = (
            f"{n_name} è scritta come cambiata da {o_name}, ma nasce prima ({ne_name}, {bn[0]:g}) "
            f"di {o_name} ({oe_name}, {bo[0]:g}). changed_from va dalla posizione nuova a quella "
            f"d'origine: girare la freccia ({o_name} cambiata da {n_name})? Decide l'utente."
            if it else
            f"{n_name} is written as changed from {o_name}, but it is born earlier ({ne_name}, "
            f"{bn[0]:g}) than {o_name} ({oe_name}, {bo[0]:g}). changed_from runs from the new "
            f"position to the original one: turn the arrow ({o_name} changed from {n_name})? "
            f"The user decides.")
        out.append({"edge_id": e.edge_id, "edge_type": e.edge_type,
                    "new": new, "original": original,
                    "new_name": n_name, "original_name": o_name,
                    "new_epoch": bn[1], "original_epoch": bo[1],
                    "new_start": bn[0], "original_start": bo[0],
                    "proposal": proposal})
    return out


def turn_changed_from(graph: Any, edge_id: str) -> Dict[str, Any]:
    """Turn the arrow of ONE ``changed_from`` (or ``changed_to``): the same
    edge — its id, its type, its attributes — with source and target swapped.
    The gesture :func:`changed_from_reversed` proposes; done only when asked.
    ``{edge_id, edge_type, source, target}`` as it is now. ``ValueError`` for
    an unknown id or another edge type."""
    edge = graph.find_edge_by_id(edge_id)
    if edge is None:
        raise ValueError(f"no edge {edge_id!r}")
    if edge.edge_type not in (CHANGE_EDGE, "changed_to"):
        raise ValueError(f"{edge_id!r} is a {edge.edge_type}, not a changed_from")
    attrs = dict(getattr(edge, "attributes", None) or {})
    src, tgt, et = edge.edge_source, edge.edge_target, edge.edge_type
    graph.remove_edge(edge_id)
    turned = graph.add_edge(edge_id, tgt, src, et)
    if attrs:
        turned.attributes = attrs
    return {"edge_id": edge_id, "edge_type": et, "source": tgt, "target": src}


# ── MICRO-PT40 · two functional units that are the same ──────────────────────
#
# E.D., 11 Dec 2026 («ok» to question 3 of the report of MICRO-PT35): in
# TempluMare_v14 each of the six rooms exists twice — the series of 23 Nov
# nested in TempluMare, the copy of 7 Dec left outside. Nothing tells which one
# is meant, so nothing is deleted: the coherence SAYS it.

def _declared_scale(node: Any) -> Optional[str]:
    """``data.scale`` as written (stripped), None when not said — not filtered
    by the vocabulary: two units that declare the same word are compared on it."""
    data = getattr(node, "data", None)
    value = data.get("scale") if isinstance(data, dict) else None
    return value.strip() if isinstance(value, str) and value.strip() else None


def _created_at(node: Any) -> Optional[str]:
    data = getattr(node, "data", None)
    value = data.get("created_at") if isinstance(data, dict) else None
    return value if isinstance(value, str) and value.strip() else None


def twins(graph: Any) -> List[Dict[str, Any]]:
    """The groups of TWIN functional units: two or more that have

    * the same name (stripped, case apart),
    * the same declared scale (``data.scale``; none = none),
    * the same MEMBERS — the units tagged into each (:func:`members`, not
      recursive): a functional unit nested in one is NOT compared (the «Lintel»
      of 23 Nov holds «Courtyard» too, its copy of 7 Dec does not, and they are
      the same lintel).

    A functional unit without a name is never a twin. ``[{name, scale, members,
    units: [{id, name, created_at, parents}]}]``: ``members`` the sorted ids
    the group shares, ``units`` the oldest first (``data.created_at``; one that
    does not say it last; then by id), ``parents`` the functional units each
    one is directly in (where it comes from). The groups by name. A reading:
    nothing is written, nothing is chosen."""
    groups: Dict[Tuple[str, str, Tuple[str, ...]], List[Dict[str, Any]]] = {}
    for fu in functional_units_of(graph):
        name = (fu.name or "").strip()
        if not name:
            continue
        scale = _declared_scale(fu)
        ms = tuple(sorted(members(graph, fu.node_id)))
        key = (name.casefold(), scale or "", ms)
        groups.setdefault(key, []).append({
            "id": fu.node_id, "name": name, "scale": scale, "members": list(ms),
            "created_at": _created_at(fu), "parents": parents(graph, fu.node_id)})
    out: List[Dict[str, Any]] = []
    for units in groups.values():
        if len(units) < 2:
            continue
        units.sort(key=lambda u: (u["created_at"] is None, u["created_at"] or "", u["id"]))
        first = units[0]
        out.append({"name": first["name"], "scale": first["scale"], "members": first["members"],
                    "units": [{k: u[k] for k in ("id", "name", "created_at", "parents")} for u in units]})
    out.sort(key=lambda g: (g["name"].casefold(), g["units"][0]["id"]))
    return out


# ── U3 · coherence ───────────────────────────────────────────────────────────

def coherence(graph: Any, *, chronology: Optional[Dict[str, Any]] = None,
              lang: str = "en") -> Dict[str, Any]:
    """The three checks of the functional reading (U3), computed:

    ``members_not_alive`` — ``[{unit, member, unit_life, member_life}]``: a
    member whose life does not meet the life of its unit (the Roman wall
    destroyed before the castle that claims it). A member or a unit without
    any date is not judged: it is listed in ``undated``.

    ``children_outside`` — ``[{child, parent, child_life, parent_life}]``: a
    functional unit whose life is not inside the life of the unit it is in.

    ``coverage`` — per epoch of the graph, ``{epoch_id: {name, alive, read,
    unread}}``: the units alive in the epoch (their life meets the epoch's
    interval), those read by a functional unit alive in that epoch of which
    they are members (recursively, through nested units), and the ids of the
    others. A MEASURE, not an error.

    ``obliteration_conflicts`` (MICRO-LG6, was ``visibility_conflicts``) —
    ``[{unit, kind, property_id, declared, start, end}]``: a declared
    obliteration outside the life of its unit, or against another declaration
    as strong (:func:`s3dgraphy.obliteration.obliteration_conflicts`); one
    warning each.

    ``obliteration_hints`` (MICRO-LG6) — ``[{kind, unit, start, end, by}]``:
    the physical cover read as a HINT only, never as a state and never as a
    warning — an obliteration declared where nothing more recent covers, a
    unit covered for which nobody declared anything, a member a container's
    window does not reach (:func:`s3dgraphy.obliteration.obliteration_hints`).

    ``twins`` (MICRO-PT40) — the groups of functional units that are the same
    (:func:`twins`: same name, same declared scale, same members; nested units
    not compared); one warning per group. Only said: nothing is deleted.

    ``heritage`` (MICRO-PT42) — :func:`s3dgraphy.heritage.heritage_coherence`:
    a valuation without target (or with more than one), a declaration that
    opens or closes no valuation, a crowned work inside a work that is not
    crowned; warnings only.

    ``warnings`` — one sentence per incoherence, in ``lang`` (en | it)."""
    chron = graph.chronology() if chronology is None else chronology
    it = lang == "it"
    out: Dict[str, Any] = {"members_not_alive": [], "children_outside": [],
                           "undated": [], "coverage": {}, "warnings": []}

    def name(nid: str) -> str:
        node = graph.find_node_by_id(nid)
        return getattr(node, "name", None) or nid

    fus = functional_units_of(graph)
    for fu in fus:
        fu_life = life(graph, fu.node_id, chronology=chron)
        for m in members(graph, fu.node_id):
            m_life = life(graph, m, chronology=chron)
            if is_functional_unit(graph.find_node_by_id(m)):
                continue
            inst = next((i for i in instances(graph, m, chronology=chron)
                         if i["functional_unit"] == fu.node_id), None)
            if inst is None or not inst["judged"]:
                out["undated"].append({"unit": fu.node_id, "member": m})
                continue
            if inst["interval"] is None:
                out["members_not_alive"].append({"unit": fu.node_id, "member": m,
                                                 "unit_life": fu_life, "member_life": m_life})
                out["warnings"].append(
                    (f"[funzionale] {name(m)} non è viva nella vita di {name(fu.node_id)} "
                     f"({_fmt(m_life)} contro {_fmt(fu_life)})") if it else
                    (f"[functional] {name(m)} is not alive in the life of {name(fu.node_id)} "
                     f"({_fmt(m_life)} against {_fmt(fu_life)})"))
        for p in parents(graph, fu.node_id):
            p_life = life(graph, p, chronology=chron)
            if fu_life == (None, None) or p_life == (None, None):
                continue
            if not _inside(fu_life, p_life):
                out["children_outside"].append({"child": fu.node_id, "parent": p,
                                                "child_life": fu_life, "parent_life": p_life})
                out["warnings"].append(
                    (f"[funzionale] {name(fu.node_id)} vive fuori dalla vita di {name(p)} "
                     f"({_fmt(fu_life)} contro {_fmt(p_life)})") if it else
                    (f"[functional] {name(fu.node_id)} lives outside the life of {name(p)} "
                     f"({_fmt(fu_life)} against {_fmt(p_life)})"))

    # coverage, per epoch
    from .nodes.epoch_node import EpochNode
    epochs = [n for n in graph.nodes if isinstance(n, EpochNode)]
    intervals = graph.epoch_intervals() if epochs else {}
    units = [n for n in graph.nodes if _is_unit(n)]
    unit_lives = {u.node_id: life(graph, u.node_id, chronology=chron) for u in units}
    unit_dated = {u.node_id: _dated(graph, u.node_id, chron) for u in units}
    fu_lives = {f.node_id: life(graph, f.node_id, chronology=chron) for f in fus}
    fu_members = {f.node_id: set(members(graph, f.node_id, recursive=True)) for f in fus}
    for ep in epochs:
        iv = intervals.get(ep.node_id) or {}
        ep_iv = (iv.get("start"), iv.get("end"))
        if ep_iv == (None, None):
            continue
        alive = [u for u, lf in unit_lives.items() if _alive_in(lf, unit_dated[u], ep_iv)]
        # MICRO-MF09 · the one rule (an epoch is its interval)
        live_fus = [f for f, lf in fu_lives.items() if span_horizons(lf, [ep_iv])]
        read_by = set()
        for f in live_fus:
            read_by |= fu_members[f]
        read = [u for u in alive if u in read_by]
        out["coverage"][ep.node_id] = {"name": ep.name, "interval": ep_iv,
                                       "alive": len(alive), "read": len(read),
                                       "unread": [u for u in alive if u not in read_by]}

    # MICRO-LG6 · the obliteration: its conflicts are warnings (outside the
    # life of the unit, two declarations as strong that disagree); the
    # physical cover is only a hint, listed and never said aloud
    from . import obliteration as _ob
    out["obliteration_conflicts"] = _ob.obliteration_conflicts(graph, chronology=chron)
    out["obliteration_hints"] = _ob.obliteration_hints(graph, chronology=chron)
    for c in out["obliteration_conflicts"]:
        where = _fmt((c.get("start"), c.get("end")))
        if c["kind"] == "outside_life":
            out["warnings"].append(
                (f"[obliterazione] {name(c['unit'])}: una finestra {c['declared']} ({where}) "
                 f"esce dalla vita dell'unità") if it else
                (f"[obliteration] {name(c['unit'])}: a window {c['declared']} ({where}) "
                 f"lies outside the life of the unit"))
        else:
            out["warnings"].append(
                (f"[obliterazione] {name(c['unit'])}: due dichiarazioni dicono {c['declared']} e "
                 f"{c.get('other')} in {where}") if it else
                (f"[obliteration] {name(c['unit'])}: two declarations say {c['declared']} and "
                 f"{c.get('other')} in {where}"))

    # MICRO-PT40 · two functional units that are the same: said, never deleted
    out["twins"] = twins(graph)
    for g in out["twins"]:
        n, k = len(g["members"]), len(g["units"])
        scale = g["scale"] or ("nessuna scala" if it else "no scale")
        out["warnings"].append(
            (f"[funzionale] {k} unità funzionali «{g['name']}» sono la stessa ({scale}, "
             f"{n} membri uguali): quale si intende lo decide l'utente") if it else
            (f"[functional] {k} functional units «{g['name']}» are the same ({scale}, "
             f"{n} identical members): which one is meant is the user's choice"))

    # MICRO-PT42 · the crown: a valuation that values nothing, a declaration
    # that opens or closes nothing, a crowned work in a work that is not —
    # warnings only (s3dgraphy.heritage.heritage_coherence)
    from .heritage import heritage_coherence
    out["heritage"] = heritage_coherence(graph, lang=lang)
    out["warnings"].extend(out["heritage"]["warnings"])
    return out


def _fmt(iv: Interval) -> str:
    s, e = iv
    return f"{'…' if s is None else _year(s)}–{'…' if e is None else _year(e)}"


def _year(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else str(v)


# ── D-LG14 · the presence ────────────────────────────────────────────────────

def _footprints(graph: Any, unit_id: str) -> List[str]:
    out = []
    for pid in _targets_of(graph, unit_id, "has_property"):
        p = graph.find_node_by_id(pid)
        if p is None or "footprint" not in (getattr(p, "property_type", None), getattr(p, "name", None)):
            continue
        value = getattr(p, "value", None)
        if isinstance(value, str) and value.strip():
            out.append(value)
    return out


def _geometry_proxies(graph: Any, unit_id: str) -> List[str]:
    return [pid for pid in _targets_of(graph, unit_id, "has_property")
            if "geometry" in (getattr(graph.find_node_by_id(pid), "property_type", None),
                              getattr(graph.find_node_by_id(pid), "name", None))]


def evidence(graph: Any, member_ids: Iterable[str]) -> str:
    """The degree of evidence of an identity made of these members: the
    STRONGEST a member gives (U5: «il bordo prende il colore più forte»);
    :data:`SYMBOL` when there is none."""
    found = {evidence_of_unit(graph.find_node_by_id(m)) for m in member_ids}
    for degree in EVIDENCE_DEGREES[:-1]:
        if degree in found:
            return degree
    return SYMBOL


def work_evidence(graph: Any, fu_id: str) -> str:
    """MICRO-PT96 (E.D., 22 Dec 2026) · the degree of evidence of a WORK: the
    strongest its members give, the members of its sub-works included —
    what the border of its frame (and of its node, closed) shows in the
    Matrix, read through ``node_styles.FunctionalUnitNodeGroup.
    evidence_modifiers``. :data:`SYMBOL` when no member is a unit."""
    return evidence(graph, members(graph, fu_id, recursive=True))


def presence(graph: Any, fu_id: str, horizon: Any = None, *,
             chronology: Optional[Dict[str, Any]] = None,
             proxy_footprints: Optional[Dict[str, Any]] = None,
             covering: Optional[Dict[str, bool]] = None) -> Dict[str, Any]:
    """The PRESENCE of an identity on an horizon (``crm:E93 Presence``, ``P195
    was a presence of`` the identity), COMPUTED, NEVER SAVED (D-LG14).

    ``horizon`` is an interval ``(start, end)``, a dict with ``start``/``end``
    (an horizon of :mod:`s3dgraphy.periodization`) or None (the whole life).

    ``{identity, name, scale, life, interval, members_alive, members_by_degree,
    evidence, footprint, footprint_parts, crs, proxies, sites, uses}``:
    ``interval`` the life ∩ the horizon (None when they do not meet: no
    presence); ``members_alive`` the units (recursively through the nested
    units) whose life meets the interval — an undated member counts when the
    identity is undated too; ``evidence`` the degree read from them (US →
    stratigraphic; only USD → documentary; only USV/s, USV/n → reconstructive;
    none → symbol); ``footprint`` the LOD0 footprint, the UNION of the
    footprints (``footprint`` property, WKT) of the members alive, as ONE
    (MULTI)POLYGON of their parts — a union of the parts, not a dissolve (no
    geometric engine in the core) — None when no member alive has one or the
    parts are in different frames; ``footprint_parts`` the members it comes
    from; ``proxies`` the ``geometry`` properties of the members alive (their
    proxies).

    MICRO-LG6 · ``members_obliterated`` (obliterated on the interval,
    declared or inherited), ``members_not_obliterated`` (the rest: nothing
    said, or partially obliterated — never «in view»: the absence says
    nothing), ``members_partially_obliterated``, ``member_obliteration``
    ``{id: obliterated | partially_obliterated | None}``,
    ``members_obliteration_uncertain`` (the change falls in the interval only
    through a scissor, a doubtful start) and ``obliteration_counts`` ``{alive,
    obliterated, partially_obliterated, not_said}``
    (:func:`s3dgraphy.obliteration.obliteration`). No state is derived from
    the stratigraphy. The membership does not change: an obliterated member
    is still a member (the buried ruin is still the ruin). ``covering`` is
    accepted and ignored (MICRO-LG4/LG5 callers).

    ``proxy_footprints`` (MICRO-MF04): ``{unit_id: {wkt, …}}`` — the LOD0
    outlines COMPUTED from the members' proxies
    (:func:`s3dgraphy.gis.proxy_footprint.proxy_footprints`); a member alive
    with no ``footprint`` property of its own (a positive unit may not carry
    one: its geometry is the proxy) gives the outline of its proxy."""
    from .geometry.wkt import WktError, polygon_to_wkt, wkt_to_polygons
    node = graph.find_node_by_id(fu_id)
    if not is_functional_unit(node):
        raise ValueError(f"{fu_id!r} is not a functional unit of this graph")
    chron = graph.chronology() if chronology is None else chronology
    if isinstance(horizon, dict):
        h: Interval = (horizon.get("start"), horizon.get("end"))
    elif horizon is None:
        h = (None, None)
    else:
        h = (horizon[0], horizon[1])
    fu_life = life(graph, fu_id, chronology=chron)
    share: Optional[float] = None
    if h == (None, None):
        interval: Optional[Interval] = fu_life
    elif fu_life == (None, None):
        interval = h
    else:
        # MICRO-MF09 · the one rule: present when the life touches the horizon
        got = span_horizons(fu_life, [h])
        interval = tuple(got[0]["interval"]) if got else None
        share = got[0]["share"] if got else None

    alive: List[str] = []
    if interval is not None:
        for m in members(graph, fu_id, recursive=True):
            m_life = life(graph, m, chronology=chron)
            if interval == (None, None):
                if m_life == (None, None):
                    alive.append(m)
                continue
            # the instance of the member in the identity (MICRO-LG3): its
            # life ∩ the identity's, met by the horizon — a member dated only
            # by its windows has open bounds
            if _alive_in(m_life, _dated(graph, m, chron), interval):
                alive.append(m)
    by_degree: Dict[str, List[str]] = {}
    for m in alive:
        d = evidence_of_unit(graph.find_node_by_id(m))
        if d:
            by_degree.setdefault(d, []).append(m)

    footprint, parts, crs = None, [], None
    polygons: List[Any] = []
    mixed = False
    for m in alive:
        literals = _footprints(graph, m)
        if not literals and proxy_footprints and m in proxy_footprints:
            computed = (proxy_footprints[m] or {}).get("wkt")
            literals = [computed] if isinstance(computed, str) and computed else []
        for literal in literals:
            try:
                c, _shape, polys = wkt_to_polygons(literal)
            except WktError:
                continue
            if crs is None:
                crs = c
            elif c != crs:
                mixed = True
            polygons.extend(polys)
            if m not in parts:
                parts.append(m)
    if polygons and not mixed:
        try:
            footprint = polygon_to_wkt(polygons, crs, max_vertices=None)
        except WktError:
            footprint = None
    proxies = [p for m in alive for p in _geometry_proxies(graph, m)]
    # MICRO-LG6 · the members alive split by their obliteration on the
    # interval: the ruin exists in the post-antique period, its members are
    # alive and obliterated (declared on the ruin, inherited by them)
    from . import obliteration as _ob
    member_obliteration: Dict[str, Optional[str]] = {}
    uncertain_ob: List[str] = []
    if interval is not None:
        v_interval = interval if interval != (None, None) else h
        owners = _ob._owners(graph)
        for m in alive:
            diary = (_ob.obliteration_windows(graph, m, chronology=chron, owners=owners)
                     if owners else {"windows": []})
            v = _ob.obliteration(graph, m, v_interval, chronology=chron, diary=diary)
            member_obliteration[m] = v["state"]
            if v["uncertain"] and v["state"]:
                uncertain_ob.append(m)
    obliterated = [m for m in alive if member_obliteration.get(m) == _ob.OBLITERATED]
    partial = [m for m in alive if member_obliteration.get(m) == _ob.PARTIALLY_OBLITERATED]
    obliteration_counts = {"alive": len(alive), "obliterated": len(obliterated),
                           "partially_obliterated": len(partial),
                           "not_said": len(alive) - len(obliterated) - len(partial)}
    return {"identity": fu_id, "name": node.name, "scale": scale_of(node),
            "life": fu_life, "interval": interval, "share": share, "members_alive": alive,
            "members_by_degree": by_degree,
            "members_obliterated": obliterated,
            "members_not_obliterated": [m for m in alive if m not in obliterated],
            "members_partially_obliterated": partial,
            "member_obliteration": member_obliteration,
            "members_obliteration_uncertain": uncertain_ob,
            "obliteration_counts": obliteration_counts,
            "evidence": evidence(graph, alive) if interval is not None else None,
            "footprint": footprint, "footprint_parts": parts,
            "crs": crs if not mixed else None, "proxies": proxies,
            "sites": sites_of_unit(graph, fu_id), "uses": uses(graph, fu_id)}


__all__ = [
    "MEMBER_EDGE", "CHANGE_EDGE", "TRANSFORMATION", "FUNCTIONAL_SCALES", "PATTERN_ROLES",
    "STRATIGRAPHIC", "DOCUMENTARY", "RECONSTRUCTIVE", "SYMBOL", "EVIDENCE_DEGREES",
    "DISPLACEMENT_ORIGIN_TYPES",
    "is_functional_unit", "functional_units_of", "scale_of", "role_of", "evidence_of_unit",
    "children", "parents", "members", "handles", "sites_of_unit",
    "ContainmentCycle", "scale_rank", "wider_scale", "pattern_descendants", "nesting_cycle",
    "nest_candidates", "nest", "containment_cycles",
    "transformations", "uses", "declared_life", "life", "instances", "coherence", "evidence",
    "work_evidence", "presence", "changed_from_to_review", "changed_from_reversed",
    "turn_changed_from",
    "span_horizons", "life_for_horizons", "horizons_of_life",
]
