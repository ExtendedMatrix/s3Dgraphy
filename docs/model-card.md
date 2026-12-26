# The identity card of an imported model

*MICRO «la carta d'identità del modello», decision of E.D., 25 December 2026;
five refinements the same day (MICRO «cinque ritocchi», node datamodel 1.6.90).*

When a 3D model made with another tool enters the ecosystem — a LiDAR scan
from a phone, a photogrammetric reconstruction, a model somebody already had —
whoever imports it declares, or the tool reads from the file, an **identity
card**. The card becomes DTC and stays attached to the model.
Module: `s3dgraphy.model_card`; doors in `s3dgraphy.api`.

## The card

`ModelCard` (or its dict, `ModelCard.as_dict()` / `ModelCard.from_dict()`):

| field | what it says | where it goes in the graph |
|---|---|---|
| `made_by` | who made it, `{name, orcid?}` | `AuthorNode`, `has_author` from every step (else from the model) |
| `date` | when | `data.date`, declared on every DTC step: the capture's; the process's when there is no capture. `attribution.acquired_of` reads both (the capture first) |
| `method` | `lidar` · `photogrammetry` · `existing` · `other` | the capture's `dtc_kind`: `laserscanner`, `photo`; none for the other two |
| `device` | `{make?, model?, serial?}` | `DTCDeviceNode` (id from make \| model \| serial), `dtc_happened_on_device`; a phone's LiDAR is a `scanner`, like the laser scanner |
| `app` | the capture app, `{name, version?}` | the capture's `software` |
| `software` | the processing software, `{name, version?}` | the process's `software` (`DTCProcessNode`, crmdig:D7) |
| `process_kind` | a `dtc_kinds.process` key, when the method implies none | the process's `dtc_kind` |
| `represents` | the units (or the context) | `has_linked_resource` unit → model |
| `placement` | `{scale, levelling, orientation, position}` → `{origin, sensor?}` | `RegistrationTransformNode`, only when at least one component is **measured** (`prior`): all `arbitrary`, or none said, writes no registration — or, on a correction, the **withdrawal** of the measured placement in force |
| `unit` | the unit of the file's coordinates | the model's resource, `data.unit` (`em:coordinateUnit`), with or without a registration (a graph written by dev242: the registration's `raw_values.unit`, still read) |
| `file_hints` | heading, latitude, longitude, altitude read from the file | the registration's `raw_values`, beside the origins they make true (`prior` from `compass` / `gnss`) |
| `sources` | for each field: `file`, `ask`, `declared`, `graph` | `data.field_sources` (`file` \| `declared`): on the model's resource for `made_by`, `date`, `method`, `device`, `app`, `software`, `unit`, `represents`; on the registration for `placement.*` |
| `placed` | read back only: is the model placed by its placement in force? `false` = «to be placed» | `is_placed` |
| `withdrawn` | read back only: `{placement, act, by, at, why}` when the measured placement was withdrawn | `placement_withdrawn_of` |

## Three functions

```python
from s3dgraphy import api

card = api.read_model_card(raw_bytes, "scan.glb")   # what the file says
card.to_ask()                                       # ['software', 'represents']
card.represents = ["US12", "US13"]                  # what the person says
run = api.build_model_card_delta(card, checksum="sha256:…", author=orcid, at=now)
# run.delta → apply it; run.model_id, run.acquisition_id, run.transform_id …
api.model_card_of(graph, run.model_id)              # the card, read back

# a correction that measures nothing withdraws the placement in force
fix = api.build_model_card_delta(corrected, checksum="sha256:…", author=orcid,
                                 at=now, graph=graph, reason="wrong north")
fix.withdrawn_id                                    # the placement withdrawn
api.placement_withdrawn_of(graph_after, run.model_id)  # {placement, act, by, at, why}
```

* **`read_model_card(raw, filename, media_type)`** reads a **glb** (`asset.generator`,
  `asset.copyright`, the `extras` of the asset, the document, the first scenes and
  nodes; metres by glTF's specification), a **ply** (header `comment`/`obj_info`
  lines: `created by X`, `key value`) and a **usdz** (its `.usda` text layers:
  `metersPerUnit`, `creator`, `customLayerData`; a binary `.usdc` is not parsed). A
  phone's LiDAR app (Scaniverse, Polycam, 3d Scanner App…) makes the method
  `lidar`, and then the placement: scale `prior`/`lidar`, levelling
  `prior`/`imu_gravity`, orientation and position `arbitrary` — unless the file
  says a heading (`prior`/`compass`) or a latitude and longitude (`prior`/`gnss`).
* **`build_model_card_delta(card, checksum=…)`** writes the model's resource
  (id `model.<12 hex of the digest>`, the photogrammetric delta's), the capture,
  the process, the device, the maker, the placement and the units — nodes and
  edges of the datamodel only. It refuses an unknown method, component, origin or
  sensor, a `control` origin (a card has no control set: that is
  `build_photogrammetry_delta`'s absolute mode) and a missing checksum. The
  placement's parameters are the identity (the file's own frame, no CRS): the
  card says what each component rests on, it does not place the model.
* **`model_card_of(graph, model_id)`** reads the card back, walking up from the
  model (`dtc_had_output`, `dtc_had_input`), reading the placement **in force**
  (`registration_in_force`). It reads a model of the photogrammetric landing too.

## What the graph keeps, and what it does not (the five refinements)

1. **The date** is declared on every DTC step (`DTCAcquisitionNode.date`,
   `DTCProcessNode.date`; RDF `crm:P4_has_time-span` → a `crm:E52_Time-Span`
   minted under the step). For a model with no capture (`existing`, `other`)
   the date is on the process that made it, and `acquired_of` reads it there
   when no capture is met.
2. **The raw values** of the file stay in the graph, on the registration:
   `raw_values = {unit, heading, latitude, longitude, altitude}`, beside the
   origins they make true, so the computation can be redone. They are values as
   read: the transform's parameters stay the identity.
3. **Where each field came from** stays in the graph: `field_sources`, `file`
   (read from the file) or `declared` (said by whoever imports). A value with no
   source in the card is `declared`; a field not said is not listed.
   `model_card_of` gives them back; a graph without them reads `graph`.
4. **A phone's LiDAR is a `device.scanner`**, as the laser scanner is: the
   laserscanner kind's apparatus in the visual rules, not a separate genus.
5. **No registration if nothing is measured**: when every component said is
   `arbitrary`, or none is said, the card writes no `RegistrationTransformNode`
   (a warning says so), as `build_photogrammetry_delta` does. Then the raw values
   stay with the file's reading. A sensor on a component that is not a `prior` is
   still refused. (Until dev242 a bare photogrammetric glb kept no unit: since
   node datamodel 1.6.91 the unit is on the resource, see below.)

## Withdrawing a placement, and the unit of the file

Decisions of E.D., 25 December 2026 (node datamodel 1.6.91, em.ttl 1.6.51).

**The withdrawal.** A correction of the card that brings every component to
`arbitrary` (or to «I don't know», no origin) cannot just write nothing: the
placement written before, with its `prior`s, would stay the one in force and the
graph would go on saying «measured». So when `graph` holds the model and its
placement in force measures at least one component, `build_model_card_delta`
writes the **act of withdrawal** with what the language already has to supersede
a placement — no new field, no new edge:

* a new `RegistrationTransformNode`, the **last added** and so the one in force
  (`registration_in_force`), with the origins said (`arbitrary`, or absent), no
  sensor, identity parameters, the raw values of the file;
* **who** and **when** are its birth stamps, `created_by` (= `author`) and
  `created_at` (= `at`; now when not given; refused when not later than the
  placement it withdraws, which would then stay in force);
* **why** is its `description`, with the id of the placement it withdraws
  (`reason=`, by default «the identity card was corrected: nothing is measured»);
* the withdrawn placement is **never edited**: it stays as provenance, as every
  superseded registration does.

`is_placed` is false again; `model_card_of` says `placed: false` («to be placed»)
and `withdrawn: {placement, act, by, at, why}`. `placement_withdrawn_of(graph,
model_id)` reads every withdrawal, whoever wrote it: the placement in force
measures nothing, an older one did. The result says `withdrawn_id`.

Without `graph`, nothing can be withdrawn (the card does not know what is in
force): the warning says so. A placement in force that already measures nothing
is not withdrawn again. Placing the model again as it was before the withdrawal
is a new act: a new transform id (the old node keeps its old birth stamp and
could not be in force again).

**The unit is on the model's resource.** The unit of the file's coordinates is a
property of the file, not of a placement: `ResourceNode.unit` (`data.unit`, RDF
`em:coordinateUnit`), its source in the resource's `field_sources`. It is kept
with or without a registration — a bare photogrammetric glb keeps its `m`. The
registration's `raw_values` keep heading, latitude, longitude and altitude. A
graph written with dev242 (the unit in the registration's `raw_values`, its
source in the registration's `field_sources`) is still read: the registration in
force first, else the latest that says a unit.

**For a tool applying a correction.** The delta of a correction carries the
model's resource again, with `unit` and `field_sources`: when the resource is
already in the graph, apply those fields to it (update, not skip).

## The site a model comes from

*MICRO-RIP4, point 3 (E.D., 26 December 2026), from the proposal of EMStudio
MICRO-PT123.* A resource says which **fence** it comes from with `scope`
(`own-study`, `own-HDT`, `other-HDT`, RDF `em:resourceScope`); `other-HDT`
says only that the site is another. Its **name** is a declared property of
`ResourceNode` since nodes 1.6.92:

| field | em.json | RDF | what |
| --- | --- | --- | --- |
| `origin_site` | `data.origin_site` | `em:originSite` (plain literal) | the name of the site of the Heritage Digital Twin the resource comes from, as that place names it (e.g. `Sarmizegetusa`) |

- Written **only when known**: a resource whose site nobody knows has no
  `origin_site` (an interface says «another site»), and the own site is not
  written. No default, on export and on import alike.
- Checked against CIDOC (`s3dgraphy.cidoc_registry`), HDT-O and the language:
  none has a literal for the name of a site. The CIDOC form would be
  `crm:P67_refers_to` a `crm:E27_Site` `crm:P1_is_identified_by` a
  `crm:E41_Appellation`, which needs a site entity the resource does not
  carry; until sites are entities of their own the name is the plain literal
  `em:originSite` (em.ttl 1.6.52, open to Felicetti's confirmation).
- `shelf.core.add_to_shelf(…, scope="other-HDT", origin_site="Sarmizegetusa")`
  writes it (trimmed; an empty name writes nothing) and the shelf entry lists
  it beside `scope`; `dtc.corpus.mirror_resource` copies it into the DTC
  corpus; the RDF exporter emits it and the reader reads it back.
