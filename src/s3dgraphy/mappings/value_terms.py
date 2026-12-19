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
        concept = str(term.get("concept") or "").strip()
        if not concept.startswith(("http://", "https://", "urn:")):
            errors.append(f"{where}.terms[{value!r}]: the concept is an URI, not {concept!r}")
    if not spec.get("vocabulary") and any(isinstance(t, Mapping) and not t.get("vocabulary")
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
            if not isinstance(term, Mapping):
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
        if s and s not in seen and term_for(column, s) is None:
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
