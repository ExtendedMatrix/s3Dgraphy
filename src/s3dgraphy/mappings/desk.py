"""THE MAPPER IN TWO WINDOWS — what the editor of a mapping file and the
importer with a mapping ask the library (MICRO-PT83, E.D. 19 Dec 2026).

## Why

The «Mapping editor» did two jobs badly in one window that would not grow. E.D.
split it (sketch approved item by item, 19 Dec 2026): an EDITOR OF THE MAPPING
FILE, the desk where a mapping is discussed with a partner (Enzo Cocca for
pyArchInit, Valentina Vassallo for Derynia), and a small IMPORT WITH A MAPPING
window. Both draw what this module answers; neither keeps a list of types, of
relations or of statuses of its own.

## What is here (the grammar of the mapper, never a community's vocabulary)

* :func:`note_counts` — the counters «per il tavolo»: the notes not closed, by
  status (``certain`` · ``uncertain`` · ``to_validate`` · ``missing``).
* :func:`arrivals_and_connectors` — the two columns and the lines between them:
  every place a source field ARRIVES at (an EM node type, a quale, a CIDOC /
  HDT-O / DLN class, the graph itself), grouped by FAMILY, and one connector per
  field → arrival with the status of its entry and the transformations it
  carries (vocabulary, unit, date, division of a text).
* :func:`relation_band` — the band «Relazioni»: one row per kind of bond the
  SOURCE says (a voice of pyArchInit's ``rapporti``, a nesting or a reference of
  an XML, a relation between two values, a relation between two columns) → the
  edge or the property it becomes, with the status and notes of its entry.
* :func:`propose_from_fields` — «Nuovo da file d'esempio»: a mapping skeleton
  whose obvious connectors (a field named as a quale, an EM unit type, a
  description) are proposed by EQUAL NAME and marked ``to_validate``.
* :func:`coverage` and :func:`rank_mappings` — how much of a source a mapping
  covers (fields with a connector / all), the mapping that covers most.
* :func:`import_plan` — before importing: how many rows, how many graphs (one per
  site for a pyArchInit database) and their names, what stays out.
* :func:`preview` — a small graph from the first rows of an example, and its
  triples.

The relation voices of a column ``handled_by`` a subsystem are the subsystem's
own table (:data:`s3dgraphy.rapporti.EDGE_TYPE_TO_RAPPORTI_IT`); the mapping
may carry, per voice, its notes — ``voices`` (mapping grammar 1.7).
"""

from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from datetime import date
from functools import lru_cache
from importlib.resources import files
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .annotations import NOTE_STATUSES, notes_of, status_of

# ── the counters ─────────────────────────────────────────────────────────────


def note_counts(mapping: Dict[str, Any]) -> Dict[str, int]:
    """The notes of the whole mapping NOT CLOSED, by status — the counters at
    the head of the editor (a closed note is history, not an item for the
    table). pyArchInit 1.6.9: 9 · 44 · 15 · 31."""
    from .annotations import entries
    out = {s: 0 for s in NOTE_STATUSES}
    for _where, _col, entry in entries(mapping):
        for note in notes_of(entry):
            if note.get("closed"):
                continue
            s = note.get("status")
            if s in out:
                out[s] += 1
    return out


# ── the families of the arrivals ─────────────────────────────────────────────

#: The families the right column groups the arrivals by, in the order drawn.
FAMILIES = ("em_units", "em_time", "em", "cidoc", "hdto", "dln", "qualia", "graph")


def label_of(mapping: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """MICRO-PT94 · the label of a record as the editor shows it: ``{compose,
    from_template, template, columns, params}`` — the composition
    (``name_compose``, else ``node_name_template`` read as one), whether it
    came from the template, the columns it reads, the values asked at import.
    ``None`` for a package or a mapping whose label is the bare id."""
    from .authoring import is_package, source_settings
    from . import compose
    if is_package(mapping):
        return None
    settings = source_settings(mapping)
    spec = compose.name_compose_of(settings)
    if spec is None:
        return None
    return {"compose": spec,
            "from_template": not isinstance(settings.get("name_compose"), dict),
            "template": settings.get("node_name_template"),
            "columns": compose.columns_of(spec),
            "params": compose.params_of(spec),
            "errors": compose.check(spec)}


@lru_cache(maxsize=1)
def _section_of_type() -> Dict[str, str]:
    """EM node type (abbreviation or class) → the datamodel section it is in."""
    from .authoring import _load, _node_entries, _em_type_for
    dm = _load("s3Dgraphy_node_datamodel.json")
    out: Dict[str, str] = {}
    for section, body in dm.items():
        if not section.endswith("_nodes") or not isinstance(body, dict):
            continue
        for _path, key, entry in _node_entries(body):
            out.setdefault(_em_type_for(section, key, entry), section)
            out.setdefault(key, section)
            if entry.get("class"):
                out.setdefault(str(entry["class"]), section)
    return out


def family_of_type(em_type: str) -> str:
    """The family an EM node type is drawn in: the stratigraphic units, time
    (epochs, periods), HDT-O, or the rest of EM."""
    section = _section_of_type().get(str(em_type), "")
    if section == "stratigraphic_nodes":
        return "em_units"
    if section in ("temporal_nodes", "periodization_nodes"):
        return "em_time"
    if section == "hdto_nodes":
        return "hdto"
    return "em"


def family_of_class(compact: str) -> str:
    """A class reached directly (no EM type): its ontology's family."""
    prefix = str(compact).split(":", 1)[0].lower() if ":" in str(compact) else ""
    if prefix == "hdto":
        return "hdto"
    if prefix == "dln":
        return "dln"
    return "cidoc"


def _quale_label(qid: str, lang: str = "en") -> str:
    tr = _translations().get("qualia", {}).get(qid, {}).get("label", {})
    return str(tr.get(lang) or tr.get("en") or qid)


@lru_cache(maxsize=1)
def _translations() -> Dict[str, Any]:
    return json.loads((files("s3dgraphy") / "JSON_config" / "datamodel_translations.json")
                      .read_text(encoding="utf-8"))


# ── arrivals and connectors ──────────────────────────────────────────────────

def _blocks(mapping: Dict[str, Any]) -> List[Tuple[Optional[str], List[Any], Dict[str, Any]]]:
    """``(record key, path to the block, column_mappings)`` — one for a flat
    mapping, one per record of a package."""
    from .authoring import is_package
    if is_package(mapping):
        return [(str(r.get("key")), ["records", i, "column_mappings"], r.get("column_mappings") or {})
                for i, r in enumerate(mapping.get("records") or []) if isinstance(r, dict)]
    return [(None, ["column_mappings"], mapping.get("column_mappings") or {})]


def transforms_of(column: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The transformations a column applies to its value on the way, as the
    grammar already says them: a VOCABULARY (``value_terms``), a UNIT
    (``unit`` / ``unit_column`` / ``measures``), a DATE (``act_date_column`` /
    ``act_year_column``: the act's date read beside), a DIVISION of a text
    (``separator``)."""
    out: List[Dict[str, Any]] = []
    vt = column.get("value_terms")
    if isinstance(vt, dict):
        out.append({"kind": "vocabulary", "key": "value_terms",
                    "value": str(vt.get("vocabulary") or ""),
                    "version": vt.get("version"), "terms": len(vt.get("terms") or {})})
    if column.get("unit") or column.get("unit_column") or isinstance(column.get("measures"), dict):
        out.append({"kind": "unit", "key": "unit" if column.get("unit") else
                    "unit_column" if column.get("unit_column") else "measures",
                    "value": str(column.get("unit") or column.get("unit_column") or "measures")})
    for key in ("act_date_column", "act_year_column"):
        if column.get(key):
            out.append({"kind": "date", "key": key, "value": str(column[key])})
    if column.get("separator"):
        out.append({"kind": "division", "key": "separator", "value": str(column["separator"])})
    return out


def _arrivals_of_column(name: str, column: Dict[str, Any],
                        lang: str) -> List[Dict[str, Any]]:
    """Where one column arrives: ``[{key, label, family, glyph, detail}]``."""
    from .authoring import resolve_class_term
    from .contract import known_property_names
    out: List[Dict[str, Any]] = []
    node_type = column.get("node_type")
    prop = column.get("property_name")
    if prop and (node_type in (None, "PropertyNode") or not column.get("is_linked_entity")):
        qid = known_property_names().get(str(prop).lower())
        if qid:
            out.append({"key": f"quale:{qid}", "label": qid, "family": "qualia",
                        "glyph": "PropertyNode", "detail": _quale_label(qid, lang),
                        "column": {"node_type": "PropertyNode", "property_name": qid}})
        else:
            out.append({"key": f"property:{prop}", "label": str(prop), "family": "qualia",
                        "glyph": "PropertyNode", "detail": "not a quale of EM",
                        "column": {"node_type": "PropertyNode", "property_name": str(prop)}})
        if node_type in (None, "PropertyNode"):
            return out
    if node_type and node_type != "PropertyNode":
        detail = ("name" if column.get("is_id") else
                  "description" if column.get("is_description") else
                  str(column.get("place_level") or column.get("act_kind") or ""))
        out.append({"key": f"node:{node_type}", "label": str(node_type),
                    "family": family_of_type(str(node_type)),
                    "glyph": str(node_type), "detail": detail,
                    "column": {"node_type": str(node_type)}})
    elif column.get("cidoc"):
        term = str(column["cidoc"])
        hit = resolve_class_term(term) or {}
        em = hit.get("em_type") if isinstance(hit, dict) else None
        compact = str(hit.get("compact") or term) if isinstance(hit, dict) else term
        fam = family_of_type(em) if em and family_of_type(em) != "em" else family_of_class(compact)
        detail = ("name" if column.get("is_id") else str(column.get("link_cidoc") or ""))
        out.append({"key": f"class:{compact}", "label": compact, "family": fam,
                    "glyph": em, "detail": detail,
                    "column": {"cidoc": compact, "is_linked_entity": True}})
    elif column.get("is_description") and column.get("target_id_column"):
        out.append({"key": "role:description", "label": "description", "family": "graph",
                    "glyph": None, "detail": str(column["target_id_column"])})
    if column.get("is_relation"):
        handler = column.get("handled_by")
        out.append({"key": f"edges:{handler or name}", "label": str(handler or "relation"),
                    "family": "graph", "glyph": None, "detail": "relations"})
    elif column.get("is_filter") and not node_type:
        out.append({"key": "graph:filter", "label": "filter", "family": "graph",
                    "glyph": None, "detail": "graph name" if column.get("filter_required") else "filter"})
    elif column.get("is_passthrough"):
        out.append({"key": "graph:identity", "label": "identity", "family": "graph",
                    "glyph": None, "detail": "stable id"})
    elif column.get("is_key") and not out:
        out.append({"key": "graph:key", "label": "key", "family": "graph",
                    "glyph": None, "detail": "record key"})
    return out


def arrivals_and_connectors(mapping: Dict[str, Any], lang: str = "en") -> Dict[str, Any]:
    """The two columns of the editor and the lines between them.

    ``arrivals``: ``[{key, label, family, glyph, detail, used, column}]`` in
    family order (``glyph`` = the EM node type whose glyph draws it, or None;
    ``column`` = the keys a column dragged onto it is written with, None for an
    arrival that is a role of the graph and is not drawn by hand).
    ``connectors``: ``[{id, column, record, source_path, arrival, status,
    transforms, path}]`` — ``path`` is the JSON path of the entry (an editor
    writes its notes there); ``status`` the entry's (its latest open note).
    ``missing``: the excluded columns whose status is ``missing`` (a red dot on
    the field), as ``[{column, record, path}]``."""
    arrivals: Dict[str, Dict[str, Any]] = {}
    connectors: List[Dict[str, Any]] = []
    for record, base, block in _blocks(mapping):
        for name, column in block.items():
            if str(name).startswith("_") or not isinstance(column, dict):
                continue
            status = status_of(column)
            for arr in _arrivals_of_column(name, column, lang):
                a = arrivals.setdefault(arr["key"], {**arr, "used": 0})
                a["used"] += 1
                connectors.append({
                    "id": f"{record + '.' if record else ''}{name}→{arr['key']}",
                    "column": name, "record": record,
                    "source_path": column.get("source_path") or name,
                    "arrival": arr["key"], "status": status,
                    "transforms": transforms_of(column),
                    "path": [*base, name]})
            # MICRO-PT85 · grammar 1.8: the other arrivals of the column (also)
            items = column.get("also") if isinstance(column.get("also"), list) else []
            for i, item in enumerate(items):
                if not isinstance(item, dict):
                    continue
                for arr in _arrivals_of_column(name, item, lang):
                    a = arrivals.setdefault(arr["key"], {**arr, "used": 0})
                    a["used"] += 1
                    connectors.append({
                        "id": f"{record + '.' if record else ''}{name}+{i + 1}→{arr['key']}",
                        "column": name, "record": record,
                        "source_path": column.get("source_path") or name,
                        "arrival": arr["key"], "status": status_of(item),
                        "transforms": transforms_of(item),
                        "path": [*base, name, "also", i], "also": i})
            # the epochs a column's period/phase lead to are in epoch_mappings
    for i, item in enumerate(mapping.get("epoch_mappings") or []):
        if not isinstance(item, dict):
            continue
        key = "node:EpochNode"
        a = arrivals.setdefault(key, {"key": key, "label": "EpochNode", "family": "em_time",
                                      "glyph": "EpochNode", "detail": str(item.get("edge_type") or ""),
                                      "used": 0, "column": None})
        for col_key in ("period_column", "phase_column"):
            col = item.get(col_key)
            if col:
                a["used"] += 1
                connectors.append({"id": f"{col}→{key}#{i}", "column": str(col), "record": None,
                                   "source_path": str(col), "arrival": key,
                                   "status": status_of(item), "transforms": [],
                                   "path": ["epoch_mappings", i],
                                   "edge": item.get("edge_type")})
    for record, base, block in _blocks(mapping):
        for name, column in block.items():
            if not isinstance(column, dict):
                continue
            for key in ("act_date_column", "act_year_column"):
                if column.get(key):
                    arr = "node:ActivityNodeGroup"
                    a = arrivals.setdefault(arr, {"key": arr, "label": "ActivityNodeGroup",
                                                  "family": family_of_type("ActivityNodeGroup"),
                                                  "glyph": "ActivityNodeGroup", "detail": "act_start",
                                                  "used": 0, "column": None})
                    a["used"] += 1
                    connectors.append({"id": f"{column[key]}→{arr}", "column": str(column[key]),
                                       "record": record, "source_path": str(column[key]),
                                       "arrival": arr, "status": status_of(column),
                                       "transforms": [{"kind": "date", "key": key, "value": str(column[key])}],
                                       "path": [*base, name]})
    missing = []
    for name, col in (mapping.get("excluded_columns") or {}).items():
        if isinstance(col, dict) and not str(name).startswith("_"):
            missing.append({"column": name, "status": status_of(col),
                            "path": ["excluded_columns", name]})
    order = {f: i for i, f in enumerate(FAMILIES)}
    return {"arrivals": sorted(arrivals.values(), key=lambda a: (order.get(a["family"], 99), a["label"])),
            "connectors": connectors, "excluded": missing,
            "families": list(FAMILIES)}


# ── the band «Relazioni» ─────────────────────────────────────────────────────

def _handler_voices(handler: str) -> List[Tuple[str, str]]:
    """``[(voice as the source writes it, edge type)]`` of a relation
    subsystem — the subsystem's own table, never a copy."""
    if handler == "s3dgraphy.rapporti":
        from ..rapporti import EDGE_TYPE_TO_RAPPORTI_IT
        out: List[Tuple[str, str]] = []
        for edge, voice in EDGE_TYPE_TO_RAPPORTI_IT.items():
            # the table also carries the older spellings of a bond
            # (is_bonded_to …): the voice once, with its canonical edge
            if all(v != voice for v, _e in out):
                out.append((voice, edge))
        return out
    return []


def handler_edge_of(handler: str, voice: str) -> Optional[str]:
    """The edge a voice of a relation subsystem becomes (any spelling the
    subsystem reads: «Copre», «copre», «Covers»), or None."""
    if handler == "s3dgraphy.rapporti":
        from ..rapporti import RAPPORTI_TO_EDGE_TYPE
        return RAPPORTI_TO_EDGE_TYPE.get(str(voice).strip().lower())
    return None


def _voice_entry(voices: Dict[str, Any], voice: str) -> Tuple[Optional[str], Dict[str, Any]]:
    for key, entry in (voices or {}).items():
        if str(key).strip().lower() == voice.lower() and isinstance(entry, dict):
            return str(key), entry
    return None, {}


def matrix_arc(edge: Optional[str]) -> Optional[Dict[str, Any]]:
    """MICRO-PT85 (E.D., 19 Dec 2026, decision 5) · the arc of the MATRIX an
    edge gives, as the connections datamodel says it (``implies``):

    * ``{"edge": "is_after", "reading": "after"}`` — the unit that says the
      relation is AFTER the other («Copre»: overlies → is_after, «è dopo»);
    * ``{"edge": "is_after", "reading": "before"}`` — the other is after it
      («Coperto da»: the arc runs from the other unit);
    * ``{"edge": "has_same_time", "reading": "same"}`` — contemporary
      («Uguale a», «Si lega a»);
    * ``None`` — the edge orders nothing in the Matrix.

    ``is_after`` / ``is_before`` are the Matrix's own arcs."""
    if not edge:
        return None
    from ..edges.connections_loader import get_connections_datamodel
    dm = get_connections_datamodel()
    if edge in ("is_after", "is_before"):
        return {"edge": "is_after", "reading": "after" if edge == "is_after" else "before"}
    direction = dm.temporal_direction(edge)
    if direction is not None:
        return {"edge": "is_after", "reading": "after" if direction else "before"}
    if edge in dm.same_time_edges():
        return {"edge": "has_same_time", "reading": "same"}
    return None


def relation_band(mapping: Dict[str, Any]) -> List[Dict[str, Any]]:
    """One row per kind of bond the source says, and what it becomes:

    ``{kind, source, target, target_kind, status, notes, path, column?, record?}``

    * ``voice`` — a voice of a column ``handled_by`` a subsystem (pyArchInit's
      ``rapporti`` «Copre», «Taglia», «Uguale a»…) → its edge type; ``path`` is
      where its notes live (``…column…/voices/<voice>``, made on first note);
    * ``relation`` — ``relations[i]``: a column names another record → edge;
    * ``value_relation`` — ``value_relations[i]``: «A» → edge → «B»;
    * ``record_link`` — ``record_links[i]``: a record nested in (``by: tree``)
      or referring to (``by: key``) another → its CIDOC property or edge.

    MICRO-PT85 · every row also says the arc of the Matrix that its edge gives
    (``matrix``, :func:`matrix_arc`; None when it gives none): the band shows
    on one line the relation read in the sheet and the arc that is born of it.
    """
    rows: List[Dict[str, Any]] = []
    for record, base, block in _blocks(mapping):
        for name, column in block.items():
            if not isinstance(column, dict) or not column.get("is_relation"):
                continue
            handler = column.get("handled_by")
            voices = column.get("voices") if isinstance(column.get("voices"), dict) else {}
            listed = _handler_voices(str(handler)) if handler else []
            for voice, edge in listed:
                key, entry = _voice_entry(voices, voice)
                rows.append({"kind": "voice", "source": voice, "column": name, "record": record,
                             "target": str(entry.get("edge_type") or edge), "target_kind": "edge",
                             "status": status_of(entry), "notes": notes_of(entry),
                             "path": [*base, name, "voices", key or voice]})
            for key, entry in voices.items():
                if any(v.lower() == str(key).strip().lower() for v, _e in listed):
                    continue
                if not isinstance(entry, dict) or str(key).startswith("_"):
                    continue
                rows.append({"kind": "voice", "source": str(key), "column": name, "record": record,
                             "target": str(entry.get("edge_type") or "?"), "target_kind": "edge",
                             "status": status_of(entry), "notes": notes_of(entry),
                             "path": [*base, name, "voices", key]})
    from .authoring import is_package
    lists: List[Tuple[List[Any], Dict[str, Any]]] = [([], mapping)]
    if is_package(mapping):
        lists += [(["records", i], r) for i, r in enumerate(mapping.get("records") or [])
                  if isinstance(r, dict)]
    for base, holder in lists:
        record = holder.get("key") if base else None
        for i, item in enumerate(holder.get("relations") or []):
            if isinstance(item, dict):
                rows.append({"kind": "relation", "record": record,
                             "source": f"{item.get('source_column', '?')} → {item.get('target_column', '?')}",
                             "target": str(item.get("edge_type") or item.get("cidoc") or "?"),
                             "target_kind": "edge", "status": status_of(item),
                             "notes": notes_of(item), "path": [*base, "relations", i]})
        for i, item in enumerate(holder.get("value_relations") or []):
            if isinstance(item, dict):
                rows.append({"kind": "value_relation", "record": record,
                             "source": f"«{item.get('source', '?')}» → «{item.get('target', '?')}»",
                             "target": str(item.get("edge_type") or item.get("cidoc") or "?"),
                             "target_kind": "edge", "status": status_of(item),
                             "notes": notes_of(item), "path": [*base, "value_relations", i]})
    for i, item in enumerate(mapping.get("record_links") or []):
        if isinstance(item, dict):
            how = "in" if item.get("by") == "tree" else "→"
            rows.append({"kind": "record_link", "record": None,
                         "source": f"<{item.get('source', '?')}> {how} <{item.get('target', '?')}>",
                         "by": item.get("by"),
                         "target": str(item.get("cidoc") or item.get("edge_type") or "?"),
                         "target_kind": "cidoc" if item.get("cidoc") else "edge",
                         "status": status_of(item), "notes": notes_of(item),
                         "path": ["record_links", i]})
    for row in rows:
        edge = row.get("target") if row.get("target_kind") == "edge" else None
        if edge is None and row.get("target_kind") == "cidoc":
            from .authoring import cidoc_index
            props = cidoc_index()["properties"].get(str(row.get("target"))) or []
            edge = props[0]["edge_type"] if props else None
        row["matrix"] = matrix_arc(edge)
    return rows


def check_voices(mapping: Dict[str, Any]) -> List[str]:
    """The contract of ``voices`` (grammar 1.7): on a column ``handled_by`` a
    subsystem, an object ``{voice: {edge_type?, notes?}}``; a voice the
    subsystem reads must not be given ANOTHER edge (the subsystem decides, the
    file only discusses it)."""
    from .contract import known_edges
    errors: List[str] = []
    for record, _base, block in _blocks(mapping):
        for name, column in block.items():
            if not isinstance(column, dict) or "voices" not in column:
                continue
            where = f"{record + '.' if record else ''}{name}"
            voices = column["voices"]
            if not isinstance(voices, dict):
                errors.append(f"{where}: voices is an object {{voice: {{edge_type?, notes?}}}}")
                continue
            handler = column.get("handled_by")
            if not column.get("is_relation") or not handler:
                errors.append(f"{where}: voices belong to an is_relation column handled_by a subsystem")
            for voice, entry in voices.items():
                if str(voice).startswith("_"):
                    continue
                if not isinstance(entry, dict):
                    errors.append(f"{where}.voices[{voice!r}]: an object {{edge_type?, notes?}}")
                    continue
                edge = entry.get("edge_type")
                said = handler_edge_of(str(handler), str(voice)) if handler else None
                if edge and edge not in known_edges():
                    errors.append(f"{where}.voices[{voice!r}]: edge_type {edge!r} is not an edge of EM")
                elif edge and said and edge != said:
                    errors.append(f"{where}.voices[{voice!r}]: {handler} reads it as {said!r}, "
                                  f"not {edge!r} — the subsystem decides the edge, the file "
                                  f"discusses it in its notes")
    return errors


# ── «Nuovo da file d'esempio»: the obvious connectors, by equal name ─────────

def _norm(text: Any) -> str:
    s = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", s)


@lru_cache(maxsize=1)
def _quale_names() -> Dict[str, str]:
    """normalised name (id, English name, every translated label) → quale id."""
    from .contract import known_property_names
    out: Dict[str, str] = {}
    for name, qid in known_property_names().items():
        out.setdefault(_norm(name), qid)
    for qid, tr in (_translations().get("qualia") or {}).items():
        for lang, label in (tr.get("label") or {}).items():
            if not lang.startswith("validated") and isinstance(label, str):
                out.setdefault(_norm(label), qid)
    return out


@lru_cache(maxsize=1)
def _unit_types() -> Dict[str, str]:
    """normalised abbreviation / class of a STRATIGRAPHIC type → the type a
    mapping writes (``US``, ``USM``…)."""
    out: Dict[str, str] = {}
    for em_type, section in _section_of_type().items():
        if section == "stratigraphic_nodes":
            out.setdefault(_norm(em_type), em_type)
    return {k: v for k, v in out.items() if k}


#: the words a field of description is named with, normalised (the languages
#: of the sources the mapper has met: Italian, English)
_DESCRIPTION_WORDS = frozenset({"description", "descrizione", "dstratigrafica", "desc"})


def propose_from_fields(fields: Iterable[Dict[str, Any]], *, fmt: str, source: str = "",
                        table: Optional[str] = None, record_path: Optional[str] = None,
                        author: str = "", today: Optional[str] = None) -> Dict[str, Any]:
    """A mapping skeleton from the fields of an example, its OBVIOUS connectors
    proposed by EQUAL NAME, each with a ``to_validate`` note:

    * a field named as a stratigraphic type (``us``, ``usm``) → that type, the
      record's id (the first one only);
    * a field named as a description (``descrizione``, ``description``) → the
      record's description;
    * a field named as a quale, in any language of the datamodel's
      translations (``colore`` → ``color``) → a PropertyNode of that quale.

    Every other field is left out of ``column_mappings`` (nothing invented): the
    editor shows it as a field with no connector."""
    when = today or date.today().isoformat()
    who = author or "EMStudio (equal-name proposal)"
    cols: Dict[str, Any] = {}
    id_col: Optional[str] = None
    names = [f for f in fields if isinstance(f, dict) and f.get("name")]

    def note(text: str) -> Dict[str, Any]:
        return {"text": text, "status": "to_validate", "author": who, "date": when, "transient": True}

    for f in names:
        n = _norm(f["name"].split("/")[-1])
        if n in _unit_types() and id_col is None:
            id_col = f["name"]
            col = {"node_type": _unit_types()[n], "is_id": True}
            if f.get("source_path"):
                col = {"source_path": f["source_path"], **col}
            col["notes"] = [note(f"Proposed by equal name: «{f['name']}» names the unit type "
                                 f"{_unit_types()[n]}; the field is the record's id.")]
            cols[f["name"]] = col
    for f in names:
        if f["name"] in cols or "@" in f["name"].split("/")[-1]:
            continue          # an attribute of an XML element is not a field of the record
        n = _norm(f["name"].split("/")[-1])
        col: Optional[Dict[str, Any]] = None
        if n in _DESCRIPTION_WORDS and id_col:
            col = {"is_description": True, "target_id_column": id_col,
                   "notes": [note(f"Proposed by equal name: «{f['name']}» is the description "
                                  f"of the record ({id_col}).")]}
        elif n in _quale_names() or (n.endswith("s") and n[:-1] in _quale_names()):
            qid = _quale_names().get(n) or _quale_names()[n[:-1]]
            col = {"node_type": "PropertyNode", "property_name": qid,
                   "notes": [note(f"Proposed by equal name: «{f['name']}» = the quale {qid} "
                                  f"({_quale_label(qid)}).")]}
        if col is not None:
            if f.get("source_path"):
                col = {"source_path": f["source_path"], **col}
            cols[f["name"]] = col
    settings: Dict[str, Any] = {"format_type": fmt}
    if table:
        settings["table_name"] = table
    if record_path:
        settings["record_path"] = record_path
    base = re.sub(r"[^A-Za-z0-9]+", "_", (source.rsplit("/", 1)[-1].rsplit(".", 1)[0] or "new")).strip("_")
    return {"name": f"{base or 'new'}_mapping", "version": "0.1.0",
            "description": f"Mapping drafted from the example {source.rsplit('/', 1)[-1] or ''} "
                           f"(MICRO-PT83: connectors proposed by equal name, to validate).",
            "source_settings": settings, "column_mappings": cols,
            "notes": [{"text": "Drafted from an example: every connector proposed by equal name "
                               "is to validate; the fields with no connector are still open.",
                       "status": "to_validate", "author": who, "date": when, "transient": True}]}


# ── coverage, the mapping that covers most, the plan of an import ────────────

def _source_table(mapping: Dict[str, Any]) -> Optional[str]:
    from .authoring import source_settings
    s = source_settings(mapping)
    return s.get("table_name") or s.get("sheet_name") or None


def coverage(mapping: Dict[str, Any], fields: Iterable[str]) -> Dict[str, Any]:
    """How much of a source's fields a mapping covers: ``{covered, excluded,
    out, total, ratio}`` — a field is COVERED when the mapping maps it (or
    reads it beside: an epoch's period, an act's date), EXCLUDED when it says it
    does not travel, OUT when it says nothing of it."""
    from .annotations import excluded_columns, mapped_columns
    names = [str(f) for f in fields]
    mapped = set(mapped_columns(mapping))
    for _record, _base, block in _blocks(mapping):
        for col in block.values():
            if isinstance(col, dict) and col.get("source_path"):
                mapped.add(str(col["source_path"]))
    excl = set(excluded_columns(mapping))
    covered = [n for n in names if n in mapped]
    excluded = [n for n in names if n not in mapped and n in excl]
    out = [n for n in names if n not in mapped and n not in excl]
    total = len(names)
    return {"covered": covered, "excluded": excluded, "out": out, "total": total,
            "ratio": (len(covered) / total) if total else 0.0}


def _header_row_for(source: str, mapping: Optional[Dict[str, Any]], sheet: Optional[str]) -> int:
    """The header row (1-based) of a sheet for a mapping: the one the mapping
    declares, else the one ``choose_header_row`` recognises by its columns —
    the rule of the importer and of ``recognise_mapping``. 1 when the sheet
    cannot be read."""
    from ..importer.sheet_header import check_header_row, choose_header_row, read_top_rows
    from .authoring import source_settings
    if mapping:
        declared = source_settings(mapping).get("header_row")
        if declared is not None:
            return check_header_row(declared)
    expected = [n for n, c in ((mapping or {}).get("column_mappings") or {}).items()
                if not (isinstance(c, dict) and (c.get("source_column") or "compose" in c))]
    if not expected:
        return 1
    try:
        return choose_header_row(read_top_rows(source, sheet), expected)["header_row"]
    except Exception:                              # noqa: BLE001 — the sheet the mapping names is not there
        return 1


def _fields_for(source: str, mapping: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The fields of a source as the import WITH THIS MAPPING will read them: a
    sheet with its name compared as the importer does and its header on the row
    the importer reads (MICRO-COL6: the EM source list may have a title above
    it) — ``header_row`` in the answer."""
    from .authoring import source_fields, source_settings, sniff_format
    fmt = sniff_format(source)
    table = _source_table(mapping) if mapping else None
    if fmt == "xlsx":
        from ..importer.mapped_xlsx_importer import resolve_sheet_name
        if table:
            table = resolve_sheet_name(source, table)
        row = _header_row_for(source, mapping, table)
        return {**source_fields(source, format_type=fmt, table=table, header_row=row),
                "header_row": row}
    record_path = source_settings(mapping).get("record_path") if mapping else None
    try:
        return source_fields(source, format_type=fmt, table=table, record_path=record_path)
    except Exception:                              # noqa: BLE001 — a table the mapping names may not be there
        return source_fields(source, format_type=fmt)


def rank_mappings(source: str, candidates: Iterable[Tuple[str, Dict[str, Any]]]) -> List[Dict[str, Any]]:
    """The candidate mappings ``(label, mapping)`` of the source's format, best
    first by the share of fields they cover: ``[{label, name, version, ratio,
    covered, total, table, header_row?}]`` (``header_row`` for a sheet). A mapping of another format is not a candidate."""
    from .authoring import format_of, sniff_format
    fmt = sniff_format(source)
    out: List[Dict[str, Any]] = []
    for label, mapping in candidates:
        if not isinstance(mapping, dict) or format_of(mapping) != fmt:
            continue
        try:
            got = _fields_for(source, mapping)
        except Exception:                          # noqa: BLE001 — unreadable with this one
            continue
        cov = coverage(mapping, [f["name"] for f in got.get("fields") or []])
        out.append({"label": label, "name": mapping.get("name"), "version": mapping.get("version"),
                    "ratio": cov["ratio"], "covered": len(cov["covered"]), "total": cov["total"],
                    "table": got.get("table"),
                    **({"header_row": got["header_row"]} if "header_row" in got else {})})
    out.sort(key=lambda r: (-r["ratio"], -r["covered"]))
    return out


def import_plan(mapping: Dict[str, Any], source: str) -> Dict[str, Any]:
    """What an import with this mapping will do, said BEFORE it runs:
    ``{format, table, rows, graphs: [{name, id, rows}], per_site, coverage,
    header_row}`` — ``header_row`` the row of a sheet the columns are counted on
    (the one the import reads), None for another format.
    A pyArchInit database with more than one ``sito`` makes one graph per site
    (MICRO-PT79), named by the site, its id the site's slug (MICRO-PT81)."""
    from .authoring import format_of, normalize_mapping, is_package
    from ..hdto import site_graph_id
    fmt = format_of(mapping)
    got = _fields_for(source, mapping)
    names = [f["name"] for f in got.get("fields") or []]
    cov = coverage(mapping, names)
    table = got.get("table") or _source_table(mapping)
    graphs: List[Dict[str, Any]] = []
    rows = None
    norm = normalize_mapping(mapping) if not is_package(mapping) else mapping
    if fmt == "sqlite" and table and re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", str(table)):
        try:
            con = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
            try:
                rows = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                if "sito" in (norm.get("column_mappings") or {}) and "sito" in names:
                    for site, n in con.execute(
                            f'SELECT sito, COUNT(*) FROM "{table}" WHERE sito IS NOT NULL '
                            f'AND TRIM(sito) <> \'\' GROUP BY sito ORDER BY MIN(rowid)'):
                        graphs.append({"name": str(site).strip(), "id": site_graph_id(str(site).strip()),
                                       "rows": n})
            finally:
                con.close()
        except sqlite3.Error:
            pass
    per_site = len(graphs) > 1
    if not per_site:
        graphs = [{"name": None, "id": None, "rows": rows}]
    # MICRO-PT94 · what the label asks at import (the site's code) and how it
    # reads on the first rows of the source, the code still empty
    label = label_of(mapping)
    asks = list(label["params"]) if label else []
    sample = None
    if label and not label["errors"]:
        from . import compose
        sample = compose.preview(label["compose"], compose.rows_of_fields(got.get("fields") or []))
    return {"format": fmt, "table": table, "rows": rows, "graphs": graphs,
            "per_site": per_site, "coverage": cov, "header_row": got.get("header_row"), "asks": asks, "label_sample": sample}


# ── the preview: a small graph from the first rows ───────────────────────────

def preview(mapping: Dict[str, Any], source: str, *, rows: int = 3,
            triples: bool = False, max_nodes: int = 30) -> Dict[str, Any]:
    """The first ``rows`` records of the example, as the mapping makes them:
    ``{nodes: [{id, name, type}], edges: [{source, target, type}], records,
    ttl?}`` — the record nodes in the order they were made and what hangs from
    them (one step). A pyArchInit database is read for its first site only."""
    from .authoring import apply_mapping, format_of, is_package, normalize_mapping, _pyarchinit_sites
    fmt = format_of(mapping)
    kwargs: Dict[str, Any] = {}
    if fmt == "sqlite" and not is_package(mapping):
        sites = _pyarchinit_sites(normalize_mapping(mapping), source, None)
        if sites:
            kwargs["_site"] = sites[0]
    out = apply_mapping(mapping, source, mode="bake", **kwargs)
    if not out.get("ok"):
        return {"ok": False, "errors": out.get("errors") or [], "nodes": [], "edges": []}
    g = out["graph"]
    id_types = set()
    for _record, _base, block in _blocks(mapping):
        for col in block.values():
            if isinstance(col, dict) and col.get("is_id"):
                id_types.add(str(col.get("node_type") or ""))
    nodes = list(g.nodes)
    by_id = {n.node_id: n for n in nodes}
    from ..nodes.stratigraphic_node import StratigraphicNode
    records = [n for n in nodes if (n.node_type in id_types) or
               (not id_types and isinstance(n, StratigraphicNode))]
    if not records:
        records = [n for n in nodes if isinstance(n, StratigraphicNode)] or nodes
    keep = [n.node_id for n in records[:rows]]
    chosen = set(keep)
    edges = []
    for e in g.edges:
        if e.edge_source in chosen or e.edge_target in chosen:
            for end in (e.edge_source, e.edge_target):
                if end not in chosen and len(chosen) < max_nodes and end in by_id:
                    chosen.add(end)
    for e in g.edges:
        if e.edge_source in chosen and e.edge_target in chosen:
            edges.append({"source": e.edge_source, "target": e.edge_target, "type": e.edge_type})
    answer: Dict[str, Any] = {
        "ok": True, "records": keep, "site": kwargs.get("_site"),
        "nodes": [{"id": by_id[i].node_id, "name": by_id[i].name, "type": by_id[i].node_type}
                  for i in chosen if i in by_id],
        "edges": edges}
    if triples:
        from ..graph import Graph
        from ..api import project_ttl
        sub = Graph(graph_id="mapping_preview")
        for i in chosen:
            if i in by_id:
                sub.add_node(by_id[i])
        for e in g.edges:
            if e.edge_source in chosen and e.edge_target in chosen:
                try:
                    sub.add_edge(e.edge_id, e.edge_source, e.edge_target, e.edge_type,
                                 keep_unknown=True)
                except Exception:                  # noqa: BLE001 — an edge the sub-graph refuses
                    pass
        answer["ttl"] = project_ttl(sub)
    return answer
