.. _type-RegistrationTransformNode:

RegistrationTransformNode
=========================

.. note::

   Generated from the datamodels (nodes 1.6.114, connections 1.6.102) for em API 1.4.0 by ``docs-api/_tools/gen_types.py``.

*The 7-parameter similarity (rotation 3x3 row-major, translation [x,y,z], positive scale) that places a produced model, with data.rms and data.residuals — the error bar, stored beside the claim rather than in a log nobody keeps.*

.. list-table::
   :widths: 25 75

   * - Class
     - ``RegistrationTransformNode``
   * - node_type
     - ``registration_transform``
   * - Parent
     - :ref:`Node <type-Node>`
   * - Label (en)
     - Registration transform
   * - Label (it)
     - Trasformazione di registrazione
   * - CIDOC
     - ``crm:E73_Information_Object``

Description
-----------

The 7-parameter similarity (rotation 3x3 row-major, translation [x,y,z], positive scale) that places a produced model, with data.rms and data.residuals — the error bar, stored beside the claim rather than in a log nobody keeps. data.crs is the frame the model lands IN; null means a site-local frame (mode 'local'), which is NOT the same sentence as an absent transform. Re-registration is a NEW node produced by a NEW crmdig:D7; the superseded one is never edited. 1.6.85 (E.D. 23 Dec 2026): data.scale\_origin says where the scale comes from — control (ground control points), prior (a LiDAR, a scale bar) or arbitrary (neither: the bundle resolved it at will) — orthogonal to the two shapes (absolute is control; local is prior or arbitrary); absent = not declared, read as «I don't know» and never as metric. 1.6.89 (decision of E.D., 25 Dec 2026): a model may carry several transforms, but only one is IN FORCE — the LAST ADDED, the one registration\_of reads (the latest birth stamp created\_at, then the order of the file); is\_metric and is\_placed read that one only, the older ones are provenance. Who placed it and when are the birth stamps every Node carries, created\_by (em:createdBy) and created\_at (prov:generatedAtTime): no field of its own.

*Italiano*: La similitudine a 7 parametri (rotazione 3x3 per righe, traslazione [x,y,z], scala positiva) che colloca un modello prodotto, con data.rms e data.residuals — la barra d'errore, conservata accanto all'affermazione anziché in un log che nessuno tiene. data.crs è il sistema di riferimento IN cui il modello si colloca; null indica un sistema locale di sito (modalità 'local'), che NON equivale a una trasformazione assente. Una nuova registrazione è un NUOVO nodo prodotto da un NUOVO crmdig:D7; quello superato non viene mai modificato. 1.6.85 (E.D. 23 dic 2026): data.scale\_origin dice da dove viene la scala — control (punti di controllo a terra), prior (un LiDAR, una barra di scala) o arbitrary (nessuno dei due: il bundle l'ha risolta a piacere) — indipendente dalle due forme (absolute è control; local è prior o arbitrary); assente = non dichiarata, letta come «non so» e mai come metrica. 1.6.89 (decisione di E.D., 25 dic 2026): un modello può portare più trasformazioni, ma una sola è IN VIGORE — l'ULTIMA AGGIUNTA, quella che legge registration\_of (lo stamp di nascita created\_at più recente, poi l'ordine del file); is\_metric e is\_placed leggono solo quella, le precedenti sono provenienza. Chi ha collocato e quando sono gli stamp di nascita che ogni Node porta, created\_by (em:createdBy) e created\_at (prov:generatedAtTime): nessun campo proprio.

Fields
------

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Field
     - Mapping / note
   * - ``date``
     - dcterms:created
   * - ``scale_origin``
     - em:scaleOrigin
   * - ``levelling_origin``
     - em:levellingOrigin
   * - ``orientation_origin``
     - em:orientationOrigin
   * - ``position_origin``
     - em:positionOrigin
   * - ``scale_sensor``
     - em:scaleSensor
   * - ``levelling_sensor``
     - em:levellingSensor
   * - ``orientation_sensor``
     - em:orientationSensor
   * - ``position_sensor``
     - em:positionSensor
   * - ``raw_values``
     - em:rawValues
   * - ``field_sources``
     - em:fieldSources

Edges
-----

**Outgoing** (this node is the source): :ref:`generic_connection <edge-generic_connection>`, :ref:`has_author <edge-has_author>`, :ref:`has_embargo <edge-has_embargo>`, :ref:`has_gcp_set <edge-has_gcp_set>`, :ref:`has_license <edge-has_license>`, :ref:`has_semantic_shape <edge-has_semantic_shape>`, :ref:`has_translation <edge-has_translation>`

**Incoming** (this node is the target): :ref:`generic_connection <edge-generic_connection>`, :ref:`has_registration_transform <edge-has_registration_transform>`, :ref:`is_about <edge-is_about>`, :ref:`studied_specifically <edge-studied_specifically>`

From em
-------

.. code-block:: python

   for n in em.graph.nodes(type='registration_transform'):   # read
       print(n.id, n.name, n.description)

   with em.write("Add a registration_transform") as tx:        # create: one step of undo
       nid = tx.add_node('registration_transform', "name", description="…")

