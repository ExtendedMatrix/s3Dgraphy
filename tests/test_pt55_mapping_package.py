"""MICRO-PT55 (E.D., 12 Dec 2026) · the mapper: a package of records and the
fifth role of a field, the linked entity.

1. **a package** — one mapping, several ``record_path`` (``records``), and the
   links between them (``record_links``, by position in the tree or by key).
   One import makes every record and every link. A mapping with no
   ``records`` reads exactly as before;
2. **a linked entity** — a field makes (or finds by name, in the same graph and
   of the same type) a node of the class it names and links the record to it;
   a list in one value («stone, wood») is one node per item with the declared
   separator; an empty value makes nothing; an edge the datamodel does not
   allow falls to ``generic_connection``, said.
"""
from __future__ import annotations

import collections

import pytest

from s3dgraphy.mappings import authoring as A
from s3dgraphy.nodes.base_node import Node
from s3dgraphy.nodes.cidoc_entity_node import CidocEntityNode
from s3dgraphy.nodes.group_node import LocationNodeGroup
from s3dgraphy.nodes.license_node import LicenseNode

XML = """<?xml version="1.0" encoding="UTF-8"?>
<catalogue>
  <Collection><Title>Survey 2025</Title><Rights>CC-BY</Rights></Collection>
  <Object>
    <Name>Church of St John</Name>
    <Record><ID>OBJ-1</ID><rights>CC-BY</rights></Record>
    <Material>stone, wood</Material>
    <Place>Kalopanagiotis</Place>
    <Status></Status>
  </Object>
  <Object>
    <Name>Chapel</Name>
    <Record><ID>OBJ-2</ID></Record>
    <Material>wood</Material>
    <Place></Place>
  </Object>
  <Resource>
    <ID>OBJ-2</ID>
    <PDF><Code>R-9</Code><Place>Kalopanagiotis</Place></PDF>
  </Resource>
</catalogue>
"""


def _col(path, **kw):
    out = {"source_path": path}
    out.update(kw)
    return out


def _package():
    return {
        "name": "pt55", "version": "1.0",
        "source_settings": {"format_type": "xml"},
        "records": [
            {"key": "collection", "record_path": "/catalogue/Collection",
             "column_mappings": {
                 "Title": _col("Title", is_id=True, cidoc="hdto:HC13_Project"),
                 "Rights": _col("Rights", is_linked_entity=True, cidoc="E30 Right",
                                link_cidoc="P104_is_subject_to")}},
            {"key": "object", "record_path": "/catalogue/Object",
             "column_mappings": {
                 "Name": _col("Name", is_id=True, cidoc="hdto:HC1_Heritage_Entity"),
                 "Record/ID": _col("Record/ID", property_name="identifier"),
                 "Record/rights": _col("Record/rights", is_linked_entity=True,
                                       cidoc="E30 Right", link_cidoc="P104_is_subject_to"),
                 "Material": _col("Material", is_linked_entity=True, cidoc="E57 Material",
                                  link_cidoc="P45_consists_of", separator=","),
                 "Place": _col("Place", is_linked_entity=True, cidoc="E53 Place",
                               link_cidoc="P53_has_former_or_current_location"),
                 "Status": _col("Status", is_linked_entity=True, cidoc="E55 Type")}},
            {"key": "pdf", "record_path": "/catalogue/Resource/PDF",
             "column_mappings": {
                 "Code": _col("Code", is_id=True, cidoc="crmdig:D1_Digital_Object"),
                 "Place": _col("Place", is_linked_entity=True, cidoc="E53 Place",
                               link_cidoc="P53_has_former_or_current_location")}},
        ],
        "record_links": [
            {"source": "object", "target": "collection", "by": "tree",
             "cidoc": "P46i_forms_part_of"},
            {"source": "pdf", "target": "object", "by": "key",
             "source_field": "../ID", "target_field": "Record/ID",
             "cidoc": "P138_represents"},
        ],
    }


@pytest.fixture()
def source(tmp_path):
    path = tmp_path / "catalogue.xml"
    path.write_text(XML, encoding="utf-8")
    return str(path)


def _named(graph, cls, name):
    return [n for n in graph.nodes if type(n) is cls and n.name == name]


def _edges(graph, src, tgt):
    return [e.edge_type for e in graph.edges
            if e.edge_source == src.node_id and e.edge_target == tgt.node_id]


# ── 1 · the package ─────────────────────────────────────────────────────────

def test_a_package_validates_and_imports_once(source):
    package = _package()
    assert A.is_package(package)
    verdict = A.validate_mapping(package)
    assert verdict["ok"], verdict["errors"]
    r = A.apply_mapping(package, source, mode="bake")
    assert r["ok"], r["errors"]
    assert r["records"] == {"collection": 1, "object": 2, "pdf": 1}
    assert r["rows"] == 4
    assert r["links_added"] == 3                    # two objects → collection, pdf → chapel
    g = r["graph"]
    kinds = collections.Counter(type(n).__name__ for n in g.nodes)
    assert kinds["HeritageEntityNode"] == 2 and kinds["ProjectNode"] == 1
    assert kinds["ResourceFileNode"] == 1


def test_a_link_by_tree_reaches_the_record_closest_in_the_document(source):
    g = A.apply_mapping(_package(), source, mode="bake")["graph"]
    project = next(n for n in g.nodes if type(n).__name__ == "ProjectNode")
    for name in ("Church of St John", "Chapel"):
        obj = next(n for n in g.nodes if n.name == name)
        assert _edges(g, obj, project) == ["generic_connection"]


def test_a_link_by_key_may_climb_to_the_container(source):
    g = A.apply_mapping(_package(), source, mode="bake")["graph"]
    pdf = next(n for n in g.nodes if n.name == "R-9")
    chapel = next(n for n in g.nodes if n.name == "Chapel")
    church = next(n for n in g.nodes if n.name == "Church of St John")
    # MICRO-PT75: a file may be an E36 Visual Item by its media role (nodes
    # 1.6.81), so at type level the datamodel admits P138 from a file: the link
    # keeps the property it asks for (it was generic_connection till PT74)
    assert _edges(g, pdf, chapel) == ["crm:P138_represents"]
    assert _edges(g, pdf, church) == []


def test_an_edge_the_datamodel_refuses_is_said_not_silent():
    verdict = A.validate_mapping(_package())
    said = [w for w in verdict["warnings"] if "record_links[0]" in w]
    assert said and "generic_connection" in said[0] and "P46i_forms_part_of" in said[0]


def test_a_package_is_checked_as_a_package():
    bad = _package()
    bad["records"][2]["key"] = "object"
    bad["record_links"].append({"source": "object", "target": "nowhere"})
    bad["record_links"].append({"source": "pdf", "target": "object", "by": "key"})
    bad["record_links"].append({"source": "pdf", "target": "object", "by": "sideways"})
    errors = A.validate_mapping(bad)["errors"]
    assert any("used twice" in e for e in errors)
    assert any("'nowhere' is not a record" in e for e in errors)
    assert any("needs source_field and target_field" in e for e in errors)
    assert any("'sideways'" in e for e in errors)
    table = _package()
    table["source_settings"] = {"format_type": "csv"}
    assert any("reads an XML" in e for e in A.validate_mapping(table)["errors"])


def test_a_record_error_names_its_record():
    bad = _package()
    bad["records"][1]["column_mappings"]["Name"].pop("is_id")
    errors = A.validate_mapping(bad)["errors"]
    assert any(e.startswith("records[object]: no column carries is_id") for e in errors)


def test_normalising_a_package_resolves_every_record():
    norm = A.normalize_mapping(_package())
    obj = norm["records"][1]["column_mappings"]
    assert obj["Name"]["node_type"] == "HeritageEntityNode"
    assert obj["Place"]["node_type"] == "LocationNodeGroup"
    assert obj["Material"].get("cidoc_direct") is True
    assert A.record_mapping(norm, norm["records"][1])["source_settings"]["record_path"] \
        == "/catalogue/Object"


def test_a_one_record_mapping_is_not_a_package_and_reads_as_before(source):
    one = A.record_mapping(_package(), _package()["records"][1])
    assert not A.is_package(one)
    r = A.apply_mapping(one, source, mode="bake")
    assert r["ok"] and "records" not in r and "links_added" not in r
    assert r["rows"] == 2


# ── 2 · the linked entity ───────────────────────────────────────────────────

def test_a_list_is_one_node_per_item_and_a_name_is_found_again(source):
    g = A.apply_mapping(_package(), source, mode="bake")["graph"]
    stone, wood = _named(g, CidocEntityNode, "stone"), _named(g, CidocEntityNode, "wood")  # PT65: E57, the class carried
    assert len(stone) == 1 and len(wood) == 1       # «wood» in two records: one node
    church = next(n for n in g.nodes if n.name == "Church of St John")
    chapel = next(n for n in g.nodes if n.name == "Chapel")
    assert _edges(g, church, stone[0]) == ["generic_connection"]
    assert _edges(g, church, wood[0]) == ["generic_connection"]
    assert _edges(g, chapel, wood[0]) == ["generic_connection"]


def test_a_place_is_a_toponym_found_across_records(source):
    g = A.apply_mapping(_package(), source, mode="bake")["graph"]
    places = _named(g, LocationNodeGroup, "Kalopanagiotis")
    assert len(places) == 1 and places[0].kind == "toponym"
    pdf = next(n for n in g.nodes if n.name == "R-9")
    assert _edges(g, pdf, places[0]) == ["generic_connection"]


def test_an_allowed_edge_is_the_one_the_property_names(source):
    g = A.apply_mapping(_package(), source, mode="bake")["graph"]
    licences = _named(g, LicenseNode, "CC-BY")
    assert len(licences) == 1                       # the collection's and the object's
    project = next(n for n in g.nodes if type(n).__name__ == "ProjectNode")
    church = next(n for n in g.nodes if n.name == "Church of St John")
    assert _edges(g, project, licences[0]) == ["has_license"]
    assert _edges(g, church, licences[0]) == ["has_license"]


def test_empty_values_make_no_node(source):
    g = A.apply_mapping(_package(), source, mode="bake")["graph"]
    assert not [n for n in g.nodes if n.name in ("", None)]
    chapel = next(n for n in g.nodes if n.name == "Chapel")
    places = [e for e in g.edges if e.edge_source == chapel.node_id
              and isinstance(g.find_node_by_id(e.edge_target), LocationNodeGroup)]
    assert places == []
    # Status is empty everywhere: no E55 node at all
    assert not any(type(n) is Node and n.name == "Restored" for n in g.nodes)


def test_a_linked_entity_is_never_also_a_property(source):
    g = A.apply_mapping(_package(), source, mode="bake")["graph"]
    props = [n for n in g.nodes if type(n).__name__ == "PropertyNode"]
    assert {p.name for p in props} == {"Record/ID"}


def test_the_role_cannot_be_two_roles_and_a_separator_is_text():
    bad = _package()
    cols = bad["records"][1]["column_mappings"]
    cols["Material"]["property_name"] = "material"
    cols["Place"]["separator"] = ""
    errors = A.validate_mapping(bad)["errors"]
    assert any("'Material': a linked entity is a node of its own" in e for e in errors)
    assert any("'Place': separator" in e for e in errors)


def test_a_linked_entity_reads_a_table_too(tmp_path):
    csv = tmp_path / "t.csv"
    csv.write_text("id,material\nUS1,stone; brick\nUS2,brick\n", encoding="utf-8")
    mapping = {"name": "t", "source_settings": {"format_type": "csv"},
               "column_mappings": {
                   "id": {"is_id": True, "cidoc": "A2 Stratigraphic Volume Unit"},
                   "material": {"is_linked_entity": True, "cidoc": "E57 Material",
                                "separator": ";"}}}
    r = A.apply_mapping(mapping, str(csv), mode="bake")
    assert r["ok"], r["errors"]
    names = sorted(n.name for n in r["graph"].nodes if type(n) is CidocEntityNode
                   and n.node_type == "crm:E57_Material")   # PT65
    assert names == ["brick", "stone"]


def test_a_linked_entity_is_never_the_record_itself(tmp_path):
    # Derynia (MICRO-PT55): a decoration named «Gilding» whose type is «Gilding»
    # — two generic nodes, never the record linked to itself
    xml = tmp_path / "d.xml"
    xml.write_text("<root><Decoration><Position>Gilding</Position><Type>Gilding</Type>"
                   "</Decoration></root>", encoding="utf-8")
    mapping = {"name": "d", "source_settings": {"format_type": "xml", "record_path": "/root/Decoration"},
               "column_mappings": {
                   "Position": {"source_path": "Position", "is_id": True, "cidoc": "E26 Physical Feature"},
                   "Type": {"source_path": "Type", "is_linked_entity": True, "cidoc": "E55 Type"}}}
    r = A.apply_mapping(mapping, str(xml), mode="bake")
    g = r["graph"]
    assert len([n for n in g.nodes if n.name == "Gilding"]) == 2
    assert not [e for e in g.edges if e.edge_source == e.edge_target]
    # PT65: the record (E26 → a natural work) and the type (a CIDOC entity E55)
    # are of two classes, so the entity is never looked for among the records
    assert {type(n).__name__ for n in g.nodes if n.name == "Gilding"} == \
        {"FunctionalUnitNodeGroup", "CidocEntityNode"}
