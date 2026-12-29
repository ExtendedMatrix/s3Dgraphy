Core Concepts
=============

This section introduces the fundamental concepts and architecture of s3dgraphy,
the core Python library implementing the Extended Matrix formal language.

Graph Structure
---------------

s3dgraphy implements a **property graph model** specifically designed for archaeological
stratigraphic documentation. Each graph represents an archaeological site or project
and contains:

**Nodes (Vertices)**
   Represent archaeological entities such as stratigraphic units, documents,
   interpretations, and metadata

**Edges (Relationships)**
   Represent relationships between entities, including temporal sequences,
   documentation links, containment, and analytical connections

**Properties**
   Both nodes and edges can carry attributes and metadata specific to
   archaeological documentation needs

Multigraph Architecture
-----------------------

s3dgraphy supports **multiple graphs** within a single project through the
MultiGraphManager system:

.. code-block:: python

   from s3dgraphy import MultiGraphManager

   # Access the global manager
   manager = MultiGraphManager()

   # Create multiple site graphs
   site_a = manager.create_graph("SiteA_2024")
   site_b = manager.create_graph("SiteB_2024")

   # Each graph is independent but can reference others
   print(f"Active graphs: {manager.get_all_graph_ids()}")

This allows for:

- **Multi-site projects** with separate but related documentation
- **Temporal phases** of the same site across different excavation seasons
- **Alternative hypotheses** represented as separate graph variants
- **Data organization** by research team or institutional affiliation

Node Type Hierarchy
--------------------

s3dgraphy implements a specialized node type system for archaeological documentation.
All node classes inherit from a common ``Node`` base class and are auto-registered
via ``__init_subclass__()``, enabling automatic type dispatch during import.

Stratigraphic Nodes
~~~~~~~~~~~~~~~~~~~~

These are the core archaeological units:

**StratigraphicUnit (US)**
   Physical stratigraphic units -- walls, floors, fills, deposits. Can also act as
   a *container* for Special Finds via ``is_part_of`` edges (see :ref:`containers`).

**SeriesOfStratigraphicUnit (serSU)**
   A single node representing multiple serial elements of the same type (e.g., a
   sequence of capitals, column bases) that are geometrically discontinuous.

**DocumentaryStratigraphicUnit (USD)**
   Units identified through indirect documentation -- historical records, geophysical
   surveys, photographs, paintings, written descriptions. Can also act as a *container*.

**SeriesOfDocumentaryStratigraphicUnit (serUSD)**
   Serial variant of USD for groups of documentary units sharing similar characteristics.

**StructuralVirtualStratigraphicUnit (USV/s)**
   Virtual reconstruction hypothesis based on an in-situ fragmented SU. Restores the
   effect of a destruction event, making the reconstruction "physically proven."

**NonStructuralVirtualStratigraphicUnit (USV/n)**
   Virtual reconstruction based on external sources (comparisons, general rules).
   Not connected to a destruction event, hence not "physically proven."

**SeriesOfNonStructuralVirtualStratigraphicUnit (serUSVn)**
   Series of USV/n objects (e.g., a colonnade), considered as a whole.

**SpecialFindUnit (SF)**
   A non-in-situ element (fragmented or intact) that needs repositioning. It is a real
   object with known properties except for original position.

**VirtualSpecialFindUnit (VSF)**
   Represents restoration, integration, or completion of a repositioned SF. Inherits
   physical properties from the corresponding SF. Can also act as a *container* for
   SF elements that compose it (e.g., tile fragments belonging to a reconstructed roof).

**TransformationStratigraphicUnit (TSU)**
   Records chemical, physical, or biological changes on a surface or material over time.
   Subtypes: colour change, negative/subtractive, positive/additive, translational.

**ContinuityNode**
   A technical node that marks the survival of a stratigraphic unit into a subsequent
   epoch without physical change.

**StratigraphicEventNode**
   What happens in the sequence (SE): an earthquake, a fire, a demolition, a collapse, the
   start of a building site. An act, not matter: it has no stratigraphic life. Its dates date
   the passage from the older unit to the newer (see *A stratigraphic event dates the
   passage*). The cut that a destruction leaves is another node, the negative unit (USN).

Paradata Nodes
~~~~~~~~~~~~~~

Documentation and data provenance nodes forming the paradata chain. The chain is
always explicit: property → extractor (``has_data_provenance``) → document
(``extracted_from``). A property → document ``has_documentation`` is read from old
files but no tool creates it (connections 1.6.51, ``read_only_sources``);
``api.validate`` suggests inserting the extractor, as ``info``.

**DocumentNode (DOC)**
   Source materials -- photos, drawings, reports, 3D scans, historical texts.

**ExtractorNode (EXT)**
   Information extraction processes -- how data was derived from a source.

**CombinerNode (COMB)**
   Information combination/reasoning -- synthesising multiple extracted data points.

**PropertyNode (PROP)**
   Properties associated with stratigraphic nodes -- material, colour, dating, etc.
   The value is written in both ``description`` (EM's historical place) and
   ``value`` (``data.value`` in em.json): setting either sets the other, and a file
   with only one is completed on reading. Exceptions: the ``geometry`` property
   (its value is the shape's id), a value that is a bare uuid (a pointer) and a
   property that holds a range (below).

   **A value between two limits** (MICRO-COL10, decision of E.D., 28 Dec 2026; node
   datamodel 1.6.105). ``data.range`` ``{"min": 2.7, "max": 3.2}``, in the unit of
   ``data.unit``, says that the value lies between the two; one limit alone says «at
   least» or «at most». It is not the extent of an object: from where to where a wall
   stands is ``elevation_min_*`` / ``elevation_max_*``, two values. With a range no
   ``value`` is written: ``api.range_text(range, unit, lang="en")`` composes the text to show
   («2.70–3.20 m»), and the description stays a note. ``api.set_range`` writes it. A
   reader that needs one number (a combiner, a year of the chronology, an absolute
   height, the recipe of a proxy) uses none, never the middle, and says so.
   ``api.range_warnings`` reports limits that are missing, not numbers or reversed, a
   value that contradicts its range, a range where one number is needed; nothing is
   corrected. In RDF the limits are ``crm:P90a_has_lower_value_limit`` and
   ``crm:P90b_has_upper_value_limit`` on the ``crm:E54_Dimension``, with its unit. An
   xlsx cell carries the text, and reads back as text.

**AuthorNode (AUTH)**
   Persons responsible for documentation or interpretation.

Where the text lives: document, resource, extractor
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Decided by E.D. on 1 October 2026 (dev27). Three nodes, three jobs:

* the **DocumentNode is the work** -- *Vitruvio, De architectura III,2*. Its
  fields describe it (title, description) and hold none of its text;
* the **ResourceNodes are its manifestations** -- a PDF, an online page, the
  photograph of a page. The full text is in the file, not in the graph. A
  resource's ``data.lang`` says the language of its CONTENT: one tag, or a
  sorted list for a page with Latin and Italian facing (``["it", "la"]``). It
  does not enter the cascade of the language of the texts, and leaves in RDF as
  ``dcterms:language``. Identical copies (same bytes) are one resource with
  several addresses; different manifestations are sister resources;
* the **ExtractorNode is the selection** -- the passage chosen and read. The
  original words of the passage are its ``description``, with its own
  ``data.lang``; where it reads is an ``AnnotationRegionNode`` on the resource
  (``region2d`` with a ``page`` for a box on a page, ``passage`` with character
  offsets and the quoted words for a text).

Translations attach to the extractor's field (``TranslationNode``,
``has_translation``); a translation printed in an edition points to the
DocumentNode of that edition (``extracted_from``), which is another work. The
language is not a node: it is an attribute of the text, on the node that carries
it, and ``data.lang`` is written at birth.

.. code-block:: text

   DocumentNode "Vitruvio, De architectura III,2"      data.lang: it (its description)
     ├─has_linked_resource→ ResourceNode "testo latino online"   data.lang: la
     │                        url https://penelope.uchicago.edu/…/3*.html, residency: reference
     └─has_linked_resource→ ResourceNode "scansione"             data.lang: [it, la]
                              ▲ is_on_resource
                    AnnotationRegionNode region2d, page 3, rect [0.12, 0.30, 0.38, 0.08]
                              ▲ extracted_from
   ExtractorNode "D.vitr.01"  description: "Aedium autem principia sunt, e quibus
                              constat figurarum aspectus."   data.lang: la
     ├─has_translation→ TranslationNode @it  method: edition ─extracted_from→ DocumentNode (the edition)
     └─has_translation→ TranslationNode @en  method: ai, not verified (out of a publication)

In RDF the extractor leaves ``dcterms:description "Aedium autem…"@la`` with
``em:originalLanguage "la"``, plus one literal per aligned translation. The
whole example is the fixture ``tests/fixtures/vitruvio/`` (``build.py`` writes
the em.json and its two TTL projections).

Group Nodes
~~~~~~~~~~~

Organizational containers used in the Extended Matrix graph:

**ParadataNodeGroup**
   Groups paradata nodes (DOC, EXT, COMB) together as a documentation unit for a
   stratigraphic node.

**ActivityNodeGroup**
   Archaeological activities or events that group related stratigraphic units.

**TimeBranchNodeGroup**
   Alternative temporal sequences -- branches representing competing hypotheses
   about the chronological interpretation of a site.

Representation Nodes
~~~~~~~~~~~~~~~~~~~~

3D model and visualization metadata:

**RepresentationModelNode**
   3D model associated with a stratigraphic unit (glTF/GLB format).

**RepresentationModelDocNode**
   3D model of a documentation source (e.g., photogrammetric model).

**RepresentationModelSpecialFindNode**
   3D model of a special find.

**SemanticShapeNode**
   Symbolic 3D shapes (proxies, annotations in 3D space).

The family of a model: resource, versions, master
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

*Decided by E.D. on 4 December 2026 («il master è un padre senza autorità»);
node datamodel 1.6.59, em.json* ``schema_version`` *3.*

**A representation model carries no address of its own.** An RM (and an RMDoc,
an RMSF, an RM container) reaches its ``ResourceNode`` with
``has_linked_resource``; the locator — ``url``, and for a tileset what used to be
``tileset_path`` — is on the resource and on its ``ResourceFileNode`` s, and
nowhere else. ``is_tileset`` stays on the RM: it says *what* the model is, not
*where* it lives. An older em.json is read by moving the address
(``s3dgraphy.resources.rm_addresses.migrate_rm_addresses``, run by the importer,
one line in the log): a copy of the linked resource's address is dropped; an
address no linked resource has becomes a resource of its own, ``tier:
distribution``, with its file. Nothing is lost.

**The family** is what a «Versions» panel shows
(``s3dgraphy.resources.family.family_of``): the master, the versions (each with
``lod_level`` and ``use``), the alternatives and, for a container, its tiles
(member RMs) with their levels.

* *Polygonal geometry = distribution, tileset = alternative.* The line is
  «editable or not»: a tileset does not enter Blender. No third ``tier`` is
  added: an alternative is a distribution whose packaging / media type says
  it is a tileset (``family.version_class``), as the alternatives of a
  container are computed and never stored.
* *The master is the most resolved version with colour.* It is **proposed**
  (``family.propose_master``) and **confirmed by the person**
  (``family.confirm_master`` writes ``tier: master``, ``master_kind: complete``
  and ``data.master_confirmed = {by, at}``). It is never forced, and **no
  master is a legitimate state**: «master not available: the head of the
  family is …» (a model received without its master, an excavation too large
  for a textured maximum geometry). It is «a father without authority»: it
  says where to start from to remake a higher version.
* *The densest geometry without colour is not a master*: it is a distribution
  for print (``family.mark_as_print``: ``tier: distribution``, ``use: print``).

**The density rule of the master** (signed by E.D.), one function,
``family.master_density(area_m2)``::

    density = min(10 000, 10 000 000 / area)   polygons per m²
    cap     10 000 000 polygons per piece
    floor   500 per m² (from 20 000 m²): beyond it, split into tiles

=========  ===========  ============  ==========================
area m²    regime       density /m²   piece
=========  ===========  ============  ==========================
999        full         10 000        9.99 M
1 000      full         10 000        10 M
2 000      descending   5 000         10 M
10 000     descending   1 000         10 M
20 000     descending   500           10 M
50 000     tiles        500           3 tiles of 8.3 M
=========  ===========  ============  ==========================

``family.density_check(polygons, area)`` says whether a version is within the
cap or must be split. The territory (landscape surveys, where these densities
are not reachable) is **not** implemented: the function says so beyond the
floor.

*Open question (to E.D.)*: do the masters of the whole survey sit on the
container, the tiles deriving from there? The format does not depend on the
answer: a derivation is an edge, and ``family_of`` follows a tile's chain to
wherever its root is.

Reference Nodes
~~~~~~~~~~~~~~~

**EpochNode (EP)**
   Temporal periods and chronological frameworks with start/end dates.

**GeoPositionNode (GEO)**
   Spatial reference systems and coordinates (EPSG, shifts).

**LinkNode (LINK)**
   External resource links.

**LicenseNode / EmbargoNode**
   Rights management and temporal access restrictions.

Edge Types and Relationships
-----------------------------

s3dgraphy uses **semantic edge types** that correspond to specific archaeological
relationships and CIDOC-CRM ontology mappings. In the GraphML representation, edge
types are encoded as visual line styles; during import, they are converted to their
semantic names.

.. _canonical-vs-reverse-edges-core:

Canonical, Reverse, and Symmetric Edges (v1.5.3+)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Since connections datamodel **v1.5.3**, every directed edge in s3dgraphy
is registered under a **single canonical name**. The reverse direction
has its own *display name* but is **not** a separate edge type — it is
computed on demand from the JSON datamodel via
:meth:`Edge.get_reverse_name`. Three categories exist:

**Canonical edges** (the registered name)
   :meth:`Graph.add_edge` requires the canonical name. Examples:
   ``is_after`` (canonical for the temporal sequence pair),
   ``cuts`` (canonical for the cuts/is_cut_by pair),
   ``has_property`` (canonical for the property attachment pair).

**Reverse edges** (a display name only)
   Returned by :meth:`Edge.get_reverse_name` for UI labels in node
   editors. Examples: ``is_before`` (reverse of ``is_after``),
   ``is_cut_by`` (reverse of ``cuts``), ``is_property_of`` (reverse of
   ``has_property``).

**Symmetric edges** (``reverse = None``)
   Direction is meaningless. The exporter emits a single arc with no
   implicit reverse. Set: ``bonded_to``, ``equals``, ``has_same_time``,
   ``contrasts_with``, ``generic_connection`` — plus ``is_bonded_to`` and
   ``is_physically_equal_to``, which are not relations of their own but
   older spellings of ``bonded_to`` and ``equals`` (``spelling_of`` in the
   datamodel: read, never written).

Why the schema change matters:

- The :class:`~s3dgraphy.exporter.unified_xlsx_exporter.UnifiedXLSXExporter`
  emits only the *canonical* direction (``overlies``, not
  ``is_overlain_by``) — the inverse is recovered at re-import, so the
  workbook stays deduplicated.
- Node editors (yEd, em-graph) label sockets with the appropriate verb
  by calling :meth:`Edge.get_reverse_name` — no re-implementation of
  the lookup table per editor.
- The ``PHYSICAL_STRATIGRAPHIC_TYPES`` family (``cuts``, ``fills``,
  ``overlies``, ``abuts``) follows the same convention; the reverses
  (``is_cut_by``, ``is_filled_by``, ``is_overlain_by``,
  ``is_abutted_by``) all map back to the canonical via the JSON
  datamodel.

The number of canonical edge types and of distinct reverse names is not
written out here: it moves with the datamodel and a copied figure goes
stale. See :doc:`generated-report` for the current counts, and
:ref:`canonical-reverse-edges` in the edges reference for the full
per-edge listing.

Migration from pre-1.5.3 code
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Pre-1.5.3 code that constructed reverse-direction edges directly
(``graph.add_edge(_, _, _, "is_before")``) will fail
:meth:`Graph.add_edge` validation. Migrate to the canonical
direction (``"is_after"``) and let the consumer call
:meth:`Edge.get_reverse_name` for UI labels.

Edge style mapping (GraphML)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In the GraphML representation:

.. list-table:: GraphML Line Style to Semantic Edge Type Mapping
   :header-rows: 1
   :widths: 25 25 50

   * - **GraphML Line Style**
     - **Semantic Edge Type**
     - **Meaning**
   * - solid line
     - ``is_after`` / ``is_before``
     - Chronological sequence between stratigraphic units
   * - double line
     - ``has_same_time``
     - Contemporaneous elements
   * - dotted line
     - ``changed_from``
     - Same object moved to another position (instance chain); between
       functional units, the chain of identities
   * - dashed line
     - ``has_data_provenance``
     - Provenance and documentation relationships
   * - dashed-dotted line
     - ``contrasts_with``
     - Conflicting hypotheses or mutually exclusive branches

Temporal Relationships
~~~~~~~~~~~~~~~~~~~~~~

**is_after / is_before**
   Chronological sequence between stratigraphic units. The canonical direction in the
   Extended Matrix is from more recent to more ancient (``is_after``).

**has_same_time**
   Two elements are contemporaneous -- they existed or were created at the same time.

**changed_from**
   Between two stratigraphic units, the dotted line says a **change of position in
   space** (connections 1.6.57, decision of E.D., 22 Nov 2026): the matter moved. It
   runs from the unit in the NEW position (US-b, or an RSF) to the unit in the original
   one -- often a USV/s or a USD, because that position is reconstructed -- and reads as
   its name: «RSF 120b changed from USV/s 120», the sense of ``is_after`` and of
   ``P123i_resulted_from`` (connections 1.6.80, MICRO-PT98, 22 Dec 2026: the note of
   22 Nov said the opposite). An arc drawn the other way is found by the epochs of birth
   and proposed for turning by ``s3dgraphy.functional_units.changed_from_reversed``
   (``turn_changed_from`` does it when the user asks) -- never converted in silence.
   When multiple nodes are connected by ``changed_from`` edges, they form an
   **instance chain** -- a navigable sequence documenting the biography of a single
   object through its positions.

   Example: a capital found on the ground today (SF), the same capital as a collapsed
   element in a previous epoch (USD), and the capital in its original Roman-era position
   (US) form a three-node instance chain; the capital walled up in a channel in the
   5th century is RSF 120b, ``changed_from`` its original position USV/s 120.

   **A change of function without displacement is not a changed_from.** The wall of
   the villa that becomes the curtain of the castle stays one unit, in the same place:
   it is a member (``is_in_functional_unit``) of the villa and of the castle, and each
   membership is an *instance* whose interval is computed -- the life of the unit ∩ the
   declared life of the functional unit (``s3dgraphy.functional_units.instances``).
   A change of *interpretation* between scholars («a wall for one, a terrace for the
   other») is neither: it stays in the paradata and the alternative readings.
   ``s3dgraphy.functional_units.changed_from_to_review`` lists, in graphs drawn before,
   the ``changed_from`` between units with no sign of displacement (no «b», no
   USV/USD/RSF original position) and proposes memberships instead -- a proposal, the
   user decides.

Containment Relationships
~~~~~~~~~~~~~~~~~~~~~~~~~

**is_part_of / has_part**
   Mereological (part--whole) relationships. A child node ``is_part_of`` a container
   node. The reverse ``has_part`` is automatically generated.

   Allowed sources: SF, VSF.
   Allowed targets: US, USD, VSF.

   In GraphML, containment is expressed through group nodes with specific background
   colours. See :ref:`containers` below.

Documentation Relationships
~~~~~~~~~~~~~~~~~~~~~~~~~~~

**has_data_provenance**
   Links interpretations to their evidence sources.

**extracted_from**
   Information derived from a specific document or source.

**combines**
   Synthesised from multiple sources via a CombinerNode.

**has_property**
   Associates a PropertyNode (material, colour, dating, etc.) with a stratigraphic node.

Group Relationships
~~~~~~~~~~~~~~~~~~~

**has_first_epoch / survive_in_epoch**
   Connect stratigraphic units to their temporal periods.

**is_in_activity / has_activity**
   Group related units under a common activity or event.

**has_timebranch / is_in_timebranch**
   Connect nodes to alternative interpretation branches.

**contrasts_with**
   Marks two time branches as mutually exclusive.

Representation Relationships
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

**has_representation_model**
   Links an epoch to its representation model (RM), and a document to the RM that
   comes from it. A stratigraphic unit is not linked to an RM: it is *visible in* a
   model (see :doc:`local-system`).

**has_visual_reference**
   Links a node to a visual reference (added in datamodel v1.5.4).

**has_semantic_shape**
   Links a node to a symbolic 3D shape.

.. _containers:

Container Group Nodes
---------------------

In the Extended Matrix, certain stratigraphic units can act as **containers** for
other elements. This expresses a mereological (part--whole) relationship: a Special
Find (SF) is physically contained within a wall (US), or fragments (SF) compose a
reconstructed whole (VSF).

**How it works in yEd:**

In the yEd graph editor, a container is represented as a **group node** with a
specific background colour. Child elements are placed visually inside the group.

.. list-table:: Container Group Node Colours
   :header-rows: 1
   :widths: 30 20 50

   * - **Container Type**
     - **Background Colour**
     - **Example**
   * - US (Stratigraphic Unit)
     - ``#9B3333`` (dark red)
     - A wall containing a reused capital (SF)
   * - USD (Documentary Strat. Unit)
     - ``#D86400`` (orange)
     - A documentary context containing an artefact (SF)
   * - VSF (Virtual Special Find)
     - ``#B19F61`` (gold)
     - A reconstructed roof containing tile fragments (SF)

**How it works in s3dgraphy:**

During GraphML import, the importer:

1. Detects group nodes with the recognised background colours
2. Creates a regular stratigraphic node of the appropriate type (not a GroupNode subclass)
3. Creates ``is_part_of`` edges from each child node to the container
4. The container retains all its normal stratigraphic relationships (epoch, activity, temporal edges)

The container is identified at query time by the presence of ``is_part_of`` / ``has_part``
edges, not by a special node class.

During GraphML export, container nodes are re-exported as group nodes with the correct
background colours, preserving the visual nesting in yEd.

Instance Chains
---------------

When the same physical object exists in different POSITIONS across the epochs -- each
position represented as a distinct stratigraphic unit -- the ``changed_from`` connector
links these instances into a navigable **instance chain**. A unit that stays where it
is, even when its function changes, is one node: it lives from its first epoch until an
action takes it away (a continuity, BR, or the newer unit that has ``changed_from`` it,
below), and its functions are memberships in functional units (connections 1.6.57).

``api.epoch_instances(graph, unit_id)`` reads the chain, oldest first. Since 28 December
2026 (MICRO-COL9) each record says two things apart: ``epochs``, the epochs the unit
**lives** in, computed by ``unit_life`` as EMStudio shows them, and ``written_epochs``,
those the edges say (``has_first_epoch``, ``survive_in_epoch``). Where the two differ
there may be something to clean: a survival written beyond the unit that took its place. A
survival written towards an epoch without dates is lived (MICRO-COL12, below). A unit with no birth epoch
has only what is written. The edges are never changed by this reading.

**No instance node, as a rule** (decision of E.D., 22 Nov 2026): the membership of a
unit in a functional unit, at any scale and also through the nested functional units,
already creates its presence in that epoch. An instance node is needed only when the
instance carries an assertion of its own. The instance of a unit in a functional unit
is that membership, with its interval computed (the life of the unit within the
declared life of the functional unit: ``functional_units.instances``) and never saved.

**The role of a pattern** (node datamodel 1.6.60, decision of E.D., 4 Dec 2026): a
functional unit -- a cultural *pattern* -- may say its role in ``data.pattern_role``, a
term of an OPEN controlled vocabulary that lives beside the scale and works like it (a
type on ``crm:P2_has_type``): ``exemplar`` (the pattern in one site, with its own
life) or ``type`` (the synthetic pattern, composite, built from several testimonies).
A role, not a class: there is no typology yet, and a term the vocabulary does not list
is kept as written. The drawing follows it (``em_visual_rules`` 1.6.51,
``node_styles.FunctionalUnitNodeGroup``: the circle, the border by the strength of the
source, a type with a double border, «?» when the content is not known). A unit may sit
in several patterns at once -- the patterns are a network, not a tree.

Since node datamodel 1.6.61 (MICRO-PT3, 6 Dec 2026) the vocabulary of the role is the
triad of E.D.'s notes beside the exemplar: ``type``, ``variety`` (a recognised
subdivision of a type) and ``variant`` (the deviation of one or few testimonies), each a
concept of em.ttl 1.6.33 (``em:PatternRoleVariety``, ``em:PatternRoleVariant``); it stays
open. The three are drawn with the double border, the inner line solid, dashed or dotted
(``em_visual_rules`` 1.6.52, ``role_modifiers.<role>.inner_style``). In a graph drawn by
its nodes a pattern is the same circle in a box that grows with its members
(``pattern.canvas_box``: ``max(2r, min_width)`` wide, ``2r + label_band`` high, the name
under the circle). Its icon, the «tessere» (three full units and an empty one, the one the
pattern makes one wait for), is ``JSON_config/src/2D/FunctionalUnitNodeGroup.svg``, found
by the type's name and replaceable by another file of that name.

Since node datamodel 1.6.62 (MICRO-PT6, 7 Dec 2026) the widest scale is ``region``, the
province that holds several towns (``em:FunctionalScaleRegion``, em.ttl 1.6.34); the
``territory`` stays one town with its land. Between two patterns four bonds are read by
``s3dgraphy.functional_relations``: containment, succession (``changed_from``), order in
time (``is_after``, ``has_same_time``) and comparison (no edge yet). When the patterns
have units the order and the contact are DERIVED from them -- A before B when some unit
of B is more recent than some unit of A and none the other way; shared units count for
neither -- and never written; when they have none the bond is DECLARED, with its source
(connections 1.6.63, ``attributes.source``). A declared bond the units confirm is
consolidated, one they contradict is a warning to verify. A pattern that declares no
life is answered the life of its sub-patterns and members as a PROPOSAL, never written.

A pattern has a **representation** in space (MICRO-PT7, 7 Dec 2026) -- never called a
proxy, which is the geometry of a unit of matter: from near a VOLUME (the hull of its
members' proxies over their heights), farther an AREAL (that hull flat), from afar a
POINT (its icon on its centroid, with its name). The form follows the share of the view
the pattern fills on the screen (visual rules 1.6.53, ``pattern.representation``). It is
DERIVED from the members' proxies, never written, or -- for a pattern with nothing to
derive it from, the City, the Province -- DECLARED as the quale ``footprint`` on the
pattern (qualia 1.6.23: a POLYGON or, for the pattern only, a POINT), with its source
in the ordinary chain; the declared one wins (``s3dgraphy.pattern_representation``).

Every pattern has a representation from afar (MICRO-PT8, 7 Dec 2026): with nothing
declared and no member with a geometry, its POINT is derived climbing up -- the
barycentre of the representations of its sub-patterns and members -- and drawn lighter
(visual rules 1.6.54); with nothing under it that has a geometry it has no point, and the
warnings say «pattern without a place». The way back works too: a feature of a GIS layer,
a sketch, a point become a new pattern whose declared representation they are, one or a
whole layer at once, the scale proposed from the size of the envelope. A fourth bond joins
two patterns: the COMPARISON, ``is_comparable_to`` (connections 1.6.64, symmetric, its
``role`` an open vocabulary), always declared; the source of a declared bond between
patterns leaves to RDF as an ``em:Assertion`` (em.ttl 1.6.35). The derived order is now
transitive (A covers X covers B: A after B, up to a depth), and a pair ordered both ways
is a cycle, an error with its paths. A GIS layer given as the source of a representation
is cited through its document (the one linked to the layer, else one promoted beside it):
a file is not a source, and ``extracted_from`` does not take one.

The urban step (MICRO-PT10, 7 Dec 2026): between the territory and the complex sits the
SETTLEMENT (IT «insediamento», node datamodel 1.6.63, em.ttl 1.6.36) -- the town, the
city, the village: the scale says the size, not the kind, and the territory becomes the
land of a settlement. A pattern is never inside itself: it may be put only inside a
pattern that is neither itself nor one of its descendants, by default a wider one
(``functional_units.nest_candidates``), and the library's nesting (``functional_units.nest``,
a pattern from a geometry, the proposals) refuses a cycle; a cycle already in a file is an
error of ``api.validate``, with its path. Every pattern says the STATUS of its
representation: declared (its own point or areal, with its source), derived (it leans on
its sub-patterns and members, which and how many: drawn as a frame around them, it does not
hide them) or none («pattern without a place»); the derived envelope takes in the places
of the sub-patterns, climbing up as the point does. Two declared areals -- the city and the
circuit of its walls -- give the inside and the outside (``pattern_representation.clip_areals``,
with shapely): new areals, the outside a polygon with a hole, citing the sources of both.

The chain is traversed transitively: if A ``changed_from`` B and B ``changed_from`` C,
then A, B, and C form a single instance chain representing the complete biography of
a physical object through time (each arc from the newer instance to the older one: in the Matrix the arrow goes down).

**Where the position of an instance is** (MICRO-COL5, decision of E.D., 27 Dec 2026;
connections 1.6.87). A unit that has another position in an epoch is another unit, tied to
the original by the dotted line: no other edge, type or field is needed. Its position is
the pose on its proxy: its ``geometry`` property reaches a ``SemanticShape`` that carries
**only** ``data.transform``. The geometry stays one, the property of one instance::

    US12b --changed_from--> US12
    US12  --has_property--> Property(geometry) --has_semantic_shape--> SemanticShape --has_linked_resource--> the .glb
    US12b --has_property--> Property(geometry) --has_semantic_shape--> SemanticShape(data.transform)

``api.epoch_instances`` gives the pose among the ``placements`` of US12b, leaves its
``geometry`` empty and says in ``geometry_from`` whose geometry is drawn there. The pose
applies to that geometry as its file gives it, in place of the transform US12's own shape
may have. A unit later given a geometry of its own stands where that geometry is. A shape
with only a pose is neither an empty geometry nor a missing proxy
(``s3dgraphy.geometry.proxy.is_pose_only``): the unit counts as drawn when an instance of
its chain has the geometry. The finds (SF, VSF, RSF, serVSF) keep their position on their
model, ``has_representation_model_sf``. No representation model is bound to a unit for its
position: an RM is the model of an epoch. ``unit → has_representation_model → RM`` with a
transform is read in older files and not rewritten.

**The newer unit closes the older** (MICRO-COL6, decision of E.D., 28 Dec 2026;
connections 1.6.88). «The newer unit behaves as the continuity node of the older»: when
US12b ``changed_from`` US12, US12 lives until US12b begins, and no BR has to be drawn. The
rule is computed (:mod:`s3dgraphy.unit_life`), nothing is written in the graph:

- US12 ends in the year US12b begins: its own date, else the start of its first epoch. The
  status is ``moved``, ``end_kind`` is ``successor``, ``end_origin`` is US12b. US12 lives in
  the epochs before the one US12b is born in, not in that one.
- Both are born in the same epoch: US12 keeps that epoch. If US12b has no date of its own,
  the year of the end is the limit of the epoch (``moved_undated``, ``epoch_limit``).
- A virtual unit, which would live only in its epoch, reaches the newer one.
- A continuity BEFORE the newer unit stands (the object was gone, and came back); one AFTER
  it does not count, and a warning says so (``continuity_after_changed_from``).
- From several units one: each ends with it. From one unit several: the first closes it.
- The rule is not applied, and a warning says so, when it is not known when the newer unit
  begins (``changed_from_undated``) or when it would begin before the older one
  (``changed_from_too_early``). A cycle, or an arrow declared reversed, closes nothing.

Units, finds and series follow it; a functional unit (FunctionalUnitNodeGroup) keeps the
rules it had. The chronology (rule ``successor``), the epochs of a unit, the life table, the
provenance and the cleaning of the redundant lanes all read this one rule. The shared cases
are in ``tests/fixtures/unit-successor-parity.json``.

**A survival towards an epoch without dates holds** (MICRO-COL12, decision of E.D., 28 Dec
2026, 17:04). No computation can place an epoch without dates, so a ``survive_in_epoch``
written towards it is the only word there is:

- the epoch is one the unit lives in, last in the list because where it falls is not known;
  the survival is neither contradicting nor redundant, and «Pulisci» leaves it;
- nobody wrote it: the unit is not said to be there;
- it is denied, and is then contradicting, only when the order of the epochs says so: the unit
  ended in the epoch it was born in; the newer unit is born in the epoch without dates, with no
  dated event between the two; the epoch does have a bound, its own end or the dates of its
  mother (``has_sub_epoch``), that puts it before the birth or after the end;
- where the order is not known, what is written holds, also for a unit that ended.

No date is made up and no edge is touched; between epochs with dates nothing changes. The
order of the lanes in a drawing is not in the graph and is not read; only the GraphML importer,
that has the sheet before it, uses it to leave out the survivals of its own default rule. The
shared cases are in ``tests/fixtures/undated-epochs-parity.json``.

**A stratigraphic event dates the passage** (MICRO-COL7, decisions of E.D., 28 Dec 2026;
node datamodel 1.6.101). A ceiling (VSF1), its fall (SE1), the collapse layer (USM1)::

    USM1 --is_after--> SE1 --is_after--> VSF1
    USM1 --changed_from--> VSF1

``changed_from`` says that the matter is the same, the event says when. With readable dates
on SE1 (its own ``absolute_time_start`` / ``absolute_time_end``; one alone counts for both):

- VSF1 ends when SE1 begins, USM1 is born when SE1 ends. ``end_kind`` is ``event``,
  ``end_origin`` the SE; ``end_event``, ``start_event`` and ``start_value`` hold the event and
  the birth; the chronology rule is ``event``. Between the two dates neither is there:
  ``api.unit_state(graph, unit, year)`` answers ``in_progress``, «in corso: <name of the SE>».
- An event ABOVE a unit does not destroy it: an earthquake is above many units that stand.
  A unit ends with the event only through ``changed_from``, or through a continuity (BR)
  linked to that SE by any edge; a date written on the BR wins. In every other case the event
  is a terminus: what is above begins no earlier than its end, what is below keeps its life.
- VSF1 is there until the event (MICRO-COL10): it lives in every epoch that begins before
  SE1 does, so also in the one SE1 falls in, though USM1 is born there. A ceiling destroyed in
  410 is seen in the epoch 300-600. When SE1 begins exactly with an epoch, VSF1 is not in that
  epoch. The same with a continuity (BR) linked to the SE. The epochs of a unit, the presence in
  an epoch, the life table and the provenance read this one rule; no edge is written.
- The date of an event that falls before the older unit begins, outside the epoch the newer is
  born in or outside the epoch of the BR is not used, and a warning says so
  (``event_outside_epoch``); so for an event that ends before it begins. A start written on the
  newer unit is kept (``event_and_own_start``). Nothing is corrected.
- An event without dates changes nothing; its epoch is not a date.

In RDF an event that produces a unit this way, dated or not, is also a
``crmarchaeo:A4_Stratigraphic_Genesis`` with ``crmarchaeo:AP7_produced`` the newer unit; the
older one takes ``AP8_disturbed`` when it is an A8, else ``crmsci:O18_altered``. The shared
cases are in ``tests/fixtures/event-passage-parity.json``.

**The simulation of an event** is a document (DocumentNode): the event reads its dynamics from
it, the ceiling the height it was laid at, by the ordinary chain unit → property → extractor →
document. The bodies that move are the shape of the event, ``SE --has_semantic_shape-->
SemanticShape`` with the animated ``.glb``: proxies, not a representation model. An object with
the name of a find (SF) is that fragment, any other a hypothesised piece that never becomes a
node: ``api.simulation_pieces(graph, event, glb)`` returns the pieces found, hypothesised and
still, the finds of the collapse layer that are missing, and the duration. The act is a DTC
process of kind ``simulation``, with engine, version, gravity, friction, seed, step, number of
pieces and duration; the ``.blend`` and the Alembic (``.abc``) are masters, the ``.glb`` the
distribution. The fragments stay SF inside the collapse layer, never RSF.

**Naming convention** (recommended but not enforced):

``{TYPE}{ID}-{LETTER}`` where the letter tells the instances apart: it is not
necessarily ordinal, the order is given by the epochs and by ``changed_from``. Example: ``SF5000-A`` (the capital on the ground today),
``USD5000-B`` (its collapse), ``USM5000-C`` (the capital in its Roman place).

The system relies solely on ``changed_from`` edges to identify chains, never on name parsing.

In the EM-tools Blender interface, instance chain members are marked with a three-dots
icon and can be filtered to show only the chain members.

Obliteration
------------

**What it is** (MICRO-LG6, E.D., 22 Nov 2026; it replaces the *visibility* of MICRO-LG4
and LG5). «Visible / buried» said of one unit in absolute is slippery: a foundation is
under the earth *by function*, and calling it «buried» while the villa is in use is true
and says nothing. What counts is the **obliteration**: something that was part of the
*perceivable* configuration of its time — the walking surface and what stood on it or
emerged from it — stops being so, while it goes on existing (the buried villa exists; the
ruin of a temple exists through the post-antique period). Obliteration is kept apart from
life (an obliterated unit is alive) and from conservation.

**A property that is normally not there.** It is a dated ``PropertyNode`` named
``obliteration`` (like ``use`` and ``phase``), its value ``obliterated`` or
``partially_obliterated``. One writes it only to say and annotate this. **Its absence
does not mean «in view»: it means nothing is said.** There is no value «exposed»: the
end of a window is the return to perception (an excavation, for instance).

**The diary.** The properties of a unit make its diary: windows whose ends are either an
absolute year with its scissor (``data.valid_from`` / ``valid_from_latest``,
``data.valid_to_earliest`` / ``valid_to``) or anchored to an epoch
(``data.valid_from_epoch``, ``data.valid_to_epoch``: the reference is saved, never the
dates). The **start is often doubtful**: ``data.valid_from_doubtful`` (node datamodel
1.6.54) says it fell somewhere between its earliest and its latest — anchored to an epoch,
at some point *inside* that epoch («obliterated at some point of the post-antique
period»: the scissor is the epoch and follows it); with a year only, *not before* that
year; with neither, *not known*. The paradata say the much there is to say: who states
it, on which source, and the doubts in the extractor's text.

**On the functional unit, inherited by the members.** It is declared preferably on the
functional unit (the villa, the temple, the ruin), also on a unit when needed. The
propagation of LG5 stays: a window declared on a container — a functional unit (and the
ones containing it), an activity, a time branch, every epoch the unit's life reaches —
is **inherited** by its members with its origin and its paradata; a window declared on
the member overrides it locally. The window reaches **every member alive in it**, whenever
the member comes into being (MICRO-LG8, rule of E.D.): **the layer that obliterates is not
inside the functional unit it obliterates** — the destruction layer, the earth that covers
the ruin, are not members of the ruin. The exclusion by date of MICRO-LG6 (*not reached*)
is gone; ``not_reached`` stays in the diary, always empty.

**No state derived from the stratigraphy.** The physical cover (``overlies``,
``fills`` and their reverse) is only a **hint of coherence**, information and never a
loud warning (``obliteration.obliteration_hints``): an obliteration declared where
nothing more recent covers (``declared_uncovered``); a unit covered for which nobody
declared anything (``covered_undeclared``) — neutral the units under the earth by
function: a fill, a unit covered by its own fill or by a unit of the same functional
unit; a member of a functional unit that covers (``overlies`` / ``fills``) other members
of the same unit and comes into being while the unit is declared obliterated
(``obliterating_member``: «the layer that obliterates is inside the unit it obliterates:
remove it?» — a question, never a correction). Time and
stratigraphy still do not mix (MICRO-LG5): ``is_after``, ``is_before`` and
``has_same_time`` are never a cover.

**Reading it.** ``s3dgraphy.obliteration.obliteration_windows(graph, unit)`` gives the
diary (``level`` own or inherited, ``inherited_from``, ``doubtful_start``, the
paradata), ``obliteration(graph, unit, horizon)`` the state on an horizon (``None`` when
nothing is said; ``uncertain`` when the change falls in the horizon only through a
scissor), ``perceivable_units(graph, horizon)`` the units alive minus the obliterated
ones — what the representation model of that horizon rests on;
``functional_units.presence`` gives ``members_obliterated`` and
``members_not_obliterated``; ``functional_units.coherence`` the conflicts (outside the
life, two declarations that disagree) and the hints. In RDF the property is a
``crm:E3_Condition_State`` the unit reaches by ``crm:P44_has_condition``, typed
``em:Obliterated`` / ``em:PartiallyObliterated`` (em.ttl 1.6.29), with its
``crm:P4_has_time-span``. EMStudio shows the diary in the Inspector, section
«Obliteration».

**Migration.** The ``visibility`` property came out with EMStudio dev.149. The em.json
loader reads it as an obliteration (``buried`` → ``obliterated``,
``partially_exposed`` → ``partially_obliterated``, ``exposed`` → no obliteration: the
property is dropped) with one migration warning; only ``obliteration`` is written. The
module ``s3dgraphy.visibility`` keeps deprecated aliases of its functions, to be removed.

Observation in a campaign
-------------------------

**What it is** (MICRO-LG7, E.D., 22 Nov 2026). «Observed in the campaign X, year Y» — a
documentary unit (USD) shown by the report of a campaign, or a unit closed by a BR that the
report still describes — is a **record of its own, independent of the epochs**: a dated
``PropertyNode`` named ``observation`` (``em_qualia_types`` 1.6.18), ``data.valid_from =
data.valid_to = Y``, its value the campaign, with its paradata — ``has_data_provenance`` →
an extractor (a person, or the rule of the importer, ``data.origin`` «derived») →
``extracted_from`` → the report. Until then it was a ``survive_in_epoch`` towards the
epoch containing the year (MICRO-LG3 / LG3b), not written when that epoch was already the
unit's: the bound of that year was lost.

**What it says.** Always a **lower bound of the end** of the unit's life: «it existed at
least until Y», whatever the epochs. ``Graph.chronology`` reads it as a *window* (rule
``observed``, the year itself, relation ``has_property``), never as a birth; a BR that
closes the unit before Y gives ``[chronology window]``
(``observation.observation_conflicts`` lists the same as data). The xlsx importer writes
it for the USD / serUSD and the real units closed by a BR cited by an *analytical*
document with a YEAR. In RDF the property is a ``crmsci:S4_Single_Observation`` the unit reaches
by ``crmsci:O8i_was_observed_by``, with its ``crm:P4_has_time-span``.

**Migration.** The em.json loader turns the old edges (``survive_in_epoch`` with
``attributes.rule`` «observed_in_campaign») into records — the year of the edge, else the
document's, else the record anchored to the epoch — with one warning
(``observation.migrate_observed_in_campaign``).

The proxy not drawn yet
-----------------------

**What it is** (MICRO-LG12, E.D., 23 Nov 2026). Many units have no 3D shape: nobody has
tried to draw them, or somebody chose not to. In both cases it is worth saying so, with the
little that is known and the places where the documents are — the unit is then ready for
**source-based modeling**. The datum is a ``PropertyNode`` named ``proxy_status`` of the
unit (``em_qualia_types`` 1.6.20): its value the state — ``not_yet_drawn`` (the
documentation is not enough), ``not_drawn_by_choice``, ``drawable`` (the sources are there,
the work is missing) —, ``data.placeholder`` the minimum description of the shape in words
(node datamodel 1.6.56), and its paradata as for every property. An extractor with
``data.source_strength`` (``certain`` · ``probable`` · ``to_verify``) is a **candidate
source**: «look, you may find the shape here» — ``extracted_from`` the document (a report,
a plan, the document of a survey), ``data.source_model`` a representation model inside it,
its description the note («in the 2015 survey the area is covered»), ``has_author`` who
proposes it. Several sources of one property may sit under a combiner, as EMStudio writes
them. It holds for every stratigraphic unit (real, documentary, virtual, special finds),
never for the continuity node.

**Drawn is read, not declared.** A unit whose ``geometry`` property reaches a semantic
shape *is* drawn (``proxy_status.has_proxy``); a placeholder left on it is a hint of
coherence (``declared_but_drawn``), never corrected. A ``proxies/<name>.glb`` beside the
em.json that the graph does not link is said too (``unlinked_file``).

**Scouting.** ``proxy_status.scout_deterministic`` proposes, for every unit without a
proxy, the documents its own extractors cite and the representation models of an epoch in
which the unit exists whose footprint meets the area of its physical neighbours (or cannot
be read here: a tileset, a .blend) — all ``to_verify``, each with its reason. The AI
scouting (``ai_context``, ``build_ai_prompt``, ``parse_ai_reply``) runs through the model
seam of the host (EMStudio's bridge, ``POST /proxy-status``): its proposals carry
``author_ai`` (model, date) and a reason. Nothing is written until a person accepts
(``accept_proposal``). No functional unit and no Landscape Graph is read.

**The list to draw.** ``proxy_status.to_draw``: the units without a proxy, the drawable
first, then by the weight of their candidate sources (certain 3, probable 2, to_verify 1),
then by their number; the units not drawn by choice apart. In RDF the property is a
``crm:E13_Attribute_Assignment`` (an assessment of our record of the unit, not a state of
the thing) the unit reaches by ``crm:P140i_was_attributed_by``, typed ``em:ProxyDrawn`` ·
``em:ProxyNotYetDrawn`` · ``em:ProxyNotDrawnByChoice`` · ``em:ProxyDrawable`` (em.ttl
1.6.30).

**A semantic shape, no document** (MICRO-PX1c, E.D., 23 Nov 2026; ``em_qualia_types``
1.6.21). A proxy can be drawn with no document behind it — a form that stands for the
unit, to be refined elsewhere (for example in Blender) from the sources. It is still a
proxy (the unit *is* drawn), and the tool that draws it declares ``proxy_status``
``to_refine`` (with a placeholder that says so): ``status`` gives ``state`` ``to_refine``,
``to_draw`` lists it apart (``to_refine``), no ``declared_but_drawn`` hint. It is declared,
never read: a proxy without paradata is not a semantic shape by itself (64 of the 65
proxies of TempluMare v11 name no document). RDF ``em:ProxyToRefine`` (em.ttl 1.6.31).
The other mode, a proxy *from a document*, is written by ``proxy_from_points`` with
``document_id``: the proxy as a whole ``extracted_from`` that document (one extractor
when no clicked point reads it); a point's annotation is its extractor's description.

Relations towards pyArchInit
----------------------------

**Time stays time** (MICRO-LG7, E.D., 22 Nov 2026). In the ``rapporti`` column of
pyArchInit a relation of time goes out as time, a physical one as physical; never the
first as the second (``s3dgraphy.rapporti``):

* ``is_after`` / ``is_before`` → ``>`` / ``<`` for every pair of units — the token of
  pyArchInit's own combobox. Until 1.6.0.dev138 an ``is_after`` between two US went out
  as «Copre» and came back as ``overlies``;
* an explicit physical relation (covers, cuts, fills, abuts, bonded to, same as) → its
  voice, for every pair of units, USV, SF and USD included;
* the paradata chain → ``>>`` / ``<<``; nothing else. What has no voice
  (``has_same_time``, ``changed_from``, ``contrasts_with``, activities, authors) is left out
  and counted (``serialize_rapporti_from_edges(..., report=)``), never written as a raw
  edge name.

The yEd pipeline reads the line style (a plain line is ``is_after``); the GraphML d13
fallback replaces only the physical relations; a voice ``parse_rapporti`` cannot read is
reported (``skipped=``). For data already exported, ``python -m s3dgraphy.rapporti_check
--db <pyArchInit.sqlite> --graph <origin em.json>`` reads both, read-only, and lists the
«Copre» that were an ``is_after`` (matched by ``node_uuid``); it corrects nothing.

Working Notes
-------------

*MICRO-COL8, decision of E.D., 28 December 2026, 10:27; nodes 1.6.102, connections 1.6.89.*

A note (``CommentNode``, ``node_type`` ``comment``, the Comment Node of the EM manual) is a text
written on the graph while it is being made: a doubt, a check to do, a correction to discuss.

- The text is the node's ``description``; ``data.state`` is ``open`` or ``resolved``, ``data.date``
  the day it was written. The name is normally empty: a list shows the first line of the text.
- ``is_about`` (``crm:P129_is_about``) ties it to what it speaks of: any node, epochs, groups and
  other notes included, one or more, or none. ``has_author`` says who wrote it.
- The position and the size of its box belong to the drawing: the layout of the em.json, the
  geometry of the GraphML. They are never in ``data``.

**A note is not a datum.** No calculation reads it: not the chronology, the life of the units, the
visibility, the paradata, the provenance, the counts, the coherence, the numbering, the cleaning.
``s3dgraphy.notes.without_notes(graph)`` is the graph those readers see. A new reader that goes
through all the nodes passes by it; ``tests/test_col8_le_note.py`` finds the readers by itself, asks
each one the same question with and without notes, and lists those that may differ.

**Removing a node does not remove its notes.** In a room the removed node leaves its trace and the
note lists it under ``removed``; ``Graph.remove_node`` leaves the note and a state warning
(``note_detached``). A note about a node moved to another graph of the study speaks of it across
graphs (``elsewhere``).

.. code-block:: python

   from s3dgraphy import api

   n = api.add_note(graph, "Is it a floor or a levelling?", ["US12", "epoch_2"], author="author_1")
   api.set_note_state(graph, n.node_id, "resolved")
   api.notes(graph, state="open")            # the list for warnings and tables
   api.write_notes(graph, "notes.xlsx")      # or .csv, the same columns

**In a GraphML** a yEd note (``UMLNoteNode``) and a yellow box (``#FFCC00``, ``#FFFF00``,
``#FFFF99``; rectangle or rounded rectangle, without the border of a unit) come in as open notes with
their text, size and place. A line between the note and a node, in either direction, is ``is_about``.
A note drawn inside a group is not a member of it: the group is only where it was drawn. A title or a
legend in a yellow box comes in as a note as well. A yellow node of another shape is left out with
its connections, as before 28 December 2026, and now a warning names it. The export writes the notes
back; state, date, author and the links yEd cannot draw (an epoch is a lane) travel in the graph-level
key ``_s3d_notes``. ``api.note_boxes(graph)`` gives size, and offset from the node beside.

**Where a note comes from** (MICRO-COL12; node datamodel 1.6.107) is ``data.imported_from``: ``file``,
the name of the GraphML and never its path, ``digest``, ``sha256:`` of its bytes, ``yed_id``, the id of
the note in it. Only an importer writes it; an editor shows it, and a note written in an editor has
none. Who hands the importer the text of a file says its name:
``api.graphml_to_graph(raw, filename="sheet.graphml")``; without it ``file`` is absent. A GraphML
written by s3dgraphy carries the first origin back. It is not written in RDF.

**The notes lost before 28 December 2026** come back into a study already open (MICRO-COL11)::

   python -m s3dgraphy.api recover-notes study.em.json sheet.graphml               # says what it would do
   python -m s3dgraphy.api recover-notes study.em.json sheet.graphml -o new.em.json

``api.plan_notes_recovery(doc, graphml)`` and ``api.recover_notes(doc, graphml)`` do the same on the
em.json document. It takes the notes of the GraphML and nothing else; nodes, edges, layout and header
stay as written, and the version of the file, if it has one, goes up by one. ``filename`` is the
name the notes will keep.

- A link is rebuilt only where the GraphML has the line and the node is found without doubt: by its id,
  else by type and name when one node only has them on each side. Otherwise the note comes in without
  that link, and ``not_linked`` gives the name looked for and why. An author the study does not have is
  said, not added.
- Run again it adds nothing. A note is known by its id, else by an identical text; edited, resolved or
  attached in the study, it stays as the study has it. A note both moved and rewritten in yEd is known
  only if yEd kept its ``EMID``.
- **A note deleted by hand does not come back**, also when all were (MICRO-COL12, decision of E.D.,
  28 Dec 2026, 17:04). The file keeps the ids of the notes already taken from a GraphML in
  ``imported_notes``, a list beside the graphs, outside the digest of the version; the importer and
  this command write it. A note of the list that the study no longer has is ``withheld``
  (``why_withheld`` ``taken_before``), and ``--include ID`` (or ``all``) takes it again. A note the list
  does not have was written in yEd later, and comes in. When nobody can tell, it is withheld
  (``not_known``): a study with notes taken before the list existed, or a list with ids the GraphML no
  longer has, because a note without an ``EMID``, moved in yEd, gets another id. A note removed in a
  room, that left its trace, never comes back.
- With fewer than one node in ten found in the study the file is refused as another study's;
  ``--graph ID`` takes its notes all the same, and says which graph when there are several.
- ``boxes`` in the plan (``--json``) is what ``note_boxes`` gives, with the ids of the study, also once
  the notes are in. Nothing is written in the layout.

**Whoever publishes decides.** RDF (both modes), the Heriverse JSON and the Zenodo deposit leave the
notes out unless ``include_notes=True``, one parameter with one default
(``s3dgraphy.dissemination.INCLUDE_NOTES``). For a deposit, ``api.deposit_copy`` writes the em.json
without them; until it is there the form lists the em.json under ``to_prepare``, not among the files.
The em.json, the rooms and the GraphML, where the work goes on, always keep them.

A note is not an ``AnnotationRegionNode``, which is the place on a source that a reading looked at.

Chronology Calculation
----------------------

s3dgraphy includes a built-in **chronology calculation engine** that infers absolute
date ranges for every stratigraphic node in the graph. The algorithm combines three
sources of temporal information:

1. **Absolute dates** from PropertyNodes (``absolute_time_start``,
   ``absolute_time_end``) connected via ``has_property`` edges
2. **Epoch membership** from ``has_first_epoch`` / ``survive_in_epoch`` edges, which
   provide fallback date ranges from EpochNode start/end values
3. **Stratigraphic relations** (``is_after`` / ``is_before``), which constrain the
   possible date range of each node through BFS propagation

The result is a pair of computed attributes on each node:

- ``CALCUL_START_T`` — the **Terminus Post Quem (TPQ)**: the earliest possible start
  date, constrained by predecessors
- ``CALCUL_END_T`` — the **Terminus Ante Quem (TAQ)**: the latest possible end date,
  constrained by successors. **What still exists stays** (MICRO-LG5, E.D., 22 Nov
  2026): a real unit that no continuity (BR) and no newer unit (``changed_from``)
  closes, with no end written, is still existing and reaches today — no TAQ shortens it (the elevation USV/s that collapses
  in its epoch leaves the foundation below it); its end stays open and a
  ``[chronology still existing]`` warning says the TAQ it did not take. The TAQ still
  bounds the units that end, and goes on through a still existing unit to them.

**Example:** If ``USV132`` is stratigraphically *after* ``VSF141``, and ``VSF141``
has ``absolute_time_start = 180``, then ``USV132``'s ``CALCUL_START_T`` will be at
least 180, because it cannot have been created before the unit it sits on top of.

**A dated stratigraphic event** (SE) keeps its own dates: it pushes its END as TPQ on what is
above it, and no TAQ of its own on what is below (MICRO-COL7).

This chronology data is used by EM-tools to:

- Colorize 3D models by temporal horizon in **Visual Manager**
- Filter stratigraphic lists by horizon time range in **Stratigraphy Manager**
- Synchronize RM (Representation Model) visibility with horizon ranges

CIDOC-CRM Mapping
------------------

s3dgraphy maintains compatibility with the CIDOC-CRM ontology for heritage data
interoperability. Each node type and edge type carries CIDOC-CRM mapping metadata,
including extensions:

.. list-table:: Key Edge Type CIDOC-CRM Mappings
   :header-rows: 1
   :widths: 25 35 40

   * - **Edge Type**
     - **CIDOC-CRM Property**
     - **Archaeological Meaning**
   * - is_before
     - P120_occurs_before
     - Chronological sequence of stratigraphic events
   * - has_same_time
     - P114_is_equal_in_time_to
     - Contemporary elements or features
   * - changed_from
     - P123i_resulted_from (the new instance resulted from the original)
     - Same object across epochs (instance chain)
   * - has_data_provenance
     - P70i_is_documented_in
     - Provenance and documentation relationships
   * - contrasts_with
     - P69_has_association_with
     - Mutually exclusive interpretations
   * - is_part_of
     - P46_is_composed_of
     - Mereological containment (part--whole)
   * - has_property
     - P2_has_type
     - Property attribution

For complete CIDOC-CRM mappings, see the connections datamodel JSON configuration
(:doc:`s3dgraphy_json_config`).

Integration with Extended Matrix Framework
------------------------------------------

s3dgraphy serves as the core library for the broader Extended Matrix ecosystem:

**EMtools for Blender**
   3D visualization and interactive annotation of stratigraphic units

**3D Survey Collection (3DSC)**
   High-quality 3D model preparation and metadata management

**ATON 3 Framework**
   Web-based archaeological visualization and data sharing

**Heriverse Platform**
   Virtual heritage experiences and public engagement

The library's design ensures seamless data flow between these tools while maintaining
scientific rigor and documentation standards.

Performance and Scalability
----------------------------

s3dgraphy is optimized for real-world archaeological projects:

**Graph Size Support**
   - **Small projects**: 100-500 nodes (single-season excavations)
   - **Medium projects**: 500-5,000 nodes (multi-season sites)
   - **Large projects**: 5,000+ nodes (major archaeological sites)

**Performance Optimization**
   - Indexed node and edge lookups via ``GraphIndices``
   - O(1) node lookup by ID, type, and name
   - Optimized graph traversal algorithms
   - Lazy index invalidation for batch operations
