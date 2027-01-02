"""MICRO-GN1 · the name of a graph reaches everybody in the room.

Before: the name lived in the header of the section, which no operation can
address. Now it is the name of the graph node, and the header is its mirror."""
import copy
import itertools
import json
from pathlib import Path

import pytest

from s3dgraphy import api, crdt
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.graph_node import GraphNode

ROOT = "g_graphroot"
ANNA, BRUNO = "0000-0001-0000-0001", "0000-0001-0000-0002"


def section(name="Basilica", root=None, gid="g"):
    nodes = [{"id": "US1", "node_type": "US", "name": "US1", "description": "", "data": {}}]
    if root is not None:
        nodes.append({"id": f"{gid}_graphroot", "node_type": "graph", "name": root,
                      "description": "", "data": {}})
    out = {"graph_id": gid, "nodes": nodes, "edges": []}
    if name:
        out["name"] = name
    return out


def doc(sec):
    return {"header": {"format": "em.json", "version": "1.1"}, "graph": sec}


def send(sec, ops):
    return [api.apply_op(sec, copy.deepcopy(op)) for op in ops]


def node_name(sec, nid=ROOT):
    return next(n["name"] for n in sec["nodes"] if n["id"] == nid)


# ── 1 · the defect ───────────────────────────────────────────────────────────

def test_two_copies_one_renames_and_the_other_sees_it():
    """Red before: the only thing that travels is the operation on the node,
    and the header of the other copy stayed «Basilica»."""
    other = section(root="Graph")
    op = crdt.make_op("update_field", node_id=ROOT, field="name", value="Basilica Iulia",
                      ts="2027-01-02T06:00:00.000Z", author=ANNA)
    assert api.apply_op(other, op)["applied"]
    graph, _ = api.load_emjson(doc(other))
    assert other["name"] == "Basilica Iulia"
    assert graph.name == {"default": "Basilica Iulia"}


@pytest.mark.parametrize("root", [None, "Graph", "Basilica"])
def test_the_rename_arrives_with_or_without_a_graph_node(root):
    mine, other = section(root=root), section(root=root)
    done = api.set_graph_name(mine, "Basilica Iulia", author=ANNA)
    assert done["before"] == "Basilica" and done["changed"]
    assert [o["op"] for o in done["ops"]] == (["add_node"] if root is None else []) + ["update_field"]
    assert all(r["applied"] for r in send(other, done["ops"]))
    for sec in (mine, other):
        assert api.graph_name(sec) == sec["name"] == node_name(sec) == "Basilica Iulia"
    assert mine == other
    assert all(crdt.validate_op(o) is None for o in done["ops"])


def test_a_graph_in_memory_renames_and_gives_the_operations():
    graph, _ = api.load_emjson(doc(section()))
    done = api.set_graph_name(graph, "Basilica Iulia", author=ANNA)
    room = section()
    send(room, done["ops"])
    out = api.graph_to_emjson(graph)["graph"]
    assert out["name"] == node_name(out) == room["name"] == "Basilica Iulia"
    written = lambda s: next(n for n in s["nodes"] if n["id"] == ROOT)["data"]
    assert written(out)["field_clocks"] == written(room)["field_clocks"]
    assert written(room)["created_by"] == ANNA


# ── 3 · the two directions ───────────────────────────────────────────────────

def test_assigning_graph_name_changes_the_node():
    graph, _ = api.load_emjson(doc(section(root="Graph")))
    graph.name = {"default": "Foro"}
    assert graph.find_node_by_id(ROOT).name == "Foro"
    assert "field_clocks" not in (graph.find_node_by_id(ROOT).data or {})
    api.set_graph_name(graph, "Foro di Cesare", author=ANNA)
    graph.name = "Foro di Augusto"
    assert graph.find_node_by_id(ROOT).name == api.graph_name(graph) == "Foro di Augusto"


def test_writing_the_node_changes_graph_name():
    graph, _ = api.load_emjson(doc(section(root="Graph")))
    api.set_field(graph.find_node_by_id(ROOT), "name", "Foro", author=ANNA)
    assert graph.name == {"default": "Foro"}
    assert api.graph_to_emjson(graph)["graph"]["name"] == "Foro"


def test_a_plain_graph_keeps_the_name_it_was_given():
    assert Graph("g", name="x").name == "x" and Graph("g").name == {}
    both = {"it": "Foro", "en": "Forum"}
    assert Graph("g", name=both).name is both


# ── 2 · which name answers at the opening ────────────────────────────────────

def test_the_name_of_birth_of_the_node_never_covers_the_header():
    for root in ("Graph", "{}", "Proposition set", "Saggio B"):
        graph, warnings = api.load_emjson(doc(section(root=root)))
        assert api.graph_name(graph) == "Basilica", root
        assert not [w for w in warnings if "two names" in w]


def test_without_a_header_the_node_answers_unless_it_is_a_placeholder():
    assert api.graph_name(section(name=None, root="Saggio B")) == "Saggio B"
    for root in ("Graph", "{}", "Proposition set", ""):
        assert api.graph_name(section(name=None, root=root)) == ""


def test_a_header_left_behind_is_said_and_the_node_wins():
    sec = section(root="Graph")
    api.set_graph_name(sec, "Basilica Iulia", author=ANNA)
    sec["name"] = "Basilica"                    # an older program took the operation
    graph, warnings = api.load_emjson(doc(sec))
    assert api.graph_name(graph) == "Basilica Iulia"
    said = [w for w in warnings if "two names" in w]
    assert len(said) == 1 and "«Basilica Iulia»" in said[0] and "«Basilica»" in said[0]


# ── 4 · the file ─────────────────────────────────────────────────────────────

def test_the_file_has_the_same_name_twice_and_reopens_the_same():
    graph, _ = api.load_emjson(doc(section()))
    api.set_graph_name(graph, "Foro", author=ANNA)
    once = api.graph_to_emjson(graph)
    again, warnings = api.load_emjson(json.loads(json.dumps(once)))
    assert api.graph_to_emjson(again)["graph"] == once["graph"]
    assert not [w for w in warnings if "two names" in w]


def test_opening_a_file_renames_nothing():
    sec = section(root="Graph")
    graph, _ = api.load_emjson(doc(copy.deepcopy(sec)))
    out = api.graph_to_emjson(graph)["graph"]
    assert out["name"] == "Basilica" and node_name(out) == "Graph"


def test_compaction_keeps_the_name():
    sec = section(root="Graph")
    api.set_graph_name(sec, "Foro", at="2027-01-02T06:00:00.000Z", author=ANNA)
    sec["name"] = "Basilica"
    crdt.compact_section(sec, crdt.Clock("2027-01-03T00:00:00.000Z"))
    assert api.graph_name(sec) == sec["name"] == "Foro"


# ── 5 · undo, and two at once ────────────────────────────────────────────────

@pytest.mark.parametrize("name,root", [("Basilica", None), ("Basilica", "Graph"), (None, None), (None, "Graph")])
def test_undo_gives_everybody_the_name_of_before(name, root):
    mine, other = section(name, root), section(name, root)
    done = api.set_graph_name(mine, "Foro", author=ANNA)
    undo = api.set_graph_name(mine, done["before"], author=ANNA)
    send(other, done["ops"] + undo["ops"])
    for sec in (mine, other):
        assert api.graph_name(sec) == (name or "")
        assert sec.get("name") == name
    assert mine == other


def test_two_renames_at_once_settle_the_same_in_every_order():
    """With the graph node made by both, and by a third who was not naming."""
    a, b = section(), section()
    ops = (api.set_graph_name(a, "Foro", author=ANNA, at="2027-01-02T06:00:00.000Z")["ops"]
           + api.set_graph_name(b, "Terme", author=BRUNO, at="2027-01-02T06:00:01.000Z")["ops"]
           + [crdt.make_op("add_node", id=ROOT, ts="2027-01-02T06:00:02.000Z", author=BRUNO,
                           node={"id": ROOT, "node_type": "graph", "name": "Graph", "data": {"language": "it"}})])
    seen = set()
    for order in itertools.permutations(range(len(ops))):
        # a field cannot arrive before its node
        if min(order.index(i) for i in (0, 2, 4)) > min(order.index(i) for i in (1, 3)):
            continue
        sec = section()
        send(sec, [ops[i] for i in order])
        seen.add((sec["name"], node_name(sec)))
    assert seen == {("Terme", "Terme")}


def test_same_instant_same_rule_as_any_field():
    t = "2027-01-02T06:00:00.000Z"
    ops = [crdt.make_op("update_field", node_id=ROOT, field="name", value=v, ts=t, author=w)
           for v, w in (("Foro", BRUNO), ("Terme", ANNA))]
    for order in (ops, ops[::-1]):
        sec = section(root="Graph")
        send(sec, order)
        assert sec["name"] == "Terme"          # tie-author: the smaller one


def test_two_graph_nodes_made_apart_still_give_one_name():
    ops = [crdt.make_op("add_node", id=i, ts=t, author=ANNA, node={
               "id": i, "node_type": "graph", "name": n, "data": {"field_clocks": {"name": {"ts": t, "by": ANNA}}}})
           for i, n, t in (("x", "Foro", "2027-01-02T06:00:00.000Z"), ("y", "Terme", "2027-01-02T06:00:01.000Z"))]
    for order in (ops, ops[::-1]):
        sec = section()
        send(sec, order)
        assert sec["name"] == api.graph_name(sec) == "Terme"


def test_a_stale_rename_does_not_move_the_header():
    sec = section(root="Graph")
    api.set_graph_name(sec, "Foro", at="2027-01-02T06:00:01.000Z")
    late = crdt.make_op("update_field", node_id=ROOT, field="name", value="Terme", ts="2027-01-02T06:00:00.000Z")
    assert api.apply_op(sec, late)["reason"] == "stale"
    assert sec["name"] == "Foro"
    assert api.set_graph_name(sec, "Terme", at="2027-01-02T06:00:00.000Z")["changed"] is False


def test_the_report_says_what_the_graph_was_called():
    sec = section(root="Graph")
    op = crdt.make_op("update_field", node_id=ROOT, field="name", value="Foro", ts="2027-01-02T06:00:00.000Z")
    assert api.apply_op(sec, op)["fields"][0]["loser_value"] == "Basilica"


# ── 6 · more graphs in one file ──────────────────────────────────────────────

def test_each_graph_follows_its_own_name():
    from s3dgraphy.container import build_container, parse_container
    file = {"header": {"format": "em.json", "version": "1.1"},
            "graphs": {"a": section("Saggio A", "Graph", "a"), "b": section("Saggio B", None, "b")}}
    container, _ = parse_container(copy.deepcopy(file))
    done = api.set_graph_name(container.graphs["b"], "Saggio Beta", author=ANNA)
    out = build_container(container)["graphs"]
    assert (out["a"]["name"], out["b"]["name"]) == ("Saggio A", "Saggio Beta")
    send(file["graphs"]["b"], done["ops"])
    assert (file["graphs"]["a"]["name"], file["graphs"]["b"]["name"]) == ("Saggio A", "Saggio Beta")
    merged, _ = api.merge_graphs(container)
    assert merged.name == "merged view"


def test_merging_two_copies_of_a_file_keeps_the_written_name():
    from s3dgraphy.container import merge_graph_into
    def copy_of(name=None):
        g, _ = api.load_emjson(doc(section(root="Graph")))
        if name:
            api.set_graph_name(g, name, author=ANNA)
        return g
    for mine, theirs in ((copy_of("Foro"), copy_of()), (copy_of(), copy_of("Foro"))):
        merge_graph_into(mine, theirs)
        assert api.graph_name(mine) == "Foro"
    a, b = copy_of(), copy_of()
    b.name = "Terme"
    b.find_node_by_id(ROOT).name = "Graph"
    report = merge_graph_into(a, b)
    assert api.graph_name(a) == "Basilica"
    assert any("Terme" in w and "Basilica" in w for w in report.warnings)


# ── 7 · the graph_id is an address ───────────────────────────────────────────

@pytest.mark.parametrize("field,extra", [("graph_id", {"value": "h"}), ("data.graph_id", {"value": "h"}),
                                         ("graph_id", {"remove": True})])
def test_an_operation_cannot_change_the_graph_id(field, extra):
    sec = section(root="Graph")
    before = copy.deepcopy(sec)
    out = api.apply_op(sec, {"op": "update_field", "node_id": ROOT, "field": field,
                             "ts": "2027-01-02T06:00:00.000Z", **extra})
    assert out["applied"] is False and out["code"] == crdt.GRAPH_ID_FIXED == "graph_id_fixed"
    assert "graph_id" in out["reason"] and crdt.refusal_is_news(out["reason"])
    assert sec == before


def test_other_answers_carry_no_code_and_other_nodes_keep_their_data():
    sec = section(root="Graph")
    op = {"op": "update_field", "node_id": "US1", "field": "data.graph_id", "value": "h",
          "ts": "2027-01-02T06:00:00.000Z"}
    out = api.apply_op(sec, op)
    assert out["applied"] and "code" not in out


# ── the other writers ────────────────────────────────────────────────────────

def test_the_manager_and_the_study_use_the_one_name():
    from s3dgraphy.multigraph.multigraph import MultiGraphManager
    m = MultiGraphManager()
    m.graphs["g"] = Graph("g", name="Basilica")
    m.update_graph_metadata("g", new_name="Foro")
    assert m.graphs["g"].name == "Foro" and m.graphs["g"].find_node_by_id(ROOT).name == "Foro"
    for name, expected in ((None, "Proposition set"), ({"default": "Foro"}, "Foro")):
        g = Graph("g", name=name)
        api.declare_hdto(g, study={"name": "S"})
        assert [n.name for n in g.nodes if isinstance(n, GraphNode)] == [expected]


def test_the_name_goes_to_rdf_and_back():
    pytest.importorskip("rdflib")
    from s3dgraphy.container import container_of
    graph, _ = api.load_emjson(doc(section()))
    api.set_graph_name(graph, "Foro", author=ANNA)
    import tempfile, pathlib
    ttl = pathlib.Path(tempfile.mkdtemp()) / "g.ttl"
    api.container_to_ttl(container_of(graph), str(ttl))
    back = api.ttl_to_container(str(ttl))
    back = back[0] if isinstance(back, tuple) else back
    assert api.graph_name(next(iter(back.graphs.values()))) == "Foro"


# ── the cases a twin in another language answers the same ────────────────────

CASES = json.loads((Path(__file__).parent / "fixtures" / "graph-name-parity.json")
                   .read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_parity(case):
    sec = copy.deepcopy(case["section"])
    results = send(sec, case["ops"])
    assert [r["applied"] for r in results] == case["applied"]
    assert [r.get("code") for r in results] == case["codes"]
    assert api.graph_name(sec) == case["graph_name"] and sec == case["after"]
