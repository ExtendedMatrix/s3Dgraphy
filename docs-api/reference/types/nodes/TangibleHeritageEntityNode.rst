.. _type-TangibleHeritageEntityNode:

TangibleHeritageEntityNode
==========================

.. note::

   Generated from the datamodels (nodes 1.6.120, connections 1.6.105) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*HC3 Tangible Heritage Entity (HDT-O 1.1, ⊂ HC1 Heritage Entity, ⊂ crm:E18 Physical Thing): a material heritage entity, movable (an icon, a statue, a find recognised as heritage) or immovable (a building, a monument, a city).*

.. list-table::
   :widths: 25 75

   * - Class
     - ``TangibleHeritageEntityNode``
   * - node_type
     - ``hdto:HC3_Tangible_Heritage_Entity``
   * - Parent
     - :ref:`HeritageEntityNode <type-HeritageEntityNode>`
   * - Label (en)
     - Tangible Heritage Entity
   * - Label (it)
     - Entità patrimoniale materiale
   * - CIDOC
     - ``hdto:HC3_Tangible_Heritage_Entity``

Description
-----------

HC3 Tangible Heritage Entity (HDT-O 1.1, ⊂ HC1 Heritage Entity, ⊂ crm:E18 Physical Thing): a material heritage entity, movable (an icon, a statue, a find recognised as heritage) or immovable (a building, a monument, a city). 1.6.81 (MICRO-PT75, E.D. 19 Dec 2026: «un HeritageEntityNode materiale è HC3»). Its class is carried as a CIDOC entity carries it — the node\_type IS the compact class hdto:HC3\_Tangible\_Heritage\_Entity — with no field in data. As an E18 it takes the CIDOC relations of a physical thing, judged by the registry (P43 has dimension, P44 has condition, P45 consists of, P46 is composed of, P50 has current keeper, P53 has former or current location, P138i has representation …), has\_property for its qualia, and every edge of an HC1 (has\_digital\_twin, identified\_with, values, study\_about\_heritage). The reference is ECHOES D7.1 §3, Fig. 11: the icon of the Nativity of Derynia.

*Italiano*: HC3 Tangible Heritage Entity (HDT-O 1.1, ⊂ HC1, ⊂ crm:E18 Physical Thing): un'entità patrimoniale materiale, mobile (un'icona, una statua, un reperto riconosciuto come patrimonio) o immobile (un edificio, un monumento, una città). 1.6.81 (MICRO-PT75). La classe è portata come la porta un'entità CIDOC: il node\_type È la classe hdto:HC3\_Tangible\_Heritage\_Entity, senza campi in data. Come E18 accetta le relazioni CIDOC di una cosa fisica giudicate dal registro (P43, P44, P45, P46, P50, P53, P138i …), has\_property per le sue qualia e ogni arco di un HC1. Riferimento: ECHOES D7.1, Fig. 11, l'icona della Natività di Derynia.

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

**Outgoing** (this node is the source): :ref:`generic_connection <edge-generic_connection>`, :ref:`has_digital_twin <edge-has_digital_twin>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_license <edge-has_license>`, :ref:`has_property <edge-has_property>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_translation <edge-has_translation>`, :ref:`heritage_part_of <edge-heritage_part_of>`, :ref:`identified_with <edge-identified_with>`

**Incoming** (this node is the target): :ref:`generic_connection <edge-generic_connection>`, :ref:`heritage_part_of <edge-heritage_part_of>`, :ref:`is_about <edge-is_about>`, :ref:`studied_specifically <edge-studied_specifically>`, :ref:`study_about_heritage <edge-study_about_heritage>`, :ref:`values <edge-values>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='hdto:HC3_Tangible_Heritage_Entity'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a hdto:HC3_Tangible_Heritage_Entity") as tx:        # create: one step of undo
       nid = tx.add_node('hdto:HC3_Tangible_Heritage_Entity', "name", description="…")

