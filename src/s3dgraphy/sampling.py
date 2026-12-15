"""The sample, the find and the bag — the graph operations of MICRO-DM1.

E.D., 15 Dec 2026, 15:25 (the rationale «campione, reperto, promemoria,
bozza», decisions 1 and 2). The grammar is in the datamodel (node datamodel
1.6.76, connections 1.6.72, em_qualia_types 1.6.27); this module only adds,
links and reads, so that StratiField's ``record_sample`` / ``record_find``,
EMStudio and the server write the same graph.

THE SAMPLE (:class:`~s3dgraphy.nodes.sample_node.SampleNode`, crmsci:S13) is a
node of its own, ``sampled_from`` the unit, the cut or the find (SF, RSF:
the residues in a vessel, the mortar on an element — MICRO-DM2) it was taken
from; never a virtual unit. The taking stays in the node: every statement is a PropertyNode reached by
``has_property`` (the date is ``absolute_time_start``), who took it is
``has_author``. The sampling group is a string the samples share
(``sampling_group``), the control sample a mark (``control_sample``): no group
node.

THE SINGLE FIND stays an SF (or an RSF): nothing new here but the two qualia
of the light field sheet, ``recovery_state`` (left in situ, lifted) and
``from_container`` (the bag a notable piece came out of).

THE BAG is not a node: it documents the unit. Each count is a PropertyNode
``finds_count`` ON THE UNIT, its value the number, with ``data.container``
(P031), ``data.find_class`` and ``data.find_part`` — the logic of the ICCD
Tabella Materiali (TMA), one record per unit and container.

Not here (MICRO-DM1 decisions 3 and 4): the «to do» reminder is a message of
the room (the server's), and «save as a draft» is the record status «from the
field» plus the missing-fields check — no new state.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

from .nodes.property_node import PropertyNode
from .nodes.sample_node import SampleNode

#: The edge from a sample to the unit, cut or find it was taken from (connections 1.6.72).
SAMPLED_FROM = "sampled_from"
#: The quale of the date of the taking (the grammar of the spatiotemporal entities).
TAKEN_ON = "absolute_time_start"
#: The qualia of the sample and of the finds (em_qualia_types 1.6.27).
PLANNED_ANALYSIS = "planned_analysis"
SAMPLING_GROUP = "sampling_group"
CONTROL_SAMPLE = "control_sample"
FINDS_COUNT = "finds_count"
FROM_CONTAINER = "from_container"
RECOVERY_STATE = "recovery_state"
RECOVERY_STATES = ("in_situ", "lifted")
#: The quantities of a sample and their units (em_qualia_types: weight, volume).
QUANTITIES = {"weight": ("kg", "g", "lb"), "volume": ("m3", "cm3", "l", "ml")}
#: The words that say a quantity was NOT measured (A42: «the weight has not been
#: measured, so leave that field blank»). The box stays EMPTY — no PropertyNode
#: of the quantity, whose value would be a word where a number is expected (a
#: PropertyNode's description mirrors its value: it cannot carry a comment) —
#: and the statement is written in the sample's ``observations``.
NOT_MEASURED = "not measured"
#: The classes a sample may be taken from (connections 1.6.72, allowed targets):
#: the unit, the cut and, since MICRO-DM2 (E.D. 15 Dec 2026), the find — real
#: matter only, never a virtual unit.
SAMPLE_SOURCES = ("StratigraphicUnit", "NegativeStratigraphicUnit",
                  "SpecialFindUnit", "ReusedSpecialFind")

Term = Union[str, Dict[str, Any]]


def _node(graph: Any, node_id: str) -> Any:
    return graph.find_node_by_id(node_id)


def _is_source(node: Any) -> bool:
    return node is not None and any(c.__name__ in SAMPLE_SOURCES for c in type(node).__mro__)


def _edge(graph: Any, source: str, target: str, edge_type: str) -> Any:
    eid = f"{source}__{edge_type}__{target}"
    for e in graph.edges:
        if e.edge_id == eid:
            return e
    return graph.add_edge(eid, source, target, edge_type)


def _property(graph: Any, owner_id: str, quale: str, value: Any, *, key: str = "",
              description: str = "", data: Optional[Dict[str, Any]] = None) -> PropertyNode:
    """A PropertyNode ``quale`` of ``owner_id`` (``<owner>.<quale>[.<key>]``),
    created or updated, tied by ``has_property``."""
    pid = f"{owner_id}.{quale}" + (f".{key}" if key else "")
    pn = _node(graph, pid)
    if pn is None:
        pn = PropertyNode(pid, quale, description=description, value=value,
                          property_type=quale, data=dict(data or {}))
        graph.add_node(pn)
    else:
        pn.value = value
        if description:
            pn.description = description
        pn.data.update(data or {})
    _edge(graph, owner_id, pid, "has_property")
    return pn


def _slug(text: Any) -> str:
    import re
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(text)).strip("_") or "x"


def _term(term: Term) -> Tuple[str, Dict[str, Any]]:
    """A term as the value (its label) and the data that carry the concept."""
    if isinstance(term, dict):
        label = str(term.get("label") or term.get("concept") or "")
        return label, {"concept": dict(term)}
    return str(term), {}


# ── the sample ──────────────────────────────────────────────────────────────

def add_sample(graph: Any, number: str, *, sampled_from: Iterable[str],
               node_id: Optional[str] = None, description: str = "",
               taken_on: Any = None, taken_by: Iterable[str] = (),
               position: Optional[str] = None, absolute_position: Any = None,
               elevation: Optional[float] = None, orientation: Any = None,
               weight: Optional[Tuple[float, str]] = None,
               volume: Optional[Tuple[float, str]] = None,
               not_measured: Iterable[str] = (), material: Optional[Term] = None,
               planned_analysis: Iterable[Term] = (), sampling_group: Optional[str] = None,
               control: bool = False, observations: Optional[str] = None) -> SampleNode:
    """Add a sample ``number`` (S041) taken from the units, cuts or finds
    ``sampled_from`` (at least one). Every other argument is a statement of
    the taking, written as a PropertyNode of the sample (never in ``data``):

    * ``taken_on`` → ``absolute_time_start`` (an ISO date); ``taken_by`` →
      ``has_author`` towards AuthorNodes;
    * ``position`` (words) · ``absolute_position`` · ``elevation`` ·
      ``orientation`` (the marked top and north of an oriented block);
    * ``weight`` / ``volume`` as ``(value, unit)`` — the unit one of
      :data:`QUANTITIES`; a quantity named in ``not_measured`` gets no
      PropertyNode (the box stays empty) and the sample's ``observations``
      say «weight not measured»;
    * ``material`` (``material_type``), ``planned_analysis`` (terms of
      em-sample-analysis: a key or ``{concept, label}``, one PropertyNode
      each), ``sampling_group`` (the string the group shares), ``control``
      (``control_sample`` = true), ``observations``.

    Returns the node. Raises ``KeyError`` when a source is not a unit, a cut or a find
    (a virtual unit is refused)."""
    sources = list(sampled_from)
    if not sources:
        raise ValueError("a sample is sampled_from at least one unit, cut or find")
    for uid in sources:
        if not _is_source(_node(graph, uid)):
            raise KeyError(f"{uid!r} is not a stratigraphic unit, a cut or a find "
                           f"({', '.join(SAMPLE_SOURCES)})")
    authors = list(taken_by)
    for aid in authors:
        if type(_node(graph, aid)).__name__ not in ("AuthorNode", "AuthorAINode"):
            raise KeyError(f"{aid!r} is not an author")
    sid = node_id or f"sample_{_slug(number)}"
    if _node(graph, sid) is not None:
        raise ValueError(f"a node {sid!r} already exists")
    sample = SampleNode(sid, name=str(number), description=description)
    graph.add_node(sample)
    for uid in sources:
        _edge(graph, sid, uid, SAMPLED_FROM)
    for aid in authors:
        _edge(graph, sid, aid, "has_author")
    if taken_on is not None:
        _property(graph, sid, TAKEN_ON, taken_on)
    if position:
        _property(graph, sid, "position", position)
    if absolute_position is not None:
        _property(graph, sid, "absolute_position", absolute_position)
    if elevation is not None:
        _property(graph, sid, "elevation", elevation, data={"units": "m"})
    if orientation is not None:
        _property(graph, sid, "orientation", orientation)
    skipped = [q for q in not_measured]
    for q in skipped:
        if q not in QUANTITIES:
            raise ValueError(f"not_measured names {q!r}; the quantities are {tuple(QUANTITIES)}")
    for quale, given in (("weight", weight), ("volume", volume)):
        if given is not None:
            if quale in skipped:
                raise ValueError(f"{quale} is given and said not measured")
            value, unit = given
            if unit not in QUANTITIES[quale]:
                raise ValueError(f"{quale} unit must be one of {QUANTITIES[quale]}, got {unit!r}")
            _property(graph, sid, quale, value, data={"units": unit})
    said = [f"{q} {NOT_MEASURED}" for q in skipped]
    if said:
        observations = "; ".join(said + ([observations] if observations else []))
    if material is not None:
        label, data = _term(material)
        _property(graph, sid, "material_type", label, data=data)
    for term in planned_analysis:
        add_planned_analysis(graph, sid, term)
    if sampling_group:
        _property(graph, sid, SAMPLING_GROUP, str(sampling_group))
    if control:
        _property(graph, sid, CONTROL_SAMPLE, True)
    if observations:
        _property(graph, sid, "observations", observations)
    return sample


def add_planned_analysis(graph: Any, sample_id: str, term: Term) -> PropertyNode:
    """One more analysis the sample is meant for (``planned_analysis``,
    repeatable): a key of em-sample-analysis or ``{concept, label}``."""
    if not isinstance(_node(graph, sample_id), SampleNode):
        raise KeyError(f"{sample_id!r} is not a sample")
    label, data = _term(term)
    key = term.get("concept", label) if isinstance(term, dict) else label
    return _property(graph, sample_id, PLANNED_ANALYSIS, label,
                     key=_slug(str(key).rstrip("/").rsplit("/", 1)[-1]), data=data)


def samples(graph: Any) -> List[SampleNode]:
    """Every sample of the graph."""
    return [n for n in graph.nodes if isinstance(n, SampleNode)]


def sources_of(graph: Any, sample_id: str) -> List[str]:
    """The units, cuts and finds a sample was taken from (``sampled_from``)."""
    return [e.edge_target for e in graph.edges
            if e.edge_source == sample_id and e.edge_type == SAMPLED_FROM]


def samples_from(graph: Any, unit_id: str) -> List[SampleNode]:
    """The samples taken from a unit, a cut or a find."""
    ids = {e.edge_source for e in graph.edges
           if e.edge_target == unit_id and e.edge_type == SAMPLED_FROM}
    return [n for n in samples(graph) if n.node_id in ids]


def properties_of(graph: Any, node_id: str, quale: str) -> List[PropertyNode]:
    """The PropertyNodes ``quale`` of a node, by ``has_property``."""
    out = []
    for e in graph.edges:
        if e.edge_source == node_id and e.edge_type == "has_property":
            pn = _node(graph, e.edge_target)
            if isinstance(pn, PropertyNode) and (pn.property_type or pn.name) == quale:
                out.append(pn)
    return out


def sampling_group_of(graph: Any, sample_id: str) -> Optional[str]:
    """The sampling group of a sample, or None."""
    found = properties_of(graph, sample_id, SAMPLING_GROUP)
    return str(found[0].value) if found and found[0].value not in (None, "") else None


def is_control(graph: Any, sample_id: str) -> bool:
    """Whether the sample carries the mark «control sample»."""
    return any(p.value in (True, "true", "True", 1) for p in
               properties_of(graph, sample_id, CONTROL_SAMPLE))


def samples_in_group(graph: Any, group: str) -> List[SampleNode]:
    """The samples that share a sampling group — read from the string, there is
    no group node."""
    return [s for s in samples(graph) if sampling_group_of(graph, s.node_id) == str(group)]


def link_to_group_of(graph: Any, sample_id: str, other_id: str) -> str:
    """«Link it to the same sampling group as S044» (A41): the sample takes the
    group of the other one, which must have one. Returns the group."""
    group = sampling_group_of(graph, other_id)
    if group is None:
        raise ValueError(f"{other_id!r} has no sampling group to share")
    _property(graph, sample_id, SAMPLING_GROUP, group)
    return group


# ── the single find ─────────────────────────────────────────────────────────

def set_recovery_state(graph: Any, find_id: str, state: str) -> PropertyNode:
    """Left in situ or lifted (``recovery_state``) — not the way it lay."""
    if state not in RECOVERY_STATES:
        raise ValueError(f"state must be one of {RECOVERY_STATES}, got {state!r}")
    return _property(graph, find_id, RECOVERY_STATE, state)


def set_from_container(graph: Any, find_id: str, container: str) -> PropertyNode:
    """The bag a notable piece taken out of it as an SF came from
    (``from_container``): a property, the bag is not a node."""
    return _property(graph, find_id, FROM_CONTAINER, str(container))


def from_container(graph: Any, find_id: str) -> Optional[str]:
    """The bag a find came from, or None."""
    found = properties_of(graph, find_id, FROM_CONTAINER)
    return str(found[0].value) if found and found[0].value else None


# ── the bag ─────────────────────────────────────────────────────────────────

def add_count(graph: Any, unit_id: str, container: str, count: int, *,
              find_class: Optional[str] = None, find_part: Optional[str] = None) -> PropertyNode:
    """A count of a bag (``finds_count``) on the unit it documents: «P031,
    pottery, rims: 2». ``find_class`` / ``find_part`` are keys of em-find-class
    / em-find-part; no part = the total of the class. The same container,
    class and part again replace the count. A count carries no comment (a
    PropertyNode's description mirrors its value): a note on the bag — «one
    shows possible cut marks» — is said in the unit's observations, or the
    piece becomes a find of its own (:func:`find_out_of_bag`)."""
    if _node(graph, unit_id) is None:
        raise KeyError(unit_id)
    if int(count) < 0:
        raise ValueError("a count is not negative")
    data = {"container": str(container), "units": "n"}
    if find_class:
        data["find_class"] = str(find_class)
    if find_part:
        data["find_part"] = str(find_part)
    key = ".".join(_slug(x) for x in (container, find_class or "all", find_part or "all"))
    return _property(graph, unit_id, FINDS_COUNT, int(count), key=key, data=data)


def bag(graph: Any, unit_id: str, container: str) -> List[Dict[str, Any]]:
    """The counts of one container of a unit, as rows
    ``{find_class, find_part, count}``."""
    return [row for row in bags(graph, unit_id).get(str(container), [])]


def bags(graph: Any, unit_id: str) -> Dict[str, List[Dict[str, Any]]]:
    """The counts of a unit by container: ``{container: [rows]}``."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    for pn in properties_of(graph, unit_id, FINDS_COUNT):
        d = pn.data or {}
        out.setdefault(str(d.get("container") or ""), []).append({
            "find_class": d.get("find_class"), "find_part": d.get("find_part"),
            "count": pn.value})
    for rows in out.values():
        rows.sort(key=lambda r: (str(r["find_class"] or ""), r["find_part"] is not None,
                                 str(r["find_part"] or "")))
    return out


def find_out_of_bag(graph: Any, unit_id: str, container: str, find_id: str, *,
                    name: str = "", description: str = "", node_type: str = "SF") -> Any:
    """A notable piece comes out of a bag and becomes a find of its own: an SF
    (or RSF) ``is_part_of`` the unit, which declares the bag it came from
    (``from_container``). The bag's counts are not touched: whether the piece
    is still counted there is the recorder's to say. Returns the find."""
    from .nodes.stratigraphic_node import ReusedSpecialFind, SpecialFindUnit
    if _node(graph, unit_id) is None:
        raise KeyError(unit_id)
    cls = {"SF": SpecialFindUnit, "RSF": ReusedSpecialFind}.get(node_type)
    if cls is None:
        raise ValueError("node_type must be SF or RSF")
    find = cls(node_id=find_id, name=name or find_id, description=description)
    graph.add_node(find)
    _edge(graph, find_id, unit_id, "is_part_of")
    set_from_container(graph, find_id, container)
    return find


__all__ = [
    "SAMPLED_FROM", "TAKEN_ON", "PLANNED_ANALYSIS", "SAMPLING_GROUP", "CONTROL_SAMPLE",
    "FINDS_COUNT", "FROM_CONTAINER", "RECOVERY_STATE", "RECOVERY_STATES", "QUANTITIES",
    "NOT_MEASURED", "SAMPLE_SOURCES",
    "add_sample", "add_planned_analysis", "samples", "sources_of", "samples_from",
    "properties_of", "sampling_group_of", "is_control", "samples_in_group",
    "link_to_group_of", "set_recovery_state", "set_from_container", "from_container",
    "add_count", "bag", "bags", "find_out_of_bag",
]
