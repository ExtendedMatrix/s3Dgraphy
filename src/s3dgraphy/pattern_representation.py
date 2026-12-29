"""The representation of a pattern in space — point, areal, volume (MICRO-PT7).

E.D., 7 Dec 2026: «nel momento in cui ho i pattern questi devono avere anche
dei loro proxy specifici… l'areale della città può essere un areale, oppure
può essere rappresentata con un punto… più che un proxy penso a una
**rappresentazione**. Il tempio da lontano è un punto».

The word is «representation» (IT «rappresentazione»), never «proxy»: a proxy
is the geometry of a unit of matter; a pattern is a meaning, and what is drawn
for it is a sign at a distance.

**Three forms, one per distance** (visual rules ``node_styles.
FunctionalUnitNodeGroup.pattern.representation``, 1.6.53): the VOLUME (the
hull in plan of the members' proxies extruded over their heights), the AREAL
(that hull flat) and the POINT (the pattern's icon on its centroid, its name
beside). Which one is drawn depends on the share of the view's diagonal the
pattern fills on the screen (:func:`form_for_share`) — the measure of the
scale from the distance (PT3) and of «Hide when far» (SP6).

**Derived or declared.**

* DERIVED when members have proxies: computed by whoever draws (the Space has
  the proxies in its own frame; :func:`s3dgraphy.functional_cube.cube_view`
  gives the same hull in the graph's frame), never written.
* DECLARED for a pattern with nothing to derive it from (the City, the
  Province): the quale ``footprint`` on the pattern (qualia 1.6.23) — a POINT
  or a POLYGON / MULTIPOLYGON, a WKT literal with its CRS inside, the same
  property and the same ids :mod:`s3dgraphy.gis.footprint` writes for a site,
  so the geometry of a pattern lives where the datamodel already keeps the
  extent of a place, with the ordinary chain for its SOURCE (footprint
  ``has_data_provenance`` → extractor ``extracted_from`` the layer / the
  document). A declared representation wins over the derived one, as a
  declared life wins over the proposed one (PT6).

How it was declared stays on the property: ``data.representation`` =
``{origin: "declared", method}`` with ``method`` one of :data:`METHODS`
(``point`` clicked in the Space, ``gis_layer`` a polygon of a loaded layer,
``sketch`` drawn with the sketch tool, ``other``).

**MICRO-PT8 (E.D., 7 Dec 2026: «Voglio poter creare le geometrie per i nodi
pattern e viceversa mentre studio ad ogni livello di scala. Serve qualche
automatismo se la resa di un sito come un punto nel paesaggio quando è troppo
piccolo»).**

* THE AUTOMATIC POINT (:func:`derived_points`): every pattern has a
  representation from afar. With nothing declared and no member with a
  footprint, the point is DERIVED climbing up: the barycentre of the
  representations (declared or derived) of its sub-patterns and members.
  Nothing has geometry → no point, and :func:`representation_issues` says
  «pattern without a place». A declared one with no source is said too
  («representation without a source»: the source is always asked, PT7 answer 6).
* FROM THE GEOMETRY TO THE PATTERN (:func:`pattern_from_geometry`,
  :func:`patterns_from_features`): a feature, a sketch, a point becomes a new
  pattern whose declared representation it is, its source the layer or the
  sketch; the scale PROPOSED from the size (:func:`scale_from_size`: the
  diagonal of the envelope in metres, visual rules 1.6.54); in bulk, one
  pattern per feature of a layer, named from a field (else the layer's name and
  a number — never a unit number invented).
* REPROJECTION (:func:`in_crs`): a declared representation in another CRS
  than the scene's is reprojected with pyproj (:func:`s3dgraphy.api.reproject_many`);
  EPSG 31700 / 3844 stay one grid (:func:`s3dgraphy.gis.crs.same_grid`).
"""

from __future__ import annotations

import functools
import json
import pathlib
import re
from typing import Any, Dict, List, Optional, Sequence

from .geometry.wkt import WktError, crs_iri, crs_of_iri, wkt_to_polygons, is_polygon_wkt

QUALIA = "footprint"
FORMS = ("volume", "areal", "point")
#: how a representation was declared: a point clicked in the Space (``point``)
#: or on the globe (``globe``, MICRO-PT8), a polygon of a GIS layer
#: (``gis_layer``), the sketch tool (``sketch``), the derived one made
#: declared («Make the derived representation declared», ``derived``), other
#: ``clip`` (MICRO-PT10): an areal cut from two declared areals («Clip with…»,
#: :func:`clip_areals`: the inside and the outside of the walls)
METHODS = ("point", "globe", "gis_layer", "sketch", "derived", "clip", "other")
#: the defaults of the visual rules (1.6.53), used when a rule file lacks them
DEFAULT_RULES: Dict[str, Any] = {"volume_from": 0.25, "areal_from": 0.1, "point_from": 0.03,
                                 "hysteresis": 0.1, "members_min_opacity": 0.15}

_RULES_FILE = pathlib.Path(__file__).resolve().parent / "JSON_config" / "em_visual_rules.json"
_POINT_RE = re.compile(r"^\s*(?:<([^>]*)>\s*)?POINT\s*(Z)?\s*\(\s*([-+0-9.eE]+)\s+([-+0-9.eE]+)"
                       r"(?:\s+([-+0-9.eE]+))?\s*\)\s*$", re.I)


class RepresentationRefused(ValueError):
    """A node that is not a pattern, or a geometry a pattern may not carry."""


# ── the rules ──────────────────────────────────────────────────────────────

@functools.lru_cache(maxsize=1)
def representation_rules() -> Dict[str, Any]:
    """The visual rules' ``pattern.representation`` (the defaults filled in)."""
    try:
        raw = json.loads(_RULES_FILE.read_text(encoding="utf-8"))
        rep = raw["node_styles"]["FunctionalUnitNodeGroup"]["pattern"]["representation"]
    except (OSError, KeyError, ValueError):
        rep = {}
    out = dict(DEFAULT_RULES)
    out.update({k: v for k, v in rep.items() if not k.startswith("_")})
    return out


def form_for_share(share: Optional[float], current: Optional[str] = None,
                   rules: Optional[Dict[str, Any]] = None, *, declared_point: bool = False) -> str:
    """``members`` · ``volume`` · ``areal`` · ``point`` for a pattern whose
    extent fills ``share`` of the view's diagonal on the screen. ``current``
    the form drawn now: a threshold must be passed by ``hysteresis`` (a
    fraction of it) before the form changes, so it does not flicker on it.
    ``share`` None (nothing measurable) → ``point``. ``declared_point``: the
    pattern's representation is a declared POINT, no extent of its own — never
    a volume nor an areal; ``point`` under ``point.declared_point_from`` (its
    sub-patterns have become points first), else ``members``."""
    r = rules or representation_rules()
    if share is None:
        return "point"
    if declared_point:
        lo = float((r.get("point") or {}).get("declared_point_from", 0.015))
        if current == "point":
            lo *= 1 + float(r.get("hysteresis") or 0.0)
        return "point" if share < lo else "members"
    steps = [("members", float(r["volume_from"])), ("volume", float(r["areal_from"])),
             ("areal", float(r["point_from"])), ("point", 0.0)]
    names = [s[0] for s in steps]
    plain = next(name for name, lo in steps if share >= lo)
    if current not in names or current == plain:
        return plain
    h = float(r.get("hysteresis") or 0.0)
    ci, pi = names.index(current), names.index(plain)
    if pi > ci:   # getting smaller: stay while above (threshold of current) × (1 − h)
        lo = steps[ci][1]
        return current if share >= lo * (1 - h) else plain
    # getting larger: stay while under (threshold above current) × (1 + h)
    hi = steps[ci - 1][1]
    return current if share < hi * (1 + h) else plain


def members_opacity(share: Optional[float], rules: Optional[Dict[str, Any]] = None) -> float:
    """The opacity of the members' proxies of a pattern at ``share``: 1 at
    ``volume_from`` and above, ``members_min_opacity`` at ``areal_from``,
    linear between, 0 under ``areal_from``."""
    r = rules or representation_rules()
    if share is None:
        return 0.0
    hi, lo, mn = float(r["volume_from"]), float(r["areal_from"]), float(r["members_min_opacity"])
    if share >= hi:
        return 1.0
    if share < lo:
        return 0.0
    return round(mn + (1 - mn) * (share - lo) / (hi - lo), 3)


# ── the geometry ───────────────────────────────────────────────────────────

def parse_point(literal: str) -> Optional[Dict[str, Any]]:
    """``{crs, point: [x, y] | [x, y, z]}`` of a ``<CRS> POINT (x y)`` literal, else None."""
    m = _POINT_RE.match(literal or "")
    if not m:
        return None
    iri, z, x, y, zz = m.groups()
    if z and zz is None:
        return None
    pt = [float(x), float(y)] + ([float(zz)] if zz is not None else [])
    return {"crs": crs_of_iri(iri), "point": pt}


def point_to_wkt(point: Sequence[float], crs: Optional[str] = None) -> str:
    """``<CRS IRI> POINT (x y)`` or ``POINT Z (x y z)``."""
    from .geometry.wkt import _num  # noqa: PLC0415 — the same number writing
    if len(point) not in (2, 3):
        raise WktError(f"a point is two or three numbers, got {list(point)!r}")
    body = " ".join(_num(float(v)) for v in point)
    return f"<{crs_iri(crs)}> POINT{' Z' if len(point) == 3 else ''} ({body})"


def read_geometry(literal: str) -> Dict[str, Any]:
    """``{form: point|areal, crs, point | polygons, centroid}`` of a declared
    representation's literal. Raises :class:`WktError` on anything else."""
    p = parse_point(literal)
    if p is not None:
        return {"form": "point", "crs": p["crs"], "point": p["point"], "centroid": p["point"][:2]}
    crs, shape, polys = wkt_to_polygons(literal)
    pts = [q for poly in polys for q in (poly[0][:-1] if len(poly[0]) > 1 and poly[0][0] == poly[0][-1] else poly[0])]
    c = [sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)] if pts else None
    return {"form": "areal", "crs": crs, "shape": shape, "polygons": polys,
            "centroid": [round(c[0], 3), round(c[1], 3)] if c else None}


# ── who may carry one ──────────────────────────────────────────────────────

def _is_pattern(node: Any) -> bool:
    return getattr(node, "node_type", None) == "FunctionalUnitNodeGroup"


def allowed_forms(node: Any) -> List[str]:
    """The WKT shapes the datamodel lets ``node`` carry as a footprint
    (``applies_to[].forms``; absent → POLYGON, MULTIPOLYGON); [] when refused."""
    from .gis.footprint import _class_names, _matches, footprint_rule, footprint_verdict  # noqa: PLC0415
    if not footprint_verdict(node)["ok"]:
        return []
    names = _class_names(node)
    for e in footprint_rule()["applies_to"]:
        if _matches(node, e, names):
            return list(e.get("forms") or ["POLYGON", "MULTIPOLYGON"])
    return []


# ── read ───────────────────────────────────────────────────────────────────

def _out(graph: Any, nid: str, edge_type: str) -> List[str]:
    return [e.edge_target for e in graph.edges if e.edge_source == nid and e.edge_type == edge_type]


def _footprint_property(graph: Any, fu_id: str) -> Optional[Any]:
    for pid in _out(graph, fu_id, "has_property"):
        p = graph.find_node_by_id(pid)
        if p is None:
            continue
        kind = (getattr(p, "data", None) or {}).get("property_type") or getattr(p, "property_type", None) or p.name
        if kind == QUALIA:
            return p
    return None


def _sources_of(graph: Any, prop_id: str) -> List[Dict[str, Any]]:
    """Every source of the property's chain (MICRO-PT10: an areal clipped from
    two cites the sources of both), in edge order: ``[{id, name, type, extractor}]``."""
    out: List[Dict[str, Any]] = []
    for xid in _out(graph, prop_id, "has_data_provenance"):
        for sid in _out(graph, xid, "extracted_from"):
            s = graph.find_node_by_id(sid)
            if s is not None and all(o["id"] != sid for o in out):
                out.append({"id": sid, "name": str(getattr(s, "name", "") or sid),
                            "type": getattr(s, "node_type", None), "extractor": xid})
    return out


def _source_of(graph: Any, prop_id: str) -> Optional[Dict[str, Any]]:
    """The first source of the property's chain: extractor → what it was extracted from."""
    for xid in _out(graph, prop_id, "has_data_provenance"):
        for sid in _out(graph, xid, "extracted_from"):
            s = graph.find_node_by_id(sid)
            if s is not None:
                return {"id": sid, "name": str(getattr(s, "name", "") or sid),
                        "type": getattr(s, "node_type", None), "extractor": xid}
        x = graph.find_node_by_id(xid)
        if x is not None:
            return {"id": xid, "name": str(getattr(x, "name", "") or xid), "type": "extractor", "extractor": xid}
    return None


def declared(graph: Any, fu_id: str) -> Optional[Dict[str, Any]]:
    """The DECLARED representation of a pattern, or None:
    ``{form, crs, wkt, point | polygons, centroid, property_id, method, source,
    sources}`` (``source`` ``{id, name, type, extractor}`` or None, the first;
    ``sources`` all of them, MICRO-PT10). An areal may have HOLES (a POLYGON
    with several rings, the outer first) and several parts (MULTIPOLYGON):
    ``polygons`` keeps them. An unreadable literal answers ``{form: None,
    error}`` rather than vanishing."""
    p = _footprint_property(graph, fu_id)
    if p is None:
        return None
    wkt = getattr(p, "value", None) or (getattr(p, "data", None) or {}).get("value")
    rep = (getattr(p, "data", None) or {}).get("representation") or {}
    base = {"property_id": p.node_id, "wkt": wkt, "method": rep.get("method"),
            "source": _source_of(graph, p.node_id), "sources": _sources_of(graph, p.node_id)}
    try:
        return {**read_geometry(str(wkt or "")), **base}
    except WktError as exc:
        return {"form": None, "error": str(exc), **base}


def representation(graph: Any, fu_id: str) -> Dict[str, Any]:
    """``{mode: declared|derived|none, declared, units}`` — ``units`` the ids
    of the units (recursively, the sub-patterns' too) a derived one is the
    hull of; ``derived`` means only that there are units to derive it from:
    whether they have proxies is the drawer's to see (the files)."""
    from . import functional_units as FU  # noqa: PLC0415
    d = declared(graph, fu_id)
    units = FU.members(graph, fu_id, recursive=True)
    mode = "declared" if d and d.get("form") else ("derived" if units else "none")
    return {"mode": mode, "declared": d, "units": units}


def representations(graph: Any) -> Dict[str, Dict[str, Any]]:
    """:func:`representation` of every pattern of the graph."""
    return {n.node_id: representation(graph, n.node_id) for n in graph.nodes if _is_pattern(n)}


# ── write ──────────────────────────────────────────────────────────────────

def write_declared(graph: Any, fu_id: str, geometry: str, *, method: str = "other",
                   source: Optional[str] = None, crs: Optional[str] = None,
                   feature: Any = None, feature_key: Optional[str] = None,
                   author: Optional[str] = None, note: str = "",
                   sources: Sequence[str] = (), details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Declare (or re-declare) the representation of a pattern.

    ``geometry`` a WKT literal — ``<CRS> POINT (x y)`` or a POLYGON /
    MULTIPOLYGON (the CRS inside; ``crs`` overrides it when given).
    ``source`` the id of what it comes from (a GIS layer resource, a
    document): the chain footprint → extractor → source. ``feature`` /
    ``feature_key`` name the feature of the layer. The property and the
    extractor have the ids of :func:`s3dgraphy.gis.footprint.footprint_ids`.
    A POLYGON may have holes (several rings, the outer first: the suburb as
    the ring outside the walls) and a MULTIPOLYGON several parts; both are
    kept as written (MICRO-PT10). ``sources`` more sources besides ``source``
    (an areal clipped from two cites the sources of both); ``details`` kept
    beside ``method`` in ``data.representation``.

    Refuses (:class:`RepresentationRefused`) a node that is not a pattern and
    a shape the datamodel does not admit for it."""
    from .gis.footprint import footprint_ids, write_footprint  # noqa: PLC0415
    from .nodes.property_node import PropertyNode  # noqa: PLC0415
    node = graph.find_node_by_id(fu_id)
    if node is None:
        raise KeyError(f"no node {fu_id!r} in the graph")
    if not _is_pattern(node):
        raise RepresentationRefused(f"{getattr(node, 'name', fu_id)!s} is not a pattern "
                                    f"(FunctionalUnitNodeGroup): a unit's geometry is its proxy")
    if method not in METHODS:
        raise RepresentationRefused(f"method {method!r}: one of {', '.join(METHODS)}")
    forms = allowed_forms(node)
    every = [x for x in ([source] if source else []) + list(sources or ()) if x]
    for x in every:
        if graph.find_node_by_id(x) is None:
            raise KeyError(f"the source {x!r} is not a node of this graph")
    layer = source
    source = citable_source(graph, source)
    cited: List[str] = []
    for x in [source] + [citable_source(graph, y) for y in (sources or ()) if y]:
        if x and x not in cited:
            cited.append(x)
    pt = parse_point(geometry) if isinstance(geometry, str) else None
    if pt is not None:
        if "POINT" not in forms:
            raise RepresentationRefused("the datamodel admits no POINT footprint here (qualia footprint applies_to forms)")
        wkt = point_to_wkt(pt["point"], crs or pt["crs"])
        ids = footprint_ids(fu_id)
        prop = graph.find_node_by_id(ids["property_id"])
        if prop is None:
            prop = PropertyNode(ids["property_id"], QUALIA, description="", value=wkt, property_type=QUALIA,
                                data={"property_type": QUALIA, "value": wkt})
            graph.add_node(prop)
        else:
            prop.value = wkt
            if not isinstance(getattr(prop, "data", None), dict):
                prop.data = {}
            prop.data.update({"property_type": QUALIA, "value": wkt})
        eid = f"{fu_id}__has_property__{prop.node_id}"
        if graph.find_edge_by_id(eid) is None:
            graph.add_edge(eid, fu_id, prop.node_id, "has_property")
        for c in cited:
            _chain(graph, prop.node_id, ids["extractor_id"], c, method, author, note)
        out = {"property_id": prop.node_id, "extractor_id": ids["extractor_id"] if cited else None,
               "wkt": wkt, "form": "point"}
    else:
        if not isinstance(geometry, str) or not is_polygon_wkt(geometry):
            raise RepresentationRefused("a representation is a WKT POINT or POLYGON / MULTIPOLYGON literal")
        got = write_footprint(graph, node, geometry, crs, sources=cited,
                              layer=layer if method == "gis_layer" else None,
                              feature_key=feature_key, feature=feature,
                              extractor_name="D.representation",
                              method="gis_analysis" if method == "gis_layer" else "drawing_measurement",
                              note=note or "The representation of the pattern, declared", author=author)
        out = {"property_id": got["property_id"], "extractor_id": got["extractor_id"], "wkt": got["wkt"],
               "form": "areal", "simplified": got.get("simplified")}
    prop = graph.find_node_by_id(out["property_id"])
    prop.data["representation"] = {"origin": "declared", "method": method, **(details or {})}
    return out


def citable_source(graph: Any, source: Optional[str]) -> Optional[str]:
    """What the chain may CITE for ``source`` (MICRO-PT8). A document is cited
    as it is; a GIS layer is a RESOURCE, and ``extracted_from`` deliberately
    does not take one (connections datamodel, extracted_from ``_comment``: a
    file is not a source — the edge degraded to ``generic_connection`` and the
    source read back was the extractor, PT7's bench): the resource is PROMOTED
    as the annotations do (:func:`s3dgraphy.annotation.paradata._source_document`
    — the document that ``has_linked_resource`` it, else one minted beside it
    with a stable id, the layer's name). None → None; an id not in the graph is
    the caller's error."""
    if not source:
        return source
    node = graph.find_node_by_id(source)
    from .nodes.resource_file_node import ResourceFileNode  # noqa: PLC0415
    from .nodes.resource_node import ResourceNode  # noqa: PLC0415
    if not isinstance(node, (ResourceNode, ResourceFileNode)):
        return source
    for e in graph.edges:
        if e.edge_type == "has_linked_resource" and e.edge_target == source:
            d = graph.find_node_by_id(e.edge_source)
            if d is not None and getattr(d, "node_type", None) == "document":
                return e.edge_source
    from .annotation.paradata import AnnotationParadataResult, _source_document  # noqa: PLC0415
    res = AnnotationParadataResult(region_id="", property_id="", extractor_id="", image_id=source, target_unit_id=None)
    return _source_document(graph, source, node, res) or source


def _chain(graph: Any, pid: str, xid: str, source: Optional[str], method: str,
           author: Optional[str], note: str) -> None:
    """The point's chain, only when it has a source (a point clicked in the
    Space may have none: then nothing is invented)."""
    from .nodes.extractor_node import ExtractorNode  # noqa: PLC0415
    if not source:
        return
    ext = graph.find_node_by_id(xid)
    if ext is None:
        ext = ExtractorNode(xid, "D.representation", description=note or "The point of the pattern, declared",
                            data={"extractor_type": "drawing_measurement"})
        graph.add_node(ext)
    if author:
        from .data_to_nodes import set_author  # noqa: PLC0415
        set_author(graph, ext, author, replace=True)
    e2 = f"{pid}__has_data_provenance__{xid}"
    if graph.find_edge_by_id(e2) is None:
        graph.add_edge(e2, pid, xid, "has_data_provenance")
    e3 = f"{xid}__extracted_from__{source}"
    if graph.find_edge_by_id(e3) is None:
        graph.add_edge(e3, xid, source, "extracted_from")


def remove_declared(graph: Any, fu_id: str) -> bool:
    """Take the declared representation away (the property, its edge, its
    extractor when nothing else uses it). False when there was none."""
    p = _footprint_property(graph, fu_id)
    if p is None:
        return False
    xids = _out(graph, p.node_id, "has_data_provenance")
    for e in [e for e in graph.edges if p.node_id in (e.edge_source, e.edge_target)]:
        graph.remove_edge(e.edge_id)
    graph.remove_node(p.node_id)
    for xid in xids:
        if not any(e.edge_target == xid and e.edge_type == "has_data_provenance" for e in graph.edges):
            for e in [e for e in graph.edges if xid in (e.edge_source, e.edge_target)]:
                graph.remove_edge(e.edge_id)
            if graph.find_node_by_id(xid) is not None:
                graph.remove_node(xid)
    return True


# ── MICRO-PT8 · the size, the scale it proposes ──────────────────────────────

#: the defaults of visual rules 1.6.54 ``representation.scale_from_size``
#: (1.6.56, MICRO-PT10: ``settlement`` up to 5000 m, between complex and territory)
DEFAULT_SCALE_BOUNDS = (("component", 5.0), ("room", 30.0), ("building", 150.0),
                        ("complex", 1000.0), ("settlement", 5000.0), ("territory", 30000.0))


def _is_geographic(crs: Optional[str]) -> bool:
    return str(crs or "").upper() in ("EPSG:4326", "EPSG:4258", "EPSG:4269", "CRS84", "OGC:CRS84")


def extent_m(geometry: Any) -> Optional[float]:
    """The diagonal, in metres, of the envelope of a declared literal (or of a
    :func:`read_geometry` dict). A point → 0. A geographic CRS is measured on the
    sphere (equirectangular, enough for a proposal); a projected one is taken as
    metres. None when unreadable."""
    import math  # noqa: PLC0415
    try:
        g = read_geometry(geometry) if isinstance(geometry, str) else geometry
    except WktError:
        return None
    if not g or g.get("form") == "point":
        return 0.0 if g else None
    pts = [q for poly in g.get("polygons") or [] for q in poly[0]]
    if not pts:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    dx, dy = max(xs) - min(xs), max(ys) - min(ys)
    if _is_geographic(g.get("crs")):
        lat = math.radians((max(ys) + min(ys)) / 2)
        dx, dy = dx * 111320.0 * math.cos(lat), dy * 110540.0
    return math.hypot(dx, dy)


def scale_from_size(diag_m: Optional[float], rules: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """The scale a geometry of this size PROPOSES (never imposes): the first
    scale whose upper bound holds the diagonal; above the last, «region». None
    for a point (no extent) or an unknown size."""
    if diag_m is None or diag_m <= 0:
        return None
    r = (rules or representation_rules()).get("scale_from_size") or {}
    bounds = [(str(a), float(b)) for a, b in (r.get("bounds") or DEFAULT_SCALE_BOUNDS)]
    for scale, top in bounds:
        if diag_m <= top:
            return scale
    return str(r.get("above") or "region")


# ── MICRO-PT8 · reprojection ─────────────────────────────────────────────────

def _epsg(crs: Optional[str]) -> Optional[int]:
    m = re.fullmatch(r"(?i)\s*epsg:(\d+)\s*", str(crs or ""))
    return int(m.group(1)) if m else None


def in_crs(geom: Dict[str, Any], crs: Optional[str]) -> Dict[str, Any]:
    """A :func:`declared` / :func:`read_geometry` dict carried into ``crs``:
    the same dict when it is already there (or one grid with it, EPSG 31700 ↔
    3844), else reprojected with pyproj — ``{…, crs, point | polygons,
    centroid, reprojected_from}``. ``{…, error}`` when it cannot be (no pyproj,
    a CRS that is not EPSG, a local frame)."""
    from .gis.crs import same_grid  # noqa: PLC0415
    if not geom or not geom.get("form") or not crs:
        return geom
    src = geom.get("crs")
    if same_grid(src, crs) or str(src or "").upper() == str(crs).upper():
        return geom
    a, b = _epsg(src), _epsg(crs)
    if a is None or b is None:
        return {**geom, "error": f"cannot reproject {src} → {crs}: not an EPSG code"}
    from . import api  # noqa: PLC0415
    try:
        nd = 9 if _is_geographic(crs) else 3  # degrees need more digits than metres

        def rd(v: float) -> float:
            return round(v, nd)
        if geom["form"] == "point":
            p = geom["point"]
            (x, y), = api.reproject_many([(p[0], p[1])], a, b)
            pt = [rd(x), rd(y)] + list(p[2:])
            return {**geom, "crs": crs, "point": pt, "centroid": pt[:2], "reprojected_from": src}
        polys = []
        for poly in geom.get("polygons") or []:
            rings = []
            for ring in poly:
                xy = api.reproject_many([(q[0], q[1]) for q in ring], a, b)
                rings.append([[rd(x), rd(y)] + list(q[2:]) for (x, y), q in zip(xy, ring)])
            polys.append(rings)
        pts = [q for poly in polys for q in poly[0]]
        c = [rd(sum(q[0] for q in pts) / len(pts)), rd(sum(q[1] for q in pts) / len(pts))] if pts else None
        return {**geom, "crs": crs, "polygons": polys, "centroid": c, "reprojected_from": src}
    except Exception as exc:  # noqa: BLE001 — pyproj missing, out of domain
        return {**geom, "error": f"cannot reproject {src} → {crs}: {exc}"}


# ── MICRO-PT8 · the automatic point ──────────────────────────────────────────

def _diag(pts: Sequence[Sequence[float]], crs: Optional[str]) -> float:
    import math  # noqa: PLC0415
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    dx, dy = max(xs) - min(xs), max(ys) - min(ys)
    if _is_geographic(crs):
        lat = math.radians((max(ys) + min(ys)) / 2)
        dx, dy = dx * 111320.0 * math.cos(lat), dy * 110540.0
    return math.hypot(dx, dy)


def derived_points(graph: Any, *, crs: Optional[str] = None,
                   footprints: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Dict[str, Any]]:
    """The point every pattern has from afar when it declares nothing:
    ``{fu_id: {point: [x, y], crs, from: [ids], rule: "barycentre", envelope,
    bbox, extent_m}}`` — the barycentre (each one counts once) of the
    representations of its sub-patterns (declared, else their own derived
    point, recursively) and of its DIRECT members' footprints
    (:func:`s3dgraphy.functional_cube.unit_footprints`, their own footprint
    property, or the proxy's when ``footprints`` carries it). A pattern that
    DECLARES a representation is not here (the declared wins); one under which
    nothing has geometry is not here either («without a place»,
    :func:`representation_issues`). Centres in another CRS than the first met
    (or ``crs``) are reprojected, skipped when they cannot be.

    THE DERIVED ENVELOPE (MICRO-PT10, E.D. «sì» to PT8's question): ``envelope``
    the convex hull in plan (an open ring, counter-clockwise; fewer than three
    vertices when the places are one or two points) of EVERYTHING the pattern
    leans on, climbing up as the point does — the declared areals of its
    sub-patterns (every vertex of their outer rings), their declared points,
    the envelopes of the sub-patterns whose representation is derived, and its
    direct members' footprints; ``bbox`` ``[minx, miny, maxx, maxy]`` and
    ``extent_m`` (its diagonal in metres) of the same. A drawer that has the
    members' proxies in its own frame takes the union of this envelope and of
    their hull."""
    from . import functional_units as FU  # noqa: PLC0415
    from .functional_cube import unit_footprints  # noqa: PLC0415
    fps = footprints if footprints is not None else unit_footprints(graph)
    pats = [n.node_id for n in graph.nodes if _is_pattern(n)]
    target: List[Optional[str]] = [crs]
    memo: Dict[str, Optional[Dict[str, Any]]] = {}

    def in_target(geom: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if not geom or not geom.get("form") or geom.get("centroid") is None:
            return None
        if target[0] is None:
            target[0] = geom.get("crs")
        g2 = in_crs(geom, target[0])
        return None if g2.get("error") else g2

    def centre_of(geom: Dict[str, Any]) -> Optional[List[float]]:
        g2 = in_target(geom)
        return None if g2 is None else list(g2["centroid"][:2])

    def places_of(geom: Dict[str, Any]) -> List[List[float]]:
        """the vertices of a geometry's outer rings (a point: itself), in the target CRS"""
        g2 = in_target(geom)
        if g2 is None:
            return []
        if g2.get("form") == "point":
            return [list(g2["point"][:2])]
        return [list(q[:2]) for poly in g2.get("polygons") or [] for q in (poly[0] if poly else [])]

    def point_of(fid: str, path: frozenset) -> Optional[Dict[str, Any]]:
        if fid in memo:
            return memo[fid]
        d = declared(graph, fid)
        if d and d.get("form"):
            c = centre_of(d)
            return {"point": c, "crs": target[0], "declared": True, "places": places_of(d)} if c else None
        centres: List[List[float]] = []
        places: List[List[float]] = []
        used: List[str] = []
        for c in FU.children(graph, fid):
            if c in path:
                continue
            sub = point_of(c, path | {c})
            if sub and sub.get("point"):
                centres.append(sub["point"])
                places.extend(sub.get("places") or [sub["point"]])
                used.append(c)
        for m in FU.members(graph, fid):
            node = graph.find_node_by_id(m)
            if FU.is_functional_unit(node):
                continue
            fp = fps.get(m)
            if not fp or not fp.get("rings"):
                continue
            pts = [p for r in fp["rings"] for p in r]
            if not pts:
                continue
            g = {"form": "areal", "crs": fp.get("crs"),
                 "polygons": [[r] for r in fp["rings"]],
                 "centroid": [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]}
            c = centre_of(g)
            if c:
                centres.append(c)
                places.extend(places_of(g))
                used.append(m)
        out = None
        if centres:
            from .gis.site import plan_hull  # noqa: PLC0415
            env = [[round(q[0], 3), round(q[1], 3)] for q in plan_hull(places)] if places else []
            out = {"point": [round(sum(c[0] for c in centres) / len(centres), 3),
                             round(sum(c[1] for c in centres) / len(centres), 3)],
                   "crs": target[0], "from": used, "rule": "barycentre",
                   "envelope": env,
                   "bbox": ([min(q[0] for q in env), min(q[1] for q in env),
                             max(q[0] for q in env), max(q[1] for q in env)] if env else None),
                   "extent_m": round(_diag(env, target[0]), 2) if env else None,
                   "places": places}
        memo[fid] = out
        return out

    result: Dict[str, Dict[str, Any]] = {}
    for fid in pats:
        p = point_of(fid, frozenset({fid}))
        if p and not p.get("declared"):
            result[fid] = {k: v for k, v in p.items() if k != "places"}
    return result


def representation_issues(graph: Any, *, lang: str = "en",
                          derived: Optional[Dict[str, Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """The warnings of the representations (MICRO-PT8), for the panel:
    ``[{id, node, kind, text}]`` — ``no_source`` a DECLARED representation
    with no source (the source is always asked; empty is allowed, and said);
    ``no_place`` a pattern with nothing declared, no derived point and no unit
    under it at all (whatever may draw it: nothing can)."""
    from . import functional_units as FU  # noqa: PLC0415
    it = str(lang or "en").lower().startswith("it")
    der = derived_points(graph) if derived is None else derived
    out: List[Dict[str, Any]] = []
    for n in graph.nodes:
        if not _is_pattern(n):
            continue
        d = declared(graph, n.node_id)
        name = str(getattr(n, "name", "") or n.node_id)
        if d and d.get("form"):
            if not d.get("source"):
                out.append({"id": f"representation:no_source:{n.node_id}", "node": n.node_id, "kind": "no_source",
                            "text": (f"«{name}»: rappresentazione senza fonte" if it
                                     else f"«{name}»: representation without a source")})
            continue
        if n.node_id in der or FU.members(graph, n.node_id, recursive=True):
            continue
        out.append({"id": f"representation:no_place:{n.node_id}", "node": n.node_id, "kind": "no_place",
                    "text": (f"«{name}»: pattern senza luogo (nessuna rappresentazione, niente sotto con una geometria)" if it
                             else f"«{name}»: pattern without a place (no representation, nothing under it with a geometry)")})
    return out


def declare_derived(graph: Any, fu_id: str, geometry: str, *, source: Optional[str] = None,
                    author: Optional[str] = None) -> Dict[str, Any]:
    """«Make the derived representation declared»: the hull (or the
    barycentre) the drawer derived becomes the declared one, ``method``
    ``derived``, with its source — as «Accept the proposed life» (PT6). When
    ``geometry`` is empty the derived POINT of :func:`derived_points` is used."""
    if not geometry:
        p = derived_points(graph).get(fu_id)
        if not p or not p.get("point"):
            raise RepresentationRefused("nothing derived for this pattern: no sub-pattern nor member with a geometry")
        geometry = point_to_wkt(p["point"], p.get("crs"))
    return write_declared(graph, fu_id, geometry, method="derived", source=source, author=author,
                          note="The derived representation of the pattern, made declared")


# ── MICRO-PT10 · the status of the representation, explicit ─────────────────
#
# E.D., 7 Dec 2026: «mi serve che sia esplicito se il nodo NON ha
# visualizzazione di qualche tipo personalizzata o se si appoggia a geometrie
# degli elementi che contiene. Ad esempio posso disegnare l'estensione della
# città». Three statuses, always said in words and with a sign (visual rules
# 1.6.56 ``representation.status``).

#: the three statuses of a pattern's representation
STATUSES = ("declared", "derived", "none")

_STATUS_TEXT = {
    "en": {"declared": "Declared representation: {form} of its own, source {src}",
           "declared_no_source": "Declared representation: {form} of its own, WITHOUT A SOURCE",
           "derived": "Derived representation: no geometry of its own, it leans on {what}",
           "none": "No representation: pattern without a place (nothing of its own, nothing under it to derive one from)",
           "point": "a point", "areal": "an areal", "patterns": "{n} sub-pattern(s)", "units": "{n} member(s)",
           "and": " and "},
    "it": {"declared": "Rappresentazione dichiarata: {form} proprio, fonte {src}",
           "declared_no_source": "Rappresentazione dichiarata: {form} proprio, SENZA FONTE",
           "derived": "Rappresentazione ricavata: nessuna geometria propria, si appoggia a {what}",
           "none": "Nessuna rappresentazione: pattern senza luogo (niente di proprio, niente sotto da cui ricavarla)",
           "point": "un punto", "areal": "un areale", "patterns": "{n} sotto-pattern", "units": "{n} membri",
           "and": " e "},
}


def representation_statuses(graph: Any, *, lang: str = "en") -> Dict[str, Dict[str, Any]]:
    """The STATUS of every pattern's representation — ``{fu_id: {status, form,
    source, sources, warning, from, n, n_patterns, n_units, text}}``:

    * ``declared`` — a point or an areal of its own (the quale ``footprint``):
      ``form`` point / areal, ``source`` its first source ``{id, name, type}``
      (None → ``warning`` ``no_source``, «without a source»), ``sources`` all;
    * ``derived`` — nothing of its own; it leans on what it contains: ``from``
      the ids of its DIRECT sub-patterns that have a place (declared or derived)
      and of its DIRECT members (units: whoever draws sees their proxies — the
      library does not, so a member counts as a place, the rule of PT7), ``n``
      how many, ``n_patterns`` / ``n_units`` of which;
    * ``none`` — neither its own nor derivable: no sub-pattern with a place and
      no member («pattern without a place», :func:`representation_issues`).

    ``text`` the status in words (``lang`` en / it). A declared one that cannot
    be read (``form`` None, an unreadable literal) is ``declared`` with
    ``warning`` ``unreadable``: it is there, and has to be corrected."""
    from . import functional_units as FU  # noqa: PLC0415
    T = _STATUS_TEXT["it" if str(lang or "en").lower().startswith("it") else "en"]
    pats = [n for n in graph.nodes if _is_pattern(n)]
    memo: Dict[str, Dict[str, Any]] = {}

    def status_of(fid: str, path: frozenset) -> Dict[str, Any]:
        if fid in memo:
            return memo[fid]
        d = declared(graph, fid)
        if d is not None:
            src = d.get("source")
            warning = "unreadable" if not d.get("form") else (None if src else "no_source")
            form = d.get("form")
            if src:
                text = T["declared"].format(form=T.get(form or "", form or "?"), src=f"«{src['name']}»")
            else:
                text = T["declared_no_source"].format(form=T.get(form or "", form or "?"))
            out = {"status": "declared", "form": form,
                   "source": {k: src[k] for k in ("id", "name", "type")} if src else None,
                   "sources": [{k: x[k] for k in ("id", "name", "type")} for x in d.get("sources") or []],
                   "warning": warning, "from": [], "n": 0, "n_patterns": 0, "n_units": 0, "text": text}
            memo[fid] = out
            return out
        subs = [c for c in FU.children(graph, fid)
                if c not in path and status_of(c, path | {c})["status"] != "none"]
        units = [m for m in FU.members(graph, fid)]
        if subs or units:
            what = T["and"].join(x for x in (T["patterns"].format(n=len(subs)) if subs else "",
                                             T["units"].format(n=len(units)) if units else "") if x)
            out = {"status": "derived", "form": None, "source": None, "sources": [], "warning": None,
                   "from": subs + units, "n": len(subs) + len(units),
                   "n_patterns": len(subs), "n_units": len(units),
                   "text": T["derived"].format(what=what)}
        else:
            out = {"status": "none", "form": None, "source": None, "sources": [], "warning": None,
                   "from": [], "n": 0, "n_patterns": 0, "n_units": 0, "text": T["none"]}
        memo[fid] = out
        return out

    return {n.node_id: status_of(n.node_id, frozenset({n.node_id})) for n in pats}


def representation_status(graph: Any, fu_id: str, *, lang: str = "en") -> Dict[str, Any]:
    """:func:`representation_statuses` of one pattern."""
    node = graph.find_node_by_id(fu_id)
    if node is None:
        raise KeyError(f"no node {fu_id!r} in the graph")
    if not _is_pattern(node):
        raise RepresentationRefused(f"{fu_id} is not a pattern")
    return representation_statuses(graph, lang=lang)[fu_id]


def remove_own(graph: Any, fu_id: str) -> Optional[Dict[str, Any]]:
    """«Remove its own → back to derived»: the pattern's declared
    representation (the ``footprint`` property, its edge, its extractor when
    nothing else uses it) is taken away, and WHAT WAS REMOVED is answered so a
    client can undo it — ``{property_id, wkt, form, method, sources: [ids],
    status}`` with ``status`` the pattern's status after (derived, or none);
    None when it had nothing of its own. The sources themselves (documents,
    layers) stay."""
    d = declared(graph, fu_id)
    if d is None:
        return None
    removed = {"property_id": d.get("property_id"), "wkt": d.get("wkt"), "form": d.get("form"),
               "method": d.get("method"), "sources": [x["id"] for x in d.get("sources") or []]}
    remove_declared(graph, fu_id)
    removed["status"] = representation_status(graph, fu_id)["status"]
    return removed


# ── MICRO-PT10 · the inside and the outside (the walls) ─────────────────────

def _shapely():
    try:
        import shapely  # noqa: PLC0415
        from shapely import geometry as sg  # noqa: PLC0415
    except ImportError as exc:  # pragma: no cover — the extra is missing
        from .api import MissingDependency  # noqa: PLC0415
        raise MissingDependency("clipping two areals needs shapely: pip install 's3dgraphy[geo]'") from exc
    return shapely, sg


def _to_shape(polygons: List[Any]):
    _, sg = _shapely()
    parts = []
    for poly in polygons:
        if not poly:
            continue
        shell = [tuple(q[:2]) for q in poly[0]]
        holes = [[tuple(q[:2]) for q in r] for r in poly[1:]]
        parts.append(sg.Polygon(shell, holes))
    shape = sg.MultiPolygon(parts) if len(parts) > 1 else parts[0]
    return shape if shape.is_valid else shape.buffer(0)


def _from_shape(shape) -> List[Any]:
    """polygons (each its rings, the outer first, closed) of a shapely result;
    lines and points of a collection are dropped."""
    out: List[Any] = []
    geoms = getattr(shape, "geoms", None)
    for g in (list(geoms) if geoms is not None else [shape]):
        if g.is_empty:
            continue
        if g.geom_type == "Polygon":
            out.append([[[round(x, 3), round(y, 3)] for x, y, *_ in g.exterior.coords]]
                       + [[[round(x, 3), round(y, 3)] for x, y, *_ in r.coords] for r in g.interiors])
        elif g.geom_type in ("MultiPolygon", "GeometryCollection"):
            out.extend(_from_shape(g))
    return out


def clip_areals(graph: Any, a_id: str, b_id: str, *, write: bool = False,
                inside_name: Optional[str] = None, outside_name: Optional[str] = None,
                parent: Optional[str] = "a", scale: Optional[str] = None,
                author: Optional[str] = None, epoch: Optional[str] = None) -> Dict[str, Any]:
    """«Clip with…»: from two DECLARED areals — ``a`` the city, ``b`` the
    circuit of the walls — the INSIDE (a ∩ b, intra moenia) and the OUTSIDE
    (a − b, extra moenia: a polygon with a hole when b lies within a) as new
    areals (MICRO-PT10, E.D. 7 Dec 2026). ``b`` is carried into ``a``'s CRS
    when it was declared in another one. Needs shapely (the ``geo`` extra):
    :class:`s3dgraphy.api.MissingDependency` otherwise.

    By default NOTHING IS WRITTEN [scelta PT10]: the two areals are answered
    for the caller to write where it chooses (a new pattern, the
    representation of an existing one: :func:`write_declared` with
    ``method="clip"`` and ``sources`` the answer's). With ``write=True`` each
    non-empty one becomes the declared representation of a NEW pattern
    (``inside_name`` / ``outside_name``, default «<a> intra» / «<a> extra»;
    ``scale`` default a's), inside ``parent`` (default ``"a"``: the city holds
    both; None: no container), method ``clip``, citing as its sources the
    sources of BOTH starting areals; ``data.representation.clip`` says the
    operation and the two patterns. ``epoch`` (MICRO-PT13, E.D. 8 Dec 2026:
    the dialog asks the FIRST EPOCH, proposing the one of the walls — the
    pattern one clips with) is the first epoch of both new patterns.

    Refuses (:class:`RepresentationRefused`) a pattern without a declared
    AREAL (a point has no inside). Returns ``{a, b, crs, sources, inside,
    outside, written}`` — ``inside`` / ``outside`` ``{operation, wkt,
    polygons, area, empty}`` (``wkt`` None and ``empty`` True when nothing is
    left; ``area`` in the CRS's square units); ``written`` None, or ``{inside,
    outside}`` the :func:`pattern_from_geometry` answers (None for an empty one)."""
    from .geometry.wkt import polygon_to_wkt  # noqa: PLC0415
    da, db = declared(graph, a_id), declared(graph, b_id)
    for fid, d in ((a_id, da), (b_id, db)):
        node = graph.find_node_by_id(fid)
        if node is None:
            raise KeyError(f"no node {fid!r} in the graph")
        if not _is_pattern(node):
            raise RepresentationRefused(f"{fid} is not a pattern")
        if not d or d.get("form") != "areal":
            raise RepresentationRefused(
                f"«{getattr(node, 'name', fid)}» has no declared AREAL "
                f"({'a point' if d and d.get('form') == 'point' else 'nothing'} of its own): "
                "draw its extent first")
    crs = da.get("crs")
    if db.get("crs") != crs:
        db = in_crs(db, crs)
        if db.get("error"):
            raise RepresentationRefused(db["error"])
    A, B = _to_shape(da["polygons"]), _to_shape(db["polygons"])
    sources: List[str] = []
    for x in (da.get("sources") or []) + (db.get("sources") or []):
        if x["id"] not in sources:
            sources.append(x["id"])

    def part(op: str, shape) -> Dict[str, Any]:
        polys = _from_shape(shape)
        return {"operation": op, "polygons": polys,
                "wkt": polygon_to_wkt(polys, crs, z=False, max_vertices=None) if polys else None,
                "area": round(float(shape.area), 3), "empty": not polys}

    out = {"a": a_id, "b": b_id, "crs": crs, "sources": sources,
           "inside": part("intersection", A.intersection(B)),
           "outside": part("difference", A.difference(B)), "written": None}
    if write:
        from . import functional_units as FU  # noqa: PLC0415
        na = graph.find_node_by_id(a_id)
        a_name = str(getattr(na, "name", "") or a_id)
        par = a_id if parent == "a" else parent
        sc = scale if scale is not None else FU.scale_of(na)
        written: Dict[str, Any] = {}
        for key, default in (("inside", f"{a_name} intra"), ("outside", f"{a_name} extra")):
            got = out[key]
            if got["empty"]:
                written[key] = None
                continue
            name = (inside_name if key == "inside" else outside_name) or default
            written[key] = pattern_from_geometry(
                graph, got["wkt"], name=name, scale=sc, parent=par, method="clip", epoch=epoch,
                source=sources[0] if sources else None, sources=sources[1:], author=author,
                details={"clip": {"operation": got["operation"], "a": a_id, "b": b_id}})
        out["written"] = written
    return out


# ── MICRO-PT8 · from the geometry to the pattern ─────────────────────────────

def _in_ring(pt: Sequence[float], ring: Sequence[Sequence[float]]) -> bool:
    """even-odd: is ``pt`` inside ``ring``"""
    x, y = pt[0], pt[1]
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i][0], ring[i][1]
        x2, y2 = ring[(i + 1) % n][0], ring[(i + 1) % n][1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / ((y2 - y1) or 1e-300) + x1:
            inside = not inside
    return inside


def group_rings(rings: Sequence[Sequence[Sequence[float]]]) -> List[List[List[List[float]]]]:
    """Loose rings → polygons ``[[outer, hole, …], …]`` (MICRO-PT10): a ring
    inside an odd number of the others is a HOLE of the smallest ring that
    holds it, otherwise an outer ring — by containment, not by orientation, so
    a shapefile (outer clockwise) and a GeoJSON (outer counter-clockwise) read
    the same. The outer rings keep their order."""
    rs = [[list(q) for q in r] for r in rings if len(r) >= 3]
    holders = [[j for j, s in enumerate(rs) if j != i and _in_ring(r[0], s)] for i, r in enumerate(rs)]
    out: Dict[int, List[List[List[float]]]] = {}
    order: List[int] = []
    for i, r in enumerate(rs):
        if len(holders[i]) % 2 == 0:
            out[i] = [r]
            order.append(i)
    for i, r in enumerate(rs):
        if len(holders[i]) % 2 == 1:
            # the direct holder: the outer ring among the holders held by the most
            outer = [j for j in holders[i] if j in out]
            if outer:
                j = max(outer, key=lambda k: len(holders[k]))
                out[j].append(r)
    return [out[i] for i in order]


def _feature_wkt(feature: Dict[str, Any], crs: Optional[str]) -> Optional[str]:
    """A feature of :func:`s3dgraphy.gis.layer.read_features` as a WKT literal:
    a Point → POINT, a Polygon / MultiPolygon → POLYGON or MULTIPOLYGON with
    its HOLES kept (MICRO-PT10: the suburb as the ring outside the walls) —
    from the feature's ``polygons`` when the reader kept the structure
    (GeoPackage, SpatiaLite, GeoJSON), else the loose rings grouped by
    containment (:func:`group_rings`: a shapefile's parts). Lines and the rest:
    None."""
    from .geometry.wkt import polygon_to_wkt  # noqa: PLC0415
    t = str(feature.get("type") or "")
    c = feature.get("coords")
    if not c:
        return None
    if "Point" in t and c and isinstance(c[0], (int, float)):
        return point_to_wkt([float(v) for v in c[:3]], crs)
    if "Polygon" not in t:
        return None
    structured = feature.get("polygons")
    if structured:
        polys = [[[[float(v) for v in q[:2]] for q in r] for r in poly if len(r) >= 3] for poly in structured]
    else:
        flat = c if c and c[0] and c[0][0] and isinstance(c[0][0][0], (int, float)) else \
            [r for poly in c for r in poly]   # a MultiPolygon given as polygons of rings
        polys = group_rings([[[float(v) for v in q[:2]] for q in r] for r in flat if isinstance(r, list)])
    polys = [p for p in polys if p]
    return polygon_to_wkt(polys, crs, z=False, max_vertices=None) if polys else None


def pattern_from_geometry(graph: Any, geometry: str, *, name: str, scale: Optional[str] = None,
                          role: str = "exemplar", parent: Optional[str] = None, epoch: Optional[str] = None,
                          method: str = "gis_layer", source: Optional[str] = None,
                          feature: Any = None, feature_key: Optional[str] = None,
                          author: Optional[str] = None, node_id: Optional[str] = None,
                          sources: Sequence[str] = (), details: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A NEW pattern whose declared representation is ``geometry`` (a feature,
    a sketch, a point), its source the layer / the sketch. ``scale`` None →
    :func:`scale_from_size` of the geometry, else «building» [scelta PT8: a
    point has no size]; the proposal is answered (``scale_proposed``).
    ``parent`` the pattern it is inside (optional). Returns ``{fu_id, name,
    scale, scale_proposed, extent_m, representation}``."""
    import uuid  # noqa: PLC0415
    from .nodes.group_node import FUNCTIONAL_SCALES, FunctionalUnitNodeGroup  # noqa: PLC0415
    if parent and graph.find_node_by_id(parent) is None:
        raise KeyError(f"no pattern {parent!r} in the graph")
    if parent and not _is_pattern(graph.find_node_by_id(parent)):
        raise RepresentationRefused(f"{parent} is not a pattern")
    try:
        size = extent_m(geometry)
    except Exception:  # noqa: BLE001
        size = None
    proposed = scale_from_size(size)
    sc = scale if scale in FUNCTIONAL_SCALES else (proposed or "building")
    fid = node_id or str(uuid.uuid4())
    fu = FunctionalUnitNodeGroup(fid, str(name or "").strip() or fid, scale=sc, pattern_role=role or "exemplar")
    graph.add_node(fu)
    try:
        rep = write_declared(graph, fid, geometry, method=method, source=source, feature=feature,
                             feature_key=feature_key, author=author, sources=sources, details=details)
    except Exception:
        graph.remove_node(fid)
        raise
    if parent:
        # MICRO-PT10: through the guarded nesting (a new pattern cannot close a
        # cycle, but there is one door for every route)
        from .functional_units import nest  # noqa: PLC0415
        nest(graph, fid, parent)
    if epoch and graph.find_node_by_id(epoch) is not None:
        graph.add_edge(f"{fid}__has_first_epoch__{epoch}", fid, epoch, "has_first_epoch")
    return {"fu_id": fid, "name": fu.name, "scale": sc, "scale_proposed": proposed,
            "extent_m": None if size is None else round(size, 2), "representation": rep}


def patterns_from_features(graph: Any, features: Sequence[Dict[str, Any]], *, crs: Optional[str],
                           layer_name: str, name_field: Optional[str] = None,
                           scale: Optional[str] = None, parent: Optional[str] = None,
                           source: Optional[str] = None, feature_key: Optional[str] = None,
                           epoch: Optional[str] = None, author: Optional[str] = None) -> Dict[str, Any]:
    """«Create a pattern for every feature…»: one pattern per feature of a
    vector layer (:func:`s3dgraphy.gis.layer.read_features`), each with the
    feature as its declared representation and the layer as its source.
    ``name_field`` the attribute that names it — EMPTY (or absent) → the
    layer's name and a progressive number («Pianori 3»), never a unit number
    invented; ``scale`` a scale, or None = from each one's size; ``parent`` the
    pattern that contains them all (optional). Lines and empty geometries are
    skipped and said. ``{made: [...], skipped: [{index, why}]}``."""
    made: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    k = 0
    for i, f in enumerate(features):
        wkt = _feature_wkt(f, crs)
        if not wkt:
            skipped.append({"index": f.get("index", i), "why": f"geometry {f.get('type')!s} is neither a point nor a polygon"})
            continue
        k += 1
        attrs = f.get("attributes") or {}
        raw = attrs.get(name_field) if name_field else None
        nm = str(raw).strip() if raw not in (None, "") and str(raw).strip() else f"{layer_name} {k}"
        key = attrs.get(feature_key) if feature_key else None
        got = pattern_from_geometry(graph, wkt, name=nm, scale=scale, parent=parent, epoch=epoch,
                                    method="gis_layer", source=source,
                                    feature=key if key not in (None, "") else f.get("index", i),
                                    feature_key=feature_key, author=author)
        made.append(got)
    return {"made": made, "skipped": skipped}



# ── MICRO-PT46 · the works inside an areal ───────────────────────────────────
#
# E.D., 12 Dec 2026 («tutti i work di questo livello che cadono all'interno di
# questo areale»): the SPATIAL QUESTION on the representations — declared or
# derived — of the works. A question on the graph (what it reads: the
# footprint quale and the members, as the derived point does), nothing
# written; :func:`propose_members_by_area` turns the answer into PROPOSALS of
# nesting for Revisione · Proposte, accepted one by one with
# :func:`s3dgraphy.functional_units.nest`.

#: the relation of a work to the areal
INSIDE = "inside"
STRADDLING = "straddling"
CONTAINING = "containing"


def _shape_of(geom: Dict[str, Any]):
    """a shapely geometry of a representation dict (point or areal), or None"""
    _, sg = _shapely()
    if geom.get("form") == "point":
        p = geom.get("point") or geom.get("centroid")
        return sg.Point(p[0], p[1]) if p else None
    polys = geom.get("polygons") or []
    return _to_shape(polys) if polys else None


def _relation_shapely(area, geom: Dict[str, Any]) -> Optional[str]:
    s = _shape_of(geom)
    if s is None or s.is_empty:
        return None
    if area.covers(s):
        return INSIDE
    if s.geom_type != "Point" and s.covers(area):
        return CONTAINING
    if area.intersects(s):
        return STRADDLING
    return None


def _in_polys(pt: Sequence[float], polys: List[Any]) -> bool:
    """even-odd with holes: inside an outer ring and in none of its holes"""
    for poly in polys:
        if poly and _in_ring(pt, poly[0]) and not any(_in_ring(pt, h) for h in poly[1:]):
            return True
    return False


def _relation_plain(area_polys: List[Any], geom: Dict[str, Any]) -> Optional[str]:
    """without shapely: by the vertices (a point: itself) — every vertex in →
    inside; some → straddling; none, but every vertex of the areal inside the
    work → containing. An approximation (an edge crossing between two
    vertices is not seen), said in the answer's ``engine``."""
    if geom.get("form") == "point":
        p = geom.get("point") or geom.get("centroid")
        return INSIDE if p and _in_polys(p, area_polys) else None
    pts = [q for poly in geom.get("polygons") or [] for q in (poly[0] if poly else [])]
    if not pts:
        return None
    n_in = sum(1 for q in pts if _in_polys(q, area_polys))
    if n_in == len(pts):
        return INSIDE
    if n_in:
        return STRADDLING
    a_pts = [q for poly in area_polys for q in (poly[0] if poly else [])]
    if a_pts and all(_in_polys(q, geom.get("polygons") or []) for q in a_pts):
        return CONTAINING
    return None


def _derived_geom(d: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """the derived representation of a work as a geometry dict: its ENVELOPE
    when it has three vertices or more (an areal), else its POINT"""
    env = d.get("envelope") or []
    if len(env) >= 3:
        ring = [list(q[:2]) for q in env] + [list(env[0][:2])]
        return {"form": "areal", "crs": d.get("crs"), "polygons": [[ring]],
                "centroid": d.get("point")}
    if d.get("point"):
        return {"form": "point", "crs": d.get("crs"), "point": d["point"], "centroid": d["point"]}
    return None


def works_within(graph: Any, areal_or_work_id: str, *, scale: Optional[str] = None,
                 footprints: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The WORKS whose representation (declared, else derived) falls inside an
    AREAL (MICRO-PT46, E.D. 12 Dec 2026: «tutti i work di questo livello che
    cadono all'interno di questo areale»).

    The areal is the DECLARED footprint of ``areal_or_work_id`` (a work, a
    district, a site: any node with a ``footprint`` polygon), else — for a
    work — its DERIVED envelope (:func:`derived_points`, three vertices or
    more). A point is no areal: :class:`RepresentationRefused`.

    Every other work of the graph is read with its declared representation,
    else its derived one (the envelope, or the point), carried into the
    areal's CRS (:func:`in_crs`); ``scale`` keeps only the works of that scale
    («di questo livello»). The relation, by shapely when it is there (as
    :func:`clip_areals`), else by the vertices (``engine`` ``vertices``):

    * ``inside`` — the representation lies within the areal (a point on its
      border counts as inside);
    * ``straddling`` — it crosses the border («a cavallo»);
    * a work whose AREAL contains the whole areal (the province around the
      town) is not «within»: it goes to ``containing``.

    ``{areal, areal_name, crs, areal_from: declared|derived, engine, works:
    [{id, name, scale, relation, representation: declared|derived, form,
    nested}], containing: [...], skipped: [{id, name, why}]}`` — ``nested``
    True when the work is already inside the areal's work by containment
    (``is_in_functional_unit``, recursively). Works without a place, or in a
    CRS that cannot be carried into the areal's, are in ``skipped``. Nothing
    is written."""
    from . import functional_units as FU  # noqa: PLC0415
    node = graph.find_node_by_id(areal_or_work_id)
    if node is None:
        raise KeyError(f"no node {areal_or_work_id!r} in the graph")
    area = declared(graph, areal_or_work_id)
    area_from = "declared"
    if not (area and area.get("form") == "areal"):
        area = None
        if _is_pattern(node):
            d = derived_points(graph, footprints=footprints).get(areal_or_work_id)
            g = _derived_geom(d) if d else None
            if g and g.get("form") == "areal":
                area, area_from = g, "derived"
    if area is None:
        raise RepresentationRefused(
            f"«{getattr(node, 'name', areal_or_work_id)}» has no AREAL (declared, or derived from "
            "three places or more): a point has no inside")
    crs = area.get("crs")
    derived = derived_points(graph, crs=crs, footprints=footprints)
    try:
        area_shape = _to_shape(area["polygons"])
        engine = "shapely"
    except Exception:  # noqa: BLE001 — the geo extra is missing
        area_shape, engine = None, "vertices"
    nested = set(FU.pattern_descendants(graph, areal_or_work_id)) if _is_pattern(node) else set()
    works: List[Dict[str, Any]] = []
    containing: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for fu in FU.functional_units_of(graph):
        fid = fu.node_id
        if fid == areal_or_work_id:
            continue
        sc = FU.scale_of(fu)
        if scale is not None and sc != scale:
            continue
        name = str(getattr(fu, "name", "") or fid)
        d = declared(graph, fid)
        if d and d.get("form"):
            geom, rep = d, "declared"
        else:
            geom = _derived_geom(derived[fid]) if fid in derived else None
            rep = "derived"
        if geom is None:
            skipped.append({"id": fid, "name": name, "why": "no place: nothing declared, nothing to derive"})
            continue
        g2 = in_crs(geom, crs) if geom.get("crs") and crs else geom
        if g2.get("error"):
            skipped.append({"id": fid, "name": name, "why": g2["error"]})
            continue
        rel = (_relation_shapely(area_shape, g2) if area_shape is not None
               else _relation_plain(area["polygons"], g2))
        if rel is None:
            continue
        rec = {"id": fid, "name": name, "scale": sc, "relation": rel, "representation": rep,
               "form": g2.get("form"), "nested": fid in nested}
        (containing if rel == CONTAINING else works).append(rec)
    order = {INSIDE: 0, STRADDLING: 1}
    works.sort(key=lambda w: (order.get(w["relation"], 2),
                              99 if FU.scale_rank(w["scale"]) is None else FU.scale_rank(w["scale"]),
                              w["name"]))
    return {"areal": areal_or_work_id, "areal_name": str(getattr(node, "name", "") or areal_or_work_id),
            "crs": crs, "areal_from": area_from, "engine": engine,
            "works": works, "containing": containing, "skipped": skipped}


_PROPOSAL_TEXTS = {
    "en": {"why": "«{m}» lies inside the areal of «{c}» ({rep} representation) and is not nested in it yet.",
           "straddling": "«{m}» crosses the border of «{c}»: not proposed, to be judged by hand.",
           "scale": "«{m}» is not of a narrower scale than «{c}»."},
    "it": {"why": "«{m}» cade dentro l'areale di «{c}» (rappresentazione {rep}) e non vi è ancora annidato.",
           "straddling": "«{m}» sta a cavallo del confine di «{c}»: non proposto, da giudicare a mano.",
           "scale": "«{m}» non è di una scala più stretta di «{c}»."},
}
_REP_IT = {"declared": "dichiarata", "derived": "derivata"}


def propose_members_by_area(graph: Any, work_id: str, *, scale: Optional[str] = None,
                            lang: str = "en",
                            footprints: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The works that fall INSIDE the areal of ``work_id`` and are not nested
    in it yet, as PROPOSALS of nesting (MICRO-PT46) — never written: each is
    accepted in Revisione · Proposte with
    :func:`s3dgraphy.functional_units.nest` (``member`` into ``container``).

    From :func:`works_within`: only ``inside`` (a work «a cavallo» is listed in
    ``straddling``, not proposed); not already a descendant; not a container of
    the work (a cycle, :func:`s3dgraphy.functional_units.nesting_cycle`); of a
    NARROWER scale than the work when both scales are said (a scale not said
    cannot be judged and is kept, as :func:`s3dgraphy.functional_units.
    nest_candidates` does; ``scale`` keeps one level only).

    ``{work, proposals: [{kind: "nest", member, member_name, container,
    container_name, scale, relation, representation, why}], straddling:
    [{member, member_name, why}], held_back: [{member, member_name, why}],
    engine}``."""
    from . import functional_units as FU  # noqa: PLC0415
    node = graph.find_node_by_id(work_id)
    if not _is_pattern(node):
        raise RepresentationRefused(f"{work_id} is not a work")
    T = _PROPOSAL_TEXTS["it" if str(lang).lower().startswith("it") else "en"]
    is_it = T is _PROPOSAL_TEXTS["it"]
    got = works_within(graph, work_id, scale=scale, footprints=footprints)
    c_name = got["areal_name"]
    c_rank = FU.scale_rank(FU.scale_of(node))
    proposals: List[Dict[str, Any]] = []
    straddling: List[Dict[str, Any]] = []
    held: List[Dict[str, Any]] = []
    for w in got["works"]:
        if w["nested"]:
            continue
        if w["relation"] == STRADDLING:
            straddling.append({"member": w["id"], "member_name": w["name"],
                               "why": T["straddling"].format(m=w["name"], c=c_name)})
            continue
        if FU.nesting_cycle(graph, w["id"], work_id):
            continue
        m_rank = FU.scale_rank(w["scale"])
        if c_rank is not None and m_rank is not None and m_rank <= c_rank:
            held.append({"member": w["id"], "member_name": w["name"],
                         "why": T["scale"].format(m=w["name"], c=c_name)})
            continue
        rep = _REP_IT.get(w["representation"], w["representation"]) if is_it else w["representation"]
        proposals.append({"kind": "nest", "member": w["id"], "member_name": w["name"],
                          "container": work_id, "container_name": c_name, "scale": w["scale"],
                          "relation": w["relation"], "representation": w["representation"],
                          "why": T["why"].format(m=w["name"], c=c_name, rep=rep)})
    return {"work": work_id, "proposals": proposals, "straddling": straddling,
            "held_back": held, "engine": got["engine"]}
