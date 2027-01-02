"""The DOUBLE VALUE of a controlled field: the code of the term and the word written.

MICRO-U-VOCABOLARI-COME-FONT (E.D., 18 Nov 2026). A value taken from a
vocabulary is kept twice, always:

* the CODE of the term — its URI, the identity, the same in every language;
* the LABEL written when it was entered, with its LANGUAGE;
* the VOCABULARY it came from and the VERSION of it.

**Where it lives.** In the graph (MICRO-VOC1, E.D. 29 Dec 2026, 16:08): the
PropertyNode keeps the WORD, and a CIDOC relation goes from it to the node of the
term, one for a graph however many values use it::

    property «material_type», value «calcare»
        ─crm:P2_has_type→  crm:E55_Type, id http://dati.beniculturali.it/…/def/031,
                           name «calcare»,
                           data {labels: {it: calcare}, vocabulary: iccd-ra-materia,
                                 version: 2018-09}

* on the PROPERTY: ``value`` (and its mirror ``description``), the word of the
  source: a reader that does not know the concept reads what it always read;
* on the CONCEPT (:func:`ensure_concept`): its IRI, the labels by language, the
  vocabulary, its version;
* on the EDGE: the degree of the correspondence (``match``: :data:`MATCHES`), when
  somebody said one; and, only when this value says otherwise than the concept's
  node, the ``lang`` the word is written in, the ``vocabulary``, the ``version``.

**The older form.** Until nodes 1.6.118 the term was nested on the property, in
``data.concept`` (``{concept, label, lang, vocabulary, version}``, or a bare IRI).
:func:`term_of` reads both; opening a file converts it
(:func:`s3dgraphy.data_to_nodes.migrate`, :func:`convert`). The term is a relation,
so **a reader needs the graph**: ``term_of(node, graph)``. Without it only the older
form can be seen. ``graph`` is a :class:`~s3dgraphy.graph.Graph`, a section of an
em.json (``{"nodes", "edges"}``) or a :class:`TermIndex` of one, for a loop.

The same shape is read on a unit's deprecated ``data.definition``
(:func:`~s3dgraphy.nodes.stratigraphic_node.definition_parts` reads the first
two keys and ignores the others, as before).

**Which fields are controlled.** A PropertyNode whose quale
(``em_qualia_types.json``: its name, or the quale its name stands for in
``property_names``) is a ``controlled_vocabulary`` with an external
``vocabulary_source`` (Getty AAT for materials, techniques, functions, styles
…). A value of such a field that is only text is valid — tolerated — and is
said «not controlled» (:func:`vocabulary_warnings`).

**The em.json declares** the vocabularies its values use, with their version,
as a document declares its fonts (:func:`declare`, the top-level
``vocabularies`` section). A COPY of the terms used — all their languages — may
go in the file, off by default, only for vocabularies whose licence lets them
travel (tiers A and B), record by record (:func:`declare` with
``embed=True``).
"""
from __future__ import annotations

import copy
import json
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from .authorities import alignments as _al
from .authorities import packages as _pk

#: the data key of the term on a PropertyNode, in a file before nodes 1.6.119
TERM_KEY = "concept"
#: the relation from a property to its term, and the class of the term's node
TERM_EDGE = "crm:P2_has_type"
TERM_CLASS = "crm:E55_Type"
#: the degrees of a correspondence, the closest first (the words of
#: ``authority_refs``; a SKOS name, ``closeMatch``, is read as its degree)
MATCHES = ("exact", "close", "broad", "narrow", "related")
#: the language of a label whose language nobody said (BCP 47)
NO_LANG = "und"
#: the top-level key of the declaration in an em.json
VOCABULARIES_KEY = "vocabularies"

#: warning kinds — the subcategory ``vocabulary`` of the graph's warnings
KIND_UNCONTROLLED = "uncontrolled_value"
KIND_MISSING_VOCABULARY = "missing_vocabulary"
WARNING_CATEGORY = "vocabulary"
VOCABULARY_WARNING_KINDS = (KIND_UNCONTROLLED, KIND_MISSING_VOCABULARY)

#: what :func:`value_label` says it read the label from
FROM_VOCABULARY = "vocabulary"
FROM_STORED = "stored"
FROM_TEXT = "text"
#: the label came from a concept a person VERIFIED as matching (MICRO-PL02)
FROM_ALIGNMENT = "alignment"


# ── the controlled fields ───────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _qualia_table() -> Tuple[Dict[str, Dict[str, Any]], Dict[str, str]]:
    from .datamodel import JSON_CONFIG
    doc = json.loads((JSON_CONFIG / "em_qualia_types.json").read_text(encoding="utf-8"))
    qualia: Dict[str, Dict[str, Any]] = {}

    def walk(o: Any) -> None:
        if isinstance(o, dict):
            if "id" in o and "data_type" in o:
                qualia[str(o["id"]).lower()] = o
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(doc.get("qualia_categories") or doc)
    aliases = {k.lower(): str(v.get("quale")).lower()
               for k, v in (doc.get("property_names") or {}).items()
               if isinstance(v, dict) and v.get("quale")}
    return qualia, aliases


def quale_of(name: Any) -> Optional[str]:
    """The quale id a property name stands for (``Material`` → ``material_type``)."""
    key = str(name or "").strip().lower()
    if not key:
        return None
    qualia, aliases = _qualia_table()
    if key in qualia:
        return key
    return aliases.get(key)


def deprecated_quale(name: Any) -> Optional[Dict[str, Any]]:
    """What replaces a DEPRECATED quale (em_qualia_types ``deprecated`` /
    ``replaced_by``, 1.6.44, MICRO-ENZ1): ``{"quale", "range_limit"?,
    "when_unit_type"?, "why"}``; None for a quale in force or unknown. A
    deprecated quale is still read (files written before keep it); a mapping
    that names it is told what to write instead."""
    key = quale_of(name)
    if not key:
        return None
    entry = _qualia_table()[0].get(key) or {}
    if not entry.get("deprecated"):
        return None
    return {**dict(entry.get("replaced_by") or {}), "why": str(entry["deprecated"])}


def expected_for(name: Any) -> Tuple[str, ...]:
    """The node types on which the quale ``name`` (its id, or a name the file
    reads as it) is EXPECTED — ``expected_for`` in ``em_qualia_types.json``
    (1.6.37, MICRO-PT104), the types written as in the node datamodel
    (``USD``, ``USVn``, ``serVSF``…). Empty when it declares none.

    Declarative only: it orders and marks what a tool offers for a unit; a
    property that is missing is neither refused nor warned."""
    q = quale_of(name)
    if not q:
        return ()
    types = _qualia_table()[0].get(q, {}).get("expected_for") or []
    return tuple(str(t) for t in types if isinstance(t, str))


def expected_qualia(node_type: Any) -> Tuple[str, ...]:
    """The quale ids expected on a unit of ``node_type`` (``USVn`` →
    ``("existence",)``), in the order of the qualia file."""
    t = str(node_type or "").strip()
    if not t:
        return ()
    return tuple(qid for qid, entry in _qualia_table()[0].items()
                 if t in (entry.get("expected_for") or []))


def check_expected_for() -> List[str]:
    """The problems of the ``expected_for`` fields of the qualia file: a field
    that is not a list of names, a name that is not a stratigraphic node type
    of the node datamodel (``StratigraphicNode.subtypes``). Empty = valid."""
    from .datamodel import JSON_CONFIG
    nodes = json.loads((JSON_CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    known = set(((nodes.get("stratigraphic_nodes") or {}).get("StratigraphicNode") or {})
                .get("subtypes") or {})
    problems: List[str] = []
    for qid, entry in _qualia_table()[0].items():
        if "expected_for" not in entry:
            continue
        types = entry["expected_for"]
        if not isinstance(types, list) or not all(isinstance(t, str) for t in types):
            problems.append(f"{qid}: expected_for must be a list of node types")
            continue
        for t in types:
            if t not in known:
                problems.append(f"{qid}: expected_for names {t!r}, not a stratigraphic node type")
        if len(set(types)) != len(types):
            problems.append(f"{qid}: expected_for repeats a node type")
    return problems


def controlled_quale(name: Any, overlay: Any = None) -> Optional[Dict[str, Any]]:
    """The quale entry when a property of this name takes its values from an
    external vocabulary; None otherwise (free text, numbers, a closed custom
    list). MICRO-PL03 · with the ``overlay`` of the active community packages
    (:class:`s3dgraphy.profiles.ProfileOverlay`), a package's quale controlled
    by its own scheme (``qualia_vocabularies``) is controlled too."""
    if overlay:
        own = overlay.qualia_types().get(str(name or "").strip())
        if own and own.get("origin") != "core" and own.get("vocabulary_source"):
            return own
    q = quale_of(name)
    if not q:
        return None
    entry = _qualia_table()[0].get(q) or {}
    if not str(entry.get("data_type") or "").startswith("controlled_vocabulary"):
        return None
    if str(entry.get("vocabulary_source") or "custom") == "custom":
        return None
    return entry


def _fields(node: Any) -> Tuple[str, Any, Any, Dict[str, Any]]:
    """``(kind, name, value, data)`` of a node object or an em.json node dict."""
    if isinstance(node, Mapping):
        data = node.get("data") or {}
        kind = node.get("node_type") or node.get("type")
        value = data.get("value", node.get("description"))
        name = data.get("property_type") if data.get("property_type") not in (None, "", "string") else None
        return str(kind or ""), (node.get("name") or name), value, data
    data = getattr(node, "data", None)
    data = data if isinstance(data, dict) else {}
    ptype = getattr(node, "property_type", None)
    name = getattr(node, "name", None) or (ptype if ptype not in (None, "", "string") else None)
    return str(getattr(node, "node_type", "") or ""), name, getattr(node, "value", None), data


def is_controlled(node: Any, overlay: Any = None) -> bool:
    kind, name, _, _ = _fields(node)
    return kind == "property" and controlled_quale(name, overlay) is not None


# ── the term ────────────────────────────────────────────────────────────────

def make_term(concept: str, label: str, lang: str, vocabulary: Optional[str] = None,
              version: Optional[str] = None) -> Dict[str, Any]:
    """The double value: ``{concept, label, lang, vocabulary?, version?}``."""
    concept = str(concept or "").strip()
    if not concept.startswith(("http://", "https://", "urn:")):
        raise ValueError(f"a term's code is an URI, not {concept!r}")
    out = {"concept": concept, "label": str(label or "").strip(),
           "lang": str(lang or "").strip().lower()}
    if vocabulary:
        out["vocabulary"] = str(vocabulary)
    if version:
        out["version"] = str(version)
    return out


def is_iri(text: Any) -> bool:
    return isinstance(text, str) and text.strip().startswith(("http://", "https://", "urn:"))


def is_concept(node: Any) -> bool:
    """Whether a node (object or em.json dict) is the term of a vocabulary: a
    ``crm:E55_Type`` whose id is an IRI. A free kind (``entity_kind``) is an E55
    with an id of its own, and is not one."""
    if isinstance(node, Mapping):
        return node.get("node_type") == TERM_CLASS and is_iri(_node_id(node))
    return getattr(node, "node_type", None) == TERM_CLASS and is_iri(_node_id(node))


def _match(value: Any) -> Optional[str]:
    """The degree, in the words of :data:`MATCHES`; another word stays as it is."""
    text = str(value or "").strip()
    if not text:
        return None
    short = text.rsplit("#", 1)[-1].rsplit(":", 1)[-1]
    short = short[:-5] if short.endswith("Match") else short
    return short.lower() if short.lower() in MATCHES else text


def nested_term(node: Any) -> Optional[Dict[str, Any]]:
    """The term a node carries in its own ``data``: ``data.concept`` of a file
    before nodes 1.6.119, or the deprecated ``data.definition`` of a unit."""
    _, _, _, data = _fields(node)
    raw = data.get(TERM_KEY)
    if raw is None and isinstance(data.get("definition"), (dict, str)):
        raw = data.get("definition")
    return _normal(raw)


def _normal(raw: Any) -> Optional[Dict[str, Any]]:
    if is_iri(raw):
        return {"concept": raw.strip(), "label": "", "lang": ""}
    if not isinstance(raw, Mapping):
        return None
    concept = str(raw.get("concept") or "").strip()
    if not concept:
        return None
    out = {"concept": concept, "label": str(raw.get("label") or "").strip(),
           "lang": str(raw.get("lang") or "").strip().lower()}
    for k in ("vocabulary", "version"):
        if raw.get(k):
            out[k] = str(raw[k])
    if _match(raw.get("match")):
        out["match"] = _match(raw["match"])
    return out


def _edges(graph: Any, node_id: Any) -> List[Any]:
    """The edges to the terms of a node. The structural index alone: a property
    just written makes the property indices stale, and reading ``graph.indices``
    would rebuild them at every term of an import."""
    ready = not graph._structure_stale and graph._indices is not None
    index = graph._indices if ready else graph.indices
    return index.edges_by_source_type.get((node_id, TERM_EDGE), [])


class TermIndex:
    """The terms of a graph, or of a section of an em.json, by property. A Graph
    has its own indices; a section is read once, here: make one before a loop."""

    def __init__(self, graph_or_section: Any) -> None:
        self.source = graph_or_section
        self._out: Optional[Dict[str, List[Any]]] = None
        if isinstance(graph_or_section, Mapping):
            from .crdt import is_removed     # a room keeps what was taken out
            from .dissemination import is_removed_edge
            concepts = {_node_id(n): n for n in _nodes(graph_or_section)
                        if isinstance(n, Mapping) and is_concept(n) and not is_removed(n)}
            self._out = {}
            for e in (graph_or_section.get("edges") or []) if concepts else ():
                if e.get("edge_type") == TERM_EDGE and e.get("target") in concepts and not is_removed_edge(e):
                    self._out.setdefault(e.get("source"), []).append(
                        (e.get("attributes") or {}, concepts[e["target"]]))

    def links(self, node_id: Any) -> List[Tuple[Mapping[str, Any], Any]]:
        """``[(attributes of the edge, node of the concept)]``."""
        if self._out is not None:
            return self._out.get(node_id, [])
        from .dissemination import is_removed_edge
        graph, out = self.source, []
        for e in _edges(graph, node_id):
            n = graph.find_node_by_id(e.edge_target)
            if n is not None and is_concept(n) and not is_removed_edge(e):
                out.append((e.attributes or {}, n))
        return out


def _index(graph: Any) -> Optional[TermIndex]:
    return graph if graph is None or isinstance(graph, TermIndex) else TermIndex(graph)


def _concept_data(concept: Any) -> Mapping[str, Any]:
    data = concept.get("data") if isinstance(concept, Mapping) else getattr(concept, "data", None)
    return data if isinstance(data, Mapping) else {}


def concept_labels(concept: Any) -> List[Tuple[str, str]]:
    """``[(language, label)]`` of a concept's node: the preferred ones in the order
    they came, then the others. The language is ``""`` when nobody said it."""
    data = _concept_data(concept)
    out = [(l, str(x)) for l, x in (data.get("labels") or {}).items()]
    out += [(l, str(x)) for l, many in (data.get("alt_labels") or {}).items() for x in many]
    return [("" if l == NO_LANG else l, x) for l, x in out]


def _said(value: Any, attrs: Mapping[str, Any], concept: Any) -> Dict[str, Any]:
    """The term as a value carries it: the label the value IS, when it is one of
    the concept's, else the first the concept has."""
    data, text = _concept_data(concept), "" if value is None else str(value).strip()
    labels = concept_labels(concept)
    if attrs.get("lang"):
        label, lang = text, str(attrs["lang"])
    else:
        lang, label = next(
            (p for p in labels if p[1] == text), None) or next(
            (p for p in labels if p[1].casefold() == text.casefold()), None) or (
            labels[0] if labels else ("", ""))
    out = {"concept": _node_id(concept), "label": label, "lang": lang}
    for k in ("vocabulary", "version"):
        if attrs.get(k) or data.get(k):
            out[k] = str(attrs.get(k) or data[k])
    if attrs.get("match"):
        out["match"] = _match(attrs["match"])
    return out


def _rank(term: Mapping[str, Any]) -> int:
    match = term.get("match")
    return 0 if not match else MATCHES.index(match) if match in MATCHES else len(MATCHES)


def terms_of(node: Any, graph: Any = None) -> List[Dict[str, Any]]:
    """Every term of a node's value, the closest correspondence first (the degree
    is ``match``; a term without one is the term of the value). The older nested
    form only when the graph holds none."""
    index, value = _index(graph), _fields(node)[2]
    found = [_said(value, attrs, c) for attrs, c in index.links(_node_id(node))] if index else []
    data = _fields(node)[3]
    old = nested_term(node) if not found or data.get(TERM_KEY) else None
    if old and not (found and old["concept"] in {t["concept"] for t in found}):
        # beside a relation, it was written after it, by a tool of the older form
        found = [old] + [t for t in found if t.get("match")]
    return sorted(found, key=_rank)


def term_of(node: Any, graph: Any = None) -> Optional[Dict[str, Any]]:
    """The term of a node's value, ``{concept, label, lang, vocabulary?, version?,
    match?}``, or None (a value only text). ``graph`` is where the node is: without
    it only the older nested form can be read. A bare IRI is a term without label."""
    found = terms_of(node, graph)
    return found[0] if found else None


# ── the node of a concept, and the link to it ───────────────────────────────

def _tail(iri: str) -> str:
    """What to call a term nobody gave a label: the end of its IRI."""
    from urllib.parse import unquote
    return unquote(iri.rstrip("/#").replace("#", "/").rsplit("/", 1)[-1].rsplit(":", 1)[-1]) or iri


def _find(graph: Any, node_id: Any) -> Any:
    if isinstance(graph, Mapping):
        return next((n for n in _nodes(graph) if _node_id(n) == node_id), None)
    return graph.find_node_by_id(node_id)


def ensure_concept(graph: Any, term: Mapping[str, Any], *, value: Any = None) -> Any:
    """The node of a term: one for a graph, its id the IRI. What ``term`` says that
    the node does not know yet is added; nothing it says is replaced.

    Two labels in one language: the first stays, the other is beside it
    (``alt_labels``), unless it is ``value``, the word of the source: then the
    property says it already, and it is not the vocabulary's. ``graph`` is a Graph
    or a section of an em.json; the node comes back of the same kind."""
    t = _normal(term)
    if t is None or not is_iri(t["concept"]):
        raise ValueError(f"a term's code is an URI, not {(t or {}).get('concept')!r}")
    iri, node = t["concept"], _find(graph, t["concept"])
    if node is not None and not is_concept(node):
        raise ValueError(f"{iri!r} is a node of this graph, and not a {TERM_CLASS}")
    plain = isinstance(graph, Mapping)
    if node is None:
        name = t["label"] or _tail(iri)
        if plain:
            node = {"id": iri, "node_type": TERM_CLASS, "name": name, "data": {}}
            graph.setdefault("nodes", []).append(node)
        else:
            from .nodes.cidoc_entity_node import CidocEntityNode
            node = CidocEntityNode(iri, name, TERM_CLASS)
            graph.add_node(node)
    data = node.setdefault("data", {}) if plain else getattr(node, "data", None)
    if not isinstance(data, dict):
        data = node.data = {}
    if t["label"]:
        lang, labels = t["lang"] or NO_LANG, data.setdefault("labels", {})
        if not labels:                        # until now it was called by its IRI
            if plain:
                node["name"] = t["label"]
            else:
                node.name = t["label"]
        if lang not in labels:
            labels[lang] = t["label"]
        elif labels[lang] != t["label"] and t["label"] != str(value if value is not None else "").strip():
            others = data.setdefault("alt_labels", {}).setdefault(lang, [])
            if t["label"] not in others:
                others.append(t["label"])
    for k in ("vocabulary", "version"):
        # a version is a version OF the vocabulary the node names
        if t.get(k) and not data.get(k) and (k == "vocabulary" or data.get("vocabulary") == t.get("vocabulary")):
            data[k] = t[k]
    return node


def _kept(attrs: Any) -> Dict[str, Any]:
    """What a relation already carries that is not of the term (who wrote it)."""
    return {k: v for k, v in (attrs or {}).items()
            if k not in ("match", "lang", "vocabulary", "version", "removed")}


def add_term(graph: Any, node: Any, term: Mapping[str, Any], *,
             match: Optional[str] = None, more: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """One more term for the value of ``node``, with the degree of the
    correspondence (``match``, or the term's own). The value does not change.
    ``more``: what else to keep on the edge. → the term as it reads now."""
    t, value, nid = _normal(term), _fields(node)[2], _node_id(node)
    concept = ensure_concept(graph, term, value=value)
    attrs: Dict[str, Any] = dict(more or {})
    if match or t.get("match"):
        attrs["match"] = _match(match or t["match"])
    for k in ("vocabulary", "version"):       # only what the concept's node says otherwise
        if t.get(k) and _concept_data(concept).get(k) != t[k]:
            attrs[k] = t[k]
    said = _said(value, attrs, concept)
    if t["lang"] and said["lang"] != t["lang"] and t["label"] in ("", str(value or "").strip()):
        attrs["lang"] = t["lang"]             # the word is in a language of its own
    iri = _node_id(concept)
    eid = f"{nid}__{TERM_EDGE}__{iri}"
    if isinstance(graph, Mapping):
        edges = graph.setdefault("edges", [])
        edge = next((e for e in edges if (e.get("source"), e.get("edge_type"), e.get("target"))
                     == (nid, TERM_EDGE, iri)), None)
        if edge is None:
            edge = {"id": eid, "edge_type": TERM_EDGE, "source": nid, "target": iri}
            edges.append(edge)
        attrs = {**_kept(edge.pop("attributes", None)), **attrs}
        if attrs:
            edge["attributes"] = attrs
    else:
        edge = next((e for e in _edges(graph, nid)
                     if e.edge_target == iri), None) or graph.add_edge(eid, nid, iri, TERM_EDGE)
        edge.attributes = attrs = {**_kept(edge.attributes), **attrs}
    return _said(value, attrs, concept)


def set_term(node: Any, term: Mapping[str, Any], *, write_value: bool = True,
             graph: Any = None) -> Dict[str, Any]:
    """Write the double value on a property (object or em.json dict): ``node``
    ``crm:P2_has_type`` the node of the term, in place of the term it had, and,
    unless ``write_value`` is False, the label as the value (and its mirror).
    Returns the term written.

    ``graph`` is where the node is. Without it there is no place for a relation:
    the term is written nested, as an older file has it, and becomes a relation
    when the graph is converted (:func:`convert`)."""
    t = make_term(term["concept"], term.get("label", ""), term.get("lang", ""),
                  term.get("vocabulary"), term.get("version"))
    if term.get("match"):
        t["match"] = _match(term["match"])
    if write_value and t["label"]:
        if isinstance(node, dict):
            data = node.setdefault("data", {})
            # as PropertyNode: a description that says something of its own stays
            old, said = str(data.get("value") or ""), str(node.get("description") or "")
            data["value"] = t["label"]
            if not said or not old or said == old:
                node["description"] = t["label"]
        else:
            node.value = t["label"]          # PropertyNode mirrors the description
    if graph is not None:
        clear_term(node, graph, but=t["concept"])
        return add_term(graph, node, t)
    data = node.setdefault("data", {}) if isinstance(node, dict) else getattr(node, "data", None)
    if not isinstance(data, dict):
        data = {}
        setattr(node, "data", data)
    data[TERM_KEY] = t
    return t


def clear_term(node: Any, graph: Any = None, *, but: Optional[str] = None) -> bool:
    """Take the terms off (the value stays as text), and the node of a concept no
    value uses any more. ``but``: the IRI to leave. True if there was one."""
    data = node.get("data") if isinstance(node, Mapping) else getattr(node, "data", None)
    had = isinstance(data, dict) and data.pop(TERM_KEY, None) is not None
    if graph is None:
        return had
    mine = {t["concept"] for t in terms_of(node, graph)} - {but}
    _unlink(graph, node, mine)
    return had or bool(mine)


def _unlink(graph: Any, node: Any, mine: Iterable[str]) -> None:
    """Take out the relations of a value to these terms, and the concepts left alone."""
    nid, mine = _node_id(node), set(mine)
    if not mine:
        return
    if isinstance(graph, Mapping):
        graph["edges"] = [e for e in graph.get("edges") or [] if not (
            e.get("source") == nid and e.get("edge_type") == TERM_EDGE and e.get("target") in mine)]
    else:
        graph.remove_edges([e.edge_id for e in _edges(graph, nid) if e.edge_target in mine])
    drop_unused_concepts(graph, mine)


def drop_unused_concepts(graph: Any, among: Optional[Iterable[str]] = None) -> List[str]:
    """Take out the nodes of the terms no relation touches: a graph holds the
    terms it uses. ``among`` limits it to these. → their ids."""
    only = None if among is None else set(among)
    if only is not None and not only:
        return []
    if isinstance(graph, Mapping):
        used = {x for e in graph.get("edges") or [] for x in (e.get("source"), e.get("target"))}
    else:
        used = {x for e in graph.edges for x in (e.edge_source, e.edge_target)}
    gone = {_node_id(n) for n in _nodes(graph) if is_concept(n)} - used
    gone = gone if only is None else gone & only
    if gone:
        left = [n for n in _nodes(graph) if _node_id(n) not in gone]
        if isinstance(graph, Mapping):
            graph["nodes"] = left
        else:
            graph.nodes = left
    return sorted(gone)


def convertible(node: Any, graph: Any = None) -> bool:
    """Whether the nested term of a property can be a relation: its code is an IRI.
    A word is not a concept and a label without a code stays where it is."""
    data = node.get("data") if isinstance(node, Mapping) else getattr(node, "data", None)
    t = _normal(data.get(TERM_KEY)) if isinstance(data, Mapping) else None
    if t is None or not is_iri(t["concept"]):
        return False
    there = _find(graph, t["concept"]) if graph is not None else None
    return there is None or is_concept(there)


def convert(graph: Any, node: Any) -> bool:
    """The term an older file nests in ``data.concept`` becomes the relation, in
    place. A reading wrote a bare IRI with ``vocabulary`` (``{scheme, version}``)
    and ``label`` beside it: the vocabulary goes to the concept, the label stays
    the reading's too. Nothing is lost: a key nobody knows goes on the edge.
    A term already there, with no degree, is what the value had before a tool that
    writes the older form changed it: this one takes its place. A term with a
    degree is a correspondence, and stays beside it."""
    if not convertible(node, graph):
        return False
    data = node["data"] if isinstance(node, Mapping) else node.data
    raw = data.pop(TERM_KEY)
    term = _normal(raw)
    if isinstance(raw, Mapping):
        more = {k: v for k, v in raw.items() if v not in (None, "", [], {})
                and k not in ("concept", "label", "lang", "vocabulary", "version", "match")}
    else:
        more, beside = {}, data.pop("vocabulary", None)
        term["label"] = str(data.get("label") or "").strip()
        if isinstance(beside, Mapping):
            term.update({k: str(beside[k]) for k in ("version",) if beside.get(k)})
            term["vocabulary"] = str(beside.get("scheme") or "")
        elif beside:
            term["vocabulary"] = str(beside)
    for old in [t for t in terms_of(node, graph) if not t.get("match")] if not term.get("match") else ():
        if old["concept"] != term["concept"]:
            _unlink(graph, node, {old["concept"]})
    add_term(graph, node, term, more=more)
    return True


def value_label(node: Any, lang: Optional[str] = None, *,
                embedded: Optional[Mapping[str, Any]] = None,
                graph: Any = None) -> Dict[str, Any]:
    """What to SHOW for a node's value in ``lang``.

    The label in ``lang`` from the INSTALLED vocabulary — the version the
    value was saved with first — (or from the copy of its terms in the file,
    ``embedded`` = the document's ``vocabularies`` section); else, when that
    vocabulary has no label in ``lang``, the label in ``lang`` of a concept an
    installed alignment VERIFIED as matching (``from: alignment``, with
    ``via``: AAT «limestone» shown «calcare» through the ICCD); else its label
    in the language the value was written in; else the label saved with the
    value; and when the vocabulary is neither installed nor copied, the sign
    ``missing_vocabulary``. A value only text is shown as it is.

    Returns ``{text, lang, from, concept, missing_vocabulary, vocabulary,
    attribution}`` — ``from`` one of ``vocabulary`` / ``alignment`` /
    ``stored`` / ``text``. ``graph``: where the node is (:func:`term_of`).
    """
    _, _, value, _ = _fields(node)
    term = term_of(node, graph)
    if not term:
        text = "" if value is None or isinstance(value, (dict, list)) else str(value)
        return {"text": text, "lang": None, "from": FROM_TEXT, "concept": None,
                "missing_vocabulary": False, "vocabulary": None, "attribution": None}
    stored = term["label"] or ("" if value is None else str(value)) or term["concept"]
    found = _pk.concept_of(term["concept"], term.get("vocabulary"), term.get("version"))
    vocab, attribution, concept = term.get("vocabulary"), None, None
    if found:
        summary, concept = found
        vocab, attribution = summary["id"], summary.get("attribution")
    elif embedded:
        concept = embedded_concept(embedded, term["concept"])
        if concept is not None and vocab:
            attribution = ((embedded.get("used") or {}).get(vocab) or {}).get("attribution")
    if concept is not None:
        hit = _pk.label_in(concept, lang) if lang else None
        if hit is None and lang:
            via = _al.aligned_label(term["concept"], lang)
            if via is not None:
                return {"text": via["text"], "lang": via["lang"], "from": FROM_ALIGNMENT,
                        "concept": term["concept"], "missing_vocabulary": False,
                        "vocabulary": vocab, "attribution": attribution,
                        "via": {k: via[k] for k in ("concept", "vocabulary", "match", "attribution")}}
        if hit is None and term.get("lang"):
            hit = _pk.label_in(concept, term["lang"])
        if hit is not None:
            return {"text": hit[0], "lang": hit[1], "from": FROM_VOCABULARY,
                    "concept": term["concept"], "missing_vocabulary": False,
                    "vocabulary": vocab, "attribution": attribution}
        return {"text": stored, "lang": term.get("lang") or None, "from": FROM_STORED,
                "concept": term["concept"], "missing_vocabulary": False,
                "vocabulary": vocab, "attribution": attribution}
    return {"text": stored, "lang": term.get("lang") or None, "from": FROM_STORED,
            "concept": term["concept"], "missing_vocabulary": True,
            "vocabulary": vocab, "attribution": None}


# ── warnings ────────────────────────────────────────────────────────────────

def _nodes(graph_or_section: Any) -> Iterable[Any]:
    if isinstance(graph_or_section, Mapping):
        return graph_or_section.get("nodes") or []
    return getattr(graph_or_section, "nodes", []) or []


def _node_id(node: Any) -> Optional[str]:
    if isinstance(node, Mapping):
        return node.get("id") or node.get("node_id")
    return getattr(node, "node_id", None)


def vocabulary_warnings(graph_or_section: Any, *,
                        installed: Optional[Iterable[str]] = None,
                        overlay: Any = None) -> List[Dict[str, Any]]:
    """The subcategory ``vocabulary`` of a graph's warnings, as records
    ``{kind, category, node_id, message, field, value, quale, vocabulary?}``:

    * ``uncontrolled_value`` — a field that takes its values from a vocabulary
      holds only text;
    * ``missing_vocabulary`` — a value carries a term whose vocabulary is not
      installed on this machine (its saved label is still shown).

    ``installed`` names the vocabularies present (default: this machine's);
    ``overlay`` (MICRO-PL03) the active community packages, whose controlled
    qualia count as controlled fields."""
    have = set(installed) if installed is not None else {
        s["id"] for s in _pk.vocab_installed() if s.get("status") == _pk.STATUS_READY}
    out: List[Dict[str, Any]] = []
    terms = TermIndex(graph_or_section)
    for node in _nodes(graph_or_section):
        kind, name, value, _ = _fields(node)
        if kind != "property":
            continue
        quale = controlled_quale(name, overlay)
        term = term_of(node, terms)
        text = "" if value is None or isinstance(value, (dict, list)) else str(value).strip()
        if term:
            vocab = term.get("vocabulary")
            if vocab and vocab not in have:
                out.append({"kind": KIND_MISSING_VOCABULARY, "category": WARNING_CATEGORY,
                            "node_id": _node_id(node), "field": "value", "value": text,
                            "quale": quale_of(name), "vocabulary": vocab,
                            "message": (f"'{name}' = '{term.get('label') or text}': its vocabulary "
                                        f"{vocab} {term.get('version') or ''}".rstrip()
                                        + " is not installed here — the saved label is shown.")})
            continue
        if quale is None or not text:
            continue
        out.append({"kind": KIND_UNCONTROLLED, "category": WARNING_CATEGORY,
                    "node_id": _node_id(node), "field": "value", "value": text,
                    "quale": quale_of(name),
                    "message": (f"'{name}' = '{text}' is not controlled: the field takes its "
                                f"values from a vocabulary ({quale.get('vocabulary_source')}) "
                                f"and this is text only.")})
    return out


# ── the guided link ─────────────────────────────────────────────────────────

def same_text(graph_or_section: Any, node: Any) -> List[Any]:
    """The nodes whose value is the SAME TEXT as ``node``'s, on a field with
    the same quale, still without a term — what «all the nodes with this text»
    would touch (the node itself included)."""
    _, name, value, _ = _fields(node)
    q = quale_of(name)
    key = str(value or "").strip().lower()
    out, terms = [], TermIndex(graph_or_section)
    for n in _nodes(graph_or_section):
        k, nm, v, _ = _fields(n)
        if k != "property" or quale_of(nm) != q or term_of(n, terms):
            continue
        if str(v or "").strip().lower() == key:
            out.append(n)
    return out


def candidates(node: Any, *, lang: Optional[str] = None, limit: int = 12) -> List[Dict[str, Any]]:
    """What the installed vocabularies propose for a node's text — exact
    before close, never an identity: a person chooses or refuses."""
    _, name, value, _ = _fields(node)
    if value is None or isinstance(value, (dict, list)):
        return []
    q = quale_of(name)
    found = _pk.search(str(value), lang=lang, serves=q, limit=limit)
    if not found:
        found = _pk.search(str(value), lang=lang, limit=limit)
    return found


def link(graph_or_section: Any, node: Any, candidate: Mapping[str, Any], *,
         all_same_text: bool = False, keep_text: bool = True,
         text_lang: Optional[str] = None) -> List[str]:
    """Link a value — or every value with the same text — to the term a person
    chose. With ``keep_text`` the word stays theirs (``text_lang`` its language,
    on the edge) and the code gives the identity; else the candidate's label
    becomes the value. The label saved on the concept is the candidate's, when it
    has one: the word of a person is not a label of the vocabulary. Returns the
    ids of the nodes touched."""
    targets = same_text(graph_or_section, node) if all_same_text else [node]
    if not any(t is node for t in targets):
        targets.insert(0, node)
    term = {"concept": candidate.get("uri") or candidate.get("concept"),
            "label": candidate.get("label") or "", "lang": candidate.get("lang") or "",
            "vocabulary": candidate.get("vocabulary"), "version": candidate.get("version")}
    touched = []
    for n in targets:
        v = _fields(n)[2]
        own = keep_text and v not in (None, "")
        set_term(n, term, write_value=not own, graph=graph_or_section)
        lang = str(text_lang or ("" if term["label"] else term["lang"])).strip().lower()
        if own and lang:
            add_term(graph_or_section, n, term, more={"lang": lang})
        touched.append(_node_id(n))
    return touched


# ── the declaration in the em.json ──────────────────────────────────────────

def used_terms(sections: Iterable[Any]) -> Dict[str, Dict[str, Any]]:
    """``{vocabulary: {"versions": [...], "concepts": [uri, …]}}`` of every
    term on the nodes of these graphs (objects or em.json sections)."""
    out: Dict[str, Dict[str, Any]] = {}
    for g in sections:
        index = TermIndex(g)
        for n in _nodes(g):
            for t in terms_of(n, index):
                if not t.get("vocabulary"):
                    continue
                slot = out.setdefault(t["vocabulary"], {"versions": set(), "concepts": set()})
                if t.get("version"):
                    slot["versions"].add(t["version"])
                slot["concepts"].add(t["concept"])
    return {k: {"versions": sorted(v["versions"]), "concepts": sorted(v["concepts"])}
            for k, v in sorted(out.items())}


def read_section(doc: Mapping[str, Any]) -> Dict[str, Any]:
    """The ``vocabularies`` section of a document, normalised (``{}`` if none)."""
    raw = doc.get(VOCABULARIES_KEY) if isinstance(doc, Mapping) else None
    if not isinstance(raw, Mapping):
        return {}
    used = raw.get("used") if isinstance(raw.get("used"), Mapping) else {}
    out: Dict[str, Any] = {"used": {k: dict(v) for k, v in used.items() if isinstance(v, Mapping)}}
    if raw.get("embed"):
        out["embed"] = True
    return out


def unread_section(doc: Mapping[str, Any], used: Iterable[str]) -> Dict[str, Any]:
    """What the ``vocabularies`` of a file declares and :func:`declare` would not
    write again (MICRO-EXT1): the unknown keys, and a vocabulary no term we can
    read uses — an extension's, whose values only the extension recognises.
    ``used`` = the ids :func:`used_terms` finds in the same file."""
    raw = doc.get(VOCABULARIES_KEY) if isinstance(doc, Mapping) else None
    if not isinstance(raw, Mapping):
        return {}
    out = {k: copy.deepcopy(v) for k, v in raw.items() if k not in ("used", "embed")}
    declared = raw.get("used") if isinstance(raw.get("used"), Mapping) else {}
    used = set(used)
    rest: Dict[str, Any] = {}
    for vid, entry in declared.items():
        if vid not in used or not isinstance(entry, Mapping):
            rest[vid] = copy.deepcopy(entry)
            continue
        extra = {k: copy.deepcopy(v) for k, v in entry.items()
                 if k not in _DECLARED_KEYS and k not in _COMPUTED_KEYS}
        if extra:
            rest[vid] = extra
    if rest:
        out["used"] = rest
    return out


def with_unread(section: Mapping[str, Any], unread: Mapping[str, Any]) -> Dict[str, Any]:
    """The section to write, with what :func:`unread_section` held. What we
    compute wins; nothing is added when there is nothing to put back."""
    if not unread:
        return dict(section)
    out = {**{k: v for k, v in unread.items() if k != "used"}, **section}
    used = {vid: dict(e) if isinstance(e, Mapping) else e
            for vid, e in (section.get("used") or {}).items()}
    for vid, extra in (unread.get("used") or {}).items():
        mine = used.get(vid)
        used[vid] = ({**extra, **mine} if isinstance(mine, dict) and isinstance(extra, Mapping)
                     else mine if vid in used else copy.deepcopy(extra))
    if used:
        out["used"] = used
    return out


_COMPUTED_KEYS = ("versions_used", "concepts_used", "terms", "embedded", "not_embedded_because")
_DECLARED_KEYS = ("version", "snapshot_date", "title", "license", "license_url", "tier",
                  "attribution", "scheme", "homepage")


def declare(sections: Iterable[Any], previous: Optional[Mapping[str, Any]] = None, *,
            embed: Optional[bool] = None) -> Dict[str, Any]:
    """The ``vocabularies`` section for these graphs, like the fonts a document
    declares: for each vocabulary its values use, the version(s) of the terms,
    and — from this machine's installation, else from the previous
    declaration — its title, licence, tier and attribution.

    ``embed`` (default: what ``previous`` said; off when nothing did) copies
    the USED terms with all their languages into ``used.<id>.terms`` — only
    for a vocabulary whose tier lets it travel (A, B), and only when its index
    is here, or the copy is already in ``previous``. A vocabulary that may not
    travel is declared and never copied (``embedded: false`` with the reason).

    Returns ``{}`` when no value has a term: nothing is written."""
    sections = list(sections)
    prev = read_section(previous or {}) if previous and VOCABULARIES_KEY in previous else (
        dict(previous) if previous else {})
    prev_used = prev.get("used") or {}
    if embed is None:
        embed = bool(prev.get("embed"))
    used = used_terms(sections)
    if not used:
        return {}
    installed = {s["id"]: s for s in _pk.vocab_installed()}
    out_used: Dict[str, Any] = {}
    for vid, info in used.items():
        entry: Dict[str, Any] = {}
        before = prev_used.get(vid) or {}
        src = installed.get(vid) or {}
        for k in _DECLARED_KEYS:
            v = src.get(k) if src.get(k) not in (None, "", {}, []) else before.get(k)
            if v not in (None, "", {}, []):
                entry[k] = v
        entry["versions_used"] = info["versions"]
        entry["concepts_used"] = len(info["concepts"])
        if embed:
            tier = entry.get("tier")
            if tier in (_pk.TIER_OPEN, _pk.TIER_SHARE_ALIKE):
                idx = _pk.vocab_index(vid) if src.get("status") == _pk.STATUS_READY else None
                old = before.get("terms") if isinstance(before.get("terms"), Mapping) else {}
                terms = {}
                for uri in info["concepts"]:
                    c = (idx or {}).get("concepts", {}).get(uri) or old.get(uri)
                    if c:
                        terms[uri] = {k: c[k] for k in ("pref", "alt", "broader") if c.get(k)}
                entry["terms"] = terms
            else:
                entry["embedded"] = False
                entry["not_embedded_because"] = (f"tier {tier or 'unknown'}: the licence does not "
                                                 f"let its terms travel in a file")
        out_used[vid] = entry
    out: Dict[str, Any] = {"used": out_used}
    if embed:
        out["embed"] = True
    return out


def embedded_concept(section: Mapping[str, Any], uri: str) -> Optional[Dict[str, Any]]:
    """A term copied into the file, when the vocabulary is not installed."""
    for entry in (section.get("used") or {}).values():
        c = (entry.get("terms") or {}).get(uri) if isinstance(entry, Mapping) else None
        if c:
            return c
    return None


__all__ = [
    "TERM_KEY", "VOCABULARIES_KEY", "KIND_UNCONTROLLED", "KIND_MISSING_VOCABULARY",
    "WARNING_CATEGORY", "VOCABULARY_WARNING_KINDS", "FROM_VOCABULARY", "FROM_STORED", "FROM_TEXT",
    "FROM_ALIGNMENT",
    "quale_of", "expected_for", "expected_qualia", "check_expected_for", "controlled_quale", "is_controlled", "make_term", "term_of", "set_term",
    "TERM_EDGE", "TERM_CLASS", "MATCHES", "TermIndex", "add_term", "clear_term", "concept_labels", "convert",
    "convertible", "drop_unused_concepts", "ensure_concept", "is_concept", "nested_term", "terms_of", "value_label", "vocabulary_warnings", "same_text", "candidates", "link",
    "used_terms", "read_section", "declare", "embedded_concept",
]
