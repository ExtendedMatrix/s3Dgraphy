.. _edge-study_about_heritage:

study_about_heritage
====================

.. note::

   Generated from the datamodels (nodes 1.6.120, connections 1.6.105) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links an HC9 Study to the HC1 Heritage Entity it investigated.*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Study is about heritage entity
   * - Label (it)
     - Lo studio riguarda l'entità patrimoniale
   * - Reverse
     - ``was_subject_of_study``
   * - Source
     - :ref:`StudyNode <type-StudyNode>`
   * - Target
     - :ref:`HeritageEntityNode <type-HeritageEntityNode>`, :ref:`FunctionalUnitNodeGroup <type-FunctionalUnitNodeGroup>`
   * - CIDOC
     - ``hdto:HP23_was_about · P16_used_specific_object``

Description
-----------

Links an HC9 Study to the HC1 Heritage Entity it investigated. HDT-O HP23 per ECHOES D7.1. 1.6.67 (MICRO-PT42, E.D. 11 Dec 2026): the target may also be a WORK (FunctionalUnitNodeGroup), which acts as the HC1 of the graph when crowned (s3dgraphy.heritage); the specific object of the study goes with studied\_specifically (HP26).

From em
-------

.. code-block:: python

   em.graph.edges(type='study_about_heritage')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'study_about_heritage', target)    # the contract checks the pair

