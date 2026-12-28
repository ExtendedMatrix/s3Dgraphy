"""MICRO-EXT1 (E.D., 28 Dec 2026, 10:48): a file opens, is edited and is saved
without the extensions it was written with, and nothing of it is lost.

The case that was measured: an edge ``pluginX:simulates`` was announced as «kept
as written» and then skipped, because the reader asked the connections datamodel
and ``Edge`` asked its own list. Shared cases with EMStudio:
``fixtures/foreign/parity.json``.
"""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

from s3dgraphy import api, crdt, foreign
from s3dgraphy.container import (build_container, container_of, merge_graphs,
                                 merge_into_container, parse_container)
from s3dgraphy.edges.edge import Edge
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.base_node import Node

FOLDER = Path(__file__).parent / "fixtures" / "foreign"
FILE = FOLDER / "simx.em.json"
IRI = "https://example.org/em-profiles/simx"


def _script(name):
    spec = importlib.util.spec_from_file_location(f"foreign_{name}", FOLDER / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


make = _script("make_parity")


def _doc():
    return make.document()


def _by_id(items):
    return {i["id"]: i for i in items}


def _plain(value):
    return json.loads(json.dumps(value))


def _about_unknown(warnings):
    return [w for w in warnings if any(
        s in w for s in ("does not know", "not installed", "as written", "skipped edge"))]


# ── em.json and the container ───────────────────────────────────────────────

def test_the_shared_files_are_what_the_scripts_write():
    assert FILE.read_text(encoding="utf-8") == make.text(_script("make_fixture").DOC)
    assert (FOLDER / "parity.json").read_text(encoding="utf-8") == make.text(make.parity())


def test_the_round_gives_an_equal_file(tmp_path):
    first, second = tmp_path / "1.em.json", tmp_path / "2.em.json"
    container, _ = api.load_container_file(str(FILE))
    api.save_container_file(container, str(first))
    saved = json.loads(first.read_text(encoding="utf-8"))
    assert make.comparable(saved) == make.comparable(_doc())
    # the versions an extension declares for itself stay beside ours
    assert saved["header"]["datamodel_versions"]["simx"] == "0.3.0"
    assert saved["header"]["ontology_versions"]["SIMX-O"] == "2.1"
    # …and from there on the bytes do not move
    again, _ = api.load_container_file(str(first))
    api.save_container_file(again, str(second))
    assert second.read_bytes() == first.read_bytes()


def test_an_edit_and_a_save_keep_the_rest():
    container, _ = parse_container(_doc())
    graph = container.graphs["G1"]
    api.set_field(graph.find_node_by_id("us1"), "description", "Another wall", author="A")
    api.set_field(graph.find_node_by_id("sim1"), "data.gravity", 1.62, author="A")
    out = build_container(container)["graphs"]["G1"]
    sim = _by_id(out["nodes"])["sim1"]
    assert sim["data"]["gravity"] == 1.62 and sim["data"]["shape"] == "cube"
    assert sim["simx_state"] == {"t": 0.5}
    assert _by_id(out["edges"]) == _by_id(_doc()["graphs"]["G1"]["edges"])


def test_it_is_said_once_with_the_right_words():
    container, warnings = parse_container(_doc())
    said = _about_unknown(warnings)
    assert len(said) == 1, said
    line = said[0]
    assert "2 nodes of type 'simx:simulation'" in line
    assert "1 edge of type 'simx:simulates'" in line
    assert f"'simx:' types were written with the extension {IRI} 0.3.0, not installed here" in line
    assert "kept" in line
    assert not any("skipped" in w or "degraded" in w for w in warnings)
    assert [(m["iri"], m["version"]) for m in container.profiles_missing] == [(IRI, "0.3.0")]
    assert container.unknown.edges["pluginX:simulates"] == 1


def test_a_type_nobody_declares_is_attributed_to_nobody():
    doc = _doc()
    doc["header"].pop("profiles")
    _c, warnings = parse_container(doc)
    (line,) = _about_unknown(warnings)
    assert "written with" not in line


def test_a_file_we_know_entirely_says_nothing():
    doc = {"header": {"format": "em.json", "version": "1.1"}, "active_graph_id": "g",
           "graphs": {"g": {"graph_id": "g", "edges": [],
                            "nodes": [{"id": "u", "node_type": "US", "name": "US1"}]}}}
    container, warnings = parse_container(doc)
    assert not container.unknown and not _about_unknown(warnings)
    assert "foreign" not in vars(container.graphs["g"])


def test_the_graph_alone_keeps_its_part_and_who_wrote_it():
    flat = {"header": _doc()["header"], "graph": _doc()["graphs"]["G1"]}
    flat["graph"].pop("layout")
    graph, warnings = api.load_emjson(flat)
    assert len(_about_unknown(warnings)) == 1
    out = _plain(api.graph_to_emjson(graph))
    assert out["header"]["profiles"] == _doc()["header"]["profiles"]
    assert _by_id(out["graph"]["edges"]) == _by_id(_doc()["graphs"]["G1"]["edges"])
    assert out["graph"]["simx_runs"] == _doc()["graphs"]["G1"]["simx_runs"]
    # …and read from a container: the file's own sections need the container
    _g, warnings = api.load_emjson(_doc())
    assert any("only api.load_container keeps them" in w for w in warnings)


def test_a_field_nobody_knows_stays_on_every_type_of_node():
    nodes = [{"id": f"n{i}", "node_type": t, "name": t, "simx_top": 1,
              "data": {"simx:load": {"a": [1, None]}, "simx_note": "x"}}
             for i, t in enumerate(sorted(Node.node_type_map))]
    doc = {"header": {"format": "em.json", "version": "1.1"},
           "graphs": {"g": {"graph_id": "g", "nodes": nodes, "edges": []}}}
    out = _by_id(build_container(parse_container(copy.deepcopy(doc))[0])["graphs"]["g"]["nodes"])
    for n in nodes:
        back = out[n["id"]]
        assert back.get("simx_top") == 1, n["node_type"]
        assert {k: back["data"].get(k) for k in n["data"]} == n["data"], n["node_type"]


def test_a_member_that_cannot_be_read_is_not_lost():
    doc = _doc()
    broken = {"graph_id": "broken", "nodes": "not a list", "edges": []}
    doc["graphs"]["broken"] = broken
    shelf = {"data": {"em_collection": "ShelfGraph"}, "edges": [],
             "nodes": [{"id": "a", "node_type": "author", "name": "A"}]}
    doc["graphs"]["shelf"] = {**shelf, "graph_id": "shelf", "layout": {"simx": 1}}
    doc["graphs"]["shelf2"] = {**shelf, "graph_id": "shelf2"}
    container, warnings = parse_container(copy.deepcopy(doc))
    assert container.shelf.graph_id == "shelf"
    assert any("'shelf2'" in w and "kept" in w for w in warnings)
    out = build_container(container)["graphs"]
    assert out["broken"] == broken and out["shelf2"] == doc["graphs"]["shelf2"]
    assert out["shelf"]["layout"] == {"simx": 1}


def test_every_unknown_key_of_the_conformance_sample_comes_back():
    sample = json.loads((Path(__file__).parents[1] / "spec/em-json/conformance"
                         / "06-unknown-keys.em.json").read_text(encoding="utf-8"))
    out = build_container(parse_container(copy.deepcopy(sample))[0])
    member, was = out["graphs"]["GT16"], sample["graphs"]["GT16"]
    assert out["x-lab-notes"] == sample["x-lab-notes"]
    assert member["x-member-note"] == was["x-member-note"]
    assert _by_id(member["nodes"])["us1"]["x-flag"] is True
    assert _by_id(member["edges"])["e1"]["x-weight"] == 0.5


# ── one gate, and a typo is still an error ──────────────────────────────────

def test_only_who_reads_or_copies_keeps_an_unknown_relation():
    graph = parse_container(_doc())[0].graphs["G1"]
    with pytest.raises(ValueError):
        Edge("x", "us1", "us2", "is_aftr")
    with pytest.raises(ValueError):
        graph.add_edge("x", "us1", "us2", "is_aftr", validate=False)
    assert graph.add_edge("y", "us1", "us2", "is_aftr").edge_type == "generic_connection"
    kept = graph.add_edge("z", "us1", "us2", "is_aftr", keep_unknown=True)
    assert kept.edge_type == "is_aftr"
    # a relation and two ends we know are judged as ever
    judged = graph.add_edge("w", "us1", "us1", "extracted_from", keep_unknown=True)
    assert judged.edge_type == "generic_connection"


# ── merging, gathering, moving ──────────────────────────────────────────────

def test_a_file_taken_into_another_brings_everything():
    empty = container_of(Graph("G0"))
    merge_into_container(empty, parse_container(_doc())[0])
    out, was = _plain(build_container(empty)), _doc()
    assert out["simx_results"] == was["simx_results"]
    assert out["vocabularies"] == was["vocabularies"]
    assert out["header"]["profiles"] == was["header"]["profiles"]
    assert out["graphs"]["simx-cache"] == was["graphs"]["simx-cache"]
    assert out["graphs"]["G1"]["simx_runs"] == was["graphs"]["G1"]["simx_runs"]
    assert _by_id(out["graphs"]["G1"]["edges"]) == _by_id(was["graphs"]["G1"]["edges"])


def test_two_copies_of_one_graph_join():
    mine = _doc()
    mine["graphs"]["G1"]["nodes"] = [n for n in mine["graphs"]["G1"]["nodes"]
                                     if n["id"] in ("us1", "us2")]
    mine["graphs"]["G1"]["nodes"][0].pop("simx_pin")
    mine["graphs"]["G1"]["edges"] = []
    mine["graphs"]["G1"].pop("simx_runs")
    host = parse_container(mine)[0]
    report = merge_into_container(host, parse_container(_doc())[0])
    assert not [w for w in report.warnings if "not merged" in w]
    out, was = _plain(build_container(host))["graphs"]["G1"], _doc()["graphs"]["G1"]
    assert _by_id(out["edges"]) == _by_id(was["edges"])
    assert _by_id(out["nodes"])["sim1"] == _by_id(was["nodes"])["sim1"]
    assert _by_id(out["nodes"])["us1"]["simx_pin"] == {"x": 1}
    assert out["simx_runs"] == was["simx_runs"]


def test_the_manager_of_em_tools_writes_the_whole_file(tmp_path):
    """EM Tools loads and saves through the multigraph manager: it wrote the
    graphs and the shelf, and lost the rest of the file."""
    from s3dgraphy.multigraph.multigraph import MultiGraphManager
    doc = _doc()
    doc["version"] = {"number": 4, "id": "sha256:000000000000", "simx": 1}
    doc["graphs"]["dtc"] = {"graph_id": "dtc", "data": {"em_collection": "DTCCorpus"},
                            "nodes": [{"id": "r1", "node_type": "resource", "name": "R"}],
                            "edges": []}
    source, target = tmp_path / "a.em.json", tmp_path / "b.em.json"
    source.write_text(json.dumps(doc), encoding="utf-8")
    manager = MultiGraphManager()
    manager.load_container(str(source), replace=True)
    manager.save_container(str(target))
    out = json.loads(target.read_text(encoding="utf-8"))
    assert "r1" in _by_id(out["graphs"].pop("dtc")["nodes"])
    doc["graphs"].pop("dtc")
    assert make.comparable(out) == make.comparable(doc)
    assert out["version"]["number"] == 5 and out["version"]["simx"] == 1
    # a second file added to it: neither loses anything
    other = {"header": {"format": "em.json", "version": "1.1"}, "x-other": 1,
             "graphs": {"G9": {"graph_id": "G9", "nodes": [], "edges": []}}}
    source.write_text(json.dumps(other), encoding="utf-8")
    manager.load_container(str(source))
    manager.save_container(str(target))
    out = json.loads(target.read_text(encoding="utf-8"))
    assert out["x-other"] == 1 and out["simx_results"] == doc["simx_results"]
    assert set(out["graphs"]) == {"G1", "G2", "G9", "dtc", "simx-cache"}


def test_the_merged_view_shows_the_unknown_link_as_an_edge():
    merged, report = merge_graphs(parse_container(_doc())[0])
    assert report["links_unresolved"] == []
    assert merged.find_edge_by_id("l1").edge_type == "simx:compares"
    assert merged.find_node_by_id("sim1").data["pieces"] == [1, 2, 3]


def test_moving_and_undoing_lose_nothing():
    from s3dgraphy.graph_moves import merge_graphs as gather, move_to_graph, undo
    container = parse_container(_doc())[0]
    before = _plain(build_container(container)["graphs"])
    result = move_to_graph(container, "G1", ["us1"], "G2")
    links = {l["id"]: l for g in container.graphs.values() for l in g.links}
    # e2 joins a node that stayed to one that left: a link now, with its keys
    assert links["e2"]["edge_type"] == "simx:simulates"
    assert links["e2"]["data"] == {"k": [1, {"z": None}]}
    undo(container, result)
    after = _plain(build_container(container)["graphs"])
    for gid in ("G1", "G2"):
        assert _by_id(after[gid]["nodes"]) == _by_id(before[gid]["nodes"])
        assert _by_id(after[gid]["edges"]) == _by_id(before[gid]["edges"])
    gather(container, "G1", ["G2"])
    assert container.graphs["G1"].find_edge_by_id("l1").foreign == {"simx_score": 0.2}


# ── the room ────────────────────────────────────────────────────────────────

def _canon(section):
    return crdt.canonical({k: sorted(section[k], key=lambda x: x["id"])
                           for k in ("nodes", "edges")})


@pytest.mark.parametrize("case", make.op_cases(), ids=lambda c: c["name"][:40])
def test_a_room_keeps_it_in_any_order(case):
    for ops in (case["ops"], case["ops"][::-1]):
        section = copy.deepcopy(case["before"])
        for op in copy.deepcopy(ops):
            assert crdt.validate_op(op) is None
            crdt.apply_op_to_section(section, op)
        assert _canon(section) == _canon(case["after"])


def test_a_seeded_room_holds_the_section():
    after, was = make.op_cases()[0]["after"], _doc()["graphs"]["G1"]
    assert _by_id(after["edges"]) == _by_id(was["edges"])
    got = _by_id(after["nodes"])
    for node in was["nodes"]:
        assert ({k: v for k, v in got[node["id"]].items() if k != "data"}
                == {k: v for k, v in node.items() if k != "data"})


def test_the_edge_of_a_store_goes_out_and_comes_back():
    edge = _by_id(_doc()["graphs"]["G1"]["edges"])["e2"]
    (op,) = crdt.ops_for_local_change({"op": "add_edge", "edge": edge})
    assert op["extra"] == {"data": edge["data"]}
    assert crdt.local_change_for_op(op)["edge"] == edge


def test_an_entry_may_name_its_prefix():
    unknown = foreign.Unknown()
    assert unknown.sentence() is None
    unknown.edges["abc:does"] += 1
    who = unknown.authors([{"iri": "https://x.org/other", "version": "1", "prefix": "abc"}, "?"])
    assert "https://x.org/other 1, not installed here" in unknown.sentence(who)
