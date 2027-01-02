.. _edge-is_in_horizon:

is_in_horizon
=============

.. note::

   Generated from the datamodels (nodes 1.6.118, connections 1.6.105) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*1.6.95 (MICRO-PYA8, E.D.*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Is in horizon
   * - Label (it)
     - È nell'orizzonte
   * - Reverse
     - ``horizon_includes``
   * - Source
     - :ref:`FunctionalUnitNodeGroup <type-FunctionalUnitNodeGroup>`, :ref:`LandscapeUnitNode <type-LandscapeUnitNode>`
   * - Target
     - :ref:`HorizonNode <type-HorizonNode>`
   * - CIDOC
     - ``P10_falls_within``

Description
-----------

1.6.95 (MICRO-PYA8, E.D. 29 Dec 2026): the SOURCE DECLARES that a unit of the landscape, or a functional unit, is in this horizon (the column «orizzonte» of a landscape table: «H1–H3»). Source the unit, target the HorizonNode. The horizons live in the container member graphs.periodizations, so this is a LINK between two graphs of one container (s3dgraphy.links), never an edge of a study graph. One link for each horizon of a span. DECLARED, not computed: which horizons a unit overlaps is computed from its dates (s3dgraphy.periodization) and is never written. Until this version it was the text data.declared\_horizon, which is kept in as\_written.

From em
-------

.. code-block:: python

   em.graph.edges(type='is_in_horizon')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'is_in_horizon', target)    # the contract checks the pair

