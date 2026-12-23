"""MICRO-PT67 (18 Dec 2026): what the partner packages needed of the grammar.

The «starc» package of em-profiles (The Cyprus Institute's XML: STARC, Derynia)
found four faults in s3Dgraphy, fixed here and held by these tests on a
minimal XML of our own (never the partner's files):

1. ``repeated`` (mapping grammar 1.3): a linked entity reads EVERY repeated
   sibling of an XML (``<Materials>`` ×3), not only the first;
2. an ID column mapped to E25 (→ UL, normalize_mapping's answer) makes a
   WorkingUnit, not a plain US;
3. a record of a class that requires more than its name (LocationNodeGroup:
   ``kind``) is born, not skipped;
4. the seam (``contract.connector.validate_delta``) knows that a CIDOC entity's
   node_type is its registry class (crm:E39_Actor): an import inside
   ``em.write`` was refused at the seam;
and the registry offers the mappings an installed package declares of ANY kind.
"""
from __future__ import annotations

import json

import pytest

from s3dgraphy import api
from s3dgraphy.graph import Graph

XML = """<?xml version="1.0" encoding="UTF-8"?>
<Root>
  <Object>
    <Name>Test icon</Name>
    <Materials>Lead white</Materials>
    <Materials>Red ochre</Materials>
    <Materials>Lead white</Materials>
    <Decoration><Position>Original layer</Position></Decoration>
  </Object>
  <Place><Name>Test church</Name></Place>
</Root>
"""


def _mapping():
    return {
        "mapping_name": "pt67_min", "description": "minimal", "schema_version": "1.3",
        "_validated_against": {"schema_version": "1.3"},
        "source_settings": {"format_type": "xml"},
        "records": [
            {"key": "object", "record_path": "/Root/Object", "node_type": "HeritageEntityNode",
             "column_mappings": {
                 "Name": {"is_id": True, "cidoc": "hdto:HC1_Heritage_Entity"},
                 "Materials": {"is_linked_entity": True, "repeated": True,
                               "cidoc": "crm:E57_Material", "link_cidoc": "crm:P45_consists_of"}}},
            {"key": "decoration", "record_path": "/Root/Object/Decoration",
             "column_mappings": {"Position": {"is_id": True, "cidoc": "crm:E25_Human-Made_Feature"}}},
            {"key": "place", "record_path": "/Root/Place",
             "column_mappings": {"Name": {"is_id": True, "cidoc": "crm:E53_Place"}}},
        ],
    }


@pytest.fixture
def xml(tmp_path):
    p = tmp_path / "pt67.xml"
    p.write_text(XML, encoding="utf-8")
    return str(p)


def test_repeated_is_part_of_the_grammar_and_checked():
    from s3dgraphy.mappings.authoring import SCHEMA_VERSION, validate_mapping
    assert tuple(map(int, SCHEMA_VERSION.split("."))) >= (1, 3)  # 1.4: PT72; compared as numbers since 1.10 (MICRO-PT102)
    m = _mapping()
    assert validate_mapping(m)["ok"], validate_mapping(m)["errors"]
    m["records"][0]["column_mappings"]["Name"]["repeated"] = True     # not a linked entity
    assert not validate_mapping(m)["ok"]
    m = _mapping()
    m["records"][0]["column_mappings"]["Materials"]["repeated"] = "yes"
    assert not validate_mapping(m)["ok"]


def test_every_repeated_sibling_is_an_entity_once(xml):
    g = Graph(graph_id="pt67")
    api.mapping_apply(_mapping(), xml, graph=g, mode="bake")
    mats = sorted(n.name for n in g.nodes if getattr(n, "node_type", "") == "crm:E57_Material")
    assert mats == ["Lead white", "Red ochre"]


def test_e25_on_the_id_makes_a_working_unit(xml):
    g = Graph(graph_id="pt67")
    api.mapping_apply(_mapping(), xml, graph=g, mode="bake")
    dec = next(n for n in g.nodes if n.name == "Original layer")
    assert dec.node_type == "UL" and type(dec).__name__ == "WorkingUnit"


def test_a_record_that_needs_a_kind_is_born(xml):
    g = Graph(graph_id="pt67")
    api.mapping_apply(_mapping(), xml, graph=g, mode="bake")
    assert any(n.name == "Test church" and type(n).__name__ == "LocationNodeGroup" for n in g.nodes)


def test_the_seam_knows_a_cidoc_entity():
    from s3dgraphy.contract.connector import Delta, validate_delta
    d = Delta(nodes=[{"id": "a", "node_type": "heritage_entity"},
                     {"id": "b", "node_type": "crm:E57_Material"},
                     {"id": "c", "node_type": "crm:E99_Nothing"}],
              edges=[{"source": "a", "target": "b", "edge_type": "generic_connection"},
                     {"source": "a", "target": "c", "edge_type": "generic_connection"}])
    bad = validate_delta(d)
    assert [b["unknown"] for b in bad if b["why"] == "unknown-node-type"] == [["crm:E99_Nothing"]]


def test_the_registry_offers_an_installed_packages_generic_mappings(tmp_path, monkeypatch):
    from s3dgraphy.mappings import registry as R
    folder = tmp_path / "mappings"
    folder.mkdir()
    (folder / "pt67_min.json").write_text(json.dumps(_mapping()), encoding="utf-8")
    seen = {}

    def fake(kind=None):
        seen["kind"] = kind
        return [str(folder)] if kind == "generic" else []
    monkeypatch.setattr(R, "profile_mapping_dirs", fake)
    assert str(folder) in R.MappingRegistry().get_mapping_directories("generic")
    assert seen["kind"] == "generic"
    assert str(folder) not in R.MappingRegistry().get_mapping_directories("emdb")
