"""MICRO-EXT2 (E.D., 28 Dec 2026, 15:19) · nothing is lost in silence: a relation
the rules do not admit remembers its type, what cannot stand in a graph is set
aside in the file, every exporter says what it did not carry, and a declared
package says its prefix."""
import copy
import json

import pytest

from s3dgraphy import api, aside, foreign
from s3dgraphy.container import (build_container, content_digest, merge_graphs,
                                 merge_into_container, parse_container)
from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.graph import REQUESTED_EDGE_TYPE, Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.repair import diagnose, repair

AT = "2026-12-28T16:00:00Z"


def node(i, t="US", **k):
    return {"id": i, "node_type": t, "name": i.upper(), **k}


def edge(i, s, t, typ="is_after", **k):
    return {"id": i, "edge_type": typ, "source": s, "target": t, **k}


def single(nodes, edges, **k):
    return {"header": {"format": "em.json", "version": "1.1"},
            "graph": {"graph_id": "g", "nodes": nodes, "edges": edges, **k}}


def study(**graphs):
    return {"header": {"format": "em.json", "version": "1.1"}, "active_graph_id": next(iter(graphs)),
            "graphs": {k: {"graph_id": k, "nodes": n, "edges": e} for k, (n, e) in graphs.items()}}


BROKEN_NODES = [node("a"), node("b"), {"node_type": "US", "name": "NO ID", "x_mine": 1},
                {"id": "c", "name": "NO TYPE"}]
BROKEN_EDGES = [edge("e1", "a", "b"), edge("e2", "a", "zz", attributes={"k": 1}, x_mine=[2]),
                edge("e3", "b", "c"), {"id": "e4", "source": "a", "target": "b"}]


# ── 1 · a relation that is not admitted remembers its type ───────────────────

def test_a_refused_relation_remembers_its_type_and_is_said_once():
    doc = single([node("a"), node("d1", "document"), node("d2", "document")],
                 [edge("x", "a", "d1", "has_first_epoch"), edge("y", "a", "d2", "has_first_epoch"),
                  edge("z", "d1", "a", "cuts")])
    g, w = parse_emjson(doc)
    assert {e.attributes[REQUESTED_EDGE_TYPE] for e in g.edges} == {"has_first_epoch", "cuts"}
    said = [x for x in w if "do not admit" in x]
    assert said == ["3 edges of this file have a type the connection rules do not admit between "
                    "their two nodes: 1 edge of type 'cuts', 2 edges of type 'has_first_epoch'. "
                    "Kept as generic_connection with the type remembered: it comes back when the "
                    "rules admit it"]
    assert not [x for x in w + g.warnings if "Using 'generic_connection'" in x]
    # in a container too: once for the file, and every time it is opened
    c, w = parse_container(study(p=(doc["graph"]["nodes"], doc["graph"]["edges"]),
                                 q=([node("q"), node("d", "document")], [edge("k", "d", "q", "cuts")])))
    assert len([x for x in w if "do not admit" in x]) == 1
    c, w = parse_container(build_container(c))
    assert len([x for x in w if x.startswith("4 edges") and "do not admit" in x]) == 1


def test_the_type_comes_back_when_the_rules_admit_it():
    doc = single([node("a"), node("b")], [
        edge("e", "a", "b", "generic_connection", attributes={REQUESTED_EDGE_TYPE: "is_after", "k": 1})])
    g, w = parse_emjson(doc)
    assert (g.edges[0].edge_type, g.edges[0].attributes) == ("is_after", {"k": 1})
    assert not [x for x in w if "do not admit" in x]


def test_a_typo_is_not_remembered():
    g = Graph("g")
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    g.add_node(StratigraphicUnit("a", "A")), g.add_node(StratigraphicUnit("b", "B"))
    try:
        e = g.add_edge("e", "a", "b", "is_aftre")
    except ValueError:
        return
    assert REQUESTED_EDGE_TYPE not in e.attributes


def _two_refused(*types):
    doc = study(p=([node("a"), node("d", "document")],
                   [edge(f"e{i}", "a", "d", t) for i, t in enumerate(types)]))
    return parse_container(doc)[0]


def test_two_refused_relations_stay_two_in_a_merge():
    a, b = _two_refused("has_first_epoch"), _two_refused("cuts", "has_first_epoch")
    b.graphs["p"].edges[0].edge_id = "other"
    merge_into_container(a, b)
    assert sorted(foreign.relation_of(e) for e in a.graphs["p"].edges) == ["cuts", "has_first_epoch"]


def test_a_copy_saved_before_the_memory_is_the_same_edge():
    a, b = _two_refused("cuts"), _two_refused("cuts")
    del a.graphs["p"].edges[0].attributes[REQUESTED_EDGE_TYPE]
    merge_into_container(a, b)
    e, = a.graphs["p"].edges
    assert e.attributes[REQUESTED_EDGE_TYPE] == "cuts"


# ── 2 · what cannot stand in a graph is set aside ────────────────────────────

def test_a_broken_reference_stays_in_the_file_out_of_the_graph():
    doc = single(BROKEN_NODES, BROKEN_EDGES)
    g, w = parse_emjson(copy.deepcopy(doc))
    assert [n.node_id for n in g.nodes if n.node_type == "US"] == ["a", "b"]
    assert [e.edge_id for e in g.edges] == ["e1"]
    assert len([x for x in w if x.startswith("set aside ")]) == 5
    out = build_emjson(g)
    assert out["set_aside"] == {"g": {"nodes": BROKEN_NODES[2:], "edges": BROKEN_EDGES[1:]}}
    assert [e["id"] for e in out["graph"]["edges"]] == ["e1"]
    # opened again: one sentence, the same section, nothing more
    g2, w2 = parse_emjson(copy.deepcopy(out))
    assert [x for x in w2 if "set aside" in x] == [
        "this file keeps 2 nodes, 3 edges set aside, outside its graphs: "
        "s3dgraphy.repair lists them and proposes the cure"]
    assert build_emjson(g2)["set_aside"] == out["set_aside"]
    assert foreign.kept(g2) == {}


def test_a_container_keeps_it_and_the_digest_does_not_see_it():
    doc = study(p=([node("a")], [edge("x", "a", "b1")]), q=([node("b1")], []))
    doc["set_aside"] = {"gone": {"edges": [edge("k", "1", "2")], "x_note": "mine"}}
    c, w = parse_container(copy.deepcopy(doc))
    assert any("'x'" in x and x.startswith("set aside") and "in the graph 'q'" in x for x in w)
    out = build_container(c)
    assert out["set_aside"] == {"p": {"edges": [edge("x", "a", "b1")]}, **doc["set_aside"]}
    assert content_digest(out) == content_digest({k: v for k, v in out.items() if k != "set_aside"})
    assert build_container(parse_container(copy.deepcopy(out))[0])["set_aside"] == out["set_aside"]


@pytest.mark.parametrize("odd", [[1, 2], "text", {"p": "text"}, {"p": {"edges": "text"}}])
def test_a_section_of_another_shape_is_kept_as_written(odd):
    doc = study(p=([node("a")], []))
    doc["set_aside"] = odd
    c, _ = parse_container(copy.deepcopy(doc))
    assert build_container(c)["set_aside"] == odd


def test_two_nodes_with_one_id_and_an_identical_copy():
    other = node("a", description="another")
    g, w = parse_emjson(single([node("a"), node("a"), other], [edge("e", "a", "a", "cuts")] * 0))
    assert aside.held(g) == {"nodes": [other]}
    assert [x for x in w if x.startswith("set aside node 'a'")]
    g, w = parse_emjson(single([node("a"), node("b")], [edge("e", "a", "b"), edge("e", "a", "b")]))
    assert aside.held(g) == {} and any("written twice" in x for x in w)


def test_a_sound_file_has_no_section():
    doc = study(p=([node("a"), node("b")], [edge("e", "a", "b")]))
    assert "set_aside" not in build_container(parse_container(doc)[0])


def test_it_never_goes_back_by_itself_also_when_the_end_is_there_again():
    g, _ = parse_emjson(single([node("a")], [edge("e", "a", "b")]))
    doc = build_emjson(g)
    doc["graph"]["nodes"].append(node("b"))
    g, _ = parse_emjson(doc)
    assert g.edges == [] and len(aside.held(g)["edges"]) == 1
    f, = [f for f in diagnose(build_emjson(g)) if f.code == "graph.set_aside_edge"]
    assert f.choices == ("reinstate", "drop")


def test_it_follows_the_graph_in_a_merge_a_gather_and_its_undo(tmp_path):
    from s3dgraphy import graph_moves
    doc = study(p=([node("a")], [edge("x", "a", "zz")]), q=([node("b")], [edge("y", "b", "zz")]))
    c, _ = parse_container(copy.deepcopy(doc))
    r = graph_moves.merge_graphs(c, "p", ["q"])
    assert [e["id"] for e in aside.held(c.graphs["p"])["edges"]] == ["x", "y"]
    graph_moves.undo(c, r)
    assert [e["id"] for e in aside.held(c.graphs["p"])["edges"]] == ["x"]
    assert [e["id"] for e in aside.held(c.graphs["q"])["edges"]] == ["y"]
    # two copies of one file: each item once
    c2, _ = parse_container(copy.deepcopy(doc))
    merge_into_container(c, c2)
    assert build_container(c)["set_aside"]["p"]["edges"] == [edge("x", "a", "zz")]
    # and through the door of EM Tools
    from s3dgraphy.multigraph.multigraph import MultiGraphManager
    src, out = tmp_path / "in.em.json", tmp_path / "out.em.json"
    src.write_text(json.dumps(doc), encoding="utf-8")
    m = MultiGraphManager()
    m.load_container(str(src), replace=True)
    m.save_container(str(out))
    assert set(json.loads(out.read_text("utf-8"))["set_aside"]) == {"p", "q"}


def test_a_deposit_takes_the_notes_out_of_it_too():
    from s3dgraphy.dissemination import notes_out_of_emjson
    doc = single([node("a")], [])
    doc["set_aside"] = {"g": {"nodes": [node("n", "comment"), node("u")],
                              "edges": [edge("k", "n", "zz", "is_about"), edge("j", "u", "zz")]}}
    out, n = notes_out_of_emjson(doc)
    assert n == 1 and out["set_aside"] == {"g": {"nodes": [node("u")], "edges": [edge("j", "u", "zz")]}}
    assert len(doc["set_aside"]["g"]["nodes"]) == 2


# ── the repairer ─────────────────────────────────────────────────────────────

def test_the_safe_cure_sets_aside_in_the_file_as_the_reader_does():
    doc = single(BROKEN_NODES, BROKEN_EDGES)
    r = repair(doc, at=AT)
    g, _ = parse_emjson(copy.deepcopy(doc))
    assert r.document["set_aside"] == build_emjson(g)["set_aside"]
    # the node (stratigraph-server) reads both, for the files with closed rights
    assert len(r.lost) == len(r.remnants) == 5 and all(x.kept for x in r.lost)
    assert "0 pieces lost" in r.document["header"]["repairs"][-1]["note"]
    assert {f.code for f in r.pending} == {"graph.set_aside_node", "graph.set_aside_edge"}
    assert repair(r.document, at=AT).changed is False


def _by_id(r, code):
    return {f.key.split(":", 1)[1]: f for f in r if f.code == code}


def test_the_repairer_lists_the_edges_and_proposes_the_cure():
    doc = study(p=([node("a"), node("b")], [edge("e1", "a", "b")]), q=([node("k")], []))
    doc["set_aside"] = {"p": {"edges": [
        edge("back", "b", "a", "cuts"), edge("gone", "a", "zz"), edge("across", "a", "k"),
        {"id": "typeless", "source": "a", "target": "b"}, edge("e1", "a", "b", "cuts")]}}
    found = _by_id(diagnose(doc), "graph.set_aside_edge")
    assert {k: f.choices for k, f in found.items()} == {
        "back": ("reinstate", "drop"), "gone": ("drop",), "across": ("link", "drop"),
        "typeless": ("untyped", "drop"), "e1": ("new_id", "drop")}
    assert repair(doc, at=AT).changed is False                # never without a choice
    r = repair(doc, choices={f.key: f.choices[0] for f in found.values()}, at=AT)
    assert "set_aside" not in r.document
    p = r.document["graphs"]["p"]
    types = {e["id"]: e["edge_type"] for e in p["edges"]}
    assert types["back"] == "cuts" and types["typeless"] == "generic_connection"
    assert len(p["edges"]) == 4 and p["edges"][0] == edge("e1", "a", "b")
    assert p["links"] == [edge("across", "a", {"graph_id": "q", "node_id": "k"})]
    assert [x.value["id"] for x in r.remnants] == ["gone"] and not r.lost[0].kept
    again = repair(r.document, at=AT)
    assert again.changed is False
    _, w = parse_container(copy.deepcopy(r.document))
    assert not [x for x in w if "set aside" in x]


def test_a_node_goes_back_before_the_edges_that_wait_for_it():
    doc = single([node("a")], [])
    doc["set_aside"] = {"g": {"nodes": [{"id": "b", "name": "B"}, {"name": "?"}, node("a", description="2")],
                              "edges": [edge("e", "a", "b")]}}
    r = repair(doc, at=AT, choices={"graph.set_aside_node@g:b": "untyped",
                                    "graph.set_aside_edge": "reinstate"})
    assert [e["id"] for e in r.document["graph"]["edges"]] == ["e"]
    assert len(r.document["set_aside"]["g"]["nodes"]) == 2
    r2 = repair(doc, at=AT, choices={"graph.set_aside_node": "new_id"})
    ids = [n["id"] for n in r2.document["graph"]["nodes"]]
    assert len(ids) == len(set(ids)) == 3
    assert ids == [n["id"] for n in repair(doc, at=AT, choices={
        "graph.set_aside_node": "new_id"}).document["graph"]["nodes"]]


def test_a_link_goes_back_where_its_source_is():
    link = edge("l", "a", {"graph_id": "q", "node_id": "k"})
    doc = study(p=([node("a")], []), q=([node("k")], []))
    doc["set_aside"] = {"p": {"links": [link, "odd"]}}
    r = repair(doc, choices={"graph.set_aside_link@p:l": "reinstate"}, at=AT)
    assert r.document["graphs"]["p"]["links"] == [link]
    assert r.document["set_aside"] == {"p": {"links": ["odd"]}}


# ── 3 · what an export did not carry ─────────────────────────────────────────

@pytest.fixture
def rich():
    doc = single(
        [node("a"), node("b"), node("ep", "EpochNode", data={"start_time": 0, "end_time": 100}),
         node("f", "stat:volto"), node("n", "comment"), node("w", "heritage_entity")],
        [edge("e1", "a", "b", "cuts"), edge("e2", "a", "ep", "has_first_epoch"),
         edge("e3", "a", "f", "stat:tocca"), edge("e4", "n", "a", "is_about"), edge("e5", "a", "zz")])
    return parse_emjson(doc)[0]


def test_graphml_says_what_it_does_not_carry(rich):
    xml, report = api.graph_to_graphml_with_report(rich)
    assert "<graphml" in xml and isinstance(api.graph_to_graphml(rich), str)
    d = report.as_dict()
    assert d["not_carried"]["nodes"] == {"heritage_entity": 1, "stat:volto": 1}
    assert d["not_carried"]["edges"] == {"stat:tocca": 1}
    assert d["by_choice"] == {}, "GraphML draws the notes"
    assert d["set_aside"] == {"edges": 1}
    assert report.sentence().startswith("Not carried by GraphML: 1 node of type 'heritage_entity', ")


def test_ttl_says_what_leaves_without_its_type(rich):
    pytest.importorskip("rdflib")
    text, report = api.project_ttl_with_report(rich)
    assert isinstance(text, str) and isinstance(api.project_ttl(rich), str)
    d = report.as_dict()
    assert d["without_type"] == {"nodes": {"stat:volto": 1}, "edges": {"stat:tocca": 1}}
    assert d["not_carried"] == {"nodes": {}, "edges": {}}
    assert d["by_choice"] == {"working_notes": 1}
    assert "Left out by choice, not lost: 1 working note." in report.sentence()
    assert api.project_ttl_with_report(rich, include_notes=True)[1].as_dict()["by_choice"] == {}


def test_xlsx_says_what_has_no_sheet(rich, tmp_path):
    pytest.importorskip("openpyxl")
    from s3dgraphy.exporter.unified_xlsx_exporter import UnifiedXLSXExporter
    x = UnifiedXLSXExporter(rich)
    rows = x.write(str(tmp_path / "a.xlsx"))
    assert rows["units"] == 2 and all(isinstance(v, int) for v in rows.values())
    d = x.report.as_dict()
    assert d["not_carried"] == {"nodes": {"heritage_entity": 1, "stat:volto": 1},
                                "edges": {"stat:tocca": 1}}
    assert d["by_choice"] == {"working_notes": 1}


def test_heriverse_says_what_has_no_place(rich, tmp_path, monkeypatch):
    from s3dgraphy.exporter import json_exporter as J
    monkeypatch.setattr(J, "get_graph", lambda gid: rich)
    report = J.export_to_json(str(tmp_path / "a.json"), ["g"])
    d = report.as_dict()
    assert d["not_carried"]["nodes"] == {"heritage_entity": 1, "stat:volto": 1}
    assert d["by_choice"] == {"working_notes": 1}


def test_an_export_that_carries_everything_says_nothing():
    g, _ = parse_emjson(single([node("a"), node("b")], [edge("e", "a", "b", "cuts")]))
    _, report = api.graph_to_graphml_with_report(g)
    assert not report and report.sentence() == ""


def test_a_property_chain_is_carried_by_graphml_and_xlsx(tmp_path):
    pytest.importorskip("openpyxl")
    from s3dgraphy.exporter.unified_xlsx_exporter import UnifiedXLSXExporter
    g, _ = parse_emjson(single(
        [node("a"), node("p", "property", data={"value": "3"}), node("x", "extractor"),
         node("d", "document"), node("x2", "extractor")],
        [edge("1", "a", "p", "has_property"), edge("2", "p", "x", "has_data_provenance"),
         edge("3", "x", "d", "extracted_from")]))
    lost = {"nodes": {"extractor": 1}, "edges": {}}         # x2 hangs on nothing
    assert api.graph_to_graphml_with_report(g)[1].as_dict()["not_carried"] == lost
    x = UnifiedXLSXExporter(g)
    x.write(str(tmp_path / "a.xlsx"))
    assert x.report.as_dict()["not_carried"] == lost


# ── 4 · a declared package says its prefix ───────────────────────────────────

def test_the_prefix_says_who_wrote_the_types_without_the_package():
    doc = study(p=([node("a"), node("f", "zz:thing")], []))
    doc["header"]["profiles"] = [{"iri": "https://example.org/profile/another-name",
                                  "version": "1.0.0", "prefix": "zz"}]
    c, w = parse_container(copy.deepcopy(doc))
    assert any("another-name" in x and "zz:thing" in x for x in w), w
    assert build_container(c)["header"]["profiles"] == doc["header"]["profiles"]


def test_a_relation_without_a_line_of_its_own_leaves_graphml_without_its_type():
    g, _ = parse_emjson(single([node("a"), node("b")], [edge("e", "a", "b", "zz:near")]))
    d = api.graph_to_graphml_with_report(g)[1].as_dict()
    assert d["without_type"]["edges"] == {"zz:near": 1} and d["not_carried"]["edges"] == {}
