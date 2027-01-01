.. _edge-had_target:

had_target
==========

.. note::

   Generated from the datamodels (nodes 1.6.115, connections 1.6.102) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links an HC10 Heritage Valuation to the group which is expected to value the thing as heritage following the declaration — in the case of UNESCO, the nations under the UN; the valuation of the Icon of the Nativity by the Department of Antiquities of Cyprus had as target the Cypriot and Greek population.*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Had target
   * - Label (it)
     - Ha come destinatario
   * - Reverse
     - ``was_community_for``
   * - Source
     - :ref:`HeritageValuationNode <type-HeritageValuationNode>`
   * - Target
     - :ref:`CommunityNode <type-CommunityNode>`
   * - CIDOC
     - ``hdto:HP13_had_target``

Description
-----------

Links an HC10 Heritage Valuation to the group which is expected to value the thing as heritage following the declaration — in the case of UNESCO, the nations under the UN; the valuation of the Icon of the Nativity by the Department of Antiquities of Cyprus had as target the Cypriot and Greek population. HDT-O HP13 per HDT-O v1.1 (https://echoes-eccch.github.io/HDTO-Heritage-Digital-Twin-Ontology/html/HDT\_v1.1.html). The group of origin (regards\_as\_origin, HP12) and the group addressed may differ.

From em
-------

.. code-block:: python

   em.graph.edges(type='had_target')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'had_target', target)    # the contract checks the pair

