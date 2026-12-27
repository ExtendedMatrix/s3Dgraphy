# The control points of a photogrammetric project

*MICRO-CAP1, decided by E.D. on 27 Dec 2026. No new node, edge or field.*

A Metashape project is georeferenced on its markers. The importer
(`s3dgraphy.importer.metashape_project`) used to read them to decide the
placement, and wrote only the enabled ones, only when the placement was
absolute. Now the whole network is kept, like the point cloud and the mesh:
**one resource more**, with the coordinates and the reference system the
project declares.

```
dtc_acquisition (local_import) ─dtc_had_output→ ResourceNode  «Chunk 1 · control points»
                                                     ↑ has_linked_resource
RegistrationTransformNode ─has_gcp_set→ GCPSetNode  «Markers · Chunk 1»
        (absolute placement only)
```

It is the shape a survey's control set already has
(`api.gcp_set_from_survey`), so `api.surveys_of(graph, gcp_set_id)` finds the
resource.

**The resource** (`metashape_to_dtc(...)["control_points"]["resource"]`):

| field | what it says |
|---|---|
| `dtc_kind` | `points` |
| `frame` | the CRS of the coordinates, zero shift ([the frame of a file](file-frame.md)) |
| `primitives.points` | how many points |
| `content_digest` | the sha256 of the list: to compare, not to verify a download |
| `locator` | its `psx://` address, private: never in the RDF |

**The set** holds the points, once, in `data.points`:

| key | what it says |
|---|---|
| `id` | the marker's **label**, the name the surveyor wrote. Metashape's own id only when there is no label |
| `world` | the coordinates as the project declares them |
| `observations` | the photographs and pixels it was seen at |
| `excluded` | `true` for a marker that is not enabled: kept, and left out of the placement |

A marker with no coordinates in the project cannot be a control point: it is
named in the description of the set and of the resource. When no marker has
coordinates, nothing is written and a warning says so. Two markers with the
same label are both kept, and a warning names them.

**The reference system** is the project's, never invented:

| the project declares | `crs` of the set | `frame` of the resource |
|---|---|---|
| a CRS with an EPSG code | `EPSG:<code>` | the same |
| a CRS with no code | its name | its name, the WKT in `note` |
| a local system | none; its name is in the description | none |
| nothing | none; «NOT DECLARED» in the description, and a warning | none |

**The verdict does not change.** `absolute` with a CRS and at least three
enabled markers seen on the photographs, `local` otherwise, `absolute` on the
cameras' GPS when no marker is enabled. `GCPSetNode.solvable` and
`GCPSetNode.gcp_list` leave the excluded points out.

**The network read again.** The ids come from the digest of the list. The same
points add nothing. A list that changed (a coordinate, a marker enabled, a new
observation) is a new resource and a new set: the new resource
`dtc_derived_from` and `was_revision_of` the one before, with its own act of
import. The old ones stay. A placement whose numbers did not change goes on
naming the set it was solved on; a new placement names the new one.

**What is not here.** No adjustment is computed. The project file holds no
residual of a marker, so none is written; the accuracy set for the markers
(`accuracy_markers`) is a setting of the software, not a measure, and is not
written either.

**Formats.** The em.json keeps everything. The RDF keeps the resource, its act
and the link from the set, and not the points, the `crs` of the set, the
`frame` or `has_gcp_set`; the system is still readable in the description. The
GraphML carries no DTC chain, so none of this.
