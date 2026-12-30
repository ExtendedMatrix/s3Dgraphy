"""The keys of ``node.data`` nobody declares (MICRO-PYA1, E.D. 29 Dec 2026).

What a tool writes in a node's ``data`` under a name the datamodel does not
list for that type of node is read by nobody else: another tool may clean it,
and it may not come back. s3Dgraphy does not refuse it, it SAYS it — when it
writes an em.json, exports to GraphML or RDF, imports an em.json — in one
warning, grouped by type of node and key.

* :func:`undeclared_data` lists the undeclared keys of a graph,
  :func:`undeclared_in_document` those of an em.json already parsed;
* :func:`remove_undeclared` takes them out of a graph, on request only;
* :func:`sentence` is the warning.

A key is NOT reported when it is

* declared: a ``properties`` or ``fields`` entry of the node datamodel, on the
  type or on one it descends from;
* technical (:data:`TECHNICAL_KEYS`): the identity, the clocks of the
  synchronisation, the drawing of a GraphML;
* technical for its type: a ``technical_keys`` entry of the node datamodel, on
  the type or on one it descends from (MICRO-PYA5, node datamodel 1.6.108). It
  says nothing about the thing: identity, bookkeeping of a synchronisation,
  facts of a file, drawing, how a tool computed. :data:`LIBRARY_KEYS` is the
  reading of those entries, not a second list;
* of a declared family of flat keys: ``written_in.description`` is one of
  ``written_in.*``, an entry whose name ends in ``.*``, or one that says
  ``flat_keys`` (``scheda_links``) (MICRO-SF253, node datamodel 1.6.111);
* of an extension: a name with a prefix (``simx:mass``; ``pyarchinit.saggio``,
  which the group projector writes), or any key of a node whose type is not of
  this datamodel.
"""
from __future__ import annotations

import json
import warnings
from functools import lru_cache
from importlib.resources import files
from typing import Any, Dict, FrozenSet, Iterable, List, Optional, Tuple

WHY = ("dato non dichiarato: nessun altro strumento lo legge, può essere ripulito "
       "altrove e potrebbe non tornare indietro")


#: entries (type of node, key) the warning writes out; the function lists all
MAX_LINES = 20


class UndeclaredDataWarning(UserWarning):
    """A graph carries ``data`` keys the datamodel does not declare."""


#: never a datum about the thing
TECHNICAL_KEYS: FrozenSet[str] = frozenset({
    "node_uuid", "entity_uuid", "importer_id", "original_id", "original_emid",
    "graph_id", "field_clocks", "injected_by", "_aux_overrides", "aux_volatile"})

@lru_cache(maxsize=1)
def _declared_by_class() -> Dict[str, FrozenSet[str]]:
    """``{class: keys}`` of the node datamodel, the class's own."""
    return _keys_by_class("properties", "fields")


@lru_cache(maxsize=1)
def technical_keys() -> Dict[str, Tuple[str, ...]]:
    """``{class: keys}`` the node datamodel declares as technical."""
    return {c: tuple(sorted(k)) for c, k in _keys_by_class("technical_keys").items() if k}


def __getattr__(name: str) -> Any:
    # the table of PYA1 is now the reading of the datamodel (MICRO-PYA5)
    if name == "LIBRARY_KEYS":
        return technical_keys()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _keys_by_class(*blocks: str) -> Dict[str, FrozenSet[str]]:
    doc = json.loads((files("s3dgraphy") / "JSON_config" / "s3Dgraphy_node_datamodel.json")
                     .read_text(encoding="utf-8"))
    found: Dict[str, set] = {}

    def walk(entry: Any) -> None:
        if not isinstance(entry, dict):
            return
        if isinstance(entry.get("class"), str):
            keys = found.setdefault(entry["class"], set())
            for block in blocks:
                rows = entry.get(block)
                if isinstance(rows, dict):
                    # «removed.ts» declares the object «removed»;
                    # «written_in.*» the flat keys «written_in.<field>»
                    keys.update(k if k.endswith(".*") else k.split(".", 1)[0]
                                for k in map(str, rows))
                    keys.update(f"{k}.*" for k, spec in rows.items()
                                if isinstance(spec, dict) and spec.get("flat_keys"))
        for value in entry.values():
            walk(value)

    walk(doc)
    return {c: frozenset(k) for c, k in found.items()}


@lru_cache(maxsize=None)
def _known(cls: type) -> FrozenSet[str]:
    from .exporter.emjson_exporter import (_LIFTED_ATTRS, CALCULATED_KEYS,
                                           GRAPHML_DRAWING_KEYS)
    keys = set(TECHNICAL_KEYS) | set(_LIFTED_ATTRS) | set(CALCULATED_KEYS) \
        | set(GRAPHML_DRAWING_KEYS) | {"name", "description"}
    declared, technical = _declared_by_class(), technical_keys()
    for klass in cls.__mro__:
        keys |= declared.get(klass.__name__, frozenset())
        keys |= set(technical.get(klass.__name__, ()))
    return frozenset(keys)


def known_keys(node_type: Any) -> Optional[FrozenSet[str]]:
    """The keys known on nodes of that type; None for a type that is not of
    this datamodel (its keys are its owner's)."""
    from .nodes.base_node import Node
    from .nodes.cidoc_entity_node import node_class_for_type
    cls = Node if node_type == "Node" else node_class_for_type(node_type)
    return None if cls is None else _known(cls)


def _group(rows: Iterable[Tuple[Any, Any, Any, Any]]) -> List[Dict[str, Any]]:
    """``(id, name, node_type, data)`` → one entry per type and key."""
    known: Dict[Any, Optional[FrozenSet[str]]] = {}
    found: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for node_id, name, node_type, data in rows:
        if not isinstance(data, dict) or not data:
            continue
        kind = node_type if isinstance(node_type, str) else str(node_type)
        if kind not in known:
            known[kind] = known_keys(kind)
        ours = known[kind]
        if ours is None:
            continue
        for key, value in data.items():
            if key in ours or f"{str(key).split('.', 1)[0]}.*" in ours \
                    or value in (None, "", [], {}) \
                    or ":" in str(key) or str(key).startswith("pyarchinit."):
                continue
            entry = found.setdefault((kind, str(key)), {
                "node_type": kind, "key": str(key), "nodes": [], "names": []})
            entry["nodes"].append(node_id)
            entry["names"].append(str(name or node_id))
    return [found[k] for k in sorted(found)]


def _graph_rows(graph: Any):
    from .nodes.base_node import Node
    for node in getattr(graph, "nodes", None) or []:
        to_data = getattr(node, "to_data", None)
        data = to_data() if callable(to_data) else getattr(node, "data", None)
        attrs = getattr(node, "attributes", None)
        both = {**(attrs if isinstance(attrs, dict) else {}),
                **(data if isinstance(data, dict) else {})}
        kind = getattr(node, "node_type", None) or type(node).__name__
        if type(node) is Node and kind not in ("Node",) and kind not in Node.node_type_map:
            continue                      # a type nobody here knows
        yield node.node_id, getattr(node, "name", None), kind, both


def undeclared_data(graph: Any) -> List[Dict[str, Any]]:
    """The undeclared keys of a graph: ``[{node_type, key, nodes, names}]``,
    one entry per type of node and key, sorted."""
    return _group(_graph_rows(graph))


def undeclared_in_payloads(payloads: Iterable[Any]) -> List[Dict[str, Any]]:
    """The same, of the node objects of an em.json."""
    return _group((n.get("id"), n.get("name"), n.get("node_type"), n.get("data"))
                  for n in payloads if isinstance(n, dict))


def undeclared_in_document(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The same, of a whole em.json (one graph, or a container)."""
    members = doc.get("graphs")
    sections = (list(members.values()) if isinstance(members, dict)
                else [doc.get("graph")])
    return undeclared_in_payloads(
        n for s in sections if isinstance(s, dict) for n in s.get("nodes") or [])


def joined(lists: Iterable[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """The entries of several graphs, one per type of node and key."""
    found: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for rows in lists:
        for r in rows:
            entry = found.setdefault((r["node_type"], r["key"]),
                                     {**r, "nodes": [], "names": []})
            entry["nodes"] += r["nodes"]
            entry["names"] += r["names"]
    return [found[k] for k in sorted(found)]


def remove_undeclared(graph: Any, keys: Optional[Iterable[str]] = None) -> List[Dict[str, Any]]:
    """Take the undeclared keys out of the nodes, in place (only ``keys``, when
    given). Returns what was removed, as :func:`undeclared_data` lists it.
    Nothing else calls it: whoever cleans a graph has seen the list."""
    only = None if keys is None else set(keys)
    rows = [r for r in undeclared_data(graph) if only is None or r["key"] in only]
    by_id: Dict[Any, set] = {}
    for row in rows:
        for node_id in row["nodes"]:
            by_id.setdefault(node_id, set()).add(row["key"])
    for node in graph.nodes:
        for key in by_id.get(node.node_id, ()):
            for store in (getattr(node, "data", None), getattr(node, "attributes", None)):
                if isinstance(store, dict):
                    store.pop(key, None)
    return rows


def sentence(rows: List[Dict[str, Any]]) -> Optional[str]:
    """The warning, or None when there is nothing to say."""
    if not rows:
        return None
    nodes = {n for r in rows for n in r["nodes"]}
    lines = [f"DATI NON DICHIARATI — {len({r['key'] for r in rows})} chiavi in node.data, "
             f"su {len(nodes)} nodi. {WHY[0].upper()}{WHY[1:]}."]
    for r in rows[:MAX_LINES]:
        names = r["names"]
        lines.append(f"  · {r['node_type']} · {r['key']} — {len(names)} nodi: "
                     f"{', '.join(names[:3])}{'…' if len(names) > 3 else ''}")
    if len(rows) > MAX_LINES:
        lines.append(f"  … e altre {len(rows) - MAX_LINES} voci: "
                     f"s3dgraphy.undeclared.undeclared_data(grafo) le elenca tutte")
    return "\n".join(lines)


def warn(rows: List[Dict[str, Any]], stacklevel: int = 3) -> None:
    """Say it to whoever writes a graph (a writer has no list of warnings)."""
    text = sentence(rows)
    if text:
        warnings.warn(text, UndeclaredDataWarning, stacklevel=stacklevel)
