"""THE MEASURES ARE THE OBJECT'S, THE PROXY COMBINES THEM — MICRO-MIS1.

E.D., 26 Dec 2026, 14:00: «lo schema sul combiner mi convince MA queste misure
sono anche properties (qualia) dell'oggetto. Poi il proxy fa da combinatore
delle misure note.» No node, edge or quale is new; no field enters a node's
``data``. The chain::

    US ──has_property──▶ thickness 0.60 m ──has_data_provenance──▶ its source
     │                        ▲                 (an extractor and its document,
     │                        │ extracted_from   a combiner of points, or
     │                        │ (read_value)     ──has_author──▶ a person)
     │                   Extractor «US.thickness»
     │                        ▲ combines
    US ──has_property──▶ Proxy Geometry ──has_data_provenance──▶ Combiner C.n
                                                                 │ combines
                                                                 ▼
                                                     the extractors of the points
                                         Combiner C.n ◀─has_data_provenance─ computation_parameter
                                                         (family proxy_construction: the drawing choices)

This module is the GRAMMAR around it (the writing is in
:func:`s3dgraphy.geometry.proxy_points.proxy_from_points`):

* :func:`measure_conflicts` — a measure already written is never overwritten:
  the three ways (rule 2 of the design note);
* :func:`box_measures` / :func:`write_measure` — the seven-point box proposes
  its length, thickness and height, each with the combiner of the extractors
  it comes from (EM Tools' rules, the ones of EMStudio ``box-seven-points``);
* :func:`measure_cycle` / :func:`proxy_measure_cycles` — no cycle: a measure
  whose provenance passes through the proxy of the same unit;
* :func:`proxy_recipe` — the recipe of a proxy read back: tool, points with
  their role and order, measures, parameters with their origin, and what is
  missing to make it again;
* :func:`proxy_measure_changes` — a measure read by the proxy whose value is
  no longer the one used to draw it (``data.read_value`` of the extractor that
  reads it, :func:`s3dgraphy.property_source.read_property`);
* :func:`proxy_measure_differences` — a seven-point box whose points say
  another measure than the one the unit keeps (MICRO-COL3): the box is not
  stretched, the difference is read.

A measure COMPUTED from points is written to the millimetre in its unit
(:func:`round_to_mm`) and compared with the unit's at the millimetre; the
points stay exact, and a measure a person declared is never rounded
(MICRO-COL3 point 3).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple
from ..value_range import drop_range, range_of, shown_value
from ..data_to_nodes import set_author

#: the family of computation_parameter that holds a proxy's drawing choices
#: (em_qualia_types 1.6.38)
PROXY_FAMILY = "proxy_construction"
#: the measures of the object a proxy may combine (qualia that existed)
MEASURE_QUALIA = ("height", "thickness", "depth", "length")
#: the three ways out of a conflict (rule 2 of the design note)
WAYS = ("use_unit", "correct", "drawing_only")
#: metres per unit (the units the qualia declare: cm, m, ft, mm)
UNIT_METRES = {"m": 1.0, "cm": 0.01, "mm": 0.001, "km": 1000.0, "ft": 0.3048}
#: two measures are the same below this, in metres (a tenth of a millimetre)
SAME_TOLERANCE = 1e-4
#: a measure COMPUTED from points is written to the millimetre (MICRO-COL3
#: point 3, E.D. 27 Dec 2026): the points stay exact, the measure does not
#: claim more than a hand on a model can give
POINTS_PRECISION_M = 0.001


def _families() -> Dict[str, Any]:
    from ..terms import _qualia_table  # noqa: PLC0415
    qualia, _aliases = _qualia_table()
    q = qualia.get("computation_parameter") or {}
    fam = q.get("families")
    if isinstance(fam, dict):
        return fam
    # the table may keep only some fields: read the file
    import json
    import pathlib
    path = pathlib.Path(__file__).resolve().parents[1] / "JSON_config" / "em_qualia_types.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for cat in data.get("qualia_categories", []):
        for sc in (cat.get("subcategories") or {}).values():
            for qq in sc.get("qualia", []):
                if qq.get("id") == "computation_parameter":
                    return qq.get("families") or {}
    return {}


def proxy_parameter_keys() -> Tuple[str, ...]:
    """The keys of the family proxy_construction, in the datamodel's order."""
    keys = ((_families().get(PROXY_FAMILY) or {}).get("keys")) or {}
    return tuple(keys)


def proxy_parameter_spec(key: str) -> Optional[Dict[str, Any]]:
    keys = ((_families().get(PROXY_FAMILY) or {}).get("keys")) or {}
    spec = keys.get(key)
    return dict(spec) if isinstance(spec, dict) else None


# ── values and units ─────────────────────────────────────────────────────────

def _num(v: Any) -> Optional[float]:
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


def to_metres(value: Any, unit: Optional[str]) -> Optional[float]:
    """``value`` in ``unit`` as metres (None: not a number, or a unit that is
    not a length). A bare number is in metres."""
    n = _num(value)
    u = (unit or "m").strip()
    f = UNIT_METRES.get(u)
    return None if n is None or f is None else n * f


def property_measure(prop: Any) -> Tuple[Optional[float], Optional[str]]:
    """``(value, unit)`` of a measure property, as the combiners read it
    (``data.measure``, ``data.unit``, or «0,60 m» in the value)."""
    from ..annotation.combiners import _property_value  # noqa: PLC0415
    return _property_value(prop)


def _half_up(x: float) -> float:
    """Rounded half up, as JavaScript's ``Math.round`` — one rounding for
    s3Dgraphy and EMStudio."""
    return math.floor(x + 0.5)


def mm_digits(unit: Optional[str]) -> int:
    """The decimals that give the millimetre in ``unit`` (m 3, cm 1, mm 0,
    km 6, ft 3); a unit that is not a length: 3."""
    f = UNIT_METRES.get((unit or "m").strip())
    if not f:
        return 3
    return max(0, math.ceil(math.log10(f / POINTS_PRECISION_M) - 1e-9))


def round_to_mm(value: Any, unit: Optional[str]) -> Optional[float]:
    """A measure computed from points, to the millimetre in its own unit
    (0.60437 m → 0.604 m, 60.437 cm → 60.4 cm). Never for a measure a person
    declared (MICRO-COL3 point 3)."""
    n = _num(value)
    if n is None:
        return None
    k = 10 ** mm_digits(unit)
    return _half_up(n * k) / k


def same_measure(a: Any, a_unit: Optional[str], b: Any, b_unit: Optional[str], *,
                 to_mm: bool = False) -> bool:
    """Do two measures say the same quantity? Below :data:`SAME_TOLERANCE`;
    with ``to_mm`` (one of them computed from points, MICRO-COL3) at the
    millimetre: both rounded to it, in metres."""
    ma, mb = to_metres(a, a_unit), to_metres(b, b_unit)
    if ma is None or mb is None:
        return str(a).strip() == str(b).strip() and (a_unit or "m") == (b_unit or "m")
    if to_mm:
        return _half_up(ma / POINTS_PRECISION_M) == _half_up(mb / POINTS_PRECISION_M)
    return abs(ma - mb) <= SAME_TOLERANCE


def _from_points(m: Dict[str, Any]) -> bool:
    src = m.get("source")
    return isinstance(src, dict) and src.get("kind") == "points"


# ── the graph around a unit ──────────────────────────────────────────────────

def _type(node: Any) -> str:
    return str(getattr(node, "node_type", "") or "")


def _ptype(node: Any) -> str:
    data = getattr(node, "data", None) or {}
    return str(getattr(node, "property_type", None) or data.get("property_type") or "")


def _out(graph: Any, nid: str, etype: str) -> List[str]:
    return [e.edge_target for e in graph.edges if e.edge_source == nid and e.edge_type == etype]


def _in(graph: Any, nid: str, etype: str) -> List[str]:
    return [e.edge_source for e in graph.edges if e.edge_target == nid and e.edge_type == etype]


def unit_measure_property(graph: Any, unit_id: str, quale: str) -> Optional[Any]:
    """The unit's own property of the measure ``quale`` (``has_property``)."""
    for pid in _out(graph, unit_id, "has_property"):
        p = graph.find_node_by_id(pid)
        if p is not None and _type(p) == "property" and _ptype(p) == quale:
            return p
    return None


def units_with_proxy(graph: Any) -> List[str]:
    """The units that have a «Proxy Geometry» — one pass on the edges."""
    out: List[str] = []
    for e in graph.edges:
        if e.edge_type == "has_property" and e.edge_source not in out:
            p = graph.find_node_by_id(e.edge_target)
            if p is not None and _ptype(p) == "proxy_geometry":
                out.append(e.edge_source)
    return out


def _proxy_property(graph: Any, unit_id: str) -> Optional[Any]:
    from .proxy_points import proxy_geometry_property  # noqa: PLC0415
    return proxy_geometry_property(graph, unit_id)


def proxy_combiner(graph: Any, unit_id: str) -> Optional[str]:
    """The combiner of the unit's «Proxy Geometry» (its last, when redrawn)."""
    prop = _proxy_property(graph, unit_id)
    if prop is None:
        return None
    found = None
    for t in _out(graph, prop.node_id, "has_data_provenance"):
        if _type(graph.find_node_by_id(t)) == "combiner":
            found = t
    return found


# ── no cycle (point 5) ───────────────────────────────────────────────────────

def measure_cycle(graph: Any, unit_id: str, start_id: str) -> Optional[List[str]]:
    """The path (ids) from ``start_id`` — a measure property, or an extractor a
    measure would come from — to the unit's «Proxy Geometry», when its
    provenance passes through the proxy of the same unit; else None. Walks
    the forward step of the chains of reasoning
    (:func:`s3dgraphy.property_source._based_on`)."""
    from ..property_source import _based_on  # noqa: PLC0415
    prop = _proxy_property(graph, unit_id)
    if prop is None or graph.find_node_by_id(start_id) is None:
        return None
    goal = prop.node_id
    prev: Dict[str, Optional[str]] = {start_id: None}
    todo = [start_id]
    while todo:
        cur = todo.pop(0)
        if cur == goal and cur != start_id:
            path = [cur]
            while prev[path[-1]] is not None:
                path.append(prev[path[-1]])
            return list(reversed(path))
        for nxt in _based_on(graph, cur):
            if nxt not in prev:
                prev[nxt] = cur
                todo.append(nxt)
    return None


def _path_words(graph: Any, path: Sequence[str]) -> str:
    return " → ".join(f"'{getattr(graph.find_node_by_id(i), 'name', '') or i}'" for i in path)


def proxy_measure_cycles(graph: Any) -> List[Dict[str, Any]]:
    """Every measure a proxy combines whose provenance passes through the
    proxy of the same unit (a graph written before MICRO-MIS1, or by hand):
    ``{code: "proxy_measure_cycle", unit, unit_name, quale, property,
    extractor, path, names}`` — ``path`` from the measure property back to the
    «Proxy Geometry»."""
    out: List[Dict[str, Any]] = []
    for uid in units_with_proxy(graph):
        unit = graph.find_node_by_id(uid)
        cid = proxy_combiner(graph, uid)
        if cid is None:
            continue
        for xid in _out(graph, cid, "combines"):
            for pid in _out(graph, xid, "extracted_from"):
                p = graph.find_node_by_id(pid)
                if _type(p) != "property":
                    continue
                path = measure_cycle(graph, uid, pid)
                if path:
                    out.append({"code": "proxy_measure_cycle", "unit": uid,
                                "unit_name": getattr(unit, "name", uid), "quale": _ptype(p),
                                "property": pid, "extractor": xid, "path": path,
                                "names": [getattr(graph.find_node_by_id(i), "name", i) for i in path]})
    return out


def cycle_message(graph: Any, rec: Dict[str, Any]) -> str:
    return (f"[proxy_measure_cycle] the proxy of '{rec['unit_name']}' combines its {rec['quale']} "
            f"('{getattr(graph.find_node_by_id(rec['property']), 'name', rec['property'])}'), whose provenance "
            f"passes through that very proxy: {_path_words(graph, rec['path'])} — a measure drawn from "
            f"the proxy cannot be one of the measures the proxy comes from")


# ── conflicts and the plan of the measures (points 2, 3) ─────────────────────

def measure_conflicts(graph: Any, unit_id: str, measures: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The measures that differ from the ones the unit already has, each with
    the three ways: ``{quale, property_id, unit_value, unit_unit,
    drawing_value, drawing_unit, ways}``. Read-only."""
    out = []
    for m in measures or ():
        q = str(m.get("quale") or "")
        prop = unit_measure_property(graph, unit_id, q)
        if prop is None or m.get("value") is None:
            continue
        uv, uu = property_measure(prop)
        if uv is None:
            uv = shown_value(prop)
        value = m.get("value")
        if _from_points(m):
            # computed from points: to the millimetre, and compared so
            value = round_to_mm(value, m.get("unit") or "m")
        if not same_measure(uv, uu, value, m.get("unit"), to_mm=_from_points(m)):
            out.append({"quale": q, "property_id": prop.node_id, "unit_value": uv,
                        "unit_unit": uu or "m", "drawing_value": value,
                        "drawing_unit": m.get("unit") or "m", "ways": list(WAYS)})
    return out


def _check_source(graph: Any, q: str, src: Dict[str, Any], own: Sequence[str]) -> Dict[str, Any]:
    from ..nodes.document_node import DocumentNode  # noqa: PLC0415
    kind = str(src.get("kind") or "")
    if kind == "property":
        pid = str(src.get("property_id") or "")
        if _type(graph.find_node_by_id(pid)) != "property":
            raise ValueError(f"proxy measure {q}: {pid!r} is not a property of the graph")
        return {"kind": kind, "property_id": pid}
    if kind == "points":
        if src.get("point_indices"):
            raise ValueError(f"proxy measure {q}: the proxy combines its points, not the measure that derives "
                             f"from them — write that measure with write_measure, then let the proxy read it")
        ids = [str(x) for x in (src.get("extractor_ids") or [])]
        if not ids:
            raise ValueError(f"proxy measure {q}: a source of points needs extractor_ids")
        for x in ids:
            if _type(graph.find_node_by_id(x)) != "extractor":
                raise ValueError(f"proxy measure {q}: {x!r} is not an extractor of the graph")
            if x in own:
                raise ValueError(f"proxy measure {q}: {x!r} is one of the proxy's own points — the proxy "
                                 f"combines its points, not the measure that derives from them")
        return {"kind": kind, "extractor_ids": ids}
    if kind == "document":
        did = str(src.get("document_id") or "")
        if not isinstance(graph.find_node_by_id(did), DocumentNode):
            raise ValueError(f"proxy measure {q}: {did!r} is not a document of the graph")
        return {"kind": kind, "document_id": did, "name": src.get("name"), "description": src.get("description")}
    if kind == "author":
        aid = str(src.get("author_id") or "")
        if _type(graph.find_node_by_id(aid)) not in ("author", "author_ai"):
            raise ValueError(f"proxy measure {q}: {aid!r} is not an author of the graph")
        return {"kind": kind, "author_id": aid}
    raise ValueError(f"proxy measure {q}: the source must be a property, points, a document or an author "
                     f"(got {kind!r})")


def _one_number(prop: Any, quale: str) -> None:
    """A proxy is drawn from one number: a property that holds a range
    (``data.range``, MICRO-COL10) is refused, and said — never its middle."""
    if range_of(prop) and property_measure(prop)[0] is None:
        raise ValueError(f"proxy measure {quale}: the unit's {quale} is a range "
                         f"({shown_value(prop, unit=True)}), the proxy needs one number")


def _plan_measures(graph: Any, unit_id: str, measures: Sequence[Dict[str, Any]],
                   decisions: Dict[str, str], own: Sequence[str]) -> Dict[str, Any]:
    """Judge the measures BEFORE anything is written: raises on what cannot be
    said, returns ``{items, conflicts, drawing_only}``."""
    items: List[Dict[str, Any]] = []
    drawing_only: Dict[str, Dict[str, Any]] = {}
    seen = set()
    for k, m in enumerate(measures or ()):
        q = str(m.get("quale") or "")
        if q not in MEASURE_QUALIA:
            raise ValueError(f"proxy measure {k}: {q!r} is not a measure of the object {MEASURE_QUALIA}")
        if q in seen:
            raise ValueError(f"proxy measure {q}: given twice")
        seen.add(q)
        unit = str(m.get("unit") or "m")
        if unit not in UNIT_METRES:
            raise ValueError(f"proxy measure {q}: unit {unit!r} is not one of {list(UNIT_METRES)}")
        src = _check_source(graph, q, dict(m.get("source") or {}), own)
        value = m.get("value")
        if src["kind"] == "property":
            p = graph.find_node_by_id(src["property_id"])
            if src["property_id"] not in _out(graph, unit_id, "has_property") or _ptype(p) != q:
                raise ValueError(f"proxy measure {q}: {src['property_id']!r} is not the unit's {q}")
            if value is None:
                value, pu = property_measure(p)
                unit = pu or "m"
                _one_number(p, q)
        if _num(value) is None:
            raise ValueError(f"proxy measure {q}: no number for its value ({value!r})")
        if src["kind"] == "points":
            # MICRO-COL3 point 3: computed from points → to the millimetre in
            # its unit; a measure a person declared is never rounded
            value = round_to_mm(value, unit)
        way = decisions.get(q)
        if way is not None and way not in WAYS:
            raise ValueError(f"proxy measure {q}: the way {way!r} is not one of {WAYS}")
        existing = unit_measure_property(graph, unit_id, q)
        if existing is not None and way == "use_unit":
            _one_number(existing, q)
        mode = "new"
        if existing is not None:
            uv, uu = property_measure(existing)
            if uv is None:
                uv = shown_value(existing)
            if same_measure(uv, uu, value, unit, to_mm=src["kind"] == "points"):
                mode = "reuse"
            elif way is None:
                mode = "conflict"
            else:
                mode = way
        item = {"quale": q, "value": _num(value), "unit": unit, "value_m": to_metres(value, unit),
                "source": src, "mode": mode, "property_id": existing.node_id if existing is not None else None}
        if mode == "drawing_only":
            drawing_only[q] = item
            continue
        # no cycle: the property read (reuse, use_unit) or the new source (new, correct)
        starts: List[str] = []
        if mode in ("reuse", "use_unit") and existing is not None:
            starts.append(existing.node_id)
        if mode in ("new", "correct") and src["kind"] == "points":
            starts.extend(src["extractor_ids"])
        if src["kind"] == "property":
            starts.append(src["property_id"])
        for s in starts:
            path = measure_cycle(graph, unit_id, s)
            if path:
                raise ValueError(f"proxy measure {q}: its provenance passes through the proxy of the same unit "
                                 f"({_path_words(graph, path)}): a measure drawn from the proxy cannot be one "
                                 f"of the measures the proxy comes from")
        items.append(item)
    conflicts = []
    for it in items:
        if it["mode"] == "conflict":
            existing = graph.find_node_by_id(it["property_id"])
            uv, uu = property_measure(existing)
            conflicts.append({"quale": it["quale"], "property_id": it["property_id"],
                              "unit_value": uv if uv is not None else shown_value(existing),
                              "unit_unit": uu or "m", "drawing_value": it["value"],
                              "drawing_unit": it["unit"], "ways": list(WAYS)})
    return {"items": items, "conflicts": conflicts, "drawing_only": drawing_only}


def _normalise_parameters(parameters: Dict[str, Any], plan: Dict[str, Any]) -> Dict[str, Any]:
    """The drawing choices as :func:`s3dgraphy.readings.write_descriptor`
    takes them (``params``, ``params_origin``); {} when there is none."""
    from ..readings import PARAM_ORIGINS  # noqa: PLC0415
    allowed = proxy_parameter_keys()
    measured = {it["quale"] for it in plan["items"]}
    params: Dict[str, Any] = {}
    origins: Dict[str, Any] = {}
    for key, raw in (parameters or {}).items():
        key = str(key)
        if key not in allowed:
            raise ValueError(f"proxy parameter {key!r}: not a key of {PROXY_FAMILY} {allowed}")
        if key in measured:
            raise ValueError(f"proxy parameter {key!r}: it is a measure of the object in this proxy, "
                             f"not also a parameter")
        spec = raw if isinstance(raw, dict) else {"value": raw}
        value = spec.get("value")
        origin = str(spec.get("origin") or "declared")
        if origin not in PARAM_ORIGINS:
            raise ValueError(f"proxy parameter {key!r}: origin {origin!r} is not one of {PARAM_ORIGINS}")
        ps = proxy_parameter_spec(key) or {}
        if ps.get("values") and value not in ps["values"]:
            raise ValueError(f"proxy parameter {key!r}: {value!r} is not one of {ps['values']}")
        if ps.get("data_type") == "float":
            if _num(value) is None or isinstance(value, str):
                raise ValueError(f"proxy parameter {key!r}: {value!r} is not a number")
            value = float(value)
        if ps.get("data_type") == "list":
            ok = isinstance(value, (list, tuple)) and len(value) == 3 and all(_num(c) is not None for c in value)
            if not ok:
                raise ValueError(f"proxy parameter {key!r}: {value!r} is not [x, y, z]")
            value = [float(c) for c in value]
        params[key] = value
        o = {"origin": origin}
        if spec.get("note"):
            o["note"] = str(spec["note"])
        origins[key] = o
    for q, it in plan["drawing_only"].items():
        if q in params:
            raise ValueError(f"proxy parameter {q!r}: given both as a parameter and as a measure kept for the drawing")
        if q not in allowed:
            raise ValueError(f"proxy measure {q!r}: it cannot be kept for the drawing alone "
                             f"(no key {q!r} in {PROXY_FAMILY})")
        params[q] = it["value_m"]
        origins[q] = {"origin": "declared", "note": "kept for the drawing alone (the unit's measure differs)"}
    if not params:
        return {}
    return {"params": params, "params_origin": origins}


# ── writing a measure ────────────────────────────────────────────────────────

def _ordinal_name(graph: Any, source_name: str) -> str:
    top = 0
    prefix = f"{source_name}."
    for n in graph.nodes:
        nm = getattr(n, "name", "")
        if _type(n) == "extractor" and isinstance(nm, str) and nm.startswith(prefix):
            try:
                top = max(top, int(nm[len(prefix):]))
            except ValueError:
                continue
    return f"{source_name}.{top + 1}"


def _write_source(graph: Any, prop: Any, unit_name: str, q: str, src: Dict[str, Any], *,
                  make, author: Optional[str], edge, warnings: List[str]) -> List[str]:
    """The provenance of a measure property from its source → the new nodes."""
    from ..nodes.combiner_node import CombinerNode  # noqa: PLC0415
    from ..nodes.extractor_node import ExtractorNode  # noqa: PLC0415
    from .proxy_points import next_combiner_name  # noqa: PLC0415
    born: List[str] = []
    kind = src["kind"]
    if kind == "document":
        doc = graph.find_node_by_id(src["document_id"])
        dname = getattr(doc, "name", "") or src["document_id"]
        x = ExtractorNode(node_id=make(), name=str(src.get("name") or _ordinal_name(graph, dname)),
                          description=str(src.get("description") or f"The {q} of {unit_name}, read on {dname}"))
        graph.add_node(x)
        if author:
            set_author(graph, x, author)
        edge(graph, x.node_id, doc.node_id, "extracted_from", warnings)
        edge(graph, prop.node_id, x.node_id, "has_data_provenance", warnings)
        born.append(x.node_id)
    elif kind == "points":
        ids = src["extractor_ids"]
        if len(ids) == 1:
            edge(graph, prop.node_id, ids[0], "has_data_provenance", warnings)
        else:
            c = CombinerNode(node_id=make(), name=next_combiner_name(graph),
                             description=f"Combiner for the {q} of {unit_name} — from {len(ids)} extractors.")
            graph.add_node(c)
            if author:
                set_author(graph, c, author)
            for x in ids:
                edge(graph, c.node_id, x, "combines", warnings)
            edge(graph, prop.node_id, c.node_id, "has_data_provenance", warnings)
            born.append(c.node_id)
    elif kind == "author":
        edge(graph, prop.node_id, src["author_id"], "has_author", warnings)
    return born


def _new_measure_property(graph: Any, unit: Any, q: str, value: float, unit_of: str, *, make,
                          author: Optional[str], edge, warnings: List[str]) -> Any:
    from ..nodes.property_node import PropertyNode  # noqa: PLC0415
    prop = PropertyNode(node_id=make(), name=q, property_type=q, value=value,
                        description="", data={"unit": unit_of})
    graph.add_node(prop)
    if author:
        set_author(graph, prop, author)
    edge(graph, unit.node_id, prop.node_id, "has_property", warnings)
    return prop


def _correct(graph: Any, prop: Any, value: float, unit_of: str) -> List[str]:
    """The unit's property takes the new value; its former provenance is
    detached (the nodes stay) → the ids detached."""
    detached = []
    for e in list(graph.edges):
        if e.edge_source == prop.node_id and e.edge_type in ("has_data_provenance", "has_author"):
            detached.append(e.edge_target)
            graph.remove_edge(e.edge_id)
    drop_range(prop)
    prop.value = value
    if isinstance(getattr(prop, "data", None), dict):
        prop.data["unit"] = unit_of
        prop.data["value"] = value
    return detached


def _write_measures(graph: Any, unit: Any, plan: Dict[str, Any], combiner_id: Optional[str], *,
                    purpose: str, author: Optional[str], make, warnings: List[str],
                    read_at: Optional[str], edge) -> Dict[str, Any]:
    from ..nodes.extractor_node import ExtractorNode  # noqa: PLC0415
    from ..property_source import read_property  # noqa: PLC0415
    out: Dict[str, Any] = {"properties": {}, "extractors": {}, "detached": [], "group_members": []}
    unit_name = getattr(unit, "name", "") or unit.node_id
    for it in plan["items"]:
        q, mode, src = it["quale"], it["mode"], it["source"]
        if mode in ("reuse", "use_unit"):
            prop = graph.find_node_by_id(it["property_id"])
        elif mode == "correct":
            prop = graph.find_node_by_id(it["property_id"])
            gone = _correct(graph, prop, it["value"], it["unit"])
            again = set_author(graph, prop, author) if author and src["kind"] != "author" else []
            out["detached"].extend(i for i in gone if i not in again)
            out["group_members"].extend(_write_source(graph, prop, unit_name, q, src, make=make,
                                                      author=author, edge=edge, warnings=warnings))
        else:
            # a value whose SOURCE is a person has that person, not who types it
            prop = _new_measure_property(graph, unit, q, it["value"], it["unit"], make=make,
                                         author=None if src["kind"] == "author" else author, edge=edge, warnings=warnings)
            out["group_members"].append(prop.node_id)
            out["group_members"].extend(_write_source(graph, prop, unit_name, q, src, make=make,
                                                      author=author, edge=edge, warnings=warnings))
        x = ExtractorNode(node_id=make(), name=f"{unit_name}.{q}",
                          description=f"Reads the {q} of {unit_name} for its proxy")
        x.attributes["purpose"] = purpose
        graph.add_node(x)
        if author:
            set_author(graph, x, author)
        read_property(graph, x.node_id, prop.node_id, at=read_at)
        if combiner_id:
            edge(graph, combiner_id, x.node_id, "combines", warnings)
        out["properties"][q] = prop.node_id
        out["extractors"][q] = x.node_id
        out["group_members"].append(x.node_id)
    return out


# ── the seven-point box proposes its measures (point 4) ──────────────────────

#: EM Tools' point_type of the seven points (POINT_TYPE_LABELS), in its order
BOX_ROLES = ("Alignment Start", "Alignment End", "Thickness", "Quota Min", "Quota Max",
             "Length Start", "Length End")
#: the least alignment in plan, thickness, height, length (m) — EMStudio BOX_TOL.min
BOX_MIN = 0.01


def box_dimensions(points: Sequence[Sequence[float]]) -> Dict[str, Any]:
    """Length, thickness and height of a seven-point box from its points in
    Blender's frame (Z up), in :data:`BOX_ROLES` order — EM Tools' rules
    (``calculate_box_geometry``), the ones of EMStudio ``buildBox``: the
    thickness is the distance IN 3D of the thickness point from the alignment
    line; the height the difference of the two quotas; the length the
    distance in plan of the projections of the length's start and end on the
    alignment. ``{ok, length, thickness, height, thickness_plan, error?}``."""
    if len(points) != 7 or any(p is None for p in points):
        return {"ok": False, "error": "missing"}
    A, B, T, Zmin, Zmax, S, E = [[float(c) for c in p] for p in points]

    def sub(a, b):
        return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]

    def dot(a, b):
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    def norm(a):
        return dot(a, a) ** 0.5

    def proj(a, b):
        d = dot(b, b)
        return [c * dot(a, b) / d for c in b] if d > 0 else [0.0, 0.0, 0.0]

    def xy(a):
        return [a[0], a[1], 0.0]

    al3 = sub(B, A)
    along_xy = xy(al3)
    if norm(along_xy) < BOX_MIN:
        return {"ok": False, "error": "alignment"}
    along = [c / norm(along_xy) for c in along_xy]
    toT = sub(T, A)
    toTxy = xy(toT)
    across = sub(toTxy, proj(toTxy, along))
    thickness_plan = norm(across)
    if thickness_plan < BOX_MIN:
        return {"ok": False, "error": "thickness"}
    thickness = norm(sub(toT, proj(toT, al3)))
    height = Zmax[2] - Zmin[2]
    if abs(height) < BOX_MIN:
        return {"ok": False, "error": "height"}
    a0 = xy(A)
    sp = proj(sub(xy(S), a0), along)
    ep = proj(sub(xy(E), a0), along)
    length = norm(sub(ep, sp))
    if length < BOX_MIN:
        return {"ok": False, "error": "length"}
    return {"ok": True, "length": length, "thickness": thickness, "height": abs(height),
            "thickness_plan": thickness_plan}


#: the roles each measure of the box is born from
BOX_SOURCES = {"length": ("Alignment Start", "Alignment End", "Length Start", "Length End"),
               "thickness": ("Alignment Start", "Alignment End", "Thickness"),
               "height": ("Quota Min", "Quota Max")}


def box_measures(graph: Any, unit_id: str) -> Dict[str, Any]:
    """The PROPOSAL of the seven-point box of ``unit_id`` (rule 5 of the design
    note): its length, thickness and height computed from the points, each with
    the extractors it is born from — a person decides whether to write it
    (:func:`write_measure`); the proxy combines the points, not these
    measures. ``{ok, proposals: [{quale, value, unit, source: {kind: points,
    extractor_ids}, roles, conflict?}], error?, missing?}``. Read-only."""
    rec = proxy_recipe(graph, unit_id)
    if rec["tool"] != "box":
        return {"ok": False, "error": "not a seven-point box", "proposals": []}
    by_role: Dict[str, Dict[str, Any]] = {}
    for p in rec["points"]:
        if p["role"] in BOX_ROLES and p["role"] not in by_role and p["blender"] is not None:
            by_role[p["role"]] = p
    missing = [r for r in BOX_ROLES if r not in by_role]
    if missing:
        return {"ok": False, "error": "missing", "missing": missing, "proposals": []}
    dims = box_dimensions([by_role[r]["blender"] for r in BOX_ROLES])
    if not dims["ok"]:
        return {"ok": False, "error": dims["error"], "proposals": []}
    proposals = []
    for q in ("length", "thickness", "height"):
        ids = list(dict.fromkeys(by_role[r]["extractor_id"] for r in BOX_SOURCES[q]))
        prop = {"quale": q, "value": round_to_mm(dims[q], "m"), "unit": "m",
                "source": {"kind": "points", "extractor_ids": ids}, "roles": list(BOX_SOURCES[q])}
        c = measure_conflicts(graph, unit_id, [prop])
        if c:
            prop["conflict"] = c[0]
        elif unit_measure_property(graph, unit_id, q) is not None:
            prop["already"] = unit_measure_property(graph, unit_id, q).node_id
        proposals.append(prop)
    out = {"ok": True, "proposals": proposals}
    if abs(dims["thickness"] - dims["thickness_plan"]) > BOX_MIN:
        out["warnings"] = [{"code": "thickness_slant", "plan": dims["thickness_plan"], "measured": dims["thickness"]}]
    return out


def write_measure(graph: Any, unit_id: str, measure: Dict[str, Any], *, decision: Optional[str] = None,
                  author: Optional[str] = None, new_id=None) -> Dict[str, Any]:
    """Write ONE measure on the unit — a proposal of :func:`box_measures`, or
    a depth an elevation took from a clicked point — with its source
    (``points``: the extractors it is born from, combined by a combiner of its
    own; ``document``; ``author``). Never over a different value: then
    nothing is written and ``conflicts`` says it; ``decision`` ``use_unit``
    (nothing to write) or ``correct``. → ``{written, conflicts,
    property_id, provenance, detached}``."""
    import uuid  # noqa: PLC0415
    from ..nodes.stratigraphic_node import StratigraphicNode  # noqa: PLC0415
    from .proxy_points import _edge, paradata_group  # noqa: PLC0415
    unit = graph.find_node_by_id(unit_id)
    if not isinstance(unit, StratigraphicNode):
        raise ValueError(f"write measure: {unit_id!r} is not a stratigraphic unit of the graph")
    if decision == "drawing_only":
        raise ValueError("write measure: «drawing_only» belongs to a proxy (a parameter of its combiner)")
    m = {k: v for k, v in measure.items() if k in ("quale", "value", "unit", "source")}
    plan = _plan_measures(graph, unit_id, [m], {m.get("quale"): decision} if decision else {}, ())
    if plan["conflicts"]:
        return {"written": False, "conflicts": plan["conflicts"], "property_id": None,
                "provenance": [], "detached": []}
    it = plan["items"][0]
    make = new_id or (lambda: str(uuid.uuid4()))
    warnings: List[str] = []
    unit_name = getattr(unit, "name", "") or unit_id
    born: List[str] = []
    detached: List[str] = []
    if it["mode"] in ("reuse", "use_unit"):
        return {"written": False, "conflicts": [], "property_id": it["property_id"],
                "provenance": [], "detached": []}
    if it["mode"] == "correct":
        prop = graph.find_node_by_id(it["property_id"])
        detached = _correct(graph, prop, it["value"], it["unit"])
    else:
        prop = _new_measure_property(graph, unit, it["quale"], it["value"], it["unit"], make=make,
                                     author=author, edge=_edge, warnings=warnings)
        born.append(prop.node_id)
    prov = _write_source(graph, prop, unit_name, it["quale"], it["source"], make=make,
                         author=author, edge=_edge, warnings=warnings)
    born.extend(prov)
    group = paradata_group(graph, unit_id)
    if group is not None:
        for nid in born:
            _edge(graph, nid, group.node_id, "is_in_paradata_nodegroup", warnings)
    return {"written": True, "conflicts": [], "property_id": prop.node_id, "provenance": prov,
            "detached": detached, "warnings": warnings}


# ── the recipe read back (point 6) ───────────────────────────────────────────

#: the tools, by the purpose their extractors and combiner carry
TOOLS = {"wall_from_plan": "wall", "proxy_box_creator": "box", "from_elevation": "elevation",
         "3D drawing on surface": "areal"}
#: the roles of the whole proxy's extractor (MICRO-PX1c, PX3)
WHOLE_ROLES = ("proxy", "surface")


def _attrs(node: Any) -> Dict[str, Any]:
    """An extractor's attributes: em.json writes them in ``data`` and reads
    them back there (EM Tools' reader looks in both, attributes first)."""
    out: Dict[str, Any] = {}
    d = getattr(node, "data", None)
    if isinstance(d, dict):
        out.update({k: v for k, v in d.items() if k not in ("read_value", "read_unit", "read_at", "author")})
    a = getattr(node, "attributes", None)
    if isinstance(a, dict):
        out.update(a)
    return out


def _region(graph: Any, xid: str) -> Optional[Any]:
    for t in _out(graph, xid, "extracted_from"):
        n = graph.find_node_by_id(t)
        if _type(n) == "annotation_region":
            return n
    return None


def _scene_to_blender(p: Sequence[float]) -> List[float]:
    x, y, z = (float(c) for c in p)
    return [x, 0.0 - z if z else 0.0, y]


def _document(graph: Any, xid: str) -> Optional[str]:
    from ..nodes.document_node import DocumentNode  # noqa: PLC0415
    for t in _out(graph, xid, "extracted_from"):
        if isinstance(graph.find_node_by_id(t), DocumentNode):
            return t
    return None


def _area_read(graph: Any, xid: str) -> Dict[str, Any]:
    """``{area_m2}`` the extractor read: its property ``area`` (MICRO-PYA8; an
    older file has it among the attributes)."""
    for pid in _in(graph, xid, "has_data_provenance"):
        p = graph.find_node_by_id(pid)
        if _type(p) == "property" and _ptype(p) == "area":
            v, _u = property_measure(p)
            return {} if v is None else {"area_m2": v}
    return {}


def _xyz(node: Any) -> Optional[List[float]]:
    a = _attrs(node)
    try:
        return [float(a["x"]), float(a["y"]), float(a["z"])]
    except (KeyError, TypeError, ValueError):
        return None


def proxy_recipe(graph: Any, unit_id: str) -> Dict[str, Any]:
    """THE RECIPE of the proxy of ``unit_id`` (point 6): what is needed to make
    it again. ``{unit, unit_name, proxy_property, combiner, tool, purpose,
    points, whole, measures, parameters, missing, defaults, ready}``.

    * ``points``: one entry per point in the order the combiner combines them
      (and, for points kept without annotation, the order of their region's
      vertices): ``{extractor_id, name, role, order, document_id, blender,
      coords, region_id, on_id, annotated, cited}`` — ``role`` the extractor's
      ``point_type`` (wall: ``plan`` or ``axis`` and ``head``; elevation:
      ``face`` and ``depth``; box: EM Tools' seven labels; ``blender`` Z up,
      ``coords`` the model's glTF frame);
    * ``whole``: the extractor of the proxy as a whole (an areal's contour:
      ``geometry_kind``, ``coords``, ``rings``, ``area``, ``perimeter``);
    * ``measures``: ``{quale: {value, unit, property_id, extractor_id,
      read_value, read_unit, read_at, changed, compared}}`` — what the proxy
      read from the unit; ``compared`` ``quantity`` (the reading has its unit,
      ``read_unit``, 1.6.95: 60 cm read and 0.60 m today are not a change) or
      ``unit_not_read`` (a reading written before 1.6.95: the number read is
      taken in the property's unit of today, as before);
    * ``parameters``: ``{key: {value, origin, note?, from}}`` — ``from``
      ``parameter`` (family proxy_construction) or ``extractor attribute``
      (an areal's ``offset_m`` of the files before MICRO-MIS1, read as it is);
    * ``missing``: what is needed and not there (``{what, why}``);
      ``defaults``: choices not recorded, where the tool's default will be
      used; ``ready``: nothing missing.
    Read-only."""
    unit = graph.find_node_by_id(unit_id)
    out: Dict[str, Any] = {"unit": unit_id, "unit_name": getattr(unit, "name", unit_id),
                           "proxy_property": None, "combiner": None, "tool": None, "purpose": None,
                           "points": [], "whole": None, "measures": {}, "parameters": {},
                           "missing": [], "defaults": [], "ready": False}
    prop = _proxy_property(graph, unit_id)
    if prop is None:
        out["missing"].append({"what": "proxy", "why": "the unit has no «Proxy Geometry»"})
        return out
    out["proxy_property"] = prop.node_id
    cid = proxy_combiner(graph, unit_id)
    out["combiner"] = cid
    if cid is not None:
        xids = _out(graph, cid, "combines")
    else:
        xids = [t for t in _out(graph, prop.node_id, "has_data_provenance")
                if _type(graph.find_node_by_id(t)) == "extractor"]
    group_members = set()
    from .proxy_points import paradata_group  # noqa: PLC0415
    grp = paradata_group(graph, unit_id)
    if grp is not None:
        group_members = set(_in(graph, grp.node_id, "is_in_paradata_nodegroup"))
    purpose = _attrs(graph.find_node_by_id(cid)).get("purpose") if cid else None
    order = 0
    for xid in xids:
        x = graph.find_node_by_id(xid)
        if x is None:
            continue
        a = _attrs(x)
        purpose = purpose or a.get("purpose")
        read = [t for t in _out(graph, xid, "extracted_from") if _type(graph.find_node_by_id(t)) == "property"]
        if read:
            p = graph.find_node_by_id(read[0])
            q = _ptype(p)
            v, u = property_measure(p)
            data = getattr(x, "data", None) or {}
            used = data.get("read_value")
            ru = data.get("read_unit")
            out["measures"][q] = {
                "value": v if v is not None else shown_value(p), "unit": u or "m",
                "property_id": p.node_id, "extractor_id": xid, "read_value": used,
                "read_unit": ru, "read_at": data.get("read_at"),
                "changed": used is not None and not same_measure(used, ru or u, v if v is not None else shown_value(p), u),
                "compared": "quantity" if ru else "unit_not_read"}
            continue
        role = str(a.get("point_type") or "")
        region = _region(graph, xid)
        rd = (getattr(region, "data", None) or {}) if region is not None else {}
        on = None
        if region is not None:
            ons = _out(graph, region.node_id, "is_on_resource")
            on = ons[0] if ons else None
        doc = _document(graph, xid)
        xyz = _xyz(x)
        if role in WHOLE_ROLES and xyz is None:
            out["whole"] = {"extractor_id": xid, "name": getattr(x, "name", xid), "role": role,
                            "document_id": doc, "region_id": getattr(region, "node_id", None), "on_id": on,
                            "geometry_kind": rd.get("geometry_kind"), "coords": rd.get("coords"),
                            "rings": rd.get("rings"), "area": rd.get("area"), "perimeter": rd.get("perimeter"),
                            "attributes": {**{k: v for k, v in a.items() if k not in ("point_type", "purpose")},
                                           **_area_read(graph, xid)}}
            continue
        cited = xid not in group_members
        if xyz is not None:
            coords = (rd.get("coords") or [None])[0] if rd.get("geometry_kind") == "point" else None
            out["points"].append({"extractor_id": xid, "name": getattr(x, "name", xid), "role": role or "point",
                                  "order": order, "document_id": doc, "blender": xyz, "coords": coords,
                                  "region_id": getattr(region, "node_id", None), "on_id": on,
                                  "annotated": True, "cited": cited})
            order += 1
            continue
        verts = rd.get("coords") or []
        if rd.get("geometry_kind") in ("point", "polyline") and verts:
            # the proxy's own points carry x/y/z when annotated one by one: an
            # extractor of its own group without them keeps points NOT annotated
            # (MICRO-MIS1); a cited reading (a spot height) is an extractor of its own
            annotated = cited
            for v in verts:
                out["points"].append({"extractor_id": xid, "name": getattr(x, "name", xid),
                                      "role": role or "point", "order": order, "document_id": doc,
                                      "blender": _scene_to_blender(v), "coords": [float(c) for c in v],
                                      "region_id": region.node_id, "on_id": on,
                                      "annotated": annotated, "cited": cited})
                order += 1
            continue
        out["points"].append({"extractor_id": xid, "name": getattr(x, "name", xid), "role": role or "point",
                              "order": order, "document_id": doc, "blender": None, "coords": None,
                              "region_id": getattr(region, "node_id", None), "on_id": on,
                              "annotated": True, "cited": cited})
        order += 1
    out["purpose"] = purpose
    out["tool"] = TOOLS.get(str(purpose or ""))
    # the parameters (family proxy_construction), then the old attributes
    if cid is not None:
        from ..readings import read_descriptor  # noqa: PLC0415
        d = read_descriptor(graph, cid, PROXY_FAMILY) or {}
        origins = d.get("params_origin") or {}
        for k, v in (d.get("params") or {}).items():
            o = dict(origins.get(k) or {})
            rec = {"value": v, "origin": o.get("origin"), "from": "parameter"}
            if o.get("note"):
                rec["note"] = o["note"]
            out["parameters"][k] = rec
    whole = out["whole"]
    if whole and "offset" not in out["parameters"] and whole["attributes"].get("offset_m") is not None:
        out["parameters"]["offset"] = {"value": _num(whole["attributes"]["offset_m"]), "origin": None,
                                       "from": "extractor attribute"}
    _what_is_missing(out)
    out["ready"] = not out["missing"]
    return out


def _what_is_missing(rec: Dict[str, Any]) -> None:
    roles: Dict[str, int] = {}
    for p in rec["points"]:
        if p["blender"] is not None:
            roles[p["role"]] = roles.get(p["role"], 0) + 1
    meas, par = rec["measures"], rec["parameters"]
    miss, dflt = rec["missing"], rec["defaults"]

    def known(q):
        return q in meas or q in par

    tool = rec["tool"]
    if tool is None:
        miss.append({"what": "tool", "why": f"the purpose {rec['purpose']!r} names no tool of a proxy"})
        return
    if tool == "wall":
        axis = roles.get("axis", 0)
        plan = roles.get("plan", 0)
        if axis:
            if axis < 2:
                miss.append({"what": "axis", "why": "an axis needs two points at least"})
            if not known("thickness"):
                miss.append({"what": "thickness", "why": "a wall drawn on its axis needs its thickness"})
        elif plan < 3:
            miss.append({"what": "plan", "why": "an outline in plan needs three corners at least"})
        if not roles.get("head") and not known("height"):
            miss.append({"what": "head", "why": "no point of the head and no height"})
        for k in ("head_reading", "pivot"):
            if k not in par:
                dflt.append(k)
    elif tool == "box":
        for r in BOX_ROLES:
            if not roles.get(r):
                miss.append({"what": r, "why": "a point of the seven-point box"})
        if "pivot" not in par:
            dflt.append("pivot")
    elif tool == "elevation":
        if roles.get("face", 0) < 3:
            miss.append({"what": "face", "why": "an outline on the face needs three points at least"})
        if not roles.get("depth") and not known("depth") and not known("thickness"):
            miss.append({"what": "depth", "why": "no depth point, no depth or thickness"})
        if "view_side" not in par:
            miss.append({"what": "view_side", "why": "the side the face was seen from decides where the depth goes"})
        if "pivot" not in par:
            dflt.append("pivot")
    elif tool == "areal":
        w = rec["whole"]
        if not w or not (w.get("coords") or w.get("rings")):
            miss.append({"what": "contour", "why": "the areal's contour is not in the graph (or only in a .glb)"
                         if w else "no extractor of the whole surface"})
        if "offset" not in par:
            dflt.append("offset")


# ── the proxy and the measure that changed (point 7) ─────────────────────────

def proxy_measure_changes(graph: Any, unit_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """The measures a proxy read whose value today is not the one used to draw
    it — the value the extractor that reads it remembers (``data.read_value``,
    :func:`s3dgraphy.property_source.read_property`). ``{code:
    "proxy_measure_changed", unit, unit_name, quale, property_id,
    extractor_id, used, used_unit, current, current_unit, compared}``. The
    proxy is NOT redrawn here (rule 6): the tool proposes it. QUANTITIES are
    compared, not numbers (MICRO-MIS2): ``read_value`` in ``read_unit`` (1.6.95)
    against the value of today in its unit — 60 cm → 0.60 m is not a change,
    60 cm → 60 m is. A reading without ``read_unit`` (written before 1.6.95)
    is read in the property's unit of today, as before, and says so
    (``compared: "unit_not_read"``). Read-only."""
    units = [unit_id] if unit_id else units_with_proxy(graph)
    out = []
    for uid in units:
        rec = proxy_recipe(graph, uid)
        for q, m in rec["measures"].items():
            if m["changed"]:
                out.append({"code": "proxy_measure_changed", "unit": uid, "unit_name": rec["unit_name"],
                            "quale": q, "property_id": m["property_id"], "extractor_id": m["extractor_id"],
                            "used": m["read_value"], "used_unit": m["read_unit"],
                            "current": m["value"], "current_unit": m["unit"], "compared": m["compared"]})
    return out


# ── the box and the measure it was told to keep (MICRO-COL3 point 4) ─────────

def proxy_measure_differences(graph: Any, unit_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """The seven-point boxes whose POINTS say another measure than the one the
    unit keeps (E.D., 27 Dec 2026: «non si allunga, i punti sono ciò che si
    vede»). The box stays as its points draw it; the difference is read here:
    ``{code: "box_points_differ", unit, unit_name, quale, property_id,
    unit_value, unit_unit, points_value, points_unit, extractor_ids, roles}``
    — ``points_value`` computed from the points (:func:`box_measures`), to the
    millimetre, and compared at the millimetre (MICRO-COL3 point 3).

    Distinct from :func:`proxy_measure_changes` (``proxy_measure_changed``:
    the measure the proxy READ changed after it was drawn): here nothing
    changed after — the unit's measure and the points disagree from the
    start, and somebody chose to keep the unit's. A box with a missing point
    or a degenerate shape says nothing here. Read-only."""
    units = [unit_id] if unit_id else units_with_proxy(graph)
    out: List[Dict[str, Any]] = []
    for uid in units:
        rec = proxy_recipe(graph, uid)
        if rec["tool"] != "box":
            continue
        box = box_measures(graph, uid)
        for p in box.get("proposals") or []:
            c = p.get("conflict")
            if not c:
                continue
            out.append({"code": "box_points_differ", "unit": uid, "unit_name": rec["unit_name"],
                        "quale": p["quale"], "property_id": c["property_id"],
                        "unit_value": c["unit_value"], "unit_unit": c["unit_unit"],
                        "points_value": p["value"], "points_unit": p["unit"],
                        "extractor_ids": list(p["source"]["extractor_ids"]),
                        "roles": list(p["roles"])})
    return out
