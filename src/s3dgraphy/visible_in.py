"""THE UNITS VISIBLE IN A MODEL — MICRO-COL3 (E.D., 27 Dec 2026, 13:00).

«RM si lega solo alla sua epoca e l'US è visibile in un modello, microrilievo
incluso.» Two statements about one 3D model, independent of each other:

* **a representation model is the model of an EPOCH** —
  ``epoch ─has_representation_model→ RM``, always in that direction;
* **a stratigraphic unit is VISIBLE in a 3D model** (a microsurvey, tomorrow
  the survey of a whole excavation with a hundred units): the bond goes to
  the MODEL (the resource) or to the document that carries it, never to the
  RM. WHERE it is seen is said by the annotation (a region ``is_on_resource``
  the model → an extractor → a property of the unit).

A model can show units without being an RM, and be the RM of an epoch with no
unit annotated on it. This module is the ONE reading of «which units does
this model show» (and its inverse), uniting the four ways a graph says it,
each unit once, each with where it is known from (``via``):

``annotation``
    a region ``is_on_resource`` the model (or its RM, or its document) is
    read by an extractor (``extracted_from``) that a property of the unit
    rests on (``has_data_provenance``, directly or through a combiner that
    ``combines`` it) — the unit is seen THERE. ANY property counts, not the
    geometry only (see below);
``linked_resource``
    ``unit ─has_linked_resource→ model`` — the series as StratiField writes
    it (the shortcut a landing no longer writes);
``documentation``
    ``unit ─has_documentation→ document``, where the document carries the
    model (``has_linked_resource`` → the model, or ``has_representation_model``
    → an RM whose resource is the model) — the shape a landing writes;
``representation_model``
    ``unit ─has_representation_model→ RM`` of the model — the OLD form, read
    in older files and written by no tool since MICRO-COL3 (connections
    1.6.86, ``read_only_sources``).

**«Visible» includes the measure** (decision of E.D., 27 December 2026,
MICRO-COL4): a unit MEASURED on a model — a thickness, a height read on it —
is visible in that model, also when no areal of it was drawn there. The row's
``properties`` says which properties were read on the model, so whoever wants
only the units with a drawn geometry can filter.

Only stratigraphic units (:class:`StratigraphicNode`, finds included) are
units here: a document, an extractor, a shape or an RM link resources too.
A unit named by an edge and absent from the graph is not listed (said, never
invented). Removed edges and nodes (a tombstone) do not count. Read-only.

**A photograph is not a model** (MICRO-COL9, E.D., 28 December 2026): a unit
links its photographs with the same ``has_linked_resource``.
:func:`models_showing` names 3D models only, and :func:`is_model` says what one
is, once for every client.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

#: the ways, in the order they are reported
VIA = ("annotation", "linked_resource", "documentation", "representation_model")

#: the files a scene draws: a mesh, a point cloud, a tileset, a splat
_MODEL_FILE = re.compile(
    r"\.(glb|gltf|obj|ply|fbx|stl|dae|blend|3tz|b3dm|pnts|spz|splat|ksplat|sog|las|laz|e57)\Z"
    r"|(^|/)tileset\.json\Z|^blend://", re.IGNORECASE)

_LINKED = "has_linked_resource"
_DOCUMENTATION = "has_documentation"
_RM = "has_representation_model"
_ON = "is_on_resource"
_FROM = "extracted_from"
_PROVENANCE = "has_data_provenance"
_COMBINES = "combines"
_PROPERTY = "has_property"


class _Index:
    def __init__(self, graph: Any):
        from .dissemination import is_removed_edge, is_removed_node
        self.nodes = {}
        for n in list(getattr(graph, "nodes", None) or []):
            if not is_removed_node(n):
                self.nodes[n.node_id] = n
        self.out: Dict[tuple, List[str]] = {}
        self.inn: Dict[tuple, List[str]] = {}
        for e in list(getattr(graph, "edges", None) or []):
            if is_removed_edge(e):
                continue
            s, t, k = e.edge_source, e.edge_target, e.edge_type
            if s not in self.nodes or t not in self.nodes:
                continue
            self.out.setdefault((s, k), []).append(t)
            self.inn.setdefault((t, k), []).append(s)

    def sources(self, nid: str, kind: str) -> List[str]:
        return self.inn.get((nid, kind), [])

    def targets(self, nid: str, kind: str) -> List[str]:
        return self.out.get((nid, kind), [])

    def type(self, nid: Optional[str]) -> str:
        return str(getattr(self.nodes.get(nid), "node_type", "") or "")

    def is_unit(self, nid: str) -> bool:
        from .nodes.stratigraphic_node import StratigraphicNode
        # an event (SE) is not a unit: it is not visible in a model (MICRO-COL7)
        return isinstance(self.nodes.get(nid), StratigraphicNode) and self.type(nid) != "SE"

    def is_rm(self, nid: str) -> bool:
        from .nodes.representation_node import RepresentationModelNode
        return isinstance(self.nodes.get(nid), RepresentationModelNode)

    def is_document(self, nid: str) -> bool:
        from .nodes.document_node import DocumentNode
        return isinstance(self.nodes.get(nid), DocumentNode)


def _is_3d(ix: _Index, nid: str) -> bool:
    """Does the graph say it is a 3D model: its type, or an RM that holds it."""
    data = getattr(ix.nodes.get(nid), "data", None) or {}
    return ("3d_model" in (data.get("resource_type"), data.get("url_type"))
            or any(ix.is_rm(s) for s in ix.sources(nid, _LINKED)))


def is_model(graph: Any, node_id: str, *, index: Optional[_Index] = None) -> bool:
    """Is this node a 3D model: a representation model, a resource an RM holds,
    one that says it (``resource_type`` or ``url_type`` ``3d_model``), or whose
    address or name does (``.glb``, ``tileset.json``…)? A photograph is not.
    Read-only."""
    ix = index or _Index(graph)
    node = ix.nodes.get(node_id)
    if node is None:
        return False
    if ix.is_rm(node_id) or _is_3d(ix, node_id):
        return True
    data = getattr(node, "data", None) or {}
    return any(_MODEL_FILE.search(re.split(r"[?#]", str(x or ""), maxsplit=1)[0])
               for x in (data.get("url"), data.get("path"), data.get("resolved_path"),
                         getattr(node, "name", None)))


def _rms_of(ix: _Index, model_id: str) -> List[str]:
    """The representation models whose resource is the model."""
    return [s for s in ix.sources(model_id, _LINKED) if ix.is_rm(s)]


def _documents_of(ix: _Index, model_id: str, rms: List[str]) -> List[str]:
    """The documents that carry the model: as one of their files, or by
    publishing one of its RMs."""
    out = [s for s in ix.sources(model_id, _LINKED) if ix.is_document(s)]
    for rm in rms:
        out += [s for s in ix.sources(rm, _RM) if ix.is_document(s)]
    return list(dict.fromkeys(out))


def _annotated(ix: _Index, places: List[str]) -> Dict[str, List[str]]:
    """unit → the properties of it read on one of ``places`` (a region on it)."""
    out: Dict[str, List[str]] = {}
    for place in places:
        for region in ix.sources(place, _ON):
            for x in ix.sources(region, _FROM):
                heads = [x] + ix.sources(x, _COMBINES)
                for head in heads:
                    for prop in ix.sources(head, _PROVENANCE):
                        for unit in ix.sources(prop, _PROPERTY):
                            if ix.is_unit(unit):
                                found = out.setdefault(unit, [])
                                if prop not in found:
                                    found.append(prop)
    return out


def units_visible_in(graph: Any, model_id: str) -> List[Dict[str, Any]]:
    """The stratigraphic units visible in the 3D model ``model_id`` (a
    resource), each once: ``[{unit, name, via: [...], properties?:
    [...], documents?: [...], rms?: [...]}]`` — ``via`` in :data:`VIA` order
    (where it is known from), ``properties`` the unit's properties read on
    the model (``annotation``), ``documents`` the documents of the model that
    document it (``documentation``), ``rms`` the RMs it points at in the old
    form (``representation_model``). In the order the units are first met:
    annotation, linked resource, documentation, old form. Read-only.

    A unit measured on the model is visible in it, with or without an areal
    (decision of E.D., 27 December 2026): any property read on the model
    counts, and ``properties`` says which."""
    ix = _Index(graph)
    if model_id not in ix.nodes:
        return []
    return _visible(ix, model_id, _rms_of(ix, model_id))


def units_visible_in_rm(graph: Any, rm_id: str, *, index: Optional[_Index] = None
                        ) -> List[str]:
    """The ids of the units visible in the model of the representation model
    ``rm_id`` (of an epoch, or of a special find): those of :func:`units_visible_in` for each resource it holds,
    and those bound to the RM itself — an RM may keep its file in its own
    ``url``, with no resource (MICRO-COL5, the Narrative). Each once.
    ``index`` for a caller that asks about many RMs. Read-only."""
    ix = index or _Index(graph)
    if not (ix.is_rm(rm_id) or ix.type(rm_id) == "representation_model_sf"):
        return []
    rows = _visible(ix, rm_id, [rm_id])
    for model in _models_of(ix, rm_id):
        rows += _visible(ix, model, _rms_of(ix, model))
    return list(dict.fromkeys(r["unit"] for r in rows))


def documents_of_rm(graph: Any, rm_id: str, *, index: Optional[_Index] = None) -> List[str]:
    """The ids of the documents of the representation model ``rm_id``: those
    that publish it (``has_representation_model``) and those that hold one of
    its files (``has_linked_resource``). Each once. Read-only."""
    ix = index or _Index(graph)
    out = _documents_of(ix, rm_id, [rm_id])
    for model in _models_of(ix, rm_id):
        out += _documents_of(ix, model, [])
    return list(dict.fromkeys(out))


def _models_of(ix: _Index, rm_id: str) -> List[str]:
    """The resources a representation model holds."""
    return [t for t in ix.targets(rm_id, _LINKED)
            if not ix.is_document(t) and not ix.is_rm(t)]


def _visible(ix: _Index, model_id: str, rms: List[str]) -> List[Dict[str, Any]]:
    """The rows of :func:`units_visible_in`, for a model and its RMs."""
    docs = _documents_of(ix, model_id, rms)
    rows: Dict[str, Dict[str, Any]] = {}

    def add(unit: str, via: str, key: Optional[str] = None, value: Optional[str] = None):
        if not ix.is_unit(unit):
            return
        row = rows.get(unit)
        if row is None:
            row = rows[unit] = {"unit": unit,
                                "name": str(getattr(ix.nodes[unit], "name", "") or unit),
                                "via": []}
        if via not in row["via"]:
            row["via"].append(via)
        if key and value is not None:
            bag = row.setdefault(key, [])
            if value not in bag:
                bag.append(value)

    for unit, props in _annotated(ix, [model_id] + rms + docs).items():
        for p in props:
            add(unit, "annotation", "properties", p)
    for unit in ix.sources(model_id, _LINKED):
        add(unit, "linked_resource")
    for doc in docs:
        for unit in ix.sources(doc, _DOCUMENTATION):
            add(unit, "documentation", "documents", doc)
    for rm in rms:
        for unit in ix.sources(rm, _RM):
            add(unit, "representation_model", "rms", rm)
    for row in rows.values():
        row["via"] = [v for v in VIA if v in row["via"]]
    return list(rows.values())


def models_showing(graph: Any, unit_id: str, *, index: Optional[_Index] = None
                   ) -> List[Dict[str, Any]]:
    """The inverse: the 3D models (resources) the unit ``unit_id`` is visible
    in, each once, ``[{model, name, via: [...]}]`` with the same ``via`` as
    :func:`units_visible_in`. A model is a resource some RM or document holds
    with ``has_linked_resource``, or that the unit itself links, and that is a
    3D model (:func:`is_model`): a photograph the unit links, or one it is
    outlined on, is not listed (MICRO-COL9). ``index`` for a caller that asks
    about many units. Read-only."""
    ix = index or _Index(graph)
    if not ix.is_unit(unit_id):
        return []
    candidates: List[str] = []

    def model_of_place(place: str) -> List[str]:
        if ix.is_rm(place):
            return _models_of(ix, place)
        if ix.is_document(place):
            # a document holds its photographs too: only its 3D models
            return [t for t in ix.targets(place, _LINKED)
                    if not ix.is_document(t) and not ix.is_rm(t) and _is_3d(ix, t)]
        return [place]

    for prop in ix.targets(unit_id, _PROPERTY):
        for head in ix.targets(prop, _PROVENANCE):
            xs = [head] + ix.targets(head, _COMBINES)
            for x in xs:
                for region in ix.targets(x, _FROM):
                    for place in ix.targets(region, _ON):
                        candidates += model_of_place(place)
    candidates += ix.targets(unit_id, _LINKED)
    for doc in ix.targets(unit_id, _DOCUMENTATION):
        candidates += model_of_place(doc)
        for rm in ix.targets(doc, _RM):
            if ix.is_rm(rm):
                candidates += model_of_place(rm)
    for rm in ix.targets(unit_id, _RM):
        if ix.is_rm(rm):
            candidates += model_of_place(rm)
    out: List[Dict[str, Any]] = []
    for model in dict.fromkeys(candidates):
        if not is_model(graph, model, index=ix):
            continue
        rows = [r for r in _visible(ix, model, _rms_of(ix, model)) if r["unit"] == unit_id]
        if rows:
            out.append({"model": model,
                        "name": str(getattr(ix.nodes.get(model), "name", "") or model),
                        "via": rows[0]["via"]})
    return out


__all__ = ["VIA", "units_visible_in", "units_visible_in_rm", "documents_of_rm",
           "is_model", "models_showing"]
