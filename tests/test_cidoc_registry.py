"""The CIDOC-family registry (SESSIONE registro CIDOC, 18 Dec 2026).

Registry-complete, node-lean: every class and property of the family, generated
from the official RDFS that travel in the package, never by hand; and every IRI
the datamodels, em.ttl and the exporter cite must be one the RDFS declare.
"""

import hashlib
import json
import re
from pathlib import Path

import pytest

from s3dgraphy import cidoc_registry as cr
from s3dgraphy.tools import cidoc_registry as gen

CONFIG = Path(gen.__file__).resolve().parent.parent / "JSON_config"

#: The IRIs the datamodels write today that no official release declares,
#: measured on 18 Dec 2026 and NOT corrected here (the session lists them;
#: repairing a datamodel is a bump of its own). The test fails when a new dead
#: IRI appears AND when one of these is repaired — then strike it off.
KNOWN_DEAD: set = set()
# Struck off on 18 Dec 2026 (MICRO-PT65, node datamodel 1.6.78):
#   HorizonNode crmgeo:SP10_Declarative_Time-Span → crmgeo:SP10_DeclarativeTime-Span
#   NegativeTopographicUnitNode crmsci:S4_Observation → crmsci:S4_Single_Observation


# ── the sources ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("prefix", list(gen.SOURCES))
def test_every_source_file_is_packaged_with_its_checksum(prefix):
    doc = json.loads(gen.registry_path(prefix).read_text(encoding="utf-8"))
    assert "DO NOT hand-edit" in doc["_generated"]
    assert [s["file"] for s in doc["sources"]] == \
        [f"ontologies/{f}" for f, _u, _r in gen.SOURCES[prefix]["files"]]
    for source in doc["sources"]:
        path = CONFIG / source["file"]
        assert path.exists(), source["file"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == source["sha256"]
        assert source["url"].startswith("https://")
        # MICRO-PT75: HDT-O 1.1 was retrieved a day after the CIDOC family
        assert source["retrieved"] == gen.SOURCES[prefix].get("retrieved", gen.RETRIEVED)


def test_the_version_is_read_off_owl_versionInfo():
    seen = {p: (h["version"], h["owl_versionInfo"]) for p, h in cr.ontologies().items()}
    assert {p: v for p, (v, _i) in seen.items()} == {
        "crm": "7.1.3", "crmarchaeo": "2.1.1", "crmsci": "3.2",
        "crmdig": "5.0", "crminf": "1.2.1", "crmgeo": "2.0.1",
        "hdto": "1.1",  # MICRO-PT75: the whole HDT-O 1.1
        "dln": "2.0"}   # MICRO-PT77: the Narrative Ontology, version from its page (no versionInfo)
    for prefix, (version, info) in seen.items():
        if info is None:
            # the DLN OWL carries no versionInfo: the version is its page's,
            # and the registry says where it read it (MICRO-PT77)
            assert cr.ontologies()[prefix].get("version_source"), prefix
            continue
        assert version in info


def test_the_registry_is_what_the_rdfs_give():
    pytest.importorskip("rdflib")
    assert gen.sync(check_only=True) == 0, \
        "a registry file differs from its RDFS: python -m s3dgraphy.tools.cidoc_registry"


def test_counts_are_the_official_ones():
    counts = {p: h["counts"] for p, h in cr.ontologies().items()}
    # 76 classes of the 7.1.3 RDFS + 17 property classes (PC) of its companion
    assert counts["crm"] == {"classes": 93, "properties": 331}
    assert counts["crmarchaeo"]["classes"] == 10
    assert counts["crmsci"]["classes"] == 28
    assert counts["crmdig"]["classes"] == 14
    assert counts["crminf"]["classes"] == 14
    assert counts["crmgeo"]["classes"] == 9


# ── the API ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("written", [
    "E22", "E22_Human-Made_Object", "E22 Human-Made Object", "crm:E22_Human-Made_Object",
    "http://www.cidoc-crm.org/cidoc-crm/E22_Human-Made_Object"])
def test_lookup_accepts_every_spelling(written):
    entry = cr.lookup(written)
    assert entry["compact"] == "crm:E22_Human-Made_Object"
    assert entry["kind"] == "class" and entry["label"] == "Human-Made Object"
    assert entry["scope_note"].startswith("Scope note:")
    assert entry["version"] == "7.1.3"


def test_a_code_shared_by_a_compound_class_means_the_plain_one():
    assert cr.resolve("E33") == "crm:E33_Linguistic_Object"
    assert cr.resolve("E33_E41_Linguistic_Appellation") == "crm:E33_E41_Linguistic_Appellation"


def test_a_drifted_name_is_not_rescued_by_its_code():
    assert cr.resolve("crmsci:S4_Observation") is None
    assert cr.resolve("crmsci:S4_Single_Observation") == "crmsci:S4_Single_Observation"


def test_other_ontologies_are_not_this_registry():
    # MICRO-PT75: HDT-O is now a family of the registry (it was «other» till PT74)
    assert cr.resolve("hdto:HC9_Study") == "hdto:HC9_Study"
    assert "hdto" not in cr.OTHER_ONTOLOGIES
    assert cr.resolve("prov:wasDerivedFrom") is None


def test_property_entry_has_domain_range_inverse():
    p = cr.lookup("P46")
    assert p["kind"] == "property"
    assert p["domain"] == ["crm:E18_Physical_Thing"] and p["range"] == ["crm:E18_Physical_Thing"]
    assert p["inverse"] == "crm:P46i_forms_part_of"
    assert cr.lookup("P168")["superproperties_supplement"] == ["crm:P1_is_identified_by"]


def test_superclasses_and_subclasses_cross_the_family():
    assert "crm:E18_Physical_Thing" in cr.superclasses("A8")
    assert "crmarchaeo:A8_Stratigraphic_Unit" in cr.subclasses("E18")
    assert cr.superclasses("A8", transitive=False) == ["crmsci:S20_Rigid_Physical_Feature"]


def test_properties_between_two_classes():
    between = cr.properties_between("A8", "A8")
    assert "crm:P46_is_composed_of" in between
    assert "crmarchaeo:AP11_has_physical_relation_to" in between
    assert "crm:P14_carried_out_by" not in between
    assert "crm:P14_carried_out_by" in cr.properties_between("E7", "E21")


def test_retromap_exact_and_via_subclass():
    a8 = cr.em_types_for("A8 Stratigraphic Unit")
    assert a8["cidoc_direct"] is False and "StratigraphicNode" in a8["em_types"]
    assert any(v["em_type"] == "US" for v in a8["em_types_via_subclass"])
    assert cr.em_types_for("crmsci:S13_Sample")["answer"] == "SampleNode"


def test_a_class_without_em_type_answers_cidoc_direct():
    e57 = cr.em_types_for("E57")
    assert e57 == {"cidoc": "crm:E57_Material", "em_types": [], "em_types_via_subclass": [],
                   "cidoc_direct": True, "answer": cr.CIDOC_DIRECT}
    # E18 has no EM type of its own, its subclasses do: still CIDOC direct
    e18 = cr.em_types_for("E18")
    assert e18["cidoc_direct"] is True and e18["em_types_via_subclass"]


def test_unknown_terms_raise_where_a_class_is_required():
    with pytest.raises(KeyError):
        cr.superclasses("P46")
    with pytest.raises(KeyError):
        cr.em_types_for("E999")


# ── coherence: what the library cites exists ──────────────────────────────

def test_no_new_dead_iri_in_the_datamodels():
    dead = {(r["file"], r["path"], r["value"]) for r in cr.audit_datamodel()
            if r["status"] == "dead"}
    assert dead - KNOWN_DEAD == set(), f"dead CIDOC IRIs: {sorted(dead - KNOWN_DEAD)}"
    assert KNOWN_DEAD - dead == set(), \
        f"repaired, strike them off KNOWN_DEAD: {sorted(KNOWN_DEAD - dead)}"


def test_every_family_iri_in_the_companion_ontologies_exists():
    rdflib = pytest.importorskip("rdflib")
    namespaces = tuple(s["namespace"] for s in gen.SOURCES.values())
    missing = set()
    for name in ("em.ttl", "hdto_extension.ttl"):
        graph = rdflib.Graph()
        graph.parse(str(CONFIG / name), format="turtle")
        for triple in graph:
            for node in triple:
                text = str(node)
                if isinstance(node, rdflib.URIRef) and text.startswith(namespaces) \
                        and text not in namespaces and not cr.exists(text):
                    missing.add((name, text))
    assert not missing, sorted(missing)


def test_every_family_iri_the_exporter_writes_exists():
    text = (CONFIG.parent / "exporter" / "rdf_exporter.py").read_text(encoding="utf-8")
    names = {"CRM": "crm", "CRMARCHAEO": "crmarchaeo", "CRMDIG": "crmdig",
             "CRMGEO": "crmgeo", "CRMINF": "crminf", "CRMSCI": "crmsci"}
    cited = set()
    for var, prefix in names.items():
        cited |= {f"{prefix}:{x}" for x in re.findall(rf"\b{var}\.([A-Za-z]\w*)", text)}
        cited |= {f"{prefix}:{x}" for x in re.findall(rf'\b{var}\[\s*"([^"]+)"\s*\]', text)}
    assert cited, "the exporter cites no CIDOC term: the pattern no longer matches"
    assert not [c for c in sorted(cited) if not cr.exists(c)]
