"""The NATURE OF THE LAYER proposed by the genre of the sheet (MICRO-PT82).

E.D., 19 Dec 2026 (decision 4, «concordo» on the PT81 report): at import a
record whose genre is coating (``stratigraphic_kind``, a USR / USS) PROPOSES the
nature of the layer «coating», a masonry record (a USM) «construction» — editable,
never imposed.

The rule is declared on the quale (``em_qualia_types.json``,
``layer_nature.proposed_from``: the element and the value → term table), read
here. A proposal is an ordinary ``layer_nature`` PropertyNode of the unit
(``has_property``): its value the key of the term (a value equal to a key of the
list is that term), ``data.concept`` the term (IRI, label, vocabulary
em-layer-nature). It is written only on a US that has NO layer_nature yet — the
source's own column always wins, and a second import does not add a second one.
No field in ``data`` of the unit.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional

QUALE = "layer_nature"


@lru_cache(maxsize=1)
def _quale() -> Dict[str, Any]:
    import json
    from pathlib import Path
    path = Path(__file__).resolve().parent / "JSON_config" / "em_qualia_types.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for cat in data.get("qualia_categories") or []:
        for sub in (cat.get("subcategories") or {}).values():
            for q in sub.get("qualia") or []:
                if q.get("id") == QUALE:
                    return q
    return {}


def proposal_table() -> Dict[str, str]:
    """``{stratigraphic_kind: term key}`` as the quale declares it
    (``{"coating": "coating", "masonry": "construction"}``)."""
    rule = _quale().get("proposed_from") or {}
    return dict(rule.get("values") or {})


def term(key: str) -> Optional[Dict[str, Any]]:
    """The term of ``key`` in the closed list (``{concept, label, vocabulary,
    version}``), or None for a key the list does not hold."""
    q = _quale()
    t = (q.get("terms") or {}).get(key)
    if not t:
        return None
    voc = q.get("vocabulary") or {}
    return {"concept": t["concept"], "label": t.get("name", key), "lang": "en",
            "vocabulary": voc.get("module") or q.get("vocabulary_source"),
            "version": voc.get("version")}


def _has_nature(graph: Any, unit_id: str) -> bool:
    for e in graph.edges:
        if e.edge_type != "has_property" or e.edge_source != unit_id:
            continue
        p = graph.find_node_by_id(e.edge_target)
        if p is not None and (getattr(p, "property_type", None) == QUALE
                              or getattr(p, "name", None) == QUALE):
            return True
    return False


def proposed_nature(graph: Any, node: Any) -> Optional[str]:
    """The key the genre of ``node`` proposes, or None: not a US, no genre, a
    genre the rule does not name, or a unit that already says its nature."""
    if getattr(node, "node_type", None) != "US":
        return None
    from .nodes.stratigraphic_node import STRATIGRAPHIC_KIND
    kind = getattr(node, STRATIGRAPHIC_KIND, None)
    if kind is None:
        kind = (getattr(node, "data", None) or {}).get(STRATIGRAPHIC_KIND)
    key = proposal_table().get(kind or "")
    if not key or term(key) is None or _has_nature(graph, node.node_id):
        return None
    return key


def propose_from_kind(graph: Any, node_ids: Optional[Iterable[str]] = None
                      ) -> List[Dict[str, str]]:
    """Write the proposal on every US of ``node_ids`` (all the graph's when
    None) whose genre proposes a nature and that has none. Returns
    ``[{unit, kind, nature, property}]``, one per property written."""
    from .nodes.property_node import PropertyNode
    from .nodes.stratigraphic_node import STRATIGRAPHIC_KIND
    from .terms import set_term
    ids = list(node_ids) if node_ids is not None else [n.node_id for n in graph.nodes]
    out: List[Dict[str, str]] = []
    for nid in ids:
        node = graph.find_node_by_id(nid)
        if node is None:
            continue
        key = proposed_nature(graph, node)
        if key is None:
            continue
        pid = f"{nid}_{QUALE}"
        if graph.find_node_by_id(pid) is not None:
            continue
        prop = PropertyNode(node_id=pid, name=QUALE, description=key, value=key,
                            property_type=QUALE, data={}, url="")
        set_term(prop, term(key), write_value=False)
        graph.add_node(prop)
        graph.add_edge(f"{nid}_has_property_{pid}", nid, pid, "has_property")
        out.append({"unit": nid, "kind": getattr(node, STRATIGRAPHIC_KIND, None) or "",
                    "nature": key, "property": pid})
    return out
