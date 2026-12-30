"""MICRO-PYA1 (E.D., 29 Dec 2026): the pyArchInit mapping in its community
package, the way back that reads the file, US 1.6.12, the warning on node.data.

* the registry prefers the installed package to the transition copy; the copy
  is what its source gives (digest; the sibling em-profiles, when it is there);
* the columns the way back writes are DERIVED from the mapping;
* a rule reverses itself: value, limits, definition and its description, list,
  sample codes, wall face / square, activity, work;
* nothing changed → nothing written; a column the file does not name is not
  touched;
* the undeclared keys of node.data: listed, removed on request, said.
"""
from __future__ import annotations

import copy
import json
import shutil
import sqlite3
import warnings
from pathlib import Path

import pytest

pytest.importorskip("sqlalchemy")

from s3dgraphy import undeclared as U
from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.mappings import mapping_registry, row_rules
from s3dgraphy.mappings.authoring import SCHEMA_VERSION, validate_mapping
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
from s3dgraphy.sync import graph_ingestor
from s3dgraphy.sync.graph_ingestor import GraphIngestor
from s3dgraphy.sync.graph_projector import GraphProjector
from s3dgraphy.tools import transition_mappings as T
from s3dgraphy.unit_row import BY_HAND, RowReader, returned_columns, way_back

FIXTURES = Path(__file__).parent / "fixtures"
SITO = "TestSite"
COPY = T.MAPPINGS / "pyarchinit" / "pyarchinit_us_mapping.json"

VALUES = {
    "descrizione": "Strato di terra bruna, compatta", "d_stratigrafica": "Strato di terra",
    "interpretazione": "Livellamento del piano", "d_interpretativa": "Riporto",
    "altezza_min": 0.18, "altezza_max": 0.42, "profondita_max": 1.2,
    "inclusi": "[['Ghiaia'], ['Frammenti di laterizio']]",
    "componenti_organici": "[['Carboni']]", "modo_formazione": "Accumulo",
    "criteri_distinzione": "Colore", "osservazioni": "Limite nord incerto",
    "campioni": "CS-001", "quad_par": "Q1", "attivita": "Attività 1",
    "struttura": "ED-1/FC-1", "colore": "Bruno", "metodo_di_scavo": "Manuale",
    "datazione": "Età moderna",
}


def _mapping():
    return json.loads(COPY.read_text(encoding="utf-8"))


def _db(tmp_path, where="us='1'", **more):
    from tests.sync._uuid_backfill import add_columns, backfill_uuids
    db = tmp_path / "pya1.sqlite"
    shutil.copy2(FIXTURES / "mini_volterra.sqlite", db)
    values = {**VALUES, **more}
    con = sqlite3.connect(db)
    con.execute("UPDATE us_table SET " + ", ".join(f"{c}=?" for c in values)
                + f" WHERE {where}", tuple(values.values()))
    con.commit()
    con.close()
    add_columns(db)
    backfill_uuids(db)
    return db


def _rows(db):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    out = {str(r["us"]): dict(r) for r in con.execute(
        "SELECT * FROM us_table WHERE sito=?", (SITO,))}
    con.close()
    return out


def _through_the_file(graph):
    return parse_emjson(json.loads(json.dumps(build_emjson(graph))))[0]


def _unit(graph, us="1"):
    return next(n for n in graph.nodes if type(n).__name__ == "StratigraphicUnit"
                and str(n.name).endswith(us))


def _write(graph, db):
    return GraphIngestor().populate_list(graph, db, sito=SITO, dry_run=False)


# ── 1. where the mapping lives ───────────────────────────────────────────────

def _package(folder, version="9.9.9"):
    data = folder / "pkg"
    (data / "mappings").mkdir(parents=True)
    (data / "profile.json").write_text(json.dumps({
        "name": "pyarchinit", "version": "0.0.1",
        "mappings": [{"id": "pyarchinit:us", "kind": "pyarchinit",
                      "path": "mappings/pyarchinit_us_mapping.json"}]}), encoding="utf-8")
    m = {**T.source_of(_mapping()), "version": version}
    (data / "mappings" / "pyarchinit_us_mapping.json").write_text(json.dumps(m), encoding="utf-8")
    return data / "mappings"


def test_the_installed_package_comes_before_the_copy(tmp_path, monkeypatch):
    from s3dgraphy.mappings import registry
    kind = "pyarchinit"
    assert mapping_registry.find_mapping_file("pyarchinit_us_mapping", kind) == str(COPY)
    folder = _package(tmp_path)
    monkeypatch.setattr(registry, "profile_mapping_dirs",
                        lambda k=None: [str(folder)] if k in (None, kind) else [])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert mapping_registry.load_mapping("pyarchinit_us_mapping", kind)["version"] == "9.9.9"


def test_the_copy_says_that_it_is_a_copy():
    with pytest.warns(DeprecationWarning, match="community package «pyarchinit»"):
        m = mapping_registry.load_mapping("pyarchinit_us_mapping", "pyarchinit")
    made = m[T.MARK]
    assert made["digest"] == T.content_digest(T.source_of(m)), \
        "the copy was edited by hand: edit the package and run s3dgraphy.tools.transition_mappings"
    # pyArchInit's modules/stratigraph/room_geometry.py opens this path for this key
    assert m["footprint_layers"]


def test_the_copy_is_what_the_package_gives():
    beside = T.default_em_profiles()
    if not (beside / "profiles" / "pyarchinit").is_dir():
        pytest.skip("em-profiles is not beside this checkout")
    assert T.run(beside, check=True) == []


# ── 2. the way back reads the file ───────────────────────────────────────────

def test_the_columns_are_derived_from_the_mapping():
    m = _mapping()
    assert set(graph_ingestor.MAPPED_COLUMNS) == set(returned_columns(m))
    assert set(way_back(m)) >= set(BY_HAND)
    for col in ("descrizione", "altezza_min", "attivita", "struttura", "inclusi"):
        assert col in way_back(m), col
    for col in ("datazione", "metodo_di_scavo", "organici"):
        assert col not in returned_columns(m), col
    # a new line in the file is a new column of the way back, and of nothing else
    more = copy.deepcopy(m)
    more["column_mappings"]["metodo_di_scavo"] = {"node_type": "PropertyNode",
                                                  "property_name": "excavation_method"}
    assert set(returned_columns(more)) - set(returned_columns(m)) == {"metodo_di_scavo"}
    # a composed arrival is composed and never decomposed
    more["column_mappings"]["etichetta"] = {"node_type": "PropertyNode", "property_name": "x",
                                            "compose": {"parts": [{"column": "us"}]}}
    assert "etichetta" not in returned_columns(more)


def test_nothing_changed_nothing_written(tmp_path):
    db = _db(tmp_path)
    before = _rows(db)
    result = _write(_through_the_file(GraphProjector().populate_graph(db, SITO)), db)
    assert result.updated == 0 and result.inserted == 0
    assert _rows(db) == before


def test_what_the_graph_changes_comes_back(tmp_path):
    db = _db(tmp_path)
    before = _rows(db)["1"]
    graph = _through_the_file(GraphProjector().populate_graph(db, SITO))
    unit = _unit(graph)
    nid = unit.node_id
    by = {n.node_id: n for n in graph.nodes}
    unit.description = "Strato riletto"
    by[f"{nid}_definition"].value = "Strato di sabbia"
    by[f"{nid}_definition"].description = "Scarico"
    by[f"{nid}_Height"].data["range"] = {"min": 0.2, "max": 0.5}
    by[f"{nid}_Color"].value = "Grigio"
    by[f"{nid}_inclusions_ghiaia"].value = "Ciottoli"
    next(n for n in graph.nodes if type(n).__name__ == "ActivityNodeGroup"
         and n.name == "Attività 1").name = "Attività 9"
    _write(graph, db)
    after = _rows(db)["1"]
    # last_modified_timestamp is the database's own clock, at the second
    changed = {c: after[c] for c in after if after[c] != before[c]
               and c != "last_modified_timestamp"}
    assert {c: str(v) for c, v in changed.items()} == {
        "descrizione": "Strato riletto", "d_stratigrafica": "Strato di sabbia",
        "interpretazione": "Scarico", "altezza_min": "0.2", "altezza_max": "0.5",
        "colore": "Grigio", "attivita": "Attività 9",
        "inclusi": "[['Ciottoli'], ['Frammenti di laterizio']]"}
    assert after["metodo_di_scavo"] == "Manuale" and after["datazione"] == "Età moderna"


# ── 3. US 1.6.12 ─────────────────────────────────────────────────────────────

def test_every_mapping_of_the_library_is_of_the_1_6_series():
    from s3dgraphy.mappings import contract
    for path in contract.package_mappings():
        version = json.loads(Path(path).read_text(encoding="utf-8"))["version"]
        assert version.startswith("1.6."), (path, version)
    m = _mapping()
    assert m["version"] == "1.6.16"
    # the copy keeps the grammar of its package, one behind (MICRO-PYA10)
    assert m["_validated_against"]["schema_version"] == "1.11" < SCHEMA_VERSION


def test_the_decisions_of_29_december_are_closed_in_the_file():
    m = _mapping()
    entries = {**m["column_mappings"], **m["excluded_columns"]}
    for col in ("altezza_max", "altezza_min", "spessore_usm", "descrizione", "d_stratigrafica",
                "interpretazione", "campioni", "inclusi", "quad_par", "attivita", "struttura",
                "modo_formazione", "criteri_distinzione", "osservazioni", "datazione"):
        # MICRO-PYA6 asks the curator a new question on campioni, and he answers
        # in 1.6.16: not one of these
        notes = [n for n in entries[col]["notes"] if "MICRO-PYA6" not in n["text"]
                 and not n["text"].startswith("Answer of the curator")]
        assert {n["status"] for n in notes} == {"certain"}, col
        assert (notes[-1]["author"], notes[-1]["date"]) == ("Emanuel Demetrescu", "2026-12-29"), col


@pytest.mark.parametrize("low, high, expected", [
    (0.1, 0.4, {"min": 0.1, "max": 0.4}), (0.1, None, {"min": 0.1}), (None, 0.4, {"max": 0.4})])
def test_one_value_with_its_limits_all_the_ways(tmp_path, low, high, expected):
    db = _db(tmp_path, altezza_min=low, altezza_max=high)
    graph = _through_the_file(GraphProjector().populate_graph(db, SITO))
    unit = _unit(graph)
    node = graph.find_node_by_id(f"{unit.node_id}_Height")
    assert {k: v for k, v in node.data["range"].items() if v is not None} == expected
    said = RowReader(graph).columns(unit)
    assert [said.get("altezza_min"), said.get("altezza_max")] == [
        None if v is None else str(v) for v in (low, high)]


def test_a_material_in_campioni_makes_no_sample_and_stays(tmp_path):
    from s3dgraphy.importer.pyarchinit_importer import PyArchInitImporter
    db = _db(tmp_path, campioni="[['Carboni'], ['CS-020']]")
    imp = PyArchInitImporter(str(db), mapping_name="pyarchinit_us_mapping")
    graph = imp.parse()
    assert [n.name for n in graph.nodes if type(n).__name__ == "SampleNode"] == ["CS-020"]
    (line,) = [w for w in imp.warnings if "Carboni" in w]
    assert "non è un codice di campione: se è un materiale, va negli inclusi" in line
    g = _through_the_file(GraphProjector().populate_graph(db, SITO))
    _write(g, db)
    assert _rows(db)["1"]["campioni"] == "[['Carboni'], ['CS-020']]"


def test_quad_par_is_a_square_or_the_face_of_a_wall(tmp_path):
    db = _db(tmp_path, where="us IN ('1','4')", quad_par="N", campioni=None)
    graph = GraphProjector().populate_graph(db, SITO)
    wall, layer = _unit(graph, "4"), _unit(graph, "1")
    assert wall.stratigraphic_kind == "masonry"
    assert graph.find_node_by_id(f"{wall.node_id}_wall_face").value == "N"
    assert graph.find_node_by_id(f"{layer.node_id}_wall_face") is None
    reader = RowReader(graph)
    assert "quad_par" not in reader.places(wall) and reader.places(layer)["quad_par"] == "N"
    assert reader.columns(wall)["quad_par"] == reader.columns(layer)["quad_par"] == "N"


def test_the_activity_and_the_work_are_groups(tmp_path):
    db = _db(tmp_path)
    for groups in (None, ["attivita"]):
        graph = GraphProjector().populate_graph(db, SITO, groups=groups)
        unit = _unit(graph)
        by = {n.node_id: n for n in graph.nodes}
        acts = [by[e.edge_target] for e in graph.edges
                if e.edge_type == "is_in_activity" and e.edge_source == unit.node_id]
        # one group, also when the sync's own grouping is asked
        assert [a.name for a in acts if not a.data.get("act_kind")] == ["Attività 1"]
        works = [by[e.edge_target] for e in graph.edges
                 if e.edge_type == "is_in_functional_unit" and e.edge_source == unit.node_id]
        assert [(type(w).__name__, w.name) for w in works] == [
            ("FunctionalUnitNodeGroup", "ED-1"), ("FunctionalUnitNodeGroup", "FC-1")]


def test_a_rule_written_wrong_is_refused():
    def verdict(**columns):
        m = {"name": "t", "table_settings": {"format_type": "sqlite", "table_name": "t"},
             "column_mappings": {"id": {"is_id": True, "node_type": "US"}, **columns}}
        return " ".join(validate_mapping(m)["errors"])
    prop = {"node_type": "PropertyNode", "property_name": "height"}
    assert "min or max" in verdict(a={**prop, "range_limit": "low"})
    assert "already the max" in verdict(a={**prop, "range_limit": "max"},
                                        b={**prop, "range_limit": "max"})
    assert "whose description it is" in verdict(a={**prop, "property_part": "description"})
    assert "not a regular expression" in verdict(a={"node_type": "SampleNode", "code_pattern": "("})
    assert "is not one of masonry" in verdict(a={**prop, "by_unit_kind": {"wall": prop}})


def test_the_cell_of_a_list_comes_back_as_it_was():
    cell = "[['Ghiaia'], ['Malta']]"
    assert row_rules.write_items(row_rules.cell_items(cell), as_list=True) == cell
    assert row_rules.cell_items("ED-1/FC-1", "/") == ["ED-1", "FC-1"]
    assert row_rules.cell_items("[['']]") == [] and row_rules.cell_items(None) == []


# ── 4. the data nobody declares ──────────────────────────────────────────────

def _graph_with_a_record():
    g = Graph("g")
    unit = StratigraphicUnit(node_id="u1", name="US1")
    unit.data = {"metodo_di_scavo": "Manuale", "node_uuid": "x"}
    unit.attributes.update({"scavato": "Sì", "simx:mass": 3})
    g.add_node(unit)
    return g


def test_the_undeclared_keys_are_listed_said_and_removed_on_request():
    g = _graph_with_a_record()
    rows = U.undeclared_data(g)
    assert [(r["node_type"], r["key"], r["nodes"]) for r in rows] == [
        ("US", "metodo_di_scavo", ["u1"]), ("US", "scavato", ["u1"])]
    with pytest.warns(U.UndeclaredDataWarning, match="nessun altro strumento lo legge") as said:
        doc = build_emjson(g)
    assert "US · scavato — 1 nodi: US1" in str(said[0].message)
    # not refused: the file has them, and the reader says it once
    data = doc["graph"]["nodes"][-1]["data"]
    assert data["scavato"] == "Sì" and U.undeclared_in_document(doc)
    back, notes = parse_emjson(json.loads(json.dumps(doc)))
    assert len([n for n in notes if n.startswith("DATI NON DICHIARATI")]) == 1
    assert [r["key"] for r in U.remove_undeclared(back, ["scavato"])] == ["scavato"]
    assert [r["key"] for r in U.undeclared_data(back)] == ["metodo_di_scavo"]
    U.remove_undeclared(back)
    assert U.undeclared_data(back) == []
    unit = back.find_node_by_id("u1")
    left = {**unit.attributes, **(getattr(unit, "data", None) or {})}
    assert left["node_uuid"] == "x" and left["simx:mass"] == 3


def test_the_projection_of_pyarchinit_writes_no_undeclared_key(tmp_path):
    graph = GraphProjector().populate_graph(_db(tmp_path), SITO)
    assert U.undeclared_data(graph) == []


def test_a_long_list_is_cut_in_the_warning_and_whole_in_the_function():
    g = Graph("g")
    unit = StratigraphicUnit(node_id="u1", name="US1")
    unit.data = {f"campo_{i:02}": 1 for i in range(U.MAX_LINES + 5)}
    g.add_node(unit)
    rows = U.undeclared_data(g)
    assert len(rows) == U.MAX_LINES + 5
    text = U.sentence(rows)
    assert text.count("\n") == U.MAX_LINES + 1 and "altre 5 voci" in text
