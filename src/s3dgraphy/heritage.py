"""The crown and the HDT: the work as the anchor of a Heritage Digital Twin.

MICRO-PT42 (E.D., 11 Dec 2026; brain ``decisioni/posizione-stratigrafia-
landscape-pattern-hdt``, fifth round, and ``concetti/patrimonializzazione-
tessuto-ed-etichetta``, «Verifica sul D7.1»). HDT-O v1.1 prevails over D7.1.

* The **work** (``FunctionalUnitNodeGroup``) is a free identity of research. It
  acts as the **HC1** of the graph when it is **crowned**.
* The **crown** is the outcome of at least one **HC10 Heritage Valuation in
  force** that ``values`` (HP14) the work — not of the digital twin. Valuations
  are plural, typed (``valuation_kind``: researcher · community · institution),
  dated, and may contradict each other: none is chosen. An **HC12 Heritage
  Declaration Event** opens (``initiated``, HP16) or closes (``terminated``,
  HP17) one.
* **«One identity – one HDT»**: the connector towards the HDT is the work. The
  proposition set of an HDT is the **slice of the work** (:func:`hdt_slice`),
  not the whole graph.
* The **nesting of HDTs** (HP3 *is digital twin component of*) is computed
  from the nesting of the works (:func:`hdt_components`): no edge for it.

The dates of a valuation or a declaration are the dates of every temporal
entity of the datamodel: ``absolute_time_start`` / ``absolute_time_end``
PropertyNodes reached by ``has_property`` (:func:`s3dgraphy.spatiotemporal.
own_time`).

A valuation is IN FORCE when no declaration terminates it and it has no end of
its own; asked at a year (``at``), when it began by then (its own start, else
the date of the declaration that opened it, else «always») and did not end by
then (its own end, the date of a declaration that terminated it; a terminating
declaration without a date ends it at an unknown time, so it is never in force
— the prudent reading).

MICRO-PT45 (E.D., 12 Dec 2026, answers d.2 and d.3 to the report of PT42):

* an HC1 that comes from outside (a ``HeritageEntityNode``: an entry of the
  ECCCH catalogue) is **identified with a work** by ``identified_with`` — an
  attribution with its author and its date (edge attributes, restated in RDF as
  an ``em:Assertion``), never an identity. The valuations of the identified HC1
  count as valuations of the work: they crown it (:func:`crowned_works`), each
  record saying ``via`` which HC1 it comes from;
* the group a valuation regards as origin (HP12) or has as target (HP13) is a
  ``CommunityNode`` (crm:E74 Group): :func:`add_valuation` writes them.

Everything here READS the graph, except the writers :func:`add_valuation`,
:func:`add_declaration` and :func:`identify_with_work`, which only add nodes and
edges the datamodel declares. Nothing is written into the ``data`` of an
existing node.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from . import functional_units as _fu
from .nodes.heritage_valuation_node import (VALUATION_KINDS,
                                            HeritageDeclarationEventNode,
                                            HeritageValuationNode)

VALUES = "values"
INITIATED = "initiated"
TERMINATED = "terminated"
STUDIED_SPECIFICALLY = "studied_specifically"
STUDY_ABOUT = "study_about_heritage"
IDENTIFIED_WITH = "identified_with"
IDENTIFIED_WITH_REVERSE = "has_identified_heritage_entity"
REGARDS_AS_ORIGIN = "regards_as_origin"
HAD_TARGET = "had_target"

START = "absolute_time_start"
END = "absolute_time_end"


# ── small readers ───────────────────────────────────────────────────────────

def _node(graph: Any, nid: str) -> Any:
    return graph.find_node_by_id(nid)


def _name(graph: Any, nid: str) -> str:
    n = _node(graph, nid)
    return (getattr(n, "name", None) or nid) if n is not None else nid


def _out(graph: Any, nid: str, edge_type: str) -> List[str]:
    return [e.edge_target for e in graph.edges
            if e.edge_source == nid and e.edge_type == edge_type]


def _inn(graph: Any, nid: str, edge_type: str) -> List[str]:
    return [e.edge_source for e in graph.edges
            if e.edge_target == nid and e.edge_type == edge_type]


def is_valuation(node: Any) -> bool:
    return isinstance(node, HeritageValuationNode)


def is_declaration(node: Any) -> bool:
    return isinstance(node, HeritageDeclarationEventNode)


def valuations(graph: Any) -> List[Any]:
    """Every HC10 of the graph, in graph order."""
    return [n for n in graph.nodes if is_valuation(n)]


def declarations(graph: Any) -> List[Any]:
    """Every HC12 of the graph, in graph order."""
    return [n for n in graph.nodes if is_declaration(n)]


def _time(graph: Any, node: Any, quale: str) -> Optional[float]:
    from .spatiotemporal import own_time
    return own_time(graph, node, quale)


def _act(graph: Any, nid: str) -> Dict[str, Any]:
    n = _node(graph, nid)
    return {"id": nid, "name": _name(graph, nid),
            "date": _time(graph, n, START) if n is not None else None}


# ── the valuation and its force ─────────────────────────────────────────────

def valuation_record(graph: Any, valuation: Any, *, at: Optional[float] = None) -> Dict[str, Any]:
    """Everything the graph says about ONE valuation:

    ``{id, name, kind, targets, start, end, initiated_by, terminated_by,
    in_force}`` — ``targets`` what it ``values``, ``initiated_by`` /
    ``terminated_by`` the declarations ``[{id, name, date}]``, ``start`` /
    ``end`` its own dates (years), ``in_force`` at ``at`` (None = now: no
    terminating declaration, no own end)."""
    v = valuation if not isinstance(valuation, str) else _node(graph, valuation)
    vid = v.node_id
    opened = [_act(graph, d) for d in _inn(graph, vid, INITIATED)]
    closed = [_act(graph, d) for d in _inn(graph, vid, TERMINATED)]
    start = _time(graph, v, START)
    end = _time(graph, v, END)
    return {
        "id": vid, "name": _name(graph, vid),
        "kind": (getattr(v, "data", None) or {}).get("valuation_kind"),
        "targets": _out(graph, vid, VALUES),
        "start": start, "end": end,
        "initiated_by": opened, "terminated_by": closed,
        "in_force": _in_force(start, end, opened, closed, at),
    }


def _in_force(start: Optional[float], end: Optional[float],
              opened: Sequence[Dict[str, Any]], closed: Sequence[Dict[str, Any]],
              at: Optional[float]) -> bool:
    if at is None:
        return not closed and end is None
    begin = start
    if begin is None:
        dates = [o["date"] for o in opened if o["date"] is not None]
        begin = min(dates) if dates else None
    if begin is not None and begin > at:
        return False
    if end is not None and end <= at:
        return False
    for c in closed:
        if c["date"] is None or c["date"] <= at:
            return False
    return True


# ── the identification of an HC1 from outside with a work (MICRO-PT45) ───────

def _edges_between(graph: Any, a: str, b: str, canonical: str, reverse: str) -> List[Any]:
    """The edges that say ``a —canonical→ b``, drawn either way."""
    return [e for e in graph.edges
            if (e.edge_type == canonical and e.edge_source == a and e.edge_target == b)
            or (e.edge_type == reverse and e.edge_source == b and e.edge_target == a)]


def identified_entities(graph: Any, work_id: str) -> List[str]:
    """The HC1s (``HeritageEntityNode``) identified with ``work_id`` by
    ``identified_with`` (or its reverse, drawn from the work), in graph order."""
    out: List[str] = []
    for e in graph.edges:
        hc1 = None
        if e.edge_type == IDENTIFIED_WITH and e.edge_target == work_id:
            hc1 = e.edge_source
        elif e.edge_type == IDENTIFIED_WITH_REVERSE and e.edge_source == work_id:
            hc1 = e.edge_target
        if hc1 is not None and hc1 not in out:
            out.append(hc1)
    return out


def identifications(graph: Any, *, work_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Every identification of the graph (or of one work): ``[{entity, work,
    edge, author, date, source}]`` — an attribution, read from the edge's
    attributes (who states it, when, on what)."""
    out = []
    for e in graph.edges:
        if e.edge_type == IDENTIFIED_WITH:
            hc1, work = e.edge_source, e.edge_target
        elif e.edge_type == IDENTIFIED_WITH_REVERSE:
            hc1, work = e.edge_target, e.edge_source
        else:
            continue
        if work_id is not None and work != work_id:
            continue
        a = getattr(e, "attributes", None) or {}
        out.append({"entity": hc1, "work": work, "edge": e.edge_id,
                    "author": a.get("author"), "date": a.get("date"),
                    "source": a.get("source")})
    return out


def valuations_of(graph: Any, target_id: str, *, at: Optional[float] = None,
                  kinds: Optional[Iterable[str]] = None,
                  identified: bool = False) -> List[Dict[str, Any]]:
    """The valuations that ``values`` ``target_id`` (a work or an HC1), each as
    :func:`valuation_record`; ``kinds`` keeps only those of these kinds.

    ``identified`` (MICRO-PT45): for a work, also the valuations of the HC1s
    identified with it (:func:`identified_entities`), each record carrying
    ``via`` = the HC1 it values (absent on the work's own)."""
    wanted = set(kinds) if kinds is not None else None
    out = []
    targets: List[Tuple[str, Optional[str]]] = [(target_id, None)]
    if identified:
        targets += [(h, h) for h in identified_entities(graph, target_id)]
    seen: Set[str] = set()
    for tid, via in targets:
        for vid in _inn(graph, tid, VALUES):
            v = _node(graph, vid)
            if not is_valuation(v) or vid in seen:
                continue
            seen.add(vid)
            rec = valuation_record(graph, v, at=at)
            if wanted is not None and rec["kind"] not in wanted:
                continue
            if via is not None:
                rec["via"] = via
            out.append(rec)
    return out


def is_crowned(graph: Any, work_id: str, *, at: Optional[float] = None,
               kinds: Optional[Iterable[str]] = None) -> bool:
    """True when at least one valuation in force values the work (or an HC1
    identified with it, MICRO-PT45)."""
    return any(r["in_force"] for r in valuations_of(graph, work_id, at=at, kinds=kinds,
                                                     identified=True))


def crowned_works(graph: Any, *, at: Optional[float] = None,
                  kinds: Optional[Iterable[str]] = None) -> List[Dict[str, Any]]:
    """The CROWNED works: works with at least one valuation in force (at
    ``at``; ``kinds`` = which natures count, the HDT filter of the
    Palimpsest). ``[{work, name, scale, valuations, in_force}]`` —
    ``valuations`` all the work's valuations (of those kinds), in force or not,
    because they may contradict each other and none is chosen; ``in_force``
    the ids of those that crown it. In graph order.

    MICRO-PT45: the valuations of an HC1 identified with the work
    (``identified_with``) are the work's too — their record says ``via`` the
    HC1; ``identified`` lists those HC1s."""
    out = []
    for fu in _fu.functional_units_of(graph):
        recs = valuations_of(graph, fu.node_id, at=at, kinds=kinds, identified=True)
        live = [r["id"] for r in recs if r["in_force"]]
        if live:
            out.append({"work": fu.node_id, "name": fu.name, "scale": _fu.scale_of(fu),
                        "valuations": recs, "in_force": live,
                        "identified": identified_entities(graph, fu.node_id)})
    return out


# ── the slice: the proposition set of an HDT ────────────────────────────────

#: from a work or a member, the edges that carry its context into the slice
_CONTEXT_EDGES = ("has_first_epoch", "survive_in_epoch", "has_property",
                  "has_documentation", "has_paradata_nodegroup", "has_author")
#: from a paradata node (property, extractor, combiner, document), the chain
_PARADATA_EDGES = ("has_data_provenance", "combines", "has_documentation", "has_author")
#: ``extracted_from`` is followed only towards a source (not towards a unit
#: or a property outside the work: those stay outside, cited by the chain)
_SOURCE_CLASSES = ("DocumentNode", "AnnotationRegionNode")


def _is_class(node: Any, names: Sequence[str]) -> bool:
    from .edges.connection_resolver import endpoint_matches, resolve_node_class
    known = [n for n in names if resolve_node_class(n) is not None]
    return bool(known) and node is not None and endpoint_matches(node, known)


def hdt_slice(graph: Any, work_id: str) -> Dict[str, Any]:
    """The SLICE of a work — the proposition set of its HDT («one identity –
    one HDT»), not the whole graph:

    * ``works`` — the work and the works nested in it, recursively;
    * ``members`` — the units tagged into them, recursively
      (:func:`s3dgraphy.functional_units.members`);
    * ``epochs`` — the epochs they stand or survive in;
    * ``paradata`` — their properties and the chain behind them (extractors,
      combiners, paradata groups and their members), their authors;
    * ``documents`` — the documents and regions the chain reads;
    * ``valuations`` / ``declarations`` — the HC10 that value the work itself,
      the HC12 that open or close them, with their dates, and the groups the
      valuations regard as origin or have as target (HP12, HP13);
    * ``identified`` (MICRO-PT45) — the HC1s identified with the work, whose
      valuations are in ``valuations`` too, with the author and the source of
      the identification;
    * ``bibliography`` (MICRO-PT46) — the documents the work and the works
      nested in it are referred to by (``is_referred_to_by``, their own
      literature: in the slice, the annotations on their edges); and
      ``bibliography_context`` — the literature the work INHERITS from the
      works that contain it (:func:`s3dgraphy.bibliography.inherited_bibliography`,
      the entries with ``from`` and ``path``): CONTEXT, outside the slice's
      nodes (it is the container's proposition, not this HDT's);
    * ``nodes`` — all the ids above, ``edges`` — the ids of every edge with
      BOTH ends in the slice («their edges»).

    A unit outside the work that a member is in relation with stays outside
    (the edge too); so does what is not a proposition: 3D models and
    resources are the HDT's digital object parts (HP29), not its proposition
    set. Raises ``KeyError`` for an id that is not a work."""
    root = _node(graph, work_id)
    if not _fu.is_functional_unit(root):
        raise KeyError(f"{work_id!r} is not a work (FunctionalUnitNodeGroup)")
    works: List[str] = [work_id]
    todo = [work_id]
    while todo:
        cur = todo.pop(0)
        for ch in _fu.children(graph, cur):
            if ch not in works:
                works.append(ch)
                todo.append(ch)
    members = _fu.members(graph, work_id, recursive=True)
    core: List[str] = works + [m for m in members if m not in works]
    nodes: List[str] = list(core)
    seen: Set[str] = set(nodes)

    def take(nid: str) -> bool:
        if nid in seen or _node(graph, nid) is None:
            return False
        seen.add(nid)
        nodes.append(nid)
        return True

    epochs: List[str] = []
    paradata: List[str] = []
    documents: List[str] = []

    def file_under(nid: str) -> None:
        n = _node(graph, nid)
        if _is_class(n, ("EpochNode",)):
            epochs.append(nid)
        elif _is_class(n, _SOURCE_CLASSES):
            documents.append(nid)
        else:
            paradata.append(nid)

    frontier: List[str] = []
    for nid in core:
        for et in _CONTEXT_EDGES:
            for t in _out(graph, nid, et):
                if take(t):
                    file_under(t)
                    frontier.append(t)
    # the paradata chain, and the members of the paradata groups reached
    while frontier:
        cur = frontier.pop(0)
        n = _node(graph, cur)
        nexts: List[str] = []
        for et in _PARADATA_EDGES:
            nexts += _out(graph, cur, et)
        nexts += [t for t in _out(graph, cur, "extracted_from")
                  if _is_class(_node(graph, t), _SOURCE_CLASSES)]
        if _is_class(n, ("ParadataNodeGroup",)):
            nexts += _inn(graph, cur, "is_in_paradata_nodegroup")
        if _is_class(n, ("EpochNode",)):
            nexts = []          # an epoch brings no chain of its own
        for t in nexts:
            if take(t):
                file_under(t)
                frontier.append(t)

    # the valuations of the work itself, the declarations on them, their dates;
    # MICRO-PT45: also the HC1s identified with the work, their valuations,
    # and the author and source of the identification
    vals: List[str] = []
    decls: List[str] = []
    identified = identified_entities(graph, work_id)
    for hc1 in identified:
        take(hc1)
    for ident in identifications(graph, work_id=work_id):
        for t in (ident["author"], ident["source"]):
            if isinstance(t, str) and take(t):
                paradata.append(t)
    for vid in [v for tid in [work_id] + identified for v in _inn(graph, tid, VALUES)]:
        if not is_valuation(_node(graph, vid)):
            continue
        if take(vid):
            vals.append(vid)
        for et in (INITIATED, TERMINATED):
            for d in _inn(graph, vid, et):
                if take(d):
                    decls.append(d)
    for act in vals + decls:
        for et in ("has_property", "has_author", REGARDS_AS_ORIGIN, HAD_TARGET):
            for t in _out(graph, act, et):
                if take(t):
                    paradata.append(t)

    # MICRO-PT46 · the literature of the works of the slice (their own), and
    # the inherited one as context — computed, not taken into the slice
    from . import bibliography as _bib
    biblio: List[str] = []
    for w in works:
        for b in _bib.bibliography(graph, w):
            if b["document"] not in biblio:
                biblio.append(b["document"])
            if take(b["document"]):
                documents.append(b["document"])
    context = _bib.inherited_bibliography(graph, work_id)

    inside = set(nodes)
    edges = [e.edge_id for e in graph.edges
             if e.edge_source in inside and e.edge_target in inside]
    return {"work": work_id, "works": works, "members": members,
            "epochs": epochs, "paradata": paradata, "documents": documents,
            "valuations": vals, "declarations": decls, "identified": identified,
            "bibliography": biblio, "bibliography_context": context,
            "nodes": nodes, "edges": edges}


def slice_graph(graph: Any, work_id: str, *, graph_id: Optional[str] = None) -> Any:
    """The slice as a :class:`~s3dgraphy.graph.Graph` of its own, sharing the
    node and edge objects (nothing is copied, nothing validated again): what
    an exporter serialises as the HDT's proposition set. ``graph_id`` defaults
    to the source graph's, so the node IRIs stay those of the full graph."""
    import copy
    sl = hdt_slice(graph, work_id)
    keep_n = set(sl["nodes"])
    keep_e = set(sl["edges"])
    # the same shallow view as dissemination.live_view: own lists, own indices
    g = copy.copy(graph)
    g.nodes = [n for n in graph.nodes if n.node_id in keep_n]
    g.edges = [e for e in graph.edges if e.edge_id in keep_e]
    g.attributes = dict(getattr(graph, "attributes", None) or {})
    if graph_id:
        g.graph_id = graph_id
    for flag in ("_ids_stale", "_property_stale", "_indices_dirty"):
        if hasattr(g, flag):
            setattr(g, flag, True)
    if hasattr(g, "_indices"):
        g._indices = None
    return g


# ── HP3: the nesting of HDTs, from the nesting of works ─────────────────────

def hdt_components(graph: Any, *, at: Optional[float] = None,
                   kinds: Optional[Iterable[str]] = None) -> List[Dict[str, Any]]:
    """HP3 *is digital twin component of*, DERIVED: for each crowned work, the
    NEAREST crowned works it is nested in (through ``is_in_functional_unit``,
    jumping over works that are not crowned). ``[{component, of, through}]`` —
    ``through`` the uncrowned works in between (empty when direct). Only the
    nearest: the rest is the transitivity of HP3. No edge is written."""
    crowned = {c["work"] for c in crowned_works(graph, at=at, kinds=kinds)}
    out: List[Dict[str, Any]] = []
    for c in [fu.node_id for fu in _fu.functional_units_of(graph) if fu.node_id in crowned]:
        seen = {c}
        todo: List[Tuple[str, List[str]]] = [(p, []) for p in _fu.parents(graph, c)]
        found: List[Tuple[str, List[str]]] = []
        while todo:
            p, path = todo.pop(0)
            if p in seen:
                continue
            seen.add(p)
            if p in crowned:
                found.append((p, path))
                continue
            todo += [(q, path + [p]) for q in _fu.parents(graph, p)]
        for p, path in found:
            out.append({"component": c, "of": p, "through": path})
    return out


# ── coherence ───────────────────────────────────────────────────────────────

def heritage_coherence(graph: Any, *, lang: str = "en") -> Dict[str, Any]:
    """The coherence of the crown — only WARNINGS, nothing is changed:

    * ``valuations_without_target`` — an HC10 that values nothing;
    * ``valuations_with_many_targets`` — an HC10 that values more than one
      thing (HP14 is many to one: one valuation, one thing);
    * ``declarations_without_valuation`` — an HC12 that neither initiates nor
      terminates a valuation;
    * ``crowned_in_uncrowned`` — ``[{work, parent}]``: a crowned work directly
      inside a work that is not crowned (legitimate — the Colosseum in a Rome
      nobody valued in this graph — but worth saying: the HDT of the work has
      no HDT to be a component of here);
    * ``identifications_without_author`` (MICRO-PT45) — an ``identified_with``
      that does not say who states it: an identification is an attribution,
      and an attribution without its author says nothing to anyone.

    ``warnings`` one sentence each, in ``lang`` (en | it)."""
    it = lang == "it"
    out: Dict[str, Any] = {"valuations_without_target": [], "valuations_with_many_targets": [],
                           "declarations_without_valuation": [], "crowned_in_uncrowned": [],
                           "identifications_without_author": [],
                           "warnings": []}
    for ident in identifications(graph):
        if not ident["author"] or _node(graph, ident["author"]) is None:
            out["identifications_without_author"].append(ident["edge"])
            out["warnings"].append(
                f"[patrimonio] l'identificazione di «{_name(graph, ident['entity'])}» con il work "
                f"«{_name(graph, ident['work'])}» non dice chi la afferma" if it else
                f"[heritage] the identification of «{_name(graph, ident['entity'])}» with the work "
                f"«{_name(graph, ident['work'])}» does not say who states it")
    for v in valuations(graph):
        targets = _out(graph, v.node_id, VALUES)
        if not targets:
            out["valuations_without_target"].append(v.node_id)
            out["warnings"].append(
                f"[patrimonio] la valutazione «{_name(graph, v.node_id)}» non valuta nulla"
                if it else
                f"[heritage] the valuation «{_name(graph, v.node_id)}» values nothing")
        elif len(targets) > 1:
            out["valuations_with_many_targets"].append({"valuation": v.node_id, "targets": targets})
            out["warnings"].append(
                f"[patrimonio] la valutazione «{_name(graph, v.node_id)}» valuta {len(targets)} cose: "
                f"una valutazione, una cosa" if it else
                f"[heritage] the valuation «{_name(graph, v.node_id)}» values {len(targets)} things: "
                f"one valuation, one thing")
    for d in declarations(graph):
        if not _out(graph, d.node_id, INITIATED) and not _out(graph, d.node_id, TERMINATED):
            out["declarations_without_valuation"].append(d.node_id)
            out["warnings"].append(
                f"[patrimonio] la dichiarazione «{_name(graph, d.node_id)}» non apre né chiude "
                f"una valutazione" if it else
                f"[heritage] the declaration «{_name(graph, d.node_id)}» neither opens nor closes "
                f"a valuation")
    crowned = {c["work"] for c in crowned_works(graph)}
    for w in [fu.node_id for fu in _fu.functional_units_of(graph) if fu.node_id in crowned]:
        for p in _fu.parents(graph, w):
            if p not in crowned:
                out["crowned_in_uncrowned"].append({"work": w, "parent": p})
                out["warnings"].append(
                    f"[patrimonio] il work coronato «{_name(graph, w)}» sta in «{_name(graph, p)}», "
                    f"che non è coronato" if it else
                    f"[heritage] the crowned work «{_name(graph, w)}» is in «{_name(graph, p)}», "
                    f"which is not crowned")
    return out


# ── MICRO-PT43 · what the HDT panel and the Study setup read ───────────────
#
# EMStudio's HDT panel (lab, embargo) and the «Objects of the study» of the
# Study setup ask these through the bridge. All READ the graph; the twin of a
# work is written by :func:`s3dgraphy.hdto.declare_part_twin` (connections
# 1.6.68: has_digital_twin admits the work), the study's objects by the
# declared edges study_about_heritage (HP23) and studied_specifically (HP26).

def twins_of(graph: Any, work_id: str) -> List[Dict[str, Any]]:
    """The twins (HC2) of a work: the HDTNodes it ``has_digital_twin`` towards
    that carry no ``hdto_role`` (the study's twin is not a work's), each as
    :func:`s3dgraphy.hdto.read_twin` reads one — ``{state, id, name, key,
    registry}``."""
    from .hdto import _get as _hget, _twin_view
    out = []
    for tid in _out(graph, work_id, "has_digital_twin"):
        t = _node(graph, tid)
        if t is None or getattr(t, "node_type", None) != "hdt" or _hget(t, "hdto_role"):
            continue
        out.append(_twin_view(t))
    return out


def _relatives(graph: Any, work_id: str) -> Set[str]:
    """The work, the works it is in and the works in it (any depth): nesting
    is HP3, never «the same object» or «another identity of the place»."""
    seen: Set[str] = {work_id}
    for step in (_fu.parents, _fu.children):
        todo = [work_id]
        while todo:
            cur = todo.pop(0)
            for nxt in step(graph, cur):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
    return seen


def _roots_and_sites(graph: Any, work_id: str) -> Tuple[Set[str], Set[str]]:
    """The PLACE of a work: the highest works containing it (or itself, when
    nothing contains it) and the locations (``is_in_location``) of it and of
    the works it is in."""
    roots: Set[str] = set()
    sites: Set[str] = set(_fu.sites_of_unit(graph, work_id))
    seen = {work_id}
    todo = [work_id]
    while todo:
        cur = todo.pop(0)
        ps = _fu.parents(graph, cur)
        if not ps:
            roots.add(cur)
        for p in ps:
            if p not in seen:
                seen.add(p)
                sites.update(_fu.sites_of_unit(graph, p))
                todo.append(p)
    return roots, sites


def hdt_neighbours(graph: Any, work_id: str, *, at: Optional[float] = None,
                   kinds: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """How the HDT of a work stands towards the others (MICRO-PT43, E.D. 11
    Dec 2026: the mosque, the church and the museum on the same units are
    different HDTs; the Colosseum inside «Centro storico di Roma»):

    * ``same_object`` — IDENTITIES ON THE SAME OBJECT: the other works that
      share at least one member unit with it (recursively), outside its own
      nesting; ``[{work, name, scale, crowned, shared}]`` (``shared`` the ids
      of the units in common);
    * ``part_of`` / ``components`` — HP3 *is digital twin component of*,
      derived (:func:`hdt_components`): the nearest crowned works it is in,
      the crowned works nested nearest in it; ``[{work, name, through}]``;
    * ``came_before`` — CAME BEFORE IN THE SAME PLACE: the works of the same
      place (the same highest work, a location they share, or a unit in
      common), outside its nesting, whose DECLARED life
      (:func:`s3dgraphy.functional_units.declared_life`) begins before its
      own; earliest first. Empty when its own start is not known.

    ``crowned`` says whether each one is crowned (at ``at``, of ``kinds``). A
    work need not be crowned to be asked: the panel shows the neighbours
    before the valuation, to help decide it. Raises ``KeyError`` for an id
    that is not a work."""
    if not _fu.is_functional_unit(_node(graph, work_id)):
        raise KeyError(f"{work_id!r} is not a work (FunctionalUnitNodeGroup)")
    crowned = {c["work"] for c in crowned_works(graph, at=at, kinds=kinds)}
    rel = _relatives(graph, work_id)
    mine = set(_fu.members(graph, work_id, recursive=True))
    roots, sites = _roots_and_sites(graph, work_id)
    intervals = graph.epoch_intervals()
    start = _fu.declared_life(graph, work_id, epoch_intervals=intervals)[0]

    def entry(w: Any) -> Dict[str, Any]:
        return {"work": w.node_id, "name": w.name, "scale": _fu.scale_of(w),
                "crowned": w.node_id in crowned}

    same: List[Dict[str, Any]] = []
    before: List[Tuple[float, Dict[str, Any]]] = []
    for w in _fu.functional_units_of(graph):
        if w.node_id in rel:
            continue
        theirs = _fu.members(graph, w.node_id, recursive=True)
        shared = [m for m in theirs if m in mine]
        if shared:
            same.append({**entry(w), "shared": shared})
        if start is None:
            continue
        r2, s2 = _roots_and_sites(graph, w.node_id)
        if not (shared or (roots & r2) or (sites & s2)):
            continue
        life = _fu.declared_life(graph, w.node_id, epoch_intervals=intervals)
        if life[0] is not None and life[0] < start:
            before.append((life[0], {**entry(w), "life": list(life)}))
    comps = hdt_components(graph, at=at, kinds=kinds)
    return {
        "work": work_id, "name": _name(graph, work_id), "crowned": work_id in crowned,
        "start": start,
        "same_object": same,
        "part_of": [{"work": c["of"], "name": _name(graph, c["of"]), "through": c["through"]}
                    for c in comps if c["component"] == work_id],
        "components": [{"work": c["component"], "name": _name(graph, c["component"]),
                        "through": c["through"]}
                       for c in comps if c["of"] == work_id],
        "came_before": [e for _s, e in sorted(before, key=lambda x: x[0])],
    }


def _study(graph: Any, study_id: Optional[str] = None) -> Any:
    from .nodes.study_node import StudyNode
    if study_id:
        n = _node(graph, study_id)
        return n if isinstance(n, StudyNode) else None
    studies = [n for n in graph.nodes if isinstance(n, StudyNode)]
    marked = [n for n in studies if (getattr(n, "data", None) or {}).get("hdto_role") == "study"]
    return (marked or studies or [None])[0]


def study_objects(graph: Any, *, study_id: Optional[str] = None,
                  at: Optional[float] = None) -> Dict[str, Any]:
    """The OBJECTS OF THE STUDY, as the study declares them (E.D., 11 Dec
    2026: «essere nel grafo non basta per essere oggetto dello studio»):

    * ``main`` — what the study ``study_about_heritage`` (HP23 *was about*):
      a work, or an HC1;
    * ``specific`` — what it ``studied_specifically`` (HP26), any node.

    Each ``{id, name, node_type, work, crowned}``. ``study`` the study's id
    (the one marked ``hdto_role = study``, else the first StudyNode; None when
    the graph has no study). The rest of the graph is only CITED (P67)."""
    st = _study(graph, study_id)
    crowned = {c["work"] for c in crowned_works(graph, at=at)}

    def entry(nid: str) -> Dict[str, Any]:
        n = _node(graph, nid)
        return {"id": nid, "name": _name(graph, nid),
                "node_type": getattr(n, "node_type", None),
                "work": _fu.is_functional_unit(n), "crowned": nid in crowned}

    if st is None:
        return {"study": None, "main": [], "specific": []}
    return {"study": st.node_id,
            "main": [entry(t) for t in _out(graph, st.node_id, STUDY_ABOUT)],
            "specific": [entry(t) for t in _out(graph, st.node_id, STUDIED_SPECIFICALLY)]}


def study_candidates(graph: Any, *, study_id: Optional[str] = None,
                     at: Optional[float] = None) -> List[Dict[str, Any]]:
    """The CANDIDATES the graph proposes as objects of the study — the
    researcher confirms them, the graph never declares them: the CROWNED works
    (``why`` contains ``crowned``) and the works of the HIGHEST scale the
    graph declares (``highest_scale``). ``[{work, name, scale, why, crowned,
    chosen}]`` — ``chosen`` = ``main`` / ``specific`` when the study already
    declares it, else None. Crowned first, then by scale, in graph order."""
    objs = study_objects(graph, study_id=study_id, at=at)
    chosen: Dict[str, str] = {o["id"]: "specific" for o in objs["specific"]}
    chosen.update({o["id"]: "main" for o in objs["main"]})
    works = _fu.functional_units_of(graph)
    crowned = {c["work"] for c in crowned_works(graph, at=at)}
    ranks = [r for r in (_fu.scale_rank(_fu.scale_of(w)) for w in works) if r is not None]
    top = min(ranks) if ranks else None
    out: List[Dict[str, Any]] = []
    for w in works:
        why = []
        if w.node_id in crowned:
            why.append("crowned")
        if top is not None and _fu.scale_rank(_fu.scale_of(w)) == top:
            why.append("highest_scale")
        if why:
            out.append({"work": w.node_id, "name": w.name, "scale": _fu.scale_of(w), "why": why,
                        "crowned": w.node_id in crowned, "chosen": chosen.get(w.node_id)})
    out.sort(key=lambda c: (not c["crowned"], _fu.scale_rank(c["scale"]) if c["scale"] else 99))
    return out


# ── the two writers ─────────────────────────────────────────────────────────

def _new_id(graph: Any, prefix: str) -> str:
    import uuid
    while True:
        nid = f"{prefix}_{uuid.uuid4().hex[:12]}"
        if _node(graph, nid) is None:
            return nid


def _date_property(graph: Any, owner_id: str, quale: str, value: Any) -> str:
    from .nodes.property_node import PropertyNode
    pid = f"{owner_id}.{quale}"
    if _node(graph, pid) is None:
        graph.add_node(PropertyNode(pid, quale, description="", value=value,
                                    property_type=quale))
    graph.add_edge(f"{owner_id}__has_property__{pid}", owner_id, pid, "has_property")
    return pid


def _is_community(node: Any) -> bool:
    from .nodes.community_node import CommunityNode
    return isinstance(node, CommunityNode)


def add_valuation(graph: Any, target_id: str, *, kind: Optional[str] = None,
                  name: str = "", description: str = "", start: Any = None,
                  end: Any = None, node_id: Optional[str] = None,
                  origin: Iterable[str] = (), target_groups: Iterable[str] = ()) -> Any:
    """Add an HC10 that ``values`` ``target_id`` (a work or an HC1), of
    ``kind`` (one of :data:`VALUATION_KINDS` or None), with its dates as
    ``absolute_time_start`` / ``absolute_time_end`` properties. ``origin`` /
    ``target_groups`` (MICRO-PT45): the CommunityNodes it ``regards_as_origin``
    (HP12) and ``had_target`` (HP13). Returns the node."""
    if kind is not None and kind not in VALUATION_KINDS:
        raise ValueError(f"kind must be one of {VALUATION_KINDS}, got {kind!r}")
    if _node(graph, target_id) is None:
        raise KeyError(target_id)
    origin, target_groups = list(origin), list(target_groups)
    for gid in origin + target_groups:
        if not _is_community(_node(graph, gid)):
            raise KeyError(f"{gid!r} is not a community (CommunityNode)")
    vid = node_id or _new_id(graph, "hv")
    v = HeritageValuationNode(vid, name=name, description=description, valuation_kind=kind)
    graph.add_node(v)
    graph.add_edge(f"{vid}__{VALUES}__{target_id}", vid, target_id, VALUES)
    for et, ids in ((REGARDS_AS_ORIGIN, origin), (HAD_TARGET, target_groups)):
        for gid in ids:
            graph.add_edge(f"{vid}__{et}__{gid}", vid, gid, et)
    if start is not None:
        _date_property(graph, vid, START, start)
    if end is not None:
        _date_property(graph, vid, END, end)
    return v


def add_declaration(graph: Any, *, initiates: Iterable[str] = (),
                    terminates: Iterable[str] = (), name: str = "",
                    description: str = "", date: Any = None,
                    node_id: Optional[str] = None) -> Any:
    """Add an HC12 that ``initiated`` / ``terminated`` the given valuations,
    dated by ``absolute_time_start``. Returns the node."""
    did = node_id or _new_id(graph, "hd")
    d = HeritageDeclarationEventNode(did, name=name, description=description)
    graph.add_node(d)
    for et, ids in ((INITIATED, initiates), (TERMINATED, terminates)):
        for vid in ids:
            if not is_valuation(_node(graph, vid)):
                raise KeyError(f"{vid!r} is not a valuation")
            graph.add_edge(f"{did}__{et}__{vid}", did, vid, et)
    if date is not None:
        _date_property(graph, did, START, date)
    return d


def add_community(graph: Any, name: str, *, description: str = "",
                  node_id: Optional[str] = None) -> Any:
    """Add a CommunityNode (crm:E74 Group, MICRO-PT45): the group a valuation
    regards as origin or has as target. Returns the node."""
    from .nodes.community_node import CommunityNode
    cid = node_id or _new_id(graph, "comm")
    c = CommunityNode(cid, name=name, description=description)
    graph.add_node(c)
    return c


def identify_with_work(graph: Any, entity_id: str, work_id: str, *,
                       author: Optional[str] = None, date: Any = None,
                       source: Optional[str] = None) -> Any:
    """Identify an HC1 from outside (``HeritageEntityNode``) with a work
    (MICRO-PT45): ONE ``identified_with`` edge whose attributes say who states
    it (``author``, an AuthorNode id), when (``date``, a year or an ISO date)
    and on what (``source``, a document or an extractor). An attribution, not
    an identity: it is restated in RDF as an ``em:Assertion``. Returns the
    edge."""
    from .nodes.heritage_entity_node import HeritageEntityNode
    if not isinstance(_node(graph, entity_id), HeritageEntityNode):
        raise KeyError(f"{entity_id!r} is not an HC1 (HeritageEntityNode)")
    if not _fu.is_functional_unit(_node(graph, work_id)):
        raise KeyError(f"{work_id!r} is not a work (FunctionalUnitNodeGroup)")
    for nid in (author, source):
        if nid is not None and _node(graph, nid) is None:
            raise KeyError(nid)
    e = graph.add_edge(f"{entity_id}__{IDENTIFIED_WITH}__{work_id}", entity_id, work_id,
                       IDENTIFIED_WITH)
    attrs = {}
    if author is not None:
        attrs["author"] = author
    if date is not None:
        attrs["date"] = str(date)
    if source is not None:
        attrs["source"] = source
    if attrs:
        if getattr(e, "attributes", None) is None:
            e.attributes = {}
        e.attributes.update(attrs)
    return e


__all__ = [
    "identified_entities", "identifications", "identify_with_work", "add_community",
    "VALUATION_KINDS", "valuations", "declarations", "valuation_record", "valuations_of",
    "is_crowned", "crowned_works", "hdt_slice", "slice_graph", "hdt_components",
    "heritage_coherence", "add_valuation", "add_declaration",
    "twins_of", "hdt_neighbours", "study_objects", "study_candidates",
]
