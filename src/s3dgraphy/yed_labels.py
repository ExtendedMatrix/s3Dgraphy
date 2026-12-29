"""What is WRITTEN on a yEd line counts more than its style (MICRO-LAB1, E.D.,
29 Dec 2026).

The EM palette draws «si lega a» as a plain line without arrows and with that
label. Until this module the GraphML importer looked at the style alone, and
read ``is_after``: a chronology nobody had stated.

* :func:`written_relation` reads the label: the relation, when
  :data:`s3dgraphy.rapporti.RAPPORTI_TO_EDGE_TYPE` knows it (any of its
  languages). A label nobody knows changes nothing and is kept.
* :func:`contradiction` says when style and label do not agree. The label wins,
  and whoever reads the file is told both readings.
* :func:`label_plan` compares a graph converted BEFORE with its GraphML and lists
  the edges that came in by the style against the label; :func:`apply_label_plan`
  changes them, all or some. Nothing is corrected by itself.
"""
from __future__ import annotations

import copy
import io
import xml.etree.ElementTree as ET
from collections import Counter
from typing import Any, Dict, Iterable, List, Mapping, Optional

from .edges.connection_resolver import GENERIC_CONNECTION
from .graph import REQUESTED_EDGE_TYPE
from .reconcile import YED_LINE, ReconcileError, Reconciliation, _holds, _name, _Work, left

#: what :func:`~s3dgraphy.exporter.graphml.generic_xml.drawn_line` puts between
#: two labels of one line
LABEL_JOIN = " · "


# ── one line ─────────────────────────────────────────────────────────────────

def label_of(edge: Any) -> str:
    """The label yEd had on the line of ``edge``, or an empty string."""
    line = (getattr(edge, "attributes", None) or {}).get(YED_LINE)
    return str(line.get("label") or "") if isinstance(line, Mapping) else ""


def written_relation(label: Optional[str]) -> Optional[str]:
    """The edge type a label says, from the source of the line to its target, or
    None: no label, a label nobody knows, or two that say different things."""
    from .rapporti import RAPPORTI_TO_EDGE_TYPE
    said = {RAPPORTI_TO_EDGE_TYPE.get(" ".join(part.split()).lower())
            for part in str(label or "").split(LABEL_JOIN)} - {None}
    return said.pop() if len(said) == 1 else None


def contradiction(line: Mapping[str, Any], style_type: Optional[str], written: str
                  ) -> Optional[str]:
    """What the drawing says when it does not agree with the relation
    ``written`` on it, or None. ``style_type`` is the type the style alone gives.

    A plain line without arrows orders nothing: it is the palette's own sign of
    «si lega a», and contradicts no contemporaneity. A line of an unknown style
    says nothing either."""
    from .temporal.no_cycle import relation_kind
    if not style_type or style_type in (GENERIC_CONNECTION, written):
        return None
    drawn, meant = relation_kind(style_type), relation_kind(written)
    source, target = (list(line.get("arrows") or ()) + ["none", "none"])[:2]
    if style_type == "changed_from" or drawn != meant:
        plain = style_type == "is_after" and source == target == "none"
        return None if plain and meant == ("same", False) else style_type
    if meant and meant[0] == "order" and source != "none" and target == "none":
        return f"{style_type}, with the arrow the other way"
    return None


def contradiction_sentence(source: Any, target: Any, label: str, written: str, drawn: str) -> str:
    return (f"The line from '{_name(source)}' to '{_name(target)}' says two things: its label "
            f"«{label}» says {written}, its style says {drawn}. The label was followed.")


# ── a graph converted before ─────────────────────────────────────────────────

def label_plan(graph: Any, graphml: "str | bytes") -> Dict[str, Any]:
    """The edges of ``graph`` that came from ``graphml`` by the style of their
    line, against its label. Pure: it reads, and changes nothing.

    ``changes``: one per edge, ``{edge, source, target, names, label, line, from,
    to, admitted, contradiction}``. ``from`` is the type it has, ``to`` the one
    written; not ``admitted``, the edge becomes (or stays) generic and asks for
    ``to``. ``contradiction``: what the style says when the two do not agree.
    ``kept``: edges that a person has since given another type or stated as their
    own, left alone. ``counts``: ``labelled`` lines whose label says a relation,
    ``right`` already as written, ``missing`` no longer in the graph, and
    ``by_change`` (``"is_after → bonded_to"``)."""
    from .exporter.graphml.generic_xml import drawn_line
    from .importer.import_graphml import GraphMLImporter
    root = ET.parse(io.BytesIO(graphml.encode("utf-8") if isinstance(graphml, str) else graphml))
    importer = GraphMLImporter("")
    importer.key_map = importer.build_key_mapping(root)
    nodes = {n.node_id: n for n in reversed(graph.nodes)}
    of_line: Dict[Any, Any] = {}
    for e in graph.edges:
        a = e.attributes or {}
        if a.get("original_edge_id"):
            of_line.setdefault((a["original_edge_id"], a.get("original_source_id"),
                                a.get("original_target_id")), e)
    by_line_id = {k[0]: e for k, e in of_line.items()}
    changes: List[Dict[str, Any]] = []
    kept: List[Dict[str, Any]] = []
    counts: Counter = Counter()
    for el in root.iter("{http://graphml.graphdrawing.org/xmlns}edge"):
        line = drawn_line(el)
        to = written_relation(line.get("label"))
        if to is None:
            continue
        counts["labelled"] += 1
        lid = el.get("id")
        # the ends may be remapped by the importer (a document drawn twice)
        edge = of_line.get((lid, el.get("source"), el.get("target"))) or by_line_id.get(lid)
        s = nodes.get(edge.edge_source) if edge is not None else None
        t = nodes.get(edge.edge_target) if edge is not None else None
        if s is None or t is None:
            counts["missing"] += 1
            continue
        asked = (edge.attributes or {}).get(REQUESTED_EDGE_TYPE)
        if "comment" in (s.node_type, t.node_type) or edge.edge_type == to or (
                edge.edge_type == GENERIC_CONNECTION and asked == to and not _holds(s, t, to)):
            counts["right"] += 1
            continue
        style = importer.enhance_edge_type(importer.EM_extract_edge_type(el), s, t)
        row = {"edge": edge.edge_id, "source": s.node_id, "target": t.node_id,
               "names": [_name(s), _name(t)], "label": line["label"], "line": line,
               "from": edge.edge_type, "to": to, "admitted": _holds(s, t, to),
               "contradiction": contradiction(line, style, to)}
        if edge.edge_type not in (style, GENERIC_CONNECTION) or edge.attributes.get("origin") == "user":
            kept.append(row)
        else:
            changes.append(row)
    return {"changes": changes, "kept": kept,
            "counts": {**{k: counts[k] for k in ("labelled", "right", "missing")},
                       "by_change": dict(Counter(
                           f"{r['from']} → {r['to'] if r['admitted'] else GENERIC_CONNECTION}"
                           for r in changes))}}


def apply_label_plan(graph: Any, plan: Mapping[str, Any], *, edges: Optional[Iterable[str]] = None
                     ) -> Reconciliation:
    """Give the edges of ``plan`` the relation written on their line: all of its
    ``changes``, or those with the ids ``edges``. In one step, that
    :func:`s3dgraphy.reconcile.undo` takes back; everything holds or nothing
    changes (:class:`~s3dgraphy.reconcile.ReconcileError`). An edge that takes a
    type has a new id, as in a reconciliation; the nodes do not change."""
    from .temporal.relative_chronology import RELATIVE_CHRONOLOGY_EDGES
    rows = {r["edge"]: r for r in plan["changes"]}
    chosen = list(rows) if edges is None else list(dict.fromkeys(edges))
    work = _Work(graph)
    result = Reconciliation(left_before=left(graph))
    done: Counter = Counter()
    for eid in chosen:
        row, edge = rows.get(eid), work.by_id.get(eid)
        if row is None:
            raise ReconcileError(f"no edge {eid!r} in this plan")
        if edge is None or (edge.edge_type, edge.edge_source, edge.edge_target) != (
                row["from"], row["source"], row["target"]):
            raise ReconcileError(f"the edge {eid!r} is no longer the one of the plan: make it again")
        s, t = work.nodes[edge.edge_source], work.nodes[edge.edge_target]
        labelled = copy.copy(edge)
        labelled.attributes = {**(edge.attributes or {}), YED_LINE: copy.deepcopy(row["line"])}
        if row["to"] not in RELATIVE_CHRONOLOGY_EDGES:
            labelled.attributes.pop("origin", None)         # it says where a chronology is from
        if _holds(s, t, row["to"]):
            outcome = "typed" if work.typed(edge, row["to"], like=labelled) else "already_said"
        else:
            labelled.edge_type = GENERIC_CONNECTION
            labelled.attributes[REQUESTED_EDGE_TYPE] = row["to"]
            work.now[id(edge)] = labelled
            outcome = "to_reconcile"
        done[(row["from"], row["to"], outcome)] += 1
    work.write(result)
    result.applied = [{"from": a, "to": b, "outcome": o, "connections": n}
                      for (a, b, o), n in done.items()]
    result.left_after = left(graph)
    return result


__all__ = ["apply_label_plan", "contradiction", "contradiction_sentence", "label_of",
           "label_plan", "written_relation"]
