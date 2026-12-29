# em.json — the Extended Matrix document format

**Version 1.2 · Editor's Draft · 30 October 2026**

| | |
|---|---|
| This version | Editor's Draft, `spec/em-json/SPEC-1.2-ED.md` (not published) |
| Latest release | 1.1, <https://w3id.org/extendedmatrix/spec/em-json/> |
| Schema | <https://w3id.org/extendedmatrix/schemas/em.v1.1.schema.json> |
| Previous schema (1.0, flat form) | <https://w3id.org/extendedmatrix/schemas/em.v1.schema.json> |
| Editor | Emanuel Demetrescu (CNR-ISPC), ORCID [0000-0002-5065-7970](https://orcid.org/0000-0002-5065-7970) |
| Source | `spec/em-json/` in the [s3Dgraphy](https://github.com/ExtendedMatrix/s3Dgraphy) repository |
| Licence | Text: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Schemas and examples: [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Status | **Editor's Draft.** 1.2 is a minor, ADDITIVE version: it describes the site, its footprint and the GIS layers (§2.5), an optional top-level `presentation` (§2.8), and controlled values with the optional top-level `vocabularies` (§2.9). No other key of the container changes, the schema of 1.1 validates its files and a reader of 1.1 reads them; writers keep writing `"1.1"` until the editor makes 1.2 a Release. The Release is the editor's decision. |

## 1. What it is for

An em.json file holds the work of an Extended Matrix study: the stratigraphic
units and their relations in time, the sources and the reasoning behind every
reconstruction (the *paradata*), the 3D models and documents they refer to, and
how the whole is drawn.

Four things are distinct, and the rest of this document depends on keeping
them apart:

- **Extended Matrix** is a formal language. It represents the concepts of a
  stratigraphic and reconstructive reading with a layout, a logic of the flow
  of time and graphic elements of its own, and it rests on precise algorithms
  that propagate information between portions of the graph, following the
  principles of virtual historical reconstruction.
- **The content of a Matrix** is formalized as a **property graph**, mapped
  deterministically onto a triplestore.
- **em.json** is the **container** of that property graph. This document
  specifies it.
- **s3Dgraphy** is the library through which the tools read and write it.

The tools read and write the same file, each with its own metaphor for the
content: EM Tools for Blender, EMStudio, Heriverse, StratiField and its field
chatbot, and the StratiGraph server, where several people work on it together
in shared rooms.

It is the point where these tools meet. That is why it is specified here, in a
document separate from any one program: whoever reads and writes em.json can
work with all of them.

The file is JSON (RFC 8259), UTF-8. The extension is `.em.json`; `.emj` is
read as the same thing.

## 2. The model

### 2.1 A container of graphs

An em.json file is always a **container**: a header and one or more **graphs**.

- A **study graph** is one Extended Matrix: the units of a site, a trench, a
  building, with their epochs and their paradata. A project with several
  saggi, or several readings of the same site, has several study graphs.
- Three **special members** are graphs too, recognised by a marker in their
  data (`data.em_collection`), never by their name:
  - the **shelf** (`ShelfGraph`): what the study shares — authors, licences,
    documents used by more than one graph;
  - the **documentation** (`DTCCorpus`): how the digital objects were made —
    acquisitions, transformations and the resources they are about;
  - the **periodizations** (`Periodizations`): the shared measures of time —
    each periodization with its horizons (a label, a start, an end, a colour).
    A unit is «inside» a horizon when their intervals overlap.

A node that belongs to several graphs keeps one identifier everywhere, so two
containers can be merged by identifier, without a server.

A relation between a unit of one graph and a unit of another is a **link**,
kept in the graph of its source and addressed as «graph → node».

**The study, its sub-studies and what each graph is (optional; 18 December
2026).** The file is the *main study* (the monument, the collection); when it
says so, its study node lives once, in the shelf. A study graph may carry a
*sub-study* (one block of the monument, one face of a collection), tied to
the main one by `includes_study` from the main study to its own, written in
that graph, which holds the main study node by reference (the same
identifier). A member graph may say what it is in its own `data`:
`em_kind` `element` (a movable thing with its history), `site` or
`landscape` — beside `em_collection`, never in the data of a node. A unit of
one file may refer to an element studied in **another** file:
`data.external_links` of its graph, each written like a link whose `target`
also names the other study (`study`: `id`, `code`, `title`, `path` relative to
this file), with an optional read-only `copy` of the element's chain for
working offline. A reader reads the reference whether the other file is
there or not; the truth stays in the file of the element.

**What was left to reconcile (optional; 28 December 2026).** A
`generic_connection` is a waiting state: a line somebody drew, whose meaning
nobody has said yet. A member graph may list in `data.left_generic` what a
person looked at and left as it is, so that it is not asked again:
`{"groups": [<node ids>], "edges": [<edge ids>]}`. It states nothing about the
nodes and the edges; a reader that does not know it asks again.

### 2.2 Nodes

A node has an **identifier**, a **type** and, optionally, a **name**, a
**description** and its **data** (the fields its type declares).

A property writes its value in both places: `description` (where EM has always
kept it, and where older readers look) and `data.value`, which mirrors it. Two
exceptions: the `geometry` property, whose `data.value` is the identifier of its
shape, and any `data.value` that is a bare identifier pointing at a node.

The types and their fields are not listed in this specification. They belong to
the **EM datamodel** — the node datamodel, the connections datamodel and the
qualia vocabulary — which evolves on its own rhythm and is mapped to CIDOC CRM
and its extensions. Among them is CRMem, the extension of the CIDOC family that
declares the concepts of argued reconstruction absent from the other models: in
this chain it is a target of the mapping, not the datamodel itself. Every file says which versions of the datamodel it follows.
This keeps the format stable while the vocabulary grows.

### 2.3 Edges

An edge has an **identifier**, a **type** (the relation, as the connections
datamodel names it), a **source** and a **target** (two nodes of the same
graph), and optionally **attributes**: facts about the edge itself. The one
every reader should know is `origin` on the edges of relative chronology —
`derived` (computed from the physical relations), `user` (written by a person),
`imported` (read from another software's file).

The physical relations carry their meaning in time, declared in the
connections datamodel: *cuts*, *fills*, *overlies* say that one unit is later
than the other; *abuts*, *is bonded to*, *equals* say that the two are
contemporary.

### 2.4 Paradata

The reasoning is part of the graph, not a note beside it. A property of a unit
(its height, its function, its date) is a node; the extractor that read it from
a source, the combiner that put several extractors together, the document it
comes from are nodes too, joined by edges. A reader that understands the
datamodel can follow any reconstruction back to its sources; a reader that does
not still has every node and edge.

The chain is always explicit: property → extractor (`has_data_provenance`) →
document (`extracted_from`). A property linked straight to a document
(`has_documentation`, from older files) is read and kept, but no tool writes it.

### 2.5 Georeferencing

A graph is placed in the world by its **geo-position** node: the coordinate
reference system (an EPSG code) and the shift that brings the local coordinates
of the 3D scene to it. How a single model was registered (control points, the
transform) is carried by nodes of the datamodel as well. External 3D models,
images and documents are **resources**, referenced by address and digest, never
embedded.

*Added in 1.2 (Editor's Draft).* **The site, its footprint, its GIS layers.**
Everything that enters a study follows the same three steps, a 3D model or a
GIS layer alike: the file becomes a **resource** (with its digest, stamped by
the digital-twin chain), the resource has its **frame**, a **node** of the
graph represents it.

- **The site** is a place: a location node of kind `toponym` and level `sito`,
  the last ring of the chain of names (nation, region, municipality, site),
  which the study of the graph took place at. A site supposed and not
  excavated is the same node with `virtual: true` (an `em:VirtualSite` in RDF).
- **Its footprint** is a property of the site whose value is a geometry in the
  GeoSPARQL WKT form, with its reference system INSIDE the value, so that the
  numbers cannot travel without their frame:

  ```json
  {"id": "fp1", "node_type": "property", "name": "footprint",
   "data": {"property_type": "footprint",
            "value": "<http://www.opengis.net/def/crs/EPSG/0/3844> POLYGON Z ((327337.82 448685.77 491.19, …))"}}
  ```

  `POLYGON` or `MULTIPOLYGON`, in 2D or with Z; at most 500 vertices in the
  value, above which the geometry is a layer. GeoJSON is not used for this:
  RFC 7946 admits WGS 84 only. Being a property, the footprint has its
  paradata like every other value: the extractor that computed it and what it
  was computed from (the proxies of the units it encloses, a plan, a layer).
- **A GIS layer** is a resource of type `gis_layer`, referenced and never
  embedded: `gis_format` (`shapefile`, `geopackage`, `geotiff`, `geojson`,
  `wms`, `wfs`, `ogc_api_features`), the `crs` the layer itself declares, its
  `bbox` in that CRS, the attribute that names a feature (`feature_key`) and,
  for a layer of points in 2D whose heights are an attribute, `z_field`. A
  shapefile is a set of files (`packaging: file_set`): the `.shp` and its
  companions, each with its digest. The site refers to its layers with
  `has_linked_resource`.
- **The frame of a layer** is the frame of a file (`data.frame`: a CRS and the
  shift its coordinates are net of). A layer in the CRS of the graph, or in a
  code of the same grid (EPSG:31700, deprecated, and EPSG:3844 are the same
  Stereo 70 grid), overlays the scene directly; a layer in another grid needs a
  reprojection, which a reader does not assume.

- **The four base formats are read without GDAL** (6 November 2026): a
  shapefile (the `.prj`/`.qpj`), a GeoPackage (`gpkg_spatial_ref_sys` of the
  layer named by `layer`), a GeoJSON (the 2008 `crs` member when it carries
  one — a file outside RFC 7946, said so — else WGS 84 as the RFC says) and a
  GeoTIFF, a Cloud Optimized one too (the GeoKeys). The CRS is the one the file
  declares; `bbox` is in it and `bbox_wgs84` in degrees. A GeoTIFF layer adds
  `raster`: its size, `kind` (`dem`, one band of heights, or `image`), the pixel
  size, `nodata`, whether it is a COG.
- **The ground of the landscape** is a node of its own, a *landscape surface*
  (`landscape_surface`): a DEM layer drawn as a mesh and, draped on it, an image
  layer — both reached with `has_linked_resource` — and the site it is the
  ground of with `is_in_location`. A geometry of the place, not the place
  itself and not the representation of a unit. Its layers keep their own CRS:
  a reader reprojects them into the scene, never rewrites them.
- **Contour lines** of a DEM are a derived layer: a GeoJSON in the DEM's CRS,
  a `gis_layer` resource made by one digital-twin step of kind `vectorization`
  (`dtc_had_input` the DEM, `dtc_had_output` the contours,
  `dtc_derived_from`), its interval in the step's `parameters`.

- **The units of the landscape** (6 November 2026): a *topographic unit*
  (`UT`, what a survey observed on the ground), its negative (`UT0`, shown
  «−UT»: an area surveyed where nothing was found) and a *district*
  (`district`, a declared portion of territory, `district_kind` `urban` or
  `rural`). They have time, lanes and paradata like a unit and no physical
  relation. A site, a unit or a district belongs to a district with
  `is_in_district`; the sequence between sites and units of the landscape is
  `is_after` / `has_same_time`, the same thing across epochs `changed_from`.
  The life of a site is not written: it is computed from the studies that took
  place there. A study whose subject is a movable thing with a history across
  contexts declares `header.kind` `element`.

All of this is content of nodes and edges described by the datamodel (nodes
1.6.41, connections 1.6.53, qualia 1.6.10): a reader that does not know these
types or keys keeps them (§3.1).

### 2.6 Layout

How a graph is drawn — the position of each node, the rows of the epochs, the
folded groups, the bends of the lines — is optional and can always be computed
again. Each graph keeps its own layout. The file also carries a copy of the
active graph's layout at the top level, for readers that know only one.

**Layout groups (optional; 29 December 2026).** `layout.groups` keeps some
nodes together on the screen, by hand:

```json
{"groups": [{"id": "lg1", "name": "Blocks", "members": ["sf1", "sf2"]},
            {"id": "lg2", "name": "Broken blocks", "members": ["sf3"], "parent": "lg1"}]}
```

`parent` is the id of another layout group; a `description` may be there. The
box of a group, whether it is folded and the places inside it are in
`positions`, `folded_groups` and `group_spaces`, under its id. A node is in one
layout group at most, and may be in an activity too; a group may be empty. A
layout group is not a node of the graph and **states nothing**: no computation
uses it, and a reader that ignores it loses no knowledge. A reader that computes
the layout again keeps `groups`, that cannot be computed.

### 2.7 Header and version of the work

The header says what the file is (`format`, `version`, `schema_version`), who
wrote it (`generator`, `last_editor`), which datamodel and ontology versions it
follows, and may carry the study's `title`, `description`, `visibility` and,
for a landscape, the `composition` (the studies it cites). A separate top-level
`version` counts the revisions of the *work* (not of the format).

**The kind of the study (optional).** `header.kind` says what the study is
about: `site` (the default, when absent), `landscape`, `element` (§2.5),
`collection` (many pieces, one graph each, each graph declaring `em_kind`
`element`, §2.1) or `hdt`. A file of kind `hdt` is **an HDT on its own**: it holds only the HDT-O
view of one or more heritage entities (HC1) — their digital twins, the
valuations and declarations about them, the studies and proposition sets
that concern them, their identifications with works — and no stratigraphy.
The research stays in the studies; the file refers to their works by id.

**Profiles (optional).** A file whose content uses the types or the
vocabularies of a community profile declares it in `header.profiles`, a list
of `{"iri": …, "version": …}` — the identity of each profile and the version
the file was written with — and, optionally, its `prefix`, the one its types
begin with:

```json
"profiles": [{"iri": "https://example.org/em-profiles/example-toolmarks", "version": "0.1.0",
              "prefix": "toolmarks"}]
```

A writer that knows the profile writes the `prefix`; a reader without the
profile uses it to say who wrote the types it does not know. Without it, the
reader compares the prefix of a type with the last segment of the IRI.

The key is additive: a reader that does not know it ignores it (§3.1), a
reader that knows it may say which profiles it lacks, and a missing profile
is never a reason to refuse a file. A profile has its own version, independent
of `header.version` and of the datamodel versions (§5). What a profile
contains, and how a node or an edge of a profile type carries what a reader
without the profile needs to draw it as the core type it specialises, is in
the [EM Profiles specification](https://github.com/ExtendedMatrix/vocabularies/blob/main/profiles/SPEC.md).

**Set aside (optional).** What cannot stand in a graph and is not to be lost
goes in the top-level `set_aside`, by graph:

```json
"set_aside": {"g1": {"edges": [{"id": "e7", "edge_type": "cuts",
                                "source": "us12", "target": "us99"}]}}
```

Each entry has up to three lists, `nodes`, `edges`, `links`, and each item is
what the file said, unchanged: an edge with an end that is not in its graph, or
without a type; a node without an identifier or a type; a link whose source is
not in its graph; a second, different node or edge under an identifier already
taken. An item set aside is **in no graph**: it takes no part in any
computation, drawing or export, nor in the digest of the work. It goes back in a
graph only by an explicit decision of a person, never because what was missing
is there again.

**Notes already taken (optional).** The top-level `imported_notes` lists the
identifiers of the working notes that were read from another file (today a
GraphML), those deleted from the study since included:

```json
"imported_notes": ["553c3ec3-d3a3-45e0-a8fb-50cbf5a49ce4"]
```

A tool that reads the notes of that file again does not bring back by itself a
note of the list that is no longer in the study: a person took it away. The list
is of the file, not of a graph; each identifier once, in a stable order. It is
not content: the digest of the work does not include it. A note says itself
which file it comes from, in `data.imported_from` (`file`, a name and never a
path; `digest`; `yed_id`), written only by importers.

### 2.8 Presentation (optional)

Ways of *looking* at the graphs, kept apart from them: an optional top-level
`presentation`. It holds no knowledge — it touches no node and no edge, the
digest of the version of the work (§2.7) does not include it, and a reader that
does not know it ignores it (§3.1). Removing it changes nothing in the study.

Today it holds the **colour schemes** of the visual manager (colouring the
proxies by the value of a property): several schemes, each with a name, and for
each graph the one in use.

```json
"presentation": {
  "colour_schemes": {
    "material": {
      "metadata": {"property_name": "material", "created": "…", "description": "…",
                   "value_codes": {"white rock": "http://vocab.getty.edu/aat/…"}},
      "color_mapping": {"white rock": [0.0, 0.376, 0.0, 1.0],
                        "empty property material node": [1.0, 0.0, 1.0, 1.0],
                        "no property material node": [0.5, 0.5, 0.5, 1.0]}
    }
  },
  "active_colour_scheme": {"<graph id>": "material"}
}
```

- A scheme **is** a `.emc` document, the file EM Tools and EMStudio save beside
  the em.json: `metadata.property_name`, and `color_mapping` from each value to
  its colour as scene-linear floats (`[r, g, b]` or `[r, g, b, a]`). The two
  keys `empty property <p> node` and `no property <p> node` colour the units
  whose property has no value and the units without the property. A scheme can
  be taken out into a `.emc` and brought back without any conversion.
- `metadata.value_codes` (optional) maps the text a colour is written under to
  the **code of the term** (its URI) when the value comes from a vocabulary. A
  unit whose value carries a code takes the colour of the entry with the same
  code; otherwise the colour of the entry with the same text. So a scheme holds
  in every language.
- `active_colour_scheme` names, per graph id, a scheme of the same file. A name
  that is not there is not used, and said, and stays in the file (§4, rule 8).
- Writers write it only when it holds a scheme, with its keys in a stable order
  (§4.6).

### 2.9 Controlled values and the vocabularies they use (optional)

A value taken from a controlled vocabulary is kept **twice**, always: the
**code** of the term (its URI — the identity, the same in every language) and
the **label** written when it was entered, with its **language**, the
**vocabulary** it came from and its **version**. On a property node they live
in `data.concept`, the node element the node datamodel declares for a term on
a PropertyNode (1.6.48), widened from `{concept, label}`:

```json
{"id": "…", "node_type": "property", "name": "material",
 "description": "calcare",
 "data": {"value": "calcare",
          "concept": {"concept": "http://dati.beniculturali.it/vocabularies/materia_e_tecnica-ra/def/…",
                      "label": "calcare", "lang": "it",
                      "vocabulary": "iccd-ra-materia", "version": "2018-09"}}}
```

- `value` (and `description`) stay the **word**: a reader that does not know
  `concept` reads what it always read. A reader that has the vocabulary shows
  the label in its own language; without it, the label saved; and it says that
  the vocabulary is missing.
- A field takes its values from a vocabulary when its quale
  (`em_qualia_types.json`) is a `controlled_vocabulary` with an external
  `vocabulary_source`. A value there that is only text is valid; readers may
  call it *not controlled*.
- A reader never makes a code out of a text: a code is written when a person
  chooses it.

The file **declares** the vocabularies its values use, as a document declares
its fonts, in an optional top-level `vocabularies`:

```json
"vocabularies": {
  "used": {
    "iccd-ra-materia": {"version": "2018-09", "snapshot_date": "2018-09-01",
                        "license": "CC BY-SA 3.0 IT", "tier": "B",
                        "attribution": "ICCD — …", "versions_used": ["2018-09"],
                        "concepts_used": 3,
                        "terms": {"<uri>": {"pref": {"it": "calcare"}, "broader": ["<uri>"]}}}
  },
  "embed": true
}
```

- `used` is recomputed from the nodes at every write; nothing is written when
  no value has a code, except what an extension declared (§4, rule 8). Like `presentation` (§2.8) it is outside the digest of
  the work: the codes themselves are on the nodes, and those the digest sees.
- `terms` — a copy of the terms the file uses, with all their languages — is
  written only when `embed` is true (off by default) and only for a
  vocabulary whose licence lets its terms travel (tiers `A`: open, `B`:
  share-alike); a vocabulary of tier `C` is declared and never copied
  (`embedded: false`).
- The vocabularies themselves are installed on the machine, not in the file:
  packages `em-vocabulary-package/1` (the unmodified source and a manifest),
  whose index each machine compiles (`s3dgraphy.authorities.packages`).

## 3. Reading

A conforming reader:

1. **Opens without asking for an extension, and keeps what it does not know.**
   A file is opened, looked at, edited and saved without the extensions that
   wrote it. A node of an unknown type is a generic node with its type and its
   data; an edge of an unknown type, or touching a node of an unknown type, is
   kept as it is; an unknown key, at any level, is kept (§4, rule 8); a special
   member with an unknown marker is read as an ordinary graph. The reader says
   it **once** for the file: what it does not know, which extension wrote it
   when `header.profiles` says so, and that it is kept. It never calls
   «skipped» what it keeps.
2. **Refuses only an unknown major version.** `header.version` is read as
   `major.minor`; a reader refuses a major it does not know and reads every minor
   of its own. `schema_version` is never a reason to refuse a file.
3. **Reads the flat form of 1.0.** A file with a single `graph` instead of
   `graphs` is a container of one graph.
4. **Treats `null` as absent**, and an empty text as no text.
5. **Recognises a special member by its marker**, never by its member id.
6. **Uses the member's own layout** when there is one; otherwise the top-level
   layout goes to the graph whose nodes it positions, else to the active graph.
7. **Reports a broken reference** (a link to a missing graph, an
   `active_graph_id` that is not a member) and goes on reading. What cannot
   stand in a graph it sets aside (§2.7) and says so; it does not put back by
   itself what a file already keeps set aside.
8. **Keeps the type of a relation it does not admit.** An edge of a known type
   that the datamodel of the reader does not admit between its two nodes is
   kept as `generic_connection`, with the type in the attribute
   `requested_edge_type`; a reader whose datamodel admits it gives the type back.

## 4. Writing

A conforming writer:

1. Writes the **container** form, even for one graph.
2. Writes `header.format` (`"em.json"`), `header.version` (`"1.1"` for this
   specification), `header.schema_version`, `header.generator` and
   `header.datamodel_versions`.
3. Writes only edges whose source and target are nodes of the same graph;
   relations across graphs are links; an edge that lost an end is written in
   `set_aside` (§2.7), never in the graph.
4. Omits empty values rather than writing `null`.
5. Keeps, when it rewrites a file, the header keys it does not own (a title,
   a visibility set by another tool), the nodes' data and the edges'
   attributes, known or not.
6. Writes keys in a stable order, so that the same content gives the same bytes.
7. Never writes keys beginning with `x-` of its own (see §6).
8. **Loses nothing it did not understand.** When it rewrites a file it writes
   back, as they were: nodes and edges of unknown types; unknown keys of the
   document, of a graph, of a node, of an edge, of a link; a member it could not
   read; what is set aside and the notes already taken (§2.7); the vocabularies (§2.9) no value it can read uses; the entries of
   `header.profiles`, with any key of theirs; the versions an extension
   declares for itself in `header.datamodel_versions` and `ontology_versions`.
   Its own `generator` replaces the one of the file.

(1.1 let a writer drop the unknown keys outside the header and the nodes' data;
since 28 December 2026 this draft does not.)

## 5. Versions

Two numbers, two questions.

- **`header.version` — the form.** Semantic versioning: a new **major** means
  that a reader of the previous major cannot read the file, and is avoided; a new
  **minor** adds to the form without breaking any reader. `1.0` is the flat form
  and the container as written before this specification (August–October 2026);
  `1.1` is the container as specified here. Readers of 1.0 already read 1.1.
- **`header.schema_version` — the content.** An integer that grows when the
  content within the form changes in a way a migration may key off (absent = 0).
  History: 1 — edges may carry `attributes`; 2 — the canonical-document flags are
  spelled `is_canonical` / `em_canonical_document`.

The datamodel versions (`header.datamodel_versions`) are a third, independent
axis: they say which vocabulary the content uses.

## 6. Extensions

Anyone may add keys for their own needs. They must begin with **`x-`**
(`x-myproject-notes`), so that they never collide with a future key of this
specification. Readers ignore them and keep them (§3.1). The official tools
(s3Dgraphy, EMStudio, EM Tools, Heriverse, the StratiGraph server) never write
any of their own.

**What an extension brings.** Vocabularies, types of property, readers of other
formats, gestures and computations. It writes the **result** with the nodes and
the edges of the EM datamodel, so that whoever opens the file reads it without
the extension. A node or edge type of an extension's own
(`<prefix>:<name>`) is **allowed** by the format — it is kept, like anything
unknown — and **discouraged**: without the extension it has no glyph, takes no
part in the chronology and does not leave the em.json for GraphML, XLSX or RDF
as itself. An extension that uses its types or vocabularies declares itself in
`header.profiles` (§2.7).

## 7. Conformance

- A **document** conforms when it validates against the schema of its version
  (`em.v1.1.schema.json` for the container; `em.v1.schema.json` for the flat 1.0
  form) and its edges join nodes of their own graph.
- A **reader** conforms when it reads every file of the conformance suite
  (`conformance/` beside this document) and obtains the expected result. It may
  add, for each graph, the default geo-position node its datamodel creates, and
  nothing else.
- A **writer** conforms when what it writes validates, and when reading and
  writing back each file of the suite loses nothing the specification describes.

The suite holds: a minimal file with one graph; a multigraph with shelf and
links; a georeferenced graph; a project with periodizations and horizons; a
legacy 1.0 flat file; a file with keys nobody knows.

## 8. Identifiers

The specification and its schemas are identified by persistent IRIs under
`https://w3id.org/extendedmatrix/`, which resolve to the Extended Matrix site.
In files and in prose the short prefix **`em:`** stands for the namespace of the
EM terms, `https://w3id.org/em/ontology#`: `em:hasSubEpoch` is
`https://w3id.org/em/ontology#hasSubEpoch`. The EM datamodel — nodes,
connections, qualia — is the formal language of Extended Matrix. Its terms map
to CIDOC CRM and its extensions, among them CRMem, the extension that declares
the concepts of argued reconstruction absent from the CIDOC family. Short in the files, long and
canonical in the world.

## 9. Examples

The smallest document — one graph, two units, one relation:

```json
{
  "header": {
    "format": "em.json",
    "version": "1.1",
    "schema_version": 2,
    "generator": {"tool": "s3dgraphy", "version": "1.6.0"},
    "datamodel_versions": {"nodes": "1.6.37", "connections": "1.6.48"}
  },
  "graphs": {
    "GT16": {
      "graph_id": "GT16",
      "nodes": [
        {"id": "us1", "node_type": "US", "name": "US1", "description": "Floor"},
        {"id": "us2", "node_type": "US", "name": "US2", "description": "Wall"}
      ],
      "edges": [
        {"id": "e1", "edge_type": "abuts", "source": "us1", "target": "us2"}
      ]
    }
  },
  "active_graph_id": "GT16"
}
```

The same relation with the contemporaneity it implies, derived by a tool:

```json
{"id": "us1_has_same_time_us2", "edge_type": "has_same_time",
 "source": "us1", "target": "us2",
 "attributes": {"origin": "derived", "derived_from": ["e1"]}}
```

A special member — the periodizations, with one horizon:

```json
"periodizations": {
  "graph_id": "periodizations",
  "data": {"em_collection": "Periodizations", "active_periodization": "per1"},
  "nodes": [
    {"id": "per1", "node_type": "periodization", "name": "Centuries"},
    {"id": "h1", "node_type": "horizon", "name": "2nd century AD",
     "data": {"start_time": 100, "end_time": 200, "color": "#c0504d", "order": 1}}
  ],
  "edges": [
    {"id": "h1_in_per1", "edge_type": "is_in_periodization", "source": "h1", "target": "per1"}
  ]
}
```

Complete files are in `conformance/`.

## 10. How to propose a change

Open an issue on the s3Dgraphy repository with the label `em-json`, or write to
the editor. Say what you need to carry and show a file. The editor decides;
an accepted change enters the Editor's Draft, is listed below, and is
published with the next release. A change that a reader of the current major
could not read is not accepted without a new major, and a new major is the
last resort.

## 11. Changes

- **1.2 — Editor's Draft, 30 October 2026.** Additive. Added on 28 December
  2026 (decided by E.D., MICRO-EXT1): a file always opens without the extensions
  that wrote it and nothing of it is lost (§3.1; §4, rule 8, which takes the
  place of «a writer MAY drop»); what an extension brings (§6). On the same day
  (MICRO-EXT2): the optional top-level `set_aside`, for what cannot stand in a
  graph (§2.7; §3, rule 7; §4, rules 3 and 8); a relation that is not admitted
  keeps its type (§3, rule 8); the optional `prefix` of an entry of
  `header.profiles` (§2.7). Decided at 17:04 (MICRO-COL12): the optional top-level
  `imported_notes` and `data.imported_from` of a note (§2.7). Still on the 28th
  (MICRO-GEN1): the optional `data.left_generic` of a member graph (§2.1). Added on
  29 December 2026 (decided by E.D., MICRO-LAY1): the optional `groups` of a
  layout (§2.6). Added on 18 December
  2026 (decided by E.D. on 13 December, MICRO-PT56): §2.1, the main study in
  the shelf and the sub-studies of the graphs (`includes_study`, connections
  1.6.74), a member graph's `data.em_kind`, `data.external_links` towards an
  element of another file; §2.7, `header.kind` `collection`. No key of the
  container changes. Added on 18 November
  2026 (decided by E.D.): §2.9, controlled values kept twice (`data.concept`:
  code, label, language, vocabulary, version) and the optional top-level
  `vocabularies` that declares them, with the copy of the terms used for
  tiers A and B when `embed` (MICRO-U); §2.8, the optional top-level `presentation` — named
  colour schemes (each a `.emc` document, with the codes of the terms in
  `metadata.value_codes`) and the scheme each graph uses; outside the digest of
  the work. §2.5 describes the site
  (a location of level `sito`, `virtual` for a supposed site), its footprint (a
  property whose value is a GeoSPARQL WKT with the CRS inside, `POLYGON` /
  `MULTIPOLYGON`, 2D or Z, at most 500 vertices inline) and the GIS layer as a
  resource (`gis_layer`, `gis_format`, `crs`, `bbox`, `feature_key`,
  `z_field`, a shapefile as a `file_set`), with the frame of a file and the
  rule «same grid, different code». Added on 6 November 2026: the four base
  formats read with their CRS and `bbox_wgs84`, `raster` for a GeoTIFF, the
  landscape surface node, contour lines as a derived layer (nodes 1.6.40,
  connections 1.6.52); the units of the landscape (`UT`, `UT0`, `district`),
  `is_in_district` and `header.kind` `element` (nodes 1.6.41, connections
  1.6.53). No key of the container changes; the 1.1
  schema validates the files. Added on 12 December 2026 (decided by E.D.):
  §2.7, `header.kind` `hdt`, an HDT on its own (the schema's description of
  `kind` names it; no key changes). Added on 28 October 2026 (decided by E.D.): §2.2,
  a property's value is written in `description` and mirrored in `data.value`;
  §2.4, a property is documented through its extractor, never straight to a
  document (connections datamodel 1.6.51, `read_only_sources`).
- **1.1 — 25 October 2026 (Release; Editor's Draft from 24 October).** First written specification. The
  container (in use since 13 August 2026) becomes the form of the file; the flat
  form of 1.0 stays readable. Optional blocks described: per-graph layout,
  shelf, DTC corpus, periodizations and horizons, links between graphs, the
  version of the work, landscape composition. Rule «readers ignore unknown keys»
  and the `x-` prefix for extensions. Policy of the two version numbers.
  Added on 25 October 2026, optional and additive: `header.profiles`, the
  community profiles a file uses (§2.7). At release: §1 distinguishes the
  language, the property graph, the container and the library; §2.2 and §8 place
  CRMem among the targets of the mapping.
- **1.0 — 11 July 2026.** Schema of the flat form (`header` + `graph` +
  `layout`), frozen with EMStudio's first save format.

## 12. How to cite

This is a draft: cite the release, version 1.1 —
Demetrescu, E. (ed.) (2026). *em.json — the Extended Matrix document format*,
version 1.1. CNR-ISPC. https://doi.org/10.5281/zenodo.23642465
