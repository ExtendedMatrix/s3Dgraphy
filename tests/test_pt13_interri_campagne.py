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


def _georef(g, sx=1040.0, sy=2040.0):
    from s3dgraphy.nodes.geo_position_node import GeoPositionNode
    geo = next((n for n in g.nodes if n.node_type == "geo_position"), None)
    if geo is None:
        geo = GeoPositionNode("geo_PT13")
        g.add_node(geo)
    geo.data.update({"epsg": 3004, "shift_x": sx, "shift_y": sy, "shift_z": 0.0})
    return g


# ── the datamodels ───────────────────────────────────────────────────────────

def test_the_datamodels_declare_what_pt13_writes():
    dm = load_json_mapping("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.118"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.);  1.6.68 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà, la posizione ricavata);1.6.67 MICRO-PT16
    comb = dm["paradata_nodes"]["ParadataNode"]["subtypes"]["CombinerNode"]["properties"] \
        if "subtypes" in dm["paradata_nodes"].get("ParadataNode", {}) else None
    text = json.dumps(dm)
    assert '"burial_map"' in text and "params_origin" in text and '"record"' in text and '"campaign"' in text
    del comb
    rules = load_json_mapping("em_visual_rules.json")
    assert rules["version"] in ("1.6.58", "1.6.59", "1.6.60", "1.6.61", "1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82")  # 1.6.59 MICRO-PT14
    assert "map_algebra" in rules["dtc_kinds"]["process"]
    cor = rules["dtc_kinds"]["acquisition"]["coring"]
    assert cor["family"] == "capture" and cor["mapping"]["cidoc"] == "crm:E65_Creation"
    assert rules["render_modes"]["fill_map"]["ramp_ref"]["name"] == "burial"
    ramps = load_json_mapping("em_color_ramps.json")
    assert ramps["version"] == "1.1.0"
    assert ramps["ramps"]["sequential"]["burial"]["colors"] == rules["render_modes"]["fill_map"]["ramp"]
    assert P.burial_ramp() == ramps["ramps"]["sequential"]["burial"]["colors"]
    cdm = load_json_mapping("s3Dgraphy_connections_datamodel.json")
    assert cdm["s3Dgraphy_connections_model_version"] == "1.6.105"  #   1.6.74 MICRO-PT56 (includes_study from a StudyNode: the sub-study);  1.6.71 MICRO-DM1 (sampled_from);1.6.70 MICRO-PT46 (is_referred_to_by, HP25 to a document); 1.6.69 MICRO-PT45 (had_target, identified_with);1.6.68 MICRO-PT43 (HP1 admits the work); 1.6.67 MICRO-PT42 (archi HDT-O: values, initiated, terminated, regards_as_origin, studied_specifically); 1.6.66 MICRO-PT40 (la frase del work)
    assert cdm["declared_source_assertion"]["also"][0]["edges"] == ["overlies"]
    tr = load_json_mapping("datamodel_translations.json")
    assert tr["version"] == "1.56"  #  1.38 dal 20 dic 2026 (MICRO-PT88: node_elements.research_question, la domanda dello studio EN + IT);  1.34 dal 12 dic 2026 (MICRO-PT46: is_referred_to_by); 1.33 dal 12 dic 2026 (MICRO-PT45: CommunityNode, had_target, identified_with, frasi di regards_as_origin); 1.32 dal 12 dic 2026 (MICRO-PT42: HC10, HC12, archi HDT-O EN + IT); 1.31 MICRO-PT40
    assert tr["dtc_kinds"]["map_algebra"]["label"]["it"] == "Algebra di mappe"
    assert tr["dtc_kinds"]["coring"]["label"]["it"] == "Campagna di carotaggio"


# ── import: the present ground, the campaigns, the anomalies ────────────────


# ── ATTGEO: = on the PQ1, ≥ elsewhere ───────────────────────────────────────


# ── the carta degli interri ─────────────────────────────────────────────────


# ── the tension: calibrated, remembered, the DTC card ───────────────────────


# ── the overlies deduced, in RDF and back ───────────────────────────────────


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
