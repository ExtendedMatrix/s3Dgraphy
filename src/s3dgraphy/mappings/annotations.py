"""THE MAPPING IS NOT MUTE — notes, excluded columns, what the library can do.

## Why (E.D., 18 Dec 2026, MICRO-PT68)

«Il mapper è la scrivania di lavoro del mapping»: E.D. refines and validates a
mapping in EMStudio's mapper, alone or with a partner. A mapping file used to
say only what travels; what is still open — a column whose destination is
uncertain, a class waiting for its glyph, a question for the partner — lived in
reports nobody opens beside the file. Now the file carries it.

## The grammar (mapping schema 1.1, additions only)

* ``notes`` — a list of NOTES, at file level and on any entry: a column of
  ``column_mappings`` (or of a record of a package), an item of ``relations`` /
  ``epoch_mappings`` / ``record_links``, a column of ``excluded_columns``. A note
  is ``{text, status, author?, orcid?, date?, transient?, closed?, about?,
  request?}``:

  - ``status`` — the state of the entry: ``certain`` · ``uncertain`` ·
    ``to_validate`` · ``missing`` (:data:`NOTE_STATUSES`);
  - ``author`` (a name) and ``orcid`` (an ORCID iD) — who wrote it;
  - ``date`` — ISO ``YYYY-MM-DD``;
  - ``transient`` — the note closes when the entry is decided; ``closed`` is the
    ISO date it was closed (a closed note is history, not an open item);
  - ``about`` — the key of the entry the note speaks of (``property_name``,
    ``cidoc``, ``link_cidoc``…), absent = the entry as a whole;
  - ``request`` — what the note asks of the language: ``glyph`` (a glyph of its
    own for a class that has only its family's), ``class`` (a class em.json
    lacks), ``property`` (a property or a quale em.json lacks)
    (:data:`NOTE_REQUESTS`).

* ``excluded_columns`` — ``{column: {display_name?, hypothesis?, notes}}``: the
  columns of the source that DO NOT travel, said on purpose. An importer warns
  when one holds values (they stay in the database they came from); an editor
  shows them as what is missing. ``hypothesis`` is free: the destination being
  considered, written as a column would be (``{"node_type": …,
  "property_name": …}``) or as text.

Importers ignore notes. The contract (:mod:`.contract`) checks their shape.

## What s3Dgraphy can do with a mapping

:func:`capabilities` answers, for every CIDOC class and property a mapping
uses (named in ``cidoc`` / ``link_cidoc`` / ``cidoc_property``, or reached
through an EM node type or a quale): is it in s3Dgraphy's registry (and so
operable in EMStudio, MICRO-PT65), which EM type implements it, and whether it
is drawn with a glyph of its own or only with its family's. :func:`open_items`
lists what is still open: notes not closed and not certain, excluded columns,
source columns nobody mapped.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from importlib.resources import files
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

#: The state of a mapping entry, as a note says it. Keys, not labels: the
#: labels are the editor's (it: certa · incerta · da validare · mancante).
NOTE_STATUSES: Tuple[str, ...] = ("certain", "uncertain", "to_validate", "missing")

#: What a note may ask of the language (em.json, the visual rules).
NOTE_REQUESTS: Tuple[str, ...] = ("glyph", "class", "property")

#: The keys a note may carry; anything else is a typo the contract reports.
NOTE_KEYS: Tuple[str, ...] = ("text", "status", "author", "orcid", "date",
                              "transient", "closed", "about", "request")

_ORCID = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

#: The lists of a one-record mapping whose items may carry notes.
_ITEM_LISTS = ("relations", "epoch_mappings", "value_relations")


# ── where the notes are ──────────────────────────────────────────────────────

def entries(mapping: Dict[str, Any]) -> Iterator[Tuple[str, Optional[str], Dict[str, Any]]]:
    """Every entry of a mapping that may carry notes, as ``(where, column,
    entry)``: ``where`` is a readable path (``column_mappings.colore``,
    ``records['obj'].column_mappings.title``, ``excluded_columns.inclusi``,
    ``relations[0]``, ``file``), ``column`` the source column (or None)."""
    from .authoring import is_package
    yield "file", None, mapping
    if is_package(mapping):
        for record in mapping.get("records") or []:
            if not isinstance(record, dict):
                continue
            base = f"records[{record.get('key')!r}]"
            yield base, None, record
            for name, col in (record.get("column_mappings") or {}).items():
                if isinstance(col, dict) and not str(name).startswith("_"):
                    yield f"{base}.column_mappings.{name}", name, col
                    yield from _voice_entries(f"{base}.column_mappings.{name}", name, col)
                    yield from _also_entries(f"{base}.column_mappings.{name}", name, col)
            for list_key in ("relations", "value_relations"):      # MICRO-PT72
                for i, item in enumerate(record.get(list_key) or []):
                    if isinstance(item, dict):
                        yield f"{base}.{list_key}[{i}]", None, item
        for i, item in enumerate(mapping.get("record_links") or []):
            if isinstance(item, dict):
                yield f"record_links[{i}]", None, item
    else:
        for name, col in (mapping.get("column_mappings") or {}).items():
            if isinstance(col, dict) and not str(name).startswith("_"):
                yield f"column_mappings.{name}", name, col
                yield from _voice_entries(f"column_mappings.{name}", name, col)
                yield from _also_entries(f"column_mappings.{name}", name, col)
        from .sub_units import of as sub_units_of
        for sub in sub_units_of(mapping):                         # MICRO-PYA10
            base = f"sub_units[{sub['name']!r}]"
            yield base, None, sub
            for name, col in sub["column_mappings"].items():
                if isinstance(col, dict) and not str(name).startswith("_"):
                    yield f"{base}.column_mappings.{name}", name, col
        for key in _ITEM_LISTS:
            for i, item in enumerate(mapping.get(key) or []):
                if isinstance(item, dict):
                    yield f"{key}[{i}]", None, item
    for name, col in (mapping.get("excluded_columns") or {}).items():
        if isinstance(col, dict) and not str(name).startswith("_"):
            yield f"excluded_columns.{name}", name, col


def _also_entries(where: str, name: str, column: Dict[str, Any]
                  ) -> Iterator[Tuple[str, Optional[str], Dict[str, Any]]]:
    """MICRO-PT85 (grammar 1.8) · the arrivals in ``also`` of a column: each
    may carry its notes, read from the same source column."""
    items = column.get("also")
    if isinstance(items, list):
        for i, item in enumerate(items):
            if isinstance(item, dict):
                yield f"{where}.also[{i}]", name, item


def _voice_entries(where: str, name: str, column: Dict[str, Any]
                   ) -> Iterator[Tuple[str, Optional[str], Dict[str, Any]]]:
    """MICRO-PT83 (grammar 1.7) · the VOICES of a relation column handled by a
    subsystem (pyArchInit's ``rapporti``: «Copre», «Uguale a»…), each an entry
    with its own notes."""
    voices = column.get("voices")
    if isinstance(voices, dict):
        for voice, entry in voices.items():
            if isinstance(entry, dict) and not str(voice).startswith("_"):
                yield f"{where}.voices[{voice!r}]", name, entry


def notes_of(entry: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The notes of one entry (a list; a malformed value reads as none)."""
    notes = entry.get("notes") if isinstance(entry, dict) else None
    return [n for n in notes if isinstance(n, dict)] if isinstance(notes, list) else []


def is_open(note: Dict[str, Any]) -> bool:
    """A note still asks something: not closed, and not ``certain``."""
    return not note.get("closed") and note.get("status") != "certain"


def status_of(entry: Dict[str, Any]) -> str:
    """The state of an entry: the status of its latest open note, else
    ``certain`` (an entry with no open note is what the file says it is)."""
    open_notes = [n for n in notes_of(entry) if is_open(n)]
    return str(open_notes[-1].get("status") or "uncertain") if open_notes else "certain"


# ── the contract: the shape of the notes ─────────────────────────────────────

def check_note(note: Any, where: str) -> List[str]:
    """The shape errors of one note, in prose."""
    if not isinstance(note, dict):
        return [f"{where}: a note is an object {{text, status, …}}, not {type(note).__name__}"]
    errors: List[str] = []
    text = note.get("text")
    if not isinstance(text, str) or not text.strip():
        errors.append(f"{where}: a note needs a 'text'")
    status = note.get("status")
    if status not in NOTE_STATUSES:
        errors.append(f"{where}: status {status!r} is not one of {', '.join(NOTE_STATUSES)}")
    for key in note:
        if key not in NOTE_KEYS:
            errors.append(f"{where}: {key!r} is not a key of a note ({', '.join(NOTE_KEYS)})")
    orcid = note.get("orcid")
    if orcid not in (None, "") and not _ORCID.match(str(orcid).replace("https://orcid.org/", "")):
        errors.append(f"{where}: orcid {orcid!r} is not an ORCID iD (0000-0000-0000-000X)")
    for key in ("date", "closed"):
        value = note.get(key)
        if value not in (None, "", True) and not _DATE.match(str(value)):
            errors.append(f"{where}: {key} {value!r} is not an ISO date (YYYY-MM-DD)")
    if "transient" in note and not isinstance(note["transient"], bool):
        errors.append(f"{where}: transient is true or false")
    request = note.get("request")
    if request not in (None, "") and request not in NOTE_REQUESTS:
        errors.append(f"{where}: request {request!r} is not one of {', '.join(NOTE_REQUESTS)}")
    return errors


def check_notes(mapping: Dict[str, Any]) -> List[str]:
    """Every shape error of the notes and of ``excluded_columns``. Empty: the
    annotations hold. A column both mapped and excluded is an error: the file
    would say two things."""
    errors: List[str] = []
    excluded = mapping.get("excluded_columns")
    if excluded is not None and not isinstance(excluded, dict):
        errors.append("excluded_columns: an object {column: {notes, …}}")
        excluded = {}
    for where, _col, entry in entries(mapping):
        raw = entry.get("notes")
        if raw is None:
            continue
        if not isinstance(raw, list):
            errors.append(f"{where}: notes is a list")
            continue
        for i, note in enumerate(raw):
            errors += check_note(note, f"{where}.notes[{i}]")
    from .sub_units import columns_in
    mapped = {**dict.fromkeys(columns_in(mapping), "sub_units"),
              **dict.fromkeys(mapping.get("column_mappings") or {}, "column_mappings")}
    for name in (excluded or {}):
        if str(name).startswith("_"):
            continue
        if name in mapped:
            errors.append(f"excluded_columns.{name}: the column is also in {mapped[name]}")
        if not notes_of((excluded or {}).get(name) or {}):
            errors.append(f"excluded_columns.{name}: an excluded column says why, in a note")
    return errors


# ── what is missing ──────────────────────────────────────────────────────────

def excluded_columns(mapping: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    return {k: v for k, v in (mapping.get("excluded_columns") or {}).items()
            if not str(k).startswith("_") and isinstance(v, dict)}


def mapped_columns(mapping: Dict[str, Any]) -> List[str]:
    """The source columns the file names (every record of a package), plus the
    ones it reads on the side (``epoch_mappings`` period/phase, an act's year or
    date column)."""
    from .authoring import is_package
    from .sub_units import columns_in
    blocks = ([r.get("column_mappings") or {} for r in mapping.get("records") or []
               if isinstance(r, dict)] if is_package(mapping)
              else [mapping.get("column_mappings") or {}, columns_in(mapping)])
    out: List[str] = []
    for block in blocks:
        for name, col in block.items():
            if str(name).startswith("_"):
                continue
            out.append(name)
            if isinstance(col, dict):
                for key in ("act_year_column", "act_date_column"):
                    if col.get(key):
                        out.append(str(col[key]))
                # MICRO-PT72 · what a column reads beside its own path: the key
                # of the record it cites, the parts of a measure
                if isinstance(col.get("key"), dict) and col["key"].get("path"):
                    out.append(str(col["key"]["path"]))
                if isinstance(col.get("measures"), dict):
                    base = str(col.get("source_path") or name)
                    for part in ("name", "value", "unit"):
                        if col["measures"].get(part):
                            out.append(f"{base}/{col['measures'][part]}")
    for item in mapping.get("epoch_mappings") or []:
        if isinstance(item, dict):
            for key in ("period_column", "phase_column", "site_column"):
                if item.get(key):
                    out.append(str(item[key]))
    seen: set = set()
    return [c for c in out if not (c in seen or seen.add(c))]


def open_items(mapping: Dict[str, Any],
               source_columns: Optional[Iterable[str]] = None) -> List[Dict[str, Any]]:
    """What is still open in a mapping, one item per line, in file order:

    * ``{"kind": "note", where, column, status, text, about?, request?}`` — a
      note not closed and not certain;
    * ``{"kind": "excluded", where, column, status}`` — a column said not to
      travel, unless its exclusion is certain (its notes are items of their
      own);
    * ``{"kind": "unmapped", column}`` — a column of the SOURCE (when
      *source_columns* is given) that the file neither maps nor excludes.
    """
    items: List[Dict[str, Any]] = []
    for where, col, entry in entries(mapping):
        if where.startswith("excluded_columns.") and status_of(entry) != "certain":
            # an excluded column whose exclusion is CERTAIN (a key, a lock of
            # the database) is decided, not missing
            items.append({"kind": "excluded", "where": where, "column": col,
                          "status": status_of(entry)})
        for note in notes_of(entry):
            if not is_open(note):
                continue
            item = {"kind": "note", "where": where, "column": col,
                    "status": note.get("status"), "text": note.get("text")}
            for key in ("about", "request"):
                if note.get(key):
                    item[key] = note[key]
            items.append(item)
    if source_columns is not None:
        known = set(mapped_columns(mapping)) | set(excluded_columns(mapping))
        for name in source_columns:
            if name not in known:
                items.append({"kind": "unmapped", "column": name})
    return items


# ── what s3Dgraphy can do ────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def _visual_keys() -> frozenset:
    doc = json.loads((files("s3dgraphy") / "JSON_config" / "em_visual_rules.json")
                     .read_text(encoding="utf-8"))
    keys = set(doc.get("node_styles") or {}) | set(doc.get("2d_glyphs") or {})
    return frozenset(k for k in keys if not str(k).startswith("_"))


@lru_cache(maxsize=1)
def _datamodel_classes() -> Dict[str, Dict[str, str]]:
    """class name → ``{abbreviation, cidoc}`` from the node datamodel."""
    from .authoring import _NODE_SECTIONS, _load, _NODE_DATAMODEL
    doc = _load(_NODE_DATAMODEL)
    out: Dict[str, Dict[str, str]] = {}

    def walk(block: Any) -> None:
        if isinstance(block, dict):
            for name, spec in block.items():
                if isinstance(spec, dict):
                    mapping = spec.get("mapping") if isinstance(spec.get("mapping"), dict) else {}
                    if spec.get("abbreviation") or mapping.get("cidoc"):
                        out.setdefault(str(name), {
                            "abbreviation": str(spec.get("abbreviation") or ""),
                            "cidoc": str(mapping.get("cidoc") or "")})
                    walk(spec)
    for section in _NODE_SECTIONS:
        walk(doc.get(section) or {})
    return out


def _abbreviations() -> Dict[str, str]:
    return {k: v["abbreviation"] for k, v in _datamodel_classes().items() if v["abbreviation"]}


def has_own_glyph(em_type: str) -> bool:
    """An EM type the visual rules draw with a style or glyph of its own
    (``node_styles`` / ``2d_glyphs``, keyed by its symbol, its node_type or its
    class name)."""
    from .authoring import _registry
    keys = _visual_keys()
    reg = _registry()
    candidates = {em_type, _abbreviations().get(em_type, "")}
    info = reg.get(em_type) or {}
    if info.get("node_type"):
        candidates.add(str(info["node_type"]))
    # a stratigraphic code (US, USM…) is itself a key of node_styles
    return any(c and c in keys for c in candidates)


def _em_type_class(node_type: str) -> Optional[str]:
    """The CIDOC class an EM node type declares (``mapping.cidoc``): by class
    name, or by the ``node_type`` a class registers (``US`` → the stratigraphic
    unit)."""
    from .authoring import _registry
    classes = _datamodel_classes()
    if node_type in classes and classes[node_type]["cidoc"]:
        return classes[node_type]["cidoc"]
    for name, info in _registry().items():
        if str(info.get("node_type") or "") == node_type and classes.get(name, {}).get("cidoc"):
            return classes[name]["cidoc"]
    return None


def _quale(property_name: str) -> Optional[Dict[str, Any]]:
    from .contract import known_property_names
    qid = known_property_names().get(str(property_name).lower())
    if not qid:
        return None
    doc = json.loads((files("s3dgraphy") / "JSON_config" / "em_qualia_types.json")
                     .read_text(encoding="utf-8"))
    found: Dict[str, Any] = {}

    def walk(node: Any) -> None:
        if found:
            return
        if isinstance(node, dict):
            if node.get("id") == qid and "data_type" in node:
                found.update(node)
                return
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(doc.get("qualia_categories") or [])
    return found or {"id": qid}


def _is_property_term(term: str) -> bool:
    """A CIDOC PROPERTY (P48_has_preferred_identifier, crm:P2_has_type), by the
    registry or, outside it, by its number."""
    from .. import cidoc_registry as cr
    entry = cr.lookup(term)
    if entry:
        return entry.get("kind") == "property"
    local = term.split(":")[-1]
    return bool(re.match(r"^(P|AP|O|L|K|HP)\d", local))


def class_capability(term: str, via: str = "") -> Dict[str, Any]:
    """One CIDOC class, as s3Dgraphy can use it: ``{term, via, in_registry,
    compact, family, em_types, glyph}`` — ``glyph``: ``own`` (an EM type with a
    style of its own, or a class with a CIDOC glyph of its own, 1.6.70), ``family`` (no EM type: a CidocEntityNode, drawn with its
    family's glyph, MICRO-PT66) or ``none`` (not in the registry)."""
    from .. import cidoc_registry as cr
    entry = cr.lookup(term)
    out: Dict[str, Any] = {"term": term, "via": via, "kind": "class",
                           "in_registry": bool(entry and entry["kind"] == "class")}
    if not out["in_registry"]:
        # MICRO-PT72 · a class the CIDOC registry does not hold but an EM type
        # implements (hdto:HC1_Heritage_Entity → HeritageEntityNode, drawn with
        # its own glyph): known through the node datamodel, not «none»
        from .authoring import _candidates_of, cidoc_index
        implementers = [c["em_type"] for c in _candidates_of(cidoc_index(), term)]
        if implementers:
            out.update(in_registry=True, source="datamodel", compact=term, family=None,
                       em_types=implementers,
                       glyph="own" if any(has_own_glyph(t) for t in implementers) else "family")
            return out
        out.update(compact=None, family=None, em_types=[], glyph="none")
        return out
    compact = entry.get("compact") or cr.resolve(term)
    em = cr.em_types_for(compact)
    em_types = list(em["em_types"])
    own = any(has_own_glyph(t) for t in em_types)
    if not own:
        # MICRO-PT66 (visual rules 1.6.70): a class the rules draw with a glyph
        # of its own (cidoc:<class>, e.g. crm:E57_Material) is not «family»
        from ..cidoc_entities import glyph_key
        own = glyph_key(compact) == f"cidoc:{compact}"
    out.update(compact=compact, family=cr.family_of(compact), em_types=em_types,
               glyph=("own" if own else "family"))
    return out


def property_capability(term: str, via: str = "") -> Dict[str, Any]:
    """One CIDOC property: ``{term, via, in_registry, compact, edges}`` — the EM
    edges that declare it (``edges``) or none, when it is used directly as an
    edge type (MICRO-PT65)."""
    from .. import cidoc_registry as cr
    from .authoring import cidoc_index
    from .contract import known_edges
    claimed = cidoc_index()["properties"]
    if term in known_edges():
        # an EM edge: the CIDOC properties its datamodel entry declares
        props = [w for w, cands in claimed.items()
                 if any(c["edge_type"] == term for c in cands)]
        compact = next((cr.resolve(p) for p in props if cr.resolve(p)), None)
        return {"term": term, "via": via, "kind": "edge", "in_registry": True,
                "compact": compact, "edges": [term], "cidoc": props}
    entry = cr.lookup(term)
    ok = bool(entry and entry["kind"] == "property")
    edges: List[str] = []
    for written, cands in claimed.items():
        if written == term or (ok and cr.resolve(written) == (entry.get("compact") if entry else None)):
            for c in cands:
                if c["edge_type"] not in edges:
                    edges.append(c["edge_type"])
    return {"term": term, "via": via, "kind": "property", "in_registry": ok,
            "compact": entry.get("compact") if ok else None, "edges": edges}


def column_capabilities(name: str, column: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The classes and properties ONE column uses, each with what s3Dgraphy can
    do with it."""
    out: List[Dict[str, Any]] = []
    if column.get("cidoc"):
        out.append(class_capability(str(column["cidoc"]), "cidoc"))
    for key in ("link_cidoc", "cidoc_property"):
        if column.get(key):
            out.append(property_capability(str(column[key]), key))
    node_type = column.get("node_type")
    if node_type and node_type != "PropertyNode" and not column.get("cidoc"):
        cls = _em_type_class(str(node_type))
        if cls:
            cap = class_capability(cls, f"node_type {node_type}")
            # the EM type itself is the implementer, whatever the inverse says
            cap["em_types"] = [str(node_type)] + [t for t in cap["em_types"] if t != node_type]
            cap["glyph"] = "own" if has_own_glyph(str(node_type)) else cap["glyph"]
            out.append(cap)
    if column.get("property_name") and (node_type in (None, "", "PropertyNode")) \
            and not any(column.get(k) for k in ("is_id", "is_filter", "is_passthrough",
                                                 "is_relation", "is_description",
                                                 "is_linked_entity")):
        quale = _quale(str(column["property_name"]))
        if quale is None:
            out.append({"term": str(column["property_name"]), "via": "property_name",
                        "kind": "quale", "in_registry": False, "quale": None})
        else:
            maps = quale.get("mappings") or {}
            cls = maps.get("cidoc_crm") or quale.get("cidoc")
            cap = {"term": str(column["property_name"]), "via": "property_name",
                   "kind": "quale", "in_registry": True, "quale": quale.get("id")}
            out.append(cap)
            if cls and _is_property_term(str(cls)):
                # MICRO-PT72 · a PROPERTY written where the class goes is read
                # as what it is, never as a class
                out.append(property_capability(str(cls), f"quale {quale.get('id')}"))
            elif cls:
                out.append(class_capability(str(cls), f"quale {quale.get('id')}"))
            if maps.get("unit_predicate"):
                out.append(property_capability(str(maps["unit_predicate"]),
                                               f"quale {quale.get('id')} (unit_predicate)"))
    for key in ("link_edge_type", "edge_type"):
        if column.get(key):
            out.append(property_capability(str(column[key]), key))
    return out


def capabilities(mapping: Dict[str, Any]) -> Dict[str, Any]:
    """What s3Dgraphy can do with a mapping: ``{columns: {name: [caps]},
    relations: [caps], summary: {classes, own_glyph, family_glyph, missing}}``.
    A class that is not in the registry, or a quale em_qualia_types does not
    declare, is ``missing``: the mapper offers to mark it as a request."""
    from .authoring import is_package
    from .sub_units import of as sub_units_of
    cols: Dict[str, List[Dict[str, Any]]] = {}
    blocks = ([(r.get("key"), r.get("column_mappings") or {}) for r in mapping.get("records") or []
               if isinstance(r, dict)] if is_package(mapping)
              else [(None, mapping.get("column_mappings") or {})]
              + [(s["name"], s["column_mappings"]) for s in sub_units_of(mapping)])
    for key, block in blocks:
        for name, column in block.items():
            if str(name).startswith("_") or not isinstance(column, dict):
                continue
            label = f"{key}.{name}" if key else name
            cols[label] = column_capabilities(name, column)
    rels: List[Dict[str, Any]] = []
    for list_key in ("relations", "epoch_mappings", "record_links"):
        for item in mapping.get(list_key) or []:
            if isinstance(item, dict):
                if item.get("cidoc"):
                    rels.append(property_capability(str(item["cidoc"]), list_key))
                if item.get("edge_type"):
                    rels.append(property_capability(str(item["edge_type"]), list_key))
    every = [c for caps in cols.values() for c in caps] + rels
    classes = {c["compact"] or c["term"]: c for c in every if c["kind"] == "class"}
    return {
        "columns": cols,
        "relations": rels,
        "summary": {
            "classes": len(classes),
            "own_glyph": sum(1 for c in classes.values() if c["glyph"] == "own"),
            "family_glyph": sum(1 for c in classes.values() if c["glyph"] == "family"),
            "missing": sorted({c["term"] for c in every if not c["in_registry"]}),
        },
    }
