"""MICRO-PT68 (E.D., 18 Dec 2026): the pyArchInit mapping made operative, the
doubts set aside IN the file.

* every column of us_table is either mapped or excluded with a note
  (``excluded_columns``, mapping schema 1.1); nothing lands in node.data but
  ``node_uuid``;
* the PropertyNode columns go back to us_table (until 1.6.8 the importer made
  them and an INSERT dropped them), the PropertyNode carries its quale as
  ``property_type``; a 0 is a value;
* consistenza → texture, affidabilita → certainty_level, formazione →
  origin_type (the ICCD 2021 readings), the dates of the acts, the samples;
* notes: their shape, what is still open, what s3Dgraphy can do with a class.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path

import pytest

pytest.importorskip("sqlalchemy")

from s3dgraphy import api
from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.mappings import annotations as A
from s3dgraphy.mappings import contract
from s3dgraphy.mappings.authoring import SCHEMA_VERSION, check_stamp
from s3dgraphy.sync.graph_ingestor import GraphIngestor, MAPPED_COLUMNS
from s3dgraphy.sync.graph_projector import GraphProjector
from s3dgraphy.unit_row import RowReader, act_date_columns, property_columns

FIXTURES = Path(__file__).parent / "fixtures"
MAPPING = (Path(api.__file__).parent / "mappings" / "pyarchinit"
           / "pyarchinit_us_mapping.json")
SITO = "TestSite"

VALUES = {
    "colore": "Bruno", "consistenza": "Compatta", "lunghezza_max": 2.5,
    "quota_relativa": 0.0, "quota_abs": 12.34, "affidabilita": "Buona",
    "formazione": "Antropica", "tecnica_muraria_usm": "Opera incerta",
    "stato_di_conservazione": "Buono", "schedatore": "Ada Rossi",
    "data_rilevazione": "2021-04-05", "responsabile_us": "Bea Neri",
    "data_rielaborazione": "2021-09-06", "direttore_us": "Carlo Verdi",
    "anno_scavo": "2012", "campioni": "CS-001, CS-002",
    "inclusi": "Carboni", "attivita": "Livellamento",
    "scavato": "Sì",
}


def _mapping():
    return json.loads(MAPPING.read_text(encoding="utf-8"))


def _db(tmp_path, name="pt68.sqlite"):
    db = tmp_path / name
    shutil.copy2(FIXTURES / "mini_volterra.sqlite", db)
    con = sqlite3.connect(db)
    sets = ", ".join(f"{c}=?" for c in VALUES)
    con.execute(f"UPDATE us_table SET {sets} WHERE us='1'", tuple(VALUES.values()))
    con.commit()
    con.close()
    from tests.sync._uuid_backfill import add_columns, backfill_uuids
    add_columns(db)
    backfill_uuids(db)
    return db


def _unit(graph, us="1"):
    return next(n for n in graph.nodes
                if getattr(n, "name", "").endswith(f"US{us}")
                and type(n).__name__ == "StratigraphicUnit")


def _row(db, us="1"):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    row = dict(con.execute("SELECT * FROM us_table WHERE sito=? AND us=?",
                           (SITO, us)).fetchone())
    con.close()
    return row


# ── the file ─────────────────────────────────────────────────────────────────

def test_the_pyarchinit_mapping_keeps_the_contract_with_its_notes():
    report = contract.validate_file(str(MAPPING))
    assert report["ok"], report
    m = _mapping()
    assert m["version"] == "1.6.16"  # PYA5; MICRO-PYA1: back to the 1.6 series; 1.7.0 (= 1.6.11): Enzo's descriptions, name_compose (PT94); 1.6.10: voices (PT83)
    assert m["_validated_against"]["schema_version"] == "1.11"  # the package's (PYA10); the reader is 1.9: compose (PT94); 1.8: also (PT85); 1.7: voices (PT83); 1.2: value_terms (PT66); 1.3: repeated (PT67); 1.4: keys, measures (PT72); 1.5: constant, link_from (PT75); 1.6: PT77
    assert A.check_notes(m) == []


def test_every_column_of_us_table_is_mapped_or_excluded_with_a_note():
    m = _mapping()
    con = sqlite3.connect(FIXTURES / "mini_volterra.sqlite")
    cols = [r[1] for r in con.execute("PRAGMA table_info(us_table)")]
    con.close()
    known = set(A.mapped_columns(m)) | set(A.excluded_columns(m)) | {"node_uuid"}
    assert [c for c in cols if c not in known] == []
    for name, entry in A.excluded_columns(m).items():
        assert A.notes_of(entry), name
    # MICRO-PYA1: the three that were not qualia have an arrival now
    cols = m["column_mappings"]
    assert cols["inclusi"]["property_name"] == "inclusions"
    assert cols["attivita"]["node_type"] == "ActivityNodeGroup"
    assert cols["struttura"]["node_type"] == "FunctionalUnitNodeGroup"
    assert m["column_mappings"]["consistenza"]["property_name"] == "texture"


def test_the_uncertain_columns_carry_an_open_note():
    m = _mapping()
    items = A.open_items(m)
    cols = {i.get("column") for i in items}
    for col in ("ambient", "unita_tipo", "soprintendenza"):
        assert col in cols, col
    # closed by E.D. on 29 Dec 2026 (MICRO-PYA1, MICRO-PYA5)
    assert not cols & {"organici", "inorganici", "quad_par", "d_stratigrafica", "attivita", "struttura", "inclusi"}
    assert all(i["status"] in A.NOTE_STATUSES for i in items if i["kind"] == "note")
    # a key of the database stays there: decided, not missing
    assert "id_us" not in {i.get("column") for i in items if i["kind"] == "excluded"}
    texts = " ".join(str(n.get("text")) for n in A.notes_of(m))
    assert "#47" in texts and "#49" in texts


# ── the grammar of the notes ─────────────────────────────────────────────────

def _small(**extra):
    m = {"name": "t", "table_settings": {"format_type": "csv"},
         "column_mappings": {"ID": {"is_id": True, "node_type": "US"},
                             "C": {"property_name": "color"}}}
    m.update(extra)
    return m


def test_a_note_says_its_status_and_who_wrote_it():
    good = _small(notes=[{"text": "ok", "status": "to_validate",
                          "orcid": "0000-0002-1825-0097", "date": "2026-12-18"}])
    assert A.check_notes(good) == []
    bad = _small(notes=[{"text": "", "status": "maybe", "orcid": "123",
                         "date": "18/12/2026", "colour": 1, "request": "icon"}])
    errors = " ".join(A.check_notes(bad))
    for word in ("needs a 'text'", "'maybe'", "ORCID", "ISO date", "'colour'", "'icon'"):
        assert word in errors, word


def test_an_excluded_column_says_why_and_is_not_also_mapped():
    m = _small(excluded_columns={"C": {"notes": [{"text": "x", "status": "missing"}]},
                                 "D": {}})
    errors = " ".join(A.check_notes(m))
    assert "also in column_mappings" in errors
    assert "excluded_columns.D" in errors and "says why" in errors
    # the contract reports them with the targets
    assert any("excluded_columns.D" in e for e in contract.check_targets(m))


def test_what_is_open_and_what_is_not():
    m = _small(excluded_columns={"Z": {"notes": [{"text": "a lock", "status": "certain"}]}})
    m["column_mappings"]["C"]["notes"] = [
        {"text": "decided", "status": "uncertain", "closed": "2026-12-19"},
        {"text": "the vocabulary?", "status": "to_validate", "about": "property_name"}]
    items = A.open_items(m, ["ID", "C", "Z", "NEW"])
    assert [(i["kind"], i.get("column")) for i in items] == [
        ("note", "C"), ("unmapped", "NEW")]
    assert items[0]["about"] == "property_name"
    assert A.status_of(m["column_mappings"]["C"]) == "to_validate"


def test_an_older_minor_grammar_is_not_a_change_of_shape():
    m = api.mapping_stamp(_small())
    m["_validated_against"]["schema_version"] = "1"
    warnings = check_stamp(m)
    assert len(warnings) == 1 and "additions only" in warnings[0]
    assert "SHAPE" not in warnings[0]
    m["_validated_against"]["schema_version"] = "2"
    assert "SHAPE" in check_stamp(m)[0]


# ── what s3Dgraphy can do with it ────────────────────────────────────────────

def test_the_capabilities_say_registry_glyph_and_what_is_missing():
    caps = A.capabilities(_mapping())
    area = caps["columns"]["area"][0]
    assert area["compact"] == "crm:E53_Place" and area["glyph"] == "own"
    length = [c for c in caps["columns"]["lunghezza_max"] if c["kind"] == "class"][0]
    assert length["compact"] == "crm:E54_Dimension"
    assert length["glyph"] == "family" and length["family"] == "dimension"
    samples = caps["columns"]["campioni"]
    assert samples[0]["compact"] == "crmsci:S13_Sample" and samples[0]["glyph"] == "own"
    assert caps["summary"]["missing"] == []
    lost = A.capabilities(_small(column_mappings={"X": {"property_name": "Nope"}}))
    assert lost["summary"]["missing"] == ["Nope"]


def test_the_editor_opens_a_mapping_file_with_everything_it_needs():
    out = api.mapping_open(str(MAPPING), ["us", "sito", "a_new_column"])
    assert out["mapping"]["version"] == "1.6.16"  # PYA5
    assert out["targets"] == [] and out["verdict"]["ok"]
    assert out["schema_version"] == "1.13"  # PT94; PT85; PT83; PT66, PT67, PT72, PT75, PT77
    assert {"kind": "unmapped", "column": "a_new_column"} in out["open_items"]
    assert "columns" in out["capabilities"]


# ── the import and the way back ──────────────────────────────────────────────

def test_the_columns_travel_as_nodes_and_come_back(tmp_path):
    db = _db(tmp_path)
    graph = GraphProjector().populate_graph(db, SITO)
    unit = _unit(graph)
    nid = unit.node_id
    by_id = {n.node_id: n for n in graph.nodes}
    # nothing but the technical key on the unit
    doc = json.loads(json.dumps(build_emjson(graph)))
    data = next(n for n in doc["graph"]["nodes"] if n["id"] == nid)["data"]
    assert not set(data) & set(VALUES)
    # the property carries its quale; consistenza is texture; 0 is a value
    assert by_id[f"{nid}_Construction Technique"].property_type == "construction_technique"
    assert by_id[f"{nid}_texture"].value == "Compatta"
    assert float(by_id[f"{nid}_elevation_relative"].value) == 0.0
    assert by_id[f"{nid}_certainty_level"].value == "Buona"
    assert by_id[f"{nid}_origin_type"].value == "Antropica"
    # the acts and their dates
    acts = {(n.data.get("act_kind")): n for n in graph.nodes
            if type(n).__name__ == "ActivityNodeGroup" and n.data.get("act_kind")}
    assert acts["recording"].data["act_start"] == "2021-04-05"
    assert acts["revision"].data["act_start"] == "2021-09-06"
    assert acts["excavation"].data["act_start"] == 2012
    # the samples, one node per code, sampled_from the unit
    samples = sorted(e.edge_source for e in graph.edges
                     if e.edge_type == "sampled_from" and e.edge_target == nid)
    assert [by_id[s].name for s in samples] == ["CS-001", "CS-002"]
    # MICRO-PYA1: the inclusions are vocabulary terms, the activity a group
    assert by_id[f"{nid}_inclusions_carboni"].value == "Carboni"
    assert any(e.edge_type == "is_in_activity" and e.edge_source == nid
               and by_id[e.edge_target].name == "Livellamento" for e in graph.edges)

    # em.json → graph → an emptied table
    g2, _w = parse_emjson(json.loads(json.dumps(build_emjson(graph))))
    ins = tmp_path / "ins.sqlite"
    shutil.copy2(db, ins)
    con = sqlite3.connect(ins)
    con.execute("DELETE FROM us_table WHERE sito=?", (SITO,))
    con.commit()
    con.close()
    GraphIngestor().populate_list(g2, ins, sito=SITO, dry_run=False)
    before, after = _row(db), _row(ins)
    for col in ("colore", "consistenza", "lunghezza_max", "quota_relativa",
                "quota_abs", "affidabilita", "formazione", "tecnica_muraria_usm",
                "stato_di_conservazione", "data_rilevazione", "data_rielaborazione",
                "anno_scavo", "campioni", "schedatore", "responsabile_us",
                "direttore_us"):
        assert str(after[col]) == str(before[col]), (col, before[col], after[col])
    # excluded: stays in the database it came from, not in the graph
    assert after["scavato"] in (None, "")
    # a new row gets pyArchInit's own form of a list
    assert after["inclusi"] == "[['Carboni']]" and after["attivita"] == "Livellamento"


def test_the_importer_warns_once_for_the_excluded_columns(tmp_path):
    from s3dgraphy.importer.pyarchinit_importer import PyArchInitImporter
    db = _db(tmp_path)
    imp = PyArchInitImporter(str(db), mapping_name="pyarchinit_us_mapping")
    imp.parse()
    line = [w for w in imp.warnings if "excludes" in w]
    assert len(line) == 1 and "scavato (1 rows)" in line[0] and "inclusi" not in line[0]


def test_an_older_graph_compaction_still_goes_back_to_consistenza():
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.property_node import PropertyNode
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    g = Graph("g")
    g.add_node(StratigraphicUnit(node_id="u", name="1.US1"))
    g.add_node(PropertyNode(node_id="u_Compaction", name="Compaction", value="Friabile",
                            description="Friabile", property_type="Compaction"))
    g.add_node(PropertyNode(node_id="p2", name="colour", value="Grigio",
                            description="Grigio", property_type="color"))
    g.add_edge("e1", "u", "u_Compaction", "has_property")
    g.add_edge("e2", "u", "p2", "has_property")
    row = RowReader(g).columns(g.find_node_by_id("u"))
    assert row["consistenza"] == "Friabile"
    # a property born elsewhere (EMStudio) with the quale goes back too
    assert row["colore"] == "Grigio"


def test_the_way_back_reads_what_the_mapping_says():
    cols = property_columns()
    assert cols["consistenza"][0] == "texture" and "Compaction" in cols["consistenza"]
    assert cols["quota_relativa"] == ("elevation_relative",)
    assert act_date_columns()["data_rilevazione"] == ("recording", False)
    assert act_date_columns()["anno_scavo"] == ("excavation", True)
    for col in cols:
        assert col in MAPPED_COLUMNS, col


def test_a_mapping_written_from_scratch_in_the_mapper_imports(tmp_path):
    """The format EMStudio's mapper writes for a new SQLite mapping
    (``source_settings``, notes, excluded_columns — scripts/
    check-mapping-editor.mjs builds exactly this) is the one the importer
    reads: until MICRO-PT68 the SQLite importer read only ``table_settings``
    and refused it («Table name not specified»)."""
    from s3dgraphy.mappings import mapping_registry
    scratch = {
        "name": "trial", "version": "1.0",
        "source_settings": {"format_type": "sqlite", "table_name": "trial"},
        "column_mappings": {
            "code": {"cidoc": "A2 Stratigraphic Volume Unit", "is_id": True},
            "colour": {"property_name": "color",
                       "notes": [{"text": "vocabulary?", "status": "to_validate"}]}},
        "excluded_columns": {"lock": {"notes": [{"text": "a lock of the database",
                                                 "status": "certain"}]}},
        "notes": [{"text": "first draft", "status": "uncertain"}],
    }
    assert contract.check_targets(scratch) == []
    assert api.mapping_validate(scratch)["ok"]
    db = tmp_path / "trial.sqlite"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE trial (code TEXT, colour TEXT, lock TEXT)")
    con.executemany("INSERT INTO trial VALUES (?,?,?)", [("1", "red", "x"), ("2", "blue", "y")])
    con.commit()
    con.close()
    maps = tmp_path / "maps"
    maps.mkdir()
    (maps / "trial_mapping.json").write_text(json.dumps(scratch), encoding="utf-8")
    saved = list(mapping_registry._mapping_directories.get("generic", []))
    mapping_registry.add_mapping_directory("generic", str(maps))
    try:
        res = api.mapping_apply(scratch, str(db), mode="volatile", mapping_name="trial_mapping")
    finally:
        mapping_registry._mapping_directories["generic"] = saved
    assert res["ok"], res["errors"]
    assert res["nodes_added"] == 4 and res["edges_added"] == 2
    assert any("lock (2 rows)" in w for w in res["warnings"])
