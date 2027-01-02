"""MICRO-ENZ1, point 2 (E.D., 2 Jan 2027) · in a container split by saggio, two
graphs have two GraphNodes, with distinct ids derived from their graph_id
(``<graph_id>_graphroot``), each with its own name; the name of the site stays
with the site's place.

Found by Enzo Cocca on the dev260 (em-profiles PR #4, question 2): pyArchInit's
projector proposes the study code on the site's graph before it is split
(``hdto.propose_study_code`` makes the GraphNode and the study), ``_part_graph``
copied them into every saggio with the same id, and since GN1 naming a graph
names its GraphNode: one id, two names («A», «B»).
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from s3dgraphy import api, hdto
from s3dgraphy.container import load_container_file, save_container_file
from s3dgraphy.sync.graph_projector import GraphProjector

from tests.sync.test_saggio_under_the_site import _db


class PyArchInitLikeProjector(GraphProjector):
    """As pyArchInit's own projector (modules/s3dgraphy/sync/graph_projector.py):
    the study code proposed on the site's graph, before the split."""

    def populate_graph(self, db_path, sito, **kw):
        graph = super().populate_graph(db_path, sito, **kw)
        hdto.propose_study_code(graph)
        return graph


SAGGI = {"1": "A", "2": "A", "3": "A", "4": "B", "5": "B"}


def _graph_nodes(graph):
    return [n for n in graph.nodes if getattr(n, "node_type", None) == "graph"]


def _studies(graph):
    return [n for n in graph.nodes if getattr(n, "node_type", None) == "study"]


def _container(tmp_path, projector=PyArchInitLikeProjector, saggi=SAGGI):
    return projector().populate_container(_db(tmp_path, saggi), sito="TestSite",
                                          groups=["saggio"])


def test_two_saggi_two_graph_nodes_with_their_own_ids_and_names(tmp_path):
    c = _container(tmp_path)
    assert sorted(c.graphs) == ["testsite|a", "testsite|b"]
    for gid, saggio in (("testsite|a", "A"), ("testsite|b", "B")):
        g = c.graphs[gid]
        nodes = _graph_nodes(g)
        assert [(n.node_id, n.name) for n in nodes] == [(f"{gid}_graphroot", saggio)]
        assert api.graph_name(g) == saggio
    ids = {n.node_id for g in c.graphs.values() for n in _graph_nodes(g)}
    assert len(ids) == 2


def test_two_saggi_two_studies(tmp_path):
    c = _container(tmp_path)
    studies = {gid: _studies(g) for gid, g in c.graphs.items()}
    assert all(len(s) == 1 for s in studies.values()), studies
    assert len({s[0].node_id for s in studies.values()}) == 2
    assert {gid: s[0].name for gid, s in studies.items()} == {
        "testsite|a": "A", "testsite|b": "B"}
    # the proposed code of the site's study stays with each saggio's study
    assert {s[0].data.get("code") for s in studies.values()} == {
        hdto.study_code(next(iter(c.graphs.values())))}


def test_the_name_of_the_site_stays_with_its_place(tmp_path):
    c = _container(tmp_path)
    for g in c.graphs.values():
        site = [n for n in g.nodes if type(n).__name__ == "LocationNodeGroup"
                and n.name == "TestSite"]
        assert len(site) == 1
        assert all(n.name != "TestSite" for n in _graph_nodes(g))


def test_no_edge_left_on_the_site_s_graph_node(tmp_path):
    c = _container(tmp_path)
    for gid, g in c.graphs.items():
        ids = {n.node_id for n in g.nodes}
        assert all(e.edge_source in ids and e.edge_target in ids for e in g.edges)
        own = f"{gid}_graphroot"
        others = {f"{o}_graphroot" for o in c.graphs if o != gid}
        assert not any(e.edge_source in others or e.edge_target in others for e in g.edges)
        assert own in ids


def test_renaming_one_saggio_leaves_the_other(tmp_path):
    c = _container(tmp_path)
    api.set_graph_name(c.graphs["testsite|a"], "Saggio A")
    assert api.graph_name(c.graphs["testsite|a"]) == "Saggio A"
    assert api.graph_name(c.graphs["testsite|b"]) == "B"


def test_the_file_keeps_them_apart(tmp_path):
    c = _container(tmp_path)
    path = Path(tempfile.mkdtemp(dir=tmp_path)) / "saggi.em.json"
    save_container_file(c, path, bump=False)
    back, _warnings = load_container_file(path)
    seen = {gid: [(n.node_id, n.name) for n in _graph_nodes(g)]
            for gid, g in back.graphs.items()}
    assert seen == {"testsite|a": [("testsite|a_graphroot", "A")],
                    "testsite|b": [("testsite|b_graphroot", "B")]}


def test_the_library_projector_too(tmp_path):
    """Without the code proposed before the split: the same ids and names."""
    c = _container(tmp_path, projector=GraphProjector)
    assert {gid: [(n.node_id, n.name) for n in _graph_nodes(g)]
            for gid, g in c.graphs.items()} == {
        "testsite|a": [("testsite|a_graphroot", "A")],
        "testsite|b": [("testsite|b_graphroot", "B")]}


def test_the_units_in_no_saggio_make_the_site_s_graph_with_its_slug(tmp_path):
    c = _container(tmp_path, saggi={"1": "A", "2": "A", "4": "B"})
    assert sorted(c.graphs) == ["testsite", "testsite|a", "testsite|b"]
    site = c.graphs["testsite"]
    assert site.graph_id == "testsite"
    assert [(n.node_id, n.name) for n in _graph_nodes(site)] == [
        ("testsite_graphroot", "TestSite")]
    ids = [n.node_id for g in c.graphs.values() for n in _graph_nodes(g)]
    assert len(ids) == len(set(ids)) == 3
