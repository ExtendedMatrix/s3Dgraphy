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

THE SINGLE FIND stays an SF (or an RSF): nothing new here but the quale of
the light field sheet ``recovery_state`` (left in situ, lifted) and the bag a
notable piece came out of (``taken_out_of``, below).

THE BAG IS A NODE (E.D., 23 Dec 2026, replacing decision 2 of 15 Dec 2026):
a :class:`~s3dgraphy.nodes.finds_bag_node.FindsBagNode` whose name is the
bag's number as written (P031), ``collected_from`` the unit (connections
1.6.81). Each count is a PropertyNode ``finds_count`` OF THE BAG, its value the
number, with ``data.find_class`` and ``data.find_part`` — the logic of the
ICCD Tabella Materiali (TMA). A find taken out of a bag is ``taken_out_of``
it. A photograph of the bag reaches it by ``has_linked_resource``.

THE OLD MODEL (nodes 1.6.75–1.6.83: counts on the unit with
``data.container``, the find's property ``from_container``) is read once by
:func:`migrate_bags`, which makes the bag nodes and moves counts and finds
onto them (exposed as ``s3dgraphy.api.migrate_bags``).

Not here (MICRO-DM1 decisions 3 and 4): the «to do» reminder is a message of
the room (the server's), and «save as a draft» is the record status «from the
field» plus the missing-fields check — no new state.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

from .nodes.finds_bag_node import FindsBagNode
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
#: The quale of the old model (em_qualia_types 1.6.27, superseded in 1.6.36):
#: read by :func:`migrate_bags` and :func:`from_container`, never written.
FROM_CONTAINER = "from_container"
#: The edges of the bag (connections 1.6.81).
COLLECTED_FROM = "collected_from"
TAKEN_OUT_OF = "taken_out_of"
#: The classes a bag may be collected from (connections 1.6.81, allowed targets).
BAG_SOURCES = ("StratigraphicUnit", "NegativeStratigraphicUnit")
#: The classes that may be taken out of a bag (allowed sources of taken_out_of).
BAG_FINDS = ("SpecialFindUnit", "ReusedSpecialFind")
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
                  "SpecialFindUnit", "ReusedSpecialFind",
                  # connections 1.6.101 (MICRO-PYA13, E.D. 1 Jan 2027): the OBSERVED
                  # component, COMP and its series serCOMP — the mortar of the binder;
                  # never the documentary one (COMPD, serCOMPD, not a ComponentUnit)
                  "ComponentUnit")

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


def set_property(graph: Any, owner_id: str, quale: str, value: Any, *, key: str = "",
                 description: str = "", data: Optional[Dict[str, Any]] = None) -> PropertyNode:
    """A PropertyNode ``quale`` of ``owner_id`` (``<owner>.<quale>[.<key>]``),
    created or updated, tied by ``has_property`` — a property written the way
    this module writes those of a sample, a find or a bag: one node per
    quale (and ``key``), the same id again updates it.

    Public since the MICRO «il diario e tre difetti» (E.D. 15 Dec 2026), so
    that whoever writes the material, the measurements or the state of
    conservation of a find does not cross an underscore to write it the right
    way. ``_property`` stays as its alias. A term in ``data["concept"]`` becomes
    the relation to its concept (:mod:`s3dgraphy.terms`)."""
    from .terms import clear_term, convert
    pid = f"{owner_id}.{quale}" + (f".{key}" if key else "")
    pn = _node(graph, pid)
    if pn is None:
        pn = PropertyNode(pid, quale, description=description, value=value,
                          property_type=quale, data=dict(data or {}))
        graph.add_node(pn)
    else:
        pn.value = value
        if description:
            pn.write_reason(description)        # the value stays the value
        if (data or {}).get("concept"):
            clear_term(pn, graph)
        pn.data.update(data or {})
    convert(graph, pn)                          # the term is a relation
    _edge(graph, owner_id, pid, "has_property")
    return pn


#: the name the module used before the property had a public one
_property = set_property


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
            raise KeyError(f"{uid!r} is not a stratigraphic unit, a cut, a find or an observed component "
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
    """Left in situ or lifted (``recovery_state``) — not the way it lay.

    The state of recovery is of a MOVABLE object: an SF. An RSF is fixed by
    definition — put back on purpose in a stable unit, a spolium in a wall —
    and lifting it would mean taking the wall down: refused, with the reason
    (MICRO «il diario e tre difetti», E.D. 15 Dec 2026). Anything that is not
    a find is refused as well."""
    if state not in RECOVERY_STATES:
        raise ValueError(f"state must be one of {RECOVERY_STATES}, got {state!r}")
    find = _node(graph, find_id)
    if _is_a(find, ("ReusedSpecialFind",)):
        raise ValueError(f"{find_id!r} is an RSF: it is fixed where it is — put back on purpose "
                         f"in a stable unit, a spolium in a wall — so it is neither left in situ "
                         f"nor lifted: the state of recovery is of a movable object (an SF)")
    if not _is_a(find, ("SpecialFindUnit",)):
        raise KeyError(f"{find_id!r} is not a find (SF): the state of recovery is of a movable object")
    return _property(graph, find_id, RECOVERY_STATE, state)


def _is_a(node: Any, names: Sequence[str]) -> bool:
    return node is not None and any(c.__name__ in names for c in type(node).__mro__)


def _units_of_find(graph: Any, find_id: str) -> List[str]:
    """The units a find ``is_part_of`` that can fill a bag."""
    return [e.edge_target for e in graph.edges
            if e.edge_source == find_id and e.edge_type == "is_part_of"
            and _is_a(_node(graph, e.edge_target), BAG_SOURCES)]


def _check_container(container: Any) -> None:
    """A piece that comes OUT of a bag needs a bag: no container (empty,
    blank, None) is refused before anything is written. Without a bag it is
    another story, which the caller builds with the classes (SpecialFindUnit,
    ReusedSpecialFind) — not a find out of a bag that does not exist."""
    if container is None or not str(container).strip():
        raise ValueError("a find out of a bag needs the bag: say its number as written "
                         "(or its id); a find that comes from no bag is made with its class "
                         "(SpecialFindUnit, ReusedSpecialFind), not with this function")


def set_from_container(graph: Any, find_id: str, container: str, *,
                       unit_id: Optional[str] = None) -> FindsBagNode:
    """The bag a notable piece was taken out of: the find is ``taken_out_of``
    the bag node (connections 1.6.81). ``container`` is a bag's id or its name
    as written (P031); a name is looked up among the bags of ``unit_id`` or,
    when not given, of the unit the find ``is_part_of``, and the bag is made
    when that unit has none of that name. A find comes out of one bag: the
    edge replaces any earlier one. Returns the bag.

    Changed (E.D. 23 Dec 2026): until then this wrote the property
    ``from_container`` and returned it."""
    find = _node(graph, find_id)
    if not _is_a(find, BAG_FINDS):
        raise KeyError(f"{find_id!r} is not a find (SF, RSF)")
    _check_container(container)
    the_bag = _node(graph, str(container))
    if not isinstance(the_bag, FindsBagNode):
        units = [unit_id] if unit_id else _units_of_find(graph, find_id)
        if not units:
            raise ValueError(f"{find_id!r} is part of no unit: say unit_id to find bag {container!r}")
        the_bag = add_bag(graph, units[0], str(container))
    stale = [e.edge_id for e in graph.edges
             if e.edge_source == find_id and e.edge_type == TAKEN_OUT_OF
             and e.edge_target != the_bag.node_id]
    if stale:
        graph.remove_edges(stale)
    _edge(graph, find_id, the_bag.node_id, TAKEN_OUT_OF)
    return the_bag


def bag_of(graph: Any, find_id: str) -> Optional[FindsBagNode]:
    """The bag node a find was taken out of, or None."""
    for e in graph.edges:
        if e.edge_source == find_id and e.edge_type == TAKEN_OUT_OF:
            node = _node(graph, e.edge_target)
            if isinstance(node, FindsBagNode):
                return node
    return None


def from_container(graph: Any, find_id: str) -> Optional[str]:
    """The NAME of the bag a find came from, or None — read from the edge
    ``taken_out_of`` and, on a graph of the old model not yet migrated, from
    the property ``from_container``."""
    the_bag = bag_of(graph, find_id)
    if the_bag is not None:
        return str(the_bag.name)
    found = properties_of(graph, find_id, FROM_CONTAINER)
    return str(found[0].value) if found and found[0].value else None


# ── the bag ─────────────────────────────────────────────────────────────────

def bag_id_for(unit_id: str, name: str) -> str:
    """The id a bag takes when none is given: ``<unit>.bag.<name>``."""
    return f"{unit_id}.bag.{_slug(name)}"


def bags_of(graph: Any, unit_id: str) -> List[FindsBagNode]:
    """The bag nodes ``collected_from`` a unit, in the order of their edges."""
    out: List[FindsBagNode] = []
    for e in graph.edges:
        if e.edge_target == unit_id and e.edge_type == COLLECTED_FROM:
            node = _node(graph, e.edge_source)
            if isinstance(node, FindsBagNode) and node not in out:
                out.append(node)
    return out


def find_bag(graph: Any, unit_id: str, name: str) -> Optional[FindsBagNode]:
    """The bag of a unit with that name (as written, spaces trimmed), or None."""
    wanted = " ".join(str(name).split())
    for node in bags_of(graph, unit_id):
        if " ".join(str(node.name).split()) == wanted:
            return node
    return None


def unit_of_bag(graph: Any, bag_id: str) -> Optional[str]:
    """The unit a bag was collected from, or None."""
    for e in graph.edges:
        if e.edge_source == bag_id and e.edge_type == COLLECTED_FROM:
            return e.edge_target
    return None


def add_bag(graph: Any, unit_id: str, name: str, *, node_id: Optional[str] = None,
            description: str = "") -> FindsBagNode:
    """The bag ``name`` (its number as written: P031) of a unit — a
    :class:`FindsBagNode` ``collected_from`` the unit. The same name again
    gives the same bag (a description, when said, is updated)."""
    unit = _node(graph, unit_id)
    if unit is None:
        raise KeyError(unit_id)
    if not _is_a(unit, BAG_SOURCES):
        raise ValueError(f"a bag is collected from a unit or a cut ({', '.join(BAG_SOURCES)}), "
                         f"not from a {type(unit).__name__}")
    if not str(name).strip():
        raise ValueError("a bag has a name: its number as written on it")
    found = find_bag(graph, unit_id, name)
    if found is not None:
        if description:
            found.description = description
        return found
    the_bag = FindsBagNode(node_id or bag_id_for(unit_id, name), name=str(name).strip(),
                           description=description)
    graph.add_node(the_bag)
    _edge(graph, the_bag.node_id, unit_id, COLLECTED_FROM)
    return the_bag


def _resolve_bag(graph: Any, unit_id: Optional[str], container: str) -> FindsBagNode:
    """A bag given by its id, or by its name among the bags of ``unit_id``
    (made when missing)."""
    node = _node(graph, str(container))
    if isinstance(node, FindsBagNode):
        return node
    if unit_id is None:
        raise KeyError(f"{container!r} is not a bag: say the unit to name it")
    return add_bag(graph, unit_id, str(container))


def _count_of(graph: Any, bag_id: str, find_class: Optional[str],
              find_part: Optional[str], concept: Optional[str] = None) -> Optional[PropertyNode]:
    for pn in properties_of(graph, bag_id, FINDS_COUNT):
        d = pn.data or {}
        if (d.get("find_class") or None) == (find_class or None) and \
                (d.get("find_part") or None) == (find_part or None) and \
                _typology(pn, graph) == (concept or None):
            return pn
    return None


def _typology(pn: Any, graph: Any) -> Optional[str]:
    """The concept of what a count counts (its term), or None."""
    from .terms import term_of
    return (term_of(pn, graph) or {}).get("concept")


def add_count(graph: Any, unit_id: Optional[str], container: str, count: int, *,
              find_class: Optional[str] = None, find_part: Optional[str] = None,
              concept: Optional[Dict[str, Any]] = None) -> PropertyNode:
    """A count of a bag (``finds_count``) on the BAG: «P031, pottery, rims: 2».
    ``container`` is the bag's name as written (made, ``collected_from`` the
    unit, when the unit has no bag of that name) or a bag's id (then
    ``unit_id`` may be None). ``find_class`` / ``find_part`` are keys of
    em-find-class / em-find-part; no part = the total of the class. ``concept``
    is the typology inside the class (a term, :func:`s3dgraphy.terms.make_term`:
    «cooking ware»). The same bag, class, part and concept again replace the count. A count carries no comment (a
    PropertyNode's description mirrors its value): a note on the bag is said
    in the bag's observations, or the piece becomes a find of its own
    (:func:`find_out_of_bag`)."""
    if unit_id is not None and _node(graph, unit_id) is None:
        raise KeyError(unit_id)
    if int(count) < 0:
        raise ValueError("a count is not negative")
    the_bag = _resolve_bag(graph, unit_id, container)
    existing = _count_of(graph, the_bag.node_id, find_class, find_part,
                         (concept or {}).get("concept"))
    if existing is not None:
        existing.value = int(count)
        return existing
    data: Dict[str, Any] = {"units": "n"}
    if find_class:
        data["find_class"] = str(find_class)
    if find_part:
        data["find_part"] = str(find_part)
    if concept:
        data["concept"] = dict(concept)
    key = ".".join(_slug(x) for x in (find_class or "all", find_part or "all")
                   + ((concept["concept"],) if concept else ()))
    return _property(graph, the_bag.node_id, FINDS_COUNT, int(count), key=key, data=data)


def bag_counts(graph: Any, bag_id: str) -> List[Dict[str, Any]]:
    """The counts of one bag node, as rows ``{find_class, find_part, count}``
    (the total of a class first, then its parts), with ``concept`` (the term)
    on a count that says its typology."""
    from .terms import term_of
    rows = []
    for pn in properties_of(graph, bag_id, FINDS_COUNT):
        d = pn.data or {}
        row = {"find_class": d.get("find_class"), "find_part": d.get("find_part"),
               "count": pn.value}
        term = term_of(pn, graph)
        rows.append({**row, "concept": term} if term else row)
    rows.sort(key=lambda r: (str(r["find_class"] or ""), r["find_part"] is not None,
                             str(r["find_part"] or "")))
    return rows


def sum_counts(graphs: Any, *, find_class: Optional[str] = None, find_part: Optional[str] = None,
               concept: Optional[str] = None) -> Dict[str, Any]:
    """How many finds the bags of a graph (or of several: a list of graphs)
    hold: «how many rims of cooking ware» is ``find_part="rim"`` with the
    ``concept`` (a URI) of cooking ware. What is not asked is not a condition.

    ``{total, counts, not_numbers}``: ``counts`` how many PropertyNodes were
    added, ``not_numbers`` the values that are not numbers («10-50»), listed and
    never added. When no part is asked, the total of a class (a count with no
    part) stands for its parts in the same bag, which are not added again."""
    total, used, words = 0, 0, []
    for graph in graphs if isinstance(graphs, (list, tuple)) else [graphs]:
        for bag_node in (n for n in graph.nodes if isinstance(n, FindsBagNode)):
            groups: Dict[Any, List[Dict[str, Any]]] = {}
            for row in bag_counts(graph, bag_node.node_id):
                uri = (row.get("concept") or {}).get("concept")
                if (find_class and row["find_class"] != find_class) or (
                        find_part and row["find_part"] != find_part) or (
                        concept and uri != concept):
                    continue
                groups.setdefault((row["find_class"], uri), []).append(row)
            for rows in groups.values():
                whole = [r for r in rows if not r["find_part"]]
                for row in whole or rows:
                    try:
                        number = float(row["count"])
                    except (TypeError, ValueError):
                        words.append(row["count"])
                        continue
                    total, used = total + number, used + 1
    return {"total": int(total) if float(total).is_integer() else total,
            "counts": used, "not_numbers": words}


def bag(graph: Any, unit_id: str, container: str) -> List[Dict[str, Any]]:
    """The counts of one bag of a unit (by its name), as rows
    ``{find_class, find_part, count}``."""
    found = find_bag(graph, unit_id, container)
    return bag_counts(graph, found.node_id) if found is not None else []


def bags(graph: Any, unit_id: str) -> Dict[str, List[Dict[str, Any]]]:
    """The counts of a unit by bag: ``{bag name: [rows]}``."""
    return {str(b.name): bag_counts(graph, b.node_id) for b in bags_of(graph, unit_id)}


def find_out_of_bag(graph: Any, unit_id: str, container: str, find_id: str, *,
                    name: str = "", description: str = "", node_type: str = "SF") -> Any:
    """A notable piece comes out of a bag and becomes a find of its own: an SF
    (or RSF) ``is_part_of`` the unit and ``taken_out_of`` the bag (made when
    the unit has no bag of that name). The bag's counts are not touched:
    whether the piece is still counted there is the recorder's to say.
    Returns the find."""
    from .nodes.stratigraphic_node import ReusedSpecialFind, SpecialFindUnit
    if _node(graph, unit_id) is None:
        raise KeyError(unit_id)
    _check_container(container)
    cls = {"SF": SpecialFindUnit, "RSF": ReusedSpecialFind}.get(node_type)
    if cls is None:
        raise ValueError("node_type must be SF or RSF")
    the_bag = _resolve_bag(graph, unit_id, container)
    find = cls(node_id=find_id, name=name or find_id, description=description)
    graph.add_node(find)
    _edge(graph, find_id, unit_id, "is_part_of")
    set_from_container(graph, find_id, the_bag.node_id)
    return find


# ── from the old model ──────────────────────────────────────────────────────

def _owners(graph: Any, pn_id: str) -> List[Tuple[str, str]]:
    """``(owner id, edge id)`` of every ``has_property`` towards a PropertyNode."""
    return [(e.edge_source, e.edge_id) for e in graph.edges
            if e.edge_target == pn_id and e.edge_type == "has_property"]


def needs_bag_migration(graph: Any) -> bool:
    """Whether the graph still carries the old model of the bag: a
    ``finds_count`` on something that is not a bag, or a ``from_container``."""
    for pn in graph.nodes:
        if not isinstance(pn, PropertyNode):
            continue
        quale = pn.property_type or pn.name
        if quale == FROM_CONTAINER:
            return True
        if quale == FINDS_COUNT and any(
                not isinstance(_node(graph, o), FindsBagNode) for o, _ in _owners(graph, pn.node_id)):
            return True
    return False


def migrate_bags(graph: Any) -> Dict[str, Any]:
    """Turn a graph of the OLD model of the bag (nodes 1.6.75–1.6.83) into the
    new one, once (E.D., 23 Dec 2026):

    * every ``finds_count`` on a unit with ``data.container`` MOVES to the bag
      of that name (made, ``collected_from`` the unit, when missing): the
      same PropertyNode, so its id and its paradata stay, re-tied by
      ``has_property`` from the bag, without ``data.container``;
    * every ``from_container`` of a find becomes the edge ``taken_out_of``
      towards the bag of that name of the unit the find ``is_part_of``, and
      the property is removed.

    Nothing is invented: a count without a container, a count on something
    that cannot fill a bag, a find part of no unit are LEFT as they are and
    listed in ``left``. Idempotent: a second run finds nothing to do.

    Returns ``{"bags_created": [ids], "counts_moved": n, "finds_linked": n,
    "left": [{"node": id, "why": text}]}``."""
    report: Dict[str, Any] = {"bags_created": [], "counts_moved": 0,
                              "finds_linked": 0, "left": []}
    before = {n.node_id for n in graph.nodes if isinstance(n, FindsBagNode)}
    for pn in [n for n in graph.nodes if isinstance(n, PropertyNode)
               and (n.property_type or n.name) == FINDS_COUNT]:
        for owner_id, edge_id in _owners(graph, pn.node_id):
            owner = _node(graph, owner_id)
            if isinstance(owner, FindsBagNode):
                continue
            container = str((pn.data or {}).get("container") or "").strip()
            if not container:
                report["left"].append({"node": pn.node_id, "why": "a count with no container: "
                                       "which bag is not said"})
                continue
            if not _is_a(owner, BAG_SOURCES):
                report["left"].append({"node": pn.node_id, "why": f"a count on a "
                                       f"{type(owner).__name__}, which fills no bag"})
                continue
            the_bag = add_bag(graph, owner_id, container)
            graph.remove_edge(edge_id)
            pn.data.pop("container", None)
            _edge(graph, the_bag.node_id, pn.node_id, "has_property")
            report["counts_moved"] += 1
    for pn in [n for n in graph.nodes if isinstance(n, PropertyNode)
               and (n.property_type or n.name) == FROM_CONTAINER]:
        owners = _owners(graph, pn.node_id)
        name = str(pn.value or "").strip()
        try:
            if not owners:
                raise ValueError("the property belongs to no find")
            if not name:
                raise ValueError("the property names no bag")
            for find_id, _ in owners:
                set_from_container(graph, find_id, name)
        except (KeyError, ValueError) as err:
            report["left"].append({"node": pn.node_id, "why": str(err)})
            continue
        graph.remove_node(pn.node_id)
        report["finds_linked"] += len(owners)
    report["bags_created"] = sorted(n.node_id for n in graph.nodes
                                    if isinstance(n, FindsBagNode) and n.node_id not in before)
    return report


__all__ = [
    "SAMPLED_FROM", "TAKEN_ON", "PLANNED_ANALYSIS", "SAMPLING_GROUP", "CONTROL_SAMPLE",
    "FINDS_COUNT", "FROM_CONTAINER", "RECOVERY_STATE", "RECOVERY_STATES", "QUANTITIES",
    "NOT_MEASURED", "SAMPLE_SOURCES", "COLLECTED_FROM", "TAKEN_OUT_OF", "BAG_SOURCES",
    "BAG_FINDS",
    "add_sample", "add_planned_analysis", "samples", "sources_of", "samples_from",
    "properties_of", "sampling_group_of", "is_control", "samples_in_group",
    "link_to_group_of", "set_property", "set_recovery_state", "set_from_container", "from_container",
    "bag_of", "bag_id_for", "bags_of", "find_bag", "unit_of_bag", "add_bag",
    "add_count", "bag_counts", "bag", "bags", "find_out_of_bag",
    "needs_bag_migration", "migrate_bags",
]
