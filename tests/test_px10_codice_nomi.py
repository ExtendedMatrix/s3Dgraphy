"""MICRO-PX10 (E.D., 4 Dec 2026) · what of it is s3Dgraphy's: the GraphML
header carries the graph's CODE again (and its id), a space at the ends of a
unit's name is a typo that goes at load and at save, and the hint of an
unlinked proxy file looks in ``proxies/<code>/`` first."""

import json
import os

from s3dgraphy.graph import Graph
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit


def _graph(code="BSL"):
    from s3dgraphy.hdto import confirm_study_code, propose_study_code
    g = Graph(graph_id="g-px10")
    g.name = {"default": "Basilica"}
    ep = EpochNode(node_id="ep1", name="Phase I", start_time=-100, end_time=100)
    ep.epoch_level = "phase"
    g.add_node(ep)
    for name in ("US1", "US2 ", "Muro di cinta"):
        g.add_node(StratigraphicUnit(node_id=f"u-{name.strip()}", name=name))
        g.add_edge(f"e-{name.strip()}", f"u-{name.strip()}", "ep1", "has_first_epoch")
    if code:
        propose_study_code(g)
        from s3dgraphy.hdto import _role_node
        _role_node(g, "study").data["code"] = code
        confirm_study_code(g)
    return g


def test_the_graphml_header_says_the_code_and_reads_it_back(tmp_path):
    from s3dgraphy.exporter.graphml.graphml_exporter import GraphMLExporter
    from s3dgraphy.importer.import_graphml import GraphMLImporter
    from s3dgraphy.hdto import study_code
    out = tmp_path / "b.graphml"
    GraphMLExporter(_graph()).export(str(out))
    xml = out.read_text(encoding="utf-8")
    assert "Basilica [ID:BSL; graph_id:g-px10]" in xml
    back = GraphMLImporter(str(out), Graph(graph_id="tmp")).parse()
    assert study_code(back) == "BSL"
    assert back.graph_id == "g-px10"


def test_without_a_code_the_header_carries_the_id_only(tmp_path):
    from s3dgraphy.exporter.graphml.graphml_exporter import GraphMLExporter
    out = tmp_path / "n.graphml"
    GraphMLExporter(_graph(code=None)).export(str(out))
    xml = out.read_text(encoding="utf-8")
    assert "[graph_id:g-px10]" in xml and "[ID:g-px10]" not in xml


def test_a_space_at_the_ends_of_a_name_goes_inside_it_stays():
    from s3dgraphy.names import trim_unit_names
    g = _graph()
    g.add_node(StratigraphicUnit(node_id="u-dup", name="US1 "))   # «US1» is there
    got = trim_unit_names(g)
    assert [c["old"] for c in got["trimmed"]] == ["US2 "]
    #: MICRO-PX11 (E.D., 4 Dec 2026): the space at the end is always the
    #: error — «US1 » beside «US1» goes into it (it was kept under PX10)
    assert [c["old"] for c in got["merged"]] == ["US1 "] and not got["kept"]
    names = sorted(n.name for n in g.nodes if isinstance(n, StratigraphicUnit))
    assert names == ["Muro di cinta", "US1", "US2"]


def test_load_and_save_trim(tmp_path):
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    g = _graph()
    doc = build_emjson(g)                       # the save trims
    names = {n["name"] for n in doc["graph"]["nodes"] if n.get("node_type") == "US"}
    assert "US2" in names and "US2 " not in names
    for n in doc["graph"]["nodes"]:              # a file written with the typo
        if n.get("name") == "US2":
            n["name"] = " US2 "
    back, warnings = parse_emjson(json.loads(json.dumps(doc)))
    assert any(n.name == "US2" for n in back.nodes)
    assert not any("US2" in w for w in warnings)    # the log, not a warning


def test_the_unlinked_proxy_is_looked_for_under_the_code(tmp_path):
    from s3dgraphy import proxy_status
    g = _graph()
    (tmp_path / "proxies" / "BSL").mkdir(parents=True)
    (tmp_path / "proxies" / "BSL" / "US1.glb").write_bytes(b"x")
    (tmp_path / "proxies" / "Muro di cinta.glb").write_bytes(b"y")   # flat, older
    hints = {h["name"]: h["path"] for h in proxy_status.hints(g, doc_dir=str(tmp_path))
             if h["kind"] == "unlinked_file"}
    assert hints["US1"] == os.path.join(str(tmp_path), "proxies", "BSL", "US1.glb")
    assert hints["Muro di cinta"] == os.path.join(str(tmp_path), "proxies", "Muro di cinta.glb")
