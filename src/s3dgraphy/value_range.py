"""A value between two limits (MICRO-COL10, E.D. 28 Dec 2026, 13:53).

A property may hold, in place of one value, the two limits it lies between:
``data.range {"min": 2.7, "max": 3.2}``, in the unit the value would have
(``data.unit``). It says «the value is between these two» — a hypothesis with
its limits, the height a ceiling was laid at — and one limit alone says «at
least» or «at most». MICRO-ENZ1 (E.D., 2 Jan 2027, qualia 1.6.44): a lowest and
a highest elevation are the two limits of ONE measure, the quale ``elevation``
(absolute, metres): from where to where a wall stands is its ``elevation`` with
``range {min, max}``; the seven ``elevation_*`` qualia that said it in two
values are deprecated (still read).

Written once: with ``range`` no ``value`` is written, and the text to show
(«2,70–3,20 m») is composed here, by :func:`range_text`, for every reader. A
reader that wants ONE number gets none — never the middle — and says so.
:func:`range_warnings` reads what is wrong; nothing is corrected.
"""

from __future__ import annotations

import math
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

KEY = "range"
BOUNDS = ("min", "max")

#: the qualia a computation reads as ONE number (the years of the chronology,
#: the heights and depths of the readings): a range there is kept and shown,
#: and not used
ONE_NUMBER = frozenset({
    "absolute_time_start", "absolute_time_end",
    "elevation_max_absolute", "elevation_min_absolute", "elevation",
    "depth_top", "depth_bottom",
})

_WORDS = {
    "it": {"min": "almeno {}", "max": "al massimo {}", "both": "da {} a {}"},
    "en": {"min": "at least {}", "max": "at most {}", "both": "{} to {}"},
}


def _data(node: Any) -> Dict[str, Any]:
    d = node if isinstance(node, dict) else getattr(node, "data", None)
    return d if isinstance(d, dict) else {}


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def range_of(prop: Any) -> Optional[Dict[str, Any]]:
    """The limits a property holds, as written: ``{"min": …, "max": …}`` with
    the ones that are there; None without a range. ``prop`` a PropertyNode or
    its ``data``."""
    r = _data(prop).get(KEY)
    if not isinstance(r, dict):
        return None
    out = {k: r[k] for k in BOUNDS if r.get(k) not in (None, "")}
    return out or None


def declared_unit(prop: Any) -> Optional[str]:
    """The unit WRITTEN on a property: ``data.measure.value_unit``,
    ``data.unit``, and ``data.units`` / ``attributes["units"]``, the plural the
    StratiMiner importer wrote until 1.6.115, read as the same key. None when
    none is written (the value is then in the unit of the graph)."""
    d = _data(prop)
    m = d.get("measure") if isinstance(d.get("measure"), dict) else {}
    attrs = getattr(prop, "attributes", None)
    u = m.get("value_unit") or d.get("unit") or d.get("units") or (
        attrs.get("units") if isinstance(attrs, dict) else None)
    return (str(u).strip() or None) if u else None


def range_unit(prop: Any, graph: Any = None) -> Optional[str]:
    """The unit of the limits: the one the value would have — the unit written
    on the property (:func:`declared_unit`), else the unit of the graph for its
    quale (MICRO-SMK3: metres, m2, m3 by default, or what ``graph`` declares;
    :func:`s3dgraphy.quantities.default_unit`). None for a quale without a
    length dimension that writes none."""
    u = declared_unit(prop)
    if u:
        return u
    from .quantities import default_unit
    return default_unit(_quale(prop), graph)


def _decimals(v: Any) -> int:
    return max(0, -Decimal(repr(v)).normalize().as_tuple().exponent)


def range_text(rng: Optional[Dict[str, Any]], unit: Optional[str] = None, *, lang: str = "it",
               show_unit: bool = True) -> str:
    """THE text of a range, for every reader: «2,70–3,20 m», «almeno 2,70 m»,
    «al massimo 3,20 m»; ``lang`` other than Italian: «2.70–3.20 m», «at least
    2.70 m». The two limits have the same decimals, in metres at least two when
    there are any. A limit that is not a number is shown as written.
    ``show_unit=False`` for a table that has the unit in its own column.
    ``""`` without a limit."""
    if not isinstance(rng, dict):
        return ""
    have = {k: rng[k] for k in BOUNDS if rng.get(k) not in (None, "")}
    if not have:
        return ""
    it = str(lang or "").lower().startswith("it")
    words = _WORDS["it" if it else "en"]
    places = max([_decimals(v) for v in have.values() if _is_number(v)] or [0])
    if places and unit == "m":
        places = max(places, 2)

    def one(v):
        if not _is_number(v):
            return str(v)
        s = f"{Decimal(repr(v)):.{places}f}"
        return s.replace(".", ",") if it else s

    if len(have) == 1:
        (side, v), = have.items()
        text = words[side].format(one(v))
    elif have["min"] == have["max"]:
        text = one(have["min"])
    elif any(_is_number(v) and v < 0 for v in have.values()):
        text = words["both"].format(one(have["min"]), one(have["max"]))
    else:
        text = f"{one(have['min'])}–{one(have['max'])}"
    return f"{text} {unit}" if unit and show_unit else text


def _texts(prop: Any, rng: Dict[str, Any]) -> set:
    u = range_unit(prop)
    return {range_text(rng, u, lang=g, show_unit=s) for g in ("it", "en") for s in (True, False)}


def own_value(prop: Any) -> Any:
    """The value written on a property, None when there is none. Beside a range
    a text equal to the description is none: a version that does not know the
    range mirrors the description into the empty value."""
    v = getattr(prop, "value", None)
    if v is None:
        v = _data(prop).get("value")
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if isinstance(v, str) and range_of(prop) is not None:
        from .quantities import number
        if number(v) is None and v == getattr(prop, "description", None):
            return None
    return v


def shown_value(prop: Any, *, lang: str = "en", unit: bool = False) -> Any:
    """What a reader shows for a property: its value, as it is; the text of its
    range when it has one (``unit=True`` with its unit); both, «3.0
    (2.70–3.20)», when both are written. None when there is neither."""
    v = own_value(prop)
    rng = range_of(prop)
    if rng is None:
        return v
    text = range_text(rng, range_unit(prop), lang=lang, show_unit=unit)
    return text if v is None or str(v).strip() in _texts(prop, rng) else f"{v} ({text})"


def set_range(prop: Any, *, min: Any = None, max: Any = None,  # noqa: A002 — the names of the field
              unit: Optional[str] = None) -> Dict[str, Any]:
    """Write a range on a property, in place of its value: one of the two is
    enough. ``unit`` when given is written too. Returns the range."""
    rng = {k: v for k, v in (("min", min), ("max", max)) if v is not None}
    if not rng:
        raise ValueError("a range has a min, a max, or both")
    data = getattr(prop, "data", None)
    if not isinstance(data, dict):
        data = prop.data = {}
    mirrored = str(getattr(prop, "value", None) or "") == str(getattr(prop, "description", None) or "")
    if mirrored:
        prop.description = ""
    data[KEY] = rng
    prop.value = None
    data.pop("value", None)
    if unit is not None:
        data["unit"] = unit
    return dict(rng)


def drop_range(prop: Any) -> None:
    """Take the range away: called by who REPLACES it with one value."""
    data = getattr(prop, "data", None)
    if isinstance(data, dict):
        data.pop(KEY, None)


def _disagrees(prop: Any, value: Any, rng: Dict[str, Any]) -> bool:
    """Does the value written beside a range say something else? A number
    outside the limits (in its own unit when it carries one), or the text of
    another range. A text that is no quantity cannot be compared."""
    from .quantities import canonical, in_base, number, unit_in_text
    u = range_unit(prop)
    if str(value).strip() in _texts(prop, rng):
        return False
    if isinstance(value, str) and "–" in value:
        return number(value.replace("–", " ")) is not None      # another range
    n = number(value)
    if n is None:
        return False
    vu = unit_in_text(value) or u
    for side, sign in (("min", 1), ("max", -1)):
        lim = rng.get(side)
        if not _is_number(lim):
            continue
        a, b = n, float(lim)
        if canonical(vu) != canonical(u):
            qa, qb = in_base(n, vu), in_base(lim, u)
            if qa is None or qb is None or qa[0] != qb[0]:
                return True
            a, b = qa[1], qb[1]
        if (b - a) * sign > 1e-9 * max(1.0, abs(b)):
            return True
    return False


def _quale(prop: Any) -> str:
    q = getattr(prop, "property_type", None) or _data(prop).get("property_type")
    return str(q if q and str(q).lower() != "string" else getattr(prop, "name", None) or "")


def problems_of(prop: Any) -> List[Tuple[str, str, str]]:
    """``[(rule, Italian, English)]`` for one property: see :func:`range_warnings`."""
    data = _data(prop)
    if KEY not in data or data[KEY] is None:
        return []
    name = str(getattr(prop, "name", "") or getattr(prop, "node_id", ""))
    rng = range_of(prop)
    if rng is None:
        return [("range_empty", f"{name}: l'intervallo non ha limiti", f"'{name}': the range has no limits")]
    out = []
    u = range_unit(prop)
    it, en = range_text(rng, u, lang="it"), range_text(rng, u, lang="en")
    bad = [k for k in BOUNDS if k in rng and not _is_number(rng[k])]
    if bad:
        said = ", ".join(f"{k} «{rng[k]}»" for k in bad)
        out.append(("range_not_a_number", f"{name}: un limite dell'intervallo non è un numero ({said})",
                    f"'{name}': a limit of the range is not a number ({said})"))
    elif len(rng) == 2 and rng["min"] > rng["max"]:
        out.append(("range_reversed", f"{name}: il minimo dell'intervallo supera il massimo ({it})",
                    f"'{name}': the minimum of the range is above its maximum ({en})"))
    value = own_value(prop)
    if value is not None and _disagrees(prop, value, rng):
        out.append(("range_and_value", f"{name}: il valore «{value}» contraddice l'intervallo {it}",
                    f"'{name}': the value '{value}' contradicts the range {en}"))
    if value is None and _quale(prop) in ONE_NUMBER:
        out.append(("range_where_one_number",
                    f"{name}: è un intervallo ({it}), chi lo legge vuole un numero solo: non si usa",
                    f"'{name}': is a range ({en}), what reads it wants one number: it is not used"))
    return out


def range_warnings(graph: Any) -> List[Dict[str, Any]]:
    """What is wrong with the ranges of a graph: ``[{rule, id, name, owner,
    owner_name, message, message_en}]``, nothing corrected. ``rule``:
    ``range_empty``; ``range_not_a_number``; ``range_reversed`` (the minimum
    above the maximum); ``range_and_value`` (both written, and they disagree);
    ``range_where_one_number`` (a year, a height, a depth: the computation that
    reads it does not use it)."""
    found = [(n, problems_of(n)) for n in graph.nodes if getattr(n, "node_type", None) == "property"]
    found = [(n, p) for n, p in found if p]
    if not found:
        return []
    owners: Dict[str, str] = {}
    for e in graph.edges:
        if e.edge_type == "has_property":
            owners.setdefault(e.edge_target, e.edge_source)
    out = []
    for n, problems in found:
        owner = owners.get(n.node_id)
        who = str(getattr(graph.find_node_by_id(owner), "name", "") or owner) if owner else None
        for rule, it, en in problems:
            out.append({"rule": rule, "id": n.node_id, "name": n.name, "owner": owner, "owner_name": who,
                        "message": f"{who}, {it}" if who else it,
                        "message_en": f"{who}, {en}" if who else en})
    return out


def same_range(a: Any, a_unit: Optional[str], b: Any, b_unit: Optional[str]) -> bool:
    """Do two ranges say the same limits? 2.70–3.20 m is 270–320 cm."""
    from .quantities import same_quantity
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    ka, kb = ({k for k in BOUNDS if r.get(k) not in (None, "")} for r in (a, b))
    return ka == kb and all(same_quantity(a[k], a_unit, b[k], b_unit) for k in ka)


__all__ = ["KEY", "BOUNDS", "ONE_NUMBER", "range_of", "declared_unit", "range_unit", "range_text", "own_value",
           "shown_value", "set_range", "drop_range", "problems_of", "range_warnings", "same_range"]
