"""MICRO-PT74 — «Riunisci» keeps the study of the graph that goes.

E.D., 19 Dec 2026 (decision 1 on the PT56/PT57 reports): the StudyNode of the
sub-study that disappears SURVIVES in the receiving graph as a specific study
— the role the datamodel already has for a study inside another (held without
``hdto_role``, tied by ``includes_study``), with its HDT-O edges towards what
it studied (``studied_specifically``, HP26); the graph node and the geo
position stay in ``dropped_frame``. «Annulla» puts everything back.

The fixture is PT56's «Basilica Iulia piccola».
"""

from __future__ import annotations

from s3dgraphy import graph_moves, substudies
from s3dgraphy.container import (Container, build_container,
                                 load_container_file, save_container_file)
from s3dgraphy.graph import Graph
from s3dgraphy.hdto import declare_hdto, read_hdto
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

from tests.test_pt56_sottostudi_grafi_paralleli import (TS1, TS2, _apply, _live,
                                                        _snapshot,
                                                        basilica_iulia_piccola)


def _study_of(c, gid):
    return read_hdto(c.graphs[gid])["study"]["id"]


def _edges(graph, etype):
    return sorted((e.edge_source, e.edge_target) for e in graph.edges
                  if e.edge_type == etype)


def test_merge_keeps_the_substudy_as_a_specific_study():
    c = basilica_iulia_piccola()
    main = substudies.main_study(c).node_id
    sub = _study_of(c, "blocco_B3")
    b3_frame = {n.node_id for n in c.graphs["blocco_B3"].nodes
                if n.node_type in ("graph", "geo_position")}
    res = graph_moves.merge_graphs(c, "monumento", ["blocco_B3"])
    mon = c.graphs["monumento"]
    assert "blocco_B3" not in c.graphs
    # the study survives, the same id, without a role: the monument's study
    # is still the monument's
    kept = mon.find_node_by_id(sub)
    assert kept is not None and kept.name == "Blocco 3 — studio"
    assert "hdto_role" not in (kept.data or {})
    assert read_hdto(mon)["study"]["id"] == main
    assert res.kept_studies == [sub]
    assert res.as_dict()["kept_studies"] == [sub]
    # tied to the main study (crm:P9), and towards what it studied (HP26)
    assert (main, sub) in _edges(mon, "includes_study")
    assert _edges(mon, "studied_specifically") == [(sub, "B3"), (sub, "B3_inc")]
    for e in mon.edges:
        if e.edge_source == sub:
            assert mon.validate_connection(
                "study", mon.find_node_by_id(e.edge_target).node_type, e.edge_type)
    # the graph node and the geo position stay in the account, as before;
    # the sub-study does not, nor the main held by reference
    assert set(res.dropped_frame) == b3_frame
    # the study tree: the monument is still the main, B3 has gone
    roles = {g["graph_id"]: g["role"] for g in substudies.study_tree(c)["graphs"]}
    assert roles == {"monumento": "main", "blocco_B2": "sub"}


def test_merge_and_undo_put_everything_back():
    c = basilica_iulia_piccola()
    before = _snapshot(c)
    sub = _study_of(c, "blocco_B3")
    res = graph_moves.merge_graphs(c, "monumento", ["blocco_B3"])
    graph_moves.undo(c, res)
    assert _snapshot(c) == before
    # the study is the sub-study of its graph again, with its role
    assert _study_of(c, "blocco_B3") == sub
    assert c.graphs["monumento"].find_node_by_id(sub) is None
    roles = {g["graph_id"]: g["role"] for g in substudies.study_tree(c)["graphs"]}
    assert roles["blocco_B3"] == "sub"
    graph_moves.undo(c, res)                   # twice is once
    assert _snapshot(c) == before


def test_merge_into_a_substudy_keeps_the_tie_to_the_main():
    c = basilica_iulia_piccola()
    before = _snapshot(c)
    main = substudies.main_study(c).node_id
    sub3 = _study_of(c, "blocco_B3")
    res = graph_moves.merge_graphs(c, "blocco_B2", ["blocco_B3"])
    b2 = c.graphs["blocco_B2"]
    assert read_hdto(b2)["study"]["name"] == "Blocco 2 — studio"
    assert (main, sub3) in _edges(b2, "includes_study")
    assert (sub3, "B3") in _edges(b2, "studied_specifically")
    graph_moves.undo(c, res)
    assert _snapshot(c) == before


def test_a_study_tied_to_no_main_is_tied_to_the_receiving_study():
    """A file before PT56: one study per graph, no main one."""
    g1, g2 = Graph("saggio_1", name="Saggio 1"), Graph("saggio_2", name="Saggio 2")
    g1.add_node(StratigraphicUnit("US1", "US 1"))
    g2.add_node(StratigraphicUnit("US9", "US 9"))
    declare_hdto(g1, study="Saggio 1")
    declare_hdto(g2, study="Saggio 2")
    c = Container(graphs={"saggio_1": g1, "saggio_2": g2},
                  active_graph_id="saggio_1")
    before = _snapshot(c)
    s1, s2 = _study_of(c, "saggio_1"), _study_of(c, "saggio_2")
    res = graph_moves.merge_graphs(c, "saggio_1", ["saggio_2"])
    assert res.kept_studies == [s2]
    assert (s1, s2) in _edges(g1, "includes_study")
    assert (s2, "US9") in _edges(g1, "studied_specifically")
    assert read_hdto(g1)["study"]["id"] == s1
    graph_moves.undo(c, res)
    assert _snapshot(c) == before


def test_the_kept_study_survives_the_file(tmp_path):
    c = basilica_iulia_piccola()
    sub = _study_of(c, "blocco_B3")
    graph_moves.merge_graphs(c, "monumento", ["blocco_B3"])
    path = save_container_file(c, str(tmp_path / "bi.em.json"))
    back, _ = load_container_file(path)
    mon = back.graphs["monumento"]
    kept = mon.find_node_by_id(sub)
    assert kept is not None and not (kept.data or {}).get("hdto_role")
    assert read_hdto(mon)["study"]["id"] == substudies.main_study(back).node_id
    assert (sub, "B3") in _edges(mon, "studied_specifically")


def test_merge_as_crdt_operations_forth_and_back():
    c = basilica_iulia_piccola()
    doc = build_container(c)
    start = {gid: _live(doc, gid) for gid in ("monumento", "blocco_B3", "shelf")}
    res = graph_moves.merge_graphs(c, "monumento", ["blocco_B3"])
    _apply(doc, res.ops(ts=TS1), res.links_after)
    want = build_container(c)
    for gid in ("monumento", "shelf"):
        assert _live(doc, gid) == _live(want, gid), gid
    _apply(doc, res.inverse_ops(ts=TS2), res.links_before)
    for gid in ("monumento", "blocco_B3", "shelf"):
        assert _live(doc, gid) == start[gid], gid
