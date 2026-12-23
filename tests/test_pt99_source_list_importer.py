"""MICRO-PT99 — the list of the sources (source_list.xlsx) as a way in.

E.D., 22 Dec 2026: the list is an ENTRY format; the truth is in the graph. The
importer recognises the mapping among the registered source_list ones (English
template, Italian template, old ID/TITLE), skips the README, finds the header,
reads «Analytical» / «Comparative» each with its role; a re-import says new /
same / different before writing, fills the gaps, keeps the graph on a conflict
unless the person takes the sheet; rows without an id, ids written twice and
the template's example row are listed and skipped.
"""

import os
import shutil
import time

import pytest

from s3dgraphy import api
from s3dgraphy.graph import Graph
from s3dgraphy.importer import source_list as SL

openpyxl = pytest.importorskip("openpyxl")

HEADER_EN = ["Name", "Description", "Url", "Property that can validate", "original id.",
             "Type", "Preview", "Notes"]
GITHUB = os.path.expanduser("~/Documents/GitHub")
TEMPLATE = os.path.join(GITHUB, "EXAMPLES_EM_AI_WORKFLOW", "source_list_template.xlsx")
SEGNI = os.path.join(GITHUB, "ExtendedMatrix", "03_Sources_list", "sources_list v.1.3.2.xlsx")
AMBA = os.path.join(GITHUB, "EXAMPLES_EM_AI_WORKFLOW", "AmbaAradam", "AmbaAradam_sourcelist.xlsx")


def _book(path, sheets, readme=True):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    if readme:
        ws = wb.create_sheet("README")
        for line in ("Source List — EM 1.5 template", None, "Name, Description, Url…"):
            ws.append([line])
    for title, rows in sheets:
        ws = wb.create_sheet(title)
        for r in rows:
            ws.append(r)
    wb.save(path)
    return str(path)


def _en(tmp_path, rows, name="source_list.xlsx", header=HEADER_EN):
    return _book(tmp_path / name, [("sources", [header] + rows)])


def _docs(g):
    return {n.name: n for n in g.nodes if n.node_type == "document"}


def test_the_english_template_is_registered_and_recognised():
    names = {(m["name"], m["type"]) for m in api.registered_mappings()}
    assert ("em_sourcelist_en", "source_list") in names
    got = {m["name"]: m for m in SL.mappings()}
    en = got["em_sourcelist_en"]
    # MICRO-PT102 (E.D., 23 Dec 2026): original id. → inventory_number, Type → the
    # document's closed fields, Notes after the description; two columns stay out
    assert {f for _c, f in en["columns"].values()} == {
        "name", "description", "url", "inventory_number", "type:Type"}
    assert set(en["parts"].values()) == {"Notes"}
    assert {c for c, _e in en["excluded"].values()} == {"Property that can validate", "Preview"}


def test_the_empty_template_skips_readme_and_example_row(tmp_path):
    path = _en(tmp_path, [["D.01", "Photogrammetric model (example row — replace or delete)",
                           "Demetrescu E., 2015", "geometry", None, "3D", None,
                           "Example row — delete before populating with real sources."]])
    p = api.source_list_plan(path, graph=Graph(graph_id="g"))
    assert p["mapping"] == "em_sourcelist_en"
    assert [s["sheet"] for s in p["skipped_sheets"]] == ["README"]
    assert p["counts"]["new"] == 0
    assert [(s["name"], s["reason"]) for s in p["skipped"]] == [("D.01", "example")]


@pytest.mark.skipif(not os.path.isfile(TEMPLATE), reason="the EM template is not on this machine")
def test_the_real_template_imports_nothing(tmp_path):
    copy = tmp_path / "source_list.xlsx"
    shutil.copy(TEMPLATE, copy)
    g = Graph(graph_id="g")
    r = api.source_list_apply(g, str(copy))
    assert r["created"] == [] and [s["reason"] for s in r["skipped"]] == ["example"]
    assert not _docs(g)


def test_a_template_with_rows_makes_documents(tmp_path):
    path = _en(tmp_path, [
        ["D.01", "Photogrammetric model", None, "Geometry, material", None, "3D", None, None],
        ["D.02", "Dodwell's engraving", "Cifarelli 2004, p. 26", "Shape", "ASR b.12", "engraving",
         None, "seen in 2019"],
        [None, None, None, None, None, None, None, None]])
    g = Graph(graph_id="g")
    r = api.source_list_apply(g, path)
    docs = _docs(g)
    assert set(docs) == {"D.01", "D.02"}
    assert docs["D.02"].description == "Dodwell's engraving\n\nNotes: seen in 2019"  # PT102
    assert docs["D.02"].url == "Cifarelli 2004, p. 26"
    # nothing new in data: no role on a sheet named «sources»; the Type only as
    # the document's declared closed fields (MICRO-PT102)
    assert "role" not in docs["D.01"].data
    assert docs["D.01"].data["content_nature"] == "3d_object"
    assert docs["D.01"].data["document_subtype"] == "3d_model"
    assert set(docs["D.02"].data) <= {"lang", "content_nature"}
    assert SL.graph_value(docs["D.02"], "inventory_number", g) == "ASR b.12"
    excluded = {e["column"]: e["count"] for e in r["excluded"]}
    assert excluded == {"Property that can validate": 2}
    assert r["blank_rows"] == 1


def test_names_are_compared_without_case_and_spaces(tmp_path):
    header = [" NAME ", "description", "URL", "Property  that can validate", "Original ID", "type"]
    path = _en(tmp_path, [["D.01", "A", "http://x", None, None, None]], header=header)
    g = Graph(graph_id="g")
    api.source_list_apply(g, path)
    assert _docs(g)["D.01"].url == "http://x"


def test_the_italian_template_is_read(tmp_path):
    path = _book(tmp_path / "it.xlsx", [("sources", [
        ["San Pietro"],
        ["Nome", "Descrizione", "Url", "Proprietà che può validare", "id. originario", "Tipo",
         "Anteprima"],
        ["D.01", "Rilievo fotogrammetrico", None, "Geometria", None, "3D", None],
        ["D.02", "Incisione di Dodwell", "Cifarelli 2004, p. 26", "Forma", None, "incisione", None]])],
        readme=False)
    g = Graph(graph_id="g")
    r = api.source_list_apply(g, path)
    assert r["mapping"] == "em_sourcelist_it" and r["sheets"][0]["header_row"] == 2
    docs = _docs(g)
    assert docs["D.01"].description == "Rilievo fotogrammetrico"
    assert docs["D.02"].data.get("lang") == "it"
    # no PropertyNode named by a column any more
    assert not [n for n in g.nodes if n.node_type == "property"]


def test_the_old_id_title_list_is_read(tmp_path):
    path = _book(tmp_path / "old.xlsx", [("Sources", [["ID", "TITLE"], ["D.01", "A plan"],
                                                      ["D.02", "A photo"]])], readme=False)
    g = Graph(graph_id="g")
    r = api.source_list_apply(g, path)
    assert r["mapping"] == "source_list_mapping"
    assert _docs(g)["D.02"].description == "A photo"


def test_two_sheets_say_where_each_document_comes_from(tmp_path):
    path = _book(tmp_path / "two.xlsx", [
        ("Analytical Sources", [HEADER_EN, ["D.01", "Model", None, None, None, "3D", None, None]]),
        ("Comparative Sources", [HEADER_EN, ["D.1000", "Greco scritto", "doi:10.1111/x", None, None,
                                             None, None, None]])])
    g = Graph(graph_id="g")
    r = api.source_list_apply(g, path)
    assert [(s["sheet"], s["role"]) for s in r["sheets"]] == [
        ("Analytical Sources", "analytical"), ("Comparative Sources", "comparative")]
    assert {x["name"]: x["sheet"] for x in r["new"]} == {
        "D.01": "Analytical Sources", "D.1000": "Comparative Sources"}
    docs = _docs(g)
    assert docs["D.01"].data["role"] == "analytical"
    assert docs["D.1000"].data["role"] == "comparative"


def test_no_id_and_duplicates_are_listed_and_skipped(tmp_path):
    path = _en(tmp_path, [
        ["D.01", "first", None, None, None, None, None, None],
        [None, "a row without its id", None, None, None, None, None, None],
        ["D.02", "one", None, None, None, None, None, None],
        ["D.02", "two", None, None, None, None, None, None]])
    g = Graph(graph_id="g")
    r = api.source_list_apply(g, path)
    assert set(_docs(g)) == {"D.01"}
    reasons = sorted((s["row"], s["reason"]) for s in r["skipped"])
    assert reasons == [(3, "no_id"), (4, "duplicate"), (5, "duplicate")]


def test_reimport_identical_changes_nothing(tmp_path):
    path = _en(tmp_path, [["D.01", "Model", "http://x", None, None, "3D", None, None]])
    g = Graph(graph_id="g")
    api.source_list_apply(g, path)
    before = (len(g.nodes), len(g.edges))
    r = api.source_list_apply(g, path)
    assert r["counts"]["new"] == 0 and r["counts"]["different"] == 0
    assert [x["name"] for x in r["same"]] == ["D.01"]
    assert r["created"] == r["filled"] == r["taken"] == []
    assert (len(g.nodes), len(g.edges)) == before


def test_a_modified_row_fills_the_gap_and_keeps_the_graph(tmp_path):
    first = _en(tmp_path, [["D.01", "Model", None, None, None, None, None, None]], name="a.xlsx")
    g = Graph(graph_id="g")
    api.source_list_apply(g, first)
    second = _en(tmp_path, [["D.01", "Model, revised", "http://x", None, None, None, None, None]],
                 name="b.xlsx")
    p = api.source_list_plan(second, graph=g)
    (d,) = p["different"]
    assert {(x["field"], x["kind"], x["graph"], x["sheet"]) for x in d["diffs"]} == {
        ("url", "fill", "", "http://x"), ("description", "conflict", "Model", "Model, revised")}
    r = api.source_list_apply(g, second)
    doc = _docs(g)["D.01"]
    assert doc.url == "http://x" and doc.description == "Model"
    assert r["kept"] == [{"name": "D.01", "field": "description"}]


def test_the_person_may_take_the_sheet_on_one_entry(tmp_path):
    g = Graph(graph_id="g")
    api.source_list_apply(g, _en(tmp_path, [["D.01", "Model", "a", None, None, None, None, None]],
                                 name="a.xlsx"))
    path = _en(tmp_path, [["D.01", "Model, revised", "b", None, None, None, None, None]], name="b.xlsx")
    r = api.source_list_apply(g, path, take_sheet=["D.01:description"])
    doc = _docs(g)["D.01"]
    assert doc.description == "Model, revised" and doc.url == "a"
    assert r["taken"] == [{"name": "D.01", "field": "description", "was": "Model"}]
    api.source_list_apply(g, path, take_sheet=["D.01"])
    assert _docs(g)["D.01"].url == "b"


def test_two_documents_of_one_name_in_the_graph_are_not_chosen(tmp_path):
    from s3dgraphy.nodes.document_node import DocumentNode
    g = Graph(graph_id="g")
    g.add_node(DocumentNode("a", "D.01"))
    g.add_node(DocumentNode("b", "D.01"))
    r = api.source_list_apply(g, _en(tmp_path, [["D.01", "x", None, None, None, None, None, None]]))
    assert [s["reason"] for s in r["skipped"]] == ["ambiguous"]
    assert len(_docs(g)) == 1 and r["created"] == []


def test_the_dosco_beside_the_list_is_said(tmp_path):
    path = _en(tmp_path, [["D.01", "a", None, None, None, None, None, None],
                          ["D.02", "b", None, None, None, None, None, None]])
    (tmp_path / "DosCo").mkdir()
    (tmp_path / "DosCo" / "D.02_excavation_report_1979.pdf").write_bytes(b"%PDF")
    (tmp_path / "DosCo" / "D.02.01_detail.jpg").write_bytes(b"x")   # an extractor's, not D.02's
    p = api.source_list_plan(path, graph=Graph(graph_id="g"))
    assert p["dosco"]["with_file"] == [{"name": "D.02", "files": ["D.02_excavation_report_1979.pdf"]}]
    assert p["dosco"]["without_file"] == ["D.01"]


def test_a_workbook_without_a_source_list_is_refused(tmp_path):
    path = _book(tmp_path / "x.xlsx", [("data", [["a", "b"], [1, 2]])], readme=False)
    with pytest.raises(ValueError, match="header of a source list"):
        api.source_list_plan(path)


def test_the_documents_survive_the_emjson_round_trip(tmp_path):
    g = Graph(graph_id="g")
    api.source_list_apply(g, _book(tmp_path / "two.xlsx", [
        ("Comparative Sources", [HEADER_EN, ["D.1000", "x", "doi:1", None, None, None, None, None]])]))
    g2, _w = api.load_emjson(api.graph_to_emjson(g))
    assert api.source_list_plan(str(tmp_path / "two.xlsx"), graph=g2)["counts"]["same"] == 1


@pytest.mark.skipif(not os.path.isfile(SEGNI), reason="the Segni list is not on this machine")
def test_the_segni_list(tmp_path):
    copy = tmp_path / "sources_list.xlsx"
    shutil.copy(SEGNI, copy)
    g = Graph(graph_id="g")
    t = time.time()
    r = api.source_list_apply(g, str(copy))
    assert time.time() - t < 10
    assert len(r["created"]) == 6 and r["blank_rows"] == 965
    assert api.source_list_plan(str(copy), graph=g)["counts"]["same"] == 6


@pytest.mark.skipif(not os.path.isfile(AMBA), reason="the Amba Aradam list is not on this machine")
def test_amba_aradam_two_sheets(tmp_path):
    copy = tmp_path / "amba.xlsx"
    shutil.copy(AMBA, copy)
    r = api.source_list_apply(Graph(graph_id="g"), str(copy))
    assert {s["sheet"]: s["documents"] for s in r["sheets"]} == {
        "Analytical Sources": 58, "Comparative Sources": 1}


def test_the_import_is_one_act_naming_the_file(tmp_path):
    path = _en(tmp_path, [["D.01", "Model", None, None, None, None, None, None]],
               name="biblioteca.xlsx")
    g = Graph(graph_id="g")
    r = api.source_list_apply(g, path)
    acts = [n for n in g.nodes if n.node_type == "dtc_process"]
    assert [a.node_id for a in acts] == [r["dtc_id"]]
    assert "biblioteca.xlsx" in acts[0].name
    assert acts[0].data["parameters"]["touched"] == [r["created"][0]["node_id"]]
    again = api.source_list_apply(g, path)
    assert again["dtc_id"] is None
    assert len([n for n in g.nodes if n.node_type == "dtc_process"]) == 1
