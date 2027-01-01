# Nothing in `node.data`

What says something of the world is a node of the graph or a relation: an author, a
date, a licence, a device, a place, a note, the term of a vocabulary. `node.data`
keeps the fields the datamodel declares and the technical keys (`technical_keys`:
identity, bookkeeping, facts of a file, drawing, how a tool computed). It is the rule
of E.D. (27 November and 29 December 2026, MICRO-PYA8).

`s3dgraphy.data_to_nodes` holds the rule in one place.

## Where each thing goes

| node | key an older file has | where it is now |
|---|---|---|
| any that admits `has_author` | `author` | `has_author` → AuthorNode |
| any that admits `has_author` | `authorship.<box>` | `has_author` of the nodes: see «Who wrote a box» |
| AuthorNode | `role` | `role`, an attribute of `has_author` |
| DTC acquisition | `agent`, `operator` | `has_author` |
| DTC acquisition | `camera`, `device`, `sensor` | `dtc_happened_on_device` → DTCDeviceNode |
| DTC acquisition | `date_first`, `taken_from`; `date_last`, `taken_to` | `act_start`; `act_end` (declared) |
| DTC acquisition | `license` | `has_license` |
| DTC acquisition | `rights_holder` | `crm:P105_right_held_by`, from what the acquisition gave |
| DTC acquisition | `method`; `tool` | `technique`; `software` (declared) |
| DTC process | `tool`, a program | `software` (declared): `[{name, version, variant}]` |
| DTC process | `tool`, the name of an act (`create_su`) | `act_name` (technical); the program its `source` names goes to `software` |
| DTC process | `software`, the name of an act (D7 of 29 and 30 December 2026) | `act_name`; `software` keeps the program its `source` names, else a working note |
| DTC process | `operator`; `performed_at`; `notes` | `has_author`; `date`; the description |
| DocumentNode | `date`, `year`, `absolute_time_start` | `has_property` → `absolute_time_start` |
| EmbargoNode | `until_date` | `embargo_end` (declared) |
| ExtractorNode | `note`; `area_m2` | CommentNode `is_about`; property `area` read by it |
| functional unit, UT | `declared_horizon` | `is_in_horizon` → HorizonNode, a link of the container |
| functional unit, UT | `where`, `revision`, `declared_evidence`, `alternative_reading` | `has_property`, a field of the record |
| UT | `note` | CommentNode `is_about` |
| GraphNode | `site_position` | `has_property` → `absolute_position` |
| HeritageEntityNode | `entity_kind` | `crm:P2_has_type` → E55_Type |
| NarrativeNode | `license` | `has_license` |
| PropertyNode | `date`; `natural`; `qualifier` | `act_start` of its extractor; property `origin_type`; `qualifier`, an attribute of `has_data_provenance` |
| StudyNode | `authors`; `date` | `has_author`; `has_property` → `absolute_time_start` |

A `tool` is the name of an act when all three hold: it is a bare name, with no
version; it is lower case words tied by `_`; the step confirms it, because it has
that same name or because its `source` names another program. In any other case it
is a program (`data_to_nodes.is_act_name`). In `software`, which is the place of a
program, the step has to have that same name and no `act_name` yet
(`data_to_nodes.act_in_software`).

## What stays in `node.data`

These keys of a recording tool are declared, and nothing moves them.

| node | key | what it is |
|---|---|---|
| any | `scheda` | the sheet, and on a property the box that wrote it |
| unit | `scheda_links.<box>` | the ids of the nodes a box points at. The relation is the edge: the key says only which box |
| unit | `written_in.<field>` | the posture a field was written from (`trench`, `desk`), as the device declares it |
| DTC process | `act_name` | the name of the act, as the tool calls it |
| DTC acquisition | `serie`, `subjects` | the id of a series of shots, and the units it was shot for: memoranda of the tool |

The DTC is apart from the Matrix: no edge goes from an acquisition to a unit. A unit
reaches the photographs from its own side, through the model made of them.

Two things have a place that is not a key. The control points of a series are a
`GCPSetNode` ([control points](control-points.md)), not a list `gcps` of the
acquisition. The inventory number of a find is its property `inventory_number`.

## Who wrote a box

The author belongs to the **nodes**, never to the boxes of a sheet: a box depends on
how the sheet is laid out, and the same unit read with two sheets has the same authors.
`has_author` says two different things, kept apart by the `role` on the edge:

| | role | how it behaves |
|---|---|---|
| **author**: whose the node is (an interpretation taken from a book is of the author of the book) | `author`, `responsible`, or none | takes the place of the inherited author |
| **reviser**: who changed the content of a node of another | `revisore` | adds up; never takes the place of the author; is not inherited |
| **support**: a model that helped (an `AuthorAINode`) | none: the type of the node says it | never an author nor a reviser; is not inherited. An interface shows it as «supported by» |

A model is a support because responsibility is human (E.D., 30 December 2026). The
author of a text a model wrote is the person who holds for the node, explicit or
inherited. While the node is `ai_assisted` without `validated_by`, the text waits to be
checked. **Who checks it becomes `validated_by` and a coauthor** of the node checked
(MICRO-SF253e, E.D. 1 January 2027, 08:35: a model answers for nothing, a person does).
The model always has a person beside it: who used the tool is the author of what it
wrote, see below.

A person has one role on a node. Who is already its author, explicit or inherited, and
changes it stays the author, and is not a reviser too.

A node without an author of its own inherits: a property from its unit, a unit from its
epoch, else from the general author of the graph. `authors_of(graph, node)` is the one
place where this rule is written, and it answers with the three things apart:

```python
from s3dgraphy.data_to_nodes import add_reviser, authors_of, set_author, sign_new

said = authors_of(graph, "P4")
said["authors"]      # whose it is: said["explicit"], else said["inherited"]
said["origin"]       # the node the inherited author is written on
said["revisers"]     # who changed it
said["supported_by"] # the models that helped
```

Who writes calls one of four:

- `sign_new(graph, node, who)`, who **creates** a node. An edge is written only when
  `who` is not who the node inherits already; to a model always, as a support. Call it
  once the node is linked, because a property inherits only from the unit it hangs from.
- `add_reviser(graph, node, who, field=…)`, who **changes** the node of another. Only the
  content counts: value, description, name (`CONTENT_FIELDS`). Position, colour and
  layout add nobody. Nor does who is already an author of the node.
- `sign_check(graph, node, who)`, who **checks** the text of a model: a coauthor of
  the node checked, see below. `api.validate_ai` and `api.verify` call it.
- `set_author(graph, node, who)`, what a source or a person **declares**. It is written as
  declared; `replace=True`, which takes an author away, is for the explicit gesture of a
  person.

**A model always has beside it a person who answers for it** (MICRO-SF253d, E.D.
1 Jan 2027), and that person is the author: who used the tool (who launched the sheet
or the session), from the moment the model writes. `api.mark_ai_assisted(…, used_by=)`
signs them on a node the model wrote whole, with the rule of `sign_new`; the conversion
of `authorship.<box>` does the same with the `created_by` of the node. On some fields of
a node that is there already, the author of the node stays who it is. A node a model
wrote that has no human author, neither its own nor inherited, is a warning of
`api.validate` (`[model without a person]`): nobody is invented.

**Who checks becomes a coauthor** (MICRO-SF253e, E.D. 1 Jan 2027, 08:35; corrects
MICRO-SF253d): `validated_by` and `validated_at` (`api.validate_ai`, `api.verify`, the
conversion of `authorship.<box>`), and `has_author` with the role `author`, unless they
are an author of the node already, explicit or inherited. Who holds for the node stays
beside them: an explicit edge takes the place of the inherited author, so the inherited
persons are written too. Who launched the model and who checked it are coauthors; the
model stays a support.

Only for the node checked: a node the model wrote whole, or a property (its text is the
node). When the model wrote only some fields of another node, such as the description
kept on the unit itself, no edge is written: there it would make the person the author of
the whole unit and of the properties that inherit from it. `validated_by` says who
checked. Who changes the text without checking it is a reviser, or stays an author if they
are one already.

One person has one author node, known by the ORCID iD. RDF and GraphML have no place
for the role and would make an author of a reviser, so they leave the revisers out; the
em.json keeps them. RDF leaves out the edge to a model for the same reason
(`em:aiAssistedBy` says the model of an `ai_assisted` node). GraphML keeps it, because
there the model is drawn as a model and is read back as a support.

**A relation** has no author node of its own. Who wrote it, or confirmed it when a model
proposed it, is in the stamp of the edge (`attributes.created_by`), which a room and the
em.json keep.

### The key `authorship.<box>`

StratiField kept in the unit, for each box, whether a person or a model wrote it:
`{by, model, composed_by, validated_by, validated_at}`. The conversion reads the people
from the nodes and not from the boxes: who created each node (`created_by`), when it is
not who the node inherits, and who last wrote its content (`field_clocks`), a reviser.
So a mark `human` adds nothing, and goes. A mark of a **model**:

- its `AuthorAINode` is a support of the node, whether it created it or changed it;
- `ai_assisted` says what the model wrote (for a unit, with `fields`), so the public
  exports leave it out until a person checks it. Who checked it is
  `validated_by`, and an author of the node;
- a node has one check. With a text checked and one not, the node is not checked, both
  stay out of the public exports, and a working note keeps the check;
- when the file does not say which text the box wrote, all the texts of the unit are
  taken as written by the model, and the mark stays in a working note;
- on a relation or a place there is no node to sign: the mark stays in a working note.

## Opening an older file

`load_emjson_file`, `load_container_file` and `load_container` move these keys, and say
so in ONE warning; the next save writes the new form. A second opening moves nothing.
Nothing is lost: a value whose place holds another value, or whose form is not the one
expected, becomes a working note about its node. The ids are derived from the node and
the value: two people who open the same old file make the same nodes.

`api.load_emjson(doc)` reads a document already in memory **as it is**: it is what an
open editor sends, and the answer is a delta on the nodes the editor has. To convert it:

```python
from s3dgraphy.data_to_nodes import migrate, movable

movable("extractor", "note")                    # True: it has a place in the graph
migrate(graph)                                  # everything
migrate(graph, [("extractor", "note")])         # one key of one type of node
```

`migrate` answers `{moved, noted, warnings}`.

## The documentation checklist of pyArchInit

A cell of `us_table.documentazione` is a list of `[entry, answer]`, in the language of
the database. `s3dgraphy.documentation_checklist` reads it for the importer, for an
older em.json that has the cell in `node.data`, and for the way back.

| answer | in the graph |
|---|---|
| a yes in one of the 11 languages of pyArchInit, or no answer | a DocumentNode, the unit `has_documentation`; the yes as it was written is quoted in the generated description |
| a reference: it has a number («Tav. 3»), a numeral or a letter after a word («Tavola III»), or it is a file or an address | the same DocumentNode; the reference is its `description` |
| any other («No», «forse»), or a cell that is not a list | CommentNode `is_about` the unit, and one warning |

That is the rule of the units. A row that is not one (DOC, Extractor, Combinar) admits no
`has_documentation`: a yes or a reference makes there neither a document nor a note, and the
import says how many there are, one line for each type of row. The row in the database keeps
its cell; a table that was emptied does not get those answers back. In an older em.json an
unclear answer on such a row is still a note, because the file is its only place.

The id is `<unit>_doc_<entry>`. An entry that keeps no Latin letter is written in its own
alphabet; a second entry with the same name and another answer has a short digest at the end.

On the way back the answer is the one the document says; without one, it is the yes of the
database's language, else the yes the other documents quote most. An entry the row has and
the graph has no document for stays in the row: the notes are not read, a note is not a datum.

## Writing

An importer or a tool does not write these keys: it calls `set_author`, `set_date`,
`set_device`, `set_license`, `set_rights_holder`, `set_record_field`, `set_kind`,
`set_site_position`, `set_qualifier`, `add_software`, `add_note`. To read them, in the
new form and in the old one: `author_name`, `date_of`, `record_field`,
`declared_horizon`, `kind_of_entity`, `site_position`, `qualifier_of`, `rights_holders`.

A key that is neither declared, nor technical, nor movable stays where it is and is
said (`s3dgraphy.undeclared`): only the person who owns the graph takes it out.

## Limits

- A link between two graphs of a container is not in the RDF of a single study:
  `is_in_horizon` is in the em.json, and not yet in the Turtle.
- The role of the author of a unit is in the em.json, not in GraphML nor in RDF, where
  the unit is `prov:wasAttributedTo` the person.
- Between the same unit and the same person a room keeps one `has_author`: a person who
  is both author and responsible has one of the two roles.
- A declared horizon that names no horizon of the periodizations stays a field of the
  record, as it is written.

## The value and its reason

A property keeps its value in `data.value` and, for yEd and the older readers,
repeats it in `description`. When the description says something else, it is the
reason of the value, and it stays (MICRO-LOS1):

| written | `data.value` | `description` |
|---|---|---|
| in the file | `1400` | `1400 — Set by the office: to be checked.` |
| the value becomes 1450 | `1450` | `1450 — Set by the office: to be checked.` |
| the description becomes another text | `1450` | the new text |
| the description is a bare number, 1500, over a reason | `1500` | the reason stays |

The value a description begins with is followed only when a dash (`—`) parts it
from the reason. A bare number that disagrees with the value when the file is
opened is an old copy: `value` wins. `PropertyNode.own_text()` gives the reason,
or an empty text when the description only repeats the value.
