"""
.em.json exporter — the native Extended Matrix document format.

The format is specified in ``spec/em-json/SPEC.md`` (em.json 1.1, editor E.D.,
https://w3id.org/extendedmatrix/spec/em-json/); the file is always a container
(:mod:`s3dgraphy.container`), and this module builds the document of ONE graph,
the section each member goes through. The 1.0 shape, frozen 2026-07-11 (format
decision record in the EMStudio repository, docs/emjson-v1-draft.md):

    header  — format name, semver, generator, datamodel_versions,
              ontology_versions (mirrors referenced_ontology_versions).
    graph   — FLAT canonical property graph: nodes[] (id, node_type, name,
              description, data{}) and edges[] (id, edge_type, source,
              target), plus graph-level metadata in data{}.
    layout  — optional, reconstructable (EMStudio's layout engine output);
              this exporter emits it only when passed in.

Design decision (v1 freeze): the graph section is FLAT, not bucketed.
The bucketed Heriverse payload (json_exporter.py) remains available as the
legacy transitional format for Heriverse 1.5.x; Heriverse 1.6 adopts
.em.json. Rationale: one canonical shape for editor, library and web
consumers; the bucket-enumeration family of bugs (node types silently
dropped when a bucket list lags behind the datamodel) is structurally
impossible on a flat list.

Determinism: keys are emitted sorted (sort_keys=True); node and edge order
follows graph insertion order. Same graph → same bytes (CI-diffable).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .. import aside, foreign
from ..graph import Graph

FORMAT_NAME = "em.json"
#: The version of the FORM, as the specification says (spec/em-json/SPEC.md,
#: https://w3id.org/extendedmatrix/spec/em-json/): semver, a reader refuses only
#: a major it does not know. "1.1" (24 Oct 2026) = the CONTAINER as specified,
#: schema spec/em-json/em.v1.1.schema.json; "1.0" = the flat form and the
#: container written before the specification, both still read. Every reader
#: in circulation gates on the major or does not check (census, MICRO specifica
#: em.json), so the minor costs nobody a file.
FORMAT_VERSION = "1.1"

#: **Single source of truth for the em.json SCHEMA version.**
#:
#: Distinct from ``FORMAT_VERSION`` on purpose, and the two answer different
#: questions. ``FORMAT_VERSION`` ("1.1") is the frozen shape of the document —
#: header / graph / layout, flat node and edge lists — and its MAJOR gates
#: whether the importer will read the file at all. ``SCHEMA_VERSION`` is a plain
#: integer that increments whenever the *content* of that shape evolves in a way
#: a migration may need to key off, without breaking the format.
#:
#: History:
#:   0 — implicit: every file written before this field existed (legacy)
#:   1 — edges may carry an ``attributes`` dict (S2a)
#:   2 — the canonical-document flags are spelled ``is_canonical`` /
#:       ``em_canonical_document`` and the style key ``canonical_unknown``;
#:       the ``master`` spelling is legacy-read only (S2b)
#:   3 — a representation model (RM, RMDoc, RMSF, RM container) carries no
#:       address of its own: ``url`` / ``tileset_path`` live on its resources
#:       and their files only; an older document is read by moving them
#:       (resources.rm_addresses, MICRO-RS1, E.D. 4 Dec 2026)
#:
#: Bump it in ONE place, here, and record the reason above.
SCHEMA_VERSION = 3

# Node attributes lifted into data{} when present on the instance and not
# already carried by node.data. Keeps the flat format lossless for the
# type-specific fields the classes store as plain attributes.
_LIFTED_ATTRS = (
    "start_time", "end_time", "color",          # EpochNode
    "value", "property_type", "url",             # PropertyNode / ResourceNode
    "source",                                     # ExtractorNode
    "label",                                      # class-level display metadata
    # ("symbol" was lifted here until 1.6.38: it is yEd's drawing described in
    #  words, "white rectangle", and is in GRAPHML_DRAWING_KEYS)
    "definition",                                 # StratigraphicNode (a concept)
    "stratigraphic_kind",                         # StratigraphicUnit (masonry, coating)
    "source_code",                                # StratigraphicUnit (USS, WSU…)
)


#: The property types whose EMPTY value is a datum, not a class default: a
#: field kept as read from a table (``record_field``, readings.FIELD_QUALE —
#: the cell was there and empty, e.g. AREA of ``sond.C.PMT_S5`` in the Amba
#: table). Their ``''`` goes out as ``''`` and comes back as ``''``; before
#: MICRO-PT23 (E.D., 8 Dec 2026) a graph read from an em.json wrote it out as
#: nothing and read it back as None. Every other lifted attribute keeps the
#: old rule (``''`` = not set, left out): it is what GraphML imports and old
#: documents rely on (an unset description mirrored into ``value``).
_EMPTY_IS_READ = ("record_field",)


def _to_text(value: Any) -> Optional[str]:
    """graph.name / node.name may be dict (multilang) or str."""
    if value is None:
        return None
    if isinstance(value, dict):
        return value.get("default") or next(iter(value.values()), None)
    if isinstance(value, str):
        return value
    return str(value)


def _json_safe(value: Any) -> bool:
    try:
        json.dumps(value)
        return True
    except (TypeError, ValueError):
        return False


#: The computed chronology `Graph.calculate_chronology` writes on nodes for
#: in-memory use (EM-tools). DERIVED state: never part of the document, and a
#: file that carries it from an older writer does not carry it on. Its
#: provenance is the stratigraphic relations themselves, which the document
#: does hold — so anyone can recompute it (E.D., 29 Sep 2026).
CALCULATED_KEYS = ("CALCUL_START_T", "CALCUL_END_T")

#: The coordinates of a node in the yEd drawing, which the GraphML importer
#: reads to rebuild the chronology from the swimlanes. A fossil of the GraphML
#: (E.D., 10 Oct 2026): they serve only while a GraphML is being read, so the
#: em.json does not carry them — not in `data`, not in a Master document's
#: `instances` — and a file from an older writer that has them leaves them
#: behind on import. Not CALCULATED_KEYS: those are computed from the graph;
#: these belong to a drawing the em.json is not.
#:
#: 1.6.38 (E.D., 20 Oct 2026: the glyph is fixed by the visual rules, so it is
#: not a datum) · …and so does the rest of yEd's DRAWING — the same list as
#: EMStudio's `model.ts` YED_DRAWING_KEYS. The GraphML importer still puts
#: shape / fill_color / border_style on a unit's `attributes`, and border_color /
#: border_width on a document's, because they are read IN MEMORY while the graph
#: lives (the importer's certainty_class, the GraphML patcher's new nodes,
#: EM-tools' material fallback in functions.py); `symbol` is a class attribute
#: (StratigraphicNode: "white rectangle"…). None of them is drawn from an
#: em.json, so the document leaves them out. Two exceptions, measured, are
#: kept: see :func:`drawing_keys`.
GRAPHML_DRAWING_KEYS = ("y_pos", "x_pos", "shape", "fill_color", "border_style",
                        "border_color", "border_width", "symbol", "font_family",
                        "font_size", "font_style", "text_color", "label_color",
                        "yed_id", "graphml_id")


def drawing_keys(node_type: Any, data: Optional[Dict[str, Any]] = None) -> tuple:
    """The GRAPHML_DRAWING_KEYS a node of `node_type` with this `data` leaves out.

    Two are not drawing for every node (measured by EMStudio, MICRO-PULIZIA p.7,
    20 Oct 2026, and in s3Dgraphy): an EPOCH's `fill_color` is its colour (the
    merger, the json and xlsx exporters read it); a DOCUMENT's `border_color` /
    `border_width` are where its certainty comes from as long as no
    `certainty_class` is written (the GraphML importer derives the class from
    the colour). `geometry` (a document's geometry axis) and `width` / `height`
    (a resource's own size) are not in the list at all."""
    keep = set()
    if node_type == "EpochNode":
        keep.add("fill_color")
    if node_type == "document" and (data or {}).get("certainty_class") is None:
        keep.update(("border_color", "border_width"))
    out = tuple(k for k in GRAPHML_DRAWING_KEYS if k not in keep)
    # a note's data are its state and its date: not its box as the GraphML draws
    # it (notes.DRAWING), nor its id in that file
    return out + ("note_drawing", "original_id") if node_type == "comment" else out


#: Every key the document leaves out of a node's `data` (the drawing keys,
#: with their exceptions, are dropped after the lift: :func:`drawing_keys`).
_NOT_IN_DATA = CALCULATED_KEYS


def _without_drawing(value: Any) -> Any:
    """A Master document's `instances` without the drawing keys of each one.
    A copy: the in-memory record the GraphML importer made stays as it is."""
    if not isinstance(value, list):
        return value
    return [{k: v for k, v in item.items() if k not in GRAPHML_DRAWING_KEYS}
            if isinstance(item, dict) else item
            for item in value]


def _foreign_payload(node: Any) -> Dict[str, Any]:
    """A node of a type this datamodel does not know, as it was read: the
    rules on the data of the types we know do not touch it (MICRO-EXT1)."""
    data = {k: v for k, v in (getattr(node, "data", None) or {}).items() if _json_safe(v)}
    for k, v in (getattr(node, "attributes", None) or {}).items():
        if k not in _NOT_IN_DATA and v not in (None, "") and _json_safe(v):
            data.setdefault(k, v)
    payload: Dict[str, Any] = {"id": node.node_id, "node_type": node.node_type}
    if node.name and not (getattr(node, "unnamed", False) and node.name == node.node_id):
        payload["name"] = node.name
    if node.description:
        payload["description"] = node.description
    if data:
        payload["data"] = data
    return foreign.put_back(payload, foreign.kept(node))


def _node_payload(node: Any) -> Dict[str, Any]:
    if foreign.is_foreign_node(node):
        return _foreign_payload(node)
    data: Dict[str, Any] = {}
    # A node whose content is richer than a flat dict — a NarrativeNode, whose
    # chapters are ordered structures — renders its own `data{}`. Everything
    # else keeps using the plain attribute; this is a hook, not a new contract.
    to_data = getattr(node, "to_data", None)
    node_data = to_data() if callable(to_data) else getattr(node, "data", None)
    if isinstance(node_data, dict):
        data.update({k: v for k, v in node_data.items()
                     if _json_safe(v) and k not in _NOT_IN_DATA})
    # generic per-node attribute store (the GraphML importer writes Master/
    # Instance document metadata here: is_canonical, certainty_class,
    # border_color, instances) — lossless lift, node.data wins on clashes
    node_attrs = getattr(node, "attributes", None)
    if isinstance(node_attrs, dict):
        for k, v in node_attrs.items():
            if k in _NOT_IN_DATA:
                continue  # see CALCULATED_KEYS
            if k not in data and v not in (None, "") and _json_safe(v):
                data[k] = v
    if "instances" in data:
        data["instances"] = _without_drawing(data["instances"])
    if (getattr(node, "node_type", None) == "semantic_shape"
            and getattr(node, "type", None) == "generic"):
        data.setdefault("type", "generic")   # else it reads back as a proxy
    for attr in _LIFTED_ATTRS:
        if attr in data:
            continue
        val = getattr(node, attr, None)
        # skip class-level defaults that are not real content — except the
        # empty value of a field READ FROM A TABLE (see _EMPTY_IS_READ)
        if val == "" and attr == "value" and getattr(node, "property_type", None) in _EMPTY_IS_READ:
            data[attr] = val
            continue
        if val is None or val == "" or not _json_safe(val):
            continue
        data[attr] = val
    for k in drawing_keys(getattr(node, "node_type", None), data):
        data.pop(k, None)               # see GRAPHML_DRAWING_KEYS
    payload: Dict[str, Any] = {
        "id": node.node_id,
        "node_type": getattr(node, "node_type", type(node).__name__),
    }
    name = _to_text(getattr(node, "name", None))
    if name:
        payload["name"] = name
    desc = _to_text(getattr(node, "description", None))
    if desc:
        payload["description"] = desc
    if data:
        payload["data"] = data
    return foreign.put_back(payload, foreign.kept(node))


def _datamodel_versions() -> Dict[str, str]:
    from ..nodes.base_node import load_json_mapping
    out: Dict[str, str] = {}
    node_dm = load_json_mapping("s3Dgraphy_node_datamodel.json")
    if node_dm.get("s3Dgraphy_data_model_version"):
        out["nodes"] = node_dm["s3Dgraphy_data_model_version"]
    conn_dm = load_json_mapping("s3Dgraphy_connections_datamodel.json")
    if conn_dm.get("s3Dgraphy_connections_model_version"):
        out["connections"] = conn_dm["s3Dgraphy_connections_model_version"]
    qualia = load_json_mapping("em_qualia_types.json")
    meta = qualia.get("metadata") or {}
    if isinstance(meta, dict) and meta.get("version"):
        out["qualia"] = meta["version"]
    return out


def _ontology_versions() -> Dict[str, str]:
    from ..nodes.base_node import load_json_mapping
    node_dm = load_json_mapping("s3Dgraphy_node_datamodel.json")
    refs = node_dm.get("referenced_ontology_versions") or {}
    return {
        k: v.get("version", "")
        for k, v in refs.items()
        if isinstance(v, dict) and not k.startswith("_")
    }


def _edge_payload(edge: Any) -> Dict[str, Any]:
    """One edge as em.json.

    ``attributes`` is emitted ONLY when the edge actually carries some, so a
    graph without them serializes exactly as before this field existed (additive,
    byte-stable for existing documents). It is what makes the ``derived`` /
    ``derived_from`` marks of the paradata propagation survive a save/load
    instead of being recomputed-only."""
    payload: Dict[str, Any] = {
        "id": edge.edge_id,
        "edge_type": edge.edge_type,
        "source": edge.edge_source,
        "target": edge.edge_target,
    }
    attrs = getattr(edge, "attributes", None)
    if isinstance(attrs, dict) and attrs:
        safe = {k: v for k, v in attrs.items() if _json_safe(v)}
        if safe:
            payload["attributes"] = safe
    return foreign.put_back(payload, foreign.kept(edge))


def build_emjson(graph: Graph, layout: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Build the .em.json v1 document for an in-memory graph."""
    try:
        from .. import __version__ as _s3d_version
    except Exception:  # pragma: no cover
        _s3d_version = "unknown"

    # MICRO-PX10 · a space at the ends of a unit's name is a typo: it goes at
    # the save too (a name typed with it since the load), log only
    from ..names import trim_unit_names
    trim_unit_names(graph, when="save")
    nodes: List[Dict[str, Any]] = [_node_payload(n) for n in graph.nodes]
    edges: List[Dict[str, Any]] = [_edge_payload(e) for e in graph.edges]
    # MICRO-PYA1 · the data keys the datamodel does not declare are written,
    # and said
    from .. import undeclared
    undeclared.warn(undeclared.undeclared_in_payloads(nodes))
    # D1 (E.D., 4 Oct 2026) · the LEVEL of a version is computed from its chain
    # and written only here, when the graph leaves, for whoever reads one
    # resource alone; the importer computes it again and compares
    # (resources.versions.check_lod_levels), like a checksum.
    try:
        from ..resources.versions import lod_levels_to_write
        levels = lod_levels_to_write(graph)
    except Exception:  # noqa: BLE001 — a graph without resources writes none
        levels = {}
    if levels:
        for payload in nodes:
            lvl = levels.get(str(payload.get("id")))
            if lvl:
                payload["data"] = dict(payload.get("data") or {}, lod_level=lvl)

    graph_section: Dict[str, Any] = {
        "graph_id": graph.graph_id,
        "nodes": nodes,
        "edges": edges,
    }
    # the HEADER of the graph (E.D., 11 Oct 2026): its stable id and the
    # study's code side by side, readable without walking the nodes. The code
    # is a MIRROR of StudyNode.data.code — written here, checked on import,
    # and the study wins — or, when the study has none, what study_code reads
    # (the GraphML header's ID, the retired em_id), so an old file's code is
    # no longer lost at its first em.json. Written only when there is a code.
    from ..hdto import is_code_proposed, study_code
    code = study_code(graph)
    if code:
        graph_section["code"] = code
        if is_code_proposed(graph):
            graph_section["code_proposed"] = True
    # the rapporti towards other graphs of the container (s3dgraphy.links):
    # written only when there are some, so a graph without stays as it was
    links = [dict(l) for l in (getattr(graph, "links", None) or [])
             if isinstance(l, dict)]
    if links:
        graph_section["links"] = links
    gname = _to_text(getattr(graph, "name", None))
    if gname:
        graph_section["name"] = gname
    gdesc = _to_text(getattr(graph, "description", None))
    if gdesc:
        graph_section["description"] = gdesc
    gdata = getattr(graph, "data", None)
    if isinstance(gdata, dict) and gdata:
        graph_section["data"] = {k: v for k, v in gdata.items() if _json_safe(v)}

    # the keys of the section nobody here knows (MICRO-EXT1)
    foreign.put_back(graph_section, foreign.kept(graph))

    doc: Dict[str, Any] = {
        "header": {
            "format": FORMAT_NAME,
            "version": FORMAT_VERSION,
            "schema_version": SCHEMA_VERSION,
            "generator": {"tool": "s3dgraphy", "version": str(_s3d_version)},
            "datamodel_versions": _datamodel_versions(),
            "ontology_versions": _ontology_versions(),
        },
        "graph": graph_section,
    }
    if getattr(graph, "declared_profiles", None):
        doc["header"]["profiles"] = list(graph.declared_profiles)
    from ..layout_groups import into_layout
    layout = into_layout(layout, graph)             # MICRO-LAY1
    if layout:
        doc["layout"] = layout
    # MICRO-EXT2 · what cannot stand in the graph stays in the file
    apart = aside.section([(graph.graph_id, aside.held(graph))])
    if apart:
        doc[aside.SET_ASIDE_KEY] = apart
    # MICRO-COL12 · the notes already taken from a GraphML
    from ..notes import IMPORTED_NOTES, imported_notes
    taken = imported_notes(graph)
    if taken:
        doc[IMPORTED_NOTES] = taken
    return doc


def export_emjson(graph: Graph, output_path: str,
                  layout: Optional[Dict[str, Any]] = None,
                  *, shelf: Optional[Graph] = None) -> str:
    """Serialize `graph` to an `.em.json` FILE at output_path. Returns the path.

    **The file is always a CONTAINER** (2026-08-13): `{"graphs": {...}}` with
    this graph as its single member, plus the shelf when there is one. A project
    is one portable file, and a single graph is a container-of-one — the shape
    Heriverse already reads.

    Note the division of labour, because the two are easy to confuse:
    :func:`build_emjson` builds the document of ONE graph and is what every
    in-memory caller uses (it is also the builder each container member goes
    through); this function writes the FILE, and a file is a project.
    """
    from ..container import container_of, save_container_file
    container = container_of(graph, shelf=shelf)
    if layout:
        container.layout = layout
    return save_container_file(container, output_path)
