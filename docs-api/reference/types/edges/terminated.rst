.. _edge-terminated:

terminated
==========

.. note::

   Generated from the datamodels (nodes 1.6.117, connections 1.6.104) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links an HC12 Heritage Declaration Event to the HC10 Heritage Valuation it closes: from that act on, the valuation is no longer in force (the UNESCO de-listing of the Dresden Elbe Valley in 2009 terminated its valuation of 2004).*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Terminated
   * - Label (it)
     - Ha chiuso
   * - Reverse
     - ``was_terminated_by``
   * - Source
     - :ref:`HeritageDeclarationEventNode <type-HeritageDeclarationEventNode>`
   * - Target
     - :ref:`HeritageValuationNode <type-HeritageValuationNode>`
   * - CIDOC
     - ``hdto:HP17_terminated``

Description
-----------

Links an HC12 Heritage Declaration Event to the HC10 Heritage Valuation it closes: from that act on, the valuation is no longer in force (the UNESCO de-listing of the Dresden Elbe Valley in 2009 terminated its valuation of 2004). A work whose valuations are all terminated loses its crown (s3dgraphy.heritage.crowned\_works). HDT-O HP17 per HDT-O v1.1 (https://echoes-eccch.github.io/HDTO-Heritage-Digital-Twin-Ontology/html/HDT\_v1.1.html).

From em
-------

.. code-block:: python

   em.graph.edges(type='terminated')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'terminated', target)    # the contract checks the pair

