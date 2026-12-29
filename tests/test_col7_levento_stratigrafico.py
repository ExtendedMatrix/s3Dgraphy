"""MICRO-COL7 (E.D., 28 Dec 2026): the stratigraphic event (SE).

1 · Its dates date the passage: the older unit ends when it begins, the newer is
born when it ends; being below it ends nothing.
2 · In RDF an event that produces a unit is also an A4 with AP7_produced.
3 · Its simulation is a document; the moving bodies are its semantic shape; the
names in the glb say which pieces were found.
5 · The glyph: an hourglass.
"""
import importlib.util
import json
import pathlib

import pytest

from s3dgraphy import api, cidoc_registry
from s3dgraphy.attribution import dating_warnings
from s3dgraphy.graph import Graph
from s3dgraphy.resolvers.property_resolver import get_rule
from s3dgraphy.resolvers.provenance import resolve_provenance
from s3dgraphy.simulation import glb_motion, simulation_pieces
from s3dgraphy.unit_life import closed_by, life_table, passages, unit_life, unit_state

FIX = pathlib.Path(__file__).resolve().parent / "fixtures"
CFG = pathlib.Path(api.__file__).parent / "JSON_config"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, FIX / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CASE = _load("event_with_simulation")
MAKER = _load("make_event_passage_parity")
PARITY = FIX / "event-passage-parity.json"
CASES = {c["name"]: c for c in json.loads(PARITY.read_text(encoding="utf-8"))["cases"]}


def _graph(name):
    g, _ = api.load_emjson({"version": "1.0", "active_graph_id": "g1",
                            "graphs": {"g1": json.loads(json.dumps(CASES[name]["graph"]))}})
    return g


# ── 1 · the passage ─────────────────────────────────────────────────────────

def test_the_parity_file_is_what_the_library_says():
    assert PARITY.read_text(encoding="utf-8") == MAKER.text()


@pytest.mark.parametrize("name, older, end, kind, newer, born", [
    ("an event without dates: as after COL6", "VSF1", 300, "successor", "USM2", 300),
    ("a start alone counts for both", "VSF1", 410, "event", "USM2", 410),
    ("an end alone counts for both", "VSF1", 410, "event", "USM2", 410),
    ("start and end: in progress between the two", "VSF1", 410, "event", "USM2", 415),
    ("a real unit is closed the same way", "US1", 410, "event", "USM2", 415),
    ("the sequence written with is_before, the arc with changed_to", "VSF1", 410, "event", "USM2", 415),
    ("both born in one epoch, the newer undated", "VSF1", 410, "event", "USM2", 415),
    ("no changed_from: the event destroys nothing", "VSF1", 300, "epoch_limit", "USM2", 415),
    ("changed_from and an event not between the two", "VSF1", 300, "successor", "USM2", 415),
    ("the event before the epoch of the newer: set aside, said", "VSF1", 300, "successor", "USM2", 300),
    ("two events between the two units", "VSF1", 410, "event", "USM2", 420),
    ("a chain: two events, three units", "USM2", 700, "event", "US3", 705),
])
def test_the_event_dates_the_end_and_the_beginning(name, older, end, kind, newer, born):
    g = _graph(name)
    before = (len(g.nodes), len(g.edges))
    life, chron = unit_life(g, older), g.chronology()
    assert (life["end_value"], life["end_kind"]) == (end, kind)
    assert chron[older]["end"] == end and chron[newer]["start"] == born
    if kind == "event":
        assert chron[older]["end_rule"] == chron[newer]["start_rule"] == "event"
        assert closed_by(g, older) == newer                     # the same matter, still
        node = g.find_node_by_id(newer)
        assert resolve_provenance(g, node, get_rule("absolute_time_start"))["value"] == born
    assert (len(g.nodes), len(g.edges)) == before                # computed, nothing written


def test_an_event_above_a_unit_does_not_destroy_it():
    g = _graph("an event above many units: only the one that changed ends")
    assert unit_life(g, "US9")["status"] == "still_existing"
    assert unit_life(g, "US1")["end_kind"] == "event"
    assert g.chronology()["US9"]["end"] is None
    # nor does it shorten a virtual unit that outlives it: the event is a terminus
    nodes, edges = zip(*[MAKER.unit("USV1", "USVs", "late"), MAKER.event(start=410), MAKER.link("SE1", "USV1")])
    doc = {"graph_id": "g1", "name": "g", "nodes": MAKER.EPOCHS + sum(nodes, []), "edges": sum(edges, [])}
    g, _ = api.load_emjson({"version": "1.0", "active_graph_id": "g1", "graphs": {"g1": doc}})
    assert g.chronology()["USV1"]["end"] == 600


@pytest.mark.parametrize("name, end, kind", [
    ("a BR linked to the event closes the unit", 410, "event"),
    ("a BR without epoch linked to the event", 410, "event"),
    ("a BR with a date of its own is kept", 450, "dated"),
    ("a BR not linked to the event", 600, "epoch_limit"),
    ("a unit with no birth, its BR linked to the event", 410, "event"),
    ("the event outside the epoch of the BR: set aside, said", 600, "epoch_limit")])
def test_a_continuity_linked_to_the_event(name, end, kind):
    g = _graph(name)
    life = unit_life(g, "US1")
    assert (life["end_value"], life["end_kind"]) == (end, kind)
    assert g.chronology()["US1"]["end"] == end


def test_the_state_between_the_beginning_and_the_end():
    g = _graph("start and end: in progress between the two")
    g.find_node_by_id("SE1").name = "the fire"
    said = {y: [unit_state(g, u, y)["state"] for u in ("VSF1", "USM2")] for y in (409, 410, 414, 415)}
    assert said == {409: ["alive", "not_yet"], 410: ["in_progress"] * 2, 414: ["in_progress"] * 2,
                    415: ["ended", "alive"]}
    assert api.unit_state(g, "VSF1", 412)["label"] == "in corso: the fire"
    # one date: no time in between
    g = _graph("a start alone counts for both")
    assert [unit_state(g, u, 410)["state"] for u in ("VSF1", "USM2")] == ["ended", "alive"]


@pytest.mark.parametrize("name, rule", [
    ("the event before the epoch of the newer: set aside, said", "event_outside_epoch"),
    ("the event before the older begins: set aside, said", "event_outside_epoch"),
    ("the event outside the epoch of the BR: set aside, said", "event_outside_epoch"),
    ("the event ends before it begins: not used, said", "event_ends_before_it_begins"),
    ("a start written on the newer is kept, and said", "event_and_own_start"),
    ("a BR with a date of its own is kept", "event_and_continuity")])
def test_a_contradiction_is_said_and_nothing_is_corrected(name, rule):
    g = _graph(name)
    before = json.dumps(CASES[name]["graph"], sort_keys=True)
    warnings = []
    g.chronology(warnings=warnings)
    assert [w["rule"] for w in dating_warnings(g)] == [rule]
    assert sum(w.startswith("[chronology event]") for w in warnings) == 1
    assert json.dumps(CASES[name]["graph"], sort_keys=True) == before


def test_the_event_keeps_its_own_date_and_is_not_a_unit():
    g = _graph("a start alone counts for both")
    chron = g.chronology()
    assert (chron["SE1"]["start"], chron["SE1"]["end"], chron["SE1"]["start_rule"]) == (410, 410, "written")
    assert "SE1" not in life_table(g) and "SE" not in Graph.CHRONOLOGY_TYPES
    end = resolve_provenance(g, g.find_node_by_id("SE1"), get_rule("absolute_time_end"))
    assert (end["value"], end["level"]) == (410, "node")
    assert unit_state(g, "SE1", 410)["state"] == "unknown"


def test_the_event_is_not_visible_in_a_model():
    from s3dgraphy.visible_in import _Index
    ix = _Index(CASE.graph())
    assert ix.is_unit("USM1") and not ix.is_unit("SE1")


# ── 2 · CRMarchaeo ──────────────────────────────────────────────────────────

def _sparql(g, triple):
    from rdflib import ConjunctiveGraph, Graph as Rdf
    ttl = api.project_ttl(g)
    store = Rdf()
    store.parse(data=ttl, format="turtle")
    prefixes = "".join(f"PREFIX {p}: <{ns}>\n" for p, ns in (
        ("crmarchaeo", "http://www.cidoc-crm.org/extensions/crmarchaeo/"),
        ("crmsci", "http://www.cidoc-crm.org/extensions/crmsci/"), ("dcterms", "http://purl.org/dc/terms/")))
    return sorted(tuple(str(x) for x in row) for row in store.query(prefixes + triple))


GENESIS = "SELECT ?s WHERE {?e a crmarchaeo:A4_Stratigraphic_Genesis; dcterms:identifier ?s}"
# MICRO-CID6: the newer is an instance of the older, what the event produced is its embedding there
PRODUCED = "SELECT ?s ?o WHERE {?e crmarchaeo:AP7_produced/crmarchaeo:AP18_is_embedding_of ?n. ?e dcterms:identifier ?s. ?n dcterms:identifier ?o}"
ALTERED = "SELECT ?s ?o WHERE {?e crmsci:O18_altered ?n. ?e dcterms:identifier ?s. ?n dcterms:identifier ?o}"
DISTURBED = "SELECT ?s ?o WHERE {?e crmarchaeo:AP8_disturbed ?n. ?e dcterms:identifier ?s. ?n dcterms:identifier ?o}"


def test_domain_and_range_in_the_registry():
    r = cidoc_registry
    assert r.is_a("crmarchaeo:A4_Stratigraphic_Genesis", "crmarchaeo:A5_Stratigraphic_Modification")
    assert r.domain_of("crmarchaeo:AP7_produced") == ["crmarchaeo:A4_Stratigraphic_Genesis"]
    assert r.range_of("crmarchaeo:AP7_produced") == ["crmarchaeo:A8_Stratigraphic_Unit"]
    assert r.range_of("crmsci:O18_altered") == ["crm:E18_Physical_Thing"]


def test_an_event_that_produces_a_unit_is_also_a_genesis():
    g = CASE.graph()
    assert _sparql(g, GENESIS) == [("SE1",)]
    assert _sparql(g, PRODUCED) == [("SE1", "USM1")]
    assert _sparql(g, ALTERED) == [("SE1", "VSF1")]             # a VSF is an E19, not an A8
    assert _sparql(g, DISTURBED) == []
    real = _graph("a real unit is closed the same way")
    assert _sparql(real, DISTURBED) == [("SE1", "US1")] and _sparql(real, ALTERED) == []


def test_the_dates_are_not_needed_but_the_passage_is():
    assert _sparql(_graph("an event without dates: as after COL6"), PRODUCED) == [("SE1", "USM2")]
    for name in ("no changed_from: the event destroys nothing", "changed_from and an event not between the two"):
        assert _sparql(_graph(name), GENESIS) == [] == _sparql(_graph(name), PRODUCED)


def test_the_round_trip_adds_no_edge():
    from s3dgraphy.importer.rdf_importer import import_rdf
    g = CASE.graph()
    (back, *_), _warnings = import_rdf(api.project_ttl(g))

    def edges(graph):
        return sorted((e.edge_source, e.edge_type, e.edge_target) for e in graph.edges
                      if {e.edge_source, e.edge_target} & {"SE1", "USM1", "VSF1"}
                      and e.edge_type not in ("has_property", "has_first_epoch", "is_part_of", "has_semantic_shape"))
    assert edges(back) == edges(g) == [
        ("SE1", "is_after", "VSF1"), ("USM1", "changed_from", "VSF1"), ("USM1", "is_after", "SE1")]


# ── 3 · the simulation ──────────────────────────────────────────────────────

def test_the_pieces_found_and_the_pieces_hypothesised():
    g = CASE.graph()
    before = (len(g.nodes), len(g.edges))
    said = simulation_pieces(g, "SE1", CASE.animated_glb())
    assert [(f["name"], f["node"], f["in_unit"]) for f in said["found"]] == [
        ("SF1", "SF1", True), ("SF2", "SF2", True), ("SF3", "SF3", True)]
    assert said["hypothesised"] == ["piece_a", "piece_b"] and said["still"] == ["floor"]
    assert [m["name"] for m in said["missing"]] == ["SF4"] and said["units"] == ["USM1"]
    assert said["duration"] == 2.0 and len(said["clips"]) == 5
    assert (len(g.nodes), len(g.edges)) == before              # a hypothesised piece is no node


def test_a_name_is_compared_whole(tmp_path):
    g = CASE.graph()
    glb = CASE.animated_glb((("SF1.001", 1.0), (" SF2 ", 1.0)), still=None)
    (tmp_path / "s.glb").write_bytes(glb)
    said = api.simulation_pieces(g, "SE1", tmp_path / "s.glb")
    assert [f["node"] for f in said["found"]] == ["SF2"] and said["hypothesised"] == ["SF1.001"]
    with pytest.raises(ValueError):
        simulation_pieces(g, "USM1", glb)


def test_a_glb_that_does_not_move():
    assert glb_motion(CASE.animated_glb((), still="floor")) == {
        "bodies": [{"name": "floor", "moving": False}], "duration": None, "clips": []}


def test_the_simulation_is_a_document_read_by_the_event_and_by_the_unit():
    g = CASE.graph()
    assert api.validate(g)["issues"] == []

    def read(unit):
        props = [e.edge_target for e in g.edges if e.edge_source == unit and e.edge_type == "has_property"]
        ex = [e.edge_target for e in g.edges if e.edge_source in props and e.edge_type == "has_data_provenance"]
        return [e.edge_target for e in g.edges if e.edge_source in ex and e.edge_type == "extracted_from"]
    assert read("SE1") == read("VSF1") == ["D1"]
    # the shape stays on the event itself: an event has no proxy to migrate
    assert ("SE1", "has_semantic_shape", "SS1") in {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges}


def test_the_files_and_the_act_of_the_simulation():
    g = CASE.graph()
    act = next(n for n in g.nodes if (getattr(n, "data", None) or {}).get("dtc_kind") == "simulation")
    assert act.data["parameters"] == CASE.PARAMETERS and act.data["software"][0]["version"] == "3.25"
    files = {n.data["url"]: (n.data["tier"], n.data["media_type"]) for n in g.nodes
             if getattr(n, "node_type", "") == "resource"}
    assert files == {"simulation.blend": ("master", "application/x-blender"),
                     "simulation.abc": ("master", "application/x-alembic"),
                     "simulation.glb": ("distribution", "model/gltf-binary")}


def test_the_datamodel_says_it():
    nodes = json.loads((CFG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    tr = json.loads((CFG / "datamodel_translations.json").read_text(encoding="utf-8"))
    rules = json.loads((CFG / "em_visual_rules.json").read_text(encoding="utf-8"))
    se = nodes["stratigraphic_nodes"]["StratigraphicNode"]["subtypes"]["SE"]
    assert "RepresentationModel" not in se["description"] and "has_semantic_shape" in se["description"]
    entry = tr["entries"]["StratigraphicEventNode"]["description"]
    for lang in ("en", "it", "el", "he", "es", "pl", "ro", "fr", "de"):
        assert "RepresentationModel" not in entry[lang] and "has_semantic_shape" in entry[lang]
        assert "(SE)" in tr["entries"]["SemanticShapeNode"]["description"][lang]
        assert tr["dtc_kinds"]["simulation"]["label"][lang]
    assert "simulation" in rules["dtc_kinds"]["process"]


# ── 5 · the glyph ───────────────────────────────────────────────────────────

def test_the_hourglass_in_the_icon_and_in_the_graph():
    rules = json.loads((CFG / "em_visual_rules.json").read_text(encoding="utf-8"))
    glyph, style = rules["2d_glyphs"]["SE"], rules["node_styles"]["SE"]["style"]
    assert (style["shape"], style["border_style"], style["border_color"]) == ("hourglass", "solid", "#2A8C8C")
    assert [(la["role"], la.get("fill") or la.get("stroke")) for la in glyph["layers"]] == [
        ("paper", "#FFFFFF"), ("accent", "#2A8C8C"), ("accent", "#2A8C8C")]
    upper, lower = glyph["layers"][0]["d"], glyph["layers"][1]["d"]
    assert "L48 64" in upper and lower.startswith("M48 64")      # the two touch at the vertex
    assert rules["2d_render_glyph_types"]["aspect"]["SE"] == glyph["aspect"]
