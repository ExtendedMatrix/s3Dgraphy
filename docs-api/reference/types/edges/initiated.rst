.. _edge-initiated:

initiated
=========

.. note::

   Generated from the datamodels (nodes 1.6.118, connections 1.6.105) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links an HC12 Heritage Declaration Event to the HC10 Heritage Valuation it opens: from that act on, the valued thing is treated as heritage (the UNESCO listing of the Dresden Elbe Valley in 2004 initiated its valuation).*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Initiated
   * - Label (it)
     - Ha aperto
   * - Reverse
     - ``was_initiated_by``
   * - Source
     - :ref:`HeritageDeclarationEventNode <type-HeritageDeclarationEventNode>`
   * - Target
     - :ref:`HeritageValuationNode <type-HeritageValuationNode>`
   * - CIDOC
     - ``hdto:HP16_initiated``

Description
-----------

Links an HC12 Heritage Declaration Event to the HC10 Heritage Valuation it opens: from that act on, the valued thing is treated as heritage (the UNESCO listing of the Dresden Elbe Valley in 2004 initiated its valuation). HDT-O HP16 per HDT-O v1.1 (https://echoes-eccch.github.io/HDTO-Heritage-Digital-Twin-Ontology/html/HDT\_v1.1.html).

From em
-------

.. code-block:: python

   em.graph.edges(type='initiated')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'initiated', target)    # the contract checks the pair

