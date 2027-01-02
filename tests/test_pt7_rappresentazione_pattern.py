"""MICRO-PT7 (E.D., 7 Dec 2026): the REPRESENTATION of a pattern in space —
volume, areal, point; derived from the members' proxies or DECLARED with its
source.

- qualia 1.6.23: ``footprint`` admits the pattern (FunctionalUnitNodeGroup),
  with ``forms`` POLYGON · MULTIPOLYGON · POINT (the POINT for it only);
- visual rules 1.6.53: ``node_styles.FunctionalUnitNodeGroup.pattern.representation``;
- :mod:`s3dgraphy.pattern_representation` and the Functional Matrix's answer
  (``units[].representation``).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from s3dgraphy import functional_matrix as FM
from s3dgraphy import pattern_representation as PR
from s3dgraphy.gis.footprint import FootprintRefused, footprint_verdict, write_footprint
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

CFG = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"


def _templu():
    """SYNTHETIC, after the Templu Mare bench: the Temple (two rooms with
    units), the City over it (no unit of its own), the Province over the City."""
    g = Graph("T7", name="templu-pt7")
    g.add_node(EpochNode("EP2", "II A.D.", 100, 199))
    for uid in ("US1", "US2", "US3"):
        g.add_node(StratigraphicUnit(uid, uid))
        g.add_edge(f"{uid}_fe", uid, "EP2", "has_first_epoch")
    temple = FunctionalUnitNodeGroup("TEMPLE", "Tempio", scale="building")
    cella = FunctionalUnitNodeGroup("CELLA", "cella", scale="room")
    city = FunctionalUnitNodeGroup("CITY", "Città", scale="territory")
    prov = FunctionalUnitNodeGroup("PROV", "Provincia Romana", scale="region")
    for fu in (temple, cella, city, prov):
        g.add_node(fu)
    g.add_edge("e1", "US1", "CELLA", "is_in_functional_unit")
    g.add_edge("e2", "US2", "CELLA", "is_in_functional_unit")
    g.add_edge("e3", "US3", "TEMPLE", "is_in_functional_unit")
    g.add_edge("e4", "CELLA", "TEMPLE", "is_in_functional_unit")
    g.add_edge("e5", "TEMPLE", "CITY", "is_in_functional_unit")
    g.add_edge("e6", "CITY", "PROV", "is_in_functional_unit")
    g.add_node(DocumentNode("DOC1", "Carta della provincia", "the map"))
    return g


def _json(name):
    return json.loads((CFG / name).read_text(encoding="utf-8"))


def test_the_datamodel_lets_a_pattern_carry_a_footprint_and_a_point_only_there():
    q = _json("em_qualia_types.json")
    assert q["metadata"]["version"] in ("1.6.23", "1.6.24", "1.6.25", "1.6.26", "1.6.27", "1.6.28", "1.6.29", "1.6.30", "1.6.31", "1.6.32", "1.6.33", "1.6.34", "1.6.35", "1.6.36", "1.6.37", "1.6.38", "1.6.39", "1.6.40", "1.6.41", "1.6.42", "1.6.43", "1.6.44")  # 1.6.24 MICRO-PT12; 1.6.25 MICRO-PT18
    # walk the file for the quale (its nesting is the categories')
    def walk(o):
        if isinstance(o, dict):
            if o.get("id") == "footprint":
                return o
            for v in o.values():
                r = walk(v)
                if r:
                    return r
        if isinstance(o, list):
            for v in o:
                r = walk(v)
                if r:
                    return r
        return None
    fp = walk(q)
    entry = next(e for e in fp["applies_to"] if e["node_type"] == "FunctionalUnitNodeGroup")
    assert entry["forms"] == ["POLYGON", "MULTIPOLYGON", "POINT"]
    assert all("POINT" not in (e.get("forms") or []) for e in fp["applies_to"] if e is not entry)
    g = _templu()
    assert footprint_verdict(g.find_node_by_id("CITY"))["ok"]
    assert PR.allowed_forms(g.find_node_by_id("CITY")) == ["POLYGON", "MULTIPOLYGON", "POINT"]
    # a positive unit is still refused: its geometry is the proxy
    assert PR.allowed_forms(g.find_node_by_id("US1")) == []
    with pytest.raises(FootprintRefused):
        write_footprint(g, "US1", "<http://www.opengis.net/def/crs/EPSG/0/3844> POLYGON ((0 0, 1 0, 1 1, 0 0))")


def test_the_visual_rules_carry_the_three_forms():
    rules = _json("em_visual_rules.json")
    assert rules["version"] in ("1.6.53", "1.6.54", "1.6.55", "1.6.56", "1.6.57", "1.6.58", "1.6.59", "1.6.60", "1.6.61", "1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82")  # 1.6.54 MICRO-PT8; 1.6.55 MICRO-PT9 (render modes); 1.6.56 MICRO-PT10
    assert "1.6.53" in rules["_changelog"]
    rep = rules["node_styles"]["FunctionalUnitNodeGroup"]["pattern"]["representation"]
    assert rep["measure"] == "screen_share_of_diagonal"
    assert rep["volume_from"] > rep["areal_from"] > rep["point_from"] > 0
    assert rep["point"]["icon"] == "FunctionalUnitNodeGroup"
    assert (CFG / "src" / "2D" / "FunctionalUnitNodeGroup.svg").exists()
    assert rep["declared"]["border_style"] == "dashed"
    assert PR.representation_rules()["volume_from"] == rep["volume_from"]


def test_the_form_follows_the_share_with_its_hysteresis():
    r = PR.representation_rules()
    assert PR.form_for_share(0.6) == "members"
    assert PR.form_for_share(0.2) == "volume"
    assert PR.form_for_share(0.05) == "areal"
    assert PR.form_for_share(0.01) == "point"
    assert PR.form_for_share(None) == "point"
    # just under the threshold of the areal, the volume holds (hysteresis)
    just_under = r["areal_from"] * (1 - r["hysteresis"] / 2)
    assert PR.form_for_share(just_under) == "areal"
    assert PR.form_for_share(just_under, current="volume") == "volume"
    # coming back: the areal holds a little above its upper threshold
    just_over = r["areal_from"] * (1 + r["hysteresis"] / 2)
    assert PR.form_for_share(just_over, current="areal") == "areal"
    assert PR.form_for_share(just_over) == "volume"
    # a declared point: never a volume nor an areal, a point after its sub-patterns
    dp = r["point"]["declared_point_from"]
    assert dp < r["point_from"]
    assert PR.form_for_share(0.2, declared_point=True) == "members"
    assert PR.form_for_share(r["point_from"] * 0.9, declared_point=True) == "members"
    assert PR.form_for_share(dp * 0.9, declared_point=True) == "point"
    assert PR.form_for_share(dp * 1.05, current="point", declared_point=True) == "point"
    # the members fade from 1 to the minimum, then go
    assert PR.members_opacity(0.3) == 1.0
    assert PR.members_opacity(r["areal_from"]) == pytest.approx(r["members_min_opacity"])
    assert PR.members_opacity(r["areal_from"] / 2) == 0.0


def test_a_declared_point_with_its_source_and_its_reading_back():
    g = _templu()
    got = PR.write_declared(g, "CITY", "<http://www.opengis.net/def/crs/EPSG/0/3844> POINT (327372.5 448682.6)",
                            method="point", source="DOC1")
    assert got["form"] == "point"
    d = PR.declared(g, "CITY")
    assert d["form"] == "point" and d["crs"] == "EPSG:3844"
    assert d["point"] == [327372.5, 448682.6]
    assert d["method"] == "point"
    assert d["source"]["id"] == "DOC1"
    assert PR.representation(g, "CITY")["mode"] == "declared"
    # the Temple has units: derived, nothing written
    rep = PR.representation(g, "TEMPLE")
    assert rep["mode"] == "derived" and set(rep["units"]) == {"US1", "US2", "US3"}
    assert PR.declared(g, "TEMPLE") is None
    # a point without a source: no extractor is invented
    PR.write_declared(g, "TEMPLE", "<http://www.opengis.net/def/crs/EPSG/0/3844> POINT Z (1 2 3)", method="point")
    dt = PR.declared(g, "TEMPLE")
    assert dt["point"] == [1.0, 2.0, 3.0] and dt["source"] is None
    assert PR.representation(g, "TEMPLE")["mode"] == "declared"   # the declared wins
    # removed: back to derived
    assert PR.remove_declared(g, "TEMPLE") is True
    assert PR.representation(g, "TEMPLE")["mode"] == "derived"
    assert PR.remove_declared(g, "TEMPLE") is False


def test_a_declared_areal_from_a_layer_and_the_refusals():
    g = _templu()
    poly = "<http://www.opengis.net/def/crs/EPSG/0/3844> POLYGON ((300000 440000, 340000 440000, 340000 470000, 300000 470000, 300000 440000))"
    got = PR.write_declared(g, "PROV", poly, method="gis_layer", source="DOC1", feature="Dacia", feature_key="name")
    assert got["form"] == "areal"
    d = PR.declared(g, "PROV")
    assert d["form"] == "areal" and d["centroid"] == [320000.0, 455000.0]
    assert d["source"]["id"] == "DOC1" and d["method"] == "gis_layer"
    with pytest.raises(PR.RepresentationRefused):
        PR.write_declared(g, "US1", poly)
    with pytest.raises(PR.RepresentationRefused):
        PR.write_declared(g, "CITY", "<http://www.opengis.net/def/crs/EPSG/0/3844> LINESTRING Z (0 0 0, 1 1 1)")
    with pytest.raises(PR.RepresentationRefused):
        PR.write_declared(g, "CITY", poly, method="guess")
    with pytest.raises(KeyError):
        PR.write_declared(g, "CITY", poly, source="NOPE")
    # the re-declaration keeps one property (the footprint's ids)
    PR.write_declared(g, "PROV", poly.replace("340000 470000", "345000 470000"), method="sketch")
    props = [e for e in g.edges if e.edge_source == "PROV" and e.edge_type == "has_property"]
    assert len(props) == 1
    assert PR.declared(g, "PROV")["method"] == "sketch"


def test_the_functional_matrix_answer_carries_the_declared_representation():
    g = _templu()
    PR.write_declared(g, "CITY", "<http://www.opengis.net/def/crs/EPSG/0/3844> POINT (10 20)", method="point")
    a = FM.functional_matrix(g)
    by = {u["id"]: u for u in a["units"]}
    assert by["CITY"]["representation"]["form"] == "point"
    assert by["CITY"]["representation"]["point"] == [10.0, 20.0]
    assert by["TEMPLE"]["representation"] is None
    assert json.dumps(a)   # the bridge sends it as JSON


def test_the_footprint_list_still_skips_a_point_and_rdf_projects_it(tmp_path):
    """``gis.footprint.footprints`` (what a map of PLACES draws) reads polygons:
    a pattern's point is not a place's extent, it is skipped; the polygon of a
    pattern is listed with its owner. In RDF the point leaves as the
    footprint's value (P90) like any WKT literal of the quale."""
    from s3dgraphy.gis.footprint import footprints
    g = _templu()
    PR.write_declared(g, "CITY", "<http://www.opengis.net/def/crs/EPSG/0/3844> POINT (10 20)", method="point")
    PR.write_declared(g, "PROV", "<http://www.opengis.net/def/crs/EPSG/0/3844> POLYGON ((0 0, 9 0, 9 9, 0 0))",
                      method="sketch")
    owners = {f["node_id"] for f in footprints(g)}
    assert owners == {"PROV"}
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    path = tmp_path / "pt7.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    ttl = path.read_text(encoding="utf-8")
    assert "POINT (10 20)" in ttl
    assert "POLYGON ((0 0, 9 0, 9 9, 0 0))" in ttl
