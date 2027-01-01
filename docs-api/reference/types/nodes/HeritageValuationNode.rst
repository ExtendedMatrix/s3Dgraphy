.. _type-HeritageValuationNode:

HeritageValuationNode
=====================

.. note::

   Generated from the datamodels (nodes 1.6.112, connections 1.6.100) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*HC10 Heritage Valuation (HDT-O v1.1): the characterization of an E70 Thing as an HC1 Heritage Entity — an institutional fact, which comes into being by declaration of a competent authority and a related community respecting it, and ends with the loss of the heritage value, the termination of its status by the declaring authority or the loss of respect of the declaration by the related communities.*

.. list-table::
   :widths: 25 75

   * - Class
     - ``HeritageValuationNode``
   * - node_type
     - ``heritage_valuation``
   * - Parent
     - :ref:`Node <type-Node>`
   * - Label (en)
     - Heritage Valuation
   * - Label (it)
     - Valutazione patrimoniale
   * - CIDOC
     - ``hdto:HC10_Heritage_Valuation``

Description
-----------

HC10 Heritage Valuation (HDT-O v1.1): the characterization of an E70 Thing as an HC1 Heritage Entity — an institutional fact, which comes into being by declaration of a competent authority and a related community respecting it, and ends with the loss of the heritage value, the termination of its status by the declaring authority or the loss of respect of the declaration by the related communities. In EM (MICRO-PT42, E.D. 11 Dec 2026) it values a WORK (FunctionalUnitNodeGroup, values = HP14) or an HC1 that comes from outside; a work with at least one valuation in force is CROWNED and acts as the HC1 of the graph (s3dgraphy.heritage.crowned\_works). Valuations are plural, typed (valuation\_kind), dated, and may contradict each other: none is chosen. An HC12 Heritage Declaration Event opens (initiated, HP16) or closes (terminated, HP17) one. HDT-O-view node: not shown in the stratigrapher palette.

*Italiano*: HC10 Heritage Valuation (HDT-O v1.1): la caratterizzazione di una E70 Thing come HC1 Heritage Entity — un fatto istituzionale, che nasce dalla dichiarazione di un'autorità competente e di una comunità che la rispetta, e finisce con la perdita del valore patrimoniale, la revoca dello status da parte dell'autorità dichiarante o la perdita di rispetto della dichiarazione da parte delle comunità. In EM (MICRO-PT42, E.D. 11 dic 2026) valuta un WORK (FunctionalUnitNodeGroup, values = HP14) o un HC1 che viene da fuori; un work con almeno una valutazione in vigore è CORONATO e fa da HC1 del grafo (s3dgraphy.heritage.crowned\_works). Le valutazioni sono plurali, tipizzate (valuation\_kind), datate, e possono contraddirsi: nessuna viene scelta. Una HC12 Heritage Declaration Event ne apre una (initiated, HP16) o la chiude (terminated, HP17). Nodo della vista HDT-O: non compare nella palette dello stratigrafo.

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
   * - ``valuation_kind``
     - Who recognises the value (E.D., 11 Dec 2026): a TYPE of the EM vocabulary, not a class, on the model of district\_kind.

Edges
-----

**Outgoing** (this node is the source): :ref:`generic_connection <edge-generic_connection>`, :ref:`had_target <edge-had_target>`, :ref:`has_author <edge-has_author>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_license <edge-has_license>`, :ref:`has_property <edge-has_property>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_translation <edge-has_translation>`, :ref:`regards_as_origin <edge-regards_as_origin>`, :ref:`values <edge-values>`

**Incoming** (this node is the target): :ref:`generic_connection <edge-generic_connection>`, :ref:`initiated <edge-initiated>`, :ref:`is_about <edge-is_about>`, :ref:`studied_specifically <edge-studied_specifically>`, :ref:`terminated <edge-terminated>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='heritage_valuation'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a heritage_valuation") as tx:        # create: one step of undo
       nid = tx.add_node('heritage_valuation', "name", description="…")

