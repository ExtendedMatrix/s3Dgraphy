.. _edge-sampled_from:

sampled_from
============

.. note::

   Generated from the datamodels (nodes 1.6.115, connections 1.6.103) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links a SAMPLE (SampleNode, crmsci:S13 Sample) to the stratigraphic unit, the cut or the find it was taken from: «sample S041 from unit 2601», «S044 from the lower fill of cut 2604, unit 2605» (two edges), «S050, the residues inside the jar SF 12», «S051, the mortar on the reused column drum RSF 3».*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Sampled from
   * - Label (it)
     - Prelevato da
   * - Reverse
     - ``was_sampled_by``
   * - Source
     - :ref:`SampleNode <type-SampleNode>`
   * - Target
     - :ref:`StratigraphicUnit <type-StratigraphicUnit>`, :ref:`NegativeStratigraphicUnit <type-NegativeStratigraphicUnit>`, :ref:`SpecialFindUnit <type-SpecialFindUnit>`, :ref:`ReusedSpecialFind <type-ReusedSpecialFind>`, :ref:`ComponentUnit <type-ComponentUnit>`
   * - CIDOC
     - ``em:sampledFrom``

Description
-----------

Links a SAMPLE (SampleNode, crmsci:S13 Sample) to the stratigraphic unit, the cut or the find it was taken from: «sample S041 from unit 2601», «S044 from the lower fill of cut 2604, unit 2605» (two edges), «S050, the residues inside the jar SF 12», «S051, the mortar on the reused column drum RSF 3». 1.6.71 (MICRO-DM1, E.D. 15 Dec 2026, decision 1); the find (SF, RSF) admitted since 1.6.72 (MICRO-DM2, E.D. 15 Dec 2026). The taking itself (date, author, position, orientation, quantity) stays in the sample as its properties; the RDF projection writes it as a crmsci:S2 Sample Taking of its own, of which this edge is the shortcut. Quantification: a sample comes from at least one unit (1,n), a unit gives any number of samples (0,n).

From em
-------

.. code-block:: python

   em.graph.edges(type='sampled_from')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'sampled_from', target)    # the contract checks the pair

