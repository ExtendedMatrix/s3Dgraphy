"""MICRO-SF253 (E.D., 30 Dec 2026) · where the keys of StratiField go: the act
and the program of a D7, who wrote a box, the keys that stay in ``data``."""
import copy
import json

import pytest

from s3dgraphy import api, data_to_nodes as D

ADA, BRU = "0000-0002-1825-0097", "0000-0001-5109-3700"


def _n(i, kind, name=None, **data):
    return {"id": i, "node_type": kind, "name": name or i, "description": "", "data": data}


def _e(a, kind, b):
    return {"id": f"{a}_{kind}_{b}", "source": a, "target": b, "edge_type": kind}


def _doc(nodes, edges=()):
    return {"header": {"format": "em.json", "version": "1.1"}, "graph": {
        "graph_id": "g", "name": "g", "nodes": list(nodes), "edges": list(edges)}}


def _graph(nodes, edges=()):
    return api.load_emjson(_doc(nodes, edges))[0]


# ── 4 · the act and the program of a D7 ──────────────────────────────────────

def test_the_tool_that_is_an_act_goes_to_act_name_and_the_program_to_software():
    g = _graph([_n("S1", "dtc_process", "create_su", tool="create_su", source="stratigraph-chatbot")])
    done = D.migrate(g)
    s = g.find_node_by_id("S1").data
    assert s["act_name"] == "create_su" and s["software"] == [{"name": "stratigraph-chatbot"}]
    assert s["source"] == "stratigraph-chatbot" and "tool" not in s and done["noted"] == []
    assert D.migrate(g)["moved"] == {}


@pytest.mark.parametrize("name, tool, source", [
    ("Tiling", {"name": "EM Tools"}, None),
    ("Tiling", {"name": "gltfpack"}, "EMStudio"),
    ("Tiling", "py3d_tiles", None),                          # nothing confirms an act
    ("py3d_tiles", {"name": "py3d_tiles", "version": "7"}, None),  # an act has no version
])
def test_a_tool_that_is_a_program_stays_a_program(name, tool, source):
    g = _graph([_n("S1", "dtc_process", name, tool=tool, **({"source": source} if source else {}))])
    D.migrate(g)
    s = g.find_node_by_id("S1").data
    assert "act_name" not in s
    assert s["software"] == [tool if isinstance(tool, dict) else {"name": tool}]


# ── 2, 3, 5 · the keys that stay in ``data`` ─────────────────────────────────

def test_the_keys_that_stay_are_declared_and_gcps_is_not():
    from s3dgraphy.undeclared import remove_undeclared, undeclared_data
    g = _graph([
        _n("US1", "US", **{"written_in.description": ["trench"], "scheda_links.area": ["L1"],
                           "record_status": "from_field", "written_out.description": "x"}),
        _n("A1", "dtc_acquisition", serie="s-1", subjects=["US1"], gcps={"points": [{"id": "M1"}]})])
    assert [(r["node_type"], r["key"]) for r in undeclared_data(g)] == [
        ("US", "written_out.description"), ("dtc_acquisition", "gcps")]
    remove_undeclared(g)
    kept = g.find_node_by_id("US1").data
    assert kept["written_in.description"] == ["trench"] and kept["scheda_links.area"] == ["L1"]
    assert not any(D.movable("dtc_acquisition", k) for k in ("serie", "subjects", "gcps"))
    assert not D.movable("US", "written_in.description")


def test_the_sign_of_the_sheet_is_beside_the_definition_and_not_inside():
    from importlib.resources import files
    doc = json.loads((files("s3dgraphy") / "JSON_config" / "s3Dgraphy_node_datamodel.json").read_text("utf-8"))
    props = doc["stratigraphic_nodes"]["StratigraphicNode"]["properties"]
    assert {"definition", "record_status", "scheda_links"} <= set(props)
    assert not {"record_status", "scheda_links"} & set(props["definition"])


def test_an_acquisition_never_points_at_a_unit():
    from s3dgraphy.graph import Graph
    for edge in ("dtc_had_input", "dtc_had_output", "is_about", "has_property"):
        assert not Graph.validate_connection("dtc_acquisition", "US", edge), edge
