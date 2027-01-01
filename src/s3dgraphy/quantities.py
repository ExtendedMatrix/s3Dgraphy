"""Two readings of a quantity: the same or not (MICRO-MIS2, E.D. 26 Dec 2026).

An extractor that reads a property keeps the value it read and, since 1.6.95,
the unit that value was in (``data.read_unit``,
:func:`s3dgraphy.property_source.read_property`). A diagnostic that asks «has
the source moved on?» compares QUANTITIES, not numbers: 60 cm then 0.60 m is
the same reading, 60 cm then 60 m is not.

This is not a unit library. It knows the units the qualia declare
(``em_qualia_types.json``, ``units``) that are a factor of one another —
length, area, volume, mass, force, time — and nothing else; a unit it does not
know is compared as text, number and unit both (``Mohs`` with ``Mohs``).

METRES BY DEFAULT (MICRO-SMK3, E.D. 1 Jan 2027, 17:06: «diamo per scontato i
metri e va messo nel grafo a livello dell'autore generale o della
geoposition»). Every length measured in a graph is in metres, areas in m2,
volumes in m3, unless the graph declares otherwise, once, on its
``GeoPositionNode`` (``data.measure_unit``, :func:`graph_unit`); a value that
differs carries its own ``data.unit``. A value without a unit is in the unit
of the graph: :func:`same_quantity` reads it so, and :func:`default_unit`
gives the unit a quale's value has when it says none (``default_unit`` of the
quale in ``em_qualia_types.json``, in the unit of the graph).
"""

from __future__ import annotations

import math
from typing import Any, Optional, Tuple

#: unit → (dimension, factor to the dimension's base unit)
UNITS = {
    "m": ("length", 1.0), "cm": ("length", 0.01), "mm": ("length", 0.001),
    "km": ("length", 1000.0), "ft": ("length", 0.3048),
    "m2": ("area", 1.0), "cm2": ("area", 1e-4), "mm2": ("area", 1e-6), "km2": ("area", 1e6),
    "m3": ("volume", 1.0), "cm3": ("volume", 1e-6), "l": ("volume", 1e-3), "ml": ("volume", 1e-6),
    "kg": ("mass", 1.0), "g": ("mass", 1e-3), "lb": ("mass", 0.45359237),
    "kN": ("force", 1000.0), "kgf": ("force", 9.80665),
    "hours": ("time", 3600.0), "days": ("time", 86400.0), "years": ("time", 31557600.0),
}
#: the spellings of the same unit a person or a tool writes
ALIASES = {"m²": "m2", "cm²": "cm2", "mm²": "mm2", "km²": "km2", "m³": "m3", "cm³": "cm3",
           "L": "l", "mL": "ml", "h": "hours", "d": "days", "y": "years", "yr": "years"}


#: the unit of the lengths of a graph that declares none
GRAPH_UNIT = "m"
#: where a graph declares the unit of its lengths: the key of its GeoPositionNode
MEASURE_UNIT_KEY = "measure_unit"
#: the power of the length unit a dimension is measured in
POWERS = {"length": "", "area": "2", "volume": "3"}


def graph_unit(graph: Any = None) -> str:
    """The unit of the lengths measured in ``graph``: ``data.measure_unit`` of
    its ``GeoPositionNode`` when it declares a length unit this module knows,
    else metres (a graph that says nothing, or no graph at all)."""
    for n in (getattr(graph, "nodes", None) or ()) if graph is not None else ():
        if getattr(n, "node_type", None) != "geo_position":
            continue
        u = canonical((getattr(n, "data", None) or {}).get(MEASURE_UNIT_KEY))
        if u in UNITS and UNITS[u][0] == "length":
            return u
    return GRAPH_UNIT


def declare_graph_unit(graph: Any, unit: Optional[str]) -> Optional[str]:
    """Declare the unit of the lengths of ``graph`` on its ``GeoPositionNode``
    (``None``, or metres, takes the declaration away: metres need no saying).
    Returns what is declared now. Refuses a unit that is not a length."""
    u = canonical(unit)
    if u is not None and (u not in UNITS or UNITS[u][0] != "length"):
        raise ValueError(f"{unit!r} is not a unit of length ({', '.join(k for k, v in UNITS.items() if v[0] == 'length')})")
    geo = next((n for n in graph.nodes if getattr(n, "node_type", None) == "geo_position"), None)
    if geo is None:
        if u in (None, GRAPH_UNIT):
            return None
        raise ValueError("the graph has no GeoPositionNode to declare its unit on")
    if not isinstance(getattr(geo, "data", None), dict):
        geo.data = {}
    if u in (None, GRAPH_UNIT):
        geo.data.pop(MEASURE_UNIT_KEY, None)
        return None
    geo.data[MEASURE_UNIT_KEY] = u
    return u


def in_graph_unit(unit: Optional[str], graph: Any = None) -> Optional[str]:
    """A metric default (``m``, ``m2``, ``m3``) said in the unit of ``graph``
    (``cm`` → ``cm``, ``cm2``, ``cm3``); any other unit as it is."""
    u = canonical(unit)
    if u not in UNITS or UNITS[u][1] != 1.0 or UNITS[u][0] not in POWERS:
        return u
    return graph_unit(graph) + POWERS[UNITS[u][0]]


def default_unit(quale: Any, graph: Any = None) -> Optional[str]:
    """The unit a value of ``quale`` (its id, or a name the qualia file reads
    as it) has when it carries none: the ``default_unit`` the quale declares,
    in the unit of ``graph``. None for a quale without a length dimension
    (weight, percentages, angles…) or unknown."""
    from .terms import _qualia_table, quale_of
    q = quale_of(quale)
    if not q:
        return None
    return in_graph_unit(_qualia_table()[0].get(q, {}).get("default_unit"), graph)


def number(v: Any) -> Optional[float]:
    """A number, or the number at the head of a text («0,60 m» → 0.6)."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        head = v.strip().split(" ")[0].replace(",", ".")
        try:
            return float(head)
        except ValueError:
            return None
    return None


def unit_in_text(v: Any) -> Optional[str]:
    """The unit written after the number in a text («0,60 m» → m)."""
    if isinstance(v, str):
        parts = v.strip().split()
        if len(parts) > 1 and number(parts[0]) is not None:
            return parts[1]
    return None


def canonical(unit: Optional[str]) -> Optional[str]:
    if unit is None:
        return None
    u = str(unit).strip()
    return ALIASES.get(u, u) or None


def in_base(value: Any, unit: Optional[str]) -> Optional[Tuple[str, float]]:
    """``(dimension, value in the base unit)``, or None (not a number, or a
    unit this module does not know)."""
    n = number(value)
    u = canonical(unit)
    if n is None or u not in UNITS:
        return None
    dim, f = UNITS[u]
    return dim, n * f


def same_quantity(a: Any, a_unit: Optional[str], b: Any, b_unit: Optional[str], *,
                  abs_tol: float = 1e-12, rel_tol: float = 1e-9, graph: Any = None) -> bool:
    """Are ``a`` in ``a_unit`` and ``b`` in ``b_unit`` the same quantity?
    Two known units of one dimension compare their magnitudes; otherwise the
    numbers compare when the units are the same, and the texts when they are
    not numbers. Different dimensions, or a known unit and an unknown one, are
    not the same.

    A side WITHOUT a unit, beside a length, an area or a volume, is in the unit
    of the graph (MICRO-SMK3): metres, m2, m3 by default, or what ``graph``
    declares (:func:`graph_unit`). «2.1» and «2.1 m» are the same quantity,
    and «2.1» and «210 cm». Beside a unit of another dimension (kg, days) a
    missing unit is not guessed."""
    ua, ub = canonical(a_unit), canonical(b_unit)
    if (ua is None) != (ub is None):
        known = ua if ua is not None else ub
        if known in UNITS and UNITS[known][0] in POWERS:
            dflt = graph_unit(graph) + POWERS[UNITS[known][0]]
            if dflt in UNITS:
                ua, ub = ua or dflt, ub or dflt
    qa, qb = in_base(a, ua), in_base(b, ub)
    if qa is not None and qb is not None:
        return qa[0] == qb[0] and math.isclose(qa[1], qb[1], rel_tol=rel_tol, abs_tol=abs_tol)
    if ua != ub:
        return False
    na, nb = number(a), number(b)
    if na is not None and nb is not None:
        return math.isclose(na, nb, rel_tol=rel_tol, abs_tol=abs_tol)
    return str(a).strip() == str(b).strip()
