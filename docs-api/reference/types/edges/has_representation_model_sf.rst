.. _edge-has_representation_model_sf:

has_representation_model_sf
===========================

.. note::

   Generated from the datamodels (nodes 1.6.114, connections 1.6.102) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Connects special find units to their representation model in 3D space: the find (SF), the virtual find (VSF), the reused find (RSF) and the series of a virtual find (serVSF) — the find moved and placed again, whose position is the model's transform (1.6.80, MICRO-PT98).*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Has special find representation model
   * - Label (it)
     - Ha modello di rappresentazione di reperto
   * - Reverse
     - ``is_sf_representation_model_of``
   * - Source
     - :ref:`SpecialFindUnit <type-SpecialFindUnit>`, :ref:`VirtualSpecialFindUnit <type-VirtualSpecialFindUnit>`, :ref:`ReusedSpecialFind <type-ReusedSpecialFind>`, :ref:`SeriesOfVirtualSpecialFindUnit <type-SeriesOfVirtualSpecialFindUnit>`
   * - Target
     - :ref:`RepresentationModelSpecialFindNode <type-RepresentationModelSpecialFindNode>`
   * - CIDOC
     - ``P138i_has_representation``

Description
-----------

Connects special find units to their representation model in 3D space: the find (SF), the virtual find (VSF), the reused find (RSF) and the series of a virtual find (serVSF) — the find moved and placed again, whose position is the model's transform (1.6.80, MICRO-PT98).

From em
-------

.. code-block:: python

   em.graph.edges(type='has_representation_model_sf')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'has_representation_model_sf', target)    # the contract checks the pair

