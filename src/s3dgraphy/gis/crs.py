"""The CRS of a GIS file, and the rule «same grid, different code».

A layer DECLARES its CRS (``data.crs``), and it may differ from the graph's by
code alone. The 2015 total-station shapefiles of Templu Mare say EPSG:31700
(«Dealul Piscului 1970 / Stereo 70», deprecated); the study says EPSG:3844
(«Pulkovo 1942(58) / Stereo70»). Same projection (oblique stereographic, 46°N
25°E, k 0.99975, FE/FN 500 000), same ellipsoid (Krassowsky 1940): the numbers
are the same numbers. E.D. converted the study's code on 23 Oct 2026 keeping
the shift — EMStudio's ``georef.ts`` (conversionPatch, sameGrid) does the same.

:data:`SAME_GRID` lists such families; :func:`same_grid` answers for two codes.
A pair outside the table is NOT the same grid: it needs a reprojection
(:func:`s3dgraphy.api.reproject`), never a silent overlay.
"""

from __future__ import annotations

import os
import re
from typing import Optional

from ..geometry.frame import normalise_crs

#: families of EPSG codes that name the same grid (the coordinates are the
#: same numbers); the first of each family is the current code
SAME_GRID = (
    ("EPSG:3844", "EPSG:31700"),   # Stereo 70: Pulkovo 1942(58) ↔ Dealul Piscului 1970 (deprecated)
)

#: a projection NAME (an ESRI .prj carries no AUTHORITY) → its EPSG code
_NAMES = (
    (re.compile(r"dealul[ _]piscului[ _]1970.*stereo[ _]?70", re.I), "EPSG:31700"),
    (re.compile(r"pulkovo[ _]1942.*58.*stereo[ _]?70", re.I), "EPSG:3844"),
    (re.compile(r"stereo[ _]?70", re.I), "EPSG:3844"),
)


def same_grid(a, b) -> bool:
    """True when the two CRS are the same code, or two codes of one grid."""
    a, b = normalise_crs(a), normalise_crs(b)
    if not a or not b:
        return False
    if a == b:
        return True
    return any(a in fam and b in fam for fam in SAME_GRID)


def current_code(crs) -> Optional[str]:
    """The current code of a grid family (EPSG:31700 → EPSG:3844); else as is."""
    c = normalise_crs(crs)
    for fam in SAME_GRID:
        if c in fam:
            return fam[0]
    return c


def crs_of_prj(text: str) -> Optional[str]:
    """The CRS a WKT1 ``.prj`` / ``.qpj`` declares: the OUTERMOST
    ``AUTHORITY["EPSG", n]`` (the last in the text), else the projection's
    name looked up in a short table; None when neither says it."""
    if not text:
        return None
    hits = re.findall(r'AUTHORITY\s*\[\s*"EPSG"\s*,\s*"?(\d+)"?\s*\]', text, re.I)
    if hits and text.strip().upper().startswith(("PROJCS", "GEOGCS", "COMPD_CS")):
        return f"EPSG:{hits[-1]}"
    m = re.match(r'\s*PROJCS\s*\[\s*"([^"]+)"', text, re.I)
    name = m.group(1) if m else text[:200]
    for rx, code in _NAMES:
        if rx.search(name):
            return code
    tm = _tm_by_params(text)
    if tm:
        return tm
    # a bare geographic WGS 84 (ESRI writes no AUTHORITY): EPSG:4326
    if text.strip().upper().startswith("GEOGCS") and re.search(r"WGS[_ ]?(19)?84", text, re.I):
        return "EPSG:4326"
    return None


def is_geographic(crs) -> bool:
    """True for a CRS in degrees (EPSG 4xxx: WGS 84, ETRS89 geographic…)."""
    c = normalise_crs(crs) or ""
    m = re.match(r"EPSG:(\d+)$", c)
    return bool(m) and 4000 <= int(m.group(1)) < 5000


def coherence(crs, bbox) -> Optional[str]:
    """Why ``crs`` cannot be the CRS of coordinates spanning ``bbox`` (x0, y0,
    x1, y1), or None when nothing says it is wrong. A geographic CRS with
    numbers beyond ±180 / ±90 is WRONG (MICRO-PT12: the base of Metro C says
    WGS 84 and holds Gauss-Boaga metres); a projected one with numbers that
    all fit in degrees is suspicious."""
    if not crs or not bbox:
        return None
    x0, y0, x1, y1 = [float(v) for v in bbox]
    if is_geographic(crs):
        if max(abs(x0), abs(x1)) > 180 or max(abs(y0), abs(y1)) > 90:
            return (f"{crs} is in degrees, the coordinates are not (x {x0:.0f}…{x1:.0f}, "
                    f"y {y0:.0f}…{y1:.0f}): they are metres of a projected CRS")
        return None
    if max(abs(x0), abs(x1)) <= 180 and max(abs(y0), abs(y1)) <= 90:
        return f"{crs} is in metres, the coordinates all fit in degrees (x {x0}…{x1}, y {y0}…{y1})"
    return None


#: a Transverse Mercator .prj with no AUTHORITY, told by its parameters
#: (central meridian, false easting, ellipsoid) — MICRO-PT12: the Gauss-Boaga
#: contours of Metro C say «Transverse_Mercator», CM 15, FE 2 520 000, Hayford
#: («intl»): Monte Mario / Italy zone 2 (EPSG:3004), confirmed by E.D. 8 Dec 2026
_TM_PARAMS = (
    (15.0, 2520000.0, ("intl", "hayford", "international"), "EPSG:3004"),   # Monte Mario / Italy zone 2
    (9.0, 1500000.0, ("intl", "hayford", "international"), "EPSG:3003"),    # Monte Mario / Italy zone 1
)


def _tm_by_params(text: str) -> Optional[str]:
    if not re.search(r"transverse[_ ]mercator", text, re.I):
        return None
    def par(name):
        m = re.search(r'PARAMETER\s*\[\s*"%s"\s*,\s*(-?[\d.]+)' % name, text, re.I)
        return float(m.group(1)) if m else None
    cm, fe = par("central_meridian"), par("false_easting")
    low = text.lower()
    for want_cm, want_fe, ells, code in _TM_PARAMS:
        if cm is not None and fe is not None and abs(cm - want_cm) < 1e-6 and abs(fe - want_fe) < 0.5 \
                and any(e in low for e in ells):
            return code
    return None


def crs_of_shapefile(shp_path: str) -> Optional[str]:
    """The CRS of a shapefile from its companions: ``.qpj`` (QGIS, with the
    AUTHORITY) first, then ``.prj``."""
    base, _ = os.path.splitext(shp_path)
    for ext in (".qpj", ".prj", ".QPJ", ".PRJ"):
        p = base + ext
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8", errors="replace") as fh:
                crs = crs_of_prj(fh.read())
            if crs:
                return crs
    return None
