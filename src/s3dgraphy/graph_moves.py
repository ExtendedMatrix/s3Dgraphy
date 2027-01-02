"""Moving pieces of graph between the graphs of one em.json — three gestures.

MICRO-PT56 (E.D., 13 Dec 2026, design table «sotto-studi, grafi paralleli»,
point 7, approved): **physical continuity → one graph; discontinuity
(movable things, a detached trench) → parallel graphs**, and a person must be
able to change their mind. Three gestures:

* :func:`move_to_graph` — a selection passes to another member graph;
* :func:`extract_to_parallel_graph` — a selection becomes a new graph;
* :func:`merge_graphs` — gather graphs back into one.

(:func:`s3dgraphy.container.merge_graphs` is the READ-ONLY merged view of the
saggi, s3Dgraphy#36: it changes nothing. The gesture here changes the
container.)

THE RULES, the same for the three:

* **ids stay.** A node moved is the same node.
* **what goes with a selection.** The selection is units (and whatever the
  caller picked). With them goes what hangs on them only — properties,
  extractors, combiners, documents, epochs, groups, models — found by walking
  the edges FORWARD (source → target) from the selection through every node
  that is not a unit and not the graph's own frame (the graph-self node, its geo position, its HDT-O
  chain). What is reached from BOTH parts — the rest of the source graph, its
  frame included — is SHARED: it stays in the source, a copy with the same id
  goes to the target, and it is put in the **shelf** with the same id (E.D.,
  13 Dec 2026: one truth; this supersedes, for this case, the per-saggio
  duplication of 12 Oct).
* **cut edges become links** (:mod:`s3dgraphy.links`), written in the graph of
  their source; and the other way round a link whose two ends meet in one
  graph becomes an edge again, with its id.
* **links that pointed at a moved node** follow it: their target is
  re-addressed (graph → node).
* **undoable.** Every gesture returns a :class:`MoveResult` with its journal;
  :func:`undo` puts the container back as it was. The same journal gives the
  CRDT operations a room speaks (:data:`s3dgraphy.crdt.OPS`, per graph
  section: ``add_node`` / ``remove_node`` / ``add_edge`` / ``remove_edge``)
  forward and back (:meth:`MoveResult.ops`, :meth:`MoveResult.inverse_ops`);
  the ``links`` of a section, which no op addresses, travel as the whole list
  (EMStudio's ``setGraphLinks``, one undo step): ``links_before`` /
  ``links_after``.
"""

from __future__ import annotations

import copy
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from . import aside, foreign
from .notes import imported_notes
from .crdt import EDGE_EXTRA_KEY
from .terms import is_concept

#: the member id the journal uses for the shelf
SHELF = "@shelf"

#: the node types of a graph's own FRAME: never moved with a selection, and
#: counted with the rest of the source when telling what is shared
FRAME_TYPES = {"graph", "geo_position", "study", "project", "hdt",
               "heritage_entity"}


def _is_unit(node: Any) -> bool:
    from .nodes.stratigraphic_node import StratigraphicNode
    from .nodes.landscape_unit_node import LandscapeUnitNode
    return isinstance(node, (StratigraphicNode, LandscapeUnitNode))


def _is_frame(node: Any) -> bool:
    if getattr(node, "node_type", None) in FRAME_TYPES:
        return True
    data = getattr(node, "data", None)
    return isinstance(data, dict) and bool(data.get("hdto_role"))


# ── the journal ─────────────────────────────────────────────────────────────

@dataclass
class MoveResult:
    """What a gesture did, and how to take it back."""

    gesture: str
    source: Optional[str] = None
    target: Optional[str] = None
    moved: List[str] = field(default_factory=list)
    shared: List[str] = field(default_factory=list)
    shelved: List[str] = field(default_factory=list)
    links_made: List[str] = field(default_factory=list)
    links_resolved: List[str] = field(default_factory=list)
    links_retargeted: List[str] = field(default_factory=list)
    dropped_frame: List[str] = field(default_factory=list)
    #: «Riunisci» (MICRO-PT74): the StudyNode of each gathered sub-study,
    #: kept in the receiving graph as a specific study
    kept_studies: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    #: (kind, member, payload) in the order done
    journal: List[Tuple[str, str, Any]] = field(default_factory=list)
    links_before: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)
    links_after: Dict[str, List[Dict[str, Any]]] = field(default_factory=dict)
    undone: bool = False

    def as_dict(self) -> Dict[str, Any]:
        return {"gesture": self.gesture, "source": self.source,
                "target": self.target, "moved": list(self.moved),
                "shared": list(self.shared), "shelved": list(self.shelved),
                "links_made": list(self.links_made),
                "links_resolved": list(self.links_resolved),
                "links_retargeted": list(self.links_retargeted),
                "dropped_frame": list(self.dropped_frame),
                "kept_studies": list(self.kept_studies),
                "warnings": list(self.warnings)}

    # the CRDT vocabulary of the same change ---------------------------------
    def ops(self, *, ts: Optional[str] = None, author: Optional[str] = None
            ) -> Dict[str, List[Dict[str, Any]]]:
        """The operations, per member, that make the change in a room."""
        return _ops_of(self.journal, ts=ts, author=author)

    def inverse_ops(self, *, ts: Optional[str] = None,
                    author: Optional[str] = None) -> Dict[str, List[Dict[str, Any]]]:
        """The operations that take it back (give them a LATER ``ts`` than
        the forward ones: a removal is undone by a newer add)."""
        return _ops_of(_inverse(self.journal), ts=ts, author=author)


def _member(container: Any, member: str):
    if member == SHELF:
        return container.shelf
    return container.graphs[member]


def _node_payload(node: Any) -> Dict[str, Any]:
    from .exporter.emjson_exporter import _node_payload as payload
    return payload(node)


def _edge_payload(edge: Any) -> Dict[str, Any]:
    from .exporter.emjson_exporter import _edge_payload as payload
    return payload(edge)


class _Journal:
    def __init__(self, container: Any, result: MoveResult):
        self.c = container
        self.r = result

    def links(self, gid: str) -> List[Dict[str, Any]]:
        from .links import links_of_graph
        graph = self.c.graphs[gid]
        if gid not in self.r.links_before:
            self.r.links_before[gid] = copy.deepcopy(links_of_graph(graph))
        return links_of_graph(graph)

    def add_node(self, member: str, node: Any) -> bool:
        graph = _member(self.c, member)
        if graph.find_node_by_id(node.node_id) is not None:
            return False
        graph.nodes = list(graph.nodes) + [node]
        self.r.journal.append(("add_node", member, node))
        return True

    def remove_node(self, member: str, node_id: str) -> None:
        graph = _member(self.c, member)
        node = graph.find_node_by_id(node_id)
        if node is None:
            return
        for edge in [e for e in graph.edges
                     if node_id in (e.edge_source, e.edge_target)]:
            self.remove_edge(member, edge)
        graph.nodes = [n for n in graph.nodes if n.node_id != node_id]
        self.r.journal.append(("remove_node", member, node))

    def add_edge(self, member: str, edge: Any) -> bool:
        graph = _member(self.c, member)
        key = (edge.edge_source, foreign.relation_of(edge), edge.edge_target)
        if any((e.edge_source, foreign.relation_of(e), e.edge_target) == key
               for e in graph.edges):
            return False
        if graph.find_edge_by_id(edge.edge_id) is not None:
            edge = copy.copy(edge)
            edge.edge_id = f"{edge.edge_id}_{uuid.uuid4().hex[:6]}"
        graph.edges = list(graph.edges) + [edge]
        self.r.journal.append(("add_edge", member, edge))
        return True

    def remove_edge(self, member: str, edge: Any) -> None:
        graph = _member(self.c, member)
        if not any(e is edge for e in graph.edges):
            return
        graph.edges = [e for e in graph.edges if e is not edge]
        self.r.journal.append(("remove_edge", member, edge))

    def add_graph(self, graph: Any) -> None:
        self.c.graphs[graph.graph_id] = graph
        self.r.journal.append(("add_graph", graph.graph_id, graph))

    def remove_graph(self, gid: str) -> None:
        # the list of the notes already taken is the file's (MICRO-COL12)
        self.c.imported_notes = imported_notes(self.c, self.c.graphs[gid])
        graph = self.c.graphs.pop(gid)
        layout = self.c.layouts.pop(gid, None)
        was_active = self.c.active_graph_id == gid
        self.r.journal.append(("remove_graph", gid, (graph, layout, was_active)))
        if was_active:
            self.c.active_graph_id = next(iter(self.c.graphs), None)

    def set_aside(self, member: str, other: Any) -> None:
        """What is set aside of a graph that leaves goes with ``member``
        (MICRO-EXT2)."""
        if aside.held(other):
            graph = _member(self.c, member)
            self.r.journal.append(("set_aside", member, getattr(graph, "set_aside", None)))
            aside.fold_graphs(graph, other)

    def layout_groups(self, member: str, other: Any) -> None:
        """The layout groups of a graph that leaves whole go with its nodes
        (MICRO-LAY1)."""
        from .layout_groups import fold
        graph = _member(self.c, member)
        before = graph.layout_groups
        if fold(graph, other):
            self.r.journal.append(("layout_groups", member, before))

    def make_shelf(self) -> None:
        if self.c.shelf is None:
            from .shelf import new_shelf
            self.c.shelf = new_shelf()
            self.r.journal.append(("make_shelf", SHELF, None))

    def close(self) -> None:
        from .links import links_of_graph
        for gid in self.r.links_before:
            if gid in self.c.graphs:
                self.r.links_after[gid] = copy.deepcopy(
                    links_of_graph(self.c.graphs[gid]))
            else:
                self.r.links_after[gid] = []


def _inverse(journal):
    inv = {"add_node": "remove_node", "remove_node": "add_node",
           "add_edge": "remove_edge", "remove_edge": "add_edge"}
    return [(inv[k], m, p) for k, m, p in reversed(journal) if k in inv]


def _ops_of(journal, *, ts=None, author=None) -> Dict[str, List[Dict[str, Any]]]:
    if ts is None:
        from .editorial import now_iso
        ts = now_iso()
    out: Dict[str, List[Dict[str, Any]]] = {}
    for kind, member, payload in journal:
        if kind == "add_node":
            op = {"op": "add_node", "id": payload.node_id,
                  "node": _node_payload(payload)}
        elif kind == "remove_node":
            op = {"op": "remove_node", "id": payload.node_id}
        elif kind in ("add_edge", "remove_edge"):
            e = _edge_payload(payload)
            op = {"op": kind, "id": e["id"], "source": e["source"],
                  "target": e["target"], "edge_type": e["edge_type"]}
            if kind == "add_edge" and e.get("attributes"):
                op["attributes"] = e["attributes"]
            if kind == "add_edge" and foreign.kept(payload):
                op[EDGE_EXTRA_KEY] = dict(foreign.kept(payload))
        else:
            continue
        op["ts"] = ts
        if author:
            op["author"] = author
        out.setdefault(member, []).append(op)
    return out


def undo(container: Any, result: MoveResult) -> MoveResult:
    """Put the container back as it was before the gesture. Twice is once."""
    from .links import links_of_graph
    if result.undone:
        return result
    for kind, member, payload in reversed(result.journal):
        if kind == "add_node":
            g = _member(container, member)
            g.nodes = [n for n in g.nodes if n is not payload]
        elif kind == "remove_node":
            g = _member(container, member)
            g.nodes = list(g.nodes) + [payload]
        elif kind == "add_edge":
            g = _member(container, member)
            g.edges = [e for e in g.edges if e is not payload]
        elif kind == "remove_edge":
            g = _member(container, member)
            g.edges = list(g.edges) + [payload]
        elif kind == "add_graph":
            container.graphs.pop(member, None)
            container.layouts.pop(member, None)
        elif kind == "remove_graph":
            graph, layout, was_active = payload
            container.graphs[member] = graph
            if layout is not None:
                container.layouts[member] = layout
            if was_active:
                container.active_graph_id = member
        elif kind == "make_shelf":
            container.shelf = None
        elif kind == "set_aside":
            _member(container, member).set_aside = payload
        elif kind == "layout_groups":
            _member(container, member).layout_groups = payload
    for gid, before in result.links_before.items():
        if gid in container.graphs:
            container.graphs[gid].links = copy.deepcopy(before)
            links_of_graph(container.graphs[gid])
    result.undone = True
    return result


# ── what goes with a selection ──────────────────────────────────────────────

def _adjacency(graph: Any) -> Dict[str, Set[str]]:
    """Outgoing only: what HANGS ON a node is what its edges point at — the
    owner ─has_property→ property ─has_data_provenance→ extractor
    ─extracted_from→ document chain, has_first_epoch, is_in_activity,
    has_semantic_shape → has_linked_resource. Walking both ways would let a
    document shared by two units drag the other unit's chain along."""
    adj: Dict[str, Set[str]] = {}
    for e in graph.edges:
        adj.setdefault(e.edge_source, set()).add(e.edge_target)
    return adj


def _reach(graph: Any, starts: Iterable[str], adj, stop: Set[str]) -> Set[str]:
    """The non-unit, non-frame nodes reachable from ``starts`` without
    passing through a node of ``stop``."""
    seen: Set[str] = set()
    todo = list(starts)
    while todo:
        cur = todo.pop()
        for nxt in adj.get(cur, ()):
            if nxt in seen or nxt in stop:
                continue
            seen.add(nxt)
            todo.append(nxt)
    return seen


def plan_selection(graph: Any, node_ids: Iterable[str]) -> Dict[str, List[str]]:
    """What a selection takes with it: ``{moved, shared}`` — read only."""
    selection = [str(i) for i in node_ids]
    present = {n.node_id: n for n in graph.nodes}
    missing = [i for i in selection if i not in present]
    if missing:
        raise ValueError(f"no node {', '.join(missing)} in the graph '{graph.graph_id}'")
    frames = [i for i in selection if _is_frame(present[i])]
    if frames:
        raise ValueError(f"{', '.join(frames)}: the graph's own frame (graph node, "
                         f"geo position, HDT-O chain) does not move")
    chosen = set(selection)
    boundary = {i for i, n in present.items() if _is_unit(n) or _is_frame(n)}
    adj = _adjacency(graph)
    stop = boundary | chosen
    from_sel = _reach(graph, chosen, adj, stop)
    rest_starts = boundary - chosen
    from_rest = _reach(graph, rest_starts, adj, stop)
    moved = list(selection) + sorted(from_sel - from_rest)
    shared = sorted(from_sel & from_rest)
    return {"moved": moved, "shared": shared}


# ── the gestures ────────────────────────────────────────────────────────────

def _link_key(link):
    return (link["source"], link["edge_type"], link["target"]["graph_id"],
            link["target"]["node_id"])


def _edge_from_link(link: Dict[str, Any]):
    from .edges import Edge
    edge = Edge(link["id"], link["source"], link["target"]["node_id"],
                link["edge_type"], as_written=True)
    foreign.keep(edge, link, foreign.LINK_KEYS)
    if link.get("attributes"):
        edge.attributes = dict(link["attributes"])
    return edge


def _link_from_edge(edge: Any, target_graph: str) -> Dict[str, Any]:
    from .links import normalise_link
    return normalise_link({**foreign.kept(edge), "id": edge.edge_id, "edge_type": edge.edge_type,
                           "source": edge.edge_source,
                           "target": {"graph_id": target_graph,
                                      "node_id": edge.edge_target},
                           "attributes": dict(getattr(edge, "attributes", None) or {})})


def _move(container: Any, source: str, node_ids: Iterable[str], target: str,
          result: MoveResult, j: _Journal, *, whole: bool = False) -> None:
    src = container.graphs.get(source)
    tgt = container.graphs.get(target)
    if src is None or tgt is None:
        raise ValueError(f"no graph '{source if src is None else target}' in this container")
    if source == target:
        raise ValueError("source and target are the same graph")
    if whole:
        moved = [n.node_id for n in src.nodes if not _is_frame(n)]
        shared: List[str] = []
        result.dropped_frame.extend(n.node_id for n in src.nodes if _is_frame(n))
    else:
        plan = plan_selection(src, node_ids)
        moved, shared = plan["moved"], plan["shared"]
    moved_set, shared_set = set(moved), set(shared)
    result.moved.extend(moved)
    result.shared.extend(shared)

    # 1 · nodes into the target (the same id; a node the target already holds
    #     — the same id — is the same node and is not copied twice)
    for nid in moved + shared:
        node = src.find_node_by_id(nid)
        held = tgt.find_node_by_id(nid)
        if held is None:
            j.add_node(target, copy.deepcopy(node) if nid in shared_set else node)
    # 2 · the shared ones to the shelf, the same id
    if shared:
        # the term of a vocabulary is known by its IRI in every graph: it is
        # copied where it is used, and is no piece of a library (MICRO-VOC1)
        to_shelf = [nid for nid in shared if not is_concept(src.find_node_by_id(nid))]
        if to_shelf:
            j.make_shelf()
        for nid in to_shelf:
            if container.shelf.find_node_by_id(nid) is None:
                j.add_node(SHELF, copy.deepcopy(src.find_node_by_id(nid)))
                result.shelved.append(nid)
    # 3 · the edges of the source that touch a moved node
    there = moved_set | shared_set
    for edge in list(src.edges):
        s, t = edge.edge_source, edge.edge_target
        if s not in moved_set and t not in moved_set:
            if s in shared_set and t in shared_set:
                j.add_edge(target, copy.deepcopy(edge))
            continue
        if s in there and t in there:
            j.remove_edge(source, edge)
            j.add_edge(target, edge)
        elif whole and (src.find_node_by_id(s) is not None and _is_frame(src.find_node_by_id(s))
                        or src.find_node_by_id(t) is not None and _is_frame(src.find_node_by_id(t))):
            # merging: the frame of the gathered graph leaves with it
            j.remove_edge(source, edge)
        else:
            # a cut edge: a link in the graph of its source
            j.remove_edge(source, edge)
            if s in moved_set:
                link = _link_from_edge(edge, source)
                links = j.links(target)
            else:
                link = _link_from_edge(edge, target)
                links = j.links(source)
            if all(_link_key(l) != _link_key(link) for l in links):
                links.append(link)
                result.links_made.append(link["id"])
    # 4 · the source's own links whose source node moved go with it
    for link in list(j.links(source)):
        if link["source"] in moved_set:
            j.links(source).remove(link)
            j.links(target).append(link)
    # 5 · every link towards (source, moved node) is re-addressed
    for gid in list(container.graphs):
        graph = container.graphs[gid]
        if not getattr(graph, "links", None):
            continue
        for link in list(j.links(gid)):
            tg = link["target"]
            if tg["graph_id"] == source and tg["node_id"] in moved_set:
                link["target"] = {"graph_id": target, "node_id": tg["node_id"]}
                result.links_retargeted.append(link["id"])
    # 6 · a link whose two ends now meet in one graph is an edge again
    for gid in (source, target):
        graph = container.graphs[gid]
        for link in list(j.links(gid)):
            tg = link["target"]
            if tg["graph_id"] == gid and graph.find_node_by_id(link["source"]) \
                    and graph.find_node_by_id(tg["node_id"]):
                j.links(gid).remove(link)
                j.add_edge(gid, _edge_from_link(link))
                result.links_resolved.append(link["id"])
    # 7 · the moved nodes leave the source
    for nid in moved:
        if src.find_node_by_id(nid) is not None:
            j.remove_node(source, nid)


def move_to_graph(container: Any, source: str, node_ids: Iterable[str],
                  target: str) -> MoveResult:
    """«Move to another graph»: the selection ``node_ids`` of ``source``
    passes to the member graph ``target``, with what hangs on it only;
    what both parts reach is shared (the shelf, the same id); cut edges
    become links. Returns the :class:`MoveResult` (``undo`` takes it back)."""
    result = MoveResult("move_to_graph", source=source, target=target)
    j = _Journal(container, result)
    _move(container, source, node_ids, target, result, j)
    j.close()
    return result


def extract_to_parallel_graph(container: Any, source: str,
                              node_ids: Iterable[str], *,
                              graph_id: Optional[str] = None,
                              name: Optional[str] = None,
                              kind: Optional[str] = None) -> MoveResult:
    """«Extract to a parallel graph»: the selection becomes a NEW member
    graph (``graph_id``, else a uuid), declared ``kind`` (``element`` for a
    movable thing, :func:`s3dgraphy.substudies.set_graph_kind`) when given.
    The rest as :func:`move_to_graph`."""
    from .graph import Graph
    from .substudies import set_graph_kind
    gid = graph_id or str(uuid.uuid4())
    if gid in container.graphs:
        raise ValueError(f"there is already a graph '{gid}'")
    result = MoveResult("extract_to_parallel_graph", source=source, target=gid)
    j = _Journal(container, result)
    graph = Graph(gid, name=name or gid)
    if kind is not None:
        set_graph_kind(graph, kind)
    j.add_graph(graph)
    _move(container, source, node_ids, gid, result, j)
    j.close()
    return result


#: the HDT-O edges of a study towards what it studied (HP23, HP26): they go
#: with a sub-study kept by «Riunisci»
_STUDIED_EDGES = ("study_about_heritage", "studied_specifically")


def _keep_substudy(container: Any, gid: str, into: str, units: List[str],
                   result: MoveResult, j: _Journal) -> None:
    """MICRO-PT74 (E.D., 19 Dec 2026, decision 1): the StudyNode of a
    gathered graph survives in ``into`` as a SPECIFIC study — what the
    datamodel already has for a study inside another, nothing new:

    * the node, the same id, WITHOUT ``hdto_role`` (in ``into`` the study is
      still ``into``'s own; the sub-study is held the way a graph holds the
      main study, :func:`s3dgraphy.substudies.declare_substudy`);
    * its tie ``main ─includes_study→ sub`` (crm:P9), the main held by
      reference when ``into`` lacks it; a study tied to no main one (a file
      before PT56) is tied to ``into``'s own study;
    * its HDT-O edges towards what it studied: ``study_about_heritage``
      (HP23, the HC1 comes too, without its role) and ``studied_specifically``
      (HP26) — and HP26 towards every unit of the gathered graph, which
      ``study_produced_proposition_set`` (HP25) said through the graph node
      that leaves.

    The graph node, the geo position and the rest of the chain (place, twin,
    project) stay in ``dropped_frame``. The main study itself is never
    "kept": it lives in the shelf."""
    from .hdto import _role_node
    from .substudies import SUBSTUDY_EDGE, main_study, reference_copy
    src = container.graphs[gid]
    tgt = container.graphs[into]
    own = _role_node(src, "study")
    if own is None:
        return
    main = main_study(container)
    if main is not None and own.node_id == main.node_id:
        return
    if tgt.find_node_by_id(own.node_id) is None:
        j.add_node(into, reference_copy(own, drop=("hdto_role",)))
    sid = own.node_id
    tied = False
    for edge in list(src.edges):
        if edge.edge_type == SUBSTUDY_EDGE and edge.edge_target == sid:
            holder = src.find_node_by_id(edge.edge_source)
            if tgt.find_node_by_id(edge.edge_source) is None and holder is not None:
                j.add_node(into, reference_copy(holder, drop=("hdto_role",)))
            j.add_edge(into, copy.deepcopy(edge))
            tied = True
        elif edge.edge_source == sid and edge.edge_type in _STUDIED_EDGES:
            target = src.find_node_by_id(edge.edge_target)
            if tgt.find_node_by_id(edge.edge_target) is None:
                if target is None:
                    continue
                j.add_node(into, reference_copy(target, drop=("hdto_role",)))
            j.add_edge(into, copy.deepcopy(edge))
    if not tied:
        host = _role_node(tgt, "study")
        if host is not None and host.node_id != sid:
            from .edges import Edge
            j.add_edge(into, Edge(f"{host.node_id}__{SUBSTUDY_EDGE}__{sid}",
                                  host.node_id, sid, SUBSTUDY_EDGE))
    from .edges import Edge
    for uid in units:
        if tgt.find_node_by_id(uid) is not None:
            j.add_edge(into, Edge(f"{sid}__studied_specifically__{uid}",
                                  sid, uid, "studied_specifically"))
    result.kept_studies.append(sid)


def merge_graphs(container: Any, into: str, others: Iterable[str]) -> MoveResult:
    """«Gather»: every node of each graph of ``others`` passes to ``into``
    (the same ids; a node ``into`` already holds — a shared one — is not
    copied twice), links between them become edges again, and the gathered
    graphs leave the container. The StudyNode of a gathered sub-study
    SURVIVES in ``into`` as a specific study (MICRO-PT74,
    :func:`_keep_substudy`, ``kept_studies``); the rest of their own frame
    (graph node, geo position, the HDT-O chain's other nodes) leaves with
    them and is named in ``dropped_frame`` — minus what ``into`` holds after
    the gesture. :func:`undo` brings everything back."""
    others = [g for g in others if g != into]
    result = MoveResult("merge_graphs", source=",".join(others), target=into)
    j = _Journal(container, result)
    for gid in others:
        frame_from = len(result.dropped_frame)
        groups_from = copy.copy(container.graphs[gid])      # its own list of nodes
        groups_from.nodes = list(groups_from.nodes)
        units = [n.node_id for n in container.graphs[gid].nodes
                 if _is_unit(n)]
        _move(container, gid, (), into, result, j, whole=True)
        _keep_substudy(container, gid, into, units, result, j)
        held = container.graphs[into]
        result.dropped_frame[frame_from:] = [
            nid for nid in result.dropped_frame[frame_from:]
            if held.find_node_by_id(nid) is None]
        leftover = [n.node_id for n in container.graphs[gid].nodes
                    if not _is_frame(n)]
        if leftover:
            result.warnings.append(f"{gid}: {len(leftover)} node(s) not moved")
        for link in list(j.links(gid)):
            j.links(gid).remove(link)
            j.links(into).append(link)
        j.set_aside(into, container.graphs[gid])
        j.layout_groups(into, groups_from)
        j.remove_graph(gid)
    # links of the remaining graphs that still name a gathered graph
    for gid in list(container.graphs):
        for link in list(j.links(gid)):
            if link["target"]["graph_id"] in others:
                link["target"] = {"graph_id": into,
                                  "node_id": link["target"]["node_id"]}
                result.links_retargeted.append(link["id"])
    graph = container.graphs[into]
    for link in list(j.links(into)):
        tg = link["target"]
        if tg["graph_id"] == into and graph.find_node_by_id(tg["node_id"]) \
                and graph.find_node_by_id(link["source"]):
            j.links(into).remove(link)
            j.add_edge(into, _edge_from_link(link))
            result.links_resolved.append(link["id"])
    j.close()
    return result
