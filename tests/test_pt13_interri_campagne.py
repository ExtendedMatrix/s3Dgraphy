"""MICRO-PT13 (answers of E.D., 8 Dec 2026, morning, to the reports of
MICRO-PT10/11/12): ATTGEO read as «=» on the PQ1 and «≥» elsewhere; the
carta degli interri as the output of a combiner (raster + classes as polygons,
GeoPackage / GeoJSON, DTC); the anomalies GEO over anthropic flagged at
import; the overlies deduced inside a core reified in RDF and back; the
tension calibrated on a reference, its origin and the DTC card; the coring
campaign in the same form as a photogrammetric one."""
from __future__ import annotations

import json
import math
import os

import pytest

from s3dgraphy import paleosurface as P
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.base_node import load_json_mapping
from s3dgraphy.nodes.epoch_node import EpochNode

np = pytest.importorskip("numpy")

CRS = "EPSG:3004"


def _rows():
    """Nine boreholes on a 3×3 lattice 40 m apart: a present ground (collar)
    gently tilted, the geological (GEO) about 12 m under it; one borehole
    did not reach the geological (PQ2, its ATTGEO a minimum), one reads the
    geological ABOVE an ancient alluvial layer (an anomaly), two campaigns,
    one written in two cases."""
    out = []
    k = 0
    for j in range(3):
        for i in range(3):
            k += 1
            x, y = 1000.0 + 40 * i, 2000.0 + 40 * j
            bocc = 30.0 + 0.05 * i * 40 / 10 + 0.02 * j * 4
            geo = bocc - 12.0 - 0.5 * ((i + j) % 2)
            row = {"NOME": f"S{k}", "_x": x, "_y": y, "BOCCAF": round(bocc, 3), "GEO": round(geo, 3), "N_GEO": "PQ1",
                   "AL_A_MAX": 0.0, "AL_A_MIN": 0.0, "N_AL_ANT": "",
                   "ATTGEO": round(bocc - geo, 3),
                   "CAMPAGNA": "Metro C diagnostica" if k <= 4 else ("metro C  diagnostica" if k == 5 else "2006-2007")}
            out.append(row)
    # S9: the geological not reached, the hole ends 9 m under the collar
    out[8]["N_GEO"] = "PQ2"
    out[8]["GEO"] = round(out[8]["BOCCAF"] - 9.0, 3)
    out[8]["ATTGEO"] = 9.0
    # S5: GEO read above an ancient alluvial layer (a lens, or a mistake)
    out[4]["AL_A_MAX"] = round(out[4]["GEO"] - 1.0, 3)
    out[4]["AL_A_MIN"] = round(out[4]["GEO"] - 2.0, 3)
    out[4]["N_AL_ANT"] = "PQ1"
    return out


def _graph():
    g = Graph("PT13", name="banco PT13")
    g.add_node(EpochNode("EP.G", "Non antropico", -100000, -1000))
    g.add_node(EpochNode("EP.A", "Romano antico", -100, 250))
    g.add_node(EpochNode("EP.M", "Moderno", 1800, 2026))
    return g


def _imported(present=True, campaign=True):
    g = _graph()
    rows = _rows()
    cats = P.guess_categories(list(rows[0]), rows=rows)
    ep = P.propose_epochs(g, [c["key"] for c in cats] + [P.PRESENT_CATEGORY])
    for c in cats:
        c["epoch"] = ep[c["key"]]
    mp = {"name": "NOME", "collar": "BOCCAF", "keep": ["ATTGEO", "CAMPAGNA"], "categories": cats}
    if present:
        mp.update({"present": True, "present_epoch": ep[P.PRESENT_CATEGORY]})
    if campaign:
        mp["campaign"] = "CAMPAGNA"
    got = P.import_boreholes(g, rows, mp, crs=CRS, table="t.dbf")
    return g, got


def _georef(g, sx=1040.0, sy=2040.0):
    from s3dgraphy.nodes.geo_position_node import GeoPositionNode
    geo = next((n for n in g.nodes if n.node_type == "geo_position"), None)
    if geo is None:
        geo = GeoPositionNode("geo_PT13")
        g.add_node(geo)
    geo.data.update({"epsg": 3004, "shift_x": sx, "shift_y": sy, "shift_z": 0.0})
    return g


def _surfaces(g):
    spots = P.spot_heights(g)
    geo = P.write_interpolation(g, [s["extractor"] for s in spots if s["category"] == "GEO"], category="GEO",
                                epoch="EP.G", name="Tetto del geologico", crs=CRS, cell=10.0)
    att = P.write_interpolation(g, [s["extractor"] for s in spots if s["category"] == P.PRESENT_CATEGORY],
                                category=P.PRESENT_CATEGORY, epoch="EP.M", name="Piano attuale", crs=CRS, cell=10.0)
    return geo, att


# ── the datamodels ───────────────────────────────────────────────────────────

def test_the_datamodels_declare_what_pt13_writes():
    dm = load_json_mapping("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.67"  # 1.6.67 MICRO-PT16
    comb = dm["paradata_nodes"]["ParadataNode"]["subtypes"]["CombinerNode"]["properties"] \
        if "subtypes" in dm["paradata_nodes"].get("ParadataNode", {}) else None
    text = json.dumps(dm)
    assert '"burial_map"' in text and "params_origin" in text and '"record"' in text and '"campaign"' in text
    del comb
    rules = load_json_mapping("em_visual_rules.json")
    assert rules["version"] in ("1.6.58", "1.6.59", "1.6.60")  # 1.6.59 MICRO-PT14
    assert "map_algebra" in rules["dtc_kinds"]["process"]
    cor = rules["dtc_kinds"]["acquisition"]["coring"]
    assert cor["family"] == "capture" and cor["mapping"]["cidoc"] == "crm:E65_Creation"
    assert rules["render_modes"]["fill_map"]["ramp_ref"]["name"] == "burial"
    ramps = load_json_mapping("em_color_ramps.json")
    assert ramps["version"] == "1.1.0"
    assert ramps["ramps"]["sequential"]["burial"]["colors"] == rules["render_modes"]["fill_map"]["ramp"]
    assert P.burial_ramp() == ramps["ramps"]["sequential"]["burial"]["colors"]
    cdm = load_json_mapping("s3Dgraphy_connections_datamodel.json")
    assert cdm["s3Dgraphy_connections_model_version"] == "1.6.65"
    assert cdm["declared_source_assertion"]["also"][0]["edges"] == ["overlies"]
    tr = load_json_mapping("datamodel_translations.json")
    assert tr["version"] == "1.30"
    assert tr["dtc_kinds"]["map_algebra"]["label"]["it"] == "Algebra di mappe"
    assert tr["dtc_kinds"]["coring"]["label"]["it"] == "Campagna di carotaggio"


# ── import: the present ground, the campaigns, the anomalies ────────────────

def test_the_collar_is_read_as_the_present_ground():
    g, got = _imported()
    att = [s for s in P.spot_heights(g) if s["category"] == P.PRESENT_CATEGORY]
    assert len(att) == 9 and all(s["present"] and s["code"] == "PQ1" for s in att)
    s1 = next(s for s in att if s["document_name"] == "S1")
    assert s1["z"] == pytest.approx(30.0)
    # the present ground is no layer: no overlies from it
    assert not [e for e in g.edges if e.edge_type == "overlies" and ".ATT" in e.edge_source]
    # its USD lives in the present epoch proposed by the words
    u = next(e for e in g.edges if e.edge_type == "has_first_epoch" and e.edge_source.endswith(".ATT"))
    assert u.edge_target == "EP.M"


def test_a_natural_reading_over_an_anthropic_one_is_flagged_not_corrected():
    g, got = _imported()
    an = got["anomalies"]
    assert len(an) == 1 and an[0]["name"] == "S5"
    assert (an[0]["upper_category"], an[0]["lower_category"]) == ("GEO", "AL_A")
    e = g.find_edge_by_id(an[0]["edges"][0])
    assert e.edge_type == "overlies" and e.attributes["check"] == "to_verify"
    assert e.attributes["anomaly"] == "natural_over_anthropic"
    assert [a["edge"] for a in P.core_anomalies(g)] == an[0]["edges"]
    # importing again does not double the flag; a normal pair carries none
    P.core_stratigraphy(g)
    assert len(P.core_anomalies(g)) == 1


def test_the_coring_campaigns_have_the_form_of_a_photogrammetric_one():
    g, got = _imported()
    camps = {c["name"]: c for c in got["campaigns"]}
    assert set(camps) == {"Metro C diagnostica", "2006-2007"}
    assert camps["Metro C diagnostica"]["count"] == 5
    assert camps["Metro C diagnostica"]["forms"] == ["Metro C diagnostica", "metro C  diagnostica"]
    acq = g.find_node_by_id(camps["2006-2007"]["acquisition_id"])
    assert acq.node_type == "dtc_acquisition" and acq.data["dtc_kind"] == P.CAMPAIGN_KIND
    assert acq.data["campaign"] == "2006-2007" and acq.data["member_count"] == 4
    # the outputs are the RECORDS (resources), the documents reference them
    outs = [e.edge_target for e in g.edges if e.edge_type == "dtc_had_output" and e.edge_source == acq.node_id]
    assert outs and all(g.find_node_by_id(r).node_type == "resource" for r in outs)
    rec = g.find_node_by_id(outs[0])
    assert rec.data["record"]["table"] == "t.dbf"
    docs = [e.edge_source for e in g.edges if e.edge_type == "has_linked_resource" and e.edge_target == rec.node_id]
    assert docs and g.find_node_by_id(docs[0]).node_type == "document"
    read = {c["name"]: c["count"] for c in P.campaigns(g)}
    assert read == {"Metro C diagnostica": 5, "2006-2007": 4}
    # importing again does not make a second campaign
    P.import_boreholes(g, _rows(), {"name": "NOME", "collar": "BOCCAF", "categories": [], "campaign": "CAMPAGNA"},
                       crs=CRS, table="t.dbf", stratigraphy=False)
    assert {c["name"]: c["count"] for c in P.campaigns(g)} == read


def test_the_edges_of_the_campaign_are_allowed_by_the_connections_datamodel():
    g, _ = _imported()
    # an edge the connections datamodel does not allow is demoted with a warning
    bad = [w for w in g.warnings if "generic_connection" in w]
    assert not bad
    kinds = {e.edge_type for e in g.edges}
    assert {"dtc_had_output", "has_linked_resource", "overlies"} <= kinds


# ── ATTGEO: = on the PQ1, ≥ elsewhere ───────────────────────────────────────

def test_attgeo_is_equal_on_the_pq1_and_a_minimum_elsewhere():
    g, _ = _imported()
    geo, _att = _surfaces(g)
    chk = P.thickness_check(g, geo["unit_id"], field="ATTGEO")
    by = {r["name"]: r for r in chk["rows"]}
    assert by["S1"]["bound"] == "equal" and by["S1"]["status"] == "ok" and abs(by["S1"]["diff"]) < 0.05
    s9 = by["S9"]
    assert s9["bound"] == "at_least" and s9["code"] == "PQ2"
    # the surface passes about 12 m under the collar there: map ≥ 9, ok
    assert s9["map"] > 9.0 and s9["status"] == "ok"
    assert chk["equal"]["n"] == 8 and chk["at_least"]["n"] == 1 and chk["at_least"]["ok"] == 1
    # a minimum the map does not reach is «to verify»
    g.find_node_by_id(next(r["document"] for r in chk["rows"] if r["name"] == "S9")).data["borehole"]["fields"]["ATTGEO"] = 30.0
    chk2 = P.thickness_check(g, geo["unit_id"], field="ATTGEO")
    s9b = next(r for r in chk2["rows"] if r["name"] == "S9")
    assert s9b["status"] == "to_verify" and chk2["at_least"]["to_verify"] == 1


# ── the carta degli interri ─────────────────────────────────────────────────

def test_class_breaks_and_polygons_of_a_small_grid():
    # a 4×3 grid: two classes side by side and a hole of class 0 inside class 1
    z = [1, 1, 6, 6,
         6, 6, 6, 6,
         6, 1, 6, 6]
    grid = {"origin": [0.0, 0.0], "cell": 10.0, "nx": 4, "ny": 3, "z": [float(v) for v in z]}
    br = P.class_breaks(1.0, 6.0, 5.0)
    assert [b["label"] for b in br] == ["0–5 m", "5–10 m"]
    assert P.class_breaks(-2.0, 3.0, 5.0)[0]["class"] == -1
    polys = {p["class"]: p for p in P.class_polygons(grid, step=5.0)}
    assert polys[0]["cells"] == 3 and polys[1]["cells"] == 9
    assert polys[1]["area_m2"] == pytest.approx(900.0)
    # class 0: two separate pieces; class 1: one polygon, no hole (the 1 at (1,2) touches the border)
    assert len(polys[0]["polygons"]) == 2
    area1 = sum(abs(P._ring_area(pp[0])) - sum(abs(P._ring_area(h)) for h in pp[1:]) for pp in polys[1]["polygons"])
    assert area1 == pytest.approx(900.0)
    # a true hole
    z2 = [6.0] * 9
    z2[4] = 1.0
    g2 = {"origin": [0.0, 0.0], "cell": 1.0, "nx": 3, "ny": 3, "z": z2}
    c1 = next(p for p in P.class_polygons(g2, step=5.0) if p["class"] == 1)
    assert len(c1["polygons"]) == 1 and len(c1["polygons"][0]) == 2
    assert P._ring_area(c1["polygons"][0][0]) > 0 > P._ring_area(c1["polygons"][0][1])


def test_the_carta_degli_interri_is_the_output_of_a_combiner(tmp_path):
    g, _ = _imported()
    _georef(g)
    geo, att = _surfaces(g)
    P.export_dem(g, geo["unit_id"], str(tmp_path / "paleosurface" / "geo.tif"), url="paleosurface/geo.tif")
    bm = P.write_burial_map(g, att["unit_id"], geo["unit_id"], str(tmp_path / "paleosurface"), step=5.0,
                            stem="interri", base_dir=str(tmp_path), author="test", at="2026-12-08")
    comb = g.find_node_by_id(bm["combiner_id"])
    assert comb.node_type == "combiner"
    d = comb.data["burial_map"]
    assert d["top"] == att["combiner_id"] and d["bottom"] == geo["combiner_id"]
    assert 11.0 < d["stats"]["mean"] < 13.0
    assert "10–15 m" in [r["label"] for r in d["classes"]["rows"]]   # only the classes present are rows
    # it combines what both surfaces cite
    cited = set(P.interpolation_of(g, geo["combiner_id"])["cited"]) | set(P.interpolation_of(g, att["combiner_id"])["cited"])
    assert set(P.burial_map_of(g, bm["combiner_id"])["cited"]) == cited
    # the raster: a gis_layer of the combiner, kind thickness, DTC map_algebra from the DEM of the geological
    ras = g.find_node_by_id(bm["raster_id"])
    assert ras.data["raster"]["kind"] == "thickness"
    assert any(e.edge_type == "has_linked_resource" and e.edge_source == bm["combiner_id"] and e.edge_target == bm["raster_id"]
               for e in g.edges)
    step = g.find_node_by_id(bm["process_ids"][0])
    assert step.data.get("dtc_kind") == P.DTC_MAP_ALGEBRA
    ins = [e.edge_target for e in g.edges if e.edge_type == "dtc_had_input" and e.edge_source == step.node_id]
    assert P.dem_of(g, geo["combiner_id"]) in ins
    # the classes: GeoPackage and GeoJSON, read back, DTC classification from the raster
    from s3dgraphy.gis.geopackage import read_gpkg_layer
    gp = read_gpkg_layer(str(tmp_path / "paleosurface" / "interri_classi_5m.gpkg"))
    assert gp["crs"] == "EPSG:3004" and len(gp["features"]) == len(d["classes"]["rows"])
    assert set(gp["fields"]) >= {"class", "lo_m", "hi_m", "label", "area_m2"}
    gj = json.load(open(tmp_path / "paleosurface" / "interri_classi_5m.geojson", encoding="utf-8"))
    assert gj["features"][0]["geometry"]["type"] == "MultiPolygon"
    assert "3004" in gj["crs"]["properties"]["name"]
    total = sum(f["properties"]["area_m2"] for f in gj["features"])
    assert total == pytest.approx(d["stats"]["cells"] * d["grid"]["cell"] ** 2)
    k = g.find_node_by_id(bm["process_ids"][1])
    assert k.data.get("dtc_kind") == "classification"
    # written again: the same combiner, the files replaced
    bm2 = P.write_burial_map(g, att["unit_id"], geo["unit_id"], str(tmp_path / "paleosurface"), step=5.0,
                             stem="interri", base_dir=str(tmp_path))
    assert bm2["combiner_id"] == bm["combiner_id"]
    card = P.dtc_card(g, bm["combiner_id"])
    assert card["kind"] == "burial_map" and card["params"][2]["value"] == 5.0
    with pytest.raises(ValueError):
        P.write_burial_map(g, geo["unit_id"], geo["unit_id"], str(tmp_path / "x"))


# ── the tension: calibrated, remembered, the DTC card ───────────────────────

def test_calibration_finds_the_tension_of_a_reference_surface():
    rng = np.random.default_rng(3)
    pts = [[float(x), float(y), float(10 + 0.01 * x + 2 * math.sin(y / 60.0))]
           for x, y in rng.uniform(0, 400, size=(40, 2))]
    true = P._Model(pts, "rst", {"tension": 300.0, "normalization": "grass", "smooth": 0.0})
    gx, gy = np.meshgrid(np.linspace(20, 380, 25), np.linspace(20, 380, 25))
    ref = np.column_stack([gx.ravel(), gy.ravel(), true.predict(gx.ravel(), gy.ravel())])
    cal = P.calibrate_tension(pts, ref.tolist(), tensions=(100, 200, 400, 800, 1600), tol=2.0,
                              reference_name="synthetic")
    assert abs(cal["best"]["tension"] - 300.0) < 5.0
    assert cal["best"]["rmse"] < 1e-2
    ts = [c["tension"] for c in cal["curve"]]
    assert ts == sorted(ts) and any(c.get("refine") for c in cal["curve"])
    assert cal["reference"]["name"] == "synthetic" and cal["smooth"] == 0.0


def test_the_origin_of_a_parameter_and_the_dtc_card():
    g, _ = _imported()
    spots = P.spot_heights(g)
    r = P.write_interpolation(g, [s["extractor"] for s in spots if s["category"] == "GEO"], category="GEO",
                              params={"tension": 1800.0}, crs=CRS,
                              params_origin={"tension": {"origin": "remembered",
                                                         "remembered": {"values": [1800, 1000, 900, 400],
                                                                        "note": "ricordata, non documentata"}}})
    it = P.interpolation_of(g, r["combiner_id"])
    assert it["params_origin"]["tension"]["origin"] == "remembered"
    assert it["params_origin"]["smooth"]["origin"] == "default"
    assert it["software"][0]["name"] == "s3dgraphy"
    with pytest.raises(ValueError):
        P.write_interpolation(g, [s["extractor"] for s in spots if s["category"] == "GEO"], category="GEO",
                              params_origin={"tension": {"origin": "guessed"}})
    # a reference: the same points' surface with tension 300
    pts = [[s["position"][0], s["position"][1], s["z"]] for s in spots if s["category"] == "GEO" and s["code"] == "PQ1"]
    m = P._Model(pts, "rst", {"tension": 300.0, "normalization": "grass", "smooth": 0.0})
    gx, gy = np.meshgrid(np.linspace(1005, 1075, 12), np.linspace(2005, 2075, 12))
    ref = np.column_stack([gx.ravel(), gy.ravel(), m.predict(gx.ravel(), gy.ravel())]).tolist()
    out = P.calibrate_combiner(g, r["combiner_id"], ref, reference_name="test", remembered=[1800, 1000, 900, 400],
                               remembered_note="ricordata, non documentata", tensions=(100, 200, 400, 900, 1800), tol=2.0)
    assert g.find_node_by_id(r["combiner_id"]) is not None   # in place: the id does not change
    card = P.dtc_card(g, r["unit_id"])
    t = next(p for p in card["params"] if p["name"] == "tension")
    assert t["origin"] == "calibrated" and t["value"] == out["tension"]
    assert t["remembered"]["values"] == [1800.0, 1000.0, 900.0, 400.0]
    assert t["calibration"]["metric"] == "rmse" and t["calibration"]["reference"]["name"] == "test"
    assert card["calibration"]["curve"] and card["software"][0]["version"]
    assert {v["metric"] for v in card["validation"]} == {"rmse on the reference", "cross-validation rmse"}
    assert any(p["name"] == "phi_per_m" and p["origin"] == "derived" for p in card["params"])


# ── the overlies deduced, in RDF and back ───────────────────────────────────

def test_the_deduced_overlies_goes_to_rdf_as_an_assertion_and_back(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from rdflib import Namespace, RDF
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g, _ = _imported(present=False, campaign=False)
    ov = [e for e in g.edges if e.edge_type == "overlies"]
    assert ov and all(e.attributes.get("source") for e in ov)
    path = tmp_path / "pt13.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    store = rdflib.Graph()
    store.parse(str(path), format="turtle")
    EM = Namespace("https://w3id.org/em/ontology#")
    CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    asserts = list(store.subjects(RDF.type, EM.Assertion))
    assert len(asserts) == len(ov)
    a = asserts[0]
    assert list(store.objects(a, CRM.P140_assigned_attribute_to)) and list(store.objects(a, CRM.P141_assigned))
    src = [str(o) for o in store.objects(a, CRM.P70i_is_documented_in)]
    assert src and "/node/" in src[0] and src[0].endswith(".x")
    back = RDFImporter().parse(str(path))[0]
    by = {(e.edge_source, e.edge_target): e for e in back.edges if e.edge_type == "overlies"}
    for e in ov:
        assert by[(e.edge_source, e.edge_target)].attributes.get("source") == e.attributes["source"]
    assert not [n for n in back.nodes if "assertion" in n.node_id]


def test_clip_with_asks_the_first_epoch_of_both_new_patterns():
    """PT10 → PT13 · «Ritaglia con…» asks the first epoch (the dialog proposes the
    walls' own): both new patterns carry it as ``has_first_epoch``."""
    pytest.importorskip("shapely")
    from s3dgraphy.nodes.epoch_node import EpochNode
    from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
    from s3dgraphy import functional_units as FU
    from s3dgraphy import pattern_representation as PR
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("t10", Path(__file__).with_name("test_pt10_contenimento_stato_mura.py"))
    T10 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(T10)
    g = T10._templu()
    g.add_node(EpochNode("EP.MURA", "Età delle mura", start_time=-300, end_time=-100))
    g.add_node(FunctionalUnitNodeGroup("WALLS", "Mura", scale="complex"))
    FU.nest(g, "WALLS", "CITY")
    PR.write_declared(g, "CITY", f"{T10.IRI} POLYGON ({T10.RING})", method="sketch")
    PR.write_declared(g, "WALLS", f"{T10.IRI} POLYGON ((300 300, 700 300, 700 700, 300 700, 300 300))", method="sketch")
    got = PR.clip_areals(g, "CITY", "WALLS", write=True, epoch="EP.MURA")
    for side in ("inside", "outside"):
        fid = got["written"][side]["fu_id"]
        assert [e.edge_target for e in g.edges if e.edge_source == fid and e.edge_type == "has_first_epoch"] == ["EP.MURA"]
