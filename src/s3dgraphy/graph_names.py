"""The name of a graph: one reading, one way to change it (MICRO-GN1).

**The name of a graph is the name of its** ``GraphNode`` (E.D., 1 Jan 2027).
The header of the section (``graph.name`` in the em.json, :attr:`Graph.name`
in memory) has no clock and no operation can address it: in a room, whoever
renamed the graph renamed only their own copy. The node already travels like
every other, with its author and its instant; the header is its mirror, still
written, so that an older reader finds the name where it always was.

Everybody reads with :func:`graph_name` and renames with
:func:`set_graph_name`; both take a :class:`~s3dgraphy.graph.Graph` or an
em.json graph section (what a room holds).

WHICH NAME ANSWERS

1. The name somebody WROTE on the node: the one with a clock of its own
   (``data.field_clocks.name``). It wins over the header, which an older
   program leaves behind when the change arrives as an operation.
2. Else the header. A node's name without a clock is not an act: it is what the
   program that made the node put there (measured on the 88 real graphs that
   have a node: «Graph» in 74, another placeholder in 3, a copy of the header
   in 11), so it never covers the header.
3. Else the name of the node, unless it is a :data:`PLACEHOLDER_NAMES`.

The CRDT holds the same rule (:mod:`s3dgraphy.crdt`): the birth of a graph node
does not date its name, and an operation that names the node moves the header.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional, Tuple

#: The type of the node of the graph itself.
GRAPH_NODE_TYPE = "graph"

#: What programs put on a graph node when nobody had named the graph. «{}» is
#: an empty multilingual name written as text (``hdto`` before MICRO-GN1).
PLACEHOLDER_NAMES = frozenset({"", "Graph", "Proposition set", "{}"})


def text_of(value: Any) -> str:
    """A name as one string: a multilingual ``{"default": …}`` gives its
    default, else its first language; None gives ``""``."""
    if isinstance(value, dict):
        value = value.get("default") or next((v for v in value.values() if v), None)
    return str(value).strip() if value is not None else ""


def is_placeholder(value: Any) -> bool:
    return text_of(value) in PLACEHOLDER_NAMES


def _graph_nodes(target: Any) -> List[Tuple[str, str, Dict[str, Any]]]:
    """``(id, name, data)`` of each graph node of a Graph or of a section."""
    if isinstance(target, dict):
        return [(str(n.get("id")), text_of(n.get("name")),
                 n["data"] if isinstance(n.get("data"), dict) else {})
                for n in target.get("nodes") or []
                if isinstance(n, dict) and n.get("node_type") == GRAPH_NODE_TYPE]
    out = []
    for n in getattr(target, "_nodes", None) or []:
        if getattr(n, "node_type", None) == GRAPH_NODE_TYPE:
            data = getattr(n, "data", None)
            out.append((str(n.node_id), text_of(n.name), data if isinstance(data, dict) else {}))
    return out


def written_name(target: Any) -> Optional[Tuple[str, str]]:
    """``(node id, name)`` of the graph node whose name somebody wrote (rule 1),
    None when nobody did. With more than one the newest clock answers, so two
    copies agree whatever arrived first."""
    from .crdt import FIELD_CLOCKS_KEY, Clock, clock_order, tie_rank
    best = None
    for node_id, name, data in _graph_nodes(target):
        clocks = data.get(FIELD_CLOCKS_KEY)
        clock = Clock.from_dict(clocks.get("name")) if isinstance(clocks, dict) else Clock()
        if not clock.stamped:
            continue
        if best is not None:
            order = clock_order(clock, best[0])
            if order < 0 or (order == 0 and (tie_rank(name), node_id) <= (tie_rank(best[2]), best[1])):
                continue
        best = (clock, node_id, name)
    return (best[1], best[2]) if best is not None else None


def _header(target: Any) -> str:
    return text_of(target.get("name") if isinstance(target, dict)
                   else getattr(target, "_name", None))


def graph_name(target: Any) -> str:
    """The name of a graph (a Graph or an em.json section), ``""`` when it has
    none. THE reading: see the module for which name answers."""
    if getattr(target, "name_is_its_own", False):
        return _header(target)
    written = written_name(target)
    if written is not None:
        return written[1]
    header = _header(target)
    if header:
        return header
    named = sorted((i, n) for i, n, _ in _graph_nodes(target) if not is_placeholder(n))
    return named[0][1] if named else ""


def _clock_now(target: Any) -> str:
    """Now, and later than the name this copy shows: whoever renames what they
    see comes after it, even on a machine whose clock is behind."""
    from .crdt import FIELD_CLOCKS_KEY, Clock, clock_order
    from .editorial import now_op_iso
    from .room_base import _just_after
    now = now_op_iso()
    for _, _, data in _graph_nodes(target):
        clock = Clock.from_dict((data.get(FIELD_CLOCKS_KEY) or {}).get("name"))
        if clock.stamped and clock_order(clock, Clock(ts=now)) >= 0:
            now = _just_after(clock.ts) or now
    return now


def set_graph_name(target: Any, name: Any, *, author: Optional[str] = None,
                   at: Optional[str] = None) -> Dict[str, Any]:
    """Rename a graph (a Graph or an em.json section): THE way to do it.

    Writes the name on the graph node with its clock (``author``, ``at``: now
    by default) and mirrors it in the header. A graph without a graph node gets
    one, ``<graph_id>_graphroot``, born with the name the graph had. An empty
    name is a name taken away.

    Returns ``{"before", "name", "node_id", "changed", "ops"}``. ``ops`` are
    the operations that say the same to a room, in order, already stamped.
    Undoing is ``set_graph_name(target, before)``: a new act, which reaches
    everybody. Never undo by removing the node. Renaming to the name the graph
    has changes nothing and gives no operation."""
    from .crdt import apply_op_to_section, make_op
    from .editorial import normalize_orcid
    new, before = text_of(name), graph_name(target)
    nodes = sorted(_graph_nodes(target))
    written = written_name(target)
    node_id = written[0] if written else (nodes[0][0] if nodes else None)
    if new == before:
        return {"before": before, "name": new, "node_id": node_id, "changed": False, "ops": []}
    ts = at or _clock_now(target)
    by = (normalize_orcid(author) or str(author)) if author else None
    ops = []
    if node_id is None:
        gid = target.get("graph_id") if isinstance(target, dict) else target.graph_id
        node_id = f"{gid}_graphroot"
        ops.append(make_op("add_node", ts=ts, author=by, id=node_id, node={
            "id": node_id, "node_type": GRAPH_NODE_TYPE, "name": before or "Graph",
            "description": "", "data": {}}))
    ops.append(make_op("update_field", ts=ts, author=by, node_id=node_id, field="name", value=new))
    section = target if isinstance(target, dict) else _section_of(target)
    # on copies: what a section takes from an operation it then writes on
    results = [apply_op_to_section(section, copy.deepcopy(op)) for op in ops]
    if not results[-1].applied:
        # an `at` older than the name that is there: said, not forced
        return {"before": before, "name": graph_name(target), "node_id": node_id,
                "changed": False, "ops": [], "reason": results[-1].reason}
    if section is not target:
        _write_back(target, section, node_id)
    return {"before": before, "name": new, "node_id": node_id, "changed": True, "ops": ops}


def _section_of(graph: Any) -> Dict[str, Any]:
    """The graph nodes of a Graph as a section the CRDT can write on."""
    return {"graph_id": graph.graph_id, "name": _header(graph), "edges": [],
            "nodes": [{"id": i, "node_type": GRAPH_NODE_TYPE, "name": n,
                       "data": {k: (dict(v) if isinstance(v, dict) else v) for k, v in d.items()}}
                      for i, n, d in _graph_nodes(graph)]}


def _write_back(graph: Any, section: Dict[str, Any], node_id: str) -> None:
    payload = next(n for n in section["nodes"] if n["id"] == node_id)
    node = graph.find_node_by_id(node_id)
    if node is None:
        from .nodes.graph_node import GraphNode
        node = GraphNode(node_id)
        graph.add_node(node)
    node.name = payload["name"]
    node.data = payload["data"]
    graph._name = _shaped(getattr(graph, "_name", None), payload["name"])


def _shaped(like: Any, name: str) -> Any:
    """``name`` in the shape the graph kept its own: a string stays a string,
    anything else is the multilingual dict of the reader."""
    if isinstance(like, str):
        return name
    return {"default": name} if name else {}


def name_for_attribute(graph: Any) -> Any:
    """What :attr:`Graph.name` answers: the value as it was given, unless the
    graph has another name by :func:`graph_name`."""
    kept = getattr(graph, "_name", None)
    name = graph_name(graph)
    return kept if text_of(kept) == name else _shaped(kept, name)


def assign_name(graph: Any, value: Any) -> None:
    """``graph.name = value``: the header AND the graph node, when there is one.

    A name written on the node before is replaced by a later one (without an
    author: an assignment does not say whose). A name nobody had written stays
    without a clock, so that an importer naming what it builds gives the same
    graph every time. Nothing here tells a room: :func:`set_graph_name` does."""
    if not getattr(graph, "name_is_its_own", False) and text_of(value) != graph_name(graph):
        if written_name(graph) is not None:
            set_graph_name(graph, value)
        else:
            for node in getattr(graph, "_nodes", None) or []:
                if getattr(node, "node_type", None) == GRAPH_NODE_TYPE and text_of(value):
                    node.name = text_of(value)
    graph._name = value


def follow_node(section: Dict[str, Any]) -> None:
    """Move the header of a section to the name somebody wrote on its graph
    node. Nothing to do when nobody did."""
    written = written_name(section)
    if written is None:
        return
    if written[1]:
        section["name"] = written[1]
    else:
        section.pop("name", None)


def name_disagreement(header: Any, target: Any) -> Optional[str]:
    """The sentence of a reader that finds another name in the header than the
    one written on the node, or None: no name goes without a word."""
    header, name = text_of(header), graph_name(target)
    if not header or header == name:
        return None
    return (f"the graph has two names: «{name}» on its graph node and «{header}» in the "
            f"header of the file. The node answers (its name has an author and an instant, "
            f"the header has none); rename the graph if «{header}» is the right one")
