"""The COMPONENT of a unit (MICRO-PYA12, E.D. 1 Jan 2027) — node datamodel 1.6.112.

A component is a constituent element of a unit that is neither a special find
(SF) nor a repositioned find (RSF): the binder of a wall, the bricks of a wall,
a stone observed on its own. Four forms: :class:`~s3dgraphy.nodes.ComponentUnit`
(``COMP``) and its series ``serCOMP`` (its subclass), and the documentary
sibling ``COMPD`` with its series ``serCOMPD`` — a sibling as USD is of US
(MICRO-PYA13, E.D. 1 Jan 2027), so an edge naming ``ComponentUnit`` reaches
the observed components only (``sampled_from``: a sample of the mortar from
the binder). :func:`is_component` answers for all four. It is part of the
unit that holds it (``is_part_of``), as SF and RSF are.

**Out of the lists by default.** A component is a full node — proxy, qualia,
highlighting — but it does not enter the TABULAR lists of the units: counts,
tables, exports one row per unit. The datamodel says so on each type
(``in_unit_lists: false``); :func:`units` is the list every such reader takes,
and ``include_components=True`` puts the components back::

    from s3dgraphy.components import units
    units(graph)                              # the units, no component
    units(graph, include_components=True)     # every stratigraphic node

The row exporters that take the same argument: the unified xlsx
(:class:`~s3dgraphy.exporter.unified_xlsx_exporter.UnifiedXLSXExporter`). The
pyArchInit way back writes a component inside a wall into the wall's columns
(the mapping's ``sub_units``, :mod:`s3dgraphy.mappings.sub_units`), never as
a row of its own.

**In GraphML** a component has the frame of its family (the RSF octagon, the
serSU and serUSD ellipses, the orange octagon): the drawing cannot tell it
from an RSF or a serSU, so the exporter writes the marker
``_s3d_node_type:<class>`` in its description (:func:`graphml_marker`) and the
importer reads it (:func:`class_of_marker`).
"""
from __future__ import annotations

from typing import Any, List, Optional

#: the node types of the component, the four forms in use
COMPONENT_TYPES = ("COMP", "serCOMP", "COMPD", "serCOMPD")

#: reserved, NOT in use (node datamodel reserved_forms): no class reads them
RESERVED_TYPES = ("COMPV", "serCOMPV")


def is_component(node: Any) -> bool:
    """Whether *node* is a component (any of its forms). A node or a class."""
    from .nodes.stratigraphic_node import ComponentUnit, DocumentaryComponentUnit
    kinds = (ComponentUnit, DocumentaryComponentUnit)
    if isinstance(node, type):
        return issubclass(node, kinds)
    return isinstance(node, kinds)


def is_observed(node: Any) -> bool:
    """Whether *node* is an OBSERVED component (``COMP``, ``serCOMP``), the
    ones a sample may be taken from (MICRO-PYA13); not the documentary ones."""
    from .nodes.stratigraphic_node import ComponentUnit
    return isinstance(node, ComponentUnit)


def is_series(node: Any) -> bool:
    from .nodes.stratigraphic_node import (SeriesOfComponentUnit,
                                           SeriesOfDocumentaryComponentUnit)
    return isinstance(node, (SeriesOfComponentUnit, SeriesOfDocumentaryComponentUnit))


def units(graph: Any, *, include_components: bool = False) -> List[Any]:
    """The stratigraphic nodes of *graph* a tabular list shows: every unit,
    the components left out unless ``include_components``."""
    from .nodes.stratigraphic_node import StratigraphicNode
    return [n for n in getattr(graph, "nodes", []) or []
            if isinstance(n, StratigraphicNode)
            and (include_components or not is_component(n))]


def containers_of(graph: Any, node: Any) -> List[Any]:
    """The units *node* is part of (``is_part_of``, in the order of the edges)."""
    nid = getattr(node, "node_id", None)
    out = []
    for e in getattr(graph, "edges", []) or []:
        if e.edge_type == "is_part_of" and e.edge_source == nid:
            target = graph.find_node_by_id(e.edge_target)
            if target is not None:
                out.append(target)
    return out


def parts_of(graph: Any, unit_id: str) -> List[Any]:
    """The components that are part of the unit *unit_id*."""
    out = []
    for e in getattr(graph, "edges", []) or []:
        if e.edge_type == "is_part_of" and e.edge_target == unit_id:
            node = graph.find_node_by_id(e.edge_source)
            if node is not None and is_component(node):
                out.append(node)
    return out


# ── GraphML ──────────────────────────────────────────────────────────────────

MARKER = "_s3d_node_type:"


def graphml_marker(node: Any) -> Optional[str]:
    """``_s3d_node_type:<class>`` for a component, None for any other node."""
    return f"{MARKER}{type(node).__name__}" if is_component(node) else None


def class_of_marker(declared: Optional[str], fallback: Any) -> Any:
    """The class a GraphML stratigraphic node is read as: the component class
    its marker declares, or the class its frame gave (*fallback*)."""
    if not declared:
        return fallback
    from .nodes import stratigraphic_node as sn
    klass = getattr(sn, declared, None)
    if isinstance(klass, type) and is_component(klass):
        return klass
    return fallback
