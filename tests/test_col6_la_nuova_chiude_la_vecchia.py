"""MICRO-COL6 (E.D., 28 Dec 2026, 08:33).

1 · «Questa seconda unità stratigrafica si comporta come un continuity node: fino
a che non subentra la nuova, quella precedente c'è, e quando c'è la nuova l'altra
sparisce.» A computed rule: no BR written.
2 · The Narrative: citing an epoch does not explain its models.
3 · «Import with a mapping» counts the columns on the header row it recognises.
"""
import importlib.util
import json
import os
import pathlib
import shutil

import pytest

from s3dgraphy import api
from s3dgraphy.graph import Graph
from s3dgraphy.mappings import mapping_registry
from s3dgraphy.unit_life import closed_by, unit_life

FIX = pathlib.Path(__file__).resolve().parent / "fixtures"
REAL = pathlib.Path(os.path.expanduser(
    "~/Documents/GitHub/_datasets/SegniSanPietro/caso-di-studio-EM/EM/SanPietro_sourcelist.xlsx"))


def _maker(name):
    spec = importlib.util.spec_from_file_location(name, FIX / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("maker, fixture", [
    ("make_unit_successor_parity", "unit-successor-parity.json"),
    ("make_unexplained_reconstructions_parity", "unexplained-reconstructions-parity.json")])
def test_the_parity_file_is_what_the_library_says(maker, fixture):
    assert (FIX / fixture).read_text(encoding="utf-8") == _maker(maker).text()


# ── 1 · the newer unit closes the older ─────────────────────────────────────

CASES = {c["name"]: c for c in json.loads((FIX / "unit-successor-parity.json").read_text(encoding="utf-8"))["cases"]}


def _graph(name):
    g, _ = api.load_emjson({"version": "1.0", "active_graph_id": "g1",
                            "graphs": {"g1": json.loads(json.dumps(CASES[name]["graph"]))}})
    return g


@pytest.mark.parametrize("name, unit, epochs, end, kind, by", [
    ("US12b changed_from US12: the older ends when the newer begins", "US12", ["roman"], 300, "successor", "US12b"),
    ("the same said with changed_to", "US12", ["roman"], 300, "successor", "US12b"),
    ("the newer has a date and no epoch", "US12", ["roman"], 450, "successor", "US12b"),
    ("an epoch between the two: the older is there too", "US12", ["roman", "late"], 600, "successor", "US12b"),
    ("one epoch, the newer dated", "US12", ["roman"], 150, "successor", "US12b"),
    ("one epoch, no date", "US12", ["roman"], 300, "epoch_limit", "US12b"),
    ("one epoch without dates", "US12", ["undated"], None, None, "US12b"),
    ("a virtual unit is extended up to the newer", "USV12", ["roman", "late"], 600, "successor", "US12b"),
    ("a BR before the newer: taken away, then put back", "US12", ["roman", "late"], 400, "dated", "BR1"),
    ("a BR after the beginning of the newer contradicts", "US12", ["roman"], 300, "successor", "US12b"),
    ("a chain of three: each closes the one before", "US12b", ["late", "medieval"], 1900, "successor", "US12c"),
    ("a chain of finds", "VSF7", ["roman"], 300, "successor", "RSF7b"),
    ("a cycle: the rule is not applied", "US12", ["roman", "late", "medieval", "today"], None, "open", None),
    ("the arc drawn the other way: the rule is not applied", "US12b", ["late", "medieval", "today"], None, "open", None),
    ("the newer has neither epoch nor date", "US12", ["roman", "late", "medieval", "today"], None, "open", None),
    ("two units from one: the first closes it", "US12", ["roman"], 300, "successor", "US12c"),
    ("two phases of one epoch: the older in the first, the mother epoch holds both", "US12",
     ["phase1", "roman"], 100, "successor", "US12b"),
])
def test_the_life_of_the_older(name, unit, epochs, end, kind, by):
    g = _graph(name)
    before = (len(g.nodes), len(g.edges))
    life = unit_life(g, unit)
    assert (life["epochs"], life["end_value"], life["end_kind"]) == (epochs, end, kind)
    assert closed_by(g, unit) == by
    assert (len(g.nodes), len(g.edges)) == before            # computed, nothing written


def test_the_readers_say_the_same():
    for name, c in CASES.items():
        for u, life in c["life"].items():
            present = sorted(e for e, p in c["presence"].items() if u in p["born"] + p["survive"])
            assert present == sorted(life["epochs"]), (name, u)
            if life["successor"] and c["end"][u]["level"] == "life":
                assert c["end"][u]["value"] == life["end_value"] == c["chronology"].get(u, {}).get("end"), (name, u)
                assert life["end_origin"] == life["successor"]


def test_the_older_ends_when_the_newer_begins_in_the_chronology():
    ch = _graph("US12b changed_from US12: the older ends when the newer begins").chronology()
    assert ch["US12"]["end"] == ch["US12b"]["start"] == 300
    assert ch["US12"]["end_life"]["status"] == "moved"
    assert "fino a US12b che la sposta (300)" in ch["US12"]["end_life"]["why"]


def test_what_is_set_aside_is_said():
    said = {}
    for name in CASES:
        sink = []
        _graph(name).chronology(warnings=sink)
        said[name] = [w for w in sink if w.startswith("[chronology changed_from]")]
    assert any("closes it" in w for w in said["a BR after the beginning of the newer contradicts"])
    assert any("neither a date" in w for w in said["the newer has neither epoch nor date"])
    assert any("Keeping the declared value" in w for w in
               said["an end written on the older, after the newer begins: kept, said"])
    assert said["a BR before the newer: taken away, then put back"] == []
    assert said["US12b changed_from US12: the older ends when the newer begins"] == []


@pytest.mark.parametrize("name, unit", [
    ("an epoch between the two: the older is there too", "US12"),
    ("a virtual unit is extended up to the newer", "USV12"),
    ("a chain of three: each closes the one before", "US12b")])
def test_the_graphml_carries_the_dotted_line_and_no_continuity(tmp_path, name, unit):
    from s3dgraphy.exporter.graphml.graphml_exporter import GraphMLExporter
    from s3dgraphy.importer.import_graphml import GraphMLImporter
    g = _graph(name)
    # an epoch without dates has no lane of its own to come back to
    g.remove_node("undated")
    want = unit_life(g, unit)
    path = tmp_path / "chain.graphml"
    GraphMLExporter(g).export(str(path))
    back = GraphMLImporter(str(path)).parse()
    node = next(n for n in back.nodes if n.name == unit)
    from s3dgraphy.unit_life import continuities_of
    assert continuities_of(back, node.node_id) == []
    life = unit_life(back, node.node_id)
    names = [back.find_node_by_id(e).name for e in life["epochs"]]
    assert (names, life["end_value"], life["contradicting"]) == (want["epochs"], want["end_value"], [])


def test_an_xlsx_observation_of_a_unit_closed_by_another(tmp_path):
    """The document that still shows a unit in a year is a lower bound of its
    end: also when what ends it is the unit that takes its place."""
    from openpyxl import Workbook
    from s3dgraphy import observation as OBS
    from s3dgraphy.importer.unified_xlsx_importer import UnifiedXLSXImporter

    def claim(a, b, prop, value=""):
        return [a, b, prop, value, "", "", "q", "R06", "A.01", "author"]
    sheets = {
        "Units": [["ID", "TYPE", "NAME"], ["W", "US", "block"], ["Wb", "US", "block, moved"]],
        "Epochs": [["ID", "NAME", "START", "END", "COLOR"], ["E1", "Trajanic", 98, 117, ""],
                   ["E2", "Modern", 1990, 2026, ""]],
        "Claims": [["TARGET_ID", "TARGET2_ID", "PROPERTY_TYPE", "VALUE", "UNITS", "COMBINER_REASONING",
                    "EXTRACTOR_1", "SOURCE_1", "AUTHOR_1", "AUTHOR_KIND_1"],
                   claim("W", "", "has_first_epoch", "E1"), claim("Wb", "", "has_first_epoch", "E2"),
                   claim("Wb", "W", "changed_from")],
        "Authors": [["ID", "KIND", "DISPLAY_NAME", "ORCID", "AFFILIATION"], ["A.01", "author", "Jane Roe", "", ""]],
        "Documents": [["ID", "FILENAME", "TITLE", "YEAR", "AUTHOR_IDS", "ROLE"],
                      ["R06", "r06.pdf", "Report 2006", "2006", "A.01", "analytical"]]}
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(name)
        for r in rows:
            ws.append(r)
    wb.save(tmp_path / "em_data.xlsx")
    g = UnifiedXLSXImporter(str(tmp_path / "em_data.xlsx"), graph_id="col6").parse()
    ids = {n.name: n.node_id for n in g.nodes}
    assert [o["year"] for o in OBS.observations(g, ids["W"])] == [2006.0]
    assert OBS.observations(g, ids["Wb"]) == []              # still there: nothing to say
    warnings = []
    assert g.chronology(warnings=warnings)[ids["W"]]["end"] == 1990
    assert any("[chronology window]" in w and "2006" in w for w in warnings)


def test_the_datamodel_says_it_with_the_words_of_ed():
    from s3dgraphy.nodes.base_node import load_json_mapping
    edge = load_json_mapping("s3Dgraphy_connections_datamodel.json")["edge_types"]["changed_from"]
    assert "THE NEWER UNIT BEHAVES AS THE CONTINUITY NODE OF THE OLDER" in edge["description"]
    node = load_json_mapping("s3Dgraphy_node_datamodel.json")
    br = node["stratigraphic_nodes"]["StratigraphicNode"]["subtypes"]["BR"]
    assert "the newer unit behaves as the continuity node of the older" in br["description"]


# ── 2 · the Narrative ───────────────────────────────────────────────────────

def test_citing_the_epoch_covers_the_epoch_and_does_not_explain_its_model():
    cases = {c["name"]: c for c in json.loads(
        (FIX / "unexplained-reconstructions-parity.json").read_text(encoding="utf-8"))["cases"]}
    c = cases["only the epoch is cited: not explained"]
    assert [r["id"] for r in c["expect"]] == ["RM"]
    g, _ = api.load_emjson({"version": "1.0", "active_graph_id": "g1", "graphs": {"g1": c["graph"]}})
    (row,) = [r for r in api.narrative_report(g)["coverage_by_epoch"] if r["id"] == "roman"]
    assert row["narratives"] == 1 and row["direct_citations"] == 1
    explained = {n for n, k in cases.items() if not k["expect"]}
    assert explained == {
        "the epoch and a unit visible in the model", "a unit visible in the model", "the model itself",
        "the document that publishes the model", "the document that holds the model's file",
        "an older file: the unit bound to the RM"}


# ── 3 · the header row of «import with a mapping» ───────────────────────────

def _source_list(path, header, title=None, first_sheet=None):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    if first_sheet:
        ws.title = first_sheet
        ws.append(["Source List"])
        ws = wb.create_sheet()
    ws.title = "sources"
    if title:
        ws.append([title])
    ws.append(header)
    ws.append(["D.01", "Survey", None, "Geometry", None, "3D", None])
    wb.save(path)
    return str(path)


IT = ["Nome", "Descrizione", "Url", "Proprietà che può validare", "id. originario", "Tipo", "Anteprima"]
EN = ["Name", "Description", "Url", "Property that can be validated", "original id.", "Type", "Preview"]


@pytest.mark.parametrize("mapping, header, title, row", [
    ("em_sourcelist_it", IT, "San Pietro", 2),       # the mapping declares row 2
    ("em_sourcelist_en", EN, "San Pietro", 2),       # recognised by the names
    ("em_sourcelist_en", EN, None, 1)])
def test_the_plan_counts_on_the_row_the_import_reads(tmp_path, mapping, header, title, row):
    path = _source_list(tmp_path / "s.xlsx", header, title, first_sheet="README")
    m = mapping_registry.load_mapping(mapping, "source_list")
    plan = api.mapping_import_plan(m, path)
    assert (plan["table"], plan["header_row"]) == ("sources", row)
    assert (len(plan["coverage"]["covered"]), plan["coverage"]["total"]) == (5, 7)
    (ranked,) = api.mapping_rank(path, [("x", m)])
    assert (ranked["covered"], ranked["header_row"]) == (5, row)
    fields = api.mapping_source_fields(path, table="sources", header_row=row)["fields"]
    assert [f["name"] for f in fields] == header
    assert api.recognise_mapping(path)[0]["header_row"] == row


@pytest.mark.skipif(not REAL.is_file(), reason="the Segni dataset is not on this machine")
def test_the_real_source_list_of_san_pietro(tmp_path):
    copy = shutil.copy(REAL, tmp_path / "s.xlsx")
    plan = api.mapping_import_plan(mapping_registry.load_mapping("em_sourcelist_it", "source_list"), str(copy))
    assert plan["header_row"] == 2 and len(plan["coverage"]["covered"]) == 5
    assert plan["coverage"]["total"] == 7
