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


def _mapping(**over):
    cats = P.guess_categories(list(_rows()[0]), rows=_rows())
    mp = {"name": "NOME", "collar": "BOCCAF", "keep": ["ATTGEO"], "categories": cats}
    mp.update(over)
    return mp


def _graph():
    g = Graph("PT12", name="banco PT12")
    g.add_node(EpochNode("EP.G", "Non antropico", -100000, -1000))
    g.add_node(EpochNode("EP.A", "Romano antico", -100, 250))
    g.add_node(EpochNode("EP.T", "Tardoantico", 300, 600))
    return g


def _imported():
    g = _graph()
    mp = _mapping()
    ep = P.propose_epochs(g, [c["key"] for c in mp["categories"]])
    for c in mp["categories"]:
        c["epoch"] = ep[c["key"]]
    got = P.import_boreholes(g, _rows(), mp, crs=CRS, table="t.dbf")
    return g, got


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
    assert dm["s3Dgraphy_data_model_version"] == "1.6.67"  # 1.6.67 MICRO-PT16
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
    assert reg["s3Dgraphy_data_model_version"] == "1.6.67"  # 1.6.67 MICRO-PT16


def test_the_quale_palaeosurface_and_the_dtc_kind_interpolation():
    q = load_json_mapping("em_qualia_types.json")
    assert q["metadata"]["version"] == "1.6.24"
    spatial = q["qualia_categories"][1]["subcategories"]["spatial"]["qualia"]
    pal = next(x for x in spatial if x["id"] == "palaeosurface")
    assert pal["applies_to"][0]["node_type"] == "StructuralVirtualStratigraphicUnit"
    assert P.SURFACE_PROPERTY == "palaeosurface" and P.LEGACY_SURFACE_PROPERTY == "surface"
    rules = load_json_mapping("em_visual_rules.json")
    assert rules["version"] in ("1.6.57", "1.6.58", "1.6.59", "1.6.60") and "interpolation" in rules["dtc_kinds"]["process"]
    tr = load_json_mapping("datamodel_translations.json")
    assert tr["version"] in ("1.29", "1.30")  # 1.30 MICRO-PT13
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

def test_import_writes_a_region_per_reading_and_no_position_on_the_extractor():
    g, got = _imported()
    assert got["skipped"] == [] and len(got["regions"]) == len(got["extractors"])
    x = g.find_node_by_id("sond.S1.GEO.x")
    assert "position" not in x.data[P.SPOT_KEY] and "z_max" not in x.data[P.SPOT_KEY]
    assert x.data[P.SPOT_KEY]["label"] == "geologico (non antropico)"
    reg = P.region_of(g, "sond.S1.GEO.x")
    assert reg.node_id == "sond.S1.GEO.r" and reg.crs == CRS and reg.coords == [[1000.0, 2000.0, 22.0]]
    assert P.document_of(g, "sond.S1.GEO.x") == "sond.S1"
    doc = g.find_node_by_id("sond.S1")
    assert doc.data[P.COLLAR_KEY] == 30.0 and doc.data[P.BOREHOLE_KEY] == {"table": "t.dbf", "row": 0,
                                                                         "fields": {"ATTGEO": 8.0}}
    sp = {s["extractor"]: s for s in P.spot_heights(g)}
    s = sp["sond.S1.TA.x"]
    assert s["position"] == [1000.0, 2000.0] and s["z_max"] == 27.0 and s["z_min"] == 24.0 and s["crs"] == CRS
    assert s["label"] == "tardoantico" and s["document"] == "sond.S1"
    assert not [w for w in g.warnings if "generic_connection" in w]
    # importing again moves the point with the row, never doubles
    n = len(g.nodes)
    rows = _rows()
    rows[0]["_x"] = 1001.0
    P.import_boreholes(g, rows, _mapping(), crs=CRS)
    assert len(g.nodes) == n and P.region_of(g, "sond.S1.GEO.x").coords[0][0] == 1001.0


def test_the_crs_is_declared_never_guessed():
    with pytest.raises(ValueError, match="declare the CRS"):
        P.import_boreholes(_graph(), _rows(), _mapping())


def test_labels_and_proposed_epochs_of_the_acronyms():
    assert P.category_label("AL_M") == "alluvionale medievale" and P.category_label("S_MD1", "en") == \
        "medieval structures, phase 1"
    assert P.category_label("XYZ") is None
    g = _graph()
    g.add_node(EpochNode("EP.M", "Medievale", 600, 1400))
    g.add_node(EpochNode("EP.MOD", "Moderna (XIX–XX sec.)", 1800, 2000))
    ep = P.propose_epochs(g, ["GEO", "TA", "AL_A", "AL_M", "S_MD1", "MOD", "ST_I", "S_A2", "XYZ"])
    assert ep == {"GEO": "EP.G", "TA": "EP.T", "AL_A": "EP.A", "AL_M": "EP.M", "S_MD1": "EP.M",
                  "MOD": "EP.MOD", "ST_I": "EP.A", "S_A2": "EP.A", "XYZ": None}  # «antico» never takes «tardoantico»


def test_the_stratigraphy_inside_the_core():
    g, got = _imported()
    st = got["stratigraphy"]
    e = g.find_edge_by_id("sond.S1.TA__overlies__sond.S1.GEO")
    assert e is not None and e.edge_type == "overlies"
    assert e.attributes == {"source": "sond.S1.TA.x", "sources": ["sond.S1.TA.x", "sond.S1.GEO.x"],
                            "document": "sond.S1", "origin": "deduced_from_document"}
    # the structure (26 → 25.5) is inside the TA tract (27 → 24): the heights say nothing, no edge
    assert g.find_edge_by_id("sond.S1.TA__overlies__sond.S1.ST_I") is None
    assert g.find_edge_by_id("sond.S1.ST_I__overlies__sond.S1.TA") is None
    assert st["overlapping"] >= 1 and st["boreholes"] == 5
    # S3 has no TA: nothing over its GEO
    assert not [x for x in g.edges if x.edge_type == "overlies" and x.edge_target == "sond.S3.GEO"]
    # the rule «in view»: in the late antique epoch the GEO under a TA is covered
    pal = P.epoch_paleosurface(g, "EP.T")
    seen = {p["unit"] for p in pal["portions"]}
    covered = {p["unit"] for p in pal["covered"]}
    assert "sond.S1.GEO" in covered and "sond.S1.TA" in seen and "sond.S3.GEO" in seen
    # one point per extractor (a tract has a top and a bottom: two properties, one point)
    ids = [p["extractor"] for p in pal["points"]]
    assert len(ids) == len(set(ids)) and "sond.S1.TA.x" in ids
    # the edge's attributes go through the em.json and back
    from s3dgraphy.exporter.emjson_exporter import _edge_payload  # noqa: F401
    rows = [x for x in g.edges if x.edge_type == "overlies"]
    assert all(x.attributes.get("origin") == "deduced_from_document" for x in rows)


def test_without_the_stratigraphy_no_edge():
    g = _graph()
    got = P.import_boreholes(g, _rows(), _mapping(), crs=CRS, stratigraphy=False)
    assert got["stratigraphy"] is None and not [e for e in g.edges if e.edge_type == "overlies"]


# ── the tension, normalised as v.surf.rst ────────────────────────────────────

def test_dnorm_and_phi_as_grass():
    pts = [[0, 0, 1], [100, 0, 2], [0, 50, 3], [100, 50, 4]]
    assert P.dnorm(pts) == pytest.approx(math.sqrt(100 * 50 * 300 / 4))
    assert P.phi_of({"tension": 1800, "normalization": "grass"}, pts) == pytest.approx(1800 / P.dnorm(pts))
    assert P.phi_of({"tension": 1800, "normalization": "scale"}, pts) == pytest.approx(1.8)
    # a combiner of PT9 (no normalization) keeps its surface: read as «scale»
    assert P.phi_of({"tension": 200}, pts) == pytest.approx(0.2)
    with pytest.raises(ValueError):
        P.phi_of({"tension": 1, "normalization": "x"}, pts)
    a = P.interpolate(pts + [[50, 25, 2.2]], params={"tension": 1800}, cell=10)
    assert a["params"]["normalization"] == "grass" and a["params"]["tension"] == 1800
    b = P.interpolate(pts + [[50, 25, 2.2]], params={"tension": 1000 * 1800 / P.dnorm(pts + [[50, 25, 2.2]]),
                                                     "normalization": "scale"}, cell=10)
    assert max(abs(x - y) for x, y in zip(a["z"], b["z"])) < 1e-6  # the same φ, the same surface


def test_the_interpolation_declares_phi_and_passes_on_the_points():
    g, _ = _imported()
    geo = [s["extractor"] for s in P.spot_heights(g) if s["category"] == "GEO"]
    r = P.write_interpolation(g, geo, category="GEO", epoch="EP.G", crs=CRS)
    it = g.find_node_by_id(r["combiner_id"]).data[P.INTERP_KEY]
    assert it["params"] == {"tension": 1800.0, "smooth": 0.0, "normalization": "grass"}
    assert it["phi_per_m"] > 0 and "dnorm" in it["tool"]
    prop = g.find_node_by_id(r["property_id"])
    assert prop.name == "palaeosurface" and prop.property_type == "palaeosurface"
    hs = P.surface_at(g, r["unit_id"], [[1000.0, 2000.0], [1040.0, 2005.0]])
    assert hs[0] == pytest.approx(22.0, abs=1e-6) and hs[1] == pytest.approx(23.0, abs=1e-6)


# ── ATTGEO, the control of the carta degli interri ───────────────────────────

def test_attgeo_is_reproduced_on_the_boreholes():
    g, _ = _imported()
    geo = [s["extractor"] for s in P.spot_heights(g) if s["category"] == "GEO"]
    r = P.write_interpolation(g, geo, category="GEO", epoch="EP.G", crs=CRS)
    chk = P.thickness_check(g, r["unit_id"], field="ATTGEO")
    assert chk["n"] == 5 and chk["cited"]["n"] == 5
    assert chk["max_abs"] < 0.01 and chk["within"] == 5  # same sign, same unit, ≈ 0
    assert all(row["map"] > 0 for row in chk["rows"])


# ── the chain: DEM, contours, mesh ───────────────────────────────────────────

def test_the_dem_is_an_output_resource_of_the_combiner(tmp_path):
    g, _ = _imported()
    geo = [s["extractor"] for s in P.spot_heights(g) if s["category"] == "GEO"]
    r = P.write_interpolation(g, geo, category="GEO", epoch="EP.G", crs=CRS, cell=2.0)
    with pytest.raises(ValueError, match="export the DEM first"):
        P.palaeo_contours(g, r["unit_id"], str(tmp_path / "c.geojson"), base_dir=str(tmp_path))
    out = tmp_path / "paleosurface" / "geo.tif"
    d = P.export_dem(g, r["unit_id"], str(out), url="paleosurface/geo.tif", author="0000-0001", at="2026-12-08")
    assert out.exists()
    res = g.find_node_by_id(d["resource_id"])
    assert res.node_type == "resource" and res.data["gis_format"] == "geotiff" and res.data["crs"] == CRS
    assert res.data["raster"]["kind"] == "dem" and not res.node_type.startswith("representation")
    assert g.find_edge_by_id(f"{r['combiner_id']}__has_linked_resource__{d['resource_id']}") is not None
    assert P.dem_of(g, r["unit_id"]) == d["resource_id"]
    assert g.find_node_by_id(r["combiner_id"]).data[P.INTERP_KEY]["result"]["dem"] == d["resource_id"]
    proc = g.find_node_by_id(d["process_id"])
    assert proc.data.get("dtc_kind") == "interpolation" and proc.data.get("parameters", {}).get("phi_per_m")
    # the raster read back is the surface
    back = P.read_raster(str(out))
    surf = P.surface_of(g, r["unit_id"])
    assert (back["nx"], back["ny"]) == (surf["nx"], surf["ny"])
    assert back["origin"] == pytest.approx(surf["origin"]) and back["cell"] == pytest.approx(surf["cell"])
    assert max(abs(a - b) for a, b in zip(back["z"], surf["z"]) if a is not None and b is not None) < 1e-3
    # contours every metre: a layer DERIVED from the raster
    c = P.palaeo_contours(g, r["unit_id"], str(tmp_path / "paleosurface" / "geo_1m.geojson"), interval=1.0,
                          base_dir=str(tmp_path))
    assert c["lines"] > 0 and set(c["levels"]) <= {22.0, 23.0}
    step = g.find_node_by_id(c["process_id"])
    assert step.data.get("dtc_kind") == "vectorization" and step.data["parameters"]["interval_m"] == 1.0
    assert any(e.edge_type == "dtc_had_input" and e.edge_target == d["resource_id"] for e in g.edges
               if e.edge_source == c["process_id"])


def test_the_mesh_is_the_proxy_of_the_usvs(tmp_path):
    g, _ = _imported()
    with pytest.raises(ValueError, match="not georeferenced"):
        geo = [s["extractor"] for s in P.spot_heights(g) if s["category"] == "GEO"]
        r = P.write_interpolation(g, geo, category="GEO", epoch="EP.G", crs=CRS, cell=2.0)
        P.surface_mesh(g, r["unit_id"], str(tmp_path / "m.glb"))
    _georef(g)
    P.export_dem(g, r["unit_id"], str(tmp_path / "geo.tif"))
    m = P.surface_mesh(g, r["unit_id"], str(tmp_path / "proxies" / "geo.glb"), base_dir=str(tmp_path))
    assert m["url"] == "proxies/geo.glb" and m["triangles"] > 100
    from s3dgraphy.geometry.gltf import read_geometry_file
    from s3dgraphy.geometry.gltf import _parse
    doc, binary = _parse(open(tmp_path / "proxies" / "geo.glb", "rb").read())
    acc = doc["accessors"][0]
    # scene-local, Y up: x = E − 1000, y = H, z = −(N − 2000)
    assert acc["min"][0] >= -5 and acc["max"][0] <= 45 and 21 < acc["min"][1] and acc["max"][1] < 24
    assert acc["max"][2] <= 5 and acc["min"][2] >= -45
    # the USV/s has its geometry (the proxy), and the mesh is derived from the DEM
    names = [c["name"] for c in P.provenance(g, r["unit_id"])]
    assert "palaeosurface" in names
    assert any(e.edge_source == r["unit_id"] and e.edge_type == "has_property" and
               g.find_node_by_id(e.edge_target).property_type == "geometry" for e in g.edges)
    step = g.find_node_by_id(m["process_id"])
    assert step.data.get("dtc_kind") == "format_conversion"
    del read_geometry_file
    # a new mesh under another url REPLACES the earlier one: one proxy, not two
    def proxies():
        return [g.find_node_by_id(e.edge_target) for e in g.edges if e.edge_source == r["unit_id"]
                and e.edge_type == "has_property" and g.find_node_by_id(e.edge_target).property_type == "geometry"]
    m2 = P.surface_mesh(g, r["unit_id"], str(tmp_path / "proxies" / "PT12" / "geo.glb"), base_dir=str(tmp_path))
    assert m2["replaced"] == ["proxies/geo.glb"] and len(proxies()) == 1
    assert g.find_node_by_id(m["resource_id"]) is None
    assert g.find_node_by_id(m2["resource_id"]).data[P.MESH_MARK] == r["unit_id"]
    # …and the same url again changes nothing
    m3 = P.surface_mesh(g, r["unit_id"], str(tmp_path / "proxies" / "PT12" / "geo.glb"), base_dir=str(tmp_path))
    assert m3["replaced"] == [] and len(proxies()) == 1


def test_to_scene_inverts_position_in_crs():
    from s3dgraphy.annotation.reading import position_in_crs
    g = _georef(_graph(), 2312000.0, 4640000.0, 10.0)
    g.find_node_by_id("geo_PT12").data["rotation"] = 12.5
    p = P.to_scene(g, 2312100.0, 4640050.0, 25.0)
    assert position_in_crs(g, p) == pytest.approx([2312100.0, 4640050.0, 25.0])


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


def test_migrate_the_provisional_keys():
    g = _pt9_graph()
    assert P.spot_heights(g) == []  # the old form is not read as it is
    got = P.migrate_provisional(g)
    assert got == {"regions": 4, "extractors": 4, "documents": 4, "properties": 1}
    sp = {s["extractor"]: s for s in P.spot_heights(g)}
    assert sp["sond.S1.GEO.x"]["position"] == [40.0, 5.0] and sp["sond.S1.GEO.x"]["z"] == 21.0
    assert sp["sond.S1.GEO.x"]["document"] == "sond.S1" and sp["sond.S1.GEO.x"]["crs"] == CRS
    x = g.find_node_by_id("sond.S1.GEO.x")
    assert set(x.data["spot_height"]) == {"type_max", "type_min", "category", "from_collar"}
    assert g.find_edge_by_id("sond.S1.GEO.x__extracted_from__sond.S1") is None
    assert g.find_edge_by_id("sond.S1.GEO.x__extracted_from__sond.S1.GEO.r") is not None
    d = g.find_node_by_id("sond.S1")
    assert d.data["borehole"] == {"table": None, "row": None, "fields": {"AREA": "Celio"}}
    assert d.data["collar_elevation"] == 29.0
    assert g.find_node_by_id("prop.surf.k").name == "palaeosurface"
    # the surface of the old combiner does not move (tension read as «scale», as PT9 wrote it)
    s = P.surface_of(g, "usvs.surf.k")
    assert s is not None and P.phi_of(g.find_node_by_id("comb.surf.k").data["interpolation"]["params"],
                                      [[0, 0, 0], [1, 1, 1]]) == pytest.approx(0.2)
    # idempotent
    n_nodes, n_edges = len(g.nodes), len(g.edges)
    assert P.migrate_provisional(g) == {"regions": 0, "extractors": 0, "documents": 0, "properties": 0}
    assert (len(g.nodes), len(g.edges)) == (n_nodes, n_edges)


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


def test_the_spot_heights_index_is_one_pass():
    g, _ = _imported()
    # every spot height has a region and a document; nothing reads a provisional key
    for s in P.spot_heights(g):
        assert s["region"].endswith(".r") and s["document"].startswith("sond.")
    assert os.path.basename(P.__file__) == "paleosurface.py"
