Import and Export
=================

This document describes the import and export capabilities of s3dgraphy, the core Python library for managing Extended Matrix graphs.

.. note::
   s3dgraphy version 0.1.31 supports:

   - **Import**: GraphML, XLSX (with JSON mapping), SQLite/pyArchInit (with JSON mapping)
   - **Export**: JSON, GraphML

Files Written with an Extension
-------------------------------

A file never asks for an extension to be opened (MICRO-EXT1, 28 December 2026).
What this library does not know is kept and goes back to the file as it was; it
is said once, in the warnings of the load, with the extension that wrote it when
``header.profiles`` names it.

* **Nodes and edges of an unknown type** stay in the graph with their type:
  a generic ``Node`` whose ``data`` is the file's, an ``Edge`` with its
  ``edge_type``. ``Graph.add_edge(..., keep_unknown=True)`` is how whoever reads
  or copies an edge keeps it; without it an unknown type is an error or a
  ``generic_connection``, as before, so that a typo is still caught.
* **Unknown keys** of a graph, a node or an edge are in the ``foreign``
  attribute of the object; those of the file in ``Container.foreign``, the
  members that cannot be read in ``Container.unread_members``.
* ``Container.unknown.as_dict()`` counts what was met, for a panel that lists it.
* **In a room** an ``add_node`` carries the whole node; an ``add_edge`` carries
  the unknown keys of its edge in ``extra``.

A graph read alone (``load_emjson`` on a container) cannot hold the sections of
the file: use ``load_container``. GraphML, XLSX, RDF and the Heriverse JSON do
not carry the types of an extension: the em.json is the file to keep, and the
report of the export says what stayed behind (below).

An entry of ``header.profiles`` also carries the ``prefix`` of the package when it
is known here, so that a reader without it can say who wrote those types.

An extension brings vocabularies, property types, readers, gestures and
computations, and writes its result with the nodes and edges of the datamodel;
types of its own are allowed by the format and discouraged (em.json
specification, Editor's Draft 1.2, §6).

Reconciling the Generic Connections
-----------------------------------

Since MICRO-GEN1 (28 December 2026). A ``generic_connection`` is a **waiting state**: somebody
drew a line, and its meaning is not said yet. It has no sign of its own in the language. At the
opening, a file with some says it in one sentence, *1492 connections to reconcile, 71
decisions*; ``graph.warning_records`` keeps the record of each group and of each refused connection.

``api.to_reconcile(graph)`` lists the **decisions**, not the edges: one for every group without a
role, whatever the number of its members, and one for every pair of node types joined by the
same yEd line. Each says why it waits (``reason``, ``why``), the type that was asked, if any,
and only the types the rules admit for all of its connections. ``proposal`` is there **only when
one answer alone is possible**; a group never has one.

``api.reconcile(graph, answers)`` applies the answers of a person in one step;
``api.undo_reconcile`` takes them back. The ids of the nodes do not change, and either all the
answers hold or nothing is touched (``ReconcileError`` says which one does not).

.. code-block:: python

   from s3dgraphy import api

   for d in api.to_reconcile(graph)["decisions"]:
       print(d["key"], d["count"], d["why"], d["proposal"])

   done = api.reconcile(graph, [
       {"key": "group:<id>", "answer": "role", "role": "ActivityNodeGroup"},
       {"key": "group:<id>", "answer": "layout_group"},
       {"key": "connection:<...>", "answer": "type", "edge_type": "is_after"},
   ])
   api.undo_reconcile(graph, done)

===============  ==========  ==================================================================
Answer           For         What it does
===============  ==========  ==================================================================
``type``         connection  gives ``edge_type`` to the connections
``role``         group       the group becomes an activity, a paradata group, …; its members get
                             the membership edge of the role, and the lines that touch it and
                             remember their type get it back when the rules admit it
``layout_group`` group       the group only arranged the drawing: it leaves the graph with its
                             generic edges, and its name and members go to the layout (see
                             below). Refused while anything else touches it
``dissolve``     group       the group goes and nothing of it is kept; refused in the same case
``drop``         connection  takes the connections away
``leave``        both        as it is, and not asked again (``data.left_generic`` of the graph)
``ask``          both        takes back a ``leave``
===============  ==========  ==================================================================

*Layout group* and *it is an activity* are answers on the same footing, and nothing chooses
between them. In a room, ``done.ops()`` and ``done.inverse_ops()`` are the operations of the
two directions; what is left as it is has no operation yet, and travels in the file only. The
layout groups have none either, like every position: ``done.layout_groups`` has them.

**What yEd drew stays.** The GraphML importer keeps the line it could not interpret in one edge
attribute, ``yed_line`` (type, width, colour, arrows, label), which nobody else writes (a line
with a label keeps it whatever its type, see below). The
GraphML exporter draws the edge again with that line and signs it in a key of the file,
``_s3d_generic``; read again it is generic, and never ``is_after``, unless the style of the line
was changed in yEd meanwhile: then the drawing counts. Groups without a role, nodes without a
type and generic edges that GraphML cannot draw are in ``_s3d_to_reconcile``. A GraphML without
these keys is read as before. A connection whose end GraphML does not write is not carried, and
the export report counts it.

Layout Groups
-------------

Since MICRO-LAY1 (29 December 2026). A **layout group** keeps some nodes together on the screen
and **states nothing**. It is not a node and it has no edge: it is in the layout of its graph,
and a reader that ignores it loses no knowledge.

.. code-block:: json

   "layout": {"groups": [{"id": "<id>", "name": "BLOCCHI", "members": ["<node id>"],
                          "parent": "<id of another layout group>"}]}

``parent`` is optional. The box of the group is in ``layout.positions`` under its id, closed or
open in ``folded_groups``, the places inside it in ``group_spaces``, as for every other group.
A node is in **one** layout group, and can be in an activity at the same time. A node that is
removed leaves its group; a group can be empty. Chronology, epochs, validation, counts and RDF
do not look at it, and changing it does not make a new version of the file.

.. code-block:: python

   group = api.create_layout_group(graph, "BLOCCHI", ["sf1", "sf2"])
   api.add_to_layout_group(graph, group["id"], ["sf3"])       # refused if sf3 is in another,
   api.add_to_layout_group(graph, group["id"], ["sf3"], move=True)      # unless it moves
   api.remove_from_layout_group(graph, group["id"], ["sf1"])
   api.rename_layout_group(graph, group["id"], "Blocks")
   api.set_layout_group_parent(graph, group["id"], None)
   done = api.layout_group_to_activity(graph, group["id"])    # «it is an activity»
   api.undo_reconcile(graph, done)
   api.dissolve_layout_group(graph, group["id"])              # the nodes stay

In memory the groups are ``graph.layout_groups``, and win over the ``groups`` of the layout that
is passed at the writing. A graph that is merged or gathered into another brings its groups.

**GraphML.** A layout group leaves as a grey yEd folder with a dotted border, and the key of the
file ``_s3d_layout_groups`` is its sign. A member that an activity or a container already holds
is drawn there and is in the key alone; a group with nobody to draw has no folder. Read again,
the drawing counts: who was put in the folder in yEd is a member, who was taken out is not, a
folder taken away is a group dissolved, and a folder that a line touches is a group to
reconcile. A yEd group without a role in a file without the key is to reconcile, as before.
``GraphMLPatcher`` writes the key and adds no folder. A release up to 1.6.0.dev251 reads the
folder as a group without a role.

**Other exports.** RDF, the Heriverse json and xlsx do not carry them, and the export report
counts them among what is left out by choice.

What Is Written on a yEd Line
-----------------------------

Since MICRO-LAB1 (29 December 2026). The GraphML importer reads the **label** of a line before
its style. When the label says a relation that ``s3dgraphy.rapporti`` knows, in any of its
languages, the edge is that relation, from the source of the line to its target: *si lega a* is
``bonded_to``, *copre* ``overlies``. The EM palette draws *si lega a* as a plain line without
arrows; by the style alone it was read as ``is_after``, a chronology nobody had stated.

* When label and style **do not agree** (a dotted line or an arrow with *si lega a*, an arrow
  with *coperto da*) the label is followed, and a warning gives the two readings. A plain line
  without arrows orders nothing, and agrees with *si lega a*.
* A label nobody knows changes nothing. Any label stays on its edge, in ``yed_line``, and the
  exporter writes it on the line again. An order that the exporter draws from the other end has
  no label on the line, where it would say the opposite; the side channel keeps it.
* When the rules do not admit the relation between the two nodes, the connection is generic and
  ``api.to_reconcile`` lists it with that relation as ``requested``. It takes it by itself when
  a group gets a role that admits it.
* A line that touches a note is the note's, whatever its label.

An em.json converted before is **not corrected by itself**. With its GraphML at hand,
``api.yed_label_plan`` lists the edges that came in by the style against the label, and changes
nothing; ``api.apply_yed_label_plan`` applies the plan, or the edges chosen; an edge that a
person has given another type since, or stated as their own, is in ``kept`` and is not touched.

.. code-block:: python

   plan = api.yed_label_plan(graph, open("study.graphml", "rb").read())
   print(plan["counts"])
   done = api.apply_yed_label_plan(graph, plan)      # or edges=[...]
   api.undo_reconcile(graph, done)

The plan does not write the epochs again: a unit that a ``changed_from`` had closed keeps the
survivals it has in the file, while a new import of the GraphML gives it the default ones.

Nothing Is Lost in Silence
--------------------------

Since MICRO-EXT2 (28 December 2026).

**A relation the rules do not admit** between its two nodes is kept as a
``generic_connection`` and remembers its type in the edge attribute
``requested_edge_type``. When the datamodel that reads the file admits it, the
type comes back and the attribute goes. The load says it in one sentence for the
whole file, with the count by type. A name that is no edge type of the language is a
typo, or an extension's type (above): it is not remembered this way.

**A broken reference is set aside.** An edge with an end that is not in its graph,
or without a type, a node without an id or a type, a link without its source, a
second, different node or edge under an id already taken: none can stand in a
graph, and all stay in the file, as written, in a section of its own:

.. code-block:: json

   "set_aside": {"<graph id>": {"nodes": [], "edges": [], "links": []}}

It is outside the graphs, every computation, every export and the digest of the
version. In memory it is ``graph.set_aside``, there only when there is something, and
follows the graph in a merge or a move (:mod:`s3dgraphy.aside`). **Nothing goes back
by itself**, not even when the missing end is there again: ``s3dgraphy.repair``
lists the items and proposes the cure (``graph.set_aside_node``, ``_edge``,
``_link``).

**The notes already taken.** ``imported_notes``, beside ``set_aside``, lists the ids of the
working notes read from a GraphML, those deleted since included, so that
``recover-notes`` does not bring them back (MICRO-COL12). In memory it is
``graph.imported_notes`` and ``Container.imported_notes``; a merge joins the two lists.
From dev251 on, a version that does not know it keeps it.

**Every export says what it did not carry.** The exporters fill the same
:class:`~s3dgraphy.exporter.report.ExportReport`:

.. code-block:: python

   from s3dgraphy import api
   xml, report = api.graph_to_graphml_with_report(graph)
   ttl, report = api.project_ttl_with_report(graph)
   report = export_to_json("scene.json", ["my_graph"])      # Heriverse
   exporter = UnifiedXLSXExporter(graph)
   exporter.write("em_data.xlsx")
   report = exporter.report                                  # as on every exporter

   print(report.sentence())
   # Not carried by GraphML: 2 nodes of type 'stat:volto', 1 edge of type 'stat:tocca'.
   report.as_dict()     # format, not_carried, without_type, by_choice, set_aside,
                        # axis_order_unknown (RDF, see Coordinates in RDF)

``not_carried`` is a loss; ``without_type`` leaves with its name and not with its type
(a type unknown to RDF, a relation yEd has no line for); ``by_choice`` is not a loss: the working notes, the deleted,
the AI texts no person verified, what may only be studied, what a GraphML leaves to its
auxiliary files. ``graph_to_graphml`` and
the other functions return what they always did. The report counts nodes and edges,
not the single fields of a node. A relation a format says in its own way (a nesting
in yEd, the order reduced to the minimum) is carried.

Import System
-------------

s3dgraphy provides a flexible import system that can read data from multiple formats and convert them into the Extended Matrix graph structure.

GraphML Import
~~~~~~~~~~~~~~

GraphML is the primary interchange format for Extended Matrix graphs. The GraphML importer reads graph structure, nodes, edges, and attributes.

Basic GraphML Import
^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

   from s3dgraphy.importer import GraphMLImporter
   from s3dgraphy import Graph
   
   # Create a new graph
   graph = Graph("pompeii_excavation")
   
   # Create importer and parse GraphML file
   importer = GraphMLImporter("excavation_data.graphml")
   graph = importer.parse()
   
   # Check import results
   print(f"Imported {len(graph.nodes)} nodes")
   print(f"Imported {len(graph.edges)} edges")
   
   # Check for warnings
   if graph.warnings:
       print("\nImport warnings:")
       for warning in graph.warnings:
           print(f"  - {warning}")

GraphML Import Features
^^^^^^^^^^^^^^^^^^^^^^^

The GraphML importer includes:

- **Automatic node type detection** from GraphML attributes and visual properties
- **Edge type mapping** from visual line styles to semantic types:

  - solid line → ``is_after`` / ``is_before``
  - double line → ``has_same_time``
  - dotted line → ``changed_from``
  - dashed line → ``has_data_provenance``
  - dashed-dotted line → ``contrasts_with``

- **Container group node support**: group nodes with specific background colours are converted to regular stratigraphic nodes with ``is_part_of`` edges:

  - ``#9B3333`` (dark red) → US container
  - ``#D86400`` (orange) → USD container
  - ``#B19F61`` (gold) → VSF container

- **Working notes**: yEd notes and yellow boxes (``#FFCC00``, ``#FFFF00``, ``#FFFF99``) come in as ``CommentNode`` with their text, size, place and links; a yellow node of another shape is left out, with a warning (see *Working Notes* in :doc:`s3dgraphy_core_concepts`)
- **Attribute preservation** for all node and edge properties
- **Warning system** for incomplete or malformed data
- **Support for multilingual content** (name, description fields)
- **Placeholder date detection** (XX values) with warnings

.. code-block:: python

   # Import with detailed validation
   importer = GraphMLImporter("site_data.graphml")
   graph = importer.parse()
   
   # Validate imported data
   print("\n=== Import Summary ===")
   print(f"Total nodes: {len(graph.nodes)}")
   print(f"Total edges: {len(graph.edges)}")
   
   # Count nodes by type
   from collections import Counter
   node_types = Counter(node.node_type for node in graph.nodes)
   print("\nNodes by type:")
   for node_type, count in node_types.items():
       print(f"  {node_type}: {count}")
   
   # Count edges by type
   edge_types = Counter(edge.edge_type for edge in graph.edges)
   print("\nEdges by type:")
   for edge_type, count in edge_types.items():
       print(f"  {edge_type}: {count}")

UUID Slipback System
^^^^^^^^^^^^^^^^^^^^

The GraphML importer implements a **slipback mechanism** that automatically writes UUIDs back to the source GraphML file after import. This enables persistent identity across multiple edit-import cycles.

**How it works:**

1. **First import**: Parser generates UUIDs for all nodes and edges
2. **Slipback**: UUIDs are immediately written to custom ``EMID`` fields in the GraphML file
3. **Subsequent imports**: Parser reuses existing EMIDs instead of generating new UUIDs
4. **Edit cycle**: Users can edit the GraphML in yEd and reimport while preserving node/edge identity

**Custom fields:**

- ``EMID`` (Extended Matrix ID): Stores the UUID for nodes and edges
- ``URI`` (Uniform Resource Identifier): Reserved for future linking capabilities

.. code-block:: python

   from s3dgraphy.importer import GraphMLImporter

   # First import - generates and writes UUIDs
   importer = GraphMLImporter("site_data.graphml")
   graph = importer.parse()
   # Console output: "Generated new UUID: abc123... for node n1"
   # Console output: "[GraphML Slipback] SUCCESS: Updated 50 nodes and 30 edges"

   # Edit the GraphML file in yEd (rename nodes, add edges, etc.)
   # ...

   # Second import - reuses existing UUIDs
   importer2 = GraphMLImporter("site_data.graphml")
   graph2 = importer2.parse()
   # Console output: "Reusing existing EMID as node ID: abc123... for node n1"

**Duplicate EMID validation:**

The system includes automatic detection of duplicate EMIDs, which can occur when duplicating nodes in yEd (Ctrl+D):

.. code-block:: text

   [GraphML Parser] Reusing existing EMID as node ID: aaaa-bbbb-cccc for node n1
   ⚠️  WARNING: Duplicate EMID detected! EMID aaaa-bbbb-cccc... is already used.
      This usually happens when duplicating nodes in yEd (Ctrl+D).
      Generating NEW UUID for node n2 to avoid conflicts.

When a duplicate is detected:

- The **first occurrence** (by document order) keeps the original EMID
- The **second occurrence** receives a new UUID
- A warning message alerts the user
- The GraphML file is updated via slipback with the new UUID

.. note::
   The system cannot distinguish which node is the "original" vs "duplicated" -
   it only knows that two nodes have the same EMID. The first node encountered
   in the GraphML file (document order) is considered the original.

**Current limitations:**

1. **Edge recreation**: When you delete and recreate an edge in yEd, yEd does NOT preserve the EMID field. The recreated edge will receive a new UUID, losing its history.

2. **No semantic awareness**: The system uses document order, not semantic information (e.g., node names like "USM100" vs "USM101") to identify duplicates.

3. **yEd ID reuse**: When adding new nodes in yEd, yEd may reuse GraphML node IDs (like ``n5``) from deleted nodes, which can cause confusion (though UUIDs remain unique).

**Recommended workflows:**

.. list-table::
   :header-rows: 1
   :widths: 30 30 40

   * - Operation
     - Safe in yEd?
     - Notes
   * - Rename nodes
     - ✓ Yes
     - EMID preserved
   * - Add/remove nodes
     - ✓ Yes
     - New nodes get new UUIDs
   * - Add/remove edges
     - ✓ Yes
     - New edges get new UUIDs
   * - Duplicate nodes (Ctrl+D)
     - ⚠ Caution
     - Auto-detected, new UUID generated
   * - Recreate edges
     - ✗ No
     - Loses edge history (new UUID)
   * - Modify node properties
     - ✓ Yes
     - EMID preserved

For advanced editing scenarios (especially edge recreation), consider developing a custom Extended Matrix editor that properly manages EMID fields.

XLSX Import with JSON Mapping
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

s3dgraphy can import data from Excel files using JSON mapping configurations. This is useful for importing structured archaeological data from spreadsheets.

Mapped XLSX Import
^^^^^^^^^^^^^^^^^^

.. code-block:: python

   from s3dgraphy.importer import MappedXLSXImporter
   from s3dgraphy import Graph
   
   # Create graph
   graph = Graph("xlsx_import")
   
   # Create importer with mapping file
   importer = MappedXLSXImporter(
       filepath="stratigraphic_units.xlsx",
       mapping_name="emdb_basic",  # Name of mapping in registry
       graph=graph
   )
   
   # Parse and import
   graph = importer.parse()
   
   print(f"Imported {len(graph.nodes)} nodes from XLSX")
   
   # Display any warnings
   importer.display_warnings()

Mapping System
^^^^^^^^^^^^^^

The mapping system uses JSON configuration files to define how Excel columns map to graph node attributes.

**Mapping file structure:**

.. code-block:: json

   {
       "mapping_name": "emdb_basic",
       "description": "Basic EMdb format for stratigraphic units",
       "version": "1.0",
       "format_type": "xlsx",
       "table_settings": {
           "sheet_name": "US",
           "header_row": 0
       },
       "column_mappings": {
           "US": {
               "is_id": true,
               "required": true,
               "node_attribute": "node_id"
           },
           "Definition": {
               "node_attribute": "description"
           },
           "Chronology": {
               "node_attribute": "dating"
           },
           "Material": {
               "node_attribute": "material"
           }
       },
       "node_settings": {
           "default_node_type": "US"
       }
   }

**How column matching works:**

1. Column names are normalized (uppercase, underscores replace spaces/dashes)
2. JSON mapping columns are matched to Excel columns after normalization
3. Unmatched columns generate warnings but don't stop import
4. At minimum, the ID column must be found

.. code-block:: python

   # Example: Excel has columns "US Number", "Description", "Date"
   # Mapping has "US", "Definition", "Chronology"
   # After normalization: "US_NUMBER", "DESCRIPTION", "DATE"
   # Matches: "US" -> "US_NUMBER" ✓, "Definition" -> "DESCRIPTION" ✓
   # No match: "Chronology" (generates warning)

Custom Mapping Creation
^^^^^^^^^^^^^^^^^^^^^^^

You can create custom mapping files for your specific data formats:

.. code-block:: python

   # Custom mapping for site-specific format
   custom_mapping = {
       "mapping_name": "mysite_format",
       "description": "Custom format for My Excavation Site",
       "version": "1.0",
       "format_type": "xlsx",
       "table_settings": {
           "sheet_name": "Stratigraphic Units",
           "header_row": 0
       },
       "column_mappings": {
           "Unit_ID": {
               "is_id": true,
               "required": true,
               "node_attribute": "node_id"
           },
           "Unit_Type": {
               "node_attribute": "node_type",
               "required": true
           },
           "Description_English": {
               "node_attribute": "description"
           },
           "Excavation_Area": {
               "node_attribute": "area"
           },
           "Excavator_Name": {
               "node_attribute": "excavator"
           }
       },
       "node_settings": {
           "default_node_type": "US",
           "create_properties": true
       }
   }
   
   # Save to JSON file
   import json
   with open('mappings/mysite_format.json', 'w') as f:
       json.dump(custom_mapping, f, indent=2)
   
   # Register and use
   from s3dgraphy.mappings import mapping_registry
   mapping_registry.register_mapping('mysite_format', custom_mapping)

SQLite/pyArchInit Import
~~~~~~~~~~~~~~~~~~~~~~~~~

s3dgraphy can import data from SQLite databases, with specialized support for pyArchInit database format.

PyArchInit Database Import
^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

   from s3dgraphy.importer import PyArchInitImporter
   from s3dgraphy import Graph
   
   # Create graph
   graph = Graph("pyarchinit_import")
   
   # Create importer with mapping
   importer = PyArchInitImporter(
       filepath="excavation.db",
       mapping_name="pyarchinit_us_table",  # Predefined mapping
       graph=graph
   )
   
   # Parse database
   graph = importer.parse()
   
   print(f"Imported {len(graph.nodes)} nodes from database")
   importer.display_warnings()

PyArchInit mapping example:

.. code-block:: json

   {
       "mapping_name": "pyarchinit_us_table",
       "description": "PyArchInit US table mapping",
       "version": "1.0",
       "format_type": "sqlite",
       "table_settings": {
           "table_name": "us_table",
           "id_column": "sito||'_'||area||'_'||us"
       },
       "column_mappings": {
           "sito": {
               "node_attribute": "site"
           },
           "area": {
               "node_attribute": "area"
           },
           "us": {
               "is_id": true,
               "node_attribute": "node_id"
           },
           "descrizione": {
               "node_attribute": "description"
           },
           "interpretazione": {
               "node_attribute": "interpretation"
           }
       },
       "node_settings": {
           "default_node_type": "US",
           "id_format": "{site}_{area}_{us}"
       }
   }

Import Factory Function
~~~~~~~~~~~~~~~~~~~~~~~~

The ``create_importer`` factory function provides a unified interface for all import formats:

.. code-block:: python

   from s3dgraphy.importer import create_importer
   from s3dgraphy import Graph
   
   # GraphML import
   importer = create_importer(
       filepath='data.graphml',
       format_type='graphml'
   )
   
   # XLSX import with mapping
   importer = create_importer(
       filepath='data.xlsx',
       format_type='xlsx',
       mapping_name='emdb_basic'
   )
   
   # SQLite import
   importer = create_importer(
       filepath='excavation.db',
       format_type='sqlite',
       mapping_name='pyarchinit_us_table'
   )
   
   # Parse with any importer
   graph = importer.parse()

Export System
-------------

JSON Export
~~~~~~~~~~~

s3dgraphy exports graphs to JSON format, which is used for web visualization platforms like Heriverse and ATON.

Basic JSON Export
^^^^^^^^^^^^^^^^^

.. code-block:: python

   from s3dgraphy.exporter import JSONExporter
   from s3dgraphy import get_graph
   
   # Get graph to export
   graph = get_graph("pompeii_excavation")
   
   # Create exporter
   exporter = JSONExporter("output/project.json")
   
   # Export single graph
   exporter.export_graphs([graph.graph_id])
   
   print(f"Exported graph to project.json")

Export All Graphs
^^^^^^^^^^^^^^^^^

.. code-block:: python

   from s3dgraphy.exporter import JSONExporter
   from s3dgraphy import get_all_graph_ids
   
   # Export all loaded graphs
   exporter = JSONExporter("output/all_graphs.json")
   exporter.export_graphs()  # No arguments = export all
   
   # Or specify multiple graphs
   graph_ids = get_all_graph_ids()
   exporter.export_graphs(graph_ids)

JSON Export Structure
^^^^^^^^^^^^^^^^^^^^^

The exported JSON has this structure:

.. code-block:: json

   {
       "version": "1.5",
       "graphs": {
           "pompeii_house_vii": {
               "name": "House VII Excavation",
               "description": "2024 excavation campaign",
               "defaults": {
                   "license": "CC-BY-NC-ND",
                   "authors": ["AUTH.001", "AUTH.002"],
                   "embargo_until": null,
                   "panorama": "panorama/defsky.jpg"
               },
               "nodes": {
                   "US": [
                       {
                           "type": "US",
                           "name": "US001",
                           "description": "Mosaic floor",
                           "data": {
                               "material": "tesserae",
                               "dating": "1st century CE"
                           }
                       }
                   ],
                   "DOC": [
                       {
                           "type": "DOC",
                           "name": "DOC001",
                           "description": "Floor photograph",
                           "data": {}
                       }
                   ]
               },
               "edges": {
                   "is_before": [
                       {
                           "id": "edge_001",
                           "from": "US002",
                           "to": "US001"
                       }
                   ],
                   "has_documentation": [
                       {
                           "id": "edge_002",
                           "from": "US001",
                           "to": "DOC001"
                       }
                   ]
               }
           }
       }
   }

Convenience Export Function
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

.. code-block:: python

   from s3dgraphy.exporter import export_to_json
   
   # Simple one-line export
   export_to_json("output/graphs.json")  # Exports all graphs
   
   # Export specific graphs
   export_to_json("output/subset.json", ["graph_1", "graph_2"])

Usage in EM-tools Heriverse Exporter
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

This is a real-world example of how s3dgraphy's JSONExporter is used in EM-tools for Blender to export projects to Heriverse format:

.. code-block:: python

   # From EM-tools exporter_heriverse.py
   
   from s3dgraphy.exporter.json_exporter import JSONExporter
   from s3dgraphy import get_graph, get_all_graph_ids
   
   def export_heriverse_project(context):
       """Export complete Heriverse project with 3D models and graph data"""
       
       # Step 1: Update graph with current Blender scene data
       # This syncs any changes made in Blender back to the graph
       update_graph_with_scene_data(update_all_graphs=True, context=context)
       
       # Step 2: Export JSON using JSONExporter
       json_path = os.path.join(project_path, "project.json")
       print(f"Exporting JSON to: {json_path}")
       
       # Create exporter
       exporter = JSONExporter(json_path)
       
       # Export all graphs (or only publishable ones)
       exporter.export_graphs()
       
       print("JSON export completed successfully")
       
       # The exported JSON is then used by Heriverse web platform
       # to display the 3D models with their graph relationships

**Complete Heriverse export workflow:**

1. User works in Blender with 3D models and EM graph
2. Models are linked to graph nodes (US, USV, DOC, etc.)
3. Export operator exports:
   
   - 3D models (glTF format) to ``/models`` folder
   - Proxy models to ``/proxies`` folder
   - Documentation files to ``/dosco`` folder
   - **Graph data via JSONExporter** to ``project.json``

4. Heriverse platform reads ``project.json`` to:
   
   - Display graph structure
   - Link 3D models to nodes
   - Show temporal relationships (epochs)
   - Display paradata chains
   - Manage documentation

Import/Export Best Practices
-----------------------------

Data Validation
~~~~~~~~~~~~~~~

Always validate imported data:

.. code-block:: python

   def validate_import(graph):
       """Validate imported graph data"""
       issues = []
       
       # Check for orphaned nodes
       node_ids = {n.node_id for n in graph.nodes}
       for edge in graph.edges:
           if edge.edge_source not in node_ids:
               issues.append(f"Edge {edge.edge_id} references missing source {edge.edge_source}")
           if edge.edge_target not in node_ids:
               issues.append(f"Edge {edge.edge_id} references missing target {edge.edge_target}")
       
       # Check required attributes
       for node in graph.nodes:
           if not hasattr(node, 'name') or not node.name:
               issues.append(f"Node {node.node_id} missing name")
       
       # Report issues
       if issues:
           print("Validation issues found:")
           for issue in issues:
               print(f"  - {issue}")
       else:
           print("✓ Graph validation passed")
       
       return len(issues) == 0

Error Handling
~~~~~~~~~~~~~~

Wrap import/export operations in proper error handling:

.. code-block:: python

   def safe_import(filepath, format_type, **kwargs):
       """Import with comprehensive error handling"""
       try:
           importer = create_importer(
               filepath=filepath,
               format_type=format_type,
               **kwargs
           )
           
           graph = importer.parse()
           
           # Check warnings
           if graph.warnings:
               print(f"Import completed with {len(graph.warnings)} warnings")
               for warning in graph.warnings:
                   print(f"  ⚠ {warning}")
           
           # Validate
           if validate_import(graph):
               print("✓ Import successful and validated")
               return graph
           else:
               print("✗ Import completed but validation failed")
               return graph  # Return anyway, let user decide
               
       except FileNotFoundError:
           print(f"✗ Error: File not found: {filepath}")
           return None
       except Exception as e:
           print(f"✗ Import failed: {str(e)}")
           import traceback
           traceback.print_exc()
           return None

Performance Considerations
~~~~~~~~~~~~~~~~~~~~~~~~~~

For large datasets:

.. code-block:: python

   # Use graph indices for efficient queries
   graph = importer.parse()
   
   # Indices are automatically built
   # Access via graph.indices for O(1) lookups
   
   # Get all US nodes efficiently
   us_nodes = graph.get_nodes_by_type("US")
   
   # Find edges by source efficiently  
   edges_from_us001 = [
       e for e in graph.edges 
       if e.edge_source == "US001"
   ]

GraphML Export
--------------

s3dgraphy can export graphs back to GraphML format, enabling full round-trip editing workflows with yEd and other GraphML-compatible tools.

Basic GraphML Export
~~~~~~~~~~~~~~~~~~~~

.. code-block:: python

   from s3dgraphy.exporter.graphml import GraphMLExporter

   # Create exporter with the graph to export
   exporter = GraphMLExporter(graph)

   # Export to file
   exporter.export("output/site_data.graphml")

GraphML Export Features
~~~~~~~~~~~~~~~~~~~~~~~

The GraphML exporter preserves:

- **Node types and visual properties** (shapes, colours, borders)
- **Edge types with correct line styles** (solid, dotted, dashed, double, dashed-dotted)
- **Container group nodes** with correct background colours (US: ``#9B3333``, USD: ``#D86400``, VSF: ``#B19F61``)
- **Epoch swimlanes and activity groups**
- **Paradata node groups**
- **Canvas layout** with node positions

Round-Trip Workflow
~~~~~~~~~~~~~~~~~~~

The combination of GraphML import (with UUID slipback) and GraphML export enables a complete round-trip:

1. Author a graph in yEd
2. Import into s3dgraphy (UUIDs written back to the file)
3. Process, validate, or enrich the graph programmatically
4. Export back to GraphML for further editing in yEd

.. code-block:: python

   from s3dgraphy import GraphMLImporter
   from s3dgraphy.exporter.graphml import GraphMLExporter

   # Import
   importer = GraphMLImporter("site_data.graphml")
   graph = importer.parse()

   # ... process graph ...

   # Export back
   exporter = GraphMLExporter(graph)
   exporter.export("site_data_processed.graphml")

Periodizations in RDF
---------------------

The periodizations are shared by the studies of a project, so each leaves as a named
graph of its own, ``<base>/graph/periodizations/<periodization id>``, and the triples of
the studies do not change:

.. code-block:: python

   api.container_to_ttl(container, "project.ttl")            # every periodization
   api.project_ttl(graph, container=container)               # those this study uses
   container, warnings = api.ttl_to_container("project.ttl")  # and back

A study **uses** a periodization when one of its dated things falls in a horizon (the
overlap rule of :mod:`s3dgraphy.periodization`), or when it names the periodization or a
horizon (``used_periodizations``). ``container=`` also takes the periodizations member
alone; without it ``project_ttl`` writes the study only. What is tied to a periodization
by an edge (an author) goes with it; a horizon in no periodization is counted in the
report.

The importer gives the marker ``em_collection`` back to a graph that holds a periodization
and nothing of a study, and joins them in one member, last in the list of
``RDFImporter.parse``. They are never poured into the study of ``into_graph``. Which
periodization is active, which horizons are enabled and their colours are not in RDF. The
documentation member of the project (``Container.corpus``) is not written.

The Sequence in RDF
-------------------

A stratigraphic unit is the result of an event: a wall is the result of its construction.
What comes before and after are the events, and ``crmarchaeo:AP28_occurs_before`` and
``AP22_is_equal_in_time_to`` ask for temporal entities at both ends. So in RDF ``is_after``
and ``has_same_time`` are said between the **geneses** of the units. A wall over a
foundation:

.. code-block:: turtle

   <genesis/foundation> a crmarchaeo:A4_Stratigraphic_Genesis ;
       crmarchaeo:AP7_produced <node/foundation> ;
       crmarchaeo:AP28_occurs_before <genesis/wall> .
   <genesis/wall> a crmarchaeo:A4_Stratigraphic_Genesis ;
       crmarchaeo:AP7_produced <node/wall> .

The older event is the subject. The graph and the em.json have no node for a genesis: it is
written on export, for the units with one of the two edges or a first epoch, and read back as
the edge. Its
IRI comes from the unit, ``<graph>/genesis/<id>`` for ``<graph>/node/<id>``.

- **An event stands for itself**: SE, TSU, BR.
- **A birth the RDF already says is reused**: the transformation a functional unit came
  from, an entity of the graph that produced the unit. The edge between a unit and its own
  birth event leaves as ``crm:P92_brought_into_existence``.
- **What is not an A8** takes the nearest official class: a working unit (UL) or a functional unit
  ``crmsci:S17_Physical_Genesis`` with ``O17_generated``, a person ``crm:E67_Birth`` with
  ``P98_brought_into_life``, a document ``crm:E63_Beginning_of_Existence`` with ``P92``. What
  has no official beginning (an AI, a place) stays at its end of the relation as it is.
- **A unit nobody has in front of them** (USV, USD, VSF and their series) is in the sequence
  like an observed one, with the same geneses and the same ``AP28``. That a USV or a VSF is
  supposed, and a USD documented, is said by its type.

**An instance of an object.** A find (SF, RSF, VSF and its series) and any unit with a
``changed_from`` are instances of an object in space and time. Their sequence says when the
object came to be in that position, not when it was made. A Roman statuette over a medieval
floor arrived there after the floor; the event of the sequence produces its *embedding*:

.. code-block:: turtle

   <genesis/floor> crmarchaeo:AP28_occurs_before <genesis/statuette> .
   <genesis/statuette> a crmarchaeo:A4_Stratigraphic_Genesis ;
       crmarchaeo:AP7_produced <embedding/statuette> .
   <embedding/statuette> a crmarchaeo:A7_Embedding ;
       crmarchaeo:AP18_is_embedding_of <node/statuette> .

Nothing is said of who made it, or when, unless the graph says it. An SE drawn as the passage
from the older instance to the newer is that arrival, and produces the embedding.

**One object.** A Roman capital (USV/s 120) put up again today (RSF 120b): ``RSF 120b
changed_from USV/s 120`` leaves as a presence, which is always the presence of one thing:

.. code-block:: turtle

   <node/RSF120b> crm:P195i_had_presence <presence/RSF120b> .
   <presence/RSF120b> a crm:E93_Presence ;
       crm:P195_was_a_presence_of <node/USV120> .

``P195i`` names the newer instance and ``P195`` the older. The original keeps its own
genesis. Between two functional units with ``change_type`` *transformation* the identity
changes instead, and the ``crm:E81_Transformation`` alone says it.

**The first epoch.** ``has_first_epoch`` says from which epoch the unit is in that position. In
RDF it is the *event* that falls within the epoch, not the unit, which may go on in the next
ones and, if it is a find, may be much older:

.. code-block:: turtle

   <genesis/statuette> a crmarchaeo:A4_Stratigraphic_Genesis ;
       crmarchaeo:AP7_produced <embedding/statuette> ;
       crm:P10_falls_within <node/middle_ages> .
   <node/statuette> em:firstAttestedInEpoch <node/middle_ages> .

It is so for every unit with a first epoch, built or arrived, for a document, a person, a
functional unit; the event is the one of the sequence. An SE, a TSU, a BR and an activity are
events, and fall within their epoch themselves. A paradata group or a representation model
drawn in the lane of an epoch keeps ``em:firstAttestedInEpoch`` alone: a lane is not a
beginning. The edge comes back from ``em:firstAttestedInEpoch``. A file written up to
1.6.0.dev258, with ``P10`` on the unit, is read as before.

.. code-block:: sparql

   SELECT ?unit ?epoch WHERE {
     ?event crm:P10_falls_within ?epoch ;
            crmarchaeo:AP7_produced/crmarchaeo:AP18_is_embedding_of? ?unit .
     ?unit dcterms:identifier ?id . }

**The term of a value** (MICRO-VOC1). A PropertyNode with the term of a vocabulary is typed by it,
and the term is the vocabulary's own IRI, not a node of the graph:

.. code-block:: turtle

   <node/material> crm:P90_has_value "calcare" ;
       crm:P2_has_type <http://vocab.getty.edu/aat/300011286> ;
       skos:closeMatch <http://vocab.getty.edu/aat/300011286> .    # only with a degree
   <http://vocab.getty.edu/aat/300011286> a crm:E55_Type ; rdfs:label "calcare"@it .

Labels and degree come back. The vocabulary's package and version, and the language of a word that
is none of the labels, are in the em.json only.

One query finds the whole sequence, real and virtual:

.. code-block:: sparql

   SELECT ?older ?newer WHERE {
     ?g1 crmarchaeo:AP28_occurs_before ?g2 .
     ?g1 crmarchaeo:AP7_produced/crmarchaeo:AP18_is_embedding_of? ?older .
     ?g2 crmarchaeo:AP7_produced/crmarchaeo:AP18_is_embedding_of? ?newer .
     ?older dcterms:identifier ?a . ?newer dcterms:identifier ?b . }

To keep the supposed units out, filter on the type of ``?older`` and ``?newer``:
``em:StructuralVirtualSU``, ``em:NonStructuralVirtualSU``, ``em:VirtualSpecialFind`` and
their series (``em:SeriesOf…``). ``em:DocumentaryVirtualSU`` is the USD, documented by a
source: since em.ttl 1.6.63 it is not an ``em:VirtualSU``. An event of the graph (SE, TSU, BR) is found by its own IRI, without ``AP7``.

A file written up to 1.6.0.dev251, with ``AP28`` between the units, is read as before, and
so is its ``changed_from`` (``crm:P123i`` and ``crmarchaeo:AP4``). A release up to dev251 does
not find these three edges in a new file.

Coordinates in RDF
------------------

A graph and its em.json always hold a coordinate as **east, north**. GeoSPARQL 1.1 asks
that a ``geo:wktLiteral`` follow the axis order of its system in the EPSG register, and for
some systems that is north, east: 3844 and 31700 (Stereo 70), 6708, 3035, 4326. In RDF the
literal follows the register, and ``dcterms:conformsTo`` beside it, with the IRI the OGC
gives to GeoSPARQL 1.1, says so:

.. code-block:: turtle

   <position/geometry> a geo:Geometry ;
       dcterms:conformsTo <http://www.opengis.net/doc/IS/geosparql/1.1> ;
       geo:asWKT "<http://www.opengis.net/def/crs/EPSG/0/3844> POINT (448594.6188 327274.6675)"^^geo:wktLiteral .

This holds for a position, a footprint, a 3D reading in an EPSG system and the control
points (there the literal is on ``crm:P168_place_is_defined_by`` and the sign on the
point). A system whose register order is east, north (32633, 3004, 7791) keeps its numbers
and has the sign too. The local frame of the scene is not in the register: no change and no
sign.

.. warning::

   ``crm:P90_has_value`` of a footprint and of a position is the value of the em.json, so it
   stays **east, north**. The text of a footprint in EPSG:3844 is therefore in the file
   twice, in two orders. For a GeoSPARQL engine, use ``geo:asWKT``.

On reading:

- **with the sign**, the numbers are in the order of the register and come back east, north;
- **without it**, they are read east, north, as s3dgraphy wrote them up to 1.6.0.dev251. When
  the system has the north first there is one warning per system, with how many geometries: an
  RDF of other software may follow the register without saying it. The warning counts only the
  geometries whose numbers come from the WKT (3D readings, control points): those of a
  position and of a footprint come from ``crm:P90_has_value``.

A release up to 1.6.0.dev251 does not know the sign, and reads the 3D readings and the
control points of a new file with the two numbers exchanged.

The order of each code is in ``JSON_config/epsg_axis_order.json``, written from the register
by ``python -m s3dgraphy.tools.epsg_axis_order``; pyproj is not needed to export. A code that
is not there, or whose axes run south or west or both north (polar systems), leaves as east,
north without the sign, and the export report counts it (``axis_order_unknown``).

Future Export Formats
---------------------

Under consideration for future releases:

- **GeoJSON export** for GIS integration
- **RDF/TTL export** for semantic web (CIDOC-CRM compliance)
- **Neo4j export** for graph database integration

See Also
--------

- :doc:`s3dgraphy_json_config` - JSON configuration files documentation
- :doc:`s3dgraphy_mapping_system` - Detailed mapping system guide
- :doc:`importers/mapping_schema` - Full mapping JSON schema reference
  (``column_mappings``, ``table_settings``, ``relations``, 1.6 filter flags)
- :doc:`s3dgraphy_integration_emtools` - Integration with EM-tools for Blender
- :doc:`api/s3dgraphy_classes_reference` - Complete API reference
