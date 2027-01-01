.. _type-HeritageEntityNode:

HeritageEntityNode
==================

.. note::

   Generated from the datamodels (nodes 1.6.115, connections 1.6.104) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*HC1 Heritage Entity (HDT-O, ECHOES D7.1): the real-world entity socially recognized as having cultural/historical/scientific value that an HC2 Heritage Digital Twin (HDTNode) is a digital twin of.*

.. list-table::
   :widths: 25 75

   * - Class
     - ``HeritageEntityNode``
   * - node_type
     - ``heritage_entity``
   * - Parent
     - :ref:`Node <type-Node>`
   * - Label (en)
     - Heritage Entity
   * - Label (it)
     - Entità patrimoniale
   * - CIDOC
     - ``hdto:HC1_Heritage_Entity``

Description
-----------

HC1 Heritage Entity (HDT-O, ECHOES D7.1): the real-world entity socially recognized as having cultural/historical/scientific value that an HC2 Heritage Digital Twin (HDTNode) is a digital twin of. Completes the canonical HDT-O chain HC1 -has\_digital\_twin(HP1)-> HC2 -contains\_proposition\_set(HP33)-> HC16 (em:EMGraph/GraphNode). HDT-O-view node: not shown in the stratigrapher palette (like HDTNode/GraphNode). The HC3 Tangible / HC4 Intangible specializations are TangibleHeritageEntityNode and IntangibleHeritageEntityNode (1.6.81, MICRO-PT75); this general HC1 stays for a heritage entity whose source does not say which, with the rules it had.

*Italiano*: HC1 Heritage Entity (HDT-O, ECHOES D7.1): l'entità del mondo reale socialmente riconosciuta come dotata di valore culturale/storico/scientifico, di cui un HC2 Heritage Digital Twin (HDTNode) è il gemello digitale. Completa la catena canonica HDT-O HC1 -has\_digital\_twin(HP1)-> HC2 -contains\_proposition\_set(HP33)-> HC16 (em:EMGraph/GraphNode). Nodo della vista HDT-O: non mostrato nella palette dello stratigrafo (come HDTNode/GraphNode). Le specializzazioni HC3 Tangible / HC4 Intangible sono TangibleHeritageEntityNode e IntangibleHeritageEntityNode (1.6.81, MICRO-PT75); questo HC1 generale resta per un'entità patrimoniale di cui la fonte non dice quale, con le regole che aveva.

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

   for n in em.graph.nodes(type='heritage_entity'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a heritage_entity") as tx:        # create: one step of undo
       nid = tx.add_node('heritage_entity', "name", description="…")

