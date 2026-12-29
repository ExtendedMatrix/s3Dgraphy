"""The generic connections in a GraphML (MICRO-GEN1, E.D. 28 Dec 2026).

In yEd a line has a style and not a type: a ``generic_connection`` drawn as a
plain line would read ``is_after``, an order nobody stated. So it leaves with
the line yEd had drawn, if it came from there, and with a **sign** in the edge
key ``_s3d_generic``; read again, it is generic again. What has no line in the
drawing (a group without a role and its members, a node without a type) travels
in the graph-level key ``_s3d_to_reconcile``. yEd keeps both keys. A file without them is read as
always.

Shared by the exporter (lxml), the patcher and the importer (ElementTree):
``ET`` is the caller's.
"""
from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List, Optional, Tuple

from ...reconcile import YED_LINE
from .notes_xml import NS_G, NS_Y

EDGE_KEY_ID, EDGE_ATTR_NAME = "d_s3d_generic", "_s3d_generic"
KEY_ID, ATTR_NAME = "d_s3d_to_reconcile", "_s3d_to_reconcile"

#: what the importer writes again by itself
_TRACKING = ("original_edge_id", "original_source_id", "original_target_id")


# ── the line ─────────────────────────────────────────────────────────────────

def drawn_line(edge_elem: Any) -> Dict[str, Any]:
    """What yEd drew for an ``<edge>``: ``{type, width, color, arrows, label}``,
    each only when the file says it."""
    out: Dict[str, Any] = {}
    style = edge_elem.find(f".//{NS_Y}LineStyle")
    if style is not None:
        for k in ("type", "width", "color"):
            if style.get(k):
                out[k] = style.get(k)
    arrows = edge_elem.find(f".//{NS_Y}Arrows")
    if arrows is not None:
        out["arrows"] = [arrows.get("source") or "none", arrows.get("target") or "none"]
    labels = [(el.text or "").strip() for el in edge_elem.iter(f"{NS_Y}EdgeLabel")]
    label = " · ".join(x for x in labels if x)
    if label:
        out["label"] = label
    return out


def line_of(edge: Any) -> Dict[str, Any]:
    """The original line of a generic edge, with the plain one for what is not
    known."""
    line = (getattr(edge, "attributes", None) or {}).get(YED_LINE)
    line = line if isinstance(line, dict) else {}
    arrows = line.get("arrows")
    if not (isinstance(arrows, (list, tuple)) and len(arrows) == 2):
        arrows = ("none", "standard")
    return {"type": str(line.get("type") or "line"), "width": str(line.get("width") or "1.0"),
            "color": str(line.get("color") or "#000000"),
            "arrows": tuple(str(a) for a in arrows), "label": str(line.get("label") or "")}


def write_label(ET: Any, edge_elem: Any, text: str) -> None:
    poly = edge_elem.find(f".//{NS_Y}PolyLineEdge")
    if poly is not None and text:
        label = ET.Element(f"{NS_Y}EdgeLabel")
        label.text = text
        bend = poly.find(f"{NS_Y}BendStyle")        # yEd wants it before the bends
        poly.insert(list(poly).index(bend) if bend is not None else len(poly), label)


def labels_of_the_drawing(graph: Any) -> Dict[Tuple[str, str, str], str]:
    """The labels of the relations the exporter draws as ``is_after`` or
    ``has_same_time`` (MICRO-LAB1): ``(drawn type, source, target) → label``. An
    order drawn from the other end has none, because a label is read from the
    source of its line; its relation is in the side channel, label included."""
    from ...temporal.no_cycle import relation_kind
    from ...yed_labels import label_of
    out: Dict[Tuple[str, str, str], str] = {}
    for e in graph.edges:
        kind, text = relation_kind(e.edge_type), label_of(e)
        if not (kind and text):
            continue
        s, t = e.edge_source, e.edge_target
        if kind[0] == "same":
            out.setdefault(("has_same_time", s, t), text)
            out.setdefault(("has_same_time", t, s), text)
        elif kind[1]:
            out.setdefault(("is_after", s, t), text)
    return out


def dress(ET: Any, edge_elem: Any, edge: Any) -> None:
    """Give an ``<edge>`` just drawn the original line, and the sign."""
    line = line_of(edge)
    style = edge_elem.find(f".//{NS_Y}LineStyle")
    if style is not None:
        for k in ("type", "width", "color"):
            style.set(k, line[k])
    arrows = edge_elem.find(f".//{NS_Y}Arrows")
    if arrows is not None:
        arrows.set("source", line["arrows"][0])
        arrows.set("target", line["arrows"][1])
    write_label(ET, edge_elem, line["label"])
    sign = ET.SubElement(edge_elem, f"{NS_G}data")
    sign.set("key", EDGE_KEY_ID)
    sign.text = _dump({"line": line["type"], "attributes": _attributes(edge)})


def _attributes(edge: Any) -> Dict[str, Any]:
    from ..emjson_exporter import _edge_payload
    return {k: v for k, v in (_edge_payload(edge).get("attributes") or {}).items()
            if k not in _TRACKING}


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _load(text: Optional[str]) -> Dict[str, Any]:
    try:
        value = json.loads(text or "")
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def sign_of(edge_elem: Any, key_id: Optional[str]) -> Optional[Dict[str, Any]]:
    """The attributes of an edge signed as generic, or None. None too when its
    line has another style than the one it left with: somebody drew it again in
    yEd, and what they drew counts."""
    if not key_id:
        return None
    el = next((d for d in edge_elem.findall(f"{NS_G}data") if d.get("key") == key_id), None)
    if el is None or not (el.text or "").strip():
        return None
    sign = _load(el.text)
    if sign.get("line") and drawn_line(edge_elem).get("type") != sign["line"]:
        return None
    attrs = sign.get("attributes")
    return dict(attrs) if isinstance(attrs, dict) else {}


# ── what the drawing does not hold ───────────────────────────────────────────

def payload(graph: Any, drawn: Iterable[int], written: Iterable[str]
            ) -> Tuple[Optional[Dict[str, Any]], set, set]:
    """The groups without a role, the nodes without a type and the generic edges
    that are no line of the drawing, when both their ends are in the file
    (``written``: the ids of its nodes). Returns ``(payload | None, ids of the
    nodes, id() of the edges)``."""
    from ...nodes.base_node import Node
    from ...edges.connection_resolver import GENERIC_CONNECTION
    from ...reconcile import _is_group, left
    from ..emjson_exporter import _edge_payload, _node_payload
    drawn, there = set(drawn), set(written)
    nodes = [n for n in graph.nodes if n.node_id not in there
             and (_is_group(n) or (type(n) is Node and n.node_type == "Node"))]
    ids = {n.node_id for n in nodes}
    there |= ids
    edges: List[Any] = [e for e in graph.edges if e.edge_type == GENERIC_CONNECTION
                        and id(e) not in drawn and e.edge_source in there and e.edge_target in there]
    kept = {k: v for k, v in left(graph).items() if v}
    if not (nodes or edges or kept):
        return None, set(), set()
    out: Dict[str, Any] = {"nodes": [_node_payload(n) for n in nodes],
                           "edges": [_edge_payload(e) for e in edges]}
    if kept:
        out["left"] = kept
    return out, ids, {id(e) for e in edges}


def declare(ET: Any, root: Any, attr_name: str, key_id: str, key_for: str) -> None:
    """The ``<key>``, once, before the graph."""
    if any(k.get("attr.name") == attr_name for k in root.findall(f"{NS_G}key")):
        return
    key = ET.Element(f"{NS_G}key")
    for k, v in (("attr.name", attr_name), ("attr.type", "string"), ("for", key_for), ("id", key_id)):
        key.set(k, v)
    root.insert(list(root).index(root.find(f"{NS_G}graph")), key)


def write_payload(ET: Any, root: Any, graph_elem: Any, value: Dict[str, Any]) -> None:
    declare(ET, root, ATTR_NAME, KEY_ID, "graph")
    d = ET.Element(f"{NS_G}data")
    d.set("key", KEY_ID)
    d.text = _dump(value)
    graph_elem.insert(0, d)


def read_payload(root: Any) -> Dict[str, Any]:
    key = next((k.get("id") for k in root.findall(f"{NS_G}key")
                if k.get("attr.name") == ATTR_NAME), None)
    if not key:
        return {}
    for g in root.findall(f"{NS_G}graph"):
        for d in g.findall(f"{NS_G}data"):
            if d.get("key") == key:
                return _load(d.text)
    return {}
