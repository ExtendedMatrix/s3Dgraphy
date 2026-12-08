"""MICRO-PT18 (E.D., 8 Dec 2026) — what an extractor takes in: nothing new in
``data``; what it states about what it read is a PropertyNode with
``has_data_provenance`` → the extractor (the first shore), tied to the unit
with one more ``has_property`` (the second shore); the georeference of a
sounding is its document's; the place of a reading in the world is DERIVED.
"""
import json
import math

import pytest

from s3dgraphy import paleosurface as G
from s3dgraphy import readings as R
from s3dgraphy import extractors_space as XS
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.annotation_region_node import AnnotationRegionNode
from s3dgraphy.nodes.combiner_node import CombinerNode
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.extractor_node import ExtractorNode
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import DocumentaryStratigraphicUnit

CRS = "EPSG:3004"


def _graph():
    g = Graph("PT18", name="banco PT18")
    g.add_node(EpochNode("EP.GEO", "Non antropico", -100000, -1000))
    g.add_node(EpochNode("EP.TA", "Tardoantico", 300, 600))
    return g


def _reading(g, doc, key, *, depth_top=None, depth_bottom=None, z_max=None, z_min=None, code="PQ1", cat="GEO"):
    xid = f"{doc}.{key}.x"
    g.add_node(ExtractorNode(xid, f"{doc} · {key}", description="the passage read"))
    g.add_edge(f"{xid}__extracted_from__{doc}", xid, doc, "extracted_from")
    R.write_spot(g, xid, type_max=code, category=cat, depth_top=depth_top, depth_bottom=depth_bottom)
    for q, v in zip(R.HEIGHT_QUALIA, (z_max, z_min)):
        if v is not None:
            R.assert_reading(g, xid, q, v)
    return xid


# ── the rule: nothing new in data ───────────────────────────────────────────

def test_a_reading_writes_no_key_in_data_and_the_link_is_one_edge_more():
    g = _graph()
    g.add_node(DocumentNode("D1", "Sondaggio 1"))
    R.set_head(g, "D1", position=[1000.0, 2000.0, 30.0], crs=CRS)
    xid = _reading(g, "D1", "GEO", z_max=22.0)
    assert R.data_keys(g) == []
    assert set(g.find_node_by_id(xid).data) == set()               # the act: nothing but its tie and its text
    # the state «to link»: properties of scope «unit» with provenance and no
    # unit (MICRO-PT21: the type of evidence is of the act, never to link)
    todo = R.unlinked_readings(g)
    assert {r["quale"] for r in todo} == {"evidence_category", "elevation_max_absolute"}
    nodes_before = {n.node_id for n in g.nodes}
    edges_before = {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges}
    g.add_node(DocumentaryStratigraphicUnit("USD1", "GEO in S1"))
    added = R.link_reading(g, xid, "USD1")
    edges_after = {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges}
    # only has_property edges are added, one per property; nothing moves, nothing changes type
    assert edges_before <= edges_after
    assert {t for _, t, _ in edges_after - edges_before} == {"has_property"}
    assert len(edges_after - edges_before) == len(added) == 2
    assert {n.node_id for n in g.nodes} == nodes_before | {"USD1"}
    assert R.unlinked_readings(g) == []
    assert R.link_reading(g, xid, "USD1") == []                    # idempotent


def test_the_georeference_is_the_documents_and_the_collar_is_not_in_data():
    """MICRO-PT21: the collar and the axis are READINGS of the record (the head,
    the axis), no longer properties of the document."""
    g = _graph()
    g.add_node(DocumentNode("D1", "Sondaggio 1"))
    got = R.set_head(g, "D1", position=[1000.0, 2000.0, 30.0], crs=CRS, inclination=12, azimuth=45,
                     fields={"ATTGEO": 8.0})
    edges = {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges}
    assert ("D1.head", "extracted_from", "D1") in edges and ("D1.axis", "extracted_from", "D1") in edges
    assert ("D1", "has_property", got["position"]) not in edges
    assert (got["position"], "has_data_provenance", "D1.head") in edges
    assert (got["orientation"], "has_data_provenance", "D1.axis") in edges
    h = R.head_of(g, "D1")
    assert h == {"position": [1000.0, 2000.0, 30.0], "crs": CRS, "inclination": 12.0, "azimuth": 45.0,
                 "fields": {"ATTGEO": 8.0}, "head": "D1.head", "axis": "D1.axis"}
    assert "collar_elevation" not in g.find_node_by_id("D1").data
    with pytest.raises(ValueError, match="CRS"):
        R.set_head(g, "D1", position=[1.0, 2.0])


# ── the position in the world is derived ────────────────────────────────────

def test_an_inclined_sounding_places_its_readings_along_the_axis():
    """A synthetic sounding inclined 30° from the vertical, azimuth 90° (towards
    east): a reading 10 m down the core is 5 m east and 8.660 m below the collar."""
    g = _graph()
    g.add_node(DocumentNode("D30", "Sondaggio inclinato"))
    R.set_head(g, "D30", position=[100.0, 200.0, 50.0], crs=CRS, inclination=30, azimuth=90)
    x1 = _reading(g, "D30", "TA", depth_top=10.0, depth_bottom=12.0, cat="TA")
    w = R.reading_position(g, x1)
    assert w["source"] == "document" and w["crs"] == CRS
    assert w["top"] == pytest.approx([105.0, 200.0, 50.0 - 10.0 * math.cos(math.radians(30))])
    assert w["bottom"] == pytest.approx([106.0, 200.0, 50.0 - 12.0 * math.cos(math.radians(30))])
    assert w["position"] == pytest.approx([105.0, 200.0])
    # a reading that gives an ABSOLUTE height is placed on the axis at that height
    x2 = _reading(g, "D30", "GEO", z_max=50.0 - 20.0 * math.cos(math.radians(30)))
    w2 = R.reading_position(g, x2)
    assert w2["top"] == pytest.approx([110.0, 200.0, 50.0 - 20.0 * math.cos(math.radians(30))])
    # azimuth 0 = grid north
    g.add_node(DocumentNode("DN", "verso nord"))
    R.set_head(g, "DN", position=[0.0, 0.0, 10.0], crs=CRS, inclination=30, azimuth=0)
    x3 = _reading(g, "DN", "GEO", depth_top=2.0)
    assert R.reading_position(g, x3)["top"] == pytest.approx([0.0, 1.0, 10.0 - 2.0 * math.cos(math.radians(30))])
    # the spot heights and the Space read the derived place (the Space gets the tract too)
    sp = {s["extractor"]: s for s in G.spot_heights(g)}
    assert sp[x1]["position"] == pytest.approx([105.0, 200.0]) and sp[x1]["position_source"] == "document"
    items = {i["extractor"]: i for i in XS.placed_extractors(g)["items"]}
    assert items[x1]["frame"] == "world" and items[x1]["crs"] == CRS and items[x1]["region"] is None
    assert items[x1]["track"][0] == pytest.approx(w["top"]) and items[x1]["track"][1] == pytest.approx(w["bottom"])
    assert items[x2]["vertices"][0][:2] == pytest.approx([110.0, 200.0])


def test_the_importer_computes_heights_along_an_inclined_axis(tmp_path):
    from s3dgraphy.importer import spot_heights as S
    import csv
    p = tmp_path / "incl.csv"
    with open(p, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["id", "x", "y", "boccaforo", "incl", "azim", "geo"])
        w.writerow(["S1", "100", "200", "50", "30", "90", "10"])
    m = {"name": "incl", "kind": "spot_heights", "source_settings": {"format_type": "csv"},
         "spot_heights": {"prefix": "i", "crs": CRS, "record": {"id": "id"},
                          "position": {"x": "x", "y": "y", "inclination": "incl", "azimuth": "azim"},
                          "reference": {"column": "boccaforo", "collar": True}, "heights": "depth",
                          "categories": [{"key": "GEO", "columns": {"max": "geo"}}]}}
    assert S.validate(m)["ok"], S.validate(m)
    g = _graph()
    rep = S.run(g, m, str(p))
    assert rep["extractors"] == 1 and rep["placed"] == 1
    z = g.find_node_by_id("i.S1.GEO.elevation_max_absolute").value
    assert z == pytest.approx(50.0 - 10.0 * math.cos(math.radians(30)), abs=1e-3)
    w = R.reading_position(g, "i.S1.GEO.x")
    assert w["top"][:2] == pytest.approx([105.0, 200.0])
    assert R.data_keys(g) == []


def test_a_reading_on_a_shared_document_states_its_own_place():
    g = _graph()
    g.add_node(DocumentNode("PUB", "Gatti 1902"))
    xid = "PUB.A7.x"
    g.add_node(ExtractorNode(xid, "A7"))
    g.add_edge(f"{xid}__extracted_from__PUB", xid, "PUB", "extracted_from")
    R.write_spot(g, xid, type_max="PQ1", category="TA", position=[10.0, 20.0], crs=CRS)
    R.assert_reading(g, xid, "elevation_max_absolute", 42.5)
    w = R.reading_position(g, xid)
    assert w["source"] == "reading" and w["top"] == [10.0, 20.0, 42.5]


# ── the combiner: the parameters are its properties ─────────────────────────

def test_the_descriptor_of_a_computation_is_properties_of_the_combiner():
    g = _graph()
    g.add_node(CombinerNode("C1", "Interpolazione"))
    d = {"method": "rst", "tool": "quote RST", "params": {"tension": 300.0, "smooth": 0.0},
         "params_origin": {"tension": {"origin": "calibrated", "calibration": {"metric": "rmse", "best": 300}},
                           "smooth": {"origin": "declared"}},
         "crs": CRS, "grid": {"origin": [0, 0], "cell": 2.0, "nx": 3, "ny": 3}, "result": {"kind": "derived"}}
    back = R.write_descriptor(g, "C1", "interpolation", d)
    assert back == d
    assert "interpolation" not in g.find_node_by_id("C1").data
    props = {e.edge_source for e in g.edges if e.edge_target == "C1" and e.edge_type == "has_data_provenance"}
    assert "C1.interpolation.param.tension" in props and "C1.interpolation.method" in props
    t = g.find_node_by_id("C1.interpolation.param.tension")
    assert t.value == 300.0 and t.data["origin"] == "calibrated" and t.property_type == "computation_parameter"
    # replacing the descriptor removes the keys gone
    d2 = dict(d)
    d2.pop("grid")
    R.write_descriptor(g, "C1", "interpolation", d2)
    assert g.find_node_by_id("C1.interpolation.grid") is None
    assert R.read_descriptor(g, "C1", "interpolation") == d2


# ── the migration of the files before PT18 (round trip) ─────────────────────

def _legacy_graph():
    """A file as PT12–PT17 wrote it: spot_height, refers_to, collar_elevation,
    borehole.fields, interpolation in data, the readings' world regions."""
    g = _graph()
    g.add_node(DocumentNode("sond.S1", "S1", data={"collar_elevation": 30.0,
                                                   "borehole": {"table": "t.dbf", "row": 0, "fields": {"ATTGEO": 8.0}}}))
    xs = []
    for cat, z, code, ep in (("TA", 27.0, "PQ5", "EP.TA"), ("GEO", 22.0, "PQ1", "EP.GEO")):
        xid, uid, rid = f"sond.S1.{cat}.x", f"sond.S1.{cat}", f"sond.S1.{cat}.r"
        sp = {"type_max": code, "type_min": None, "category": cat, "from_collar": False,
              "label": cat.lower(), "record": {"table": "t.dbf", "row": 0, "id": "S1"}}
        if cat == "GEO":
            sp["natural"] = True
            sp["qualifier_max"] = "le"
        g.add_node(ExtractorNode(xid, f"S1 · {cat}", data={"spot_height": sp,
                                                            "refers_to": {"from_epoch": ep, "to_epoch": ep, "set_by": "import"}}))
        g.add_node(AnnotationRegionNode(rid, f"S1 {cat}", geometry_kind="point", coords=[[1000.0, 2000.0, z]], crs=CRS,
                                        resource_id="sond.S1"))
        g.add_edge(f"{rid}__is_on_resource__sond.S1", rid, "sond.S1", "is_on_resource")
        g.add_edge(f"{xid}__extracted_from__{rid}", xid, rid, "extracted_from")
        g.add_node(DocumentaryStratigraphicUnit(uid, f"S1 {cat}"))
        pid = f"{uid}.elevation_max_absolute"
        g.add_node(PropertyNode(pid, "elevation_max_absolute", value=z, property_type="elevation_max_absolute",
                                data={"property_type": "elevation_max_absolute", "value": z}))
        g.add_edge(f"{uid}__has_property__{pid}", uid, pid, "has_property")
        g.add_edge(f"{pid}__has_data_provenance__{xid}", pid, xid, "has_data_provenance")
        g.add_edge(f"{uid}__has_first_epoch__{ep}", uid, ep, "has_first_epoch")
        xs.append(xid)
    g.add_node(CombinerNode("comb.surf.k", "Interpolazione GEO",
                            data={"interpolation": {"method": "rst", "params": {"tension": 1800.0},
                                                    "params_origin": {"tension": {"origin": "remembered",
                                                                                  "remembered": [1800, 300]}},
                                                    "crs": CRS, "category": "GEO"}}))
    g.add_edge("comb.surf.k__combines__sond.S1.GEO.x", "comb.surf.k", "sond.S1.GEO.x", "combines")
    return g, xs


def test_the_migration_moves_every_key_and_keeps_every_reading():
    g, xs = _legacy_graph()
    before = {s["extractor"]: s for s in G.spot_heights(g)}
    it_before = G.interpolation_of(g, "comb.surf.k")
    refers_before = {x: XS.refers_to_of(g, x) for x in xs}
    assert len(R.data_keys(g)) == 2 * 2 + 1 + 1                     # 2 extractors × 2, collar, interpolation
    rep = R.migrate(g)
    assert rep["extractors"] == 2 and rep["refers_to"] == 2 and rep["documents"] == 1
    assert rep["combiners"] == 1 and rep["regions_removed"] == 2 and rep["kept"] == []
    assert R.data_keys(g) == []
    assert "fields" not in g.find_node_by_id("sond.S1").data["borehole"]
    after = {s["extractor"]: s for s in G.spot_heights(g)}
    for x in xs:
        for k in ("position", "crs", "z", "z_max", "code", "category", "label", "natural", "units", "document"):
            assert after[x][k] == before[x][k], (x, k)
        assert after[x]["position_source"] == "document"
        assert XS.refers_to_of(g, x) == refers_before[x]
    assert R.readings_of(g, "sond.S1.GEO.x")["elevation_max_absolute"]["qualifier"] == "le"   # a bound of the height
    it_after = G.interpolation_of(g, "comb.surf.k")
    assert it_after == it_before
    assert R.head_of(g, "sond.S1")["fields"] == {"ATTGEO": 8.0}
    # the second shore: each USD has the properties its reading states
    assert set(R.readings_of(g, "sond.S1.GEO.x")["evidence_category"]["units"]) == {"sond.S1.GEO"}
    assert g.find_node_by_id("sond.S1.GEO.x").data["record"]["id"] == "S1"
    # idempotent
    again = R.migrate(g)
    assert again["extractors"] == again["documents"] == again["combiners"] == again["regions_removed"] == 0
    assert G.check(g) == []


def test_the_migrated_graph_round_trips_through_the_emjson(tmp_path):
    from s3dgraphy.exporter.emjson_exporter import export_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    g, xs = _legacy_graph()
    R.migrate(g)
    out = tmp_path / "pt18.em.json"
    export_emjson(g, str(out))
    g2, _w = parse_emjson(json.loads(out.read_text(encoding="utf-8")))
    assert R.data_keys(g2) == []
    a = {s["extractor"]: {k: s[k] for k in ("position", "z", "code", "category", "natural", "units")}
         for s in G.spot_heights(g)}
    b = {s["extractor"]: {k: s[k] for k in ("position", "z", "code", "category", "natural", "units")}
         for s in G.spot_heights(g2)}
    assert a == b
    assert G.interpolation_of(g2, "comb.surf.k")["params_origin"]["tension"]["remembered"] == [1800, 300]
    assert R.head_of(g2, "sond.S1") == R.head_of(g, "sond.S1")
    assert XS.refers_to_of(g2, xs[0]) == XS.refers_to_of(g, xs[0])


def test_refers_to_is_a_property_written_by_hand_and_kept_by_an_import():
    g, xs = _legacy_graph()
    R.migrate(g)
    x = xs[0]
    got = XS.set_refers_to(g, [x], start=350, end=450, set_by="hand", note="a mano")
    assert got["written"] == [x]
    assert "refers_to" not in g.find_node_by_id(x).data
    rd = R.readings_of(g, x)["refers_to_time"]
    # MICRO-PT21: the time referred to is of scope «act», never tied to the unit
    assert rd["value"]["from"] == 350 and rd["units"] == []
    assert XS.set_refers_to(g, [x], from_epoch="EP.GEO", set_by="import", only_unset=True)["kept"] == [x]
    assert XS.set_refers_to(g, [x])["cleared"] == [x]
    assert "refers_to_time" not in R.readings_of(g, x)


def test_the_datamodel_declares_the_new_qualia():
    from s3dgraphy.nodes.base_node import load_json_mapping
    q = load_json_mapping("em_qualia_types.json")
    ids = set()
    for c in q["qualia_categories"]:
        for sub in c["subcategories"].values():
            ids.update(x["id"] for x in sub.get("qualia", []))
    for qid in R.TYPE_QUALIA + (R.CATEGORY_QUALE, R.REFERS_QUALE) + R.DEPTH_QUALIA + (
            R.FIELD_QUALE, R.PARAM_QUALE, R.DESCRIPTOR_QUALE, R.POSITION_QUALE, R.ORIENTATION_QUALE):
        assert qid in ids, qid
