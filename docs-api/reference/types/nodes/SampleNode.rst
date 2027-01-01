.. _type-SampleNode:

SampleNode
==========

.. note::

   Generated from the datamodels (nodes 1.6.116, connections 1.6.104) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*A sample (crmsci:S13 Sample): an amount of matter taken from a stratigraphic unit, a cut or a find to be analysed — 10 kg of sediment for flotation (S041), charcoal from the basal lens for radiocarbon (S042), an oriented block for micromorphology (S043), 50 ml for pollen (S044).*

.. list-table::
   :widths: 25 75

   * - Class
     - ``SampleNode``
   * - node_type
     - ``sample``
   * - Parent
     - :ref:`Node <type-Node>`
   * - Label (en)
     - Sample
   * - Label (it)
     - Campione
   * - CIDOC
     - ``crmsci:S13_Sample``

Description
-----------

A sample (crmsci:S13 Sample): an amount of matter taken from a stratigraphic unit, a cut or a find to be analysed — 10 kg of sediment for flotation (S041), charcoal from the basal lens for radiocarbon (S042), an oriented block for micromorphology (S043), 50 ml for pollen (S044). Python: SampleNode (node\_type='sample'), its name the sample's number. Tied to the unit, the cut or the find (SF, RSF; never a virtual unit) it comes from by sampled\_from (one or more). THE TAKING STAYS IN THE NODE (E.D., 15 Dec 2026): the date (absolute\_time\_start), who took it (has\_author → AuthorNode), where (position in words, absolute\_position, elevation), how oriented (orientation), how much (weight, volume — a quantity with its unit; absent = not measured: the box stays empty, no number is guessed, and the sample's observations say it in words, «weight not measured» — a PropertyNode cannot carry a comment beside its value, its description mirrors it), the material (material\_type) and the analysis it is meant for (planned\_analysis, a term of em-sample-analysis, repeatable) are its PropertyNodes; nothing of it goes in data. THE SAMPLING GROUP is an identifier on each sample (sampling\_group) and the mark «control sample» (control\_sample, the sample taken outside the feature to compare with): no group node. In RDF the taking is an S2 Sample Taking of its own (<sample>/taking: O3 sampled from the unit, O5 removed the sample, P14 carried out by the author, P4 its date); the working graph stays lean.

*Italiano*: Un campione (crmsci:S13 Sample): una quantità di materia prelevata da un'unità stratigrafica, da un taglio o da un reperto per essere analizzata — 10 kg di sedimento per la flottazione (S041), carbone dalla lente basale per il radiocarbonio (S042), un blocco orientato per la micromorfologia (S043), 50 ml per i pollini (S044). Python: SampleNode (node\_type='sample'), il nome è il numero del campione. È legato all'unità, al taglio o al reperto (SF, RSF; mai un'unità virtuale) da cui proviene da sampled\_from (uno o più). IL PRELIEVO RESTA NEL NODO (E.D., 15 dic 2026): la data (absolute\_time\_start), chi l'ha fatto (has\_author → AuthorNode), dove (posizione a parole, absolute\_position, elevation), come è orientato (orientation), quanto (weight, volume — una quantità con la sua unità; assente = non misurato: la casella resta vuota, nessun numero è indovinato, e le osservazioni del campione lo dicono a parole, «peso non misurato» — una PropertyNode non può portare un commento accanto al valore, la sua descrizione lo specchia), il materiale (material\_type) e l'analisi a cui è destinato (planned\_analysis, un termine di em-sample-analysis, ripetibile) sono sue PropertyNode; niente va nel data. IL GRUPPO DI CAMPIONATURA è un identificativo su ogni campione (sampling\_group) più il segno «campione di controllo» (control\_sample, il campione preso fuori dalla struttura per il confronto): nessun nodo gruppo. In RDF il prelievo è un S2 Sample Taking a parte (<campione>/taking: O3 prelevato da l'unità, O5 ha rimosso il campione, P14 eseguito da l'autore, P4 la sua data); il grafo di lavoro resta snello.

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

**Outgoing** (this node is the source): :ref:`generic_connection <edge-generic_connection>`, :ref:`has_author <edge-has_author>`, :ref:`has_documentation <edge-has_documentation>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_license <edge-has_license>`, :ref:`has_linked_resource <edge-has_linked_resource>`, :ref:`has_property <edge-has_property>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_translation <edge-has_translation>`, :ref:`sampled_from <edge-sampled_from>`

**Incoming** (this node is the target): :ref:`generic_connection <edge-generic_connection>`, :ref:`is_about <edge-is_about>`, :ref:`studied_specifically <edge-studied_specifically>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='sample'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a sample") as tx:        # create: one step of undo
       nid = tx.add_node('sample', "name", description="…")

