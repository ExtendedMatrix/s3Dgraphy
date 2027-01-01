.. _edge-is_comparable_to:

is_comparable_to
================

.. note::

   Generated from the datamodels (nodes 1.6.116, connections 1.6.104) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*1.6.64 (MICRO-PT8, E.D.*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Is comparable to
   * - Label (it)
     - Si confronta con
   * - Reverse
     - —
   * - Source
     - :ref:`FunctionalUnitNodeGroup <type-FunctionalUnitNodeGroup>`
   * - Target
     - :ref:`FunctionalUnitNodeGroup <type-FunctionalUnitNodeGroup>`
   * - CIDOC
     - ``P130_shows_features_of · em:isComparableTo``

Description
-----------

1.6.64 (MICRO-PT8, E.D. 7 Dec 2026: «un tipo di paragone è proprio tra pattern. E il pattern della villa accoppiata al pianoro è proprio questo. Solo lavora a livello di paesaggio»): the COMPARISON between two patterns (FunctionalUnitNodeGroup) — the fourth bond between patterns beside containment (is\_in\_functional\_unit), succession (changed\_from) and order in time (is\_after, has\_same\_time). Two patterns that show features of each other: this villa is a variant of that type; the villa and the plateau it stands on, read together at the scale of the landscape. SYMMETRIC IN READING: one edge says it of both, whichever way it was drawn (s3dgraphy.functional\_relations answers it as a pair). Always DECLARED, with its source: no comparison is derived from the units.

From em
-------

.. code-block:: python

   em.graph.edges(type='is_comparable_to')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'is_comparable_to', target)    # the contract checks the pair

