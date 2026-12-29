"""A WKT literal on its way to RDF and back (MICRO-CRS2, E.D. 29 Dec 2026).

==============================  ==============================================
the system of the literal       what is written
==============================  ==============================================
an EPSG code                    the numbers in the order of the register, and
                                beside them, on the thing that holds the
                                literal, ``dcterms:conformsTo
                                <http://www.opengis.net/doc/IS/geosparql/1.1>``
an EPSG code of unknown order   as in the graph (east, north), without the
                                sign; counted in the export report
any other (the local frame…)    as in the graph: the register does not speak
                                of it, and there is no sign
==============================  ==============================================

Reading: with the sign the numbers are in the order of the register; without
it they are east, north, as every release up to 1.6.0.dev251 wrote them.
"""

from __future__ import annotations

from typing import Callable, Optional

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS

from ..geometry.axis_order import (GEOSPARQL_1_1, NORTH_EAST, axis_order, crs_of_literal,
                                   epsg_number, swap_axes)

GEO = Namespace("http://www.opengis.net/ont/geosparql#")
REGISTER_ORDER = URIRef(GEOSPARQL_1_1)


def emit_wkt(holder: URIRef, predicate: URIRef, literal: str, ctx, report=None) -> Literal:
    """Write ``literal``, which is east, north, on ``holder``; returns what was
    written."""
    crs = crs_of_literal(literal)
    order = axis_order(crs)
    if order == NORTH_EAST:
        literal = swap_axes(literal)
    if order:
        ctx.add((holder, DCTERMS.conformsTo, REGISTER_ORDER))
    elif epsg_number(crs) is not None and report is not None:
        report.axis_order_unknown[crs] += 1
    out = Literal(literal, datatype=GEO.wktLiteral)
    ctx.add((holder, predicate, out))
    return out


def graph_order(store, holder, literal: str,
                doubt: Optional[Callable[[str, bool], None]] = None) -> str:
    """The inverse of :func:`emit_wkt`: ``literal`` in the order of the graph.
    ``doubt(crs, signed)`` is called when the file does not settle the order:
    no sign and a system with the north first, or the sign and a system whose
    order is not known."""
    crs = crs_of_literal(literal)
    if epsg_number(crs) is None:
        return literal
    order = axis_order(crs)
    signed = (holder, DCTERMS.conformsTo, REGISTER_ORDER) in store
    if doubt is not None and (order is None if signed else order == NORTH_EAST):
        doubt(crs, signed)
    return swap_axes(literal) if signed and order == NORTH_EAST else literal


def doubt_sentence(crs: str, signed: bool, n: int) -> str:
    """What the reader says, once per system, of ``n`` geometries."""
    many = f"{n} geometr{'y' if n == 1 else 'ies'} in {crs}"
    if signed:
        return (f"{many}: the file says they are in the order of the EPSG register, that "
                f"is not known for this code; the numbers are read as written")
    return (f"{many} read as east, north: the EPSG register puts the north first and the "
            f"file does not say it follows it (dcterms:conformsTo <{GEOSPARQL_1_1}>). "
            f"s3dgraphy wrote east, north up to 1.6.0.dev251; if the file comes from "
            f"other software, check that the two are not exchanged")


__all__ = ["GEO", "REGISTER_ORDER", "doubt_sentence", "emit_wkt", "graph_order"]
