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
from ..data_to_nodes import date_of, property_payload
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
#: how a file is held: a document's files, an RM's model (P67 / L19)
EDGE_LINKED_RESOURCE = "has_linked_resource"
#: unit → document (P70i): the campaign documents the units of the series
EDGE_HAS_DOCUMENTATION = "has_documentation"
#: epoch / document → RM (P138i): ``epoch → RM`` says the RM is the model of
#: that epoch, ``document → RM`` from which document the model comes. A unit
#: is VISIBLE in a model, it is not what an RM represents (MICRO-COL3, E.D.
#: 27 Dec 2026): ``unit → RM`` is read in older files and written by no tool
#: (connections 1.6.86, ``read_only_sources``; :mod:`s3dgraphy.visible_in`)
EDGE_HAS_RM = "has_representation_model"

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
    #: what the model became in the room (MICRO «il modello della serie»,
    #: E.D. 23 Dec 2026): ``"rm"`` when placed, ``"document"`` when not
    landing: Optional[str] = None
    placed: Optional[bool] = None
    document_id: Optional[str] = None
    rm_id: Optional[str] = None
    epoch_id: Optional[str] = None
    #: MICRO-COL1 · the judge's answer on the placement (``space_admission``):
    #: set by :func:`promote_model_to_rm`, ``None`` elsewhere
    admission: Optional[Dict[str, Any]] = None

    def as_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "message": self.message,
                "delta": self.delta.as_dict(), "model_id": self.model_id,
                "transform_id": self.transform_id, "gcp_set_id": self.gcp_set_id,
                "process_id": self.process_id, "warnings": list(self.warnings),
                "landing": self.landing, "placed": self.placed,
                "document_id": self.document_id, "rm_id": self.rm_id,
                "epoch_id": self.epoch_id, "admission": self.admission}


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
                               sensors: Optional[Dict[str, str]] = None,
                               subjects: Optional[Sequence[str]] = None,
                               acquired: Any = None,
                               document_name: Optional[str] = None,
                               epoch: Any = None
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

    **What the model becomes in the room** (MICRO «il modello della serie»,
    E.D. 23 Dec 2026, 18:55 and the correction of 20:15; on the four
    components of 24 Dec). Every reconstruction lands ONE campaign document
    (``node_type`` ``document``, the series: id from ``acquisition``, else
    from the photographs), with the photographs as its files
    (``has_linked_resource``, not sub-documents), ``acquired`` on it
    (``data.acquired``, and its date as ``data.absolute_time_start``) and
    every unit of ``subject``/``subjects`` pointing at it with
    ``has_documentation``. Then the fork, on PLACED (the four components
    measured, :attr:`RegistrationTransformNode.placed`):

    * placed → a representation model (``landing="rm"``):
      ``Document → has_representation_model → RM``, ``RM →
      has_linked_resource → model``, the placement on the model, and
      ``epoch`` (an existing EpochNode's id, or a payload ``{name,
      start_time, end_time?, id?}`` for a new one, see
      :func:`present_state_epoch`) ``→ has_representation_model → RM``.
      The units stay bound to the document (``has_documentation``): they are
      VISIBLE in the model, not what the RM represents — no ``unit →
      has_representation_model → RM`` (MICRO-COL3, E.D. 27 Dec 2026;
      :func:`s3dgraphy.visible_in.units_visible_in` reads them). The
      placement's id is :func:`placement_id` — the one
      :func:`promote_model_to_rm` gives the same placement (MICRO-COL3
      point 2);
    * not placed → the model stays a document (``landing="document"``): the
      glb is a file of the campaign document, no RM, no epoch, and no
      transform states a placement that is not there — a transform is written
      only when at least one component IS measured (a LiDAR scale is kept).
      It becomes an RM later with :func:`promote_model_to_rm`.

    The D7 is identical in both branches. The old ``unit →
    has_linked_resource → model`` shortcut is no longer written: the unit
    reaches the model through the document.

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
    measured = RegistrationTransformNode.MEASURED_ORIGINS
    placed = transform.placed
    # a transform is a sentence about a placement: written when the model is
    # placed, or when at least ONE component is measured (a LiDAR scale is a
    # fact); all arbitrary or unsaid, it would say nothing true and look like
    # a placement — the absence of the edge is the honest statement
    keep_transform = placed or any(o in measured for o in transform.origins.values())
    transform_id = None
    gcp_set_id = None
    if keep_transform:
        # placed: the id of WHAT is stated, as promote_model_to_rm makes it
        # (MICRO-COL3 point 2) — a placed landing and a promotion with the
        # same placement are one transform. Not placed (a LiDAR scale only):
        # the id it always had. Transforms already written keep theirs.
        transform_id = (placement_id(model_id, transform) if placed
                        else stable_id("registration", model_id, mode))
        transform.node_id = transform_id
        nodes.append(_payload(transform, author, at))
        edges.append(_edge(model_id, transform_id, EDGE_HAS_TRANSFORM))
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
                 **({"software": [tool_card]} if tool_card.get("name") else {}),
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

    # ── the campaign document, and what the model becomes ───────────────────
    units: List[str] = []
    for unit in ([subject] if subject else []) + list(subjects or []):
        unit = str(unit or "").strip()
        if unit and unit not in units:
            units.append(unit)
    acquired_value, acquired_start = _acquired(acquired)
    document_id = stable_id("campaign", acquisition or "|".join(sorted(inputs)))
    document = {"id": document_id, "node_type": "document",
                "name": (str(document_name).strip() if document_name
                         and str(document_name).strip()
                         else "Photogrammetric campaign"),
                "description": f"{count} photographs, one photogrammetric campaign",
                "data": {"created_by": author, "created_at": at}}
    if acquired_value is not None:
        document["data"]["acquired"] = acquired_value
        dated, tie = property_payload(document_id, acquired_start[:10])
        nodes.append(dated)
        edges.append(_edge(*tie))
    nodes.append(document)
    # the photographs are the document's files, not sub-documents (13 Nov)
    for ref in inputs:
        edges.append(_edge(document_id, ref, EDGE_LINKED_RESOURCE))
    for unit in units:
        edges.append(_edge(unit, document_id, EDGE_HAS_DOCUMENTATION))

    rm_id = epoch_id = None
    if placed:
        rm_id = rm_id_for(model_id)
        rm = {"id": rm_id, "node_type": "representation_model",
              "name": model["name"],
              "description": "placed photogrammetric model",
              "data": {"created_by": author, "created_at": at}}
        if acquired_value is not None:
            rm["data"]["acquired"] = acquired_value
        nodes.append(rm)
        edges.append(_edge(document_id, rm_id, EDGE_HAS_RM))
        edges.append(_edge(rm_id, model_id, EDGE_LINKED_RESOURCE))
        epoch_node = _epoch_payload(epoch, author, at)
        if isinstance(epoch_node, str):
            return PhotogrammetryDelta(ok=False, message=epoch_node)
        if epoch_node is not None:
            nodes.append(epoch_node)
            epoch_id = epoch_node["id"]
        elif epoch:
            epoch_id = str(epoch)
        if epoch_id:
            edges.append(_edge(epoch_id, rm_id, EDGE_HAS_RM))
        else:
            notes.append("placed, but no epoch was given: the representation "
                         "model is in no epoch yet")
    else:
        edges.append(_edge(document_id, model_id, EDGE_LINKED_RESOURCE))
        # the same words whatever the components say: which ones are not
        # measured is on the transform (placement_origins_of), and a note
        # that changed with them would be watching, which the library does not
        notes.append(
            "not placed: the model lands as a file of the campaign document, "
            "with no representation model and no epoch — it becomes one when "
            "somebody places it (promote_model_to_rm)")

    if mode == "local":
        notes.append(
            "local mode: the model is NOT georeferenced — assembling it beside "
            "an absolute model needs a re-registration, which is a new act")

    shape = ("georeferenced" if placed and transform.georeferenced
             else "placed" if placed else "not placed")
    return PhotogrammetryDelta(
        ok=True,
        message=(f"{count} photographs → a {shape} model ({model_id}), "
                 f"{'a representation model' if placed else 'a document'} "
                 f"in the room"),
        delta=Delta(nodes=nodes, edges=edges, author=author, process=process),
        model_id=model_id, transform_id=transform_id, gcp_set_id=gcp_set_id,
        process_id=process_id, warnings=notes,
        landing="rm" if placed else "document", placed=placed,
        document_id=document_id, rm_id=rm_id, epoch_id=epoch_id)


def placement_id(model_id: str, transform: RegistrationTransformNode) -> str:
    """The id of a placement of ``model_id``: what is STATED — the numbers,
    where each component comes from, the sensors — so the same placement
    written twice (a placed landing and a promotion, EMStudio and the node)
    is one node, and the same numbers with other origins another statement,
    not an overwrite (MICRO-COL1 point 4; MICRO-COL3 point 2)."""
    params = (transform.rotation, transform.translation, transform.scale, transform.crs)
    stated = tuple(sorted(transform.origins.items(), key=lambda kv: kv[0]))
    return stable_id("registration", model_id, "placed", repr(params),
                     repr(stated), repr(sorted(transform.sensors.items())))


def rm_id_for(model_id: str) -> str:
    """The id of the representation model of a produced model — the same at
    landing and at promotion, so the two converge on one node."""
    return stable_id("representation_model", model_id)


def _acquired(raw: Any):
    """``(value for data.acquired, its start as a string)`` — an instant, a
    date, or ``{start, end}`` (an interval collapsing to its start when the
    two are equal). ``(None, None)`` when nothing was said."""
    if raw is None or raw == "" or raw == {}:
        return None, None
    if isinstance(raw, dict):
        start = str(raw.get("start") or "").strip()
        end = str(raw.get("end") or "").strip()
        if not start:
            return None, None
        if not end or end == start:
            return start, start
        return {"start": start, "end": end}, start
    text = str(raw).strip()
    return (text, text) if text else (None, None)


def _year(text: Optional[str]) -> Optional[int]:
    import re
    found = re.match(r"\s*(-?\d{1,4})", str(text or ""))
    return int(found.group(1)) if found else None


def _epoch_payload(epoch: Any, author: Optional[str], at: Optional[str]) -> Any:
    """``epoch`` as a node to write (a dict given), ``None`` (an id, or
    nothing), or the refusal's words (a str)."""
    if not isinstance(epoch, dict):
        return None
    if epoch.get("node_type") == "EpochNode":
        # a node payload already (what present_state_epoch hands back): its
        # start lives in data, as em.json keeps it
        epoch = {**(epoch.get("data") or {}), "id": epoch.get("id"),
                 "name": epoch.get("name"), "description": epoch.get("description")}
    name = str(epoch.get("name") or "").strip()
    start = epoch.get("start_time")
    if not name or not isinstance(start, (int, float)):
        return ("a new epoch needs a name and a numeric start_time (a year): "
                f"got {epoch!r}")
    data: Dict[str, Any] = {"start_time": start}
    if isinstance(epoch.get("end_time"), (int, float)):
        data["end_time"] = epoch["end_time"]
    data.update({"created_by": author, "created_at": at})
    return {"id": str(epoch.get("id") or stable_id("epoch", name, start)),
            "node_type": "EpochNode", "name": name,
            "description": str(epoch.get("description") or ""), "data": data}


#: the name of the epoch a survey of today is put in when the room has none
#: that covers its date (E.D. 23 Dec 2026: «una foto scattata nel 2026 è la
#: migliore rappresentazione del 2026»)
PRESENT_STATE = "Stato attuale"


def present_state_epoch(graph: Any, acquired: Any) -> Dict[str, Any]:
    """The epoch a model acquired at ``acquired`` is shown in.

    The first EpochNode of ``graph`` whose ``[start_time, end_time]`` covers
    the YEAR of the acquisition (an open end covers every year after its
    start) → ``{epoch_id, node: None, created: False}``. None does → a new
    «Stato attuale» starting at that year, as a payload to write → ``{epoch_id,
    node, created: True}``. No date at all → ``{epoch_id: None, node: None,
    created: False}``: an epoch is not invented from nothing. A reading; the
    graph is not touched.
    """
    _value, start = _acquired(acquired)
    year = _year(start)
    if year is None:
        return {"epoch_id": None, "node": None, "created": False}
    for node in list(getattr(graph, "nodes", None) or []):
        if getattr(node, "node_type", None) != "EpochNode":
            continue
        data = getattr(node, "data", None) or {}
        lo = getattr(node, "start_time", None)
        hi = getattr(node, "end_time", None)
        lo = data.get("start_time") if lo is None else lo
        hi = data.get("end_time") if hi is None else hi
        try:
            lo = float(lo) if lo not in (None, "") else None
            hi = float(hi) if hi not in (None, "") else None
        except (TypeError, ValueError):
            continue
        if lo is None:
            continue
        if lo <= year and (hi is None or year <= hi):
            return {"epoch_id": node.node_id, "node": None, "created": False}
    node = _epoch_payload({"name": PRESENT_STATE, "start_time": year,
                           "description": f"the state of the place as surveyed from {start[:10]}"},
                          None, None)
    node["data"] = {"start_time": year}
    return {"epoch_id": node["id"], "node": node, "created": True}


def promote_model_to_rm(graph: Any, *, transform: Optional[RegistrationTransformNode],
                        document_id: Optional[str] = None,
                        model_id: Optional[str] = None,
                        author: Optional[str] = None, at: Optional[str] = None,
                        epoch: Any = None,
                        gcp_set: Optional[GCPSetNode] = None) -> PhotogrammetryDelta:
    """A document-model becomes a representation model, placed by whoever
    places it (MICRO «il modello della serie», E.D. 23 Dec 2026: «diventa RM
    dopo, a mano, quando qualcuno lo scala e lo colloca nello Spazio»).

    ``document_id`` is the campaign document the model is a file of; the model
    (``model_id``) is found from it when not given — its one 3D resource. The
    ``transform`` is the placement, and the one judge decides
    (:func:`s3dgraphy.photogrammetry.admission.space_admission`, MICRO-COL1):
    in a georeferenced study all four components measured (``control`` or
    ``prior``); in a study that is not georeferenced the scale and the
    levelling measured, the orientation and the position measured or
    DECLARED ``arbitrary`` — a local system, legitimate (E.D., 26 Dec 2026).
    Otherwise the promotion is refused, naming the components and the system.
    A placement by hand declares what it rests on (a measured distance is a
    ``prior``, ``sensors={"scale": "measured_distance"}``). An RM admitted in
    a local system is not «placed» (``placed`` false in the answer,
    :func:`is_placed` false): it is in a local system; ``admission`` carries
    the judge's answer.

    Writes ``Document → has_representation_model → RM``, ``RM →
    has_linked_resource → model``, ``model → has_registration_transform →
    transform`` (a NEW transform: an earlier one stays, moving a model is
    provenance), and the epoch: ``epoch`` (an id, or a payload as in
    :func:`build_photogrammetry_delta`) or, when not given,
    :func:`present_state_epoch` on the document's acquisition date. The RM's
    id is :func:`rm_id_for` — the one a placed landing gives. A delta to
    apply: the graph is not touched. The transform's id is
    :func:`placement_id`, made from its numbers AND its origins and sensors:
    the same placement written twice (by EMStudio and by the node, or by a
    placed landing and a promotion) is the same node and the same RM, and a
    second application changes nothing.

    No unit is bound to the RM (MICRO-COL3, E.D. 27 Dec 2026: «RM si lega
    solo alla sua epoca e l'US è visibile in un modello»; this undoes the
    series binding of MICRO-COL2). The units of the series keep what they
    had — ``unit → has_documentation → document`` and, where it is,
    ``unit → has_linked_resource → model`` — and nothing is removed:
    :func:`s3dgraphy.visible_in.units_visible_in` reads them.
    """
    def no(message: str) -> PhotogrammetryDelta:
        return PhotogrammetryDelta(ok=False, message=message)

    if transform is None:
        return no("no placement was given: a representation model is a model "
                  "placed in the world, and without a transform there is none")
    from .admission import space_admission
    admission = space_admission(graph, transform=transform)
    if admission["verdict"] != "admitted":
        out = no(f"this placement does not let the model into the Space: "
                 f"{admission['message']}. Declare what each component rests "
                 f"on, or leave it a document")
        out.admission = admission
        return out
    edges_all = _edges(graph)
    if document_id is None and model_id is not None:
        for edge in edges_all:
            if (getattr(edge, "edge_type", None) == EDGE_LINKED_RESOURCE
                    and getattr(edge, "edge_target", None) == model_id
                    and getattr(_node(graph, edge.edge_source), "node_type", None) == "document"):
                document_id = edge.edge_source
                break
    doc = _node(graph, document_id) if document_id else None
    if doc is None or getattr(doc, "node_type", None) != "document":
        return no(f"{document_id!r} is not a document of this graph")
    if model_id is None:
        found = [e.edge_target for e in edges_all
                 if getattr(e, "edge_type", None) == EDGE_LINKED_RESOURCE
                 and e.edge_source == document_id
                 and (getattr(_node(graph, e.edge_target), "data", None) or {}
                      ).get("resource_type") == "3d_model"]
        if len(found) != 1:
            return no(f"the document {document_id!r} holds {len(found)} 3D "
                      f"models: say which one (model_id)")
        model_id = found[0]
    if _node(graph, model_id) is None:
        return no(f"{model_id!r} is not a node of this graph")
    if transform.crs and gcp_set is not None and gcp_set.crs not in (None, transform.crs):
        return no("the control set and the placement name two different frames")

    ddata = getattr(doc, "data", None) or {}
    acquired = ddata.get("acquired") or date_of(graph, doc)
    rm_id = rm_id_for(model_id)
    model_node = _node(graph, model_id)
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    notes: List[str] = []
    if _node(graph, rm_id) is None:
        rm = {"id": rm_id, "node_type": "representation_model",
              "name": str(getattr(model_node, "name", "") or rm_id),
              "description": ("placed photogrammetric model"
                              if admission["placement"] == "placed" else
                              "photogrammetric model in a local system"),
              "data": {"created_by": author, "created_at": at}}
        if acquired:
            rm["data"]["acquired"] = acquired
        nodes.append(rm)
    edges.append(_edge(document_id, rm_id, EDGE_HAS_RM))
    edges.append(_edge(rm_id, model_id, EDGE_LINKED_RESOURCE))

    # the id says WHAT is stated — the numbers and where each component comes
    # from — so the same placement written twice (by EMStudio and by the
    # node) is one node, and a placement with the same numbers but other
    # origins is another statement, not an overwrite (MICRO-COL1 point 4)
    transform_id = placement_id(model_id, transform)
    transform.node_id = transform_id
    nodes.append(_payload(transform, author, at))
    edges.append(_edge(model_id, transform_id, EDGE_HAS_TRANSFORM))
    gcp_set_id = None
    if gcp_set is not None:
        gcp_set_id = gcp_set.node_id
        nodes.append(_payload(gcp_set, author, at))
        edges.append(_edge(transform_id, gcp_set_id, EDGE_HAS_GCP_SET))

    epoch_id = None
    if epoch is None:
        chosen = present_state_epoch(graph, acquired)
        epoch_id = chosen["epoch_id"]
        if chosen["node"] is not None:
            node = dict(chosen["node"])
            node["data"] = {**node["data"], "created_by": author, "created_at": at}
            nodes.append(node)
    else:
        payload = _epoch_payload(epoch, author, at)
        if isinstance(payload, str):
            return no(payload)
        if payload is not None:
            nodes.append(payload)
            epoch_id = payload["id"]
        else:
            epoch_id = str(epoch)
    if epoch_id:
        edges.append(_edge(epoch_id, rm_id, EDGE_HAS_RM))
    else:
        notes.append("the document has no acquisition date: the representation "
                     "model is in no epoch yet")

    return PhotogrammetryDelta(
        ok=True,
        message=(f"{model_id} placed: a representation model of {document_id}"
                 if admission["placement"] == "placed" else
                 f"{model_id} in a local system: a representation model of "
                 f"{document_id}"),
        delta=Delta(nodes=nodes, edges=edges, author=author),
        model_id=model_id, transform_id=transform_id, gcp_set_id=gcp_set_id,
        warnings=notes, landing="rm",
        placed=admission["placement"] == "placed", document_id=document_id,
        rm_id=rm_id, epoch_id=epoch_id, admission=admission)


# ── readings, for the consumers ──────────────────────────────────────────────

def series_units(graph: Any, document_id: Optional[str],
                 model_id: Optional[str] = None) -> List[str]:
    """The units of the series a model belongs to (MICRO-COL2, E.D. 27 Dec
    2026). Since MICRO-COL3 nothing is WRITTEN from it — a unit is visible
    in a model, it is not bound to its RM — and the reading is absorbed by
    :func:`s3dgraphy.visible_in.units_visible_in` (which adds the
    annotations and the old ``unit → RM``); kept for its callers.

    Two readings, one series:

    * ``unit → has_documentation → document`` — the shape a landing writes
      (:func:`build_photogrammetry_delta`, its ``subject``/``subjects``): any
      source, as the promotion always read it;
    * ``unit → has_linked_resource → model`` — the series as StratiField
      writes it (a resource linked to its units, no document in between, the
      shortcut a landing no longer writes): only a stratigraphic unit,
      because a document, an extractor, a shape or an RM link resources too.

    In edge order, each once; a unit named by an edge and absent from the
    graph is not written (said, never invented). A reading.
    """
    from ..nodes.stratigraphic_node import StratigraphicNode
    out: List[str] = []
    for edge in _edges(graph):
        kind = getattr(edge, "edge_type", None)
        source = getattr(edge, "edge_source", None)
        target = getattr(edge, "edge_target", None)
        if document_id and kind == EDGE_HAS_DOCUMENTATION and target == document_id:
            pass
        elif (model_id and kind == EDGE_LINKED_RESOURCE and target == model_id
              and isinstance(_node(graph, source), StratigraphicNode)):
            pass
        else:
            continue
        if source not in out and _node(graph, source) is not None:
            out.append(source)
    return out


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

    ``model_id`` may also be the campaign DOCUMENT or the representation
    model that holds the model (MICRO «il modello della serie», 23 Dec 2026):
    the products are then read through the resources it
    ``has_linked_resource`` — the thread a projection follows after a restart,
    without remembering the job.
    """
    out: List[Dict[str, Any]] = []
    edges = _edges(graph)
    produced = {getattr(e, "edge_target", None) for e in edges
                if getattr(e, "edge_type", None) == EDGE_HAD_OUTPUT}
    targets = {model_id}
    if model_id not in produced:
        targets = {getattr(e, "edge_target", None) for e in edges
                   if getattr(e, "edge_type", None) == EDGE_LINKED_RESOURCE
                   and getattr(e, "edge_source", None) == model_id} & produced
    for edge in edges:
        if (getattr(edge, "edge_type", None) != EDGE_HAD_OUTPUT
                or getattr(edge, "edge_target", None) not in targets):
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

    It reads the transform it is given. Which transform a model's state is
    read on is the placement IN FORCE, the last added
    (:func:`s3dgraphy.geometry.registration.registration_in_force`, decision
    of E.D., 25 Dec 2026): :func:`is_metric` and :func:`is_placed` read only
    that one; the older ones are provenance.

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


def _in_force(graph: Any, model_id: str) -> Any:
    from ..geometry.registration import registration_in_force
    return registration_in_force(graph, model_id)


def is_placed(graph: Any, model_id: str) -> bool:
    """Is this model PLACED («collocato»)? True when its placement IN FORCE
    has all four components measured — scale, levelling, orientation and
    position each ``control`` or ``prior``, declared or deduced.

    In force is the LAST ADDED (decision of E.D., 25 Dec 2026), the one
    :func:`s3dgraphy.geometry.registration.registration_of` reads: the latest
    birth stamp (``created_at``), then the order of the file. The older
    placements stay as provenance and say nothing about now: a model placed by
    control points and then placed again with an arbitrary position is not
    placed. One placement, not a sum: two solutions of two halves do not make
    one. False when a component is ``arbitrary``, when nobody declared it, and
    when the model has no placement. Placed is not georeferenced: four priors
    can place a model in a frame with no name. A reading, not a check.
    """
    t = _in_force(graph, model_id)
    if t is None:
        return False
    measured = RegistrationTransformNode.MEASURED_ORIGINS
    origins = placement_origins_of(graph, t.node_id)
    return all(o in measured for o in origins.values())


def is_metric(graph: Any, model_id: str) -> bool:
    """Is this model metric? True when its placement IN FORCE has a measured
    scale (``control`` or ``prior``, declared or deduced).

    In force is the LAST ADDED (decision of E.D., 25 Dec 2026), as in
    :func:`is_placed`: a model placed with control points and then placed
    again with a scale nobody knows is NOT metric any more — the old
    placement stays as provenance, it does not lend its scale to the new one.
    False when the scale is ``arbitrary``, when nobody declared it, and when
    the model has no placement at all. A reading, not a check: nothing here
    warns or refuses — what to do with a non-metric model beside a metric one
    is the assembling tool's decision.
    """
    t = _in_force(graph, model_id)
    if t is None:
        return False
    return scale_origin_of(graph, t.node_id) in RegistrationTransformNode.METRIC_SCALE_ORIGINS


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
