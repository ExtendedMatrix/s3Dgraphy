.. _type-CidocEntityNode:

CidocEntityNode
===============

.. note::

   Generated from the datamodels (nodes 1.6.120, connections 1.6.105) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*A node of a class of the CIDOC family (CIDOC-CRM 7.1.3, CRMarchaeo 2.1.1, CRMsci 3.2, CRMdig 5.0, CRMinf 1.2.1, CRMgeo 2.0.1) that no EM type implements: an institution (E74 Group), a material as a thing (E57), a type (E55), a procedure (E29), a dimension (E54), a period read from a catalogue (E4) before a person validates it.*

.. list-table::
   :widths: 25 75

   * - Class
     - ``CidocEntityNode``
   * - node_type
     - ``cidoc_entity``
   * - Parent
     - :ref:`Node <type-Node>`
   * - Label (en)
     - CIDOC entity
   * - Label (it)
     - Entità CIDOC
   * - CIDOC
     - ``E1 CRM Entity``

Description
-----------

A node of a class of the CIDOC family (CIDOC-CRM 7.1.3, CRMarchaeo 2.1.1, CRMsci 3.2, CRMdig 5.0, CRMinf 1.2.1, CRMgeo 2.0.1) that no EM type implements: an institution (E74 Group), a material as a thing (E57), a type (E55), a procedure (E29), a dimension (E54), a period read from a catalogue (E4) before a person validates it. Its node\_type IS its class, in the compact name of the CIDOC registry (crm:E74\_Group): no field in data carries it. One node per name AND class. Linked by CIDOC relations (an edge whose type is a property of the registry, allowed by its domain and range) or by generic\_connection. Drawn with the glyph of its FAMILY (the registry declares the family of every class; the glyphs are MICRO-PT66).

*Italiano*: Un nodo di una classe della famiglia CIDOC (CIDOC-CRM 7.1.3, CRMarchaeo 2.1.1, CRMsci 3.2, CRMdig 5.0, CRMinf 1.2.1, CRMgeo 2.0.1) che nessun tipo EM implementa: un ente (E74 Group), un materiale come cosa (E57), un tipo (E55), un procedimento (E29), una dimensione (E54), un periodo letto da un catalogo (E4) prima che una persona lo validi. Il suo node\_type È la sua classe, nel nome compatto del registro CIDOC (crm:E74\_Group): nessun campo del data la porta. Un nodo per nome E classe. Collegato da relazioni CIDOC (un arco il cui tipo è una proprietà del registro, ammessa dal suo dominio e codominio) o da generic\_connection. Disegnato con il glifo della sua FAMIGLIA (il registro dichiara la famiglia di ogni classe; i glifi sono il MICRO-PT66).

Fields
------

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Mapping / note
   * - ``labels``
     - rdfs:label
   * - ``alt_labels``
     - skos:altLabel
   * - ``vocabulary``
     - —
   * - ``version``
     - —
   * - ``name``
     - P1\_is\_identified\_by
   * - ``description``
     - P3\_has\_note

Edges
-----

**Outgoing** (this node is the source): :ref:`generic_connection <edge-generic_connection>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_license <edge-has_license>`, :ref:`has_property <edge-has_property>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_translation <edge-has_translation>`

**Incoming** (this node is the target): :ref:`generic_connection <edge-generic_connection>`, :ref:`is_about <edge-is_about>`, :ref:`studied_specifically <edge-studied_specifically>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='cidoc_entity'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a cidoc_entity") as tx:        # create: one step of undo
       nid = tx.add_node('cidoc_entity', "name", description="…")

