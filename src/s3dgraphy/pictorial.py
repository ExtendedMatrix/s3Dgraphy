"""The PICTORIAL stratigraphic unit (MICRO-PT79; MICRO-PT81, E.D. 19 Dec 2026).

«La US pittorica è una US con un pennello nello stesso angolino»: a variant of
the US glyph (``2d_render_glyph_types.variant_glyphs["US:pictorial"]``, visual
rules 1.6.74, approved), drawn as the frame of the US with a brush in its corner
(``corner_marks``). Nothing is written to say it: the variant is COMPUTED from
what the graph already holds, as ``sample:control`` (s3dgraphy.sampling.is_control).

A US is pictorial when one of its properties (``has_property``) of the quale the
rule names (``when_property.qualia``: ``layer_nature``, the nature of the layer,
em_qualia_types 1.6.31) carries the EM term pictorial: its ``data.concept`` is
one the rule lists (``when_property.concepts``, the term's IRI — a mapping's
value_terms, the source's word kept as value) or its value is one of
``when_property.values`` (the key ``pictorial`` — a client's menu). No field in
``data``; the rule is declared in the visual rules, read here.

MICRO-PT81 (E.D., 19 Dec 2026): the eight STARC terms the draft of PT79 listed
here are gone — a community's terms are aligned to the EM term in its mapping
(em-profiles starc: layer_nature on the pictorial layers of Derynia).
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional, Set

#: the key of the variant in ``variant_glyphs``
VARIANT = "US:pictorial"


@lru_cache(maxsize=1)
def _rules() -> Dict[str, Any]:
    import json
    from pathlib import Path
    path = Path(__file__).resolve().parent / "JSON_config" / "em_visual_rules.json"
    return json.loads(path.read_text(encoding="utf-8"))


def rule(visual_rules: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The variant's entry of the visual rules (``{}`` when absent)."""
    if visual_rules is None:
        visual_rules = _rules()
    table = (visual_rules.get("2d_render_glyph_types") or {}).get("variant_glyphs") or {}
    return dict(table.get(VARIANT) or {})


def _concept_of(node: Any) -> Optional[str]:
    data = getattr(node, "data", None)
    concept = data.get("concept") if isinstance(data, dict) else None
    if isinstance(concept, dict):
        concept = concept.get("concept") or concept.get("uri")
    concept = str(concept or "").strip()
    return concept or None


def _quale_of(node: Any) -> Optional[str]:
    return getattr(node, "property_type", None) or getattr(node, "name", None)


def _value_of(node: Any) -> Optional[str]:
    value = getattr(node, "value", None)
    if value is None:
        data = getattr(node, "data", None)
        value = data.get("value") if isinstance(data, dict) else None
    value = str(value or "").strip()
    return value or None


def pictorial_terms(graph: Any, unit_id: str,
                    spec: Optional[Dict[str, Any]] = None) -> List[str]:
    """The listed terms the unit's properties carry (empty: not pictorial):
    a concept of ``when_property.concepts``, or a value of
    ``when_property.values`` (returned as it is)."""
    spec = spec if spec is not None else rule()
    when = spec.get("when_property") or {}
    qualia: Set[str] = set(when.get("qualia") or [])
    concepts: Set[str] = set(when.get("concepts") or [])
    values: Set[str] = set(when.get("values") or [])
    if not qualia or not (concepts or values):
        return []
    out: List[str] = []
    for edge in graph.edges:
        if edge.edge_type != "has_property" or edge.edge_source != unit_id:
            continue
        prop = graph.find_node_by_id(edge.edge_target)
        if prop is None or _quale_of(prop) not in qualia:
            continue
        concept = _concept_of(prop)
        hit = concept if concept in concepts else None
        if hit is None:
            value = _value_of(prop)
            hit = value if value in values else None
        if hit is not None and hit not in out:
            out.append(hit)
    return out


def is_pictorial(graph: Any, unit_id: str,
                 spec: Optional[Dict[str, Any]] = None) -> bool:
    """Whether the unit takes the variant US:pictorial: a unit of the type the
    variant is ``of`` (US) with a listed term on a property of a listed quale."""
    spec = spec if spec is not None else rule()
    unit = graph.find_node_by_id(unit_id)
    if unit is None or getattr(unit, "node_type", None) != spec.get("of", "US"):
        return False
    return bool(pictorial_terms(graph, unit_id, spec))


def pictorial_units(graph: Any, spec: Optional[Dict[str, Any]] = None) -> List[str]:
    """The ids of the pictorial units of the graph, in the graph's order."""
    spec = spec if spec is not None else rule()
    return [n.node_id for n in graph.nodes
            if getattr(n, "node_type", None) == spec.get("of", "US")
            and pictorial_terms(graph, n.node_id, spec)]


def corner_mark_of(graph: Any, node_id: str,
                   visual_rules: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """The sign a unit's frame carries in its corner (``corner_marks``, visual
    rules 1.6.73–1.6.74): the variant's (US:pictorial → mark:brush) when computed, else
    the type's (UL → mark:hammer); None when the frame carries none."""
    if visual_rules is None:
        visual_rules = _rules()
    table = (visual_rules.get("2d_render_glyph_types") or {}).get("corner_marks") or {}
    node = graph.find_node_by_id(node_id)
    if node is None:
        return None
    variants = table.get("by_variant") or {}
    if VARIANT in variants and is_pictorial(graph, node_id, rule(visual_rules)):
        return variants[VARIANT]
    return (table.get("by_type") or {}).get(getattr(node, "node_type", None))


__all__: Iterable[str] = ("VARIANT", "rule", "pictorial_terms", "is_pictorial",
                          "pictorial_units", "corner_mark_of")
