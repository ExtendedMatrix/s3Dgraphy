"""Generate the CIDOC-family registry from the official RDFS releases.

«Registry-complete, node-lean» (E.D., 10 July 2026; confirmed 15 Dec 2026):
the library knows EVERY class and property of the CIDOC family it speaks, so a
mapping may target any of them, while the graph keeps only the node types of
Extended Matrix. The registry is never written by hand. It is read off the
official RDFS files that travel in the package, versioned, under
``JSON_config/ontologies/``, and written to
``JSON_config/cidoc_registry/<ontology>.generated.json`` — one file per
ontology, so that adopting a new release of CRMsci is a diff of CRMsci only.

For each class: IRI, code, label, direct superclasses, official scope note,
and its FAMILY (``cidoc_registry/families.json``, MICRO-PT65): the generic
glyph and group of a class no EM type implements.
For each property: IRI, code, label, domain, range, inverse, superproperties.
In the header: the version as ``owl:versionInfo`` states it (never the number
in the URL), and for every source file its URL, retrieval date and SHA-256.

Run after replacing an RDFS file in ``JSON_config/ontologies/``::

    python -m s3dgraphy.tools.cidoc_registry          # rewrites the registry
    python -m s3dgraphy.tools.cidoc_registry --check  # CI guard, no write

Needs ``rdflib`` (the ``rdf`` extra) to generate or check. Reading the registry
(:mod:`s3dgraphy.cidoc_registry`) needs nothing: it is plain JSON.

HDT-O 1.1 (the Heritage Digital Twin Ontology of ECHOES) is a family of the
registry like the CRM extensions since MICRO-PT75 (19 Dec 2026): its classes
reach the CIDOC families through their CIDOC superclasses (HC3 ⊂ crm:E18 is a
physical thing, HC4 ⊂ crm:E89 a conceptual object).

Not here, on purpose (MICRO 18 Dec 2026):

* **CRMba**: no machine-readable release of 1.4.1 is published. The CIDOC site
  offers ``CRMba_v1.4.rdfs`` (FORTH, April 2016, FORTH namespace) and, at the
  namespace, an encoding that calls itself «next version preparation (DRAFT)».
  Neither is 1.4.1; the registry waits for one.
* **CRMgeo 1.2**: its RDFS declares the terms under the FORTH namespace
  (``http://www.ics.forth.gr/isl/CRMgeo/``), which this library never writes.
  The namespace the exporter writes serves CRMgeo 2.0.1 (May 2026), and that is
  the one registered.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

_JSON_CONFIG = Path(__file__).resolve().parent.parent / "JSON_config"
ONTOLOGY_DIR = _JSON_CONFIG / "ontologies"
REGISTRY_DIR = _JSON_CONFIG / "cidoc_registry"

#: The day the packaged files were downloaded from cidoc-crm.org.
RETRIEVED = "2026-12-18"

#: ontology key → what it is and where its packaged files came from. The first
#: file of each ontology is the one whose ``owl:versionInfo`` gives the version;
#: the others are companion files of the same release (they state none).
SOURCES: Dict[str, Dict[str, Any]] = {
    "crm": {
        "name": "CIDOC-CRM",
        "namespace": "http://www.cidoc-crm.org/cidoc-crm/",
        "files": [
            ("CIDOC_CRM_v7.1.3.rdfs",
             "https://cidoc-crm.org/rdfs/7.1.3/CIDOC_CRM_v7.1.3.rdfs", "main"),
            ("CIDOC_CRM_v7.1.3_PC.rdfs",
             "https://cidoc-crm.org/rdfs/7.1.3/CIDOC_CRM_v7.1.3_PC.rdfs", "pc"),
            ("CIDOC_CRM_v7.1.3_Supplement.rdfs",
             "https://cidoc-crm.org/rdfs/7.1.3/CIDOC_CRM_v7.1.3_Supplement.rdfs",
             "supplement"),
        ],
    },
    "crmarchaeo": {
        "name": "CRMarchaeo",
        "namespace": "http://www.cidoc-crm.org/extensions/crmarchaeo/",
        "files": [("CRMarchaeo_v2.1.1.rdf",
                   "https://cidoc-crm.org/extensions/crmarchaeo/rdfs/2.1.1/CRMarchaeo_v2.1.1.rdf",
                   "main")],
    },
    "crmsci": {
        "name": "CRMsci",
        "namespace": "http://www.cidoc-crm.org/extensions/crmsci/",
        "files": [("CRMsci_v3.2.rdf",
                   "https://cidoc-crm.org/extensions/crmsci/rdfs/3.2/CRMsci_v3.2.rdf",
                   "main")],
    },
    "crmdig": {
        "name": "CRMdig",
        "namespace": "http://www.cidoc-crm.org/extensions/crmdig/",
        "files": [("CRMdig_v5.0.rdf",
                   "https://www.cidoc-crm.org/extensions/crmdig/rdfs/5.0/CRMdig_v5.0.rdf",
                   "main")],
    },
    "crminf": {
        "name": "CRMinf",
        "namespace": "http://www.cidoc-crm.org/extensions/crminf/",
        "files": [("CRMinf_v1.2.1.rdf",
                   "https://cidoc-crm.org/extensions/crminf/rdfs/1.2.1/CRMinf_v1.2.1.rdf",
                   "main")],
    },
    "crmgeo": {
        "name": "CRMgeo",
        "namespace": "http://www.cidoc-crm.org/extensions/crmgeo/",
        # served at the namespace itself (content negotiation, RDF/XML)
        "files": [("CRMgeo_v2.0.1.rdf",
                   "https://cidoc-crm.org/extensions/crmgeo/", "main")],
    },
    # MICRO-PT75 (E.D., 19 Dec 2026: «tutte le classi e proprietà HDT-O devono
    # stare dentro s3Dgraphy, come avviene per tutto il CIDOC»). The official
    # RDFS of HDT-O 1.1, FORTH-ICS, from the ECHOES-ECCCH repository of the
    # ontology. MICRO-PT77 (E.D., 19 Dec 2026, «concordo con tutte le
    # proposte»): pinned to the repository's HEAD 9f30508 (18 Dec 2026), which
    # moves the same terms — triple for triple — from FORTH's
    # http://isl.ics.forth.gr/ontology/echoes/ (commit e59aeaa, written by the
    # library until 1.6.0.dev202) to http://ontology.culturalheritagecloud.eu/hdto/.
    # The old namespace is an ALIAS read only (`aliases`): a file written with
    # it opens, and is written back with the new one.
    "hdto": {
        "name": "HDT-O",
        "namespace": "http://ontology.culturalheritagecloud.eu/hdto/",
        "aliases": ["http://isl.ics.forth.gr/ontology/echoes/"],
        "retrieved": "2026-12-19",
        "files": [("HDT_v1.1.rdf",
                   "https://raw.githubusercontent.com/ECHOES-ECCCH/"
                   "HDTO-Heritage-Digital-Twin-Ontology/"
                   "9f30508a3e5d32cc4423123213dde98936c66353/rdfs/HDT_v1.1.rdf",
                   "main")],
        "commit": "9f30508a3e5d32cc4423123213dde98936c66353",
        "commit_date": "2026-12-18",
        "previous": {
            "commit": "e59aeaa74bcb2d6f976f5b3dfeb660d3ea018f86",
            "namespace": "http://isl.ics.forth.gr/ontology/echoes/",
            "sha256": "f7be00fa491502fda92b2ba86d828463b52b40c58fe3cc9865f19e0e85adfce7",
            "note": ("Same classes, properties and axioms (529 triples each, compared "
                     "with the namespace masked); only the namespace and the "
                     "owl:versionInfo sentence differ. Written by s3Dgraphy until "
                     "1.6.0.dev202; read as an alias since MICRO-PT77."),
        },
    },
    # MICRO-PT77 (E.D., 19 Dec 2026, «concordo»: DLN as another family). The
    # Narrative Ontology of dlnarratives.eu (ISTI-CNR: C. Meghini, V. Bartalesi,
    # D. Metilli, E. Lenzi, N. Pratelli), the ontology HDT-O 1.1 points at for
    # the range of HP2 has story (dln:Narrative) and the ends of HP4 narrates
    # (dln:Narration → dln:Narrative). Its OWL has no owl:versionInfo: the
    # version (2.0) and the date (09/10/2024) are read off the ontology's
    # official page and declared here. It writes its CIDOC superclasses in the
    # Erlangen CRM namespace: `equivalent_namespaces` compacts them as crm:.
    "dln": {
        "name": "Narrative Ontology (DLN)",
        "namespace": "https://dlnarratives.eu/ontology#",
        "retrieved": "2026-12-19",
        "files": [("narrative-ontology_v2.0.owl",
                   "https://dlnarratives.eu/ontology/narrative-ontology.owl",
                   "main")],
        "version": "2.0",
        "version_source": ("https://dlnarratives.eu/ontology/ (the ontology's page: "
                           "«Current version: 2.0», «Date: 09/10/2024»; the OWL "
                           "file, Last-Modified 9 Oct 2024, declares no "
                           "owl:versionInfo)"),
        "equivalent_namespaces": {
            "http://erlangen-crm.org/current/": "http://www.cidoc-crm.org/cidoc-crm/",
        },
    },
}

#: namespace → prefix, for writing other ontologies' terms compactly
PREFIXES = {spec["namespace"]: key for key, spec in SOURCES.items()}

#: an old namespace still READ (never written) → the namespace that replaced it
#: (MICRO-PT77: HDT-O's FORTH namespace → ontology.culturalheritagecloud.eu)
NAMESPACE_ALIASES = {old: spec["namespace"] for spec in SOURCES.values()
                     for old in spec.get("aliases") or ()}


#: a namespace an ontology of the registry writes another one's terms in (DLN
#: writes CIDOC in the Erlangen CRM namespace) → the namespace of the registry
EQUIVALENT_NAMESPACES = {old: new for spec in SOURCES.values()
                         for old, new in (spec.get("equivalent_namespaces") or {}).items()}


def canonical_iri(iri: str) -> str:
    """*iri* with an aliased (or equivalent) namespace replaced by the one the
    registry writes."""
    for old, new in list(NAMESPACE_ALIASES.items()) + list(EQUIVALENT_NAMESPACES.items()):
        if iri.startswith(old):
            return new + iri[len(old):]
    return iri

_GENERATED_NOTE = (
    "by `python -m s3dgraphy.tools.cidoc_registry` from the official RDFS in "
    "JSON_config/ontologies/ — DO NOT hand-edit. To adopt a new release, "
    "replace the RDFS file, update SOURCES in the tool and regenerate."
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compact(iri: str) -> str:
    """``crm:E22_Human-Made_Object`` for a family IRI, the IRI otherwise. An
    IRI in an aliased namespace compacts as its replacement (MICRO-PT77)."""
    iri = canonical_iri(iri)
    for ns, prefix in PREFIXES.items():
        if iri.startswith(ns):
            return f"{prefix}:{iri[len(ns):]}"
    return iri


def version_number(info: Optional[str]) -> Optional[str]:
    """``7.1.3`` from «RDFs Implementation (February 2024) of CIDOC-CRM 7.1.3»:
    the first dotted number of the sentence."""
    import re
    if not info:
        return None
    numbers = re.findall(r"(?<![\d.])(\d+(?:\.\d+)+)(?![\d.])", info)
    # «CRMarchaeo 2.1.1 (April, 2024) including references to CIDOC-CRM
    # 7.1.2»: the release is the FIRST dotted number; the ones after it are
    # the ontologies it refers to (the trunk's date has no dots)
    return numbers[0] if numbers else None


def code_of(local: str) -> str:
    """``E22`` from ``E22_Human-Made_Object``, ``P46i`` from ``P46i_forms…``,
    ``P102.1`` from ``P102.1_has_type``."""
    return local.split("_", 1)[0]


def _english(graph, subject, predicate) -> Optional[str]:
    """The English literal (or the untagged one when there is no English)."""
    found = None
    for obj in graph.objects(subject, predicate):
        lang = getattr(obj, "language", None)
        if lang == "en":
            return str(obj).strip()
        if lang is None and found is None:
            found = str(obj).strip()
    return found


def _sorted_compact(values) -> List[str]:
    return sorted({compact(str(v)) for v in values}, key=_term_sort_key)


def _term_sort_key(term: str):
    """``crm:E2`` before ``crm:E10``: letters, then the number, then the rest."""
    local = term.split(":", 1)[-1]
    code = code_of(local)
    head = ""
    for ch in code:
        if ch.isalpha():
            head += ch
        else:
            break
    rest = code[len(head):]
    digits = ""
    for ch in rest:
        if ch.isdigit():
            digits += ch
        else:
            break
    return (term.split(":", 1)[0] if ":" in term else "~", head,
            int(digits) if digits else -1, term)


def build_ontology(key: str) -> Dict[str, Any]:
    """The registry document of one ontology, from its packaged RDFS files."""
    import rdflib
    from rdflib.namespace import OWL, RDF, RDFS

    spec = SOURCES[key]
    namespace = spec["namespace"]
    classes: Dict[str, Dict[str, Any]] = {}
    properties: Dict[str, Dict[str, Any]] = {}
    sources: List[Dict[str, Any]] = []
    version_info = None
    supplement_super: Dict[str, List[str]] = {}

    for filename, url, role in spec["files"]:
        path = ONTOLOGY_DIR / filename
        graph = rdflib.Graph()
        graph.parse(str(path), format="xml")
        # an OWL whose xml:base is OWL's own (DLN) declares nothing about itself
        infos = sorted(str(o).strip() for o in graph.objects(None, OWL.versionInfo))
        if role == "main":
            version_info = infos[0] if infos else None
        sources.append({
            "file": f"ontologies/{filename}",
            "url": url,
            "role": role,
            "owl_versionInfo": infos[0] if infos else None,
            "retrieved": spec.get("retrieved", RETRIEVED),
            "sha256": sha256(path),
        })
        if role == "supplement":
            # the subPropertyOf relations the release keeps OUT of its main
            # RDFS (OWL-DL inconsistency): recorded apart, never merged
            for s, o in graph.subject_objects(RDFS.subPropertyOf):
                if str(s).startswith(namespace):
                    supplement_super.setdefault(str(s)[len(namespace):], []).append(compact(str(o)))
            continue
        class_iris = (set(graph.subjects(RDF.type, RDFS.Class))
                      | set(graph.subjects(RDF.type, OWL.Class)))
        prop_iris = (set(graph.subjects(RDF.type, RDF.Property))
                     | set(graph.subjects(RDF.type, OWL.ObjectProperty))
                     | set(graph.subjects(RDF.type, OWL.DatatypeProperty)))
        for iri in class_iris:
            text = str(iri)
            if not isinstance(iri, rdflib.URIRef) or not text.startswith(namespace):
                continue
            local = text[len(namespace):]
            classes[local] = {
                "iri": text,
                "code": code_of(local),
                "label": _english(graph, iri, RDFS.label) or local,
                "superclasses": _sorted_compact(graph.objects(iri, RDFS.subClassOf)),
                "scope_note": _english(graph, iri, RDFS.comment) or "",
                "file": filename,
            }
        for iri in prop_iris:
            text = str(iri)
            if not isinstance(iri, rdflib.URIRef) or not text.startswith(namespace):
                continue
            local = text[len(namespace):]
            inverse = sorted({compact(str(o)) for o in graph.objects(iri, OWL.inverseOf)}
                             | {compact(str(s)) for s in graph.subjects(OWL.inverseOf, iri)})
            properties[local] = {
                "iri": text,
                "code": code_of(local),
                "label": _english(graph, iri, RDFS.label) or local,
                "domain": _sorted_compact(graph.objects(iri, RDFS.domain)),
                "range": _sorted_compact(graph.objects(iri, RDFS.range)),
                "inverse": inverse[0] if len(inverse) == 1 else (inverse or None),
                "superproperties": _sorted_compact(graph.objects(iri, RDFS.subPropertyOf)),
                "scope_note": _english(graph, iri, RDFS.comment) or "",
                "file": filename,
            }
    for local, supers in supplement_super.items():
        if local in properties:
            properties[local]["superproperties_supplement"] = sorted(set(supers))

    def ordered(block):
        return {k: block[k] for k in sorted(block, key=lambda k: _term_sort_key(f"{key}:{k}"))}

    return {
        "_generated": _GENERATED_NOTE,
        "ontology": spec["name"],
        "prefix": key,
        "namespace": namespace,
        # the release number, READ OFF owl:versionInfo (never off the URL)
        "version": spec.get("version") or version_number(version_info),
        **({"version_source": spec["version_source"]} if spec.get("version_source") else {}),
        "owl_versionInfo": version_info,
        "sources": sources,
        **({"pending": spec["pending"]} if spec.get("pending") else {}),
        # MICRO-PT77: the commit a repository-pinned source is taken from, the
        # namespaces read as aliases of this one, and the source it replaced
        **({"commit": spec["commit"], "commit_date": spec.get("commit_date")}
           if spec.get("commit") else {}),
        **({"aliases": list(spec["aliases"])} if spec.get("aliases") else {}),
        **({"previous": spec["previous"]} if spec.get("previous") else {}),
        "counts": {"classes": len(classes), "properties": len(properties)},
        "classes": ordered(classes),
        "properties": ordered(properties),
    }


def render(doc: Dict[str, Any]) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def registry_path(key: str) -> Path:
    return REGISTRY_DIR / f"{key}.generated.json"


FAMILIES_PATH = REGISTRY_DIR / "families.json"


def load_families() -> List[Dict[str, Any]]:
    """The declared families (``cidoc_registry/families.json``, hand-authored)."""
    return json.loads(FAMILIES_PATH.read_text(encoding="utf-8"))["families"]


def renamed_superclasses() -> Dict[str, str]:
    doc = json.loads(FAMILIES_PATH.read_text(encoding="utf-8"))
    return {k: v for k, v in (doc.get("renamed_superclasses") or {}).items()
            if not k.startswith("_")}


def assign_families(docs: Dict[str, Dict[str, Any]]) -> None:
    """Write ``family`` on every class of every ontology, in place (MICRO-PT65).

    A class takes the family of its NEAREST ancestor — itself included — that a
    family names as an anchor, walking the superclasses of the WHOLE family (an
    A8 of CRMarchaeo reaches crm:E26 through CRMsci's S20); at the same distance
    the order of ``families.json`` decides. A class no anchor reaches (none
    should: E1 is the last anchor) gets ``entity``."""
    families = load_families()
    rank: Dict[str, int] = {}
    family_of_anchor: Dict[str, str] = {}
    for i, fam in enumerate(families):
        for anchor in fam["anchors"]:
            rank[anchor] = i
            family_of_anchor[anchor] = fam["id"]
    renamed = renamed_superclasses()
    supers: Dict[str, List[str]] = {}
    for key, doc in docs.items():
        for local, entry in doc["classes"].items():
            supers[f"{key}:{local}"] = [renamed.get(c, c)
                                        for c in entry.get("superclasses") or ()]
    for key, doc in docs.items():
        for local, entry in doc["classes"].items():
            start = f"{key}:{local}"
            level, seen, chosen = [start], {start}, None
            while level and chosen is None:
                hits = [c for c in level if c in rank]
                if hits:
                    chosen = family_of_anchor[min(hits, key=lambda c: rank[c])]
                    break
                nxt = []
                for c in level:
                    for p in supers.get(c, ()):
                        if p not in seen:
                            seen.add(p)
                            nxt.append(p)
                level = nxt
            entry["family"] = chosen or "entity"


def build_all() -> Dict[str, Dict[str, Any]]:
    docs = {key: build_ontology(key) for key in SOURCES}
    assign_families(docs)
    return docs


def sync(check_only: bool = False) -> int:
    """Write (or, with ``check_only``, compare) every ontology's registry.
    Returns the number of files that differ."""
    stale = 0
    docs = build_all()
    for key in SOURCES:
        text = render(docs[key])
        path = registry_path(key)
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == text:
            continue
        stale += 1
        if check_only:
            print(f"STALE: {path.name} differs from what the RDFS give", file=sys.stderr)
        else:
            REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            print(f"wrote {path.name}")
    return stale


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true",
                        help="compare only; exit 1 when a registry file is stale")
    args = parser.parse_args(argv)
    stale = sync(check_only=args.check)
    sys.exit(1 if (args.check and stale) else 0)


if __name__ == "__main__":
    main()
