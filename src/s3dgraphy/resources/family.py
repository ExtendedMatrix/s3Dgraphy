"""The family of a representation model — the master is a father without authority.

Decided by E.D. (4 Dec 2026, brain: *Il master è un padre senza autorità*,
which makes *Livelli e usi delle versioni 3D* and *La risorsa e i suoi file*
precise):

* an RM has no address of its own (:mod:`s3dgraphy.resources.rm_addresses`):
  it has a RESOURCE, and the resource has its VERSIONS. This module reads that
  family from the hat (an RM or an RM container) and answers what a «Versions»
  panel shows: the master (confirmed, proposed or absent), the distributions
  with their ``lod_level`` and ``use``, the alternatives (tilesets), and for a
  container its tiles with their levels;
* **polygonal geometry = distribution, tileset = alternative**, because a
  tileset cannot be edited (it does not enter Blender). E.D.: «distribution e
  alternativa sono voci di comodo»; the real line is editable yes / no. So no
  third TIER is added: an ALTERNATIVE is read (:func:`version_class`) from what
  the resource already declares — its packaging and media type, the rule
  ``alternatives.tileset`` of ``em_visual_rules.json`` — exactly as the
  alternatives of a container are computed and never stored;
* **the master is the most resolved version WITH COLOUR** (textures). It is
  PROPOSED automatically and CONFIRMED by the person (:func:`confirm_master`,
  ``data.master_confirmed``); it is never forced, and «no master» is a
  legitimate state: «master not available: the head of the family is …» (a
  model received without its master, an excavation too large for a textured
  maximum geometry);
* **the densest geometry without colour is not a master**: it is a
  distribution for print (``use: print``, :func:`mark_as_print`);
* **the density rule** (signed by E.D., same note): ``density = min(10 000,
  10 000 000 / area)`` polygons per m², a cap of 10 M polygons per piece, a
  floor of 500 / m² — beyond 20 000 m² the piece is split into tiles, each with
  its master within the cap. :func:`master_density` is the one function; the
  TERRITORY (beyond the floor: landscape surveys) is not implemented, the
  function says so and stops there.

QUESTION OPEN TO E.D. (MICRO-RS1, E): do the masters of the whole survey sit on
the CONTAINER, the tiles (child RMs) deriving from there? Nothing here depends
on the answer: a derivation is an edge (``lod_generation`` / ``dtc_derived_from``)
and :func:`family_of` reads a tile's chain up to wherever its root is.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from .files import _data, _is_resource, _node, resource_files
from .versions import (EDGE_HAS_LINKED, _lod_ordinal, asset_of, check_use,
                       versions_of)

# ── B2 · the density rule ───────────────────────────────────────────────────

#: polygons per m² at full density (up to :data:`FULL_DENSITY_AREA_M2`)
FULL_DENSITY = 10_000
#: the texturable cap of ONE piece, in polygons
PIECE_CAP = 10_000_000
#: the floor, polygons per m²: below it the piece is split into tiles
DENSITY_FLOOR = 500
#: the area up to which the density is full: PIECE_CAP / FULL_DENSITY
FULL_DENSITY_AREA_M2 = PIECE_CAP / FULL_DENSITY          # 1 000 m²
#: the area at which the descending density reaches the floor
FLOOR_AREA_M2 = PIECE_CAP / DENSITY_FLOOR                 # 20 000 m²

#: the three regimes of :func:`master_density`
REGIMES = ("full", "descending", "tiles")


def master_density(area_m2: float) -> Dict[str, Any]:
    """The density a master of ``area_m2`` square metres is made at.

    ``density = min(10 000, 10 000 000 / area)`` polygons per m²:

    * up to 1 000 m² — ``full``: 10 000 / m², the piece below 10 M polygons;
    * from 1 000 to 20 000 m² — ``descending``: the density drops so that the
      piece stays at 10 M (2 000 m² → 5 000 / m²; 10 000 m² → 1 000 / m²);
    * beyond 20 000 m² — ``tiles``: the floor (500 / m²) is reached, and the
      survey is split into tiles of at most 20 000 m², each with its master
      within the cap. ``tiles_needed`` is the least number of them. The
      TERRITORY (landscape surveys, where these densities are not reachable)
      is not implemented: ``territory_note`` says so.

    Returns ``{area_m2, regime, density, polygons, cap, floor, tiles_needed,
    territory_note}``; ``polygons`` the target count of the piece at that
    density (for ``tiles``, of each tile at the floor)."""
    try:
        area = float(area_m2)
    except (TypeError, ValueError):
        raise ValueError(f"an area in m² is a number, got {area_m2!r}")
    if not math.isfinite(area) or area <= 0:
        raise ValueError(f"an area in m² is a positive number, got {area_m2!r}")
    if area <= FULL_DENSITY_AREA_M2:
        regime, density = "full", float(FULL_DENSITY)
    elif area <= FLOOR_AREA_M2:
        regime, density = "descending", PIECE_CAP / area
    else:
        regime, density = "tiles", float(DENSITY_FLOOR)
    tiles = 1 if regime != "tiles" else math.ceil(area / FLOOR_AREA_M2)
    per_piece = area / tiles
    polygons = int(round(min(density * per_piece, PIECE_CAP)))
    note = ("" if regime != "tiles" else
            "beyond the floor: split into tiles, each with its master within the cap; "
            "the territorial representation (landscape surveys) is not implemented")
    return {"area_m2": area, "regime": regime, "density": density,
            "polygons": polygons, "cap": PIECE_CAP, "floor": DENSITY_FLOOR,
            "tiles_needed": tiles, "territory_note": note}


def density_check(polygons: Optional[float], area_m2: Optional[float]) -> Dict[str, Any]:
    """Whether a version of ``polygons`` over ``area_m2`` is WITHIN THE CAP,
    or must be split. ``{within_cap, split, polygons, cap, rule, why}``:
    ``within_cap`` None when the polygons are not known; ``split`` True when
    the piece is over the cap or the area is beyond the floor."""
    rule = master_density(area_m2) if area_m2 else None
    if polygons is None:
        return {"within_cap": None, "split": bool(rule and rule["regime"] == "tiles"),
                "polygons": None, "cap": PIECE_CAP, "rule": rule,
                "why": "the polygons of this version are not known"}
    p = float(polygons)
    within = p <= PIECE_CAP
    beyond = bool(rule and rule["regime"] == "tiles")
    if not within:
        why = f"{int(p):,} polygons: over the cap of {PIECE_CAP:,} per piece — split it"
    elif beyond:
        why = f"{rule['area_m2']:,.0f} m²: beyond the floor — split into {rule['tiles_needed']} tiles"
    else:
        why = f"{int(p):,} polygons: within the cap of {PIECE_CAP:,}"
    return {"within_cap": within, "split": (not within) or beyond, "polygons": int(p),
            "cap": PIECE_CAP, "rule": rule, "why": why}


# ── C · master, distribution, alternative ───────────────────────────────────

#: what a version is in its family — READ, never stored (no third tier)
VERSION_CLASSES = ("master", "distribution", "alternative")


def is_alternative(data: Dict[str, Any]) -> bool:
    """A version one cannot edit: a tileset (3D Tiles archive or directory),
    recognised by what it declares (``alternatives.is_tileset``)."""
    from .alternatives import is_tileset
    return bool(is_tileset(data or {}))


def version_class(data: Dict[str, Any]) -> str:
    """``alternative`` for a tileset (whatever tier it says — a tileset cannot
    be a master: it cannot be edited), ``master`` for a declared master,
    ``distribution`` otherwise."""
    if is_alternative(data):
        return "alternative"
    if (data or {}).get("tier") == "master":
        return "master"
    return "distribution"


_IMAGE_EXT = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".ktx2", ".exr", ".bmp", ".tga")


def textured_of(graph, res_id: str) -> Optional[bool]:
    """Whether a version has colour, from what the GRAPH says — True, False,
    or None when nothing says it (nothing is invented):

    * ``data.master_kind`` — ``complete`` yes, ``very_high_resolution`` no;
    * ``data.texture_count`` (a measure of the version) — > 0 yes, 0 no;
    * ``data.textured`` when a tool wrote it;
    * the files: an image among the members of a ``file_set`` (an obj's mtl
      calls its textures) says yes.

    A tool with the bytes at hand passes its own reader to :func:`family_of`
    (``master_stamp.is_textured`` reads an obj, a glTF, a PLY)."""
    node = _node(graph, res_id)
    if node is None:
        return None
    d = _data(node)
    kind = str(d.get("master_kind") or "")
    if kind == "complete":
        return True
    if kind == "very_high_resolution":
        return False
    tc = d.get("texture_count")
    if isinstance(tc, (int, float)) and not isinstance(tc, bool):
        return tc > 0
    if isinstance(d.get("textured"), bool):
        return d["textured"]
    try:
        files = resource_files(graph, res_id)
    except ValueError:
        files = []
    if len(files) > 1:
        for f in files:
            n = f.get("node")
            media = str(_data(n).get("media_type") or "") if n is not None else ""
            path = str(f.get("path") or "").lower()
            if media.startswith("image/") or path.endswith(_IMAGE_EXT):
                return True
    return None


def polygons_of(entry: Dict[str, Any]) -> Optional[int]:
    """The polygon count of a version: its ``primitives`` (faces, triangles,
    tris, polygons), else None."""
    prim = entry.get("primitives") or {}
    for k in ("faces", "triangles", "tris", "polygons"):
        v = prim.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return int(v)
    return None


def area_of(entry: Dict[str, Any]) -> Optional[float]:
    """The surface a version covers, when its measures give it: polygons over
    ``tris_per_m2`` (a measure without an objective, D1)."""
    p = polygons_of(entry)
    tpm = (entry.get("measures") or {}).get("tris_per_m2")
    if p and isinstance(tpm, (int, float)) and tpm > 0:
        return p / float(tpm)
    return None


# ── B · the family, and the master proposed ─────────────────────────────────

MASTER_STATES = ("confirmed", "proposed", "absent")
HAT_RM = ("representation_model", "representation_model_doc", "representation_model_sf")
HAT_CONTAINER = "RepresentationModelNodeGroup"
EDGE_MEMBER = "is_in_representation_model_group"


def _linked(graph, hat_id: str) -> List[str]:
    return sorted(e.edge_target for e in graph.edges
                  if e.edge_type == EDGE_HAS_LINKED and e.edge_source == hat_id
                  and _node(graph, e.edge_target) is not None
                  and _is_resource(_node(graph, e.edge_target)))


def _version_row(graph, entry: Dict[str, Any], textured: Optional[bool]) -> Dict[str, Any]:
    d = _data(_node(graph, entry["id"]))
    row = {k: entry.get(k) for k in ("id", "name", "lod_level", "level", "url",
                                     "size_bytes", "media_type", "checksum")}
    row["use"] = list(d.get("use") or entry.get("use") or [])
    row["tier"] = d.get("tier") or None
    row["packaging"] = d.get("packaging") or None
    row["class"] = version_class({**d, "url": d.get("url") or entry.get("url")})
    row["textured"] = textured
    row["polygons"] = polygons_of(entry)
    row["area_m2"] = area_of(entry)
    row["confirmed"] = bool(d.get("master_confirmed"))
    row["master_kind"] = d.get("master_kind") or None
    return row


def _resolution_key(r: Dict[str, Any]):
    p = r.get("polygons")
    size = r.get("size_bytes")
    size = size if isinstance(size, (int, float)) and not isinstance(size, bool) else -1
    ordinal = _lod_ordinal(r) if r.get("lod_level") else -1
    return (0 if p is not None else 1, -(p or 0), 0 if r.get("tier") == "master" else 1,
            ordinal, -size, str(r["id"]))


def family_of(graph, hat_id: str, *, area_m2: Optional[float] = None,
              textured: Optional[Callable[[Dict[str, Any]], Optional[bool]]] = None
              ) -> Dict[str, Any]:
    """The family of a hat — an RM (or RMDoc / RMSF) or an RM container.

    ``{hat, kind, head, master: {state, id, name, note, color_verified,
    density}, versions, distributions, alternatives, print_candidates, tiles}``

    * ``versions`` — every version of every asset the hat reaches with
      ``has_linked_resource`` (:func:`~s3dgraphy.resources.versions.versions_of`),
      each with its ``class`` (master | distribution | alternative), ``tier``,
      ``lod_level``, ``use``, ``packaging``, ``polygons``, ``textured``;
    * ``master.state`` — ``confirmed`` when a version carries
      ``data.master_confirmed`` (the person said it), ``proposed`` when the
      most resolved version WITH COLOUR is offered (``color_verified`` False
      when its colour is not known: it is offered after the coloured ones),
      ``absent`` when no version has colour: ``note`` «master not available:
      the head of the family is …». A tileset is never proposed;
    * ``print_candidates`` — versions without colour denser than the master
      (or with no master), not yet ``use: print``: the panel offers «Mark as
      print»;
    * ``master.density`` — :func:`density_check` of the master, the area given
      or read from its measures;
    * ``tiles`` — for a container, its member RMs, each with the summary of
      its own family (master state and the levels).

    ``textured`` is a reader a tool with the bytes passes (``entry →
    True/False/None``); else :func:`textured_of` reads the graph."""
    hat = _node(graph, hat_id)
    if hat is None:
        raise ValueError(f"{hat_id!r} is not a node of this graph")
    nt = str(getattr(hat, "node_type", "") or "")
    kind = "container" if nt == HAT_CONTAINER else ("rm" if nt in HAT_RM else "resource")
    starts = [hat_id] if kind == "resource" and _is_resource(hat) else _linked(graph, hat_id)
    assets: List[str] = []
    for r in starts:
        try:
            a = asset_of(graph, r)
        except ValueError:
            continue
        if a not in assets:
            assets.append(a)
    rows: List[Dict[str, Any]] = []
    seen = set()
    for a in sorted(assets):
        for e in versions_of(graph, a):
            if e["id"] in seen:
                continue
            seen.add(e["id"])
            tx = textured(e) if textured else None
            if tx is None:
                tx = textured_of(graph, e["id"])
            row = _version_row(graph, e, tx)
            row["asset_id"] = a
            rows.append(row)
    head = None
    if assets:
        h = _node(graph, sorted(assets)[0])
        head = {"id": h.node_id, "name": getattr(h, "name", "")}
    editable = [r for r in rows if r["class"] != "alternative"]
    confirmed = [r for r in editable if r["confirmed"] and r["textured"] is not False]
    coloured = sorted((r for r in editable if r["textured"] is True
                       and "print" not in r["use"]), key=_resolution_key)
    unknown = sorted((r for r in editable if r["textured"] is None
                      and "print" not in r["use"]), key=_resolution_key)
    master: Dict[str, Any]
    if confirmed:
        m = sorted(confirmed, key=_resolution_key)[0]
        master = {"state": "confirmed", "id": m["id"], "name": m["name"],
                  "color_verified": m["textured"] is True, "note": ""}
    elif coloured or unknown:
        m = (coloured or unknown)[0]
        master = {"state": "proposed", "id": m["id"], "name": m["name"],
                  "color_verified": bool(coloured),
                  "note": ("the most resolved version with colour" if coloured else
                           "the most resolved version; its colour is not known")}
    else:
        m = None
        hn = head["name"] if head else ""
        note = (f"master not available: the head of the family is {hn}" if head
                else "master not available: no resource")
        # a tileset's own word on its master (graph_compose.tileset_master):
        # the meshes it was tiled from, or why there is none
        said = ""
        for r in rows:
            if r["class"] == "alternative":
                from .graph_compose import tileset_master
                try:
                    tm = tileset_master(graph, r["id"])
                except ValueError:
                    continue
                if tm["declared"] or tm["unavailable"]:
                    said = tm["say_it"]
                    break
        master = {"state": "absent", "id": None, "name": None, "color_verified": False,
                  "note": note, "tileset_says": said}
    if m is not None:
        area = area_m2 if area_m2 else m.get("area_m2")
        master["density"] = density_check(m.get("polygons"), area)
    else:
        master["density"] = None
    mp = (m or {}).get("polygons")

    def denser(r):
        # without colour and denser than the master (or nothing to compare)
        return m is None or mp is None or r.get("polygons") is None or r["polygons"] > mp

    prints = [r["id"] for r in sorted(editable, key=_resolution_key)
              if r["textured"] is False and "print" not in r["use"] and denser(r)]
    for r in rows:
        r["is_master"] = m is not None and r["id"] == m["id"]
    out = {"hat": hat_id, "kind": kind, "head": head, "master": master,
           "versions": rows,
           "distributions": [r for r in rows if r["class"] != "alternative" and not r["is_master"]],
           "alternatives": [r for r in rows if r["class"] == "alternative"],
           "print_candidates": prints, "tiles": []}
    if kind == "container":
        members = sorted({e.edge_source for e in graph.edges
                          if e.edge_type == EDGE_MEMBER and e.edge_target == hat_id})
        for mid in members:
            mn = _node(graph, mid)
            if mn is None:
                continue
            sub = family_of(graph, mid, textured=textured) if _linked(graph, mid) or \
                str(getattr(mn, "node_type", "")) == HAT_CONTAINER else None
            out["tiles"].append({
                "id": mid, "name": getattr(mn, "name", ""),
                "node_type": getattr(mn, "node_type", ""),
                "master_state": (sub or {}).get("master", {}).get("state"),
                "levels": [r.get("lod_level") or r.get("level") or (r["class"])
                           for r in (sub or {}).get("versions", [])],
            })
    return out


def propose_master(graph, hat_id: str, **kw) -> Dict[str, Any]:
    """The master part of :func:`family_of`: ``{state, id, name, note,
    color_verified, density}``."""
    return family_of(graph, hat_id, **kw)["master"]


# ── the two gestures of the panel ───────────────────────────────────────────

def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def confirm_master(graph, res_id: str, *, by: Optional[str] = None,
                   at: Optional[str] = None) -> Dict[str, Any]:
    """«Confirm as master»: the person says this version is the master.

    Writes ``tier: master``, ``master_kind: complete`` (a master has colour)
    and ``data.master_confirmed = {by, at}``; drops ``print`` from its uses.
    Refuses a tileset (it cannot be edited) and a version declared without
    colour (``master_kind: very_high_resolution``, ``texture_count: 0``): that
    is a version for print. Any other CONFIRMED master of the same family
    loses its confirmation (one master per family; its tier stays, it is the
    person's to change). Returns ``{id, before, after, unconfirmed}``."""
    node = _node(graph, res_id)
    if node is None or not _is_resource(node):
        raise ValueError(f"{res_id!r} is not a resource of this graph")
    d = _data(node)
    if is_alternative(d):
        raise ValueError("a tileset cannot be a master: it cannot be edited")
    if textured_of(graph, res_id) is False:
        raise ValueError("a version without colour is not a master: mark it as print")
    before = {k: d.get(k) for k in ("tier", "master_kind", "master_confirmed", "use")}
    unconfirmed: List[str] = []
    try:
        asset = asset_of(graph, res_id)
        for e in versions_of(graph, asset):
            if e["id"] != res_id:
                od = _data(_node(graph, e["id"]))
                if od.pop("master_confirmed", None) is not None:
                    unconfirmed.append(e["id"])
    except ValueError:
        pass
    node.set_tier("master")
    node.set_master_kind("complete")
    d["master_confirmed"] = {"by": by or "", "at": at or _now()}
    if d.get("use"):
        d["use"] = [u for u in d["use"] if u != "print"]
        if not d["use"]:
            d.pop("use")
    after = {k: d.get(k) for k in ("tier", "master_kind", "master_confirmed", "use")}
    return {"id": res_id, "before": before, "after": after, "unconfirmed": unconfirmed}


def mark_as_print(graph, res_id: str) -> Dict[str, Any]:
    """«Mark as print»: a geometry without colour is a distribution for print.

    Writes ``tier: distribution``, adds ``print`` to ``data.use``, drops
    ``master_kind`` and ``master_confirmed`` (they are a master's). Refuses a
    tileset. Returns ``{id, before, after}``."""
    node = _node(graph, res_id)
    if node is None or not _is_resource(node):
        raise ValueError(f"{res_id!r} is not a resource of this graph")
    d = _data(node)
    if is_alternative(d):
        raise ValueError("a tileset is an alternative, not a version for print")
    before = {k: d.get(k) for k in ("tier", "master_kind", "master_confirmed", "use")}
    node.set_tier("distribution")
    d.pop("master_kind", None)
    d.pop("master_confirmed", None)
    d["use"] = check_use(list(d.get("use") or []) + ["print"])
    after = {k: d.get(k) for k in ("tier", "master_kind", "master_confirmed", "use")}
    return {"id": res_id, "before": before, "after": after}
