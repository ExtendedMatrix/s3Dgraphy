# Changelog

All notable changes to **s3dgraphy** are documented here.

## [Unreleased] — after 1.6.0.dev34 (MICRO un solo vocabolario, 4 October 2026)

### Changed
- **Three things Enzo Cocca found on the dev260** (MICRO-ENZ1, decisions of E.D., 2 January 2027; qualia 1.6.44).
  (1) **The readers of a term read the node E55.** The three STARC reds of em-profiles came from the package's tests,
  which looked for `data.concept`; the library's readers (`pictorial`, `layer_nature`, sampling, source lists, RDF)
  already read `crm:P2_has_type` with the graph. The package's tests change (`terms.term_of(node, graph)`); three
  notes of the library that still said `data.concept` are corrected. (2) **In a container split by saggio each graph
  has its own `GraphNode`, `<graph_id>_graphroot`, with its own name, and its own study.** pyArchInit's projector
  makes the graph-self node and the study on the site's graph before it is split (`hdto.propose_study_code`); the
  split copied them into every saggio with the same id, and since GN1 naming a graph named that shared node: one id,
  two names. The name of the site stays with its place. The graph of the units in no saggio has the site's slug as
  its `graph_id`, as its key in the container. (3) **The elevations are absolute, one quale with its limits.**
  `elevation` is the one elevation (metres above sea level); a lowest and a highest elevation are the two limits of
  that measure (`data.range`, a column's `range_limit`); the column of a wall is told by `when_unit_type`. The seven
  `elevation_*` qualia are **deprecated, not removed**, each with `replaced_by`; `terms.deprecated_quale` reads it and
  `validate_mapping` warns on a column that names one. Where a property has a column of its single value and columns
  of its limits, a single value goes back to its own column only and two limits never into it; a row with both is
  read by its limits, and a warning counts it. No migration: the data of today are trials, they are imported again.
  `tests/test_enz1_lettori_del_termine.py`, `tests/test_enz1_nodo_graph_nei_saggi.py`, `tests/test_enz1_quote.py`.
- **The name of a graph reaches everybody in the room: it is the name of its `GraphNode`** (MICRO-GN1, decision of E.D.,
  1 January 2027; no datamodel change). The name lived in the header of the section, which no operation can address: who
  renamed the graph in a room renamed only their own copy. New: **`api.graph_name(graph_or_section)`**, the one reading,
  and **`api.set_graph_name(graph_or_section, name, author=, at=)`**, the one way to rename, which returns
  `{before, name, node_id, changed, ops}` (module `s3dgraphy.graph_names`). The header is still written, equal to the
  node once the graph has been named; an operation on the node's name moves it; `Graph.name` follows the node, and
  assigning it changes the node. A graph without the node receives `<graph_id>_graphroot` at its first rename. Opening a
  file changes nothing. **In the CRDT the name of a graph node is dated only by its own clock**, never by the birth or
  the last hand of the node: «Graph», put there by the program, no longer beats a name somebody gave. A file whose
  header was left behind opens with the node's name, and the opening says both. An operation on `graph_id` is refused
  with `code: "graph_id_fixed"` (new optional key `code` in the answer of `apply_op`). Fixed: `declare_hdto` named the
  proposition set «{}» or «{'default': …}» when the name of the graph was a dictionary. Guide: `docs/graph-name.md`.
  `tests/test_gn1_il_nome_del_grafo.py`, `tests/fixtures/graph-name-parity.json`.
- **Litres and millilitres leave with their QUDT name; `FT2` in the note of the area** (MICRO-SMK6, 2 January 2027;
  decision of E.D., 1 January 2027, 22:31, on questions 1 and 2 of SMK5; node datamodel 1.6.120, text only).
  `MEASURE_UNIT_IRI` now knows `l` and `ml` (`unit:L`, `unit:MilliL`), names checked on
  `http://qudt.org/vocab/unit/`. **A volume in litres or millilitres changes IRI**: its `crm:P91_has_unit` was
  `s3d:unit_l` or `s3d:unit_ml`; now it is the QUDT unit (still typed `crm:E58_Measurement_Unit` and labelled with the
  unit as written). A reader that looked for `s3d:unit_l` must look for `unit:L`. The importer reads both forms back as
  the same units: em.json → RDF → em.json is the same for a volume in l and one in ml. The note of
  `AnnotationRegionNode.area` lists `FT2` with the other units of an area. `tests/test_smk6_litri.py`.
- **The term of a value is a relation, `crm:P2_has_type`, to the node of the concept** (MICRO-VOC1, decision of E.D.,
  29 December 2026, 16:08; node datamodel 1.6.119; no new node type, no new edge, em.ttl unchanged). A PropertyNode kept
  the term in `data.concept`; now it points at a `crm:E55_Type` whose id is the IRI of the term, one for a graph. The
  value stays the word of the source; the degree of the correspondence is on the edge (`match`); labels by language,
  vocabulary and version are on the concept. Opening an older file converts it, once; `api.load_emjson(doc)` leaves an
  open document as it is, and both forms are read. A term with no IRI stays a word in `data.concept`. **A reader needs
  the graph: `terms.term_of(node, graph)`**; `term_of(node)` alone answers None on a converted graph. So do
  `value_label(…, graph=)`, `set_term(…, graph=)`, `clear_term(node, graph)`, `GraphMerger._qualia_key(pn, graph)`. New in
  `s3dgraphy.terms`: `terms_of`, `add_term`, `ensure_concept`, `is_concept`, `TermIndex`, `convert`. The concepts are
  not drawn in the Matrix (`CidocEntityNode.vocabulary_concepts`). In RDF no triple is removed; added: the type of every
  property with a term, `crm:E55_Type` and the labels of the term, and its SKOS degree. The concept is the IRI of its
  vocabulary, not a node minted by the graph. An RDF written before is read as before. In GraphML the terms now
  come back (they were lost). The JSON for Heriverse keeps the older form.
  `tests/test_voc1_il_termine_e_un_legame.py`.
- **The first epoch is of the event, not of the unit; the USD is a «Documentary SU»; the three axes of a document are
  declared** (MICRO-CID8, decisions of E.D., 29 December 2026, 16:08; em.ttl 1.6.67, connections 1.6.105, node
  datamodel 1.6.118, translations 1.56; no term added, no IRI renamed, the em.json does not change). (1) **Changed**: in
  RDF a `has_first_epoch` no longer writes `<unit> crm:P10_falls_within <epoch>`, which put the whole existence of the
  unit inside the epoch. `P10` is on the event that put the unit in that position, for every genesis:
  `<genesis> P10 <epoch>` (the event of the sequence, MICRO-CID5 and CID6; an SE, a TSU, a BR, an activity are their
  own). `em:firstAttestedInEpoch` stays on the unit and is now under `crm:P132_spatiotemporally_overlaps_with`, as
  `em:survivesInEpoch`, and no longer under `P10`. A paradata group or a representation model in the lane of an epoch
  has `em:firstAttestedInEpoch` alone. **A query on `?unit crm:P10_falls_within ?epoch` finds nothing now**: ask for
  `?event crm:P10_falls_within ?epoch ; crmarchaeo:AP7_produced/crmarchaeo:AP18_is_embedding_of? ?unit`, or for
  `em:firstAttestedInEpoch`. A unit with a first epoch and no sequence now has its genesis: Basilica, 36 499 → 44 447
  triples; the other studies, under 1% more. The edges come back the same; a Turtle written until 1.6.0.dev258 is read
  as before. (2) `em:DocumentaryVirtualSU` is labelled «Documentary SU (USD)», in Italian «US documentaria (USD)»; the
  description of its series no longer uses the name of the class, in the nine languages. (3) `role`, `content_nature`
  and `geometry` of the `DocumentNode` are declared fields, with the values admitted and a line each, and no longer
  technical keys; same place, same glyphs. `tests/test_cid8_la_prima_epoca_dellevento.py`.
- **Cubic metres and feet leave with their QUDT name** (MICRO-SMK5, 1 January 2027; decision of E.D. 19:35 on
  question 2 of SMK4; no datamodel bump). `MEASURE_UNIT_IRI` now knows `m3`, `cm3`, `mm3` (`unit:M3`,
  `unit:CentiM3`, `unit:MilliM3`) and `ft`, `ft2`, `ft3` (`unit:FT`, `unit:FT2`, `unit:FT3`), names checked on
  `http://qudt.org/vocab/unit/`. **A volume, or a value in feet, changes IRI**: its `crm:P91_has_unit` was
  `s3d:unit_m3`, `s3d:unit_cm3`, `s3d:unit_ft`…, now it is the QUDT unit (still typed `crm:E58_Measurement_Unit`
  and labelled with the unit as written); the volume without unit of SMK4 leaves as `unit:M3` (or `unit:CentiM3`
  in a graph in cm, `unit:FT3` in a graph in ft). A reader that looked for `s3d:unit_m3` must look for `unit:M3`.
  The importer reads the same IRIs back as the same units: em.json → RDF → em.json is the same for a volume in cm3
  and a length in ft. TempluMare_v18 and Basilica_v2: no triple changed (no volume, no feet in either).
  `tests/test_smk5_unita_qudt.py`.
- **The metres by default are seen in RDF** (MICRO-SMK4, 1 January 2027; decision of E.D. 18:18 on proposal 1 of SMK3;
  em.ttl 1.6.66, node datamodel 1.6.117). Every E54 of a quale with a `default_unit` that carries no unit written leaves
  with `crm:P91_has_unit` in the unit of the graph at the power of the quale (`quantities.graph_unit`: m, m2, m3, or
  cm, cm2, cm3 in a graph declared in centimetres), with the same unit IRIs as a unit written (QUDT, else
  `s3d:unit_<u>`). A declared `GeoPositionNode.measure_unit` leaves as `em:measureUnit` (new in em.ttl, label and
  comment EN/IT) and comes back. The importer does not turn a `P91` equal to the unit of the graph into `data.unit`:
  em.json → RDF → em.json gives the same em.json (a `data.unit` that needed no saying is not kept). TempluMare_v18:
  101 `P91` more (and the E58 `unit:M` typed and labelled), no other triple changed; Basilica_v2: none.
  `tests/test_smk4_metri_rdf.py`.
- **The words of the knock: 26 pairs replaced, homophones checked** (MICRO-NDF3, 1 January 2027; decision of E.D.
  18:11). In `data/knock_words.json`, at the same index: the 23 pairs read by the EMStudio chat, 11 English words that sound like another word of the list
  (thyme/time, flour/flower, hare/hair, plane/plain, chord/cord, fur/fir, sew/sow, plumb/plum, sauce/source,
  carat/carrot, gouge/gauge/gorge) and 12 pairs with a double sense, a sad tone or a bad fit beside a person's name
  (stern, wet, doll, jester, nomad, cabbage, ditch, larva, abyss, coffer, fire, alarm), with their Italian. Three more
  homophones the new table found: currant/current, gnu/new, hangar/hanger (ribes, gnu and gruccia give way to patio,
  leopardo/leopard, cardigan). The test
  vectors do not change (no vector uses those indices). `tests/test_knock_words.py` gains a table of English
  homophones and near-homophones and, for Italian, a key without the letters that are not heard (initial «h», the «i»
  of «cie», «gie», «scie»); it fails on the lists of NDF2. **No tool showed the words yet** (EMStudio PT192, EM Tools
  EMT-BUSSA wait for this change): **from here on the lists are append-only**, an index never changes meaning, and a
  change of a word needs a rule v2.
- **Metres by default, the mark on the value a model wrote, the reviser's line, the examples of is_part_of**
  (MICRO-SMK3, 1 January 2027; decisions of E.D. 15:38 and 17:06; node datamodel 1.6.116, qualia 1.6.43, connections
  1.6.104, visual rules 1.6.82). (1) Every length in a graph is in metres, areas m2, volumes m3: declared once, optionally,
  on the `GeoPositionNode` (`data.measure_unit`; absent = metres, files already written included), a value that differs
  carries its own `data.unit`, written only then. `em_qualia_types.json` gives `default_unit` to the qualia with a length
  dimension. `s3dgraphy.quantities`: `graph_unit`, `declare_graph_unit`, `default_unit`; `same_quantity` reads the default
  beside a length, an area or a volume («2.1» = «2.1 m» = «210 cm», optional `graph=`). `value_range.range_unit(prop,
  graph=None)` reads it (a range shows «2.70–3.20 m»); `value_range.declared_unit` is the unit written, which the RDF and
  xlsx exporters keep writing (the RDF does not change). (2) `UnifiedXLSXImporter` writes `UNITS` in `data.unit`, not in
  `attributes["units"]` (still read), and leaves it out when it is the unit of the graph; an integer `VALUE` stays an
  integer. The property above extractors all written by a model gets the mark of the model (same `by`, same
  `launched_by`); with one extractor of a person, none. (3) The description of `is_part_of`: «a reused element (RSF) in a
  wall, a find (SF) in a layer, tile fragments inside a reconstructed roof». (4) `edge_style.has_author.role_modifiers.
  revisore` = `{width: 0.5, opacity: 0.6}`, factors on the author's style: the line EMStudio drew with its own
  `REVISION_LINE`. `tests/test_smk3_metri_e_segno.py`.
- **In RDF a find is contained in the US, what is put in place forms part of it: one predicate each** (MICRO-CFP1,
  1 January 2027; decisions of E.D. 14:01–14:11; connections datamodel 1.6.103). An `is_part_of` leaves with
  `crmarchaeo:AP21i_is_contained_in` **alone** when a find (SF, VSF, serVSF) is inside a US, and with
  `crm:P46i_forms_part_of` **alone** in every other case: components (COMP, serCOMP, COMPD, serCOMPD), RSF, units and
  series inside another unit, functional units, a find inside something that is not a US. Before, everything inside a US
  had both. `mapping.extension_when` gains `source_node_class`; `mapping.cidoc_when.unless_extension` leaves the core
  predicate out if and only if the extension goes out, so no edge is left bare. The em.json does not change; an RDF
  written before, with both, is read as one edge. **A query that looks for the finds of a US through `P46i` must ask for
  `AP21i`, or for `crm:P46i_forms_part_of|crmarchaeo:AP21i_is_contained_in`.**
  `tests/test_cfp1_il_componente_fa_parte.py`.

### Added
- **Who launched StratiMiner, from the sheet** (MICRO-SMK2, 1 January 2027; decision of E.D. 15:31). An optional
  column `LAUNCHED_BY` in the `Authors` sheet of `em_data.xlsx`, on the row of the model (an `ID` of the sheet or an
  ORCID iD): `UnifiedXLSXImporter` passes it as `used_by` to the mark of what that model wrote, so
  `ai_assisted.launched_by` and an author beside the model until a person verifies. Declared in
  `UnifiedXLSXImporter._OPTIONAL_COLUMNS`, not in the template nor in the prompt (StratiMiner is unchanged);
  `api.em_data_columns(optional=True)` lists it, `api.write_em_data` writes it only when a row carries it. Without
  the column everything as before. `tests/test_smk2_chi_ha_lanciato_e_unita.py`.
- **The mark of the model on what StratiMiner imports, on the sources an AI proposed, and `em:aiLaunchedBy`**
  (MICRO-SMK1, 1 January 2027; decisions of E.D. 13:38 and 14:09). `UnifiedXLSXImporter` writes `ai_assisted`
  (`by` = the `AuthorAINode`, no `launched_by`: the sheet does not say it) on an extractor, or a property declared
  without one, whose author is a model; until a person verifies, `authors_of` gives the model, `unverified`, and the
  general author does not cover it; a «⚠︎» of a forced export comes off its text. `proxy_status.add_source` marks a
  source an AI proposed, with who accepted it as `launched_by`, and does not clear a verification when the same
  proposal is accepted again. `api.verify` / `api.validate_ai` accept an older node with only the edge to a model: the
  mark is written first with that model, then who verifies becomes the author and the model `supported_by`. The
  documents already imported are left as they are. **em.ttl 1.6.65**: `em:aiLaunchedBy` (→ `em:HumanAuthor`, label and
  comment EN/IT), written by the RDF exporter from `ai_assisted.launched_by` even where no `has_author` says it, and
  read back into it; node datamodel 1.6.115 (`ai_assisted.launched_by` → `em:aiLaunchedBy`).
  `tests/test_smk1_il_segno_sui_nodi_di_stratiminer.py`.
- **An EMStudio announces itself on the local network, Blender finds it, and both show the same three words**
  (MICRO-NDF2, 1 January 2027; for the knock of EMStudio PT191 and EM Tools EMT-BUSSA). **Added**:
  `tools.emstudio_finder` — its own service type `_emstudio._tcp`, apart from the nodes' `_stratigraph._tcp`;
  `announce_emstudio(name, port, version=…)` with `dns-sd -R` (macOS), `avahi-publish` (Linux) or, elsewhere, a
  standard-library mDNS responder (PTR/SRV/TXT/A, TTL 20 s, goodbye at stop); the tool runs under a small shell that
  stops it when the caller's pipe closes, so it ends with `stop()`, at exit and when the caller is killed (`kill -9`);
  the announcement carries only the computer's name, address, port and `version=`; `find_emstudios()` →
  `{how, found: [{name, host, address, port, version}], note}` by `dns-sd`, `avahi-browse` or the mDNS question of
  NDF1. `tools.knock_words` — `three_words(fingerprint, lang)`: SHA-256 with the domain `EM-knock-words-v1`, three
  11-bit indices into `data/knock_words.json` (2048 Italian and 2048 English words, 3–8 letters, the same index the
  same thing in both languages, distinct by a rough sound key) and a six-digit check number «ddd ddd» for two screens
  in different languages; test vectors in `data/knock_words_vectors.json`. **Changed** in `tools.node_finder`:
  `parse_dns_sd(…, service=)`, `resolve_dns_sd_raw(…)`, `browse_mdns(…, raw=True)` (host, port, txt), the old calls
  unchanged. `tests/test_emstudio_finder.py` (live proof between two processes with `EM_LIVE_MDNS=1`),
  `tests/test_knock_words.py`.
- **The node finder says the kind, and browses on Windows too** (MICRO-NDF1, 1 January 2027; `tools.node_finder`).
  **Added**: every row says `kind` (personal · field · institutional · node), `parent` and `manager`, read from the
  node's card `GET {base}/v1/node` (`parent`, `managed_by`; empty strings when the card is silent or the node is off),
  and `title`, the name the node gives itself. `suggestion_key` gains `field` («In questa rete c'è un nodo da campo:
  {name}…»), chosen when a field node answers on the local network and no node runs on this computer. `browse_mdns`:
  one mDNS question with the standard library only (224.0.0.251:5353, PTR → SRV/TXT/A, answered to our own port),
  used by `browse_lan` when neither `dns-sd` nor `avahi-browse` is there, with `how: "mdns"`; bounded lengths,
  backward-only compression pointers, a malformed packet dropped whole, no exception out. **Changed**: every node is
  probed at once and each probe stays within its `timeout` (six saved nodes that are off: 24.1 s → 2.0 s with
  `timeout=2`); `dns-sd` resolves a name once, not once per interface. `browse_lan` answers `how: "none"` no more
  when both tools are missing. `tests/test_node_finder.py`.
- **Who launched the model, registered apart** (MICRO-SF253g, decisions of E.D., 1 January 2027, 12:32; docs
  `docs/data-to-nodes.md`; corrects MICRO-SF253f below). **Added**: `launched_by`, in the mark `authorship.<box>` of a
  room (an author id or an ORCID iD) and in `ai_assisted.launched_by` (written by `mark_ai_assisted(used_by=)`; declared
  in the node datamodel 1.6.114); `ai_validation.launcher_of`, `editorial.only_created`. **Changed**: the conversion no
  longer takes `created_by` as who launched the model: without `launched_by` the author is the model alone, not
  verified. `authors_of` counts who launched it even with no edge, and leaves out who only created the node when
  somebody else launched the model; `says_author`, the RDF export and the diagnostics follow. The text of `has_author`
  in the connections datamodel (1.6.102): before the check a model is the author of what it wrote, marked unverified;
  after it, who launched it and who checked are the authors, the model a support.
  `tests/test_sf253g_chi_ha_lanciato.py`.
- **The component approved: every draft glyph approved, the binder a series, the sample from the component**
  (MICRO-PYA13, decisions of E.D., 1 January 2027; docs `docs/importers/mapping_schema.rst`, section *The decisions
  on the pyArchInit piece*). **Changed**: every draft of the visual rules is approved (visual rules 1.6.81, «tutto
  quello che era in bozza si può considerare approvato»): the component's sign `src/2D/marks/component.svg` and its
  four frames `src/2D/COMP.svg`, `serCOMP.svg`, `COMPD.svg`, `serCOMPD.svg`; the 19 CIDOC family glyphs and the 3
  class glyphs in `src/2D/cidoc/`; the site `src/2D/site.svg`; the bag of finds `src/2D/hdto/finds_bag.svg`; the
  landscape units `src/2D/UT.svg`, `UT0.svg`, `district.svg`. No drawing changed; no entry has `draft` any more; the
  component's comparison sheet is `docs/glyphs/pya12-component.svg`. `sampled_from` reaches the observed component,
  `COMP` and `serCOMP` (connections 1.6.101; `sampling.SAMPLE_SOURCES`), never the documentary one:
  `DocumentaryComponentUnit` is a sibling of `ComponentUnit`, no longer its subclass (node datamodel 1.6.113, as USD
  of US; `components.is_component` still answers for all four, `components.is_observed` for the two). The way back
  takes a part of the group's node type only: a single `COMP` is not a `serCOMP` group, whatever its definition.
  `tests/sync/test_pya13_componente_approvato.py`.
- **The component: a part of a unit that is neither a special find nor a relocated one; the parts of a mapping are
  components, recognised from the connector; one measure; P14 from an act** (MICRO-PYA12, decisions of E.D., 30
  December 2026 and 1 January 2027; docs `docs/importers/mapping_schema.rst`, section *schema 1.13*). **Added**: four
  stratigraphic types `COMP` (`ComponentUnit`), `serCOMP`, `COMPD`, `serCOMPD` (documentary, orange border), in the
  SF/RSF family, `is_part_of` the unit they belong to; `COMPV`/`serCOMPV` reserved in the datamodel (`reserved_forms`),
  not used; em.ttl classes `em:StratigraphicComponent` (⊂ A2) and kin; glyphs are the family frames plus the corner sign
  `mark:component`, **drafts** (`src/2D/bozze/componente/`) until E.D. approves; GraphML keeps the type with a
  `_s3d_node_type:` marker in the description (the frames are shared); `s3dgraphy.components` (`units(graph,
  include_components=False)`: components are out of the tables of units by default; xlsx `include_components`).
  Datamodel 1.6.112, connections 1.6.100, em.ttl 1.6.64, visual rules 1.6.80, translations 1.55. **Changed** (mapping
  grammar 1.13): `sub_units` make components (default `COMP`; `serSU` refused with a sentence), with a stable opaque id
  (UUID5) and a `definition` property; the way back recognises a part by `is_part_of` toward the row's unit and the
  group's definition, not by the id (`<unit>::sub::<name>` is gone); a component no group recognises is counted, not a
  row. A `when_unit_type` column has the general column of the same quale as its fallback, and both filled with
  different values are counted in a warning. `link_from_act` on a linked entity: the link leaves from the unit's act of
  that kind, so `crm:P14_carried_out_by` is a CIDOC relation. Shipped mappings re-stamped 1.13 (not the pyArchInit
  transition copy). `tests/test_pya12_componente.py`, `tests/sync/test_pya10_sottounita.py`.
- **Before and after the check: the model is the author of what it wrote until a person checks it** (MICRO-SF253f,
  decision of E.D., 1 January 2027, 09:10; docs `docs/data-to-nodes.md`; no datamodel change; corrects MICRO-SF253c, d
  and e below). **Changed**: `authors_of` answers a new key `unverified`; on a node `ai_assisted` without
  `validated_by` that the model wrote whole, or on a property, the model is in `authors` (first) beside the persons
  written on the node, `inherited` and `supported_by` are empty: the general author does not cover a text of a model
  nobody has checked. After the check the model is in `supported_by`, as before. The text rule `author` says the same.
  `sign_new` signs who launched the model on such a node even when it is the author above; `mark_ai_assisted(used_by=)`
  signs on a property with `fields` too. `sign_check` no longer writes the inherited persons on a text of a model:
  automatic process then Bruno checks → Bruno; Anna launched, Bruno checks → Anna and Bruno. The conversion signs
  `created_by` after the mark. `models_without_person` lists the nodes whose only authors are models, and
  `api.validate` gives them as the information `[not verified]`: the warning `[model without a person]` of
  MICRO-SF253d goes. `tests/test_sf253f_prima_e_dopo_la_verifica.py`.
- **Who checks the text of a model becomes a coauthor; the model is an author without responsibility** (MICRO-SF253e,
  decision of E.D., 1 January 2027, 08:35; docs `docs/data-to-nodes.md`; no datamodel change; corrects point (1) of
  MICRO-SF253d below). **Changed**: `api.validate_ai`, `api.verify` and the conversion of `authorship.*` write, beside
  `validated_by` and `validated_at`, `has_author` with the role `author` to who checked, unless they are an author of
  the node already; the inherited persons are written beside them, so who launched the model and who checked are
  coauthors. Only on the node checked: a node the model wrote whole, or a property; on some fields of another node
  (the description kept on a unit) no edge. `sign_check` is back (`data_to_nodes`). The model stays in `supported_by`.
  `tests/test_sf253e_chi_verifica_e_coautore.py`.
- **A model always has a person beside it who answers for it; who checks does not become an author** (MICRO-SF253d,
  decisions of E.D., 1 January 2027, 08:15; docs `docs/data-to-nodes.md`; no datamodel change; corrects point (2) of
  MICRO-SF253c below). (1) **Changed**: `api.validate_ai`, `api.verify` and the conversion of `authorship.*` write
  `validated_by` and `validated_at` and no longer make an author of who checks; `sign_check` is gone (never published).
  (2) New `used_by` in `api.mark_ai_assisted`: the person who used the tool is the author of a node the model wrote
  whole, with the rule of `sign_new`; the conversion of `authorship.*` signs the `created_by` of a whole node a model
  wrote. (3) New `ai_validation.models_without_person` and the warning `[model without a person]` of `api.validate`: a
  node a model wrote with no human author, neither its own nor inherited; nobody is invented.
  `tests/test_sf253d_il_modello_ha_sempre_un_umano.py`.
- **The `documentazione` checklist on the rows that are not units opens no note** (MICRO-PYA11, issue #51 of Enzo Cocca,
  30 December 2026; docs `docs/data-to-nodes.md`; no datamodel change). **Changed**: on a DOC, Extractor or Combinar row,
  which admits no `has_documentation`, a yes or a reference makes neither a document nor a working note (15 open notes in
  pyArchInit's sample site when the rows came in `node.data`). One warning for each type of row says how many answers
  there are, in the import, in the `GraphProjector` and in the reading of an older em.json; it was one line for each row
  in the import, and none in the projector. A row in the database keeps its cell; an emptied table does not get those
  answers back, and the warning says so. The rule of the units does not change. `tests/sync/test_pya9_documentazione.py`.
- **The mapping grammar 1.12: the parts of a unit, a column of one type of unit, an entity that comes back** (MICRO-PYA10,
  decisions of E.D. of 30 December 2026 on the pull request #2 of em-profiles; docs `docs/importers/mapping_schema.rst`; no
  datamodel change, no new quale, nothing in `node.data`). For any provider's database table, in the import and on the way
  back. (1) `sub_units` (new module `mappings.sub_units`): the columns that describe a part of the unit (the bricks, the
  stones, the binder of a wall) make a unit inside it, `serSU` `is_part_of` the unit, id `<unit>::sub::<name>`, only when
  one of them has a value; its qualia go back into the columns of the row. It is no row, no `rapporti`, and is not counted
  among the units of the site. (2) `when_unit_type` on a column (`lunghezza_usm`, a wall's length): read and written on the
  units of those types only, where it takes the place of the column of every unit with the same quale. On pyArchInit's
  sample database 44 units a site, not walls, received a wall's length and height; now none. A value not read is counted
  in a warning. (3) **Fixed**: a column of the units' table that makes a CIDOC entity (`soprintendenza`) validated and made
  nothing; it now makes the entity, with a stable id, and goes back. `cidoc` with `link_cidoc` and no other role is enough.
  (4) **Fixed**: in the GraphML of the sync a unit with units inside was taken for a paradata group: its relations came
  back as `generic_connection`, and its members took its label. The mappings of the library are re-stamped; the transition
  copy of pyArchInit keeps the number of its package. `tests/sync/test_pya10_sottounita.py`.
- **The `documentazione` checklist of pyArchInit loses no entry** (MICRO-PYA9, issue #51 of Enzo Cocca, 30 December
  2026; docs `docs/data-to-nodes.md`, The documentation checklist of pyArchInit; no datamodel change). New module
  `documentation_checklist`, the one reading for the importer, the older em.json and the way back. (1) **Fixed**: the
  yes is known in the 11 languages of pyArchInit, whatever the case and the accents; `Sí`, `Sim`, `Da`, `Ναι`, `نعم`
  and `Tak` made no document. (2) **Fixed**: an answer that is not a yes no longer disappears: a reference («Tav. 3»)
  makes the document and is its description, any other answer is a working note on the unit, with a warning. An entry
  without an answer is a yes, as pyArchInit prints it. (3) **Fixed**: two entries of a unit never share an id, also in
  Greek and Arabic; the Latin ids do not change. (4) **Fixed**: the way back writes the answer as it was read, or the
  yes of the database's language; it always wrote «Si». The entries of a row the graph has no document for («No») stay
  in the row. (5) **Fixed**: `RowReader.documents` reads every document the unit `has_documentation`, also one shared by
  several units. The transition copy of the pyArchInit mapping is the one of the package 0.6.0 (1.6.16, notes only).
  `tests/sync/test_pya9_documentazione.py`.
- **A model is a support, not an author; who checks its text becomes the author** (MICRO-SF253c, decisions of E.D., 30
  December 2026, 10:35; docs `docs/data-to-nodes.md`, Who wrote a box; connections 1.6.99; no new node, edge, role or
  property). (1) **Changed**: `authors_of` answers `supported_by`, the `AuthorAINode`s of the node; a model is no longer
  in `authors`, `explicit`, `inherited` or `revisers`, whatever role a file wrote, and does not take the place of the
  person who holds for the node. Its edge is always written, with no role. The readers of authors (rights, stamps, model
  card, notes, tables) follow. (2) **Changed**: `api.validate_ai`, `api.verify` and the conversion of `authorship.*` make
  an author of who checks the text of a model (new `sign_check`: an edge only when they are not one already). (3) RDF
  leaves out the edge to a model as it does a reviser's; GraphML keeps it, and it comes back as a support. (4) **Fixed**:
  the compaction of a graph made an author of the epoch of a reviser, when all the units had the same one. (5) `migrate`
  corrects the D7 of 29 and 30 December that name the act in `software`: `act_name`, and in `software` the program, or a
  working note. The file saved after it has a new version. (6) StratiField declares itself `StratiField` in the manual.
  `tests/test_sf253c_il_modello_e_un_supporto.py`.
- **The author belongs to the nodes; who changes them is a reviser** (MICRO-SF253b, decisions of E.D., 30 December 2026,
  corrected at 09:28; docs `docs/data-to-nodes.md`, Who wrote a box; connections 1.6.98; no new node, edge or property;
  replaces point (1) of MICRO-SF253 below). (1) New `authors_of(graph, node)`: the authors that hold (explicit, else
  inherited) and, apart, the revisers. `AUTHOR_RULE` answers from the same code, and two author nodes with one ORCID iD
  count as one person. (2) New `sign_new` (who creates: an edge only when not the inherited author, a model always) and
  `add_reviser` (who changes the value, description or name of a node of another: role `revisore`, which adds up, is
  not inherited and never takes the author's place). (3) **Changed**: `authorship.<box>` is read from the nodes, not
  from the boxes. A mark `human` leaves no edge of its own; a model's text on a unit is `ai_assisted` with `fields`, and
  so stays out of the public exports, where it went out until now; who checks is `validated_by` and no longer an author.
  (4) **Changed**: `em.write.set_property` signs with these two; it no longer writes an edge for the general author.
  (5) The readers of authors (diagnostics, rights, RDF, GraphML, XLSX, merge, stamps, notes, tables) leave the revisers
  aside; RDF and GraphML do not carry them. (6) **Fixed**: a delta applied to an open graph lost the attributes of its
  edges; a `definition` a model wrote stayed in the public exports when `ai_assisted` named it.
  `tests/test_sf253b_l_autore_dei_nodi.py`.
- **Where the keys of StratiField go** (MICRO-SF253, decisions of E.D., 30 December 2026; docs `docs/data-to-nodes.md`,
  and `docs/asset-dtc-protocol.md`, How a program declares itself; node datamodel 1.6.111, connections 1.6.97; no new
  node, edge or property). (1) `authorship.<box>` is `has_author`: of the property the box wrote, else of the unit, with
  `role` on the edge (`author`, `responsible`). A model is its `AuthorAINode`; its help on a property is `ai_assisted`,
  with `validated_by` and `validated_at`. `migrate` moves it (`authorship.*`), and so does opening a file; an open
  document is read as it is. `set_author` takes `role`; new `ensure_ai_author`. (2) `written_in.*` on a unit, `serie`
  and `subjects` on an acquisition are declared technical keys. An entry that ends in `.*`, or says `flat_keys`,
  declares a family of flat keys. (3) **Fixed**: `record_status` and `scheda_links` had been written inside the entry
  `definition` of the datamodel since 1.6.47, so they were reported as undeclared and `remove_undeclared` took them out.
  (4) **Changed**: the `tool` of an older D7 that names an act (`create_su`) goes to `act_name`, and the program its
  `source` names to `software`; it went to `software`. (5) A program says its `name`, `version` and `variant` in the
  `software` of the D7. `tests/test_sf253_le_chiavi_di_stratifield.py`.
- **Opening an em.json and saving it takes away no word a person wrote** (MICRO-LOS1, E.D., 29 December 2026; docs
  `docs/data-to-nodes.md`, The value and its reason; no datamodel change). (1) **Changed**: a property whose
  `description` says something else than its `value` («1400 — Data messa d'ufficio…», «post 180 d.C. (TPQ dal capitello
  RSF1)») keeps both. Until now the description was overwritten with the value, for every property but `definition`.
  A new value moves only the value the description begins with («1450 — Data messa d'ufficio…»); writing the reason does
  not touch the value; a bare number that disagrees is still a stale mirror, and `value` wins. New
  `PropertyNode.own_text()` and `write_reason()`; the reason travels in the GraphML side channel and in RDF. The
  importers that overwrite a property, `em.write.set_property`, `terms.set_term` and `sampling.set_property` keep it too.
  (2) **Fixed**: the name and the description of a `geo_position`, the `data.name` of an author named by its iD, the
  `unit` of a spot height and the type `generic` of a semantic shape were lost on opening or saving. (3) **Fixed**: the
  `rapporti` left in `node.data` by an older pyArchInit projector were dropped even when the file had no edge for them.
  They become the relations when the file has none; in a file that has others, the text stays in the row and is counted.
  Not changed: a separator in a unit's name is still replaced by `_` (MICRO-PX11).
  `tests/test_los1_riaprire_senza_perdere.py`.
- **The USD is documented, not hypothesized; what «first epoch» means** (MICRO-CID7, decisions of E.D., 29 December
  2026; docs `docs/crmem.rst`, The documentary unit; em.ttl 1.6.63, node datamodel 1.6.110, connections 1.6.96, qualia
  1.6.42; no term added, no IRI renamed). (1) **Changed**: `em:DocumentaryVirtualSU` is directly under
  `crmarchaeo:A8_Stratigraphic_Unit` and no longer under `em:VirtualSU`; its series follows it. In RDF a USD has the
  type A8 where it had `em:VirtualSU`: a query on `em:VirtualSU` no longer finds it. (2) `em:hypothesizedBy` and
  `em:reconstructsAbsent` stay with the domain `em:VirtualSU` and so are not for a USD; `em:derivedFromDocument` is its
  evidence. (3) **Changed**: the quale `existence` of a USD (or of a series of USD) leaves as a proposition about the
  unit (`crminf:I17`, with its words) and no longer as a belief that holds the unit itself, whose property has a
  proposition set as its range. `rdf_genesis.PROPOSED_UNITS` no longer has USD and serUSD, and is now the virtual
  family of the datamodel. (4) The comment of `em:firstAttestedInEpoch` says that the unit is in that position from
  that epoch on; for a unit never moved this coincides with its birth. Same triples. (5) The note of
  `projection_when_it_produces` (SE) says what the event produces since MICRO-CID6. A Turtle of 1.6.0.dev252 is read as
  before. `tests/test_cid7_la_usd_e_la_prima_epoca.py`.
- **Nothing that says something stays in `node.data`** (MICRO-PYA8, rule of E.D., 27 November and 29 December 2026;
  docs `docs/data-to-nodes.md`; node datamodel 1.6.109, connections 1.6.95, translations 1.54). (1) New
  `s3dgraphy.data_to_nodes`: the 44 keys the library wrote and nobody declared (MICRO-PYA5) are nodes, relations or
  declared fields, and every importer and tool of the library writes them so. (2) **Changed**: opening an older
  em.json (`load_emjson_file`, `load_container`, `load_container_file`) moves them, in ONE warning; the next save
  writes the new form. Idempotent; a value whose place is taken becomes a working note. `api.load_emjson(doc)`, a
  document in memory, is read as it is; `migrate(graph, keys)` converts it on request, `movable(type, key)` says
  whether a key has a place. (3) New relation `is_in_horizon` (FunctionalUnitNodeGroup, LandscapeUnitNode →
  HorizonNode, crm:P10_falls_within; inverse `horizon_includes`), a link of the container. `has_author` also from
  StudyNode, RegistrationTransformNode, AnnotationRegionNode, SemanticShapeNode; `has_property` from StudyNode;
  `has_data_provenance` takes `qualifier`. New declared fields: `act_start`, `act_end` of a DTC acquisition, `date` of
  a registration. (4) **Changed**: `data.author`, `data.tool`, `data.operator` and the others are no longer in a graph
  just imported: read them with `author_name`, `date_of`, `software_name`… (5) The node of an author is never marked
  as a proposal (`aux_volatile`). `tests/test_pya8_niente_in_data.py`.
- **A vocabulary under the GPL travels** (MICRO-PYA8, E.D., 29 December 2026). `vocabularies.tier_for_license` gives
  tier B to the GPL and to the free licences compatible with it (LGPL, AGPL, EUPL, MPL-2.0, Apache-2.0, MIT, BSD, ISC,
  zlib): it was C. The file is a separate one, unmodified, and its entry must say the attribution. An entry may name
  the MODULE several lists are part of, when the file has them all in one version. The package `pyarchinit` 0.5.0
  (em-profiles) carries its eight modules inside.
- **The counts of a bag say what, which part and how many, each apart; the diameter of the rim; how to ask for a
  word** (MICRO-PYA6, decisions of E.D., 29 December 2026; docs `docs/importers/mapping_schema.rst`, The counts of a
  bag; qualia 1.6.41, translations 1.53, node datamodel and mapping grammar 1.11 unchanged in number). (1) New quale
  `rim_diameter` (E54): the diameter of the rim is not the diameter of the find. (2) `property_element` takes
  `concept`, the typology of what is counted, in `data.concept`; `find_class` and `find_part` become keys of
  `em-find-class` and `em-find-part` through `value_terms`, or through the source's list for a word in another
  language; an element may be a `constant`. A word with no key stays a word; a typology with no concept is not written,
  and it is said. (3) **Changed**: the value of a record that is itself a property is a number when the cell is one. (4)
  New `s3dgraphy.sampling.sum_counts`: how many rims of cooking ware, in one graph or in several. `add_count` takes
  `concept`, `bag_counts` gives it. (5) **Changed**: in a merge, two counts of one class and part with two typologies
  are two claims. (6) `CONTRIBUTING.md`, and two issue forms in `.github/ISSUE_TEMPLATE`: for a quale, for a class or a
  relation. The mappings are in the community package `pyarchinit` 0.4.0 (em-profiles).
  `tests/sync/test_pya6_le_risposte_sulle_tabelle.py`.
- **The words of pyArchInit's lists become concepts, and the technical keys are declared** (MICRO-PYA5, decisions of
  E.D., 29 December 2026; docs `docs/importers/mapping_schema.rst`; node datamodel 1.6.108). (1) **Mapping grammar
  1.11**: the number of the keys of MICRO-PYA1 and PYA2, plus `when_empty` (the older columns read when a column is
  empty) and `source_list.scheme`. A reader that meets a newer grammar says it, ignores what it does not know and
  reads the rest. (2) New `s3dgraphy.mappings.source_lists`: with the vocabulary installed, the word of a cell gets
  `data.concept`; a word outside the list stays a word; a withdrawn concept is followed to its replacement;
  `importer.list_report` counts by list. `GraphIngestor.populate_list` and `TableIngestor` take `language`. (3) The
  index of a vocabulary keeps the scheme of each concept, `deprecated` and `replaced_by`; a required scheme is met by
  a module that lists it. (4) **Changed**: the optional grouping by `struttura` in the sync makes a
  `FunctionalUnitNodeGroup`, as the mapping says, and no longer a `LocationNodeGroup`; a graph with the old place is
  still read. (5) **Changed**: `technical_keys` in the node datamodel, 145 keys by type of node;
  `undeclared.LIBRARY_KEYS` is read from there. (6) **Beware**: 44 keys the library itself writes are data and not
  technical (the camera of an acquisition, the author of an extractor): they are not declared, so
  `UndeclaredDataWarning` now names them, for instance after a Metashape import. The mappings are in the community
  package `pyarchinit` 0.3.0 (em-profiles). `tests/sync/test_pya5_le_sei_risposte.py`.
- **The validation says the bonds and the sequence that contradict each other, and the date outside the first epoch**
  (MICRO-WRN1, E.D., 29 December 2026; docs `docs/data-quality.rst`; no datamodel changes). (1) New
  `api.time_records` (`s3dgraphy.temporal.contradictions`): records with a stable code, nodes, a sentence in Italian
  and in English, and the cures, never applied. `time.contemporary_and_ordered`: units contemporary through
  `bonded_to`, `equals`, `has_same_time` and put in sequence, with the whole chain, one record for a contradiction.
  `time.order_cycle`: the sequence alone goes round. `time.date_outside_first_epoch`: the rule of EMStudio's
  MICRO-PT150. (2) **Changed**: `api.validate` has a new key `records`; the first two are errors (`issues`, so `ok`
  is False on a study with a stratigraphic cycle, which it did not say before), the third is a warning. (3)
  `api.record_sentence` gives the string `validate` writes for a record. `tests/test_wrn1_legami_e_cronologie.py`,
  parity cases in `tests/fixtures/time-records-parity.json`.
- **The other tables of pyArchInit: a row is a record of its class, and it goes back** (MICRO-PYA2, decisions of
  E.D., 29 December 2026; docs `docs/importers/mapping_schema.rst`, Tables that are not the units'; no datamodel nor
  qualia changes, grammar 1.10 unchanged). (1) `table_settings.reader: "records"`: a row is a node of the class its
  id column names, an EM type or a CIDOC class, and not a stratigraphic unit. New optional keys: `record_id`,
  `same_as`, `site_column`, `place_chain`, `study_link`; on a column `row_link`, `is_own`, `required`,
  `property_element`, `property_part: value`, `cell_format: measures`, `unit`. (2) `row_link` ties a record to the
  node of a row of another table, found with that table's own mapping; what is not there is counted and said, never
  invented. (3) The way back: `s3dgraphy.sync.TableIngestor`, derived from the same file; it writes only what
  changed, and lists what was emptied, what does not fit one cell and what has no row. (4) `apply_mapping` takes
  `options={"site": …}`: the rows of one site into a graph that is there. (5) **Changed**: `cidoc_direct: true` on a
  column whose class an EM type implements keeps the CIDOC class (a worker is an `E21_Person`, not an AuthorNode);
  it was overridden by the default EM type. The mappings are in the community package `pyarchinit` 0.2.0
  (em-profiles). `tests/sync/test_pya2_le_altre_tabelle.py`.
- **The layout group: in the layout, not in the graph** (MICRO-LAY1, decisions of E.D., 29 December 2026; docs
  `docs/s3dgraphy_import_export.rst`, Layout Groups; em.json Editor's Draft 1.2, §2.6; no datamodel changes). (1)
  `layout.groups` holds `{id, name, members, parent?}`: nodes kept together on the screen, in one group each. It
  states nothing, and no computation reads it. (2) New `s3dgraphy.layout_groups` and in `api` `layout_groups`,
  `layout_group_of`, `create_layout_group`, `rename_layout_group`, `add_to_layout_group`,
  `remove_from_layout_group`, `set_layout_group_parent`, `dissolve_layout_group`, `layout_group_to_activity`; in
  memory `graph.layout_groups`. (3) **Changed**: in `api.reconcile` the answer `layout_only` is replaced by
  `layout_group` (the group leaves the graph and its name and members go to the layout) and `dissolve`; there is no
  `box` any more. Both are refused while something else touches the group. (4) In GraphML a grey folder with a sign,
  the key `_s3d_layout_groups`; RDF, Heriverse json and xlsx leave the groups out by choice and count them. (5)
  **Beware**: in a room `ops()` takes the group out of the graph for everybody, and the layout group itself does not
  travel yet. `tests/test_lay1_il_gruppo_di_layout.py`.
- **The pyArchInit mapping lives in its community package, and the way back reads it** (MICRO-PYA1, decisions of
  E.D., 29 December 2026; docs `docs/importers/mapping_schema.rst`; qualia 1.6.40, translations 1.52). (1)
  **Changed**: `pyarchinit_us_mapping` is in `em-profiles/profiles/pyarchinit`; the file at the old path is a copy
  generated by `python -m s3dgraphy.tools.transition_mappings`, with a deprecation notice, and the registry reads
  the installed packages before the built-in directory. (2) **Changed**: the columns `GraphIngestor` writes are
  derived from the mapping (`unit_row.way_back`); `MAPPED_COLUMNS` is computed. By hand stay the identity,
  `rapporti` and the epochs. (3) **Mapping US 1.6.12**; the versions of the mappings follow the 1.6.x series, and
  1.7.0 of 22 December was the 1.6.11. `descrizione` is the unit's description, `d_stratigrafica` its `definition`,
  `interpretazione` the description of that definition; heights and depths carry their limits; `campioni` reads
  codes only; `quad_par` is the face of the wall on masonry; `attivita` and `struttura` are groups. (4) Seven
  qualia: `inclusions`, `organic_components`, `inorganic_components`, `formation_mode`, `wall_face`,
  `criteria_of_distinction`, `observations`. (5) Optional keys of a table column: `range_limit`, `property_part`,
  `cell_format`, `code_pattern`, `by_unit_kind` (grammar 1.10 unchanged). (6) **A warning on the keys of `node.data`
  the datamodel does not declare**, when a graph is written, exported or imported; nothing is refused. New
  `s3dgraphy.undeclared`: `undeclared_data` lists them, `remove_undeclared` takes them out. (7) **Beware**: in a
  graph imported with 1.6.12 the unit's description is another text than before, and the GraphML has one more
  property per unit. `tests/sync/test_pya1_pacchetto_pyarchinit.py`.
- **In RDF a find is an instance of its object, and the virtual units are in the sequence** (MICRO-CID6, decisions
  of E.D., 29 December 2026; it corrects points 1 and 3 of MICRO-CID5 below; docs
  `docs/s3dgraphy_import_export.rst`, The Sequence in RDF). (1) **Changed**: for a find (SF, RSF, VSF, serVSF) and
  for a unit with `changed_from` the event of the sequence is the arrival in that position: a `crmarchaeo:A4` with
  `AP7_produced` an `A7_Embedding`, `AP18_is_embedding_of` the unit. It never says that the object was made; an SE
  that is the passage between two instances produces the embedding too. (2) **Changed**: `changed_from` leaves as
  `crm:E93_Presence` with `P195i` from the newer and `P195` to the older, one object; `crm:P123i` and `crmarchaeo:AP4`
  had the wrong ends. Between two functional units with a transformation the E81 alone says it. (3) **Changed**: the
  sequence of the virtual units is stated like that of the real ones, no `crminf:I17`; the type of the unit says that
  it is supposed. (4) Datamodels, em.json and graph do not change; files of dev251 are read as before.
  (5) **Beware**: a release up to dev251 does not read `changed_from` from a new file.
  `tests/test_cid6_le_istanze_di_un_oggetto.py`.
- **In RDF the sequence is said between the geneses of the units** (MICRO-CID5, principle of E.D., 29 December
  2026: a unit is the result of an event; docs `docs/s3dgraphy_import_export.rst`, The Sequence in RDF).
  (1) **Changed**: `is_after` and `has_same_time` leave as `crmarchaeo:AP28` and `AP22` between two
  `crmarchaeo:A4_Stratigraphic_Genesis`, each with `AP7_produced` its unit; until dev251 between the units, which
  are not temporal entities. The IRI is `<graph>/genesis/<id>`. SE, TSU and BR stand for themselves; a find takes
  `crmsci:S17` with `O17`, a person `crm:E67` with `P98`, a document `crm:E63` with `P92`. (2) A birth the RDF
  already says (the SE that produced the unit, a transformation, a production drawn in the graph) is reused.
  (3) The birth of a virtual unit is not stated: it and its relations are `crminf:I17_One-Proposition_Set`,
  components (`crm:P148`) of the unit. (4) Datamodels, em.json and graph do not change; reading gives back the edges
  as drawn, and a file of dev251 is read as before. (5) **Beware**: a query for `AP28` between units finds nothing
  in a new file, and a release up to dev251 does not read these two edges from it. New
  `s3dgraphy.exporter.rdf_genesis`. `tests/test_cid5_lunita_e_il_risultato_di_un_evento.py`.
- **A WKT literal in RDF follows the EPSG register and says so** (MICRO-CRS2, decisions of E.D., 29 December
  2026; docs `docs/s3dgraphy_import_export.rst`, Coordinates in RDF, `docs/control-points.md`). (1) **Changed**:
  the numbers of a `geo:wktLiteral` in an EPSG system leave in the axis order of the register, as GeoSPARQL 1.1
  asks (requirement 16): north, east for 3844, 31700, 6708, 4326; until dev251 they were always east, north.
  Positions, footprints, 3D readings in an EPSG system and control points. (2) Beside each,
  `dcterms:conformsTo <http://www.opengis.net/doc/IS/geosparql/1.1>`. (3) The importer reads with the sign by
  the register, without it east, north as before, with one warning per system when the register has the north
  first. (4) `crm:P90_has_value` of a footprint stays east, north, and the em.json does not change. (5) A code
  whose order is not known leaves as before, without the sign, and is counted in the export report
  (`axis_order_unknown`). (6) **Beware**: a release up to dev251 reads the control points and the 3D
  readings of a new file with the two numbers exchanged. New `s3dgraphy.geometry.axis_order`,
  `JSON_config/epsg_axis_order.json`; no new dependency. `tests/test_crs2_il_wkt_dichiara_il_suo_ordine.py`.
- **The label of a yEd line is read** (MICRO-LAB1, decision of E.D., 29 December 2026; connections 1.6.94;
  docs `docs/s3dgraphy_import_export.rst`, What Is Written on a yEd Line). (1) **Changed**: the GraphML importer
  takes the relation written on a line, when `s3dgraphy.rapporti` knows it, before the style of the line: «si
  lega a», that the EM palette draws as a plain line without arrows, is `bonded_to` and no longer `is_after`. When
  label and style do not agree the label is followed, with a warning that gives both readings; when the rules do not
  admit the relation the connection is generic and asks for it. `sync.yed_rapporti_policy` reads the lines the
  same way. (2) **Changed**: `yed_line` is kept on every edge whose line has a label, and the exporter and the
  patcher write the label again. (3) New `api.yed_label_plan` and `api.apply_yed_label_plan`
  (`s3dgraphy.yed_labels`): the edges of a graph converted before that came in by the style against the label, and
  their correction, all or some, that `api.undo_reconcile` takes back. Nothing is corrected by itself.
  `tests/test_lab1_letichetta_della_linea_si_legge.py`.
- **The generic connections are reconciled** (MICRO-GEN1, decision of E.D., 28 December 2026; connections
  1.6.93, em.json specification, Editor's Draft 1.2, §2.1; docs `docs/s3dgraphy_import_export.rst`, Reconciling
  the Generic Connections). A `generic_connection` is a waiting state, with no new sign in the language.
  (1) New `s3dgraphy.reconcile`: `api.to_reconcile` lists the decisions to take, one per role-less group and one
  per pair of types and yEd line, with why, the type asked, the types the rules admit, and a proposal only
  when one answer alone is possible; `api.reconcile` applies the answers in one step (type, role, layout only,
  drop, leave), `api.undo_reconcile` takes them back; the ids of the nodes do not change. «Layout only» and
  «it is an activity» are on the same footing, and neither is applied by itself. (2) New edge attribute
  `yed_line`, written only by the GraphML importer: the line, the arrows and the label of what it could not
  interpret. (3) **Changed**: the GraphML exporter draws a generic edge with its original line and signs it in
  the file key `_s3d_generic`; read again it is generic and no longer `is_after`. A GraphML without the key is
  read as before. (4) **Changed**: one sentence at the opening, «N connections to reconcile, M decisions», in
  place of one per edge and one per group, in GraphML and in em.json; `graph.warning_records` keeps the record of each.
  (5) A second, different node or edge with the same id is set aside as before, and the message says that the
  file is damaged. `tests/test_gen1_le_generiche_si_riconciliano.py`.
- **The periodizations leave with the project, and two links say what they mean** (MICRO-CID4, decisions of
  E.D., 28 December 2026, 17:04; connections 1.6.92; docs `docs/s3dgraphy_import_export.rst`, Periodizations
  in RDF, `docs/crmem.rst`, `docs/dtc-profile.md`). (1) **Changed**: `api.container_to_ttl` also writes the
  periodizations, each as a graph of its own; the triples of the studies do not change. `api.project_ttl`,
  `project_ttl_with_report` and `RDFExporter.export_single_graph` take `container=` and write with the study
  the periodizations it uses (`s3dgraphy.periodization.used_periodizations`: a dated thing falls in a horizon,
  or the study names one); without it they write the study alone, as before. `emjson_to_ttl` and the
  `project-ttl` command do it by themselves. (2) The importer recognises a periodization, gives it the marker
  back and joins them in one member, that `list_periodizations` reads; new `api.ttl_to_container` and
  `RDFImporter.parse_container`. Which one is active and `enabled` stay out of RDF, like the colour.
  (3) **Changed**: `dtc_derived_from` and `was_revision_of` leave as `prov:wasDerivedFrom` and
  `prov:wasRevisionOf` with `crm:P67_refers_to` beside, no longer with `crmdig:L21`, whose domain is an
  event; an RDF written before is still read. `tests/test_cid4_periodizzazioni_e_due_legami.py`.
- **A survival towards an epoch without dates holds, and a note knows its file** (MICRO-COL12, decisions of
  E.D., 28 December 2026, 17:04; node datamodel 1.6.107, em.json specification, Editor's Draft 1.2, §2.7;
  docs `docs/s3dgraphy_core_concepts.rst`, Instance Chains and Working Notes). (1) **Changed**: a
  `survive_in_epoch` written towards an epoch without dates was contradicting whenever the unit was born in
  a dated one; now the epoch is one the unit lives in, last in `epochs`, and the survival is neither
  contradicting nor redundant, unless the order of the epochs denies it (`s3dgraphy.unit_life`: ended in its
  birth epoch, the newer unit born there, an end or a dated mother that puts the epoch outside the life).
  `epoch_presence`, `epoch_instances`, `life_table` and the cleaning follow. No date is made up, no edge is
  touched, and between dated epochs nothing changes. Shared cases:
  `tests/fixtures/undated-epochs-parity.json` (new, 20), `epoch-instances-parity.json` (one changed).
  (2) `CommentNode.data.imported_from` `{file, digest, yed_id}`, written only by the GraphML importer: the
  name of the file, never its path. New parameter `filename` of `api.graphml_to_graph`,
  `graphml_to_emjson`, `convert_graphml_to_emjson`, `plan_notes_recovery`, `recover_notes`; `source_name` of
  `GraphMLImporter`. (3) **Changed**: the em.json keeps in the top-level `imported_notes` the ids of the
  notes already taken from a GraphML, so `recover-notes` does not bring back one deleted by hand, also when
  all were; a note written in yEd later now comes in without `--include` when the list can tell. New
  `why_withheld` in the plan. Outside the digest; dev251 keeps the list.
  `tests/test_col12_sopravvivenza_e_origine.py`.
- **Nothing is lost in silence** (MICRO-EXT2, decisions of E.D., 28 December 2026, 15:19; connections 1.6.91,
  em.json specification, Editor's Draft 1.2, §2.7, §3 and §4; no new node, edge or rule; docs
  `docs/s3dgraphy_import_export.rst`, Nothing Is Lost in Silence, and `docs/repair.md`). (1) **Changed**: an
  edge of a known type that the rules do not admit between its two nodes becomes `generic_connection` and
  always keeps its type in `requested_edge_type`, no longer only towards a CIDOC entity; the em.json reader
  gives it back when the rules admit it. One sentence for the whole file in place of one per edge.
  (2) **Changed**: an edge with a missing end or without a type, a node without id or type, a link without its
  source, a second and different node or edge under an id already taken were dropped at load; now they stay
  in the file, in the new top-level section `set_aside`, outside the graphs, every computation, every export
  and the digest (`s3dgraphy.aside`, `graph.set_aside`). Nothing goes back by itself. `s3dgraphy.repair`
  lists them (`graph.set_aside_node`, `graph.set_aside_edge`, `graph.set_aside_link`) and proposes the
  cure: `reinstate`, `link`, `untyped`, `new_id`, `drop`; its safe cure writes the same section
  (`Loss.kept`), and a new code, `graph.dangling_link`, finds a link without its source. The warnings say
  «set aside» where they said «skipped». (3) Every exporter fills one report of what it did not carry,
  `exporter.report` (`s3dgraphy.exporter.report.ExportReport`: `not_carried`, `without_type`, `by_choice`,
  `set_aside`, `sentence()`); the working notes left out are a choice, not a loss. New
  `api.graph_to_graphml_with_report`, `api.emjson_to_graphml_with_report`, `api.project_ttl_with_report`;
  `export_to_json` returns the report instead of None; every other signature is as it was. (4) An entry of
  `header.profiles` also carries the `prefix` of the package, when the package is known here.
  `tests/test_ext2_niente_si_perde_in_silenzio.py`.
- **Horizons leave in RDF with their dates, and two terms of ours are declared** (MICRO-CID3, decisions of
  E.D., 28 December 2026, 15:19; node datamodel 1.6.106, `em.ttl` 1.6.62; docs `docs/crmem.rst`). (1) A
  `HorizonNode` leaves with `crm:P82a_begin_of_the_begin` and `crm:P82b_end_of_the_end`, one alone when the
  horizon is open, and a `PeriodizationNode` with its source, `crm:P70i_is_documented_in` a
  `crm:E31_Document`; the importer reads them back. Colour, order and `enabled` stay in the em.json: the
  entry «em:order» of the datamodel named a term that does not exist. (2) **Fixed**: the RDF importer lost
  every `is_in_periodization`, without a warning, so the horizons came back tied to no periodization.
  (3) `em:embargoUntil` and `em:pendingValidation`, already written by the exporter, are declared in
  `em.ttl` and named by the datamodel (`GraphNode.embargo`, `NarrativeNode.pending_validation`); same IRIs,
  same triples. `tests/test_cid3_termini_nostri_e_orizzonti.py`.
- **The notes lost at import come back** (MICRO-COL11, decisions of E.D., 28 December 2026, 15:19; visual
  rules 1.6.79; docs `docs/s3dgraphy_core_concepts.rst`, Working Notes). `api.recover_notes`,
  `api.plan_notes_recovery` and `python -m s3dgraphy.api recover-notes STUDY.em.json SHEET.graphml
  [-o NEW | --in-place]`: the working notes of a GraphML, and nothing else of it, added to an em.json made
  before the importer read them. Without `-o` it only says what it would do. `is_about` is rebuilt where
  the GraphML has the line and the node is found without doubt, else the plan says the name and why. Run
  again it adds nothing and the study wins; a note missing while others of the file are there is
  withheld until `--include`. `boxes` gives size and place as `note_boxes`. A file whose nodes are not in
  the study is refused. The icon of the note is approved: `src/2D/bozze/note.svg` is now
  `src/2D/note.svg`. `tests/test_col11_recupera_le_note.py`.
- **A value between two limits, and the epoch of the event** (MICRO-COL10, decisions of E.D., 28 December
  2026, 13:53; node datamodel 1.6.105, translations 1.51; plugin API `em` 1.4.0; no new node, edge or term;
  docs `docs/s3dgraphy_core_concepts.rst`, PropertyNode and Instance Chains). (1) `PropertyNode.data.range`
  `{min, max}`, in the unit of the property, says that the value lies between the two, or «at least», «at
  most» with one limit. No `value` is written beside it: `api.range_text` composes the text every reader
  shows («2,70–3,20 m»); `api.set_range` writes it; `api.range_warnings`, also in `api.validate`, says what
  is wrong and corrects nothing. Whoever needs one number (combiners, chronology, absolute heights, the
  recipe of a proxy) uses none, never the middle, and says so. RDF: `crm:P90a_has_lower_value_limit` and
  `crm:P90b_has_upper_value_limit` on the `crm:E54_Dimension`, and back; GraphML keeps it whole, an xlsx
  cell carries its text. dev250 opens and saves such a file without losing the range. New
  `PropertyView.range` in `em`. (2) **Changed**: a unit that a dated stratigraphic event closes, by
  `changed_from` or by a BR linked to the event, lives in every epoch that begins before the event, so also
  in the one the event falls in; when the event begins exactly with an epoch the unit is not in it. Without
  a date nothing changes. Computed, no edge is touched: `unit_life`, `epoch_presence`, `epoch_instances`,
  the life table and the provenance. Shared cases: `tests/fixtures/event-passage-parity.json` (38, 7 new).
  `tests/test_col10_intervallo_ed_epoca_dellevento.py`.
- **The library and the app give one answer** (MICRO-COL9, decisions of E.D., 28 December 2026, 11:36; no
  datamodel change; docs `docs/s3dgraphy_core_concepts.rst`, Instance Chains, and `docs/local-system.md`).
  (1) **Changed**: in `api.epoch_instances` `epochs` are the epochs the unit lives in, computed by
  `unit_life`, oldest first; those written on it (`has_first_epoch`, `survive_in_epoch`) are in the new
  `written_epochs`. A script that read `epochs` for the edges must read `written_epochs`. No edge is
  touched. (2) **Changed**: `visible_in.models_showing` lists 3D models only, no longer the photographs a
  unit links or is outlined on; `visible_in.is_model` says what a model is. Both readings take `index`,
  for a caller that asks about many units. (3) **Changed**: the Italian sentence of `unit_life` says
  «ancora esistente» in place of «still existing»; the status is still `still_existing`. Shared cases with
  EMStudio: `tests/fixtures/epoch-instances-parity.json` (18), `models-showing-parity.json` (8, new);
  `unit-successor-parity.json` and `event-passage-parity.json` regenerated.
  `tests/test_col9_due_risposte_uguali.py`.
- **The control points leave in RDF, and an EPSG code is a type** (MICRO-CAP2, decisions of E.D., 27
  December 2026 and 28 December 2026, 10:58; node datamodel 1.6.104, connections 1.6.90, `em.ttl` 1.6.61;
  no new node, edge, field or term; docs `docs/control-points.md`, In RDF). (1) Each point of a
  `GCPSetNode` is a `crm:E53_Place` with its WKT position, the CRS of the set a `crmgeo:SP4`; the
  observations, `excluded`, `control` and `accuracy_m` are `rdf:JSON` notes; all of it comes back. A
  survey act with a person and a date is also a `crmsci:S23`. Photographs leave without private paths.
  (2) **Fixed**: `has_gcp_set` left as `crm:P130_shows_features_of` and came back as a
  `generic_connection`; it is `prov:wasDerivedFrom` and `crm:P67_refers_to` now. (3) **Changed RDF**:
  `GeoPositionNode.epsg` is `crm:P2_has_type` towards a `crm:E55_Type`, the IRI of the OGC register, no
  longer the text «EPSG:3844»; the same for the EPSG `crs` of a measured length, area or perimeter,
  until now in `em:crs`. RDF written before is still read. A query on the old texts must be changed.
  `tests/test_cap2_capisaldi_e_crs_in_rdf.py`.
- **A file opens without the extensions that wrote it, and nothing of it is lost** (MICRO-EXT1, decision
  of E.D., 28 December 2026, 10:48; no datamodel change; docs `docs/s3dgraphy_import_export.rst`, Files
  Written with an Extension; em.json specification, Editor's Draft 1.2, §3.1, §4 rule 8, §6). **Fixed**:
  an edge of an unknown type was announced as «kept as written» and then skipped, because the reader
  asked the connections datamodel and `Edge` its own list: there is one answer now
  (`s3dgraphy.foreign`) and one gate, `Graph.add_edge(..., keep_unknown=True)`, for whoever reads or
  copies; elsewhere an unknown type is still refused. Also kept, and lost until now: the data of an
  unknown node named like a yEd drawing key or a node attribute; the unknown keys of the document, a
  graph, a node, an edge, a link, `version`, `presentation`; a member that cannot be read, a second
  shelf, the layout of a special member; the vocabularies declared for an extension's values; the extra
  keys of `header.profiles` and the extension's own versions in the header. Joining two files brings the
  other's unknown sections and declared packages; moving, gathering and merging keep unknown relations.
  `MultiGraphManager.save_container`, the way EM Tools exports a project, wrote the graphs and the shelf
  only: the header, the DTC corpus, the periodizations, the layouts and the version of the file go back
  too (`container.apart_from_graphs`).
  Rooms: `add_edge` carries `extra`, the unknown keys of its edge; a merge of two copies of a node keeps
  the unknown keys; the ops that seed a room from an imported graph, and a connector's delta, carry the
  attributes of the edges. **Changed**: one warning per file says what is not known, who wrote it and
  that it is kept, in place of one line per node («degraded to base Node») and, for the types it names,
  of `profile_missing`. New `Container.foreign`, `unread_members`, `vocabularies_unread`, `unknown`.
  Shared cases with EMStudio: `tests/fixtures/foreign/`. `tests/test_ext1_un_file_si_apre_sempre.py`.
- **The datamodel cites only terms that exist** (MICRO-CID2, go of E.D., 28 December 2026, 10:28; node
  datamodel 1.6.103, `em.ttl` 1.6.60; no RDF changes). `em.ttl` declares `em:shift_x`, `em:shift_y`,
  `em:shift_z` and `em:rotation`, which the RDF exporter already wrote on `em:GeoPositionNode`; the
  datamodel names them in place of `Q9_is_expressed_in_terms_of`, a name of CRMgeo 1.2 that 2.0.1 does
  not have. `PeriodizationNode.source` and `HorizonNode.color` keep the IRI (`rdf`) and its explanation
  (`note`) apart. `tests/test_cid2_i_termini_cidoc_misurati.py`.
- **Working notes** (MICRO-COL8, decision of E.D., 28 December 2026, 10:27; node datamodel 1.6.102,
  connections 1.6.89, `em.ttl` 1.6.59, visual rules 1.6.78, translations 1.50; docs
  `docs/s3dgraphy_core_concepts.rst`, Working Notes). New node `CommentNode` («Note», «Nota»; search
  alias «comment»; `em:Note`, a `crm:E33_Linguistic_Object`): text in the description, `data.state`
  open or resolved, `data.date`; new edge `is_about` (`crm:P129_is_about`) to any node, one, more or
  none; author with `has_author`. No calculation reads a note (`notes.without_notes`); removing a node
  leaves its notes, with the warning `note_detached`. `api.notes`, `add_note`, `set_note_state`,
  `attach_note`, `detach_note`, `write_notes` (xlsx, csv), `note_boxes`, `deposit_copy`. Shared cases
  `tests/fixtures/notes-parity.json`. Draft glyph. **Changed**: the GraphML importer no longer skips
  the yellow boxes, it reads them and the yEd notes as notes, and the exporter and the patcher write
  them back; a yellow node of another shape is still left out, now with a warning. RDF, Heriverse and
  the Zenodo form leave the notes out unless `include_notes=True`; with notes in the study the form
  puts the em.json under `to_prepare` until `deposit_copy` made one without them.
  `tests/test_col8_le_note.py`.
- **The stratigraphic event dates the passage, and its simulation has a home** (MICRO-COL7, decisions
  of E.D., 28 December 2026, 08:40, 08:52 and 09:26; node datamodel 1.6.101, `em.ttl` 1.6.58, visual
  rules 1.6.77, translations 1.49, document types 2.6, **no new edge, node type or field**; docs
  `docs/s3dgraphy_core_concepts.rst`, Instance Chains). (1) With N `is_after` SE `is_after` O and dates
  on the SE, O ends when the event begins and N is born when it ends, if N `changed_from` O or a BR of
  O is linked to the SE; an event above a unit ends nothing by itself. `unit_life` gains `end_kind`
  `event`, `end_event`, `start_event`, `start_value`; new `unit_life.passages`, `birth_event`,
  `event_dates`, `closed_units` and `unit_state` (`api.unit_state`: «in corso: <SE>»); chronology rule
  `event`; warnings `event_outside_epoch`, `event_ends_before_it_begins`, `event_and_own_start`,
  `event_and_continuity`. Shared cases `tests/fixtures/event-passage-parity.json`. **Fixed**: the
  chronology ignored the dates written on an SE and gave it the TPQ of what is below. (2) RDF: an event
  that produces a unit is also an A4 with `AP7_produced`; the older takes `AP8_disturbed` or
  `O18_altered` by the range in the CIDOC registry; the importer does not read them back as edges.
  (3) The simulation is a document, no longer «a 3D simulation (em:RepresentationModel)» (EN and the
  eight translations); the moving bodies are the semantic shape of the event, animated;
  `api.simulation_pieces` reads the names in the `.glb`; DTC process kind `simulation`; media type of
  Alembic (`.abc`). **Changed**: `migrate_legacy_proxies` leaves the shape of an SE on the SE; an SE is
  no longer listed among the units visible in a model. (4) **Changed**: the glyph of the SE is an
  hourglass, `node_styles.SE.style.shape` `hourglass` (was `triangle`), solid line, aspect 0.75.
  `tests/test_col7_levento_stratigrafico.py`.
- **The newer unit closes the older** (MICRO-COL6, decisions of E.D., 28 December 2026, 08:33;
  connections 1.6.88, node datamodel 1.6.100, translations 1.48, **no new edge, node type or field**;
  docs `docs/s3dgraphy_core_concepts.rst`, Instance Chains). (1) When B `changed_from` A, A lives until
  B begins, with no BR to draw: computed by `unit_life`, never written. New statuses `moved` and
  `moved_undated`, `end_kind` `successor`, keys `successor` and `warnings` (`changed_from_undated`,
  `changed_from_too_early`, `continuity_after_changed_from`); chronology rule `successor`; the three
  warnings also in `dating_warnings`. Units, finds and series; functional units unchanged. Shared
  cases `tests/fixtures/unit-successor-parity.json`. **Changed**: a unit moved within one epoch no
  longer lives in the later epochs, and a survival written there reads as contradicting; the GraphML
  importer no longer writes its default survivals past the newer unit, and `materialize_continuity`
  draws no BR on a unit the newer one closes. (2) `api.unexplained_reconstructions`: a model is
  explained when the Narrative cites it, its document or a unit visible in it; **its epoch alone no
  longer explains it**. New `visible_in.documents_of_rm`; shared cases
  `tests/fixtures/unexplained-reconstructions-parity.json`. (3) `api.mapping_import_plan` and
  `mapping_rank` count the columns on the header row the mapping recognised, so the EM tables with a
  title above the header are covered; both return `header_row`, and `mapping_source_fields` takes it.
  `tests/test_col6_la_nuova_chiude_la_vecchia.py`.
- **A unit that moved is another unit, and the Narrative reads «visible in»** (MICRO-COL5, decisions
  of E.D., 27 December 2026, 18:21; connections 1.6.87, node datamodel 1.6.99, qualia 1.6.39,
  translations 1.47, **no new edge, node type or field**; docs `docs/s3dgraphy_core_concepts.rst`,
  Instance Chains). (1) The position of a moved unit (US12b `changed_from` US12) is on its proxy: its
  `geometry` property reaches a SemanticShape with only `data.transform`; the geometry stays one.
  New `geometry.proxy.is_pose_only` and `spatiotemporal.geometry_source`. `epoch_instances` gives the
  pose among the `placements` (`node_type` `semantic_shape`), before the RM of an older file, and does
  not take it for a geometry; the old `unit → RM` with a transform is read, not rewritten; the finds
  keep `has_representation_model_sf`. `proxy_status`, `units_without_3d` and `threed_instances` count
  the unit as drawn when an instance of its chain has the geometry; `gis.footprint` prefers a geometry
  to a pose; the RDF writes a pose alone also when it is the identity. `changed_from` no longer says
  «its representation models with their own transform» (EN and the eight translations). Shared cases
  `tests/fixtures/epoch-instances-parity.json` (by `make_epoch_instances_parity.py`). **Changed**: a
  shape with a transform and nothing else used to be read as the unit's geometry. (2)
  `api.unexplained_reconstructions`: a unit visible in a model has a model — annotated on it, measured
  on it, linked to it, documented by its document; the old edge still counts, and `represents` lists
  them all. New `visible_in.units_visible_in_rm`. `tests/test_col5_istanze_spostate.py`.
- **The control points of a Metashape project are kept** (MICRO-CAP1, decision of E.D., 27 December
  2026: the control points are a resource, like a 3D model or a point cloud; **no new node, edge,
  field or em: term**; docs `docs/control-points.md`). `metashape_to_dtc` writes the markers that have
  coordinates as one resource more (`dtc_kind: points`, the project's CRS in `data.frame`, a
  `content_digest` of the list), born from an act of `local_import`, and a `GCPSetNode` linked to it
  by `has_linked_resource`, the shape of `api.gcp_set_from_survey`: the marker's label is the name of
  the point, a marker that is not enabled is `excluded`, the observations stay. Written also when the
  placement is local, when there is no model and when the project declares no CRS (said, not
  invented). A network that changed is a new resource, `dtc_derived_from` and `was_revision_of` the
  one before. The verdict (absolute / local) is the same; a project with no marker gives the same
  graph. New key `control_points` in what `metashape_to_dtc` returns, and an entry of type `markers`
  in `resources`. **Changed**: the id of the set of markers comes from the digest of the list (a set
  written before, saying the same points, is recognised and completed, not doubled);
  `GCPSetNode.solvable` and `gcp_list` leave out an `excluded` point also when it has observations.
  `tests/test_cap1_i_capisaldi.py`.
- **The RM is of an epoch, the unit is visible in a model; and four touches before dev248**
  (MICRO-COL3, decisions of E.D., 27 December 2026, 13:00 and 13:40; node datamodel 1.6.97,
  connections 1.6.86, em.ttl (CRMem) 1.6.56, translations 1.46, **no new field, no new edge, no
  new em: term, no IRI renamed**; docs `docs/local-system.md`, `docs/proxy-measures.md`).
  (1) **«RM si lega solo alla sua epoca e l'US è visibile in un modello, microrilievo incluso»**:
  `RepresentationModelNode` is defined as the representation model of an epoch (EN and the eight
  translations), `has_representation_model` says epoch → RM (always this direction) and document
  → RM (only where the model comes from), `has_first_epoch` notes that RM → epoch is the old form;
  em.ttl comments of `em:RepresentationModel` / `em:StratigraphicRepresentation` follow. **This
  supersedes point 1 of MICRO-COL2**: `StratigraphicNode` as a source of `has_representation_model`
  moves to `read_only_sources` (read in older files, created by no tool, an `info` in
  `api.validate`); `promote_model_to_rm`, `build_photogrammetry_delta` and
  `epoch_scope.plan_model_kind` (a change of kind to RM binds the unit to the model's resource,
  else to its document) no longer write `unit → RM`; the units keep `has_documentation` and
  `has_linked_resource`, nothing is removed. New `s3dgraphy.visible_in`: `units_visible_in(graph,
  model)` and `models_showing(graph, unit)` — one reading uniting the annotation on the model,
  `has_linked_resource` from a unit, `has_documentation` to a document of the model and the old
  `unit → RM`, each unit once with its `via`; `photogrammetry.delta.series_units` is absorbed
  (kept for callers); the model card's `represents` (the name kept, the meaning «visible in»)
  reads it and keeps what it read before. (2) **One id for the same placement**: a placed landing
  gives its transform `photogrammetry.delta.placement_id` (numbers, origins, sensors), the id
  `promote_model_to_rm` gives: a placed landing and a promotion with the same placement are one
  transform; a landing not placed keeps its old id; transforms already written keep theirs.
  (3) **Measures from points to the millimetre**: a measure whose source is `points` is written
  rounded to the millimetre in its unit (`proxy_recipe.round_to_mm`, half up) and compared with
  the unit's at the millimetre; the box proposes to the millimetre; the points stay exact; a
  measure a person declared is never rounded. (4) **The box says the difference**:
  `api.proxy_measure_differences` (`box_points_differ`) when the unit's measure is kept and the
  points say another one — the box is not stretched — distinct from `proxy_measure_changed`.
  (5) **Born again in the second of its removal**: in `crdt.apply_op_to_section`, an `add_node`
  of a tombstoned stable id later than the tomb (at the millisecond) gives the fields it brings
  without a clock of their own the op's clock, so an old client's re-creation comes back as the
  room reads it; the tie rule stays (the birth must be later; same clock, the removal stands);
  the op itself is not rewritten. Shared cases `tests/fixtures/crdt-parity-rebirth.json` (by
  `make_crdt_rebirth_parity.py`, ops in the order given). `tests/test_col3_rm_epoca_e_us_visibile.py`;
  the COL2, COL1, il_modello_della_serie and photogrammetry_delta tests say no unit → RM.
- **The model of the series binds every unit, and the three points have a name** (MICRO-COL2,
  decisions of E.D., 27 December 2026, 10:26, «sì a tutte»; node datamodel 1.6.96, em.ttl (CRMem)
  1.6.55, **no new field, no new em: term**; docs `docs/local-system.md`). (1) **The series**:
  `promote_model_to_rm` binds every unit of the series to the RM, read by the new
  `photogrammetry.delta.series_units` — the units the document documents (`has_documentation`, as
  before) and the stratigraphic units linked to the model itself (`unit -has_linked_resource->
  model`, StratiField's series, the one EMStudio reads as `p.units`); each once, absent units not
  written. A placed landing gives the same RM-side edges. (2) **The epoch**: `epoch
  -has_representation_model-> RM` confirmed as the form written; `resources.graph_compose.epochs_of`
  now also reads `RM -has_first_epoch-> epoch` of older files, as `epoch_scope` and the blend folder
  already did. (3) **`three_point_level`**, a new key of `PRIOR_SENSORS`: three points of a
  horizontal plane picked on the model give its levelling (IT «messa in piano da tre punti»); EN and
  IT definitions in the datamodel note of `levelling_sensor`. It measures the levelling only
  (`RegistrationTransformNode.SENSOR_COMPONENTS`): said on another component it is kept and the
  judge adds the signal `sensor_not_for_component`. The SKOS concept for em-placement is in the
  report, to be carried to the vocabularies (`test_gli_stati_della_collocazione.AWAITING_VOCABULARY`
  until then). (4) `tests/test_col2_serie_e_tre_punti.py`: promote twice = the same graph, a series
  of three units, the StratiField series, the three points.
- **When a model may enter the Space: the local system** (MICRO-COL1, decision of E.D., 26 December
  2026, 23:05, confirmed 27 December, 00:12; no datamodel change; docs `docs/local-system.md`).
  (1) **One judge**, `s3dgraphy.photogrammetry.space_admission` / `api.space_admission` (and
  `study_system`): in a georeferenced study (`georeference_state` `declared`) all four components
  measured; in a study that is not georeferenced a **local system** — scale and levelling measured,
  orientation and position measured or **declared** `arbitrary` (undeclared is not enough). Answers
  `admitted` (`placement`: `placed` or `local`), `refused` (the missing components with their
  reason, the system named) or `unsaid`. A local placement read in a study georeferenced since is
  admitted with the signal `local_in_georeferenced_study`: signalled, never hidden by itself.
  (2) **`promote_model_to_rm` asks the judge**: a local system is admitted (RM described "in a local
  system", `placed: false`, `admission` in the answer), a refusal names the components and the
  system. `is_placed` / `is_metric` keep their meaning. **Changed:** in a study that is not
  georeferenced, an arbitrary orientation or position no longer refuses the promotion.
  (3) **An RM with no registration transform is not judged** (`unsaid`): the RMs placed in Blender
  keep being shown — proved on copies of Templu Mare v17 (98 RMs) and the Basilica (2).
  (4) **The same placement written twice is one**: the transform's id now includes its origins and
  sensors besides its numbers, so EMStudio and the node writing the same placement give the same RM
  and the same transform, and the second application changes nothing; the same numbers with other
  origins are another node, not an overwrite. (5) 58 cases shared with EMStudio and StratiGraph
  Server, `tests/fixtures/space-admission-parity.json`; `tests/test_col1_sistema_locale.py`.
- **The unit of the value read, and what was lost in RDF** (MICRO-MIS2, decisions of E.D., 26
  December 2026, 22:44, «Confermo le sei proposte»; node datamodel 1.6.95, em.ttl (CRMem) 1.6.54,
  **no em: term**; docs `docs/rdf-reading-act.md`, `docs/proxy-measures.md`). (1) **`read_unit`**:
  `property_source.read_property` writes on the extractor the unit of the value it read
  (`data.read_unit`) beside `read_value` and `read_at`, for every property with a unit; the three are
  declared on `ExtractorNode` — part of the act of reading, not a statement about the thing read. New
  `s3dgraphy.quantities.same_quantity`: `source_changed` and `proxy_measure_changes` compare
  quantities, not numbers (60 cm → 0.60 m is no change, 60 cm → 60 m is); their records gain
  `read_unit`/`current_unit`/`compared` (proxy: `used_unit`, `compared`); a reading written before
  1.6.95 is compared as before and says so (`compared: "unit_not_read"`). Four cases added to the
  ones shared with EMStudio (`tests/fixtures/proxy-measures-parity.json`). (2) **The old source
  after a correction** stays detached in the graph (documented); `property_source.unused_detached` /
  `api.unused_detached` say which detached nodes no longer serve anybody, so a tool can propose to
  remove them — never removed by itself. (3) **RDF**: the role of a point (`crm:P2_has_type`), the
  tool (`crm:P32_used_general_technique`), the point in the scene (`crm:P67_refers_to` an `E53_Place`
  defined by a WKT POINT Z in `em:LocalSceneFrame`), the value read and its unit (CRMinf I17
  propositions of the extractor's belief, `crm:P90_has_value` / `crm:P91_has_unit`), when
  (`crm:P4_has_time-span`), a property's unit (`crm:P91_has_unit`, now read back), a parameter's
  family (the `E29_Design_or_Procedure` its combiner `crm:P33_used_specific_technique`), order (its
  `rdf:Seq`), key (its label), origin (an `E13_Attribute_Assignment` typed by `crm:P2_has_type`) and
  typed value, an areal extractor's tool attributes (an `rdf:JSON` note of its procedure) —
  `s3dgraphy.exporter.rdf_reading_act`, both directions. Every term verified in the ontology files
  with its domain and range. (4) **There and back**: the recipe of the wall, the elevation, the box
  and the areal and an interpolation's descriptor go em.json → RDF → em.json and come back whole;
  the RDF files written before are read as before (`tests/fixtures/mis2-rdf-before.json`), plus the
  unit they already carried. `tests/test_mis2_unita_e_rdf.py`.
- **Where the files of a study live** (MICRO-LF1 «i luoghi dei file», decisions of E.D., 26 December
  2026, 11:31, 11:52 and 11:55; no datamodel change; new package `s3dgraphy.places`, docs
  `docs/places.md`). (1) **The standard tree has a version**: the versions are data
  (`JSON_config/em_project_tree_versions.json`: `1` of 4 Oct, `2` with `GIS/`, today's), each with
  `moved` from the one before; a study declares `header.project_tree.version` (nothing written:
  today's); `places.tree` recognises a folder (numbered forms `06_EM`, `05_RB`, `07_SB`), says its
  distance from a version, translates paths across versions, creates a tree of a version;
  `project_tree.find_project_root` and `search_bases` find a numbered project. (2) **The roles of
  the places** (work, one per study; other; archive; reference) declared once in `header.places`
  with the exception per resource, or deduced and said so (`places.roles.study_places`);
  `residency_detail` says what a written `residency` means at each address (disk, room store,
  synced cloud, bucket, archive, elsewhere) without rewriting it. (3) **In how many places each
  file is** (`places.count.file_places`): per fingerprint, the places, when and how verified (bytes,
  size, present, declared); one volume is one place (identified by its UUID, not its path); an
  OneDrive folder is disk + cloud, said synced; a placeholder is never read and counts only in the
  cloud; remakeable versions set aside; *safe* = two places, one off the computer; the study's line
  first says how many files are in one place only. (4) **First the fingerprint, then the path**
  (`places.relink`): changed, moved, renamed, rebase proposals, applied only by id with a yes (the
  copies of Templu Mare in `old_versions/`: 0 of 882 paths found, 882 one folder up). (5) **From a
  room to a folder** (`places.room_export`, the twin of `room_import`): `keep` or `standalone`,
  standard tree, relative paths, verified by sha256, resumable, never overwriting, the embargo
  respected and named; `header.places.origin` for a standalone study. (6) **The list of a fixed
  version** (`places.manifest`): every cited file with sha256, md5, size and places, `verify`,
  `SHA256SUMS`, and the form of a Zenodo deposit (no network call). `api`: `em_tree_versions`,
  `em_tree_distance`, `study_places`, `declare_study_places`, `file_places`, `propose_relinks`,
  `apply_relinks`, `room_export`, `fixed_version_manifest`, `verify_fixed_version`,
  `zenodo_deposit_form`. `tests/test_lf1_*.py`.

### Changed
- **The label of the RM in the ontology: «Epoch Representation Model»** (MICRO-COL4, decisions of
  E.D., 27 December 2026, 16:50; em.ttl (CRMem) 1.6.57, node datamodel 1.6.98, which carries the
  CRMem version; **no new term, no IRI renamed**). `rdfs:label` of `em:StratigraphicRepresentation`
  was «Stratigraphic Representation Model»; the IRI is the same, so published graphs keep working,
  and the comment says so. `has_representation_model` is described as epoch → RM also in
  `docs/s3dgraphy_json_config.rst` and `docs/s3dgraphy_core_concepts.rst`. **«Visible» includes the
  measure**: a unit measured on a model, also with no areal, is visible in it. `units_visible_in`
  already did so: it is now said as a decision in its docstring and in `docs/local-system.md`, with
  tests; no behaviour changes. `tests/test_col4_il_nome_dell_rm.py`.
- **Withdrawing a placement, and the unit of the file** (MICRO «ritirare una collocazione e tenere
  l'unità del file», decisions of E.D., 25 December 2026; node datamodel 1.6.91, em.ttl 1.6.51;
  1.6.0.dev243). (1) A correction of the identity card that measures nothing (every component
  `arbitrary` or «I don't know»), on a model whose placement in force measures something, now
  WITHDRAWS it: `build_model_card_delta(…, graph=…, reason=…)` writes a new
  `RegistrationTransformNode` — the last added, so the one in force — measuring nothing, with its
  birth stamps (who, when) and its description (why, and which placement); the withdrawn one is
  never edited. `is_placed` is false again; `ModelCardDelta.withdrawn_id`; `ModelCard.placed` and
  `ModelCard.withdrawn` (read back only); `model_card.placement_withdrawn_of` /
  `api.placement_withdrawn_of`. Placing again as before is a new transform id. No new field or
  edge for the withdrawal. (2) **Behaviour change**: the unit of the file is on the model's
  resource, `ResourceNode.unit` (`data.unit`, `em:coordinateUnit`), with its source in the
  resource's `field_sources`, with or without a registration; `raw_values` no longer carries it;
  a dev242 graph (unit in `raw_values`) is still read. `tests/test_ritirare_la_collocazione_e_l_unita.py`.
- **The identity card of a model: five refinements** (MICRO «la carta d'identità, cinque ritocchi»,
  decisions of E.D., 25 December 2026; node datamodel 1.6.90, em.ttl 1.6.50; 1.6.0.dev242). (1) `date` is
  declared on every DTC step (`DTCAcquisitionNode`, `DTCProcessNode`; RDF `crm:P4_has_time-span`
  to a minted `crm:E52_Time-Span`, read back); `attribution.acquisition_dates` / `acquired_of`
  read the date of the process that made a model with no capture when no capture is met, and
  accept the model's resource itself. (2) `RegistrationTransformNode.raw_values` (`em:rawValues`):
  the unit and the compass/GNSS values read from the file. (3) `field_sources`
  (`em:fieldSources`) on `ResourceNode` and `RegistrationTransformNode`: `file` or `declared` per
  field of the card; `model_card_of` returns them, and the unit and `file_hints` too. (4) A
  phone's LiDAR stays `device.scanner` (docs). (5) **Behaviour change**: `build_model_card_delta`
  writes no registration when nothing is measured (all `arbitrary` or none said), as the
  photogrammetric landing; a sensor on a non-prior component is refused by the card itself.
  `tests/test_la_carta_d_identita_cinque_ritocchi.py`.
- **What a series' model becomes in the room** (MICRO «il modello della serie», E.D. 23 December
  2026 18:55 and 20:15, with the four components of 24 December; 1.6.0.dev238).
  `build_photogrammetry_delta` now lands ONE campaign document (`node_type` `document`, the series;
  its id from the acquisition) with the photographs as its files (`has_linked_resource`, not
  sub-documents), the date of the shots on it (`data.acquired`, `{start, end}` for a campaign, and
  `data.absolute_time_start`), and every unit of `subject`/`subjects` pointing at it with
  `has_documentation`. Then it forks on PLACED (the four components measured, control or prior):
  a placed model becomes a representation model — `Document → has_representation_model → RM`,
  `unit → has_representation_model → RM`, `RM → has_linked_resource → model`, the placement on the
  model, and `epoch` (an id, or a payload for a new one) `→ has_representation_model → RM`; a model
  NOT placed stays a file of the document, with no RM, no epoch and **no transform** unless at
  least one component is measured (a LiDAR scale is kept; an all-arbitrary transform is no longer
  written — the absence of `has_registration_transform` is the statement). The D7 is unchanged.
  **Behaviour change**: the `unit → has_linked_resource → model` shortcut is no longer written.
  New: `promote_model_to_rm` (a document-model becomes an RM with the placement of whoever places
  it — refused unless the transform places, naming the components that are not measured; the RM id
  is `rm_id_for(model)`, the same a placed landing gives), `present_state_epoch` (the epoch that
  covers the year of the acquisition, or a new «Stato attuale» from that year as a payload), both
  in `s3dgraphy.api` too. `model_products` accepts the campaign document or the RM and reads the
  bare mesh and the cameras through the model it holds. The verses were read in the connections
  datamodel, not deduced (`has_representation_model` FROM Epoch / Stratigraphic / Document TO the
  RM; `has_documentation` FROM the unit TO the DocumentNode); no datamodel change.
  `tests/test_il_modello_della_serie.py`; four older tests follow the rule.

### Fixed
- **The fourteen red tests of the suite** (MICRO-RIP4 point 4, E.D. 26 December 2026), red since
  dev243 or earlier; the whole suite is green. Tests left behind, aligned: the four `sync/*` (the
  place chain gives the saggio/area its own LocationNodeGroup since 11 October, so the struttura
  and ambient checks look at the groups of their dimension; the pyArchInit mapping lost
  `create_empty` on 18 June, so only columns with a value make a PropertyNode, and the test now
  also checks the others make none); `test_graph_removal` parity (the header's format stamps are
  not compared); `test_lossless_roundtrip` ×2 (a continuity node is keyed by the unit it closes —
  every BR is named «continuity_node» — the diamonds the GraphML export materialises are
  tolerated on the GraphML leg, and so is the importer's `derived` mark on a has_property reached
  through a `_PD` group); `test_narrative_*` ×2 (a fixture of dev13 read through later migrations:
  the narrative nodes and their edges come back exactly, and the re-export is a fixed point);
  `test_wheel_drift` (the stale wheel declares the source's version, which is the trap). Defects,
  corrected: `test_il_proprietario_si_legge` named the old owner in front of moved repositories in
  its own docstring, and `test_release` in its fake site page. Three `il_proprietario` tests
  depend on the place the suite runs in: in a copy whose `origin` is not a GitHub URL (a local
  clone) they fail with «remote non riconosciuto».
- **The dead IRIs the CIDOC registry found** (MICRO «gli IRI morti del registro», 25 December
  2026). `cidoc_registry.audit_datamodel()` on HEAD finds no dead IRI: the two the registry session
  listed on 18 December (`SP10_Declarative_Time-Span`, `S4_Observation`) were repaired in node
  datamodel 1.6.78 (MICRO-PT65), and `KNOWN_DEAD` was already empty. Their old names still lived in
  the prose: `docs/crmem.rst`, `docs/s3dgraphy_core_concepts.rst`, `docs/ontology-mapping-system.rst`
  and the msgids of the Italian docs-api catalogues of HorizonNode and NegativeTopographicUnitNode
  now write `crmgeo:SP10_DeclarativeTime-Span` and `crmsci:S4_Single_Observation`. No datamodel,
  em.ttl, exporter or mapping changed, so no bump. `tests/test_iri_morti_del_registro.py` checks
  every prefixed CIDOC-family name in `docs/` and `docs-api/` against the registry; it freezes
  `crmgeo:SP5_Geometric_Place_Expression` and `crmgeo:SP5`, which hang on E.D.'s open CRMgeo
  decision (21 September 2026).

### Added
- **The measures are the object's, the proxy combines them** (MICRO-MIS1, decisions of E.D.,
  26 December 2026, 14:00 and 14:10; node datamodel 1.6.94, connections 1.6.85,
  em_qualia_types 1.6.38, translations 1.45; no node, edge or quale added; after 1.6.0.dev245, no version bump: the release is E.D.'s).
  `computation_parameter` declares its families and the new `proxy_construction` (the
  drawing choices of a proxy: `head_reading`, `pivot`, `view_side`, `offset`; `height`,
  `thickness`, `depth` only when they are not measures of the object); `extracted_from`
  gains `proxy_measure_note`; CombinerNode's description (nine languages) says what a proxy's
  combiner combines. `proxy_from_points(…, measures=, parameters=, decisions=, read_at=)`:
  a measure is written on the unit when missing (source: a property, extractors already in
  the graph, a document, a person by `has_author`) and read for the proxy by one extractor
  `<unit>.<quale>` (`extracted_from` the property, `read_value`/`read_at`), combined by the
  combiner; a different value already written (compared in metres) writes NOTHING and
  returns `written=False` with `conflicts` and the three ways `use_unit`, `correct`,
  `drawing_only`; parameters are `computation_parameter` of the combiner; a point
  `"annotated": False` is kept in one extractor per role, its place a polyline. Without
  them the graph is dev245's (`tests/fixtures/proxy-points-dev245.json`). New module
  `s3dgraphy.geometry.proxy_recipe`: `proxy_recipe` (tool, points with role and order,
  measures, parameters with origin, missing, defaults), `proxy_measure_changes`,
  `measure_conflicts`, `box_measures` + `write_measure` (the seven-point box proposes
  length, thickness, height with their extractors; the proxy keeps combining the points),
  `measure_cycle` / `proxy_measure_cycles` (refused when writing, a `[proxy_measure_cycle]`
  warning of `api.validate`); `api` wrappers of the same names. em.json round trip whole;
  RDF and GraphML lose the extractors' attributes and the parameters' data (no em: term
  yet; frozen in the tests). Cases shared with EMStudio: `tests/fixtures/proxy-measures-parity.json`.
  `docs/proxy-measures.md`; `tests/test_mis1_misure_e_proxy.py`.
- **A surface with more than one ring** (MICRO-RIP5, E.D. 26 December 2026, on the first question
  of EMStudio MICRO-PT126; node datamodel 1.6.93, em.ttl 1.6.53; 1.6.0.dev245). An
  `AnnotationRegionNode` of `geometry_kind: "surface"` may carry `data.rings`, every ring of an
  areal joined from several pieces: islands counter-clockwise and holes clockwise around the
  surface's normal (the vector area of the largest ring, always an island). `data.coords` stays
  the first ring, the largest, so today's readers keep reading an area; a surface of one ring is
  written exactly as before, without `rings` (same data, same region id). The rings are put in
  WKT's order (islands from the largest, each followed by its holes); only the order is set, never
  a vertex nor a winding. The area is the islands' less the holes', the perimeter and
  `vertex_count` every ring's. Refused with a sentence, never mended: a degenerate ring, two rings
  that cross (within the new `coords.ring_cross_tolerance`, 0.01 m along the normal: further apart
  they are two layers), a hole in no island; `ring_problems(rings)` says it before writing. WKT
  `MULTIPOLYGON Z` (a `POLYGON Z` with holes is read too; `wkt_to_rings`), glTF one `LINE_LOOP`
  per ring, the `.glb` above the threshold one primitive per ring, RDF and em.json there and back.
  `check_rings`, `ring_roles`, `rings_area`, `rings_perimeter`, `rings_to_polygons`,
  `surface_rings`; `place_reading(…, {"geometry_kind": "surface", "rings": […]})`; `measure()`
  gives `ring_count`. No em: term (GeoSPARQL has the shape). **Behaviour change** of the em.json
  reader (and of the RDF reader, which uses it): a node its constructor refuses is kept as a
  generic node that keeps its type and all its data, with the warning, as a node of an unknown
  type already was; until dev244 its constructor fields were dropped and the next save lost them.
  Mappings re-stamped, version pins moved, node registry, docs-api and the generated report
  refreshed. docs/surface-rings.md; tests/test_rip5_piu_contorni.py.
- **The name of the site a resource comes from** (MICRO-RIP4 point 3, E.D. 26 December 2026,
  proposed by EMStudio MICRO-PT123). `ResourceNode.properties.origin_site` (`data.origin_site`,
  RDF `em:originSite`, a plain literal): the name beside the fence `scope: other-HDT`, written only
  when known (not known stays not known, the own site never written). CIDOC has no literal for a
  site's name (its form needs an `E27_Site` entity with an `E41_Appellation`): said in the note
  and in em.ttl. The RDF exporter emits it and the reader reads it back;
  `shelf.core.add_to_shelf(origin_site=…)` and the shelf entry carry it, `dtc.corpus.mirror_resource`
  copies it. Nodes 1.6.92, em.ttl 1.6.52 (CRMem); mappings re-stamped, version pins moved, node
  registry, docs-api and the generated report refreshed. docs/model-card.md;
  tests/test_rip4_sito_di_provenienza.py.
- **One guardian of cycles in time for everybody** (MICRO-RIP4 point 5, E.D. 26 December 2026).
  `s3dgraphy.temporal.no_cycle` — `would_close_cycle(graph, source, target, edge_type)`,
  `check_relations(graph, relations)` (several relations of one gesture, in order),
  `CycleIndex` (`knots()`, `same_knot()`), `CycleRefusal` (`kind` order / same / self, `newer`,
  `older`, the `road`, the `direct` relation, `sentence()`, `as_dict()`): pure, it writes nothing
  and blocks no importer; for whoever writes with a gesture. The relations are the datamodel's
  (`ordering_edges()`, `same_time_edges()` + `has_same_time`), epochs left out, a knot already in
  the data left alone. The twin of EMStudio's `no-cycle.ts` (MICRO-PT124):
  `tests/fixtures/no-cycle-parity.json` (written by `make_no_cycle_parity.py`) holds the answers
  both give — 989 of 989 alike. docs/no-cycle.md; tests/test_rip4_guardiano_dei_cicli.py.
- **A repaired file says it, and the version lost in the cut** (MICRO-RIP4 points 1–2, E.D. 26
  December 2026). Every repair that changes an em.json appends one short entry to
  `header.repairs` — `at`, `tool` (`s3dgraphy.repair`), `version` (the library's), `ways`
  (`safe` / `choices` / `reference`), `lost`, `recovered` (from the good copy), `set_aside` and
  one English sentence, no person's name — also in a file without a `version` block (no
  «version 1» is opened for it). `header.note` and `header.derived_from` are left as they were.
  The header is not content, so the note makes no version; the container keeps it through
  `parse_container`/`build_container`. With a good copy beside a cut file, the lost `version`
  block is replaced by the copy's number + 1 with `was_revision_of` = the copy's id (an action
  with `source == "reference"`); without one the loss is said as before.
  `repair.cure.repair_note`. docs/repair.md; tests/test_rip4_traccia_della_riparazione.py.
- **The repairer of em.json files** (MICRO-RIP1 «il riparatore», E.D. 25 December 2026). New
  package `s3dgraphy.repair`, logic without interface, for EMStudio, EM Tools, Heriverse and the
  node: `diagnose(source, *, name=None)` lists the faults of an em.json given as bytes, text or a
  dict (stable `code`, `key`, `severity` `does_not_open` / `opens_with_losses` / `to_review`,
  line and column or graph and id, an English sentence, the safe cure and the choices), never
  raising; `repair(source, *, choices=None, reference=None, name=None, at=None)` returns a NEW
  document with what was done, what was lost (by name) and the remnants (kept as they were). 36
  fault codes: of the file (empty, zeros, zero tail, zip, BOM/UTF-16, encoding, git conflict
  markers, control characters, cut, broken, trailing data, NaN/Infinity, duplicate keys, OneDrive
  conflict copy), of the container (header, unknown version, newer schema, blocks of the wrong
  kind, missing or duplicate `graph_id`, missing active graph, version id not matching) and of the
  graph (node without id or type, duplicate or conflicting ids, unknown node/edge types, edges to
  nowhere or without type, duplicate edges and relations, cycles in the stratigraphic order,
  reversed epochs). Safe cures always; the others only by the caller's choice; cycles and
  conflicting ids never by themselves. A cut file keeps every complete record; with
  `reference=` an earlier revision gives back what came after the cut, each piece marked. The
  act is a new project version (`was_revision_of` the old id, declared not valid, never
  recomputed); nothing in `node.data`. A sound file comes out byte for byte; repairing twice is
  repairing once. `python -m s3dgraphy.repair file.em.json [--out new.em.json]` (refuses the
  original). `docs/repair.md` (API and the table of codes, with what the reader does today);
  `tests/test_repair.py`, one fixture per fault in `tests/fixtures/repair`; copies of three real
  files cut in 200 places each with `S3DGRAPHY_REPAIR_REAL_FILES`.
- **The identity card of an imported model** (MICRO «la carta d'identità del modello», decision of
  E.D. 25 December 2026; 1.6.0.dev241). New module `s3dgraphy.model_card` and three doors in
  `s3dgraphy.api`: `read_model_card(raw, filename)` reads a glb (asset generator/copyright and
  `extras`), a ply (header comments) and a usdz (its `.usda` text layers) into a partial
  `ModelCard` — who made it, when, the device, the capture app and version, the unit, heading and
  GNSS hints, the method when the app is a phone's LiDAR app, the four components of the placement
  — each field `file` or `ask`; `build_model_card_delta(card, checksum=…)` writes the model's
  resource (the photogrammetric delta's id), the capture (`dtc_acquisition`, `laserscanner` for
  LiDAR, `photo` for photogrammetry, with `data.date` and the app as `software`), the process
  (`dtc_process` with its software), the device (`dtc_device`, `dtc_happened_on_device`), the maker
  (`AuthorNode`, `has_author`; the graph's own by ORCID iD), the placement (a
  `RegistrationTransformNode` only when at least one component is declared; `control` refused) and
  `has_linked_resource` from the units; `model_card_of(graph, model_id)` reads the card back (also
  of a model of the photogrammetric landing). No datamodel change. `docs/model-card.md`,
  `tests/test_la_carta_d_identita_del_modello.py`.
- **The diary is a document; the mode is said in the technique; three defects** (MICRO «il diario
  e tre difetti», decided by E.D. 15 December 2026). `em_document_types.json` **2.5**; nodes,
  connections, qualia, visual rules and em.ttl unchanged; no new node type. (1) **The type of a
  document**: a fourth datum of a `DocumentNode`, declared and optional, beside role, content
  nature and geometry — `data.document_subtype` with its category in `data.document_type`, from
  the vocabulary of the document types, not a closed list in the code. New category
  `field_documentation` with `field_journal` (the giornale di scavo: a DocumentNode, not a
  NarrativeNode; the recordings of a dictation stay beneath it as the guarantee of the act, the
  versions of the transcript are its files), `record_sheet`, `excavation_report`; and
  `historical_documentation.oral_source`. No AAT concept (not verified). Published in SKOS as
  the originated module `em-document-type` 0.1.0 of ExtendedMatrix/vocabularies (seven
  concepts, `skos:notation` = the key). The DocumentNode docstring and `docs/api/nodes.rst` say
  it. (2) **The mode of a recording** (`docs/dtc-profile.md`): the controlled pair in
  `transformation.technique`, `command` / `comando` and `diary` / `diario`. (3)
  `sampling.set_recovery_state` refuses an RSF (fixed by definition, a spolium in a wall) with
  the reason, and anything that is not an SF; `find_out_of_bag` and `set_from_container` refuse
  a missing bag (empty, blank, and now `None`, which made a bag named «None») before writing
  anything; **`sampling.set_property`** is the public name of the module's way of writing a
  property (`_property` stays its alias). `tests/test_il_diario_e_tre_difetti.py`.
- **The states of a placement; the control points born from a survey** (MICRO «gli stati della
  collocazione di un modello, e i GCP del rilievo», 24 December 2026, E.D.). Nodes and node
  registry **1.6.86**, connections **1.6.82**, em.ttl **1.6.47**; qualia, visual rules and
  translations unchanged. (1) **Four components, each with its origin**:
  `RegistrationTransformNode` declares `scale_origin` (as before), `levelling_origin` (the
  rotations about X and Y), `orientation_origin` (the rotation about Z, the north) and
  `position_origin` (X, Y, Z), each `control` · `prior` · `arbitrary`, absent = «I don't know»;
  a prior may say its sensor, `sensors={"scale": "lidar", …}` → `data.<component>_sensor`, one
  of `lidar` · `imu_gravity` · `compass` · `gnss` · `measured_distance` (`PRIOR_SENSORS`),
  refused on anything but a prior. `node.origins`, `node.sensors`, `node.placed`.
  **`is_placed(graph, model_id)`** («collocato»: ONE placement with all four measured) and
  **`placement_origins_of(graph, transform_id)`** (declared, else deduced: a transform with a
  control set is control on all four), both in `s3dgraphy.photogrammetry` and `api`. Placed is
  not georeferenced. `build_photogrammetry_delta(origins=…, sensors=…)`: absolute mode writes
  control on all four, local never control, a conflicting transform is refused.
  `registration_nodes` (a registration by points) writes control on levelling, orientation and
  position, and on the scale only when it fitted one; a transform with `data.scaled` false is no
  longer deduced scale-control. RDF `em:levellingOrigin`, `em:orientationOrigin`,
  `em:positionOrigin`, `em:<component>Sensor`, read back. A LiDAR scan: scale prior (lidar), the
  rest arbitrary — metric, not placed. (2) **The vocabulary**: the SKOS module `em-placement`
  (ExtendedMatrix/vocabularies 0.1.0, components, origins and sensors, it/en), `scheme` on each
  property. (3) **The GCPs are born from a survey**: `has_linked_resource` admits `GCPSetNode`
  as a source, to the ResourceNode of the survey's file; **`api.gcp_set_from_survey(text,
  node_id, crs=…, survey=…)`** reads the points (name and coordinates, no observation) and
  gives the edge; `api.surveys_of`; `GCPSetNode.add_observation(point, image, pixel)` adds where
  a point was seen. Tests `tests/test_gli_stati_della_collocazione.py`.
- **Existence, expected on six types alike; the class of a quale for its aliases** (MICRO-PT104,
  23 December 2026; E.D. 09:06, «Sì a tutto» on the questions of the PT102 report). Qualia
  **1.6.37**; no other datamodel moves. (1) **`expected_for`**, a declarative field of a quale
  (rule in `metadata.expected_for_rule`): the node types, written as in the node datamodel, on
  which it is expected. `existence` declares `USD`, `serUSD`, `USVn`, `VSF`, `serUSVn`,
  `serVSF`, and its description no longer splits «de facto required» from «expected».
  `terms.expected_for(quale)`, `terms.expected_qualia(node_type)`, `terms.check_expected_for()`
  (every name a stratigraphic node type). Nothing is refused or warned when the property is
  missing. CIDOC of `existence` unchanged (`crminf:I4_Proposition_Set`). (2) **RDF**: the
  exporter gives the class of a quale to the names `property_names` reads as it (`esistenza` →
  `crminf:I4_Proposition_Set`, `material` → `crm:E57_Material`), in `get_qualia_crm_iri` and
  `qualia_class`. A graph already written with those names exports differently: the
  PropertyNode `material` was `em:Qualia`, now `crm:E57_Material`. The round trip gives back the
  same names, values and edges. Tests `tests/test_pt104_existence_attesa.py`.
- **The secondary products of the photogrammetric act; where the scale comes from** (MICRO
  «fotogrammetria: i prodotti secondari e l'origine della scala», 23 December 2026; E.D. 07:15:
  point 1 road (b), point 2 on the transform, point 3 only noted). Nodes and node registry
  **1.6.85**, em.ttl **1.6.46**, translations **1.42**; connections unchanged. (1) **The act
  declares its other products**: `build_photogrammetry_delta(products=[…])` takes
  `ProducedOutput(role, checksum, url?, media_type?, residency?, name?)` (or the same as a record;
  `api.produced_output`), role one of `mesh` (the bare mesh one projects onto) · `cameras` ·
  `point_cloud` · `archive` (`PRODUCT_ROLES`, declared in
  `DTCProcessNode.properties.products`). They live ON the crmdig:D7 as `data.products`, not as
  nodes: made for machines, never among the sources nor in the resources panel. Canonical order
  (role, digest); the same product twice is one; no role or no checksum is refused. Without
  `products` the delta is as before. **`model_products(graph, model_id, role=None)`** (also
  `api.model_products`) finds them from the model, with the `process_id` they were read on. RDF:
  each a `crmdig:D1_Digital_Object` minted under the act's IRI (`<act>/product/<role>/<digest>`),
  `crmdig:L11_had_output` + `prov:generated` of the same D7, `em:productRole`, `em:checksum`,
  `em:residency`, `dcterms:format`; read back into `data.products` (no node is made of them).
  (2) **`RegistrationTransformNode.scale_origin`**: `control` (GCP) · `prior` (LiDAR, scale bar)
  · `arbitrary` (the bundle resolved it at will — bare ODM); absent = not declared, read as «I
  don't know». Absolute mode writes `control`; local takes `prior` or `arbitrary` from
  `build_photogrammetry_delta(scale_origin=…)` or from the caller's transform; `control` without
  a control set, anything else with one, or two origins disagreeing are refused.
  **`is_metric(graph, model_id)`** and **`scale_origin_of(graph, transform_id)`** (also in
  `api`): a transform written before is read as `control` when `has_gcp_set` points at a set,
  otherwise as undeclared; no transform → not metric. No warning, no check (E.D.: the library
  declares, it does not watch). RDF `em:scaleOrigin`, written only when declared. Tests
  `tests/test_fotogrammetria_prodotti_e_scala.py`.
- **The bag of finds becomes a node; the sample receives photographs** (MICRO «il sacchetto diventa
  un nodo», 23 December 2026; E.D.'s decision of the same day, which REPLACES decision 2 of
  MICRO-DM1, 15 Dec: «the bag is a card attached to the unit, no new node type»). Nodes and node
  registry **1.6.84**, connections **1.6.81**, qualia **1.6.36**, em.ttl **1.6.45**, visual rules
  **1.6.76**, translations **1.41**. (1) **`FindsBagNode`** (abbreviation BAG, `node_type`
  `finds_bag`, section `sample_nodes`; `nodes/finds_bag_node.py`): the bag of finds of a unit as a
  thing — its name the bag's number as written, `collected_from` its unit (new edge, US or USN,
  `em:collectedFrom`; reverse `filled_bag`), holder of its counts `finds_count` (class and part on
  each count; no more counts on the unit); a find taken out of it is `taken_out_of` it (new edge,
  SF/RSF → bag, `em:takenOutOf`; reverse `gave_find`), which replaces the property
  `from_container` (superseded, still read). Both edges declare `cidoc` empty, their em:
  shortcuts on `crm:E18_Physical_Thing`. The bag is a source of `has_linked_resource`
  (photographs), `has_documentation`, `has_property`, `has_author`. CIDOC class **crm:E78 Curated
  Holding**, a proposal written in ONE place (`FindsBagNode.mapping.cidoc`; alternative E19/E22,
  to be discussed with Felicetti). (2) **`SampleNode` is a source of `has_linked_resource`**: a
  photograph of a sample is linked to it, as for the units. (3) **`s3dgraphy.sampling`**:
  `add_bag`, `find_bag`, `bags_of`, `unit_of_bag`, `bag_counts`, `bag_of`; `add_count`,
  `bag(s)`, `find_out_of_bag`, `set_from_container`, `from_container` work on the node
  (`set_from_container` now returns the bag node); **`migrate_bags`** (also
  `api.migrate_bags`, with `api.needs_bag_migration`) turns a graph of the old model into the new
  one once — the same PropertyNodes re-tied to the bag (ids and paradata kept), `from_container`
  into the edge; nothing invented (what cannot be placed is listed in `left`), idempotent. (4) A
  PROVISIONAL glyph, marked as such: the HDT-O plate with a bag closed by a tie
  (`src/2D/bozze/finds_bag.svg`, `2d_glyphs.finds_bag` `draft: true`, `node_styles.BAG`) — the
  graphic language of EM is E.D.'s. Labels and descriptions in the nine languages; every
  shipped mapping re-stamped. Tests `tests/test_il_sacchetto_diventa_un_nodo.py`; the two bag
  tests of `tests/test_dm1_campione_reperto_sacchetto.py` reversed.
- **`existence` is a quale; the columns of the source list; mapping grammar 1.10** (MICRO-PT102,
  23 December 2026; E.D. 06:39 «Sì a tutto e ok alle proposte alle 4 domande»). Qualia **1.6.35**,
  translations **1.40**, mapping grammar **1.10**. (1) **`existence`** (epistemic › assertion, a
  new subcategory): that the unit existed, said explicitly and carried to a document — a statement
  in words (`string`, `natural_language`), not a yes/no; de facto required for the units
  reconstructed by typology (USV/n, VSF, serUSVn, serVSF) and expected on a USD; RDF
  `crminf:I4_Proposition_Set` (on a unit of the virtual family the belief's `J4_that` is the unit
  itself, as before). The graphs that wrote `existence` or `esistenza` without the quale stay
  valid: `property_names.esistenza` reads the Italian name as the quale (`terms.quale_of`), and the
  exporter's reconstruction claim reads it too (`rdf_exporter._is_existence`); nothing is
  rewritten. Labels in the nine languages. (2) **`value_terms` onto the datamodel's closed
  fields** (grammar 1.10): an entry of `terms` may be `{"fields": {"content_nature": "3d_object",
  "document_type": …, "document_subtype": …}}` — a table of CORRESPONDENCES where a value with no
  entry does not enter (`value_terms.closed_fields`, `fields_for`, `is_fields_column`; the generic
  importer writes the fields and warns the value it could not place). Every shipped mapping is
  re-stamped. (3) **The source list** (`importer.source_list`, `em_sourcelist_en` /
  `em_sourcelist_it`): «original id.» → a property of the document with the quale
  `inventory_number`; «Notes» after the description (`compose`, «Notes: …» / «Note: …»), the
  comparison on the composed text (never twice; a note written later is a difference); «Type» →
  the table of correspondences in the mapping, English and Italian, from the values measured in the
  lists at hand (`unmapped_terms` in the plan for the rest); «Url» as it is; «Property that can
  validate» stays in the sheet, «Preview» has no field. Tests
  `tests/test_pt102_existence_colonne_fonti.py`; `docs/importers/source_list.rst` (EN + IT).
- **`em.ai` and the permission `models`; `em.API_VERSION` 1.3.0** (MICRO-AI3 and MICRO-PT101,
  22 December 2026; E.D. 23:05 «Concordo su tutto»). `em.ai` is the models half of `em`,
  DECLARED here (`host.AI`) and given by the host (EMStudio through its bridge): `sources()`,
  `models(role)`, `ask(text, role, model, system, context, job, json_schema)`, `job`, `usage`,
  `deposit`; no network call in s3Dgraphy. Being a new public name, it moves **`em.API_VERSION`
  to 1.3.0** (a plugin that needs it declares `em_api_min = "1.3"`). The closed set of
  `[code.permissions]` gains **`models`** — «may send text to the language models»
  (`profiles.package.PERMISSIONS`, with `PERMISSION_WORDS`: what each permission lets a plugin
  do, EN + IT, for a host's trust window). `em.ai.ask`, `job` and `deposit` called on behalf of
  a plugin that did not declare it raise `EmError` (`code = "no_models_permission"`, EN + IT);
  `sources()` and `models()` stay free, and the person's own code (a console, a script) runs on
  no plugin's behalf. `em.plugins.declares(plugin, permission)`. The rules a host keeps, in
  `host.AI`: the «yes» to a third party's service is the PERSON's, asked in the host's window,
  never an argument of `ask` nor anything code can call; what a model writes into a room stays a
  proposal (`volatile`) until a person accepts it. A trust given before asks again when a
  plugin adds `models` (the permissions are among `TRUST_KEYS`). No datamodel change. Tests
  `tests/test_em_ai_models_permission.py`.
- **The arrow of `changed_from`, the series in two more edges, the 3D model of VSF, RSF and serVSF**
  (MICRO-PT98, 22 December 2026; E.D. 17:48 «Per 2 3 e 4 concordo con le tue proposte»). Connections
  **1.6.80**, translations **1.39**. (1) `changed_from` runs from the NEW position to the ORIGINAL
  one, everywhere, read as its name: «RSF 120b changed from USV/s 120» — the sense of `is_after`,
  of `crm:P123i_resulted_from` and of the chain between works. Every reader and writer of the
  library already did so (`member_start`, `epoch_instances`, `functional_units.transformations`,
  `functional_relations`, `landscape`, `landscape_matrix_csv`, the RDF projection and the
  ContinuityNode's `also_when`); the description and the scope note of 22 Nov said the opposite and
  are corrected in the datamodel, in the nine languages of the translations and in `docs/`.
  **`functional_units.changed_from_reversed`** (also `api.`) finds an arc drawn the other way — the
  node written as the new one is born (`has_first_epoch`, effective interval) earlier than the
  original — and PROPOSES to turn it; silent when the epochs do not decide (an end undated, the same
  start). **`turn_changed_from`** turns one arc (same id, type, attributes) when the user asks:
  never a conversion at load or import. (2) `is_part_of` admits serSU, serUSD, serUSVs and serUSVn
  as source and target beside serVSF; `is_observed_in` admits serSU and serUSD (a virtual series is
  not observed); `sampled_from` and `identified_with` stay as they are, their notes say why. A
  SERIES as container takes no terminus post quem from what is part of it
  (`builtin_rules._contained_in`): a column added by a restoration does not make the series later;
  as a member, a series dates its container as any member. (3) `has_representation_model_sf` admits
  VSF, RSF and serVSF as source (`hat_as_rmsf` attaches to them). No new edge, no new field in
  `data`. The nine shipped mappings re-stamped. Tests `tests/test_pt98_verso_e_serie.py`.
- **The series enter the works** (MICRO-PT97, 22 December 2026; E.D. «concordo»). Connections
  **1.6.79**: `is_in_functional_unit` admits as members the series of US, of USD, of USV/s and of
  USV/n (`SeriesOfStratigraphicUnit`, `SeriesOfDocumentaryStratigraphicUnit`,
  `SeriesOfStructuralVirtualStratigraphicUnit`, `SeriesOfNonStructuralVirtualStratigraphicUnit`)
  beside serVSF — the Great Temple holds its columns, beams and plinths (USV145, USV148, USV131,
  serUSVn); until now the arc was read as `generic_connection` with a warning, an oversight of the
  type-by-type list like RSF in `is_part_of` (25 Sep 2026). A series counts as the other units:
  members, `work_evidence` (the degree of its type: serSU stratigraphic, serUSD documentary,
  serUSVs/serUSVn reconstructive), `proposed_life`, `presence`, the Functional Matrix. **The
  em.json reader judges again a `generic_connection` that remembers the asked type**
  (`attributes.requested_edge_type`, `emjson_importer._asked_type_if_it_holds`): when the asked type
  holds in the datamodel that reads it, the edge comes back with its type and the attribute goes,
  as `promote()` does. No new edge, no new field in `data`. The nine shipped mappings re-stamped.
  Tests `tests/test_pt97_serie_nei_work.py`.
- **A profile says whose it is: `scope`** (MICRO-PT89, 20 December 2026; E.D. «fai tutto» on
  the proposals of the PT88 report). The schema of the profile manifest 0.2
  (`profiles/schema/profile.v0.2.schema.json`) gains the optional key `scope`: `community` (the
  dialect of a scientific community — qualia, their vocabularies, extractor and document types:
  geophysics, spot heights) or `project` (the package of one project or partner, mapping its
  records into EM: STARC). `profiles.profile_scope(manifest)` reads it; absent, it is computed by
  the rule of PT88 (`COMMUNITY_KEYS`: community when the profile declares qualia,
  qualia_vocabularies, extractor_types or document_types) and `validate_profile` says so with
  the warning `scope_missing` (EN + IT; 0.2 manifests only, a 0.1 profile is read by the rule
  silently). `Profile.scope`, `scope_declared`, `SCOPES`. Tests `tests/test_pt89_profile_scope.py`.
- **The closures of PT83 and PT84** (MICRO-PT85, 19 December 2026; E.D. «mi torna, procedi»
  on the questions of the two reports). **Mapping grammar 1.8, more than one arrival for a
  column of a table**: `also: [{...}]` on a column, each item an arrival of the same value
  (never the column's identity nor a source of its own); `authoring.expand_also` reads it as
  `name#2`, `name#3`… with `source_column`, the contract and the validation check every
  arrival, the importers (csv, xlsx, sqlite/pyArchInit, fmpxml, xml) apply all of them
  (`BaseImporter._fill_also`), the desk draws one connector per arrival (path
  `…/also/<i>`), the notes of an arrival are entries. The nine shipped mappings re-stamped 1.8.
  **Transformations**: the existing keys only, said in `docs/importers/mapping_schema.rst`.
  **The band «Relazioni»**: every row carries `matrix`, the arc of the Matrix its edge gives
  (`desk.matrix_arc`, read from the connections datamodel's `implies`: overlies → is_after
  «after», is_overlain_by «before», equals → has_same_time, none). **P103 and P62 on the
  functional units** (qualia 1.6.34): `primary_function` / `secondary_functions` declare
  `term_unit_predicate` `crm:P103_was_intended_for`, `iconographic_subject` `crm:P62_depicts`;
  the exporter writes a term's predicate to the unit only where the unit's RDF class falls
  within the predicate's domain (CIDOC registry): on a FunctionalUnitNodeGroup (E24), not on
  a US (an E18 that is not an E71). No production node for the technique. Tests
  `tests/test_pt85_chiusure_pt83_pt84.py`.
- **The terms of the other qualia in RDF, and the proposal that carries a sign** (MICRO-PT84,
  19 December 2026; E.D. «procedi» on the questions of the PT82 report). **The term of a
  controlled field** (qualia 1.6.33, `metadata.term_rule`): a PropertyNode of a
  controlled_vocabulary quale whose `data.concept` names a term leaves as `<property>
  crm:P2_has_type <term>` (`<term> a crm:E55_Type`), read back as `data.concept`; the qualia
  tied to their unit by another predicate (`legal_status` and `access_conditions` P104,
  `conservation_status` P44) keep that triple and carry the term on the property, never on
  the unit; `material_type` declares `term_unit_predicate` `crm:P45_consists_of` and
  `term_class` `crm:E57_Material`: `<unit> P45 <term>`. The other controlled fields (function,
  technique, colour, style, subject…) have no unit predicate yet (left to E.D.). The RDF reader
  absorbs a quale's `unit_predicate` towards its own property (P44 of conservation_status was
  «matches no edge type» since 1.6.29). **The proposed nature carries a sign**: the
  `layer_nature` that the genre of the sheet proposes has `has_data_provenance` an extractor
  «proposed from the genre of the sheet», `extracted_from` the unit itself, no author;
  `layer_nature.proposal_of` reads it from that shape, `settle_proposal` takes it away when a
  person changes or confirms the nature (EMStudio's Inspector). No field in `data`. The
  pyArchInit sync proposes nothing (said in `GraphProjector` and `PyArchInitImporter.parse`;
  the AI03 baseline unchanged). Tests `tests/test_pt84_termini_p2_proposta_segnata.py`.
- **The nature of the layer, its closures** (MICRO-PT82, 19 December 2026; E.D. «concordo»
  on the questions of the PT81 report). **A seventh term, `support`** (qualia 1.6.32): the
  body that carries a painting or a coating and is not a layer of it — the panel, the canvas,
  the bearing wall of a painting; scope note and term description EN (IT in the SKOS module),
  translations 1.37 (`qualia.layer_nature.value_support`, eight languages, IT and EN first).
  **The SKOS module** `em-layer-nature` 0.1.0 of the vocabularies repository, the same seven
  IRIs (`vocabulary.module`, `vocabulary.version` 0.1.0). **The term as the object of P2**: for
  the qualia whose `unit_predicate` is `crm:P2_has_type` (`type`, `layer_nature`) and whose
  PropertyNode carries `data.concept`, the RDF exporter writes `<unit> crm:P2_has_type <term>`
  (an E55) and `<property> crm:P2_has_type <term>`, as the mapping note of 1.6.29 promised; the
  PropertyNode is the object of P2 only without a term. The RDF reader gives `data.concept`
  back from the property's P2, never takes such a term for a definition's concept, and absorbs
  the term-less `<unit> P2 <property>` (no more «matches no edge type»). **The genre of the
  sheet proposes the nature**: `layer_nature.proposed_from` (stratigraphic_kind coating →
  coating, masonry → construction), read by the new `s3dgraphy.layer_nature`
  (`propose_from_kind`): at import (the mapper's `apply_mapping`, reported as
  `layer_nature_proposed`, pyArchInit included; `UnifiedXLSXImporter.parse` — not the sync, which mirrors pyArchInit at every projection) a USR / USS
  gets a `layer_nature` property «coating», a USM «construction» — value the key,
  `data.concept` the term — only where the source says no nature; editable, never imposed.
  No field in `data`. Tests `tests/test_pt82_natura_chiusure.py`.
- **The closures of PT79 and PT80: the nature of the layer, the signs approved, the slug of
  the site** (MICRO-PT81, 19 December 2026; E.D. confirms the proposals of the two reports).
  **The nature of the layer, a general EM quale** (qualia 1.6.31): `layer_nature`
  (physical_material › material), a closed list of EM terms — `natural_deposit`,
  `anthropic_deposit`, `construction`, `coating`, `pictorial`, `protective` — each with its
  name, its concept in `https://w3id.org/extendedmatrix/vocab/layer-nature/` and a
  description, from the literature (Harris, Carandini, Brogiolo/Parenti, Cennini, Stoner and
  Rushfield); RDF as the quale `type` (E55, `P2_has_type` from the unit). No field in `data`.
  Translations 1.36: the label and, new, the TERMS of a quale's list (`qualia.<id>.value_<key>`,
  seeded from `terms.<key>.name`; `datamodel_i18n.qualia_value_label`), eight languages, IT and
  EN first. **The rule reads it** (visual rules 1.6.74): `US:pictorial.when_property` names
  `layer_nature` and the term `pictorial` (a value equal to the key, or a `data.concept` equal
  to the term's IRI); the eight STARC terms of 1.6.73 are gone from the core (they stay in the
  starc mapping of em-profiles, which writes `layer_nature` on the pictorial layers of
  Derynia). `s3dgraphy.pictorial` matches concept or value. **Approved**: the redrawn UL
  (`src/2D/bozze/UL.svg` → `src/2D/UL.svg`, the hammer in the corner), `US:pictorial`
  (`src/2D/US_pictorial.svg`), the signs `src/2D/marks/hammer.svg`, `brush.svg`; no entry of
  `corner_marks` is a draft; `corner_marks.placement.min_height_px` 16: below a frame 16 px
  high the sign is not drawn. Proof sheet reprinted, `docs/glyphs/pt81-signs.{svg,pdf}` (a
  12 px column without the sign). **The ids of the pyArchInit graphs**:
  `hdto.site_graph_id(site)`, a stable slug of the site (combining marks dropped, casefolded,
  runs of non-letters/digits as `_`; letters of any script kept), the graph's id in the mapper
  (one graph per site) AND in the sync (`GraphProjector.populate_graph`; a saggio's graph
  `<site slug>|<saggio slug>`); the site stays the graph's `name`. `graphml_writer` reads the
  site of a graph from its site place or its name (`_site_name_of`), never from the id. Two
  sites with one slug: the second gets `_2`, said in a warning. On the pyArchInit demo: 10
  graphs, the same ids in mapper, sync and RDF, the triples unchanged through em.json and RDF.
  Tests `tests/test_pt81_chiusure.py`; PT79's tests follow.
- **One graph per site, the condition state as an E3, the sign in the corner of the unit**
  (MICRO-PT79, 19 December 2026). **pyArchInit from the mapper, one graph per site**:
  `apply_mapping` on a SQLite source without a host graph reads the distinct `sito` values
  (`_pyarchinit_sites`); with more than one it applies the mapping once per site
  (`_site`: importer filtered by `sito`, graph id = the site, relations looked for among that
  site's rows only, as `GraphProjector.populate_graph` and the sync do) and answers a
  `container` (one graph per site, the first active), `graph` (the first), `graph_name`, and
  `sites` (rows, nodes, edges, relations by type per site); counts and warnings summed and
  prefixed with the site. No merge by name across sites. On the pyArchInit demo: 10 graphs,
  940 relations, the (unit, relation, unit) triples and edges per type of every site equal to
  the sync's. Rows read fall back on `relations.rows_read`. **Graph ids in IRIs**:
  `rdf_exporter.iri_segment` percent-encodes the characters an IRI forbids (a site called
  «Scavo archeologico» was refused by rdflib); the reader decodes them (`unquote`).
  **The condition state in RDF** (qualia 1.6.30): the quale `conservation_state` declares
  `condition_state.rdf` (P44 from the unit, P2 to the term, E55); `_emit_qualia_condition_states`
  writes unit `P44_has_condition` → the PropertyNode (already an `E3_Condition_State`) and the
  E3 `P2_has_type` → the vocabulary term (a concept IRI; a plain word gets no P2); when the
  carrier is itself a CIDOC E3 entity (Derynia D7.1 Fig. 11) the type goes on the entity and no
  P44 from it. The EM graph does not change; the reader brings the term back into
  `data.concept`. **The sign in the corner** (visual rules 1.6.73, all DRAFTS): new block
  `2d_render_glyph_types.corner_marks` (top-right corner, size 0.42 of the height, inset 0.1;
  `mark:hammer` for the UL, `mark:brush` for the pictorial US), the variant `US:pictorial`
  (`computed: s3dgraphy.pictorial.is_pictorial`): a US is pictorial when a property of quale
  `type`, `definition` or `construction_technique` carries a concept the rule lists (eight
  STARC terms, a provisional pointer pending E.D.'s choice of an EM term); no field in `data`.
  New module `s3dgraphy.pictorial` (`is_pictorial`, `pictorial_units`, `pictorial_terms`,
  `corner_mark_of`); `glyphs_from_svg` writes the `mark:*` entries. Drafts in `src/2D/bozze/`
  (UL redrawn with the hammer in the corner, US_pictorial, hammer, brush; study drafts of the DLN
  family and of an EMN series, not in the rules) and proof sheets
  `docs/glyphs/pt79-signs-drafts.*`, `docs/glyphs/pt79-dln-emn-drafts.*`
  (`docs/_tools/draft_glyph_sheet.py`). Tests `tests/test_pt79_siti_e3.py`.
- **The closures: author and actor at import, the name of a new graph, the device's qualia**
  (MICRO-PT78, 19 December 2026; E.D.: «concordo con tutte le proposte» of PT72, PT73, PT76).
  **One person, one node at import**: `person_identity.merge_on_import(graph, new_node_ids)` —
  rule (a) with an identical ORCID only, for the nodes the import made only: an author born in
  the import (the mapper makes an E21 column an AuthorNode; its iD an E42 by P48, or
  `data.orcid`) with the ORCID of an author already in the graph becomes that author (two born
  together become the first); a person entity (E21/E39) born in the import with the ORCID of an
  author becomes that author. An ORCID naming two authors already there is said, not merged.
  Hooked into `mappings.authoring.apply_mapping` (answer gains `persons_merged`,
  `persons_merged_text`: «'X' merged with the author 'Y' by ORCID …»),
  `PyArchInitImporter.parse` (`persons_merged`, one line in its warnings) and
  `container.merge_into_container` (`MergeReport.persons_merged`, per graph).
  `identify_by_persistent_id` takes `entity_ids` and `schemes`. Opening an em.json does NOT
  merge (a document opened is not rewritten). The confirmation «same person» stays the
  editorial stamp plus the room's register (documented, no new term).
  **The name of a new graph**: `apply_mapping` without a graph names the graph it makes after its
  source (`source_graph_name`): pyArchInit the site (several: the first three, then «+N»), a
  record source (a package, an XML) the name of the first record made, otherwise the table, the
  sheet, the file name; answer `graph_name`. The id stays `mapping_preview`.
  **Connections 1.6.78**: `generic_connection.attributes.requested_edge_type` declared (written
  since PT73); `has_property` admits `DTCDeviceNode` as its source (the instrument's
  `alternative_label`, the key of its record). Mappings re-stamped (connections 1.6.78, dev203).
  **Two promotions, two EM types**: `crdt.PROMOTED_FROM` (an op-level marker of a promotion,
  never in the node's data) and `crdt.type_conflicts(ops)` — the nodes two hands promoted to
  two different EM types, a conflict to resolve by hand (resolved by a later unmarked
  `add_node`); the PT73 xfail `test_3e` is now the test of the signal. The merge is unchanged.
  Tests: `tests/test_pt78_chiusure.py`, `tests/test_pt73_promozione_robusta.py::test_3e_*`.
- **The rapporti from the mapper; HDT-O at its repository HEAD; DLN in the registry; an HC3
  produced is an E22; P43 only for measures; the HDT-O family glyphs approved** (MICRO-PT77,
  19 December 2026; E.D.: «concordo con tutte le proposte e con i glifi»).
  **Rapporti**: `mappings.authoring.apply_mapping` runs the subsystem an `is_relation` column is
  `handled_by` after the rows — for pyArchInit's `rapporti` (`handled_by: s3dgraphy.rapporti`),
  `sync.graph_projector.rapporti_into(graph, db, row_index)`, the sync's own pass (2b of
  `_enrich_into`, now `GraphProjector._rapporti_of_row`): same parser, same canonical reading (one
  edge per relation), same stable ids `rap_<src>_<dst>_<type>`, same target choice, the targets
  looked for among the rows of the same site. The answer gains `relations: {handled_by,
  edges_added, by_type, rows_read}`. mini_volterra: 5 edges (overlies 3, equals 1, fills 1); the
  pyArchInit demo: 451 (overlies 233, cuts 85, abuts 52, fills 45, is_after 24,
  generic_connection 12), the same (name, type, name) as the sync of its ten sites.
  **HDT-O namespace**: the registry reads `HDT_v1.1.rdf` at the repository HEAD 9f30508
  (18 Dec 2026, sha256 c0fd3970…), namespace `http://ontology.culturalheritagecloud.eu/hdto/`;
  `rdf_exporter.HDTO`, `em.ttl` 1.6.44 and `hdto_extension.ttl` v0.9 write it. FORTH's
  `http://isl.ics.forth.gr/ontology/echoes/` is a READ alias (`aliases` in the registry header,
  `rdf_exporter.HDTO_LEGACY`, `rdf_importer.NAMESPACE_ALIASES`): an old file opens and is written
  back with the new namespace; `cidoc_registry.resolve` accepts an old IRI.
  **DLN**: the Narrative Ontology of dlnarratives.eu 2.0 (ISTI-CNR; `narrative-ontology.owl`,
  sha256 e2ad96af…, version and date read off the ontology's page because the OWL has no
  `owl:versionInfo`) is a family of the registry, prefix `dln` (8 classes, 20 properties;
  `equivalent_namespaces` compacts its Erlangen-CRM superclasses as `crm:`; families.json 1.1
  draws a Narration, ⊑ FRBRoo F14, as a conceptual object). Only what a graph uses lands in its
  container. **Nodes 1.6.82**: `TangibleHeritageEntityNode.mapping.cidoc_by_relation` — an HC3
  that is the source of `crm:P108i_was_produced_by` (or the target of `crm:P108_has_produced`)
  is also a `crm:E22_Human-Made_Object`, written by the exporter and known to `relation_verdict`
  (`classes_of_type` of a class that is also an EM type adds its entry's classes);
  `mapping.admitted_properties` on HC3 is gone (the mechanism stays). DLN in
  `referenced_ontology_versions`, CRMem 1.6.44. **Connections 1.6.77**: `has_property.mapping.
  cidoc_when.target_qualia_class: [E54_Dimension]` — `crm:P43_has_dimension` only towards a
  quale whose class is E54 Dimension; the others leave with `em:hasQualia` and their own
  `unit_predicate` (P2 for `type`, P1 for `alternative_label`). On Fig. 11 the P43 triples go from
  10 to 3. **Visual rules 1.6.72**: the five HDT-O family plates leave `src/2D/bozze/` for
  `src/2D/hdto/` without the word BOZZA (no `draft`); the HDT-O sheet shows them (16 rows, reprinted),
  the drafts sheet is withdrawn. The CIDOC family glyphs of PT66 stay drafts.
  The guard reads the quale from `property_type`, then from the name when the type is a legacy
  one («string»), so a re-imported graph projects the same P43.
  **Mapping grammar 1.6** (for the stratigraphy of the Derynia icon, proposed to CyI in
  em-profiles' starc 0.4.0): `value_relations` may name an entity the mapping STATES (a
  `constant` of any record of the package: `record_mapping` carries them as `stated_entities`,
  `XMLImporter._stated_nodes` finds the node by name and class); `start` / `end` on a constant
  `EpochNode` (an epoch the author states with its dates is an EpochNode, not a catalogue period);
  `link: false` on a constant (made, linked only by the value relations). All shipped mappings
  re-stamped at schema 1.6.
  tests/test_pt77_rapporti_hdto_dln_p43.py.
- **The specific studies of a graph in `study_tree`** (MICRO-PT76, 19 December 2026; E.D. on
  question 2 of the PT74 report). `substudies.specific_studies(graph)` lists the StudyNodes a
  graph holds that are neither its own study (`hdto_role: study`) nor the main study held by
  reference, and that are a part of another study (target of `includes_study`) or say what they
  studied (`studied_specifically`, HP26; `study_about_heritage`, HP23) — e.g. the study of a block
  kept by «Riunisci» (PT74). Read from the edges, never from a role. `study_tree(container)` (and
  `api.study_tree`) gains `specific: [{id, name, part_of, objects}]` on every graph row. No
  datamodel change; tests/test_pt76_studi_specifici.py.
- **All of HDT-O, as all of CIDOC, with its glyphs; Derynia as ECHOES D7.1 Fig. 11** (MICRO-PT75,
  19 December 2026; E.D.: «tutte le classi e proprietà HDT-O devono stare dentro s3Dgraphy, come
  avviene per tutto il CIDOC, con i suoi glifi»). **Registry**: HDT-O **1.1** (official RDFS
  `rdfs/HDT_v1.1.rdf` of ECHOES-ECCCH/HDTO-Heritage-Digital-Twin-Ontology, packaged as
  `JSON_config/ontologies/HDT_v1.1.rdf` with its sha256, namespace `isl.ics.forth.gr/ontology/echoes/`;
  the upstream move to `ontology.culturalheritagecloud.eu/hdto/` is recorded as `pending`) is a
  family of the registry: `cidoc_registry/hdto.generated.json`, 20 classes and 73 properties with
  superclasses, domains, ranges, inverses and scope notes (properties now carry `scope_note` in
  every family); `cidoc_registry.PREFIXES` gains `hdto` (alias `hdt-o`), `OTHER_ONTOLOGIES` loses it.
  **`hdto_extension.ttl` v0.8** is generated from the registry (`python -m
  s3dgraphy.tools.hdto_extension`, `--check`): the official hierarchy and comments plus the
  s3Dgraphy editorial notes (HC3 ⊂ HC1 and E18, HC4 ⊂ HC1 and E89, HC5 ⊂ D9, HC17 ⊂ I5 and S27,
  HC16 without E73, HP3 not transitive). **Nodes 1.6.81**: `TangibleHeritageEntityNode` (HC3) and
  `IntangibleHeritageEntityNode` (HC4), subclasses of `HeritageEntityNode` whose `node_type` is the
  compact class (no new `data` field); `mapping.admitted_properties` admits `crm:P108i` on HC3 (the
  registry says E24); `ResourceFileNode.media_role` gives a frontispiece / detail / drawing /
  orthophoto file the class E36 Visual Item (`cidoc_by_value`). **Connections 1.6.76**:
  `has_property` from an HC3. **Visual rules 1.6.71**: `cidoc_glyphs.hdto_classes` (the HDT-O
  classes that have an EM glyph keep it) and `hdto_families` (square-plate drafts
  `src/2D/bozze/hdto_*.svg` for the other classes); `cidoc_entities.glyph_key` answers for every
  HDT-O class; sheet `docs/glyphs/hdto-glyphs-drafts.{svg,pdf}`. **Mapping grammar 1.5**: `constant`
  and `link_from` on linked entities; the importer absorbs a same-name, same-class twin into the
  record found by key. **RDF**: a dimension quale also projects as E54 with P2 (E55), P90
  (xsd:double) and P91 (E58 unit). `docs/hdto-coverage.md` rewritten. Tests
  `tests/test_pt75_hdto_intera.py`; the Fig. 11 fixture is in em-profiles (package starc).
- **«Riunisci» keeps the study of the graph that goes** (MICRO-PT74, 19 December 2026; E.D.
  agreed to the proposals of the PT56/PT57 reports). `graph_moves.merge_graphs` (api
  `merge_graphs_into`): the StudyNode of a gathered sub-study survives in the receiving graph as a
  specific study, with what the datamodel already has — the same id without `hdto_role`, its tie
  `main ─includes_study→ sub` (crm:P9; a study tied to no main one is tied to the receiving
  graph's study), its HDT-O edges towards what it studied (`study_about_heritage` with its HC1,
  `studied_specifically`) and `studied_specifically` (HP26) towards every unit of the gathered
  graph. `MoveResult.kept_studies` names it; `dropped_frame` keeps the graph node and the geo
  position (and no longer lists what the receiving graph holds). `undo` puts everything back. No
  datamodel change. Tests `tests/test_pt74_sottostudio_riunito.py`.
- **The promotion made robust; the AI out of E39; one person, one node** (MICRO-PT73, 19 December
  2026; E.D. agreed to the proposals of the PT71 report). **Phase 1**: in the CRDT an EM type wins
  over a CIDOC class whatever the clocks (`crdt._merge_type`, twin of EMStudio `mergeType`; the
  promotion goes one way, a «demotion» is a removal and a re-creation; parity fixture
  `crdt-parity.json` extended); `Graph.add_edge` that keeps an EM edge towards (or from) a CIDOC
  entity as `generic_connection` remembers the type asked in the edge attribute
  `requested_edge_type`, and `cidoc_entities.promote` judges it again. PT71's five xfail cases
  pass. **Phase 2**: **nodes 1.6.80** — `AuthorAINode.mapping.cidoc` is `prov:SoftwareAgent` (was
  E39 Actor) and `em_extension.subclass_of` drops `crm:E39_Actor`; **em.ttl 1.6.43** — `em:Author`
  ⊂ `prov:Agent` only. `cidoc_entities.classes_of_type` no longer climbs past a class that
  declares a mapping outside the registry (the AI does not fall back on E21 Person). The registry
  answers «CIDOC direct» for E39; the mapper offers the AI author for `prov:SoftwareAgent`
  (`NOT_A_DEFAULT` no longer lists it). New `s3dgraphy.person_identity` (api `persons_identify`,
  `persons_candidates`, `persons_confirm`): an E21/E39 entity with the same persistent iD (ORCID,
  VIAF, ISNI, Wikidata, on an E42 reached by P48/P1, or an author's `data.orcid`) as one human
  author becomes that author; the name only is a proposal; a confirmation merges with who and when
  (the author's editorial stamp). Sample files: only the AI author's type line changes.
  tests/test_pt73_promozione_robusta.py, tests/test_pt73_una_persona_un_nodo.py.
- **The Derynia icon: the object, its strata, its measures** (MICRO-PT72, 19 December 2026; E.D.
  accepted the proposals of the PT67 report). **Mapping grammar 1.4** (additions only, the shipped
  mappings re-stamped): `is_key` (the record's stable identifier, written as the quale
  `alternative_label`; records are looked up by key before name) and `key: {path, scope}` on a
  linked entity (`authoring.key_matches`: equal, or one ends the other at "/"); `link_reverse`
  (the edge from the entity to the record); `class_by_value` on the id column; `value_relations`
  (edges between records of one kind named by their values); `measures` (XML: name, value, unit →
  the dimension qualia, the unit in the PropertyNode's `data.unit`) and `unit` / `unit_column` on
  a property column. Records of a package are matched by class as well as by name. **Connections
  1.6.75**: `identified_with` admits a SpecialFindUnit / ReusedSpecialFind as target (the HC1
  identifies the movable object that carries the physical relations); **em.ttl 1.6.42**
  (em:identifiedWith ranges over crm:E18_Physical_Thing). **Qualia 1.6.29**: the quale `type`
  (crm:E55_Type by crm:P2_has_type, the concept in `data.concept`, no new field); inventory_number,
  legal_status, access_conditions, conservation_status name their CLASS in `cidoc_crm` and their
  property in `unit_predicate` (P48 was read as a class). **Nodes 1.6.79** (the PropertyNode
  `unit` note). `annotations.class_capability` knows a class an EM type implements outside the
  CIDOC registry (HC1: glyph `own`); a property term is read as a property.
  `authorities.packages.search` keeps a package vocabulary with no `serves` under any quale and
  says where each candidate comes from (`origin` package | authority, `package`), passed on by
  `mapping_term_candidates`. tests/test_pt72_oggetto_strati_misure.py.
- **Sub-studies, parallel graphs, movable things** (MICRO-PT56, 18 December 2026; design table
  of E.D., 13 December 2026: the Basilica Iulia and its blocks, the faces of Bursich's statues, a
  detached trench). **Connections 1.6.74**: `includes_study` admits a `StudyNode` as source —
  the em.json is the MAIN study (its StudyNode once in the shelf), a graph may carry a SUB-STUDY
  that is part of it (crm:P9_consists_of, main → sub; HDT-O has no HC9 → HC9 property), written in
  the sub-study's graph, which holds the main study by reference (same id, no `hdto_role`).
  `s3dgraphy.substudies`: `main_study`, `set_main_study`, `declare_substudy`, `study_tree`; a
  member graph's kind in its own section, `graphs.<id>.data.em_kind` (`graph_kind`,
  `set_graph_kind`); `element_of` (from an SF / RSF of the monument, the graph and the chain of its
  element, through a link `equals`), `element_instances`, `tie_instance`; `place_instance` /
  `instance_placement` (the instance's proxy — its geometry property, whose shape reaches the
  block's model resource by the same id and carries the placement as `data.transform`);
  `promote_epochs`, `use_shared_epochs`, `shared_epochs`, `epoch_scope` (epochs to the shelf with
  the same id; the others stay local, the horizons stay the bridge); references to an element of
  ANOTHER em.json in `graphs.<id>.data.external_links` (`add_external_link`,
  `refresh_external_copy`, `resolve_external`: read from the file, else from its read-only copy,
  else said missing). `s3dgraphy.graph_moves`: `move_to_graph`, `extract_to_parallel_graph`,
  `merge_graphs` (the gesture; `container.merge_graphs` stays the read-only view) — ids stay,
  what hangs on the selection only goes with it (edges walked forward), what both parts reach is
  shared and put in the shelf with the same id, cut edges become links and links whose ends meet
  become edges again, links towards a moved node are re-addressed; `undo`, and the CRDT
  operations forth and back (`MoveResult.ops` / `inverse_ops`, the section `links` as a whole
  list). `study.normalise_kind` reads `collection` and `hdt`; the catalogue card carries
  `main_study` and, per graph, `role` / `kind` / `part_of`. em.json SPEC 1.2 ED §2.1 / §2.7 and
  the 1.1 schema's descriptions (additive). API: `main_study`, `set_main_study`,
  `declare_substudy`, `study_tree`, `graph_kind`, `set_graph_kind`, `element_of`,
  `tie_instance`, `place_instance`, `promote_epochs`, `add_external_link`, `move_to_graph`,
  `extract_to_parallel_graph`, `merge_graphs_into`, `undo_graph_move`. Shipped mappings
  re-stamped, version pins moved. `tests/test_pt56_sottostudi_grafi_paralleli.py`.
- **What a partner's XML package needed of the grammar** (MICRO-PT67, 18 December 2026; the
  «starc» package of em-profiles, The Cyprus Institute's STARC and Derynia records).
  **Mapping grammar 1.3** (additions only, every shipped mapping re-stamped): a linked entity's
  `repeated: true` reads EVERY repeated sibling of an XML element (`<Materials>` ×3), not only
  the first (`authoring.REPEAT_JOIN`, `_xml_all_values`; `validate_mapping` refuses it off a
  linked entity, warns off XML). The registry offers the mappings an INSTALLED package declares
  of any kind (`profile_mapping_dirs(kind)`; before, only `spot_heights`). Fixed: an ID column
  mapped to E25 (→ UL) was born a plain US; a record of a class that requires more than its name
  (LocationNodeGroup: `kind`) was skipped whole; the seam (`contract.connector.validate_delta`)
  refused every CIDOC entity (`crm:E39_Actor`, PT65) as an unknown node type, so an import inside
  `em.write` (a plugin, EMStudio) failed. `tests/test_pt67_ripetuti_e_cucitura.py` (6).

- **The CIDOC entities drawn, and a source value onto a vocabulary term** (MICRO-PT66, 18
  December 2026). **Visual rules 1.6.70**: `2d_render_glyph_types.cidoc_glyphs` gives a DRAFT
  glyph (`src/2D/bozze/cidoc_*.svg`, a hexagonal plate with a grey pictogram) to every one of
  the 19 families of `cidoc_registry/families.json` and to three classes the family glyph would
  misread (`crm:E57_Material`, `crm:E30_Right`, `crm:E74_Group`); `2d_glyphs` keys
  `cidoc:<family>` and `cidoc:<class>`, all `draft: true` until E.D. approves them;
  `glyphs_from_svg.cidoc_glyphs`, `cidoc_entities.glyph_key` (own class → family →
  `cidoc:entity`), `api.cidoc_glyph_key`. **Connections 1.6.73**: `has_property` admits a
  `CidocEntityNode` as source (a linked entity's term travels on a PropertyNode of its quale).
  **Mapping grammar 1.2** (additions only, every shipped mapping re-stamped): a column's
  `value_terms` maps a SOURCE value onto a SKOS term of an installed vocabulary (`vocabulary`,
  `version`, `quale` for a linked entity, `terms` keyed by the source value); the importer
  writes it in the PropertyNode's `data.concept` (the field the datamodel already declares,
  `s3dgraphy.terms`), matching exactly and then with case, accents and spaces folded.
  `s3dgraphy.mappings.value_terms` (`term_for`, `check`, `vocabularies_used`,
  `unmapped_values`, `candidates`), checked by `authoring.validate_mapping` and
  `mappings.contract`; `api.mapping_open` returns the vocabularies, `mapping_term_candidates`,
  `mapping_vocabularies`; the mapper's capabilities (`annotations.class_capability`) call a class with a
  CIDOC glyph of its own «own». `docs/glyphs/hdto-glyphs.{svg,pdf}` reprinted (footer), docs-api and
  the generated report refreshed. `tests/test_pt66_glifi_cidoc_e_vocabolari.py` (16).
- **The pyArchInit mapping made operative, its doubts in the file** (MICRO-PT68, E.D. 18
  December 2026). **Mapping grammar 1.1** (additions only; `SCHEMA_VERSION` "1" → "1.1",
  every shipped mapping re-stamped; a stamp of the same MAJOR warns «additions only», no longer
  «SHAPE»): `notes` on the file and on any entry (text, status certain · uncertain ·
  to_validate · missing, author, ORCID, date, transient / closed, about, request glyph · class ·
  property) and `excluded_columns` (the columns said not to travel, each with its note).
  `s3dgraphy.mappings.annotations` (`check_notes`, `open_items`, `capabilities`, `entries`),
  checked by `mappings.contract`; `api.mapping_open`, `mapping_open_items`,
  `mapping_capabilities`, `mapping_note_statuses`. **pyarchinit_us_mapping 1.6.9**: every
  column of us_table is mapped or excluded with a note (38 mapped + 7 read on the side + 86
  excluded = 131); consistenza → `texture`, affidabilita → `certainty_level`, formazione →
  `origin_type` (the ICCD 2021 readings), `act_date_column` (data_rilevazione /
  data_rielaborazione → the act's `act_start`), campioni → `SampleNode` `sampled_from`,
  rapporti named (`is_relation`, handled by `s3dgraphy.rapporti`); inclusi / attivita /
  struttura (not qualia) excluded. **The way back** (`unit_row.RowReader`, `MAPPED_COLUMNS`)
  writes every PropertyNode column of the mapping (by id or by quale), the dates of the acts
  and the samples: on the demo an INSERT kept 3 of 31 mapped columns, now all but the 4
  paradata rows. The importer gives a PropertyNode its quale as `property_type` (so the
  CIDOC class resolves: «Conservation State» found none), reads a 0 as a value, and warns once
  for the excluded columns that hold values. `tests/sync/test_pt68_mapping_operativo.py`.
- **All of CIDOC callable from s3Dgraphy** (MICRO-PT65, E.D. 18 December 2026, 16:50:
  «registry-complete, node-lean»). An entity with no EM type is a `CidocEntityNode`
  (`s3dgraphy.nodes`, registration key `cidoc_entity`): one Python class, the instance's
  `node_type` is the compact CURIE of its class (`crm:E74_Group`, `crmarchaeo:A1_Excavation_Process_Unit`),
  nothing in `data`; one node per identity (name + class). `s3dgraphy.cidoc_entities`:
  `ensure_entity`, `find_entity`, `relate` (an edge whose `edge_type` is a registry property,
  judged on the effective domain and range), `relation_verdict`, `promote` (to an EM type,
  same id, name and edges), `catalogue_period_sources`, `validate_period`, `entities`,
  `relations`, `used_classes`. The registry declares a FAMILY per class
  (`cidoc_registry/families.json`, 19 families, nearest ancestor wins) for the family glyph
  (the glyphs are PT66); `cidoc_registry.family_of`, `classes_of_family`, `domain_of`,
  `range_of`, `is_a`. RDF: the entity is typed with its registry IRI plus `em:CidocEntity`
  and comes back as itself; the CIDOC relations are direct triples. GraphML: side channel
  `d_s3d_cidoc`. em.json, GraphML and RDF round-trip. Importer: a `_direct` id column and a
  linked entity with no EM type create a `CidocEntityNode`; a linked-entity edge with no EM
  edge falls back on the CIDOC property when domain and range admit it; a property column
  whose `property_name` is a declared quale gets that quale as `property_type`.
  `authoring.validate_mapping` speaks of CIDOC entities; an unknown class is a warning.
  **Catalogue periods**: a linked column that would make an EpochNode is a `crm:E4_Period`
  entity outside the swimlanes until `validate_period` gives it start and end.
- **Decisions of 13 December applied**: the origin of a work (`origin` natural → E26,
  anthropic → the default); E27 → scale territory; `crm:E73_Information_Object` written one
  way; E74 → CommunityNode no longer a default; the dead IRIs corrected
  (`crmgeo:SP10_DeclarativeTime-Span`, `crmsci:S4_Single_Observation`). Nodes 1.6.78,
  qualia 1.6.28, em.ttl 1.6.41 (`em:CidocEntity`, `em:WorkOriginNatural`,
  `em:WorkOriginAnthropic`); mappings re-stamped, docs-api and the generated report refreshed;
  `tests/test_pt65_tutto_cidoc.py`.
- **The CIDOC-family registry, complete, and the mapping file as a contract** (SESSIONE
  registro CIDOC, 18 December 2026; E.D., «registry-complete, node-lean», 10 July and 15
  December 2026). The official RDFS travel in the package, versioned, under
  `JSON_config/ontologies/` (CIDOC-CRM 7.1.3 + PC + Supplement, CRMarchaeo 2.1.1, CRMsci 3.2,
  CRMdig 5.0, CRMinf 1.2.1, CRMgeo 2.0.1 — the version read off `owl:versionInfo`, URL, date
  and SHA-256 in each header). `python -m s3dgraphy.tools.cidoc_registry [--check]` generates
  `JSON_config/cidoc_registry/<ontology>.generated.json` (DO NOT hand-edit): 168 classes and
  595 properties, each class with IRI, code, label, superclasses and scope note, each property
  with domain, range, inverse and superproperties. `s3dgraphy.cidoc_registry` reads it:
  `lookup`, `resolve`, `superclasses`, `subclasses`, `properties_between`, `em_types_for`
  (the retro-map, subclasses included; a class without EM type answers «CIDOC direct»),
  `coverage`, `audit_datamodel`. `s3dgraphy.mappings.contract` checks the TARGETS of a mapping
  (node types, qualia, edges, CIDOC classes and properties) with errors that name column and
  target; `python -m s3dgraphy.mappings.contract --package`. Opt-in key `cidoc_property` on a
  column (read by the validator, not yet by the importer); no shipped mapping changed. The IRI
  check of `.claude/wip/verify_cidoc_iris.py` is now in the suite. Measured, not corrected: two
  dead datamodel IRIs (`crmgeo:SP10_Declarative_Time-Span`, `crmsci:S4_Observation`) and 19
  `property_name`s in 6 shipped mappings that are not qualia. CRMba is not registered: no
  machine-readable 1.4.1 exists. No datamodel bump.
- **The glyph of the sample** (MICRO-DM4, E.D. 15 December 2026, 17:14; open decision 1 of
  DM1). The `SampleNode` is drawn in the grammar of the HDT-O layer: the square plate of
  `heritage_entity.svg` and `study.svg` with a grey test tube holding the sediment in two layers
  (`src/2D/hdto/sample.svg`). The control sample (`control_sample` true) has the same plate with
  a dashed outline (`src/2D/hdto/sample_control.svg`, the dashes drawn as segments, the frame of
  the HC10 proposal). Visual rules 1.6.69: `sample` in `2d_render_glyph_types.types`,
  `hdto_glyphs` and `aspect`; `2d_glyphs.sample` and `2d_glyphs.sample:control` from
  `glyphs_from_svg --write`; the variant `sample:control` is `computed` by
  `s3dgraphy.sampling.is_control` (the mark is a PropertyNode, not a field of data);
  `node_styles.SMP` with no 3D yet (a small cylinder at the point of the taking is open work:
  the repo has no generator of the proxies' `.glb`). Nodes 1.6.77: only the `SampleNode`
  symbol. Mappings re-stamped; the HDT-O sheet's footer and PDF follow the rules.
- **A sample taken from a find** (MICRO-DM2, E.D. 15 December 2026, 16:55; open decision 3 of
  DM1). `sampled_from` also admits a `SpecialFindUnit` (SF) and a `ReusedSpecialFind` (RSF) as
  its target — the residues in a vessel, the mortar on a reused element — beside the unit and
  the cut (connections 1.6.72). A virtual unit (USV, VSF and their series) is still refused: a
  sample comes only from real matter. `s3dgraphy.sampling.SAMPLE_SOURCES` and `add_sample`
  follow. The RDF projection is unchanged (an S2 with `O3_sampled_from` → the find); the
  `em:sampledFrom` comment says so (em.ttl stays 1.6.40, no new term). Nodes 1.6.76: only the
  `SampleNode` description, scope note and mapping text. Mappings re-stamped (nodes 1.6.76,
  connections 1.6.72).
- **The sample, the single find and the bag** (MICRO-DM1, E.D. 15 December 2026). The
  datamodel only, so the field tools `record_sample` and `record_find` can be built by the server.
  - **`SampleNode`** (`node_type` `sample`, CIDOC `crmsci:S13_Sample`, section `sample_nodes`;
    nodes 1.6.75). Its name is the sample's number. The taking stays in the node as
    PropertyNodes: date (`absolute_time_start`), who (`has_author`), position, elevation,
    orientation, weight/volume with unit, material, `planned_analysis` (repeatable, a term of
    the proposed vocabulary `em-sample-analysis`). A quantity «not measured» is no PropertyNode:
    the observations say it in words. The sampling group is an identifier (`sampling_group`)
    plus the mark `control_sample`. There is no group node. **Its glyph is left undecided**:
    no visual rule, and `symbol` says «to be defined» (an open decision of E.D.).
  - **`sampled_from`** (sample → US/USN, reverse `was_sampled_by`; connections 1.6.71). `cidoc`
    stays empty on purpose: CRMsci reaches the unit through the taking. The shortcut is
    `em:sampledFrom` (CRMem, em.ttl 1.6.40, `crmsci:` prefix added). `SampleNode` is also a
    source of `has_property`, `has_author` and `has_documentation`.
  - **RDF**: one `crmsci:S2_Sample_Taking` per sample (`<sample>/taking`) with `O5_removed` →
    sample, `O3_sampled_from` → each unit, `P14_carried_out_by` → each author, `P4_has_time-span`
    → `<taking>/time` (`P82_at_some_time_within` the date). The working graph stays lean. Read
    back, the importer keeps `em:sampledFrom` and ignores the minted S2.
  - **Qualia** (1.6.27): the `sampling` subcategory (`planned_analysis`, `sampling_group`,
    `control_sample`) and the `finds` subcategory (`finds_count` with
    `container`/`find_class`/`find_part` keys, `from_container`, `recovery_state`
    in_situ|lifted). `volume` also accepts `l` and `ml`. PropertyNode gains the node elements
    `container`, `find_class` and `find_part`.
  - **The bag is not a node** (ICCD TMA): one count per unit, container, class and part, as
    `finds_count` PropertyNodes on the unit. The merger keys them apart
    (`finds_count@container|class|part`). A piece taken out of a bag becomes an SF `is_part_of`
    the unit and declares `from_container` (a property, not an edge).
  - `s3dgraphy.sampling`: `add_sample`, `add_planned_analysis`, `samples`, `samples_from`,
    `sources_of`, `sampling_group_of`, `is_control`, `samples_in_group`, `link_to_group_of`,
    `set_recovery_state`, `set_from_container`, `from_container`, `add_count`, `bag`, `bags`,
    `find_out_of_bag`.
  - Translations 1.35 (`SampleNode`, `sampled_from` in 8 languages, the six qualia, the two
    subcategories). The shipped mappings are re-stamped (nodes 1.6.75, connections 1.6.71).
- **An author without an ORCID is an author; a lot's id is asked by name** (MICRO deposito tre
  punti, E.D. 14 December 2026, from pyArchInit's deposits on the CNR node).
  - `rights.declare_statements` (and so `enrich_asset_dtc`, `attribute_batch`): with `author`
    (the ORCID) omitted, `author_name` carries the author statement — written by name, without
    `data.orcid`, under the same tri-state (omitted leaves alone, a value declares or updates, `""`
    retracts) and the same signature (`attributed_by`/`attributed_at`). A name-only update drops
    an earlier ORCID rather than pin the new name on it. The reports carry `warnings:
    ["author without ORCID: kept by name"]` (`rights.AUTHOR_WITHOUT_ORCID`,
    `rights.author_warnings`). Until now such a name left no trace.
  - `rights_for_digest` reads `AuthorNode`'s `noorcid` sentinel (`rights.NO_ORCID`) as no
    identifier: every em.json reload puts it back on an author written without one.
  - `dtc.named_acquisition_id(graph, name)`: the id a lot name designates, the one rule
    `bucket_acquisition` uses — for a caller that must check a lot's kind before depositing
    (StratiGraph Server's `409`), without a copy of the formula.
- **The mapper: a package of records and the linked entity** (MICRO-PT55, 12 December 2026;
  E.D. approves the proposals of the report of PT53, §1.3, §2.2, §3d). Grammar of the mapping
  only, additions (`SCHEMA_VERSION` stays "1"); no datamodel change, no new field in a node's
  `data`.
  - **The fifth role of a field, the linked entity** (`is_linked_entity: true`): the field makes
    (or finds by name, in the same graph and of the same type) a node of the class it names
    (`cidoc` → the EM type that implements it, else the generic `Node`) and links the record to
    it with `link_edge_type`, or the EM edge of `link_cidoc`, when the datamodel allows it between
    the two types; otherwise `generic_connection`, said by the check and by the import. A list in
    one value is one node per item with the declared `separator`; an empty value makes nothing; an
    entity is never the record itself. A place is born a `toponym`, a period without dates
    (`base_importer.LINKED_ENTITY_REQUIRED`). Read by every table importer too (opt-in).
  - **A package of records** (`records: [{key, record_path, column_mappings, relations?}]`,
    `record_links: [{source, target, cidoc | edge_type, by: tree | key, source_field?,
    target_field?}]`): one mapping file, one import for every record of an XML document and the
    links between them — by position in the tree (the closest record of the other kind) or by key
    (a key path may climb out of the record with `../`). `mappings.authoring`: `is_package`,
    `record_mapping`, `package_records`, `validate_package`, `link_edge`; `validate_mapping`,
    `normalize_mapping` and `apply_mapping` read a package (the answer adds `records` and
    `links_added`). A mapping without `records` reads exactly as before (the WP3 partner mappings
    and PT53's five, measured identical).
  - `XMLImporter` keeps, per record, its position in the tree, its node and its values
    (`record_positions`, `record_nodes`, `record_values`).
  - Tests: `tests/test_pt55_mapping_package.py` (16).
- **An HDT on its own: the HDT-O view of one HC1** (MICRO-PT52, 12 December 2026; E.D.: «Come
  posso aprire un singolo hdto e portarlo in emstudio? Anche senza lavorare con la
  stratigrafia.»). Three READERS in `s3dgraphy.heritage`, nothing written, no datamodel change:
  - `hdt_view(graph, target_id=None, at=None)`: the view of an HC1 (an HC1 from outside or a
    work): the valuations and the crown (`crowned`, `kinds`), the declarations, the twins (HP1),
    the identifications from either side, the studies (HP23 main, HP26 specific), HP3 (`part_of`,
    `components`: derived from the nesting for a work, `heritage_part_of` for an HC1 from
    outside), and the RING a light document keeps — the acts with their dates (and the chain to
    the document), authors and groups, the twins, the identified ends with the author and source
    of the identification, the studies, the related HDTs with their valuations, the uncrowned
    works in between, the edges with both ends inside. No unit, no epoch: the HDT-O ring of the
    slice, not the slice.
  - `hdt_centre(graph)`: the HC1 a light document is centred on — the one whose view keeps the
    most of the graph (a document cut out around a work reopens on that work).
  - `hdt_only(graph)`: `{only, centre, outside}` — is the graph an HDT on its own (only nodes of
    the HDT-O view, or in the ring of an HC1)?
  - Tests: `tests/test_pt52_apri_un_hdt.py` (5).

### Changed
- **The class of a work by its declared type; E39 is not an AI; D1 written once** (MICRO-PT54,
  12 December 2026; E.D. approves the proposals of the reports of PT51–PT53). **Node datamodel
  1.6.74, em.ttl 1.6.39.**
  - A `FunctionalUnitNodeGroup` takes its CIDOC class from its declared scale when the value
    declares one (`properties.scale.mapping.cidoc_by_value`, the rule of
    `dtc_kinds.<axis>.<kind>.mapping` for an acquisition): `region`, `territory` → `E27 Site`
    (⊂ E26 Physical Feature: land, not a thing made by hand); `building` → `E22 Human-Made
    Object` (⊂ E24); every other scale and no scale keep the default `E24 Physical Human-Made
    Thing`. `em:FunctionalUnit` becomes a subclass of `crm:E18_Physical_Thing` (was E24), so the
    class written on each work is the only one a reader gets. The RDF exporter writes it
    (`get_value_class`), the RDF importer reads it back as the same work with its scale, the
    mapper's catalog offers `E22` and `E27` → the work with the value (`via: {scale: …}`), and an
    import sets that value on the node (`cidoc_via` on the column). `utils.class_by_value_specs`,
    `utils.get_value_class_mapping`. No field in `data`.
  - The mapper's catalog: `E39 Actor` is CIDOC-direct by default; `AuthorAINode` stays among the
    candidates (`mappings.authoring.NOT_A_DEFAULT`, `default_candidate`). A record whose id is
    mapped CIDOC-direct becomes the generic `Node`, never a `US` (PT53, gap 16).
  - D1 once: the three representation models declare `crmdig:D1_Digital_Object` (was
    «D1 Digital Object», the same IRI); `cidoc_spelling_transitions` accepts the old spelling
    until 1.7.0 and keeps its former default (`RepresentationModelNode`). The catalog shows one D1.
  - `spec/em-json`: the schema's description of `header.kind` names `element` and `hdt`; the
    Editor's Draft 1.2 says what an HDT document is (§2.7).
  - The sheet of the HDT-O glyphs regenerated: its footer says the visual rules in force (1.6.68).
  - Mappings re-stamped, registry regenerated. No package bump.
  - Test: `tests/test_pt54_classi_cidoc.py` (8).
- **The record of a DOCUMENT XML can be chosen** (MICRO-PT53, 12 December 2026; the STARC XML of
  the Cyprus Institute in the mapping editor). `mapping_source_fields` on an XML: `record_paths`
  keeps the repeated elements first (most frequent first, the default as before), drops the
  leaves that carry no attribute (a record with zero fields), and then offers the elements that
  appear ONCE and can hold fields, shallowest first and in document order. Measured on STARC CS03:
  before, the only candidate was `…/FTIR/Point_1/Material_attributes/Material_1/Wavelength_1_cm-1`
  (2, zero fields) and `Object` could not be picked in the editor; now the five entities
  (Collection, Object, Digital_resource_provenance, Digital_resource, Activity) come first and
  Collection is the default. A table-shaped XML is unchanged. No datamodel change.
  - Test: `tests/test_mapping_authoring.py::test_a_document_xml_offers_its_entities_not_a_deep_leaf`.
- **The dashed valuation called «pending»** (MICRO-PT51, 12 December 2026; E.D.'s «Procedi pure»
  on the report of MICRO-PT50). **Visual rules 1.6.68.**
  - `heritage_valuation:researcher` → `heritage_valuation:pending` (variant_glyphs, aspect,
    2d_glyphs): the dashed HC10 plate is a researcher's proposal or a valuation of no stated kind.
    PASSAGE, declared: `glyph_key_aliases` maps the old key to the new one until visual rules
    1.7.0, as for `crown:researcher` (1.6.67). The drawing, the `when` and the datum
    `valuation_kind: researcher` are unchanged.
  - The HDT-O sheet does not show the key: not redrawn (the 1.6.67 drawing, identical); its test
    compares the drawing, not the version in its footer.
- **The sheet of the HDT-O glyphs final, the language of the study, the name of an ORCID, the
  dataset** (MICRO-PT50, 12 December 2026; E.D. approved the proposals of the reports of PT46,
  PT47 and PT48). **Visual rules 1.6.67, node datamodel 1.6.73, em_document_types 2.4.**
  - THE CROWN «IN ATTESA» APPROVED: `src/2D/hdto/crown_pending.svg` (out of `bozze/`, no BOZZA,
    no `draft`); `render_modes.work_crown.draft_glyphs` gone. The HDT-O layer has no draft.
  - NAMES THAT SAY THE TRUTH: `crown:researcher` → `crown:pending` (2d_glyphs, variant_glyphs,
    aspect), `work_crown.glyph_dashed` → `glyph_pending`. PASSAGE, declared: the new table
    `2d_render_glyph_types.glyph_key_aliases` maps the old key to the new one, and `glyph_dashed`
    stays as an alias of `glyph_pending` with the same value — both read until visual rules 1.7.0.
  - A VALUATION WITHOUT A KIND IS DASHED: the variant `heritage_valuation:researcher` is taken
    also for `data.valuation_kind` absent or empty — in a `when` of `variant_glyphs`, `""`
    matches a field absent, null or empty. Coherent with the crown «in attesa» it already gave.
  - The sheet (`docs/glyphs/hdto-glyphs.svg` / `.pdf`) regenerated: HC1 «An entity recognised as
    having heritage value…», HC10 solid «A valuation by a community or an institution.», HC10
    dashed «…or one whose kind is not stated: dashed = hypothesis.», the crown «pending» without
    «Draft»; the generator refuses a draft glyph and wraps a long line.
  - THE LANGUAGE OF THE STUDY: node datamodel 1.6.73 DECLARES `GraphNode.properties.language`
    (`data.language`, dcterms:language, CIDOC P72_has_language → E56) — the working language
    `s3dgraphy.language` already writes on the graph-self node and the RDF exporter already emits;
    no field is new.
  - THE DATASET: `em_document_types.json` 2.4, `bibliographic_documentation.dataset` (DCMI Type
    `http://purl.org/dc/dcmitype/Dataset`, verified on purl.org), beside `publication`; the
    DocumentNode's `document_subtype` leaves it as crm:P2_has_type. `bibliography.add_dataset`,
    `is_dataset`, `is_entry`; a dataset is an entry (named by its citation, outside D.nn:
    `diagnostics.document_series_hints`).
  - THE NAME OF AN ORCID: `s3dgraphy.authorities.people.orcid_name` / `api.orcid_name` — the
    local authority directory's cache (`orcid_names.json`, never in the package) first, the public
    ORCID registry (`pub.orcid.org/v3.0/<iD>/person`) once and only when `online`; no answer
    leaves the iD. Nothing is written in a graph.
  - Mappings re-stamped (node datamodel 1.6.73); node registry regenerated.
- **The glyphs of PT45 approved; the crown «in attesa» redrawn** (MICRO-PT48, 12 December 2026;
  E.D.'s decisions on the comparison sheet of MICRO-PT45). **Visual rules 1.6.66.**
  - APPROVED, out of `src/2D/bozze/`, the word BOZZA removed, `glyphs_from_svg --write` rerun (no
    `draft: true`): HC10 Heritage Valuation with the solid plate and with the dashed plate (the
    researcher's proposal), HC12 Heritage Declaration Event, the full crown — in `src/2D/hdto/`,
    the HDT-O layer's folder — and the group / community (crm:E74) in `src/2D/community.svg`,
    beside the author whose family it is.
  - THE CROWN «IN ATTESA» (`2d_glyphs.crown:researcher`, ex dashed): the same pediment as the full
    crown, same outer edge, as an OUTLINE (an even-odd ring 10 units thick, paper inside) — the
    dashes crumbled at 12–16 px. Chosen over a lighter full pediment, which vanished on the
    work's bubble. Still a DRAFT (`src/2D/bozze/crown_pending.svg`,
    `render_modes.work_crown.draft_glyphs`). Keys unchanged (`crown:researcher`, `glyph_dashed`).
  - `hdto_glyphs.community`: the group's class (E74, range of HP12/HP13) and what its glyph shows,
    en/it, so the HDT-O layer is described in one table.
  - `docs/glyphs/hdto-glyphs.svg` / `.pdf`: the sheet of the HDT-O glyphs for the ECHOES partners,
    generated by `docs/_tools/hdto_glyph_sheet.py` from the distributed `2d_glyphs`.
  - Checked: the wheel carries every glyph (`MANIFEST.in` takes `JSON_config/src` whole).
- **The literature of a study and of a work, inherited; the works inside an areal**
  (MICRO-PT46, 12 December 2026; E.D.'s decisions at the design table of the Study setup desk,
  ~10:30 and ~10:45).
  - **The publication is a type of document**, not a class: `em_document_types.json` 2.3,
    category `bibliographic_documentation`, subtype `publication` (Getty AAT 300111999
    «publications (documents)», verified on data.getty.edu). **Node datamodel 1.6.72** DECLARES
    on the DocumentNode the two fields that already typed a document (`data.document_type`,
    `data.document_subtype`, written since 2.2 for a cartographic source); the subtype leaves as
    `crm:P2_has_type` → its AAT concept (publication; cartography, AAT 300028094) and comes back
    on import. The citation is the document's name, its DOI or URL its `url`. No new field.
  - **Connections 1.6.70**: `is_referred_to_by` (reverse `refers_to`, CIDOC
    `P67i_is_referred_to_by`), work (FunctionalUnitNodeGroup) or study (StudyNode) → document —
    the LITERATURE, distinct from the chain of the paradata (the proof); its `attributes.annotation`
    (why that text matters for that work) is on the edge, and leaves as `crm:P3_has_note` on the
    `em:Assertion` minted from it (`declared_source_assertion` gains `annotation` and an `also`
    entry; exporter and importer write and read it). `study_produced_proposition_set` (HDT-O HP25)
    admits a DocumentNode as a target: what the study produced, apart from what it cites.
    Translations 1.34 (the edge, its phrases, 8 languages; IT and EN written, the others drafts).
  - New `s3dgraphy.bibliography`: `add_publication`, `cite` / `uncite`, `add_study_product`,
    `bibliography`, `ancestors`, `inherited_bibliography` (computed climbing
    `is_in_functional_unit`, the nearest container first, with the path; never written),
    `bibliography_tree` (the cascading view from the province to the temple),
    `study_bibliography` (cited · produced · graphs), `cited_by`.
  - `heritage.hdt_slice` carries the works' own literature (`bibliography`, in the slice) and the
    inherited one as context (`bibliography_context`, outside the slice's nodes).
  - `pattern_representation.works_within` — the works whose representation (declared, else
    derived: envelope or point) falls inside an areal (declared footprint, else a work's derived
    envelope): `inside` · `straddling`, the works around it in `containing`; shapely when present,
    else by the vertices. `propose_members_by_area` — the works inside and not nested yet, as
    PROPOSALS of nesting (never written), the straddling and the not-narrower held apart.
  - Shipped mappings re-stamped (1.6.72 / 1.6.70), generated report, docs-api, version and count
    pins in the tests. New `tests/test_pt46_bibliografia_works_areale.py`.

- **HDT-O: the official namespace, the group, the identification, the glyphs of the valuation**
  (MICRO-PT45, 12 December 2026; E.D.'s answers d.1–d.6 to the report of MICRO-PT42).
  - **Namespace**: the `hdto:` prefix is the IRI HDT-O v1.1 publishes,
    `http://isl.ics.forth.gr/ontology/echoes/` (was the placeholder `https://w3id.org/hdto/ontology#`)
    — in `rdf_exporter.HDTO`, `hdto_extension.ttl` 0.7, `em.ttl`, the notes of the two
    datamodels, `tools/ontology_html`, the Vitruvio fixtures and the tests. No migration: no
    HDT-O triple had been published with the placeholder.
  - **Node datamodel 1.6.71**: `CommunityNode` (node_type `community`, crm:E74 Group) in
    `rights_nodes`, beside the `AuthorNode`; no field of its own.
  - **Connections 1.6.69**: `regards_as_origin` (HP12) goes to the CommunityNode (no longer the
    provisional AuthorNode) and gains its `ui_phrase`; `had_target` (HP13, reverse
    `was_community_for`) is declared; `identified_with` (HeritageEntityNode → work, reverse
    `has_identified_heritage_entity`, `em:identifiedWith`): an HC1 from outside identified with a
    work — an attribution with `attributes.author` / `date` / `source`, ALWAYS restated as an
    `em:Assertion` (crm:E13), never `owl:sameAs`. `declared_source_assertion` gains `author`
    (crm:P14_carried_out_by) and `date` (crm:P4_has_time-span → E52, P82); exporter and importer
    write and read them back.
  - **CRMem 1.6.38**: `em:identifiedWith`. **Translations 1.33**: the community, the two edges,
    the phrases of regards_as_origin (EN + IT, drafts in the other languages).
  - `s3dgraphy.heritage`: `identified_entities`, `identifications`, `identify_with_work`,
    `add_community`; `add_valuation(origin=, target_groups=)`; `crowned_works` / `is_crowned` count
    the valuations of an identified HC1 (records carry `via`); the slice of a work holds the
    identified HC1, its valuations, the groups; `heritage_coherence` reports an identification
    without author.
  - **Visual rules 1.6.65 — DRAFT glyphs** (src/2D/bozze, `draft: true`, awaiting E.D.): HC10 = the
    pediment of the HC1 façade in the plate, solid outline (`heritage_valuation`) or dashed for the
    researcher's proposal (`heritage_valuation:researcher`); HC12 = the pediment with a seal;
    the community = the author's ring with three figures; the crown of a work = the pediment
    alone, full or dashed (`crown`, `crown:researcher`, `render_modes.work_crown`). New table
    `2d_render_glyph_types.variant_glyphs` (variants drawn in the family of the glyph they vary,
    by data or computed); `glyphs_from_svg` reads it.
  - Shipped mappings re-stamped (1.6.71 / 1.6.69), registry, generated report, docs-api, version
    and count pins in the tests. New `tests/test_pt45_comunita_identificazione_glifi.py`.

- **The twin of a work, the neighbours of an HDT, the objects of the study** (MICRO-PT43,
  12 December 2026; E.D.'s decisions of 11 December: «il work fa da HC1 quando è coronato»,
  «essere nel grafo non basta per essere oggetto dello studio»). What EMStudio's HDT panel and
  Study setup (lab) read through the bridge.
  - **Connections 1.6.68**: `has_digital_twin` (HP1) admits the work (`FunctionalUnitNodeGroup`)
    as a source — the twin of a crowned work, an HDTNode without `hdto_role`; no new edge, no
    new field. `hdto.declare_part_twin` / `read_part_twins` accept the work.
  - `s3dgraphy.heritage`: `twins_of` (the twins of a work), `hdt_neighbours` (identities on the
    same object = works sharing a member unit outside the nesting; part of / components = HP3
    derived; came before in the same place = same highest work, a shared location or a shared
    unit, declared life beginning earlier), `study_objects` (HP23 main, HP26 specific),
    `study_candidates` (crowned works, works of the highest declared scale; the researcher
    confirms).
  - **RDF**: `export_hdt` names the WRITTEN twin of a work when it has one (the HDTNode's IRI),
    else the minted `…/hdt/<work>` as before.
  - Shipped mappings re-stamped (1.6.70 / 1.6.68), version pins in the tests. New
    `tests/test_pt43_pannello_hdt.py`.

- **The valuation, the declaration, the work as the anchor of the HDT** (MICRO-PT42,
  12 December 2026; E.D.'s decisions of 11 December on the crown and the HDT; HDT-O v1.1,
  which prevails over D7.1).
  - **Node datamodel 1.6.70**: two HDT-O node types in `hdto_nodes` —
    `HeritageValuationNode` (HC10, ⊂ crm:E2) with `valuation_kind` researcher · community ·
    institution (a type of the EM vocabulary, `crm:P2_has_type` → `em:ValuationBy*`, on the
    model of `district_kind`), and `HeritageDeclarationEventNode` (HC12, ⊂ crm:E13). Their
    dates are `absolute_time_start` / `absolute_time_end` PropertyNodes by `has_property`
    (not spatiotemporal entities: dates, no lanes). `referenced_ontology_versions.HDT-O` → 1.1.
  - **Connections 1.6.67**: `values` (HP14, HC10 → work or HC1), `regards_as_origin` (HP12,
    HC10 → AuthorNode, provisional: the datamodel has no E74 Group node), `initiated` (HP16)
    and `terminated` (HP17, HC12 → HC10), `studied_specifically` (HP26, study → any node);
    `study_about_heritage` (HP23) admits the work; `has_property` and `has_author` admit the
    two acts. `ui_phrase` on values, initiated, terminated, studied_specifically.
  - **CRMem 1.6.37** (em.ttl): `em:ValuationByResearcher`, `em:ValuationByCommunity`,
    `em:ValuationByInstitution` (crm:E55_Type). **hdto_extension.ttl 0.6**: HC10, HC12, HP12,
    HP14, HP16, HP17, HP26. The `hdto:` namespace is still the placeholder.
  - **Translations 1.32**: labels, descriptions and phrases EN + IT, drafts in the other
    languages (unvalidated).
  - New **`s3dgraphy.heritage`**: `crowned_works` (works with at least one valuation in force,
    with all their valuations; `at=` a year, `kinds=` the natures that count),
    `valuations_of`, `is_crowned`, `hdt_slice` / `slice_graph` (the proposition set of an
    HDT: the work, its nested works, their members recursively, the edges among them, epochs,
    paradata, documents, the work's own valuations and declarations), `hdt_components` (HP3
    derived from the nesting of crowned works, jumping uncrowned ones; no edge),
    `heritage_coherence` (valuation without or with many targets, declaration without
    valuation, crowned work in an uncrowned one: warnings), and the writers `add_valuation`,
    `add_declaration`. `functional_units.coherence` carries the `heritage` entry.
  - **RDF**: `RDFExporter.export_hdt` / `export_hdt_to_rdf` — the HDT of a crowned work: the
    named graph is its slice (HC16), the work typed HC1 with `HP1` to the HDT, `HP33_contains`,
    and its `HP3` both ways. The full-graph export is unchanged.
  - Shipped mappings re-stamped (1.6.70 / 1.6.67), registry, generated report, docs-api,
    version pins in the tests. New `tests/test_pt42_corona_e_hdt.py` (a minimal case and the
    Colosseum: three works sharing units, valuations of three kinds, one terminated).
- **The phrase of the membership, the twin functional units** (MICRO-PT40, 11 December 2026;
  E.D.'s «ok» to question 1 of the report of MICRO-PT38 and to question 3 of MICRO-PT35).
  - **Connections 1.6.66**: `is_in_functional_unit` gains its `ui_phrase` — as_source
    «{node} in functional unit {x}», as_target «{x} in functional unit {node}», the member
    first both ways, so a menu of a unit can propose its membership in an existing functional
    unit. `is_comparable_to` keeps none (the comparison carries its role and has its own
    gesture). No new edge. `_ui_phrase_note` updated (21 edges without a phrase).
  - **Translations 1.31**: the phrase EN + IT («{node} nell'unità funzionale {x}»), the other
    languages fall back to the English.
  - **`functional_units.twins`** and the `twins` entry of `functional_units.coherence` (so of
    `functional_matrix`): two or more functional units with the same name (stripped, case
    apart), the same declared scale and the same members (not recursive: a nested unit is
    not compared) — the groups, the oldest first (`data.created_at`), each with the units it
    lies in; one warning per group (EN | IT). Said, never deleted.
  - Shipped mappings re-stamped against connections 1.6.66; version pins in the tests.
  - New `tests/test_pt40_frase_e_works_doppi.py` (a minimal graph, TempluMare_v14 from a copy
    in /tmp/pt40 when present).
- **The two exporters, the declared parameters of a profile** (MICRO-PT23, 8 December 2026;
  E.D.'s «procedi con tutto» on the questions of MICRO-PT21 and PT22).
  - em.json: the EMPTY value of a field read from a table (`record_field`) stays `''`
    through the round trip — also for a graph itself read from an em.json, which wrote it out
    as nothing and read it back as None (AREA of `sond.C.PMT_S5`, Amba). Every other empty
    lifted attribute keeps the old rule (left out): `emjson_exporter._EMPTY_IS_READ`.
  - RDF: `absolute_position` carries its CRS on the footprint's road — `geo:hasGeometry →
    geo:asWKT "<CRS IRI> POINT (E N)"` (`POINT Z` for an [E, N, Z] of an older file); the
    CRS is the node's `data.crs`, else the EPSG of the graph's geo_position; with neither, no
    geometry. The RDF importer gives `data.crs` back. `geometry.wkt.position_to_wkt` /
    `wkt_point` (PT19 §8b).
  - Profile schema 0.2: `computation_parameters` — the parameters of a package's
    computations declared by the community (`key`, `value`, `unit`, `applies_to`, labels),
    read by its plugin, archived as `computation_parameter` where used (em-profiles SPEC
    §5.13; the profile `quote` declares `residual_tolerance` = 1 mm). A declaration, no code.
  - `readings.is_place_reading` / `declare_place` docstrings record E.D.'s confirmations of
    PT21 (a)–(d): head and axis by role (no scope «source»), the unit's position the top on
    the axis, one place combiner per reading, the heights read stay the reading's.
  - New `tests/test_pt23_esportatori.py`.
- **The instances without a number, the contact only physical** (MICRO-PT22, 8 December 2026;
  E.D.'s «procedi» on questions 1–2 of the report of MICRO-PT20).
  - Visual rules 1.6.64: `node_styles.FunctionalUnitNodeGroup.shared_member.mark` count → none.
    A unit in more than one pattern is instanced once in each; no sign counts the patterns it
    belongs to. Selecting an instance still lights all of them (the tool's, not a sign).
  - `functional_relations.derived_pairs` / `pattern_relations`: the CONTACT between two
    patterns (MICRO-PT6) is born from the direct physical relations between their units
    only; the units they share no longer make one. `contact[(a, b)]` is `{physical}` and a
    contact relation's `derived` is `{physical, n_physical}` — **`derived.shared` is gone**.
    No relation takes its place. New `tests/test_pt22_istanze_senza_numerino.py`.
- **The core in E.D.'s form, the scope of a quale, no «extruded» extractor** (MICRO-PT21,
  8 December 2026; E.D.'s answers to MICRO-PT19: «tutto quanto»).
  - Qualia 1.6.26: every quale may declare `scope` = `unit` | `act` (`metadata.scope_rule`;
    undeclared = unit). Of scope **act**: `evidence_type_max/min`, `depth_top/bottom`,
    `refers_to_time`, `computation_parameter/descriptor` — their property keeps its provenance
    only, is never tied to a unit (`readings.link_reading` skips them even when asked by
    name) and is not «to link» (`readings.unlinked_readings`). `absolute_position` is ONE value
    [E, N] with `data.crs` (its `coordinate_system` now 2D with the CRS); the height is a quale
    of its own.
  - The place of a sounding is READ on its record: the head (`<document>.head`) states
    `absolute_position` and `elevation` (the collar), the axis (`<document>.axis`) states
    `orientation` — provenance only, no longer properties of the document
    (`readings.set_head`, `head_of`).
  - New `readings.declare_place`: the PLACE COMBINER of a reading (`<reading>.place`,
    combines head, axis, reading) writes on the unit — the USD of the tract — its
    `absolute_position` and, from depths along the core, its `elevation_max/min_absolute`,
    with `has_data_provenance` → the combiner. `heights_of`, `place_combiner_of`,
    `is_place_reading`, `scope_of`, `unlink_act`. The mapped import (`importer.spot_heights`)
    writes this form; `paleosurface.spot_heights` and `extractors_space` read the heights
    through the place combiner; `set_refers_to` no longer ties the time to the units.
  - `readings.migrate` → `migrate_place` moves the files of MICRO-PT18 (collar and axis of
    the document → readings of the head and the axis; the act qualia untied; a place combiner
    per reading; a height that came from a depth becomes the combiner's). No number changes.
  - Node datamodel 1.6.69 (text only: the collar is the head's `elevation`), registry
    regenerated, shipped mappings re-stamped.
  - Visual rules 1.6.63: `render_modes.extractors_in_space.draw_as.options = [glyph]` — the
    tube of «extruded» is gone (alias of `glyph`), `colour_on = [stroke]`: the «sigaretta» is
    the USD's (`render_modes.core`), the extractors show their EM glyph on the tracts they feed.
  - New `tests/test_pt21_carota_forma_ed_scope.py`; PT12/PT16/PT18/PT19 tests and the
    version pins follow.

- **The view of patterns: the time in vertical, a nested pattern once, no contemporaneity**
  (MICRO-PT20, 8 December 2026). Visual rules 1.6.62:
  `node_styles.FunctionalUnitNodeGroup.pattern.relations` declares how a view of patterns lays
  out their bonds — `time_axis` vertical (the more recent higher, as in the Matrix; inside a
  lane the order derived or declared, `is_after`, in height), `order` drawn down from the more
  recent to the older with the arrowhead on the older, the bonds not in time `side`ways, a
  nested pattern drawn `once` inside its container, `hidden: [same_time]` (no sign of
  contemporaneity or overlap: a node in more groups is instanced in each, EM's rule). No new
  sign, no new edge. New `tests/test_pt20_relazioni_pattern.py`; EMStudio's
  `check-pattern-time` holds the drawing.

- **The extractor in the Space is drawn with its EM glyph** (MICRO-PT19, 8 December 2026).
  Visual rules 1.6.61: `render_modes.extractors_in_space.glyph` names the form, the official
  pictogram `2d_glyphs.extractor` (`src/2D/extractor.svg`, node style `EXT`; a 3D consumer may
  use its `3d_file`), at `size_px` 16 on the screen and in its canonical colours. PT14's
  diamond and PT16's disc («cerchietti», `draw_as.circle`) were forms the language does not
  have: `draw_as.options` become `glyph | extruded` (`aliases.circle = glyph`), the tube of
  «extruded» keeps the glyph on top, the colour of the kind or category is painted only on
  the stroke and the tube (`colour_on`), the linked / not-yet-linked state is a neutral ring.
  New `tests/test_pt19_glifo_estrattore.py`; EMStudio's `check-space-glyphs` holds the drawing.

- **What an extractor takes in: nothing new in `data`, properties with provenance, the
  position derived** (MICRO-PT18, 8 December 2026). New grammar module `s3dgraphy.readings`:
  what a reading STATES about what it read is a PropertyNode with `has_data_provenance` →
  the extractor (`assert_reading`, `write_spot`), tied to the unit by ONE MORE `has_property`
  (`link_reading`: nothing moves, no edge changes type); `unlinked_readings` is the state
  «to link». The georeference of a sounding is its DOCUMENT's (`set_head`/`head_of`:
  `absolute_position` of the collar with its CRS, `orientation` {inclination, azimuth},
  `record_field` for the kept fields, read by the extractor `<document>.head`). The place
  of a reading in the world is DERIVED, never written (`reading_position`: its own
  position, else collar + depth along the axis — inclined soundings included —, else a
  legacy world region); the borehole imports no longer write world regions. The
  descriptor of a computation is properties of its combiner (`write_descriptor` /
  `read_descriptor`: `computation_parameter` with its origin, `computation_descriptor`);
  `paleosurface.declare_interpolation`/`update_interpolation`/`set_burial_map` write
  them and `interpolation_of`/`burial_map_of` read them in the same form. `migrate(graph)`
  moves the files of PT9–PT17 (`data.spot_height`, `refers_to`, `collar_elevation`,
  `borehole.fields`, `interpolation`, `burial_map`), `data_keys(graph)` lists what is
  left, `paleosurface.check` warns `data_key_not_migrated`. `extractors_space` reads and
  writes `refers_to_time` as a property and gives the tract (`track`) of an inclined
  core; the mapped import `spot_heights` gains `position.inclination`/`azimuth`. Node
  datamodel 1.6.68 (old keys SUPERSEDED, `ExtractorNode.data.record` declared), qualia
  1.6.25 (`evidence_type_max/min`, `evidence_category`, `depth_top/bottom`,
  `refers_to_time`, `record_field`, `computation_parameter`, `computation_descriptor`);
  shipped mappings re-stamped. The Amba bench gives the same numbers as PT17.

- **The computation leaves s3Dgraphy: `paleosurface` is grammar only** (MICRO-PT17,
  8 December 2026). The interpolation (tension spline RST, GRASS normalisation, IDW),
  cross-validation, tension calibration, grids, ASCII rasters, DEM, contours, classes,
  the mesh and the carta degli interri moved to the plugin of the profile `quote`
  (`em-profiles/profiles/quote/code`: the pure library `quote_core`, numpy only, and the
  adapters `quote.paleo` / `quote.boreholes`, with the commands `quote.*`); the Metro C
  reading of tables (`import_boreholes`, `KNOWN_CATEGORIES`…) went with them.
  `s3dgraphy.paleosurface` keeps the keys, the queries (`spot_heights`,
  `interpolation_of`, `epoch_paleosurface`, `dem_of`, `burial_maps_of`, `campaigns`,
  `core_stratigraphy`, `core_anomalies`, `dtc_card`…), the declarative ramp, the
  migration, and gains the WRITERS the plugin uses (`declare_interpolation`,
  `update_interpolation`, `set_result`, `declare_output`, `attach_mesh`,
  `declare_burial_map`, `set_burial_map`) and a structural validation `check(graph)`
  (codes, EN + IT). A moved name raises `AttributeError` naming where it went
  (`paleosurface.MOVED`). `core_stratigraphy` reads only the `natural` flag. No numpy in
  the core any more: `tests/test_pt17_confine.py` fails if numpy/scipy or a raster/mesh
  library is imported outside the allowed modules (the list, with reasons, is in the
  test). Numerical tests moved with the plugin; the Amba bench gives identical numbers
  before and after. No datamodel change.

- **The spot heights through the mapped import, and the `quote` profile** (MICRO-PT16,
  8 December 2026). New importer `importer.spot_heights` (mapping kind
  `spot_heights`): repeated groups of columns declared once (`{key}` templates or `+N`
  offsets from a letter), columns by name / `@letter` / index, a category → epoch
  table editable at import (an unresolved epoch is reported, never invented), the code
  of a reading read from a SKOS vocabulary (notation + scopeNote «relation: …»),
  sentinels for «absent», absolute heights / depths / heights relative to a reference
  column, document · campaign · bibliographic source per row, a preview that writes
  nothing and a report (`report_text` it/en). Sources: xlsx, ods (stdlib), csv, dbf/shp
  (a point layer places the rows; a polygon layer gives NO position — the centroid is
  the caller's). Values are never corrected: an inverted max/min is kept and reported,
  qualifiers `≤ ≥ c.ca` and ranges are kept. `mapping_registry` learns the type
  `spot_heights` and reads the mappings an installed profile declares
  (`profile.json` → `mappings`); `authoring.apply_mapping(..., options=)` and
  `api.mapping_apply(..., options=)` route a spot mapping to the new importer;
  `api.spot_heights_source`, `api.spot_heights_preview`, `api.spot_heights_epochs`.
  **Node datamodel 1.6.67**: `ExtractorNode.spot_height` gains `natural`,
  `category_concept`, `vocabulary`, `concept_max/min`, `qualifier_max/min`,
  `reference`, `text`, `source`, `record`. **Visual rules 1.6.60**:
  `extractors_in_space.draw_as` (circle · extruded, with minimum radius on screen) and
  `colour_by_options` (kind · category). `paleosurface` only READS the new `natural`
  flag (no calculation added). The vocabulary of the categories, the colours and the two
  example mappings live in `em-profiles/profiles/quote`.
- **The extractors in the Space** (MICRO-PT14, 8 December 2026). **Node datamodel
  1.6.66**: `ExtractorNode.refers_to` — the time the extractor REFERS TO, distinct
  from its act (`act_start`/`act_end`) and from its document's date: `from`/`to` in
  years and/or `from_epoch`/`to_epoch`, `uncertainty` (a number or `{from, to}`),
  `set_by` (`hand` | `import`), `note`; years win, an epoch gives a missing bound, one
  epoch alone stands for both sides. **Visual rules 1.6.59**:
  `render_modes.extractors_in_space` (off by default; glyph at screen size, coloured by
  code / kind from `qualitative.set1`, vertical stroke from max to min, label on hover,
  snap radius, solid / dashed outline for linked / not yet linked). New module
  `extractors_space`: `refers_to_of`, `overlaps`, `set_refers_to` (by hand or in bulk,
  `only_unset`), `placed_extractors` (the extractors with a region, their document,
  campaign, kind, code, heights and whether they already feed a property), `matches`
  (the filters). `proxy_from_points` / `api.proxy_from_points` take `cited_extractors`:
  the extractors a drawing tool snapped to are COMBINED in the proxy's provenance
  (`combines`, `data.cited_extractors`) — no new extractor, nothing attributed.
  `paleosurface.import_boreholes` writes `refers_to` (set_by `import`) from the epoch of
  each reading (only a field written; no calculation added there).
- **The carta degli interri, the tension calibrated, the coring campaigns** (MICRO-PT13,
  8 December 2026, answers of E.D. to the reports of PT10–PT12). **Node datamodel
  1.6.65**: `CombinerNode.interpolation` carries `params_origin` (each parameter
  declared · remembered · calibrated · default, with the values remembered and the
  calibration curve), `software` and `validation`; `CombinerNode.burial_map` (the
  thickness between two palaeosurfaces); `ExtractorNode.spot_height.present`;
  `ResourceNode.record` (the row of a borehole in its table); raster kind `thickness`;
  `DTCAcquisitionNode.campaign`. **Connections 1.6.65**: the rule
  `declared_source_assertion` reaches the `overlies` deduced inside a core (`also`):
  reified in RDF as an `em:Assertion` (P140/P141, source = the extractor) and read back.
  **Visual rules 1.6.58**: DTC kinds `map_algebra` (process) and `coring` (acquisition,
  capture, E65); `render_modes.fill_map.ramp_ref` and `classes` (5 m from 0);
  `evidence_gradient.proxies` (a switch of its own). **Colour ramps 1.1.0**:
  `sequential.burial`. **Translations 1.30**. `paleosurface`: `thickness_check` reads
  ATTGEO as the TOTAL thickness — equal where the geological top is reached (PQ1), a
  minimum («≥») elsewhere, `to_verify` when the surface goes below it;
  `calibrate_tension` (grid + golden-section, smoothing 0, RMSE/MAE/p50/p95 on a
  reference) and `calibrate_combiner` (in place, the remembered values kept beside it);
  `dtc_card` (method, tool, version, parameters with their origin, validation);
  `thickness_grid`, `class_polygons`, `write_burial_map` (a combiner with its DTC: the
  GeoTIFF of the thickness, the classes as GeoPackage and GeoJSON), `burial_maps`;
  `import_boreholes` with `mapping.present` (the collar as a point of the present ground,
  category `ATT`) and `mapping.campaign` (`write_campaigns`: one `DTCAcquisitionNode`
  kind `coring` per campaign, its outputs the boreholes' record resources, the same form
  as a photogrammetric campaign), `campaigns`; `core_stratigraphy` flags natural above
  anthropic as `to_verify` (not corrected), `core_anomalies`. `gis.geopackage`:
  `write_gpkg_polygons`, `write_polygons_geojson`. `pattern_representation.clip_areals`
  takes the first `epoch` of both new patterns.

- **The follow-ups of the palaeosurface** (MICRO-PT12, 8 December 2026, answers of
  E.D. 8 December 2026 to the report of PT9). **Node datamodel 1.6.64**: the place of a
  spot height is its EXTRACTOR'S REGION — an `AnnotationRegion` point in WORLD
  coordinates (`coords.crs` declared, not `local`) on the borehole's document
  (`extracted_from` → region `is_on_resource` → document); `DocumentNode.collar_elevation`
  and `DocumentNode.borehole` {table, row, fields}, `ExtractorNode.spot_height` (values
  only) and `CombinerNode.interpolation` (with `normalization`, `phi_per_m`,
  `result.dem`) declared. **Qualia 1.6.24**: spatial `palaeosurface` (the property that
  holds the surface of a USV/s, instead of PT9's provisional `surface`). **Visual rules
  1.6.57**: DTC kind `interpolation`. **Translations 1.29**. `paleosurface`:
  `migrate_provisional` (PT9's keys → region, declared properties; idempotent, read in
  memory), `spot_heights` from the regions; the tension NORMALISED as GRASS v.surf.rst
  (`dnorm`, φ = tension/dnorm; `normalization` grass | scale, legacy combiners read as
  scale; default tension 1800); the chain that leaves EMStudio — `export_dem` (GeoTIFF,
  an output resource of the combiner with its DTC), `palaeo_contours` (a derived layer),
  `surface_mesh` (the USV/s's proxy) — `dem_of`, `surface_at`, `to_scene`,
  `thickness_check` (ATTGEO as a control); `import_boreholes(crs=…)` requires the CRS,
  writes regions, labels the Metro C acronyms (`KNOWN_CATEGORIES`, `category_label`,
  `propose_epochs`) and the stratigraphy INSIDE the cores (`core_stratigraphy`:
  `overlies` deduced from the document, the extractor as provenance); external rasters
  declared `external`. `annotation.reading.measure` measures a world point.
  `gis.crs`: `crs_of_prj` reads a Transverse Mercator by its parameters (Monte Mario
  zones) and a bare WGS84, `is_geographic`, `coherence` (degrees on metres). `read_raster`
  read the affine of a GeoTIFF from the wrong key (fixed). Mappings re-stamped,
  registry, generated report, docs-api. Tests `test_pt12_seguiti_paleosuperficie`;
  version-pinned tests to 1.6.64 / qualia 1.6.24 / rules 1.6.57 / translations 1.29.
- **The urban step, no cycle in the containment, the status of a representation, the
  inside and the outside** (MICRO-PT10, 7 December 2026, decisions of E.D. 7 December
  2026, evening; «sì» to the four questions of the report of PT8). **Node datamodel
  1.6.63**: `FunctionalUnitNodeGroup.data.scale` gains `settlement` (IT «insediamento»)
  between `territory` and `complex` — the town, the city, the village; the territory
  becomes the land of a settlement (`em:FunctionalScaleSettlement`, **em.ttl 1.6.36**);
  `FUNCTIONAL_SCALES`, the Landscape Matrix CSV («insediamento», and the English values
  as themselves). **Connections (1.6.64, unchanged)**: `is_comparable_to.attributes.role`
  suggests support · exposure · boundary beside type · variety · variant, with
  `suggested_labels` EN / IT — suggested, never mandatory (em.ttl
  `em:ComparisonRoleSupport` · `Exposure` · `Boundary`); `functional_relations.comparison_roles`
  now reads them (the loader's expanded edge has no `attributes`: it always fell back to
  the three of PT8). **Visual rules 1.6.56**: `representation.status` (declared full ·
  derived frame · none empty with «?»), `representation.derived` does not hide its
  sub-patterns (a dashed frame, a point only when their points gather),
  `scale_from_size` settlement up to 5000 m. `functional_units`: `pattern_descendants`,
  `nest_candidates` (not itself nor its descendants; by default only wider scales; an
  unknown scale kept), `nest` (refuses a cycle: `ContainmentCycle` with its path),
  `nesting_cycle`, `containment_cycles`, `scale_rank`, `wider_scale`;
  `pattern_from_geometry(parent=)` nests through `nest`; the AI proposals drop a parent
  that would close a cycle (`parent_refused`). `api.validate`: a containment cycle is an
  ISSUE with its path; an edge whose `attributes.source` is not a node an INFO, «turn it
  into a document» (`diagnostics.edge_source_hints`). `pattern_representation`: the
  derived `envelope` / `bbox` / `extent_m` (the sub-patterns' places, climbing up),
  `representation_statuses` / `representation_status`, `remove_own` (back to derived,
  what was removed answered), `write_declared(sources=, details=)` and `declared().sources`,
  method `clip`, `clip_areals` (the inside a ∩ b and the outside a − b, shapely, by default
  returned; `write=True` two new patterns inside a, citing the sources of both),
  `group_rings` and the GIS import keeping holes and parts. `functional_matrix`:
  `units[].representation_status`. shapely in the `geo` extra (asked on demand).
  Mappings re-stamped, registry, generated report, docs-api, core concepts. Tests
  `test_pt10_contenimento_stato_mura`; version-pinned tests to 1.6.63 / CRMem 1.6.36 /
  rules 1.6.56.
- **Geometries ↔ patterns at every scale, the automatic point, the comparison between
  patterns** (MICRO-PT8, 7 December 2026, E.D.: «Voglio poter creare le geometrie per i
  nodi pattern e viceversa mentre studio ad ogni livello di scala»; «sì» to every question
  of the reports of PT6 and PT7). **Connections 1.6.64**: a new edge `is_comparable_to`
  (FunctionalUnitNodeGroup ↔ FunctionalUnitNodeGroup, `crm:P130_shows_features_of` +
  `em:isComparableTo`, symmetric), `attributes.role` an OPEN vocabulary (type · variety ·
  variant suggested; other words kept — the roles of the landscape are not invented) and
  `attributes.source`; `declared_source_assertion`: the source of a declared relation
  between patterns (is_after, has_same_time, changed_from, is_comparable_to) leaves to RDF
  as an **`em:Assertion`** (a `crm:E13_Attribute_Assignment`: P140 / P141 / P177, the
  source on P70i, the role on `em:comparisonRole`) and comes back on the edge (**em.ttl
  1.6.35**). The importer no longer reads the P130 companion of `em:isComparableTo` as a
  second `generic_connection`. `functional_relations`: the derived ORDER is transitive
  (the reachability over the Matrix's temporal edges, through any unit, at most
  `TRANSITIVE_DEPTH` 32 steps; `depth=1` = PT6), each chain with its path; a mixed pair is
  a CYCLE answered in `relations.cycles` with its paths, and so is a cycle among the units
  (one per strongly connected component); the comparison (`kind: comparison`, always
  declared, `role`, `drawn_from`) never hides the derived order of its pair;
  `comparison_roles`. **Visual rules 1.6.54**: `edge_style.is_comparable_to` (dashed, no
  arrow, the role on the line), `pattern.representation.derived` (lighter, dotted),
  `.cluster` (points closer than 28 px gather), `.scale_from_size` (component 5 m · room 30
  · building 150 · complex 1000 · territory 30 km · region above). `pattern_representation`:
  `derived_points` (the automatic point climbing up), `representation_issues` («without a
  source», «without a place»), `declare_derived` («make the derived declared», method
  `derived`), `extent_m`, `scale_from_size`, `pattern_from_geometry`,
  `patterns_from_features` (a name from a field, else the layer and a number — never a
  unit number invented), `in_crs` (reprojection with pyproj, 31700 ≡ 3844); methods
  `globe` and `derived`. `functional_matrix` answers `units[].representation_derived`, the
  declared one carried into the scene's CRS (`reprojected_from`), `representation_issues`,
  `comparison_roles`, `relations.depth` / `.cycles` (`relations_depth`, `scene_crs`
  arguments). A GIS layer given as the SOURCE of a representation is cited through its
  document (`citable_source`: the one that `has_linked_resource` it, else one promoted
  beside it as the annotations do) — `extracted_from` takes no resource, and before this
  the edge degraded to `generic_connection` and the source read back was the extractor
  (PT7's bench). Node datamodel: the CRMem reference to 1.6.35 (no version bump). Tests
  `test_pt8_geometrie_pattern` (15); version-pinned tests to connections 1.6.64 / CRMem
  1.6.35 / rules 1.6.54; mappings re-stamped; generated report; docs-api.
- **The representation of a pattern in space: point, areal, volume** (MICRO-PT7,
  7 December 2026, E.D.: «più che un proxy penso a una rappresentazione. Il tempio da
  lontano è un punto»). Never «proxy»: a proxy is the geometry of a unit of matter. Three
  forms, one per distance, chosen by the share of the view's diagonal the pattern fills on
  the screen (the measure of the scale from the distance, PT3, and of «Hide when far»,
  SP6): **visual rules 1.6.53** `node_styles.FunctionalUnitNodeGroup.pattern.representation`
  — members read at or above `volume_from` 0.25, the volume down to `areal_from` 0.1, the
  areal down to `point_from` 0.03, the point (the «tessere» icon, the name) under it, the
  members' proxies fading to `members_min_opacity`, `hysteresis` 0.1, a declared one dashed.
  **Derived** from the members' proxies (computed by the drawer, never written) or
  **declared** for a pattern with nothing to derive it from (the City, the Province): no new
  type — the quale `footprint`, which already keeps the extent of a place as a WKT literal
  with its CRS and its source chain, gains the pattern as an owner (**qualia 1.6.23**,
  `applies_to[].forms`: POLYGON · MULTIPOLYGON · **POINT**, the point admitted for the
  pattern only). New module `s3dgraphy.pattern_representation`: `declared`,
  `representation(s)`, `write_declared` (method point · gis_layer · sketch · other, the
  source as footprint → extractor → layer / document, the ids of the footprint),
  `remove_declared`, `form_for_share`, `members_opacity`, `representation_rules`,
  `parse_point` / `point_to_wkt`. The Functional Matrix's answer carries
  `units[].representation` (the declared one, else None). `gis.footprint.footprints` (a map
  of places) still reads polygons only: a pattern's point is skipped there. Tests
  `test_pt7_rappresentazione_pattern` (7); version-pinned tests to qualia 1.6.23 / visual
  rules 1.6.53; the generated report.
- **The relations between patterns, the scale «region», the proposed life** (MICRO-PT6,
  7 December 2026, decisions of E.D. 7 December 2026). New module
  `s3dgraphy.functional_relations`: four bonds join two patterns — containment
  (`is_in_functional_unit`, drawn as nesting), succession (`changed_from`, dotted),
  order in time (`is_after`, `has_same_time`), comparison (no edge of the datamodel says
  it: none invented, a proposal in the report). DERIVED from the units when the
  patterns have them (A before B when some unit of B is more recent than some unit of A
  by a direct relation — `is_after` and the physical relations that order — and none
  the other way; shared units count for neither; a pattern is not compared with those
  containing it; both ways = mixed, no order; the CONTACT from the shared units and the
  physical relations between members) and DECLARED with their source when not;
  compared: the same → `consolidated`, against → `conflict` («to verify»).
  `proposed_life`: a pattern that declares no life takes the life of its sub-patterns
  and members AS A PROPOSAL, never written (the declared one wins), with the epochs
  that would declare it (`proposed_epochs`). The Functional Matrix answers `relations`
  and `units[].life_proposed`. Node datamodel **1.6.62**: `scale` gains `region` above
  `territory` (em.ttl **1.6.34** `em:FunctionalScaleRegion`; `FUNCTIONAL_SCALES` from
  `region`; the Landscape Matrix table reads «regione»). Connections **1.6.63**: a
  declared relation between two patterns may carry `attributes.source` (the document
  or extractor that states it), not projected to RDF. Mappings re-stamped, registry,
  generated report and docs-api regenerated; tests `test_pt6_relazioni_regione_vita` (9).
- **The pattern's icon, its box in a graph drawn by nodes, four roles** (MICRO-PT3,
  6 December 2026, decisions of E.D. 5–6 December 2026). `em_visual_rules` **1.6.52**:
  `node_styles.FunctionalUnitNodeGroup.pattern.canvas_box` (`members_edge`
  `is_in_functional_unit`, `label_band` 14, `min_width` 90): the box of a pattern in
  the Matrix canvas, the circle of `pattern.radius` with the name under it —
  `max(2r, min_width)` × `2r + label_band`, read by EMStudio's em-core; `role_modifiers`
  gains `variety` and `variant` (double border like `type`, the inner line
  `inner_style` solid for the type, dashed for the variety, dotted for the variant).
  Node datamodel **1.6.61**: `pattern_role` lists exemplar · type · variety · variant,
  still OPEN (another term is kept, not projected); em.ttl **1.6.33**
  `em:PatternRoleVariety`, `em:PatternRoleVariant`; `group_node.PATTERN_ROLES` the
  four. The icon «tessere» `JSON_config/src/2D/FunctionalUnitNodeGroup.svg` (white glyph,
  the group convention), resolved by the type's name like its siblings — no
  declaration, `em_palette_icons.json` (the GraphML label prefixes) untouched;
  `test_visual_assets` no longer admits the pattern among the types without an icon.
  Mappings re-stamped, registry, generated report and docs-api regenerated; tests
  `test_pt3_tessere_ruoli_riquadro` (5).
- **The pattern's symbol in the visual rules, its role as an open vocabulary**
  (MICRO-PT2, 5 December 2026, decisions of E.D. 4 December 2026 after the report of
  MICRO-PT1). `em_visual_rules` **1.6.51**: `node_styles.FunctionalUnitNodeGroup` — it
  had no entry and every consumer fell back to `unknown` (the red question mark): a
  circle whose radius grows with the members (`pattern.radius`), the braces when open,
  the sub-patterns as circles in the circle (two levels), the border the strength of the
  source read from the members (`evidence_modifiers`: US / USD / USVs, the symbol grey
  dotted), exemplar a single border and type a double one (`role_modifiers`), content
  not known = no fill and «?» (`content_modifiers.unknown`), a unit in more patterns
  carries their number (`shared_member`); `style` stays plain hex, the veil of a closed
  bubble is `fill_from` + `fill_opacity`. `edge_style.is_in_functional_unit` (the gap
  noted under `is_in_representation_model_group`): dotted, the symbol grey. Node
  datamodel **1.6.60**: `FunctionalUnitNodeGroup.properties.pattern_role`, beside
  `scale` and by the same mechanism (a TYPE, `crm:P2_has_type` → `em:PatternRoleExemplar`
  / `em:PatternRoleType`, em.ttl **1.6.32**), but OPEN (`open: true`): a value it does
  not list is kept as written, never refused, not projected to RDF. No new class.
  `group_node.PATTERN_ROLES`, `FunctionalUnitNodeGroup(pattern_role=…)`,
  `functional_units.role_of`; the Functional Matrix answers `role` for each unit and in
  «how we know it». Mappings re-stamped, registry, generated report and docs-api
  regenerated; tests `test_pt2_pattern_simbolo_ruolo` (7).
- **The colour read moist or dry** (MICRO il colore letto umido o asciutto, 4
  December 2026, decision of E.D.: form (b) of the report «i suggerimenti, i
  vocabolari e l'interpretazione», decision 3). Node datamodel **1.6.58**: the
  PropertyNode gains `data.reading_condition`, the condition of the sample when the
  value was read — the key of a concept of the new module em-reading-condition
  (ExtendedMatrix/vocabularies, 0.1.0: `moist`, `dry`). `em_qualia_types` **1.6.22**:
  `color` declares `reading_condition` (element, scheme, values, RDF); it is the only
  quale that does today. ONE quale `color` stays: no `color_moist` / `color_dry`.
  The merger keys a property by its quale AND its condition (`color@moist`,
  `GraphMerger._qualia_key`): the moist and the dry colour of one unit are two claims,
  never merged, a new dry colour is `qualia_added` and never a `qualia_changed` of the
  moist one; a colour whose condition is not said keeps the key `color`. RDF (declared
  in the quale, read by the exporter): `<property>/reading a crmsci:S4_Observation`,
  `<unit> crmsci:O8i_was_observed_by` it, `crmsci:O16_observed_value <property>`,
  `crm:P2_has_type` the concept — the class and link of the property name
  `observation`, the condition as the type of the act; no `em:` term added, `em.ttl`
  unchanged. Mappings re-stamped, node registry, generated report and docs-api
  regenerated, version pins said out loud. Tests
  `tests/test_il_colore_letto_umido_o_asciutto.py` (7).
- **The voice is an act, the document is the exception** (MICRO la voce è un atto,
  1 December 2026, decision of E.D.). A recording made in the field (a voice command,
  a dictation; FLAC, Opus, MP3 in the bucket) is normally the GUARANTEE of the act it
  produced, on the DTC plane; it becomes a Document only by explicit promotion, when
  the sound itself is cited. **1.6.50**: E.D. confirmed the D2 mapping on 1 Dec 2026
  (the open point and the D11 alternative stay written in `_mapping_note`, as the
  reason). `em_visual_rules` **1.6.49** gives it the vocabulary,
  no node and no class: `dtc_kinds.acquisition.audio_recording` (family capture,
  `crmdig:D2_Digitization_Process` ⊂ D11 ⊂ D7 + `prov:Activity` like `photo` — to be
  confirmed by E.D., see the entry's `_mapping_note`), `dtc_kinds.device.microphone`,
  `document_content_natures.audio_object` (metadata, no glyph). Glyphs
  `20_audio_recording.svg` and `11_device_microphone.svg` → `2d_glyphs`
  `dtc:audio_recording`, `dtc:microphone` (generated). Labels in the nine languages,
  translations **1.28**. No format hierarchy (the container is on the Resource), no
  migration. `docs/dtc-profile.md`: the axes, and the third distinction «a recording
  is an act, not a document». Tests `tests/test_la_voce_e_un_atto.py` (13).
- **A stamp's `declared.as_of` is when the declaration was said** (MICRO-BK1, 27
  November 2026). `stamp.emit._declared_block` used the act's date (`by.at`); for a
  capture deposited years later (a photograph of 2015 with a licence declared
  today) the stamp said «CC-BY as of 3 July 2015». When the graph signs the
  declaration with ONE dated signature (`attributed_at`), `as_of` is that date;
  with none or two, the act's date as before. Tests `tests/test_bucket_dtc_declared.py` (2).
- **The places speak EM: `quad_par` → `quadrato`, `ambient` → `ambiente`** (MICRO
  chiavi dei luoghi, 27 November 2026, decisions of E.D.). The `level` of a place the
  pyArchInit importer writes is the key of the vocabulary em-place-level (sito, area,
  saggio, settore, quadrato, ambiente), no longer the name of the column it was read
  from. `pyarchinit_us_mapping` **1.6.8**: each place column says its `place_level` —
  `quad_par` → `quadrato` (ICCD US 2021: QUADRATO/I; the «parete» of pyArchInit's
  «Quadrato/Parete» is not a place and becomes no concept), `ambient` → `ambiente`
  (until now a room, kind functional, carried no level); area, settore, saggio
  unchanged. The column's name lives only in the translation: `unit_row.place_levels`
  / `place_columns` read the mapping (a project's own copy counts) and put each level
  back in its column; a level that is still a column's name is read as that column.
  A group that takes the importer's place (`_absorb_place`) keeps its level. The ids
  keep the column (`loc::quad_par::study::Q1`, `loc::ambient::functional::…`): they
  are the stable identity of places already published (dev143, em.json in the rooms).
  An older em.json is migrated on load (`unit_row.migrate_place_levels`, ONE warning):
  `level: quad_par` → `quadrato`, a room with no level whose id or group kind says
  `ambient` → `ambiente`; the next save writes the keys. Measured on the ten sites of
  pyArchInit's demo and mini_volterra, way back by UPDATE and into an emptied table:
  every column as on HEAD; the demo's 4 squares say `quadrato`, its 3 rooms
  `ambiente`. `responsabile_us` is the revision act, confirmed by E.D. (the mapping's
  comment no longer gives it as an open reading). Node datamodel unchanged. Tests
  `tests/sync/test_chiavi_dei_luoghi.py` (7).
- **The persons of a pyArchInit sheet are the authors of ACTS** (MICRO ruoli persone,
  27 November 2026, decisions of E.D.: first the acts, then the roles only for what is
  missing). `pyarchinit_us_mapping` **1.6.7**: `schedatore`, `direttore_us`,
  `responsabile_us` each name the act the person is the author of (`act_kind`), and
  the importer makes it — an `ActivityNodeGroup` with `data.act_kind` (scheme
  em-documentation-act), the unit `is_in_activity` of it, the act `has_author` the
  person (one shared `AuthorNode` per name), as `templates/iccd-us-2021` does:
  `schedatore` → the recording act (one per unit), `direttore_us` → the excavation act
  (shared by site, year — `anno_scavo`, its `act_start` — and director),
  `responsabile_us` → the revision act, which is what pyArchInit's own sheet calls the
  box («Responsabile rielaborazione», `gui/ui/US_USM.ui`, the printed US sheet). Until
  1.6.6 the edge went unit → person and the role was the person's description, the
  first one met: a person who was compiler of one unit and director of another was
  «compiler» everywhere. **Connections datamodel 1.6.62**: `has_author` gains
  `attributes.role` (optional, scheme em-person-role, first concept
  `sector_supervisor`) — the role of a person in an act when the act's kind does not
  say it; a mapping column with `person_role` writes it. RDF: `has_author` out of an
  act towards a person also says `crm:P14_carried_out_by`, and its role
  `crm:P14.1_in_the_role_of` on an instance of `crm:PC14_carried_out_by` (the PC
  extension of CIDOC CRM 7.1.3), the concept an `E55_Type`. The way back:
  `RowReader.persons` reads the three columns from the authors of the unit's acts
  (`unit_row.person_columns`, from the mapping, so changing a column's act or role
  there changes the way back), `MAPPED_COLUMNS` writes them. The projector no longer
  drops an edge's `attributes` when it moves the importer's edges into the site's
  graph. The generic GraphML exporter no longer draws an act (`act_kind`) as a box
  around its units; GraphML does not carry the acts, so the persons are not in it
  (until now each unit drew its authors as paradata). Measured on the ten sites of
  pyArchInit's demo and on mini_volterra, way back into an emptied table: the three
  columns equal to the source on every row (dev143: 39 / 51 / 51 rows lost per demo
  site); every other column as on HEAD. An older file's direct `has_author` unit →
  person is not converted: which column a person came from is not in it. Mappings
  re-stamped, generated report and docs-api regenerated, version pins said out loud;
  tests `tests/sync/test_ruoli_persone.py` (10).
- **pyArchInit, the sequel: `source_code` for every unit, `quad_par` a place, CON
  the continuity node, the relation on both rows, the epoch's own fields** (MICRO
  pyArchInit seguito, 27 November 2026, decisions of E.D.). **Node datamodel 1.6.57**:
  the description of `source_code` is widened — the code a unit came in with whenever
  it is not the EM code of its class (localized SU / SE / UE / ΣΜ / ΤΣΜ, a code with no
  class such as VA, pyArchInit's own CON), what goes back as `unita_tipo`; no new
  element. **`quad_par`** is a place: the shipped `pyarchinit_us_mapping` (1.6.6) maps
  it to a `LocationNodeGroup` of kind study and level `quad_par`, the projector no
  longer writes it on the unit, `RowReader` reads it from `is_in_location`,
  `MAPPED_COLUMNS` writes it back, and an older em.json's `data.quad_par` becomes the
  place on load — a unit's data is `node_uuid` only (measured on the demo: 4 places
  Q1–Q4, 51 edges). **CON**: a pyArchInit CON row is a `ContinuityNode` (EM code BR,
  unchanged) with `source_code` CON, given back as CON (`unit_row.keeps_source_code`,
  `NOT_EM_CODES`). **Rapporti**: ONE edge per relation in the graph — the projector
  reads a reverse voice (Coperto da, Tagliato da, `<`…) as its canonical edge swapped,
  and a symmetric one said from both rows once (the demo site had 81 physical
  relations twice, `overlies` + `is_overlain_by`); `serialize_rapporti_from_edges(...,
  inverse=True)` (used by `GraphIngestor`) writes each relation on the target row too,
  with the reverse voice (`inverse_rapporti_label`), said in the row's language (its
  own voice, else its row's / site's language — `rapporti_language`, `voice_in_language`
  — else the language its localized code says). A relation the DB says on one row only
  is not added to the other row of an existing row (mini_volterra unchanged). Measured
  on the ten sites of pyArchInit's demo, way back over the same rows: rapporti equal on
  all 51 rows of each site (dev143: 9 to 47 rows differed per site — the `<` / `<<`
  voices of the target rows were lost). `strip_us_prefix` reads UEM, USZ, ΣΜ, ΤΣΜ
  (`1.UEM6` was read «M6», `1.ΣΜ2` not read). **Epochs**: the periodizzazione row is in
  the EpochNode's own fields — `cron_iniziale` / `cron_finale` its `start_time` /
  `end_time`, `descrizione` its `name`, `datazione_estesa` its `description` (P3, read
  from the column, which the projector did not read before); only `periodo` / `fase`,
  the technical key, stay in its data. `unit_row.epoch_columns` reads the row back
  (GraphIngestor's missing-epoch INSERT, the GraphML writer); an older file's
  `cron_*` / `datazione_estesa` in data are read into the fields on load
  (`unit_row.migrate_legacy_epoch_fields`, ONE warning). The AI03 GraphML baseline of
  mini_volterra is regenerated (it predates the rapporti of mini_volterra as edges).
  Mappings re-stamped, node registry and generated report regenerated, version pins
  said out loud; tests `tests/sync/test_pyarchinit_seguito.py` (11).
- **The fields of a pyArchInit US sheet are nodes and edges, not `node.data`; the
  epoch is not copied by number** (MICRO pyArchInit campi in nodi, 27 November 2026;
  #40). E.D.'s rule: a unit's data keeps only the technical key (`node_uuid`). The
  projector (`GraphProjector`) no longer copies sito, area, settore, saggio, ambient,
  unita_tipo, documentazione, d_stratigrafica, d_interpretativa, attivita, struttura,
  periodo / fase, rapporti, datazione_estesa and us onto the unit (measured on
  pyArchInit's demo: 18 such keys on 45 units, in every em.json); the graph already
  said them, or now does: the **class** is the row's `unita_tipo` (a USVs row is a
  `StructuralVirtualStratigraphicUnit`, SF a `SpecialFindUnit`, CON a `ContinuityNode`,
  DOC / Combinar / Extractor / property their paradata classes — every row but the two
  voids came in as a `StratigraphicUnit`), a localized or unknown code kept as
  `source_code` (SU, SE, UE…); the places `is_in_location`; the documents
  `has_documentation` (a DOC row's file is the document's own `url`, never a second
  document); the epochs; the properties; the description. New module
  `s3dgraphy.unit_row` (no SQL): `RowReader.columns()` reads a unit's us_table row from
  the graph, `row_code()` its `unita_tipo`. `GraphIngestor` writes the rows from it —
  `MAPPED_COLUMNS` gains settore, saggio, ambient, doc_usv, periodo_finale,
  fase_finale (only where us_table has them); the documents the importer GENERATES
  (checklist, file, GIS layer) and other non-units (a `ResourceNode`) are no longer
  written as rows (130 rows «Fotografie» / «zioni» on the demo), nor into `rapporti`;
  `rapporti` compared as relations (the casing and the language of the voice no longer
  rewrite a row; a changed row keeps its language, read from the row). The GraphML
  writer reads the same. **#40**: a row finds its node by the UNIQUE key of us_table
  (`PyArchInitImporter.row_index`), never by number: `has_first_epoch` /
  `survive_in_epoch` only from the unit's own row; a rapporto whose number names
  several units is chosen by the relation's family (`>>` / `<<` towards a paradata
  node, physical / temporal towards a stratigraphic one), and what is still ambiguous
  is said (`GraphProjector.warnings`) and not linked. A paradata row gets no edge the
  connections datamodel does not allow it (`has_property`, `survive_in_epoch`,
  `has_documentation` out of a combiner…): said in the importer's warnings instead of
  degrading to `generic_connection`. **Old files**: an em.json with these fields in a
  unit's data opens with them as nodes and edges (`unit_row.migrate_legacy_row_fields`,
  in the em.json loader, ONE warning). `strip_us_prefix` reads the paradata names of the
  1.6 template (`1.Combinar900` → `900`). No datamodel change. Tests
  `test_pyarchinit_row_in_nodes` (10); the tests that read the copied fields read the
  graph. Two tests red on HEAD are green (`test_round_trip`, the paradata collisions).
- **A point taken on a Gaussian splat says how; the splat files at the door**
  (MICRO-PX7, 27 November 2026). `proxy_from_points` (and `api.proxy_from_points`)
  take a point's `attributes`: more attributes of its extractor — EMStudio's
  `pick_rule` `splat_alpha_isosurface` and `pick_opacity` (0.5) for a point read on a
  Gaussian splat (the first place along the ray where a splat's alpha reaches the
  threshold) — never overwriting what the library writes (`point_type`, `purpose`,
  `x`/`y`/`z`, `read_from`); a point without them is written as before. No new type,
  no datamodel change: a proposal for a controlled term in EMStudio's report.
  `door.kind_of`: `.spz`, `.sog`, `.rad`, `.lcc2` and a SOG `lod-meta.json` are models
  (EMStudio's `door.ts`, the same answer, `check-door.mjs` parity). Tests
  `test_proxy_px7` (3).
- **The areal drawn on a model: one extractor of the whole surface, its place the
  contour** (MICRO-PX3, 23 November 2026). `proxy_from_points` (and
  `api.proxy_from_points`) take `document_reading` for the extractor of the whole proxy
  (with `document_id`): its `point_type` (`proxy` by default), attributes added to EM
  Tools' (`source_rm`, the area, the border, the triangles, the offset…; never
  `point_type` nor `purpose`) and the PLACE of the reading — the contour as an
  `AnnotationRegion` `surface` (`place_reading`, `is_on_resource` the model). It is EM
  Tools' Surface Areale full chain (`surface_areale/postprocess.link_areale_to_graph`,
  experimental features: ONE extractor, purpose «3D drawing on surface», the property
  reaching it directly) in the form EM Tools' `empkg.areale_from_graph` reads to make
  the areal again in Blender. Written by EMStudio's «Annotate surface». A reading
  without the proxy's document, or vertices that are not `[x, y, z]`, write nothing. No
  datamodel change. Tests `test_proxy_px3` (8).
- **The proxy's document and the annotation of its extractors; the semantic shape**
  (MICRO-PX1c, 23 November 2026). `proxy_from_points` (and `api.proxy_from_points`)
  take a point's `description` — the annotation written at the click («quota
  492,13») — as its extractor's own description (the datamodel's P3_has_note, no new
  field), and `document_id`: the document the proxy as a whole is extracted from (EM
  Tools' anchor, step 1) — one extractor `point_type` `proxy` when no point reads it;
  with no point at all the property reaches it directly, no combiner (points keep EM
  Tools' rule, a combiner always). `em_qualia_types` 1.6.21: `proxy_status` gains the
  value `to_refine` — a proxy drawn as a SEMANTIC SHAPE without a document, to refine
  elsewhere; declared by the tool that draws it, never read (64 of the 65 proxies of
  TempluMare v11 name no document). `proxy_status`: `TO_REFINE`, `status` says
  `to_refine` for a drawn unit so declared, `to_draw` lists them apart (`to_refine`),
  no `declared_but_drawn` hint for them. em.ttl 1.6.31 `em:ProxyToRefine` (the node
  datamodel's CRMem reference follows; the node datamodel's own version does not
  change); translations 1.27 (`value_to_refine`, EN + IT). Core concepts, generated
  report; version pins said out loud. Tests `test_proxy_px1c` (9).
- **One chain for a proxy drawn from points: `proxy_from_points`** (MICRO-PX1,
  23 November 2026). New `s3dgraphy.geometry.proxy_points` and `api.proxy_from_points`:
  the paradata EM Tools' Proxy Box Creator writes (`create_enhanced.py`), now written
  in one place so EMStudio's «Wall from plan» and EM Tools produce the same graph —
  one extractor per point, `extracted_from` the document the point fell on (several
  documents: the hybrid case), with EM Tools' `point_type`, `x`/`y`/`z` (Blender's
  frame), `purpose`, `read_from`; the place of the reading (`place_reading`, an
  AnnotationRegion point on the model) when the point brings `coords`; a combiner
  `C.<highest + 1>` (EM Tools' rule, `next_combiner_name`); the unit's «Proxy
  Geometry» (`proxy_geometry`) reused or made; the unit's `<US>_PD` group reused or
  made, the unit's activity mirrored on it; nothing written when the unit, a document
  or a coordinate is wrong. Where EM Tools differs, em.json 1.6 wins: no cloned
  document «instance» (the instance is the view of the paradata group), descriptions
  on the nodes only. No datamodel change. Tests `test_proxy_points_px1` (10).
- **«Without number»: block only the declared unit, warn for a name without digits**
  (MICRO-LG13, 23 November 2026, correction of E.D. to choice 5 of LG11).
  `serialize_rapporti_from_edges` and `GraphIngestor.populate_list` keep out of
  pyArchInit only a unit declared `data.unnumbered` (`unnumbered_target`,
  `report["unnumbered"]`, `IngestResult.unnumbered` as before). A name with no digit
  (the StratiMiner units of Porta Nord, `X_TOPSOIL`…) travels with its name, as in
  pyArchInit's own code, and keeps only the warning of `diagnostics.unnumbered_hints`
  / `api.validate` («[unnumbered] … assign one»). Porta Nord: 0 rapporti left out for
  this reason (18 in LG11), 19 warnings. No datamodel change. Tests
  `test_unnumbered_only_declared_lg13` (2, one on Porta Nord); the LG11 tests that
  fixed the block by name follow, with the reason.
- **The proxy not drawn yet: a placeholder for source-based modeling** (MICRO-LG12,
  23 November 2026, decisions of E.D.). `em_qualia_types` 1.6.20:
  `property_names.proxy_status` — the state of the proxy of a unit that has none
  (`not_yet_drawn` · `not_drawn_by_choice` · `drawable`; `drawn` read from the graph,
  never declared), its candidate sources' strengths, scope note, RDF block. Node
  datamodel 1.6.56: PropertyNode `data.placeholder` (the shape in words), ExtractorNode
  `data.source_strength` (certain · probable · to_verify: a CANDIDATE SOURCE) and
  `data.source_model`. em.ttl 1.6.30: `em:ProxyDrawn`, `em:ProxyNotYetDrawn`,
  `em:ProxyNotDrawnByChoice`, `em:ProxyDrawable`; the property leaves as a
  `crm:E13_Attribute_Assignment` (`crm:P140i_was_attributed_by`). Translations 1.26
  (EN + IT; `datamodel_i18n` collects the strengths as `strength_<key>`). New
  `s3dgraphy.proxy_status`: `has_proxy`, `status` (the extractors read directly or
  through a combiner), `to_draw` (the drawable first, by the strength of the sources),
  `hints` (`declared_but_drawn`, `unlinked_file`), `declare`, `add_source`,
  `accept_proposal`, `scout_deterministic` (the documents the unit's extractors cite,
  the models of its epochs whose footprint meets its neighbours'), the AI scouting's
  `ai_context` / `build_ai_prompt` / `parse_ai_reply` / `echo_reply`. Mappings
  re-stamped, node registry and generated report regenerated, version pins said out
  loud; tests `test_proxy_status_lg12` (12, one on the Templu dataset).
- **Units without a number; a negative unit in a functional unit; every edge
  without a voice is not a rapporto** (MICRO-LG11, 23 November 2026, decisions
  of E.D.). Node datamodel 1.6.55: StratigraphicNode `data.unnumbered` — a unit
  recognised and recorded whose number nobody has assigned yet; NO number is
  ever invented, a person assigns it (label «Without number» / «Senza numero»,
  translations 1.25, new section `node_elements`, `datamodel_i18n.node_element_label`).
  `s3dgraphy.rapporti`: `is_declared_unnumbered`, `us_number_of` (None when the
  unit has no number — declared, or a name with no digit: never a «number» made
  of words out of `strip_us_prefix`), `is_unnumbered_unit` (not the continuity
  node, not the paradata); `serialize_rapporti_from_edges` leaves out the
  rapporti towards such a unit (counted `unnumbered_target`, named in
  `report["unnumbered"]`); `GraphIngestor.populate_list` does not write it in
  `us_table` (`IngestResult.unnumbered`). `diagnostics.unnumbered_hints` and
  `api.validate` warn «[unnumbered] … has no number: assign one».
  `NON_RAPPORTI_EDGE_TYPES` now also names every edge of the connections
  datamodel with no voice in pyArchInit (`changed_from` / `changed_to`,
  `contrasts_with`, `is_in_activity`, `has_author`…, derived from the datamodel):
  pyArchInit's `em_native_import` consults it before `select_rapporti_label`, so
  it no longer writes `[None, …]`; `rapporti_edge_types()` unchanged.
  Connections 1.6.61: `is_in_functional_unit` admits `NegativeStratigraphicUnit`
  — the cut can be the act that founds a function; a functional unit with one
  negative member, or none, is legitimate (scope_note). Mappings re-stamped,
  version pins said out loud; tests `test_lg11_terra_numerata` (10),
  `tests/sync/test_unnumbered_lg11` (1).
- **The layer that obliterates is not inside the functional unit it
  obliterates** (MICRO-LG8, 22 November 2026, rule of E.D.). `s3dgraphy.obliteration`:
  the rule of MICRO-LG6 «an inherited window does not reach a member that comes
  into being at or after its start» is gone — the obliteration of a container
  reaches every member alive in the window, from the member's own start;
  `not_reached` stays in the diary, always empty. In its place a hint of
  coherence, `obliteration_hints` kind `obliterating_member`: a member of a
  functional unit that covers (`overlies` / `fills`, and the reverse) other
  members of the same unit and comes into being while that unit (or a functional
  unit containing it) is declared obliterated — «the layer that obliterates is
  inside the unit it obliterates: remove it?», never corrected (`unit`,
  `container`, `covers`, `edges`, `state`, `property_ids`, `start`, `end`); the
  wall built on its foundation before the obliteration is not one. em_qualia_types
  1.6.19 (`property_names.obliteration`: description, scope_note, _hints_note),
  translations 1.24 (EN + IT). Tests: `test_obliteration_lg8` (7); LG6 / LG7 tests
  follow, each with the reason.
- **Time stays time towards pyArchInit; the phrase of is_after; the observation
  in a campaign** (MICRO-LG7, 22 November 2026, decisions of E.D.).
  `s3dgraphy.rapporti`: `is_after` / `is_before` go out as `>` / `<` for every
  pair of units (no more «Copre» between two US, read back as `overlies`); an
  explicit physical relation keeps its voice for every pair (USV, SF, USD:
  until then `>>`); `>>` / `<<` only for the paradata chain
  (`PARADATA_RAPPORTI_EDGE_TYPES`); a WHITE list (`rapporti_edge_types`), what
  is left out counted (`serialize_rapporti_from_edges(report=)`), never a raw
  edge name; `select_rapporti_label` returns `None` for what is no rapporto;
  `_source_rapporti_label` anchors only on a voice of the SAME relation;
  `parse_rapporti(skipped=)` reports the voices it cannot read. The yEd
  pipeline reads the line style (a plain line is `is_after`, never `overlies`);
  the GraphML d13 fallback drops only the physical relations (the body's
  `has_same_time` and `is_after` stay) and the GraphML exporter draws
  `has_same_time` as a double line. New `s3dgraphy.rapporti_check`
  (`python -m s3dgraphy.rapporti_check --db … --graph …`): read-only, lists the
  «Copre» of an export that were an `is_after`. Connections datamodel 1.6.60:
  `is_after.ui_phrase` «later than» / «earlier than» (IT «posteriore a» /
  «anteriore a»; translations 1.23). New `property_names.observation`
  (em_qualia_types 1.6.18) and `s3dgraphy.observation`: «observed in the
  campaign X, year Y» is a dated PropertyNode with its paradata, independent of
  the epochs, ALWAYS a lower bound of the end (a BR before it:
  `[chronology window]`); the xlsx importer writes it instead of the
  `survive_in_epoch` of MICRO-LG3, the em.json loader migrates the old edges.
  RDF: `crmsci:S4_Observation`.
- **From the visibility to the obliteration** (MICRO-LG6, 22 November 2026,
  decisions of E.D.). The property name `visibility` becomes `obliteration`
  (em_qualia_types 1.6.17): what was part of the perceivable configuration of
  its time stops being so while it goes on existing; a property that normally
  is not there — its ABSENCE says nothing (never «in view»). Values
  `obliterated` · `partially_obliterated`; a DOUBTFUL start
  (`data.valid_from_doubtful`, node datamodel 1.6.54: inside an epoch, not
  before a year, not known). New `s3dgraphy.obliteration`
  (`obliteration_windows`, `obliteration`, `horizon_obliteration`,
  `perceivable_units`, `obliteration_conflicts`, `obliteration_hints`,
  `migrate_visibility`): the propagation of LG5 stays (a member born at or
  after the window's start is not reached); NO STATE DERIVED FROM THE
  STRATIGRAPHY — the physical cover is a hint of coherence only.
  `functional_units.presence`: `members_obliterated` /
  `members_not_obliterated` (the `members_visible` / `members_buried` keys are
  gone); `coherence`: `obliteration_conflicts`, `obliteration_hints`.
  `functional_cube` items: `obliteration` (and a deprecated `visibility`).
  em.ttl 1.6.29: `em:Obliterated`, `em:PartiallyObliterated`;
  `em:Visibility*` deprecated. Translations 1.22. The em.json loader migrates
  the old `visibility` properties with a warning; `s3dgraphy.visibility` keeps
  deprecated aliases. Mappings re-stamped; tests/test_obliteration_lg6.py.
- **The visibility in the Inspector with propagation; time and stratigraphy do
  not mix; what still exists stays** (MICRO-LG5, 22 November 2026, decisions of
  E.D.). `s3dgraphy.visibility`: `covering=` takes physical relations only
  (`check_covering`: `is_after`, `is_before`, `has_same_time`, `changed_from`
  raise `ValueError`), and a unit with only temporal relations has no
  stratigraphic relation (derived visibility undetermined). PROPAGATION: a
  window declared on a container — a functional unit (and its parents), an
  activity, a time branch, an epoch the unit lives in — is INHERITED by its
  members with its origin and paradata (`containers_of`, `inherited_windows`;
  every window says `level` own · inherited · derived and `inherited_from`);
  declared on the unit > nearest container > derived; `inherited_overlap`
  conflict. `Graph.chronology`: a real unit still existing (no BR, no end
  written) takes no TAQ — its end stays open, a `[chronology still existing]`
  warning instead (the LG4 correction of `functional_units.life` now in the
  chronology: exports, `CALCUL_END_T`, the Matrix lanes). Connections 1.6.59
  (`has_property` from ActivityNodeGroup, TimeBranchNodeGroup), qualia 1.6.16
  (visibility: propagation, `_covering_note`), translations 1.21. Mappings
  re-stamped; tests/test_visibility_lg5.py.
- **The visibility in time — a unit can exist and be buried** (MICRO-LG4, 22
  November 2026, decision of E.D.). New property name `visibility`
  (em_qualia_types 1.6.15): a DATED property of a unit, `exposed` · `buried` ·
  `partially_exposed`, with definition, scope note (not the life, not the
  conservation) and narrative, EN + IT (translations 1.20). Node datamodel
  1.6.53: PropertyNode `data.valid_from_latest` / `valid_to_earliest` (the
  scissor of an absolute end) and `data.valid_from_epoch` / `valid_to_epoch`
  (an end anchored to an epoch: the reference, never the dates). em.ttl 1.6.28:
  `em:VisibilityExposed`, `em:VisibilityBuried`, `em:VisibilityPartiallyExposed`;
  the RDF exporter writes the property as a `crm:E3_Condition_State` of its
  unit (`crm:P44_has_condition`, `P2_has_type`, `P4_has_time-span` — the
  period's own time-span for a window of one whole epoch, `P86_falls_within`
  for the epochs of a window across epochs). New `s3dgraphy.visibility`:
  `visibility_windows` (the diary: declared absolute > by epoch > derived from
  `overlies` / `fills`, contiguous windows merged, conflicts reported),
  `visibility(graph, unit, horizon)`, `horizon_visibility` / `visible_units`
  (what the representation model of an horizon shows), `visibility_conflicts`.
  `functional_units.presence` counts the members in view and buried;
  `coherence` lists the visibility conflicts. `functional_units.life`: a real
  unit still existing (no BR) has an open end even when the sequence gives it a
  TAQ (the foundations below the USV/s of their elevation live on).
- **Two corrections to MICRO-LG3** (MICRO-LG3b, 22 November 2026, decisions of
  E.D.). Connections 1.6.58: `abuts` is POSTERIORITY, not contemporaneity —
  `implies: {edge: "is_after", source_is_more_recent: true}` (the unit that
  abuts is more recent; `is_abutted_by` the opposite), new `scope_note`;
  `same_time_edges()` is now `bonded_to`, `equals` and their older spellings.
  The readers take it from the datamodel: `derive_relative_chronology` (and the
  table importers, the GraphML exporter) derive an `is_after` from an `abuts`
  instead of a `has_same_time`; `Graph.chronology` gives the abutting unit the
  TPQ of the one it leans against and never the other way. The
  `UnifiedXLSXImporter` rule `observed_in_campaign` is restricted to the
  documentary units (USD, serUSD: a window of dating) and to the real units
  closed by a BR (a lower bound of the disappearance); a US, SF, RSF with no BR
  gets nothing (its life already runs to today). The edge now carries
  `attributes.year`; `Graph.chronology` reads an observation as a window of
  that year, also for a unit with a birth, and a BR earlier than it is a
  `[chronology window]` warning. No instance node, as a rule: the membership
  already creates the presence (docstring of `functional_units.instances`,
  manual «Instance Chains»).
- **The life of the units** (MICRO-LG3, 22 November 2026; E.D.: «il
  frammento in situ è la stessa US dall'antichità a oggi»). A REAL unit with
  no continuity is still existing and REACHES TODAY: its end is OPEN (None,
  `end_kind` `open`, resolver `bound: "open"`) — never again the limit of the
  latest epoch of the graph (the Porta Nord walls «ended» with the 2015
  campaign). An undated continuity that is one act with the cut removing the
  unit takes the cut's date (`unit_life.removal_cut_of`); a cut alone closes
  nothing. A real unit is born only in its first epoch: a survival is a
  WINDOW of life (`Graph.chronology` → `windows`, `start_latest`,
  `end_earliest`, `[chronology window]` warnings), and so is a membership in a
  dated functional unit. The TPQ walks contemporaries (`has_same_time` and
  what implies it: `bonded_to`, `abuts`, `equals`) both ways. The
  `UnifiedXLSXImporter` marks a real unit described in an analytical report of
  year Y as `survive_in_epoch` the narrowest epoch containing Y
  (`attributes.rule = observed_in_campaign`, `document`). `declared_life` of a
  functional unit: start from its first epochs only, an epoch without end
  makes the end open. New `functional_units.instances` (life of the unit ∩
  declared life, used by `presence` and `coherence`) and
  `changed_from_to_review` (a proposal for old graphs). Connections 1.6.57:
  `changed_from` between stratigraphic units says a DISPLACEMENT in space —
  description and new `scope_note`, translated (translations 1.19,
  `edge_text`). tests/test_unit_life_lg3.py 15.
- **The functional unit in time, and the Landscape Matrix of Sarmizegetusa**
  (MICRO-LG2, 21 November 2026; §14–15 of the brain note
  landscape-graph-semantica, E.D. 20–21 Nov). Node datamodel 1.6.52: a
  `FunctionalUnitNodeGroup` is an IDENTITY whose life is DECLARED
  (`has_first_epoch` / `survive_in_epoch`, absolute dates with their
  paradata), never derived from its members — «has NO epoch of its own» is
  withdrawn; new node element `scale` (territory, complex, building, room,
  component — `crm:P2_has_type` → `em:FunctionalScale*`, em.ttl 1.6.27);
  `PropertyNode.data.valid_from` / `valid_to`, a DATED property (the `use` of
  a unit, its `phase`: em_qualia_types 1.6.14 property names). Connections
  1.6.56: `has_property`, `is_in_location` (source), `changed_from`,
  `is_after`, `has_same_time` widened to the FU; `changed_from` carries
  `attributes.change_type = transformation` (with `transformation_kind`,
  `note`) and, between two FUs, leaves for RDF also as a
  `crm:E81_Transformation` minted from the edge (`P124_transformed` the
  former, `P123_resulted_in` the latter; `mapping.projection_when_attribute`),
  read back onto the edge by the importer; new edge `is_observed_in` (US, SF,
  USD → UT; reverse `observes`; `crm:P46i_forms_part_of`, to be checked with
  Felicetti), EN + IT, the other languages as drafts (translations 1.18). New
  `s3dgraphy.functional_units`: `declared_life`, `members` / `children` /
  `handles`, `transformations`, `uses`, `coherence` (member alive in its
  unit, child inside its parent, coverage per epoch: the units alive and read
  by nobody — a measure), `presence` (the E93 slice on an horizon: interval,
  members alive, LOD0 footprint as the union of their footprints, evidence
  stratigraphic / documentary / reconstructive / symbol). `landscape_matrix`
  adds a row per HANDLE (the highest FU) of the landscape graph and of every
  graph read with it. New `importer.landscape_matrix_csv` and
  `scripts/import_landscape_matrix.py`: the Landscape Matrix table → a
  landscape em.json (one site per `sito_id`, one FU per identity, phases
  folded into one FU as dated `phase` properties, chains from `ingresso_da`
  + `tipo_cambio`, UT rows as topographic units, alternative readings marked;
  no invented date: what is missing is kept as text and listed). Mappings
  re-stamped, node registry, translations, generated report and
  docs-api types regenerated, version pins moved; `tests/test_functional_units_lg2.py`.
- **`import em`, and the EMStudio Python API site** (MICRO-API01, 19 November
  2026). A top-level package `em` (`src/em/__init__.py`) puts
  `s3dgraphy.em` under its short name — the same module object, so one host,
  one set of listeners: `import em` as `import bpy`, and `python -m em run`
  as `python -m s3dgraphy.em run` (whose imports are now absolute, so
  `-m em` does not load a second copy). `docs-api/`: a Sphinx site of its own
  («EMStudio Python API», theme and brand of the EMStudio manual, Italian
  catalogue), written pages (Quickstart, overview, plugins and slots, best
  practice, gotchas, change log) and a reference generated from the code:
  autodoc of every `em` module, `docs-api/_tools/gen_types.py` (a page per
  node and edge type, from the datamodels), `gen_slots.py` (the slots),
  `gen_commands.py` (every EMStudio command `em.app.commands.run` reaches,
  from EMStudio's menu table, keymap and i18n). Every public name of `em`
  has a docstring (52 with runnable examples); `tests/test_em_docstrings.py`
  fails when one is missing and runs the examples as doctests;
  `tests/test_import_em.py`, `tests/test_docs_api.py` (the Quickstart's
  examples on a copy of Templu Mare). `em.API_VERSION` unchanged.
- **`space.layer@1`: a layer of the Space a plugin describes** (MICRO-GEO11,
  row G10 of the geophysics plan, decision G-2, 19 November 2026).
  `s3dgraphy.extensions.slots`: `space.layer@1` known (`PHASE2`) and drawn
  (`DRAWN2`), a slot that only shows (`READ_ONLY_SLOTS`: `writes = false`, a
  write refused like a section's) and a command slot; the command says
  `layer = "raster_stack"` (`LAYER_KINDS`), else the validator's error
  `code_layer_kind` (EN + IT, a problem of the code alone) and the loader
  turns that entry off (`why: layer`). `em.plugins`: `CommandDecl.layer`
  (in `as_dict` only for a layer), `layers()`, and `shape("space.layer@1",
  value)` — the one description a host draws: `{kind, id, name, frame
  {epsg, origin [E, N] doubles | null, rotation, local}, ground {flat |
  surface, z, surface}, items [{id, label, image, stamp, extent,
  orientation, depth_top, depth_bottom, line}], display {all | one | up_to,
  index}, opacity}`; a picture is a path INSIDE the plugin's data folder (a
  plane naming one elsewhere — absolute, `..`, a drive, a scheme — is
  dropped), `image` null when it is not on this machine; over 60 horizontal
  planes `all` becomes `one`; at most 16 layers of 2000 planes.
  `em.API_VERSION` unchanged. `tests/test_em_plugins_phase2.py` +3.
- **A plugin's refusal keeps its two languages** (MICRO-GEO10, row G9 of the
  geophysics plan, T-6 of PL20, 19 November 2026). `em.plugins.invoke`: when
  a command's handler raises an `em.EmError`, the `messages` of the result
  carry the error's own EN and IT inside «… did not succeed: …» / «… non è
  riuscito: …» (before, both sentences held `str(exc)`, in the host's
  language only); `result.message` is the EN one. `em.API_VERSION`
  unchanged. `tests/test_em_plugins.py` +1.
- **`door.reader@2`: a folder, a claim, a panel** (MICRO-GEO09, row G8 of
  the geophysics plan, 19 November 2026). `s3dgraphy.extensions.slots`:
  `door.reader` goes to version 2 (a host of `@1` turns an `@2` entry off).
  A reader may say `folders = true` (it reads a FOLDER: a stack of slices),
  `claims = [".tif", …]` (extensions the host already reads: never taken,
  offered as «Read as: …» beside the host's own reading) and `panel = "<id>"`
  (a panel of the same plugin the door opens with the path, where the person
  says what the files do not, instead of reading straight away); `accept`
  keeps its meaning. `reader_version`; 7 problem codes EN + IT
  (`code_reader_claims`, `_folders`, `_nothing`, `_both`, `_panel`, `_path`,
  `_v2_field`). `em.plugins`: `CommandDecl.claims/folders/panel/path_slot`
  (in `as_dict`, so the page has them), `readers_for(path, is_dir=None, *,
  claimed=False)` — a folder → the readers of folders; a file → those that
  accept it, or with `claimed=True` those that only claim it. `em.API_VERSION`
  unchanged (the slot's version moves, not the API). No datamodel change.
- **The slots of phase 2** (MICRO-PL25, row X5 of the extensions plan,
  19 November 2026). `s3dgraphy.extensions.slots`: `DRAWN2` — the five slots
  of phase 2 a host now draws are `ok`: `inspector.section@1` (a section of
  the Inspector for a type of node, `when` read on the inspected node;
  `buttons` = command ids of the same plugin), `tabular.column@1` (a
  computed column of a sheet, `view` = Units, Epochs, Documents, Claims,
  Authors), `statusbar@1` (one line of text), `space.tool@1` (`primitive` =
  point, line, polyline, surface; `icon` = one or two characters of text; the
  host fills a slot of the new kind `geometry` = {primitive, vertices, on,
  frame} with what the person placed) and `panel@1`, the declarative panels
  `[[code.panels]]` (id, label, `place` = right, left, below, window, `when`,
  at most 40 `fields` of kind number, text, choice, node, check, value,
  button; a value and a button name a command of the plugin; nothing of the
  plugin runs in the page). The slots that SHOW a value only read
  (`READ_ONLY_SLOTS`, `default_writes`): a command there is `writes = false`
  unless it says otherwise, and one that says `writes = true` is refused by
  the validator. Slot kind `bool` too. The other slots of phase 2 (palette,
  keymap, workspace, context.outliner, context.edge) stay `phase2`.
  `check_panels`; 20 problem codes of the code alone (EN + IT).
  `em.plugins`: `CommandDecl.primitive/icon/buttons/view`, `PanelDecl`,
  `read_panels` (a value or a button with no label says its command's),
  `Plugin.panels`, `panels()`, `tools()`; `describe()` carries them and the
  slots table `drawn2`; `compute(items)` runs many read-only commands at once
  through the contract (a command that writes refused before it runs —
  `compute_writes` —, one that tries refused by the seam, one that fails never
  stops the others, at most 64) and `shape(slot, value)` gives each the form
  its slot draws: rows `[{label, value}]` (a section, a panel's value), `{id:
  text}` (a column), one line (the status bar), `{en, it}` read in the page's
  language. No datamodel change; `em.API_VERSION` unchanged (the slots carry
  their own versions, SPEC-plugin §14.7).
- **The trust from disk: the plugins' development folder** (MICRO-PL18,
  row W15a of the extensions plan, 19 November 2026). New
  `s3dgraphy.extensions.dev`: `plugins_dev_dir` — `dev_dir()`,
  `set_dev_dir(path|None)` (this machine's setting in
  `~/.s3dgraphy/plugins/dev.json`, `S3DGRAPHY_PLUGINS_DEV_DIR` wins; a path
  that is not a folder refused, `dev_dir_missing`), `dev_code(host)` (every
  sub-folder with an `em-extension.toml` that has `[code]`, read and validated
  each time; two with the same id: the first, the other said),
  `describe_dev`. `em.plugins.sync(host, dev=True)` loads them WHERE THEY ARE —
  not installed, no archive hash, no trust question; the host says when
  (EMStudio: «Funzioni sperimentali») — with source `dev`, `verified: false`
  (in the descriptor's vendor, so in the DTC of their acts); a development
  copy that does not validate is refused with the validator's words; one that
  has the id of an installed plugin hides it while it is there, and says so
  (`dev_hides_installed`, in `Plugin.notes`); `dev=False` unloads them and
  forgets their modules. `em.plugins.reload(id, host)` reads a development
  plugin again (its modules out of `sys.modules`); an installed one is never
  reloaded. A mixed package in development reads its data from the folder
  (`ctx.package`). Binary wheels of a development copy unpack into
  `~/.s3dgraphy/plugins/.dev-wheels/<id>/`, never into the developer's folder.
  `em.extensions.dev_dir()`, `set_dev_dir()`, `dev()`. Five problem codes
  (EN + IT). No datamodel change; `em.API_VERSION` unchanged (nothing new for
  a plugin to call).
- **The plugins loaded from disk, and the slots of phase 1** (MICRO-PL17,
  row W14 of the extensions plan, 18 November 2026). New `s3dgraphy.em.plugins`:
  `sync(host)` loads the code active for a host in `enabled.json` (W21) —
  checks first (the folder, `em_api_min`/`max` against `em.API_VERSION`, the
  wheels' Python, the descriptor, a module that would hide one of the
  program's; another version of a loaded module asks for a restart), then the
  folder and its wheels on `sys.path`, the module imported, `setup(ctx)`:
  `ctx.command` wires a DECLARED command, `ctx.on` listens to every document,
  `ctx.expose` reaches the console (`em.ext`), `ctx.file` is an exporter's
  answer, `ctx.package` the data of the same envelope (`None` for a pure
  plugin), `ctx.data_dir` the plugin's own state. A command is a contract
  `Descriptor` (`invoke`: the four refusals, in EN and IT); inside it
  `em.write` writes AS THE PLUGIN (its declared capabilities are the seam's)
  and a command declared `writes = false` cannot write. `run_checks` (check@1),
  `readers_for` (door.reader@1), `describe`, `unload` (teardown, listeners
  off). New `s3dgraphy.extensions.slots`: the slots of phase 1 and 2 with their
  versions and `when`'s closed grammar; the validator checks
  `[[code.commands]]` and `[code.descriptor]` (code problems only: the data
  stay). `em.events`: `document-saved`, the plugins' listeners (`on_owned`,
  `off_owner`) and `scope` for a host's sessions; `write.submit` gives a proof
  to a host with `proved`. `em.API_VERSION` 1.1.0. `.install.json` keeps
  `em_api_min`/`max`. No datamodel change.
- **`em`, the scripting API** (MICRO-PL14-API-EM, row W11 of the extensions
  plan, 18 November 2026). New package **`s3dgraphy.em`** (`from s3dgraphy
  import em`), the same in EMStudio, EM Tools and a script: `em.graph`
  (read-only views — a node by id or by its only name, never the first of
  two; `nodes(type=, where={quale: value or concept})`, `edges`, properties
  with their term, the core's `chronology`; `raw` warns that changing it
  writes nothing), `em.vocab` (a concept of the installed vocabularies with
  its labels, through verified alignments when the language is missing;
  `search`), `em.profiles` (the document's packages, `extractor_type(...)`
  with its geometry, `landmark_set`), `em.extensions` (preview, validate,
  install / update / remove by parts, enable / disable / active, build — from
  disk), `em.on` (the five events of SPEC-plugin §2.5) and **`em.write`**:
  `with em.write("label") as tx:` works on a copy of the host's graph — low
  level (`add_node`, `update`, `clear`, `remove`, `add_edge`, `remove_edge`)
  and high level calling the core (`set_property` with the double value,
  `start_pose`, `add_extractor` for a canonical point or a package type,
  `place_reading`, `compute`, `compute_available`, `recompute`) — and its
  difference becomes the `Delta` (nodes, edges, connector-API-1.1 `ops`) that
  passes `invoke` (the author is the host's, never an argument) and
  `guard_write`, then `host.apply` as one step. A refusal applies nothing and
  raises `em.Refused` with the contract's sentence in EN and IT; a block that
  raises applies nothing; `dry_run=True` (or the host's forced proof) returns
  the delta only; `volatile=True` proposes (`ingest-batch`); a write opened
  inside an event listener runs after the delivery. `em.host`: the `Host` /
  `App` protocol an application implements and `install`s; the default host
  is `ScriptHost`, «no application»: its graph is the one opened
  (`em.open`, `em.use`, `em.save`), it applies through
  `apply_delta_to_graph`, and `em.app` answers every call with
  `em.NotAvailable` («no application» / «nessuna applicazione»). `python -m
  s3dgraphy.em run script.py --file F --author ORCID [--save] [--dry-run]`
  and `help`. `em.API_VERSION = "1.0.0"`. No datamodel change.
  `tests/test_em_api.py` 18.
- **The declared combiners** (MICRO-PL08-COMBINATORI-DICHIARATI, row W4 of the
  extensions plan, D-9, 18 November 2026). Node datamodel **1.6.50 → 1.6.51**.
  New **`annotation.combiners`**: a package's `combiner_types` are EXECUTED —
  an operation of the closed set, never a formula: `distance`, `angle` (at
  the second point), `ratio` (the units made equal), `mean` (of qualia, or
  the centroid of points), `area_of_polygon`, `elevation_difference` (first −
  second), and D-9's `angle_between_planes` (0–90°) and `symmetry_index`
  (bilateral asymmetry of mirror pairs over their mean width). `compute`
  writes ONE PropertyNode (name = produces, `data.value` the number,
  `data.unit`, `data.measure`) with the chain unit → has_property → property →
  has_data_provenance → CombinerNode (`data.em_kind`, `data.combiner` =
  operation, the inputs bound to extractor / property ids, unit, value,
  digest) → combines → the extractors (for qualia inputs, those under them) →
  region → model; idempotent, in the type's unit (a unit not shown: the
  default, said). `compute_available` computes what the placed points allow,
  the ratio after the distances it reads, naming what is missing.
  **Recomputing**: `stale_combiners` (no package needed: what was read is in
  the node), `recompute(graph, extractor_ids=None)` — those reading the
  extractors, then those reading their properties; an input gone leaves the
  value and says `data.combiner.stale`. `place_landmark` recomputes when a
  point is placed again (`recomputed`). CombinerNode `data.em_kind`,
  `data.landmark_pose`, `data.combiner` and PropertyNode `data.measure` /
  `data.unit` described in the datamodel; mappings re-stamped; the two
  version-pinning tests said out loud. `tests/test_combiners.py` 23.
- **The geometry of the extractors** (MICRO-PL07-GEOMETRIA-DEGLI-ESTRATTORI,
  row W3 of the extensions plan, D-3, 18 November 2026). Node datamodel
  **1.6.49 → 1.6.50**. `surface` is a `geometry_kind` of the core: a closed
  ring of ≥ 3 vertices on a 3D model, with `area` (half the norm of the vector
  area: exact for a plane ring, the projection on the best plane otherwise),
  `perimeter`, `unit`, `area_unit`; a ring written closed is opened; glTF
  LINE_LOOP, WKT `POLYGON Z`, RDF E54 typed `area`/`perimeter` (QUDT M2…);
  above `coords.inline_max_vertices` a .glb with the area kept. **`measure()`**
  gives the ELEVATION of a point — absolute (`y + shift_z`) when the graph is
  georeferenced, the model's `y` otherwise, the value saying which
  («412.305 m (EPSG:3844)», «1.210 m (local)»), `position_crs` with the
  rotation —, the area of a surface, the VOLUME of a volume's SemanticShape
  (hulls and spheres summed, overlap said), in the unit a package shows
  (`cm`, `mm`, squares, cubes). **Overlay**: `extractor_geometry(type)` with
  the SPEC's defaults, `landmark_points(set)`, `landmark_point("set/point")`.
  New **`annotation.extractors`**: `place_extractor` (the type's primitive and
  vertices checked before anything is written, `data.em_kind`, the measure in
  the type's unit), `start_landmark_pose` (the act's CombinerNode,
  `data.landmark_pose`), `place_landmark` (ONE extractor per canonical point,
  `data.landmark = {set, point, concept, label, lang?, side?}`, `combines`
  from the pose; placing it again moves it), `landmark_pose_status`
  (placed, missing required/optional, next). ExtractorNode `data.em_kind` and
  `data.landmark` described in the datamodel; mappings re-stamped; the two
  version-pinning tests said out loud. `tests/test_extractor_geometry.py` 24.
- **The library of the community packages** (MICRO-PL03-PROFILI-LIBRERIA, row
  W1 of the extensions plan, 18 November 2026). New `s3dgraphy.profiles`: a
  community package is an EM Profile 0.2 («Pacchetto di comunità» in the
  interface, D-4), read the same way by every tool. **Load and validate**
  (`validate`, `open_package`, `load`; `python -m s3dgraphy.profiles validate`):
  the JSON schema of its `profile_format` (0.1 and the new 0.2, shipped in
  `profiles/schema/`; checked when `jsonschema` is installed), the coherence
  checks of `vocabularies/tests/test_profiles.py` brought into the library (core
  types read live from the datamodel), and the 0.2 additions — 3D component of
  extractors (closed primitives, `produces` coherent), landmark sets (file,
  points, mirrors), combiners (closed operations with D-9's two, arity, inputs),
  file types and readers (`builtin:`/`plugin:` required), forms with their
  digest, colour schemes, `i18n`/`help`/`examples`, labels in every declared
  language, licences per part, `datamodel_checked` said never refused, node and
  edge types suspended (D-1: refused for a stable package). **The envelope**
  `em-extension.toml`: head, `[data]`/`[code]` (at least one, `type` checked),
  roots, the partition (no executable under the data, nothing outside the roots
  but the envelope, LICENSE, README, CHANGELOG), `[requires]` with `part` (code
  always optional), the carried `[[data.vocabularies]]` through the vocabulary
  manager's planner and their coherence with `qualia_vocabularies` (carried or
  required, same version), `[code]` entry, hosts, permissions each with its
  short reason (D-14). Every problem has a code and speaks English and Italian.
  **Overlay** (`ProfileOverlay`) and **merged views** (`qualia_types`,
  `extractor_types`, `document_types`, `combiner_types`, `file_types`,
  `landmark_sets`, forms, colour schemes, visual rules, labels, interface
  strings): the core's entries (`origin: core`) beside each package's; two
  packages never share a prefix. **The machine folder**
  `~/.s3dgraphy/profiles` (`S3DGRAPHY_PROFILES_DIR`): `install` (the data
  section, validated first, nothing written on an error; the carried
  vocabularies to the vocabulary manager; a version never reused; the code
  section recorded as not installed — W21), `installed`, `find` (exact, else
  the newest compatible), `remove`, `index.local.json` compiled here.
  **em.json**: the importer activates the packages of `header.profiles`
  (`Container.profiles`, `Container.profiles_missing`; a missing package is
  said and the file opens); the exporter writes `header.profiles` (REPORT G6:
  what was declared, kept, plus the package of every prefix the content uses);
  the multigraph manager keeps the declaration. `terms.controlled_quale`,
  `is_controlled` and `vocabulary_warnings` take the overlay: a package's quale
  with its own scheme is a controlled field. Synthetic «esempio-statuaria»
  packages (D-5) in `tests/data/profiles` in both forms.
  `test_profiles_library.py` 53.
- **The vocabulary manager of the machine** (MICRO-PL02-GESTORE-DEI-VOCABOLARI,
  row W20 of the extensions plan, 18 November 2026). New `s3dgraphy.vocabularies`
  over MICRO-U's packages (same folder, same `.emvocab.zip`, index compiled
  here). **Versions side by side**: one folder per version
  (`<vocab_dir>/<id>/<version>/`; a MICRO-U flat folder is read and becomes its
  version at the next install), `vocab_installed()` gives the newest with
  `versions`, `all_versions=True` one row each; `concept_of(uri, vocabulary,
  version)` resolves a value with the version it was saved with. **Who brings
  it, who owns it**: `carriers` (`vocabularies`, `node:<host>`,
  `extension:<id>`, `user`, `local`), `owner` (`owner_of`: the package of a
  `…/profile/<name>/vocab/` IRI, `vocabularies` for EM and redistributed
  external schemes, the local copy for tier C), `copy_of`. **The three cases of
  a duplicate** (SPEC-pacchetto §16.7): same digest = one more carrier; another
  version = side by side; same version, another digest = the owner's copy wins
  (replacing a copy installed before it), else the first installed — a warning
  in EN and IT in the answer and in the manager's log (`vocab_log`).
  **Install from a package**: `install_extension_vocabularies` reads
  `em-extension.toml` (`[[data.vocabularies]]`; tomllib, tomli on 3.9/3.10) and
  validates every vocabulary before writing any — scheme and `owl:versionInfo`
  inside the file (`scheme_versions`), digest, tier against licence
  (`tier_for_license`, `check_tier`: a less prudent tier refused), tier C only
  as a pointer (`fetch`). **Tier C by hand**: `vocab_fetch_local(id, data=)`
  takes the file the person downloaded, checked against `fetch.digest`.
  **Removal keeps** (D-19): `vocab_release(carrier, purge=False)`,
  `vocab_carried_only_by`; `vocab_remove(id, version=)`. A node serves what it
  has: `vocab_package_bytes` (tiers A/B only). **Labels through verified
  alignments**: `authorities.alignments` (`install_alignments` of a
  `vocabularies` alignment file, `aligned_concepts`, `aligned_label`);
  `terms.value_label` shows the label of a concept a person VERIFIED as matching
  when the value's vocabulary has none in the language asked (`from:
  alignment`, `via`) — a `proposed` row never speaks. **Node datamodel 1.6.49**:
  `PropertyNode.properties.concept` widened — shape `{concept, label, lang?,
  vocabulary?, version?}`, `applies_when` `{property_type: definition,
  or_controlled_field: true}` (what MICRO-U wrote without a bump); mappings
  re-stamped. `tests/test_vocabulary_manager.py`.
- **Connector API 1.1: a delta can change and remove** (MICRO-PL01-CONTRATTO-1.1,
  row W5 of the extensions plan, 18 November 2026). `contract.Delta.ops` carries
  the CRDT's `update_field` (or `remove: true`), `remove_node`, `remove_edge`
  (`DELTA_OPS`; builders `Delta.update_field/remove_node/remove_edge`,
  `Delta.from_dict`); the additions stay in `nodes`/`edges`, and a delta with no
  ops keeps the 1.0 wire byte for byte. `guard_write` refuses ops from a peer
  below `OPS_SINCE` (1.1.0), outside a `write-graph`, in a volatile proposal, or
  malformed (`validate_ops`: a store's verb, an addition in `ops`, a field the
  seam writes — stamps, clocks, tombstone, proposal marker). `apply_delta`
  applies them after the nodes and edges with the seam's clock and the delta's
  author (`applied.ops` only when there were some). New `apply_delta_to_graph`
  (G2): the same seam, stamps and answer on a live `Graph` (an existing id is
  `unchanged`, `remove_node` removes, as EM Tools does). `CONNECTOR_API_VERSION`
  = 1.1.0; the handshake still accepts a 1.0 peer and says what it may do
  (`data.ops`, `data.mode` = `read-add` / `read-add-change`; `speaks_ops`). The
  seam's refusals also in Italian (`SEAM_IT`). `tests/test_contract_ops.py`.
- **A frame may say its datum operation** (MICRO-P-GEOREF-PER-GRAFO, E.D.
  17 November 2026). `data.frame` — a model's own coordinate system, «CRS X
  minus shift S» (1.6.38) — keeps `datum_operation` («EPSG:<code>», the
  GeoPositionNode's meaning: the operation its CRS's datum is taken to WGS 84
  with), written only when the model and its graph stand on two models of the
  Earth. `geometry.frame.make_frame(…, datum_operation=)` checks it with
  `api.normalise_datum_operation`; `read_frame` keeps it normalised and drops a
  malformed one (never guessed); `set_frame` keeps it. A frame written before
  reads as it did. The georeference stays on each GRAPH (its GeoPositionNode),
  never on the file. No datamodel bump: the `structure` of ResourceNode.frame
  should name the key at the next one. `tests/test_frame_datum_operation.py`.
- **The definition is the property; the interpretation its description**
  (MICRO-K-DEFINIZIONE-E-PASSI, E.D. 17 November 2026 — withdraws the rule of
  MICRO-J §C). The DEFINITION of a unit is the VALUE of its PropertyNode
  `definition` (a short sentence, with its chain); an optional term classifies
  it on the same node (`data.concept`, node datamodel 1.6.48
  `PropertyNode.properties.concept`); the INTERPRETATION, the argued text of the
  ICCD sheet, is the DESCRIPTION of that same node — none while it equals the
  value. `PropertyNode`: the value-in-two-places rule bends for `definition`
  (`DEFINITION_PROPERTY`, `interpreted()`): two different texts survive birth, a
  new value carries the description only while the two are one, writing the
  description never moves the value (unless the value is empty). New
  `s3dgraphy.definition` (`split`, `of_unit`, `of_unit_emjson`, `echoes`,
  `echoes_emjson`: the description that repeats the definition, said, never
  corrected — 28 units on Templu Mare v10). `StratigraphicNode.data.definition`
  is DEPRECATED (read, no longer written); RDF `crm:P2_has_type` leaves from the
  concept of the definition PropertyNode first. em_qualia_types 1.6.13:
  `property_names._rule` rewritten, `definition` loses `alias_of`,
  `interpretation` is `legacy` (read when the definition has no
  interpretation: Templu Mare v10 USV108, T43). **Removed**:
  `s3dgraphy.migrations.definition_to_interpretation` (never applied to a
  document: the v10 was not migrated, and the rename is now wrong) and the
  GraphML importer's rename (`renamed_definitions`). Tests in
  `test_definizione_e_passi.py`.
- **When a representation was acquired** (node datamodel 1.6.48, the MICRO-A
  proposal approved by E.D. on 14 November 2026): `data.acquired` and
  `data.valid_until` on RM, RMDoc, RMSF, the container and DocumentNode.
  `attribution.acquired_of` (own → DTC capture → publishing document →
  container); `dating_warnings` · `model_vs_document` reads the own
  `acquired` first (then the DTC, then the container), and says from where.
- **The computed chronology reads the life of the units**
  (`Graph.chronology`, MICRO-K §B2): a unit's base bounds come from
  `unit_life` — start of the birth epoch, end at the limit of the last epoch
  its life reaches (still existing → the latest epoch; virtual → its epoch;
  a continuity → its epoch, or its date: rule `continuity`); relation
  `unit_life` and `end_life` (status, why) on the entry. Hand-written
  `survive_in_epoch` no longer move a bound. Templu Mare v10: 47 units change
  end (43 from 199 to 2026, T15 among them), 0 change start.

- **Three corrections of E.D. to the life of a unit and the dating warnings**
  (MICRO-C-CORREZIONI-ED, 14 November 2026). `unit_life`: a unit is «real»
  by the `family` the node datamodel declares for its subtype (US, SF, RSF,
  serSU, serUSD, USD, TSU, UL, USN, USNt; `classification.is_real`), not by
  `CONTINUITY_PERSISTENT_TYPES` — on Templu Mare v10 48 units (25 SF, 11 RSF,
  9 USD, 2 USN, 1 USNt) go from birth-only to still existing.
  `CONTINUITY_PERSISTENT_TYPES` stays {US, serSU} for the GraphML importer
  and `materialize_continuity`: derived from the family it would change the
  importer (two tests: special finds birth-only, dev29 GraphML). **The limit
  of an epoch is not an end**: `unit_life` says `end_kind` (`dated` /
  `epoch_limit`) and `end_limit_of`, its `why` «vive nell'epoca II A.D.
  (limite dell'epoca: 199)», «chiusa nell'epoca 2013 (limite dell'epoca:
  2014), data della fine non indicata»; `resolve_provenance` marks an inherited
  date `bound: "epoch_limit"` (and `limit_of`) or `"date"`;
  `Graph.chronology` gives a pushed TPQ / TAQ its `start_root` / `end_root`
  (`{node, rule, source}`: where the value was born — an epoch's limit or a
  written date); a catalogue is not closed by the end of its epoch.
  `attribution.dating_warnings` · `model_vs_document` compares WHEN the model
  was made — new `attribution.acquisition_dates`, the date of the CAPTURE
  acquisitions up its DTC chain (`data.date`, else `data.taken_at`; a
  retrieval and `created_at` not read) — with its Document's dates, silent
  without an acquisition date, no «reconstruction» exception and no cure of
  its own (`fix` None). Tests in `test_proprio_ereditato.py`.

### Added
- **One node per set, not per photograph: implicit members, logical groups,
  sets inside sets, the catalogue, the role in the group** (MICRO-B-DOCUMENTI-
  MEDIA, 14 November 2026). `resources.files`: a `directory` or a `file_set`
  may LIST its members inside itself (`data.members`: path · digest · size ·
  type, and what a reading said — camera, date, role, name); `resource_files`
  answers with the written and the listed ones, each path once (`listed: True`,
  a transient node whose id is the one it will get); `member_rows`,
  `members_base` / `member_locator` (a logical group draws from a directory,
  `data.members_from`), `add_members`, `remove_members`, `materialize_member`
  (a member becomes a `ResourceFileNode` when it is used — a reading, a region,
  a link, a name — held by the group and by its directory; the row stays),
  `directory_rows`, `rows_digest`; `file_set_members` counts the listed rows.
  New `resources.sets`: `has_sub_resource` (connections 1.6.55, reverse
  `is_sub_resource_of` «fa parte di», `crm:P106_is_composed_of` / `prov:hadMember`
  like `has_file`, the child's path on the edge), `add_sub_resource` (never a
  cycle), `sub_resources`, `parent_sets`, `make_group`, `set_role`,
  `split_by_folder` (a directory's sub-folders become its parts, the rows move
  to the deepest set, each part's content digest the one dtcstamp gives its
  folder), `tree_rows`, `set_tree`. New `resources.catalog`: a catalogue is ONE
  document whose set has parts — `catalogue_root`, `is_catalogue`,
  `catalogue_document_of`, `cite` («D.30 · 18383»), `catalogue_state` (open: a
  start and no end, counts live; closed: the end and `data.catalog_stamp`, the
  digest of the list of every file of the tree and the final counts;
  `ended_unstamped`; `undated`), `catalogue_entries`, `open_catalogue`,
  `close_catalogue`. New `resources.media_roles`: the vocabulary `em-media-role`
  of stratigraph-templates (photogrammetry, frontispiece, detail, vector and
  raster drawing, 3D model, orthophoto, archival documentation), extensible by
  the project (`add_local_role`: `local:<slug>` on the graph node, who and
  when). `resolvers.provenance`: level `set` — a resource or a file inherits
  from the set it is part of, then from the document that links it (an entry
  inherits the catalogue's dates, authors, licences). Node datamodel 1.6.46
  (`ResourceNode.members`, `members_from`, `media_role`; `ResourceFileNode.media_role`;
  `DocumentNode.catalog_stamp`), connections 1.6.55, translations of the new
  edge, mappings re-stamped. `annotation.paradata`: a region on a photograph of
  an entry cites the CATALOGUE, the piece is never promoted to a document.
- **Metashape's importer writes the set, not the photographs**: one resource
  per sensor — the folder as a `directory` (its rows from dtcstamp, its
  content digest the folder's) when it holds only images, else a `file_set` of
  the project's photographs (a photograph off the disk a row marked
  `missing`); the project's facts on the rows; the directory the graph already
  holds keeps its rows; `photo_nodes=True` writes the old form (one node per
  photograph). `tests/test_media_sets.py` (13).

- **Own or inherited, and from which node; the life of a unit; the servile
  nodes** (MICRO-A-PROPRIO-EREDITATO, 14 November 2026). `resolvers.provenance`:
  `resolve_provenance` (value, level, the ORIGIN node the value is written on,
  the chain of nodes to it, the first node of an inherited hop), new levels
  `master` (a servile node follows its master: paradata group → the node it
  serves, property → its owner, extractor / combiner → the unit(s) it feeds,
  proxy → the unit of its geometry, annotated region → its document; a
  continuity after its own epoch), `publisher` and `container` (a model: the
  epoch reaching it with `has_representation_model`, then its Document, then
  its container; a container: its epoch, then its Document), `members` (an
  activity group: start = min, end = max of its members), `life` (a unit's
  end); `masters_of`, `servile_kind`, `provenance_table` (one edge index for a
  pass), `act_time`. `resolve_with_source` keeps its signature and returns the
  new levels. New `unit_life` (the continuity rule: a real unit lives until a
  continuity closes it, «still existing» otherwise; any other unit lives in its
  epoch and a continuity extends it; the epochs of the life computed, mothers
  included; `survive_in_epoch` redundant or contradicting; a continuity dated or
  «fine nell'epoca X, data non indicata»). New `attribution`: `epoch_attribution`
  (the epochs of a node, own or inherited, by the same rules), `redundancy_report`,
  `plan_clean` / `clean_redundant` (the bulk «Pulisci»: a servile's own epoch
  edges, a unit's survivals its life implies; the contradicting ones are kept),
  `dating_warnings` (a survey dated otherwise than its Document — a model wholly
  before its Document is a reconstruction and is not warned —, a servile out of
  step with its master, a container member outside its container).
  `epoch_scope.plan_epoch_move` excludes every servile node (`reason: servile`,
  with its `master`). Node datamodel 1.6.45: `ExtractorNode` / `CombinerNode`
  `spatiotemporal` and `data.act_start` / `data.act_end` (the time of the act of
  the author, not the node's creation, not an epoch). `em_visual_rules` 1.6.46:
  `alternatives.container_epochs._comment` says the rule of 13 Nov (the declared
  epochs, then the members only to draw the alternative). Mappings re-stamped.
  Templu Mare v10: models dated 99/99 (from the epoch reaching them), extractors
  300/302, combiners 23/23, paradata groups 123/127 (master); SU002 without its
  continuity is still existing. `docs/internals/propagation.rst` «Own or
  inherited». Tests `test_proprio_ereditato.py` (20).
- **The epochs of anything, one rule; a container's epoch is the one it
  declares** (MICRO-TESTATE-COERENTI, 13 November 2026). New module
  `epoch_scope`: `epoch_presence` (what an epoch holds: born there by
  `has_first_epoch` ∪ surviving there by `survive_in_epoch`, a mother epoch
  with its sub-epochs, each survivor with the epoch it was born in — Templu
  Mare v9: 2013 holds SU001–SU004, SU050, SU019 as survivors), `epoch_road` /
  `node_epochs` (each type's road to the lanes, read from the connections
  datamodel), `plan_epoch_move` / `move_to_epoch` («Sposta / Estendi in
  epoca…» for a mixed selection: per node from → to, the edges, the nodes
  excluded with the reason, a container's members following it or living by
  their own choice, the chronology warnings before anything is written),
  `plan_model_kind` / `convert_model_kind` (RM · RMDoc · RMSF with the edges
  each class wants). `resources.alternatives`: `container_epoch_check`'s
  reference is only what the container DECLARES (no more its tilesets'
  epochs); a member with its own epoch is `own_choice`, not «out of step»
  (`mismatched` stays, always empty); `align_member_epochs` is «Segui il
  container» for those members (where a container's alternative is drawn is
  unchanged: its members' epochs, its own without); `leave_container`, `unpublish_container`,
  `remove_alternative`, `container_links` (the four bonds of a container and a
  suggestion for each empty one: the document publishing most members, the
  epoch of its date / of its members / of its name, a tileset of the same
  document or epoch). Tests `test_epoch_scope.py` (9), `test_spazio_container.py`
  (rewritten for the new reference, + the card).

- **The criterion of RM / RMDoc / RMSF, a reading on one photo of a
  campaign, a unit's photos shared with the campaign, documents into the
  series D.nn** (MICRO-FOTO-DOCUMENTI-BBOX, 13 November 2026). Node datamodel
  1.6.44: one sentence each in `scope_note` (RM: the position is a datum of the
  object; RMDoc: a movable document placed by an act, the placement an
  interpretation; RMSF: a find moved and placed again). Connections 1.6.54:
  `is_on_resource` admits a `ResourceFileNode` (the one photo of a set the
  region is on); `annotation.paradata._source_document` makes the extractor
  cite the document of that set (the campaign), else the set promoted — never
  the file. `resources.files.unit_photo_resource` (a unit's «T15 · foto» whose
  `has_file` are the campaign's own file nodes); `diagnostics.document_series_hints`
  / `rename_documents_to_series` (the former name when free, else the first
  free D.nn; extractors that read `<document>.nn` follow; the old name kept in
  `former_name` / `former_names`), said in `api.validate`'s `info`. The nine
  shipped mappings re-stamped against nodes 1.6.44 / connections 1.6.54. Tests:
  `test_foto_documenti.py`.
- **A container with its document; a survey's epochs said and aligned**
  (MICRO-SPAZIO-CONTAINER, 13 November 2026; E.D.: «tutti gli asset 3D da
  rilievo dovrebbero ricadere in un documento per avere una maniglia seria»).
  `resources.alternatives`: `new_document` (a Document born to publish a
  survey: its name, what it documents, `data.absolute_time_start`,
  `has_author`, `has_first_epoch`); `create_container(document={…})` makes it
  and publishes the container with it (Document → container, so its epoch is
  the container's own); `container_epoch_check` / `container_checks` (the
  container's documents, own epochs, the reference — its own and its
  tilesets' —, the members out of step, «in no epoch»; a member without an
  epoch follows its container) and `align_member_epochs(dry_run=…)` (each
  member out of step loses the epochs outside the reference and takes the
  reference's; asked with a preview, never on its own). `asset_list` says
  each container's check (`containers`). Tests: `test_spazio_container.py`.
- **A document shows the thing, and stays cited** (MICRO-NARRATIVE-MODULI,
  13 November 2026). `bake_narrative`: a figure the client rendered for a
  `document`/`source` block (its image, the still of its models) makes a
  citation that carries it — the reference list keeps the entry; the LaTeX
  exporter places it as a figure under the `\cite`. The node datamodel's
  `valid_view_types` say what `scene3d` (a VIEW computed from the graph on a
  container, a document that publishes models, an epoch or the graph — an
  epoch still cannot hold geometry), `document` (the thing shown) and `source`
  (its use in the graph) mean; the set of types is unchanged.
- **Meshes and tileset as alternatives in a container; the containers by
  hand** (MICRO-ASSETS-LIVELLI, 13 November 2026; E.D. 12–13 November).
  `resources.alternatives`: the alternative a container lights is kept in the
  graph — `data.active_alternative` on the `RepresentationModelNodeGroup`
  (node datamodel, proposed), a map from a use or a target (`mobile`, `web`,
  `desk`) or `*` to `container` (the tileset) or `members` (the models);
  `set_active_alternative`, `active_choices`, `active_of`; `alternative_sets`
  gives a container set its `active`, `choose_alternative` reads it when no
  hand choice is forced. `asset_list.cover_by_tilesets`: the graph's choice
  wins over the rule (`container` covers the meshes even with the tileset out
  of its band or the meshes in several epochs; `members` switches the tileset
  off for that target, `off_by_choice`), each container row says the
  alternative lit per target (`alternative: {active, chosen}`); and a member
  WITHOUT an epoch is no longer «another epoch» — on Templu Mare v9 the RMSF
  of the meadow, with no epoch, kept the Survey2015 tileset from covering
  its nine meshes («serve per epoca»): web budget 1,959,129 → 787,234
  triangles. The containers by hand, for EMStudio's Archive › Assets (a row
  dragged onto a container, a container made from a selection):
  `put_in_container` (m:n add, or a move with `move_from`; a loop refused),
  `create_container` (name, its epoch and its Document by
  `has_representation_model`, members), `rename_container`,
  `empty_container`, `remove_container` (only an empty one without an
  alternative of its own). Tests: `tests/test_assets_livelli.py`.
- **The number of a unit is read from its name** (MICRO il numero dal nome,
  15 November 2026; E.D. 12 November). In EM a unit's identifier is its NAME
  (`P1_is_identified_by`); the number is not copied into another key — no
  `data.us`, in the data or in the datamodel. The name the pyArchInit importer
  builds (`{area}.{settore}.{unita_tipo}{us}` → `1.US2`, `1.1.US1`) already
  holds code and number, and the area makes it unique (pyArchInit's key is
  site + area + number). No room is migrated. What stays from the MICRO un
  numero alle unità importate (7b7e04c): `importer/unit_numbers.py` is the one
  rule — a code of a stratigraphic unit + a unit number → numbered;
  pyArchInit's paradata codes (DOC, Combinar, Extractor, property) and CON →
  not a unit; anything else → ambiguous, said — used by the importer to
  CLASSIFY each row (`numbering_report` and the warnings) and by
  `number_of_name`, a pure reader of the name. Removed: the importer no longer
  writes `attributes['us']` / `attributes['unita_tipo']`; `write_number` and
  `plan_for_document` (the migration dry run) are gone. On the StratiField
  test room: 44 numbered, 7 not units (Combinar900 among them), 0 ambiguous.
- **The footprints of saggi and cuts** (NIGHT impronte di saggi e tagli, 12
  November 2026, decided by E.D. 11 November). Qualia 1.6.11: `footprint`
  declares WHO may carry it — `applies_to` the site (LocationNodeGroup level
  `sito`), the operational places (kind `study`: area, settore, saggio,
  quadrato), a LandscapeUnitNode and the CUT (`NegativeStratigraphicUnit`,
  USN, «US-»: the interface a subtraction of matter left, CRMarchaeo A3);
  `not_applies_to` the positive unit (its geometry is the proxy, quale
  `geometry`) and the USNt (a designed void). Nodes 1.6.43: `level` on a
  kind-study place is the operational one (area, settore, saggio), and
  `gis_format` gains `spatialite` | `postgis`. `gis.footprint`
  (`footprint_verdict` reads the rule from the qualia JSON, `write_footprint` /
  `set_footprint` for places and cuts — a positive unit is refused naming the
  proxy —, `footprints`, `simplify_polygons`: above 500 vertices the inline
  outline is simplified with Douglas–Peucker and the tolerance declared on the
  extractor, `data.simplified`, the full geometry staying in its `gis_layer`);
  `gis.site.set_footprint` writes through it with the same ids.
  `gis.spatialite`: a SpatiaLite geometry BLOB read without GDAL
  (pyArchInit's layers are not WKB); `gis.wkb` gives `polygons` for a
  (multi)polygon. The pyArchInit importer reads the layers the mapping declares
  (mapping 1.6.5 `footprint_layers`: `pyarchinit_siti_polygonal`,
  `pyarchinit_sondaggi`, `pyarchinit_ripartizioni_spaziali`,
  `pyunitastratigrafiche`), writes the footprints of the site, the areas, the
  saggi and the cuts, registers each layer as a `gis_layer` hatted by a
  DocumentNode the extractors cite, counts the positive units' polygons it
  leaves to the proxy (`footprint_report`); `footprints=False` skips it,
  `layer_url=` is the bucket address. The importer now makes a
  NegativeStratigraphicUnit (and a NeutralStratigraphicUnit) from a row whose
  `unita_tipo` is `USN` (`USNt`) — they came in as plain US — and writes the
  column as `level` on the study places. `JSON_config/em_basemap_sources.json`:
  the catalogue of base maps (licence, `offline`), moved from EMStudio's
  `geoglobe.ts` verbatim, vendored by StratiField. The nine shipped mappings
  re-stamped against nodes 1.6.43.
- **The master and its stamp, the two kinds of master** (MICRO-TIMBRA-MASTER,
  6 November 2026, on E.D.'s «Timbrare i master, e due tipi di master», 30
  October). `ResourceNode.MASTER_KINDS` (`very_high_resolution` | `complete`),
  `set_master_kind` / `master_kind` (refused on a distribution); nodes
  datamodel 1.6.42 `ResourceNode.properties.master_kind` → `em:masterKind`
  (em.ttl / CRMem 1.6.26), labels in the translations 1.16 (section
  `master_kinds`, `datamodel_i18n.master_kind_label`), RDF out and back.
  `resources.master_stamp`: `master_kind`, `is_textured` (OBJ, glTF/glb, PLY;
  vertex colours are not a texture), `looks_like_master`, `stamp_state`
  (`unstamped` · `stamped` · `changed_after_stamp` · `unverified`), `mark` — the
  sign «master not stamped · very high resolution» EMStudio, EM Tools and 3DSC
  draw — and `register_master_revision` (a new master `was_revision_of` the old,
  derived from it, the RMs moved to it). **The texturing step has two
  inputs**: the Metashape reader writes `BuildUV` + `BuildTexture` as ONE
  `texturing` act whose inputs are the mesh before it (the stage
  `untextured`, a resource with no bytes of its own) and the oriented
  photographs — it was a linear derivative of the depth maps, and a textured
  copy lost its texturing; the textured model is `master_kind: complete`, the
  reconstruction `very_high_resolution`. `importer.metashape_chain`
  (`photogrammetric_chain`, `write_chain`): the whole chain of a chunk as one
  stamp per step — image sets, alignment, VHR mesh, reduction, texturing —
  with the graph's identities; what the project does not hold is `pending`.
  `blend_folder.check`: an object that differs from its STAMPED master
  proposes `export_master_version` («Export as a new version of the master»),
  row field `master_stamped`. `s3dgraphy.stamp` re-exports `new_tree_stamp`,
  `content_digest`, `now_iso`, `parse_psx_locator`. Shipped mappings
  re-stamped. Tests: `tests/test_timbra_master.py` (25).
- **The ontology of the Landscape Graph** (MICRO-LANDSCAPE-ONTOLOGIA,
  6 November 2026, on the proposals D-LG1..9 of 24 October). Three node
  classes under one abstract Python parent, `LandscapeUnitNode`
  (`nodes/landscape_unit_node.py`, nodes datamodel 1.6.41, section
  `landscape_nodes`): `TopographicUnitNode` (`UT`, observed, `E26 Physical
  Feature`), `NegativeTopographicUnitNode` (`UT0`, shown «−UT», an absence
  observed, `crmsci:S4_Observation`) and `DistrictNode` (`district`, declared,
  `crmgeo:SP6_Declarative_Place`, `district_kind` urban | rural →
  `em:DistrictUrban` / `em:DistrictRural`, two E55 concepts in em.ttl 1.6.25:
  no new CRMem class, `em:VirtualSite` stays the only one). The site and the
  virtual site are unchanged (a `LocationNodeGroup` of level `sito`).
  Connections 1.6.53: `is_in_district` (pertinence, P53) and the sequence,
  the instance chain, the lanes, properties, layers and readings widened to
  the units of the landscape — `is_after`, `has_same_time`, `changed_from`
  also to the site. `Graph.chronology(cited=)` and the rule `cited`: the life
  of a site from the studies cited that took place there. `s3dgraphy.landscape`:
  `cited_lives`, `landscape_chronology`, `district_members`,
  `membership_validity`, `landscape_warnings`, `layer_of` (canvas / painting)
  and `landscape_matrix` — the Landscape Graph and the graphs it cites, from
  the same em.json and from other files, read on the horizons of a
  periodization, optionally for one district. `study.KIND_ELEMENT` (D-LG8).
  The RDF exporter knows the `crmsci:` prefix. Visual rules 1.6.43 (UT, UT0,
  district and `is_in_district` as drafts), translations in nine languages (not
  validated). Fixture `tests/fixtures/landscape/` (synthetic, written by
  `scripts/make_landscape_fixture.py`), `tests/test_landscape_ontology.py`.
- **The four base GIS formats, the ground of the landscape, the version for
  the hardware** (MICRO-GIS-BASE, 6 November 2026). `s3dgraphy.gis` reads,
  without GDAL, a GeoPackage (`geopackage`: its layers, the srs of each, the
  geometry blobs through `wkb`), a GeoJSON (`geojson`: the 2008 `crs` member
  declared, else WGS 84 by RFC 7946) and a GeoTIFF / COG (`geotiff`: classic
  and BigTIFF, the GeoKeys, the affine from tiepoint + scale, a transformation
  or a world file, nodata, overviews; the pixels of the plain encodings —
  none, Deflate, LZW, PackBits, the horizontal predictor), beside the
  shapefile. `inspect_layer` / `read_features` / `bbox_wgs84` for the four;
  `add_gis_layer` takes any of them (`layer` for a GeoPackage, `data.raster`
  for a GeoTIFF). `contours` (marching squares on the pixels' centres, a hole
  draws nothing) and `add_contours`: the contour lines written as a GeoJSON in
  the DEM's CRS and registered as a derived layer with its `vectorization`
  step. `LandscapeSurfaceNode` (`landscape_surface`, nodes datamodel 1.6.40,
  visual rules 1.6.42 `LSF`, em.ttl 1.6.24 `em:LandscapeSurface`) and
  `add_landscape_surface` / `landscape_surfaces`; connections 1.6.52 admit it
  as a source of `has_linked_resource` and `is_in_location`.
  `resources.versions.choose_for_hardware` and `HARDWARE_PROFILES` (E.D.,
  2 November 2026): the version a viewer loads on a desktop, web or mobile
  profile — the heaviest made for it within its band of triangles, the
  lightest only when nothing is made for it; its cases in
  `JSON_config/version_for_hardware_cases.json`. `tests/test_gis_base.py`.
- **Versions named by their use, not by a level** (MICRO-VERSIONI-PER-USO,
  decided by E.D. on 2 November 2026). A version made FOR A USE is named by
  its use and its numbers — `<asset>@<use>[-<tri>k][-n].glb`
  (`Column_light1@mobile-webxr-2k.glb`; `use_profiles.use_tag`,
  `use_version_name`, `parse_use_tag`, `kilo`, `use_say`, `chain_say`,
  `USE_SLUGS`) — and one use may have several. `version_file_name` and
  `project_tree.variant_name` give that form when the level is empty or a
  use's name; `lodN` stays for the rungs of a LOD chain («catena LOD n»).
  `parse_version_name` reads both forms and adds `use`, `triangles`, `n`,
  `by_use` (a name of before, `…@lod1-mobile.glb`, is said by its use).
  `versions.add_version(profile=, use_params=)`: the level (the name and the
  key of the id) becomes the use's name, so a mobile version beside a web
  one is ANOTHER version, never a revision of it; `profile` and `use_params`
  go in the `lod_generation` step's `parameters` (no datamodel change; the
  resource's `use` list, which Heriverse reads, as before).
  `versions_of` entries add `profile`, `use_params`, `by_use`, `made_at`;
  `entry_profile`, `use_versions` (by use: the latest wins, the others stay
  listed). `graph_compose.level_key` is `("use", profile)` for a version made
  for a use — «Aggiorna» compares asset + use; `level_say` says «mobile webXR ·
  10k tri · 512 px» or «catena LOD 2»; `asset_list` rows carry `profile`,
  `by_use`, `use_params`.
- **The value of a property in two places; property → document read-only**
  (MICRO valore-proprietà, decided by E.D. on 28 October 2026). `PropertyNode`
  keeps `description` (EM's historical place of the value) and `value`
  (`data.value` in em.json) equal: at birth the missing one copies the other
  (two different → `value` wins), every later assignment of either rewrites
  the other, emptying one empties the other when they were aligned, and a
  `data["value"]` already present follows `value`. Exceptions: the `geometry`
  property and a value that is a bare uuid (`is_uuid_pointer`). So every
  importer completes the missing field in memory and both exporters write the
  two aligned. GraphML import no longer passes yEd's URL as the value; the
  GraphML export appends the units when the description is the bare value and
  no longer writes the relations of `stratigraphic_definition` into the
  graph's node (they piled up at every export); the pyArchInit-PG importer's
  column note goes to `data.column_description`. Connections 1.6.51:
  `has_documentation.allowed_connections.read_only_sources: ["PropertyNode"]`
  (the reverse reads it as `read_only_targets`), `connection_read_only`,
  `diagnostics.read_only_edge_hints`; `api.validate` gives an `info`
  «… documented in … without an extractor: insert the extractor?»; the
  `document` facet of `attach_candidates` no longer offers a property.
- **The site, its footprint, a GIS layer as a resource** (MICRO lab sito
  Sarmizegetusa, 30 October 2026, on D-LG4/D-LG5 and the proposal «Il GIS
  dentro l'em.json»). Nodes datamodel 1.6.39: `LocationNodeGroup.fields.level`
  (`sito` is THE site, as `hdto.make_site_place` writes it) and `virtual`
  (`em:VirtualSite`, E89 + E27, em.ttl 1.6.23); `ResourceNode` url_type
  `gis_layer` with `gis_format`, `crs`, `bbox`, `feature_key`, `z_field`,
  `geometry_type`, `feature_count`, `z_range`. Connections 1.6.50:
  `has_property` and `has_linked_resource` admit a `LocationNodeGroup` source
  (both degraded to `generic_connection` on load before). Qualia 1.6.10:
  `footprint`, a GeoSPARQL WKT with its CRS inside the value, inline up to 500
  vertices; the RDF exporter writes it also as `geo:hasGeometry/geo:asWKT`.
  `geometry.wkt`: `polygon_to_wkt` / `wkt_to_polygons` (POLYGON, MULTIPOLYGON,
  2D and Z). New package `s3dgraphy.gis`: `same_grid` (EPSG:31700 ↔ 3844),
  `crs_of_prj`, a shapefile reader without GDAL, `add_gis_layer` (a `file_set`
  of the companions, the frame when the grid is the graph's, the site's
  `has_linked_resource`, the DTC capture), `add_site`, `set_footprint` (with its
  chain), `footprint_from_glbs` (the convex hull in plan of the proxies). Visual
  rules 1.6.41: the `site` data glyph, a DRAFT (`src/2D/bozze/site.svg`).
  `spec/em-json/SPEC-1.2-ED.md`: the Editor's Draft of em.json 1.2, additive.
- **V4 · `GIS/` in the standard tree, and the variants' `versions/`**
  (MICRO-ARCHIVIO-2, 27 October 2026, E.D.'s V4). `project_tree.STANDARD_DIRS`
  gains `GIS/` — the external layers of the em.json — so a new project has it
  and «Reorder by the EM standard…» moves `.shp` (with `.shx .dbf .prj .cpg`),
  `.gpkg`, `.geojson`, `.kml` there. A `.tif` goes to `GIS/` when it is
  georeferenced (a GeoTIFF tag in its first IFD, or a world file beside it,
  `geotiff_state`) and to `EM/DosCo/` when it is a plain TIFF; one the plan
  cannot read is ASKED (`{"action": "ask", "choices": [GIS/…, EM/DosCo/…]}`),
  and `apply_plan` leaves it until an answer turns it into a move (a move whose
  ends leave the project is refused). The optimised variants follow Templu
  Mare's practice: `variant_name` → `<model>@<lod>-<destination>.glb`,
  `versions_dir_for` / `variant_path` → `RB/versions/`, `RM/versions/` (and
  `SB/versions/`), `parse_variant_name`. `describe_tree` / `api.em_project_tree`
  give the tree folder by folder (there or to be made, files at its first
  level), as EMStudio's File window shows it in «Progetto». No `OUT/`.
- **The em.json conformance suite** (MICRO specifica em.json, part 4, 24
  October 2026). `spec/em-json/conformance/`: six samples (minimal; multigraph
  with shelf, links and per-graph layouts; georeferenced; periodizations and
  horizons; legacy 1.0 flat; unknown keys and types) with their expected reading,
  written by `reference_reading.py` (standard library only).
  `tests/test_emjson_conformance.py` holds s3Dgraphy to it: every sample
  validates; s3Dgraphy reads each to the expected result; read → write → read
  loses no node, type, name, description, data, edge attribute, link, layout or
  header key it does not own; every export validates against em.v1.1.
  **Fixed on the way** (the suite found them): a node of a type the datamodel
  does not know was written back as `Node`, and an edge touching it, or of an
  unknown relation, as `generic_connection` — a file from a newer tool lost them
  on the first save. The reader now keeps the type and the edge as written
  (`Graph.add_edge(validate=False)`, used only for what this datamodel cannot
  judge), and says so in its warnings.
- **The em.json specification, edited by E.D.** (MICRO specifica em.json,
  part 3, 24 October 2026). `spec/em-json/SPEC.md`, version 1.1, Editor's
  Draft, editor Emanuel Demetrescu (CNR-ISPC, ORCID 0000-0002-5065-7970):
  purpose, model (container, graphs, nodes, edges, paradata, georeferencing,
  layout), reading and writing rules, versions, extensions, conformance,
  identifiers, examples, changes, how to propose a change. Text CC BY 4.0;
  schemas, examples and the conformance suite CC0 1.0 (`spec/em-json/README.md`).
  `CITATION.cff` ready for Zenodo; the manual includes it (`docs/em-json-spec.md`).
  Canonical IRIs `https://w3id.org/extendedmatrix/spec/em-json/` and
  `…/schemas/em.v1.1.schema.json`, published on the site by
  `spec/em-json/tools/publish_site.py` (each copy names its source and commit).
  `spec/em-json/w3id-alias-em/`: `.htaccess` and README for the pull request
  that would register `/em` as a legacy alias of `/extendedmatrix` — not opened.
- **The em.json schemas have one home, `spec/em-json/`** (MICRO specifica
  em.json, part 2, 24 October 2026). `em.v1.1.schema.json` describes the
  CONTAINER really written since 13 August 2026 — header, `graphs` with the
  special members (shelf, DTC corpus, periodizations) marked by
  `data.em_collection`, per-graph `layout`, `links`, edge `attributes`, the
  project `version`, the header keys the tools write (`last_editor`,
  `visibility`, `title`, `owner`, `embargo`, `room`, `composition`) — with the
  rule «readers ignore unknown keys» and `x-` reserved to extensions.
  `em.v1.schema.json` (the flat form, frozen 11 July 2026) is kept intact for the
  old files. 1.1 and not 2: the form a reader of 1.x reads did not break (every
  reader in circulation gates on the major or does not check), so the minor.
  The writer stamps `header.version` **"1.1"** (`FORMAT_VERSION`);
  `SCHEMA_VERSION` stays 2. EMStudio receives the schemas with `./em.sh sync`.
- **abuts, bonded_to, equals imply contemporaneity** (connections 1.6.48;
  MICRO specifica em.json, part 0, decided by E.D. 24 October 2026). The three
  physical relations and their other names (`is_abutted_by`, `is_bonded_to`,
  `is_physically_equal_to`) declare `implies: {edge: "has_same_time"}`
  (`ConnectionsDatamodel.same_time_edges()`). `derive_relative_chronology` —
  and so the table importers — adds one `has_same_time` per pair, sorted, with
  `origin: derived` and `derived_from`, never doubling one already written in
  either direction; a pair both ordered and contemporary is reported. The
  GraphML exporter reads the same rule (`s3dgraphy.temporal.same_time_pairs`)
  instead of its list of «ambiguous» relations, and no longer doubles a
  `has_same_time` already in the graph. `Graph.chronology` is unchanged. An
  older file stays valid: nothing is derived at read time.
  `tests/test_contemporaneity.py`.
- **LAB (embargo) · Horizons and periodizations, nodes of the multigraph**
  (node datamodel 1.6.37, connections 1.6.47, translations 1.15; MICRO-LAB
  orizzonti, decided by E.D. 24 October 2026). `PeriodizationNode` (E32
  Authority Document) lists its `HorizonNode`s (crmgeo:SP10 Declarative
  Time-Span: label, start_time, end_time, color, order, enabled) through the new
  edge `is_in_periodization` (P71 lists, written target-first). They live at the
  level of the CONTAINER, in the member `graphs.periodizations`
  (`em_collection: "Periodizations"`), routed like the shelf and the DTC corpus
  (`Container.periodizations`), merged per UUID; an em.json without horizons is
  unchanged. `s3dgraphy.periodization`: `list_periodizations`,
  `active_periodization`, `horizons_of(container, graph, node_id)` (unit, epoch
  or whole graph) and `horizons_by_node`, by the OVERLAP rule on the intervals
  `Graph.chronology()` computes; `import_cronofilter` takes EM Tools'
  CronoFilter horizons (.cf.json, the old Heriverse patch, the scene's
  PropertyGroup) as one periodization.
- **Sub-epochs in the chronology.** `Graph.epoch_intervals()`: a sub-epoch
  (`has_sub_epoch`, parent → sub-epoch) RESTRICTS its parent's interval; a unit
  dated through it reports rule `sub_epoch`, source the parent, relation
  `has_sub_epoch`.
- **One source for «this physical relation implies that temporal one»**:
  `implies` on cuts / fills / overlies / is_after (`implies: null` on abuts,
  bonded_to, equals — decision open), read by
  `ConnectionsDatamodel.temporal_direction / ordering_edges /
  physical_relations`; Graph, diagnostics, the inference engine and the GraphML
  writer read it instead of four hand copies.
- **The origin of relative chronology**: `edge.attributes.origin` ∈ {derived,
  user, imported} written by the importers (GraphML, RDF, mapped tables:
  imported; the EM unified template: user) and by the new public
  `s3dgraphy.temporal.derive_relative_chronology(graph, reduce=True,
  write=False)`, which the table importers now call. Files without the mark stay
  valid. `tests/test_lab_orizzonti.py`.
- **The anastylosis as a document type** (`em_document_types.json` 2.1, MICRO
  special find e fine dell'unità part 5, decided by E.D. 23 October 2026). A TYPE
  of document — vocabulary, not an extension: `anastylosis`, the dynamic
  document that carries, for each fragment, the passage from its findspot to
  its original position, in versions (a DTC chain), with the subtype
  `anastylosis_trajectories`. Its `em_reading` says how EM reads it: the
  argument is the paradata of the VSF (the extractors of the joins read on each
  SF — fractures, dowels, modules, measures — and the combiner), the act is the
  activity group «Anastylosis» (who, when, which version), and the same reading
  backwards is the simulation of the collapse (an SE). CIDOC: E31 Document /
  P70 documents; the AAT id is left empty, unverified (Getty SPARQL degraded
  that day). `tests/test_anastylosis_document_type.py`.
- **The instances of one object across the epochs, read** (connections 1.6.46,
  description only; MICRO special find e fine dell'unità part 4, 23 October
  2026). Measured: the graph already holds what E.D. asked for — the same object
  in several epochs is the INSTANCE CHAIN, one unit per epoch linked by
  `changed_from` (the dotted line), and each instance carries its own position
  (the `transform` of its representation model) and its own
  `conservation_state` property; a unit that only survives unchanged is one
  node with `survive_in_epoch`. Nothing is added to the data. New reader
  `spatiotemporal.epoch_instances` / `api.epoch_instances`: the chain oldest
  first, each instance with its epochs, conservation state, the placements of
  its models, and `geometry_from` — the instance whose geometry it is drawn
  with (its own, else the nearest that has one: one geometry for the proxy, a
  placement per instance). The `changed_from` description says the rule.
  `tests/test_epoch_instances.py`.
- **The end of a unit, typed** (node datamodel 1.6.36, connections 1.6.45,
  em.ttl 1.6.21, translations 1.14, MICRO special find e fine dell'unità part 3,
  decided by E.D. 23 October 2026). The BR stays one class with a TYPE of the EM
  vocabulary, `ContinuityNode.properties.end_reason` (`data.end_reason`):
  destroyed, transformed, removed, relocated, unknown (the default) — the first
  three are the tokens EMStudio already wrote. The type decides the CIDOC class
  and the property the BR reaches its unit by, always with `crm:P2_has_type` to
  the concept `em:EndOfUnit…` (five `crm:E55_Type` individuals in em.ttl):
  destroyed → E6 Destruction / P13 · transformed → E81 Transformation / P124
  (+ P123 to the units that `changed_from` it) · removed → E80 Part Removal /
  P113 (+ P112 to the unit it was `is_part_of`) · relocated → E9 Move / P25
  (+ P27 to its `is_in_location` place) · unknown → E64 End of Existence / P93.
  Every IRI checked on the official CIDOC CRM 7.1.3 RDFS. `em:ContinuityNode` is
  now a subclass of `crm:E5_Event` (was E64): E80 and E9 are not ends of
  existence. In the graph the BR → unit edge stays `is_after`; the exporter
  projects it with the type's property (`is_after.mapping.projection_when`,
  declarative, the table on the node element) and the importer reads it back
  as `is_after` — round trip measured lossless for the five types. The BR is a
  spatiotemporal unit like the others: `spatiotemporal.end_of_unit` /
  `api.end_of_unit` give its unit, type, class, own start and end, and its epoch
  (its own date, else inherited from the last epoch the unit lives in, else its
  declared `has_first_epoch`); `api.end_reasons()`;
  `datamodel_i18n.end_reason_label` (section `end_reasons`, nine languages, to
  validate). `docs/crmem.rst` counts re-measured. `tests/test_end_of_unit.py`.
- **The series of Virtual Special Finds, `serVSF`** (node datamodel 1.6.35,
  connections 1.6.44, visual rules 1.6.39, em.ttl 1.6.20, MICRO special find e
  fine dell'unità part 2, decided by E.D. 23 October 2026). The repetition of one
  and the same object: a broken tile repaired with a VSF and then instanced over
  the whole roof. `SeriesOfVirtualSpecialFindUnit`, `em:SeriesOfVirtualSpecialFind`
  (subclass of `em:VirtualSpecialFind`, typed E89 + E19 like the VSF), on the
  pattern of serSU / serUSD / serUSVn / serUSVs. Rule of use, in the datamodel:
  not for pieces that are all different (the drums of a tapering column). Edges
  of the VSF: `is_part_of` as source and target (the VSF it repeats is part of
  it — P46i only, no `em:reconstructsFrom`: a repetition is not a reassembly),
  `is_in_functional_unit` as source. Style: the series ellipse with the VSF
  colours and the VSF's drawings until a glyph of its own is approved; yEd reads
  an ellipse with the VSF border (`#B19F61`) as a serVSF, and the GraphML
  palette synthesises its stencil from the VSF one. Translations 1.13.
  `tests/test_series_vsf.py`.

### Changed
- **The direction of `has_sub_epoch` in the RDF** (connections 1.6.49, em.ttl
  1.6.22, MICRO sub-epoch RDF, decided by E.D. 25 October 2026).
  `crm:P10_falls_within` runs from the part to the whole, so the sub-epoch is
  its subject: `<sub-epoch> crm:P10_falls_within <parent>`. The exporter wrote
  `<parent> P10 <sub-epoch>` and the importer read it back with the same error,
  so the round trip hid it. The mapping gains `rdf_subject: "target"`, which
  from now on turns only the CORE triple round: `<parent> em:hasSubEpoch
  <sub-epoch>` keeps the edge's direction, and `em:hasSubEpoch` becomes
  `rdfs:subPropertyOf crm:P10i_contains`. A file written before reads right:
  P10 beside `em:hasSubEpoch` on the same pair is the old direction; P10 alone
  between two epochs is the old direction when the subject's dates strictly
  contain the object's. The reader says so in its warnings
  (`stats["edges_legacy_direction"]`). An RDF edge written twice (core one way,
  extension the other) comes back once. `tests/test_rdf_sub_epoch_direction.py`.
- **SF, RSF, VSF redefined** (node datamodel 1.6.34, em.ttl 1.6.19, MICRO
  special find e fine dell'unità part 1, decided by E.D. 23 October 2026).
  The SF is defined in positive: a movable object found erratic or in a layer,
  taken out during the excavation and documented where it was found — no longer
  «an object whose original position is unknown». How it lay (in situ,
  redeposited, fallen in position) is an attribute, not a class: a collapse
  found in position is an SF. The RSF is now the **Repositioned** Special Find
  (label; it was «Reused»): fixed and immovable, intentionally put back into a
  stable unit (a wall: spolia) or a new functional placement (a column drum as
  street furniture), a historical physical anastylosis included; reuse is one
  case of it. Invariant: movable (SF) / immovable (RSF). The VSF has two roles,
  the VSF that holds the fragments and the VSF that completes what was
  restored; restoring the block and remodelling the ancient version are both
  correct, the difference SF/VSF by a boolean. An SF is drawn in an earlier
  epoch only when the piece is estimated equal to the ancient one. The
  identifiers do not change (class `ReusedSpecialFind`, URIs
  `em:ReusedSpecialFind`, `em:DisplacedSpecialFind`). Descriptions in the
  datamodel, `em.ttl`, the Python classes and `datamodel_translations.json`
  1.12 (nine languages, to validate); shipped mappings re-stamped,
  `docs/generated-report.md` regenerated. `tests/test_special_find_definitions.py`.
- **A model may be in several RM containers** (connections 1.6.43, node
  datamodel 1.6.33, decided by E.D. 23 October 2026). A mesh of «Survey 2015»
  can also be in «Reconstruction, 2nd c. AD»: `is_in_representation_model_group`
  is m:n like `is_in_functional_unit` and `is_in_location` (1:1 until now). The
  mapping (`P46i_forms_part_of`) is unchanged; the descriptions say the new rule
  in the datamodels, in `datamodel_translations.json` (all nine languages), in
  `em.ttl` and in `nodes/group_node.py`. The epochs stay on each model: the
  default epochs an EM Tools container carries are written on its models by the
  scene, never stated on the group. New `Graph.get_representation_model_groups_of`
  and `resources.alternatives.containers_of` (lists); the singular
  `get_representation_model_group_of` / `container_of` return the first.
  `make_subcontainer` accepts a member when the parent is among its containers
  and moves only that membership, keeping the others.
  `tests/test_rm_container_node_group.py`, `tests/test_alternatives_hat.py`.
- **The twins of a part** (connections 1.6.42, MICRO glifi HDT-O p.3,
  20 October 2026). A twin is the twin of a heritage entity at any scale — a
  site, a building, a single unit (an inscription, US 100) — and the graph is
  one of the proposition sets it gathers. The role `twin` stays one per graph,
  the study's; beside it a stratigraphic unit or an HC1 of the graph may have
  twins of its own: `has_digital_twin` to an HDTNode without `hdto_role`.
  `hdto.read_part_twins` (also `read_hdto(graph)["parts"]`, `api.read_part_twins`)
  lists them, each with the unit or entity it belongs to and the `part_of` its
  edges say (`heritage_part_of`, `is_part_of`) — no hierarchy presumed;
  `hdto.declare_part_twin` / `api.declare_part_twin` writes one.
  `has_digital_twin.source` is HeritageEntityNode + StratigraphicNode (was
  StratigraphicNode + Node, any node), its description says the two uses, and it
  has a `ui_phrase` (en/it and the other seven languages, to validate). RDF
  unchanged: `hdto:HP1_has_digital_twin` from the unit as from the entity,
  measured. `study._hdt_of` (the catalogue) takes the study's twin and HC1 —
  the nodes marked `hdto_role` — before the first of each type, so a part's
  twin is never taken for the study's. `tests/test_part_twins.py`.
- **An import leaves no residue of yEd's drawing in the em.json, and a document's
  date lives in its property** (MICRO glifi HDT-O p.2, 20 October 2026; E.D.:
  the glyph is fixed by the visual rules, so it is not a datum).
  `emjson_exporter.GRAPHML_DRAWING_KEYS` is now EMStudio's `YED_DRAWING_KEYS`
  (y_pos, x_pos, shape, fill_color, border_style, border_color, border_width,
  symbol, font_*, text_color, label_color, yed_id, graphml_id), and
  `drawing_keys(node_type, data)` keeps the two measured exceptions: an epoch's
  `fill_color`, a document's `border_color`/`border_width` while it has no
  `certainty_class`. The exporter drops them after the lift (so `symbol`, a
  class attribute, no longer leaves either); the em.json importer drops them
  from an older file with the same rule. Templu Mare through GraphML: 100 of 208
  nodes with residues → 0; the fixture re-saved: 134 → 0. The GraphML importer
  still writes them on `attributes`, IN MEMORY — the GraphML patcher and EM-tools
  read them there. `_enrich_canonical_documents` no longer copies
  `absolute_time_start`/`absolute_time_end` into a document's `data` (the other
  properties as before). `tests/test_import_without_residues.py`.
- **The HDT-O layer has glyphs** (em_visual_rules 1.6.38, MICRO glifi HDT-O,
  20 October 2026). `graph` (HC16), `hdt` (HC2), `heritage_entity` (HC1),
  `study` (HC9) and `project` (HC13) join `2d_render_glyph_types.types`
  (aspect 1.0) and get their `2d_glyphs` entries, generated by `glyphs_from_svg`
  from the new `src/2D/hdto/*.svg`: the ornaments' grammar (grey pictogram,
  `#333333` frame) in a square plate, as EMStudio drew them in its pending
  `hdto-glyphs.ts` — which it can now drop, the datamodel wins. New table
  `2d_render_glyph_types.hdto_glyphs` says what each pictogram shows, en/it.
  `glyphs_from_svg` reads `src/2D/hdto/` first for a type, so `src/2D/graph.svg`
  (the GRAPH style's declared file, unplated) is unchanged.
  `tests/test_hdto_glyphs.py`.
- **«A graph is a study», said without ambiguity** (CRMem 1.6.18, hdto_extension
  v0.5, node datamodel 1.6.32, E.D. 20 October 2026). No term, field or mapping
  changes: the comments of `em:EMGraph`, `hdto:HC9_Study` and
  `hdto:HP25_has_created`, the descriptions of `GraphNode` and `StudyNode` (en,
  it) and `docs/hdto-coverage.md` now say how StratiGraph D3.1 §3.3 / D3.2 §3.5
  is read — one Extended Matrix graph corresponds one to one to the study that
  created it; the two classes stay distinct because E2 and E77 are disjoint; the
  graph is not the digital twin (HC2). New section «Graph, study and digital
  twin» in `docs/crmem.rst`. `hdto_extension.ttl` `owl:versionInfo`, left at 0.2
  by the v0.3 and v0.4 passes, is realigned.
- **CRMem as a browsable page**: `s3dgraphy.tools.ontology_html` renders em.ttl
  as a declarations page in the layout of the CIDOC CRM and HDT-O pages (table
  of contents, one entry per term, the graph of its neighbourhood) and writes the
  published copy of em.ttl next to it, headed by the commit it comes from:
  `python -m s3dgraphy.tools.ontology_html --out <dir>`.
- **The object store is plain S3 through `boto3`; MinIO is gone**
  (E.D. 18 October 2026: the S3 server is RustFS, Apache-2.0, and the MinIO
  community edition is no longer maintained). `s3dgraphy.resources.s3_backend`
  replaces `minio_backend`: `S3Backend`, `S3Config`, `S3Entry` (same fields,
  same manifest, `S3Config.from_env()` reads the same `S3_*` variables);
  `api.ingest_s3_resource` / `api.presign_s3_resource` replace the
  `*_minio_resource` ops with the same signatures and return shapes. The
  client is `boto3`, path-style, SigV4, region `us-east-1` unless named,
  checksums only when required, no proxy from the environment, bounded
  timeouts and retries; a presigned GET is `generate_presigned_url` with the
  same expiry. `object_store.S3Store` speaks the same client; its registry
  name is only `s3`. The shelf table's RESIDENCE word for the bucket is `s3`
  (was `minio`). The optional extra is `s3dgraphy[s3]` (`boto3>=1.34`),
  replacing `[minio]`. No alias keeps the old names.
- **The RM is bound to the epoch only directly** (em_visual_rules 1.6.36,
  MICRO lo spazio 3D 2, Parte 0, E.D. 16 October 2026).
  `threed_instances.representation_model` loses `via_property` and the RM
  record loses `via`: an epoch reaches its model only by a direct
  `has_representation_model`, the one form the connections datamodel admits
  and the only one in the data. «×N» counts the epochs bound directly. Templu
  Mare v2: still 99 RM instances, 65 proxies.

### Added
- **RM and proxy among the computed instances** (em_visual_rules 1.6.35,
  MICRO lo spazio 3D, E.D. 11 October 2026). New block `threed_instances`
  and `paradata_view.threed_instances` / `api.threed_instances`: the proxy of
  a unit (geometry property → `has_semantic_shape` → SemanticShape) is drawn
  in the paradata group of its property, beside it (`beside`, `group`,
  `place` = the unit when there is no group, `files`, `empty`); a
  representation model is drawn in the paradata group of each epoch that has
  it, by `has_representation_model` directly or through an epoch property,
  and every instance carries the number of its epochs (`count`,
  `count_label` «×3»). A view: nothing in em.json or RDF. Measured on Templu
  Mare v2: 65 proxies (9 in a group, 56 beside their unit), 99 models, each in
  one epoch, all linked directly. `api.units_without_3d` gives `with`,
  `empty` (a geometry with nothing in it), `none` and `without`; on Templu
  Mare v2 65 / 0 / 38.
- **`s3dgraphy.room_import` — a study into a room, from a folder**
  (MICRO-ROOM-IMPORT, E.D. 15 October 2026: «un motore, tre porte»). One
  engine, pure Python and without Blender, for the gesture that existed twice
  and diverged (EM Tools' «Bring into a room…», EMStudio's
  `seedOpsForContainer`): it reads an em.json and its folder, takes the
  inventory of every resource AND every `resource_file` (`file_set` members,
  which EM Tools never saw), asks the node by sha256 what it already has,
  uploads the rest once (streamed PUT, the resumable `uploads` door for big
  files, in a pool), rewrites the resources as hosted by the room keeping
  their path (`addresses`; `data.path` on a file), leaves what is outside the
  folder (`onedrive://`, `smb://`, http, `blend://`) a reference by digest,
  seats the graph LAST as operations (`POST …/ops`, in parts, only the
  changed ones on a later run) and sets `study-access` (default
  `restricted`). A stamp beside a file goes up with it (`stamp_asset`). A
  tileset folder goes up file by file with the canonical list of its files
  (`members_manifest`); with `pack_tilesets="3tz"` as ONE canonical `.3tz`
  written by `dtcstamp.write_canonical_3tz` (a sibling resource,
  `dtc_derived_from` the folder, a DTC step `packing` and its stamp; a
  canonical sibling the graph already has is used as it is). A journal
  beside the em.json (`.em_room_import.json`) makes a cut run resume and a
  second run upload 0 bytes; a file the node keeps at home in another room
  is hosted here without moving it (`elsewhere="host"`; `reference` and
  `move` on request). The report in json and md: uploaded, already there,
  references, missing, requests, the room's link.
  - **Moved here from EM Tools** (3bfdb93), the parts without `bpy`:
    `inventory` (+ `file_entries`, trees, `make_reference`), `node` (←
    `asset_upload` whole, `rooms_list`'s room and ops, `set_study_access`,
    `open_targets`; + `asset_reference`, the personal node's door), `access`
    (the renewal; `ON_RENEWED` instead of reaching into EM Tools, and
    `set_renewer` for a token from a command), `trust` (TLS verified with the
    system's roots). Their tests came too (`test_room_import_inventory`,
    `_access`, `_trust`).
  - The command: `python -m s3dgraphy room-import <em.json> --node <url>
    --room <id> [--dry-run] [--pack-tilesets 3tz] [--token-cmd …]`
    (`s3dgraphy/__main__.py`, new), and `api.room_import(...)`.
  - `tests/test_semantic_purity.py` declares the three transport modules as
    the importer's exception to «no network»; inventory and engine have none.
  - Measured on Templu Mare v3.2 against the dev node (the report of
    MICRO-ROOM-IMPORT), and three things learned there: **the room is created
    before any question about its files** — a HEAD on an asset through a room
    the node has not declared opens an empty working copy of it, and the
    sections written at its birth never reach that copy (every operation came
    back «the graph … is not in this study»), so a dry run on a room that does
    not exist asks the node nothing; **a refused operation fails the run** and
    is not remembered as seeded; **a hosted resource says its media type**
    when the graph did not (from the file's name; a declared one is kept) —
    a glb at `…/asset/sha256:…` without it was not a glTF for EMStudio's
    Space, which fell back to the `.blend` master.
  - **The two halves, for a client with a dialog** (MICRO-BRING-CHIAMA-IL-
    MOTORE, 15 October 2026 — EM Tools' Files and «Bring into a room» now
    call the engine): `prepare(em_json | container=…, base_dirs=[…])` creates
    (or takes up) the room and makes the plan from a study held in MEMORY
    (its graphs rewritten in place), `apply_choices(run, per_group=…,
    per_batch=…, per_item=…)` takes the person's choices and recounts the
    work, `execute(run, move=[ids], lots=[…], before_seed=hook,
    progress=cb)` does the rest: «Move here» only for what the person said,
    each confirmed lot of photos one acquisition (`bucket_acquisition`), and
    the client's hook — EM Tools publishes the scene's models there — called
    after the files are hosted and BEFORE the graph is seated, so they are in
    the one seeding (its counts and `filled` resources in the report).
    `room_import` takes the same parameters; `progress` is called in the
    caller's thread. A room's title from a graph named in several languages
    is its `default` name (it was the dict written out).
  - **A client's «Pause» and its bar** (MICRO-PORTA-IN-STANZA-DAL-MOTORE,
    16 October 2026 — EMStudio's «Bring into a room…» calls the engine
    through its bridge): `execute(…, hold=fn, on_bytes=fn)` (and
    `room_import`). `hold()` is called before each file and before each piece
    of a resumable upload (`node.upload_asset(…, hold=)`) and returns when
    the run may go on — after a wait the node is asked where the upload is;
    `on_bytes(n)` gives the bytes as the pieces are read out, from the upload
    workers.

- **`merge_graphs(container, graph_ids=None) -> (Graph, report)`**
  (`s3dgraphy.container`, + `api`; E.D., 12 October 2026, s3Dgraphy#36): one
  graph for the overall view of the graphs of a container. Nodes united by
  id (the identity of a node shared between graphs is its id, not its
  label), edges deduplicated by `(source, type, target)`, the links between
  the merged graphs resolved into ordinary edges. The report counts what was
  read, kept and folded, lists the links left out (other end not merged or
  missing), and names every node with the same id and different content in
  two graphs — which graph's version was kept, which fields diverge — and
  every edge whose attributes differ: it does not choose in silence. Reads
  only: the container is not touched, nothing is written to file. Measured
  on four saggi of the pyArchInit fixture with a shared document: the
  distinct relations are those of the one site graph, plus the two edges of
  each saggio's study.
- **`populate_container` copies the shared paradata into every graph, by
  design** — now said in its docstring: each saggio is a study of its own
  and its graph stays self-sufficient (documents, authors, epochs, places,
  with the same id); documents of two graphs may point at the same files,
  a study's document numbering is its own, no single register of documents
  in the container. `merge_graphs` is the overall view.

- **The code in the header of every graph** (E.D., 11 October 2026). In an
  em.json each graph section carries the study's code next to its
  `graph_id`: `graphs.<id>.code`, plus `code_proposed: true` while it is a
  proposal; written only when there is a code (the shelf and the DTC corpus
  have none). It is a MIRROR of `StudyNode.data.code`, written by
  `build_emjson` and checked by `parse_emjson`: when the two differ the study
  wins and the reader warns. A study without a code writes what
  `study_code` reads (the GraphML header ID, the em_id), and the reader puts
  a header code back in `graph.attributes['graph_code']` when nothing in the
  graph says one — so the code of a graph read by an older GraphML importer
  is no longer lost at its first em.json. Additive: a reader that ignores the
  key reads the graph as before; `SCHEMA_VERSION` stays 2.

- **The study's code is stable, the rapporti between saggi are kept, one
  saggio is one node** (giro dell'11 ottobre (2), decided by E.D. 11 October
  2026). Node datamodel 1.6.30 (`StudyNode.code_proposed`).
  - **The code never changes by itself.** `hdto.study_code` reads the
    study's `code`, then the GraphML header ID (`graph_code`), then the
    retired `em_id` (read only, the file is not changed). The GraphML
    importer writes the header `ID` on `StudyNode.data.code` (making the
    study when the file has none) and still keeps it in `graph_code` and
    `GraphNode.data.em_id`.
  - **`hdto.propose_study_code(graph, container=None)`** (+ `api`): when no
    code exists, ONE proposal is written — the site's initials (particles
    left out; one word: its first two letters) plus the two digits of the
    study's year, `-2`, `-3`… against the other codes of the container — and
    marked `data.code_proposed: true`; never recomputed. `confirm_study_code`
    takes the mark away (and may replace a proposal, never a confirmed
    code), `is_code_proposed`, `proposal_for`. `unit_label` proposes when
    there is no code (`propose=False` to only read).
  - **Links between the graphs of one em.json** (new module
    `s3dgraphy.links`, + `api.add_link`, `links_of`, `linked_graphs`): a
    rapporto towards a unit of another graph is a link of the source's graph
    with the address `{"graph_id", "node_id"}` — `Graph.links` in memory,
    `graphs.<id>.links` in the file, written only when there are some; a
    link whose other end is missing is kept and said. `populate_container`
    no longer cuts the rapporti between saggi: it writes them as links.
  - **One node per saggio** (and per area, settore…): with a grouping, the
    group takes the place of the importer's `loc::<column>::<kind>::<name>`
    (its edges move to the group, the id kept as `importer_id`).

### Fixed
- **A saggio's graph carries only the paradata its units reach** (E.D.,
  12 October 2026, s3Dgraphy#36). `populate_container` put a chain of
  paradata (property → extractor → document → author) into every saggio's
  graph, also those none of whose units cite it: `_part_graph` dropped only
  the nodes left without edges, and a chain cut from its unit (extractor ↔
  document ↔ author) held itself together. Now a node goes with a saggio
  only if its units reach it — along the edges as they point, and into a
  paradata group from its members. A document cited by two saggi is still
  copied into both; one cited only by another saggio is not. The toponym
  chain, the epochs, the georeference, and whatever no unit of the site
  reaches (a node without edges, a document tied only to an epoch) stay in
  every graph. On the four-saggio fixture with a shared document, the saggio
  that does not cite it has the 14 nodes it has without paradata (22
  before); `merge_graphs` gives the same graph as before.
- **The site graph wrote each unit's `has_first_epoch` twice** (s3Dgraphy#36).
  The pyarchinit importer writes it (`<unit>_has_first_epoch_epoch::…`,
  retargeted to the projector's epoch by `_adopt_importer_epoch`), then
  `_enrich_into` wrote it again as `hfe_<unit>_<epoch>`. `_enrich_into` now
  writes it only when the triple is missing, in the importer's form
  `<unit>_has_first_epoch_<epoch>` — the form of `BaseImporter`, `compact`
  and EMtools, and the one in the em.json files already saved; no reader
  looks edges up by these ids. On the fixture: 43 edges, 38 distinct →
  38, 38.
- **`graphml_writer._graphs_of_site` and a site nobody has** (Enzo, #25):
  with two graphs, asking for a site the model does not find («Gamma») gave
  both. With more than one graph, or one graph that has a site place, an
  unknown site now gives no graph; the inclusive fallback is kept only for
  a single graph without any site place.
- **`export_graphml` with a site without rows** (Enzo, #25): it wrote a
  GraphML with one node and no unit, silently. It now raises
  `GraphMLExportError(stage="filter")` «the site 'X' has no rows in
  us_table»; the second filter, which could never discard, is gone.
- **The projector made no rapporto edge** when the units are named
  `1.US3`: a rapporto names the `us` column, and the target was looked up by
  the node's name only (measured on `mini_volterra`: 0 edges). Looked up by
  `us` too, the area deciding between two units with the same number.
  `test_projector_recognizes_localized_su_wsu` passes.

### Added (earlier the same day)
- **The saggio with its place, the units in the site, the study's code**
  (giro dell'11 ottobre, decided by E.D. 11 October 2026). Node datamodel
  1.6.29, connections 1.6.40 (descriptions only).
  - **The saggio is a study and a place** (strada b): the projector keeps the
    `saggio` as a `LocationNodeGroup` (kind `study`) and now hangs it off the
    site (`is_in_location`, not primary); every projected graph declares its
    study (`hdto.declare_hdto`): a `StudyNode` `stratigraphic_excavation`
    with deterministic ids, at the saggio's place when the graph is one
    saggio, at the site otherwise, named after the saggio or the site, no
    code. `populate_graph(..., declare_study=True)`.
  - **`GraphProjector.populate_container(db, sito, groups=..., **kw)`**: one
    graph per saggio in a `Container` (ids `"<sito>|<saggio>"`), the units in
    no saggio in one more graph (id `sito`, the site's study); one saggio or
    none → the graph `populate_graph` makes. `graphs_at(container,
    site_place_id(sito, entity_uuid))` finds every graph of the site.
  - **`hdto.migrate_em_id` / `api.migrate_em_id`** and `hdto.legacy_em_id`:
    the retired «EM-ID» (`GraphNode.data.em_id`) becomes the study's `code`
    only when the study exists and has none; the em_id stays, no study is
    made, no code invented. `study_metadata` gains `code` (the study's,
    never the em_id; `em_id` stays on the card as it was).

- **The study made usable** (MICRO «lo studio usabile», decided by E.D.
  10 October 2026: the stratigraphic trench is a STUDY, the site is
  TOPOGRAPHY, HC1 is heritage only where recognised; studies hang off the
  place always, off an HC1 only when the heritage is recognised). Node
  datamodel 1.6.28, connections 1.6.39, translations 1.11.
  - New edge **`study_took_place_at`** (StudyNode → LocationNodeGroup,
    reverse `was_place_of_study`, `crm:P7_took_place_at`: HC9 ⊑ E65 ⊑ E7 ⊑
    E5 ⊑ E4, so the CIDOC term already exists and no em: term is coined),
    with ui_phrase and labels in 8 languages, not validated.
  - `StudyNode` gains **`study_kind`** (`stratigraphic_excavation` |
    `survey` | `documentation` | `other`) and **`code`** (GT16: given by the
    source or by the user, never derived). A `stratigraphic_excavation` is
    also `crmarchaeo:A9_Archaeological_Excavation`: declared per value in the
    field (`mapping.subclass_of_by_value`, the `subclass_of` form) and
    emitted by the RDF exporter as a second `rdf:type`.
  - New module **`s3dgraphy.hdto`** and its api wrappers: `declare_hdto`
    (idempotent, one node per `data.hdto_role`, EMStudio's roles, types and
    edges for what EMStudio writes, plus the role `place`; `about` optional;
    the twin's three states, registered ⟺ key), `read_hdto`, `graphs_at`
    (the graphs whose study took place at a place or inside it, up
    `is_in_location` — pyArchInit's site filter), `graphs_about`, `study_code`
    and `unit_label` (the label prefix comes from the study's code; no code,
    no prefix; the GraphML header ID is read only when no study says one, never
    its `MISSINGCODE`).
  - **The projector closes the toponym chain with the site**: a
    LocationNodeGroup (kind `toponym`, level `sito`) under the deepest
    administrative level, id `hdto.site_place_id(sito, site_table.entity_uuid)`
    — the node `declare_hdto` hangs a study off. Made even when no
    administrative level is known. The units keep their edge to the deepest
    administrative level.
  - `study.study_metadata` exposes **`studies`**: per member graph its study
    and its place, `None` when the graph does not say.

### Changed
- **The units are in the site, no longer in the comune**: the projector's
  `top_<us>_<…>` edge now targets the site's place (`is_in_location`, not
  primary), also when site_table has no administrative level.
- **`graphml_writer._filter_by_site` is gone**: `export_graphml(site_filter=)`
  chooses the site's graph with `hdto.graphs_at` (`_graphs_of_site`) and keeps
  its units and epochs (`_export_layer`), no longer the units that carry
  `attributes['sito']` — which only the PostgreSQL importer set, so the
  SQLite export came out with one node out of five. Without `site_filter` the
  whole projection is exported, as before.
- `study_code` documents that it never reads the em_id.
- **HC9 Study ⊑ `crm:E65_Creation`** in the node datamodel (was
  `crm:E7_Activity`), as `hdto_extension.ttl` and the official HDT-O RDFS
  (HDT_v2.0.1.rdf, ECHOES D7.1) say; **HC1 Heritage Entity ⊑
  `crm:E70_Thing`** (was `crm:E1_CRM_Entity`) in the node datamodel and in
  `hdto_extension.ttl` (v0.4), as the official RDFS says.

### Changed
- **The em.json no longer carries `y_pos` / `x_pos`** (MICRO y_pos, decided
  by E.D. 10 October 2026: «`y_pos` è un fossile del GraphML»). They are the
  coordinates of a node in the yEd drawing, which the GraphML importer reads
  to rebuild the chronology from the swimlanes and nothing after (measured:
  removing them after the import changes neither `chronology()` nor
  `validate()`). `emjson_exporter.GRAPHML_DRAWING_KEYS` leaves them out of
  `data` and out of each Master document's `instances` — a list of its own,
  not `CALCULATED_KEYS`, which are computed from the graph. The em.json
  importer drops them silently from a file an older writer made (Templu Mare:
  145, 134 in `data` and 11 in `instances`). EM-tools stopped reading them
  first (EM-blender-tools `2705f85`, order from the chronology), so an em.json
  opened there keeps its order. The GraphML importer still reads them.
- **`GroupNode` and its subclasses lose the `y_pos` argument**: only the
  GraphML importer passed it, and it now sets `attributes['y_pos']` itself.
  A group made anywhere else (projector, group store, an API) is born without.

### Fixed
- **A key named like a method no longer replaces the method on em.json
  import.** `is_canonical: false` on a Master document's instance went through
  `setattr` and turned `DocumentNode.is_canonical()` into a bool, then
  vanished at the next export (Templu Mare: 11 documents differed between
  em.json → graph → em.json and its repetition). It now goes to `attributes`,
  where the method reads it.

### Added
- **Documents and authors are spatiotemporal entities** (node datamodel
  1.6.27, connections 1.6.38, qualia 1.6.9, translations 1.10, em_visual_rules
  1.6.34, em.ttl 1.6.16; MICRO «le entità spaziotemporali», decided by E.D.
  10 October 2026: «documenti, autori e unità stratigrafiche sono entità
  spaziotemporali e dovrebbero avere tutto il potenziale e la formalità delle
  US»). The new block `spatiotemporal_entities` names StratigraphicNode,
  DocumentNode and AuthorNode (with AuthorAINode) and what they share: a start
  and an end (`absolute_time_start` / `absolute_time_end`), the lane where they
  begin (`has_first_epoch`) and the ones they last through
  (`survive_in_epoch`), their place in the sequence (`is_after`,
  `has_same_time`), an activity (`is_in_activity`). Edges WIDENED:
  `has_property.source += AuthorNode`; `has_first_epoch.source += AuthorNode`;
  `survive_in_epoch.source += DocumentNode, AuthorNode`; `is_after` and
  `has_same_time` source and target `+= DocumentNode, AuthorNode`;
  `is_in_activity.source += AuthorNode`. Matter stays between units: the
  physical relations, `changed_from`, `is_part_of` and `is_in_timebranch` are
  not widened. The chronology dates documents and authors with the same rules
  as the units (`Graph.CHRONOLOGY_TYPES`). A person's time reads with its own
  words: the qualia carry `owner_names` and the translations
  `label_author` / `label_author_ai` — «Data di nascita» / «Data di
  scomparsa», «Data di rilascio» / «Data di dismissione»
  (`datamodel_i18n.qualia_label(..., owner=)`). An author is shown as an
  instance in a paradata group like a document (`paradata_instances.authorship`,
  `paradata_view.view_instances`, kind `author`, badge `has_first_epoch`). New
  module `s3dgraphy.spatiotemporal` (`spatiotemporal_profile`,
  `is_spatiotemporal`, `time_label`), with `api.spatiotemporal_profile` and
  `api.is_spatiotemporal`. em.ttl: `em:survivesInEpoch` and
  `em:firstAttestedInEpoch` take the domain `crm:E77_Persistent_Item`. The
  shipped mappings are re-stamped. Additive: no field changes, no graph
  changes.
- **A property as a source** (connections 1.6.36, MICRO «la proprietà come
  fonte», decided by E.D. 9 October 2026: the trusses take the wood species of
  the fragments found, the upper parts of a temple the material of the lower
  ones). One extracts from the PROPERTY, not from the unit: the reader's
  extractor is `extracted_from` the MASTER — the property in its own unit — as
  it is a document. New module `s3dgraphy.property_source`;
  `api.owner_unit_of`, `api.read_property`.
  `extracted_from.target += PropertyNode` (`_note_property` WIDENED,
  `property_source_note`). The new block `paradata_reasoning` holds the EM
  words of the reasoning between properties, translated in
  `datamodel_translations.json` 1.7, section `reasoning` (en/it/de;
  `datamodel_i18n.reasoning_text`). A line from an extractor to a property is
  also what an old yEd provenance line drawn backwards looks like:
  `property_source.reads_as_source` tells them apart from the graph (a reading
  is an extractor that feeds ANOTHER property), and
  `connection_resolver.candidate_edge_types(..., graph=)` names
  `extracted_from` only then; without the graph it does not.
- **The instance is a view** (connections 1.6.37, translations 1.8,
  em_visual_rules 1.6.33, MICRO «l'istanza è una
  vista», decided by E.D. 9 October 2026, evening: «non ha nessun senso fare
  un'istanza nel triple store: è solamente una modalità grafica di
  rappresentare il grafo»). No instance node in em.json nor in the RDF: for a
  paradata group, every master outside it — a document or a property — that a
  reader of the group reaches is DRAWN inside it, with the badge of where it
  comes from (the property's unit, the document's epoch). One rule for every
  client, the block `paradata_instances` of `em_visual_rules.json`, read by the
  pure function `s3dgraphy.paradata_view.view_instances(graph, group_id)`
  (`api.view_instances`), which also gives the instance's id
  (`<master>##<group>`). A property instance STORED in the afternoon of the same
  day (a `PropertyNode` with `data.instance_of`) is folded onto its master when
  an em.json is read (`property_source.fold_stored_instances`, one warning
  line); the afternoon's `instantiate_property`, `master_of`, `instances_of`
  and `refresh_instance` are gone. A new connections version rather than
  1.6.36 revised in place: EMStudio had already vendored the afternoon's
  1.6.36, and one version must mean one content. In `paradata_reasoning`
  `property_instance` becomes `instance`, the badge says `{owner}` (a unit, or
  the epoch of a document), `refresh_instance` goes; the nine shipped mappings
  are re-stamped against 1.6.37.
- **The value read, and «the source has changed»** (MICRO «la proprietà come
  fonte», part 2). `read_property` keeps on the extractor what it read, flat
  like the passage a region quotes: `data.read_value` (the master's value) and
  `data.read_at`; asked again it re-reads. The diagnostic `source_changed`
  (`property_source.source_changed`, among the warnings of `api.validate`):
  the master's value is no longer the one the extractor read; it says so
  until a person re-reads. `api.reasoning_diagnostics` gives the records, each
  with the `code` of its words in the translations.
- **Who leans on what, and «source removed»** (MICRO «la proprietà come fonte»,
  part 3). `dependents_of(graph, node_id)`: for a unit, a property or a document,
  the chains that lean on it in cascade — its own properties,
  extractors, combiners, regions, the properties of other units, the heirs —
  each with its kind, the node it leans on and its depth (nothing similar
  existed: `diagnostics` attributes claims and finds stratigraphic cycles).
  `remove_keeping_trace`: the node stays with its name and last value, marked
  as the CRDT marks a deletion (`data.removed = {ts, by}`), the edges towards it
  live; em.json and the RDF round trip keep it, GraphML / Heriverse / RDF publish
  leave it out (`dissemination.live_view`), and the diagnostic `source_removed`
  names who still leans on it. `remove_cascade`: the node and what depends ONLY
  on it, the properties of other units kept and reported (`orphaned` when left
  without provenance). `reasoning_cycle`: a reasoning that comes back to itself,
  as the list of its properties. `crdt.compact_section` keeps a tombstoned node
  a live edge still reaches (it dropped it and left the edge dangling).
- **Two owners nobody declared: «Declare the inheritance»** (MICRO «la proprietà
  come fonte», part 4). The diagnostic `undeclared_owners` — two or more
  `has_property` not marked `inherited` — brought here from EMStudio's
  `compact.undeclaredOwners` (s3Dgraphy had the listing
  `ownership.shared_properties`, no diagnostic). Its two cures:
  `declare_inheritance(graph, property_id, original_owner_id)` marks the other
  owners `inherited` and moves the property, with the chain that serves only
  it, to the original owner's paradata group (the rule of `ownership.py`);
  `duplicate_per_owner(graph, property_id)` follows EMStudio's
  `duplicateForEachOwner` — combiners and extractors duplicated, the copies
  reading the same masters (documents, properties) as they are.
- **The continuity labels are read, in the ten languages that write them**
  (#25, pyArchInit). «Genera continuità» writes a localized pair into
  `us_table.rapporti` — «Continuità successiva a» / «Continuità precedente a»
  and its nine translations — for the relation that says a unit's life
  continues past the epoch it was born in. `parse_rapporti` did not know the
  pair, and an unknown label is skipped by design, so a site that used the
  feature projected those relations as no edge at all and said nothing. The
  pair joins `_REL_TERMS_BY_LANG` and `_REL_INDEX_EDGE_TYPE` as indices 10 and
  11, inside the table the suite already keeps in step, mapping to `is_after`
  and to `is_before` — the reverse *reading* the datamodel declares for it,
  exactly as `is_overlain_by` is for `overlies`. The mapping is one-way:
  *input* aliases only, nothing localized reaches the graph, and the labels
  shown to people stay with the datamodel's own translations. Tests in
  `tests/sync/test_rapporti_continuity_labels.py`.
- **A version of several files, and a version made again** (MICRO «i parametri
  diventano la ricetta della versione», E.D. 6 October 2026: for Heriverse/ATON
  the version is a glTF with its textures). `add_version` with several files
  (`packaging: file_set`) gives the version the url of its entry point — the
  `.gltf` a reader opens, where Heriverse looks (`data.url`) — and its media
  type; its checksum is the members digest, and adding the same set again is
  recognised by that digest (it compared the door's sha256 with the set's and
  refused the same bytes). `versions_of` takes the url from the entry point
  when the resource has none. `add_version(…, revise=True)`: other bytes at a
  level whose version shares the use make a REVISION of it — a new resource
  `was_revision_of` the version there, made by its own `lod_generation` step —
  and `versions_of` / `version_for` give the revision (the glb made for
  Heriverse on 6 October becomes a glTF with its textures at the same level).
  `planned_version` says the id before anything is written, so a tool can stamp
  a version before it is born. Tests in `test_asset_versions.py`.
- **The glyphs of the 3D objects** (em_visual_rules 1.6.32, MICRO grafo
  reattivo G9, 9 October 2026; drawings approved by E.D. on 6 October). The
  three Representation Models (`representation_model`, `_doc` — the checkered
  picture seen three-quarters, an image placed in 3D space — and `_sf`) get
  their own pictograms in place of three identical Font Awesome cubes and join
  `2d_render_glyph_types.types`; `proxy`, `tileset`, `container` (the RM
  container) and the versions `version:gltf`, `version:mesh`, `version:tiles`,
  `version:scene` come from the new table `2d_render_glyph_types.data_glyphs`,
  which resolves a node by its data (node type, `data.*`, the URL's extension or
  name), keyed like `dtc:<kind>`; the rule for a version's kind was measured on
  Templu Mare v2, where no resource carries a `data.format`. All in the DTC
  frame with the 2×2 checker of the EMtools icons (`accent`, never recoloured).
  `glyphs_from_svg` turns `data-frame="true"` into `frame: true` layers and
  writes each entry's `frameless_box`, so a consumer can draw the glyph without
  its circle below 24 px (`docs/drawing-a-glyph.md` §5); `glyph_sheet` shows the
  two variants side by side.
- **The index stays alive** (MICRO l'indice del grafo, 7 October 2026, issue
  #27 by Enzo Cocca: a 990-US pyArchInit site imported in 8.7 s and its GraphML
  export did not finish in 30 minutes). `find_node_by_id` and `find_edge_by_id`
  answer in O(1) always, from id maps `add_node` (with `overwrite=True` too)
  and `add_edge` keep up to date; the list setters, `remove_*`,
  `invalidate_indices()` and `_indices_dirty = True` mark them stale and the
  next lookup rebuilds them in one pass. Until now a lookup after a write
  scanned the whole list, so an import, which alternates the two, was
  quadratic; `find_edge_by_id` had no index at all. The structural indices
  (by type, source, target, source+type, target+type), when clean, are
  extended in place by `add_node`/`add_edge` and stay clean; the property
  indices, which read a description an importer may set after the edge, are
  rebuilt alone. A seeded random sequence of every kind of write checks after
  each step that every index equals the one rebuilt from scratch and every
  lookup returns the linear scan's object. The helpers a GraphML export calls
  per node — `get_extractor_nodes_for_node`, `get_document_nodes_for_extractor`,
  `get_combiner_nodes_for_property`, `get_connected_nodes_by_edge_type`, the
  two `get_connected_epoch_node*_by_edge_type`, and in the exporter the
  relations string, the paradata-image attachments and the SL_PD groups —
  read the indices instead of scanning every edge, and answer in the order of
  the edge list whether the index was clean or stale (a clean index used to
  give outgoing then incoming edges, a self-loop twice). Measured on the same
  machine before and after (min of three runs; every GraphML and em.json
  written byte-identical, with `uuid4` and the hash seed fixed):

  | bench | operation | before | after |
  |---|---|---|---|
  | synthetic, 1000 US + 10 epochs (7,011 nodes) | build | 3.02 s | 0.048 s |
  | | GraphML export | 16.07 s | 1.03 s |
  | synthetic, 2000 US (14,011 nodes) | build | 11.96 s | 0.094 s |
  | | GraphML export | 67.1 s | 3.21 s |
  | Basilica Iulia GraphML (2,958 nodes, 11,577 edges) | import | 2.84 s | 0.39 s |
  | | GraphML export | 3.29 s | 0.39 s |
  | | em.json re-read | 2.17 s | 0.10 s |
  | pyArchInit demo, 51 US | import + em.json + GraphML | 0.156 s | 0.109 s |

  What is left of a GraphML export at 2000 US is quadratic in two places,
  neither touched here: the transitive reduction (networkx, 2.1 s) and the one
  `append` of the swimlane into the root document (lxml, 1.1 s).
  The test suite runs in about 5 minutes (291 s and 304 s, two runs) instead
  of 7 min 16 s.
- **A contradiction in the matrix is reported at once** (#27). When the
  temporal graph is not acyclic, `TemporalInferenceEngine.transitive_reduction`
  enumerated every simple cycle (`list(nx.simple_cycles)`) only to print the
  first: on a matrix with redundant relations — A after B, B after C and A
  after C, as pyArchInit records them — one contradiction makes that count
  grow like Fibonacci (32 US: 3 s; 40 US: minutes). It now asks networkx for
  one cycle (`find_cycle`): a 200-US chain of that shape fails in 0.15 s with
  the same message, where the previous code was still running after 20 s.
  The likeliest cause of the 990-US GraphML export that did not finish.
- **#27 · the small points**. `PyArchInitImporter.parse()` closes its
  connection on a failure too, logs the failure with its traceback instead of
  printing it to stderr, and raises `ImportError` chained to the cause.
  `importer.base_importer.redact_dsn` replaces a DSN's password with `***`
  (user, host and database stay readable), and the importer's DEBUG lines go
  through it: a `postgresql://user:password@…` no longer reaches the log
  whole. `GraphMLExporter` prints nothing on stdout: progress at DEBUG, the
  summary at INFO, a cycle at WARNING, and the Temporal Inference Report, one
  line per redundant edge, at DEBUG.

- **Templu Mare v2 · the resolver reads a dataset folder as it is** (MICRO
  Templu Mare v2, 6 October 2026). `resources.locate.resolve_graph`: a resource
  of SEVERAL files (`has_file`) has no locator of its own and was «missing»; its
  state is now its files' (`on_disk` when every file is, `files` counts them, the
  note names how many are not). `resolve`: a datablock master
  `blend://<.blend>#<Type>/<name>` is where its `.blend` is (the file looked for
  like any other; the master's digest is the .blend's); `smb://`, `afp://`,
  `nfs://` are addresses elsewhere (an archive on a NAS cited without bytes):
  `reference_only`, not `missing`.
- **Templu Mare v2 · a version that only reduces its textures is a level, not a
  copy** (D1). `check_lod_levels` said «two levels for one mesh» for every web
  version made by «Prepare for a use…» at ratio 1: same vertices and faces,
  textures at 1024 px instead of 2048. Two versions with a measured
  `texture_side_px` of different sides are no longer that warning; the same
  mesh at the same side still is, against every earlier version of the asset.
- **H1/H4 · The version for a use: ONE rule, in Python and in JS** (MICRO
  Heriverse legge lo studio, decided by E.D. 5 October 2026: nothing is
  re-exported for a viewer, the viewer reads the study and picks the version).
  `resources.versions.choose_version(entries, use, prefer_level)` is the rule,
  pure and written in prose in its docstring: the uses tried IN ORDER, the
  candidates the versions (never the master) declaring the use, the level asked
  for if one is there, else the lightest (the highest `lod_level`, then the
  fewest `size_bytes`, then the id — never the order of the neighbours); no
  version for any use → the master, SAID in a `note`.
  `resources.versions.version_for(graph, asset_or_rm_id, use, prefer_level)` and
  `api.version_for` apply it from an asset, a version or a representation model
  (its `has_linked_resource` 3D resources). The cases are
  `JSON_config/version_for_cases.json` (1.1.0, 19 cases): the same table passes
  here and in Heriverse's copy (`tests/check-version-for.mjs`, run by
  `tests/test_version_for.py` when that checkout is beside this one).
  `versions_of` entries carry `size_bytes`.
- **H4 · Two uses for a version made for a viewer, `heriverse` and `aton`**
  (node datamodel **1.6.26**, em.ttl comment of `em:use`): the package on disk
  Heriverse, or another ATON app, opens offline. `VIEWER_USES` = heriverse,
  aton, web, realtime — the order a viewer asks. The shipped mappings are
  re-stamped against 1.6.26.
- **B3 · An edge towards a node of another graph of the study is refused, in
  the CRDT and in the reader, with one sentence** (MICRO lo studio in stanza
  nomina il grafo, 5 October 2026). `crdt.edge_outside_graph` is the rule and
  the sentence («the node '…' is in the graph '…', not in this one: an edge
  joins two nodes of the same graph, and a link between graphs does not exist
  yet»); `crdt.apply_op_to_section(…, study=)` and `api.apply_op(…, study=)`
  take the container the section belongs to (a room passes it), and
  `container.parse_container` hands it to the reader, which drops such an edge
  with the same sentence. Until now the CRDT took the edge and the reader then
  dropped it. An end that is in NO graph is not this rule and stays as it was —
  the CRDT takes the edge (its node may not have arrived: the result must not
  depend on the order, `crdt-parity.json` applies the ops reversed), the reader
  drops it. The link between graphs of one study (I-4) is still to build.
  Around it, in the other repositories: StratiGraph Server refuses a
  `graph_id` the study does not have, keeps the graph in the room's log and
  names it in the replay, and lets a room be born with the study's sections;
  EMStudio brings the whole study into a room and its operations name their
  graph; EM Tools names the graph when the room holds it.
- **A1 · The alternative labels of a unit, each with its source** (MICRO le
  decisioni della sera, 5 October 2026). Quale `alternative_label`
  (em_qualia_types **1.6.7**, contextual ▸ administrative), like
  `skos:altLabel`: the first quale declared `repeatable` — one PropertyNode per
  label, its source the ordinary chain (property `has_data_provenance` →
  extractor `extracted_from` → the document that uses the label), an optional
  `data.scheme` («scavo 2013», «tesi Demetrescu»). The unit's own label
  (area.settore.tipoNumero) does not change. `s3dgraphy.labels` and
  `api.add_alternative_label / alternative_labels / remove_alternative_label /
  find_by_label` (the search finds a unit by any of its labels). The RDF
  export also says `<unit> crm:P1_is_identified_by <label>` (an E41_Appellation)
  and `skos:altLabel "…"` (`mappings.unit_predicate`); the merger keys a
  repeatable quale with its value, so a label a re-imported table adds is
  `qualia_added`, never a change of another label. Labels in nine languages;
  golden `tests/fixtures/alternative_labels.em.json`.
- **W4 · The release builds the EM site.** Step 13 of `./em.sh release … --desktop`:
  after the desktop, with its countdown, `gh workflow run build.yml -R
  zalmoxes-laran/ExtendedMatrix-site --ref main`, its jobs watched, then
  https://extendedmatrix.org/tools/emstudio/ until it links the new tag's
  installers. The site reads the newest release that is not a draft at build
  time (`src/lib/upstream.ts`), so with a draft it says so and builds nothing.

- **V1 · One vocabulary of operations on every wire.** The Sidecar and the room
  speak the same operations, `crdt.OPS` (decision of E.D.). `crdt.ops_for_local_change`
  turns a store's change (`update_node` with `fields` or `patch`, `add_node`,
  `delete_node`, `add_edge`/`delete_edge` with a nested `edge`) into wire
  operations, and `crdt.validate_op` says, in a sentence, why something is not
  one; `crdt.local_change_for_op` is the reverse door for a store that speaks
  `update_node{patch}`, keeping the op's clock; `crdt.refusal_is_news` tells a
  refusal a person must read from «the state already knew». `LOCAL_VERBS` names
  the store verbs that never travel. The cases are
  `tests/data/op_vocabulary_cases.json`, which EMStudio's twin answers too.
  Measured cause: EMtools sent the room `update_node`, refused as «unknown
  operation 'update_node'», and the Sidecar's nested `edge` reached the room
  without endpoints.

- **D1 · The level, the uses and the measures of a version** (decided by E.D.
  4 Oct 2026, `TASSONOMIA-TIER-3D.md` §2). Node datamodel **1.6.25**, `em.ttl`
  **1.6.15** (section 19). The master is `tier = master` and has no level;
  `lod0` is the first workable version made from it, `lod1…lodN` count the
  `lod_generation` steps from LOD0. The level is COMPUTED from the chain
  (`resources.versions.lod_level_of`, `lod_steps`), never held in the graph:
  written only when the graph leaves (`data.lod_level` in em.json,
  `em:lodLevel` in RDF) and at load computed again and compared
  (`check_lod_levels`): a different value, or two versions of one asset with
  the same geometry («two levels for one mesh», San Pietro's Zenodo «LOD0» =
  the case study's LOD1), is a warning. `data.use` is a LIST of `analysis |
  realtime | web | mobile_ar | print | render | preview` (`em:use`, Voyager and
  3D Tiles correspondences in the datamodel's `_note`); seven measures of a
  version (`tris_per_m2`, `texel_density_dd` in the form of the
  Demetrescu-D'Annibale formula, `texture_count`, `texture_side_px`,
  `uv_ratio`, `reduction_from_lod0`, `geometric_error_m`) with their em: terms.
  `api.add_version`: `level` optional (default: the computed one), `use`,
  `measures`; `versions_of` lists the versions of versions too and gives
  `lod_level`, `use`, `measures`, `primitives`; a version is named after its
  asset. `ResourceNode`'s docstring says why the level is still not a field.
- **R1 · One resolver for the files** (`resources.locate`, `api.resolve_files`,
  `api.resolve_file`). A resource is its identity (sha256 + node id) and a list
  of positions; the resolver tries cache → known paths (the project's standard
  tree first) → node (`on_node(hex)`, the room's HEAD) → reference and answers
  a STATE: `on_disk`, `on_node`, `both`, `reference_only`, `missing`,
  `empty_copy` (a file whose bytes are zeros). A study-relative locator
  (`/DosCo/D.32.jpg`, `//DosCo/D.33.jpg`, `DosCo\D.02.jpg`) is read against the
  project: the false «absent» of D.32 is gone (measured on the copy of San
  Pietro).
- **C1 · The standard tree of an EM project** (`project_tree`,
  `api.create_em_project`, `api.em_project_reorder_plan`): `EM/` (em.json,
  `DosCo/`, `proxies/`), `RB/`, `SB/`, `RM/`, `README.md`, `LICENCE.md`, as
  measured on E.D.'s case studies. A new project gets it; an existing one gets
  a PREVIEW of the reorder, applied only with `confirmed=True` and never over
  an existing file.
- **I1 · One list of the states and their symbols**
  (`JSON_config/em_state_symbols.json`, `datamodel.state_symbols()`): for each
  state of the resolver, the node, the room, the sync, the role and «only here»
  an id, its meaning (it/en) and the reference glyph. The symbol and its
  meaning are standard; each tool draws its own version.
- **N1 · Find a node** (`tools.node_finder`): this computer (the personal node
  :8777, the dev stack), the local network through `dns-sd` (macOS) or
  `avahi-browse` (Linux) — no new dependency, and «cannot browse» said when
  neither is there —, the saved and the typed ones; each probed (`/health`,
  `/v1/auth-config`: version, profile, ways in) and one sentence of what to do.
  EMStudio's bridge and EM Tools call the same function.
  After 1.6.0.dev35: the address is read from the TXT record too
  (`node_finder.url_of`: `scheme`, default `http`, and `path`), so the dev
  stack that `fcn-up.sh <host>` announces (`scheme=https path=/em` on Caddy's
  port) is found as `https://<host>:8443/em` and not as an `http://<host>:8443`
  that never answers; the personal node's `path=/` stays a bare address.
- **D2 · The scene's rotation is measured from the GRID north** of the CRS:
  `GeoPositionNode` writes `data.rotation_reference = "grid"` (set on load
  when a document does not carry it); the docstrings said «geographic north».

### Fixed
- **The projector finds its nodes by `node_uuid`, not by label** (#25, with
  E.D.'s diagnosis of 9 October). `_propagate_node_uuid_and_us` matched a row
  to its node by `name == str(us_table.us)`. Since 1.6 the importer names
  nodes from `node_name_template`, so the row's `'1'` never met the node's
  `'1.US1'` and no row matched; the fallback node it then built could not be
  added either, its id being already in the graph, so **every row was dropped
  in silence** and a projected graph carried no `us`, `area`, `unita_tipo` or
  `node_uuid` in `attributes` at all. The match now keys on the identity the
  importer already gave the node — the row's `node_uuid` is its `node_id` —
  and falls back to the name for graphs built outside the importer. A paradata
  row keeps its own path, which builds it a freshly typed node on purpose:
  binding it to the generic unit would alias the edges `_enrich_into` has
  already added onto a document or combiner class (Bug N). The label itself is
  unchanged and stays what it is: in Blender two nodes cannot share one, so
  across sites it also carries a site code (`TM16.1.USM100`), and a label is
  not something to parse back into columns. `strip_us_prefix` stays as the
  last resort for a graph that arrives with labels and no attributes, and now
  reads the unit type in the last dotted segment (`1.US1` → `1`,
  `TM16.1.USM100` → `100`) before falling back to the whole name, which is how
  the paradata codes are written (`D.4001` → `4001`); a name whose dot belongs
  to the value (`12.3`) is left alone rather than truncated.
  **14 of the known failures turn green** — all of
  `test_groups_export_em_template.py`, `test_update_preserves_unmapped_columns`,
  `test_sql_update_when_flag_enabled` among them — with no new failure, and
  `scripts/known-test-failures.txt` goes from 29 entries to 15.
  `test_round_trip_preserves_mapped_fields` stays, and now fails on its real
  cause: the serialiser writes `'>>'` where the column said `'copre'`. Tests in
  `tests/sync/test_projector_propagates_by_node_uuid.py`.
- **The PostgreSQL test suite runs again** (#25, pyArchInit). None of it had
  run for a long time: with no PostgreSQL the fixtures skip, so in CI nothing
  showed, and on a machine that has one all 17 of those tests failed — which is
  why none of them is in `scripts/known-test-failures.txt`. What was wrong, in
  the tests and the fixtures only: `test_ingest_pg.py` built nodes with
  `StratigraphicNode(…, data={})`, a kwarg the constructor no longer takes;
  `test_group_store_pg.py` called `add_group(group_uuid=…)`, which now mints
  and returns the uuid7 itself; `conftest_pg._apply_pyarchinit_schema` declared
  `site_table.descrizione` while the ingestor's site auto-creation writes
  `definizione_sito`, and added nothing to a test database an older copy had
  already created, so the columns added since are now stated one by one with
  `ADD COLUMN IF NOT EXISTS`; `pg_with_volterra` mirrored **all 149 tables** of
  the spatialite fixture into PG, which cannot work (the virtual `SpatialIndex`
  and the `idx_*` R*Tree triples cannot be reflected without mod_spatialite,
  and an R*Tree shadow table carries a column `xmin`, which PostgreSQL refuses
  as a system column name) and now mirrors the three the bridge reads, aligning
  their columns with the fixture's so the INSERT does not stop on the first
  column PG has not; four tests read the mirrored rows while asking for
  `"Volterra"`, where the fixture's site is `TestSite`;
  `test_node_uuid_backfill_pg.py` tested the migration that *adds* `node_uuid`
  from a fixture that created the tables *with* it, so no `ALTER` was ever
  issued and the mid-flight-failure test could not raise — it now starts from
  the un-migrated state and puts the column back afterwards, the session's
  schema being shared; and `test_pg_smoke.py` asked `us_table` for an exact
  column list, which a database shared by the whole session cannot promise, so
  it asks for the Foundation columns as a subset.
  **29 of the 32 PG tests pass, and no test errors at setup any more (there
  were 8).** Of the three left, one was already known; the two others ran for
  the first time and are now in `scripts/known-test-failures.txt` with their
  cause: `site_filter=` empties the export on SQLite, because `export_graphml`
  projects with `strict_schema=False` — which skips
  `_propagate_node_uuid_and_us` — while `_filter_by_site` matches on
  `attributes['sito']`, which only the PostgreSQL importer sets by itself. On
  the same fixture, `site_filter="TestSite"` gives 1 node where no filter gives
  19, and 8 on PostgreSQL.
- **One epoch per (periodo, fase), and only this site's** (#25, pyArchInit).
  Two things met in the same place in `GraphProjector`. The pyarchinit importer
  already builds an epoch node per periodisation row,
  `epoch::<sito>::<periodo>::<fase>`; the projector then built its own,
  `epoch_<p>_<f>`, for the same row — the same period in the graph twice. And
  its periodisation query carried no `WHERE sito`, where the `us_table` query
  ten lines below already had one, so on a multi-site database it read every
  site's rows: a period the site does not have arrived, and the name of a
  period it does have came from whichever site happened to win. Measured on
  pyArchInit's ten-site demo, where ten translations of the same twelve
  periods live side by side: «Scavo archeologico» had 12 periodisation rows and
  **24 EpochNodes, 12 of them named in another language**; it now has 12 and no
  repeated name. `_adopt_importer_epoch` folds the importer's twin into the id
  this projector mints — which stays the canonical one, because the round-trip
  and the tests key on it — retargeting its edges, dropping one that would
  become a duplicate, and removing the twin; it does nothing when there is no
  twin, which is every path that did not come through the pyarchinit importer.
  No edge is left pointing at an epoch that is gone (measured). pyArchInit can
  drop its own `_fix_epochs` merge pass. Tests in
  `tests/sync/test_projector_epochs_once_per_period.py`.
- **`group_store.add_group` keeps what the constructor put in `attributes`**
  (#25, pyArchInit). The same pattern as the two places in `graph_projector`
  fixed on 9 October: `node.attributes = {…}` replaces the dict the
  constructor filled instead of updating it. **Measured, and worth saying
  plainly: nothing observable breaks today.** On an `ActivityNodeGroup` the
  only key the constructor sets is `y_pos`; it is not serialised to the
  groups GraphML, and reading the file back reconstructs the node, so the
  `GroupStore` round trip — `add_group` → file → `read` / `list_groups` —
  comes out identical either way. What this closes is the next attribute the
  class gains: `LocationNodeGroup` already carries `kind` and `propagation`
  from its constructor, and a group built that way here would lose them in
  silence, which is exactly how the em.json `kind` went missing. So the test
  pins the invariant rather than a symptom, on the node as `add_group` builds
  it — the only place it is observable — and compares its keys against a
  freshly constructed node's, so it keeps working when the class grows.
  Tests in `tests/sync/test_group_store_keeps_constructor_attributes.py`.
- **The graph's own scaffolding is not an excavated unit** (#25, pyArchInit).
  `ContinuityNode` and `GraphNode` were missing from `_NON_STRAT_TYPES`, so
  `GraphIngestor.populate_list` wrote them into `us_table` as units: a graph
  that had been through `transforms.materialize_continuity` left rows like
  `us = '_synth_BR_1'` in the archaeologists' sheets, and the node standing
  for the document left a row whose `us` was the site's own name. Neither has
  a row in `us_table`, nor an `unita_tipo` that would fit it. A round trip
  through GraphML or em.json can also hand the diamond back as a plain
  stratigraphic unit, with only `_synth_BR_<label>` left to recognise it by,
  so `_is_synthetic_node` checks the name, the node id and `attributes["us"]`
  in both loops. Tests in `tests/sync/test_ingest_skips_synthetic_nodes.py`.
- **A restored PostgreSQL dump can be written to** (#25, pyArchInit).
  `pg_restore` copies the rows with their primary keys and does not reset the
  serial sequences, so the first auto-key INSERT asks for a value the table
  already holds: `GraphIngestor.populate_list` died on
  `periodizzazione_table_pkey` while creating the epochs of a new site, and
  the whole ingest rolled back — on such a database the site could not be
  populated at all. `_resync_pg_serial_sequences` now realigns the sequences
  of `us_table` and `periodizzazione_table` to `MAX(pk)` before anything is
  written, each inside its own SAVEPOINT so a schema without one of those
  tables does not abort the transaction, and a no-op on SQLite, whose
  `AUTOINCREMENT` corrects itself. It reads no row and writes none, so
  nothing already in the table moves or is renumbered. Tests in
  `tests/sync/test_ingest_pg_sequence_resync.py`, measured against a
  PostgreSQL 17 whose periodisation rows hold the keys 1..3 with the sequence
  at 1.
- **A graph delivered to another site lands there as a copy, and `node_uuid`
  is never rewritten** (#25, pyArchInit). `GraphIngestor.populate_list` looked
  a node up with `WHERE node_uuid = :uuid` and no site, then wrote
  `sito = <target>` over the row it found: importing into site B a graph built
  for site A *moved* A's rows into B, and the site the graph came from was
  emptied — what pyArchInit's users reported as «l'import azzera le US». The
  lookup now resolves the row for the target site (`_resolve_target_row`):
  same site → UPDATE in place, which keeps the export → edit → reimport
  round-trip idempotent; another site's row → never touched, and the search
  moves to the natural key `(sito, area, us, unita_tipo)` inside the target,
  so a copy already there is updated and a copy that is not yet there is
  INSERTed with a fresh `uuid7`; unknown anywhere → INSERT keeping the
  identity the graph carries. `node_uuid` is an identity and not a payload, so
  it is excluded from the selective UPDATE and from the change detection: a
  copy matched by natural key has an identity of its own by design, and the
  difference is not a change to apply. Measured on a two-site copy of
  `mini_volterra`: delivering `AltroSito`'s graph into `TestSite` left
  `AltroSito` at 5 rows byte-identical (it used to drop to 0), `TestSite` went
  to 10 with five new `node_uuid`s, and a second delivery changed nothing.
  Tests in `tests/sync/test_ingest_cross_site_copy.py`.
- **`get_extractor_nodes_for_node` compared `edge.edge_source` with the edge
  types** (#27), so its first loop, the extractor as the source of a
  provenance edge, never matched. Fixed. The set it returns cannot change (its
  third loop found the same extractors later); a node with extractors on both
  sides now gets the sources first. No GraphML of the fixtures or of the
  benches changed.
- **The projector's groups keep their `kind`, and a SQLite projection keeps
  only its site** (#25, Enzo Cocca's report and reproduction of 7 and 9
  October). `GraphProjector` replaced `node.attributes` of the groups it builds
  — the toponym chain and the group-spec groups — instead of updating it, so
  the `kind`, `propagation` and `y_pos` the `LocationNodeGroup` constructor puts
  there for the serialisers were lost: em.json wrote the group without
  `data.kind` and reading it back failed («kind must be one of …») and degraded
  the node to `Node`. Now an update. The SQLite branch built
  `PyArchInitImporter` without `filters={"sito": sito}` (the PostgreSQL branch
  already selects `WHERE sito = :sito`), so one site of a multi-site DB brought
  the units, documents and epochs of the others: on the pyArchInit demo DB
  (ten sites), «Scavo archeologico» goes from 210 units / 342 documents / 132
  epochs to 51 / 87 / 24, the numbers Enzo measured with his patch. pyArchInit
  can drop its kind shim and its filter context manager. Tests in
  `tests/sync/test_issue25_group_kind_and_site_filter.py`.

### Changed (the release)
- **W2 · Step 7 waits for PyPI too.** Every `pip install`/`pip download` of a
  version just published (step 5's clean venv, step 7's `./em.sh rebundle`,
  dtcstamp download and `.venv` install) goes through `from_pypi`, the retry of
  steps 4 and 5, and each «not yet» says «PyPI does not show it to this pip
  yet». Measured on 4 Oct with dev34: step 7 fell at its one attempt minutes
  after step 4 had seen the version.

## [Unreleased, older part] — after 1.6.0.dev29

Everything in this section came after `069fb1a` (tag `v1.6.0.dev29`).
Needs dtcstamp **0.1.4** (the `psx://` cross-checks of
`tests/test_psx_locator.py`, which skip on an older dtcstamp, and
`stamp_identity` reading `digest_covers`).

**The decisions of E.D. on the dev29 report** (2 October 2026, MICRO le
decisioni della dev29). Datamodel: node datamodel **1.6.24**, visual rules
**1.6.31** (text only), translations 1.6 (section `packagings` added),
`em.ttl` **1.6.14** (section 18); connections and qualia unchanged.

### Added (the decisions)
- **D1 · Where a download came from** — `how.acquisition.retrieved_from`
  (a DOI as `https://doi.org/…`, or a URL) is
  `DTCAcquisitionNode.retrieved_from` in the datamodel and `em:retrievedFrom`
  in RDF (an `xsd:anyURI` for a URL), out and back.
  `dtc.acquisition_origin(node)` reads it from `data.acquisition` (an absorbed
  stamp) or `data` (bucket_acquisition's facts), and `emit_stamp` carries it
  from either. **Optional in the format**: `validate` warns «download without
  origin» for a `download` that does not say it, never an error.
- **D2 · One act = one process_id** — the 32-output test of dev29 stays the
  proof (`tests/test_dev29_one_act_n_outputs.py`); the composer's side is
  EMStudio's.
- **D4 · The digest of a set has its own term** — `em:membersDigest`
  (em.ttl, `ResourceNode.properties.members_digest`, exporter and importer)
  beside `em:checksum` + `em:digestCovers "members"`, which stay. A TTL with
  only the new term reads back as a file set. Round trip measured: San Pietro
  177/177 nodes and 328/328 edges, the RB of Segni 16/16 and 14/14.
- **D6 · A licence's name and type that disagree** — `validate` warns
  «license name and type disagree» (compared only when the name is itself a
  licence code), without rewriting the graph.
- **D7 · The Metashape reader's questions** — a chunk referenced only by the
  GPS of its cameras is placed **absolute**, with a `GCPSetNode` of
  `control: camera_positions` (each point a photograph, `accuracy_m` the
  accuracy the project records for the cameras: 10 m on San Pietro), and
  `validate` warns «georeferenced only by camera GPS»; with fewer than three
  camera positions it stays local. The digest of a master inside the project
  (`mesh.ply` in `model.zip`) is the node's `content_digest`, compared and
  never verified by downloading. Photographs whose folder is a directory
  resource of the graph — recognised by the folder's content digest
  (`resources.files.directory_for_folder`) — become its members (`has_file`,
  role `member`, relative path on the edge) instead of one resource each: on
  San Pietro the 204 Canon photographs are the night's `res:sp-canon24`, and
  the members digest of the 204 files recomputes its content digest exactly.
  The exception of `tests/test_semantic_purity.py` for the reader, and the
  name «Agisoft Metashape» without an edition, are confirmed.
- **A1** — `api.resolve_resource` answers for a DocumentNode too (its url).
- **A2** — `resources.em_id_of(name)`, the public reading of the DosCo id.
- **A3** — the packaging vocabulary in the datamodel
  (`ResourceNode.properties.packaging.values/labels`) and in the translations
  (`packagings`, nine languages, not validated); `datamodel_i18n.packaging_label`.
- **U5** — `language.confirm_recognised_language`: a recognised language,
  confirmed by a person, is written as `data.lang` only — no `ai_assisted`, no
  record. The one explicit exception to the AI marker, in the code and in the
  datamodel (`Node.properties.lang`).

### Changed (the decisions)
- **D5 · confirmed** — the block of an acquisition from 4 members, lanes named
  by their step (EMStudio), and `texturing` = projection AND baking of the
  photographs onto the mesh, one act (visual rules 1.6.31); the baking of
  levels of detail in Blender stays `lod_generation`. The «until E.D. says
  otherwise» is gone.

### Changed (the release)
- **R1 · step 0, the downstream proof** — `./em.sh release` builds the wheels
  of the working tree (and of dtcstamp with `--dtcstamp`) in
  `/tmp/em-release-<V>-prova/` and runs each consumer's tests on them in a
  temporary venv BEFORE the bump: EM-blender-tools and stratigraph-server
  (pytest), EMStudio (sync + `check:datamodel` on a scratch copy, then
  `graphml2em.py`), stratigraph-templates (`registry-snapshot` + `validate` on
  a scratch copy). A failure not in that repository's `known-test-failures.txt`
  stops it with the repository, the test and the first line of the error; a
  test red by construction until a later step (EMtools' fingerprint, rewritten
  at step 7) is said as such. It writes nothing, so `--dry-run` runs it. On
  2 Oct 2026 step 7 found EMtools red after dev29 was on PyPI.
- **R2 · a wait that reads** — the waits on publish.yml (steps 2 and 4) and on
  release.yml (step 11) print every 30 s the jobs, their state, the step in
  progress and the times, with the expected end from the last three
  successful runs; GitHub's annotations come after, as «GitHub's warnings».
  Step 4 dispatches publish.yml itself (as `./em.sh publish` did) to watch it.
  Step 11 ends with the release's URL, its assets and their sizes.
- **R3** — the workflows on Node 24 actions (checkout v5, setup-python v6,
  upload-artifact v6 — v5 is still node20, measured) and `ubuntu-24.04`.

### Fixed
- **A licence read with its name only got the type CC-BY-NC-ND** —
  `LicenseNode`'s default. Measured on San Pietro (D6): the GraphML declares
  `LICENCE:CC-BY-ND`, the em.json writes the node with its name only, and
  reading it gave it the stricter type. A licence with no type stated now
  takes its name as its type; an unnamed one none. (San Pietro's saved
  em.json keeps the type it was given: the graph is E.D.'s.)
- `resources.files.add_file` no longer gives a directory or a file set the
  implicit one-file form: the first member overwrote the digest of the whole
  (measured on the Canon folder of San Pietro).

### Added
- **The Metashape reader** — `s3dgraphy.importer.metashape_project`:
  `read_metashape_project(psx)` reads a `.psx` and its `<name>.files/` with the
  stdlib only (Metashape absent): sensors with EXIF make/model, photographs
  (enabled, aligned, dates, found on the disk or not), CRS (WKT, EPSG, kind),
  markers with their projections, the assets with their counts (faces and
  vertices from `doc.xml` and from the header of `mesh.ply`, tie points, depth
  maps) and the **operations** in order with Metashape's parameters, typed. A
  model that carries another model's BuildModel is a derived copy; with
  3DSC's `3dsc_workflow_lod0_mode=decimated` it is the LOD0
  (`lod_generation`, technique `decimation`). Nothing the project does not
  record is filled in; whatever cannot be read is a warning.
  `metashape_to_dtc(project, graph, chunk=…)` writes one acquisition per
  sensor, one act per operation (`declare_derivation`), the outputs as
  `psx:<uuid5>` masters and the placement of each mesh
  (`build_photogrammetry_delta`, `absolute` only with a CRS and ≥3 enabled
  markers). The address and the id are 3DSC for Metashape's. Measured on San
  Pietro (`sanpietro_LOD0.psx`): 273 photographs (69 + 204), 217 aligned, six
  acts, LOD0 11 656 593 faces, EPSG:7791.
- `./em.sh metashape <psx> [--chunk N] [--out file.em.json]` (and `em.bat`).
- `resources.resolver.make_psx_locator` / `parse_psx_locator`, the sixth
  `LOCATION_KIND` `psx_asset` — the twin of `blend://`, the form of
  `dtcstamp.psx_locator` (case 28). A shelf reads it as `disk`;
  `effective_tier`/`effective_packaging` read it as `master`/`datablock`.

### Changed
- `tests/test_semantic_purity.py` declares one FORMAT READER
  (`importer/metashape_project.py`) that may name the engine, with the reason
  and a test that keeps it a reader (stdlib imports only, not reached from
  `photogrammetry/`). The rule for every other module is unchanged.
- `pytest` registers the `slow` marker.

## [1.6.0.dev29] — tagged `v1.6.0.dev29` (commit 069fb1a)

Everything in this section came after `404d73b` («Bump version: 1.6.0.dev27 →
1.6.0.dev28», on PyPI 2026-10-02). Measured on the two Zenodo records of Segni
(San Pietro 7463167, Ninfeo 7463211) by the night of 1 October
(`_datasets/SegniSanPietro/_lavoro-claude/`). Datamodel at this point: node
datamodel **1.6.23**, connections 1.6.35 (unchanged), qualia 1.6.6
(unchanged), visual rules **1.6.30**, translations 1.6 (two labels added),
`em.ttl` **1.6.13**; fingerprint from `sha256:51db4ecc…93a4` (dev28) to
`sha256:027b2eead5a2b9986f83b81ff75c81aa2c27272e5539b83cb733595c956795cb`.

### Added
- **One act, N outputs**: `declare_derivation(graph, outputs=[…], inputs=[…],
  act_name=…)` writes ONE `DTCProcessNode` with a `dtc_had_output` per output;
  its id comes from `act_name` (graph-scoped) or from the sorted outputs, so
  the 32 blocks of a tiling stamp one `how.process_id` and a rerun adds
  nothing. The one-output signature and its id are unchanged.
- **The stamp of a file set**: `add_resource(packaging="file_set", files=[…])`
  writes the members digest (`dtcstamp.members_digest`) as `checksum`, with
  `digest_covers: members`; `add_file` / `remove_file` keep it current;
  `emit_stamp` emits `digest_covers: members` and `self.members` in the form
  of `dtcstamp.new_file_set_stamp` (measured: the stamp of the Segni RB passes
  `dtcstamp.verify_members` on the real files); absorbing it writes the files
  back. `resources.files.file_set_members`, `refresh_members_digest`.
- **«Not georeferenced»**: `api.georeference_state` (`undeclared` ·
  `legacy_default` · `declared`), `api.read_shift` (a SHIFT.txt such as
  `EPSG::3004 2355500 4617500 0`), `api.declare_georeference`; `validate`
  says an undeclared graph in `info` and a 4326-with-zero-shift graph in
  `warnings`, without rewriting it.
- **The EM sourcelist template**: the registered mapping `em_sourcelist_it`
  (sheet «sources», header in row 2, Nome / Descrizione / Url / Tipo);
  `api.registered_mappings`, `api.recognise_mapping`; `sheet_header` tries the
  registered mappings when none is chosen.
- **Vocabulary** (visual rules 1.6.30, proposed from San Pietro and confirmed by E.D. on 2 Oct 2026):
  `dtc_kinds.output.image_set` (glyph 09_photos) and
  `dtc_kinds.process.texturing` (glyph 03_mesh), in the nine languages.
- **RDF**: seven `em:` terms (em.ttl 1.6.13, section 17) — `em:packaging`,
  `em:tier`, `em:digestCovers`, `em:contentDigest` on a resource,
  `em:technique`, `em:parameters`, `em:software` (rdf:JSON) on a DTC step.
- `./em.sh release`: no pager in any subprocess; step 5 waits for PyPI with
  step 4's cap; the EM-blender-tools fingerprint rewritten at step 7 is the
  release's own; at the end it says whether EMStudio's release is a draft and
  prints `gh release edit <tag> --draft=false` without running it.

### Changed
- **`dtc_kind` not given stays absent** (node, stamp, re-absorption): it fell
  on `transformation` until dev28.
- **A new graph has no `epsg`** on its GeoPositionNode (it was 4326 with a zero
  shift, «WGS84 at 0,0»); `georeference_scene` refuses an undeclared graph and
  says how to declare it.
- `bucket_acquisition` recognises the acquisition every member already came
  out of (the lot of a set of stamps) instead of budding a second one.
- The TTL round trip of a DTC chain is whole: `prov:wasInformedBy` between two
  DTC events reads back as `dtc_had_input` (4 edges of San Pietro were lost),
  the seven fields above come back, a legacy `members_digest` equal to the
  checksum leaves as `digest_covers: members`; `import_rdf` no longer takes
  the graph-self node for a second graph. The `blend://` locator stays out.
- The rapporti parser is `s3dgraphy.rapporti` (re-exported by
  `s3dgraphy.sync.rapporti`): a .graphml imports without SQLAlchemy.
- A mapping's sheet is found without case; the mapped importer no longer
  prints a traceback before raising.

## [1.6.0.dev28] — 2026-10-02 (PyPI; commit 404d73b)

Everything in this section came after `83d99dc` («Bump version: 1.6.0.dev26 →
1.6.0.dev27», on PyPI 2026-10-01). Decisions of E.D. (1 Oct 2026) on the dev27
report: the four gestures of whoever exports, the language at birth in the op
(decision 12), the access mode stamped by the relay (decision 13), the local
identity of EM Tools (decision 17). Datamodel at this point: node datamodel
**1.6.22**, connections 1.6.35 (unchanged), qualia 1.6.6 (unchanged), visual
rules **1.6.29**, translations 1.6 (four labels added), `em.ttl` **1.6.12**;
fingerprint from `sha256:adf75ab9…a332` (dev27) to
`sha256:51db4eccac2e83518fa7743c0585d1022ec3b776fe0b956c29e7111e86d493a4`.

### Added
- **Four process kinds** in `dtc_kinds.process` (visual rules 1.6.29):
  `export`, `lod_generation`, `tiling`, `packing`, with labels in the nine
  languages. They reuse existing glyphs (17, 15, 00, 17) and, like every
  process kind, declare no `mapping`: a step is the crmdig:D7 of
  DTCProcessNode. EM Tools and 3DSC wrote these gestures `format_conversion` /
  `decimation` / `transformation` until now; those stamps stay true.
- **`crdt.stamp_auth(op, auth)`** (and `api.stamp_auth`): the op as a relay
  forwards it, with the access mode read from the sender's token written over
  every place an op can carry one — `op.auth`, a payload's `*_auth`, an
  `update_field` of `data.*_auth`. Returns `(op, outcome)`, outcome `stamped` ·
  `kept` · `corrected`, for the relay to count. `auth=None` removes the
  client's declaration.
- **The access mode `declared`** (`editorial.AUTH_MODES`, node datamodel
  1.6.22, `em:authMode`): an iD typed in a tool's preferences and checked by
  nobody, attested by nobody — EMStudio's declared identity, EM Tools' local
  identity.
- `crdt.is_text_node`, `crdt.op_language`, `crdt.language_fallbacks`,
  `OpResult.language` (`op` · `study_fallback` · `none`; in `as_dict` only
  when set).
- `./em.sh release <V> [--dtcstamp X] [--desktop]` (`scripts/release.py`,
  repository tooling, not in the wheel): the round dtcstamp → bump → publish →
  proof from PyPI → propagate → EMtools → StratiField's pin → the pin commits
  → push → EMStudio's desktop, each step skipped when it is already done (read
  from the repositories and PyPI, no state file), `--dry-run`, and
  `./em.sh release status`.

### Changed
- **The language a node is born in travels in the op** (decision 12).
  `make_op("add_node", …)` of a node with a text (every type but resources,
  files, translations, the graph-self, regions, shapes, positions) without
  `data.lang` raises: the producer decides it once — `und` when nobody knows —
  and every copy of a room writes the same. Measured before: the CRDT read
  the study language of the section that RECEIVED the op, so two copies with
  two study languages wrote two languages for one node. An op without
  `data.lang` is now an OLD op: the CRDT still applies it with the study
  language (the reading of `ad0bd61`), says so (`OpResult.language =
  "study_fallback"`, or `"none"`) and counts it (`language_fallbacks`). An
  invalid tag is still refused by the CRDT with its reason. The connector seam
  (`contract.connector.apply_delta`) is a producer and puts the study language
  or `und` in its ops.

### Not changed
- The pin `dtcstamp>=0.1.2` stays until dtcstamp 0.1.3 is on PyPI (the
  parent's state, the revision and the parents' hints are additive: 0.1.2
  reads them).

## [1.6.0.dev27] — 2026-10-01 (PyPI; commit 83d99dc)

Everything in this section came after `f9726af` («Bump version: 1.6.0.dev25 →
1.6.0.dev26», on PyPI 2026-10-01). Decisions of E.D. (1 Oct 2026): «il testo, la
risorsa e la selezione» (where the original text lives, `data.lang` at birth,
identical copies as addresses, the realignment with `was_revision_of`) and
«l'accesso sul campo» (one user = one ORCID; offline, the iD and a password of
the node). Datamodel at this point: node datamodel **1.6.21**, connections
**1.6.35**, qualia **1.6.6**, visual rules 1.6.28 (unchanged), translations 1.6
(unchanged), `em.ttl` **1.6.11**; fingerprint from `sha256:0be1dcff…` (dev26)
to `sha256:adf75ab96734a07e6014420c36e6a000c7e835b6c94783e66edbdfb3f940a332`.

### Added
- **`data.lang` at birth, for every writer** (rule A1): a node with free text
  born from an importer, from `api` or from the CRDT carries `data.lang`
  whenever the language is known — the source's, the declared one, or the
  study's at that moment — ALSO when it is the study's; when the study's
  language later changes, the nodes already written stay in theirs. An unknown
  language is never invented. One place: `language.birth_language`,
  `stamp_birth_language`, `stamp_born_nodes`. Writers: `declare_source_language`
  (mapping and xlsx imports), the `api` writers that create nodes
  (`place_reading`, `create_annotation_paradata`, `create_geometry_proxy`,
  `import_aton_scene`, `write_ai_draft`, `declare_derivation`), and the CRDT's
  `add_node` of a NEW node (from the section's study language; a merge never
  rewrites it). Not texts, so not stamped: graph-self, resources and their
  files, translations, annotation regions, semantic shapes, geo positions.
- **`api.realign_translation(graph, translation, text, *, by, method=None,
  review=False, ai=None, model=None, edition=None, at=None, auth=None)`**: the
  translation of the original's current text, a NEW TranslationNode
  `was_revision_of` the stale one (connections 1.6.35: the edge admits
  TranslationNode). The old one stays with author and verification, leaves no
  literal beside the original, and — having a successor — waits for nobody in
  `to_review`. In RDF the old one is an E33 with `prov:wasRevisionOf` from the
  new. `translation.successor_of`, `predecessor_of`, `is_superseded`.
- **The language of a resource's content**: on a ResourceNode `data.lang` is
  the language(s) of the FILE (one tag, or a sorted list: «latino e italiano a
  fronte» = `["it", "la"]`), not of its description; it leaves the cascade of
  the texts and goes out as `dcterms:language`, one per tag.
  `api.content_languages`, `api.set_content_languages`.
- **Where the text lives**, written in `docs/s3dgraphy_core_concepts.rst`: the
  document is the work, the resources its manifestations, the extractor the
  selection with the passage's original words in its description. Fixture
  `tests/fixtures/vitruvio/` (`build.py` writes the em.json and its round-trip and
  publish TTL): De architectura III,2,1 in Latin on an extractor, an Italian
  translation from a (fictitious) edition, an English AI one not verified.
- **Several addresses of ONE resource** (same bytes, same digest):
  `data.addresses = [{locator, residency, checked_at, ok}]`, address 0 being
  `data.url`. `api.add_address` (refuses another digest — a sister resource —
  and a resource with no digest), `api.check_address` (a dead address stays, a
  warning while a live one remains), `api.addresses`, and `api.snapshot_uri`
  (downloads the page a reference points at and gives it a dated digest,
  `checksum` + `checksum_at`; the network is opened in
  `resources/resolver.fetch_bytes`). In RDF every locator is an `rdfs:seeAlso`
  (the term the url already used) and each address `<resource>/address/<i>`
  `em:hasAddress`, with `em:locator`, `em:residency`, `em:checkedAt`,
  `em:reachable`; `em:checksumAt`.
- **How the hand of a signature had entered**: `created_auth`, `modified_auth`,
  `validated_auth` = `{mode: orcid | node_password, attested_by}` beside
  `created_by`, `modified_by`, `validated_by` (`editorial.normalize_auth`).
  `auth=` on `stamp_created`, `stamp_modified`, `verify`, `validate_ai`,
  `add_translation`, `realign_translation`; the CRDT reads an op's `auth` and
  refuses an invalid one. In RDF `<node>/auth/<stamp>` reached by
  `em:createdVia` / `em:modifiedVia` / `em:validatedVia`, with `em:authMode`
  and `em:attestedBy`.
- **`attribution`** (qualia 1.6.6): an optional `note` in its schema, the only
  field marked as natural language (`natural_language_fields: ["note"]`,
  read by `_Datamodel.natural_language_fields`).
- **`./em.sh propagate --pins`** also moves EMStudio's pin (`./em.sh s3d pin`)
  and the server's (`./bump-s3dgraphy.sh`), committing nothing; EMtools' wheels
  stay printed.

### Changed
- `declare_source_language` writes the language always (dev26: only when it
  differed from the study's) and falls back to the study's.
- `language.node_language` does not read a resource's `data.lang` (it is its
  content's language).
- `publication.promote_resource` keeps the previous locator as a second
  address when the bytes are the same (same digest before); it used to
  overwrite `data.url` and lose the disk path.
- `docs/DATAMODEL_PROPAGATION.md` step 11: `test_golden_iccd` no longer moves
  after a snapshot (templates `bdb09e4`).

### Fixed
- The verification of a node that is not AI (a translation «da rivedere»,
  then signed) did not leave in RDF: only the AI marker opened
  `_serialize_ai`. `em:validatedBy` / `em:validatedAt` now leave for every node
  that carries them, and come back.

## [1.6.0.dev26] — 2026-10-01 (PyPI; commit f9726af)

Everything in this section came after `42ea27c` («Bump version: 1.6.0.dev24 →
1.6.0.dev25», on PyPI 2026-10-01). Decisions of E.D.: the language of the data
(28 Sep 2026), the two em.ttl terms from the exporter (1 Oct 2026) and the
translations (1 Oct 2026, «Le traduzioni»). Commits: `544d21e`, `d02afc4` (the
language of the data), `68c272c`, `1991990`, `52c1978`, `f46bbba` (the
translations, the qualia, the header row). Datamodel at this point: node
datamodel **1.6.20**, connections **1.6.34**, qualia **1.6.5**, visual rules
**1.6.28**, translations 1.6 (entries added, version unchanged), `em.ttl`
**1.6.10**; fingerprint from `sha256:aab44dda…` (dev25) to
`sha256:0be1dcffb38a020e7023edb19d3764a0ff301525554755f7694c4af57945a605`
(`133a6d19…` after the language of the data, `d02afc4`; `a0b71f47…` after the
TranslationNode, `0a78197a…` after its RDF) — on purpose: every step is
datamodel.

### Added (2026-10-29 — the translations)
- **`TranslationNode`** (`TRANSL`, `crm:E33_Linguistic_Object`, node datamodel
  1.6.20): ONE translation of one text field of one node. The original stays a
  string in its field and is never overwritten; the translation carries
  `data.lang` (arrival), `data.from_lang` (departure, written because the
  original can change), `data.field` (`description` | `data.<key>`; a
  PropertyNode's value is `data.value`; never `name`), `data.text`,
  `data.method` (`manual` | `ai` | `edition`), `data.source_digest` (sha256 of
  the original, NFC + UTF-8) and `data.review_requested` («da rivedere»).
- **Edges** (connections 1.6.34): new `has_translation` / `is_translation_of`,
  any node → TranslationNode, `crm:P73_has_translation`; `has_author.source`
  += TranslationNode; `extracted_from.source` += TranslationNode, for a
  translation taken from a published edition (the DocumentNode).
- **`api.add_translation(graph, node, field, lang, text, *, by, method,
  edition=None, review=False, ai=None, model=None, from_lang=None)`**,
  `api.translations(graph, node, field=None)`, `api.text(graph, node, field,
  lang)` (`{text, lang, original, translation, reasons}`). The id is a uuid5 of
  what the translation is, so adding it twice is one node. An AI translation is
  marked `ai_assisted` like any AI-made node.
- **What waits for a person, one vocabulary**: `ai_validation.needs_review(node,
  graph)` → `ai` (unverified AI), `review_requested` (unsigned review),
  `stale` (a translation whose original changed — «da riallineare», which no
  signature clears); `api.to_review(graph)` lists them with the reasons;
  `api.verify(graph, node, author_id)` signs AI content and requested reviews
  alike (`validated_by` / `validated_at`). Named `verify`, not `validate`:
  `api.validate(graph)` is the structural check. `api.unvalidated_ai` stays.
- **The CRDT** treats a translation as a node (`add_node`, `update_field`) and
  refuses an invalid `data.from_lang` as it refuses an invalid `data.lang`;
  so does `api.set_field`.
- **RDF** (em.ttl 1.6.10, six DatatypeProperties): each aligned translation adds
  a literal on the predicate of its field with its own tag
  (`dcterms:description "…"@la` beside `"…"@it`; `crm:P90_has_value` for a
  property's value) and leaves as its own resource — `crm:P190_has_symbolic_content`,
  `crm:P72_has_language`, `prov:wasDerivedFrom` the node, `prov:wasAttributedTo`
  its author (from `has_author`), `em:sourceLanguage`, `em:translatedField`,
  `em:translationMethod`, `em:sourceDigest`, `em:reviewRequested`. An
  unverified AI translation is left out of a `publish` export (ai_validation);
  a stale one leaves no literal beside the original. `summary()` counts them.
- **`em:originalLanguage`**: a node's own `data.lang` leaves as this literal
  whenever it is declared, equal to the study's too (`Node.properties.lang`).
  The importer reads the original as the literal that is not a translation's,
  and gives `data.lang` back from it — **the D.1 limit below is closed**:
  em.json → TTL → em.json keeps `data.lang` even when it equals the study's.
- **Visual rules 1.6.28**: `node_styles.TRANSL`, the narrative's grey and
  glyph (shared, `src/2D/narrative.svg`), dashed. A mark of its own is E.D.'s.

### Changed (2026-10-29 — the doubtful qualia, measured)
- Qualia 1.6.5: `intervention_history` is marked `natural_language`; so are
  `provenance_history`, `exhibition_history`, `publication_history` and
  `ownership_chain` — `object_chain` with no schema, so their value is one
  string, marked whole. `attribution` is an `object` with separate fields (an
  actor reference, a closed list, a float) and no note: not marked.

### Added (2026-10-29 — the header row, and the language of the source)
- **`header_row`** (1-based) for `MappedXLSXImporter` and `QualiaImporter`, as
  an argument or `source_settings.header_row`; until now the header was always
  row 1 (`header=0`). Missing, it is PROPOSED (`importer/sheet_header.py`, the
  rule of EMStudio's bridge): the first row with every column of the block
  filled, kept at 1 when the mapping's own column names say row 1 is at least
  as good. `api.sheet_header(source, sheet, expected)` gives the proposal and a
  preview; `apply_mapping` / `api.mapping_apply` take `header_row` and report
  `header`. San Pietro's source list proposes row 2.
- **`source_lang`** (BCP 47), an argument or `source_settings.source_lang`:
  written as `data.lang` on the nodes an import creates, when it differs from
  the study's working language (`language.declare_source_language`);
  `apply_mapping` does it for every format and reports `source_lang_written`.

### Fixed (2026-10-29)
- `MappedXLSXImporter` read only `table_settings`, so an authored mapping (which
  says `source_settings`) had its `sheet_name` and `start_row` ignored. It reads
  `source_settings`, else `table_settings`.

### Added (2026-10-27 — the language of the data)
- **Language tags on texts, invariant names.** The datamodel marks what is text
  in a natural language: `"natural_language": true` on
  `Node.properties.description` (node datamodel 1.6.19; the base class, so every
  node type inherits it) and on the quale `narrative_content` (qualia 1.6.4).
  `name` is never marked (`US 3014`, `W5023`, `USM5023` are identities), nor is
  `inventory_number` (a code, though a string). One function answers:
  `_Datamodel.is_natural_language(node, prop)` in the RDF exporter's loader.
- **The cascade.** `RDFExporter._text_literal` builds every such literal: the
  node's `data.lang`, else the study's working language, else none. A language
  never declared leaves untagged and is counted; `data.lang: "und"` leaves as
  `@und`. Used for `dcterms:description` and the marked qualia's
  `crm:P90_has_value`; `rdfs:label` stays untagged. The narrative node still
  emits `crm:P72_has_language`.
- **The study's working language**: `GraphNode.data.language` (beside `em_id`
  and `site_position`), legacy fallback `graph.data["language"]`;
  `api.working_language` / `api.set_working_language`, and `language` in the
  study card (`study_metadata`). The exporter declares it as `dcterms:language`
  on the graph and tags the graph's description (not its name) with it.
- **BCP 47 check** (`s3dgraphy.language`): `it`, `ro`, `he`, `en-GB`, `und`. An
  invalid tag is refused where it would be written — `api.set_field("data.lang")`
  and `api.set_working_language` raise `ValueError`, `apply_op` refuses an
  `add_node` / `update_field` carrying one — and nothing is written.
- **Statistics**: `literals_tagged_node`, `literals_tagged_study`,
  `literals_untagged`, beside `definitions_label_only`; `RDFExporter.summary()`
  prints them in one line for a caller's report.
- **The importer**: a tag on a marked text gives `data.lang` back only when it
  differs from the study's `dcterms:language`, so em.json → TTL → em.json returns
  `data.lang` exactly where it was. Declared limit at that commit (D.1): a
  `data.lang` EQUAL to the study's language came back as the study's — closed
  by `em:originalLanguage` (the translations, above). Untagged literals read as
  before.

### Added (2026-10-27 — two em.ttl terms from the exporter, part H)
- **`em:derivedFromDocument`** leaves beside `P70i` when the source of
  `has_documentation` is a USD (or a series of USD): connections 1.6.33,
  `extension_when.source_node_class` — the guard may now name the source class
  as well as the target (`_Datamodel.get_extension_condition`).
- **`em:reconstructsFrom`** leaves as `<VSF> em:reconstructsFrom <SF>` when a
  SpecialFindUnit `is_part_of` a VirtualSpecialFindUnit: the new
  `mapping.inverse_extension`, read by the exporter and skipped by the importer
  (the edge comes back from P46i).
- Both leave `EM_TTL_EXCEPTIONS`, which keeps three (`hypothesizedBy`,
  `reconstructsAbsent`, `wasReusedFrom`). Registry regenerated, shipped mappings
  re-stamped.

## [1.6.0.dev25] — 2026-10-01 (PyPI; commit 42ea27c)

Everything in this section came after `312f124` («Bump version: 1.6.0.dev23 →
1.6.0.dev24»). Decisions of E.D. of 1 Oct 2026: the datamodel JSON is the
truth, so every `em:` term of `em.ttl` is cited by a datamodel or is a written
exception; dev25 goes out at once, with the fingerprint (the language of the
data waits for dev26). Datamodel at this point: node datamodel **1.6.18**,
connections **1.6.32**, qualia **1.6.3**, visual rules 1.6.27, translations 1.6,
`em.ttl` 1.6.9 (not touched); fingerprint
`sha256:aab44dda08bffbecac38e77e3049919362d4b3504b4190240a368871c3823260`.

### Added (2026-10-01 — the datamodel's fingerprint)
- **`s3dgraphy.datamodel`**, exposed as `api.datamodel_fingerprint()` /
  `api.datamodel_differences()`: one sha256 over the six datamodel JSONs a
  consumer copies (nodes, node registry, connections, visual rules, qualia,
  translations), each in **RFC 8785** canonical form, concatenated in order of
  file name — so that JavaScript computes the same digest (`em_visual_rules.json`
  holds 139 integral floats that `json.dumps` writes `1.0` and `JSON.stringify`
  `1`). Returns `{digest, versions, digests, files}`; a difference is named copy
  first (`nodes 1.6.12 vs 1.6.17`, `visual_rules 1.6.27: same version,
  different content`). `python -m s3dgraphy.datamodel [dir]` prints it.
  (`4149db5`)
- **The fingerprint per file** (MICRO em.ttl/dev25): `files` is now
  `{name: {file, digest, version}}` (was `{name: file name}`); `versions` and
  `digests` stay. `api.datamodel_fingerprint_subset(fp, names)` and
  `api.datamodel_differences(expected, found, names)` compare a consumer only
  on the files it reads, without the one digest, which covers files it does not
  read. (`066ba2f`)

### Changed (2026-10-01 — every copy compared on the fingerprint)
- **`tools/consumer_drift`** compares every datamodel a consumer holds, by
  version and by content, and names each difference; a new state, `differs`
  (same versions, different content: a copy somebody edited), fails `--check`
  like `behind` for a consumer we own and track. stratigraph-templates is a
  consumer (it reads its snapshot), compared since `066ba2f` on the four files
  its registry reads (nodes, node registry, connections, qualia): a change to
  the visual rules or the translations no longer makes it behind. (`4149db5`,
  `066ba2f`)

### Changed (2026-10-01 — the em.ttl terms in the datamodel)
- **`tests/test_em_ttl_matches_the_datamodels.py`** compares `em.ttl` with the
  datamodels whole: every `em:` term a datamodel cites is declared (`4149db5`),
  and — since `f660432` — every declared term is cited or is in
  `EM_TTL_EXCEPTIONS` with its reason (the `xfail` and `KNOWN_UNCITED` are
  gone; an exception without a reason fails).
- **30 of the 35 terms** the code wrote without any datamodel naming them are
  cited (node datamodel **1.6.18**, connections **1.6.32**, qualia **1.6.3**):
  the stamps, the tombstone, the AI marker and the verification as `properties`
  of the base `Node`; checksum / scope / residency on `ResourceNode`, checksum
  on `ResourceFileNode`; convex shapes and spheres on `SemanticShapeNode`; crs
  and `em:LocalSceneFrame` on `AnnotationRegionNode`; `em:orcidVerified` on both
  authors, `em:modelIdentifier` / `em:promptReference` on the AI author;
  `em:hasQualiaType` on `PropertyNode`; `em:propagation` on `LocationNodeGroup`;
  `em:confidenceLevel` as the declared, not emitted, alternative of the
  `confidence_level` quale; the six AP11 subproperties as `mapping.subproperty`
  of the eight physical edges; `em:inheritsQualia` as `has_property`'s
  `when_inherited`. Plain-string mapping notes: no field, no node element, no
  graph change. (`f660432`)
- **`rdf_exporter.AP11_SUBPROPS`** is built from the connections datamodel
  (`ap11_subprops()`), no longer a list of its own; the importer reads the same
  table. Nothing is emitted differently. (`f660432`)
- **Four entries corrected to what the exporter writes**: `PropertyNode.property_type`
  (`em:hasQualiaType`, was `P2_has_type`), `AuthorAINode.model` /
  `prompt_reference` (`em:modelIdentifier` / `em:promptReference`, were
  `P3_has_note`), `ResourceFileNode.checksum` (`em:checksum`, was
  `P1_is_identified_by`), and `LocationNodeGroup.propagation`, which said «not
  serialized to triplestore» although the exporter writes the non-default value
  as `em:propagation` since `c1a702c`. (`f660432`)
- Five terms of the EM theory have no edge in the graph and are exceptions:
  `hypothesizedBy`, `reconstructsAbsent`, `derivedFromDocument`,
  `reconstructsFrom`, `wasReusedFrom`. The eight shipped mappings re-stamped.

### Documentation
- `docs/DATAMODEL_PROPAGATION.md`: how a datamodel change leaves this repository
  and reaches every tool, the fingerprint, each copy checking itself, and the
  checklist; linked from `docs/SOURCE_OF_TRUTH.md`. (`1d234e9`, `2f235f0`,
  updated in `f660432` and `066ba2f`)

## [1.6.0.dev24] — 2026-09-30 (PyPI; commit 312f124)

Published on PyPI on 30 Sep 2026, 21:06 UTC (wheel sha256 `926cce4e85ea…`, as
PyPI lists it); `312f124` is the version bump, 21:06 UTC the same evening.
Everything in this section came after `fa638ef` («Bump version: 1.6.0.dev22 →
1.6.0.dev23»). Decision of E.D. of 30 Sep 2026, *la risorsa e i suoi file*.

### Changed (2026-10-22 — the one 3tz profile: 0x800 and NFC)
- **`CANONICAL_3TZ_PROFILE` / `is_canonical_3tz`** follow
  `dtcstamp/profiles/3tz.md`, the source text of the profile: general-purpose
  flags **0 on an ASCII name, `0x800` on a non-ASCII one**, and nothing else
  (criterion `flags`, was `flags_clear` = 0 everywhere, which called 3DSC's own
  archive of `Data/città.b3dm` not canonical); every name in **Unicode NFC**
  (new criterion `names_nfc`: a name in NFD, as macOS gives it, makes the same
  folder give another sha256 elsewhere). The profile keys are now
  `flag_bits_ascii`, `flag_bits_non_ascii`, `name_form`, `profile_text`.
- Two fixtures in `tests/fixtures/tiles3tz/`: `small_3dsc_nonascii.3tz`
  (canonical, written by 3DSC's module) and `small_3dsc1430128_nfd.3tz` (the
  same tree with the name in NFD, packed by the module as it was at `1430128`:
  not canonical, for that reason only).

### Fixed (2026-09-30 — the two HDT-O declarations against D7.1 final)
- **`JSON_config/hdto_extension.ttl` v0.3.** The two declarations this file
  carried against D7.1 final are corrected, both already recorded as open in
  `docs/hdto-coverage.md`:
  - **`hdto:HC9_Study`** is a subclass of **`crm:E65_Creation`** (was
    `crm:E7_Activity`). The study is the scholarly act; its documentary output
    is a separate thing joined to it by `HP25 has created`, so a report, a
    field note or a metadata record is never an HC9.
  - **`hdto:HC16_Heritage_Proposition_Set`** is a subclass of
    **`crminf:I4_Proposition_Set`** and of **`hdto:HC15_Persistent_Digital_Object`**
    (was `crm:E73_Information_Object` alone). `crm:E73` is kept so that a
    CRM-only reader still resolves the class.
  Measured on `D7.1_final.docx` (Version V1.0, Hermon et al. 2026,
  `doi.org/10.5281/zenodo.20445938`).

### Removed (2026-10-20 — the 3tz out of s3Dgraphy)
- **`write_3tz`** (module and `api`): packing a tileset is data preparation,
  and the writers are 3DSC (`cesium_exporter/archive_3tz.py`) and EMStudio
  (E.D., 30 Sep 2026). s3Dgraphy recognises (`effective_packaging`: `.3tz` →
  `archive`) and reads (`read_3tz_index`, `read_3tz_entry`, `index_is_sorted`).
- **`is_deterministic_3tz` → `is_canonical_3tz`**: whether an archive follows
  THE one profile, 3DSC's, written down in `CANONICAL_3TZ_PROFILE` (3DSC commit
  `1430128`: path order, index last and sorted, 1980-01-01 on every entry,
  stored, `create_system` 3, `external_attr` `0o100644 << 16`, no extra field,
  flags 0, no `.DS_Store`/`Thumbs.db`), criterion by criterion with the
  reasons. MEASURED: the base `TempluMare_cesium.3tz` (sha256 `232dfcbc…`,
  7302 members) is canonical; a 3tz by 3d-tiles-tools 0.5.4 is not — the time
  of writing on every entry (two conversions, two digests) and the DOS archive
  bit in the attributes (`0x81a40020`).
- The tests read three small archives written once in
  `tests/fixtures/tiles3tz/` (with 3DSC's module and with 3d-tiles-tools; the
  README says how), and the base 3tz when present.

### Changed (2026-10-20 — the kind and the glyph)
- `representations_of`: staying inside ONE kind is now written as E.D.'s
  decision (30 Sep 2026), with the example: a glb made from an image is a
  derivation of it, not a representation. Test added.
- The glyph of `FILE` (ResourceFileNode), drawn by Claude on E.D.'s decision:
  `src/2D/resource_file.svg`, declared by `node_styles.FILE.2d_file_vect`
  (em_visual_rules **1.6.27**). A node-type glyph read as a file like LINK's,
  not a DTC glyph and not a `2d_glyphs` entry.

### Changed (2026-10-20 — the revision of a resource)
- New edge **`was_revision_of` / `had_revision`**, `ResourceNode → ResourceNode`
  (connections datamodel **1.6.31**): `prov:wasRevisionOf`, CIDOC projection
  `crmdig:L21_used_as_derivation_source` (CRMdig has no term for a revision).
  The name is the one the em.json container already used for a
  `ProjectVersion` (a field of a document version, projected as
  `prov:wasRevisionOf`), now widened to resources (E.D. 2026-09-30). Label
  translated in draft in the 9 languages; the 8 shipped mappings re-stamped.
- **`replace_file` makes a new version of the resource** instead of changing
  it: a new `ResourceNode` with the same fields (not those of the old bytes nor
  the old stamps) and a derived, stable id; the same files but the replaced
  one (same roles, paths, order); the new file `dtc_derived_from` the old file;
  `new ──was_revision_of──▶ old`. The old resource stays exactly as it was,
  citable. What pointed at it does not move: the result lists it
  (`pointing_at_old`, and `old_derived_from`) and the caller decides.
- `api.revisions_of(graph, res_id)` (the chain, oldest first) and
  `api.current_revision(graph, res_id)` (the newest). A fork is a ValueError,
  not a silent pick.

### Added (2026-10-18 — the resource and its files, part 5: the tileset, for now)
- A tileset is a resource from its ROOT (`packaging: directory`, one file
  `tileset.json`, role `entry_point`, the entry point's digest) or ZIPPED
  (`packaging: archive`, one file). The EMtools Heriverse `_link` form
  (`checksum_of: entry-point`) reads that way unchanged.
- New **`s3dgraphy.resources.tiles3tz`** (pure Python, and in `api`):
  `read_3tz_index`, `read_3tz_entry` (MD5 binary search on
  `@3dtilesIndex1@`, collisions resolved by the header name, stored / deflate
  / zstd), `is_deterministic_3tz` (order, zip-epoch dates, stored, no extra
  fields, sorted index), `write_3tz` (deterministic). Specification v1.3,
  media type `application/vnd.maxar.archive.3tz+zip`.
- MEASURED on a copy of `RM/TempluMare_cesium/` (7302 files, 198 361 134 B):
  3d-tiles-tools 0.5.4 (`--ignore-scripts`: its better-sqlite3 does not build
  on Node 26) writes a 199 378 562 B 3tz in 2.1 s, stored and in order, but
  **not deterministic** — every member carries the time of writing, and two
  conversions differ in 14 606 bytes and in their digest. `write_3tz` makes
  the same-size archive, same index, same digest twice.

### Changed (2026-10-18 — the resource and its files, part 4: one way to make a resource)
- `add_resource(graph, *, name, kind, files, packaging, tier, scope,
  residency, role, derived_from, …)` is THE constructor; `add_file`,
  `remove_file`, `replace_file` change a composition. The same file in two
  resources is one `ResourceFileNode` (recognised by checksum) with two paths;
  same path and different checksum stay two. `replace_file` keeps the old file
  and declares the new one `dtc_derived_from` it. **No revision edge exists**
  for resources (measured), so the resource's earlier composition is not a
  citable node: reported, not invented.
- The **13** `ResourceNode(...)` calls in 10 modules (api.register_resource,
  publication, import_graphml, annotation/reading, dtc/residency, dtc/corpus,
  stamp/absorb ×2, shelf/core ×3, geometry/aton, geometry/proxy) now go
  through `add_resource`. Measured against `fa638ef`: the 18 resources the 12
  API-reachable points make, and the 8 the GraphML importer makes from the
  GreatTemple files, are identical. `photogrammetry/delta.py` writes a node
  PAYLOAD for the room's op log, not a node, and is left as it is. A test
  keeps any new direct constructor call out.

### Added (2026-10-18 — the resource and its files, part 3: the representations)
- `representations_of(graph, res_id)`: the resources tied by
  `dtc_derived_from`, both directions and transitively, with the `tier` /
  `packaging` a reader uses and whether they were declared. The walk stays
  inside ONE kind (`url_type`; an unstated kind does not separate): a model is
  also derived from photographs, and a photograph is not a representation of
  it — nor is another model made from the same photographs.
- `pick_representation(graph, res_id, can_open)`: the first one whose
  packaging the reader opens (the start, then nearest; `preferred` first at
  equal distance), `picked: None` and a `reason` otherwise. Nothing from an
  extension.
- EMtools graphs are recognised without being rewritten: the «internal
  resource» (`{rm}_res_blend`, `blend://`, no tier nor packaging) reads as
  master/datablock, its `promote_resource` export as distribution/file.

### Added (2026-10-18 — the resource and its files, part 2: the implicit file)
- New module **`s3dgraphy.resources.files`** (and its `api` facade):
  `resource_files(graph, res_id)` → `[{role, path, node, implicit}]`, entry
  point first. A resource with `url` and no `has_file` answers with ONE
  implicit file (a transient `ResourceFileNode`, never added: reading does not
  write); a resource with neither answers `[]`.
- Writing: `add_resource` writes the implicit form for one file (`url`,
  `checksum`, `size_bytes`, `media_type` on the resource) and file nodes for
  several — or for one with an `id`/`stamp` of its own. `add_file` moves `url`
  and `checksum` into the first `ResourceFileNode` (role `entry_point`) ONCE;
  `remove_file` back to one file brings nothing back. File ids are uuid5 of
  the checksum (the same bytes are one node) or of resource + path.

### Fixed (2026-10-18)
- em.json import: a node whose description sits only in `data.description`
  (EMStudio writes resources that way) lost it — the constructor took the empty
  top-level one and the leftover loop dropped the other. Measured on
  `Temple_20260930.em.json`: both graph resources came back with `""` (also at
  `fa638ef`). The top level still wins; `data.description` is the fallback.

### Added (2026-10-18 — the resource and its files, part 1: node, edge, packaging)
node datamodel **1.6.17**, connections **1.6.30**, em_visual_rules **1.6.26**,
em.ttl **1.6.9**.
- **`ResourceFileNode`** (`resource_file`, abbreviation FILE, `em:ResourceFile ⊂
  crmdig:D1_Digital_Object`): ONE FILE of a resource — `url`, `checksum`,
  `size_bytes`, `media_type`; for a datablock `blend_file` / `datablock` are
  read from the `blend://` locator and never stored twice. The `ResourceNode` is
  the set, the `ResourceFileNode` each member.
- **`has_file` / `is_file_of`** (ResourceNode → ResourceFileNode,
  `crm:P106_is_composed_of` + `prov:hadMember`), with `role` (`entry_point` |
  `member`) and `path` (relative to the entry point) in the edge `attributes`.
  Measured: the attributes survive em.json (schema 1); GraphML carries neither
  them nor resource nodes, and the datamodel says so.
- `dtc_derived_from` source/target += `ResourceFileNode` (a corrected texture
  declares the texture it comes from).
- `ResourceNode.PACKAGINGS` += **`file_set`** (a few files that call each
  other) and **`datablock`** (one object inside a file).
  `effective_packaging()` reads a `blend://` locator as `datablock` and a
  `.3tz` as `archive` (readings, never written).
- RDF: the file projects `rdfs:seeAlso` + `em:checksum` and reads back as a
  `ResourceFileNode`. The eight shipped mappings are re-stamped.

## [1.6.0.dev23] — 2026-09-30 (PyPI; commit fa638ef)

Published on PyPI on 30 Sep 2026, 14:13 UTC (wheel sha256 `b0fac4f15e80…`, as
PyPI lists it); `fa638ef` is the version bump, 14:12 UTC.

Everything in this section came AFTER **1.6.0.dev22 as published on PyPI**
(28 Sep 2026, 09:39 UTC). Measured, not assumed: the PyPI wheel
(`sha256 b41c974b…168a3b`, the digest PyPI lists) is byte for byte the tree of
commit `44820e1` («Bump version: 1.6.0.dev21 → 1.6.0.dev22»), and the source
now differs from it in 60 `.py` files (11 added, 49 changed, none removed) and
6 JSON configs: node datamodel 1.6.9 → **1.6.16**, connections 1.6.20 →
**1.6.29**, em_visual_rules 1.6.17 → **1.6.25**, qualia 1.6.1 → **1.6.2**,
datamodel translations 1.1 → **1.6**. The `1.6.0.dev22` EMtools bundles is a
rebuild of the source at `0573ea4`, NOT the PyPI one: same version string,
different code — hence a dev23.

### Changed (2026-10-15 — an ATON annotation with no EM node is a region on the model)
node datamodel **1.6.16**. E.D.: an ATON semantic node with no EM node of the
same name («face», «cracks») is not a stratigraphy.
- `import_aton_scene` makes it an **`AnnotationRegionNode`** of the new
  `geometry_kind` **`volume`**, named after the semantic id: it reaches the
  `"<name>_shape"` SemanticShape (`convexshapes`, `spheres`) with
  `has_semantic_shape` and the model with `is_on_resource`. ATON does not say
  which model a semanticgraph is on (measured on `ATON.scenehub.js` and the
  ten samples): `geometry.aton.model_of_scene` takes the scenegraph node
  `main` (else the only node with urls) when it loads ONE file; the
  ResourceNode with that url is reused, or a `3d_model` one is created. Two
  model nodes and no `main`, or a `main` of several files: no guess, a warning,
  the region on no resource.
- **`create_type` default is now `None`** (a region); `create_type="US"` still
  makes a unit that owns the proxy, explicitly. The report gains `regions` and
  `model`.
- With an EM node of the same name nothing changes: the shape becomes its proxy.
- New **`api.promote_region_to_proxy(graph, region_id, unit_id)`**: the shape
  becomes the unit's proxy (US → Property(geometry) → shape, the migration's
  ids — the same place an import with the unit present puts it) and the region
  **leaves the graph**, since keeping it would assert the volume twice for
  every reader of `has_semantic_shape`. A region something else points at
  (an extractor, a property) stays as a trace: it loses the shape, keeps its
  other edges, records `data.promoted_to`. A re-import after the unit appears
  does the same promotion.
- The ATON export keys a region's shape by the region's name: ATON →
  s3Dgraphy → ATON gives back the same scene (venus, skyphos), with an em.json
  or an RDF round trip in between (RDF: `P2_has_type "volume"`, no selector).
- `place_reading` refuses a `volume` (it has no vertices to place).

### Fixed (2026-10-15 — a migrated proxy's resource is a proxy_model)
`migrate_shape_urls` reused the resource EMtools' Heriverse export hangs off a
proxy's shape with the same path, but left a `3d_model` one as it was — and
`linked_proxy_resources` (with it EMtools and the Heriverse JSON) recognises
only `proxy_model`. Now the reused resource is retyped `proxy_model` whenever
the shape is a unit's proxy (the payload of a geometry property); a `3d_model`
that is no unit's proxy (a reading beyond the threshold, a shape no property
carries) stays `3d_model`. A graph already opened with the 1.6.0.dev22 EMtools
bundles (shape url gone, distribution still `3d_model`) is repaired on opening:
the one `3d_model` distribution (`tier` distribution, not `blend://`) of a
proxy shape with no `proxy_model` is retyped; the `blend://` master is never
touched, and two candidates are not guessed between. `migrate_shape_urls`
reports `retyped`. Tested on em.json files written by EMtools' own code before
21dcf93 (`tests/fixtures/emtools_proxy/`).

### Changed (2026-10-15 — a polyline comes back from Blender stitched)
node datamodel **1.6.16** (`coords.stitch_tolerance`, 1e-6 m). Measured on
Blender 5.2.0 and 5.0.1: an edges-only mesh is exported as mode 1 `LINES`,
every inner vertex twice (4 → 6); its importer ignores the document's
`extras` and makes a glTF NODE's extras custom properties; its exporter writes
custom properties to the node's `extras` with `export_extras=True`.
- `gltf_to_geometry(bytes, "polyline")` stitches consecutive `LINES` pairs
  that share a vertex (within the tolerance) into ONE ordered open chain,
  walked from the end the first segment touches. Pairs that are not one chain
  (two pieces, a branch, a loop) return `{geometry_kind, pieces, warnings}`
  and **no `coords`** — the order is not invented. New
  `geometry.gltf.stitch_lines`.
- `kind` is optional: read from the node's `extras.em_reading_kind` (the
  custom property EMtools gives a reading), else s3Dgraphy's own
  `geometry_kind`; a given kind that disagrees is used and reported in
  `warnings`.
- `geometry_to_gltf` writes `em_reading_kind` on the glTF node of a reading,
  so Blender's importer makes it a custom property by itself (verified: the
  full loop s3Dgraphy → Blender → s3Dgraphy gives back the 4 vertices in order,
  with no kind passed). Fixtures: glb exported by Blender, in
  `tests/fixtures/blender_gltf/`.

### Changed (2026-09-29 — in the source since dev22, not logged before)
- **Qualia** 1.6.2: `feature_shape` (spatial, AAT 300056273) and
  `boundary_distinctness` (material), from the DAI template (`8e6247b`).
- **Glyphs as JSON paths** (em_visual_rules 1.6.18 → 1.6.20): the authored
  SVGs in `JSON_config/src/2D` are the source of truth, `2d_glyphs` their
  generated paths (`tools.glyphs_from_svg --write / --check`,
  `tools.glyph_sheet`); author, author_ai, license, embargo and narrative
  approved (`45410b0`, `78ba92c`).
- **Chronology on demand**: `Graph.chronology()` computes bounds with their
  provenance and writes nothing; `CALCUL_*` are stripped on import and export,
  so a stale computed date never round-trips as authored data;
  `2d_file_vect`/`2d_file_rast` fixed and checked (`476e808`).
- **Narrative**: «where it is» comes from `GraphNode.data.site_position`, not
  from the 3D shift (`ecfa398`); `[[id]]` mentions a node in the prose, counted
  as a citation (`185a91d`); a block generated by AI and validated by no person
  is left out of every export and reported, `include_unvalidated=True` forces
  it in marked «⚠︎» (`a74e030`).
- **Edge labels** translated for all 56 edge types (translations 1.3,
  `edge_label(edge, lang)`) (`94b022a`).
- **CRDT**: an `add_edge` op carries the edge's declared attributes (e.g.
  `inherited`), merged commutatively (`a0ed377`).
- HDT-O coverage audit refreshed to D7.1 V1.0 (`2d8afc6`); CITATION.cff.
- The publish workflow's provenance check retries a 5xx/429 from PyPI's
  `/integrity/` endpoint (it had failed the dev22 run on a 503 while the
  attestation existed) (`57c3dc7`).

### Added (2026-10-11 — convex hulls and spheres of ATON and Hathor)
`geometry.aton` (also `api.import_aton_scene` / `api.export_aton_scene`). The
format was measured on ATON's own code: `scene.semanticgraph.nodes[<id>]`
holds `convexshapes` (one flat `[x,y,z, …]` list per hull) and `spheres`
(`[x, y, z, r]`), in three.js Y-up coordinates under the semantic root (the
scenegraph transforms do not apply); `semanticgraph.edges` is
`{parent: [children]}` with root `"."`.
- Import: each semantic node becomes the proxy of the EM node of the same name
  — shape `"<name>_shape"`, the Heriverse rule; US → Property(geometry) → shape
  through `migrate_legacy_proxies` — created as `create_type` (default `US`)
  when missing, and listed in the report. A `toYup` node is rotated to Y-up
  once. Hulls and spheres stay in the shape's data, no resource.
- Export: the hulls and spheres of every proxy, keyed by the unit's name,
  written into a copy of the scene (only `convexshapes` / `spheres` rewritten).
- Tested on ATON's venus and skyphos samples (`tests/fixtures/aton/`):
  ATON → s3Dgraphy → ATON gives back the same scene, with an em.json round trip
  in between.

### Changed (2026-10-11 — the geometry of whoever argues lives in the node)
node datamodel **1.6.15**, connections datamodel **1.6.29**, CRMem (em.ttl)
**1.6.8**. Geometry is divided by ORIGIN, not by shape (E.D., 30 Sep): the point
of a reading, the line and the polyline of a measure are data of the node.
- `AnnotationRegionNode` point / line / polyline carry `data.coords`
  (`[[x, y, z], …]`, scene-local glTF frame, metres) with `crs` and, for a line
  or a polyline, `length` (computed from the coords) and `unit`.
  `place_reading` writes no glb and no SemanticShape; `api.measure` reads the
  coords.
- The threshold is data: `coords.inline_max_vertices` = 500 in the node
  datamodel. Above it the vertices go to `readings/<id>.glb`, a `3d_model`
  resource the region reaches with `has_linked_resource` (new source in
  connections 1.6.29), with a warning.
- Migration on opening: a region reaching `readings/<id>.glb` through a
  SemanticShape (2026-10-06) gets its coords from the file; the shape and its
  edge leave, the file stays. Without the folder or the file the old form stays
  and a warning says so.
- RDF: `<region> geo:hasGeometry <region>/geometry`, `geo:asWKT "<CRS IRI>
  POINT Z | MULTIPOINT Z | LINESTRING Z (…)"^^geo:wktLiteral` (GeoSPARQL 1.1).
  `em:LocalSceneFrame` is the IRI of the scene frame, the OGC EPSG IRI of a
  projected one. The round trip stays isomorphic.
- `geometry.gltf` (also `api.geometry_to_gltf` / `api.gltf_to_geometry`):
  `geometry_to_gltf(node) -> bytes`, `gltf_to_geometry(bytes, kind) -> dict`.
  POINTS, LINE_STRIP, and TRIANGLES for a SemanticShape's convex hulls
  (hull triangulated here); spheres travel in the glTF `extras`.

### Changed (2026-10-11 — the proxy reaches its glb through a resource)
connections datamodel **1.6.28**. The proxy is a property of the US and its
`.glb` is a `proxy_model` **resource** (E.D., 30 Sep): the SemanticShape
reaches it with `has_linked_resource` → `ResourceNode(url_type proxy_model)`,
the hinge a Representation Model uses for its bytes (P67). `SemanticShapeNode`
joins the sources of `has_linked_resource`.
- `create_geometry_proxy` writes the resource (`proxy_resource_id`, uuid5 of the
  shape), never the shape's `url`; hulls and spheres stay in the shape's data.
- `SemanticShape.url` is read and not written: on opening an em.json,
  `geometry.migrate.migrate_shape_urls` turns a leftover `url` into the
  resource (idempotent), after `migrate_legacy_proxies` — so EMtools' older
  `US → has_semantic_shape → '<US>_shape'(url proxies/<US>.glb)` is covered. A
  resource EMtools' Heriverse export already hangs off the shape with the same
  path is reused (typed `proxy_model` if it said nothing 3D), never doubled.
- `store_backed_geometry` binds a resident proxy to its property **and unit**.
- The Heriverse JSON projects the resource's path back on
  `semantic_shapes[id].data.url`, where Heriverse.js looks for it.
- The eight shipped mappings re-stamped against connections 1.6.28.

### Changed (2026-10-11 — the eight DTC glyphs approved)
em_visual_rules **1.6.25**. E.D. approved the eight drafts of 1.6.23: they
moved to `src/2D/dtc/<glyph>.svg`, the word BOZZA removed, and their
`2d_glyphs` entries no longer carry `"draft": true`. The four recoveries
(download, local_import, uri_reference, ingest) still have no glyph.

### Changed (2026-09-30 — the capture in RDF)
em_visual_rules **1.6.24**, node datamodel **1.6.14**, CRMem (em.ttl) **1.6.7**.
A capture is not a transfer: a `DTCAcquisitionNode` now takes the RDF class its
kind declares in `dtc_kinds.acquisition.<kind>.mapping`, instead of
`crmdig:D12_Data_Transfer_Event`:
- photo, laserscanner → `crmdig:D2_Digitization_Process` (⊂ D11 ⊂ D7);
- topographic, gnss_survey → `crmdig:D11_Digital_Measurement_Event` (⊂ D7);
- field_drawing, recording_sheet → `crm:E65_Creation` (⊂ E7) — made by hand,
  the file is their copy: no machine event is asserted;
- the retrievals (download, local_import, uri_reference, ingest) stay D12.
`utils.get_dtc_kind_mapping` reads the rule; the RDF importer reads the same
table back, and counts the kind's superclasses as redundant (E65's
`crm:E7_Activity` is ActivityNodeGroup's class: without it the reading depended
on the order of the types). The round trip stays isomorphic.

### Added (2026-09-30 — the eight DTC glyphs, as drafts)
em_visual_rules **1.6.23**. The eight kinds 1.6.22 left without a glyph —
gnss_survey, field_drawing, recording_sheet, decimation, georeferencing,
format_conversion, classification, vectorization — name a pictogram (12…19),
drawn on the 2017 DTC family and marked BOZZA. They live in
`src/2D/bozze/dtc_<glyph>.svg`, so their `2d_glyphs` entries carry
`"draft": true`. **Approval is E.D.'s**: move the file to
`src/2D/dtc/<glyph>.svg`, remove the word BOZZA, rerun
`glyphs_from_svg --write`. `test_visual_assets` accepts a DTC draft (a node-type
glyph still may not be one).

### Changed (2026-09-30 — USR / USS are a coating US)
The genres of a US are a vocabulary written in the datamodel (E.D.): node
datamodel **1.6.13**, datamodel translations **1.6**.
- `stratigraphic_kind` gains **`coating`** — plaster, floors, revetments: the
  USR (*rivestimento*) and its English translation USS (*surface*), the same
  thing in two languages. The enum now carries `labels`, `codes` and
  `default_code` per kind; the labels are translated (section
  `stratigraphic_kinds`, `stratigraphic_kind_label()`: «muraria», «di
  rivestimento»).
- New node element **`source_code`** (em.json `data.source_code`): the code a
  unit came in with when it is not its kind's default (USS, WSU…), so the way
  back to pyArchInit gives the same code. A USR or a USM writes nothing.
- Recognised like the USM: from the NAME (GraphML, and now also an xlsx row
  typed `US`), from the TYPE string (xlsx `TYPE`, pyArchInit `unita_tipo`), and
  a legacy em.json with `node_type "USR"` / `"USS"` opens as US + coating.
- **Fixed**: the pyArchInit SQLite importer read the unit type only from the
  mapping (`US`), never from the row's `unita_tipo`: a USM row came in as a
  plain US. It now reads the row.
- `yed_classifier` separates the two: USM → `US_MASONRY`, USR / USS → the new
  `US_COATING` (before, all three were masonry and reached pyArchInit as
  `unita_tipo = "USM"`, with the prefix left in `us`). `strip_us_prefix` and
  `UNITA_TIPO_CANONICAL` know USR / USS (USS → USR).

### Changed (2026-09-30 — USM is a masonry US)
USM is a recording practice, not a category of the EM language (E.D.): a masonry
unit is a **US with `data.stratigraphic_kind = "masonry"`**, and its name keeps
saying USM. Node datamodel **1.6.12**.
- `StratigraphicUnit.stratigraphic_kind` — a node element like `definition`
  (em.json `data.stratigraphic_kind`), absent on an ordinary US; not projected to
  RDF yet (the fitting term, CRMba B5, is not adopted).
- **Read migration**: an em.json with `node_type "USM"` — never a type of the
  datamodel, it opened as an untyped node — opens as US + masonry
  (`_LEGACY_NODE_TYPE_MIGRATIONS`, next to the `link → resource` alias).
- **GraphML import** recognises a USM from its NAME (`USM101`, `USM 3`, and
  pyArchInit's localized WSU / MSE / UEM / USZ / ΤΣΜ): the EM palette draws a USM
  exactly as a US, so the name is all a yEd file carries. Export is unchanged —
  same shape, same name — so yEd → em.json → yEd is stable.
- The type string `USM` (xlsx, pyArchInit `unita_tipo`) now builds a US +
  masonry instead of a base `StratigraphicNode`; a masonry US goes back to
  pyArchInit as `unita_tipo = "USM"`.

### Changed (2026-09-30 — the capture is an acquisition)
em_visual_rules **1.6.22**; datamodel translations **1.5**.
- The `acquisition` axis of `dtc_kinds` has two families, stated per kind as
  `family`: **capture** (photo, laserscanner, topographic — moved from `input`
  with the same keys — plus gnss_survey, field_drawing, recording_sheet) and
  **retrieval** (download, local_import, uri_reference, ingest). No new node type:
  `DTCAcquisitionNode` accepts a capture. `input` keeps no entries and is a read
  alias of the capture family (`get_dtc_kinds()["input"]`);
  `get_dtc_kind_family(kind)` reads the family.
- `process` gains decimation, georeferencing, format_conversion, classification,
  vectorization. The new kinds have no glyph yet.
- **The stamp's definitive form is `how.dtc_kind = <capture>`.** EMStudio's
  provisional form (`local_import` + `how.acquisition.capture`, or
  `data.capture` on the node) is still read — by the absorber, the emitter and
  the em.json reader — and a stated retrieval other than the placeholder
  `local_import` is never overwritten (`dtc/capture.py`).
- **Fixed**: an origin stamp absorbed back became a `DTCProcessNode`
  «transformation», losing its kind and its facts, and re-absorbing the same
  stamp disagreed with itself. It now comes back as a `DTCAcquisitionNode`.
- `datamodel_i18n` has a `dtc_kinds` section (every kind's label, all nine
  languages as drafts) and `dtc_kind_label(kind, lang)`.

### Fixed (2026-10-07 — removing an edge removes it from the indices)
`Graph.remove_edge` and `Graph.remove_node` rebuilt their lists but left the
indices clean: once built, the queries by source, target and type still saw the
removed edge, and `find_node_by_id` / `get_nodes_by_type` the removed node.
- `Graph.nodes` / `Graph.edges` are now properties whose setter marks the
  indices stale — this covers `remove_*` and every module that removes by
  assigning a filtered list (rights, importers, projectors).
- `refine_edge_types` marks them stale when it retypes an edge;
  `invalidate_indices()` is the public way to say it after an in-place
  mutation (used by the ingestor's promotion, the projector, the paradata
  store).
- `place_reading` no longer sets `_indices_dirty` by hand.
- The CRDT tombstone works on em.json dicts, not on a `Graph`: no index there.

### Added (2026-10-07 — the place of a reading in RDF: the quote and the measure)
The two fields 1.6.10 left unprojected now travel, and come back.
- A passage's **quote**: `oa:hasSelector` → `oa:TextQuoteSelector` with
  `oa:exact`, at `<region>/quote`. W3C Web Annotation is reused because the
  quote has no fragment-string form and no other standard term; the offsets
  stay the RFC 5147 `em:hasSelector "char=s,e"` (not also a
  TextPositionSelector — that would be a second copy).
- A line's / polyline's **length**: `crm:P43_has_dimension` →
  `crm:E54_Dimension` at `<region>/length` (`P2_has_type "length"`,
  `P90_has_value` xsd:double, `P91_has_unit` → QUDT unit IRI for m/cm/mm/km,
  else `s3d:unit_<u>`, and `em:crs` for the frame). CIDOC already has the
  shape; a literal would hide the number from every CRM reader.
- `em:vertexCount` on the 3D kinds. The glb stays a linked resource: its URL is
  the SemanticShape's `rdfs:seeAlso`; no coordinate enters RDF.
- em.ttl 1.6.6 (`em:vertexCount`, `em:crs`, `oa:` prefix); node datamodel
  1.6.11 (mapping text of AnnotationRegionNode only); 8 mappings re-stamped.

### Changed (2026-10-06 — the place of a reading, part 3: `data.geometry` migrates)
An extractor's legacy `data.geometry` (EMStudio from 2026-10-05:
`{kind:"passage", start, end, text}` or `{kind:"point3d", p, on}`) becomes, on
opening, a place node it `extracted_from` (`annotation.migrate_reading`, run
by `parse_emjson` / `parse_container`). The field is read, never written
again. A point needs a folder for its glb: `load_emjson_file` /
`load_container_file` pass the file's folder (`project_root`); a dict opened
in memory keeps the field (the only copy of the coordinates), warns, and the
next open from a file completes it. `on` is resolved by id, then by the name
of a model/document (kept as `on_mesh` on the place), then the one document
the extractor reads. A region of another kind already read shadows the field
(left alone, reported); an unknown kind is left alone and said.

### Added (2026-10-06 — the place of a reading, part 2: the glb)
- `s3dgraphy.geometry.reading_glb`: `write_glb` / `read_glb` (and
  `glb_bytes` / `parse_glb`), by hand, no dependency: one float32 VEC3
  accessor, glTF mode 0 POINTS (point), 1 LINES (line), 3 LINE_STRIP
  (polyline, open). Coordinates verbatim, in the model's glTF frame (Y-up,
  scene-local, metres) — the proxies' frame. Checked: Blender 5.1 imports the
  three as loose vertices, one edge, an open chain.
- `place_reading` for the 3D kinds: region `─has_semantic_shape→`
  SemanticShape(`type="generic"`, `url="readings/<region id>.glb"`), the file
  written under `project_root` beside `proxies/`; without a root the nodes
  are made and the result warns the file was not written
  (`write_reading_glb`).
- `api.measure(…, project_root=…)` re-reads the glb and reports whether it
  agrees with the node's cached vertex_count/length (`glb.agrees`).

### Added (2026-10-06 — the place of a reading, part 1: the node)
E.D. 2026-09-29: the place a reading looked at is ONE node,
`AnnotationRegionNode`, with a new `geometry_kind`: `region2d` (default — every
older region), `passage` (`start`, `end`, `text`; selector `char=s,e`),
`point`, `line`, `polyline` (coordinates in a `.glb`, never in the node, which
keeps `vertex_count` and, for line/polyline, `length` + `unit` + `crs`).
- `api.place_reading(graph, extractor_id, on_id, geometry)` fixes the place:
  `extractor ─extracted_from→ region ─is_on_resource→ on`; placing it again
  moves the reading (the old `extracted_from` goes, the old region stays).
- `api.measure(graph, region_id)` → `{length, unit, crs, value}`; `value`
  (`"1.234 m"`) is what «Usa come valore» writes.
- Node datamodel 1.6.10; connections 1.6.27: `is_on_resource.target` += the
  three representation models (a 3D reading sits on a model). The `.glb` is
  reached with `has_semantic_shape`, the proxy's hinge: no new edge.
- RDF: `P2_has_type` carries `geometry_kind` for the new kinds, a passage its
  `char=` selector. The quote and the measure are not projected yet.
- The 8 shipped mappings re-stamped against the new datamodels.

### Added (2026-10-05 — the stamp writes and reads its title and description)
dtcstamp 46b3b78 gave the stamp an optional `self.label` (title) and
`self.description`, outside `substance`. Now s3Dgraphy uses them:
- `stamp.emit` writes `self.label` from the resource's `name` (omitted when it
  repeats the id or the digest) and `self.description` from its description.
- `stamp.absorb` brings them to the node the stamp feeds as a **marked copy**
  (`data["copied_from_stamp"] = ["name", "description"]`), never over a name
  or description a person wrote; a later stamp may update a copy. Also on a
  deduplicated absorb (the words are not substance), never on a dry run.
  `AbsorbResult.courtesy` lists the fields copied.
- The shelf keeps the receipt in dtcstamp's one form: `shelf.shelve_stamp` /
  `api.shelve_stamp` store `dtcstamp.receipt(stamp)` on
  `data["stamp_receipt"]`, and `_entry` reports it as `receipt`.
A stamp without title and description stays valid all the way.

### Changed (2026-10-05 — the `SOURCE_i` column in the xlsx)
E.D. 2026-09-29: the Claims sheet's `DOCUMENT_1` / `DOCUMENT_2` become the
generic **`SOURCE_1` / `SOURCE_2`**: the id of a document or of a
stratigraphic unit, the kind resolved from the id (a document first). The
extractor is named `<source>.<nn>` either way. `DOCUMENT_i` stays valid for
the sheets already written: the importer (and `api.write_em_data`) reads it
as `SOURCE_i` without the drift warning; a sheet carrying both keeps
`SOURCE_i` and fills its blanks from `DOCUMENT_i`, a disagreement is a
warning. The exporter, `UnifiedXLSXImporter._COLUMNS`, the StratiMiner
prompt, `em_data_template.xlsx` and the importer docs write `SOURCE_i`. An
unresolved id is a warning (`unknown SOURCE …`), as an unknown document was.
An annotation region is a legitimate source in the graph but has no sheet in
the workbook, so its id does not resolve from a workbook alone.

### Changed (2026-10-05 — the RDF round trip stays complete)
E.D. 2026-09-29: the round trip is a technical transformation, not a
publication. `RDFExporter(mode="round_trip")` (the default, and
`api.project_ttl` / `api.container_to_ttl`) no longer leaves out AI-made nodes
no person verified: they travel with their `ai_assisted` marker, unflagged,
and come back unvalidated (ttl → graph → ttl isomorphic). Only
`mode="publish"` leaves them out, and with `include_unvalidated=True` carries
them marked «⚠︎»; `include_unvalidated=True` with `round_trip` is now a
`ValueError`. `api.container_to_ttl` gains `mode` and `include_unvalidated`.
The other exits towards others (html, docx, LaTeX, ipynb, xlsx) are unchanged:
they exclude by default.

### Changed (2026-10-04 — two English phrases)
Connections datamodel **1.6.26**: `combines.ui_phrase.as_source` «{node}
combining {x}» → «{node} of {x}» («Combiner of D.3.1»; the other languages
already read «di/de/von»). `has_property.ui_phrase.as_source` «{node} with
{x}» checked for every owner the edge admits (unit, document, RMDoc, epoch,
graph) and kept. `datamodel_translations.json` **1.4** (the English of that
phrase).

### Added (2026-10-04 — AI support and its verification, on nodes)
Connections datamodel **1.6.25** (E.D. 2026-09-29): an AI proposal a person
accepts stays signed by the person, with the mark «supporto AI», and stays
among the warnings until a person verifies it with their ORCID. The narrative
blocks already did this; now nodes do, with the same names, in `data`. See
`validated_by.node_verification_note`; no edge changed.

- `s3dgraphy.ai_validation`: `data.ai_assisted = {model, by, prompt_ref,
  fields?}` (`by` = the AuthorAINode; no `fields` = the whole node);
  `data.validated_by` (a human AuthorNode with a well-formed ORCID) and
  `data.validated_at`. `mark_ai_assisted` (clears a previous verification),
  `validate_node`, `unvalidated_ai`, `export_view`. The block's word
  `ai_generated` is read on a node as an alias.
- `api.unvalidated_ai`, `api.mark_ai_assisted`, `api.validate_ai`.
- Exports: xlsx (`UnifiedXLSXExporter(..., include_unvalidated=False)`), RDF
  (`RDFExporter(..., include_unvalidated=False)`, both modes; `project_ttl`)
  and html/docx (through `bake_narrative`: `excluded_nodes`, `pending_nodes`)
  leave out unvalidated AI nodes by default — a whole node with its edges, or
  the listed fields emptied. Forced, each touched text field starts with «⚠︎».
  em.json is the record and is never filtered.
- RDF carries the marker as `em:aiAssistedBy` / `em:aiModel` /
  `em:aiPromptRef` / `em:aiAssistedField` and the verification as
  `em:validatedBy` (domain widened to crm:E1) / `em:validatedAt`, all declared
  in `em.ttl`; the importer reads them back into `data` and takes «⚠︎» off
  the text, so a forced round trip is isomorphic. A forced xlsx read back
  keeps the node AI-assisted and unverified instead of laundering it.
- Narrative `Block` gains `validated_at` (set by `endorse`).
- The CRDT merges `ai_assisted`, `validated_by`, `validated_at` as content,
  like every `data.*` field (none is in `META_KEYS`).

### Changed (2026-10-04 — an extractor may read from a unit)
Connections datamodel **1.6.24** (E.D. 2026-09-29, extending the proposal of
2026-09-28 on SF/RSF): `extracted_from.target` += `StratigraphicNode`, the
whole family by class (US, USV/s, USV/n, SF, RSF, VSF, USD, serSU, USN…). An
extractor may read from a unit that itself has the property it feeds. See
`extracted_from.unit_source_note`.

- `api.validate` gains `info`, suggestions that do not touch `ok`: an
  extractor reading from a unit with no property of the name it feeds
  (`diagnostics.extraction_source_hints`, direct or through a combiner).
- xlsx: `DOCUMENT_i` may name a `Units.ID`; the exporter writes a unit source
  that way and the importer resolves it, naming the extractor
  `<unit>.<nn>` as it names `<document>.<nn>`.
- The Aiano case (extractor `SF04.2` → `SF04`) is no longer «outside the EM
  language»: its degraded edge now has one reading, `extracted_from`. Two tests
  that pinned the old refusal moved to a pair that still has none
  (extractor → property).

### Added (2026-10-04 — a property with more than one owner)
Connections datamodel **1.6.23** (E.D., revisione della scrivania v7): a
PropertyNode may have more than one incoming `has_property`. A unit
*instantiates* another's property — a USV/s takes the `material` of the US it
completes — and the property stays one, with one value and one chain. The
inheritance is declared, never automatic: the inheriting edge carries
`attributes["inherited"] = True`. The property stays in its original owner's
ParadataNodeGroup; see `has_property.owners_note`.

- `s3dgraphy.ownership`: `inherit_property`, `original_owner` (the unmarked
  edge, else the paradata group, else the earliest `created_at`, else not
  stated), `property_owners`, `shared_properties`; the same three in `api`.
- xlsx: an inheriting owner is a Claims row with `TARGET2_ID` = the original
  owner and a copy of the value; the importer links it to the original's
  property instead of minting a second one (it used to split the property in
  two). A row whose original cannot be found warns and stays a claim.
- RDF: the inheriting `has_property` also goes out as `em:inheritsQualia`
  (`rdfs:subPropertyOf em:hasQualia`, declared in `em.ttl`); the importer puts
  the mark back on the edge.
- Merge: replacing one owner's qualia (`_remove_qualia_subtree`) no longer
  deletes a property that another owner still has; only that owner's edge goes.
- GraphML patcher places a shared property beside its original owner.

### Added (2026-10-02 — the edges learn to speak)
Connections datamodel **1.6.22**: `edge_types.<edge>.ui_phrase` =
`{as_source, as_target}`, the phrase a menu uses to create a node linked by
that edge («{node} above {x}», «{node} of {x}», «{node} for {x}»), on the 34
edge types EMStudio's menus can propose (measured). `{node}` is the new node's
type label, `{x}` the existing node's name; `as_source` when the new node is the
edge's source. EM language, so it lives here, not in a consumer's i18n.

- `datamodel_translations.json` 1.2: new section `edge_types`, fields
  `ui_phrase_as_source` / `ui_phrase_as_target`, drafted in all nine languages
  (`validated_<lang>: false`). `datamodel_i18n.edge_ui_phrase(edge, direction,
  lang)` reads it with the English fallback; `seed`, `--check`, `stats` and the
  xlsx cover it.
- `tests/test_edge_ui_phrases.py`: both placeholders in every language, keys
  that point to existing edges, the measured menu set covered.

### Added (2026-10-02 — the document is drawn from paths)
`em_visual_rules` **1.6.21**: `2d_glyphs.document`, generated from
`src/2D/document.svg`, and `2d_render_glyph_types.aspect.document` = 0.636
(the drawing and the yEd palette node; EMStudio's 0.78 measured its own
hand-drawn sheet). New role `border` (restyled from `document_variant_styles`,
never by a theme) and new list `2d_render_glyph_types.sheet_types`: the
document has paths but its label sits on the sheet, so it is not in `types`.
`document.svg` redrawn without changing a pixel so its outline is a stroke.

### Changed (2026-09-28 — an epoch's properties are its own; sub-epochs from `PARENT`)
Connections datamodel **1.6.21**: `has_property.source` += `EpochNode`,
`GraphNode` (E.D., revising 1.6.1). Every node that accepts properties
receives them directly; the ParadataNodeGroup is a grouping on top, not a
passage.

- `UnifiedXLSXImporter`: a claim whose `TARGET_ID` is an epoch
  (`absolute_time_start`, …) now lands as `EpochNode —has_property→
  PropertyNode` with its full paradata chain. It used to degrade silently to
  `generic_connection`: 29 edges on StratiMiner BM01 v6.2, 39 on BM03 → 0.
  No ParadataNodeGroup is created.
- `Epochs.PARENT` (optional; aliases `PARENT_ID`, `PARENT_EPOCH`) →
  `has_sub_epoch` PARENT → epoch. An assertion, never inferred from
  START/END; unknown PARENT, self-reference and cycles warn and write nothing.
  Described in `StratiMiner_Extraction_Prompt.md` (Sheet 2).
- `api.validate` reports, under `issues`, a PropertyNode that sits in X's
  ParadataNodeGroup without `X —has_property→` it
  (`diagnostics.paradata_group_incoherences`).

## [1.6.0.dev22] — 2026-09-28 (PyPI; commit 44820e1)

Everything below was already in the 1.6.0.dev22 wheel on PyPI.

### Added (2026-09-20 — FMPXML, a FileMaker export read as the table it is)
`format_type: "fmpxml"` joins `sqlite`/`xlsx`/`csv`/`xml`, for the
`FMPXMLRESULT` shape DANA (Israel Antiquities Authority) and many other
excavation databases produce. XML syntax, table shape: field names declared
once in `METADATA`, values matched to them BY POSITION in `RESULTSET/ROW/COL/
DATA`.

A format of its own and not a flavour of `xml`, because the plain XML reader
does **not fail** on one of these — it finds the same path repeated N times per
record, cannot tell one field from another, and produces rows whose columns
collide. Silent, and it looks like data.

- `FMPXMLImporter` inherits from `XMLImporter` and overrides one thing: how a
  record becomes a dict. Everything downstream — `column_mappings`, relations,
  filters, the base importer — is unchanged, so a FileMaker source behaves like
  any other table.
- `sniff_format(path)` reads the root element of an existing `.xml` and returns
  `fmpxml` when it is one. `detect_format` still goes by extension alone and
  opens nothing.
- `mapping_source_fields` returns `declared_rows` (`RESULTSET/@FOUND`) beside
  `read_rows`. They differ only on a truncated file, and a truncated import that
  reports success is the failure nobody notices until much later.
- Declaring `record_path` or `table_name` on a `fmpxml` source is a warning:
  one table per file, nothing to select inside it.

**Chosen over a converter on purpose.** A script writing CSVs beside the source
would work and would leave a second copy of every dataset on disk — the wrong
default for an excavation database under a partner's licence. A mapping that
reads the export where it lies copies nothing.

**Measured on the Yavneh Area M4 export** (Israel Antiquities Authority, DANA):
173 loci in, 976 nodes, 803 edges, no warnings. And one thing found only by
looking at the values: `d_locus_no` in `loci.xml` is always numeric (`35005`)
while the column of that NAME in `stratigraphy.xml` carries the prefixed form
(`W35005`, `#35009`, `W35050 [W35011]`). Same name, two files, two contents.
Using the numeric form as identity loses 47 of the 161 loci the relations refer
to; `d_locus_no_canonical` loses none. It is now in the schema documentation,
because it is a trap any FileMaker export can set.

### Added (2026-09-19 — IMPMAP, attaching a table to a graph that is already right)
Loading a legacy dataset has **two modes**, and only one of them was reachable
from `mapping_apply`: the table brings the stratigraphy (relations in the
columns, the graph born out of the dataset), or **the graph brings the
stratigraphy and the table brings the rest** — no relation columns anywhere, a
sequence drawn by hand, and a spreadsheet that goes on being edited elsewhere and
re-read. The second is by far the more common, and it was the dangerous one.

- **`unmatched` / `unmatched_count` in the `apply_mapping` report.** In
  `enrich_only` a row whose key matches no node is SKIPPED — right — but it was
  skipped into a per-row warning and nothing else. Measured before this round: a
  host graph of 620 nodes enriched from a csv holding one typo (`su = 99999`) →
  **624 nodes, `99999` created, zero warnings**; with `enrich_only` reachable but
  silent, the damage simply moves from "a typo invents a unit" to "a typo loses a
  row", which is harder to see. `BaseImporter.unmatched` collects the keys that
  found nothing, in reading order, each once — one attribute, filled by the same
  branch in `base_importer` that all four importers reach, plus the
  pyArchInit importer's own copy of that branch (which keeps its richer
  `orphans` beside it). Empty unless `enrich_only`: everywhere else an unknown
  key legitimately creates its node, and "unmatched" would name every row.
- The not-ok returns carry the two keys as well, so a caller reads the report's
  shape once.
- Stated because the second mode rests on it, and verified rather than assumed: a
  descriptor with **no `relations` at all** is a valid mapping.
  `mapping_validate` asks for an `is_id` — the join key — and nothing more. No
  schema change was needed.

### Fixed (2026-09-19 — REV1, the reverse of a relation is the same relation)
The connections datamodel has declared the inverses since 1.5.3 (`overlies` ⇄
`is_overlain_by`, `cuts` ⇄ `is_cut_by`, `fills`, `abuts`, `is_after` ⇄
`is_before`, ~45 more) and `connections_loader` expands them correctly. **Two
places did not read that expansion**, independently, and neither is a new
feature: both are the library disagreeing with itself.

- **`mappings/authoring.allowed_edges()` read the RAW json**, which holds
  canonicals only — so `mapping_validate` **refused** a relation declaring
  `is_overlain_by` while `Graph.add_edge` accepted that very edge without a
  warning. A validator stricter than the graph sends an author to fix something
  that was never wrong. It now reads `get_connections_datamodel()`, so the set is
  canonicals **+ reverses** (20 edges US→US where there were 13). The entry shape
  is unchanged and **grew** two keys: `is_canonical` and `canonical` (plus
  `is_symmetric`), so an editor can show a reverse AS a reverse. Honest limit,
  stated: a reverse carries its canonical's CIDOC mapping, because the datamodel
  declares the property once, in the canonical direction — and `cidoc_index()`
  still resolves CIDOC → canonical only.
- **`mapping_edge_groups()`** therefore lists both directions and each group now
  carries **`canonical_count`** beside `count`. The drift guard that watches the
  datamodel's size counts the canonical one: a reverse is the same property read
  backwards, not a 57th edge.

### Added (2026-09-19 — REV1, canonicalisation on import, OPT-IN)
- **`source_settings.canonicalize_reverse: true`** (default `false`) in
  `importer/base_importer._process_stratigraphic_relations`. On, a relation whose
  `edge_type` is a reverse is stored as its **canonical with source and target
  swapped**; a **symmetric** edge (`reverse: null` in the datamodel —
  `is_bonded_to`, `equals`, `has_same_time`, …) is **not** swapped and is
  deduplicated on the **unordered** pair. Everything else collapses by itself:
  the `{source}_{type}_{target}` id is already deterministic, so after the swap
  the two registrations of one fact ARE one id.
  - **Why it was needed**: a US card records the same physical relation from both
    sides — "1 copre 2" on one row, "2 coperto da 1" on the next — and that made
    **two edges for one fact**, with nothing downstream able to tell.
  - **Why only here**: this method is the single point where a relation read from
    a legacy table enters the graph. `Graph.add_edge` is untouched, so
    `import_graphml`, merge, contract and the crdt ops are **bit-identical**.
  - **Why opt-in**: EMStudio and Heriverse have not been re-vendored (Heriverse
    still ships datamodel 1.6.2 and has materials for edges that no longer
    exist). **It will become the default once they are aligned**, and removing
    the flag is when `Graph.add_edge` gets looked at again.
  - The truth table is **the datamodel**, read through
    `get_connections_datamodel()`. No second dictionary of inverses was written
    into this repo — a test asserts the four reverse names appear as literals
    exactly once, in the fallback branch. (pyarchinit-mini keeps its own
    `REVERSE_TO_FORWARD`, which maps `is_after` → `overlies` and so confuses the
    temporal plane with the physical one; that copy is the one to delete, not to
    copy.)
- **`STRATIGRAPHIC_EDGE_TYPES` is now derived**: a hand-written seed of six
  (`overlies`, `cuts`, `fills`, `abuts`, `is_bonded_to`,
  `is_physically_equal_to`) closed under the datamodel's `reverse`. It resolves
  to **the same ten names** it has always held — deriving changed nothing, which
  is the measure. `bonded_to` and `equals` are deliberately NOT seeded: widening
  what counts as edge-only would silently change mappings that name them.
- **`api.mapping_apply` reaches what the module function already accepted**:
  `injector` (who is answerable for what a call added) and the new `enrich_only`.
- **`enrich_only`** on `apply_mapping` / `api.mapping_apply`: the table importers'
  `_use_existing_graph` was forced to `False` unconditionally (rightly — passing a
  graph used to make every row vanish), which left pure enrich-only unreachable.
  It is now a parameter, default `False`, and it is forwarded to the inline
  importers too, which already had it in their constructors.


### Added (2026-08-24 — Shelf, Traccia A: role · URI-only · modes · EM Data table)
Four **additive** things on the shelf substrate that already exists. Nothing was
rebuilt and `LinkNode` was NOT renamed (breaking, coordinated, still deferred).

- **`role` on a shelf resource** — `ResourceNode.ROLES = ("comparandum",
  "internal_source")` + `set_role()` / `role()`, and it is **orthogonal** to the
  three fences and to residency: an own-study asset can be a comparandum, an
  external URI can be a source inside this study's own argument. Stated, never
  derived, and there is deliberately **no `effective_role`** — an unstated role is
  unset, not a default. Written by `add_to_shelf(role=…)`, reported by
  `list_shelf`, carried by `instantiate_from_shelf`, persisted in the em.json.
- **URI-only acquisition** — `JSON_config/acquisition_mappings/uri.json` +
  `acquisition.uri_record()` + `api.uri_acquisition_record()`: pasting a link
  makes a shelf entry that is the URI plus `access = {mode: open|subscribe,
  endpoint?}` and a D12 event. **No bytes are copied and no object store is
  touched**; the resource id is derived from the URI, so pasting it twice is one
  entry. New declared acquisition kind **`uri_reference`** in
  `em_visual_rules.json` (`download` would have recorded a retrieval that never
  happened) — consumers re-vendoring the rules pick it up.
- **`shelf_entry_status()`** — `{in_use, role, mode, used_by}`, DERIVED: `in_use`
  is the hatting reference-check, and it is literally the function the
  remove-cleanup already trusted (`referrers()`), so "is this in use?" has one
  answer. `mode` is `used_in_graph` / `only_shelf`, not a third state to keep in
  step.
- **`shelf_table()`** — the ShelfGraph as **EM Data rows** (typed columns, like
  the Units/Epochs/Documents sheets): name · media_type · residence[disk|minio|uri]
  · locator · role · mode · size · scope · residency · access · checksum. A
  read-model derived on every call, and deliberately **not** a sheet of
  `em_data.xlsx` (that importer fails fast on a missing sheet; the shelf's
  round-trip is the em.json).
- `api.add_to_shelf` now forwards `checksum` / `scope` / `residency` / `role` /
  `media_type` / `size` / `access` to the core, which already accepted them — a
  caller on the `api` surface could not state a fence at all before.


### Changed (2026-08-05 — BUGFIX-CONN3, connections datamodel → v1.6.7)
- Closes the two silent follow-ups of CONN2 (a legacy import edge and a shelf
  attach that both went quietly wrong once `has_visual_reference` moved to a
  LinkNode target).
- **Legacy import** (`import_graphml.enhance_edge_type`): a dashed
  `PropertyNode → DocumentNode` connector now imports as **`has_documentation`**
  (P70i_is_documented_in — the property is documented in the source), not the
  now-illegal `has_visual_reference`. The rarer `CombinerNode / bare ParadataNode
  → DocumentNode` is left as **`generic_connection` with a warning** (no honest
  single reading; a combiner cites no document and the DTC evidence chain
  property←combiner←extractor→document is NOT synthesised at import). Zero illegal
  edges produced.
- **Domain choice (declared)**: `has_documentation.source` was **widened** to add
  **`PropertyNode`** (judicious — a property may be documented in a source; P70i
  reads true). Extractor/other rules unchanged. Alternative considered and
  rejected: leaving PropertyNode→Document as warning+generic — but the honest
  typed reading (has_documentation) is available and preferred, so only the rarer
  combiner/paradata case falls back to generic. `em.ttl` needs no change
  (has_documentation maps directly to crm:P70i, no em: subproperty declared).
- **Shelf** (`shelf/core.py`): `hat_as_document` no longer offers
  `has_visual_reference` (`_DOC_ATTACH_EDGES` = extracted_from, has_documentation);
  a Document attaches via documentation/extraction, and a PropertyNode→Document
  now attaches as `has_documentation`. New **`hat_as_visual_resource`** attaches a
  **LinkNode** image via `has_visual_reference` from a PropertyNode — the correct
  home of a visual reference after CONN2 (no facet node: the visual resource IS
  the LinkNode). Datamodel-gated (a non-Property source is refused, not degraded);
  orphan cleanup via the shared `remove_resource` reference-check. Exposed on
  `api` and `shelf.__init__`.
- Tests: `test_importer_edge_hygiene` updated (property→document = documentation;
  combiner→document = generic+warning); `test_shelf_facets` +4
  (visual-resource attach / refuse-non-property / idempotent; document never uses
  visual_reference). Suite green, baseline FAILED unchanged.

### Changed (2026-08-05 — BUGFIX-CONN2, connections datamodel → v1.6.6)
- **`has_visual_reference` source/target corrected** (closes the two open domain
  questions from BUGFIX-CONN; E.D. 2026-08-05):
  - **SOURCE** narrowed from `[PropertyNode, ExtractorNode, CombinerNode,
    ParadataNode]` to exactly **`[PropertyNode]`**. Only a property (an asserted
    quale) is what a visual reference illustrates. Because Extractor/Combiner/
    Document are all subclasses of `ParadataNode`, dropping the generic parent
    now excludes them by class hierarchy. The extractor/combiner `denied_edges`
    added in v1.6.5 become redundant for this edge but are KEPT as a defensive
    guard (they still bite if the source is ever broadened back to `ParadataNode`).
  - **TARGET** changed from `[DocumentNode]` to **`[LinkNode]`** (the resource-layer
    image node, E73 Information Object / `ExternalResourceReference` — the same
    P67 hinge RM/RMDoc use via `has_linked_resource`). The oddity was a visual
    reference pointing at a source-document (E31); it now points at a visual
    resource, keeping `DocumentNode` = *fonte*.
- **CIDOC**: mapping stays `P138i_has_representation` with the target co-typed
  `E36_Visual_Item`. Now range-consistent: `E36 ⊂ E73` (LinkNode's base class),
  where it was strained for an `E31` Document. `rdf_exporter` co-typing is
  target-agnostic → no logic change, comment updated. `em.ttl`
  `em:hasVisualReference` domain `em:Paradata → em:Qualia`, range `E36` kept.
  **CIDOC confirmation still owed to Felicetti** (E36 as target class, as for USNt).
- **Follow-ups flagged** (need E.D. domain decisions, NOT silently rewired):
  (a) `import_graphml.enhance_edge_type` still maps `PropertyNode/Combiner/
  ParadataNode → DocumentNode ⇒ has_visual_reference` (legacy yEd heuristic, now
  produces an edge the datamodel refuses); (b) `shelf.hat_as_document` lists
  `has_visual_reference` among the Document-attach edges — it can no longer
  validate (target is LinkNode), so a paradata attach silently no longer attaches;
  a `hat_as_visual_resource(LinkNode)` + `has_visual_reference` path is the proper home.

### Added (2026-07-11 — .em.json v1 freeze)
- **`.em.json` v1 native format** (frozen 2026-07-11): `exporter/emjson_exporter.py`
  (header with format semver, generator, datamodel_versions, ontology_versions;
  FLAT graph section: nodes[]/edges[]; optional layout section) and
  `importer/emjson_importer.py` (Node.node_type_map factory, generic
  constructor binding, graceful degradation for unknown node types,
  count-stable round-trip). Round-trip test: `tests/test_emjson_roundtrip.py`.
  Design decision record: EMStudio repo, `docs/emjson-v1-draft.md` — the flat
  shape makes the bucket-enumeration bug class structurally impossible;
  the bucketed Heriverse payload (json_exporter) remains as legacy
  transitional format until Heriverse 1.6 adopts `.em.json`.
- `referenced_ontology_versions` header block in node and connections
  datamodels (2026-07-10).

### Changed (2026-07-10/11 — CIDOC serialisation pass, em.ttl → v1.6.1)
- RDF exporter: dual emission (em: subproperty + CRM predicate) generalised;
  CRMinf belief skeleton (J2→I2) with J4→I17 One-Proposition Set /
  J4→virtual-unit / J5→I6 expansion; has_visual_reference → P138i + E36
  co-typing; has_author → prov:wasAttributedTo; epoch edges → P10/P132
  (AP13/AP9 removed); SE re-anchored E5 → crmarchaeo:A5; confidence_level
  qualia → crminf:I6_Belief_Value.
- json_exporter: RSF, UL, USN, serUSD, BR added to the stratigraphic buckets.


The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased] — v1.6.0 (in development)

### Architectural game-changer

This release adopts the **RDF triplestore as the persistent source of truth**
for EM data. The in-memory property graph (Blender, s3dgraphy Python) is now
treated as an editing cache; the triplestore is where the data lives. This
unblocks: (a) SPARQL queries as a daily-workflow capability, (b) multi-tool
read/write to the same dataset (Blender + web viewers + analytics + AI
pipelines), (c) formal HDT-O integration (every EM graph is an HC16 Heritage
Proposition Set attached to one or more HC2 HDTs).

The TTL export shipping in v1.6.0 is the **first** of three pieces (export,
endpoint read, endpoint write) — see `docs/s3dgraphy_roadmap.rst` for the
v1.6.0 → v1.7.0 plan.

### Added — Ontology layer

- **`em.ttl`** (`JSON_config/em.ttl`) — first formal Extended Matrix
  ontology. 30+ classes, 13 object properties, 245 triples. Declares the
  `em:` namespace (https://w3id.org/em/ontology#) — placeholder until a
  resolvable IRI is published. Covers: authors (HumanAuthor, AIAuthor +
  abstract Author), virtual SUs (VirtualSU + structural/non-structural/
  documentary/special-find variants), real SUs (NegativeSU, ReusedSpecialFind,
  DisplacedSpecialFind), series (4 types), events (StratigraphicEvent,
  TransformationSU, WorkingUnit, ContinuityNode), TimeBranch, RepresentationModel
  (+ 3 specializations), SemanticShape, Rights (License, Embargo, EMGraph),
  Qualia (paradata shell), Paradata head (I1_Argumentation), AP11 subproperties
  (abuts, cuts, fills, overlies, bondedTo, physicallyEquals).
- **`hdto_extension.ttl`** — minimal HDT-O subset aligned with ECHOES
  Deliverable D7.1 ("The Digital Commons"). 67 triples, 5 classes (HC1, HC2,
  HC14, HC15, HC16), 7 properties (HP1 + HP1i, HP3 + HP3i, HP29, HP33 + HP33i)
  with scope notes citing D7.1 §4. Namespace placeholder
  `https://w3id.org/hdto/ontology#`. Companion to em.ttl for HDT-O containment
  expression.
- **HDTNode** — new node type representing an HC2 Heritage Digital Twin
  inside an EM graph. Python class `HDTNode` (node_type='hdt') with
  heritage_entity_iri + valid_from/until. Hierarchically composable via
  `has_digital_twin_component` (HP3 inverse, transitive). EMGraph → HDT
  attachment via `contains_proposition_set` (HP33).

### Added — Node datamodel (v1.6.0)

- **`em_extension` block** on 29 of 41 node classes — declarative single
  source of truth for class IRIs (uri, rdf_type, subclass_of, extension_status,
  rationale). Replaces the deprecated `cidoc_s3d` field of invented strings.
- **AuthorNode split** into `AuthorNode` (human, em:HumanAuthor) and existing
  `AuthorAINode` (AI, em:AIAuthor). Both exported from `nodes/__init__.py`.
  Connections datamodel `has_author` already referenced AuthorAINode — the
  declaration was missing.
- **GraphNode** properly exported. New `container_nodes` section in node
  datamodel. Multi-typed as em:EMGraph + crm:E73_Information_Object +
  prov:Bundle + hdto:HC16_Heritage_Proposition_Set.
- **HDTNode** added to node datamodel `container_nodes` section.
- **Virtual SUs** semantic fix — `StructuralVirtualStratigraphicUnit`,
  `NonStructuralVirtualStratigraphicUnit`, `VirtualSpecialFindUnit` now
  declared as `crminf:I4_Proposition_Set` (propositional) not `crmarchaeo:A2`
  (physical, wrong semantics).
- **NegativeStratigraphicUnit** mapped to `crmarchaeo:A3_Stratigraphic_Interface`
  (the correct CRM class for a removal interface) — was wrongly mapped to a
  non-existent "A8 (Negative)".
- **DocumentaryStratigraphicUnit** declared as `em:DocumentaryVirtualSU`
  (a virtual SU inferred from documents) — was wrongly mapped to E31 Document
  (confused the SU with its sources).
- **ParadataNode** primary mapped to `crminf:I1_Argumentation` (was E31
  Document — paradata is reasoning, not documentation).
- **ExtractorNode** mapped to `crminf:I7_Belief_Adoption` (more specific
  than the previous E7 Activity).
- **CombinerNode** mapped to `crminf:I5_Inference_Making`.
- **TimeBranchNodeGroup** mapped to `em:TimeBranch ⊂ crm:E4_Period` with
  `em:contrastsWith` (symmetric). Was mapped to I2_Belief which over-typed
  (everything in EM is propositional by design).
- **RepresentationModel** subclasses (Doc, SF) declared as proper subclasses
  of `em:RepresentationModel` ⊂ crmdig:D1, with structural P138 target
  type constraints (was flat).
- **SemanticShape** mapped to `crmgeo:SP5_Geometric_Place_Expression`
  (was E36 Visual Item — too generic).
- **PropertyNode** declared as `em:Qualia` shell — the specific CIDOC class
  is resolved at serialization time by the qualia type (see em_qualia_types
  v4.0).

### Added — Canonical-edges series (v1.6.0)

The pyArchInit ↔ canonical-edge translation is now a single,
testable, public module (`s3dgraphy.sync.rapporti`). Physical
stratigraphic relationships (`copre`/`overlies`,
`taglia`/`cuts`, `riempie`/`fills`, `si appoggia a`/`abuts`,
`si lega a`/`is_bonded_to`, `uguale a`/`is_physically_equal_to`
and reciprocals) are **first-class canonical edges** in the
property graph; the pyArchInit `us_table.rapporti` column and
the new GraphML `physical_relationships` per-node attribute
are **serialisations only**, never verbatim copies on the
s3dgraphy node.

The series landed in four commits on `s3dgraphy_v1.6dev`:

- **`a934c7b`** — Extracted the vocabulary constants
  (`RAPPORTI_TO_EDGE_TYPE`, `EDGE_TYPE_TO_RAPPORTI_IT`,
  `RAPPORTI_SHORTHAND`, `EDGE_TYPE_DIRECTION_FORWARD`,
  `CANONICAL_UNIT_TYPES`, `CONTINUITY_UNIT_TYPES`) from
  `graphml_writer.py` and `graph_ingestor.py` into the new
  public `s3dgraphy.sync.rapporti` module. Back-compat shims
  keep the legacy private names importable from their original
  modules.
- **`c0303e5`** — Moved the dispatcher (`select_rapporti_label`,
  `resolve_unita_tipo_for_dispatch`, `strip_us_prefix`) and the
  parse/serialise APIs (`parse_rapporti`,
  `serialize_rapporti_from_edges`) into `sync.rapporti`. Defines
  the canonical 5-tuple `(edge_type, target_us, area, sito,
  swap)` that consumers iterate over.
- **`ce308d3`** — Migrated `graph_projector.py` to consume
  `parse_rapporti()` instead of its inline `ast.literal_eval` +
  direct lookups against the legacy constants.
- **`2823095`** — GraphML import + export for the
  `physical_relationships` per-node packed string (EM 1.6 palette
  format, byte-identical with the pyArchInit
  `us_table.rapporti` column). Three serialisations cohabit:
  - canonical edges in memory (single source of truth)
  - graph-level `_s3d_physical_relations` JSON side channel
    (richer, carries per-edge author/document attributes —
    authoritative on import when present)
  - per-node `physical_relationships` packed string
    (interoperability fallback for yEd-hand-authored files or
    pyArchInit-side bridges)

Test surface: +57 tests across
`tests/sync/test_rapporti_vocabulary.py` (13),
`tests/sync/test_rapporti_parse_serialize.py` (38) and
`tests/sync/test_graphml_physical_relationships_d13.py` (6).
The series has zero regressions vs. baseline (385 passed / 8
pre-existing failures / 37 skipped).

Cross-tracker references:
- `s3dgraphy #16` — canonical edges + reciprocity + paradox
  detection (covered).
- `EM-blender-tools #30` — companion yEd palette change
  (`physical_relationships` on US-type nodes; the s3dgraphy
  palette mirror at `src/s3dgraphy/templates/em_palette_template.graphml`
  is updated by commit `1c195f1`).

### Fixed — v1.6.0.dev8: multilingual `unita_tipo` recognition (PR #22, closes #21)

pyArchInit localises the US / USM `unita_tipo` codes per UI language
(its `pyarchinit_i18n_stratigraphic.UNIT_TYPE_ABBREV` is the source of
truth), so a non-Italian site was silently broken by the canonical-
edges series shipped in dev7: rows with `SU` / `WSU` / `SE` / `MSE` /
`UE` / `UEM` / `USZ` / `ΣΜ` / `ΤΣΜ` were skipped by the stratigraphic
gating in `graph_projector.populate_graph`, and any surviving edges
fell through to the `>>` / `<<` shorthand in
`serialize_rapporti_from_edges` because `CANONICAL_UNIT_TYPES` only
recognised the Italian codes `{"US", "USM"}`.

Fixed by Enzo Cocca (PR #22, closes #21):

- **`s3dgraphy.sync.rapporti.UNITA_TIPO_CANONICAL`** — new dict
  mapping `localized → canonical` for the US / USM atoms (it/fr/ro ·
  en/ar · de · es/ca/pt · ro-USM · el). Doubles as the normalisation
  source via the new public `canonical_unita_tipo()` helper, and
  `CANONICAL_UNIT_TYPES` is now derived from the dict keys so the two
  never drift. Co-located with the existing prefix-strip regex that
  already enumerates `SU|SE|WSU|MSE|UE|…`.
- **`graph_projector.populate_graph`** — the stratigraphic-row gating
  and the node-class factory route `unita_tipo` through
  `canonical_unita_tipo()`. The original code stays verbatim in
  `attributes['unita_tipo']` so round-trip writes back the
  site-language value byte-identically; only the dispatch and gating
  read through the alias map.
- **`serialize_rapporti_from_edges`** — anchors the d13 verbose label
  on the source row's own `rapporti` term (capitalised), so the
  packed string byte-matches the originating `us_table.rapporti` in
  the site's UI language (`Covers` / `Couvre` / `Bedeckt` / …).
  Falls back to the canonical Italian verbose when the source carries
  no `rapporti` attribute (e.g. yEd-imported graphs). Virtual units
  (`>>` / `<<`) and continuity (`>` / `<`) keep their shorthand.

Real-data verification on a non-Italian site (Al-Khutm, English UI,
485 US rows): **before** the fix `populate_graph` built 6 nodes / 0
stratigraphic edges (only the few rows still coded `US`/`USM`); **after**,
485 nodes / 2368 edges with all-English d13 labels (`Covers`,
`Covered by`, `Cuts`, `Cut by`, `Abuts`, `Same as`, `Fills`, …), zero
canonical-Italian leak.

Test surface: +2 files in `tests/sync/` —
`test_rapporti_multilingual_d13.py` (parametrised over 11 language
variants, pins multilingual verbose dispatch + localised d13 +
shorthand preservation + yEd fallback) and
`test_graph_projector_multilingual.py` (mutates the `mini_volterra`
fixture to SU/WSU + English `rapporti` and asserts end-to-end node
build + edge build + original-code preservation + English d13 + no
Italian leak). Zero regressions vs the post-dev7 baseline.

The pyArchInit-side stop-gap (vendored copy of `sync.rapporti` +
boot-time monkeypatch on the GraphML exporter import) can be dropped
once `s3dgraphy-1.6.0.dev8` is on PyPI and EM-blender-tools bumps the
bundled wheel.

Broader follow-up: the multilingual story for free-text content (RDF
literal `@xx` language tags on labels / descriptions / notes, CIDOC /
SKOS-aligned, `em.ttl` translations) is spun out as DP-63 on the
dev-site, scoped to EM 1.6 under the StratiGraph umbrella. PR #22's
`UNIT_TYPE_ABBREV`-as-source-of-truth pattern is the precedent for
propagating the source UI language into the importer plumbing.

### Fixed — multilingual relationship-label vocabulary

Follow-up to PR #22: the *unita_tipo* codes became multilingual, but the
stratigraphic **relationship** labels in `RAPPORTI_TO_EDGE_TYPE` were still
Italian + partial English. So `parse_rapporti()` silently dropped a label
from any other UI language — a graph projected from a German / Greek / etc.
site built no edges, and a reciprocity round-trip failed (the English
reciprocal of "Abuts" is "Supports" = `is_abutted_by`, which had no entry at
all). Fixed by Enzo Cocca:

- `sync/rapporti.py`: add `"supports" → is_abutted_by`, and fold the full
  10-relations × 10-languages EM/pyArchInit vocabulary (it/en/de/es/fr/ar/
  ca/ro/pt/el) into `RAPPORTI_TO_EDGE_TYPE` via a small index→edge-type table
  (`_REL_INDEX_EDGE_TYPE` + `_REL_TERMS_BY_LANG`), `setdefault` so explicit
  aliases (e.g. `"bonds with"`) are preserved. Lowercased keys to match the
  parser's lookup. Additive — no public-API or behaviour change for existing
  IT/EN labels.
- Test: `tests/sync/test_rapporti_multilingual_relationships.py` — every
  language term resolves to its canonical edge type, `parse_rapporti`
  recognises labels across all 10 languages, and the reciprocal index pairs
  map to inverse edge types.

### Added — Connections datamodel (v1.6.0)

- Bug fix: typo `ProperrtyNOde` → `PropertyNode` in
  `is_in_paradata_nodegroup.allowed_connections.source`.
- Semantic fix: `has_documentation.mapping.cidoc` changed from
  `P104_is_subject_to` (wrong — P104 means subject to a legal right) to
  `P70i_is_documented_in` (canonical "is documented by").
- `has_timebranch` marked **deprecated** with rationale: duplicate of
  `is_in_timebranch`. Verified usage: `is_in_timebranch` is canonical
  (import_graphml.py:1510, graphml_patcher.py:73); `has_timebranch` lives
  only in JSON config. Scheduled removal in 1.7.0.
- **+4 HDT-O containment edges**: `has_digital_twin` (HP1),
  `has_digital_twin_component` (HP3 inverse, transitive),
  `contains_proposition_set` (HP33), `has_digital_object_part` (HP29).
- Components list aligned with node datamodel (HDT-O, PROV-O added).

### Added — Qualia types (v4.0)

- Verified all existing v3.0 CIDOC-CRM mappings (all correct).
- **+50 new qualia** across categories: volume/area/circumference (dimensional);
  color, texture, finish, patina, hardness, porosity (material); damage_type,
  fragility, completeness (state); tool_marks, joining_technique (technical);
  bounding_box, footprint_area (spatial); duration, terminus_post_quem,
  terminus_ante_quem, relative_chronology (temporal); ceremonial/ritual/
  defensive/domestic/symbolic functions (telic); school, period_attribution
  (stylistic); provenance_history, exhibition_history, publication_history
  (administrative).
- **NEW SUBCATEGORIES**: iconographic (iconographic_subject, narrative_content,
  iconographic_program), semantic (aesthetic_value, religious_significance,
  monumental_status, attribution), ownership (current_custodian, ownership_chain).
- **NEW CATEGORY epistemic** — meta-qualia central to the EM paradata model:
  confidence_level (E54 percentage), certainty_level (E55 enum), uncertainty_factors,
  methodology_used (E29), validation_method, source_quality, primary_contributor
  (E39 ref), review_status, last_modified (E52).

### Added — Visual rules + palette

- Visual styles for `AUTH_AI` (cyan star), `LIC` (gold shield),
  `EMB` (red dashed octagon), `GRAPH` (gray dashed rounded rectangle).
- Palette label prefix `G.` for GraphNode (alongside existing AI./A./LI./EB.).

### Added — RDFExporter (exporter/rdf_exporter.py)

- First serialization pipeline from s3dgraphy Graph to RDF.
- Five formats: Turtle, N-Triples, N-Quads, TriG, JSON-LD, RDF/XML.
- Multi-typing emission from `em_extension.subclass_of`.
- **Conditional PropertyNode mapping** — qualia type drives the CIDOC class
  (height → E54_Dimension, aesthetic_value → crminf:I4_Proposition_Set, etc.).
- AP11 physical-relation discrimination: emits both the specific subproperty
  (em:abuts) AND the generic crmarchaeo:AP11 (so consumers without subproperty
  inference still see the relation).
- Deprecated edges skipped on write.
- Named-graph wrapping per s3dgraphy Graph (one named graph per Graph).
- Stats: graphs, nodes, edges_emitted, edges_skipped_deprecated, edges_unmapped,
  nodes_unmapped, parent_hdt_bindings.

### Added — v1.6.1: parent HDT binding

- `RDFExporter(parent_hdt_iri=...)` — every exported EMGraph emits
  `hdto:HP33i_is_proposition_set_of <parent>` + parent type triple.
- IRI validation: requires absolute http(s)/urn IRI, ValueError on malformed.
- EM-blender-tools `EXPORT_OT_rdf` operator wires the scene field through.

### Fixed — v1.6.0.dev5: RDF qualia lookup (exporter-only, importer unchanged)

Architectural note: this fix lives entirely in the RDF exporter. The
graphml importer is left intact — it preserves raw graphml data
(``name``, ``description``, raw ``value``, ``property_type``). Semantic
enrichment via the qualia vocabulary happens at serialization time,
where it belongs (separation of concerns: importer = data, exporter =
semantics).

- **`exporter/rdf_exporter.py::_Datamodel.get_qualia_crm_iri`** — 4-step
  graceful lookup so the RDF conditional mapping survives common yEd label
  conventions:
  1. exact match (`"height"` → E54_Dimension)
  2. dot-split last segment (`"Dimension.height"` → "height" → E54_Dimension)
  3. lowercase fallback (`"Height"` → "height" → E54_Dimension)
  4. lowercase + dot-split combined (`"Dimension.Height"` → E54)
- **`exporter/rdf_exporter.py::_compute_primary_iri`** — for PropertyNodes,
  resolves the lookup key in two steps:
  1. ``node.property_type`` if explicitly set (non-default — anything
     other than the constructor sentinel "string")
  2. ``node.name`` (the yEd NodeLabel — qualia identifier in EM convention)
  This means files exported with the structured ``_s3d_property_metadata``
  side channel (which populates ``property_type``) AND legacy / converted
  graphml (where only ``name`` is populated) both work transparently.
- **`exporter/rdf_exporter.py::_serialize_type_specific`** for property —
  value resolution falls back from ``node.value`` to ``node.description``
  when the former is empty/None. yEd ARTIFACT_TYPE_ANNOTATION nodes have
  no dedicated "value" socket, so the description field commonly carries
  the value text (e.g. ``description="2013"`` for an absolute_time_start
  PropertyNode). The legacy URL-as-value convention is also honoured via
  ``node.value`` (which the importer still populates from the URL).
- The same NodeLabel fallback feeds ``em:hasQualiaType`` so SPARQL queries
  by qualia type work even on legacy graphml without the side channel.

Verified on Templu Mare graphml labels (absolute_time_start →
E52_Time-Span, Dimension.height → E54_Dimension, aesthetic_value →
crminf:I4_Proposition_Set). Custom labels like "lenght_pipe" correctly
fall back to the generic PropertyNode default (em:Qualia +
crm:E1_CRM_Entity).

### Added — RSF (Reused Special Find)

- **`RSF` (Reused Special Find)** — new stratigraphic node type for re-used
  architectural / decorative elements (spolia). Octagon, red border
  (`#9B3333`), white fill — visually a sibling of `SF` (yellow border) and
  `VSF` (gold border), distinguished by colour. Originating Development
  Project: DP-26 (spolia project, last DP before the EM 1.5 cut). Wired
  through the full pipeline: Python class `ReusedSpecialFind` in
  `nodes/stratigraphic_node.py`, JSON datamodel entry under
  `stratigraphic_nodes.StratigraphicNode.subtypes` (family `real`,
  `is_series=false`), `em_visual_rules.json` style entry, and
  `STRATIGRAPHIC_CLASS_MAP` registration. Family classification
  (`real` / non-series) flows through the existing `classification.py`
  accessors (`is_real("RSF")` returns `True`) without code change.
- **`serUSD` export dispatch** — palette template `^USD\d+$` shape
  `ellipse` (border `#D86400`) now correctly dispatches to `serUSD` on
  export, mirroring the existing import logic in
  `utils/utils.py::convert_shape2type`. Closes the export-side asymmetry
  flagged in `PALETTE_AUDIT.md` § 4 — the `serUSD` *class*,
  *datamodel JSON*, *visual rules*, and *importer rule* all pre-existed,
  but the exporter was silently routing the ellipse stencil to its
  default fallback. Round-trip identity now holds for `serUSD` graphs.

### Changed
- `convert_shape2type` (importer) extended with the `RSF` recognition rule
  (`octagon` + `#9B3333`). `serSU` continues to use the same border colour
  but the shape qualifier (ellipse vs octagon) keeps the two unambiguous.
- `_PALETTE_DISPATCH_RULES` (exporter) extended with `RSF` (`^RSF\d+$` +
  octagon) and `serUSD` (`^USD\d+$` + ellipse) rules. Order preserves the
  first-match-wins contract: the new `serUSD` rule sits next to the
  existing `USD` roundrectangle rule, the new `RSF` rule next to `SF`/`VSF`.
- `_REQUIRED_PALETTE_TYPES` now includes `RSF` and `serUSD`, so a future
  palette template that drops either stencil triggers the existing
  `S3DgraphyPaletteWarning` plus default-visual-properties backfill rather
  than silently degrading.
- `NodeRegistry._default_visual_properties_dict()` ships fallback
  `NodeVisualProperties` for `RSF` and `serUSD` so the registry never
  returns `None` for these types even when the palette resource is
  unreachable.
- `s3Dgraphy_node_datamodel.json` bumped to internal version `1.5.4`
  (description annotated with the RSF addition). The package-level
  `__datamodel_version__` (`1.5.5`, connections datamodel) is intentionally
  unchanged — it is governed by a separate file.
- `em_visual_rules.json` bumped to internal version `1.5.2` with a
  changelog entry for the RSF style.

### Changed
- **GraphML export — semantic dispatch for stratigraphic node types**. The
  stratigraphic export pipeline (`exporter/graphml/node_registry.py`) now
  selects palette template elements by `<y:NodeLabel>` pattern matching
  (e.g. `USM\d+` rectangle → `US`, `USM\d+` ellipse → `serSU`,
  `USV\d+` parallelogram → `USVs`, `USV\d+` hexagon → `USVn`,
  `USV\d+` ellipse → `serUSVn`) instead of the GraphML-internal id
  (`n1..n9`). This aligns the export side with the existing semantic
  import logic (`utils/utils.py::convert_shape2type`), decouples the
  palette visual ordering from the writer, and removes the silent
  degradation that occurred when a node label could not be matched
  after the palette was reordered in yEd.

### Fixed
- Unrecognised palette labels in export no longer fall back silently to
  `US` with a white/red rectangle. The new dispatch emits an explicit
  `S3DgraphyPaletteWarning` (subclass of `UserWarning`) indicating the
  label and the chosen fallback, asking the caller to register the
  pattern in `node_registry._PALETTE_DISPATCH_RULES`.
- The registry also warns at load time if the palette template ships
  without one of the canonical stratigraphic stencils (`US`, `serSU`,
  `USD`, `USVs`, `USVn`, `serUSVn`, `SF`, `VSF`, `TSU`); missing types
  are backfilled from the hardcoded defaults so callers never get
  `None` for a known stratigraphic type.

### Migration notes
- No public API change. `NodeRegistry`, `get_visual_properties()`,
  `get_shape_for_type()`, `get_colors_for_type()` keep their
  signatures. Round-trip identity preserved for all existing GraphML
  fixtures shipped in this repository, including the live
  `templates/em_palette_template.graphml`.
- Tools generating palette templates with non-canonical labels (e.g.
  `MyCustomUS01`) should add their pattern to
  `_PALETTE_DISPATCH_RULES` in 0.1.42 to avoid the new
  `S3DgraphyPaletteWarning` and obtain correct visual rendering.
- The new public symbol `S3DgraphyPaletteWarning` (subclass of
  `UserWarning`) can be used by downstream code (Blender add-ons,
  CI gates) to filter or escalate palette mismatches via the standard
  `warnings` module.

### Tests
- New `test_palette_dispatch.py` covers: round-trip identity per
  stratigraphic type (US, USVs, USVn, SF, VSF, **RSF**, USD,
  **serUSD**, serSU, serUSVn, TSU), live-template backward
  compatibility, order independence (palette with shuffled `<node id>`
  still resolves to the right types), `S3DgraphyPaletteWarning`
  emission on unknown `node_type`, and missing-required-type detection
  with default backfill.
- Dedicated tests for the RSF / serUSD additions: class registration
  (`STRATIGRAPHIC_CLASS_MAP`), dispatch table content, USD-vs-serUSD
  shape disambiguation, `convert_shape2type` round-trip on the new
  rules, and `em_visual_rules.json` carrying the RSF and serUSD
  styles. All 47 palette-dispatch tests + 7 classification tests pass.

### Originating analysis
- Architectural audit `PALETTE_AUDIT.md` (May 2026, EM-blender-tools
  repo): identified the export-side positional dispatch as a
  silent-failure fragility for palette reordering at the 1.5 cut.
  Variante A applied; the related `serUSVs` synthesis (cloned from
  `serUSVn` with blue border) is preserved unchanged. The audit also
  surfaced the `serUSD` export-side asymmetry — closed in this
  release.
- DP-26 (spolia project, EM dev tracker): the typological framing of
  RSF as a re-used physical element with a stratigraphic identity of
  its own (real / non-series), distinct from `SF` (in-situ
  repositionable) and `VSF` (virtual reconstruction). Last
  Development Project before the EM 1.5 cut; formalised here as a
  first-class stratigraphic subtype.

## [0.1.41] — 2026-05-09

### Added — `LocationNodeGroup`: spatial / locational membership

A new group-node type closing the structural gap between activity-based and
location-based grouping in the EM formalism. Originating discussion:
[issue #5](https://github.com/ExtendedMatrix/s3Dgraphy/issues/5) by
[@enzococca](https://github.com/enzococca) — the PyArchInit integration
exposed cases (toponyms, study sectors, functional rooms — and walls between
two rooms) where activity grouping alone was not enough. Many thanks to Enzo
for the precise framing.

- **New class `LocationNodeGroup`** in `src/s3dgraphy/nodes/group_node.py`
  (subclass of `GroupNode`). Re-exported from `s3dgraphy.nodes` and listed
  in the package `__all__`.
  - Required field `kind ∈ {toponym, study, functional}` — the *epistemic
    plane* of the location. The three coexist on the same node and may
    compose. `ValueError` if the kind is not in the allowed set.
  - Field `propagation` defaulting to `"additive"` (memberships compose;
    none overrides) — distinct from `EpochNode`, which is substitutive
    (finest-grained wins).
  - Hierarchy: a `LocationNodeGroup` can itself be `is_in_location` of
    another `LocationNodeGroup` (Pompei → Sector 4 → Casa del Fauno →
    Room 12).
- **Datamodel JSON v1.5.3** (`JSON_config/s3Dgraphy_node_datamodel.json`):
  registers `LocationNodeGroup` under `group_nodes.GroupNode.subtypes`
  with abbreviation `LNG`, label `"Location Node Group"`, and the full
  `kind` / `propagation` field schema. CIDOC-core mapping: `E53 Place`,
  classified by `E55 Type` instances via `P2_has_type`. The `propagation`
  field is explicitly marked as schema-level metadata, *not* serialised to
  the triplestore (no per-instance triple).
- **Connections datamodel JSON v1.5.5**
  (`JSON_config/s3Dgraphy_connections_datamodel.json`): new `is_in_location`
  edge with `includes_location` reverse, full `allowed_connections.source`
  list (`StratigraphicNode`, `ParadataNode`, `ParadataNodeGroup`,
  `DocumentNode`, `ExtractorNode`, `CombinerNode`, `PropertyNode`,
  `LocationNodeGroup`) and `target = LocationNodeGroup`. Context-sensitive
  CIDOC mapping: `P53_has_former_or_current_location` for
  *node → location* and `P89_falls_within` for the recursive
  *location → location* hierarchy. Optional edge attribute
  `is_primary: bool` (default `false`) declared in the new `attributes`
  block on the edge definition; one `is_primary=true` edge per source is
  the rendering hint for em-graph yEd group-folder selection.
- **Visual rules v1.5.1** (`JSON_config/em_visual_rules.json`): new
  `LocationNodeGroup` entry — dashed round-rectangle, fill `#F5F5F5`,
  label at top, with per-`kind` border colour modifiers
  (toponym `#888888`, study `#3A5A8C`, functional `#000000`). New
  `is_in_location` edge style with a `primary_modifier` override
  (`width: 2`, `color: #444444`, solid line) applied when
  `is_primary=true`.

### Triplestore mapping discipline

Every new identifier carries either a CIDOC-core mapping (preferred) or a
proposed `s3d:` extension URI with an explicit `extension_status: proposed`
marker and a written `rationale` justifying why CIDOC-core (and the
existing extensions CRMarchaeo / CRMsci / CRMinf) do not already cover the
concept:

- `LocationNodeGroup` itself maps to vanilla `E53 Place`
  (no new s3d class).
- `kind` is expressed by `P2_has_type` to one of three reserved
  `E55 Type` instances: `s3d:KindToponym`, `s3d:KindStudy`,
  `s3d:KindFunctional`. CIDOC-native composition; no new property URI.
- `is_in_location` reuses CIDOC-core `P53` / `P89`. No s3d predicate.
- `is_primary` edge attribute is the only genuinely new RDF property —
  carried as `s3d:isPrimary` with rationale "no CIDOC equivalent —
  disambiguates UI rendering of m:n membership on yEd group folders".
- `propagation` is declared schema-level only and is not serialised to
  triples.

> **Stability disclaimer.** The `s3d:` namespace identifiers introduced in
> this release (`s3d:KindToponym`, `s3d:KindStudy`, `s3d:KindFunctional`,
> `s3d:isPrimary`) are *candidate primitives* for a forthcoming CIDOC-S3D
> extension (in the spirit of CRMarchaeo / CRMsci / CRMinf). Their
> stability is **proposed**, not final. Consumers should expect potential
> URI rename when the extension is formalised, and read the
> `extension_status: "proposed"` field in the JSON datamodel as a
> machine-readable marker of this commitment level.

### Documentation

The `extendedmatrix-doc` manual gains a new `Location` concept page (the
first to follow the *concept-first* template: overview → em graph → s3d
graph → em_data → CIDOC mapping → examples) and a new general `em_data`
section that the page cross-links to. The AI / StratiMiner section in
`knowledge_tree.rst` now points to `em_data` for the workbook conventions.

### Naming conventions

Going forward, single-axis sub-discrimination on nodes uses the field name `kind` (Python instance attribute and JSON datamodel field). The existing instance attributes `RepresentationNode.type` and `SemanticShapeNode.type` are preserved for backward compatibility; **new code should prefer `kind`** to avoid collision with the structurally reserved `node_type` (class identity, registered in `Node.node_type_map`) and with `rdf:type` / `P2_has_type` in the CIDOC mapping path.

Multi-axis classification (cf. `DocumentNode.role` / `content_nature` / `geometry`) continues to use semantically named axes — `kind` is reserved for single-axis cases.

A future release may unify `RepresentationNode.type` and `SemanticShapeNode.type` under `kind` with a deprecation cycle; this 0.1.41 makes no breaking changes.

### Added — Stratigraphic classification refactor (2026-04)

- **Datamodel JSON v1.5.2** (patch, additive)
  (`JSON_config/s3Dgraphy_node_datamodel.json`): every stratigraphic
  subtype now carries two additional fields — `family`
  (`"real"` / `"virtual"` / `null`) and `is_series` (bool). Bumped
  from v1.5.1 as a patch — these are additive metadata fields that
  existing consumers ignore, no breaking changes to the formalism
  (the EM formal language stays at 1.5). Lets downstream tools
  (GraphML importer BR-handling, EM-blender-tools pickers /
  filters / material maps) consume classification metadata without
  hardcoding type lists.
- **`s3dgraphy.classification` module**: JSON-driven API re-exported
  from the package root:
  - `get_family(node_type)` / `is_real(nt)` / `is_virtual(nt)` /
    `is_series(nt)` accessors reading the datamodel JSON.
  - `get_subtype_info(nt)` / `iter_subtypes()` for metadata walks.
  - Frozenset constants computed from the JSON:
    `REAL_US_TYPES`, `VIRTUAL_US_TYPES`, `SERIES_US_TYPES`,
    `ALL_US_TYPES`.
- **Negative Stratigraphic Unit**: new
  `NegativeStratigraphicUnit` class in
  `nodes/stratigraphic_node.py` with `node_type="USN"`,
  classified as `family="real"` / non-series. Surfaced in
  `em_visual_rules.json` with a dashed-rectangle variant so it
  renders distinct from a positive US in yEd. Replaces the ad-hoc
  `US_NEG` placeholder that lived only in EM-blender-tools.
- **Extended `STRATIGRAPHIC_CLASS_MAP`** (`utils/utils.py`): added
  `UL → WorkingUnit` (was silently missing from the map, causing
  downstream factories to fall back to the generic
  `StratigraphicNode`) and `USN → NegativeStratigraphicUnit`.
- **New qualia `proxy_geometry`** in
  `JSON_config/em_qualia_types_additions.json` under
  `physical_material.dimensional` (alongside `area` / `volume`) —
  canonical property name for the 7-point bounding box that the
  Proxy Box Creator (EM-blender-tools) writes as a PropertyNode.
- **Test `test_stratigraphic_classification.py`**: locks seven
  invariants between the Python map and the JSON datamodel:
  abbreviations aligned both ways, every subtype declares a valid
  `family`, `is_series` matches the `ser` prefix convention, the
  classification accessors agree with the JSON, USN registered
  correctly, pre-computed sets consistent with per-node
  accessors, and `iter_subtypes` yields every entry. Brings the
  suite to 20/20 green.

### Fixed — GraphMLPatcher paradata rendering (2026-04)

- **Extractor / Combiner NodeLabel** positioned at Corner-NorthWest
  via `modelName="corners"` + `modelPosition="nw"` +
  `borderDistance="0.0"` + `underlinedText="true"` — matches the
  reference TempluMare graphml and the full-export
  `node_generator.py`. Previously the patcher wrote neither
  attribute, so yEd defaulted to `Internal:Center` and the
  extractor id overlapped the SVG glyph.
- **ParadataNodeGroup positioning**: the `_add_group_realizer`
  Geometry was hardcoded to `(0, 0)`. The new
  `_seed_group_realizer_positions` rewrites the realizers'
  `x`/`y` with the epoch-derived position returned by
  `_calculate_node_position`, so PD groups are anchored in the
  right swimlane row instead of floating outside the Table.
- **ParadataNodeGroup / ActivityNodeGroup containment**:
  `add_new_nodes` now runs as a two-pass routine — first inserts
  new group containers (indexing their nested `<graph>` elements
  plus those of pre-existing groups discovered through
  `original_id`), then routes every other new node into the
  matching container based on `is_in_paradata_nodegroup` /
  `is_in_activity` edges. Result: US + PD + Extractors + Combiner
  + PropertyNode + Document-instance are physically nested under
  the correct yEd group at save time, not dumped in the top-level
  graph.
- **`_calculate_node_position` for ParadataNodeGroup**: special
  case that inherits the host US's epoch via
  `has_paradata_nodegroup` (reverse lookup) so the Y coordinate
  is the US's swimlane band, not `(0, 0)`.

### Added

- **Hybrid-C auxiliary lifecycle (Phase 1 + 3)**. New module
  ``s3dgraphy.transforms.aux_tracking`` providing the bookkeeping
  primitives that let the GraphML exporters distinguish **graph-
  native** content from **auxiliary-injected** content (DosCo, emdb,
  pyArchInit, sources-list, resource-folders):
  - ``mark_as_injected(obj, injector_id)`` / ``is_injected(obj)``
    — tag enrichment children (PropertyNodes, LinkNodes, etc.)
    added by an auxiliary.
  - ``record_attribute_override(node, attr, injector_id, original_value)``
    + ``freeze_aux_value(node, attr)`` — capture the pre-aux value
    when an auxiliary mutates a host-node attribute (e.g. DosCo
    setting ``DocumentNode.url``).
  - ``apply_override_reversal_policy(graph)`` — per-attribute
    policy used by the **volatile** save: if the current value
    still matches the aux value, revert to the pre-aux original;
    if the user re-edited the attribute afterwards, keep the
    user value and drop the override record.
  - ``strip_injected_content(graph)`` — remove every node/edge
    tagged ``injected_by`` (volatile save).
  - ``clear_aux_tags(graph)`` — drop all ``injected_by`` and
    ``_aux_overrides`` records (bake save, promotion to graph-
    native).
  - Orphan reporting: ``push_orphan`` / ``iter_orphans`` /
    ``clear_orphans`` — track aux rows whose key ID did not match
    any host in the graph (UI surfacing deferred to Phase 2).
- **``GraphMLExporter.export(path, persist_auxiliary=False)``** and
  **``GraphMLPatcher.patch(path, persist_auxiliary=False)``** new
  ``persist_auxiliary`` parameter:
  - ``False`` (default, **volatile**): apply the reversal policy
    and strip injected content before emitting. The on-disk
    GraphML reflects only graph-native state; on next reload the
    auxiliaries re-inject cleanly.
  - ``True`` (**bake**): emit everything verbatim and clear the
    ``injected_by`` / ``_aux_overrides`` bookkeeping. The
    enrichment layer becomes graph-native going forward.
- **User's Blender-native edits never lost**. The volatile save
  preserves new nodes the user adds in Blender (no ``injected_by``
  tag) and keeps attribute values the user manually re-edited
  after an auxiliary applied (detected by comparing current value
  to frozen aux value).
- Locked in by 7 unit scenarios in ``test_aux_tracking.py`` and 3
  end-to-end round-trips on the Great Temple GraphML
  (``test_aux_roundtrip_graphml.py``), covering scenarios α
  (volatile revert), β (user re-edit wins), γ (Blender-native
  additions survive) and bake-then-reload idempotence.
- **Phase 1b hookup plan** for the existing auxiliary importers
  (DosCo / emdb / pyArchInit / sources-list / resource-folders)
  documented in
  ``docs/dev-projects/HYBRID_C_PHASE_1B_IMPORTER_HOOKS.md``;
  code changes deferred to the next sprint.

### Changed

- **AI extraction prompt rewritten for the unified schema** (v5.0,
  breaking change). The StratiMiner prompt at
  ``s3dgraphy/data/AI_EXTRACTION_PROMPT_v4.md`` (filename kept for
  backward-compatible imports) now describes the single-file
  ``em_data.xlsx`` output with 5 sheets, explicit
  ``AUTHOR_KIND_N ∈ {author, extractor}`` distinguishing claims
  transcribed from the document author vs claims newly derived by the
  AI, and per-claim attribution on stratigraphic relations. Ships an
  updated validation script that checks cross-sheet referential
  integrity, duplicate triples, missing COMBINER_REASONING, and
  stratigraphic cycles. Also documents a **stratigraphy-only mode**
  for legacy archaeological databases where paradata attribution is
  not yet available (curator as sole author, no extractor chain).

### Added

- **GraphMerger extended for the paradata layer** (Phase B — xlsx ↔
  graphml merge). The existing ``s3dgraphy.merge.graph_merger.GraphMerger``
  now covers every node/edge class produced by the unified xlsx
  pipeline, not just stratigraphic units. New conflict types:
  - ``qualia_added``, ``qualia_changed``,
    ``qualia_attribution_added`` — PropertyNode claims (matched per
    ``(unit_name, property_type)``).
  - ``author_added`` / ``author_changed`` and ``document_added`` /
    ``document_changed`` — catalog entries matched by short code
    (``A.01``, ``D.01``). ``AuthorAINode`` vs ``AuthorNode`` kind drift
    is flagged but not auto-applied.
  - ``epoch_added`` / ``epoch_changed`` — Epoch matched by name;
    differences in ``start_time`` / ``end_time`` / color are each
    reported as a dedicated conflict with a ``subfield`` hint in
    ``Conflict.extra``.
  - ``edge_attribution_added`` / ``edge_attribution_changed`` — diffs
    on the ``edge.attributes`` dict (``authored_by_N``,
    ``authored_kind_N``, ``document_N``) of relation edges; lets the
    merger propagate per-claim relation attribution from an incoming
    xlsx into an existing graphml.
  - ``Conflict.extra: Dict[str, Any]`` — new field on the dataclass
    (default empty) that carries per-conflict payload (property type,
    target endpoint, attribute key, subfield, …). Backward-compatible
    for existing callers.
  - ``apply_resolutions`` handles all new types: qualia changes copy
    the full PropertyNode subtree (PN + provenance chain) from the
    incoming graph, with catalog nodes (Author / Document) reused
    from the host to avoid duplication. Catalog/epoch add-and-change
    apply directly; edge attribution writes to ``edge.attributes``.
  - Locked in by 8 synthetic scenarios (``test_graph_merger.py``)
    plus a real-data smoke test on the Templu Mare graphml
    (export → modify → re-import → merge) covering author rename,
    author addition, and new qualia row.
- **Unified xlsx writer** (Phase B — complete round-trip). New module
  ``s3dgraphy.exporter.unified_xlsx_exporter`` exporting a full graph
  back to an ``em_data.xlsx`` with the 5-sheet schema. It is the
  inverse of :class:`UnifiedXLSXImporter`: walks the in-memory graph
  and emits Units / Epochs / Authors / Documents catalogs plus a
  long-table Claims sheet that reconstructs the paradata chain
  (``PropertyNode → has_data_provenance → Extractor / Combiner →
  has_author``) as ``(EXTRACTOR_i, DOCUMENT_i, AUTHOR_i,
  AUTHOR_KIND_i)`` triples. Combiner rows get 2 triples plus
  ``COMBINER_REASONING``; stratigraphic relations read their
  attribution from the edge's ``attributes`` dict. Only the
  canonical direction of each relation pair is emitted (``overlies``
  but not ``is_overlain_by``) — the inverse is recovered at
  re-import. Disambiguates duplicate unit names with a short uuid
  suffix and logs a warning so round-trip fidelity is preserved even
  on legacy graphs with data-quality issues. Legacy GraphML sources
  whose PropertyNodes all carry the sentinel ``property_type =
  "string"`` are normalized: the actual qualia type comes from
  ``PN.name`` and the value from ``PN.description`` when
  ``PN.value`` is empty. Locked in by 4 round-trip scenarios in
  ``test_unified_xlsx_roundtrip.py`` covering the resolver
  fingerprint invariance, Combiner preservation, relation
  attribution preservation, and a real-data smoke test on the Great
  Temple graphml (102 units → export → re-import → 102 units).
- **Unified xlsx pipeline** (Phase B — DP-02 / DP-49). Single-file
  replacement for the legacy ``stratigraphy.xlsx`` + ``em_paradata.xlsx``
  two-step flow:
  - New template ``s3dgraphy/templates/em_data_template.xlsx`` with
    5 typed sheets: ``Units`` (skeleton), ``Epochs`` (swimlanes),
    ``Claims`` (long-table, one row per asserted fact), ``Authors``
    (normalized catalog with a ``KIND`` column distinguishing human
    authors from AI extractors), ``Documents`` (normalized catalog).
  - New importer ``s3dgraphy.importer.unified_xlsx_importer.UnifiedXLSXImporter``
    builds a complete graph from one xlsx in a single pass: author /
    document catalogs, epochs, stratigraphic units, and all claim
    rows (scalar qualia, temporal qualia, epoch membership via
    ``belongs_to_epoch``, and stratigraphic relations via
    ``is_after`` / ``overlies`` / ``cuts`` / ``fills`` / ``abuts`` /
    ``bonded_to`` / ``equals``). Each claim row carries its own
    attribution triple(s): ``EXTRACTOR_i`` / ``DOCUMENT_i`` /
    ``AUTHOR_i`` / ``AUTHOR_KIND_i``. Relational claims store the
    attribution on the edge's ``attributes`` dict; PropertyNode
    claims use the standard paradata chain.
  - Multi-source (Combiner) rows: when both
    ``EXTRACTOR_1`` / ``EXTRACTOR_2`` and ``COMBINER_REASONING`` are
    populated, a ``CombinerNode`` is inserted between the
    ``PropertyNode`` and the two ``ExtractorNode`` instances.
  - 6 synthetic test scenarios in ``test_unified_xlsx_importer.py``
    (catalog creation, relation attribution, SL_PD chronology
    override, author vs AI-extractor attribution, combiner structure,
    A.1 compaction invariance on xlsx-sourced graphs).
- **Diagnostics attribution now follows the ``has_data_provenance``
  chain** (xlsx pipeline). Previously ``attribute_property_node``
  walked only the ``is_in_paradata_nodegroup`` sibling-extractor
  path, which works for yEd-sourced graphs but misses the xlsx
  in-memory pattern (``PN → has_data_provenance → Extractor →
  has_author``, or through a ``CombinerNode``). The walk order is now:
  direct ``has_author`` → provenance chain (extractor / combiner) →
  paradata-group siblings. Unifies attribution coverage across import
  sources.
- **Chronology diagnostics with claim attribution** (DP-02 / DP-32
  Phase A.2). New module ``s3dgraphy.diagnostics`` providing:
  - ``attribute_property_node(graph, pn)`` and
    ``attribute_temporal_claim(graph, strat_node, temporal_type)`` —
    walk the paradata chain to find who made a specific claim. Resolution
    order: direct ``has_author`` on the PropertyNode → sibling
    ``ExtractorNode`` in the containing ParadataNodeGroup →
    ``has_author`` on that extractor. Returns ``(display_text, kind,
    author_uuid)`` where ``kind`` is ``"author"`` (transcribed from the
    PDF author; the claim is in the source) or ``"extractor"`` (derived
    by an AI tool like StratiMiner; the claim is new).
  - ``detect_stratigraphic_cycles(graph)`` — Tarjan SCC over the
    ``is_after`` / ``cuts`` / ``overlies`` / ``fills`` / ``is_before``
    edges, returning every loop (and self-loop) in the stratigraphic
    order. AI extractors occasionally close these loops; the BFS in
    ``_propagate_tpq_taq`` already survives them via a visited set but
    the user must be notified.
- **Paradox warnings now carry attribution**. The ``[chronology
  paradox]`` messages emitted by ``_propagate_tpq_taq`` include a
  trailing ``[attributed to <name> (<kind>)]`` suffix when the
  offending PropertyNode can be traced to an author or an extractor.
  This lets the user decide whether to audit the original document
  author or the AI extractor that produced the bad inference.
- **Stratigraphic cycle warnings emitted automatically**.
  ``Graph.calculate_chronology()`` now runs a cycle-detection pass
  before TPQ/TAQ propagation and appends one
  ``[stratigraphic cycle]`` warning per loop, with per-node
  attribution so the user can pinpoint the right extractor. Tests:
  9 scenarios in ``test_diagnostics.py`` covering human/AI
  attribution, sibling-extractor resolution, missing attribution,
  2- and 3-node cycles, linear chain (no false positives), end-to-end
  paradox warning with attribution.

- **Reverse-propagation compaction** (DP-32 / DP-49 Phase A.1). New module
  ``s3dgraphy.transforms.compact`` exposing three functions for pre-export
  metadata formalization:
  - ``prune_redundant_propagative_edges(graph)`` — removes per-node
    ``has_author`` / ``has_license`` / ``has_embargo`` edges and
    ``has_property`` edges to temporal PropertyNodes when the
    swimlane-level resolver returns the same value anyway.
  - ``hoist_propagative_metadata(graph)`` — when every stratigraphic
    unit whose primary swimlane is Epoch E declares the same single
    target for ``has_author`` / ``has_license`` / ``has_embargo``, promotes
    the declaration to an SL_PD anchored to E (created if missing) and
    removes the per-unit edges. Chronology is pruned but never hoisted
    (PropertyNode deduplication is out of scope).
  - ``compact_propagative_metadata(graph)`` — runs hoist then prune.
  Both passes preserve the resolver output for every node (lossless
  reformulation). Conservative rules: no hoist on partial overlap, no
  hoist on divergent targets, no hoist on multi-epoch nodes
  (``survive_in_epoch``). Locked in by 8 synthetic scenarios in
  ``test_compact_metadata.py`` including idempotence of
  ``compact_propagative_metadata``.
- **Dashed-connector reclassification** (DP-51). The yEd palette has no
  dedicated connector style for ``has_author`` / ``has_license`` /
  ``has_embargo``. The importer's ``enhance_edge_type`` now inspects the
  target class of a ``has_data_provenance`` edge (the dashed connector's
  default semantic): ``AuthorNode`` / ``AuthorAINode`` → ``has_author``,
  ``LicenseNode`` → ``has_license``, ``EmbargoNode`` → ``has_embargo``.
  Covers legacy EM graphs that connect strat units directly to paradata
  image nodes with a generic dashed edge.

### Refined

- **EpochNode queries report [swimlane], never [node]**. When the resolver
  is invoked directly on an EpochNode, node-level and swimlane-level
  collapse to the same lookup (the Epoch IS the swimlane). The generic
  resolver now skips the node-level call for Epoch inputs and always
  tags the result ``"swimlane"`` (or ``"graph"`` for canvas-header
  fallbacks). Matches the Epoch Manager UI mental model where values
  shown on an epoch come from the swimlane-level Paradata Node Group.
- **SL_PD auto-edge supports top-level layout** (DP-19). The paradata
  auto-edge inference previously required the SL_PD group to be XML-
  nested inside an EpochNode's swimlane column. Now also supported: an
  SL_PD that sits at the canvas top level and draws an explicit
  ``has_first_epoch`` edge to the target Epoch, with its children
  connected via ``is_in_paradata_nodegroup``. Resolution order for the
  containing group: immediate XML parent → ``is_in_paradata_nodegroup``
  edge. Resolution order for the anchor: first non-ParadataNodeGroup XML
  ancestor → ``has_first_epoch`` outgoing from the group. The pass is
  now scheduled **after** ``connect_nodes_to_epochs`` so that a
  Y-position-derived ``has_first_epoch`` from the SL_PD is available.
- **Swimlane chronology honours SL_PD PropertyNodes**. The
  ``absolute_time_start`` / ``absolute_time_end`` rules' swimlane
  getters (``_epoch_start`` / ``_epoch_end``) now prefer a PropertyNode
  attached to the Epoch (typically auto-edged from an SL_PD) over the
  header ``epoch.start_time`` / ``end_time`` declared in the yEd
  swimlane title. A stratigraphic unit in that epoch therefore inherits
  the refined window when a PropertyNode is declared in the
  swimlane-level paradata group. The ``[chronology mismatch]`` warning
  still surfaces header/PN disagreements so the user can reconcile yEd.

### Changed

- **Dropped legacy ``absolute_start_date`` / ``absolute_end_date``
  aliases** across the codebase. The canonical (and sole) pair of
  chronology qualia is now ``absolute_time_start`` /
  ``absolute_time_end``. Consumers updated: the EM-blender-tools
  PropertyGroup fields (``em_base_props.py``, ``document_manager/data.py``,
  ``document_manager/ui.py``, ``paradata_manager/ui.py``,
  ``populate_lists.py``), the s3dgraphy core-concepts and operators-guide
  docs, and the current AI extraction prompt (v4). Existing GraphML
  sources with the old names must be migrated manually. Archived AI
  prompts v2/v3 are left as-is.

### Refined

- **EpochNode resolves as its own swimlane** (DP-32 Priority 4). Passing an
  ``EpochNode`` directly to ``resolve`` / ``get_property`` now yields the
  expected swimlane-level value instead of ``None``. The swimlane iterator
  in ``resolvers.property_resolver`` short-circuits to ``[epoch]`` when the
  input is itself an EpochNode, so chronology (``absolute_time_start`` /
  ``absolute_time_end``), ``author``, ``license`` and ``embargo`` are all
  reachable on epochs without a dedicated code path in every consumer. The
  Epoch Manager UI's ``epoch.start_time``/``end_time`` workaround is no
  longer needed. Strat-unit resolution is unchanged. Locked in by a new
  scenario in ``test_chronology_resolver.py`` (10 scenarios total).
- **Multi-author resolution**. ``AUTHOR_RULE`` at node- and swimlane-
  level now follows *every* ``has_author`` edge, not just the first one,
  and joins the display values with ``" ; "``. Duplicate display strings
  are deduplicated while preserving edge order.
- **Author display uses the description field**. The 1.5 dev9 yEd
  palette convention is ``AuthorNode.name = "A.01"`` (short code) and
  ``AuthorNode.description = "Giulia Rossi, ORCID:…"`` (human content).
  ``_format_author`` now prefers the description; falls back to
  ``data["name"] + data["surname"]``; last resort is the code in
  ``node.name``.
- **Description marker stripped at import**. The ``_s3d_node_type:<X>``
  round-trip marker is scrubbed from the description when the importer
  creates Author/AuthorAI/License/Embargo nodes, so panels never leak
  the technical marker into the UI.
- **Import-time warning for epoch chronology mismatch**. After auto-
  edging the paradata groups, the importer checks every EpochNode for a
  conflict between the swimlane-header times (``epoch.start_time`` /
  ``epoch.end_time``) and a PropertyNode declared inside an SL_PD.
  When they disagree, a ``[chronology mismatch]`` warning is pushed to
  ``graph.warnings`` so the user can reconcile the source in yEd. The
  resolver already preferred the PropertyNode; this surfaces the
  inconsistency instead of silently hiding it.

### Added

- **GraphML export of paradata image nodes** (AuthorNode, AuthorAINode,
  LicenseNode, EmbargoNode).
  - New module ``exporter/graphml/palette_resources.py`` parses
    ``templates/em_palette_template.graphml`` once at import time and
    exposes, per paradata node class, the label prefix, the refid used in
    the palette, and the verbatim ``<y:Resource>`` payload. Changing an
    icon in yEd requires **no Python change** — just re-save the palette
    template.
  - New generator ``exporter/graphml/paradata_image_generator.py``
    (``ParadataImageNodeGenerator``) emits the four ``<node>`` XML
    elements with a correct ``<y:ImageNode>`` + label prefix + refid, and
    adds an explicit ``_s3d_node_type:<NodeType>`` marker in the node
    description for bulletproof round-trip.
  - ``GraphMLPatcher`` now dispatches AuthorNode / AuthorAINode /
    LicenseNode / EmbargoNode to the new generator when patching an
    existing file. If the destination file already contains an
    ImageNode whose label prefix matches, its refid is reused; otherwise
    the matching ``<y:Resource>`` is injected from the palette template
    into the file's ``<y:Resources>`` block under a fresh refid.
  - Round-trip smoke test ``test_paradata_image_roundtrip.py``:
    generates a minimal GraphML from scratch containing one of each of
    the 4 paradata image nodes (resources embedded from the palette),
    re-imports it, and verifies the 4 classes come back intact.

### Changed

- **Unified naming to ``absolute_time_start`` / ``absolute_time_end``**
  (EM qualia standard). The rename touches:
  - ``resolvers.builtin_rules``: the two temporal PropagationRules now
    carry ids ``absolute_time_start`` / ``absolute_time_end`` (previously
    ``chronology_start`` / ``chronology_end``). Consumer code that called
    ``Graph.get_property(node, "chronology_start")`` must use the new
    id. Internal attributes ``CALCUL_START_T`` / ``CALCUL_END_T`` on
    resolved nodes are unchanged.
  - Node-level seed detection: the temporal PropertyNode is now matched
    on name/type ``absolute_time_start`` / ``absolute_time_end``
    (previously ``absolute_start_date`` / ``absolute_end_date``).
  - ``JSON_config/em_qualia_types.json``: temporal qualia entries
    renamed to match.
  - Warnings emitted by the paradox detector and the companion test
    suite updated.

### Refined

- **Auto-edge inference is now scoped to FREE paradata groups** (those
  with no incoming ``has_paradata_nodegroup`` edge AND whose name
  starts with the ``SL_`` prefix by EM convention). This prevents the
  importer from double-wiring the DP-43 node-level paradata groups
  (``USV104_PD``, ``SU001_PD``, …) which are already handled by the
  pre-existing ``Graph.connect_paradatagroup_propertynode_to_stratigraphic``
  pathway.
- **Auto-edge now also covers PropertyNode** (``has_property``) in
  addition to the four paradata image nodes (Author / AuthorAI /
  License / Embargo). A PropertyNode called ``absolute_time_start``
  placed inside a swimlane-level SL_PD is therefore automatically
  connected to the enclosing EpochNode, which means the DP-32
  chronology resolver sees it as a node-level seed without the author
  having to draw the edge explicitly in yEd.
- **Hash-based paradata icon detection removed.** Palette PNGs may be
  redrawn or re-exported between versions (and each yEd save can
  perturb the base64 payload); the stable convention is the label
  prefix (same strategy already used for ``D.`` / ``C.``). Detection
  order is now: explicit ``_s3d_node_type:`` marker → ``<y:ImageNode>``
  + known label prefix. ``em_palette_icons.json`` shrinks to just the
  ``label_prefixes`` map.

### Added

- **Auto-inference of ``has_author`` / ``has_license`` / ``has_embargo``
  edges from ParadataNodeGroup membership** (DP-19 / DP-43 groundwork).
  After parsing a GraphML file, the importer runs a post-processing pass
  that, for every ``AuthorNode`` / ``AuthorAINode`` / ``LicenseNode`` /
  ``EmbargoNode`` found, walks the XML parent chain upward and emits the
  corresponding edge from the **nearest graph-visible non-
  ParadataNodeGroup ancestor**. Concretely:
  - An Author/License/Embargo node inside a swimlane-level
    ParadataNodeGroup (SL_PD) attached to a ``EpochNode`` → edge from
    the ``EpochNode`` (swimlane-level resolver now active).
  - An Author/License/Embargo node inside a node-level
    ParadataNodeGroup (DP-43 ``US_01_PD``, ``USV104_PD``, …) nested in
    a stratigraphic unit → edge from the stratigraphic unit
    (node-level resolver now active).
  - An Author/License/Embargo node inside a canvas-level group (parent
    is the top-level graph, not a node) → no edge created; the value
    is already reachable via the DP-40 canvas-header attributes on
    ``graph.attributes["author_name"|"license"|"embargo"]``.

  The inference never overwrites existing edges (duplicate-safe) and
  adds a ``[paradata auto-edge]`` warning summarizing how many edges
  were inferred.
- **Paradata image nodes wired into the GraphML importer** (DP-51
  groundwork). The importer now detects and instantiates the four
  palette-based paradata nodes:
  - ``AuthorNode`` — label prefix ``A.`` (human author)
  - ``AuthorAINode`` — label prefix ``AI.`` (AI-assisted author, new
    subclass of ``AuthorNode``)
  - ``LicenseNode`` — label prefix ``LI.``
  - ``EmbargoNode`` — label prefix ``EB.``

  Detection is **multi-signal** with a Hard > Medium > Weak priority
  chain, matching the pattern used for ``EM_check_node_continuity``:

  1. Explicit ``_s3d_node_type:<NodeType>`` marker in the node's
     description or URL field (round-trip aid).
  2. ``<y:ImageNode>`` + ``<y:Image refid="N"/>`` where the resource's
     SHA-256[:16] (post XML-entity-decoding, whitespace stripped) matches
     an entry in ``JSON_config/em_palette_icons.json``. This is robust
     to label renames and typos.
  3. ``<y:ImageNode>`` + label prefix match (``AI.``/``A.``/``LI.``/``EB.``
     checked longest-first to avoid ``AI.`` being shadowed by ``A.``).

  The dispatcher kicks in just before the generic fallback node path so
  existing stratigraphic / property / extractor / combiner / continuity
  detection is unchanged.
- **``em_palette_icons.json``** — new configuration file indexing the
  stable SHA-256[:16] of each palette icon to the node type it
  represents. Adding a new palette icon is a JSON edit, no Python change.
- **``AuthorAINode`` subclass** of ``AuthorNode`` (``node_type =
  "author_ai"``) with ``model`` and ``prompt_reference`` fields. Because
  it inherits from ``AuthorNode``, all consumer code that uses
  ``isinstance(n, AuthorNode)`` keeps working.
- **Two new built-in propagation rules** in
  ``resolvers.builtin_rules``:
  - ``LICENSE_RULE`` — follows ``has_license`` edges at node/swimlane
    levels, falls back to ``graph.attributes["license"]`` at canvas
    level.
  - ``EMBARGO_RULE`` — follows ``has_embargo`` edges; graph-level
    fallback to ``graph.attributes["embargo"]``.
  - ``AUTHOR_RULE`` node-level and swimlane-level getters are now
    active: they follow ``has_author`` edges to
    ``AuthorNode``/``AuthorAINode`` instances and format the returned
    value as ``"Name Surname"``. Canvas-header fallback via
    ``author_name`` / ``author_surname`` is unchanged.

### Changed

- ``has_author`` connections datamodel entry now lists
  ``AuthorAINode`` as an explicit target and adds ``EpochNode`` to the
  allowed source list so the swimlane-level resolver can attach an
  author directly to an epoch.
- ``has_embargo`` connections datamodel entry: source widened from
  ``["LicenseNode"]`` to ``["Node", "GraphNode", "LicenseNode"]``. Now
  mirrors ``has_license`` so an embargo can be attached to the canvas,
  a license, or any node directly. Also aligns with the declared
  intent: "si possono usare collegati ad ogni tipo di nodo".

### Tests

- Extended ``test_chronology_resolver.py`` with two new scenarios:
  - ``run_license_embargo_rule_test``: graph-level (canvas header)
    fallback for license and embargo via ``Graph.get_property(..., "license")``
    and ``get_property(..., "embargo")``.
  - ``run_author_via_has_author_edge_test``: a node with its own
    ``has_author`` → ``AuthorNode`` overrides the graph-level canvas
    header author.
- Ad-hoc round-trip smoke test against
  ``TempluMare_EM_converted_converted 2.graphml``: the four SL_PD
  paradata nodes are parsed to the correct classes via the hash signal
  (strongest), without relying on the label prefix fallback.
- New synthetic test ``run_paradata_auto_edge_test``: builds a minimal
  GraphML with a ParadataNodeGroup (``#FFCC99`` background) nested
  inside a stratigraphic unit, containing an AuthorNode tagged with
  the explicit ``_s3d_node_type:AuthorNode`` marker. Verifies that the
  importer (a) detects the AuthorNode, (b) auto-infers the
  ``has_author`` edge from the US to the AuthorNode, and (c) the
  resolver then returns the author when ``get_property`` is called on
  the US.

### Added (earlier in this release)

- **Generic propagative property resolver** (`s3dgraphy.resolvers`, DP-32
  Layer A). New subpackage that formalizes the 3-level hierarchical
  resolution **node > swimlane > graph** used across the Extended Matrix
  metadata system.
  - `PropagationRule` dataclass describing how to look up a property at each
    level (`node_getter`, `swimlane_getter`, `graph_getter`, optional
    `swimlane_aggregate`).
  - `resolve(graph, node, rule, default=None)` and
    `resolve_with_source(...)` — walk the three levels and return the first
    non-null value (or the value plus the level it came from).
  - Registry: `register_rule`, `unregister_rule`, `get_rule`, `list_rules`.
  - Built-in rules registered on import (`resolvers.builtin_rules`):
    - `chronology_start` and `chronology_end` — reproduce the previous
      hardcoded seed logic exactly (verified by regression test).
    - `author` — graph-level fallback already active (reads Canvas Header
      `author_name` / `author_surname` from DP-40). Node-level and
      swimlane-level getters are stubs for DP-51 (AuthorNode in yEd) and
      DP-19 (Swimlane Paradata Node Group); both honor an explicit
      `attributes["author"]` override if an importer sets one.
- **`Graph.get_property(node, rule_id, default=None)`** — one-line
  convenience wrapper for consumers that want to resolve a registered
  property by id.
- **Coherence / paradox detection in chronology closure** (DP-32 Layer B,
  Hard policy). When the TPQ/TAQ propagation would overwrite a
  user-declared `absolute_start_date` / `absolute_end_date` seed with a
  stratigraphically-inconsistent value, the propagation is blocked at the
  conflicting node, the declared value is preserved, and a descriptive
  warning is appended to `graph.warnings`. BFS does not traverse through
  the conflicting node (Hard policy). Seeds that merely tighten derived
  (swimlane-fallback) values remain silent as before — only true paradoxes
  are flagged.

### Changed

- **`Graph._calculate_base_chronology`** is now a thin wrapper around
  `resolve(...)` using the built-in `chronology_start` and `chronology_end`
  rules. External behavior is unchanged (locked by the regression test in
  `test_chronology_resolver.py`).

### Tests

- New synthetic regression suite in the repo root
  (`test_chronology_resolver.py`) covering:
  1. Baseline chronology (node PropertyNode seed, swimlane fallback,
     `survive_in_epoch` extension, simple TPQ across `is_after`).
  2. TAQ reverse propagation (recent node's `absolute_end_date` tightens
     older nodes).
  3. Overlapping constraints (chain with both a start seed and a later end
     seed split the population into three coherent sub-ranges).
  4. Paradox detection (conflicting node-level seeds preserved, warning
     raised).
  5. `AUTHOR_RULE` cascade (node override > swimlane attribute > graph
     canvas header).
