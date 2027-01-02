.. _type-FindsBagNode:

FindsBagNode
============

.. note::

   Generated from the datamodels (nodes 1.6.120, connections 1.6.105) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*A bag of finds: the physical container of the finds collected from a unit, counted by class and part — «bag P031 of unit 2501: 12 sherds, 2 rims, 1 base, 9 body sherds».*

.. list-table::
   :widths: 25 75

   * - Class
     - ``FindsBagNode``
   * - node_type
     - ``finds_bag``
   * - Parent
     - :ref:`Node <type-Node>`
   * - Label (en)
     - Finds bag
   * - Label (it)
     - Sacchetto di reperti
   * - CIDOC
     - ``E78 Curated Holding``

Description
-----------

A bag of finds: the physical container of the finds collected from a unit, counted by class and part — «bag P031 of unit 2501: 12 sherds, 2 rims, 1 base, 9 body sherds». Python: FindsBagNode (node\_type='finds\_bag'), its name the bag's number as the recorder writes it. Tied to the unit its finds were collected from by collected\_from. Its counts are its own PropertyNodes finds\_count (the class and the part on each count, the logic of the ICCD Tabella Materiali). A notable piece taken out of it becomes a find of its own (SF, RSF) that is taken\_out\_of the bag. Photographs and files reach it by has\_linked\_resource, documents by has\_documentation.

*Italiano*: Un sacchetto di reperti: il contenitore fisico dei reperti raccolti da un'unità, contati per classe e parte — «sacchetto P031 dell'unità 2501: 12 frammenti, 2 orli, 1 fondo, 9 pareti». Python: FindsBagNode (node\_type='finds\_bag'), il nome è il numero del sacchetto come lo scrive chi registra. È legato all'unità da cui sono stati raccolti i suoi reperti da collected\_from. I suoi conteggi sono sue PropertyNode finds\_count (classe e parte su ogni conteggio, la logica della Tabella Materiali ICCD). Un pezzo notevole estratto dal sacchetto diventa un reperto a sé (SF, RSF) che è taken\_out\_of il sacchetto. Foto e file lo raggiungono con has\_linked\_resource, i documenti con has\_documentation.

Fields
------

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Mapping / note
   * - ``name``
     - P1\_is\_identified\_by
   * - ``description``
     - P3\_has\_note

Edges
-----

**Outgoing** (this node is the source): :ref:`collected_from <edge-collected_from>`, :ref:`generic_connection <edge-generic_connection>`, :ref:`has_author <edge-has_author>`, :ref:`has_documentation <edge-has_documentation>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_license <edge-has_license>`, :ref:`has_linked_resource <edge-has_linked_resource>`, :ref:`has_property <edge-has_property>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_translation <edge-has_translation>`

**Incoming** (this node is the target): :ref:`generic_connection <edge-generic_connection>`, :ref:`is_about <edge-is_about>`, :ref:`studied_specifically <edge-studied_specifically>`, :ref:`taken_out_of <edge-taken_out_of>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='finds_bag'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a finds_bag") as tx:        # create: one step of undo
       nid = tx.add_node('finds_bag', "name", description="…")

