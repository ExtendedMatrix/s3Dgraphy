"""MICRO-PT66 · the glyphs of the CIDOC entities (drafts) and a source value
mapped onto a term of a vocabulary (mapping grammar 1.2).

E.D., 13 and 18 Dec 2026: «EMStudio with glyphs for every CIDOC class»; «map
also onto vocabularies the source does not have, as a mechanism of
development; the mapping file goes in an extension».
"""
import json

import pytest

from s3dgraphy import api
from s3dgraphy import cidoc_entities as ce
from s3dgraphy import cidoc_registry as cr
from s3dgraphy.datamodel import JSON_CONFIG
from s3dgraphy.mappings import authoring as A
from s3dgraphy.mappings import contract as C
from s3dgraphy.mappings import value_terms as VT
from s3dgraphy.nodes import CidocEntityNode
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.tools import glyphs_from_svg as GFS

RULES = json.loads((JSON_CONFIG / "em_visual_rules.json").read_text(encoding="utf-8"))
TABLE = RULES["2d_render_glyph_types"]["cidoc_glyphs"]
GLYPHS = RULES["2d_glyphs"]
FAMILIES = json.loads((JSON_CONFIG / "cidoc_registry" / "families.json").read_text())["families"]

STONE = "http://vocab.getty.edu/aat/300011176"
WOOD = "http://vocab.getty.edu/aat/300011914"


# ── the glyphs ──────────────────────────────────────────────────────────────

def test_every_family_of_the_registry_has_a_glyph():
    ids = [f["id"] for f in FAMILIES]
    assert ids and set(ids) == set(TABLE["families"])
    for fam in ids:
        assert f"cidoc:{fam}" in GLYPHS, fam


def test_the_own_glyphs_are_registry_classes_of_their_declared_family():
    assert set(TABLE["classes"]) == {"crm:E57_Material", "crm:E30_Right", "crm:E74_Group"}
    for cls, spec in TABLE["classes"].items():
        assert cr.family_of(cls) == spec["family"]
        assert f"cidoc:{cls}" in GLYPHS


def test_every_cidoc_glyph_is_approved_in_the_hexagonal_plate():
    """Drafts from 1.6.70; approved by E.D. on 1 Jan 2027 (MICRO-PYA13): src/2D/cidoc/."""
    keys = [k for k in GLYPHS if k.startswith("cidoc:")]
    assert len(keys) == len(TABLE["families"]) + len(TABLE["classes"])
    for k in keys:
        g = GLYPHS[k]
        assert not g.get("draft"), k
        assert g["source"].startswith("src/2D/cidoc/cidoc_"), k
        assert g["aspect"] == 1.0
        plate = g["layers"][0]
        assert plate["d"].startswith("M5 64L34 13L94 13L123 64L94 115L34 115Z"), k   # the hexagon
        assert plate["role"] == "paper" and g["layers"][1]["role"] == "ink"


def test_the_cidoc_glyphs_are_in_step_with_their_svgs():
    assert [p for p in GFS.problems() if p.startswith("cidoc:")] == []


def test_glyph_key_takes_the_class_then_the_family_then_entity():
    assert api.cidoc_glyph_key("crm:E57_Material") == "cidoc:crm:E57_Material"
    assert api.cidoc_glyph_key("crm:E55_Type") == "cidoc:type"
    assert api.cidoc_glyph_key("crm:E39_Actor") == "cidoc:actor"
    assert api.cidoc_glyph_key("crm:E21_Person") == "cidoc:actor"
    assert api.cidoc_glyph_key("crm:E74_Group") == "cidoc:crm:E74_Group"
    assert api.cidoc_glyph_key("crmarchaeo:A1_Excavation_Processing_Unit") == "cidoc:event"
    assert api.cidoc_glyph_key("crm:E1_CRM_Entity") == "cidoc:entity"
    # not CIDOC entities: EM types and unknown classes
    assert api.cidoc_glyph_key("US") is None
    assert api.cidoc_glyph_key("crm:E999_Nothing") is None


def test_every_registry_class_resolves_to_a_drawn_glyph():
    for cls in cr.classes():
        key = ce.glyph_key(cls)
        assert key in GLYPHS, (cls, key)


def test_the_community_glyph_is_untouched_and_not_a_draft():
    assert "community" in RULES["2d_render_glyph_types"]["types"]
    assert not GLYPHS["community"].get("draft")
    assert GLYPHS["community"]["source"] == "src/2D/community.svg"


# ── a value onto a term ─────────────────────────────────────────────────────

XML = ("<STARC_collection><Object><Name>Ayios Ioannis Lampadistis Monastery</Name>"
       "<Material>stone, Wood, plaster</Material><Type>Church</Type>"
       "<Matter>stone</Matter></Object></STARC_collection>")

TERMS = {"vocabulary": "getty-aat-materials", "version": "2026-11-18",
         "terms": {"stone": {"concept": STONE, "label": "stone", "lang": "en"},
                   "wood": {"concept": WOOD, "label": "wood", "lang": "en"}}}


def _package(material_terms=None, matter_terms=None):
    cols = {
        "Name": {"source_path": "Name", "is_id": True, "cidoc": "hdto:HC1_Heritage_Entity"},
        "Material": {"source_path": "Material", "is_linked_entity": True, "cidoc": "E57 Material",
                     "link_cidoc": "P45_consists_of", "separator": ","},
        "Matter": {"source_path": "Matter", "property_name": "material_type"},
    }
    if material_terms is not None:
        cols["Material"]["value_terms"] = material_terms
    if matter_terms is not None:
        cols["Matter"]["value_terms"] = matter_terms
    return {"name": "starc_terms", "source_settings": {"format_type": "xml"},
            "records": [{"key": "object", "record_path": "/STARC_collection/Object",
                         "column_mappings": cols}]}


def _apply(tmp_path, pkg):
    xml = tmp_path / "s.xml"
    xml.write_text(XML, encoding="utf-8")
    r = A.apply_mapping(pkg, str(xml), mode="bake")
    assert r["ok"], r["errors"]
    return r["graph"]


def _owner(g, prop):
    return [g.find_node_by_id(e.edge_source) for e in g.edges
            if e.edge_target == prop.node_id and e.edge_type == "has_property"]


def test_a_linked_entity_carries_its_term_on_a_quale(tmp_path):
    g = _apply(tmp_path, _package(dict(TERMS, quale="material_type")))
    mats = {n.name: n for n in g.nodes if isinstance(n, CidocEntityNode)
            and n.node_type == "crm:E57_Material"}
    assert set(mats) == {"stone", "Wood", "plaster"}
    carried = {}
    for p in g.nodes:
        if isinstance(p, PropertyNode) and (p.data or {}).get("concept"):
            owners = _owner(g, p)
            assert len(owners) == 1
            if isinstance(owners[0], CidocEntityNode):
                carried[owners[0].name] = p
    # «Wood» matches «wood» (case folded); «plaster» has no term: text only
    assert set(carried) == {"stone", "Wood"}
    stone = carried["stone"]
    assert stone.property_type == "material_type" and stone.value == "stone"
    assert stone.data["concept"] == {"concept": STONE, "label": "stone", "lang": "en",
                                     "vocabulary": "getty-aat-materials", "version": "2026-11-18"}
    assert carried["Wood"].value == "Wood"            # the source's word stays
    # the entity keeps nothing in data (PT65): the term is on the quale
    assert not getattr(mats["stone"], "data", None)
    # and has_property from a CIDOC entity holds (connections 1.6.73)
    assert not any(e.edge_type == "generic_connection" and e.edge_target == stone.node_id
                   for e in g.edges)


def test_a_property_column_writes_the_term_on_its_own_property(tmp_path):
    g = _apply(tmp_path, _package(matter_terms=TERMS))
    props = [p for p in g.nodes if isinstance(p, PropertyNode)
             and (p.data or {}).get("concept", {}).get("concept") == STONE]
    assert len(props) == 1
    assert props[0].value == "stone"
    # the record owns it (HC1 → property is generic_connection in the datamodel
    # as it was before PT66: not this MICRO's to change)
    owners = [g.find_node_by_id(e.edge_source) for e in g.edges if e.edge_target == props[0].node_id]
    assert [type(o).__name__ for o in owners] == ["HeritageEntityNode"]


def test_no_value_terms_reads_exactly_as_before(tmp_path):
    g = _apply(tmp_path, _package())
    assert not any(isinstance(p, PropertyNode) and (p.data or {}).get("concept") for p in g.nodes)


def test_the_term_survives_the_emjson_round_trip(tmp_path):
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    g = _apply(tmp_path, _package(dict(TERMS, quale="material_type")))
    g1, _w = parse_emjson(json.loads(json.dumps(build_emjson(g))))
    got = sorted(p.data["concept"]["concept"] for p in g1.nodes
                 if isinstance(p, PropertyNode) and (p.data or {}).get("concept"))
    assert got == [STONE, WOOD]


def test_the_shape_is_checked_by_validation_and_contract():
    bad = _package(dict(TERMS))                        # linked entity, no quale
    v = A.validate_mapping(bad)
    assert not v["ok"] and any("value_terms" in e and "quale" in e for e in v["errors"])
    assert any("value_terms" in e for e in C.check_targets(bad))
    wrong = _package(dict(TERMS, quale="not_a_quale"))
    assert any("not a quale" in e for e in A.validate_mapping(wrong)["errors"])
    uri = _package(matter_terms={"vocabulary": "x", "terms": {"stone": {"concept": "aat:1"}}})
    assert any("an URI" in e for e in A.validate_mapping(uri)["errors"])
    good = _package(dict(TERMS, quale="material_type"), TERMS)
    assert A.validate_mapping(good)["ok"]
    assert C.check_targets(good) == []


def test_the_vocabularies_a_mapping_needs():
    m = _package(dict(TERMS, quale="material_type"), TERMS)
    assert api.mapping_vocabularies(m) == [
        {"vocabulary": "getty-aat-materials", "version": "2026-11-18",
         "columns": ["Material", "Matter"], "terms": 4}]


def test_unmapped_values_and_folding():
    col = {"value_terms": TERMS}
    assert VT.term_for(col, " STONE ")["concept"] == STONE
    assert VT.term_for(col, "plaster") is None
    assert VT.unmapped_values(col, ["stone", "plaster", "Wood", "plaster", ""]) == ["plaster"]


def test_candidates_come_from_the_installed_vocabularies(monkeypatch):
    from s3dgraphy.authorities import packages as pk
    seen = {}

    def fake(text, **kw):
        seen.update(kw, text=text)
        return [{"uri": STONE, "label": "stone", "lang": "en", "match": "exact",
                 "vocabulary": "getty-aat-materials", "version": "2026-11-18"},
                {"uri": None, "label": "no uri"}]
    monkeypatch.setattr(pk, "search", fake)
    got = api.mapping_term_candidates("stone", vocabulary="getty-aat-materials")
    assert got == [{"concept": STONE, "label": "stone", "lang": "en",
                    "vocabulary": "getty-aat-materials", "version": "2026-11-18",
                    "match": "exact"}]
    assert seen["text"] == "stone" and seen["vocabularies"] == ["getty-aat-materials"]


def test_grammar_1_2_reads_a_1_1_stamp_as_additions_only():
    assert A.SCHEMA_VERSION == "1.13"  # 1.9: compose, source_list (PT94); 1.8: also (PT85); 1.7: voices (PT83); 1.3: repeated (PT67); 1.4: keys, measures, class by value, value relations (PT72); 1.5: constant, link_from (PT75); 1.6: stated ends of value relations, epoch dates, link false (PT77)
    m = _package()
    m[A.STAMP_KEY] = dict(A.validation_stamp(), schema_version="1.1")
    w = A.check_stamp(m)
    assert any("additions only" in x and "value_terms" in x for x in w)
    assert not any("SHAPE" in x for x in w)


def test_a_class_with_a_glyph_of_its_own_is_own_in_the_capabilities():
    """The mapper's capabilities (PT68) see PT66's class glyphs: E57 is drawn with
    its own, E55 still with its family's."""
    from s3dgraphy.mappings.annotations import class_capability
    assert class_capability("E57 Material")["glyph"] == "own"
    assert class_capability("E30 Right")["glyph"] == "own"
    assert class_capability("E55 Type")["glyph"] == "family"
    assert class_capability("E54 Dimension")["glyph"] == "family"
