"""La carta d'identità di un modello importato (MICRO «la carta d'identità
del modello», decisione di E.D., 25 dicembre 2026).

When a 3D model made with another tool enters the ecosystem — a LiDAR scan
from a phone, a photogrammetric reconstruction, a model somebody already had —
whoever imports it declares, or the tool reads from the file, an IDENTITY
CARD: **who made it, when, with what** (the device, the capture app, the
processing software and its version), **what it represents** (the units, or
the context), and **the state of the four components of its placement**
(scale, levelling, orientation, position, each with its origin and, for a
prior, its sensor). The card becomes DTC and stays attached to the model.

Three functions, one shape:

* :func:`read_model_card` — what the FILE says (glb ``asset``/``extras``, ply
  header comments, the text layers of a usdz): a partial card where every
  field is ``"file"`` (read from the file) or ``"ask"`` (to be asked);
* :func:`build_model_card_delta` — the card and the file's reference → the
  delta: the model's resource, the capture (``DTCAcquisitionNode``, crmdig:D12
  → D2 for a capture kind), the process that made the model
  (``DTCProcessNode``, crmdig:D7, with its software), the device
  (``DTCDeviceNode``, crmdig:D8), the maker (``AuthorNode`` by
  ``has_author``), the placement (``RegistrationTransformNode``, only when at
  least one component is measured — a ``prior``: nothing measured, no
  registration, as the photogrammetric landing) and the units
  (``has_linked_resource``);
* :func:`model_card_of` — the inverse: the card of a model read back from
  the graph, for every tool that shows one.

Nothing here is new grammar: every node, edge and field is already in the
datamodel. The delta is the same shape :func:`s3dgraphy.photogrammetry.
build_photogrammetry_delta` writes (the same model id from the digest, the same
resource fields), so a model that arrived by a card and one produced by the
node's own engine read the same way — and :func:`model_card_of` reads both.

**What the card does not do.** It does not place the model: a component
declared ``prior`` says what it rests on, the transform's parameters stay the
file's own frame (identity) until somebody places it. It does not land a
campaign document or a representation model (that is the photogrammetric
landing's decision, :func:`s3dgraphy.photogrammetry.promote_model_to_rm`
later).

**What the graph keeps of the card** (MICRO «la carta d'identità, cinque
ritocchi», decisions of E.D., 25 Dec 2026, node datamodel 1.6.90):

1. the DATE on the DTC step (``data.date``, declared on every DTC step): the
   capture's, or the process's for a model with no capture — read by
   :func:`s3dgraphy.attribution.acquired_of` too;
2. the RAW VALUES read from the file — the compass heading, latitude,
   longitude, altitude (and the unit of its coordinates until 1.6.90: see 7)
   — on the registration
   (``data.raw_values``), beside the origins they make true, so the
   computation can be redone;
3. WHERE EACH FIELD CAME FROM — ``file`` (read from the file) or
   ``declared`` (said by whoever imports) — in ``data.field_sources``: on the
   model's resource for the fields of the card, on the registration for the
   placement and the unit. :func:`model_card_of` gives them back;
4. a phone's LiDAR is a ``device.scanner``, as the laser scanner: the
   laserscanner kind's apparatus (em_visual_rules), not a separate genus;
5. no registration when nothing is measured: when every component said is
   ``arbitrary`` (or none is said) the card writes no
   ``RegistrationTransformNode`` — and so the raw values with it — as
   :func:`s3dgraphy.photogrammetry.build_photogrammetry_delta` does.

**Withdrawing a placement, and the unit of the file** (MICRO «ritirare una
collocazione e tenere l'unità del file», decisions of E.D., 25 Dec 2026, node
datamodel 1.6.91):

6. a CORRECTION that measures nothing, on a model whose placement in force
   measures something, WITHDRAWS that placement: a new registration, the last
   added and so the one in force, measuring nothing, with who and when (its
   birth stamps) and why (its description). The withdrawn one stays as
   provenance; ``is_placed`` is false again and :func:`model_card_of` says
   «to be placed» (``placed`` false, ``withdrawn`` the record);
   :func:`placement_withdrawn_of` reads every withdrawal;
7. the UNIT of the file's coordinates is on the model's resource
   (``data.unit``, with its source in the resource's ``field_sources``): a
   property of the file, kept with or without a registration. A graph written
   by 1.6.90 (the unit in the registration's ``raw_values``) is still read.
"""

from __future__ import annotations

import json
import re
import struct
import zipfile
from dataclasses import dataclass, field
from io import BytesIO
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .contract.core import Delta, stable_id
from .nodes.georeferencing_node import RegistrationTransformNode as _RT
from .editorial import is_model, is_revision

#: how a model was made — the card's ``method``. ``lidar`` and
#: ``photogrammetry`` are captures (an acquisition is written); ``existing``
#: (a model somebody already had) and ``other`` are not.
METHODS = ("lidar", "photogrammetry", "existing", "other")
#: the capture kind (``dtc_kinds.acquisition``) of each capturing method
CAPTURE_KIND = {"lidar": "laserscanner", "photogrammetry": "photo"}
#: the device genus (``dtc_kinds.device``) of each capturing method: the
#: laser scan's apparatus is ``device.scanner`` (em_visual_rules), the
#: photographs' a camera
DEVICE_KIND = {"lidar": "scanner", "photogrammetry": "camera"}
#: the process kind (``dtc_kinds.process``) a method implies; the others say
#: none unless the card does (``process_kind``)
PROCESS_KIND = {"photogrammetry": "photogrammetry"}

#: the four components of a placement and what a prior may rest on — the
#: node's own tuples, not restated
COMPONENTS = _RT.COMPONENTS
ORIGINS = _RT.ORIGINS
PRIOR_SENSORS = _RT.PRIOR_SENSORS

#: where a field of a card comes from
FROM_FILE = "file"        # read from the file
TO_ASK = "ask"            # nobody said it yet: to be asked
DECLARED = "declared"     # said by whoever imports
FROM_GRAPH = "graph"      # read back from the graph (model_card_of)

#: the fields of a card that have a source (``placement.<component>`` for the
#: four components)
FIELDS = ("made_by", "date", "method", "device", "app", "software", "unit",
          "represents") + tuple(f"placement.{c}" for c in COMPONENTS)
#: the fields whose source is kept on the model's resource
#: (``data.field_sources``), the unit with them since node datamodel 1.6.91
#: (the unit is a property of the file); the placement's on the registration,
#: beside what they made true
RESOURCE_FIELDS = ("made_by", "date", "method", "device", "app", "software",
                   "unit", "represents")
#: the fields whose source is kept on the registration
PLACEMENT_FIELDS = tuple(f"placement.{c}" for c in COMPONENTS)
#: the sources the graph keeps (``to ask`` is the absence of the field;
#: ``graph`` is a reading)
STORED_SOURCES = (FROM_FILE, DECLARED)
#: the raw values of a file the registration keeps (``data.raw_values``)
RAW_KEYS = ("heading", "latitude", "longitude", "altitude")

#: the three formats the reader knows, with their media types
MEDIA_TYPES = {"glb": "model/gltf-binary", "usdz": "model/vnd.usdz+zip",
               "ply": "application/ply"}

#: edges (the core's, not re-declared)
EDGE_HAD_INPUT = "dtc_had_input"
EDGE_HAD_OUTPUT = "dtc_had_output"
EDGE_ON_DEVICE = "dtc_happened_on_device"
EDGE_HAS_AUTHOR = "has_author"
EDGE_HAS_TRANSFORM = "has_registration_transform"
EDGE_LINKED_RESOURCE = "has_linked_resource"


# ── the card ────────────────────────────────────────────────────────────────

@dataclass
class ModelCard:
    """The identity card of a model. Every field optional; ``sources`` says,
    for each of :data:`FIELDS`, where it comes from (``file``, ``ask``,
    ``declared``, ``graph``).

    * ``made_by`` — who made it: ``{"name": …, "orcid"?: …}`` (a string is a
      name);
    * ``date`` — when: an ISO date or instant, a year;
    * ``method`` — one of :data:`METHODS`;
    * ``device`` — ``{"make"?, "model"?, "serial"?}``, the apparatus;
    * ``app`` — ``{"name", "version"?}``, the capture app (on the
      acquisition's ``software``);
    * ``software`` — ``{"name", "version"?}``, the processing software (on
      the process's ``software``);
    * ``process_kind`` — the process kind when the method does not imply one
      (a key of ``dtc_kinds.process``);
    * ``unit`` — the unit of the file's coordinates as the file says it
      (``"m"`` for a glb: glTF is in metres by specification), written on the
      model's resource (``data.unit``: a property of the file, with or
      without a registration). A unit is not a measured scale: the scale's
      origin says that;
    * ``represents`` — node ids of the units VISIBLE in the model (or the
      context that links it); the name is kept for compatibility — since
      MICRO-COL3 (E.D. 27 Dec 2026) a unit is visible in a model, it is not
      what an RM represents (:func:`s3dgraphy.visible_in.units_visible_in`);
    * ``placement`` — ``{component: {"origin": …, "sensor"?: …}}`` for the
      components of :data:`COMPONENTS` that are said;
    * ``file_hints`` — the raw values read from the file (``heading``,
      ``latitude``, ``longitude``, ``altitude``): written to the
      registration's ``raw_values`` when a registration is written;
    * ``format`` — ``glb`` · ``ply`` · ``usdz`` when read from bytes;
    * ``placed`` — READ BACK only (:func:`model_card_of`): is the model placed
      by its placement in force (:func:`s3dgraphy.photogrammetry.is_placed`)?
      ``False`` is «to be placed» («da collocare»); ``None`` on a card that
      was not read from a graph;
    * ``withdrawn`` — READ BACK only: when the placement in force measures
      nothing and an older one did, the measured placement was WITHDRAWN —
      ``{placement, act, by, at, why}`` (:func:`placement_withdrawn_of`).
      ``None`` otherwise. :func:`build_model_card_delta` ignores both.
    """

    made_by: Optional[Dict[str, Any]] = None
    date: Optional[str] = None
    method: Optional[str] = None
    device: Optional[Dict[str, Any]] = None
    app: Optional[Dict[str, Any]] = None
    software: Optional[Dict[str, Any]] = None
    process_kind: Optional[str] = None
    unit: Optional[str] = None
    represents: List[str] = field(default_factory=list)
    placement: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    file_hints: Dict[str, float] = field(default_factory=dict)
    format: Optional[str] = None
    sources: Dict[str, str] = field(default_factory=dict)
    placed: Optional[bool] = None
    withdrawn: Optional[Dict[str, Any]] = None

    def as_dict(self) -> Dict[str, Any]:
        return {"made_by": self.made_by, "date": self.date,
                "method": self.method, "device": self.device, "app": self.app,
                "software": self.software, "process_kind": self.process_kind,
                "unit": self.unit, "represents": list(self.represents),
                "placement": {c: dict(v) for c, v in self.placement.items()},
                "file_hints": dict(self.file_hints), "format": self.format,
                "sources": dict(self.sources), "placed": self.placed,
                "withdrawn": dict(self.withdrawn) if self.withdrawn else None}

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "ModelCard":
        raw = dict(raw or {})
        made_by = raw.get("made_by")
        if isinstance(made_by, str):
            made_by = {"name": made_by}
        return cls(made_by=made_by, date=_text(raw.get("date")),
                   method=_text(raw.get("method")),
                   device=_record(raw.get("device")),
                   app=_record(raw.get("app")),
                   software=_record(raw.get("software")),
                   process_kind=_text(raw.get("process_kind")),
                   unit=_text(raw.get("unit")),
                   represents=[str(r) for r in raw.get("represents") or [] if str(r).strip()],
                   placement={str(c): dict(v) for c, v in (raw.get("placement") or {}).items()
                              if isinstance(v, dict)},
                   file_hints=dict(raw.get("file_hints") or {}),
                   format=_text(raw.get("format")),
                   sources=dict(raw.get("sources") or {}),
                   placed=raw.get("placed") if isinstance(raw.get("placed"), bool) else None,
                   withdrawn=dict(raw["withdrawn"]) if isinstance(raw.get("withdrawn"), dict)
                   else None)

    def to_ask(self) -> List[str]:
        """The fields still to be asked."""
        return [f for f in FIELDS if self.sources.get(f, TO_ASK) == TO_ASK]


def _text(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _record(value: Any) -> Optional[Dict[str, Any]]:
    if value is None or value == "" or value == {}:
        return None
    if isinstance(value, str):
        return {"name": value.strip()} if value.strip() else None
    if isinstance(value, dict):
        out = {k: v for k, v in value.items() if _text(v) is not None}
        return out or None
    return None


# ── 1 · what the file says ──────────────────────────────────────────────────

_HEADING = ("trueheading", "heading", "compassheading", "north", "yaw_north")
_LAT = ("latitude", "lat", "gpslatitude")
_LON = ("longitude", "lon", "lng", "gpslongitude")
_ALT = ("altitude", "alt", "elevation", "gpsaltitude")
_AUTHOR = ("author", "creator", "artist", "operator", "made_by", "createdby")
_DATE = ("capturedate", "capture_date", "capturedat", "datecaptured", "date",
         "created", "creationdate", "creation_date", "datetime", "timestamp")
_DEVICE_MODEL = ("devicemodel", "device_model", "device", "model", "hardware")
_DEVICE_MAKE = ("devicemake", "device_make", "make", "manufacturer")
_APP = ("app", "application", "appname", "software", "generator")
_APP_VERSION = ("appversion", "app_version", "softwareversion", "version")
_UNIT = ("unit", "units", "lengthunit", "length_unit")

#: capture apps of phones and tablets with a LiDAR: a file one of them wrote
#: is a LiDAR scan unless it says otherwise (the list EMStudio's ingress
#: proposes from, read as a proposal)
_LIDAR_WORDS = re.compile(r"lidar|ipad|iphone|polycam|scaniverse|3d ?scanner ?app|"
                          r"sitescape|roomplan|record3d", re.I)


def kind_of(raw: bytes, filename: str = "", media_type: str = "") -> str:
    """``glb``, ``usdz``, ``ply`` or ``""`` — from the bytes' signature (a
    usdz is a zip: accepted when the name or the media type says usdz)."""
    head = bytes(raw[:8])
    if head[:4] == b"glTF":
        return "glb"
    if head[:4] in (b"ply\n", b"ply\r"):
        return "ply"
    if head[:4] == b"PK\x03\x04":
        said = f"{filename} {media_type}".lower()
        return "usdz" if "usdz" in said else ""
    return ""


def _number(v: Any) -> Optional[float]:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None


def _flatten(obj: Any, out: Dict[str, Any], depth: int = 0) -> None:
    """The keys of a metadata block (nested too: ``geolocation: {latitude…}``),
    lower-cased; the first met wins."""
    if depth > 3 or not isinstance(obj, dict):
        return
    for k, v in obj.items():
        if isinstance(v, dict):
            _flatten(v, out, depth + 1)
        elif not isinstance(v, list):
            out.setdefault(str(k).lower(), v)


def _first(found: Dict[str, Any], keys: Sequence[str]) -> Optional[str]:
    for k in keys:
        v = _text(found.get(k))
        if v is not None:
            return v
    return None


def _hints(found: Dict[str, Any]) -> Dict[str, float]:
    out: Dict[str, float] = {}
    for name, keys in (("heading", _HEADING), ("latitude", _LAT),
                       ("longitude", _LON), ("altitude", _ALT)):
        for k in keys:
            v = _number(found.get(k))
            if v is not None:
                out[name] = v
                break
    if "heading" in out and not 0 <= out["heading"] <= 360:
        out.pop("heading")
    if not ("latitude" in out and "longitude" in out
            and -90 <= out["latitude"] <= 90 and -180 <= out["longitude"] <= 180):
        out.pop("latitude", None)
        out.pop("longitude", None)
        out.pop("altitude", None)
    return out


def _read_glb(raw: bytes) -> Tuple[Dict[str, Any], Optional[str], Optional[str]]:
    """``(metadata, generator, unit)`` from the JSON chunk of a glb."""
    try:
        n, kind = struct.unpack("<I4s", raw[12:20])
        doc = json.loads(raw[20:20 + n].decode("utf-8").rstrip(" \x00"))
    except Exception:                              # noqa: BLE001 — a broken glb
        return {}, None, None
    if kind != b"JSON" or not isinstance(doc, dict):
        return {}, None, None
    asset = doc.get("asset") if isinstance(doc.get("asset"), dict) else {}
    found: Dict[str, Any] = {}
    _flatten(asset.get("extras"), found)
    _flatten(doc.get("extras"), found)
    for group in ("scenes", "nodes"):
        for item in (doc.get(group) or [])[:4]:
            if isinstance(item, dict):
                _flatten(item.get("extras"), found)
    if asset.get("copyright") and not _first(found, _AUTHOR):
        found["author"] = asset.get("copyright")
    # glTF 2.0 §3.4: «the units for all linear distances are meters»
    return found, _text(asset.get("generator")), "m"


_PLY_APP = re.compile(r"^comment\s+(?:created|generated|exported|made)\s+(?:by|with)\s+(.+)$", re.I)
_PLY_KV = re.compile(r"^(?:comment|obj_info)\s+([A-Za-z_][A-Za-z0-9_]*)\s*[:=]?\s+(.+?)\s*$", re.I)


def _read_ply(raw: bytes) -> Tuple[Dict[str, Any], Optional[str], Optional[str]]:
    """``(metadata, app, unit)`` from the comments of a ply header."""
    head = bytes(raw[:16384]).split(b"end_header", 1)[0].decode("latin-1")
    app, found = None, {}
    for line in head.splitlines():
        line = line.strip()
        m = _PLY_APP.match(line)
        if m and not app:
            app = m.group(1).strip()
            continue
        m = _PLY_KV.match(line)
        if m:
            found.setdefault(m.group(1).lower(), m.group(2).strip())
    return found, app, _first(found, _UNIT)


_USDA_STR = re.compile(r'\b(?:string|token|double|float|int)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*'
                       r'("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?)')
_USDA_META = re.compile(r'\b(metersPerUnit|upAxis|doc|creator)\s*=\s*'
                        r'("(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?)')


def _read_usdz(raw: bytes) -> Tuple[Dict[str, Any], Optional[str], Optional[str]]:
    """``(metadata, app, unit)`` from the TEXT layers of a usdz (``.usda``):
    the stage metadata (``metersPerUnit``, ``creator``, ``doc``) and the
    ``customLayerData`` entries. A binary layer (``.usdc``) is not parsed —
    what it says stays to be asked."""
    found: Dict[str, Any] = {}
    try:
        with zipfile.ZipFile(BytesIO(raw)) as z:
            for info in z.infolist()[:16]:
                if not info.filename.lower().endswith(".usda") or info.file_size > 4_000_000:
                    continue
                text = z.read(info).decode("utf-8", "replace")
                for rx in (_USDA_META, _USDA_STR):
                    for m in rx.finditer(text):
                        value = m.group(2)
                        if value.startswith('"'):
                            value = value[1:-1]
                        found.setdefault(m.group(1).lower(), value)
    except Exception:                              # noqa: BLE001 — not a zip
        return {}, None, None
    unit = None
    mpu = _number(found.get("metersperunit"))
    if mpu is not None:
        unit = {1.0: "m", 0.01: "cm", 0.001: "mm"}.get(round(mpu, 6), f"{mpu} m")
    app = _first(found, ("creator",) + _APP)
    return found, app, unit


def _app_record(name: Optional[str], found: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """``{"name", "version"?}`` from a generator string (``"X 2.1"`` → name
    and version) or the metadata."""
    name = _text(name) or _first(found, _APP)
    if not name:
        return None
    version = _first(found, _APP_VERSION)
    m = re.match(r"^(.*?)[\s/v]+(\d+(?:\.\d+)+\S*)$", name)
    if m and not version:
        name, version = m.group(1).strip(), m.group(2)
    out: Dict[str, Any] = {"name": name}
    if version:
        out["version"] = version
    return out


def placement_from(method: Optional[str], hints: Dict[str, float]
                   ) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, str]]:
    """``(placement, sources)`` — the components the file makes true.

    A LiDAR scan is in scale (``prior``, ``lidar``) and levelled by the
    gravity the phone's IMU measures (``prior``, ``imu_gravity``); its north
    and its origin are the phone's at the start (``arbitrary``) — unless the
    file says a heading (orientation ``prior``, ``compass``) or a latitude
    and longitude (position ``prior``, ``gnss``). Without a LiDAR, only the
    heading and the position can be read; the rest is to be asked."""
    placement: Dict[str, Dict[str, Any]] = {}
    if method == "lidar":
        placement["scale"] = {"origin": "prior", "sensor": "lidar"}
        placement["levelling"] = {"origin": "prior", "sensor": "imu_gravity"}
        placement["orientation"] = {"origin": "arbitrary"}
        placement["position"] = {"origin": "arbitrary"}
    if "heading" in hints:
        placement["orientation"] = {"origin": "prior", "sensor": "compass"}
    if "latitude" in hints and "longitude" in hints:
        placement["position"] = {"origin": "prior", "sensor": "gnss"}
    sources = {f"placement.{c}": (FROM_FILE if c in placement else TO_ASK)
               for c in COMPONENTS}
    return placement, sources


def read_model_card(raw: bytes, filename: str = "", media_type: str = "") -> ModelCard:
    """What the FILE says about the model, as a partial card.

    Reads a glb (``asset.generator``, ``asset.copyright``, the ``extras`` of
    the asset, the document, the first scenes and nodes; the unit is metres
    by glTF's specification), a ply (the ``comment``/``obj_info`` lines of
    its header: ``created by X``, ``key value``) and a usdz (its ``.usda``
    text layers: ``metersPerUnit``, ``creator``, ``customLayerData``). From
    them: the maker, the date, the device, the capture app and its version,
    the unit, the compass heading and the GNSS position (``file_hints``), and
    the method when the app is a phone's LiDAR app. The placement follows
    (:func:`placement_from`). Every field of :data:`FIELDS` gets a source:
    ``file`` when read, ``ask`` when not — ``represents`` is always to be
    asked: no file knows the units of a study.

    Bytes that are none of the three formats give an empty card, every field
    to be asked."""
    raw = bytes(raw or b"")
    fmt = kind_of(raw, filename, media_type)
    reader = {"glb": _read_glb, "ply": _read_ply, "usdz": _read_usdz}.get(fmt)
    found, generator, unit = reader(raw) if reader else ({}, None, None)

    card = ModelCard(format=fmt or None)
    card.unit = unit
    card.file_hints = _hints(found)
    author = _first(found, _AUTHOR)
    if author:
        card.made_by = {"name": author}
        orcid = _text(found.get("orcid"))
        if orcid:
            card.made_by["orcid"] = orcid
    card.date = _first(found, _DATE)
    device = {}
    for key, keys in (("make", _DEVICE_MAKE), ("model", _DEVICE_MODEL)):
        value = _first(found, keys)
        if value:
            device[key] = value
    card.device = device or None
    card.app = _app_record(generator, found)
    said = " ".join(filter(None, [(card.app or {}).get("name"),
                                  (card.device or {}).get("model"),
                                  _text(found.get("technique")),
                                  _text(found.get("capturemode"))]))
    if _LIDAR_WORDS.search(said or ""):
        card.method = "lidar"
    card.placement, place_sources = placement_from(card.method, card.file_hints)

    values = {"made_by": card.made_by, "date": card.date, "method": card.method,
              "device": card.device, "app": card.app, "software": None,
              "unit": card.unit, "represents": None}
    card.sources = {k: (FROM_FILE if v else TO_ASK) for k, v in values.items()}
    card.sources.update(place_sources)
    return card


# ── 2 · the card into the graph ─────────────────────────────────────────────

@dataclass
class ModelCardDelta:
    """The delta to apply, or the reason there is none."""

    ok: bool
    message: str
    delta: Delta = field(default_factory=Delta)
    model_id: Optional[str] = None
    acquisition_id: Optional[str] = None
    process_id: Optional[str] = None
    device_id: Optional[str] = None
    author_id: Optional[str] = None
    transform_id: Optional[str] = None
    #: the placement in force this delta WITHDRAWS (nothing measured any more)
    withdrawn_id: Optional[str] = None
    warnings: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "message": self.message,
                "delta": self.delta.as_dict(), "model_id": self.model_id,
                "acquisition_id": self.acquisition_id,
                "process_id": self.process_id, "device_id": self.device_id,
                "author_id": self.author_id, "transform_id": self.transform_id,
                "withdrawn_id": self.withdrawn_id,
                "warnings": list(self.warnings)}


def _edge(source: str, target: str, edge_type: str) -> Dict[str, Any]:
    return {"id": f"{source}__{edge_type}__{target}", "source": source,
            "target": target, "edge_type": edge_type}


def _software_list(record: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not record or not _text(record.get("name")):
        return []
    out = {"name": _text(record.get("name"))}
    if _text(record.get("version")):
        out["version"] = _text(record.get("version"))
    return [out]


def _author_payload(made_by: Dict[str, Any], graph: Any,
                    stamp: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The maker as an AuthorNode payload — the one of ``graph`` with the same
    ORCID iD when there is one (returned with ``_existing``)."""
    from .editorial import normalize_orcid
    from .nodes.author_node import AuthorNode

    name = _text(made_by.get("name"))
    orcid = normalize_orcid(made_by.get("orcid"))
    if not name and not orcid:
        return None
    if graph is not None and orcid:
        for node in list(getattr(graph, "nodes", None) or []):
            if (getattr(node, "node_type", None) == "author"
                    and normalize_orcid((getattr(node, "data", None) or {}).get("orcid")) == orcid):
                return {"id": node.node_id, "_existing": True}
    node_id = stable_id("author", orcid or " ".join((name or "").lower().split()))
    node = AuthorNode(node_id, name=name or orcid, orcid=orcid or "noorcid",
                      surname=_text(made_by.get("surname")) or "nosurname")
    payload = node.to_dict()
    payload["node_type"] = payload.pop("type")
    payload["id"] = node_id    # AuthorNode.to_dict leaves the id out
    data = dict(payload.get("data") or {})
    if not orcid:
        data.pop("orcid", None)    # «no iD», said by the key being absent
    data.update(stamp)
    payload["data"] = data
    return payload


def _value_of(card: "ModelCard", f: str) -> Any:
    if f.startswith("placement."):
        return (card.placement.get(f.split(".", 1)[1]) or {}).get("origin")
    return getattr(card, f, None)


def stored_sources(card: "ModelCard", fields: Sequence[str]) -> Dict[str, str]:
    """``{field: file | declared}`` for the fields of ``fields`` the card
    says: ``file`` when its source says so, ``declared`` otherwise (a value
    nobody read from the file was said by whoever imports)."""
    out: Dict[str, str] = {}
    for f in fields:
        if not _value_of(card, f):
            continue
        out[f] = FROM_FILE if card.sources.get(f) == FROM_FILE else DECLARED
    return out


def _measures(graph: Any, transform_id: str) -> bool:
    """Does this placement measure at least one component (``control`` or
    ``prior``, declared or deduced)?"""
    from .photogrammetry import placement_origins_of
    return any(o in _RT.MEASURED_ORIGINS
               for o in placement_origins_of(graph, transform_id).values())


def placement_withdrawn_of(graph: Any, model_id: str) -> Optional[Dict[str, Any]]:
    """The measured placement of a model that was WITHDRAWN, or ``None``.

    A reading of what the graph already says (MICRO «ritirare la collocazione
    e l'unità», 25 Dec 2026): the placement in force
    (:func:`s3dgraphy.geometry.registration.registration_in_force`, the last
    added) measures nothing, and an older registration on the same model
    measured at least one component — that one no longer holds. Returns
    ``{placement, act, by, at, why}``: the withdrawn transform, the transform
    in force that withdrew it, who and when (its birth stamps ``created_by``,
    ``created_at``) and why (its ``description``). It reads every
    withdrawal, whoever wrote it — :func:`build_model_card_delta` on a
    correction, or a tool that placed the model again with nothing measured.
    Read-only."""
    from datetime import datetime, timezone
    from .geometry.registration import _birth_stamp, registrations_on
    floor = datetime.min.replace(tzinfo=timezone.utc)
    ranked = []
    for i, t in enumerate(registrations_on(graph, model_id)):
        stamp = _birth_stamp(t)
        ranked.append(((stamp is not None, stamp or floor, i), t))
    if not ranked:
        return None
    ranked.sort(key=lambda kt: kt[0])
    act = ranked[-1][1]
    if _measures(graph, act.node_id):
        return None
    for _, older in reversed(ranked[:-1]):
        if _measures(graph, older.node_id):
            data = _data(act)
            return {"placement": older.node_id, "act": act.node_id,
                    "by": data.get("created_by") or getattr(act, "created_by", None),
                    "at": data.get("created_at") or getattr(act, "created_at", None),
                    "why": _text(getattr(act, "description", None))}
    return None


def build_model_card_delta(card: Any, *, checksum: str,
                           url: Optional[str] = None,
                           media_type: Optional[str] = None,
                           filename: Optional[str] = None,
                           name: Optional[str] = None,
                           residency: str = "resident",
                           node_id: Optional[str] = None,
                           author: Optional[str] = None,
                           at: Optional[str] = None,
                           graph: Any = None,
                           reason: Optional[str] = None) -> ModelCardDelta:
    """The identity card of a model, and the reference to its file, as a delta.

    ``card`` is a :class:`ModelCard` or its dict. The file is its digest
    (``checksum``, ``sha256:…``, required: bytes nobody can verify are not a
    model), with ``url`` (the digest is the locator when absent),
    ``media_type``, ``filename``. ``author`` is who IMPORTS (the stamps
    ``created_by``/``created_at`` with ``at``); the card's ``made_by`` is who
    MADE the model — two people, often.

    Writes, with nodes and edges already in the datamodel:

    * the model: a ``resource`` (``resource_type`` ``3d_model``, ``dtc_kind``
      ``mesh``), id ``model.<12 hex of the digest>`` as the photogrammetric
      delta gives it — the same bytes are the same node;
    * the capture, for ``method`` ``lidar`` (``laserscanner``) or
      ``photogrammetry`` (``photo``): a ``dtc_acquisition`` with ``date``
      (``data.date``, read by :func:`s3dgraphy.attribution.acquired_of`), the
      capture app as its ``software`` and ``technique``;
    * the process that made the model, when there is a processing software,
      a ``process_kind`` or the method implies one (photogrammetry): a
      ``dtc_process`` with ``software`` and ``tool``, the capture as its input
      (``dtc_had_input``). For a model with no capture (``existing``,
      ``other``) the process carries the date and the maker;
    * ``dtc_had_output`` from the last step to the model;
    * the device (``dtc_device``, id from make | model | serial, see
      :mod:`s3dgraphy.dtc.devices`), ``dtc_happened_on_device`` from the
      capture (else the process);
    * the maker (``author``, the graph's own when ``graph`` holds one with
      the same ORCID iD), ``has_author`` from every step written, else from
      the model;
    * the placement, ONLY when at least one component is MEASURED (a
      ``prior``): a ``RegistrationTransformNode`` with the four origins and
      the sensors, identity parameters (the file's own frame), no CRS, the
      raw values read from the file (``raw_values``: heading, latitude,
      longitude, altitude) and the sources of the placement
      (``field_sources``), and ``has_registration_transform`` from the
      model. Every component ``arbitrary``, or none said: no registration
      (as the photogrammetric landing) — unless the model has a measured
      placement in force, which is then WITHDRAWN (below);
    * the WITHDRAWAL of a placement (MICRO «ritirare la collocazione e
      l'unità», decision of E.D., 25 Dec 2026): when nothing is measured and
      ``graph`` holds the model with a placement in force that measures at
      least one component, a correction cannot just write nothing — the old
      placement would stay in force. The act of withdrawal is what the
      language already has for superseding a placement: a NEW
      ``RegistrationTransformNode``, the last added and so the one in force
      (:func:`s3dgraphy.geometry.registration.registration_in_force`), with
      the origins said (``arbitrary``, or absent for «I don't know»), no
      sensor, identity parameters, its birth stamps saying WHO and WHEN
      (``created_by`` = ``author``, ``created_at`` = ``at``, now when not
      given, and refused when not later than the placement it withdraws) and
      its ``description`` saying WHY (``reason``) and which placement it
      withdraws. The withdrawn one is never edited: it stays as provenance.
      ``is_placed`` is false again and :func:`model_card_of` reads the card
      «to be placed». The result's ``withdrawn_id`` names it;
    * the unit of the file's coordinates on the model's resource
      (``data.unit``), with or without a registration: a property of the
      file;
    * where each field came from: the model's ``field_sources``
      (``file`` | ``declared``, for the fields of :data:`RESOURCE_FIELDS` the
      card says, the unit among them);
    * ``has_linked_resource`` from every unit of ``represents`` (checked
      against ``graph`` when given: an id it does not hold is refused).

    Refuses an unknown method, an unknown component, origin or sensor (the
    node's own rule), a ``control`` origin (a card has no control set: that is
    the photogrammetric delta's absolute mode), and no checksum. The delta
    carries no ``process`` (the act of importing is the caller's: a tool
    names its own D7). The graph is not touched.
    """
    if not isinstance(card, ModelCard):
        card = ModelCard.from_dict(card if isinstance(card, dict) else {})
    checksum = str(checksum or "").strip()

    def no(message: str) -> ModelCardDelta:
        return ModelCardDelta(ok=False, message=message)

    if not checksum:
        return no("the model has no checksum: a resource pointing at bytes "
                  "nobody can verify is what the asset layer exists to prevent")
    method = card.method
    if method is not None and method not in METHODS:
        return no(f"unknown method {method!r}: it is one of {METHODS}")
    for component, said in card.placement.items():
        if component not in COMPONENTS:
            return no(f"unknown component {component!r} of a placement: the "
                      f"components are {COMPONENTS}")
        origin = said.get("origin")
        if origin is not None and origin not in ORIGINS:
            return no(f"unknown {component} origin {origin!r}: it is one of "
                      f"{ORIGINS}, or left out when nobody knows")
        if origin == _RT.SCALE_CONTROL:
            return no(f"{component} origin 'control' on a card: there is no "
                      f"control set behind it. Placing by control points is a "
                      f"registration (build_photogrammetry_delta, absolute mode)")
        # the node's own rule, checked here too: with nothing measured no
        # node is built to refuse it
        sensor = said.get("sensor")
        if sensor is not None and (origin != _RT.SCALE_PRIOR or sensor not in PRIOR_SENSORS):
            return no(f"{component} sensor {sensor!r}: a sensor is said only "
                      f"for a prior, and it is one of {PRIOR_SENSORS}")
    if graph is not None:
        for unit in card.represents:
            if graph.find_node_by_id(unit) is None:
                return no(f"{unit!r} is not a node of this graph: the model "
                          f"cannot represent it")

    # the model id, and whether its placement in force is withdrawn: a
    # withdrawal needs a birth stamp (it is what puts it in force), so ``at``
    # is now when not given
    model_id = str(node_id) if node_id else f"model.{checksum.split(':')[-1][:12]}"
    transform_id = withdrawn_id = None
    origins = {c: card.placement.get(c, {}).get("origin") for c in COMPONENTS}
    measured = any(o not in (None, _RT.SCALE_ARBITRARY) for o in origins.values())
    in_force = None
    if graph is not None and graph.find_node_by_id(model_id) is not None:
        from .geometry.registration import registration_in_force
        in_force = registration_in_force(graph, model_id)
    withdrawing = (not measured and in_force is not None
                   and _measures(graph, in_force.node_id))
    if withdrawing and not at:
        from datetime import datetime, timezone
        at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    stamp = {"created_by": author, "created_at": at}
    notes: List[str] = []
    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    # ── the model ────────────────────────────────────────────────────────────
    stem = (filename.rsplit(".", 1)[0] if filename and "." in filename else filename)
    model = {"id": model_id, "node_type": "resource",
             "name": _text(name) or _text(stem) or f"model {model_id}",
             "data": {"url": url or checksum, "checksum": checksum,
                      "residency": residency or "resident",
                      "media_type": media_type or MEDIA_TYPES.get(card.format or ""),
                      "resource_type": "3d_model", "dtc_kind": "mesh", **stamp}}
    # the unit is a property of the file: on the resource, with or without a
    # registration (node datamodel 1.6.91)
    if card.unit:
        model["data"]["unit"] = card.unit
    # the file's name names the resource (``name``): no ``data.filename``,
    # which the ResourceNode does not declare
    sources = stored_sources(card, RESOURCE_FIELDS)
    if sources:
        model["data"]["field_sources"] = sources
    nodes.append(model)

    # ── the capture ──────────────────────────────────────────────────────────
    acquisition_id = process_id = None
    steps: List[str] = []
    if method in CAPTURE_KIND:
        acquisition_id = stable_id("acquisition", "model-card", model_id)
        app = _software_list(card.app)
        acq = {"id": acquisition_id, "node_type": "dtc_acquisition",
               "name": ("LiDAR scan" if method == "lidar" else "Photographic campaign")
                       + (f" · {app[0]['name']}" if app else ""),
               "description": f"the capture of {model['name']}",
               "data": {"dtc_kind": CAPTURE_KIND[method],
                        "technique": "LiDAR" if method == "lidar" else "photogrammetry",
                        **stamp}}
        if app:
            acq["data"]["software"] = app
        if card.date:
            acq["data"]["date"] = card.date
        nodes.append(acq)
        steps.append(acquisition_id)

    # ── the process ──────────────────────────────────────────────────────────
    software = _software_list(card.software)
    process_kind = card.process_kind or PROCESS_KIND.get(method or "")
    needs_process = bool(software or process_kind) or (
        acquisition_id is None and (card.made_by or card.date or card.device))
    if needs_process:
        process_id = stable_id("process", "model-card", model_id)
        proc = {"id": process_id, "node_type": "dtc_process",
                "name": (f"{software[0]['name']} processing" if software
                         else "the making of the model"),
                "description": f"→ {model['name']}",
                "data": {**stamp}}
        if process_kind:
            proc["data"]["dtc_kind"] = process_kind
        if software:
            proc["data"]["software"] = software
        if card.date and acquisition_id is None:
            proc["data"]["date"] = card.date
        nodes.append(proc)
        if acquisition_id:
            edges.append(_edge(process_id, acquisition_id, EDGE_HAD_INPUT))
        steps.append(process_id)
    if steps:
        edges.append(_edge(steps[-1], model_id, EDGE_HAD_OUTPUT))

    # ── the device ───────────────────────────────────────────────────────────
    device_id = None
    if card.device and steps:
        from .dtc.devices import device_identity
        from .nodes.dtc_device_node import DTCDeviceNode
        identity = device_identity(make=card.device.get("make"),
                                   model=card.device.get("model"),
                                   serial=card.device.get("serial"))
        if identity is not None:
            device_id = identity["id"]
            if graph is None or graph.find_node_by_id(device_id) is None:
                data = {k: identity[k] for k in ("make", "model", "serial") if k in identity}
                data["distinguishes"] = identity["distinguishes"]
                dev = DTCDeviceNode(device_id, name=identity["label"],
                                    dtc_kind=DEVICE_KIND.get(method or ""), data=data)
                payload = dev.to_dict()
                payload["node_type"] = payload.pop("type")
                payload["data"] = {**(payload.get("data") or {}), **stamp}
                nodes.append(payload)
            edges.append(_edge(steps[0], device_id, EDGE_ON_DEVICE))
    elif card.device:
        notes.append("a device was said but no step was written to have "
                     "happened on it: not recorded")

    # ── the maker ────────────────────────────────────────────────────────────
    author_id = None
    if card.made_by:
        payload = _author_payload(card.made_by, graph, stamp)
        if payload is not None:
            author_id = payload["id"]
            if not payload.pop("_existing", False):
                nodes.append(payload)
            for step in steps or [model_id]:
                edges.append(_edge(step, author_id, EDGE_HAS_AUTHOR))

    # ── the placement ────────────────────────────────────────────────────────
    if not measured and not withdrawing:
        if in_force is not None and any(origins.values()):
            notes.append("nothing is measured (every component said is arbitrary): "
                         f"no registration is written; the placement in force "
                         f"{in_force.node_id} measures nothing already")
        elif any(origins.values()):
            notes.append("nothing is measured (every component said is arbitrary): "
                         "no registration is written"
                         + ("" if graph is not None else
                            " (without the graph, a placement in force cannot be "
                            "withdrawn)"))
    if measured or withdrawing:
        from .nodes.georeferencing_node import GeoreferencingError
        sensors = {c: s["sensor"] for c, s in card.placement.items()
                   if s.get("sensor")}
        if withdrawing:
            withdrawn_id = in_force.node_id
            transform_id = stable_id("registration", "model-card", model_id,
                                     "withdraws", withdrawn_id)
            from .geometry.registration import _birth_stamp
            old_stamp = _birth_stamp(in_force)
            new_stamp = _birth_stamp(SimpleNamespace(data={"created_at": at}))
            if new_stamp is None:
                return no(f"the withdrawal needs an ISO 8601 instant, not {at!r}: "
                          f"its birth stamp is what puts it in force")
            if old_stamp is not None and new_stamp <= old_stamp:
                return no(f"the withdrawal ({at}) is not later than the placement "
                          f"it withdraws ({in_force.node_id}): it would not be in force")
            why = _text(reason) or ("the identity card was corrected: nothing is "
                                    "measured")
            old_name = _text(getattr(in_force, "name", None))
            name = "Placement withdrawn (identity card)"
            description = (f"withdraws the placement {withdrawn_id}"
                           + (f" ({old_name})" if old_name else "")
                           + f": {why}. Nothing is measured; the withdrawn "
                             f"placement stays as provenance.")
            notes.append(f"nothing is measured: the placement in force "
                         f"{withdrawn_id} is withdrawn (it stays as provenance); "
                         f"the model is to be placed")
        else:
            transform_id = stable_id("registration", "model-card", model_id,
                                     repr(sorted(origins.items())),
                                     repr(sorted(sensors.items())))
            # the same placement said again AFTER another one (a withdrawal,
            # a correction) is a new act: the old node with this id is
            # provenance and keeps its birth stamp, so it could not be in
            # force again
            if (graph is not None and graph.find_node_by_id(transform_id) is not None
                    and in_force is not None and in_force.node_id != transform_id):
                transform_id = stable_id(transform_id, "after", in_force.node_id)
            name = "Registration (identity card)"
            description = "the file's own frame, as the identity card declares it"
        try:
            t = _RT(transform_id, name=name,
                    scale_origin=origins["scale"],
                    levelling_origin=origins["levelling"],
                    orientation_origin=origins["orientation"],
                    position_origin=origins["position"], sensors=sensors,
                    description=description)
        except GeoreferencingError as exc:
            return no(str(exc))
        payload = t.to_dict()
        payload["node_type"] = payload.pop("type")
        payload["data"] = {**(payload.get("data") or {}), **stamp}
        raw = {k: card.file_hints[k] for k in RAW_KEYS
               if _number(card.file_hints.get(k)) is not None}
        if raw:
            payload["data"]["raw_values"] = raw
        place_sources = stored_sources(card, PLACEMENT_FIELDS)
        if place_sources:
            payload["data"]["field_sources"] = place_sources
        nodes.append(payload)
        edges.append(_edge(model_id, transform_id, EDGE_HAS_TRANSFORM))

    # ── what it represents ───────────────────────────────────────────────────
    for unit in dict.fromkeys(card.represents):
        edges.append(_edge(unit, model_id, EDGE_LINKED_RESOURCE))
    if not card.represents:
        notes.append("the model represents no unit yet")

    return ModelCardDelta(
        ok=True,
        message=(f"{model['name']} ({model_id}): "
                 + ", ".join(filter(None, [
                     "a capture" if acquisition_id else None,
                     "a process" if process_id else None,
                     ("a placement withdrawn" if withdrawn_id else
                      "a placement" if transform_id else None),
                     f"{len(card.represents)} units" if card.represents else None]))
                 or f"{model['name']} ({model_id})"),
        delta=Delta(nodes=nodes, edges=edges, author=author),
        model_id=model_id, acquisition_id=acquisition_id, process_id=process_id,
        device_id=device_id, author_id=author_id, transform_id=transform_id,
        withdrawn_id=withdrawn_id, warnings=notes)


# ── 3 · the card, read back from the graph ──────────────────────────────────

def _node(graph: Any, node_id: Any) -> Any:
    return graph.find_node_by_id(node_id) if node_id else None


def _data(node: Any) -> Dict[str, Any]:
    data = getattr(node, "data", None)
    return data if isinstance(data, dict) else {}


def _first_software(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    sw = data.get("software")
    if isinstance(sw, list) and sw and isinstance(sw[0], dict):
        return _record({k: sw[0].get(k) for k in ("name", "version")})
    tool = data.get("tool")
    if isinstance(tool, dict):
        return _record({k: tool.get(k) for k in ("name", "version")})
    return None


def model_card_of(graph: Any, model_id: str) -> Optional[ModelCard]:
    """The identity card of a model, read from the graph — for every tool
    that shows one. ``None`` when ``model_id`` is not a node of ``graph``.

    The steps are found walking up from the model: the step that output it
    (``dtc_had_output``), and the inputs of a process (``dtc_had_input``)
    that are acquisitions. From them: the method (the capture's kind:
    ``laserscanner`` → ``lidar``, ``photo`` → ``photogrammetry``; a process
    of kind photogrammetry with no capture → ``photogrammetry``; a process
    alone → ``existing``), the date (the capture's ``data.date``, else the
    process's), the capture app (the capture's software), the processing
    software (the process's), the device (``dtc_happened_on_device``), the
    maker (``has_author`` from a step, else from the model). ``represents``
    (the name kept, the meaning «visible in», MICRO-COL3): the units visible
    in the model as :func:`s3dgraphy.visible_in.units_visible_in` reads them
    (an annotation on the model, ``has_linked_resource`` from a unit,
    ``has_documentation`` to a document of the model, the old ``unit → RM``),
    then what the card read before and that reading does not hold — another
    node linking the model (``has_linked_resource``, not a document nor a
    representation model) and a non-stratigraphic node a document of the
    model documents (a sample, a bag) — so nothing it said is lost. The placement is
    the one IN FORCE (:func:`s3dgraphy.geometry.registration.
    registration_in_force`), its origins declared or deduced
    (:func:`s3dgraphy.photogrammetry.placement_origins_of`). Every field
    found is the source the graph kept for it (``field_sources``: ``file``
    or ``declared``, on the model's resource and on the registration in
    force), else ``graph``; every other ``ask``. The unit is the model's
    resource's (``data.unit``, node datamodel 1.6.91); for a graph written
    before (dev242: the unit in the registration's ``raw_values``) it is read
    there — the registration in force, else the latest that says one. The raw
    values (``file_hints``) come from the registration in force. ``placed``
    says whether the placement in force places the model
    (:func:`s3dgraphy.photogrammetry.is_placed`: ``False`` is «to be
    placed»), ``withdrawn`` the measured placement a later one withdrew
    (:func:`placement_withdrawn_of`). A reading: nothing is written.

    Works on a model written by :func:`build_model_card_delta` and on one
    produced by :func:`s3dgraphy.photogrammetry.build_photogrammetry_delta`.
    """
    model = _node(graph, model_id)
    if model is None:
        return None
    edges = list(getattr(graph, "edges", None) or [])

    def sources_of(target: str, edge_type: str) -> List[str]:
        return [e.edge_source for e in edges
                if e.edge_type == edge_type and e.edge_target == target]

    def targets_of(source: str, edge_type: str) -> List[str]:
        return [e.edge_target for e in edges
                if e.edge_type == edge_type and e.edge_source == source and not is_revision(e)]

    acquisitions: List[Any] = []
    processes: List[Any] = []
    for sid in sources_of(model_id, EDGE_HAD_OUTPUT):
        step = _node(graph, sid)
        nt = getattr(step, "node_type", None)
        if nt == "dtc_acquisition":
            acquisitions.append(step)
        elif nt == "dtc_process":
            processes.append(step)
            for iid in targets_of(sid, EDGE_HAD_INPUT):
                inp = _node(graph, iid)
                if getattr(inp, "node_type", None) == "dtc_acquisition":
                    acquisitions.append(inp)
    acq = acquisitions[0] if acquisitions else None
    proc = processes[0] if processes else None

    card = ModelCard()
    ad, pd, md = _data(acq), _data(proc), _data(model)
    kind = ad.get("dtc_kind")
    method = {v: k for k, v in CAPTURE_KIND.items()}.get(kind)
    if method is None and proc is not None:
        method = "photogrammetry" if pd.get("dtc_kind") == "photogrammetry" else "existing"
    card.method = method
    card.date = _text(ad.get("date") or ad.get("taken_at") or pd.get("date"))
    card.app = _first_software(ad) if acq is not None else None
    card.software = _first_software(pd) if proc is not None else None
    if proc is not None and pd.get("dtc_kind") and pd.get("dtc_kind") != PROCESS_KIND.get(method or ""):
        card.process_kind = pd.get("dtc_kind")

    for step in [s for s in (acq, proc) if s is not None]:
        for did in targets_of(step.node_id, EDGE_ON_DEVICE):
            dev = _node(graph, did)
            if dev is not None:
                card.device = _record({k: _data(dev).get(k) for k in ("make", "model", "serial")})
                break
        if card.device:
            break

    for sid in [s.node_id for s in (acq, proc) if s is not None] + [model_id]:
        found = [a for a in targets_of(sid, EDGE_HAS_AUTHOR) if not is_model(_node(graph, a))]
        if found:
            who = _node(graph, found[0])
            wd = _data(who)
            orcid = wd.get("orcid")
            card.made_by = {"name": str(getattr(who, "name", "") or wd.get("name") or "")}
            if orcid and orcid != "noorcid":
                card.made_by["orcid"] = orcid
            break

    # MICRO-COL3: the units VISIBLE in the model, one reading for everybody
    from .visible_in import units_visible_in
    represents: List[str] = [r["unit"] for r in units_visible_in(graph, model_id)]
    # …and what the card read before that the reading leaves out (another
    # holder of the model, a sample or a bag the document documents)
    for sid in sources_of(model_id, EDGE_LINKED_RESOURCE):
        holder = _node(graph, sid)
        nt = getattr(holder, "node_type", None)
        if nt == "document":
            represents += sources_of(sid, "has_documentation")
        elif nt == "representation_model":
            represents += [u for u in sources_of(sid, "has_representation_model")
                           if getattr(_node(graph, u), "node_type", None)
                           not in ("document", "EpochNode")]
        elif holder is not None:
            represents.append(sid)
    card.represents = list(dict.fromkeys(represents))

    from .geometry.registration import registration_in_force, registrations_on
    from .photogrammetry import is_placed, placement_origins_of
    t = registration_in_force(graph, model_id)
    td: Dict[str, Any] = {}
    # the unit: the resource's; else, in a graph written by dev242, the
    # registration's raw values (the one in force, else the latest saying one)
    unit_source: Optional[str] = None
    card.unit = _text(md.get("unit"))
    if card.unit:
        unit_source = (md.get("field_sources") or {}).get("unit") \
            if isinstance(md.get("field_sources"), dict) else None
    else:
        older = [r for r in registrations_on(graph, model_id) if r is not t]
        for r in ([t] if t is not None else []) + list(reversed(older)):
            rd = _data(r)
            raw = rd.get("raw_values") if isinstance(rd.get("raw_values"), dict) else {}
            if _text(raw.get("unit")):
                card.unit = _text(raw.get("unit"))
                said = rd.get("field_sources")
                unit_source = said.get("unit") if isinstance(said, dict) else None
                break
    if t is not None:
        td = _data(t)
        raw = td.get("raw_values") if isinstance(td.get("raw_values"), dict) else {}
        card.file_hints = {k: float(raw[k]) for k in RAW_KEYS
                           if _number(raw.get(k)) is not None}
        for component, origin in placement_origins_of(graph, t.node_id).items():
            if origin is None:
                continue
            said: Dict[str, Any] = {"origin": origin}
            sensor = td.get(f"{component}_sensor")
            if sensor:
                said["sensor"] = sensor
            card.placement[component] = said

    media = _text(md.get("media_type")) or ""
    card.format = {v: k for k, v in MEDIA_TYPES.items()}.get(media)
    kept: Dict[str, str] = {}
    for holder in (md, td):
        said = holder.get("field_sources")
        if isinstance(said, dict):
            kept.update({str(k): str(v) for k, v in said.items()
                         if v in STORED_SOURCES and k != "unit"})
    if unit_source in STORED_SOURCES:
        kept["unit"] = unit_source
    values = {"made_by": card.made_by, "date": card.date, "method": card.method,
              "device": card.device, "app": card.app, "software": card.software,
              "unit": card.unit, "represents": card.represents}
    values.update({f"placement.{c}": card.placement.get(c) for c in COMPONENTS})
    card.sources = {k: (kept.get(k, FROM_GRAPH) if v else TO_ASK)
                    for k, v in values.items()}
    card.placed = is_placed(graph, model_id)
    card.withdrawn = placement_withdrawn_of(graph, model_id)
    return card


__all__ = ["ModelCard", "ModelCardDelta", "METHODS", "COMPONENTS", "ORIGINS",
           "PRIOR_SENSORS", "FIELDS", "RESOURCE_FIELDS", "STORED_SOURCES",
           "RAW_KEYS", "FROM_FILE", "TO_ASK", "DECLARED",
           "FROM_GRAPH", "MEDIA_TYPES", "kind_of", "placement_from",
           "read_model_card", "build_model_card_delta", "model_card_of",
           "stored_sources", "placement_withdrawn_of", "PLACEMENT_FIELDS"]
