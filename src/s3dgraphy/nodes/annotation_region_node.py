"""AnnotationRegionNode — a region in IMAGE space (2D annotator, semantics first).

Why a new node and not a `SemanticShapeNode`
--------------------------------------------
`SemanticShapeNode` is a proxy geometry in the **3D space of the scene**: convex
hulls and spheres in scene coordinates, projected as
`crmgeo:SP5_Geometric_Place_Expression` because it expresses WHERE a thing is.

An annotation region is a different kind of thing: it is a portion of a
**specific image** (a photograph, a plan, one page of a PDF), in the coordinate
system of that image. It says nothing about where anything is in the world — it
says "this part of this picture". Its CIDOC home is therefore
`crm:E36_Visual_Item`: a region of a visual item IS a visual item.

Putting both in one class would have meant one field set with two meanings and a
`kind` flag to tell them apart — and every reader would have to know which
meaning it was holding before it could do anything with the numbers.

Coordinates are NORMALISED to [0,1]
-----------------------------------
A region recorded in pixels is only readable next to the resolution it was drawn
at, and the same photograph is routinely re-exported at another size (a web
derivative, a thumbnail, a re-scan). Normalised coordinates survive that: they
are a statement about the picture, not about a file. It also makes the region
directly expressible as a W3C Media Fragment (`xywh=percent:…`), which is the
selector the RDF projection emits.

One node for every PLACE A READING LOOKED AT (E.D. 2026-09-29)
--------------------------------------------------------------
The node was born for images. A reading also looks at a passage of a text, at a
point on a model, along a measured line, along an articulated measure. Those are
the same thing in the argument — *where, in this source, the reading looked* —
so they are the same node, told apart by ``geometry_kind``:

  ``region2d``  a rect or polygon on an image (the original case, the default);
  ``passage``   characters ``start``–``end`` of a text plus the quoted ``text``
                (W3C TextPositionSelector + TextQuoteSelector: the offsets say
                where, the quote survives an edit that moves them);
  ``point``     one or more points on a 3D model;
  ``line``      two points: a measure;
  ``polyline``  an open chain of points: an articulated measure;
  ``surface``   a closed ring of ≥ 3 points: an area (node datamodel 1.6.50,
                MICRO-PL07, D-3 — the Areale of EM Tools, a package's «infill
                surface»: a primitive for everybody, so in the core). Since
                1.6.93 (MICRO-RIP5) it may have SEVERAL rings, ``data.rings``:
                islands (counter-clockwise around the surface's normal) and
                holes (clockwise); ``coords`` stays the first, largest ring.

For the two document kinds the selector lives in the node's data, as it always
did. **For the 3D kinds the coordinates live in the node too** (E.D.
2026-09-30, node datamodel 1.6.15): geometry is divided BY ORIGIN, not by shape.
The sign of whoever argues — the point of a reading, the line and the polyline
of a measure — is data of the node, ``data.coords`` (``[[x, y, z], …]`` in the
scene-local frame, glTF Y-up, metres) with its ``crs`` and, for a line or a
polyline, the ``length`` and ``unit``. What was ACQUIRED or PROCESSED (a mesh, a
cloud, a DEM) is a file, a resource with its DTC stamp.

Above a threshold written in the datamodel (``coords.inline_max_vertices``,
500) the vertices leave the node for a ``.glb`` resource the region reaches with
``has_linked_resource`` — a measure of 600 vertices is data of a survey more than
the sign of an argument. The node then keeps ``vertex_count``, ``length``,
``unit`` and ``crs``, as every 3D region did from 2026-10-06 to 2026-10-11, when
the vertices always went to ``readings/<id>.glb`` through a SemanticShape: that
form is migrated on opening (``annotation.migrate_reading``).

Why not a second class: the shape_kind argument above was about two COORDINATE
SYSTEMS with two meanings (an image vs the world). This is one meaning — the
place of the source a reading rests on — and the extractor's relation to it
(``extracted_from``) is the same in all five cases.
"""

import functools
import json
import math
import os
from typing import Any, Dict, List, Optional, Tuple

from .base_node import Node


class AnnotationRegionError(ValueError):
    """A region whose geometry cannot be read as a region."""


def _norm_pair(pair: Any, where: str) -> List[float]:
    """One [x, y] in [0,1], or raise. Clamping silently would move somebody's
    annotation without telling them; a bad region is a caller's bug."""
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        raise AnnotationRegionError(f"{where}: expected a [x, y] pair, got {pair!r}")
    out = []
    for value in pair:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise AnnotationRegionError(f"{where}: {value!r} is not a number")
        if not (0.0 <= float(value) <= 1.0):
            raise AnnotationRegionError(
                f"{where}: {value} is outside [0,1] — image-space coordinates are "
                f"normalised, so a pixel value is a unit error, not a big region")
        out.append(float(value))
    return out


#: The kinds of place a reading can look at. ``region2d`` first: it is the
#: default, and every region written before 2026-10-06 is one. ``surface``
#: since node datamodel 1.6.50 (MICRO-PL07, D-3).
GEOMETRY_KINDS = ("region2d", "passage", "point", "line", "polyline", "surface", "volume")
#: A volume ON a model: an annotation that encloses a part of it (ATON's convex
#: hulls and spheres) and is not the proxy of any unit. Its geometry is not in
#: the region: the region reaches a SemanticShape with ``has_semantic_shape``,
#: the carrier those numbers already have (node datamodel 1.6.16).
VOLUME_KINDS = ("volume",)
#: The 3D kinds: vertices in the model's frame, in ``data.coords`` (the name
#: is historical — from 2026-10-06 to 2026-10-11 their vertices were a `.glb`).
GLB_KINDS = ("point", "line", "polyline", "surface")
SPATIAL_KINDS = GLB_KINDS
#: Used when the datamodel cannot be read (it always can, in a built package).
_INLINE_MAX_FALLBACK = 500
_STITCH_TOLERANCE_FALLBACK = 1e-6
_RING_CROSS_TOLERANCE_FALLBACK = 0.01
#: The kinds that measure a length.
MEASURE_KINDS = ("line", "polyline")
#: The kinds that measure an area (and a perimeter): a CLOSED ring, the last
#: vertex joined to the first (never written twice).
AREA_KINDS = ("surface",)
#: How many vertices a 3D kind needs, at least.
LEAST_VERTICES = {"point": 1, "line": 2, "polyline": 2, "surface": 3}
#: glTF's own unit, and the frame the proxies are written in: scene-local
#: (already net of the GeoPositionNode shift), not a projected CRS.
DEFAULT_UNIT = "m"
DEFAULT_CRS = "local"


def is_world_crs(crs: Optional[str]) -> bool:
    """True when a 3D kind's ``crs`` names a CRS of the WORLD (``EPSG:<n>``,
    node datamodel 1.6.64, MICRO-PT12): its ``coords`` are then ``[E, N, H]``
    in that CRS (Z up, its own units, never shifted), not the model's glTF
    frame. The place a reading looked at when the source is not a 3D model —
    the spot height of a borehole read from a table (the document of the
    sounding): «where, in the world, this row says the hole is»."""
    return bool(crs) and str(crs).strip().lower() != DEFAULT_CRS


@functools.lru_cache(maxsize=1)
def _coords_spec() -> Dict[str, Any]:
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "JSON_config", "s3Dgraphy_node_datamodel.json")
    try:
        with open(path, encoding="utf-8") as fh:
            return dict(json.load(fh)["visualization_nodes"]["AnnotationRegionNode"]["coords"])
    except (OSError, KeyError, TypeError, ValueError):   # pragma: no cover
        return {}


@functools.lru_cache(maxsize=1)
def stitch_tolerance() -> float:
    """How close two vertices must be to be ONE when a polyline comes back as
    glTF ``LINES`` pairs (Blender writes every inner vertex twice). DATA —
    ``AnnotationRegionNode.coords.stitch_tolerance`` in the node datamodel, in
    the coordinates' unit (metres) — like :func:`inline_max_vertices`."""
    try:
        return float(_coords_spec()["stitch_tolerance"])
    except (KeyError, TypeError, ValueError):   # pragma: no cover
        return _STITCH_TOLERANCE_FALLBACK


@functools.lru_cache(maxsize=1)
def inline_max_vertices() -> int:
    """How many vertices a 3D region may carry in ``data.coords`` before they
    go to a ``.glb`` resource. The value is DATA — node datamodel,
    ``AnnotationRegionNode.coords.inline_max_vertices`` — not a constant here,
    so the line between "the sign of an argument" and "a survey" is moved in
    one place every consumer reads."""
    try:
        return int(_coords_spec()["inline_max_vertices"])
    except (KeyError, TypeError, ValueError):   # pragma: no cover
        return _INLINE_MAX_FALLBACK


def check_coords(kind: str, coords: Any) -> List[List[float]]:
    """``[[x, y, z], …]`` as floats for a 3D kind, or raise — the same counts
    the node enforces on ``vertex_count`` (a point ≥ 1, a line exactly 2, a
    polyline ≥ 2)."""
    if not isinstance(coords, (list, tuple)):
        raise AnnotationRegionError(f"{kind} coords must be [[x, y, z], …], got {coords!r}")
    out: List[List[float]] = []
    for i, p in enumerate(coords):
        if not isinstance(p, (list, tuple)) or len(p) != 3 or any(
                isinstance(v, bool) or not isinstance(v, (int, float)) for v in p):
            raise AnnotationRegionError(f"{kind} vertex {i}: expected [x, y, z], got {p!r}")
        out.append([float(v) for v in p])
    least = LEAST_VERTICES.get(kind, 2)
    if len(out) < least:
        raise AnnotationRegionError(f"a {kind} needs at least {least} vertices, got {len(out)}")
    if kind == "line" and len(out) != 2:
        raise AnnotationRegionError(f"a line has exactly 2 vertices, got {len(out)} (use polyline)")
    if kind in AREA_KINDS and len(out) > 3 and math.dist(out[0], out[-1]) <= stitch_tolerance():
        # a ring written closed (GeoJSON, WKT): the repeated first vertex goes,
        # the ring is closed by definition
        out = out[:-1]
    return out


def chain_length(coords: List[List[float]]) -> float:
    """Sum of the segments of an OPEN chain (a line is the one-segment case)."""
    return sum(math.dist(a, b) for a, b in zip(coords, coords[1:]))


def ring_perimeter(coords: List[List[float]]) -> float:
    """The perimeter of a CLOSED ring: the chain plus the side back to the start."""
    if len(coords) < 2:
        return 0.0
    return chain_length(coords) + math.dist(coords[-1], coords[0])


def ring_vector_area(coords: List[List[float]]) -> List[float]:
    """The VECTOR AREA of a closed ring (Newell): a vector normal to the plane
    that fits the ring best, as long as the area it encloses, pointing the way
    from which the ring is seen counter-clockwise (right-hand rule)."""
    n = len(coords)
    sx = sy = sz = 0.0
    for i in range(n):
        x1, y1, z1 = coords[i]
        x2, y2, z2 = coords[(i + 1) % n]
        sx += (y1 - y2) * (z1 + z2)
        sy += (z1 - z2) * (x1 + x2)
        sz += (x1 - x2) * (y1 + y2)
    return [0.5 * sx, 0.5 * sy, 0.5 * sz]


def ring_area(coords: List[List[float]]) -> float:
    """The area of a closed ring in 3D: half the norm of its VECTOR AREA
    (Newell). Exact for a plane polygon, whatever its orientation in space; for
    a ring that is not plane (drawn on a curved surface) it is the area of its
    projection on the plane that fits it best — the area the ring encloses, not
    the area of the mesh under it, which only the model knows (a reading is a
    sign on the model, not a cut of it)."""
    if len(coords) < 3:
        return 0.0
    return math.sqrt(sum(c * c for c in ring_vector_area(coords)))


# ── a surface with several rings (node datamodel 1.6.93, MICRO-RIP5) ────────
#
# E.D. 26 Dec 2026 (on MICRO-PT126's first question): an areal joined from
# several pieces has several islands, and may have holes. ``data.rings`` holds
# them all; ``data.coords`` stays the FIRST ring, the largest, so a reader of
# before keeps reading an area (the largest island's ring). A surface of one
# ring is written exactly as before, without ``rings``.
#
# The role of a ring is in its WINDING, so nothing else needs writing: around
# the surface's normal an island turns counter-clockwise and a hole clockwise.
# The library has no model, so «the surface's normal» is the vector area of the
# largest ring — which is an island by definition (a hole lies inside an island,
# and is smaller): whoever writes winds the largest ring counter-clockwise
# around the normal of the facing it was drawn on, and every other ring by its
# role. A degenerate ring, two rings that cross, a hole that lies in no island
# are REFUSED, with a sentence that says which: never mended in silence.


@functools.lru_cache(maxsize=1)
def ring_cross_tolerance() -> float:
    """How far apart along the surface's normal two crossing sides may be and
    still CROSS (metres): further apart, they are two layers, one in front of
    the other (EMStudio keeps a footprint 10 cm in front as another layer).
    DATA — ``AnnotationRegionNode.coords.ring_cross_tolerance`` in the node
    datamodel, the twin of EMStudio's ``SURF_TOL.overlapDepth``."""
    try:
        return float(_coords_spec()["ring_cross_tolerance"])
    except (KeyError, TypeError, ValueError):   # pragma: no cover
        return _RING_CROSS_TOLERANCE_FALLBACK


def _unit(v: List[float]) -> Optional[List[float]]:
    norm = math.sqrt(sum(c * c for c in v))
    return [c / norm for c in v] if norm > 0 else None


def _dot3(a, b) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _plane_basis(normal: List[float]):
    """Two unit vectors spanning the plane normal to `normal` (right-handed:
    u × v = normal, so counter-clockwise in (u, v) is counter-clockwise around
    the normal)."""
    nx, ny, nz = normal
    helper = [1.0, 0.0, 0.0] if abs(nx) < 0.9 else [0.0, 1.0, 0.0]
    u = _unit([helper[1] * nz - helper[2] * ny,
               helper[2] * nx - helper[0] * nz,
               helper[0] * ny - helper[1] * nx])
    v = [ny * u[2] - nz * u[1], nz * u[0] - nx * u[2], nx * u[1] - ny * u[0]]
    return u, v


def _inside(pt, poly) -> bool:
    """Even-odd point in polygon, 2D."""
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xc = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if xc > x:
                inside = not inside
    return inside


def _orient(a, b, c) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _first_crossing(ra, rb, pa, pb, normal, tol_depth, eps) -> Optional[Tuple[int, int, float]]:
    """The first pair of sides (i of ring a, j of ring b) that CROSS: their
    projections on the surface's plane cut each other inside both sides (a
    shared vertex, a touch, is not a crossing) and, there, the two sides are
    nearer than `tol_depth` along the normal. ``(i, j, depth)`` or None."""
    na, nb = len(ra), len(rb)
    for i in range(na):
        a1, a2 = pa[i], pa[(i + 1) % na]
        ax0, ax1 = min(a1[0], a2[0]) - eps, max(a1[0], a2[0]) + eps
        ay0, ay1 = min(a1[1], a2[1]) - eps, max(a1[1], a2[1]) + eps
        for j in range(nb):
            b1, b2 = pb[j], pb[(j + 1) % nb]
            if max(b1[0], b2[0]) < ax0 or min(b1[0], b2[0]) > ax1 \
                    or max(b1[1], b2[1]) < ay0 or min(b1[1], b2[1]) > ay1:
                continue
            d1, d2 = _orient(a1, a2, b1), _orient(a1, a2, b2)
            d3, d4 = _orient(b1, b2, a1), _orient(b1, b2, a2)
            scale_a = math.dist(a1, a2) or 1.0
            scale_b = math.dist(b1, b2) or 1.0
            # strictly on both sides, beyond the tolerance (a touch is not a cut)
            if not ((d1 > eps * scale_a and d2 < -eps * scale_a)
                    or (d1 < -eps * scale_a and d2 > eps * scale_a)):
                continue
            if not ((d3 > eps * scale_b and d4 < -eps * scale_b)
                    or (d3 < -eps * scale_b and d4 > eps * scale_b)):
                continue
            t = d3 / (d3 - d4)
            w = d1 / (d1 - d2)
            p = [ra[i][k] + t * (ra[(i + 1) % na][k] - ra[i][k]) for k in range(3)]
            q = [rb[j][k] + w * (rb[(j + 1) % nb][k] - rb[j][k]) for k in range(3)]
            depth = abs(_dot3([p[k] - q[k] for k in range(3)], normal))
            if depth <= tol_depth:
                return i, j, depth
    return None


def _analyse_rings(rings: List[List[List[float]]]) -> Dict[str, Any]:
    """The rings of a surface read once: their vector areas, the normal, the
    role of each (``outer`` / ``hole``), the island each hole is in, and the
    problems (sentences; empty when the rings are a surface)."""
    tol = stitch_tolerance()
    problems: List[str] = []
    vec = [ring_vector_area(r) for r in rings]
    mag = [math.sqrt(_dot3(v, v)) for v in vec]
    per = [ring_perimeter(r) for r in rings]
    for k, r in enumerate(rings):
        distinct = []
        for p in r:
            if not any(math.dist(p, q) <= tol for q in distinct):
                distinct.append(p)
        if len(distinct) < 3:
            problems.append(f"ring {k} is degenerate: {len(distinct)} distinct "
                            f"vertices (a ring needs at least 3)")
        elif mag[k] <= tol * max(per[k], tol):
            problems.append(f"ring {k} is degenerate: it encloses no area "
                            f"(its vertices are on one line)")
    ref = max(range(len(rings)), key=lambda k: mag[k])
    normal = _unit(vec[ref])
    out: Dict[str, Any] = {"vector": vec, "area": mag, "perimeter": per,
                           "normal": normal, "roles": [], "parent": [],
                           "problems": problems}
    if normal is None or problems:
        return out
    roles = []
    for k in range(len(rings)):
        along = _dot3(vec[k], normal)
        if abs(along) <= tol * max(per[k], tol) or abs(along) < 1e-3 * mag[k]:
            problems.append(f"ring {k} turns neither way around the surface's "
                            f"normal: its winding cannot say island or hole")
            roles.append(None)
        else:
            roles.append("outer" if along > 0 else "hole")
    out["roles"] = roles
    if problems:
        return out
    u, v = _plane_basis(normal)
    flat = [[[_dot3(p, u), _dot3(p, v)] for p in r] for r in rings]
    size = max(max(per), tol)
    eps = 1e-9 * size
    depth_tol = ring_cross_tolerance()
    for a in range(len(rings)):
        for b in range(a + 1, len(rings)):
            hit = _first_crossing(rings[a], rings[b], flat[a], flat[b], normal, depth_tol, eps)
            if hit is not None:
                i, j, depth = hit
                problems.append(f"rings {a} and {b} cross (side {i} of ring {a} cuts "
                                f"side {j} of ring {b}, {depth:.4f} m apart along "
                                f"the normal)")
    if problems:
        return out
    parent: List[Optional[int]] = []
    for k in range(len(rings)):
        if roles[k] != "hole":
            parent.append(None)
            continue
        holders = [o for o in range(len(rings)) if roles[o] == "outer"
                   and mag[o] > mag[k] and _inside(flat[k][0], flat[o])]
        if not holders:
            problems.append(f"ring {k} is a hole (clockwise) that lies in no island")
            parent.append(None)
        else:
            parent.append(min(holders, key=lambda o: mag[o]))
    out["parent"] = parent
    return out


def check_rings(rings: Any) -> List[List[List[float]]]:
    """The rings of a surface, read and put in their ORDER, or raise.

    Each ring as :func:`check_coords` reads a surface's (``[[x, y, z], …]``,
    at least 3 vertices, a ring written closed is opened). Then, for two rings
    or more: none degenerate, none crossing another, every hole (clockwise
    around the normal of the largest ring) inside an island. The order is the
    one WKT writes, so a round trip gives the same list: the islands from the
    largest, each followed by its holes from the largest. Only the order is
    touched — never a vertex, never a winding.

    Raises:
        AnnotationRegionError: a list that is not rings, or rings that are not
            one surface (the sentence says which ring and why).
    """
    if not isinstance(rings, (list, tuple)) or not rings:
        raise AnnotationRegionError(f"surface rings must be [[[x, y, z], …], …], got {rings!r}")
    out: List[List[List[float]]] = []
    for k, r in enumerate(rings):
        try:
            out.append(check_coords("surface", r))
        except AnnotationRegionError as exc:
            raise AnnotationRegionError(f"ring {k}: {exc}")
    if len(out) == 1:
        return out
    info = _analyse_rings(out)
    if info["problems"]:
        raise AnnotationRegionError("the rings are not one surface: "
                                    + "; ".join(info["problems"]))
    mag, roles, parent = info["area"], info["roles"], info["parent"]
    outers = sorted((k for k in range(len(out)) if roles[k] == "outer"),
                    key=lambda k: (-mag[k], k))
    ordered: List[List[List[float]]] = []
    for o in outers:
        ordered.append(out[o])
        holes = sorted((k for k in range(len(out)) if parent[k] == o),
                       key=lambda k: (-mag[k], k))
        ordered.extend(out[h] for h in holes)
    return ordered


def ring_problems(rings: Any) -> List[str]:
    """What is wrong with these rings as ONE surface — the sentences
    :func:`check_rings` raises with — or ``[]``. For a writer that wants to say
    it before it writes (EMStudio's Join)."""
    try:
        check_rings(rings)
    except AnnotationRegionError as exc:
        text = str(exc)
        prefix = "the rings are not one surface: "
        return text[len(prefix):].split("; ") if text.startswith(prefix) else [text]
    return []


def ring_roles(rings: List[List[List[float]]]) -> List[str]:
    """``"outer"`` / ``"hole"`` for each ring of a surface (already checked):
    an island turns counter-clockwise around the normal of the largest ring, a
    hole clockwise. One ring: ``["outer"]``."""
    if len(rings) < 2:
        return ["outer"] * len(rings)
    return list(_analyse_rings([[list(map(float, p)) for p in r] for r in rings])["roles"])


def rings_area(rings: List[List[List[float]]]) -> float:
    """The area of a surface of several rings: its islands' areas less its
    holes' (each ring's :func:`ring_area`). One ring: that ring's area."""
    if len(rings) < 2:
        return ring_area(rings[0]) if rings else 0.0
    info = _analyse_rings([[list(map(float, p)) for p in r] for r in rings])
    return sum(a if role == "outer" else -a
               for a, role in zip(info["area"], info["roles"]))


def rings_perimeter(rings: List[List[List[float]]]) -> float:
    """The perimeter of a surface of several rings: every ring's, holes too
    (a hole's border is border)."""
    return sum(ring_perimeter(r) for r in rings)


def rings_to_polygons(rings: List[List[List[float]]]) -> List[List[List[List[float]]]]:
    """Rings in :func:`check_rings`' order → polygons, each its island and the
    holes in it (``[[outer, hole, …], …]``): WKT's MULTIPOLYGON."""
    roles = ring_roles(rings)
    polys: List[List[List[List[float]]]] = []
    for ring, role in zip(rings, roles):
        if role == "outer" or not polys:
            polys.append([ring])
        else:
            polys[-1].append(ring)
    return polys


def surface_rings(data: Any) -> List[List[List[float]]]:
    """All the rings of a surface's data: ``data.rings`` when it has several,
    else ``[data.coords]``; ``[]`` when the vertices are not inline. For every
    reader that wants the whole surface and not only its first ring."""
    if not isinstance(data, dict):
        data = getattr(data, "data", None) or {}
    rings = data.get("rings")
    if isinstance(rings, (list, tuple)) and len(rings) > 1:
        return [[[float(v) for v in p] for p in r] for r in rings]
    coords = data.get("coords")
    return [[[float(v) for v in p] for p in coords]] if coords else []


def area_unit(unit: Optional[str]) -> str:
    """The unit of an area measured in ``unit`` (``m`` → ``m2``)."""
    return f"{unit or DEFAULT_UNIT}2"


def _non_negative_int(value: Any, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise AnnotationRegionError(f"{where} must be a non-negative int, got {value!r}")
    return value


class AnnotationRegionNode(Node):
    """The place a reading looked at: a region of an image, a passage of a
    text, a point / line / polyline on a 3D model, or a volume on it
    (``geometry_kind``).

    Everything below about ``shape_kind`` / ``rect`` / ``points`` / ``page``
    concerns ``geometry_kind == "region2d"``; the other kinds carry the fields
    listed after it.

    Attributes:
        node_type (str): ``"annotation_region"``.
        shape_kind (str): ``"rect"`` or ``"polygon"``. ``"mask"`` is phase 2 —
            declared in the datamodel, refused here, so nothing half-supports it.
        rect (list): ``[x, y, w, h]`` in [0,1] when ``shape_kind == "rect"``.
        points (list): ``[[x, y], …]`` in [0,1] when ``shape_kind == "polygon"``.
        page (int): page/frame index inside a multi-page or multi-image resource,
            0 for a plain single image. The collection abstraction the annotator
            iterates is 0-based, and so is this.
        resource_id (str): the image this region is on. The EDGE
            (``is_on_resource``) is the graph's statement; this field is the
            node's own copy of it, so a region is readable on its own — the same
            belt-and-braces the other nodes use for their anchors. For the 3D
            kinds it is the MODEL (an RM or a 3D document) the geometry is on.
        geometry_kind (str): one of :data:`GEOMETRY_KINDS`; ``"region2d"``
            when absent, which is what every older region is.
        start, end (int): ``passage`` — character offsets into the text as
            shown, ``0 <= start <= end``.
        text (str): ``passage`` — the quoted words.
        coords (list): 3D kinds — ``[[x, y, z], …]`` in the scene-local frame
            (glTF Y-up, metres); absent when the vertices are in a `.glb`
            resource (more than :func:`inline_max_vertices`).
        vertex_count (int): 3D kinds — how many vertices there are (the length
            of ``coords`` when they are inline).
        length (float): ``line`` / ``polyline`` — the measured length, the sum
            of the segments, in ``unit`` and ``crs``.
        area (float): ``surface`` — the area the closed ring encloses
            (:func:`ring_area`), in ``area_unit`` (``unit`` squared).
        perimeter (float): ``surface`` — the ring's perimeter, in ``unit``.
        rings (list): ``surface`` of several rings (node datamodel 1.6.93,
            MICRO-RIP5) — ``[[[x, y, z], …], …]``, islands counter-clockwise
            and holes clockwise around the normal of the largest ring, in
            :func:`check_rings`' order; ``coords`` is ``rings[0]``. Empty for
            a surface of one ring, which is written as before. The area is the
            islands' less the holes', the perimeter every ring's, the
            ``vertex_count`` every ring's vertices.
        unit (str): of the length and the perimeter; ``"m"``.
        crs (str): the frame of the coordinates and of the length; ``"local"``.

    A ``volume`` carries none of these: it is ON a model (``resource_id``, the
    ``is_on_resource`` edge) and its convex hulls and spheres are in the
    SemanticShape it reaches with ``has_semantic_shape`` — an annotation on the
    asset, not the proxy of a unit (``geometry.aton``,
    ``api.promote_region_to_proxy``).
    """

    node_type = "annotation_region"

    SHAPE_KINDS = ("rect", "polygon")
    #: Declared, not implemented: a raster mask needs a payload (a PNG, an RLE)
    #: and a place to keep it, which is the resource layer's problem and a
    #: decision of its own. Refusing it is honest; accepting it and storing
    #: nothing would not be.
    FUTURE_SHAPE_KINDS = ("mask",)

    def __init__(self,
                 node_id: str,
                 name: str,
                 shape_kind: str = "rect",
                 rect: Optional[List[float]] = None,
                 points: Optional[List[List[float]]] = None,
                 page: int = 0,
                 resource_id: Optional[str] = None,
                 description: str = "",
                 geometry_kind: Optional[str] = None,
                 start: Optional[int] = None,
                 end: Optional[int] = None,
                 text: Optional[str] = None,
                 vertex_count: Optional[int] = None,
                 length: Optional[float] = None,
                 unit: Optional[str] = None,
                 crs: Optional[str] = None,
                 coords: Optional[List[List[float]]] = None,
                 area: Optional[float] = None,
                 perimeter: Optional[float] = None,
                 rings: Optional[List[List[List[float]]]] = None):
        super().__init__(node_id=node_id, name=name, description=description)

        kind = geometry_kind or "region2d"
        if kind not in GEOMETRY_KINDS:
            raise AnnotationRegionError(
                f"geometry_kind must be one of {list(GEOMETRY_KINDS)}, got {geometry_kind!r}")
        self.geometry_kind = kind
        self.shape_kind: Optional[str] = None
        self.rect: List[float] = []
        self.points: List[List[float]] = []
        self.page = 0
        self.resource_id = resource_id
        self.start: Optional[int] = None
        self.end: Optional[int] = None
        self.text: Optional[str] = None
        self.vertex_count: Optional[int] = None
        self.length: Optional[float] = None
        self.area: Optional[float] = None
        self.perimeter: Optional[float] = None
        self.unit: Optional[str] = None
        self.crs: Optional[str] = None
        self.coords: List[List[float]] = []
        self.rings: List[List[List[float]]] = []

        if rings and kind not in AREA_KINDS:
            raise AnnotationRegionError(
                f"a {kind} has no rings; rings belong to {list(AREA_KINDS)}")
        if kind == "region2d":
            self._init_region2d(shape_kind, rect, points, page)
        elif kind == "passage":
            self._init_passage(start, end, text)
        elif kind in VOLUME_KINDS:
            pass           # the hulls and spheres are the SemanticShape's
        else:
            self._init_glb_kind(vertex_count, length, unit, crs, coords, area, perimeter,
                                rings)

        self.data: Dict[str, Any] = {"geometry_kind": self.geometry_kind}
        if kind == "region2d":
            self.data["shape_kind"] = self.shape_kind
            self.data["page"] = self.page
            if self.rect:
                self.data["rect"] = self.rect
            if self.points:
                self.data["points"] = self.points
        elif kind == "passage":
            self.data.update({"start": self.start, "end": self.end, "text": self.text})
        elif kind in VOLUME_KINDS:
            pass
        else:
            if self.coords:
                self.data["coords"] = self.coords
            if self.rings:
                self.data["rings"] = self.rings
            if self.vertex_count is not None:
                self.data["vertex_count"] = self.vertex_count
            if self.length is not None:
                self.data.update({"length": self.length, "unit": self.unit,
                                  "crs": self.crs})
            elif self.area is not None:
                self.data.update({"area": self.area, "perimeter": self.perimeter,
                                  "unit": self.unit, "area_unit": area_unit(self.unit),
                                  "crs": self.crs})
            elif self.crs is not None:
                self.data["crs"] = self.crs
        if self.resource_id:
            self.data["resource_id"] = self.resource_id

    # ── one initialiser per family of kinds ─────────────────────────────────

    def _init_passage(self, start, end, text) -> None:
        if start is None or end is None:
            raise AnnotationRegionError("a passage needs start and end offsets")
        self.start = _non_negative_int(start, "passage start")
        self.end = _non_negative_int(end, "passage end")
        if self.end < self.start:
            raise AnnotationRegionError(
                f"passage end {self.end} comes before start {self.start}")
        if text is not None and not isinstance(text, str):
            raise AnnotationRegionError(f"passage text must be a string, got {text!r}")
        # The quote is what survives an edit of the text; an empty one is allowed
        # (the offsets still say where) but never invented.
        self.text = text or ""

    def _init_glb_kind(self, vertex_count, length, unit, crs, coords=None,
                       area=None, perimeter=None, rings=None) -> None:
        kind = self.geometry_kind
        if rings:
            # 1.6.93 (MICRO-RIP5): several rings; one ring is coords, as before
            ordered = check_rings(rings)
            if coords and check_coords(kind, coords) != ordered[0]:
                raise AnnotationRegionError(
                    "a surface's coords is the first ring of its rings (the largest "
                    "island); they disagree")
            coords = ordered[0]
            if len(ordered) > 1:
                self.rings = ordered
                total = sum(len(r) for r in ordered)
                if vertex_count is not None and vertex_count != total:
                    raise AnnotationRegionError(
                        f"{kind}: vertex_count {vertex_count} but {total} vertices "
                        f"in its {len(ordered)} rings")
                self.coords = ordered[0]
                self.vertex_count = total
                self.area = rings_area(ordered)
                self.perimeter = rings_perimeter(ordered)
                self.unit = unit or DEFAULT_UNIT
                self.crs = crs or DEFAULT_CRS
                return
        if coords:
            self.coords = check_coords(kind, coords)
            if vertex_count is not None and vertex_count != len(self.coords):
                raise AnnotationRegionError(
                    f"{kind}: vertex_count {vertex_count} but {len(self.coords)} coords")
            vertex_count = len(self.coords)
            # the length of inline vertices is theirs: computed, never a second
            # number free to disagree with them
            if kind in MEASURE_KINDS:
                length = chain_length(self.coords)
            if kind in AREA_KINDS:
                area, perimeter = ring_area(self.coords), ring_perimeter(self.coords)
                unit = unit or DEFAULT_UNIT
            self.crs = crs or DEFAULT_CRS
        if vertex_count is not None:
            n = _non_negative_int(vertex_count, f"{kind} vertex_count")
            least = LEAST_VERTICES.get(kind, 2)
            if n < least:
                raise AnnotationRegionError(
                    f"a {kind} needs at least {least} vertices, got {n}")
            if kind == "line" and n != 2:
                raise AnnotationRegionError(
                    f"a line has exactly 2 vertices, got {n} (use polyline)")
            self.vertex_count = n
        if length is not None:
            if kind not in MEASURE_KINDS:
                raise AnnotationRegionError(
                    f"a {kind} measures no length; length belongs to "
                    f"{list(MEASURE_KINDS)}")
            if isinstance(length, bool) or not isinstance(length, (int, float)) \
                    or float(length) < 0:
                raise AnnotationRegionError(
                    f"length must be a non-negative number, got {length!r}")
            self.length = float(length)
            self.unit = unit or DEFAULT_UNIT
            self.crs = crs or DEFAULT_CRS
        if area is not None or perimeter is not None:
            if kind not in AREA_KINDS:
                raise AnnotationRegionError(
                    f"a {kind} measures no area; area belongs to {list(AREA_KINDS)}")
            for label, value in (("area", area), ("perimeter", perimeter)):
                if value is not None and (isinstance(value, bool) or not isinstance(
                        value, (int, float)) or float(value) < 0):
                    raise AnnotationRegionError(
                        f"{label} must be a non-negative number, got {value!r}")
            if area is None:
                raise AnnotationRegionError("a surface's perimeter comes with its area")
            self.area = float(area)
            self.perimeter = float(perimeter) if perimeter is not None else None
            self.unit = unit or DEFAULT_UNIT
            self.crs = crs or DEFAULT_CRS

    def _init_region2d(self, shape_kind, rect, points, page) -> None:
        if shape_kind in self.FUTURE_SHAPE_KINDS:
            raise AnnotationRegionError(
                f"shape_kind '{shape_kind}' is declared in the datamodel but not "
                f"implemented (phase 2); use one of {list(self.SHAPE_KINDS)}")
        if shape_kind not in self.SHAPE_KINDS:
            raise AnnotationRegionError(
                f"shape_kind must be one of {list(self.SHAPE_KINDS)}, got {shape_kind!r}")

        self.shape_kind = shape_kind
        self.rect: List[float] = []
        self.points: List[List[float]] = []

        if shape_kind == "rect":
            if rect is None:
                raise AnnotationRegionError("a rect region needs rect=[x, y, w, h]")
            if not isinstance(rect, (list, tuple)) or len(rect) != 4:
                raise AnnotationRegionError(
                    f"rect must be [x, y, w, h] in [0,1], got {rect!r}")
            x, y = _norm_pair([rect[0], rect[1]], "rect origin")
            w, h = _norm_pair([rect[2], rect[3]], "rect size")
            if w <= 0 or h <= 0:
                raise AnnotationRegionError(
                    "a rect region needs a positive width and height")
            if x + w > 1.0000001 or y + h > 1.0000001:
                raise AnnotationRegionError(
                    f"rect [{x}, {y}, {w}, {h}] runs off the image")
            self.rect = [x, y, w, h]
        else:
            if not points or not isinstance(points, (list, tuple)):
                raise AnnotationRegionError(
                    "a polygon region needs points=[[x, y], …]")
            if len(points) < 3:
                raise AnnotationRegionError(
                    f"a polygon needs at least 3 points, got {len(points)}")
            self.points = [_norm_pair(p, f"point {i}") for i, p in enumerate(points)]

        if isinstance(page, bool) or not isinstance(page, int) or page < 0:
            raise AnnotationRegionError(f"page must be a non-negative int, got {page!r}")
        self.page = page

    @property
    def is_glb_kind(self) -> bool:
        """True for the 3D kinds (point, line, polyline, surface). Historical name: their
        vertices are in ``coords`` unless there are more than
        :func:`inline_max_vertices` of them."""
        return self.geometry_kind in GLB_KINDS

    # ── the selector: one geometry, one string, both ways ────────────────────
    #
    # The RDF projection carries the geometry as a SELECTOR, the way the W3C Web
    # Annotation model does — a Media Fragment for a rectangle, an SVG-style
    # point list for a polygon. One string, parseable, and standard enough that
    # a consumer outside EM can act on it without reading our datamodel.
    #
    # It is DERIVED, never stored twice: `selector()` writes it and
    # `from_selector()` reads it, so there is no second copy of the geometry to
    # drift from the first.

    def selector(self) -> str:
        """The geometry as a selector string (percent units, 6 decimals).

        Fixed precision on purpose: this string is what the round-trip compares,
        and `repr(float)` differences would show up as a projection that is not
        isomorphic with itself.

        A ``passage`` is the RFC 5147 text fragment ``char=start,end`` — the
        text/plain twin of the Media Fragment, readable outside EM for the same
        reason. The 3D kinds have NO selector string: their vertices are
        ``coords`` (and leave for RDF as a GeoSPARQL WKT literal, not a
        selector). They return ``""``.
        """
        if self.geometry_kind == "passage":
            return f"char={self.start},{self.end}"
        if self.geometry_kind != "region2d":
            return ""
        if self.shape_kind == "rect":
            x, y, w, h = self.rect
            return "xywh=percent:" + ",".join(f"{v * 100:.6f}" for v in (x, y, w, h))
        pts = " ".join(f"{x * 100:.6f},{y * 100:.6f}" for x, y in self.points)
        return f"polygon(percent:{pts})"

    @classmethod
    def parse_selector(cls, selector: str) -> Dict[str, Any]:
        """Selector string → ``{shape_kind, rect|points}``, or raise.

        The exact inverse of :meth:`selector`; anything else is not a region we
        wrote, and guessing at a foreign syntax would invent geometry.
        """
        text = (selector or "").strip()
        if text.startswith("char="):
            parts = text[len("char="):].split(",")
            if len(parts) != 2:
                raise AnnotationRegionError(f"malformed passage selector: {selector!r}")
            try:
                start, end = int(parts[0]), int(parts[1])
            except ValueError:
                raise AnnotationRegionError(f"malformed passage selector: {selector!r}")
            return {"geometry_kind": "passage", "start": start, "end": end}
        if text.startswith("xywh=percent:"):
            parts = text[len("xywh=percent:"):].split(",")
            if len(parts) != 4:
                raise AnnotationRegionError(f"malformed rect selector: {selector!r}")
            return {"shape_kind": "rect",
                    "rect": [float(p) / 100.0 for p in parts]}
        if text.startswith("polygon(percent:") and text.endswith(")"):
            body = text[len("polygon(percent:"):-1].strip()
            points = []
            for chunk in body.split():
                xy = chunk.split(",")
                if len(xy) != 2:
                    raise AnnotationRegionError(
                        f"malformed polygon point {chunk!r} in {selector!r}")
                points.append([float(xy[0]) / 100.0, float(xy[1]) / 100.0])
            if len(points) < 3:
                raise AnnotationRegionError(
                    f"polygon selector with {len(points)} points: {selector!r}")
            return {"shape_kind": "polygon", "points": points}
        raise AnnotationRegionError(f"unrecognised region selector: {selector!r}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            self.node_id: {
                "name": self.name,
                "type": self.node_type,
                "description": self.description,
                "data": self.data,
            }
        }
