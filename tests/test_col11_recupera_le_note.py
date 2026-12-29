"""MICRO-COL11 (E.D., 28 Dec 2026, 15:19) · the notes lost at import come back
into a study already open, and nothing else of the study moves."""
import contextlib
import copy
import io
import json
import pathlib

import pytest

from s3dgraphy import api
from s3dgraphy.container import content_digest
from s3dgraphy.notes import is_note
from test_col8_le_note import HEAD, _line, _shape, _yed_note

CFG = pathlib.Path(api.__file__).parent / "JSON_config"
UNIT = ("#FFFFFF", "#9B3333")
END = "</graph></graphml>"
BODY = [
    _shape("n0", "US1", *UNIT), _shape("n1", "US2", *UNIT, y=200), _shape("n2", "US3", *UNIT, y=400),
    _shape("n3", "about one", "#FFCC00", x=150, y=10, w=200, h=70),
    _yed_note("n4", "about two", 150, 210, 120, 60),
    _shape("n5", "alone", "#FFCC00", x=130, y=390, w=80, h=40),
    _shape("n6", "about a hexagon", "#FFCC00", x=600, y=0),
    _shape("n7", "VS1", "#FFCC00", shape="hexagon", x=500),
    _line("e0", "n0", "n1", "line"), _line("e1", "n1", "n2", "line"),
    _line("e2", "n3", "n0"), _line("e3", "n1", "n4", "line"), _line("e4", "n4", "n2"),
    _line("e5", "n6", "n7")]
SHEET = HEAD + "".join(BODY) + END


@contextlib.contextmanager
def quiet():
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        yield


def make_study(sheet=SHEET):
    """The em.json as the importer made it before MICRO-COL8: without notes."""
    with quiet():
        g, _ = api.graphml_to_graph(sheet)
    for n in [n for n in g.nodes if is_note(n)]:
        g.remove_node(n.node_id)
    g.warnings.clear()
    doc = json.loads(json.dumps(api.container_to_emjson(api.container_of(g))))
    doc.pop("imported_notes", None)                       # nor the list of MICRO-COL12
    doc["version"] = {"number": 3, "id": content_digest(doc), "modified_at": "2026-10-01T00:00:00Z"}
    return doc


@pytest.fixture
def doc():
    return make_study()


def section(doc):
    return doc["graphs"][doc["active_graph_id"]]


def unit(doc, name):
    return next(n for n in section(doc)["nodes"] if n.get("name") == name)


def notes_of(doc):
    return {n["description"]: n for n in section(doc)["nodes"] if n["node_type"] == "comment"}


def rows(report):
    return {r["text"]: r for r in report["notes"]}


def about(doc, text):
    nid, names = notes_of(doc)[text]["id"], {n["id"]: n.get("name") for n in section(doc)["nodes"]}
    return sorted(names[e["target"]] for e in section(doc)["edges"]
                  if e["source"] == nid and e["edge_type"] == "is_about")


# ── only the notes, and only the links the lines say ─────────────────────────

def test_only_the_notes_are_added(doc):
    before = copy.deepcopy(doc)
    out, report = api.recover_notes(doc, SHEET, at="2026-12-28T16:00:00Z")
    assert doc == before
    assert report["counts"] == {"add": 4} and set(notes_of(out)) == {"about one", "about two", "alone", "about a hexagon"}
    ids = {n["id"] for n in notes_of(out).values()}
    rest = copy.deepcopy(out)
    s = section(rest)
    s["nodes"] = [n for n in s["nodes"] if n["id"] not in ids]
    s["edges"] = [e for e in s["edges"] if e["source"] not in ids]
    # a content that changes is a new version of the file
    assert rest.pop("version") == {"number": 4, "id": content_digest(out), "modified_at": "2026-12-28T16:00:00Z",
                                   "was_revision_of": before.pop("version")["id"]}
    # and the file remembers which it took (MICRO-COL12)
    assert rest.pop("imported_notes") == sorted(ids)
    assert rest == before


def test_the_note_has_only_the_fields_a_note_has(doc):
    out, _ = api.recover_notes(doc, SHEET)
    assert all(set(n) == {"id", "node_type", "description", "data"} and set(n["data"]) == {"state", "imported_from"}
               and n["data"]["state"] == "open"
               for n in notes_of(out).values())


def test_the_links_are_those_of_the_lines(doc):
    out, report = api.recover_notes(doc, SHEET)
    assert about(out, "about one") == ["US1"] and about(out, "about two") == ["US2", "US3"]
    assert about(out, "alone") == []                       # US3 is near, and that says nothing
    r = rows(report)
    assert r["alone"]["not_linked"] == []
    assert [(x["name"], x["why"]) for x in r["about a hexagon"]["not_linked"]] == [("VS1", "not_in_study")]
    with quiet():
        g, _ = api.load_emjson(out)
    assert {x["text"]: x["attached"] for x in api.notes(g)} == {
        "about one": True, "about two": True, "alone": False, "about a hexagon": False}


def test_a_node_with_another_id_is_found_by_its_name_when_it_is_alone(doc):
    text = json.dumps(doc).replace(unit(doc, "US1")["id"], "another-id")
    out, report = api.recover_notes(json.loads(text), SHEET)
    assert about(out, "about one") == ["US1"] and rows(report)["about one"]["about"][0]["found_by"] == "name"


@pytest.mark.parametrize("change, why", [
    (lambda s, u: s["nodes"].append(dict(u, id="twin")), "ambiguous_in_study"),
    (lambda s, u: u.update(node_type="USVs"), "other_type"),
    (lambda s, u: u.update(name="US100"), "not_in_study")])
def test_a_doubt_is_no_link(doc, change, why):
    u = unit(doc, "US1")
    u["id"] = "another-id"
    change(section(doc), u)
    section(doc)["edges"] = []
    out, report = api.recover_notes(doc, SHEET)
    assert about(out, "about one") == []
    assert [(x["name"], x["why"]) for x in rows(report)["about one"]["not_linked"]] == [("US1", why)]


def test_two_nodes_of_that_name_in_the_sheet_are_a_doubt_too():
    twice = SHEET.replace(END, _shape("n9", "US1", *UNIT, x=900) + END)
    doc = make_study()
    text = json.dumps(doc).replace(unit(doc, "US1")["id"], "another-id")
    _, report = api.recover_notes(json.loads(text), twice)
    assert rows(report)["about one"]["not_linked"][0]["why"] == "ambiguous_in_graphml"


def test_a_removed_node_is_not_linked(doc):
    unit(doc, "US1").setdefault("data", {})["removed"] = {"ts": "2026-11-01T00:00:00Z", "by": "x"}
    _, report = api.recover_notes(doc, SHEET)
    assert rows(report)["about one"]["not_linked"][0]["why"] == "removed_in_study"


def test_a_node_moved_to_another_graph_is_a_link_across_graphs(doc):
    u = unit(doc, "US1")
    s = section(doc)
    s["nodes"].remove(u)
    s["edges"] = [e for e in s["edges"] if u["id"] not in (e["source"], e["target"])]
    doc["graphs"]["g2"] = {"graph_id": "g2", "nodes": [u], "edges": []}
    out, report = api.recover_notes(doc, SHEET)
    assert report["graph_id"] == doc["active_graph_id"]
    link = section(out)["links"][0]
    assert link["edge_type"] == "is_about" and link["target"] == {"graph_id": "g2", "node_id": u["id"]}
    with quiet():
        c, _ = api.load_container(out)
    row = next(r for r in api.notes(c.graphs[doc["active_graph_id"]]) if r["text"] == "about one")
    assert row["attached"] and row["elsewhere"] == [link["target"]]


# ── again ────────────────────────────────────────────────────────────────────

def test_again_adds_nothing_and_the_study_wins(doc):
    out, _ = api.recover_notes(doc, SHEET)
    s, n = section(out), notes_of(out)
    n["about one"]["description"] = "rewritten"
    n["about two"]["data"]["state"] = "resolved"
    s["edges"] = [e for e in s["edges"] if e["source"] != n["about two"]["id"]]          # detached
    s["edges"].append({"id": "mine", "edge_type": "is_about", "source": n["alone"]["id"],
                       "target": unit(out, "US3")["id"]})
    again, report = api.recover_notes(out, SHEET)
    assert again == out and report["counts"] == {"present": 4}


def test_a_note_moved_in_yed_is_known_by_its_text(doc):
    out, _ = api.recover_notes(doc, SHEET)
    moved = SHEET.replace('width="80" x="130" y="390"', 'width="80" x="1300" y="999"')
    assert moved != SHEET
    again, report = api.recover_notes(out, moved)
    # its new id is one more note already taken (MICRO-COL12)
    assert len(again.pop("imported_notes")) == len(out.pop("imported_notes")) + 1
    assert again == out and rows(report)["alone"]["recognised_by"] == "text"


def test_two_notes_with_the_same_text_are_two():
    sheet = SHEET.replace(END, _shape("n9", "alone", "#FFCC00", x=900) + END)
    out, report = api.recover_notes(make_study(sheet), sheet)
    assert report["counts"] == {"add": 5}
    assert api.recover_notes(out, sheet)[1]["counts"] == {"present": 5}


def test_a_note_taken_away_does_not_come_back_by_itself(doc):
    out, _ = api.recover_notes(doc, SHEET)
    gone = notes_of(out)["alone"]
    section(out)["nodes"].remove(gone)
    again, report = api.recover_notes(out, SHEET)
    assert again == out and rows(report)["alone"]["status"] == "withheld"
    back, _ = api.recover_notes(out, SHEET, include=[gone["id"]])
    assert notes_of(back)["alone"] == gone
    with pytest.raises(ValueError):
        api.recover_notes(out, SHEET, include=["nobody"])


def test_a_note_removed_in_a_room_never_comes_back(doc):
    out, _ = api.recover_notes(doc, SHEET)
    notes_of(out)["alone"]["data"]["removed"] = {"ts": "2026-12-28T17:00:00Z", "by": "x"}
    again, report = api.recover_notes(out, SHEET, include="all")
    assert again == out and rows(report)["alone"]["status"] == "removed"


# ── the plan, the boxes, the right file ──────────────────────────────────────

def test_the_plan_is_what_is_done_and_writes_nothing(doc):
    before = copy.deepcopy(doc)
    plan = api.plan_notes_recovery(doc, SHEET)
    assert doc == before and plan == api.recover_notes(doc, SHEET)[1]


def test_the_boxes_are_those_of_note_boxes(doc):
    with quiet():
        g, _ = api.graphml_to_graph(SHEET)
    assert api.plan_notes_recovery(doc, SHEET)["boxes"] == api.note_boxes(g)
    # beside a node of the study: with its id there, or the next nearest
    text = json.dumps(doc).replace(unit(doc, "US3")["id"], "another-id")
    other = json.loads(text)
    r = rows(api.plan_notes_recovery(other, SHEET))["alone"]
    assert api.plan_notes_recovery(other, SHEET)["boxes"][r["id"]]["beside"]["node"] == "another-id"
    section(other)["nodes"].remove(unit(other, "US3"))
    assert api.plan_notes_recovery(other, SHEET)["boxes"][r["id"]]["beside"]["node"] == unit(doc, "US2")["id"]
    # and still there once the notes are in, for who asks later
    out, _ = api.recover_notes(doc, SHEET)
    assert api.plan_notes_recovery(out, SHEET)["boxes"] == api.note_boxes(g)


def test_the_file_of_another_study_is_refused(doc):
    other = HEAD + "".join(_shape(f"m{i}", f"US9{i}", *UNIT, x=i * 100) for i in range(5)) \
        + _shape("k", "a note", "#FFCC00") + END
    with pytest.raises(ValueError, match="right file"):
        api.recover_notes(doc, other)
    assert api.recover_notes(doc, other, graph_id=doc["active_graph_id"])[1]["counts"] == {"add": 1}
    with pytest.raises(ValueError):
        api.recover_notes(doc, SHEET, graph_id="nobody")


def test_state_date_author_of_our_own_graphml_come_too():
    from test_col8_le_note import noted, small
    with quiet():
        sheet = api.graph_to_graphml(noted())
        g, _ = api.graphml_to_graph(sheet)
    study = small()
    study.graph_id = g.graph_id
    doc = json.loads(json.dumps(api.container_to_emjson(api.container_of(study))))
    out, report = api.recover_notes(doc, sheet)
    r = rows(report)["check the join\nwith the drawing"]
    assert [a["name"] for a in r["authors"]] == ["Maria"] and {a["id"] for a in r["about"]} >= {"a", "act"}
    n = notes_of(out)["a free note"]
    assert n["data"].pop("imported_from")["yed_id"]                      # MICRO-COL12
    assert n["data"] == {"state": "resolved", "date": "2026-12-01"}
    # an author the study has not is said, not added
    section(doc)["nodes"] = [n for n in section(doc)["nodes"] if n["id"] != "p"]
    out, report = api.recover_notes(doc, sheet)
    assert [x["edge_type"] for x in rows(report)[r["text"]]["not_linked"]] == ["has_author"]
    assert not [n for n in section(out)["nodes"] if n["node_type"] == "author"]


# ── the command ──────────────────────────────────────────────────────────────

@pytest.fixture
def files(tmp_path, doc):
    s, g = tmp_path / "study.em.json", tmp_path / "sheet.graphml"
    s.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    g.write_text(SHEET, encoding="utf-8")
    return s, g, tmp_path / "new.em.json"


def test_the_command_says_then_writes_a_new_file(files, capsys):
    s, g, new = files
    before = s.read_bytes()
    assert api.main(["recover-notes", str(s), str(g)]) == 0
    said = capsys.readouterr().out
    assert "4 add" in said and "nothing written" in said and "«VS1»" in said and not new.exists()
    assert api.main(["recover-notes", str(s), str(g), "-o", str(new)]) == 0
    assert s.read_bytes() == before and len(notes_of(json.loads(new.read_text("utf-8")))) == 4
    # laid out as the original: only lines of the notes and of the version differ
    old = before.decode("utf-8").splitlines()
    assert sum(l not in set(new.read_text("utf-8").splitlines()) for l in old) <= 4
    capsys.readouterr()
    assert api.main(["recover-notes", str(new), str(g), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["counts"] == {"present": 4}


def test_the_command_overwrites_only_when_asked(files):
    s, g, new = files
    before = s.read_bytes()
    new.write_text("mine")
    with quiet():
        assert api.main(["recover-notes", str(s), str(g), "-o", str(new)]) == 1
        assert api.main(["recover-notes", str(s), str(g), "-o", str(s), "--force"]) == 1
        assert api.main(["recover-notes", str(s), str(g), "-o", str(g), "--force"]) == 1
    assert new.read_text() == "mine" and s.read_bytes() == before and g.read_text("utf-8") == SHEET
    with quiet():
        assert api.main(["recover-notes", str(s), str(g), "--in-place"]) == 0
    assert len(notes_of(json.loads(s.read_text("utf-8")))) == 4


# ── the icon ─────────────────────────────────────────────────────────────────

def test_the_icon_is_approved():
    vr = json.loads((CFG / "em_visual_rules.json").read_text("utf-8"))
    assert vr["node_styles"]["NOTE"]["2d_file_vect"] == "src/2D/note.svg"
    assert "BOZZA" not in (CFG / "src/2D/note.svg").read_text("utf-8")
    assert not (CFG / "src/2D/bozze/note.svg").exists()
