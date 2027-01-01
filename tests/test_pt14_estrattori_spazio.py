"""MICRO-PT14 (E.D., 8 Dec 2026): the extractors in the Space — lit, filtered,
modelled on.

What is defended:

* ``ExtractorNode.data.refers_to`` (node datamodel 1.6.66): the time the
  content REFERS TO, from A to B in years or epochs with its uncertainty —
  distinct from the act and from the date of the document (a view of 1700
  referring to the Frangipane fortress, 10th century – 1700);
* :func:`extractors_space.set_refers_to` by hand and in bulk (the import of a
  coring table: the category's epoch, a hand-written value kept);
* :func:`extractors_space.placed_extractors` — the extractors with a place in
  the world (a region with a CRS) or on a model, their stroke (top, bottom),
  document, campaign, kind, «linked» (the reading's own heights are not a
  link), and :func:`matches` for the Space's filters;
* ``proxy_from_points(cited_extractors=…)``: the extractors a drawing tool
  snapped to are COMBINED by the proxy's combiner, never written again, and
  nothing is attributed (their properties, units and groups untouched);
* the visual rule ``render_modes.extractors_in_space`` (em_visual_rules 1.6.59).
"""
from __future__ import annotations

import itertools
import json
from pathlib import Path

import pytest

from s3dgraphy import extractors_space as X
from s3dgraphy import paleosurface as P
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.geometry.proxy_points import proxy_from_points
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.annotation_region_node import AnnotationRegionNode
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.extractor_node import ExtractorNode
from s3dgraphy.nodes.stratigraphic_node import DocumentaryStratigraphicUnit, StratigraphicUnit

CFG = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"
CRS = "EPSG:3004"


def _import(g, rows, mapping, *, crs, table=None):
    """The boreholes of a table written through the GRAMMAR alone (MICRO-PT17:
    ``import_boreholes`` left s3Dgraphy with the Metro C tables for the plugin
    of the profile «quote»; these tests are about the extractors in the
    Space, so they write the same nodes by hand): a document per row, per
    category an extractor with its point region in the world, a USD with its
    heights, its epoch, the time the reading refers to in bulk (set_by
    import, what a person wrote kept), the campaigns."""
    by_campaign = {}

    def edge(a, b, t):
        if g.find_edge_by_id(f"{a}__{t}__{b}") is None:
            g.add_edge(f"{a}__{t}__{b}", a, b, t)
    for i, r in enumerate(rows):
        name = str(r[mapping["name"]])
        did = f"sond.{name}"
        if g.find_node_by_id(did) is None:
            g.add_node(DocumentNode(did, name, data={P.COLLAR_KEY: r.get(mapping.get("collar")),
                                                     P.BOREHOLE_KEY: {"table": table, "row": i, "fields": {}}}))
        if mapping.get("campaign") and r.get(mapping["campaign"]):
            b = by_campaign.setdefault(r[mapping["campaign"]].lower(), {"name": r[mapping["campaign"]],
                                                                        "forms": [r[mapping["campaign"]]], "members": []})
            b["members"].append((did, name, i))
        for c in mapping["categories"]:
            hi, lo = r.get(c.get("max")), r.get(c.get("min")) if c.get("min") else None
            if hi is None and lo is None:
                continue
            xid, uid, rid = f"{did}.{c['key']}.x", f"{did}.{c['key']}", f"{did}.{c['key']}.r"
            sp = {"type_max": (r.get(c.get("type_max")) or None), "type_min": None, "category": c["key"],
                  "from_collar": False}
            if g.find_node_by_id(xid) is None:
                g.add_node(ExtractorNode(xid, f"{name} · {c['key']}", data={P.SPOT_KEY: sp}))
            h = hi if hi is not None else lo
            if g.find_node_by_id(rid) is None:
                g.add_node(AnnotationRegionNode(rid, f"{name} · {c['key']}", geometry_kind="point",
                                                coords=[[r["_x"], r["_y"], h]], crs=crs, resource_id=did))
            edge(rid, did, "is_on_resource")
            edge(xid, rid, "extracted_from")
            if g.find_node_by_id(uid) is None:
                g.add_node(DocumentaryStratigraphicUnit(uid, f"{name} {c['key']}"))
            for q, v in (("elevation_max_absolute", hi), ("elevation_min_absolute", lo)):
                if v is None:
                    continue
                pid = f"{uid}.{q}"
                if g.find_node_by_id(pid) is None:
                    g.add_node(PropertyNode(pid, q, value=v, property_type=q, data={"property_type": q, "value": v}))
                edge(uid, pid, "has_property")
                edge(pid, xid, "has_data_provenance")
            if c.get("epoch"):
                edge(uid, c["epoch"], "has_first_epoch")
                X.set_refers_to(g, [xid], from_epoch=c["epoch"], to_epoch=c["epoch"], set_by="import", only_unset=True)
                rt = (g.find_node_by_id(xid).data or {}).get("refers_to")
                if isinstance(rt, dict) and rt.get("set_by") == "import":
                    rt["from_epoch"] = rt["to_epoch"] = c["epoch"]
    if by_campaign:
        P.write_campaigns(g, by_campaign, table=table, field=mapping.get("campaign"))


def _graph():
    g = Graph("PT14", name="banco PT14")
    g.add_node(EpochNode("EP.IMP", "Età imperiale", -27, 476))
    g.add_node(EpochNode("EP.MED", "Medioevo", 476, 1500))
    g.add_node(EpochNode("EP.MOD", "Moderno", 1500, 2026))
    rows = [
        {"NOME": "S1", "_x": 1000.0, "_y": 2000.0, "BOCC": 30.0, "ST_MAX": 26.0, "ST_MIN": 22.0, "N_ST": "PQ5",
         "GEO": 18.0, "N_GEO": "PQ1", "CAMPAGNA": "Geognostica 2008"},
        {"NOME": "S2", "_x": 1040.0, "_y": 2000.0, "BOCC": 30.5, "ST_MAX": 25.5, "ST_MIN": None, "N_ST": "PQ8",
         "GEO": 17.5, "N_GEO": "PQ1", "CAMPAGNA": "Geognostica 2008"},
        {"NOME": "S3", "_x": 1080.0, "_y": 2000.0, "BOCC": 31.0, "ST_MAX": None, "ST_MIN": None, "N_ST": "",
         "GEO": 18.2, "N_GEO": "PQ1", "CAMPAGNA": "TR3 2010"},
    ]
    mapping = {"name": "NOME", "collar": "BOCC", "campaign": "CAMPAGNA",
               "categories": [{"key": "ST_I", "max": "ST_MAX", "min": "ST_MIN", "type_max": "N_ST", "epoch": "EP.IMP"},
                              {"key": "GEO", "max": "GEO", "type_max": "N_GEO"}]}
    _import(g, rows, mapping, crs=CRS, table="sondaggi.shp")
    # a historical view of 1700, one reading placed in the world: a piece of
    # the Frangipane fortress (10th century) still standing in 1700
    g.add_node(DocumentNode("VED1700", "Veduta 1700", data={"absolute_time_start": 1700}))
    g.add_node(ExtractorNode("VED1700.01", "VED1700.01", description="torre della fortezza Frangipane"))
    g.add_node(AnnotationRegionNode("VED1700.01.r", "VED1700.01", geometry_kind="point",
                                    coords=[[1060.0, 2010.0, 32.0]], crs=CRS, resource_id="VED1700"))
    g.add_edge("e1", "VED1700.01.r", "VED1700", "is_on_resource")
    g.add_edge("e2", "VED1700.01", "VED1700.01.r", "extracted_from")
    return g


def _items(g):
    return {it["extractor"]: it for it in X.placed_extractors(g)["items"]}


def test_the_datamodel_declares_refers_to():
    dm = json.loads((CFG / "s3Dgraphy_node_datamodel.json").read_text())
    assert dm["s3Dgraphy_data_model_version"] == "1.6.117"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.);  1.6.68 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà, la posizione ricavata);1.6.67 MICRO-PT16
    ext = dm["paradata_nodes"]["ParadataNode"]["subtypes"]["ExtractorNode"]
    p = ext["properties"]["refers_to"]
    assert p["em_json"] == "data.refers_to" and p["kind"] == "node_element"
    assert {"from", "to", "from_epoch", "to_epoch", "uncertainty", "set_by"} <= set(p["shape"])
    assert "refers_to" in ext["spatiotemporal"]
    # distinct from the act, which stays
    assert "act_start" in ext["properties"]


def test_the_visual_rule_is_declared_and_off_by_default():
    vr = json.loads((CFG / "em_visual_rules.json").read_text())
    assert vr["version"] in ("1.6.59", "1.6.60", "1.6.61", "1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82")  # 1.6.60 MICRO-PT16
    r = vr["render_modes"]["extractors_in_space"]
    assert r["default"] == "off" and r["label"] == "hover" and r["snap_px"] > 0 and r["size_px"] > 0
    ramps = json.loads((CFG / "em_color_ramps.json").read_text())["ramps"]
    fam, name = r["kind_palette"].split(".")
    assert ramps[fam][name]["colors"]


def test_import_writes_the_categorys_epoch_in_bulk():
    g = _graph()
    it = _items(g)
    r = it["sond.S1.ST_I.x"]["refers_to"]
    assert r["set_by"] == "import" and r["from_epoch"] == r["to_epoch"] == "EP.IMP"
    assert r["years"] == [-27.0, 476.0]
    # a category without an epoch: nothing invented
    assert it["sond.S1.GEO.x"]["refers_to"] is None


def test_a_hand_written_refers_to_survives_a_new_import():
    g = _graph()
    X.set_refers_to(g, ["sond.S1.ST_I.x"], start=100, end=300, set_by="hand", note="fase severiana")
    rows = [{"NOME": "S1", "_x": 1000.0, "_y": 2000.0, "BOCC": 30.0, "ST_MAX": 26.0, "ST_MIN": 22.0, "N_ST": "PQ5",
             "GEO": 18.0, "N_GEO": "PQ1"}]
    _import(g, rows, {"name": "NOME", "collar": "BOCC", "categories": [
        {"key": "ST_I", "max": "ST_MAX", "min": "ST_MIN", "type_max": "N_ST", "epoch": "EP.MED"}]}, crs=CRS)
    r = X.refers_to_of(g, "sond.S1.ST_I.x")
    assert r["set_by"] == "hand" and r["years"] == [100.0, 300.0] and r["note"] == "fase severiana"


def test_refers_to_from_a_to_b_distinct_from_the_documents_date():
    g = _graph()
    X.set_refers_to(g, ["VED1700.01"], start=950, end=1700, uncertainty={"from": 50, "to": 0},
                    note="la veduta mostra la torre ancora in piedi")
    it = _items(g)["VED1700.01"]
    assert it["frame"] == "world" and it["document"] == "VED1700"
    assert it["document_date"][0] == 1700.0
    assert it["refers_to"]["years"] == [950.0, 1700.0]
    assert it["refers_to"]["uncertainty"] == {"from": 50.0, "to": 0.0}
    # the act is another thing, and stays empty: nothing invented
    assert it["act"] == [None, None]
    # lit in the medieval epoch (the refers_to meets it), and in the imperial? no
    assert X.matches(it, {"refers": [476, 1500]})
    assert not X.matches(it, {"refers": [-27, 476]})
    # by the date of the document: 1700, not the 10th century
    assert X.matches(it, {"document_date": [1600, 1800]})
    assert not X.matches(it, {"document_date": [900, 1000]})


def test_epochs_and_one_epoch_alone():
    g = _graph()
    X.set_refers_to(g, ["VED1700.01"], from_epoch="EP.MED", to_epoch="EP.MOD")
    assert X.refers_to_of(g, "VED1700.01")["years"] == [476.0, 2026.0]
    X.set_refers_to(g, ["VED1700.01"], from_epoch="EP.MED")
    assert X.refers_to_of(g, "VED1700.01")["years"] == [476.0, 1500.0]
    # a year wins over the epoch on its side
    X.set_refers_to(g, ["VED1700.01"], start=1100, from_epoch="EP.MED")
    assert X.refers_to_of(g, "VED1700.01")["years"] == [1100.0, 1500.0]
    # one year alone: open on the other side
    X.set_refers_to(g, ["VED1700.01"], start=1100)
    assert X.refers_to_of(g, "VED1700.01")["years"] == [1100.0, None]
    assert X.overlaps([1100.0, None], 1800, 1900)
    # nothing given: cleared
    out = X.set_refers_to(g, ["VED1700.01"])
    assert out["cleared"] == ["VED1700.01"] and X.refers_to_of(g, "VED1700.01") is None


def test_set_refers_to_refuses_what_is_not_an_extractor_and_an_unknown_epoch():
    g = _graph()
    out = X.set_refers_to(g, ["VED1700"], start=1)
    assert out["refused"] and not out["written"]
    with pytest.raises(KeyError):
        X.set_refers_to(g, ["VED1700.01"], from_epoch="EP.NONE")
    with pytest.raises(ValueError):
        X.set_refers_to(g, ["VED1700.01"], start=1, set_by="ai")


def test_uncertainty_widens_the_interval():
    assert not X.overlaps([950, 1000], 1001, 1100)
    assert X.overlaps([950, 1000], 1001, 1100, uncertainty={"from": None, "to": 5})


def test_placed_extractors_stroke_document_campaign_kind():
    g = _graph()
    out = X.placed_extractors(g)
    it = {x["extractor"]: x for x in out["items"]}
    s1 = it["sond.S1.ST_I.x"]
    assert s1["frame"] == "world" and s1["crs"] == CRS
    assert s1["vertices"] == [[1000.0, 2000.0, 26.0]]
    assert (s1["top"], s1["bottom"]) == (26.0, 22.0)       # a stroke: it has both
    assert it["sond.S2.ST_I.x"]["bottom"] is None          # a point: the top only
    assert s1["kind"] == "spot_height" and s1["code"] == "PQ5" and s1["category"] == "ST_I"
    assert s1["campaign"]["name"] == "Geognostica 2008" and s1["campaign"]["kind"] == "coring"
    assert it["sond.S3.GEO.x"]["campaign"]["name"] == "TR3 2010"
    assert it["VED1700.01"]["campaign"] is None and it["VED1700.01"]["kind"] is None
    # S3 had no ST_I reading: no extractor for it
    assert "sond.S3.ST_I.x" not in it
    names = {c["name"]: c for c in out["campaigns"]}
    assert names["Geognostica 2008"]["count"] == 4 and len(names["Geognostica 2008"]["documents"]) == 2
    assert {k["kind"] for k in out["kinds"]} == {"spot_height", None}


def test_a_reading_on_a_model_is_placed_in_the_models_frame():
    g = _graph()
    from s3dgraphy.nodes.representation_node import RepresentationModelNode
    g.add_node(DocumentNode("D.01", "D.01"))
    g.add_node(RepresentationModelNode("RM1", "rilievo 2015"))
    g.add_edge("h1", "D.01", "RM1", "has_representation_model")
    g.add_node(ExtractorNode("D.01.07", "D.01.07", data={"em_kind": "stat:punto_canonico"}))
    g.add_node(AnnotationRegionNode("D.01.07.r", "D.01.07", geometry_kind="point", coords=[[1.0, 2.0, 3.0]]))
    g.add_edge("h2", "D.01.07.r", "RM1", "is_on_resource")
    g.add_edge("h3", "D.01.07", "D.01.07.r", "extracted_from")
    it = _items(g)["D.01.07"]
    assert it["frame"] == "model" and it["crs"] is None and it["on"] == "RM1"
    assert it["document"] == "D.01" and it["kind"] == "stat:punto_canonico" and it["family"] == "package"


def test_linked_is_the_attribution_not_the_readings_own_heights():
    g = _graph()
    it = _items(g)
    # the heights the import gave to the reading's own USD are its content
    assert it["sond.S1.ST_I.x"]["linked"] is False and it["sond.S1.ST_I.x"]["own"]
    assert X.matches(it["sond.S1.ST_I.x"], {"linked": False})
    # a person ties it to a wall's property: now linked
    from s3dgraphy.nodes.property_node import PropertyNode
    g.add_node(StratigraphicUnit("USM1", "USM 1"))
    g.add_node(PropertyNode("USM1.h", "elevation_max_absolute", value=26.0, property_type="elevation_max_absolute"))
    g.add_edge("l1", "USM1", "USM1.h", "has_property")
    g.add_edge("l2", "USM1.h", "sond.S1.ST_I.x", "has_data_provenance")
    s1 = _items(g)["sond.S1.ST_I.x"]
    assert s1["linked"] is True and s1["units"] == ["USM1"]
    assert X.matches(s1, {"linked": True}) and not X.matches(s1, {"linked": False})


def test_matches_by_document_campaign_kind_code():
    g = _graph()
    it = _items(g)
    s1 = it["sond.S1.ST_I.x"]
    camp = s1["campaign"]["id"]
    assert X.matches(s1, {"campaigns": [camp]}) and not X.matches(it["sond.S3.GEO.x"], {"campaigns": [camp]})
    assert X.matches(s1, {"documents": ["sond.S1"]}) and not X.matches(s1, {"documents": ["sond.S2"]})
    assert X.matches(s1, {"codes": ["PQ5", "PQ6", "PQ7", "PQ8"]}) and not X.matches(it["sond.S1.GEO.x"], {"codes": ["PQ5"]})
    assert X.matches(s1, {"categories": ["ST_I"]})
    assert X.matches(s1, {"kinds": ["spot_height"]}) and not X.matches(it["VED1700.01"], {"kinds": ["spot_height"]})
    # an extractor without refers_to does not pass an epoch filter
    assert not X.matches(it["sond.S1.GEO.x"], {"refers": [-27, 476]})
    assert X.matches(s1, {"refers": [-27, 476]})
    assert X.matches(s1, {}) and X.matches(s1, None)


def _ids():
    n = itertools.count(1)
    return lambda: f"id{next(n)}"


def test_a_proxy_drawn_on_snapped_extractors_cites_them_and_attributes_nothing():
    g = _graph()
    g.add_node(StratigraphicUnit("USM9", "USM 9"))
    before_edges = {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges}
    cited = ["sond.S1.ST_I.x", "sond.S2.ST_I.x"]
    r = proxy_from_points(g, "USM9", [], new_id=_ids(), purpose="wall_from_plan", cited_extractors=cited)
    assert r.combiner_id and r.cited_extractors == cited
    assert r.extractor_ids == []                         # nothing written again
    combs = sorted(e.edge_target for e in g.edges if e.edge_source == r.combiner_id and e.edge_type == "combines")
    assert combs == sorted(cited)
    assert g.find_node_by_id(r.combiner_id).data["cited_extractors"] == cited
    # the property of the wall's geometry reaches the combiner
    assert any(e.edge_source == r.property_id and e.edge_target == r.combiner_id and e.edge_type == "has_data_provenance"
               for e in g.edges)
    # NO ATTRIBUTION: no edge leaves or reaches the cited extractors but the combiner's
    new = {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges} - before_edges
    touching = {x for x in new if x[0] in cited or x[2] in cited}
    assert touching == {(r.combiner_id, "combines", c) for c in cited}
    # they stay where they were: not in the wall's paradata group
    assert not any(e.edge_source in cited and e.edge_type == "is_in_paradata_nodegroup" for e in g.edges)
    # placed_extractors now sees them linked to the wall's geometry
    it = _items(g)
    assert it["sond.S1.ST_I.x"]["linked"] and "USM9" in it["sond.S1.ST_I.x"]["units"]


def test_cited_beside_clicked_points_and_a_wrong_id():
    g = _graph()
    g.add_node(StratigraphicUnit("USM9", "USM 9"))
    pts = [{"document_id": "VED1700", "x": 1.0, "y": 2.0, "z": 3.0, "point_type": "plan"}]
    r = proxy_from_points(g, "USM9", pts, new_id=_ids(), cited_extractors=["sond.S1.ST_I.x"])
    combs = {e.edge_target for e in g.edges if e.edge_source == r.combiner_id and e.edge_type == "combines"}
    assert combs == {r.extractor_ids[0], "sond.S1.ST_I.x"}
    n = len(g.nodes)
    with pytest.raises(ValueError):
        proxy_from_points(g, "USM9", [], new_id=_ids(), cited_extractors=["VED1700"])
    assert len(g.nodes) == n
