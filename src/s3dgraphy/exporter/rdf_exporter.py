"""
RDF Exporter for s3Dgraphy graphs.

Serializes s3Dgraphy graphs to RDF (Turtle, N-Triples, JSON-LD, RDF/XML)
using the CIDOC-CRM + HDT-O + EM ontology declared in companion files:

  * em.ttl              — Extended Matrix ontology (em: classes & properties)
  * hdto_extension.ttl  — HDT-O containment / granularity properties

Three driving datamodels are read at construction time as the single
source of truth — no class/edge/qualia type is hard-coded here:

  * s3Dgraphy_node_datamodel.json
      → class → IRI mapping via em_extension.uri (preferred) or mapping.cidoc.
        Multi-typing via em_extension.subclass_of (emitted as additional
        rdf:type triples so a CRM-only reader still sees the CRM superclasses).

  * s3Dgraphy_connections_datamodel.json
      → edge_type → predicate IRI.
        AP11_has_physical_relation_to discrimination via type_tag → em:abuts /
        em:cuts / em:fills / em:overlies / em:bondedTo / em:physicallyEquals
        subproperties (SPARQL-friendly: queries can be specific or fall
        back to AP11 via subproperty inference).
        Deprecated edges (deprecated: true) are skipped on write — see
        has_timebranch which is canonicalised to is_in_timebranch.

  * em_qualia_types.json
      → PropertyNode conditional mapping: a property's CIDOC class is
        looked up by property_type (height → E54_Dimension, color → E55_Type,
        aesthetic_value → crminf:I4_Proposition_Set, etc.).

Named-graph wrapping:
  Each s3Dgraphy Graph is serialized into its own named graph IRI of the
  form <base>/graph/<graph_id>, anchored by an em:EMGraph triple plus the
  graph-level metadata (default author, license).

Author:  Emanuel Demetrescu
Version: 1.6.0 — initial RDF export pipeline
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    from rdflib import ConjunctiveGraph, Literal, Namespace, URIRef
    from rdflib.namespace import DCTERMS, OWL, PROV, RDF, RDFS, SKOS, XSD
except ImportError as _e:  # pragma: no cover
    raise ImportError(
        "RDFExporter requires rdflib. Install with: pip install rdflib"
    ) from _e

from .. import foreign
from ..graph import Graph as S3DGraph
from ..multigraph.multigraph import get_all_graph_ids, get_graph
from .rdf_genesis import PROPOSED_UNITS, SEQUENCE, write_embedding, write_same_object, write_sequence
from .rdf_geometry import emit_wkt
from .report import ExportReport
from ..editorial import is_model, is_revision, only_created


# ─────────────────────────────────────────────────────────────────────────────
# Namespaces
# ─────────────────────────────────────────────────────────────────────────────

EM         = Namespace("https://w3id.org/em/ontology#")
# The library's own minted terms (qualia, units) — under the REGISTERED space
# w3id.org/extendedmatrix (MICRO specifica em.json, 24 Oct 2026). Until then
# they were minted under w3id.org/em/s3dgraphy#, which w3id never registered:
# the readers accept that one as an alias (S3D_LEGACY), and the /em alias PR
# prepared in spec/em-json/w3id-alias-em/ makes the old IRIs resolve too.
S3D        = Namespace("https://w3id.org/extendedmatrix/s3dgraphy#")
S3D_LEGACY = (Namespace("https://w3id.org/em/s3dgraphy#"),)
CRM        = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
CRMINF     = Namespace("http://www.cidoc-crm.org/extensions/crminf/")
CRMARCHAEO = Namespace("http://www.cidoc-crm.org/extensions/crmarchaeo/")
CRMDIG     = Namespace("http://www.cidoc-crm.org/extensions/crmdig/")
CRMGEO     = Namespace("http://www.cidoc-crm.org/extensions/crmgeo/")
# CRMsci: the observation with a negative outcome, the −UT of the Landscape
# Graph (node datamodel 1.6.41, NegativeTopographicUnitNode → S4 Observation).
CRMSCI     = Namespace("http://www.cidoc-crm.org/extensions/crmsci/")
HDTO       = Namespace("http://ontology.culturalheritagecloud.eu/hdto/")
# MICRO-PT77 (E.D., 19 Dec 2026): HDT-O 1.1 at its repository HEAD 9f30508. The
# FORTH namespace written until 1.6.0.dev202 is READ as an alias (rdf_importer):
# an old file opens, and is written back with the new one.
HDTO_LEGACY = (Namespace("http://isl.ics.forth.gr/ontology/echoes/"),)
# The Narrative Ontology of dlnarratives.eu (MICRO-PT77): the range of HDT-O's
# HP2 has story (dln:Narrative) and the ends of HP4 narrates.
DLN        = Namespace("https://dlnarratives.eu/ontology#")
# W3C Web Annotation: only the quote of a passage uses it (oa:TextQuoteSelector
# + oa:exact) — the one piece of a reading's place with no fragment-string form.
OA         = Namespace("http://www.w3.org/ns/oa#")
# QUDT units: the E58 Measurement Unit a measured length points at (P91).
QUDT_UNIT  = Namespace("http://qudt.org/vocab/unit/")
# GeoSPARQL 1.1: the vertices of a 3D reading (node datamodel 1.6.15) leave as
# one geo:wktLiteral on <region>/geometry — see geometry/wkt.py.
GEO        = Namespace("http://www.opengis.net/ont/geosparql#")

#: The units a measure is written in (length, area, volume) → the QUDT unit IRI. A unit not in
#: this table is minted as `s3d:unit_<u>` rather than dropped or guessed at.
MEASURE_UNIT_IRI: Dict[str, URIRef] = {
    "m":  QUDT_UNIT.M,
    "cm": QUDT_UNIT.CentiM,
    "mm": QUDT_UNIT.MilliM,
    "km": QUDT_UNIT.KiloM,
    # 1.6.50: the area of a surface (unit², QUDT's own names)
    "m2":  QUDT_UNIT.M2,
    "cm2": QUDT_UNIT.CentiM2,
    "mm2": QUDT_UNIT.MilliM2,
    "km2": QUDT_UNIT.KiloM2,
    # MICRO-SMK5: the volume of a quale (unit³) and the feet, QUDT's own names
    # (checked on http://qudt.org/vocab/unit/ on 1 Jan 2027); before they
    # left as s3d:unit_m3, s3d:unit_ft…, the label (the unit written) is the same
    "m3":  QUDT_UNIT.M3,
    "cm3": QUDT_UNIT.CentiM3,
    "mm3": QUDT_UNIT.MilliM3,
    "ft":  QUDT_UNIT.FT,
    "ft2": QUDT_UNIT.FT2,
    "ft3": QUDT_UNIT.FT3,
    # MICRO-SMK6: litres and millilitres, the other volumes of the qualia
    # (names checked on the same vocabulary on 2 Jan 2027)
    "l":  QUDT_UNIT.L,
    "ml": QUDT_UNIT.MilliL,
}

DEFAULT_BASE_URI = "https://w3id.org/em/id/"

PREFIX_MAP: Dict[str, Namespace] = {
    "em":         EM,
    "s3d":        S3D,
    "crm":        CRM,
    "crminf":     CRMINF,
    "crmarchaeo": CRMARCHAEO,
    "crmdig":     CRMDIG,
    "crmgeo":     CRMGEO,
    "crmsci":     CRMSCI,
    "hdto":       HDTO,
    "dln":        DLN,
    "oa":         OA,
    "geo":        GEO,
    "prov":       PROV,
    "dcterms":    DCTERMS,
    "skos":       Namespace(str(SKOS)),
    "rdfs":       Namespace(str(RDFS)),
    "owl":        Namespace(str(OWL)),
    "xsd":        Namespace(str(XSD)),
}

# authority_ref `match` strength → RDF predicate (E.D.: concept alignment via
# SKOS; owl:sameAs ONLY for a human-confirmed identity, NEVER for a ranked or
# uncertain candidate; unqualified default = skos:closeMatch).
AUTHORITY_MATCH_PREDICATE: Dict[str, URIRef] = {
    "exact":    SKOS.exactMatch,
    "close":    SKOS.closeMatch,
    "broad":    SKOS.broadMatch,
    "narrow":   SKOS.narrowMatch,
    "related":  SKOS.relatedMatch,
    "sameAs":   OWL.sameAs,
    "identity": OWL.sameAs,
}
DEFAULT_AUTHORITY_PREDICATE: URIRef = SKOS.closeMatch


# ─────────────────────────────────────────────────────────────────────────────
# IRI resolution helpers
# ─────────────────────────────────────────────────────────────────────────────

def _iri_local(text: str) -> str:
    """Slugify a free-text label into a safe IRI local part.

    Property/qualia types are user text (e.g. ``"max level"``,
    ``"Shape; dimensions"``); minted verbatim they yield IRIs with spaces or
    ``;`` that rdflib refuses to serialize as Turtle. Keep [A-Za-z0-9_.-],
    collapse every other run to a single ``_``, and trim. Deterministic, so
    equal inputs still mint the same IRI (intra-graph joins hold).
    """
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(text)).strip("_")
    return slug or "unknown"


#: the characters an IRI may not hold (RFC 3987: space, < > " { } | \\ ^ `)
_IRI_FORBIDDEN = set(' <>"{}|\\^`')


def iri_segment(text: str) -> str:
    """A graph id as a segment of an IRI (MICRO-PT79): the characters an IRI
    may not hold are percent-encoded, every other one is kept (letters with
    accents, Greek, Arabic are IRI characters). A pyArchInit site is the id of
    its graph («Scavo archeologico»), and rdflib refused to serialize it. An
    id that was already valid is unchanged; the importer decodes it
    (``RDFImporter._graph_id_from_iri``)."""
    from urllib.parse import quote
    return "".join(quote(c, safe="") if c in _IRI_FORBIDDEN or c == "%" else c
                   for c in str(text))


def _in_domain(ctx, subject, predicate: Optional[str]) -> bool:
    """MICRO-PT85 · ``subject`` (already typed in ``ctx``) falls within the
    domain the CIDOC registry gives ``predicate``: one of its rdf:type is the
    domain class or a subclass of it. A predicate the registry does not know,
    or one without a declared domain, is not checked (True)."""
    from .. import cidoc_registry as _reg
    pred = _reg.resolve(predicate) if predicate else None
    if not pred:
        return True
    domains = _reg.domain_of(pred)
    if not domains:
        return True
    for t in ctx.objects(subject, RDF.type):
        cls = _reg.resolve(str(t))
        if cls and any(_reg.is_a(cls, d) for d in domains):
            return True
    return False


def _in_range(ctx, obj, predicate: str) -> bool:
    """MICRO-COL7 · ``obj`` (already typed in ``ctx``) falls within the range the
    CIDOC registry gives ``predicate``. False when the registry does not say."""
    from .. import cidoc_registry as _reg
    pred = _reg.resolve(predicate)
    classes = {_reg.resolve(str(t)) for t in ctx.objects(obj, RDF.type)} - {None}
    return bool(pred) and any(_reg.is_a(c, r) for c in classes for r in _reg.range_of(pred))


def _concept_iri(iri: str) -> URIRef:
    """A term's own IRI, with what an IRI may not hold percent-encoded."""
    from urllib.parse import quote
    return URIRef("".join(quote(c, safe="") if c in _IRI_FORBIDDEN else c for c in iri))


def _term_iri_of(node, g) -> Optional[URIRef]:
    """The IRI of the term of a PropertyNode (:func:`s3dgraphy.terms.term_of`:
    its ``crm:P2_has_type``, or the ``data.concept`` of a graph not converted), or
    None — a word is not a concept."""
    from ..terms import term_of
    concept = (term_of(node, g) or {}).get("concept") or ""
    return _concept_iri(concept) if concept.startswith(("http://", "https://")) else None


def _resolve_prefixed(name: Optional[str]) -> Optional[URIRef]:
    """
    Resolve 'prefix:LocalName' or a bare CRM code (e.g. 'A2_Stratigraphic_Volume_Unit',
    'P67_refers_to') to a URIRef using PREFIX_MAP.

    Heuristics for un-prefixed codes (legacy datamodel fields):
        A<digit> → crmarchaeo;   I<digit> → crminf;   D<digit> → crmdig;
        SP / Q / OA prefixes → crmgeo;
        E<digit> / P<digit>   → crm core.

    Returns None for empty, non-string or unrecognised input.
    """
    if not name or not isinstance(name, str):
        return None
    name = name.strip()
    if not name:
        return None

    # Explicit prefix
    if ":" in name and not name.startswith(("http://", "https://")):
        prefix, local = name.split(":", 1)
        ns = PREFIX_MAP.get(prefix)
        return ns[local] if ns else None

    # Absolute URI passthrough
    if name.startswith(("http://", "https://")):
        return URIRef(name)

    # Datamodel uses human strings like "A2 Stratigraphic Volume Unit" —
    # the canonical CRM URI joins the code and the label with underscores
    # ("crmarchaeo:A2_Stratigraphic_Volume_Unit"). Normalise spaces so both
    # "E54 Dimension" and "E54_Dimension" resolve identically.
    full = name.replace(" ", "_")
    code = full.split("_")[0]

    # CRMarchaeo PROPERTIES are AP<n>, not A<n> — A<n> are its classes. The
    # heuristic below reads two characters and requires the second to be a
    # digit, so every AP code fell through to None and the extension predicate
    # was silently never emitted: 26 of the 47 declared extension_mappings,
    # AP28/AP4/AP22/AP12 among them. Verified against the CRMarchaeo v2.1.1
    # declaration (AP1–AP32).
    if len(code) >= 3 and code[:2] == "AP" and code[2].isdigit():
        return CRMARCHAEO[full]

    head = code[:2]
    if len(head) >= 2 and head[1].isdigit():
        first = head[0]
        if first == "A":
            return CRMARCHAEO[full]
        if first == "I":
            return CRMINF[full]
        if first == "D":
            return CRMDIG[full]
        # NOT resolved here, deliberately: CRMdig L<n> and CRMinf J<n> — the
        # property letters of those two extensions, as against their class
        # letters D<n> and I<n>. They exist (CRMdig v5.0, CRMinf v1.0) and the
        # datamodel declares four of them, but J7 is already claimed by the
        # inference apparatus: the importer lists it in ARTEFACT_PREDICATES as
        # part of the belief skeleton. Emitting it as `extracted_from`'s
        # signature makes the importer discard the triple and the edge is lost
        # on the return leg — measured, 11 round-trip tests. The collision is
        # real and needs a decision about which reading of J7 wins, not a
        # widened heuristic.
        if first in ("E", "P"):
            return CRM[full]
    if code[:2] in ("SP", "OA") or code[:1] == "Q":
        return CRMGEO[full]
    return None


# ─────────────────────────────────────────────────────────────────────────────
# AP11 type_tag → em: subproperty (CRMarchaeo physical relation discrimination)
# ─────────────────────────────────────────────────────────────────────────────

def ap11_subprops(connections_datamodel: Dict[str, Any]) -> Dict[str, URIRef]:
    """``type_tag`` → ``em:`` subproperty, read from the connections datamodel.

    Every edge of the AP11 family declares both in its ``mapping``
    (``"type_tag": "bonded to"``, ``"subproperty": "em:bondedTo"``, connections
    1.6.32). Two spellings of one relation share a subproperty, so the table
    has fewer values than keys. A tag without a subproperty is left out: the
    edge still leaves as the generic AP11.
    """
    out: Dict[str, URIRef] = {}
    for entry in (connections_datamodel.get("edge_types") or {}).values():
        mapping = (entry or {}).get("mapping") or {}
        tag, sub = mapping.get("type_tag"), mapping.get("subproperty")
        if tag and isinstance(sub, str) and sub.startswith("em:"):
            out.setdefault(tag, EM[sub[len("em:"):]])
    return out


with open(Path(__file__).parent.parent / "JSON_config" / "s3Dgraphy_connections_datamodel.json",
          encoding="utf-8") as _fh:
    #: Until connections 1.6.31 this was a list of its own, here; now the
    #: datamodel holds the pairing and this is read from it once.
    AP11_SUBPROPS: Dict[str, URIRef] = ap11_subprops(json.load(_fh))


# ─────────────────────────────────────────────────────────────────────────────
# Datamodel loader (caches the three JSON datamodels)
# ─────────────────────────────────────────────────────────────────────────────

class _Datamodel:
    """Reads and indexes the three JSON datamodels once per exporter instance."""

    def __init__(self, config_dir: Optional[Path] = None):
        if config_dir is None:
            config_dir = Path(__file__).parent.parent / "JSON_config"
        self.config_dir = Path(config_dir)

        self.node_datamodel        = self._load_json("s3Dgraphy_node_datamodel.json")
        self.connections_datamodel = self._load_json("s3Dgraphy_connections_datamodel.json")
        self.qualia_types          = self._load_json("em_qualia_types.json")

        self._node_class_index: Dict[str, Dict[str, Any]] = {}
        self._build_node_class_index(self.node_datamodel)

        self._qualia_class_index: Dict[str, str] = {}
        #: MICRO-PT104 · a property NAME the qualia file reads as a quale
        #: (em_qualia_types property_names.<name>.quale: esistenza → existence,
        #: material → material_type), lower case → the quale id. The class of
        #: the quale is given to the alias too (get_qualia_crm_iri, qualia_class)
        self._qualia_aliases: Dict[str, str] = {}
        #: the qualia whose value is text in a natural language (em_qualia_types
        #: `natural_language: true`), read by is_natural_language
        self._qualia_natural_language: set = set()
        #: quale id → the fields of an OBJECT value that are natural language
        #: (dev27: attribution.note) — the object is not text, its note is
        self._qualia_natural_language_fields: Dict[str, Tuple[str, ...]] = {}
        self._qualia_unit_predicates: Dict[str, Tuple[str, str]] = {}
        #: quale id → the projection of the condition it was READ in
        #: (``reading_condition.rdf``, qualia 1.6.22: color moist / dry)
        self.reading_condition_rdf: Dict[str, Dict[str, Any]] = {}
        #: MICRO-PT79 · quale id → its projection as a CONDITION STATE of the
        #: unit (``condition_state.rdf``, qualia 1.6.30: conservation_state →
        #: E3 by P44, typed by its term)
        self.condition_state_rdf: Dict[str, Dict[str, Any]] = {}
        #: MICRO-PT84 · the TERM of a controlled field (qualia 1.6.33,
        #: metadata.term_rule): quale id → {from_property, term_class,
        #: unit_predicate?, unit_class?} for every controlled quale the rule
        #: does not leave to a rule of its own (type, layer_nature,
        #: conservation_state)
        self.term_rdf: Dict[str, Dict[str, Any]] = {}
        self._build_qualia_index(self.qualia_types)
        #: MICRO-LG4 · a PROPERTY NAME (not a quale) that declares its own
        #: projection (em_qualia_types property_names.<name>.rdf): obliteration
        #: (MICRO-LG6; visibility before) → crm:E3_Condition_State reached
        #: from the unit by P44
        self.property_name_rdf: Dict[str, Dict[str, Any]] = {
            name: spec["rdf"]
            for name, spec in (self.qualia_types.get("property_names") or {}).items()
            if not name.startswith("_") and isinstance(spec, dict) and isinstance(spec.get("rdf"), dict)}

        #: reverse edge name → canonical edge name. The connections datamodel
        #: declares `reverse` on every non-symmetric canonical but keys the
        #: dictionary by the CANONICAL name only, so a graph holding an
        #: `is_before` edge finds nothing here unless we index the other
        #: direction ourselves. See resolve_edge_direction().
        self._reverse_of: Dict[str, str] = {}
        for _canon, _entry in (self.connections_datamodel.get("edge_types") or {}).items():
            _rev = (_entry or {}).get("reverse") or {}
            _rev_name = _rev.get("name")
            if _rev_name:
                self._reverse_of[_rev_name] = _canon

    def _load_json(self, name: str) -> Dict[str, Any]:
        path = self.config_dir / name
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def _build_node_class_index(self, node: Any) -> None:
        """Recursive descent collecting every entry with a 'class' field."""
        if isinstance(node, dict):
            cls = node.get("class")
            if isinstance(cls, str):
                self._node_class_index[cls] = node
            for v in node.values():
                self._build_node_class_index(v)
        elif isinstance(node, list):
            for item in node:
                self._build_node_class_index(item)

    def _build_qualia_index(self, qualia_doc: Dict[str, Any]) -> None:
        for alias, entry in (qualia_doc.get("property_names") or {}).items():
            if isinstance(entry, dict) and entry.get("quale"):
                self._qualia_aliases[str(alias).lower()] = str(entry["quale"])
        for cat in qualia_doc.get("qualia_categories", []):
            for sub in (cat.get("subcategories") or {}).values():
                for q in sub.get("qualia", []) or []:
                    qid = q.get("id")
                    mappings = q.get("mappings") or {}
                    crm_class = mappings.get("cidoc_crm")
                    if qid and crm_class:
                        self._qualia_class_index[qid] = crm_class
                    if qid and q.get("natural_language") is True:
                        self._qualia_natural_language.add(qid)
                    fields = q.get("natural_language_fields")
                    if qid and isinstance(fields, list):
                        self._qualia_natural_language_fields[qid] = tuple(
                            str(f) for f in fields)
                    # A1 · a quale that ALSO says something of its unit with a
                    # predicate of its own (alternative_label: the unit is
                    # identified by the label, P1, and the label is its
                    # skos:altLabel)
                    if qid and mappings.get("unit_predicate"):
                        self._qualia_unit_predicates[qid] = (
                            str(mappings["unit_predicate"]),
                            str(mappings.get("skos") or ""))
                    # 1.6.22 · a quale READ IN A CONDITION (color: moist, dry)
                    rc = q.get("reading_condition")
                    if qid and isinstance(rc, dict) and isinstance(rc.get("rdf"), dict):
                        self.reading_condition_rdf[qid] = rc["rdf"]
                    # MICRO-PT79 · a quale that IS a condition state of its unit
                    cs = q.get("condition_state")
                    if qid and isinstance(cs, dict) and isinstance(cs.get("rdf"), dict):
                        self.condition_state_rdf[qid] = cs["rdf"]
                    # MICRO-PT84 · the term of a controlled field (term_rule)
                    rule = (qualia_doc.get("metadata") or {}).get("term_rule") or {}
                    rrdf = rule.get("rdf") or {}
                    if (qid and rrdf
                            and str(q.get("data_type") or "").startswith(
                                str(rule.get("applies_to") or "controlled_vocabulary"))
                            and qid not in (rule.get("not_for") or [])):
                        entry = {"from_property": rrdf.get("from_property"),
                                 "term_class": rrdf.get("term_class")}
                        if mappings.get("term_unit_predicate"):
                            entry["unit_predicate"] = mappings["term_unit_predicate"]
                            entry["term_class"] = (mappings.get("term_class")
                                                   or entry["term_class"])
                        self.term_rdf[qid] = entry

    # ─── public lookups ─────────────────────────────────────────────────────

    def get_node_primary_iri(self, class_name: str) -> Optional[URIRef]:
        """em_extension.uri preferred; falls back to mapping.cidoc."""
        entry = self._node_class_index.get(class_name)
        if not entry:
            return None
        ext = entry.get("em_extension") or {}
        uri = ext.get("uri")
        if uri:
            resolved = _resolve_prefixed(uri)
            if resolved:
                return resolved
        mapping = entry.get("mapping") or {}
        return _resolve_prefixed(mapping.get("cidoc"))

    def get_node_superclasses(self, class_name: str) -> List[URIRef]:
        """All em_extension.subclass_of IRIs (multi-typing)."""
        entry = self._node_class_index.get(class_name)
        if not entry:
            return []
        ext = entry.get("em_extension") or {}
        result: List[URIRef] = []
        for sc in ext.get("subclass_of", []) or []:
            iri = _resolve_prefixed(sc)
            if iri is not None:
                result.append(iri)
        return result

    def get_value_class(self, class_name: str, node: Any) -> List[URIRef]:
        """The CRM class a node takes from its DECLARED TYPE, and that class's
        superclasses (node datamodel 1.6.74, MICRO-PT54): for a class with a
        field that declares ``mapping.cidoc_by_value`` (the scale of a work),
        the value's class when it declares one, else the class's own
        ``mapping.cidoc`` (the default: E24 for a work). It REPLACES the class
        of the type: em:FunctionalUnit is only an E18, so a territory is an
        E27 Site and never also an E24. Empty for every other class."""
        from ..utils.utils import class_by_value_specs, get_value_class_mapping
        entry = self._node_class_index.get(class_name)
        if not entry or not class_by_value_specs(entry):
            return []
        mapping = (get_value_class_mapping(entry, getattr(node, "data", None))
                   or {"cidoc": (entry.get("mapping") or {}).get("cidoc")})
        result: List[URIRef] = []
        for name in [mapping.get("cidoc")] + list(mapping.get("subclass_of") or []):
            iri = _resolve_prefixed(name)
            if iri is not None and iri not in result:
                result.append(iri)
        return result

    def get_relation_classes(self, class_name: str, graph: Any, node: Any) -> List[URIRef]:
        """The classes a node takes from a RELATION it has (node datamodel
        1.6.82, ``mapping.cidoc_by_relation``, MICRO-PT77): an HC3 that was
        produced is also a crm:E22 Human-Made Object. Added to the type's
        classes, never in place of them. Empty for every other class."""
        from ..utils.utils import relation_classes
        entry = None
        for base in getattr(type(node), "__mro__", ()):
            entry = self._node_class_index.get(base.__name__)
            if entry and (entry.get("mapping") or {}).get("cidoc_by_relation"):
                break
            entry = None
        out: List[URIRef] = []
        for name in relation_classes(entry, graph, node):
            iri = _resolve_prefixed(name)
            if iri is not None and iri not in out:
                out.append(iri)
        return out

    def get_value_class_iris(self, class_name: str) -> List[URIRef]:
        """Every IRI :meth:`get_value_class` may write for ``class_name`` (the
        default and each value's class with its superclasses): for a reader,
        types that say the class of the node and never another node type."""
        from ..utils.utils import class_by_value_specs
        entry = self._node_class_index.get(class_name)
        specs = class_by_value_specs(entry)
        if not specs:
            return []
        names = [(entry.get("mapping") or {}).get("cidoc")]
        for by_value in specs.values():
            for m in by_value.values():
                names += [m.get("cidoc")] + list(m.get("subclass_of") or [])
        out: List[URIRef] = []
        for name in names:
            iri = _resolve_prefixed(name)
            if iri is not None and iri not in out:
                out.append(iri)
        return out

    def get_value_superclasses(self, class_name: str, node: Any) -> List[URIRef]:
        """The classes a node takes from the VALUE of one of its fields.

        A field may declare ``mapping.subclass_of_by_value`` — the same form as
        ``em_extension.subclass_of``, per value: a StudyNode whose
        ``study_kind`` is ``stratigraphic_excavation`` is also a
        crmarchaeo:A9_Archaeological_Excavation (MICRO lo studio usabile,
        E.D. 10 Oct 2026). Any other value adds nothing."""
        entry = self._node_class_index.get(class_name)
        if not entry:
            return []
        data = getattr(node, "data", None)
        if not isinstance(data, dict):
            return []
        result: List[URIRef] = []
        for field, spec in (entry.get("fields") or {}).items():
            by_value = ((spec or {}).get("mapping") or {}).get("subclass_of_by_value")
            if not isinstance(by_value, dict):
                continue
            for sc in by_value.get(data.get(field)) or []:
                iri = _resolve_prefixed(sc)
                if iri is not None and iri not in result:
                    result.append(iri)
        return result

    def resolve_edge_direction(self, edge_type: str) -> Tuple[str, bool]:
        """``edge_type`` → ``(canonical_name, inverted)``.

        RDF has no reading direction: `A is_after B` and `B is_before A` state
        the same fact, and a triple store should not be able to tell which way
        the author happened to draw it. So a reverse edge resolves to its
        canonical name with ``inverted=True``, and the caller swaps subject and
        object. Every stratigraphic relation then leaves in one shape, and a
        SPARQL query written against the canonical predicate finds all of them.

        An unknown or already-canonical name comes back unchanged with
        ``inverted=False``.
        """
        canon = self._reverse_of.get(edge_type)
        drawn_reversed = canon is not None
        canonical = canon if drawn_reversed else edge_type

        # A mapping may itself run against the edge. `is_after` points from the
        # more recent unit to the more ancient one, while P120/AP28 put the
        # EARLIER entity in the subject position — so emitting source-first
        # states the sequence backwards. The datamodel declares this with
        # `mapping.rdf_subject: "target"` rather than the exporter knowing it
        # about one edge by name, because the next mapping with the same shape
        # should be a data change, not a code change.
        mapping_inverts = self.mapping_inverts(canonical)

        # The two inversions compose: an edge drawn the reverse way, under a
        # mapping that itself inverts, comes out the right way round. So
        # `A is_after B` and `B is_before A` land on the same correct triple.
        return canonical, (drawn_reversed != mapping_inverts)

    def mapping_inverts(self, canonical: str) -> bool:
        """Does the CORE predicate of this canonical edge put its target first?

        Only the core (`mapping.cidoc`). An extension predicate is declared in
        em.ttl with the edge's own direction, so it never inverts: is_after goes
        out as <earlier> AP28 <later> (rdf_subject target). has_sub_epoch no
        longer inverts (connections 1.6.83): <parent> crm:P10i_contains <sub>
        beside <parent> em:hasSubEpoch <sub>."""
        entry = (self.connections_datamodel.get("edge_types") or {}).get(canonical) or {}
        return (entry.get("mapping") or {}).get("rdf_subject") == "target"

    def get_edge_mapping(self, edge_type: str) -> Tuple[Optional[URIRef], Optional[URIRef], Optional[str], bool]:
        """
        Returns (predicate_iri, extension_iri, type_tag, deprecated).

        predicate_iri  — the core predicate from mapping.cidoc.
        extension_iri  — the resolved mapping.extension_mapping predicate
                         (e.g. em:hasVisualReference, em:survivesInEpoch),
                         or None when absent/unresolvable. The caller emits
                         BOTH, generalising the AP11 dual-emission pattern:
                         specific em: subproperty for expressive SPARQL,
                         generic CRM predicate for CRM-only readers.
        type_tag is set for the AP11 family — caller resolves the specific
        subproperty via AP11_SUBPROPS. deprecated edges should be skipped on
        write (already canonicalised aliases like has_timebranch).
        """
        edges = self.connections_datamodel.get("edge_types", {})
        canonical, _inverted = self.resolve_edge_direction(edge_type)
        entry = edges.get(canonical) or {}
        if not entry:
            return None, None, None, False
        deprecated = bool(entry.get("deprecated"))
        mapping = entry.get("mapping") or {}
        type_tag = mapping.get("type_tag")
        cidoc = mapping.get("cidoc")
        # extension_mapping may carry a legacy parenthesised reverse label,
        # e.g. "AP13_has_stratigraphic_relation_to (is_stratigraphic_relation_of)"
        # — strip it before resolution.
        ext_raw = mapping.get("extension_mapping")
        if isinstance(ext_raw, str) and "(" in ext_raw:
            ext_raw = ext_raw.split("(", 1)[0].strip()
        ext_iri = _resolve_prefixed(ext_raw)
        # AP11 family: prefer the generic AP11 predicate; caller adds subproperty.
        if type_tag:
            return CRMARCHAEO.AP11_has_physical_relation_to, None, type_tag, deprecated
        return _resolve_prefixed(cidoc), ext_iri, None, deprecated

    def get_projection_rule(self, edge_type: str
                            ) -> Tuple[Optional[Dict[str, Any]], bool]:
        """``(mapping.projection_when, drawn_reversed)`` of an edge: the rule
        that replaces the edge's predicate when its RECENT end is of a given
        class (is_after from a BR, connections 1.6.45), and whether the edge
        was drawn with the reverse name (``is_before``: the recent end is then
        its target). ``(None, …)`` when the edge declares none."""
        canon = self._reverse_of.get(edge_type)
        drawn_reversed = canon is not None
        entry = (self.connections_datamodel.get("edge_types") or {}).get(
            canon if drawn_reversed else edge_type) or {}
        rule = (entry.get("mapping") or {}).get("projection_when")
        return (rule if isinstance(rule, dict) else None), drawn_reversed

    def get_extension_guard(self, edge_type: str) -> Optional[List[str]]:
        """Target node classes the declared extension predicate is valid for.

        An extension predicate can be NARROWER than the core one it sits
        beside. `is_part_of` projects to P46i for whatever makes its container,
        and CRMarchaeo's AP21i (a find inside a US, MICRO-CFP1) ranges strictly
        over A2 Stratigraphic Volume Unit — which here is only `StratigraphicUnit`: USD and the virtual units map
        to A8, VSF to E89/E19, a FunctionalUnit to E24. Emitted at those
        targets, AP21i would be range-inconsistent, so the datamodel declares
        `mapping.extension_when.target_node_class` and the exporter honours it.

        The guard lives in the data, not in a name this function knows, because
        the next narrower extension should be a datamodel change and not a code
        change — the same reason `mapping.rdf_subject` exists.

        Returns None when no guard is declared, meaning no restriction.
        """
        classes = (self.get_extension_condition(edge_type) or {}).get("target_node_class")
        return list(classes) if classes else None

    def get_core_condition(self, edge_type: str) -> Optional[Dict[str, Any]]:
        """``mapping.cidoc_when`` of an edge (connections 1.6.77, MICRO-PT77):
        when the CORE predicate (``mapping.cidoc``) is written.
        ``target_qualia_class``: has_property gives crm:P43_has_dimension only
        towards a quale whose class (em_qualia_types ``mappings.cidoc_crm``) is
        one of these. ``unless_extension`` (connections 1.6.103, MICRO-CFP1):
        the core is left out if and only if the extension goes out on the same
        edge — is_part_of: a find inside a US is contained in it (AP21i), all
        the rest is part of it (P46i). ``on_event_of`` (connections 1.6.105,
        MICRO-CID8): the core is never said of the source, but of the EVENT that
        put it in that position, for a source of one of these classes
        (has_first_epoch: ``<genesis> P10 <epoch>``, rdf_genesis.write_sequence);
        for any other source the extension goes out alone. None when the core predicate is
        unconditional."""
        edges = self.connections_datamodel.get("edge_types", {})
        canonical, _inv = self.resolve_edge_direction(edge_type)
        entry = edges.get(canonical) or {}
        when = (entry.get("mapping") or {}).get("cidoc_when") or {}
        out: Dict[str, Any] = {key: list(when[key]) for key in ("target_qualia_class",)
                               if when.get(key)}
        if when.get("unless_extension") is True:
            out["unless_extension"] = True
        if when.get("on_event_of"):
            out["on_event_of"] = list(when["on_event_of"])
        return out or None

    def qualia_class(self, property_type: Optional[str]) -> Optional[str]:
        """The CIDOC class a quale declares (em_qualia_types mappings.cidoc_crm)."""
        if not property_type:
            return None
        key = str(property_type)
        return (self._qualia_class_index.get(key)
                or self._qualia_class_index.get(self._qualia_aliases.get(key.lower(), "")))

    def get_extension_condition(self, edge_type: str) -> Optional[Dict[str, List[str]]]:
        """The whole ``mapping.extension_when`` of an edge: the classes the
        LOGICAL source (``source_node_class``) and target (``target_node_class``)
        must have for the extension predicate to be emitted. None when the
        extension is unconditional.

        The target guard came first (is_part_of → AP21i, 2026-09-25); the source
        guard is has_documentation → em:derivedFromDocument (connections 1.6.33),
        whose domain is the USD, the side the edge starts from. is_part_of has
        both since 1.6.103: only a find is contained in a US."""
        edges = self.connections_datamodel.get("edge_types", {})
        canonical, _inv = self.resolve_edge_direction(edge_type)
        entry = edges.get(canonical) or {}
        when = (entry.get("mapping") or {}).get("extension_when") or {}
        out = {key: list(when[key]) for key in ("source_node_class", "target_node_class")
               if when.get(key)}
        return out or None

    def get_inverse_extension(self, edge_type: str
                              ) -> Optional[Tuple[URIRef, Dict[str, List[str]]]]:
        """``mapping.inverse_extension``: a predicate that restates the edge FROM
        THE OTHER SIDE (``<target> pred <source>``), and the classes the logical
        source and target must have. is_part_of → em:reconstructsFrom (a VSF is
        reconstructed from the SF that is part of it), connections 1.6.33."""
        edges = self.connections_datamodel.get("edge_types", {})
        canonical, _inv = self.resolve_edge_direction(edge_type)
        entry = edges.get(canonical) or {}
        inverse = (entry.get("mapping") or {}).get("inverse_extension") or {}
        predicate = _resolve_prefixed(inverse.get("predicate"))
        if predicate is None:
            return None
        when = inverse.get("when") or {}
        return predicate, {key: list(when[key])
                           for key in ("source_node_class", "target_node_class")
                           if when.get(key)}

    def inverse_extension_predicates(self) -> List[URIRef]:
        """Every predicate declared as an inverse_extension — the importer skips
        them, since the edge comes back from its core predicate."""
        out = []
        for edge_type in (self.connections_datamodel.get("edge_types") or {}):
            found = self.get_inverse_extension(edge_type)
            if found is not None and found[0] not in out:
                out.append(found[0])
        return out

    def edge_predicate_declared_absent(self, edge_type: str) -> bool:
        """True when the datamodel says, in so many words, that this edge has
        no CRM predicate — `mapping.cidoc` present and empty.

        The distinction matters because the two silences are different. An edge
        type the datamodel does not know at all is an accident, and the caller's
        P130 fallback keeps it from vanishing. An edge whose `cidoc` was emptied
        DELIBERATELY (is_in_activity, 2026-09-21: neither P9i nor P129i holds
        its domain, and nothing was invented in the gap) must not be given a
        predicate by a fallback — P130_shows_features_of is a live IRI making a
        claim about shared features, which is a different false statement from
        the one that was removed.
        """
        edges = self.connections_datamodel.get("edge_types", {})
        canonical, _inv = self.resolve_edge_direction(edge_type)
        entry = edges.get(canonical) or {}
        mapping = entry.get("mapping") or {}
        return "cidoc" in mapping and not (mapping.get("cidoc") or "").strip()

    def get_node_element_rule(self, node: Any, element: str) -> Optional[Dict[str, Any]]:
        """The declaration of a NODE ELEMENT (``properties.<element>`` given as
        an object, e.g. ``StratigraphicNode.properties.definition``), inherited
        down the class hierarchy: the first class in the MRO of ``node`` (a node
        or a node class) whose datamodel entry declares it answers. A plain
        string value (``"name": "P1_is_identified_by"``) is a mapping note, not
        a declaration, and is not returned."""
        klass = node if isinstance(node, type) else type(node)
        for klass in klass.__mro__:
            entry = self._node_class_index.get(klass.__name__) or {}
            rule = (entry.get("properties") or {}).get(element)
            if isinstance(rule, dict):
                return rule
        return None

    def typed_element_rules(self, node: Any) -> Dict[str, Dict[str, Any]]:
        """The node elements of ``node`` (a node or a node class) whose value is
        a TYPE of the EM vocabulary — those declaring ``rdf.concepts`` — keyed
        by the field they are stored in (``em_json: data.<field>``), the first
        class in the MRO declaring one answering. ContinuityNode.end_reason
        (node datamodel 1.6.36) is the first."""
        klass = node if isinstance(node, type) else type(node)
        out: Dict[str, Dict[str, Any]] = {}
        for klass in klass.__mro__:
            entry = self._node_class_index.get(klass.__name__) or {}
            for name, rule in (entry.get("properties") or {}).items():
                rdf = rule.get("rdf") if isinstance(rule, dict) else None
                if not isinstance(rdf, dict) or not rdf.get("concepts"):
                    continue
                field = str(rule.get("em_json") or name).split(".", 1)[-1]
                out.setdefault(field, rule)
        return out

    def is_natural_language(self, node: Any, prop: str) -> bool:
        """Is this property of this node TEXT IN A NATURAL LANGUAGE? THE one
        answer (la lingua dei dati, 2026-09-28): the exporter tags a literal only
        when this says yes, and the importer reads a tag back only from one.

        * a node property (``description``…): the first class in the MRO of
          ``node`` (a node or a node class) whose datamodel entry declares
          ``properties.<prop>`` as an object carrying ``natural_language``
          answers. A plain string there is a mapping note and does not withdraw
          what an ancestor declared — node datamodel 1.6.19 marks
          ``Node.properties.description``, and every class inherits it.
        * the ``value`` of a PropertyNode: the quale its property_type names
          (resolved as :meth:`get_qualia_crm_iri` resolves it) carries
          ``natural_language: true`` in em_qualia_types — ``narrative_content``
          does, ``inventory_number`` (a code, though a string) does not.

        ``name`` is marked nowhere, and so is never tagged."""
        if prop == "value" and getattr(node, "node_type", None) == "property":
            ptype = getattr(node, "property_type", None)
            if not ptype or str(ptype).lower() == "string":
                ptype = getattr(node, "name", None)
            return self._qualia_key(ptype, self._qualia_natural_language) is not None
        klass = node if isinstance(node, type) else type(node)
        for klass in klass.__mro__:
            entry = self._node_class_index.get(klass.__name__) or {}
            rule = (entry.get("properties") or {}).get(prop)
            if isinstance(rule, dict) and "natural_language" in rule:
                return rule.get("natural_language") is True
        return False

    def natural_language_fields(self, property_type: Optional[str]) -> Tuple[str, ...]:
        """The fields of an object-valued quale that are text in a natural
        language (``natural_language_fields`` in em_qualia_types, dev27):
        ``("note",)`` for ``attribution``, ``()`` for the rest."""
        key = self._qualia_key(property_type, self._qualia_natural_language_fields)
        return self._qualia_natural_language_fields.get(key, ()) if key else ()

    @staticmethod
    def _qualia_key(property_type: Optional[str], index) -> Optional[str]:
        """The quale id ``property_type`` names in ``index``, with the same four
        steps as :meth:`get_qualia_crm_iri` (exact, last dotted segment,
        lowercase, lowercase last segment)."""
        if not property_type:
            return None
        text = str(property_type)
        tail = text.rsplit(".", 1)[-1]
        for key in (text, tail, text.lower(), tail.lower()):
            if key in index:
                return key
        return None

    def unit_predicate_for(self, property_type: Optional[str]):
        """``(unit_predicate, skos_predicate)`` of a quale that declares one
        (``mappings.unit_predicate``), else None."""
        if not property_type:
            return None
        return self._qualia_unit_predicates.get(property_type)

    def get_qualia_crm_iri(self, property_type: Optional[str]) -> Optional[URIRef]:
        """Resolve a property_type string to its CIDOC class IRI.

        Lookup strategy (graceful, three steps):
          1. Exact match against em_qualia_types.json `id` (e.g.
             "absolute_time_start", "height", "color").
          2. Last segment after dot — handles EM yEd convention where
             properties are labelled with a category prefix
             (e.g. "Dimension.height" → "height", "Spatial.elevation" →
             "elevation").
          3. Lowercase match — handles minor case mismatches between
             graphml labels and qualia ids (e.g. "Height" → "height").

        Returns None if no strategy matches; the caller (typically
        ``_compute_primary_iri``) falls back to the generic PropertyNode
        default mapping.
        """
        if not property_type:
            return None
        # 1) Exact match
        crm = self._qualia_class_index.get(property_type)
        if crm:
            return _resolve_prefixed(crm)
        # 2) Last segment after dot (yEd category prefix convention)
        if "." in property_type:
            tail = property_type.rsplit(".", 1)[-1]
            crm = self._qualia_class_index.get(tail)
            if crm:
                return _resolve_prefixed(crm)
        # 3) Lowercase fallback
        crm = self._qualia_class_index.get(property_type.lower())
        if crm:
            return _resolve_prefixed(crm)
        # 4) Combined: lowercase last segment
        if "." in property_type:
            tail_lower = property_type.rsplit(".", 1)[-1].lower()
            crm = self._qualia_class_index.get(tail_lower)
            if crm:
                return _resolve_prefixed(crm)
        # 5) MICRO-PT104 · a name the qualia file reads as a quale
        #    (property_names: esistenza → existence, material → material_type):
        #    the alias takes the class of its quale, as the id does
        for key in (property_type, property_type.rsplit(".", 1)[-1]):
            quale = self._qualia_aliases.get(key.lower())
            crm = self._qualia_class_index.get(quale or "")
            if crm:
                return _resolve_prefixed(crm)
        return None


def _is_existence(ptype: Any) -> bool:
    """Is this property the quale ``existence``? By its name (``existence``,
    ``Existence``, a dotted ``Paradata.existence``) or by a name the qualia
    file reads as it (``esistenza``, property_names)."""
    text = str(ptype or "")
    if text.lower().endswith("existence"):
        return True
    try:
        from ..terms import quale_of
        return quale_of(text.rsplit(".", 1)[-1]) == "existence"
    except Exception:                                  # noqa: BLE001 — no qualia file
        return False


def _narrative_authors_from_data(data: Dict[str, Any]) -> List[str]:
    """Author ids read out of a serialised narrative payload (chapters and
    blocks), for the case where the node degraded to a base ``Node``."""
    seen, out = set(), []
    for chapter in data.get("chapters") or []:
        for key in ("authored_by",):
            value = (chapter or {}).get(key)
            if value and value not in seen:
                seen.add(value)
                out.append(value)
        for block in (chapter or {}).get("blocks") or []:
            for key in ("authored_by", "validated_by"):
                value = (block or {}).get(key)
                if value and value not in seen:
                    seen.add(value)
                    out.append(value)
    return out


def _narrative_validators(node: Any, data: Dict[str, Any]) -> List[str]:
    """The humans who have endorsed content in this narrative."""
    seen, out = set(), []
    blocks = ([b for _c, b in node.blocks_iter()]
              if hasattr(node, "blocks_iter") else [])
    if blocks:
        values = [getattr(b, "validated_by", None) for b in blocks]
    else:
        values = [(b or {}).get("validated_by")
                  for c in (data.get("chapters") or [])
                  for b in ((c or {}).get("blocks") or [])]
    for value in values:
        if value and value not in seen:
            seen.add(value)
            out.append(value)
    return out


def _narrative_refs_from_data(data: Dict[str, Any]) -> List[str]:
    """Referenced ids read straight out of a serialised narrative payload.

    Used when the node arrives as a plain ``Node`` — a reader older than the
    NarrativeNode class still carries the chapters in ``data``, and the
    projection should not lose the references just because the class was not
    recognised.
    """
    seen, out = set(), []
    for chapter in data.get("chapters") or []:
        for block in (chapter or {}).get("blocks") or []:
            ref = (block or {}).get("ref")
            if ref and ref not in seen:
                seen.add(ref)
                out.append(ref)
    return out


# ─────────────────────────────────────────────────────────────────────────────
# Main exporter
# ─────────────────────────────────────────────────────────────────────────────

class RDFExporter:
    """
    Export s3Dgraphy graphs to RDF formats.

    Usage:
        exporter = RDFExporter("out.ttl", format="turtle")
        exporter.export_graphs()                  # all graphs
        exporter.export_graphs(["my_site"])       # specific ones
    """

    SUPPORTED_FORMATS: Dict[str, Tuple[str, str]] = {
        # alias        : (filename_extension, rdflib_format)
        "turtle":      ("ttl",    "turtle"),
        "ttl":         ("ttl",    "turtle"),
        "n-triples":   ("nt",     "nt"),
        "ntriples":    ("nt",     "nt"),
        "nt":          ("nt",     "nt"),
        "n-quads":     ("nq",     "nquads"),
        "nquads":      ("nq",     "nquads"),
        "trig":        ("trig",   "trig"),
        "json-ld":     ("jsonld", "json-ld"),
        "jsonld":      ("jsonld", "json-ld"),
        "rdf-xml":     ("rdf",    "xml"),
        "xml":         ("rdf",    "xml"),
    }

    #: The two readings of an RDF projection, and they disagree about the dead.
    #:
    #: ``round_trip`` (default) is the isomorphic one: a tombstone is a FACT
    #: about the graph and travels as ``EM.removedAt`` / ``EM.removedBy``, which
    #: is what makes ttl → em.json give back what went in.
    #: ``publish`` is a dissemination surface: the dead are ABSENT — no node, no
    #: ``removedAt``, no edge dangling on the hole. See
    #: :mod:`s3dgraphy.dissemination` for the per-surface policy.
    #:
    #: The same line holds for what no person verified (ai_validation, E.D.
    #: 2026-09-29): the round trip is a technical transformation, not a
    #: publication, so an AI-made node travels with its ``ai_assisted`` marker
    #: and comes back unvalidated; ``publish`` is an exit towards others and
    #: leaves it out, or — ``include_unvalidated=True`` — carries it with «⚠︎».
    #:
    #: The default is round_trip on purpose: publishing is a deliberate act, and
    #: a projection that silently dropped information would be the wrong kind of
    #: helpful.
    MODES = ("round_trip", "publish")

    def __init__(self,
                 output_path: str,
                 format: str = "turtle",
                 base_uri: str = DEFAULT_BASE_URI,
                 parent_hdt_iri: Optional[str] = None,
                 config_dir: Optional[Path] = None,
                 mode: str = "round_trip",
                 include_unvalidated: bool = False,
                 include_notes: bool = False):
        """
        Args:
            output_path: target file path (extension auto-fixed by format).
            format: 'turtle' (default), 'n-triples', 'json-ld', 'trig', 'xml'.
            base_uri: base URI for minted node IRIs.
            mode: 'round_trip' (default: keeps tombstones and unvalidated AI
                nodes, so ttl → graph gives back what went in) or 'publish'
                (drops both). See :attr:`MODES`.
            parent_hdt_iri: if set, every exported EMGraph (HC16) gets a
                triple `<emgraph> hdto:HP33i_is_proposition_set_of <parent>`
                binding it as a proposition set of the given HC2 Heritage
                Digital Twin. The parent HDT IRI is also declared as
                rdf:type hdto:HC2_Heritage_Digital_Twin so a SPARQL query
                can discover the parent without a separate type assertion.
            config_dir: override location of JSON_config/ (default: alongside exporter).
            include_unvalidated: only for ``publish``. A node made with AI
                that no person verified (ai_validation) is left out of a
                publication by default; True keeps it, with «⚠︎» at the start
                of each touched literal. ``self.excluded`` lists what was left
                out or flagged. In ``round_trip`` nothing is left out and
                nothing is flagged — the marker travels as em:aiAssistedBy /
                em:aiModel / em:aiPromptRef / em:aiAssistedField — so asking
                for it there is an error, not a no-op.
            include_notes: the working notes (CommentNode) go out only when
                asked, in BOTH modes: an RDF file leaves the workshop
                (:data:`s3dgraphy.dissemination.INCLUDE_NOTES`, MICRO-COL8).
                ``stats["notes_left_out"]`` counts them; True for a round trip
                that must give them back.
        """
        fmt = (format or "turtle").lower()
        if fmt not in self.SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported RDF format '{format}'. Supported: "
                f"{sorted(set(self.SUPPORTED_FORMATS.keys()))}"
            )
        self.format_key = fmt
        if mode not in self.MODES:
            raise ValueError(
                f"Unsupported RDF mode {mode!r}. Supported: {list(self.MODES)}"
            )
        if include_unvalidated and mode != "publish":
            raise ValueError(
                "include_unvalidated only applies to mode='publish': the "
                "round trip already carries every AI-made node, unflagged")
        self.mode = mode
        self.include_unvalidated = bool(include_unvalidated)
        self.include_notes = bool(include_notes)
        self.excluded: List[Dict[str, Any]] = []
        self.ext, self.rdflib_format = self.SUPPORTED_FORMATS[fmt]
        self.output_path = self._adjust_extension(output_path)
        self.base_uri = base_uri.rstrip("/") + "/"
        self.parent_hdt_iri = self._normalize_iri(parent_hdt_iri)
        self.datamodel = _Datamodel(config_dir=config_dir)

        # Stats for the caller (verbose logging, eval)
        self.stats: Dict[str, int] = {
            "graphs": 0, "nodes": 0, "edges_emitted": 0,
            "edges_skipped_deprecated": 0, "edges_unmapped": 0,
            "nodes_unmapped": 0,
            "parent_hdt_bindings": 0,
            # what `publish` left out; stays 0 in round_trip, where nothing is
            # left out and saying so is the point
            "removed_hidden": 0,
            # definitions that carried a label and no concept URI, and so
            # projected to whatever `rdf.label_only` says (by default: nothing)
            "definitions_label_only": 0,
            # nodes made with AI that no person verified, in `publish`: left
            # out (default) or kept with the mark (include_unvalidated); 0 in
            # round_trip, where they travel as they are
            "ai_unvalidated": 0,
            # working notes left out (MICRO-COL8): the default, in every mode
            "notes_left_out": 0,
            # la lingua dei dati: literals of the properties the datamodel marks
            # as natural language, by where their tag came from — the node's own
            # data.lang, or the study's working language — and the ones that
            # left WITHOUT a tag because no language was ever declared (never
            # guessed). A declared `und` is tagged, and counted under its origin.
            "literals_tagged_node": 0,
            "literals_tagged_study": 0,
            "literals_untagged": 0,
        }
        #: what this exporter did not carry (exporter/report.py, MICRO-EXT2)
        self.report = ExportReport("RDF")
        #: the working language of the graph being serialised (language.py)
        self._study_lang: Optional[str] = None
        #: node id → its TranslationNodes, in the graph being serialised
        self._translations_of: Dict[str, List[Any]] = {}
        #: (subject id, AP28 | AP22, object id) of the graph being serialised
        self._sequence: List[Tuple[str, URIRef, str]] = []
        #: (node id, epoch id): the P10 said on the event, not on the node
        self._epochs: List[Tuple[str, str]] = []

    @staticmethod
    def _normalize_iri(value: Optional[str]) -> Optional[str]:
        """Trim and lightly validate an IRI for the parent HDT binding.

        Accepts absolute http(s) URIs and urn: identifiers. Returns None for
        empty/whitespace inputs (treated as 'no binding requested'). Raises
        ValueError on clearly malformed input so the caller fails loudly
        rather than emitting a broken triple.
        """
        if value is None:
            return None
        v = value.strip()
        if not v:
            return None
        if not (v.startswith("http://") or v.startswith("https://") or v.startswith("urn:")):
            raise ValueError(
                f"parent_hdt_iri must be an absolute IRI (http://, https:// or urn:); got: {v!r}"
            )
        return v

    # ── public entry points ─────────────────────────────────────────────────

    def export_graphs(self, graph_ids: Optional[List[str]] = None) -> str:
        """Serialize specified (or all) graphs into one RDF document. Returns output path."""
        if graph_ids is None:
            graph_ids = get_all_graph_ids()

        store = ConjunctiveGraph()
        self._bind_namespaces(store)

        for gid in graph_ids:
            g = get_graph(gid)
            if g is None:
                continue
            ctx = store.get_context(self._graph_iri(g))
            self._serialize_graph(g, ctx)
            self.stats["graphs"] += 1

        store.serialize(destination=self.output_path, format=self.rdflib_format)
        return self.output_path

    def export_single_graph(self, graph: S3DGraph, *, container: Any = None) -> str:
        """Serialize an in-memory graph directly (no MultiGraphManager lookup).

        ``container``: the project the study is in (a Container, or its
        periodizations member). The periodizations the study USES
        (:func:`s3dgraphy.periodization.used_periodizations`) go out with it,
        each a graph of its own; the triples of the study do not change
        (MICRO-CID4)."""
        store = ConjunctiveGraph()
        self._bind_namespaces(store)
        ctx = store.get_context(self._graph_iri(graph))
        self._serialize_graph(graph, ctx)
        self.stats["graphs"] += 1
        if container is not None:
            from ..periodization import (is_periodizations, periodizations_of,
                                         used_periodizations)
            pg = periodizations_of(container)
            if pg is not None and not is_periodizations(graph):
                self._serialize_periodizations(
                    pg, store, ids=used_periodizations(pg, graph))
        store.serialize(destination=self.output_path, format=self.rdflib_format)
        return self.output_path

    def _serialize_periodizations(self, pg: S3DGraph, store,
                                  ids: Optional[List[str]] = None) -> List[S3DGraph]:
        """MICRO-CID4 (E.D., 28 Dec 2026) · each periodization as a graph of its
        own, ``<base>graph/<member id>/<periodization id>``. Returns the graphs
        written. The reader puts them back in one member
        (:func:`s3dgraphy.periodization.join_periodizations`)."""
        from ..periodization import split_periodizations
        parts, loose = split_periodizations(pg, ids)
        written = []
        for part in parts:
            per_id = part.graph_id[len(str(pg.graph_id)) + 1:]
            if not self._leaves(part, per_id):
                continue
            self._serialize_graph(part, store.get_context(self._graph_iri(part)))
            self.stats["graphs"] += 1
            self.stats["periodizations"] = self.stats.get("periodizations", 0) + 1
            written.append(part)
        if ids is None:
            # in no periodization, so in no graph: said, not lost in silence
            self.report.measure(pg, loose, (), lambda n: False, lambda e: True)
        return written

    def _leaves(self, part: S3DGraph, per_id: str) -> bool:
        """Does this periodization go out? In ``publish`` a deleted one, or one
        no person verified, does not, and neither do its horizons."""
        if self.mode != "publish":
            return True
        from ..ai_validation import export_view
        from ..dissemination import live_view
        live, _hidden = live_view(part, surface="rdf:publish")
        if live.find_node_by_id(per_id) is None:
            self.report.choice("removed", 1)
            return False
        shown, _rows = export_view(live, include_unvalidated=self.include_unvalidated)
        if not any(n.node_id == per_id for n in shown.nodes):
            self.report.choice("unvalidated", 1)
            return False
        return True

    def export_hdt(self, graph: S3DGraph, work_id: str, *, at: Optional[float] = None,
                   kinds: Optional[List[str]] = None) -> str:
        """Serialize the HDT of a CROWNED work (MICRO-PT42, E.D. 11 Dec 2026):

        * the named graph is the work's SLICE (:func:`s3dgraphy.heritage.
          hdt_slice`), typed em:EMGraph and hdto:HC16 like any proposition set —
          not the whole graph («one identity – one HDT»);
        * ``<work> a hdto:HC1_Heritage_Entity`` — the crowned work acts as the
          HC1 —, ``<work> hdto:HP1_has_digital_twin <hdt>``, ``<hdt> a
          hdto:HC2``, ``<hdt> hdto:HP33_contains <slice>``;
        * its HP3, both ways, DERIVED from the nesting of the works
          (:func:`s3dgraphy.heritage.hdt_components`): ``<hdt>
          hdto:HP3_is_digital_twin_component_of <hdt of the nearest crowned
          work it is in>``, and the same from the crowned works nested in it.

        The valuations of the work, their declarations and dates are in the
        slice and leave through the datamodel's mappings (HP14, HP16, HP17,
        crm:P2_has_type em:ValuationBy*). ``at`` / ``kinds`` are the crown's
        (:func:`s3dgraphy.heritage.crowned_works`). Raises ValueError for a work
        that is not crowned: without a valuation in force there is no HDT."""
        from ..heritage import hdt_components, is_crowned, slice_graph, twins_of

        def hdt_of(wid: str):
            # MICRO-PT43 · a work whose twin is WRITTEN (has_digital_twin from
            # the work, connections 1.6.68) is that HDTNode, so the HDT export
            # and the graph export name one HC2; else the minted IRI
            tw = twins_of(graph, wid)
            return self._node_iri(graph.graph_id, tw[0]["id"]) if tw else self.hdt_iri(graph.graph_id, wid)
        if not is_crowned(graph, work_id, at=at, kinds=kinds):
            raise ValueError(f"{work_id!r} is not a crowned work: no valuation in force values it")
        sl = slice_graph(graph, work_id)
        store = ConjunctiveGraph()
        self._bind_namespaces(store)
        slice_iri = self.hdt_slice_iri(graph.graph_id, work_id)
        ctx = store.get_context(slice_iri)
        self._slice_iri = slice_iri
        try:
            self._serialize_graph(sl, ctx)
        finally:
            self._slice_iri = None
        self.stats["graphs"] += 1
        gid = graph.graph_id
        work_iri = self._node_iri(gid, work_id)
        hdt = hdt_of(work_id)
        ctx.add((work_iri, RDF.type, HDTO.HC1_Heritage_Entity))
        ctx.add((work_iri, HDTO.HP1_has_digital_twin, hdt))
        ctx.add((hdt, RDF.type, HDTO.HC2_Heritage_Digital_Twin))
        ctx.add((hdt, HDTO.HP33_contains, slice_iri))
        n = 0
        for comp in hdt_components(graph, at=at, kinds=kinds):
            if work_id not in (comp["component"], comp["of"]):
                continue
            child = hdt_of(comp["component"])
            parent = hdt_of(comp["of"])
            ctx.add((child, HDTO.HP3_is_digital_twin_component_of, parent))
            ctx.add((child, RDF.type, HDTO.HC2_Heritage_Digital_Twin))
            ctx.add((parent, RDF.type, HDTO.HC2_Heritage_Digital_Twin))
            n += 1
        self.stats["hdt_components"] = self.stats.get("hdt_components", 0) + n
        store.serialize(destination=self.output_path, format=self.rdflib_format)
        return self.output_path

    def export_container(self, container) -> str:
        """Serialize a whole PROJECT: every member graph plus its version (P3).

        The periodizations go out too, each a graph of its own (MICRO-CID4).
        The documentation member (:attr:`Container.corpus`) does not.

        The project is a subject of its own — `<base>project/<digest>` — because
        the version is a fact about the project and not about any one graph.
        Each member is declared part of it, so a reader can go from a graph to
        the revision it belongs to without knowing how the file was arranged.
        """
        store = ConjunctiveGraph()
        self._bind_namespaces(store)
        members = list(container.graphs.values())
        if getattr(container, "shelf", None) is not None:
            members.append(container.shelf)
        for graph in members:
            ctx = store.get_context(self._graph_iri(graph))
            self._serialize_graph(graph, ctx)
            self.stats["graphs"] += 1
        if getattr(container, "periodizations", None) is not None:
            members += self._serialize_periodizations(container.periodizations, store)
        self._serialize_project_version(container, store, members)
        store.serialize(destination=self.output_path, format=self.rdflib_format)
        return self.output_path

    def _serialize_project_version(self, container, store, members) -> None:
        """The light-weight versioning triples: PROV + DCTERMS, and no DTC.

        `prov:wasRevisionOf` is the standard way to say "this grew out of that",
        and `dcterms:hasVersion` carries the number people say out loud. The DTC
        (crmdig:D7 and friends) is deliberately NOT used: it records how a
        digital object was MADE, and using it to track that a document changed
        would be a category error — a DTC tracking the DTC.

        OPEN (confirm_with: Felicetti): a CIDOC-native reading would make each
        revision an E73 with a P148/E13 chain or an F-series work/expression
        split; PROV/DCTERMS is the defensible default for a counter and a
        pointer, which is all this is.
        """
        version = getattr(container, "version", None)
        if version is None:
            return
        project_iri = URIRef(f"{self.base_uri}project/{_iri_local(version.id or 'unversioned')}")
        ctx = store.get_context(project_iri)
        ctx.add((project_iri, RDF.type, PROV.Entity))
        ctx.add((project_iri, RDF.type, CRM.E73_Information_Object))
        ctx.add((project_iri, DCTERMS.hasVersion, Literal(str(version.number))))
        if version.id:
            ctx.add((project_iri, DCTERMS.identifier, Literal(version.id)))
        if version.was_revision_of:
            ctx.add((project_iri, PROV.wasRevisionOf,
                     URIRef(f"{self.base_uri}project/"
                            f"{_iri_local(version.was_revision_of)}")))
        if version.modified_at:
            ctx.add((project_iri, DCTERMS.modified,
                     Literal(str(version.modified_at), datatype=XSD.dateTime)))
        for graph in members:
            ctx.add((self._graph_iri(graph), DCTERMS.isPartOf, project_iri))
        self.stats["project_versions"] = self.stats.get("project_versions", 0) + 1

    # ── path/format helpers ─────────────────────────────────────────────────

    def _adjust_extension(self, path: str) -> str:
        """Ensure the file path ends with the format-correct extension.

        Defensive against the leading-dot trap: a basename like ".ttl" is
        treated by pathlib.Path as a hidden-file name (no suffix), so
        ``with_suffix(".ttl")`` would produce ".ttl.ttl". We detect that case
        and leave the path untouched if its name IS already the wanted ext.
        """
        p = Path(path)

        # Leading-dot trap: basename equals "." + wanted ext (e.g. ".ttl")
        # → treat as already correct, don't double-append.
        if p.name.startswith('.') and p.name.lower().lstrip('.') == self.ext.lower():
            return str(p)

        current_ext = p.suffix.lstrip(".").lower()
        if current_ext != self.ext.lower():
            return str(p.with_suffix("." + self.ext))
        return str(p)

    def _bind_namespaces(self, g: ConjunctiveGraph) -> None:
        for prefix, ns in PREFIX_MAP.items():
            g.bind(prefix, ns)

    # ── IRI minting ─────────────────────────────────────────────────────────

    def _graph_iri(self, g: S3DGraph) -> URIRef:
        # MICRO-PT42 · while an HDT is exported, the named graph is the SLICE
        # of its work (its proposition set), not the whole graph; the node
        # IRIs stay the full graph's (they are minted from graph_id)
        override = getattr(self, "_slice_iri", None)
        if override is not None:
            return override
        return URIRef(f"{self.base_uri}graph/{iri_segment(g.graph_id)}")

    def hdt_iri(self, graph_id: str, work_id: str) -> URIRef:
        """The IRI of the HC2 whose anchor is the work ``work_id`` (MICRO-PT42,
        «one identity – one HDT»): minted from the work, like a node's."""
        safe = str(work_id).replace(" ", "_")
        return URIRef(f"{self.base_uri}graph/{iri_segment(graph_id)}/hdt/{safe}")

    def hdt_slice_iri(self, graph_id: str, work_id: str) -> URIRef:
        """The IRI of the proposition set (HC16) of that HDT: the slice."""
        safe = str(work_id).replace(" ", "_")
        return URIRef(f"{self.base_uri}graph/{iri_segment(graph_id)}/hdt/{safe}/propositions")

    def _node_iri(self, graph_id: str, node_id: str) -> URIRef:
        if node_id in getattr(self, "_concepts", ()):
            return _concept_iri(node_id)
        # rdflib URIRef does not URL-encode by default — keep node_id safe.
        safe = str(node_id).replace(" ", "_")
        return URIRef(f"{self.base_uri}graph/{iri_segment(graph_id)}/node/{safe}")

    # ── value extraction (graph.name / .description can be dict or str) ─────

    @staticmethod
    def _to_text(value: Any) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, dict):
            return value.get("default") or next(iter(value.values()), None)
        if isinstance(value, str):
            return value
        return str(value)

    # ── graph-level serialization ───────────────────────────────────────────

    def _serialize_graph(self, g: S3DGraph, ctx) -> None:
        from .. import undeclared
        undeclared.warn(undeclared.undeclared_data(g))
        # `publish` is a dissemination surface, so the dead are dropped ONCE
        # here — before nodes, before edges, before the belief post-pass, which
        # all read `g` and would otherwise each need their own filter.
        if self.mode == "publish":
            from ..dissemination import live_view
            g, hidden = live_view(g, surface="rdf:publish")
            self.stats["removed_hidden"] += hidden.total
            self.report.choice("removed", hidden.nodes + hidden.edges)
            # What no person verified is not published (ai_validation): once,
            # here, for the same reason as the tombstones above. The round trip
            # skips this on purpose: it is a transformation, not a publication.
            from ..ai_validation import export_view
            g, ai_rows = export_view(
                g, include_unvalidated=self.include_unvalidated)
            self.excluded.extend(ai_rows)
            self.stats["ai_unvalidated"] += len(ai_rows)
            if not self.include_unvalidated:
                self.report.choice("unvalidated", len(ai_rows))
        from ..dissemination import notes_view
        g, left = notes_view(g, self.include_notes)
        self.stats["notes_left_out"] += left
        self.report.choice("working_notes", left)
        self.report.layout_groups_of(g)
        self.report.aside_of(g)
        graph_iri = self._graph_iri(g)
        # D1 · the level of each version, computed from its chain: written
        # here, where the graph leaves, never stored in it
        try:
            from ..resources.versions import lod_levels_to_write
            self._lod_levels = lod_levels_to_write(g)
        except Exception:  # noqa: BLE001
            self._lod_levels = {}

        ctx.add((graph_iri, RDF.type, EM.EMGraph))
        ctx.add((graph_iri, RDF.type, CRM.E73_Information_Object))
        ctx.add((graph_iri, RDF.type, PROV.Bundle))
        # em:EMGraph rdfs:subClassOf hdto:HC16 is declared in em.ttl, but we
        # also emit the HC16 type explicitly so HDT-O-aware consumers that
        # don't run an OWL reasoner can find the proposition set directly.
        ctx.add((graph_iri, RDF.type, HDTO.HC16_Heritage_Proposition_Set))

        # Parent HDT binding (HP33i is_proposition_set_of) — when configured,
        # every exported EMGraph is declared as a proposition set of the
        # given HC2 HDT. We also emit a type triple for the parent so its
        # role is discoverable via SPARQL without external coordination.
        if self.parent_hdt_iri:
            parent_iri = URIRef(self.parent_hdt_iri)
            ctx.add((graph_iri, HDTO.HP33i_is_proposition_set_of, parent_iri))
            ctx.add((parent_iri, RDF.type, HDTO.HC2_Heritage_Digital_Twin))
            self.stats["parent_hdt_bindings"] += 1

        # The study's working language (language.py): declared on the graph as
        # dcterms:language, and the second step of every text literal's cascade.
        from ..language import working_language
        self._study_lang = working_language(g)
        if self._study_lang:
            ctx.add((graph_iri, DCTERMS.language, Literal(self._study_lang)))
        # The translations (translation.py), by the node they translate: each
        # adds a literal on the predicate of its field. Read off THIS `g` — in
        # `publish` the view without the unverified AI ones, so what is left out
        # is left out everywhere at once.
        self._translations_of = self._index_translations(g)

        # The graph's name is a name (untagged); its description is text, in the
        # study's language when one is declared — a graph has no data.lang.
        gname = self._to_text(getattr(g, "name", None))
        if gname:
            ctx.add((graph_iri, RDFS.label, Literal(gname)))
        gdesc = self._to_text(getattr(g, "description", None))
        if gdesc:
            ctx.add((graph_iri, DCTERMS.description, self._tagged(gdesc, None)))

        data = getattr(g, "data", {}) or {}
        for aid in data.get("authors", []) or []:
            ctx.add((graph_iri, CRM.P94_has_created,
                     self._node_iri(g.graph_id, aid)))
        license_val = data.get("license")
        if license_val:
            ctx.add((graph_iri, CRM.P104_is_subject_to, Literal(license_val)))
        # BUGFIX-CANVAS-IMPORT (2026-08-06): the canonical canvas-scope key is
        # `embargo` (what CANVAS1 writes and the funnel reads); `embargo_until` is
        # the legacy key. Read the canonical first, fall back to legacy so old
        # em.json still exports. ONE read, one meaning.
        embargo = data.get("embargo") or data.get("embargo_until")
        if embargo:
            ctx.add((graph_iri, EM.embargoUntil, Literal(embargo)))

        # MICRO-VOC1 · the node of a term IS the vocabulary's concept: its IRI
        # is its own, and it is not a node minted by this graph
        from ..terms import is_concept
        self._concepts = {n.node_id for n in g.nodes if is_concept(n)}

        # Nodes
        for node in g.nodes:
            if node.node_id not in self._concepts:
                self._serialize_node(g, node, ctx)
        self._emit_concepts(g, ctx)

        # Edges
        self._sequence, self._epochs = [], []
        for edge in g.edges:
            self._serialize_edge(g, edge, ctx)

        # A property with several owners (ownership.py): every owner's
        # has_property went out above as em:hasQualia, the inheriting ones are
        # also declared as em:inheritsQualia (a subproperty), so the original
        # owner is still readable from the triplestore and the importer can put
        # the declaration back on the edge.
        from ..ownership import is_inherited_edge
        for edge in g.edges:
            if edge.edge_type == "has_property" and is_inherited_edge(edge):
                ctx.add((self._node_iri(g.graph_id, edge.edge_source),
                         EM.inheritsQualia,
                         self._node_iri(g.graph_id, edge.edge_target)))

        # The change of IDENTITY between two functional units (connections
        # 1.6.56, MICRO-LG2): an E81 Transformation minted from the edge, P124
        # the former, P123 the latter. No node of the graph (no
        # dcterms:identifier): the importer reads it back as the changed_from
        # with its change_type. Until dev251 <latter> P123i <former> stood
        # beside it, whose range is the event and not the former (MICRO-CID6).
        for edge in g.edges:
            projected = self._transformation_triples(g, edge)
            for triple in projected:
                ctx.add(triple)
            if projected:
                self.stats["edges_transformation_events"] = (
                    self.stats.get("edges_transformation_events", 0) + 1)

        # MICRO-COL7 · an event that produces a unit is also an A4 (node
        # datamodel 1.6.101, mapping.projection_when_it_produces of the SE)
        self._event_genesis(ctx, g)

        # MICRO-PT8 · who STATES a relation drawn between two patterns (connections
        # 1.6.64, declared_source_assertion): an em:Assertion minted from the edge
        for edge in g.edges:
            projected = self._source_assertion_triples(g, edge)
            for triple in projected:
                ctx.add(triple)
            if projected:
                self.stats["edges_source_assertions"] = (
                    self.stats.get("edges_source_assertions", 0) + 1)

        # A1 · the qualia with a predicate of their own on the unit: an
        # alternative_label leaves as <unit> crm:P1_is_identified_by <label>
        # and <unit> skos:altLabel "the label" — beside em:hasQualia, so a
        # reader that knows only CIDOC or only SKOS finds it too
        for edge in g.edges:
            if edge.edge_type != "has_property":
                continue
            pn = g.find_node_by_id(edge.edge_target)
            ptype = getattr(pn, "property_type", None) or getattr(pn, "name", None)
            pred = self.datamodel.unit_predicate_for(ptype)
            if pn is None or pred is None:
                continue
            unit_iri = self._node_iri(g.graph_id, edge.edge_source)
            p_iri = self._node_iri(g.graph_id, pn.node_id)
            term = (_term_iri_of(pn, g)
                    if _resolve_prefixed(pred[0]) == CRM.P2_has_type else None)
            if term is not None:
                # MICRO-PT82 (E.D., 19 Dec 2026, decision 3; qualia 1.6.32) ·
                # a quale whose unit predicate is P2 (type, layer_nature) and
                # whose property carries a TERM: the type of the unit IS the
                # term, as the mapping note of 1.6.29 promised. The property
                # is typed by the same term, so the reader gives data.concept
                # back; without a term the property stays the object of P2.
                ctx.add((unit_iri, CRM.P2_has_type, term))
                ctx.add((term, RDF.type, CRM.E55_Type))
                ctx.add((p_iri, CRM.P2_has_type, term))
                self.stats["qualia_terms_as_types"] = (
                    self.stats.get("qualia_terms_as_types", 0) + 1)
            elif pred[0]:
                ctx.add((unit_iri, _resolve_prefixed(pred[0]), p_iri))
            value = str(getattr(pn, "value", "") or "").strip()
            if pred[1] and value:
                ctx.add((unit_iri, _resolve_prefixed(pred[1]), Literal(value)))

        # MICRO-PT84 · the term of a controlled field: on the property, and
        # on the unit where the quale says so (the material, P45)
        self._emit_qualia_terms(g, ctx)

        # MICRO-LG4 · a dated property that is a CONDITION STATE of its unit
        # (obliteration, MICRO-LG6): declared in em_qualia_types, read here
        self._emit_condition_states(g, ctx)
        # MICRO-PT79 · a QUALE that is a condition state (conservation_state):
        # E3 reached by P44, typed by its term
        self._emit_qualia_condition_states(g, ctx)

        # 1.6.22 · the condition a quality was READ in (the colour moist or dry)
        self._emit_reading_conditions(g, ctx)

        # CRMinf belief propositions (J4 → I17) — needs the full edge
        # topology, so it runs as a post-pass after nodes and edges.
        self._emit_belief_propositions(g, ctx)

        # MICRO-CID5 · is_after and has_same_time, between the events the units
        # were born of: last, so that a birth already written is reused.
        # MICRO-CID8 · the first epoch, of the same events
        write_sequence(self, g, self._sequence, ctx, self._epochs)

    def _emit_qualia_terms(self, g: S3DGraph, ctx) -> None:
        """MICRO-PT84 (E.D., 19 Dec 2026, decision 1; qualia 1.6.33,
        ``metadata.term_rule``) · the TERM of a controlled field::

            <property> crm:P2_has_type <term> .     # every controlled quale
            <term> a crm:E55_Type .                 # (E57_Material: the material)
            <unit> crm:P45_consists_of <term> .     # material_type
            <unit> crm:P103_was_intended_for <term> # the function (1.6.34)
            <unit> crm:P62_depicts <term> .         # the subject (1.6.34)
                                                    # (mappings.term_unit_predicate)

        MICRO-PT85 (qualia 1.6.34): the predicate to the unit only where the
        class of the unit allows it — its rdf:type within the domain the
        CIDOC registry gives the predicate (:func:`_in_domain`): P103 and P62
        on a functional unit (E24), never on a US (an E18, not an E71).

        The term is the property's (:mod:`s3dgraphy.terms`; a word is not a concept and
        gets nothing, counted in ``stats["qualia_terms_label_only"]``). A
        quale tied to its unit by another predicate (legal_status and
        access_conditions P104, conservation_status P44) keeps that triple
        (``<unit> P104 <property>``, written above): the term goes on the
        property, never on the unit. The qualia with a rule of their own
        (type, layer_nature, conservation_state) are left to it. A property
        reached by no ``has_property`` (an act's, the evidence type of a
        spot height) still takes the P2 on itself."""
        rules = self.datamodel.term_rdf
        if not rules:
            return
        owners: Dict[str, List[str]] = {}
        for edge in g.edges:
            if edge.edge_type == "has_property":
                owners.setdefault(edge.edge_target, []).append(edge.edge_source)
        for pn in g.nodes:
            if getattr(pn, "node_type", None) != "property":
                continue
            from ..terms import quale_of
            quale = getattr(pn, "property_type", None)
            if quale not in rules:
                # the name, or the quale a property name stands for
                # (Material → material_type, property_names)
                quale = quale_of(getattr(pn, "name", None)) or quale_of(quale)
            rule = rules.get(quale or "")
            if not rule:
                continue
            term = _term_iri_of(pn, g)
            if term is None:
                data = getattr(pn, "data", None)
                if isinstance(data, dict) and data.get("concept"):
                    self.stats["qualia_terms_label_only"] = (
                        self.stats.get("qualia_terms_label_only", 0) + 1)
                continue
            p_iri = self._node_iri(g.graph_id, pn.node_id)
            from_property = _resolve_prefixed(rule.get("from_property"))
            if from_property is not None:
                ctx.add((p_iri, from_property, term))
            term_class = _resolve_prefixed(rule.get("term_class"))
            if term_class is not None:
                ctx.add((term, RDF.type, term_class))
            unit_pred = _resolve_prefixed(rule.get("unit_predicate"))
            if unit_pred is not None:
                for owner in owners.get(pn.node_id, []):
                    o_iri = self._node_iri(g.graph_id, owner)
                    # MICRO-PT85 (qualia 1.6.34) · only where the class of
                    # the unit allows it: its rdf:type within the domain of
                    # the predicate (P103 an E71, P62 an E24, P45 an E18)
                    if not _in_domain(ctx, o_iri, rule.get("unit_predicate")):
                        self.stats["qualia_terms_unit_out_of_domain"] = (
                            self.stats.get("qualia_terms_unit_out_of_domain", 0) + 1)
                        continue
                    ctx.add((o_iri, unit_pred, term))
            self.stats["qualia_terms"] = self.stats.get("qualia_terms", 0) + 1

    def _emit_condition_states(self, g: S3DGraph, ctx) -> None:
        """MICRO-LG4 (E.D., 22 Nov 2026) · the PropertyNode of a property name
        that declares a projection (``property_names.<name>.rdf``, today
        ``obliteration`` — MICRO-LG6, the ``visibility`` of LG4 before) IS a
        ``crm:E3_Condition_State`` of its unit:

            <unit> crm:P44_has_condition <property> .
            <property> a crm:E3_Condition_State ;
                crm:P2_has_type em:Obliterated ;
                crm:P4_has_time-span <time-span> .

        The time-span: a window from the start to the end of ONE epoch
        (``valid_from_epoch`` = ``valid_to_epoch``, no year) shares the
        time-span OF the period (``<epoch> crm:P4_has_time-span
        <epoch>/time-span``) — the reference, not the dates, so it follows
        the epoch. Otherwise the window has its own ``<property>/time-span``:
        its absolute ends as P82a / P81a / P81b / P82b (the scissor), and the
        time-span of each epoch it is anchored to ``crm:P86_falls_within``
        it. A DOUBTFUL start (``valid_from_doubtful``, MICRO-LG6) never
        shares the period's time-span: the window has its own, P82a the
        earliest start and P81a the latest — for a start inside an epoch, the
        epoch's start and end (a snapshot of its dates) —, nothing when the
        start is not known. No node of the graph is minted (no
        dcterms:identifier): the importer does not read them back as nodes."""
        rules = self.datamodel.property_name_rdf
        if not rules:
            return
        epoch_ts_done = set()

        def epoch_span(epoch_id: str) -> Optional[URIRef]:
            epoch = g.find_node_by_id(epoch_id)
            if epoch is None:
                return None
            e_iri = self._node_iri(g.graph_id, epoch_id)
            ts = URIRef(str(e_iri) + "/time-span")
            if epoch_id not in epoch_ts_done:
                epoch_ts_done.add(epoch_id)
                ctx.add((e_iri, CRM["P4_has_time-span"], ts))
                ctx.add((ts, RDF.type, CRM["E52_Time-Span"]))
                for attr, pred in (("start_time", "P82a_begin_of_the_begin"),
                                   ("end_time", "P82b_end_of_the_end")):
                    v = getattr(epoch, attr, None)
                    if v is not None:
                        ctx.add((ts, CRM[pred], Literal(v)))
            return ts

        for edge in g.edges:
            if edge.edge_type != "has_property":
                continue
            pn = g.find_node_by_id(edge.edge_target)
            if pn is None:
                continue
            name = getattr(pn, "property_type", None)
            if not name or name not in rules:
                name = getattr(pn, "name", None)
            rule = rules.get(name or "")
            if not rule:
                continue
            p_iri = self._node_iri(g.graph_id, pn.node_id)
            u_iri = self._node_iri(g.graph_id, edge.edge_source)
            cls = _resolve_prefixed(rule.get("class"))
            if cls is not None:
                ctx.add((p_iri, RDF.type, cls))
            self.stats["condition_states"] = self.stats.get("condition_states", 0) + 1
            pred = _resolve_prefixed(rule.get("from_unit"))
            if pred is not None:
                ctx.add((u_iri, pred, p_iri))
            value = str(getattr(pn, "value", "") or "").strip().lower().replace(" ", "_")
            concept = (rule.get("concepts") or {}).get(value)
            type_pred = _resolve_prefixed(rule.get("type"))
            if concept and type_pred is not None:
                ctx.add((p_iri, type_pred, _resolve_prefixed(concept)))
            time_pred = _resolve_prefixed(rule.get("time"))
            if time_pred is None:
                continue
            data = getattr(pn, "data", None) or {}
            f_ep, t_ep = data.get("valid_from_epoch"), data.get("valid_to_epoch")
            years = {k: data.get(k) for k in ("valid_from", "valid_from_latest",
                                               "valid_to_earliest", "valid_to")}
            doubtful = bool(data.get("valid_from_doubtful"))
            if f_ep and f_ep == t_ep and data.get("valid_from") is None and data.get("valid_to") is None \
                    and not doubtful:
                ts = epoch_span(f_ep)
                if ts is not None:
                    ctx.add((p_iri, time_pred, ts))
                continue
            if not f_ep and not t_ep and all(v is None for v in years.values()):
                continue
            ts = URIRef(str(p_iri) + "/time-span")
            ctx.add((p_iri, time_pred, ts))
            ctx.add((ts, RDF.type, CRM["E52_Time-Span"]))
            for key, crm_pred in (("valid_from", "P82a_begin_of_the_begin"),
                                  ("valid_from_latest", "P81a_end_of_the_begin"),
                                  ("valid_to_earliest", "P81b_begin_of_the_end"),
                                  ("valid_to", "P82b_end_of_the_end")):
                if years[key] is not None:
                    ctx.add((ts, CRM[crm_pred], Literal(years[key])))
            if doubtful and f_ep and data.get("valid_from") is None:
                # the start fell at some point INSIDE the epoch: its bounds
                epoch = g.find_node_by_id(f_ep)
                for attr, crm_pred in (("start_time", "P82a_begin_of_the_begin"),
                                       ("end_time", "P81a_end_of_the_begin")):
                    v = getattr(epoch, attr, None) if epoch is not None else None
                    if v is not None:
                        ctx.add((ts, CRM[crm_pred], Literal(v)))
            for ep, year_key in ((f_ep, "valid_from"), (t_ep, "valid_to")):
                if ep and doubtful and ep == f_ep and year_key == "valid_from":
                    continue
                if ep and data.get(year_key) is None:
                    e_ts = epoch_span(ep)
                    if e_ts is not None:
                        ctx.add((e_ts, CRM.P86_falls_within, ts))

    def _emit_qualia_condition_states(self, g: S3DGraph, ctx) -> None:
        """MICRO-PT79 (E.D., 19 Dec 2026) · the state of conservation is an
        ``crm:E3_Condition_State`` of its unit, as Derynia in ECHOES D7.1
        Fig. 11 — declared on the quale (``condition_state.rdf``, qualia
        1.6.30)::

            <unit> crm:P44_has_condition <property> .
            <property> a crm:E3_Condition_State ;      # cidoc_crm of the quale
                crm:P2_has_type <term> .
            <term> a crm:E55_Type .

        The E3 is the property's own IRI (as obliteration, MICRO-LG4): nothing
        is minted, and the importer reads the node back as the PropertyNode it
        is. The term is the vocabulary's (``data.concept``); a value with no
        concept gets no P2 (a word is not a concept: counted in
        ``stats["condition_states_label_only"]``). When the source of
        ``has_property`` is itself an E3 (a CIDOC entity of the mapper,
        Derynia's GeneralCondition), THAT entity is the condition: it takes
        the P2, and no P44 is drawn from an E3."""
        rules = self.datamodel.condition_state_rdf
        if not rules:
            return
        for edge in g.edges:
            if edge.edge_type != "has_property":
                continue
            pn = g.find_node_by_id(edge.edge_target)
            if pn is None:
                continue
            quale = getattr(pn, "property_type", None)
            if quale not in rules:
                quale = getattr(pn, "name", None)
            rule = rules.get(quale or "")
            if not rule:
                continue
            src = g.find_node_by_id(edge.edge_source)
            if src is None:
                continue
            p_iri = self._node_iri(g.graph_id, pn.node_id)
            s_iri = self._node_iri(g.graph_id, src.node_id)
            src_class = str(getattr(src, "cidoc_class", "") or "")
            holder = s_iri if src_class.endswith("E3_Condition_State") else p_iri
            if holder == p_iri:
                pred = _resolve_prefixed(rule.get("from_unit"))
                if pred is not None:
                    ctx.add((s_iri, pred, p_iri))
            self.stats["condition_states"] = self.stats.get("condition_states", 0) + 1
            concept = _term_iri_of(pn, g)
            if concept is None:
                self.stats["condition_states_label_only"] = (
                    self.stats.get("condition_states_label_only", 0) + 1)
                continue
            type_pred = _resolve_prefixed(rule.get("type"))
            if type_pred is None:
                continue
            ctx.add((holder, type_pred, concept))
            concept_class = _resolve_prefixed(rule.get("concept_class"))
            if concept_class is not None:
                ctx.add((concept, RDF.type, concept_class))

    def _emit_concepts(self, g: S3DGraph, ctx) -> None:
        """MICRO-VOC1 (E.D., 29 Dec 2026, 16:08) · the node of a term::

            <the term's own IRI> a crm:E55_Type ; rdfs:label "calcare"@it ;
                skos:altLabel "pietra calcarea"@it .

        The labels are the ones the graph holds, with their language. No
        ``dcterms:identifier`` and no ``em:CidocEntity``: it is a concept of its
        vocabulary, not an entity of this graph. ``<property> crm:P2_has_type
        <term>`` is the edge (:meth:`_serialize_edge`); the degree of the
        correspondence, when somebody said one, is beside it with its SKOS
        property, as for an authority reference. A term no relation reaches (its
        value was left out of a publication) is not written."""
        from ..terms import NO_LANG
        used = {e.edge_target for e in g.edges} | {e.edge_source for e in g.edges}
        for node in g.nodes:
            if node.node_id not in self._concepts or node.node_id not in used:
                continue
            iri, data = _concept_iri(node.node_id), getattr(node, "data", None) or {}
            ctx.add((iri, RDF.type, CRM.E55_Type))
            said = [(RDFS.label, l, x) for l, x in (data.get("labels") or {}).items()]
            said += [(SKOS.altLabel, l, x) for l, many in (data.get("alt_labels") or {}).items()
                     for x in many]
            for pred, lang, text in said:
                tag = None if lang == NO_LANG or not re.fullmatch(r"[A-Za-z]+(-[A-Za-z0-9]+)*", lang) else lang
                ctx.add((iri, pred, Literal(str(text), lang=tag)))
            self.stats["concepts"] = self.stats.get("concepts", 0) + 1

    def _emit_reading_conditions(self, g: S3DGraph, ctx) -> None:
        """E.D., 4 Dec 2026 (node datamodel 1.6.58, qualia 1.6.22) · a
        PropertyNode with ``data.reading_condition`` — the colour read moist
        or dry — leaves with the OBSERVATION that read it, typed by the
        condition (the projection the quale declares, ``reading_condition.rdf``):

            <property>/reading a crmsci:S4_Single_Observation ;
                crmsci:O16_observed_value <property> ;
                crm:P2_has_type <https://w3id.org/extendedmatrix/vocab/reading-condition/moist> .
            <unit> crmsci:O8i_was_observed_by <property>/reading .

        The PropertyNode stays the colour (its E55 class), so the act is
        minted beside it, one per property: the moist and the dry colour of
        one unit are two observations. A condition that is not a concept of
        the declaration is not typed (the observation still leaves). No node
        of the graph is minted (no dcterms:identifier)."""
        rules = self.datamodel.reading_condition_rdf
        if not rules:
            return
        for edge in g.edges:
            if edge.edge_type != "has_property":
                continue
            pn = g.find_node_by_id(edge.edge_target)
            data = getattr(pn, "data", None) or {}
            condition = str(data.get("reading_condition") or "").strip()
            if pn is None or not condition:
                continue
            quale = getattr(pn, "property_type", None)
            rule = rules.get(quale or "") or rules.get(getattr(pn, "name", None) or "")
            if not rule:
                continue
            p_iri = self._node_iri(g.graph_id, pn.node_id)
            reading = URIRef(str(p_iri) + "/reading")
            cls = _resolve_prefixed(rule.get("class"))
            if cls is not None:
                ctx.add((reading, RDF.type, cls))
            pred = _resolve_prefixed(rule.get("from_unit"))
            if pred is not None:
                ctx.add((self._node_iri(g.graph_id, edge.edge_source), pred, reading))
            observed = _resolve_prefixed(rule.get("observed_value"))
            if observed is not None:
                ctx.add((reading, observed, p_iri))
            concept = (rule.get("concepts") or {}).get(condition)
            type_pred = _resolve_prefixed(rule.get("type"))
            if concept and type_pred is not None:
                ctx.add((reading, type_pred, _resolve_prefixed(concept)))
            self.stats["readings"] = self.stats.get("readings", 0) + 1

    def _emit_belief_propositions(self, g: S3DGraph, ctx) -> None:
        """J4 linking: connect each argumentation belief to its proposition.

        Design (WP3 coverage analysis, Appendix D.3, approved E.D.
        2026-07-11). The belief skeleton (<arg> J2_concluded_that
        <arg>/belief, typed I2) is emitted per argumentation node by
        ``_emit_belief_skeleton``. This post-pass adds WHAT each belief
        concludes, derived from the existing graph topology — the user
        never authors beliefs:

        * Property claim ("US12 has height 3.2 m"): for every chain
          unit --has_property--> property --has_data_provenance--> arg,
          emit an I17 One-Proposition Set at <property>/proposition:
              <i17> a crminf:I17_One-Proposition_Set ;
                    crminf:J30_has_domain <unit> ;
                    crminf:J32_has_property_type <s3d:qualia_TYPE> ;
                    crminf:J31_has_range "VALUE" .
              <arg>/belief crminf:J4_that <i17> .
          The J32 target is a placeholder E55 IRI in the s3d: namespace
          until the SKOS vocabulary layer (Appendix E) provides
          dereferenceable concept URIs.

        * Reconstruction claim ("there was a colonnade here"): when the
          justified property is the existence of a virtual-family unit
          (qualia id 'existence'), the proposition IS the unit itself —
          em:VirtualSU is declared subclass of crminf:I4 in em.ttl — so
          the belief links J4 directly to the unit and no I17 is minted.
          The existence of a USD is a property claim like any other: since
          em.ttl 1.6.63 it is an A8 and not a proposition set.

        * J5 holds to be: when the same argumentation node also
          justifies a confidence_level property (typed I6_Belief_Value
          via the qualia catalogue), the belief links J5 to it.
        """
        ARG_TYPES = {"extractor", "combiner"}

        node_by_id = {n.node_id: n for n in g.nodes}

        # property_id → [unit_id] — ALL the units that claim this property.
        # It was a single id, which meant a property with several parents lost
        # every attribution but one. See the I17-per-pair emission below.
        prop_units: Dict[str, List[str]] = {}
        # arg_id → [property_id] (has_data_provenance: property → arg)
        arg_props: Dict[str, List[str]] = {}

        for edge in g.edges:
            if edge.edge_type == "has_property":
                # Every parent is kept. This was first a plain assignment (so the
                # LAST edge won and the projection depended on edge ORDER — found
                # by the round-trip), then a deterministic min(). Both named ONE
                # unit, and a property claimed by three units then said so about
                # one: the other two attributions were simply absent from the
                # RDF. Now all of them are collected and each becomes its own
                # I17 below. Sorted, so the emission is order-independent.
                prop_units.setdefault(edge.edge_target, []).append(edge.edge_source)
            elif edge.edge_type == "has_data_provenance":
                tgt = node_by_id.get(edge.edge_target)
                if tgt is not None and getattr(tgt, "node_type", None) in ARG_TYPES:
                    arg_props.setdefault(edge.edge_target, []).append(edge.edge_source)

        for arg_id, prop_ids in arg_props.items():
            belief_iri = URIRef(str(self._node_iri(g.graph_id, arg_id)) + "/belief")
            for prop_id in prop_ids:
                prop_node = node_by_id.get(prop_id)
                if prop_node is None:
                    continue
                ptype = getattr(prop_node, "property_type", None)
                if not ptype or (isinstance(ptype, str) and ptype.lower() == "string"):
                    ptype = getattr(prop_node, "name", None) or "unknown"
                unit_ids = sorted(set(prop_units.get(prop_id, [])))

                # J5: confidence qualia → I6 Belief Value
                if str(ptype).lower().endswith("confidence_level"):
                    ctx.add((belief_iri, CRMINF.J5_holds_to_be,
                             self._node_iri(g.graph_id, prop_id)))
                    continue

                # Reconstruction claim: belief J4 → the virtual unit (⊂ I4).
                # Unchanged in meaning; it just runs per parent now, since a
                # property may be claimed by more than one.
                virtual_units = [
                    uid for uid in unit_ids
                    if getattr(node_by_id.get(uid), "node_type", None) in PROPOSED_UNITS
                ]
                # MICRO-PT102 · the quale existence (qualia 1.6.35), read by its
                # name as before and under the Italian «esistenza» of the graphs
                # written before the quale (property_names.esistenza)
                if virtual_units and _is_existence(ptype):
                    for uid in virtual_units:
                        ctx.add((belief_iri, CRMINF.J4_that,
                                 self._node_iri(g.graph_id, uid)))
                        self.stats["belief_propositions"] = self.stats.get("belief_propositions", 0) + 1
                    continue

                # Property claim: ONE I17 One-Proposition Set PER (property, unit)
                # PAIR. A proposition is "THIS unit has THIS value for THIS
                # property" — so a property claimed by three units is three
                # propositions, not one with a chosen subject. Naming one and
                # dropping the others made the RDF quietly lossy, and no importer
                # could have recovered what was never written.
                #
                # The IRI carries the pair (`…/proposition/<unit_id>`), which is
                # what makes the set deterministic and re-readable: each I17 has
                # a stable name derived from the two things it relates, so
                # re-exporting the same graph mints the same IRIs whatever the
                # order of the edges. A property with no parent at all still gets
                # its bare `…/proposition` — the claim exists, its subject is
                # simply not stated.
                prop_iri = self._node_iri(g.graph_id, prop_id)
                qualia_iri = S3D["qualia_" + _iri_local(str(ptype).rsplit(".", 1)[-1])]
                raw_value = getattr(prop_node, "value", None)
                if raw_value is None or (isinstance(raw_value, str) and not raw_value.strip()):
                    raw_value = getattr(prop_node, "description", None)
                has_value = raw_value is not None and (
                    not isinstance(raw_value, str) or raw_value.strip())

                for uid in (unit_ids or [None]):
                    i17_iri = URIRef(
                        f"{prop_iri}/proposition/{_iri_local(uid)}" if uid
                        else f"{prop_iri}/proposition")
                    ctx.add((i17_iri, RDF.type, CRMINF["I17_One-Proposition_Set"]))
                    if uid:
                        ctx.add((i17_iri, CRMINF.J30_has_domain,
                                 self._node_iri(g.graph_id, uid)))
                    ctx.add((i17_iri, CRMINF.J32_has_property_type, qualia_iri))
                    ctx.add((qualia_iri, RDF.type, CRM.E55_Type))
                    if has_value:
                        ctx.add((i17_iri, CRMINF.J31_has_range, Literal(raw_value)))
                    ctx.add((belief_iri, CRMINF.J4_that, i17_iri))
                    self.stats["belief_propositions"] = self.stats.get("belief_propositions", 0) + 1

    # ── node serialization ──────────────────────────────────────────────────

    def _serialize_node(self, g: S3DGraph, node: Any, ctx) -> None:
        node_iri = self._node_iri(g.graph_id, node.node_id)
        cls_name = type(node).__name__
        node_type = getattr(node, "node_type", None)

        # Primary class — conditional for PropertyNode (qualia takes precedence)
        # and for an acquisition whose KIND declares its own class (a capture).
        kind_mapping = self._dtc_kind_mapping(node, node_type)
        from ..nodes.cidoc_entity_node import CidocEntityNode
        if isinstance(node, CidocEntityNode):
            # MICRO-PT65 · a CIDOC entity is typed with ITS class, the IRI the
            # registry declares, and with em:CidocEntity (em.ttl 1.6.41) — the
            # marker that keeps an E74 from reading back as a CommunityNode
            from .. import cidoc_registry
            entry = cidoc_registry.lookup(node.node_type)
            primary_iri = URIRef(entry["iri"]) if entry else None
            superclasses = [EM.CidocEntity]
        elif kind_mapping is not None:
            primary_iri, superclasses = kind_mapping
        else:
            primary_iri = self._compute_primary_iri(node, cls_name, node_type)
            superclasses = self.datamodel.get_node_superclasses(cls_name)
            # MICRO-PT54 · a work's CRM class by its declared type (the scale)
            superclasses = superclasses + [
                c for c in self.datamodel.get_value_class(cls_name, node)
                if c not in superclasses]
        # MICRO-PT77 · a class by a relation the node has (an HC3 produced → E22)
        superclasses = superclasses + [
            c for c in self.datamodel.get_relation_classes(cls_name, g, node)
            if c not in superclasses and c != primary_iri]
        if primary_iri is not None:
            ctx.add((node_iri, RDF.type, primary_iri))
        else:
            self.stats["nodes_unmapped"] += 1
        if primary_iri is None or not foreign.node_type_known(node_type):
            # the name and the description leave; the type and the data do not
            self.report.untyped_nodes[str(node_type)] += 1

        # Multi-type via subclass_of, and via the value of a field
        for sc in superclasses + self.datamodel.get_value_superclasses(cls_name, node):
            ctx.add((node_iri, RDF.type, sc))

        # Base triples — label, description, identifier
        name = self._to_text(getattr(node, "name", None))
        if name:
            ctx.add((node_iri, RDFS.label, Literal(name)))
        desc = self._to_text(getattr(node, "description", None))
        if desc:
            ctx.add((node_iri, DCTERMS.description,
                     self._text_literal(node, "description", desc)))
        ctx.add((node_iri, DCTERMS.identifier, Literal(node.node_id)))

        # Which language is the ORIGINAL (le traduzioni, 2b): written whenever
        # the node itself declares one, equal to the study's or not — so the
        # round trip gives data.lang back where it was and nowhere else, and a
        # reader can tell the original literal from its translations. A
        # translation's own data.lang is its language of arrival, not an
        # original's: it leaves as P72 on the translation (_serialize_translation).
        if node_type != "translation":
            from ..language import node_language
            declared = node_language(node)
            if declared:
                ctx.add((node_iri, EM.originalLanguage, Literal(declared)))
            self._emit_translation_literals(g, node, node_iri, ctx)
        else:
            self._serialize_translation(g, node, node_iri, ctx)

        # Authority cross-references (P1-D) — GENERALISED to any node carrying
        # `data.authority_refs` (nodes AND qualia). Redundant by design: every
        # ranked ref is emitted, with the strength-aware predicate.
        self._serialize_authority_refs(node, node_iri, ctx)

        # AUDIT1 · the editorial stamps (who typed this, and when) — every node
        # type, so it belongs here and not in the per-type branches.
        self._serialize_editorial(node, node_iri, ctx)

        # The AI marker and the person's verification (ai_validation).
        self._serialize_ai(g, node, node_iri, ctx)

        # The unit's DEFINITION — an element of the node, declared (and its
        # projection with it) in the node datamodel.
        self._serialize_definition(node, node_iri, ctx, g)

        # A node element whose value is a TYPE (the end of a unit): its concept,
        # and the class the type decides.
        self._serialize_typed_elements(node, node_iri, ctx)

        # Type-specific (node_type already computed above for primary IRI logic)
        self._current_graph = g          # the declared CRS of a position (PT23)
        self._serialize_type_specific(node, node_type, node_iri, ctx,
                                      graph_id=g.graph_id)

        self.stats["nodes"] += 1

    def _text_literal(self, node: Any, prop: str, value: Any) -> Literal:
        """THE literal of a node's text (la lingua dei dati, 2026-09-28).

        Asks the datamodel whether ``prop`` of ``node`` is natural language
        (:meth:`_Datamodel.is_natural_language`); if not — a name, a code, a
        number — the literal is plain, as it always was. If it is, the language
        comes in a cascade: the node's ``data.lang``, else the study's working
        language, else none, and the literal says so (``@it``, ``@und``, or no
        tag, counted in ``literals_untagged``). Never guessed from the text."""
        if not self.datamodel.is_natural_language(node, prop):
            return Literal(value)
        from ..language import node_language
        return self._tagged(value, node_language(node))

    def _tagged(self, value: Any, node_lang: Optional[str]) -> Literal:
        """The cascade's tail, shared with the graph's own description (which has
        only the study step)."""
        if node_lang:
            self.stats["literals_tagged_node"] += 1
            return Literal(value, lang=node_lang)
        if self._study_lang:
            self.stats["literals_tagged_study"] += 1
            return Literal(value, lang=self._study_lang)
        self.stats["literals_untagged"] += 1
        return Literal(value)

    #: the field of a translation → the predicate its literal joins on the
    #: translated node (the same predicate the original leaves with). A field
    #: with no literal of its own on the node (another data.<key>) has none:
    #: the translation still leaves as its own resource.
    _TRANSLATED_FIELD_PREDICATE = {"description": DCTERMS.description,
                                   "data.value": CRM.P90_has_value}

    @staticmethod
    def _index_translations(g: S3DGraph) -> Dict[str, List[Any]]:
        by_id = {n.node_id: n for n in g.nodes}
        out: Dict[str, List[Any]] = {}
        for e in g.edges:
            if e.edge_type != "has_translation":
                continue
            t = by_id.get(e.edge_target)
            if t is not None and getattr(t, "node_type", None) == "translation":
                out.setdefault(e.edge_source, []).append(t)
        return out

    def _emit_translation_literals(self, g: S3DGraph, node: Any,
                                   node_iri: URIRef, ctx) -> None:
        """One more literal per translation, on the predicate of its field and
        with its own tag (``dcterms:description "…"@it`` beside the original
        ``"…"@la``). A translation «da riallineare» (its original changed)
        does not join: it no longer translates what the node says, and only
        its own resource leaves."""
        from ..translation import is_stale
        for t in self._translations_of.get(node.node_id, ()):
            data = getattr(t, "data", None) or {}
            field, text, lang = data.get("field"), data.get("text"), data.get("lang")
            pred = self._TRANSLATED_FIELD_PREDICATE.get(field or "")
            if pred is None or not text or not lang:
                continue
            if pred == CRM.P90_has_value and getattr(node, "node_type", None) != "property":
                continue
            if is_stale(g, t):
                self.stats["translations_stale"] = self.stats.get(
                    "translations_stale", 0) + 1
                continue
            ctx.add((node_iri, pred, Literal(text, lang=lang)))
            self.stats["literals_translation"] = self.stats.get(
                "literals_translation", 0) + 1

    def _serialize_translation(self, g: S3DGraph, node: Any,
                               node_iri: URIRef, ctx) -> None:
        """A TranslationNode as its own resource (crm:E33): the text with its
        tag (crm:P190_has_symbolic_content) and its language (crm:P72), what it
        translates (prov:wasDerivedFrom → the node; has_translation leaves as
        crm:P73 from the other side), and the four facts CIDOC has no term for
        — which field, from which language, how, of which text (em:)."""
        data = getattr(node, "data", None) or {}
        lang = data.get("lang")
        text = data.get("text")
        if text:
            ctx.add((node_iri, CRM.P190_has_symbolic_content,
                     Literal(text, lang=lang) if lang else Literal(text)))
        if lang:
            ctx.add((node_iri, CRM.P72_has_language, Literal(lang)))
        for key, pred in (("from_lang", EM.sourceLanguage),
                          ("field", EM.translatedField),
                          ("method", EM.translationMethod),
                          ("source_digest", EM.sourceDigest)):
            if data.get(key):
                ctx.add((node_iri, pred, Literal(str(data[key]))))
        if data.get("review_requested"):
            ctx.add((node_iri, EM.reviewRequested,
                     Literal(True, datatype=XSD.boolean)))
        for e in g.edges:
            if e.edge_type == "has_translation" and e.edge_target == node.node_id:
                ctx.add((node_iri, PROV.wasDerivedFrom,
                         self._node_iri(g.graph_id, e.edge_source)))
        self.stats["translations"] = self.stats.get("translations", 0) + 1

    def summary(self) -> str:
        """One line of what the export did, for the caller's report: what went
        out, and what the language of the texts was. ``definitions_label_only``
        and the literal counts are the ones a reader should look at before
        trusting a projection as complete."""
        s = self.stats
        return (f"{s['graphs']} graphs, {s['nodes']} nodes, "
                f"{s['edges_emitted']} edges emitted, "
                f"{s['edges_skipped_deprecated']} deprecated skipped, "
                f"{s['nodes_unmapped']} nodes unmapped, "
                f"{s['edges_unmapped']} edges unmapped, "
                f"{s['definitions_label_only']} definitions label-only; "
                f"texts tagged {s['literals_tagged_node']} by the node, "
                f"{s['literals_tagged_study']} by the study, "
                f"{s['literals_untagged']} untagged (language never declared)"
                + (f"; {s['translations']} translations "
                   f"({s.get('literals_translation', 0)} literals beside their "
                   f"original, {s.get('translations_stale', 0)} to realign)"
                   if s.get("translations") else ""))

    def _serialize_definition(self, node: Any, node_iri: URIRef, ctx, g=None) -> None:
        """Project the DEFINITION of a unit (datamodel 1.6.9). THE one place.

        What is emitted is not decided here but read from the datamodel entry
        ``StratigraphicNode.properties.definition.rdf``, so changing the
        projection is one line of JSON:

        * the value carries a concept URI →
          ``<unit> <rdf.with_concept> <concept>`` (default ``crm:P2_has_type``)
          and ``<concept> rdf:type <rdf.concept_class>`` (``crm:E55_Type``).
          The label is NOT written on the concept: the concept belongs to its
          vocabulary, which already labels it, and the label resolves at reading.
        * the value carries only a label → ``rdf.label_only`` decides: ``null``
          (default) = no triple, because a word is not a concept and an IRI
          minted for it would claim a vocabulary entry that does not exist; a
          property name (e.g. ``crm:P3_has_note``) = that property with the
          label as a literal. Either way the case is counted in
          ``stats["definitions_label_only"]``.
        * no definition, or a node type that does not declare one → nothing.

        Since node datamodel 1.6.48 the term is read first from the unit's
        PropertyNode ``definition`` (its ``crm:P2_has_type``, the projection declared
        on ``PropertyNode.properties.concept``, the same as the element's);
        the deprecated element ``data.definition`` only when that has none.
        """
        rule = self.datamodel.get_node_element_rule(node, "definition")
        if not rule:
            return
        from ..nodes.stratigraphic_node import definition_parts
        concept = label = None
        if g is not None:
            # 1.6.48 (MICRO-K §A): the term of the unit's PropertyNode
            # `definition` (data.concept) first — the element is deprecated
            from ..definition import of_unit
            d = of_unit(g, node)
            if d["from"] == "property" and (d["concept"] or d["concept_label"]):
                concept, label = d["concept"], d["concept_label"]
        if not (concept or label):
            data = getattr(node, "data", None)
            value = data.get("definition") if isinstance(data, dict) else None
            if value is None:
                value = getattr(node, "definition", None)
            concept, label = definition_parts(value)
        rdf = rule.get("rdf") or {}
        if concept:
            predicate = _resolve_prefixed(rdf.get("with_concept"))
            if predicate is None:
                return
            concept_iri = URIRef(concept)
            ctx.add((node_iri, predicate, concept_iri))
            concept_class = _resolve_prefixed(rdf.get("concept_class"))
            if concept_class is not None:
                ctx.add((concept_iri, RDF.type, concept_class))
        elif label:
            self.stats["definitions_label_only"] += 1
            predicate = _resolve_prefixed(rdf.get("label_only"))
            if predicate is not None:
                ctx.add((node_iri, predicate, Literal(label)))

    @staticmethod
    def typed_value(node: Any, field: str, rule: Dict[str, Any]) -> Optional[str]:
        """The value of a typed node element on ``node`` (``data.<field>``,
        else the rule's ``default``), or None when it is not one of the
        rule's ``values``."""
        data = getattr(node, "data", None)
        value = data.get(field) if isinstance(data, dict) else None
        if not value:
            value = rule.get("default")
        return value if value in (rule.get("values") or {}) else None

    def _serialize_typed_elements(self, node: Any, node_iri: URIRef, ctx) -> None:
        """Project a node element whose value is a TYPE of the EM vocabulary
        (node datamodel 1.6.36, ContinuityNode.properties.end_reason). What is
        emitted is read from the rule's ``rdf``:

        * ``<node> <with_concept> <concepts[value]>`` (crm:P2_has_type) and
          ``<concept> rdf:type <concept_class>`` (crm:E55_Type) — always, the
          default value included: «ignota» is a type too;
        * ``<node> rdf:type <class_when[value]>`` — the CIDOC class the type
          decides (E6, E81, E80, E9, E64 for the end of a unit).

        The property by which the node reaches its unit is the edge's business
        (``_serialize_edge``, is_after ``projection_when``)."""
        for field, rule in self.datamodel.typed_element_rules(node).items():
            value = self.typed_value(node, field, rule)
            if value is None:
                continue
            rdf = rule.get("rdf") or {}
            concept = _resolve_prefixed(rdf["concepts"].get(value))
            predicate = _resolve_prefixed(rdf.get("with_concept"))
            if concept is not None and predicate is not None:
                ctx.add((node_iri, predicate, concept))
                concept_class = _resolve_prefixed(rdf.get("concept_class"))
                if concept_class is not None:
                    ctx.add((concept, RDF.type, concept_class))
            klass = _resolve_prefixed((rdf.get("class_when") or {}).get(value))
            if klass is not None:
                ctx.add((node_iri, RDF.type, klass))

    def _serialize_authority_refs(self, node: Any, node_iri: URIRef, ctx) -> None:
        """Emit `data.authority_refs` as SKOS/OWL alignment triples.

        Each ref ``{uri, authority, label, rank, match}`` becomes
        ``<node> <predicate(match)> <uri>`` where the predicate is chosen by
        match strength (default skos:closeMatch). Non-http URIs are skipped
        (an authority ref must be a resolvable IRI)."""
        data = getattr(node, "data", {}) or {}
        refs = data.get("authority_refs")
        if not isinstance(refs, list):
            return
        for ref in refs:
            if not isinstance(ref, dict):
                continue
            uri = ref.get("uri")
            if not uri or not (isinstance(uri, str)
                               and uri.startswith(("http://", "https://"))):
                continue
            pred = AUTHORITY_MATCH_PREDICATE.get(
                ref.get("match"), DEFAULT_AUTHORITY_PREDICATE)
            ctx.add((node_iri, pred, URIRef(uri)))
            self.stats["authority_refs"] = self.stats.get("authority_refs", 0) + 1

    def _serialize_ai(self, g: S3DGraph, node: Any, node_iri: URIRef, ctx) -> None:
        """Emit ``data.ai_assisted`` and the verification of a node.

        ``em:aiAssistedBy`` → the AuthorAINode, ``em:aiModel``,
        ``em:aiPromptRef`` → the prompt node, one ``em:aiAssistedField`` per
        touched field; ``em:validatedBy`` → the person who verified it and
        ``em:validatedAt``. Only for a node that carries the marker — an
        unverified one reaches here in every round trip, and in a publication
        only when it was forced.

        The VERIFICATION leaves for every node that carries one, AI or not
        (dev27): a manual translation «da rivedere» signed by a person
        (``review_requested`` + ``validated_by``) lost its signature in the
        round trip, because only the AI marker opened this door.
        """
        from ..ai_validation import (VALIDATED_AT, VALIDATED_BY, ai_marker,
                                     touched_fields)
        marker = ai_marker(node)
        data = getattr(node, "data", {}) or {}
        if marker is None:
            self._serialize_validation(g, data, node_iri, ctx)
            return
        if marker.get("by"):
            ctx.add((node_iri, EM.aiAssistedBy,
                     self._node_iri(g.graph_id, marker["by"])))
        if marker.get("model"):
            ctx.add((node_iri, EM.aiModel, Literal(str(marker["model"]))))
        launcher = self._launcher_iri(g, node, marker)
        if launcher is not None:
            # who launched the model (MICRO-SMK1): also where no has_author says it
            ctx.add((node_iri, EM.aiLaunchedBy, launcher))
        if marker.get("prompt_ref"):
            ctx.add((node_iri, EM.aiPromptRef,
                     self._node_iri(g.graph_id, marker["prompt_ref"])))
        for f in touched_fields(node) or []:
            ctx.add((node_iri, EM.aiAssistedField, Literal(f)))
        if not (marker.get("by") or marker.get("model")
                or marker.get("prompt_ref") or touched_fields(node)):
            # the fact without its detail still has to be stated
            ctx.add((node_iri, EM.aiAssistedField, Literal("*")))
        self._serialize_validation(g, data, node_iri, ctx)

    def _launcher_iri(self, g: S3DGraph, node: Any, marker: Dict[str, Any]):
        """``ai_assisted.launched_by`` as an IRI (MICRO-SMK1): the node of the
        person when the graph has it, else the ORCID iD it names, else None."""
        from ..ai_validation import launcher_of
        from ..editorial import normalize_orcid
        said = marker.get("launched_by")
        if not said:
            return None
        who = launcher_of(g, node)
        if who is not None:
            return self._node_iri(g.graph_id, who.node_id)
        orcid = normalize_orcid(said)
        return URIRef(f"https://orcid.org/{orcid}") if orcid else None

    def _serialize_validation(self, g: S3DGraph, data: Dict[str, Any],
                              node_iri: URIRef, ctx) -> None:
        """``em:validatedBy`` (+ ``prov:wasInfluencedBy``) and ``em:validatedAt``."""
        from ..ai_validation import VALIDATED_AT, VALIDATED_BY
        if data.get(VALIDATED_BY):
            ctx.add((node_iri, EM.validatedBy,
                     self._node_iri(g.graph_id, data[VALIDATED_BY])))
            ctx.add((node_iri, PROV.wasInfluencedBy,
                     self._node_iri(g.graph_id, data[VALIDATED_BY])))
        if data.get(VALIDATED_AT):
            ctx.add((node_iri, EM.validatedAt,
                     Literal(str(data[VALIDATED_AT]), datatype=XSD.dateTime)))
        if data.get(VALIDATED_BY):
            self._emit_auth(node_iri, data, "validated_auth", EM.validatedVia, ctx)

    @staticmethod
    def _emit_auth(node_iri: URIRef, data: Dict[str, Any], key: str,
                   predicate: URIRef, ctx) -> None:
        """How the hand of a signature had entered (dev27, *l'accesso sul
        campo*): ``<node>/auth/<created|modified|validated>`` with
        ``em:authMode`` (``orcid`` | ``node_password`` | ``declared``) and, for the node's
        password, ``em:attestedBy`` (the node that attests it). A derived IRI,
        never a node of the graph (it carries no dcterms:identifier)."""
        how = data.get(key)
        if not isinstance(how, dict) or not how.get("mode"):
            return
        ref = URIRef(f"{node_iri}/auth/{key.split('_', 1)[0]}")
        ctx.add((node_iri, predicate, ref))
        ctx.add((ref, EM.authMode, Literal(str(how["mode"]))))
        if how.get("attested_by"):
            ctx.add((ref, EM.attestedBy, Literal(str(how["attested_by"]))))

    def _serialize_editorial(self, node: Any, node_iri: URIRef, ctx) -> None:
        """Emit the last-hand stamps (AUDIT1) as PROV-O.

        ``created_by`` → ``em:createdBy`` AND the plain ``prov:wasAttributedTo``;
        ``modified_by`` → ``em:lastEditedBy`` (a subproperty of the same);
        ``created_at`` → ``prov:generatedAtTime``;
        ``modified_at`` → ``em:modifiedAt`` and ``dcterms:modified``.

        The pairs are deliberate. The em: predicates are what the round-trip
        reads, because ``prov:wasAttributedTo`` alone cannot say WHICH hand it
        was; the PROV/DC ones are what a reader who never heard of EM gets for
        free. Nothing is emitted for a field the node does not carry: these
        stamps are automatic, and an automatic "unknown" written into a store is
        an invented record.

        The agent is the ORCID iD as an IRI — an ORCID iD IS a URL, so there is
        no minting to do. A ``*_by`` that is not a well-formed iD is written as a
        literal instead of being dropped: it is still the only trace of who was
        editing.
        """
        data = getattr(node, "data", {}) or {}
        if not isinstance(data, dict):
            return
        from ..editorial import normalize_orcid

        def agent(value: Any):
            orcid = normalize_orcid(value)
            return URIRef(f"https://orcid.org/{orcid}") if orcid else Literal(str(value))

        created_by = data.get("created_by")
        if created_by:
            who = agent(created_by)
            ctx.add((node_iri, EM.createdBy, who))
            ctx.add((node_iri, PROV.wasAttributedTo, who))
        modified_by = data.get("modified_by")
        if modified_by:
            ctx.add((node_iri, EM.lastEditedBy, agent(modified_by)))
        created_at = data.get("created_at")
        if created_at:
            ctx.add((node_iri, PROV.generatedAtTime,
                     Literal(str(created_at), datatype=XSD.dateTime)))
        modified_at = data.get("modified_at")
        if modified_at:
            stamp = Literal(str(modified_at), datatype=XSD.dateTime)
            ctx.add((node_iri, EM.modifiedAt, stamp))
            ctx.add((node_iri, DCTERMS.modified, stamp))
        self._emit_auth(node_iri, data, "created_auth", EM.createdVia, ctx)
        self._emit_auth(node_iri, data, "modified_auth", EM.modifiedVia, ctx)
        # P4.1 · the TOMBSTONE. A deletion is a fact somebody stated, with a hand
        # and an instant, and a projection that dropped it would publish a graph
        # in which the deletion never happened — which is how a deleted node
        # comes back from a triplestore. Emitted only when the node carries one.
        removed = data.get("removed")
        if isinstance(removed, dict) and removed.get("ts"):
            ctx.add((node_iri, EM.removedAt,
                     Literal(str(removed["ts"]), datatype=XSD.dateTime)))
            if removed.get("by"):
                ctx.add((node_iri, EM.removedBy, agent(removed["by"])))

    @staticmethod
    def _dtc_kind_mapping(node: Any, node_type: Optional[str]
                          ) -> Optional[Tuple[URIRef, List[URIRef]]]:
        """``(class, superclasses)`` an ACQUISITION takes from its kind, or
        ``None`` for the class mapping (em_visual_rules 1.6.24,
        ``dtc_kinds.acquisition.<kind>.mapping``). A capture is not a transfer:
        a photograph or a scan is a crmdig:D2 Digitization Process, a survey a
        crmdig:D11 Digital Measurement Event, a drawing or a sheet made by hand
        a crm:E65 Creation. A retrieval declares nothing and stays the D12 of
        DTCAcquisitionNode."""
        if node_type != "dtc_acquisition":
            return None
        from ..utils.utils import get_dtc_kind_mapping
        kind = (getattr(node, "data", None) or {}).get("dtc_kind")
        mapping = get_dtc_kind_mapping(kind) if isinstance(kind, str) else None
        primary = _resolve_prefixed(mapping.get("cidoc")) if mapping else None
        if primary is None:
            return None
        supers = [iri for iri in (_resolve_prefixed(sc)
                                  for sc in mapping.get("subclass_of") or [])
                  if iri is not None]
        return primary, supers

    def _compute_primary_iri(self, node: Any, cls_name: str,
                             node_type: Optional[str]) -> Optional[URIRef]:
        """
        Resolve the rdf:type primary IRI for a node, applying conditional rules.

        Conditional rule for PropertyNode:
            The qualia-type-specific class (looked up in em_qualia_types.json)
            takes precedence over the generic PropertyNode default class
            (typically crm:E54_Dimension). Without this, an aesthetic_value
            property would be typed as BOTH crm:E54_Dimension (PropertyNode
            default) and crminf:I4_Proposition_Set (qualia-specific), which is
            semantically misleading: aesthetic value is NOT a dimension.

        Lookup key resolution (PropertyNode):
            The s3dgraphy graphml importer preserves raw graphml data
            (``node.name`` carries the NodeLabel, ``node.property_type`` is
            the default "string" unless populated by the
            ``_s3d_property_metadata`` side channel). To enrich at export
            time without burdening the importer with vocabulary knowledge,
            we try the lookup key in this order:
              1. ``node.property_type`` if explicitly set (not "string")
              2. ``node.name`` if available (the yEd NodeLabel — qualia
                 identifier in EM convention)
            Either string is resolved through the multi-step graceful
            matcher in ``_Datamodel.get_qualia_crm_iri`` (exact / dot-split
            / lowercase). Falls back to the generic node datamodel mapping
            when no qualia term matches (e.g. custom labels like
            "lenght_pipe" stay as em:Qualia + crm:E1_CRM_Entity).
        """
        if node_type == "property":
            ptype = getattr(node, "property_type", None)
            # Treat the default "string" sentinel as "unset" — the importer
            # leaves it on the PropertyNode constructor default when no
            # side-channel metadata is present.
            if ptype and ptype.lower() != "string":
                qualia_iri = self.datamodel.get_qualia_crm_iri(ptype)
                if qualia_iri is not None:
                    return qualia_iri
            # Fall back to NodeLabel (em yEd convention: label IS the qualia id)
            name = getattr(node, "name", None)
            if name:
                qualia_iri = self.datamodel.get_qualia_crm_iri(name)
                if qualia_iri is not None:
                    return qualia_iri
        return self.datamodel.get_node_primary_iri(cls_name)

    def _declared_crs(self) -> Optional[str]:
        """The coordinate system the graph being written DECLARES: the EPSG of
        its geo_position (``data.epsg``), as ``EPSG:<n>``; None when it
        declares none. Cached per graph (MICRO-PT23)."""
        g = getattr(self, "_current_graph", None)
        if g is None:
            return None
        cache = self.__dict__.setdefault("_declared_crs_cache", {})
        key = id(g)
        if key not in cache:
            crs = None
            for n in getattr(g, "nodes", []):
                if getattr(n, "node_type", None) == "geo_position":
                    epsg = (getattr(n, "data", None) or {}).get("epsg") or getattr(n, "epsg", None)
                    if epsg not in (None, "", 0, "0"):
                        text = str(epsg).strip()
                        crs = text if text.lower().startswith("epsg:") else f"EPSG:{text}"
                        break
            cache[key] = crs
        return cache[key]

    def _graph_default_unit(self, quale: Any) -> Optional[str]:
        """MICRO-SMK4 · the unit a value of ``quale`` without a unit written is
        in: the quale's ``default_unit`` (m, m2, m3) said in the unit of the
        graph being written (``quantities.graph_unit``: metres, or the
        ``measure_unit`` its GeoPositionNode declares), e.g. ``cm2`` for an
        area in a graph in centimetres. None for a quale without one. The unit
        of the graph is read once per graph."""
        from .. import quantities as Q
        base = Q.canonical(Q.default_unit(quale))
        if not base or base not in Q.UNITS or Q.UNITS[base][0] not in Q.POWERS:
            return base
        g = getattr(self, "_current_graph", None)
        cache = self.__dict__.setdefault("_graph_unit_cache", {})
        if id(g) not in cache:
            cache[id(g)] = Q.graph_unit(g)
        return cache[id(g)] + Q.POWERS[Q.UNITS[base][0]]

    def _serialize_type_specific(self, node: Any, node_type: Optional[str],
                                 node_iri: URIRef, ctx,
                                 graph_id: Optional[str] = None) -> None:
        data = getattr(node, "data", {}) or {}

        from ..geometry.transform import TRANSFORM_NODE_TYPES
        if node_type in TRANSFORM_NODE_TYPES and isinstance(data.get("transform"), dict):
            from ..geometry.proxy import is_pose_only
            g = getattr(self, "_current_graph", None)
            self._emit_transform(
                node_iri, data["transform"], ctx,
                keep_identity=lambda: g is not None and is_pose_only(g, node.node_id))

        if node_type == "comment":
            # MICRO-COL8 · a working note: its text is the description, what it
            # is about its edges (crm:P129); here its state and its date
            from ..notes import OPEN
            ctx.add((node_iri, EM.noteState, Literal(str(data.get("state") or OPEN))))
            if data.get("date"):
                ctx.add((node_iri, DCTERMS.created, Literal(str(data["date"]))))

        if node_type == "narrative":
            # EM Narrative (DP-79) — the PROJECTION side of the two-tier model.
            # Authoring happens on the property graph; here we only restate what
            # it already says, in RDF terms.
            #
            # The chapters are NOT projected as a structure: their order and
            # nesting are an authoring concern, and reifying every block as a
            # resource would put a document tree into a knowledge graph for no
            # query anyone wants to run. What IS projected is the thing worth
            # asking about — WHICH resources this narrative cites — as
            # P67_refers_to, the same reference hinge used everywhere else in
            # EM. That makes "which narratives cite this US" a one-line SPARQL
            # query instead of a text search.
            lang = data.get("lang")
            if lang:
                ctx.add((node_iri, CRM.P72_has_language, Literal(lang)))
            for key, prop in (("version", CRM.P3_has_note),):
                value = data.get(key)
                if value:
                    ctx.add((node_iri, prop, Literal(f"{key}: {value}")))
            # Authorship and endorsement (N4). Both are projected because both
            # are claims ABOUT the text that a reader is entitled to check:
            # who wrote it, and whether a person has vouched for it. The
            # per-block state is not reified — a block is not a resource — but
            # the agents are, so "which narratives has this person endorsed"
            # and "what did this model write" are answerable.
            for author_id in (node.author_refs()
                              if hasattr(node, "author_refs")
                              else _narrative_authors_from_data(data)):
                if graph_id is None:
                    break
                ctx.add((node_iri, PROV.wasAttributedTo,
                         self._node_iri(graph_id, author_id)))
            for validator_id in (_narrative_validators(node, data)):
                if graph_id is None:
                    break
                ctx.add((node_iri, PROV.wasInfluencedBy,
                         self._node_iri(graph_id, validator_id)))
                self.stats["narrative_endorsements"] = self.stats.get(
                    "narrative_endorsements", 0) + 1
            # An unendorsed AI draft says so, in the graph as on the page: the
            # absence of a validator is the state, and stating it means a
            # consumer cannot mistake a draft for something someone stands
            # behind.
            pending = (len(node.pending_validation())
                       if hasattr(node, "pending_validation")
                       else 0)
            if pending:
                ctx.add((node_iri, EM.pendingValidation, Literal(pending)))

            refs = node.referenced_ids() if hasattr(node, "referenced_ids") \
                else _narrative_refs_from_data(data)
            for ref in refs:
                if graph_id is None:
                    break
                ctx.add((node_iri, CRM.P67_refers_to,
                         self._node_iri(graph_id, ref)))
                self.stats["narrative_references"] = self.stats.get(
                    "narrative_references", 0) + 1
            return

        if node_type == "property":
            # rdf:type already emitted by _compute_primary_iri (qualia-specific
            # class takes precedence over PropertyNode default).
            #
            # Value resolution: prefer node.value when set & non-empty;
            # fall back to node.description for legacy graphml where the
            # description data field encodes the value (yEd has no separate
            # "value" socket on annotation-style PropertyNodes).
            from ..value_range import declared_unit, own_value, range_of
            rng = range_of(node)
            raw_value = getattr(node, "value", None) if rng is None else own_value(node)
            if rng is None and (raw_value is None or (isinstance(raw_value, str) and not raw_value.strip())):
                raw_value = getattr(node, "description", None)
            ptype_raw = getattr(node, "property_type", None)
            from .rdf_reading_act import PARAM_QUALIA, emit_parameter, typed_literal
            if ptype_raw in PARAM_QUALIA and getattr(node, "value", None) is not None:
                # MICRO-MIS2 · a parameter's value keeps its type (a number, a
                # boolean, an object as rdf:JSON): the descriptor of a
                # computation comes back as it was
                ctx.add((node_iri, CRM.P90_has_value, typed_literal(node.value)))
            elif raw_value is not None and (not isinstance(raw_value, str) or raw_value.strip()):
                # prose qualia (narrative_content) carry their language; a code
                # (inventory_number) or a number never does
                ctx.add((node_iri, CRM.P90_has_value,
                         self._text_literal(node, "value", raw_value)
                         if isinstance(raw_value, str) else Literal(raw_value)))
            if ptype_raw in PARAM_QUALIA:
                emit_parameter(node, node_iri, ctx)

            # Qualia type identifier — same key resolution as _compute_primary_iri:
            # property_type if non-default, otherwise the NodeLabel (name).
            ptype = getattr(node, "property_type", None)
            if not ptype or ptype.lower() == "string":
                ptype = getattr(node, "name", None)
            if ptype:
                ctx.add((node_iri, EM.hasQualiaType, Literal(ptype)))
            # 1.6.39 · a footprint (qualia 1.6.10) is a WKT literal with its CRS
            # inside: it leaves also as GeoSPARQL geometry, the form a triplestore
            # with a spatial index reads — the region's 3D reading does the same.
            if (ptype or "").lower() == "footprint" and isinstance(raw_value, str):
                from ..geometry.wkt import is_polygon_wkt
                if is_polygon_wkt(raw_value):
                    geom = URIRef(str(node_iri) + "/geometry")
                    ctx.add((node_iri, GEO.hasGeometry, geom))
                    ctx.add((geom, RDF.type, GEO.Geometry))
                    # MICRO-CRS2: here in the order of the EPSG register; the
                    # P90 above stays the value of the em.json, east, north
                    emit_wkt(geom, GEO.asWKT, raw_value.strip(), ctx, self.report)
            # MICRO-PT23 (PT19 §8b) · absolute_position, ONE value [E, N] with
            # data.crs, left as P90 Literal(list) and LOST its CRS: it leaves
            # also on the footprint's road — <prop> geo:hasGeometry
            # <prop/geometry>, geo:asWKT "<CRS IRI> POINT (E N)", the numbers
            # in the order of the EPSG register (MICRO-CRS2). The CRS is
            # the node's data.crs (the head's, written by the place combiner),
            # else the coordinate system the graph declares (its geo_position
            # EPSG); with neither, no geometry (no CRS is asserted that nobody
            # declared) and the value stays only as P90.
            if (ptype or "").lower() == "absolute_position":
                crs = data.get("crs") or self._declared_crs()
                if crs:
                    from ..geometry.wkt import WktError, position_to_wkt
                    try:
                        wkt = position_to_wkt(raw_value, crs)
                    except WktError:
                        wkt = None
                    if wkt:
                        geom = URIRef(str(node_iri) + "/geometry")
                        ctx.add((node_iri, GEO.hasGeometry, geom))
                        ctx.add((geom, RDF.type, GEO.Geometry))
                        emit_wkt(geom, GEO.asWKT, wkt, ctx, self.report)
            # MICRO-PT75 · a DIMENSION quale (its class is crm:E54_Dimension:
            # length, width, thickness …) leaves whole, as CIDOC writes a
            # measure (ECHOES D7.1 Fig. 11): <dim> P2 has type → an E55 named
            # after the quale, P90 has value → the number, P91 has unit → the
            # E58 of data.unit (a QUDT IRI when the table knows it). In the EM
            # graph it stays a quale with its value and unit (PT72).
            is_dimension = bool(ptype) and \
                self.datamodel.get_qualia_crm_iri(ptype) == CRM.E54_Dimension
            if (raw_value is not None or rng) and is_dimension:
                unit = data.get("unit") or (declared_unit(node) if rng else None)
                if not unit and not declared_unit(node):
                    # MICRO-SMK4 · no unit written: the unit of the graph
                    # (metres, or GeoPositionNode.measure_unit) at the power of
                    # the quale, when the quale has a default_unit
                    unit = self._graph_default_unit(ptype)
                self._emit_dimension_shape(node_iri, ptype, raw_value, unit, ctx)
            # MICRO-COL10 · a value between two limits: P90a and P90b, on an
            # E54 (their domain) whatever the quale is
            if rng:
                for side, pred in (("min", CRM.P90a_has_lower_value_limit),
                                   ("max", CRM.P90b_has_upper_value_limit)):
                    if side in rng:
                        ctx.add((node_iri, pred, typed_literal(rng[side])))
                if not is_dimension:
                    ctx.add((node_iri, RDF.type, CRM.E54_Dimension))
                    # the unit written, else the unit of the graph for a quale
                    # with a default_unit (MICRO-SMK4; not projected in SMK3)
                    self._emit_unit(node_iri, declared_unit(node) or self._graph_default_unit(ptype), ctx)

        # BUGFIX (2026-08-11, found by the RDF round-trip): the branch tested for
        # "epoch", but EpochNode.node_type is "EpochNode" — so it NEVER fired and
        # no epoch ever carried its bounds or its colour into RDF. A projection of
        # an EM graph without its chronology is missing the thing EM is about, and
        # nothing downstream could have restored it. Both spellings are accepted
        # now; the fix only ADDS triples.
        elif node_type in ("EpochNode", "epoch"):
            start = getattr(node, "start_time", None)
            end = getattr(node, "end_time", None)
            color = getattr(node, "color", None)
            if start is not None:
                ctx.add((node_iri, CRM["P82a_begin_of_the_begin"], Literal(start)))
            if end is not None:
                ctx.add((node_iri, CRM["P82b_end_of_the_end"], Literal(end)))
            if color:
                ctx.add((node_iri, CRM.P90_has_value, Literal(color)))

        elif node_type == "horizon":
            # MICRO-CID3 · an SP10 is an E52, the domain of both properties. The
            # colour, the order and the flag are of the screen: em.json only
            for key, pred in (("start_time", "P82a_begin_of_the_begin"),
                              ("end_time", "P82b_end_of_the_end")):
                value = getattr(node, key, None)
                if value is not None:
                    ctx.add((node_iri, CRM[pred], Literal(value)))

        elif node_type == "periodization":
            # MICRO-CID3 · the range of P70i is E31: a web address is the
            # document, any other text the label of a document of its own
            source = self._to_text(data.get("source"))
            if source:
                is_address = (source.startswith(("http://", "https://"))
                              and len(source.split()) == 1
                              and not _IRI_FORBIDDEN.intersection(source))
                doc = URIRef(source if is_address else f"{node_iri}/source")
                ctx.add((node_iri, CRM.P70i_is_documented_in, doc))
                ctx.add((doc, RDF.type, CRM.E31_Document))
                if not is_address:
                    ctx.add((doc, RDFS.label, Literal(source)))

        elif node_type == "author":
            orcid = data.get("orcid")
            if orcid and orcid != "noorcid":
                ctx.add((node_iri, CRM.P48_has_preferred_identifier, Literal(orcid)))
                self._emit_orcid_verification(node_iri, data, ctx)
            surname = data.get("surname")
            if surname and surname != "nosurname":
                # P1_is_identified_by, not P131: P131 was deprecated in CRM 7.x
                # along with E82 Actor Appellation and is not declared in 7.1.3,
                # so the triple went out on a dead IRI (repaired 2026-09-21).
                ctx.add((node_iri, CRM.P1_is_identified_by, Literal(surname)))

        elif node_type == "author_ai":
            orcid = data.get("orcid")
            if orcid and orcid != "noorcid":
                ctx.add((node_iri, CRM.P48_has_preferred_identifier, Literal(orcid)))
                self._emit_orcid_verification(node_iri, data, ctx)
            model = data.get("model")
            if model:
                ctx.add((node_iri, EM.modelIdentifier, Literal(model)))
            prompt = data.get("prompt_reference")
            if prompt:
                ctx.add((node_iri, EM.promptReference, Literal(prompt)))

        elif node_type == "license":
            ltype = data.get("license_type")
            if ltype:
                ctx.add((node_iri, CRM.P2_has_type, Literal(ltype)))
            url = data.get("url")
            if url:
                if isinstance(url, str) and url.startswith(("http://", "https://")):
                    ctx.add((node_iri, RDFS.seeAlso, URIRef(url)))
                else:
                    ctx.add((node_iri, RDFS.seeAlso, Literal(url)))

        elif node_type == "embargo":
            start = data.get("embargo_start")
            end = data.get("embargo_end")
            if start:
                ctx.add((node_iri, CRM["P82a_begin_of_the_begin"], Literal(start)))
            if end:
                ctx.add((node_iri, CRM["P82b_end_of_the_end"], Literal(end)))
            reason = data.get("reason")
            if reason:
                ctx.add((node_iri, RDFS.comment, Literal(reason)))

        elif node_type == "resource":
            url = data.get("url")
            url_type = data.get("url_type")
            if url:
                if isinstance(url, str) and url.startswith(("http://", "https://")):
                    ctx.add((node_iri, RDFS.seeAlso, URIRef(url)))
                else:
                    ctx.add((node_iri, RDFS.seeAlso, Literal(url)))
            if url_type:
                ctx.add((node_iri, CRM.P2_has_type, Literal(url_type)))
            # DTC OUTPUT (slice b): a ResourceNode that is a DTC output — carries
            # data.dtc_kind — is the produced digital object (Resource). Beyond
            # its E73/url it is a crmdig:D1_Digital_Object / prov:Entity (the
            # process prov:generated it via dtc_had_output) and its kind projects
            # as crm:P2_has_type. RM/Document referencing it keep their own types.
            dtc_kind = data.get("dtc_kind")
            if dtc_kind:
                ctx.add((node_iri, RDF.type, CRMDIG.D1_Digital_Object))
                ctx.add((node_iri, RDF.type, PROV.Entity))
                ctx.add((node_iri, CRM.P2_has_type, Literal(dtc_kind)))
            # SHELF1 · integrity and the three fences. Emitted only when
            # RECORDED — absent means nobody said, and a default written into a
            # store becomes an assertion that travels. (The sane reading lives
            # in `ResourceNode.effective_scope`, on the consumer's side.)
            checksum = data.get("checksum")
            if checksum:
                ctx.add((node_iri, EM.checksum, Literal(str(checksum))))
            scope = data.get("scope")
            if scope:
                ctx.add((node_iri, EM.resourceScope, Literal(str(scope))))
            # MICRO-RIP4 · the name of the site it comes from, beside the fence
            # (only when known: not known stays not known)
            origin_site = data.get("origin_site")
            if isinstance(origin_site, str) and origin_site.strip():
                ctx.add((node_iri, EM.originSite, Literal(origin_site.strip())))
            residency = data.get("residency")
            if residency:
                ctx.add((node_iri, EM.residency, Literal(str(residency))))
            # dev29 (A4, measured on San Pietro): how the bytes are packed, which
            # tier they are, what the digest covers and the digest of a tree's
            # content — four declarations the round trip lost. Emitted only when
            # recorded, as the fences above (never the effective_* fallbacks).
            self._emit_resource_packing(node_iri, data, ctx)
            self._emit_version(node_iri, data,
                               getattr(self, "_lod_levels", {}).get(node.node_id), ctx)
            # dev27 (il testo, la risorsa e la selezione): the language(s) of
            # the CONTENT of the file — one dcterms:language each. Not
            # em:originalLanguage: the file's language is not the language of
            # the resource's own description, which stays in the cascade.
            from ..language import content_languages
            for tag in content_languages(node):
                ctx.add((node_iri, DCTERMS.language, Literal(tag)))
            if data.get("checksum_at"):
                ctx.add((node_iri, EM.checksumAt,
                         Literal(str(data["checksum_at"]), datatype=XSD.dateTime)))
            self._emit_addresses(node, node_iri, data, ctx)

        elif node_type == "resource_file":
            # ONE FILE of a resource (E.D. 2026-09-30): where its bytes are and
            # their digest, with the same two properties the resource uses. The
            # role and the relative path are on the has_file EDGE, not here.
            url = data.get("url")
            if url:
                if isinstance(url, str) and url.startswith(("http://", "https://")):
                    ctx.add((node_iri, RDFS.seeAlso, URIRef(url)))
                else:
                    ctx.add((node_iri, RDFS.seeAlso, Literal(url)))
            checksum = data.get("checksum")
            if checksum:
                ctx.add((node_iri, EM.checksum, Literal(str(checksum))))

        elif node_type == "LocationNodeGroup":
            # The kind (toponym / study / functional) is the discriminator of the
            # spatial plane and is REQUIRED by the constructor — a Location
            # without it cannot be rebuilt. It was not projected at all, so a
            # Location came back as a bare Node. The datamodel already declared
            # how ("E53 Place + E55 Type (kind classifier via P2_has_type)"); this
            # emits what that mapping says.
            kind = getattr(node, "kind", None) or data.get("kind")
            if kind:
                ctx.add((node_iri, CRM.P2_has_type, Literal(kind)))
            # propagation is real data too (additive vs substitutive changes what
            # the membership MEANS), and only stated when it is not the default —
            # a triple per node saying "the usual" is noise.
            propagation = getattr(node, "propagation", None) or data.get("propagation")
            if propagation and propagation != "additive":
                ctx.add((node_iri, EM.propagation, Literal(propagation)))
            # 1.6.39 · D-LG5: a virtual site (level sito, data.virtual) is also an
            # em:VirtualSite (E89 + E27), the only CRMem term the LG asks.
            attrs = getattr(node, "attributes", None) or {}
            level = attrs.get("level") or data.get("level")
            if level == "sito" and (attrs.get("virtual") or data.get("virtual")):
                ctx.add((node_iri, RDF.type, EM.VirtualSite))

        elif node_type == "geo_position":
            # MICRO-CAP2 (E.D. 28 Dec 2026, 10:58): the EPSG code is a crm:E55
            # with the IRI the OGC register publishes, no longer a text
            from .rdf_control_points import emit_crs_type
            emit_crs_type(node_iri, data.get("epsg"), ctx)
            # The shift is the anchor of the scene-local frame, and `rotation`
            # (G1) is its azimuth — clockwise degrees from north, 0 = north up.
            # Projecting the shift without the rotation would describe an
            # orientation the scene does not have, so it travels with it.
            for axis in ("shift_x", "shift_y", "shift_z", "rotation"):
                v = data.get(axis)
                if v is not None:
                    ctx.add((node_iri, EM[axis], Literal(v)))
            # MICRO-SMK4 · the unit of the lengths of the graph, when declared
            # (MICRO-SMK3); absent = metres, and nothing is written
            mu = data.get("measure_unit")
            if mu not in (None, ""):
                ctx.add((node_iri, EM.measureUnit, Literal(str(mu))))

        elif node_type == "semantic_shape":
            # PROXY-AS-PROPERTY (v1.6.3): the SemanticShape is the PAYLOAD of a
            # geometry property, so the numbers are the whole point of the node
            # and the projection dropped them — a proxy came back from the store
            # as an empty shape with a label. Now they travel.
            #
            # One literal per hull and per sphere rather than one blob: they are
            # separate objects, and a consumer reading "the third hull" should
            # not have to parse a container to get at it. Coordinates are
            # space-separated with fixed precision, for the same reason the 2D
            # selector has fixed precision — this string is what the round-trip
            # compares.
            for part in (getattr(node, "convexshapes", None) or []):
                ctx.add((node_iri, EM.convexShape,
                         Literal(" ".join(f"{float(v):.6f}" for v in part))))
            for sphere in (getattr(node, "spheres", None) or []):
                ctx.add((node_iri, EM.sphere,
                         Literal(" ".join(f"{float(v):.6f}" for v in sphere))))
            shape_type = getattr(node, "type", None)
            if shape_type:
                ctx.add((node_iri, CRM.P2_has_type, Literal(shape_type)))
            # The .glb of a proxy is a proxy_model RESOURCE (connections
            # 1.6.28): it leaves with that ResourceNode (rdfs:seeAlso + P2) and
            # the shape's has_linked_resource edge (crm:P67_refers_to), like an
            # RM's bytes. A LEGACY url still on an in-memory shape (a graph not
            # opened from an em.json, so never migrated) is kept as it always
            # was, with the ResourceNode's own predicate.
            url = getattr(node, "url", None) or (data.get("url") if data else None)
            if url:
                if isinstance(url, str) and url.startswith(("http://", "https://")):
                    ctx.add((node_iri, RDFS.seeAlso, URIRef(url)))
                else:
                    ctx.add((node_iri, RDFS.seeAlso, Literal(url)))

        elif node_type == "annotation_region":
            # The geometry travels as ONE selector literal (Media Fragment for a
            # rect, SVG-style point list for a polygon), not as a bag of numbers:
            # a consumer outside EM can resolve `xywh=percent:…` against the
            # image without knowing anything about this datamodel, and the string
            # is derived from the node's own fields rather than stored twice.
            #
            # Since 2026-10-06 the node is the place of ANY reading
            # (geometry_kind). A passage has a selector too (RFC 5147
            # `char=s,e`); the 3D kinds have none — their vertices leave as a
            # GeoSPARQL WKT literal (below) — so an empty selector is emitted
            # as nothing. The kind itself travels as the
            # P2_has_type a region2d uses for its shape_kind: one type per node.
            selector = getattr(node, "selector", None)
            sel = selector() if callable(selector) else ""
            if sel:
                ctx.add((node_iri, EM.hasSelector, Literal(sel)))
            geometry_kind = getattr(node, "geometry_kind", None) or "region2d"
            shape_kind = getattr(node, "shape_kind", None)
            if geometry_kind != "region2d":
                ctx.add((node_iri, CRM.P2_has_type, Literal(geometry_kind)))
            elif shape_kind:
                ctx.add((node_iri, CRM.P2_has_type, Literal(shape_kind)))
            if geometry_kind == "passage":
                self._emit_passage_quote(node_iri, node, ctx)
            if geometry_kind in ("point", "line", "polyline", "surface"):
                # node datamodel 1.6.15: the vertices are the node's, and leave
                # as ONE GeoSPARQL literal (the 3D twin of the 2D Media
                # Fragment): <region> geo:hasGeometry <region/geometry>, which
                # geo:asWKT "<CRS IRI> POINT Z / LINESTRING Z (…)". Above the
                # threshold there are no coords: the .glb resource leaves with
                # its has_linked_resource (P67), and the count says what is in it.
                coords = getattr(node, "coords", None) or data.get("coords")
                if coords:
                    from ..geometry.wkt import coords_to_wkt
                    geom = URIRef(str(node_iri) + "/geometry")
                    ctx.add((node_iri, GEO.hasGeometry, geom))
                    ctx.add((geom, RDF.type, GEO.Geometry))
                    # 1.6.93 (MICRO-RIP5): a surface of several rings leaves
                    # as one MULTIPOLYGON Z literal
                    rings = getattr(node, "rings", None) or data.get("rings")
                    emit_wkt(geom, GEO.asWKT,
                             coords_to_wkt(geometry_kind, coords, getattr(node, "crs", None),
                                           rings=rings if geometry_kind == "surface" else None),
                             ctx, self.report)
                vc = getattr(node, "vertex_count", None)
                if vc is not None:
                    ctx.add((node_iri, EM.vertexCount,
                             Literal(int(vc), datatype=XSD.nonNegativeInteger)))
                if getattr(node, "length", None) is not None:
                    self._emit_measure(node_iri, node, ctx)
                if getattr(node, "area", None) is not None:
                    # 1.6.50: a surface's area and perimeter, the same E54 shape
                    self._emit_measure(node_iri, node, ctx, kind="area",
                                       value=node.area,
                                       unit=data.get("area_unit") or f"{node.unit or 'm'}2")
                    if getattr(node, "perimeter", None) is not None:
                        self._emit_measure(node_iri, node, ctx, kind="perimeter",
                                           value=node.perimeter)
            # Page 0 is emitted as NOTHING. A plain image has no page, and
            # asserting `onPage 0` for every region would put a fact in the store
            # that nobody stated — and the importer defaults to 0 anyway, so the
            # round-trip is exact either way.
            page = getattr(node, "page", 0)
            if page:
                ctx.add((node_iri, EM.onPage,
                         Literal(int(page), datatype=XSD.nonNegativeInteger)))

        elif node_type == "study":
            # node datamodel 1.6.83 (MICRO-PT88): the question the study sets
            # out to answer is the reason for carrying it out — crm:P17 to a
            # crm:E89 Propositional Object minted under the study (no
            # dcterms:identifier: not a node), its text crm:P190, tagged as
            # every text of the study is
            question = self._to_text(data.get("research_question"))
            if question:
                from ..language import node_language
                q_iri = URIRef(f"{node_iri}/research_question")
                ctx.add((node_iri, CRM.P17_was_motivated_by, q_iri))
                ctx.add((q_iri, RDF.type, CRM.E89_Propositional_Object))
                ctx.add((q_iri, CRM.P190_has_symbolic_content,
                         self._tagged(question, node_language(node))))

        elif node_type == "extractor":
            source = getattr(node, "source", None)
            if source:
                ctx.add((node_iri, CRMINF.J7_is_based_on_evidence_from, Literal(source)))
            self._emit_belief_skeleton(node_iri, ctx)
            # MICRO-MIS2 · the point's role, the technique, the place read in
            # the scene and the reading of a property — CIDOC terms, no em:
            from .rdf_reading_act import emit_extractor
            emit_extractor(self._current_graph, node, node_iri,
                           lambda nid: self._node_iri(graph_id, nid), ctx)

        elif node_type == "combiner":
            self._emit_belief_skeleton(node_iri, ctx)
            # MICRO-MIS2 · the technique, and per family the procedure its
            # parameters set (rdf:Seq in their order) and its description
            from .rdf_reading_act import emit_combiner
            emit_combiner(self._current_graph, node, node_iri,
                          lambda nid: self._node_iri(graph_id, nid), ctx)

        # Same family of gap: DTCAcquisitionNode (crmdig:D12 ⊂ D7) carries the
        # same `dtc_kind` fact and had no branch, so an acquisition's kind was
        # dropped while a process's was kept.
        elif node_type in ("dtc_process", "dtc_acquisition"):
            # DTC substrate profile (ECHOES): the process kind (e.g.
            # transformation) projects as crm:P2_has_type. The rdf:type
            # (crmdig:D7 + prov:Activity) is emitted from em_extension by the
            # generic pass. INPUT and OUTPUT kinds are handled in the `link`
            # branch (both are Resources/LinkNodes).
            kind = data.get("dtc_kind")
            if kind:
                ctx.add((node_iri, CRM.P2_has_type, Literal(kind)))
            # dev29 (A4): what the step DECLARES — the word of whoever did the
            # gesture, how it was applied, with which software. `parameters` and
            # `software` are structured (a dict, a list of dicts carrying the
            # commit) and leave as ONE rdf:JSON literal each: the stamp format
            # owns their shape, and RDF only has to carry it back unchanged.
            technique = data.get("technique")
            if technique:
                ctx.add((node_iri, EM.technique, Literal(str(technique))))
            for key, pred in (("parameters", EM.parameters),
                              ("software", EM.software)):
                value = data.get(key)
                if value:
                    ctx.add((node_iri, pred, Literal(
                        json.dumps(value, ensure_ascii=False, sort_keys=True),
                        datatype=RDF.JSON)))
            # dev30 (D1): where a retrieved object came from — a DOI or a URL,
            # an xsd:anyURI when it is one, a plain literal otherwise
            if node_type == "dtc_acquisition":
                from ..dtc.ingest import acquisition_origin
                origin = acquisition_origin(node)
                if origin:
                    is_uri = origin.startswith(("http://", "https://"))
                    ctx.add((node_iri, EM.retrievedFrom, Literal(
                        origin, datatype=XSD.anyURI if is_uri else None)))
            # MICRO fotogrammetria (23 Dec 2026): the act's SECONDARY products
            # (data.products — the bare mesh, the cameras) are outputs of the
            # same D7, so they leave as crmdig:L11_had_output / prov:generated
            # of it, each a crmdig:D1 minted UNDER the event's IRI. They carry
            # no dcterms:identifier, so a reader never takes them for nodes.
            self._emit_products(node_iri, data.get("products"), ctx)
            # MICRO «la carta d'identità, cinque ritocchi» (25 Dec 2026): WHEN
            # the step happened (data.date, declared on every DTC step since
            # node datamodel 1.6.90) — a crm:E52 minted under the step
            # and from when to when it lasted (act_start / act_end, node
            # datamodel 1.6.109), the bounds of the same time-span
            for key, pred in (("date", CRM.P82_at_some_time_within),
                              ("act_start", CRM.P82a_begin_of_the_begin),
                              ("act_end", CRM.P82b_end_of_the_end)):
                when = self._to_text(data.get(key))
                if when:
                    ts = URIRef(f"{node_iri}/time")
                    ctx.add((node_iri, CRM["P4_has_time-span"], ts))
                    ctx.add((ts, RDF.type, CRM["E52_Time-Span"]))
                    ctx.add((ts, pred, Literal(when)))

        elif node_type == "gcp_set":
            # MICRO-CAP2 · the points, their system, who measured them if known
            from .rdf_control_points import emit_control_set
            emit_control_set(self._current_graph, node, node_iri,
                             lambda nid: self._node_iri(graph_id, nid), ctx,
                             self.report)

        elif node_type == "registration_transform":
            if data.get("date"):                 # node datamodel 1.6.109
                ctx.add((node_iri, DCTERMS.created, Literal(str(data["date"]))))
            # MICRO fotogrammetria (23 Dec 2026): where the scale comes from,
            # only when declared — an absent origin is «I don't know», and a
            # default written here would become an assertion that travels.
            # MICRO «gli stati della collocazione» (24 Dec 2026): the same for
            # the four components — em:<component>Origin, and the sensor of a
            # prior as em:<component>Sensor — each only when declared
            for component in ("scale", "levelling", "orientation", "position"):
                origin = data.get(f"{component}_origin")
                if origin:
                    ctx.add((node_iri, EM[f"{component}Origin"], Literal(str(origin))))
                sensor = data.get(f"{component}_sensor")
                if sensor:
                    ctx.add((node_iri, EM[f"{component}Sensor"], Literal(str(sensor))))
            # the raw values of the file and where each field came from (MICRO
            # «la carta d'identità, cinque ritocchi», 25 Dec 2026)
            for key, pred in (("raw_values", EM.rawValues),
                              ("field_sources", EM.fieldSources)):
                value = data.get(key)
                if value:
                    ctx.add((node_iri, pred, Literal(
                        json.dumps(value, ensure_ascii=False, sort_keys=True),
                        datatype=RDF.JSON)))

    @staticmethod
    def product_iri(node_iri: URIRef, record: Dict[str, Any]) -> URIRef:
        """The IRI of a secondary product of an act: under the act's own IRI,
        by role and digest — the same bytes of the same act, the same IRI."""
        digest = str(record.get("checksum") or "").split(":")[-1]
        return URIRef(f"{node_iri}/product/{record.get('role')}/{digest}")

    @classmethod
    def _emit_products(cls, node_iri: URIRef, products: Any, ctx) -> None:
        for record in products or []:
            if not (isinstance(record, dict) and record.get("role")
                    and record.get("checksum")):
                continue
            p = cls.product_iri(node_iri, record)
            ctx.add((node_iri, CRMDIG.L11_had_output, p))
            ctx.add((node_iri, PROV.generated, p))
            ctx.add((p, RDF.type, CRMDIG.D1_Digital_Object))
            ctx.add((p, RDF.type, PROV.Entity))
            ctx.add((p, EM.productRole, Literal(str(record["role"]))))
            ctx.add((p, EM.checksum, Literal(str(record["checksum"]))))
            url = record.get("url")
            if url and url != record["checksum"]:
                is_uri = isinstance(url, str) and url.startswith(("http://", "https://"))
                ctx.add((p, RDFS.seeAlso, URIRef(url) if is_uri else Literal(str(url))))
            if record.get("media_type"):
                ctx.add((p, DCTERMS.format, Literal(str(record["media_type"]))))
            if record.get("residency"):
                ctx.add((p, EM.residency, Literal(str(record["residency"]))))
            if record.get("name"):
                ctx.add((p, RDFS.label, Literal(str(record["name"]))))

    #: The transformation of a 3D object and its predicates (em.ttl section 20,
    #: E.D. 16-17 Oct 2026): the vectors as rdf:JSON arrays of three numbers,
    #: the order and the axis as strings. The quaternion is computed, not sent.
    TRANSFORM_VECTORS = (("position", "position"), ("rotation", "rotationDegrees"),
                         ("scale", "scale"), ("pivot", "pivot"))

    @classmethod
    def _emit_transform(cls, node_iri: URIRef, raw: Dict[str, Any], ctx,
                        *, keep_identity: Callable[[], bool] = lambda: False) -> None:
        """The ``data.transform`` of an RM or a shape, in the new form (an old
        one is read first): nothing is emitted for the identity without a
        pivot — absent means «where the file puts it». ``keep_identity``: a
        shape that carries ONLY a pose (MICRO-COL5) says it also when it is the
        identity, or it would come back as an empty shape."""
        from ..geometry.transform import is_identity, read_transform
        try:
            t, _old = read_transform(raw)
        except ValueError:
            return
        if is_identity(t) and "pivot" not in t and not keep_identity():
            return
        for key, local in cls.TRANSFORM_VECTORS:
            if key in t:
                ctx.add((node_iri, EM[local], Literal(json.dumps(t[key]), datatype=RDF.JSON)))
        ctx.add((node_iri, EM.rotationOrder, Literal(t["rotation_order"])))
        ctx.add((node_iri, EM.upAxis, Literal(t["up_axis"])))

    #: D1 · the measures of a version and their predicates (em.ttl section 19)
    VERSION_MEASURES = (("tris_per_m2", "trisPerM2", "double"),
                        ("texel_density_dd", "texelDensityDD", "double"),
                        ("texture_count", "textureCount", "nonNegativeInteger"),
                        ("texture_side_px", "textureSidePx", "nonNegativeInteger"),
                        ("uv_ratio", "uvRatio", "double"),
                        ("reduction_from_lod0", "reductionFromLod0", "double"),
                        ("geometric_error_m", "geometricErrorM", "double"))

    @classmethod
    def _emit_version(cls, node_iri: URIRef, data: Dict[str, Any],
                      lod_level: Optional[str], ctx) -> None:
        """D1 (E.D., 4 Oct 2026): the computed level, the uses (one triple each)
        and the measures of a version of an asset."""
        if lod_level:
            ctx.add((node_iri, EM.lodLevel, Literal(str(lod_level))))
        use = data.get("use")
        for u in ([use] if isinstance(use, str) else (use or [])):
            ctx.add((node_iri, EM.use, Literal(str(u))))
        for key, local, dtype in cls.VERSION_MEASURES:
            value = data.get(key)
            if value is None or isinstance(value, bool):
                continue
            ctx.add((node_iri, EM[local], Literal(value, datatype=XSD[dtype])))

    @staticmethod
    def _emit_resource_packing(node_iri: URIRef, data: Dict[str, Any],
                               ctx) -> None:
        for key, pred in (("packaging", EM.packaging), ("tier", EM.tier),
                          ("master_kind", EM.masterKind)):
            value = data.get(key)
            if value:
                ctx.add((node_iri, pred, Literal(str(value))))
        covers = data.get("digest_covers")
        # `members_digest` beside an equal `checksum` was the hand-written form
        # of a file set before A1 (t3, 1 Oct 2026): it says the checksum covers
        # the members, and it leaves as exactly that — one digest, not two.
        if not covers and data.get("members_digest") \
                and data.get("members_digest") == data.get("checksum"):
            covers = "members"
        if covers:
            ctx.add((node_iri, EM.digestCovers, Literal(str(covers))))
        # dev30 (D4): the digest of a SET has a predicate of its own, so a
        # reader tells it from the digest of a file without reading two triples
        # together; em:checksum + em:digestCovers stay beside it for the readers
        # that already know them.
        if covers == "members" and data.get("checksum"):
            ctx.add((node_iri, EM.membersDigest, Literal(str(data["checksum"]))))
        content = data.get("content_digest")
        if isinstance(content, dict):
            content = content.get("digest")
        if content:
            ctx.add((node_iri, EM.contentDigest, Literal(str(content))))
        # where each field of a model's identity card came from (MICRO «la
        # carta d'identità, cinque ritocchi», 25 Dec 2026)
        sources = data.get("field_sources")
        if sources:
            ctx.add((node_iri, EM.fieldSources, Literal(
                json.dumps(sources, ensure_ascii=False, sort_keys=True),
                datatype=RDF.JSON)))
        # the unit of the file's coordinates, a property of the file (MICRO
        # «ritirare la collocazione e l'unità», 25 Dec 2026)
        unit = data.get("unit")
        if isinstance(unit, str) and unit.strip():
            ctx.add((node_iri, EM.coordinateUnit, Literal(unit.strip())))

    def _emit_addresses(self, node: Any, node_iri: URIRef,
                        data: Dict[str, Any], ctx) -> None:
        """Several addresses of ONE resource (dev27, A4): every locator is an
        ``rdfs:seeAlso`` of the resource — the term its url already leaves with,
        so a reader that knows nothing of EM finds every copy — and, when the
        resource keeps a list (``data.addresses``), each address is
        ``<resource>/address/<i>`` (``em:hasAddress``) with ``em:locator``,
        ``em:residency``, ``em:checkedAt`` and ``em:reachable``. Number 0 is
        ``data.url``. A derived IRI and not a blank node, as the quote of a
        passage, so the importer's node pass never mistakes it for a node."""
        listed = data.get("addresses")
        if not isinstance(listed, list) or not listed:
            return
        from ..resources.addresses import addresses
        for i, a in enumerate(addresses(node)):
            loc = a["locator"]
            if not a.get("primary"):
                ctx.add((node_iri, RDFS.seeAlso,
                         URIRef(loc) if loc.startswith(("http://", "https://"))
                         else Literal(loc)))
            addr = URIRef(f"{node_iri}/address/{i}")
            ctx.add((node_iri, EM.hasAddress, addr))
            ctx.add((addr, EM.locator, Literal(loc)))
            if a.get("residency"):
                ctx.add((addr, EM.residency, Literal(str(a["residency"]))))
            if a.get("checked_at"):
                ctx.add((addr, EM.checkedAt,
                         Literal(str(a["checked_at"]), datatype=XSD.dateTime)))
            if "ok" in a:
                ctx.add((addr, EM.reachable,
                         Literal(bool(a["ok"]), datatype=XSD.boolean)))

    def _emit_passage_quote(self, node_iri: URIRef, node: Any, ctx) -> None:
        """The quoted words of a passage, as a W3C TextQuoteSelector.

        The offsets already travel as the RFC 5147 `char=s,e` of
        em:hasSelector — the text twin of the Media Fragment a region uses, one
        string like every other selector. The QUOTE has no such string form:
        the only standard term for it is Web Annotation's, so it is reused
        rather than minted (`em:quote` would say the same thing to nobody).
        It is not a second copy of the geometry: the offsets say where, the
        quote is what survives an edit that moves them.

        The selector is a derived IRI (`<region>/quote`), not a blank node, so
        the projection stays addressable and the importer's node pass — which
        reads only subjects carrying dcterms:identifier — never mistakes it for
        a node. An empty quote is emitted as nothing: the node never invents one.
        """
        text = getattr(node, "text", None)
        if not text:
            return
        quote = URIRef(str(node_iri) + "/quote")
        ctx.add((node_iri, OA.hasSelector, quote))
        ctx.add((quote, RDF.type, OA.TextQuoteSelector))
        ctx.add((quote, OA.exact, Literal(text)))

    def _emit_measure(self, node_iri: URIRef, node: Any, ctx, *, kind: str = "length",
                      value: Any = None, unit: Optional[str] = None) -> None:
        """The length of a line or polyline as a CIDOC E54 Dimension.

        CIDOC already has the whole shape — P43 has dimension → E54, P90 has
        value, P91 has unit → E58 — and uses it for exactly this: a measured
        extent of a thing. An em: literal would hide a number every CRM reader
        knows how to find. The region is an E36 (⊂ E70 Thing), so P43 is legal
        on it as it stands.

        The unit is a QUDT unit IRI (E58 is a class; a literal would break the
        range of P91). The frame the length was measured in (`crs`) is, for an
        EPSG code, a P2 to the E55 of the code (MICRO-CAP2; em:crs with the
        text until then); "local", the scene frame, and any other name have no
        CIDOC property on a dimension and stay em:crs. The dimension is `<region>/length`, typed "length" with P2.
        """
        dim = URIRef(str(node_iri) + "/" + kind)
        ctx.add((node_iri, CRM.P43_has_dimension, dim))
        ctx.add((dim, RDF.type, CRM.E54_Dimension))
        ctx.add((dim, CRM.P2_has_type, Literal(kind)))
        ctx.add((dim, CRM.P90_has_value,
                 Literal(float(node.length if value is None else value), datatype=XSD.double)))
        unit = unit or getattr(node, "unit", None)
        if unit:
            unit_iri = MEASURE_UNIT_IRI.get(unit) or S3D[f"unit_{_iri_local(unit)}"]
            ctx.add((dim, CRM.P91_has_unit, unit_iri))
        crs = getattr(node, "crs", None)
        if crs:
            from .rdf_control_points import crs_code, emit_crs_type, epsg_iri
            if epsg_iri(crs_code(crs)) is not None:
                emit_crs_type(dim, crs, ctx)
            else:
                ctx.add((dim, EM.crs, Literal(str(crs))))

    def _emit_dimension_shape(self, node_iri: URIRef, quale: str, value: Any,
                              unit: Optional[str], ctx) -> None:
        """MICRO-PT75 · the CIDOC shape of a measured dimension quale: the type
        (an E55 at ``<dim>/type``, labelled with the quale), the number (P90 as
        xsd:double beside the literal the quale already wrote) and the unit
        (P91 → an E58: the QUDT IRI of :data:`MEASURE_UNIT_IRI`, else
        ``s3d:unit_<u>``), labelled with the unit as the source wrote it."""
        kind = str(quale).rsplit(".", 1)[-1].lower()
        type_iri = URIRef(str(node_iri) + "/type")
        ctx.add((node_iri, CRM.P2_has_type, type_iri))
        ctx.add((type_iri, RDF.type, CRM.E55_Type))
        ctx.add((type_iri, RDFS.label, Literal(kind)))
        try:
            number = float(str(value).strip().replace(",", "."))
        except (TypeError, ValueError):
            number = None
        if number is not None:
            ctx.add((node_iri, CRM.P90_has_value, Literal(number, datatype=XSD.double)))
        self._emit_unit(node_iri, unit, ctx)

    @staticmethod
    def _emit_unit(node_iri: URIRef, unit: Optional[str], ctx) -> None:
        """The unit of a dimension: P91 → an E58, labelled as written."""
        unit = str(unit or "").strip()
        if unit:
            unit_iri = MEASURE_UNIT_IRI.get(unit) or S3D[f"unit_{_iri_local(unit)}"]
            ctx.add((node_iri, CRM.P91_has_unit, unit_iri))
            ctx.add((unit_iri, RDF.type, CRM.E58_Measurement_Unit))
            ctx.add((unit_iri, RDFS.label, Literal(unit)))

    def _emit_orcid_verification(self, node_iri: URIRef, data: Dict[str, Any],
                                 ctx) -> None:
        """Say whether the declared ORCID iD was CONFIRMED, and only then.

        Emitted **only for a verified author**, and that asymmetry is the point.
        "Verified" is a positive fact somebody established; "not verified" is the
        absence of one, and absence is what an empty graph already says. Writing
        `verified false` into a store would turn "nobody has checked yet" into an
        assertion that travels — and a reader downstream cannot tell a claim of
        falsity from a silence.

        The predicate is `em:orcidVerified`. A CIDOC-native alternative would be
        an E13 Attribute Assignment reifying the check (who verified, when,
        against which authority), which is the *right* shape once the flow
        records those facts — it does not yet, and reifying an event with no
        actor and no date would be inventing provenance. Flagged
        `confirm_with: Felicetti` in em.ttl.
        """
        if data.get("verified") is True:
            ctx.add((node_iri, EM.orcidVerified,
                     Literal(True, datatype=XSD.boolean)))

    def _emit_belief_skeleton(self, node_iri: URIRef, ctx) -> None:
        """CRMinf belief expansion (I2) for argumentation nodes.

        EM deliberately collapses the CRMinf belief layer: the conclusion of
        an Extractor (I7 Belief Adoption) or Combiner (I5 Inference Making)
        is implicit in the existence of the node it justifies. To make the
        chain CRMinf-complete on export WITHOUT asking users to author
        beliefs explicitly, each argumentation node deterministically emits
        its concluded belief:

            <node> J2_concluded_that <node>/belief .
            <node>/belief a I2_Belief .

        J2 has domain I1_Argumentation — valid for both I5 and I7.

        J4_that and J5_holds_to_be are emitted by the graph-level post-pass
        ``_emit_belief_propositions`` (design approved E.D. 2026-07-11):
        property claims get a minted I17 One-Proposition_Set, reconstruction
        claims link J4 directly to the virtual unit (⊂ I4), confidence_level
        qualia are linked via J5 as I6 Belief Values.
        """
        belief_iri = URIRef(str(node_iri) + "/belief")
        ctx.add((node_iri, CRMINF.J2_concluded_that, belief_iri))
        ctx.add((belief_iri, RDF.type, CRMINF.I2_Belief))

    # ── edge serialization ──────────────────────────────────────────────────

    def _logical_target_class(self, g: S3DGraph, edge: Any, inverted: bool) -> str:
        """Class name of the node the edge points AT once direction is resolved.

        The datamodel names node classes (`StratigraphicUnit`), not node_types:
        `Node.node_type_map` is keyed by node_type and `StratigraphicNode`
        happens to be the node_type of VirtualStratigraphicUnit, so the class
        name is the only discriminator that matches `allowed_connections` and
        `extension_when`. Returns "" when the node cannot be resolved, which
        fails the guard closed — an extension predicate is never emitted on a
        target we could not check.
        """
        node = g.find_node_by_id(edge.edge_source if inverted else edge.edge_target)
        return type(node).__name__ if node is not None else ""

    @staticmethod
    def _logical_source_class(g: S3DGraph, edge: Any, inverted: bool) -> str:
        """Class name of the node the edge starts FROM once direction is
        resolved — the twin of :meth:`_logical_target_class`, failing closed
        the same way."""
        node = g.find_node_by_id(edge.edge_target if inverted else edge.edge_source)
        return type(node).__name__ if node is not None else ""

    def _core_condition_holds(self, g: S3DGraph, edge: Any, inverted: bool,
                              condition: Optional[Dict[str, Any]],
                              extension_written: bool = False) -> bool:
        """``{target_qualia_class}`` against the LOGICAL target of the edge (a
        PropertyNode): its quale's declared class must be one of them
        (MICRO-PT77). ``{unless_extension}``: not when the extension goes out on
        this same edge (MICRO-CFP1). No condition holds always."""
        if not condition:
            return True
        if condition.get("unless_extension") and extension_written:
            return False
        wanted = condition.get("target_qualia_class")
        if wanted:
            target = g.find_node_by_id(edge.edge_source if inverted else edge.edge_target)
            # the declared quale; a legacy property_type («string») says no
            # quale, and then the name is the quale (as the importers read it)
            cls = next((c for c in (self.datamodel.qualia_class(t) for t in
                                    (getattr(target, "property_type", None),
                                     getattr(target, "name", None)) if t) if c), None)
            if not cls:
                return False
            norm = lambda c: str(c).split(":", 1)[-1]
            if norm(cls) not in {norm(w) for w in wanted}:
                return False
        return True

    def _condition_holds(self, g: S3DGraph, edge: Any, inverted: bool,
                         condition: Optional[Dict[str, List[str]]]) -> bool:
        """``{source_node_class, target_node_class}`` against the logical ends
        of the edge; no condition holds always."""
        if not condition:
            return True
        sources = condition.get("source_node_class")
        if sources and self._logical_source_class(g, edge, inverted) not in sources:
            return False
        targets = condition.get("target_node_class")
        if targets and self._logical_target_class(g, edge, inverted) not in targets:
            return False
        return True

    #: em-person-role (ExtendedMatrix/vocabularies): the role of a person in an
    #: act, the value of has_author.attributes.role (connections 1.6.62)
    PERSON_ROLE_NS = "https://w3id.org/extendedmatrix/vocab/person-role/"

    def _serialize_act_author(self, g: S3DGraph, edge: Any, act_iri, person_iri,
                              ctx) -> None:
        """``has_author`` out of an ACT (an ActivityNodeGroup, E7) towards a
        person (AuthorNode, E21) — connections 1.6.62, ``mapping._act_comment``:
        ``<act> crm:P14_carried_out_by <person>``; with ``attributes.role``,
        CIDOC's n-ary form of P14 (CIDOC_CRM_v7.1.3_PC.rdfs): an instance of
        ``crm:PC14_carried_out_by`` with ``P01_has_domain`` the act,
        ``P02_has_range`` the person and ``P14.1_in_the_role_of`` the concept
        of em-person-role, an ``E55_Type``. prov:wasAttributedTo goes out
        beside it as for any author. Not towards an AuthorAINode: P14 implies
        causal or legal responsibility."""
        source = g.find_node_by_id(edge.edge_source)
        target = g.find_node_by_id(edge.edge_target)
        if type(source).__name__ != "ActivityNodeGroup" \
                or type(target).__name__ != "AuthorNode":
            return
        ctx.add((act_iri, CRM.P14_carried_out_by, person_iri))
        self.stats["acts_carried_out_by"] = self.stats.get("acts_carried_out_by", 0) + 1
        role = (getattr(edge, "attributes", None) or {}).get("role")
        if not role or not re.fullmatch(r"[a-z][a-z0-9_]*", str(role)):
            return
        role_iri = URIRef(self.PERSON_ROLE_NS + str(role))
        pc = URIRef(f"{act_iri}/pc14/{re.sub(r'[^A-Za-z0-9_.-]+', '_', str(edge.edge_id))}")
        ctx.add((pc, RDF.type, CRM.PC14_carried_out_by))
        ctx.add((pc, CRM.P01_has_domain, act_iri))
        ctx.add((pc, CRM.P02_has_range, person_iri))
        ctx.add((pc, CRM["P14.1_in_the_role_of"], role_iri))
        ctx.add((role_iri, RDF.type, CRM.E55_Type))
        self.stats["acts_roles"] = self.stats.get("acts_roles", 0) + 1

    def _serialize_sample_taking(self, g: S3DGraph, edge: Any, inverted: bool,
                                 ctx) -> None:
        """``sampled_from`` (connections 1.6.71, MICRO-DM1, E.D. 15 Dec 2026; the
        find as a source since 1.6.72, MICRO-DM2 — the projection is the same):
        the TAKING of a sample, which the working graph keeps inside the sample
        as its properties, written as a ``crmsci:S2_Sample_Taking`` of its own
        (``mapping.projection``)::

            <sample>/taking a crmsci:S2_Sample_Taking ;
                crmsci:O5_removed      <sample> ;
                crmsci:O3_sampled_from <unit> ;          # one per sampled_from
                crm:P14_carried_out_by <author> ;        # each has_author → AuthorNode
                crm:P4_has_time-span   <sample>/taking/time .
            <sample>/taking/time a crm:E52_Time-Span ;
                crm:P82_at_some_time_within "<absolute_time_start>" .

        Minted, no node of the graph (as the S4 of a reading condition); the
        shortcut ``em:sampledFrom`` goes out beside it as the edge's
        extension. Idempotent: a sample taken from two units has one S2."""
        sample_id = edge.edge_target if inverted else edge.edge_source
        unit_id = edge.edge_source if inverted else edge.edge_target
        sample = g.find_node_by_id(sample_id)
        if sample is None or type(sample).__name__ != "SampleNode":
            return
        sample_iri = self._node_iri(g.graph_id, sample_id)
        taking = URIRef(f"{sample_iri}/taking")
        ctx.add((taking, RDF.type, CRMSCI.S2_Sample_Taking))
        ctx.add((taking, CRMSCI.O5_removed, sample_iri))
        ctx.add((taking, CRMSCI.O3_sampled_from, self._node_iri(g.graph_id, unit_id)))
        for e in g.edges:
            if e.edge_source != sample_id:
                continue
            other = g.find_node_by_id(e.edge_target)
            if e.edge_type == "has_author" and not is_revision(e) and type(other).__name__ == "AuthorNode":
                ctx.add((taking, CRM.P14_carried_out_by,
                         self._node_iri(g.graph_id, e.edge_target)))
            elif e.edge_type == "has_property" and other is not None \
                    and getattr(other, "property_type", None) == "absolute_time_start":
                when = self._to_text(getattr(other, "value", None))
                if when:
                    ts = URIRef(f"{taking}/time")
                    ctx.add((taking, CRM["P4_has_time-span"], ts))
                    ctx.add((ts, RDF.type, CRM["E52_Time-Span"]))
                    ctx.add((ts, CRM.P82_at_some_time_within, Literal(when)))
        self.stats["sample_takings"] = self.stats.get("sample_takings", 0) + 1

    def _serialize_projection(self, g: S3DGraph, edge: Any, ctx) -> bool:
        """``mapping.projection_when`` (connections 1.6.45): when the RECENT end
        of the edge — its source as drawn, the target of a reverse-named edge —
        is of ``recent_node_class``, write ``<recent> <predicate> <other>`` with
        the predicate the recent node's typed element declares
        (``node_element``: ContinuityNode.end_reason →
        ``rdf.unit_predicate_when[value]``), plus the ``also_when`` triple the
        value declares, walked from the other end through the graph. True when
        the edge was projected so (the caller then writes nothing else)."""
        rule, drawn_reversed = self.datamodel.get_projection_rule(edge.edge_type)
        if rule is None:
            return False
        recent_id = edge.edge_target if drawn_reversed else edge.edge_source
        other_id = edge.edge_source if drawn_reversed else edge.edge_target
        recent = g.find_node_by_id(recent_id)
        if recent is None or type(recent).__name__ not in (rule.get("recent_node_class") or []):
            return False
        field = rule.get("node_element")
        el_rule = self.datamodel.typed_element_rules(recent).get(field)
        if el_rule is None:
            return False
        value = self.typed_value(recent, field, el_rule)
        rdf = el_rule.get("rdf") or {}
        predicate = _resolve_prefixed((rdf.get("unit_predicate_when") or {}).get(value))
        if predicate is None:
            return False
        recent_iri = self._node_iri(g.graph_id, recent_id)
        ctx.add((recent_iri, predicate, self._node_iri(g.graph_id, other_id)))
        also = (rdf.get("also_when") or {}).get(value) or {}
        also_pred = _resolve_prefixed(also.get("predicate"))
        if also_pred is not None and also.get("edge"):
            for e in g.edges:
                if e.edge_type != also["edge"]:
                    continue
                if also.get("from_unit") == "in" and e.edge_target == other_id:
                    ctx.add((recent_iri, also_pred, self._node_iri(g.graph_id, e.edge_source)))
                elif also.get("from_unit") == "out" and e.edge_source == other_id:
                    ctx.add((recent_iri, also_pred, self._node_iri(g.graph_id, e.edge_target)))
        self.stats["edges_emitted"] += 1
        self.stats["edges_projected"] = self.stats.get("edges_projected", 0) + 1
        return True

    def _transformation_triples(self, g: S3DGraph, edge: Any) -> List[Tuple[Any, Any, Any]]:
        """``mapping.projection_when_attribute`` of ``changed_from`` (connections
        1.6.56): for an edge whose ``attributes.change_type`` names a value the
        datamodel projects, and whose LOGICAL ends are of the classes it
        requires, the triples of the event — ``<T> a <event_class>; <former>
        <old>; <latter> <new>``, T minted as ``<new>/transformation/<old id>``.
        ``changed_to`` is read the other way round. Empty otherwise."""
        canonical, inverted = self.datamodel.resolve_edge_direction(edge.edge_type)
        entry = (self.datamodel.connections_datamodel.get("edge_types") or {}).get(canonical) or {}
        rule = (entry.get("mapping") or {}).get("projection_when_attribute")
        if not isinstance(rule, dict):
            return []
        value = (getattr(edge, "attributes", None) or {}).get(rule.get("attribute"))
        spec = (rule.get("values") or {}).get(value) if isinstance(value, str) else None
        if not isinstance(spec, dict):
            return []
        latter_id = edge.edge_target if inverted else edge.edge_source
        former_id = edge.edge_source if inverted else edge.edge_target
        latter, former = g.find_node_by_id(latter_id), g.find_node_by_id(former_id)
        req = spec.get("requires") or {}
        if (latter is None or former is None
                or type(latter).__name__ not in (req.get("source_node_class") or [type(latter).__name__])
                or type(former).__name__ not in (req.get("target_node_class") or [type(former).__name__])):
            return []
        klass = _resolve_prefixed(spec.get("event_class"))
        p_former = _resolve_prefixed(spec.get("former"))
        p_latter = _resolve_prefixed(spec.get("latter"))
        if klass is None or p_former is None or p_latter is None:
            return []
        latter_iri = self._node_iri(g.graph_id, latter_id)
        former_iri = self._node_iri(g.graph_id, former_id)
        event = URIRef(f"{latter_iri}/transformation/{str(former_id).replace(' ', '_')}")
        return [(event, RDF.type, klass), (event, p_former, former_iri),
                (event, p_latter, latter_iri)]

    def _event_genesis(self, ctx, g: S3DGraph) -> None:
        """``mapping.projection_when_it_produces`` of the stratigraphic event:
        where the graph says the event produces a unit (``unit_life.passages``:
        ``newer is_after SE is_after older`` and ``newer changed_from older``)
        the event is also an A4 with AP7_produced the embedding of the newer in
        its position (MICRO-CID6: the object was there before); of the older, the
        first of ``altered`` whose range one of its classes is in. Domain and
        range are the registry's; the ends are read by the types already in
        ``ctx``. Dates are not needed."""
        from ..unit_life import passages
        entry = self.datamodel._node_class_index.get("StratigraphicEventNode") or {}
        rule = (entry.get("mapping") or {}).get("projection_when_it_produces")
        if not isinstance(rule, dict):
            return
        genesis = _resolve_prefixed(rule.get("event_class"))

        def first(names, target):
            return next((_resolve_prefixed(n) for n in names or () if _in_range(ctx, target, n)), None)

        for p in passages(g):
            event, newer, older = (self._node_iri(g.graph_id, p[k]) for k in ("event", "newer", "older"))
            if genesis is None or not _in_range(ctx, newer, "crmarchaeo:AP18_is_embedding_of"):
                continue
            embedding = write_embedding(self, g, newer, ctx)
            ctx.add((event, RDF.type, genesis))
            ctx.add((event, first(rule.get("produced"), embedding), embedding))
            changed = first(rule.get("altered"), older)
            if changed is not None:
                ctx.add((event, changed, older))
            self.stats["event_genesis"] = self.stats.get("event_genesis", 0) + 1

    def _source_assertion_triples(self, g: S3DGraph, edge: Any) -> List[Tuple[Any, Any, Any]]:
        """``declared_source_assertion`` of the connections datamodel (1.6.64,
        MICRO-PT8): for an edge it lists, between two nodes of the classes in
        ``between``, carrying ``attributes.source`` (or a ``role``), the
        reification of WHO STATES it — ``<A> a em:Assertion; P140 <subject>;
        P141 <object>; P177 <core predicate>; P70i <source>; em:comparisonRole
        "role"`` — A minted as ``<subject>/assertion/<edge type>/<object id>``
        (no node of the graph). The subject is the LOGICAL source (a reverse
        edge is read canonically). Empty otherwise."""
        rule = self.datamodel.connections_datamodel.get("declared_source_assertion")
        if not isinstance(rule, dict):
            return []
        canonical, inverted = self.datamodel.resolve_edge_direction(edge.edge_type)
        # the main case and the further ones (``also``, connections 1.6.65,
        # MICRO-PT13: an overlies deduced inside a core) share the reification
        between_list = None
        always = False
        if canonical in (rule.get("edges") or []):
            between_list = rule.get("between") or []
        else:
            for sub in rule.get("also") or []:
                if isinstance(sub, dict) and canonical in (sub.get("edges") or []):
                    between_list = sub.get("between") or []
                    # 1.6.69 (MICRO-PT45): an identification is always an attribution
                    always = sub.get("always") is True
                    break
        if between_list is None:
            return []
        attrs = getattr(edge, "attributes", None) or {}
        source = attrs.get("source")
        role = attrs.get("role")
        author = attrs.get("author")
        date = attrs.get("date")
        # 1.6.70 (MICRO-PT46): the note of an annotated bibliography
        annotation = attrs.get("annotation")
        if not always and not any(isinstance(v, str) and v
                                  for v in (source, role, author, date, annotation)):
            return []
        subj_id = edge.edge_target if inverted else edge.edge_source
        obj_id = edge.edge_source if inverted else edge.edge_target
        subj, obj = g.find_node_by_id(subj_id), g.find_node_by_id(obj_id)
        between = set(between_list)

        def _is(n: Any) -> bool:   # the class or one of its ancestors (StratigraphicNode covers a USD)
            return bool(between & {c.__name__ for c in type(n).__mro__})
        if subj is None or obj is None or (between and (not _is(subj) or not _is(obj))):
            return []
        klass = _resolve_prefixed(rule.get("class"))
        p_s, p_o = _resolve_prefixed(rule.get("subject")), _resolve_prefixed(rule.get("object"))
        p_p, p_src = _resolve_prefixed(rule.get("property")), _resolve_prefixed(rule.get("source"))
        p_role = _resolve_prefixed(rule.get("role"))
        pred = self.datamodel.get_edge_mapping(canonical)[1] or self.datamodel.get_edge_mapping(canonical)[0]
        if klass is None or p_s is None or p_o is None:
            return []
        s_iri, o_iri = self._node_iri(g.graph_id, subj_id), self._node_iri(g.graph_id, obj_id)
        a = URIRef(f"{s_iri}/assertion/{canonical}/{str(obj_id).replace(' ', '_')}")
        out: List[Tuple[Any, Any, Any]] = [(a, RDF.type, klass), (a, p_s, s_iri), (a, p_o, o_iri)]
        if p_p is not None and pred is not None:
            out.append((a, p_p, pred))
        if isinstance(source, str) and source and p_src is not None and g.find_node_by_id(source) is not None:
            out.append((a, p_src, self._node_iri(g.graph_id, source)))
        if isinstance(role, str) and role and p_role is not None:
            out.append((a, p_role, Literal(role)))
        # 1.6.69 (MICRO-PT45): who states it and when — an E13 is an E7 Activity
        p_author = _resolve_prefixed(rule.get("author"))
        if isinstance(author, str) and author and p_author is not None and g.find_node_by_id(author) is not None:
            out.append((a, p_author, self._node_iri(g.graph_id, author)))
        p_date = _resolve_prefixed(rule.get("date"))
        p_date_value = _resolve_prefixed(rule.get("date_value"))
        k_date = _resolve_prefixed(rule.get("date_class"))
        if date not in (None, "") and p_date is not None and p_date_value is not None:
            ts = URIRef(f"{a}/time-span")
            out.append((a, p_date, ts))
            if k_date is not None:
                out.append((ts, RDF.type, k_date))
            out.append((ts, p_date_value, Literal(str(date))))
        p_note = _resolve_prefixed(rule.get("annotation"))
        if isinstance(annotation, str) and annotation.strip() and p_note is not None:
            out.append((a, p_note, Literal(annotation)))
        return out

    def _serialize_edge(self, g: S3DGraph, edge: Any, ctx) -> None:
        edge_type = edge.edge_type
        if is_revision(edge):
            # prov:wasAttributedTo says whose it is: of who changed it, false
            self.stats["edges_skipped_revision"] = self.stats.get("edges_skipped_revision", 0) + 1
            return
        if only_created(g, edge):
            # who created a node a model has written since is not the author of its
            # text (MICRO-SF253g); em:createdBy says who created it
            self.stats["edges_skipped_creator"] = self.stats.get("edges_skipped_creator", 0) + 1
            return
        if edge_type == "has_author" and is_model(g.find_node_by_id(edge.edge_target)):
            # the same of a model, a support (MICRO-SF253c): em:aiAssistedBy says it
            self.stats["edges_skipped_support"] = self.stats.get("edges_skipped_support", 0) + 1
            return
        # MICRO-PT65 · a CIDOC relation: the property IS the predicate, the edge's
        # own direction, nothing beside it
        from ..cidoc_entities import is_cidoc_property_type
        if is_cidoc_property_type(edge_type):
            from .. import cidoc_registry
            ctx.add((self._node_iri(g.graph_id, edge.edge_source),
                     URIRef(cidoc_registry.lookup(edge_type)["iri"]),
                     self._node_iri(g.graph_id, edge.edge_target)))
            match = (edge.attributes or {}).get("match") if edge.edge_target in self._concepts else None
            if match in AUTHORITY_MATCH_PREDICATE:
                ctx.add((self._node_iri(g.graph_id, edge.edge_source), AUTHORITY_MATCH_PREDICATE[match],
                         self._node_iri(g.graph_id, edge.edge_target)))
            self.stats["edges_emitted"] += 1
            self.stats["cidoc_relations"] = self.stats.get("cidoc_relations", 0) + 1
            return
        predicate, ext_iri, type_tag, deprecated = self.datamodel.get_edge_mapping(edge_type)

        if deprecated:
            self.stats["edges_skipped_deprecated"] += 1
            self.report.edges[str(edge_type)] += 1
            return

        # The END of a unit (connections 1.6.45): an is_after whose recent end
        # is a BR is not a temporal relation, it is the event ending the unit,
        # and leaves with the property its end_reason declares.
        if self._serialize_projection(g, edge, ctx):
            return

        # A reverse edge carries the same fact as its canonical, written the
        # other way round. RDF keeps no record of which way the author drew it,
        # so the canonical predicate goes out with subject and object swapped
        # and the graph reads uniformly. Written as-is, `is_before` would find
        # no entry in the datamodel and fall through to the generic
        # P130_shows_features_of below — which does not merely lose the
        # relation, it states a different one.
        edge_type, inverted = self.datamodel.resolve_edge_direction(edge_type)
        if inverted:
            self.stats["edges_canonicalised"] = self.stats.get("edges_canonicalised", 0) + 1

        source_iri = self._node_iri(g.graph_id, edge.edge_target if inverted else edge.edge_source)
        target_iri = self._node_iri(g.graph_id, edge.edge_source if inverted else edge.edge_target)
        # The extension predicates keep the edge's own direction: `rdf_subject`
        # turns the CORE triple round, never the em: one beside it (is_after;
        # has_sub_epoch did from 1.6.49 to 1.6.82, P10i_contains since 1.6.83).
        ext_inverted = inverted != self.datamodel.mapping_inverts(edge_type)
        ext_source = self._node_iri(g.graph_id, edge.edge_target if ext_inverted else edge.edge_source)
        ext_target = self._node_iri(g.graph_id, edge.edge_source if ext_inverted else edge.edge_target)

        if predicate in SEQUENCE:
            # MICRO-CID5 · between the births of the two units (rdf_genesis)
            ends = (edge.edge_source, edge.edge_target)
            first, second = reversed(ends) if inverted else ends
            self._sequence.append((first, predicate, second))
            self.stats["edges_emitted"] += 1
            return

        if edge_type == "changed_from":
            # MICRO-CID6 · two instances of one object (rdf_genesis); between two
            # functional units the event says it all (_transformation_triples)
            ends = (edge.edge_source, edge.edge_target)
            newer, older = reversed(ends) if inverted else ends
            if (self._transformation_triples(g, edge)
                    or write_same_object(self, g, newer, older, ctx)):
                self.stats["edges_emitted"] += 1
                return

        if type_tag and type_tag in AP11_SUBPROPS:
            specific = AP11_SUBPROPS[type_tag]
            ctx.add((source_iri, specific, target_iri))
            # Also assert the generic AP11 (so SPARQL on AP11 still works
            # for readers that don't know our subproperties).
            ctx.add((source_iri, CRMARCHAEO.AP11_has_physical_relation_to, target_iri))
            self.stats["edges_emitted"] += 1
            return

        # has_visual_reference co-typing: the target is asserted to be an
        # E36 Visual Item — required for the P138i_has_representation mapping
        # to be range-consistent. Since BUGFIX-CONN2 (2026-08-05) the target
        # is the resource-layer image node (ResourceNode, E73 Information Object)
        # rather than the former E31 Document; E36 is a subclass of E73, so
        # co-typing a ResourceNode as E36 is now clean (it was strained for E31).
        # The co-typing is target-agnostic, so no logic change was needed —
        # only the semantics of what the target IS. See Appendix B.1 of the
        # WP3 coverage analysis and the CIDOC note for Felicetti (confirm E36
        # as the target class, as for USNt).
        if edge_type == "has_visual_reference":
            ctx.add((target_iri, RDF.type, CRM.E36_Visual_Item))

        # A DECLARED derivation whose input is a whole ACQUISITION (connections
        # v1.6.11): the property graph writes one edge type for "this came from
        # that" whether the input is a file or a campaign, but the RDF cannot.
        # crmdig:L10_had_input and prov:used both range over digital OBJECTS,
        # and an acquisition is an EVENT — emitting them here would state
        # something false about a class, which a reasoner then propagates.
        # Activity → activity is prov:wasInformedBy, and that is what goes out.
        if edge_type == "dtc_had_input":
            # the LOGICAL target, which is the drawn source when inverted
            target = g.find_node_by_id(edge.edge_source if inverted else edge.edge_target)
            if getattr(target, "node_type", "").startswith("dtc_"):
                ctx.add((source_iri, PROV.wasInformedBy, target_iri))
                self.stats["edges_emitted"] += 1
                return

        if edge_type == "has_author" and not inverted:
            self._serialize_act_author(g, edge, source_iri, target_iri, ctx)

        if edge_type == "sampled_from":
            # MICRO-DM1: the taking as a crmsci:S2 of its own; em:sampledFrom
            # (the declared-absent cidoc's extension) goes out below
            self._serialize_sample_taking(g, edge, inverted, ctx)

        if predicate is not None:
            # Decided once, for both triples: a core that gives way to its
            # extension (`unless_extension`) never leaves the edge bare.
            ext_declared = ext_iri is not None and ext_iri != predicate
            ext_written = ext_declared and self._condition_holds(
                g, edge, ext_inverted, self.datamodel.get_extension_condition(edge_type))
            core_condition = self.datamodel.get_core_condition(edge_type)
            if core_condition and core_condition.get("on_event_of"):
                ends = (edge.edge_source, edge.edge_target)
                src_id, tgt_id = reversed(ends) if inverted else ends
                src = g.find_node_by_id(src_id)
                if {c.__name__ for c in type(src).__mro__} & set(core_condition["on_event_of"]):
                    self._epochs.append((src_id, tgt_id))
            elif self._core_condition_holds(g, edge, inverted, core_condition, ext_written):
                ctx.add((source_iri, predicate, target_iri))
            else:
                # MICRO-PT77 · has_property: P43 only towards a measure; the
                # other qualia keep em:hasQualia (below) and their own predicate.
                # MICRO-CFP1 · is_part_of: a find inside a US, AP21i alone
                self.stats["edges_core_skipped_guard"] = (
                    self.stats.get("edges_core_skipped_guard", 0) + 1)
            # Dual emission (generalised AP11 pattern): also assert the
            # specific em:/extension subproperty when one is declared and
            # resolvable, so expressive SPARQL works without inference
            # while CRM-only readers still see the core predicate.
            if ext_declared:
                if ext_written:
                    ctx.add((ext_source, ext_iri, ext_target))
                else:
                    self.stats["edges_extension_skipped_guard"] = (
                        self.stats.get("edges_extension_skipped_guard", 0) + 1)
            # The same edge read from the other side, where the datamodel
            # declares it (is_part_of → <VSF> em:reconstructsFrom <SF>).
            inverse = self.datamodel.get_inverse_extension(edge_type)
            if inverse is not None and self._condition_holds(g, edge, ext_inverted, inverse[1]):
                ctx.add((ext_target, inverse[0], ext_source))
                self.stats["edges_inverse_extension"] = (
                    self.stats.get("edges_inverse_extension", 0) + 1)
            self.stats["edges_emitted"] += 1
        elif self.datamodel.edge_predicate_declared_absent(edge_type):
            # The datamodel states there is no predicate for this edge. Say
            # nothing: the fallback below would put P130_shows_features_of on
            # it, which is not a weaker claim than the wrong one it replaced —
            # it is another wrong one, and a live IRI carries it further than a
            # dead one ever did. The edge is simply not projected until the
            # predicate is decided.
            if ext_iri is not None:
                # ...unless the extension DOES have something true to say. A
                # declared-absent `cidoc` means no CRM-core predicate holds the
                # domain, not that the edge carries no meaning: is_in_activity
                # (CRMem, 2026-09-21) is exactly that case, and em:isInActivity
                # states it precisely. Emitting the extension alone is not a
                # weaker dual emission, it is the whole claim — a CRM-only
                # reader correctly sees nothing rather than something false.
                ctx.add((ext_source, ext_iri, ext_target))
                self.stats["edges_emitted_extension_only"] = (
                    self.stats.get("edges_emitted_extension_only", 0) + 1)
            else:
                self.report.edges[str(edge.edge_type)] += 1
                self.stats["edges_skipped_unmappable"] = (
                    self.stats.get("edges_skipped_unmappable", 0) + 1)
        else:
            # Fallback: emit as generic P130_shows_features_of so the
            # connection survives the round-trip even if unmapped.
            ctx.add((source_iri, CRM.P130_shows_features_of, target_iri))
            self.stats["edges_unmapped"] += 1
            self.report.untyped_edges[str(edge.edge_type)] += 1


# ─────────────────────────────────────────────────────────────────────────────
# Convenience helpers
# ─────────────────────────────────────────────────────────────────────────────

def export_to_rdf(output_path: str,
                  format: str = "turtle",
                  graph_ids: Optional[List[str]] = None,
                  base_uri: str = DEFAULT_BASE_URI,
                  parent_hdt_iri: Optional[str] = None,
                  mode: str = "round_trip",
                  include_notes: bool = False) -> str:
    """One-call helper: export all (or specified) graphs to RDF.

    If parent_hdt_iri is set, every exported EMGraph is bound to it via
    hdto:HP33i_is_proposition_set_of. `mode` is 'round_trip' (default, keeps
    tombstones) or 'publish' (drops them) — see :attr:`RDFExporter.MODES`.
    """
    exporter = RDFExporter(output_path, format=format, base_uri=base_uri,
                           parent_hdt_iri=parent_hdt_iri, mode=mode,
                           include_notes=include_notes)
    return exporter.export_graphs(graph_ids)


def export_hdt_to_rdf(graph: S3DGraph, work_id: str, output_path: str,
                      format: str = "turtle", base_uri: str = DEFAULT_BASE_URI,
                      mode: str = "round_trip", at: Optional[float] = None,
                      kinds: Optional[List[str]] = None,
                      include_notes: bool = False) -> str:
    """One-call helper: the HDT of a crowned work, its slice and its HP3
    (:meth:`RDFExporter.export_hdt`, MICRO-PT42)."""
    exporter = RDFExporter(output_path, format=format, base_uri=base_uri, mode=mode,
                           include_notes=include_notes)
    return exporter.export_hdt(graph, work_id, at=at, kinds=kinds)


def export_single_graph_to_rdf(graph: S3DGraph,
                               output_path: str,
                               format: str = "turtle",
                               base_uri: str = DEFAULT_BASE_URI,
                               parent_hdt_iri: Optional[str] = None,
                               mode: str = "round_trip",
                               include_unvalidated: bool = False,
                               include_notes: bool = False) -> str:
    """One-call helper for an in-memory graph."""
    exporter = RDFExporter(output_path, format=format, base_uri=base_uri,
                           parent_hdt_iri=parent_hdt_iri, mode=mode,
                           include_unvalidated=include_unvalidated,
                           include_notes=include_notes)
    return exporter.export_single_graph(graph)
