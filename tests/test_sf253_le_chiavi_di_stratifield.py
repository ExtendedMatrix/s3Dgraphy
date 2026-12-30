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


# ── 1 · who wrote a box ──────────────────────────────────────────────────────

def _sheet(**marks):
    """A unit whose box «colore» wrote a property; ADA made it, BRU touched it last."""
    return [_n("US1", "US", created_by=ADA, created_at="2026-12-01T08:00:00Z", modified_by=BRU,
               modified_at="2026-12-02T08:00:00Z", **{f"authorship.{k}": v for k, v in marks.items()}),
            _n("P1", "property", "color", property_type="color", value="brown",
               scheda={"template": "t", "field": "colore", "of": "US1", "index": 0}),
            _n("P2", "property", "texture", property_type="texture", value="loose",
               scheda={"template": "t", "field": "consistenza", "of": "US1"})], \
           [_e("US1", "has_property", "P1"), _e("US1", "has_property", "P2")]


def _authors(g, node_id):
    return {(g.find_node_by_id(e.edge_target).node_type, g.find_node_by_id(e.edge_target).data.get("orcid"),
             e.attributes.get("role")) for e in g.edges if e.edge_source == node_id and e.edge_type == "has_author"}


def test_the_author_of_a_box_is_the_author_of_the_property_it_wrote():
    g = _graph(*_sheet(colore={"by": "human"}))
    done = D.migrate(g)
    assert done["moved"] == {("US", "authorship.*"): 1} and done["noted"] == []
    assert _authors(g, "P1") == {("author", ADA, None)}
    assert _authors(g, "P2") == _authors(g, "US1") == set()
    assert "authorship.colore" not in g.find_node_by_id("US1").data
    assert D.migrate(g)["moved"] == {}


def test_a_field_of_the_unit_and_a_relation_give_the_unit_its_author():
    nodes, edges = _sheet(descrizione={"by": "human"}, copre={"by": "human"})
    nodes[0]["data"]["field_clocks"] = {"data.authorship.copre": {"ts": "2026-12-03T08:00:00Z", "by": BRU}}
    g = _graph(nodes, edges)
    D.migrate(g)
    assert _authors(g, "US1") == {("author", ADA, "author"), ("author", BRU, "author")}


def test_a_responsible_already_there_stays_responsible():
    g = _graph(*_sheet(descrizione={"by": "human"}))
    D.set_author(g, "US1", ADA, role=D.ROLE_RESPONSIBLE)
    D.migrate(g)
    assert _authors(g, "US1") == {("author", ADA, "responsible")}


def test_a_model_is_an_ai_author_and_its_help_waits_for_a_person():
    from s3dgraphy.ai_validation import is_unvalidated_ai
    g = _graph(*_sheet(colore={"by": "ai", "model": "qwen3-8b"},
                       consistenza={"by": "human", "composed_by": "ai", "model": "qwen3-8b",
                                    "validated_by": BRU, "validated_at": "2026-12-04T08:00:00Z"}))
    assert D.migrate(g)["noted"] == []
    p1, p2 = g.find_node_by_id("P1"), g.find_node_by_id("P2")
    assert {a[0] for a in _authors(g, "P1")} == {"author_ai"} and is_unvalidated_ai(p1)
    assert _authors(g, "P2") == {("author", BRU, None)} and not is_unvalidated_ai(p2)
    assert p2.data["ai_assisted"] == p1.data["ai_assisted"]
    assert g.find_node_by_id(p2.data["validated_by"]).data["orcid"] == BRU
    assert p2.data["validated_at"] == "2026-12-04T08:00:00Z"
    assert len(g.get_nodes_by_type("author_ai")) == 1


def test_the_help_of_a_model_on_a_field_of_the_unit_is_kept_in_a_note():
    g = _graph(*_sheet(descrizione={"by": "ai", "model": "qwen3-8b"}))
    assert D.migrate(g)["noted"] == [("US1", "authorship.descrizione")]
    assert {(a[0], a[2]) for a in _authors(g, "US1")} == {("author_ai", "author")}
    assert "ai_assisted" not in g.find_node_by_id("US1").data      # it would withhold the whole unit
    assert any("qwen3-8b" in (n.description or "") for n in g.nodes if n.node_type == "comment")


def test_only_what_is_asked_and_nothing_on_an_open_document():
    g = _graph(*_sheet(colore={"by": "human"}, descrizione={"by": "human"}, copre="?"))
    assert "authorship.colore" in g.find_node_by_id("US1").data
    assert D.movable("US", "authorship.colore") and D.movable("finds_bag", "authorship.x")
    assert not D.movable("US", "authorship")
    D.migrate(g, [("US", "authorship.colore")])
    assert {k for k in g.find_node_by_id("US1").data if k.startswith("authorship")} == {
        "authorship.descrizione", "authorship.copre"}
    assert D.migrate(g, [("US", "authorship.*")])["noted"] == [("US1", "authorship.copre")]


def test_the_roles_survive_the_file(tmp_path):
    p = tmp_path / "room.em.json"
    p.write_text(json.dumps(_doc(*_sheet(colore={"by": "human"}, descrizione={"by": "human"}))), "utf-8")
    g = api.load_emjson_file(str(p))[0]                 # opening a FILE converts, as for the other keys
    again = api.load_emjson(copy.deepcopy(api.graph_to_emjson(g)))[0]
    for one in (g, again):
        assert _authors(one, "US1") == {("author", ADA, "author")} and _authors(one, "P1") == {("author", ADA, None)}


def test_the_two_roles_are_the_datamodel_s():
    from importlib.resources import files
    doc = json.loads((files("s3dgraphy") / "JSON_config" / "s3Dgraphy_connections_datamodel.json").read_text("utf-8"))
    role = doc["edge_types"]["has_author"]["attributes"]["role"]
    assert set(role["record_values"]) == {D.ROLE_AUTHOR, D.ROLE_RESPONSIBLE}
