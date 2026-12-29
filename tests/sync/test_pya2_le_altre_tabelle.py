"""MICRO-PYA2 (E.D., 29 Dec 2026): the tables that are not the units' — a row is
a record of the class its mapping names, linked to the rows of other tables, and
goes back by the same file.

Only the GRAMMAR is tested here, on a small database and small mappings: the
mappings of pyArchInit are in the community package (em-profiles).
"""
from __future__ import annotations

import json
import sqlite3

import pytest

pytest.importorskip("sqlalchemy")

from s3dgraphy.mappings import contract, mapping_registry
from s3dgraphy.mappings.authoring import apply_mapping, validate_mapping
from s3dgraphy.sync.table_ingestor import TableIngestor

SCHEMA = """
create table us_table (id_us integer primary key, sito text, area text, us text, unita_tipo text, node_uuid text);
create table finds (id integer primary key, sito text, num integer, area text, us text, material text,
                    weight real, measures text, terms text, notes text, unread text);
create table samples (id integer primary key, sito text, num integer, us text, find integer);
create table people (id integer primary key, sito text, name text);
create table days (id integer primary key, sito text, who integer, day text, kind text);
create table costs (id integer primary key, sito text, what text, spent real);
create table bags (id integer primary key, sito text, num text, us text);
create table counts (id integer primary key, bag integer, n integer, class text);
insert into us_table values (1,'S','1','10','US','u-10'),(2,'S','1','11','US','u-11'),(3,'S','2','10','US','u-10b'),
                            (4,'T','1','10','US','t-10');
insert into finds values (1,'S',1,'1','10','Ceramica',31.5,'[[''Lunghezza'',''mm'',''35''],[''Arco'',''mm'',''9'']]',
                          '[[''Malta''],[''Ghiaia'']]','un orlo','resta'),
                         (2,'S',2,null,'10','Vetro',5,null,null,null,null),
                         (3,'S',3,'1','99','Osso',null,null,null,null,null),
                         (4,'T',1,'1','10','Osso',null,null,null,null,null);
insert into samples values (1,'S',1,'10-11',1),(2,'S',1,'11',null);
insert into people values (1,'S','Anna Verdi'),(2,'S','Luca Neri');
insert into days values (1,'S',1,'2026-05-04','Lavorativa'),(2,'S',2,'2026-05-04','Lavorativa'),(3,'S',2,'2026-05-05','Malattia');
insert into costs values (1,'S','Setacci',1200),(2,'S','Casse',1200),(3,'S','Solo prevista',null);
insert into bags values (1,'S','C01','10');
insert into counts values (1,1,12,'Ceramica'),(2,7,3,'Vetro');
"""


def _mapping(table, cols, settings=None, **top):
    return {"name": table, "version": "1.6.0",
            "table_settings": {"format_type": "sqlite", "table_name": table,
                               "reader": "records", **(settings or {})},
            "column_mappings": cols, **top}


SITO = {"is_filter": True}
TO_US = {"table": "us_table", "mapping": "t_us", "target_column": "us", "match": {"sito": "sito"}}
KEY = {"id": {"notes": [{"text": "the key of the table", "status": "certain", "author": "test",
                         "date": "2026-12-29"}]}}
US = {"name": "us", "version": "1.6.0", "table_settings": {"format_type": "sqlite", "table_name": "us_table"},
      "column_mappings": {"sito": SITO, "us": {"node_type": "US", "is_id": True},
                          "node_uuid": {"node_type": "US", "is_passthrough": True}}}
FINDS = _mapping("finds", {
    "sito": SITO, "num": {"node_type": "SpecialFindUnit", "is_id": True}, "area": SITO,
    "us": {"row_link": {**TO_US, "match": {"sito": "sito", "area": "area"}, "edge_type": "is_part_of"}},
    "material": {"node_type": "PropertyNode", "property_name": "material_type"},
    "weight": {"node_type": "PropertyNode", "property_name": "weight", "unit": "g"},
    "measures": {"node_type": "PropertyNode", "cell_format": "measures", "measures": {
        "name": 0, "unit": 1, "value": 2, "qualia": {"Lunghezza": "length"}}},
    "terms": {"node_type": "PropertyNode", "property_name": "inclusions", "cell_format": "list"},
    "notes": {"node_type": "SpecialFindUnit", "is_description": True},
}, {"record_id": "find::{sito:slug}::{@name}"})
SAMPLES = _mapping("samples", {
    "sito": SITO, "num": {"node_type": "SampleNode", "is_id": True},
    "us": {"row_link": {**TO_US, "edge_type": "sampled_from", "range": "-"}},
    "find": {"row_link": {"table": "finds", "mapping": "t_finds", "target_column": "num",
                          "match": {"sito": "sito"}, "edge_type": "sampled_from"}},
}, {"record_id": "sample::{sito:key}::{@name:key}"})
PEOPLE = _mapping("people", {
    "sito": SITO, "name": {"cidoc": "crm:E21_Person", "cidoc_direct": True, "is_id": True}},
    {"record_id": "person::{id}", "same_as": "author::{@name:key}"},
    study_link={"cidoc": "crm:P14_carried_out_by"}, excluded_columns=KEY)
DAYS = _mapping("days", {
    "sito": SITO, "id": {"cidoc": "crm:E7_Activity", "cidoc_direct": True, "is_id": True},
    "who": {"row_link": {"table": "people", "mapping": "t_people", "target_column": "id",
                         "cidoc": "crm:P14_carried_out_by"}},
    "day": {"is_linked_entity": True, "cidoc": "crm:E52_Time-Span", "link_cidoc": "crm:P4_has_time-span"},
    "kind": {"node_type": "PropertyNode", "property_name": "type", "required": {"except": ["Malattia"]}},
}, {"record_id": "day::{id}"}, study_link={"cidoc": "crm:P9_consists_of"})
COSTS = _mapping("costs", {
    "sito": SITO, "what": {"cidoc": "crm:E96_Purchase", "is_id": True},
    "spent": {"is_linked_entity": True, "is_own": True, "required": True,
              "cidoc": "crm:E97_Monetary_Amount", "link_cidoc": "crm:P179_had_sales_price"},
}, {"record_id": "cost::{id}"}, excluded_columns=KEY)
BAGS = _mapping("bags", {
    "sito": SITO, "num": {"node_type": "FindsBagNode", "is_id": True},
    "us": {"row_link": {**TO_US, "edge_type": "collected_from"}},
}, {"record_id": "bag::{id}"}, excluded_columns=KEY)
COUNTS = _mapping("counts", {
    "id": {"node_type": "PropertyNode", "property_name": "finds_count", "is_id": True, "unit": "n"},
    "bag": {"row_link": {"table": "bags", "mapping": "t_bags", "target_column": "id",
                         "edge_type": "has_property", "reverse": True, "required": True}},
    "n": {"property_part": "value", "required": True}, "class": {"property_element": "find_class"},
}, {"record_id": "count::{id}"})
ALL = {"t_us": US, "t_finds": FINDS, "t_samples": SAMPLES, "t_people": PEOPLE, "t_days": DAYS,
       "t_costs": COSTS, "t_bags": BAGS, "t_counts": COUNTS}


@pytest.fixture
def db(tmp_path, monkeypatch):
    folder = tmp_path / "maps"
    folder.mkdir()
    for name, m in ALL.items():
        (folder / f"{name}.json").write_text(json.dumps(m), encoding="utf-8")
    dirs = {k: list(v) for k, v in mapping_registry._mapping_directories.items()}
    monkeypatch.setattr(mapping_registry, "_mapping_directories", dirs)
    mapping_registry.add_mapping_directory("pyarchinit", str(folder))
    path = str(tmp_path / "t.sqlite")
    with sqlite3.connect(path) as c:
        c.executescript(SCHEMA)
    return path


def _in(db, *names, site="S"):
    graph, answers = None, []
    for name in names:
        r = apply_mapping(ALL[name], db, graph=graph, mode="bake", options={"site": site})
        assert r["ok"], (name, r["errors"])
        graph = r["graph"] if graph is None else graph
        answers.append(r)
    return graph, answers


def _edges(graph, edge_type):
    return {(e.edge_source, e.edge_target) for e in graph.edges if e.edge_type == edge_type}


def _row(db, table, uid=1):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    return dict(c.execute(f"select * from {table} where id=?", (uid,)).fetchone())


def _go_back(db, name, graph, **k):
    return TableIngestor(ALL[name]).update(graph, f"sqlite:///{db}", site="S", **k)


def test_a_row_is_a_record_of_its_class_and_never_a_unit(db):
    graph, answers = _in(db, "t_us", "t_finds")
    find = graph.find_node_by_id("find::s::1")
    assert type(find).__name__ == "SpecialFindUnit" and find.description == "un orlo"
    assert answers[1]["rows"] == 3
    weight = graph.find_node_by_id("find::s::1_weight")
    assert (weight.value, weight.data["unit"]) == ("31.5", "g")
    length = graph.find_node_by_id("find::s::1_length")
    assert (length.value, length.property_type, length.data["unit"]) == ("35", "length", "mm")
    said = "\n".join(answers[1]["warnings"])
    assert "Unit numbers" not in said and "whose name has no quale" in said


def test_a_link_finds_the_row_and_invents_nothing(db):
    graph, answers = _in(db, "t_us", "t_finds")
    # the area tells the two units 10 apart; without it the cell names both
    assert _edges(graph, "is_part_of") == {("find::s::1", "u-10")}
    said = "\n".join(answers[1]["warnings"])
    assert "1 name more than one row, not linked: 2 → 10" in said
    assert "1 name no row of us_table: 3 → 99" in said
    alone, answers = _in(db, "t_finds")
    assert not _edges(alone, "is_part_of")
    assert "import that table first" in "\n".join(answers[0]["warnings"])


def test_a_sample_is_one_with_the_code_of_its_unit_and_reads_an_interval(db):
    graph, answers = _in(db, "t_us", "t_finds", "t_samples")
    assert ("sample::s::1", "find::s::1") in _edges(graph, "sampled_from")
    assert ("sample::s::1", "u-11") in _edges(graph, "sampled_from")
    assert "the identity of another row, said once" in "\n".join(answers[2]["warnings"])


def test_the_study_its_people_and_their_days(db):
    graph, answers = _in(db, "t_people", "t_days")
    study = next(n for n in graph.nodes if type(n).__name__ == "StudyNode")
    assert "The graph declared no study" in "\n".join(answers[0]["warnings"])
    assert _edges(graph, "crm:P14_carried_out_by") == {
        (study.node_id, "person::1"), (study.node_id, "person::2"),
        ("day::1", "person::1"), ("day::2", "person::2")}
    assert graph.find_node_by_id("day::3") is None          # a day of sickness is no activity
    assert len({t for _s, t in _edges(graph, "crm:P4_has_time-span")}) == 1


def test_an_author_of_the_graph_is_the_person(db):
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.author_node import AuthorNode
    graph = Graph(graph_id="g")
    graph.add_node(AuthorNode(node_id="author::anna_verdi", name="Anna Verdi"))
    for name in ("t_people", "t_days"):
        assert apply_mapping(ALL[name], db, graph=graph, options={"site": "S"})["ok"]
    assert graph.find_node_by_id("person::1") is None
    assert ("day::1", "author::anna_verdi") in _edges(graph, "crm:P14_carried_out_by")


def test_two_equal_amounts_are_two_and_what_was_not_spent_makes_no_purchase(db):
    graph, answers = _in(db, "t_costs")
    amounts = {t for _s, t in _edges(graph, "crm:P179_had_sales_price")}
    assert len(amounts) == 2 and graph.find_node_by_id("cost::3") is None
    assert "1 rows: nothing in spent" in "\n".join(answers[0]["warnings"])


def test_a_count_is_of_its_bag(db):
    graph, _ = _in(db, "t_us", "t_bags", "t_counts")
    from s3dgraphy import sampling
    # two units 10 without the area: the bag stays unlinked, the count is its own
    assert sampling.bag_counts(graph, "bag::1") == [
        {"find_class": "Ceramica", "find_part": None, "count": 12}]
    assert graph.find_node_by_id("count::2") is None        # its bag is not there


def test_one_site_into_its_graph_and_one_graph_per_site(db):
    r = apply_mapping(FINDS, db, mode="bake")
    assert len(r["sites"]) == 2
    graph, _ = _in(db, "t_finds", site="T")
    assert [n.node_id for n in graph.nodes if type(n).__name__ == "SpecialFindUnit"] == ["find::t::1"]


def test_an_untouched_graph_writes_nothing(db):
    names = ["t_us", "t_finds", "t_samples", "t_people", "t_days", "t_costs", "t_bags", "t_counts"]
    graph, _ = _in(db, *names)
    for name in names[1:]:
        rep = _go_back(db, name, graph)
        assert (rep.updated, rep.changes, rep.cleared, rep.errors) == (0, [], [], []), name
        assert rep.matched, name


def test_what_changed_goes_back_and_nothing_else(db):
    graph, _ = _in(db, "t_us", "t_finds")
    before = _row(db, "finds")
    graph.find_node_by_id("find::s::1").description = "orlo di olla"
    graph.find_node_by_id("find::s::1_weight").value = "40"
    graph.find_node_by_id("find::s::1_length").value = "36"
    graph.find_node_by_id("find::s::1_inclusions_malta").value = "Calce"
    edge = next(e for e in graph.edges if e.edge_type == "is_part_of")
    graph.remove_edge(edge.edge_id)
    graph.add_edge("moved", "find::s::1", "u-10b", "is_part_of")
    dry = _go_back(db, "t_finds", graph, dry_run=True)
    assert dry.updated == 1 and _row(db, "finds") == before
    assert _go_back(db, "t_finds", graph).updated == 1
    after = _row(db, "finds")
    assert {k: v for k, v in after.items() if v != before[k]} == {
        "notes": "orlo di olla", "weight": 40.0, "area": "2",
        "measures": "[['Lunghezza', 'mm', '36'], ['Arco', 'mm', '9']]",
        "terms": "[['Calce'], ['Ghiaia']]"}
    assert _go_back(db, "t_finds", graph).updated == 0


def test_an_emptied_value_is_said_and_written_only_on_request(db):
    graph, _ = _in(db, "t_finds")
    graph.remove_node("find::s::1_material_type")
    rep = _go_back(db, "t_finds", graph)
    assert rep.updated == 0 and [c["column"] for c in rep.cleared] == ["material"]
    assert _row(db, "finds")["material"] == "Ceramica"
    _go_back(db, "t_finds", graph, clear=True)
    assert _row(db, "finds")["material"] is None


def test_two_values_for_one_cell_are_not_chosen(db):
    from s3dgraphy.sampling import set_property
    graph, _ = _in(db, "t_us", "t_finds")
    graph.add_edge("second", "find::s::1", "u-11", "is_part_of")
    rep = _go_back(db, "t_finds", graph)
    assert rep.updated == 0 and [u["column"] for u in rep.unsaid] == ["us"]
    set_property(graph, "find::s::3", "material_type", "Avorio")
    rep = _go_back(db, "t_finds", graph)
    assert [c["is"] for c in rep.changes] in ([], ["Avorio"])


def test_a_new_record_is_inserted_only_when_named(db):
    from s3dgraphy.nodes.stratigraphic_node import SpecialFindUnit
    from s3dgraphy.sampling import set_property
    graph, _ = _in(db, "t_us", "t_finds")
    graph.add_node(SpecialFindUnit("new-find", "7", description="fibula"))
    set_property(graph, "new-find", "material_type", "Bronzo")
    graph.add_edge("e7", "new-find", "u-11", "is_part_of")
    rep = _go_back(db, "t_finds", graph)
    assert rep.new == ["new-find"] and rep.inserted == 0
    rep = _go_back(db, "t_finds", graph, insert=["new-find", "u-10"])
    assert rep.inserted == 1 and len(rep.errors) == 1
    row = _row(db, "finds", 5)
    assert (row["sito"], row["num"], row["us"], row["material"], row["notes"]) == (
        "S", 7, "11", "Bronzo", "fibula")


@pytest.mark.parametrize("change, word", [
    ({"table_settings": {**FINDS["table_settings"], "reader": "righe"}}, "reader"),
    ({"table_settings": {k: v for k, v in FINDS["table_settings"].items() if k != "reader"}},
     "read only with"),
    ({"table_settings": {k: v for k, v in FINDS["table_settings"].items() if k != "record_id"}},
     "needs its identity"),
    ({"table_settings": {**FINDS["table_settings"], "record_id": "x::{nope:boh}"}}, "boh"),
    ({"place_chain": ["comune"]}, "place_chain"),
    ({"study_link": {}}, "study_link"),
])
def test_the_keys_are_checked(change, word):
    assert validate_mapping(FINDS)["ok"], validate_mapping(FINDS)["errors"]
    bad = validate_mapping({**FINDS, **change})
    assert not bad["ok"] and word in " ".join(bad["errors"])


def test_the_links_of_a_column_are_checked():
    cols = FINDS["column_mappings"]
    for spec, word in (({"table": "us_table"}, "target_column"),
                       ({**TO_US, "edge_type": "is_near"}, "is_near"),
                       ({**TO_US, "edge_type": "is_part_of", "cidoc": "crm:P46i"}, "one of the two"),
                       ({**TO_US, "match": {"area": "zona"}, "edge_type": "is_part_of"}, "zona")):
        bad = validate_mapping({**FINDS, "column_mappings": {**cols, "us": {"row_link": spec}}})
        assert not bad["ok"] and word in " ".join(bad["errors"]), word
    bad = validate_mapping({**FINDS, "column_mappings": {
        **cols, "notes": {"property_element": "find_class"}}})
    assert not bad["ok"]


def test_the_table_of_the_units_does_not_go_back_from_here():
    with pytest.raises(ValueError):
        TableIngestor(US)


def test_the_contract_reads_these_mappings(tmp_path):
    for name, m in ALL.items():
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(m), encoding="utf-8")
        verdict = contract.validate_file(str(path))
        assert verdict["ok"], (name, verdict)
