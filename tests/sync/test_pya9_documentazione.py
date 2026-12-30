"""MICRO-PYA9 (issue #51 of Enzo Cocca) · the ``documentazione`` checklist of
pyArchInit: the yes of its 11 languages, a reference, an answer nobody
understands, the ids of a name not in Latin letters, the same cell on the way
back, a document several units share."""
import ast
import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from s3dgraphy import Graph
from s3dgraphy import documentation_checklist as C
from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.importer.pyarchinit_importer import PyArchInitImporter
from s3dgraphy.mappings.source_lists import Words
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
from s3dgraphy.sync.graph_ingestor import GraphIngestor
from s3dgraphy.sync.graph_projector import GraphProjector
from s3dgraphy.unit_row import (RowReader, documentation_entries,
                                is_row_born, migrate_legacy_row_fields)

FIXTURE = Path(__file__).parent / "fixtures" / "mini_volterra.sqlite"
SITO = "TestSite"

#: (language, entry, its yes), as pyArchInit's sample database writes them
LANGUAGES = [
    ("it", "Fotografie", "Si"), ("en", "Photographs", "Yes"),
    ("de", "Fotografien", "Ja"), ("fr", "Photographies", "Oui"),
    ("es", "Fotografías", "Sí"), ("ca", "Fotografies", "Sí"),
    ("pt", "Fotografias", "Sim"), ("ro", "Secțiuni", "Da"),
    ("el", "Φωτογραφίες", "Ναι"), ("ar", "صور فوتوغرافية", "نعم"),
    ("pl", "Fotografie", "Tak")]


def _old(cell, node=None):
    """A graph as an old em.json left it: the cell in the unit's data."""
    g = Graph("g")
    u = node or StratigraphicUnit("u1", "US1", "")
    u.data = {"node_uuid": u.node_id, "documentazione": cell}
    g.add_node(u)
    return g, u


def _docs(g, uid="u1"):
    return [g.find_node_by_id(e.edge_target) for e in g.edges
            if e.edge_type == "has_documentation" and e.edge_source == uid]


def _notes(g, uid="u1"):
    return [g.find_node_by_id(e.edge_source).description for e in g.edges
            if e.edge_type == "is_about" and e.edge_target == uid]


def _db(tmp_path, cells, lingua=None):
    """mini_volterra with *cells* ``{us: documentazione}``, the others empty."""
    db = tmp_path / "a.sqlite"
    shutil.copy2(FIXTURE, db)
    con = sqlite3.connect(db)
    con.execute("UPDATE us_table SET documentazione='[]'")
    for us, cell in cells.items():
        con.execute("UPDATE us_table SET documentazione=? WHERE us=?", (cell, us))
    if lingua:
        con.execute("CREATE TABLE IF NOT EXISTS pyarchinit_thesaurus_sigle (lingua TEXT)")
        con.execute("DELETE FROM pyarchinit_thesaurus_sigle")
        con.execute("INSERT INTO pyarchinit_thesaurus_sigle (lingua) VALUES (?)", (lingua,))
    con.commit()
    con.close()
    from tests.sync._uuid_backfill import add_columns, backfill_uuids
    add_columns(db)
    backfill_uuids(db)
    return db


def _cells(db):
    con = sqlite3.connect(db)
    out = dict(con.execute("SELECT us, documentazione FROM us_table WHERE sito=?", (SITO,)))
    con.close()
    return out


def _unit(g, name):
    return next(n for n in g.nodes if n.name == name)


def _there_and_back(db, tmp_path):
    """SQLite → graph → em.json → graph → an emptied table."""
    g = GraphProjector().populate_graph(db, sito=SITO)
    back, _ = parse_emjson(json.loads(json.dumps(build_emjson(g))))
    same = GraphIngestor().populate_list(back, db, sito=SITO, dry_run=True)
    assert (same.inserted, same.updated) == (0, 0), same.conflicts
    out = tmp_path / "back.sqlite"
    shutil.copy2(db, out)
    con = sqlite3.connect(out)
    con.execute("DELETE FROM us_table WHERE sito=?", (SITO,))
    con.commit()
    con.close()
    GraphIngestor().populate_list(back, out, sito=SITO, dry_run=False)
    return _cells(out)


# ── 1. the yes ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("lang, label, yes", LANGUAGES)
def test_the_yes_of_each_language_makes_the_document(lang, label, yes, tmp_path):
    assert C.YES[lang] == yes
    for answer in (yes, yes.upper(), yes.lower()):
        cell = str([[label, answer]])
        assert documentation_entries(cell) == [label]
        g, u = _old(cell)
        migrate_legacy_row_fields(g)
        assert "documentazione" not in u.data
        assert [d.name for d in _docs(g)] == [label]
        assert _notes(g) == []
        assert ast.literal_eval(RowReader(g).documents(u)["documentazione"]) == [[label, answer]]
    imp = PyArchInitImporter(filepath=str(_db(tmp_path, {"1": str([[label, yes]])})),
                             mapping_name="pyarchinit_us_mapping")
    g = imp.parse()
    assert [d.name for d in _docs(g, _unit(g, "1.US1").node_id)] == [label]


def test_there_is_one_list():
    assert PyArchInitImporter._AFFIRMATIVE is C.YES_WORDS
    assert C.is_yes("SÌ") and C.is_yes("si") and not C.is_yes("no") and not C.is_yes("")


# ── 2. an answer that is not a yes ───────────────────────────────────────────

@pytest.mark.parametrize("answer", ["Tav. 3", "2019/14", "Tavola III", "Inv. B", "rilievo.pdf"])
def test_a_reference_is_the_description_of_its_document(answer):
    g, u = _old(str([["Fotografie", answer]]))
    migrate_legacy_row_fields(g)
    doc, = _docs(g)
    assert (doc.node_id, doc.name, doc.description) == ("u1_doc_fotografie", "Fotografie", answer)
    assert "documentazione" not in u.data and _notes(g) == []
    assert RowReader(g).documents(u)["documentazione"] == str([["Fotografie", answer]])


@pytest.mark.parametrize("answer", ["forse", "No", "n.d.", "NON SO", "0", "?"])
def test_an_answer_nobody_understands_becomes_a_note(answer):
    g, u = _old(str([["Fotografie", answer], ["Sezioni", "Si"]]))
    said = migrate_legacy_row_fields(g)["warnings"]
    assert [d.name for d in _docs(g)] == ["Sezioni"]
    note, = _notes(g)
    assert "Fotografie" in note and f"«{answer}»" in note
    assert "documentazione" not in u.data
    assert any("working notes" in w and "Fotografie" in w for w in said)


@pytest.mark.parametrize("cell", ["Tav. 3", "[['', 'Tav. 3']]", "{'a': 1}", "[['Foto', 'Si'"])
def test_a_cell_that_cannot_be_read_becomes_a_note(cell):
    g, u = _old(cell)
    migrate_legacy_row_fields(g)
    assert len(_notes(g)) == 1 and _docs(g) == [] and "documentazione" not in u.data


def test_an_entry_without_an_answer_is_a_yes_and_a_blank_row_is_nothing():
    g, u = _old("[['Fotografie', ''], ['Sezioni'], ['', '']]")
    migrate_legacy_row_fields(g)
    assert [d.name for d in _docs(g)] == ["Fotografie", "Sezioni"] and _notes(g) == []


def _paradata_rows():
    from s3dgraphy.nodes.combiner_node import CombinerNode
    from s3dgraphy.nodes.extractor_node import ExtractorNode
    return [("DOC", DocumentNode("u1", "DOC4001", "")),
            ("Extractor", ExtractorNode("u1", "Extractor400", "")),
            ("Combinar", CombinerNode("u1", "Combinar900", ""))]


@pytest.mark.parametrize("code, node", _paradata_rows(), ids=lambda x: str(x)[:9])
def test_a_row_that_is_no_unit_has_neither_a_document_nor_a_note(code, node):
    """MICRO-PYA11: a yes and a reference are counted in one warning."""
    g, u = _old("[['Fotografie', 'Si'], ['Piante', ''], ['Sezioni', 'Tav. 3']]", node)
    out = migrate_legacy_row_fields(g)
    assert _docs(g) == [] and _notes(g) == [] and "documentazione" not in u.data
    line, = [w for w in out["warnings"] if w.startswith("pyArchInit documentation")]
    assert f"3 answer(s) on the {code} rows" in line and "emptied table" in line
    assert "documentazione" not in out["moved"]


def test_an_unclear_answer_in_an_old_file_is_a_note_on_any_row():
    """The file is the only place of those words."""
    _, node = _paradata_rows()[2]
    g, u = _old("[['Fotografie', 'forse'], ['Piante', 'Si']]", node)
    said = migrate_legacy_row_fields(g)["warnings"]
    note, = _notes(g)
    assert "forse" in note and "documentazione" not in u.data
    assert any("1 answer(s) on the Combinar rows" in w for w in said)


def test_the_rows_that_are_no_units_in_an_import(tmp_path):
    """The rows of the sample site: two DOC, two Extractor, one Combinar, three
    yes each. One line for each type; the cells stay, an emptied table does not
    get them back."""
    yes = "[['Fotografie', 'Si'], ['Planimetrie', 'Si'], ['Sezioni', 'Si']]"
    db = _db(tmp_path, {"1": yes})
    con = sqlite3.connect(db)
    top = con.execute("SELECT max(id_us) FROM us_table").fetchone()[0]
    rows = [("DOC", "4001"), ("DOC", "4002"), ("Extractor", "400"),
            ("Extractor", "402"), ("Combinar", "900")]
    for i, (code, us) in enumerate(rows, 1):
        con.execute("INSERT INTO us_table (id_us, sito, area, us, unita_tipo, documentazione,"
                    " node_uuid) VALUES (?,?,'1',?,?,?,?)",
                    (top + i, SITO, us, code, yes, f"0190a000-0000-7000-8000-00000000000{i}"))
    con.commit()
    con.close()
    imp = PyArchInitImporter(filepath=str(db), mapping_name="pyarchinit_us_mapping")
    graph, p = imp.parse(), GraphProjector()
    projected = p.populate_graph(db, sito=SITO)
    for g, said in ((graph, imp.warnings), (projected, p.warnings)):
        lines = [w for w in said if "ocumentation" in w or "documentazione" in w]
        assert [w.split(" make")[0] for w in lines] == [
            "pyArchInit documentation: 3 answer(s) on the Combinar rows",
            "pyArchInit documentation: 6 answer(s) on the DOC rows",
            "pyArchInit documentation: 6 answer(s) on the Extractor rows"]
        assert not [n for n in g.nodes if type(n).__name__ == "CommentNode"]
        assert len(_docs(g, _unit(g, "1.US1").node_id)) == 3
        assert not any("documentazione" in (n.data or {}) for n in g.nodes
                       if isinstance(getattr(n, "data", None), dict))
    GraphIngestor().populate_list(projected, db, sito=SITO, dry_run=False)
    assert all(_cells(db)[us] == yes for _, us in rows)
    back = _there_and_back(db, tmp_path)
    assert back["1"] == yes and not any(C.read(back[us]) for _, us in rows)


def test_the_import_says_it_and_the_database_keeps_it(tmp_path):
    cell = "[['Fotografie', 'forse'], ['Sezioni', 'Si'], ['Piante', 'No']]"
    db = _db(tmp_path, {"1": cell})
    p = GraphProjector()
    g = p.populate_graph(db, sito=SITO)
    assert len(_notes(g, _unit(g, "1.US1").node_id)) == 2
    assert sum("working notes" in w for w in p.warnings) == 1
    # a new document is written, and the two answers without one stay
    uid = _unit(g, "1.US1").node_id
    g.add_node(DocumentNode("d9", "Diario", "Tav. 9"))
    g.add_edge("e9", uid, "d9", "has_documentation")
    GraphIngestor().populate_list(g, db, sito=SITO, dry_run=False)
    assert ast.literal_eval(_cells(db)["1"]) == ast.literal_eval(cell) + [["Diario", "Tav. 9"]]


def test_reading_twice_adds_nothing_and_a_text_of_a_person_stays():
    g, u = _old("[['Fotografie', 'Tav. 3'], ['Sezioni', 'boh']]")
    migrate_legacy_row_fields(g)
    n = len(g.nodes), len(g.edges)
    u.data["documentazione"] = "[['Fotografie', 'Tav. 3'], ['Sezioni', 'boh']]"
    migrate_legacy_row_fields(g)
    assert (len(g.nodes), len(g.edges)) == n
    _docs(g)[0].description = "Le foto del saggio"
    u.data["documentazione"] = "[['Fotografie', 'Tav. 4']]"
    migrate_legacy_row_fields(g)
    assert _docs(g)[0].description == "Le foto del saggio"
    assert any("Tav. 4" in t for t in _notes(g))


# ── 3. the ids ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("cell", [
    [["Φωτογραφίες", "Ναι"], ["Κατόψεις", "Ναι"], ["Τομή 2", "Ναι"], ["Κάτοψη 2", "Ναι"]],
    [["صور فوتوغرافية", "نعم"], ["مخططات", "نعم"], ["مقاطع", "نعم"]],
    [["Foto A", "Si"], ["Foto-A", "Si"], ["Foto A", "Tav. 1"], ["Foto A", "Tav. 2"]],
    [["—", "Si"], ["…", "Si"]]])
def test_no_two_entries_of_a_unit_share_an_id(cell):
    ids = []
    for _ in range(2):
        g, u = _old(str(cell))
        migrate_legacy_row_fields(g)
        ids.append([d.node_id for d in _docs(g)])
        assert RowReader(g).documents(u)["documentazione"] == str(cell)
    assert ids[0] == ids[1] and len(set(ids[0])) == len(cell)
    assert all(i != "u1_doc_" for i in ids[0])


def test_the_latin_ids_are_the_ones_of_before():
    assert C.slug("Fotografie") == "fotografie"
    assert C.slug("Secțiuni") == "sec_iuni" and C.slug("ICCD-Foto") == "iccd_foto"
    assert C.slug("Κατόψεις") == "κατόψεις"


def test_a_greek_and_an_arabic_id_travel_in_rdf(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    g, _ = _old("[['Κατόψεις', 'Ναι'], ['صور فوتوغرافية', 'نعم']]")
    migrate_legacy_row_fields(g)
    path = tmp_path / "g.ttl"
    RDFExporter(str(path)).export_single_graph(g)
    text = path.read_text(encoding="utf-8")
    names = {str(o) for o in rdflib.Graph().parse(data=text, format="turtle").objects()}
    assert {"Κατόψεις", "صور فوتوغرافية"} <= names


# ── 4. the way back ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("cell", [
    "[['Photographs', 'Yes'], ['Plans', 'Yes'], ['Sections', 'Pl. 4']]",
    "[['Fotografías', 'Sí'], ['Planimetrías', 'Sí'], ['Secciones', 'Lám. 4']]",
    "[['Fotografii', 'Da'], ['Planimetrii', 'Da'], ['Secțiuni', 'Pl. 4']]"],
    ids=["en", "es", "ro"])
def test_the_same_cell_comes_back(cell, tmp_path):
    back = _there_and_back(_db(tmp_path, {"1": cell, "2": cell}), tmp_path)
    assert back["1"] == cell and back["2"] == cell


@pytest.mark.parametrize("lingua, yes", [("en_US", "Yes"), ("ES", "Sí"), ("ro", "Da"), ("PL", "Tak")])
def test_a_document_without_an_answer_has_the_yes_of_the_database(lingua, yes, tmp_path):
    db = _db(tmp_path, {}, lingua)
    g = GraphProjector().populate_graph(db, sito=SITO)
    g.add_node(DocumentNode("d1", "Foto", "Una veduta"))
    g.add_edge("e1", _unit(g, "1.US1").node_id, "d1", "has_documentation")
    GraphIngestor().populate_list(g, db, sito=SITO, dry_run=False)
    assert _cells(db)["1"] == str([["Foto", yes]])


def test_without_a_language_the_yes_is_the_one_of_the_other_documents():
    g, u = _old("[['Photographs', 'Yes'], ['Plans', '']]")
    migrate_legacy_row_fields(g)
    reader = RowReader(g)
    assert reader.documents(u)["documentazione"] == "[['Photographs', 'Yes'], ['Plans', 'Yes']]"
    reader.words = Words("de")
    assert reader.documents(u)["documentazione"] == "[['Photographs', 'Yes'], ['Plans', 'Ja']]"


def test_the_cell_beside_the_one_of_the_database():
    db = "[['Foto','Oui'], ['Piante', 'No'], ['Sezioni', 'Tav. 1'], ['Dias', 'Si']]"
    same = "[['Dias', 'Yes'], ['Sezioni', 'Tav. 1'], ['Foto', 'Si']]"
    assert C.same(db, same) is True and C.fit(same, db) == db
    changed = "[['Foto', 'Si'], ['Piante', 'Si'], ['Sezioni', 'Tav. 2']]"
    assert C.same(db, changed) is False
    assert C.fit(changed, db) == "[['Foto', 'Oui'], ['Piante', 'Si'], ['Sezioni', 'Tav. 2']]"


# ── 5. a document several units share ────────────────────────────────────────

@pytest.mark.parametrize("did", ["u1_doc_fotografie", "a-shared-id"])
def test_a_shared_document_is_an_entry_of_each_unit(did):
    g = Graph("g")
    units = [StratigraphicUnit(f"u{i}", f"US{i}", "") for i in (1, 2)]
    for u in units:
        g.add_node(u)
    g.add_node(DocumentNode(did, "Fotografie", "Tav. 3"))
    for u in units:
        g.add_edge(f"e{u.node_id}", u.node_id, did, "has_documentation")
    reader = RowReader(g)
    for u in units:
        assert reader.documents(u) == {"documentazione": "[['Fotografie', 'Tav. 3']]"}


def test_a_document_row_and_a_file_are_not_entries():
    g = Graph("g")
    u = StratigraphicUnit("u1", "US1", "")
    row = DocumentNode("d1", "DOC4001", "Diario")
    row.attributes["node_uuid"] = "d1"
    for n in (u, row, DocumentNode("doc::path::a.pdf", "a.pdf", "", url="a.pdf")):
        g.add_node(n)
    for d in ("d1", "doc::path::a.pdf"):
        g.add_edge(f"e_{d}", "u1", d, "has_documentation")
    assert is_row_born(row)
    assert RowReader(g).documents(u) == {"doc_usv": "a.pdf"}
