"""What an export did not carry, said the same way by every exporter
(MICRO-EXT2, E.D., 28 Dec 2026).

GraphML, xlsx, RDF and the Heriverse json each hold less than an em.json.
Every exporter fills an :class:`ExportReport` with what it did not write, by
type, measured on what it wrote and never on a list of what it should support;
``exporter.report`` is there after the export. The words are those of a reading
(:func:`s3dgraphy.foreign.by_type`).

Three things are kept apart: what the format does not carry (a loss), what is
written without its type, and what is left out **by choice** (the working notes,
the deleted, what no person verified, what may only be studied, the layout
groups, that state nothing), which is not
a loss. The report counts nodes and edges, not the single fields of a node.
"""
from __future__ import annotations

from collections import Counter
from typing import Any, Dict, Iterable, List

from .. import aside, foreign

#: reason → (one, many): what is left out by choice
CHOICES = {
    "working_notes": ("working note", "working notes"),
    "removed": ("deleted item", "deleted items"),
    "unvalidated": ("AI text no person verified", "AI texts no person verified"),
    "study_only": ("node for study only", "nodes for study only"),
    "layout_groups": ("layout group (drawing only)", "layout groups (drawing only)"),
    "auxiliary": ("item read from an auxiliary file", "items read from auxiliary files"),
}


def _empty_place(node: Any) -> bool:
    """The geo-position every graph is born with, never declared: it says
    nothing, so nothing is lost with it."""
    if node.node_type != "geo_position":
        return False
    data = getattr(node, "data", None) or {}
    return not any(v for k, v in data.items() if k != "rotation_reference")


class ExportReport:
    """``bool(report)`` is true when something was not carried, or was written
    without its type; a choice or an item set aside does not make it true."""

    def __init__(self, format: str):
        self.format = format
        self.nodes: Counter = Counter()
        self.edges: Counter = Counter()
        self.untyped_nodes: Counter = Counter()
        self.untyped_edges: Counter = Counter()
        #: by choice, not a loss: reason → how many
        self.by_choice: Counter = Counter()
        #: what the em.json keeps outside its graphs: in no export
        self.set_aside: Counter = Counter()
        #: RDF only: EPSG code → the geometries written east, north because the
        #: order of its axes is not known (exporter/rdf_geometry.py)
        self.axis_order_unknown: Counter = Counter()

    def __bool__(self) -> bool:
        return bool(self.nodes or self.edges or self.untyped_nodes or self.untyped_edges)

    def measure(self, graph: Any, nodes: Iterable[Any], edges: Iterable[Any],
                has_node, has_edge) -> None:
        """Count the ``nodes`` and ``edges`` of ``graph`` that ``has_node`` and
        ``has_edge`` do not find in what was written."""
        self.nodes.update(str(n.node_type) for n in nodes
                          if not has_node(n) and not _empty_place(n))
        self.edges.update(str(e.edge_type) for e in edges if not has_edge(e))
        self.aside_of(graph)

    def aside_of(self, graph: Any) -> None:
        self.set_aside.update(aside.count(aside.held(graph)))

    def layout_groups_of(self, graph: Any) -> None:
        """The layout groups of ``graph`` stay in its layout (MICRO-LAY1)."""
        from ..layout_groups import groups
        self.choice("layout_groups", len(groups(graph)))

    def choice(self, reason: str, n: int) -> None:
        if n:
            self.by_choice[reason] += n

    def as_dict(self) -> Dict[str, Any]:
        def table(c: Counter) -> Dict[str, int]:
            return dict(sorted(c.items()))
        return {"format": self.format,
                "not_carried": {"nodes": table(self.nodes), "edges": table(self.edges)},
                "without_type": {"nodes": table(self.untyped_nodes),
                                 "edges": table(self.untyped_edges)},
                "by_choice": table(self.by_choice),
                "set_aside": table(self.set_aside),
                "axis_order_unknown": table(self.axis_order_unknown)}

    def sentences(self) -> List[str]:
        out = []
        if self.nodes or self.edges:
            out.append(f"Not carried by {self.format}: "
                       f"{', '.join(foreign.by_type(self.nodes, self.edges))}.")
        if self.untyped_nodes or self.untyped_edges:
            out.append("Written without their type: "
                       f"{', '.join(foreign.by_type(self.untyped_nodes, self.untyped_edges))}.")
        if self.by_choice:
            out.append("Left out by choice, not lost: " + ", ".join(
                f"{n} {CHOICES.get(k, (k, k))[n != 1]}"
                for k, n in sorted(self.by_choice.items())) + ".")
        if self.set_aside:
            out.append("Set aside in the em.json, in no export: " + ", ".join(
                foreign._count(self.set_aside[k], k[:-1]) for k in aside.KINDS
                if self.set_aside[k]) + ".")
        if self.axis_order_unknown:
            out.append("Written as east, north, because the axis order of the system is not "
                       "known: " + ", ".join(
                           f"{n} {'geometry' if n == 1 else 'geometries'} in {k}"
                           for k, n in sorted(self.axis_order_unknown.items())) + ".")
        return out

    def sentence(self) -> str:
        """All of it, for a person; empty when the export carried everything."""
        return " ".join(self.sentences())


__all__ = ["CHOICES", "ExportReport"]
