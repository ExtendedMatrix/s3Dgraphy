"""What this library does not know, and keeps (MICRO-EXT1, E.D., 28 Dec 2026).

**Opening a file never asks for an extension.** An em.json written with an
extension that is not here opens, is edited and is saved without it, and
nothing of it is lost: a node or an edge of a type outside the datamodel, a key
nobody here knows at any level, a member that cannot be read, a declared
vocabulary or profile go back to the file as they were.

This module holds the parts of the rule every reader and writer shares:

* :func:`node_type_known` / :func:`edge_type_known` — the ONE answer to «does
  this datamodel know the type?» (:meth:`Graph.add_edge` with ``keep_unknown``
  asks it; before, the reader asked one list and ``Edge`` another, so an edge
  announced as kept was dropped);
* :func:`keep` / :func:`put_back` — the unknown keys of an object, held on its
  ``foreign`` attribute and written back verbatim;
* :class:`Unknown` — what a reading met, and the ONE sentence that says it.
"""
from __future__ import annotations

import copy
from collections import Counter
from typing import Any, Dict, Iterable, List, Mapping, Optional

#: The keys each object of an em.json has by the format; any other is kept.
NODE_KEYS = frozenset({"id", "node_type", "name", "description", "data"})
EDGE_KEYS = frozenset({"id", "edge_type", "source", "target", "attributes"})
LINK_KEYS = EDGE_KEYS
GRAPH_KEYS = frozenset({"graph_id", "name", "description", "data", "nodes",
                        "edges", "links", "code", "code_proposed", "layout"})
DOCUMENT_KEYS = frozenset({"header", "graph", "graphs", "active_graph_id",
                           "layout", "version", "presentation", "vocabularies",
                           "set_aside", "imported_notes"})


def node_type_known(node_type: Any) -> bool:
    """Does this datamodel know the type? ``Node``, the base class, is what an
    untyped node is written as: known, and reported as untyped elsewhere."""
    from .nodes.cidoc_entity_node import node_class_for_type
    return node_type == "Node" or node_class_for_type(node_type) is not None


def edge_type_known(edge_type: Any) -> bool:
    """An edge name of the connections datamodel, or a CIDOC property."""
    from .edges.edge import EDGE_TYPES, _cidoc_property
    return edge_type in EDGE_TYPES or _cidoc_property(edge_type) is not None


def is_foreign_node(node: Any) -> bool:
    """A node kept as a generic one because its type is not known here."""
    from .nodes.base_node import Node
    return type(node) is Node and not node_type_known(node.node_type)


# ── the keys nobody here knows ──────────────────────────────────────────────

def leftover(raw: Any, known: Iterable[str]) -> Dict[str, Any]:
    """The keys of ``raw`` outside ``known``, copied."""
    if not isinstance(raw, Mapping):
        return {}
    return {k: copy.deepcopy(v) for k, v in raw.items() if k not in known}


def keep(obj: Any, raw: Any, known: Iterable[str]) -> None:
    """Hold on ``obj.foreign`` the keys of ``raw`` outside ``known``. The
    attribute exists only when there is something to hold."""
    extra = leftover(raw, known)
    if extra:
        obj.foreign = extra


def kept(obj: Any) -> Dict[str, Any]:
    extra = getattr(obj, "foreign", None)
    return extra if isinstance(extra, dict) else {}


def put_back(payload: Dict[str, Any], extra: Mapping[str, Any]) -> Dict[str, Any]:
    """Write the kept keys back, never over one the writer wrote."""
    for k, v in extra.items():
        if k not in payload:
            payload[k] = copy.deepcopy(v)
    return payload


def fold(mine: Dict[str, Any], theirs: Mapping[str, Any]) -> bool:
    """Join the kept keys of two copies of one thing. No clock dates them, so
    the rule is commutative without one: a key one side has is taken, two
    values settle on the greater JSON (``crdt._merge_declared``)."""
    from .crdt import _merge_declared
    return _merge_declared(mine, {k: theirs[k] for k in sorted(theirs)})


def relation_of(edge: Any) -> str:
    """The relation an edge states: its type, or the one it was asked with when
    the rules keep it as ``generic_connection`` (``requested_edge_type``). Two
    refused relations between the same two nodes are two relations."""
    from .graph import REQUESTED_EDGE_TYPE
    if edge.edge_type != "generic_connection":
        return edge.edge_type
    return (getattr(edge, "attributes", None) or {}).get(REQUESTED_EDGE_TYPE) or edge.edge_type


# ── what a reading met ──────────────────────────────────────────────────────

def _count(n: int, one: str) -> str:
    return f"{n} {one}" if n == 1 else f"{n} {one}s"


def by_type(nodes: Mapping[str, int], edges: Mapping[str, int]) -> List[str]:
    """«2 nodes of type 'x'», «1 edge of type 'y'», in a stable order: the words
    of a reading and of an export (:mod:`s3dgraphy.exporter.report`)."""
    return ([f"{_count(n, 'node')} of type '{t}'" for t, n in sorted(nodes.items())]
            + [f"{_count(n, 'edge')} of type '{t}'" for t, n in sorted(edges.items())])


class Unknown:
    """What one reading of a file met and does not know, and its sentence."""

    def __init__(self) -> None:
        self.nodes: Counter = Counter()
        self.edges: Counter = Counter()
        #: unknown sections: top-level keys, ``graphs.<id>.<key>``, members and
        #: vocabularies
        self.sections: List[str] = []
        #: edges of a type we know that the rules do not admit between their
        #: two nodes, by the type asked (MICRO-EXT2): not unknown content, so
        #: outside ``bool()``, with a sentence of their own
        self.refused: Counter = Counter()

    def __bool__(self) -> bool:
        return bool(self.nodes or self.edges or self.sections)

    def prefixes(self) -> List[str]:
        return sorted({t.split(":", 1)[0] for t in (*self.nodes, *self.edges)
                       if ":" in t})

    def as_dict(self) -> Dict[str, Any]:
        return {"nodes": dict(self.nodes), "edges": dict(self.edges),
                "sections": list(self.sections)}

    def authors(self, declared: Any, overlay: Any = None) -> List[Dict[str, Any]]:
        """The entries of ``header.profiles`` that wrote these types: the
        package with the type's prefix — read from the installed package, from
        the entry's own ``prefix``, or from the last segment of its IRI. A
        prefix nothing answers for is attributed to nobody."""
        prefixes = set(self.prefixes())
        out = []
        for e in declared if isinstance(declared, list) else []:
            if not isinstance(e, Mapping) or not e.get("iri"):
                continue
            here = next((p for p in (overlay or []) if p.iri == e["iri"]), None)
            prefix = (here.prefix if here is not None else e.get("prefix")
                      or str(e["iri"]).rstrip("/#").replace("#", "/").rsplit("/", 1)[-1])
            if prefix in prefixes:
                out.append({"iri": str(e["iri"]), "version": str(e.get("version") or ""),
                            "prefix": prefix, "installed": here is not None})
        return out

    def sentence(self, authors: Iterable[Mapping[str, Any]] = ()) -> Optional[str]:
        """What is not known, who wrote it when the file says so, and that it
        is kept. One sentence for the whole file; None when all is known."""
        if not self:
            return None
        parts = by_type(self.nodes, self.edges)
        if self.sections:
            parts.append(f"{_count(len(self.sections), 'section')} "
                         f"({', '.join(sorted(self.sections))})")
        by = "".join(
            f". The '{a['prefix']}:' types were written with the extension {a['iri']}"
            f"{' ' + a['version'] if a['version'] else ''}"
            f"{'' if a['installed'] else ', not installed here'}" for a in authors)
        return (f"this file holds content this s3Dgraphy does not know: "
                f"{', '.join(parts)}{by}. It is all kept, and saved back as it was")

    def refused_sentence(self) -> Optional[str]:
        """The one sentence about the relations the rules do not admit."""
        if not self.refused:
            return None
        n = sum(self.refused.values())
        return (f"{_count(n, 'edge')} of this file {'has' if n == 1 else 'have'} a type the "
                f"connection rules do not admit between {'its' if n == 1 else 'their'} two "
                f"nodes: {', '.join(by_type({}, self.refused))}. Kept as generic_connection "
                f"with the type remembered: it comes back when the rules admit it")
