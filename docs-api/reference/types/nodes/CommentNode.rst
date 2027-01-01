.. _type-CommentNode:

CommentNode
===========

.. note::

   Generated from the datamodels (nodes 1.6.116, connections 1.6.104) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*A working note: a text written on the graph while it is being made — «check whether they are Tetrarchic or Augustan», «revise the connections».*

.. list-table::
   :widths: 25 75

   * - Class
     - ``CommentNode``
   * - node_type
     - ``comment``
   * - Parent
     - :ref:`Node <type-Node>`
   * - Label (en)
     - Note
   * - Label (it)
     - Nota
   * - CIDOC
     - ``E33 Linguistic Object``

Description
-----------

A working note: a text written on the graph while it is being made — «check whether they are Tetrarchic or Augustan», «revise the connections». It is about any node (a unit, a document, an epoch, a group), one or more, or about nothing yet. It is open or resolved. It is not data: chronology, life, visibility, paradata and counts do not read it, and it leaves in a public export only when asked. The Comment Node of the EM manual.

*Italiano*: Una nota di lavoro: un testo scritto sul grafo mentre lo si fa — «verificare se sono tetrarchici o augustei», «rivedere i collegamenti». Riguarda un nodo qualsiasi (un'unità, un documento, un'epoca, un gruppo), uno o più, o ancora nessuno. È aperta o risolta. Non è un dato: cronologia, vita, visibilità, paradati e conteggi non la leggono, ed esce in una pubblicazione solo se lo si chiede. È il Comment Node del manuale di EM.

Fields
------

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Mapping / note
   * - ``name``
     - P1\_is\_identified\_by
   * - ``description``
     - P3\_has\_note
   * - ``state``
     - em:noteState
   * - ``date``
     - dcterms:created
   * - ``imported_from``
     - —

Edges
-----

**Outgoing** (this node is the source): :ref:`generic_connection <edge-generic_connection>`, :ref:`has_author <edge-has_author>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_license <edge-has_license>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_translation <edge-has_translation>`, :ref:`is_about <edge-is_about>`

**Incoming** (this node is the target): :ref:`generic_connection <edge-generic_connection>`, :ref:`is_about <edge-is_about>`, :ref:`studied_specifically <edge-studied_specifically>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='comment'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a comment") as tx:        # create: one step of undo
       nid = tx.add_node('comment', "name", description="…")

