"""MICRO-PYA10 · three things the mapping grammar can say (1.12), for any
provider, read there and back: the sub-units of a row (``sub_units``), a column
of one type of unit only (``when_unit_type``), and the way back of a column
that makes a CIDOC entity. The mapping is a small one of an invented table's
columns on ``us_table``, never the package of a partner.

MICRO-PYA12 (grammar 1.13, E.D. 30 Dec 2026 and 1 Jan 2027): a sub-unit is a
COMPONENT with an opaque id, recognised on the way back from the connector
(``is_part_of`` the unit) and its definition; one measure from two columns
(the column of the type first, the other its fallback); ``altezza_max`` is the
thickness; P14 leaves from the unit's act (``link_from_act``)."""
import copy
import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.exporter.rdf_exporter import export_single_graph_to_rdf
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.importer.rdf_importer import import_rdf
from s3dgraphy.mappings import annotations, contract, row_rules
from s3dgraphy.mappings.authoring import apply_mapping, linked_columns, validate_mapping
from s3dgraphy.components import containers_of, is_component, parts_of
from s3dgraphy.mappings.sub_units import is_sub_unit, says_of_graph, sub_id
from s3dgraphy.nodes.stratigraphic_node import (ComponentUnit, SeriesOfComponentUnit,
                                                SeriesOfStratigraphicUnit, StratigraphicUnit)
from s3dgraphy.rapporti import serialize_rapporti_from_edges
from s3dgraphy.sync.graph_ingestor import GraphIngestor
from s3dgraphy.sync.graph_projector import _is_us_node, _part_graph
from s3dgraphy.unit_row import RowReader, returned_columns, way_back

from tests.sync._uuid_backfill import add_columns, backfill_uuids

FIXTURE = Path(__file__).parent / "fixtures" / "mini_volterra.sqlite"
SITO = "TestSite"
NEW = ("materiali_lat", "colore_lat", "tipo_legante_usm", "col_legante",
       "lunghezza_max", "lunghezza_usm", "altezza_min", "altezza_max", "altezza_usm",
       "soprintendenza")

MAPPING = {
    "name": "three constructs", "version": "1.0",
    "table_settings": {"format_type": "sqlite", "table_name": "us_table",
                       "node_name_template": "{area}.{unita_tipo}{us}"},
    "column_mappings": {
        "us": {"is_id": True, "node_type": "US"},
        "node_uuid": {"is_passthrough": True},
        "sito": {"is_filter": True},
        "lunghezza_max": {"property_name": "Length"},
        "lunghezza_usm": {"property_name": "Length", "when_unit_type": ["USM"]},
        "altezza_min": {"property_name": "Height", "range_limit": "min"},
        "altezza_max": {"property_name": "Thickness"},
        "altezza_usm": {"property_name": "Height", "when_unit_type": "USM"},
        "soprintendenza": {"cidoc": "crm:E74_Group",
                           "link_cidoc": "crm:P14_carried_out_by",
                           "link_from_act": "excavation"}},
    "sub_units": [
        {"name": "laterizi", "display_name": "Laterizi", "node_type": "serCOMP",
         "edge_type": "is_part_of", "when_unit_type": ["USM"], "column_mappings": {
             "materiali_lat": {"property_name": "material_type"},
             "colore_lat": {"property_name": "color"}}},
        {"name": "legante", "column_mappings": {
            "tipo_legante_usm": {"property_name": "material_type"},
            "col_legante": {"property_name": "color", "cell_format": "list"}}}]}

WALL = {"unita_tipo": "WSU", "materiali_lat": "Laterizio", "colore_lat": "Rosso",
        "tipo_legante_usm": "Malta", "col_legante": "[['Bianco'], ['Grigio']]",
        "lunghezza_max": "2.45", "lunghezza_usm": "4.7", "altezza_min": "0.18",
        "altezza_max": "0.42", "altezza_usm": "1.9", "soprintendenza": "SABAP Test"}
LAYER = {"lunghezza_max": "3.1", "altezza_min": "0.1", "altezza_max": "0.3",
         "colore_lat": "Rosso", "soprintendenza": "SABAP Test"}


def _db(tmp_path, wall=WALL, layer=LAYER):
    """mini_volterra with US 1 a wall and US 2 a layer, the other cells empty."""
    db = tmp_path / "a.sqlite"
    shutil.copyfile(FIXTURE, db)
    add_columns(db)
    backfill_uuids(db)
    c = sqlite3.connect(db)
    have = {r[1] for r in c.execute("PRAGMA table_info(us_table)")}
    for col in NEW:
        if col not in have:
            c.execute(f"ALTER TABLE us_table ADD COLUMN {col} TEXT")
    c.execute("UPDATE us_table SET " + ", ".join(f"{col}=NULL" for col in NEW))
    for us, cells in (("1", wall), ("2", layer)):
        c.execute("UPDATE us_table SET " + ", ".join(f"{k}=?" for k in cells)
                  + " WHERE sito=? AND us=?", [*cells.values(), SITO, us])
    c.commit()
    c.close()
    return db


def _rows(db):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    # the moment of the last change is the database's own, not a value
    out = {str(r["us"]): {k: r[k] for k in r.keys() if k != "last_modified_timestamp"}
           for r in c.execute("SELECT * FROM us_table WHERE sito=?", (SITO,))}
    c.close()
    return out


def _import(db, mapping=MAPPING):
    out = apply_mapping(mapping, str(db), mode="bake", options={"site": SITO})
    assert out["ok"], out["errors"]
    return out["graph"], out["warnings"]


def _write(graph, db, mapping=MAPPING, **kw):
    ingestor = GraphIngestor()
    ingestor._mapping = mapping
    return ingestor.populate_list(graph, db, sito=SITO, **kw)


def _unit(graph, us):
    return next(n for n in graph.nodes if isinstance(n, StratigraphicUnit)
                and not is_sub_unit(n) and str(n.name).endswith(us)
                and str(n.name)[-len(us) - 1:-len(us)].isalpha())


def _values(graph, node):
    return sorted((p.property_type, str(p.value)) for p in
                  RowReader(graph, MAPPING)._targets(node, "has_property"))


def _bad(change):
    m = copy.deepcopy(MAPPING)
    change(m)
    report = validate_mapping(m)
    return report["errors"]


# ── 1 · the sub-units ────────────────────────────────────────────────────────

def test_the_mapping_holds():
    report = validate_mapping(MAPPING)
    assert report["ok"], report["errors"]
    assert contract.check_targets(MAPPING) == []
    assert set(annotations.mapped_columns(MAPPING)) >= {"materiali_lat", "col_legante"}


def test_the_columns_of_a_part_make_a_component_inside_the_unit(tmp_path):
    g, warnings = _import(_db(tmp_path))
    wall = _unit(g, "1")
    subs = {n.node_id: n for n in g.nodes if is_sub_unit(n)}
    # PYA12: stable and opaque ids, nothing of the wall's id in them
    assert set(subs) == {sub_id(wall.node_id, "laterizi"), sub_id(wall.node_id, "legante")}
    assert not any(wall.node_id in i or "::" in i for i in subs)
    bricks = subs[sub_id(wall.node_id, "laterizi")]
    binder = subs[sub_id(wall.node_id, "legante")]
    assert type(bricks) is SeriesOfComponentUnit and type(binder) is ComponentUnit
    assert bricks.name == f"{wall.name} Laterizi" and containers_of(g, bricks) == [wall]
    # the component says which group it is: its definition
    assert says_of_graph(g, bricks) == ("Laterizi", None)
    assert says_of_graph(g, binder) == ("legante", None)
    assert _values(g, bricks) == [("color", "Rosso"), ("definition", "Laterizi"),
                                  ("material_type", "Laterizio")]
    assert [e.edge_type for e in g.edges if e.edge_source == bricks.node_id
            and e.edge_target == wall.node_id] == ["is_part_of"]
    # nothing in its data, and the material of the bricks is not of the wall
    assert not getattr(bricks, "data", None)
    assert "material_type" not in dict(_values(g, wall))
    # the layer has a colour of bricks: said, not read
    assert any("colore_lat on US (1 rows)" in w for w in warnings)


def test_a_part_nobody_described_is_not_born_and_an_import_repeats(tmp_path):
    g, _ = _import(_db(tmp_path, {**WALL, "materiali_lat": "", "colore_lat": None}))
    assert [says_of_graph(g, n)[0] for n in g.nodes if is_sub_unit(n)] == ["legante"]
    again, _ = _import(tmp_path / "a.sqlite")
    ids = lambda graph: {n.node_id for n in graph.nodes if is_component(n)
                         or n.node_id.startswith("entity::")}
    assert ids(g) == ids(again)


def test_a_sub_unit_is_no_row_no_relation_and_not_counted(tmp_path):
    db = _db(tmp_path)
    g, _ = _import(db)
    reader = RowReader(g, MAPPING)
    subs = [n for n in g.nodes if is_sub_unit(n)]
    assert subs and all(reader.columns(n) == {} and not _is_us_node(n) for n in subs)
    before = _rows(db)
    result = _write(g, db, dry_run=True)
    assert (result.inserted, result.updated) == (0, 0), result.conflicts
    said = str(serialize_rapporti_from_edges(g, SITO, inverse=True))
    assert "Laterizi" not in said and "SABAP" not in said
    assert _rows(db) == before


def test_the_quale_of_a_part_goes_back_to_its_column(tmp_path):
    db = _db(tmp_path)
    g, _ = _import(db)
    bricks = g.find_node_by_id(sub_id(_unit(g, "1").node_id, "laterizi"))
    prop = next(p for p in g.get_property_nodes_for_node(bricks.node_id)
                if p.property_type == "color")
    prop.value = "Giallo"
    before = _rows(db)
    _write(g, db)
    after = _rows(db)
    assert after["1"]["colore_lat"] == "Giallo"
    before["1"]["colore_lat"] = "Giallo"
    assert after == before


def test_a_unit_drawn_by_hand_in_a_wall_is_a_unit(tmp_path):
    """PYA12: a serSU in a wall is a unit (a row of its own), not a component."""
    g, _ = _import(_db(tmp_path))
    course = SeriesOfStratigraphicUnit("a-uuid", "serSU77", "")
    g.add_node(course)
    g.add_edge("e", "a-uuid", _unit(g, "1").node_id, "is_part_of")
    assert not is_sub_unit(course) and _is_us_node(course)
    assert RowReader(g, MAPPING).columns(course)          # a row


def _hand_made(g, wall, kind, words=None, node_id="hand"):
    from s3dgraphy.nodes.property_node import PropertyNode
    node = kind(node_id, f"{wall.name} a mano", "")
    g.add_node(node)
    g.add_edge(f"{node_id}-in", node_id, wall.node_id, "is_part_of")
    if words:
        g.add_node(PropertyNode(f"{node_id}_d", "definition", value=words,
                                property_type="definition"))
        g.add_edge(f"{node_id}-d", node_id, f"{node_id}_d", "has_property")
    g.add_node(PropertyNode(f"{node_id}_c", "color", value="Nero", property_type="color"))
    g.add_edge(f"{node_id}-c", node_id, f"{node_id}_c", "has_property")
    return node


def test_a_component_drawn_by_hand_is_recognised_by_its_connector(tmp_path):
    """PYA12: no id to read — the connector and the definition say it."""
    db = _db(tmp_path, {**WALL, "materiali_lat": None, "colore_lat": None})
    g, _ = _import(db)
    wall = _unit(g, "1")
    _hand_made(g, wall, SeriesOfComponentUnit, " laterizi ")      # case and spaces aside
    reader = RowReader(g, MAPPING)
    assert reader.columns(wall)["colore_lat"] == "Nero" and reader.loose_components == {}
    # importing again fills it, never a second beside it
    c = sqlite3.connect(db)
    c.execute("UPDATE us_table SET colore_lat='Rosso' WHERE sito=? AND us='1'", (SITO,))
    c.commit()
    c.close()
    from s3dgraphy.mappings import sub_units as S
    class Imp:                                   # the importer's seam, with this graph
        graph, mapping, warnings = g, MAPPING, []
        def _not_of_this_type(self, *a): pass
        def _process_pyarchinit_properties(self, row, node, columns):
            self.filled = node
    imp = Imp()
    S.make(imp, {"colore_lat": "Rosso"}, wall)
    assert imp.filled.node_id == "hand"
    assert len(parts_of(g, wall.node_id)) == 2           # the binder, and the hand-made bricks


def test_a_component_without_definition_only_where_its_type_leaves_one_group(tmp_path):
    g, _ = _import(_db(tmp_path, {**WALL, "materiali_lat": None, "colore_lat": None,
                                  "tipo_legante_usm": None, "col_legante": None}))
    wall = _unit(g, "1")
    _hand_made(g, wall, SeriesOfComponentUnit)                # only laterizi is a serCOMP
    assert RowReader(g, MAPPING).columns(wall)["colore_lat"] == "Nero"
    m = copy.deepcopy(MAPPING)
    m["sub_units"][1]["node_type"] = "serCOMP"                # now two groups are possible
    reader = RowReader(g, m)
    assert "colore_lat" not in reader.columns(wall) and reader.loose_components == {"hand": wall.node_id}


def test_a_component_no_group_recognises_is_no_row_and_is_counted(tmp_path):
    g, _ = _import(_db(tmp_path))
    wall = _unit(g, "1")
    plaster = _hand_made(g, wall, ComponentUnit, "Intonaco")
    reader = RowReader(g, MAPPING)
    assert reader.columns(plaster) == {} and not _is_us_node(plaster)
    reader.columns(wall)
    assert reader.loose_components == {"hand": wall.node_id}


def test_a_part_goes_with_its_unit_in_the_graph_of_its_trench(tmp_path):
    g, _ = _import(_db(tmp_path))
    wall, layer = _unit(g, "1"), _unit(g, "2")
    inside = lambda part: sum(is_sub_unit(n) for n in part.nodes)
    assert inside(_part_graph(g, {wall.node_id}, set(), "a")) == 2
    assert inside(_part_graph(g, {layer.node_id}, set(), "b")) == 0


@pytest.mark.parametrize("change, words", [
    (lambda m: m["sub_units"][0].update(name="I Laterizi"), "short word"),
    (lambda m: m["sub_units"][1].update(name="laterizi"), "would be one node"),
    (lambda m: m["sub_units"][0].update(node_type="DocumentNode"), "not a component"),
    (lambda m: m["sub_units"][0].update(node_type="serSU"), "the serSU of 1.12 is serCOMP"),
    (lambda m: m["sub_units"][1].update(definition="LATERIZI"), "could not tell their components"),
    (lambda m: m["sub_units"][1].update(definition={"words": "x"}), "definition is what"),
    (lambda m: m["sub_units"][0].update(edge_type="has_author"), "does not allow"),
    (lambda m: m["sub_units"][0].update(column_mappings={}), "never be born"),
    (lambda m: m["sub_units"][0].update(colour="red"), "'colour' is not one of"),
    (lambda m: m["sub_units"][0].update(when_unit_type=["MURO"]), "not a unit type"),
    (lambda m: m["sub_units"][0]["column_mappings"].update(us={"property_name": "color"}),
     "not of both"),
    (lambda m: m["sub_units"][0]["column_mappings"].update(x={"property_name": "Color"}),
     "could not tell"),
    (lambda m: m["sub_units"][0]["column_mappings"].update(x={"node_type": "AuthorNode"}),
     "one of its qualia"),
    (lambda m: m.update(sub_units={"laterizi": {}}), "is a list of sub-units"),
])
def test_a_sub_unit_written_wrong_is_explained(change, words):
    errors = _bad(change)
    assert any(words in e for e in errors), errors


def test_a_quale_the_language_does_not_have_is_refused_in_a_part_too():
    m = copy.deepcopy(MAPPING)
    m["sub_units"][0]["column_mappings"]["colore_lat"]["property_name"] = "impasto"
    assert any("sub-unit 'laterizi'" in e and "'impasto'" in e for e in contract.check_targets(m))
    m = copy.deepcopy(MAPPING)
    m["excluded_columns"] = {"colore_lat": {"notes": [{"text": "x", "status": "certain"}]}}
    assert any("colore_lat" in e and "also in sub_units" in e for e in contract.check_targets(m))


# ── 2 · a column of one type of unit ─────────────────────────────────────────

def test_a_column_is_read_on_its_type_and_takes_the_place_of_the_other(tmp_path):
    g, warnings = _import(_db(tmp_path))
    wall, layer = _unit(g, "1"), _unit(g, "2")
    assert dict(_values(g, wall))["length"] == "4.7"
    assert dict(_values(g, wall))["height"] == "1.9"
    assert dict(_values(g, layer))["length"] == "3.1"
    reader = RowReader(g, MAPPING)
    on_wall, on_layer = reader.columns(wall), reader.columns(layer)
    assert on_wall["lunghezza_usm"] == "4.7" and "lunghezza_max" not in on_wall
    assert "altezza_min" not in on_wall and on_wall["altezza_usm"] == "1.9"
    assert on_layer["lunghezza_max"] == "3.1" and "lunghezza_usm" not in on_layer
    assert "altezza_usm" not in on_layer and str(on_layer["altezza_max"]) == "0.3"
    # the length of every unit, on a wall, is not read: it is said
    # PYA12: one measure — on a wall both filled, the wall's is read, and said
    assert any("lunghezza_usm over lunghezza_max on USM (1 rows)" in w for w in warnings)
    assert not any("lunghezza_max on USM" in w for w in warnings if "not read" in w)
    # the minimum height is a limit, not the wall's height: not read on a wall
    assert any("altezza_min on USM (1 rows)" in w for w in warnings)
    # altezza_max is the thickness (PYA12), of every unit
    assert dict(_values(g, wall))["thickness"] == "0.42"
    assert str(on_wall["altezza_max"]) == "0.42"


def test_one_measure_the_other_column_is_read_when_the_first_is_empty(tmp_path):
    g, warnings = _import(_db(tmp_path, {**WALL, "lunghezza_usm": None}))
    assert dict(_values(g, _unit(g, "1")))["length"] == "2.45"
    assert not any("lunghezza" in w for w in warnings)
    g, warnings = _import(_db(tmp_path, {**WALL, "lunghezza_max": "4.70"}))   # the same number
    assert dict(_values(g, _unit(g, "1")))["length"] == "4.7"
    assert not any("lunghezza" in w for w in warnings)


def test_a_measure_changed_goes_to_the_column_of_the_type(tmp_path):
    db = _db(tmp_path)
    g, _ = _import(db)
    for us, value in (("1", "5.5"), ("2", "6.6")):
        g.find_node_by_id(f"{_unit(g, us).node_id}_Length").value = value
    _write(g, db)
    rows = _rows(db)
    assert (rows["1"]["lunghezza_usm"], rows["1"]["lunghezza_max"]) == (5.5, 2.45)
    assert (rows["2"]["lunghezza_usm"], rows["2"]["lunghezza_max"]) == (None, 6.6)


def test_a_graph_older_than_the_rule_does_not_write_one_column_over_the_other(tmp_path):
    db = _db(tmp_path)
    older = copy.deepcopy(MAPPING)
    for col in ("lunghezza_usm", "altezza_usm"):
        older["column_mappings"].pop(col)
    g, _ = _import(db, older)
    result = _write(g, db, dry_run=True)
    assert result.updated == 0, result.conflicts


@pytest.mark.parametrize("change, words", [
    (lambda c: c["lunghezza_usm"].update(when_unit_type=[]), "is the code of a unit type"),
    (lambda c: c["lunghezza_usm"].update(when_unit_type=["Muro"]), "Muro is not a unit type"),
    (lambda c: c["us"].update(when_unit_type="USM"), "read on every row"),
    (lambda c: c.update(x={"property_name": "Length", "when_unit_type": ["WSU"]}),
     "already gives 'Length' on USM"),
    (lambda c: c["lunghezza_usm"].update(by_unit_kind={"masonry": {"property_name": "Width"}}),
     "keep one of the two"),
])
def test_a_type_written_wrong_is_explained(change, words):
    errors = _bad(lambda m: change(m["column_mappings"]))
    assert any(words in e for e in errors), errors


# ── 3 · a column that makes a CIDOC entity ───────────────────────────────────

def test_an_entity_is_made_once_and_its_name_goes_back(tmp_path):
    db = _db(tmp_path)
    g, warnings = _import(db)
    groups = [n for n in g.nodes if n.node_type == "crm:E74_Group"]
    assert [n.name for n in groups] == ["SABAP Test"]
    # PYA12: P14 is a CIDOC relation from the unit's excavation (an E7), no
    # generic_connection, no warning
    links = [e for e in g.edges if e.edge_target == groups[0].node_id]
    assert {e.edge_type for e in links} == {"crm:P14_carried_out_by"}
    acts = {g.find_node_by_id(e.edge_source) for e in links}
    assert {type(a).__name__ for a in acts} == {"ActivityNodeGroup"}
    assert {a.data["act_kind"] for a in acts} == {"excavation"}
    for us in ("1", "2"):
        assert any(e.edge_type == "is_in_activity" and e.edge_source == _unit(g, us).node_id
                   and g.find_node_by_id(e.edge_target) in acts for e in g.edges)
    assert not any("generic_connection" in w and "soprintendenza" in w for w in warnings)
    assert way_back(MAPPING)["soprintendenza"] == "entity"
    assert "soprintendenza" in returned_columns(MAPPING)
    groups[0].name = "SABAP Nuova"
    before = _rows(db)
    _write(g, db)
    after = _rows(db)
    assert after["1"]["soprintendenza"] == after["2"]["soprintendenza"] == "SABAP Nuova"
    for us in ("1", "2"):
        before[us]["soprintendenza"] = "SABAP Nuova"
    assert after == before


@pytest.mark.parametrize("column", [
    {"cidoc": "crm:E74_Group", "link_cidoc": "crm:P49_has_former_or_current_keeper"},
    {"cidoc": "crm:E74_Group", "link_edge_type": "generic_connection", "separator": ";"},
    {"cidoc": "crm:E53_Place", "link_cidoc": "crm:P53_has_former_or_current_location"},
    {"cidoc": "crm:E57_Material", "link_cidoc": "crm:P45_consists_of", "is_linked_entity": True},
    {"cidoc": "crm:E74_Group", "link_cidoc": "crm:P14_carried_out_by"},
    {"cidoc": "crm:E74_Group", "link_cidoc": "crm:P14_carried_out_by", "link_from_act": "recording"},
])
def test_every_column_of_this_kind_goes_back(tmp_path, column):
    m = copy.deepcopy(MAPPING)
    m["column_mappings"]["soprintendenza"] = column
    cell = "Uno; Due" if "separator" in column else "Uno"
    db = _db(tmp_path, {**WALL, "soprintendenza": cell})
    g, _ = _import(db, m)
    assert _write(g, db, m, dry_run=True).updated == 0
    c = sqlite3.connect(db)
    c.execute("UPDATE us_table SET soprintendenza=NULL")
    c.commit()
    c.close()
    _write(g, db, m)
    assert row_rules.cell_items(_rows(db)["1"]["soprintendenza"], ";") == cell.split("; ")


def test_two_columns_the_graph_cannot_tell_apart_are_said_and_not_written(tmp_path):
    m = copy.deepcopy(MAPPING)
    m["column_mappings"]["colore_x"] = {"cidoc": "crm:E74_Group",       # PYA12: from the act too
                                        "link_cidoc": "crm:P14_carried_out_by",
                                        "link_from_act": "excavation"}
    report = validate_mapping(m)
    assert report["ok"] and any("writes neither" in w for w in report["warnings"])
    assert {way_back(m)[c] for c in ("colore_x", "soprintendenza")} == {"none"}


def test_a_column_with_another_role_is_not_an_entity():
    m = {"column_mappings": {
        "a": {"cidoc": "crm:E74_Group", "link_cidoc": "crm:P14_carried_out_by"},
        "b": {"cidoc": "crm:E74_Group", "link_cidoc": "crm:P14_carried_out_by",
              "is_linked_entity": False},
        "c": {"node_type": "SampleNode", "link_edge_type": "sampled_from"}}}
    assert list(linked_columns(m)) == ["a"]


# ── the whole way ────────────────────────────────────────────────────────────

def test_there_and_back_through_the_file_and_into_an_empty_table(tmp_path):
    db = _db(tmp_path)
    before = _rows(db)
    g, _ = _import(db)
    back, _ = parse_emjson(json.loads(json.dumps(build_emjson(g))))
    result = _write(back, db, dry_run=True)
    assert (result.inserted, result.updated) == (0, 0), result.conflicts
    c = sqlite3.connect(db)
    c.execute("DELETE FROM us_table WHERE sito=?", (SITO,))
    c.commit()
    c.close()
    _write(back, db)
    after = _rows(db)
    assert set(after) == set(before)
    # what is not of the unit's type was not read, and is the only thing missing
    # (PYA12: altezza_max is the thickness, and comes back)
    unread = {("1", "lunghezza_max"), ("1", "altezza_min"), ("2", "colore_lat")}
    for us in ("1", "2"):
        for col in NEW:
            if (us, col) not in unread:
                a, b = after[us][col], before[us][col]
                assert row_rules.is_empty(a) and row_rules.is_empty(b) or a == b, (us, col)


def test_a_table_of_records_has_no_parts_and_no_types():
    errors = _bad(lambda m: m["table_settings"].update(reader="records"))
    assert any("only a unit has sub-units" in e for e in errors)
    assert any("when_unit_type is of a table of units" in e for e in errors)


def test_a_wall_with_its_parts_in_the_graphml_of_the_sync(tmp_path, monkeypatch):
    """The wall is a container: its relations keep their type, its parts their
    names (they came back as generic_connection, with the label of the wall)."""
    from s3dgraphy.graph import Graph
    from s3dgraphy.importer.import_graphml import GraphMLImporter
    from s3dgraphy.mappings import mapping_registry
    from s3dgraphy.sync.graphml_writer import export_graphml
    monkeypatch.setattr(mapping_registry, "load_mapping", lambda *a, **k: MAPPING)
    out = tmp_path / "a.graphml"
    export_graphml(_db(tmp_path), "pyarchinit_us_mapping", out, site_filter=SITO)
    g = GraphMLImporter(str(out), Graph("g")).parse()
    subs = [n for n in g.nodes if is_sub_unit(n)]
    assert len(subs) == 2 and {type(n) for n in subs} == {ComponentUnit, SeriesOfComponentUnit}
    walls = {w.node_id for n in subs for w in containers_of(g, n)}
    about = [e.edge_type for e in g.edges if walls & {e.edge_source, e.edge_target}]
    assert about.count("is_part_of") == 2 and "generic_connection" not in about
    assert set(about) & {"overlies", "is_after", "cuts", "abuts", "fills"}, about
    assert "Laterizi<" in out.read_text(encoding="utf-8")


def test_the_parts_travel_in_rdf(tmp_path):
    g, _ = _import(_db(tmp_path))
    out = tmp_path / "a.ttl"
    export_single_graph_to_rdf(g, str(out))
    (back, *_), _w = import_rdf(str(out))
    wall = _unit(g, "1")
    bricks = back.find_node_by_id(sub_id(wall.node_id, "laterizi"))
    assert type(bricks) is SeriesOfComponentUnit and is_sub_unit(bricks)
    assert _values(back, bricks) == [("color", "Rosso"), ("definition", "Laterizi"),
                                     ("material_type", "Laterizio")]
