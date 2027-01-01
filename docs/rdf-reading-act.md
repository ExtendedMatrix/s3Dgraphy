# What an extractor did, and how a computation was set, in RDF

MICRO-MIS2, decisions of E.D. of 26 December 2026 (22:44, «Confermo le sei proposte»).
Node datamodel 1.6.95, em.ttl (CRMem) 1.6.54. **No em: term was minted.**

Until MIS2 the RDF projection of a proxy kept its nodes, its edges, its values and its places,
but not *what the extractors did* (the role of a point, the tool, the point in the scene, the
value read and its unit) nor *how a computation was set* (the family, the key, the order and the
origin of a parameter). The same was true of the descriptor of an interpolation (MICRO-PT18): its
parameters came back as text, without their computation. A recipe read back from RDF had the
points in order and nothing else.

## The rule

E.D.: *coin as little as possible*. A term enters CRMem only if it serves to say **what is
asserted of the unobserved and on what basis**; a **species** of a relation that exists is a
type (`crm:P2_has_type`), not a new term. So every item was looked up first in the ontologies the
library ships (`JSON_config/ontologies`: CIDOC CRM 7.1.3, CRMinf 1.2.1, CRMsci, CRMdig, CRMgeo)
and in those already used (GeoSPARQL, QUDT, OA). Every term was checked in the files, with its
domain and range (`tests/test_mis2_unita_e_rdf.py::TABLE`); none was needed from CRMem.

The types are `crm:E55_Type` individuals under `s3d:` (the library's own space, where the
qualia types and the units already are), labelled with the value verbatim and tied by
`crm:P127_has_broader_term` to their scheme — `s3d:point_role`, `s3d:technique`,
`s3d:computation_family`, `s3d:parameter_origin` — so a reader knows which kind of type it is.
The resources minted under a node (`<node>/read_value`, `<node>/procedure/<family>`…) carry no
`dcterms:identifier`: a reader never takes them for nodes.

## The table

| what (em.json) | the CIDOC road | classes and properties (verified in the files) |
|---|---|---|
| a point's **role** (`point_type`: axis, head, face, the seven of the box…) | a species of the extractor: a type | `<x> crm:P2_has_type s3d:point_role_<slug>` — P2: E1 → E55 |
| the **tool** (`purpose`, on the extractors and the combiner) | the general technique of the act | `<x> crm:P32_used_general_technique s3d:technique_<slug>` — P32: E7 → E55; I7 and I5 are E7 |
| the extractor's **coordinates** (`x/y/z`, Blender's frame, Z up) | the place the reading refers to, defined by a geometry | `<x> crm:P67_refers_to <x>/scene_point`, a `crm:E53_Place`, `crm:P168_place_is_defined_by "<em:LocalSceneFrame> POINT Z (x z −y)"^^geo:wktLiteral` — P168: E53 → literal; the frame is the one the regions already use, its axes glTF's, so the numbers are converted exactly and back as (x, −z, y) |
| the **value read** (`read_value`) | a proposition the extractor's belief adopted | `<x>/belief crminf:J4_that <x>/read_value`, a `crminf:I17_One-Proposition_Set`: `J30_has_domain` the property, `J32_has_property_type crm:P90_has_value`, `J31_has_range` the value (typed) — J4: I2 → I4; I17 ⊂ I4 |
| its **unit** (`read_unit`) | the same, for the unit | `<x>/read_unit`, an I17: `J32_has_property_type crm:P91_has_unit`, `J31_has_range` the `crm:E58_Measurement_Unit` (QUDT, else `s3d:unit_<u>`) |
| **when** (`read_at`) | the time-span of the reading | `<x> crm:P4_has_time-span <x>/read_at`, `crm:P82_at_some_time_within` — P4: E2 → E52; I7 is an E2 |
| a **property's unit** (`data.unit`) | already written (MICRO-PT75) | `crm:P91_has_unit` → E58: now **read back** |
| a value **without a unit** (MICRO-SMK4) | the unit of the graph: metres, or `GeoPositionNode.measure_unit` | `crm:P91_has_unit` → the same E58, at the power of the quale (m, m2, m3 → `unit:M`, `unit:M2`, `unit:M3`; the cubes and the feet have their QUDT name since MICRO-SMK5), on every E54 of a quale with a `default_unit`; read back as no unit, so a `P91` equal to the unit of the graph never becomes `data.unit`. The declaration leaves as `em:measureUnit` on the geo position, only when made |
| a parameter's **family** (`interpolation`, `burial_map`, `proxy_construction`) | the procedure the combiner used, typed | `<c> crm:P33_used_specific_technique <c>/procedure/<family>`, a `crm:E29_Design_or_Procedure`, `crm:P2_has_type s3d:computation_family_<f>` — P33: E7 → E29 |
| its **order** | the procedure as an ordered container | the procedure is an `rdf:Seq`; a parameter is its `rdf:_<order+1>` (and `crm:P69_has_association_with`: E29 → E29). The descriptors: `<c>/description/<family>`, a `crm:E73_Information_Object` and `rdf:Seq`, `crm:P67_refers_to` the procedure |
| its **key** | the name the node already has | `rdfs:label` (every writer names the node after its key) |
| its **origin** (`declared`, `default`, `calibrated`…), with `note`, `remembered`, `calibration` | the attribute assignment that set the value, typed | `<p>/assignment`, a `crm:E13_Attribute_Assignment`: `crm:P140_assigned_attribute_to <p>`, `crm:P177_assigned_property_of_type crm:P90_has_value`, `crm:P2_has_type s3d:parameter_origin_<o>`, `crm:P3_has_note` the note, and the rest as one `rdf:JSON` note |
| a parameter's **value** (a number, a boolean, an object) | the value, typed | `crm:P90_has_value` as `xsd:integer`, `xsd:double`, `xsd:boolean`, or `rdf:JSON` for an object or a list (it was the Python text of the object) |
| the **tool's own attributes** of a proxy's extractor (`source_rm`, `area_m2`, `offset_m` of an areal of before; `pick_rule`…) | how the reading was made | `<x> crm:P33_used_specific_technique <x>/procedure` (E29) `crm:P3_has_note` one `rdf:JSON` object, only on an extractor with a `point_type` or a `purpose` |

**No em: term.** `crm:P67_refers_to` from an extractor is the exporter's road since 1.6.0
(towards its document and its region): CIDOC declares P67 on E89, and an extractor is an I7 —
the same debt as before, not a new one.

## Example: the wall

```turtle
<…/node/n1> a crminf:I7_Belief_Adoption, em:Extractor ;          # D.01.2, an axis point
    crm:P2_has_type s3d:point_role_axis ;
    crm:P32_used_general_technique s3d:technique_wall_from_plan ;
    crm:P67_refers_to <…/node/n1/scene_point> .
<…/node/n1/scene_point> a crm:E53_Place ;
    crm:P168_place_is_defined_by "<https://w3id.org/em/ontology#LocalSceneFrame> POINT Z (4.0 0.0 0.0)"^^geo:wktLiteral .

<…/node/n5/belief> crminf:J4_that <…/node/n5/read_value>, <…/node/n5/read_unit> .  # USM1.thickness
<…/node/n5/read_value> a crminf:I17_One-Proposition_Set ;
    crminf:J30_has_domain <…/node/n4> ; crminf:J32_has_property_type crm:P90_has_value ;
    crminf:J31_has_range 6.0e+01 .
<…/node/n5/read_unit> a crminf:I17_One-Proposition_Set ;
    crminf:J30_has_domain <…/node/n4> ; crminf:J32_has_property_type crm:P91_has_unit ;
    crminf:J31_has_range <http://qudt.org/vocab/unit/CentiM> .

<…/node/n3> crm:P33_used_specific_technique <…/node/n3/procedure/proxy_construction> .   # C.1
<…/node/n3/procedure/proxy_construction> a crm:E29_Design_or_Procedure, rdf:Seq ;
    crm:P2_has_type s3d:computation_family_proxy_construction ;
    rdf:_1 <…/node/n3.proxy_construction.param.pivot> ;
    rdf:_2 <…/node/n3.proxy_construction.param.head_reading> .
<…/node/n3.proxy_construction.param.head_reading/assignment> a crm:E13_Attribute_Assignment ;
    crm:P140_assigned_attribute_to <…/node/n3.proxy_construction.param.head_reading> ;
    crm:P177_assigned_property_of_type crm:P90_has_value ;
    crm:P2_has_type s3d:parameter_origin_default .
```

## There and back

* The recipe of a proxy — wall, elevation, box, areal — goes em.json → RDF → em.json and comes
  back **whole** (`proxy_recipe` identical; the extractors' and the parameters' data identical).
* An interpolation's descriptor (MICRO-PT18) comes back whole: `read_descriptor` identical, the
  values with their types, the origins with their note and calibration.
* **The RDF files written before** (`tests/fixtures/mis2-rdf-before.json`, Turtle written by the
  library before MIS2) are read as before: the same nodes, data and edges. One thing more comes
  back: the unit of a measure, which those files already carried as `crm:P91_has_unit`.
* GraphML is unchanged (the yEd format has no place for regions, authors or parameters).

The code: `s3dgraphy.exporter.rdf_reading_act` (both directions), called by the RDF exporter and
reader.
