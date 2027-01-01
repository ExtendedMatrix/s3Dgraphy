"""MICRO-SMK2 (E.D., 1 Jan 2027, 15:31) · the StratiMiner importer reads who
launched the model from an optional column, ``Authors.LAUNCHED_BY`` on the row of
the model (an ``A.xx`` id or an ORCID iD), and passes it as ``used_by``: it goes
into ``ai_assisted.launched_by`` and is an author beside the model until a person
verifies (MICRO-SF253f/g). Without the column, everything as in MICRO-SMK1."""
from openpyxl import Workbook

from s3dgraphy import api, data_to_nodes as D
from s3dgraphy.ai_validation import ai_marker, launcher_of

BRUNO = "0000-0002-1694-233X"
CARLA = "0000-0001-5000-0007"

_HEADERS = {
    "Units": ("ID", "TYPE", "NAME"),
    "Epochs": ("ID", "NAME", "START", "END", "COLOR"),
    "Claims": ("TARGET_ID", "PROPERTY_TYPE", "VALUE", "TARGET2_ID", "UNITS",
               "EXTRACTOR_1", "SOURCE_1", "AUTHOR_1"),
    "Authors": ("ID", "KIND", "DISPLAY_NAME", "ORCID", "AFFILIATION"),
    "Documents": ("ID", "FILENAME", "TITLE", "YEAR", "AUTHOR_IDS"),
}

_CLAIMS = [
    ("U1", "length", "14.5", "", "m", "The wall is 14.5 m long (p. 3)", "D.01", "AI.01"),
    ("U1", "material_type", "tuff", "", "", "", "", "AI.01"),
    ("U1", "width", "0.6", "", "m", "Measured on site", "D.01", "A.01"),
]


def _workbook(path, authors, launched_column=True):
    wb = Workbook()
    wb.remove(wb.active)
    rows = {
        "Units": [("U1", "US", "Wall West")],
        "Epochs": [],
        "Claims": _CLAIMS,
        "Authors": authors,
        "Documents": [("D.01", "report.pdf", "Excavation Report", "2024", "A.01")],
    }
    for name, header in _HEADERS.items():
        ws = wb.create_sheet(name)
        ws.append(header + (("LAUNCHED_BY",) if name == "Authors" and launched_column else ()))
        for row in rows[name]:
            ws.append(row)
    wb.save(str(path))
    return str(path)


def _people(launched):
    return [
        ("A.01", "author", "Jane Roe", "", "ISPC-CNR", ""),
        ("A.02", "author", "Anna Rossi", CARLA, "ISPC-CNR", ""),
        ("AI.01", "extractor", "StratiMiner (Claude)", "", "", launched),
    ]


def _import(tmp_path, launched, launched_column=True, authors=None):
    path = _workbook(tmp_path / "em_data.xlsx", authors or _people(launched), launched_column)
    g, warnings, _ = api.em_data_to_graph(path, graph_id="smk2")
    return g, warnings


def _model_nodes(g):
    ai = next(n for n in g.get_nodes_by_type("author_ai") if n.name == "AI.01").node_id
    ext = next(e.edge_source for e in g.edges
               if e.edge_type == "has_author" and e.edge_target == ai
               and g.find_node_by_id(e.edge_source).node_type == "extractor")
    prop = next(n.node_id for n in g.nodes if n.node_type == "property" and n.name == "material_type")
    return ai, ext, prop


def _author(g, name):
    return next(n for n in g.get_nodes_by_type("author") if n.name == name).node_id


def test_without_the_column_nothing_changes(tmp_path):
    g, warnings = _import(tmp_path, None, launched_column=False)
    ai, ext, prop = _model_nodes(g)
    for nid in (ext, prop):
        assert ai_marker(g.find_node_by_id(nid)) == {"by": ai}
        assert D.authors_of(g, nid)["authors"] == [ai]
    assert not [w for w in warnings if "LAUNCHED_BY" in w]


def test_an_empty_cell_is_like_no_column(tmp_path):
    g, warnings = _import(tmp_path, "")
    ai, ext, prop = _model_nodes(g)
    for nid in (ext, prop):
        assert ai_marker(g.find_node_by_id(nid)) == {"by": ai}
    assert not [w for w in warnings if "LAUNCHED_BY" in w]


def test_launched_by_an_id_of_the_authors_sheet(tmp_path):
    g, warnings = _import(tmp_path, "A.01")
    ai, ext, prop = _model_nodes(g)
    jane = _author(g, "A.01")
    for nid in (ext, prop):
        node = g.find_node_by_id(nid)
        assert ai_marker(node) == {"by": ai, "launched_by": jane}
        assert launcher_of(g, node).node_id == jane
        said = D.authors_of(g, nid)
        assert set(said["authors"]) == {ai, jane} and said["unverified"]
    # what the person wrote has no mark; the launcher's row is not a model row
    assert not [w for w in warnings if "LAUNCHED_BY" in w]


def test_launched_by_an_orcid_of_the_sheet_finds_that_person(tmp_path):
    g, _ = _import(tmp_path, f"https://orcid.org/{CARLA}")
    ai, ext, prop = _model_nodes(g)
    anna = _author(g, "A.02")
    assert ai_marker(g.find_node_by_id(ext))["launched_by"] == anna
    assert set(D.authors_of(g, ext)["authors"]) == {ai, anna}


def test_launched_by_an_orcid_the_sheet_has_not(tmp_path):
    g, _ = _import(tmp_path, BRUNO)
    ai, ext, prop = _model_nodes(g)
    launcher = launcher_of(g, g.find_node_by_id(ext))
    assert launcher is not None and D._data(launcher).get("orcid") == BRUNO
    assert set(D.authors_of(g, prop)["authors"]) == {ai, launcher.node_id}


def test_a_model_or_nobody_is_ignored_with_a_warning(tmp_path):
    authors = _people("AI.02") + [("AI.02", "extractor", "Other model", "", "", "")]
    g, warnings = _import(tmp_path, None, authors=authors)
    ai, ext, _ = _model_nodes(g)
    assert ai_marker(g.find_node_by_id(ext)) == {"by": ai}
    assert len([w for w in warnings if "LAUNCHED_BY 'AI.02' is a model" in w]) == 1

    g, warnings = _import(tmp_path, "Somebody")
    ai, ext, _ = _model_nodes(g)
    assert ai_marker(g.find_node_by_id(ext)) == {"by": ai}
    assert len([w for w in warnings if "LAUNCHED_BY 'Somebody'" in w]) == 1


def test_on_the_row_of_a_person_it_is_ignored(tmp_path):
    authors = [("A.01", "author", "Jane Roe", "", "", "A.02")] + _people("")[1:]
    g, warnings = _import(tmp_path, None, authors=authors)
    ai, ext, _ = _model_nodes(g)
    assert ai_marker(g.find_node_by_id(ext)) == {"by": ai}
    assert [w for w in warnings if "Author 'A.01': LAUNCHED_BY" in w]


def test_who_launched_and_who_verified_are_the_authors_after(tmp_path):
    g, _ = _import(tmp_path, "A.01")
    ai, ext, prop = _model_nodes(g)
    jane = _author(g, "A.01")
    bruno = D.ensure_author(g, BRUNO, "Bruno").node_id
    api.verify(g, ext, bruno, at="2027-01-01T16:00:00Z")
    said = D.authors_of(g, ext)
    assert set(said["authors"]) == {jane, bruno} and said["supported_by"] == [ai]


def test_the_writer_carries_the_column_only_when_a_row_says_it(tmp_path):
    from openpyxl import load_workbook
    assert "LAUNCHED_BY" not in api.em_data_columns()["Authors"]
    assert api.em_data_columns(optional=True)["Authors"][-1] == "LAUNCHED_BY"
    base = {
        "Units": [{"ID": "U1", "TYPE": "US", "NAME": "Wall West"}],
        "Claims": [{"TARGET_ID": "U1", "PROPERTY_TYPE": "material_type",
                    "VALUE": "tuff", "AUTHOR_1": "AI.01"}],
        "Authors": [{"ID": "A.01", "KIND": "author", "DISPLAY_NAME": "Jane Roe"},
                    {"ID": "AI.01", "KIND": "extractor", "LAUNCHED_BY": "A.01"}],
    }
    out = tmp_path / "with.xlsx"
    report = api.write_em_data(base, str(out))
    assert not report["warnings"]
    header = [c.value for c in load_workbook(out)["Authors"][1]]
    assert header == list(api.em_data_columns(optional=True)["Authors"])
    g, _, _ = api.em_data_to_graph(str(out))
    prop = next(n for n in g.nodes if n.node_type == "property")
    assert ai_marker(prop)["launched_by"] == _author(g, "A.01")

    base["Authors"][1]["LAUNCHED_BY"] = ""
    out = tmp_path / "without.xlsx"
    report = api.write_em_data(base, str(out))
    assert not report["warnings"]
    header = [c.value for c in load_workbook(out)["Authors"][1]]
    assert header == list(api.em_data_columns()["Authors"])
