"""MICRO-PT76 — the Study setup lists, under each graph, its specific studies.

E.D., 19 Dec 2026 (question 2 of the PT74 report): after «Riunisci» the study
of a gathered block lives on in the receiving graph as a SPECIFIC study (no
``hdto_role``, tied by ``includes_study``, HP26 towards what it studied).
``study_tree`` now lists it under its graph (``specific``), with its title,
read from the edges only. The fixture is PT56's «Basilica Iulia piccola».
"""

from __future__ import annotations

from s3dgraphy import api, graph_moves, substudies
import json

from s3dgraphy.container import build_container, parse_container
from s3dgraphy.hdto import read_hdto
from s3dgraphy.nodes.study_node import StudyNode

from tests.test_pt56_sottostudi_grafi_paralleli import basilica_iulia_piccola


def _row(tree, gid):
    return next(g for g in tree["graphs"] if g["graph_id"] == gid)


def test_before_any_gathering_no_graph_has_specific_studies():
    c = basilica_iulia_piccola()
    tree = substudies.study_tree(c)
    # the main study held by reference in a block's graph is NOT a specific
    # study of that graph, nor is the graph's own study
    assert all(g["specific"] == [] for g in tree["graphs"])


def test_after_gathering_the_kept_study_is_listed_under_its_graph():
    c = basilica_iulia_piccola()
    main = substudies.main_study(c).node_id
    sub = read_hdto(c.graphs["blocco_B3"])["study"]["id"]
    graph_moves.merge_graphs(c, "monumento", ["blocco_B3"])
    tree = substudies.study_tree(c)
    mon = _row(tree, "monumento")
    assert mon["role"] == "main"
    assert mon["specific"] == [{"id": sub, "name": "Blocco 3 — studio",
                                "part_of": main,
                                "objects": ["B3", "B3_inc"]}]
    assert _row(tree, "blocco_B2")["specific"] == []
    # the api façade answers the same
    assert api.study_tree(c) == tree


def test_undo_takes_the_specific_study_away_again():
    c = basilica_iulia_piccola()
    res = graph_moves.merge_graphs(c, "monumento", ["blocco_B3"])
    graph_moves.undo(c, res)
    tree = substudies.study_tree(c)
    assert all(g["specific"] == [] for g in tree["graphs"])
    assert _row(tree, "blocco_B3")["role"] == "sub"


def test_gathered_into_a_substudy_it_stays_part_of_the_main():
    c = basilica_iulia_piccola()
    main = substudies.main_study(c).node_id
    sub = read_hdto(c.graphs["blocco_B3"])["study"]["id"]
    graph_moves.merge_graphs(c, "blocco_B2", ["blocco_B3"])
    row = _row(substudies.study_tree(c), "blocco_B2")
    assert [s["id"] for s in row["specific"]] == [sub]
    assert row["specific"][0]["part_of"] == main


def test_a_loose_study_node_is_not_a_specific_study():
    # a StudyNode tied to nothing says nothing: not listed
    c = basilica_iulia_piccola()
    c.graphs["monumento"].add_node(StudyNode("loose", name="Appunto"))
    assert _row(substudies.study_tree(c), "monumento")["specific"] == []


def test_the_specific_study_survives_the_file():
    c = basilica_iulia_piccola()
    graph_moves.merge_graphs(c, "monumento", ["blocco_B3"])
    back, _warnings = parse_container(json.loads(json.dumps(build_container(c))))
    assert _row(substudies.study_tree(back), "monumento")["specific"]
    assert substudies.study_tree(back) == substudies.study_tree(c)
