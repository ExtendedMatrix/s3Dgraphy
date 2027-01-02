"""MICRO-PT72 (E.D., 19 Dec 2026): what the Derynia icon asked of the grammar.

E.D. accepted the proposals of the PT67 report; s3Dgraphy carries the part of
them that is grammar, held here on minimal XMLs of our own (never the partner's
files):

1. the PHYSICAL OBJECT beside the heritage entity: a record's linked entity can
   turn its edge (``link_reverse``), so the HC1 identifies the movable object
   (``identified_with`` HC1 → SF, connections 1.6.75), and the physical links
   and the qualia stay on the object;
2. the STRATA are US, the decorations UL: the class of a record chosen by the
   value of its id (``class_by_value``) and edges between records of one kind
   named by their values (``value_relations``);
3. the quale ``type`` (E55 by P2) in em_qualia_types 1.6.29, the concept in the
   PropertyNode's ``data.concept`` as for every quale (no new field);
4. MEASURES: value and unit into the dimension qualia (``measures``), the unit in
   the PropertyNode's ``data.unit``;
5. records linked across files by a KEY (``is_key`` / ``key``) before the name;
7. the vocabulary search says where a term comes from (package or authority);
8. the mapper's capabilities: the HC1 is a class with a glyph of its own, P48
   is a property, and the qualia name a class where they name a class.
"""
from __future__ import annotations

import json

import pytest

from s3dgraphy import api
from s3dgraphy.graph import Graph
from s3dgraphy.mappings import authoring as A

OBJECT_XML = """<?xml version="1.0" encoding="UTF-8"?>
<root>
  <Object>
    <IdentificationNumber>Object/9</IdentificationNumber>
    <MainObjectName>Test icon</MainObjectName>
    <Inventory>INV 12</Inventory>
    <Keeper sps_id="2">Holy Bishopcry of Test</Keeper>
    <Materials>Lead white</Materials>
    <Dimensions>
      <Dimension>Length</Dimension><Value>34</Value><MeasurementUnit>cm</MeasurementUnit>
    </Dimensions>
    <Dimensions>
      <Dimension>Width</Dimension><Value>23</Value><MeasurementUnit>cm</MeasurementUnit>
    </Dimensions>
    <Dimensions>
      <Dimension>Thickness</Dimension><Value>6</Value><MeasurementUnit>cm</MeasurementUnit>
    </Dimensions>
    <Decoration><Position>Preparation - lower layer</Position></Decoration>
    <Decoration><Position>Preparation - upper layer</Position></Decoration>
    <Decoration><Position>Gilding</Position></Decoration>
  </Object>
</root>
"""

ORG_XML = """<?xml version="1.0" encoding="UTF-8"?>
<root>
  <Organization>
    <IdentificationNumber>http://example.org/Organization/2</IdentificationNumber>
    <Name>Holy Bishopric of Test</Name>
  </Organization>
</root>
"""


def _object_mapping():
    return {
        "mapping_name": "pt72_object", "description": "minimal", "schema_version": "1.4",
        "source_settings": {"format_type": "xml"},
        "records": [
            {"key": "object", "record_path": "/root/Object",
             "column_mappings": {
                 "IdentificationNumber": {"source_path": "IdentificationNumber", "is_key": True},
                 "MainObjectName": {"source_path": "MainObjectName", "is_id": True,
                                    "cidoc": "crm:E19_Physical_Object"},
                 "MainObjectName#heritage": {"source_path": "MainObjectName",
                                             "is_linked_entity": True,
                                             "cidoc": "hdto:HC1_Heritage_Entity",
                                             "link_edge_type": "identified_with",
                                             "link_reverse": True},
                 "Inventory": {"source_path": "Inventory", "property_name": "inventory_number"},
                 "Keeper": {"source_path": "Keeper", "is_linked_entity": True,
                            "cidoc": "crm:E74_Group",
                            "link_cidoc": "crm:P49_has_former_or_current_keeper",
                            "key": {"path": "Keeper/@sps_id", "scope": "Organization"}},
                 "Materials": {"source_path": "Materials", "is_linked_entity": True,
                               "cidoc": "crm:E57_Material", "link_cidoc": "crm:P45_consists_of"},
                 "Dimensions": {"source_path": "Dimensions",
                                "measures": {"name": "Dimension", "value": "Value",
                                             "unit": "MeasurementUnit",
                                             "qualia": {"Length": "length", "Width": "width",
                                                        "Thickness": "thickness"}}},
             }},
            {"key": "decoration", "record_path": "/root/Object/Decoration",
             "column_mappings": {
                 "Position": {"source_path": "Position", "is_id": True,
                              "cidoc": "crm:E25_Human-Made_Feature",
                              "class_by_value": {"Preparation - lower layer": "US",
                                                 "Preparation - upper layer": "US"}}},
             "value_relations": [{"source": "Preparation - upper layer",
                                  "target": "Preparation - lower layer",
                                  "edge_type": "overlies"}]},
        ],
    }


def _org_mapping():
    return {
        "mapping_name": "pt72_orgs", "description": "minimal", "schema_version": "1.4",
        "source_settings": {"format_type": "xml"},
        "records": [
            {"key": "organization", "record_path": "/root/Organization",
             "column_mappings": {
                 "IdentificationNumber": {"source_path": "IdentificationNumber", "is_key": True},
                 "Name": {"source_path": "Name", "is_id": True, "cidoc": "crm:E74_Group"}}},
        ],
    }


@pytest.fixture
def files(tmp_path):
    o = tmp_path / "Object1.xml"
    o.write_text(OBJECT_XML, encoding="utf-8")
    g = tmp_path / "Organizations.xml"
    g.write_text(ORG_XML, encoding="utf-8")
    return str(o), str(g)


def _apply(mapping, path, graph):
    api.mapping_apply(mapping, path, graph=graph, mode="bake")
    return graph


def _edges(g, etype=None):
    return [(g.find_node_by_id(e.edge_source), e.edge_type, g.find_node_by_id(e.edge_target))
            for e in g.edges if etype is None or e.edge_type == etype]


def _props(g, owner):
    return [t for s, et, t in _edges(g, "has_property") if s is owner]


# ── grammar 1.4 ──────────────────────────────────────────────────────────────

def test_the_grammar_is_1_4_and_the_minimal_mappings_hold_it():
    assert A.SCHEMA_VERSION == "1.13"  # 1.9: compose, source_list (PT94); 1.8: also (PT85); 1.7: voices (PT83); 1.5: constant, link_from (PT75); 1.6: PT77
    for m in (_object_mapping(), _org_mapping()):
        v = A.validate_mapping(m)
        assert v["ok"], v["errors"]


@pytest.mark.parametrize("break_it", [
    lambda c: c["IdentificationNumber"].update(is_key="yes"),
    lambda c: c["IdentificationNumber"].update(is_id=True),
    lambda c: c["Inventory"].update(key={"path": "x"}),
    lambda c: c["Keeper"].update(key={"scope": "Organization"}),
    lambda c: c["Inventory"].update(link_reverse=True),
    lambda c: c["Dimensions"]["measures"].update(qualia={"Length": "no_such_quale"}),
    lambda c: c["Dimensions"]["measures"].pop("value"),
    lambda c: c["Materials"].update(unit="cm"),
])
def test_a_wrong_1_4_column_is_refused(break_it):
    m = _object_mapping()
    break_it(m["records"][0]["column_mappings"])
    assert not A.validate_mapping(m)["ok"]


def test_class_by_value_and_value_relations_are_checked():
    m = _object_mapping()
    m["records"][1]["column_mappings"]["Position"]["class_by_value"]["Gilding"] = "NoSuchType"
    assert not A.validate_mapping(m)["ok"]
    m = _object_mapping()
    m["records"][1]["value_relations"][0].pop("edge_type")
    assert not A.validate_mapping(m)["ok"]
    m = _object_mapping()
    m["records"][0]["column_mappings"]["Inventory"]["class_by_value"] = {"x": "US"}
    assert not A.validate_mapping(m)["ok"]                         # not the id column


def test_two_keys_in_one_record_are_refused():
    m = _object_mapping()
    m["records"][0]["column_mappings"]["Inventory"] = {"source_path": "Inventory", "is_key": True}
    assert not A.validate_mapping(m)["ok"]


# ── 1 · the physical object beside the heritage entity ───────────────────────

def test_the_icon_is_an_object_identified_by_a_heritage_entity(files):
    g = _apply(_object_mapping(), files[0], Graph(graph_id="pt72"))
    sf = [n for n in g.nodes if n.name == "Test icon" and n.node_type == "SF"]
    hc = [n for n in g.nodes if n.name == "Test icon" and n.node_type == "heritage_entity"]
    assert len(sf) == 1 and len(hc) == 1
    sf, hc = sf[0], hc[0]
    # HC1 → SF identified_with (the edge turned by link_reverse), not generic
    assert (hc, "identified_with", sf) in _edges(g)
    # the physical links and the qualia are the object's; the HC1 has none
    assert any(t.name == "Lead white" for s, et, t in _edges(g) if s is sf and et != "generic_connection")
    assert {p.property_type for p in _props(g, sf)} >= {"inventory_number", "length"}
    assert _props(g, hc) == []
    assert not [e for e in _edges(g, "generic_connection") if hc in (e[0], e[2])]


def test_identified_with_admits_a_movable_object():
    import os
    import s3dgraphy
    path = os.path.join(os.path.dirname(s3dgraphy.__file__), "JSON_config",
                        "s3Dgraphy_connections_datamodel.json")
    conn = json.load(open(path, encoding="utf-8"))
    assert conn["s3Dgraphy_connections_model_version"] == "1.6.105"
    targets = conn["edge_types"]["identified_with"]["allowed_connections"]["target"]
    assert "SpecialFindUnit" in targets and "FunctionalUnitNodeGroup" in targets


# ── 2 · strata US, decorations UL, their relations ───────────────────────────

def test_the_strata_are_us_and_the_gilding_stays_ul(files):
    g = _apply(_object_mapping(), files[0], Graph(graph_id="pt72"))
    by = {n.name: n for n in g.nodes}
    assert by["Preparation - lower layer"].node_type == "US"
    assert by["Preparation - upper layer"].node_type == "US"
    assert by["Gilding"].node_type == "UL"
    assert (by["Preparation - upper layer"], "overlies", by["Preparation - lower layer"]) in _edges(g)


# ── 3 · the quale «type» ─────────────────────────────────────────────────────

def test_the_quale_type_carries_e55_and_no_new_field():
    from s3dgraphy.mappings.contract import known_property_names
    import os
    import s3dgraphy
    base = os.path.join(os.path.dirname(s3dgraphy.__file__), "JSON_config")
    q = json.load(open(os.path.join(base, "em_qualia_types.json"), encoding="utf-8"))
    assert q["metadata"]["version"] == "1.6.43"
    assert "type" in known_property_names()
    found = []

    def walk(o):
        if isinstance(o, dict):
            if o.get("id") == "type":
                found.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(q)
    assert len(found) == 1
    t = found[0]
    assert t["mappings"]["cidoc_crm"] in ("E55_Type", "crm:E55_Type")
    assert "P2_has_type" in t["mappings"].get("unit_predicate", "")
    tr = json.load(open(os.path.join(base, "datamodel_translations.json"), encoding="utf-8"))
    assert "type" in json.dumps(tr["qualia"] if "qualia" in tr else tr)


def test_a_type_column_with_value_terms_writes_data_concept(tmp_path):
    xml = tmp_path / "t.xml"
    xml.write_text("<root><Object><Name>Icon</Name><Kind>Religious icon</Kind></Object></root>",
                   encoding="utf-8")
    concept = "https://example.org/vocab/types/religious-icon"
    m = {"mapping_name": "pt72_type", "source_settings": {"format_type": "xml"},
         "records": [{"key": "o", "record_path": "/root/Object", "column_mappings": {
             "Name": {"source_path": "Name", "is_id": True, "cidoc": "crm:E19_Physical_Object"},
             "Kind": {"source_path": "Kind", "property_name": "type",
                      "value_terms": {"vocabulary": "pkg.types", "version": "0.1.0",
                                      "terms": {"Religious icon": {"concept": concept,
                                                                   "label": "religious icon",
                                                                   "lang": "en"}}}}}}]}
    assert A.validate_mapping(m)["ok"], A.validate_mapping(m)["errors"]
    g = _apply(m, str(xml), Graph(graph_id="pt72"))
    p = [n for n in g.nodes if getattr(n, "property_type", None) == "type"]
    assert len(p) == 1 and p[0].value == "Religious icon"
    from s3dgraphy.terms import term_of
    assert term_of(p[0], g)["concept"] == concept
    assert set(p[0].data) == set()                 # MICRO-VOC1: the term is a relation


# ── 4 · measures with their unit ─────────────────────────────────────────────

def test_34_by_23_by_6_cm_arrive_as_three_measures_with_their_unit(files):
    g = _apply(_object_mapping(), files[0], Graph(graph_id="pt72"))
    sf = next(n for n in g.nodes if n.name == "Test icon" and n.node_type == "SF")
    got = {p.property_type: (str(p.value), (p.data or {}).get("unit")) for p in _props(g, sf)
           if p.property_type in ("length", "width", "thickness")}
    assert got == {"length": ("34", "cm"), "width": ("23", "cm"), "thickness": ("6", "cm")}
    # no E54 entity is left for a dimension, and nothing is generic on the object
    assert not [n for n in g.nodes if n.node_type == "crm:E54_Dimension"]


def test_a_property_column_can_carry_a_fixed_unit(tmp_path):
    xml = tmp_path / "u.xml"
    xml.write_text("<root><Object><Name>Icon</Name><L>34</L></Object></root>", encoding="utf-8")
    m = {"mapping_name": "pt72_unit", "source_settings": {"format_type": "xml"},
         "records": [{"key": "o", "record_path": "/root/Object", "column_mappings": {
             "Name": {"source_path": "Name", "is_id": True, "cidoc": "crm:E19_Physical_Object"},
             "L": {"source_path": "L", "property_name": "length", "unit": "cm"}}}]}
    assert A.validate_mapping(m)["ok"], A.validate_mapping(m)["errors"]
    g = _apply(m, str(xml), Graph(graph_id="pt72"))
    p = next(n for n in g.nodes if getattr(n, "property_type", None) == "length")
    assert str(p.value) == "34" and p.data["unit"] == "cm"


# ── 5 · records meet by key across files ─────────────────────────────────────

def test_key_matches_equal_or_one_ends_the_other():
    assert A.key_matches("Organization/2", "http://example.org/Organization/2")
    assert A.key_matches("http://example.org/Organization/2", "Organization/2")
    assert A.key_matches("Object/9", "Object/9")
    assert not A.key_matches("Organization/2", "Organization/12")
    assert not A.key_matches("Organization/2", "Location/2")
    assert not A.key_matches("", "Organization/2")


@pytest.mark.parametrize("order", ["object_first", "orgs_first"])
def test_one_organization_whatever_its_spelling_and_the_file_order(files, order):
    g = Graph(graph_id="pt72")
    steps = [(_object_mapping(), files[0]), (_org_mapping(), files[1])]
    if order == "orgs_first":
        steps.reverse()
    for m, p in steps:
        _apply(m, p, g)
    orgs = [n for n in g.nodes if n.node_type == "crm:E74_Group"]
    assert len(orgs) == 1, [n.name for n in orgs]
    keys = [str(p.value) for p in _props(g, orgs[0]) if p.property_type == "alternative_label"]
    assert keys == ["http://example.org/Organization/2"]          # the longer key wins
    sf = next(n for n in g.nodes if n.name == "Test icon" and n.node_type == "SF")
    assert any(s is sf and t is orgs[0] for s, et, t in _edges(g))


def test_without_a_key_the_records_still_meet_by_name(files, tmp_path):
    m = _object_mapping()
    m["records"][0]["column_mappings"]["Keeper"].pop("key")
    o = _org_mapping()
    o["records"][0]["column_mappings"].pop("IdentificationNumber")
    same = tmp_path / "Org.xml"
    same.write_text(ORG_XML.replace("Holy Bishopric of Test", "Holy Bishopcry of Test"),
                    encoding="utf-8")
    g = _apply(m, files[0], Graph(graph_id="pt72"))
    _apply(o, str(same), g)
    assert len([n for n in g.nodes if n.node_type == "crm:E74_Group"]) == 1


def test_the_key_is_written_as_alternative_label(files):
    g = _apply(_object_mapping(), files[0], Graph(graph_id="pt72"))
    sf = next(n for n in g.nodes if n.name == "Test icon" and n.node_type == "SF")
    assert [str(p.value) for p in _props(g, sf) if p.property_type == "alternative_label"] \
        == ["Object/9"]


# ── 7 · the search says where a term comes from ──────────────────────────────

def test_a_package_vocabulary_is_searched_under_any_quale_and_says_so(monkeypatch):
    from s3dgraphy.authorities import packages as pk
    uri_p, uri_a = "https://example.org/pkg/icon", "https://example.org/aat/icon"
    idx_p = {"labels": {"icon": [uri_p]}, "concepts": {uri_p: {"pref": {"en": "icon"}}}}
    idx_a = {"labels": {"icon": [uri_a]}, "concepts": {uri_a: {"pref": {"en": "icon"}}}}
    vocabs = [({"id": "pkg.types", "version": "0.1.0", "carriers": ["extension:pkg"]}, idx_p),
              ({"id": "aat-objects", "version": "1", "serves": ["object_type"],
                "carriers": ["central"]}, idx_a)]
    monkeypatch.setattr(pk, "ready_vocabularies", lambda: vocabs)
    got = {c["vocabulary"]: c for c in pk.search("icon", serves="type")}
    assert set(got) == {"pkg.types"}                     # the authority serves another quale
    assert got["pkg.types"]["origin"] == "package" and got["pkg.types"]["package"] == "pkg"
    got = {c["vocabulary"]: c for c in pk.search("icon")}
    assert got["aat-objects"]["origin"] == "authority" and got["aat-objects"]["package"] is None
    # and the mapper's candidates pass the origin on
    cands = api.mapping_term_candidates("icon")
    assert {c["vocabulary"]: (c.get("origin"), c.get("package")) for c in cands} == {
        "pkg.types": ("package", "pkg"), "aat-objects": ("authority", None)}


# ── 8 · the mapper's capabilities ────────────────────────────────────────────

def test_the_heritage_entity_has_a_glyph_of_its_own():
    from s3dgraphy.mappings.annotations import class_capability
    c = class_capability("hdto:HC1_Heritage_Entity")
    assert c["in_registry"] and c["glyph"] == "own"


def test_p48_is_read_as_a_property_not_a_class():
    from s3dgraphy.mappings.annotations import column_capabilities
    caps = column_capabilities("Inventory", {"property_name": "inventory_number"})
    kinds = {(c["term"], c["kind"]) for c in caps}
    assert not any(k == "class" and "P48" in t for t, k in kinds)
    assert any(k == "property" and "P48" in t for t, k in kinds), kinds


def test_the_qualia_name_a_class_where_they_name_a_class():
    import os
    import s3dgraphy
    q = json.load(open(os.path.join(os.path.dirname(s3dgraphy.__file__), "JSON_config",
                                    "em_qualia_types.json"), encoding="utf-8"))
    bad = []

    def walk(o):
        if isinstance(o, dict):
            c = (o.get("mappings") or {}).get("cidoc_crm") if o.get("id") else None
            if isinstance(c, str) and c.split(":")[-1].startswith("P") \
                    and c.split(":")[-1][1:2].isdigit():
                bad.append((o["id"], c))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(q)
    assert bad == []
    # and inventory_number names its class, its property apart (decision 8)
    seen = {}

    def find(o):
        if isinstance(o, dict):
            if o.get("id") == "inventory_number":
                seen.update(o["mappings"])
            for v in o.values():
                find(v)
        elif isinstance(o, list):
            for v in o:
                find(v)
    find(q)
    assert seen["cidoc_crm"].endswith("E42_Identifier")
    assert seen["unit_predicate"].endswith("P48_has_preferred_identifier")
