"""The working notes in a GraphML (MICRO-COL8, E.D. 28 Dec 2026, 10:27).

A note is the yellow box of the EM palette with its text written in it, and a
dashed line to each node it is about. What a box cannot say — the state, the
date, the author, a node yEd cannot link to (an epoch is a row of the swimlane)
— travels in the graph-level key ``_s3d_notes``, that yEd ignores and keeps.
Shared by the exporter (lxml) and by the patcher (ElementTree): ``ET`` is the
caller's.
"""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, Optional, Tuple

from ...notes import ABOUT, AUTHOR, DRAWING, is_note
from ...editorial import is_revision

NS_G = "{http://graphml.graphdrawing.org/xmlns}"
NS_Y = "{http://www.yworks.com/xml/graphml}"

KEY_ID = "d_s3d_notes"
ATTR_NAME = "_s3d_notes"

#: The box of a note that has none yet.
DEFAULT_SIZE = (180.0, 60.0)


def fill_colour() -> str:
    """The yellow of the EM palette (visual rules, ``NOTE.graphml_fill``)."""
    from ...nodes.base_node import load_json_mapping
    style = (load_json_mapping("em_visual_rules.json").get("node_styles") or {}).get("NOTE") or {}
    return (style.get("style") or {}).get("graphml_fill") or "#FFCC00"


def note_rect(node: Any, corner_of: Callable[[str], Optional[Tuple[float, float]]],
              about: Optional[str], spare: Tuple[float, float]) -> Tuple[float, float, float, float]:
    """Where the box goes on a sheet that has just been laid out: by the node it
    stood by, at the same offset; else above what it is about; else ``spare``."""
    drawing = (getattr(node, "attributes", None) or {}).get(DRAWING) or {}
    box, beside = drawing.get("box") or {}, drawing.get("beside") or {}
    w, h = float(box.get("w") or DEFAULT_SIZE[0]), float(box.get("h") or DEFAULT_SIZE[1])
    at = corner_of(beside.get("node")) if beside.get("node") else None
    if at is not None:
        return at[0] + float(beside.get("dx") or 0), at[1] + float(beside.get("dy") or 0), w, h
    at = corner_of(about) if about else None
    if at is not None:
        return at[0] + 40.0, at[1] - h - 15.0, w, h
    return spare[0], spare[1], w, h


def note_element(ET: Any, node: Any, xml_id: str, rect: Tuple[float, float, float, float],
                 *, emid_key: Optional[str], graphics_key: str) -> Any:
    """The ``<node>`` of a note."""
    el = ET.Element(f"{NS_G}node")
    el.set("id", xml_id)
    if emid_key:
        d = ET.SubElement(el, f"{NS_G}data")
        d.set("key", emid_key)
        d.text = node.node_id
    d = ET.SubElement(el, f"{NS_G}data")
    d.set("key", graphics_key)
    shape = ET.SubElement(d, f"{NS_Y}ShapeNode")

    def child(tag, text=None, **attrs):
        c = ET.SubElement(shape, f"{NS_Y}{tag}")
        for k, v in attrs.items():
            c.set(k, str(v))
        c.text = text
        return c

    x, y, w, h = rect
    child("Geometry", height=h, width=w, x=x, y=y)
    child("Fill", color=fill_colour(), transparent="false")
    child("BorderStyle", color="#000000", raised="false", type="line", width="1.0")
    label = child("NodeLabel", node.description or node.name or "", alignment="center",
                  autoSizePolicy="node_size", configuration="CroppingLabel", fontFamily="Dialog",
                  fontSize="12", fontStyle="plain", hasBackgroundColor="false", hasLineColor="false",
                  horizontalTextPosition="center", iconTextGap="4", modelName="internal",
                  modelPosition="c", textColor="#000000", verticalTextPosition="bottom", visible="true")
    label.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    child("Shape", type="rectangle")
    return el


def notes_payload(graph: Any, drawn: Callable[[Any], bool]) -> Optional[Dict[str, Any]]:
    """The side channel: every note with its ``data``, and the edges of it that
    are not ``drawn`` as lines. None when the graph has no note."""
    from ..emjson_exporter import _node_payload
    notes = [n for n in graph.nodes if is_note(n)]
    if not notes:
        return None
    ids = {n.node_id for n in notes}
    edges: Dict[str, list] = {}
    authors: Dict[str, Dict[str, Any]] = {}
    for e in graph.edges:
        if e.edge_source not in ids or e.edge_type not in (ABOUT, AUTHOR) or is_revision(e) or drawn(e):
            continue
        target = graph.find_node_by_id(e.edge_target)
        if target is None:
            continue
        edges.setdefault(e.edge_source, []).append(
            {"id": e.edge_id, "type": e.edge_type, "target": e.edge_target,
             "target_name": str(getattr(target, "name", "") or ""), "target_type": target.node_type})
        if e.edge_type == AUTHOR and target.node_id not in authors:
            p = _node_payload(target)
            authors[target.node_id] = {
                "id": target.node_id, "type": target.node_type, "name": p.get("name") or "",
                "description": p.get("description") or "", "data": p.get("data") or {}}
    return {"notes": [{"id": n.node_id, "name": n.name or "", "data": _node_payload(n).get("data") or {},
                       "edges": edges.get(n.node_id, [])} for n in notes],
            "authors": list(authors.values())}


def write_payload(ET: Any, root: Any, graph_elem: Any, payload: Optional[Dict[str, Any]]) -> None:
    """Write the side channel (and its key) under ``root``; an old one is
    replaced, or taken away when there is no note any more."""
    key = next((k for k in root.findall(f"{NS_G}key") if k.get("attr.name") == ATTR_NAME), None)
    if key is not None:
        for d in [d for d in graph_elem.findall(f"{NS_G}data") if d.get("key") == key.get("id")]:
            graph_elem.remove(d)
    if payload is None:
        return
    if key is None:
        key = ET.Element(f"{NS_G}key")
        for k, v in (("attr.name", ATTR_NAME), ("attr.type", "string"), ("for", "graph"), ("id", KEY_ID)):
            key.set(k, v)
        root.insert(list(root).index(graph_elem), key)
    d = ET.Element(f"{NS_G}data")
    d.set("key", key.get("id"))
    d.text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    graph_elem.insert(0, d)
