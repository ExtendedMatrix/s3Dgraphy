"""MAPPING AUTHORING — the pure surface a mapping EDITOR is built on.

## What this is, and which of the two mapping layers it belongs to

There are two things called "mapping" in this library and confusing them is the
first mistake available:

* **acquisition mappings** (`s3dgraphy/acquisition/mapping.py` +
  `JSON_config/acquisition_mappings/*.json`) — a flat `field_map` that turns one
  repository's record into an `AcquisitionDescriptor` for the shelf. Not this.
* **rich source mappings** (`s3dgraphy/mappings/` + the importers that read
  `column_mappings` / `relations`) — how a TABLE or an XML becomes nodes, edges
  and paradata in a graph. **This is the one an editor authors**, and this module
  is everything such an editor needs that is not a user interface.

Nothing here draws or asks. It answers four questions, and each one is a question
a UI must not answer for itself:

1. *what is in this source?* — `source_fields()`: columns or XML paths, with
   sample values, so a person maps what they can see;
2. *what can I map it TO?* — `target_catalog()`: the CIDOC classes on offer, each
   already resolved to the EM node type that implements it (or marked
   `cidoc_direct` when no EM type does);
3. *how may these two connect?* — `allowed_edges()`, straight from the
   connections datamodel's `allowed_connections`, the same source the canvas's
   edge picker uses;
4. *is this mapping coherent?* — `validate_mapping()`.

…plus one act: `apply_mapping()`, which runs a mapping over a source either as a
**volatile** auxiliary (in the graph, out of the saved document until a bake) or
as a **bake** straight into it.

## CIDOC-first, with the retro-map (E.D. 2026-08-24)

The picker offers CIDOC classes, not EM types, because that is the vocabulary the
ontology table speaks. The bridge between the two is not a new table: it is the
`mapping.cidoc` field the datamodels ALREADY declare for every node type and
every edge type, read backwards. So a mapping serves both faces — the property
graph natively, the triplestore by projection — and neither is translated into
the other by hand.

Two honest consequences, both measured rather than assumed:

* the inverse is **many-to-one**: `A8 Stratigraphic Unit` is the CIDOC class of
  eight EM types (USVs, USVn, serSU, …). So the index returns candidates, in
  datamodel order, and a mapping that wants one of them says which;
* some CIDOC classes have **no EM type at all** (nothing in the datamodel claims
  them). Those are the `cidoc_direct` candidates: a mapping may still target them,
  and what comes out is a CidocEntityNode that carries its class as its node_type
  (MICRO-PT65), in the em.json like any node — never a node of the RDF projection
  only. A value is not one of these: it is a PropertyNode of a quale that
  declares its CIDOC reading; and a column that would make an entity with no
  class is refused (MICRO «cidoc senza tipo EM», E.D. 24 Dec 2026).

## The schema, generalised (retro-compatible)

`table_settings` becomes `source_settings` with `format_type ∈ {sqlite, xlsx,
csv, xml}`; a column entry may carry `source_path` (for XML) and `cidoc` (the
class the author picked) beside `node_type`. **A mapping written before this
still reads**: `source_settings()` falls back to `table_settings`, and a mapping
with no `cidoc` anywhere behaves exactly as it did.

Two more additions (2026-10-29, le traduzioni), both optional:
`source_settings.header_row` — the row of a sheet holding the column names,
1-based (absent: proposed, see `importer/sheet_header.py`) — and
`source_settings.source_lang` — the BCP 47 language of the source, written as
`data.lang` on the nodes an import creates when it differs from the study's.
Additions, so `SCHEMA_VERSION` stays "1".

## Notes and excluded columns (MICRO-PT68, E.D. 18 Dec 2026) — schema 1.1

The first addition that moves the MINOR of `SCHEMA_VERSION` ("1" → "1.1"): a
mapping carries ``notes`` (on the file and on any entry: text, author, ORCID,
date, a status certain · uncertain · to_validate · missing, transient/closed,
and a request for a glyph, a class or a property) and ``excluded_columns``,
the source columns said not to travel, each with its note. Importers ignore
both; the contract checks their shape; an editor shows what is still open
(:mod:`.annotations`: ``check_notes``, ``open_items``, ``capabilities``).

## A value onto a term of a vocabulary (MICRO-PT66, E.D. 18 Dec 2026) — schema 1.2

``value_terms`` on a column maps a SOURCE value onto a term of an installed
SKOS vocabulary, also when the source has none: the term lands in
``data.concept`` of a PropertyNode (the property's own, or — for a linked
entity — the PropertyNode of the quale the column names), the value stays the
source's word (:mod:`.value_terms`).

## A package of records, and the linked entity (MICRO-PT55, E.D. 12 Dec 2026)

Two more additions, both optional, so `SCHEMA_VERSION` still stays "1":

* **the fifth role of a field, the linked entity** — a column with
  ``is_linked_entity: true`` makes (or finds by name, in the same graph and of
  the same type) a node of the class it names (``cidoc``, resolved to the EM
  type that implements it, else the generic node) and links the record to it
  with the property it names (``link_cidoc``, or ``link_edge_type``). A list in
  one value («stone, wood») is one node per item when the column declares its
  ``separator``. Empty values make nothing;
* **a package** — ``records: [{key, label?, record_path, column_mappings,
  relations?}]`` instead of one ``column_mappings``, and ``record_links:
  [{source, target, cidoc | edge_type, by: "tree" | "key", source_field?,
  target_field?}]`` between them. One import makes every record and every
  link (a key path may climb out of the record with ``../``). ``by: "tree"`` links a record to the record(s) of the other kind
  CLOSEST to it in the document (an ancestor first, then the ones under the
  nearest common container); ``by: "key"`` links it to the records whose
  ``target_field`` holds the value of its ``source_field``. A package reads an
  XML; a mapping without ``records`` reads exactly as before.

## The same record across files, the movable object (MICRO-PT72, E.D. 19 Dec 2026)

Schema 1.4, additions only:

* ``is_key: true`` — the column that is the record's KEY, its stable identifier
  in the source (``IdentificationNumber`` of a CyI record,
  ``http://echoes/Organization/2``). An import finds the node of a record BY
  ITS KEY before it looks at its name, and writes the key on the node as the
  quale ``alternative_label`` (no field in data). Where a source has no key the
  name stays the way, as before;
* ``key: {path, scope?}`` on a linked entity — the key of the record it cites
  (``<OriginatorOfReference sps_id="2" sps_type="Organization">``: path
  ``OriginatorOfReference/@sps_id``, scope ``Organization``, key
  ``Organization/2``). A key matches a node's key when they are equal or one
  ends the other at a ``/`` (``Organization/2`` ends
  ``http://echoes/Organization/2``). With ``repeated`` the path is an attribute
  of the same element (``<source_path>/@sps_id``), read for every sibling;
* ``link_reverse: true`` on a linked entity — the edge goes FROM the entity TO
  the record (an HC1 heritage entity ``identified_with`` the object a record
  describes);
* ``class_by_value: {value: class}`` on the id column — the class of the node
  chosen by its value (an EM type code, an EM type, or a CIDOC class): the
  strata of an icon are US, its gilding an UL;
* ``measures: {name, value, unit?, qualia: {source name: quale}}`` on a
  column whose ``source_path`` is the repeated element of ONE measure (an XML):
  each element becomes a PropertyNode of the dimension quale named by its
  name, the number as value and the unit in ``data.unit`` (node datamodel
  1.6.79); ``unit`` (fixed) or ``unit_column`` on a property column does the
  same for a table;
* ``value_relations: [{source, target, edge_type | cidoc}]`` on a record — an
  edge between two nodes of THIS record kind named by their id values: the
  sequence of the strata of an icon, read from the names of its positions —
  and (schema 1.6) an entity the mapping states (``constant``) in any record
  of the package;
* ``start`` / ``end`` on a constant ``EpochNode``, and ``link: false`` on a
  constant (made, not linked to the record) — schema 1.6.

## More than one arrival for a column (MICRO-PT85, E.D. 19 Dec 2026) — schema 1.8

A column of a TABLE is keyed by its name, so it had one arrival only; a field
of an XML could already have two (a second entry ``name#2`` on the same
``source_path``). ``also: [{...}, ...]`` on a column gives a table the same:
each item is one more arrival of the SAME value, written with the keys an
arrival has (``node_type``, ``cidoc``, ``property_name``, ``is_linked_entity``
with its link, ``is_description``, ``value_terms``, ``unit``, ``separator``,
``notes``…). It never carries the column's identity (``is_id``, ``is_key``,
``is_relation``, ``is_filter``, ``is_passthrough``, ``constant``) nor a
source of its own (``source_column``, ``source_path``, a nested ``also``):
the source is the column. :func:`expand_also` reads it as entries of their own,
``name#2``, ``name#3`` (the first number no other entry has), each with
``source_column: name`` — what the importers read; the column keeps its first
arrival. A property arriving there is named by its quale (``display_name``),
the column's name being the first arrival's. A 1.7 reader ignores ``also`` and imports the first arrival only.

## The transformations (MICRO-PT85, E.D. 19 Dec 2026, decision 3)

The transformations an editor shows on a line are the keys that already
exist: a vocabulary (``value_terms``), a unit (``unit`` / ``unit_column`` /
``measures``), a date read beside (``act_date_column`` / ``act_year_column``),
the division of a text (``separator``). No ``transform`` key is added until a
concrete case needs one (a conversion of units with a factor, a date format):
then it is a decision on the grammar, not an editor's.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date as _date
from functools import lru_cache
from importlib.resources import files
from typing import Any, Dict, List, Optional, Tuple

#: The mapping schema this module reads and writes. The MAJOR moves on a
#: breaking change to the shape; the MINOR on an addition a reader of the older
#: grammar may ignore. "1.1" (MICRO-PT68, E.D. 18 Dec 2026): ``notes`` on the
#: file and on any entry, and ``excluded_columns`` (:mod:`.annotations`) — a
#: 1.0 reader reads a 1.1 file exactly as before, since importers ignore both.
#: Until 1.0 every addition (`source_path`, `cidoc`, packages…) left it at "1".
#: "1.2" (MICRO-PT66, E.D. 13 and 18 Dec 2026): ``value_terms`` on a column — a
#: source value mapped onto a term of an installed vocabulary
#: (:mod:`.value_terms`); a 1.1 reader imports the value as text, as before.
#: "1.3" (MICRO-PT67, 18 Dec 2026): ``repeated`` on a linked-entity column of
#: an XML — every sibling at its path is an entity of its own (Derynia's six
#: materials of one decoration); a 1.2 reader reads the first, as before.
#: "1.4" (MICRO-PT72, E.D. 19 Dec 2026): the same record across files and what
#: a record of a movable object needs — ``is_key`` (a column that is the
#: record's stable identifier, recognised across files BEFORE the name) and
#: ``key`` on a linked entity (the identifier of the record it cites);
#: ``link_reverse`` (the edge goes from the entity to the record);
#: ``class_by_value`` on the id column (the record's class chosen by its value);
#: ``measures`` (value and unit into the dimension qualia) and ``unit`` /
#: ``unit_column`` on a property; ``value_relations`` (edges between records
#: named by their values). A 1.3 reader ignores all of them, as before.
#: "1.5" (MICRO-PT75, E.D. 19 Dec 2026, Derynia as ECHOES D7.1 Fig. 11):
#: ``constant`` on a linked entity (a value the mapping states, the source
#: having none) and ``link_from`` (the entity hangs from another linked entity
#: of the record: the production of an icon has its time-span, place and
#: actor). A 1.4 reader ignores both.
#: "1.6" (MICRO-PT77, E.D. 19 Dec 2026, the stratigraphy of the Derynia icon):
#: ``value_relations`` may name an entity the mapping STATES (a constant of
#: any record of the package: the wooden support, the bole); ``start`` /
#: ``end`` on a constant ``EpochNode`` (the dates of the painting, of the
#: restoration); ``link: false`` on a constant (made, linked only by the value
#: relations). A 1.5 reader says the value relation's end is missing, makes
#: the epoch without dates and links it to the record by a generic edge.
#: "1.7" (MICRO-PT83, E.D. 19 Dec 2026, the mapper in two windows): ``voices``
#: on a relation column ``handled_by`` a subsystem — ``{voice: {edge_type?,
#: notes?}}``, the voices of the source's relation vocabulary («Copre»,
#: «Uguale a») discussed one by one, with the status and notes of any entry
#: (the band «Relazioni» of the editor). The edge stays the subsystem's: a
#: voice given another edge is refused by the contract. A 1.6 reader ignores
#: them (importers ignore notes).
#: "1.8" (MICRO-PT85, E.D. 19 Dec 2026, decision 2 on the PT83 report): ``also``
#: on a column — more than one arrival for a column of a TABLE, each item an
#: arrival of the same value (:func:`expand_also`: ``name#2``… with
#: ``source_column``). A 1.7 reader imports the first arrival only.
#: "1.9" (MICRO-PT94, E.D. 22 Dec 2026, the descriptions of pyArchInit's fields
#: by Enzo Cocca): the COMPOSITION of a value (:mod:`.compose`) — 
#: ``source_settings.name_compose``, the label of a record composed from parts
#: (columns, fixed text, the first non-empty of more columns, a parameter given
#: at import: ``site_code``), with a separator that falls with an empty part,
#: case, zeros in front, a table of substitutions; ``compose`` on an entry, a
#: DERIVED arrival (never goes back); and ``source_list`` on a column (mapped
#: or excluded) — ``{code, name, open?}``, the list of the source's own
#: thesaurus the column is chosen from (pyArchInit «2.3 Definizione
#: stratigrafica»), said and not imported: the words travel as they are
#: (``open``: the source accepts a word outside the list). A 1.8 reader reads
#: ``node_name_template`` (kept beside ``name_compose``), ignores composed
#: arrivals (no column has their name) and ``source_list``.
#: "1.10" (MICRO-PT102, E.D. 23 Dec 2026, the columns of the source list): an
#: entry of ``value_terms.terms`` may give the datamodel's CLOSED FIELDS of the
#: record's node instead of a concept — ``{"fields": {"content_nature":
#: "3d_object", "document_subtype": "3d_model"}}`` — a table of
#: correspondences where a value without an entry does not enter
#: (:func:`s3dgraphy.mappings.value_terms.fields_for`). A 1.9 reader refuses
#: the entry as a term without a concept and imports the value as text.
#: "1.11" (MICRO-PYA5, E.D. 29 Dec 2026): the number of the rules written the
#: same day by MICRO-PYA1 and MICRO-PYA2, and of two more. All optional:
#: the keys of :mod:`.row_rules` — ``range_limit``, ``property_part``
#: (``description``, ``value``), ``cell_format`` (``list``, ``measures``),
#: ``code_pattern``, ``by_unit_kind``, ``when_empty`` (the older columns read
#: when this one is empty) — and a group as an arrival (``ActivityNodeGroup``
#: without an act, ``FunctionalUnitNodeGroup``); the keys of
#: :mod:`s3dgraphy.importer.table_records`, a table whose rows are not units —
#: ``table_settings.reader`` / ``record_id`` / ``same_as`` / ``site_column``,
#: ``place_chain``, ``study_link``, ``row_link``, ``is_own``, ``required``,
#: ``property_element`` (``find_class``, ``find_part``, and since MICRO-PYA6,
#: same day and same number, not yet released, ``concept``; read through
#: ``value_terms`` and ``source_list``, or a ``constant``); ``cidoc_direct``
#: stated by the author;
#: ``source_list.scheme``, the SKOS scheme the source's list is published as
#: (:mod:`.source_lists`). A 1.10 reader imports the column's own arrival,
#: refuses ``source_list.scheme`` when it validates, and reads the rows of a
#: table with ``reader`` as units: such a mapping needs a 1.11 reader. From
#: here on a reader that meets a NEWER number says it and ignores what it does
#: not know (:func:`newer_grammar`).
#: "1.12" (MICRO-PYA10, E.D. 30 Dec 2026): three things, all optional.
#: ``sub_units`` (:mod:`.sub_units`), the parts of a unit that some columns of
#: its row describe, each a unit of its own type inside it; ``when_unit_type``
#: on a column (:mod:`.row_rules`), read and written back on the units of those
#: types only; and the way back of a linked entity in the units' table — with
#: ``cidoc`` and ``link_cidoc`` (or ``link_edge_type``) and no other role a
#: column is one also without ``is_linked_entity``. A 1.11 reader makes no
#: sub-unit, and reads and writes a ``when_unit_type`` column on every unit.
#: "1.13" (MICRO-PYA12, E.D. 30 Dec 2026 and 1 Jan 2027): a sub-unit is a
#: COMPONENT (node datamodel 1.6.112: ``COMP`` by default, ``serCOMP``,
#: ``COMPD``, ``serCOMPD``), its id stable and opaque, its group said by its
#: ``definition`` (the sub-unit's new key, by default its display name); the way
#: back recognises it from the connector (``is_part_of`` the unit) and that
#: definition, no longer from the id ``<unit>::sub::<name>``. On a unit of a
#: ``when_unit_type``, the column of every unit that gives the same part of the
#: same quale is the fallback of the column of the type (ONE measure; both
#: filled with different values: the column of the type, and a warning).
#: ``link_from_act`` on a linked entity: the link leaves from the unit's act of
#: that kind (``crm:P14_carried_out_by`` from the excavation, an E7), found or
#: made. A 1.12 reader refuses a component as a sub-unit's type and links
#: ``link_from_act`` from the unit.
SCHEMA_VERSION = "1.13"

#: The sources a mapping can describe. `xml` is the new one and it is why
#: `table_settings` had to become `source_settings`: an XML has no table.
#: `fmpxml` is a FileMaker export: XML syntax, table shape, field names in a
#: METADATA block and values matched to them BY POSITION. It is its own format
#: rather than a flavour of `xml` because the plain XML reader does not fail on
#: one — it produces rows whose columns all collide, which looks like data.
FORMATS = ("sqlite", "xlsx", "csv", "xml", "fmpxml")

#: How many example values a field carries. Three is enough to recognise a column
#: and few enough that a 200-column source stays one screen.
SAMPLE_COUNT = 3

_NODE_DATAMODEL = "s3Dgraphy_node_datamodel.json"
_CONNECTIONS_DATAMODEL = "s3Dgraphy_connections_datamodel.json"

#: The datamodel sections that declare node classes. Listed rather than
#: discovered because a section that appears tomorrow should show up in a diff,
#: not silently change what a picker offers.
_NODE_SECTIONS = (
    "node_types", "stratigraphic_nodes", "temporal_nodes", "group_nodes",
    "paradata_nodes", "reference_nodes", "visualization_nodes", "rights_nodes",
    "container_nodes", "hdto_nodes", "dtc_nodes", "narrative_nodes",
    "sample_nodes", "fallback_nodes",
)


def _load(filename: str) -> Dict[str, Any]:
    resource = files("s3dgraphy").joinpath("JSON_config", filename)
    with resource.open("r", encoding="utf-8") as handle:
        return json.load(handle)


# ── the schema, generalised ──────────────────────────────────────────────────

def source_settings(mapping: Dict[str, Any]) -> Dict[str, Any]:
    """The source block of a mapping — `source_settings`, or `table_settings`.

    Retro-compatibility is the whole reason this is a function: every mapping on
    disk today says `table_settings`, and rewriting them would be a migration
    nobody asked for. New mappings say `source_settings`; both read.
    """
    settings = mapping.get("source_settings")
    if isinstance(settings, dict) and settings:
        out = dict(settings)
    else:
        out = dict(mapping.get("table_settings") or {})
    out.setdefault("format_type", "xlsx")
    return out


def format_of(mapping: Dict[str, Any]) -> str:
    return str(source_settings(mapping).get("format_type") or "xlsx").lower()


# ── MICRO-PT85 · grammar 1.8 · more than one arrival for a column ────────────

#: What an arrival in ``also`` may not carry: the column's identity and its
#: source stay the column's.
ALSO_REFUSED = ("is_id", "is_key", "is_relation", "is_filter", "is_passthrough",
                "filter_required", "handled_by", "voices", "constant",
                "also", "source_column", "source_path")

#: The keys that say WHERE an arrival goes — an item of ``also`` names one.
_ARRIVAL_KEYS = ("node_type", "cidoc", "property_name", "is_linked_entity",
                 "is_description", "measures")


def also_entry_names(columns: Dict[str, Any], name: str) -> List[str]:
    """The names :func:`expand_also` gives the ``also`` items of ``name``, in
    order: ``name#2``, ``name#3``… skipping a name another entry already has
    (an XML's ``name#2``)."""
    column = (columns or {}).get(name)
    items = column.get("also") if isinstance(column, dict) else None
    if not isinstance(items, list):
        return []
    taken = set(columns)
    out: List[str] = []
    n = 2
    for item in items:
        if not isinstance(item, dict):
            continue
        while f"{name}#{n}" in taken:
            n += 1
        out.append(f"{name}#{n}")
        taken.add(out[-1])
    return out


def _is_entity_by_its_link(column: Any) -> bool:
    """MICRO-PYA10 (grammar 1.12) · a column that names a CIDOC class AND the
    property the record holds it by, and says no other role, is a linked entity
    also without ``is_linked_entity``: nothing else has a link."""
    return (isinstance(column, dict) and bool(column.get("cidoc"))
            and bool(column.get("link_cidoc") or column.get("link_edge_type"))
            and "is_linked_entity" not in column
            and not any(column.get(k) for k in (
                "node_type", "property_name", "property_element", "is_id", "is_filter",
                "is_passthrough", "is_relation", "is_description", "is_attribute")))


def linked_columns(mapping: Dict[str, Any]) -> Dict[str, Any]:
    """The linked entities of a mapping, their class RESOLVED as
    :func:`normalize_mapping` does, whether the file was normalised or not: the
    import and the way back make and look for the same class."""
    columns = expand_also((mapping or {}).get("column_mappings") or {})
    linked = {n: c for n, c in columns.items()
              if isinstance(c, dict) and c.get("is_linked_entity")}
    return normalize_mapping({"column_mappings": linked})["column_mappings"] if linked else {}


def expand_also(columns: Dict[str, Any]) -> Dict[str, Any]:
    """``column_mappings`` with every ``also`` arrival as an entry of its own
    (grammar 1.8) — a new dict, the input untouched. The column keeps its
    first arrival (``also`` taken off); each item becomes ``name#N`` right
    after it, with ``source_column: name`` (and the column's ``source_path``,
    for an XML), the keys of :data:`ALSO_REFUSED` dropped. A block without
    ``also`` comes back equal."""
    if not isinstance(columns, dict):
        return columns
    if any(_is_entity_by_its_link(c) for c in columns.values()):
        columns = {n: {**c, "is_linked_entity": True} if _is_entity_by_its_link(c) else c
                   for n, c in columns.items()}
    if not any(isinstance(c, dict) and "also" in c for c in columns.values()):
        return columns
    out: Dict[str, Any] = {}
    for name, column in columns.items():
        if not isinstance(column, dict) or "also" not in column:
            out[name] = column
            continue
        out[name] = {k: v for k, v in column.items() if k != "also"}
        items = [i for i in (column.get("also") or []) if isinstance(i, dict)] \
            if isinstance(column.get("also"), list) else []
        for key, item in zip(also_entry_names(columns, name), items):
            entry = {k: v for k, v in item.items() if k not in ALSO_REFUSED}
            entry["source_column"] = name
            if entry.get("property_name") and not entry.get("display_name"):
                # the property of a second arrival is named by its quale: the
                # column's name is already the first arrival's (one id each)
                entry["display_name"] = str(entry["property_name"])
            if column.get("source_path"):
                entry["source_path"] = column["source_path"]
            out[key] = entry
    return out


def entities_alike(mapping: Dict[str, Any], record: Any = None) -> Dict[str, str]:
    """``{column: another column}``: the linked entities that hang from the
    same node, of one class and by one edge. ``record`` is the node they hang
    from (by default one of the type of the id column)."""
    from ..importer.base_importer import linked_entity_class, linked_entity_edge
    linked = linked_columns(mapping)
    if len(linked) < 2:
        return {}
    if record is None:
        from ..utils.utils import get_stratigraphic_node_class
        idc = _id_column(mapping.get("column_mappings") or {}) or {}
        klass, _name = linked_entity_class(normalize_mapping(
            {"column_mappings": {"id": idc}})["column_mappings"]["id"]) if (
            idc.get("node_type") or idc.get("cidoc")) else (get_stratigraphic_node_class("US"), "")
        if klass is None or klass.__name__ == "CidocEntityNode":
            return {}
        record = klass.__new__(klass)
    first: Dict[Any, str] = {}
    out: Dict[str, str] = {}
    act = None
    for col, cfg in linked.items():
        if cfg.get("link") is False or cfg.get("link_from") or "constant" in cfg:
            continue
        klass, name = linked_entity_class(cfg)
        if klass is None:
            continue
        origin = record
        if cfg.get("link_from_act"):                    # MICRO-PYA12: from the act
            if act is None:
                from ..nodes.group_node import ActivityNodeGroup
                act = ActivityNodeGroup.__new__(ActivityNodeGroup)
            origin = act
        key = (klass, name, linked_entity_edge(cfg, origin, name)[0],
               bool(cfg.get("link_reverse")), cfg.get("link_from_act"))
        twin = first.setdefault(key, col)
        if twin != col:
            out[col] = twin
            out.setdefault(twin, col)
    return out


def expand_mapping_also(mapping: Dict[str, Any]) -> Dict[str, Any]:
    """A mapping (flat or a package) with :func:`expand_also` applied to every
    ``column_mappings`` — a shallow copy where something changed, the same
    object otherwise."""
    if not isinstance(mapping, dict):
        return mapping
    out = mapping
    if isinstance(mapping.get("column_mappings"), dict):
        cols = expand_also(mapping["column_mappings"])
        if cols is not mapping["column_mappings"]:
            out = dict(mapping)
            out["column_mappings"] = cols
    if isinstance(mapping.get("records"), list):
        records = []
        changed = False
        for r in mapping["records"]:
            if isinstance(r, dict) and isinstance(r.get("column_mappings"), dict):
                cols = expand_also(r["column_mappings"])
                if cols is not r["column_mappings"]:
                    r = {**r, "column_mappings": cols}
                    changed = True
            records.append(r)
        if changed:
            out = dict(out) if out is mapping else out
            out["records"] = records
    return out


def check_also(columns: Dict[str, Any], errors: List[str]) -> None:
    """The shape of ``also`` (grammar 1.8): a list of objects, each naming
    where it arrives and carrying none of :data:`ALSO_REFUSED`."""
    for name, column in (columns or {}).items():
        if not isinstance(column, dict) or "also" not in column:
            continue
        items = column["also"]
        if not isinstance(items, list):
            errors.append(f"column {name!r}: also is a list of arrivals [{{...}}, ...]")
            continue
        for i, item in enumerate(items):
            where = f"column {name!r}: also[{i}]"
            if not isinstance(item, dict):
                errors.append(f"{where} is not an object")
                continue
            refused = [k for k in ALSO_REFUSED if k in item]
            if refused:
                errors.append(f"{where} carries {', '.join(refused)}: an arrival in also "
                              f"takes the value of the column, never its identity nor "
                              f"a source of its own")
            if not any(item.get(k) for k in _ARRIVAL_KEYS):
                errors.append(f"{where} arrives nowhere: name node_type, cidoc, "
                              f"property_name, is_linked_entity or is_description")


# ── MICRO-PT94 · grammar 1.9 · the lists of the source ───────────────────────

def check_source_lists(mapping: Dict[str, Any], errors: List[str]) -> None:
    """The shape of ``source_list`` on a column, mapped or excluded:
    ``{code, name, open?, scheme?}`` — the source's own list the column is
    chosen from, and the SKOS scheme it is published as (grammar 1.11)."""
    from . import sub_units as _sub_units
    blocks = [("column", mapping.get("column_mappings") or {}),
              ("excluded column", mapping.get("excluded_columns") or {}),
              ("sub-unit column", _sub_units.columns_in(mapping))]
    for kind, block in blocks:
        if not isinstance(block, dict):
            continue
        for name, column in block.items():
            if not isinstance(column, dict) or "source_list" not in column:
                continue
            sl = column["source_list"]
            where = f"{kind} {name!r}: source_list"
            if not isinstance(sl, dict):
                errors.append(f"{where} is an object {{code, name, open?, scheme?}}")
                continue
            for key in sl:
                if key not in ("code", "name", "open", "scheme"):
                    errors.append(f"{where}: {key!r} is not one of code, name, open, scheme")
            if "scheme" in sl and not str(sl["scheme"]).startswith(("http://", "https://", "urn:")):
                errors.append(f"{where}: scheme is the URI of a skos:ConceptScheme")
            if not (isinstance(sl.get("name"), str) and sl["name"].strip()):
                errors.append(f"{where} names the list (name)")
            if "code" in sl and not isinstance(sl["code"], str):
                errors.append(f"{where}: code is a string («2.3»)")
            if "open" in sl and not isinstance(sl["open"], bool):
                errors.append(f"{where}: open is true or false")


def _source_side_columns(mapping: Dict[str, Any]) -> set:
    """The columns a mapping reads beside its entries (excluded, epochs, acts)."""
    from .sub_units import columns_in
    out = set((mapping.get("excluded_columns") or {}).keys()) | set(columns_in(mapping))
    for col in (mapping.get("column_mappings") or {}).values():
        if isinstance(col, dict):
            for key in ("act_date_column", "act_year_column"):
                if col.get(key):
                    out.add(str(col[key]))
            if isinstance(col.get("when_empty"), list):
                out |= {str(c) for c in col["when_empty"]}
    for item in mapping.get("epoch_mappings") or []:
        if isinstance(item, dict):
            for key in ("period_column", "phase_column", "site_column"):
                if item.get(key):
                    out.add(str(item[key]))
    return out


def fill_also(row: Dict[str, Any], columns: Dict[str, Any]) -> Dict[str, Any]:
    """A row read from a source, with the value of its column under the name
    of every arrival that reads it (``source_column``, grammar 1.8) — in
    place, and returned. A value already there (an XML read by
    ``source_path``) is left as it is."""
    for name, column in (columns or {}).items():
        if not isinstance(column, dict):
            continue
        src = column.get("source_column")
        if src and src in row and row.get(name) in (None, ""):
            row[name] = row[src]
    return row


def normalize_mapping(mapping: Dict[str, Any]) -> Dict[str, Any]:
    """A mapping with its CIDOC choices RESOLVED — a copy, never in place.

    For every column that names a `cidoc` class and no `node_type`, the EM type
    that implements it is filled in from the inverse index. When nothing does, the
    column is marked `cidoc_direct: true` and left without a node type: the
    importers make a CidocEntityNode of that class for it (MICRO-PT65), and a
    column with no class of the registry is refused (MICRO «cidoc senza tipo
    EM»). Marking it is the point — a column that silently got no type would
    look like a mapping mistake for ever.
    """
    out = json.loads(json.dumps(mapping))          # deep copy, JSON-safe by construction
    out["source_settings"] = source_settings(mapping)
    from ..importer import spot_heights as _spot
    if _spot.is_spot_mapping(mapping):             # MICRO-PT16: nothing to resolve
        if not mapping.get("source_settings") and not mapping.get("table_settings"):
            out["source_settings"].pop("format_type", None)
        return out
    if is_package(mapping):
        records = []
        for record in out.get("records") or []:
            if not isinstance(record, dict):
                continue
            one = normalize_mapping(record_mapping(mapping, record))
            fixed = dict(record)
            fixed["column_mappings"] = one.get("column_mappings") or {}
            if one.get("relations"):
                fixed["relations"] = one["relations"]
            records.append(fixed)
        out["records"] = records
        return out
    index = cidoc_index()
    if isinstance(out.get("column_mappings"), dict):
        out["column_mappings"] = expand_also(out["column_mappings"])   # grammar 1.8
    for name, column in (out.get("column_mappings") or {}).items():
        if not isinstance(column, dict):
            continue
        # A column that names a PROPERTY is a PropertyNode — and that string is
        # resolved from the datamodel here rather than typed in whatever tool is
        # authoring the mapping. An editor should not have to know the name of a
        # class to say "this field is a property of the record", and a literal in
        # a UI is a literal that outlives the datamodel that justified it.
        if column.get("property_name") and not column.get("node_type"):
            column["node_type"] = property_node_type()
        cidoc = str(column.get("cidoc") or "").strip()
        if column.get("is_linked_entity") and _is_catalogue_period(column, index):
            # E.D., 13 Dec 2026 (MICRO-PT65): a period READ FROM A CATALOGUE is an
            # interpretation of whoever made the record, not an epoch of the
            # study: a CIDOC entity E4 Period, out of the lanes, until a person
            # validates it and gives it a start and an end (cidoc_entities.validate_period)
            column.pop("node_type", None)
            column["cidoc_direct"] = True
            column["catalogue_period"] = True
            continue
        if not cidoc:
            continue
        if column.get("node_type") or column.get("cidoc_direct"):
            # the author was explicit; leave it (MICRO-PYA2: cidoc_direct asks the
            # CIDOC class itself, although an EM type implements it — a worker is
            # an E21 Person, not an author)
            continue
        candidates = _candidates_of(index, cidoc)
        chosen = default_candidate(candidates)
        if chosen:
            column["node_type"] = chosen["em_type"]
            column["cidoc_resolved_from"] = cidoc
            if chosen.get("via"):
                # MICRO-PT54 · the declared value that makes the node this class
                column["cidoc_via"] = dict(chosen["via"])
        else:
            column["cidoc_direct"] = True
    for relation in (out.get("relations") or []):
        if not isinstance(relation, dict):
            continue
        cidoc = str(relation.get("cidoc") or "").strip()
        if cidoc and not relation.get("edge_type"):
            props = index["properties"].get(cidoc) or []
            if props:
                relation["edge_type"] = props[0]["edge_type"]
                relation["cidoc_resolved_from"] = cidoc
    return out


def _is_catalogue_period(column: Dict[str, Any], index: Dict[str, Any]) -> bool:
    """A linked entity that would be an EPOCH: named EpochNode, or of a class
    whose default EM type is one (E4 Period) — unless the mapping STATES it
    with its dates (MICRO-PT77, schema 1.6: a constant with ``start`` and
    ``end``), which is the author's period, not one read from a catalogue."""
    if isinstance(column.get("constant"), str) and "start" in column and "end" in column:
        return False
    if column.get("node_type"):
        return str(column["node_type"]) == "EpochNode"
    cidoc = str(column.get("cidoc") or "").strip()
    chosen = default_candidate(_candidates_of(index, cidoc)) if cidoc else None
    return bool(chosen) and chosen["em_type"] == "EpochNode"


@lru_cache(maxsize=1)
def property_node_type() -> str:
    """The node type a PROPERTY column produces, from the datamodel.

    Read rather than written down, so the one place the name lives is the file
    that defines it. Falls back to the literal only if the datamodel cannot be
    read at all — a mapping is more useful than a purity.
    """
    node_dm = _load(_NODE_DATAMODEL)
    for section in _NODE_SECTIONS:
        for _path, key, entry in _node_entries(node_dm.get(section) or {}):
            if str(entry.get("class") or key) == "PropertyNode":
                return str(entry.get("class") or key)
    return "PropertyNode"


def _numbers(version: Any) -> Tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", str(version or ""))[:3])


def newer_grammar(mapping: Any) -> Optional[str]:
    """The warning of a mapping written in a grammar NEWER than this reader's
    (MICRO-PYA5, grammar 1.11), or None. The number is the one of the stamp
    (``_validated_against.schema_version``)."""
    stamp = mapping.get(STAMP_KEY) if isinstance(mapping, dict) else None
    was = stamp.get("schema_version") if isinstance(stamp, dict) else None
    if was is None or _numbers(was) <= _numbers(SCHEMA_VERSION):
        return None
    return (f"this mapping is written in the grammar {was}, and this version of s3Dgraphy "
            f"reads up to {SCHEMA_VERSION}: what it does not know is ignored, the rest is "
            f"read. Update s3Dgraphy to read all of it")


#: what stops a mapping whatever grammar it is written in: without these
#: there is no rest to read
_NOTHING_TO_READ = ("column_mappings is missing", "no column carries is_id",
                    "source_settings.format_type", "is not an object")


def validate_mapping(mapping: Dict[str, Any]) -> Dict[str, Any]:
    """`{ok, errors, warnings}` — structural, and it names the field
    (:func:`_validate`). A mapping of a NEWER grammar is not refused for what
    this reader does not know: its errors are warnings, except the ones that
    leave nothing to read."""
    report = _validate(mapping)
    newer = newer_grammar(mapping)
    if newer is None:
        return report
    stop = [e for e in report["errors"] if any(n in e for n in _NOTHING_TO_READ)]
    return {"ok": not stop, "errors": stop,
            "warnings": [newer] + [f"ignored: {e}" for e in report["errors"] if e not in stop]
            + report["warnings"]}


def _validate(mapping: Dict[str, Any]) -> Dict[str, Any]:
    """`{ok, errors, warnings}` — structural, and it names the field.

    Errors are the things that make a mapping unusable (no columns, no id, an
    unknown format, a relation pointing at a column that is not mapped). Warnings
    are the things that make it *surprising*: an XML mapping with no
    `record_path`, a CIDOC class nothing in EM implements. The split matters
    because an editor should be able to save work in progress.
    """
    # MICRO-PT16 · a mapping of SPOT HEIGHTS (kind «spot_heights») has its own
    # grammar — record, position, groups of repeated columns, categories and
    # their epochs, the vocabulary of the codes — and its own validator
    from ..importer import spot_heights as _spot
    if _spot.is_spot_mapping(mapping):
        return _spot.validate(mapping)
    if is_package(mapping):
        return validate_package(mapping)
    errors: List[str] = []
    warnings: List[str] = []
    columns = mapping.get("column_mappings")
    if not isinstance(columns, dict) or not columns:
        errors.append("column_mappings is missing or empty: a mapping with no "
                      "columns maps nothing")
        columns = {}
    # MICRO-PT85 · grammar 1.8: the shape of `also`, then every arrival is
    # checked as an entry of its own
    check_also(columns, errors)
    columns = expand_also(columns)
    settings = source_settings(mapping)
    # MICRO-PT94 · grammar 1.9: the compositions (label, arrivals) and the
    # source's lists
    from . import compose as _compose
    from . import row_rules as _row_rules
    _compose.check_settings(settings, errors)
    _compose.check_columns(columns, errors)
    check_source_lists(mapping, errors)
    if isinstance(settings.get("name_compose"), dict):
        _missing = [c for c in _compose.columns_of(settings["name_compose"])
                    if c not in columns and c not in _source_side_columns(mapping)]
        if _missing:
            warnings.append(f"source_settings.name_compose reads {', '.join(_missing)}, "
                            f"which the mapping neither maps nor excludes")
    fmt = str(settings.get("format_type") or "").lower()
    if fmt not in FORMATS:
        errors.append(f"source_settings.format_type {fmt!r} is not one of "
                      f"{list(FORMATS)}")
    # …and a csv has NEITHER a table nor a sheet: it is one table in one file, so
    # asking for the name of it was a warning nobody could act on (measured on a
    # perfectly good csv mapping).
    if fmt in ("sqlite", "xlsx") and not (
            settings.get("table_name") or settings.get("sheet_name") is not None):
        warnings.append(f"a {fmt} source usually names its table/sheet "
                        f"(source_settings.table_name / sheet_name)")
    if fmt == "fmpxml" and (settings.get("record_path")
                            or settings.get("table_name")):
        warnings.append("a fmpxml source is one table per file: `record_path` "
                        "and `table_name` are not read")
    if fmt == "xml" and not settings.get("record_path"):
        warnings.append("an XML source needs source_settings.record_path — the "
                        "element that is one RECORD; without it every field would "
                        "have to be absolute and there would be no rows")

    ids = [name for name, c in columns.items()
           if isinstance(c, dict) and c.get("is_id")]
    if not ids:
        errors.append("no column carries is_id: the importer would not know what "
                      "identifies a record")
    else:
        _idc = columns[ids[0]] if len(ids) == 1 else {}
        if _idc.get("cidoc_direct") and not _idc.get("cidoc") and not _idc.get("node_type"):
            # MICRO «cidoc senza tipo EM» (E.D. 24 Dec 2026) · a record that
            # would be born a CIDOC entity of no class: refused, never an E1
            errors.append(f"column {ids[0]!r}: the id is marked cidoc_direct with no "
                          f"class — name its class with cidoc (a class of the CIDOC "
                          f"registry); no node is made without its class")
    if len(ids) > 1:
        errors.append(f"more than one is_id column ({', '.join(sorted(ids))}): a "
                      f"record has one identity")

    index = cidoc_index()
    from ..terms import deprecated_quale
    for name, column in columns.items():
        if not isinstance(column, dict):
            errors.append(f"column {name!r} is not an object")
            continue
        # MICRO-ENZ1 (qualia 1.6.44) · a deprecated quale is still read, and said
        gone = deprecated_quale(column.get("property_name")) \
            if column.get("property_name") else None
        if gone:
            instead = f"property_name {gone.get('quale')!r}"
            if gone.get("range_limit"):
                instead += f" with range_limit {gone['range_limit']!r}"
            if gone.get("when_unit_type"):
                instead += f" and when_unit_type {gone['when_unit_type']!r}"
            warnings.append(f"column {name!r}: the quale {column['property_name']!r} is "
                            f"deprecated — write {instead} ({gone['why']})")
        cidoc = str(column.get("cidoc") or "").strip()
        if cidoc and not default_candidate(_candidates_of(index, cidoc)) \
                and not column.get("node_type"):
            narrower = [c["em_type"] for c in _candidates_of(index, cidoc)]
            if narrower:
                # MICRO-PT54 · E39 Actor: AuthorAINode implements it, but is narrower
                warnings.append(f"column {name!r}: only a narrower EM type implements "
                                f"{cidoc!r} ({', '.join(narrower)}) — by default it will "
                                f"be {_cidoc_entity_phrase(cidoc)}; name "
                                f"node_type to choose it")
            elif _is_cidoc_class(cidoc):
                warnings.append(f"column {name!r}: no EM node type implements "
                                f"{cidoc!r} — it will be {_cidoc_entity_phrase(cidoc)}")
            else:
                # MICRO «cidoc senza tipo EM» (E.D. 24 Dec 2026) · an error: the
                # anonymous node (an E1 standing for a class nobody declares) is
                # closed — the row is refused, as the mapping contract refuses it
                errors.append(f"column {name!r}: {cidoc!r} is neither an EM type's class "
                              f"nor a class of the CIDOC registry — the column is refused "
                              f"(no node is made without its class)")
        if column.get("is_linked_entity") and _is_catalogue_period(column, index):
            warnings.append(f"column {name!r}: a period read from a catalogue is the "
                            f"record's interpretation — a CIDOC entity E4 Period, out of "
                            f"the lanes until a person validates it and dates it")
        if fmt == "xml" and not column.get("source_path") and "constant" not in column \
                and "compose" not in column:
            warnings.append(f"column {name!r}: an XML field needs source_path")
        if column.get("is_linked_entity"):
            _check_linked_entity(name, column, columns, index, errors, warnings)
        # MICRO-PT67 · `repeated`: every sibling at the path, one entity each
        if "repeated" in column:
            if not isinstance(column["repeated"], bool):
                errors.append(f"column {name!r}: repeated is true or false")
            elif column["repeated"] and not column.get("is_linked_entity"):
                errors.append(f"column {name!r}: repeated reads every sibling as one "
                              f"entity each — only a linked entity may declare it")
            elif column["repeated"] and fmt != "xml":
                warnings.append(f"column {name!r}: repeated is read in an XML only — "
                                f"a table cell has no siblings (use separator)")
        # MICRO-PT72 · keys, reverse links, class by value, measures, units
        _check_pt72_column(name, column, columns, fmt, errors, warnings)
        # MICRO-PT75 · a value the mapping states, an entity linked to an entity
        _check_pt75_column(name, column, columns, errors, warnings)
        # MICRO-PYA1 · the rules of a table column (limits, lists, kinds)
        _row_rules.check(name, column, columns, errors, warnings, fmt)
        # MICRO-PT66 · a source value mapped onto a term of a vocabulary
        from .value_terms import check as _check_terms
        _terr, _twarn = _check_terms(name, column)
        errors += _terr
        warnings += _twarn
        target = column.get("target_id_column")
        if target and target not in columns:
            errors.append(f"column {name!r}: target_id_column {target!r} is not "
                          f"a mapped column")
    # MICRO-PYA10 · the sub-units of a row, and the entities the way back
    # could not tell apart
    from . import sub_units as _sub_units
    _sub_units.check(mapping, columns, errors, warnings, fmt)
    for col, twin in entities_alike(mapping).items():
        warnings.append(f"column {col!r}: {twin!r} makes an entity of the same class linked "
                        f"in the same way: the way back could not tell which of the two "
                        f"columns a name is of, and writes neither")
    # MICRO-PYA2 · a table that is not the units': its reader and its keys
    from ..importer import table_records as _table_records
    _table_records.check(mapping, columns, errors, warnings, fmt)
    if _table_records.is_records(mapping):
        errors += [f"column {n!r}: when_unit_type is of a table of units; the rows of this "
                   f"one are records (table_settings.reader)"
                   for n, c in columns.items()
                   if isinstance(c, dict) and _row_rules.WHEN_UNIT_TYPE in c]
    keys = [name for name, c in columns.items() if isinstance(c, dict) and c.get("is_key")]
    if len(keys) > 1:
        errors.append(f"more than one is_key column ({', '.join(sorted(keys))}): a record "
                      f"has one key")
    _check_value_relations(mapping, columns, index, errors, warnings)
    for i, relation in enumerate(mapping.get("relations") or []):
        if not isinstance(relation, dict):
            errors.append(f"relations[{i}] is not an object")
            continue
        for side in ("source_column", "target_column"):
            col = relation.get(side)
            if not col:
                errors.append(f"relations[{i}]: {side} is missing")
            elif col not in columns:
                errors.append(f"relations[{i}]: {side} {col!r} is not a mapped "
                              f"column")
        if not relation.get("edge_type") and not relation.get("cidoc"):
            errors.append(f"relations[{i}]: neither edge_type nor cidoc given")
            continue
        # …and the DATAMODEL decides whether that edge may run between those two
        # types. This is the check that makes CIDOC-first safe: resolving a
        # property to an edge type says nothing about whether the edge is legal
        # here, and a mapping that produced an edge the graph refuses would fail
        # at import time — long after the person who authored it left the screen.
        src = columns.get(relation.get("source_column")) or {}
        tgt = columns.get(relation.get("target_column")) or {}
        edge_type = relation.get("edge_type")
        if not edge_type and relation.get("cidoc"):
            resolved = index["properties"].get(str(relation["cidoc"])) or []
            edge_type = resolved[0]["edge_type"] if resolved else None
            if not edge_type:
                warnings.append(f"relations[{i}]: no EM edge implements "
                                f"{relation['cidoc']!r}")
        src_type = _resolved_type(src, index)
        tgt_type = _resolved_type(tgt, index)
        # …and the thing that surprises an author: outside a known set of
        # stratigraphic edges, `base_importer` ALSO turns a relation's target
        # column into a PropertyNode — so the same fact arrives twice, once as an
        # edge and once as "copre: 2". Declaring `is_relation: true` stops that
        # (honoured by the XML importer); saying so here is what makes it
        # findable, because the duplicate is not visibly wrong in the output.
        tgt_column = columns.get(relation.get("target_column")) or {}
        skipped = _importer_skips_property()
        if (edge_type and edge_type not in skipped
                and not tgt_column.get("property_name")
                and not tgt_column.get("is_relation")
                and not tgt_column.get("is_id")):
            warnings.append(
                f"relations[{i}]: column {relation.get('target_column')!r} will "
                f"ALSO become a property (the importer only skips "
                f"{len(skipped)} stratigraphic edges by default) — add "
                f"\"is_relation\": true to that column to keep it edge-only")
        if edge_type and src_type and tgt_type:
            legal = {e["edge_type"] for e in allowed_edges(src_type, tgt_type)}
            if edge_type not in legal:
                errors.append(
                    f"relations[{i}]: the datamodel does not allow "
                    f"{edge_type!r} from {src_type} to {tgt_type} "
                    f"(allowed: {', '.join(sorted(legal)) or 'none'})")
    return {"ok": not errors, "errors": errors, "warnings": warnings}


# ── MICRO-PT72 · grammar 1.4 ─────────────────────────────────────────────────

def key_matches(a: Any, b: Any) -> bool:
    """Two keys name the same record: equal, or one ENDS the other at a ``/``
    (``Organization/2`` and ``http://echoes/Organization/2``). Case and the
    spaces around are not part of a key; an empty key matches nothing."""
    x, y = str(a or "").strip(), str(b or "").strip()
    if not x or not y:
        return False
    if x == y:
        return True
    return x.endswith("/" + y) or y.endswith("/" + x)


def reference_key(value: Any, scope: Optional[str]) -> str:
    """The key a reference names: ``<scope>/<value>``, or the value alone."""
    v = str(value or "").strip()
    if not v:
        return ""
    s = str(scope or "").strip().strip("/")
    return f"{s}/{v}" if s else v


def resolve_class_term(term: Any) -> Optional[Dict[str, Any]]:
    """What a class written in a mapping makes: ``{em_type, strat, cidoc,
    via?}`` — a stratigraphic code (US, UL…), an EM class name, or a CIDOC class
    resolved to the EM type that implements it (else a CIDOC entity of that
    class, ``em_type`` None). None when it is none of these."""
    t = str(term or "").strip()
    if not t:
        return None
    from ..utils.utils import STRATIGRAPHIC_CLASS_MAP
    if t in STRATIGRAPHIC_CLASS_MAP:
        return {"em_type": t, "strat": True, "cidoc": None}
    from ..nodes.base_node import Node as _Node
    if any(getattr(c, "__name__", None) == t for c in _Node.node_type_map.values()):
        return {"em_type": t, "strat": False, "cidoc": None}
    chosen = default_candidate(_candidates_of(cidoc_index(), t))
    if chosen:
        out = {"em_type": chosen["em_type"], "strat": chosen["em_type"] in STRATIGRAPHIC_CLASS_MAP,
               "cidoc": t}
        if chosen.get("via"):
            out["via"] = dict(chosen["via"])
        return out
    if _is_cidoc_class(t):
        from ..nodes.cidoc_entity_node import canonical_class
        return {"em_type": None, "strat": False, "cidoc": canonical_class(t)}
    return None


def _check_pt72_column(name: str, column: Dict[str, Any], columns: Dict[str, Any],
                       fmt: str, errors: List[str], warnings: List[str]) -> None:
    """The keys of schema 1.4 on one column, checked."""
    if "is_key" in column:
        if not isinstance(column["is_key"], bool):
            errors.append(f"column {name!r}: is_key is true or false")
        elif column["is_key"] and any(column.get(k) for k in (
                "is_id", "is_linked_entity", "is_description", "is_relation", "property_name")):
            errors.append(f"column {name!r}: the key of a record is its stable identifier — "
                          f"it cannot also be the id, a linked entity, the description, a "
                          f"relation or a property (it is written as alternative_label)")
    if "key" in column:
        key = column["key"]
        if not column.get("is_linked_entity"):
            errors.append(f"column {name!r}: key names the record a LINKED ENTITY cites — "
                          f"only a linked entity may declare it (a record's own is is_key)")
        elif not isinstance(key, dict) or not isinstance(key.get("path"), str) \
                or not key.get("path"):
            errors.append(f"column {name!r}: key is {{path, scope?}} — path the source path "
                          f"of the identifier the reference carries")
        else:
            if key.get("scope") is not None and not isinstance(key.get("scope"), str):
                errors.append(f"column {name!r}: key.scope is a string (the kind of record)")
            src = str(column.get("source_path") or name)
            if column.get("repeated") and not str(key["path"]).startswith(src + "/@"):
                errors.append(f"column {name!r}: with repeated, key.path is an attribute of "
                              f"the same element ({src}/@…), read for every sibling")
    if "link_reverse" in column:
        if not isinstance(column["link_reverse"], bool):
            errors.append(f"column {name!r}: link_reverse is true or false")
        elif column["link_reverse"] and not column.get("is_linked_entity"):
            errors.append(f"column {name!r}: link_reverse turns the edge of a linked entity — "
                          f"only a linked entity may declare it")
    if "class_by_value" in column:
        cbv = column["class_by_value"]
        if not column.get("is_id"):
            errors.append(f"column {name!r}: class_by_value chooses the class of the RECORD — "
                          f"only the id column may declare it")
        elif not isinstance(cbv, dict) or not cbv:
            errors.append(f"column {name!r}: class_by_value is {{source value: class}}")
        else:
            for value, term in cbv.items():
                if resolve_class_term(term) is None:
                    errors.append(f"column {name!r}: class_by_value[{value!r}] {term!r} is "
                                  f"neither an EM type nor a class of the CIDOC registry")
    if "measures" in column:
        m = column["measures"]
        from .contract import known_property_names
        known = known_property_names()
        in_cell = column.get("cell_format") == "measures"      # MICRO-PYA2 · positions
        if not isinstance(m, dict) or not all(
                (isinstance(m.get(k), int) if in_cell else
                 isinstance(m.get(k), str) and m.get(k)) for k in ("name", "value")):
            errors.append(f"column {name!r}: measures is {{name, value, unit?, qualia}} — "
                          f"name and value the paths, in the element of one measure")
        else:
            if fmt and fmt != "xml" and not in_cell:
                warnings.append(f"column {name!r}: measures is read in an XML (an element "
                                f"per measure) — in a table use property_name with unit or "
                                f"unit_column")
            qualia = m.get("qualia")
            if not isinstance(qualia, dict) or not qualia:
                errors.append(f"column {name!r}: measures.qualia is {{source name: quale}} — "
                              f"which dimension quale each measure is")
            else:
                for src_name, quale in qualia.items():
                    if str(quale).strip().lower() not in known:
                        errors.append(f"column {name!r}: measures.qualia[{src_name!r}] "
                                      f"{quale!r} is not a quale of em_qualia_types")
            if any(column.get(k) for k in ("is_id", "is_linked_entity", "property_name")):
                errors.append(f"column {name!r}: a column of measures makes properties of "
                              f"its own — it cannot also be the id, a linked entity or one "
                              f"property")
    for key in ("unit", "unit_column"):
        if key in column:
            if not column.get("property_name"):
                errors.append(f"column {name!r}: {key} is the unit of a PROPERTY's value — "
                              f"only a column with property_name may declare it")
            elif not isinstance(column[key], str) or not column[key]:
                errors.append(f"column {name!r}: {key} is a non-empty string")
            elif key == "unit_column" and column[key] not in columns:
                errors.append(f"column {name!r}: unit_column {column[key]!r} is not a mapped "
                              f"column")


def _check_pt75_column(name: str, column: Dict[str, Any], columns: Dict[str, Any],
                       errors: List[str], warnings: List[str]) -> None:
    """The keys of schema 1.5 on one column (MICRO-PT75, E.D. 19 Dec 2026,
    Derynia as ECHOES D7.1 Fig. 11).

    * ``constant``: the VALUE is the mapping's, not the source's — a fact the
      source does not carry and the author states (the E12 «Painting of the
      Icon of Nativity» the figure names). Only on a linked entity; a note
      must say who states it (the desk shows it as any note).
    * ``link_from``: the entity is linked FROM (or, with ``link_reverse``, TO)
      the entity another linked-entity column of the same record made, not the
      record — the E12 has its time-span, place and actor (P4, P7, P14).
    """
    if "constant" in column:
        value = column["constant"]
        if not isinstance(value, str) or not value.strip():
            errors.append(f"column {name!r}: constant is a non-empty string (the value "
                          f"the mapping states)")
        elif not column.get("is_linked_entity") and not column.get("property_element"):
            errors.append(f"column {name!r}: constant states a LINKED ENTITY the source "
                          f"does not carry — only a linked entity (or an element of a "
                          f"count, property_element) may declare it")
        elif column.get("repeated") or column.get("key"):
            errors.append(f"column {name!r}: a constant is one value — it cannot be "
                          f"repeated nor carry a key")
        if not column.get("notes"):
            warnings.append(f"column {name!r}: a constant is a statement of the mapping — "
                            f"a note should say who states it and why")
    if "link_from" in column:
        parent = column["link_from"]
        if not column.get("is_linked_entity"):
            errors.append(f"column {name!r}: link_from links a LINKED ENTITY to another — "
                          f"only a linked entity may declare it")
        elif not isinstance(parent, str) or parent not in columns:
            errors.append(f"column {name!r}: link_from {parent!r} is not a mapped column")
        elif parent == name:
            errors.append(f"column {name!r}: link_from names the column itself")
        elif not (columns.get(parent) or {}).get("is_linked_entity"):
            errors.append(f"column {name!r}: link_from {parent!r} is not a linked entity "
                          f"(the entity this one hangs from)")
        else:
            seen, cur = {name}, parent
            while isinstance(cur, str) and cur in columns:
                if cur in seen:
                    errors.append(f"column {name!r}: link_from makes a cycle through {cur!r}")
                    break
                seen.add(cur)
                cur = (columns.get(cur) or {}).get("link_from")
    if "link_from_act" in column:
        kind = column["link_from_act"]
        if not column.get("is_linked_entity"):
            errors.append(f"column {name!r}: link_from_act links a LINKED ENTITY to an act of "
                          f"the unit — only a linked entity may declare it")
        elif not isinstance(kind, str) or not kind or row_rules_slug(kind) != kind:
            errors.append(f"column {name!r}: link_from_act is the kind of the act the link "
                          f"leaves from, a key of em-documentation-act («excavation», "
                          f"«recording»)")
        elif column.get("link_from"):
            errors.append(f"column {name!r}: link_from and link_from_act both say where the "
                          f"link leaves from — keep one")
    _check_pt77_column(name, column, errors)


def row_rules_slug(text: Any) -> str:
    from .row_rules import slug
    return slug(text)


def _check_pt77_column(name: str, column: Dict[str, Any], errors: List[str]) -> None:
    """The keys of schema 1.6 on one column (MICRO-PT77, E.D. 19 Dec 2026, the
    stratigraphy of the Derynia icon).

    * ``start`` / ``end``: the dates (years) of a PERIOD the mapping states —
      only on a constant linked entity whose class is ``EpochNode``: the
      painting of an icon, its restoration;
    * ``link: false``: the stated entity is made but not linked to the record
      (``value_relations`` link it: an epoch belongs to the strata, not to
      the object) — only on a constant.
    """
    has_dates = "start" in column or "end" in column
    if has_dates:
        start, end = column.get("start"), column.get("end")
        if not (column.get("is_linked_entity") and isinstance(column.get("constant"), str)
                and column.get("node_type") == "EpochNode"):
            errors.append(f"column {name!r}: start/end date a period the mapping states — "
                          f"only a constant linked entity of node_type EpochNode")
        elif not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                     for v in (start, end)):
            errors.append(f"column {name!r}: start and end are both years (numbers)")
        elif start > end:
            errors.append(f"column {name!r}: start {start} is after end {end}")
    if "link" in column:
        if column["link"] is not False:
            errors.append(f"column {name!r}: link is only ever false (made, not linked)")
        elif not isinstance(column.get("constant"), str):
            errors.append(f"column {name!r}: link: false is for an entity the mapping "
                          f"states (constant) — a value of the source is always linked")
        elif column.get("link_from") or column.get("link_cidoc") or column.get("link_edge_type"):
            errors.append(f"column {name!r}: link: false and a link (link_from, link_cidoc, "
                          f"link_edge_type) contradict each other")


def _check_value_relations(mapping: Dict[str, Any], columns: Dict[str, Any],
                           index: Dict[str, Any], errors: List[str],
                           warnings: List[str]) -> None:
    """``value_relations``: edges between records of this kind named by their
    id values."""
    items = mapping.get("value_relations")
    if items is None:
        return
    if not isinstance(items, list):
        errors.append("value_relations is a list of {source, target, edge_type | cidoc}")
        return
    id_col = _id_column(columns)
    cbv = (id_col or {}).get("class_by_value") or {}
    # MICRO-PT77 · a value no record of this kind carries may be an entity the
    # mapping states (a constant of this record or of another of the package)
    stated = dict(mapping.get("stated_entities") or {})
    for value, column in stated_entities(mapping).items():
        stated.setdefault(value, column)

    def type_of(value: str) -> Optional[str]:
        got = resolve_class_term(cbv.get(value)) if value in cbv else None
        if got:
            return got["em_type"] or got["cidoc"]
        if value in stated and value not in cbv:
            return _entity_type(stated[value], index)
        return _entity_type(id_col, index) if id_col else None

    for i, rel in enumerate(items):
        if not isinstance(rel, dict):
            errors.append(f"value_relations[{i}] is not an object")
            continue
        if not rel.get("source") or not rel.get("target"):
            errors.append(f"value_relations[{i}]: source and target are the id VALUES of two "
                          f"records of this kind (or entities the mapping states)")
            continue
        if not rel.get("edge_type") and not rel.get("cidoc"):
            errors.append(f"value_relations[{i}]: neither edge_type nor cidoc given")
            continue
        s, g = type_of(str(rel["source"])), type_of(str(rel["target"]))
        if s and g:
            from ..utils.utils import STRATIGRAPHIC_CLASS_MAP
            s_cls = _class_of_code(s)  # noqa: F841 — STRATIGRAPHIC_CLASS_MAP read inside
            g_cls = _class_of_code(g)
            _edge, as_asked = link_edge(rel.get("cidoc"), rel.get("edge_type"), s_cls, g_cls)
            if not as_asked:
                warnings.append(f"value_relations[{i}] {rel['source']!r}→{rel['target']!r}: "
                                f"{rel.get('edge_type') or rel.get('cidoc')} has no EM edge the "
                                f"datamodel allows from {s_cls} to {g_cls} — it will be "
                                f"linked by generic_connection")


def _class_of_code(em_type: str) -> str:
    """The class name ``allowed_connections`` is written in, for a type code
    (US → StratigraphicUnit); anything else as it is."""
    from ..utils.utils import STRATIGRAPHIC_CLASS_MAP
    if em_type in STRATIGRAPHIC_CLASS_MAP:
        from ..utils.utils import get_stratigraphic_node_class
        return get_stratigraphic_node_class(em_type).__name__
    return em_type


def _importer_skips_property() -> frozenset:
    """The edges whose target column the importer already leaves alone.

    IMPORTED now, not mirrored: it used to be a copy of a literal set that lived
    twice inside `base_importer`, and three copies of one rule are three rules
    waiting to disagree. Lazy because `authoring` must stay importable without
    the importer's dependencies.
    """
    try:
        from ..importer.base_importer import STRATIGRAPHIC_EDGE_TYPES
        return frozenset(STRATIGRAPHIC_EDGE_TYPES)
    except Exception:                              # noqa: BLE001
        return frozenset()


def _resolved_type(column: Dict[str, Any], index: Dict[str, Any]
                   ) -> Optional[str]:
    """The EM node type a column will produce — stated, or resolved from CIDOC."""
    if column.get("node_type"):
        return str(column["node_type"])
    cidoc = str(column.get("cidoc") or "").strip()
    candidates = index["classes"].get(cidoc) or []
    return candidates[0]["em_type"] if candidates else None


# ── the CIDOC inverse index ──────────────────────────────────────────────────

def _node_entries(section: Dict[str, Any], path: Tuple[str, ...] = ()
                  ) -> List[Tuple[Tuple[str, ...], str, Dict[str, Any]]]:
    """Every entry in a datamodel section that declares a class, subtypes
    included. Recursive because the stratigraphic types live one level down."""
    out: List[Tuple[Tuple[str, ...], str, Dict[str, Any]]] = []
    for key, value in (section or {}).items():
        if key.startswith("_") or not isinstance(value, dict):
            continue
        if "class" in value or "mapping" in value:
            out.append((path, key, value))
        subtypes = value.get("subtypes")
        if isinstance(subtypes, dict):
            out.extend(_node_entries(subtypes, path + (key,)))
    return out


@lru_cache(maxsize=1)
def _registry() -> Dict[str, Any]:
    """class name → `{parent, node_type}`, from the generated registry (the file
    `sync_node_datamodel --check` keeps honest)."""
    try:
        return _load("node_registry.generated.json").get("node_types") or {}
    except Exception:                              # noqa: BLE001 — a missing registry
        return {}


def _em_type_for(section: str, key: str, entry: Dict[str, Any]) -> str:
    """The string a MAPPING can carry for this datamodel entry.

    And it is not one thing, because the existing schema is not one thing: the
    importers read `"node_type": "US"` (a stratigraphic ABBREVIATION, resolved by
    `get_stratigraphic_node_class`) and `"node_type": "PropertyNode"` (a CLASS
    name, resolved through `Node.node_type_map`).

    So the rule follows the resolver, not the datamodel's convenience: the
    abbreviation ONLY for stratigraphic types (the one family whose abbreviations
    a resolver understands), the class name everywhere else. Measured before it
    was written this way — preferring the abbreviation everywhere resolved
    `E31 Document` to **DOC**, which `base_importer` cannot turn into a class, so
    the mapping would have produced an untyped node and looked like the author's
    mistake.
    """
    if section == "stratigraphic_nodes" and entry.get("abbreviation"):
        return str(entry["abbreviation"])
    return str(entry.get("class") or key)


@lru_cache(maxsize=1)
def cidoc_index() -> Dict[str, Any]:
    """The inverse of the datamodels' `mapping.cidoc` fields.

    Returns::

        {"classes":    {cidoc_class    → [ {em_type, class, cidoc, extension,
                                            section, label} … ]},
         "properties": {cidoc_property → [ {edge_type, cidoc, extension, label} … ]},
         "classes_without_em":    [ … ],      # declared, never silently dropped
         "properties_without_em": [ … ]}

    Many-to-one on purpose (see the module docstring): one CIDOC class can be the
    reading of several EM types, and the candidates keep the datamodel's order so
    the first is the one the datamodel presents first — a stable answer rather
    than a set's whim.
    """
    node_dm = _load(_NODE_DATAMODEL)
    conn_dm = _load(_CONNECTIONS_DATAMODEL)
    classes: Dict[str, List[Dict[str, Any]]] = {}
    by_type: List[Tuple[str, str, Tuple[str, ...], Dict[str, Any], str, Dict[str, str]]] = []
    for section in _NODE_SECTIONS:
        for path, key, entry in _node_entries(node_dm.get(section) or {}):
            mapping = entry.get("mapping") or {}
            # MICRO-PT54 · the classes a type's DECLARED VALUE gives (the scale
            # of a work: E22 a building, E27 a region or a territory), offered
            # after every class claimed by a type, the value said
            from ..utils.utils import class_by_value_specs
            for field, values in class_by_value_specs(entry).items():
                for value, m in values.items():
                    by_type.append((section, key, path, entry, str(m["cidoc"]).strip(), {field: value}))
            cidoc = str(mapping.get("cidoc") or "").strip()
            if not cidoc:
                continue
            declared = str(mapping.get("cidoc_extension")
                           or mapping.get("extension_name") or "")
            classes.setdefault(cidoc, []).append({
                "em_type": _em_type_for(section, key, entry),
                "class": str(entry.get("class") or key),
                "cidoc": cidoc,
                "extension": declared or _extension_of(cidoc),
                # …and WHICH of the two answered. The edges declare their
                # extension; the node entries (today) do not, so theirs is read
                # off the identifier — `A8` is CRMarchaeo, `crmdig:D12` is
                # CRMdig, `E31` is the CRM trunk. Saying which is which is what
                # makes it a stopgap instead of a fact: the day a node entry
                # declares `cidoc_extension`, that wins and this stops being used.
                "extension_inferred": not declared,
                "section": section,
                "path": "/".join(path + (key,)),
                "label": str(entry.get("label") or entry.get("class") or key),
            })
    for section, key, path, entry, cidoc, via in by_type:
        em_type = _em_type_for(section, key, entry)
        have = classes.setdefault(cidoc, [])
        if any(c["em_type"] == em_type for c in have):
            continue                     # the first declared value says it (territory before region, PT65)
        have.append({
            "em_type": em_type, "class": str(entry.get("class") or key), "cidoc": cidoc,
            "extension": _extension_of(cidoc), "extension_inferred": True, "section": section,
            "path": "/".join(path + (key,)),
            "label": str(entry.get("label") or entry.get("class") or key),
            # the value the node gets so that it IS this class (data.<field>)
            "via": dict(via),
        })
    # MICRO-PT54 · a candidate that is a NARROWER thing than the class is never
    # its default: E39 Actor is not an AI author
    for cands in classes.values():
        for c in cands:
            if c["class"] in NOT_A_DEFAULT:
                c["not_default"] = True
    properties: Dict[str, List[Dict[str, Any]]] = {}
    for name, entry in (conn_dm.get("edge_types") or {}).items():
        mapping = entry.get("mapping") or {}
        cidoc = str(mapping.get("cidoc") or "").strip()
        if not cidoc:
            continue
        properties.setdefault(cidoc, []).append({
            "edge_type": name,
            "cidoc": cidoc,
            "extension": str(mapping.get("cidoc_extension") or "CIDOC-CRM"),
            "label": str(entry.get("label") or name),
        })
    return {
        "classes": classes,
        "properties": properties,
        # An edge whose `mapping.cidoc` is empty is NOT unmapped: it is mapped
        # through an extension property (`extension_mapping`, e.g. CRMarchaeo's
        # AP11_has_physical_relation with a type tag). Saying "no CIDOC" about it
        # would be wrong, so it is reported as its own list.
        "properties_via_extension": sorted(
            name for name, entry in (conn_dm.get("edge_types") or {}).items()
            if not str((entry.get("mapping") or {}).get("cidoc") or "").strip()),
        "classes_without_em": [],
        "properties_without_em": [],
        # a class written in two ways, the old spelling → the one the datamodel uses
        "spelling_transitions": spelling_transitions(),
    }


#: MICRO-PT54 (E.D. 12 Dec 2026) · the EM types that implement a CIDOC class
#: but are a NARROWER thing than it, so a field mapped to that class must not
#: become one by default: they stay among the candidates, never first. A field
#: mapped to «E39 Actor» names a person, an institution, a company — not an AI.
#: MICRO-PT73 (E.D. 18–19 Dec 2026): AuthorAINode left the list with E39 — an
#: AI author is a prov:SoftwareAgent and no longer claims E39 Actor, so a field
#: mapped to «E39 Actor» is a CIDOC entity with no EM candidate, and a field
#: mapped to «prov:SoftwareAgent» is an AI author (no CIDOC entity can carry a
#: class outside the registry: kept narrow, it fell to E1 CRM Entity).
NOT_A_DEFAULT: Dict[str, str] = {
    # MICRO-PT65 (E.D. 13 Dec 2026, on PT55): a field mapped to «E74 Group» names
    # a school, a bishopric, an institution — a heritage community is one kind
    "CommunityNode": "a heritage community (HDT-O HP12) is one narrow kind of E74 Group",
}


def spelling_transitions() -> Dict[str, Dict[str, str]]:
    """``{old spelling: {"now": class as the datamodel writes it,
    "default_was": the EM type it resolved to}}`` — node datamodel
    ``cidoc_spelling_transitions`` (1.6.74: «D1 Digital Object» →
    ``crmdig:D1_Digital_Object``, RepresentationModelNode). A mapping written
    with the old spelling resolves as it did."""
    out: Dict[str, Dict[str, str]] = {}
    for old, spec in (_load(_NODE_DATAMODEL).get("cidoc_spelling_transitions") or {}).items():
        if not str(old).startswith("_") and isinstance(spec, dict) and spec.get("now"):
            out[str(old)] = {"now": str(spec["now"]), "default_was": str(spec.get("default_was") or "")}
    return out


def default_candidate(candidates: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The candidate a class resolves to by default: the first that is not a
    narrower thing than the class (:data:`NOT_A_DEFAULT`); None when every one
    is — the class is then mapped CIDOC-direct."""
    return next((c for c in candidates if not c.get("not_default")), None)


def _class_of(index: Dict[str, Any], cidoc: str) -> str:
    """A class as the index keys it: an old spelling read as the new one; and
    (MICRO-PT65) any spelling the CIDOC registry accepts — ``crm:E74_Group``
    finds what the datamodel writes «E74 Group» — read as the datamodel's."""
    now = ((index.get("spelling_transitions") or {}).get(cidoc) or {}).get("now") or cidoc
    if now in index["classes"]:
        return now
    from .. import cidoc_registry
    compact = cidoc_registry.resolve(now)
    if compact:
        for written in index["classes"]:
            if cidoc_registry.resolve(written) == compact:
                return written
    return now


def _candidates_of(index: Dict[str, Any], cidoc: str) -> List[Dict[str, Any]]:
    """The candidates of a class as a mapping names it: an old spelling's
    former default first (MICRO-PT54: «D1 Digital Object» still gives a
    representation model)."""
    cands = list(index["classes"].get(_class_of(index, cidoc)) or [])
    was = ((index.get("spelling_transitions") or {}).get(cidoc) or {}).get("default_was")
    if was:
        cands.sort(key=lambda c: c["em_type"] != was)
    return cands


#: identifier prefix → the ontology that defines it. The CIDOC family's own
#: naming convention, not a copy of anything in the datamodel: `A` is CRMarchaeo,
#: `S` CRMsci, `D` CRMdig, `E`/`P` the CRM trunk. Used ONLY where the datamodel
#: has not declared an extension (see `extension_inferred`).
_EXTENSION_BY_PREFIX = {
    "A": "CRMarchaeo", "S": "CRMsci", "D": "CRMdig", "SP": "CRMgeo",
    "I": "CRMinf", "J": "CRMinf", "E": "CIDOC-CRM", "P": "CIDOC-CRM",
}

#: …and the qualified forms, which say it outright.
_EXTENSION_BY_QUALIFIER = {
    "crmdig": "CRMdig", "crmarchaeo": "CRMarchaeo", "crmsci": "CRMsci",
    "crmgeo": "CRMgeo", "crminf": "CRMinf", "prov": "PROV-O",
    "hdto": "HDT-O", "hdt-o": "HDT-O", "em": "CRMs3D", "crm": "CIDOC-CRM",
}


def _extension_of(cidoc: str) -> str:
    """Which ontology a CIDOC identifier belongs to, when nobody declared it."""
    text = str(cidoc).strip()
    if ":" in text:
        return _EXTENSION_BY_QUALIFIER.get(text.split(":", 1)[0].lower(),
                                           "CIDOC-CRM")
    head = text.split()[0] if text else ""
    # letters first, then the number: `SP5` is CRMgeo, `S4` CRMsci, `A8`
    # CRMarchaeo — so the key is the leading LETTERS, not a fixed width.
    letters = ""
    for char in head:
        if char.isalpha():
            letters += char
        else:
            break
    return _EXTENSION_BY_PREFIX.get(letters.upper()) \
        or _EXTENSION_BY_PREFIX.get(letters[:1].upper()) or "CIDOC-CRM"


@lru_cache(maxsize=1)
def ontologies() -> Dict[str, Dict[str, Any]]:
    """The ontologies this datamodel speaks, with their VERSIONS.

    `referenced_ontology_versions` is where the node datamodel already declares
    them — the same block EMStudio's "Reference ontologies" panel prints. Read,
    never restated: while E.D. refines the CIDOC / HDT-O mapping the versions
    move, and a picker with its own copy would keep showing last month's.
    """
    node_dm = _load(_NODE_DATAMODEL)
    block = node_dm.get("referenced_ontology_versions") or {}
    return {name: dict(info) for name, info in block.items()
            if not name.startswith("_") and isinstance(info, dict)}


def target_groups(*, include_direct: bool = True) -> List[Dict[str, Any]]:
    """The target catalog, GROUPED BY ONTOLOGY — what a picker draws.

    The grouping key is the datamodel's own `cidoc_extension`
    (CIDOC-CRM · CRMarchaeo · CRMdig · PROV-O · HDT-O …), so this is a curated
    subset of CIDOC — exactly what the datamodel declares and not one class more.
    There is no OWL parsing here and no dependency on a checkout of the
    ontologies: the datamodel is the source, and when it grows a class the picker
    grows a row.

    Each group carries its ontology's version when the datamodel states one, so a
    person picking `A2 Stratigraphic Volume Unit` can see it is CRMarchaeo 2.1.1
    they are committing to.
    """
    versions = ontologies()
    groups: Dict[str, Dict[str, Any]] = {}
    for entry in target_catalog(include_direct=include_direct):
        name = str(entry.get("extension") or "CIDOC-CRM")
        group = groups.setdefault(name, {
            "ontology": name,
            "version": str((versions.get(name) or {}).get("version") or ""),
            "source": str((versions.get(name) or {}).get("source") or ""),
            "targets": [],
        })
        group["targets"].append(entry)
    # CIDOC-CRM first (it is the trunk), then the extensions alphabetically —
    # a stable order, because a picker whose groups move is a picker you re-read
    ordered = sorted(groups.values(), key=lambda g: (g["ontology"] != "CIDOC-CRM",
                                                     g["ontology"]))
    for group in ordered:
        group["count"] = len(group["targets"])
    return ordered


def edge_groups(source_type: Optional[str] = None,
                target_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """The same grouping for the EDGES — the CIDOC property beside each EM edge,
    under the ontology that defines it.

    Since the reverses joined `allowed_edges`, each group carries TWO counts:
    `count` (what is in the list) and `canonical_count` (the edges the datamodel
    declares, reverses excluded). The second is the one a drift guard watches —
    a reverse is not a new property, it is the same property read backwards, so
    counting it would make the datamodel look like it grew when only the reading
    did.
    """
    versions = ontologies()
    groups: Dict[str, Dict[str, Any]] = {}
    for edge in allowed_edges(source_type, target_type):
        name = str(edge.get("cidoc_extension") or "") or "unmapped"
        group = groups.setdefault(name, {
            "ontology": name,
            "version": str((versions.get(name) or {}).get("version") or ""),
            "edges": [],
        })
        group["edges"].append(edge)
    ordered = sorted(groups.values(), key=lambda g: (g["ontology"] != "CIDOC-CRM",
                                                     g["ontology"] == "unmapped",
                                                     g["ontology"]))
    for group in ordered:
        group["count"] = len(group["edges"])
        group["canonical_count"] = sum(1 for e in group["edges"]
                                       if e.get("is_canonical"))
    return ordered


def target_catalog(*, include_direct: bool = True) -> List[Dict[str, Any]]:
    """The classes a field may be mapped TO, as a picker wants them.

    One entry per CIDOC class, with the EM types that implement it (the first is
    the default) — or `cidoc_direct: true` when none does. Sorted by the CIDOC
    identifier, because a person looking for `E31` should find it where E-numbers
    live and not wherever the datamodel happened to declare it.
    """
    index = cidoc_index()
    out: List[Dict[str, Any]] = []
    for cidoc, candidates in index["classes"].items():
        chosen = default_candidate(candidates)
        # the default first; a narrower type (AuthorAINode for E39) after it,
        # still offered, never chosen by itself (MICRO-PT54)
        ordered = ([chosen] if chosen else []) + [c for c in candidates if c is not chosen]
        entry = {
            "cidoc": cidoc,
            "em_type": chosen["em_type"] if chosen else None,
            "em_candidates": [c["em_type"] for c in ordered],
            "extension": candidates[0]["extension"],
            "label": chosen["label"] if chosen else cidoc,
            "cidoc_direct": chosen is None,
        }
        if chosen and chosen.get("via"):
            entry["via"] = dict(chosen["via"])   # E22 → a work whose scale is building
        out.append(entry)
    if include_direct:
        for cidoc in index["classes_without_em"]:
            out.append({"cidoc": cidoc, "em_type": None, "em_candidates": [],
                        "extension": "CIDOC-CRM", "label": cidoc,
                        "cidoc_direct": True})
    return sorted(out, key=lambda e: _cidoc_sort_key(e["cidoc"]))


def _cidoc_sort_key(cidoc: str) -> Tuple[str, int, str]:
    """`E31 Document` sorts under E, at 31 — not as the string "E31" beside
    "E3" and "E310"."""
    text = str(cidoc).strip()
    letter = text[:1].upper() if text else "Z"
    digits = ""
    for char in text[1:]:
        if char.isdigit():
            digits += char
        else:
            break
    return (letter, int(digits) if digits else 0, text)


def allowed_edges(source_type: Optional[str] = None,
                  target_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """The edges the datamodel allows between two node types.

    THE SAME source the canvas's edge picker reads (`allowed_connections`), so a
    relation authored in a mapping cannot be one the graph would refuse. With one
    or both types omitted, every edge whose other side matches is returned — an
    editor filters as the author fills the row in.

    Class names AND stratigraphic abbreviations are accepted, because that is
    what the mapping schema carries: `US` is matched against
    `StratigraphicNode` through the class hierarchy, exactly as the graph's own
    validation resolves it.

    ## The reverses are IN (E.D. 2026-09-19)

    Read through `get_connections_datamodel()` and not out of the raw JSON, so the
    set is the EXPANDED one: every canonical edge plus the reverse the datamodel
    declares for it (`overlies` → `is_overlain_by`), with `allowed_connections`
    inverted. The raw JSON holds canonicals only, so a mapping that declared
    `is_overlain_by` was refused by `validate_mapping` while `Graph.add_edge`
    accepted it without a murmur — the validator was stricter than the graph, which
    is the one direction a validator must never be.

    Two additions to each entry, and nothing removed: `is_canonical` and
    `canonical` (itself, for a canonical or a symmetric one). An editor can show a
    reverse AS a reverse instead of as a thirteenth unrelated edge.

    One honest limit: a reverse carries the CIDOC mapping of its canonical,
    because the datamodel declares the property once, in the canonical direction.
    So `cidoc`/`extension_mapping` on a reverse entry are to be read as "the
    property of the canonical", and the CIDOC→edge index (`cidoc_index`) still
    resolves to canonicals only. Projecting a reverse to RDF means projecting the
    canonical with the ends swapped, which is what canonicalisation on import is
    for.
    """
    dm = _connections_loader()
    src_family = _family_of(source_type)
    tgt_family = _family_of(target_type)
    out: List[Dict[str, Any]] = []
    for name in dm.get_all_edge_names(canonical_only=False):
        entry = dm.get_edge_definition(name) or {}
        allowed = entry.get("allowed_connections") or {}
        sources = [str(s) for s in (allowed.get("source") or [])]
        targets = [str(t) for t in (allowed.get("target") or [])]
        if source_type and not _matches(src_family, sources):
            continue
        if target_type and not _matches(tgt_family, targets):
            continue
        mapping = entry.get("mapping") or {}
        is_canonical = bool(entry.get("is_canonical"))
        out.append({
            "edge_type": name,
            "label": str(entry.get("label") or name),
            "cidoc": str(mapping.get("cidoc") or ""),
            "cidoc_extension": str(mapping.get("cidoc_extension") or ""),
            "extension_mapping": str(mapping.get("extension_mapping") or ""),
            "source": sources,
            "target": targets,
            "is_canonical": is_canonical,
            "is_symmetric": bool(entry.get("is_symmetric")),
            "canonical": name if is_canonical else str(entry.get("canonical_name")
                                                       or name),
        })
    return sorted(out, key=lambda e: e["edge_type"])


def _connections_loader():
    """The connections datamodel THROUGH its loader — canonicals and reverses.

    Lazy, like every other importer-side import in this module: `authoring` must
    stay importable where the graph package's dependencies are not installed, and
    the loader is a singleton, so paying for it once here costs nothing.
    """
    from ..edges.connections_loader import get_connections_datamodel
    return get_connections_datamodel()


def _family_of(node_type: Optional[str]) -> List[str]:
    """A node type plus every ancestor class the datamodel gives it — the names
    `allowed_connections` is written in. `US` becomes
    `[US, StratigraphicUnit, StratigraphicNode, Node]`."""
    if not node_type:
        return []
    registry = _registry()
    names = [str(node_type)]
    # a stratigraphic abbreviation → its class (the registry is keyed by class)
    for cls, info in registry.items():
        if str(info.get("node_type")) == str(node_type):
            names.append(cls)
    current = names[-1]
    seen = set(names)
    while current in registry:
        parent = registry[current].get("parent")
        if not parent or parent in seen:
            break
        names.append(parent)
        seen.add(parent)
        current = parent
    return names


def _matches(family: List[str], allowed: List[str]) -> bool:
    if not allowed:
        return False
    if "Node" in allowed or "*" in allowed:
        return True
    return any(name in allowed for name in family)


# ── what is in this source ───────────────────────────────────────────────────
#
# A person maps what they can SEE. A list of column names is not enough: half the
# columns in an archaeological table are called `d_interpretativa` or `stato_cons`
# and the only way to know what they hold is to look at three values. So every
# field carries samples, and that is the whole reason this function exists rather
# than a `SELECT name FROM pragma_table_info`.

#: extension → format. DATA, and exported, because it is not only this module's
#: business: a file PICKER (a native dialog's filter, a file browser's greying)
#: has to know which files are mappable, and a picker with its own list would be
#: a second answer to "can this be a source?" — the same rule as the node types.
SOURCE_EXTENSIONS = {
    "db": "sqlite", "sqlite": "sqlite", "sqlite3": "sqlite",
    "xlsx": "xlsx", "xlsm": "xlsx",
    "csv": "csv", "tsv": "csv",
    "xml": "xml", "rdf": "xml", "xsd": "xml",
    # NB no extension maps to `fmpxml`: a FileMaker export is a .xml like any
    # other, so the format is DECLARED in the mapping. `sniff_format` reads the
    # root element when the file is at hand.
}


def detect_format(path: str) -> str:
    """The format of a source, from its extension. Honest fallback: `xlsx`, the
    one this library has always assumed."""
    ext = str(path).rsplit(".", 1)[-1].lower() if "." in str(path) else ""
    return SOURCE_EXTENSIONS.get(ext, "xlsx")


def sniff_format(path: str) -> str:
    """The format of a source that EXISTS, reading it when the extension is not
    enough.

    Only `.xml` is ambiguous, and only in one direction: a FileMaker export is
    a perfectly ordinary .xml file whose root says `FMPXMLRESULT`. Everything
    else falls back to `detect_format`, which never opens anything.
    """
    fmt = detect_format(path)
    if fmt == "xml":
        try:
            from ..importer.fmpxml_importer import looks_like_fmpxml
            if looks_like_fmpxml(path):
                return "fmpxml"
        except Exception:
            pass
    return fmt


def source_extensions() -> Dict[str, str]:
    """`{extension: format}` — what a picker may offer, from one place."""
    return dict(SOURCE_EXTENSIONS)


def source_fields(path: str, *, format_type: Optional[str] = None,
                  table: Optional[str] = None, record_path: Optional[str] = None,
                  samples: int = SAMPLE_COUNT, header_row: int = 1) -> Dict[str, Any]:
    """The fields of a source, with example values.

    ``header_row`` (1-based) is the row of a SHEET that holds the column names;
    the other formats do not read it.

    Returns ``{format, source, table?, tables?, record_path?, record_paths?,
    fields: [{name, source_path?, samples: [...], filled: n}]}``.

    `filled` is how many of the sampled records actually had a value — a column
    that is empty in every row it was asked about is a column an author should
    think twice about mapping, and saying "0 of 3" is more useful than an empty
    sample list.
    """
    fmt = (format_type or detect_format(path)).lower()
    if fmt == "sqlite":
        return _fields_sqlite(path, table, samples)
    if fmt == "csv":
        return _fields_csv(path, samples)
    if fmt == "fmpxml":
        return _fields_fmpxml(path, samples)
    if fmt == "xml":
        return _fields_xml(path, record_path, samples)
    return _fields_xlsx(path, table, samples, header_row)


def _field(name: str, values: List[Any], *, source_path: Optional[str] = None
           ) -> Dict[str, Any]:
    clean = ["" if v is None else str(v) for v in values]
    out: Dict[str, Any] = {
        "name": name,
        "samples": [v for v in clean][:SAMPLE_COUNT],
        "filled": sum(1 for v in clean if v.strip()),
        "seen": len(clean),
    }
    if source_path:
        out["source_path"] = source_path
    return out


def _fields_fmpxml(path: str, samples: int) -> Dict[str, Any]:
    """The fields a FileMaker export declares, with examples from its rows.

    `declared` is what the file says it holds; `read` is what was there. They
    differ only on a truncated file, and saying both is cheaper than finding out
    later."""
    from ..importer.fmpxml_importer import (field_names, declared_row_count,
                                            FMPXMLImporter)
    names = field_names(path)
    reader = FMPXMLImporter.__new__(FMPXMLImporter)
    reader.filepath = path
    rows = reader.records()
    return {
        "format": "fmpxml",
        "source": path,
        "declared_rows": declared_row_count(path),
        "read_rows": len(rows),
        "fields": [_field(n, [r.get(n) for r in rows[:samples]]) for n in names],
    }


def _fields_sqlite(path: str, table: Optional[str], samples: int) -> Dict[str, Any]:
    import sqlite3

    with sqlite3.connect(f"file:{os.path.abspath(path)}?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        chosen = table or (tables[0] if tables else None)
        fields: List[Dict[str, Any]] = []
        if chosen:
            # the table name cannot be a bound parameter, so it is quoted — and
            # it comes from sqlite_master, not from a caller's string
            rows = [dict(r) for r in conn.execute(
                f'SELECT * FROM "{chosen}" LIMIT ?', (samples,))]
            columns = [d[0] for d in conn.execute(
                f'SELECT * FROM "{chosen}" LIMIT 0').description]
            for column in columns:
                fields.append(_field(column, [r.get(column) for r in rows]))
    return {"format": "sqlite", "source": path, "table": chosen,
            "tables": tables, "fields": fields}


def _fields_csv(path: str, samples: int) -> Dict[str, Any]:
    import csv

    with open(path, newline="", encoding="utf-8-sig") as handle:
        sniffed = handle.read(4096)
        handle.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sniffed, delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel                    # a one-column file is still a file
        reader = csv.DictReader(handle, dialect=dialect)
        rows = []
        for row in reader:
            rows.append(row)
            if len(rows) >= samples:
                break
        columns = list(reader.fieldnames or [])
    return {"format": "csv", "source": path,
            "delimiter": getattr(dialect, "delimiter", ","),
            "fields": [_field(c, [r.get(c) for r in rows]) for c in columns]}


def _fields_xlsx(path: str, sheet: Optional[str], samples: int,
                 header_row: int = 1) -> Dict[str, Any]:
    import pandas as pd                            # lazy: the xlsx extra

    book = pd.ExcelFile(path)
    sheets = list(book.sheet_names)
    chosen = sheet if sheet in sheets else (sheets[0] if sheets else None)
    fields: List[Dict[str, Any]] = []
    if chosen is not None:
        frame = book.parse(chosen, header=header_row - 1, nrows=samples)
        for column in frame.columns:
            values = list(frame[column].values)
            if header_row > 1:
                # under a title: an unnamed column with nothing in it is the
                # width of the title row, not a field; an empty cell is empty
                values = [None if pd.isna(v) else v for v in values]
                if str(column).startswith("Unnamed:") and not any(v is not None for v in values):
                    continue
            fields.append(_field(str(column), values))
    return {"format": "xlsx", "source": path, "table": chosen,
            "tables": sheets, "fields": fields}


def _fields_xml(path: str, record_path: Optional[str], samples: int
                ) -> Dict[str, Any]:
    """XML fields are PATHS, and the path that matters first is the record's.

    Which element is one record is not something a reader can know: `/site/us` and
    `/site/finds/find` are both plausible and only a person can say. So this
    reports the repeated elements it found — the candidates, most frequent first,
    then (MICRO-PT53) the elements that appear once and can hold fields,
    shallowest first — and, once one is chosen, the fields RELATIVE to it (child elements and
    `@attributes`), which is what `source_path` means in a mapping.
    """
    import xml.etree.ElementTree as ET

    tree = ET.parse(path)
    root = tree.getroot()
    counts: Dict[str, int] = {}
    # MICRO-PT53 · which paths can HOLD a record (an element with children or
    # attributes), and in which order they first appear in the document
    shaped: Dict[str, int] = {}

    def walk(element, path: str) -> None:
        for child in element:
            tag = _local(child.tag)
            here = f"{path}/{tag}"
            counts[here] = counts.get(here, 0) + 1
            if len(child) or child.attrib:
                shaped.setdefault(here, len(shaped))
            walk(child, here)

    root_path = "/" + _local(root.tag)
    counts[root_path] = 1
    walk(root, root_path)
    # a RECORD is an element that repeats: one <site> is a container, twenty <us>
    # are the rows. Sorted by count so the answer is the same on every run.
    #
    # MICRO-PT53 (measured on the STARC XML of the Cyprus Institute): a DOCUMENT
    # has no repeated rows — its first-level children are five different
    # entities (Collection, Object, Digital_resource_provenance, …) — and the
    # only element that repeated was a leaf deep inside FTIR, a "record" with
    # zero fields, offered as the only choice. So: a leaf with no attributes is
    # never a candidate (it cannot hold a field), and after the repeated
    # elements come the containers that appear ONCE, shallowest first and in
    # document order — the entities a person picks one at a time. A table-shaped
    # XML keeps its repeated element first and therefore as the default.
    repeated = sorted(((p, n) for p, n in counts.items()
                       if n > 1 and p in shaped),
                      key=lambda pn: (-pn[1], pn[0]))
    single = sorted(((p, n) for p, n in counts.items()
                     if n == 1 and p in shaped),
                    key=lambda pn: (pn[0].count("/"), shaped[pn[0]]))
    candidates = repeated + single
    chosen = record_path or (candidates[0][0] if candidates else root_path)
    records = _xml_records(root, root_path, chosen)
    fields: Dict[str, List[Any]] = {}
    for record in records[:max(samples, 1)]:
        for name, value in _xml_leaves(record).items():
            fields.setdefault(name, []).append(value)
    return {
        "format": "xml", "source": path,
        "record_path": chosen,
        "record_paths": [{"path": p, "count": n} for p, n in candidates],
        "records": len(records),
        "fields": [_field(name, values, source_path=name)
                   for name, values in sorted(fields.items())],
    }


def _local(tag: str) -> str:
    """`{http://ns}us` → `us`. Namespaces are a fact about the file, not about the
    field somebody is mapping, and carrying them into every path would make the
    editor unusable on any real XML."""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _xml_records(root, root_path: str, record_path: str) -> List[Any]:
    """Every element at `record_path` (an absolute `/a/b/c` path)."""
    parts = [p for p in str(record_path).split("/") if p]
    if not parts:
        return [root]
    if parts[0] != _local(root.tag):
        return []
    if len(parts) == 1:
        return [root]
    out = [root]
    for step in parts[1:]:
        nxt: List[Any] = []
        for element in out:
            nxt.extend(child for child in element if _local(child.tag) == step)
        out = nxt
    return out


def _xml_records_at(root, record_path: str) -> List[Tuple[Any, Tuple[int, ...]]]:
    """Every element at `record_path`, each with its POSITION: the indices of
    the children from the root down to it (MICRO-PT55). Two parses of one file
    give the same positions, so a package can say which record sits under, or
    beside, which."""
    parts = [p for p in str(record_path).split("/") if p]
    if not parts:
        return [(root, ())]
    if parts[0] != _local(root.tag):
        return []
    out: List[Tuple[Any, Tuple[int, ...]]] = [(root, ())]
    for step in parts[1:]:
        nxt: List[Tuple[Any, Tuple[int, ...]]] = []
        for element, position in out:
            for i, child in enumerate(element):
                if _local(child.tag) == step:
                    nxt.append((child, position + (i,)))
        out = nxt
    return out


def _xml_leaves(record, prefix: str = "") -> Dict[str, str]:
    """One record flattened to `{relative_path: value}`.

    Attributes become `@name`, nested elements `child/grandchild` — the same
    shape a mapping's `source_path` uses, so what the editor shows is what the
    importer will read. Repeated siblings keep the FIRST value and are not
    silently joined: a mapping that needs the others needs a decision, and
    inventing a separator here would hide it.
    """
    out: Dict[str, str] = {}
    for name, value in (record.attrib or {}).items():
        out[f"{prefix}@{_local(name)}"] = value
    text = (record.text or "").strip()
    if text and prefix:
        out[prefix.rstrip("/")] = text
    for child in record:
        tag = _local(child.tag)
        here = f"{prefix}{tag}"
        child_text = (child.text or "").strip()
        if child_text and here not in out:
            out[here] = child_text
        for name, value in (child.attrib or {}).items():
            out.setdefault(f"{here}/@{_local(name)}", value)
        for key, value in _xml_leaves(child, f"{here}/").items():
            out.setdefault(key, value)
    return out


def _xml_elements(record, path: str) -> List[Any]:
    """Every element at a relative element ``path`` under one record."""
    level = [record]
    for step in [s for s in str(path).split("/") if s]:
        level = [child for element in level for child in element if _local(child.tag) == step]
    return level


def _xml_all_pairs(record, path: str, attr: str) -> List[Tuple[str, str]]:
    """MICRO-PT72 · ``[(text, attribute)]`` of every element at ``path`` with a
    text, in document order — the values of a repeated linked entity and the key
    each sibling carries (``sps_id``), aligned as :func:`_xml_all_values`
    returns the values."""
    out: List[Tuple[str, str]] = []
    for element in _xml_elements(record, path):
        text = str(element.text or "").strip()
        if not text:
            continue
        value = next((v for k, v in (element.attrib or {}).items() if _local(k) == attr), "")
        out.append((text, str(value or "").strip()))
    return out


def _xml_measures(record, path: str, spec: Dict[str, Any]) -> List[Dict[str, str]]:
    """MICRO-PT72 · ``[{name, value, unit}]`` — one per element at ``path``
    (the element of ONE measure), its name, value and unit read at the
    relative paths ``spec`` names. A measure without a name or a value is not
    one."""
    out: List[Dict[str, str]] = []
    for element in _xml_elements(record, path):
        leaves = _xml_leaves(element)
        name = str(leaves.get(str(spec.get("name") or ""), "") or "").strip()
        value = str(leaves.get(str(spec.get("value") or ""), "") or "").strip()
        unit = str(leaves.get(str(spec.get("unit") or ""), "") or "").strip() if spec.get("unit") else ""
        if name and value:
            out.append({"name": name, "value": value, "unit": unit})
    return out


#: MICRO-PT67 · how the XML reader hands a linked entity the values of its
#: REPEATED siblings (``repeated: true``) in one cell: a character no partner
#: writes (U+241E, SYMBOL FOR RECORD SEPARATOR), split again by the importer.
REPEAT_JOIN = "␞"


def _xml_all_values(record, path: str) -> List[str]:
    """Every value at a relative `path` under one record, in document order:
    every element matching each step (not only the first), its text — or the
    attribute when the last step is ``@name``. Empty values are dropped. What a
    column declaring ``repeated: true`` reads (MICRO-PT67): in Derynia six
    ``PaintingSurface/Materials`` of one decoration are six materials, and
    :func:`_xml_leaves` keeps only the first."""
    steps = [s for s in str(path).split("/") if s]
    attr = steps.pop()[1:] if steps and steps[-1].startswith("@") else None
    level = [record]
    for step in steps:
        level = [child for element in level for child in element if _local(child.tag) == step]
    out: List[str] = []
    for element in level:
        if attr is not None:
            value = next((v for k, v in (element.attrib or {}).items() if _local(k) == attr), "")
        else:
            value = element.text or ""
        value = str(value).strip()
        if value:
            out.append(value)
    return out


# ── MICRO-PT55 · the linked entity and the package of records ────────────────
#
# Method decided for the XMLs of the partners (brain, progetti/echoes/
# mapping-xml-partner): one `record_path` per kind of entity, the repeated
# children become nodes and not columns. Measured on the STARC XML of the Cyprus
# Institute (MICRO-PT53): five entities in one document were five mapping files
# and five applies, the second of which, on the same graph, created nothing; and
# half of the fields of a record were entities of their own (a place, a period,
# a material, an actor) that could only become a property.

#: How a record of a package is linked to another. Data, so an unknown one is a
#: sentence and not a silent no-op.
LINK_KINDS = ("tree", "key")


def is_package(mapping: Dict[str, Any]) -> bool:
    """A mapping with several records (`records`), rather than one
    `column_mappings`."""
    return isinstance(mapping, dict) and isinstance(mapping.get("records"), list) \
        and bool(mapping.get("records"))


def record_mapping(package: Dict[str, Any], record: Dict[str, Any]) -> Dict[str, Any]:
    """One record of a package as an ordinary one-record mapping: the package's
    source settings with the record's own `record_path`. What every reader of a
    one-record mapping (validation, normalisation, the importer) already reads."""
    settings = dict(source_settings(package))
    settings.update(record.get("source_settings") or {})
    if record.get("record_path"):
        settings["record_path"] = record["record_path"]
    out: Dict[str, Any] = {
        "name": f"{package.get('name') or 'package'}:{record.get('key') or '?'}",
        "version": package.get("version") or "1.0",
        "source_settings": settings,
        "column_mappings": record.get("column_mappings") or {},
    }
    if record.get("relations"):
        out["relations"] = record["relations"]
    if record.get("value_relations"):
        out["value_relations"] = record["value_relations"]       # MICRO-PT72
    stated = stated_entities(package)
    if stated:
        # MICRO-PT77 · the entities the package STATES (constants), in any of
        # its records: a value relation may reach them (the support of an icon
        # is stated by the object record, related to the strata of decoration)
        out["stated_entities"] = stated
    return out


def stated_entities(mapping: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """``{value: column}`` — every linked entity a mapping (or every record of a
    package) STATES with ``constant`` (MICRO-PT77): what ``value_relations``
    may name besides the records of its own kind."""
    columns_sets = [r.get("column_mappings") or {} for r in (mapping.get("records") or [])
                    if isinstance(r, dict)] if is_package(mapping) \
        else [mapping.get("column_mappings") or {}]
    out: Dict[str, Dict[str, Any]] = {}
    for columns in columns_sets:
        for column in columns.values():
            if isinstance(column, dict) and column.get("is_linked_entity") \
                    and isinstance(column.get("constant"), str) and column["constant"].strip():
                out.setdefault(column["constant"].strip(), column)
    return out


def package_records(package: Dict[str, Any]) -> List[Dict[str, Any]]:
    """`[{key, label, record_path, mapping}]` — every record of a package, with
    its one-record mapping."""
    out = []
    for record in package.get("records") or []:
        if isinstance(record, dict):
            out.append({"key": str(record.get("key") or ""),
                        "label": str(record.get("label") or record.get("key") or ""),
                        "record_path": str(record.get("record_path") or ""),
                        "mapping": record_mapping(package, record)})
    return out


def _entity_type(column: Dict[str, Any], index: Dict[str, Any]) -> str:
    """The type the datamodel's `allowed_connections` reads for what a column
    makes: stated, or the DEFAULT candidate of its class, else the generic node."""
    if column.get("is_linked_entity") and _is_catalogue_period(column, index):
        return "crm:E4_Period"
    if column.get("node_type"):
        return str(column["node_type"])
    cidoc = str(column.get("cidoc") or "").strip()
    chosen = default_candidate(_candidates_of(index, cidoc)) \
        if cidoc and not column.get("cidoc_direct") else None
    if chosen:
        return chosen["em_type"]
    # MICRO-PT65 · no EM type: a CIDOC entity, whose type is its class
    from ..nodes.cidoc_entity_node import DEFAULT_CLASS, canonical_class
    return canonical_class(cidoc) or DEFAULT_CLASS


def _id_column(columns: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return next((c for c in columns.values() if isinstance(c, dict) and c.get("is_id")), None)


def link_edge(cidoc: Optional[str], edge_type: Optional[str], source_type: str,
              target_type: str) -> Tuple[str, bool]:
    """The edge a link (a linked entity, a link between records) becomes:
    `(edge_type, as_asked)`. The edge named, or the first EM edge of the CIDOC
    property named, WHEN the datamodel allows it between the two types; else
    `generic_connection` and `as_asked` False — the half-measure said, never
    silent (PT53, gap 15).

    MICRO-PT65 · between the two, the CIDOC property itself — a CIDOC relation —
    when the registry's domain and range allow it for the two ends (a type may
    be a CIDOC class, ``crm:E74_Group``: the type of a CIDOC entity)."""
    from ..nodes.cidoc_entity_node import is_cidoc_class_type
    em_source = "CidocEntityNode" if is_cidoc_class_type(source_type) else source_type
    em_target = "CidocEntityNode" if is_cidoc_class_type(target_type) else target_type
    legal = {e["edge_type"] for e in allowed_edges(em_source, em_target)}
    wanted = edge_type
    if not wanted and cidoc:
        props = cidoc_index()["properties"].get(str(cidoc).strip()) or []
        wanted = next((p["edge_type"] for p in props if p["edge_type"] in legal),
                      props[0]["edge_type"] if props else None)
    if wanted and wanted in legal:
        return wanted, True
    if cidoc:
        from ..cidoc_entities import canonical_property, relation_allowed
        prop = canonical_property(cidoc)
        if prop and relation_allowed(source_type, target_type, prop):
            return prop, True
    return "generic_connection", False


def _link_type(node: Any) -> str:
    from ..nodes.cidoc_entity_node import CidocEntityNode
    return node.node_type if isinstance(node, CidocEntityNode) else type(node).__name__


def _is_cidoc_class(term: str) -> bool:
    from ..nodes.cidoc_entity_node import canonical_class
    return canonical_class(term) is not None


def _cidoc_entity_phrase(term: str) -> str:
    """«a CIDOC entity crm:E74_Group (family actor)» — what a class without an
    EM type becomes in the graph (MICRO-PT65)."""
    from .. import cidoc_registry
    from ..nodes.cidoc_entity_node import canonical_class
    compact = canonical_class(term) or term
    return (f"a CIDOC entity {compact} (family {cidoc_registry.family_of(compact) or 'entity'}), "
            f"one node per name and class")


def _relation_why(cidoc: Optional[str], source_type: str, target_type: str) -> str:
    if not cidoc:
        return "no CIDOC property named"
    from ..cidoc_entities import relation_verdict
    return relation_verdict(source_type, target_type, cidoc)[1]


def _check_linked_entity(name: str, column: Dict[str, Any], columns: Dict[str, Any],
                         index: Dict[str, Any], errors: List[str],
                         warnings: List[str]) -> None:
    """The fifth role, checked: what it makes and how it is linked."""
    if column.get("is_id") or column.get("is_description") or column.get("is_relation") \
            or column.get("property_name"):
        errors.append(f"column {name!r}: a linked entity is a node of its own — it cannot "
                      f"also be the id, the description, a relation or a property")
        return
    sep = column.get("separator")
    if sep is not None and (not isinstance(sep, str) or not sep):
        errors.append(f"column {name!r}: separator must be a non-empty string")
    if not column.get("cidoc") and not column.get("node_type"):
        # MICRO «cidoc senza tipo EM» · refused, no more an E1 that says nothing
        errors.append(f"column {name!r}: a linked entity with no class — name its "
                      f"class with cidoc (a class of the CIDOC registry) or node_type; "
                      f"no node is made without its class")
        return
    id_col = _id_column(columns)
    if id_col is None:
        return
    record_type = _entity_type(id_col, index)
    # MICRO-PT75 · with link_from the entity hangs from the parent entity, not
    # from the record: judge the edge from the parent's class
    parent = columns.get(column.get("link_from")) if isinstance(column.get("link_from"), str) else None
    if isinstance(parent, dict) and parent.get("is_linked_entity"):
        record_type = _entity_type(parent, index)
    # MICRO-PYA12 · with link_from_act the link leaves from the unit's act
    if column.get("link_from_act"):
        record_type = "ActivityNodeGroup"
    entity_type = _entity_type(column, index)
    said = column.get("link_edge_type") or column.get("link_cidoc")
    if column.get("link_reverse"):                 # MICRO-PT72 · entity → record
        record_type, entity_type = entity_type, record_type
    edge, as_asked = link_edge(column.get("link_cidoc"), column.get("link_edge_type"),
                               record_type, entity_type)
    if column.get("link") is False:                # MICRO-PT77 · made, not linked
        return
    if not said:
        warnings.append(f"column {name!r}: a linked entity with no property — it will be "
                        f"linked by generic_connection")
    elif not as_asked:
        warnings.append(f"column {name!r}: {said} has no EM edge the datamodel allows "
                        f"from {record_type} to {entity_type}, and no CIDOC relation "
                        f"({_relation_why(column.get('link_cidoc'), record_type, entity_type)}) "
                        f"— it will be linked by generic_connection")


def validate_package(package: Dict[str, Any]) -> Dict[str, Any]:
    """`{ok, errors, warnings}` for a package: every record as a one-record
    mapping (its messages prefixed with its key), then the links."""
    errors: List[str] = []
    warnings: List[str] = []
    fmt = format_of(package)
    if fmt != "xml":
        errors.append(f"a package of records reads an XML (source_settings.format_type "
                      f"'xml'), not {fmt!r}: its records are elements of one tree")
    keys: List[str] = []
    types: Dict[str, str] = {}
    index = cidoc_index()
    for i, record in enumerate(package.get("records") or []):
        if not isinstance(record, dict):
            errors.append(f"records[{i}] is not an object")
            continue
        key = str(record.get("key") or "").strip()
        if not key:
            errors.append(f"records[{i}]: key is missing — a link names a record by its key")
            key = f"#{i}"
        elif key in keys:
            errors.append(f"records[{i}]: key {key!r} is used twice")
        keys.append(key)
        if not record.get("record_path"):
            errors.append(f"records[{key}]: record_path is missing")
        verdict = validate_mapping(record_mapping(package, record))
        errors.extend(f"records[{key}]: {e}" for e in verdict["errors"])
        warnings.extend(f"records[{key}]: {w}" for w in verdict["warnings"])
        id_col = _id_column(record.get("column_mappings") or {})
        if id_col is not None:
            types[key] = _entity_type(id_col, index)
    for i, link in enumerate(package.get("record_links") or []):
        if not isinstance(link, dict):
            errors.append(f"record_links[{i}] is not an object")
            continue
        src, tgt = str(link.get("source") or ""), str(link.get("target") or "")
        for side, key in (("source", src), ("target", tgt)):
            if key not in keys:
                errors.append(f"record_links[{i}]: {side} {key!r} is not a record of "
                              f"this package")
        if src and src == tgt:
            errors.append(f"record_links[{i}]: a record kind linked to itself — use the "
                          f"record's own relations")
        by = str(link.get("by") or "tree")
        if by not in LINK_KINDS:
            errors.append(f"record_links[{i}]: by {by!r} is not one of {list(LINK_KINDS)}")
        if by == "key" and not (link.get("source_field") and link.get("target_field")):
            errors.append(f"record_links[{i}]: a link by key needs source_field and "
                          f"target_field (paths in the two records)")
        said = link.get("edge_type") or link.get("cidoc")
        if src in types and tgt in types:
            _edge, as_asked = link_edge(link.get("cidoc"), link.get("edge_type"),
                                        types[src], types[tgt])
            if not said:
                warnings.append(f"record_links[{i}] {src}→{tgt}: no property — linked by "
                                f"generic_connection")
            elif not as_asked:
                warnings.append(f"record_links[{i}] {src}→{tgt}: {said} has no EM edge the "
                                f"datamodel allows from {types[src]} to {types[tgt]}, and "
                                f"no CIDOC relation ("
                                f"{_relation_why(link.get('cidoc'), types[src], types[tgt])}) — "
                                f"linked by generic_connection")
    return {"ok": not errors, "errors": errors, "warnings": warnings}


class _PackageRun:
    """What `apply_mapping` reads off an importer, for a whole package."""

    def __init__(self) -> None:
        self.rows_read = 0
        self.warnings: List[str] = []
        self.unmatched: List[str] = []
        self.source_lang_written = 0
        self.header_choice = None
        self.records: Dict[str, Any] = {}
        self.links_added = 0


def _record_value(importer: Any, i: int, path: str) -> str:
    """The value at `path` in the i-th record an importer read, stripped.

    A key may live in the record's CONTAINER rather than in the record — in
    STARC the id of the object a digital resource is about is
    `Digital_resource/ID`, beside `PDF_3D` and not inside it — so a path may
    climb: each leading `../` is one element up (MICRO-PT55; a link path only,
    the fields of a record stay inside it)."""
    steps = 0
    while path.startswith("../"):
        steps += 1
        path = path[3:]
    if not steps:
        return str(importer.record_values[i].get(path, "") or "").strip()
    position = importer.record_positions[i]
    if steps > len(position):
        return ""
    element = importer.xml_root
    for k in position[:len(position) - steps]:
        element = element[k]
    return str(_xml_leaves(element).get(path, "") or "").strip()


def _said_by_validation(warning: str, said: List[str]) -> bool:
    """A link that fell to generic_connection is said once: by the
    validation, when it predicted it (the importer says it again, for whoever
    calls it without validating)."""
    import re
    if "generic_connection" not in warning:
        return False
    m = re.search(r"linked entity '([^']+)'", warning)
    if m:
        return any(f"column '{m.group(1)}'" in w and "generic_connection" in w for w in said)
    m = re.search(r"link (\S+)→(\S+):", warning)
    if m:
        return any(f"{m.group(1)}→{m.group(2)}" in w and "generic_connection" in w for w in said)
    return False


def _run_package(package: Dict[str, Any], source: str, target: Any,
                 enrich_only: bool) -> _PackageRun:
    """Every record of a (normalised) package on ONE graph, then the links."""
    from ..importer.xml_importer import XMLImporter
    run = _PackageRun()
    for record in package.get("records") or []:
        key = str(record.get("key") or "")
        one = record_mapping(package, record)
        importer = XMLImporter(source, mapping=one, existing_graph=target,
                               enrich_only=enrich_only)
        # MICRO-PT72 · each record kind of a package has its class: a node of
        # another class with the same name is not one of its records
        importer.match_by_class = True
        importer.parse()
        run.records[key] = importer
        run.rows_read += importer.rows_read
        run.warnings.extend(f"{key}: {w}" for w in importer.warnings)
        run.unmatched.extend(str(u) for u in importer.unmatched)
        run.source_lang_written += int(getattr(importer, "source_lang_written", 0) or 0)
    said: set = set()
    for link in package.get("record_links") or []:
        src = run.records.get(str(link.get("source") or ""))
        tgt = run.records.get(str(link.get("target") or ""))
        if src is None or tgt is None:
            continue
        by = str(link.get("by") or "tree")
        targets = [(j, n) for j, n in enumerate(tgt.record_nodes) if n is not None]
        for i, node in enumerate(src.record_nodes):
            if node is None:
                continue
            if by == "key":
                value = _record_value(src, i, str(link.get("source_field") or ""))
                if not value:
                    continue
                field = str(link.get("target_field") or "")
                matched = [n for j, n in targets if _record_value(tgt, j, field) == value]
            else:
                pos = src.record_positions[i]
                best, matched = -1, []
                for j, n in targets:
                    other = tgt.record_positions[j]
                    common = 0
                    for a, b in zip(pos, other):
                        if a != b:
                            break
                        common += 1
                    if common > best:
                        best, matched = common, [n]
                    elif common == best:
                        matched.append(n)
            for other in matched:
                if other is node:
                    continue
                # class names: what allowed_connections is written in — and, for
                # a CIDOC entity, its class (MICRO-PT65)
                s_type, t_type = _link_type(node), _link_type(other)
                edge_type, as_asked = link_edge(link.get("cidoc"), link.get("edge_type"),
                                                s_type, t_type)
                if not as_asked:
                    note = (f"link {link.get('source')}→{link.get('target')}: "
                            f"{link.get('edge_type') or link.get('cidoc') or 'no property'} "
                            f"has no EM edge the datamodel allows from {s_type} to {t_type}, "
                            f"and no CIDOC relation "
                            f"({_relation_why(link.get('cidoc'), s_type, t_type)}) "
                            f"— linked by generic_connection")
                    if note not in said:
                        said.add(note)
                        run.warnings.append(note)
                edge_id = f"{node.node_id}__{edge_type}__{other.node_id}"
                if not target.find_edge_by_id(edge_id):
                    target.add_edge(edge_id, node.node_id, other.node_id, edge_type)
                    run.links_added += 1
    return run


# ── applying: a proposal, or a fact ──────────────────────────────────────────
#
# Two modes, and they are not two implementations. The mapping runs the same way
# in both; what differs is one marker.
#
#   volatile → the nodes are IN the graph (visible on a canvas, listed in a
#              table) and OUT of the saved document until somebody bakes them.
#              The marker is `data.aux_volatile` — THE SAME KEY the connector
#              seam and EMStudio already use (`contract/connector.VOLATILE_KEY`,
#              `frontend/src/volatile.ts`), so an existing bake promotes them and
#              nothing needed a second concept.
#   bake     → written straight in, like any import.
#
# Reusing the key rather than inventing a "mapping_volatile" is the whole point:
# a mapped auxiliary and an ingest proposal are the same STATE, and two markers
# would need two bakes.

#: format → the importer that reads it. Data, so an unsupported format is a
#: sentence naming what IS supported instead of an AttributeError.
_IMPORTERS = {
    "xml": ("..importer.xml_importer", "XMLImporter"),
    "csv": ("..importer.csv_importer", "CSVImporter"),
    "xlsx": ("..importer.mapped_xlsx_importer", "MappedXLSXImporter"),
    "sqlite": ("..importer.pyarchinit_importer", "PyArchInitImporter"),
    "fmpxml": ("..importer.fmpxml_importer", "FMPXMLImporter"),
}

#: The importers that take a mapping DICT (`mapping=`) rather than a registered
#: name. They are the ones written for the editor, where the mapping is what is
#: on screen and has not been filed yet.
_INLINE_IMPORTERS = ("xml", "csv", "fmpxml")


#: the subsystems a column may be `handled_by` (an `is_relation` column the
#: column importer does not read): name → the formats it serves
_RELATION_HANDLERS = {"s3dgraphy.rapporti": ("sqlite",)}


def _seed_mapping_name(fmt: str) -> Optional[str]:
    """MICRO-PT83 · a registered mapping of *fmt* to build a table importer on
    when the mapping comes as a dict (its own mapping is then set on the
    instance, `importer.mapping`): the importer only needs a name to start."""
    try:
        from ..api import registered_mappings
        for row in registered_mappings():
            if row.get("format") == fmt and row.get("name"):
                return str(row["name"])
    except Exception:                              # noqa: BLE001 — no registry, no seed
        return None
    return None


def _handled_relations(normalized: Dict[str, Any], fmt: str, source: str,
                       importer: Any, target: Any,
                       sito: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Run the subsystem a relation column is `handled_by`, after the rows.

    MICRO-PT77 (E.D., 19 Dec 2026): pyArchInit's `rapporti` is named in the
    mapping as ``handled_by: s3dgraphy.rapporti`` — read and written by the
    rapporti subsystem of the sync, not by the column importer. «Applica» now
    calls it as the sync does (:func:`s3dgraphy.sync.graph_projector.
    rapporti_into`), so a graph born from the mapper has its Matrix: canonical
    edges, one per relation. ``None`` when no column of the mapping is handled
    by a subsystem this format has."""
    for col, cfg in (normalized.get("column_mappings") or {}).items():
        if not isinstance(cfg, dict) or not cfg.get("is_relation"):
            continue
        handler = cfg.get("handled_by")
        if fmt not in _RELATION_HANDLERS.get(handler, ()):
            continue
        row_index = getattr(importer, "row_index", None)
        if row_index is None:
            continue
        from ..sync.graph_projector import rapporti_into
        # the importer's own URL (sqlite:///<abspath> or postgresql://…)
        db = getattr(importer, "_connection_url", None) or source
        out = rapporti_into(target, db, row_index, sito=sito)
        out["handled_by"] = handler
        out["column"] = col
        return out
    return None


def apply_mapping(mapping: Dict[str, Any], source: str, *,
                  graph: Any = None, mode: str = "volatile",
                  mapping_name: Optional[str] = None,
                  injector: Optional[str] = None,
                  enrich_only: bool = False,
                  header_row: Optional[int] = None,
                  source_lang: Optional[str] = None,
                  options: Optional[Dict[str, Any]] = None,
                  _site: Optional[str] = None) -> Dict[str, Any]:
    """Run a mapping over a source. `mode` is ``"volatile"`` or ``"bake"``.

    MICRO-PT79 · **one graph per site** (E.D., 19 Dec 2026): a pyArchInit
    database with more than one ``sito``, applied as a NEW graph, is imported
    one site at a time, as the sync does (:meth:`GraphProjector.populate_graph`:
    importer filtered on ``sito``; MICRO-PT81: graph id = the slug of the site,
    :func:`s3dgraphy.hdto.site_graph_id`, the site the graph's name), and the graphs are
    gathered in one container: the answer's ``container`` (a
    :class:`~s3dgraphy.container.Container`), ``graph`` its first graph,
    ``sites`` one line per site. Units of two sites with the same name are two
    units, never one. ``_site`` is that per-site pass (private).

    MICRO-PT16 · a mapping of SPOT HEIGHTS (``kind: "spot_heights"``) is run
    by :func:`s3dgraphy.importer.spot_heights.run`; ``options`` carries what
    the person said at import: ``epochs`` ({category: epoch id or name, None
    to take it away}), ``crs``, ``positions`` ({record id: [x, y]}),
    ``stratigraphy``, ``lang``, ``base_dir``. The answer has the usual keys
    plus ``report`` (the import's report) and ``report_text``.

    `header_row` (1-based) and `source_lang` (BCP 47) override the mapping's
    ``source_settings.header_row`` / ``source_settings.source_lang``. The header
    row is read by the sheet importer (proposed when nobody says, see
    importer/sheet_header.py) and reported as ``header``; the source's language
    is written as ``data.lang`` on the nodes THIS call created, whatever the
    format, when it differs from the study's (language.declare_source_language),
    and ``source_lang_written`` counts them.

    Returns ``{ok, mode, format, rows, nodes_added, edges_added, volatile,
    injector, warnings, errors}`` — counts of what THIS call added, not of what
    the graph now holds, because "did my mapping do anything?" is the question an
    editor's Apply button has to answer.

    The graph is optional: without one a fresh graph is made and returned in
    `graph`, which is what a preview wants.

    `enrich_only` is the other half of "where to write vs whether to create": by
    default a table importer handed a graph is told to CREATE what it does not
    find (see the comment below — the opposite made every row vanish). With
    `enrich_only=True` its own enrich mode is left alone, so rows that match no
    existing node are skipped instead of created: the pure "add paradata to a
    graph that already has the units" case, which was unreachable until now.

    …and skipped is not the same as lost. The report carries `unmatched` (the key
    values that found no node, in reading order, each once) and
    `unmatched_count`. Without them the mode is DANGEROUS in the other direction:
    measured, a host graph of 620 nodes enriched from a csv holding one typo
    (`su = 99999`) gained a 621st unit and said nothing. Creating it was the old
    bug; hiding the skip would be the new one, and a list is what tells a typo in
    the key column from a unit still to be drawn.
    """
    if mode not in ("volatile", "bake"):
        raise ValueError(f"mode must be 'volatile' or 'bake', got {mode!r}")
    verdict = validate_mapping(mapping)
    if not verdict["ok"]:
        return {"ok": False, "mode": mode, "errors": verdict["errors"],
                "warnings": verdict["warnings"], "rows": 0,
                "nodes_added": 0, "edges_added": 0,
                "unmatched": [], "unmatched_count": 0}
    from ..importer import spot_heights as _spot
    if _spot.is_spot_mapping(mapping):
        return _apply_spot(mapping, source, graph=graph, mode=mode, mapping_name=mapping_name,
                           injector=injector, header_row=header_row, options=options or {},
                           warnings=list(verdict["warnings"]))
    normalized = normalize_mapping(mapping)
    if header_row is not None:
        normalized["source_settings"]["header_row"] = header_row
    if source_lang:
        normalized["source_settings"]["source_lang"] = source_lang
    fmt = format_of(normalized)
    if fmt not in _IMPORTERS:
        return {"ok": False, "mode": mode, "rows": 0, "nodes_added": 0,
                "edges_added": 0, "unmatched": [], "unmatched_count": 0,
                "warnings": verdict["warnings"],
                "errors": [f"no importer for format {fmt!r} "
                           f"(have: {', '.join(sorted(_IMPORTERS))})"]}

    from ..graph import Graph
    from ..importer.table_records import site_column

    # MICRO-PYA2 · the rows of ONE site into a graph that is there (the other
    # tables of a site, after its units)
    if fmt == "sqlite" and _site is None and (options or {}).get("site"):
        _site = str(options["site"])
    if (fmt == "sqlite" and graph is None and _site is None and not enrich_only
            and not is_package(normalized)):
        sites = _pyarchinit_sites(normalized, source, mapping_name)
        if len(sites) > 1:
            return _apply_per_site(sites, mapping, source, mode=mode,
                                   mapping_name=mapping_name, injector=injector,
                                   header_row=header_row, source_lang=source_lang,
                                   options=options, warnings=list(verdict["warnings"]))

    target = (graph if graph is not None
              else _site_graph(_site) if _site is not None
              else Graph(graph_id="mapping_preview"))
    before_nodes = {n.node_id for n in target.nodes}
    before_edges = {e.edge_id for e in target.edges}

    module_name, class_name = _IMPORTERS[fmt]
    import importlib

    module = importlib.import_module(module_name, package=__package__)
    importer_class = getattr(module, class_name)
    warnings: List[str] = list(verdict["warnings"])
    try:
        if is_package(normalized):
            # MICRO-PT55 · every record, then the links: one import
            importer = _run_package(normalized, source, target, enrich_only)
        elif fmt in _INLINE_IMPORTERS:
            importer = importer_class(source, mapping=normalized,
                                      existing_graph=target,
                                      enrich_only=enrich_only)
        else:
            # the table importers load their mapping BY NAME from the registry;
            # an inline mapping is set on the instance after construction, which
            # is the seam they already have (`self.mapping`)
            # MICRO-PT83 · a mapping FILE (the import window, the editor's
            # preview): the importer is built on a registered mapping of the same
            # format and the file's mapping set on it, as for a named one
            # (sqlite only: the pyArchInit importer, the one the import window
            # and the automatic sync share; a sheet still asks for its name)
            if fmt == "sqlite":
                mapping_name = mapping_name or _seed_mapping_name(fmt)
            if not mapping_name:
                return {"ok": False, "mode": mode, "rows": 0, "nodes_added": 0,
                        "edges_added": 0, "unmatched": [], "unmatched_count": 0,
                        "warnings": warnings,
                        "errors": [f"a {fmt} source needs mapping_name (the "
                                   f"table importers load their mapping from the "
                                   f"registry) — save the mapping first, then apply"]}
            importer = importer_class(source, mapping_name,
                                      existing_graph=target,
                                      **({"filters": {site_column(normalized): _site}}
                                         if _site is not None and site_column(normalized)
                                         in normalized["column_mappings"] else {}))
            importer.mapping = normalized
            # WHERE to write vs whether to CREATE — the same two things the XML
            # and csv importers keep apart, and the table importers do not:
            # passing them a graph sets their "enrich only" mode, so every row
            # was skipped as "not found in existing graph" and the apply reported
            # ok with an EMPTY graph. Measured by the csv↔xlsx parity test, which
            # is exactly the failure a parity test exists to catch.
            importer._use_existing_graph = bool(enrich_only)
        # MICRO-PT94 · grammar 1.9: the values given at import (the site's
        # code) for the compositions — the label, a composed arrival
        site_code = site_code_for(options, _site)
        if site_code and not isinstance(importer, _PackageRun):
            importer.compose_params = {"site_code": site_code}
        if not isinstance(importer, _PackageRun):
            importer.parse()
        relations = _handled_relations(normalized, fmt, source, importer, target,
                                       sito=_site)
        warnings.extend(w for w in (getattr(importer, "warnings", []) or [])
                        if not _said_by_validation(w, warnings))
        if relations:
            warnings.extend(w for w in relations.get("warnings") or []
                            if w not in warnings)
    except Exception as exc:                       # noqa: BLE001 — surfaced, not raised
        return {"ok": False, "mode": mode, "rows": 0, "nodes_added": 0,
                "edges_added": 0, "unmatched": [], "unmatched_count": 0,
                "warnings": warnings,
                "errors": [f"{type(exc).__name__}: {exc}"]}
    unmatched = [str(k) for k in (getattr(importer, "unmatched", []) or [])]
    # MICRO-PT94 · the labels more than one row produced: said, never renumbered
    label_duplicates = (importer.label_duplicates()
                        if callable(getattr(importer, "label_duplicates", None)) else [])
    if label_duplicates:
        warnings.append(duplicates_line(label_duplicates))

    # MICRO-PT78 · rule (a) of «one person, one node» at import: a person this
    # import made with the ORCID of an author of the graph becomes that author
    # (the pyArchInit importer already did it for its own rows)
    from ..person_identity import merge_on_import
    fused = merge_on_import(target, [n.node_id for n in target.nodes
                                     if n.node_id not in before_nodes])
    persons_merged = list(getattr(importer, "persons_merged", []) or []) + fused["merged"]
    # MICRO-PT82 · the genre of the sheet (stratigraphic_kind coating / masonry)
    # proposes the nature of the layer where the source says none — editable,
    # never over a nature the source says (qualia 1.6.32, proposed_from)
    from ..layer_nature import propose_from_kind
    nature_proposed = list(getattr(importer, "layer_nature_proposed", []) or []) + \
        propose_from_kind(target, [n.node_id for n in target.nodes
                                   if n.node_id not in before_nodes])
    warnings.extend(w for w in fused["ambiguous_lines"] if w not in warnings)
    # MICRO-PT78 · a NEW graph is named after its source (the site, the title
    # of the record, the table), never «mapping_preview»: the id stays, the
    # name is what a person reads, and can change
    graph_name = None
    if graph is None:
        graph_name = source_graph_name(normalized, fmt, source, importer)
        if graph_name:
            target.name = graph_name
    if site_code:
        # MICRO-PT94 · the site's code, where the graph keeps its study's code
        _write_site_code(target, site_code, warnings)

    added_nodes = [n for n in target.nodes if n.node_id not in before_nodes]
    lang_of_source = normalized["source_settings"].get("source_lang")
    # dev27, rule A1: the nodes this import made are born in the source's
    # language, else the study's — always written, also when equal to the study
    from ..language import declare_source_language
    try:
        lang_written = declare_source_language(
            target, [n.node_id for n in added_nodes], lang_of_source)
    except ValueError as exc:
        return {"ok": False, "mode": mode, "rows": 0, "nodes_added": 0,
                "edges_added": 0, "unmatched": [], "unmatched_count": 0,
                "warnings": warnings, "errors": [str(exc)]}
    lang_written += int(getattr(importer, "source_lang_written", 0) or 0)
    added_edges = [e for e in target.edges if e.edge_id not in before_edges]
    stamp = injector or f"mapping:{mapping_name or 'inline'}"
    if mode == "volatile":
        from ..contract.connector import VOLATILE_KEY

        for node in added_nodes:
            data = getattr(node, "data", None)
            if not isinstance(data, dict):
                data = {}
                setattr(node, "data", data)
            data[VOLATILE_KEY] = stamp
    return {
        "ok": True, "mode": mode, "format": fmt,
        # ROWS READ, whatever the producer counted them as. The importers
        # written for the editor keep `rows_read`; the table ones keep the rows
        # themselves for their second passes (`_stored_rows`). Reading only the
        # first made an xlsx apply report "0 records" over a graph it had just
        # built out of three — a number that is worse than no number.
        "rows": int(getattr(importer, "rows_read", 0)
                    or len(getattr(importer, "_stored_rows", []) or [])
                    # MICRO-PT79 · the pyArchInit importer counts no rows: the
                    # rapporti pass read the same rows of us_table
                    or (relations or {}).get("rows_read") or 0),
        "nodes_added": len(added_nodes),
        "edges_added": len(added_edges),
        # The rows that matched nothing — empty unless `enrich_only`, where a row
        # is ALLOWED to find nothing. Every importer answers on the same
        # attribute (`BaseImporter.unmatched`), so the key means one thing
        # whatever the source was.
        "unmatched": unmatched,
        "unmatched_count": len(unmatched),
        "volatile": mode == "volatile",
        "injector": stamp if mode == "volatile" else None,
        # the header row a sheet was read from, and why ({header_row, proposal,
        # reason}); None for a source that has no header row
        "header": getattr(importer, "header_choice", None),
        "source_lang_written": lang_written,
        "graph": target,
        # MICRO-PT78 · the name a new graph took from its source (None when
        # the import went into a graph that was given)
        "graph_name": graph_name,
        # MICRO-PT78 · the persons merged into an author by ORCID, one line
        # each in the report: [{entity, entity_name, author, author_name, orcid}]
        "persons_merged": [{k: m.get(k) for k in ("entity", "entity_name", "author",
                                                  "author_name", "orcid")}
                           for m in persons_merged],
        "persons_merged_text": [f"'{m.get('entity_name')}' merged with the author "
                                f"'{m.get('author_name')}' by ORCID {m.get('orcid')}"
                                for m in persons_merged],
        "warnings": warnings,
        "errors": [],
        # MICRO-PT55 · a package: the records each kind gave, the links made
        # MICRO-PT77 · the relations a column `handled_by` a subsystem wrote
        # (pyArchInit `rapporti` → canonical edges): {edges_added, by_type}
        **({"relations": {k: relations[k] for k in
                          ("handled_by", "edges_added", "by_type", "rows_read")}}
           if relations else {}),
        **({"records": {k: len([n for n in imp.record_nodes if n is not None])
                        for k, imp in importer.records.items()},
            "links_added": importer.links_added}
           if isinstance(importer, _PackageRun) else {}),
        # MICRO-PT82 · the natures of the layer the genre of a sheet proposed
        # (a USR coating, a USM construction): [{unit, kind, nature, property}]
        **({"layer_nature_proposed": nature_proposed} if nature_proposed else {}),
        # MICRO-PT94 · the site's code given at import (the label's first
        # part, written as the study's code) and the labels said twice
        "site_code": site_code or None,
        "label_duplicates": label_duplicates,
    }


# ── MICRO-PT94 · the site's code, given once at import ───────────────────────

def site_code_for(options: Optional[Dict[str, Any]], site: Optional[str] = None) -> Optional[str]:
    """The code a person gave for ``site`` at import: ``options["site_codes"]
    [site]``, else ``options["site_code"]``; ``None`` when nobody gave one."""
    options = options or {}
    codes = options.get("site_codes")
    if isinstance(codes, dict) and site is not None:
        code = str(codes.get(site) or "").strip()
        if code:
            return code
    code = str(options.get("site_code") or "").strip()
    return code or None


def site_code_proposal(graph: Any = None) -> Optional[str]:
    """What the import proposes as the site's code: the code the graph
    already keeps (:func:`s3dgraphy.hdto.study_code`), else ``None`` — never
    invented."""
    if graph is None:
        return None
    from ..hdto import study_code
    return study_code(graph) or None


def _write_site_code(graph: Any, code: str, warnings: List[str]) -> None:
    """The site's code written where the graph keeps the code of its study
    (``StudyNode.data.code``): a graph without one gets it confirmed; a graph
    whose code is another is not changed, and it is said."""
    from ..hdto import confirm_study_code, propose_study_code, study_code, is_code_proposed
    have = study_code(graph)
    if have and have != code and not is_code_proposed(graph):
        warnings.append(f"the graph's code is {have!r}: the labels were made with "
                        f"{code!r}, the code of the study is not changed")
        return
    if not have:
        propose_study_code(graph)
    try:
        confirm_study_code(graph, code)
    except ValueError as exc:                       # a confirmed code: not changed
        warnings.append(str(exc))


def duplicates_line(dups: List[Dict[str, Any]]) -> str:
    """One warning line for the labels said twice (MICRO-PT94)."""
    def row(r: Dict[str, Any]) -> str:
        return "/".join(str(r.get(k) or "–") for k in ("area", "settore", "unita_tipo", "us"))
    shown = "; ".join(f"{d['label']} ({', '.join(row(r) for r in d['rows'])})" for d in dups[:10])
    more = f" and {len(dups) - 10} more" if len(dups) > 10 else ""
    return (f"{len(dups)} label(s) produced by more than one row — not renumbered, "
            f"each row keeps its own unit: {shown}{more}")


def _site_graph(site: str):
    """MICRO-PT81 (E.D., 19 Dec 2026) · the graph of one site: its id the slug
    of the site (:func:`s3dgraphy.hdto.site_graph_id`, the sync's too), the
    site its name."""
    from ..graph import Graph
    from ..hdto import site_graph_id
    return Graph(graph_id=site_graph_id(site), name=site)


def _pyarchinit_sites(normalized: Dict[str, Any], source: str,
                      mapping_name: Optional[str]) -> List[str]:
    """The distinct ``sito`` of a pyArchInit source, in the database's order
    (MICRO-PT79). ``[]`` when the mapping has no ``sito`` column or the source
    cannot be read: the import then stays one graph, as before."""
    from ..importer.table_records import site_column
    column = site_column(normalized)
    if column not in (normalized.get("column_mappings") or {}):
        return []
    try:
        from ..importer.pyarchinit_importer import PyArchInitImporter
        probe = PyArchInitImporter(source, mapping_name or "pyarchinit_us_mapping")
        probe.mapping = normalized
        values = probe.get_distinct_values(column)
    except Exception:                              # noqa: BLE001 — one graph, as before
        return []
    out: List[str] = []
    for v in values:
        v = str(v).strip() if v is not None else ""
        if v and v not in out:
            out.append(v)
    return out


def _apply_per_site(sites: List[str], mapping: Dict[str, Any], source: str, *,
                    mode: str, mapping_name: Optional[str], injector: Optional[str],
                    header_row: Optional[int], source_lang: Optional[str],
                    options: Optional[Dict[str, Any]],
                    warnings: List[str]) -> Dict[str, Any]:
    """MICRO-PT79 · one graph per site in one container (see
    :func:`apply_mapping`). Each site is a full apply of its own (the
    rapporti of its rows, the persons merged by ORCID, the volatile stamp, the
    language): the counts of the answer are the sums, ``sites`` the parts."""
    from ..container import Container
    graphs: Dict[str, Any] = {}
    parts: List[Dict[str, Any]] = []
    total = {"rows": 0, "nodes_added": 0, "edges_added": 0, "source_lang_written": 0}
    rel_by_type: Dict[str, int] = {}
    rel = {"handled_by": None, "edges_added": 0, "rows_read": 0}
    merged: List[Dict[str, Any]] = []
    merged_text: List[str] = []
    unmatched: List[str] = []
    natures: List[Dict[str, Any]] = []
    dups: List[Dict[str, Any]] = []
    stamp = None
    for site in sites:
        one = apply_mapping(mapping, source, mode=mode, mapping_name=mapping_name,
                            injector=injector, header_row=header_row,
                            source_lang=source_lang, options=options, _site=site)
        if not one.get("ok"):
            return {**one, "errors": [f"site {site!r}: {e}" for e in one.get("errors") or []]}
        g = one["graph"]
        g.name = site
        if g.graph_id in graphs:
            # two names, one slug («Scavo A», «scavo-a»): the second is told
            # apart by its rank, and said
            base, n = g.graph_id, 2
            while f"{base}_{n}" in graphs:
                n += 1
            g.graph_id = f"{base}_{n}"
            warnings.append(f"{site}: the slug {base!r} is another site's — "
                            f"graph id {g.graph_id!r}")
        graphs[g.graph_id] = g
        for k in total:
            total[k] += int(one.get(k) or 0)
        r = one.get("relations") or {}
        if r:
            rel["handled_by"] = r.get("handled_by")
            rel["edges_added"] += int(r.get("edges_added") or 0)
            rel["rows_read"] += int(r.get("rows_read") or 0)
            for t, n in (r.get("by_type") or {}).items():
                rel_by_type[t] = rel_by_type.get(t, 0) + int(n)
        merged += one.get("persons_merged") or []
        merged_text += one.get("persons_merged_text") or []
        unmatched += one.get("unmatched") or []
        natures += one.get("layer_nature_proposed") or []
        dups += [{**d, "site": site} for d in one.get("label_duplicates") or []]
        stamp = one.get("injector")
        for w in one.get("warnings") or []:
            line = f"{site}: {w}" if w not in warnings else w
            if line not in warnings:
                warnings.append(line)
        parts.append({"site": site, "graph_id": g.graph_id, "rows": one.get("rows", 0),
                      "site_code": one.get("site_code"),
                      "nodes": len(g.nodes), "edges": len(g.edges),
                      "relations_by_type": dict(r.get("by_type") or {})})
    first = next(iter(graphs))
    container = Container(graphs=graphs, active_graph_id=first)
    return {
        "ok": True, "mode": mode, "format": "sqlite",
        **total,
        "unmatched": unmatched, "unmatched_count": len(unmatched),
        "volatile": mode == "volatile",
        "injector": stamp if mode == "volatile" else None,
        "header": None,
        "graph": graphs[first],
        "container": container,
        "graph_name": graphs[first].name,
        "sites": parts,
        "persons_merged": merged,
        "persons_merged_text": merged_text,
        "warnings": warnings,
        "errors": [],
        **({"relations": {**rel, "by_type": rel_by_type}} if rel["handled_by"] else {}),
        **({"layer_nature_proposed": natures} if natures else {}),
        "label_duplicates": dups,
    }


def _first_record_name(importer: Any) -> Optional[str]:
    for node in getattr(importer, "record_nodes", None) or []:
        if node is not None:
            name = node.name
            if isinstance(name, dict):
                name = name.get("default") or next(iter(name.values()), None)
            if name and str(name).strip():
                return str(name).strip()
    return None


def source_graph_name(normalized: Dict[str, Any], fmt: str, source: str,
                      importer: Any = None) -> Optional[str]:
    """The name of a graph born from a source (MICRO-PT78, E.D. 19 Dec 2026),
    in this order:

    1. **pyArchInit** — the site: the ``sito`` filter, else the sites of the
       rows read (several: the first three, comma separated, then «+N»);
    2. **a record source** (a package such as STARC or Derynia, or one XML
       record) — the name of the first record made, the record of the first
       kind of the package that made one (the collection of CS03, the icon of
       Derynia);
    3. otherwise the **table**: ``table_name``, else the sheet named in the
       mapping, else the file name without its extension.

    None when nothing readable is there. Never the graph's id."""
    sites_of = getattr(importer, "_footprint_sites", None)
    if callable(sites_of):
        sites = sorted(s for s in sites_of() if s)
        if sites:
            head = ", ".join(sites[:3])
            return head if len(sites) <= 3 else f"{head} +{len(sites) - 3}"
    records = getattr(importer, "records", None)
    if isinstance(records, dict):
        for imp in records.values():
            name = _first_record_name(imp)
            if name:
                return name
    elif fmt == "xml":
        name = _first_record_name(importer)
        if name:
            return name
    settings = normalized.get("source_settings") or {}
    for key in ("table_name", "sheet_name"):
        value = settings.get(key)
        if isinstance(value, str) and value.strip() and not value.strip().isdigit():
            return value.strip()
    if source and os.path.isfile(str(source)):
        stem = os.path.splitext(os.path.basename(str(source)))[0].strip()
        if stem:
            return stem
    return None


def _apply_spot(mapping: Dict[str, Any], source: str, *, graph: Any, mode: str,
                mapping_name: Optional[str], injector: Optional[str],
                header_row: Optional[int], options: Dict[str, Any],
                warnings: List[str]) -> Dict[str, Any]:
    """`apply_mapping` for a spot-height mapping (MICRO-PT16): the same answer
    (counts of what THIS call added, volatile or baked), plus the report."""
    from ..graph import Graph
    from ..importer import spot_heights as _spot
    m = json.loads(json.dumps(mapping))
    if header_row is not None:
        m.setdefault("source_settings", {})["header_row"] = header_row
    target = graph if graph is not None else Graph(graph_id="mapping_preview")
    before_nodes = {n.node_id for n in target.nodes}
    before_edges = {e.edge_id for e in target.edges}
    try:
        rep = _spot.run(target, m, source, epochs=options.get("epochs"), crs=options.get("crs"),
                        positions=options.get("positions"), stratigraphy=options.get("stratigraphy"),
                        lang=options.get("lang") or "it", base_dir=options.get("base_dir"),
                        mapping_name=mapping_name)
    except Exception as exc:                       # noqa: BLE001 — surfaced, not raised
        return {"ok": False, "mode": mode, "rows": 0, "nodes_added": 0, "edges_added": 0,
                "unmatched": [], "unmatched_count": 0, "warnings": warnings,
                "errors": [f"{type(exc).__name__}: {exc}"]}
    graph_name = None
    if graph is None:
        # MICRO-PT78 · a new graph takes its name from its source
        graph_name = source_graph_name({"source_settings": m.get("source_settings") or {}},
                                       "spot", source)
        if graph_name:
            target.name = graph_name
    added_nodes = [n for n in target.nodes if n.node_id not in before_nodes]
    added_edges = [e for e in target.edges if e.edge_id not in before_edges]
    stamp = injector or f"mapping:{mapping_name or mapping.get('name') or 'inline'}"
    if mode == "volatile":
        from ..contract.connector import VOLATILE_KEY
        for node in added_nodes:
            data = getattr(node, "data", None)
            if not isinstance(data, dict):
                data = {}
                setattr(node, "data", data)
            data[VOLATILE_KEY] = stamp
    return {"ok": True, "mode": mode, "format": _spot.format_of(source, (m.get("source_settings") or {}).get("format_type")),
            "rows": rep["rows"], "nodes_added": len(added_nodes), "edges_added": len(added_edges),
            "unmatched": [], "unmatched_count": 0, "volatile": mode == "volatile",
            "injector": stamp if mode == "volatile" else None, "header": None,
            "source_lang_written": 0, "graph": target, "graph_name": graph_name,
            "persons_merged": [], "persons_merged_text": [],
            "warnings": warnings + [w for w in rep["warnings"] if w not in warnings],
            "errors": [], "report": {k: v for k, v in rep.items() if k != "ids"},
            "report_text": {"it": _spot.report_text(rep, "it"), "en": _spot.report_text(rep, "en")}}


# ─────────────────────────────────────────────────────────────────────────────
# The validation stamp
# ─────────────────────────────────────────────────────────────────────────────
#
# A descriptor outlives the session that wrote it and travels away from this
# repository: the partner mappings live in the project's shared drive, not
# here. So the only place a record of "this was checked, against what, when"
# can survive is inside the file itself.
#
# Two versions, because two different things can go wrong and they need
# different answers. SCHEMA_VERSION is the GRAMMAR — the shape of the
# descriptor. The datamodel versions are the VOCABULARY — whether the node
# classes and edge names it uses still mean what they meant. A descriptor can
# be perfectly well-formed and name an edge that has since been deprecated;
# that is not a parse error and should not be reported as one.
#
# The stamp records, it does not gate. A mapping whose vocabulary has moved on
# still loads, with a warning that says which version it was last checked
# against — because refusing to load a partner's descriptor because our
# datamodel advanced would make every one of our releases their problem.

STAMP_KEY = "_validated_against"


def validation_stamp() -> Dict[str, str]:
    """What this build would stamp a mapping with, right now."""
    from .. import __version__ as _s3d_version
    node_dm = _load(_NODE_DATAMODEL)
    conn_dm = _load(_CONNECTIONS_DATAMODEL)
    return {
        "s3dgraphy": str(_s3d_version),
        "schema_version": SCHEMA_VERSION,
        "node_datamodel": str(node_dm.get("s3Dgraphy_data_model_version", "?")),
        "connections_datamodel": str(
            conn_dm.get("s3Dgraphy_connections_model_version", "?")),
        "on": _date.today().isoformat(),
    }


def stamp_mapping(mapping: Dict[str, Any]) -> Dict[str, Any]:
    """Validate, and on success return a COPY carrying the stamp.

    A failing mapping is returned unchanged and unstamped: the stamp means
    "this passed", and a stamp on a broken descriptor would be worse than no
    stamp at all. Callers read `validate_mapping` for the reason.
    """
    report = validate_mapping(mapping)
    if not report["ok"]:
        return mapping
    stamped = dict(mapping)
    stamped[STAMP_KEY] = validation_stamp()
    return stamped


def check_stamp(mapping: Dict[str, Any]) -> List[str]:
    """Warnings about the stamp: missing, or older than this build.

    Never an error. The list is empty when the mapping was last checked against
    exactly this vocabulary.
    """
    stamp = mapping.get(STAMP_KEY)
    if not isinstance(stamp, dict):
        return ["this mapping carries no validation stamp: there is no record "
                "of which s3Dgraphy it was checked against. Re-validate it to "
                "add one"]
    now = validation_stamp()
    out: List[str] = []
    newer = newer_grammar(mapping)
    was, is_ = str(stamp.get("schema_version")), str(now["schema_version"])
    if was.split(".")[0] != is_.split(".")[0]:
        out.append(
            f"mapping grammar {stamp.get('schema_version')!r} vs "
            f"{now['schema_version']!r}: the SHAPE of the descriptor changed, "
            f"which is the kind of difference that breaks reading it")
    elif newer:
        out.append(newer)
    elif was != is_:
        out.append(
            f"mapping grammar {was!r} vs {is_!r}: additions only (notes, "
            f"excluded columns since 1.1, value_terms since 1.2, voices since "
                f"1.7, also since 1.8, compose since 1.9, the datamodel's "
            f"fields in value_terms since 1.10, the rules of a table and "
            f"source_list.scheme since 1.11, sub_units and when_unit_type "
            f"since 1.12), the descriptor "
            f"reads as before — "
            f"re-validate it to record the grammar it was checked against")
    for field, label in (("node_datamodel", "node"),
                         ("connections_datamodel", "connections")):
        if stamp.get(field) != now[field]:
            out.append(
                f"{label} datamodel {stamp.get(field)!r} at validation, "
                f"{now[field]!r} now: the descriptor still loads, but its node "
                f"classes and edge names were last checked against the older "
                f"one (stamped {stamp.get('on','?')})")
    return out
