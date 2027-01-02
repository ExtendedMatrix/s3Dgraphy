"""The pyArchInit row of a unit, read from the GRAPH — its nodes and edges —
and not from ``node.data`` (MICRO pyArchInit campi in nodi, 27 Nov 2026).

E.D.'s rule of the day: what a us_table row says about a unit is mapped as
nodes and edges, not as fields on the unit's node. In the unit's own data only
the technical keys stay (``node_uuid``). So the way back to pyArchInit
(:class:`GraphIngestor`, the GraphML writer) reads each column from where the
graph keeps it:

========================  =====================================================
column                    read from
========================  =====================================================
``us``                    the unit's NAME (``1.US12`` → ``12``)
``unita_tipo``            the CLASS (+ ``stratigraphic_kind``); the code it came
                          in with when that is not the class's own
                          (``source_code``: SU, WSU, USS…)
``area`` ``settore``      the places, ``is_in_location`` → ``LocationNodeGroup``
``saggio`` ``ambient``    (the place's ``level``, a key of em-place-level, says
``quad_par``              the column — ``quadrato`` → quad_par, ``ambiente`` →
                          ambient: :func:`place_columns`; else its id)
``descrizione``           the unit's ``description`` (mapping 1.6.12; until
                          1.6.11 it was ``d_stratigrafica``)
``d_stratigrafica``       the value of its property ``definition``
``interpretazione``       the description of that property
``altezza_min`` /         the limits of its property ``height`` / ``depth``
``altezza_max`` …         (``data.range``; one value alone is the maximum)
``inclusi`` …             its properties ``inclusions``…, one per item
``attivita``              its ActivityNodeGroup (one with no ``act_kind``)
``struttura``             its FunctionalUnitNodeGroup
``d_interpretativa``,     its properties, ``has_property`` → ``PropertyNode``
the measures, ``quota_*``, (every PropertyNode column of the mapping, read by
``colore``, ``consistenza``,  its id ``<unit>_<property_name>`` or by its
``affidabilita``,         quale: :func:`property_columns`, MICRO-PT68)
``formazione``…
``attivita`` ``struttura``  only from an older graph (excluded since mapping
                          1.6.9: no quale says them, E.D. to decide)
``data_rilevazione``      the ``act_start`` of the unit's recording / revision
``data_rielaborazione``   act, ``anno_scavo`` of its excavation act (the
``anno_scavo``            mapping's ``act_date_column`` / ``act_year_column``:
                          :func:`act_date_columns`, MICRO-PT68)
``campioni``              the samples ``sampled_from`` the unit (SampleNode,
                          their names joined by the mapping's separator,
                          MICRO-PT68)
``documentazione``        the documents of the unit, ``has_documentation``,
                          with the answer each one says
                          (:mod:`s3dgraphy.documentation_checklist`)
``doc_usv``               the file document (``doc::path::<path>``) — or, for a
                          DOC row, the document's own ``url``
``periodo_iniziale`` /    ``has_first_epoch`` → the epoch's periodo / fase
``fase_iniziale``
``periodo_finale`` /      ``survive_in_epoch`` → the latest such epoch
``fase_finale``
``schedatore``            the PERSONS (27 Nov 2026, MICRO ruoli persone): the
``direttore_us``          author of the unit's act, ``is_in_activity`` →
``responsabile_us``       ``ActivityNodeGroup`` (``act_kind`` recording /
                          excavation / revision) ``has_author`` → the person;
                          a role the act does not say is ``attributes.role``
                          on that edge (:func:`person_columns`)
========================  =====================================================

The EPOCH's own row of ``periodizzazione_table`` (27 Nov 2026, same rule) is
read from the EpochNode's fields — :func:`epoch_columns`: ``periodo`` /
``fase`` are its technical key (they stay in its data), ``cron_iniziale`` /
``cron_finale`` its ``start_time`` / ``end_time``, ``descrizione`` its
``name``, ``datazione_estesa`` its ``description``.

A value the graph does not have falls back to what an older graph carried in
``attributes`` / ``node.data`` (a GraphML hydrated by the ingestor, a file
written before this rule): the reading never loses what was there.

No SQL, no Qt: a pure reading of a graph.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional, Tuple
from . import documentation_checklist
from .mappings import row_rules, sub_units
from .mappings.source_lists import Words
from .value_range import own_value, range_of, shown_value

#: The place columns of us_table that the importer maps to LocationNodeGroup.
PLACE_COLUMNS: Tuple[str, ...] = ("area", "settore", "saggio", "ambient",
                                   "quad_par")

#: The place column of us_table → the ``level`` its place says in the graph,
#: the key of the vocabulary em-place-level (E.D., 27 Nov 2026: the graph
#: speaks EM, the column's name lives in the translation), as
#: pyarchinit_us_mapping 1.6.8 ships them. :func:`place_levels` reads the
#: mapping itself; this is the fallback when the mapping cannot be read.
PLACE_LEVELS: Dict[str, str] = {
    "area": "area",
    "settore": "settore",
    "saggio": "saggio",
    "quad_par": "quadrato",
    "ambient": "ambiente",
}

#: The us_table columns this module rebuilds from the graph.
ROW_COLUMNS: Tuple[str, ...] = (
    "us", "unita_tipo", "area", "settore", "saggio", "ambient", "quad_par",
    "descrizione", "d_stratigrafica", "d_interpretativa", "attivita", "struttura",
    "documentazione", "doc_usv",
    "periodo_iniziale", "fase_iniziale", "periodo_finale", "fase_finale",
    "schedatore", "direttore_us", "responsabile_us",
)

#: The person columns of us_table → (the act's kind, the role on the edge),
#: as pyarchinit_us_mapping 1.6.7 ships them. :func:`person_columns` reads the
#: mapping itself, so that changing a column's act or role there changes the
#: way back too; this is the fallback when the mapping cannot be read.
PERSON_COLUMNS: Dict[str, Tuple[str, Optional[str]]] = {
    "schedatore": ("recording", None),
    "direttore_us": ("excavation", None),
    "responsabile_us": ("revision", None),
}

def person_columns(mapping: Optional[Dict[str, Any]] = None) -> Dict[str, Tuple[str, Optional[str]]]:
    """``{column: (act_kind, person_role)}`` of the person columns of the
    pyArchInit mapping the importer uses (``pyarchinit_us_mapping`` through
    the mapping registry, so a project's own copy counts): a column with
    ``node_type: AuthorNode`` and an ``act_kind``. The importer writes the
    person as the author of that act, with that role on the ``has_author``
    edge; the way back reads it from there. :data:`PERSON_COLUMNS` when the
    mapping cannot be read."""
    found: Dict[str, Tuple[str, Optional[str]]] = {}
    try:
        mapping = _mapping() if mapping is None else mapping
        for col, cfg in (mapping.get("column_mappings") or {}).items():
            if cfg.get("node_type") == "AuthorNode" and cfg.get("act_kind"):
                found[col] = (cfg["act_kind"], cfg.get("person_role") or None)
    except Exception:
        found = {}
    return found or dict(PERSON_COLUMNS)

def place_levels(mapping: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    """``{column: level}`` of the place columns of the pyArchInit mapping
    the importer uses (``pyarchinit_us_mapping`` through the mapping
    registry, so a project's own copy counts): a column with ``node_type:
    LocationNodeGroup`` and a ``place_level``. :data:`PLACE_LEVELS` for a
    column the mapping does not say, or when it cannot be read."""
    found: Dict[str, str] = dict(PLACE_LEVELS)
    try:
        mapping = _mapping() if mapping is None else mapping
        for col, cfg in (mapping.get("column_mappings") or {}).items():
            # MICRO-PYA1 · any place column the file names, not the five of 2026
            if cfg.get("node_type") == "LocationNodeGroup" \
                    and cfg.get("place_level"):
                found[col] = str(cfg["place_level"])
    except Exception:
        pass
    return found


def place_columns(levels: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """``{level: column}``: the column a place of that ``level`` goes back
    to. A level that is a column's own name (``quad_par``, ``ambient``: a
    graph written before 27 Nov 2026 not yet migrated) reads as that
    column too."""
    out = {c: c for c in PLACE_COLUMNS}
    out.update({lv: c for c, lv in (levels or place_levels()).items()})
    return out


#: The keys an older graph wrote on the unit's node (projector up to 1.6.0
#: dev142, the em.json it saved): the columns above plus the copies that were
#: only display (``datazione_estesa``) or are rebuilt from edges
#: (``rapporti``). ``node_uuid`` is NOT here: it is the technical key that stays.
#: Nor are the person columns: no projector wrote them on the node.
LEGACY_ROW_KEYS: Tuple[str, ...] = tuple(
    c for c in ROW_COLUMNS if c not in PERSON_COLUMNS and c != "descrizione") + (
    "sito", "rapporti", "datazione_estesa", "documentazione")

#: Placeholder descriptions the importer writes when the row has none.
_EMPTY_DESCRIPTIONS = frozenset({"", "none", "pyarchinit element"})

#: Property columns of the mapping whose value the ingestor writes back. The
#: property name is the mapping's ``property_name`` (pyarchinit_us_mapping).
PROPERTY_COLUMNS: Dict[str, str] = {
    "d_interpretativa": "Interpretation",
    "attivita": "Activity",
    "struttura": "Structure",
}

#: Property names an OLDER graph used for a column (mapping ≤ 1.6.8): read
#: back as that column, never written by the importer any more. ``consistenza``
#: was «Compaction» (not a quale; ``texture`` since 1.6.9, the ICCD 2021
#: reading); ``attivita`` / ``struttura`` / ``inclusi`` are excluded columns
#: since 1.6.9 (MICRO-PT68): an older graph's PropertyNode still goes back.
LEGACY_PROPERTY_NAMES: Dict[str, Tuple[str, ...]] = {
    "consistenza": ("Compaction",),
    "attivita": ("Activity",),
    "struttura": ("Structure",),
    "inclusi": ("Inclusions",),
}

def _mapping() -> Dict[str, Any]:
    try:
        from .mappings import mapping_registry
        return mapping_registry.load_mapping("pyarchinit_us_mapping",
                                             "pyarchinit") or {}
    except Exception:
        return {}


def property_columns(mapping: Optional[Dict[str, Any]] = None) -> Dict[str, Tuple[str, ...]]:
    """``{column: (property_name, legacy names…)}`` — every PropertyNode
    column of the pyArchInit mapping (a ``property_name``, no other node type,
    no role flag), MICRO-PT68: the way back reads each of them from the
    unit's PropertyNode of that name or quale. Plus the names an older graph
    used (:data:`LEGACY_PROPERTY_NAMES`). :data:`PROPERTY_COLUMNS` when the
    mapping cannot be read."""
    mapping = _mapping() if mapping is None else mapping
    found: Dict[str, Tuple[str, ...]] = {}
    for col, cfg in (mapping.get("column_mappings") or {}).items():
        if goes_back(col, cfg) and row_rules.makes_property(cfg):
            found[col] = (str(cfg["property_name"]),)
    if not found:
        found = {c: (n,) for c, n in PROPERTY_COLUMNS.items()}
    for col, names in LEGACY_PROPERTY_NAMES.items():
        found[col] = tuple(dict.fromkeys(found.get(col, ()) + names))
    return found


def goes_back(name: str, cfg: Any) -> bool:
    """Whether an entry of ``column_mappings`` is a column of the table: not a
    composed arrival (``compose``: a label is composed, never decomposed —
    E.D., 29 Dec 2026) nor the second arrival of a column (``name#2``)."""
    return isinstance(cfg, dict) and not str(name).startswith("_") \
        and "compose" not in cfg and "source_column" not in cfg


#: What the way back reads by hand, declared by name (MICRO-PYA1): every other
#: column of the file is the reverse of its own rule.
IDENTITY_COLUMNS: Tuple[str, ...] = ("node_uuid", "sito", "us", "unita_tipo")
RELATION_COLUMN = "rapporti"
EPOCH_COLUMNS: Tuple[str, ...] = ("periodo_iniziale", "fase_iniziale",
                                  "periodo_finale", "fase_finale")
BY_HAND: Dict[str, str] = {
    **{c: "identity" for c in IDENTITY_COLUMNS},
    RELATION_COLUMN: "relation",
    **{c: "epoch" for c in EPOCH_COLUMNS},
}


def way_back(mapping: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    """``{column: rule}`` — every us_table column the way back may write, READ
    FROM THE MAPPING FILE (MICRO-PYA1, E.D. 29 Dec 2026: a hand-written list
    beside the file was a second source), and the rule that reverses it:

    ``place`` · ``property`` · ``limit`` (one limit of a range) ·
    ``property_description`` · ``list`` (one property per item) ·
    ``description`` · ``sample`` · ``group`` · ``person`` · ``act_date`` ·
    ``document`` · ``entity`` (a linked entity: its name) ·
    ``legacy_property`` (an excluded column an older graph has
    a property for) — and, by hand (:data:`BY_HAND`), ``identity``,
    ``relation``, ``epoch``. ``none`` is a rule the way back cannot reverse (an
    entity the record is not linked to…): the column is never written. A column
    the file does not name is not here, and is not touched. The columns of a
    sub-unit (:mod:`s3dgraphy.mappings.sub_units`) are here with the others:
    they are cells of the same row."""
    from .mappings.authoring import entities_alike, expand_also
    mapping = _mapping() if mapping is None else mapping
    columns = {**expand_also(mapping.get("column_mappings") or {}),
               **sub_units.columns_in(mapping)}
    alike = entities_alike(mapping)
    excluded = mapping.get("excluded_columns") or {}
    out: Dict[str, str] = {c: "identity" for c in IDENTITY_COLUMNS}
    for col, cfg in columns.items():
        if col in out or not goes_back(col, cfg):
            continue
        node_type = cfg.get("node_type")
        if cfg.get("is_relation"):
            out[col] = "none"          # rapporti, by hand, is set below
        elif cfg.get("is_id") or cfg.get("is_passthrough"):
            out[col] = "identity"
        elif cfg.get("is_description"):
            out[col] = "description"
        elif row_rules.makes_property(cfg):
            out[col] = ("list" if cfg.get("cell_format") == "list"
                        else "limit" if cfg.get("range_limit")
                        else "property_description" if cfg.get("property_part")
                        else "property")
        elif cfg.get("is_linked_entity"):
            out[col] = "none" if (col in alike or "constant" in cfg
                                  or cfg.get("link") is False) else "entity"
        elif node_type == "LocationNodeGroup":
            out[col] = "place"
        elif node_type == "AuthorNode" and cfg.get("act_kind"):
            out[col] = "person"
        elif node_type in row_rules.GROUP_EDGES:
            out[col] = "group"
        elif node_type == "SampleNode":
            out[col] = "sample"
        elif node_type == "DocumentNode":
            out[col] = "document"
        else:
            out[col] = "none"
        for key in ("act_date_column", "act_year_column"):
            if cfg.get("act_kind") and cfg.get(key):
                out.setdefault(str(cfg[key]), "act_date")
    out.update({c: rule for c, rule in BY_HAND.items() if rule != "identity"})
    for col in LEGACY_PROPERTY_NAMES:
        if col in excluded:
            out.setdefault(col, "legacy_property")
    return out


def returned_columns(mapping: Optional[Dict[str, Any]] = None) -> Tuple[str, ...]:
    """The columns of :func:`way_back` that are written."""
    return tuple(c for c, rule in way_back(mapping).items() if rule != "none")


def _document_columns(mapping: Dict[str, Any]) -> Dict[str, str]:
    """``{doc_format: column}`` of the document columns."""
    out: Dict[str, str] = {}
    for col, cfg in (mapping.get("column_mappings") or {}).items():
        if goes_back(col, cfg) and cfg.get("node_type") == "DocumentNode":
            out.setdefault(str(cfg.get("doc_format") or "path"), col)
    return out or {"pyarchinit_checklist": "documentazione", "path": "doc_usv"}


def act_date_columns(mapping: Optional[Dict[str, Any]] = None) -> Dict[str, Tuple[str, bool]]:
    """``{column: (act_kind, is_year)}`` — the columns that say WHEN an act of
    the unit happened: a person column's ``act_date_column`` (an ISO date, as
    the row has it) or ``act_year_column`` (a year). The importer writes it as
    the act's ``act_start``; the way back reads it from there (MICRO-PT68)."""
    mapping = _mapping() if mapping is None else mapping
    out: Dict[str, Tuple[str, bool]] = {}
    for col, cfg in (mapping.get("column_mappings") or {}).items():
        if not isinstance(cfg, dict) or not cfg.get("act_kind"):
            continue
        if cfg.get("act_date_column"):
            out[str(cfg["act_date_column"])] = (str(cfg["act_kind"]), False)
        if cfg.get("act_year_column"):
            out[str(cfg["act_year_column"])] = (str(cfg["act_kind"]), True)
    if not out:
        out = {"anno_scavo": ("excavation", True)}
    return out


def sample_columns(mapping: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    """``{column: separator}`` — the columns whose value names the SAMPLES
    taken from the unit (``node_type: SampleNode``, MICRO-PT68): one
    SampleNode per code, ``sampled_from`` the unit."""
    mapping = _mapping() if mapping is None else mapping
    return {col: str(cfg.get("separator") or ",")
            for col, cfg in (mapping.get("column_mappings") or {}).items()
            if isinstance(cfg, dict) and cfg.get("node_type") == "SampleNode"}


#: The classes of the paradata rows of us_table (unita_tipo → class name).
PARADATA_CODE_TO_CLASS: Dict[str, str] = {
    "DOC": "DocumentNode",
    "Combinar": "CombinerNode",
    "Extractor": "ExtractorNode",
    "property": "PropertyNode",
}
PARADATA_CLASS_TO_CODE: Dict[str, str] = {v: k for k, v in PARADATA_CODE_TO_CLASS.items()}

#: pyArchInit codes that are NOT the EM code of the class they make
#: (27 Nov 2026, E.D.): a ``CON`` row is the EM continuity node, whose EM
#: code stays ``BR``. The row's code is kept in ``source_code`` and goes
#: back as it came.
NOT_EM_CODES: Dict[str, str] = {"CON": "BR"}


def keeps_source_code(node, code: Optional[str]) -> bool:
    """Whether a row's *code* is kept on its node as ``source_code``: when
    the class (and kind) do not say it back (a localized SU / SE / UE / ΣΜ,
    a code with no class — VA…), or when it is pyArchInit's own code and not
    the EM one (``CON`` for the EM ``BR``). Node datamodel 1.6.57."""
    if not code:
        return False
    return code in NOT_EM_CODES or row_code(node) != code

_EPOCH_ID = re.compile(r"^epoch_([^_]+)_(.+?)(_synthetic)?$")
_IMPORTER_EPOCH_ID = re.compile(r"^epoch::.*::([^:]*)::([^:]*)$")
_LOC_ID = re.compile(r"^loc::([^:]+)::")


def _bags(node) -> Iterable[dict]:
    for bag in (getattr(node, "attributes", None), getattr(node, "data", None)):
        if isinstance(bag, dict):
            yield bag


def legacy_value(node, key: str):
    """The value an older graph left on the node for *key* (attributes first,
    then ``node.data``), or ``None``."""
    for bag in _bags(node):
        v = bag.get(key)
        if v not in (None, ""):
            return v
    return None


def node_uuid_of(node) -> Optional[str]:
    """The row identity: ``node_uuid`` (the technical key), else the id."""
    v = legacy_value(node, "node_uuid")
    return str(v) if v else getattr(node, "node_id", None)


def is_row_born(node) -> bool:
    """A node born from a us_table row: it carries ``node_uuid``."""
    return bool(legacy_value(node, "node_uuid"))


def is_generated_document(node, graph_edges_by_target=None) -> bool:
    """The documents the importer GENERATES from a row's columns, which are
    not rows themselves: the checklist ones (``<unit>_doc_<label>``) and the
    file ones (``doc::path::<path>``)."""
    if type(node).__name__ != "DocumentNode" or is_row_born(node):
        return False
    nid = str(getattr(node, "node_id", "") or "")
    return nid.startswith("doc::path::") or "_doc_" in nid


def place_column(loc, columns: Optional[Dict[str, str]] = None) -> Optional[str]:
    """The us_table column a place stands for: its ``level`` (nodes 1.6.43;
    a key of em-place-level, :func:`place_columns`), else its group kind
    (pyArchInit's grouping dimension, the column's name), else the column
    in its id (``loc::<column>::…``). *columns*: :func:`place_columns`,
    when the caller reads many places."""
    columns = columns if columns is not None else place_columns()
    v = legacy_value(loc, "level")
    if v and str(v) in columns:
        return columns[str(v)]
    v = legacy_value(loc, "group_kind")
    known = set(PLACE_COLUMNS) | set(columns.values())
    if v and str(v) in known:
        return str(v)
    m = _LOC_ID.match(str(getattr(loc, "node_id", "") or ""))
    if m and m.group(1) in known:
        return m.group(1)
    return None


def epoch_key(epoch) -> Tuple[Optional[str], Optional[str]]:
    """``(periodo, fase)`` of an epoch written by the projector or the
    importer, or ``(None, None)`` (an epoch made in EMStudio has neither)."""
    periodo = legacy_value(epoch, "periodo")
    fase = legacy_value(epoch, "fase")
    if periodo is not None:
        return str(periodo), (str(fase) if fase is not None else "")
    nid = str(getattr(epoch, "node_id", "") or "")
    for rx in (_EPOCH_ID, _IMPORTER_EPOCH_ID):
        m = rx.match(nid)
        if m:
            return m.group(1), m.group(2)
    return None, None


def row_code(node) -> Optional[str]:
    """The ``unita_tipo`` a node goes back to pyArchInit with.

    The code it came in with (``source_code``) when the class still says
    that code — a US that came in as ``SU`` goes back ``SU``, a masonry US
    that came in as ``WSU`` goes back ``WSU``; then the kind's code (USM,
    USR); then the class's code (USVs, SF, CON, DOC, Combinar…)."""
    from .nodes.stratigraphic_node import unit_code
    from .rapporti import S3DGRAPHY_TYPE_TO_UNITA_TIPO, canonical_unita_tipo
    cls = type(node).__name__
    source = getattr(node, "source_code", None) or legacy_value(node, "source_code")
    kind_code = unit_code(node)
    class_code = (PARADATA_CLASS_TO_CODE.get(cls)
                  or S3DGRAPHY_TYPE_TO_UNITA_TIPO.get(cls))
    if source:
        source = str(source)
        if kind_code:
            # unit_code already honours a source_code of the same kind
            return kind_code
        if class_code and canonical_unita_tipo(source) == class_code:
            return source
        if class_code is None or cls == "StratigraphicNode":
            # a code the library has no class for (VA…): kept as it came
            return source
    if kind_code:
        return kind_code
    return class_code


def _year(value) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return None


def epoch_columns(epoch) -> Dict[str, Any]:
    """The ``periodizzazione_table`` row of an epoch, read from the
    EpochNode's own fields (27 Nov 2026, E.D.: the rule of the units holds
    for the epochs too):

    - ``periodo`` / ``fase``: the technical key of the row, the only row
      fields kept in the epoch's data (or read from its id);
    - ``cron_iniziale`` / ``cron_finale``: ``start_time`` / ``end_time``
      (P82a / P82b), as whole years;
    - ``descrizione``: the ``name`` (P1);
    - ``datazione_estesa``: the ``description`` (P3_has_note), else the
      name.

    A value the fields do not have falls back to what an older graph
    carried in ``attributes`` / ``data`` (projector ≤ 1.6.0.dev143)."""
    out: Dict[str, Any] = {}
    p, f = epoch_key(epoch)
    if p is not None:
        out["periodo"], out["fase"] = p, f
    for col, field in (("cron_iniziale", "start_time"), ("cron_finale", "end_time")):
        year = _year(getattr(epoch, field, None))
        if year is None:
            year = _year(legacy_value(epoch, col))
        if year is not None:
            out[col] = year
    name = getattr(epoch, "name", None)
    if isinstance(name, str) and name.strip():
        out["descrizione"] = name
    desc = getattr(epoch, "description", None)
    if isinstance(desc, str) and desc.strip():
        out["datazione_estesa"] = desc
    else:
        old = legacy_value(epoch, "datazione_estesa")
        if old is not None:
            out["datazione_estesa"] = str(old)
        elif "descrizione" in out:
            out["datazione_estesa"] = out["descrizione"]
    return out


#: what an older projector wrote on an epoch besides its key
LEGACY_EPOCH_KEYS: Tuple[str, ...] = ("cron_iniziale", "cron_finale",
                                      "datazione_estesa")


def migrate_place_levels(graph) -> Dict[str, Any]:
    """A place a graph wrote before 27 Nov 2026 says its level with the
    pyArchInit column's name (``quad_par``), or says none (a room, kind
    functional: ``ambient``). The graph speaks EM (E.D., 27 Nov 2026): the
    level is the key of em-place-level (``quadrato``, ``ambiente``…,
    :func:`place_levels`). Read in memory, ONE warning; the next save
    writes the keys. A place with no level gets one only when its id or
    its group kind says its column (``loc::ambient::…``, ``group_kind:
    ambient``). Ids are not touched (``loc::<column>::…`` stays: an id is
    the stable identity of a place already published). Idempotent."""
    out: Dict[str, Any] = {"places": 0, "levels": {}, "warnings": []}
    levels = place_levels()
    for loc in list(getattr(graph, "nodes", None) or []):
        if type(loc).__name__ != "LocationNodeGroup":
            continue
        attrs = getattr(loc, "attributes", None)
        if not isinstance(attrs, dict):
            continue
        data = getattr(loc, "data", None)
        have = attrs.get("level")
        if have in (None, "") and isinstance(data, dict):
            have = data.get("level")
        col = None
        if have not in (None, ""):
            if str(have) in levels and levels[str(have)] != str(have):
                col = str(have)
        else:
            gk = attrs.get("group_kind")
            m = _LOC_ID.match(str(getattr(loc, "node_id", "") or ""))
            if gk in PLACE_COLUMNS:
                col = gk
            elif m and m.group(1) in PLACE_COLUMNS:
                col = m.group(1)
        if col is None:
            continue
        # where the place says it: an em.json read back keeps it in data
        if isinstance(data, dict) and "level" in data and "level" not in attrs:
            data["level"] = levels[col]
        else:
            attrs["level"] = levels[col]
        out["places"] += 1
        key = f"{have or '—'} → {levels[col]}"
        out["levels"][key] = out["levels"].get(key, 0) + 1
    if out["places"]:
        said = ", ".join(f"{k} {v}" for k, v in sorted(out["levels"].items()))
        out["warnings"].append(
            f"places written before 27 Nov 2026: their level is now the key "
            f"of em-place-level ({said}) — the next save writes them.")
    return out


def migrate_legacy_epoch_fields(graph) -> Dict[str, Any]:
    """An em.json written by pyArchInit's projector up to 1.6.0.dev143
    carries an epoch's row in its ``data``: ``cron_iniziale``,
    ``cron_finale``, ``datazione_estesa`` (the last one holding the
    ``descrizione`` column, the epoch's name). Read into the EpochNode's own
    fields — ``start_time`` / ``end_time`` when they are not set, the
    ``description`` when it is empty and the text is not the name — and
    dropped when the fields say them. ``periodo`` / ``fase`` stay: the
    technical key. A value the fields contradict stays, and is counted. ONE
    warning. Idempotent."""
    out: Dict[str, Any] = {"epochs": 0, "moved": {}, "kept": {}, "warnings": []}
    for ep in list(getattr(graph, "nodes", None) or []):
        if type(ep).__name__ != "EpochNode":
            continue
        bags = [b for b in _bags(ep) if any(k in b for k in LEGACY_EPOCH_KEYS)]
        if not bags:
            continue
        out["epochs"] += 1
        for bag in bags:
            for col, field in (("cron_iniziale", "start_time"),
                               ("cron_finale", "end_time")):
                if col not in bag:
                    continue
                year = _year(bag[col])
                have = getattr(ep, field, None)
                if year is not None and (have is None or (
                        _year(have) == 0 and year != 0)):
                    setattr(ep, field, float(year))
                    have = getattr(ep, field)
                if year is None or _year(have) == year:
                    bag.pop(col)
                    out["moved"][col] = out["moved"].get(col, 0) + 1
                else:
                    out["kept"][col] = out["kept"].get(col, 0) + 1
            if "datazione_estesa" in bag:
                text = str(bag["datazione_estesa"] or "")
                desc = str(getattr(ep, "description", "") or "")
                if text and text != str(getattr(ep, "name", "") or "") and not desc:
                    ep.description = text
                    desc = text
                if not text or text in (desc, str(getattr(ep, "name", "") or "")):
                    bag.pop("datazione_estesa")
                    out["moved"]["datazione_estesa"] = \
                        out["moved"].get("datazione_estesa", 0) + 1
                else:
                    out["kept"]["datazione_estesa"] = \
                        out["kept"].get("datazione_estesa", 0) + 1
    if out["epochs"]:
        said = ", ".join(f"{k} {v}" for k, v in sorted(out["moved"].items()))
        line = (f"periodizzazione fields in an epoch's data: {out['epochs']} "
                f"epoch(s) read into start_time / end_time / name / description "
                f"({said or 'nothing to move'})")
        if out["kept"]:
            line += "; left in data, the fields say otherwise: " + ", ".join(
                f"{k} {v}" for k, v in sorted(out["kept"].items()))
        out["warnings"].append(line + " — the next save writes the fields.")
    return out


class RowReader:
    """Reads the pyArchInit columns of the units of one graph.

    Build it once per graph (it indexes nodes and edges), then call
    :meth:`columns` per node."""

    def __init__(self, graph, mapping: Optional[Dict[str, Any]] = None) -> None:
        self.graph = graph
        #: the word a value of a list goes back as (``words.lang``: the
        #: language of the database, MICRO-PYA5); as it is, by default
        self.words = Words()
        self._yes: Optional[Tuple[Optional[str], str]] = None
        #: the mapping whose rules are reversed (the registry's by default)
        self.mapping: Dict[str, Any] = _mapping() if mapping is None else mapping
        mapping = self.mapping
        self.mapped: Dict[str, Any] = mapping.get("column_mappings") or {}
        self.by_id: Dict[str, Any] = {}
        for n in getattr(graph, "nodes", None) or []:
            nid = getattr(n, "node_id", None)
            if nid:
                self.by_id[nid] = n
        self.out: Dict[str, List[Tuple[str, Any, Any]]] = {}
        #: (act_kind, role) → the person column (MICRO ruoli persone)
        self.person_of: Dict[Tuple[str, Optional[str]], str] = {
            v: k for k, v in person_columns(mapping).items()}
        #: level → place column (27 Nov 2026, the keys of em-place-level)
        self.place_column_of: Dict[str, str] = place_columns(place_levels(mapping))
        #: MICRO-PT68 · the mapping's property / act-date / sample columns
        self.property_columns = property_columns(mapping)
        self.document_columns = _document_columns(mapping)
        #: MICRO-PYA1 · the column of the unit's description, of its definition
        self.description_column = next(
            (c for c, cfg in self.mapped.items() if goes_back(c, cfg)
             and cfg.get("is_description")), "descrizione")
        self.definition_column = next(
            (c for c, cfg in self.mapped.items() if goes_back(c, cfg)
             and row_rules.makes_property(cfg) and "property_part" not in cfg
             and str(cfg["property_name"]).lower() == "definition"), None)
        self.group_columns = [
            (c, cfg) for c, cfg in self.mapped.items() if goes_back(c, cfg)
            and cfg.get("node_type") in row_rules.GROUP_EDGES
            and not cfg.get("act_kind") and not cfg.get("is_id")]
        self._by_kind = any("by_unit_kind" in c or row_rules.WHEN_UNIT_TYPE in c
                            for c in self.mapped.values() if isinstance(c, dict))
        #: MICRO-ENZ1 · the properties that have BOTH a column of their single
        #: value and columns of their limits (quota_abs beside quota_min_abs /
        #: quota_max_abs, all of elevation): there a value goes back to its
        #: column only, and two limits never into the column of the value
        plain = {str(c["property_name"]).lower() for c in self.mapped.values()
                 if isinstance(c, dict) and row_rules.makes_property(c)
                 and not c.get("range_limit") and not c.get("property_part")
                 and row_rules.WHEN_UNIT_TYPE not in c}
        limits = {str(c["property_name"]).lower() for c in self.mapped.values()
                  if isinstance(c, dict) and row_rules.makes_property(c)
                  and c.get("range_limit")}
        self._value_and_limits = plain & limits
        #: MICRO-PYA10 · every cell the file reads, the sub-units' too; the
        #: linked entities, their class resolved as the import does
        from .mappings.authoring import linked_columns
        self.cells = {**self.mapped, **sub_units.columns_in(mapping)}
        #: MICRO-PYA12 · component id → the unit it is part of, for the
        #: components that no group of sub_units recognises (not rows)
        self.loose_components: Dict[str, str] = {}
        self.entity_columns = linked_columns(mapping)
        self._rules = way_back(mapping)
        self.act_date_columns = act_date_columns(mapping)
        self.sample_columns = sample_columns(mapping)
        from .mappings.contract import known_property_names
        self._quale_of = known_property_names()
        #: incoming edges, by target: (edge_type, source node, edge)
        self.inc: Dict[str, List[Tuple[str, Any, Any]]] = {}
        for e in getattr(graph, "edges", None) or []:
            tgt = self.by_id.get(getattr(e, "edge_target", None))
            if tgt is None:
                continue
            self.out.setdefault(e.edge_source, []).append((e.edge_type, tgt, e))
            src = self.by_id.get(getattr(e, "edge_source", None))
            if src is not None:
                self.inc.setdefault(e.edge_target, []).append((e.edge_type, src, e))

    def is_layer_document(self, node) -> bool:
        """The document the footprint reader hangs on a pyArchInit GIS layer
        (``has_linked_resource`` → a resource whose source is pyarchinit):
        made by the import, not a row."""
        if type(node).__name__ != "DocumentNode" or is_row_born(node):
            return False
        for _t in self._targets(node, "has_linked_resource"):
            if legacy_value(_t, "source") == "pyarchinit":
                return True
        return False

    # ------------------------------------------------------------ pieces
    def _targets(self, node, edge_type: str, cls: Optional[str] = None):
        for et, tgt, _e in self.out.get(getattr(node, "node_id", None), ()):
            if et == edge_type and (cls is None or type(tgt).__name__ == cls):
                yield tgt

    def _own(self, node) -> Dict[str, Any]:
        """The mapping's columns as this unit reads them (by its kind, by its
        type)."""
        return row_rules.columns_of_unit(self.mapped, node) if self._by_kind else self.mapped

    def _instead_of(self, node) -> Dict[str, List[str]]:
        """``{column: [columns]}``: the columns of this type of unit
        (``when_unit_type``) and those of every unit they take the place of."""
        if not self._by_kind:
            return {}
        own = self._own(node)
        return {c: [o for o, other in self.mapped.items()
                    if o not in own and row_rules.makes_property(other)
                    and row_rules.WHEN_UNIT_TYPE not in other
                    and row_rules.takes_the_place(cfg, other)]
                for c, cfg in own.items()
                if row_rules.WHEN_UNIT_TYPE in cfg and row_rules.makes_property(cfg)}

    def entities(self, node) -> Dict[str, str]:
        """MICRO-PYA10 · the entities the unit is linked to (``soprintendenza``:
        a group, E74), by their names: of the class and by the edge the column
        names, the same the import makes. Several in a cell with a
        ``separator``; without one, the first in edge order."""
        from .importer.base_importer import linked_entity_class, linked_entity_edge
        found: Dict[str, str] = {}
        nodes: Dict[str, List[Any]] = {}

        def of(col: str, path=()) -> List[Any]:
            cfg = self.entity_columns.get(col)
            if cfg is None or col in path:
                return []
            if col not in nodes:
                klass, name = linked_entity_class(cfg)
                parents = of(cfg["link_from"], path + (col,)) if cfg.get("link_from") else \
                    self._acts_of(node, cfg["link_from_act"]) if cfg.get("link_from_act") else [node]
                got: List[Any] = []
                for parent in parents if klass is not None else ():
                    edge, _why = linked_entity_edge(cfg, parent, name)
                    side = self.inc if cfg.get("link_reverse") else self.out
                    got += [n for et, n, _e in side.get(parent.node_id, ())
                            if et == edge and type(n) is klass and n not in got
                            and (klass.__name__ != "CidocEntityNode" or n.node_type == name)]
                nodes[col] = got
            return nodes[col]

        own = self._own(node) if self.entity_columns else {}
        for col, cfg in self.entity_columns.items():
            if self._rules.get(col) != "entity" or col not in own:
                continue
            names = [str(n.name).strip() for n in of(col) if str(n.name or "").strip()]
            if names:
                sep = cfg.get("separator")
                found[col] = row_rules.write_items(
                    list(dict.fromkeys(names)), as_list=False, separator=sep) if sep else names[0]
        return found

    def _acts_of(self, node, kind: str) -> List[Any]:
        """MICRO-PYA12 · the unit's acts of *kind* (``is_in_activity``)."""
        return [a for a in self._targets(node, "is_in_activity", "ActivityNodeGroup")
                if (getattr(a, "data", None) or {}).get("act_kind") == kind]

    def sub_units(self, node) -> Dict[str, str]:
        """MICRO-PYA10 / PYA12 · the columns the sub-units of this unit say.
        A sub-unit is recognised FROM THE CONNECTOR: a component that
        ``is_part_of`` this unit, whose definition is a group's
        (:func:`mappings.sub_units.match`); its qualia go into the row of the
        unit it is part of. A component no group recognises is counted
        (``loose_components``): it is not a row either."""
        found: Dict[str, str] = {}
        parts = [src for et, src, _e in self.inc.get(node.node_id, ())
                 if et == "is_part_of" and sub_units.is_sub_unit(src)]
        if not parts:
            return found
        matched = sub_units.match(self.mapping, node, parts, self._says)
        for sub in sub_units.of(self.mapping):
            part = matched.get(sub["name"])
            if part is not None:
                columns = sub["column_mappings"]
                found.update(self._properties_in(part, columns, {
                    c: (str(cfg["property_name"]),) for c, cfg in columns.items()
                    if goes_back(c, cfg) and row_rules.makes_property(cfg)}))
        used = {id(p) for p in matched.values()}
        for p in parts:
            if id(p) not in used:
                self.loose_components.setdefault(p.node_id, node.node_id)
        return found

    def _says(self, part) -> Tuple[str, Optional[str]]:
        """``(definition words, term)`` of a component."""
        from .nodes.property_node import DEFINITION_PROPERTY
        from .terms import term_of
        for prop in self._targets(part, "has_property", "PropertyNode"):
            if str(getattr(prop, "property_type", "") or getattr(prop, "name", "")).lower() \
                    == DEFINITION_PROPERTY:
                return str(getattr(prop, "value", "") or ""), \
                    (term_of(prop, self.graph) or {}).get("concept")
        return "", None

    def places(self, node) -> Dict[str, str]:
        found: Dict[str, str] = {}
        columns = self.place_column_of
        if self._by_kind:
            columns = place_columns(place_levels({"column_mappings": self._own(node)}))
        for loc in self._targets(node, "is_in_location", "LocationNodeGroup"):
            col = place_column(loc, columns)
            if col and col not in found:
                name = str(getattr(loc, "name", "") or "").strip()
                if name:
                    found[col] = name
        return found

    def properties(self, node) -> Dict[str, str]:
        """Every PropertyNode column of the mapping (MICRO-PT68; until then
        only d_interpretativa / attivita / struttura): the unit's property
        whose id is ``<unit>_<property_name>`` (as the importer makes it), or
        whose ``property_type`` is the column's name or its quale (a property
        born in EMStudio as ``color`` goes back to ``colore``)."""
        columns, names_of = self.mapped, self.property_columns
        if self._by_kind:
            columns = self._own(node)
            names_of = {c: (str(cfg["property_name"]),) for c, cfg in columns.items()
                        if goes_back(c, cfg) and row_rules.makes_property(cfg)}
            # by the kind only what the kind changes: the older names stay
            names_of = {**{c: n for c, n in self.property_columns.items()
                           if c in columns or c not in self.mapped},
                        **{c: n for c, n in names_of.items() if c not in self.property_columns}}
        return self._properties_in(node, columns, names_of)

    def _properties_in(self, node, columns: Dict[str, Any],
                       names_of: Dict[str, Tuple[str, ...]]) -> Dict[str, str]:
        """``{column: cell}`` of the property columns ``columns``, read from
        the PropertyNodes of ``node``; ``names_of`` the names of each."""
        found: Dict[str, str] = {}
        nid = getattr(node, "node_id", "")
        props = list(self._targets(node, "has_property", "PropertyNode"))
        if not props:
            return found
        for col, names in names_of.items():
            cfg = columns.get(col) if isinstance(columns.get(col), dict) else {}
            ids = {f"{nid}_{n}" for n in names}
            types = {n.lower() for n in names}
            types |= {self._quale_of[t] for t in list(types) if t in self._quale_of}
            # the importer's own node first, then one of the same quale
            ordered = sorted(props, key=lambda p: str(getattr(p, "node_id", "")) not in ids)
            mine = [p for p in ordered
                    if str(getattr(p, "node_id", "") or "") in ids
                    or str(getattr(p, "property_type", "") or "").lower() in types]
            if cfg.get("cell_format") == "list":
                items: List[str] = []
                for prop in mine:
                    # an older graph has the whole cell in one property
                    said = row_rules.cell_items(_said(prop))
                    if len(said) == 1:
                        said = [self.words.of(prop, cfg, said[0], self.graph)]
                    items += [i for i in said if i not in items]
                if items:
                    found[col] = row_rules.write_items(items, as_list=True)
                continue
            both = str(cfg.get("property_name") or "").lower() in self._value_and_limits
            for prop in mine:
                if cfg.get("range_limit"):
                    value = self._limit(prop, cfg["range_limit"])
                    if both and range_of(prop) is None:
                        value = None          # the value has its own column
                elif cfg.get("property_part") == "description":
                    value = getattr(prop, "description", None)
                    if value == own_value(prop):
                        value = None          # the two are one: no text of its own
                elif (row_rules.WHEN_UNIT_TYPE in cfg or both) and range_of(prop) is not None:
                    # two limits have no single cell: an older graph read them
                    # from the columns of every unit
                    value = None
                else:
                    value = self.words.of(prop, cfg, _said(prop), self.graph)
                if value not in (None, ""):
                    found[col] = str(value)
                    break
        return found

    @staticmethod
    def _limit(prop, side: str) -> Any:
        """One limit of a property. A plain value goes back as the MAXIMUM
        (the column pyArchInit's sheet calls by the measure's name): never as
        a minimum, which nobody said."""
        rng = range_of(prop)
        if rng is not None:
            return rng.get(side)
        return _said(prop) if side == "max" else None

    def has_definition(self, node) -> bool:
        """Whether the graph says the unit's definition (a graph made with a
        mapping up to 1.6.11 does not: it is the unit's description there)."""
        return any(str(getattr(p, "property_type", "") or getattr(p, "name", "")
                       ).lower() == "definition"
                   for p in self._targets(node, "has_property", "PropertyNode"))

    def groups(self, node) -> Dict[str, str]:
        """MICRO-PYA1 · the groups the unit is in, by their names: the
        activity (an ActivityNodeGroup that is not an ACT of documentation),
        the work (a FunctionalUnitNodeGroup). With one name per cell the first
        one, in edge order; with a ``separator`` all of them."""
        found: Dict[str, str] = {}
        own = self._own(node) if self.group_columns else {}
        for col, cfg in self.group_columns:
            if col not in own:
                continue
            klass = str(cfg["node_type"])
            names: List[str] = []
            for grp in self._targets(node, row_rules.GROUP_EDGES[klass], klass):
                if (getattr(grp, "data", None) or {}).get("act_kind"):
                    continue
                name = str(getattr(grp, "name", "") or "").strip()
                if name and name not in names:
                    names.append(name)
            if not names:
                # the grouping of the synchronisation made ``struttura`` a place
                # of kind functional until MICRO-PYA5: such a graph is still read
                names = [str(p.name).strip() for p in self._targets(
                    node, "is_in_location", "LocationNodeGroup")
                    if legacy_value(p, "group_kind") == col and str(p.name or "").strip()]
            if names:
                sep = cfg.get("separator")
                found[col] = row_rules.write_items(names, as_list=False, separator=sep) \
                    if sep else names[0]
        return found

    def settle(self, node, row: Dict[str, Any], db_row: Optional[Dict[str, Any]]) -> None:
        """MICRO-PYA1 · *row* (what the graph says) beside the row the database
        already has, in place: a cell that says the same thing in another form
        («2» and 2.0, a list in another order) is left as the database wrote
        it, and nothing the graph does not know is lost —

        - the words of a sample column that are not codes («Carboni») stay
          beside the codes;
        - a graph made with a mapping up to 1.6.11 has the DEFINITION in the
          unit's description: it is never written over ``descrizione``, the
          long text that graph never had. The sign is that the graph says no
          definition where the database has one."""
        if db_row is None:
            return
        desc, defn = self.description_column, self.definition_column
        if defn and desc in row and not self.has_definition(node):
            in_db = str(db_row.get(defn) or "").strip()
            text = str(row[desc]).strip()
            if in_db and text != str(db_row.get(desc) or "").strip():
                if text not in (in_db, str(row.get(defn) or "").strip()) and _allowed(
                        node, "property", "has_property"):
                    row[defn] = row[desc]
                row.pop(desc)
        if defn and not str(db_row.get(defn) or "").strip():
            # an interpretation alone is read as the definition: said already
            for col, cfg in self.mapped.items():
                if isinstance(cfg, dict) and cfg.get("property_part") == "description" \
                        and str(cfg.get("property_name")).lower() == "definition" \
                        and row.get(defn) and str(db_row.get(col) or "") == str(row[defn]):
                    row.pop(defn)
        for col, others in self._instead_of(node).items():
            # MICRO-PYA10 · a graph made before the column was of this type
            # alone has here the value of the column of every unit: it says
            # what that one says, and is not written over the unit's own
            if col in row and not _same_cell(row[col], db_row.get(col)) and any(
                    _same_cell(row[col], db_row.get(o)) for o in others):
                row.pop(col)
        listed = self.document_columns.get("pyarchinit_checklist", "documentazione")
        if row.get(listed) and db_row.get(listed):
            row[listed] = documentation_checklist.fit(row[listed], db_row[listed])
        for col, cfg in self.cells.items():
            if col not in row or not goes_back(col, cfg) or row_rules.is_empty(db_row.get(col)):
                continue
            old, sep = db_row[col], cfg.get("separator")
            if cfg.get("node_type") == "SampleNode":
                had = row_rules.cell_items(old, sep or ",")
                codes = [i for i in had if row_rules.is_code(i, cfg)]
                now = row_rules.cell_items(row[col], sep or ",")
                if set(codes) == set(now):
                    row[col] = old
                else:
                    row[col] = row_rules.write_items(
                        now + [i for i in had if i not in codes and i not in now],
                        as_list=row_rules.is_list_cell(old), separator=sep)
            elif cfg.get("cell_format") == "list" or (
                    sep and cfg.get("node_type") in row_rules.GROUP_EDGES):
                if cfg.get("cell_format") == "list":
                    # a term the cell already says in its own language stays so
                    row[col] = row_rules.write_items(list(dict.fromkeys(
                        next((o for o in row_rules.cell_items(old)
                              if self.words.same(cfg, o, i)), i)
                        for i in row_rules.cell_items(row[col]))), as_list=True)
                if set(row_rules.cell_items(old, sep)) == set(
                        row_rules.cell_items(row[col], sep)):
                    row[col] = old
            elif row_rules.makes_property(cfg) and (
                    _same_number(old, row[col]) or self.words.same(cfg, old, row[col])):
                row[col] = old
            elif col in self.entity_columns:
                if row_rules.cell_items(old, sep) == row_rules.cell_items(row[col], sep):
                    row[col] = old
            elif cfg.get("node_type") == "LocationNodeGroup" and \
                    str(old).strip() == str(row[col]).strip():
                row[col] = old

    def acts(self, node) -> Dict[str, str]:
        """The dates of the unit's acts (MICRO-PT68): the ``act_start`` of
        the act of each kind the mapping dates — ``data_rilevazione`` the
        recording, ``data_rielaborazione`` the revision, ``anno_scavo`` the
        year of the excavation."""
        found: Dict[str, str] = {}
        by_kind: Dict[str, Any] = {}
        for act in self._targets(node, "is_in_activity", "ActivityNodeGroup"):
            kind = (getattr(act, "data", None) or {}).get("act_kind")
            if kind and kind not in by_kind:
                by_kind[kind] = act
        for col, (kind, is_year) in self.act_date_columns.items():
            act = by_kind.get(kind)
            start = (getattr(act, "data", None) or {}).get("act_start") if act else None
            if start in (None, ""):
                continue
            if is_year:
                m = re.match(r"^-?\d{1,4}", str(start).strip())
                if m:
                    found[col] = m.group(0)
            else:
                found[col] = str(start)
        return found

    def samples(self, node) -> Dict[str, str]:
        """The samples taken from the unit (MICRO-PT68): the names of the
        SampleNodes ``sampled_from`` it, in edge order, joined by the
        column's separator."""
        if not self.sample_columns:
            return {}
        names: List[str] = []
        for et, src, _e in self.inc.get(getattr(node, "node_id", None), ()):
            if et == "sampled_from" and type(src).__name__ == "SampleNode":
                name = str(getattr(src, "name", "") or "").strip()
                if name and name not in names:
                    names.append(name)
        if not names:
            return {}
        col, sep = next(iter(self.sample_columns.items()))
        return {col: (sep + " " if sep.strip() else sep).join(names)}

    @property
    def yes(self) -> str:
        """The answer of a document that has none written."""
        if self._yes is None or self._yes[0] != self.words.lang:
            self._yes = (self.words.lang, documentation_checklist.yes_in(
                self.words.lang, (n for n in self.by_id.values()
                                  if type(n).__name__ == "DocumentNode")))
        return self._yes[1]

    def documents(self, node) -> Dict[str, str]:
        found: Dict[str, str] = {}
        checklist: List[List[str]] = []
        listed = self.document_columns.get("pyarchinit_checklist", "documentazione")
        by_path = self.document_columns.get("path", "doc_usv")
        for doc in self._targets(node, "has_documentation", "DocumentNode"):
            did = str(getattr(doc, "node_id", "") or "")
            if did.startswith("doc::path::"):
                url = getattr(doc, "url", None) or did[len("doc::path::"):]
                if url:
                    found.setdefault(by_path, str(url))
                continue
            # a DOC row is said by the rapporti, the document of a GIS layer
            # by the layer; any other is an entry, also one that several units
            # share and that has the id of another unit (issue #51)
            if is_row_born(doc) or self.is_layer_document(doc):
                continue
            label = str(getattr(doc, "name", "") or "").strip()
            entry = [label, documentation_checklist.answer_of(doc) or self.yes]
            if label and entry not in checklist:
                checklist.append(entry)
        if checklist:
            found[listed] = str(checklist)
        if type(node).__name__ == "DocumentNode" and by_path not in found:
            url = getattr(node, "url", None)
            if url:
                found[by_path] = str(url)
        return found

    def epochs(self, node) -> Dict[str, str]:
        found: Dict[str, str] = {}
        for epoch in self._targets(node, "has_first_epoch", "EpochNode"):
            p, f = epoch_key(epoch)
            if p is not None:
                found["periodo_iniziale"], found["fase_iniziale"] = p, f
                break
        latest = None
        for epoch in self._targets(node, "survive_in_epoch", "EpochNode"):
            p, f = epoch_key(epoch)
            if p is None:
                continue
            start = getattr(epoch, "start_time", None)
            start = float(start) if isinstance(start, (int, float)) else float("-inf")
            if latest is None or start > latest[0]:
                latest = (start, p, f)
        if latest is not None:
            found["periodo_finale"], found["fase_finale"] = latest[1], latest[2]
        return found

    def persons(self, node) -> Dict[str, str]:
        """``schedatore`` / ``direttore_us`` / ``responsabile_us``: the
        author of the unit's act of that kind, with the role the column
        names on its ``has_author`` edge (none: the author the act's kind
        says). The first one met, in edge order, when an act has two."""
        found: Dict[str, str] = {}
        wanted = self.person_of
        for act in self._targets(node, "is_in_activity", "ActivityNodeGroup"):
            kind = (getattr(act, "data", None) or {}).get("act_kind")
            if not kind:
                continue
            for et, person, edge in self.out.get(getattr(act, "node_id", None), ()):
                if et != "has_author" or type(person).__name__ not in (
                        "AuthorNode", "AuthorAINode"):
                    continue
                role = (getattr(edge, "attributes", None) or {}).get("role") or None
                col = wanted.get((kind, role))
                name = str(getattr(person, "name", "") or "").strip()
                if col and name and col not in found:
                    found[col] = name
        return found

    # ------------------------------------------------------------ the row
    def columns(self, node) -> Dict[str, Any]:
        """The us_table columns of *node* the graph says. A column the graph
        is silent on is absent (the ingestor leaves it untouched); a value an
        older graph carried on the node fills a column the graph is silent
        on."""
        from .rapporti import us_number_of, strip_us_prefix
        row: Dict[str, Any] = {}
        if sub_units.is_sub_unit(node):
            return row                  # a component is not a row: see sub_units()
        uuid = node_uuid_of(node)
        if uuid:
            row["node_uuid"] = uuid
        us = us_number_of(node)
        if us is None and getattr(node, "name", None):
            us = strip_us_prefix(str(node.name))
        if us:
            row["us"] = str(us)
        code = row_code(node)
        if code:
            row["unita_tipo"] = code
        row.update(self.places(node))
        desc = getattr(node, "description", None)
        if desc is not None and str(desc).strip().lower() not in _EMPTY_DESCRIPTIONS:
            row[self.description_column] = str(desc)
        row.update(self.properties(node))
        row.update(self.sub_units(node))
        row.update(self.entities(node))
        row.update(self.groups(node))
        row.update(self.documents(node))
        row.update(self.epochs(node))
        row.update(self.persons(node))
        row.update(self.acts(node))
        row.update(self.samples(node))
        # what an older graph carried on the node, where the graph is silent
        for key in ROW_COLUMNS:
            if key in row:
                continue
            v = legacy_value(node, key)
            if v is not None:
                row[key] = str(v)
        # a graph up to mapping 1.6.11, hydrated from its GraphML: the text in
        # its description is the definition, not descrizione
        defn, desc_col = self.definition_column, self.description_column
        if defn and row.get(defn) and row.get(defn) == row.get(desc_col) \
                and not self.has_definition(node):
            row.pop(desc_col)
        # an older graph's own unita_tipo wins over the class (the class may
        # be the generic one the old projector gave every row)
        old_code = legacy_value(node, "unita_tipo")
        if old_code:
            row["unita_tipo"] = str(old_code)
        old_us = legacy_value(node, "us")
        if old_us:
            row["us"] = str(old_us)
        return row


def _said(prop) -> Any:
    value = shown_value(prop)
    return getattr(prop, "description", None) if value in (None, "") else value


def _same_cell(a: Any, b: Any) -> bool:
    if row_rules.is_empty(a) or row_rules.is_empty(b):
        return False
    return str(a).strip() == str(b).strip() or _same_number(a, b)


def _same_number(a: Any, b: Any) -> bool:
    try:
        return float(str(a).strip().replace(",", ".")) == float(
            str(b).strip().replace(",", "."))
    except ValueError:
        return False


def documentation_entries(value: Any) -> List[str]:
    """The labels of a pyArchInit ``documentazione`` checklist whose answer is
    a yes, in any of its languages (:mod:`s3dgraphy.documentation_checklist`)."""
    return [e.label for e in documentation_checklist.read(value) or ()
            if e.kind == documentation_checklist.YES_ANSWER]


# ---------------------------------------------------------------------------
# Files written before the rule: the row fields in node.data become the graph
# ---------------------------------------------------------------------------

#: kind of the place each column makes (pyarchinit_us_mapping)
_PLACE_KIND = {"area": "study", "settore": "study", "saggio": "study",
               "quad_par": "study", "ambient": "functional"}

#: the keys that are dropped once the graph says them (or that were only a
#: copy: the site is the graph's, the epoch's label is the epoch's). The
#: rapporti are not here: see :func:`_rows_relations` (MICRO-LOS1)
_COPIES = ("sito", "datazione_estesa")


def _row_bag(node) -> Optional[dict]:
    """The dict holding an older projector's row fields on *node*, if any:
    ``node.data`` (an em.json read back) or ``attributes``."""
    for bag in (getattr(node, "data", None), getattr(node, "attributes", None)):
        if isinstance(bag, dict) and (bag.get("node_uuid") or bag.get("us")) \
                and any(k in bag for k in LEGACY_ROW_KEYS if k != "us"):
            return bag
    return None


def _reclass(graph, node, klass, **extra):
    """Replace *node* by an instance of *klass* with the same id, name,
    description, attributes and data. Edges keep pointing at the id."""
    new = klass(node_id=node.node_id, name=node.name,
                description=getattr(node, "description", "") or "", **extra)
    for bag in ("attributes", "data"):
        old = getattr(node, bag, None)
        if isinstance(old, dict):
            target = getattr(new, bag, None)
            if not isinstance(target, dict):
                setattr(new, bag, {})
                target = getattr(new, bag)
            target.update(old)
    idx = graph.nodes.index(node)
    graph.nodes[idx] = new
    if hasattr(graph, "invalidate_indices"):
        graph.invalidate_indices()
    return new


def _rows_relations(graph, rows: Dict[str, tuple]) -> set:
    """MICRO-LOS1 (E.D., 29 Dec 2026) · the ``rapporti`` of the rows, as
    edges. → the ids of the units whose rapporti the graph now says.

    Until then they were dropped as a copy of the file's edges, and a file
    without those edges lost its stratigraphy at the first save. ``rows`` is
    ``{node id: (us, area, rapporti)}``, read before the row was emptied.

    - Two units already tied by a stratigraphic relation: the edge wins.
    - No stratigraphic relation in the whole file: the rows are all there is,
      and they become the edges.
    - Some there and this one not: a person may have deleted it. The edge is
      not made again, and the row keeps its text."""
    from .rapporti import (_REVERSE_EDGE_TYPE, PARADATA_RAPPORTI_EDGE_TYPES,
                           _coerce_to_list, parse_rapporti, rapporti_edge_types,
                           strip_us_prefix)
    known = rapporti_edge_types()
    tied = {frozenset((e.edge_source, e.edge_target)) for e in graph.edges
            if e.edge_type in known}
    rebuild = not any(e.edge_type in known - PARADATA_RAPPORTI_EDGE_TYPES
                      for e in graph.edges)
    made = set()
    by_us: Dict[str, list] = {}
    for nid, (us, area, _raw) in rows.items():
        by_us.setdefault(us, []).append((area, nid))
    for n in graph.nodes:
        if n.node_id not in rows and _is_unit(n):
            by_us.setdefault(strip_us_prefix(str(n.name)), []).append((None, n.node_id))
    said = set()
    for nid, (_us, _area, raw) in rows.items():
        unread: List[str] = []
        relations = parse_rapporti(raw, unread)
        # nothing to read, or every entry read
        whole = (len(relations) == len(_coerce_to_list(raw)) and not unread
                 and (bool(relations) or not str(raw or "").strip("[]() ")))
        for edge_type, us, area, _sito, swap in relations:
            ends = [i for _a, i in by_us.get(us, [])]
            if len(ends) > 1:
                ends = [i for a, i in by_us[us] if a == area]
            if len(ends) != 1 or ends[0] == nid:
                whole = False
                continue
            src, dst = (ends[0], nid) if swap else (nid, ends[0])
            if frozenset((src, dst)) in tied:
                continue
            if (src, edge_type, dst) in made or \
                    (dst, _REVERSE_EDGE_TYPE.get(edge_type, edge_type), src) in made:
                continue        # the other row says the same relation
            if not rebuild:
                whole = False
                continue
            try:
                graph.add_edge(f"rap_{src}_{dst}_{edge_type}", src, dst, edge_type)
            except ValueError:
                whole = False
                continue
            made.add((src, edge_type, dst))
        if whole:
            said.add(nid)
    return said


def _is_unit(node) -> bool:
    from .nodes.stratigraphic_node import StratigraphicNode
    return isinstance(node, StratigraphicNode) and isinstance(node.name, str)


def migrate_legacy_row_fields(graph) -> Dict[str, Any]:
    """An em.json written before 27 Nov 2026 by pyArchInit's projector
    carries a unit's row columns in its ``data`` (sito, area, settore,
    saggio, ambient, unita_tipo, documentazione, d_stratigrafica,
    d_interpretativa, attivita, struttura, periodo / fase, rapporti,
    datazione_estesa, us). Read in memory as nodes and edges, ONE warning:

    - a place column → the unit ``is_in_location`` its place (the existing
      one of that column and name, else a new ``LocationNodeGroup``);
    - ``unita_tipo`` → the class (a Combinar on a US becomes a CombinerNode,
      a USVs a StructuralVirtualStratigraphicUnit), a localized code kept as
      ``source_code``;
    - ``documentazione`` → one document per «Si» or reference
      (``has_documentation``), a working note for any other answer;
    - ``d_stratigrafica`` → the description, when it has none;
    - ``d_interpretativa`` / ``attivita`` / ``struttura`` → the properties;
    - ``periodo_iniziale`` / ``fase_iniziale`` → ``has_first_epoch`` to the
      epoch of that code, when the file has it;
    - ``rapporti`` → the relations between the units, when the file has none;
      dropped when the edges already say them (:func:`_rows_relations`);
    - ``sito``, ``datazione_estesa``, ``us`` → dropped, the graph says them
      (the site, the epoch, the name).

    A field the graph cannot say (an epoch code the file has no epoch for, a
    number that is not the name's) stays where it was, and is counted. The
    next save writes the nodes. Idempotent. ``node_uuid`` stays (the
    technical key); ``quad_par`` is a place like the others (27 Nov 2026).

    The epochs of such a file are read the same way
    (:func:`migrate_legacy_epoch_fields`)."""
    from .rapporti import canonical_unita_tipo, strip_us_prefix
    out: Dict[str, Any] = {"units": 0, "moved": {}, "kept": {}, "warnings": []}
    candidates = [n for n in list(getattr(graph, "nodes", None) or [])
                  if _row_bag(n) is not None]
    epochs = migrate_legacy_epoch_fields(graph)
    if epochs["epochs"]:
        out["warnings"].extend(epochs["warnings"])
    if not candidates:
        return out
    moved, kept = out["moved"], out["kept"]
    levels = place_levels()
    columns = place_columns(levels)

    def _count(d, k):
        d[k] = d.get(k, 0) + 1

    def _edge(src, tgt, et):
        eid = f"{src}_{et}_{tgt}"
        if graph.find_edge_by_id(eid) is None:
            graph.add_edge(eid, src, tgt, et)

    from .rapporti import strip_us_prefix as _bare
    noted: Dict[str, List[str]] = {}
    aside: Dict[str, int] = {}          # by type of row: they admit no document
    rows: Dict[str, tuple] = {}         # read now: the loop empties the rows
    for node in candidates:
        bag = _row_bag(node)
        rows[node.node_id] = (str(bag.get("us") or _bare(str(node.name))).strip(),
                              str(bag.get("area") or "").strip() or None,
                              bag.get("rapporti"))

    for node in candidates:
        out["units"] += 1
        bag = _row_bag(node)
        # 1. the class
        code = str(bag.get("unita_tipo") or "").strip()
        if code:
            node = _migrate_class(graph, node, code)
            bag = _row_bag(node) or bag
            if row_code(node) == code:
                bag.pop("unita_tipo", None)
                _count(moved, "unita_tipo")
            else:
                _count(kept, "unita_tipo")
        reader = RowReader(graph)
        # 2. the places
        have = reader.places(node)
        for col in PLACE_COLUMNS:
            v = str(bag.get(col) or "").strip()
            if not v:
                bag.pop(col, None)
                continue
            if have.get(col) != v:
                loc = next((n for n in graph.nodes
                            if type(n).__name__ == "LocationNodeGroup"
                            and place_column(n, columns) == col
                            and str(getattr(n, "name", "")).strip() == v), None)
                if loc is None:
                    from .nodes.group_node import LocationNodeGroup
                    kind = _PLACE_KIND[col]
                    loc = LocationNodeGroup(node_id=f"loc::{col}::{kind}::{v}",
                                            name=v, kind=kind)
                    # the key of em-place-level, as the importer (1.6.8)
                    loc.attributes["level"] = levels[col]
                    graph.add_node(loc)
                _edge(node.node_id, loc.node_id, "is_in_location")
            bag.pop(col, None)
            _count(moved, col)
        # 3. the description
        d = bag.get("d_stratigrafica")
        if d is not None:
            if not str(getattr(node, "description", "") or "").strip():
                node.description = str(d)
            if str(node.description) == str(d):
                bag.pop("d_stratigrafica", None)
                _count(moved, "d_stratigrafica")
            else:
                _count(kept, "d_stratigrafica")
        # 4. the properties
        props = reader.properties(node)
        for col, pname in PROPERTY_COLUMNS.items():
            v = bag.get(col)
            if v in (None, ""):
                bag.pop(col, None)
                continue
            if props.get(col) != str(v):
                if props.get(col) is not None or not _allowed(node, "property", "has_property"):
                    _count(kept, col)
                    continue
                from .nodes.property_node import PropertyNode
                pid = f"{node.node_id}_{pname}"
                if graph.find_node_by_id(pid) is None:
                    graph.add_node(PropertyNode(node_id=pid, name=pname,
                                                description=str(v), value=str(v),
                                                property_type=pname))
                _edge(node.node_id, pid, "has_property")
            bag.pop(col, None)
            _count(moved, col)
        # 5. the documentation checklist
        v = bag.get("documentazione")
        if v in (None, ""):
            bag.pop("documentazione", None)
        else:
            before = sum(aside.values())
            notes = documentation_checklist.write(
                graph, node, v, content_nature="2d_object", aside=aside)
            if notes:
                noted[str(node.name or node.node_id)] = notes
            bag.pop("documentazione", None)
            entries = documentation_checklist.read(v)
            if entries is None or len(entries) > sum(aside.values()) - before:
                _count(moved, "documentazione")
        # 6. the first epoch
        p = bag.get("periodo_iniziale")
        if p not in (None, ""):
            f = str(bag.get("fase_iniziale") or "")
            first = reader.epochs(node)
            if first.get("periodo_iniziale") is None:
                epoch = next((n for n in graph.nodes
                              if type(n).__name__ == "EpochNode"
                              and epoch_key(n) == (str(p), f)), None)
                if epoch is not None:
                    _edge(node.node_id, epoch.node_id, "has_first_epoch")
                    first = {"periodo_iniziale": str(p)}
            if first.get("periodo_iniziale") is not None:
                bag.pop("periodo_iniziale", None)
                bag.pop("fase_iniziale", None)
                _count(moved, "periodo_iniziale / fase_iniziale")
            else:
                _count(kept, "periodo_iniziale / fase_iniziale")
        else:
            bag.pop("periodo_iniziale", None)
            bag.pop("fase_iniziale", None)
        # 7. the copies
        for k in _COPIES:
            if k in bag:
                bag.pop(k)
                _count(moved, k)
        us = bag.get("us")
        if us is not None:
            if strip_us_prefix(str(node.name)) == str(us).strip():
                bag.pop("us")
                _count(moved, "us")
            else:
                _count(kept, "us")
    # 8. the rapporti, once every unit has its class
    done = _rows_relations(graph, rows)
    for nid, (_us, _area, raw) in rows.items():
        if raw is None:
            continue
        node = graph.find_node_by_id(nid)
        for bag in (getattr(node, "data", None), getattr(node, "attributes", None)):
            if isinstance(bag, dict) and "rapporti" in bag:
                if nid in done:
                    bag.pop("rapporti")
                _count(moved if nid in done else kept, "rapporti")
                break
    said = ", ".join(f"{k} {v}" for k, v in sorted(moved.items()))
    line = (f"pyArchInit row fields in node.data: {out['units']} unit(s) read "
            f"as nodes and edges ({said or 'nothing to move'})")
    if kept:
        line += "; left in data, the graph cannot say them: " + ", ".join(
            f"{k} {v}" for k, v in sorted(kept.items()))
    out["warnings"].append(line + " — the next save writes the nodes.")
    out["warnings"].extend(documentation_checklist.warning(noted))
    out["warnings"].extend(documentation_checklist.aside_warning(aside))
    return out


def _allowed(node, target_type: str, edge_type: str) -> bool:
    from .graph import Graph
    return Graph.validate_connection(getattr(node, "node_type", None),
                                     target_type, edge_type)


def _migrate_class(graph, node, code: str):
    """The node with the class *code* names (see the importer's
    ``_class_of_row``), its code kept as ``source_code`` when the class does
    not say it back."""
    import importlib
    from .rapporti import canonical_unita_tipo
    from .utils.utils import (STRATIGRAPHIC_CLASS_MAP, apply_legacy_kind,
                              get_stratigraphic_node_class)
    from .nodes.stratigraphic_node import KIND_OF_CODE
    paradata = {"DOC": (".nodes.document_node", "DocumentNode"),
                "Combinar": (".nodes.combiner_node", "CombinerNode"),
                "Extractor": (".nodes.extractor_node", "ExtractorNode"),
                "property": (".nodes.property_node", "PropertyNode")}
    if code in paradata:
        mod, cls = paradata[code]
        klass = getattr(importlib.import_module(mod, __package__), cls)
        extra = {"property_type": "string"} if cls == "PropertyNode" else {}
    else:
        canon = canonical_unita_tipo(code)
        canon = "BR" if canon == "CON" else canon
        if canon not in STRATIGRAPHIC_CLASS_MAP and canon not in KIND_OF_CODE:
            klass, extra = None, {}
        else:
            klass, extra = get_stratigraphic_node_class(canon), {}
    # only a node of the GENERIC class the old projector gave every row is
    # re-classed; a node a person typed keeps its class
    if klass is not None and type(node) is not klass and \
            type(node).__name__ in ("StratigraphicUnit", "StratigraphicNode"):
        node = _reclass(graph, node, klass, **extra)
    if type(node).__name__ == "StratigraphicUnit":
        apply_legacy_kind(node, code)
    if keeps_source_code(node, code):
        node.source_code = code
    return node
