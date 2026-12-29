"""MICRO-COL12 (E.D., 28 Dec 2026, 17:04) · a survival written towards an epoch
without dates holds; a note knows the file it comes from; a note deleted by hand
does not come back, also when all were."""
import copy
import hashlib
import importlib.util
import json
import pathlib

import pytest

from s3dgraphy import api
from s3dgraphy.attribution import clean_redundant, plan_clean, redundancy_report
from s3dgraphy.container import content_digest
from s3dgraphy.epoch_scope import epoch_presence
from s3dgraphy.notes import is_note
from test_col8_le_note import _shape
from test_col11_recupera_le_note import (END, SHEET, make_study, notes_of, quiet, rows, section)

FIX = pathlib.Path(__file__).parent / "fixtures"
DIGEST = "sha256:" + hashlib.sha256(SHEET.encode("utf-8")).hexdigest()


# ── 1 · the epoch without dates ──────────────────────────────────────────────

def _maker():
    spec = importlib.util.spec_from_file_location("make_undated", FIX / "make_undated_epochs_parity.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CASES = {c["name"]: c for c in json.loads((FIX / "undated-epochs-parity.json").read_text("utf-8"))["cases"]}


def load(name):
    with quiet():
        return api.load_emjson({"header": {"format": "em.json", "version": "1.1"}, "active_graph_id": "g1",
                                "graphs": {"g1": copy.deepcopy(CASES[name]["graph"])}})[0]


def test_the_shared_cases_are_what_the_script_writes():
    with quiet():
        assert (FIX / "undated-epochs-parity.json").read_text("utf-8") == _maker().text()


@pytest.mark.parametrize("name", list(CASES))
def test_held_denied_and_never_cleaned(name):
    """What the case names say, asked to the expected answers themselves."""
    e = CASES[name]["expect"]
    undated = [n["id"] for n in CASES[name]["graph"]["nodes"]
               if n["node_type"] == "EpochNode" and "start_time" not in n["data"]]
    written = [d for d in e["declared"] if d in undated]
    assert not set(written) & set(e["redundant"])
    if "denied" in name:
        assert set(written) & set(e["contradicting"]) and not set(e["contradicting"]) & set(e["epochs"])
    else:
        assert not set(written) & set(e["contradicting"])
        if e["birth"]:
            assert set(written) <= set(e["epochs"])


def test_every_reader_says_the_same_and_no_edge_moves():
    g = load("still existing: the epoch written is lived, neither redundant nor contradicting")
    edges = sorted(e.edge_id for e in g.edges)
    assert [s["id"] for s in epoch_presence(g, "dark")["survive"]] == ["US1"]
    assert epoch_presence(g, "medieval")["survive"] == []
    assert "dark" in api.epoch_instances(g, "US1")[0]["epochs"]
    assert redundancy_report(g)["survive_contradicting"] == [] and plan_clean(g)["kept"] == []
    assert sorted(e.edge_id for e in g.edges) == edges
    clean_redundant(g)
    assert {e.edge_target for e in g.edges if e.edge_type == "survive_in_epoch"} == {"dark"}


def test_no_date_is_made_up():
    g = load("still existing: the epoch written is lived, neither redundant nor contradicting")
    assert g.chronology()["US1"]["start"] == -100 and g.chronology()["US1"]["end"] is None
    assert g.epoch_intervals()["dark"]["start"] is None


def test_the_importer_uses_the_order_of_the_lanes(tmp_path):
    """A survival nobody drew, written by the default of the importer, is not a
    word: past the lane of the newer unit it goes, dates or not."""
    from s3dgraphy.graph import Graph
    from s3dgraphy.importer.import_graphml import GraphMLImporter
    from s3dgraphy.nodes.epoch_node import EpochNode
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    imp = GraphMLImporter("none.graphml", Graph("g"))
    g = imp.graph
    # the sheet, from the top: last (no dates), new, middle (no dates), old
    for i, (name, dates) in enumerate((("last", ()), ("new", (300, 600)), ("middle", ()), ("old", (-100, 300)))):
        ep = EpochNode(name, name, *(dates or (None, None)))
        ep.min_y, ep.max_y = i * 100, i * 100 + 100
        g.add_node(ep)
    for uid, y in (("A", 350), ("B", 150)):
        n = StratigraphicUnit(uid, uid)
        n.attributes["y_pos"] = y
        g.add_node(n)
    g.add_edge("m", "B", "A", "changed_from")
    with quiet():
        imp.connect_nodes_to_epochs()
    lived = {e.edge_target for e in g.edges if e.edge_source == "A" and e.edge_type == "survive_in_epoch"}
    assert lived == {"middle"}


# ── 2 · where a note comes from ──────────────────────────────────────────────

def test_an_imported_note_says_its_file():
    with quiet():
        g, _ = api.graphml_to_graph(SHEET, filename="/Users/somebody/Desktop/sheet.graphml")
    by = {n.description: n.data["imported_from"] for n in g.nodes if is_note(n)}
    assert by["alone"] == {"file": "sheet.graphml", "digest": DIGEST, "yed_id": "n5"}
    assert "somebody" not in json.dumps(api.graph_to_emjson(g))
    with quiet():
        g, _ = api.graphml_to_graph(SHEET, filename="C:\\Users\\somebody\\sheet.graphml")
        assert next(n for n in g.nodes if is_note(n)).data["imported_from"]["file"] == "sheet.graphml"
        g, _ = api.graphml_to_graph(SHEET)          # nobody said the name: not that of the temporary copy
    assert set(next(n for n in g.nodes if is_note(n)).data["imported_from"]) == {"digest", "yed_id"}


def test_a_note_written_here_has_no_file():
    from test_col8_le_note import small
    g = small()
    assert "imported_from" not in api.add_note(g, "mine").data


def test_our_own_graphml_keeps_the_first_origin():
    with quiet():
        g, _ = api.graphml_to_graph(SHEET, filename="sheet.graphml")
        again, _ = api.graphml_to_graph(api.graph_to_graphml(g), filename="export.graphml")
    first, second = ({n.node_id: n.data["imported_from"] for n in x.nodes if is_note(n)} for x in (g, again))
    assert first == second and len(first) == 4


# ── 3 · the notes already taken ──────────────────────────────────────────────

def without_notes(doc):
    s = section(doc)
    ids = {n["id"] for n in s["nodes"] if n["node_type"] == "comment"}
    s["nodes"] = [n for n in s["nodes"] if n["id"] not in ids]
    s["edges"] = [e for e in s["edges"] if e["source"] not in ids]
    return doc


def test_all_deleted_by_hand_and_none_comes_back():
    out, _ = api.recover_notes(make_study(), SHEET)
    ids = sorted(n["id"] for n in notes_of(out).values())
    assert out["imported_notes"] == ids
    without_notes(out)
    again, report = api.recover_notes(out, SHEET)
    assert again == out and report["counts"] == {"withheld": 4}
    assert {r["why_withheld"] for r in report["notes"]} == {"taken_before"}
    back, report = api.recover_notes(out, SHEET, include=[ids[0]])
    assert report["counts"] == {"add": 1, "withheld": 3} and back["imported_notes"] == ids


def test_the_same_after_an_import_with_the_notes_and_a_save():
    with quiet():
        g, _ = api.graphml_to_graph(SHEET, filename="sheet.graphml")
    doc = json.loads(json.dumps(api.container_to_emjson(api.container_of(g))))
    assert len(doc["imported_notes"]) == 4 and api.graph_to_emjson(g)["imported_notes"] == doc["imported_notes"]
    with quiet():
        c, _ = api.load_container(without_notes(doc))
        saved = json.loads(json.dumps(api.container_to_emjson(c)))
        one, _ = api.load_emjson(saved)
    assert saved["imported_notes"] == doc["imported_notes"] == api.graph_to_emjson(one)["imported_notes"]
    assert api.recover_notes(saved, SHEET)[1]["counts"] == {"withheld": 4}


def test_a_note_written_in_yed_later_comes_in():
    out, _ = api.recover_notes(make_study(), SHEET)
    later = SHEET.replace(END, _shape("n9", "later", "#FFCC00", x=900) + END)
    new, report = api.recover_notes(out, later)
    assert rows(report)["later"]["status"] == "add" and len(new["imported_notes"]) == 5


def test_a_note_deleted_here_and_moved_in_yed_does_not_come_back():
    """Without an EMID its id is another one: nobody can tell it from a new note."""
    out, _ = api.recover_notes(make_study(), SHEET)
    section(out)["nodes"].remove(notes_of(out)["alone"])
    moved = SHEET.replace('width="80" x="130" y="390"', 'width="80" x="1300" y="999"')
    _, report = api.recover_notes(out, moved)
    assert rows(report)["alone"]["status"] == "withheld" and rows(report)["alone"]["why_withheld"] == "not_known"


def test_a_study_with_notes_and_no_list_is_as_before():
    out, _ = api.recover_notes(make_study(), SHEET)
    del out["imported_notes"]
    section(out)["nodes"].remove(notes_of(out)["alone"])
    again, report = api.recover_notes(out, SHEET)
    assert rows(report)["alone"]["why_withheld"] == "not_known"
    # from now on the study remembers; the content and its version are the same
    assert len(again.pop("imported_notes")) == 4 and again == out


def test_the_list_is_not_content_and_a_second_sheet_is_not_the_first():
    out, _ = api.recover_notes(make_study(), SHEET)
    assert content_digest(out) == content_digest({k: v for k, v in out.items() if k != "imported_notes"})
    other = without_notes(copy.deepcopy(out))
    other["imported_notes"] = ["a-note-of-another-graphml"]
    assert api.recover_notes(other, SHEET)[1]["counts"] == {"add": 4}


def test_the_list_follows_a_merge_and_the_manager(tmp_path):
    from s3dgraphy.container import merge_into_container
    from s3dgraphy.multigraph.multigraph import MultiGraphManager
    with quiet():
        a, _ = api.load_container(dict(make_study(), imported_notes=["b", "a"]))
        b, _ = api.load_container(dict(make_study(), imported_notes=["c", "b"]))
        merge_into_container(a, b)
        assert api.container_to_emjson(a)["imported_notes"] == ["a", "b", "c"]
        p, q = tmp_path / "s.em.json", tmp_path / "t.em.json"
        p.write_text(json.dumps(api.container_to_emjson(a)), "utf-8")
        m = MultiGraphManager()
        m.load_container(str(p), replace=True)
        m.save_container(str(q))
    assert json.loads(q.read_text("utf-8"))["imported_notes"] == ["a", "b", "c"]


def test_a_list_in_another_shape_is_kept():
    with quiet():
        c, _ = api.load_container(dict(make_study(), imported_notes={"by_file": 1}))
        assert api.container_to_emjson(c)["imported_notes"] == {"by_file": 1}


def test_a_deposit_without_notes_does_not_name_them():
    from s3dgraphy.dissemination import notes_out_of_emjson
    out, _ = api.recover_notes(make_study(), SHEET)
    assert "imported_notes" not in notes_out_of_emjson(out)[0]
    assert "imported_notes" not in notes_out_of_emjson(without_notes(out))[0]


def test_the_command_names_the_file_and_writes_the_list_alone(tmp_path, capsys):
    s, g, n = tmp_path / "study.em.json", tmp_path / "sheet.graphml", tmp_path / "n.em.json"
    s.write_text(json.dumps(make_study(), indent=1), "utf-8")
    g.write_text(SHEET, "utf-8")
    assert api.main(["recover-notes", str(s), str(g), "--in-place"]) == 0
    doc = json.loads(s.read_text("utf-8"))
    assert notes_of(doc)["alone"]["data"]["imported_from"]["file"] == "sheet.graphml"
    assert str(tmp_path) not in s.read_text("utf-8")
    del doc["imported_notes"]
    s.write_text(json.dumps(doc, indent=1), "utf-8")
    capsys.readouterr()
    assert api.main(["recover-notes", str(s), str(g), "-o", str(n)]) == 0
    assert "no note added" in capsys.readouterr().out and len(json.loads(n.read_text("utf-8"))["imported_notes"]) == 4
    n.unlink()
    assert api.main(["recover-notes", str(tmp_path / "study.em.json"), str(g), "--in-place"]) == 0
    capsys.readouterr()
    assert api.main(["recover-notes", str(s), str(g), "-o", str(n)]) == 0
    assert "nothing to add" in capsys.readouterr().out and not n.exists()


def test_a_graph_gathered_into_another_leaves_its_list_to_the_file():
    from s3dgraphy import graph_moves
    from s3dgraphy.container import Container
    from s3dgraphy.graph import Graph
    with quiet():
        g, _ = api.graphml_to_graph(SHEET)
        c = Container(graphs={"main": Graph("main"), g.graph_id: g}, active_graph_id="main")
        before = api.container_to_emjson(c)["imported_notes"]
        result = graph_moves.merge_graphs(c, "main", [g.graph_id])
        assert list(c.graphs) == ["main"] and api.container_to_emjson(c)["imported_notes"] == before
        graph_moves.undo(c, result)
        assert len(c.graphs) == 2 and api.container_to_emjson(c)["imported_notes"] == before
