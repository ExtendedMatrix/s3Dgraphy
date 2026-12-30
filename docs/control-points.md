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

**Formats.** The em.json keeps everything. The GraphML carries no DTC chain, so
none of this.

## In RDF

*MICRO-CAP2, decided by E.D. on 27 and 28 Dec 2026. No term is minted.*

The points, the CRS of the set, `control`, `accuracy_m` and `has_gcp_set` leave
in RDF and come back. The `frame` of the resource and the number of its points
do not: the set says the same CRS.

```turtle
<transform> crm:P67_refers_to <set> ; prov:wasDerivedFrom <set> .   # has_gcp_set

<set> crm:P67_refers_to <http://www.opengis.net/def/crs/EPSG/0/31700> , <set/point/1> .

<http://www.opengis.net/def/crs/EPSG/0/31700>
    a crmgeo:SP4_Spatial_Coordinate_Reference_System ; rdfs:label "EPSG:31700" .

<set/point/1> a crm:E53_Place ; rdfs:label "P01" ;
    crm:P168_place_is_defined_by
        "<http://www.opengis.net/def/crs/EPSG/0/31700> POINT Z (448594.6188 327274.6675 494.792)"^^geo:wktLiteral ;
    dcterms:conformsTo <http://www.opengis.net/doc/IS/geosparql/1.1> ;
    crm:P3_has_note "{\"excluded\": true, \"observations\": [...]}"^^rdf:JSON .
```

- **The order of the numbers** is the one the EPSG register gives to the
  system, as GeoSPARQL 1.1 asks, and `dcterms:conformsTo` on the point says so:
  north first for 3844 and 31700, as above. In the em.json `world` stays east,
  north, height. See «Coordinates in RDF» in
  [Import and export](s3dgraphy_import_export.rst).
- **A system with no EPSG code** is a blank SP4 with its name. **An undeclared
  one** is not written. In both cases the position is a plain text, not a
  `geo:wktLiteral`: with no IRI that would mean WGS 84.
- **A photograph with a private path** leaves with its file name only.
- **Who measured, and when.** When the set is linked to a survey file, and the
  act that produced the file (`topographic`, `gnss_survey`) has a person as its
  author and a date, that act is also a `crmsci:S23_Position_Determination`,
  with `crmsci:O30_determined_position` each position. With one of the two
  missing, nothing is written: a Metashape project does not say it.
- **An RDF written before** has no points. Its `has_gcp_set`, written as
  `crm:P130_shows_features_of`, is read as `has_gcp_set`.

## A survey shot as a source

The set is part of the DTC: it says how a model was placed. When a single shot of the
total station is the source of a piece of reasoning (the level of a floor, read by an
extractor), it is a **DocumentNode**, as any other source.

## An EPSG code is a type

`GeoPositionNode.epsg`, and the `crs` of the length, area and perimeter of a 3D
reading, leave as `crm:P2_has_type` towards the IRI of the code, a
`crm:E55_Type` labelled «EPSG:3844». Before, they were the texts
`crm:P2_has_type "EPSG:3844"` and `em:crs "EPSG:3844"`, both still read. A code
that is not EPSG gets no made-up IRI: on the anchor it is a blank E55 with its
text, on a measure (`local`, the name of a grid) it stays the text of `em:crs`.
