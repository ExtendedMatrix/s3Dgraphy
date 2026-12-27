"""GCPSetNode + RegistrationTransformNode — how a model got into the world.

A photogrammetric model comes out of the engine in *some* frame. Which frame,
and by what right, is not a property of the mesh: it is a **measurement** and a
**solution**, and both are facts somebody made and somebody else may have to
check. So they are nodes, not fields on the model.

Two classes, because they answer two different questions and fail in two
different ways:

* :class:`GCPSetNode` — the CONTROL: for each point, where it was seen (which
  photograph, which pixel) and where it is in the world (coordinates + CRS +
  uncertainty). This is the *evidence*. It can exist before any model does, and
  it survives being re-used by a second reconstruction.
* :class:`RegistrationTransformNode` — the SOLUTION: the 7-parameter similarity
  (rotation, translation, scale) that the bundle adjustment settled on, with its
  residuals. This is what the model is placed by, and it is the thing that gets
  REPLACED when better coordinates arrive — the old one staying in the graph,
  historicised, because "we moved it in March" is provenance.

**The two modes the design turns on** (EM_design_photogrammetry-pipeline §5) are
visible in the graph's SHAPE, not in a flag somebody has to read:

* **absolute** — a GCP set with known world coordinates → a transform that
  ``has_gcp_set`` points at. Registered, and you can see what registered it.
* **local** — a LiDAR/scale-bar prior only → a transform with ``scale`` solved
  and no GCP set, and ``crs`` left None. Scaled and oriented in a site-local
  frame, *honestly not georeferenced*. Re-registering later is a NEW process
  producing a NEW transform, never an edit of this one.

A model with no transform at all is a model nobody placed. That is also a true
sentence, and the absence says it.
"""

from typing import Any, Dict, List, Optional

from .base_node import Node


class GeoreferencingError(ValueError):
    """A control set or a transform that would be a lie if it were stored."""


class GCPSetNode(Node):
    """The ground control points a registration was (or will be) solved from.

    ``points`` is a list of dicts, one per control point::

        {"id": "gcp01",
         "world": [x, y, z],            # in `crs`
         "observations": [{"image": "IMG_0042.JPG", "pixel": [1234.5, 987.0]}],
         "uncertainty": 0.012}          # metres, optional

    Validated on construction, and the validation is the point: a control point
    with no world coordinate is not a control point, and a set of two is not a
    set the bundle can solve (three non-collinear is the minimum the design
    states). Both are refused HERE rather than discovered by an engine an hour
    into a job.

    ``crs`` may be ``None`` — that is the honest value for a site-local grid
    whose EPSG code does not exist. It is not the same as absent: a caller that
    means WGS84 says so.

    ``control`` says WHAT the points are (dev30, E.D. 2 Oct 2026, D7):
    ``ground_control_points`` (the default — surveyed places seen in the
    photographs) or ``camera_positions`` — the GPS positions of the cameras
    themselves, each point a photograph (``image``) with no pixel observation,
    because the camera is where the photograph was taken from, not something
    seen in it. A set of camera positions is a weaker control than ground
    control (a drone's GPS can be tens of metres off), and it is said, never
    hidden: ``accuracy_m`` is the accuracy the project records for the cameras,
    and ``validate`` warns «georeferenced only by camera GPS». It is solvable
    with three positions.
    """

    node_type = "gcp_set"

    #: below this a similarity is not determined — three non-collinear points
    MINIMUM_POINTS = 3

    #: what the points of a set are (D7, dev30)
    GROUND_CONTROL = "ground_control_points"
    CAMERA_POSITIONS = "camera_positions"
    CONTROLS = (GROUND_CONTROL, CAMERA_POSITIONS)

    def __init__(self, node_id: str, name: str = "Ground control points",
                 points: Optional[List[Dict[str, Any]]] = None,
                 crs: Optional[str] = None,
                 description: str = "",
                 data: Optional[Dict[str, Any]] = None,
                 control: Optional[str] = None,
                 accuracy_m: Optional[float] = None):
        super().__init__(node_id=node_id, name=name, description=description)
        self.data = dict(data or {})
        control = control or self.data.get("control") or self.GROUND_CONTROL
        if control not in self.CONTROLS:
            raise GeoreferencingError(
                f"control {control!r}: a set is {self.GROUND_CONTROL} or "
                f"{self.CAMERA_POSITIONS}")
        self.control = control
        if control != self.GROUND_CONTROL:
            self.data["control"] = control
        if accuracy_m is None:
            accuracy_m = self.data.get("accuracy_m")
        if accuracy_m is not None:
            self.data["accuracy_m"] = float(accuracy_m)
        self.points = self._validate(points or [])
        self.crs = crs.strip() if isinstance(crs, str) and crs.strip() else None
        self.data["points"] = self.points
        self.data["crs"] = self.crs

    @staticmethod
    def _validate(points: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        clean: List[Dict[str, Any]] = []
        for index, raw in enumerate(points):
            if not isinstance(raw, dict):
                raise GeoreferencingError(
                    f"control point {index} is a {type(raw).__name__}, not a "
                    f"record: a GCP is an id, a place and where it was seen")
            pid = str(raw.get("id") or "").strip()
            if not pid:
                raise GeoreferencingError(
                    f"control point {index} has no id: two points nobody can "
                    f"tell apart cannot be matched to their observations")
            world = raw.get("world")
            if (not isinstance(world, (list, tuple)) or len(world) != 3
                    or not all(isinstance(c, (int, float)) for c in world)):
                raise GeoreferencingError(
                    f"control point {pid!r} has no world coordinate [x, y, z]: "
                    f"a point without one controls nothing")
            observations = raw.get("observations") or []
            for obs in observations:
                if not isinstance(obs, dict) or not str(obs.get("image") or "").strip():
                    raise GeoreferencingError(
                        f"an observation of {pid!r} names no image: a pixel "
                        f"without a photograph cannot be re-measured")
                pixel = obs.get("pixel")
                if (not isinstance(pixel, (list, tuple)) or len(pixel) != 2
                        or not all(isinstance(c, (int, float)) for c in pixel)):
                    raise GeoreferencingError(
                        f"an observation of {pid!r} on {obs.get('image')!r} has "
                        f"no [x, y] pixel")
            entry: Dict[str, Any] = {"id": pid, "world": [float(c) for c in world],
                     "observations": [
                         {"image": str(o["image"]).strip(),
                          "pixel": [float(o["pixel"][0]), float(o["pixel"][1])]}
                         for o in observations]}
            if raw.get("uncertainty") is not None:
                entry["uncertainty"] = float(raw["uncertainty"])
            if str(raw.get("image") or "").strip():
                # a camera position: the photograph it is the position OF
                entry["image"] = str(raw["image"]).strip()
            # MICRO-INGRESSO-ASSET-1 · a point placed ON THE MODEL (clicked in
            # a 3D view, or a marker a photogrammetry program exported): where
            # it is in the model's own frame. With ``world`` it is a PAIR, and
            # a rototranslation is solved from pairs
            # (s3dgraphy.geometry.registration.fit_points)
            local = raw.get("local")
            if local is not None:
                if (not isinstance(local, (list, tuple)) or len(local) != 3
                        or not all(isinstance(c, (int, float)) for c in local)):
                    raise GeoreferencingError(
                        f"control point {pid!r}: its place on the model is "
                        f"[x, y, z], not {local!r}")
                entry["local"] = [float(c) for c in local]
            if raw.get("excluded"):
                # kept in the set, left out of the fit (its residual still said)
                entry["excluded"] = True
            clean.append(entry)
        return clean

    @property
    def solvable(self) -> bool:
        """Enough points, each seen at least once, for a similarity to exist.

        Reported, never enforced at construction: a set being assembled in the
        field is incomplete for a while, and refusing to store it would be
        refusing the working state. The RUNNER is where it becomes a refusal.
        """
        if self.control == self.CAMERA_POSITIONS:
            # each camera is its own observation: where the photograph was
            # taken from
            return len(self.points) >= self.MINIMUM_POINTS
        # an excluded point is kept in the set and left out of the fit, however
        # many photographs it was seen on (MICRO-CAP1: a disabled marker)
        seen = [p for p in self.points if not p.get("excluded")
                and (p.get("observations") or p.get("local"))]
        return len(seen) >= self.MINIMUM_POINTS

    def add_observation(self, point_id: str, image: str, pixel: Any) -> Dict[str, Any]:
        """Where a point of the set was SEEN: on photograph ``image`` at
        ``pixel`` [x, y] (MICRO «gli stati della collocazione», 24 Dec 2026: a
        set is born from a survey with names and coordinates, and the
        observations on the photographs are added after). Validated as at
        construction; the same observation twice is one. Returns the point."""
        pid = str(point_id or "").strip()
        point = next((p for p in self.points if p["id"] == pid), None)
        if point is None:
            raise GeoreferencingError(
                f"no control point {pid!r} in this set: an observation of a "
                f"point the survey did not measure controls nothing")
        image = str(image or "").strip()
        if not image:
            raise GeoreferencingError(
                f"an observation of {pid!r} names no image: a pixel without a "
                f"photograph cannot be re-measured")
        if (not isinstance(pixel, (list, tuple)) or len(pixel) != 2
                or not all(isinstance(c, (int, float)) for c in pixel)):
            raise GeoreferencingError(
                f"an observation of {pid!r} on {image!r} has no [x, y] pixel")
        obs = {"image": image, "pixel": [float(pixel[0]), float(pixel[1])]}
        if obs not in point["observations"]:
            point["observations"].append(obs)
        self.data["points"] = self.points
        return point

    def gcp_list(self, *, crs: Optional[str] = None) -> str:
        """The set as ODM's ``gcp_list.txt`` — the one format the engine reads.

        First line is the CRS (a proj string or ``EPSG:xxxx``); each following
        line is ``x y z pixel_x pixel_y image_name [gcp_label]``. Generated from
        the same payload the graph holds, so the file an engine saw and the
        record a reader sees cannot drift. An ``excluded`` point is not
        written: the engine must not be registered on it.
        """
        header = crs or self.crs
        if not header:
            raise GeoreferencingError(
                "a gcp_list.txt needs a CRS on its first line: this set has "
                "none, which means it is a local grid — pass one explicitly if "
                "the engine should treat it as absolute")
        lines = [header]
        for point in self.points:
            if point.get("excluded"):
                continue
            x, y, z = point["world"]
            for obs in point["observations"]:
                px, py = obs["pixel"]
                lines.append(f"{x} {y} {z} {px} {py} {obs['image']} {point['id']}")
        return "\n".join(lines) + "\n"

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.node_id, "type": self.node_type, "name": self.name,
                "description": self.description, "data": self.data}


class RegistrationTransformNode(Node):
    """The similarity that places a model — 7 parameters and what they cost.

    ``rotation`` is a 3×3 row-major matrix, ``translation`` an [x, y, z],
    ``scale`` a positive float. ``rms`` and ``residuals`` are the quality of the
    fit: a transform without them is a claim without an error bar, which is why
    they are stored beside it rather than in a log file nobody keeps.

    ``crs`` is the frame the model lands IN. ``None`` means a site-local frame —
    the mode (b) of the design — and that is a different sentence from "we do
    not know", which is what an absent transform says.

    ``scale_origin`` says WHERE THE SCALE COMES FROM (MICRO fotogrammetria,
    E.D. 23 Dec 2026): ``control`` (ground control points — the scale of the
    world coordinates), ``prior`` (a LiDAR, a scale bar: a measured length with
    no frame) or ``arbitrary`` (neither: the bundle resolved the scale at will —
    bare ODM without control, where one unit was about two metres at Ilici).
    It is orthogonal to the two shapes: ``absolute`` is always ``control``,
    ``local`` is ``prior`` or ``arbitrary``. ``None`` = not declared, which is
    read as «I don't know», never as metric. Declared, never watched: what to
    do with a model that is not metric beside one that is is the assembling
    tool's decision (:func:`s3dgraphy.photogrammetry.is_metric`).

    **The four components** (MICRO «gli stati della collocazione», E.D. 24 Dec
    2026). The scale is one of FOUR things a placement fixes, and each comes
    from somewhere of its own: the ``scale``, the ``levelling`` (the rotations
    about X and Y — which way is up), the ``orientation`` (the rotation about
    Z — where the north is) and the ``position`` (X, Y, Z). Each has its
    origin, ``<component>_origin``, one of :attr:`ORIGINS`: ``control`` (ground
    control points), ``prior`` (a sensor or a known measure) or ``arbitrary``;
    absent = «I don't know». ``scale_origin`` is the scale component, as it was.
    A ``prior`` may say WHICH sensor, ``<component>_sensor``, one of
    :attr:`PRIOR_SENSORS` (a LiDAR, the gravity of an IMU, a compass, a GNSS, a
    measured distance, three points of a horizontal plane picked on the model
    for the levelling) — the detail is optional, and it is refused on anything
    but a prior. A sensor that measures only some components
    (:attr:`SENSOR_COMPONENTS`: ``three_point_level`` is the levelling's) said
    on another one is kept, and the judge signals it. A LiDAR scan is in scale and nothing else: ``scale_origin
    prior`` (sensor ``lidar``), the other three ``arbitrary`` or unsaid. A
    placement whose four origins are all measured (control or prior) PLACES the
    model (:attr:`placed`, :func:`s3dgraphy.photogrammetry.is_placed`) — which
    is not the same as georeferenced: four priors may place a model in a frame
    with no name. The terms are the SKOS module em-placement (ExtendedMatrix
    vocabularies).

    **The placement in force** (decision of E.D., 25 Dec 2026). A model may
    carry several transforms: placing it again adds a new one, and the old
    stay as provenance, never edited. Only ONE is in force — the LAST ADDED,
    the one :func:`s3dgraphy.geometry.registration.registration_of` reads: the
    latest birth stamp (``created_at``), then the order of the file. Whether a
    model is metric or placed is read on that one only; an older placement
    does not lend its scale or its components to a newer one. Declared, not
    watched: no warning, no check.

    **Who placed it, and when.** No field of its own: they are the birth
    stamps every Node carries — ``created_by`` (em:createdBy, an ORCID iD) and
    ``created_at`` (prov:generatedAtTime) — which the photogrammetry delta and
    EMStudio write on every transform, since a placement is born once and
    never edited.
    """

    node_type = "registration_transform"

    #: where the scale of a placement comes from (MICRO fotogrammetria, 23 Dec 2026)
    SCALE_CONTROL = "control"
    SCALE_PRIOR = "prior"
    SCALE_ARBITRARY = "arbitrary"
    SCALE_ORIGINS = (SCALE_CONTROL, SCALE_PRIOR, SCALE_ARBITRARY)
    #: the origins whose scale is a measured one
    METRIC_SCALE_ORIGINS = (SCALE_CONTROL, SCALE_PRIOR)

    #: the four components of a placement, each with its own origin (MICRO «gli
    #: stati della collocazione», 24 Dec 2026): scale; levelling, the rotations
    #: about X and Y; orientation, the rotation about Z (the north); position
    COMPONENTS = ("scale", "levelling", "orientation", "position")
    #: the origins of any component — the scale's three
    ORIGINS = SCALE_ORIGINS
    #: the origins that are a measure, of any component
    MEASURED_ORIGINS = METRIC_SCALE_ORIGINS
    #: what a ``prior`` may say it comes from (keys of em-placement).
    #: ``three_point_level`` (MICRO-COL2, E.D. 27 Dec 2026): three points of a
    #: horizontal plane picked on the model give its levelling («messa in
    #: piano»)
    PRIOR_SENSORS = ("lidar", "imu_gravity", "compass", "gnss", "measured_distance",
                     "three_point_level")
    #: the sensors that measure only SOME components (MICRO-COL2): said on
    #: another component the sensor is kept and the prior is still a prior,
    #: but the judge signals it (``sensor_not_for_component``,
    #: :func:`s3dgraphy.photogrammetry.admission.space_admission`). A sensor
    #: not listed here may detail any component.
    SENSOR_COMPONENTS = {"three_point_level": ("levelling",)}

    def __init__(self, node_id: str, name: str = "Registration",
                 rotation: Optional[List[List[float]]] = None,
                 translation: Optional[List[float]] = None,
                 scale: float = 1.0,
                 crs: Optional[str] = None,
                 rms: Optional[float] = None,
                 residuals: Optional[Dict[str, float]] = None,
                 description: str = "",
                 data: Optional[Dict[str, Any]] = None,
                 scale_origin: Optional[str] = None,
                 levelling_origin: Optional[str] = None,
                 orientation_origin: Optional[str] = None,
                 position_origin: Optional[str] = None,
                 sensors: Optional[Dict[str, str]] = None):
        super().__init__(node_id=node_id, name=name, description=description)
        self.data = dict(data or {})
        given = {"scale": scale_origin, "levelling": levelling_origin,
                 "orientation": orientation_origin, "position": position_origin}
        for component in self.COMPONENTS:
            origin = given[component]
            if origin is None:
                origin = self.data.get(f"{component}_origin")
            if isinstance(origin, str):
                origin = origin.strip() or None
            if origin is not None and origin not in self.ORIGINS:
                raise GeoreferencingError(
                    f"{component}_origin {origin!r}: the {component} of a "
                    f"placement comes from {', '.join(self.ORIGINS)} — or it is "
                    f"not declared")
            setattr(self, f"{component}_origin", origin)
            if origin is None:
                self.data.pop(f"{component}_origin", None)
            else:
                self.data[f"{component}_origin"] = origin
        self._set_sensors(sensors)
        self.rotation = self._identity() if rotation is None else self._rotation(rotation)
        self.translation = ([0.0, 0.0, 0.0] if translation is None
                            else self._vector(translation))
        if not isinstance(scale, (int, float)) or scale <= 0:
            raise GeoreferencingError(
                f"scale must be a positive number, got {scale!r}: a similarity "
                f"with zero or negative scale collapses or mirrors the model")
        self.scale = float(scale)
        self.crs = crs.strip() if isinstance(crs, str) and crs.strip() else None
        self.rms = float(rms) if rms is not None else None
        self.residuals = {str(k): float(v) for k, v in (residuals or {}).items()}
        self.data.update({"rotation": self.rotation, "translation": self.translation,
                          "scale": self.scale, "crs": self.crs, "rms": self.rms,
                          "residuals": self.residuals})

    def _set_sensors(self, sensors: Optional[Dict[str, str]]) -> None:
        """The sensor of each prior, from the call or from ``data``: refused on
        a component that does not exist, on one that is not ``prior``, and
        outside :attr:`PRIOR_SENSORS`."""
        given = dict(sensors or {})
        for key in given:
            if key not in self.COMPONENTS:
                raise GeoreferencingError(
                    f"a sensor for {key!r}: the components of a placement are "
                    f"{', '.join(self.COMPONENTS)}")
        for component in self.COMPONENTS:
            sensor = given.get(component)
            if sensor is None:
                sensor = self.data.get(f"{component}_sensor")
            if isinstance(sensor, str):
                sensor = sensor.strip() or None
            if sensor is None:
                self.data.pop(f"{component}_sensor", None)
                continue
            if sensor not in self.PRIOR_SENSORS:
                raise GeoreferencingError(
                    f"{component}_sensor {sensor!r}: a prior comes from "
                    f"{', '.join(self.PRIOR_SENSORS)}")
            if getattr(self, f"{component}_origin") != self.SCALE_PRIOR:
                raise GeoreferencingError(
                    f"{component}_sensor {sensor!r} on a {component} whose origin "
                    f"is {getattr(self, f'{component}_origin')!r}: a sensor "
                    f"details a prior, and only a prior")
            self.data[f"{component}_sensor"] = sensor

    @property
    def origins(self) -> Dict[str, Optional[str]]:
        """The declared origin of each component (``None`` = not declared). On
        a graph, prefer :func:`s3dgraphy.photogrammetry.placement_origins_of`,
        which also reads the shape of a transform written before."""
        return {c: getattr(self, f"{c}_origin", None) for c in self.COMPONENTS}

    @property
    def sensors(self) -> Dict[str, str]:
        """The sensor said for each prior that says one."""
        return {c: self.data[f"{c}_sensor"] for c in self.COMPONENTS
                if self.data.get(f"{c}_sensor")}

    @property
    def placed(self) -> bool:
        """True only when all four components are DECLARED measured (control or
        prior). «I don't know» is never measured."""
        return all(o in self.MEASURED_ORIGINS for o in self.origins.values())

    @staticmethod
    def _identity() -> List[List[float]]:
        return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]

    @staticmethod
    def _rotation(raw: Any) -> List[List[float]]:
        if (not isinstance(raw, (list, tuple)) or len(raw) != 3
                or any(not isinstance(r, (list, tuple)) or len(r) != 3 for r in raw)):
            raise GeoreferencingError(
                "rotation must be a 3x3 row-major matrix: anything else is not "
                "a rotation a consumer could apply")
        return [[float(c) for c in row] for row in raw]

    @staticmethod
    def _vector(raw: Any) -> List[float]:
        if not isinstance(raw, (list, tuple)) or len(raw) != 3:
            raise GeoreferencingError("translation must be [x, y, z]")
        return [float(c) for c in raw]

    @property
    def georeferenced(self) -> bool:
        """True only when this transform lands the model in a NAMED frame.

        The one question a consumer actually asks before assembling two models
        without aligning them by hand — and the reason mode (b) must not be
        allowed to look like mode (a).
        """
        return self.crs is not None

    @property
    def metric(self) -> bool:
        """True only when the scale is DECLARED measured (control or prior).

        ``arbitrary`` is not metric, and neither is an undeclared origin: «I
        don't know» is never read as metres. On a graph, prefer
        :func:`s3dgraphy.photogrammetry.scale_origin_of`, which also reads the
        control set a transform written before the declaration points at.
        """
        return self.scale_origin in self.METRIC_SCALE_ORIGINS

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.node_id, "type": self.node_type, "name": self.name,
                "description": self.description, "data": self.data}
