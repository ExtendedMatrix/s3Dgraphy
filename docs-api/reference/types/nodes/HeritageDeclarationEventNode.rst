.. _type-HeritageDeclarationEventNode:

HeritageDeclarationEventNode
============================

.. note::

   Generated from the datamodels (nodes 1.6.119, connections 1.6.105) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*HC12 Heritage Declaration Event (HDT-O v1.1): the statement activity that leads to the identification and declaration of an E70 Thing as an HC1 Heritage Entity because of its accepted value and contribution to society, knowledge and/or culture — carried out by legal committees and authorities that decide, report and designate heritage entities following a guideline and specific criteria (the UNES…*

.. list-table::
   :widths: 25 75

   * - Class
     - ``HeritageDeclarationEventNode``
   * - node_type
     - ``heritage_declaration``
   * - Parent
     - :ref:`Node <type-Node>`
   * - Label (en)
     - Heritage Declaration Event
   * - Label (it)
     - Dichiarazione patrimoniale
   * - CIDOC
     - ``hdto:HC12_Heritage_Declaration_Event``

Description
-----------

HC12 Heritage Declaration Event (HDT-O v1.1): the statement activity that leads to the identification and declaration of an E70 Thing as an HC1 Heritage Entity because of its accepted value and contribution to society, knowledge and/or culture — carried out by legal committees and authorities that decide, report and designate heritage entities following a guideline and specific criteria (the UNESCO listing of the Dresden Elbe Valley in 2004, its de-listing in 2009). It initiates (HP16) or terminates (HP17) an HC10 Heritage Valuation: a valuation terminated by a declaration is no longer in force, and a work whose valuations are all terminated loses its crown. HDT-O-view node: not shown in the stratigrapher palette.

*Italiano*: HC12 Heritage Declaration Event (HDT-O v1.1): l'atto di dichiarazione che porta a identificare e dichiarare una E70 Thing come HC1 Heritage Entity per il suo valore riconosciuto e il suo contributo alla società, alla conoscenza e/o alla cultura — compiuto da commissioni e autorità che decidono, riferiscono e designano i beni secondo una linea guida e criteri specifici (l'iscrizione UNESCO della valle dell'Elba a Dresda nel 2004, la sua cancellazione nel 2009). Apre (HP16) o chiude (HP17) una HC10 Heritage Valuation: una valutazione chiusa da una dichiarazione non è più in vigore, e un work le cui valutazioni sono tutte chiuse perde la corona. Nodo della vista HDT-O: non compare nella palette dello stratigrafo.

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

Edges
-----

**Outgoing** (this node is the source): :ref:`generic_connection <edge-generic_connection>`, :ref:`has_author <edge-has_author>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_license <edge-has_license>`, :ref:`has_property <edge-has_property>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_translation <edge-has_translation>`, :ref:`initiated <edge-initiated>`, :ref:`terminated <edge-terminated>`

**Incoming** (this node is the target): :ref:`generic_connection <edge-generic_connection>`, :ref:`is_about <edge-is_about>`, :ref:`studied_specifically <edge-studied_specifically>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='heritage_declaration'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a heritage_declaration") as tx:        # create: one step of undo
       nid = tx.add_node('heritage_declaration', "name", description="…")

