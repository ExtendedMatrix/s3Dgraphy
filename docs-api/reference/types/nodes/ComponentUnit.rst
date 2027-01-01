.. _type-ComponentUnit:

ComponentUnit
=============

.. note::

   Generated from the datamodels (nodes 1.6.115, connections 1.6.102) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*Component: a CONSTITUENT ELEMENT of a unit that is neither a special find (SF) nor a repositioned find (RSF) — the binder of a wall, a brick observed on its own, the stones of a facing when they are described apart from the wall.*

.. list-table::
   :widths: 25 75

   * - Class
     - ``ComponentUnit``
   * - node_type
     - ``COMP``
   * - Parent
     - :ref:`StratigraphicNode <type-StratigraphicNode>`
   * - Label (en)
     - Component
   * - Label (it)
     - Componente
   * - CIDOC
     - ``A2 Stratigraphic Volume Unit``

Description
-----------

Component: a CONSTITUENT ELEMENT of a unit that is neither a special find (SF) nor a repositioned find (RSF) — the binder of a wall, a brick observed on its own, the stones of a facing when they are described apart from the wall. It is part of the unit that holds it (is\_part\_of), as SF and RSF are; no new relation. Reused tiles and a re-walled capital stay RSF: they had a life before. ONE TYPE whose forms are its subclasses, as the family does with US/serSU and US/USD: serCOMP (a series of equal components, the bricks of a wall), COMPD (known only from documents), serCOMPD; the reconstructive form is only reserved (reserved\_forms). Stays OUT of the tabular lists of the units by default (counts, tables, row exports: in\_unit\_lists false); s3dgraphy.components.units(graph, include\_components=True) and the include\_components argument of the row exporters put it back. It is a full node all the same: proxy, qualia, highlighting.

*Italiano*: Componente: un ELEMENTO COSTITUTIVO di un'unità che non è un reperto speciale (SF) né un reperto riposizionato (RSF) — il legante di un muro, un mattone osservato a parte, le pietre di un paramento quando sono descritte a parte dal muro. È parte dell'unità che lo contiene (is\_part\_of), come SF e RSF; nessuna relazione nuova. Le tegole riusate e un capitello rimurato restano RSF: avevano una vita prima. UN TIPO SOLO, le cui forme sono sue sottoclassi, come la famiglia fa con US/serSU e US/USD: serCOMP (una serie di componenti uguali, i mattoni di un muro), COMPD (noto solo da documenti), serCOMPD; la forma ricostruttiva è solo riservata (reserved\_forms). Resta FUORI dagli elenchi tabellari delle unità per impostazione predefinita (conteggi, tabelle, esportazioni a righe: in\_unit\_lists false); s3dgraphy.components.units(graph, include\_components=True) e l'argomento include\_components degli esportatori a righe lo rimettono dentro. È comunque un nodo pieno: proxy, qualie, evidenziazione.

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

**Outgoing** (this node is the source): :ref:`abuts <edge-abuts>`, :ref:`bonded_to <edge-bonded_to>`, :ref:`changed_from <edge-changed_from>`, :ref:`cuts <edge-cuts>`, :ref:`equals <edge-equals>`, :ref:`fills <edge-fills>`, :ref:`generic_connection <edge-generic_connection>`, :ref:`has_author <edge-has_author>`, :ref:`has_digital_twin <edge-has_digital_twin>`, :ref:`has_documentation <edge-has_documentation>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_first_epoch <edge-has_first_epoch>`, :ref:`has_geoposition <edge-has_geoposition>`, :ref:`has_license <edge-has_license>`, :ref:`has_linked_resource <edge-has_linked_resource>`, :ref:`has_paradata_nodegroup <edge-has_paradata_nodegroup>`, :ref:`has_property <edge-has_property>`, :ref:`has_representation_model <edge-has_representation_model>`, :ref:`has_same_time <edge-has_same_time>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_timebranch <edge-has_timebranch>`, :ref:`has_translation <edge-has_translation>`, :ref:`is_after <edge-is_after>`, :ref:`is_bonded_to <edge-is_bonded_to>`, :ref:`is_in_activity <edge-is_in_activity>`, :ref:`is_in_functional_unit <edge-is_in_functional_unit>`, :ref:`is_in_location <edge-is_in_location>`, :ref:`is_in_timebranch <edge-is_in_timebranch>`, :ref:`is_part_of <edge-is_part_of>`, :ref:`is_physically_equal_to <edge-is_physically_equal_to>`, :ref:`overlies <edge-overlies>`, :ref:`survive_in_epoch <edge-survive_in_epoch>`

**Incoming** (this node is the target): :ref:`abuts <edge-abuts>`, :ref:`bonded_to <edge-bonded_to>`, :ref:`changed_from <edge-changed_from>`, :ref:`cuts <edge-cuts>`, :ref:`equals <edge-equals>`, :ref:`extracted_from <edge-extracted_from>`, :ref:`fills <edge-fills>`, :ref:`generic_connection <edge-generic_connection>`, :ref:`has_same_time <edge-has_same_time>`, :ref:`is_about <edge-is_about>`, :ref:`is_after <edge-is_after>`, :ref:`is_bonded_to <edge-is_bonded_to>`, :ref:`is_physically_equal_to <edge-is_physically_equal_to>`, :ref:`overlies <edge-overlies>`, :ref:`sampled_from <edge-sampled_from>`, :ref:`studied_specifically <edge-studied_specifically>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='COMP'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a COMP") as tx:        # create: one step of undo
       nid = tx.add_node('COMP', "name", description="…")

