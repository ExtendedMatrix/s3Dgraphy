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
* A SPOT HEIGHT is an ExtractorNode on a document (a core, a sounding, an
  excavation height, a geophysical reading) that supports a USD, through the
  grammar that exists: USD → has_property → PropertyNode
  ``elevation_max_absolute`` / ``elevation_min_absolute`` (qualia that exist)
  → has_data_provenance → ExtractorNode → extracted_from → DocumentNode.
  Where it is (x, y), its PQ code and the collar of the borehole are NOT in
  the datamodel yet: they live, PROVISIONALLY and under one key each, in
  ``ExtractorNode.data.spot_height`` and ``DocumentNode.data.collar_elevation``
  (:data:`SPOT_KEY`, :data:`COLLAR_KEY`) — proposed to E.D. in the report of
  MICRO-PT9, not added to the node datamodel.
* An INTERPOLATION is a CombinerNode that ``combines`` the extractors it
  ADMITS and produces, through a PropertyNode ``surface`` (has_data_provenance),
  the USV/s of the continuation of the layer. Its method, parameters, filter,
  cross-validation and checks live in ``CombinerNode.data.interpolation``
  (:data:`INTERP_KEY`, provisional as above). An extractor EXCLUDED by the
  filter stays in the graph and in the drawing but is not cited.
* The surface itself is DERIVED from the combiner (:func:`surface_of`): the
  same method on the same cited points gives the same grid — nothing heavy is
  written. A surface computed elsewhere (GRASS ``v.surf.rst``) is imported as
  the result of a combiner DECLARED with its method and parameters and the
  raster it produced (:func:`import_surface`).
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

# ── the provisional keys (proposed to E.D., not in the node datamodel) ───────

#: ``ExtractorNode.data.spot_height`` = {position: [x, y], crs, z_max, z_min,
#: type_max, type_min, category, from_collar, depth_max, depth_min}
SPOT_KEY = "spot_height"
#: ``DocumentNode.data.collar_elevation`` = the absolute height of the collar
#: (boccaforo) of a borehole, a measure of the document
COLLAR_KEY = "collar_elevation"
#: ``CombinerNode.data.interpolation`` = {category, method, tool, params,
#: filter, crs, grid, cross_validation, checks, polygons, result}
INTERP_KEY = "interpolation"

#: the PropertyNode that ties the USV/s to its combiner
SURFACE_PROPERTY = "surface"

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
#: the default tension of the RST [scelta MICRO-PT9]: on the Amba Aradam bench
#: (226 PQ1 of the geological top) 200 with smoothing 0 passes on the points,
#: is stable, and is the closest to E.D.'s contours of 2011 (v.surf.rst):
#: RMSE 2.44 m, MAE 0.96 m; at 40 (GRASS's default) and smoothing 0 the
#: system is ill-conditioned (cond ~1e18 at 20) and the surface explodes
DEFAULT_TENSION = 200.0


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


def document_of(graph: Any, extractor_id: str) -> Optional[str]:
    """The document an extractor reads (extracted_from), if any."""
    for t in _out(graph, extractor_id, "extracted_from"):
        n = _node(graph, t)
        if n is not None and _type_of(n) == "document":
            return t
    return None


def spot_heights(graph: Any) -> List[Dict[str, Any]]:
    """Every extractor that carries a spot height (``data.spot_height`` with a
    position): ``{extractor, name, document, document_name, units, position,
    crs, z, z_max, z_min, type_max, type_min, relation, group, known,
    category, collar}``. ``z`` is the height the point gives to its interface
    (the top: ``z_max``, else ``z_min``)."""
    users: Dict[str, List[str]] = {}
    for e in graph.edges:
        if e.edge_type == "has_data_provenance":
            for u in _in(graph, e.edge_source, "has_property"):
                users.setdefault(e.edge_target, []).append(u)
    out = []
    for n in graph.nodes:
        if _type_of(n) != "extractor":
            continue
        sp = _data(n).get(SPOT_KEY)
        if not isinstance(sp, dict) or not isinstance(sp.get("position"), (list, tuple)) or len(sp["position"]) < 2:
            continue
        doc = document_of(graph, n.node_id)
        dn = _node(graph, doc) if doc else None
        zmax, zmin = sp.get("z_max"), sp.get("z_min")
        z = zmax if zmax is not None else zmin
        t = spot_type(sp.get("type_max") if zmax is not None else sp.get("type_min"))
        out.append({"extractor": n.node_id, "name": getattr(n, "name", None), "document": doc,
                    "document_name": getattr(dn, "name", None) if dn else None,
                    "units": sorted(set(users.get(n.node_id, []))),
                    "position": [float(sp["position"][0]), float(sp["position"][1])],
                    "crs": sp.get("crs"), "z": None if z is None else float(z),
                    "z_max": zmax, "z_min": zmin, "type_max": sp.get("type_max"), "type_min": sp.get("type_min"),
                    "relation": t["relation"], "group": t["group"], "known": t["known"], "code": t["code"],
                    "category": sp.get("category"),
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
    for ch in provenance(graph, unit_id):
        if ch["kind"] != "combiner":
            continue
        cited = _out(graph, ch["node"], "combines")
        pts = []
        for xid in cited:
            sp = _data(_node(graph, xid)).get(SPOT_KEY) if _node(graph, xid) is not None else None
            if isinstance(sp, dict) and isinstance(sp.get("position"), (list, tuple)):
                z = sp.get("z_max") if sp.get("z_max") is not None else sp.get("z_min")
                pts.append([float(sp["position"][0]), float(sp["position"][1]), None if z is None else float(z)])
        return {"unit": unit_id, "combiner": ch["node"], "cited": cited, "points": pts}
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
        own_spots = [spots[c["node"]] for c in chains if c["kind"] == "extractor" and c["node"] in spots]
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
            points.extend(own_spots)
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


def _phi(tension: float) -> float:
    """GRASS normalises the tension (``fi · dnorm / 1000`` with the
    coordinates divided by ``dnorm``): in metres the tension acts as
    φ = tension / 1000 per metre."""
    return max(float(tension), 1e-9) / 1000.0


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
            phi = _phi(params.get("tension", DEFAULT_TENSION))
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
    order = list(range(n))
    random.Random(seed).shuffle(order)
    res = []
    for f in range(k):
        test = order[f::k]
        train = [pts[i] for i in order if i not in set(test)]
        m = _Model(train, method, dict(params or {}))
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
    rows, aff = band["rows"], band["affine"]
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
                        author: Optional[str] = None, act_start: Optional[str] = None) -> Dict[str, Any]:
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
    params = dict(params or {})
    if method == "rst":
        params.setdefault("tension", DEFAULT_TENSION)
        params.setdefault("smooth", 0.0)
    else:
        params.setdefault("power", 2.0)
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
        "tool": "s3dgraphy RST (regularized spline with tension, Mitasova & Mitas 1993, as GRASS v.surf.rst)"
                if method == "rst" else "s3dgraphy IDW (inverse distance weighting)",
        "params": params, "crs": crs,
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
                            description="Spot heights interpolated into the surface of the layer (MICRO-PT9)", data=data)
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


def import_surface(graph: Any, raster_path: str, *, extractor_ids: Sequence[str] = (),
                   tool: str = "v.surf.rst (GRASS)", params: Optional[Dict[str, Any]] = None,
                   admitted: Optional[Sequence[str]] = None, category: Optional[str] = None,
                   epoch: Optional[str] = None, name: Optional[str] = None, crs: Optional[str] = None,
                   base_dir: Optional[str] = None) -> Dict[str, Any]:
    """A surface computed OUTSIDE (GRASS, QGIS) brought in as the result of a
    combiner DECLARED with its tool, parameters and filter: the raster is read
    (refused when empty), its path kept relative to ``base_dir`` (the em.json's
    folder) in ``data.interpolation.result``; the admitted extractors are cited
    and the limits checked on it. No RM, no new node type."""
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
    data = {INTERP_KEY: {
        "category": category, "method": "external", "tool": tool, "params": dict(params or {}), "crs": crs,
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
                                description=f"A surface computed with {tool}, imported (MICRO-PT9)", data=data))
    for s in cited:
        graph.add_edge(f"{cid}__combines__{s['extractor']}", cid, s["extractor"], "combines")
    graph.add_node(StructuralVirtualStratigraphicUnit(uid, name or f"Paleosuperficie {category or ''}".strip()))
    graph.add_node(PropertyNode(pid, SURFACE_PROPERTY, value=f"imported ({tool})", property_type=SURFACE_PROPERTY,
                                data={"property_type": SURFACE_PROPERTY, "value": f"imported ({tool})"}))
    graph.add_edge(f"{uid}__has_property__{pid}", uid, pid, "has_property")
    graph.add_edge(f"{pid}__has_data_provenance__{cid}", pid, cid, "has_data_provenance")
    if epoch:
        graph.add_edge(f"{uid}__has_first_epoch__{epoch}", uid, epoch, "has_first_epoch")
    return {"combiner_id": cid, "unit_id": uid, "property_id": pid, "cited": [s["extractor"] for s in cited],
            "fit_on_cited": data[INTERP_KEY]["fit_on_cited"], "checks": data[INTERP_KEY]["checks"],
            "grid": data[INTERP_KEY]["grid"]}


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


def import_boreholes(graph: Any, rows: Sequence[Dict[str, Any]], mapping: Dict[str, Any], *,
                     crs: Optional[str] = None, prefix: str = "sond") -> Dict[str, Any]:
    """«Import boreholes…»: the table becomes, through the grammar that
    exists,

    * one DocumentNode per borehole (the interpreted reading of the sounding:
      its row), ``data.collar_elevation`` its collar;
    * for each category read, one ExtractorNode on it with ``data.spot_height``
      (position, z_max, z_min, their PQ codes kept as VALUES, the category);
      when the table gives DEPTHS from the collar the absolute height is
      COMPUTED (collar − depth) and ``from_collar`` says so;
    * for each category, one USD — the tract between max and min, or the
      point of a top — with PropertyNodes ``elevation_max_absolute`` /
      ``elevation_min_absolute`` whose provenance is the extractor, in the
      epoch the person mapped the category on (``has_first_epoch``).

    ``mapping`` = ``{name, x?, y?, collar, depths: bool, zero_is_absent:
    bool (default True), categories: [{key, max, min, type_max, type_min,
    epoch?, label?}]}``; x / y absent = the row's geometry (``_x``, ``_y``).
    Ids are stable (``<prefix>.<name>…``): importing again updates.
    ``{documents, extractors, units, skipped: [{row, why}]}``."""
    from .nodes.document_node import DocumentNode  # noqa: PLC0415
    from .nodes.extractor_node import ExtractorNode  # noqa: PLC0415
    from .nodes.property_node import PropertyNode  # noqa: PLC0415
    from .nodes.stratigraphic_node import DocumentaryStratigraphicUnit  # noqa: PLC0415
    nf = mapping.get("name")
    xf, yf = mapping.get("x"), mapping.get("y")
    cf = mapping.get("collar")
    depths = bool(mapping.get("depths"))
    zabs = mapping.get("zero_is_absent", True)
    cats = [c for c in mapping.get("categories") or [] if c.get("key")]
    for c in cats:
        if c.get("epoch") and _node(graph, c["epoch"]) is None:
            raise KeyError(f"no epoch {c['epoch']!r} in this graph (category {c['key']})")
    docs, exts, units, skipped = [], [], [], []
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
        ddata = {COLLAR_KEY: collar, "borehole": {"position": [x, y], "crs": crs,
                                                   **{k: r.get(k) for k in mapping.get("keep") or [] if k in r}}}
        if doc is None:
            graph.add_node(DocumentNode(did, name, description=f"Borehole {name}: the interpreted reading of the sounding",
                                        data=ddata))
        else:
            doc.data.update(ddata)
        docs.append(did)
        for c in cats:
            hi = _val(r, c.get("max"), zabs)
            lo = _val(r, c.get("min"), zabs)
            if hi is None and lo is None:
                continue
            dmax, dmin = (hi, lo) if depths else (None, None)
            if depths:
                hi = None if hi is None else collar - hi
                lo = None if lo is None else collar - lo
                if hi is not None and lo is not None and lo > hi:
                    hi, lo = lo, hi
            tmax = r.get(c.get("type_max")) if c.get("type_max") else None
            tmin = r.get(c.get("type_min")) if c.get("type_min") else None
            ck = slug(str(c["key"]))
            xid, uid = f"{did}.{ck}.x", f"{did}.{ck}"
            sp = {"position": [x, y], "crs": crs, "z_max": hi, "z_min": lo,
                  "type_max": (str(tmax).strip() or None) if tmax is not None else None,
                  "type_min": (str(tmin).strip() or None) if tmin is not None else None,
                  "category": c.get("label") or c["key"], "from_collar": depths}
            if depths:
                sp["depth_max"], sp["depth_min"] = dmax, dmin
            ext = _node(graph, xid)
            if ext is None:
                graph.add_node(ExtractorNode(xid, f"{name} · {c.get('label') or c['key']}",
                                             description="A spot height read from the borehole", data={SPOT_KEY: sp}))
            else:
                ext.data[SPOT_KEY] = sp
            add_edge(xid, did, "extracted_from")
            exts.append(xid)
            if _node(graph, uid) is None:
                graph.add_node(DocumentaryStratigraphicUnit(uid, f"{name} {c.get('label') or c['key']}"))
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
    return {"documents": docs, "extractors": exts, "units": units, "skipped": skipped}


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
    "SPOT_KEY", "COLLAR_KEY", "INTERP_KEY", "SURFACE_PROPERTY", "SPOT_TYPES", "SPOT_TYPES_SCHEME",
    "SPOT_TYPES_VERSION", "DEFAULT_ADMITTED", "METHODS", "DEFAULT_TENSION", "spot_type", "provenance", "document_of",
    "spot_heights", "interpolation_of", "interpolations", "evidence_anchor", "epoch_paleosurface",
    "rst_basis", "grid_spec", "interpolate", "sample", "cross_validate", "check_limits", "fill_map",
    "read_ascii_grid", "read_raster", "resample", "write_interpolation", "import_surface", "surface_of",
    "read_table", "guess_categories", "import_boreholes", "render_rules", "evidence_weight",
]
