.. _type-CommunityNode:

CommunityNode
=============

.. note::

   Generated from the datamodels (nodes 1.6.115, connections 1.6.104) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*A group or a community (crm:E74 Group): the worshippers of a sanctuary, the population of a town, the nations of a convention.*

.. list-table::
   :widths: 25 75

   * - Class
     - ``CommunityNode``
   * - node_type
     - ``community``
   * - Parent
     - :ref:`Node <type-Node>`
   * - Label (en)
     - Community / group
   * - Label (it)
     - Comunità / gruppo
   * - CIDOC
     - ``E74 Group``

Description
-----------

A group or a community (crm:E74 Group): the worshippers of a sanctuary, the population of a town, the nations of a convention. Python: CommunityNode (node\_type='community'), beside the AuthorNode in the family of the actors (MICRO-PT45, E.D. 12 Dec 2026). It is the group an HC10 Heritage Valuation regards as origin (regards\_as\_origin, HDT-O HP12: the valuation of the Al-Aqsa Mosque regards as origin the Muslim worshippers) or had as target (had\_target, HP13: the Cypriot and Greek population for the Icon of the Nativity valued by the Department of Antiquities of Cyprus). No field of its own: who the group is, is said in its name and its description.

*Italiano*: Un gruppo o una comunità (crm:E74 Group): i fedeli di un santuario, la popolazione di una città, le nazioni di una convenzione. Python: CommunityNode (node\_type='community'), accanto all'AuthorNode nella famiglia degli attori (MICRO-PT45, E.D. 12 dic 2026). È il gruppo che una HC10 Heritage Valuation considera come origine (regards\_as\_origin, HDT-O HP12: la valutazione della moschea di Al-Aqsa considera come origine i fedeli musulmani) o ha come destinatario (had\_target, HP13: la popolazione cipriota e greca per l'icona della Natività valutata dal Dipartimento delle Antichità di Cipro). Nessun campo proprio: chi è il gruppo lo dicono il nome e la descrizione.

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

**Outgoing** (this node is the source): :ref:`generic_connection <edge-generic_connection>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_license <edge-has_license>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_translation <edge-has_translation>`

**Incoming** (this node is the target): :ref:`generic_connection <edge-generic_connection>`, :ref:`had_target <edge-had_target>`, :ref:`is_about <edge-is_about>`, :ref:`regards_as_origin <edge-regards_as_origin>`, :ref:`studied_specifically <edge-studied_specifically>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='community'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a community") as tx:        # create: one step of undo
       nid = tx.add_node('community', "name", description="…")

