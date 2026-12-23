"""A source value mapped onto a TERM of a vocabulary (MICRO-PT66, E.D. 13 and
18 Dec 2026) — mapping grammar 1.2.

«Mappare anche su vocabolari che la sorgente non ha, come meccanismo di
sviluppo.» A source writes «stone»; the source has no vocabulary; the author of
the mapping says, once, that «stone» in this column is the concept
``http://vocab.getty.edu/aat/300011176`` of an installed vocabulary (a SKOS
package of the authorities level, :mod:`s3dgraphy.authorities.packages`). The
mapping writes it, the mapping package carries it (the form that will live in
an extension), every import reads it.

The column key::

    "value_terms": {
        "vocabulary": "getty-aat-materials",      # the installed package (id)
        "version": "2026-11-18",                  # optional: the version chosen
        "quale": "material_type",                 # a linked entity: the quale that carries it
        "terms": {
            "stone": {"concept": "http://vocab.getty.edu/aat/300011176",
                      "label": "stone", "lang": "en"},
            "wood":  {"concept": "http://vocab.getty.edu/aat/300011914",
                      "label": "wood", "lang": "en"}
        }
    }

``terms`` is keyed by the SOURCE value (as written by the source, before any
translation); each entry is a term in the shape of :func:`s3dgraphy.terms.make_term`
(``concept`` an URI, ``label`` and ``lang`` as the author saw them in the
vocabulary; ``vocabulary``/``version`` default to the column's).

**Where the term lands — no new field.** In ``data.concept`` of a PropertyNode,
the node element the datamodel already declares for a term
(``PropertyNode.properties.concept``, :mod:`s3dgraphy.terms`). The value stays
the source's WORD (``write_value`` False): the concept is the identity, the word
is what the source said.

* a **property** column: on the PropertyNode the column makes;
* a **linked entity** (``is_linked_entity``): the entity is a node of its own
  (a CidocEntityNode keeps nothing in ``data``), so the term travels on a
  PropertyNode of the QUALE the column names (``quale``), linked to the entity
  with ``has_property`` — the rule of EM for a new information on a node;
* any other column (an id, a description): the term is not written, and the
  validation says so.

**The closed fields of the datamodel** (grammar 1.10, MICRO-PT102, E.D. 23
Dec 2026). A source value may also correspond to the CLOSED FIELDS a node
type declares — the axes of a DocumentNode (``content_nature``,
``document_type``, ``document_subtype``, ``role``, ``geometry``): an entry of
``terms`` is then ``{"fields": {field: term, …}}`` instead of a concept, and
every field and term is the datamodel's (:func:`closed_fields`, never a list
written here). The column is a column of the record's node, not a property::

    "Type": {"node_type": "DocumentNode",
             "value_terms": {"terms": {
                 "3D":    {"fields": {"content_nature": "3d_object",
                                      "document_type": "spatial_documentation",
                                      "document_subtype": "3d_model"}},
                 "Photo": {"fields": {"content_nature": "2d_object"}}}}}

Such a column is a table of CORRESPONDENCES: a value with no entry does not
enter at all (no text, no guess) and the import lists it
(:func:`fields_for`, :func:`is_fields_column`; the source list,
:mod:`s3dgraphy.importer.source_list`).

A value with no entry in ``terms`` is imported as before (text only): the
mapping is a work in progress, and «what is still unmapped» is an editor's
question (:func:`unmapped_values`). Matching is on the exact source value
first, then on the value with case, accents and spaces folded.
"""
from __future__ import annotations

import unicodedata
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

#: the column key
KEY = "value_terms"


def _fold(text: Any) -> str:
    s = unicodedata.normalize("NFKD", str(text or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.lower().split())


def spec_of(column: Any) -> Optional[Mapping[str, Any]]:
    """The ``value_terms`` of a column, or None."""
    if not isinstance(column, Mapping):
        return None
    spec = column.get(KEY)
    return spec if isinstance(spec, Mapping) else None


def term_for(column: Any, value: Any) -> Optional[Dict[str, Any]]:
    """The term a source ``value`` is mapped to in this column — a complete
    term (concept, label, lang, vocabulary?, version?) — or None."""
    spec = spec_of(column)
    if not spec:
        return None
    terms = spec.get("terms")
    if not isinstance(terms, Mapping) or value is None:
        return None
    raw = terms.get(str(value))
    if raw is None:
        key = _fold(value)
        raw = next((t for k, t in terms.items() if _fold(k) == key), None)
    if not isinstance(raw, Mapping) or not raw.get("concept"):
        return None
    from ..terms import make_term
    try:
        return make_term(raw["concept"], raw.get("label") or str(value), raw.get("lang") or "",
                         raw.get("vocabulary") or spec.get("vocabulary"),
                         raw.get("version") or spec.get("version"))
    except ValueError:
        return None


def carrier_quale(column: Any) -> Optional[str]:
    """The quale whose PropertyNode carries the term of a LINKED ENTITY: the
    ``quale`` of ``value_terms`` resolved through the contract (its id), else
    None."""
    spec = spec_of(column) or {}
    name = spec.get("quale")
    if not name:
        return None
    try:
        from .contract import known_property_names
        return known_property_names().get(str(name).strip().lower())
    except Exception:                                  # noqa: BLE001 — no qualia file
        return None


def check(name: str, column: Mapping[str, Any]) -> Tuple[List[str], List[str]]:
    """``(errors, warnings)`` about the ``value_terms`` of one column."""
    errors: List[str] = []
    warnings: List[str] = []
    if KEY not in column:
        return errors, warnings
    spec = column.get(KEY)
    where = f"column {name!r}: {KEY}"
    if not isinstance(spec, Mapping):
        return [f"{where} is an object {{vocabulary, terms, quale?}}"], warnings
    terms = spec.get("terms")
    if not isinstance(terms, Mapping):
        errors.append(f"{where}.terms is an object {{source value: term}}")
        terms = {}
    for value, term in terms.items():
        if not isinstance(term, Mapping):
            errors.append(f"{where}.terms[{value!r}] is not a term")
            continue
        if FIELDS_KEY in term:
            errors += _check_fields(where, value, term, column)
            continue
        concept = str(term.get("concept") or "").strip()
        if not concept.startswith(("http://", "https://", "urn:")):
            errors.append(f"{where}.terms[{value!r}]: the concept is an URI, not {concept!r}")
    if not spec.get("vocabulary") and any(isinstance(t, Mapping) and not t.get("vocabulary")
                                          and FIELDS_KEY not in t
                                          for t in terms.values()):
        warnings.append(f"{where}: no vocabulary named — the terms cannot be read "
                        f"against an installed package")
    if column.get("is_id") or column.get("is_description"):
        warnings.append(f"{where}: an id or a description column carries no term — "
                        f"the terms are ignored")
    elif column.get("is_linked_entity"):
        if not spec.get("quale"):
            errors.append(f"{where}: a linked entity carries its term on a PropertyNode "
                          f"of a quale — name it in {KEY}.quale")
        elif carrier_quale(column) is None:
            errors.append(f"{where}.quale {spec.get('quale')!r} is not a quale of the "
                          f"datamodel")
    elif spec.get("quale"):
        warnings.append(f"{where}.quale is read only on a linked entity; a property "
                        f"column carries the term on its own PropertyNode")
    return errors, warnings


# ── the closed fields of the datamodel (grammar 1.10) ───────────────────────

#: the key of an entry that gives the datamodel's closed fields
FIELDS_KEY = "fields"


def closed_fields(node_type: Any) -> Dict[str, Tuple[str, ...]]:
    """``{field: (terms…)}`` — the CLOSED fields a node type declares, read
    from the datamodel's own sources (the document axes of em_visual_rules,
    the categories and subtypes of em_document_types). Empty for a type that
    declares none."""
    if str(node_type or "") not in ("DocumentNode", "document"):
        return {}
    from ..nodes.document_node import (DOCUMENT_CONTENT_NATURES, DOCUMENT_GEOMETRIES,
                                       DOCUMENT_ROLES)
    types, subtypes = _document_types()
    return {"content_nature": tuple(DOCUMENT_CONTENT_NATURES),
            "role": tuple(DOCUMENT_ROLES),
            "geometry": tuple(DOCUMENT_GEOMETRIES),
            "document_type": tuple(types),
            "document_subtype": tuple(subtypes)}


def _document_types() -> Tuple[List[str], Dict[str, str]]:
    """``([categories], {subtype: its category})`` of em_document_types.json."""
    import json
    from ..datamodel import JSON_CONFIG
    try:
        doc = json.loads((JSON_CONFIG / "em_document_types.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [], {}
    cats: List[str] = []
    subs: Dict[str, str] = {}
    for cat, entry in (doc.get("document_types") or {}).items():
        if not isinstance(entry, Mapping):
            continue
        cats.append(str(cat))
        for sub in (entry.get("subtypes") or {}):
            subs.setdefault(str(sub), str(cat))
    return cats, subs


def _check_fields(where: str, value: Any, term: Mapping[str, Any],
                  column: Mapping[str, Any]) -> List[str]:
    """The errors of one ``{"fields": …}`` entry."""
    errors: List[str] = []
    fields = term.get(FIELDS_KEY)
    here = f"{where}.terms[{value!r}].{FIELDS_KEY}"
    if not isinstance(fields, Mapping) or not fields:
        return [f"{here} is an object {{field: term}} of the datamodel"]
    if term.get("concept"):
        errors.append(f"{where}.terms[{value!r}]: a term is a concept OR the datamodel's "
                      f"fields, not both")
    allowed = closed_fields(column.get("node_type"))
    if not allowed:
        return errors + [f"{here}: {column.get('node_type')!r} declares no closed field — "
                         f"the datamodel's fields are a DocumentNode's"]
    for field, val in fields.items():
        if field not in allowed:
            errors.append(f"{here}: {field!r} is not a closed field of "
                          f"{column.get('node_type')} ({', '.join(allowed)})")
        elif val not in allowed[field]:
            errors.append(f"{here}.{field}: {val!r} is not one of its terms "
                          f"({', '.join(allowed[field])})")
    sub, cat = fields.get("document_subtype"), fields.get("document_type")
    if sub and cat:
        owner = _document_types()[1].get(str(sub))
        if owner and owner != cat:
            errors.append(f"{here}: the subtype {sub!r} is of {owner!r}, not of {cat!r}")
    if column.get("is_id") or column.get("is_description") or column.get("is_linked_entity"):
        errors.append(f"{here}: the datamodel's fields belong to a column of the record's "
                      f"node, not to an id, a description or a linked entity")
    return errors


def is_fields_column(column: Any) -> bool:
    """Is this column a table of correspondences onto the datamodel's closed
    fields (every entry of its ``terms`` a ``{"fields": …}``)?"""
    spec = spec_of(column)
    terms = (spec or {}).get("terms")
    return (isinstance(terms, Mapping) and bool(terms)
            and all(isinstance(t, Mapping) and FIELDS_KEY in t for t in terms.values()))


def fields_for(column: Any, value: Any) -> Optional[Dict[str, str]]:
    """The datamodel's fields a source ``value`` corresponds to in this column
    (exact value first, then case, accents and spaces folded), only the
    fields and terms the datamodel declares — or None: a value without a
    correspondence does not enter."""
    spec = spec_of(column)
    terms = (spec or {}).get("terms")
    if not isinstance(terms, Mapping) or value is None or not str(value).strip():
        return None
    raw = terms.get(str(value)) or terms.get(str(value).strip())
    if raw is None:
        key = _fold(value)
        raw = next((t for k, t in terms.items() if _fold(k) == key), None)
    fields = raw.get(FIELDS_KEY) if isinstance(raw, Mapping) else None
    if not isinstance(fields, Mapping):
        return None
    allowed = closed_fields(column.get("node_type"))
    out = {str(k): str(v) for k, v in fields.items() if k in allowed and v in allowed[k]}
    return out or None


def vocabularies_used(mapping: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """``[{vocabulary, version?, columns, terms}]``: the vocabularies a mapping's
    columns map values onto — what a mapping package must say it needs."""
    from .annotations import entries
    out: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for where, name, col in entries(mapping):
        if name is None or where.startswith("excluded_columns."):
            continue
        spec = spec_of(col)
        if not spec:
            continue
        for term in (spec.get("terms") or {}).values():
            if not isinstance(term, Mapping) or FIELDS_KEY in term:
                continue
            vid = str(term.get("vocabulary") or spec.get("vocabulary") or "")
            ver = str(term.get("version") or spec.get("version") or "")
            row = out.setdefault((vid, ver), {"vocabulary": vid or None, "version": ver or None,
                                              "columns": [], "terms": 0})
            if name not in row["columns"]:
                row["columns"].append(name)
            row["terms"] += 1
    return list(out.values())


def unmapped_values(column: Mapping[str, Any], values: Iterable[Any]) -> List[str]:
    """The source values of a column (e.g. the examples of a profiled field)
    that ``terms`` does not map yet — what an editor shows as still open."""
    seen: List[str] = []
    for v in values:
        s = str(v).strip() if v is not None else ""
        found = fields_for(column, s) if is_fields_column(column) else term_for(column, s)
        if s and s not in seen and found is None:
            seen.append(s)
    return seen


def candidates(value: str, *, vocabulary: Optional[str] = None, serves: Optional[str] = None,
               lang: Optional[str] = None, limit: int = 12) -> List[Dict[str, Any]]:
    """Candidate terms for a source value in the INSTALLED vocabularies (exact
    before close; never an identity: the author of the mapping chooses), each
    ready to be written in ``terms`` (concept, label, lang, vocabulary, version)."""
    from ..authorities import packages as pk
    hits = pk.search(value, lang=lang, serves=serves,
                     vocabularies=[vocabulary] if vocabulary else None, limit=limit)
    out = []
    for h in hits:
        if not h.get("uri"):
            continue
        c = {"concept": h["uri"], "label": h.get("label") or "",
             "lang": h.get("lang") or "", "vocabulary": h.get("vocabulary"),
             "version": h.get("version"), "match": h.get("match")}
        # MICRO-PT72 · where the term comes from: an installed package (its
        # id) or an authority — when the search says it
        if h.get("origin"):
            c["origin"] = h["origin"]
            c["package"] = h.get("package")
        out.append(c)
    return out
