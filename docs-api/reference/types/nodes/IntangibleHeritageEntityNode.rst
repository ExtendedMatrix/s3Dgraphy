.. _type-IntangibleHeritageEntityNode:

IntangibleHeritageEntityNode
============================

.. note::

   Generated from the datamodels (nodes 1.6.116, connections 1.6.104) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*HC4 Intangible Heritage Entity (HDT-O 1.1, ⊂ HC1 Heritage Entity, ⊂ crm:E89 Propositional Object): expressions and declarations of cultural events, traditions, practices, beliefs, memories and oral traditions of particular social, historical and cultural significance, whose identity results from an agreement of a group of people for a time-span.*

.. list-table::
   :widths: 25 75

   * - Class
     - ``IntangibleHeritageEntityNode``
   * - node_type
     - ``hdto:HC4_Intangible_Heritage_Entity``
   * - Parent
     - :ref:`HeritageEntityNode <type-HeritageEntityNode>`
   * - Label (en)
     - Intangible Heritage Entity
   * - Label (it)
     - Entità patrimoniale immateriale
   * - CIDOC
     - ``hdto:HC4_Intangible_Heritage_Entity``

Description
-----------

HC4 Intangible Heritage Entity (HDT-O 1.1, ⊂ HC1 Heritage Entity, ⊂ crm:E89 Propositional Object): expressions and declarations of cultural events, traditions, practices, beliefs, memories and oral traditions of particular social, historical and cultural significance, whose identity results from an agreement of a group of people for a time-span. 1.6.81 (MICRO-PT75, E.D. 19 Dec 2026). The node\_type IS the compact class hdto:HC4\_Intangible\_Heritage\_Entity, no field in data. An HC3 reaches it by hdto:HP5\_has\_intangible\_heritage\_entity (ECHOES D7.1 Fig. 11: «Orthodox beliefs and faith symbolic representations» of the icon of Derynia).

*Italiano*: HC4 Intangible Heritage Entity (HDT-O 1.1, ⊂ HC1, ⊂ crm:E89 Propositional Object): espressioni e dichiarazioni di eventi culturali, tradizioni, pratiche, credenze, memorie e tradizioni orali di particolare significato sociale, storico e culturale, la cui identità nasce dall'accordo di un gruppo di persone per un periodo. 1.6.81 (MICRO-PT75). Il node\_type È la classe hdto:HC4\_Intangible\_Heritage\_Entity, senza campi in data. Un HC3 la raggiunge con hdto:HP5\_has\_intangible\_heritage\_entity (ECHOES D7.1, Fig. 11: «Orthodox beliefs and faith symbolic representations» dell'icona di Derynia).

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

**Outgoing** (this node is the source): :ref:`generic_connection <edge-generic_connection>`, :ref:`has_digital_twin <edge-has_digital_twin>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_license <edge-has_license>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_translation <edge-has_translation>`, :ref:`heritage_part_of <edge-heritage_part_of>`, :ref:`identified_with <edge-identified_with>`

**Incoming** (this node is the target): :ref:`generic_connection <edge-generic_connection>`, :ref:`heritage_part_of <edge-heritage_part_of>`, :ref:`is_about <edge-is_about>`, :ref:`studied_specifically <edge-studied_specifically>`, :ref:`study_about_heritage <edge-study_about_heritage>`, :ref:`values <edge-values>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='hdto:HC4_Intangible_Heritage_Entity'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a hdto:HC4_Intangible_Heritage_Entity") as tx:        # create: one step of undo
       nid = tx.add_node('hdto:HC4_Intangible_Heritage_Entity', "name", description="…")

