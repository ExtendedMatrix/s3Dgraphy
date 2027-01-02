.. _mapping-schema:

Mapping JSON Schema Reference
=============================

.. versionadded:: 1.6
   ``is_filter`` / ``filter_required`` flags and the importer
   ``get_filter_columns()`` / ``get_distinct_values()`` / ``filters=``
   API introduced in this release. The ``node_name_template`` field on
   ``table_settings`` (composite node names) is also new in 1.6.

s3dgraphy imports from tabular sources (SQLite tables, XLSX sheets,
generic CSVs) by reading a JSON mapping file that describes how each
column relates to the graph: which one identifies a row, which become
node attributes or :class:`~s3dgraphy.nodes.property_node.PropertyNode`
instances, which encode relations to other rows, and (from 1.6 onward)
which can be exposed as user-selectable filters to a consumer
application.

This page is the **complete reference** for the schema. It is intended
to be read in parallel with the two annotated template files that ship
with the library:

- ``src/s3dgraphy/mappings/template_pyarchinit_mapping.json`` —
  SQLite tables (PyArchInit-style).
- ``src/s3dgraphy/mappings/template_emdb_mapping.json`` —
  XLSX sheets (EMdb-style).

Both templates carry inline ``_comment`` fields next to every key, so
they double as worked examples. Neither file is auto-loaded by the
:class:`~s3dgraphy.mappings.registry.MappingRegistry` — they live at
the root of the ``mappings/`` folder and exist only as reference.

.. seealso::

   - `The data provider's guide <https://github.com/ExtendedMatrix/em-profiles/blob/main/docs/data-provider.md>`__
     (`in Italian <https://github.com/ExtendedMatrix/em-profiles/blob/main/docs/data-provider.it.md>`__)
     — if you are bringing your own data, start there: the package, the
     mapping, the checks, the way back, with pyArchInit and STARC as worked
     examples. This page is the reference of the grammar.
   - :doc:`/s3dgraphy_mapping_system` — narrative guide and tutorial.
   - :doc:`/s3dgraphy_import_export` — end-to-end import/export overview.
   - :doc:`/api/s3dgraphy_edges_reference` — edge-type catalogue used
     in the ``relations`` array.

Schema overview
---------------

A mapping JSON file is a single object with the following top-level
keys:

==========================  ==========  ==========================================
Key                         Required    Purpose
==========================  ==========  ==========================================
``name``                    optional    Human-readable label.
``description``             optional    Free-text description of what the mapping
                                        targets (table layout, project, etc.).
``version``                 optional    Author-defined version string. Not
                                        validated by the importer.
``table_settings``          required    Source-format settings: format type,
                                        table or sheet name, header offsets, ...
``column_mappings``         required    Dict, keyed by source-column name, whose
                                        values declare per-column behaviour.
``relations``               optional    Array of edge specs that turn cell values
                                        into graph edges.
``notes``                   optional    (schema 1.1) Notes on the file; any entry
                                        may carry its own — see below.
``excluded_columns``        optional    (schema 1.1) The source columns said NOT
                                        to travel, each with a note that says why.
``sub_units``               optional    (schema 1.12) The parts of the unit that
                                        some columns of its row describe.
==========================  ==========  ==========================================

Repeated siblings of an XML (schema 1.3)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

MICRO-PT67 (18 December 2026). A linked-entity column of an XML mapping may
declare ``"repeated": true``: the importer reads **every** element at its
``source_path`` inside the record, in document order, and each value is an
entity of its own (found by name, as always; split again by the column's
``separator`` when it has one). Without it a record keeps the first value, as
before — in Derynia six ``PaintingSurface/Materials`` of one decoration were one
material. Only a linked entity may declare it (an error otherwise); in a table
it is said as a warning, a cell has no siblings. A 1.2 reader reads the first.

Keys, measures, class by value, relations by value (schema 1.4)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

MICRO-PT72 (E.D., 19 December 2026, on the Derynia icon). Additions only: a
1.3 mapping reads as before.

- ``"is_key": true`` on a column: the record's **stable identifier** (one per
  record). It is written on the node as the quale ``alternative_label`` and the
  importer looks the record up **by key first**, by name after; a record found
  by key takes the record's name (a warning says so).
- ``"key": {"path": "<source path of the identifier>", "scope": "<kind>"}`` on a
  linked entity: the identifier the reference carries (an XML attribute such as
  ``…/@sps_id``); the reference key is ``scope/value``. Two keys match when they
  are equal or one ends the other at a ``/`` (``Organization/2`` matches
  ``http://…/Organization/2``); the longer one is kept. With ``repeated`` the
  path is an attribute of the same element, read for every sibling.
- ``"link_reverse": true`` on a linked entity: the edge goes from the entity to
  the record (``identified_with`` from the HC1 to the object it identifies).
- ``"class_by_value": {"<value>": "<EM type or CIDOC class>"}`` on the id
  column: the class of the record chosen by its value (the strata of an icon US,
  its gilding UL); a value not listed keeps the column's class.
- ``"value_relations": [{"source", "target", "edge_type" | "cidoc"}]`` on a
  record: edges between records of this kind named by their id values (the
  upper preparation *overlies* the lower), checked against the datamodel as any
  edge.
- ``"measures": {"name", "value", "unit"?, "qualia": {"<source name>": "<quale>"}}``
  on a column of an XML: each element at its path is one measure; its name
  chooses the dimension quale (``length``, ``width``…), its value becomes the
  PropertyNode's value and its unit the PropertyNode's ``data.unit``. In a
  table, ``"unit"`` (fixed) or ``"unit_column"`` on a column with
  ``property_name`` say the same.

A package of records (``records``) is matched by class as well as by name: a
record of one class is never merged into a node of another class with the same
name (the object and the heritage entity of the same icon).

Constants and linked entities hanging from linked entities (schema 1.5)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

MICRO-PT75 (E.D., 19 December 2026: the Derynia icon as ECHOES D7.1 Fig. 11
draws it). Additions only: a 1.4 mapping reads as before.

- ``"constant": "<value>"`` on a **linked entity**: the value is stated by the
  mapping, not read from the source (the E12 «Painting of the Icon of Nativity»,
  the HC4 the icon carries, which the partner's record does not say). It needs
  no ``source_path``; it cannot be ``repeated`` nor carry a ``key``; a constant
  without ``notes`` is warned (a statement of the mapping should say why, and
  stay *to validate* until the partner confirms it).
- ``"link_from": "<column>"`` on a **linked entity**: the entity hangs from the
  entity another linked-entity column makes, not from the record (the date,
  the place and the makers of the production hang from the E12, which hangs
  from the icon). The parent must be a linked entity of the same record; a
  column cannot name itself, and the chain cannot close on itself. The importer
  makes parents before children; a missing parent value means no child edge.

Stated strata, dated epochs, unlinked constants (schema 1.6)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

MICRO-PT77 (E.D., 19 December 2026: the stratigraphy of the Derynia icon,
proposed to The Cyprus Institute). Additions only; a 1.5 reader warns that a
value relation's end is missing, makes the epoch without dates and links it to
the record by a generic edge.

- ``value_relations`` may name an entity the mapping **states** (a
  ``constant`` of this record or of any record of the package): the wooden
  support, the canvas and the bole the object record states are related to the
  strata the decoration records carry. The importer finds the stated node by
  its name and the class its column gives it.
- ``"start": <year>, "end": <year>`` on a constant whose ``node_type`` is
  ``EpochNode``: the dates of a period the author states (the painting of the
  icon, 1500–1699; its recent restoration). Such an epoch is an EpochNode, not
  a catalogue period (which stays a CIDOC E4 until a person dates it).
- ``"link": false`` on a constant: the entity is made but not linked to the
  record; its value relations link it (an epoch belongs to the strata, not to
  the object). It contradicts ``link_from``, ``link_cidoc`` and
  ``link_edge_type``.

A record found by its key in a node that a reference made **by name** (the
valuation names the icon before the object record is read) absorbs a node of
the same class and the same name that has no key: its edges move to the keyed
node and the twin goes (a warning says so).

Notes and excluded columns (schema 1.1)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

MICRO-PT68 (E.D., 18 December 2026: «il mapping non è più muto»). The mapping
grammar moves from ``1`` to ``1.1`` — additions only, a 1.0 reader reads a 1.1
file as before, since importers ignore both keys
(:mod:`s3dgraphy.mappings.annotations`).

* ``notes`` — a list, on the file and on any entry (a column, an item of
  ``relations`` / ``epoch_mappings`` / ``record_links``, a record of a package,
  an excluded column). A note is an object:

  ``text`` (required), ``status`` (required: ``certain`` · ``uncertain`` ·
  ``to_validate`` · ``missing``), ``author`` (a name), ``orcid`` (an ORCID
  iD), ``date`` (ISO), ``transient`` (true: it closes when the entry is
  decided), ``closed`` (the ISO date it was closed), ``about`` (the key of the
  entry it speaks of: ``property_name``, ``cidoc``…), ``request`` (``glyph``,
  ``class`` or ``property``: what it asks of the language).

* ``excluded_columns`` — ``{column: {hypothesis?, display_name?, notes}}``. An
  excluded column with values makes the importer warn once (it stays in the
  database); a column may not be both mapped and excluded.

``python -m s3dgraphy.mappings.contract`` checks the shape of both;
``api.mapping_open_items`` lists what is still open (notes neither closed nor
certain, excluded columns, source columns nobody mapped) and
``api.mapping_capabilities`` says, for every CIDOC class and property the
mapping uses, whether it is in s3Dgraphy's registry and whether it is drawn
with a glyph of its own or its family's.

Voices of a relation (schema 1.7)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

MICRO-PT83 (E.D., 19 December 2026: the mapper in two windows). Additions
only; a 1.6 reader ignores them. A relation column ``handled_by`` a subsystem
(pyArchInit's ``rapporti``, read by ``s3dgraphy.rapporti``) may carry
``voices`` — ``{voice: {edge_type?, notes?}}`` — the voices of the source's
relation vocabulary discussed one by one, with the status and notes of any
entry:

.. code-block:: json

   "rapporti": {
     "is_relation": true,
     "handled_by": "s3dgraphy.rapporti",
     "voices": {
       "Uguale a": {"notes": [{"text": "...", "status": "to_validate"}]}
     }
   }

The edge stays the subsystem's: ``edge_type`` may repeat it, and a voice given
another edge is refused by the contract. ``api.mapping_desk`` answers what the
editor of a mapping file draws: the notes not closed by status, where each
field arrives (grouped by family: EM units, EM time, EM, CIDOC, HDT-O, DLN,
qualia, graph), the connectors with their status and transformations
(``value_terms``, ``unit``, an act's date, ``separator``) and the band of the
relations (voices, ``relations``, ``value_relations``, ``record_links``).
Since MICRO-PT85 every row of the band also carries ``matrix``, the arc of the
Matrix its edge gives, read from the connections datamodel's ``implies``
(``{"edge": "is_after", "reading": "after"}`` for «Copre» / overlies,
``"before"`` for «Coperto da», ``has_same_time`` for «Uguale a», ``null`` when
the edge orders nothing).

More than one arrival for a column (schema 1.8)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

MICRO-PT85 (E.D., 19 December 2026). Additions only; a 1.7 reader imports the
first arrival only. A column of a TABLE is keyed by its name, so it had one
arrival; ``also`` gives it more, each item an arrival of the SAME value, with
the keys an arrival has (``node_type``, ``cidoc``, ``property_name``,
``is_linked_entity`` and its link, ``is_description``, ``value_terms``,
``unit``, ``separator``, ``notes``…):

.. code-block:: json

   "colore": {
     "property_name": "color",
     "also": [
       {"property_name": "texture",
        "notes": [{"text": "...", "status": "to_validate"}]}
     ]
   }

An item never carries the column's identity (``is_id``, ``is_key``,
``is_relation``, ``is_filter``, ``is_passthrough``, ``constant``) nor a source
of its own (``source_column``, ``source_path``, a nested ``also``): the
contract refuses them, and an item that names no arrival. The importers read
each item as an entry of its own, ``colore#2``, ``colore#3`` (the first number
no other entry has), with ``source_column: colore``
(``authoring.expand_also``); a property arriving there is named by its quale.
An XML field could already have two arrivals (a second entry ``name#2`` on the
same ``source_path``): that form stays valid.

The rules of the other tables, and a number of their own (schema 1.11)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

MICRO-PYA5 (E.D., 29 December 2026). Additions only, every key optional. 1.11
is the number of the keys described in `Rules that reverse themselves`_ and in
`Tables that are not the units'`_, and adds two:

* ``when_empty`` on a column: the older columns to read when it is empty;
* ``source_list.scheme``: the URI of the ``skos:ConceptScheme`` the source's own
  list is published as. See `Words that become concepts`_.

A 1.10 reader imports a column's own arrival, refuses ``source_list.scheme``
when it validates, and reads the rows of a table with
``table_settings.reader`` as units: such a mapping needs a 1.11 reader.

**A newer grammar does not stop a reader.** From 1.11 on, a reader that meets a
number newer than its own (same major) says it in a warning, ignores the keys it
does not know, each one named, and reads the rest. It still refuses a file it
finds nothing to read in. A ``table_settings.reader`` it does not know makes no
rows at all, never units. The number is ``_validated_against.schema_version``;
the ``version`` of a mapping is another thing (see *The version of a mapping*).

The parts of a unit, a column of one type, an entity that comes back (schema 1.12)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

MICRO-PYA10 (E.D., 30 December 2026). Three things a mapping of a **database
table** can say, in the import and on the way back. They are of the grammar, not
of one database: any provider may use them. Nothing they make is written in
``node.data``.

**1. The parts of a unit** (``sub_units``). The sheet of a wall describes the
wall, and then its bricks, its stones and its binder, each with a material, a
shape, a colour. Written on the wall, three materials would become one property
written three times. ``sub_units`` says that those columns are of a part:

.. code-block:: json

   "sub_units": [
     {"name": "laterizi", "display_name": "Laterizi",
      "node_type": "serCOMP", "edge_type": "is_part_of",
      "definition": "Laterizi",
      "when_unit_type": ["USM"],
      "column_mappings": {
        "materiali_lat": {"property_name": "material_type"},
        "colore_lat": {"property_name": "color"}}}
   ]

From a wall ``USM6`` whose bricks are described comes a **component** (see
*Components*, schema 1.13 below), «USM6 Laterizi», a series (``serCOMP``) that
``is_part_of`` the wall and has the two qualia. A wall whose bricks nobody
described has no such part.

* ``node_type`` and ``edge_type`` are ``COMP`` and ``is_part_of`` when not said;
  ``node_type`` must be a component type (``COMP``, ``serCOMP``, ``COMPD``,
  ``serCOMPD``) and the datamodel must allow the edge. ``when_unit_type`` is
  optional.
* The id of the part is stable and opaque (a UUID5 of the unit and of
  ``name``): importing again finds the same node, and the id says nothing.
* Each column is a quale of the part, with the keys a property column has
  (``source_list``, ``cell_format``, ``unit``, ``range_limit``…). A column is of
  the unit or of one part, never of both.
* On the way back the qualia of the part fill the columns of the wall's row. The
  part makes no row, enters no ``rapporti`` and is not counted among the units of
  the site.

**2. A column of one type of unit** (``when_unit_type``). A table may keep the
length of every unit in one column and the length of a wall in another. Both are
the same quale:

.. code-block:: json

   "lunghezza_max": {"property_name": "Length"},
   "lunghezza_usm": {"property_name": "Length", "when_unit_type": ["USM"]}

On a wall the length is read from ``lunghezza_usm`` and goes back there; on any
other unit it is read from ``lunghezza_max`` and goes back there. The codes are
the source's or EM's, and a code stands for its translations (``USM`` for
``WSU``, ``MSE``, ``UEM``…).

A unit has one length. When a wall has a value in both columns, the one of its
type is read; the other stays in the database, and a warning at the end of the
import counts it. From 1.13 the general column is also the wall's fallback: see
*One measure* below. The key is for a column that gives a quale, a place, a group or
a linked entity.

**Elevations: one quale, its limits, the wall's columns** (qualia 1.6.44,
MICRO-ENZ1, E.D. 2 January 2027). An elevation is absolute, in metres above sea
level, and there is one quale, ``elevation``. A lowest and a highest elevation
are the two limits of that measure, not two qualia; the columns of a wall say so
with ``when_unit_type``:

.. code-block:: json

   "quota_abs":     {"property_name": "elevation"},
   "quota_min_abs": {"property_name": "elevation", "range_limit": "min"},
   "quota_max_abs": {"property_name": "elevation", "range_limit": "max"},
   "quota_min_usm": {"property_name": "elevation", "range_limit": "min", "when_unit_type": ["USM"]},
   "quota_max_usm": {"property_name": "elevation", "range_limit": "max", "when_unit_type": ["USM"]}

* A row with the two limits makes one PropertyNode ``elevation`` with
  ``data.range {min, max}``; a row with the single value, one with that value.
* A row with both the single value and the limits is read by its limits: the
  value stays in the database, and a warning counts the rows.
* On the way back a single value goes to its own column only, never also to the
  column of the maximum; two limits never go into the column of the single value.
* The seven ``elevation_*`` qualia (relative, min/max absolute, min/max relative,
  min/max USM) are deprecated: files that carry them are still read, and a mapping
  that names one is told, in a warning, what to write instead.
* A relative height (from a datum of the site) has no quale. A mapping leaves it
  in the database (``excluded_columns``) until it can declare the datum.

**3. An entity that comes back.** A column may name something with a life of its
own, not a quality of the unit: the office in charge of the site is a group.

.. code-block:: json

   "soprintendenza": {"cidoc": "crm:E74_Group",
                      "link_cidoc": "crm:P14_carried_out_by"}

The import makes one node per name and links every unit to it. The way back
follows the same link and writes the name of the entity in the column: if the
office changes name in the graph, every row that cites it changes. A column with
a class (``cidoc``) and a link (``link_cidoc`` or ``link_edge_type``), and no
other role, is a linked entity also without ``is_linked_entity``.

* When neither the datamodel nor CIDOC allows the link from a unit, the edge is a
  ``generic_connection`` and a warning says why. Here ``P14`` starts from an
  activity, and a unit is not one. The column goes back all the same.
* Two columns with the same class and the same edge cannot be told apart in the
  graph: the validation says so, and neither is written back.

A 1.11 reader makes no part, and reads and writes a ``when_unit_type`` column on
every unit: such a mapping needs a 1.12 reader.

Components, the connector, one measure, an act that carries out (schema 1.13)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

MICRO-PYA12 (E.D., 30 December 2026 and 1 January 2027). Four changes of the
1.12 constructs; nothing is written in ``node.data``.

**Components.** A constituent element of a unit that is neither a special find
(SF) nor a relocated one (RSF) is a component: ``COMP`` (one), ``serCOMP`` (a
series, the bricks of a wall), and, known only from documents, ``COMPD`` and
``serCOMPD`` (orange border). ``COMPV`` / ``serCOMPV`` are reserved in the
datamodel and not used. A component ``is_part_of`` the unit it belongs to. The
parts a ``sub_units`` group makes are components; a 1.12 ``serSU`` group is
refused with a sentence (it is ``serCOMP`` now). Components are not among the
units of a table by default (:func:`s3dgraphy.components.units`; the xlsx
exporter takes ``include_components=True``).

**Recognised from the connector.** On the way back a part is a component that
``is_part_of`` the unit of the row, and whose **definition** is the group's. A
group's definition is its ``definition`` key (a string, or
``{"value": ..., "concept": ...}``), else its ``display_name``, else its
``name``; the import writes it on the component as a ``definition`` property,
when the component has none. Two groups with the same definition are refused: the
way back could not tell their components apart. A part is always **of the
group's type**: a single ``COMP`` is never taken for a ``serCOMP`` group, whatever
its definition says (MICRO-PYA13). A component without a definition is taken by
the one group its type leaves, when there is one. In the pyArchInit piece there is
none: bricks, stone and binder are all ``serCOMP`` (see below), and only their
definition tells them apart. A component no group recognises (a single brick a
person drew in the wall, one joint of mortar measured on its own, a series that
does not say what it is) is not a row and is counted in a warning. A unit a person draws inside a
wall with a unit type (a ``serSU``, a ``US``) is not a component: it stays a row
of its own.

**One measure.** A ``when_unit_type`` column and the general column of the same
quale and the same part are one measure: on a wall the wall's column is read, and
when it is empty the general one (``lunghezza_max`` for ``lunghezza_usm``). When
both hold different values the wall's column wins and a warning counts the rows
(«Two columns of one measure, both filled with different values»). A column of
another part of the quale (``altezza_min``, the lower limit of a range) is not a
fallback: on a wall it stays unread, with the warning of 1.12.

**An act that carries out** (``link_from_act``). ``P14_carried_out_by`` starts
from an activity (E7), and a unit is not one. A linked entity column may name the
kind of the unit's act the link leaves from:

.. code-block:: json

   "soprintendenza": {"cidoc": "crm:E74_Group",
                      "link_cidoc": "crm:P14_carried_out_by",
                      "link_from_act": "recording"}

The import finds the unit's act of that kind (``ActivityNodeGroup`` reached by
``is_in_activity``, ``act_kind``), or makes it, and links the act to the entity
with ``crm:P14_carried_out_by``: a CIDOC relation, not a ``generic_connection``.
The way back goes from the row's unit to its act of that kind and from the act to
the entity, and writes the name. Choose an act of one row (``recording``: every
record has its own) when the value may change from row to row; an act several
rows share (``excavation``: one per site, year and director) carries every entity
its rows name, and the way back cannot say which row named which. The kind is a
kind of ``em-documentation-act``; ``link_from_act`` is only for a linked entity,
and never together with ``link_from``.

A 1.12 reader makes ``serSU`` parts with a meaningful id, does not know
``definition``, ``link_from_act`` nor the fallback: such a mapping needs a 1.13
reader.

The decisions on the pyArchInit piece (schema 1.13, MICRO-PYA13)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

E.D., 1 January 2027. The grammar does not change; these are the choices of the
US mapping of pyArchInit (em-profiles), and what they teach for any other.

* **The binder is a series.** The courses of mortar of a facing come back the
  same along the wall: the ``legante`` group is ``serCOMP``, as ``laterizi`` and
  ``pietra``. The three are told apart only by their definition («Laterizi»,
  «Pietra», «Legante»). A joint measured on its own is a ``COMP``: it belongs to
  the documentation of the wall, not to the mapping, and the way back leaves it
  loose.
* **The thickness of the binder.** ``spessore_usm`` is a quale of the binder,
  ``thickness``, in the ``legante`` group.
* **P14 from the excavation.** The office in charge is usually one per campaign:
  ``"link_from_act": "excavation"``. Where the rows of one excavation name two
  offices, the act carries both and the way back writes one of them, the same on
  every row of that excavation: a datum of the database to correct, not a choice
  of the mapping.
* **A sample from a component.** ``sampled_from`` reaches the observed
  components, ``COMP`` and ``serCOMP`` (connections 1.6.101): the sample of
  mortar is taken from the binder, a series inside the wall. Not the
  documentary ones (``COMPD``, ``serCOMPD``): nothing is sampled from a
  document. ``DocumentaryComponentUnit`` is for this a sibling of
  ``ComponentUnit`` (node datamodel 1.6.113), as USD is of US.

Transformations
~~~~~~~~~~~~~~~

MICRO-PT85 (E.D., 19 December 2026, decision 3). The transformations an editor
shows on a line are the keys that already exist: a vocabulary
(``value_terms``), a unit (``unit`` / ``unit_column`` / ``measures``), a date
read beside (``act_date_column`` / ``act_year_column``), the division of a text
(``separator``). No ``transform`` key is added until a concrete case needs one
(a conversion of units with a factor, a date format): then it is a decision on
the grammar.

Minimal skeleton:

.. code-block:: json

   {
     "name": "My mapping",
     "description": "...",
     "version": "1.0",
     "table_settings": { "format_type": "sqlite", "table_name": "us_table" },
     "column_mappings": {
       "us":  { "is_id": true, "node_type": "US" },
       "txt": { "is_description": true }
     },
     "relations": []
   }

table_settings
--------------

The ``table_settings`` object selects the source format and provides
format-specific addressing.

SQLite (``format_type: "sqlite"``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Used by :class:`~s3dgraphy.importer.pyarchinit_importer.PyArchInitImporter`.

.. list-table::
   :header-rows: 1
   :widths: 20 12 68

   * - Key
     - Required
     - Meaning
   * - ``format_type``
     - yes
     - Must be the literal string ``"sqlite"``.
   * - ``table_name``
     - yes
     - Name of the table to read with ``SELECT * FROM <table_name>``. Guarded
       against a ``[A-Za-z_][A-Za-z0-9_]*`` whitelist to prevent SQL injection.

.. code-block:: json

   "table_settings": {
     "format_type": "sqlite",
     "table_name": "us_table"
   }

XLSX (``format_type: "xlsx"``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Used by :class:`~s3dgraphy.importer.xlsx_importer.MappedXLSXImporter`
and :class:`~s3dgraphy.importer.xlsx_importer.XLSXImporter`.

.. list-table::
   :header-rows: 1
   :widths: 18 12 70

   * - Key
     - Required
     - Meaning
   * - ``format_type``
     - yes
     - Must be the literal string ``"xlsx"``.
   * - ``sheet_name``
     - yes
     - Worksheet to read. String name or 0-based index.
   * - ``start_row``
     - optional
     - 1-indexed row of the first **data** row. Row 1 always holds column
       headers; ``start_row=1`` means data starts on row 2. Defaults vary by
       importer.
   * - ``header_row``
     - optional
     - 0-indexed row index passed to pandas as the column header. Mutually
       exclusive with ``start_row`` in practice — pick the one your importer
       reads.

.. code-block:: json

   "table_settings": {
     "format_type": "xlsx",
     "sheet_name": "Sheet1",
     "start_row": 1
   }

FileMaker (``format_type: "fmpxml"``)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Used by :class:`~s3dgraphy.importer.fmpxml_importer.FMPXMLImporter`, for a
FileMaker ``FMPXMLRESULT`` export — the shape DANA (Israel Antiquities
Authority) and many other excavation databases produce.

It has an XML syntax and a TABLE shape, and the two disagree where it counts:
the field names are declared once in a ``METADATA`` block, and the values
follow in ``RESULTSET/ROW/COL/DATA`` **with no names**, matched to their field
by POSITION.

.. code-block:: xml

   <METADATA><FIELD NAME="d_locus_no"/><FIELD NAME="d_description"/></METADATA>
   <RESULTSET FOUND="173">
     <ROW><COL><DATA>35001</DATA></COL><COL><DATA>pit fill</DATA></COL></ROW>

This is why it is a format of its own rather than a flavour of ``xml``. The
plain XML reader does not fail on one of these files: it finds
``/FMPXMLRESULT/RESULTSET/ROW/COL/DATA`` repeated N times per record, cannot
tell one field from another, and produces rows whose columns collide. Silent,
and it looks like data.

.. list-table::
   :header-rows: 1
   :widths: 20 12 68

   * - Key
     - Required
     - Meaning
   * - ``format_type``
     - yes
     - Must be the literal string ``"fmpxml"``.
   * - ``record_path``
     - no
     - **Not read.** A FileMaker export is one table per file, so there is
       nothing to select inside it. Declaring it produces a warning.
   * - ``table_name``
     - no
     - **Not read**, for the same reason.

Column names in ``column_mappings`` are the ``NAME`` attributes from
``METADATA``. ``source_path`` is still honoured when a descriptor sets one, so
a mapping authored against the XML shape keeps working.

.. code-block:: json

   "source_settings": { "format_type": "fmpxml" }

Two things worth knowing when authoring against one of these exports.

**The declared row count.** ``RESULTSET/@FOUND`` says how many rows the file
claims to hold, and :func:`~s3dgraphy.api.mapping_source_fields` returns it as
``declared_rows`` beside ``read_rows``. They differ only on a truncated file —
and a truncated import that reports success is the kind of thing nobody
notices until much later.

**The same column name can mean different things in different files of one
export.** Measured on the Yavneh DANA export, 2026-09-20: ``d_locus_no`` in
``loci.xml`` is always numeric (``35005``), while the column of that name in
``stratigraphy.xml`` carries the prefixed form (``W35005``, ``#35009``). Taking
the numeric one as identity loses 47 of the 161 loci the relations refer to;
taking ``d_locus_no_canonical`` loses none. Read the VALUES of a column, never
only its name.

column_mappings
---------------

A dict whose **keys are the source column names** as they appear in the
SQLite table or the XLSX header row. Each value is a *column spec*: a
small dict of flags describing what the column means.

Role flags — pick one per column
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The following flags are **mutually exclusive**. A column plays exactly
one role in the graph:

``is_id`` (bool, default ``false``)
   Marks the row identifier. The cell value becomes the **name** of a
   :class:`~s3dgraphy.nodes.base_node.Node` in the graph (and the node
   id, for the automatic / non-mapped mode). **Exactly one** column in
   ``column_mappings`` must be flagged ``is_id: true``; the importer
   raises ``ValueError`` if zero or more than one are found. Pair with
   ``node_type`` to choose the stratigraphic subclass (``US``, ``USV``,
   ``USD``, ``SF``, ``TSU``, ``RSF``, ``USN``, ``USVs``, ``USVn``,
   ``VSF``, ``serSU``, ``serUSD``, ``serUSVn`` — see
   :func:`s3dgraphy.utils.utils.get_stratigraphic_node_class`).

``is_description`` (bool, default ``false``)
   The cell value becomes the
   :attr:`~s3dgraphy.nodes.base_node.Node.description` of the row's
   stratigraphic node. At most one column should carry this flag.

``is_attribute`` (bool, default ``false``)
   The cell value is stored **as an attribute on the stratigraphic node
   itself**, not as a separate :class:`PropertyNode`. The attribute name
   defaults to the column name, but can be overridden with
   ``property_name``. Use this for fields that downstream consumers
   (e.g. GraphML exporters) read directly off the node — for example
   ``EXTRACTOR`` and ``DOCUMENT`` columns consumed by the
   ``ParadataNodeGroup`` writer. Multiple ``is_attribute`` columns are
   allowed on the same row.

PropertyNode columns (default behaviour)
   A column that carries **none** of the role flags above is treated
   as a regular property column: the importer creates one
   :class:`PropertyNode` per row, named with the column's
   ``display_name`` (or the column name if no display name is given),
   and links it to the row's stratigraphic node with a
   ``has_property`` edge. The ``property_name`` key, when present, is
   stored on the resulting PropertyNode.

EpochNode columns
   When a column declares ``"node_type": "EpochNode"``, the importer
   instead creates one
   :class:`~s3dgraphy.nodes.epoch_node.EpochNode` per distinct value
   and links the stratigraphic node to it with a ``has_first_epoch``
   edge. The importer also recognises companion columns
   ``<col>_START`` / ``<col>_END`` (or any column whose
   ``property_name`` ends in ``Start`` / ``End``) and uses them to
   populate the epoch's
   :attr:`~s3dgraphy.nodes.epoch_node.EpochNode.start_time` /
   :attr:`~s3dgraphy.nodes.epoch_node.EpochNode.end_time`.

Decorative keys
~~~~~~~~~~~~~~~

Keys that apply to several role flags:

==================  =============================================================
Key                 Meaning
==================  =============================================================
``display_name``    Human-readable label. For PropertyNode columns it is also
                    used as the property name. Surfaced by
                    ``get_filter_columns()`` for filter columns.
``description``     Free-text description of the column, returned to consumers
                    that introspect the mapping.
``property_name``   Override the attribute / property name written into the
                    graph. Used by both ``is_attribute`` and EpochNode columns.
``node_type``       For ``is_id`` columns: the stratigraphic subclass. For
                    other columns: ``"PropertyNode"`` (default) or
                    ``"EpochNode"``.
==================  =============================================================

Filter columns (1.6+)
~~~~~~~~~~~~~~~~~~~~~

The ``is_filter`` / ``filter_required`` flags are **orthogonal** to the
role flags above. A single column can be both ``is_filter: true`` and
``is_attribute: true`` (or ``is_description: true``), but the
combination ``is_filter + is_id`` does not make sense and should be
avoided — a filter restricts which rows are imported, while the id
column distinguishes one row from another within that subset.

``is_filter`` (bool, default ``false``)
   Marks the column as a *filter candidate*. The consumer application
   (CLI, GUI, web form, ...) can discover these columns at import time
   via :meth:`BaseImporter.get_filter_columns` and present them to the
   user as dropdowns. The library itself does not render any UI.

``filter_required`` (bool, default ``false``)
   When ``true``, the consumer is expected to force the user to pick a
   value before triggering the import (no "All values" option). When
   ``false``, the filter is optional and may be skipped. Validation is
   the consumer's responsibility; the importer accepts an empty
   ``filters`` dict regardless.

``display_name`` (string, default = column name)
   Label surfaced by ``get_filter_columns()`` for display in the
   consumer UI.

JSON example:

.. code-block:: json

   "column_mappings": {
     "sito": {
       "is_filter": true,
       "filter_required": true,
       "display_name": "Site",
       "description": "Archaeological site name."
     },
     "area": {
       "is_filter": true,
       "filter_required": false,
       "display_name": "Excavation Area"
     },
     "us": { "is_id": true, "node_type": "US" },
     "descrizione": { "is_description": true }
   }

Consumer-side flow:

.. code-block:: python

   from s3dgraphy.importer.pyarchinit_importer import PyArchInitImporter

   # 1) Instantiate once to discover available filters and values.
   probe = PyArchInitImporter(
       filepath="excavation.sqlite",
       mapping_name="pyarchinit_us_mapping",
   )
   for spec in probe.get_filter_columns():
       column = spec["column"]
       label = spec["display_name"]
       required = spec["filter_required"]
       values = probe.get_distinct_values(column)
       print(f"{label} ({'required' if required else 'optional'}): {values}")

   # 2) Re-instantiate with the values the user picked.
   importer = PyArchInitImporter(
       filepath="excavation.sqlite",
       mapping_name="pyarchinit_us_mapping",
       filters={"sito": "Pompei", "area": "A"},
   )
   graph = importer.parse()

Filter semantics
^^^^^^^^^^^^^^^^

- **AND combination.** Multiple entries in the ``filters`` dict are
  combined with logical AND. ``{"sito": "Pompei", "area": "A"}``
  imports only the rows where *both* conditions hold.
- **Exact match, single value.** Each filter compares ``column == value``
  with no wildcards, ranges, or lists. To allow several values for the
  same column, instantiate the importer once per value and merge the
  resulting graphs, or extend the importer.
- **Case-sensitive.** Comparison is exact at the database / pandas
  level.
- **Empty / ``None`` disables filtering.** Passing ``filters=None`` or
  ``filters={}`` imports every row.
- **Column validation.** SQL backends route filter column names through
  :meth:`BaseImporter._validate_filter_column`, which checks they appear
  in ``column_mappings`` before interpolating into the SQL string. The
  filter *value* is always parameter-bound (``?`` placeholder), so it
  cannot inject SQL.

Filter discovery API
~~~~~~~~~~~~~~~~~~~~

.. method:: BaseImporter.get_filter_columns()
   :noindex:

   Return a list of column specs flagged as ``is_filter: true`` in the
   mapping. Each entry is a shallow copy of the column spec with an
   extra ``"column"`` key added, holding the original column name.
   Defaults for ``filter_required`` (``False``) and ``display_name``
   (the column name) are surfaced explicitly so callers do not need
   ``.get()``.

   :rtype: list[dict]

.. method:: BaseImporter.get_distinct_values(column)
   :noindex:

   Return the sorted list of distinct, non-null values present in
   ``column`` in the source data. Implementation is format-specific:

   - SQLite: ``SELECT DISTINCT col FROM table WHERE col IS NOT NULL
     ORDER BY col``.
   - XLSX: pandas ``Series.unique`` over the loaded sheet, sorted.

   :param column: Column name to enumerate. Should usually come from
       a ``"column"`` key of ``get_filter_columns()``.
   :rtype: list

.. note::

   :class:`~s3dgraphy.importer.unified_xlsx_importer.UnifiedXLSXImporter`
   is intentionally **not** part of the filter API: its
   ``em_data.xlsx`` workbook has its own 5-sheet semantic schema
   (Units / Epochs / Claims / Authors / Documents) where "filter one
   site out of many" is not a meaningful operation.

Composite node names (1.6+)
---------------------------

.. versionadded:: 1.6

By default, the **name** of each imported stratigraphic node is the
bare cell value of the ``is_id`` column — for a pyArchInit ``us_table``
that is just the US number (``"101"``, ``"1002"``, ...). Plain numeric
labels collide easily across sites/areas and don't match the dotted
labelling convention that yEd-curated EMdb graphs commonly use
(``"A.US.101"``).

The optional ``node_name_template`` field, set on ``table_settings``,
lets a mapping declare a **composite name** built from several columns
of the row. The id column's role is unchanged — it still identifies
the row's primary key for cross-row relations — but the
:attr:`~s3dgraphy.nodes.base_node.Node.name` written to the graph is
now the rendered template.

Syntax
~~~~~~

The template is a Python ``str.format``-style string with
``{column_name}`` placeholders. Each placeholder is the literal name
of a column in the source table; it does **not** need to be the
``is_id`` column or even appear in ``column_mappings`` (but listing it
there is recommended for documentation and so the registered importer
can validate it).

.. code-block:: json

   "table_settings": {
     "format_type": "sqlite",
     "table_name": "us_table",
     "node_name_template": "{area}.{unita_tipo}.{us}"
   }

For a row with ``area="A"``, ``unita_tipo="US"``, ``us="101"``, the
resulting node name is ``"A.US.101"``.

NULL / empty handling
~~~~~~~~~~~~~~~~~~~~~

Components whose cell value is ``None`` or an empty string are
**omitted** from the composite. After substitution the importer
collapses runs of separator dots to a single dot and strips
leading/trailing dots, so:

- ``area="A"``, ``unita_tipo=""``, ``us="101"`` → ``"A.101"`` (not
  ``"A..101"``).
- ``area=None``, ``unita_tipo=""``, ``us="101"`` → ``"101"``.

If *every* component resolves to an empty string, the importer falls
back to ``str(row[is_id column])`` — a defensive fallback to avoid
silently colliding multiple empty-named nodes.

Fallback when the template is absent
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

If ``node_name_template`` is not declared, the importer uses the
pre-1.6 behaviour: ``node_name = str(row[is_id column])``. The feature
is fully opt-in for custom mappings.

.. warning::

   **Breaking change for the default pyArchInit mapping.**

   Starting in 1.6 the shipped
   ``mappings/pyarchinit/pyarchinit_us_mapping.json`` declares
   ``"node_name_template": "{area}.{unita_tipo}.{us}"``. Users
   re-importing into existing graphs whose nodes were created with the
   pre-1.6 bare-US-number convention (``"101"``, ``"1002"``, ...) will
   see every row reported as an orphan in enrich mode, because
   ``_find_node_by_name`` will look for ``"A.US.101"`` and miss
   ``"101"``. To migrate, either (a) update the labels in the existing
   graph to the composite form, or (b) override the mapping with a
   local copy that removes ``node_name_template``.

Enrich-mode lookups
~~~~~~~~~~~~~~~~~~~

In auxiliary-mode imports (``existing_graph=...``), the importer
attaches PyArchInit properties to nodes it finds in the host graph by
**name**. Composite names mean that the host graph's node labels must
match the convention encoded in the template, otherwise every row will
be recorded as an orphan in ``PyArchInitImporter.orphans``. yEd-curated
graphs that will be enriched via a 1.6+ PyArchInit import should have
their US node labels written in the composite form.

JSON example (pyArchInit default mapping)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: json

   {
     "name": "pyArchInit US Table",
     "version": "1.6.0",
     "table_settings": {
       "format_type": "sqlite",
       "table_name": "us_table",
       "node_name_template": "{area}.{unita_tipo}.{us}"
     },
     "column_mappings": {
       "sito":       { "is_filter": true, "filter_required": true },
       "area":       { "is_filter": true, "filter_required": false },
       "unita_tipo": { "is_filter": true, "filter_required": false },
       "us":         { "is_id": true, "node_type": "US" }
     }
   }

relations
---------

The ``relations`` array declares **cell-derived edges**. Each entry is
an object:

==================  =============================================================
Key                 Meaning
==================  =============================================================
``source_column``   Column whose row's stratigraphic node is the edge source.
                    Typically the ``is_id`` column.
``target_column``   Column whose cell value is the **name** of the edge target.
                    The importer resolves this name to an existing node in the
                    graph; missing targets are logged as warnings.
``edge_type``       Edge type label. See
                    :doc:`/api/s3dgraphy_edges_reference` for the full catalogue.
==================  =============================================================

Two flavours, with very different semantics:

``has_property`` edges
   ``edge_type: "has_property"`` does **not** create a cross-row edge.
   It declares that ``target_column`` is a regular property column
   that hangs off the row's main node. The importer creates one
   PropertyNode per row and links it to the row's stratigraphic node.
   See the PropertyNode discussion under
   :ref:`column_mappings <mapping-schema>` above.

Stratigraphic / topological edges
   Edge types in the set

   - ``overlies`` / ``is_overlain_by``
   - ``cuts`` / ``is_cut_by``
   - ``fills`` / ``is_filled_by``
   - ``abuts`` / ``is_abutted_by``
   - ``is_bonded_to``
   - ``is_physically_equal_to``

   are **cross-row edges**. The ``target_column`` cell value is parsed
   as a comma-separated list of row identifiers (matched against
   ``is_id`` column values across the whole table). One edge is created
   per resolved target. Edges are built in a *second pass*, after every
   stratigraphic node has been created, so forward references work.

   These topological edges are also **intermediate**: the GraphML
   exporter feeds them into
   :class:`~s3dgraphy.utils.temporal_inference.TemporalInferenceEngine`
   to derive minimal ``is_after`` chains for export. They are not
   written out verbatim.

Example:

.. code-block:: json

   "relations": [
     {
       "source_column": "us",
       "target_column": "interpretation",
       "edge_type": "has_property"
     },
     {
       "source_column": "us",
       "target_column": "overlies_us",
       "edge_type": "overlies"
     }
   ]

Validation rules
----------------

The importer enforces a small set of structural rules. These are
checked at parse time and raise ``ValueError`` (or ``FileNotFoundError``
for missing mappings) on failure.

- **Exactly one id column.** ``column_mappings`` must contain exactly
  one entry with ``is_id: true``. Zero raises an error during mapping
  validation; multiple are silently first-wins but should be avoided.

- **Known node types.** When ``node_type`` is set on an id column, it
  must resolve via
  :func:`s3dgraphy.utils.utils.get_stratigraphic_node_class`. Unknown
  types fall back to ``US`` with a warning.

- **Filter columns must exist in the table.** When ``filters=`` is
  passed, SQL backends route each key through
  ``_validate_filter_column``, which checks the column appears in
  ``column_mappings``. Unknown columns raise ``ValueError`` before any
  query is issued. Pandas backends pass the column name through
  ``df[col] == value`` directly; an unknown column raises ``KeyError``.

- **Table / sheet identifiers.** SQLite table names are matched
  against the regex ``[A-Za-z_][A-Za-z0-9_]*``. XLSX sheet names are
  not validated by the importer — pandas raises if the sheet is
  missing.

- **Backward compatibility.** Mappings without ``is_filter``,
  ``filter_required``, ``is_attribute``, or ``relations`` continue to
  work unchanged. ``filters=None`` (the default) imports every row,
  matching pre-1.6 behaviour exactly.

The mapping file as a contract
------------------------------

.. versionadded:: 1.6
   18 Dec 2026 (E.D., decision of 15 Dec 2026).

Every data provider has its own mapping file, in its community package
(see :ref:`where-a-mapping-lives`). **The file is the only contract**: a column the
file does not name does not travel and stays in the database it came from;
``node.data`` carries technical keys only. A provider proposes new rows to its
file with a pull request.

``s3dgraphy.mappings.contract`` checks the **targets** of a mapping, beside the
shape checked by ``s3dgraphy.mappings.authoring.validate_mapping``. Every name
the file points at must exist:

==========================================  ==================================================
Key                                         Must be
==========================================  ==================================================
``node_type``                               a node type of the EM datamodel (node registry
                                            class, runtime type, or stratigraphic code)
``property_name`` (PropertyNode columns)    a quale of ``em_qualia_types.json`` (id, name or
                                            declared property name). Not checked on filter,
                                            id, attribute, relation and epoch-companion
                                            columns, nor for the reserved ``usType``.
``edge_type`` / ``link_edge_type``          an edge of the connections datamodel (reverses
                                            included), in ``relations``, ``epoch_mappings``,
                                            ``record_links`` and linked-entity columns
``cidoc`` on a column                       a **class** of the CIDOC-family registry
                                            (``s3dgraphy.cidoc_registry``) or one the
                                            datamodels claim (HDT-O, PROV-O, CRMem)
``cidoc_property``, ``link_cidoc``,         a **property** of the registry, or one the
a relation's ``cidoc``                      datamodels claim
==========================================  ==================================================

``cidoc_property`` is an **opt-in** key (18 Dec 2026): the CIDOC property by
which the record's entity holds the column's value (for example
``crm:P48_has_preferred_identifier`` for a catalogue number). Mappings that do
not use it are read exactly as before, and no shipped mapping was changed to
introduce it.

Where a CIDOC target without an EM type lands
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. versionchanged:: 1.6
   25 Dec 2026 (E.D., decision of 24 Dec 2026). No new key: the contract only
   says where what the file maps lands.

* **A value** (identifier, text, measure, term) is a PropertyNode of a
  **quale that declares its CIDOC reading** in ``em_qualia_types.json``
  (``mappings.cidoc_crm`` for the class of the value, ``unit_predicate`` or
  ``term_unit_predicate`` for the property by which the unit holds it). The
  RDF projection follows the quale, so a ``cidoc_property`` or a ``cidoc``
  class on a value column must be the quale's; a column that names a CIDOC
  reading with no ``property_name``, or with a quale that does not declare
  it, is refused. A missing quale is **proposed** in the provider's pull
  request; E.D. decides. ::

     column 'n_catalogo_interno': property_name 'identifier' is not a quale of
     em_qualia_types.json — the PropertyNode it makes would carry a name the
     language does not declare; propose the quale in the provider's pull
     request (E.D. decides)

* **An entity** (actor, group, place, thing, event, document, concept) is a
  node that carries its class: an EM type where one implements the class
  (a person, ``E21``, is an ``AuthorNode``), otherwise a ``CidocEntityNode``
  whose ``node_type`` is the class of the registry (``crm:E74_Group``) and
  whose family glyph is drawn (draft). The same value in many rows is **one**
  node, linked to each record by the edge the file declares
  (``link_cidoc`` / ``link_edge_type``).
* **A column that would make an entity with no class** (a linked entity, or a
  ``cidoc_direct`` id, without ``cidoc`` or ``node_type``), or with a class the
  registry does not declare, is refused by the contract and by
  ``validate_mapping``; an importer reading such a mapping directly makes no
  node and says why. Before, it made an ``E1_CRM_Entity`` that carried
  nothing.
* **Nothing lives in the projection only**: what the RDF projection writes,
  the em.json carries.

Every error is a sentence naming the column and the target::

   column 'consistenza': property_name 'Compaction' is not a quale of
   em_qualia_types.json — the PropertyNode it makes would carry a name the
   language does not declare

Run it on a file, or on every mapping in the package::

   python -m s3dgraphy.mappings.contract mappings/pyarchinit/pyarchinit_us_mapping.json
   python -m s3dgraphy.mappings.contract --package

The CIDOC-family registry it reads is generated from the official RDFS that
travel in the package (``JSON_config/ontologies/``) by
``python -m s3dgraphy.tools.cidoc_registry``; see :mod:`s3dgraphy.cidoc_registry`.

.. _where-a-mapping-lives:

Where a mapping lives
---------------------

.. versionchanged:: 1.6
   29 Dec 2026 (MICRO-PYA1, E.D.).

The **grammar** lives in s3Dgraphy. The mapping of a **data provider** — the
columns of its table, its vocabularies, its decisions — lives in the community
package of that provider, in ``em-profiles/profiles/<id>/data/mappings``, and
its ``profile.json`` declares it::

   "mappings": [{"id": "pyarchinit:pyarchinit_us_mapping",
                 "path": "mappings/pyarchinit_us_mapping.json",
                 "kind": "pyarchinit", "format": "sqlite"}]

The provider changes that file with a pull request to ``em-profiles``;
s3Dgraphy is not touched. Whoever uses it installs the package
(``python -m s3dgraphy.extensions install <archive or folder>``, or *Settings… ▸
Extensions* in EMStudio), and the registry finds it by its name. The search
order of ``mapping_registry`` is: the directories an application registered,
the **installed packages**, the built-in directory, the low-priority ones.

**The transition copy.** ``mappings/pyarchinit/pyarchinit_us_mapping.json``
inside s3Dgraphy is no longer a source: it is generated from the package, for
the tools that still open that path. It carries ``_generated_from`` (package,
version, digest) and ``_deprecated``, and reading it through the registry gives
a ``DeprecationWarning``. After a change in the package::

   python -m s3dgraphy.tools.transition_mappings            # writes the copy
   python -m s3dgraphy.tools.transition_mappings --check    # exits 1 if it differs

**The version of a mapping** follows the s3Dgraphy series, ``1.6.x``. A file
that had a number outside the series says what it was in
``version_equivalences`` (``{"1.7.0": "1.6.11"}``). It is not the version of the
grammar (``_validated_against.schema_version``).

Rules that reverse themselves
-----------------------------

.. versionadded:: 1.6
   29 Dec 2026 (MICRO-PYA1). Optional keys of a column of a **database table**
   (``format_type: sqlite``); grammar 1.11, and a 1.10 reader that does not
   know a key reads the column as before. ``s3dgraphy.mappings.row_rules``.

==========================================  ==================================================
Key                                         Meaning
==========================================  ==================================================
``range_limit``: ``min`` | ``max``          the column is one limit of the value of its
                                            ``property_name``; two columns make one
                                            PropertyNode with ``data.range``, one alone is
                                            admitted
``property_part``: ``description``          the column is the description of the PropertyNode
                                            another column gives the value of
``cell_format``: ``list``                   the cell is a list (``[['Ghiaia'], ['Malta']]``):
                                            one PropertyNode per item
``code_pattern``: a regular expression      which items of a ``SampleNode`` column are codes;
                                            the others make no sample, stay in the database
                                            and are said in a warning
``when_empty``: ``[columns]``                the older columns read when this one is empty, by the
                                            same rule; the way back writes this column and never
                                            those
``when_unit_type``: ``["USM"]``              the column is of the units of those types only, and on
                                            them takes the place of the column of every unit with
                                            the same ``property_name`` (schema 1.12)
``by_unit_kind``: ``{"masonry": {…}}``      another arrival when the unit is of that
                                            ``stratigraphic_kind``
``node_type``: ``ActivityNodeGroup`` /      with no ``act_kind``: the unit is in the group the
``FunctionalUnitNodeGroup``                 value names (``is_in_activity`` /
                                            ``is_in_functional_unit``); ``separator`` when a
                                            cell names several
==========================================  ==================================================

**The way back reads the same file.** ``GraphIngestor`` has no list of columns
of its own: ``s3dgraphy.unit_row.way_back(mapping)`` derives it, reversing each
rule. By hand are written, and declared by name in ``unit_row.BY_HAND``, only
the identity (``node_uuid``, ``sito``, ``us``, ``unita_tipo``), ``rapporti`` and
the epochs. A ``compose`` column is composed and never decomposed, so it does
not go back. The update is selective: a column the file does not map, or that
the graph says nothing of, is not touched; a cell that says the same thing in
another form (``2`` and ``2.0``) is left as the database wrote it.

**A group is of the class the mapping says**, in the import and in the optional
grouping of the sync. ``struttura`` makes a ``FunctionalUnitNodeGroup`` joined by
``is_in_functional_unit``; before 1.6.14 of the mapping the sync made a
``LocationNodeGroup`` of kind ``struttura``. A graph that has that place is still
read: its units go back with their structure, and nothing is converted on disk.

Words that become concepts
--------------------------

.. versionadded:: 1.6
   29 Dec 2026 (MICRO-PYA5), grammar 1.11. ``s3dgraphy.mappings.source_lists``.

When the vocabulary of ``source_list.scheme`` is installed, the word of a cell is
looked for among the labels of the list, in every language, and the PropertyNode
gets the term, as ``value_terms`` gives it: ``crm:P2_has_type`` to the node of the
concept (``docs/data-to-nodes.md``). ``value`` stays the
word of the source.

* A word outside the list stays a word. Nothing is guessed: neither a plural nor
  a gender (``Antropico`` is not ``Antropica``).
* A word that names two concepts is counted as ambiguous and gets none.
* A withdrawn concept (``owl:deprecated``) is followed to its
  ``dct:isReplacedBy``; one with no replacement stays as it is.
* ``importer.list_report`` counts, for each list, the words found, not found and
  ambiguous, and the lists that are not installed.

``GraphIngestor.populate_list(…, language="en")`` and ``TableIngestor(…,
language="en")`` write the label the concept has in that language; without a
label in it, the word stays. With no ``language``, it is the one of the
destination's thesaurus when that has only one. A cell that already names the
same concept in another language is not rewritten.

Tables that are not the units'
------------------------------

.. versionadded:: 1.6
   29 Dec 2026 (MICRO-PYA2). Optional keys of a mapping of a **database table**;
   grammar 1.11, and a mapping without ``reader`` is read as before.
   ``s3dgraphy.importer.table_records``.

``table_settings.reader: "records"`` says that a row is a **record** of the class
its ``is_id`` column names — an EM type (``SampleNode``, ``FindsBagNode``) or a
class of the CIDOC registry (``cidoc`` with ``cidoc_direct: true``) — and not a
stratigraphic unit. Properties, places, epochs, groups, persons and linked
entities are written with the same keys as for the units.

==========================================  ==================================================
Key                                         Meaning
==========================================  ==================================================
``table_settings.record_id``                the template of the node's id, when no
                                            ``is_passthrough`` column gives one:
                                            ``sample::{sito:key}::{@name:key}``. ``{column}``
                                            as written, ``{@name}`` the record's name, with a
                                            format: ``key``, ``slug``, ``code``, ``site``
``table_settings.same_as``                  the template of the id of a node that, when it is
                                            in the graph, IS the record (a worker who is
                                            already an author)
``table_settings.site_column``              the column that names the site, when it is not
                                            ``sito``
``place_chain``: ``[columns]``              the administrative places, broadest first: each in
                                            the one before it, the record in the last
``study_link``: ``{edge_type | cidoc}``     the record hangs off the study of the graph; a
                                            graph with none gets one, and it is said
column ``row_link``                         the cell names a **row of another table**, and the
                                            record is linked to its node: ``{table,
                                            target_column, match, mapping, edge_type |
                                            cidoc, reverse, separator, range, required}``
column ``is_own``                           a linked entity of this record only, never found by
                                            its name (an amount of money)
column ``required``                         ``true``: no value, no record;
                                            ``{"except": [values]}``: these make no record
column ``property_part: "value"``,          when the record is itself a PropertyNode (the
``property_element``                        count of a bag): its value, a number when the cell
                                            is one; ``find_class``, ``find_part`` or
                                            ``concept`` (see `The counts of a bag`_)
column ``cell_format: "measures"``          the cell is a list of measures; ``measures`` gives
                                            the positions of ``name``, ``unit``, ``value`` in
                                            each and the quale of each name
column ``unit``                             the unit of the value, in ``data.unit``
==========================================  ==================================================

.. _The counts of a bag:

**The counts of a bag** (MICRO-PYA6, E.D., 29 December 2026). A row «Ceramica ·
Ceramica da fuoco · Frammento di orlo · 7» is a PropertyNode ``finds_count`` that
keeps three things apart:

* *what*: ``property_element: "find_class"``, the class, and
  ``property_element: "concept"``, the typology inside the class, a term
  (``crm:P2_has_type`` to the node of the concept);
* *which part*: ``property_element: "find_part"``;
* *how many*: ``property_part: "value"``.

``find_class`` and ``find_part`` hold the KEYS of ``em-find-class`` and
``em-find-part``. ``value_terms`` on the column says which word is which concept of
the module, and the key is the last part of its URI. A word in another language
finds the same key through ``source_list.scheme``, when that list is installed. A
word with no key stays the word of the source. A ``concept`` is read from
``value_terms``, else from the source's list; a word with no concept is not
written: it stays in the database, counted and said. An element may be a
``constant`` (the counts of a table of animal bones are all ``animal_bone``). On the
way back an element that did not change leaves the cell as it is; one that changed
goes back as the source's own word.

A table whose row is both a thing and its count is read by two mappings, one for
each: the second one has a ``row_link`` to the row itself, on its id column.

``s3dgraphy.sampling.sum_counts(graphs, find_class=…, find_part=…, concept=…)``
adds the counts of the bags of one graph or of several: how many rims of cooking
ware, in the whole excavation. In a merge, two counts of one class and part with
two typologies are two claims.

**A link invents nothing.** ``match`` (``{column of the other table: column of
this one}``) places the row, and an empty cell is not asked. The other row is
found with *its own* mapping, looked up in the registry, so its node has the id
that mapping gives it: import that table first, in the same graph
(``apply_mapping(mapping, db, graph=graph, options={"site": …})`` reads one
site). A row that is not there, a node that is not in the graph, a cell that
names more than one row are counted and said, and no edge is drawn.

**The way back** is ``s3dgraphy.sync.TableIngestor(mapping).update(graph, db,
site=…)``, derived from the same file. The table is read again into an empty
graph, both graphs are read back with one function, and a column is written when
the two readings differ: a graph nobody touched writes nothing. A value the
graph no longer has is listed (``cleared``) and written only with
``clear=True``; two values for one cell are listed (``unsaid``) and not chosen;
the nodes with no row are listed (``new``) and a row is made for the ids
``insert`` names. ``dry_run=True`` answers without writing.

Data nobody declares
--------------------

A datum has a place in the graph: a PropertyNode, a node, an edge. A key
written in ``node.data`` that the datamodel does not list for that type of node
is read by no other tool. s3Dgraphy keeps it and says it, in one warning
grouped by type of node and key, when it writes an em.json, exports to GraphML
or RDF (``UndeclaredDataWarning``) and imports an em.json (in the list of
warnings). :mod:`s3dgraphy.undeclared` lists the keys of a graph
(``undeclared_data``), of a file (``undeclared_in_document``), and takes them
out on request (``remove_undeclared``). A key that has a place in the graph is not
taken out but moved: :doc:`../data-to-nodes`. Not reported: the technical keys
(``node_uuid``, the clocks), a name with the prefix of an extension
(``simx:mass``), and the ``technical_keys`` of the type of node: keys the library
needs to work, which say nothing about the object, each with one line of
explanation in the node datamodel (1.6.108, MICRO-PYA5).
``undeclared.LIBRARY_KEYS`` is a reading of those blocks and is no longer written
by hand. The keys the library writes that DO say something about the object
(the author of an extractor, the camera of an acquisition) are not among them, so
the warning names them until they have a place.

Worked examples
---------------

See the two annotated templates in the source tree. They are the
canonical companions to this reference page:

- `template_pyarchinit_mapping.json
  <https://github.com/ExtendedMatrix/s3Dgraphy/blob/main/src/s3dgraphy/mappings/template_pyarchinit_mapping.json>`_
- `template_emdb_mapping.json
  <https://github.com/ExtendedMatrix/s3Dgraphy/blob/main/src/s3dgraphy/mappings/template_emdb_mapping.json>`_

For a runnable end-to-end example, see
``tests/test_filtered_import.py`` in the repository, which builds a
SQLite fixture and exercises the full
``get_filter_columns()`` → ``get_distinct_values()`` → ``filters=`` →
``parse()`` round-trip.
