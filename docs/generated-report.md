(generated-report)=

# Generated figures

<!-- GENERATED, do not edit by hand. Regenerated on every documentation build; see docs/conf.py. -->

Every figure on this page is read off the datamodels and the installed package at build time. **No count in this documentation is written by hand**; where another page needs one, it links here.

## Declared coherence horizon

| Component | Version |
| --- | --- |
| s3dgraphy (library) | 1.6.0.dev198 |
| nodes datamodel | 1.6.79 |
| connections datamodel | 1.6.75 |
| qualia datamodel | 1.6.29 |
| CIDOC-CRM | 7.1.3 |
| CRMarchaeo | 2.1.1 |
| CRMsci | 3.2 |
| CRMdig | 5.0 |
| CRMgeo | 2.0.1 |
| CRMinf | 1.2.1 |
| HDT-O | 1.1 |
| PROV-O | W3C Recommendation 2013-04-30 |
| CRMem | 1.6.42 |

> ⚠ The generated node registry declares node datamodel version `1.6.78` while the node datamodel itself is at `1.6.79`. The registry's `--check` mode compares class entries only, so a version drift like this one passes unnoticed. Regenerate with `python -m s3dgraphy.tools.sync_node_datamodel`.

## Node types

The three populations, named apart — see this module's docstring for why there is no single number.

| What | Count |
| --- | --- |
| declared in the node datamodel | 69 |
| — of which authorable types | 64 |
| — of which abstract family bases | 5 |
| field-level mapping blocks (not node types) | 11 |
| entries with no mapping block | 0 |

Abstract family bases: `CidocEntityNode`, `GroupNode`, `Node`, `ParadataNode`, `StratigraphicNode`.

## Edge types

| What | Count |
| --- | --- |
| declared in the connections datamodel | 74 |
| — of which live (not deprecated) | 73 |
| — declaring a named reverse direction | 66 |

## Python classes

| What | Count |
| --- | --- |
| Python node classes in the generated registry | 73 |
| — of which abstract (no own node_type) | 4 |
| present in the registry, absent from the datamodel | 4 |

Abstract classes (no own `node_type`): `DTCNode`, `LandscapeUnitNode`, `RepresentationNode`, `VirtualStratigraphicUnit`.

Classes present in the registry with no entry in the node datamodel, and therefore with no declared CIDOC projection: `DTCNode`, `LandscapeUnitNode`, `RepresentationNode`, `VirtualStratigraphicUnit`.

## Other surfaces

| What | Count |
| --- | --- |
| public API callables | 318 |
| test modules in tests/ | 338 |
| test modules in tests/*/ | 85 |

## Alignment by ontology

Of the 69 node types declared, **23 reuse a class from an existing ontology unchanged** and **46 declare a class in the Extended Matrix namespace**. Every one of the latter keeps a CIDOC anchor, so the table below covers all of them.

Node types, by the ontology of the CIDOC class they are anchored to:

| Ontology | Node types |
| --- | --- |
| crm | 35 |
| crmarchaeo | 13 |
| crmdig | 8 |
| hdto | 6 |
| crminf | 3 |
| crmgeo | 2 |
| crmsci | 2 |

Edge types, by the ontology of the CIDOC predicate they emit. An edge with no CIDOC predicate is a *declared absence*: the family has no term for that relation and the edge is emitted on its extension predicate alone.

| Ontology | Edge types |
| --- | --- |
| crm | 40 |
| hdto | 12 |
| (none declared) | 11 |
| crmdig | 6 |
| crmarchaeo | 2 |
| prov | 2 |
| em | 1 |

Edge types carrying a second, extension predicate beside (or instead of) the CIDOC one:

| Ontology | Edge types |
| --- | --- |
| em | 16 |
| CRMarchaeo | 11 |
| prov | 7 |
| CIDOC-CRM | 5 |
| CRMdig | 2 |
| CRMinf | 2 |

Every extension prefix declared above resolves in the RDF exporter's prefix table.

