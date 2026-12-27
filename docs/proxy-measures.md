# The measures are the object's, the proxy combines them

MICRO-MIS1, decisions of E.D. of 26 December 2026 (14:00 and 14:10). Node datamodel
1.6.94, connections 1.6.85, em_qualia_types 1.6.38. No node, edge or quale was added.

A proxy drawn from points (EMStudio's «Wall from plan», «From elevation», «Seven-point
box», «Annotate surface»; EM Tools' Proxy Box) used to leave in the graph only its
points. The height of the wall, its thickness, the depth given to an elevation and the
drawing choices were lost: the shape could not be opened again. Now:

* the **measures** (`height`, `thickness`, `depth`, `length`) are properties of the
  unit, each with its own source: an extractor and its document, a combiner of the
  points it comes from, or the person who declares it (`has_author`);
* the unit's **«Proxy Geometry»** comes from a combiner that combines the extractors of
  the points and, for each known measure, an extractor that reads it **from the
  property** (`extracted_from` the PropertyNode; it remembers `data.read_value` and
  `data.read_at`);
* the **drawing choices** are `computation_parameter` of the family
  `proxy_construction` on that combiner: `head_reading`, `pivot`, `view_side`,
  `offset`, and `height`, `thickness` or `depth` only when they are not measures of the
  object (a tool's initial value: origin `default`; a value kept for the drawing alone:
  origin `declared`).

```
USM 12 ──has_property──▶ thickness 0.60 m ──has_author──▶ A. Rossi
   │                          ▲
   │                          │ extracted_from (read_value 0.60)
   │                     Extractor «USM 12.thickness»
   │                          ▲ combines
USM 12 ──has_property──▶ Proxy Geometry ──has_data_provenance──▶ Combiner C.4
                                                                │ combines
                                                                ▼
                                            D.03.1, D.03.2 (axis) · D.03.3 (head)
          pivot = bottom (declared), head_reading = face (default)
                 └─ computation_parameter, family proxy_construction ─┘
```

## The wall, step by step

```python
from s3dgraphy import api

points = [  # Blender's frame (Z up) as EM Tools writes it; coords in the model's glTF frame
    {"document_id": "d3", "x": 0, "y": 0, "z": 0, "point_type": "axis", "coords": [0, 0, 0]},
    {"document_id": "d3", "x": 4, "y": 0, "z": 0, "point_type": "axis", "coords": [4, 0, 0]},
    {"document_id": "d3", "x": 2, "y": 0, "z": 2.5, "point_type": "head", "coords": [2, 2.5, 0]},
]
r = api.proxy_from_points(
    graph, "usm12", points, purpose="wall_from_plan",
    measures=[{"quale": "thickness", "value": 60, "unit": "cm",
               "source": {"kind": "author", "author_id": "rossi"}}],
    parameters={"pivot": "bottom", "head_reading": {"value": "face", "origin": "default"}},
)
```

* If USM 12 has no thickness, the property is written (60 cm, `has_author` Rossi), then
  the extractor `USM 12.thickness` reads it and the combiner combines it.
* If USM 12 already has 0.60 m, it is the same measure (compared in metres): the proxy
  reads it, nothing is doubled.
* If USM 12 has 0.55 m, **nothing is written**: `r.written` is False and `r.conflicts`
  gives the unit's value, the drawing's and the three ways — `use_unit` (redraw with the
  unit's value), `correct` (the unit's property takes the new value and the new source;
  its former provenance is detached, left in the graph, listed in `r.detached`),
  `drawing_only` (the value becomes a parameter of the combiner, origin `declared`). The
  caller asks the person and calls again with `decisions={"thickness": "correct"}`.
* Without `measures`, `parameters` and kept points, the graph written is the one of
  dev245, node by node (`tests/fixtures/proxy-points-dev245.json`).

Other sources: `{"kind": "property", "property_id"}`, `{"kind": "document",
"document_id"}` (one extractor `D.nn.k`), `{"kind": "points", "extractor_ids": [...]}`
— extractors already in the graph (a spot height), **never the proxy's own points**: the
proxy combines the points, not the measure that derives from them.

### Points kept without annotation

A point with `"annotated": False` gets no extractor of its own: the points of one role on
one document become one extractor (`point_type` the role) whose place is a `polyline` of
the clicks in order (a `point` for one). The shape can be made again; the points are not
lost when a person does not want an extractor per click.

### Reading the recipe back

```python
rec = api.proxy_recipe(graph, "usm12")
rec["tool"]        # "wall" (box, elevation, areal — by the purpose)
rec["points"]      # role, order, document, blender [x, y, z], coords, annotated
rec["measures"]    # {"thickness": {value, unit, property_id, extractor_id, read_value, read_unit,
                   #                read_at, changed, compared}}
rec["parameters"]  # {"pivot": {value, origin, from: "parameter"}}
rec["missing"]     # [] — or e.g. a wall on its axis without thickness
rec["defaults"]    # choices not recorded: the tool will use its default
```

What each tool needs: a wall, three corners in plan (or two points of an axis and a
thickness) and the head (points or a height); a box, its seven points; an elevation,
three points on the face, a depth (point, measure or parameter) and `view_side`; an
areal, its contour (an `offset` not recorded is a default). The areal's offset of the
files written before is read from the extractor's `offset_m`, said as `from:
"extractor attribute"`.

### The measure that changed

`api.proxy_measure_changes(graph)` lists the measures whose value today is not the
`read_value` of the extractor that read them. Nothing is redrawn: the tool proposes it,
the person decides. Reading again (`property_source.read_property`) confirms.

**The unit of the value read** (MICRO-MIS2, node datamodel 1.6.95). The extractor that
reads a property keeps `data.read_value`, `data.read_unit` — the unit that value was in,
for every property that has one — and `data.read_at`. They are part of the *act of
reading*, not a statement about the thing read, so they stay on the extractor. The
comparison is of **quantities**, not numbers (`s3dgraphy.quantities.same_quantity`):

| read | today | change? |
|---|---|---|
| 60 cm | 0.60 m | no |
| 60 cm | 60 m | yes |
| 60 (no `read_unit`, written before 1.6.95) | 0.60 m | yes — the 60 is taken in the unit of today, as before, and the record says `compared: "unit_not_read"` |

Each change record carries `used`, `used_unit`, `current`, `current_unit` and `compared`
(`quantity` or `unit_not_read`). The same rule holds for every property read as a source:
`property_source.source_changed` gives `read`, `read_unit`, `current`, `current_unit`,
`compared` (`quantity`, `value` for a property without a unit, `unit_not_read`).

### Correcting a measure: the old source stays

The way `correct` gives the unit's property the new value and the new source. The former
provenance is **detached**: the edges `has_data_provenance` and `has_author` from the
property go; the nodes (the old extractor, its region, the person who had declared the
value) stay in the graph and are listed in `r.detached`. Nothing of the history is thrown
away by itself.

`api.unused_detached(graph, r.detached)` says which of them no longer serve anybody, so
a tool can propose to remove them (never by itself):

```python
out = api.unused_detached(graph, r.detached)
out["unused"]      # [{id, name, node_type, via}] — nobody leans on them any more,
                   # with the old extractor's region (via = the detached node it came from)
out["still_used"]  # [{id, name, node_type, by: [ids]}] — e.g. the same person declares
                   # another measure, or another extractor reads the old one
out["missing"]     # ids not in the graph
```

The walk goes down the old chain only (the extractors a combiner combines, the region an
extractor reads), never to a document, a unit, a property or a person that was not
detached: those are sources in their own right. Group membership is not a use. Without
ids, every extractor and combiner of the graph is judged (a wider net).

### The seven-point box

`api.box_measures(graph, unit)` computes length, thickness and height from the seven
points (EM Tools' rules, the same as EMStudio's `buildBox`) and proposes each with the
extractors it is born from. `api.write_measure(graph, unit, proposal)` writes one on the
unit with a combiner of those extractors, never over a different value. The proxy keeps
combining the points.

**To the millimetre** (MICRO-COL3). A measure *computed from points* (a proposal of the
box, a depth taken from a clicked point: a source of kind `points`) is written rounded to
the millimetre in its own unit — 0.60437 m is written 0.604 m, 60.437 cm is written 60.4 cm
(`proxy_recipe.round_to_mm`, half up as JavaScript's `Math.round`) — and compared with the
unit's measure at the millimetre: 0.6001 m from the points and 0.6004 m on the unit are the
same measure. The points stay exact. A measure a person declared (a source of kind `author`,
`document` or `property`) is never rounded, and is compared as before.

**When the points say otherwise** (MICRO-COL3). If the unit's measure is kept (`use_unit`)
and the points say another one, the box is not stretched — the points are what is seen — but
the difference is read: `api.proxy_measure_differences(graph[, unit])` lists `{code:
"box_points_differ", unit, quale, property_id, unit_value, unit_unit, points_value,
points_unit, extractor_ids, roles}`. It is not `proxy_measure_changed`: nothing changed after
the drawing, the two disagree from the start.

### No cycle

A measure whose provenance passes through the proxy of the same unit (a thickness read
on the proxy itself) cannot be one of that proxy's measures: `proxy_from_points` refuses
it with the path, and `api.validate` says it (`[proxy_measure_cycle]`) on a graph that
already has one.

## Formats

* **em.json**: everything goes and comes back (the recipe is identical).
* **RDF**: everything goes and comes back since MICRO-MIS2 (the recipe is identical): the
  extractors' `point_type`, `purpose`, `x/y/z`, `read_value`/`read_unit`/`read_at`, a
  property's `data.unit` and a parameter's family, key, order and origin leave by CIDOC terms,
  no em: term — see [What an extractor did, and how a computation was set, in RDF](rdf-reading-act.md).
  Until MIS2 they were lost.
* **GraphML**: the measure, its reader, the combiner and the proxy property go; the places
  (regions), the authors and the parameters do not.

The cases EMStudio must answer alike are in `tests/fixtures/proxy-measures-parity.json`
(conflicts, cycles, recipes, changed measures), written by
`tests/fixtures/make_proxy_measures_parity.py`.
