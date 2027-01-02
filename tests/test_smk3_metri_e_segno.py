"""MICRO-SMK3 (E.D., 1 Jan 2027) · metres by default in the graph (17:06), the mark
on the value a model wrote (15:38, question 1 of SMK1), the description of
is_part_of (question 2 of CFP1) and the line of the reviser in the visual rules
(question 1 of EMStudio's PT184)."""
import json

import pytest
from openpyxl import Workbook

from s3dgraphy import api, data_to_nodes as D
from s3dgraphy.ai_validation import ai_marker, export_view, is_ai_assisted
from s3dgraphy.datamodel import JSON_CONFIG
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
from s3dgraphy.quantities import (GRAPH_UNIT, declare_graph_unit, default_unit, graph_unit,
                                  same_quantity)
from s3dgraphy.value_range import declared_unit, range_unit, set_range, shown_value

BRUNO = "0000-0002-1694-233X"


def _json(name):
    return json.loads((JSON_CONFIG / name).read_text("utf-8"))


def _geo(g):
    return next(n for n in g.nodes if n.node_type == "geo_position")


# ── 1 · metres by default ───────────────────────────────────────────────────

def test_a_graph_that_says_nothing_is_in_metres():
    assert GRAPH_UNIT == "m"
    assert graph_unit(None) == "m"
    g = Graph(graph_id="g")
    assert "measure_unit" not in _geo(g).data
    assert graph_unit(g) == "m"
    # a graph without its GeoPositionNode is in metres too
    g.remove_node(_geo(g).node_id)
    assert graph_unit(g) == "m"
    assert declare_graph_unit(g, "m") is None


def test_the_declaration_sits_on_the_geoposition_and_travels_in_em_json():
    g = Graph(graph_id="g")
    g.add_node(StratigraphicUnit(node_id="US1", name="US1", description=""))
    assert declare_graph_unit(g, "cm") == "cm"
    assert _geo(g).data["measure_unit"] == "cm" and graph_unit(g) == "cm"
    doc = json.loads(json.dumps(api.graph_to_emjson(g), default=str))
    back, _ = api.load_emjson(doc)
    assert graph_unit(back) == "cm"
    # metres need no saying: declaring them takes the key away
    assert declare_graph_unit(g, "m") is None and "measure_unit" not in _geo(g).data
    with pytest.raises(ValueError):
        declare_graph_unit(g, "kg")
    # an unknown declaration is not read: metres
    _geo(g).data["measure_unit"] = "parsec"
    assert graph_unit(g) == "m"


def test_the_declaration_is_not_the_unit_of_the_coordinates():
    """The key is declared in the datamodel, apart from epsg and ResourceNode.unit."""
    nodes = _json("s3Dgraphy_node_datamodel.json")
    geo = json.dumps(nodes).split('"GeoPositionNode": {', 1)[1]
    assert '"measure_unit": {"rdf": "em:measureUnit", "note": "1.6.117 (MICRO-SMK4' in geo   # in RDF since 1.6.117
    assert "1.6.116 (MICRO-SMK3" in geo
    assert "NOT the unit of the coordinates" in geo
    assert "data.unit is written ONLY WHEN THE UNIT DIFFERS from the unit of the graph" in json.dumps(nodes)
    # a declared key: writing it gives no undeclared-data warning
    import warnings
    g = Graph(graph_id="g")
    declare_graph_unit(g, "mm")
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        api.graph_to_emjson(g)
    assert not [w for w in seen if "measure_unit" in str(w.message)]


def test_the_qualia_declare_their_default_unit():
    q = _json("em_qualia_types.json")
    assert q["metadata"]["version"] == "1.6.43"
    assert default_unit("length") == "m" and default_unit("thickness") == "m"
    assert default_unit("elevation") == "m" and default_unit("depth_top") == "m"
    assert default_unit("area") == "m2" and default_unit("footprint_area") == "m2"
    assert default_unit("volume") == "m3"
    # no physical length: no default
    for quale in ("weight", "porosity", "orientation", "duration", "finds_count", "material_type"):
        assert default_unit(quale) is None, quale
    # the declared unit of the graph takes the place of metres, its square and cube
    g = Graph(graph_id="g")
    declare_graph_unit(g, "cm")
    assert (default_unit("width", g), default_unit("area", g), default_unit("volume", g)) == ("cm", "cm2", "cm3")


def test_a_value_without_a_unit_is_the_same_quantity_in_metres():
    assert same_quantity("2.1", None, "2.1", "m")
    assert same_quantity("2.1", "m", "2.1", None)
    assert same_quantity("2.1", None, "210", "cm")
    assert not same_quantity("2.1", None, "2.1", "cm")
    assert same_quantity("3", None, "3", "m2") and same_quantity("0.5", None, "500", "l")
    # beside another dimension a missing unit is not guessed
    assert not same_quantity("2", None, "2", "kg")
    # the declared unit of the graph
    g = Graph(graph_id="g")
    declare_graph_unit(g, "cm")
    assert same_quantity("210", None, "2.1", "m", graph=g)
    assert not same_quantity("2.1", None, "2.1", "m", graph=g)


def _prop(quale, **data):
    p = PropertyNode(node_id=f"p_{quale}", name=quale, property_type=quale, value="", description="")
    p.data.update(data)
    return p


def test_range_unit_reads_the_default_when_the_unit_is_missing():
    p = _prop("height")
    set_range(p, min=2.7, max=3.2)
    assert declared_unit(p) is None and range_unit(p) == "m"
    assert shown_value(p, lang="en", unit=True) == "2.70–3.20 m"
    assert range_unit(_prop("height", unit="cm")) == "cm"
    assert range_unit(_prop("height", units="ft")) == "ft"           # the plural, still read
    assert range_unit(_prop("weight")) is None
    g = Graph(graph_id="g")
    declare_graph_unit(g, "cm")
    assert range_unit(p, g) == "cm"


def test_the_computed_values_keep_their_own_unit():
    """The annotation readers write their unit (the scene's, glTF metres): the
    constant is the fallback of the coordinates, not a second declaration."""
    from s3dgraphy.annotation import combiners
    from s3dgraphy.nodes import annotation_region_node as A
    assert A.DEFAULT_UNIT == "m" and combiners.DEFAULT_UNIT["length"] == "m"


# ── 1f, 2 · the StratiMiner importer ───────────────────────────────────────

_HEADERS = {
    "Units": ("ID", "TYPE", "NAME"),
    "Epochs": ("ID", "NAME", "START", "END", "COLOR"),
    "Claims": ("TARGET_ID", "PROPERTY_TYPE", "VALUE", "TARGET2_ID", "UNITS",
               "EXTRACTOR_1", "SOURCE_1", "AUTHOR_1", "EXTRACTOR_2", "SOURCE_2", "AUTHOR_2",
               "COMBINER_REASONING"),
    "Authors": ("ID", "KIND", "DISPLAY_NAME", "ORCID", "AFFILIATION", "LAUNCHED_BY"),
    "Documents": ("ID", "FILENAME", "TITLE", "YEAR", "AUTHOR_IDS"),
}
_AUTHORS = [
    ("A.01", "author", "Jane Roe", "", "ISPC-CNR", ""),
    ("AI.01", "extractor", "StratiMiner (Claude)", "", "", "A.01"),
    ("AI.02", "extractor", "StratiMiner (other)", "", "", ""),
]
_CLAIMS = [
    # target, quale, value, t2, units, ext1, src1, auth1, ext2, src2, auth2, combiner
    ("U1", "length", 14.5, "", "m", "14.5 m long (p. 3)", "D.01", "AI.01", "", "", "", ""),
    ("U1", "width", 60, "", "cm", "60 cm wide (p. 4)", "D.01", "AI.01", "", "", "", ""),
    ("U1", "height", 2, "", "", "two metres (p. 5)", "D.01", "A.01", "", "", "", ""),
    ("U1", "depth", 0.4, "", "m", "0.40 m (p. 6)", "D.01", "AI.01", "0.4 m (p. 7)", "D.01", "A.01", ""),
    ("U1", "thickness", 0.3, "", "", "0.3 (p. 8)", "D.01", "AI.01", "0.30 (p. 9)", "D.01", "AI.02",
     "both read the same"),
    ("U1", "area", 12, "", "m2", "12 m2 (p. 10)", "D.01", "AI.01", "", "", "A.01", ""),
]


def _import(tmp_path, claims=_CLAIMS):
    wb = Workbook()
    wb.remove(wb.active)
    rows = {"Units": [("U1", "US", "Wall West")], "Epochs": [], "Claims": claims,
            "Authors": _AUTHORS,
            "Documents": [("D.01", "report.pdf", "Excavation Report", "2024", "A.01")]}
    for name, header in _HEADERS.items():
        ws = wb.create_sheet(name)
        ws.append(header)
        for row in rows[name]:
            ws.append(row)
    # a VALUE column with an empty cell is read by pandas as floats
    ws = wb["Claims"]
    ws.append(("U1", "circumference", None, "", "", "", "", "", "", "", "", ""))
    path = tmp_path / "em_data.xlsx"
    wb.save(str(path))
    g, warnings, _ = api.em_data_to_graph(str(path), graph_id="smk3")
    return g, warnings


def _p(g, quale):
    return next(n for n in g.nodes if n.node_type == "property" and n.name == quale)


def _id(g, kind, name):
    return next(n for n in g.get_nodes_by_type(kind) if n.name == name).node_id


def test_the_importer_writes_data_unit_and_leaves_metres_out(tmp_path):
    g, _ = _import(tmp_path)
    length, width, area = _p(g, "length"), _p(g, "width"), _p(g, "area")
    for p in (length, width, area):
        assert "units" not in p.attributes and "units" not in p.data
    assert "unit" not in length.data and "unit" not in area.data          # m, m2: the unit of the graph
    assert width.data["unit"] == "cm"
    assert length.value == "14.5" and width.value == "60"                 # an integer stays one
    assert same_quantity(width.value, declared_unit(width), "0.6", None)
    # a graph in centimetres keeps the metres written
    from s3dgraphy.importer.unified_xlsx_importer import _is_graph_unit
    cm = Graph(graph_id="cm")
    declare_graph_unit(cm, "cm")
    assert not _is_graph_unit("m", cm) and _is_graph_unit("cm", cm) and _is_graph_unit("m2", Graph(graph_id="x"))


def test_the_xlsx_export_writes_the_unit_read_and_the_round_trip_keeps_it(tmp_path):
    g, _ = _import(tmp_path)
    out = tmp_path / "back.xlsx"
    from s3dgraphy.exporter.unified_xlsx_exporter import UnifiedXLSXExporter
    UnifiedXLSXExporter(g, include_unvalidated=True).write(str(out))     # forced: the values are the model's
    back, _, _ = api.em_data_to_graph(str(out), graph_id="back")
    assert _p(back, "width").data.get("unit") == "cm"
    assert "unit" not in _p(back, "length").data


def test_an_old_em_json_with_data_units_is_still_read():
    p = _prop("width", units="cm")
    assert declared_unit(p) == "cm" and range_unit(p) == "cm"
    p = PropertyNode(node_id="q", name="width", property_type="width", value="60", description="")
    p.attributes["units"] = "cm"
    assert declared_unit(p) == "cm"


def test_the_value_above_extractors_all_of_a_model_is_marked(tmp_path):
    g, _ = _import(tmp_path)
    ai1, ai2, jane = _id(g, "author_ai", "AI.01"), _id(g, "author_ai", "AI.02"), _id(g, "author", "A.01")
    length = _p(g, "length")
    assert ai_marker(length) == {"by": ai1, "launched_by": jane}            # the same by, the same launched_by
    said = D.authors_of(g, length.node_id)
    assert said["unverified"] and set(said["authors"]) == {ai1, jane}
    # out of the public exports until a person verifies
    view, rows = export_view(g)
    assert view.find_node_by_id(length.node_id) is None
    bruno = D.ensure_author(g, BRUNO, "Bruno").node_id
    api.verify(g, length.node_id, bruno, at="2027-01-01T18:00:00Z")
    said = D.authors_of(g, length.node_id)
    assert not said["unverified"] and set(said["authors"]) == {jane, bruno} and said["supported_by"] == [ai1]


def test_one_extractor_of_a_person_and_the_value_has_no_mark(tmp_path):
    g, _ = _import(tmp_path)
    assert not is_ai_assisted(_p(g, "height"))         # only a person
    assert not is_ai_assisted(_p(g, "depth"))          # a model and a person
    assert not is_ai_assisted(_p(g, "area"))           # a person declared the value itself


def test_extractors_of_two_models_the_first_is_by(tmp_path):
    g, _ = _import(tmp_path)
    ai1, jane = _id(g, "author_ai", "AI.01"), _id(g, "author", "A.01")
    thick = _p(g, "thickness")
    assert ai_marker(thick) == {"by": ai1, "launched_by": jane}
    assert D.authors_of(g, thick.node_id)["unverified"]


def test_the_template_and_the_prompt_are_untouched():
    cols = api.em_data_columns()
    assert "UNITS" in cols["Claims"] and "LAUNCHED_BY" not in cols["Authors"]


# ── 3 · the description of is_part_of ──────────────────────────────────────

def test_the_description_of_is_part_of_names_the_three_cases():
    c = _json("s3Dgraphy_connections_datamodel.json")
    assert c["s3Dgraphy_connections_model_version"] == "1.6.105"
    text = json.dumps(c, ensure_ascii=False)
    assert ("a reused element (RSF) in a wall, a find (SF) in a layer, tile fragments inside a "
            "reconstructed roof") in text
    assert "not chronological or stratigraphic: a Special Find reused inside a wall" not in text


# ── 4 · the line of the reviser ────────────────────────────────────────────

def test_the_reviser_has_its_line_in_the_visual_rules():
    vr = _json("em_visual_rules.json")
    assert vr["version"] == "1.6.82" and "MICRO-SMK3" in vr["_changelog"]["1.6.82"]
    ha = vr["edge_style"]["has_author"]
    rev = ha["role_modifiers"]["revisore"]
    assert (rev["width"], rev["opacity"]) == (0.5, 0.6)
    assert set(rev["description"]) == {"en", "it"}
    assert ha["style"] == {"color": "#DA70D6", "line_style": "dashed", "width": 1.5}
    # the role it names is the role the library reads
    from s3dgraphy.editorial import is_revision
    assert is_revision({"edge_type": "has_author", "attributes": {"role": "revisore"}})
