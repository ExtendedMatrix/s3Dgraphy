"""`create_geometry_proxy` — one proxy, as a property with its provenance.

Same discipline as `annotation/paradata.py`, and for the same reasons:
deterministic `uuid5` ids so a re-send converges instead of duplicating, and an
edge guard that refuses to write a relation nobody can name rather than letting
`add_edge` degrade one to `generic_connection`.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from ..graph import Graph
from ..nodes.combiner_node import CombinerNode
from ..nodes.extractor_node import ExtractorNode
from ..nodes.property_node import PropertyNode
from ..resources.files import add_resource
from ..nodes.semantic_shape_node import SemanticShapeNode
from ..nodes.stratigraphic_node import StratigraphicNode
from ..data_to_nodes import set_author

#: Frozen namespace for this module's deterministic ids.
_GEOM_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://w3id.org/em/geometry")

#: The qualia type. Registered in em_qualia_types.json (spatial), which is where
#: its CIDOC mapping lives — not here.
GEOMETRY_PROPERTY_TYPE = "geometry"

_EDGE_HAS_PROPERTY = "has_property"
_EDGE_HAS_SEMANTIC_SHAPE = "has_semantic_shape"
_EDGE_HAS_DATA_PROVENANCE = "has_data_provenance"
_EDGE_EXTRACTED_FROM = "extracted_from"
_EDGE_COMBINES = "combines"
_EDGE_HAS_LINKED_RESOURCE = "has_linked_resource"

#: The resource type of a proxy's .glb — one of ``ResourceNode.RESOURCE_TYPES``,
#: recorded in the resource's ``url_type`` (the field those types live in, and
#: the one the RDF projection carries as ``crm:P2_has_type``).
PROXY_RESOURCE_TYPE = "proxy_model"


def proxy_resource_id(shape_id: str) -> str:
    """The ResourceNode holding the .glb of the shape `shape_id` — one per shape.

    Shared by :func:`create_geometry_proxy` and the load-time migration of a
    shape's legacy ``url`` (:func:`.migrate.migrate_shape_urls`), so a proxy
    written today and one migrated from an old file land on the same node.
    """
    return _stable_id(f"proxy-resource|{shape_id}")


def linked_proxy_resources(graph: Graph, shape_id: str) -> List[Any]:
    """The ``proxy_model`` resources the shape reaches with has_linked_resource."""
    out = []
    for edge in graph.edges:
        if edge.edge_source == shape_id and edge.edge_type == _EDGE_HAS_LINKED_RESOURCE:
            node = graph.find_node_by_id(edge.edge_target)
            data = getattr(node, "data", None) or {}
            if getattr(node, "node_type", None) == "resource" and PROXY_RESOURCE_TYPE in (
                    data.get("url_type"), data.get("resource_type")):
                out.append(node)
    return out


def is_pose_only(graph: Graph, shape_id: str, *, edges: Optional[Sequence[Any]] = None) -> bool:
    """The SemanticShape carries a POSE and no geometry (MICRO-COL5, E.D.
    27 Dec 2026): ``data.transform`` and nothing else — no convex shape, no
    sphere, no legacy url, no resource linked.

    It is the position of an INSTANCE: a unit moved (US12b ``changed_from``
    US12) has its own place, while the geometry stays ONE and is read along
    the chain (``geometry_from`` of
    :func:`s3dgraphy.spatiotemporal.epoch_instances`). A shape with neither a
    geometry nor a transform is an empty shape, not a pose: False, as for an
    unknown id. A removed link or resource does not count. ``edges``: the
    edges that leave the shape, when the caller has them indexed."""
    from ..dissemination import is_removed_edge, is_removed_node
    shape = graph.find_node_by_id(shape_id)
    if shape is None or getattr(shape, "node_type", None) != "semantic_shape":
        return False
    data = getattr(shape, "data", None) or {}
    if not isinstance(data.get("transform"), dict) or not data["transform"]:
        return False
    if any(data.get(k) or getattr(shape, k, None) for k in ("convexshapes", "spheres", "url")):
        return False
    for edge in (graph.edges if edges is None else edges):
        if edge.edge_source == shape_id and edge.edge_type == _EDGE_HAS_LINKED_RESOURCE \
                and not is_removed_edge(edge):
            node = graph.find_node_by_id(edge.edge_target)
            if node is not None and not is_removed_node(node):
                return False
    return True


def link_proxy_resource(graph: Graph, shape_id: str, url: str, *,
                        author: Optional[str] = None,
                        name: Optional[str] = None) -> Dict[str, Any]:
    """Make the shape reach its .glb through a ``proxy_model`` resource.

    ``SemanticShape ──has_linked_resource──▶ ResourceNode(url, url_type proxy_model)``:
    the hinge a Representation Model uses for its bytes (P67), so "where is
    the file of this 3D thing" has one answer for RMs and proxies alike. The
    resource says nothing about residency or checksum: a project-relative path
    is a reference until somebody promotes it (DP-76).

    Returns ``{resource_id, edge_id, created}``. Idempotent.
    """
    resource_id = proxy_resource_id(shape_id)
    created = False
    if graph.find_node_by_id(resource_id) is None:
        add_resource(graph, resource_id=resource_id,
                     name=name or url.rsplit("/", 1)[-1] or url,
                     kind=PROXY_RESOURCE_TYPE, files=[{"path": url}] if url else [])
        if author:
            set_author(graph, resource_id, author)
        created = True
    edge_id = _stable_id(f"edge|{shape_id}|{_EDGE_HAS_LINKED_RESOURCE}|{resource_id}")
    if graph.find_edge_by_id(edge_id) is None:
        graph.add_edge(edge_id, shape_id, resource_id, _EDGE_HAS_LINKED_RESOURCE)
        created = True
    return {"resource_id": resource_id, "edge_id": edge_id, "created": created}


@dataclass
class GeometryProxyResult:
    """The ids of the proxy chain, and what did not line up."""

    property_id: str
    shape_id: str
    unit_id: str
    #: the ``proxy_model`` resource holding the .glb (when the payload is a url)
    resource_id: Optional[str] = None
    extractor_ids: List[str] = field(default_factory=list)
    combiner_id: Optional[str] = None
    edge_ids: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    created: bool = False

    def as_dict(self) -> Dict[str, Any]:
        return {
            "property_id": self.property_id,
            "shape_id": self.shape_id,
            "unit_id": self.unit_id,
            "resource_id": self.resource_id,
            "extractor_ids": list(self.extractor_ids),
            "combiner_id": self.combiner_id,
            "edge_ids": list(self.edge_ids),
            "warnings": list(self.warnings),
            "created": self.created,
        }


def _stable_id(key: str) -> str:
    return str(uuid.uuid5(_GEOM_NAMESPACE, key))


def _shape_key(shape: Dict[str, Any]) -> str:
    """The identity of a PAYLOAD: what geometry it carries.

    A `.glb` is identified by its url; inline numbers by the numbers. Two calls
    with the same hulls therefore land on the same SemanticShape instead of
    piling up copies of the same volume.
    """
    url = (shape.get("url") or "").strip()
    if url:
        return f"url|{url}"
    convex = shape.get("convexshapes") or []
    spheres = shape.get("spheres") or []
    return "inline|" + repr([[round(float(v), 6) for v in part] for part in convex]) \
           + "|" + repr([[round(float(v), 6) for v in s] for s in spheres])


def _ensure_edge(graph: Graph, source_id: str, target_id: str, edge_type: str,
                 result: GeometryProxyResult) -> None:
    """One edge, or a warning — never a `generic_connection`. See the twin of
    this function in `annotation/paradata.py` for the reasoning."""
    source = graph.find_node_by_id(source_id)
    target = graph.find_node_by_id(target_id)
    if source is None or target is None:
        result.warnings.append(
            f"geometry proxy: cannot create '{edge_type}' — an endpoint is missing")
        return
    if not graph.validate_connection(source.node_type, target.node_type, edge_type):
        result.warnings.append(
            f"geometry proxy: '{edge_type}' is not allowed from "
            f"{type(source).__name__} to {type(target).__name__}; the edge was "
            f"NOT created")
        return
    edge_id = _stable_id(f"edge|{source_id}|{edge_type}|{target_id}")
    result.edge_ids.append(edge_id)
    if graph.find_edge_by_id(edge_id) is not None:
        return
    graph.add_edge(edge_id, source_id, target_id, edge_type)
    result.created = True


def create_geometry_proxy(
    graph: Graph,
    unit_id: str,
    shape: Dict[str, Any],
    extractor_sources: Optional[Sequence[str]] = None,
    author: Optional[str] = None,
    name: Optional[str] = None,
) -> GeometryProxyResult:
    """Build the geometry proxy of a unit: a property, its payload, its sources.

    Args:
        graph: the graph to write into.
        unit_id: the US/USV the geometry belongs to.
        shape: the payload — ``{"url": "...glb"}`` or
            ``{"convexshapes": [[x,y,z, …], …], "spheres": [[x,y,z,r], …]}``.
            A url is NOT stored on the shape: it becomes a ``proxy_model``
            ResourceNode the shape reaches with ``has_linked_resource``, as a
            Representation Model reaches its bytes. Hulls and spheres stay in
            the shape's data.
        extractor_sources: the ids this geometry was read FROM — a Document, or
            an AnnotationRegion (a 2D annotation, once spatialised, is geometric
            evidence). One source → one extractor; several → several extractors
            joined by a combiner, which is what "synthesised from two sources"
            means in EM and needs no new mechanism.
        author: recorded as `data.author` on the created nodes.
        name: the property's label; defaults to "geometry".

    Returns:
        :class:`GeometryProxyResult`.

    Raises:
        ValueError: if `shape` carries no geometry at all. A proxy with no
            payload is not a proxy — and writing an empty SemanticShape would put
            a shape in the graph that claims a volume nobody described.
    """
    if not isinstance(shape, dict):
        raise ValueError(f"shape must be a dict, got {type(shape).__name__}")
    if not (shape.get("url") or shape.get("convexshapes") or shape.get("spheres")):
        raise ValueError(
            "a geometry proxy needs a payload: a url (.glb) or convexshapes/spheres")

    shape_id = _stable_id(f"shape|{_shape_key(shape)}")
    # The PROPERTY is identified by the unit it belongs to and the payload it
    # carries: re-sending the same geometry for the same unit is the same
    # property, while a different hull is a different assertion about the unit.
    property_id = _stable_id(f"geometry|{unit_id}|{shape_id}")

    result = GeometryProxyResult(property_id=property_id, shape_id=shape_id,
                                 unit_id=unit_id)

    unit = graph.find_node_by_id(unit_id)
    if unit is None:
        result.warnings.append(
            f"geometry proxy: unit '{unit_id}' is not in the graph; the property "
            f"and its payload are created but not attached to a unit")
    elif not isinstance(unit, StratigraphicNode):
        result.warnings.append(
            f"geometry proxy: '{unit_id}' is a {type(unit).__name__}, not a "
            f"stratigraphic unit; a geometry belongs to a unit, so has_property "
            f"was not created")

    # ── the payload ──────────────────────────────────────────────────────────
    if graph.find_node_by_id(shape_id) is None:
        node = SemanticShapeNode(
            node_id=shape_id,
            name=name or f"{unit_id} geometry",
            # `type` is SemanticShape's own enum, and 'proxy' is exactly what
            # this payload is — the word now names the ROLE of the carrier, not
            # a standalone node kind (see the datamodel's re-read of the field).
            type="proxy",
            convexshapes=[list(part) for part in (shape.get("convexshapes") or [])],
            spheres=[list(s) for s in (shape.get("spheres") or [])],
        )
        graph.add_node(node)
        if author:
            set_author(graph, node, author)
        result.created = True

    # ── the property ─────────────────────────────────────────────────────────
    if graph.find_node_by_id(property_id) is None:
        prop = PropertyNode(
            node_id=property_id,
            name=name or GEOMETRY_PROPERTY_TYPE,
            # The value is a REFERENCE, not the numbers: the payload lives in the
            # SemanticShape, and copying it into the value would be a second copy
            # of the geometry free to drift from the first.
            value=shape_id,
            property_type=GEOMETRY_PROPERTY_TYPE,
        )
        graph.add_node(prop)
        if author:
            set_author(graph, prop, author)
        result.created = True

    url = str(shape.get("url") or "").strip()
    if url:
        linked = link_proxy_resource(graph, shape_id, url, author=author)
        result.resource_id = linked["resource_id"]
        result.edge_ids.append(linked["edge_id"])
        result.created = result.created or linked["created"]

    _ensure_edge(graph, property_id, shape_id, _EDGE_HAS_SEMANTIC_SHAPE, result)
    if unit is not None and isinstance(unit, StratigraphicNode):
        _ensure_edge(graph, unit_id, property_id, _EDGE_HAS_PROPERTY, result)

    # ── the provenance: the ordinary chain, not a special case ───────────────
    sources = [s for s in (extractor_sources or []) if s]
    for source_id in sources:
        if graph.find_node_by_id(source_id) is None:
            result.warnings.append(
                f"geometry proxy: source '{source_id}' is not in the graph; no "
                f"extractor was created for it")
            continue
        extractor_id = _stable_id(f"extractor|{property_id}|{source_id}")
        if graph.find_node_by_id(extractor_id) is None:
            extractor = ExtractorNode(
                node_id=extractor_id,
                name=f"geometry from {getattr(graph.find_node_by_id(source_id), 'name', source_id)}",
                description="geometric evidence read from a source",
            )
            graph.add_node(extractor)
            if author:
                set_author(graph, extractor, author)
            result.created = True
        _ensure_edge(graph, extractor_id, source_id, _EDGE_EXTRACTED_FROM, result)
        result.extractor_ids.append(extractor_id)

    if len(result.extractor_ids) > 1:
        # More than one source means somebody decided how they combine — that
        # decision is the CombinerNode, and the property hangs off it. With a
        # single source there is nothing to combine, so no combiner is minted:
        # an inference node standing between one extractor and one property
        # would assert a reasoning step nobody performed.
        combiner_id = _stable_id(f"combiner|{property_id}")
        if graph.find_node_by_id(combiner_id) is None:
            combiner = CombinerNode(
                node_id=combiner_id,
                name=f"{name or 'geometry'} synthesis",
                description="synthesis of several geometric readings",
            )
            graph.add_node(combiner)
            if author:
                set_author(graph, combiner, author)
            result.created = True
        result.combiner_id = combiner_id
        for extractor_id in result.extractor_ids:
            _ensure_edge(graph, combiner_id, extractor_id, _EDGE_COMBINES, result)
        _ensure_edge(graph, property_id, combiner_id, _EDGE_HAS_DATA_PROVENANCE,
                     result)
    elif result.extractor_ids:
        _ensure_edge(graph, property_id, result.extractor_ids[0],
                     _EDGE_HAS_DATA_PROVENANCE, result)

    return result
