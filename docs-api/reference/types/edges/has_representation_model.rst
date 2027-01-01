.. _edge-has_representation_model:

has_representation_model
========================

.. note::

   Generated from the datamodels (nodes 1.6.115, connections 1.6.103) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Connects an epoch with its representation model: epoch → has\_representation\_model → RM, always in this direction — the RM is the model of that epoch (1.6.86, MICRO-COL3).*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Has representation model
   * - Label (it)
     - Ha modello di rappresentazione
   * - Reverse
     - ``is_representation_model_of``
   * - Source
     - :ref:`EpochNode <type-EpochNode>`, :ref:`StratigraphicNode <type-StratigraphicNode>`, :ref:`DocumentNode <type-DocumentNode>`
   * - Target
     - :ref:`RepresentationModelNode <type-RepresentationModelNode>`, :ref:`RepresentationModelNodeGroup <type-RepresentationModelNodeGroup>`
   * - CIDOC
     - ``P138i_has_representation``

Description
-----------

Connects an epoch with its representation model: epoch → has\_representation\_model → RM, always in this direction — the RM is the model of that epoch (1.6.86, MICRO-COL3). Document → has\_representation\_model → RM (or → RM container) says only from which document the model comes. The old RM → has\_first\_epoch → epoch is read and written canonical when the RM moves. A stratigraphic unit is not what an RM represents: it is VISIBLE in a model (the bond goes to the model or to its document), and unit → has\_representation\_model → RM is read in older files only (read\_only\_sources).

From em
-------

.. code-block:: python

   em.graph.edges(type='has_representation_model')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'has_representation_model', target)    # the contract checks the pair

