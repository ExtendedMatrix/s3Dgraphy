"""The order of the axes of an EPSG system, at the border with RDF
(MICRO-CRS2, E.D. 29 Dec 2026).

A graph and its em.json always hold a coordinate as **east, north** (x, y).
GeoSPARQL 1.1 (OGC 22-047r1, requirement 16) reads a ``geo:wktLiteral`` in the
order the EPSG register gives to its system, and for some systems (3844, 31700,
6708, 4326) that is **north, east**. So the two numbers are exchanged when a
literal leaves for RDF and exchanged back when it is read, and nowhere else:
:mod:`s3dgraphy.geometry.wkt` keeps writing east, north, because the em.json
uses it too.

The order comes from ``JSON_config/epsg_axis_order.json``, written from the
register by ``python -m s3dgraphy.tools.epsg_axis_order``: no dependency on
pyproj. A code that is not there, or whose axes run south, west or both north
(polar systems), has no known order: nothing is guessed.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import FrozenSet, Optional, Tuple

from .wkt import crs_of_iri

#: the IRI the OGC gives to GeoSPARQL 1.1: «External identifier of this OGC
#: document», on the title page of OGC 22-047r1. Written with
#: ``dcterms:conformsTo`` beside a literal, it says the literal is in the order
#: of the register
GEOSPARQL_1_1 = "http://www.opengis.net/doc/IS/geosparql/1.1"

NORTH_EAST = "north_east"
EAST_NORTH = "east_north"

TABLE = Path(__file__).resolve().parents[1] / "JSON_config" / "epsg_axis_order.json"

_EPSG = re.compile(r"(?i)epsg:(\d+)")
_HEAD = re.compile(r"\s*<([^>]*)>")
#: the first two numbers of a vertex: after «(» or «,»
_PAIR = re.compile(r"([(,]\s*)([^\s(),]+)(\s+)([^\s(),]+)")


def _codes(text: str) -> FrozenSet[int]:
    out = set()
    for part in text.split():
        first, _, last = part.partition("-")
        out.update(range(int(first), int(last or first) + 1))
    return frozenset(out)


@lru_cache(maxsize=1)
def _table() -> Tuple[FrozenSet[int], FrozenSet[int]]:
    doc = json.loads(TABLE.read_text(encoding="utf-8"))
    return _codes(doc[NORTH_EAST]), _codes(doc[EAST_NORTH])


def epsg_number(crs: Optional[str]) -> Optional[int]:
    """``"EPSG:3844"`` → 3844; None for any other system."""
    m = _EPSG.fullmatch((crs or "").strip())
    return int(m.group(1)) if m else None


def axis_order(crs: Optional[str]) -> Optional[str]:
    """:data:`NORTH_EAST`, :data:`EAST_NORTH`, or None: not an EPSG code, or a
    code whose order is not known."""
    code = epsg_number(crs)
    north, east = _table()
    return NORTH_EAST if code in north else EAST_NORTH if code in east else None


def crs_of_literal(literal: str) -> str:
    """The system a WKT literal names at its head (``"local"`` without one)."""
    m = _HEAD.match(literal or "")
    return crs_of_iri(m.group(1) if m else None)


def swap_axes(literal: str) -> str:
    """The same literal with the first two numbers of every vertex exchanged,
    whatever its shape; the height stays third and no digit is rewritten.
    Applied twice it gives the literal back."""
    m = _HEAD.match(literal or "")
    cut = m.end() if m else 0
    return literal[:cut] + _PAIR.sub(r"\1\4\3\2", literal[cut:])


__all__ = ["EAST_NORTH", "GEOSPARQL_1_1", "NORTH_EAST", "TABLE", "axis_order",
           "crs_of_literal", "epsg_number", "swap_axes"]
