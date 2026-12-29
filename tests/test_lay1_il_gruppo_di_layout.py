"""MICRO-LAY1 (E.D., 29 Dec 2026, 07:48 and 07:58) · the layout group is in the
layout, not in the graph, and states nothing."""
import copy
import json
import xml.etree.ElementTree as ET

import pytest

from s3dgraphy import api
from s3dgraphy.container import (Container, build_container, content_digest, merge_into_container,
                                 parse_container)
from s3dgraphy.edges.connection_resolver import connection_allowed_by_type
from s3dgraphy.exporter.graphml.graphml_exporter import GraphMLExporter
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.importer.import_graphml import GraphMLImporter
from s3dgraphy.layout_groups import LayoutGroupError
from s3dgraphy.reconcile import ReconcileError

G = "{http://graphml.graphdrawing.org/xmlns}"
Y = "{http://www.yworks.com/xml/graphml}"


def node(i, t="US", **k):
    return {"id": i, "node_type": t, "name": i.upper(), **k}


def edge(i, s, t, typ="generic_connection", **k):
    return {"id": i, "edge_type": typ, "source": s, "target": t, **k}


def inside(s, g):
    return edge(f"{s}_grouped_in_{g}", s, g)


def doc(nodes, edges=(), layout=None, gid="g"):
    return {"header": {"format": "em.json", "version": "1.1"},
            "graph": {"graph_id": gid, "nodes": nodes, "edges": list(edges)},
            **({"layout": layout} if layout else {})}


def units(*extra, **k):
    return parse_emjson(doc([*(node(f"s{i}") for i in range(4)), node("act", "ActivityNodeGroup"), *extra], **k))[0]


def nested():
    """A yEd group in a yEd group, both without a role."""
    return parse_emjson(doc(
        [node("a", "Group", description="by hand"), node("b", "Group"), *(node(f"s{i}") for i in range(4))],
        [inside("s0", "a"), inside("b", "a"), inside("s1", "b"), inside("s2", "b")]))[0]


def state(g):
    return json.dumps(api.graph_to_emjson(g), sort_keys=True), [n.node_id for n in g.nodes], \
        [e.edge_id for e in g.edges]


def shape(g):
    return {x["id"]: (x["name"], x["members"], x.get("parent")) for x in api.layout_groups(g)}


# ── the section ──────────────────────────────────────────────────────────────

def test_the_groups_are_in_the_layout_and_not_in_the_graph():
    g = units()
    before = api.graph_to_emjson(g)
    assert "layout" not in before
    made = api.create_layout_group(g, " Blocks ", ["s0", "s1"], group_id="lg")
    assert made == {"id": "lg", "name": "Blocks", "members": ["s0", "s1"]}
    after = api.graph_to_emjson(g, {"positions": {"lg": {"x": 1, "y": 2, "w": 3, "h": 4}}})
    assert after["graph"] == before["graph"]
    assert after["layout"] == {"positions": {"lg": {"x": 1, "y": 2, "w": 3, "h": 4}}, "groups": [made]}
    back, w = parse_emjson(json.loads(json.dumps(after)))
    assert api.layout_groups(back) == [made] and not [x for x in w if "layout" in x]
    api.dissolve_layout_group(back, "lg")
    assert "layout" not in api.graph_to_emjson(back)
    # what the graph says wins over the layout somebody passes
    assert "groups" not in api.graph_to_emjson(back, after["layout"])["layout"]


def test_a_project_keeps_them_graph_by_graph_and_makes_no_new_version():
    c = Container(graphs={"g": units(), "h": units(gid="h")}, active_graph_id="g",
                  layouts={"g": {"positions": {}, "mine": 1}})
    digest = content_digest(build_container(c))
    api.create_layout_group(c.graphs["g"], "G", ["s0"], group_id="lg")
    api.create_layout_group(c.graphs["h"], "H", ["s0"], group_id="lh")
    d = json.loads(json.dumps(build_container(c)))
    assert content_digest(d) == digest
    assert d["graphs"]["g"]["layout"]["mine"] == 1 and d["layout"] == d["graphs"]["g"]["layout"]
    again, _ = parse_container(d)
    assert [list(shape(again.graphs[i])) for i in "gh"] == [["lg"], ["lh"]]
    assert build_container(again) == d
    # a whole new graph brings its own, and so does the same graph of somebody else
    other, _ = parse_container(copy.deepcopy(d))
    api.create_layout_group(other.graphs["g"], "New", ["s2"], group_id="new")
    api.remove_from_layout_group(again.graphs["g"], "lg", ["s0"])
    merge_into_container(again, other)
    assert shape(again.graphs["g"]) == {"lg": ("G", [], None), "new": ("New", ["s2"], None)}


def test_what_the_file_says_wrong_is_put_right_or_left_alone():
    layout = {"groups": [
        {"id": "x", "name": "X", "members": ["s0", "s0", "gone"], "parent": "y", "colour": "red"},
        {"id": "y", "name": "Y", "members": ["s0", "s1"], "parent": "x"},
        {"id": "z", "name": "Z", "parent": "nobody"},
        {"id": "s3", "name": "a node", "members": ["s2"]}]}
    g, w = parse_emjson(doc([node(f"s{i}") for i in range(4)], layout=layout))
    assert [x for x in w if "layout" in x] == ["1 node(s) in more than one layout group, kept in the first: S0"]
    assert shape(g)["y"][1] == ["s1"] and shape(g)["z"] == ("Z", [], None) and "s3" not in shape(g)
    assert sum(1 for v in shape(g).values() if v[2]) == 1            # the circle is open
    assert api.layout_groups(g)[0]["colour"] == "red"
    odd = doc([node("s0")], layout={"groups": {"a": 1}})
    c, w = parse_container(odd)
    assert [x for x in w if "shape this version does not know" in x]
    assert build_container(c)["layout"] == {"groups": {"a": 1}}


# ── one group each ───────────────────────────────────────────────────────────

def test_a_node_is_in_one_layout_group_only():
    g = units()
    api.create_layout_group(g, "One", ["s0", "s1"], group_id="one")
    before = state(g)
    for call in (lambda: api.create_layout_group(g, "Two", ["s2", "s1", "s0"]),
                 lambda: api.create_layout_group(g, " "),
                 lambda: api.create_layout_group(g, "Two", group_id="s2"),
                 lambda: api.create_layout_group(g, "Two", ["nobody"]),
                 lambda: api.create_layout_group(g, "Two", ["one"]),
                 lambda: api.remove_from_layout_group(g, "one", ["s2"]),
                 lambda: api.set_layout_group_parent(g, "one", "one"),
                 lambda: api.rename_layout_group(g, "act", "A")):
        with pytest.raises(LayoutGroupError):
            call()
        assert state(g) == before
    with pytest.raises(LayoutGroupError, match=r"'S1' is already in the layout group 'One' \(and 1 more\)"):
        api.create_layout_group(g, "Two", ["s1", "s0"])
    api.create_layout_group(g, "Two", ["s2"], parent="one", group_id="two")
    assert api.add_to_layout_group(g, "two", ["s1", "s2"], move=True)["moved_from"] == {"s1": "one"}
    assert api.rename_layout_group(g, "two", "2")["name"] == "2"
    assert api.layout_group_of(g, "s1")["id"] == "two" and api.layout_group_of(g, "s3") is None
    with pytest.raises(LayoutGroupError, match="inside itself"):
        api.set_layout_group_parent(g, "one", "two")
    api.dissolve_layout_group(g, "two")                       # as in yEd: they stay in the outer one
    assert shape(g) == {"one": ("One", ["s0", "s2", "s1"], None)}


def test_a_node_that_goes_leaves_its_group_and_the_group_can_stay_empty():
    g = units()
    api.create_layout_group(g, "One", ["s0", "s1"], group_id="one")
    g.remove_node("s0")
    assert shape(g)["one"][1] == ["s1"]
    from s3dgraphy.crdt import apply_ops_to_section, make_op
    section = api.graph_to_emjson(g)
    apply_ops_to_section(section["graph"], [make_op("remove_node", id="s1", ts="2030-01-01T00:00:00Z", author=None)])
    g2, _ = parse_emjson(section)                             # removed in a room: a tombstone
    assert shape(g2) == {"one": ("One", [], None)}


def test_a_gathered_graph_brings_its_groups_and_undo_takes_them_back():
    from s3dgraphy.graph_moves import merge_graphs, undo
    a = parse_emjson(doc([node("a0")], gid="a"))[0]
    b = parse_emjson(doc([node("b0"), node("b1")], gid="b"))[0]
    api.create_layout_group(b, "B", ["b0"], group_id="lb")
    c = Container(graphs={"a": a, "b": b}, active_graph_id="a")
    done = merge_graphs(c, "a", ["b"])
    assert shape(c.graphs["a"]) == {"lb": ("B", ["b0"], None)}
    undo(c, done)
    assert shape(c.graphs["a"]) == {} and shape(c.graphs["b"]) == {"lb": ("B", ["b0"], None)}


# ── reconciling ──────────────────────────────────────────────────────────────

def test_a_group_inside_a_group_gets_a_parent():
    g = nested()
    before = state(g)
    r = api.reconcile(g, [{"key": "group:a", "answer": "layout_group"}, {"key": "group:b", "answer": "layout_group"}])
    assert shape(g) == {"a": ("A", ["s0"], None), "b": ("B", ["s1", "s2"], "a")}
    assert api.layout_groups(g)[0]["description"] == "by hand"
    assert not g.edges and not [n for n in g.nodes if n.node_type == "Group"]
    assert api.to_reconcile(g)["decisions"] == []
    assert [x["id"] for x in r.as_dict()["layout_groups"]] == ["a", "b"]
    assert {o["op"] for o in r.ops()} == {"remove_edge", "remove_node"}
    api.undo_reconcile(g, r)
    assert state(g) == before and g.layout_groups is None


def test_one_at_a_time_from_the_outer_one():
    g = nested()
    with pytest.raises(ReconcileError, match="decide those first, or in the same step"):
        api.reconcile(g, [{"key": "group:b", "answer": "layout_group"}])
    api.reconcile(g, [{"key": "group:a", "answer": "layout_group"}])
    assert shape(g)["a"][1] == ["s0", "b"]                    # still a node, to decide
    mid = state(g)
    r = api.reconcile(g, [{"key": "group:b", "answer": "layout_group"}])
    assert shape(g) == {"a": ("A", ["s0"], None), "b": ("B", ["s1", "s2"], "a")}
    api.undo_reconcile(g, r)
    assert state(g) == mid
    api.reconcile(g, [{"key": "group:b", "answer": "dissolve"}])
    assert shape(g) == {"a": ("A", ["s0"], None)}


def test_a_node_drawn_in_two_groups_is_not_chosen_for():
    g = parse_emjson(doc([node("a", "Group"), node("b", "Group"), node("s0")], [inside("s0", "a"), inside("s0", "b")]))[0]
    before = state(g)
    with pytest.raises(ReconcileError, match="'S0' is already in the layout group"):
        api.reconcile(g, [{"key": f"group:{i}", "answer": "layout_group"} for i in "ab"])
    assert state(g) == before


def test_it_is_an_activity():
    g = units(node("rm", "representation_model"))
    api.create_layout_group(g, "Outer", ["s3"], group_id="o")
    api.create_layout_group(g, "Fall", ["s0", "s1"], parent="o", group_id="f")
    api.create_layout_group(g, "Inner", ["s2"], parent="f", group_id="i")
    before = state(g)
    r = api.layout_group_to_activity(g, "f")
    assert g.find_node_by_id("f").node_type == "ActivityNodeGroup" and g.find_node_by_id("f").name == "Fall"
    assert {(e.edge_source, e.edge_type) for e in g.edges if e.edge_target == "f"} == {
        ("s0", "is_in_activity"), ("s1", "is_in_activity")}
    assert shape(g) == {"o": ("Outer", ["s3", "f"], None), "i": ("Inner", ["s2"], "o")}
    assert len(r.warnings) == 1 and "Inner" in r.warnings[0]
    assert [o["op"] for o in r.ops()] == ["add_node", "add_edge", "add_edge"]
    assert [o["op"] for o in r.inverse_ops()] == ["remove_edge", "remove_edge", "remove_node"]
    api.undo_reconcile(g, r)
    assert state(g) == before
    assert not connection_allowed_by_type("geo_position", "ActivityNodeGroup", "is_in_activity")
    geo = next(n.node_id for n in g.nodes if n.node_type == "geo_position")
    api.add_to_layout_group(g, "f", [geo])
    with pytest.raises(ReconcileError, match="take them out of the group first"):
        api.layout_group_to_activity(g, "f")


# ── nothing computes with it ─────────────────────────────────────────────────

def test_no_export_that_states_something_carries_it(tmp_path):
    from s3dgraphy.exporter.rdf_exporter import RDFExporter

    def rdf(g, path):
        x = RDFExporter(str(path))
        x.export_single_graph(g)
        return x, path.read_text()
    g = units()
    _, without = rdf(g, tmp_path / "a.ttl")
    api.create_layout_group(g, "Zorro", ["s0", "s1"])
    x, with_it = rdf(g, tmp_path / "b.ttl")
    assert "Zorro" not in with_it and len(without.splitlines()) == len(with_it.splitlines())
    assert x.report.as_dict()["by_choice"] == {"layout_groups": 1} and not x.report
    assert "1 layout group (drawing only)" in x.report.sentence()


def test_the_notes_that_do_not_go_out_leave_the_groups_too():
    from s3dgraphy.dissemination import notes_out_of_emjson
    d = doc([node("s0"), node("n", "comment")], layout={"groups": [{"id": "x", "name": "X", "members": ["n", "s0"]}]})
    out, n = notes_out_of_emjson(d)
    assert n == 1 and out["layout"]["groups"][0]["members"] == ["s0"]


# ── GraphML ──────────────────────────────────────────────────────────────────

def drawn():
    g = units(node("ep", "EpochNode", data={"start_time": 0, "end_time": 100, "epoch_level": "phase"}),
              node("s4"), node("s5"))
    g.add_edge("m", "s3", "act", "is_in_activity")
    for i in range(6):
        g.add_edge(f"fe{i}", f"s{i}", "ep", "has_first_epoch")
    api.create_layout_group(g, "Outer", ["s0", "s3"], group_id="o")       # s3 is drawn in the activity
    api.create_layout_group(g, "Inner", ["s1", "s2"], parent="o", group_id="i")
    api.create_layout_group(g, "Empty", group_id="e")
    api.create_layout_group(g, "Act", ["act"], group_id="a")              # an activity in a layout group
    return g


def write(g, path):
    GraphMLExporter(copy.deepcopy(g)).export(str(path))
    return ET.parse(path)


def read(path):
    return GraphMLImporter(str(path)).parse()


def folder(tree, emid):
    return next(n for n in tree.iter(f"{G}node") if n.find(f"{G}data[@key='d7']") is not None
                and n.find(f"{G}data[@key='d7']").text == emid)


def same(a, b):
    return {k: (n, sorted(m), p) for k, (n, m, p) in shape(a).items()} == {
        k: (n, sorted(m), p) for k, (n, m, p) in shape(b).items()}


def test_a_layout_group_goes_through_graphml(tmp_path):
    g = drawn()
    tree = write(g, tmp_path / "a.graphml")
    held = {n.get("id") for n in folder(tree, "o").iter(f"{G}node")}
    assert folder(tree, "s1").get("id") in held and folder(tree, "s3").get("id") not in held
    assert not [n for n in tree.iter(f"{G}node") if (n.findtext(f"{G}data[@key='d7']") or "") == "e"]
    back = read(tmp_path / "a.graphml")
    assert same(back, g)
    assert [e.edge_type for e in back.edges if e.edge_source == "s3" and e.edge_target == "act"] == ["is_in_activity"]
    assert not [n for n in back.nodes if n.node_type == "Group"]
    assert api.to_reconcile(back)["connections"] == 0
    first = {e.edge_source for e in back.edges if e.edge_type == "has_first_epoch"}
    assert {f"s{i}" for i in range(6)} <= first
    write(back, tmp_path / "b.graphml")
    assert same(read(tmp_path / "b.graphml"), g)


def test_what_is_done_in_yed_counts(tmp_path):
    path = tmp_path / "a.graphml"
    tree = write(drawn(), path)
    outer, inner = folder(tree, "o"), folder(tree, "i")
    top = next(n for n in tree.iter(f"{G}graph") if outer in list(n))
    s1, s4 = folder(tree, "s1"), folder(tree, "s4")
    inner.find(f"{G}graph").remove(s1)                         # taken out
    top.append(s1)
    top.remove(s4)                                              # put in
    inner.find(f"{G}graph").append(s4)
    for label in inner.find(f"{G}data[@key='d6']").iter(f"{Y}NodeLabel"):
        label.text = "Renamed"
    tree.write(path)
    assert {k: (n, sorted(m), p) for k, (n, m, p) in shape(read(path)).items()} == {
        "o": ("Outer", ["s0", "s3"], None), "i": ("Renamed", ["s2", "s4"], "o"),
        "e": ("Empty", [], None), "a": ("Act", ["act"], None)}
    for child in list(outer.find(f"{G}graph")):                # ungrouped
        top.append(child)
    top.remove(outer)
    tree.write(path)
    assert "o" not in shape(read(path)) and shape(read(path))["i"][2] is None


def test_without_the_sign_or_with_a_line_it_is_to_reconcile(tmp_path):
    path = tmp_path / "a.graphml"
    tree = write(drawn(), path)
    root = tree.getroot()
    line = ET.SubElement(next(root.iter(f"{G}graph")), f"{G}edge",
                         {"id": "ex", "source": folder(tree, "s5").get("id"), "target": folder(tree, "i").get("id")})
    d = ET.SubElement(line, f"{G}data", {"key": "d10"})
    ET.SubElement(ET.SubElement(d, f"{Y}PolyLineEdge"), f"{Y}LineStyle", {"type": "line"})
    tree.write(path)
    back = read(path)
    assert back.find_node_by_id("i").node_type == "Group" and "i" not in shape(back) and "o" in shape(back)
    assert "group:i" in {x["key"] for x in api.to_reconcile(back)["decisions"]}
    tree = write(drawn(), path)
    graph = tree.getroot().find(f"{G}graph")
    graph.remove(next(x for x in graph.findall(f"{G}data") if x.get("key") == "d_s3d_layout_groups"))
    tree.write(path)
    old = read(path)
    assert shape(old) == {} and {n.node_id for n in old.nodes if n.node_type == "Group"} == {"o", "i", "a"}


def test_the_patcher_signs_the_folder_that_is_there(tmp_path):
    from s3dgraphy.exporter.graphml.graphml_patcher import GraphMLPatcher
    path = tmp_path / "a.graphml"
    tree = write(drawn(), path)
    graph = tree.getroot().find(f"{G}graph")
    graph.remove(next(x for x in graph.findall(f"{G}data") if x.get("key") == "d_s3d_layout_groups"))
    tree.write(path)
    g = read(path)
    api.reconcile(g, [{"key": f"group:{i}", "answer": "layout_group"} for i in "oia"])
    GraphMLPatcher(str(path), g).patch()
    assert same(read(path), g) and set(shape(g)) == {"o", "i", "a"}
    for i in "oia":
        api.dissolve_layout_group(g, i)
    GraphMLPatcher(str(path), g).patch()
    assert "groups" not in path.read_text() or shape(read(path)) == {}
