.. _edge-studied_specifically:

studied_specifically
====================

.. note::

   Generated from the datamodels (nodes 1.6.115, connections 1.6.103) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links an HC9 Study to an item it specifically investigated — a unit, a work, a document, an actor, an event — related to the heritage the study was about (study\_about\_heritage, HP23).*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Studied specifically
   * - Label (it)
     - Ha studiato in particolare
   * - Reverse
     - ``was_studied_by``
   * - Source
     - :ref:`StudyNode <type-StudyNode>`
   * - Target
     - :ref:`Node <type-Node>`
   * - CIDOC
     - ``hdto:HP26_studied_specifically``

Description
-----------

Links an HC9 Study to an item it specifically investigated — a unit, a work, a document, an actor, an event — related to the heritage the study was about (study\_about\_heritage, HP23). HDT-O HP26 per HDT-O v1.1 (https://echoes-eccch.github.io/HDTO-Heritage-Digital-Twin-Ontology/html/HDT\_v1.1.html): «should only be used if the HC1 documented by HP23 was not the direct object of investigation». In EM (E.D., 11 Dec 2026) the study uses HP23 for the heritage and HP26 for the specific object: being in the graph is not enough to be an object of the study.

From em
-------

.. code-block:: python

   em.graph.edges(type='studied_specifically')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'studied_specifically', target)    # the contract checks the pair

