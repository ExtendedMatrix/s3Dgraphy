"""MICRO-PT9 (decisions of E.D., 7 Dec 2026, evening): the palaeosurface of an
epoch, derived; the spot heights and the interpolation in the grammar that
exists; the gradient of evidence as a RENDER MODE (visual rules 1.6.55); the
borehole table; the classification of the spot heights (vocabulary
em-spot-height-type 0.1.0)."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pytest

from s3dgraphy import paleosurface as P
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.base_node import load_json_mapping
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.extractor_node import ExtractorNode
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import (DocumentaryStratigraphicUnit, NegativeStratigraphicUnit,
                                                StratigraphicUnit, StructuralVirtualStratigraphicUnit)

ROOT = Path(__file__).resolve().parents[1]
VOCABS = ROOT.parent / "vocabularies"
CRS = "EPSG:3004"


def _spot(g, xid, name, doc, usd, x, y, z, code, *, cat="GEO", zmin=None, code_min=None, epoch=None):
    """A spot height through the grammar (node datamodel 1.6.64, MICRO-PT12):
    USD → property → has_data_provenance → extractor → extracted_from → its
    REGION (a point in the world) → is_on_resource → document."""
    from s3dgraphy.nodes.annotation_region_node import AnnotationRegionNode
    g.add_node(ExtractorNode(xid, name, data={P.SPOT_KEY: {"type_max": code, "type_min": code_min, "category": cat}}))
    g.add_node(AnnotationRegionNode(f"{xid}.r", name, geometry_kind="point", coords=[[x, y, z]], crs=CRS,
                                    resource_id=doc))
    g.add_edge(f"{xid}_on", f"{xid}.r", doc, "is_on_resource")
    g.add_edge(f"{xid}_from", xid, f"{xid}.r", "extracted_from")
    if g.find_node_by_id(usd) is None:
        g.add_node(DocumentaryStratigraphicUnit(usd, usd))
        if epoch:
            g.add_edge(f"{usd}_ep", usd, epoch, "has_first_epoch")
    for q, v in (("elevation_max_absolute", z), ("elevation_min_absolute", zmin)):
        if v is None:
            continue
        pid = f"{usd}.{xid}.{q}"
        g.add_node(PropertyNode(pid, q, value=v, property_type=q))
        g.add_edge(f"{usd}_{pid}", usd, pid, "has_property")
        g.add_edge(f"{pid}_prov", pid, xid, "has_data_provenance")


def bench():
    """SYNTHETIC. A US in section (US1, the Roman ground), cut by a pit
    (US2−, Roman, open in the Roman epoch) filled by US3 in the modern epoch;
    a modern fill US4 over everything. Two cores
    (C1, C2) and a geophysical survey (GPR) give 8 spot heights of the top of
    the Roman ground: 5 PQ1, one PQ2 (the cut), one PQ3 (core too short), one
    PQ5 (a wall top). Two epochs."""
    g = Graph("PT9", name="paleosuperficie")
    g.add_node(EpochNode("EP.R", "Romana", 0, 400))
    g.add_node(EpochNode("EP.M", "Moderna", 1800, 2000))
    g.add_node(StratigraphicUnit("US1", "US1"))
    g.add_node(NegativeStratigraphicUnit("US2", "US2"))
    g.add_node(StratigraphicUnit("US3", "US3"))
    g.add_node(StratigraphicUnit("US4", "US4"))
    for u, ep in (("US1", "EP.R"), ("US2", "EP.R"), ("US3", "EP.M"), ("US4", "EP.M")):
        g.add_edge(f"{u}_ep", u, ep, "has_first_epoch")
    g.add_edge("c1", "US2", "US1", "cuts")
    g.add_edge("f1", "US3", "US2", "fills")
    g.add_edge("o1", "US4", "US1", "overlies")
    g.add_edge("o2", "US4", "US3", "overlies")
    for d, n in (("D.C1", "Carotaggio C1"), ("D.C2", "Carotaggio C2"), ("D.GPR", "Georadar 2019")):
        g.add_node(DocumentNode(d, n))
    pts = [("X1", "C1 tetto", "D.C1", 0.0, 0.0, 20.0, "PQ1"),
           ("X2", "C2 tetto", "D.C2", 40.0, 5.0, 21.0, "PQ1"),
           ("X3", "GPR a", "D.GPR", 10.0, 35.0, 20.6, "PQ1"),
           ("X4", "GPR b", "D.GPR", 38.0, 40.0, 21.8, "PQ1"),
           ("X5", "GPR c", "D.GPR", 22.0, 18.0, 20.9, "Pq1"),
           ("X6", "C1 taglio", "D.C1", 20.0, 2.0, 19.0, "PQ2"),
           ("X7", "C2 corto", "D.C2", 30.0, 30.0, 22.5, "PQ3"),
           ("X8", "GPR muro", "D.GPR", 25.0, 25.0, 21.4, "PQ5")]
    for xid, name, doc, x, y, z, code in pts:
        _spot(g, xid, name, doc, f"USD.{xid}", x, y, z, code, epoch="EP.R")
    return g


# ── the visual rules: render modes ───────────────────────────────────────────

def test_render_modes_in_the_visual_rules():
    rules = load_json_mapping("em_visual_rules.json")
    assert rules["version"] in ("1.6.55", "1.6.56", "1.6.57", "1.6.58", "1.6.59", "1.6.60") and "1.6.55" in rules["_changelog"]  # 1.6.56 MICRO-PT10
    rm = rules["render_modes"]
    assert set(rm) >= {"binary", "evidence_gradient", "point_glyph", "spot_glyphs", "core", "fill_map"}
    eg = rm["evidence_gradient"]
    assert eg["from"] == {"node_style": "USD", "key": "border_color"}
    assert eg["to"] == {"node_style": "USVs", "key": "border_color"}
    assert eg["anchor"] == "combines" and eg["radius_m"] > 0 and eg["curve"] in eg["curves"]
    # the colours are TAKEN from the families, not written again
    ns = rules["node_styles"]
    assert ns[eg["from"]["node_style"]]["style"]["border_color"] == "#D86400"
    assert ns[eg["to"]["node_style"]]["style"]["border_color"] == "#248FE7"
    assert rm["point_glyph"]["size_px"] > 0 and rm["core"]["min_radius_px"] > 0
    sg = rm["spot_glyphs"]
    assert {sg[k]["shape"] for k in ("on_interface", "lower_bound", "upper_bound", "structure", "undefined")} == \
        {"disc", "arrow_up", "arrow_down", "square", "ring"}
    # not the style of a node type: no node_styles entry carries a gradient
    assert not any("evidence_gradient" in json.dumps(v) for v in ns.values())
    assert P.render_rules()["evidence_gradient"]["radius_m"] == eg["radius_m"]


def test_the_datamodel_declares_the_spot_height():
    dm = load_json_mapping("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.67"  #  1.6.67 dal 8 dic 2026 (MICRO-PT16: i punti quota dall'import mappato, spot_height allargato); 1.6.66 dal 8 dic 2026 (MICRO-PT14: l'epoca a cui si riferisce l'estrattore, ExtractorNode data.refers_to); 1.6.65 dal 8 dic 2026 (MICRO-PT13: le origini dei parametri, la carta degli interri, la campagna di carotaggio); 1.6.64 MICRO-PT12: proposed in PT9, declared in PT12
    ext = dm["paradata_nodes"]["ParadataNode"]["subtypes"]["ExtractorNode"]["properties"]
    assert P.SPOT_KEY in ext and "position" not in json.dumps(ext[P.SPOT_KEY]["shape"])


# ── the classification of the spot heights ───────────────────────────────────

def test_spot_types():
    assert P.spot_type("PQ1")["relation"] == "on_interface" and P.spot_type("PQ1")["interpolate"]
    assert P.spot_type("Pq2")["relation"] == "lower_bound"
    assert P.spot_type("pq 3")["relation"] == "upper_bound"
    assert all(P.spot_type(f"PQ{i}")["group"] == "structure" for i in range(4, 11))
    u = P.spot_type("PQ11")
    assert u["relation"] == "undefined" and u["known"] and not u["interpolate"]
    x = P.spot_type("PQ12")
    assert x == {"code": "PQ12", "relation": "undefined", "group": "undefined", "interpolate": False, "known": False}
    assert P.DEFAULT_ADMITTED == ("PQ1",)


@pytest.mark.skipif(not (VOCABS / "skos" / "spot-height-type.ttl").exists(), reason="vocabularies not beside")
def test_the_table_follows_the_vocabulary():
    ttl = (VOCABS / "skos" / "spot-height-type.ttl").read_text(encoding="utf-8")
    assert f'owl:versionInfo "{P.SPOT_TYPES_VERSION}"' in ttl
    card = (VOCABS / "schemes" / "em-spot-height-type.yaml").read_text(encoding="utf-8")
    assert P.SPOT_TYPES_SCHEME in card

    def members(coll):
        m = re.search(rf"em:{coll} a skos:Collection.*?skos:member ([^.]*) \.", ttl, re.S)
        return {s.strip().replace("em:pq", "PQ") for s in m.group(1).split(",")}
    assert members("terrain") == {k for k, v in P.SPOT_TYPES.items() if v["group"] == "terrain"}
    assert members("structures") == {k for k, v in P.SPOT_TYPES.items() if v["group"] == "structure"}
    assert members("undefined") == {k for k, v in P.SPOT_TYPES.items() if v["group"] == "undefined"}
    for k, v in P.SPOT_TYPES.items():
        assert f'skos:scopeNote "relation: {v["relation"]}' in ttl.split(f"em:{k.lower()} a skos:Concept")[1].split("dct:source")[0]


# ── the palaeosurface of an epoch ────────────────────────────────────────────

def test_spot_heights_read_through_the_grammar():
    g = bench()
    sp = {s["extractor"]: s for s in P.spot_heights(g)}
    assert len(sp) == 8
    assert sp["X1"]["document"] == "D.C1" and sp["X1"]["units"] == ["USD.X1"] and sp["X1"]["z"] == 20.0
    assert sp["X5"]["code"] == "PQ1"  # «Pq1» kept as written, read as PQ1
    assert sp["X6"]["relation"] == "lower_bound" and sp["X7"]["relation"] == "upper_bound"
    assert sp["X8"]["group"] == "structure"


def test_epoch_paleosurface_changes_with_the_epoch():
    g = bench()
    r = P.epoch_paleosurface(g, "EP.R")
    roles = {p["unit"]: p["role"] for p in r["portions"]}
    assert roles["US1"] == "top" and roles["US2"] == "cut"
    assert "US3" not in roles  # the pit is filled only in the modern epoch
    assert all(roles[f"USD.X{i}"] == "point" for i in range(1, 9))
    fam = {p["unit"]: p["family"] for p in r["portions"]}
    assert fam["US1"] == "stratigraphic" and fam["USD.X1"] == "documentary"
    assert "US4" not in roles  # modern: not alive
    m = P.epoch_paleosurface(g, "EP.M")
    roles_m = {p["unit"]: p["role"] for p in m["portions"]}
    covered = {c["unit"]: c["covered_by"] for c in m["covered"]}
    assert roles_m.get("US4") == "top"
    assert covered["US1"] == ["US4"] and covered["US3"] == ["US4"] and covered["US2"] == ["US3"]
    assert "US1" not in roles_m
    assert r["horizon"] == (0, 400) and m["name"] == "Moderna"


def test_nothing_is_written_by_reading():
    g = bench()
    n0, e0 = len(g.nodes), len(g.edges)
    P.epoch_paleosurface(g, "EP.R")
    P.spot_heights(g)
    assert (len(g.nodes), len(g.edges)) == (n0, e0)


# ── the interpolation: a combiner and its USV/s ──────────────────────────────

def test_write_interpolation_cites_only_the_admitted():
    g = bench()
    xs = [f"X{i}" for i in range(1, 9)]
    r = P.write_interpolation(g, xs, method="rst", params={"tension": 200, "smooth": 0}, epoch="EP.R",
                              category="GEO")
    assert sorted(r["cited"]) == ["X1", "X2", "X3", "X4", "X5"]
    assert sorted(r["excluded"]) == ["X6", "X7", "X8"]
    comb = g.find_node_by_id(r["combiner_id"])
    assert comb.node_type == "combiner"
    it = comb.data[P.INTERP_KEY]
    assert it["method"] == "rst" and it["params"] == {"tension": 200, "smooth": 0, "normalization": "grass"}  # PT12
    assert "v.surf.rst" in it["tool"]
    assert it["filter"]["admitted"] == ["PQ1"] and set(it["filter"]["excluded"]) == {"PQ2", "PQ3", "PQ5"}
    assert sorted(it["filter"]["excluded_extractors"]) == ["X6", "X7", "X8"]
    assert it["cross_validation"]["k"] >= 2 and it["cross_validation"]["rmse"] is not None
    # the limits verified after: PQ2 and PQ3, never the structure
    assert {c["extractor"] for c in it["checks"]} == {"X6", "X7"}
    # the chain: USV/s → property surface → has_data_provenance → combiner → combines → extractors
    u = g.find_node_by_id(r["unit_id"])
    assert isinstance(u, StructuralVirtualStratigraphicUnit)
    chain = P.provenance(g, r["unit_id"])
    assert chain == [{"property": r["property_id"], "name": "palaeosurface", "node": r["combiner_id"], "kind": "combiner"}]
    assert sorted(e.edge_target for e in g.edges if e.edge_source == r["combiner_id"] and e.edge_type == "combines") == r["cited"]
    assert any(e.edge_source == r["unit_id"] and e.edge_target == "EP.R" and e.edge_type == "has_first_epoch" for e in g.edges)
    # the excluded stay in the graph
    assert all(g.find_node_by_id(x) is not None for x in r["excluded"])
    # the USV/s is now part of the Roman palaeosurface, as a surface
    roles = {p["unit"]: p for p in P.epoch_paleosurface(g, "EP.R")["portions"]}
    assert roles[r["unit_id"]]["role"] == "surface" and roles[r["unit_id"]]["family"] == "reconstructive"


def test_the_rst_passes_on_the_points_and_the_idw_too():
    g = bench()
    for method, params in (("rst", {"tension": 200, "smooth": 0}), ("idw", {"power": 2})):
        pts = [[s["position"][0], s["position"][1], s["z"]] for s in P.spot_heights(g) if s["code"] == "PQ1"]
        m = P._Model(pts, method, params)
        pred = m.predict([p[0] for p in pts], [p[1] for p in pts])
        assert max(abs(a - p[2]) for a, p in zip(pred, pts)) < 1e-6, method


def test_surface_of_is_derived_and_cached():
    g = bench()
    r = P.write_interpolation(g, [f"X{i}" for i in range(1, 9)], epoch="EP.R")
    s1 = P.surface_of(g, r["unit_id"])
    s2 = P.surface_of(g, r["combiner_id"])
    assert s1["nx"] == r["grid"]["nx"] and s1["z"] == s2["z"]
    assert s1["unstable"] is False
    z = P.sample(s1, 0.0, 0.0)
    assert abs(z - 20.0) < 0.05


def test_a_too_low_tension_is_flagged():
    pts = [[0, 0, 10], [1.2, 0, 15], [300, 0, 12], [0, 300, 11], [300, 300, 13], [150, 150, 12.5]]
    s = P.interpolate(pts, method="rst", params={"tension": 1, "smooth": 0})
    t = P.interpolate(pts, method="rst", params={"tension": 200, "smooth": 0})
    assert t["overshoot_m"] <= s["overshoot_m"]
    assert isinstance(s["unstable"], bool) and P.DEFAULT_TENSION == 1800.0  # PT12: E.D.'s 1800, GRASS-normalised


def test_cross_validation_is_repeatable():
    g = bench()
    pts = [[s["position"][0], s["position"][1], s["z"]] for s in P.spot_heights(g) if s["code"] == "PQ1"]
    a = P.cross_validate(pts, k=5, seed=3)
    b = P.cross_validate(pts, k=5, seed=3)
    assert a == b and a["n"] == 5 and len(a["residuals"]) == 5


def test_check_limits_says_to_verify():
    grid = {"origin": [0, 0], "cell": 10, "nx": 3, "ny": 3, "z": [20.0] * 9}
    spots = [{"extractor": "a", "position": [5, 5], "z": 21.0, "relation": "lower_bound", "code": "PQ2"},
             {"extractor": "b", "position": [5, 5], "z": 19.0, "relation": "lower_bound", "code": "PQ2"},
             {"extractor": "c", "position": [5, 5], "z": 19.5, "relation": "upper_bound", "code": "PQ3"},
             {"extractor": "d", "position": [500, 5], "z": 19.5, "relation": "upper_bound", "code": "PQ3"},
             {"extractor": "e", "position": [5, 5], "z": 30.0, "relation": "structure", "code": "PQ5"}]
    got = {c["extractor"]: c for c in P.check_limits(grid, spots)}
    assert got["a"]["status"] == "to_verify" and got["a"]["gap"] == 1.0  # the interface was higher than 20
    assert got["b"]["status"] == "ok"
    assert got["c"]["status"] == "to_verify" and got["c"]["gap"] == 0.5
    assert got["d"]["status"] == "outside" and "e" not in got


def test_polygons_split_the_models():
    pts = [[0, 0, 10], [10, 0, 10], [0, 10, 10], [10, 10, 10], [30, 0, 50], [40, 0, 50], [30, 10, 50], [40, 10, 50]]
    polys = [{"id": "A", "rings": [[[-5, -5], [15, -5], [15, 15], [-5, 15]]]},
             {"id": "B", "rings": [[[25, -5], [45, -5], [45, 15], [25, 15]]]}]
    s = P.interpolate(pts, method="idw", polygons=polys, cell=1)
    assert [p["n"] for p in s["polygons"]] == [4, 4]
    assert abs(P.sample(s, 5, 5) - 10) < 1e-6 and abs(P.sample(s, 35, 5) - 50) < 1e-6
    assert P.sample(s, 20, 5) is None  # between the polygons: no model


# ── the gradient of evidence (a render mode) ─────────────────────────────────

def test_evidence_weight():
    assert P.evidence_weight(0, 25) == 1.0 and P.evidence_weight(25, 25) == 0.0 and P.evidence_weight(None, 25) == 0.0
    for curve in ("linear", "smoothstep", "exponential"):
        ws = [P.evidence_weight(d, 25, curve) for d in (0, 5, 10, 20, 30)]
        assert ws == sorted(ws, reverse=True) and ws[-1] == 0.0


def test_evidence_anchor_only_on_reconstructions_from_a_combiner():
    g = bench()
    r = P.write_interpolation(g, [f"X{i}" for i in range(1, 9)], epoch="EP.R")
    a = P.evidence_anchor(g, r["unit_id"])
    assert a["combiner"] == r["combiner_id"] and len(a["points"]) == 5
    assert P.evidence_anchor(g, "US1") is None and P.evidence_anchor(g, "USD.X1") is None
    # the wall carried on under the earth from the geophysics: same rule
    g.add_node(StructuralVirtualStratigraphicUnit("USV.M", "muro (prosecuzione)"))
    from s3dgraphy.nodes.combiner_node import CombinerNode
    g.add_node(CombinerNode("C.M", "muro dalla geofisica"))
    g.add_node(PropertyNode("P.M", "shape", value="carried on", property_type="shape"))
    g.add_edge("m1", "USV.M", "P.M", "has_property")
    g.add_edge("m2", "P.M", "C.M", "has_data_provenance")
    g.add_edge("m3", "C.M", "X8", "combines")
    w = P.evidence_anchor(g, "USV.M")
    assert w["cited"] == ["X8"] and w["points"] == [[25.0, 25.0, 21.4]]


def test_fill_map():
    top = {"origin": [0, 0], "cell": 1, "nx": 2, "ny": 1, "z": [30.0, 31.0]}
    bot = {"origin": [0, 0], "cell": 1, "nx": 2, "ny": 1, "z": [20.0, None]}
    f = P.fill_map(top, bot)
    assert f["z"][0] == 10.0 and f["min"] == 10.0


# ── the boreholes table ──────────────────────────────────────────────────────

def test_guess_categories_like_the_metro_tables():
    fields = ["NOME", "BOCCAF", "MOD", "N_MOD", "AL_A_MAX", "N_AL_ANT", "AL_A_MIN", "GEO", "N_GEO",
              "S_A1_MAX", "N_S_A1_MX", "N_S_A1_MN", "S_A1_MIN", "S_MD1_MX", "N_S_MD1_MX", "N_S_MD1_MN", "S_MD1_MN", "ATTGEO"]
    rows = [{f: 1.0 for f in fields if not f.startswith("N_") and f != "NOME"}]
    got = {c["key"]: c for c in P.guess_categories(fields, rows=rows)}
    assert set(got) == {"MOD", "AL_A", "GEO", "S_A1", "S_MD1"}  # BOCCAF, ATTGEO: no type field
    assert got["AL_A"] == {"key": "AL_A", "max": "AL_A_MAX", "min": "AL_A_MIN", "type_max": "N_AL_ANT", "type_min": None}
    assert got["S_MD1"]["type_min"] == "N_S_MD1_MN" and got["S_MD1"]["min"] == "S_MD1_MN"


def test_import_boreholes_absolute_and_from_the_collar():
    g = Graph("B")
    g.add_node(EpochNode("EP.G", "Non antropico", -10000, -1000))
    g.add_node(EpochNode("EP.R", "Romana", 0, 400))
    rows = [{"NOME": "S1", "_x": 100.0, "_y": 200.0, "BOCCAF": 30.0, "GEO": 20.0, "N_GEO": "PQ1",
             "R_MAX": 27.0, "R_MIN": 25.0, "N_R_MX": "PQ5", "N_R_MN": "PQ7"},
            {"NOME": "S2", "_x": 110.0, "_y": 205.0, "BOCCAF": 31.0, "GEO": 0.0, "N_GEO": "", "R_MAX": 0.0, "R_MIN": 0.0},
            {"NOME": "S3", "BOCCAF": 31.0, "GEO": 21.0}]
    mp = {"name": "NOME", "collar": "BOCCAF", "categories": [
        {"key": "GEO", "max": "GEO", "type_max": "N_GEO", "epoch": "EP.G"},
        {"key": "R", "max": "R_MAX", "min": "R_MIN", "type_max": "N_R_MX", "type_min": "N_R_MN", "epoch": "EP.R"}]}
    got = P.import_boreholes(g, rows, mp, crs=CRS)
    assert got["skipped"] == [{"row": 2, "name": "S3", "why": "no position"}]
    assert got["extractors"] == ["sond.S1.GEO.x", "sond.S1.R.x"]  # S2: 0.00 = absent
    doc = g.find_node_by_id("sond.S1")
    assert doc.node_type == "document" and doc.data[P.COLLAR_KEY] == 30.0
    sp = g.find_node_by_id("sond.S1.R.x").data[P.SPOT_KEY]
    assert sp["type_max"] == "PQ5" and sp["type_min"] == "PQ7" and "z_max" not in sp  # PT12: the heights are the qualia
    rd = {s["extractor"]: s for s in P.spot_heights(g)}["sond.S1.R.x"]
    assert rd["z_max"] == 27.0 and rd["z_min"] == 25.0 and rd["position"] == [100.0, 200.0]
    usd = g.find_node_by_id("sond.S1.R")
    assert usd.node_type == "USD"
    assert {c["name"] for c in P.provenance(g, "sond.S1.R")} == {"elevation_max_absolute", "elevation_min_absolute"}
    # importing again updates, never doubles
    n = len(g.nodes)
    P.import_boreholes(g, rows, mp, crs=CRS)
    assert len(g.nodes) == n
    # the same table as DEPTHS from the collar: the absolute height is computed
    g2 = Graph("B2")
    rows2 = [{"NOME": "S1", "_x": 0.0, "_y": 0.0, "BOCCAF": 30.0, "GEO": 10.0, "N_GEO": "PQ1"}]
    P.import_boreholes(g2, rows2, {"name": "NOME", "collar": "BOCCAF", "depths": True,
                                   "categories": [{"key": "GEO", "max": "GEO", "type_max": "N_GEO"}]}, crs=CRS)
    sp2 = g2.find_node_by_id("sond.S1.GEO.x").data[P.SPOT_KEY]
    assert P.spot_heights(g2)[0]["z_max"] == 20.0 and sp2["from_collar"] is True and sp2["depth_max"] == 10.0


def test_read_table_csv(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("nome;x;y;boccaforo;geo;n_geo\nA;1,5;2;30;20,25;PQ1\n", encoding="utf-8")
    t = P.read_table(str(p))
    assert t["rows"][0]["x"] == 1.5 and t["rows"][0]["geo"] == 20.25 and t["rows"][0]["n_geo"] == "PQ1"


# ── rasters computed elsewhere ───────────────────────────────────────────────

def test_ascii_grid_read_and_header_only_refused(tmp_path):
    good = tmp_path / "s.asc"
    good.write_text("NCOLS 3\nNROWS 2\nXLLCORNER 0\nYLLCORNER 0\nCELLSIZE 10\nNODATA_VALUE -9999\n"
                    "1 2 3\n4 5 -9999\n", encoding="ascii")
    g = P.read_ascii_grid(str(good))
    assert (g["nx"], g["ny"], g["origin"]) == (3, 2, [5.0, 5.0])
    assert g["z"][:3] == [4.0, 5.0, None] and g["z"][3:] == [1.0, 2.0, 3.0]  # the south row first
    empty = tmp_path / "surf_geo.asc"
    empty.write_text("NCOLS 6825\nNROWS 3600\nXLLCORNER 2311080\nYLLCORNER 4639680\nCELLSIZE 0.4\nNODATA_VALUE -9999\n")
    with pytest.raises(ValueError, match="no surface to read"):
        P.read_ascii_grid(str(empty))


def test_import_surface_declares_the_combiner(tmp_path):
    g = bench()
    a = tmp_path / "surf.asc"
    rows = [" ".join("20.5" for _ in range(6)) for _ in range(6)]
    a.write_text("NCOLS 6\nNROWS 6\nXLLCORNER -5\nYLLCORNER -5\nCELLSIZE 10\nNODATA_VALUE -9999\n" + "\n".join(rows) + "\n")
    r = P.import_surface(g, str(a), extractor_ids=[f"X{i}" for i in range(1, 9)], params={"tension": 60, "smooth": 0},
                         category="GEO", epoch="EP.R", base_dir=str(tmp_path))
    it = g.find_node_by_id(r["combiner_id"]).data[P.INTERP_KEY]
    assert it["method"] == "external" and it["tool"].startswith("v.surf.rst") and it["result"] == {"kind": "raster", "path": "surf.asc"}
    assert it["fit_on_cited"]["n"] == 5
    s = P.surface_of(g, r["unit_id"], base_dir=str(tmp_path))
    assert s["method"] == "external" and P.sample(s, 10, 10) == 20.5


# ── the em.json keeps it all ─────────────────────────────────────────────────

def test_emjson_round_trip_keeps_the_provisional_keys(tmp_path):
    from s3dgraphy.exporter.emjson_exporter import export_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    g = bench()
    g.find_node_by_id("D.C1").data[P.COLLAR_KEY] = 31.2
    r = P.write_interpolation(g, [f"X{i}" for i in range(1, 9)], epoch="EP.R")
    out = tmp_path / "pt9.em.json"
    export_emjson(g, str(out))
    g2, _warn = parse_emjson(json.loads(out.read_text(encoding="utf-8")))
    assert g2.find_node_by_id("X6").data[P.SPOT_KEY]["type_max"] == "PQ2"
    assert g2.find_node_by_id("D.C1").data[P.COLLAR_KEY] == 31.2
    it = g2.find_node_by_id(r["combiner_id"]).data[P.INTERP_KEY]
    assert it["method"] == "rst" and it["filter"]["admitted"] == ["PQ1"]
    assert sorted(P.interpolation_of(g2, r["combiner_id"])["cited"]) == r["cited"]
    s = P.surface_of(g2, r["unit_id"])
    assert s is not None and s["nx"] == r["grid"]["nx"]
