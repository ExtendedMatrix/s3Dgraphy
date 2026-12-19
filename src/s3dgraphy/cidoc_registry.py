"""The CIDOC-family registry, read only.

Every class and property of CIDOC-CRM 7.1.3 and of the extensions this library
speaks (CRMarchaeo, CRMsci, CRMdig, CRMinf, CRMgeo — and, since MICRO-PT75,
HDT-O 1.1, the Heritage Digital Twin Ontology; since MICRO-PT77, DLN, the
Narrative Ontology HDT-O points at), generated from the
official RDFS by :mod:`s3dgraphy.tools.cidoc_registry` into
``JSON_config/cidoc_registry/<ontology>.generated.json``. Plain JSON: reading
it needs no rdflib.

«Registry-complete, node-lean» (E.D., 10 July 2026): a MAPPING may name any
class or property of the family; the GRAPH keeps the node types of Extended
Matrix, and the CIDOC class is what the projection says of them (E.D., 15 Dec
2026). So this module answers questions about the ontologies and about how EM
reads them; it never makes a node.

    >>> from s3dgraphy import cidoc_registry as cr
    >>> cr.lookup("E22")["compact"]
    'crm:E22_Human-Made_Object'
    >>> cr.em_types_for("A8 Stratigraphic Unit")["cidoc_direct"]
    False
    >>> cr.em_types_for("crmsci:S13_Sample")["em_types"]
    ['SampleNode']

A term may be written the ways the datamodels and the mappings write it: a full
IRI, ``crm:E22_Human-Made_Object``, ``E22_Human-Made_Object``,
``E22 Human-Made Object`` or the bare code ``E22``.
"""

from __future__ import annotations

import json
from functools import lru_cache
from importlib.resources import files
from typing import Any, Dict, Iterable, List, Optional, Set

#: the ontologies of the registry, in the order a list shows them
PREFIXES = ("crm", "crmarchaeo", "crmsci", "crmdig", "crminf", "crmgeo", "hdto",
            # MICRO-PT77: the Narrative Ontology of dlnarratives.eu, the range
            # of HDT-O's HP2 has story and the ends of HP4 narrates
            "dln")

#: other spellings of a prefix of the registry (HDT-O is sometimes written HDT-O:)
PREFIX_ALIASES = {"hdt-o": "hdto"}

#: the generic answer for a class no EM type implements
CIDOC_DIRECT = "CIDOC direct"


@lru_cache(maxsize=None)
def _load(prefix: str) -> Dict[str, Any]:
    path = files("s3dgraphy") / "JSON_config" / "cidoc_registry" / f"{prefix}.generated.json"
    return json.loads(path.read_text(encoding="utf-8"))


def ontologies() -> Dict[str, Dict[str, Any]]:
    """``{prefix: header}`` — name, namespace, version (read off
    ``owl:versionInfo``), the source files with URL, date and SHA-256, and the
    counts. No classes, no properties."""
    out = {}
    for prefix in PREFIXES:
        doc = _load(prefix)
        out[prefix] = {k: v for k, v in doc.items() if k not in ("classes", "properties")}
    return out


@lru_cache(maxsize=1)
def _index() -> Dict[str, Any]:
    terms: Dict[str, Dict[str, Any]] = {}       # compact → entry
    by_iri: Dict[str, str] = {}
    by_local: Dict[str, List[str]] = {}
    by_code: Dict[str, List[str]] = {}
    for prefix in PREFIXES:
        doc = _load(prefix)
        for kind, block in (("class", doc["classes"]), ("property", doc["properties"])):
            for local, entry in block.items():
                compact = f"{prefix}:{local}"
                terms[compact] = dict(entry, kind=kind, prefix=prefix, local=local,
                                      compact=compact, ontology=doc["ontology"],
                                      version=doc["version"])
                by_iri[entry["iri"]] = compact
                by_local.setdefault(local.lower(), []).append(compact)
                by_code.setdefault(entry["code"].lower(), []).append(compact)
    # a code names ONE term: where two share it (crm:E33_E41_Linguistic_Appellation
    # and crm:E33_Linguistic_Object) the one whose name is not itself a pair of
    # codes is the term the code means
    for code, hits in by_code.items():
        if len(hits) > 1:
            plain = [h for h in hits if not _is_compound(h)]
            by_code[code] = plain or hits
    subclasses: Dict[str, Set[str]] = {}
    subproperties: Dict[str, Set[str]] = {}
    for compact, entry in terms.items():
        for parent in entry.get("superclasses") or ():
            subclasses.setdefault(parent, set()).add(compact)
        for parent in entry.get("superproperties") or ():
            subproperties.setdefault(parent, set()).add(compact)
    return {"terms": terms, "by_iri": by_iri, "by_local": by_local,
            "by_code": by_code, "subclasses": subclasses,
            "subproperties": subproperties}


@lru_cache(maxsize=1)
def _aliases() -> Dict[str, str]:
    """old namespace → the one written today (``aliases`` in an ontology's
    header: HDT-O's FORTH namespace since MICRO-PT77)."""
    out = {}
    for prefix in PREFIXES:
        doc = _load(prefix)
        for old in doc.get("aliases") or ():
            out[str(old)] = doc["namespace"]
    return out


def _unaliased(text: str) -> str:
    for old, new in _aliases().items():
        if text.startswith(old):
            return new + text[len(old):]
    return text


def _is_compound(compact: str) -> bool:
    local = compact.split(":", 1)[1]
    parts = local.split("_")
    return len(parts) > 1 and parts[1][:1].isalpha() and parts[1][:1].isupper() \
        and any(ch.isdigit() for ch in parts[1]) and parts[1].isalnum()


def resolve(term: Optional[str]) -> Optional[str]:
    """The compact name (``crm:E22_Human-Made_Object``) of a term written any of
    the accepted ways, or ``None`` when the registry does not declare it."""
    if not term:
        return None
    text = str(term).strip()
    index = _index()
    text = _unaliased(text)
    if text in index["by_iri"]:
        return index["by_iri"][text]
    prefix = None
    if ":" in text and not text.startswith("http"):
        head, rest = text.split(":", 1)
        head = PREFIX_ALIASES.get(head.lower(), head.lower())
        if head in PREFIXES:
            prefix, text = head, rest.strip()
        else:
            return None                      # prov:, em: … not this family
    local = text.replace(" ", "_")
    candidates = index["by_local"].get(local.lower()) or []
    if not candidates and local.lower().split("_", 1)[0] == local.lower():
        candidates = index["by_code"].get(local.lower()) or []
    if not candidates and "_" in local:
        # «E33 Linguistic Object» written with a label that drifted is NOT
        # accepted by code alone: a wrong name is a dead IRI, and saying so is
        # the point of the registry
        return None
    if prefix:
        candidates = [c for c in candidates if c.startswith(prefix + ":")]
    return candidates[0] if candidates else None


def lookup(term: Optional[str]) -> Optional[Dict[str, Any]]:
    """The registry entry of a class or property, with ``kind`` (class |
    property), ``prefix``, ``local``, ``compact``, ``ontology`` and ``version``
    beside what the RDFS declare. ``None`` when the term is not declared."""
    compact = resolve(term)
    if not compact:
        return None
    return dict(_index()["terms"][compact])


def exists(term: Optional[str]) -> bool:
    return resolve(term) is not None


def _walk(start: str, edges: Dict[str, Iterable[str]]) -> List[str]:
    seen: List[str] = []
    stack = list(edges.get(start) or ())
    while stack:
        item = stack.pop(0)
        if item in seen or item == start:
            continue
        seen.append(item)
        stack.extend(edges.get(item) or ())
    return seen


def _require(term: str, kind: str) -> str:
    entry = lookup(term)
    if not entry or entry["kind"] != kind:
        raise KeyError(f"{term!r} is not a {kind} of the CIDOC registry")
    return entry["compact"]


def superclasses(term: str, *, transitive: bool = True) -> List[str]:
    """The superclasses of a class (compact names; outside the family, IRIs)."""
    compact = _require(term, "class")
    terms = _index()["terms"]
    if not transitive:
        return list(terms[compact]["superclasses"])
    edges = {k: v.get("superclasses") or () for k, v in terms.items()}
    return _walk(compact, edges)


def subclasses(term: str, *, transitive: bool = True) -> List[str]:
    """The subclasses of a class, across the whole family (an A8 of CRMarchaeo is
    a subclass of crm:E18 through S20 and E26)."""
    compact = _require(term, "class")
    edges = {k: sorted(v) for k, v in _index()["subclasses"].items()}
    if not transitive:
        return list(edges.get(compact) or ())
    return _walk(compact, edges)


def superproperties(term: str, *, transitive: bool = True) -> List[str]:
    compact = _require(term, "property")
    terms = _index()["terms"]
    if not transitive:
        return list(terms[compact]["superproperties"])
    edges = {k: v.get("superproperties") or () for k, v in terms.items()}
    return _walk(compact, edges)


def _effective(compact: str, field: str) -> List[str]:
    """The domain or range of a property: its own, else its superproperty's
    (RDFS lets a subproperty leave them implicit)."""
    terms = _index()["terms"]
    own = terms[compact].get(field) or []
    if own:
        return list(own)
    for parent in terms[compact].get("superproperties") or ():
        if parent in terms:
            found = _effective(parent, field)
            if found:
                return found
    return []


def _is_a(cls: str, target: str) -> bool:
    return cls == target or target in superclasses(cls)


def domain_of(term: str) -> List[str]:
    """The effective domain of a property (its own, else its superproperty's)."""
    return _effective(_require(term, "property"), "domain")


def range_of(term: str) -> List[str]:
    """The effective range of a property (its own, else its superproperty's)."""
    return _effective(_require(term, "property"), "range")


def is_a(cls: str, target: str) -> bool:
    """True when ``cls`` is ``target`` or one of its subclasses (both classes of
    the registry, any accepted spelling)."""
    a, b = resolve(cls), resolve(target)
    if not a or not b:
        return False
    return a == b or b in superclasses(a)


def properties_between(domain: str, range_: str) -> List[str]:
    """The properties a statement «<domain> → <range>» may use: those whose
    (effective) domain is the domain class or one of its superclasses, and whose
    range is the range class or one of its superclasses. Inverses are included
    as the RDFS declare them (``P46i`` has its own domain and range)."""
    src = _require(domain, "class")
    tgt = _require(range_, "class")
    out = []
    for compact, entry in _index()["terms"].items():
        if entry["kind"] != "property":
            continue
        doms = _effective(compact, "domain")
        rngs = _effective(compact, "range")
        if not doms or not rngs:
            continue
        if any(_is_a(src, d) for d in doms if d in _index()["terms"]) and \
                any(_is_a(tgt, r) for r in rngs if r in _index()["terms"]):
            out.append(compact)
    return out


@lru_cache(maxsize=1)
def _em_claims() -> Dict[str, List[str]]:
    """compact class → the EM types whose ``mapping.cidoc`` (or a declared value)
    names it, in datamodel order — the inversion of ``cidoc``
    (:func:`s3dgraphy.mappings.authoring.cidoc_index`)."""
    from .mappings.authoring import cidoc_index
    out: Dict[str, List[str]] = {}
    for written, candidates in cidoc_index()["classes"].items():
        compact = resolve(written)
        if not compact:
            continue
        for cand in candidates:
            out.setdefault(compact, [])
            if cand["em_type"] not in out[compact]:
                out[compact].append(cand["em_type"])
    return out


def em_types_for(term: str) -> Dict[str, Any]:
    """The retro-map CIDOC → EM type, subclasses included.

    ``{"cidoc", "em_types", "em_types_via_subclass", "cidoc_direct", "answer"}``:
    ``em_types`` are the EM types that implement the class itself;
    ``em_types_via_subclass`` those that implement one of its subclasses (an
    E18 Physical Thing has no EM type, but a US is an A8, which is one), each
    with the subclass that brings it. A class no EM type implements answers
    ``cidoc_direct: True`` and ``answer: "CIDOC direct"`` — a mapping may still
    name it, and in the graph it is a :class:`~s3dgraphy.nodes.cidoc_entity_node.CidocEntityNode`
    that carries the class (E.D., 18 Dec 2026, MICRO-PT65).
    """
    compact = _require(term, "class")
    claims = _em_claims()
    exact = list(claims.get(compact) or ())
    via = []
    for sub in subclasses(compact):
        for em_type in claims.get(sub) or ():
            if em_type not in exact and all(v["em_type"] != em_type for v in via):
                via.append({"em_type": em_type, "cidoc": sub})
    return {
        "cidoc": compact,
        "em_types": exact,
        "em_types_via_subclass": via,
        "cidoc_direct": not exact,
        "answer": exact[0] if exact else CIDOC_DIRECT,
    }


@lru_cache(maxsize=1)
def _families_doc() -> Dict[str, Any]:
    path = files("s3dgraphy") / "JSON_config" / "cidoc_registry" / "families.json"
    return json.loads(path.read_text(encoding="utf-8"))


def families() -> List[Dict[str, Any]]:
    """The declared families (``cidoc_registry/families.json``), in order:
    ``{id, anchors, label: {en, it}, note: {en, it}}``. The family is what a class
    without an EM type is drawn with (its generic glyph, MICRO-PT66) and how a
    picker groups the registry (MICRO-PT65)."""
    return [dict(f) for f in _families_doc()["families"]]


def family_of(term: Optional[str]) -> Optional[str]:
    """The family id of a class (``crm:E74_Group`` → ``actor``), as the registry
    declares it; ``None`` for a term that is not a class of the registry."""
    entry = lookup(term)
    if not entry or entry["kind"] != "class":
        return None
    return entry.get("family") or "entity"


def classes_of_family(family: str) -> List[str]:
    return [c for c, e in _index()["terms"].items()
            if e["kind"] == "class" and e.get("family") == family]


def classes(prefix: Optional[str] = None) -> List[str]:
    """Every class of the registry (or of one ontology), compact names."""
    return [c for c, e in _index()["terms"].items()
            if e["kind"] == "class" and (prefix is None or e["prefix"] == prefix)]


def properties(prefix: Optional[str] = None) -> List[str]:
    return [c for c, e in _index()["terms"].items()
            if e["kind"] == "property" and (prefix is None or e["prefix"] == prefix)]


def coverage() -> Dict[str, Dict[str, int]]:
    """``{prefix: {classes, with_em_type}}`` — how much of each ontology the EM
    datamodel implements with a node type (the measure of 10 July 2026)."""
    claims = _em_claims()
    out = {}
    for prefix in PREFIXES:
        names = classes(prefix)
        out[prefix] = {"classes": len(names),
                       "with_em_type": sum(1 for c in names if claims.get(c))}
    return out


#: prefixes a datamodel ``cidoc`` may carry that are NOT this family: they are
#: other ontologies (PROV-O, CRMem…) and the registry says nothing of them.
#: HDT-O left this list with MICRO-PT75: it is a family of the registry.
OTHER_ONTOLOGIES = ("prov", "em", "geo", "oa", "s3d", "skos", "dcterms")


#: the datamodel fields that BECOME an IRI of the projection
AUDITED_FIELDS = ("cidoc", "extension_mapping")


def audit_datamodel() -> List[Dict[str, Any]]:
    """Every ``cidoc`` (and ``extension_mapping``) the node and connections datamodels declare, each with
    its verdict against the registry:

    * ``ok`` — declared by the official RDFS (``compact`` says which term);
    * ``dead`` — written as a CIDOC-family term the RDFS do not declare;
    * ``other_ontology`` — HDT-O, PROV-O, CRMem…: not this registry's business;
    * ``pattern`` — prose describing a composition (``P2_has_type → E55 Type``),
      never one IRI;
    * ``empty`` — no class or property (an edge mapped through an extension).
    """
    from .mappings.authoring import _load as _dm
    out: List[Dict[str, Any]] = []
    for filename in ("s3Dgraphy_node_datamodel.json",
                     "s3Dgraphy_connections_datamodel.json"):
        def walk(node: Any, path: str) -> None:
            if isinstance(node, dict):
                for key, value in node.items():
                    if key in AUDITED_FIELDS and isinstance(value, (str, type(None))):
                        out.append(_verdict(filename, f"{path}/{key}", value))
                    elif not str(key).startswith("_"):
                        walk(value, f"{path}/{key}")
            elif isinstance(node, list):
                for i, value in enumerate(node):
                    walk(value, f"{path}[{i}]")
        walk(_dm(filename), "")
    return out


def _verdict(filename: str, path: str, value: Any) -> Dict[str, Any]:
    text = str(value or "").strip()
    row = {"file": filename, "path": path, "value": text}
    if path.endswith("/extension_mapping") and "(" in text:
        # the legacy parenthesised reverse label, «AP4_produced_surface
        # (was_surface_produced_by)»: the exporter reads what precedes it
        text = text.split("(", 1)[0].strip()
    if not text or text == "None":
        return dict(row, status="empty")
    if "→" in text or "->" in text or " + " in text:
        return dict(row, status="pattern")
    if ":" in text and text.split(":", 1)[0].lower() in OTHER_ONTOLOGIES:
        return dict(row, status="other_ontology")
    compact = resolve(text)
    if compact:
        return dict(row, status="ok", compact=compact)
    return dict(row, status="dead")
