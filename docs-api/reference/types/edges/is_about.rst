.. _edge-is_about:

is_about
========

.. note::

   Generated from the datamodels (nodes 1.6.115, connections 1.6.103) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Links a working NOTE (CommentNode) to what it speaks of: a unit, a document, an epoch, a group, any node of the graph.*

.. list-table::
   :widths: 25 75

   * - Label (en)
     - Is about
   * - Label (it)
     - Riguarda
   * - Reverse
     - ``is_subject_of``
   * - Source
     - :ref:`CommentNode <type-CommentNode>`
   * - Target
     - :ref:`Node <type-Node>`
   * - CIDOC
     - ``P129_is_about``

Description
-----------

Links a working NOTE (CommentNode) to what it speaks of: a unit, a document, an epoch, a group, any node of the graph. A note may be about several nodes, one edge each, or about none (0,n); a node may have any number of notes (0,n). 1.6.89 (MICRO-COL8, E.D. 28 Dec 2026). No calculation reads it: it says nothing of the node it reaches.

From em
-------

.. code-block:: python

   em.graph.edges(type='is_about')                  # read
   with em.write("Link") as tx:
       tx.add_edge(source, 'is_about', target)    # the contract checks the pair

