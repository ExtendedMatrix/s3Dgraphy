"""Sub-studies, parallel graphs, movable things — what one em.json holds.

MICRO-PT56 (E.D., 13 Dec 2026, design table «sotto-studi, grafi paralleli,
oggetti mobili», approved; guide case the Basilica Iulia — the monument and
its single blocks; second, the faces of Bursich's statues; third, a side
trench with no physical continuity). The decisions, and where each is kept:

1. **The study.** The em.json is the MAIN study (the monument, the
   collection); its StudyNode (HDT-O HC9) lives ONCE, in the shelf
   (:func:`main_study`, :func:`set_main_study`). A graph may carry a
   SUB-STUDY (a block): its own StudyNode (``hdto_role: study``, as every
   graph's study since «lo studio usabile»), tied to the main one as a part
   of it by ``includes_study`` (crm:P9_consists_of, main → sub; connections
   1.6.74 widened the source from ProjectNode to StudyNode: both are
   activities, HC9 ⊑ E65 ⊑ E7 ⊑ E4 Period, and P9 is E4 → E4; HDT-O has no
   HC9 → HC9 property). The edge is written in the sub-study's graph, which
   holds the main StudyNode BY REFERENCE (the same id, the shelf's rule, with
   no ``hdto_role``: in that graph the study is the sub-study). A file with
   one StudyNode per graph and no main study reads as before.
2. **Kinds.** ``header.kind`` gains ``collection`` (:mod:`s3dgraphy.study`);
   a member graph declares what it is in its own section,
   ``graphs.<id>.data.em_kind`` (:func:`graph_kind`, :func:`set_graph_kind`)
   — beside ``em_collection``, never in the ``data`` of a node.
3. **Where things live.** The history of a block lives in the block's
   graph; in the monument the block is ONE SF / RSF tied to the root of the
   block by a link ``equals`` (graph → node, :mod:`s3dgraphy.links`); a
   relation between a unit of the block and a unit of the monument is a link
   written in the graph that uses it. :func:`element_of` answers, from an
   SF of the monument, the graph and the chain of its element.
4. **The block in the monument's space.** The instance has its proxy in the
   monument's space: the geometry property of the SF / RSF (the proxy as EM
   writes it, ``has_property`` → Property(geometry) ``has_semantic_shape`` →
   SemanticShapeNode) whose shape reaches the block's model with
   ``has_linked_resource`` — the SAME ResourceNode the block's own model
   reaches, by id (the shelf's reference), in its local frame — and carrying
   the placement as its ``data.transform`` (the form of
   :mod:`s3dgraphy.geometry.transform`, declared for semantic shapes since
   nodes 1.6.31). :func:`place_instance`, :func:`instance_placement`.
5. **Shared epochs.** :func:`promote_epochs` puts the epochs chosen of a
   graph in the shelf with the same id; :func:`use_shared_epochs` lets
   another graph use them (a reference, the same id). An epoch of a graph
   that is not promoted stays local; the horizons of the container
   (:mod:`s3dgraphy.periodization`) stay the bridge by default.
6. **Moving pieces of graph** — :mod:`s3dgraphy.graph_moves`.
7. **Across em.json files.** An SF / RSF of the host graph carries a
   reference to the element in another em.json (study, graph, node) — the
   model of a landscape's ``composition``: ``graphs.<id>.data.external_links``,
   each like a link with ``target.study`` = ``{id, code, title, path}`` and
   an optional read-only ``copy`` of the element's chain for offline work.
   :func:`resolve_external` reads it whether the file is there or not (said,
   never lost); the truth stays in the file of the piece.
"""

from __future__ import annotations

import copy as _copy
import os
import uuid
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence

#: the key of a member graph's section data that says what the graph is
GRAPH_KIND_KEY = "em_kind"
#: what a member graph may declare (an element: a movable thing with its
#: history; a site; a landscape) — the vocabulary of ``header.kind`` minus
#: the two that only a whole file can be (collection, hdt)
GRAPH_KINDS = ("element", "site", "landscape")

#: the edge from the main study to a sub-study (connections 1.6.74)
SUBSTUDY_EDGE = "includes_study"
#: the key of a member graph's section data holding its references to
#: elements in OTHER em.json files
EXTERNAL_LINKS_KEY = "external_links"

_NS = uuid.uuid5(uuid.NAMESPACE_URL, "https://w3id.org/em/substudies")


def _sid(*parts: str) -> str:
    return str(uuid.uuid5(_NS, "|".join(parts)))


def _data(node: Any) -> Dict[str, Any]:
    if not isinstance(getattr(node, "data", None), dict):
        node.data = {}
    return node.data


def _text(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, dict):
        value = value.get("default") or next(iter(value.values()), None)
    text = str(value).strip() if value is not None else ""
    return text or None


def _graph(container: Any, graph_id: str):
    graph = (getattr(container, "graphs", None) or {}).get(graph_id)
    if graph is None:
        raise ValueError(f"no graph '{graph_id}' in this container")
    return graph


def _ensure_shelf(container: Any):
    if getattr(container, "shelf", None) is None:
        from .shelf import new_shelf
        container.shelf = new_shelf()
    return container.shelf


def _has_edge(graph: Any, src: str, tgt: str, etype: str) -> bool:
    return any(e.edge_source == src and e.edge_target == tgt
               and e.edge_type == etype for e in graph.edges)


def _add_edge(graph: Any, src: str, tgt: str, etype: str) -> str:
    edge_id = f"{src}__{etype}__{tgt}"
    if not _has_edge(graph, src, tgt, etype):
        graph.add_edge(edge_id, src, tgt, etype)
    return edge_id


def reference_copy(node: Any, *, drop: Iterable[str] = ()) -> Any:
    """A node of another member held BY REFERENCE: the same id, a copy of
    the node (the shelf's rule, :func:`s3dgraphy.shelf.instantiate_from_shelf`),
    without the ``data`` keys in ``drop``."""
    out = _copy.deepcopy(node)
    data = getattr(out, "data", None)
    if isinstance(data, dict):
        for key in drop:
            data.pop(key, None)
    return out


# ── 2 · what a member graph is ─────────────────────────────────────────────

def graph_kind(graph: Any) -> Optional[str]:
    """What the member graph declares it is (``data.em_kind``), or None."""
    data = getattr(graph, "data", None)
    value = data.get(GRAPH_KIND_KEY) if isinstance(data, dict) else None
    if isinstance(value, str) and value.strip().lower() in GRAPH_KINDS:
        return value.strip().lower()
    return None


def set_graph_kind(graph: Any, kind: Optional[str]) -> Optional[str]:
    """Declare (or, with None, take away) what a member graph is."""
    data = getattr(graph, "data", None)
    if not isinstance(data, dict):
        graph.data = data = {}
    if kind is None:
        data.pop(GRAPH_KIND_KEY, None)
        return None
    value = str(kind).strip().lower()
    if value not in GRAPH_KINDS:
        raise ValueError(f"a member graph is one of {', '.join(GRAPH_KINDS)}, "
                         f"not {kind!r}")
    data[GRAPH_KIND_KEY] = value
    return value


# ── 1 · the main study and the sub-studies ─────────────────────────────────

def _studies(graph: Any) -> List[Any]:
    return [n for n in getattr(graph, "nodes", []) or []
            if getattr(n, "node_type", None) == "study"]


def main_study(container: Any):
    """The StudyNode of the em.json — the one in the shelf (the one marked
    ``hdto_role: study`` there, else the only one), or None."""
    shelf = getattr(container, "shelf", None)
    if shelf is None:
        return None
    found = _studies(shelf)
    marked = [n for n in found if _data(n).get("hdto_role") == "study"]
    if marked:
        return marked[0]
    return found[0] if len(found) == 1 else None


def set_main_study(container: Any, *, graph_id: Optional[str] = None,
                   name: Optional[str] = None,
                   study_id: Optional[str] = None):
    """Make the main study of the em.json, once, in the shelf.

    ``graph_id``: the study of that graph becomes the main one (the same
    node, the same id: the monument's graph keeps it as its own study).
    Otherwise a new StudyNode named ``name``. An em.json that already has a
    main study keeps it (renamed by a non-empty ``name``). Returns the
    node in the shelf."""
    from .hdto import _role_node
    from .nodes.study_node import StudyNode
    shelf = _ensure_shelf(container)
    current = main_study(container)
    if current is not None:
        if name and name != current.name:
            current.name = name
        return current
    if graph_id is not None:
        own = _role_node(_graph(container, graph_id), "study")
        if own is None:
            raise ValueError(f"the graph '{graph_id}' declares no study")
        node = reference_copy(own)
    else:
        node = StudyNode(study_id or str(uuid.uuid4()), name=name or "")
    _data(node)["hdto_role"] = "study"
    shelf.add_node(node)
    return node


def declare_substudy(container: Any, graph_id: str, *,
                     name: Optional[str] = None,
                     study_id: Optional[str] = None) -> Dict[str, Any]:
    """Make the study of ``graph_id`` a SUB-STUDY of the main one.

    The graph's own study (``hdto_role: study``) is used, or made
    (:func:`s3dgraphy.hdto.declare_hdto`); the main StudyNode is held by
    reference in the graph (same id, no ``hdto_role``) and the edge
    ``main ─includes_study→ sub`` written there. Idempotent. A graph whose
    study IS the main one is refused: a study is not a part of itself."""
    from .hdto import _role_node, declare_hdto
    main = main_study(container)
    if main is None:
        raise ValueError("this em.json has no main study yet (set_main_study)")
    graph = _graph(container, graph_id)
    own = _role_node(graph, "study")
    if own is not None and own.node_id == main.node_id:
        raise ValueError(f"the study of '{graph_id}' is the main study")
    if own is None:
        if study_id:
            from .nodes.study_node import StudyNode
            own = StudyNode(study_id, name=name or "")
            _data(own)["hdto_role"] = "study"
            graph.add_node(own)
        else:
            declare_hdto(graph, study={"name": name or _text(graph.name) or graph_id})
            own = _role_node(graph, "study")
    elif name and name != own.name:
        own.name = name
    if graph.find_node_by_id(main.node_id) is None:
        graph.add_node(reference_copy(main, drop=("hdto_role",)))
    edge_id = _add_edge(graph, main.node_id, own.node_id, SUBSTUDY_EDGE)
    return {"graph_id": graph_id, "main": main.node_id, "study": own.node_id,
            "edge": edge_id}


#: the edges by which a study says what it studied (HDT-O HP23, HP26)
_STUDY_OBJECT_EDGES = ("studied_specifically", "study_about_heritage")


def specific_studies(graph: Any, *, own_id: Optional[str] = None,
                     main_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """The SPECIFIC studies a graph holds (MICRO-PT76, after PT74's
    «Riunisci»): StudyNodes of the graph that are neither its own study
    (``hdto_role: study``) nor the main study held by reference, and that
    are either a part of another study (target of ``includes_study``) or
    say what they studied (``studied_specifically``, HP26;
    ``study_about_heritage``, HP23). Read from the edges, never from a
    role: the datamodel has no ``hdto_role`` for them.

    ``[{id, name, part_of: <study id> | None, objects: [node ids of HP26]}]``
    in the order of the graph's nodes."""
    if own_id is None:
        from .hdto import _role_node
        own = _role_node(graph, "study")
        own_id = own.node_id if own is not None else None
    out: List[Dict[str, Any]] = []
    for node in _studies(graph):
        sid = node.node_id
        if sid in (own_id, main_id) or _data(node).get("hdto_role") == "study":
            continue
        parents = sorted(e.edge_source for e in graph.edges
                         if e.edge_target == sid and e.edge_type == SUBSTUDY_EDGE)
        objects = sorted(e.edge_target for e in graph.edges
                         if e.edge_source == sid
                         and e.edge_type == "studied_specifically")
        about = any(e.edge_source == sid and e.edge_type in _STUDY_OBJECT_EDGES
                    for e in graph.edges)
        if not parents and not about:
            continue
        out.append({"id": sid, "name": _text(node.name),
                    "part_of": parents[0] if parents else None,
                    "objects": objects})
    return out


def study_tree(container: Any) -> Dict[str, Any]:
    """The main study and, per member graph, its study and its role.

    ``{"main": {id, name} | None, "graphs": [{graph_id, kind, study:
    {id, name} | None, role, specific: [...]}]}`` — ``role`` is ``main``
    (the graph's study IS the main one), ``sub`` (tied to it by
    includes_study), ``own`` (a study of its own, not tied: every file
    written before PT56) or None (the graph declares no study);
    ``specific`` lists the specific studies the graph holds
    (:func:`specific_studies`, MICRO-PT76: e.g. the study of a block kept
    by «Riunisci»)."""
    from .hdto import _role_node
    main = main_study(container)
    out: Dict[str, Any] = {
        "main": ({"id": main.node_id, "name": _text(main.name)}
                 if main is not None else None),
        "graphs": []}
    for gid in container.graph_ids():
        graph = container.graphs[gid]
        own = _role_node(graph, "study")
        role = None
        if own is not None:
            if main is not None and own.node_id == main.node_id:
                role = "main"
            elif main is not None and _has_edge(graph, main.node_id,
                                                own.node_id, SUBSTUDY_EDGE):
                role = "sub"
            else:
                role = "own"
        out["graphs"].append({
            "graph_id": gid, "kind": graph_kind(graph),
            "study": ({"id": own.node_id, "name": _text(own.name)}
                      if own is not None else None),
            "role": role,
            "specific": specific_studies(
                graph, own_id=own.node_id if own is not None else None,
                main_id=main.node_id if main is not None else None)})
    return out


# ── 3 · the element of an SF of the monument ──────────────────────────────

_ELEMENT_EDGES = ("equals",)


def _unit_chain(graph: Any, root_id: str) -> List[str]:
    """The units of ``graph`` joined to ``root_id`` through stratigraphic
    relations (any direction) — the history of the element."""
    from .nodes.stratigraphic_node import StratigraphicNode
    units = {n.node_id for n in graph.nodes if isinstance(n, StratigraphicNode)}
    if root_id not in units:
        return [root_id] if graph.find_node_by_id(root_id) is not None else []
    adj: Dict[str, set] = {}
    for e in graph.edges:
        if e.edge_source in units and e.edge_target in units:
            adj.setdefault(e.edge_source, set()).add(e.edge_target)
            adj.setdefault(e.edge_target, set()).add(e.edge_source)
    seen, todo = [root_id], [root_id]
    while todo:
        for nxt in sorted(adj.get(todo.pop(0), ())):
            if nxt not in seen:
                seen.append(nxt)
                todo.append(nxt)
    return seen


def element_of(container: Any, graph_id: str, node_id: str, *,
               base_dir: Optional[str] = None,
               resolver: Optional[Callable[[Dict[str, Any]], Any]] = None
               ) -> Optional[Dict[str, Any]]:
    """Given an SF / RSF of ``graph_id``, the graph and the chain of its
    element — or None when it is tied to none.

    The tie is a link ``equals`` (this file, :mod:`s3dgraphy.links`) or an
    external link ``equals`` (another em.json, :func:`resolve_external`).
    Returns ``{where: "here" | "file" | "copy" | "missing", graph_id,
    root, kind, chain: [node ids], study?, link}``."""
    from .links import links_of_graph
    graph = _graph(container, graph_id)
    for link in links_of_graph(graph):
        if link["source"] != node_id or link["edge_type"] not in _ELEMENT_EDGES:
            continue
        tgt = link["target"]
        other = (container.graphs or {}).get(tgt["graph_id"])
        if other is None:
            return {"where": "missing", "graph_id": tgt["graph_id"],
                    "root": tgt["node_id"], "kind": None, "chain": [],
                    "link": link["id"]}
        return {"where": "here", "graph_id": tgt["graph_id"],
                "root": tgt["node_id"], "kind": graph_kind(other),
                "chain": _unit_chain(other, tgt["node_id"]), "link": link["id"]}
    for ref in external_links(graph):
        if ref["source"] != node_id or ref["edge_type"] not in _ELEMENT_EDGES:
            continue
        got = resolve_external(ref, base_dir=base_dir, resolver=resolver)
        return {"where": got["where"], "graph_id": ref["target"]["graph_id"],
                "root": ref["target"]["node_id"], "kind": got.get("kind"),
                "chain": got.get("chain") or [], "study": ref["target"]["study"],
                "link": ref["id"], "said": got.get("said")}
    return None


def element_instances(container: Any, graph_id: str) -> List[Dict[str, Any]]:
    """The instances of the element ``graph_id`` in the other graphs: every
    link ``equals`` towards a node of it — ``[{graph_id, node_id, root}]``."""
    from .links import links_of_graph
    out = []
    for gid in container.graph_ids():
        if gid == graph_id:
            continue
        for link in links_of_graph(container.graphs[gid]):
            if (link["edge_type"] in _ELEMENT_EDGES
                    and link["target"]["graph_id"] == graph_id):
                out.append({"graph_id": gid, "node_id": link["source"],
                            "root": link["target"]["node_id"]})
    return out


def tie_instance(container: Any, host: Sequence[str], element: Sequence[str]
                 ) -> Dict[str, Any]:
    """Tie the SF / RSF ``host`` = ``(graph_id, node_id)`` to the root of its
    element ``element`` = ``(graph_id, node_id)``: a link ``equals`` written
    in the host graph (:func:`s3dgraphy.links.add_link`)."""
    from .links import add_link
    return add_link(container, tuple(host), tuple(element), "equals")


# ── 4 · the block in the monument's space ─────────────────────────────────

def place_instance(container: Any, graph_id: str, unit_id: str,
                   model_resource_id: str, transform: Optional[Dict[str, Any]]
                   = None, *, name: Optional[str] = None) -> Dict[str, Any]:
    """The proxy of an instance in the host's space, derived from the
    element's model plus a placement.

    The proxy of a unit as EM writes it since 1.6.2
    (:mod:`s3dgraphy.geometry.proxy`, a property with its provenance)::

        SF / RSF ─has_property→ Property(geometry) ─has_semantic_shape→
            SemanticShape(type proxy, data.transform = the placement)
            ─has_linked_resource→ ResourceNode (the element's model)

    The ResourceNode is the SAME the element's own model reaches in its
    graph, held in the host by REFERENCE (the same id: taken from the shelf
    when it is there, else it must already be in the host graph) — the
    model in its local frame; the placement is the shape's
    ``data.transform`` (:mod:`s3dgraphy.geometry.transform`; numbers,
    degrees — a ``transform`` without ``angle_unit`` is taken in degrees,
    since a placement is written today). Ids are stable per (unit, model):
    placing again rewrites the placement, it does not add a proxy."""
    from .geometry.transform import read_transform
    from .nodes.property_node import PropertyNode
    from .nodes.semantic_shape_node import SemanticShapeNode
    from .nodes.stratigraphic_node import StratigraphicNode
    graph = _graph(container, graph_id)
    unit = graph.find_node_by_id(unit_id)
    if not isinstance(unit, StratigraphicNode):
        raise ValueError(f"'{unit_id}' is not a unit of the graph '{graph_id}'")
    resource = graph.find_node_by_id(model_resource_id)
    if resource is None:
        shelf = getattr(container, "shelf", None)
        held = shelf.find_node_by_id(model_resource_id) if shelf is not None else None
        if held is None:
            raise ValueError(f"no resource '{model_resource_id}' in the graph "
                             f"'{graph_id}' nor in the shelf")
        resource = reference_copy(held)
        graph.add_node(resource)
    if getattr(resource, "node_type", None) != "resource":
        raise ValueError(f"'{model_resource_id}' is not a ResourceNode")
    given = dict(transform or {})
    given.setdefault("angle_unit", "deg")
    placement, _old = read_transform(given)
    shape_id = _sid("instance-shape", graph_id, unit_id, model_resource_id)
    prop_id = _sid("instance-geometry", graph_id, unit_id, model_resource_id)
    shape = graph.find_node_by_id(shape_id)
    if shape is None:
        shape = SemanticShapeNode(shape_id, name=name or f"{unit.name} (placed)",
                                  type="proxy")
        graph.add_node(shape)
    if graph.find_node_by_id(prop_id) is None:
        graph.add_node(PropertyNode(prop_id, "geometry", value=shape_id,
                                    property_type="geometry"))
    _data(shape)["transform"] = placement
    if hasattr(shape, "transform"):
        shape.transform = placement
    _add_edge(graph, unit_id, prop_id, "has_property")
    _add_edge(graph, prop_id, shape_id, "has_semantic_shape")
    _add_edge(graph, shape_id, model_resource_id, "has_linked_resource")
    return {"property_id": prop_id, "shape_id": shape_id,
            "resource_id": model_resource_id, "transform": placement}


def instance_placement(container: Any, graph_id: str, unit_id: str
                       ) -> List[Dict[str, Any]]:
    """The proxies of a unit that reach a model with a placement:
    ``[{property_id, shape_id, resource_id, transform}]`` (the geometry
    properties of the unit whose shape reaches a resource)."""
    from .geometry.transform import read_transform
    graph = _graph(container, graph_id)
    out = []
    props = [e.edge_target for e in graph.edges
             if e.edge_source == unit_id and e.edge_type == "has_property"]
    for prop in props:
        for e in graph.edges:
            if e.edge_source != prop or e.edge_type != "has_semantic_shape":
                continue
            shape = graph.find_node_by_id(e.edge_target)
            raw = _data(shape).get("transform") if shape is not None else None
            for r in graph.edges:
                if r.edge_source == e.edge_target and r.edge_type == "has_linked_resource":
                    out.append({"property_id": prop, "shape_id": e.edge_target,
                                "resource_id": r.edge_target,
                                "transform": read_transform(raw)[0] if raw else None})
    return out


# ── 5 · shared epochs ──────────────────────────────────────────────────────

def _epochs(graph: Any) -> List[Any]:
    return [n for n in graph.nodes if getattr(n, "node_type", None) == "EpochNode"]


def promote_epochs(container: Any, graph_id: str,
                   epoch_ids: Optional[Iterable[str]] = None,
                   *, to_graphs: Optional[Iterable[str]] = None
                   ) -> Dict[str, Any]:
    """«Promote to main graph»: the chosen epochs of ``graph_id`` (all of
    them when ``epoch_ids`` is None) go to the shelf with the same id; each
    graph of ``to_graphs`` (default: none) is given them as shared epochs
    (:func:`use_shared_epochs`). The epochs not chosen stay local.
    Returns ``{promoted, already, graphs}``."""
    graph = _graph(container, graph_id)
    shelf = _ensure_shelf(container)
    wanted = None if epoch_ids is None else set(epoch_ids)
    promoted, already = [], []
    for epoch in _epochs(graph):
        if wanted is not None and epoch.node_id not in wanted:
            continue
        if shelf.find_node_by_id(epoch.node_id) is not None:
            already.append(epoch.node_id)
            continue
        shelf.add_node(reference_copy(epoch))
        promoted.append(epoch.node_id)
    if wanted is not None:
        missing = wanted - {e.node_id for e in _epochs(graph)}
        if missing:
            raise ValueError(f"no epoch {', '.join(sorted(missing))} in '{graph_id}'")
    chosen = promoted + already
    graphs = {}
    for gid in to_graphs or ():
        graphs[gid] = use_shared_epochs(container, gid, chosen)["added"]
    return {"promoted": promoted, "already": already, "graphs": graphs}


def shared_epochs(container: Any) -> List[Any]:
    """The epochs of the shelf — the ones every graph may use."""
    shelf = getattr(container, "shelf", None)
    return _epochs(shelf) if shelf is not None else []


def use_shared_epochs(container: Any, graph_id: str,
                      epoch_ids: Optional[Iterable[str]] = None) -> Dict[str, Any]:
    """Give ``graph_id`` the shared epochs (all, or ``epoch_ids``) by
    reference — the same id. Returns ``{added, present}``."""
    graph = _graph(container, graph_id)
    wanted = None if epoch_ids is None else set(epoch_ids)
    added, present = [], []
    for epoch in shared_epochs(container):
        if wanted is not None and epoch.node_id not in wanted:
            continue
        if graph.find_node_by_id(epoch.node_id) is not None:
            present.append(epoch.node_id)
            continue
        graph.add_node(reference_copy(epoch))
        added.append(epoch.node_id)
    return {"added": added, "present": present}


def epoch_scope(container: Any, graph_id: str) -> Dict[str, List[str]]:
    """The epochs of a graph, told apart: ``shared`` (in the shelf, the same
    id) and ``local`` (its own)."""
    graph = _graph(container, graph_id)
    shelf_ids = {e.node_id for e in shared_epochs(container)}
    out: Dict[str, List[str]] = {"shared": [], "local": []}
    for epoch in _epochs(graph):
        out["shared" if epoch.node_id in shelf_ids else "local"].append(epoch.node_id)
    return out


# ── 7 · references to an element in ANOTHER em.json ───────────────────────

def _normalise_external(raw: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    tgt = raw.get("target")
    if not isinstance(tgt, dict):
        return None
    study = tgt.get("study")
    if isinstance(study, str):
        study = {"id": study}
    if not isinstance(study, dict):
        return None
    study = {k: _text(study.get(k)) for k in ("id", "code", "title", "path")}
    tg, tn = _text(tgt.get("graph_id")), _text(tgt.get("node_id"))
    src, etype = _text(raw.get("source")), _text(raw.get("edge_type"))
    if not (tn and src and etype and (study["id"] or study["code"] or study["path"])):
        return None
    out = {"id": _text(raw.get("id")) or f"{src}__{etype}__ext::{tn}",
           "edge_type": etype, "source": src,
           "target": {"study": study, "graph_id": tg, "node_id": tn}}
    if isinstance(raw.get("copy"), dict):
        out["copy"] = raw["copy"]
    return out


def external_links(graph: Any) -> List[Dict[str, Any]]:
    """The references of ``graph`` to elements in other em.json files (the
    malformed ones left out). Never None."""
    data = getattr(graph, "data", None)
    raw = data.get(EXTERNAL_LINKS_KEY) if isinstance(data, dict) else None
    return [r for r in (_normalise_external(x) for x in (raw or [])) if r]


def add_external_link(container: Any, graph_id: str, node_id: str, *,
                      study: Dict[str, Any], target_graph_id: Optional[str],
                      target_node_id: str, edge_type: str = "equals",
                      link_id: Optional[str] = None) -> Dict[str, Any]:
    """Write in ``graph_id`` a reference from its SF / RSF ``node_id`` to the
    element ``(study, graph, node)`` of another em.json. ``study`` is
    ``{id, code, title, path}`` (``path`` relative to this file's folder).
    Idempotent on (source, edge type, target)."""
    from .nodes.stratigraphic_node import StratigraphicNode
    graph = _graph(container, graph_id)
    if not isinstance(graph.find_node_by_id(node_id), StratigraphicNode):
        raise ValueError(f"'{node_id}' is not a unit of the graph '{graph_id}'")
    ref = _normalise_external({"id": link_id, "edge_type": edge_type,
                               "source": node_id,
                               "target": {"study": study,
                                          "graph_id": target_graph_id,
                                          "node_id": target_node_id}})
    if ref is None:
        raise ValueError("a reference names a study (id, code or path) and a node")
    data = _data(graph)
    raw = data.setdefault(EXTERNAL_LINKS_KEY, [])
    for existing in external_links(graph):
        if (existing["source"], existing["edge_type"], existing["target"]) == (
                ref["source"], ref["edge_type"], ref["target"]):
            return existing
    raw.append(_copy.deepcopy(ref))
    return ref


def _chain_payload(graph: Any, root_id: str) -> Dict[str, Any]:
    from .exporter.emjson_exporter import _edge_payload, _node_payload
    ids = _unit_chain(graph, root_id)
    keep = set(ids)
    return {"graph_id": graph.graph_id, "kind": graph_kind(graph),
            "root": root_id, "chain": ids,
            "nodes": [_node_payload(n) for n in graph.nodes if n.node_id in keep],
            "edges": [_edge_payload(e) for e in graph.edges
                      if e.edge_source in keep and e.edge_target in keep]}


def refresh_external_copy(container: Any, graph_id: str, link_id: str,
                          other: Any, *, at: Optional[str] = None) -> Dict[str, Any]:
    """Write in the reference the READ-ONLY copy of the element's chain,
    taken from ``other`` (the other em.json, as a Container), for offline
    work. The copy is a cache: the truth stays in the file of the piece."""
    graph = _graph(container, graph_id)
    raw = _data(graph).get(EXTERNAL_LINKS_KEY) or []
    for i, item in enumerate(raw):
        ref = _normalise_external(item)
        if ref is None or ref["id"] != link_id:
            continue
        tgt = ref["target"]
        source_graph = _find_graph(other, tgt["graph_id"], tgt["node_id"])
        if source_graph is None:
            raise ValueError(f"the other em.json has no node '{tgt['node_id']}'")
        if at is None:
            from .editorial import now_iso
            at = now_iso()
        payload = _chain_payload(source_graph, tgt["node_id"])
        payload["read_only"] = True
        payload["copied_at"] = at
        version = getattr(other, "version", None)
        if version is not None and getattr(version, "id", None):
            payload["version"] = version.id
        item = dict(item)
        item["copy"] = payload
        raw[i] = item
        return payload
    raise ValueError(f"no external link '{link_id}' in the graph '{graph_id}'")


def _find_graph(container: Any, graph_id: Optional[str], node_id: str):
    graphs = getattr(container, "graphs", None) or {}
    if graph_id and graph_id in graphs:
        return graphs[graph_id] if graphs[graph_id].find_node_by_id(node_id) else None
    for g in graphs.values():
        if g.find_node_by_id(node_id) is not None:
            return g
    return None


def resolve_external(ref: Dict[str, Any], *, base_dir: Optional[str] = None,
                     resolver: Optional[Callable[[Dict[str, Any]], Any]] = None
                     ) -> Dict[str, Any]:
    """Read a reference to an element of another em.json.

    The file is looked for by ``resolver(study)`` (a catalogue: returns a
    Container, a document dict or a path) and else at ``study.path``
    relative to ``base_dir``. Found → ``where: "file"`` and the chain read
    from it; not found → the read-only copy (``where: "copy"``) when there
    is one, else ``where: "missing"`` — always with ``said``, the sentence
    for a person: a reference whose file is missing is said, never lost."""
    ref = _normalise_external(ref) or ref
    tgt = ref["target"]
    study = tgt["study"]
    other = None
    if resolver is not None:
        try:
            other = resolver(study)
        except Exception:  # noqa: BLE001 — a failing catalogue is a missing file
            other = None
    if other is None and study.get("path"):
        path = study["path"]
        if base_dir and not os.path.isabs(path):
            path = os.path.join(base_dir, path)
        if os.path.exists(path):
            other = path
    label = study.get("title") or study.get("code") or study.get("id") or study.get("path")
    if other is not None:
        from .container import Container, load_container_file, parse_container
        try:
            if isinstance(other, str):
                other, _w = load_container_file(other)
            elif isinstance(other, dict):
                other, _w = parse_container(other)
        except Exception as exc:  # noqa: BLE001 — unreadable is missing, said
            other = None
            why = f"the em.json of «{label}» is not readable ({exc})"
        else:
            if isinstance(other, Container):
                g = _find_graph(other, tgt["graph_id"], tgt["node_id"])
                if g is not None:
                    chain = _chain_payload(g, tgt["node_id"])
                    return {"where": "file", "kind": chain["kind"],
                            "chain": chain["chain"], "graph_id": g.graph_id,
                            "said": None}
                why = (f"the em.json of «{label}» has no node "
                       f"'{tgt['node_id']}'")
            else:
                why = f"the em.json of «{label}» was not found"
    else:
        why = f"the em.json of «{label}» was not found"
    cached = ref.get("copy")
    if isinstance(cached, dict) and cached.get("chain"):
        return {"where": "copy", "kind": cached.get("kind"),
                "chain": list(cached["chain"]), "graph_id": cached.get("graph_id"),
                "copied_at": cached.get("copied_at"),
                "said": why + f"; read from the read-only copy of "
                              f"{cached.get('copied_at') or 'an unknown date'}"}
    return {"where": "missing", "kind": None, "chain": [], "said": why}
