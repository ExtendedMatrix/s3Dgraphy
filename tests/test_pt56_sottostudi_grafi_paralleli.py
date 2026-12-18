"""MICRO-PT56 — sub-studies, parallel graphs, movable things.

The fixture «Basilica Iulia piccola»: the monument and three blocks — B1 in
the big graph, B2 and B3 each in a parallel graph; a restoration of B2 tied
to a unit of the monument; an epoch promoted to the shelf; a local epoch of
B2 seen only through an horizon; the three gestures forth and back without
losing nodes, edges or paradata; a reference to an element in a second
em.json, with the file present and absent.
"""

from __future__ import annotations

import copy
import json

import pytest

from s3dgraphy import crdt
from s3dgraphy.container import (Container, build_container, parse_container,
                                 save_container_file)
from s3dgraphy.graph import Graph
from s3dgraphy.hdto import declare_hdto, read_hdto
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.extractor_node import ExtractorNode
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import (NegativeStratigraphicUnit,
                                                ReusedSpecialFind,
                                                SpecialFindUnit,
                                                StratigraphicUnit,
                                                TransformationStratigraphicUnit)
from s3dgraphy import graph_moves, substudies
from s3dgraphy.links import add_link, links_of_graph
from s3dgraphy.periodization import (add_horizon, add_periodization,
                                     horizons_of, periodizations_of)
from s3dgraphy.resources.files import add_resource
from s3dgraphy.study import study_metadata

TS1, TS2 = "2026-12-18T10:00:00Z", "2026-12-18T11:00:00Z"


def _unit(cls, nid, name):
    return cls(nid, name)


def _paradata(g, owner, tag, doc_id):
    """owner ─has_property→ P ─has_data_provenance→ E ─extracted_from→ D"""
    p = PropertyNode(f"P_{tag}", "material", value="marble")
    e = ExtractorNode(f"E_{tag}", f"D.01.{tag}")
    g.add_node(p)
    g.add_node(e)
    if g.find_node_by_id(doc_id) is None:
        g.add_node(DocumentNode(doc_id, "D.01"))
    g.add_edge(f"{owner}_hp_{p.node_id}", owner, p.node_id, "has_property")
    g.add_edge(f"{p.node_id}_dp_{e.node_id}", p.node_id, e.node_id,
               "has_data_provenance")
    g.add_edge(f"{e.node_id}_ef_{doc_id}", e.node_id, doc_id, "extracted_from")


def basilica_iulia_piccola() -> Container:
    # ── the monument (the big graph): B1 lives in it ──
    mon = Graph("monumento", name="Basilica Iulia")
    for cls, nid, name in [(StratigraphicUnit, "US1", "US 1 pavimento"),
                           (StratigraphicUnit, "US2", "US 2 muro"),
                           (StratigraphicUnit, "US3", "US 3 malta del restauro"),
                           (SpecialFindUnit, "B1", "Blocco 1"),
                           (TransformationStratigraphicUnit, "B1_tsu", "TSU sul blocco 1"),
                           (SpecialFindUnit, "SF_B2", "Blocco 2 (istanza)"),
                           (ReusedSpecialFind, "RSF_B3", "Blocco 3 (istanza)"),
                           (SpecialFindUnit, "SF_B4", "Volto (altro em.json)")]:
        mon.add_node(_unit(cls, nid, name))
    mon.add_edge("US2_ov_US1", "US2", "US1", "overlies")
    mon.add_edge("B1_ov_US1", "B1", "US1", "overlies")
    mon.add_edge("B1tsu_ov_B1", "B1_tsu", "B1", "overlies")
    mon.add_edge("US3_ov_US2", "US3", "US2", "overlies")
    aug = EpochNode("EP_AUG", "Età augustea", -27, 14)
    mon.add_node(aug)
    for u in ("US1", "US2", "B1"):
        mon.add_edge(f"{u}_fe_AUG", u, "EP_AUG", "has_first_epoch")
    _paradata(mon, "B1", "b1", "D01")
    _paradata(mon, "US2", "us2", "D01")
    declare_hdto(mon, study={"name": "Basilica Iulia — lo studio"})

    # ── block 2: a parallel graph with its own history ──
    b2 = Graph("blocco_B2", name="Blocco 2")
    for cls, nid, name in [(SpecialFindUnit, "B2", "Blocco 2"),
                           (NegativeStratigraphicUnit, "B2_taglio", "taglio di rilavorazione"),
                           (StratigraphicUnit, "B2_restauro", "restauro 1990"),
                           (TransformationStratigraphicUnit, "B2_tsu", "patina")]:
        b2.add_node(_unit(cls, nid, name))
    b2.add_edge("tag_cuts_B2", "B2_taglio", "B2", "cuts")
    b2.add_edge("res_ov_tag", "B2_restauro", "B2_taglio", "overlies")
    b2.add_edge("tsu_ov_B2", "B2_tsu", "B2", "overlies")
    b2.add_node(EpochNode("EP_R90", "Restauro 1990", 1990, 1995))
    b2.add_edge("res_fe_R90", "B2_restauro", "EP_R90", "has_first_epoch")
    substudies.set_graph_kind(b2, "element")

    # ── block 3 ──
    b3 = Graph("blocco_B3", name="Blocco 3")
    b3.add_node(ReusedSpecialFind("B3", "Blocco 3"))
    b3.add_node(StratigraphicUnit("B3_inc", "incasso per grappa"))
    b3.add_edge("inc_cuts_B3", "B3_inc", "B3", "cuts")
    substudies.set_graph_kind(b3, "element")

    c = Container(graphs={"monumento": mon, "blocco_B2": b2, "blocco_B3": b3},
                  active_graph_id="monumento",
                  header={"title": "Basilica Iulia piccola", "kind": "collection"})
    # the main study in the shelf; the blocks are sub-studies of it
    substudies.set_main_study(c, graph_id="monumento")
    substudies.declare_substudy(c, "blocco_B2", name="Blocco 2 — studio")
    substudies.declare_substudy(c, "blocco_B3", name="Blocco 3 — studio")
    # the instances in the monument tied to the roots of their blocks
    substudies.tie_instance(c, ("monumento", "SF_B2"), ("blocco_B2", "B2"))
    substudies.tie_instance(c, ("monumento", "RSF_B3"), ("blocco_B3", "B3"))
    # the restoration of B2 related to a unit of the monument: a link in the
    # graph that uses it (the monument)
    add_link(c, ("monumento", "US3"), ("blocco_B2", "B2_restauro"), "has_same_time")
    # the epoch promoted: Età augustea in the shelf, used by block 2
    substudies.promote_epochs(c, "monumento", ["EP_AUG"], to_graphs=["blocco_B2"])
    # the horizons: B2's restoration falls in «Contemporaneo»
    pg = periodizations_of(c, create=True)
    per = add_periodization(pg, "Cronologia di Roma", node_id="PER1")
    add_horizon(pg, per.node_id, "Età romana", -509, 476, node_id="H_ROM")
    add_horizon(pg, per.node_id, "Contemporaneo", 1900, 2100, node_id="H_CON")
    return c


def _snapshot(c: Container):
    """Every node id and edge triple of every graph, the shelf's ids, the
    links — what «without losing» compares."""
    out = {}
    for gid, g in c.graphs.items():
        out[gid] = (sorted(n.node_id for n in g.nodes),
                    sorted((e.edge_id, e.edge_source, e.edge_type, e.edge_target)
                           for e in g.edges),
                    sorted(json.dumps(l, sort_keys=True) for l in links_of_graph(g)))
    out["@shelf"] = sorted(n.node_id for n in c.shelf.nodes) if c.shelf else None
    return out


# ── 1 · the study ────────────────────────────────────────────────────────────

def test_main_study_in_shelf_and_sub_studies():
    c = basilica_iulia_piccola()
    main = substudies.main_study(c)
    assert main is not None and main.node_id == read_hdto(c.graphs["monumento"])["study"]["id"]
    tree = substudies.study_tree(c)
    roles = {g["graph_id"]: g["role"] for g in tree["graphs"]}
    assert roles == {"monumento": "main", "blocco_B2": "sub", "blocco_B3": "sub"}
    b2 = c.graphs["blocco_B2"]
    # in the block graph the study is the sub-study; the main is a reference
    assert read_hdto(b2)["study"]["name"] == "Blocco 2 — studio"
    ref = b2.find_node_by_id(main.node_id)
    assert ref is not None and "hdto_role" not in (ref.data or {})
    edge = next(e for e in b2.edges if e.edge_type == "includes_study")
    assert edge.edge_source == main.node_id
    # the edge is valid in the datamodel (connections 1.6.74)
    assert b2.validate_connection("study", "study", "includes_study")


def test_a_file_with_one_study_per_graph_reads_as_today():
    g1, g2 = Graph("a"), Graph("b")
    declare_hdto(g1, study="A")
    declare_hdto(g2, study="B")
    c = Container(graphs={"a": g1, "b": g2}, active_graph_id="a")
    tree = substudies.study_tree(c)
    assert tree["main"] is None
    assert [g["role"] for g in tree["graphs"]] == ["own", "own"]
    card = study_metadata(c)
    assert [s["study"]["name"] for s in card["studies"]] == ["A", "B"]
    assert card["main_study"] is None


def test_catalogue_card_main_and_substudies_and_kinds():
    c = basilica_iulia_piccola()
    card = study_metadata(c)
    assert card["kind"] == "collection"
    assert card["main_study"]["name"] == "Basilica Iulia — lo studio"
    by = {s["graph_id"]: s for s in card["studies"]}
    assert by["blocco_B2"]["role"] == "sub" and by["blocco_B2"]["kind"] == "element"
    assert by["blocco_B2"]["part_of"] == card["main_study"]["id"]
    assert by["monumento"]["role"] == "main" and by["monumento"]["part_of"] is None


def test_study_survives_the_file():
    c = basilica_iulia_piccola()
    back, warnings = parse_container(json.loads(json.dumps(build_container(c))))
    assert substudies.study_tree(back) == substudies.study_tree(c)
    assert substudies.graph_kind(back.graphs["blocco_B3"]) == "element"
    # the kind is in the member's section, never in a node's data
    doc = build_container(c)
    assert doc["graphs"]["blocco_B3"]["data"]["em_kind"] == "element"
    assert all("em_kind" not in (n.get("data") or {})
               for n in doc["graphs"]["blocco_B3"]["nodes"])


# ── 2 · kinds ────────────────────────────────────────────────────────────────

def test_collection_and_hdt_kinds():
    from s3dgraphy.study import normalise_kind
    assert normalise_kind("collection") == "collection"
    assert normalise_kind("collezione") == "collection"
    assert normalise_kind("hdt") == "hdt"
    with pytest.raises(ValueError):
        substudies.set_graph_kind(Graph("x"), "collection")


# ── 3 · where things live ────────────────────────────────────────────────────

def test_element_of_an_sf_of_the_monument():
    c = basilica_iulia_piccola()
    el = substudies.element_of(c, "monumento", "SF_B2")
    assert el["where"] == "here" and el["graph_id"] == "blocco_B2"
    assert el["root"] == "B2" and el["kind"] == "element"
    assert set(el["chain"]) == {"B2", "B2_taglio", "B2_restauro", "B2_tsu"}
    assert substudies.element_of(c, "monumento", "US1") is None
    inst = substudies.element_instances(c, "blocco_B3")
    assert inst == [{"graph_id": "monumento", "node_id": "RSF_B3", "root": "B3"}]


# ── 4 · the block in the monument's space ────────────────────────────────────

def test_instance_placed_from_the_block_model():
    c = basilica_iulia_piccola()
    model = add_resource(c.graphs["blocco_B2"], name="Blocco 2 rilievo",
                         kind="3d_model", files=[{"path": "models/b2.glb"}],
                         resource_id="RES_B2")
    c.shelf.add_node(copy.deepcopy(model))
    placed = substudies.place_instance(
        c, "monumento", "SF_B2", "RES_B2",
        {"position": [12.5, 3.0, 0.4], "rotation": [0, 0, 90], "scale": [1, 1, 1]})
    mon = c.graphs["monumento"]
    assert mon.find_node_by_id("RES_B2") is not None       # by reference
    assert placed["transform"]["rotation"] == [0.0, 0.0, 90.0]
    again = substudies.place_instance(c, "monumento", "SF_B2", "RES_B2",
                                      {"position": [13, 3, 0.4]})
    assert again["shape_id"] == placed["shape_id"]
    read = substudies.instance_placement(c, "monumento", "SF_B2")
    assert len(read) == 1 and read[0]["transform"]["position"] == [13.0, 3.0, 0.4]
    # the placement survives the file, on the proxy of the instance
    back, _ = parse_container(json.loads(json.dumps(build_container(c))))
    read = substudies.instance_placement(back, "monumento", "SF_B2")
    assert read and read[0]["transform"]["position"] == [13.0, 3.0, 0.4]
    # and an RSF (no has_representation_model_sf) takes a proxy the same way
    substudies.place_instance(c, "monumento", "RSF_B3", "RES_B2", {})


# ── 5 · shared epochs and horizons ───────────────────────────────────────────

def test_promoted_epoch_and_local_epoch_by_horizon():
    c = basilica_iulia_piccola()
    assert [e.node_id for e in substudies.shared_epochs(c)] == ["EP_AUG"]
    assert substudies.epoch_scope(c, "blocco_B2") == {"shared": ["EP_AUG"],
                                                       "local": ["EP_R90"]}
    assert substudies.epoch_scope(c, "monumento") == {"shared": ["EP_AUG"], "local": []}
    # the local epoch of the block is not in the monument…
    assert c.graphs["monumento"].find_node_by_id("EP_R90") is None
    # …it emerges through the horizons of the container
    hs = horizons_of(c, c.graphs["blocco_B2"], "B2_restauro")
    assert [h["id"] for h in hs] == ["H_CON"]
    hs = horizons_of(c, c.graphs["monumento"], "EP_AUG")
    assert [h["id"] for h in hs] == ["H_ROM"]
    # the shared epoch reads the same from the block
    hs = horizons_of(c, c.graphs["blocco_B2"], "EP_AUG")
    assert [h["id"] for h in hs] == ["H_ROM"]


# ── 6 · the three gestures ───────────────────────────────────────────────────

def test_extract_then_merge_back_loses_nothing_and_undo():
    c = basilica_iulia_piccola()
    before = _snapshot(c)
    res = graph_moves.extract_to_parallel_graph(
        c, "monumento", ["B1", "B1_tsu"], graph_id="blocco_B1", kind="element")
    b1, mon = c.graphs["blocco_B1"], c.graphs["monumento"]
    assert substudies.graph_kind(b1) == "element"
    # what hangs on B1 only went with it; D.01 is shared → shelf, same id
    for nid in ("B1", "B1_tsu", "P_b1", "E_b1"):
        assert b1.find_node_by_id(nid) and not mon.find_node_by_id(nid)
    assert res.shared == ["D01", "EP_AUG"]
    assert c.shelf.find_node_by_id("D01") is not None
    assert mon.find_node_by_id("D01") and b1.find_node_by_id("D01")
    # the edge inside the selection stays an edge; the cut one is a link
    assert any(e.edge_id == "B1tsu_ov_B1" for e in b1.edges)
    link = next(l for l in links_of_graph(b1) if l["id"] == "B1_ov_US1")
    assert link["target"] == {"graph_id": "monumento", "node_id": "US1"}
    # merge back: the monument as it was (the shelf keeps D.01: one truth)
    res2 = graph_moves.merge_graphs(c, "monumento", ["blocco_B1"])
    after = _snapshot(c)
    assert "blocco_B1" not in c.graphs
    assert after["monumento"][0] == before["monumento"][0]
    assert after["monumento"][1] == before["monumento"][1]
    assert after["monumento"][2] == before["monumento"][2]
    assert "D01" in after["@shelf"]
    # undo the merge, then the extraction: exactly the start
    graph_moves.undo(c, res2)
    assert "blocco_B1" in c.graphs and c.graphs["blocco_B1"].find_node_by_id("B1")
    graph_moves.undo(c, res)
    assert _snapshot(c) == before


def test_move_to_graph_and_back_retargets_links():
    c = basilica_iulia_piccola()
    before = _snapshot(c)
    res = graph_moves.move_to_graph(c, "blocco_B2", ["B2_restauro"], "blocco_B3")
    b2, b3 = c.graphs["blocco_B2"], c.graphs["blocco_B3"]
    assert b3.find_node_by_id("B2_restauro") and not b2.find_node_by_id("B2_restauro")
    # its local epoch hung on it only: it went with it
    assert b3.find_node_by_id("EP_R90") and not b2.find_node_by_id("EP_R90")
    # the cut edge res_ov_tag is a link written in B3 (its source moved)
    assert any(l["id"] == "res_ov_tag" and l["target"]["graph_id"] == "blocco_B2"
               for l in links_of_graph(b3))
    # the monument's link to the restoration followed it
    mlink = next(l for l in links_of_graph(c.graphs["monumento"])
                 if l["source"] == "US3")
    assert mlink["target"] == {"graph_id": "blocco_B3", "node_id": "B2_restauro"}
    back = graph_moves.move_to_graph(c, "blocco_B3", ["B2_restauro"], "blocco_B2")
    assert "res_ov_tag" in back.links_resolved          # an edge again
    snap = _snapshot(c)
    for gid in ("monumento", "blocco_B2"):
        assert snap[gid] == before[gid]
    graph_moves.undo(c, back)
    graph_moves.undo(c, res)
    assert _snapshot(c) == before


def test_gesture_survives_the_file_and_shared_paradata_in_shelf(tmp_path):
    c = basilica_iulia_piccola()
    graph_moves.extract_to_parallel_graph(c, "monumento", ["B1", "B1_tsu"],
                                          graph_id="blocco_B1")
    path = save_container_file(c, str(tmp_path / "bi.em.json"))
    from s3dgraphy.container import load_container_file
    back, warnings = load_container_file(path)
    assert back.shelf.find_node_by_id("D01") is not None
    assert any(l["id"] == "B1_ov_US1" for l in links_of_graph(back.graphs["blocco_B1"]))
    assert not [w for w in warnings if "B1_ov_US1" in w]


def _apply(doc, ops_by_member, links=None):
    for member, ops in ops_by_member.items():
        key = "shelf" if member == graph_moves.SHELF else member
        section = doc["graphs"].setdefault(key, {"graph_id": key, "nodes": [], "edges": []})
        for op in ops:
            r = crdt.apply_op_to_section(section, op)
            assert r.applied or r.reason in crdt.NOT_NEWS, (op, r.reason)
    for gid, links in (links or {}).items():
        if gid in doc["graphs"]:
            doc["graphs"][gid]["links"] = copy.deepcopy(links)


def _live(doc, gid):
    sec = doc["graphs"].get(gid) or {}
    return (sorted(str(n["id"]) for n in crdt.live_nodes(sec)
                   if n.get("node_type") != "geo_position"),
            sorted((e["source"], e["edge_type"], e["target"]) for e in crdt.live_edges(sec)))


def test_gesture_as_crdt_operations_forth_and_back():
    c = basilica_iulia_piccola()
    doc = build_container(c)
    start = {gid: _live(doc, gid) for gid in ("monumento", "shelf")}
    res = graph_moves.extract_to_parallel_graph(c, "monumento", ["B1", "B1_tsu"],
                                                graph_id="blocco_B1")
    _apply(doc, res.ops(ts=TS1), res.links_after)
    want = build_container(c)
    for gid in ("monumento", "blocco_B1", "shelf"):
        assert _live(doc, gid) == _live(want, gid), gid
    # and back, with a later clock
    _apply(doc, res.inverse_ops(ts=TS2), res.links_before)
    for gid in ("monumento", "shelf"):
        assert _live(doc, gid) == start[gid], gid
    assert _live(doc, "blocco_B1") == ([], [])


def test_frame_does_not_move():
    c = basilica_iulia_piccola()
    study = read_hdto(c.graphs["monumento"])["study"]["id"]
    with pytest.raises(ValueError):
        graph_moves.move_to_graph(c, "monumento", [study], "blocco_B2")


# ── 7 · across em.json files ─────────────────────────────────────────────────

def _bursich(tmp_path):
    g = Graph("volto_1", name="Volto 1")
    g.add_node(SpecialFindUnit("V1", "Volto 1"))
    g.add_node(NegativeStratigraphicUnit("V1_rottura", "frattura"))
    g.add_edge("rot_cuts_V1", "V1_rottura", "V1", "cuts")
    substudies.set_graph_kind(g, "element")
    other = Container(graphs={"volto_1": g}, active_graph_id="volto_1",
                      header={"title": "Volti di Bursich", "kind": "collection"})
    path = save_container_file(other, str(tmp_path / "bursich.em.json"))
    return other, path


def test_reference_to_an_element_of_another_file_present_and_absent(tmp_path):
    c = basilica_iulia_piccola()
    other, path = _bursich(tmp_path)
    ref = substudies.add_external_link(
        c, "monumento", "SF_B4",
        study={"id": "bursich", "title": "Volti di Bursich", "path": "bursich.em.json"},
        target_graph_id="volto_1", target_node_id="V1")
    el = substudies.element_of(c, "monumento", "SF_B4", base_dir=str(tmp_path))
    assert el["where"] == "file" and set(el["chain"]) == {"V1", "V1_rottura"}
    assert el["kind"] == "element"
    # absent, no copy: said, not lost
    el = substudies.element_of(c, "monumento", "SF_B4", base_dir=str(tmp_path / "x"))
    assert el["where"] == "missing" and "not found" in el["said"]
    assert substudies.external_links(c.graphs["monumento"])[0]["id"] == ref["id"]
    # the read-only copy for offline work, kept through the file
    substudies.refresh_external_copy(c, "monumento", ref["id"], other, at=TS1)
    back, _ = parse_container(json.loads(json.dumps(build_container(c))))
    el = substudies.element_of(back, "monumento", "SF_B4", base_dir=str(tmp_path / "x"))
    assert el["where"] == "copy" and set(el["chain"]) == {"V1", "V1_rottura"}
    assert TS1 in el["said"]
    # with the file back, the file wins over the copy
    el = substudies.element_of(back, "monumento", "SF_B4", base_dir=str(tmp_path))
    assert el["where"] == "file"
