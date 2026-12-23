The list of the sources (``source_list.xlsx``)
=============================================

MICRO-PT99 (22 Dec 2026). The list of the sources is no longer a register kept
in step with the graph by hand: it is an **entry format**. Whoever works in a
library or an archive fills a sheet; the graph reads it and makes documents of
it. The truth is in the graph.

Who fills the sheet
-------------------

One row per source, in the sheet ``sources`` of the EM template
(``source_list_template.xlsx``) — or in two sheets, «Analytical Sources» and
«Comparative Sources»:

* **Name** — the identifier, ``D.01``, ``D.02``…: the document's name and its
  identity at every import. Never renumber a list already imported.
* **Description** — what the source is: the document's description.
* **Url** — the citation, the DOI or the link: the document's ``url`` as it
  is, a citation too (what an EM 1.5 document's URL held).
* **Notes** — after the description, a blank line between
  (``Description\n\nNotes: …``). The comparison at a new import is on this
  composed text: a note is never added twice, and a note written in the sheet
  after the first import is proposed as a difference.
* **original id.** — the identifier of the document in its archive or library
  (``ASR, Fondo Disegni, b.12, c.34r``): a property of the document with the
  quale ``inventory_number`` (``has_property``).
* **Type** — read through a **table of correspondences** written in the
  mapping (``value_terms`` with ``{"fields": …}``, mapping grammar 1.10): each
  value of the list gives the document's closed fields ``content_nature``,
  ``document_type``, ``document_subtype`` (``3D`` → ``3d_object`` ·
  ``spatial_documentation`` · ``3d_model``; ``engraving`` → ``2d_object``). A
  value without a correspondence **does not enter**, and the preview lists it
  (``unmapped_terms``): never guessed. The table speaks English and Italian.
  «Analisi documentale» is read as a text, with the fields of «Text»
  (MICRO-PT104, E.D. 23 Dec 2026).
* **Property that can validate** — stays in the sheet; the preview says it
  holds values.
* **Preview** — no field: the picture of a document is its file in DosCo.

MICRO-PT102 (E.D., 23 Dec 2026) decided these destinations; they hold for every
``source_list`` mapping.

The template's example row («example row — replace or delete») is never
imported. The Italian template (``Nome / Descrizione / Url …``, header in row
2) and the old ``ID / TITLE`` list are read the same way.

Who imports it
--------------

.. code-block:: python

   from s3dgraphy import api
   plan = api.source_list_plan("source_list.xlsx", graph=graph)   # nothing written
   plan["counts"]   # {'new': 24, 'same': 0, 'different': 0, 'fills': 0, 'conflicts': 0, ...}
   got = api.source_list_apply(graph, "source_list.xlsx", take_sheet=["D.02:description"])

The mapping is recognised among the registered ``source_list`` mappings
(``mappings/source_list/``: ``em_sourcelist_en``, ``em_sourcelist_it``,
``source_list_mapping``); the ``README`` sheet is skipped, the header row is
found among the first twenty rows, column names are compared without case,
spaces or punctuation. A sheet named «Analytical…» / «Comparative…» gives its
documents their ``role``. In EMStudio: *File ▸ Import ▸ Source list…*, or drop
the ``.xlsx`` on a graph.

What happens when it is imported again
--------------------------------------

The plan says, before anything is written, three outcomes:

* **new** — no document of that name: it is made;
* **already there and equal** — nothing happens;
* **already there and different** — field by field, the graph's value and the
  sheet's. An empty field of the graph is **filled** from the sheet; where the
  graph already says another thing **the graph wins**, unless the person takes
  the sheet on that entry (``take_sheet``).

Rows without an identifier, identifiers written twice and the example row are
listed and skipped — never corrected nor numbered by themselves; a name that two
documents of the graph already carry is not chosen. A re-import of the same
sheet changes nothing. What was written is ONE DTC process that names the file
(``dtc_process``, technique «source list import», ``parameters.touched``).

When a ``DosCo`` folder is beside the sheet, the plan says which documents have
their file there (``D.02_….pdf``) and which do not; the files are linked by the
DosCo door (:func:`s3dgraphy.door.dosco_plan`), which asks each document's date.

In italiano
-----------

**Chi compila il foglio.** Una riga per fonte nel foglio ``sources`` del
template EM (o nei due fogli «Analytical Sources» / «Comparative Sources»):
*Name* è l'identificativo (``D.01``) e l'identità del documento a ogni
importazione — non si rinumera un elenco già importato; *Description* la
descrizione; *Url* la citazione, il DOI o il link, così com'è. *Notes* va in
coda alla descrizione, dopo una riga vuota («Notes: …», «Note: …» nel template
italiano): il confronto è sul testo composto, quindi una nota non entra mai due
volte e una nota scritta dopo si propone come differenza. *original id.* («id.
originario») è una proprietà del documento con la quale ``inventory_number``.
*Type* («Tipo») passa per la tabella di corrispondenze scritta nella mappatura
(``value_terms`` con ``fields``): ogni valore dà i campi chiusi del documento
(``content_nature``, ``document_type``, ``document_subtype``); un valore senza
corrispondenza non entra e l'anteprima lo elenca. «Analisi documentale» si legge come un testo, con i campi di «Text» (MICRO-PT104). *Property that can validate*
resta nel foglio, detto nell'anteprima; *Preview* non ha campo: l'immagine è il
file in DosCo. La riga d'esempio del template non entra (decisioni di E.D., 23
dicembre 2026, MICRO-PT102).

**Chi lo importa.** ``api.source_list_plan`` dice che cosa succederebbe,
``api.source_list_apply`` scrive; in EMStudio *File ▸ Importa ▸ Elenco delle
fonti…* o trascinando l'``.xlsx`` sul grafo: un'anteprima, poi «Importa», un solo
passo di annulla.

**Che cosa succede reimportandolo.** Nuovi, già presenti e uguali, già presenti
e diversi (campo per campo). Il foglio riempie i vuoti; dove il grafo dice già
un'altra cosa vince il grafo, salvo che la persona scelga il foglio su quella
voce. Righe senza identificativo, identificativi doppi e riga d'esempio:
elencati e saltati. Reimportare lo stesso foglio non cambia niente.
