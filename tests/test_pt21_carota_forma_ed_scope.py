"""MICRO-PT21 (E.D., 8 Dec 2026, answers to MICRO-PT19: «tutto quanto») — THE
CORE IN E.D.'S FORM AND THE SCOPE OF A QUALE.

* the qualia declare ``scope`` = ``unit`` | ``act``: a property of scope act
  (type of evidence, depth along the core, time referred to, parameters of a
  computation) keeps its provenance only, is never tied to a unit and is not
  «to link»;
* the collar (position, height) and the axis (inclination) of a sounding are
  READINGS of the record (the head, the axis), not properties of the
  document;
* a PLACE COMBINER (head + axis + reading) writes on the unit — the USD of
  the tract — its position (one value, a point with its CRS) and, from
  depths, its heights, with provenance from the combiner;
* the files of MICRO-PT18 migrate, the numbers do not change.
"""
import csv
import json
import math

import pytest

from s3dgraphy import extractors_space as XS
from s3dgraphy import paleosurface as G
from s3dgraphy import readings as R
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.extractor_node import ExtractorNode
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import DocumentaryStratigraphicUnit

CRS = "EPSG:3004"
C30 = math.cos(math.radians(30))


def _graph():
    g = Graph("PT21", name="banco PT21")
    g.add_node(EpochNode("EP.GEO", "Non antropico", -100000, -1000))
    g.add_node(EpochNode("EP.TA", "Tardoantico", 300, 600))
    return g


def _edges(g):
    return {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges}


# ── 1. the scope of a quale ─────────────────────────────────────────────────

def test_the_vocabulary_declares_the_scope():
    from s3dgraphy.nodes.base_node import load_json_mapping
    q = load_json_mapping("em_qualia_types.json")
    assert q["metadata"]["version"] == "1.6.43"
    assert "scope_rule" in q["metadata"]
    for qid in ("evidence_type_max", "evidence_type_min", "depth_top", "depth_bottom", "refers_to_time",
                "computation_parameter", "computation_descriptor"):
        assert R.scope_of(qid) == "act", qid
    for qid in ("elevation_max_absolute", "elevation_min_absolute", "absolute_position", "elevation",
                "orientation", "evidence_category"):
        assert R.scope_of(qid) == "unit", qid
    assert R.scope_of("height") == "unit"                    # undeclared = unit
    ap = next(x for c in q["qualia_categories"] for s in c["subcategories"].values() for x in s["qualia"]
              if x["id"] == "absolute_position")
    assert ap["coordinate_system"]["components"] == ["x", "y"] and "crs" in ap["attributes"]


def test_an_act_quale_is_never_tied_to_the_unit_nor_to_link():
    g = _graph()
    g.add_node(DocumentNode("PUB", "Gatti 1902"))
    x = "PUB.A7.x"
    g.add_node(ExtractorNode(x, "A7"))
    g.add_edge(f"{x}__extracted_from__PUB", x, "PUB", "extracted_from")
    R.write_spot(g, x, type_max="PQ2", category="TA", depth_top=3.2)
    R.assert_reading(g, x, "elevation_max_absolute", 18.4)
    R.assert_reading(g, x, R.REFERS_QUALE, {"from_epoch": "EP.TA", "to_epoch": "EP.TA", "set_by": "hand"})
    todo = {r["quale"] for r in R.unlinked_readings(g)}
    assert todo == {"evidence_category", "elevation_max_absolute"}
    g.add_node(DocumentaryStratigraphicUnit("USD1", "TA"))
    # even asked by name, an act quale is not tied
    added = R.link_reading(g, x, "USD1", qualia=["evidence_type_max", "depth_top", R.REFERS_QUALE,
                                                 "evidence_category", "elevation_max_absolute"])
    tied = {t for _s, _t, t in [(e.edge_source, e.edge_type, e.edge_target) for e in g.edges
                                 if e.edge_source == "USD1" and e.edge_type == "has_property"]}
    assert tied == {f"{x}.evidence_category", f"{x}.elevation_max_absolute"} and len(added) == 2
    assert R.unlinked_readings(g) == []
    # the edges of MICRO-PT18 that tied an act quale are removed by the migration
    g.add_edge("old", "USD1", f"{x}.evidence_type_max", "has_property")
    assert R.unlink_act(g) == ["old"]
    assert R.readings_of(g, x)["evidence_type_max"]["units"] == []


# ── 2. the core in E.D.'s form ──────────────────────────────────────────────

def _inclined_csv(tmp_path):
    p = tmp_path / "incl.csv"
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["id", "x", "y", "boccaforo", "incl", "azim", "ta_top", "ta_bot", "n_ta", "geo"])
        # inclined 30° towards east; a vertical one beside
        w.writerow(["S1", "100", "200", "50", "30", "90", "10", "12", "PQ1", "20"])
        w.writerow(["S2", "300", "400", "40", "", "", "2", "3", "PQ2", "5"])
    m = {"name": "incl", "kind": "spot_heights", "source_settings": {"format_type": "csv"},
         "spot_heights": {"prefix": "i", "crs": CRS, "record": {"id": "id"},
                          "position": {"x": "x", "y": "y", "inclination": "incl", "azimuth": "azim"},
                          "reference": {"column": "boccaforo", "collar": True}, "heights": "depth",
                          "categories": [{"key": "TA", "columns": {"max": "ta_top", "min": "ta_bot",
                                                                   "type_max": "n_ta"}, "epoch": "EP.TA"},
                                         {"key": "GEO", "columns": {"max": "geo"}, "epoch": "EP.GEO"}]}}
    return p, m


def test_the_core_in_eds_form_from_the_mapped_import(tmp_path):
    from s3dgraphy.importer import spot_heights as S
    p, m = _inclined_csv(tmp_path)
    assert S.validate(m)["ok"], S.validate(m)
    g = _graph()
    rep = S.run(g, m, str(p))
    assert rep["extractors"] == 4 and rep["placed"] == 4
    e = _edges(g)
    # the collar and the axis are READINGS of the record, not properties of the document
    assert ("i.S1.head", "extracted_from", "i.S1") in e and ("i.S1.axis", "extracted_from", "i.S1") in e
    assert not [t for s, k, t in e if s == "i.S1" and k == "has_property" and "field" not in t]
    hr = R.readings_of(g, "i.S1.head")
    assert hr["absolute_position"]["value"] == [100.0, 200.0] and hr["absolute_position"]["crs"] == CRS
    assert hr["elevation"]["value"] == 50.0 and hr["absolute_position"]["units"] == []
    assert R.readings_of(g, "i.S1.axis")["orientation"]["value"] == {"inclination": 30.0, "azimuth": 90.0}
    assert g.find_node_by_id("i.S2.axis") is None                    # vertical: no axis read
    assert R.is_place_reading(g, "i.S1.head") and R.is_place_reading(g, "i.S1.axis")
    # the extractor stays on the record (one representation): no region
    assert ("i.S1.TA.x", "extracted_from", "i.S1") in e and g.find_node_by_id("i.S1.TA.r") is None
    # the place combiner: head + axis + reading → on the USD of the tract
    c = R.place_combiner_of(g, "i.S1.TA.x")
    assert c == "i.S1.TA.x.place" and type(g.find_node_by_id(c)).__name__ == "CombinerNode"
    assert {t for s, k, t in e if s == c and k == "combines"} == {"i.S1.head", "i.S1.axis", "i.S1.TA.x"}
    pos = g.find_node_by_id("i.S1.TA.absolute_position")
    assert pos.value == pytest.approx([105.0, 200.0]) and pos.data["crs"] == CRS
    assert ("i.S1.TA", "has_property", "i.S1.TA.absolute_position") in e
    assert ("i.S1.TA.absolute_position", "has_data_provenance", c) in e
    # the heights from depths are the combiner's, not the reading's
    zt = g.find_node_by_id("i.S1.TA.elevation_max_absolute")
    zb = g.find_node_by_id("i.S1.TA.elevation_min_absolute")
    assert zt.value == pytest.approx(50 - 10 * C30, abs=1e-3) and zb.value == pytest.approx(50 - 12 * C30, abs=1e-3)
    assert ("i.S1.TA.elevation_max_absolute", "has_data_provenance", c) in e
    assert ("i.S1.TA.elevation_max_absolute", "has_data_provenance", "i.S1.TA.x") not in e
    assert ("i.S1.TA", "has_property", "i.S1.TA.elevation_max_absolute") in e
    # what the reading states: depth and type of the act (never tied), category of the unit
    rd = R.readings_of(g, "i.S1.TA.x")
    assert rd["depth_top"]["value"] == 10.0 and rd["depth_top"]["units"] == []
    assert rd["evidence_type_max"]["units"] == [] and rd["refers_to_time"]["units"] == []
    assert rd["evidence_category"]["units"] == ["i.S1.TA"]
    assert "elevation_max_absolute" not in rd
    # the vertical core: position = the collar's E, N
    assert g.find_node_by_id("i.S2.TA.absolute_position").value == [300.0, 400.0]
    # nothing «to link», no key in data
    assert R.unlinked_readings(g) == [] and R.data_keys(g) == []
    # the readers: same place and heights as before
    w = R.reading_position(g, "i.S1.TA.x")
    assert w["top"] == pytest.approx([105.0, 200.0, 50 - 10 * C30], abs=1e-3)
    assert w["bottom"] == pytest.approx([106.0, 200.0, 50 - 12 * C30], abs=1e-3)
    sp = {s["extractor"]: s for s in G.spot_heights(g)}
    assert sp["i.S1.TA.x"]["z"] == pytest.approx(50 - 10 * C30, abs=1e-3)
    assert sp["i.S1.TA.x"]["units"] == ["i.S1.TA"] and sp["i.S1.TA.x"]["collar"] == 50.0
    items = {i["extractor"]: i for i in XS.placed_extractors(g)["items"]}
    assert items["i.S1.TA.x"]["track"][0] == pytest.approx(w["top"])
    assert items["i.S1.TA.x"]["top"] == pytest.approx(50 - 10 * C30, abs=1e-3)
    # the head is drawn at its collar, not at 0
    assert items["i.S1.head"]["vertices"][0] == pytest.approx([100.0, 200.0, 50.0])
    # importing again changes nothing
    n0, e0 = len(g.nodes), len(g.edges)
    S.run(g, m, str(p))
    assert (len(g.nodes), len(g.edges)) == (n0, e0)


def test_absolute_heights_stay_read_and_the_combiner_writes_the_place(tmp_path):
    from s3dgraphy.importer import spot_heights as S
    p = tmp_path / "abs.csv"
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["id", "x", "y", "boccaforo", "ta"])
        w.writerow(["S1", "100", "200", "50", "41.5"])
    m = {"name": "abs", "kind": "spot_heights", "source_settings": {"format_type": "csv"},
         "spot_heights": {"prefix": "a", "crs": CRS, "record": {"id": "id"}, "position": {"x": "x", "y": "y"},
                          "reference": {"column": "boccaforo", "collar": True}, "heights": "absolute",
                          "categories": [{"key": "TA", "columns": {"max": "ta"}, "epoch": "EP.TA"}]}}
    g = _graph()
    S.run(g, m, str(p))
    e = _edges(g)
    c = R.place_combiner_of(g, "a.S1.TA.x")
    assert ("a.S1.TA.elevation_max_absolute", "has_data_provenance", "a.S1.TA.x") in e     # read
    assert ("a.S1.TA.elevation_max_absolute", "has_data_provenance", c) not in e
    assert ("a.S1.TA.absolute_position", "has_data_provenance", c) in e
    assert g.find_node_by_id("a.S1.TA.absolute_position").value == [100.0, 200.0]


def test_a_reading_with_no_unit_leaves_the_place_to_link():
    g = _graph()
    g.add_node(DocumentNode("D1", "S1"))
    R.set_head(g, "D1", position=[1.0, 2.0, 10.0], crs=CRS)
    x = "D1.TA.x"
    g.add_node(ExtractorNode(x, "TA"))
    g.add_edge(f"{x}__extracted_from__D1", x, "D1", "extracted_from")
    R.write_spot(g, x, type_max="PQ1", category="TA", depth_top=2.0)
    got = R.declare_place(g, x)
    assert got["combiner"] == "D1.TA.x.place"
    todo = {(r["quale"], r["extractor"]) for r in R.unlinked_readings(g)}
    assert ("absolute_position", "D1.TA.x.place") in todo and ("elevation_max_absolute", "D1.TA.x.place") in todo
    assert ("evidence_category", x) in todo
    assert not any(r["extractor"] == "D1.head" for r in R.unlinked_readings(g))


# ── 3. the migration of the files of MICRO-PT18 ─────────────────────────────

def _pt18_graph():
    """A file in the form of MICRO-PT18: the collar [E, N, Z] and the axis as
    properties of the DOCUMENT, every reading tied to its unit."""
    g = _graph()
    g.add_node(DocumentNode("sond.S1", "S1", data={"borehole": {"table": "t", "row": 2}}))

    def prop(pid, q, v, **attrs):
        g.add_node(PropertyNode(pid, q, value=v, property_type=q, data={"property_type": q, "value": v, **attrs}))

    def edge(a, b, t):
        g.add_edge(f"{a}__{t}__{b}", a, b, t)
    g.add_node(ExtractorNode("sond.S1.head", "S1 · testa"))
    edge("sond.S1.head", "sond.S1", "extracted_from")
    prop("sond.S1.absolute_position", "absolute_position", [100.0, 200.0, 50.0], crs=CRS)
    prop("sond.S1.orientation", "orientation", {"inclination": 30.0, "azimuth": 90.0}, unit="deg")
    prop("sond.S1.field.ATTGEO", "record_field", 8.0, field="ATTGEO")
    for pid in ("sond.S1.absolute_position", "sond.S1.orientation", "sond.S1.field.ATTGEO"):
        edge("sond.S1", pid, "has_property")
        edge(pid, "sond.S1.head", "has_data_provenance")
    for key, d, code, ep in (("TA", 10.0, "PQ1", "EP.TA"), ("GEO", 20.0, "PQ2", "EP.GEO")):
        x, u = f"sond.S1.{key}.x", f"sond.S1.{key}"
        g.add_node(ExtractorNode(x, f"S1 · {key}", data={"record": {"table": "t", "row": 2}}))
        edge(x, "sond.S1", "extracted_from")
        g.add_node(DocumentaryStratigraphicUnit(u, f"S1 {key}"))
        edge(u, ep, "has_first_epoch")
        z = round(50.0 - d * C30, 3)
        prop(f"{u}.elevation_max_absolute", "elevation_max_absolute", z, qualifier="<=" if key == "GEO" else None)
        edge(f"{u}.elevation_max_absolute", x, "has_data_provenance")
        for q, v in (("evidence_type_max", code), ("evidence_category", key), ("depth_top", d),
                     ("refers_to_time", {"from_epoch": ep, "to_epoch": ep, "set_by": "import"})):
            prop(f"{x}.{q}", q, v)
            edge(f"{x}.{q}", x, "has_data_provenance")
        for q in ("elevation_max_absolute",):
            edge(u, f"{u}.{q}", "has_property")
        for q in ("evidence_type_max", "evidence_category", "depth_top", "refers_to_time"):
            edge(u, f"{x}.{q}", "has_property")
    return g


def _numbers(g):
    return {s["extractor"]: (tuple(round(c, 6) for c in s["position"]), s["z"], s["code"], s["category"],
                             tuple(s["units"]), s["collar"])
            for s in G.spot_heights(g)}


def test_the_migration_of_pt18_keeps_every_number(tmp_path):
    g = _pt18_graph()
    before = _numbers(g)
    head_before = R.head_of(g, "sond.S1")
    rep = R.migrate(g)
    assert rep["heads"] == 1 and rep["axes"] == 1 and rep["places"] == 2 and rep["heights_moved"] == 2
    assert rep["unlinked_act"] == 6                     # type, depth, time × 2 readings
    e = _edges(g)
    assert g.find_node_by_id("sond.S1.absolute_position") is None
    assert g.find_node_by_id("sond.S1.orientation") is None
    assert ("sond.S1", "has_property", "sond.S1.field.ATTGEO") in e            # the kept field stays
    h = R.head_of(g, "sond.S1")
    assert {k: h[k] for k in ("position", "crs", "inclination", "azimuth", "fields")} == \
        {k: head_before[k] for k in ("position", "crs", "inclination", "azimuth", "fields")}
    c = "sond.S1.TA.x.place"
    assert ("sond.S1.TA.elevation_max_absolute", "has_data_provenance", c) in e
    assert ("sond.S1.TA.elevation_max_absolute", "has_data_provenance", "sond.S1.TA.x") not in e
    assert g.find_node_by_id("sond.S1.GEO.elevation_max_absolute").data["qualifier"] == "<="
    assert g.find_node_by_id("sond.S1.TA.absolute_position").value == pytest.approx([105.0, 200.0])
    assert R.unlinked_readings(g) == []
    assert _numbers(g) == before                                              # no number changes
    # idempotent
    n0, e0 = len(g.nodes), len(g.edges)
    again = R.migrate(g)
    assert (len(g.nodes), len(g.edges)) == (n0, e0) and again["places"] == 0 and again["heads"] == 0
    # round trip em.json
    from s3dgraphy.exporter.emjson_exporter import export_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    out = tmp_path / "pt21.em.json"
    export_emjson(g, str(out))
    g2, _w = parse_emjson(json.loads(out.read_text(encoding="utf-8")))
    assert _numbers(g2) == before
    assert R.place_combiner_of(g2, "sond.S1.TA.x") == c


def test_refers_to_written_by_hand_is_not_tied(tmp_path):
    g = _pt18_graph()
    R.migrate(g)
    got = XS.set_refers_to(g, ["sond.S1.TA.x"], start=350, end=450)
    assert got["written"] == ["sond.S1.TA.x"]
    assert R.readings_of(g, "sond.S1.TA.x")["refers_to_time"]["units"] == []
    assert XS.refers_to_of(g, "sond.S1.TA.x")["from"] == 350


# ── 4. no «extruded» on the extractors: the core is the USD's ────────────────

def test_the_visual_rules_have_no_extruded_extractor():
    from s3dgraphy.nodes.base_node import load_json_mapping
    vr = load_json_mapping("em_visual_rules.json")
    assert vr["version"] in ("1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "1.6.63" in vr["_changelog"]  # 1.6.64 MICRO-PT22
    ex = vr["render_modes"]["extractors_in_space"]
    assert ex["draw_as"]["options"] == ["glyph"] and ex["draw_as"]["aliases"]["extruded"] == "glyph"
    assert "extruded" not in ex["draw_as"] and ex["colour_on"] == ["stroke"]
    # the glyph is the pictogram of the Matrix (MICRO-PT19), not the yEd pentagon
    assert ex["glyph"]["key"] == "extractor" and ex["glyph"]["source"] == "src/2D/extractor.svg"
    # the «sigaretta» is the USD's: one cylinder per tract
    assert "USD" in vr["render_modes"]["core"]["_comment"]
