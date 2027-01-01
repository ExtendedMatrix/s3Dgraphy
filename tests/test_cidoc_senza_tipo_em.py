"""MICRO «un valore mappato su una classe CIDOC senza tipo EM» (E.D., 24 Dec 2026).

The mapping file is the mechanism: nothing enters the graph unless the file
names it. This says WHERE what the file maps onto a CIDOC class or property
with no EM type lands:

1. a VALUE (identifier, text, measure, term) is a PropertyNode of a quale that
   declares its CIDOC reading; a quale that does not exist, or a column that
   says a CIDOC reading its quale does not, is refused by the contract with a
   sentence naming the column and the target;
2. an ENTITY is a node of its family that carries its precise CIDOC class
   (CidocEntityNode, node_type = the class of the registry; a person is an
   AuthorNode), one node per value; a column that would make an entity with
   no class — the old anonymous branch, now an E1 — is refused, and the
   importer never makes one;
3. the RDF projection is not a place for data: what the projection writes, the
   em.json carries.
"""

import collections
import csv
import json
import sys
from pathlib import Path

import pytest

from s3dgraphy.mappings import authoring as A
from s3dgraphy.mappings import contract
from s3dgraphy.nodes import CidocEntityNode
from s3dgraphy.nodes.author_node import AuthorNode


def _mapping(columns):
    return {"name": "cste", "source_settings": {"format_type": "csv"},
            "stratigraphic_type": "US",
            "column_mappings": {"us": {"is_id": True, "node_type": "US"}, **columns}}


def _errors(column):
    return contract.check_targets(_mapping({"col_x": column}))


# ── 1 · values are properties of a quale that declares its CIDOC ────────────

def test_a_value_with_a_cidoc_property_and_no_quale_is_refused():
    errors = _errors({"cidoc_property": "crm:P1_is_identified_by"})
    assert len(errors) == 1, errors
    e = errors[0]
    assert e.startswith("column 'col_x': ")
    assert "crm:P1_is_identified_by" in e and "quale" in e and "propose" in e


def test_an_unknown_quale_says_it_must_be_proposed():
    errors = _errors({"property_name": "identifier",
                      "cidoc_property": "crm:P1_is_identified_by"})
    assert len(errors) == 1, errors
    assert "property_name 'identifier' is not a quale" in errors[0]
    assert "propose" in errors[0] and "pull request" in errors[0]


def test_a_plain_column_naming_a_class_without_em_type_is_refused():
    # today it became a PropertyNode named after the column: neither a quale
    # nor the entity the validator announced
    errors = _errors({"cidoc": "crm:E42_Identifier"})
    assert len(errors) == 1, errors
    assert "crm:E42_Identifier" in errors[0] and "is_linked_entity" in errors[0] \
        and "property_name" in errors[0]


def test_the_quale_s_own_cidoc_reading_is_the_one_the_column_may_say():
    # inventory_number: an E42 Identifier the unit holds by P48 (qualia 1.6.29)
    good = {"property_name": "inventory_number",
            "cidoc_property": "crm:P48_has_preferred_identifier",
            "cidoc": "crm:E42_Identifier"}
    assert _errors(good) == []
    other_property = dict(good, cidoc_property="crm:P1_is_identified_by")
    errors = _errors(other_property)
    assert len(errors) == 1 and "inventory_number" in errors[0] \
        and "crm:P48_has_preferred_identifier" in errors[0], errors
    other_class = dict(good, cidoc="crm:E55_Type")
    errors = _errors(other_class)
    assert len(errors) == 1 and "E42_Identifier" in errors[0], errors


def test_a_quale_that_declares_no_unit_property_cannot_take_one_from_the_file():
    # conservation_state declares its class (E3) but no property by which the
    # unit holds it (it travels by has_property → em:hasQualia): the column's
    # cidoc_property would live in the file only
    errors = _errors({"property_name": "conservation_state",
                      "cidoc_property": "crm:P44_has_condition"})
    assert len(errors) == 1 and "conservation_state" in errors[0] \
        and "propose" in errors[0], errors


def test_a_quale_with_no_cidoc_class_cannot_carry_a_cidoc_reading():
    errors = _errors({"property_name": "origin_type", "cidoc": "crm:E55_Type"})
    assert len(errors) == 1 and "origin_type" in errors[0] and "CIDOC" in errors[0], errors


# ── 2 · entities are family nodes with their class; no anonymous node ──────

@pytest.mark.parametrize("column", [
    {"is_linked_entity": True},
    {"is_linked_entity": True, "cidoc_direct": True},
])
def test_a_linked_entity_without_a_class_is_refused(column):
    errors = _errors(column)
    assert len(errors) == 1, errors
    assert errors[0].startswith("column 'col_x': ") and "class" in errors[0]
    verdict = A.validate_mapping(_mapping({"col_x": column}))
    assert not verdict["ok"] and any("col_x" in e for e in verdict["errors"])


def test_an_id_column_marked_direct_without_a_class_is_refused():
    m = {"name": "cste", "source_settings": {"format_type": "csv"},
         "column_mappings": {"us": {"is_id": True, "cidoc_direct": True}}}
    assert any("column 'us'" in e and "class" in e for e in contract.check_targets(m))
    assert not A.validate_mapping(m)["ok"]


def test_an_unknown_class_is_an_error_of_the_mapping_not_an_e1():
    m = _mapping({"col_x": {"is_linked_entity": True, "cidoc": "crm:E999_Nothing"}})
    verdict = A.validate_mapping(m)
    assert not verdict["ok"]
    assert any("crm:E999_Nothing" in e for e in verdict["errors"])
    assert not any("E1_CRM_Entity" in w for w in verdict["warnings"] + verdict["errors"])


def _csv(tmp_path, header, rows):
    path = tmp_path / "t.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    return path


def test_the_importer_never_makes_an_entity_without_class(tmp_path):
    # the importer read directly, past the door of apply_mapping
    from s3dgraphy.importer.csv_importer import CSVImporter
    path = _csv(tmp_path, ["us", "who"], [("1", "SABAP - Bologna"), ("2", "SABAP - Bologna")])
    m = A.normalize_mapping(_mapping({"who": {"is_linked_entity": True}}))
    imp = CSVImporter(str(path), mapping=m)
    g = imp.parse()
    assert not [n for n in g.nodes if isinstance(n, CidocEntityNode)]
    assert any("who" in w and "class" in w for w in imp.warnings)


def test_a_record_without_class_is_a_refused_row(tmp_path):
    from s3dgraphy.importer.csv_importer import CSVImporter
    path = _csv(tmp_path, ["us"], [("1",)])
    m = A.normalize_mapping({"name": "cste", "source_settings": {"format_type": "csv"},
                             "column_mappings": {"us": {"is_id": True, "cidoc_direct": True}}})
    imp = CSVImporter(str(path), mapping=m)
    g = imp.parse()
    assert not [n for n in g.nodes if isinstance(n, CidocEntityNode)]
    assert any("row skipped" in w and "no node is made without its class" in w
               for w in imp.warnings), imp.warnings


ROWS = [("1", "SA-001", "SABAP - Bologna", "Rossi"),
        ("2", "SA-002", "SABAP - Bologna", "Rossi"),
        ("3", "SA-003", "SABAP per le province di Firenze, Pistoia e Prato", "")]


def test_one_entity_per_value_with_its_class_and_the_declared_edge(tmp_path):
    path = _csv(tmp_path, ["us", "n_cat", "soprintendenza", "responsabile"], ROWS)
    m = _mapping({
        "n_cat": {"property_name": "inventory_number",
                  "cidoc_property": "crm:P48_has_preferred_identifier"},
        "soprintendenza": {"is_linked_entity": True, "cidoc": "crm:E74_Group",
                           "link_cidoc": "crm:P49_has_former_or_current_keeper"},
        "responsabile": {"is_linked_entity": True, "cidoc": "crm:E21_Person"}})
    assert contract.check_targets(m) == []
    r = A.apply_mapping(m, str(path), mode="bake")
    assert r["ok"], r["errors"]
    g = r["graph"]
    groups = [n for n in g.nodes if isinstance(n, CidocEntityNode)]
    assert sorted(n.name for n in groups) == [
        "SABAP - Bologna", "SABAP per le province di Firenze, Pistoia e Prato"]
    assert {n.node_type for n in groups} == {"crm:E74_Group"}
    assert {n.family for n in groups} == {"actor"}
    for n in groups:
        assert not getattr(n, "data", None)                   # the class is the type
    keepers = [e for e in g.edges if e.edge_type == "crm:P49_has_former_or_current_keeper"]
    assert len(keepers) == 3
    # a person is an author: the family exists, it is reused
    authors = [n for n in g.nodes if isinstance(n, AuthorNode) and n.name == "Rossi"]
    assert len(authors) == 1
    # the value is a PropertyNode of the quale
    props = collections.Counter(getattr(n, "property_type", None) for n in g.nodes
                                if type(n).__name__ == "PropertyNode")
    assert props == {"inventory_number": 3}
    # the family glyph is drawn; a draft until 1.6.81, approved by E.D. on
    # 1 Jan 2027 (MICRO-PYA13)
    from s3dgraphy import api
    from importlib.resources import files
    rules = json.loads((files("s3dgraphy") / "JSON_config" / "em_visual_rules.json")
                       .read_text(encoding="utf-8"))
    key = api.cidoc_glyph_key("crm:E74_Group")
    assert key and not rules["2d_glyphs"][key].get("draft")


# ── the measure: no shipped mapping takes the branch ───────────────────────

def test_no_shipped_mapping_takes_the_class_without_em_type_branch():
    taken = []
    for path in contract.package_mappings():
        mapping = json.loads(Path(path).read_text(encoding="utf-8"))
        if A.is_package(mapping):
            blocks = [r.get("column_mappings") or {} for r in mapping.get("records") or []]
        else:
            blocks = [A.normalize_mapping(mapping).get("column_mappings") or {}]
        for block in blocks:
            for name, col in block.items():
                if not isinstance(col, dict):
                    continue
                if col.get("cidoc_direct") or col.get("cidoc_property") \
                        or (col.get("is_linked_entity") and not col.get("node_type")):
                    taken.append((Path(path).name, name))
    assert taken == []


# ── 3 · the projection is not a place for data ─────────────────────────────

def test_what_the_projection_writes_the_emjson_carries(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from rdflib.compare import graph_diff, to_isomorphic
    from s3dgraphy import api
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    sys.path.insert(0, str(Path(__file__).parent))
    import test_pt65_tutto_cidoc as T
    path = _csv(tmp_path, ["us", "n_catalogo_interno", "n_catalogo_internazionale",
                           "soprintendenza", "componenti_organici", "metodo_di_scavo"], T.ROWS)
    r = A.apply_mapping(json.loads(json.dumps(T.MAPPING)), str(path), mode="bake")
    assert r["ok"], r["errors"]
    g = r["graph"]
    base = "http://example.org/cste/"
    before = rdflib.Graph().parse(data=api.project_ttl(g, base_uri=base), format="turtle")
    g2, _ = api.load_emjson(json.loads(json.dumps(build_emjson(g))))
    after = rdflib.Graph().parse(data=api.project_ttl(g2, base_uri=base), format="turtle")
    _, only_before, only_after = graph_diff(to_isomorphic(before), to_isomorphic(after))
    assert len(only_before) == 0 and len(only_after) == 0
