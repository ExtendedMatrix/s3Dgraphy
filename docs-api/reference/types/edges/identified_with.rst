.. _edge-identified_with:

identified_with
===============

.. note::

   Generated from the datamodels (nodes 1.6.113, connections 1.6.101) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links an HC1 Heritage Entity that comes from outside the graph (a HeritageEntityNode: an entry of the ECCCH catalogue, a listing) to the WORK (FunctionalUnitNodeGroup) a researcher identifies it with: «the catalogue's Temple of Venus is the work Temple of this graph».*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Identified with
   * - Label (it)
     - Identificato con
   * - Reverse
     - ``has_identified_heritage_entity``
   * - Source
     - :ref:`HeritageEntityNode <type-HeritageEntityNode>`
   * - Target
     - :ref:`FunctionalUnitNodeGroup <type-FunctionalUnitNodeGroup>`, :ref:`SpecialFindUnit <type-SpecialFindUnit>`, :ref:`ReusedSpecialFind <type-ReusedSpecialFind>`
   * - CIDOC
     - ``em:identifiedWith``

Description
-----------

Links an HC1 Heritage Entity that comes from outside the graph (a HeritageEntityNode: an entry of the ECCCH catalogue, a listing) to the WORK (FunctionalUnitNodeGroup) a researcher identifies it with: «the catalogue's Temple of Venus is the work Temple of this graph». An ATTRIBUTION, not an absolute identity (MICRO-PT45, E.D. 12 Dec 2026, answer d.3 to the report of MICRO-PT42): who states it (attributes.author, an AuthorNode), when (attributes.date) and on what (attributes.source, a document or an extractor) travel with the edge, and the RDF projection always restates it as an em:Assertion (crm:E13 Attribute Assignment, declared\_source\_assertion). Never owl:sameAs: two scholars may identify the same entry with two different works. The valuations of the identified HC1 count as valuations of the work: they crown it (s3dgraphy.heritage.crowned\_works). 1.6.75 (MICRO-PT72, E.D. 19 Dec 2026, decision 1): the target may also be the MOVABLE OBJECT — a SpecialFindUnit (SF, E19 Physical Object), or a ReusedSpecialFind (RSF) — when the HC1 is a heritage recognition of a thing that is materially an object: the icon of Derynia is an HC1 (E70, no physical property) identified with the SF that consists of, has a condition, is kept and is shown (the physical links go to the object, never to the HC1).

From em
-------

.. code-block:: python

   em.graph.edges(type='identified_with')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'identified_with', target)    # the contract checks the pair

