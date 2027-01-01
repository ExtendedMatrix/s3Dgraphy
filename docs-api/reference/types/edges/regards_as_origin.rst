.. _edge-regards_as_origin:

regards_as_origin
=================

.. note::

   Generated from the datamodels (nodes 1.6.115, connections 1.6.103) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links an HC10 Heritage Valuation to the group for which the valued thing constitutes direct heritage, by originating, being created, valued and/or maintained in it (the valuation of the Al-Aqsa Mosque regards as origin the Muslim worshippers).*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Regards as origin
   * - Label (it)
     - Considera come origine
   * - Reverse
     - ``is_regarded_as_origin_by``
   * - Source
     - :ref:`HeritageValuationNode <type-HeritageValuationNode>`
   * - Target
     - :ref:`CommunityNode <type-CommunityNode>`
   * - CIDOC
     - ``hdto:HP12_regards_as_origin``

Description
-----------

Links an HC10 Heritage Valuation to the group for which the valued thing constitutes direct heritage, by originating, being created, valued and/or maintained in it (the valuation of the Al-Aqsa Mosque regards as origin the Muslim worshippers). HDT-O HP12 per HDT-O v1.1 (https://echoes-eccch.github.io/HDTO-Heritage-Digital-Twin-Ontology/html/HDT\_v1.1.html). The target is a CommunityNode (crm:E74 Group; 1.6.69, MICRO-PT45, E.D. 12 Dec 2026), no longer the AuthorNode that stood for it provisionally in 1.6.67–1.6.68.

From em
-------

.. code-block:: python

   em.graph.edges(type='regards_as_origin')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'regards_as_origin', target)    # the contract checks the pair

