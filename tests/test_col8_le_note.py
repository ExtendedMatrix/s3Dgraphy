"""MICRO-COL8 (E.D., 28 Dec 2026, 10:27) · the working notes of a graph.

A note is attached to things and is not a datum: the central test asks every
reader of the library the same question on a graph with and without notes
(:func:`test_no_reader_counts_a_note`), and lists who may answer differently and
why. The rest: removal, the room, GraphML, em.json, the exports, the list.
"""
import contextlib
import copy
import importlib
import inspect
import io
import json
import pathlib
import pkgutil
import re
import sys

import pytest

import s3dgraphy
from s3dgraphy import api, crdt, notes as N
from s3dgraphy.graph import Graph
from s3dgraphy.nodes import (ActivityNodeGroup, AuthorNode, CommentNode, EpochNode, StratigraphicUnit)

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIX = ROOT / "tests/fixtures"


@contextlib.contextmanager
def quiet():
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        yield


def small():
    g = Graph("g")
    g.add_node(EpochNode("I", name="I A.D.", start_time=0, end_time=100))
    g.add_node(StratigraphicUnit("a", name="US 1"))
    g.add_node(StratigraphicUnit("b", name="US 2"))
    g.add_node(ActivityNodeGroup("act", name="Building site"))
    g.add_node(AuthorNode("p", name="Maria", surname="Rossi"))
    for i, (s, t, k) in enumerate([("a", "I", "has_first_epoch"), ("b", "I", "has_first_epoch"),
                                   ("a", "b", "is_after"), ("a", "act", "is_in_activity")]):
        g.add_edge(f"e{i}", s, t, k)
    return g


def noted():
    g = small()
    api.add_note(g, "check the join\nwith the drawing", ["a", "I", "act"], author="p",
                 date="2026-12-28", note_id="n1")
    api.add_note(g, "a free note", state="resolved", date="2026-12-01", note_id="n2")
    return g


# ── the node and the edge ────────────────────────────────────────────────────

def test_the_language_declares_the_note_and_its_edge():
    base = ROOT / "src/s3dgraphy/JSON_config"
    nodes = json.loads((base / "s3Dgraphy_node_datamodel.json").read_text("utf-8"))
    edges = json.loads((base / "s3Dgraphy_connections_datamodel.json").read_text("utf-8"))["edge_types"]
    d = nodes["narrative_nodes"]["CommentNode"]
    assert d["abbreviation"] == "NOTE" and d["search_aliases"] == ["comment"]
    e = edges["is_about"]
    allowed = e["allowed_connections"]
    assert (allowed["source"], allowed["target"]) == (["CommentNode"], ["Node"])
    assert "P129_is_about" in json.dumps(e["mapping"])
    assert "CommentNode" in edges["has_author"]["allowed_connections"]["source"]
    assert d["label"] == "Note"


def test_any_node_can_be_spoken_of_and_a_note_can_stand_alone():
    g = noted()
    assert [e.edge_target for e in g.edges if e.edge_type == "is_about"] == ["a", "I", "act"]
    assert not [w for w in g.warnings if "is_about" in str(w)]
    assert api.notes(g)[1]["attached"] is False
    with pytest.raises(ValueError):
        api.set_note_state(g, "n1", "done")
    with pytest.raises(ValueError):
        api.attach_note(g, "n1", "n1")
    with pytest.raises(KeyError):
        api.set_note_state(g, "a", "open")
    api.set_note_state(g, "n1", "resolved")
    assert api.detach_note(g, "n1", "I") == 1 and api.detach_note(g, "n1") == 2
    api.attach_note(g, "n1", "n2")
    assert api.notes(g, state="resolved")[-1]["about"][0]["name"] == "a free note"


# ── not a datum ──────────────────────────────────────────────────────────────

#: Who may answer differently with notes in the graph, and why.
MAY_DIFFER = {
    # the study's own file, or a copy of the study: the notes are saved
    "files": {"container_of", "container_to_emjson", "graph_to_emjson", "graph_to_graphml",
              "graph_to_graphml_with_report", "build_container",
              "build_emjson", "merge_graphs", "bump_project_version", "bump_version", "pin_project_version",
              "pin_version", "set_main_study"},
    # the lists of the notes themselves
    "notes": {"notes", "note_ids", "write_notes", "notes_view"},
    # every node that is there, whatever it is: structure, not a reading
    "structure": {"validate", "connection_report", "get_connected_edges", "get_connected_nodes", "edge_index",
                  "index", "remove_cascade", "generate_layout"},
    # the checksum of the content (only that: see the next test)
    "checksum": {"study_metadata"},
    # the view keeps every node a machine did not write: the notes leave with
    # notes_view, the parameter of whoever publishes
    "views": {"publishable_view", "export_view"},
    # they write a random id or the time of the call: never equal, notes or not
    "random": {"add_declaration", "add_valuation", "remove_keeping_trace"},
}


def _norm(v):
    if isinstance(v, dict):
        return {str(k): _norm(x) for k, x in sorted(v.items(), key=lambda i: str(i[0]))}
    if isinstance(v, (list, tuple)):
        return [_norm(x) for x in v]
    if isinstance(v, (set, frozenset)):
        return sorted(json.dumps(_norm(x), default=str) for x in v)
    if isinstance(v, (str, int, float, bool, type(None))):
        return v
    if hasattr(v, "node_id"):
        return ["node", v.node_id]
    if hasattr(v, "edge_id"):
        return ["edge", v.edge_source, v.edge_type, v.edge_target]
    if hasattr(v, "nodes") and hasattr(v, "edges"):
        return ["graph", len(v.nodes), len(v.edges)]
    if hasattr(v, "__dict__"):
        return {k: _norm(x) for k, x in vars(v).items() if not k.startswith("_")}
    return str(type(v))


def _readers():
    """Every public function of the library asked with a graph (or container)
    alone, or with one id besides; and the methods of Graph."""
    out = {}
    required = lambda ps: [p for p in ps if p.default is p.empty and p.kind not in (p.VAR_KEYWORD, p.VAR_POSITIONAL)]
    skip = (".tools", ".mcp", ".server", "__main__", ".cli")
    for m in pkgutil.walk_packages(s3dgraphy.__path__, "s3dgraphy."):
        if any(x in m.name for x in skip):
            continue
        mod = importlib.import_module(m.name)
        for name, f in vars(mod).items():
            if name.startswith("_") or not inspect.isfunction(f) or not f.__module__.startswith("s3dgraphy"):
                continue
            ps = list(inspect.signature(f).parameters.values())
            if not ps or ps[0].name not in ("graph", "g", "container"):
                continue
            need = required(ps[1:])
            if not need or (len(need) == 1 and need[0].name.endswith("_id")):
                out[(f.__module__, name)] = (f, ps[0].name == "container", bool(need))
    for name, f in vars(Graph).items():
        if not name.startswith("_") and inspect.isfunction(f):
            need = required(list(inspect.signature(f).parameters.values())[1:])
            if not need or (len(need) == 1 and need[0].name.endswith("_id")):
                out[("Graph", name)] = (f, False, bool(need))
    return out


def _ask(f, on_container, i, graph, ids):
    c = copy.deepcopy(graph)
    args = [api.container_of(c) if on_container else c] + ([i] if i else [])
    try:
        with quiet():
            r = _norm(f(*args))
    except Exception as e:                       # the same refusal on both sides
        r = ["raised", type(e).__name__, str(e)]
    left = [n.node_id for n in c.nodes if n.node_id in ids]      # a function that writes
    edges = sorted((e.edge_source, e.edge_type, e.edge_target) for e in c.edges
                   if e.edge_source in ids and e.edge_target in ids)
    return json.dumps([r, sorted(left), edges], sort_keys=True, default=str)


def test_no_reader_counts_a_note():
    path = str(FIX / "pancia_A_estrattore_su_RSF.em.json")
    with quiet():
        plain, _ = api.load_emjson_file(path)
        with_notes, _ = api.load_emjson_file(path)
    ids = [n.node_id for n in plain.nodes]
    for k, nid in enumerate(ids):                 # a note on every node, and one on a note
        N.add_note(with_notes, f"note {k}", [nid], date="2026-12-28", note_id=f"note-{k}",
                   state=N.STATES[k % 2])
    N.add_note(with_notes, "on a note", ["note-0"], note_id="note-on-a-note")
    may = set().union(*MAY_DIFFER.values())
    readers = _readers()
    assert len(readers) > 400, "the readers are found by themselves: this many are lost"
    unit = next(n.node_id for n in plain.nodes if n.node_type in ("US", "RSF", "SF", "USVs"))
    differ = {".".join(key) for key, (f, on_c, needs_id) in readers.items() if key[1] not in may
              and _ask(f, on_c, unit if needs_id else None, plain, set(ids))
              != _ask(f, on_c, unit if needs_id else None, with_notes, set(ids))}
    assert not differ, f"these read the notes as data: {sorted(differ)}"


def test_only_the_checksum_of_the_study_moves():
    a, b = (api.study_metadata(api.container_of(g)) for g in (small(), noted()))
    flat = lambda d, p="": {k2: v2 for k, v in d.items() for k2, v2 in
                            (flat(v, f"{p}{k}.") if isinstance(v, dict) else {f"{p}{k}": v}).items()}
    a, b = flat(a), flat(b)
    assert {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)} == {"checksum"}


# ── removal ──────────────────────────────────────────────────────────────────

def test_the_note_stays_when_the_node_goes_and_says_so():
    g = noted()
    g.remove_node("a")
    row = api.notes(g)[0]
    assert row["id"] == "n1" and [a["id"] for a in row["about"]] == ["I", "act"]
    said = [w for w in g.warnings if "check the join" in str(w) and "US 1" in str(w)]
    assert len(said) == 1
    g.remove_node("I")
    g.remove_node("act")
    assert api.notes(g)[0]["attached"] is False


def test_the_cascade_leaves_the_note():
    g = noted()
    api.remove_cascade(g, "a")
    assert g.find_node_by_id("n1") is not None and g.find_node_by_id("a") is None


def test_the_trace_of_the_removed_node_keeps_its_name():
    g = noted()
    api.remove_keeping_trace(g, "a", by="x")
    row = api.notes(g)[0]
    assert [r["name"] for r in row["removed"]] == ["US 1"] and "a" not in [a["id"] for a in row["about"]]


def test_the_log_of_a_room_carries_a_note_like_any_node():
    s = {"graph_id": "g", "nodes": [{"id": "a", "node_type": "US", "name": "US 1"}], "edges": []}
    who = "0000-0002-1825-0097"
    t = lambda m: f"2026-12-28T10:{m:02d}:00Z"
    ops = [crdt.make_op("add_node", node={"id": "n", "node_type": "comment", "name": "", "description": "look",
                                          "data": {"state": "open", "date": "2026-12-28",
                                                   "lang": "en"}}, ts=t(1), author=who),
           crdt.make_op("add_edge", id="n_is_about_a", source="n", target="a", edge_type="is_about",
                        ts=t(2), author=who),
           crdt.make_op("update_field", node_id="n", field="data.state", value="resolved", ts=t(3), author=who),
           crdt.make_op("update_field", node_id="n", field="description", value="looked", ts=t(4), author=who)]
    for order in (ops, [ops[0], ops[3], ops[1], ops[2]]):
        section = copy.deepcopy(s)
        crdt.apply_ops_to_section(section, copy.deepcopy(order))
        doc = {"header": {"format": "em.json", "version": "1.0"}, "graph": section}
        g, _ = api.load_emjson(copy.deepcopy(doc))
        row, = api.notes(g)
        assert (row["text"], row["state"], [a["id"] for a in row["about"]]) == ("looked", "resolved", ["a"])
        crdt.apply_ops_to_section(section, [crdt.make_op("remove_node", node_id="a", ts=t(5), author=who)])
        g, _ = api.load_emjson(copy.deepcopy(doc))
        row, = api.notes(g)
        assert [r["name"] for r in row["removed"]] == ["US 1"] and not row["attached"]
        crdt.apply_ops_to_section(section, [crdt.make_op("remove_node", node_id="n", ts=t(6), author=who)])
        assert api.notes(api.load_emjson(copy.deepcopy(doc))[0]) == []


# ── em.json and GraphML ──────────────────────────────────────────────────────

def _facts(g):
    return [{k: v for k, v in r.items()} for r in api.notes(g)]


def test_the_em_json_keeps_the_note_and_nothing_of_its_drawing():
    g = noted()
    N.set_note_boxes(g, {"a": {"x": 0, "y": 0, "w": 90, "h": 30}, "n1": {"x": 100, "y": 5, "w": 200, "h": 80}})
    doc = api.graph_to_emjson(g)
    n = next(n for n in doc["graph"]["nodes"] if n["id"] == "n1")
    assert n["data"]["state"] == "open" and n["data"]["date"] == "2026-12-28"
    assert set(n["data"]) <= {"state", "date", "lang"}
    assert "note_drawing" not in json.dumps(doc)
    assert _facts(api.load_emjson(doc)[0]) == _facts(g)


HEAD = ('<?xml version="1.0" encoding="UTF-8"?><graphml xmlns="http://graphml.graphdrawing.org/xmlns" '
        'xmlns:y="http://www.yworks.com/xml/graphml"><key for="node" id="d6" yfiles.type="nodegraphics"/>'
        '<key for="edge" id="d10" yfiles.type="edgegraphics"/>'
        '<key attr.name="description" attr.type="string" for="node" id="d5"/><graph edgedefault="directed" id="G">')


def _shape(i, text, fill, border="#000000", shape="rectangle", x=0, y=0, w=90, h=30):
    return (f'<node id="{i}"><data key="d6"><y:ShapeNode><y:Geometry height="{h}" width="{w}" x="{x}" y="{y}"/>'
            f'<y:Fill color="{fill}" transparent="false"/><y:BorderStyle color="{border}" type="line" width="4.0"/>'
            f'<y:NodeLabel>{text}</y:NodeLabel><y:Shape type="{shape}"/></y:ShapeNode></data></node>')


def _yed_note(i, text, x, y, w, h):
    return (f'<node id="{i}"><data key="d6"><y:UMLNoteNode><y:Geometry height="{h}" width="{w}" x="{x}" y="{y}"/>'
            f'<y:Fill color="#CCFFFF" transparent="false"/><y:BorderStyle color="#000000" type="line" width="1.0"/>'
            f'<y:NodeLabel>{text}</y:NodeLabel></y:UMLNoteNode></data></node>')


def _line(i, s, t, style="dashed"):
    return (f'<edge id="{i}" source="{s}" target="{t}"><data key="d10"><y:PolyLineEdge>'
            f'<y:LineStyle color="#000000" type="{style}" width="1.0"/></y:PolyLineEdge></data></edge>')


@pytest.fixture
def sheet():
    return HEAD + "".join([
        _shape("n0", "US1", "#FFFFFF", "#9B3333"),
        _shape("n1", "US2", "#FFFFFF", "#9B3333", y=200),
        _shape("n2", "a yellow box", "#FFCC00", x=150, y=10, w=200, h=70),
        _yed_note("n3", "a yEd note\non two lines", 150, 210, 120, 60),
        _shape("n4", "VS1", "#FFCC00", shape="hexagon", x=500),
        _shape("n5", "US3", "#FFCC00", "#9B3333", y=400),
        _line("e0", "n0", "n1", "line"), _line("e1", "n2", "n0"), _line("e2", "n1", "n3", "line")]) + "</graph></graphml>"


def test_the_notes_of_a_yed_sheet_come_in(sheet):
    with quiet():
        g, warnings = api.graphml_to_graph(sheet)
    rows = {r["text"]: r for r in api.notes(g)}
    assert set(rows) == {"a yellow box", "a yEd note\non two lines"}
    assert all(r["state"] == "open" and r["date"] is None for r in rows.values())
    # a line from the unit to its note is still the note's
    assert [a["name"] for a in rows["a yellow box"]["about"]] == ["US1"]
    assert [a["name"] for a in rows["a yEd note\non two lines"]["about"]] == ["US2"]
    # a unit somebody coloured and a yellow hexagon are no notes: they stay out
    # as they always did, but now it is said
    assert not {"US3", "VS1"} & {n.name for n in g.nodes}
    assert all(any(x in str(w) for w in warnings) for x in ("US3", "VS1"))
    box = api.note_boxes(g)[rows["a yellow box"]["id"]]
    assert box["box"] == {"x": 150, "y": 10, "w": 200, "h": 70}
    assert (box["beside"]["dx"], box["beside"]["dy"]) == (150, 10)


def test_the_sheet_round_trip_is_equal(sheet):
    with quiet():
        g, _ = api.graphml_to_graph(sheet)
        size = lambda x: {i: (b["box"]["w"], b["box"]["h"], b["beside"]) for i, b in api.note_boxes(x).items()}
        h, _ = api.graphml_to_graph(api.graph_to_graphml(g))
        k, _ = api.graphml_to_graph(api.graph_to_graphml(h))
    texts = lambda x: [(r["id"], r["text"], r["state"], [a["name"] for a in r["about"]]) for r in api.notes(x)]
    assert texts(g) == texts(h) == texts(k)
    assert {i: s[:2] for i, s in size(g).items()} == {i: s[:2] for i, s in size(h).items()}
    assert size(h) == size(k)


def test_state_date_author_and_epoch_survive_the_sheet():
    g = noted()
    with quiet():
        h, _ = api.graphml_to_graph(api.graph_to_graphml(g))
    a, b = _facts(g), _facts(h)
    for r in a + b:
        r["about"] = sorted((x["name"], x["node_type"]) for x in r["about"])
    assert a == b


def test_a_note_in_a_group_is_no_member(sheet):
    group = ('<node id="n9" yfiles.foldertype="group"><data key="d6"><y:ProxyAutoBoundsNode><y:Realizers active="0">'
             '<y:GroupNode><y:Geometry height="300" width="300" x="900" y="900"/><y:Fill color="#CCFFFF"/>'
             '<y:NodeLabel>Building site</y:NodeLabel></y:GroupNode></y:Realizers></y:ProxyAutoBoundsNode></data>'
             '<graph edgedefault="directed" id="n9:">' + _shape("n9::n0", "US7", "#FFFFFF", "#9B3333", x=910, y=910)
             + _shape("n9::n1", "in the site", "#FFCC00", x=1010, y=910) + "</graph></node>")
    with quiet():
        g, _ = api.graphml_to_graph(sheet.replace("</graph></graphml>", group + "</graph></graphml>"))
    row = next(r for r in api.notes(g) if r["text"] == "in the site")
    act = next(n for n in g.nodes if n.name == "Building site")
    assert not [e for e in g.edges if row["id"] in (e.edge_source, e.edge_target)]
    assert api.note_boxes(g)[row["id"]]["group"] == act.node_id


def test_the_patcher_writes_the_note_back(sheet, tmp_path):
    from s3dgraphy.exporter.graphml.graphml_patcher import GraphMLPatcher
    p, out = tmp_path / "s.graphml", tmp_path / "t.graphml"
    p.write_text(sheet, encoding="utf-8")
    with quiet():
        g, _ = api.graphml_to_graph(sheet)
        n = next(r["id"] for r in api.notes(g) if r["text"] == "a yellow box")
        g.find_node_by_id(n).description = "rewritten"
        api.set_note_state(g, n, "resolved")
        api.add_note(g, "a new one", [next(x.node_id for x in g.nodes if x.name == "US2")], note_id="new")
        GraphMLPatcher(str(p), g).patch(str(out))
        h, _ = api.graphml_to_graph(out.read_text("utf-8"))
    rows = {r["text"]: r for r in api.notes(h)}
    assert set(rows) == {"rewritten", "a yEd note\non two lines", "a new one"}
    assert rows["rewritten"]["state"] == "resolved"
    assert [a["name"] for a in rows["a new one"]["about"]] == ["US2"]


# ── who publishes decides ────────────────────────────────────────────────────

@pytest.mark.parametrize("mode", ["round_trip", "publish"])
def test_the_rdf_leaves_the_notes_out_unless_asked(mode):
    g = noted()
    assert api.project_ttl(g, mode=mode) == api.project_ttl(N.without_notes(g), mode=mode)
    out = api.project_ttl(g, mode=mode)
    assert "check the join" not in out and "P129" not in out
    asked = api.project_ttl(g, mode=mode, include_notes=True)
    assert "check the join" in asked and "P129_is_about" in asked and "em:noteState" in asked


def test_the_rdf_with_the_notes_is_read_back():
    from s3dgraphy.importer.rdf_importer import import_rdf
    g = noted()
    with quiet():
        (h, *_), _warnings = import_rdf(api.project_ttl(g, include_notes=True), fmt="turtle")
    rows = {x["text"]: x for x in api.notes(h)}
    first = rows["check the join\nwith the drawing"]
    assert (first["state"], first["date"]) == ("open", "2026-12-28")
    assert sorted(a["name"] for a in first["about"]) == ["Building site", "I A.D.", "US 1"]
    assert [a["name"] for a in first["authors"]] == ["Maria Rossi"]
    assert rows["a free note"]["state"] == "resolved"


def test_the_heriverse_json_leaves_the_notes_out_unless_asked(tmp_path):
    from s3dgraphy.exporter.json_exporter import JSONExporter
    texts = []
    for asked in (False, True):
        p = tmp_path / f"{asked}.json"
        with quiet():
            g = noted()
            from s3dgraphy.multigraph.multigraph import multi_graph_manager as mgm
            before = dict(mgm.graphs)
            mgm.graphs.clear()
            mgm.graphs["g"] = g
            try:
                JSONExporter(str(p), include_notes=asked).export_graphs()
            finally:
                mgm.graphs.clear()
                mgm.graphs.update(before)
        texts.append(p.read_text("utf-8"))
    assert "check the join" not in texts[0] and "n1" not in texts[0]
    assert "check the join" in texts[1]


def test_the_deposit_never_carries_the_notes_by_oversight(tmp_path):
    from s3dgraphy.places import manifest as M
    p = tmp_path / "s.em.json"
    p.write_text(json.dumps(api.graph_to_emjson(noted())), encoding="utf-8")
    before = p.read_bytes()
    man = {"study": {"title": "T", "version": {"number": 1}, "em_json": "s.em.json"}, "pinned_at": "2026-12-28T12:00:00Z",
           "files": [{"path": "s.em.json", "size": 1, "md5": "md5:0", "sha256": "sha256:0"}], "withheld": [],
           "not_here": [], "totals": {"files": 1}, "notes": 2}
    dep = M.zenodo_deposit(man)
    assert dep["files"] == [] and dep["to_prepare"] == [{"filename": "s.em.json", "why": "working_notes", "notes": 2}]
    copy_ = api.deposit_copy(str(p), str(tmp_path / "out.em.json"))
    assert copy_["notes"] == 2 and "check the join" not in (tmp_path / "out.em.json").read_text("utf-8")
    dep = M.zenodo_deposit(man, copy=copy_)
    assert dep["files"][0]["checksum"] == copy_["md5"] and "to_prepare" not in dep
    assert [f["checksum"] for f in M.zenodo_deposit(man, include_notes=True)["files"]] == ["md5:0"]
    with pytest.raises(ValueError):
        api.deposit_copy(str(p), str(p))
    assert p.read_bytes() == before


def test_one_parameter_and_it_is_false_everywhere():
    from s3dgraphy import dissemination
    from s3dgraphy.exporter.json_exporter import JSONExporter
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.places.manifest import zenodo_deposit
    assert dissemination.INCLUDE_NOTES is False
    for f in (api.project_ttl, api.container_to_ttl, api.emjson_to_ttl, JSONExporter.__init__,
              RDFExporter.__init__, zenodo_deposit, dissemination.notes_view):
        assert inspect.signature(f).parameters["include_notes"].default is False, f


# ── the list ─────────────────────────────────────────────────────────────────

def test_the_table_in_the_two_files(tmp_path):
    import csv
    from openpyxl import load_workbook
    g = noted()
    api.add_note(g, "=1+1", note_id="n3", date="2026-12-29")
    rows = N.notes_table(api.notes(g))
    assert api.write_notes(g, str(tmp_path / "n.xlsx")) == 3 == api.write_notes(g, str(tmp_path / "n.csv"))
    sheet = list(load_workbook(tmp_path / "n.xlsx").active.iter_rows(values_only=True))
    assert list(sheet[0]) == list(N.COLUMNS)
    assert [[c or "" for c in r] for r in sheet[1:]] == rows
    with open(tmp_path / "n.csv", encoding="utf-8-sig", newline="") as fh:
        lines = list(csv.reader(fh))
    assert lines[0] == list(N.COLUMNS) and lines[1] == rows[0] and "'=1+1" in lines[2]
    assert api.write_notes(g, str(tmp_path / "o.csv"), state="open") == 2
    with pytest.raises(ValueError):
        api.write_notes(g, str(tmp_path / "n.txt"))


def test_the_parity_file_is_what_the_library_answers():
    sys.path.insert(0, str(FIX))
    try:
        import make_notes_parity
    finally:
        sys.path.remove(str(FIX))
    assert json.loads((FIX / "notes-parity.json").read_text("utf-8")) == \
        json.loads(json.dumps(make_notes_parity.build()))


def test_a_note_goes_with_its_graph_not_with_the_unit():
    from s3dgraphy import graph_moves
    c = api.container_of(noted())
    with quiet():
        c.graphs["h"] = Graph("h")
        graph_moves.move_to_graph(c, "g", ["a"], "h")
    assert c.graphs["g"].find_node_by_id("n1") is not None and c.graphs["h"].find_node_by_id("n1") is None
    row = api.notes(c.graphs["g"])[0]                 # the unit took its activity along
    assert {tuple(x.values()) for x in row["elsewhere"]} == {("h", "a"), ("h", "act")} and row["attached"]


def test_the_registered_name_is_never_written():
    word = re.compile("post" + r"[-\s_]?" + r"it(?:s)?\b", re.I)
    found = [str(p.relative_to(ROOT)) for d in ("src", "docs", "docs-api") for p in (ROOT / d).rglob("*")
             if p.suffix in (".py", ".json", ".rst", ".md", ".ttl", ".svg") and "_build" not in p.parts
             and word.search(p.read_text("utf-8", errors="ignore"))]
    assert not found
