"""The literature of a work and of a study — MICRO-PT46 (12 Dec 2026).

E.D., design table of the Study setup desk (brain ``sistema/handoff/
2026-12-12-tavolo-scrivania-study-setup-dati``, ~10:30 and ~10:45): the
bibliography «si aggancia sia allo studio sia al work»; a work inherits the
literature of the works that contain it (the temple the town's, the town the
province's), which gives the CASCADING, TAXONOMIC views of an annotated
bibliography («la Dacia con dentro i works, fino al tempio»).

What the datamodel says (nothing new in a node's data):

* an ENTRY is the :class:`~s3dgraphy.nodes.document_node.DocumentNode` that
  exists (crm:E31), typed ``publication`` in the vocabulary of the document
  types (``data.document_type`` ``bibliographic_documentation``,
  ``data.document_subtype`` ``publication``; em_document_types 2.3, Getty AAT
  300111999, crm:P2_has_type in RDF). Its citation is its NAME, its DOI or URL
  its ``url``, as for every document;
* the BOND is the edge ``is_referred_to_by`` (connections 1.6.70, CIDOC P67i
  *is referred to by*, reverse ``refers_to``) from a work
  (``FunctionalUnitNodeGroup``) or a study (``StudyNode``) to the document —
  the LITERATURE, distinct from the chain of the paradata (property →
  extractor → document), which stays the PROOF of a statement;
* the ANNOTATION — why that text matters for that work — is on the edge
  (``attributes.annotation``), never on the document;
* what a study PRODUCED (its publications, its datasets — typed ``dataset``
  since em_document_types 2.4, MICRO-PT50) is its HDT-O HP25
  *has created* (``study_produced_proposition_set``, which admits a document
  since connections 1.6.70), kept apart from what it cites.

The inheritance is COMPUTED, never copied: nothing here writes an edge on the
inner work for the literature of its container (unlike
:func:`s3dgraphy.ownership.inherit_property`, which declares an inheritance
with an edge, a different act). The containers are read with
:func:`s3dgraphy.functional_units.parents` (``is_in_functional_unit``), the
nested works with :func:`~s3dgraphy.functional_units.children`, as the slice
of an HDT does (:func:`s3dgraphy.heritage.hdt_slice`, which carries the work's
own literature and the inherited one as its context).

A Zotero key is NOT here (E.D.: «Zotero è un passo successivo»): see the
report of MICRO-PT46 for where it would go.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set

from . import functional_units as _fu

#: the bond of the literature (connections 1.6.70) and its reverse spelling
REFERRED = "is_referred_to_by"
REFERS = "refers_to"
#: HDT-O HP25 has created — what a study produced
PRODUCED = "study_produced_proposition_set"
PRODUCED_REVERSE = "was_created_by_study"
#: the type of an entry in em_document_types.json (2.3)
PUBLICATION_TYPE = "bibliographic_documentation"
PUBLICATION_SUBTYPE = "publication"
#: MICRO-PT50 · the dataset a study produces (em_document_types 2.4, DCMI Type
#: Dataset): an entry too, named by its citation
DATASET_SUBTYPE = "dataset"
#: the subtypes that make a document an ENTRY (named by its citation)
ENTRY_SUBTYPES = (PUBLICATION_SUBTYPE, DATASET_SUBTYPE)


# ── what a node is ───────────────────────────────────────────────────────────

def _node(graph: Any, nid: Optional[str]) -> Any:
    return graph.find_node_by_id(nid) if nid else None


def _name(graph: Any, nid: str) -> str:
    n = _node(graph, nid)
    return str(getattr(n, "name", "") or nid)


def _is_document(node: Any) -> bool:
    return getattr(node, "node_type", None) == "document"


def _is_study(node: Any) -> bool:
    from .nodes.study_node import StudyNode  # noqa: PLC0415
    return isinstance(node, StudyNode)


def is_publication(node: Any) -> bool:
    """A document typed ``publication`` (em_document_types 2.3)."""
    d = getattr(node, "data", None) or {}
    return _is_document(node) and d.get("document_subtype") == PUBLICATION_SUBTYPE


def is_dataset(node: Any) -> bool:
    """A document typed ``dataset`` (em_document_types 2.4, MICRO-PT50)."""
    d = getattr(node, "data", None) or {}
    return _is_document(node) and d.get("document_subtype") == DATASET_SUBTYPE


def is_entry(node: Any) -> bool:
    """An ENTRY of a bibliography: a document typed ``publication`` or
    ``dataset``, named by its citation (not in the D.nn series)."""
    d = getattr(node, "data", None) or {}
    return _is_document(node) and d.get("document_subtype") in ENTRY_SUBTYPES


def _can_cite(node: Any) -> bool:
    return _fu.is_functional_unit(node) or _is_study(node)


# ── the edges, in either spelling ────────────────────────────────────────────

def _bonds(graph: Any, node_id: str) -> List[Any]:
    """The literature edges of ``node_id`` in either spelling, in edge order:
    ``node —is_referred_to_by→ doc`` or ``doc —refers_to→ node``."""
    out = []
    for e in graph.edges:
        if e.edge_type == REFERRED and e.edge_source == node_id:
            out.append(e)
        elif e.edge_type == REFERS and e.edge_target == node_id:
            out.append(e)
    return out


def _doc_of(edge: Any) -> str:
    return edge.edge_target if edge.edge_type == REFERRED else edge.edge_source


def _entry(graph: Any, node_id: str, edge: Any) -> Dict[str, Any]:
    did = _doc_of(edge)
    d = _node(graph, did)
    ann = (getattr(edge, "attributes", None) or {}).get("annotation")
    return {"document": did, "name": _name(graph, did),
            "url": str(getattr(d, "url", "") or "") or None,
            "publication": is_publication(d), "dataset": is_dataset(d),
            "annotation": ann if isinstance(ann, str) and ann.strip() else None,
            "of": node_id, "edge": edge.edge_id}


# ── write ────────────────────────────────────────────────────────────────────

def add_publication(graph: Any, citation: str, *, url: Optional[str] = None,
                    description: str = "", date: Any = None,
                    author_id: Optional[str] = None,
                    node_id: Optional[str] = None) -> str:
    """A new ENTRY of a bibliography: a DocumentNode named by its
    ``citation``, typed ``publication`` (``data.document_type`` /
    ``data.document_subtype``, the fields the datamodel already types a
    document with), its DOI or URL as its ``url``, ``date`` its
    ``absolute_time_start`` and ``author_id`` its ``has_author``, through
    :func:`s3dgraphy.resources.alternatives.new_document` (the one door of a
    new document). → the document's id."""
    return _add_entry(graph, citation, PUBLICATION_SUBTYPE, url=url, description=description,
                      date=date, author_id=author_id, node_id=node_id)


def add_dataset(graph: Any, citation: str, *, url: Optional[str] = None,
                description: str = "", date: Any = None,
                author_id: Optional[str] = None,
                node_id: Optional[str] = None) -> str:
    """A new DATASET (MICRO-PT50): as :func:`add_publication`, typed
    ``dataset`` (em_document_types 2.4, DCMI Type Dataset in RDF). What a
    study produced is then bonded with :func:`add_study_product` (HP25).
    → the document's id."""
    return _add_entry(graph, citation, DATASET_SUBTYPE, url=url, description=description,
                      date=date, author_id=author_id, node_id=node_id)


def _add_entry(graph: Any, citation: str, subtype: str, *, url: Optional[str],
               description: str, date: Any, author_id: Optional[str],
               node_id: Optional[str]) -> str:
    from .resources.alternatives import new_document  # noqa: PLC0415
    cit = str(citation or "").strip()
    if not cit:
        raise ValueError(f"a {subtype} needs its citation")
    did = new_document(graph, cit, description=description, date=date,
                       author_id=author_id, node_id=node_id)
    doc = _node(graph, did)
    doc.data["document_type"] = PUBLICATION_TYPE
    doc.data["document_subtype"] = subtype
    if url:
        doc.url = str(url).strip()
    return did


def cite(graph: Any, node_id: str, document_id: str, *,
         annotation: Optional[str] = None, edge_id: Optional[str] = None) -> Any:
    """Put ``document_id`` in the LITERATURE of a work or a study
    (``node —is_referred_to_by→ document``), with its ``annotation`` on the
    edge. Idempotent: an existing bond (either spelling) is returned, its
    annotation replaced when one is given. Raises ``KeyError`` for an unknown
    id, ``ValueError`` for a node that is neither a work nor a study or a
    target that is not a document."""
    n, d = _node(graph, node_id), _node(graph, document_id)
    if n is None or d is None:
        raise KeyError(f"no node {node_id if n is None else document_id!r} in the graph")
    if not _can_cite(n):
        raise ValueError(f"{node_id!r} is neither a work nor a study: it has no literature")
    if not _is_document(d):
        raise ValueError(f"{document_id!r} is not a document")
    for e in _bonds(graph, node_id):
        if _doc_of(e) == document_id:
            if annotation is not None:
                _set_annotation(e, annotation)
            return e
    e = graph.add_edge(edge_id or f"{node_id}_{REFERRED}_{document_id}", node_id,
                       document_id, REFERRED)
    if e.edge_type != REFERRED:   # the datamodel refused it (add_edge degraded it)
        graph.remove_edge(e.edge_id)
        raise ValueError(f"{REFERRED} refused between {node_id!r} and {document_id!r}")
    if annotation is not None:
        _set_annotation(e, annotation)
    return e


def _set_annotation(edge: Any, annotation: str) -> None:
    text = str(annotation or "").strip()
    if text:
        edge.attributes["annotation"] = text
    else:
        edge.attributes.pop("annotation", None)


def uncite(graph: Any, node_id: str, document_id: str) -> bool:
    """Remove the bond (either spelling); the document stays. True when one was there."""
    gone = False
    for e in _bonds(graph, node_id):
        if _doc_of(e) == document_id:
            graph.remove_edge(e.edge_id)
            gone = True
    return gone


def add_study_product(graph: Any, study_id: str, document_id: str, *,
                      edge_id: Optional[str] = None) -> Any:
    """What a study PRODUCED (HDT-O HP25 *has created*): ``study
    —study_produced_proposition_set→ document``. Idempotent."""
    st, d = _node(graph, study_id), _node(graph, document_id)
    if not _is_study(st):
        raise ValueError(f"{study_id!r} is not a study")
    if not _is_document(d):
        raise ValueError(f"{document_id!r} is not a document")
    for e in graph.edges:
        if (e.edge_type == PRODUCED and e.edge_source == study_id and e.edge_target == document_id) or \
           (e.edge_type == PRODUCED_REVERSE and e.edge_source == document_id and e.edge_target == study_id):
            return e
    e = graph.add_edge(edge_id or f"{study_id}_{PRODUCED}_{document_id}", study_id,
                       document_id, PRODUCED)
    if e.edge_type != PRODUCED:
        graph.remove_edge(e.edge_id)
        raise ValueError(f"{PRODUCED} refused between {study_id!r} and {document_id!r}")
    return e


# ── read ─────────────────────────────────────────────────────────────────────

def bibliography(graph: Any, node_id: str) -> List[Dict[str, Any]]:
    """The OWN literature of a work or a study, in edge order: ``[{document,
    name, url, publication, annotation, of, edge}]`` — ``annotation`` the
    note on the edge (None when cited without one), ``of`` = ``node_id``."""
    out: List[Dict[str, Any]] = []
    seen: Set[str] = set()
    for e in _bonds(graph, node_id):
        did = _doc_of(e)
        if did in seen or _node(graph, did) is None:
            continue
        seen.add(did)
        out.append(_entry(graph, node_id, e))
    return out


def ancestors(graph: Any, work_id: str) -> List[Dict[str, Any]]:
    """The works that contain ``work_id``, climbing (``is_in_functional_unit``),
    the nearest first (breadth first): ``[{id, name, scale, depth, path}]`` —
    ``path`` from the work to the ancestor, both included. A work in two
    containers climbs both; a cycle is not followed twice."""
    out: List[Dict[str, Any]] = []
    seen = {work_id}
    todo = [[work_id]]
    while todo:
        path = todo.pop(0)
        for p in _fu.parents(graph, path[-1]):
            if p in seen:
                continue
            seen.add(p)
            np = path + [p]
            out.append({"id": p, "name": _name(graph, p), "scale": _fu.scale_of(_node(graph, p)),
                        "depth": len(np) - 1, "path": np})
            todo.append(np)
    return out


def inherited_bibliography(graph: Any, work_id: str) -> List[Dict[str, Any]]:
    """The literature a work INHERITS from the works that contain it — the
    temple from the town, the town from the province — the nearest container
    first: each entry of :func:`bibliography` of an ancestor, plus ``from``
    (the ancestor), ``from_name``, ``depth`` (1 = the direct container) and
    ``path`` (the work … the ancestor). ``also_own`` True when the work cites
    the same document itself (the two annotations then say different things:
    both are kept, that is the annotated bibliography). Computed, never
    written. Raises ``KeyError`` for an id that is not a work."""
    if not _fu.is_functional_unit(_node(graph, work_id)):
        raise KeyError(f"{work_id!r} is not a work (FunctionalUnitNodeGroup)")
    own = {b["document"] for b in bibliography(graph, work_id)}
    out: List[Dict[str, Any]] = []
    for a in ancestors(graph, work_id):
        for b in bibliography(graph, a["id"]):
            out.append({**b, "from": a["id"], "from_name": a["name"], "depth": a["depth"],
                        "path": a["path"], "also_own": b["document"] in own})
    return out


def bibliography_tree(graph: Any, root_work: str) -> Dict[str, Any]:
    """The CASCADING view of an annotated bibliography (E.D.: «la Dacia con
    dentro i works, fino al tempio»): ``{id, name, scale, entries, children,
    total}`` — ``entries`` the work's own literature (:func:`bibliography`),
    ``children`` the same for each work nested in it (``is_in_functional_unit``,
    recursively, in edge order), ``total`` the number of entries of the
    subtree (a document cited on two works counts twice: two annotations). A
    work met twice (two containers in the subtree) is expanded the first time
    and answered ``{…, repeated: True}`` after; a cycle is not followed.
    Raises ``KeyError`` for an id that is not a work."""
    if not _fu.is_functional_unit(_node(graph, root_work)):
        raise KeyError(f"{root_work!r} is not a work (FunctionalUnitNodeGroup)")
    expanded: Set[str] = set()

    def walk(wid: str, path: frozenset) -> Dict[str, Any]:
        node = {"id": wid, "name": _name(graph, wid), "scale": _fu.scale_of(_node(graph, wid))}
        if wid in expanded:
            return {**node, "entries": [], "children": [], "total": 0, "repeated": True}
        expanded.add(wid)
        entries = bibliography(graph, wid)
        kids = [walk(c, path | {c}) for c in _fu.children(graph, wid) if c not in path]
        return {**node, "entries": entries, "children": kids,
                "total": len(entries) + sum(k["total"] for k in kids)}

    return walk(root_work, frozenset({root_work}))


def study_bibliography(graph: Any, study_id: Optional[str] = None) -> Dict[str, Any]:
    """The two lists of a study, kept apart: ``cited`` — its literature
    (:func:`bibliography` of the study); ``produced`` — the documents it
    created (HP25: ``[{document, name, url, publication, edge}]``); ``graphs``
    — the proposition sets it created (HP25 to a GraphNode). ``study`` the
    study's id (the one marked ``hdto_role = study``, else the first
    StudyNode, as :func:`s3dgraphy.heritage.study_objects`); all empty when
    the graph has none."""
    from .heritage import _study  # noqa: PLC0415 — the one rule for «the study»
    st = _study(graph, study_id)
    if st is None:
        return {"study": None, "cited": [], "produced": [], "graphs": []}
    sid = st.node_id
    produced: List[Dict[str, Any]] = []
    graphs: List[str] = []
    for e in graph.edges:
        if e.edge_type == PRODUCED and e.edge_source == sid:
            tid = e.edge_target
        elif e.edge_type == PRODUCED_REVERSE and e.edge_target == sid:
            tid = e.edge_source
        else:
            continue
        t = _node(graph, tid)
        if _is_document(t):
            if all(p["document"] != tid for p in produced):
                produced.append({"document": tid, "name": _name(graph, tid),
                                 "url": str(getattr(t, "url", "") or "") or None,
                                 "publication": is_publication(t), "dataset": is_dataset(t),
                                 "edge": e.edge_id})
        elif t is not None and tid not in graphs:
            graphs.append(tid)
    return {"study": sid, "cited": bibliography(graph, sid), "produced": produced, "graphs": graphs}


def cited_by(graph: Any, document_id: str) -> List[Dict[str, Any]]:
    """The works and studies a document is literature on: ``[{id, name, kind:
    work|study, annotation, edge}]`` — the reverse reading (a publication's
    card)."""
    out: List[Dict[str, Any]] = []
    for e in graph.edges:
        if e.edge_type == REFERRED and e.edge_target == document_id:
            nid = e.edge_source
        elif e.edge_type == REFERS and e.edge_source == document_id:
            nid = e.edge_target
        else:
            continue
        n = _node(graph, nid)
        if n is None:
            continue
        ann = (getattr(e, "attributes", None) or {}).get("annotation")
        out.append({"id": nid, "name": _name(graph, nid),
                    "kind": "study" if _is_study(n) else "work",
                    "annotation": ann if isinstance(ann, str) and ann.strip() else None,
                    "edge": e.edge_id})
    return out
