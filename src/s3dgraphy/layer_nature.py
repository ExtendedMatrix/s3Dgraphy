"""The NATURE OF THE LAYER proposed by the genre of the sheet (MICRO-PT82).

E.D., 19 Dec 2026 (decision 4, «concordo» on the PT81 report): at import a
record whose genre is coating (``stratigraphic_kind``, a USR / USS) PROPOSES the
nature of the layer «coating», a masonry record (a USM) «construction» — editable,
never imposed.

The rule is declared on the quale (``em_qualia_types.json``,
``layer_nature.proposed_from``: the element and the value → term table), read
here. A proposal is an ordinary ``layer_nature`` PropertyNode of the unit
(``has_property``): its value the key of the term (a value equal to a key of the
list is that term), its term (IRI, label, vocabulary em-layer-nature) the
relation ``crm:P2_has_type`` to the node of the concept (nodes 1.6.119,
MICRO-VOC1; read it with ``terms.term_of(prop, graph)``). It is written only on a US that has NO layer_nature yet — the
source's own column always wins, and a second import does not add a second one.
No field in ``data`` of the unit.

MICRO-PT84 (E.D., 19 Dec 2026, «procedi» on the second question of the PT82
report; qualia 1.6.33): THE PROPOSAL CARRIES A SIGN, its paradata — the
property ``has_data_provenance`` an :class:`ExtractorNode` «proposed from the
genre of the sheet» (its description says the genre and the term), which is
``extracted_from`` the unit itself (connections 1.6.24: a unit as a source —
the unit's record states its genre), and has no ``has_author``: nobody has
chosen it yet. :func:`proposal_of` recognises it from that shape alone (no
field in ``data``, of the property nor of the extractor); :func:`settle_proposal`
takes it away when a person changes the nature or confirms it — the property
then carries that person's editorial stamp, the proposal is their choice.

The pyArchInit SYNC proposes nothing (it mirrors pyArchInit at every
projection; the AI03 baseline is unchanged): the proposal is made by the
mapper (``apply_mapping``) and by the xlsx importer only.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional
from .editorial import is_revision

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


#: the words of the sign, in English as the library writes its paradata; a
#: client translates it from the shape (EMStudio: insp.natureProposed)
PROPOSAL_TEXT = ("Proposed from the genre of the sheet ({kind}): the nature of the "
                 "layer {nature}. A proposal: nobody has chosen it yet.")


def _extractor_name(graph: Any, unit: Any) -> str:
    """``<unit>.<ordinal>``, the name of an extractor whose source is a unit
    (connections 1.6.24, as a document's D.3.1)."""
    n = sum(1 for e in graph.edges
            if e.edge_type == "extracted_from" and e.edge_target == unit.node_id)
    return f"{getattr(unit, 'name', None) or unit.node_id}.{n + 1}"


def proposal_of(graph: Any, property_id: str) -> Optional[Dict[str, Any]]:
    """The SIGN of a proposed nature on ``property_id``, or None.

    A ``layer_nature`` property whose ``has_data_provenance`` reaches an
    extractor ``extracted_from`` the very unit that ``has_property`` it, with
    no author and no other source: ``{property, extractor, unit, kind}``."""
    prop = graph.find_node_by_id(property_id)
    if prop is None or not (getattr(prop, "property_type", None) == QUALE
                            or getattr(prop, "name", None) == QUALE):
        return None
    owners = {e.edge_source for e in graph.edges
              if e.edge_type == "has_property" and e.edge_target == property_id}
    for e in graph.edges:
        if e.edge_type != "has_data_provenance" or e.edge_source != property_id:
            continue
        x = graph.find_node_by_id(e.edge_target)
        if getattr(x, "node_type", None) != "extractor":
            continue
        out = [f for f in graph.edges if f.edge_source == x.node_id]
        sources = {f.edge_target for f in out if f.edge_type == "extracted_from"}
        if (len(sources) == 1 and sources <= owners
                and not any(f.edge_type == "has_author" and not is_revision(f) for f in out)):
            from .nodes.stratigraphic_node import STRATIGRAPHIC_KIND
            unit = graph.find_node_by_id(next(iter(sources)))
            kind = getattr(unit, STRATIGRAPHIC_KIND, None) or \
                (getattr(unit, "data", None) or {}).get(STRATIGRAPHIC_KIND) or ""
            return {"property": property_id, "extractor": x.node_id,
                    "unit": unit.node_id, "kind": kind}
    return None


def settle_proposal(graph: Any, property_id: str) -> bool:
    """A person changed or confirmed the nature: the sign goes (the extractor
    and its edges). True when there was one. The value is the caller's to
    write (it is the person's): this only takes the proposal away."""
    sign = proposal_of(graph, property_id)
    if sign is None:
        return False
    graph.remove_node(sign["extractor"])
    return True


def propose_from_kind(graph: Any, node_ids: Optional[Iterable[str]] = None
                      ) -> List[Dict[str, str]]:
    """Write the proposal on every US of ``node_ids`` (all the graph's when
    None) whose genre proposes a nature and that has none, with its sign
    (MICRO-PT84). Returns ``[{unit, kind, nature, property, extractor}]``,
    one per property written."""
    from .nodes.extractor_node import ExtractorNode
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
        graph.add_node(prop)
        set_term(prop, term(key), write_value=False, graph=graph)
        graph.add_edge(f"{nid}_has_property_{pid}", nid, pid, "has_property")
        kind = getattr(node, STRATIGRAPHIC_KIND, None) or \
            (getattr(node, "data", None) or {}).get(STRATIGRAPHIC_KIND) or ""
        # MICRO-PT84 · the sign: an extractor from the unit's own record
        xid = f"{pid}_proposal"
        if graph.find_node_by_id(xid) is None:
            graph.add_node(ExtractorNode(
                node_id=xid, name=_extractor_name(graph, node),
                description=PROPOSAL_TEXT.format(kind=kind, nature=key)))
            graph.add_edge(f"{pid}_has_data_provenance_{xid}", pid, xid,
                           "has_data_provenance")
            graph.add_edge(f"{xid}_extracted_from_{nid}", xid, nid, "extracted_from")
        out.append({"unit": nid, "kind": kind, "nature": key, "property": pid,
                    "extractor": xid})
    return out
