"""THE COMPOSITION OF A VALUE — mapping grammar 1.9 (MICRO-PT94, E.D. 22 Dec 2026).

A value that no column holds as it is — the LABEL of a unit (``GT16.1.1.USM102``),
a description put together from two columns — is COMPOSED from parts. The
grammar is declarative and CLOSED: five operations, no expression, no eval.

## The shape

A composition is an object; so is each of its parts::

    {"parts": [part, ...], "separator": "."}

    part := {"column": "area"}                 the value of a column of the row
          | {"text": "US"}                     a fixed text
          | {"first_of": ["quota_abs", "quota_relativa"]}
                                               the first non-empty of more columns
          | {"param": "site_code"}             a value given at import (PARAMS)
          | {"parts": [...], "separator": ""}  a composition inside (glued parts)

and every part (the composition too) may carry, applied in this order:

* ``replace`` — a small table of substitutions ``{"Area 1": "A1"}``, on the
  whole value (stripped), exact match; a value not in the table stays as it is;
* ``case`` — ``"upper"`` or ``"lower"``;
* ``pad`` — a width: zeros in front of a value shorter than it (``7`` → ``007``).

The separator stands BETWEEN two non-empty parts: an empty part falls with its
separator (``{site}.{area}.{settore}`` with no settore → ``GT16.1``), as
``node_name_template`` did. A key that is none of the above is refused
(:func:`check`): an unknown operation is a mistake, never ignored.

## Where it is written

* ``table_settings.name_compose`` (or ``source_settings``) — the label of a
  record's node. ``node_name_template`` stays valid and is the same thing:
  :func:`from_template` reads one as a composition. When both are there the
  composition wins for a 1.9 reader; a reader of 1.8 or older (pyArchInit's
  copy of the library) reads the template, so a mapping that keeps both reads
  the same label in both — the site code aside, which only a 1.9 import gives;
* ``compose`` on an entry of ``column_mappings`` — an ARRIVAL whose value is
  composed (a description, a property): the entry's name is not a column of
  the source, the row gets it before the entry is read (:func:`fill`). Such an
  arrival is DERIVED (:func:`is_derived`): it never goes back to the source,
  and the way back never reads anything from it nor from a label.

## The parameters

``PARAMS`` are the values a person gives ONCE, at import: ``site_code``, the
short code of the site (pyArchInit's ``site_table`` has only the full name).
It is written where the graph keeps the code of its study
(``StudyNode.data.code``, :func:`s3dgraphy.hdto.study_code`), never in a node's
``data``; an absent parameter is an empty part, so a mapping that names it
imports as before when nobody gives it.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Mapping, Optional

#: The keys that say where a part's value comes from — exactly one per part.
SOURCES = ("column", "text", "first_of", "param", "parts")
#: The keys that change a value — in this order.
OPERATIONS = ("replace", "case", "pad")
#: What else a part may say: the separator of its own parts.
OTHER = ("separator",)
#: Every key a part may carry; anything else is an unknown operation.
KEYS = SOURCES + OPERATIONS + OTHER
#: The values given at import.
PARAMS = ("site_code",)
#: The cases.
CASES = ("upper", "lower")
#: The separator when none is said.
DEFAULT_SEPARATOR = "."


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


# ── the shape ────────────────────────────────────────────────────────────────

def check(spec: Any, where: str = "compose") -> List[str]:
    """The errors of a composition, in prose; empty when it holds."""
    errors: List[str] = []
    if not isinstance(spec, dict):
        return [f"{where}: a composition is an object {{parts, separator}}"]
    unknown = [k for k in spec if k not in KEYS]
    if unknown:
        errors.append(f"{where}: unknown operation {', '.join(map(repr, unknown))} — a "
                      f"composition knows {', '.join(KEYS)}")
    sources = [k for k in SOURCES if k in spec]
    if len(sources) != 1:
        errors.append(f"{where}: a part takes its value from exactly one of "
                      f"{', '.join(SOURCES)} (found {', '.join(sources) or 'none'})")
    if "column" in spec and not (isinstance(spec["column"], str) and spec["column"].strip()):
        errors.append(f"{where}: column is the name of a column")
    if "text" in spec and not isinstance(spec["text"], str):
        errors.append(f"{where}: text is a string")
    if "first_of" in spec:
        cols = spec["first_of"]
        if not (isinstance(cols, list) and cols and all(isinstance(c, str) and c.strip() for c in cols)):
            errors.append(f"{where}: first_of is a list of column names")
    if "param" in spec and spec["param"] not in PARAMS:
        errors.append(f"{where}: param {spec['param']!r} is not one of {', '.join(PARAMS)}")
    if "parts" in spec:
        parts = spec["parts"]
        if not isinstance(parts, list) or not parts:
            errors.append(f"{where}: parts is a list of parts")
        else:
            for i, part in enumerate(parts):
                errors += check(part, f"{where}.parts[{i}]")
    if "separator" in spec and not isinstance(spec["separator"], str):
        errors.append(f"{where}: separator is a string")
    if "replace" in spec:
        table = spec["replace"]
        if not (isinstance(table, dict) and all(isinstance(v, str) for v in table.values())):
            errors.append(f"{where}: replace is a table {{value: substitute}} of strings")
    if "case" in spec and spec["case"] not in CASES:
        errors.append(f"{where}: case is {' or '.join(CASES)}")
    if "pad" in spec and not (isinstance(spec["pad"], int) and not isinstance(spec["pad"], bool)
                              and 0 < spec["pad"] <= 32):
        errors.append(f"{where}: pad is a width, a whole number from 1 to 32")
    return errors


def columns_of(spec: Any) -> List[str]:
    """The source columns a composition reads, in order, each once."""
    out: List[str] = []

    def walk(part: Any) -> None:
        if not isinstance(part, dict):
            return
        if isinstance(part.get("column"), str):
            out.append(part["column"])
        for c in part.get("first_of") or []:
            if isinstance(c, str):
                out.append(c)
        for p in part.get("parts") or []:
            walk(p)
    walk(spec)
    seen: set = set()
    return [c for c in out if not (c in seen or seen.add(c))]


def params_of(spec: Any) -> List[str]:
    """The parameters a composition asks at import."""
    out: List[str] = []

    def walk(part: Any) -> None:
        if not isinstance(part, dict):
            return
        if part.get("param") in PARAMS and part["param"] not in out:
            out.append(part["param"])
        for p in part.get("parts") or []:
            walk(p)
    walk(spec)
    return out


# ── the value ────────────────────────────────────────────────────────────────

def value(spec: Dict[str, Any], row: Mapping[str, Any],
          params: Optional[Mapping[str, Any]] = None) -> str:
    """The composed value of ``row``. Raises ``ValueError`` on a composition
    :func:`check` refuses — an unknown operation is never applied silently."""
    errors = check(spec)
    if errors:
        raise ValueError("; ".join(errors))
    return _value(spec, row, params or {})


def _value(part: Dict[str, Any], row: Mapping[str, Any], params: Mapping[str, Any]) -> str:
    if "column" in part:
        out = _text(row.get(part["column"]))
    elif "text" in part:
        out = str(part["text"])
    elif "first_of" in part:
        out = next((v for v in (_text(row.get(c)) for c in part["first_of"]) if v), "")
    elif "param" in part:
        out = _text(params.get(part["param"]))
    else:
        sep = part.get("separator", DEFAULT_SEPARATOR)
        out = sep.join(v for v in (_value(p, row, params) for p in part["parts"]) if v)
    if out and isinstance(part.get("replace"), dict):
        out = part["replace"].get(out, out)
    case = part.get("case")
    if case == "upper":
        out = out.upper()
    elif case == "lower":
        out = out.lower()
    width = part.get("pad")
    if out and isinstance(width, int) and len(out) < width:
        out = "0" * (width - len(out)) + out
    return out


def preview(spec: Dict[str, Any], rows: Iterable[Mapping[str, Any]],
            params: Optional[Mapping[str, Any]] = None) -> List[str]:
    """The composed value of each row — what an editor shows on three true rows."""
    return [value(spec, r, params) for r in rows]


def rows_of_fields(fields: Iterable[Dict[str, Any]], n: int = 3) -> List[Dict[str, str]]:
    """The first ``n`` rows of a source, rebuilt from the samples of its fields
    (:func:`s3dgraphy.mappings.authoring.source_fields` reads them from the same
    first rows, so the i-th sample of every field is the i-th row)."""
    fields = [f for f in fields if isinstance(f, dict) and f.get("name")]
    count = min([n] + [len(f.get("samples") or []) for f in fields]) if fields else 0
    return [{f["name"]: (f.get("samples") or [""])[i] for f in fields} for i in range(count)]


# ── node_name_template is a composition ──────────────────────────────────────

_PLACEHOLDER = re.compile(r"\{(\w+)\}")


def from_template(template: str) -> Dict[str, Any]:
    """``node_name_template`` read as a composition: the dots separate the
    parts, what is glued inside a dotted segment (``{unita_tipo}{us}``) is a
    composition with no separator, a literal is a ``text`` part.
    ``{area}.{settore}.{unita_tipo}{us}`` →
    ``{"parts": [{"column": "area"}, {"column": "settore"},
    {"parts": [{"column": "unita_tipo"}, {"column": "us"}], "separator": ""}],
    "separator": "."}``."""
    parts: List[Dict[str, Any]] = []
    for segment in str(template or "").split("."):
        pieces: List[Dict[str, Any]] = []
        pos = 0
        for m in _PLACEHOLDER.finditer(segment):
            if m.start() > pos:
                pieces.append({"text": segment[pos:m.start()]})
            pieces.append({"column": m.group(1)})
            pos = m.end()
        if pos < len(segment):
            pieces.append({"text": segment[pos:]})
        if not pieces:
            continue
        parts.append(pieces[0] if len(pieces) == 1 else {"parts": pieces, "separator": ""})
    return {"parts": parts or [{"text": ""}], "separator": "."}


def name_compose_of(settings: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """The composition of a record's label: ``name_compose``, else the
    ``node_name_template`` read as one, else ``None`` (the bare id)."""
    spec = (settings or {}).get("name_compose")
    if isinstance(spec, dict):
        return spec
    template = (settings or {}).get("node_name_template")
    if isinstance(template, str) and template.strip():
        return from_template(template)
    return None


# ── composed arrivals ────────────────────────────────────────────────────────

def is_derived(column: Any) -> bool:
    """An entry whose value is composed: derived, it never goes back."""
    return isinstance(column, dict) and isinstance(column.get("compose"), dict)


#: What a composed arrival may not be: its identity is a column's.
COMPOSE_REFUSED = ("is_id", "is_key", "is_relation", "is_filter", "is_passthrough",
                   "handled_by", "voices", "constant", "also", "source_column",
                   "source_path")


def check_columns(columns: Mapping[str, Any], errors: List[str]) -> None:
    """The shape of every ``compose`` of a ``column_mappings`` block."""
    for name, column in (columns or {}).items():
        if not is_derived(column) and not (isinstance(column, dict) and "compose" in column):
            continue
        where = f"column {name!r}: compose"
        errors += check(column["compose"], where)
        refused = [k for k in COMPOSE_REFUSED if k in column]
        if refused:
            errors.append(f"column {name!r} carries {', '.join(refused)}: a composed "
                          f"arrival is derived — never the record's identity nor a "
                          f"source of its own")


def check_settings(settings: Mapping[str, Any], errors: List[str]) -> None:
    """The shape of ``name_compose`` on the source block."""
    if "name_compose" in (settings or {}):
        errors += check(settings["name_compose"], "source_settings.name_compose")


def fill(row: Dict[str, Any], columns: Mapping[str, Any],
         params: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """``row`` with the value of every composed arrival under its name — in
    place, and returned. A composition that does not hold writes nothing."""
    for name, column in (columns or {}).items():
        if not is_derived(column):
            continue
        try:
            row[name] = value(column["compose"], row, params)
        except ValueError:
            continue
    return row


# ── the labels of an import ──────────────────────────────────────────────────

def duplicates(label_rows: Mapping[str, Iterable[Any]]) -> List[Dict[str, Any]]:
    """``[{label, rows}]`` — the labels more than one row produced, in order.
    Nothing is renumbered: the list is what a person reads to decide."""
    out = []
    for label, rows in (label_rows or {}).items():
        rows = list(rows)
        if len(rows) > 1:
            out.append({"label": label, "rows": rows})
    return out
