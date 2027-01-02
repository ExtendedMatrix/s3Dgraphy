.. _edge-taken_out_of:

taken_out_of
============

.. note::

   Generated from the datamodels (nodes 1.6.118, connections 1.6.105) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links a FIND (SpecialFindUnit, ReusedSpecialFind) to the BAG OF FINDS (FindsBagNode) it was taken out of: «sherd F031, recognised in bag P031, becomes a find of its own».*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Taken out of
   * - Label (it)
     - Estratto da
   * - Reverse
     - ``gave_find``
   * - Source
     - :ref:`SpecialFindUnit <type-SpecialFindUnit>`, :ref:`ReusedSpecialFind <type-ReusedSpecialFind>`
   * - Target
     - :ref:`FindsBagNode <type-FindsBagNode>`
   * - CIDOC
     - ``em:takenOutOf``

Description
-----------

Links a FIND (SpecialFindUnit, ReusedSpecialFind) to the BAG OF FINDS (FindsBagNode) it was taken out of: «sherd F031, recognised in bag P031, becomes a find of its own». 1.6.81 (E.D. 23 Dec 2026, MICRO «il sacchetto diventa un nodo»): it REPLACES the property from\_container of the find (em\_qualia\_types 1.6.27), which named the bag by its number when the bag was not a node. The find stays is\_part\_of its unit; whether it is still counted in the bag is the recorder's to say. Quantification: a find comes out of at most one bag (0,1), a bag gives any number of finds (0,n).

From em
-------

.. code-block:: python

   em.graph.edges(type='taken_out_of')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'taken_out_of', target)    # the contract checks the pair

