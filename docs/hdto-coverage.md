# HDT-O coverage in s3Dgraphy

**Whole HDT-O since MICRO-PT75 (E.D., 19 Dec 2026): «tutte le classi e proprietà
HDT-O devono stare dentro s3Dgraphy, come avviene per tutto il CIDOC, con i suoi
glifi».** The «defer» rows of the P1-C audit are gone: every HDT-O class and
property is in the registry, callable, operable and drawable.

- **Source of truth**: the official HDT-O **1.1** RDFS (ECHOES-ECCCH /
  HDTO-Heritage-Digital-Twin-Ontology, `rdfs/HDT_v1.1.rdf`), packaged at
  `JSON_config/ontologies/HDT_v1.1.rdf` with its digest (since MICRO-PT77 the
  repository HEAD 9f30508, namespace `http://ontology.culturalheritagecloud.eu/hdto/`;
  FORTH's `http://isl.ics.forth.gr/ontology/echoes/`, written until 1.6.0.dev202,
  is read as an alias and written back with the new one), and compiled by
  `python -m s3dgraphy.tools.cidoc_registry` into
  `JSON_config/cidoc_registry/hdto.generated.json` (20 classes, 73 properties
  with their inverses, superclasses, domains, ranges and scope notes;
  `--check` keeps it in step). Where D7.1 (`HDT_v2.0.1`, the deliverable text)
  and 1.1 differ, **1.1 prevails**; the differences are listed in the MICRO-PT75
  report.
- **`hdto_extension.ttl`** is now generated from the same registry
  (`python -m s3dgraphy.tools.hdto_extension`, with `--check`): the official
  hierarchy (HC3 ⊂ HC1 and E18, HC4 ⊂ HC1 and E89, HC5 ⊂ D9, HC6 ⊂ HC5,
  HC17 ⊂ I5 and S27 …) with the official comments, plus s3Dgraphy's editorial
  notes.
- **Callable**: any HDT-O class can be a `CidocEntityNode`
  (`node_type = "hdto:HC…"`), any HDT-O property a CIDOC relation (an edge whose
  `edge_type` is `hdto:HP…`), judged by `relation_verdict` against the registry's
  domains and ranges like every CIDOC property. Only what a graph uses goes into
  its container.
- **Node types**: HC1, HC2, HC3, HC4, HC9, HC10, HC12, HC13 have an EM node type;
  HC5, HC16, HC17 are carried by EM nodes as a second type. A material
  `HeritageEntityNode` is a `TangibleHeritageEntityNode` (HC3, ⊂ E18: it admits
  the E18 properties — P43, P44, P45, P46, P50, P53, P138 — and `has_property`;
  since MICRO-PT77 an HC3 that was produced, P108i → E12, is also a
  `crm:E22_Human-Made_Object`, `mapping.cidoc_by_relation`, so P108 is valid by
  its class and the admission of PT75 is gone); an immaterial one an
  `IntangibleHeritageEntityNode` (HC4). A generic `HeritageEntityNode` keeps the
  HC1 rule. No new `data` field: the class is carried like the other CIDOC classes.
- **Glyphs**: a class with an EM glyph keeps it; every other class takes the
  glyph of its family, a square plate in the HDT-O grammar
  (`em_visual_rules.json` → `cidoc_glyphs.hdto_families`, approved by E.D. on
  19 Dec 2026, MICRO-PT77: `src/2D/hdto/hdto_*.svg`, on the sheet
  `docs/glyphs/hdto-glyphs.pdf`).
- **DLN** (MICRO-PT77): the Narrative Ontology of dlnarratives.eu (2.0) is a
  family of the registry (`cidoc_registry/dln.generated.json`), so the range of
  HP2 has story (`dln:Narrative`) and the ends of HP4 narrates
  (`dln:Narration → dln:Narrative`) are callable CIDOC entities.

## Classes (HC1–HC20, HDT-O 1.1)

| HC | Label | Superclasses (HDT-O 1.1) | EM node type | Glyph |
|----|-------|------|------|------|
| HC1 | Heritage Entity | `crm:E70_Thing` | `HeritageEntityNode` | `heritage_entity` |
| HC2 | Heritage Digital Twin | `hdto:HC14_Volatile_Digital_Object` | `HDTNode` | `hdt` |
| HC3 | Tangible Heritage Entity | `crm:E18_Physical_Thing`, `hdto:HC1_Heritage_Entity` | `TangibleHeritageEntityNode` (PT75) | `hdto:physical` |
| HC4 | Intangible Heritage Entity | `crm:E89_Propositional_Object`, `hdto:HC1_Heritage_Entity` | `IntangibleHeritageEntityNode` (PT75) | `hdto:conceptual` |
| HC5 | Digital Representation | `crmdig:D9_Data_Object` | `RepresentationModel*` (also typed HC5) | `hdto:information` |
| HC6 | Sensor Data | `hdto:HC5_Digital_Representation` | CIDOC entity (`CidocEntityNode`) | `hdto:information` |
| HC7 | Digital Audiovisual Object | `hdto:HC5_Digital_Representation` | CIDOC entity (`CidocEntityNode`) | `hdto:information` |
| HC8 | 3D Model | `hdto:HC5_Digital_Representation` | CIDOC entity (`CidocEntityNode`) | `hdto:information` |
| HC9 | Study | `crm:E65_Creation` | `StudyNode` | `study` |
| HC10 | Heritage Valuation | `crm:E2_Temporal_Entity` | `HeritageValuationNode` | `heritage_valuation` |
| HC11 | Digital Twin Maintenance | `crm:E65_Creation` | CIDOC entity (`CidocEntityNode`) | `hdto:event` |
| HC12 | Heritage Declaration Event | `crm:E13_Attribute_Assignment` | `HeritageDeclarationEventNode` | `heritage_declaration` |
| HC13 | Project | `crm:E7_Activity` | `ProjectNode` | `project` |
| HC14 | Volatile Digital Object | `crmdig:D1_Digital_Object` | CIDOC entity (`CidocEntityNode`) | `hdto:information` |
| HC15 | Persistent Digital Object | `crmdig:D1_Digital_Object` | CIDOC entity (`CidocEntityNode`) | `hdto:information` |
| HC16 | Heritage Proposition Set | `crminf:I4_Proposition_Set`, `hdto:HC15_Persistent_Digital_Object` | `GraphNode` (`em:EMGraph` ⊂ HC16) | `graph` |
| HC17 | Observation with Inference | `crminf:I5_Inference_Making`, `crmsci:S27_Observation` | `ParadataNode` (also typed HC17) | `hdto:event` |
| HC18 | Provenance Statement | `hdto:HC16_Heritage_Proposition_Set` | CIDOC entity (`CidocEntityNode`) | `hdto:information` |
| HC19 | Provenance Assessment | `crminf:I1_Argumentation` | CIDOC entity (`CidocEntityNode`) | `hdto:event` |
| HC20 | Illicit Removal | `crm:E10_Transfer_of_Custody` | CIDOC entity (`CidocEntityNode`) | `hdto:event` |

> HC21–HC30 and HP39–HP46 (the SensorThings module of D7.1) are not in HDT-O 1.1
> and are not in the registry; D7.1's HC6 «Sensor-based Digital Representation»
> is, in 1.1, HC6 «Sensor Data» ⊂ HC5.

## Properties (HP1–HP38, HDT-O 1.1; inverses `HP…i` in the registry)

| HP | Label | Domain → Range | EM edge |
|----|-------|------|------|
| HP1 | has digital twin | hdto:HC1_Heritage_Entity → hdto:HC2_Heritage_Digital_Twin | `has_digital_twin` |
| HP2 | has story | hdto:HC1_Heritage_Entity → https://dlnarratives.eu/ontology#Narrative | CIDOC relation (edge typed `hdto:HP…`) |
| HP3 | is digital twin component of | hdto:HC2_Heritage_Digital_Twin → hdto:HC2_Heritage_Digital_Twin | `has_digital_twin_component` |
| HP4 | narrates | https://dlnarratives.eu/ontology#Narration → https://dlnarratives.eu/ontology#Narrative | CIDOC relation (edge typed `hdto:HP…`) |
| HP5 | has intangible heritage entity | hdto:HC3_Tangible_Heritage_Entity → hdto:HC4_Intangible_Heritage_Entity | CIDOC relation (edge typed `hdto:HP…`) |
| HP6 | has manifestation event | hdto:HC4_Intangible_Heritage_Entity → crm:E5_Event | CIDOC relation (edge typed `hdto:HP…`) |
| HP7 | is manifestation of | hdto:HC3_Tangible_Heritage_Entity → hdto:HC4_Intangible_Heritage_Entity | CIDOC relation (edge typed `hdto:HP…`) |
| HP8 | is narrated in document | https://dlnarratives.eu/ontology#Narrative → crm:E90_Symbolic_Object | CIDOC relation (edge typed `hdto:HP…`) |
| HP9 | is visual representation of | hdto:HC7_Digital_Audiovisual_Object → crmsci:S15_Observable_Entity | CIDOC relation (edge typed `hdto:HP…`) |
| HP10 | tells about | https://dlnarratives.eu/ontology#Narrative → crm:E5_Event | CIDOC relation (edge typed `hdto:HP…`) |
| HP12 | regards as origin | hdto:HC10_Heritage_Valuation → crm:E74_Group | `regards_as_origin` |
| HP13 | had target | hdto:HC10_Heritage_Valuation → crm:E74_Group | `had_target` |
| HP14 | values | hdto:HC10_Heritage_Valuation → hdto:HC1_Heritage_Entity | `values` |
| HP15 | is heritage of | hdto:HC1_Heritage_Entity → crm:E74_Group | CIDOC relation (edge typed `hdto:HP…`) |
| HP16 | initiated | hdto:HC12_Heritage_Declaration_Event → hdto:HC10_Heritage_Valuation | `initiated` |
| HP17 | terminated | hdto:HC12_Heritage_Declaration_Event → hdto:HC10_Heritage_Valuation | `terminated` |
| HP18 | has documented | hdto:HC11_Digital_Twin_Maintenance → hdto:HC1_Heritage_Entity | CIDOC relation (edge typed `hdto:HP…`) |
| HP19 | has composed | hdto:HC11_Digital_Twin_Maintenance → hdto:HC2_Heritage_Digital_Twin | CIDOC relation (edge typed `hdto:HP…`) |
| HP20 | was carried out under | hdto:HC11_Digital_Twin_Maintenance → hdto:HC13_Project | CIDOC relation (edge typed `hdto:HP…`) |
| HP21 | is 3D representation output of | hdto:HC8_3D_Model → hdto:HC1_Heritage_Entity | CIDOC relation (edge typed `hdto:HP…`) |
| HP22 | represents | hdto:HC5_Digital_Representation → crmsci:S15_Observable_Entity | CIDOC relation (edge typed `hdto:HP…`) |
| HP23 | was about | hdto:HC9_Study → hdto:HC1_Heritage_Entity | `study_about_heritage` |
| HP24 | has disciplinary focus | hdto:HC9_Study → crm:E55_Type | CIDOC relation (edge typed `hdto:HP…`) |
| HP25 | has created | hdto:HC9_Study → crm:E31_Document | `study_produced_proposition_set` |
| HP26 | studied specifically | hdto:HC9_Study → crm:E1_CRM_Entity | `studied_specifically` |
| HP27 | used content of | hdto:HC11_Digital_Twin_Maintenance → crm:E31_Document | CIDOC relation (edge typed `hdto:HP…`) |
| HP28 | has snapshot | hdto:HC14_Volatile_Digital_Object → hdto:HC15_Persistent_Digital_Object | CIDOC relation (edge typed `hdto:HP…`) |
| HP29 | has digital object part | hdto:HC14_Volatile_Digital_Object → crmdig:D1_Digital_Object | `has_digital_object_part` |
| HP30 | added content | hdto:HC11_Digital_Twin_Maintenance → hdto:HC16_Heritage_Proposition_Set | CIDOC relation (edge typed `hdto:HP…`) |
| HP31 | deleted content | hdto:HC11_Digital_Twin_Maintenance → hdto:HC16_Heritage_Proposition_Set | CIDOC relation (edge typed `hdto:HP…`) |
| HP32 | replaced | hdto:HC16_Heritage_Proposition_Set → hdto:HC16_Heritage_Proposition_Set | CIDOC relation (edge typed `hdto:HP…`) |
| HP33 | contains | hdto:HC2_Heritage_Digital_Twin → hdto:HC16_Heritage_Proposition_Set | `contains_proposition_set` |
| HP34 | contained | hdto:HC2_Heritage_Digital_Twin → hdto:HC16_Heritage_Proposition_Set | CIDOC relation (edge typed `hdto:HP…`) |
| HP35 | made primary observation | hdto:HC17_Observation_with_Inference → crmsci:S28_Observable_Situation | CIDOC relation (edge typed `hdto:HP…`) |
| HP36 | is about the provenance of | hdto:HC18_Provenance_Statement → crm:E70_Thing | CIDOC relation (edge typed `hdto:HP…`) |
| HP37 | concluded provenance | hdto:HC19_Provenance_Assessment → hdto:HC18_Provenance_Statement | CIDOC relation (edge typed `hdto:HP…`) |
| HP38 | is sensor representation of | hdto:HC6_Sensor_Data → crmsci:S15_Observable_Entity | CIDOC relation (edge typed `hdto:HP…`) |

## History of the node types

- **P1-C**: **HC1 `HeritageEntityNode`** — completes the core chain
  **HC1 → (HP1) → HC2 → (HP33) → HC16**.
- **HC9/HC13 session**: **HC9 `StudyNode`** and **HC13 `ProjectNode`** — the
  research-context framing agreed with E.D.: one graph corresponds one to one to
  one **Study** — the study (HC9, an act) created it, and the graph is its content,
  a proposition set (HC16 = EMGraph) — **about** an HC1, optionally under a
  **Project**:
  `Project ─includes(crm:P9)→ Study ─was_about(HP23)→ HeritageEntity`,
  `Study ─produced(HP25)→ GraphNode(HC16)`.
  Project→Study uses `crm:P9_consists_of` because D7.1 declares no direct
  HC13→HC9 property (documented in the edge + `hdto_extension.ttl`).

  > **Reading note (20 Oct 2026).** StratiGraph D3.1 §3.3 and D3.2 §3.5 say «a
  > graph is a study: its content is a proposition set». Read it as a one-to-one
  > correspondence, not a class identity: `em:EMGraph ⊂ HC16` and `StudyNode → HC9`
  > stay distinct because HC9 ⊂ `crm:E65` (E2 Temporal Entity) and HC16 ⊂
  > `crminf:I4` (E77 Persistent Item) are disjoint in CIDOC CRM, and they are joined
  > by HP25. Neither is the digital twin: HC2 gathers all the digital information
  > on an asset at any scale and contains (HP33) the proposition sets of several
  > studies. See `docs/crmem.rst`, «Graph, study and digital twin».
- **HC1-part / Type-A session**:
  - **HC1 part-whole** edge `heritage_part_of` (HeritageEntityNode →
    HeritageEntityNode) — e.g. the porphyry Tetrarchs forms part of San Marco.
    D7.1 has no HC1→HC1 property → `crm:P46i_forms_part_of` (E18, tangible),
    documented.
  - **Type-A annotations** (no new classes): `RepresentationModelNode` family
    also `hdto:HC5` (keeps `crmdig:D1`); `ParadataNode` also `hdto:HC17` (keeps
    `crminf:I1`) — added to each node's `em_extension.subclass_of`, so the
    exporter multi-types the instance.

- **PT75 (whole HDT-O)**: HC3 `TangibleHeritageEntityNode` and HC4
  `IntangibleHeritageEntityNode`; every other class and property callable from
  the registry as a CIDOC entity or relation, with its family glyph. **HC18/HC19
  (provenance)** remain the GENESIS-side summary that links into the **DTC
  chain** (CRMdig + PROV-O), distinct from the CRMinf interpretation side (HC17 /
  Extractor / Combiner); they are now callable, and their authoring in EMStudio
  waits for the DTC profile.

**Gating (HDT-O view):** HDT-O node types live in the datamodel and project to
RDF, but are **not** in the EMStudio palette allowlist (`palette-ui.ts`
`SECTIONS`), so the stratigrapher palette is unchanged. The dedicated
`hdto_nodes` datamodel section (HeritageEntityNode, StudyNode, ProjectNode) is
the machine-readable HDT-O-view grouping; `HDTNode`/`GraphNode` remain in
`container_nodes` (pre-existing HDT-O members).

**Verification:** `tests/test_hdto_projection.py` authors both an HC1→HC2→HC16
graph and a full Project→Study→HC1→HC2→HC16 graph and asserts the exporter emits
the HDT-O classes/properties (HC1/HC2/HC9/HC13, HP1/HP23/HP25/HP33, crm:P9) into
valid Turtle.
