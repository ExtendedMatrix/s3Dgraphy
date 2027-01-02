"""
.em.json v1 importer — reads the native Extended Matrix document format
back into an s3dgraphy Graph. Counterpart of exporter/emjson_exporter.py.

Lives ALONGSIDE the GraphML importer (decision 2026-07-11): GraphML remains
the legacy one-way ingestion path until EMStudio replaces yEd; .em.json is
the native round-trip format.

Node instantiation strategy: `Node.node_type_map` (populated automatically
by `Node.__init_subclass__`) resolves node_type → class; constructors are
bound generically via `inspect.signature`, drawing extra required
parameters (e.g. EpochNode.start_time) from the node's data{} and falling
back to neutral defaults. What the datamodel does not know — a type, a
relation, a key — is kept as written and said once (:mod:`s3dgraphy.foreign`).
"""

from __future__ import annotations

import inspect
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .. import aside, foreign
from ..graph import Graph
from ..nodes.base_node import Node
# Importing the nodes package populates Node.node_type_map via
# __init_subclass__ side effects.
from .. import nodes as _nodes_module  # noqa: F401

FORMAT_NAME = "em.json"
SUPPORTED_MAJOR = 1
#: schema version written by files that predate the field (S2a)
LEGACY_SCHEMA_VERSION = 0

#: Constructor arguments with no default that a payload may legitimately omit.
#: EpochNode's ``start_time`` / ``end_time`` are NOT here any more: the exporter
#: omits a bound that is None (unknown), so an absent key must come back as
#: None — refilling it with 0 turned every undated epoch into «year 0» on the
#: first save/load (GraphML undated swimlanes, xlsx epochs without START/END).
#: With the table empty, a missing required argument falls through to None.
_NEUTRAL_DEFAULTS: Dict[str, Any] = {}


class EmJsonImportError(ValueError):
    pass


def _asked_type_if_it_holds(graph: Graph, e: Dict[str, Any]):
    """MICRO-PT97 (E.D., 22 Dec 2026) · a ``generic_connection`` that remembers
    the type it was asked as (``attributes.requested_edge_type``, connections
    1.6.78) is judged again when it is read: when the asked type holds in THIS
    datamodel — a series into a work, admitted since connections 1.6.79 — the
    edge comes back with its type and the attribute goes, as :func:`promote`
    does for a promoted entity. Otherwise the edge stays as written.
    Returns ``(edge_type, attributes)``."""
    from ..graph import REQUESTED_EDGE_TYPE
    edge_type = e.get("edge_type")
    attrs = e.get("attributes")
    if edge_type != "generic_connection" or not isinstance(attrs, dict):
        return edge_type, attrs
    asked = attrs.get(REQUESTED_EDGE_TYPE)
    src = graph.find_node_by_id(e.get("source"))
    tgt = graph.find_node_by_id(e.get("target"))
    if not asked or src is None or tgt is None:
        return edge_type, attrs
    try:
        holds = graph.validate_connection(src.node_type, tgt.node_type, asked)
    except Exception:  # noqa: BLE001 — an unknown asked type leaves the edge as written
        holds = False
    if not holds:
        return edge_type, attrs
    return asked, {k: v for k, v in attrs.items() if k != REQUESTED_EDGE_TYPE}


def schema_version_of(doc: Dict[str, Any]) -> int:
    """The em.json SCHEMA version of a document, tolerantly.

    A file written before the field existed reports ``LEGACY_SCHEMA_VERSION``
    (0) — that is the honest answer, not an error: those documents are perfectly
    readable, they simply predate any schema evolution. Anything unparseable is
    read as legacy too, on the same principle: the reader never refuses a
    document over a version field it cannot make sense of. See
    ``exporter.emjson_exporter.SCHEMA_VERSION`` for the current value and its
    history."""
    header = doc.get("header") or {}
    raw = header.get("schema_version", LEGACY_SCHEMA_VERSION)
    try:
        return int(raw)
    except (TypeError, ValueError):
        return LEGACY_SCHEMA_VERSION


# MIG1 (2026-08-06) one-shot legacy migration: node_type strings renamed in this
# release. A legacy em.json still carries the old string; remap it at load so the
# dataset opens on the new model. Add future renames here.
_LEGACY_NODE_TYPE_ALIASES = {"link": "resource"}  # LinkNode → ResourceNode

# 1.6.12 (E.D., 30 Sep 2026) · a legacy node_type that is not a rename but a
# type PLUS a datum: ``USM`` was never a type of the datamodel (it rendered
# untyped), and a masonry unit is a US whose ``stratigraphic_kind`` is masonry.
# The datum is set only when the file does not state one. 1.6.13 · the same for
# the coating, USR and USS (its English translation); USS keeps its code in
# ``source_code``, so that pyArchInit gets back the code the unit came in with.
_LEGACY_NODE_TYPE_MIGRATIONS = {
    "USM": ("US", {"stratigraphic_kind": "masonry"}),
    "USR": ("US", {"stratigraphic_kind": "coating"}),
    "USS": ("US", {"stratigraphic_kind": "coating", "source_code": "USS"}),
}


def _foreign_node(node_type: str, payload: Dict[str, Any]) -> Node:
    """A node of a type this datamodel does not know: a generic node with its
    type and its data VERBATIM — none of the rules on the fields of the types
    we know (drawing keys, computed dates, renames) is ours to apply here."""
    raw = payload.get("data")
    node = Node(payload["id"], payload.get("name") or payload["id"],
                payload.get("description") or "")
    node.node_type = node_type
    node.data = dict(raw) if isinstance(raw, dict) else {}
    foreign.keep(node, payload, foreign.NODE_KEYS)
    if raw is not None and not isinstance(raw, dict):
        node.foreign = {**foreign.kept(node), "data": raw}
    #: the name is the id only because the file gave none: not written back
    node.unnamed = not payload.get("name")
    # the lifecycle marks live on attributes (see _ATTR_KEYS below)
    for k in ("injected_by", "_aux_overrides"):
        if k in node.data:
            node.attributes[k] = node.data.pop(k)
    return node


def _instantiate(node_type: str, payload: Dict[str, Any],
                 warnings: List[str],
                 unknown: Optional[foreign.Unknown] = None):
    """The node of a payload. A type outside the datamodel is counted in
    ``unknown`` (a reader says it once for the file) or, without one, said in
    ``warnings``."""
    node_type = _LEGACY_NODE_TYPE_ALIASES.get(node_type, node_type)
    migrated_data: Dict[str, Any] = {}
    if node_type in _LEGACY_NODE_TYPE_MIGRATIONS:
        node_type, migrated_data = _LEGACY_NODE_TYPE_MIGRATIONS[node_type]
    # MICRO-PT65 · a type spelt as a class of the CIDOC registry (crm:E74_Group)
    # is a CidocEntityNode, and the type is its class
    from ..nodes.cidoc_entity_node import CidocEntityNode, node_class_for_type
    cls = node_class_for_type(node_type)
    if cls is None and node_type != "Node":
        met = unknown if unknown is not None else foreign.Unknown()
        met.nodes[str(node_type)] += 1
        if unknown is None:
            warnings.append(met.sentence())
        return _foreign_node(node_type, payload)
    if cls is None:
        # ``Node`` is not in the map because it is the base class, not a type:
        # a node serialised with it is one the source could not type, which is
        # a real problem but NOT an unknown-type one — calling it "unknown"
        # was factually wrong, and it double-reported what `recompute_warnings`
        # now states properly as an untyped node (F).
        cls = Node

    data = dict(payload.get("data") or {})
    for k, v in migrated_data.items():
        data.setdefault(k, v)
    # A computed chronology an older writer left in the file (CALCUL_*) is not a
    # datum: it does not enter the node, where it would pass for something
    # somebody asserted and — sitting in node.data — win over the next
    # computation on re-export. It is recomputed from the relations on demand.
    from ..exporter.emjson_exporter import (
        CALCULATED_KEYS, _without_drawing, drawing_keys)
    for k in CALCULATED_KEYS:
        data.pop(k, None)
    # The yEd coordinates an older writer copied from a GraphML: a fossil of
    # the drawing (E.D., 10 Oct 2026), left behind without a word. 1.6.38 · the
    # rest of yEd's drawing too, with the exceptions drawing_keys keeps (an
    # epoch's colour, a document's border while it has no certainty_class).
    for k in drawing_keys(node_type, data):
        data.pop(k, None)
    if "instances" in data:
        data["instances"] = _without_drawing(data["instances"])
    kwargs: Dict[str, Any] = {}
    sig = inspect.signature(cls.__init__)
    for pname, param in sig.parameters.items():
        if pname == "self":
            continue
        if pname == "node_id":
            kwargs[pname] = payload["id"]
        elif pname == "cidoc_class" and cls is CidocEntityNode:
            kwargs[pname] = None if node_type == CidocEntityNode.node_type else node_type
        elif pname == "name":
            # a note has no name of its own: its title is its first line
            kwargs[pname] = payload.get("name", "" if payload.get("node_type") == "comment" else payload["id"])
        elif pname == "description":
            # The top level wins; `data.description` is the fallback. A resource
            # written with its description only inside `data` (EMStudio does)
            # lost it here: `description` counted as consumed, so the leftover
            # loop dropped it too. MEASURED on Temple_20260930.em.json
            # (2026-10-18): both graph resources came back with "".
            kwargs[pname] = payload.get("description") or data.get("description") or ""
        elif pname in data:
            kwargs[pname] = data[pname]
        elif param.default is not inspect.Parameter.empty:
            continue  # optional, leave default
        elif pname in _NEUTRAL_DEFAULTS:
            kwargs[pname] = _NEUTRAL_DEFAULTS[pname]
        else:
            kwargs[pname] = None
    if data.get("range") and node_type == "property":
        # MICRO-COL10: known at birth, or the description would be mirrored
        # into the value a range does not have
        kwargs["data"] = {"range": data["range"]}
    refused = False
    try:
        node = cls(**kwargs)
    except Exception as exc:
        # MICRO-RIP5 (26 Dec 2026): a node its constructor REFUSES (a surface
        # whose rings cross, say) is kept as a generic node that keeps its type
        # and ALL its data, as a node of an unknown type is (em.json 1.1, §3):
        # the reader says why, and writing the file back loses nothing. Until
        # dev244 it became a base Node whose constructor fields were dropped,
        # so the next save lost the geometry without a word.
        warnings.append(
            f"constructor failed for '{payload.get('id')}' "
            f"({node_type}): {exc}; kept as a generic node with its type and "
            f"data, not judged"
        )
        node = Node(payload["id"], payload.get("name", payload["id"]),
                    payload.get("description", ""))
        refused = True
    if (cls is Node or refused) and node_type and node_type != "Node":
        # em.json 1.1, §3 (MICRO specifica em.json, 24 Oct 2026): a node of a
        # type this datamodel does not know is kept as a generic node AND keeps
        # its type, so that writing the file back does not turn a newer tool's
        # node into an untyped one.
        node.node_type = node_type

    if not refused:
        _keep_what_the_class_left(node, payload, data, kwargs)

    # Aux-lifecycle bookkeeping keys live in node.attributes (where
    # is_injected / bake_injector / the volatile-save policy read them), not in
    # node.data. The emjson exporter lifts node.attributes into data{}, so on
    # import we must route these back to node.attributes — otherwise the
    # injected_by / _aux_overrides lifecycle does not survive an em.json
    # round-trip (e.g. the em-bridge inject-dtc → bake-dtc flow).
    _ATTR_KEYS = ("injected_by", "_aux_overrides")

    # Restore remaining data keys: known attributes as attributes, the rest
    # into node.data (creating it when the class has none).
    consumed = ({"id", "name", "description"} if refused
                else set(kwargs) | {"id", "name", "description"})
    leftover = {k: v for k, v in data.items() if k not in consumed}
    if leftover:
        if not isinstance(getattr(node, "data", None), dict):
            node.data = {}
        if not isinstance(getattr(node, "attributes", None), dict):
            node.attributes = {}
        for k, v in leftover.items():
            if k in _ATTR_KEYS:
                node.attributes[k] = v
            elif callable(getattr(node, k, None)):
                # A key that names a METHOD is an attribute of the node, not
                # the method: `is_canonical: false` on a Master document's
                # instance replaced `DocumentNode.is_canonical()` with a bool
                # and was gone at the next export (measured on Templu Mare,
                # 11 documents, 10 Oct 2026). The method reads `attributes`.
                node.attributes[k] = v
            elif hasattr(node, k) and not isinstance(getattr(node, k), dict):
                try:
                    setattr(node, k, v)
                except Exception:
                    node.data[k] = v
            else:
                node.data[k] = v
    foreign.keep(node, payload, foreign.NODE_KEYS)
    return node


def _keep_what_the_class_left(node: Any, payload: Dict[str, Any], data: Dict[str, Any],
                              kwargs: Dict[str, Any]) -> None:
    """MICRO-LOS1 (E.D., 29 Dec 2026): opening and saving takes away no word.
    What the file says and the constructor did not keep goes back on the node:

    * a name or a description its class has no argument for (the
      ``geo_position``: «Shift from the laboratory's SHIFT.txt…» was lost);
    * ``data.name`` / ``data.description`` that say something else than the
      node's own (an author named by the iD, with the person's name in data);
    * a key the constructor took and dropped (the unit of a spot height).
    """
    for k in ("name", "description"):
        if payload.get(k) and k not in kwargs:
            setattr(node, k, payload[k])
    own = getattr(node, "data", None)
    if not isinstance(own, dict):
        return
    for k in ("name", "description"):
        if data.get(k) and payload.get(k) and data[k] != payload[k]:
            own[k] = data[k]
    for k in kwargs:
        if k in ("name", "description") or k not in data or k in own:
            continue
        if data[k] not in (None, "", [], {}) and getattr(node, k, None) is None:
            own[k] = data[k]


def _check_header_code(graph: Graph, gsec: Dict[str, Any]) -> List[str]:
    """Compare ``graphs.<id>.code`` with the study's code; see the caller."""
    from ..hdto import is_code_proposed, study_code
    header = gsec.get("code")
    header = str(header).strip() if header not in (None, "") else ""
    if not header:
        return []
    code = study_code(graph)
    if not code:
        graph.attributes["graph_code"] = header
        return []
    gid = gsec.get("graph_id")
    if code != header:
        return [f"graph '{gid}': the header says code {header!r}, the study "
                f"{code!r}; the study's is kept"]
    if (gsec.get("code_proposed") is True) != is_code_proposed(graph):
        said = "proposed" if gsec.get("code_proposed") is True else "confirmed"
        return [f"graph '{gid}': the header says code {header!r} is {said}, "
                f"the study does not; the study's is kept"]
    return []


def parse_emjson(doc: Dict[str, Any], *,
                 project_root: Optional[str] = None,
                 study: Optional[Dict[str, Any]] = None,
                 unknown: Optional[foreign.Unknown] = None,
                 move_data: bool = True) -> Tuple[Graph, List[str]]:
    """Parse an already-loaded .em.json dict into a Graph.

    ``move_data=False`` leaves in ``node.data`` what an older file keeps there
    (:mod:`s3dgraphy.data_to_nodes`): for whoever answers an OPEN editor with a
    delta, which must speak of the nodes the editor has.

    **Both shapes are accepted.** An em.json is a CONTAINER since 2026-08-13
    (`{"graphs": {...}}`, 1..N graphs plus the project shelf), and every file
    written before then is a single-graph document. This function keeps its
    contract — one graph in, one graph out — and for a container it returns the
    ACTIVE member: a caller who asked for "the graph" gets the graph that was in
    front, which is what they would have opened by hand.

    A caller who wants the whole project uses
    :func:`s3dgraphy.container.parse_container` (or `api.load_container`) — that
    is the one that also hands back the other graphs and the shelf. Keeping the
    two apart is deliberate: silently returning only one graph out of five to
    somebody who does not know there are five is how data goes missing.
    """
    from ..container import is_container

    if is_container(doc):
        from ..container import parse_container
        container, warnings = parse_container(doc, project_root=project_root,
                                              move_data=move_data)
        # A SHELF-ONLY container is a real and ordinary file: `save_shelf`
        # writes exactly that. Somebody opening it wants the shelf, so hand it
        # back rather than refusing — the first version raised here, and the
        # thing it refused to open was the shelf's own file.
        active = container.active() or container.shelf
        if active is None:
            raise EmJsonImportError(
                "this em.json container holds no graph at all")
        if container.imported_notes:
            active.imported_notes = list(container.imported_notes)
        if len(container.graphs) > 1:
            # Said, not hidden: the reader IS dropping content here, and the
            # caller may well have a way to open the rest.
            warnings.append(
                f"this em.json is a container with {len(container.graphs)} "
                f"graphs; read the active one ('{active.graph_id}'). Use "
                f"api.load_container to open the whole project")
        if container.foreign or container.unread_members or container.vocabularies_unread:
            # one graph cannot hold what belongs to the file
            warnings.append(
                "the unknown sections of this file are outside the graph that was "
                "asked for: only api.load_container keeps them for the next save")
        return active, warnings

    warnings: List[str] = []

    header = doc.get("header") or {}
    if header.get("format") != FORMAT_NAME:
        raise EmJsonImportError(
            f"not an em.json document (format={header.get('format')!r})")
    version = str(header.get("version", ""))
    major = version.split(".")[0]
    if not major.isdigit() or int(major) != SUPPORTED_MAJOR:
        raise EmJsonImportError(f"unsupported em.json version '{version}'")

    # Schema version: read, never refused. A file from the future is read anyway
    # — the format is additive, so unknown fields are simply ignored — but the
    # reader says so, because silently dropping content the writer meant to
    # carry is worse than a warning.
    from ..exporter.emjson_exporter import SCHEMA_VERSION as _CURRENT_SCHEMA
    schema_version = schema_version_of(doc)
    if schema_version > _CURRENT_SCHEMA:
        warnings.append(
            f"em.json schema_version {schema_version} is newer than this "
            f"s3dgraphy knows ({_CURRENT_SCHEMA}): reading it anyway, fields "
            f"introduced after {_CURRENT_SCHEMA} are ignored")

    gsec = doc.get("graph") or {}
    if not gsec.get("graph_id"):
        raise EmJsonImportError("graph.graph_id is missing")

    # what this datamodel does not know is kept and said ONCE for the file: a
    # container hands its own count and says it (MICRO-EXT1)
    alone = unknown is None
    if alone:
        unknown = foreign.Unknown()

    graph = Graph(graph_id=gsec["graph_id"])
    foreign.keep(graph, gsec, foreign.GRAPH_KEYS)
    # what cannot stand in the graph and stays in the file (MICRO-EXT2)
    was_aside = aside.entry_of(doc, gsec["graph_id"])
    if was_aside:
        graph.set_aside = was_aside
    # the notes already taken from a GraphML, a list of the file (MICRO-COL12)
    from ..notes import imported_notes
    taken = imported_notes(doc)
    if taken:
        graph.imported_notes = taken

    def set_aside(kind: str, raw: Any, what: str, why: str) -> None:
        if not isinstance(getattr(graph, "set_aside", None), dict):
            graph.set_aside = {}
        aside.put(graph.set_aside, kind, raw)
        warnings.append(f"set aside {what}, kept in the file outside the graph: {why}")

    if isinstance(header.get("profiles"), list) and header["profiles"]:
        # the packages the file declares travel with the graph, so that a
        # graph saved alone still says who wrote its types
        graph.declared_profiles = list(header["profiles"])
    unknown.sections.extend(f"graphs.{gsec['graph_id']}.{k}"
                            for k in foreign.kept(graph))
    if gsec.get("name"):
        graph.name = {"default": gsec["name"]}
    if gsec.get("description"):
        graph.description = {"default": gsec["description"]}
    if isinstance(gsec.get("data"), dict):
        graph.data.update(gsec["data"])
    # recorded so a consumer (and the S6 version banner) can tell what it read
    graph.attributes["emjson_schema_version"] = schema_version
    graph.attributes["emjson_format_version"] = version

    # Graph.__init__ auto-creates a default geo_position node. When the
    # document carries its own geo_position node(s), drop the synthetic one
    # so the round-trip is count-stable (no phantom +1 node).
    #
    # Dropped UNCONDITIONALLY, and that is a fix (G1). The previous version kept
    # the synthetic node whenever the document's own geo node had the SAME id —
    # `geo_<graph_id>`, which is exactly the id the exporter and EMTools write, so
    # the normal case. `add_node` without `overwrite` returns the existing node
    # and discards the incoming one, so the document's epsg/shift were silently
    # replaced by the defaults (4326, 0, 0, 0) on every load: the georeferencing
    # anchor did not survive a round trip at all. Verified before and after.
    incoming_types = {n.get("node_type") for n in gsec.get("nodes", [])}
    if "geo_position" in incoming_types:
        auto_geo_id = f"geo_{gsec['graph_id']}"
        graph.nodes = [n for n in graph.nodes if n.node_id != auto_geo_id]

    first: Dict[Any, Any] = {}
    for payload in gsec.get("nodes", []):
        if not payload.get("id") or not payload.get("node_type"):
            set_aside("nodes", payload,
                      f"node {payload.get('id') or payload.get('name') or '?'!r}",
                      "it has no " + ("id" if not payload.get("id") else "node_type"))
            continue
        if payload["id"] in first:
            # a copy says nothing more; another node under the same id was
            # dropped without a word
            if payload != first[payload["id"]]:
                set_aside("nodes", payload, f"node {payload['id']!r}",
                          "another node of this graph has the same id, so the file is damaged")
            continue
        first[payload["id"]] = payload
        node = _instantiate(payload["node_type"], payload, warnings, unknown)
        # schema <2 spelled the canonical-document flags "master": carry them
        # over so the in-memory graph speaks one language whatever wrote the file
        from ..nodes.document_node import normalise_canonical_attributes
        if not foreign.is_foreign_node(node):
            normalise_canonical_attributes(getattr(node, "attributes", None))
            normalise_canonical_attributes(getattr(node, "data", None))
        graph.add_node(node)

    from ..graph_names import name_disagreement
    two_names = name_disagreement(gsec.get("name"), graph)
    if two_names:
        warnings.append(two_names)

    # THE CRDT'S RULE, WITH ITS SENTENCE (``crdt.edge_outside_graph``): an edge
    # towards a node of another graph of the study is refused here as a room
    # refuses it. `study` is the container this section is a member of, handed
    # by `container.parse_container`; a lone graph has no other graph to point at.
    from ..crdt import edge_outside_graph, graph_holding
    present = {str(n.node_id) for n in graph.nodes}
    member_id = str(gsec.get("graph_id") or "")
    elsewhere = ((lambda i: graph_holding(study, i, besides_id=member_id))
                 if study is not None else None)
    seen: Dict[Any, Any] = {}
    for e in gsec.get("edges", []):
        outside = edge_outside_graph(present.__contains__,
                                     e.get("source"), e.get("target"), elsewhere)
        if not outside:
            gone = [str(e.get(k)) for k in ("source", "target")
                    if str(e.get(k)) not in present]
            if gone:
                outside = f"{' and '.join(map(repr, gone))} not in this graph"
            elif not e.get("edge_type"):
                outside = "it has no edge_type"
        if outside:
            set_aside("edges", e, f"edge {e.get('id')!r}", outside)
            continue
        edge_type, attrs = _asked_type_if_it_holds(graph, e)
        said = len(graph.warnings)
        try:
            edge = graph.add_edge(
                e.get("id") or f"{e['source']}__{e['edge_type']}__{e['target']}",
                e["source"], e["target"], edge_type,
                keep_unknown=True,
            )
        except Exception as exc:
            if e.get("id") in seen and seen[e["id"]] == e:
                warnings.append(f"edge {e['id']!r} is written twice, identical: read once")
            else:
                why = (f"another edge of this graph has the same id, so the file is damaged"
                       if e.get("id") in seen else str(exc))
                set_aside("edges", e, f"edge {e.get('id')!r}", why)
            continue
        seen[e.get("id")] = e
        # schema 1+: per-edge attributes (e.g. the paradata propagation's
        # derived / derived_from). Absent on legacy files, which is fine.
        if isinstance(attrs, dict) and attrs and edge is not None:
            edge.attributes.update(attrs)
        foreign.keep(edge, e, foreign.EDGE_KEYS)
        if foreign.relation_of(edge) != edge.edge_type:
            unknown.refused[foreign.relation_of(edge)] += 1
            del graph.warnings[said:]       # said once, for the file
        if not foreign.edge_type_known(edge.edge_type):
            unknown.edges[edge.edge_type] += 1

    # The rapporti towards other graphs of the container (s3dgraphy.links,
    # E.D. 11 Oct 2026). A link whose source is not in this graph is set aside,
    # with a warning; one whose other end is missing is KEPT and said — a
    # broken reference must not make the file unopenable (as composition).
    from ..links import normalise_link
    for raw in gsec.get("links") or []:
        link = normalise_link(raw)
        if link is None:
            set_aside("links", raw, "link", f"{raw!r} is not a link")
            continue
        if link["source"] not in present:
            set_aside("links", raw, f"link {link['id']!r}",
                      f"its source '{link['source']}' is not in this graph")
            continue
        if study is not None:
            t = link["target"]
            sec = next((v for k, v in (study.get("graphs") or {}).items()
                        if isinstance(v, dict)
                        and t["graph_id"] in (k, v.get("graph_id"))), None)
            held = sec is not None and any(
                str(n.get("id")) == t["node_id"] for n in sec.get("nodes") or []
                if isinstance(n, dict))
            if not held:
                warnings.append(
                    f"link {link['id']!r}: no node '{t['node_id']}' in the "
                    f"graph '{t['graph_id']}' of this container; kept")
        graph.links.append(link)

    # The header's code (E.D., 11 Oct 2026) is the mirror of the study's: the
    # study wins, and a divergence is said. With no code anywhere in the graph
    # the header's is kept where study_code reads it (graph_code), so the code
    # of an old file survives the em.json → graph → em.json round.
    warnings.extend(_check_header_code(graph, gsec))

    # MIG1-A (DP-65) · one-shot legacy migration of graph-scope rights metadata.
    _migrate_legacy_graph_scope(graph)

    # EM 1.6.2 · one-shot legacy migration of the proxy: a bare SemanticShape
    # hanging off a unit becomes a geometry Property carrying that shape. See
    # geometry/migrate.py. Idempotent: a graph already in the new shape is a no-op.
    from ..geometry.migrate import migrate_legacy_proxies, migrate_shape_urls
    migrate_legacy_proxies(graph)

    # connections 1.6.28 · the proxy's .glb is a RESOURCE: a shape still
    # carrying its path in `url` reaches it with has_linked_resource →
    # ResourceNode(proxy_model) instead. After the step above, so EMtools'
    # older US → shape(url = proxies/<US>.glb) is covered too. Idempotent.
    warnings.extend(migrate_shape_urls(graph)["warnings"])

    # 2026-10-06 · the place of a reading: an extractor's legacy data.geometry
    # (EMStudio, from 2026-10-05) becomes a place node it extracted_from.
    from ..annotation.migrate_reading import (migrate_reading_geometry,
                                              migrate_reading_glbs)
    migration = migrate_reading_geometry(graph, project_root=project_root)
    warnings.extend(migration["warnings"])
    for entry in migration["pending"]:
        warnings.append(
            f"reading migration: extractor '{entry['extractor_id']}' keeps its "
            f"data.geometry until the graph is opened from a file — its place "
            f"needs a folder for readings/{entry['region_id']}.glb")

    # 2026-10-11 · node datamodel 1.6.15: the vertices of a 3D reading are the
    # region's data.coords. A region still reaching readings/<id>.glb through a
    # SemanticShape (2026-10-06) is read from the file (it needs the folder:
    # without it the old form stays, and the warning says so). The file stays.
    warnings.extend(migrate_reading_glbs(graph, project_root=project_root)["warnings"])

    # 2026-10-09 (evening) · the instance is a view: a property instance
    # STORED in the afternoon (a PropertyNode with data.instance_of in the
    # reader's group) folds onto its master. See property_source. Idempotent.
    from ..property_source import fold_stored_instances
    warnings.extend(fold_stored_instances(graph)["warnings"])

    # dtc_kinds 1.6.22 · the capture is an acquisition: an acquisition written
    # in EMStudio's provisional form (`local_import` + `data.capture`) opens as
    # an acquisition OF that capture. See dtc/capture.py. Idempotent.
    from ..dtc.capture import migrate_provisional_captures
    migrate_provisional_captures(graph)

    # D2 (E.D., 4 Oct 2026) · the rotation is measured from the GRID north: a
    # document from before says nothing, and the definition fills it
    from ..nodes.geo_position_node import ROTATION_REFERENCE
    for n in graph.nodes:
        if getattr(n, "node_type", "") == "geo_position" and isinstance(getattr(n, "data", None), dict):
            n.data.setdefault("rotation_reference", ROTATION_REFERENCE)

    # D1 (E.D., 4 Oct 2026) · the level a file writes on a version is checked
    # against the chain, like a checksum, and then forgotten: the graph in
    # memory computes it. A disagreement is a warning — a line in the Log.
    try:
        from ..resources.versions import check_lod_levels
        warnings.extend(check_lod_levels(graph))
    except Exception as exc:  # noqa: BLE001 — never block a load on it
        warnings.append(f"lod_level check skipped: {exc}")

    # MICRO le alternative e la trasformazione (E.D. 16-17 Oct 2026) · the
    # data.transform of an RM or a shape in the old form (numbers as text,
    # radians, no angle_unit) is read and converted in memory, ONE warning
    # says how many: the next save writes the new form (geometry.transform).
    from ..geometry.transform import migrate_graph_transforms
    warnings.extend(migrate_graph_transforms(graph)["warnings"])

    # MICRO-LG6 (E.D. 22 Nov 2026) · the visibility (EMStudio dev.149)
    # became the obliteration: the old properties are read in memory
    # (buried → obliterated, partially_exposed → partially_obliterated,
    # exposed → none), ONE warning; the next save writes obliteration only.
    from ..obliteration import migrate_visibility
    warnings.extend(migrate_visibility(graph)["warnings"])
    # MICRO-LG7 (E.D., 22 Nov 2026): «observed in the campaign» is a record of
    # its own (PropertyNode observation, year and source), no more a
    # survive_in_epoch with rule observed_in_campaign: the old edges become
    # records in memory, ONE warning; the next save writes the records only.
    from ..observation import migrate_observed_in_campaign
    warnings.extend(migrate_observed_in_campaign(graph)["warnings"])
    # MICRO pyArchInit campi in nodi (E.D., 27 Nov 2026) · a unit's row
    # fields an older pyArchInit projector left in node.data (sito, area,
    # unita_tipo, documentazione…) are read as nodes and edges, ONE warning;
    # the next save writes the nodes. See unit_row.
    from ..unit_row import migrate_legacy_row_fields
    warnings.extend(migrate_legacy_row_fields(graph)["warnings"])
    # MICRO chiavi dei luoghi (E.D., 27 Nov 2026) · a place says its level
    # with the key of em-place-level (quadrato, ambiente), not with the
    # pyArchInit column's name (quad_par, ambient): ONE warning.
    from ..unit_row import migrate_place_levels
    warnings.extend(migrate_place_levels(graph)["warnings"])
    # MICRO-RS1 (E.D., 4 Dec 2026, «il master è un padre senza autorità») ·
    # an RM carries no address of its own: an old url / tileset_path on a
    # hat is moved onto its resource (made, with its file, when there is
    # none; dropped when the linked resource has it already), ONE warning;
    # the next save writes the address on the resources only.
    from ..resources.rm_addresses import migrate_rm_addresses
    warnings.extend(migrate_rm_addresses(graph)["warnings"])

    # MICRO-PX10 · a space at the ends of a unit's name is a typo: it goes,
    # noted in the log only (not a warning: nothing is wrong with the file)
    from ..names import trim_unit_names
    trim_unit_names(graph, when="load")

    # MICRO-LAY1 · the layout groups of a single-graph document; those of a
    # container's member come from its own layout (container.parse_container)
    from ..layout_groups import read as read_layout_groups
    warnings.extend(read_layout_groups(graph, doc.get("layout")))

    # MICRO-PYA8 (E.D., 29 Dec 2026, «niente in data») · what says something
    # of the world (author, date, licence, instrument, note…) is a node or an
    # edge: what an older file keeps in node.data is moved there, ONE warning;
    # the next save writes the new form. After the migrations above, which read
    # their old keys. A container joins its members' and says it once.
    from ..data_to_nodes import migrate as move_data_to_nodes
    moved = (move_data_to_nodes(graph) if move_data
             else {"moved": {}, "noted": [], "warnings": []})
    graph.moved_from_data = {"moved": moved["moved"], "noted": moved["noted"]}

    if alone:
        warnings.extend(moved["warnings"])
        from ..reconcile import notice
        from ..undeclared import sentence, undeclared_data
        warnings.extend(s for s in (
            sentence(undeclared_data(graph)),
            unknown.sentence(unknown.authors(header.get("profiles"))),
            unknown.refused_sentence(), notice([graph]), aside.sentence([was_aside])) if s)
    return graph, warnings


# ---------------------------------------------------------------------------
# MIG1-A · graph-scope rights metadata → first-class nodes (DP-65)
# ---------------------------------------------------------------------------

_LEGACY_GRAPH_SCOPE_FIELDS = ("author_name", "license", "embargo")


def materialize_graph_scope(graph, *, author=None, license=None, embargo=None,
                            em_id=None, orcid=None):
    """Create (or reuse) the graph-scope structure of MIG1-A / DP-65 and return
    the graph-self node.

    Shared by the em.json one-shot legacy migration and the GraphML importer
    (IMP1) so both produce the SAME shape: a ``GraphNode`` (the graph-self node)
    owning a ``ParadataNodeGroup`` via ``has_paradata_nodegroup``, whose members
    are the ``AuthorNode`` / ``LicenseNode`` / ``EmbargoNode``
    (``is_in_paradata_nodegroup``). The display value lives in each member's
    NAME (what the Data Funnel reads); ``em_id`` (the human-readable site key) is
    stored on ``GraphNode.data``. An ORCID, when given, is kept on the author's
    ``data`` (display still resolves to the name).

    Idempotent: reuses an existing GraphNode (HDT-O may already have created it)
    and its graph-scope PDG, never duplicates a member class, and mints
    deterministic ids from the graph id so a re-import is reproducible.
    """
    from ..nodes.graph_node import GraphNode
    from ..nodes.group_node import ParadataNodeGroup
    from ..nodes.author_node import AuthorNode
    from ..nodes.license_node import LicenseNode
    from ..nodes.embargo_node import EmbargoNode

    gid = graph.graph_id

    # 1 · the graph-self node (reuse an existing one, e.g. authored by HDT-O)
    roots = graph.get_nodes_by_type("graph")
    root = roots[0] if roots else None
    if root is None:
        root = GraphNode(node_id=f"{gid}_graphroot", name="Graph")
        graph.add_node(root)
    if em_id not in (None, ""):
        if not isinstance(getattr(root, "data", None), dict):
            root.data = {}
        root.data["em_id"] = str(em_id)

    # 2 · its graph-scope ParadataNodeGroup — created LAZILY on the first member
    # (an em_id-only call leaves the GraphNode without an empty PDG). Reuse an
    # already-anchored one.
    def _existing_pdg():
        for e in graph.get_connected_edges(root.node_id):
            if e.edge_type == "has_paradata_nodegroup" and e.edge_source == root.node_id:
                p = graph.find_node_by_id(e.edge_target)
                if p is not None:
                    return p
        return None

    pdg = _existing_pdg()

    # existing member node_types (idempotency — never a second author/…)
    present = set()
    if pdg is not None:
        for e in graph.get_connected_edges(pdg.node_id):
            if e.edge_type == "is_in_paradata_nodegroup" and e.edge_target == pdg.node_id:
                m = graph.find_node_by_id(e.edge_source)
                if m is not None:
                    present.add(m.node_type)

    def _add_member(node, member_data=None) -> None:
        nonlocal pdg
        if pdg is None:
            pdg = ParadataNodeGroup(node_id=f"{gid}_graph_paradata",
                                    name="Graph paradata")
            graph.add_node(pdg)
            graph.add_edge(f"{root.node_id}__has_paradata_nodegroup__{pdg.node_id}",
                           root.node_id, pdg.node_id, "has_paradata_nodegroup")
        # The value is a plain string; keep it verbatim in the node NAME (what
        # the Data Funnel reads) and clear the constructor's default structured
        # data so BOTH resolver formatters fall back to the name and the wire
        # form matches the EMStudio side (which sets name only). ORCID is the one
        # extra bit the GraphML header carries — kept on the author's data.
        node.data = dict(member_data) if member_data else {}
        graph.add_node(node)
        graph.add_edge(
            f"{node.node_id}__is_in_paradata_nodegroup__{pdg.node_id}",
            node.node_id, pdg.node_id, "is_in_paradata_nodegroup")

    if author not in (None, "") and "author" not in present:
        _add_member(AuthorNode(node_id=f"{gid}_graph_author", name=str(author)),
                    {"orcid": str(orcid)} if orcid not in (None, "") else None)
    if license not in (None, "") and "license" not in present:
        _add_member(LicenseNode(node_id=f"{gid}_graph_license", name=str(license)))
    if embargo not in (None, "") and "embargo" not in present:
        _add_member(EmbargoNode(node_id=f"{gid}_graph_embargo", name=str(embargo)))

    return root


def _migrate_legacy_graph_scope(graph) -> None:
    """One-shot legacy migration: documents produced before MIG1-A (post
    BUGFIX-CANVAS-IMPORT) carried the graph-scope author / licence / embargo as
    ``graph.data['author_name' | 'license' | 'embargo']`` fields. Materialise
    them into the DP-65 graph-scope nodes (shared :func:`materialize_graph_scope`)
    and drop the legacy fields. No-op when there is nothing legacy to migrate —
    files written by the IMP1 GraphML importer already carry the nodes.
    """
    data = getattr(graph, "data", None)
    if not isinstance(data, dict):
        return
    legacy = {k: data.get(k) for k in _LEGACY_GRAPH_SCOPE_FIELDS
              if data.get(k) not in (None, "")}
    if not legacy:
        return
    materialize_graph_scope(
        graph,
        author=legacy.get("author_name"),
        license=legacy.get("license"),
        embargo=legacy.get("embargo"),
    )
    # drop the legacy fields we consumed (the nodes are now the truth)
    for k in legacy:
        data.pop(k, None)


def import_emjson(filepath: str) -> Tuple[Graph, List[str]]:
    """Load a .em.json file. Returns (graph, warnings)."""
    with open(Path(filepath), encoding="utf-8") as f:
        doc = json.load(f)
    # the project folder is the file's: that is where proxies/ and readings/ live
    return parse_emjson(doc, project_root=str(Path(filepath).resolve().parent))
