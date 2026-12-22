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
* **Url** — the citation, the DOI or the link: the document's ``url`` (what an
  EM 1.5 document's URL held).
* **Property that can validate**, **original id.**, **Type**, **Preview**,
  **Notes** — kept in the sheet; they do not enter the graph yet (their
  destination is an open decision, see the mapping's ``excluded_columns``).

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
descrizione; *Url* la citazione, il DOI o il link. Le altre colonne restano nel
foglio finché non si decide dove vanno. La riga d'esempio del template non entra.

**Chi lo importa.** ``api.source_list_plan`` dice che cosa succederebbe,
``api.source_list_apply`` scrive; in EMStudio *File ▸ Importa ▸ Elenco delle
fonti…* o trascinando l'``.xlsx`` sul grafo: un'anteprima, poi «Importa», un solo
passo di annulla.

**Che cosa succede reimportandolo.** Nuovi, già presenti e uguali, già presenti
e diversi (campo per campo). Il foglio riempie i vuoti; dove il grafo dice già
un'altra cosa vince il grafo, salvo che la persona scelga il foglio su quella
voce. Righe senza identificativo, identificativi doppi e riga d'esempio:
elencati e saltati. Reimportare lo stesso foglio non cambia niente.
