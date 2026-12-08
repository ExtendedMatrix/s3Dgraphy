"""A GeoPackage read without GDAL: it is SQLite (MICRO-GIS-BASE, 6 Nov 2026).

What a GeoPackage says of itself, read from its own tables:

* ``gpkg_contents`` — the layers (``table_name``, ``data_type`` features |
  tiles | attributes), each with its bbox (``min_x…max_y``, optional) and its
  ``srs_id``;
* ``gpkg_spatial_ref_sys`` — ``srs_id`` → ``organization`` +
  ``organization_coordsys_id`` (``EPSG``, 3844): the CRS, declared;
* ``gpkg_geometry_columns`` — the geometry column of a features table, its
  type, ``z`` (0 no, 1 yes, 2 maybe).

A GeoPackage holds several layers: the one a resource points at is
``data.layer``. The file is opened READ-ONLY (``mode=ro`` URI): a GeoPackage
in somebody's archive is never touched, not even its WAL.
"""

from __future__ import annotations

import os
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

from .geojson import summarise
from .wkb import read_gpkg_geometry


class GeoPackageError(ValueError):
    pass


def _open(path: str) -> sqlite3.Connection:
    if not os.path.isfile(path):
        raise GeoPackageError(f"no such file: {path}")
    uri = "file:" + os.path.abspath(path).replace("?", "%3F").replace("#", "%23") + "?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True)
        con.execute("SELECT 1 FROM gpkg_contents LIMIT 1")
    except sqlite3.DatabaseError as exc:
        raise GeoPackageError(f"not a GeoPackage ({exc})") from exc
    return con


def _crs(con: sqlite3.Connection, srs_id: Any) -> Optional[str]:
    if srs_id is None:
        return None
    row = con.execute("SELECT organization, organization_coordsys_id FROM gpkg_spatial_ref_sys "
                      "WHERE srs_id = ?", (srs_id,)).fetchone()
    if not row:
        return None
    org, code = row
    if str(org or "").upper() == "NONE" or code in (None, -1, 0):
        return None
    return f"{str(org).upper()}:{int(code)}"


def gpkg_layers(path: str) -> List[Dict[str, Any]]:
    """The layers of the GeoPackage: ``[{name, data_type, crs, bbox,
    geometry_column, geometry_type, z, identifier}]`` in the file's order."""
    con = _open(path)
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(gpkg_contents)")}
        rows = con.execute("SELECT table_name, data_type, identifier, min_x, min_y, max_x, max_y, srs_id "
                           "FROM gpkg_contents ORDER BY rowid" if "srs_id" in cols else
                           "SELECT table_name, data_type, identifier, min_x, min_y, max_x, max_y, NULL "
                           "FROM gpkg_contents ORDER BY rowid").fetchall()
        geom = {}
        try:
            for t, c, gt, z in con.execute("SELECT table_name, column_name, geometry_type_name, z "
                                           "FROM gpkg_geometry_columns"):
                geom[t] = (c, gt, z)
        except sqlite3.DatabaseError:
            pass
        out = []
        for name, dtype, ident, x0, y0, x1, y1, srs in rows:
            g = geom.get(name)
            bbox = [x0, y0, x1, y1] if None not in (x0, y0, x1, y1) else None
            out.append({"name": name, "data_type": dtype, "identifier": ident or name,
                        "crs": _crs(con, srs), "bbox": bbox,
                        "geometry_column": g[0] if g else None,
                        "geometry_type": (g[1].title().replace("string", "String") if g and g[1] else None),
                        "z": g[2] if g else None})
        return out
    finally:
        con.close()


def read_gpkg_layer(path: str, layer: Optional[str] = None) -> Dict[str, Any]:
    """One features layer (the first, when ``layer`` is None): ``{layer,
    crs, geometry_type, has_z, bbox, bbox_declared, z_range, fields,
    features, layers}``. ``bbox`` is the one MEASURED on the features (the
    contents' bbox is optional and may be stale): ``bbox_declared`` keeps it."""
    layers = gpkg_layers(path)
    feats_layers = [x for x in layers if x["data_type"] == "features"]
    if not feats_layers:
        raise GeoPackageError("the GeoPackage has no features layer")
    pick = next((x for x in feats_layers if x["name"] == layer), None) if layer else feats_layers[0]
    if pick is None:
        raise GeoPackageError(f"no features layer {layer!r} (there are: "
                              f"{', '.join(x['name'] for x in feats_layers)})")
    con = _open(path)
    try:
        gcol = pick["geometry_column"] or "geom"
        cols = [r[1] for r in con.execute(f'PRAGMA table_info("{pick["name"]}")')]
        attrs = [c for c in cols if c != gcol]
        q = ", ".join(f'"{c}"' for c in attrs + [gcol])
        feats = []
        for i, row in enumerate(con.execute(f'SELECT {q} FROM "{pick["name"]}"')):
            g = read_gpkg_geometry(row[-1])
            if not g:
                continue
            a = {k: v for k, v in zip(attrs, row[:-1]) if not isinstance(v, bytes)}
            feats.append({"index": i, "type": g["type"], "coords": g["coords"], "attributes": a})
    finally:
        con.close()
    s = summarise(feats)
    fields = [c for c in attrs if c.lower() != "fid"] if feats else attrs
    return {"layer": pick["name"], "crs": pick["crs"], **s,
            "geometry_type": s["geometry_type"] or pick["geometry_type"],
            "bbox": s["bbox"] or pick["bbox"], "bbox_declared": pick["bbox"],
            "fields": fields, "features": feats,
            "layers": [{k: x[k] for k in ("name", "data_type", "crs", "geometry_type")} for x in layers]}


# ── writing (MICRO-PT13: the classes of the carta degli interri) ─────────────

def _wkb_multipolygon(polygons: List[List[List[List[float]]]]) -> bytes:
    import struct  # noqa: PLC0415
    out = struct.pack("<BII", 1, 6, len(polygons))
    for rings in polygons:
        out += struct.pack("<BII", 1, 3, len(rings))
        for ring in rings:
            out += struct.pack("<I", len(ring)) + b"".join(struct.pack("<dd", float(p[0]), float(p[1])) for p in ring)
    return out


def _gpkg_blob_env(srs_id: int, wkb: bytes, bbox: List[float]) -> bytes:
    """A GeoPackage geometry blob with its xy envelope (flags: little endian,
    envelope kind 1)."""
    import struct  # noqa: PLC0415
    return b"GP" + bytes([0, 0b00000011]) + struct.pack("<i", int(srs_id)) + struct.pack("<dddd", *bbox) + wkb


def write_gpkg_polygons(path: str, layer: str, features: List[Dict[str, Any]], *,
                        epsg: Optional[int], fields: Optional[List[Tuple[str, str]]] = None,
                        description: str = "", overwrite: bool = False) -> Dict[str, Any]:
    """A GeoPackage (OGC 12-128r18, no GDAL) with ONE features layer of
    MULTIPOLYGONs: ``features`` = ``[{polygons: [[outer, hole…], …],
    properties: {…}}]`` (rings closed or not, in the CRS ``EPSG:<epsg>``);
    ``fields`` = ``[(name, "TEXT"|"REAL"|"INTEGER")]`` (default: from the first
    feature). The file is CREATED: an existing one is refused unless
    ``overwrite`` (the caller's own output, written again). ``{path, layer,
    features, bbox}``."""
    import os  # noqa: PLC0415
    if os.path.exists(path) and overwrite:
        os.remove(path)
    if os.path.exists(path):
        raise GeoPackageError(f"{os.path.basename(path)} exists: a GeoPackage is written new, never over another")
    srs = int(epsg) if epsg else 0
    if fields is None:
        first = (features[0].get("properties") if features else {}) or {}
        fields = [(k, "REAL" if isinstance(v, float) else "INTEGER" if isinstance(v, int) and not isinstance(v, bool)
                   else "TEXT") for k, v in first.items()]
    con = sqlite3.connect(path)
    try:
        con.execute("PRAGMA application_id = 1196444487")  # 'GPKG'
        con.execute("PRAGMA user_version = 10400")
        con.execute("CREATE TABLE gpkg_spatial_ref_sys (srs_name TEXT NOT NULL, srs_id INTEGER PRIMARY KEY, "
                    "organization TEXT NOT NULL, organization_coordsys_id INTEGER NOT NULL, definition TEXT NOT NULL, "
                    "description TEXT)")
        con.executemany("INSERT INTO gpkg_spatial_ref_sys VALUES (?,?,?,?,?,?)", [
            ("Undefined cartesian SRS", -1, "NONE", -1, "undefined", None),
            ("Undefined geographic SRS", 0, "NONE", 0, "undefined", None),
            ("WGS 84 geodetic", 4326, "EPSG", 4326, "undefined", None)])
        if srs and srs not in (4326,):
            con.execute("INSERT INTO gpkg_spatial_ref_sys VALUES (?,?,?,?,?,?)",
                        (f"EPSG:{srs}", srs, "EPSG", srs, "undefined", None))
        con.execute("CREATE TABLE gpkg_contents (table_name TEXT NOT NULL PRIMARY KEY, data_type TEXT NOT NULL, "
                    "identifier TEXT UNIQUE, description TEXT DEFAULT '', last_change DATETIME NOT NULL DEFAULT "
                    "(strftime('%Y-%m-%dT%H:%M:%fZ','now')), min_x DOUBLE, min_y DOUBLE, max_x DOUBLE, max_y DOUBLE, "
                    "srs_id INTEGER)")
        con.execute("CREATE TABLE gpkg_geometry_columns (table_name TEXT NOT NULL, column_name TEXT NOT NULL, "
                    "geometry_type_name TEXT NOT NULL, srs_id INTEGER NOT NULL, z TINYINT NOT NULL, m TINYINT NOT NULL, "
                    "CONSTRAINT pk_geom_cols PRIMARY KEY (table_name, column_name))")
        cols = ", ".join(f'"{n}" {t}' for n, t in fields)
        con.execute(f'CREATE TABLE "{layer}" (fid INTEGER PRIMARY KEY AUTOINCREMENT, geom MULTIPOLYGON'
                    + (f", {cols}" if cols else "") + ")")
        allb = [float("inf"), float("inf"), float("-inf"), float("-inf")]
        names = [n for n, _ in fields]
        for f in features:
            polys = []
            for rings in f.get("polygons") or []:
                rr = []
                for ring in rings:
                    ring = [list(p[:2]) for p in ring]
                    if ring and ring[0] != ring[-1]:
                        ring.append(list(ring[0]))
                    rr.append(ring)
                polys.append(rr)
            xs = [p[0] for rr in polys for ring in rr for p in ring]
            ys = [p[1] for rr in polys for ring in rr for p in ring]
            if not xs:
                continue
            bb = [min(xs), max(xs), min(ys), max(ys)]
            allb = [min(allb[0], bb[0]), min(allb[1], bb[2]), max(allb[2], bb[1]), max(allb[3], bb[3])]
            blob = _gpkg_blob_env(srs, _wkb_multipolygon(polys), bb)
            props = f.get("properties") or {}
            con.execute(f'INSERT INTO "{layer}" (geom' + "".join(f', "{n}"' for n in names) + ") VALUES (?"
                        + ",?" * len(names) + ")", [blob] + [props.get(n) for n in names])
        bbox = None if allb[0] == float("inf") else allb
        con.execute("INSERT INTO gpkg_contents (table_name, data_type, identifier, description, min_x, min_y, max_x, "
                    "max_y, srs_id) VALUES (?,?,?,?,?,?,?,?,?)",
                    (layer, "features", layer, description, *(bbox or [None] * 4), srs))
        con.execute("INSERT INTO gpkg_geometry_columns VALUES (?,?,?,?,?,?)", (layer, "geom", "MULTIPOLYGON", srs, 0, 0))
        con.commit()
    finally:
        con.close()
    return {"path": path, "layer": layer, "features": len(features), "bbox": bbox}


def write_polygons_geojson(path: str, features: List[Dict[str, Any]], crs: Optional[str], *,
                           name: str = "") -> None:
    """The same features (``[{polygons, properties}]``) as a GeoJSON
    FeatureCollection of MultiPolygons, the CRS declared as the line writer
    does (:func:`s3dgraphy.gis.geojson.write_lines_geojson`)."""
    import json  # noqa: PLC0415
    from ..geometry.frame import normalise_crs  # noqa: PLC0415
    doc: Dict[str, Any] = {"type": "FeatureCollection"}
    if name:
        doc["name"] = name
    c = normalise_crs(crs)
    if c and c != "EPSG:4326" and c.startswith("EPSG:"):
        doc["crs"] = {"type": "name", "properties": {"name": f"urn:ogc:def:crs:EPSG::{c.split(':', 1)[1]}"}}
    feats = []
    for f in features:
        polys = []
        for rings in f.get("polygons") or []:
            rr = []
            for ring in rings:
                ring = [[round(float(p[0]), 3), round(float(p[1]), 3)] for p in ring]
                if ring and ring[0] != ring[-1]:
                    ring.append(list(ring[0]))
                rr.append(ring)
            polys.append(rr)
        feats.append({"type": "Feature", "properties": dict(f.get("properties") or {}),
                      "geometry": {"type": "MultiPolygon", "coordinates": polys}})
    doc["features"] = feats
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
