.. _edge-changed_from:

changed_from
============

.. note::

   Generated from the datamodels (nodes 1.6.117, connections 1.6.104) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Represents an object that changes over time.*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Changed from
   * - Label (it)
     - Trasformato da
   * - Reverse
     - ``changed_to``
   * - Source
     - :ref:`StratigraphicNode <type-StratigraphicNode>`, :ref:`LandscapeUnitNode <type-LandscapeUnitNode>`, :ref:`LocationNodeGroup <type-LocationNodeGroup>`, :ref:`FunctionalUnitNodeGroup <type-FunctionalUnitNodeGroup>`
   * - Target
     - :ref:`StratigraphicNode <type-StratigraphicNode>`, :ref:`LandscapeUnitNode <type-LandscapeUnitNode>`, :ref:`LocationNodeGroup <type-LocationNodeGroup>`, :ref:`FunctionalUnitNodeGroup <type-FunctionalUnitNodeGroup>`
   * - CIDOC
     - ``P123i_resulted_from · AP4_produced_surface (was_surface_produced_by)``

Description
-----------

Represents an object that changes over time. Between two STRATIGRAPHIC units (the dotted line of the GraphML) it says a change of POSITION IN SPACE (E.D., 22 Nov 2026): the matter moved — the capital of the colonnade walled up as an RSF in a channel, the block dismantled and rebuilt, the anastylosis. It runs from the unit in the NEW position to the unit in the ORIGINAL one (often a USV/s or a USD, because that position is reconstructed) and reads as its name: «RSF 120b changed from USV/s 120» — the sense of is\_after (the later towards the earlier), of crm:P123i\_resulted\_from and of the chain between works (corrected 22 Dec 2026, MICRO-PT98: the note of 22 Nov said the opposite of what every reader and writer of the library already did; s3dgraphy.functional\_units.changed\_from\_reversed proposes to turn an arc drawn the other way, never silently); by convention US-b changed\_from US: the INSTANCE CHAIN of one object across its positions — the same capital as an SF found today, as the USD of its collapse, as a US — or a VSF — in its Roman place. Each instance is a unit with what a unit has: its epochs, its own position for that epoch, its conservation\_state property. The POSITION is on its proxy: its geometry property, whose SemanticShape carries only the transform (connections 1.6.87); a find (SF, VSF, RSF, serVSF) has it on its model, has\_representation\_model\_sf. No representation model is bound to a unit for it: an RM is the model of an epoch, and the unit → RM with a transform is read in older files only. The proxy's geometry is ONE (the geometry property of one instance), the placement is per instance. An earlier instance is an SF only when the piece is estimated equal to the ancient one; otherwise it is a VSF. THE NEWER UNIT BEHAVES AS THE CONTINUITY NODE OF THE OLDER (E.D., 28 Dec 2026): until the newer takes over, the older is there; when the newer is there, the older is gone. The end of the older unit is computed (s3dgraphy.unit\_life), no continuity node is written: it is in every epoch before the one the newer is born in, and when both are born in one epoch it ends at the date of the newer. Of several units changed from one, the first that takes over closes it. A continuity node on the older unit BEFORE the newer begins stands: the piece was taken away, then put back, and in between it is not there. The newer unit always has a proxy of its own: with the pose alone when the shape did not change (the geometry is read along the chain), with its own geometry when it did. A CHANGE OF FUNCTION WITHOUT DISPLACEMENT is not a changed\_from: the same unit, in the same place, is a member (is\_in\_functional\_unit) of several functional units — the wall of the villa, then of the castle — and each membership is an INSTANCE whose interval is computed (s3dgraphy.functional\_units.instances). A unit that merely survives is one node, alive until today unless an action takes it away, not a chain. Between two FunctionalUnitNodeGroup it is the chain of identities (change\_type transformation). Read by s3dgraphy.spatiotemporal.epoch\_instances (connections 1.6.46); the graphs drawn before 1.6.57 are reviewed by s3dgraphy.functional\_units.changed\_from\_to\_review.

From em
-------

.. code-block:: python

   em.graph.edges(type='changed_from')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'changed_from', target)    # the contract checks the pair

