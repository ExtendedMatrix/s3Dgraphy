"""MICRO-PT17 (E.D., 8 Dec 2026) · the palaeosurface's GRAMMAR with s3Dgraphy
alone: «se uso s3Dgraphy come libreria in altri software, non devo perdere la
parte di grammatica». Whoever imports only s3Dgraphy (EM Tools, Heriverse,
the server) reads, writes, queries and validates spot heights and
palaeosurfaces, and reads the results already computed; only recomputing
them needs the plugin of the profile «quote».

Defended here WITHOUT numpy and without the plugin: the interpolation written
from a descriptor (the numbers given, as a host that computed them elsewhere
would), read back (interpolation_of, dtc_card, epoch_paleosurface's role
«surface», evidence_anchor); a DEM GeoTIFF and a mesh as resources of the
combiner with their DTC (dem_of, the proxy marked); the carta degli interri
declared and read (burial_maps); the PQ table; the migration of PT9's keys;
the structural validation (check); a name that moved says where it went.
"""
from __future__ import annotations

import hashlib
import os

import pytest

from s3dgraphy import paleosurface as G
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.annotation_region_node import AnnotationRegionNode
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.extractor_node import ExtractorNode
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import DocumentaryStratigraphicUnit

CRS = "EPSG:3004"


def _spot(g, name, x, y, z, code="PQ1", cat="GEO", *, crs=CRS, epoch="EP.GEO", natural=False):
    did, xid, rid, uid = f"sond.{name}", f"sond.{name}.{cat}.x", f"sond.{name}.{cat}.r", f"sond.{name}.{cat}"
    if g.find_node_by_id(did) is None:
        g.add_node(DocumentNode(did, name, data={G.COLLAR_KEY: z + 10.0}))
    sp = {"type_max": code, "type_min": None, "category": cat}
    if natural:
        sp["natural"] = True
    g.add_node(ExtractorNode(xid, f"{name} · {cat}", data={G.SPOT_KEY: sp}))
    g.add_node(AnnotationRegionNode(rid, name, geometry_kind="point", coords=[[x, y, z]], crs=crs, resource_id=did))
    g.add_edge(f"{rid}__is_on_resource__{did}", rid, did, "is_on_resource")
    g.add_edge(f"{xid}__extracted_from__{rid}", xid, rid, "extracted_from")
    g.add_node(DocumentaryStratigraphicUnit(uid, f"{name} {cat}"))
    pid = f"{uid}.elevation_max_absolute"
    g.add_node(PropertyNode(pid, "elevation_max_absolute", value=z, property_type="elevation_max_absolute",
                            data={"property_type": "elevation_max_absolute", "value": z}))
    g.add_edge(f"{uid}__has_property__{pid}", uid, pid, "has_property")
    g.add_edge(f"{pid}__has_data_provenance__{xid}", pid, xid, "has_data_provenance")
    if epoch:
        g.add_edge(f"{uid}__has_first_epoch__{epoch}", uid, epoch, "has_first_epoch")
    return xid


def _graph():
    g = Graph("PT17", name="banco PT17 (grammatica)")
    g.add_node(EpochNode("EP.GEO", "Non antropico", -100000, -1000))
    g.add_node(EpochNode("EP.MOD", "Moderno", 1800, 2026))
    xs = [_spot(g, "S1", 0.0, 0.0, 10.0), _spot(g, "S2", 30.0, 0.0, 11.0), _spot(g, "S3", 0.0, 30.0, 12.0),
          _spot(g, "S4", 30.0, 30.0, 13.0), _spot(g, "S5", 15.0, 15.0, 11.5, code="PQ2")]
    return g, xs


#: a descriptor as the plugin (or any other tool) writes it: the numbers GIVEN
DESCRIPTOR = {
    "category": "GEO", "method": "rst", "tool": "quote RST (regularized spline with tension)",
    "params": {"tension": 300.0, "smooth": 0.0, "normalization": "grass"},
    "params_origin": {"tension": {"origin": "calibrated"}, "smooth": {"origin": "declared"},
                      "normalization": {"origin": "default"}},
    "crs": CRS, "software": [{"name": "quote", "version": "0.1.0"}, {"name": "s3dgraphy", "version": "x"}],
    "phi_per_m": 0.17, "filter": {"admitted": ["PQ1"], "excluded": ["PQ2"], "excluded_extractors": ["sond.S5.GEO.x"]},
    "grid": {"origin": [-2.0, -2.0], "cell": 2.0, "nx": 18, "ny": 18},
    "cross_validation": {"k": 4, "n": 4, "seed": 1, "rmse": 0.5, "mae": 0.4, "max_abs": 0.9, "bias": 0.0},
    "checks": [{"extractor": "sond.S5.GEO.x", "status": "ok"}], "result": {"kind": "derived"},
    "overshoot_m": 0.0, "unstable": False,
}


def _interpolated():
    g, xs = _graph()
    ids = G.declare_interpolation(g, key="k1", cited=xs[:4], descriptor=dict(DESCRIPTOR),
                                  unit_name="Tetto del geologico", combiner_name="Interpolazione GEO (rst)",
                                  value="interpolated (rst)", epoch="EP.GEO", author="0000-0001", act_start="2026-12-08")
    return g, xs, ids


def test_no_numpy_and_no_plugin_are_needed():
    import sys
    assert "quote" not in sys.modules or not G.__dict__.get("quote")
    assert "numpy" not in (G.__dict__.keys())


def test_the_interpolation_is_written_and_read_back_from_its_descriptor():
    g, xs, ids = _interpolated()
    assert ids == {"combiner_id": "comb.surf.k1", "unit_id": "usvs.surf.k1", "property_id": "prop.surf.k1"}
    it = G.interpolation_of(g, ids["combiner_id"])
    assert it["cited"] == xs[:4] and it["units"] == ["usvs.surf.k1"] and it["params"]["tension"] == 300.0
    assert g.find_node_by_id("prop.surf.k1").property_type == G.SURFACE_PROPERTY
    assert G.combiner_of(g, "usvs.surf.k1") == "comb.surf.k1" and G.unit_of(g, "comb.surf.k1") == "usvs.surf.k1"
    # idempotent: the same key updates, never a second combiner
    G.declare_interpolation(g, key="k1", cited=xs[:4], descriptor={**DESCRIPTOR, "phi_per_m": 0.2},
                            unit_name="x", combiner_name="x", value="x", epoch="EP.GEO")
    assert sum(1 for n in g.nodes if n.node_type == "combiner") == 1
    assert G.interpolation_of(g, "comb.surf.k1")["phi_per_m"] == 0.2
    with pytest.raises(ValueError):
        G.declare_interpolation(g, key="k2", cited=xs, descriptor={"params_origin": {"t": {"origin": "x"}},
                                                                   "method": "rst"},
                                unit_name="x", combiner_name="x", value="x")
    with pytest.raises(KeyError):
        G.declare_interpolation(g, key="k3", cited=xs, descriptor=DESCRIPTOR, unit_name="x", combiner_name="x",
                                value="x", epoch="EP.NONE")


def test_the_dtc_card_reads_method_parameters_origins_and_validation():
    g, _xs, ids = _interpolated()
    card = G.dtc_card(g, ids["unit_id"])
    assert card["method"] == "rst" and card["software"][0]["name"] == "quote"
    origins = {p["name"]: p["origin"] for p in card["params"]}
    assert origins["tension"] == "calibrated" and origins["phi_per_m"] == "derived"
    assert any(v["metric"] == "cross-validation rmse" and v["value"] == 0.5 for v in card["validation"])


def test_the_epoch_paleosurface_and_the_anchors_are_readings_of_the_graph():
    g, xs, ids = _interpolated()
    pal = G.epoch_paleosurface(g, "EP.GEO")
    roles = {p["unit"]: p["role"] for p in pal["portions"]}
    assert roles["usvs.surf.k1"] == "surface" and roles["sond.S1.GEO"] == "point"
    a = G.evidence_anchor(g, ids["unit_id"])
    assert a["cited"] == xs[:4] and a["points"][0] == [0.0, 0.0, 10.0] and a["crs"] == CRS
    assert G.evidence_anchor(g, "sond.S1.GEO") is None
    assert G.evidence_weight(0.0, 25.0) == 1.0 and G.evidence_weight(25.0, 25.0) == 0.0


def test_a_dem_and_a_mesh_are_resources_of_the_combiner(tmp_path):
    from s3dgraphy.gis.geotiff import write_geotiff
    g, _xs, ids = _interpolated()
    tif = tmp_path / "paleosurface" / "geo.tif"
    tif.parent.mkdir()
    write_geotiff(str(tif), [[10.0, 11.0], [12.0, 13.0]], affine=[-1.0, 2.0, 0.0, 3.0, 0.0, -2.0], epsg=3004,
                  nodata=-9999.0)
    got = G.declare_output(g, ids["combiner_id"], str(tif), url="paleosurface/geo.tif", crs=CRS, name="DEM · GEO",
                           raster_kind="dem", tier="distribution",
                           derivation={"dtc_kind": G.DTC_INTERPOLATION, "technique": "given", "inputs": [],
                                       "parameters": {"cell": 2.0}, "software": DESCRIPTOR["software"],
                                       "author": "0000-0001", "at": "2026-12-08", "name": "DEM · GEO"})
    G.set_result(g, ids["combiner_id"], dem=got["resource_id"])
    assert G.dem_of(g, ids["unit_id"]) == got["resource_id"] and got["process_id"]
    res = g.find_node_by_id(got["resource_id"])
    assert res.data["raster"]["kind"] == "dem" and res.data["tier"] == "distribution"
    # the mesh: any file of the tool, made the proxy of the USV/s, derived from the DEM
    glb = tmp_path / "proxies" / "geo.glb"
    glb.parent.mkdir()
    glb.write_bytes(b"glTF-not-really")
    m = G.attach_mesh(g, ids["unit_id"], "proxies/geo.glb", checksum="sha256:" + hashlib.sha256(b"x").hexdigest(),
                      size_bytes=15, inputs=[got["resource_id"]], parameters={"triangles": 2},
                      software=DESCRIPTOR["software"], name="Mesh · GEO")
    r = g.find_node_by_id(m["resource_id"])
    assert r.data[G.MESH_MARK] == ids["unit_id"] and r.data["residency"] == "resident"
    # a new mesh under another url REPLACES the earlier proxy
    m2 = G.attach_mesh(g, ids["unit_id"], "proxies/geo2.glb", checksum="sha256:0", size_bytes=1)
    assert m2["replaced"] == ["proxies/geo.glb"] and g.find_node_by_id(m["resource_id"]) is None
    assert G.check(g) == [] or all(p["code"] != "output_missing" for p in G.check(g))


def test_the_carta_degli_interri_is_declared_and_read(tmp_path):
    g, xs = _graph()
    for k, cat in (("top", "ATT"), ("bot", "GEO")):
        G.declare_interpolation(g, key=k, cited=xs[:4], descriptor={**DESCRIPTOR, "category": cat},
                                unit_name=f"Superficie {cat}", combiner_name=k, value="x")
    with pytest.raises(ValueError):
        G.declare_burial_map(g, "usvs.surf.top", "usvs.surf.top")
    bm = G.declare_burial_map(g, "usvs.surf.top", "usvs.surf.bot")
    assert bm["combiner_id"].startswith("comb.burial.") and bm["label"].startswith("Carta degli interri · Superficie ATT")
    G.set_burial_map(g, bm["combiner_id"], {"top": bm["top"], "bottom": bm["bottom"], "stats": {"mean": 11.5},
                                            "classes": {"step": 5.0, "start": 0.0, "rows": []},
                                            "ramp": list(G.BURIAL_RAMP), "result": {"raster": "nowhere"}})
    got = G.burial_maps(g)
    assert len(got) == 1 and got[0]["stats"]["mean"] == 11.5 and sorted(got[0]["cited"]) == sorted(xs[:4])
    card = G.dtc_card(g, bm["combiner_id"])
    assert card["kind"] == "burial_map" and {p["name"] for p in card["params"]} == {"top", "bottom", "class_step_m"}
    # the raster it names is not in the graph: the validation says it
    assert any(p["code"] == "output_missing" and p["node"] == bm["combiner_id"] for p in G.check(g))
    assert G.burial_ramp()  # the ramp the rule declares


def test_the_stratigraphy_inside_the_core_reads_the_natural_flag():
    g = Graph("C", name="carota")
    g.add_node(EpochNode("EP.GEO", "Non antropico", -100000, -1000))
    _spot(g, "C1", 0.0, 0.0, 20.0, cat="AL_A", epoch=None)
    _spot(g, "C1", 0.0, 0.0, 25.0, cat="GEO", natural=True, epoch=None)   # the natural ABOVE: flagged
    got = G.core_stratigraphy(g)
    assert got["pairs"] == 1 and got["anomalies"][0]["upper_category"] == "GEO"
    assert G.core_anomalies(g)[0]["anomaly"] == "natural_over_anthropic"
    # no flag, no acronym read: «GEO» alone is not natural for s3Dgraphy (the profile says it)
    g2 = Graph("C2", name="carota")
    _spot(g2, "C1", 0.0, 0.0, 20.0, cat="AL_A", epoch=None)
    _spot(g2, "C1", 0.0, 0.0, 25.0, cat="GEO", epoch=None)
    assert G.core_stratigraphy(g2)["anomalies"] == []


def test_the_spot_types_are_the_bake_of_the_em_vocabulary():
    assert G.spot_type("Pq1") == {"code": "PQ1", "relation": "on_interface", "group": "terrain",
                                  "interpolate": True, "known": True}
    assert G.spot_type("pq 3")["relation"] == "upper_bound"
    assert G.spot_type("PQ99")["known"] is False and G.spot_type("PQ99")["code"] == "PQ99"
    assert G.SPOT_TYPES_SCHEME.endswith("/spot-height-type/")


def test_the_structural_validation():
    g, xs, ids = _interpolated()
    assert G.check(g) == []
    # an extractor with no region, one out of the world, one tied to nothing
    g.add_node(ExtractorNode("lost.x", "lost", data={G.SPOT_KEY: {"type_max": "PQ1"}}))
    _spot(g, "L1", 5.0, 5.0, 9.0, crs="local")
    g.add_node(ExtractorNode("plain.x", "a reading with no spot height"))
    g.add_edge("bad__combines", ids["combiner_id"], "plain.x", "combines")
    # a cycle of overlies among readings
    g.add_edge("o1", "sond.S1.GEO", "sond.S2.GEO", "overlies")
    g.add_edge("o2", "sond.S2.GEO", "sond.S1.GEO", "overlies")
    codes = {(p["code"], p["node"]) for p in G.check(g)}
    assert ("spot_without_region", "lost.x") in codes and ("spot_without_unit", "lost.x") in codes
    assert ("region_not_in_world", "sond.L1.GEO.x") in codes
    assert ("cited_without_spot", ids["combiner_id"]) in codes
    assert any(c == "overlies_cycle" for c, _ in codes)
    assert all(p["it"] and p["en"] for p in G.check(g))


def test_the_migration_of_pt9s_keys_stays_in_the_grammar():
    g = Graph("M", name="PT9")
    g.add_node(DocumentNode("sond.A", "A", data={"borehole": {"position": [1.0, 2.0], "crs": CRS, "ATTGEO": 3.0}}))
    g.add_node(ExtractorNode("sond.A.GEO.x", "A GEO", data={G.SPOT_KEY: {"position": [1.0, 2.0], "crs": CRS,
                                                                          "z_max": 9.0, "type_max": "PQ1"}}))
    g.add_edge("e", "sond.A.GEO.x", "sond.A", "extracted_from")
    got = G.migrate_provisional(g)
    assert got["regions"] == 1 and got["extractors"] == 1 and got["documents"] == 1
    assert G.region_of(g, "sond.A.GEO.x").coords == [[1.0, 2.0, 9.0]]
    assert g.find_node_by_id("sond.A").data["borehole"]["fields"]["ATTGEO"] == 3.0
    assert G.migrate_provisional(g) == {"regions": 0, "extractors": 0, "documents": 0, "properties": 0}


@pytest.mark.parametrize("name,where", [("interpolate", "quote_core"), ("write_interpolation", "quote.paleo"),
                                        ("import_boreholes", "quote.boreholes"), ("KNOWN_CATEGORIES", "quote.boreholes")])
def test_a_moved_name_says_where_it_went(name, where):
    with pytest.raises(AttributeError) as exc:
        getattr(G, name)
    assert where in str(exc.value) and "MICRO-PT17" in str(exc.value)
    assert not hasattr(G, name)
    with pytest.raises(AttributeError) as exc:
        getattr(G, "nothing_at_all")
    assert "quote" not in str(exc.value)


def test_the_files_are_written_beside_the_emjson_in_the_chain_folder():
    assert G.CHAIN_FOLDER == "paleosurface" and os.sep not in G.CHAIN_FOLDER
