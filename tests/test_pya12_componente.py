"""MICRO-PYA12 · the COMPONENT (E.D. 1 Jan 2027): a constituent element of a unit
that is neither a special find nor a repositioned find. One type, its forms its
subclasses (COMP, serCOMP, COMPD, serCOMPD; COMPV/serCOMPV only reserved), the
frame of its family and a sign in the corner, out of the tabular lists of the
units by default, told apart in GraphML by its marker."""
import json
from pathlib import Path

import pytest

from s3dgraphy.components import (COMPONENT_TYPES, RESERVED_TYPES, class_of_marker,
                                  graphml_marker, is_component, is_series, units)
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.stratigraphic_node import (ComponentUnit, DocumentaryComponentUnit,
                                                ReusedSpecialFind, SeriesOfComponentUnit,
                                                SeriesOfDocumentaryComponentUnit,
                                                SeriesOfStratigraphicUnit, StratigraphicUnit)
from s3dgraphy.utils.utils import STRATIGRAPHIC_CLASS_MAP, convert_shape2type

CONFIG = Path(__file__).resolve().parents[1] / "src/s3dgraphy/JSON_config"
CLASSES = {"COMP": ComponentUnit, "serCOMP": SeriesOfComponentUnit,
           "COMPD": DocumentaryComponentUnit, "serCOMPD": SeriesOfDocumentaryComponentUnit}


def _json(name):
    return json.loads((CONFIG / name).read_text("utf-8"))


def _wall():
    g = Graph("g")
    g.add_node(StratigraphicUnit("w", "USM1"))
    for abbr, klass in CLASSES.items():
        g.add_node(klass(abbr, f"USM1 {abbr}"))
        g.add_edge(f"{abbr}-in", abbr, "w", "is_part_of")
    return g


# ── the datamodel ────────────────────────────────────────────────────────────

def test_one_type_whose_forms_are_its_subclasses():
    """MICRO-PYA13: the series is a subclass; the documentary form a SIBLING
    (as USD of US), and still a component for is_component."""
    for abbr, klass in CLASSES.items():
        assert klass.node_type == abbr and STRATIGRAPHIC_CLASS_MAP[abbr] is klass
        assert is_component(klass(abbr, abbr)) and is_component(klass)
        assert issubclass(klass, ComponentUnit) == (abbr in ("COMP", "serCOMP"))
    assert issubclass(SeriesOfDocumentaryComponentUnit, DocumentaryComponentUnit)
    assert is_series(SeriesOfComponentUnit("a", "a")) and not is_series(ComponentUnit("b", "b"))
    # an RSF and a serSU are not components
    assert not is_component(ReusedSpecialFind("r", "RSF1"))
    assert not is_component(SeriesOfStratigraphicUnit("s", "serSU1"))
    assert tuple(CLASSES) == COMPONENT_TYPES
    assert not any(t in STRATIGRAPHIC_CLASS_MAP for t in RESERVED_TYPES)


def test_the_datamodel_declares_the_four_forms_and_reserves_the_reconstructive():
    dm = _json("s3Dgraphy_node_datamodel.json")
    sub = dm["stratigraphic_nodes"]["StratigraphicNode"]["subtypes"]
    for abbr, klass in CLASSES.items():
        e = sub[abbr]
        assert e["class"] == klass.__name__ and e["abbreviation"] == abbr
        assert e["family"] == "real" and e["in_unit_lists"] is False
        assert e["is_series"] is abbr.startswith("ser")
        assert e["component_sign"] == "mark:component"
    assert sub["COMP"]["em_extension"]["subclass_of"] == ["crmarchaeo:A2_Stratigraphic_Volume_Unit"]
    assert sub["COMPD"]["em_extension"]["subclass_of"] == ["crmarchaeo:A8_Stratigraphic_Unit"]
    reserved = sub["COMP"]["reserved_forms"]
    assert set(reserved) - {"_comment"} == set(RESERVED_TYPES)
    assert all(reserved[t]["fill_color"] == "#000000" and reserved[t]["family"] == "virtual"
               for t in RESERVED_TYPES)
    ttl = (CONFIG / "em.ttl").read_text("utf-8")
    for iri in ("em:StratigraphicComponent", "em:SeriesOfStratigraphicComponents",
                "em:DocumentaryStratigraphicComponent",
                "em:SeriesOfDocumentaryStratigraphicComponents"):
        assert f"\n{iri}\n    a owl:Class" in ttl


def test_the_relation_is_is_part_of_as_for_sf_and_rsf():
    g = _wall()
    assert {e.edge_type for e in g.edges} == {"is_part_of"}          # none rewritten
    assert Graph.validate_connection("COMP", "serCOMP", "is_part_of")  # a brick of its series
    # MICRO-PYA13: a sample from an OBSERVED component (the mortar of the
    # binder, a series), never from a documentary one
    assert Graph.validate_connection("sample", "COMP", "sampled_from")
    assert Graph.validate_connection("sample", "serCOMP", "sampled_from")
    assert not Graph.validate_connection("sample", "COMPD", "sampled_from")
    assert not Graph.validate_connection("sample", "serCOMPD", "sampled_from")
    # the documentary component keeps its edges, named now beside ComponentUnit
    assert Graph.validate_connection("COMPD", "US", "is_part_of")
    assert Graph.validate_connection("serCOMPD", "USD", "is_part_of")


def test_the_translations_are_drafted_in_every_language():
    tr = _json("datamodel_translations.json")
    for klass in CLASSES.values():
        entry = tr["entries"][klass.__name__]
        for field in ("label", "description"):
            assert all(entry[field].get(lang) for lang in tr["languages"]), (klass, field)
    assert tr["entries"]["ComponentUnit"]["label"]["it"] == "Componente"


# ── the glyph ────────────────────────────────────────────────────────────────

def test_the_frame_of_the_family_and_the_sign_in_the_corner_approved():
    """Drafts in 1.6.80; approved by E.D. on 1 Jan 2027 (MICRO-PYA13, 1.6.81)."""
    vr = _json("em_visual_rules.json")
    ns = vr["node_styles"]
    assert (ns["COMP"]["style"]["shape"], ns["COMP"]["style"]["border_color"]) == \
        (ns["RSF"]["style"]["shape"], ns["RSF"]["style"]["border_color"])
    assert (ns["serCOMP"]["style"]["shape"], ns["serCOMP"]["style"]["border_color"]) == \
        (ns["serSU"]["style"]["shape"], ns["serSU"]["style"]["border_color"])
    assert (ns["COMPD"]["style"]["shape"], ns["COMPD"]["style"]["border_color"]) == ("octagon", "#D86400")
    assert (ns["serCOMPD"]["style"]["shape"], ns["serCOMPD"]["style"]["border_color"]) == \
        (ns["serUSD"]["style"]["shape"], ns["serUSD"]["style"]["border_color"])
    for abbr in CLASSES:
        assert "draft" not in ns[abbr] and ns[abbr]["2d_file_vect"] == f"src/2D/{abbr}.svg"
        svg = (CONFIG / ns[abbr]["2d_file_vect"]).read_text("utf-8")
        assert "BOZZA" not in svg and "DRAFT" not in svg
    cm = vr["2d_render_glyph_types"]["corner_marks"]
    assert all(cm["by_type"][abbr] == "mark:component" for abbr in CLASSES)
    glyph = vr["2d_glyphs"]["mark:component"]
    assert not glyph.get("draft") and glyph["source"] == "src/2D/marks/component.svg"
    assert not cm["marks"]["mark:component"].get("draft")
    assert not (CONFIG / "src/2D/bozze/componente").exists()
    # no new shape; not a variant chosen by data
    assert not any(k.startswith(("COMP", "serCOMP")) for k in
                   vr["2d_render_glyph_types"]["variant_glyphs"])


# ── the lists ────────────────────────────────────────────────────────────────

def test_out_of_the_tabular_lists_by_default_and_a_way_to_include_it():
    g = _wall()
    assert [n.node_id for n in units(g)] == ["w"]
    assert {n.node_id for n in units(g, include_components=True)} == {"w", *CLASSES}


def test_the_units_sheet_of_the_xlsx(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from s3dgraphy.exporter.unified_xlsx_exporter import write_unified_xlsx
    g = _wall()
    write_unified_xlsx(g, str(tmp_path / "a.xlsx"))
    rows = [r[0] for r in openpyxl.load_workbook(tmp_path / "a.xlsx")["Units"].iter_rows(
        min_row=2, values_only=True) if r[0]]
    assert rows == ["USM1"]
    write_unified_xlsx(g, str(tmp_path / "b.xlsx"), include_components=True)
    rows = [r[0] for r in openpyxl.load_workbook(tmp_path / "b.xlsx")["Units"].iter_rows(
        min_row=2, values_only=True) if r[0]]
    assert len(rows) == 5


# ── GraphML ──────────────────────────────────────────────────────────────────

def test_the_marker_tells_a_component_from_the_frame_of_its_family():
    assert graphml_marker(ComponentUnit("a", "a")) == "_s3d_node_type:ComponentUnit"
    assert graphml_marker(ReusedSpecialFind("r", "r")) is None
    assert class_of_marker("SeriesOfComponentUnit", SeriesOfStratigraphicUnit) is SeriesOfComponentUnit
    assert class_of_marker("ExtractorNode", ReusedSpecialFind) is ReusedSpecialFind
    assert class_of_marker(None, ReusedSpecialFind) is ReusedSpecialFind
    # the orange octagon is the documentary component's frame, and nothing else's
    assert convert_shape2type("octagon", "#D86400")[0] == "COMPD"
    assert convert_shape2type("octagon", "#9B3333")[0] == "RSF"


def test_there_and_back_through_graphml(tmp_path):
    from s3dgraphy.exporter.graphml import GraphMLExporter
    from s3dgraphy.importer.import_graphml import GraphMLImporter
    g = _wall()
    g.add_node(ReusedSpecialFind("rsf", "RSF9"))
    g.add_edge("rsf-in", "rsf", "w", "is_part_of")
    out = tmp_path / "a.graphml"
    GraphMLExporter(g).export(str(out))
    back = GraphMLImporter(str(out), Graph("b")).parse()
    by_name = {n.name: n for n in back.nodes}
    for abbr, klass in CLASSES.items():
        assert type(by_name[f"USM1 {abbr}"]) is klass, abbr
        assert "_s3d_node_type" not in (by_name[f"USM1 {abbr}"].description or "")
    assert type(by_name["RSF9"]) is ReusedSpecialFind


# ── grammar 1.13 · link_from_act ─────────────────────────────────────────────

@pytest.mark.parametrize("column, words", [
    ({"link_from_act": "excavation", "property_name": "color"}, "only a linked entity"),
    ({"cidoc": "crm:E74_Group", "link_cidoc": "crm:P14_carried_out_by",
      "link_from_act": "Scavo 2020"}, "kind of the act"),
])
def test_link_from_act_written_wrong_is_explained(column, words):
    from s3dgraphy.mappings.authoring import validate_mapping
    m = {"name": "x", "version": "1", "table_settings": {"format_type": "sqlite",
                                                          "table_name": "us_table"},
         "column_mappings": {"us": {"is_id": True, "node_type": "US"}, "s": column}}
    assert any(words in e for e in validate_mapping(m)["errors"])


def test_p14_from_the_act_is_a_cidoc_relation_and_no_warning():
    from s3dgraphy.mappings.authoring import validate_mapping
    m = {"name": "x", "version": "1", "table_settings": {"format_type": "sqlite",
                                                          "table_name": "us_table"},
         "column_mappings": {"us": {"is_id": True, "node_type": "US"},
                             "s": {"cidoc": "crm:E74_Group",
                                   "link_cidoc": "crm:P14_carried_out_by"}}}
    report = validate_mapping(m)
    assert any("generic_connection" in w for w in report["warnings"])
    m["column_mappings"]["s"]["link_from_act"] = "excavation"
    report = validate_mapping(m)
    assert report["ok"] and not any("generic_connection" in w for w in report["warnings"])
