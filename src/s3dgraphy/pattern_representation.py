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
METHODS = ("point", "gis_layer", "sketch", "other")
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
    ``{form, crs, wkt, point | polygons, centroid, property_id, method, source}``
    (``source`` ``{id, name, type, extractor}`` or None). An unreadable
    literal answers ``{form: None, error}`` rather than vanishing."""
    p = _footprint_property(graph, fu_id)
    if p is None:
        return None
    wkt = getattr(p, "value", None) or (getattr(p, "data", None) or {}).get("value")
    rep = (getattr(p, "data", None) or {}).get("representation") or {}
    base = {"property_id": p.node_id, "wkt": wkt, "method": rep.get("method"),
            "source": _source_of(graph, p.node_id)}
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
                   author: Optional[str] = None, note: str = "") -> Dict[str, Any]:
    """Declare (or re-declare) the representation of a pattern.

    ``geometry`` a WKT literal — ``<CRS> POINT (x y)`` or a POLYGON /
    MULTIPOLYGON (the CRS inside; ``crs`` overrides it when given).
    ``source`` the id of what it comes from (a GIS layer resource, a
    document): the chain footprint → extractor → source. ``feature`` /
    ``feature_key`` name the feature of the layer. The property and the
    extractor have the ids of :func:`s3dgraphy.gis.footprint.footprint_ids`.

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
    if source is not None and graph.find_node_by_id(source) is None:
        raise KeyError(f"the source {source!r} is not a node of this graph")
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
        _chain(graph, prop.node_id, ids["extractor_id"], source, method, author, note)
        out = {"property_id": prop.node_id, "extractor_id": ids["extractor_id"] if source else None,
               "wkt": wkt, "form": "point"}
    else:
        if not isinstance(geometry, str) or not is_polygon_wkt(geometry):
            raise RepresentationRefused("a representation is a WKT POINT or POLYGON / MULTIPOLYGON literal")
        got = write_footprint(graph, node, geometry, crs, sources=[source] if source else (),
                              layer=source if method == "gis_layer" else None,
                              feature_key=feature_key, feature=feature,
                              extractor_name="D.representation",
                              method="gis_analysis" if method == "gis_layer" else "drawing_measurement",
                              note=note or "The representation of the pattern, declared", author=author)
        out = {"property_id": got["property_id"], "extractor_id": got["extractor_id"], "wkt": got["wkt"],
               "form": "areal", "simplified": got.get("simplified")}
    prop = graph.find_node_by_id(out["property_id"])
    prop.data["representation"] = {"origin": "declared", "method": method}
    return out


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
        ext.data["author"] = author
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
