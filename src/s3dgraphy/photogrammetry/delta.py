"""build_photogrammetry_delta — what a reconstruction MEANS, without an engine.

This is the semantic contract of the photogrammetric act, and it is deliberately
ignorant of how the act was performed. Give it what was true when the engine
stopped — these files went in, this model came out, it is placed like this, and
here is the control set if there was one — and it emits the DTC provenance:

1. **a model exists** — a ``ResourceNode`` with its URL and its digest, so
   anybody can check they got the same bytes;
2. **it came from somewhere** — a ``crmdig:D7`` process whose inputs are the
   photographs' acquisition (or the photographs), carrying whatever the caller
   knows about the tool;
3. **it is placed** — a ``RegistrationTransformNode`` the model points at and,
   in absolute mode, the ``GCPSetNode`` that transform was solved from.

**The two modes are two SHAPES, and that invariant lives here.**
``absolute`` = a transform with a CRS that ``has_gcp_set`` points at; ``local`` =
a transform with a scale and *no* CRS and no control set — scaled and oriented in
a site frame, honestly not georeferenced; no transform at all = nobody placed it.
Re-registering later is a NEW process producing a NEW transform: the old one
stays, because moving a model is provenance.

**Why the engine is not here.** s3Dgraphy is the semantic library — Extended
Matrix, the property graph, the CIDOC mapping. Driving a REST API, polling a task
queue and unzipping an archive are none of those things: they are node-side
plumbing, and they live in StratiGraph Server (``app/nodeodm_client.py``,
``app/photogrammetry.py``). A second engine — COLMAP, MicMac, Aïoli — is a second
driver calling this same function, which is the point of putting the meaning on
this side of the line. Nothing in this module imports a socket, and nothing in it
names an engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from ..contract.core import Delta, stable_id
from ..nodes.georeferencing_node import GCPSetNode, RegistrationTransformNode

#: the two shapes, named. `local` is the default because it is the one that is
#: always available: a phone with LiDAR, or a scale bar in frame, needs nobody to
#: have surveyed anything yet.
MODES = ("local", "absolute")

#: the edge a model points at its placement by
EDGE_HAS_TRANSFORM = "has_registration_transform"
#: the edge a placement points at the evidence it was solved from
EDGE_HAS_GCP_SET = "has_gcp_set"
#: the DTC edges — the core's, not re-declared
EDGE_HAD_INPUT = "dtc_had_input"
EDGE_HAD_OUTPUT = "dtc_had_output"
EDGE_DERIVED_FROM = "dtc_derived_from"
#: how a produced model is linked to what it is a model OF
EDGE_LINKED_RESOURCE = "has_linked_resource"

#: the process axis of the DTC vocabulary (em_visual_rules.json → dtc_kinds)
PROCESS_KIND = "photogrammetry"
#: the output axis, for the model resource
MODEL_KIND = "mesh"

#: the ROLES of the secondary products of the act (MICRO fotogrammetria, E.D.
#: 23 Dec 2026), declared on DTCProcessNode.properties.products in the node
#: datamodel: ``mesh`` the bare uncompressed mesh one projects onto, ``cameras``
#: the position and orientation of the shots (in any format: the media type
#: says which), ``point_cloud`` the dense cloud, ``archive`` everything the
#: engine handed back, in one file. A new role is a datamodel bump, not a
#: free string: a consumer looks a product up by its role.
PRODUCT_ROLES = ("mesh", "cameras", "point_cloud", "archive")

#: where the scale of a placement comes from — the node's own tuple
SCALE_ORIGINS = RegistrationTransformNode.SCALE_ORIGINS

#: the four components of a placement (MICRO «gli stati della collocazione»,
#: E.D. 24 Dec 2026) — scale, levelling (X/Y), orientation (Z, north),
#: position — each with an origin among :data:`SCALE_ORIGINS`
PLACEMENT_COMPONENTS = RegistrationTransformNode.COMPONENTS
#: what a ``prior`` may say it comes from — the node's own tuple
PRIOR_SENSORS = RegistrationTransformNode.PRIOR_SENSORS


@dataclass
class ProducedModel:
    """The model, as facts that are already true when this is called.

    ``checksum`` is the content reference (``sha256:…``) and it is required: a
    resource in a shared graph that points at bytes nobody can verify is the one
    thing the asset layer exists to prevent. ``url`` may be omitted, in which
    case the checksum is the locator — that is a resident asset, reached through
    the store that holds it.
    """

    checksum: str
    url: Optional[str] = None
    media_type: Optional[str] = None
    residency: str = "resident"
    name: Optional[str] = None
    #: normally derived from the digest, so the same bytes are the same node
    node_id: Optional[str] = None

    def identifier(self) -> str:
        if self.node_id:
            return str(self.node_id)
        return f"model.{self.checksum.split(':')[-1][:12]}"


@dataclass
class ProducedOutput:
    """A SECONDARY product of the act — made for machines, not for readers.

    The bare mesh a trace is projected onto, the cameras that project it: the
    same act made them as it made the model, so they are recorded ON that act
    (``data.products`` of the crmdig:D7) and not as resources of the room —
    nobody consults them, they must not appear among the sources nor in the
    resources panel. The same four facts as the model: the digest (required,
    the locator when there is no ``url``), the media type, the residency.
    """

    role: str
    checksum: str
    url: Optional[str] = None
    media_type: Optional[str] = None
    residency: str = "resident"
    #: the file's own name, when it helps a person tell two of a role apart
    name: Optional[str] = None

    def as_record(self) -> Dict[str, Any]:
        record: Dict[str, Any] = {"role": self.role, "checksum": self.checksum,
                                  "url": self.url or self.checksum,
                                  "media_type": self.media_type,
                                  "residency": self.residency or "resident"}
        if self.name:
            record["name"] = self.name
        return record


def sort_products(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The canonical order of an act's products: by role as
    :data:`PRODUCT_ROLES` lists them, then by digest. The same act declares
    the same list whatever order the caller found the files in, and RDF —
    which has no order — gives it back the same."""
    def key(r: Dict[str, Any]):
        role = r.get("role")
        rank = PRODUCT_ROLES.index(role) if role in PRODUCT_ROLES else len(PRODUCT_ROLES)
        return (rank, str(role), str(r.get("checksum") or ""))
    return sorted(records, key=key)


def _products(raw: Optional[Sequence[Any]]) -> Any:
    """The products as records, or the refusal's words (a str)."""
    out: List[Dict[str, Any]] = []
    seen = set()
    for item in raw or []:
        if isinstance(item, dict):
            item = ProducedOutput(
                role=str(item.get("role") or ""),
                checksum=str(item.get("checksum") or item.get("sha256") or ""),
                url=item.get("url"), media_type=item.get("media_type"),
                residency=item.get("residency") or "resident",
                name=item.get("name"))
        if not isinstance(item, ProducedOutput):
            return (f"a product is a ProducedOutput or a record, not a "
                    f"{type(item).__name__}")
        if item.role not in PRODUCT_ROLES:
            return (f"a product's role is one of {PRODUCT_ROLES}, not "
                    f"{item.role!r}: a consumer looks a product up by its role")
        if not str(item.checksum or "").strip():
            return (f"the {item.role} product has no checksum: bytes nobody "
                    f"can verify are not a product of the act")
        key = (item.role, item.checksum)
        if key in seen:
            continue
        seen.add(key)
        out.append(item.as_record())
    return sort_products(out)


@dataclass
class PhotogrammetryDelta:
    """The provenance to apply, or the reason there is none."""

    ok: bool
    message: str
    delta: Delta = field(default_factory=Delta)
    model_id: Optional[str] = None
    transform_id: Optional[str] = None
    gcp_set_id: Optional[str] = None
    process_id: Optional[str] = None
    warnings: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "message": self.message,
                "delta": self.delta.as_dict(), "model_id": self.model_id,
                "transform_id": self.transform_id, "gcp_set_id": self.gcp_set_id,
                "process_id": self.process_id, "warnings": list(self.warnings)}


def build_photogrammetry_delta(*,
                               input_resources: Sequence[str],
                               output_model: ProducedModel,
                               transform: Optional[RegistrationTransformNode] = None,
                               gcp_set: Optional[GCPSetNode] = None,
                               author: Optional[str] = None,
                               mode: str = "local",
                               acquisition: Optional[str] = None,
                               subject: Optional[str] = None,
                               tool: Optional[Dict[str, Any]] = None,
                               image_count: Optional[int] = None,
                               at: Optional[str] = None,
                               warnings: Optional[Sequence[str]] = None,
                               products: Optional[Sequence[Any]] = None,
                               scale_origin: Optional[str] = None,
                               origins: Optional[Dict[str, str]] = None,
                               sensors: Optional[Dict[str, str]] = None
                               ) -> PhotogrammetryDelta:
    """The DTC provenance of one reconstruction, as a delta somebody applies.

    ``input_resources`` are the photographs' resource ids. ``acquisition``, when
    given, is the ``crmdig:D12`` they arrived as: it becomes the process's single
    input, because "this model comes from the March cluster" is ONE input and not
    two hundred, and that is the reason the serial node exists at all. Without it
    each photograph is named individually AND gets the file-to-file
    ``dtc_derived_from`` shortcut — the shortcut runs between files, and a batch
    is an event.

    ``tool`` is whatever the caller knows about what performed the act
    (``{"name": …, "version": …, …}``). It is passed through verbatim and is the
    ONLY place an engine's name appears in the graph — this function does not
    know one.

    Refuses rather than writes a graph that would lie:

    * an unknown ``mode`` — the two shapes are the design, not a free string;
    * ``mode="absolute"`` with no control set, with one the bundle cannot solve
      (fewer than three observed points), or with one that names no CRS;
    * a control set in ``local`` mode — the graph would claim evidence for a
      registration that did not happen;
    * a ``transform`` whose CRS disagrees with the mode, which is the same lie
      arriving by a different door;
    * no inputs, or an output with no checksum.

    ``products`` (optional) are the act's SECONDARY products —
    :class:`ProducedOutput` or records ``{role, checksum, url?, media_type?,
    residency?, name?}`` — written on the event as ``data.products``, never as
    nodes. Without them the delta is what it always was. A product with a role
    outside :data:`PRODUCT_ROLES`, or with no checksum, is refused.

    ``scale_origin`` declares where the transform's scale comes from (one of
    :data:`SCALE_ORIGINS`). Absolute mode is ``control`` and writes it; local
    mode is ``prior`` or ``arbitrary`` (bare ODM: ``arbitrary``), and left out
    it stays undeclared — read as «I don't know», never as metric. Refused when
    the shape cannot support it (``control`` with no control set, anything but
    ``control`` with one) or when a caller's transform declares another.

    ``origins`` (MICRO «gli stati della collocazione», 24 Dec 2026) declares the
    origin of the other components — ``{"levelling": …, "orientation": …,
    "position": …}`` (``"scale"`` too, the same as ``scale_origin``) — under the
    same rules: absolute mode writes ``control`` on all four, local mode never
    ``control``, a caller's transform that says otherwise is refused, and an
    unsaid one stays unsaid. ``sensors`` says which sensor a ``prior`` comes
    from (``{"scale": "lidar"}``, keys of :data:`PRIOR_SENSORS`); refused on
    anything but a prior.

    The author is NOT defaulted. A writing act without one is refused by
    :func:`s3dgraphy.contract.core.invoke`, and the delta carries whatever it was
    given so that refusal fires where it belongs.
    """
    notes: List[str] = list(warnings or [])

    if mode not in MODES:
        return PhotogrammetryDelta(
            ok=False, message=f"unknown mode {mode!r}: it is one of {MODES}")
    if mode == "absolute":
        if gcp_set is None:
            return PhotogrammetryDelta(
                ok=False,
                message="absolute mode needs ground control points: without "
                        "them there is nothing to register against, and a model "
                        "in an unnamed frame must not be labelled georeferenced")
        if not gcp_set.solvable:
            return PhotogrammetryDelta(
                ok=False,
                message=f"this control set has fewer than "
                        f"{GCPSetNode.MINIMUM_POINTS} observed points: a "
                        f"similarity is not determined by it")
        if gcp_set.crs is None:
            return PhotogrammetryDelta(
                ok=False,
                message="this control set names no CRS: absolute registration "
                        "into an unnamed frame is a local frame with extra steps")
    elif gcp_set is not None:
        return PhotogrammetryDelta(
            ok=False,
            message="control points were given but the mode is 'local': the "
                    "graph would record evidence that registered nothing. Say "
                    "mode='absolute'.")

    origins = dict(origins or {})
    for key in origins:
        if key not in PLACEMENT_COMPONENTS:
            return PhotogrammetryDelta(
                ok=False,
                message=f"unknown component {key!r} of a placement: the "
                        f"components are {PLACEMENT_COMPONENTS}")
    if origins.get("scale") is not None:
        if scale_origin is not None and scale_origin != origins["scale"]:
            return PhotogrammetryDelta(
                ok=False,
                message=f"scale_origin {scale_origin!r} and origins['scale'] "
                        f"{origins['scale']!r}: one placement has one scale")
        scale_origin = origins["scale"]
    resolved: Dict[str, Optional[str]] = {}
    for component in PLACEMENT_COMPONENTS[1:]:
        origin = origins.get(component)
        if origin is not None and origin not in SCALE_ORIGINS:
            return PhotogrammetryDelta(
                ok=False,
                message=f"unknown {component}_origin {origin!r}: it is one of "
                        f"{SCALE_ORIGINS}, or left out when nobody knows")
        declared = getattr(transform, f"{component}_origin", None) if transform else None
        if declared is not None and origin is not None and declared != origin:
            return PhotogrammetryDelta(
                ok=False,
                message=f"the transform says its {component} comes from "
                        f"{declared!r} and the call says {origin!r}: one "
                        f"placement has one {component}")
        origin = origin or declared
        if mode == "absolute":
            if origin not in (None, RegistrationTransformNode.SCALE_CONTROL):
                return PhotogrammetryDelta(
                    ok=False,
                    message=f"absolute mode takes its {component} from the "
                            f"control points: {component}_origin is 'control', "
                            f"not {origin!r}")
            origin = RegistrationTransformNode.SCALE_CONTROL
        elif origin == RegistrationTransformNode.SCALE_CONTROL:
            return PhotogrammetryDelta(
                ok=False,
                message=f"{component}_origin 'control' in local mode: there is "
                        f"no control set for the {component} to come from. A "
                        f"sensor or a known measure is 'prior'; neither is "
                        f"'arbitrary'.")
        resolved[component] = origin

    if scale_origin is not None and scale_origin not in SCALE_ORIGINS:
        return PhotogrammetryDelta(
            ok=False,
            message=f"unknown scale_origin {scale_origin!r}: it is one of "
                    f"{SCALE_ORIGINS}, or left out when nobody knows")
    if transform is not None and transform.scale_origin is not None:
        if scale_origin is not None and scale_origin != transform.scale_origin:
            return PhotogrammetryDelta(
                ok=False,
                message=f"the transform says its scale comes from "
                        f"{transform.scale_origin!r} and the call says "
                        f"{scale_origin!r}: one placement has one scale")
        scale_origin = transform.scale_origin
    if mode == "absolute":
        if scale_origin not in (None, RegistrationTransformNode.SCALE_CONTROL):
            return PhotogrammetryDelta(
                ok=False,
                message=f"absolute mode takes its scale from the control "
                        f"points: scale_origin is 'control', not {scale_origin!r}")
        scale_origin = RegistrationTransformNode.SCALE_CONTROL
    elif scale_origin == RegistrationTransformNode.SCALE_CONTROL:
        return PhotogrammetryDelta(
            ok=False,
            message="scale_origin 'control' in local mode: there is no control "
                    "set for the scale to come from. A LiDAR or a scale bar is "
                    "'prior'; neither is 'arbitrary'.")

    product_records = _products(products)
    if isinstance(product_records, str):
        return PhotogrammetryDelta(ok=False, message=product_records)

    inputs = [str(r) for r in (input_resources or []) if str(r).strip()]
    if not inputs and not acquisition:
        return PhotogrammetryDelta(
            ok=False,
            message="no inputs: a reconstruction that came from nothing is not "
                    "provenance, it is an assertion")
    if not (output_model and str(output_model.checksum or "").strip()):
        return PhotogrammetryDelta(
            ok=False,
            message="the produced model has no checksum: a resource pointing at "
                    "bytes nobody can verify is what the asset layer exists to "
                    "prevent")

    # ── the model ────────────────────────────────────────────────────────────
    model_id = output_model.identifier()
    model = {
        "id": model_id, "node_type": "resource",
        "name": output_model.name or f"model {model_id}",
        "data": {"url": output_model.url or output_model.checksum,
                 "checksum": output_model.checksum,
                 "residency": output_model.residency or "resident",
                 "media_type": output_model.media_type,
                 "resource_type": "3d_model",
                 "dtc_kind": MODEL_KIND,
                 "created_by": author, "created_at": at},
    }
    nodes: List[Dict[str, Any]] = [model]
    edges: List[Dict[str, Any]] = []

    # ── the placement ────────────────────────────────────────────────────────
    expected_crs = gcp_set.crs if mode == "absolute" and gcp_set else None
    if transform is None:
        transform = RegistrationTransformNode(
            "registration",
            name=("Registration (absolute)" if expected_crs
                  else "Registration (site frame)"),
            crs=expected_crs, scale_origin=scale_origin,
            description=("solved from ground control points" if expected_crs
                         else "scaled and oriented in a site-local frame"))
    elif bool(transform.crs) != bool(expected_crs):
        # the invariant, enforced at the other door: a caller that solved its own
        # transform cannot smuggle a georeferenced one into local mode, nor an
        # unreferenced one into absolute
        return PhotogrammetryDelta(
            ok=False,
            message=(f"the transform names {'a CRS' if transform.crs else 'no CRS'} "
                     f"but the mode is {mode!r}: in absolute mode a transform "
                     f"lands the model in a NAMED frame, and in local mode it "
                     f"must not claim to"))

    if scale_origin is not None and transform.scale_origin is None:
        transform.scale_origin = scale_origin
        transform.data["scale_origin"] = scale_origin
    for component, origin in resolved.items():
        if origin is not None and getattr(transform, f"{component}_origin", None) is None:
            setattr(transform, f"{component}_origin", origin)
            transform.data[f"{component}_origin"] = origin
    if sensors or transform.sensors:
        merged = dict(transform.sensors)
        for component, sensor in (sensors or {}).items():
            if merged.get(component) not in (None, sensor):
                return PhotogrammetryDelta(
                    ok=False,
                    message=f"the transform says its {component} prior is "
                            f"{merged[component]!r} and the call says "
                            f"{sensor!r}: one prior has one sensor")
            merged[component] = sensor
        try:
            transform._set_sensors(merged)
        except Exception as exc:  # GeoreferencingError: said, not raised
            return PhotogrammetryDelta(ok=False, message=str(exc))
    transform_id = stable_id("registration", model_id, mode)
    transform.node_id = transform_id
    nodes.append(_payload(transform, author, at))
    edges.append(_edge(model_id, transform_id, EDGE_HAS_TRANSFORM))

    gcp_set_id = None
    if gcp_set is not None:
        gcp_set_id = gcp_set.node_id
        nodes.append(_payload(gcp_set, author, at))
        edges.append(_edge(transform_id, gcp_set_id, EDGE_HAS_GCP_SET))

    # ── the genesis ──────────────────────────────────────────────────────────
    # The id is derived from what the act IS, so a retry after a dropped
    # connection converges on one event instead of two.
    event_inputs = [acquisition] if acquisition else list(inputs)
    process_id = stable_id("photogrammetry", model_id, *sorted(event_inputs))
    count = image_count if image_count is not None else len(inputs)
    tool_card = dict(tool or {})
    process = {
        "id": process_id, "node_type": "dtc_process",
        "name": (f"{tool_card['name']} reconstruction" if tool_card.get("name")
                 else "photogrammetric reconstruction"),
        "description": f"{count} photographs → {model['name']}",
        "data": {"dtc_kind": PROCESS_KIND,
                 "tool": tool_card,
                 "mode": mode,
                 "image_count": count,
                 "created_by": author, "created_at": at},
    }
    if product_records:
        process["data"]["products"] = product_records
    edges.append(_edge(process_id, model_id, EDGE_HAD_OUTPUT))
    for ref in event_inputs:
        edges.append(_edge(process_id, ref, EDGE_HAD_INPUT))
    if not acquisition:
        for ref in inputs:
            edges.append(_edge(model_id, ref, EDGE_DERIVED_FROM))

    if subject:
        edges.append(_edge(subject, model_id, EDGE_LINKED_RESOURCE))

    if mode == "local":
        notes.append(
            "local mode: the model is scaled and oriented in a site frame and "
            "is NOT georeferenced — assembling it beside an absolute model needs "
            "a re-registration, which is a new act")

    return PhotogrammetryDelta(
        ok=True,
        message=(f"{count} photographs → a "
                 f"{'georeferenced' if transform.georeferenced else 'locally scaled'} "
                 f"model ({model_id})"),
        delta=Delta(nodes=nodes, edges=edges, author=author, process=process),
        model_id=model_id, transform_id=transform_id, gcp_set_id=gcp_set_id,
        process_id=process_id, warnings=notes)


# ── readings, for the consumers ──────────────────────────────────────────────

def _edges(graph: Any) -> List[Any]:
    return list(getattr(graph, "edges", None) or [])


def _node(graph: Any, node_id: str) -> Any:
    finder = getattr(graph, "find_node_by_id", None)
    return finder(node_id) if finder else None


def model_products(graph: Any, model_id: str,
                   role: Optional[str] = None) -> List[Dict[str, Any]]:
    """The secondary products of the act that produced ``model_id``.

    Given the model, the reconstruction's other outputs — the bare mesh, the
    cameras — as their records (``role``, ``checksum``, ``url``, ``media_type``,
    ``residency``, ``name?``) plus ``process_id``, the act they were read on:
    the graph remembers what produced them, so a consumer does not have to
    remember the job. ``role`` filters. Empty when the model has no recorded
    genesis or its genesis declared no product.
    """
    out: List[Dict[str, Any]] = []
    for edge in _edges(graph):
        if (getattr(edge, "edge_type", None) != EDGE_HAD_OUTPUT
                or getattr(edge, "edge_target", None) != model_id):
            continue
        process_id = getattr(edge, "edge_source", None)
        process = _node(graph, process_id)
        data = getattr(process, "data", None) or {}
        for record in data.get("products") or []:
            if not isinstance(record, dict):
                continue
            if role is not None and record.get("role") != role:
                continue
            out.append({**record, "process_id": process_id})
    return out


def scale_origin_of(graph: Any, transform_id: str) -> Optional[str]:
    """Where the scale of this placement comes from — declared, or deduced.

    The declaration (``data.scale_origin``) wins. A transform written before it
    existed is read by its shape: one that ``has_gcp_set`` points at a control
    set is ``control`` — unless it says it was fitted WITHOUT the scale
    (``data.scaled`` false, a registration by points that kept the model's own
    scale: then the control gave no scale). Otherwise ``None`` — «I don't
    know», which no reader may take for metric.
    """
    return placement_origins_of(graph, transform_id)["scale"]


def placement_origins_of(graph: Any, transform_id: str) -> Dict[str, Optional[str]]:
    """Where each component of this placement comes from — ``{scale,
    levelling, orientation, position}`` → ``control`` · ``prior`` ·
    ``arbitrary`` · ``None`` (MICRO «gli stati della collocazione», 24 Dec
    2026).

    The declaration (``data.<component>_origin``) wins. Undeclared, the shape
    is read as :func:`scale_origin_of` reads it: a transform that
    ``has_gcp_set`` points at a control set took every component from it
    (the scale only when it was fitted with one). Otherwise ``None``.
    """
    out: Dict[str, Optional[str]] = {c: None for c in PLACEMENT_COMPONENTS}
    node = _node(graph, transform_id)
    if node is None:
        return out
    data = getattr(node, "data", None) or {}
    controlled = None
    for component in PLACEMENT_COMPONENTS:
        declared = getattr(node, f"{component}_origin", None) or data.get(f"{component}_origin")
        if declared in SCALE_ORIGINS:
            out[component] = declared
            continue
        if controlled is None:
            controlled = any(
                getattr(edge, "edge_type", None) == EDGE_HAS_GCP_SET
                and getattr(edge, "edge_source", None) == transform_id
                for edge in _edges(graph))
        if not controlled:
            continue
        if component == "scale" and data.get("scaled") is False:
            continue
        out[component] = RegistrationTransformNode.SCALE_CONTROL
    return out


def is_placed(graph: Any, model_id: str) -> bool:
    """Is this model PLACED («collocato»)? True when ONE of its placements has
    all four components measured — scale, levelling, orientation and position
    each ``control`` or ``prior``, declared or deduced.

    One placement, not a sum: two solutions of two halves do not make one.
    False when a component is ``arbitrary``, when nobody declared it, and when
    the model has no placement. Placed is not georeferenced: four priors can
    place a model in a frame with no name. A reading, not a check.
    """
    measured = RegistrationTransformNode.MEASURED_ORIGINS
    for edge in _edges(graph):
        if (getattr(edge, "edge_type", None) == EDGE_HAS_TRANSFORM
                and getattr(edge, "edge_source", None) == model_id):
            origins = placement_origins_of(graph, getattr(edge, "edge_target", None))
            if all(o in measured for o in origins.values()):
                return True
    return False


def is_metric(graph: Any, model_id: str) -> bool:
    """Is this model metric? True when one of its placements has a measured
    scale (``control`` or ``prior``, declared or deduced).

    False when the scale is ``arbitrary``, when nobody declared it, and when
    the model has no placement at all. A reading, not a check: nothing here
    warns or refuses — what to do with a non-metric model beside a metric one
    is the assembling tool's decision.
    """
    for edge in _edges(graph):
        if (getattr(edge, "edge_type", None) == EDGE_HAS_TRANSFORM
                and getattr(edge, "edge_source", None) == model_id):
            origin = scale_origin_of(graph, getattr(edge, "edge_target", None))
            if origin in RegistrationTransformNode.METRIC_SCALE_ORIGINS:
                return True
    return False


# ── small helpers ────────────────────────────────────────────────────────────

def _payload(node: Any, author: Optional[str], at: Optional[str]) -> Dict[str, Any]:
    payload = node.to_dict()
    payload["node_type"] = payload.pop("type")
    data = dict(payload.get("data") or {})
    data.setdefault("created_by", author)
    data.setdefault("created_at", at)
    payload["data"] = data
    return payload


def _edge(source: str, target: str, edge_type: str) -> Dict[str, Any]:
    return {"id": f"{source}__{edge_type}__{target}", "source": source,
            "target": target, "edge_type": edge_type}
