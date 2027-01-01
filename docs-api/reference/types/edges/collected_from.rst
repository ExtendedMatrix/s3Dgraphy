.. _edge-collected_from:

collected_from
==============

.. note::

   Generated from the datamodels (nodes 1.6.112, connections 1.6.100) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links a BAG OF FINDS (FindsBagNode) to the stratigraphic unit its finds were collected from: «bag P031 from unit 2501».*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Collected from
   * - Label (it)
     - Raccolto da
   * - Reverse
     - ``filled_bag``
   * - Source
     - :ref:`FindsBagNode <type-FindsBagNode>`
   * - Target
     - :ref:`StratigraphicUnit <type-StratigraphicUnit>`, :ref:`NegativeStratigraphicUnit <type-NegativeStratigraphicUnit>`
   * - CIDOC
     - ``em:collectedFrom``

Description
-----------

Links a BAG OF FINDS (FindsBagNode) to the stratigraphic unit its finds were collected from: «bag P031 from unit 2501». 1.6.81 (E.D. 23 Dec 2026, MICRO «il sacchetto diventa un nodo»): the bag is a node, as the sample, and this edge is to the bag what sampled\_from is to the sample. The counts stay in the bag (its finds\_count), the date and the hands of the collection are the excavation's. Quantification: a bag comes from one unit (1,1 in practice; the edge does not forbid a second, a bag relabelled after a merge of units), a unit fills any number of bags (0,n).

From em
-------

.. code-block:: python

   em.graph.edges(type='collected_from')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'collected_from', target)    # the contract checks the pair

