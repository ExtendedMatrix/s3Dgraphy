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
| `placement` | `{scale, levelling, orientation, position}` → `{origin, sensor?}` | `RegistrationTransformNode`, only when at least one component is **measured** (`prior`): all `arbitrary`, or none said, writes no registration |
| `unit` | the unit of the file's coordinates | the registration's `raw_values.unit` (when a registration is written) |
| `file_hints` | heading, latitude, longitude, altitude read from the file | the registration's `raw_values`, beside the origins they make true (`prior` from `compass` / `gnss`) |
| `sources` | for each field: `file`, `ask`, `declared`, `graph` | `data.field_sources` (`file` \| `declared`): on the model's resource for `made_by`, `date`, `method`, `device`, `app`, `software`, `represents`; on the registration for `placement.*` and `unit` |

## Three functions

```python
from s3dgraphy import api

card = api.read_model_card(raw_bytes, "scan.glb")   # what the file says
card.to_ask()                                       # ['software', 'represents']
card.represents = ["US12", "US13"]                  # what the person says
run = api.build_model_card_delta(card, checksum="sha256:…", author=orcid, at=now)
# run.delta → apply it; run.model_id, run.acquisition_id, run.transform_id …
api.model_card_of(graph, run.model_id)              # the card, read back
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
   have nowhere to go: a bare photogrammetric glb keeps no unit (the unit of a
   glb is metres by specification, not a measure). A sensor on a component that
   is not a `prior` is still refused.
