.. _edge-is_referred_to_by:

is_referred_to_by
=================

.. note::

   Generated from the datamodels (nodes 1.6.118, connections 1.6.105) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links a WORK (FunctionalUnitNodeGroup) or a STUDY (StudyNode) to a DOCUMENT that speaks of it — its LITERATURE, the entry of an annotated bibliography (MICRO-PT46, E.D.*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Is referred to by
   * - Label (it)
     - È citato in
   * - Reverse
     - ``refers_to``
   * - Source
     - :ref:`FunctionalUnitNodeGroup <type-FunctionalUnitNodeGroup>`, :ref:`StudyNode <type-StudyNode>`
   * - Target
     - :ref:`DocumentNode <type-DocumentNode>`
   * - CIDOC
     - ``P67i_is_referred_to_by``

Description
-----------

Links a WORK (FunctionalUnitNodeGroup) or a STUDY (StudyNode) to a DOCUMENT that speaks of it — its LITERATURE, the entry of an annotated bibliography (MICRO-PT46, E.D. 12 Dec 2026: «la bibliografia si aggancia sia allo studio sia al work»). Distinct from the chain of the paradata: property → extractor → document is the PROOF of a statement (has\_data\_provenance, extracted\_from, has\_documentation); this edge says only that the document is literature on the work or on the study, whether or not anything was extracted from it. The ANNOTATION — why that text matters for THAT work — is on the edge (attributes.annotation), not on the document: one publication says different things of the temple and of the province. The literature of the works that contain a work is INHERITED by computation (s3dgraphy.bibliography.inherited\_bibliography: the temple inherits the town's, the town the province's), never written again on the inner work. The document is typically typed publication (data.document\_type bibliographic\_documentation, data.document\_subtype publication, em\_document\_types 2.3): its citation is its name, its DOI or URL its url.

From em
-------

.. code-block:: python

   em.graph.edges(type='is_referred_to_by')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'is_referred_to_by', target)    # the contract checks the pair

