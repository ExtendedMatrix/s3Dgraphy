"""The list of the sources (``source_list.xlsx``) as a way IN (MICRO-PT99).

E.D., 22 Dec 2026: the list is no longer the register kept in step with the
graph by hand; it is an ENTRY format — whoever works in a library or an archive
fills a sheet, the graph reads it and makes documents of it. The truth is in the
graph.

**Which sheet, which mapping.** Every registered mapping of type ``source_list``
(``mappings/source_list/``: the English template, the Italian one, the old
ID/TITLE list) is tried on every sheet of the workbook: the header row is the
row, among the first twenty, that names the mapping's identifier column and the
most of its columns (mapped or excluded); names are compared without case,
spaces or punctuation (``original id.`` = ``Original ID``). A sheet where no
header is found — the template's ``README`` — is skipped and said. A project
may have two sheets, «Analytical Sources» and «Comparative Sources»: both are
read, and each document says the sheet it comes from (``sheet``); the sheet's
name gives the document's ``role`` (analytical / comparative), the first axis of
the DocumentNode, never a new field.

**What a column becomes** is the mapping's, in the grammar of every mapping:
the identifier (``is_id``) is the document's name (``D.01``), ``is_description``
its description — COMPOSED when the entry says ``compose`` (the Notes after the
Description, MICRO-PT102), ``is_attribute`` an attribute of the node (``url``,
as written: a citation too), a ``PropertyNode`` column a property of the
document with its quale (``original id.`` → ``inventory_number``, has_property),
a column whose ``value_terms`` give the datamodel's closed fields (grammar
1.10: ``Type`` → ``content_nature``, ``document_type``, ``document_subtype``)
those fields — a value without a correspondence does not enter, and the plan
lists it (``unmapped_terms``). The columns in ``excluded_columns`` — and any
other column the sheet has — do not enter: the plan says they hold values,
how many, with examples (E.D., 23 Dec 2026: «Property that can validate»
stays in the sheet, «Preview» has no field).

**A repeatable import.** :func:`plan` reads the sheet against a graph and says,
before anything is written, three outcomes: ``new`` (no document of that name),
``same`` (there, and the sheet says nothing the graph does not), ``different``
(there, and field by field the graph's value and the sheet's: ``fill`` where
the graph is empty, ``conflict`` where it says another thing). A composed
description is compared as composed: a re-import never adds a note twice, and
a note written in the sheet after the first import is a difference. :func:`apply`
writes the new documents and the fills; on a conflict the GRAPH wins, unless the
person chose the sheet on that entry (``take_sheet``). Rows without an
identifier, identifiers written twice in the workbook and the template's example
row are listed and skipped — never corrected nor numbered by themselves. A
document's name is its identity: never two documents of one name.

**DosCo.** When a ``DosCo`` folder is beside the workbook, the plan says which
documents have a file there (``D.02_….pdf``, read by the one DosCo rule,
:func:`s3dgraphy.resources.fs_backend.em_id_of`) and which do not. Linking the
files is the DosCo door's (:func:`s3dgraphy.door.dosco_plan` /
:func:`~s3dgraphy.door.bring_in_dosco`, which asks the date of every
document): here only the information.
"""

from __future__ import annotations

import datetime as _dt
import os
import re
import uuid
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

#: the mapping type of the registry this importer reads
MAPPING_TYPE = "source_list"

#: how many rows of a sheet are looked at for the header
SCAN_ROWS = 20

#: the fields of a document a source list can say, in the order shown (a
#: property's quale, e.g. ``inventory_number``, comes after them)
FIELDS = ("description", "url", "content_nature", "document_type", "document_subtype", "role")

#: the fields kept in the document's ``data`` — its declared closed fields
DATA_FIELDS = ("role", "content_nature", "document_type", "document_subtype", "geometry")

#: the fields of the node itself; any other field is a PROPERTY of the document
NODE_FIELDS = ("description", "url") + DATA_FIELDS

#: words that mark the example row of a template («example row — replace or
#: delete»); a row with one of them in any cell is skipped, never imported
EXAMPLE_MARKS = ("example row", "riga d'esempio", "riga di esempio", "riga esempio")

#: the sheet's name → the document's role (the first axis of DocumentNode)
_ROLE_WORDS = (("comparativ", "comparative"), ("analytic", "analytical"),
               ("analitic", "analytical"))

_KEY = re.compile(r"[\W_]+", re.UNICODE)


def column_key(name: Any) -> str:
    """A column's name as compared: lower case, without spaces and punctuation."""
    return _KEY.sub("", str(name or "").strip().lower())


def role_of_sheet(sheet: str) -> Optional[str]:
    """``analytical`` / ``comparative`` from a sheet's name, or None."""
    low = str(sheet or "").lower()
    for word, role in _ROLE_WORDS:
        if word in low:
            return role
    return None


def _text(value: Any) -> str:
    """A cell as text: stripped, a whole number without ``.0``, a date ISO."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if value != value:
            return ""
        if value.is_integer():
            return str(int(value))
    if isinstance(value, (_dt.datetime, _dt.date)):
        return value.isoformat()
    return str(value).strip()


# ── the mappings ────────────────────────────────────────────────────────────

def mappings() -> List[Dict[str, Any]]:
    """The registered ``source_list`` mappings as this importer reads them:
    ``[{name, display_name, mapping, columns: {key: (column, field)},
    excluded: {key: (column, entry)}, id_key, compose, parts, typed, props}]`` —
    ``field`` is ``name``, ``description``, an attribute (``url``), a quale
    (``inventory_number``: ``props``) or ``type:<column>`` for a table of
    correspondences onto the datamodel's fields (``typed: {field: column
    entry}``); ``compose`` the composition of the description and ``parts``
    the keys of the columns it reads; a column mapped to anything else is
    counted with the excluded ones (``hypothesis`` says what it was)."""
    from ..mappings import mapping_registry
    from ..mappings import compose as _compose
    from ..mappings.value_terms import is_fields_column
    from ..terms import quale_of
    out = []
    for name, display, _desc in mapping_registry.list_available_mappings(MAPPING_TYPE):
        data = mapping_registry.load_mapping(name, MAPPING_TYPE) or {}
        cols: Dict[str, Tuple[str, str]] = {}
        excluded: Dict[str, Tuple[str, Dict[str, Any]]] = {}
        typed: Dict[str, Dict[str, Any]] = {}
        props: Dict[str, str] = {}
        parts: Dict[str, str] = {}
        spec = None
        id_key = None
        for col, cfg in (data.get("column_mappings") or {}).items():
            if not isinstance(cfg, dict) or str(col).startswith("_"):
                continue
            if cfg.get("is_id"):
                cols[column_key(col)] = (col, "name")
                id_key = column_key(col)
            elif cfg.get("is_description"):
                cols[column_key(col)] = (col, "description")
                if _compose.is_derived(cfg):
                    spec = cfg["compose"]
                    for c in _compose.columns_of(spec):
                        parts[column_key(c)] = c
            elif cfg.get("is_attribute") and cfg.get("property_name") in ("url",):
                cols[column_key(col)] = (col, str(cfg["property_name"]))
            elif is_fields_column(cfg):
                field = f"type:{col}"
                cols[column_key(col)] = (col, field)
                typed[field] = cfg
            elif cfg.get("node_type") == "PropertyNode" and quale_of(cfg.get("property_name")):
                quale = str(quale_of(cfg.get("property_name")))
                cols[column_key(col)] = (col, quale)
                props[quale] = col
            else:
                excluded[column_key(col)] = (col, {"hypothesis": cfg})
        for col, entry in (data.get("excluded_columns") or {}).items():
            if not str(col).startswith("_"):
                excluded[column_key(col)] = (col, entry if isinstance(entry, dict) else {})
        for k in list(parts):
            if k in cols:
                parts.pop(k)
            excluded.pop(k, None)
        if id_key is None and data.get("id_column"):
            id_key = column_key(data["id_column"])
            cols.setdefault(id_key, (data["id_column"], "name"))
        if id_key:
            out.append({"name": name, "display_name": display or name, "mapping": data,
                        "columns": cols, "excluded": excluded, "id_key": id_key,
                        "compose": spec, "parts": parts, "typed": typed, "props": props})
    return out


def _header_in(rows: Sequence[Sequence[Any]], m: Dict[str, Any]) -> Optional[Tuple[int, int]]:
    """``(row index, how many of the mapping's columns it names)`` — the best
    header of the mapping among ``rows``, or None when no row names its id."""
    known = set(m["columns"]) | set(m["excluded"]) | set(m.get("parts") or {})
    best = None
    for i, row in enumerate(rows):
        keys = {column_key(v) for v in row if _text(v)}
        if m["id_key"] not in keys:
            continue
        n = len(keys & known)
        if n >= 2 and (best is None or n > best[1]):
            best = (i, n)
    return best


# ── reading ─────────────────────────────────────────────────────────────────

def read(path: str, *, mapping_name: Optional[str] = None) -> Dict[str, Any]:
    """The workbook read: ``{file, mapping, mapping_display, sheets, skipped_sheets,
    rows, skipped, blank_rows, excluded}``.

    ``rows``: ``[{name, sheet, row, role, fields: {description?, url?, role?}}]``
    — only the rows that will be compared (identifier present, not an example,
    not written twice); ``skipped``: ``[{sheet, row, name, reason}]`` with
    ``reason`` ``no_id`` · ``example`` · ``duplicate`` (every occurrence of an
    identifier written twice, ``also`` where the others are); ``excluded``:
    ``[{column, count, examples: [{name, value}], hypothesis?, notes?}]`` the
    columns that hold values and do not enter; ``unmapped_terms``: ``[{column,
    value, count, names}]`` the values of a table of correspondences (``Type``)
    that have no entry in the mapping, so do not enter. ``ValueError`` when no
    sheet has the header of a source list."""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        cands = mappings()
        if mapping_name:
            cands = [m for m in cands if m["name"] == mapping_name]
            if not cands:
                raise ValueError(f"no source_list mapping named {mapping_name!r}")
        found = []
        skipped_sheets = []
        for ws in wb.worksheets:
            data = [list(r) for r in ws.iter_rows(values_only=True)]
            top = data[:SCAN_ROWS]
            best = None
            for m in cands:
                h = _header_in(top, m)
                if h is None:
                    continue
                score = (h[1] / max(1, len(m["columns"]) + len(m["excluded"])
                                    + len(m.get("parts") or {})), h[1])
                if best is None or score > best[0]:
                    best = (score, m, h[0])
            if best is None:
                skipped_sheets.append({"sheet": ws.title,
                                       "reason": "no header of a source list in its first "
                                                 f"{SCAN_ROWS} rows"})
                continue
            found.append((ws.title, best[1], best[2], data))
    finally:
        wb.close()
    if not found:
        raise ValueError("no sheet of this workbook has the header of a source list "
                         "(Name / Description / Url…, Nome / Descrizione…, ID / TITLE)")
    # one mapping for the workbook: the one that fits most of its sheets
    by_name: Dict[str, int] = {}
    for _s, m, _h, _d in found:
        by_name[m["name"]] = by_name.get(m["name"], 0) + 1
    chosen = max(found, key=lambda f: by_name[f[1]["name"]])[1]
    from ..mappings import compose as _compose
    from ..mappings.value_terms import fields_for
    sheets, rows, skipped = [], [], []
    blank = 0
    excluded: Dict[str, Dict[str, Any]] = {}
    unmapped: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for title, m, hrow, data in found:
        header = data[hrow]
        role = role_of_sheet(title)
        where: Dict[int, Tuple[str, str]] = {}
        other: Dict[int, Tuple[str, Dict[str, Any]]] = {}
        # the columns a composed description reads, under the mapping's names
        part_at: Dict[int, str] = {}
        for c, v in enumerate(header):
            k = column_key(v)
            if not k:
                continue
            if k in m["columns"]:
                where[c] = (str(v).strip(), m["columns"][k][1])
            elif k in (m.get("parts") or {}):
                part_at[c] = m["parts"][k]
            else:
                other[c] = (str(v).strip(), m["excluded"].get(k, (v, {}))[1])
        n_docs = 0
        for i, raw in enumerate(data[hrow + 1:], start=hrow + 2):
            cells = [_text(x) for x in raw]
            if not any(cells):
                blank += 1
                continue
            name = ""
            fields: Dict[str, str] = {}
            typed_values: List[Tuple[str, str]] = []
            by_name: Dict[str, str] = {}
            for c, (col, field) in where.items():
                v = cells[c] if c < len(cells) else ""
                by_name[m["columns"][column_key(col)][0]] = v
                if field == "name":
                    name = v
                elif field.startswith("type:"):
                    if v:
                        typed_values.append((field, v))
                elif v:
                    fields[field] = v
            for c, col in part_at.items():
                by_name[col] = cells[c] if c < len(cells) else ""
            if m.get("compose"):
                composed = _compose.value(m["compose"], by_name)
                if composed:
                    fields["description"] = composed
                else:
                    fields.pop("description", None)
            low = " ".join(cells).lower()
            if any(mark in low for mark in EXAMPLE_MARKS):
                skipped.append({"sheet": title, "row": i, "name": name, "reason": "example"})
                continue
            if not name:
                skipped.append({"sheet": title, "row": i, "name": "", "reason": "no_id",
                                "text": next((x for x in cells if x), "")[:80]})
                continue
            if role:
                fields["role"] = role
            # the TYPE: only through the mapping's table of correspondences
            for field, v in typed_values:
                found_fields = fields_for(m["typed"][field], v)
                if found_fields:
                    for fk, fv in found_fields.items():
                        fields.setdefault(fk, fv)
                else:
                    col = field.split(":", 1)[1]
                    u = unmapped.setdefault((col, v), {"column": col, "value": v,
                                                       "count": 0, "names": []})
                    u["count"] += 1
                    if len(u["names"]) < 12:
                        u["names"].append(name)
            for c, (col, entry) in other.items():
                v = cells[c] if c < len(cells) else ""
                if v:
                    e = excluded.setdefault(col, {"column": col, "count": 0, "examples": [],
                                                  **({"hypothesis": entry.get("hypothesis")}
                                                     if entry.get("hypothesis") else {}),
                                                  **({"notes": entry.get("notes")}
                                                     if entry.get("notes") else {})})
                    e["count"] += 1
                    if len(e["examples"]) < 3:
                        e["examples"].append({"name": name, "value": v[:200]})
            rows.append({"name": name, "sheet": title, "row": i, "fields": fields})
            n_docs += 1
        sheets.append({"sheet": title, "role": role, "header_row": hrow + 1, "mapping": m["name"],
                       "documents": n_docs})
    # an identifier written twice — in one sheet or across two — is not ours to choose
    seen: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        seen.setdefault(r["name"], []).append(r)
    keep = []
    for r in rows:
        same = seen[r["name"]]
        if len(same) > 1:
            skipped.append({"sheet": r["sheet"], "row": r["row"], "name": r["name"],
                            "reason": "duplicate",
                            "also": [f"{o['sheet']}:{o['row']}" for o in same if o is not r]})
        else:
            keep.append(r)
    skipped.sort(key=lambda s: (s["sheet"], s["row"]))
    return {"file": os.path.basename(str(path)), "mapping": chosen["name"],
            "mapping_display": chosen["display_name"],
            "source_lang": ((chosen["mapping"].get("source_settings") or {}).get("source_lang")),
            "sheets": sheets, "skipped_sheets": skipped_sheets, "rows": keep,
            "skipped": skipped, "blank_rows": blank, "excluded": list(excluded.values()),
            "unmapped_terms": sorted(unmapped.values(), key=lambda u: (-u["count"], u["value"]))}


# ── the graph ───────────────────────────────────────────────────────────────

def _documents(graph: Any) -> Dict[str, List[Any]]:
    out: Dict[str, List[Any]] = {}
    for n in getattr(graph, "nodes", []) or []:
        if getattr(n, "node_type", "") == "document":
            out.setdefault(str(getattr(n, "name", "") or "").strip(), []).append(n)
    return out


def _property_of(graph: Any, node: Any, quale: str) -> Optional[Any]:
    """The document's PropertyNode of ``quale`` (by has_property; its name or
    property_type read as the quale, :func:`s3dgraphy.terms.quale_of`)."""
    if graph is None:
        return None
    from ..terms import quale_of
    for e in getattr(graph, "edges", []) or []:
        if e.edge_type != "has_property" or e.edge_source != node.node_id:
            continue
        p = graph.find_node_by_id(e.edge_target)
        if p is None or getattr(p, "node_type", "") != "property":
            continue
        for label in (getattr(p, "property_type", None), getattr(p, "name", None)):
            if label and str(label) != "string" and quale_of(label) == quale:
                return p
    return None


def graph_value(node: Any, field: str, graph: Any = None) -> str:
    """What the graph says of a document's field (the explicit ``role``, not the
    one read from the D.nn number; a property of the document by its quale,
    which needs the ``graph``)."""
    if field == "description":
        return str(getattr(node, "description", "") or "").strip()
    if field == "url":
        return str(getattr(node, "url", "") or "").strip()
    if field in DATA_FIELDS:
        data = getattr(node, "data", None) or {}
        return str(data.get(field) or "").strip()
    prop = _property_of(graph, node, field)
    if prop is None:
        return ""
    return str(getattr(prop, "value", None) or getattr(prop, "description", "") or "").strip()


def _ordered(fields: Dict[str, str]) -> List[str]:
    """The fields of a row in the order shown: :data:`FIELDS`, then the
    properties by name."""
    return [f for f in FIELDS if f in fields] + sorted(f for f in fields if f not in FIELDS)


def _same(a: str, b: str) -> bool:
    return " ".join(a.split()) == " ".join(b.split())


def dosco_of(path: str, names: Iterable[str]) -> Optional[Dict[str, Any]]:
    """The DosCo folder beside the workbook (its name compared without case):
    ``{folder, with_file: [{name, files}], without_file: [names]}`` or None.
    A file is a document's when the DosCo rule reads that name at its start
    (:func:`~s3dgraphy.resources.fs_backend.em_id_of`)."""
    from ..resources.fs_backend import em_id_of
    base = os.path.dirname(os.path.abspath(str(path)))
    try:
        folder = next((os.path.join(base, d) for d in sorted(os.listdir(base))
                       if d.lower() == "dosco" and os.path.isdir(os.path.join(base, d))), None)
    except OSError:
        folder = None
    if not folder:
        return None
    files: Dict[str, List[str]] = {}
    for root, _dirs, leaves in os.walk(folder):
        for leaf in leaves:
            if leaf.startswith("."):
                continue
            key = em_id_of(leaf)
            if key:
                rel = os.path.relpath(os.path.join(root, leaf), folder).replace(os.sep, "/")
                files.setdefault(key, []).append(rel)
    names = list(dict.fromkeys(names))
    return {"folder": folder,
            "with_file": [{"name": n, "files": sorted(files[n])} for n in names if n in files],
            "without_file": [n for n in names if n not in files]}


def plan(graph: Any, path: str, *, mapping_name: Optional[str] = None) -> Dict[str, Any]:
    """What importing the list would do to ``graph``, nothing written.

    :func:`read`'s answer plus ``new: [{name, sheet, row, fields}]``,
    ``same: [{name, node_id, sheet, row}]``, ``different: [{name, node_id, sheet,
    row, fields, diffs: [{field, graph, sheet, kind: fill|conflict}]}]``, the
    skipped rows grown by ``ambiguous`` (two documents of that name already in
    the graph), ``dosco`` (:func:`dosco_of`) and ``counts``."""
    got = read(path, mapping_name=mapping_name)
    docs = _documents(graph) if graph is not None else {}
    new, same, different = [], [], []
    for r in got["rows"]:
        there = docs.get(r["name"]) or []
        if len(there) > 1:
            got["skipped"].append({"sheet": r["sheet"], "row": r["row"], "name": r["name"],
                                   "reason": "ambiguous",
                                   "also": [n.node_id for n in there]})
            continue
        if not there:
            new.append(r)
            continue
        node = there[0]
        diffs = []
        for field in _ordered(r["fields"]):
            s = r["fields"].get(field, "")
            if not s:
                continue
            g = graph_value(node, field, graph)
            if _same(g, s):
                continue
            diffs.append({"field": field, "graph": g, "sheet": s,
                          "kind": "fill" if not g else "conflict"})
        entry = {"name": r["name"], "node_id": node.node_id, "sheet": r["sheet"], "row": r["row"]}
        if diffs:
            different.append({**entry, "fields": r["fields"], "diffs": diffs})
        else:
            same.append(entry)
    del got["rows"]
    got.update({"new": new, "same": same, "different": different,
                "dosco": dosco_of(path, [r["name"] for r in new]
                                  + [r["name"] for r in same] + [r["name"] for r in different])})
    got["counts"] = {
        "new": len(new), "same": len(same), "different": len(different),
        "fills": sum(1 for d in different for x in d["diffs"] if x["kind"] == "fill"),
        "conflicts": sum(1 for d in different for x in d["diffs"] if x["kind"] == "conflict"),
        "skipped": len(got["skipped"]),
        "excluded_columns": len(got["excluded"]),
        "unmapped_terms": sum(u["count"] for u in got.get("unmapped_terms") or [])}
    return got


def _set(node: Any, field: str, value: str, graph: Any = None) -> None:
    if field == "description":
        node.description = value
    elif field == "url":
        node.url = value
    elif field in DATA_FIELDS:
        node.data[field] = value
    else:
        _set_property(graph, node, field, value)


def _set_property(graph: Any, node: Any, quale: str, value: str) -> Any:
    """The document's property of ``quale`` says ``value`` — the one already
    there, or a new PropertyNode (name and property_type the quale) tied to
    the document by has_property. Nothing in the document's ``data``."""
    from ..nodes.property_node import PropertyNode
    prop = _property_of(graph, node, quale)
    if prop is not None:
        prop.value = value
        return prop
    prop = PropertyNode(str(uuid.uuid4()), quale, value=value, property_type=quale)
    graph.add_node(prop)
    graph.add_edge(str(uuid.uuid4()), node.node_id, prop.node_id, "has_property")
    return prop


def apply(graph: Any, path: str, *, mapping_name: Optional[str] = None,
          take_sheet: Iterable[Any] = (), act: bool = True,
          host: Optional[str] = None) -> Dict[str, Any]:
    """Import the list into ``graph``: the new documents are made, the empty
    fields of the documents already there are filled; where the graph says
    another thing the graph stays, unless ``take_sheet`` names that entry —
    ``(name, field)`` pairs, or ``"name:field"``, or a bare ``name`` for every
    conflicting field of that document. The plan is read again here, so what
    is written is what the plan of THIS graph says.

    → the plan, plus ``created: [{name, node_id}]``, ``filled: [{name, field}]``,
    ``taken: [{name, field, was}]``, ``kept: [{name, field}]`` (conflicts left to
    the graph), ``lang_written`` and ``dtc_id``.

    **The act.** When something was written and ``act`` is true, the import is
    recorded as ONE DTC process (``dtc_process``, ``dtc_kind`` transformation,
    technique «source list import») that names the file, the sheets, the
    mapping and the documents it touched (``parameters.touched``) — the same
    shape EMStudio gives to an act of the Python session (``host`` says who
    ran it). Nothing written, no act: a re-import that changes nothing leaves
    the graph as it was."""
    from ..nodes.document_node import DocumentNode
    wanted = set()
    for t in take_sheet or ():
        if isinstance(t, (list, tuple)) and len(t) == 2:
            wanted.add((str(t[0]), str(t[1])))
        elif isinstance(t, str) and ":" in t:
            a, b = t.rsplit(":", 1)
            wanted.add((a, b))
        elif isinstance(t, str):
            wanted.add((t, "*"))
    p = plan(graph, path, mapping_name=mapping_name)
    created, filled, taken, kept = [], [], [], []
    for r in p["new"]:
        f = r["fields"]
        node = DocumentNode(str(uuid.uuid4()), r["name"], description=f.get("description", ""),
                            url=f.get("url") or None, role=f.get("role"))
        graph.add_node(node)
        for field in _ordered(f):
            if field not in ("description", "url", "role") and f.get(field):
                _set(node, field, f[field], graph)
        created.append({"name": r["name"], "node_id": node.node_id})
    for d in p["different"]:
        node = graph.find_node_by_id(d["node_id"])
        if node is None:
            continue
        for x in d["diffs"]:
            if x["kind"] == "fill":
                _set(node, x["field"], x["sheet"], graph)
                filled.append({"name": d["name"], "field": x["field"]})
            elif (d["name"], x["field"]) in wanted or (d["name"], "*") in wanted:
                _set(node, x["field"], x["sheet"], graph)
                taken.append({"name": d["name"], "field": x["field"], "was": x["graph"]})
            else:
                kept.append({"name": d["name"], "field": x["field"]})
    lang = 0
    if created:
        from ..language import declare_source_language
        lang = declare_source_language(graph, [c["node_id"] for c in created], p.get("source_lang"))
    dtc_id = None
    touched = [c["node_id"] for c in created] + list(dict.fromkeys(
        d["node_id"] for d in p["different"]
        if any(x["name"] == d["name"] for x in filled + taken)))
    if act and touched:
        dtc_id = _act(graph, path, p, touched, created, filled, taken, host)
    p.update({"created": created, "filled": filled, "taken": taken, "kept": kept,
              "lang_written": lang, "dtc_id": dtc_id})
    return p


def _act(graph: Any, path: str, p: Dict[str, Any], touched: List[str], created: List[Any],
         filled: List[Any], taken: List[Any], host: Optional[str]) -> str:
    """The import as one DTC process naming the file (see :func:`apply`)."""
    from ..nodes.dtc_process_node import DTCProcessNode
    try:
        from .. import __version__ as version
    except Exception:                                  # noqa: BLE001
        version = None
    leaf = os.path.basename(str(path))
    node = DTCProcessNode(str(uuid.uuid4()), f"Import of the source list {leaf}",
                          description=f"{leaf}: {len(created)} new documents, "
                                      f"{len(filled)} fields filled, {len(taken)} taken from the sheet",
                          dtc_kind="transformation")
    node.data.update({
        "technique": "source list import",
        "software": [{"name": "s3dgraphy", "version": version}],
        "parameters": {"label": f"Import of the source list {leaf}", "file": leaf,
                       **({"host": host} if host else {}),
                       "mapping": p.get("mapping"), "sheets": [s["sheet"] for s in p.get("sheets") or []],
                       "created": len(created), "filled": len(filled), "taken": len(taken),
                       "touched": touched[:200]}})
    graph.add_node(node)
    return node.node_id


__all__ = ["MAPPING_TYPE", "FIELDS", "DATA_FIELDS", "NODE_FIELDS", "EXAMPLE_MARKS", "column_key", "role_of_sheet", "mappings",
           "read", "plan", "apply", "dosco_of", "graph_value"]
