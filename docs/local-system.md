# When a model may enter the Space: the local system

*MICRO-COL1, decision of E.D., 26 December 2026 (23:05), confirmed on 27
December (00:12). Module: `s3dgraphy.photogrammetry.admission`; doors
`api.space_admission`, `api.promote_model_to_rm`. Logic only: the placing
gesture (rotate, translate, scale, a known distance between two points) is
drawn by EMStudio; the node's route that promotes a document is StratiGraph
Server's.*

## The rule in four lines

- **A model whose metric and position are wrong is not shown.** It stays a
  document of its campaign; it is corrected first, and then it enters the
  Space as a representation model (RM).
- **The exception: a study that is not georeferenced works in a local
  system, and that is legitimate.** Position and orientation may be declared
  *arbitrary*; scale and levelling must be measured, because a model with no
  scale, or that does not know which way is up, lies in no system at all.
- **A placement by hand is a measure** (`prior`) when whoever made it
  declares what it rests on (a measured distance, the gravity of an IMU, a
  compass, a GNSS, a LiDAR: `sensors`).
- **Three points of a horizontal plane level a model** (MICRO-COL2): picked
  on the model (a floor, a paving, the top of a wall known to be level),
  they are a `prior` of the levelling with the sensor `three_point_level`
  (Italian: «messa in piano da tre punti»).
- **"I don't know" is not "arbitrary".** An undeclared component is never
  accepted, in either system: a local frame is a statement.

## The four components, and their origins

A placement (`RegistrationTransformNode`) fixes four things, each with its
own origin (`<component>_origin`, the SKOS module *em-placement*):

| component | what it fixes |
|---|---|
| `scale` | the size |
| `levelling` | the rotations about X and Y — which way is up |
| `orientation` | the rotation about Z — where the north is |
| `position` | X, Y, Z |

Each origin is `control` (ground control points), `prior` (a sensor or a
known measure), `arbitrary`, or absent ("I don't know"). `control` and
`prior` are *measured*.

## The judge — `space_admission`

```python
from s3dgraphy import api
api.space_admission(graph, model_id)               # the placement in force
api.space_admission(graph, transform=placement)    # a new placement, before writing it
```

The system is the study's: **georeferenced** when
`api.georeference_state(graph)` is `declared`; **local** otherwise
(`undeclared`, and the `legacy_default` "WGS84 at 0,0" that nobody said,
which is reported with the signal `legacy_default_frame`).

| study | scale | levelling | orientation | position |
|---|---|---|---|---|
| georeferenced | measured | measured | measured | measured |
| local | measured | measured | measured or `arbitrary` | measured or `arbitrary` |

Three answers:

- **`admitted`** — the model may be shown. `placement` says how: `placed`
  (all four measured, in either system) or `local` (admitted in a local
  system).
- **`refused`** — it may not. `missing` lists each component with its origin
  (`None` = not declared) and the reason; the message names the system
  ("a georeferenced study (EPSG:32633)", "a local system").
- **`unsaid`** — the model has **no registration transform at all**, and it
  is not judged. These are the RMs placed in Blender, whose placement is in
  the mesh: Templu Mare (98 RMs) and the Basilica (2), both in georeferenced
  studies. Judged by the four-components rule they would all vanish; whoever
  draws keeps showing them. A hand matrix in `data.transform`, with no
  registration transform, is `unsaid` too.

The answer also carries `system`, `state`, `epsg`, `origins`, `signals` and
`transform_id` (the placement in force that was read). It is a reading:
nothing is written.

### A study georeferenced after its models were placed

When a study becomes georeferenced, the local placements of its models are
**signalled, they do not disappear by themselves**. Read in force, a
placement the local rule admits, in a study that is georeferenced now, is
`admitted` with the signal `local_in_georeferenced_study` (and the
components it leaves arbitrary): a tool shows the model and asks for it to be
placed again. A **new** placement is judged by the study as it is now: in a
georeferenced study, four measured components.

### Placing again does not inherit

The placement in force is the last added (decision of E.D., 25 December
2026); the older ones stay as provenance. A model placed again without
declaring its scale is "scale not known", even if it had one before, and is
`refused`: **it leaves the view, but the RM stays in the graph with all its
links** (the document, the units, the epoch, its model). Placing it again
with the components that are needed brings it back.

### The three points, and a sensor on the wrong component

`three_point_level` (MICRO-COL2, decision of E.D., 27 December 2026) is a
sensor of a `prior`: three points of a horizontal plane picked on the model
give its levelling — the plane through them is the horizontal, its normal
the vertical. In Italian, «messa in piano da tre punti». The judge takes it
as measured, like every prior.

It measures the levelling only (`RegistrationTransformNode.SENSOR_COMPONENTS`).
Said on another component it is not refused: the prior stays a prior, the
answer does not change, and the judge adds the signal
`sensor_not_for_component` (`component`, `sensor`, `measures`) and a sentence
to its message. The other sensors (a LiDAR, the gravity of an IMU, a compass,
a GNSS, a measured distance) are never signalled.

## Placed is not local

`is_placed` and `is_metric` keep their meaning: *placed* is four measured
components, *metric* is a measured scale. A model admitted in a local system
is metric and **not placed**: it is *in a local system*.

## The promotion — `promote_model_to_rm`

`api.promote_model_to_rm(graph, transform=…, document_id=…, author=…, at=…,
epoch=…)` asks the judge on the new placement. Refused, it answers `ok:
false` with the components and the system in its message, and the judge's
answer in `admission`. Admitted, it writes the RM and its links (see the
docstring); in a local system the RM is described as "photogrammetric model
in a local system", the answer has `placed: false` and `admission.placement:
"local"`.

**The RM is the model of an epoch; a unit is visible in a model** (MICRO-COL3,
E.D. 27 Dec 2026, which supersedes the series binding of MICRO-COL2). The
promotion and a placed landing write `document -has_representation_model->
RM` (which document the model comes from) and `epoch -has_representation_model->
RM` (the RM is the model of that epoch; the form of older files, `RM
-has_first_epoch-> epoch`, is still read). **No unit is bound to the RM**: the
units of the series keep what they had — `unit -has_documentation->
document` (the shape a landing writes) and, where it is, `unit
-has_linked_resource-> model` (the series as StratiField writes it) — and
nothing is removed. `unit -has_representation_model-> RM` is read in older
files only (connections 1.6.86, `read_only_sources`; `api.validate` says it
as an `info`).

The one reading of «which units does this model show» is
`s3dgraphy.visible_in.units_visible_in(graph, model_id)` (and its inverse,
`models_showing(graph, unit_id)`): each unit once, each with where it is
known from — `annotation` (a region `is_on_resource` the model, an
extractor, a property of the unit), `linked_resource`, `documentation` (a
document that carries the model), `representation_model` (the old form). A
model can show units without being an RM, and be the RM of an epoch with no
unit annotated on it. The model card's `represents` reads it (the name is
kept; it means «visible in»).

**A photograph is not a model** (decision of E.D., 28 December 2026): a unit
links its photographs with the same `has_linked_resource`, so `models_showing`
lists only what `visible_in.is_model(graph, id)` calls a 3D model — a
representation model, a resource an RM holds, one that says it (`resource_type`
or `url_type` `3d_model`), or whose address or name does (`.glb`,
`tileset.json`…). `units_visible_in`, asked about a photograph, still answers.

**«Visible» includes the measure** (decision of E.D., 27 December 2026): a unit
measured on a model — a thickness taken on it — is visible in that model, also
when no areal of the unit was drawn there. Every property read on the model
counts (`annotation`), and the row's `properties` says which ones, so a reader
who wants only the drawn units can filter.

In the ontology the class of the RM is `em:StratigraphicRepresentation`, with the
label «Epoch Representation Model» since 27 December 2026 (em.ttl 1.6.57; before:
«Stratigraphic Representation Model»). The IRI did not change: graphs already
published keep working.

**The same placement written twice is one.** The RM's id is `rm_id_for(model)`
and the transform's id (`photogrammetry.delta.placement_id`) is made from
its numbers *and* its origins and sensors — by the promotion and, since
MICRO-COL3, by a landing already placed: when EMStudio and the node, or a
placed landing and a promotion, write the same placement, the
second application finds every node already there and changes nothing — the
same RM, the same transform with its first birth stamp, the older
placements intact. The same numbers with other origins are another
statement, and another node.

## The cases shared with EMStudio and StratiGraph Server

`tests/fixtures/space-admission-parity.json` (written by
`tests/fixtures/make_space_admission_parity.py`): 58 cases, each a minimal
em.json, a question (`ask.transform`: a new placement, as the keyword
arguments of a `RegistrationTransformNode`; `ask.model`: the placement in
force) and the answer (`verdict`, `system`, `state`, `placement`, `missing`
as `[component, origin]`, the signal codes, `transform_id`). They cover the
georeferenced, local and `legacy_default` studies, every combination of
origins that changes the answer, placing again without the scale, a control
set read by its shape, and an RM with no registration. The English sentence
is not part of the contract.
