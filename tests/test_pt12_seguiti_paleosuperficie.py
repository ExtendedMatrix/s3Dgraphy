"""MICRO-PT12 (answers of E.D., 8 Dec 2026, 00:20, to the report of MICRO-PT9):
the place of a spot height is its REGION (a point in the world on the document
of the borehole); collar_elevation, borehole, spot_height and interpolation
declared (node datamodel 1.6.64) and migrated from PT9's provisional keys;
the quale palaeosurface; the tension normalised as v.surf.rst; the chain that
leaves EMStudio — raster DEM, contours, mesh — each a resource with its DTC;
the acronyms of the Metro C tables; ATTGEO as a control; the stratigraphy
inside the core."""
from __future__ import annotations

import json
import math
import os

import pytest

from s3dgraphy import paleosurface as P
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.annotation_region_node import AnnotationRegionNode, is_world_crs
from s3dgraphy.nodes.base_node import load_json_mapping
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.extractor_node import ExtractorNode
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import DocumentaryStratigraphicUnit

CRS = "EPSG:3004"


def _rows():
    """Four boreholes of a Metro C table (heights already absolute): the late
    antique (TA) over the geological (GEO), one structure (ST_I) inside the
    TA tract, an ATTGEO = BOCCAF − GEO."""
    out = []
    for i, (x, y, bocc, ta_mx, ta_mn, geo, st) in enumerate([
            (1000.0, 2000.0, 30.0, 27.0, 24.0, 22.0, 26.0),
            (1040.0, 2005.0, 31.0, 28.0, 25.5, 23.0, 0.0),
            (1010.0, 2035.0, 30.5, 0.0, 0.0, 22.6, 0.0),
            (1038.0, 2040.0, 31.5, 27.5, 24.5, 23.4, 0.0),
            (1022.0, 2018.0, 30.8, 27.2, 25.0, 22.9, 0.0)]):
        out.append({"NOME": f"S{i + 1}", "_x": x, "_y": y, "BOCCAF": bocc, "TA_MAX": ta_mx, "TA_MIN": ta_mn,
                    "N_TA_MX": "PQ1", "N_TA_MN": "PQ3", "GEO": geo, "N_GEO": "PQ1",
                    "ST_I_MAX": st, "ST_I_MIN": st - 0.5 if st else 0.0, "N_ST_I_MX": "PQ5",
                    "ATTGEO": round(bocc - geo, 2)})
    return out


def _graph():
    g = Graph("PT12", name="banco PT12")
    g.add_node(EpochNode("EP.G", "Non antropico", -100000, -1000))
    g.add_node(EpochNode("EP.A", "Romano antico", -100, 250))
    g.add_node(EpochNode("EP.T", "Tardoantico", 300, 600))
    return g


def _georef(g, sx=1000.0, sy=2000.0, sz=0.0):
    from s3dgraphy.nodes.geo_position_node import GeoPositionNode
    geo = next((n for n in g.nodes if n.node_type == "geo_position"), None)
    if geo is None:
        geo = GeoPositionNode("geo_PT12")
        g.add_node(geo)
    geo.data.update({"epsg": 3004, "shift_x": sx, "shift_y": sy, "shift_z": sz})
    return g


# ── the datamodel ────────────────────────────────────────────────────────────

def test_the_datamodel_declares_the_three_properties_and_the_world_point():
    dm = load_json_mapping("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.118"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.);  1.6.68 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà, la posizione ricavata);1.6.67 MICRO-PT16
    sub = dm["paradata_nodes"]["ParadataNode"]["subtypes"]
    assert sub["ExtractorNode"]["properties"]["spot_height"]["em_json"] == "data.spot_height"
    sh = json.dumps(sub["ExtractorNode"]["properties"]["spot_height"]["shape"])
    assert "position" not in sh and "z_max" not in sh  # the values read; place = region, heights = qualia
    assert sub["DocumentNode"]["properties"]["collar_elevation"]["em_json"] == "data.collar_elevation"
    assert sub["DocumentNode"]["properties"]["borehole"]["em_json"] == "data.borehole"
    it = sub["CombinerNode"]["properties"]["interpolation"]
    assert it["em_json"] == "data.interpolation" and "normalization" in it["shape"]["params"]
    ar = dm["visualization_nodes"]["AnnotationRegionNode"]
    assert "1.6.64" in ar["geometry_kinds"]["point"] and "WORLD" in ar["coords"]["frame"]
    # no new class, no new edge
    reg = load_json_mapping("node_registry.generated.json")
    assert reg["s3Dgraphy_data_model_version"] == "1.6.118"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.);  1.6.68 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà, la posizione ricavata);1.6.67 MICRO-PT16


def test_the_quale_palaeosurface_and_the_dtc_kind_interpolation():
    q = load_json_mapping("em_qualia_types.json")
    assert q["metadata"]["version"] == "1.6.43"  # 1.6.26 MICRO-PT21 (scope); 1.6.25 MICRO-PT18;
    spatial = q["qualia_categories"][1]["subcategories"]["spatial"]["qualia"]
    pal = next(x for x in spatial if x["id"] == "palaeosurface")
    assert pal["applies_to"][0]["node_type"] == "StructuralVirtualStratigraphicUnit"
    assert P.SURFACE_PROPERTY == "palaeosurface" and P.LEGACY_SURFACE_PROPERTY == "surface"
    rules = load_json_mapping("em_visual_rules.json")
    assert rules["version"] in ("1.6.57", "1.6.58", "1.6.59", "1.6.60", "1.6.61", "1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "interpolation" in rules["dtc_kinds"]["process"]
    tr = load_json_mapping("datamodel_translations.json")
    assert tr["version"] in ("1.29", "1.30", "1.31", "1.32", "1.33", "1.34", "1.35", "1.36", "1.37", "1.38", "1.39", "1.40", "1.41", "1.42", "1.43", "1.44", "1.45", "1.46", "1.47", "1.48", "1.49", "1.50", "1.52", "1.53", "1.54", "1.55", "1.56")  # 1.30 MICRO-PT13; 1.31 MICRO-PT40; 1.32 MICRO-PT42
    assert tr["qualia"]["palaeosurface"]["label"]["it"] == "Paleosuperficie"
    assert tr["dtc_kinds"]["interpolation"]["label"]["it"] == "Interpolazione"


# ── the point in the world ───────────────────────────────────────────────────

def test_a_point_in_the_world_on_a_document():
    g = Graph("W")
    g.add_node(DocumentNode("D", "Sondaggio S1"))
    r = AnnotationRegionNode("R", "S1 · GEO", geometry_kind="point", coords=[[2312000.5, 4640000.25, 22.4]],
                             crs=CRS, resource_id="D")
    g.add_node(r)
    g.add_edge("on", "R", "D", "is_on_resource")
    assert g.edges[-1].edge_type == "is_on_resource"  # allowed: not degraded to generic_connection
    assert is_world_crs(CRS) and not is_world_crs("local") and not is_world_crs(None)
    from s3dgraphy.annotation.reading import measure
    m = measure(g, "R")
    assert m["position_crs"] == [2312000.5, 4640000.25, 22.4]
    assert m["elevation"]["value"] == 22.4 and m["elevation"]["crs"] == CRS and m["elevation"]["reference"] == "absolute"
    assert "position" not in m  # no model frame for a point of the world


# ── the import: regions, labels, controls, the stratigraphy in the core ──────


# ── the tension, normalised as v.surf.rst ────────────────────────────────────


# ── ATTGEO, the control of the carta degli interri ───────────────────────────


# ── the chain: DEM, contours, mesh ───────────────────────────────────────────


# ── the provisional keys of PT9, migrated ────────────────────────────────────

def _pt9_graph():
    """A graph as MICRO-PT9 wrote it: position, crs and heights in
    ExtractorNode.data.spot_height, the extractor extracted_from the
    document, the borehole's position on the document, the property
    «surface»."""
    g = _graph()
    for i, (x, y, z) in enumerate([(0.0, 0.0, 20.0), (40.0, 5.0, 21.0), (10.0, 35.0, 20.6), (38.0, 40.0, 21.8)]):
        d, xid, u = f"sond.S{i}", f"sond.S{i}.GEO.x", f"sond.S{i}.GEO"
        g.add_node(DocumentNode(d, f"S{i}", data={"collar_elevation": z + 8,
                                                  "borehole": {"position": [x, y], "crs": CRS, "AREA": "Celio"}}))
        g.add_node(ExtractorNode(xid, f"S{i} · GEO", data={"spot_height": {
            "position": [x, y], "crs": CRS, "z_max": z, "z_min": None, "type_max": "PQ1", "type_min": None,
            "category": "GEO", "from_collar": False}}))
        g.add_edge(f"{xid}__extracted_from__{d}", xid, d, "extracted_from")
        g.add_node(DocumentaryStratigraphicUnit(u, u))
        g.add_node(PropertyNode(f"{u}.elevation_max_absolute", "elevation_max_absolute", value=z,
                                property_type="elevation_max_absolute"))
        g.add_edge(f"{u}__hp", u, f"{u}.elevation_max_absolute", "has_property")
        g.add_edge(f"{u}__prov", f"{u}.elevation_max_absolute", xid, "has_data_provenance")
    from s3dgraphy.nodes.combiner_node import CombinerNode
    from s3dgraphy.nodes.stratigraphic_node import StructuralVirtualStratigraphicUnit
    g.add_node(CombinerNode("comb.surf.k", "Interpolazione GEO (rst)", data={"interpolation": {
        "category": "GEO", "method": "rst", "params": {"tension": 200.0, "smooth": 0.0}, "crs": CRS,
        "grid": None, "result": {"kind": "derived"}}}))
    for i in range(4):
        g.add_edge(f"c{i}", "comb.surf.k", f"sond.S{i}.GEO.x", "combines")
    g.add_node(StructuralVirtualStratigraphicUnit("usvs.surf.k", "Paleosuperficie GEO"))
    g.add_node(PropertyNode("prop.surf.k", "surface", value="interpolated (rst)", property_type="surface"))
    g.add_edge("u_p", "usvs.surf.k", "prop.surf.k", "has_property")
    g.add_edge("p_c", "prop.surf.k", "comb.surf.k", "has_data_provenance")
    return g


def test_the_migrated_graph_goes_through_the_emjson(tmp_path):
    from s3dgraphy.exporter.emjson_exporter import export_emjson
    from s3dgraphy.importer.emjson_importer import import_emjson
    g = _pt9_graph()
    P.migrate_provisional(g)
    p = tmp_path / "m.em.json"
    export_emjson(g, str(p))
    g2 = import_emjson(str(p))
    g2 = g2[0] if isinstance(g2, (list, tuple)) else g2
    if not hasattr(g2, "nodes"):
        g2 = next(iter(g2.values()))
    a = {s["extractor"]: (s["position"], s["z"], s["crs"]) for s in P.spot_heights(g)}
    b = {s["extractor"]: (s["position"], s["z"], s["crs"]) for s in P.spot_heights(g2)}
    assert a == b and len(a) == 4


# ── the CRS of a table: proposed from the .prj when coherent ─────────────────

def test_the_prj_is_read_and_checked():
    from s3dgraphy.gis import crs as C
    gb = ('PROJCS["Transverse_Mercator",GEOGCS["GCS_International 1909 (Hayford)",DATUM["D_unknown",'
          'SPHEROID["intl",6378388,297]],PRIMEM["Greenwich",0],UNIT["Degree",0.017453292519943295]],'
          'PROJECTION["Transverse_Mercator"],PARAMETER["latitude_of_origin",0],PARAMETER["central_meridian",15],'
          'PARAMETER["scale_factor",0.9996],PARAMETER["false_easting",2520000],PARAMETER["false_northing",0],'
          'UNIT["Meter",1]]')
    assert C.crs_of_prj(gb) == "EPSG:3004"
    wgs = ('GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137,298.257223563]],'
           'PRIMEM["Greenwich",0],UNIT["Degree",0.017453292519943295]]')
    assert C.crs_of_prj(wgs) == "EPSG:4326"
    bbox = (2311560, 4639700, 2313350, 4641070)
    assert "in degrees" in C.coherence("EPSG:4326", bbox)
    assert C.coherence("EPSG:3004", bbox) is None
    assert C.coherence("EPSG:4326", (12.4, 41.8, 12.6, 41.9)) is None
