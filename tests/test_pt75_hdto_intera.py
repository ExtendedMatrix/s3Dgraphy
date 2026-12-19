"""MICRO-PT75 (E.D., 19 Dec 2026): «tutte le classi e proprietà HDT-O devono
stare dentro s3Dgraphy, come avviene per tutto il CIDOC, con i suoi glifi».

1. HDT-O 1.1 is a family of the registry (``hdto.generated.json`` from the
   packaged official RDFS, with its digest and a ``--check``): every HC class and
   HP property, with superclasses, domains, ranges, inverses and scope notes;
2. ``hdto_extension.ttl`` is generated from it (no deferred subset): HC3 ⊂ HC1
   and E18, HC4 ⊂ HC1 and E89 …;
3. a material heritage entity is a ``TangibleHeritageEntityNode`` (HC3), an
   immaterial one an ``IntangibleHeritageEntityNode`` (HC4): an HC3 takes the
   E18 properties and ``has_property``, a generic HC1 keeps its rule;
4. every HDT-O class has a glyph: its own, or the square plate of its family;
5. the mapping grammar 1.5 (``constant``, ``link_from``) and the importer's
   absorption of a same-name twin, which the Derynia mapping of D7.1 Fig. 11
   needs (the fixture and the node-by-node test are in em-profiles, package starc);
6. the RDF projection gives a dimension quale the CIDOC shape E54 + P2 + P90 +
   P91, and a frontispiece file is an E36 Visual Item.
"""
from __future__ import annotations

import subprocess
import sys

import pytest

from s3dgraphy import cidoc_registry as cr
from s3dgraphy.cidoc_entities import (admitted_properties, classes_of_type, glyph_key,
                                      relation_verdict)
from s3dgraphy.graph import Graph
from s3dgraphy.mappings import authoring as A
from s3dgraphy.nodes import (HeritageEntityNode, IntangibleHeritageEntityNode,
                             PropertyNode, TangibleHeritageEntityNode)
from s3dgraphy.nodes.cidoc_entity_node import CidocEntityNode
from s3dgraphy.nodes.resource_file_node import ResourceFileNode
from s3dgraphy.tools import cidoc_registry as gen

HC3 = "hdto:HC3_Tangible_Heritage_Entity"
HC4 = "hdto:HC4_Intangible_Heritage_Entity"
HDTO = "http://ontology.culturalheritagecloud.eu/hdto/"  # MICRO-PT77 (FORTH's is now a read alias)
CRM = "http://www.cidoc-crm.org/cidoc-crm/"


# ── 1 · the registry ───────────────────────────────────────────────────────

def test_hdto_is_a_family_of_the_registry():
    assert "hdto" in cr.PREFIXES and "hdto" not in cr.OTHER_ONTOLOGIES
    head = cr.ontologies()["hdto"]
    assert head["version"] == "1.1"
    assert head["counts"]["classes"] == 20 and head["counts"]["properties"] == 73
    assert gen.SOURCES["hdto"]["files"][0][0] == "HDT_v1.1.rdf"


def test_the_hdto_registry_is_what_the_rdfs_gives():
    pytest.importorskip("rdflib")
    r = subprocess.run([sys.executable, "-m", "s3dgraphy.tools.cidoc_registry", "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_every_class_and_property_resolves_with_its_axioms():
    assert cr.resolve("HC3") == HC3
    assert cr.resolve("hdt-o:HC4_Intangible_Heritage_Entity") == HC4
    hc3 = cr.lookup(HC3)
    assert set(hc3["superclasses"]) == {"hdto:HC1_Heritage_Entity", "crm:E18_Physical_Thing"}
    assert hc3["scope_note"]
    hp5 = cr.lookup("hdto:HP5_has_intangible_heritage_entity")
    assert hp5["domain"] == [HC3] and hp5["range"] == [HC4]
    assert hp5["inverse"] == "hdto:HP5i_is_intangible_heritage_entity_of"
    assert hp5["scope_note"]
    assert cr.resolve("hdto:HC6_Sensor_Data") == "hdto:HC6_Sensor_Data"   # 1.1, not D7.1's name
    assert cr.resolve("hdto:HC21_Datastream") is None                     # D7.1 only


def test_an_hdto_class_is_a_cidoc_entity_and_an_hp_a_relation():
    g = Graph("g")
    g.add_node(TangibleHeritageEntityNode("t", "Icon"))
    g.add_node(CidocEntityNode("m", "3D model", "hdto:HC8_3D_Model"))
    assert g.add_edge("e", "m", "t", "hdto:HP21_is_3D_representation_output_of").edge_type \
        == "hdto:HP21_is_3D_representation_output_of"
    ok, _why = relation_verdict("hdto:HC8_3D_Model", HC4, "hdto:HP21_is_3D_representation_output_of")
    assert ok                     # HC4 is an HC1: the range of HP21
    ok, _why = relation_verdict("hdto:HC8_3D_Model", "crm:E53_Place",
                                "hdto:HP21_is_3D_representation_output_of")
    assert not ok


# ── 2 · hdto_extension.ttl ─────────────────────────────────────────────────

def test_the_extension_ttl_is_generated_and_whole():
    rdflib = pytest.importorskip("rdflib")
    r = subprocess.run([sys.executable, "-m", "s3dgraphy.tools.hdto_extension", "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    from s3dgraphy.tools.hdto_extension import TTL
    g = rdflib.Graph()
    g.parse(str(TTL), format="turtle")
    sub = rdflib.RDFS.subClassOf
    assert (rdflib.URIRef(HDTO + "HC3_Tangible_Heritage_Entity"), sub,
            rdflib.URIRef(CRM + "E18_Physical_Thing")) in g
    assert (rdflib.URIRef(HDTO + "HC4_Intangible_Heritage_Entity"), sub,
            rdflib.URIRef(CRM + "E89_Propositional_Object")) in g
    classes = set(g.subjects(rdflib.RDF.type, rdflib.OWL.Class)) | \
        set(g.subjects(rdflib.RDF.type, rdflib.RDFS.Class))
    assert len([c for c in classes if str(c).startswith(HDTO + "HC")]) == 20
    assert "defer" not in TTL.read_text(encoding="utf-8").lower().replace("deferred to", "")


# ── 3 · HC3 and HC4 ────────────────────────────────────────────────────────

def test_hc3_and_hc4_are_node_types_carrying_their_class():
    t = TangibleHeritageEntityNode("t", "Icon")
    i = IntangibleHeritageEntityNode("i", "Beliefs")
    assert t.node_type == HC3 and i.node_type == HC4
    assert isinstance(t, HeritageEntityNode) and isinstance(i, HeritageEntityNode)
    assert HC3 in classes_of_type(HC3) and HC4 in classes_of_type(HC4)
    assert cr.is_a(HC3, "crm:E18_Physical_Thing") and cr.is_a(HC3, "hdto:HC1_Heritage_Entity")
    assert cr.is_a(HC4, "crm:E89_Propositional_Object")
    assert not any(k for k in t.data if "hdto" in k or "tangible" in k)   # no new data field


@pytest.mark.parametrize("prop", ["crm:P43_has_dimension", "crm:P44_has_condition",
                                  "crm:P45_consists_of", "crm:P46_is_composed_of",
                                  "crm:P50_has_current_keeper",
                                  "crm:P53_has_former_or_current_location",
                                  "crm:P138i_has_representation",
                                  "crm:P108i_was_produced_by"])
def test_an_hc3_takes_the_e18_properties(prop):
    target = {"crm:P43_has_dimension": "crm:E54_Dimension", "crm:P44_has_condition": "crm:E3_Condition_State",
              "crm:P45_consists_of": "crm:E57_Material", "crm:P46_is_composed_of": "crm:E18_Physical_Thing",
              "crm:P50_has_current_keeper": "crm:E39_Actor",
              "crm:P53_has_former_or_current_location": "crm:E53_Place",
              "crm:P138i_has_representation": "crm:E36_Visual_Item",
              "crm:P108i_was_produced_by": "crm:E12_Production"}[prop]
    ok, why = relation_verdict(HC3, target, prop)
    assert ok, why


def test_a_generic_hc1_keeps_its_rule():
    ok, _ = relation_verdict("hdto:HC1_Heritage_Entity", "crm:E3_Condition_State",
                             "crm:P44_has_condition")
    assert not ok
    g = Graph("g")
    g.add_node(HeritageEntityNode("h", "Generic"))
    g.add_node(PropertyNode("p", "material", value="wood", property_type="material"))
    assert g.add_edge("e", "h", "p", "has_property").edge_type != "has_property"


def test_an_hc3_has_properties_and_reaches_an_hc4_by_hp5():
    g = Graph("g")
    g.add_node(TangibleHeritageEntityNode("t", "Icon"))
    g.add_node(IntangibleHeritageEntityNode("i", "Beliefs"))
    g.add_node(PropertyNode("p", "material", value="wood", property_type="material"))
    assert g.add_edge("e1", "t", "p", "has_property").edge_type == "has_property"
    assert g.add_edge("e2", "t", "i", "hdto:HP5_has_intangible_heritage_entity").edge_type \
        == "hdto:HP5_has_intangible_heritage_entity"


def test_p108_is_admitted_on_hc3_by_the_datamodel_not_by_the_registry():
    """HDT-O 1.1 / CIDOC give P108i the domain E24 Physical Human-Made Thing; an
    HC3 is E18. PT75 admitted it on HC3 (D7.1 Fig. 11 draws it); MICRO-PT77
    (E.D., 19 Dec 2026) replaces the admission: an HC3 that WAS produced is
    also an E22 Human-Made Object (`cidoc_by_relation`), and E22 ⊂ E24."""
    adm = admitted_properties("TangibleHeritageEntityNode")
    assert "crm:P108i_was_produced_by" not in adm["as_domain"]
    assert "crm:P108_has_produced" not in adm["as_range"]
    import json as _json
    from pathlib import Path as _P
    dm = _json.loads((_P(__file__).resolve().parents[1] / "src/s3dgraphy/JSON_config/s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    assert '"crm:E22_Human-Made_Object"' in _json.dumps(dm) and "cidoc_by_relation" in _json.dumps(dm)
    assert "crm:E24_Physical_Human-Made_Thing" in cr.lookup("crm:P108i_was_produced_by")["domain"]


# ── 4 · the glyphs ─────────────────────────────────────────────────────────

def test_every_hdto_class_has_a_glyph():
    import json
    from s3dgraphy.tools.glyphs_from_svg import RULES
    gl = json.loads(RULES.read_text(encoding="utf-8"))["2d_glyphs"]
    assert glyph_key("hdto:HC1_Heritage_Entity") == "heritage_entity"
    assert glyph_key("hdto:HC2_Heritage_Digital_Twin") == "hdt"
    assert glyph_key("hdto:HC9_Study") == "study"
    assert glyph_key(HC3) == "hdto:physical"
    assert glyph_key(HC4) == "hdto:conceptual"
    assert glyph_key("hdto:HC8_3D_Model") == "hdto:information"
    assert glyph_key("hdto:HC20_Illicit_Removal") == "hdto:event"
    classes = cr.classes("hdto")
    assert len(classes) == 20
    for cls in classes:
        assert glyph_key(cls) in gl, cls


# ── 5 · grammar 1.5 ────────────────────────────────────────────────────────

XML = """<?xml version="1.0" encoding="UTF-8"?>
<root>
  <Object>
    <Code>OBJ-1</Code>
    <Name>Test icon</Name>
    <Date>17th Century</Date>
    <Place>Cyprus</Place>
  </Object>
</root>
"""


def _mapping():
    return {
        "mapping_name": "pt75", "description": "minimal", "schema_version": "1.5",
        "source_settings": {"format_type": "xml"},
        "records": [{"key": "object", "record_path": "/root/Object", "column_mappings": {
            "Code": {"source_path": "Code", "is_key": True},
            "Name": {"source_path": "Name", "is_id": True, "cidoc": HC3},
            "#production": {"constant": "Painting of the test icon", "is_linked_entity": True,
                            "cidoc": "crm:E12_Production",
                            "link_cidoc": "crm:P108i_was_produced_by",
                            "notes": [{"text": "stated by the mapping", "state": "to_validate"}]},
            "Date": {"source_path": "Date", "is_linked_entity": True, "cidoc": "crm:E52_Time-Span",
                     "link_from": "#production", "link_cidoc": "crm:P4_has_time-span"},
            "Place": {"source_path": "Place", "is_linked_entity": True, "cidoc": "crm:E53_Place",
                      "link_from": "#production", "link_cidoc": "crm:P7_took_place_at"},
            "#intangible": {"constant": "Test beliefs", "is_linked_entity": True, "cidoc": HC4,
                            "link_cidoc": "hdto:HP5_has_intangible_heritage_entity",
                            "notes": [{"text": "stated by the mapping", "state": "to_validate"}]},
        }}],
    }


def test_constant_and_link_from_validate():
    v = A.validate_mapping(_mapping())
    assert v["ok"], v["errors"]
    # a child is judged from its parent's class (P4 from the E12, not from the HC3)
    assert not [w for w in v["warnings"] if "generic_connection" in w], v["warnings"]
    bad = _mapping()
    cm = bad["records"][0]["column_mappings"]
    cm["Name"]["constant"] = "x"                       # not a linked entity
    cm["Date"]["link_from"] = "Nowhere"
    cm["Place"]["link_from"] = "Place"
    errors = A.validate_mapping(bad)["errors"]
    assert any("constant states a LINKED ENTITY" in e for e in errors)
    assert any("'Nowhere' is not a mapped column" in e for e in errors)
    assert any("names the column itself" in e for e in errors)
    cyc = _mapping()
    cm = cyc["records"][0]["column_mappings"]
    cm["#production"]["link_from"] = "Date"
    assert any("cycle" in e for e in A.validate_mapping(cyc)["errors"])


def test_constant_and_link_from_import(tmp_path):
    from s3dgraphy import api
    path = tmp_path / "o.xml"
    path.write_text(XML, encoding="utf-8")
    g = Graph("g")
    api.mapping_apply(_mapping(), str(path), graph=g, mode="bake")
    by = {n.name: n for n in g.nodes}
    icon, prod = by["Test icon"], by["Painting of the test icon"]
    assert icon.node_type == HC3 and prod.node_type == "crm:E12_Production"
    assert by["Test beliefs"].node_type == HC4

    def edge(s, t):
        return [e.edge_type for e in g.edges
                if e.edge_source == s.node_id and e.edge_target == t.node_id]
    assert edge(icon, prod) == ["crm:P108i_was_produced_by"]
    assert edge(prod, by["17th Century"]) == ["crm:P4_has_time-span"]
    assert edge(prod, by["Cyprus"]) == ["crm:P7_took_place_at"]
    assert edge(icon, by["17th Century"]) == []
    assert edge(icon, by["Test beliefs"]) == ["hdto:HP5_has_intangible_heritage_entity"]
    assert not [e for e in g.edges if e.edge_type == "generic_connection"]


def test_a_keyed_record_absorbs_its_same_name_twin(tmp_path):
    """The valuation names the icon before the object record is keyed: the
    keyed record takes the twin's edges and the twin goes (one HC3, not two)."""
    from s3dgraphy import api
    g = Graph("g")
    twin = TangibleHeritageEntityNode("twin", "Test icon")
    g.add_node(twin)
    g.add_node(CidocEntityNode("place", "Somewhere", "crm:E53_Place"))
    g.add_edge("e0", "twin", "place", "crm:P53_has_former_or_current_location")
    path = tmp_path / "o.xml"
    path.write_text(XML, encoding="utf-8")
    api.mapping_apply(_mapping(), str(path), graph=g, mode="bake")
    icons = [n for n in g.nodes if n.name == "Test icon"]
    assert len(icons) == 1
    icon = icons[0]
    assert [e.edge_type for e in g.edges
            if e.edge_source == icon.node_id and e.edge_target == "place"] \
        == ["crm:P53_has_former_or_current_location"]


# ── 6 · the RDF projection ─────────────────────────────────────────────────

def test_a_dimension_quale_projects_e54_p2_p90_p91():
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy import api
    g = Graph("g")
    g.add_node(TangibleHeritageEntityNode("t", "Icon"))
    p = PropertyNode("t_length", "length", value="34", property_type="length")
    p.data["unit"] = "cm"
    g.add_node(p)
    assert g.add_edge("e", "t", "t_length", "has_property").edge_type == "has_property"
    G = rdflib.Graph()
    G.parse(data=api.project_ttl(g), format="turtle")
    E = rdflib.Namespace(CRM)
    dims = list(G.subjects(rdflib.RDF.type, E.E54_Dimension))
    assert dims, "no E54"
    d = dims[0]
    assert (None, E.P43_has_dimension, d) in G
    assert [o for o in G.objects(d, E.P90_has_value) if o.datatype == rdflib.XSD.double]
    types = list(G.objects(d, E.P2_has_type))
    assert types and (types[0], rdflib.RDF.type, E.E55_Type) in G
    units = list(G.objects(d, E.P91_has_unit))
    assert units and (units[0], rdflib.RDF.type, E.E58_Measurement_Unit) in G
    assert list(G.objects(units[0], rdflib.RDFS.label))


def test_a_frontispiece_file_is_an_e36_visual_item():
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy import api
    g = Graph("g")
    g.add_node(TangibleHeritageEntityNode("t", "Icon"))
    f = ResourceFileNode("img", "icon.png", media_type="image/png")
    f.data["media_role"] = "frontispiece"
    g.add_node(f)
    assert g.add_edge("e", "t", "img", "crm:P138i_has_representation").edge_type \
        == "crm:P138i_has_representation"
    G = rdflib.Graph()
    G.parse(data=api.project_ttl(g), format="turtle")
    E = rdflib.Namespace(CRM)
    assert list(G.subjects(rdflib.RDF.type, E.E36_Visual_Item))
    assert list(G.subjects(rdflib.RDF.type, rdflib.URIRef(HDTO + "HC3_Tangible_Heritage_Entity")))
