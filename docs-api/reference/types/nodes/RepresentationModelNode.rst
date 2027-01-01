.. _type-RepresentationModelNode:

RepresentationModelNode
=======================

.. note::

   Generated from the datamodels (nodes 1.6.115, connections 1.6.103) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Representation model of an epoch: a 3D model (or a spatialized image) of the place as it was in one epoch, bound by the epoch (epoch → has\_representation\_model → RM, crm:P138i\_has\_representation); the document it comes from points at it too.*

.. list-table::
   :widths: 25 75

   * - Class
     - ``RepresentationModelNode``
   * - node_type
     - ``representation_model``
   * - Parent
     - :ref:`RepresentationNode <type-RepresentationNode>`
   * - Label (en)
     - Representation Model
   * - Label (it)
     - Modello di rappresentazione
   * - CIDOC
     - ``crmdig:D1_Digital_Object``

Description
-----------

Representation model of an epoch: a 3D model (or a spatialized image) of the place as it was in one epoch, bound by the epoch (epoch → has\_representation\_model → RM, crm:P138i\_has\_representation); the document it comes from points at it too. Stratigraphic units are VISIBLE in a model, they are not what the RM represents: their bond goes to the model or to its document, and where they are seen is said by the annotation.

*Italiano*: Modello di rappresentazione di un'epoca: un modello 3D (o un'immagine spazializzata) del luogo com'era in un'epoca, legato dall'epoca (epoca → has\_representation\_model → RM, crm:P138i\_has\_representation); vi punta anche il documento da cui viene. Le unità stratigrafiche sono VISIBILI in un modello, non sono ciò che l'RM rappresenta: il loro legame va al modello o al suo documento, e dove si vedono lo dice l'annotazione.

Fields
------

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Mapping / note
   * - ``acquired``
     - date
   * - ``valid_until``
     - date
   * - ``name``
     - P1\_is\_identified\_by
   * - ``description``
     - P3\_has\_note
   * - ``type``
     - P2\_has\_type
   * - ``frame``
     - —
   * - ``transform``
     - position: em:position, rotation: em:rotationDegrees, rotation\_order: em:rotationOrder, scale: em:scale, up\_axis: em:upAxis, pivot: em:pivot

Edges
-----

**Outgoing** (this node is the source): :ref:`generic_connection <edge-generic_connection>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_first_epoch <edge-has_first_epoch>`, :ref:`has_geoposition <edge-has_geoposition>`, :ref:`has_license <edge-has_license>`, :ref:`has_linked_resource <edge-has_linked_resource>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_translation <edge-has_translation>`, :ref:`is_in_representation_model_group <edge-is_in_representation_model_group>`, :ref:`survive_in_epoch <edge-survive_in_epoch>`

**Incoming** (this node is the target): :ref:`generic_connection <edge-generic_connection>`, :ref:`has_digital_object_part <edge-has_digital_object_part>`, :ref:`has_representation_model <edge-has_representation_model>`, :ref:`is_about <edge-is_about>`, :ref:`is_on_resource <edge-is_on_resource>`, :ref:`studied_specifically <edge-studied_specifically>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='representation_model'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a representation_model") as tx:        # create: one step of undo
       nid = tx.add_node('representation_model', "name", description="…")

