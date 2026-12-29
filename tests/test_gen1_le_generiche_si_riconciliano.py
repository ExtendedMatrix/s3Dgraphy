"""MICRO-GEN1 (E.D., 28 Dec 2026, 18:25 and 18:47) · a generic connection is an
interpretation that is missing: it is kept, asked once, and reconciled."""
import copy
import json

import pytest

from s3dgraphy import api
from s3dgraphy.container import parse_container
from s3dgraphy.crdt import apply_ops_to_section, live_edges, live_nodes
from s3dgraphy.edges.connection_resolver import connection_allowed_by_type
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.reconcile import LEFT, ROLES, YED_LINE, ReconcileError

GENERIC = "generic_connection"


def node(i, t="US", **k):
    return {"id": i, "node_type": t, "name": i.upper(), **k}


def edge(i, s, t, typ=GENERIC, **k):
    return {"id": i, "edge_type": typ, "source": s, "target": t, **k}


def inside(s, g):
    return edge(f"{s}_grouped_in_{g}", s, g)


def doc(nodes, edges, **k):
    return {"header": {"format": "em.json", "version": "1.1"},
            "graph": {"graph_id": "g", "nodes": nodes, "edges": edges, **k}}


def basilica():
    """Blocks in a box of the drawing, a US drawn as a box, a line to it that
    remembers its type, and a pair the file says nothing about."""
    return doc(
        [node("b", "Group", data={"original_id": "n1"}), node("u", "Group"),
         *(node(f"sf{i}", "SF") for i in range(3)), node("s1"), node("s2"), node("s3"),
         node("act", "ActivityNodeGroup"), node("p", "property"), node("d", "document")],
        [*(inside(f"sf{i}", "b") for i in range(3)), inside("s1", "u"), inside("s2", "u"),
         edge("l1", "s3", "u", attributes={"original_edge_id": "e1", "requested_edge_type": "is_after"}),
         edge("u_is_in_activity_act", "u", "act"),      # the id of the importer says the type
         edge("x1", "s1", "s3", attributes={"original_edge_id": "e2"}),
         edge("x2", "s2", "s3", attributes={"original_edge_id": "e3"}),
         edge("ok", "s1", "s2", "is_after")])


def load(d=None):
    return parse_emjson(d or basilica())


def by_key(graph, **k):
    return {d["key"]: d for d in api.to_reconcile(graph, **k)["decisions"]}


def state(graph):
    return json.dumps(api.graph_to_emjson(graph), sort_keys=True), \
        [n.node_id for n in graph.nodes], [e.edge_id for e in graph.edges]


def types(graph):
    return {e.edge_id: e.edge_type for e in graph.edges}


# ── 1 · the list ─────────────────────────────────────────────────────────────

def test_every_role_has_a_membership_edge_the_datamodel_admits():
    from s3dgraphy.nodes.base_node import Node
    for role, edge_type in ROLES.items():
        assert any(connection_allowed_by_type(t, role, edge_type) for t in Node.node_type_map), role


def test_the_connections_become_few_decisions():
    g, w = load()
    before = state(g)
    found = api.to_reconcile(g)
    assert state(g) == before                                   # it only reads
    assert found["connections"] == 9 and len(found["decisions"]) == 5
    assert [d["kind"] for d in found["decisions"]] == ["group", "group"] + ["connection"] * 3
    ids = [i for d in found["decisions"] for i in d["edges"]]
    assert sorted(ids) == sorted(i for i, t in types(g).items() if t == GENERIC)   # each once

    b = by_key(g)["group:b"]
    assert (b["name"], b["count"], b["members"], b["proposal"]) == ("B", 3, {"SF": 3}, None)
    assert "ParadataNodeGroup" not in {r["role"] for r in b["roles"]}   # no SF is a paradata
    assert {"role": "ActivityNodeGroup", "edge_type": "is_in_activity", "admits": 3} in b["roles"]
    assert "layout_group" in b["answers"] and "role" in b["answers"]
    u = by_key(g)["group:u"]
    assert len(u["lines"]) == 2
    waiting = [d for d in found["decisions"] if d["reason"] == "waits_for_group"]
    assert {d["requested"] for d in waiting} == {"is_after", "is_in_activity"}
    assert all(d["waits_for"] == ["group:u"] and "type" not in d["answers"] for d in waiting)


def test_only_the_admitted_types_and_a_proposal_only_when_unique():
    g, _ = load(doc([node("a"), node("c"), node("d1", "document"), node("p", "property"), node("n", "Node")],
                    [edge("1", "a", "c"), edge("2", "a", "p"), edge("3", "a", "n")]))
    found = {(d["source_type"], d["target_type"]): d for d in api.to_reconcile(g)["decisions"]}
    pair = found["US", "US"]
    assert "is_after" in pair["allowed"] and pair["proposal"] is None
    assert not {"is_bonded_to", "is_physically_equal_to", GENERIC} & set(pair["allowed"])  # old spellings
    assert found["US", "property"]["allowed"] == ["has_property"] == [found["US", "property"]["proposal"]]
    assert found["US", "Node"]["reason"] == "untyped_node" and found["US", "Node"]["allowed"] == []
    assert types(g)["2"] == GENERIC                              # proposed, never applied


def test_a_graph_without_generics_asks_nothing():
    g, w = load(doc([node("a"), node("c"), node("lone", "Group")], [edge("1", "a", "c", "is_after")]))
    assert api.to_reconcile(g) == {"connections": 0, "decisions": [],
                                   "left": {"connections": 0, "decisions": 0}}
    assert not [x for x in w if "to reconcile" in x]


# ── 2 · the reconciliation ───────────────────────────────────────────────────

def test_a_role_is_given_to_the_group_and_its_members_in_one_step():
    g, _ = load()
    before = state(g)
    r = api.reconcile(g, [{"key": "group:b", "answer": "role", "role": "ActivityNodeGroup"}])
    b = g.find_node_by_id("b")
    assert b.node_type == "ActivityNodeGroup" and b.name == "B"
    assert [types(g)[f"sf{i}_is_in_activity_b"] for i in range(3)] == ["is_in_activity"] * 3
    assert r.applied == [{"key": "group:b", "answer": "role", "connections": 3, "role": "ActivityNodeGroup",
                          "edge_type": "is_in_activity", "already_said": 0, "not_admitted": 0}]
    assert before[1] == [n.node_id for n in g.nodes]             # the ids do not change
    api.undo_reconcile(g, r)
    api.undo_reconcile(g, r)
    assert state(g) == before


def test_the_lines_of_a_group_follow_its_role():
    g, _ = load()
    before = state(g)
    r = api.reconcile(g, [{"key": "group:u", "answer": "role", "role": "US"}])
    t = types(g)
    assert t["s1_is_part_of_u"] == t["s2_is_part_of_u"] == "is_part_of"
    assert r.followed == {"is_after": 1, "is_in_activity": 1}
    assert t["s3__is_after__u"] == "is_after" and t["u_is_in_activity_act_2"] == "is_in_activity"
    # the old id stays on the relation taken away: a room keeps it as a tombstone
    line = g.find_edge_by_id("s3__is_after__u")
    assert line.attributes == {"original_edge_id": "e1"}         # nothing of the waiting is left
    assert any("without an epoch" in w for w in r.warnings)
    api.undo_reconcile(g, r)
    assert state(g) == before


def test_a_member_the_role_does_not_admit_stays_and_is_asked_again():
    g, _ = load(doc([node("b", "Group"), node("s"), node("r", "representation_model")],
                    [inside("s", "b"), inside("r", "b")]))
    r = api.reconcile(g, [{"key": "group:b", "answer": "role", "role": "TimeBranchNodeGroup"}])
    assert r.applied[0]["not_admitted"] == 1 and len(r.warnings) == 1
    [again] = api.to_reconcile(g)["decisions"]
    assert (again["requested"], again["reason"]) == ("is_in_timebranch", "refused")


@pytest.mark.parametrize("answer", ["layout_group", "dissolve"])      # MICRO-LAY1
def test_layout_only_states_nothing(answer):
    g, _ = load()
    before = state(g)
    r = api.reconcile(g, [{"key": "group:b", "answer": answer}])
    assert not [e for e in g.edges if "b" in (e.edge_source, e.edge_target)]
    assert g.find_node_by_id("b") is None
    assert [x["id"] for x in api.layout_groups(g)] == (["b"] if answer == "layout_group" else [])
    assert all(g.find_node_by_id(f"sf{i}") for i in range(3))
    assert "group:b" not in by_key(g)
    api.undo_reconcile(g, r)
    assert state(g) == before


def test_a_box_something_speaks_of_does_not_dissolve_in_silence():
    g, _ = load()
    before = state(g)
    dissolve = {"key": "group:u", "answer": "dissolve"}
    with pytest.raises(ReconcileError, match="2 generic_connection"):
        api.reconcile(g, [dissolve])
    assert state(g) == before
    lines = by_key(g)["group:u"]["lines"]
    api.reconcile(g, [dissolve, *({"key": k, "answer": "drop"} for k in lines)])   # any order
    assert g.find_node_by_id("u") is None and g.find_node_by_id("act") is not None


def test_a_type_is_given_to_all_or_to_some():
    g, _ = load()
    [pair] = [d for d in by_key(g).values() if d["reason"] == "not_said"]
    assert pair["edges"] == ["x1", "x2"]
    r = api.reconcile(g, [{"key": pair["key"], "answer": "type", "edge_type": "overlies", "edges": ["x1"]}])
    assert types(g)["s1__overlies__s3"] == "overlies" and types(g)["x2"] == GENERIC
    api.reconcile(g, [{"key": pair["key"], "answer": "type", "edge_type": "is_overlain_by"}])  # the reverse too
    assert types(g)["s2__is_overlain_by__s3"] == "is_overlain_by"
    assert r.applied[0]["connections"] == 1


def test_a_relation_already_said_is_not_said_twice():
    g, _ = load(doc([node("a"), node("c")], [edge("1", "a", "c"), edge("2", "a", "c", "is_after")]))
    [d] = by_key(g).values()
    r = api.reconcile(g, [{"key": d["key"], "answer": "type", "edge_type": "is_after"}])
    assert types(g) == {"2": "is_after"} and r.applied[0]["already_said"] == 1


def test_all_holds_or_nothing_changes():
    g, _ = load()
    before = state(g)
    [pair] = [d["key"] for d in by_key(g).values() if d["reason"] == "not_said"]
    good = {"key": "group:b", "answer": "role", "role": "ActivityNodeGroup"}
    for bad, said in [
            ({"key": pair, "answer": "type", "edge_type": "has_author"}, "do not admit 'has_author'"),
            ({"key": pair, "answer": "type", "edge_type": GENERIC}, "do not admit"),
            ({"key": pair, "answer": "role", "role": "US"}, "the answer is one of"),
            ({"key": pair, "answer": "drop", "edges": ["ok"]}, "not of this decision"),
            ({"key": "group:zz", "answer": "leave"}, "no decision"),
            ({"key": "group:u", "answer": "role", "role": "ParadataNodeGroup"}, "the rules admit"),
            ({"key": "group:u", "answer": "role", "role": "LocationNodeGroup"}, "needs its kind"),
            ({"key": "group:u", "answer": "layout_only"}, "the answer is one of"),
            (good, "answered twice")]:
        with pytest.raises(ReconcileError, match=said):
            api.reconcile(g, [good, bad])
        assert state(g) == before
    api.reconcile(g, [{"key": "group:u", "answer": "role", "role": "LocationNodeGroup", "kind": "study"}])
    assert g.find_node_by_id("u").kind == "study"


def test_left_as_it_is_is_remembered_and_can_be_asked_again():
    g, _ = load()
    before = state(g)
    [pair] = [d["key"] for d in by_key(g).values() if d["reason"] == "not_said"]
    r = api.reconcile(g, [{"key": "group:b", "answer": "leave"}, {"key": pair, "answer": "leave"}])
    assert g.data[LEFT] == {"groups": ["b"], "edges": ["x1", "x2"]}
    assert not (r.nodes or r.edges)
    d = api.graph_to_emjson(g)
    assert all(LEFT not in (x.get("data") or x.get("attributes") or {})
               for x in d["graph"]["nodes"] + d["graph"]["edges"])
    g2, w = parse_emjson(json.loads(json.dumps(d)))              # in the file, and read back
    assert {"group:b", pair}.isdisjoint(by_key(g2))
    assert api.to_reconcile(g2)["left"] == {"connections": 5, "decisions": 2}
    assert [x for x in w if "to reconcile" in x] == ["4 connections to reconcile, 3 decisions"]
    again = [d for d in api.to_reconcile(g2, include_left=True)["decisions"] if d["left"]]
    api.reconcile(g2, [{"key": d["key"], "answer": "ask"} for d in again])
    assert LEFT not in g2.data and "group:b" in by_key(g2)
    api.undo_reconcile(g, r)
    assert state(g) == before


def test_the_same_step_in_a_room_and_back():
    d = basilica()
    g, _ = load(copy.deepcopy(d))
    section = copy.deepcopy(d["graph"])
    lines = by_key(g)["group:u"]["lines"]
    r = api.reconcile(g, [{"key": "group:b", "answer": "role", "role": "ActivityNodeGroup"},
                          {"key": "group:u", "answer": "dissolve"},
                          *({"key": k, "answer": "drop"} for k in lines)])

    def seen():
        return ({n["id"]: n["node_type"] for n in live_nodes(section)},
                {(e["source"], e["edge_type"], e["target"]) for e in live_edges(section)})

    def mine():
        return ({n.node_id: n.node_type for n in g.nodes if n.node_type != "geo_position"},
                {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges})

    start = seen()
    apply_ops_to_section(section, r.ops(ts="2026-12-29T10:00:00.000Z", author="a"))
    assert seen() == mine()
    api.undo_reconcile(g, r)
    apply_ops_to_section(section, r.inverse_ops(ts="2026-12-29T10:00:05.000Z", author="a"))
    assert seen() == mine() == start


# ── 3 and 4 · GraphML ────────────────────────────────────────────────────────

def yed(body, keys=""):
    return ('<?xml version="1.0" encoding="UTF-8"?><graphml xmlns="http://graphml.graphdrawing.org/xmlns" '
            'xmlns:y="http://www.yworks.com/xml/graphml">'
            '<key for="node" id="d6" yfiles.type="nodegraphics"/>'
            '<key for="edge" id="d10" yfiles.type="edgegraphics"/>'
            f'{keys}<graph id="G" edgedefault="directed">{body}</graph></graphml>')


def unit(i, name, y=0):
    return (f'<node id="{i}"><data key="d6"><y:ShapeNode><y:Geometry x="0" y="{y}" width="90" height="30"/>'
            '<y:Fill color="#FFFFFF"/><y:BorderStyle color="#9B3333" type="line" width="4.0"/>'
            f'<y:NodeLabel>{name}</y:NodeLabel><y:Shape type="rectangle"/></y:ShapeNode></data></node>')


def line(i, s, t, style, arrow="standard", label="", more=""):
    label = f"<y:EdgeLabel>{label}</y:EdgeLabel>" if label else ""
    return (f'<edge id="{i}" source="{s}" target="{t}"><data key="d10"><y:PolyLineEdge>'
            f'<y:LineStyle color="#FF0000" type="{style}" width="3.0"/><y:Arrows source="none" target="{arrow}"/>'
            f'{label}<y:BendStyle smoothed="false"/></y:PolyLineEdge></data>{more}</edge>')


def box(i, name, *inner):
    return (f'<node id="{i}" yfiles.foldertype="group"><data key="d6"><y:ProxyAutoBoundsNode><y:Realizers active="0">'
            f'<y:GroupNode><y:Geometry x="0" y="0" width="300" height="300"/>'
            f'<y:NodeLabel backgroundColor="#EBEBEB">{name}</y:NodeLabel></y:GroupNode></y:Realizers>'
            f'</y:ProxyAutoBoundsNode></data><graph id="{i}:">{"".join(inner)}</graph></node>')


def sheet():
    return yed(unit("n0", "US1") + unit("n1", "US2", 100) + unit("n2", "US3", 200)
               + box("n3", "BLOCCHI", unit("n3::n0", "US8", 300), unit("n3::n1", "US9", 400))
               + line("e0", "n0", "n1", "dashed_spaced", "none", "copia di")
               + line("e1", "n1", "n2", "line"))


def read(xml):
    g, w = api.graphml_to_graph(xml)
    return g, w, {n.name: n.node_id for n in g.nodes}


def test_the_importer_keeps_what_yed_said_of_a_line_it_cannot_read():
    g, w, ids = read(sheet())
    [generic] = [e for e in g.edges if e.edge_type == GENERIC and "original_edge_id" in e.attributes]
    assert generic.attributes[YED_LINE] == {"type": "dashed_spaced", "width": "3.0", "color": "#FF0000",
                                            "arrows": ["none", "none"], "label": "copia di"}
    assert not [e for e in g.edges if e.edge_type != GENERIC and YED_LINE in e.attributes]
    [d] = [d for d in api.to_reconcile(g)["decisions"] if d["kind"] == "connection"]
    assert d["reason"] == "unknown_line" and d["labels"] == {"copia di": 1}
    assert d["line"] == {"type": "dashed_spaced", "arrows": ["none", "none"]}
    # one sentence, not one per edge and per group; the record of the group stays
    assert [x for x in w if "reconcile" in x or "generic" in x or "no EM role" in x] \
        == ["3 connections to reconcile, 2 decisions"]
    assert [r["node_id"] for r in g.warning_records if r["kind"] == "unclassified_group"] == [ids["BLOCCHI"]]


def test_a_generic_goes_to_graphml_and_comes_back_generic():
    g, _, _ = read(sheet())
    xml, report = api.graph_to_graphml_with_report(g)
    assert 'type="dashed_spaced"' in xml and "copia di</" in xml and 'attr.name="_s3d_generic"' in xml
    assert GENERIC not in report.sentence() and "Group" not in report.sentence()
    g2, _, _ = read(xml)

    def generics(graph):
        return {e.edge_id: (e.edge_source, e.edge_target, e.attributes.get(YED_LINE))
                for e in graph.edges if e.edge_type == GENERIC}
    assert generics(g2) == generics(g) and len(generics(g)) == 3
    assert api.to_reconcile(g2) == api.to_reconcile(g)
    assert "simple_swimlane" not in {n.node_id for n in g2.nodes}  # our sheet is not a group
    g3, _, _ = read(api.graph_to_graphml(g2))                    # and once more
    assert generics(g3) == generics(g)


def test_a_plain_generic_never_becomes_is_after():
    g, _ = load(doc([node("a"), node("c"), node("z"), node("n", "Node")],
                    [edge("1", "a", "c"), edge("2", "a", "z", attributes={"requested_edge_type": "has_author"}),
                     edge("3", "a", "n")]))
    api.reconcile(g, [{"key": next(k for k, d in by_key(g).items() if d["edges"] == ["1"]), "answer": "leave"}])
    g2, _, _ = read(api.graph_to_graphml(g))
    back = {e.edge_id: e for e in g2.edges}
    assert [back[i].edge_type for i in "123"] == [GENERIC] * 3
    assert back["2"].attributes["requested_edge_type"] == "has_author"
    assert YED_LINE not in back["1"].attributes                  # nobody drew it in yEd
    assert g2.data[LEFT] == {"edges": ["1"]}


def test_a_line_drawn_again_in_yed_counts():
    g, _ = load(doc([node("a"), node("c")], [edge("1", "a", "c")]))
    xml = api.graph_to_graphml(g)
    assert xml.count('type="line" width="1.0"/>') == 1
    g2, _, _ = read(xml.replace('type="line" width="1.0"/>', 'type="double_line" width="1.0"/>'))
    assert types(g2)["1"] == "has_same_time"


def test_a_file_without_the_sign_is_read_as_always():
    g, _, ids = read(yed(unit("n0", "US1") + unit("n1", "US2", 100) + line("e0", "n0", "n1", "line")))
    assert [e.edge_type for e in g.edges if e.edge_source == ids["US1"] and e.edge_target == ids["US2"]] == ["is_after"]
    assert "_s3d_generic" not in api.graph_to_graphml(g)         # nothing to say, no key


def test_the_patcher_signs_too(tmp_path):
    from s3dgraphy.exporter.graphml.graphml_patcher import GraphMLPatcher
    p = tmp_path / "a.graphml"
    p.write_text(yed(unit("n0", "US1") + unit("n1", "US2", 100)), encoding="utf-8")
    g, _, ids = read(p.read_text(encoding="utf-8"))
    g.add_edge("mine", ids["US1"], ids["US2"], GENERIC)
    GraphMLPatcher(str(p), g).patch()
    g2, _, _ = read(p.read_text(encoding="utf-8"))
    assert types(g2)["mine"] == GENERIC


# ── 5 · one sentence at the opening ──────────────────────────────────────────

def test_one_sentence_for_the_whole_file():
    d = basilica()["graph"]
    both = {"header": {"format": "em.json", "version": "1.1"}, "active_graph_id": "g",
            "graphs": {"g": d, "h": {**copy.deepcopy(d), "graph_id": "h"}}}
    _c, w = parse_container(both)
    assert [x for x in w if "reconcile" in x] == ["18 connections to reconcile, 10 decisions"]
    for one in (basilica(), {**both, "graphs": {"g": d}}):
        _c, w = parse_container(one)
        assert [x for x in w if "reconcile" in x] == ["9 connections to reconcile, 5 decisions"]


def test_a_second_node_with_the_same_id_says_the_file_is_damaged():
    _g, w = load(doc([node("a"), node("a", "SF"), node("c")],
                     [edge("1", "a", "c", "is_after"), edge("1", "c", "a", "cuts")]))
    assert len([x for x in w if "set aside" in x and "the file is damaged" in x]) == 2


def test_the_graphml_keeps_a_record_for_every_refused_connection():
    """The sentence is one; whoever selects the element still has its record."""
    from s3dgraphy.edges.connection_resolver import state_warning_records
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    g = Graph("records")
    for i in ("u1", "u2"):
        g.add_node(StratigraphicUnit(i, "US" + i[1]))
    g.add_edge("e1", "u1", "u2", "generic_connection")
    back, said = api.graphml_to_graph(api.graph_to_graphml(g))
    want = [r["message"] for r in state_warning_records(back) if r["kind"] == "degraded_edge"]
    assert len(want) == 1
    assert [r["message"] for r in back.warning_records if r["kind"] == "degraded_edge"] == want
    assert not set(want) & set(said)
