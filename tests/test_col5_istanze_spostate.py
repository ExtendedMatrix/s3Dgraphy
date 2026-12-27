"""MICRO-COL5 (E.D., 27 Dec 2026, 18:21): a unit that moved is another unit
(US12b changed_from US12), its position is the pose on its proxy — a
SemanticShape with only the transform — and the geometry stays one, read along
the chain; the Narrative reads «visible in»."""
import importlib.util
import json
import pathlib

import pytest

from s3dgraphy import api
from s3dgraphy.exporter.rdf_exporter import RDFExporter
from s3dgraphy.geometry import geometry_summary  # noqa: F401 — the public door stays
from s3dgraphy.geometry.aton import aton_semanticgraph
from s3dgraphy.geometry.proxy import is_pose_only
from s3dgraphy.gis.footprint import proxy_geometry_property
from s3dgraphy.gis.proxy_footprint import proxy_files
from s3dgraphy.graph import Graph
from s3dgraphy.importer.rdf_importer import RDFImporter
from s3dgraphy.nodes import EpochNode, StratigraphicUnit
from s3dgraphy.nodes.annotation_region_node import AnnotationRegionNode
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.extractor_node import ExtractorNode
from s3dgraphy.nodes.narrative_node import NarrativeNode
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.representation_node import (RepresentationModelNode,
                                                 RepresentationModelSpecialFindNode)
from s3dgraphy import proxy_status

FIX = pathlib.Path(__file__).parent / "fixtures"
CFG = pathlib.Path(api.__file__).parent / "JSON_config"


def _maker():
    spec = importlib.util.spec_from_file_location("make_epoch_instances_parity",
                                                  FIX / "make_epoch_instances_parity.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CASES = {c["name"]: c for c in
         json.loads((FIX / "epoch-instances-parity.json").read_text(encoding="utf-8"))["cases"]}


def _load(name):
    g, warnings = api.load_emjson({"version": "1.0", "active_graph_id": "g1",
                                   "graphs": {"g1": json.loads(json.dumps(CASES[name]["graph"]))}})
    return g, warnings


MOVED = "US → US b: the pose on the proxy of the new unit, one geometry"
IDENTITY = "a pose that is the identity is a pose"


# ── 1 · the pose of the new instance ────────────────────────────────────────

def test_the_parity_file_is_what_its_script_writes():
    assert (FIX / "epoch-instances-parity.json").read_text(encoding="utf-8") == _maker().text()


def test_the_pose_is_a_position_and_the_geometry_stays_one():
    g, _ = _load(MOVED)
    old, new = api.epoch_instances(g, "US12b")
    assert (old["geometry"], old["geometry_from"], old["placements"]) == ("US12_geo", "US12", [])
    assert (new["geometry"], new["geometry_from"]) == (None, "US12")
    (p,) = new["placements"]
    assert (p["model"], p["node_type"]) == ("US12b_posed", "semantic_shape")
    assert p["transform"]["position"] == [5.0, 2.0, 0.0]


def test_the_older_file_is_read_and_not_rewritten():
    name = "an older file: the pose on an RM bound to the unit"
    g, _ = _load(name)
    before = json.dumps(CASES[name]["graph"], sort_keys=True)
    (p,) = api.epoch_instances(g, "US12b")[1]["placements"]
    assert (p["model"], p["transform"]["position"][0]) == ("US12b_rm", 5.0)
    assert any(e.edge_type == "has_representation_model" and e.edge_source == "US12b" for e in g.edges)
    assert json.dumps(CASES[name]["graph"], sort_keys=True) == before


def test_with_both_forms_the_pose_on_the_proxy_is_in_force():
    rows = CASES["both forms: the pose on the proxy comes first"]["expect"]
    assert [p["model"] for p in rows[1]["placements"]] == ["US12b_posed", "US12b_rm"]


def test_a_geometry_of_its_own_ends_the_pose():
    row = CASES["a pose and, later, a geometry of its own: the pose no longer counts"]["expect"][1]
    assert (row["geometry"], row["geometry_from"], row["placements"]) == ("US12b_geo", "US12b", [])


def test_the_finds_keep_their_model():
    rows = CASES["a chain of finds: the position on the find's model"]["expect"]
    assert [[p["node_type"] for p in r["placements"]] for r in rows] == \
        [["representation_model_sf"], ["representation_model_sf"], []]
    assert {r["geometry_from"] for r in rows} == {"SF7c"}


def test_what_is_a_pose_alone():
    g, _ = _load(MOVED)
    assert is_pose_only(g, "US12b_posed")
    assert not is_pose_only(g, "US12_shape") and not is_pose_only(g, "nobody") and not is_pose_only(g, "US12")
    # the linked file taken away (a tombstone): what is left is the pose
    g.find_node_by_id("US12_shape").data["transform"] = {"position": [1, 0, 0], "angle_unit": "deg"}
    assert not is_pose_only(g, "US12_shape")
    api.remove_keeping_trace(g, "US12_glb", at="2026-12-27T18:00:00Z")
    assert is_pose_only(g, "US12_shape")
    # a shape with nothing at all is empty, not a pose
    e, _ = _load("a shape with neither geometry nor pose is an empty geometry, as before")
    assert not is_pose_only(e, "US12b_posed")


def test_the_state_of_the_proxy():
    g, _ = _load(MOVED)
    st = proxy_status.status(g, "US12b")
    assert (st["drawn"], st["state"]) == (True, "drawn")
    assert proxy_status.units_without_proxy(g) == []
    alone, _ = _load("a pose and no geometry in the chain: nothing to draw")
    assert set(proxy_status.units_without_proxy(alone)) == {"US12", "US12b"}
    assert proxy_status.hints(alone) == []


def test_the_3d_view_draws_it_and_the_others_skip_it():
    g, _ = _load(MOVED)
    assert {r["owner"]: r["empty"] for r in api.threed_instances(g)} == {"US12": False, "US12b": False}
    alone, _ = _load("a pose and no geometry in the chain: nothing to draw")
    assert [r["empty"] for r in api.threed_instances(alone)] == [True]
    # nobody reads a volume where there is none
    assert aton_semanticgraph(g)["nodes"] == {}
    assert api.scene_extent(g) is None
    assert set(proxy_files(g, None)) == {"US12"}


def test_the_footprint_comes_from_the_geometry_not_from_the_pose():
    g, _ = _load("a pose and, later, a geometry of its own: the pose no longer counts")
    assert proxy_geometry_property(g, "US12b") == "US12b_geo"
    m, _ = _load(MOVED)
    assert proxy_geometry_property(m, "US12b") == "US12b_pose"


def test_the_language_admits_it_without_a_warning():
    g, warnings = _load(MOVED)
    old, old_warnings = _load("an older file: the pose on an RM bound to the unit")
    assert not [w for w in warnings if "pose" in str(w).lower() or "shape" in str(w).lower()]
    said = json.dumps(api.validate(g), default=str)
    assert "US12b" not in said, said
    assert "has_representation_model" in json.dumps(api.validate(old), default=str)


@pytest.mark.parametrize("name", [MOVED, IDENTITY])
def test_the_pose_comes_back_from_em_json_and_from_the_rdf(name, tmp_path):
    g, _ = _load(name)
    want = api.epoch_instances(g, "US12b")
    path = tmp_path / "g.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    (back,) = RDFImporter().parse(str(path))
    assert is_pose_only(back, "US12b_posed")
    got = api.epoch_instances(back, "US12b")
    assert [(r["id"], r["geometry"], r["geometry_from"]) for r in got] == \
        [(r["id"], r["geometry"], r["geometry_from"]) for r in want]
    assert got[1]["placements"][0]["transform"]["position"] == want[1]["placements"][0]["transform"]["position"]


def test_the_datamodels_say_it():
    c = json.loads((CFG / "s3Dgraphy_connections_datamodel.json").read_text(encoding="utf-8"))["edge_types"]["changed_from"]
    assert "representation models with their own transform" not in c["description"]
    assert "SemanticShape carries only the transform" in c["description"]
    t = json.loads((CFG / "datamodel_translations.json").read_text(encoding="utf-8"))["edge_types"]["changed_from"]["description"]
    assert t["en"] == c["description"]
    for lang in ("it", "el", "he", "es", "pl", "ro", "fr", "de"):
        assert "has_representation_model_sf" in t[lang] and "SemanticShape" in t[lang], lang


# ── 2 · the Narrative ───────────────────────────────────────────────────────

def _story(link, cite="us1", url_on_rm=False):
    """An RM of an epoch, its model, a unit bound to the model by ``link``."""
    g = Graph(graph_id="story")
    g.add_node(EpochNode("ep", "Fase 1", 0, 100))
    g.add_node(StratigraphicUnit("us1", "US 1"))
    g.add_node(StratigraphicUnit("us2", "US 2"))
    g.add_node(RepresentationModelNode("rm", "Il colonnato"))
    g.add_edge("e1", "ep", "rm", "has_representation_model")
    if url_on_rm:
        g.find_node_by_id("rm").data["url"] = "scene.gltf"
        place = "rm"
    else:
        api.add_resource(g, resource_id="glb", name="scene.glb", kind="3d_model", files=[{"path": "scene.glb"}])
        g.add_edge("e2", "rm", "glb", "has_linked_resource")
        place = "glb"
    if link in ("annotation", "measure"):
        quale = "geometry" if link == "annotation" else "thickness"
        g.add_node(PropertyNode("p", quale, value="0.6", property_type=quale))
        g.add_node(ExtractorNode("x", "D.01.01"))
        g.add_node(AnnotationRegionNode("r", "r", geometry_kind="point", coords=[[0, 0, 0]], crs="model"))
        for i, (s, t, et) in enumerate((("us1", "p", "has_property"), ("p", "x", "has_data_provenance"),
                                        ("x", "r", "extracted_from"), ("r", place, "is_on_resource"))):
            g.add_edge(f"a{i}", s, t, et)
    elif link == "document":
        g.add_node(DocumentNode("doc", "D.01"))
        g.add_edge("d1", "doc", "rm", "has_representation_model")
        g.add_edge("d2", "us1", "doc", "has_documentation")
    elif link == "linked":
        g.add_edge("l1", "us1", place, "has_linked_resource")
    elif link == "old":
        g.add_edge("o1", "us1", "rm", "has_representation_model")
    n = NarrativeNode("n", name="Il racconto")
    g.add_node(n)
    n.add_chapter("Uno").add_embed(cite, "us")
    return g


LINKS = ("annotation", "measure", "document", "linked", "old")


# an RM with its file in its own url has no resource a unit could link
@pytest.mark.parametrize("link,url_on_rm", [(x, u) for u in (False, True) for x in LINKS
                                            if not (u and x == "linked")])
def test_a_unit_visible_in_the_model_explains_it(link, url_on_rm):
    assert api.unexplained_reconstructions(_story(link, url_on_rm=url_on_rm)) == []
    # the other unit is told: the model is still to explain, and its unit is named
    (row,) = api.unexplained_reconstructions(_story(link, cite="us2", url_on_rm=url_on_rm))
    # (the document that publishes the RM was listed before too)
    assert row["id"] == "rm" and set(row["represents"]) - {"doc"} == {"ep", "us1"}


def test_a_unit_the_model_does_not_show_explains_nothing():
    (row,) = api.unexplained_reconstructions(_story("none"))
    assert row["represents"] == ["ep"]


def test_the_model_of_a_find_is_read_too():
    g = _story("measure", cite="us2")
    g.add_node(RepresentationModelSpecialFindNode("rmsf", "Il capitello"))
    g.add_edge("s1", "rmsf", "glb", "has_linked_resource")
    rows = {r["id"]: r["represents"] for r in api.unexplained_reconstructions(g)}
    assert rows == {"rm": ["ep", "us1"], "rmsf": ["us1"]}
