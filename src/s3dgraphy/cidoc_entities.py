"""Operations on CIDOC entities and CIDOC relations (MICRO-PT65, E.D. 18 Dec 2026).

«Il mio fine ultimo è avere tutto CIDOC richiamabile tramite la libreria
s3Dgraphy. Laddove le classi non ci sono, possono anche non finire nell'em.json;
solo se sono usate finiscono nel contenitore, però devono essere
operazionalizzabili e visualizzabili nel momento in cui le richiami.»

The registry (:mod:`s3dgraphy.cidoc_registry`) holds every class and property;
the container holds only what a graph uses. What a graph uses, beside the EM
types, is:

* a **CIDOC entity** (:class:`~s3dgraphy.nodes.cidoc_entity_node.CidocEntityNode`):
  a node whose ``node_type`` is its class, one per identity (name AND class);
* a **CIDOC relation**: an edge whose ``edge_type`` is a PROPERTY of the
  registry (``crm:P1_is_identified_by``), allowed when the classes of its two
  ends fall inside the property's domain and range. It is how a CIDOC entity
  is linked, and how two EM nodes are linked when the author named a CIDOC
  property and the EM datamodel has no edge for it (PT55: 46 of STARC's 52
  edges were ``generic_connection``).

A **value** (an identifier, a text, a measure, a term) is not an entity: it is a
PropertyNode of a quale that declares its ``cidoc`` (the recommendation (a) of
the CIDOC registry session). This module does not make those.

Grammar only (the guardrail of s3Dgraphy): lookups, validation and the
operations that add, find, link and promote. No glyph is drawn here — the
family each class belongs to is declared in the registry, and MICRO-PT66 draws
the family glyphs.
"""

from __future__ import annotations

import uuid
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from . import cidoc_registry
from .nodes.cidoc_entity_node import (
    CidocEntityNode, canonical_class, is_cidoc_class_type, node_class_for_type)

__all__ = [
    "CidocEntityNode", "canonical_class", "canonical_property", "is_cidoc_class_type",
    "is_cidoc_property_type", "node_class_for_type", "classes_of_type",
    "relation_allowed", "relation_verdict", "admitted_properties", "find_entity", "ensure_entity",
    "relate", "promote", "catalogue_period_sources", "validate_period",
    "entities", "relations", "used_classes",
]


# ── properties ───────────────────────────────────────────────────────────────

def canonical_property(term: Optional[str]) -> Optional[str]:
    """The compact name of a PROPERTY of the registry, or None."""
    if not term:
        return None
    entry = cidoc_registry.lookup(term)
    if not entry or entry["kind"] != "property":
        return None
    return entry["compact"]


def is_cidoc_property_type(edge_type: Optional[str]) -> bool:
    """True when an edge_type is a property of the registry in its compact name —
    the type of a CIDOC relation (``crm:P1_is_identified_by``)."""
    if not isinstance(edge_type, str) or ":" not in edge_type:
        return False
    return canonical_property(edge_type) == edge_type


# ── the CIDOC classes of a node type ─────────────────────────────────────────

@lru_cache(maxsize=1)
def _em_class_table() -> Dict[str, Tuple[str, ...]]:
    """EM class name → the CIDOC-family classes the node datamodel gives it: its
    ``mapping.cidoc``, its ``em_extension.subclass_of`` and the classes a
    declared value gives it (the scale of a work), resolved in the registry."""
    from .mappings.authoring import _NODE_SECTIONS, _load, _node_entries
    from .utils.utils import class_by_relation_specs, class_by_value_specs
    dm = _load("s3Dgraphy_node_datamodel.json")
    out: Dict[str, List[str]] = {}
    for section in _NODE_SECTIONS:
        for _path, key, entry in _node_entries(dm.get(section) or {}):
            name = str(entry.get("class") or key)
            found = out.setdefault(name, [])
            written = [str((entry.get("mapping") or {}).get("cidoc") or "")]
            written += [str(c) for c in (entry.get("em_extension") or {}).get("subclass_of") or ()]
            for _field, values in class_by_value_specs(entry).items():
                for m in values.values():
                    written.append(str(m.get("cidoc") or ""))
                    written += [str(c) for c in m.get("subclass_of") or ()]
            # MICRO-PT77 · the classes a node of the type MAY take from a
            # relation it has (an HC3 that was produced is an E22): a type may
            # be them, as it may be the class of each value of a field
            for rule in class_by_relation_specs(entry):
                written.append(str(rule.get("cidoc") or ""))
                written += [str(c) for c in rule.get("subclass_of") or ()]
            for w in written:
                c = canonical_class(w)
                if c and c not in found:
                    found.append(c)
            if any(w.strip() for w in written):
                _DECLARED.add(name)
    return {k: tuple(v) for k, v in out.items()}


#: MICRO-PT73 · the EM classes whose datamodel entry DECLARES a mapping
#: (``mapping.cidoc`` or ``em_extension.subclass_of``), even when none of it is
#: a class of the CIDOC registry: such a class is answered for by its own
#: entry and never borrows the classes of an ancestor (filled by
#: :func:`_em_class_table`).
_DECLARED: set = set()


def classes_of_type(node_type: Optional[str]) -> Tuple[str, ...]:
    """The CIDOC-family classes a node of this type is: its own class for a CIDOC
    entity; for an EM type, those the datamodel declares for its class or, when
    it declares none, for the nearest ancestor class that does. A class that
    declares a mapping outside the registry (``prov:SoftwareAgent``) has none,
    and does not climb (MICRO-PT73)."""
    from .nodes.base_node import Node
    if is_cidoc_class_type(node_type):
        # MICRO-PT77 · a class that is ALSO an EM type (HC3, HC4: their
        # node_type is the compact class) adds what its datamodel entry may
        # give it — an HC3 that was produced is an E22 (cidoc_by_relation)
        em_cls = Node.node_type_map.get(node_type)
        extra = _em_class_table().get(em_cls.__name__, ()) if em_cls is not None else ()
        return (node_type,) + tuple(c for c in extra if c != node_type)
    cls = node_class_for_type(node_type) or next(
        (c for c in Node.node_type_map.values() if c.__name__ == node_type), None)
    if cls is None and node_type == "Node":
        cls = Node
    if cls is None:
        return ()
    table = _em_class_table()
    for base in getattr(cls, "__mro__", ()):
        found = table.get(base.__name__)
        if found:
            return found
        if base.__name__ in _DECLARED:
            # it declares its mapping, outside CIDOC (an AI author is a
            # prov:SoftwareAgent): no class, and NOT the parent's E21 Person
            return ()
    return ()


def relation_verdict(source_type: str, target_type: str, prop: str) -> Tuple[bool, str]:
    """``(allowed, why)`` for a CIDOC relation ``source —prop→ target``.

    Allowed when one class of the source is (a subclass of) the property's
    domain and one class of the target is (a subclass of) its range — the
    effective domain and range, inherited from the superproperty when the
    property leaves them implicit. A type whose CIDOC class nothing declares is
    refused, and the sentence says so."""
    compact = canonical_property(prop)
    if not compact:
        return False, f"{prop!r} is not a property of the CIDOC registry"
    domains = cidoc_registry.domain_of(compact)
    ranges = cidoc_registry.range_of(compact)
    src = classes_of_type(source_type)
    tgt = classes_of_type(target_type)
    if not src:
        return False, f"{source_type} has no CIDOC class in the datamodel"
    if not tgt:
        return False, f"{target_type} has no CIDOC class in the datamodel"
    if domains and not any(cidoc_registry.is_a(s, d) for s in src for d in domains) \
            and compact not in admitted_properties(source_type)["as_domain"]:
        return False, (f"{compact} wants a domain of {', '.join(domains)}; "
                       f"{source_type} is {', '.join(src)}")
    if ranges and not any(cidoc_registry.is_a(t, r) for t in tgt for r in ranges) \
            and compact not in admitted_properties(target_type)["as_range"]:
        return False, (f"{compact} wants a range of {', '.join(ranges)}; "
                       f"{target_type} is {', '.join(tgt)}")
    return True, "ok"


@lru_cache(maxsize=1)
def _admitted_table() -> Dict[str, Dict[str, Tuple[str, ...]]]:
    """EM class name → the CIDOC properties its datamodel entry ADMITS beyond
    the registry's domain and range (``mapping.admitted_properties``, nodes
    1.6.81, MICRO-PT75: P108 on an HC3, as ECHOES D7.1 Fig. 11 draws it)."""
    from .mappings.authoring import _NODE_SECTIONS, _load, _node_entries
    dm = _load("s3Dgraphy_node_datamodel.json")
    out: Dict[str, Dict[str, Tuple[str, ...]]] = {}
    for section in _NODE_SECTIONS:
        for _path, key, entry in _node_entries(dm.get(section) or {}):
            adm = (entry.get("mapping") or {}).get("admitted_properties") or {}
            if not isinstance(adm, dict) or not adm:
                continue
            out[str(entry.get("class") or key)] = {
                side: tuple(p for p in (canonical_property(t) for t in adm.get(side) or ()) if p)
                for side in ("as_domain", "as_range")}
    return out


def admitted_properties(node_type: Optional[str]) -> Dict[str, Tuple[str, ...]]:
    """``{"as_domain": (...), "as_range": (...)}`` — the CIDOC properties a node
    of this type may carry beyond what the registry's domain and range say,
    because its datamodel entry (or an ancestor's) admits them."""
    empty = {"as_domain": (), "as_range": ()}
    from .nodes.base_node import Node
    cls = node_class_for_type(node_type) or next(
        (c for c in Node.node_type_map.values() if c.__name__ == node_type), None)
    if cls is None:
        return empty
    table = _admitted_table()
    for base in getattr(cls, "__mro__", ()):
        if base.__name__ in table:
            return table[base.__name__]
    return empty


def relation_allowed(source_type: str, target_type: str, prop: str) -> bool:
    return relation_verdict(source_type, target_type, prop)[0]


# ── operations on a graph ────────────────────────────────────────────────────

def find_entity(graph, name: str, cidoc_class: str) -> Optional[CidocEntityNode]:
    """The CIDOC entity of this name AND this class already in the graph. Never the
    term of a vocabulary: that is known by its IRI, and the same word is not
    enough to say it is that concept (MICRO-VOC1)."""
    from .terms import is_concept
    compact = canonical_class(cidoc_class)
    if not compact:
        return None
    for node in graph.nodes:
        if isinstance(node, CidocEntityNode) and node.node_type == compact \
                and node.name == name and not is_concept(node):
            return node
    return None


def ensure_entity(graph, name: str, cidoc_class: str, *, node_id: Optional[str] = None,
                  description: str = "") -> CidocEntityNode:
    """The CIDOC entity of this name and class: found, or added. Raises
    ``ValueError`` for a class the registry does not declare."""
    compact = canonical_class(cidoc_class)
    if not compact:
        raise ValueError(f"{cidoc_class!r} is not a class of the CIDOC registry")
    found = find_entity(graph, name, compact)
    if found is not None:
        return found
    node = CidocEntityNode(node_id or str(uuid.uuid4()), name, compact, description)
    graph.add_node(node)
    return node


def relate(graph, source_id: str, prop: str, target_id: str, *,
           edge_id: Optional[str] = None):
    """Add the CIDOC relation ``source —prop→ target``. When the registry does
    not allow it between the two ends the graph's own rule applies: the edge is
    kept as ``generic_connection`` and a warning says why."""
    compact = canonical_property(prop)
    if not compact:
        raise ValueError(f"{prop!r} is not a property of the CIDOC registry")
    eid = edge_id or f"{source_id}__{compact}__{target_id}"
    return graph.add_edge(eid, source_id, target_id, compact)


def promote(graph, node_id: str, node_type: str, **required: Any):
    """Turn a CIDOC entity into a node of an EM type — an act of interpretation
    that keeps the IDENTITY: same ``node_id``, name and description, same edges.

    ``node_type`` is the EM type (its node_type or its class name);
    ``required`` are the arguments the class asks for beyond its name (an
    epoch's start and end). Each edge of the entity is judged again with the new
    type: a CIDOC relation the new class no longer fits, or an EM edge the
    datamodel does not allow, becomes ``generic_connection`` and is said in the
    returned warnings. Returns ``(new_node, warnings)``."""
    import inspect
    from .nodes.base_node import Node
    old = graph.find_node_by_id(node_id)
    if not isinstance(old, CidocEntityNode):
        raise ValueError(f"{node_id!r} is not a CIDOC entity")
    cls = Node.node_type_map.get(node_type) or next(
        (c for c in Node.node_type_map.values() if c.__name__ == node_type), None)
    if cls is None or cls is CidocEntityNode:
        raise ValueError(f"{node_type!r} is not an EM node type")
    params = inspect.signature(cls.__init__).parameters
    kwargs: Dict[str, Any] = {"node_id": old.node_id, "name": old.name}
    if "description" in params:
        kwargs["description"] = old.description
    for pname, param in params.items():
        if pname in ("self", "node_id", "name", "description") or pname in kwargs:
            continue
        if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
            continue
        if pname in required:
            kwargs[pname] = required[pname]
        elif param.default is param.empty:
            kwargs[pname] = None
    new = cls(**kwargs)
    leftover = {k: v for k, v in required.items() if k not in kwargs}
    if leftover:
        if not isinstance(getattr(new, "data", None), dict):
            new.data = {}
        new.data.update(leftover)
    # the attributes of the entity (editorial stamps, …) stay with it
    if isinstance(getattr(old, "attributes", None), dict) and old.attributes:
        new.attributes.update(old.attributes)
    touching = [e for e in graph.edges if node_id in (e.edge_source, e.edge_target)]
    graph.remove_node(node_id)                 # and its edges, re-added below
    graph.add_node(new)
    warnings: List[str] = []
    from .graph import REQUESTED_EDGE_TYPE
    for e in touching:
        before = len(graph.warnings)
        attrs = dict(getattr(e, "attributes", None) or {})
        # MICRO-PT73 · an EM edge added BEFORE the promotion was kept as
        # generic_connection and remembers the type asked: judge THAT again, so
        # the order of «attach has_author» and «promote» does not matter.
        asked = attrs.pop(REQUESTED_EDGE_TYPE, None) or e.edge_type
        added = graph.add_edge(e.edge_id, e.edge_source, e.edge_target, asked)
        if added.edge_type != asked:
            warnings.append(f"{e.edge_id}: {asked} does not hold for a "
                            f"{type(new).__name__}; kept as generic_connection")
        del graph.warnings[before:]
        if attrs:
            # the attributes the edge carried stay with it; a still-refused
            # request was set again by add_edge
            for k, v in attrs.items():
                added.attributes.setdefault(k, v)
    return new, warnings


def catalogue_period_sources(graph, node_id: str) -> List[Any]:
    """The records that state a period read from a catalogue: the nodes with an
    edge to it. «Bizantino» was assigned by somebody — the why is mute, the who
    is known: whoever made the record, in the repository it comes from (E.D.,
    13 Dec 2026). The interpretation is theirs until a person validates it."""
    out = []
    for e in graph.edges:
        if e.edge_target == node_id:
            n = graph.find_node_by_id(e.edge_source)
            # a working note about it states nothing (MICRO-COL8)
            if n is not None and n not in out and n.node_type != "comment":
                out.append(n)
    return out


def validate_period(graph, node_id: str, start_time: Any, end_time: Any, *,
                    validator_id: Optional[str] = None):
    """A person validates a period read from a catalogue and gives it a start
    and an end: the CIDOC entity E4 Period becomes an EPOCH, with its identity
    (node_id, name, edges) — and only now it has a lane (E.D., 13 Dec 2026).

    ``validator_id``, when given, is the AuthorNode of the person: the epoch
    ``has_author`` them. Returns ``(epoch, warnings)``. Refuses a node that is
    not a CIDOC entity of class E4 (or a subclass), and an end before the
    start."""
    node = graph.find_node_by_id(node_id)
    if not isinstance(node, CidocEntityNode) or \
            not cidoc_registry.is_a(node.node_type, "crm:E4_Period"):
        raise ValueError(f"{node_id!r} is not a period read from a catalogue "
                         f"(a CIDOC entity of class E4 Period)")
    if start_time is None or end_time is None:
        raise ValueError("a validated period needs a start and an end")
    if float(end_time) < float(start_time):
        raise ValueError(f"the end ({end_time}) comes before the start ({start_time})")
    epoch, warnings = promote(graph, node_id, "EpochNode",
                              start_time=start_time, end_time=end_time)
    if validator_id:
        eid = f"{node_id}__has_author__{validator_id}"
        if not graph.find_edge_by_id(eid):
            edge = graph.add_edge(eid, node_id, validator_id, "has_author")
            if edge.edge_type != "has_author":
                warnings.append(f"{validator_id!r} is not an author node: the validation "
                                f"is linked by {edge.edge_type}")
    return epoch, warnings


# ── what a graph uses ────────────────────────────────────────────────────────

def entities(graph) -> List[CidocEntityNode]:
    return [n for n in graph.nodes if isinstance(n, CidocEntityNode)]


def relations(graph) -> list:
    return [e for e in graph.edges if is_cidoc_property_type(e.edge_type)]


def used_classes(graph) -> Dict[str, Dict[str, Any]]:
    """The CIDOC classes and properties THIS graph uses outside the EM types —
    «solo l'usato nel contenitore»: ``{compact: {kind, count, family}}``."""
    out: Dict[str, Dict[str, Any]] = {}
    for n in entities(graph):
        row = out.setdefault(n.node_type, {"kind": "class", "count": 0,
                                           "family": n.family})
        row["count"] += 1
    for e in relations(graph):
        row = out.setdefault(e.edge_type, {"kind": "property", "count": 0})
        row["count"] += 1
    return out


# ── MICRO-PT66 · the glyph of a CIDOC entity ───────────────────────────────

@lru_cache(maxsize=1)
def _cidoc_glyph_table() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    import json
    from .datamodel import JSON_CONFIG
    rules = json.loads((JSON_CONFIG / "em_visual_rules.json").read_text(encoding="utf-8"))
    table = (rules.get("2d_render_glyph_types") or {}).get("cidoc_glyphs") or {}
    return dict(table.get("families") or {}), dict(table.get("classes") or {})


@lru_cache(maxsize=1)
def _hdto_glyph_table() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """MICRO-PT75 · (``hdto_families``, ``hdto_classes``) of the visual rules
    1.6.71: the square plates of HDT-O."""
    import json
    from .datamodel import JSON_CONFIG
    rules = json.loads((JSON_CONFIG / "em_visual_rules.json").read_text(encoding="utf-8"))
    table = (rules.get("2d_render_glyph_types") or {}).get("cidoc_glyphs") or {}
    return dict(table.get("hdto_families") or {}), dict(table.get("hdto_classes") or {})


def glyph_key(node_type: Optional[str]) -> Optional[str]:
    """The ``2d_glyphs`` key of a CIDOC entity, in the order the visual rules
    declare (``2d_render_glyph_types.cidoc_glyphs``, 1.6.70): the class's OWN
    glyph (``cidoc:<class>``), else its FAMILY's (``cidoc:<family>``), else
    ``cidoc:entity``. An HDT-O class (1.6.71, MICRO-PT75) keeps the glyph it has
    (``hdto_classes``: ``heritage_entity`` for HC1) or takes the square plate of
    its family (``hdto:<family>``, else ``hdto:entity``). None when
    ``node_type`` is not a class of the registry."""
    from .nodes.cidoc_entity_node import canonical_class
    if not node_type or ":" not in str(node_type):
        return None
    cls = canonical_class(node_type)
    if not cls:
        return None
    if cls.startswith("hdto:"):
        # MICRO-PT75 · HDT-O is drawn in its square plate: the class's own
        # glyph (heritage_entity, study …), else the family's HDT-O plate
        h_families, h_classes = _hdto_glyph_table()
        own = (h_classes.get(cls) or {}).get("glyph_key")
        if own:
            return str(own)
        fam = cidoc_registry.family_of(cls) or "entity"
        return f"hdto:{fam}" if fam in h_families else "hdto:entity"
    families, classes = _cidoc_glyph_table()
    if cls in classes:
        return f"cidoc:{cls}"
    fam = cidoc_registry.family_of(cls) or "entity"
    return f"cidoc:{fam}" if fam in families else "cidoc:entity"

