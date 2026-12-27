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
                  abs_tol: float = 1e-12, rel_tol: float = 1e-9) -> bool:
    """Are ``a`` in ``a_unit`` and ``b`` in ``b_unit`` the same quantity?
    Two known units of one dimension compare their magnitudes; otherwise the
    numbers compare when the units are the same, and the texts when they are
    not numbers. Different dimensions, or a known unit and an unknown one, are
    not the same."""
    ua, ub = canonical(a_unit), canonical(b_unit)
    qa, qb = in_base(a, ua), in_base(b, ub)
    if qa is not None and qb is not None:
        return qa[0] == qb[0] and math.isclose(qa[1], qb[1], rel_tol=rel_tol, abs_tol=abs_tol)
    if ua != ub:
        return False
    na, nb = number(a), number(b)
    if na is not None and nb is not None:
        return math.isclose(na, nb, rel_tol=rel_tol, abs_tol=abs_tol)
    return str(a).strip() == str(b).strip()
