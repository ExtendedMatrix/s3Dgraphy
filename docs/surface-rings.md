# A surface with more than one ring

*MICRO-RIP5 (E.D., 26 December 2026), node datamodel 1.6.93, em.ttl 1.6.53,
1.6.0.dev245.*

An `AnnotationRegionNode` of `geometry_kind: "surface"` is the place a reading
looked at when that place is an **area** on a 3D model: the Areale of EM
Tools, EMStudio's «Annotate surface», a package's infill surface. Until 1.6.92
it was one closed ring. An areal joined from several pieces (EMStudio's Join,
MICRO-PT126) can have several **islands**, and an island can have **holes**.
Since 1.6.93 the region keeps them all.

## The form

```json
{
  "geometry_kind": "surface",
  "coords": [[0, 0, 0], [4, 0, 0], [4, 4, 0], [0, 4, 0]],
  "rings": [
    [[0, 0, 0], [4, 0, 0], [4, 4, 0], [0, 4, 0]],
    [[1, 1, 0], [1, 2, 0], [2, 2, 0], [2, 1, 0]],
    [[5, 5, 0], [6, 5, 0], [6, 6, 0], [5, 6, 0]]
  ],
  "vertex_count": 12,
  "area": 16.0,
  "perimeter": 24.0,
  "unit": "m",
  "area_unit": "m2",
  "crs": "local"
}
```

- `rings` is a list of rings. Each ring is `[[x, y, z], …]` in the model's
  glTF frame (Y-up, scene-local, metres), **open**: the last vertex is joined
  to the first and is never written twice (a ring written closed is opened on
  reading, as before).
- **The winding says the role.** Around the surface's normal an **island**
  turns counter-clockwise and a **hole** clockwise. The library has no model,
  so the surface's normal is the vector area (Newell) of the **largest ring**,
  which is always an island: a hole lies inside an island and is smaller. A
  writer winds the largest ring counter-clockwise around the normal of the
  facing it was drawn on, and every other ring by its role.
- **`coords` is `rings[0]`**, the largest island. A reader that knows nothing
  of rings keeps reading an area: the largest island's ring.
- **A surface of one ring is written exactly as before**: `coords`, no
  `rings`. Passing `rings=[one ring]` gives the same node, the same data and
  the same region id as passing `coords`.
- **The order** is WKT's: the islands from the largest, each followed by its
  holes from the largest. The node puts the rings in that order; it touches
  only the order, never a vertex and never a winding. So the WKT, the glTF and
  the em.json all give back the same list.
- **The measures.** `area` = the islands' areas less the holes' areas (each
  ring's area is half the norm of its vector area, as for one ring).
  `perimeter` = every ring's perimeter, holes included. `vertex_count` = every
  ring's vertices. They are computed from the rings, never accepted as a
  second number that could disagree.

## What is refused

Rings that are not one surface are **refused with a sentence**, never mended:

| Case | The sentence |
|---|---|
| a ring with fewer than 3 distinct vertices | `ring k is degenerate: n distinct vertices (a ring needs at least 3)` |
| a ring that encloses no area | `ring k is degenerate: it encloses no area (its vertices are on one line)` |
| a ring nearly edge-on to the normal | `ring k turns neither way around the surface's normal: its winding cannot say island or hole` |
| two rings that cross | `rings a and b cross (side i of ring a cuts side j of ring b, d m apart along the normal)` |
| a hole outside every island | `ring k is a hole (clockwise) that lies in no island` |

**Crossing** is judged in the plane of the surface: two sides cross when their
projections cut each other strictly inside both sides (two islands touching at
a corner do not cross) **and** at that point the two sides are nearer than
`coords.ring_cross_tolerance` (0.01 m, in the node datamodel) along the
normal. Further apart, they are two layers, one in front of the other:
EMStudio keeps a footprint 10 cm in front as another layer, and its
`SURF_TOL.overlapDepth` is the same 0.01 m.

Not judged: a ring crossing **itself** (a surface of one ring was never judged
for it, and is written as before), and an island lying inside another island
with no hole between them.

The constructor raises `AnnotationRegionError`. A file read with such rings
(em.json, RDF) keeps the node as a generic node with its data and a warning,
as for any node its constructor refuses. A writer can ask first:

```python
from s3dgraphy.nodes.annotation_region_node import ring_problems
ring_problems(rings)   # [] or the sentences above
```

## Where the rings go

| Form | One ring (as before) | Several rings |
|---|---|---|
| em.json | `data.coords` | `data.coords` + `data.rings` |
| WKT (RDF `geo:asWKT` of `<region>/geometry`; an EPSG system in its register's axis order) | `POLYGON Z ((…))` | `MULTIPOLYGON Z (((island), (hole), …), ((island), …))` |
| glTF (`geometry_to_gltf`) | one `LINE_LOOP` | one `LINE_LOOP` per ring, in the order of `rings` |
| `.glb` above `coords.inline_max_vertices` | one primitive | one primitive per ring; the node keeps `vertex_count`, `area`, `perimeter` |

The limit of 500 inline vertices counts **every ring's** vertices. RDF needs no
new term: GeoSPARQL already has `MULTIPOLYGON Z`, opened by the CRS IRI
(`em:LocalSceneFrame` for `local`). The reader also reads a `POLYGON Z` with
holes. `wkt_to_coords` gives the first ring of a multi-ring literal (for a
reader of before); `wkt_to_rings` gives them all.

## The functions

In `s3dgraphy.nodes.annotation_region_node`:

- `check_rings(rings)`: the rings read, judged and put in their order, or
  `AnnotationRegionError`;
- `ring_problems(rings)`: the sentences, or `[]`;
- `ring_roles(rings)`: `"outer"` / `"hole"` for each ring;
- `rings_area(rings)`, `rings_perimeter(rings)`;
- `rings_to_polygons(rings)`: `[[island, hole, …], …]`, WKT's grouping;
- `surface_rings(data)`: every ring of a surface's data (`rings` when it has
  several, else `[coords]`);
- `ring_cross_tolerance()`: read from the node datamodel.

`annotation.reading.place_reading` takes `{"geometry_kind": "surface",
"rings": […]}`; `measure()` gives the area, the perimeter and the vertex count
of all the rings, and `ring_count` when there are several. `geometry.wkt`
has `coords_to_wkt(…, rings=…)` and `wkt_to_rings`. `geometry.gltf` and
`geometry.reading_glb` write and read one closed line per ring.
