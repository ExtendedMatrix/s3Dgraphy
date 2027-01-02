.. _edge-values:

values
======

.. note::

   Generated from the datamodels (nodes 1.6.119, connections 1.6.105) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links an HC10 Heritage Valuation to the thing it recognises as heritage: a WORK (FunctionalUnitNodeGroup), which acts as the HC1 of the graph when at least one valuation in force values it (the CROWN, s3dgraphy.heritage.crowned\_works; E.D.*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Values
   * - Label (it)
     - Valuta
   * - Reverse
     - ``is_valued_by``
   * - Source
     - :ref:`HeritageValuationNode <type-HeritageValuationNode>`
   * - Target
     - :ref:`FunctionalUnitNodeGroup <type-FunctionalUnitNodeGroup>`, :ref:`HeritageEntityNode <type-HeritageEntityNode>`
   * - CIDOC
     - ``hdto:HP14_values``

Description
-----------

Links an HC10 Heritage Valuation to the thing it recognises as heritage: a WORK (FunctionalUnitNodeGroup), which acts as the HC1 of the graph when at least one valuation in force values it (the CROWN, s3dgraphy.heritage.crowned\_works; E.D. 11 Dec 2026), or an HC1 HeritageEntityNode that comes from outside (an ECCCH catalogue entry). HDT-O HP14 per HDT-O v1.1 (https://echoes-eccch.github.io/HDTO-Heritage-Digital-Twin-Ontology/html/HDT\_v1.1.html): quantification many to one (1,1:0,n) — a valuation values exactly one thing, a thing may have many valuations, of different kinds, which may contradict each other.

From em
-------

.. code-block:: python

   em.graph.edges(type='values')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'values', target)    # the contract checks the pair

