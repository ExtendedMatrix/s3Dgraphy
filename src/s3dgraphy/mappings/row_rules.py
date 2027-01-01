"""The rules of a table column that need more than «this column, that quale»
(MICRO-PYA1, E.D. 29 Dec 2026) — read by the import AND by the way back, so
that a rule written in the mapping file reverses itself.

Optional keys of a column of ``column_mappings`` (a reader that does not know
them imports the column as before):

``range_limit``: ``"min"`` | ``"max"``
    The column is one LIMIT of the value of its ``property_name``; the two
    columns (``altezza_min`` / ``altezza_max``) make ONE PropertyNode with
    ``data.range`` (:mod:`s3dgraphy.value_range`). One limit alone is admitted.
``property_part``: ``"description"``
    The column is the DESCRIPTION of the PropertyNode another column gives the
    value of (``interpretazione`` → the interpretation, on ``definition``:
    :mod:`s3dgraphy.definition`).
``when_empty``: ``["organici"]`` (grammar 1.11, MICRO-PYA5)
    The columns read, in order, when this one is empty: the older fields it
    replaced. The value is this column's, with its quale and its list; the way
    back writes this column, never the older ones.
``unit``: the unit of the value, written as ``data.unit`` (MICRO-PYA2).
``cell_format``: ``"list"`` | ``"measures"`` (:mod:`s3dgraphy.importer.table_records`)
    The cell is a list, one item per row of the source's table
    (``[['Ghiaia'], ['Laterizi']]``): one PropertyNode per item. A cell that is
    not a list is one item.
``code_pattern``: a regular expression
    Which items of a SampleNode column are CODES. An item that does not match
    makes no sample: it stays in the database and is said in a warning.
``by_unit_kind``: ``{"masonry": {arrival}}``
    Another arrival when the unit is of that ``stratigraphic_kind``
    (``quad_par``: the square of a layer, the face of a wall).
``when_unit_type``: ``["USM"]`` (grammar 1.12, MICRO-PYA10)
    The column is of the units of those types only (``lunghezza_usm``, the
    length of a wall). The codes are the source's or EM's, and a code stands
    for its translations (USM: WSU, MSE, UEM…). On those units it takes the
    place of the column of every unit that gives the same quale
    (``lunghezza_max``); on the others it is not read. The way back writes the
    one of the two that is of the unit's type, never the other.
    Grammar 1.13 (MICRO-PYA12, E.D. 30 Dec 2026): the two are ONE measure. On
    a unit of the type, the column of every unit that gives the same part of
    the same quale is read when the column of the type is empty; both filled
    with different values, the column of the type is read and the rows are
    counted in a warning.

``node_type: ActivityNodeGroup`` / ``FunctionalUnitNodeGroup`` with no
``act_kind``: the unit is in the group the value names (``is_in_activity`` /
``is_in_functional_unit``); ``separator`` when a cell names more than one.

They are read by the importer of a database table (pyArchInit) and by
:mod:`s3dgraphy.unit_row`; no SQL and no graph here.
"""
from __future__ import annotations

import ast
import re
from typing import Any, Dict, List, Optional

KEYS = ("range_limit", "property_part", "cell_format", "code_pattern", "by_unit_kind",
        "when_empty", "when_unit_type")
WHEN_UNIT_TYPE = "when_unit_type"
UNIT_KINDS = ("masonry", "coating")

#: group node type → the edge from the unit to it
GROUP_EDGES = {"ActivityNodeGroup": "is_in_activity",
               "FunctionalUnitNodeGroup": "is_in_functional_unit"}

#: flags of a column that makes no PropertyNode
NOT_A_PROPERTY = ("is_id", "is_filter", "is_passthrough", "is_relation",
                  "is_description", "is_linked_entity")


def slug(text: Any) -> str:
    """An id fragment that keeps the letters of every script (a Greek term is
    not an empty string)."""
    return re.sub(r"[\W_]+", "_", str(text).strip().lower()).strip("_")


def is_empty(value: Any) -> bool:
    return value is None or str(value).strip() in ("", "[]", "[[]]", "[['']]")


def _literal(value: Any) -> Optional[list]:
    text = str(value).strip()
    if not text.startswith("["):
        return None
    try:
        out = ast.literal_eval(text)
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        return None
    return out if isinstance(out, list) else None


def cell_items(value: Any, separator: Optional[str] = None) -> List[str]:
    """The items a cell names, in order, each once: the first column of a list
    of rows, else the text split on ``separator`` (whole without one)."""
    if is_empty(value):
        return []
    rows = _literal(value)
    if rows is not None:
        raw = [(r[0] if r else "") if isinstance(r, (list, tuple)) else r for r in rows]
    else:
        raw = str(value).split(separator) if separator else [value]
    out: List[str] = []
    for item in raw:
        text = "" if item is None else str(item).strip()
        if text and text not in out:
            out.append(text)
    return out


def write_items(items: List[str], *, as_list: bool, separator: Optional[str] = None) -> str:
    """The cell that names ``items`` (the reverse of :func:`cell_items`)."""
    if as_list:
        return str([[i] for i in items])
    sep = separator or ","
    return (sep + " " if sep == "," else sep).join(items)


def is_list_cell(value: Any) -> bool:
    return not is_empty(value) and _literal(value) is not None


def is_code(item: str, column: Dict[str, Any]) -> bool:
    pattern = column.get("code_pattern")
    return True if not pattern else re.search(str(pattern), item) is not None


def kind_of(node: Any) -> Optional[str]:
    kind = getattr(node, "stratigraphic_kind", None)
    return str(kind) if kind else None


def type_of(node: Any) -> Optional[str]:
    """The type of a unit as ``when_unit_type`` names it: the code its row has,
    in its canonical form (a ``WSU`` is a USM)."""
    from ..rapporti import canonical_unita_tipo
    from ..unit_row import row_code
    code = row_code(node)
    return canonical_unita_tipo(code) if code else None


def is_of_type(entry: Any, code: Optional[str]) -> bool:
    """Whether a column (or a sub-unit) is of the units of type ``code``
    (:func:`type_of`): one that names no type is of all of them."""
    if not isinstance(entry, dict) or WHEN_UNIT_TYPE not in entry:
        return True
    from ..rapporti import canonical_unita_tipo
    wanted = entry[WHEN_UNIT_TYPE]
    wanted = [wanted] if isinstance(wanted, str) else wanted or ()
    return code is not None and code in {canonical_unita_tipo(str(c)) for c in wanted}


def part_of_value(column: Dict[str, Any]) -> str:
    """Which part of the PropertyNode a column gives: ``value``, ``min``,
    ``max`` or ``description``."""
    return str(column.get("range_limit") or column.get("property_part") or "value")


def takes_the_place(own: Dict[str, Any], other: Dict[str, Any]) -> bool:
    """Whether two columns of one ``property_name`` give the same thing: the
    same part of it, or one the value and the other a limit of it."""
    a, b = part_of_value(own), part_of_value(other)
    return (str(own["property_name"]).lower() == str(other["property_name"]).lower()
            and (a == b or "description" not in (a, b) and "value" in (a, b)))


def columns_of_unit(columns: Dict[str, Any], node: Any) -> Dict[str, Any]:
    """``column_mappings`` as this unit reads it: by its kind
    (:func:`columns_for`) and by its type (``when_unit_type``)."""
    if any(isinstance(c, dict) and "by_unit_kind" in c for c in (columns or {}).values()):
        columns = columns_for(columns, kind_of(node))
    if not any(isinstance(c, dict) and WHEN_UNIT_TYPE in c for c in (columns or {}).values()):
        return columns
    code = type_of(node)
    out = {n: c for n, c in columns.items() if is_of_type(c, code)}
    own = [c for c in out.values() if WHEN_UNIT_TYPE in c and makes_property(c)]
    kept = {n: c for n, c in out.items()
            if not makes_property(c) or WHEN_UNIT_TYPE in c
            or not any(takes_the_place(o, c) for o in own)}
    # MICRO-PYA12 (E.D. 30 Dec 2026) · ONE measure: the column of every unit
    # that gives the same part of the same quale is the FALLBACK of the
    # column of this type, read when that one is empty (lunghezza_usm, then
    # lunghezza_max, on a wall). Both filled: the first is read, and the
    # importer counts the rows where they differ (SAME_MEASURE).
    for name, column in list(kept.items()):
        if WHEN_UNIT_TYPE not in column or not makes_property(column):
            continue
        same = [n for n, c in out.items() if n not in kept and makes_property(c)
                and WHEN_UNIT_TYPE not in c and "when_empty" not in c
                and str(c["property_name"]).lower() == str(column["property_name"]).lower()
                and part_of_value(c) == part_of_value(column)]
        if same:
            kept[name] = {**column, "when_empty": [*(column.get("when_empty") or ()), *same],
                          SAME_MEASURE: same}
    return kept


#: the runtime key of a column of one type with the columns of every unit that
#: are its fallback (:func:`columns_of_unit`), never written in a mapping
SAME_MEASURE = "_same_measure"


def same_measure_conflicts(columns: Dict[str, Any], row: Dict[str, Any]) -> List[tuple]:
    """``[(column read, column not read)]``: the pairs of columns of one measure
    both filled, with different values, in *row*."""
    out = []
    for name, column in (columns or {}).items():
        if not isinstance(column, dict) or is_empty(row.get(name)):
            continue
        for other in column.get(SAME_MEASURE) or ():
            if not is_empty(row.get(other)) and \
                    number_or_text(row[other]) != number_or_text(row[name]):
                out.append((name, other))
    return out


def columns_for(columns: Dict[str, Any], kind: Optional[str]) -> Dict[str, Any]:
    """``column_mappings`` as a unit of that ``stratigraphic_kind`` reads it:
    an arrival of ``by_unit_kind`` in place of the column's own."""
    out: Dict[str, Any] = {}
    for name, column in (columns or {}).items():
        if isinstance(column, dict) and isinstance(column.get("by_unit_kind"), dict):
            other = column["by_unit_kind"].get(kind) if kind else None
            column = other if isinstance(other, dict) else {
                k: v for k, v in column.items() if k != "by_unit_kind"}
        out[name] = column
    return out


def makes_property(column: Any) -> bool:
    return (isinstance(column, dict) and bool(column.get("property_name"))
            and column.get("node_type") in (None, "", "PropertyNode")
            and not any(column.get(f) for f in NOT_A_PROPERTY))


def number_or_text(value: Any) -> Any:
    """A number when the cell is one; else its text, kept as written."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    try:
        return float(str(value).strip().replace(",", "."))
    except ValueError:
        return str(value).strip()


def cell_of(column: Any, col: str, row: Dict[str, Any]) -> Any:
    """The cell a column is read from: its own, or, when it is empty, the first
    of its ``when_empty`` that is not."""
    value = row.get(col)
    if is_empty(value) and isinstance(column, dict):
        for older in column.get("when_empty") or ():
            if not is_empty(row.get(older)):
                return row[older]
    return value


def read_when_empty(columns: Dict[str, Any], row: Dict[str, Any]) -> set:
    """The older columns this row was read from (``when_empty``)."""
    out = set()
    for col, column in (columns or {}).items():
        if isinstance(column, dict) and column.get("when_empty") and is_empty(row.get(col)):
            out |= {o for o in column["when_empty"] if not is_empty(row.get(o))}
    return out


def property_rows(columns: Dict[str, Any], row: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The PropertyNodes a row gives its unit, in the order of the file:
    ``[{suffix, name, value, description, range, unit, column}]`` — ``suffix``
    ends the id, ``column`` is the one the value is of
    (``<unit>_<suffix>``), ``description`` is None when the row gives none
    (it then mirrors the value), ``range`` is None for a plain value."""
    out: Dict[str, Dict[str, Any]] = {}

    def item(suffix: str, name: str) -> Dict[str, Any]:
        return out.setdefault(suffix, {"suffix": suffix, "name": name, "value": None,
                                       "description": None, "range": None, "unit": None,
                                       "column": None})

    for col, column in (columns or {}).items():
        if not makes_property(column):
            continue
        value, name = cell_of(column, col, row), str(column["property_name"])
        if is_empty(value):
            continue
        if column.get("unit") and column.get("cell_format") != "list":
            item(name, name)["unit"] = str(column["unit"])
        if column.get("cell_format") == "list":
            for term in cell_items(value):
                item(f"{name}_{slug(term) or term}", name).update(value=term, column=col)
        elif column.get("range_limit") in ("min", "max"):
            one = item(name, name)
            one["range"] = {**(one["range"] or {}),
                            column["range_limit"]: number_or_text(value)}
        elif column.get("property_part") == "description":
            item(name, name)["description"] = str(value)
        else:
            item(name, name).update(value=str(value), column=col)
    return list(out.values())


def known_unit_types() -> frozenset:
    """The codes ``when_unit_type`` may name."""
    from ..rapporti import S3DGRAPHY_TYPE_TO_UNITA_TIPO, UNITA_TIPO_CANONICAL
    from ..utils.utils import KIND_OF_CODE, STRATIGRAPHIC_CLASS_MAP
    return frozenset(UNITA_TIPO_CANONICAL) | frozenset(KIND_OF_CODE) | frozenset(
        STRATIGRAPHIC_CLASS_MAP) | frozenset(S3DGRAPHY_TYPE_TO_UNITA_TIPO.values())


def check_unit_types(where: str, entry: Dict[str, Any], errors: List[str]) -> None:
    """The shape of ``when_unit_type`` on a column or a sub-unit."""
    if WHEN_UNIT_TYPE not in entry:
        return
    codes = entry[WHEN_UNIT_TYPE]
    codes = [codes] if isinstance(codes, str) else codes
    if not isinstance(codes, list) or not codes or not all(
            isinstance(c, str) and c for c in codes):
        errors.append(f"{where}: when_unit_type is the code of a unit type, or a list of "
                      f"them ([\"USM\"])")
        return
    unknown = [c for c in codes if c not in known_unit_types()]
    if unknown:
        errors.append(f"{where}: when_unit_type: {', '.join(unknown)} is not a unit type "
                      f"(US, USM, USR, USD, SF, USVs… or a translation of theirs): the "
                      f"column would never be read")


def _check_when_unit_type(name: str, column: Dict[str, Any], columns: Dict[str, Any],
                          errors: List[str]) -> None:
    where = f"column {name!r}"
    check_unit_types(where, column, errors)
    if "by_unit_kind" in column:
        errors.append(f"{where}: when_unit_type and by_unit_kind say two different things "
                      f"of one column: keep one of the two")
    elif not (makes_property(column) or column.get("is_linked_entity")
              or column.get("node_type") == "LocationNodeGroup"
              or column.get("node_type") in GROUP_EDGES and not column.get("act_kind")):
        errors.append(f"{where}: when_unit_type is of a column that gives a quale, a place, "
                      f"a group or a linked entity; this one is read on every row")
    if not makes_property(column):
        return
    mine = _canonical_types(column)
    for other, cfg in columns.items():
        if other != name and makes_property(cfg) and WHEN_UNIT_TYPE in cfg \
                and mine & _canonical_types(cfg) and takes_the_place(column, cfg):
            errors.append(f"{where}: {other!r} already gives {column['property_name']!r} on "
                          f"{', '.join(sorted(mine & _canonical_types(cfg)))}: the way back "
                          f"could not tell which of the two columns the value is of")


def _canonical_types(column: Dict[str, Any]) -> set:
    from ..rapporti import canonical_unita_tipo
    codes = column.get(WHEN_UNIT_TYPE)
    return {canonical_unita_tipo(str(c))
            for c in ([codes] if isinstance(codes, str) else codes or ())}


def check(name: str, column: Dict[str, Any], columns: Dict[str, Any],
          errors: List[str], warnings: List[str], fmt: str = "sqlite") -> None:
    """The shape of the keys of this module on one column."""
    used = [k for k in KEYS if k in column]
    if not used:
        return
    where = f"column {name!r}"
    if fmt != "sqlite":
        warnings.append(f"{where}: {', '.join(used)} is read from a database table "
                        f"only — a {fmt or 'source of this format'} ignores it")
    if "range_limit" in column:
        if column["range_limit"] not in ("min", "max"):
            errors.append(f"{where}: range_limit is min or max")
        if not makes_property(column):
            errors.append(f"{where}: range_limit is a limit of a property_name")
        twins = [n for n, c in columns.items() if n != name and makes_property(c)
                 and c.get("property_name") == column.get("property_name")
                 and c.get("range_limit") == column["range_limit"]
                 # by the unit's type: see _check_when_unit_type
                 and WHEN_UNIT_TYPE not in c and WHEN_UNIT_TYPE not in column]
        if twins:
            errors.append(f"{where}: {twins[0]!r} is already the {column['range_limit']} "
                          f"of {column.get('property_name')!r}")
    if "property_part" in column:
        if column["property_part"] not in ("description", "value"):
            errors.append(f"{where}: property_part is description (or value, on a record "
                          f"that is itself a property)")
        if column["property_part"] == "description" and not any(n != name and makes_property(c) and "property_part" not in c
                   and c.get("property_name") == column.get("property_name")
                   for n, c in columns.items()):
            errors.append(f"{where}: no other column gives the value of "
                          f"{column.get('property_name')!r}, whose description it is")
    if "cell_format" in column and column["cell_format"] not in ("list", "measures"):
        errors.append(f"{where}: cell_format is list or measures")
    if (column.get("cell_format") == "measures") != (
            isinstance(column.get("measures"), dict)
            and isinstance(column["measures"].get("value"), int)):
        errors.append(f"{where}: cell_format measures goes with measures {{name, value, "
                      f"unit?, qualia}}, name and value the positions in each row of the cell")
    if "when_empty" in column:
        older = column["when_empty"]
        if not isinstance(older, list) or not older or not all(
                isinstance(o, str) and o and o != name for o in older):
            errors.append(f"{where}: when_empty is a list of the older columns read when "
                          f"this one is empty")
        elif any(o in columns for o in older):
            errors.append(f"{where}: when_empty reads "
                          f"{', '.join(o for o in older if o in columns)}, which the mapping "
                          f"reads on its own: an older column belongs to excluded_columns")
        if not makes_property(column):
            errors.append(f"{where}: when_empty is of a column with property_name")
    if "code_pattern" in column:
        try:
            re.compile(str(column["code_pattern"]))
        except re.error as exc:
            errors.append(f"{where}: code_pattern is not a regular expression ({exc})")
        if column.get("node_type") != "SampleNode":
            errors.append(f"{where}: code_pattern says which items are samples "
                          f"(node_type SampleNode)")
    if WHEN_UNIT_TYPE in column:
        _check_when_unit_type(name, column, columns, errors)
    if "by_unit_kind" in column:
        kinds = column["by_unit_kind"]
        if not isinstance(kinds, dict) or not kinds:
            errors.append(f"{where}: by_unit_kind is an object {{kind: arrival}}")
            return
        for kind, arrival in kinds.items():
            if kind not in UNIT_KINDS:
                errors.append(f"{where}: by_unit_kind: {kind!r} is not one of "
                              f"{', '.join(UNIT_KINDS)}")
            if not isinstance(arrival, dict) or not (
                    arrival.get("property_name") or arrival.get("node_type")):
                errors.append(f"{where}: by_unit_kind.{kind} arrives nowhere: name "
                              f"property_name or node_type")
