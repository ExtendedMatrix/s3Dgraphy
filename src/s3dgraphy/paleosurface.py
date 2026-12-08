"""The palaeosurface of an epoch, the spot heights, the interpolation and the
gradient of evidence — MICRO-PT9 (decisions of E.D., 7 Dec 2026, evening).

THE GRAMMAR DOES NOT CHANGE. A palaeosurface is PSEUDO-STRATIGRAPHY and uses
the families that exist: seen in a section = US; from spot heights, cores,
geophysics (always a document) = USD; carried on by interpolation = USV/s.
It is «the surface of a US or of a series of US, or what is left of them
after a cut of the original US»: the interface of a layer (it belongs to the
US) or a negative US (a cut, an erosion). No new node, no new RM, no unit of
interface. The TRAY (vassoio) is the district of 2017 and is not this.

* :func:`epoch_paleosurface` — DERIVED, never written: for an epoch, the top
  surfaces of the units IN VIEW in it (alive in the epoch's interval, not
  declared obliterated — the rule of 22 Nov, :mod:`s3dgraphy.obliteration`
  — and not covered by a unit alive in the same interval), plus the surfaces
  of the negative units alive in it (where a cut took the layer away). Every
  portion inherits the family of its unit (stratigraphic · documentary ·
  reconstructive, :func:`s3dgraphy.functional_units.evidence_of_unit`).
* A SPOT HEIGHT is an ExtractorNode that reads a document (a core, a
  sounding, an excavation height, a geophysical reading) and supports a USD,
  through the grammar that exists: USD → has_property → PropertyNode
  ``elevation_max_absolute`` / ``elevation_min_absolute`` (the HEIGHTS: qualia
  that exist) → has_data_provenance → ExtractorNode. WHERE it is, is where the
  position of every extractor is (E.D. 8 Dec 2026: «un estrattore su un
  modello 3D ha una posizione già adesso»): its REGION — extracted_from →
  AnnotationRegion (``geometry_kind`` point, ``crs`` ``EPSG:<n>``, coords
  ``[[E, N, H]]`` in the coordinates of the WORLD, node datamodel 1.6.64) →
  is_on_resource → the document of the sounding. The extractor keeps only the
  VALUES it read, ``data.spot_height`` (the PQ codes, the category, the depths
  when the table gave depths: declared on ExtractorNode, 1.6.64); the collar
  of the borehole is a measure of the document, ``data.collar_elevation``
  (declared on DocumentNode, 1.6.64). MICRO-PT12.
* An INTERPOLATION is a CombinerNode that ``combines`` the extractors it
  ADMITS and produces, through a PropertyNode of the quale ``palaeosurface``
  (em_qualia_types 1.6.24; ``surface`` in MICRO-PT9, migrated), the USV/s of
  the continuation of the layer. Its method, parameters, filter,
  cross-validation and checks are ``CombinerNode.data.interpolation``
  (declared, 1.6.64). An extractor EXCLUDED by the filter stays in the graph
  and in the drawing but is not cited.
* The surface itself is DERIVED from the combiner (:func:`surface_of`): the
  same method on the same cited points gives the same grid — nothing heavy is
  written in the graph. The chain that leaves EMStudio (E.D. 8 Dec 2026: «un
  DEM da cui estraevo curve con cui creavo la mesh») is made of FILES, each a
  resource with its DTC: the RASTER DEM (:func:`export_dem`, a GeoTIFF, an
  OUTPUT RESOURCE of the combiner — has_linked_resource — not a RM), its
  CONTOUR LINES (:func:`palaeo_contours`, a layer derived from the raster, as
  for the landscape's surface) and the MESH of the surface
  (:func:`surface_mesh`, the proxy of the USV/s). A surface computed
  elsewhere (GRASS ``v.surf.rst``) is imported as the raster of a combiner
  DECLARED external (:func:`import_surface`), and the same chain follows.
* THE GRADIENT OF EVIDENCE is a RENDER MODE, not a datum
  (``em_visual_rules.render_modes.evidence_gradient``, 1.6.55):
  :func:`evidence_weight`. «Un conto è la grammatica, un conto è la capacità
  di esprimere qualcosa» (E.D.).

The interpolation needs numpy (``pip install s3dgraphy[geo]``); everything
else is pure Python.
"""
from __future__ import annotations

import csv
import math
import os
import random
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

#: the categories of the Metro C tables (Amba Aradam, 2011), confirmed by E.D.
#: on 8 Dec 2026: the LABEL written on import and the EPOCH proposed in the
#: dialog (``epoch_words`` matched against the names of the graph's epochs; the
#: person confirms). An acronym not here is kept as it is.
KNOWN_CATEGORIES: Dict[str, Dict[str, Any]] = {
    "MOD": {"label": {"en": "modern", "it": "moderno"}, "epoch_words": ("modern", "moderno", "moderna")},
    "AL_M": {"label": {"en": "medieval alluvial", "it": "alluvionale medievale"},
             "epoch_words": ("medieval", "medievale", "medioevo")},
    "AL_A": {"label": {"en": "ancient alluvial", "it": "alluvionale antico"},
             "epoch_words": ("ancient", "antico", "antica", "roman", "romano", "romana")},
    "TA": {"label": {"en": "late antique", "it": "tardoantico"},
           "epoch_words": ("late antique", "late antiquity", "tardoantico", "tardoantica", "tardo antico")},
    "ATT": {"label": {"en": "present ground (collar)", "it": "piano attuale (boccaforo)"},
            "epoch_words": ("present", "attuale", "contemporary", "contemporaneo", "contemporanea",
                            "modern", "moderno", "moderna"), "present": True},
    "GEO": {"label": {"en": "geological (not anthropic)", "it": "geologico (non antropico)"}, "natural": True,
            "epoch_words": ("not anthropic", "non antropico", "non antropica", "natural", "naturale",
                            "geologic", "geologico")},
    "ST_I": {"label": {"en": "imperial structures", "it": "strutture imperiali"},
             "epoch_words": ("imperial", "imperiale", "ancient", "antico", "antica", "roman", "romano", "romana")},
    "S_A1": {"label": {"en": "ancient structures, phase 1", "it": "strutture antiche, fase 1"},
             "epoch_words": ("imperial", "imperiale", "ancient", "antico", "antica", "roman", "romano", "romana")},
    "S_A2": {"label": {"en": "ancient structures, phase 2", "it": "strutture antiche, fase 2"},
             "epoch_words": ("imperial", "imperiale", "ancient", "antico", "antica", "roman", "romano", "romana")},
    "S_A5": {"label": {"en": "ancient structures, phase 5", "it": "strutture antiche, fase 5"},
             "epoch_words": ("imperial", "imperiale", "ancient", "antico", "antica", "roman", "romano", "romana")},
    "S_MD1": {"label": {"en": "medieval structures, phase 1", "it": "strutture medievali, fase 1"},
              "epoch_words": ("medieval", "medievale", "medioevo")},
}
KNOWN_CATEGORIES_SOURCE = "E.D., 8 Dec 2026 (Metro C, Amba Aradam, 2011 tables)"

EULER = 0.5772156649015329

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
#: the codes admitted by default: only PQ1 gives a number directly usable for
#: the buried interfaces (Demetrescu & Fontana 2011, p. 214)
DEFAULT_ADMITTED = ("PQ1",)

METHODS = ("rst", "idw")
#: the default tension of the RST: 1800, the value E.D. used in 2011 with
#: v.surf.rst on Amba Aradam (E.D. 8 Dec 2026), normalised AS GRASS DOES
#: (:data:`DEFAULT_NORMALIZATION`). MICRO-PT9 had 200 in the «scale» form.
DEFAULT_TENSION = 1800.0
#: HOW the tension becomes a length (MICRO-PT12, checked on GRASS's source,
#: vector/v.surf.rst/main.c and lib/rst/interp_float):
#:   ``grass`` — v.surf.rst's default: the coordinates are divided by
#:   dnorm = sqrt(Δx · Δy · npmin / N) (the data's box, npmin 300, N points)
#:   and the tension is used as it is, so it acts as φ = tension / dnorm per
#:   metre;
#:   ``scale`` — v.surf.rst ``-t`` («scale dependent tension»: tension ·
#:   dnorm / 1000 on the normalised data, dnorm cancels): φ = tension / 1000
#:   per metre. What MICRO-PT9 wrote: a combiner with no ``normalization``
#:   is read as ``scale``, so its surface does not move.
NORMALIZATIONS = ("grass", "scale")
DEFAULT_NORMALIZATION = "grass"
#: v.surf.rst's npmin default (the points of a segment), part of dnorm
GRASS_NPMIN = 300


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
    return {"out": out, "in": inn}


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
    """{quale: value} of the height PropertyNodes whose provenance is the
    extractor (elevation_max/min_absolute), and the units that carry them."""
    out: Dict[str, Any] = {"units": []}
    for pid in ix["in"].get((extractor_id, "has_data_provenance"), []):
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
    """Every extractor that is a spot height: it reads the values
    ``data.spot_height`` (codes, category) and has a REGION of kind point —
    ``{extractor, name, document, document_name, units, region, position,
    crs, z, z_max, z_min, type_max, type_min, relation, group, known, code,
    category, label, collar}``. ``z_max`` / ``z_min`` are the qualia
    elevation_max/min_absolute it is the provenance of; ``z`` is the height
    the point gives to its interface (the top: ``z_max``, else ``z_min``);
    ``position`` [E, N] and ``crs`` are its region's."""
    ix = _index(graph)
    out = []
    for n in graph.nodes:
        if _type_of(n) != "extractor":
            continue
        sp = _data(n).get(SPOT_KEY)
        if not isinstance(sp, dict):
            continue
        reg = region_of(graph, n.node_id, index=ix)
        coords = list(getattr(reg, "coords", None) or _data(reg).get("coords") or []) if reg is not None else []
        if not coords or len(coords[0]) < 2:
            continue
        doc = document_of(graph, n.node_id, index=ix)
        dn = _node(graph, doc) if doc else None
        hs = _heights(graph, n.node_id, ix)
        zmax, zmin = hs.get("elevation_max_absolute"), hs.get("elevation_min_absolute")
        z = zmax if zmax is not None else zmin
        t = spot_type(sp.get("type_max") if zmax is not None else sp.get("type_min"))
        out.append({"extractor": n.node_id, "name": getattr(n, "name", None), "document": doc,
                    "document_name": getattr(dn, "name", None) if dn else None,
                    "units": sorted(set(hs["units"])), "region": reg.node_id,
                    "position": [float(coords[0][0]), float(coords[0][1])],
                    "crs": getattr(reg, "crs", None) or _data(reg).get("crs"),
                    "z": None if z is None else float(z),
                    "z_max": zmax, "z_min": zmin, "type_max": sp.get("type_max"), "type_min": sp.get("type_min"),
                    "relation": t["relation"], "group": t["group"], "known": t["known"], "code": t["code"],
                    "category": sp.get("category"), "label": sp.get("label"),
                    "present": bool(sp.get("present")),
                    # MICRO-PT16: a category the MAPPING declares natural (the
                    # generic import, importer/spot_heights.py) — read, not computed
                    "natural": bool(sp.get("natural")),
                    "collar": _data(dn).get(COLLAR_KEY) if dn else None})
    out.sort(key=lambda s: (str(s.get("category")), str(s.get("name"))))
    return out


def interpolation_of(graph: Any, combiner_id: str) -> Optional[Dict[str, Any]]:
    """The interpolation a combiner declares, with what it cites and what it
    produces: ``{combiner, name, cited, units, **data.interpolation}``."""
    c = _node(graph, combiner_id)
    if c is None or _type_of(c) != "combiner":
        return None
    d = _data(c).get(INTERP_KEY)
    if not isinstance(d, dict):
        return None
    units = []
    for pid in _in(graph, combiner_id, "has_data_provenance"):
        units.extend(_in(graph, pid, "has_property"))
    return {"combiner": combiner_id, "name": getattr(c, "name", None),
            "cited": _out(graph, combiner_id, "combines"), "units": sorted(set(units)), **d}


def interpolations(graph: Any) -> List[Dict[str, Any]]:
    """Every combiner that declares an interpolation."""
    out = []
    for n in graph.nodes:
        if _type_of(n) == "combiner" and isinstance(_data(n).get(INTERP_KEY), dict):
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


# ── numbers: the interpolation ───────────────────────────────────────────────

def _np():
    try:
        import numpy as np  # noqa: PLC0415
    except ImportError as exc:  # pragma: no cover - the venv has numpy
        raise RuntimeError("the interpolation needs numpy: pip install 's3dgraphy[geo]'") from exc
    return np


def _e1(x):
    """The exponential integral E1 for x > 0 (numpy array): the series below
    1, the continued fraction above (Numerical Recipes, expint n = 1)."""
    np = _np()
    x = np.asarray(x, dtype=float)
    out = np.zeros_like(x)
    small = x <= 1.0
    if small.any():
        xs = x[small]
        s = np.zeros_like(xs)
        term = np.ones_like(xs)
        for k in range(1, 40):
            term = term * (-xs) / k
            s = s + term / k
        out[small] = -EULER - np.log(xs) - s
    big = (~small) & (x < 700)
    if big.any():
        xl = x[big]
        b = xl + 1.0
        c = np.full_like(xl, 1e300)
        d = 1.0 / b
        h = d.copy()
        for i in range(1, 80):
            a = -float(i * i)
            b = b + 2.0
            d = 1.0 / (a * d + b)
            c = b + a / c
            h = h * (c * d)
        out[big] = h * np.exp(-xl)
    return out


def rst_basis(r, phi: float):
    """The radial basis of the regularized spline with tension in 2D
    (Mitasova & Mitas 1993 — what GRASS ``v.surf.rst`` solves):
    R(r) = −[E1(ρ) + ln ρ + C_E], ρ = (φ r / 2)², R(0) = 0."""
    np = _np()
    r = np.asarray(r, dtype=float)
    rho = (phi * r / 2.0) ** 2
    out = np.zeros_like(rho)
    pos = rho > 1e-300
    out[pos] = -(_e1(rho[pos]) + np.log(rho[pos]) + EULER)
    return out


def dnorm(points: Sequence[Sequence[float]], npmin: int = GRASS_NPMIN) -> float:
    """v.surf.rst's normalisation length: sqrt(Δx · Δy · npmin / N) on the
    points' box (main.c: ``dnorm = sqrt((deltx * delty * KMIN) / NPOINT)``,
    KMIN = npmin). A box with no area (points on a line) falls back on the
    larger side squared."""
    xs = [float(p[0]) for p in points]
    ys = [float(p[1]) for p in points]
    dx, dy = (max(xs) - min(xs)) if xs else 0.0, (max(ys) - min(ys)) if ys else 0.0
    area = dx * dy if dx > 0 and dy > 0 else max(dx, dy, 1.0) ** 2
    return math.sqrt(area * float(npmin) / max(len(points), 1))


def _phi(tension: float, normalization: str = "scale", points: Optional[Sequence[Sequence[float]]] = None,
         npmin: int = GRASS_NPMIN) -> float:
    """φ, the tension per metre the basis uses (ρ = (φ r / 2)²):
    ``tension / dnorm`` (``grass``) or ``tension / 1000`` (``scale``, -t)."""
    t = max(float(tension), 1e-9)
    if normalization == "grass":
        if not points:
            raise ValueError("the grass normalisation needs the points (dnorm)")
        return t / dnorm(points, npmin)
    if normalization != "scale":
        raise ValueError(f"normalization {normalization!r}: one of {', '.join(NORMALIZATIONS)}")
    return t / 1000.0


def phi_of(params: Dict[str, Any], points: Sequence[Sequence[float]]) -> float:
    """The φ of a combiner's parameters on its points (``normalization``
    absent = ``scale``, the form MICRO-PT9 wrote)."""
    return _phi(params.get("tension", DEFAULT_TENSION), params.get("normalization") or "scale",
                _dedupe(points), int(params.get("npmin", GRASS_NPMIN)))


def _dedupe(points: Sequence[Sequence[float]], tol: float = 0.01) -> List[Tuple[float, float, float]]:
    """Points on the same spot (within ``tol`` m) become one, their mean."""
    cells: Dict[Tuple[int, int], List[Tuple[float, float, float]]] = {}
    for p in points:
        k = (round(p[0] / tol), round(p[1] / tol))
        cells.setdefault(k, []).append((float(p[0]), float(p[1]), float(p[2])))
    return [(sum(q[0] for q in v) / len(v), sum(q[1] for q in v) / len(v), sum(q[2] for q in v) / len(v))
            for v in cells.values()]


class _Model:
    """A fitted interpolator: ``predict(xs, ys)``."""

    def __init__(self, points: Sequence[Sequence[float]], method: str, params: Dict[str, Any]):
        np = _np()
        if method not in METHODS:
            raise ValueError(f"method {method!r}: one of {', '.join(METHODS)}")
        pts = _dedupe(points)
        if not pts:
            raise ValueError("no point to interpolate")
        self.method = method
        self.params = params
        self.P = np.array(pts, dtype=float)
        # a local origin: the numbers stay small (Gauss-Boaga is 2.3e6 m)
        self.o = self.P[:, :2].mean(axis=0)
        self.xy = self.P[:, :2] - self.o
        self.z = self.P[:, 2]
        if method == "rst":
            n = len(pts)
            # «_phi» fixed by the cross-validation: every fold keeps the φ of
            # the whole set (dnorm is the data's, not the fold's)
            phi = float(params["_phi"]) if params.get("_phi") else phi_of(params, pts)
            self.phi = phi
            if n == 1:
                self.lam = np.zeros(1)
                self.a0 = float(self.z[0])
                return
            d = np.sqrt(((self.xy[:, None, :] - self.xy[None, :, :]) ** 2).sum(-1))
            A = np.zeros((n + 1, n + 1))
            A[:n, :n] = rst_basis(d, phi) + np.eye(n) * float(params.get("smooth", 0.0))
            A[:n, n] = 1.0
            A[n, :n] = 1.0
            rhs = np.concatenate([self.z, [0.0]])
            try:
                sol = np.linalg.solve(A, rhs)
            except np.linalg.LinAlgError:
                sol = np.linalg.lstsq(A, rhs, rcond=None)[0]
            self.lam = sol[:n]
            self.a0 = float(sol[n])

    def predict(self, xs, ys, chunk: int = 4096):
        np = _np()
        X = np.column_stack([np.asarray(xs, dtype=float) - self.o[0], np.asarray(ys, dtype=float) - self.o[1]])
        out = np.empty(len(X))
        with np.errstate(all="ignore"):  # Accelerate's matmul warns on finite data (numpy 2.0, macOS)
            self._fill(out, X, chunk)
        return out

    def _fill(self, out, X, chunk):
        np = _np()
        for i in range(0, len(X), chunk):
            q = X[i:i + chunk]
            d = np.sqrt(((q[:, None, :] - self.xy[None, :, :]) ** 2).sum(-1))
            if self.method == "rst":
                out[i:i + chunk] = self.a0 + rst_basis(d, self.phi) @ self.lam
            else:
                p = float(self.params.get("power", 2.0))
                exact = d < 1e-9
                w = 1.0 / np.maximum(d, 1e-9) ** p
                v = (w @ self.z) / w.sum(axis=1)
                hit = exact.any(axis=1)
                if hit.any():
                    v[hit] = self.z[exact[hit].argmax(axis=1)]
                out[i:i + chunk] = v


def _point_in_ring(x: float, y: float, ring: Sequence[Sequence[float]]) -> bool:
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-300) + xi:
            inside = not inside
        j = i
    return inside


def _in_polygon(x: float, y: float, poly: Sequence[Sequence[Sequence[float]]]) -> bool:
    """``poly`` = [outer ring, holes…]."""
    if not poly or not _point_in_ring(x, y, poly[0]):
        return False
    return not any(_point_in_ring(x, y, h) for h in poly[1:])


def grid_spec(points: Sequence[Sequence[float]], *, cell: Optional[float] = None,
              pad: Optional[float] = None, bbox: Optional[Sequence[float]] = None,
              max_cells: int = 90000) -> Dict[str, Any]:
    """The grid the surface is computed on: the points' box (or ``bbox``)
    widened by ``pad`` (default: 5 % of the larger side, at least one cell),
    ``cell`` (default: the larger side / 150), coarsened until the grid has at
    most ``max_cells`` nodes."""
    if bbox is None:
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        bbox = (min(xs), min(ys), max(xs), max(ys))
    x0, y0, x1, y1 = [float(v) for v in bbox]
    side = max(x1 - x0, y1 - y0, 1.0)
    c = float(cell) if cell else side / 150.0
    p = float(pad) if pad is not None else max(side * 0.05, c)
    x0, y0, x1, y1 = x0 - p, y0 - p, x1 + p, y1 + p
    while True:
        nx = int(math.floor((x1 - x0) / c)) + 1
        ny = int(math.floor((y1 - y0) / c)) + 1
        if nx * ny <= max_cells:
            break
        c *= 1.25
    return {"origin": [x0, y0], "cell": c, "nx": nx, "ny": ny}


def interpolate(points: Sequence[Sequence[float]], *, method: str = "rst",
                params: Optional[Dict[str, Any]] = None, grid: Optional[Dict[str, Any]] = None,
                polygons: Optional[Sequence[Dict[str, Any]]] = None, crs: Optional[str] = None,
                **grid_kw: Any) -> Dict[str, Any]:
    """The surface through ``points`` ([[x, y, z]]) on a regular grid.

    ``method`` ``rst`` (regularized spline with tension, params ``tension``,
    ``smooth`` — smooth 0 = the surface PASSES on the points) or ``idw``
    (``power``). ``polygons`` ([{id, rings}]) splits the area: one model per
    polygon with only its points, nothing outside every polygon (the
    elevation models SEPARATED by polygon of Demetrescu & Fontana 2011).

    ``{origin, cell, nx, ny, z (row-major from the south-west, None outside),
    method, params, crs, n, polygons: [{id, n}], outside}``."""
    np = _np()
    params = dict(params or {})
    if method == "rst":
        params.setdefault("tension", DEFAULT_TENSION)
        params.setdefault("smooth", 0.0)
        params.setdefault("normalization", DEFAULT_NORMALIZATION)
    else:
        params.setdefault("power", 2.0)
    g = dict(grid) if grid else grid_spec(points, **grid_kw)
    nx, ny, c = int(g["nx"]), int(g["ny"]), float(g["cell"])
    gx = g["origin"][0] + np.arange(nx) * c
    gy = g["origin"][1] + np.arange(ny) * c
    XX, YY = np.meshgrid(gx, gy)
    xs, ys = XX.ravel(), YY.ravel()
    z = np.full(len(xs), np.nan)
    per_poly, outside = [], []
    if polygons:
        assigned = set()
        for poly in polygons:
            rings = poly.get("rings") or []
            mine = [p for i, p in enumerate(points) if _in_polygon(p[0], p[1], rings)]
            for i, p in enumerate(points):
                if _in_polygon(p[0], p[1], rings):
                    assigned.add(i)
            per_poly.append({"id": poly.get("id"), "n": len(mine)})
            if not mine:
                continue
            m = _Model(mine, method, params)
            inside = np.array([_in_polygon(x, y, rings) for x, y in zip(xs, ys)])
            if inside.any():
                z[inside] = m.predict(xs[inside], ys[inside])
        outside = [i for i in range(len(points)) if i not in assigned]
    else:
        m = _Model(points, method, params)
        z = m.predict(xs, ys)
    zl = [None if not math.isfinite(v) else round(float(v), 4) for v in z]
    # STABILITY: how far the surface goes beyond the heights it was given; more
    # than the data's own range = the system was ill-conditioned (a tension
    # too low with smoothing 0, two holes a metre apart with metres between)
    zs_ = [p[2] for p in points]
    lo, hi = min(zs_), max(zs_)
    gv = [v for v in zl if v is not None]
    over = max(0.0, (max(gv) - hi) if gv else 0.0, (lo - min(gv)) if gv else 0.0)
    return {"origin": [float(g["origin"][0]), float(g["origin"][1])], "cell": c, "nx": nx, "ny": ny, "z": zl,
            "method": method, "params": params, "crs": crs, "n": len(_dedupe(points)),
            "polygons": per_poly, "outside": outside, "overshoot_m": round(over, 3),
            "unstable": over > max(hi - lo, 1.0)}


def sample(grid: Dict[str, Any], x: float, y: float) -> Optional[float]:
    """The grid's height at (x, y), bilinear; None outside or on no data."""
    c = float(grid["cell"])
    fx = (x - grid["origin"][0]) / c
    fy = (y - grid["origin"][1]) / c
    nx, ny = int(grid["nx"]), int(grid["ny"])
    if fx < 0 or fy < 0 or fx > nx - 1 or fy > ny - 1:
        return None
    i0, j0 = min(int(fx), nx - 2) if nx > 1 else 0, min(int(fy), ny - 2) if ny > 1 else 0
    tx, ty = fx - i0, fy - j0
    z = grid["z"]

    def at(i, j):
        return z[j * nx + i] if 0 <= i < nx and 0 <= j < ny else None
    q = [at(i0, j0), at(i0 + 1, j0), at(i0, j0 + 1), at(i0 + 1, j0 + 1)]
    if any(v is None for v in q):
        near = at(int(round(fx)), int(round(fy)))
        return near
    return (q[0] * (1 - tx) * (1 - ty) + q[1] * tx * (1 - ty) + q[2] * (1 - tx) * ty + q[3] * tx * ty)


def cross_validate(points: Sequence[Sequence[float]], *, method: str = "rst",
                   params: Optional[Dict[str, Any]] = None, k: int = 5, seed: int = 1) -> Dict[str, Any]:
    """The CROSS-VALIDATION of Demetrescu & Fontana 2011 (p. 215): interpolate
    a subset chosen at random and verify that the points left out are coherent
    with it. ``k`` folds (every point left out once), the order shuffled with
    ``seed`` — the same answer every time. ``{k, n, rmse, mae, max_abs, bias,
    residuals: [{i, x, y, z, predicted, residual}]}``; residual = predicted −
    measured."""
    pts = _dedupe(points)
    n = len(pts)
    if n < 3:
        return {"k": 0, "n": n, "rmse": None, "mae": None, "max_abs": None, "bias": None, "residuals": []}
    k = max(2, min(int(k), n))
    params = dict(params or {})
    if method == "rst":
        params.setdefault("tension", DEFAULT_TENSION)
        params.setdefault("smooth", 0.0)
        params.setdefault("normalization", DEFAULT_NORMALIZATION)
        params["_phi"] = phi_of(params, pts)
    order = list(range(n))
    random.Random(seed).shuffle(order)
    res = []
    for f in range(k):
        test = order[f::k]
        train = [pts[i] for i in order if i not in set(test)]
        m = _Model(train, method, params)
        pred = m.predict([pts[i][0] for i in test], [pts[i][1] for i in test])
        for i, pv in zip(test, pred):
            res.append({"i": i, "x": pts[i][0], "y": pts[i][1], "z": pts[i][2],
                        "predicted": round(float(pv), 4), "residual": round(float(pv) - pts[i][2], 4)})
    rs = [r["residual"] for r in res]
    return {"k": k, "n": n, "seed": seed,
            "rmse": round(math.sqrt(sum(r * r for r in rs) / len(rs)), 4),
            "mae": round(sum(abs(r) for r in rs) / len(rs), 4),
            "max_abs": round(max(abs(r) for r in rs), 4),
            "bias": round(sum(rs) / len(rs), 4), "residuals": sorted(res, key=lambda r: r["i"])}


#: WHERE A PARAMETER OF A COMPUTATION COMES FROM (MICRO-PT13, E.D. 8 Dec 2026:
#: «la tensione, onestamente incerta»): ``declared`` (the person said it, and
#: it is documented), ``remembered`` (the person remembers it, nothing
#: documents it: «ricordata, non documentata», with the values remembered),
#: ``calibrated`` (computed here by minimising a metric against a reference),
#: ``default`` (nobody said it: the tool's default). Kept in
#: ``CombinerNode.data.interpolation.params_origin`` (node datamodel 1.6.65).
PARAM_ORIGINS = ("declared", "remembered", "calibrated", "default")
#: the tensions tried by :func:`calibrate_tension` before the refinement
CALIBRATION_TENSIONS = (100.0, 150.0, 200.0, 250.0, 300.0, 400.0, 500.0, 700.0, 900.0, 1000.0,
                        1200.0, 1500.0, 1800.0, 2500.0, 4000.0)


def _errors(d) -> Dict[str, Any]:
    np = _np()
    d = d[np.isfinite(d)]
    if not len(d):
        return {"n": 0, "rmse": None, "mae": None, "bias": None, "p50": None, "p95": None, "max": None}
    a = np.sort(np.abs(d))
    return {"n": int(len(d)), "rmse": round(float(np.sqrt((d * d).mean())), 4), "mae": round(float(a.mean()), 4),
            "bias": round(float(d.mean()), 4), "p50": round(float(a[len(a) // 2]), 4),
            "p95": round(float(a[min(len(a) - 1, int(0.95 * len(a)))]), 4), "max": round(float(a[-1]), 4)}


def calibrate_tension(points: Sequence[Sequence[float]], reference: Sequence[Sequence[float]], *,
                      tensions: Optional[Sequence[float]] = None, normalization: str = DEFAULT_NORMALIZATION,
                      npmin: int = GRASS_NPMIN, smooth: float = 0.0, refine: bool = True, tol: float = 1.0,
                      metric: str = "rmse", reference_name: Optional[str] = None) -> Dict[str, Any]:
    """THE TENSION CALIBRATED on a reference surface (MICRO-PT13): the RST
    through ``points`` with ``smooth`` (0 = the surface PASSES EXACTLY on the
    points, v.surf.rst ``smooth=0``; GRASS's default is 0.1) evaluated at the
    ``reference`` vertices [[x, y, z]] (the contours of 2011: E.D.'s product
    of v.surf.rst), for every tension in ``tensions``; the one that minimises
    ``metric`` (rmse · mae · p50) is refined by golden section to ``tol``.
    ``{metric, normalization, smooth, npmin, dnorm_m, reference: {n, name},
    curve: [{tension, phi_per_m, rmse, mae, bias, p50, p95, max, n,
    refine?}], best}`` — the curve sorted by tension (the ERROR/TENSION
    curve the DTC card draws)."""
    np = _np()
    pts = _dedupe(points)
    if len(pts) < 3:
        raise ValueError("at least 3 points are needed to calibrate")
    R = np.asarray([[float(q[0]), float(q[1]), float(q[2])] for q in reference], dtype=float)
    if not len(R):
        raise ValueError("no reference vertex")
    if metric not in ("rmse", "mae", "p50"):
        raise ValueError("metric: rmse · mae · p50")
    seen: Dict[float, Dict[str, Any]] = {}

    def score(t: float, refined: bool = False) -> Dict[str, Any]:
        t = round(float(t), 3)
        if t not in seen:
            m = _Model(pts, "rst", {"tension": t, "normalization": normalization, "npmin": npmin, "smooth": smooth})
            row = {"tension": t, "phi_per_m": round(float(m.phi), 6),
                   **_errors(m.predict(R[:, 0], R[:, 1]) - R[:, 2])}
            if refined:
                row["refine"] = True
            seen[t] = row
        return seen[t]

    def val(r):
        v = r.get(metric)
        return float("inf") if v is None else v
    grid = sorted({float(t) for t in (tensions or CALIBRATION_TENSIONS) if t > 0})
    for t in grid:
        score(t)
    best = min(seen.values(), key=val)
    if refine and len(grid) >= 2:
        i = grid.index(best["tension"]) if best["tension"] in grid else 0
        a, b = grid[max(0, i - 1)], grid[min(len(grid) - 1, i + 1)]
        g = (math.sqrt(5) - 1) / 2
        c, d = b - g * (b - a), a + g * (b - a)
        for _ in range(40):
            if b - a <= tol:
                break
            if val(score(c, True)) < val(score(d, True)):
                b, d = d, c
                c = b - g * (b - a)
            else:
                a, c = c, d
                d = a + g * (b - a)
        best = min(seen.values(), key=val)
    return {"metric": metric, "normalization": normalization, "smooth": smooth, "npmin": npmin,
            "dnorm_m": round(dnorm(pts, npmin), 3), "reference": {"n": int(len(R)), "name": reference_name},
            "curve": [seen[k] for k in sorted(seen)], "best": dict(best)}


def check_limits(grid: Dict[str, Any], spots: Iterable[Dict[str, Any]], *, tolerance: float = 0.05) -> List[Dict[str, Any]]:
    """The LIMITS verified after (Demetrescu & Fontana 2011): a PQ2 says the
    original interface was HIGHER (> its height), a PQ3 that it is LOWER (<):
    a surface that breaks the limit by more than ``tolerance`` m is «to verify
    with the sounding», with the gap in metres. ``[{extractor, name, code,
    relation, z, surface, gap, status}]`` — status ``ok`` · ``to_verify`` ·
    ``outside`` (no surface there)."""
    out = []
    for s in spots:
        if s.get("relation") not in ("lower_bound", "upper_bound") or s.get("z") is None:
            continue
        zs = sample(grid, s["position"][0], s["position"][1])
        row = {"extractor": s["extractor"], "name": s.get("name"), "code": s.get("code"),
               "relation": s["relation"], "z": s["z"], "surface": None if zs is None else round(zs, 3),
               "gap": None, "status": "outside"}
        if zs is not None:
            gap = (s["z"] - zs) if s["relation"] == "lower_bound" else (zs - s["z"])
            row["gap"] = round(gap, 3)
            row["status"] = "to_verify" if gap > tolerance else "ok"
        out.append(row)
    return out


def fill_map(top: Dict[str, Any], bottom: Dict[str, Any]) -> Dict[str, Any]:
    """The CARTA DEGLI INTERRI (Demetrescu & Fontana 2011): the thickness
    between two palaeosurfaces, ``top − bottom``, on the grid of ``top``
    (``bottom`` sampled). A render mode (``render_modes.fill_map``), not a
    datum. ``{origin, cell, nx, ny, z, min, max}``."""
    nx, ny, c = int(top["nx"]), int(top["ny"]), float(top["cell"])
    z = []
    for j in range(ny):
        for i in range(nx):
            a = top["z"][j * nx + i]
            b = sample(bottom, top["origin"][0] + i * c, top["origin"][1] + j * c)
            z.append(None if a is None or b is None else round(a - b, 3))
    vals = [v for v in z if v is not None]
    return {"origin": list(top["origin"]), "cell": c, "nx": nx, "ny": ny, "z": z,
            "min": min(vals) if vals else None, "max": max(vals) if vals else None}


# ── rasters computed elsewhere ───────────────────────────────────────────────

def read_ascii_grid(path: str) -> Dict[str, Any]:
    """An ESRI ASCII grid (``.asc``, what GRASS ``r.out.ascii`` and QGIS
    write) as a grid of this module. A file with the header and no values (the
    ``surf_geo.asc`` of the Amba Aradam bench) is REFUSED, not read as flat."""
    head: Dict[str, float] = {}
    vals: List[str] = []
    with open(path, "r", encoding="ascii", errors="replace") as fh:
        for line in fh:
            parts = line.split()
            if not parts:
                continue
            key = parts[0].lower()
            if key in ("ncols", "nrows", "xllcorner", "yllcorner", "xllcenter", "yllcenter", "cellsize",
                       "nodata_value", "dx", "dy") and len(parts) == 2 and not vals:
                head[key] = float(parts[1])
            else:
                vals.extend(parts)
    nx, ny = int(head.get("ncols", 0)), int(head.get("nrows", 0))
    c = head.get("cellsize") or head.get("dx")
    if not nx or not ny or not c:
        raise ValueError(f"{os.path.basename(path)}: not an ESRI ASCII grid (ncols / nrows / cellsize missing)")
    if len(vals) < nx * ny:
        raise ValueError(f"{os.path.basename(path)}: the header announces {nx}×{ny} cells and the file holds "
                         f"{len(vals)} values — no surface to read")
    nodata = head.get("nodata_value")
    if "xllcenter" in head:
        x0, y0 = head["xllcenter"], head["yllcenter"]
    else:
        x0, y0 = head.get("xllcorner", 0.0) + c / 2, head.get("yllcorner", 0.0) + c / 2
    z: List[Optional[float]] = [None] * (nx * ny)
    for r in range(ny):  # the file runs from the NORTH row
        j = ny - 1 - r
        for i in range(nx):
            v = float(vals[r * nx + i])
            z[j * nx + i] = None if (nodata is not None and v == nodata) else v
    return {"origin": [x0, y0], "cell": float(c), "nx": nx, "ny": ny, "z": z}


def read_raster(path: str) -> Dict[str, Any]:
    """An ASCII grid or a GeoTIFF (:mod:`s3dgraphy.gis.geotiff`, no GDAL)."""
    low = path.lower()
    if low.endswith((".asc", ".txt")):
        return read_ascii_grid(path)
    from .gis import geotiff as GT  # noqa: PLC0415
    band = GT.read_band(path)
    rows, aff = band["rows"], band["info"]["affine"]  # PT12: the affine is in info (PT9 read only ASCII)
    ny, nx = len(rows), len(rows[0]) if rows else 0
    c = float(aff[1])
    x0 = float(aff[0]) + c / 2
    ytop = float(aff[3])
    dy = abs(float(aff[5]))
    y0 = ytop - dy * (ny - 1) - dy / 2
    nod = band.get("nodata")
    z: List[Optional[float]] = [None] * (nx * ny)
    for r in range(ny):
        j = ny - 1 - r
        for i in range(nx):
            v = rows[r][i]
            z[j * nx + i] = None if v is None or (nod is not None and v == nod) or not math.isfinite(v) else float(v)
    return {"origin": [x0, y0], "cell": c, "nx": nx, "ny": ny, "z": z}


def resample(grid: Dict[str, Any], *, max_cells: int = 90000) -> Dict[str, Any]:
    """A grid made coarser (every k-th node) until it has at most
    ``max_cells`` nodes: what the Space draws of a 0.4 m raster."""
    nx, ny = int(grid["nx"]), int(grid["ny"])
    k = 1
    while (nx // k + 1) * (ny // k + 1) > max_cells:
        k += 1
    if k == 1:
        return grid
    xs = list(range(0, nx, k))
    ys = list(range(0, ny, k))
    z = [grid["z"][j * nx + i] for j in ys for i in xs]
    return {**grid, "cell": float(grid["cell"]) * k, "nx": len(xs), "ny": len(ys), "z": z, "step": k}


# ── writing: the combiner and its USV/s, one step ────────────────────────────

def _stable(*parts: Any) -> str:
    import hashlib  # noqa: PLC0415
    return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:10]


def _points_of(graph: Any, extractor_ids: Iterable[str]) -> List[Dict[str, Any]]:
    by = {s["extractor"]: s for s in spot_heights(graph)}
    return [by[x] for x in extractor_ids if x in by]


def write_interpolation(graph: Any, extractor_ids: Sequence[str], *, method: str = "rst",
                        params: Optional[Dict[str, Any]] = None, admitted: Optional[Sequence[str]] = None,
                        category: Optional[str] = None, epoch: Optional[str] = None,
                        name: Optional[str] = None, polygons: Optional[Sequence[Dict[str, Any]]] = None,
                        polygons_source: Optional[str] = None, crs: Optional[str] = None,
                        cell: Optional[float] = None, k: int = 5, seed: int = 1,
                        author: Optional[str] = None, act_start: Optional[str] = None,
                        params_origin: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """«Interpolate the spot heights…»: a CombinerNode that ``combines`` the
    ADMITTED extractors and a USV/s (the continuation of the layer) whose
    PropertyNode ``surface`` has the combiner as its provenance; in the same
    step the cross-validation and the check of the limits go into the
    combiner's paradata (``data.interpolation``).

    ``extractor_ids`` the candidates (a category, say); ``admitted`` the PQ
    codes let in (default :data:`DEFAULT_ADMITTED`); the others are EXCLUDED —
    named in the filter, not cited, still in the graph. ``{combiner_id,
    unit_id, property_id, cited, excluded, cross_validation, checks}``."""
    from .nodes.combiner_node import CombinerNode  # noqa: PLC0415
    from .nodes.property_node import PropertyNode  # noqa: PLC0415
    from .nodes.stratigraphic_node import StructuralVirtualStratigraphicUnit  # noqa: PLC0415
    if method not in METHODS:
        raise ValueError(f"method {method!r}: one of {', '.join(METHODS)}")
    if epoch is not None and _node(graph, epoch) is None:
        raise KeyError(f"no epoch {epoch!r} in this graph")
    adm = {spot_type(a)["code"] or str(a) for a in (admitted if admitted is not None else DEFAULT_ADMITTED)}
    spots = _points_of(graph, extractor_ids)
    if not spots:
        raise ValueError("none of these extractors carries a spot height")
    cited = [s for s in spots if s["code"] in adm and s["z"] is not None]
    excluded = [s for s in spots if s not in cited]
    if len(cited) < 3:
        raise ValueError(f"{len(cited)} spot heights admitted: at least 3 are needed to interpolate")
    given = set((params or {}).keys())
    params = dict(params or {})
    if method == "rst":
        params.setdefault("tension", DEFAULT_TENSION)
        params.setdefault("smooth", 0.0)
        params.setdefault("normalization", DEFAULT_NORMALIZATION)
    else:
        params.setdefault("power", 2.0)
    # WHERE EACH PARAMETER COMES FROM (MICRO-PT13): said by the caller =
    # declared, filled here = default, unless params_origin says otherwise
    origins = {k2: {"origin": "declared" if k2 in given else "default"} for k2 in params if not k2.startswith("_")}
    for k2, o in (params_origin or {}).items():
        if not isinstance(o, dict) or o.get("origin") not in PARAM_ORIGINS:
            raise ValueError(f"params_origin[{k2!r}]: an origin among {', '.join(PARAM_ORIGINS)}")
        origins[k2] = dict(o)
    pts = [[s["position"][0], s["position"][1], s["z"]] for s in cited]
    crs = crs or next((s["crs"] for s in cited if s.get("crs")), None)
    g = grid_spec(pts, cell=cell)
    surf = interpolate(pts, method=method, params=params, grid=g, polygons=polygons, crs=crs)
    cv = cross_validate(pts, method=method, params=params, k=k, seed=seed)
    checks = check_limits(surf, excluded)
    cat = category or next((s.get("category") for s in cited if s.get("category")), None)
    key = _stable(cat, epoch, method, sorted(s["extractor"] for s in cited), sorted(params.items()))
    cid, uid, pid = f"comb.surf.{key}", f"usvs.surf.{key}", f"prop.surf.{key}"
    label = name or f"Paleosuperficie {cat or ''}".strip()
    codes_seen = sorted({s["code"] or "—" for s in spots})
    data = {INTERP_KEY: {
        "category": cat, "method": method,
        "tool": ("s3dgraphy RST (regularized spline with tension, Mitasova & Mitas 1993; the tension "
                 + ("normalised as GRASS v.surf.rst: φ = tension / dnorm)" if params.get("normalization") == "grass"
                    else "normalised as v.surf.rst -t: φ = tension / 1000)"))
                if method == "rst" else "s3dgraphy IDW (inverse distance weighting)",
        "params": params, "params_origin": origins, "crs": crs,
        "software": [{"name": "s3dgraphy", "version": _version()}],
        "phi_per_m": round(phi_of(params, pts), 6) if method == "rst" else None,
        "filter": {"admitted": sorted(adm), "excluded": sorted(c for c in codes_seen if c not in adm),
                   "excluded_extractors": [s["extractor"] for s in excluded],
                   "vocabulary": {"scheme": SPOT_TYPES_SCHEME, "version": SPOT_TYPES_VERSION}},
        "grid": {k2: surf[k2] for k2 in ("origin", "cell", "nx", "ny")},
        "polygons": [{"id": p.get("id"), "n": q["n"]} for p, q in zip(polygons or [], surf["polygons"])] or None,
        "polygons_source": polygons_source,
        "cross_validation": {k2: cv[k2] for k2 in ("k", "n", "seed", "rmse", "mae", "max_abs", "bias")},
        "checks": checks, "result": {"kind": "derived"},
        "overshoot_m": surf["overshoot_m"], "unstable": surf["unstable"],
    }}
    if author:
        data["author"] = author
    if act_start:
        data["act_start"] = act_start
    comb = _node(graph, cid)
    if comb is None:
        comb = CombinerNode(cid, f"Interpolazione {cat or ''} ({method})".strip(),
                            description="Spot heights interpolated into the surface of the layer (MICRO-PT9, PT12)", data=data)
        graph.add_node(comb)
    else:
        comb.data.update(data)
    for s in cited:
        eid = f"{cid}__combines__{s['extractor']}"
        if graph.find_edge_by_id(eid) is None:
            graph.add_edge(eid, cid, s["extractor"], "combines")
    if _node(graph, uid) is None:
        graph.add_node(StructuralVirtualStratigraphicUnit(uid, label,
                       description=f"The {cat or ''} surface carried on between the spot heights (interpolation)".replace("  ", " ")))
    if _node(graph, pid) is None:
        graph.add_node(PropertyNode(pid, SURFACE_PROPERTY, description="", value=f"interpolated ({method})",
                                    property_type=SURFACE_PROPERTY,
                                    data={"property_type": SURFACE_PROPERTY, "value": f"interpolated ({method})"}))
    for eid, a, b, t in ((f"{uid}__has_property__{pid}", uid, pid, "has_property"),
                         (f"{pid}__has_data_provenance__{cid}", pid, cid, "has_data_provenance")):
        if graph.find_edge_by_id(eid) is None:
            graph.add_edge(eid, a, b, t)
    if epoch:
        eid = f"{uid}__has_first_epoch__{epoch}"
        if graph.find_edge_by_id(eid) is None:
            graph.add_edge(eid, uid, epoch, "has_first_epoch")
    return {"combiner_id": cid, "unit_id": uid, "property_id": pid,
            "cited": [s["extractor"] for s in cited], "excluded": [s["extractor"] for s in excluded],
            "cross_validation": cv, "checks": checks, "grid": data[INTERP_KEY]["grid"],
            "overshoot_m": surf["overshoot_m"], "unstable": surf["unstable"]}


def _version() -> str:
    from . import __version__ as _v  # noqa: PLC0415
    return str(_v)


def calibrate_combiner(graph: Any, combiner_id: str, reference: Sequence[Sequence[float]], *,
                       reference_name: str, tensions: Optional[Sequence[float]] = None,
                       remembered: Optional[Sequence[float]] = None, remembered_note: Optional[str] = None,
                       metric: str = "rmse", tol: float = 1.0, k: int = 5, seed: int = 1) -> Dict[str, Any]:
    """MICRO-PT13 (a): the tension of an interpolation CALIBRATED on a
    reference — the RST with smoothing 0 (exact on the cited points),
    :func:`calibrate_tension` — and written IN PLACE on the combiner: the
    tension becomes the best one (``params_origin.tension`` = calibrated, with
    the error/tension curve, the metric and the reference), the values a
    person REMEMBERS stay beside it (``remembered``: «ricordata, non
    documentata»), φ, the cross-validation and the check of the limits are
    computed again. The combiner's id does not change (its identity is the
    act, not the number). ``{tension, phi_per_m, calibration, cross_validation}``."""
    cid = _combiner_of(graph, combiner_id)
    it = interpolation_of(graph, cid) if cid else None
    if not it or it.get("method") != "rst":
        raise ValueError(f"{combiner_id!r}: no RST interpolation computed here to calibrate")
    spots = _points_of(graph, it["cited"])
    pts = [[s["position"][0], s["position"][1], s["z"]] for s in spots if s["z"] is not None]
    params = dict(it.get("params") or {})
    norm = params.get("normalization") or "scale"
    cal = calibrate_tension(pts, reference, tensions=tensions, normalization=norm,
                            npmin=int(params.get("npmin", GRASS_NPMIN)), smooth=0.0, metric=metric, tol=tol,
                            reference_name=reference_name)
    params["tension"] = cal["best"]["tension"]
    params["smooth"] = 0.0
    origin: Dict[str, Any] = {"origin": "calibrated",
                              "calibration": {k2: cal[k2] for k2 in ("metric", "normalization", "smooth", "npmin",
                                                                      "dnorm_m", "reference", "curve", "best")}}
    if remembered:
        origin["remembered"] = {"values": [float(v) for v in remembered],
                                "note": remembered_note or "remembered, not documented"}
    data = _node(graph, cid).data[INTERP_KEY]
    data["params"] = params
    po = dict(data.get("params_origin") or {})
    po["tension"] = origin
    po["smooth"] = {"origin": "declared", "note": "0: the surface passes exactly on the points (v.surf.rst smooth=0)"}
    data["params_origin"] = po
    data["phi_per_m"] = round(phi_of(params, pts), 6)
    cv = cross_validate(pts, method="rst", params=params, k=k, seed=seed)
    data["cross_validation"] = {k2: cv[k2] for k2 in ("k", "n", "seed", "rmse", "mae", "max_abs", "bias")}
    surf = interpolate(pts, method="rst", params=params, grid=data.get("grid"), crs=data.get("crs"))
    excluded = _points_of(graph, (data.get("filter") or {}).get("excluded_extractors") or [])
    data["checks"] = check_limits(surf, excluded)
    data["overshoot_m"], data["unstable"] = surf["overshoot_m"], surf["unstable"]
    data["validation"] = [{"metric": f"{metric} on the reference", "reference": reference_name,
                           "value": cal["best"].get(metric), "n": cal["best"].get("n")},
                          {"metric": "cross-validation rmse", "reference": f"{cv['k']} folds, seed {cv['seed']}",
                           "value": cv["rmse"], "n": cv["n"]}]
    data["software"] = [{"name": "s3dgraphy", "version": _version()}]
    return {"tension": params["tension"], "phi_per_m": data["phi_per_m"], "calibration": cal,
            "cross_validation": data["cross_validation"]}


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
    d = _data(node)
    if isinstance(d.get(BURIAL_KEY), dict):
        b = d[BURIAL_KEY]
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


def import_surface(graph: Any, raster_path: str, *, extractor_ids: Sequence[str] = (),
                   tool: str = "v.surf.rst (GRASS)", params: Optional[Dict[str, Any]] = None,
                   admitted: Optional[Sequence[str]] = None, category: Optional[str] = None,
                   epoch: Optional[str] = None, name: Optional[str] = None, crs: Optional[str] = None,
                   base_dir: Optional[str] = None) -> Dict[str, Any]:
    """The way (a): a surface computed OUTSIDE (GRASS, QGIS) brought in as the
    result of a combiner DECLARED external, with its tool, parameters and
    filter: the raster is read (refused when empty), its path kept relative to
    ``base_dir`` (the em.json's folder) in ``data.interpolation.result``; a
    GeoTIFF is also registered as the combiner's OUTPUT RESOURCE (a
    ``gis_layer`` DEM, has_linked_resource — no RM), as :func:`export_dem`
    does for a surface computed here, so the same chain follows (contours,
    mesh). The admitted extractors are cited and the limits checked on it."""
    grid = read_raster(raster_path)
    rel = os.path.relpath(raster_path, base_dir) if base_dir else raster_path
    spots = _points_of(graph, extractor_ids)
    adm = {spot_type(a)["code"] or str(a) for a in (admitted if admitted is not None else DEFAULT_ADMITTED)}
    cited = [s for s in spots if s["code"] in adm]
    excluded = [s for s in spots if s not in cited]
    from .nodes.combiner_node import CombinerNode  # noqa: PLC0415
    from .nodes.property_node import PropertyNode  # noqa: PLC0415
    from .nodes.stratigraphic_node import StructuralVirtualStratigraphicUnit  # noqa: PLC0415
    key = _stable("raster", rel, category, epoch)
    cid, uid, pid = f"comb.surf.{key}", f"usvs.surf.{key}", f"prop.surf.{key}"
    misfit = []
    for s in cited:
        zs = sample(grid, s["position"][0], s["position"][1])
        if zs is not None and s["z"] is not None:
            misfit.append(zs - s["z"])
    crs = crs or next((s["crs"] for s in cited if s.get("crs")), None)
    data = {INTERP_KEY: {
        "category": category, "method": "external", "external": True, "tool": tool,
        "params": dict(params or {}), "crs": crs,
        "filter": {"admitted": sorted(adm), "excluded_extractors": [s["extractor"] for s in excluded],
                   "vocabulary": {"scheme": SPOT_TYPES_SCHEME, "version": SPOT_TYPES_VERSION}},
        "grid": {k2: grid[k2] for k2 in ("origin", "cell", "nx", "ny")},
        "result": {"kind": "raster", "path": rel},
        "fit_on_cited": None if not misfit else {
            "n": len(misfit), "rmse": round(math.sqrt(sum(m * m for m in misfit) / len(misfit)), 4),
            "max_abs": round(max(abs(m) for m in misfit), 4)},
        "checks": check_limits(grid, excluded),
    }}
    graph.add_node(CombinerNode(cid, name or f"Superficie {category or ''} importata".strip(),
                                description=f"A surface computed with {tool}, imported (MICRO-PT9, PT12)", data=data))
    for s in cited:
        graph.add_edge(f"{cid}__combines__{s['extractor']}", cid, s["extractor"], "combines")
    graph.add_node(StructuralVirtualStratigraphicUnit(uid, name or f"Paleosuperficie {category or ''}".strip()))
    graph.add_node(PropertyNode(pid, SURFACE_PROPERTY, value=f"imported ({tool})", property_type=SURFACE_PROPERTY,
                                data={"property_type": SURFACE_PROPERTY, "value": f"imported ({tool})"}))
    graph.add_edge(f"{uid}__has_property__{pid}", uid, pid, "has_property")
    graph.add_edge(f"{pid}__has_data_provenance__{cid}", pid, cid, "has_data_provenance")
    if epoch:
        graph.add_edge(f"{uid}__has_first_epoch__{epoch}", uid, epoch, "has_first_epoch")
    dem = None
    if raster_path.lower().endswith((".tif", ".tiff")):
        from .gis.layer import add_gis_layer  # noqa: PLC0415
        got = add_gis_layer(graph, raster_path, url=rel, crs=crs, attach_to=cid,
                            name=f"DEM · {name or category or ''}".strip(" ·"))
        dem = got["resource_id"]
        _mark_dem(graph, dem)
        data[INTERP_KEY]["result"]["dem"] = dem
    return {"combiner_id": cid, "unit_id": uid, "property_id": pid, "cited": [s["extractor"] for s in cited],
            "fit_on_cited": data[INTERP_KEY]["fit_on_cited"], "checks": data[INTERP_KEY]["checks"],
            "grid": data[INTERP_KEY]["grid"], "dem": dem}


_SURF_CACHE: Dict[str, Dict[str, Any]] = {}


def surface_of(graph: Any, node_id: str, *, base_dir: Optional[str] = None,
               max_cells: int = 90000) -> Optional[Dict[str, Any]]:
    """The surface of a USV/s (or of its combiner), DERIVED: the combiner's
    method on the points it cites, or the raster it declares. Cached on the
    signature (method, params, points, grid). None when the node has no
    interpolation."""
    node = _node(graph, node_id)
    if node is None:
        return None
    cid = node_id if _type_of(node) == "combiner" else next(
        (c["node"] for c in provenance(graph, node_id) if c["kind"] == "combiner"), None)
    it = interpolation_of(graph, cid) if cid else None
    if not it:
        return None
    res = it.get("result") or {}
    if res.get("kind") == "raster":
        path = res.get("path") or ""
        full = path if os.path.isabs(path) else os.path.join(base_dir or "", path)
        sig = f"raster|{os.path.abspath(full)}|{os.path.getmtime(full) if os.path.exists(full) else 0}"
        if sig not in _SURF_CACHE:
            _SURF_CACHE[sig] = resample(read_raster(full), max_cells=max_cells)
        return {**_SURF_CACHE[sig], "combiner": cid, "method": "external", "crs": it.get("crs")}
    pts = [[s["position"][0], s["position"][1], s["z"]] for s in _points_of(graph, it["cited"]) if s["z"] is not None]
    if len(pts) < 3:
        return None
    sig = repr((it.get("method"), sorted((it.get("params") or {}).items()), sorted(map(tuple, pts)), it.get("grid")))
    if sig not in _SURF_CACHE:
        if len(_SURF_CACHE) > 32:
            _SURF_CACHE.clear()
        _SURF_CACHE[sig] = interpolate(pts, method=it.get("method") or "rst", params=it.get("params"),
                                       grid=it.get("grid") or None, crs=it.get("crs"))
    return {**_SURF_CACHE[sig], "combiner": cid}


# ── the chain that leaves EMStudio: raster DEM → contours → mesh (MICRO-PT12) ─

#: the DTC process kind of a surface computed here (em_visual_rules 1.6.57)
DTC_INTERPOLATION = "interpolation"
#: the folder, beside the em.json, the chain's files are written in
CHAIN_FOLDER = "paleosurface"
NODATA = -9999.0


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


def grid_rows(grid: Dict[str, Any], nodata: float = NODATA) -> Tuple[List[List[float]], List[float]]:
    """A grid of this module as GeoTIFF rows (from the NORTH) and its affine
    ``[x0, a, 0, y0, 0, e]`` (pixel corners, north-up)."""
    nx, ny, c = int(grid["nx"]), int(grid["ny"]), float(grid["cell"])
    z = grid["z"]
    rows = []
    for r in range(ny):
        j = ny - 1 - r
        rows.append([nodata if z[j * nx + i] is None else float(z[j * nx + i]) for i in range(nx)])
    x0 = float(grid["origin"][0]) - c / 2
    ytop = float(grid["origin"][1]) + (ny - 1) * c + c / 2
    return rows, [x0, c, 0.0, ytop, 0.0, -c]


def full_surface(graph: Any, node_id: str, *, base_dir: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The surface at the resolution of its combiner (its declared grid, or
    the raster as it is — not thinned for drawing): what the DEM is."""
    cid = _combiner_of(graph, node_id)
    it = interpolation_of(graph, cid) if cid else None
    if not it:
        return None
    res = it.get("result") or {}
    if res.get("kind") == "raster":
        path = res.get("path") or ""
        full = path if os.path.isabs(path) else os.path.join(base_dir or "", path)
        return {**read_raster(full), "combiner": cid, "method": "external", "crs": it.get("crs")}
    return surface_of(graph, cid, base_dir=base_dir)


def export_dem(graph: Any, node_id: str, out_path: str, *, base_dir: Optional[str] = None,
               url: Optional[str] = None, author: Optional[str] = None, at: Optional[str] = None,
               software: Optional[Sequence[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """«Export the DEM (GeoTIFF)…»: the surface of a USV/s (or of its
    combiner) written as a float32 GeoTIFF in the combiner's CRS, registered
    as the combiner's OUTPUT RESOURCE (``gis_layer``, raster kind dem;
    combiner ─has_linked_resource→ resource) with the DTC step that made it
    (who, when, the parameters): ``interpolation`` for a surface computed here,
    ``format_conversion`` for one imported (way (a), its combiner external).
    Not a RM: the raster is the result of a computation, not a model to show.
    ``{resource_id, process_id, path, grid, warnings}``."""
    from . import __version__ as _v  # noqa: PLC0415
    from .dtc.ingest import declare_derivation  # noqa: PLC0415
    from .gis.geotiff import write_geotiff  # noqa: PLC0415
    from .gis.layer import add_gis_layer  # noqa: PLC0415
    cid = _combiner_of(graph, node_id)
    it = interpolation_of(graph, cid) if cid else None
    if not it:
        raise ValueError(f"{node_id!r} has no interpolation (a USV/s produced by a combiner, or the combiner)")
    grid = full_surface(graph, cid, base_dir=base_dir)
    if grid is None:
        raise ValueError(f"{node_id!r}: no surface to write (fewer than 3 cited points?)")
    crs = it.get("crs")
    rows, aff = grid_rows(grid)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    write_geotiff(out_path, rows, affine=aff, epsg=_epsg(crs), nodata=NODATA)
    got = add_gis_layer(graph, out_path, url=url or os.path.basename(out_path), crs=crs, attach_to=cid,
                        name=f"DEM · {it.get('name') or it.get('category') or cid}")
    rid = got["resource_id"]
    _mark_dem(graph, rid)
    res = _node(graph, rid)
    if res is not None:
        res.data["tier"] = "distribution"
    external = bool(it.get("external")) or it.get("method") == "external"
    params = {"method": it.get("method"), "params": it.get("params"), "crs": crs,
              "grid": {k: grid[k] for k in ("origin", "cell", "nx", "ny")},
              "cited": len(it.get("cited") or []),
              "filter": {k: (it.get("filter") or {}).get(k) for k in ("admitted", "excluded")}}
    if it.get("phi_per_m") is not None:
        params["phi_per_m"] = it["phi_per_m"]
    sw = list(software or []) or ([{"name": "s3dgraphy", "version": str(_v)}] if not external
                                  else [{"name": str(it.get("tool") or "external")},
                                        {"name": "s3dgraphy", "version": str(_v)}])
    step = declare_derivation(graph, rid, [], dtc_kind="format_conversion" if external else DTC_INTERPOLATION,
                              technique=("the imported raster written as GeoTIFF" if external else
                                         "regularized spline with tension" if it.get("method") == "rst"
                                         else "inverse distance weighting"),
                              parameters=params, software=sw, author=author, at=at,
                              name=f"DEM · {it.get('name') or cid}")
    result = dict(it.get("result") or {})
    result["dem"] = rid
    _node(graph, cid).data[INTERP_KEY]["result"] = result
    return {"resource_id": rid, "process_id": step.get("process_id"), "path": out_path,
            "grid": {k: grid[k] for k in ("origin", "cell", "nx", "ny")},
            "warnings": got["warnings"] + (step.get("warnings") or [])}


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


def palaeo_contours(graph: Any, node_id: str, out_path: str, *, interval: float = 1.0,
                    base: float = 0.0, base_dir: Optional[str] = None, url: Optional[str] = None,
                    author: Optional[str] = None, at: Optional[str] = None) -> Dict[str, Any]:
    """«Contour lines…»: the contours of the DEM of a palaeosurface every
    ``interval`` metres — a layer DERIVED from the raster, as for the
    landscape's surface (:func:`s3dgraphy.gis.landscape.add_contours`: a
    GeoJSON, a ``gis_layer`` resource, the DTC step ``vectorization`` with the
    interval). The DEM must have been written (:func:`export_dem`)."""
    from .gis.geotiff import read_band  # noqa: PLC0415
    from .gis.landscape import add_contours  # noqa: PLC0415
    dem = dem_of(graph, node_id)
    if dem is None:
        raise ValueError("export the DEM first: the contours are derived from the raster")
    dn = _node(graph, dem)
    d = _data(dn)
    rel = getattr(dn, "url", None) or d.get("url") or ""
    path = rel if os.path.isabs(rel) else os.path.join(base_dir or "", rel)
    band = read_band(path)
    cid = _combiner_of(graph, node_id)
    it = interpolation_of(graph, cid) or {}
    return add_contours(graph, dem, band["rows"], band["info"]["affine"], interval=float(interval), out_path=out_path,
                        crs=it.get("crs") or d.get("crs"), nodata=band.get("nodata"), base=base,
                        url=url or os.path.basename(out_path),
                        name=f"{it.get('name') or 'Paleosuperficie'} · curve {float(interval):g} m",
                        author=author, at=at)


def to_scene(graph: Any, e: float, n: float, h: float) -> List[float]:
    """A point of the graph's CRS [E, N, H] in the scene-local glTF frame
    (Y up, -Z north): the inverse of :func:`s3dgraphy.annotation.reading.position_in_crs`."""
    from .api import _geo_anchor  # noqa: PLC0415
    a = _geo_anchor(graph)
    de, dn = e - a["shift_x"], n - a["shift_y"]
    t = math.radians(float(a.get("rotation") or 0.0))
    east = de * math.cos(t) - dn * math.sin(t)
    north = de * math.sin(t) + dn * math.cos(t)
    return [east, h - a["shift_z"], -north]


#: the mark of a proxy :func:`surface_mesh` wrote (its resource's data): the unit it
#: belongs to — a new mesh REPLACES the earlier one, never a second proxy
MESH_MARK = "palaeosurface_mesh"


def _drop_old_mesh(graph: Any, uid: str, *, keep_url: str) -> List[str]:
    """The proxies an earlier :func:`surface_mesh` wrote for ``uid`` (their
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


def surface_mesh(graph: Any, node_id: str, out_path: str, *, base_dir: Optional[str] = None,
                 url: Optional[str] = None, author: Optional[str] = None, at: Optional[str] = None,
                 max_cells: int = 90000) -> Dict[str, Any]:
    """The MESH of the palaeosurface — the REPRESENTATION of the USV/s, its
    proxy: the DEM's grid triangulated (two triangles per cell with four
    heights; none across a hole), in the scene-local glTF frame (the graph's
    GeoPositionNode shift), written as a .glb and made the unit's geometry
    (:func:`s3dgraphy.geometry.proxy.create_geometry_proxy`); its resource
    is DERIVED from the DEM resource (DTC ``format_conversion``: the same
    heights, another form). The graph must be georeferenced in the CRS of the
    surface. ``{unit_id, resource_id, process_id, triangles, path}``."""
    from . import __version__ as _v  # noqa: PLC0415
    from .api import _geo_anchor  # noqa: PLC0415
    from .dtc.ingest import declare_derivation  # noqa: PLC0415
    from .geometry.gltf import _glb  # noqa: PLC0415
    from .geometry.proxy import create_geometry_proxy, proxy_resource_id  # noqa: PLC0415
    cid = _combiner_of(graph, node_id)
    it = interpolation_of(graph, cid) if cid else None
    if not it:
        raise ValueError(f"{node_id!r} has no interpolation")
    uid = node_id if _node(graph, node_id) is not None and _type_of(_node(graph, node_id)) != "combiner" \
        else _unit_of(graph, cid)
    anchor = _geo_anchor(graph)
    gcrs = f"EPSG:{anchor['epsg']}" if anchor.get("epsg") else None
    if not gcrs:
        raise ValueError("the graph is not georeferenced: the mesh has no frame to be written in")
    if it.get("crs") and _epsg(it["crs"]) != anchor["epsg"]:
        raise ValueError(f"the surface is in {it['crs']}, the graph in {gcrs}: reproject first")
    grid = resample(full_surface(graph, cid, base_dir=base_dir), max_cells=max_cells)
    nx, ny, c = int(grid["nx"]), int(grid["ny"]), float(grid["cell"])
    z = grid["z"]
    o = grid["origin"]

    def v(i, j):
        h = z[j * nx + i]
        return None if h is None else to_scene(graph, o[0] + i * c, o[1] + j * c, h)
    tris: List[List[float]] = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a, b, cc, d = v(i, j), v(i + 1, j), v(i + 1, j + 1), v(i, j + 1)
            if None in (a, b, cc, d):
                continue
            # counter-clockwise seen from above (+Y): a b c, a c d in -Z north
            tris += [a, cc, b, a, d, cc]
    if not tris:
        raise ValueError("the surface has no cell with four heights")
    data = _glb([(4, tris)], name=str(getattr(_node(graph, uid), "name", uid) or uid),
                extras={"palaeosurface": cid, "crs": gcrs, "frame": "scene-local (GeoPosition shift)"})
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    with open(out_path, "wb") as fh:
        fh.write(data)
    rel = url or (os.path.relpath(out_path, base_dir) if base_dir else os.path.basename(out_path))
    replaced = _drop_old_mesh(graph, uid, keep_url=rel)
    got = create_geometry_proxy(graph, uid, {"url": rel}, author=author)
    rid = proxy_resource_id(got.shape_id)
    res = _node(graph, rid)
    if res is not None:
        # the file is THERE, just written: its digest, size and media type (what
        # EMStudio's proxies carry, so the Space draws it at once)
        import hashlib  # noqa: PLC0415
        res.data.update({"checksum": "sha256:" + hashlib.sha256(data).hexdigest(), "residency": "resident",
                         "media_type": "model/gltf-binary", "size_bytes": len(data), MESH_MARK: uid})
    dem = dem_of(graph, cid)
    step = declare_derivation(graph, rid, [dem] if dem else [], dtc_kind="format_conversion",
                              technique="grid triangulation (two triangles per cell)",
                              parameters={"cell_m": c, "nx": nx, "ny": ny, "triangles": len(tris) // 3,
                                          "frame": "scene-local", "crs": gcrs},
                              software=[{"name": "s3dgraphy", "version": str(_v)}], author=author, at=at,
                              name=f"Mesh · {it.get('name') or cid}")
    return {"unit_id": uid, "property_id": got.property_id, "shape_id": got.shape_id, "resource_id": rid,
            "process_id": step.get("process_id"), "triangles": len(tris) // 3, "path": out_path, "url": rel,
            "replaced": replaced,
            "warnings": list(got.warnings) + (step.get("warnings") or [])}


def surface_at(graph: Any, node_id: str, xy: Sequence[Sequence[float]], *,
               base_dir: Optional[str] = None) -> List[Optional[float]]:
    """The heights of a palaeosurface at points [[x, y]]: EXACT for a surface
    computed here (the model evaluated on the points, not the grid sampled),
    bilinear on the raster for an imported one."""
    cid = _combiner_of(graph, node_id)
    it = interpolation_of(graph, cid) if cid else None
    if not it:
        return [None for _ in xy]
    if (it.get("result") or {}).get("kind") == "raster":
        g = full_surface(graph, cid, base_dir=base_dir)
        return [sample(g, p[0], p[1]) for p in xy]
    pts = [[s["position"][0], s["position"][1], s["z"]] for s in _points_of(graph, it["cited"]) if s["z"] is not None]
    if len(pts) < 3:
        return [None for _ in xy]
    m = _Model(pts, it.get("method") or "rst", dict(it.get("params") or {}))
    return [float(v) for v in m.predict([p[0] for p in xy], [p[1] for p in xy])]


def thickness_check(graph: Any, bottom: str, *, field: str = "ATTGEO", base_dir: Optional[str] = None,
                    tolerance: float = 0.05) -> Dict[str, Any]:
    """The CONTROL of the carta degli interri «present – not anthropic» on the
    boreholes (MICRO-PT12; ATTGEO = «la potenza totale della stratigrafia
    archeologica», the difference of height between the present and the
    geological, E.D. 8 Dec 2026): at each borehole whose document kept
    ``field``, the thickness the map gives — the collar (the present surface
    passes on it) minus the palaeosurface ``bottom`` there, evaluated exactly —
    against the value of the table.

    WHERE THE GEOLOGICAL IS NOT REACHED (MICRO-PT13, E.D. 8 Dec 2026) the
    value of the table is a MINIMUM («almeno»): the borehole's reading of the
    bottom's category is not on the interface (PQ2 / PQ3, or no reading at
    all), so the control reads ``map ≥ table`` there (``bound`` ``at_least``);
    where the reading is a PQ1 it reads ``map = table`` (``bound`` ``equal``).
    ``status`` ok · to_verify. ``{field, n, mean_diff, max_abs, within, equal:
    {n, max_abs, within}, at_least: {n, ok, to_verify}, rows: [{document,
    name, table, map, diff, cited, code, bound, status}]}``; diff = map − table."""
    cid = _combiner_of(graph, bottom)
    it = interpolation_of(graph, cid) if cid else None
    if not it:
        raise ValueError(f"{bottom!r} has no interpolation")
    cited_spots = _points_of(graph, it["cited"])
    cited_docs = {s["document"] for s in cited_spots}
    cat = it.get("category") or next((s.get("category") for s in cited_spots if s.get("category")), None)
    rows = []
    pos: Dict[str, List[float]] = {}
    code_of: Dict[str, Optional[str]] = {}
    for s in spot_heights(graph):
        if s["document"] and s["document"] not in pos:
            pos[s["document"]] = s["position"]
        if s["document"] and cat is not None and s.get("category") == cat:
            # the code of the bottom's reading in this borehole (a PQ1 wins)
            if code_of.get(s["document"]) != "PQ1":
                code_of[s["document"]] = s.get("code")
    for n in graph.nodes:
        if _type_of(n) != "document":
            continue
        d = _data(n)
        bh = d.get(BOREHOLE_KEY) or {}
        val = (bh.get("fields") or {}).get(field)
        collar = d.get(COLLAR_KEY)
        if not isinstance(val, (int, float)) or not val or collar is None or n.node_id not in pos:
            continue
        rows.append({"document": n.node_id, "name": getattr(n, "name", None), "table": float(val),
                     "collar": float(collar), "xy": pos[n.node_id], "cited": n.node_id in cited_docs,
                     "code": code_of.get(n.node_id)})
    hs = surface_at(graph, cid, [r["xy"] for r in rows], base_dir=base_dir)
    out = []
    for r, h in zip(rows, hs):
        if h is None:
            continue
        mp = r["collar"] - h
        diff = mp - r["table"]
        bound = "equal" if (r["cited"] or r["code"] == "PQ1") else "at_least"
        ok = abs(diff) <= tolerance if bound == "equal" else diff >= -tolerance
        out.append({"document": r["document"], "name": r["name"], "table": round(r["table"], 3),
                    "map": round(mp, 3), "diff": round(diff, 3), "cited": r["cited"], "code": r["code"],
                    "bound": bound, "status": "ok" if ok else "to_verify"})
    diffs = [o["diff"] for o in out]
    eq = [o for o in out if o["bound"] == "equal"]
    al = [o for o in out if o["bound"] == "at_least"]
    cited = [o["diff"] for o in out if o["cited"]]
    return {"field": field, "bottom": _unit_of(graph, cid), "category": cat, "n": len(out),
            "mean_diff": round(sum(diffs) / len(diffs), 4) if diffs else None,
            "max_abs": round(max(abs(v) for v in diffs), 4) if diffs else None,
            "within": sum(1 for v in diffs if abs(v) <= tolerance),
            "cited": {"n": len(cited), "max_abs": round(max(abs(v) for v in cited), 4) if cited else None,
                      "within": sum(1 for v in cited if abs(v) <= tolerance)},
            "equal": {"n": len(eq), "max_abs": round(max(abs(o["diff"]) for o in eq), 4) if eq else None,
                      "within": sum(1 for o in eq if o["status"] == "ok")},
            "at_least": {"n": len(al), "ok": sum(1 for o in al if o["status"] == "ok"),
                         "to_verify": sum(1 for o in al if o["status"] == "to_verify"),
                         "min_diff": round(min(o["diff"] for o in al), 4) if al else None},
            "tolerance": tolerance, "rows": out}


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
DEFAULT_CLASS_STEP = 5.0


def burial_ramp() -> List[str]:
    """The colours of the carta degli interri (``em_color_ramps``
    sequential.burial), from the thinnest to the thickest."""
    from .nodes.base_node import load_json_mapping  # noqa: PLC0415
    r = load_json_mapping("em_color_ramps.json").get("ramps") or {}
    return list(((r.get(BURIAL_RAMP[0]) or {}).get(BURIAL_RAMP[1]) or {}).get("colors") or [])


def thickness_grid(graph: Any, top: str, bottom: str, *, base_dir: Optional[str] = None) -> Dict[str, Any]:
    """The THICKNESS between two palaeosurfaces, top − bottom, on the grid of
    ``top`` (its declared grid, or its raster as it is): the bottom evaluated
    EXACTLY at the nodes when computed here, bilinear on its raster when
    imported; no value where either has none (outside the bottom's own grid:
    no extrapolation). ``{origin, cell, nx, ny, z, min, max, mean, cells}``."""
    tg = full_surface(graph, top, base_dir=base_dir)
    bg = full_surface(graph, bottom, base_dir=base_dir)
    if tg is None or bg is None:
        raise ValueError("both palaeosurfaces must have a surface (an interpolation or a raster)")
    nx, ny, c = int(tg["nx"]), int(tg["ny"]), float(tg["cell"])
    o = tg["origin"]
    idx, xy = [], []
    for j in range(ny):
        for i in range(nx):
            a = tg["z"][j * nx + i]
            x, y = o[0] + i * c, o[1] + j * c
            if a is None or sample(bg, x, y) is None:
                continue
            idx.append(j * nx + i)
            xy.append([x, y])
    hb = surface_at(graph, bottom, xy, base_dir=base_dir) if xy else []
    z: List[Optional[float]] = [None] * (nx * ny)
    for k, h in zip(idx, hb):
        if h is not None and math.isfinite(h):
            z[k] = round(tg["z"][k] - h, 3)
    vals = [v for v in z if v is not None]
    return {"origin": [float(o[0]), float(o[1])], "cell": c, "nx": nx, "ny": ny, "z": z,
            "min": min(vals) if vals else None, "max": max(vals) if vals else None,
            "mean": round(sum(vals) / len(vals), 3) if vals else None, "cells": len(vals)}


def class_breaks(vmin: float, vmax: float, step: float = DEFAULT_CLASS_STEP, start: float = 0.0) -> List[Dict[str, Any]]:
    """The CLASSES of a thickness, every ``step`` metres from ``start``
    (0–5, 5–10, 10–15 m…), as many as the values need; a negative thickness
    (the top under the bottom: an anomaly to verify) is its own class «< start».
    ``[{class, lo, hi, label}]`` (lo included, hi excluded; class −1 = below)."""
    if not (step and step > 0):
        raise ValueError("the step of the classes must be a positive number of metres")
    out: List[Dict[str, Any]] = []
    if vmin is not None and vmin < start:
        out.append({"class": -1, "lo": None, "hi": float(start), "label": f"< {start:g} m"})
    top = max(vmax if vmax is not None else start, start)
    k = 0
    while True:
        lo = start + k * step
        hi = lo + step
        out.append({"class": k, "lo": round(lo, 6), "hi": round(hi, 6), "label": f"{lo:g}–{hi:g} m"})
        if hi > top:
            break
        k += 1
    return out


def _class_of(v: float, step: float, start: float) -> int:
    return -1 if v < start else int(math.floor((v - start) / step))


def _ring_area(ring: Sequence[Sequence[float]]) -> float:
    a = 0.0
    for i in range(len(ring)):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[(i + 1) % len(ring)][0], ring[(i + 1) % len(ring)][1]
        a += x1 * y2 - x2 * y1
    return a / 2.0


def _cell_rings(cells: Iterable[Tuple[int, int]]) -> List[List[Tuple[int, int]]]:
    """The boundary of a set of grid cells as closed rings of CORNER indices
    (corner (i, j) = the south-west corner of cell (i, j)): every cell gives its
    four edges counter-clockwise, the shared ones cancel, the rest chain — at a
    corner where two loops touch the walk turns LEFT first (it hugs the inside),
    so a ring never crosses itself. Collinear corners are dropped. Outer rings
    come counter-clockwise, holes clockwise."""
    cs = set(cells)
    edges: Dict[Tuple[int, int], List[Tuple[int, int]]] = {}
    n_edges = 0
    for (i, j) in cs:
        for a, b, nb in (((i, j), (i + 1, j), (i, j - 1)), ((i + 1, j), (i + 1, j + 1), (i + 1, j)),
                         ((i + 1, j + 1), (i, j + 1), (i, j + 1)), ((i, j + 1), (i, j), (i - 1, j))):
            if nb in cs:
                continue
            edges.setdefault(a, []).append(b)
            n_edges += 1
    rings = []

    def turn_rank(din, dout):
        # left = 0, straight = 1, right = 2 (back = 3)
        cross = din[0] * dout[1] - din[1] * dout[0]
        dot = din[0] * dout[0] + din[1] * dout[1]
        return 0 if cross > 0 else 1 if dot > 0 else 2 if cross < 0 else 3
    while edges:
        start = next(iter(edges))
        ring = [start]
        cur = start
        prev_dir = None
        while True:
            outs = edges.get(cur)
            if not outs:
                break
            if prev_dir is None or len(outs) == 1:
                nxt = outs[0]
            else:
                nxt = min(outs, key=lambda q: turn_rank(prev_dir, (q[0] - cur[0], q[1] - cur[1])))
            outs.remove(nxt)
            if not outs:
                del edges[cur]
            prev_dir = (nxt[0] - cur[0], nxt[1] - cur[1])
            cur = nxt
            if cur == start:
                break
            ring.append(cur)
        # drop the collinear corners
        simp = []
        m = len(ring)
        for k in range(m):
            a, b, c2 = ring[k - 1], ring[k], ring[(k + 1) % m]
            if (b[0] - a[0]) * (c2[1] - b[1]) - (b[1] - a[1]) * (c2[0] - b[0]) != 0:
                simp.append(b)
        if len(simp) >= 3:
            rings.append(simp)
    return rings


def class_polygons(grid: Dict[str, Any], *, step: float = DEFAULT_CLASS_STEP, start: float = 0.0) -> List[Dict[str, Any]]:
    """The PARTITION IN CLASSES of a thickness grid as POLYGONS, one
    multipolygon per class (the vector layer of the carta degli interri, «lo
    facevo spesso, si vede nelle tavole del libro»): each grid node is a cell
    of ``cell`` metres centred on it, the cells of a class merged, holes kept.
    ``[{class, lo, hi, label, cells, area_m2, polygons: [[outer, hole…]]}]``
    in the grid's coordinates."""
    nx, ny, c = int(grid["nx"]), int(grid["ny"]), float(grid["cell"])
    ox, oy = float(grid["origin"][0]) - c / 2, float(grid["origin"][1]) - c / 2
    vals = [v for v in grid["z"] if v is not None]
    if not vals:
        return []
    breaks = {b["class"]: b for b in class_breaks(min(vals), max(vals), step, start)}
    by: Dict[int, List[Tuple[int, int]]] = {}
    for j in range(ny):
        for i in range(nx):
            v = grid["z"][j * nx + i]
            if v is None:
                continue
            by.setdefault(_class_of(v, step, start), []).append((i, j))
    out = []
    for k in sorted(by):
        rings = [[(ox + a * c, oy + b * c) for a, b in r] for r in _cell_rings(by[k])]
        outers = [r for r in rings if _ring_area(r) > 0]
        holes = [r for r in rings if _ring_area(r) < 0]
        polys = [[r] for r in sorted(outers, key=_ring_area)]
        for h in holes:
            # a point just inside the class next to the hole's first edge
            (x1, y1), (x2, y2) = h[0], h[1]
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            dx, dy = x2 - x1, y2 - y1
            ln = math.hypot(dx, dy) or 1.0
            px, py = mx - dy / ln * c * 0.25, my + dx / ln * c * 0.25
            home = next((pp for pp in polys if _point_in_ring(px, py, pp[0])), None)
            if home is not None:
                home.append(h)
        b = breaks.get(k) or {"class": k, "lo": start + k * step, "hi": start + (k + 1) * step,
                              "label": f"{start + k * step:g}–{start + (k + 1) * step:g} m"}
        out.append({**b, "cells": len(by[k]), "area_m2": round(len(by[k]) * c * c, 1),
                    "polygons": [[[list(p) for p in ring] for ring in pp] for pp in polys]})
    return out


def burial_map_of(graph: Any, combiner_id: str) -> Optional[Dict[str, Any]]:
    """The carta degli interri a combiner declares: ``{combiner, name, cited,
    **data.burial_map}``, or None."""
    c = _node(graph, combiner_id)
    if c is None or _type_of(c) != "combiner" or not isinstance(_data(c).get(BURIAL_KEY), dict):
        return None
    return {"combiner": combiner_id, "name": getattr(c, "name", None),
            "cited": _out(graph, combiner_id, "combines"), **_data(c)[BURIAL_KEY]}


def burial_maps(graph: Any) -> List[Dict[str, Any]]:
    """Every carta degli interri of the graph."""
    return [burial_map_of(graph, n.node_id) for n in graph.nodes
            if _type_of(n) == "combiner" and isinstance(_data(n).get(BURIAL_KEY), dict)]


def write_burial_map(graph: Any, top: str, bottom: str, out_dir: str, *, step: float = DEFAULT_CLASS_STEP,
                     start: float = 0.0, name: Optional[str] = None, stem: Optional[str] = None,
                     base_dir: Optional[str] = None, rel_dir: str = CHAIN_FOLDER, formats: Sequence[str] = ("gpkg", "geojson"),
                     author: Optional[str] = None, at: Optional[str] = None) -> Dict[str, Any]:
    """«Carta degli interri…» (MICRO-PT13, E.D. 8 Dec 2026): the thickness
    between two palaeosurfaces of epochs (present – geological by default in
    the dialog) as the OUTPUT OF A COMBINER, with its DTC:

    * a CombinerNode «Carta degli interri · <top> – <bottom>» that ``combines``
      the extractors both surfaces cite, its ``data.burial_map`` (node
      datamodel 1.6.65) saying top, bottom, grid, statistics, classes, ramp;
    * the RASTER of the thickness (GeoTIFF float32, ``<stem>.tif``), the
      combiner's output resource (``gis_layer``, raster kind ``thickness``),
      DTC step ``map_algebra`` (em_visual_rules 1.6.58) from the DEMs of the
      two surfaces when they were exported;
    * the CLASSES every ``step`` metres as a VECTOR layer of polygons per class
      (``<stem>_classi_<step>m.gpkg`` and ``.geojson``, exportable), each a
      ``gis_layer`` of the combiner, DTC step ``classification`` from the raster.

    Shown in FALSE COLOURS by the render mode ``fill_map`` with the ramp
    ``em_color_ramps`` sequential.burial. Files are written new under
    ``out_dir`` (their urls ``rel_dir/<file>``). ``{combiner_id, raster_id,
    classes: {gpkg, geojson}, grid, stats, classes_rows, process_ids, warnings}``."""
    from .dtc.ingest import declare_derivation  # noqa: PLC0415
    from .gis.geopackage import write_gpkg_polygons, write_polygons_geojson  # noqa: PLC0415
    from .gis.geotiff import write_geotiff  # noqa: PLC0415
    from .gis.layer import add_gis_layer  # noqa: PLC0415
    from .nodes.combiner_node import CombinerNode  # noqa: PLC0415
    tc, bc = _combiner_of(graph, top), _combiner_of(graph, bottom)
    ti = interpolation_of(graph, tc) if tc else None
    bi = interpolation_of(graph, bc) if bc else None
    if not ti or not bi:
        raise ValueError("top and bottom must be palaeosurfaces (a USV/s produced by an interpolation, or its combiner)")
    if tc == bc:
        raise ValueError("top and bottom are the same surface")
    crs = ti.get("crs") or bi.get("crs")
    if ti.get("crs") and bi.get("crs") and _epsg(ti["crs"]) != _epsg(bi["crs"]):
        raise ValueError(f"the two surfaces are in {ti['crs']} and {bi['crs']}: reproject first")
    grid = thickness_grid(graph, tc, bc, base_dir=base_dir)
    if not grid["cells"]:
        raise ValueError("the two surfaces do not overlap: no thickness to map")
    tname = (ti.get("units") and getattr(_node(graph, ti["units"][0]), "name", None)) or ti.get("name") or tc
    bname = (bi.get("units") and getattr(_node(graph, bi["units"][0]), "name", None)) or bi.get("name") or bc
    key = _stable("burial", tc, bc)
    cid = f"comb.burial.{key}"
    label = name or f"Carta degli interri · {tname} – {bname}"
    stem = stem or f"interri_{key}"
    os.makedirs(out_dir, exist_ok=True)
    warnings: List[str] = []
    # ── the combiner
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
    # ── the raster
    tif = os.path.join(out_dir, f"{stem}.tif")
    rows, aff = grid_rows(grid)
    write_geotiff(tif, rows, affine=aff, epsg=_epsg(crs), nodata=NODATA)
    got = add_gis_layer(graph, tif, url=f"{rel_dir}/{stem}.tif" if rel_dir else os.path.basename(tif), crs=crs,
                        attach_to=cid, name=f"Interri · {tname} – {bname}")
    rid = got["resource_id"]
    warnings += got["warnings"]
    res = _node(graph, rid)
    if res is not None:
        res.data.setdefault("raster", {})["kind"] = "thickness"
        res.data["tier"] = "distribution"
    inputs = [d for d in (dem_of(graph, tc), dem_of(graph, bc)) if d]
    sw = [{"name": "s3dgraphy", "version": _version()}]
    st = declare_derivation(graph, rid, inputs, dtc_kind=DTC_MAP_ALGEBRA, technique="thickness: top − bottom",
                            parameters={"expression": "top − bottom", "top": tc, "bottom": bc, "crs": crs,
                                        "grid": {k: grid[k] for k in ("origin", "cell", "nx", "ny")},
                                        "bottom_evaluated": "exactly at the nodes (computed here)"
                                        if (bi.get("result") or {}).get("kind") != "raster" else "bilinear on its raster"},
                            software=sw, author=author, at=at, name=f"Interri · {tname} – {bname}")
    pids = [st.get("process_id")]
    warnings += st.get("warnings") or []
    # ── the classes, a vector layer
    rows_c = class_polygons(grid, step=step, start=start)
    feats = [{"polygons": r["polygons"],
              "properties": {"class": int(r["class"]), "lo_m": r["lo"], "hi_m": r["hi"], "label": r["label"],
                             "area_m2": float(r["area_m2"])}} for r in rows_c]
    fields = [("class", "INTEGER"), ("lo_m", "REAL"), ("hi_m", "REAL"), ("label", "TEXT"), ("area_m2", "REAL")]
    out_cls: Dict[str, str] = {}
    for fmt in formats:
        fn = f"{stem}_classi_{step:g}m.{fmt}"
        fp = os.path.join(out_dir, fn)
        if fmt == "gpkg":
            write_gpkg_polygons(fp, f"interri_classi_{step:g}m".replace(".", "_"), feats, epsg=_epsg(crs), fields=fields,
                                description=label, overwrite=True)
        elif fmt == "geojson":
            write_polygons_geojson(fp, feats, crs, name=f"{label} · classi {step:g} m")
        else:
            raise ValueError(f"format {fmt!r}: gpkg · geojson")
        g2 = add_gis_layer(graph, fp, url=f"{rel_dir}/{fn}" if rel_dir else fn, crs=crs, attach_to=cid,
                           name=f"Interri · classi {step:g} m ({fmt})", feature_key="class")
        warnings += g2["warnings"]
        r2 = _node(graph, g2["resource_id"])
        if r2 is not None:
            r2.data["tier"] = "distribution"
        s2 = declare_derivation(graph, g2["resource_id"], [rid], dtc_kind="classification",
                                technique=f"classes every {step:g} m from {start:g} m, cells merged into polygons",
                                parameters={"step_m": float(step), "start_m": float(start), "classes": len(rows_c),
                                            "format": fmt},
                                software=sw, author=author, at=at, name=f"Interri · classi {step:g} m ({fmt})")
        pids.append(s2.get("process_id"))
        warnings += s2.get("warnings") or []
        out_cls[fmt] = g2["resource_id"]
    stats = {k: grid[k] for k in ("min", "max", "mean", "cells")}
    comb.data[BURIAL_KEY] = {
        "top": tc, "bottom": bc, "top_unit": (ti.get("units") or [None])[0], "bottom_unit": (bi.get("units") or [None])[0],
        "crs": crs, "grid": {k: grid[k] for k in ("origin", "cell", "nx", "ny")}, "stats": stats,
        "classes": {"step": float(step), "start": float(start),
                    "rows": [{k: r[k] for k in ("class", "lo", "hi", "label", "cells", "area_m2")} for r in rows_c]},
        "ramp": list(BURIAL_RAMP), "software": sw,
        "result": {"raster": rid, "classes_gpkg": out_cls.get("gpkg"), "classes_geojson": out_cls.get("geojson")},
    }
    if author:
        comb.data["author"] = author
    if at:
        comb.data["act_start"] = at
    return {"combiner_id": cid, "raster_id": rid, "classes": out_cls, "grid": comb.data[BURIAL_KEY]["grid"],
            "stats": stats, "classes_rows": comb.data[BURIAL_KEY]["classes"]["rows"], "process_ids": pids,
            "path": tif, "warnings": warnings}


# ── the boreholes: a table in, documents / extractors / USD out ──────────────

def read_table(path: str, *, encoding: Optional[str] = None) -> Dict[str, Any]:
    """A table of boreholes: CSV (any of , ; tab), DBF, or a shapefile (its
    attributes, and its geometry: a point, or the CENTROID of a polygon — the
    small buffers around the holes of the Metro C tables).
    ``{fields, rows: [{…, _x, _y}], has_geometry}``."""
    low = path.lower()
    if low.endswith(".shp"):
        from .gis.shapefile import read_shapefile  # noqa: PLC0415
        shp = read_shapefile(path)
        rows = []
        for f in shp["features"]:
            r = dict(f.get("attributes") or {})
            c = _centroid(f.get("coords"))
            if c:
                r["_x"], r["_y"] = c
            rows.append(r)
        fields = [f["name"] if isinstance(f, dict) else str(f) for f in shp.get("fields") or []] or (list(rows[0]) if rows else [])
        return {"fields": [f for f in fields if not f.startswith("_")], "rows": rows, "has_geometry": True}
    if low.endswith(".dbf"):
        from .gis.shapefile import _read_dbf  # noqa: PLC0415
        rows = _read_dbf(path, encoding or "latin-1")
        return {"fields": list(rows[0]) if rows else [], "rows": rows, "has_geometry": False}
    with open(path, "r", encoding=encoding or "utf-8-sig", newline="") as fh:
        text = fh.read()
    dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    rd = csv.DictReader(text.splitlines(), dialect=dialect)
    rows = []
    for r in rd:
        rows.append({k: _num(v) for k, v in r.items()})
    return {"fields": list(rd.fieldnames or []), "rows": rows, "has_geometry": False}


def _num(v: Any) -> Any:
    if isinstance(v, str):
        s = v.strip().replace(",", ".") if v.count(",") == 1 and "." not in v else v.strip()
        try:
            return float(s)
        except ValueError:
            return v
    return v


def _centroid(coords: Any) -> Optional[Tuple[float, float]]:
    if not coords:
        return None
    if isinstance(coords[0], (int, float)):
        return float(coords[0]), float(coords[1])
    ring = coords
    while ring and isinstance(ring[0], list) and ring[0] and isinstance(ring[0][0], list):
        ring = ring[0]
    if not ring:
        return None
    a = cx = cy = 0.0
    n = len(ring)
    ox, oy = float(ring[0][0]), float(ring[0][1])  # a local origin: 2.3e6 m squared loses the centroid
    for i in range(n):
        x0, y0 = ring[i][0] - ox, ring[i][1] - oy
        x1, y1 = ring[(i + 1) % n][0] - ox, ring[(i + 1) % n][1] - oy
        cr = x0 * y1 - x1 * y0
        a += cr
        cx += (x0 + x1) * cr
        cy += (y0 + y1) * cr
    if abs(a) < 1e-12:
        return sum(p[0] for p in ring) / n, sum(p[1] for p in ring) / n
    return ox + cx / (3 * a), oy + cy / (3 * a)


def guess_categories(fields: Sequence[str], *, rows: Optional[Sequence[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """The categories a table seems to hold, for the dialog to OFFER (the
    person maps them): a value field ``X`` / ``X_MAX`` / ``X_MX`` (and its
    ``X_MIN`` / ``X_MN``) with a type field ``N_X…``. A numeric field with no
    type field is not proposed. The acronyms are never interpreted."""
    fs = list(fields)
    types = [f for f in fs if f.upper().startswith("N_")]
    used = set()
    out = []

    def base_of(f):
        u = f.upper()
        for suf, kind in (("_MAX", "max"), ("_MX", "max"), ("_MIN", "min"), ("_MN", "min")):
            if u.endswith(suf):
                return f[: -len(suf)], kind
        return f, "top"
    groups: Dict[str, Dict[str, Any]] = {}
    for f in fs:
        if f in types or f.startswith("_"):
            continue
        if rows is not None and not any(isinstance(r.get(f), (int, float)) for r in rows[:50]):
            continue
        b, kind = base_of(f)
        g = groups.setdefault(b, {"key": b})
        g["max" if kind in ("max", "top") else "min"] = f
    for b, g in groups.items():
        cands = [t for t in types if t[2:].upper().startswith(b.upper()) and t not in used]
        # a longer base that also matches (S_A1 vs S_A10) is not this one
        cands = [t for t in cands if not any(len(o) > len(b) and t[2:].upper().startswith(o.upper()) for o in groups)]
        if not cands:
            continue
        tmax = next((t for t in cands if t.upper().endswith(("_MX", "_MAX"))), None)
        tmin = next((t for t in cands if t.upper().endswith(("_MN", "_MIN"))), None)
        rest = [t for t in cands if t not in (tmax, tmin)]
        if tmax is None and rest:
            tmax = rest.pop(0)
        g["type_max"], g["type_min"] = tmax, tmin
        used.update(t for t in (tmax, tmin) if t)
        out.append({"key": b, "max": g.get("max"), "min": g.get("min"), "type_max": tmax, "type_min": tmin})
    return out


def _val(r: Dict[str, Any], f: Optional[str], zero_is_absent: bool) -> Optional[float]:
    if not f:
        return None
    v = r.get(f)
    if isinstance(v, str):
        v = _num(v)
    if not isinstance(v, (int, float)) or not math.isfinite(float(v)):
        return None
    if zero_is_absent and float(v) == 0.0:
        return None
    return float(v)


def category_label(key: str, lang: str = "it") -> Optional[str]:
    """The label of a known acronym (:data:`KNOWN_CATEGORIES`), else None."""
    k = KNOWN_CATEGORIES.get(str(key or "").strip().upper())
    return (k["label"].get(lang) or k["label"]["en"]) if k else None


def propose_epochs(graph: Any, keys: Sequence[str]) -> Dict[str, Optional[str]]:
    """For each category acronym, the epoch of the graph PROPOSED in the
    dialog (the person confirms): the first epoch whose name contains one of
    the category's ``epoch_words`` (:data:`KNOWN_CATEGORIES`, in their order —
    «tardoantico» before «antico»). None when nothing matches."""
    eps = [(n.node_id, str(getattr(n, "name", "") or "").lower()) for n in graph.nodes if _type_of(n) == "EpochNode"
           or type(n).__name__ == "EpochNode"]
    out: Dict[str, Optional[str]] = {}
    for key in keys:
        k = KNOWN_CATEGORIES.get(str(key or "").strip().upper())
        hit = None
        if k:
            for w in k["epoch_words"]:
                # «antico» must not take «tardoantico»: a word, not a substring
                hit = next((eid for eid, nm in eps if _has_word(nm, w)), None)
                if hit:
                    break
        out[key] = hit
    return out


def _has_word(text: str, word: str) -> bool:
    import re  # noqa: PLC0415
    return re.search(r"(?<![a-zà-ù])" + re.escape(word.lower()) + r"(?![a-zà-ù])", text) is not None


def import_boreholes(graph: Any, rows: Sequence[Dict[str, Any]], mapping: Dict[str, Any], *,
                     crs: Optional[str] = None, prefix: str = "sond", table: Optional[str] = None,
                     stratigraphy: bool = True, lang: str = "it") -> Dict[str, Any]:
    """«Import boreholes…»: the table becomes, through the grammar that
    exists,

    * one DocumentNode per borehole (the interpreted reading of the sounding:
      its row), ``data.collar_elevation`` its collar, ``data.borehole`` the
      row ({table, row, fields: the fields kept — a control such as ATTGEO});
    * for each category read, one ExtractorNode with ``data.spot_height`` (the
      VALUES: its PQ codes, the category and its label, the depths when the
      table gave depths) and its REGION: an AnnotationRegion of kind point in
      the coordinates of the WORLD (``crs``, [E, N, H] with H the height the
      reading gives) on the document (is_on_resource), the extractor
      extracted_from it;
    * for each category, one USD — the tract between max and min, or the
      point of a top — with PropertyNodes ``elevation_max_absolute`` /
      ``elevation_min_absolute`` whose provenance is the extractor, in the
      epoch the person mapped the category on (``has_first_epoch``); the same
      epoch is the TIME THE READING REFERS TO, written in bulk on the
      extractor (``data.refers_to``, set_by ``import``, node datamodel 1.6.66 —
      MICRO-PT14: what a person wrote by hand is kept);
    * with ``stratigraphy`` (default), the STRATIGRAPHY INSIDE THE CORE
      (:func:`core_stratigraphy`): ``overlies`` from the higher category to
      the lower where the heights say so; a natural reading above an
      anthropic one is FLAGGED «to verify», never corrected (MICRO-PT13);
    * with ``mapping.present`` (MICRO-PT13), the COLLAR read as a point of the
      PRESENT GROUND (category ``ATT``, PQ1: the collar is on the present
      interface), its USD in ``mapping.present_epoch``: the present surface is
      then interpolated as any other palaeosurface (the top of the carta degli
      interri present – geological);
    * with ``mapping.campaign`` (the field of the campaign, MICRO-PT13: «una
      campagna di carotaggio è un insieme di carote, come una campagna
      fotogrammetrica è un insieme di foto»), the CAMPAIGNS (:func:`write_campaigns`).

    ``crs`` is REQUIRED (MICRO-PT12: the CRS is declared in the dialog —
    proposed from the .prj when coherent — never guessed here). ``mapping`` =
    ``{name, x?, y?, collar, depths: bool, zero_is_absent: bool (default
    True), keep: [fields], categories: [{key, max, min, type_max, type_min,
    epoch?, label?}]}``; x / y absent = the row's geometry (``_x``, ``_y``);
    ``label`` absent = the label of a known acronym (:data:`KNOWN_CATEGORIES`).
    Ids are stable (``<prefix>.<name>…``): importing again updates.
    ``{documents, extractors, units, regions, skipped: [{row, why}],
    stratigraphy}``."""
    from .nodes.annotation_region_node import AnnotationRegionNode  # noqa: PLC0415
    from .nodes.document_node import DocumentNode  # noqa: PLC0415
    from .nodes.extractor_node import ExtractorNode  # noqa: PLC0415
    from .nodes.property_node import PropertyNode  # noqa: PLC0415
    from .nodes.stratigraphic_node import DocumentaryStratigraphicUnit  # noqa: PLC0415
    if not crs:
        raise ValueError("declare the CRS of the positions (EPSG:<n>): a borehole is a place in the world")
    nf = mapping.get("name")
    xf, yf = mapping.get("x"), mapping.get("y")
    cf = mapping.get("collar")
    depths = bool(mapping.get("depths"))
    zabs = mapping.get("zero_is_absent", True)
    cats = [c for c in mapping.get("categories") or [] if c.get("key")]
    for c in cats:
        if c.get("epoch") and _node(graph, c["epoch"]) is None:
            raise KeyError(f"no epoch {c['epoch']!r} in this graph (category {c['key']})")
    if mapping.get("present"):
        if mapping.get("present_epoch") and _node(graph, mapping["present_epoch"]) is None:
            raise KeyError(f"no epoch {mapping['present_epoch']!r} in this graph (the present ground)")
        if not cf:
            raise ValueError("the present ground is read on the collar: map the collar field")
        cats = cats + [{"key": PRESENT_CATEGORY, "_present": True, "epoch": mapping.get("present_epoch")}]
    camp_field = mapping.get("campaign")
    by_campaign: Dict[str, Dict[str, Any]] = {}
    docs, exts, units, regions, skipped = [], [], [], [], []
    seen: Dict[str, int] = {}

    def slug(s: str) -> str:
        return "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in s)

    def add_edge(a, b, t):
        eid = f"{a}__{t}__{b}"
        if graph.find_edge_by_id(eid) is None:
            graph.add_edge(eid, a, b, t)

    for i, r in enumerate(rows):
        name = str(r.get(nf) if nf else "").strip() or f"{i + 1}"
        x = _val(r, xf, False) if xf else r.get("_x")
        y = _val(r, yf, False) if yf else r.get("_y")
        if x is None or y is None:
            skipped.append({"row": i, "name": name, "why": "no position"})
            continue
        collar = _val(r, cf, zabs) if cf else None
        if depths and collar is None:
            skipped.append({"row": i, "name": name, "why": "depths without a collar"})
            continue
        n = seen.get(name, 0)
        seen[name] = n + 1
        sid = slug(name) + (f"~{n + 1}" if n else "")
        did = f"{prefix}.{sid}"
        doc = _node(graph, did)
        bh = {"table": table, "row": i,
              "fields": {k: r.get(k) for k in mapping.get("keep") or [] if k in r}}
        ddata = {COLLAR_KEY: collar, BOREHOLE_KEY: bh}
        if doc is None:
            graph.add_node(DocumentNode(did, name, description=f"Borehole {name}: the interpreted reading of the sounding",
                                        data=ddata))
        else:
            doc.data.update(ddata)
        docs.append(did)
        if camp_field:
            cv_ = str(r.get(camp_field) or "").strip()
            if cv_:
                ck_ = " ".join(cv_.lower().split())
                b_ = by_campaign.setdefault(ck_, {"name": cv_, "forms": [], "members": []})
                if cv_ not in b_["forms"]:
                    b_["forms"].append(cv_)
                b_["members"].append((did, name, i))
        for c in cats:
            present = bool(c.get("_present"))
            if present:
                hi, lo = (float(collar) if collar is not None else None), None
            else:
                hi = _val(r, c.get("max"), zabs)
                lo = _val(r, c.get("min"), zabs)
            if hi is None and lo is None:
                continue
            dmax, dmin = (hi, lo) if (depths and not present) else (None, None)
            if depths and not present:
                hi = None if hi is None else collar - hi
                lo = None if lo is None else collar - lo
                if hi is not None and lo is not None and lo > hi:
                    hi, lo = lo, hi
            tmax = "PQ1" if present else (r.get(c.get("type_max")) if c.get("type_max") else None)
            tmin = r.get(c.get("type_min")) if c.get("type_min") else None
            ck = slug(str(c["key"]))
            label = c.get("label") or category_label(c["key"], lang)
            xid, uid, rid = f"{did}.{ck}.x", f"{did}.{ck}", f"{did}.{ck}.r"
            sp = {"type_max": (str(tmax).strip() or None) if tmax is not None else None,
                  "type_min": (str(tmin).strip() or None) if tmin is not None else None,
                  "category": c["key"], "from_collar": depths and not present}
            if present:
                sp["present"] = True
            if label:
                sp["label"] = label
            if depths and not present:
                sp["depth_max"], sp["depth_min"] = dmax, dmin
            ext = _node(graph, xid)
            shown = f"{c['key']} ({label})" if label else c["key"]
            if ext is None:
                graph.add_node(ExtractorNode(xid, f"{name} · {shown}",
                                             description="A spot height read from the borehole", data={SPOT_KEY: sp}))
            else:
                ext.data[SPOT_KEY] = sp
            h = hi if hi is not None else lo
            reg = _node(graph, rid)
            pt = [[float(x), float(y), float(h)]]
            if reg is None:
                graph.add_node(AnnotationRegionNode(rid, f"{name} · {c['key']}", geometry_kind="point",
                                                    coords=pt, crs=crs, resource_id=did,
                                                    description="Where the borehole is, in the world: the point of this reading"))
            else:   # importing again: the point moves with the row
                reg.coords, reg.crs = pt, crs
                reg.data.update({"coords": pt, "vertex_count": 1, "crs": crs, "resource_id": did})
            add_edge(rid, did, "is_on_resource")
            add_edge(xid, rid, "extracted_from")
            exts.append(xid)
            regions.append(rid)
            if _node(graph, uid) is None:
                graph.add_node(DocumentaryStratigraphicUnit(uid, f"{name} {c['key']}"))
            units.append(uid)
            for qual, val in (("elevation_max_absolute", hi), ("elevation_min_absolute", lo)):
                if val is None:
                    continue
                pid = f"{uid}.{qual}"
                p = _node(graph, pid)
                if p is None:
                    graph.add_node(PropertyNode(pid, qual, value=round(val, 3), property_type=qual,
                                                data={"property_type": qual, "value": round(val, 3)}))
                else:
                    p.value = round(val, 3)
                    p.data["value"] = round(val, 3)
                add_edge(uid, pid, "has_property")
                add_edge(pid, xid, "has_data_provenance")
            if c.get("epoch"):
                add_edge(uid, c["epoch"], "has_first_epoch")
                # MICRO-PT14 · the time the reading REFERS TO, in bulk: the
                # category's epoch (a field of the extractor, set_by «import»;
                # what a person wrote by hand is kept)
                _refers_in_bulk(graph, xid, c["epoch"])
    strat = core_stratigraphy(graph, sorted(set(docs))) if stratigraphy else None
    camps = write_campaigns(graph, by_campaign, table=table, field=camp_field, prefix=prefix) if camp_field else None
    return {"documents": docs, "extractors": exts, "units": units, "regions": regions,
            "skipped": skipped, "stratigraphy": strat,
            "anomalies": (strat or {}).get("anomalies") or [], "campaigns": camps}


def _refers_in_bulk(graph: Any, extractor_id: str, epoch_id: str) -> None:
    from .extractors_space import set_refers_to  # noqa: PLC0415
    set_refers_to(graph, [extractor_id], from_epoch=epoch_id, to_epoch=epoch_id, set_by="import", only_unset=True)
    n = _node(graph, extractor_id)
    r = (n.data or {}).get("refers_to") if n is not None else None
    if isinstance(r, dict) and r.get("set_by") == "import":   # importing again follows the mapping
        r["from_epoch"] = r["to_epoch"] = epoch_id


#: the category of the present ground read on the collar (MICRO-PT13)
PRESENT_CATEGORY = "ATT"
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
        return bool(s.get("natural")) or bool((KNOWN_CATEGORIES.get(str(s.get("category") or "").upper()) or {}).get("natural"))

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
            if any(_type_of(_node(graph, x)) == "combiner" and isinstance(_data(_node(graph, x)).get(INTERP_KEY), dict)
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


__all__ = [
    "SPOT_KEY", "COLLAR_KEY", "BOREHOLE_KEY", "INTERP_KEY", "SURFACE_PROPERTY", "LEGACY_SURFACE_PROPERTY",
    "HEIGHT_QUALIA", "KNOWN_CATEGORIES", "SPOT_TYPES", "SPOT_TYPES_SCHEME",
    "SPOT_TYPES_VERSION", "DEFAULT_ADMITTED", "METHODS", "DEFAULT_TENSION", "NORMALIZATIONS",
    "DEFAULT_NORMALIZATION", "GRASS_NPMIN", "DTC_INTERPOLATION", "CHAIN_FOLDER",
    "spot_type", "provenance", "document_of", "region_of",
    "spot_heights", "interpolation_of", "interpolations", "evidence_anchor", "epoch_paleosurface",
    "rst_basis", "dnorm", "phi_of", "grid_spec", "interpolate", "sample", "cross_validate", "check_limits",
    "fill_map", "read_ascii_grid", "read_raster", "resample", "write_interpolation", "import_surface",
    "surface_of", "full_surface", "grid_rows", "export_dem", "dem_of", "palaeo_contours", "to_scene",
    "surface_mesh", "MESH_MARK", "surface_at", "thickness_check",
    "read_table", "guess_categories", "category_label", "propose_epochs", "import_boreholes",
    "core_stratigraphy", "migrate_provisional", "render_rules", "evidence_weight",
    # MICRO-PT13
    "PARAM_ORIGINS", "CALIBRATION_TENSIONS", "calibrate_tension", "calibrate_combiner", "dtc_card",
    "BURIAL_KEY", "DTC_MAP_ALGEBRA", "BURIAL_RAMP", "DEFAULT_CLASS_STEP", "burial_ramp", "thickness_grid",
    "class_breaks", "class_polygons", "burial_map_of", "burial_maps", "write_burial_map",
    "PRESENT_CATEGORY", "CAMPAIGN_KIND", "write_campaigns", "campaigns", "core_anomalies",
]
