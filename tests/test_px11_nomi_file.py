"""MICRO-PX11 (E.D., 4 Dec 2026 evening) · the names that become files.

A unit's name becomes a file (``proxies/<code>/<unit>.glb``): a separator a
file name cannot hold goes, replaced by ``_`` (``30395/30389`` →
``30395_30389``), at load and at save; ``=`` and ``+`` stay. The space at the
end is always the error: a unit ``US1 `` beside ``US1`` goes into it, its
relations with it. A cleaned name is not a revision (``only_cleaned``)."""

import json
import logging

from s3dgraphy.graph import Graph
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit


def _graph(*names):
    g = Graph(graph_id="g-px11")
    ep = EpochNode(node_id="ep1", name="Phase I", start_time=-100, end_time=100)
    g.add_node(ep)
    for i, name in enumerate(names):
        g.add_node(StratigraphicUnit(node_id=f"u{i}", name=name))
    return g


def _units(g):
    return sorted(n.name for n in g.nodes if isinstance(n, StratigraphicUnit))


def test_the_separators_become_underscore_equal_and_plus_stay(caplog):
    from s3dgraphy.names import trim_unit_names, file_safe
    assert file_safe('a/b\\c:d*e?f"g<h>i|j') == "a_b_c_d_e_f_g_h_i_j"
    g = _graph("30395/30389", "409165=409163bis", "409171+409172", "Muro di cinta")
    with caplog.at_level(logging.INFO, logger="s3dgraphy.names"):
        got = trim_unit_names(g, when="load")
    assert [(c["old"], c["new"]) for c in got["trimmed"]] == [("30395/30389", "30395_30389")]
    assert _units(g) == ["30395_30389", "409165=409163bis", "409171+409172", "Muro di cinta"]
    lines = [r.getMessage() for r in caplog.records if r.name == "s3dgraphy.names"]
    assert len(lines) == 1 and "'30395/30389' → '30395_30389'" in lines[0]


def test_a_separator_whose_name_is_taken_is_kept():
    from s3dgraphy.names import trim_unit_names
    g = _graph("A/B", "A_B")
    got = trim_unit_names(g)
    assert [c["old"] for c in got["kept"]] == ["A/B"] and not got["merged"]
    assert _units(g) == ["A/B", "A_B"]


def test_the_space_at_the_end_goes_into_its_twin_with_its_relations():
    from s3dgraphy.names import trim_unit_names
    g = _graph("409029", "409029 ", "US9")
    g.add_edge("e1", "u0", "ep1", "has_first_epoch")
    g.add_edge("e2", "u1", "ep1", "has_first_epoch")       # the twin has it already
    g.add_edge("e3", "u2", "u1", "is_after")                # passes to the twin
    g.find_node_by_id("u1").description = "written on the typo"
    got = trim_unit_names(g)
    assert got["merged"] == [{"id": "u1", "old": "409029 ", "into": "u0",
                              "moved": 1, "dropped": 1}]
    assert _units(g) == ["409029", "US9"]
    assert g.find_node_by_id("u1") is None
    assert {(e.edge_source, e.edge_target, e.edge_type) for e in g.edges} == {
        ("u0", "ep1", "has_first_epoch"), ("u2", "u0", "is_after")}
    assert g.find_node_by_id("u0").description == "written on the typo"


def test_spaces_and_a_separator_in_one_name():
    from s3dgraphy.names import trim_unit_names
    g = _graph(" 1/2 ")
    got = trim_unit_names(g)
    assert [(c["old"], c["new"]) for c in got["trimmed"]] == [(" 1/2 ", "1_2")]


def test_load_and_save_clean_the_separators():
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    g = _graph("30395/30389")
    g.add_edge("e1", "u0", "ep1", "has_first_epoch")
    doc = build_emjson(g)                                   # the save cleans
    names = {n["name"] for n in doc["graph"]["nodes"] if n.get("node_type") == "US"}
    assert names == {"30395_30389"}
    for n in doc["graph"]["nodes"]:                          # a file with the old name
        if n.get("name") == "30395_30389":
            n["name"] = "30395/30389"
    back, warnings = parse_emjson(json.loads(json.dumps(doc)))
    assert any(n.name == "30395_30389" for n in back.nodes)
    assert not any("30395" in w for w in warnings)          # the log, not a warning


def test_graphml_load_cleans_and_merges(tmp_path):
    from s3dgraphy.exporter.graphml.graphml_exporter import GraphMLExporter
    from s3dgraphy.importer.import_graphml import GraphMLImporter
    g = _graph("30395/30389", "409029", "409029 ")
    for i in range(3):
        g.add_edge(f"e{i}", f"u{i}", "ep1", "has_first_epoch")
    out = tmp_path / "b.graphml"
    GraphMLExporter(g).export(str(out))
    xml = out.read_text(encoding="utf-8")
    assert "30395/30389" in xml and "409029 " in xml         # the export writes as it is
    back = GraphMLImporter(str(out), Graph(graph_id="tmp")).parse()
    names = sorted(n.name for n in back.nodes if isinstance(n, StratigraphicUnit))
    assert names == ["30395_30389", "409029"]


def test_only_cleaned():
    from s3dgraphy.names import only_cleaned
    assert only_cleaned("BSL.409029 ", "BSL.409029")
    assert only_cleaned("BSL.30395/30389", "BSL.30395_30389")
    assert not only_cleaned("BSL.409029", "BSL.409030")
