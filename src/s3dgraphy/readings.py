"""WHAT AN EXTRACTOR TAKES IN — MICRO-PT18 (E.D., 8 Dec 2026).

«Quando si aggiungono campi nuovi non devono essere nel ``data`` del nodo, ma
proprietà agganciate secondo le regole dell'Extended Matrix: proprietà di
unità stratigrafiche, oppure proprietà legate all'estrattore» (E.D.). This
module is THE GRAMMAR of that rule; it computes nothing on a grid.

The three places a fact can be, and what goes where:

* ON THE EXTRACTOR stays only what describes THE ACT: its tie to the document
  and to the region (``extracted_from``), the passage read (its
  ``description``), who and when (``act_start`` / ``act_end``, the DTC), the
  type of the act (``em_kind``, a classification of the node) and the row it
  read (``record``: which table, which row, by which mapping — the place on
  the source, as a region is the place on an image).
* WHAT IS STATED ABOUT WHAT WAS READ is a PropertyNode whose
  ``has_data_provenance`` is the extractor — the FIRST SHORE of the bridge
  (:func:`assert_reading`): the type of evidence (``evidence_type_max`` /
  ``_min``: a PQ code, a concept of a vocabulary), the category
  (``evidence_category``), the time the content refers to
  (``refers_to_time``), the values read (``elevation_max_absolute`` /
  ``_min_absolute``, ``depth_top`` / ``depth_bottom``). When the unit the
  reading describes exists, the bridge is COMPLETED with one more edge, the
  SECOND SHORE: ``has_property`` unit → property (:func:`link_reading`). No
  edge changes type, no property moves or doubles («non cambierei il tipo di
  collegamento in corsa»). A property with its provenance and no unit is
  the state «to link» (:func:`unlinked_readings`, the Review of PT15).
* THE PLACE OF A SOUNDING IS READ ON ITS RECORD (MICRO-PT21, E.D. 8 Dec
  2026: «boccaforo e inclinazione sono letture»): the COLLAR (boccaforo: its
  position, one value [E, N] with its CRS, and its height, a quale on its
  own) is what the extractor of the HEAD of the record states
  (``<document>.head``: ``absolute_position``, ``elevation``); the AXIS
  (inclination, azimuth) what the extractor ``<document>.axis`` states
  (``orientation``) — both on the same record, with their provenance only,
  never properties of the document (:func:`set_head`). Never a
  ``collar_elevation`` in ``data``.
* THE «WHERE» OF THE UNIT IS THE DECLARED RESULT OF A COMPUTATION
  (:func:`declare_place`): a COMBINER (the place combiner, ``<reading>.place``)
  combines the head, the axis and the reading (its depth along the core) and
  WRITES ON THE UNIT — the USD of the tract — its ``absolute_position`` (the
  point of the top of the tract on the axis, [E, N], ``data.crs``) and, when
  the reading gives depths and not heights, its ``elevation_max_absolute`` /
  ``_min_absolute`` (collar − depth·cos i), each with ``has_data_provenance``
  → the combiner. Not a position of the extractor: the extractor stays on
  the record (one representation, 2D).

SCOPE (MICRO-PT21, em_qualia_types 1.6.26: ``scope`` = ``unit`` | ``act``):
a quale of scope ``act`` says something of THE READING, not of the unit —
the type of evidence (a PQ code: «this height is a lower bound»), the depth
along the core (the place on the record), the time the content refers to,
the parameters of a computation. Its property keeps its provenance only and
is NEVER tied to a unit (:func:`link_reading` skips it; the Review «to link»
does not count it). A quale of scope ``unit`` (heights, position, category)
is tied to the unit by the second shore. Undeclared = ``unit``.

:func:`reading_position` gives the place of a reading in the world from the
record's head and axis and the depth along the core — the same light
transformation (a sine and a cosine) the place combiner writes on the unit.
A reading that states its own place (a spot height in a publication: «at E,
N the height is z») carries it as its own ``absolute_position``.

THE PARAMETERS OF A COMPUTATION (MICRO-PT18 §7, coherent with PT17: the
computation is in the plugin, its description is grammar) are properties of
the combiner with the same rule — ``has_data_provenance`` → the combiner:
``computation_parameter`` (value and ORIGIN: declared · remembered ·
calibrated · default) and ``computation_descriptor`` (method, tool, software,
CRS, grid, filter, metrics, result) (:func:`write_descriptor`,
:func:`read_descriptor`).

The files written before MICRO-PT18 carry those facts in ``data``, the files
of MICRO-PT18 the collar and the axis as properties of the document and
every reading tied to its unit: :func:`migrate` moves both to this form,
idempotently, and :func:`data_keys` lists what is left (the test «no new key
in data»).
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .data_to_nodes import qualifier_of, set_qualifier

#: a category declared natural says the origin of what was read (MICRO-PYA8)
ORIGIN_QUALE = "origin_type"

# ── the qualia (em_qualia_types 1.6.25) ─────────────────────────────────────

#: the heights a reading gives (they existed: em_qualia_types)
HEIGHT_QUALIA = ("elevation_max_absolute", "elevation_min_absolute")
#: the type of evidence of the top / the bottom: a code of a vocabulary (a PQ
#: code of em-spot-height-type), as written; its IRI the term of the property
#: (``crm:P2_has_type`` to the concept, ``terms.term_of``)
TYPE_QUALIA = ("evidence_type_max", "evidence_type_min")
#: the category of the reading (GEO, TA… the acronym of a table, a concept of a
#: community's vocabulary); ``data.natural`` / ``data.present`` / ``data.label``
CATEGORY_QUALE = "evidence_category"
#: the depth read along the core, from the collar, of the top / the bottom (m)
DEPTH_QUALIA = ("depth_top", "depth_bottom")
#: the time the content refers to, as the person interprets it (MICRO-PT14):
#: value ``{from, to, from_epoch, to_epoch, uncertainty, set_by, note}``
REFERS_QUALE = "refers_to_time"
#: every quale a reading states about what it read
READING_QUALIA = HEIGHT_QUALIA + TYPE_QUALIA + (CATEGORY_QUALE,) + DEPTH_QUALIA + (REFERS_QUALE,)

#: a place in the world: ONE value [E, N] with ``data.crs`` (MICRO-PT21: the
#: height is a quale of its own) — the collar the head of a record reads, the
#: place of a unit its place combiner writes, the place a reading states of
#: itself ([E, N, Z] read in files before MICRO-PT21)
POSITION_QUALE = "absolute_position"
#: the height of the collar the head of a record reads (m), on its own
COLLAR_QUALE = "elevation"
#: the axis of a sounding: ``{inclination, azimuth}`` in degrees —
#: inclination from the VERTICAL (0 = vertical), azimuth clockwise from the
#: grid north of the CRS (the quale ``orientation``: its tilt and azimuth)
ORIENTATION_QUALE = "orientation"
#: what the head and the axis of a record state: the place of the record, cited
#: by the place combiners, never a unit's (not «to link»)
PLACE_QUALIA = (POSITION_QUALE, COLLAR_QUALE, ORIENTATION_QUALE)
#: a field of the record kept as read (a control: ATTGEO), the name = the field
FIELD_QUALE = "record_field"

#: the parameters and the descriptor of a computation (on a combiner)
PARAM_QUALE = "computation_parameter"
DESCRIPTOR_QUALE = "computation_descriptor"

#: the two scopes of a quale (MICRO-PT21, em_qualia_types 1.6.26)
SCOPE_UNIT, SCOPE_ACT = "unit", "act"

#: the ORIGIN of a parameter (MICRO-PT13)
PARAM_ORIGINS = ("declared", "remembered", "calibrated", "default")

#: the keys that left ``data`` with MICRO-PT18 (by node type): a file that still
#: has them is migrated by :func:`migrate`
LEGACY_KEYS = {
    "extractor": ("spot_height", "refers_to"),
    "document": ("collar_elevation",),
    "combiner": ("interpolation", "burial_map"),
}


# ── small helpers ────────────────────────────────────────────────────────────

def _type_of(node: Any) -> str:
    return str(getattr(node, "node_type", "") or type(node).__name__)


def _data(node: Any) -> Dict[str, Any]:
    d = getattr(node, "data", None)
    return d if isinstance(d, dict) else {}


def _quale(p: Any) -> Optional[str]:
    return getattr(p, "property_type", None) or _data(p).get("property_type") or getattr(p, "name", None)


def _value(p: Any) -> Any:
    v = getattr(p, "value", None)
    return _data(p).get("value") if v is None else v


def _num(v: Any) -> Optional[float]:
    if v is None or v == "" or isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def index(graph: Any) -> Dict[str, Any]:
    """One pass on the nodes and the edges: ``{nodes, out, in}`` (by type)."""
    out: Dict[Tuple[str, str], List[str]] = {}
    inn: Dict[Tuple[str, str], List[str]] = {}
    for e in graph.edges:
        out.setdefault((e.edge_source, e.edge_type), []).append(e.edge_target)
        inn.setdefault((e.edge_target, e.edge_type), []).append(e.edge_source)
    return {"nodes": {n.node_id: n for n in graph.nodes}, "out": out, "in": inn}


def _edge(graph: Any, a: str, b: str, t: str) -> Optional[str]:
    eid = f"{a}__{t}__{b}"
    if graph.find_edge_by_id(eid) is None:
        graph.add_edge(eid, a, b, t)
        return eid
    return None


def _put(graph: Any, pid: str, quale: str, value: Any, *, name: Optional[str] = None,
         attrs: Optional[Dict[str, Any]] = None, description: Optional[str] = None) -> Any:
    """Create or update the PropertyNode ``pid`` (quale, value, its attributes
    in its own ``data`` — the attributes a quale declares, as ``color`` its
    reading_condition)."""
    from .nodes.property_node import PropertyNode  # noqa: PLC0415
    p = graph.find_node_by_id(pid)
    from .terms import clear_term, convert  # noqa: PLC0415
    extra = {k: v for k, v in (attrs or {}).items() if v is not None}
    if p is None:
        p = PropertyNode(pid, name or quale, value=value, property_type=quale,
                         description=description if description is not None else "",
                         data={"property_type": quale, "value": value, **extra})
        graph.add_node(p)
    else:
        p.data.pop("range", None)            # one value replaces it (MICRO-COL10)
        p.value = value
        p.data["value"] = value
        clear_term(p, graph)
        p.data["property_type"] = quale
        for k in [k for k in p.data if k not in ("property_type", "value") and k not in extra
                  and k in _ATTR_KEYS]:
            del p.data[k]
        p.data.update(extra)
    convert(graph, p)                        # the term is a relation (MICRO-VOC1)
    return p


def _attrs_of(graph: Any, p: Any) -> Dict[str, Any]:
    """The attributes of a reading property, with its term in the form the readers
    of a reading know: ``concept`` the IRI, ``vocabulary`` ``{scheme, version}`` of
    a scheme, or the id of a package."""
    from .terms import is_iri, term_of  # noqa: PLC0415
    out = {k: v for k, v in _data(p).items() if k in _ATTR_KEYS}
    term = term_of(p, graph)
    if term:
        out["concept"], vocabulary = term["concept"], term.get("vocabulary")
        if vocabulary:
            out["vocabulary"] = ({"scheme": vocabulary, "version": term.get("version")}
                                 if is_iri(vocabulary) else vocabulary)
    return out


#: the attributes a reading property may carry in its own data (declared in
#: em_qualia_types 1.6.25): the rest of a property's data is not touched
_ATTR_KEYS = ("concept", "qualifier", "vocabulary", "label", "natural", "present", "crs", "reference",
              "field", "family", "key", "origin", "remembered", "note", "calibration", "unit", "side", "order")


# ── the scope of a quale (MICRO-PT21) ────────────────────────────────────────

def scope_of(quale: Any) -> str:
    """The SCOPE the vocabulary of the qualia declares for ``quale``
    (em_qualia_types 1.6.26): ``act`` — it says something of the reading (the
    type of evidence, the depth along the core, the time referred to, the
    parameters of a computation), never tied to a unit — or ``unit`` (the
    default: heights, position, category…)."""
    from .terms import _qualia_table  # noqa: PLC0415
    qualia, aliases = _qualia_table()
    key = str(quale or "").strip().lower()
    q = qualia.get(key) or qualia.get(aliases.get(key, ""))
    sc = (q or {}).get("scope")
    return SCOPE_ACT if sc == SCOPE_ACT else SCOPE_UNIT


def is_act(quale: Any) -> bool:
    """Is ``quale`` of scope ``act`` (never tied to a unit)?"""
    return scope_of(quale) == SCOPE_ACT


# ── the first shore and the second: a reading ───────────────────────────────

def reading_id(extractor_id: str, quale: str) -> str:
    """The stable id of what an extractor states with ``quale``."""
    return f"{extractor_id}.{quale}"


def assert_reading(graph: Any, extractor_id: str, quale: str, value: Any, *,
                   attrs: Optional[Dict[str, Any]] = None, property_id: Optional[str] = None,
                   name: Optional[str] = None) -> str:
    """What the extractor STATES about what it read: the PropertyNode
    (``quale``, ``value``, its ``attrs``) with ``has_data_provenance`` → the
    extractor — the first shore. Stable id (``<extractor>.<quale>``, or the
    one an existing property already has): asserting again updates. → its id."""
    x = graph.find_node_by_id(extractor_id)
    if x is None or _type_of(x) != "extractor":
        raise ValueError(f"{extractor_id!r} is not an extractor of the graph")
    pid = property_id or _existing(graph, extractor_id, quale) or reading_id(extractor_id, quale)
    _put(graph, pid, quale, value, name=name, attrs=attrs)
    _edge(graph, pid, extractor_id, "has_data_provenance")
    return pid


def _existing(graph: Any, extractor_id: str, quale: str, ix: Optional[Dict[str, Any]] = None) -> Optional[str]:
    if ix is not None:
        cands = ix["in"].get((extractor_id, "has_data_provenance"), [])
        nodes = ix["nodes"]
    else:
        cands = [e.edge_source for e in graph.edges
                 if e.edge_target == extractor_id and e.edge_type == "has_data_provenance"]
        nodes = None
    for pid in cands:
        p = nodes.get(pid) if nodes is not None else graph.find_node_by_id(pid)
        if p is not None and _type_of(p) == "property" and _quale(p) == quale:
            return pid
    return None


def clear_reading(graph: Any, extractor_id: str, quale: str) -> Optional[str]:
    """The statement ``quale`` of the extractor withdrawn (its PropertyNode
    removed with its edges), if there was one. → the id removed."""
    pid = _existing(graph, extractor_id, quale)
    if pid is not None:
        from .terms import clear_term  # noqa: PLC0415
        clear_term(graph.find_node_by_id(pid), graph)
        graph.remove_node(pid)
    return pid


def link_reading(graph: Any, extractor_id: str, unit_id: str, *,
                 qualia: Optional[Sequence[str]] = None) -> List[str]:
    """The SECOND SHORE: the unit the reading describes ``has_property`` the
    properties the extractor already states of scope ``unit`` (all of them,
    or those of ``qualia``). A quale of scope ``act`` (the type of evidence,
    the depth along the core, the time referred to: MICRO-PT21) is NEVER
    tied, even when asked. Only edges are ADDED; nothing moves, nothing
    changes type, nothing is doubled. → the edge ids added."""
    if graph.find_node_by_id(unit_id) is None:
        raise KeyError(f"no node {unit_id!r} in this graph")
    want = set(qualia) if qualia else None
    added = []
    for e in list(graph.edges):
        if e.edge_target != extractor_id or e.edge_type != "has_data_provenance":
            continue
        p = graph.find_node_by_id(e.edge_source)
        if p is None or _type_of(p) != "property":
            continue
        q = _quale(p)
        if is_act(q):
            continue
        if (want is None and q in READING_QUALIA) or (want is not None and q in want):
            eid = _edge(graph, unit_id, p.node_id, "has_property")
            if eid:
                added.append(eid)
    return added


def unlink_act(graph: Any) -> List[str]:
    """The ``has_property`` edges that tie a property of scope ``act`` stated
    by an extractor to a unit (MICRO-PT18 tied them all) REMOVED: the
    property stays, with its provenance. → the edge ids removed."""
    ix = index(graph)
    drop = []
    for e in graph.edges:
        if e.edge_type != "has_property":
            continue
        p = ix["nodes"].get(e.edge_target)
        if p is None or _type_of(p) != "property" or not is_act(_quale(p)):
            continue
        if any(_type_of(ix["nodes"].get(x)) == "extractor"
               for x in ix["out"].get((p.node_id, "has_data_provenance"), [])):
            drop.append(e.edge_id)
    if drop:
        graph.remove_edges(drop)
    return drop


def readings_of(graph: Any, extractor_id: str, *, index: Optional[Dict[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    """What an extractor states: ``{quale: {value, property, units, **attrs}}``
    for every property whose provenance is the extractor (one per quale: the
    first found)."""
    ix = index or globals()["index"](graph)
    nodes = ix["nodes"]
    out: Dict[str, Dict[str, Any]] = {}
    for pid in ix["in"].get((extractor_id, "has_data_provenance"), []):
        p = nodes.get(pid)
        if p is None or _type_of(p) != "property":
            continue
        q = _quale(p)
        if not q or q in out:
            continue
        attrs = _attrs_of(graph, p)
        out[q] = {"value": _value(p), "property": pid, "units": list(ix["in"].get((pid, "has_property"), [])),
                  **attrs}
        said = qualifier_of(graph, p)            # on the edge to its source (MICRO-PYA8)
        if said:
            out[q]["qualifier"] = said
    return out


def unlinked_readings(graph: Any) -> List[Dict[str, Any]]:
    """The state «to link» (MICRO-PT15, Review): a property of scope ``unit``
    an extractor states (provenance), or a place combiner writes, that no
    unit has yet. Not counted (MICRO-PT21): the qualia of scope ``act``, and
    what the head and the axis of a record state (the place of the record,
    cited by the place combiners: :func:`is_place_reading`). ``[{property,
    quale, extractor}]`` (``extractor`` the combiner for what it writes), by
    extractor."""
    ix = index(graph)
    out = []
    for n in graph.nodes:
        if _type_of(n) != "property":
            continue
        q = _quale(n)
        if q not in READING_QUALIA + (POSITION_QUALE,) or is_act(q):
            continue
        if ix["in"].get((n.node_id, "has_property")):
            continue
        for x in ix["out"].get((n.node_id, "has_data_provenance"), []):
            t = _type_of(ix["nodes"].get(x))
            if t == "extractor" and not is_place_reading(graph, x, index=ix):
                out.append({"property": n.node_id, "quale": q, "extractor": x})
            elif t == "combiner" and _is_place_combiner(ix, x):
                out.append({"property": n.node_id, "quale": q, "extractor": x})
    out.sort(key=lambda r: (r["extractor"], r["quale"]))
    return out


# ── the head of a record: the georeference of the sounding ──────────────────

def head_id(document_id: str) -> str:
    """The extractor of the HEAD of a record (where the collar is)."""
    return f"{document_id}.head"


def axis_id(document_id: str) -> str:
    """The extractor of the AXIS of a record (inclination, azimuth)."""
    return f"{document_id}.axis"


def _reading_extractor(graph: Any, xid: str, document_id: str, name: str, description: str) -> None:
    from .nodes.extractor_node import ExtractorNode  # noqa: PLC0415
    if graph.find_node_by_id(xid) is None:
        graph.add_node(ExtractorNode(xid, name, description=description))
    _edge(graph, xid, document_id, "extracted_from")


def set_head(graph: Any, document_id: str, *, position: Optional[Sequence[Any]] = None,
             crs: Optional[str] = None, inclination: Any = None, azimuth: Any = None,
             fields: Optional[Dict[str, Any]] = None, name: Optional[str] = None) -> Dict[str, Any]:
    """THE PLACE OF A SOUNDING, READ ON ITS RECORD (MICRO-PT21): the extractor
    of the head (``<document>.head``, extracted_from the document) states the
    collar — ``absolute_position`` [E, N] (``data.crs``) and, when given,
    ``elevation`` (the collar's height, a quale of its own); the extractor of
    the axis (``<document>.axis``) states ``orientation`` {inclination (from
    the vertical), azimuth} when given (absent = vertical). With their
    provenance only: NOT properties of the document. ``position`` is [E, N]
    or [E, N, Z]. The fields KEPT as read (``record_field``, name = the field:
    a control such as ATTGEO) stay the document's, read by the head.
    Idempotent. → ``{extractor, axis, position, elevation, orientation,
    fields}``."""
    doc = graph.find_node_by_id(document_id)
    if doc is None or _type_of(doc) != "document":
        raise ValueError(f"{document_id!r} is not a document of the graph")
    dname = getattr(doc, "name", None) or document_id
    xid = head_id(document_id)
    _reading_extractor(graph, xid, document_id, name or f"{dname} · testa",
                       "The head of the record: the collar of the sounding (position, height)")
    out: Dict[str, Any] = {"extractor": xid, "axis": None, "position": None, "elevation": None,
                           "orientation": None, "fields": []}
    # a record of MICRO-PT18: the collar and the axis were the document's
    for q in (POSITION_QUALE, ORIENTATION_QUALE):
        old = f"{document_id}.{q}"
        if graph.find_node_by_id(old) is not None:
            graph.remove_node(old)
    if position is not None:
        pos = [_num(position[0]), _num(position[1])]
        z = _num(position[2]) if len(position) > 2 else None
        if pos[0] is None or pos[1] is None:
            raise ValueError("a position is [E, N] or [E, N, Z]")
        if not crs:
            raise ValueError("declare the CRS of the position (EPSG:<n>): a sounding is a place in the world")
        out["position"] = assert_reading(graph, xid, POSITION_QUALE, pos, attrs={"crs": crs})
        if z is not None:
            out["elevation"] = assert_reading(graph, xid, COLLAR_QUALE, z, attrs={"unit": "m"})
        else:
            clear_reading(graph, xid, COLLAR_QUALE)
    if inclination is not None or azimuth is not None:
        aid = axis_id(document_id)
        _reading_extractor(graph, aid, document_id, f"{dname} · asse",
                           "The axis of the sounding read on the record: inclination from the vertical, azimuth")
        o = {"inclination": _num(inclination) or 0.0, "azimuth": _num(azimuth) or 0.0}
        out["axis"] = aid
        out["orientation"] = assert_reading(graph, aid, ORIENTATION_QUALE, o, attrs={"unit": "deg"})
    for k, v in (fields or {}).items():
        pid = f"{document_id}.field.{_slug(k)}"
        _put(graph, pid, FIELD_QUALE, v, name=str(k), attrs={"field": str(k)})
        _edge(graph, document_id, pid, "has_property")
        _edge(graph, pid, xid, "has_data_provenance")
        out["fields"].append(pid)
    return out


def _slug(s: Any) -> str:
    return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in str(s))


def head_of(graph: Any, document_id: Optional[str], *, index: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The place of a sounding as its record reads it: ``{position [E, N,
    Z|None], crs, inclination, azimuth, fields {name: value}, head, axis}`` —
    the head's ``absolute_position`` and ``elevation``, the axis'
    ``orientation`` (MICRO-PT21); a record of MICRO-PT18 (the document's
    properties) is read the same. None when it has no position."""
    if not document_id:
        return None
    ix = index or globals()["index"](graph)
    nodes = ix["nodes"]
    out: Dict[str, Any] = {"position": None, "crs": None, "inclination": 0.0, "azimuth": 0.0, "fields": {},
                           "head": None, "axis": None}
    hid, aid = head_id(document_id), axis_id(document_id)
    if hid in nodes:
        rd = readings_of(graph, hid, index=ix)
        pos = rd.get(POSITION_QUALE)
        if pos and isinstance(pos.get("value"), (list, tuple)) and len(pos["value"]) >= 2:
            v = pos["value"]
            z = _num((rd.get(COLLAR_QUALE) or {}).get("value"))
            if z is None and len(v) > 2:
                z = _num(v[2])
            out["position"] = [_num(v[0]), _num(v[1]), z]
            out["crs"] = pos.get("crs")
            out["head"] = hid
    if aid in nodes:
        o = (readings_of(graph, aid, index=ix).get(ORIENTATION_QUALE) or {}).get("value")
        if isinstance(o, dict):
            out["inclination"] = _num(o.get("inclination")) or 0.0
            out["azimuth"] = _num(o.get("azimuth")) or 0.0
            out["axis"] = aid
    for pid in ix["out"].get((document_id, "has_property"), []):
        p = nodes.get(pid)
        if p is None:
            continue
        q = _quale(p)
        if q == POSITION_QUALE and out["position"] is None:
            # MICRO-PT18: the collar [E, N, Z] as the document's property
            v = _value(p)
            if isinstance(v, (list, tuple)) and len(v) >= 2:
                out["position"] = [_num(v[0]), _num(v[1]), _num(v[2]) if len(v) > 2 else None]
                out["crs"] = _data(p).get("crs")
        elif q == ORIENTATION_QUALE and out["axis"] is None:
            v = _value(p) if isinstance(_value(p), dict) else {}
            out["inclination"] = _num(v.get("inclination")) or 0.0
            out["azimuth"] = _num(v.get("azimuth")) or 0.0
        elif q == FIELD_QUALE:
            out["fields"][_data(p).get("field") or getattr(p, "name", pid)] = _value(p)
    if out["position"] is None:
        # a file before MICRO-PT18 not migrated yet: the collar in data
        return None
    return out


def is_place_reading(graph: Any, extractor_id: str, *, index: Optional[Dict[str, Any]] = None) -> bool:
    """Does the extractor read THE PLACE OF A RECORD — the head or the axis of
    a sounding (MICRO-PT21)? It is when it states nothing but the place
    qualia (position, height of the collar, orientation; the fields kept on
    the record) and is the head or
    the axis of the document it reads, or a place combiner cites it.

    Confirmed by E.D. (MICRO-PT23, answer to PT21 (a), 8 Dec 2026): the
    readings of the head and of the axis are recognised by their ROLE (this
    function), not by a third qualia scope «source» — the qualia vocabulary
    keeps ``unit`` and ``act`` only."""
    ix = index or globals()["index"](graph)
    rd = readings_of(graph, extractor_id, index=ix)
    # the head also reads the fields kept on the record (record_field)
    if not rd or any(q not in PLACE_QUALIA + (FIELD_QUALE,) for q in rd):
        return False
    doc = _document_of(ix, extractor_id)
    if doc and extractor_id in (head_id(doc), axis_id(doc)):
        return True
    return any(_is_place_combiner(ix, c) for c in ix["in"].get((extractor_id, "combines"), []))


def along(head: Dict[str, Any], depth: float) -> List[Optional[float]]:
    """The point at ``depth`` metres ALONG THE AXIS of a sounding from its
    collar: E + d·sin(i)·sin(a), N + d·sin(i)·cos(a), Z − d·cos(i) (i the
    inclination from the vertical, a the azimuth clockwise from grid north).
    Z is None when the collar has no height."""
    e, n, z = head["position"][0], head["position"][1], head["position"][2]
    i = math.radians(head.get("inclination") or 0.0)
    a = math.radians(head.get("azimuth") or 0.0)
    d = float(depth)
    return [e + d * math.sin(i) * math.sin(a), n + d * math.sin(i) * math.cos(a),
            None if z is None else z - d * math.cos(i)]


def _at_height(head: Dict[str, Any], z: float) -> List[Optional[float]]:
    """The point of the axis at the absolute height ``z``: the depth along
    the axis is (Z collar − z) / cos(i); a vertical sounding, or one whose
    collar has no height, is at its collar's E, N."""
    i = math.radians(head.get("inclination") or 0.0)
    zc = head["position"][2]
    if zc is None or abs(math.cos(i)) < 1e-9 or not i:
        return [head["position"][0], head["position"][1], z]
    p = along(head, (zc - z) / math.cos(i))
    return [p[0], p[1], z]


def reading_position(graph: Any, extractor_id: str, *, index: Optional[Dict[str, Any]] = None,
                     document: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """WHERE A READING IS IN THE WORLD: ``{position [E, N], crs, top [E, N,
    Z]|None, bottom [E, N, Z]|None, source}``.

    In order: (1) the reading's OWN ``absolute_position`` (it states its
    place; its height the ``elevation`` it states, else its heights) —
    ``source`` ``reading``; (2) the place its RECORD reads (:func:`head_of`:
    the head, the axis) with the depths along the core (``depth_top`` /
    ``depth_bottom``), else its heights placed on the axis — ``document``:
    the same transformation the place combiner writes on the unit
    (:func:`declare_place`); (3) a region in the coordinates of the world (a
    file before MICRO-PT18, a point drawn in the Space) — ``region``. The
    heights are those it states or, a depth along the core, those its place
    combiner wrote (:func:`heights_of`). None when nothing places it."""
    ix = index or globals()["index"](graph)
    nodes = ix["nodes"]
    rd = readings_of(graph, extractor_id, index=ix)
    hs = heights_of(graph, extractor_id, index=ix)
    zt = _num((hs.get(HEIGHT_QUALIA[0]) or {}).get("value"))
    zb = _num((hs.get(HEIGHT_QUALIA[1]) or {}).get("value"))
    own = rd.get(POSITION_QUALE)
    if own and isinstance(own.get("value"), (list, tuple)) and len(own["value"]) >= 2:
        e, n = _num(own["value"][0]), _num(own["value"][1])
        if e is not None and n is not None:
            zo = _num((rd.get(COLLAR_QUALE) or {}).get("value"))
            if zt is None and zo is not None:
                zt = zo
            return {"position": [e, n], "crs": own.get("crs"), "source": "reading",
                    "top": None if zt is None else [e, n, zt], "bottom": None if zb is None else [e, n, zb]}
    doc = document or _document_of(ix, extractor_id)
    head = head_of(graph, doc, index=ix) if doc else None
    if head is not None:
        return _on_axis(head, rd, zt, zb)
    from .nodes.annotation_region_node import is_world_crs  # noqa: PLC0415
    for t in ix["out"].get((extractor_id, "extracted_from"), []):
        r = nodes.get(t)
        if r is None or _type_of(r) != "annotation_region":
            continue
        crs = getattr(r, "crs", None) or _data(r).get("crs")
        coords = getattr(r, "coords", None) or _data(r).get("coords") or []
        if not is_world_crs(crs) or not coords or len(coords[0]) < 2:
            continue
        c = coords[0]
        z = _num(c[2]) if len(c) > 2 else None
        return {"position": [float(c[0]), float(c[1])], "crs": crs, "source": "region", "region": t,
                "top": [float(c[0]), float(c[1]), zt if zt is not None else z],
                "bottom": None if zb is None else [float(c[0]), float(c[1]), zb]}
    return None


# ── the place combiner: the «where» of the unit (MICRO-PT21) ────────────────

def place_id(extractor_id: str) -> str:
    """The id of the place combiner of a reading."""
    return f"{extractor_id}.place"


def _is_place_combiner(ix: Dict[str, Any], cid: str) -> bool:
    """A combiner that combines the head (or the axis) of a record: it writes
    the place of a unit."""
    if _type_of(ix["nodes"].get(cid)) != "combiner":
        return False
    for x in ix["out"].get((cid, "combines"), []):
        doc = _document_of(ix, x)
        if doc and x in (head_id(doc), axis_id(doc)):
            return True
    return False


def place_combiner_of(graph: Any, extractor_id: str, *, index: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """The place combiner that combines the reading ``extractor_id`` with the
    head of its record, if any (not for the head itself)."""
    ix = index or globals()["index"](graph)
    doc = _document_of(ix, extractor_id)
    if doc and extractor_id in (head_id(doc), axis_id(doc)):
        return None
    for c in ix["in"].get((extractor_id, "combines"), []):
        if _is_place_combiner(ix, c):
            return c
    return None


def heights_of(graph: Any, extractor_id: str, *, index: Optional[Dict[str, Any]] = None) -> Dict[str, Dict[str, Any]]:
    """The HEIGHTS of a reading: those it states (provenance → it: a height
    read), else those its place combiner wrote on the unit (a depth along the
    core: collar − depth·cos i). ``{quale: {value, property, units, via}}``
    (``via`` the extractor or the combiner)."""
    ix = index or globals()["index"](graph)
    nodes = ix["nodes"]
    out: Dict[str, Dict[str, Any]] = {}
    rd = readings_of(graph, extractor_id, index=ix)
    for q in HEIGHT_QUALIA:
        if q in rd:
            out[q] = {**rd[q], "via": extractor_id}
    if len(out) == len(HEIGHT_QUALIA):
        return out
    c = place_combiner_of(graph, extractor_id, index=ix)
    if c is None:
        return out
    for pid in ix["in"].get((c, "has_data_provenance"), []):
        p = nodes.get(pid)
        q = _quale(p) if p is not None else None
        if q in HEIGHT_QUALIA and q not in out:
            out[q] = {"value": _value(p), "property": pid, "units": list(ix["in"].get((pid, "has_property"), [])),
                      "via": c, **_attrs_of(graph, p)}
    return out


def declare_place(graph: Any, extractor_id: str, unit_id: Optional[str] = None, *,
                  heights: Optional[Dict[str, Any]] = None, name: Optional[str] = None,
                  index: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """THE «WHERE» OF THE UNIT AS THE DECLARED RESULT OF A COMPUTATION
    (MICRO-PT21, E.D. 8 Dec 2026): the place combiner of a reading
    (``<reading>.place``) COMBINES the head of its record, its axis when there
    is one, and the reading; it WRITES ON THE UNIT (``unit_id``: the USD of
    the tract) ``absolute_position`` — the point of the top of the tract on
    the axis (else of its bottom), ONE value [E, N] with ``data.crs`` — and,
    when the reading gives depths along the core and no heights of its own,
    ``elevation_max_absolute`` / ``_min_absolute`` (``heights`` as computed by
    the import, else collar − depth·cos i, to the millimetre): each with
    ``has_data_provenance`` → the combiner and ``has_property`` from the
    unit. Without a unit the properties are written with no
    ``has_property`` (the state «to link»). Idempotent. None when the record
    has no place (no head with a position). ``index`` (:func:`index`) may be
    given by a caller placing many readings: only the reading, its record and
    the unit are read from it. → ``{combiner, position, heights}``.

    Confirmed by E.D. (MICRO-PT23, answers to PT21 (b)–(d), 8 Dec 2026):
    (b) the unit's ``absolute_position`` is the point of the TOP on the axis,
    one value [E, N] — the bottom on an inclined core is derived (head, axis,
    depth), not a second value or a LINESTRING on the unit; (c) ONE place
    combiner PER READING (``<reading>.place``), not one per sounding; (d) the
    absolute heights a record READS stay the reading's — the combiner writes
    heights only when they are born from depths, so no number read becomes
    «computed»."""
    from .nodes.combiner_node import CombinerNode  # noqa: PLC0415
    ix = index or globals()["index"](graph)
    x = ix["nodes"].get(extractor_id)
    if x is None or _type_of(x) != "extractor":
        raise ValueError(f"{extractor_id!r} is not an extractor of the graph")
    doc = _document_of(ix, extractor_id)
    head = head_of(graph, doc, index=ix) if doc else None
    if head is None or head.get("head") is None:
        return None
    if unit_id is not None and graph.find_node_by_id(unit_id) is None:
        raise KeyError(f"no node {unit_id!r} in this graph")
    rd = readings_of(graph, extractor_id, index=ix)
    cid = place_id(extractor_id)
    if graph.find_node_by_id(cid) is None:
        graph.add_node(CombinerNode(cid, name or f"{getattr(x, 'name', None) or extractor_id} · dove",
                                    description=("Where the tract is: the collar and the axis read on the record, "
                                                 "with the depth along the core of the reading")))
    for y in (head["head"], head.get("axis"), extractor_id):
        if y:
            _edge(graph, cid, y, "combines")
    stem = unit_id or cid
    written: Dict[str, Any] = {"combiner": cid, "position": None, "heights": []}
    # the heights: the reading's own (read) win; a depth gives them here
    own_h = {q for q in HEIGHT_QUALIA if q in rd}
    hv: Dict[str, Optional[float]] = {}
    if heights:
        hv = {q: _num(heights.get(q)) for q in HEIGHT_QUALIA}
    else:
        for q, dq in zip(HEIGHT_QUALIA, DEPTH_QUALIA):
            d = _num((rd.get(dq) or {}).get("value"))
            if d is not None and head["position"][2] is not None:
                hv[q] = round(along(head, d)[2], 3)
        if hv.get(HEIGHT_QUALIA[0]) is not None and hv.get(HEIGHT_QUALIA[1]) is not None \
                and hv[HEIGHT_QUALIA[1]] > hv[HEIGHT_QUALIA[0]]:
            hv[HEIGHT_QUALIA[0]], hv[HEIGHT_QUALIA[1]] = hv[HEIGHT_QUALIA[1]], hv[HEIGHT_QUALIA[0]]
    for q in HEIGHT_QUALIA:
        v = hv.get(q)
        if q in own_h or v is None:
            continue
        pid = f"{stem}.{q}"
        p = graph.find_node_by_id(pid)
        if p is None:
            _put(graph, pid, q, round(float(v), 3))
        else:
            # the value only: its qualifier, its reference stay
            p.value = round(float(v), 3)
            p.data["value"] = p.value
            p.data["property_type"] = q
        _edge(graph, pid, cid, "has_data_provenance")
        if unit_id:
            _edge(graph, unit_id, pid, "has_property")
        written["heights"].append(pid)
    if POSITION_QUALE in rd:
        # a reading that states its own place: nothing to compute
        return written
    zt = _num((rd.get(HEIGHT_QUALIA[0]) or {}).get("value"))
    zb = _num((rd.get(HEIGHT_QUALIA[1]) or {}).get("value"))
    zt = zt if zt is not None else hv.get(HEIGHT_QUALIA[0])
    zb = zb if zb is not None else hv.get(HEIGHT_QUALIA[1])
    where = _on_axis(head, rd, zt, zb)
    if where is not None:
        pid = f"{stem}.{POSITION_QUALE}"
        _put(graph, pid, POSITION_QUALE, [where["position"][0], where["position"][1]], attrs={"crs": where["crs"]})
        _edge(graph, pid, cid, "has_data_provenance")
        if unit_id:
            _edge(graph, unit_id, pid, "has_property")
        written["position"] = pid
    return written


def _on_axis(head: Dict[str, Any], rd: Dict[str, Dict[str, Any]], zt: Optional[float],
             zb: Optional[float]) -> Dict[str, Any]:
    """The place on the axis of a sounding of a reading: its depths along the
    core, else its heights placed on the axis; the heights win over the
    collar − depth."""
    dt = _num((rd.get(DEPTH_QUALIA[0]) or {}).get("value"))
    db = _num((rd.get(DEPTH_QUALIA[1]) or {}).get("value"))
    top = along(head, dt) if dt is not None else (_at_height(head, zt) if zt is not None else None)
    bot = along(head, db) if db is not None else (_at_height(head, zb) if zb is not None else None)
    if top is not None and zt is not None:
        top[2] = zt
    if bot is not None and zb is not None:
        bot[2] = zb
    first = top or bot
    pos = [first[0], first[1]] if first else [head["position"][0], head["position"][1]]
    return {"position": pos, "crs": head["crs"], "source": "document", "top": top, "bottom": bot}


def _document_of(ix: Dict[str, Any], xid: str) -> Optional[str]:
    nodes = ix["nodes"]
    for t in ix["out"].get((xid, "extracted_from"), []):
        n = nodes.get(t)
        if _type_of(n) == "document":
            return t
        if _type_of(n) == "annotation_region":
            for r in ix["out"].get((t, "is_on_resource"), []):
                if _type_of(nodes.get(r)) == "document":
                    return r
    return None


def is_spot_reading(graph: Any, extractor_id: str, *, index: Optional[Dict[str, Any]] = None) -> bool:
    """A SPOT HEIGHT is an extractor that states a height, a type of evidence
    or a depth along the core (MICRO-PT18, MICRO-PT21), or a file before it
    (``data.spot_height``)."""
    ix = index or globals()["index"](graph)
    n = ix["nodes"].get(extractor_id)
    if n is not None and isinstance(_data(n).get("spot_height"), dict):
        return True
    rd = readings_of(graph, extractor_id, index=ix)
    # MICRO-PT21: a tract read as depths along the core (its heights are its
    # place combiner's) is a spot height too
    return any(q in rd for q in HEIGHT_QUALIA + TYPE_QUALIA + DEPTH_QUALIA)


# ── the descriptor of a computation, on its combiner ─────────────────────────

def descriptor_ids(graph: Any, combiner_id: str, family: str, *,
                   index: Optional[Dict[str, Any]] = None) -> List[str]:
    ix = index or globals()["index"](graph)
    nodes = ix["nodes"]
    out = []
    for pid in ix["in"].get((combiner_id, "has_data_provenance"), []):
        p = nodes.get(pid)
        if p is not None and _quale(p) in (PARAM_QUALE, DESCRIPTOR_QUALE) and _data(p).get("family") == family:
            out.append(pid)
    return out


def has_descriptor(graph: Any, combiner_id: str, family: str, *, index: Optional[Dict[str, Any]] = None) -> bool:
    n = (index["nodes"].get(combiner_id) if index else graph.find_node_by_id(combiner_id))
    if n is not None and isinstance(_data(n).get(family), dict):
        return True
    return bool(descriptor_ids(graph, combiner_id, family, index=index))


def write_descriptor(graph: Any, combiner_id: str, family: str, descriptor: Dict[str, Any]) -> Dict[str, Any]:
    """THE DESCRIPTOR OF A COMPUTATION as properties of its combiner (MICRO-PT18
    §7): one ``computation_parameter`` per parameter (``params``: the value;
    ``params_origin``: its origin, the values remembered, the calibration)
    and one ``computation_descriptor`` per other key (method, tool, software,
    crs, grid, filter, cross_validation, validation, checks, result…), each
    with ``has_data_provenance`` → the combiner and ``data.family`` the kind
    of computation (``interpolation``, ``burial_map``). The descriptor is
    REPLACED (keys gone are removed). → the descriptor as read back."""
    c = graph.find_node_by_id(combiner_id)
    if c is None or _type_of(c) != "combiner":
        raise ValueError(f"{combiner_id!r} is not a combiner")
    d = dict(descriptor or {})
    params = dict(d.pop("params", None) or {})
    origins = dict(d.pop("params_origin", None) or {})
    keep = set()
    for i, (k, v) in enumerate(params.items()):
        pid = f"{combiner_id}.{family}.param.{_slug(k)}"
        o = dict(origins.get(k) or {})
        attrs = {"family": family, "key": k, "order": i}
        if o:
            attrs["origin"] = o.get("origin")
            for kk in ("remembered", "note", "calibration"):
                if o.get(kk) is not None:
                    attrs[kk] = o[kk]
        _put(graph, pid, PARAM_QUALE, v, name=str(k), attrs=attrs)
        _edge(graph, pid, combiner_id, "has_data_provenance")
        keep.add(pid)
    for k, o in origins.items():
        if k in params:
            continue
        # an origin without a value (rare): kept as a parameter with value None
        pid = f"{combiner_id}.{family}.param.{_slug(k)}"
        _put(graph, pid, PARAM_QUALE, None, name=str(k),
             attrs={"family": family, "key": k, "order": len(params) + len(keep),
                    **{kk: vv for kk, vv in (o or {}).items() if kk in _ATTR_KEYS}})
        _edge(graph, pid, combiner_id, "has_data_provenance")
        keep.add(pid)
    for i, (k, v) in enumerate(d.items()):
        pid = f"{combiner_id}.{family}.{_slug(k)}"
        _put(graph, pid, DESCRIPTOR_QUALE, v, name=str(k), attrs={"family": family, "key": k, "order": i})
        _edge(graph, pid, combiner_id, "has_data_provenance")
        keep.add(pid)
    for pid in descriptor_ids(graph, combiner_id, family):
        if pid not in keep:
            graph.remove_node(pid)
    if family in _data(c):
        del c.data[family]
    return read_descriptor(graph, combiner_id, family) or {}


def read_descriptor(graph: Any, combiner_id: str, family: str, *,
                    index: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The descriptor of the computation ``family`` a combiner declares, as
    one dict (the form PT12–PT17 readers know: ``params``, ``params_origin``,
    and the other keys); a file before MICRO-PT18 is read from ``data``.
    None when it declares none."""
    ix = index or globals()["index"](graph)
    c = ix["nodes"].get(combiner_id)
    if c is None or _type_of(c) != "combiner":
        return None
    legacy = _data(c).get(family)
    ids = descriptor_ids(graph, combiner_id, family, index=ix)
    if not ids:
        return dict(legacy) if isinstance(legacy, dict) else None
    out: Dict[str, Any] = {}
    params: Dict[str, Any] = {}
    origins: Dict[str, Any] = {}
    def _order(pid):
        o = _data(ix["nodes"][pid]).get("order")
        return (o if isinstance(o, int) else 10 ** 6, pid)
    for pid in sorted(ids, key=_order):
        p = ix["nodes"][pid]
        d = _data(p)
        k = d.get("key") or getattr(p, "name", None)
        if _quale(p) == PARAM_QUALE:
            params[k] = _value(p)
            if d.get("origin"):
                o = {"origin": d["origin"]}
                for kk in ("remembered", "note", "calibration"):
                    if d.get(kk) is not None:
                        o[kk] = d[kk]
                origins[k] = o
        else:
            out[k] = _value(p)
    if params:
        out["params"] = params
    if origins:
        out["params_origin"] = origins
    return out


# ── the migration of the files before MICRO-PT18 ────────────────────────────

def migrate(graph: Any) -> Dict[str, Any]:
    """The facts PT9–PT17 wrote in ``data`` → the properties of MICRO-PT18.
    Idempotent; nothing is invented (a value absent stays absent):

    * ``ExtractorNode.data.spot_height`` → ``evidence_type_max`` / ``_min``
      (code, concept, qualifier, vocabulary), ``evidence_category``
      (category, concept, label, natural, present), ``depth_top`` /
      ``depth_bottom`` — properties of the reading, tied to the unit(s) its
      heights already have (the second shore); ``record`` stays on the
      extractor (the act: the row read), ``text`` becomes its description when
      it has none, ``reference`` goes on its heights;
    * ``ExtractorNode.data.refers_to`` → ``refers_to_time``;
    * ``DocumentNode.data.collar_elevation`` + the world region of its
      readings → the georeference of the document (:func:`set_head`:
      ``absolute_position`` [E, N, collar], the CRS) and ``data.borehole.
      fields`` → ``record_field`` properties; then the readings' world
      regions that the derived position gives back are REMOVED (the position
      is derived, not written) and the reading is extracted_from the document;
    * ``CombinerNode.data.interpolation`` / ``burial_map`` → the descriptor
      properties (:func:`write_descriptor`);
    * then the form of MICRO-PT18 → MICRO-PT21 (:func:`migrate_place`).

    ``{extractors, refers_to, documents, regions_removed, combiners, kept,
    heads, axes, unlinked_act, places, heights_moved}``."""
    ix = index(graph)
    rep = {"extractors": 0, "refers_to": 0, "documents": 0, "regions_removed": 0, "combiners": 0, "kept": []}
    # documents first: their georeference, read off their readings' regions
    regions_of_doc: Dict[str, List[Tuple[str, str]]] = {}
    for n in list(graph.nodes):
        if _type_of(n) != "extractor" or not isinstance(_data(n).get("spot_height"), dict):
            continue
        for t in ix["out"].get((n.node_id, "extracted_from"), []):
            r = ix["nodes"].get(t)
            if _type_of(r) == "annotation_region":
                for d in ix["out"].get((t, "is_on_resource"), []):
                    if _type_of(ix["nodes"].get(d)) == "document":
                        regions_of_doc.setdefault(d, []).append((n.node_id, t))
    for n in list(graph.nodes):
        if _type_of(n) != "document":
            continue
        d = _data(n)
        has_collar = "collar_elevation" in d
        bh = d.get("borehole") if isinstance(d.get("borehole"), dict) else None
        regs = regions_of_doc.get(n.node_id) or []
        if not has_collar and not (bh and bh.get("fields")) and not regs:
            continue
        pos = crs = None
        for _xid, rid in regs:
            r = ix["nodes"][rid]
            c = (getattr(r, "coords", None) or _data(r).get("coords") or [[None, None]])[0]
            rc = getattr(r, "crs", None) or _data(r).get("crs")
            if c and len(c) >= 2 and rc and str(rc).lower() != "local":
                pos, crs = [float(c[0]), float(c[1])], rc
                break
        collar = _num(d.get("collar_elevation"))
        fields = dict((bh or {}).get("fields") or {})
        if pos is None and collar is not None:
            rep["kept"].append({"node": n.node_id, "why": "a collar with no position in the world: kept in data"})
            continue
        set_head(graph, n.node_id, position=(pos + [collar]) if pos else None, crs=crs, fields=fields or None)
        if has_collar:
            del n.data["collar_elevation"]
        if bh is not None and "fields" in bh:
            n.data["borehole"] = {k: v for k, v in bh.items() if k != "fields"}
        rep["documents"] += 1
    ix = index(graph)
    for n in list(graph.nodes):
        t = _type_of(n)
        d = _data(n)
        if t == "extractor":
            sp = d.get("spot_height")
            if isinstance(sp, dict):
                _migrate_spot(graph, n, sp, ix)
                del n.data["spot_height"]
                rep["extractors"] += 1
            rt = d.get("refers_to")
            if isinstance(rt, dict):
                if rt:
                    assert_reading(graph, n.node_id, REFERS_QUALE, dict(rt))
                    units = _units_of_reading(graph, n.node_id)
                    for u in units:
                        link_reading(graph, n.node_id, u, qualia=[REFERS_QUALE])
                del n.data["refers_to"]
                rep["refers_to"] += 1
        elif t == "combiner":
            for fam in ("interpolation", "burial_map"):
                if isinstance(d.get(fam), dict):
                    write_descriptor(graph, n.node_id, fam, d[fam])
                    rep["combiners"] += 1
    # the world regions of the readings the derived position gives back go
    ix = index(graph)
    drop = []
    for doc, pairs in regions_of_doc.items():
        if head_of(graph, doc, index=ix) is None:
            continue
        for xid, rid in pairs:
            r = ix["nodes"].get(rid)
            if r is None:
                continue
            c = (getattr(r, "coords", None) or _data(r).get("coords") or [[None, None]])[0]
            others = [e for e in ix["in"].get((rid, "extracted_from"), []) if e != xid]
            got = reading_position(graph, xid, index=ix, document=doc)
            if others or got is None or got["source"] != "document":
                continue
            if abs(got["position"][0] - float(c[0])) > 1e-6 or abs(got["position"][1] - float(c[1])) > 1e-6:
                rep["kept"].append({"node": rid, "why": "the region is not where the document says: kept"})
                continue
            drop.append((xid, rid, doc))
    for xid, rid, doc in drop:
        graph.remove_node(rid)
        _edge(graph, xid, doc, "extracted_from")
        rep["regions_removed"] += 1
    pl = migrate_place(graph)
    rep["kept"].extend(pl.pop("kept"))
    rep.update(pl)
    return rep


def migrate_place(graph: Any) -> Dict[str, Any]:
    """The form of MICRO-PT18 → the form of MICRO-PT21 (E.D. 8 Dec 2026).
    Idempotent; no number changes:

    * the collar and the axis, properties of the DOCUMENT (``<document>.
      absolute_position`` [E, N, Z], ``<document>.orientation``), become what
      the head and the axis of the record state (:func:`set_head`:
      ``absolute_position`` [E, N], ``elevation``, ``orientation``);
    * the ``has_property`` that tied a quale of scope ``act`` (type of
      evidence, depth, time referred to) to a unit are removed
      (:func:`unlink_act`);
    * every reading of a record with a place gets its PLACE COMBINER
      (:func:`declare_place`), which writes the unit's ``absolute_position``;
      a height the reading stated and that came from a depth along the core
      becomes the combiner's (its provenance moves, its value stays).

    ``{heads, axes, unlinked_act, places, heights_moved, kept}``."""
    rep: Dict[str, Any] = {"heads": 0, "axes": 0, "unlinked_act": 0, "places": 0, "heights_moved": 0, "kept": []}
    ix = index(graph)
    for n in list(graph.nodes):
        if _type_of(n) != "document":
            continue
        props = {_quale(ix["nodes"].get(pid)): pid for pid in ix["out"].get((n.node_id, "has_property"), [])
                 if ix["nodes"].get(pid) is not None}
        legacy_pos = props.get(POSITION_QUALE) == f"{n.node_id}.{POSITION_QUALE}"
        legacy_or = props.get(ORIENTATION_QUALE) == f"{n.node_id}.{ORIENTATION_QUALE}"
        if not legacy_pos and not legacy_or:
            continue
        h = head_of(graph, n.node_id, index=ix)
        if h is None or not h.get("crs"):
            rep["kept"].append({"node": n.node_id, "why": "a collar with no CRS: kept as the document's property"})
            continue
        incl = azim = None
        if legacy_or:
            incl, azim = h["inclination"], h["azimuth"]
        set_head(graph, n.node_id, position=h["position"], crs=h["crs"], inclination=incl, azimuth=azim)
        rep["heads"] += 1
        rep["axes"] += 1 if legacy_or else 0
    rep["unlinked_act"] = len(unlink_act(graph))
    ix = index(graph)
    todo = []
    move = []
    for n in graph.nodes:
        if _type_of(n) != "extractor" or not is_spot_reading(graph, n.node_id, index=ix):
            continue
        if place_combiner_of(graph, n.node_id, index=ix) is not None:
            continue
        doc = _document_of(ix, n.node_id)
        h = head_of(graph, doc, index=ix) if doc else None
        if h is None or h.get("head") is None:
            continue
        rd = readings_of(graph, n.node_id, index=ix)
        if POSITION_QUALE in rd:
            continue
        hv = None
        if any(q in rd for q in DEPTH_QUALIA):
            # its heights came from the depths: the combiner's
            hv = {q: rd[q]["value"] for q in HEIGHT_QUALIA if q in rd}
            for q in HEIGHT_QUALIA:
                if q in rd:
                    move.append(f"{rd[q]['property']}__has_data_provenance__{n.node_id}")
        units = sorted({u for q in HEIGHT_QUALIA if q in rd for u in rd[q]["units"]})
        todo.append((n.node_id, units[0] if units else None, hv))
    if move:
        ids = set(move)
        graph.remove_edges([e.edge_id for e in graph.edges if e.edge_id in ids])
        rep["heights_moved"] = len(move)
    ix = index(graph)
    for xid, uid, hv in todo:
        if declare_place(graph, xid, uid, heights=hv, index=ix) is not None:
            rep["places"] += 1
    return rep


def _units_of_reading(graph: Any, extractor_id: str) -> List[str]:
    us = set()
    for e in graph.edges:
        if e.edge_target == extractor_id and e.edge_type == "has_data_provenance":
            p = graph.find_node_by_id(e.edge_source)
            if p is not None and _quale(p) in HEIGHT_QUALIA:
                us.update(x.edge_source for x in graph.edges
                          if x.edge_target == p.node_id and x.edge_type == "has_property")
    return sorted(us)


def write_spot(graph: Any, extractor_id: str, *, type_max: Any = None, type_min: Any = None,
               category: Any = None, label: Optional[str] = None, natural: bool = False, present: bool = False,
               category_concept: Optional[str] = None, concept_max: Optional[str] = None,
               concept_min: Optional[str] = None, vocabulary: Optional[Dict[str, Any]] = None,
               depth_top: Any = None, depth_bottom: Any = None,
               position: Optional[Sequence[Any]] = None, crs: Optional[str] = None) -> List[str]:
    """What a SPOT HEIGHT states besides its heights, as properties of the
    reading (the first shore): the types of evidence of its top and bottom,
    its category, the depths along the core (the qualifier of a bound, «≤»,
    is the height's: written on it by the importer), and — for a reading that states
    its own place — its position. A value absent is not written (and an
    earlier one is withdrawn). → the property ids."""
    out = []

    def put(q, v, attrs=None):
        if v is None or v == "":
            clear_reading(graph, extractor_id, q)
            return
        out.append(assert_reading(graph, extractor_id, q, v, attrs=attrs))
    put(TYPE_QUALIA[0], type_max, {"concept": concept_max, "vocabulary": vocabulary})
    put(TYPE_QUALIA[1], type_min, {"concept": concept_min, "vocabulary": vocabulary})
    put(CATEGORY_QUALE, category, {"concept": category_concept, "label": label,
                                   "present": True if present else None})
    put(ORIGIN_QUALE, "natural" if natural else None)
    put(DEPTH_QUALIA[0], _num(depth_top), {"unit": "m"})
    put(DEPTH_QUALIA[1], _num(depth_bottom), {"unit": "m"})
    if position is not None:
        pos = [_num(position[0]), _num(position[1])] + ([_num(position[2])] if len(position) > 2 else [])
        out.append(assert_reading(graph, extractor_id, POSITION_QUALE, pos, attrs={"crs": crs}))
    return out


def _migrate_spot(graph: Any, n: Any, sp: Dict[str, Any], ix: Dict[str, Any]) -> None:
    depth = bool(sp.get("from_collar"))
    write_spot(graph, n.node_id, type_max=sp.get("type_max"), type_min=sp.get("type_min"),
               category=sp.get("category"), label=sp.get("label"), natural=bool(sp.get("natural")),
               present=bool(sp.get("present")), category_concept=sp.get("category_concept"),
               concept_max=sp.get("concept_max"), concept_min=sp.get("concept_min"),
               vocabulary=sp.get("vocabulary"),
               depth_top=sp.get("depth_max") if depth else None, depth_bottom=sp.get("depth_min") if depth else None)
    if isinstance(sp.get("record"), dict) and "record" not in n.data:
        rec = dict(sp["record"])
        if sp.get("source"):
            rec["source"] = sp["source"]
        n.data["record"] = rec
    elif sp.get("source"):
        n.data.setdefault("record", {})["source"] = sp["source"]
    if sp.get("text") and not (getattr(n, "description", None) or "").strip():
        n.description = sp["text"]
    elif sp.get("text"):
        n.data.setdefault("record", {})["text"] = sp["text"]
    for q, side in zip(HEIGHT_QUALIA, ("max", "min")):
        if sp.get(f"qualifier_{side}"):
            pid = _existing(graph, n.node_id, q)
            if pid:
                set_qualifier(graph, pid, sp[f"qualifier_{side}"])
    if sp.get("reference"):
        for q in HEIGHT_QUALIA:
            pid = _existing(graph, n.node_id, q)
            if pid:
                graph.find_node_by_id(pid).data["reference"] = sp["reference"]
    for u in _units_of_reading(graph, n.node_id):
        link_reading(graph, n.node_id, u)


def data_keys(graph: Any) -> List[Dict[str, str]]:
    """The keys that left ``data`` with MICRO-PT18 still there:
    ``[{node, type, key}]`` (empty on a graph in the form of PT18)."""
    out = []
    for n in graph.nodes:
        t = _type_of(n)
        for k in LEGACY_KEYS.get(t, ()):
            if k in _data(n):
                out.append({"node": n.node_id, "type": t, "key": k})
    return out


__all__ = [
    "HEIGHT_QUALIA", "TYPE_QUALIA", "CATEGORY_QUALE", "DEPTH_QUALIA", "REFERS_QUALE", "READING_QUALIA",
    "POSITION_QUALE", "COLLAR_QUALE", "ORIENTATION_QUALE", "PLACE_QUALIA", "SCOPE_UNIT", "SCOPE_ACT", "FIELD_QUALE", "PARAM_QUALE", "DESCRIPTOR_QUALE", "PARAM_ORIGINS",
    "LEGACY_KEYS", "index", "reading_id", "assert_reading", "clear_reading", "link_reading", "readings_of",
    "unlinked_readings", "head_id", "axis_id", "set_head", "head_of", "along", "reading_position", "is_spot_reading",
    "scope_of", "is_act", "unlink_act", "is_place_reading", "place_id", "place_combiner_of", "heights_of",
    "declare_place", "migrate_place",
    "write_spot", "descriptor_ids", "has_descriptor", "write_descriptor", "read_descriptor", "migrate",
    "data_keys",
]
