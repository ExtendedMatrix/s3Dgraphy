.. _type-WorkingUnit:

WorkingUnit
===========

.. note::

   Generated from the datamodels (nodes 1.6.112, connections 1.6.100) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Working Unit.*

.. list-table::
   :widths: 25 75

   * - Class
     - ``WorkingUnit``
   * - node_type
     - ``UL``
   * - Parent
     - :ref:`StratigraphicNode <type-StratigraphicNode>`
   * - Label (en)
     - UL
   * - Label (it)
     - UL
   * - CIDOC
     - ``E25 Human-Made Feature``

Description
-----------

Working Unit. Traces of stone working on architectural surfaces — chisel marks, gradina, iccozza traces on Etruscan tomb walls, hammer impacts. UL is the FEATURE (the marks themselves); the producing event is a separate E12 Production linked via P108i\_was\_produced\_by.

*Italiano*: Unità di lavorazione. Tracce della lavorazione della pietra sulle superfici architettoniche — segni di scalpello, di gradina, tracce di piccozza sulle pareti delle tombe etrusche, impatti di martello. La UL è l'EVIDENZA (i segni stessi); l'evento che li ha prodotti è una E12 Production distinta, collegata tramite P108i\_was\_produced\_by.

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

**Outgoing** (this node is the source): :ref:`abuts <edge-abuts>`, :ref:`bonded_to <edge-bonded_to>`, :ref:`changed_from <edge-changed_from>`, :ref:`cuts <edge-cuts>`, :ref:`equals <edge-equals>`, :ref:`fills <edge-fills>`, :ref:`generic_connection <edge-generic_connection>`, :ref:`has_author <edge-has_author>`, :ref:`has_digital_twin <edge-has_digital_twin>`, :ref:`has_documentation <edge-has_documentation>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_first_epoch <edge-has_first_epoch>`, :ref:`has_geoposition <edge-has_geoposition>`, :ref:`has_license <edge-has_license>`, :ref:`has_linked_resource <edge-has_linked_resource>`, :ref:`has_paradata_nodegroup <edge-has_paradata_nodegroup>`, :ref:`has_property <edge-has_property>`, :ref:`has_representation_model <edge-has_representation_model>`, :ref:`has_same_time <edge-has_same_time>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_timebranch <edge-has_timebranch>`, :ref:`has_translation <edge-has_translation>`, :ref:`is_after <edge-is_after>`, :ref:`is_bonded_to <edge-is_bonded_to>`, :ref:`is_in_activity <edge-is_in_activity>`, :ref:`is_in_location <edge-is_in_location>`, :ref:`is_in_timebranch <edge-is_in_timebranch>`, :ref:`is_physically_equal_to <edge-is_physically_equal_to>`, :ref:`overlies <edge-overlies>`, :ref:`survive_in_epoch <edge-survive_in_epoch>`

**Incoming** (this node is the target): :ref:`abuts <edge-abuts>`, :ref:`bonded_to <edge-bonded_to>`, :ref:`changed_from <edge-changed_from>`, :ref:`cuts <edge-cuts>`, :ref:`equals <edge-equals>`, :ref:`extracted_from <edge-extracted_from>`, :ref:`fills <edge-fills>`, :ref:`generic_connection <edge-generic_connection>`, :ref:`has_same_time <edge-has_same_time>`, :ref:`is_about <edge-is_about>`, :ref:`is_after <edge-is_after>`, :ref:`is_bonded_to <edge-is_bonded_to>`, :ref:`is_physically_equal_to <edge-is_physically_equal_to>`, :ref:`overlies <edge-overlies>`, :ref:`studied_specifically <edge-studied_specifically>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='UL'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a UL") as tx:        # create: one step of undo
       nid = tx.add_node('UL', "name", description="…")

