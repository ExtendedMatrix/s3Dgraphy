"""MICRO-PYA5 «le sei risposte» (E.D., 29 Dec 2026): the older fields read when
the new ones are empty, the grammar 1.11 and a newer one, ``struttura`` grouped
as the work, the technical keys of the datamodel, the values of a list tied to
their concepts."""
import copy
import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from s3dgraphy.graph import Graph
from s3dgraphy.importer.pyarchinit_importer import PyArchInitImporter
from s3dgraphy.mappings import authoring as A
from s3dgraphy.mappings import contract, row_rules
from s3dgraphy.mappings.registry import mapping_registry
from s3dgraphy.mappings.source_lists import Lookup, Words, database_language
from s3dgraphy.nodes.group_node import LocationNodeGroup
from s3dgraphy.sync.graph_ingestor import GraphIngestor
from s3dgraphy.sync.graph_projector import GraphProjector
from s3dgraphy.sync.table_ingestor import TableIngestor
from s3dgraphy.terms import term_of
from s3dgraphy.unit_row import RowReader

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures"
SITE = "TestSite"
US = "pyarchinit_us_mapping"
NS = "https://w3id.org/extendedmatrix/vocab/pyarchinit/us/"


def _mapping():
    return copy.deepcopy(mapping_registry.load_mapping(US, "pyarchinit"))


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "v.sqlite"
    shutil.copy2(FIXTURES / "mini_volterra.sqlite", path)
    from tests.sync._uuid_backfill import add_columns, backfill_uuids
    add_columns(path)
    backfill_uuids(path)
    con = sqlite3.connect(path)
    have = {r[1] for r in con.execute("PRAGMA table_info(us_table)")}
    for col in ("organici", "inorganici", "componenti_organici", "componenti_inorganici",
                "consistenza", "formazione", "struttura", "d_stratigrafica", "unita_tipo"):
        if col not in have:
            con.execute(f"ALTER TABLE us_table ADD COLUMN {col} TEXT")
    con.commit()
    con.close()
    return path


def _set(db, **cells):
    """Write on the first US of the site; its us number."""
    con = sqlite3.connect(db)
    us = con.execute("SELECT us FROM us_table WHERE sito=? AND unita_tipo='US' ORDER BY us",
                     (SITE,)).fetchone()[0]
    con.execute("UPDATE us_table SET " + ", ".join(f"{c}=?" for c in cells)
                + " WHERE sito=? AND us=?", (*cells.values(), SITE, us))
    con.commit()
    con.close()
    return us


def _row(db, us):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    row = dict(con.execute("SELECT * FROM us_table WHERE sito=? AND us=?", (SITE, us)).fetchone())
    con.close()
    return row


def _props(graph, quale):
    return sorted(str(n.value) for n in graph.nodes
                  if type(n).__name__ == "PropertyNode" and n.property_type == quale)


# ── 2 · organici, inorganici ─────────────────────────────────────────────────

def test_2_the_older_field_is_read_when_the_new_one_is_empty(db):
    us = _set(db, organici="Carboni", componenti_organici="[]",
              inorganici="Laterizi", componenti_inorganici="[['Ghiaia']]")
    imp = PyArchInitImporter(filepath=str(db), mapping_name=US)
    graph = imp.parse()
    assert "Carboni" in _props(graph, "organic_components")
    # the new one says something: the older one stays where it is, and is counted
    assert _props(graph, "inorganic_components").count("Ghiaia") == 1
    assert "Laterizi" not in _props(graph, "inorganic_components")
    said = next(w for w in imp.warnings if w.startswith("Columns the mapping excludes"))
    assert " inorganici (1 rows)" in said and " organici (" not in said
    assert us


def test_2_the_way_back_writes_the_new_field_and_never_the_older(db):
    us = _set(db, organici="Carboni", componenti_organici="[]")
    before = _row(db, us)
    graph = GraphProjector().populate_graph(db, sito=SITE)
    GraphIngestor().populate_list(graph, db, SITE)
    after = _row(db, us)
    assert after["organici"] == "Carboni"
    assert after["componenti_organici"] == "[['Carboni']]"
    changed = {c for c in before if before[c] != after[c]} - {"last_modified_timestamp"}  # the clock, when a second passes
    assert changed == {"componenti_organici"}
    assert GraphIngestor().populate_list(graph, db, SITE).applied == 0      # said once


def test_2_the_mapping_says_it_in_the_words_of_enzo_cocca():
    m = _mapping()
    for old in ("organici", "inorganici"):
        column = m["column_mappings"][f"componenti_{old}"]
        assert column["when_empty"] == [old] and old in m["excluded_columns"]
        assert f"sostituito da componenti_{old}" in column["notes"][-1]["text"]


@pytest.mark.parametrize("older, why", [
    ("organici", "is a list"), ([], "is a list"), (["colore"], "excluded_columns")])
def test_2_the_shape_of_when_empty(older, why):
    m = _mapping()
    m["column_mappings"]["componenti_organici"]["when_empty"] = older
    assert any("when_empty" in e and why in e for e in A.validate_mapping(m)["errors"])


# ── 4 · the grammar ──────────────────────────────────────────────────────────

def test_4_the_grammar_is_1_13_and_an_older_one_says_nothing():
    assert A.SCHEMA_VERSION == "1.13"
    m = _mapping()
    assert A.newer_grammar(m) is None
    for was in ("1.9", "1.10", "1.2"):                    # 1.9 is not after 1.11
        m["_validated_against"]["schema_version"] = was
        assert A.newer_grammar(m) is None
    m.pop("_validated_against")
    assert A.newer_grammar(m) is None


def _from_the_future():
    m = _mapping()
    m["_validated_against"]["schema_version"] = "1.14"
    m["column_mappings"]["consistenza"]["source_list"]["edition"] = "2027"      # a key of its own
    m["column_mappings"]["consistenza"]["reads_like"] = {"a": 1}
    m["column_mappings"]["formazione"]["cell_format"] = "table"                 # a value of its own
    m["a_new_block"] = [1, 2]
    return m


def test_4_a_newer_grammar_is_said_and_not_refused(tmp_path):
    m = _from_the_future()
    report = A.validate_mapping(m)
    assert report["ok"] and report["errors"] == []
    assert "1.14" in report["warnings"][0] and "1.13" in report["warnings"][0]
    assert any(w.startswith("ignored: ") and "edition" in w for w in report["warnings"])
    path = tmp_path / "m.json"
    path.write_text(json.dumps(m), encoding="utf-8")
    assert contract.validate_file(str(path))["ok"]
    assert "1.14" in A.check_stamp(m)[0]
    # the same file with our number is wrong, as before
    m["_validated_against"]["schema_version"] = "1.13"
    assert not A.validate_mapping(m)["ok"]


def test_4_a_newer_grammar_with_nothing_to_read_is_refused():
    m = _from_the_future()
    for column in m["column_mappings"].values():
        column.pop("is_id", None)
    assert not A.validate_mapping(m)["ok"]


def _import(db, mapping, monkeypatch):
    monkeypatch.setattr(PyArchInitImporter, "_load_mapping", lambda self, name: mapping)
    imp = PyArchInitImporter(filepath=str(db), mapping_name="any")
    return imp, imp.parse()


def test_4_the_rest_of_a_newer_mapping_is_imported(db, monkeypatch):
    _set(db, consistenza="Compatta", formazione="Naturale", organici="Carboni")
    _, ours = _import(db, _mapping(), monkeypatch)
    imp, graph = _import(db, _from_the_future(), monkeypatch)
    assert "1.13" in imp.warnings[0]
    assert len(graph.nodes) == len(ours.nodes) and len(graph.edges) == len(ours.edges)
    for quale in ("texture", "origin_type", "organic_components"):
        assert _props(graph, quale) == _props(ours, quale) != []


def test_4_a_reader_nobody_knows_makes_no_units(db, monkeypatch):
    m = _from_the_future()
    m["table_settings"]["reader"] = "events"
    imp, graph = _import(db, m, monkeypatch)
    assert len(graph.nodes) == len(Graph("empty").nodes)
    assert any("not read" in w and "events" in w for w in imp.warnings)


# ── 5 · struttura ────────────────────────────────────────────────────────────

def _works(graph):
    return [n for n in graph.nodes if type(n).__name__ == "FunctionalUnitNodeGroup"]


def test_5_the_grouping_makes_the_work_and_no_place(db):
    us = _set(db, struttura="Basilica/Portico")
    graph = GraphProjector().populate_graph(db, sito=SITE, groups=["struttura"])
    assert sorted(n.name for n in _works(graph)) == ["Basilica", "Portico"]
    assert all(n.attributes["group_kind"] == "struttura" for n in _works(graph))
    assert not [n for n in graph.nodes if type(n).__name__ == "LocationNodeGroup"
                and n.attributes.get("group_kind") == "struttura"]
    GraphIngestor().populate_list(graph, db, SITE)
    assert _row(db, us)["struttura"] == "Basilica/Portico"


def test_5_an_old_graph_with_the_place_is_still_read(db):
    us = _set(db, struttura="Basilica")
    graph = GraphProjector().populate_graph(db, sito=SITE)
    unit = next(n for n in graph.nodes if any(
        e.edge_source == n.node_id and e.edge_type == "is_in_functional_unit"
        for e in graph.edges))
    gone = {n.node_id for n in _works(graph)}
    graph.nodes = [n for n in graph.nodes if n.node_id not in gone]
    graph.edges = [e for e in graph.edges if e.edge_target not in gone]
    graph.invalidate_indices()
    place = LocationNodeGroup("p-old", name="Portico", kind="functional")
    place.attributes.update({"group_kind": "struttura", "sito": SITE})
    graph.add_node(place)
    graph.add_edge("e-old", unit.node_id, "p-old", "is_in_location")
    assert RowReader(graph).columns(unit)["struttura"] == "Portico"
    GraphIngestor().populate_list(graph, db, SITE)
    assert _row(db, us)["struttura"] == "Portico"


def test_5_the_sheet_of_the_structure_is_the_grouped_work():
    from s3dgraphy.importer.table_records import grouped_as
    from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
    graph = Graph("g")
    work = FunctionalUnitNodeGroup("uuid-5", name="Basilica")
    work.attributes["importer_id"] = "group::struttura::testsite::Basilica"
    graph.add_node(work)
    assert grouped_as(graph, "group::struttura::testsite::Basilica") is work
    assert grouped_as(graph, "uuid-9") is None


# ── 6 · the technical keys ───────────────────────────────────────────────────

def _entries(doc):
    if isinstance(doc, dict):
        if isinstance(doc.get("class"), str):
            yield doc
        for value in doc.values():
            yield from _entries(value)


def test_6_the_technical_keys_are_the_datamodel_s_and_the_list_is_their_reading():
    from s3dgraphy import undeclared
    doc = json.loads((ROOT / "src/s3dgraphy/JSON_config/s3Dgraphy_node_datamodel.json")
                     .read_text(encoding="utf-8"))
    declared = {e["class"]: e["technical_keys"] for e in _entries(doc) if "technical_keys" in e}
    assert {c: set(k) for c, k in undeclared.LIBRARY_KEYS.items()} \
        == {c: set(k) for c, k in declared.items()}
    assert sum(map(len, declared.values())) == 145      # role, content_nature, geometry declared (MICRO-CID8)
    for entry in _entries(doc):
        keys = entry.get("technical_keys") or {}
        assert all(isinstance(v, str) and v and "\n" not in v for v in keys.values())
        # a key is a datum or it is technical, never both
        assert not set(keys) & set(entry.get("properties") or {}), entry["class"]
    assert "LIBRARY_KEYS: " not in Path(undeclared.__file__).read_text(encoding="utf-8")


def test_6_a_true_datum_is_said_and_a_technical_key_is_not():
    from s3dgraphy.nodes.property_node import PropertyNode
    from s3dgraphy.undeclared import undeclared_data
    graph = Graph("g")
    graph.add_node(PropertyNode("p", name="x", value="1", property_type="color",
                                data={"scheme": "s", "row_v0": 3, "author": "somebody"}))
    assert [(r["node_type"], r["key"]) for r in undeclared_data(graph)] == [("property", "author")]


# ── 7 · the values and their concepts ────────────────────────────────────────

SKOS = "http://www.w3.org/2004/02/skos/core#"


def _nt(rows):
    """A module with the lists 2.11 and 2.9: [(id, {lang: label}, extra)]."""
    out = []
    for ident, labels, extra in rows:
        uri, scheme = NS + ident, NS + ident.split("/")[0] + "/"
        out.append(f"<{uri}> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <{SKOS}Concept> .")
        out.append(f"<{uri}> <{SKOS}inScheme> <{scheme}> .")
        out += [f'<{uri}> <{SKOS}prefLabel> "{t}"@{l} .' for l, t in labels.items()]
        if extra:
            out.append(f'<{uri}> <http://www.w3.org/2002/07/owl#deprecated> "true" .')
            out += [f"<{uri}> <http://purl.org/dc/terms/isReplacedBy> <{NS}{e}> ." for e in extra]
    return ("\n".join(out) + "\n").encode("utf-8")


@pytest.fixture
def lists(tmp_path, monkeypatch):
    monkeypatch.setenv("EM_VOCABULARIES_DIR", str(tmp_path / "vocab"))
    from s3dgraphy.authorities import packages as pk
    data = _nt([
        ("2.11/com", {"it": "Compatta", "en": "Compact", "el": "Συμπαγές"}, None),
        ("2.11/fri", {"it": "Friabile", "en": "Friable"}, None),
        ("2.11/old", {"it": "Dura"}, ["2.11/com"]),
        ("2.11/m1", {"it": "Morbida"}, None), ("2.11/m2", {"it": "Morbida"}, None),
        ("2.11/sol", {"it": "Sciolta"}, None),
        ("2.9/nat", {"it": "Naturale", "en": "Natural"}, None),
        ("2.14/car", {"it": "Carboni", "en": "Charcoal"}, None),
        ("2.14/old", {"it": "Legni"}, ["2.99/leg"]), ("2.99/leg", {"it": "Legno", "en": "Wood"}, None),
    ])
    manifest = {"format": pk.PACKAGE_FORMAT, "id": "pyarchinit.us", "version": "1.0.0",
                "snapshot_date": "2026-12-29", "license": "CC0-1.0", "attribution": "test",
                "tier": "A", "languages": [], "scheme": NS,
                "source": {"file": "source/us.nt", "format": "nt"}}
    summary = pk._write(manifest, data, "test", local=True)
    assert NS + "2.11/" in summary["schemes"]
    return pk


def test_7_every_list_with_a_scheme_names_it_and_the_others_do_not():
    m = _mapping()
    lists = {c: e["source_list"] for b in ("column_mappings", "excluded_columns")
             for c, e in m[b].items() if isinstance(e, dict) and "source_list" in e}
    assert lists["consistenza"]["scheme"] == NS + "2.11/"
    assert "scheme" not in lists["funz_statica"] if "funz_statica" in lists else True
    for sl in lists.values():
        assert "scheme" not in sl or sl["scheme"].endswith(f"/{sl['code']}/")


def test_7_a_value_in_any_language_finds_its_concept(db, lists):
    _set(db, consistenza="Compact", formazione="naturale", organici="Legni")
    imp = PyArchInitImporter(filepath=str(db), mapping_name=US)
    graph = imp.parse()
    texture = next(n for n in graph.nodes if getattr(n, "property_type", "") == "texture"
                   and n.value == "Compact")
    assert term_of(texture, graph) == {"concept": NS + "2.11/com", "label": "Compact", "lang": "en",
                                "vocabulary": "pyarchinit.us", "version": "1.0.0"}
    origin = next(n for n in graph.nodes if getattr(n, "value", "") == "naturale")
    assert term_of(origin, graph)["concept"] == NS + "2.9/nat"          # the case is not the word
    # a withdrawn concept, replaced by one of another list; read from the older field
    wood = next(n for n in graph.nodes if getattr(n, "value", "") == "Legni")
    assert term_of(wood, graph)["concept"] == NS + "2.99/leg" and wood.value == "Legni"
    assert imp.list_report[NS + "2.11/"]["found"] >= 1
    assert any(w.startswith("Values tied to the concept") for w in imp.warnings)


class _Prop:
    def __init__(self, value, concept=None):
        self.value, self.data = value, {"concept": concept} if concept else {}


COLUMN = {"property_name": "texture",
          "source_list": {"code": "2.11", "name": "Consistenza", "scheme": NS + "2.11/"}}


def test_7_outside_the_list_ambiguous_and_absent_have_no_concept(lists):
    look = Lookup()
    props = {w: _Prop(w) for w in ("Gommosa", "Morbida", "Dura", "Συμπαγες")}
    look.row([(p, COLUMN, w) for w, p in props.items()])
    assert props["Gommosa"].data == {} and props["Morbida"].data == {}
    assert props["Dura"].data["concept"]["concept"] == NS + "2.11/com"
    assert props["Συμπαγες"].data["concept"]["lang"] == "el"
    absent = {"property_name": "x", "source_list": {"code": "9.9", "name": "?", "scheme": NS + "9.9/"}}
    p = _Prop("Compatta")
    look.row([(p, absent, "Compatta")])
    assert p.data == {}
    report = look.report[NS + "2.11/"]
    assert (report["found"], report["unknown"], report["ambiguous"]) == (
        2, {"Gommosa": 1}, {"Morbida": 1})
    lines = look.lines()
    assert "1 outside the list" in lines[0] and "not installed" in lines[1]


def test_7_without_the_lists_the_words_stay_words(db, tmp_path, monkeypatch):
    monkeypatch.setenv("EM_VOCABULARIES_DIR", str(tmp_path / "none"))
    _set(db, consistenza="Compatta")
    graph = PyArchInitImporter(filepath=str(db), mapping_name=US).parse()
    prop = next(n for n in graph.nodes if getattr(n, "value", "") == "Compatta")
    assert term_of(prop) is None


def test_7_the_word_goes_back_in_the_language_of_the_database(lists):
    held = {"concept": NS + "2.11/com", "label": "Compatta", "lang": "it"}
    en = Words("en_US")
    assert en.of(_Prop("Compatta", held), COLUMN, "Compatta") == "Compact"
    # no label in that language; no language; a word somebody wrote over the concept
    assert Words("de").of(_Prop("Compatta", held), COLUMN, "Compatta") == "Compatta"
    assert Words().of(_Prop("Compatta", held), COLUMN, "Compatta") == "Compatta"
    assert en.of(_Prop("Friabile", held), COLUMN, "Friabile") == "Friabile"
    # a cell that says the concept in another language is not a change, in the same one it is
    assert en.same(COLUMN, "Compatta", "Compact") and not en.same(COLUMN, "Dura", "Compatta")
    assert not en.same(COLUMN, "Compatta", "Friable")


def test_7_the_units_go_back_in_the_language_asked(db, lists):
    us = _set(db, consistenza="Compatta", componenti_organici="[['Carboni']]")
    graph = GraphProjector().populate_graph(db, sito=SITE)
    # the same database: the cells name the concepts already
    assert GraphIngestor().populate_list(graph, db, SITE, language="en").applied == 0
    _set(db, consistenza="", componenti_organici="[]")       # another one, still empty
    GraphIngestor().populate_list(graph, db, SITE, language="en")
    row = _row(db, us)
    assert row["consistenza"] == "Compact" and row["componenti_organici"] == "[['Charcoal']]"


def test_7_the_language_of_a_database_is_the_one_its_thesaurus_has(tmp_path):
    from sqlalchemy import create_engine, text
    engine = create_engine(f"sqlite:///{tmp_path / 'l.sqlite'}")
    with engine.begin() as con:
        assert database_language(con) is None
        con.execute(text("CREATE TABLE pyarchinit_thesaurus_sigle (lingua TEXT)"))
        con.execute(text("INSERT INTO pyarchinit_thesaurus_sigle VALUES ('IT'), ('it_IT')"))
        assert database_language(con) == "it"
        con.execute(text("INSERT INTO pyarchinit_thesaurus_sigle VALUES ('EN')"))
        assert database_language(con) is None


def test_7_a_table_of_records_goes_back_the_same_way(tmp_path, lists):
    path = tmp_path / "t.sqlite"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE finds (id INTEGER PRIMARY KEY, sito TEXT, n TEXT, state TEXT)")
    con.execute("INSERT INTO finds VALUES (1, 'S', '1', 'Compatta'), (2, 'S', '2', 'Gommosa')")
    con.commit()
    con.close()
    mapping = {"name": "finds", "table_settings": {
        "format_type": "sqlite", "table_name": "finds", "reader": "records",
        "record_id": "find::{sito:slug}::{n}"},
        "column_mappings": {"n": {"is_id": True, "node_type": "SpecialFindUnit"},
                            "state": dict(COLUMN)}, "excluded_columns": {"sito": {}, "id": {}}}
    ingestor = TableIngestor(mapping)
    from s3dgraphy.sync._db_handle import _resolve_db_handle
    importer, _rows, pairs = ingestor._read_again(_resolve_db_handle(path), None)
    assert len(pairs) == 2
    graph = importer.graph
    assert ingestor.update(graph, path, language="en").changes == []
    con = sqlite3.connect(path)
    con.execute("UPDATE finds SET state = NULL")
    con.commit()
    con.close()
    assert ingestor.update(graph, path, language="en").updated == 2
    con = sqlite3.connect(path)
    assert [r[0] for r in con.execute("SELECT state FROM finds ORDER BY id")] == [
        "Compact", "Gommosa"]
    con.close()


def test_7_a_required_scheme_is_met_by_the_module_that_holds_it(lists):
    from s3dgraphy.extensions.store import requirements
    need = {"vocabularies": [{"scheme": NS + "2.11/", "version": ">=1.0.0"},
                             {"scheme": NS + "7.7/", "version": ">=1.0.0"}]}
    missing = requirements(need, reg={"extensions": {}})["missing"]
    assert [p.params["scheme"] for p in missing] == [NS + "7.7/"]


def test_7_an_edited_scheme_is_checked():
    m = _mapping()
    m["column_mappings"]["consistenza"]["source_list"]["scheme"] = "2.11"
    assert any("skos:ConceptScheme" in e for e in A.validate_mapping(m)["errors"])
    assert row_rules.cell_of({"when_empty": ["b"]}, "a", {"a": "[]", "b": 0}) == 0
