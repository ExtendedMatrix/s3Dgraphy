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
| any that admits `has_author` | `authorship.<box>` | `has_author`: see «Who wrote a box» |
| AuthorNode | `role` | `role`, an attribute of `has_author` |
| DTC acquisition | `agent`, `operator` | `has_author` |
| DTC acquisition | `camera`, `device`, `sensor` | `dtc_happened_on_device` → DTCDeviceNode |
| DTC acquisition | `date_first`, `taken_from`; `date_last`, `taken_to` | `act_start`; `act_end` (declared) |
| DTC acquisition | `license` | `has_license` |
| DTC acquisition | `rights_holder` | `crm:P105_right_held_by`, from what the acquisition gave |
| DTC acquisition | `method`; `tool` | `technique`; `software` (declared) |
| DTC process | `tool`, a program | `software` (declared): `[{name, version, variant}]` |
| DTC process | `tool`, the name of an act (`create_su`) | `act_name` (technical); the program its `source` names goes to `software` |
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
is a program (`data_to_nodes.is_act_name`).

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

StratiField kept in the unit, for each box of the sheet, whether a person or a model
wrote it: `authorship.<box>` = `{by, model, composed_by, validated_by, validated_at}`.
It is `has_author`, on what the box wrote:

| the box wrote | who has the author | role on the edge |
|---|---|---|
| a property (`data.scheda.field` of the property says which box) | that property; each of them, for a box with several rows | none |
| a field of the unit (name, description), a relation, a place | the unit | `author` |

A unit has its **author**, who coined the number and filled in the sheet, and may
have the **responsible** person beside: `set_author(graph, unit, who,
role="responsible")`. No role means author. An edge that is already there keeps its
role.

- **The person** is the one the clock of the mark names; without a clock, who made
  the property, then who made the unit. Never who touched the unit last: that person
  may have changed something else. When nobody is recorded, a mark `human` says what
  its absence says, and goes.
- **A model** is an `AuthorAINode`. On a property its help is also `ai_assisted`, so
  the public exports leave the value out until a person checks it. Once checked, the
  person is the author, and `validated_by` and `validated_at` say so.
- **A model on a field of the unit** gives the unit its AI author, and the mark stays
  in a working note: the library does not know which field the box writes, and
  `ai_assisted` without a field would hold back the whole unit. The tool that knows
  the field writes `ai_assisted` with `fields: ["description"]` itself.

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
