.. _edge-regards_as_origin:

regards_as_origin
=================

.. note::

   Generated from the datamodels (nodes 1.6.70, connections 1.6.68) for em API 1.2.0 by ``docs-api/_tools/gen_types.py``.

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
     - :ref:`AuthorNode <type-AuthorNode>`
   * - CIDOC
     - ``hdto:HP12_regards_as_origin``

Description
-----------

Links an HC10 Heritage Valuation to the group for which the valued thing constitutes direct heritage, by originating, being created, valued and/or maintained in it (the valuation of the Al-Aqsa Mosque regards as origin the Muslim worshippers). HDT-O HP12 per HDT-O v1.1 (https://echoes-eccch.github.io/HDTO-Heritage-Digital-Twin-Ontology/html/HDT\_v1.1.html). The range is crm:E74 Group, and the datamodel has NO group node yet: the only actor it has is the AuthorNode (E21 Person ⊂ E39 Actor), admitted here PROVISIONALLY as the person who speaks for the group, until E.D. decides a group node (MICRO-PT42 report, question 2).

From em
-------

.. code-block:: python

   em.graph.edges(type='regards_as_origin')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'regards_as_origin', target)    # the contract checks the pair

