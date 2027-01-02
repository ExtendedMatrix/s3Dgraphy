"""MICRO-PYA6 (E.D., 29 Dec 2026): what a count counts, which part and how many are
three separate things; the diameter of the rim; the forms that ask for a word."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

pytest.importorskip("sqlalchemy")

from s3dgraphy import sampling
from s3dgraphy.graph import Graph
from s3dgraphy.mappings import mapping_registry
from s3dgraphy.mappings.authoring import apply_mapping, validate_mapping
from s3dgraphy.merge.graph_merger import GraphMerger
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
from s3dgraphy.sync.table_ingestor import TableIngestor
from s3dgraphy.terms import make_term, term_of

ROOT = Path(__file__).resolve().parents[2]
EM = "https://w3id.org/extendedmatrix/vocab/"
OWN = "https://example.org/list/"
SITO = {"is_filter": True}
COOK, FINE = OWN + "type/cook", OWN + "type/fine"


def _t(uri, label, lang="it"):
    return {"concept": uri, "label": label, "lang": lang}


BAGS = {"name": "bags", "version": "1.6.0",
        "table_settings": {"format_type": "sqlite", "table_name": "bags", "reader": "records",
                           "record_id": "bag::{num}"},
        "column_mappings": {"sito": SITO, "num": {"node_type": "FindsBagNode", "is_id": True}}}
COUNTS = {"name": "counts", "version": "1.6.0",
          "table_settings": {"format_type": "sqlite", "table_name": "counts", "reader": "records",
                             "record_id": "count::{id}"},
          "column_mappings": {
              "id": {"node_type": "PropertyNode", "property_name": "finds_count", "is_id": True,
                     "unit": "n"},
              "bag": {"row_link": {"table": "bags", "mapping": "t6_bags", "target_column": "num",
                                   "edge_type": "has_property", "reverse": True, "required": True}},
              "n": {"property_part": "value", "required": True},
              "class": {"property_element": "find_class",
                        "source_list": {"code": "1", "name": "Classe", "scheme": OWN + "class/"},
                        "value_terms": {"vocabulary": "em-find-class", "terms": {
                            "Ceramica": _t(EM + "find-class/pottery", "Ceramica")}}},
              "type": {"property_element": "concept", "value_terms": {
                  "vocabulary": "t", "terms": {"Da fuoco": _t(COOK, "Da fuoco"),
                                               "Fine": _t(FINE, "Fine")}}},
              "part": {"property_element": "find_part", "value_terms": {
                  "vocabulary": "em-find-part", "terms": {
                      "Frammento di orlo": _t(EM + "find-part/rim", "Frammento di orlo"),
                      "Rim fragment": _t(EM + "find-part/rim", "Rim fragment", "en")}}}}}
SCHEMA = """
create table bags (id integer primary key, sito text, num text);
create table counts (id integer primary key, bag text, n text, class text, type text, part text);
insert into bags values (1,'S','C1'),(2,'S','C2');
insert into counts values (1,'C1','7','Ceramica','Da fuoco','frammento di orlo'),
  (2,'C1','3','Ceramica','Fine','Frammento di orlo'),
  (3,'C2','2','Ceramica','Da fuoco','Rim fragment'),
  (4,'C2','10-50','Pietra','Ignoto','Lamina');
"""


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("EM_VOCABULARIES_DIR", str(tmp_path / "vocab"))
    folder = tmp_path / "maps"
    folder.mkdir()
    (folder / "t6_bags.json").write_text(json.dumps(BAGS), encoding="utf-8")
    dirs = {k: list(v) for k, v in mapping_registry._mapping_directories.items()}
    monkeypatch.setattr(mapping_registry, "_mapping_directories", dirs)
    mapping_registry.add_mapping_directory("pyarchinit", str(folder))
    path = str(tmp_path / "t.sqlite")
    with sqlite3.connect(path) as c:
        c.executescript(SCHEMA)
    return path


def _read(db, counts=COUNTS):
    first = apply_mapping(BAGS, db, mode="bake", options={"site": "S"})
    assert first["ok"], first["errors"]
    second = apply_mapping(counts, db, graph=first["graph"], mode="bake")
    assert second["ok"], second["errors"]
    return first["graph"], "\n".join(second["warnings"])


def test_what_which_part_and_how_many_are_apart(db):
    graph, said = _read(db)
    one = graph.find_node_by_id("count::1")
    assert (one.value, one.data["find_class"], one.data["find_part"]) == (7, "pottery", "rim")
    assert term_of(one, graph)["concept"] == COOK
    # no key, no concept, no number: the word stays, the concept is not invented
    odd = graph.find_node_by_id("count::4")
    assert (odd.value, odd.data["find_class"], odd.data["find_part"]) == ("10-50", "Pietra", "Lamina")
    assert term_of(odd, graph) is None and "a word of type with no concept" in said and "Ignoto" in said


def test_how_many_rims_of_cooking_ware(db):
    graph, _ = _read(db)
    assert sampling.sum_counts(graph, find_part="rim", concept=COOK) == {
        "total": 9, "counts": 2, "not_numbers": []}
    assert sampling.sum_counts([graph, graph], find_part="rim", concept=COOK)["total"] == 18
    assert sampling.sum_counts(graph, find_class="pottery")["total"] == 12
    assert sampling.sum_counts(graph) == {"total": 12, "counts": 3, "not_numbers": ["10-50"]}


def test_the_total_of_a_class_is_not_added_to_its_parts():
    graph = Graph(graph_id="g")
    graph.add_node(StratigraphicUnit("u", "US1"))
    sampling.add_count(graph, "u", "P1", 12, find_class="pottery")
    sampling.add_count(graph, "u", "P1", 2, find_class="pottery", find_part="rim")
    assert sampling.sum_counts(graph, find_class="pottery")["total"] == 12
    assert sampling.sum_counts(graph, find_part="rim")["total"] == 2


def test_two_typologies_of_one_part_are_two_counts():
    graph = Graph(graph_id="g")
    graph.add_node(StratigraphicUnit("u", "US1"))
    cook, fine = (make_term(u, u[-4:], "it") for u in (COOK, FINE))
    a = sampling.add_count(graph, "u", "P1", 2, find_class="pottery", find_part="rim", concept=cook)
    b = sampling.add_count(graph, "u", "P1", 5, find_class="pottery", find_part="rim", concept=fine)
    plain = sampling.add_count(graph, "u", "P1", 1, find_class="pottery", find_part="rim")
    assert len({a.node_id, b.node_id, plain.node_id}) == 3
    assert len({GraphMerger._qualia_key(p, graph) for p in (a, b, plain)}) == 3
    again = sampling.add_count(graph, "u", "P1", 3, find_class="pottery", find_part="rim", concept=cook)
    assert again is a and a.value == 3


def test_an_untouched_count_writes_nothing_and_a_changed_one_its_own_word(db):
    graph, _ = _read(db)
    back = TableIngestor(COUNTS)
    rep = back.update(graph, f"sqlite:///{db}")
    assert (rep.changes, rep.cleared, rep.errors) == ([], [], []) and rep.matched == 4
    graph.find_node_by_id("count::4").data.update(
        find_part="rim", find_class="pottery", concept=make_term(FINE, "Fine", "it"))
    graph.find_node_by_id("count::1").value = 8
    back.update(graph, f"sqlite:///{db}")
    rows = sqlite3.connect(db).execute("select * from counts where id in (1,4) order by id").fetchall()
    assert rows == [(1, "C1", "8", "Ceramica", "Da fuoco", "frammento di orlo"),
                    (4, "C2", "10-50", "Ceramica", "Fine", "Frammento di orlo")]
    assert back.update(graph, f"sqlite:///{db}").updated == 0


def test_a_word_of_another_language_finds_the_key_through_the_list(db):
    from s3dgraphy.authorities import packages as pk
    skos = "http://www.w3.org/2004/02/skos/core#"
    rdf = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
    cer, scheme = OWN + "class/cer", OWN + "class/"
    data = "\n".join([
        f"<{scheme}> <{rdf}> <{skos}ConceptScheme> .",
        f"<{cer}> <{rdf}> <{skos}Concept> .", f"<{cer}> <{skos}inScheme> <{scheme}> .",
        f'<{cer}> <{skos}prefLabel> "Ceramica"@it .', f'<{cer}> <{skos}prefLabel> "Keramik"@de .', ""])
    pk._write({"format": pk.PACKAGE_FORMAT, "id": "t6", "version": "1.0.0",
               "snapshot_date": "2026-12-29", "license": "CC0-1.0", "attribution": "test",
               "tier": "A", "languages": [], "scheme": scheme,
               "source": {"file": "source/t.nt", "format": "nt"}}, data.encode("utf-8"), "test", local=True)
    with sqlite3.connect(db) as c:
        c.execute("update counts set class='Keramik' where id=1")
    graph, _ = _read(db)
    assert graph.find_node_by_id("count::1").data["find_class"] == "pottery"
    assert not TableIngestor(COUNTS).update(graph, f"sqlite:///{db}").changes


def test_an_element_may_be_stated(db):
    cols = {**COUNTS["column_mappings"], "class": {
        "constant": "animal_bone", "property_element": "find_class",
        "notes": [{"text": "stated", "status": "certain", "author": "t", "date": "2026-12-29"}]}}
    graph, _ = _read(db, {**COUNTS, "column_mappings": cols})
    assert graph.find_node_by_id("count::4").data["find_class"] == "animal_bone"
    bad = validate_mapping({**COUNTS, "column_mappings": {**cols, "class": {
        "constant": "x", "node_type": "PropertyNode", "property_name": "type"}}})
    assert not bad["ok"]


def test_the_rim_has_a_diameter_of_its_own():
    from s3dgraphy.mappings.contract import known_property_names
    doc = json.loads((ROOT / "src/s3dgraphy/JSON_config/em_qualia_types.json").read_text("utf-8"))
    qualia = {q["id"]: q for c in doc["qualia_categories"]
              for s in (c["subcategories"].values() if isinstance(c["subcategories"], dict)
                        else c["subcategories"]) for q in s["qualia"]}
    assert qualia["rim_diameter"]["mappings"]["cidoc_crm"] == "E54_Dimension"
    assert known_property_names()["rim_diameter"] == "rim_diameter"


def test_the_forms_that_ask_for_a_word_are_issue_forms():
    yaml = pytest.importorskip("yaml")
    folder = ROOT / ".github" / "ISSUE_TEMPLATE"
    asked = {"quale_request.yml": {"name", "definition", "values", "unit", "cidoc", "users", "examples"},
             "class_or_relation_request.yml": {"name", "definition", "ends", "cidoc", "users", "examples"}}
    page = (ROOT / "CONTRIBUTING.md").read_text("utf-8")
    for name, ids in asked.items():
        form = yaml.safe_load((folder / name).read_text("utf-8"))
        assert form["labels"] and {"name", "description", "body"} <= set(form)
        assert ids <= {b.get("id") for b in form["body"]}
        assert f"template={name}" in page
