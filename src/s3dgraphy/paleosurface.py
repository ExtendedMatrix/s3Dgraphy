"""The palaeosurface and the spot heights: THE GRAMMAR — MICRO-PT9, PT12,
PT13, cleared of the computation by MICRO-PT17 (E.D., 8 Dec 2026).

«s3Dgraphy ha un ruolo definito: interagire con i dati e fornire il knowledge
graph con tutte le operazioni per modificarlo» (E.D.). «Se uso s3Dgraphy come
libreria in altri software, non devo perdere la parte di grammatica.» So
whoever imports s3Dgraphy alone (EM Tools in Blender, Heriverse, the server)
READS, WRITES, QUERIES AND VALIDATES everything about spot heights and
palaeosurfaces, and READS THE RESULTS ALREADY COMPUTED; only RECOMPUTING them
needs the plugin of the profile «quote» (``em-profiles/profiles/quote``:
``quote_core``, the pure numbers — spline with tension, IDW, grid,
cross-validation, calibration, limits, classes — and ``quote``, its adapters:
DEM, contours, mesh, carta degli interri, the boreholes of the Metro C
tables).

What lives here:

* THE DEFINITIONS. A palaeosurface is PSEUDO-STRATIGRAPHY with the families
  that exist (US seen in a section, USD from spot heights / cores /
  geophysics, USV/s carried on by interpolation); no new node, no new RM. A
  SPOT HEIGHT is an ExtractorNode that STATES heights and a type of evidence
  (MICRO-PT18, :mod:`s3dgraphy.readings`: PropertyNodes ``evidence_type_max``
  / ``_min``, ``evidence_category``, ``depth_top`` / ``_bottom``,
  ``elevation_max_absolute`` / ``_min_absolute``, ``refers_to_time``, whose
  provenance is the extractor and which its USD has); the GEOREFERENCE of the
  sounding is its document's (``absolute_position`` of the collar,
  ``orientation``), and the reading's PLACE IN THE WORLD is DERIVED
  (:func:`s3dgraphy.readings.reading_position`). An INTERPOLATION is a
  CombinerNode that ``combines`` the extractors it admits, its DESCRIPTOR
  (method, tool, version, parameters and their ORIGIN, filter, CRS, grid,
  metrics, result) as properties of the combiner (``computation_parameter``,
  ``computation_descriptor``; a file before PT18: ``data.interpolation``),
  and produces through a PropertyNode of the quale
  ``palaeosurface`` the USV/s of the continuation of the layer
  (:func:`declare_interpolation`). Its RESULTS — the DEM GeoTIFF, its
  contours, the mesh, the carta degli interri — are RESOURCES of the
  combiner with their DTC (:func:`declare_output`, :func:`attach_mesh`,
  :func:`declare_burial_map`), readable by anyone.
* THE CONNECTIONS: ``combines``, ``has_property``, ``has_data_provenance``,
  ``has_first_epoch``, and ``overlies`` DEDUCED inside a core with its
  provenance (:func:`core_stratigraphy`).
* THE QUERIES — readings of the graph, nothing computed on a grid:
  :func:`epoch_paleosurface` (the units IN VIEW in an epoch, with their
  family), :func:`spot_heights`, :func:`interpolation_of`,
  :func:`evidence_anchor` (the anchors of the gradient of evidence),
  :func:`dtc_card`, :func:`dem_of`, :func:`burial_maps`, :func:`campaigns`,
  :func:`core_anomalies`.
* THE DECLARATIVE VISUAL RULES: ``em_visual_rules.render_modes``
  (evidence_gradient, spot_glyphs, core, fill_map) and the ramps
  (:func:`render_rules`, :func:`evidence_weight` — the curve the rule
  declares —, :func:`burial_ramp`).
* THE POINTER to the vocabulary of the PQ codes (em-spot-height-type, a
  module of EM: :data:`SPOT_TYPES` is its bake, checked against it).
* THE VALIDATION (:func:`check`): an extractor not tied, a reading out of
  the world, a cycle, a CRS missing.
* RDF: the reification of the deduced ``overlies`` (connections'
  ``declared_source_assertion``) is in the exporter.

No numpy, no raster, no mesh here (``tests/test_pt17_confine.py`` defends
it). A name that moved to the plugin answers which plugin it moved to.
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from . import functional_units as _fu

# ── the declared properties (node datamodel 1.6.64, MICRO-PT12) ─────────────

#: ``ExtractorNode.data.spot_height`` = the VALUES a spot height read: {type_max,
#: type_min (the PQ codes as written), category (the acronym of the table),
#: from_collar, depth_max, depth_min (when the table gave depths)}. The heights
#: are the qualia elevation_max/min_absolute, the position the extractor's region.
SPOT_KEY = "spot_height"
#: ``DocumentNode.data.collar_elevation`` = the absolute height of the collar
#: (boccaforo) of a borehole, a measure of the document
COLLAR_KEY = "collar_elevation"
#: ``DocumentNode.data.borehole`` = the row of the table the document is: {table,
#: row, fields: {the fields kept as read — a control such as ATTGEO}}
BOREHOLE_KEY = "borehole"
#: ``CombinerNode.data.interpolation`` = {category, method, tool, params,
#: normalization, filter, crs, grid, cross_validation, checks, polygons,
#: result: {kind derived|raster, path?, dem?}, external?}
INTERP_KEY = "interpolation"

#: the quale of the PropertyNode that ties the USV/s to its combiner
#: (em_qualia_types 1.6.24); ``surface`` was MICRO-PT9's provisional name
SURFACE_PROPERTY = "palaeosurface"
LEGACY_SURFACE_PROPERTY = "surface"
#: the qualia of the heights a spot height gives
HEIGHT_QUALIA = ("elevation_max_absolute", "elevation_min_absolute")

# ── the classification of the spot heights (E.D., Metro C, 2011) ─────────────
# The meaning lives in the vocabulary em-spot-height-type 0.1.0
# (ExtendedMatrix/vocabularies, skos/spot-height-type.ttl; source Demetrescu &
# Fontana 2011, pp. 212–216, and for PQ8–PQ11 the working tables of 2011,
# confirmed by E.D. on 7 Dec 2026). The PQ code is NOT a degree of certainty:
# it says what relation the point has with the interface. This table is the
# part s3Dgraphy needs to draw and to filter; tests compare it with the
# vocabulary when the sibling repository is there.
SPOT_TYPES_SCHEME = "https://w3id.org/extendedmatrix/vocab/spot-height-type/"
SPOT_TYPES_VERSION = "0.1.0"
SPOT_TYPES: Dict[str, Dict[str, Any]] = {
    "PQ1": {"relation": "on_interface", "group": "terrain", "interpolate": True},
    "PQ2": {"relation": "lower_bound", "group": "terrain", "interpolate": False},
    "PQ3": {"relation": "upper_bound", "group": "terrain", "interpolate": False},
    "PQ4": {"relation": "structure", "group": "structure", "interpolate": False},
    "PQ5": {"relation": "structure", "group": "structure", "interpolate": False},
    "PQ6": {"relation": "structure", "group": "structure", "interpolate": False},
    "PQ7": {"relation": "structure", "group": "structure", "interpolate": False},
    "PQ8": {"relation": "structure", "group": "structure", "interpolate": False},
    "PQ9": {"relation": "structure", "group": "structure", "interpolate": False},
    "PQ10": {"relation": "structure", "group": "structure", "interpolate": False},
    "PQ11": {"relation": "undefined", "group": "undefined", "interpolate": False},
}


#: WHERE A PARAMETER OF A COMPUTATION COMES FROM (MICRO-PT13, E.D. 8 Dec 2026:
#: «la tensione, onestamente incerta»): ``declared`` (the person said it, and
#: it is documented), ``remembered`` (the person remembers it, nothing
#: documents it: «ricordata, non documentata», with the values remembered),
#: ``calibrated`` (computed here by minimising a metric against a reference),
#: ``default`` (nobody said it: the tool's default). Kept in
#: ``CombinerNode.data.interpolation.params_origin`` (node datamodel 1.6.65).
PARAM_ORIGINS = ("declared", "remembered", "calibrated", "default")


def spot_type(code: Any) -> Dict[str, Any]:
    """``{code, relation, group, interpolate, known}`` for a PQ code as the
    tables write it (``PQ1``, ``Pq1``, ``pq 1``); an unknown code is
    ``undefined`` and ``known`` False — kept as a value, never interpreted."""
    raw = str(code or "").strip()
    key = raw.upper().replace(" ", "")
    if key and key[0].isdigit():
        key = "PQ" + key
    t = SPOT_TYPES.get(key)
    if t is None:
        return {"code": raw or None, "relation": "undefined", "group": "undefined",
                "interpolate": False, "known": False}
    return {"code": key, **t, "known": True}


# ── reading the graph ────────────────────────────────────────────────────────

def _node(graph: Any, nid: str) -> Any:
    return graph.find_node_by_id(nid)


def _out(graph: Any, src: str, etype: str) -> List[str]:
    return [e.edge_target for e in graph.edges if e.edge_source == src and e.edge_type == etype]


def _in(graph: Any, tgt: str, etype: str) -> List[str]:
    return [e.edge_source for e in graph.edges if e.edge_target == tgt and e.edge_type == etype]


def _type_of(node: Any) -> str:
    return str(getattr(node, "node_type", "") or type(node).__name__)


def _data(node: Any) -> Dict[str, Any]:
    d = getattr(node, "data", None)
    return d if isinstance(d, dict) else {}


def provenance(graph: Any, unit_id: str) -> List[Dict[str, Any]]:
    """The chains of a unit: ``[{property, name, node, kind}]`` —
    unit → has_property → PropertyNode → has_data_provenance → extractor or
    combiner (``kind``)."""
    out = []
    for pid in _out(graph, unit_id, "has_property"):
        p = _node(graph, pid)
        for xid in _out(graph, pid, "has_data_provenance"):
            x = _node(graph, xid)
            if x is None:
                continue
            kind = "combiner" if _type_of(x) == "combiner" else "extractor" if _type_of(x) == "extractor" else _type_of(x)
            out.append({"property": pid, "name": getattr(p, "name", None), "node": xid, "kind": kind})
    return out


def _index(graph: Any) -> Dict[str, Any]:
    """One pass on the edges: out/in by type (the readers below ask a lot)."""
    out: Dict[Tuple[str, str], List[str]] = {}
    inn: Dict[Tuple[str, str], List[str]] = {}
    for e in graph.edges:
        out.setdefault((e.edge_source, e.edge_type), []).append(e.edge_target)
        inn.setdefault((e.edge_target, e.edge_type), []).append(e.edge_source)
    return {"out": out, "in": inn, "nodes": {n.node_id: n for n in graph.nodes}}


def region_of(graph: Any, extractor_id: str, *, index: Optional[Dict[str, Any]] = None) -> Optional[Any]:
    """The REGION of an extractor (its place: extracted_from → an
    AnnotationRegion of kind point), or None."""
    ix = index or _index(graph)
    for t in ix["out"].get((extractor_id, "extracted_from"), []):
        n = _node(graph, t)
        if n is not None and _type_of(n) == "annotation_region" and getattr(n, "geometry_kind", None) == "point":
            return n
    return None


def document_of(graph: Any, extractor_id: str, *, index: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """The document an extractor reads: directly (extracted_from → document)
    or through its region (extracted_from → AnnotationRegion → is_on_resource
    → document), if any."""
    ix = index or _index(graph)
    for t in ix["out"].get((extractor_id, "extracted_from"), []):
        n = _node(graph, t)
        if n is None:
            continue
        if _type_of(n) == "document":
            return t
        if _type_of(n) == "annotation_region":
            for r in ix["out"].get((t, "is_on_resource"), []):
                rn = _node(graph, r)
                if rn is not None and _type_of(rn) == "document":
                    return r
    return None


def _heights(graph: Any, extractor_id: str, ix: Dict[str, Any]) -> Dict[str, Any]:
    """{quale: value} of the height PropertyNodes of a reading
    (elevation_max/min_absolute) — those it states, else those its place
    combiner wrote from its depths along the core (MICRO-PT21,
    :func:`s3dgraphy.readings.heights_of`) — and the units that carry them."""
    from . import readings as R  # noqa: PLC0415
    out: Dict[str, Any] = {"units": []}
    pids = list(ix["in"].get((extractor_id, "has_data_provenance"), []))
    c = R.place_combiner_of(graph, extractor_id, index=ix)
    if c is not None:
        mine = {R._quale(_node(graph, p)) for p in pids if _node(graph, p) is not None}
        pids += [p for p in ix["in"].get((c, "has_data_provenance"), [])
                 if _node(graph, p) is not None and R._quale(_node(graph, p)) in HEIGHT_QUALIA
                 and R._quale(_node(graph, p)) not in mine]
    for pid in pids:
        pn = _node(graph, pid)
        if pn is None or _type_of(pn) != "property":
            continue
        q = getattr(pn, "property_type", None) or _data(pn).get("property_type") or getattr(pn, "name", None)
        if q in HEIGHT_QUALIA:
            v = getattr(pn, "value", None)
            if v is None:
                v = _data(pn).get("value")
            try:
                out[q] = None if v is None else float(v)
            except (TypeError, ValueError):
                out[q] = None
        out["units"].extend(ix["in"].get((pid, "has_property"), []))
    return out


def spot_heights(graph: Any) -> List[Dict[str, Any]]:
    """Every extractor that is a spot height (MICRO-PT18: it STATES a height or
    a type of evidence — properties whose provenance it is, :mod:`.readings`;
    a file before PT18: ``data.spot_height``) and that has a PLACE IN THE
    WORLD, DERIVED (:func:`s3dgraphy.readings.reading_position`: its own
    position, else the georeference of its document with the depths along
    the core, else a world region) — ``{extractor, name, document,
    document_name, units, region, position, crs, z, z_max, z_min, top,
    bottom, type_max, type_min, relation, group, known, code, category,
    label, present, natural, collar, position_source}``. ``z_max`` / ``z_min``
    are the qualia elevation_max/min_absolute it is the provenance of; ``z``
    is the height the point gives to its interface (the top: ``z_max``, else
    ``z_min``); ``position`` [E, N] the top's place."""
    from . import readings as R  # noqa: PLC0415
    ix = _index(graph)
    rix = R.index(graph)
    out = []
    heads: Dict[str, Any] = {}
    for n in graph.nodes:
        if _type_of(n) != "extractor":
            continue
        rd = R.readings_of(graph, n.node_id, index=rix)
        legacy = _data(n).get(SPOT_KEY)
        legacy = legacy if isinstance(legacy, dict) else None
        if legacy is None and not any(q in rd for q in R.HEIGHT_QUALIA + R.TYPE_QUALIA + R.DEPTH_QUALIA):
            continue
        sp = _spot_values(rd, legacy)
        doc = document_of(graph, n.node_id, index=ix)
        where = R.reading_position(graph, n.node_id, index=rix, document=doc)
        if where is None:
            continue
        dn = _node(graph, doc) if doc else None
        hs = _heights(graph, n.node_id, ix)
        zmax, zmin = hs.get("elevation_max_absolute"), hs.get("elevation_min_absolute")
        z = zmax if zmax is not None else zmin
        t = spot_type(sp.get("type_max") if zmax is not None else sp.get("type_min"))
        if doc and doc not in heads:
            heads[doc] = R.head_of(graph, doc, index=rix)
        head = heads.get(doc) if doc else None
        collar = (head or {}).get("position", [None, None, None])[2] if head else (_data(dn).get(COLLAR_KEY) if dn else None)
        out.append({"extractor": n.node_id, "name": getattr(n, "name", None), "document": doc,
                    "document_name": getattr(dn, "name", None) if dn else None,
                    "units": sorted(set(hs["units"])), "region": where.get("region"),
                    "position": [float(where["position"][0]), float(where["position"][1])],
                    "crs": where.get("crs"), "position_source": where.get("source"),
                    "top": where.get("top"), "bottom": where.get("bottom"),
                    "z": None if z is None else float(z),
                    "z_max": zmax, "z_min": zmin, "type_max": sp.get("type_max"), "type_min": sp.get("type_min"),
                    "relation": t["relation"], "group": t["group"], "known": t["known"], "code": t["code"],
                    "category": sp.get("category"), "label": sp.get("label"),
                    "present": bool(sp.get("present")),
                    # MICRO-PT16: a category the MAPPING declares natural (the
                    # generic import, importer/spot_heights.py) — read, not computed
                    "natural": bool(sp.get("natural")),
                    "concept_max": sp.get("concept_max"), "concept_min": sp.get("concept_min"),
                    "category_concept": sp.get("category_concept"),
                    "collar": collar})
    out.sort(key=lambda s: (str(s.get("category")), str(s.get("name"))))
    return out


def _spot_values(rd: Dict[str, Dict[str, Any]], legacy: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The values of a spot height in the flat form PT12–PT17 readers know,
    from the properties of the reading (MICRO-PT18); a file before PT18 from
    ``data.spot_height``."""
    from . import readings as R  # noqa: PLC0415
    if legacy is not None and not any(q in rd for q in R.TYPE_QUALIA + (R.CATEGORY_QUALE,)):
        return dict(legacy)
    tmax, tmin = rd.get(R.TYPE_QUALIA[0]) or {}, rd.get(R.TYPE_QUALIA[1]) or {}
    cat = rd.get(R.CATEGORY_QUALE) or {}
    dt, db = rd.get(R.DEPTH_QUALIA[0]) or {}, rd.get(R.DEPTH_QUALIA[1]) or {}
    out = {"type_max": tmax.get("value"), "type_min": tmin.get("value"), "category": cat.get("value"),
           "label": cat.get("label"), "natural": bool(cat.get("natural")) or (rd.get("origin_type") or {}).get("value") == "natural", "present": bool(cat.get("present")),
           "category_concept": cat.get("concept"), "concept_max": tmax.get("concept"),
           "concept_min": tmin.get("concept"), "qualifier_max": (rd.get(R.HEIGHT_QUALIA[0]) or {}).get("qualifier"),
           "qualifier_min": (rd.get(R.HEIGHT_QUALIA[1]) or {}).get("qualifier"), "vocabulary": tmax.get("vocabulary") or tmin.get("vocabulary"),
           "from_collar": dt.get("value") is not None or db.get("value") is not None,
           "depth_max": dt.get("value"), "depth_min": db.get("value")}
    return out


def interpolation_of(graph: Any, combiner_id: str) -> Optional[Dict[str, Any]]:
    """The interpolation a combiner declares, with what it cites and what it
    produces: ``{combiner, name, cited, units, **descriptor}`` — the
    descriptor read from the combiner's properties (MICRO-PT18 §7,
    :func:`s3dgraphy.readings.read_descriptor`; a file before PT18 from
    ``data.interpolation``)."""
    from . import readings as R  # noqa: PLC0415
    c = _node(graph, combiner_id)
    if c is None or _type_of(c) != "combiner":
        return None
    d = R.read_descriptor(graph, combiner_id, INTERP_KEY)
    if not isinstance(d, dict):
        return None
    units = []
    for pid in _in(graph, combiner_id, "has_data_provenance"):
        units.extend(_in(graph, pid, "has_property"))
    return {"combiner": combiner_id, "name": getattr(c, "name", None),
            "cited": _out(graph, combiner_id, "combines"), "units": sorted(set(units)), **d}


def interpolations(graph: Any) -> List[Dict[str, Any]]:
    """Every combiner that declares an interpolation."""
    from . import readings as R  # noqa: PLC0415
    rix = R.index(graph)
    out = []
    for n in graph.nodes:
        if _type_of(n) == "combiner" and R.has_descriptor(graph, n.node_id, INTERP_KEY, index=rix):
            out.append(interpolation_of(graph, n.node_id))
    return out


def evidence_anchor(graph: Any, unit_id: str) -> Optional[Dict[str, Any]]:
    """The anchors of the gradient of evidence for a unit: when the unit is a
    reconstruction a combiner produced from extractors (any USV/s born from
    USD through a combiner — a surface, the wall that goes on under the earth
    from the geophysics), ``{unit, combiner, cited: [extractor ids], points:
    [[x, y, z|None]]}`` — the points of the cited extractors that carry a
    position (a cited extractor without one anchors nothing). None otherwise."""
    node = _node(graph, unit_id)
    if node is None or _fu.evidence_of_unit(node) != _fu.RECONSTRUCTIVE:
        return None
    by = None
    for ch in provenance(graph, unit_id):
        if ch["kind"] != "combiner":
            continue
        cited = _out(graph, ch["node"], "combines")
        if by is None:
            by = {sp["extractor"]: sp for sp in spot_heights(graph)}
        pts = [[sp["position"][0], sp["position"][1], sp["z"]] for sp in (by.get(x) for x in cited) if sp]
        return {"unit": unit_id, "combiner": ch["node"], "cited": cited, "points": pts,
                "crs": next((by[x]["crs"] for x in cited if x in by and by[x].get("crs")), None)}
    return None


# ── the palaeosurface of an epoch (derived) ──────────────────────────────────

def _covering(graph: Any) -> Dict[str, List[str]]:
    """``{covered: [coverers]}`` from overlies / fills and their reverse."""
    from .obliteration import COVERING_EDGES
    out: Dict[str, List[str]] = {}
    for e in graph.edges:
        fwd = COVERING_EDGES.get(e.edge_type)
        if fwd is None:
            continue
        top, bottom = (e.edge_source, e.edge_target) if fwd else (e.edge_target, e.edge_source)
        out.setdefault(bottom, []).append(top)
    return out


def epoch_paleosurface(graph: Any, epoch_id: str, *, chronology: Optional[Dict[str, Any]] = None,
                       epoch_intervals: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The palaeosurface of an epoch, DERIVED and never written.

    ``{epoch, name, horizon, portions, covered, undated, points, surfaces}``:

    * ``portions`` — ``[{unit, name, type, family, role, covered_by}]``: role
      ``top`` (the upper surface of a unit in view), ``cut`` (a negative unit:
      the surface left where a cut took the layer away), ``point`` (a USD that
      is only a reading: it has a spot height and no volume of its own),
      ``surface`` (a USV/s a combiner produced — its ``interpolation``);
    * ``covered`` — the units alive but covered in the epoch by a unit alive
      in it (``covered_by``): not part of the surface;
    * ``undated`` — units with no date (not known to be alive);
    * ``points`` — the spot heights of the units of the surface.

    A unit is IN VIEW when it is alive in the epoch's interval
    (:func:`s3dgraphy.functional_units.life`), not declared obliterated
    (:func:`s3dgraphy.obliteration.horizon_obliteration`) and not covered
    (overlies, fills) by another unit alive in the same interval. Changing
    epoch changes the surface."""
    from .obliteration import horizon_obliteration
    chron = graph.chronology() if chronology is None else chronology
    intervals = graph.epoch_intervals() if epoch_intervals is None else epoch_intervals
    ep = _node(graph, epoch_id)
    if ep is None:
        raise KeyError(f"no epoch {epoch_id!r} in this graph")
    iv = intervals.get(epoch_id) or {}
    horizon = (iv.get("start"), iv.get("end"))
    split = horizon_obliteration(graph, horizon, chronology=chron, epoch_intervals=intervals)
    alive = {r["unit"] for r in split["perceivable"]}
    cover = _covering(graph)
    spots = {s["extractor"]: s for s in spot_heights(graph)}
    portions, covered, points = [], [], []
    seen_spots: set = set()
    for r in split["perceivable"]:
        uid = r["unit"]
        node = _node(graph, uid)
        fam = _fu.evidence_of_unit(node)
        by = sorted(c for c in cover.get(uid, []) if c in alive and c != uid)
        row = {"unit": uid, "name": getattr(node, "name", None), "type": _type_of(node), "family": fam,
               "covered_by": by}
        if by:
            covered.append(row)
            continue
        chains = provenance(graph, uid)
        comb = next((c for c in chains if c["kind"] == "combiner" and interpolation_of(graph, c["node"])), None)
        # one spot per extractor: a reading with a top AND a bottom reaches its
        # extractor through two properties (elevation_max/min), not two points
        own_spots = list({c["node"]: spots[c["node"]] for c in chains
                          if c["kind"] == "extractor" and c["node"] in spots}.values())
        if _type_of(node) == "USN":
            row["role"] = "cut"
        elif comb is not None:
            row["role"] = "surface"
            it = interpolation_of(graph, comb["node"])
            row["interpolation"] = {k: it.get(k) for k in ("combiner", "name", "method", "category", "cited", "params")}
        elif own_spots and fam == _fu.DOCUMENTARY:
            # a reading: a USD that is a point or a tract of a core
            row["role"] = "point"
        else:
            row["role"] = "top"
        if own_spots:
            row["spots"] = [s["extractor"] for s in own_spots]
            points.extend(s for s in own_spots if s["extractor"] not in seen_spots)
            seen_spots.update(s["extractor"] for s in own_spots)
        portions.append(row)
    return {"epoch": epoch_id, "name": getattr(ep, "name", None), "horizon": horizon,
            "portions": portions, "covered": covered, "undated": split["undated"],
            "obliterated": split["obliterated"], "points": points}


# ── stable ids, the points a combiner cites ─────────────────────────────────

def _stable(*parts: Any) -> str:
    import hashlib  # noqa: PLC0415
    return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:10]


def _points_of(graph: Any, extractor_ids: Iterable[str]) -> List[Dict[str, Any]]:
    by = {s["extractor"]: s for s in spot_heights(graph)}
    return [by[x] for x in extractor_ids if x in by]

points_of = _points_of


def _version() -> str:
    from . import __version__ as _v  # noqa: PLC0415
    return str(_v)


def dtc_card(graph: Any, node_id: str) -> Optional[Dict[str, Any]]:
    """THE DTC CARD OF A COMBINER (MICRO-PT13 (b), the test case of the DTC for
    the parameters of a computation): METHOD, TOOL, VERSION, the PARAMETERS
    each with its ORIGIN (declared · remembered · calibrated · default) and
    what the origin carries (the values remembered, the calibration curve),
    the VALIDATION metrics. For an interpolation and for a carta degli
    interri. None for a node with neither."""
    cid = node_id if _type_of(_node(graph, node_id)) == "combiner" else _combiner_of(graph, node_id)
    if cid is None:
        return None
    node = _node(graph, cid)
    b = burial_map_of(graph, cid)
    if b is not None:
        return {"combiner": cid, "name": getattr(node, "name", None), "kind": "burial_map",
                "method": "map algebra (top − bottom)", "tool": "s3dgraphy",
                "software": b.get("software") or [], "external": False,
                "params": [{"name": "top", "value": b.get("top_unit") or b.get("top"), "origin": "declared"},
                           {"name": "bottom", "value": b.get("bottom_unit") or b.get("bottom"), "origin": "declared"},
                           {"name": "class_step_m", "value": (b.get("classes") or {}).get("step"), "origin": "declared"}],
                "validation": b.get("validation") or [], "calibration": None,
                "outputs": b.get("result") or {}}
    it = interpolation_of(graph, cid)
    if not it:
        return None
    po = it.get("params_origin") or {}
    params = []
    for k2, v in (it.get("params") or {}).items():
        if k2.startswith("_"):
            continue
        o = dict(po.get(k2) or {"origin": "declared" if it.get("external") else "default"})
        row = {"name": k2, "value": v, "origin": o.get("origin")}
        if o.get("remembered"):
            row["remembered"] = o["remembered"]
        if o.get("note"):
            row["note"] = o["note"]
        if o.get("calibration"):
            c = o["calibration"]
            row["calibration"] = {k3: c.get(k3) for k3 in ("metric", "reference", "best", "normalization", "smooth")}
        params.append(row)
    if it.get("phi_per_m") is not None:
        params.append({"name": "phi_per_m", "value": it["phi_per_m"], "origin": "derived",
                       "note": f"tension normalised: {it.get('params', {}).get('normalization') or 'scale'}"})
    calib = next((dict((po.get(k2) or {}).get("calibration")) for k2 in po if (po.get(k2) or {}).get("calibration")), None)
    validation = list(it.get("validation") or [])
    cv = it.get("cross_validation") or {}
    if not any(v.get("metric") == "cross-validation rmse" for v in validation) and cv.get("rmse") is not None:
        validation.append({"metric": "cross-validation rmse", "reference": f"{cv.get('k')} folds, seed {cv.get('seed')}",
                           "value": cv.get("rmse"), "n": cv.get("n")})
    sw = it.get("software") or []
    return {"combiner": cid, "name": it.get("name"), "kind": "interpolation", "method": it.get("method"),
            "tool": it.get("tool"), "software": sw, "external": bool(it.get("external")),
            "params": params, "validation": validation, "calibration": calib,
            "outputs": it.get("result") or {}}


# ── the chain that leaves EMStudio: raster DEM → contours → mesh (MICRO-PT12) ─

#: the DTC process kind of a surface computed here (em_visual_rules 1.6.57)
DTC_INTERPOLATION = "interpolation"
#: the folder, beside the em.json, the chain's files are written in
CHAIN_FOLDER = "paleosurface"


def _combiner_of(graph: Any, node_id: str) -> Optional[str]:
    node = _node(graph, node_id)
    if node is None:
        return None
    if _type_of(node) == "combiner":
        return node_id
    return next((c["node"] for c in provenance(graph, node_id) if c["kind"] == "combiner"), None)


def _unit_of(graph: Any, combiner_id: str) -> Optional[str]:
    it = interpolation_of(graph, combiner_id) or {}
    return (it.get("units") or [None])[0]


def _epsg(crs: Optional[str]) -> Optional[int]:
    c = str(crs or "")
    if c.upper().startswith("EPSG:") and c[5:].isdigit():
        return int(c[5:])
    return None


def _mark_dem(graph: Any, rid: str) -> None:
    """A GeoTIFF the combiner produced is an ELEVATION raster: say it (kind
    dem) when the reader could not tell from the file (one float band is
    already «dem» for :mod:`.gis.geotiff`)."""
    res = _node(graph, rid)
    if res is None:
        return
    ras = res.data.setdefault("raster", {})
    ras.setdefault("kind", "dem")


def dem_of(graph: Any, node_id: str) -> Optional[str]:
    """The DEM resource of a USV/s or its combiner (``result.dem``, or the
    first gis_layer DEM the combiner reaches), if one was written."""
    cid = _combiner_of(graph, node_id)
    it = interpolation_of(graph, cid) if cid else None
    if not it:
        return None
    rid = (it.get("result") or {}).get("dem")
    if rid and _node(graph, rid) is not None:
        return rid
    for t in _out(graph, cid, "has_linked_resource"):
        d = _data(_node(graph, t))
        if d.get("gis_format") == "geotiff":
            return t
    return None


#: the mark of a proxy a palaeosurface's mesh is (:func:`attach_mesh`; the plugin's ``surface_mesh``) (its resource's data): the unit it
#: belongs to — a new mesh REPLACES the earlier one, never a second proxy
MESH_MARK = "palaeosurface_mesh"


def _drop_old_mesh(graph: Any, uid: str, *, keep_url: str) -> List[str]:
    """The proxies an earlier mesh of the palaeosurface (:func:`attach_mesh`) wrote for ``uid`` (their
    resource marked :data:`MESH_MARK`) under ANOTHER url: their property, shape and resource go (the file stays on disk; the
    DTC step of that mesh loses its output with them). → the urls dropped."""
    from .geometry.proxy import linked_proxy_resources  # noqa: PLC0415
    dropped: List[str] = []
    for pid in _out(graph, uid, "has_property"):
        p = _node(graph, pid)
        if p is None or getattr(p, "property_type", None) != "geometry":
            continue
        sid = getattr(p, "value", None)
        if not sid or _node(graph, sid) is None:
            continue
        for res in linked_proxy_resources(graph, sid):
            d = res.data or {}
            if d.get(MESH_MARK) != uid or d.get("url") == keep_url:
                continue
            dropped.append(str(d.get("url")))
            for nid in (res.node_id, sid, pid):
                graph.remove_node(nid)
            break
    return dropped

# ── the carta degli interri, a citizen of its own (MICRO-PT13) ──────────────

#: ``CombinerNode.data.burial_map`` (node datamodel 1.6.65) = {top, bottom (the
#: combiners of the two palaeosurfaces), top_unit, bottom_unit, crs, grid,
#: stats, classes: {step, start, rows}, ramp, result: {raster, classes_gpkg,
#: classes_geojson}, software, validation}
BURIAL_KEY = "burial_map"
#: the DTC process kind of the raster of the thickness (em_visual_rules 1.6.58)
DTC_MAP_ALGEBRA = "map_algebra"
#: the colour scale of the carta degli interri (em_color_ramps 1.1.0,
#: sequential): the false colours of the render mode fill_map
BURIAL_RAMP = ("sequential", "burial")


def burial_ramp() -> List[str]:
    """The colours of the carta degli interri (``em_color_ramps``
    sequential.burial), from the thinnest to the thickest."""
    from .nodes.base_node import load_json_mapping  # noqa: PLC0415
    r = load_json_mapping("em_color_ramps.json").get("ramps") or {}
    return list(((r.get(BURIAL_RAMP[0]) or {}).get(BURIAL_RAMP[1]) or {}).get("colors") or [])


def burial_map_of(graph: Any, combiner_id: str) -> Optional[Dict[str, Any]]:
    """The carta degli interri a combiner declares: ``{combiner, name, cited,
    **data.burial_map}``, or None."""
    from . import readings as R  # noqa: PLC0415
    c = _node(graph, combiner_id)
    if c is None or _type_of(c) != "combiner":
        return None
    d = R.read_descriptor(graph, combiner_id, BURIAL_KEY)
    if not isinstance(d, dict):
        return None
    return {"combiner": combiner_id, "name": getattr(c, "name", None),
            "cited": _out(graph, combiner_id, "combines"), **d}


def burial_maps(graph: Any) -> List[Dict[str, Any]]:
    """Every carta degli interri of the graph."""
    from . import readings as R  # noqa: PLC0415
    rix = R.index(graph)
    return [burial_map_of(graph, n.node_id) for n in graph.nodes
            if _type_of(n) == "combiner" and R.has_descriptor(graph, n.node_id, BURIAL_KEY, index=rix)]


#: the DTC acquisition kind of a coring campaign (em_visual_rules 1.6.58)
CAMPAIGN_KIND = "coring"


def write_campaigns(graph: Any, by_campaign: Dict[str, Dict[str, Any]], *, table: Optional[str] = None,
                    field: Optional[str] = None, prefix: str = "sond") -> List[Dict[str, Any]]:
    """THE CAMPAIGNS OF CORING (MICRO-PT13, E.D. 8 Dec 2026: «una campagna di
    carotaggio è un insieme di carote, come una campagna fotogrammetrica è un
    insieme di foto»), in THE SAME FORM as a photogrammetric campaign: ONE
    DTCAcquisitionNode (kind ``coring``, family capture, em_visual_rules
    1.6.58) whose ``dtc_had_output`` are the RESOURCES of its members
    (:func:`s3dgraphy.dtc.ingest.bucket_acquisition`) — here the RECORD of
    each borehole (a ResourceNode ``<document>.rec``, the row of the table:
    ``data.record`` {table, row}), which the borehole's DOCUMENT (the core
    read and interpreted) references with ``has_linked_resource``, as a
    document references its photographs. The campaign is named as the table
    writes it; two spellings that differ only in case or spaces («Metro C
    diagnostica», «metro C diagnostica») are ONE campaign (``data.forms``
    keeps both). ``by_campaign`` = ``{key: {name, forms, members: [(document,
    name, row)]}}``. ``[{acquisition_id, name, documents, count}]``."""
    from .dtc.ingest import bucket_acquisition  # noqa: PLC0415
    from .resources.files import add_resource  # noqa: PLC0415
    out = []
    for key in sorted(by_campaign):
        b = by_campaign[key]
        recs = []
        for did, name, row in b["members"]:
            rid = f"{did}.rec"
            if _node(graph, rid) is None:
                res = add_resource(graph, name=f"{name} · registrazione del sondaggio", resource_id=rid,
                                   description="The record of the borehole in the table of the campaign (MICRO-PT13)")
                if table:
                    res.url = f"{table}#row={row}"
            res = _node(graph, rid)
            res.data["record"] = {"table": table, "row": row}
            eid = f"{did}__has_linked_resource__{rid}"
            if graph.find_edge_by_id(eid) is None:
                graph.add_edge(eid, did, rid, "has_linked_resource")
            recs.append(rid)
        aid = f"{prefix}.campagna.{_stable(key)}"
        got = bucket_acquisition(graph, recs, acquisition_id=aid, name=b["name"], dtc_kind=CAMPAIGN_KIND,
                                 metadata={"campaign": b["name"], "forms": list(b["forms"]),
                                           "field": field, "table": table})
        acq = _node(graph, got["acquisition_id"])
        if acq is not None:
            acq.data["dtc_kind"] = CAMPAIGN_KIND
        out.append({"acquisition_id": got["acquisition_id"], "name": b["name"], "forms": list(b["forms"]),
                    "documents": [m[0] for m in b["members"]], "count": len(b["members"])})
    return out


def campaigns(graph: Any) -> List[Dict[str, Any]]:
    """The coring campaigns of the graph and the boreholes in them (read off
    the edges: acquisition → record ← document). ``[{acquisition_id, name,
    documents, count}]``."""
    from .dtc.ingest import acquisition_members  # noqa: PLC0415
    out = []
    for n in graph.nodes:
        if getattr(n, "node_type", None) != "dtc_acquisition" or _data(n).get("dtc_kind") != CAMPAIGN_KIND:
            continue
        docs = []
        for rid in acquisition_members(graph, n.node_id):
            docs.extend(d for d in _in(graph, rid, "has_linked_resource") if _type_of(_node(graph, d)) == "document")
        out.append({"acquisition_id": n.node_id, "name": getattr(n, "name", None), "documents": sorted(set(docs)),
                    "count": len(set(docs))})
    out.sort(key=lambda c: str(c["name"]))
    return out


def core_stratigraphy(graph: Any, documents: Optional[Sequence[str]] = None, *,
                      tolerance: float = 0.01) -> Dict[str, Any]:
    """THE STRATIGRAPHY INSIDE THE CORE (MICRO-PT12, E.D. 8 Dec 2026): within
    each borehole, the units of its readings ordered by height, and
    ``overlies`` from the higher to the next lower WHEN THE HEIGHTS SAY SO —
    the bottom of the upper (its min, else its top) not below the top of the
    lower (its max, else its min) beyond ``tolerance``. Two readings whose
    tracts overlap (a structure inside a layer) say nothing: no edge. The
    reading of the present ground on the collar (``ATT``) is no layer: left
    out. A NATURAL reading (GEO) above an ANTHROPIC one is written as the
    heights say and FLAGGED (MICRO-PT13, E.D.: «segnalate all'import come da
    verificare, non corrette»): the edge's ``attributes.check`` =
    ``to_verify``, ``attributes.anomaly`` = ``natural_over_anthropic``, and
    the pair listed in ``anomalies``. The
    relation is DEDUCED FROM THE DOCUMENT: the edge carries ``attributes``
    {source: the extractor of the upper reading, sources: both extractors,
    document, origin: «deduced_from_document»}. So the rule «in view» covers
    the geological under the late antique in the late antique epoch.
    ``{edges: [id], pairs, overlapping, boreholes, anomalies: [{document,
    name, upper, lower, upper_category, lower_category, edges}]}``."""
    from .edges.edge import Edge  # noqa: F401,PLC0415
    by_doc: Dict[str, List[Dict[str, Any]]] = {}
    for s in spot_heights(graph):
        if s.get("present"):
            continue
        if s["document"] and (documents is None or s["document"] in documents) and s["units"]:
            by_doc.setdefault(s["document"], []).append(s)
    edges, overlapping = [], 0
    anomalies: List[Dict[str, Any]] = []

    def natural(s):
        # the flag the import wrote (a mapping's ``natural``, a profile's category):
        # read, never guessed from the acronym here (MICRO-PT17)
        return bool(s.get("natural"))

    def bottom(s):
        return s["z_min"] if s["z_min"] is not None else s["z"]

    def top(s):
        return s["z_max"] if s["z_max"] is not None else s["z_min"]
    for doc, ss in by_doc.items():
        ss = [s for s in ss if s["z"] is not None]
        ss.sort(key=lambda s: -s["z"])
        pairs = []
        for i, up in enumerate(ss):
            below = [lo for lo in ss[i + 1:] if top(lo) <= bottom(up) + tolerance]
            overlapping += sum(1 for lo in ss[i + 1:] if lo not in below)
            if not below:
                continue
            # the reading IMMEDIATELY under: the highest top among those wholly below
            hi = max(top(lo) for lo in below)
            pairs += [(up, lo) for lo in below if top(lo) >= hi - tolerance]
        for up, lo in pairs:
            flag = natural(up) and not natural(lo)
            mine = []
            for a in up["units"]:
                for b in lo["units"]:
                    if a == b:
                        continue
                    eid = f"{a}__overlies__{b}"
                    e = graph.find_edge_by_id(eid)
                    if e is None:
                        e = graph.add_edge(eid, a, b, "overlies")
                    attrs = getattr(e, "attributes", None)
                    if attrs is None:
                        e.attributes = attrs = {}
                    attrs.update({"source": up["extractor"], "sources": [up["extractor"], lo["extractor"]],
                                  "document": doc, "origin": "deduced_from_document"})
                    if flag:
                        attrs.update({"check": "to_verify", "anomaly": "natural_over_anthropic"})
                    else:
                        attrs.pop("check", None)
                        attrs.pop("anomaly", None)
                    edges.append(eid)
                    mine.append(eid)
            if flag:
                anomalies.append({"document": doc, "name": up.get("document_name"), "upper": up["extractor"],
                                  "lower": lo["extractor"], "upper_category": up.get("category"),
                                  "lower_category": lo.get("category"), "edges": mine})
    return {"edges": edges, "pairs": len(edges), "overlapping": overlapping, "boreholes": len(by_doc),
            "anomalies": anomalies}


def core_anomalies(graph: Any) -> List[Dict[str, Any]]:
    """The relations deduced inside the cores that are FLAGGED to verify
    (:func:`core_stratigraphy`): ``[{edge, upper, lower, document, anomaly}]``."""
    out = []
    for e in graph.edges:
        a = getattr(e, "attributes", None) or {}
        if e.edge_type == "overlies" and a.get("check") == "to_verify":
            out.append({"edge": e.edge_id, "upper": e.edge_source, "lower": e.edge_target,
                        "document": a.get("document"), "anomaly": a.get("anomaly")})
    return out


def migrate_provisional(graph: Any) -> Dict[str, Any]:
    """MICRO-PT9's PROVISIONAL keys → the declared form (node datamodel
    1.6.64, MICRO-PT12). Idempotent:

    * ``ExtractorNode.data.spot_height.position`` (+ ``crs``, ``z_max`` /
      ``z_min``) → a REGION: an AnnotationRegion of kind point in the
      coordinates of the world, on the extractor's document, the extractor
      extracted_from it (and no longer extracted_from the document directly);
      position, crs and the heights leave the extractor (the heights are the
      qualia it is the provenance of);
    * ``DocumentNode.data.borehole.position`` / ``crs`` leave (the regions say
      where); the kept fields go under ``fields``;
    * the PropertyNode ``surface`` of an interpolation → ``palaeosurface``.

    ``{regions, extractors, documents, properties}`` (counts)."""
    from .nodes.annotation_region_node import AnnotationRegionNode  # noqa: PLC0415
    n_reg = n_ext = n_doc = n_prop = 0
    for n in list(graph.nodes):
        t = _type_of(n)
        d = _data(n)
        if t == "extractor" and isinstance(d.get(SPOT_KEY), dict) and "position" in d[SPOT_KEY]:
            sp = d[SPOT_KEY]
            pos = sp.get("position") or []
            doc = None
            for e in list(graph.edges):
                if e.edge_source == n.node_id and e.edge_type == "extracted_from":
                    tn = _node(graph, e.edge_target)
                    if tn is not None and _type_of(tn) == "document":
                        doc = e.edge_target
            z = sp.get("z_max") if sp.get("z_max") is not None else sp.get("z_min")
            if len(pos) >= 2 and sp.get("crs"):
                rid = f"{n.node_id[:-2] if n.node_id.endswith('.x') else n.node_id}.r"
                if _node(graph, rid) is None:
                    graph.add_node(AnnotationRegionNode(
                        rid, f"{getattr(n, 'name', n.node_id)}", geometry_kind="point",
                        coords=[[float(pos[0]), float(pos[1]), float(z if z is not None else 0.0)]],
                        crs=sp["crs"], resource_id=doc,
                        description="Where the borehole is, in the world: the point of this reading (migrated from MICRO-PT9)"))
                    n_reg += 1
                if doc:
                    eid = f"{rid}__is_on_resource__{doc}"
                    if graph.find_edge_by_id(eid) is None:
                        graph.add_edge(eid, rid, doc, "is_on_resource")
                    old = f"{n.node_id}__extracted_from__{doc}"
                    if graph.find_edge_by_id(old) is not None and hasattr(graph, "remove_edge"):
                        graph.remove_edge(old)
                eid = f"{n.node_id}__extracted_from__{rid}"
                if graph.find_edge_by_id(eid) is None:
                    graph.add_edge(eid, n.node_id, rid, "extracted_from")
            n.data[SPOT_KEY] = {k: v for k, v in sp.items() if k not in ("position", "crs", "z_max", "z_min")}
            n_ext += 1
        elif t == "document" and isinstance(d.get(BOREHOLE_KEY), dict) and (
                "position" in d[BOREHOLE_KEY] or "crs" in d[BOREHOLE_KEY]):
            bh = d[BOREHOLE_KEY]
            fields = {k: v for k, v in bh.items() if k not in ("position", "crs", "table", "row", "fields")}
            n.data[BOREHOLE_KEY] = {"table": bh.get("table"), "row": bh.get("row"),
                                    "fields": {**(bh.get("fields") or {}), **fields}}
            n_doc += 1
        elif t == "property" and (getattr(n, "name", None) == LEGACY_SURFACE_PROPERTY or
                                  getattr(n, "property_type", None) == LEGACY_SURFACE_PROPERTY):
            from . import readings as _R  # noqa: PLC0415
            if any(_type_of(_node(graph, x)) == "combiner" and _R.has_descriptor(graph, x, INTERP_KEY)
                   for x in _out(graph, n.node_id, "has_data_provenance") if _node(graph, x) is not None):
                n.name = SURFACE_PROPERTY
                if hasattr(n, "property_type"):
                    n.property_type = SURFACE_PROPERTY
                n.data["property_type"] = SURFACE_PROPERTY
                n_prop += 1
    return {"regions": n_reg, "extractors": n_ext, "documents": n_doc, "properties": n_prop}


# ── the render mode (visual rules), read here for every consumer ─────────────

def render_rules() -> Dict[str, Any]:
    """``em_visual_rules.render_modes`` (1.6.55): evidence_gradient,
    point_glyph, spot_glyphs, core, fill_map."""
    from .nodes.base_node import load_json_mapping  # noqa: PLC0415
    return dict(load_json_mapping("em_visual_rules.json").get("render_modes") or {})


def evidence_weight(d: Optional[float], radius: float, curve: str = "smoothstep", exponent: float = 1.0) -> float:
    """The share of DOCUMENTARY truth at distance ``d`` (metres, planimetric)
    from the nearest cited point: 1 on the point, 0 from ``radius`` on.
    ``curve`` linear · smoothstep · exponential (``exponent`` sharpens). 0
    when there is no point (d None). A render mode, never written."""
    if d is None or radius <= 0:
        return 0.0
    t = max(0.0, min(1.0, d / radius))
    if curve == "linear":
        w = 1.0 - t
    elif curve == "exponential":
        w = math.exp(-3.0 * t) * (1.0 - t)
    else:
        w = 1.0 - (t * t * (3.0 - 2.0 * t))
    return w ** max(exponent, 1e-6)




combiner_of = _combiner_of
unit_of = _unit_of
stable_key = _stable


# ── writing the results of a computation: the grammar the plugin calls ──────
# (MICRO-PT17: the numbers come from the plugin of the profile «quote»; the
# nodes, edges, descriptors and resources are written HERE, the same for
# every host)

def declare_interpolation(graph: Any, *, key: str, cited: Sequence[str], descriptor: Dict[str, Any],
                          unit_name: str, combiner_name: str, value: str,
                          combiner_description: Optional[str] = None, unit_description: Optional[str] = None,
                          epoch: Optional[str] = None, author: Optional[str] = None,
                          act_start: Optional[str] = None) -> Dict[str, Any]:
    """An INTERPOLATION in the graph, one step: the CombinerNode
    ``comb.surf.<key>`` whose ``data.interpolation`` is the DESCRIPTOR
    (method, tool, software, params, params_origin, crs, filter, grid,
    cross_validation, checks, result… — node datamodel 1.6.65, written as
    given), ``combines`` → the ``cited`` extractors, the USV/s
    ``usvs.surf.<key>`` with its PropertyNode ``prop.surf.<key>`` (quale
    ``palaeosurface``, value ``value``) whose provenance is the combiner, in
    ``epoch`` (has_first_epoch). Idempotent: the same key UPDATES the
    descriptor. ``{combiner_id, unit_id, property_id}``."""
    from .nodes.combiner_node import CombinerNode  # noqa: PLC0415
    from .nodes.property_node import PropertyNode  # noqa: PLC0415
    from .nodes.stratigraphic_node import StructuralVirtualStratigraphicUnit  # noqa: PLC0415
    if epoch is not None and _node(graph, epoch) is None:
        raise KeyError(f"no epoch {epoch!r} in this graph")
    if not isinstance(descriptor, dict) or not descriptor.get("method"):
        raise ValueError("the descriptor of an interpolation says at least its method")
    for po in (descriptor.get("params_origin") or {}).values():
        if not isinstance(po, dict) or po.get("origin") not in PARAM_ORIGINS:
            raise ValueError(f"params_origin: an origin among {', '.join(PARAM_ORIGINS)}")
    cid, uid, pid = f"comb.surf.{key}", f"usvs.surf.{key}", f"prop.surf.{key}"
    data: Dict[str, Any] = {}
    if act_start:
        data["act_start"] = act_start
    comb = _node(graph, cid)
    if comb is None:
        comb = CombinerNode(cid, combiner_name, description=combiner_description or "", data=data)
        graph.add_node(comb)
    else:
        comb.data.update(data)
    if author:
        from .data_to_nodes import set_author  # noqa: PLC0415
        set_author(graph, comb, author, replace=True)
    # MICRO-PT18 §7: the descriptor is properties of the combiner, not data
    from . import readings as R  # noqa: PLC0415
    R.write_descriptor(graph, cid, INTERP_KEY, descriptor)
    for x in cited:
        eid = f"{cid}__combines__{x}"
        if graph.find_edge_by_id(eid) is None:
            graph.add_edge(eid, cid, x, "combines")
    if _node(graph, uid) is None:
        graph.add_node(StructuralVirtualStratigraphicUnit(uid, unit_name, description=unit_description or ""))
    if _node(graph, pid) is None:
        graph.add_node(PropertyNode(pid, SURFACE_PROPERTY, description="", value=value,
                                    property_type=SURFACE_PROPERTY,
                                    data={"property_type": SURFACE_PROPERTY, "value": value}))
    for eid, a, b, t in ((f"{uid}__has_property__{pid}", uid, pid, "has_property"),
                         (f"{pid}__has_data_provenance__{cid}", pid, cid, "has_data_provenance")):
        if graph.find_edge_by_id(eid) is None:
            graph.add_edge(eid, a, b, t)
    if epoch:
        eid = f"{uid}__has_first_epoch__{epoch}"
        if graph.find_edge_by_id(eid) is None:
            graph.add_edge(eid, uid, epoch, "has_first_epoch")
    return {"combiner_id": cid, "unit_id": uid, "property_id": pid}


def update_interpolation(graph: Any, combiner_id: str, **fields: Any) -> Dict[str, Any]:
    """The descriptor of an interpolation updated IN PLACE (a calibration:
    the combiner's id does not change, its identity is the act): the
    ``fields`` replace the descriptor's keys. → the descriptor."""
    from . import readings as R  # noqa: PLC0415
    cid = _combiner_of(graph, combiner_id)
    node = _node(graph, cid) if cid else None
    d = R.read_descriptor(graph, cid, INTERP_KEY) if node is not None else None
    if not isinstance(d, dict):
        raise ValueError(f"{combiner_id!r}: no interpolation to update")
    if not fields and INTERP_KEY not in _data(node):
        return d
    d.update(fields)
    return R.write_descriptor(graph, cid, INTERP_KEY, d)


def set_result(graph: Any, combiner_id: str, **result: Any) -> Dict[str, Any]:
    """``data.interpolation.result`` of a combiner, keys added (``dem`` = the
    resource of its DEM)."""
    d = update_interpolation(graph, combiner_id)
    r = dict(d.get("result") or {})
    r.update(result)
    update_interpolation(graph, combiner_id, result=r)
    return r


def declare_output(graph: Any, combiner_id: str, path: str, *, url: str, crs: Optional[str] = None,
                   name: Optional[str] = None, raster_kind: Optional[str] = None,
                   feature_key: Optional[str] = None, tier: Optional[str] = None,
                   derivation: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A FILE a computation made, as an OUTPUT RESOURCE of its combiner (a
    ``gis_layer``, combiner ─has_linked_resource→ resource; not a RM): the
    DEM GeoTIFF of a palaeosurface (``raster_kind`` ``dem``: said when the
    reader could not tell), the raster of a thickness (``thickness``), the
    classes of a carta degli interri; ``tier`` (``distribution``);
    ``derivation`` = the DTC step that made it ({dtc_kind, technique,
    parameters, software, inputs, author, at, name},
    :func:`s3dgraphy.dtc.ingest.declare_derivation`). ``{resource_id,
    process_id, warnings}``."""
    from .gis.layer import add_gis_layer  # noqa: PLC0415
    kw = {"feature_key": feature_key} if feature_key else {}
    got = add_gis_layer(graph, path, url=url, crs=crs, attach_to=combiner_id, name=name, **kw)
    rid = got["resource_id"]
    warnings = list(got["warnings"])
    res = _node(graph, rid)
    if res is not None:
        if raster_kind == "dem":
            _mark_dem(graph, rid)
        elif raster_kind:
            res.data.setdefault("raster", {})["kind"] = raster_kind
        if tier:
            res.data["tier"] = tier
    pid = None
    if derivation:
        from .dtc.ingest import declare_derivation  # noqa: PLC0415
        st = declare_derivation(graph, rid, list(derivation.get("inputs") or []), dtc_kind=derivation["dtc_kind"],
                                technique=derivation.get("technique"), parameters=derivation.get("parameters"),
                                software=derivation.get("software"), author=derivation.get("author"),
                                at=derivation.get("at"), name=derivation.get("name"))
        pid = st.get("process_id")
        warnings += st.get("warnings") or []
    return {"resource_id": rid, "process_id": pid, "warnings": warnings}


def attach_mesh(graph: Any, unit_id: str, url: str, *, checksum: str, size_bytes: int,
                inputs: Sequence[str] = (), parameters: Optional[Dict[str, Any]] = None,
                software: Optional[Sequence[Dict[str, Any]]] = None, technique: str = "grid triangulation",
                author: Optional[str] = None, at: Optional[str] = None, name: Optional[str] = None,
                media_type: str = "model/gltf-binary") -> Dict[str, Any]:
    """The MESH of a palaeosurface made the PROXY of its USV/s (its
    representation): an earlier mesh under another url is REPLACED (its
    property, shape and resource go; the file stays on disk), the new one is
    a geometry proxy (:func:`s3dgraphy.geometry.proxy.create_geometry_proxy`)
    whose resource carries its digest, size, media type, residency and the
    mark :data:`MESH_MARK`, DERIVED (DTC ``format_conversion``) from
    ``inputs`` (the DEM). ``{unit_id, property_id, shape_id, resource_id,
    process_id, replaced, warnings}``."""
    from .dtc.ingest import declare_derivation  # noqa: PLC0415
    from .geometry.proxy import create_geometry_proxy, proxy_resource_id  # noqa: PLC0415
    replaced = _drop_old_mesh(graph, unit_id, keep_url=url)
    got = create_geometry_proxy(graph, unit_id, {"url": url}, author=author)
    rid = proxy_resource_id(got.shape_id)
    res = _node(graph, rid)
    if res is not None:
        # the file is THERE, just written: its digest, size and media type (what
        # EMStudio's proxies carry, so the Space draws it at once)
        res.data.update({"checksum": checksum, "residency": "resident", "media_type": media_type,
                         "size_bytes": int(size_bytes), MESH_MARK: unit_id})
    step = declare_derivation(graph, rid, list(inputs), dtc_kind="format_conversion", technique=technique,
                              parameters=parameters, software=software, author=author, at=at, name=name)
    return {"unit_id": unit_id, "property_id": got.property_id, "shape_id": got.shape_id, "resource_id": rid,
            "process_id": step.get("process_id"), "replaced": replaced,
            "warnings": list(got.warnings) + (step.get("warnings") or [])}


def declare_burial_map(graph: Any, top: str, bottom: str, *, name: Optional[str] = None) -> Dict[str, Any]:
    """A CARTA DEGLI INTERRI in the graph (MICRO-PT13): the CombinerNode
    ``comb.burial.<key>`` of the thickness between two palaeosurfaces (``top``
    and ``bottom``: USV/s produced by an interpolation, or their combiners),
    ``combines`` → the extractors BOTH surfaces cite. Its descriptor
    (:func:`set_burial_map`) and its files (:func:`declare_output`) follow.
    ``{combiner_id, top, bottom, top_name, bottom_name, crs, key}``."""
    from .nodes.combiner_node import CombinerNode  # noqa: PLC0415
    tc, bc = _combiner_of(graph, top), _combiner_of(graph, bottom)
    ti = interpolation_of(graph, tc) if tc else None
    bi = interpolation_of(graph, bc) if bc else None
    if not ti or not bi:
        raise ValueError("top and bottom must be palaeosurfaces (a USV/s produced by an interpolation, or its combiner)")
    if tc == bc:
        raise ValueError("top and bottom are the same surface")
    if ti.get("crs") and bi.get("crs") and _epsg(ti["crs"]) != _epsg(bi["crs"]):
        raise ValueError(f"the two surfaces are in {ti['crs']} and {bi['crs']}: reproject first")
    tname = (ti.get("units") and getattr(_node(graph, ti["units"][0]), "name", None)) or ti.get("name") or tc
    bname = (bi.get("units") and getattr(_node(graph, bi["units"][0]), "name", None)) or bi.get("name") or bc
    key = _stable("burial", tc, bc)
    cid = f"comb.burial.{key}"
    label = name or f"Carta degli interri · {tname} – {bname}"
    comb = _node(graph, cid)
    if comb is None:
        comb = CombinerNode(cid, label, description="The thickness between two palaeosurfaces (carta degli interri, MICRO-PT13)",
                            data={})
        graph.add_node(comb)
    else:
        comb.name = label
    for x in sorted(set(ti.get("cited") or []) | set(bi.get("cited") or [])):
        eid = f"{cid}__combines__{x}"
        if graph.find_edge_by_id(eid) is None:
            graph.add_edge(eid, cid, x, "combines")
    return {"combiner_id": cid, "top": tc, "bottom": bc, "top_name": tname, "bottom_name": bname,
            "crs": ti.get("crs") or bi.get("crs"), "key": key, "label": label,
            "top_unit": (ti.get("units") or [None])[0], "bottom_unit": (bi.get("units") or [None])[0],
            "bottom_external": (bi.get("result") or {}).get("kind") == "raster"}


def set_burial_map(graph: Any, combiner_id: str, descriptor: Dict[str, Any], *, author: Optional[str] = None,
                   at: Optional[str] = None) -> Dict[str, Any]:
    """``CombinerNode.data.burial_map`` (node datamodel 1.6.65) written as
    given: {top, bottom, top_unit, bottom_unit, crs, grid, stats, classes:
    {step, start, rows}, ramp, software, result: {raster, classes_gpkg,
    classes_geojson}}."""
    node = _node(graph, combiner_id)
    if node is None or _type_of(node) != "combiner":
        raise ValueError(f"{combiner_id!r} is not a combiner")
    from . import readings as R  # noqa: PLC0415
    R.write_descriptor(graph, combiner_id, BURIAL_KEY, descriptor)
    if author:
        from .data_to_nodes import set_author  # noqa: PLC0415
        set_author(graph, node, author, replace=True)
    if at:
        node.data["act_start"] = at
    return descriptor


# ── validation (structural: no number recomputed) ───────────────────────────

def check(graph: Any) -> List[Dict[str, Any]]:
    """The STRUCTURAL problems of the spot heights and palaeosurfaces of a
    graph, ``[{code, level, node, en, it}]`` — what anyone can verify with
    s3Dgraphy alone:

    * ``spot_without_region`` (error): an extractor with ``spot_height`` and no
      point region — it has no place;
    * ``region_not_in_world`` (error): its region has no CRS, or a local one;
    * ``spot_without_unit`` (warning): no height property whose provenance it
      is supports a unit — the extractor is not tied;
    * ``cited_without_spot`` (error): an interpolation cites an extractor that
      is not a spot height;
    * ``interpolation_without_crs`` (warning): the descriptor says no CRS;
    * ``output_missing`` (error): ``result.dem`` / a carta's raster names a
      node that is not there;
    * ``overlies_cycle`` (error): the units of the spot heights overlie
      each other in a cycle."""
    out: List[Dict[str, Any]] = []

    def say(code, level, node, en, it):
        out.append({"code": code, "level": level, "node": node, "en": en, "it": it})
    from . import readings as R  # noqa: PLC0415
    ix = _index(graph)
    rix = R.index(graph)
    spot_ids = set()
    units = set()
    for n in graph.nodes:
        if _type_of(n) != "extractor" or not R.is_spot_reading(graph, n.node_id, index=rix):
            continue
        spot_ids.add(n.node_id)
        where = R.reading_position(graph, n.node_id, index=rix)
        if where is None:
            say("spot_without_region", "error", n.node_id,
                f"{n.node_id}: a spot height with no place (no position of its own, no georeference of its document, no region)",
                f"{n.node_id}: un punto quota senza posto (né posizione propria, né georiferimento del documento, né regione)")
        else:
            crs = where.get("crs")
            if not crs or str(crs).lower() == "local":
                say("region_not_in_world", "error", n.node_id,
                    f"{n.node_id}: its place is not in the coordinates of the world (no CRS)",
                    f"{n.node_id}: il suo posto non è nelle coordinate del mondo (manca il CRS)")
        hs = _heights(graph, n.node_id, ix)
        if not hs["units"]:
            say("spot_without_unit", "warning", n.node_id, f"{n.node_id}: it supports no unit",
                f"{n.node_id}: non sostiene nessuna unità")
        units.update(hs["units"])
    for n in graph.nodes:
        if _type_of(n) != "combiner":
            continue
        it = R.read_descriptor(graph, n.node_id, INTERP_KEY, index=rix)
        if isinstance(it, dict):
            for x in ix["out"].get((n.node_id, "combines"), []):
                if x not in spot_ids:
                    say("cited_without_spot", "error", n.node_id, f"{n.node_id}: cites {x}, not a spot height",
                        f"{n.node_id}: cita {x}, che non è un punto quota")
            if not it.get("crs"):
                say("interpolation_without_crs", "warning", n.node_id, f"{n.node_id}: the interpolation says no CRS",
                    f"{n.node_id}: l'interpolazione non dice il CRS")
            dem = (it.get("result") or {}).get("dem")
            if dem and _node(graph, dem) is None:
                say("output_missing", "error", n.node_id, f"{n.node_id}: its DEM {dem} is not in the graph",
                    f"{n.node_id}: il suo DEM {dem} non è nel grafo")
        bm = R.read_descriptor(graph, n.node_id, BURIAL_KEY, index=rix)
        if isinstance(bm, dict):
            for k, v in (bm.get("result") or {}).items():
                if v and _node(graph, v) is None:
                    say("output_missing", "error", n.node_id, f"{n.node_id}: its {k} {v} is not in the graph",
                        f"{n.node_id}: il suo {k} {v} non è nel grafo")
    for d in R.data_keys(graph):
        say("data_key_not_migrated", "warning", d["node"],
            f"{d['node']}: data.{d['key']} is a fact that is a property since MICRO-PT18 (s3dgraphy.readings.migrate)",
            f"{d['node']}: data.{d['key']} è un fatto che da MICRO-PT18 è una proprietà (s3dgraphy.readings.migrate)")
    # cycles of overlies among the units of the spot heights
    nxt: Dict[str, List[str]] = {}
    for e in graph.edges:
        if e.edge_type == "overlies" and e.edge_source in units and e.edge_target in units:
            nxt.setdefault(e.edge_source, []).append(e.edge_target)
    state: Dict[str, int] = {}
    for start in sorted(nxt):
        if state.get(start):
            continue
        stack = [(start, iter(nxt.get(start, [])))]
        path = [start]
        state[start] = 1
        while stack:
            node, it_ = stack[-1]
            child = next(it_, None)
            if child is None:
                state[node] = 2
                stack.pop()
                path.pop()
                continue
            if state.get(child) == 1:
                cyc = path[path.index(child):] + [child]
                say("overlies_cycle", "error", child, "overlies in a cycle: " + " → ".join(cyc),
                    "overlies in un ciclo: " + " → ".join(cyc))
            elif not state.get(child):
                state[child] = 1
                stack.append((child, iter(nxt.get(child, []))))
                path.append(child)
    return out


# ── what moved to the plugin of the profile «quote» (MICRO-PT17) ────────────

#: the names that left this module, and where they are now
MOVED = {
    **{n: "quote_core" for n in (
        "EULER", "METHODS", "DEFAULT_TENSION", "NORMALIZATIONS", "DEFAULT_NORMALIZATION", "GRASS_NPMIN",
        "CALIBRATION_TENSIONS", "NODATA", "DEFAULT_CLASS_STEP", "rst_basis", "dnorm", "phi_of", "grid_spec",
        "interpolate", "sample", "cross_validate", "calibrate_tension", "check_limits", "fill_map",
        "read_ascii_grid", "resample", "grid_rows", "class_breaks", "class_polygons")},
    **{n: "quote.paleo" for n in (
        "DEFAULT_ADMITTED", "write_interpolation", "calibrate_combiner", "import_surface", "read_raster",
        "surface_of", "full_surface", "export_dem", "palaeo_contours", "to_scene", "surface_mesh",
        "surface_at", "thickness_check", "thickness_grid", "write_burial_map")},
    **{n: "quote.boreholes" for n in (
        "KNOWN_CATEGORIES", "KNOWN_CATEGORIES_SOURCE", "PRESENT_CATEGORY", "read_table", "guess_categories",
        "category_label", "propose_epochs", "import_boreholes")},
}


def __getattr__(name: str) -> Any:
    """A name that moved answers WHERE it went (never delegated: s3Dgraphy
    does not import the plugin)."""
    where = MOVED.get(name)
    if where is None:
        raise AttributeError(f"module 's3dgraphy.paleosurface' has no attribute {name!r}")
    raise AttributeError(
        f"s3dgraphy.paleosurface.{name} moved to the plugin of the profile «quote» ({where}, MICRO-PT17): "
        f"install the profile with its code (em-profiles/profiles/quote) and use {where}.{name}; "
        f"s3Dgraphy keeps the grammar (reading, writing, querying, validating) and reads the results")


__all__ = [
    "SPOT_KEY", "COLLAR_KEY", "BOREHOLE_KEY", "INTERP_KEY", "SURFACE_PROPERTY", "LEGACY_SURFACE_PROPERTY",
    "HEIGHT_QUALIA", "SPOT_TYPES", "SPOT_TYPES_SCHEME", "SPOT_TYPES_VERSION", "PARAM_ORIGINS",
    "DTC_INTERPOLATION", "CHAIN_FOLDER", "MESH_MARK", "BURIAL_KEY", "DTC_MAP_ALGEBRA", "BURIAL_RAMP",
    "CAMPAIGN_KIND", "MOVED",
    # reading
    "spot_type", "provenance", "document_of", "region_of", "spot_heights", "points_of", "interpolation_of",
    "interpolations", "evidence_anchor", "epoch_paleosurface", "dtc_card", "combiner_of", "unit_of", "dem_of",
    "burial_map_of", "burial_maps", "campaigns", "core_anomalies", "stable_key",
    # writing (the grammar the plugin calls)
    "declare_interpolation", "update_interpolation", "set_result", "declare_output", "attach_mesh",
    "declare_burial_map", "set_burial_map", "core_stratigraphy", "write_campaigns", "migrate_provisional",
    # rules, validation
    "render_rules", "evidence_weight", "burial_ramp", "check",
]
