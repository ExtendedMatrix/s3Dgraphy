"""MICRO-PT8 (E.D., 7 Dec 2026): geometries ↔ patterns at every scale, the
automatic point, and the follow-ups of PT6 / PT7 E.D. approved.

- connections 1.6.64: ``is_comparable_to`` (FunctionalUnitNodeGroup ↔
  FunctionalUnitNodeGroup, P130 + em:isComparableTo, ``role`` an open
  vocabulary, ``source``); ``declared_source_assertion`` (em.ttl 1.6.35,
  em:Assertion) — the source of a declared relation goes to RDF and back;
- the derived ORDER between patterns is transitive (with a depth), a mixed
  pair is a cycle with its paths;
- visual rules 1.6.54: the comparison's line, the derived point, the cluster,
  the scale from the size;
- :mod:`s3dgraphy.pattern_representation`: the automatic point, the warnings,
  «make the derived declared», a pattern from a geometry (one, in bulk),
  reprojection.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from s3dgraphy import functional_matrix as FM
from s3dgraphy import functional_relations as FR
from s3dgraphy import pattern_representation as PR
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.base_node import load_json_mapping
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

CFG = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"
CRS = "EPSG:3844"


def _member(g, uid, fid):
    g.add_edge(f"{uid}_in_{fid}", uid, fid, "is_in_functional_unit")


def _chain_graph():
    """SYNTHETIC. Villa (US1) and castle (US3) with NO direct relation: US3
    overlies X2, X2 overlies US1 — X2 is in no pattern. Directly (PT6) no
    order; transitively the castle is after the villa."""
    g = Graph("PT8", name="catena")
    g.add_node(EpochNode("EP", "Romana", 0, 400))
    for uid in ("US1", "X2", "US3"):
        g.add_node(StratigraphicUnit(uid, uid))
    g.add_edge("e1", "US3", "X2", "overlies")
    g.add_edge("e2", "X2", "US1", "overlies")
    for fid, name in (("VILLA", "villa"), ("CASTLE", "castello")):
        g.add_node(FunctionalUnitNodeGroup(fid, name, scale="building"))
    _member(g, "US1", "VILLA")
    _member(g, "US3", "CASTLE")
    return g


# ── the datamodel ────────────────────────────────────────────────────────────

def test_is_comparable_to_in_the_connections():
    conn = load_json_mapping("s3Dgraphy_connections_datamodel.json")
    assert conn["s3Dgraphy_connections_model_version"] == "1.6.105"  #   1.6.74 MICRO-PT56 (includes_study from a StudyNode: the sub-study);  1.6.71 MICRO-DM1 (sampled_from);1.6.70 MICRO-PT46 (is_referred_to_by, HP25 to a document); 1.6.69 MICRO-PT45 (had_target, identified_with);1.6.68 MICRO-PT43 (HP1 admits the work); 1.6.67 MICRO-PT42 (archi HDT-O: values, initiated, terminated, regards_as_origin, studied_specifically); 1.6.66 MICRO-PT40 (la frase del work)
    e = conn["edge_types"]["is_comparable_to"]
    assert e["allowed_connections"] == {"source": ["FunctionalUnitNodeGroup"], "target": ["FunctionalUnitNodeGroup"]}
    assert e["reverse"] is None  # symmetric
    assert e["mapping"]["cidoc"] == "P130_shows_features_of"
    assert e["mapping"]["extension_mapping"] == "em:isComparableTo"
    role = e["attributes"]["role"]
    assert role["vocabulary"] == "open" and role["suggested_values"][:3] == ["type", "variety", "variant"]  # + support, exposure, boundary (MICRO-PT10)
    assert "source" in e["attributes"]
    blk = conn["declared_source_assertion"]
    assert set(blk["edges"]) == {"is_after", "has_same_time", "changed_from", "is_comparable_to"}
    assert blk["class"] == "em:Assertion" and blk["source"] == "crm:P70i_is_documented_in"
    from s3dgraphy.edges import get_connections_datamodel
    dm = get_connections_datamodel()
    assert dm.is_symmetric("is_comparable_to")


def test_em_ttl_and_visual_rules():
    ttl = (CFG / "em.ttl").read_text(encoding="utf-8")
    assert 'owl:versionInfo "1.6.67"' in ttl
    for term in ("em:isComparableTo\n    a owl:ObjectProperty , owl:SymmetricProperty",
                 "em:Assertion\n    a owl:Class", "em:comparisonRole\n    a owl:DatatypeProperty"):
        assert term in ttl
    rules = json.loads((CFG / "em_visual_rules.json").read_text(encoding="utf-8"))
    assert rules["version"] in ("1.6.54", "1.6.55", "1.6.56", "1.6.57", "1.6.58", "1.6.59", "1.6.60", "1.6.61", "1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "1.6.54" in rules["_changelog"]  # 1.6.55 MICRO-PT9; 1.6.56 MICRO-PT10
    st = rules["edge_style"]["is_comparable_to"]["style"]
    assert st["line_style"] == "dashed" and st["arrow"] is False
    rep = rules["node_styles"]["FunctionalUnitNodeGroup"]["pattern"]["representation"]
    assert rep["derived"]["border_style"] == "dotted" and rep["derived"]["opacity"] < 1
    assert rep["cluster"]["overlap_px"] == 28
    assert rep["scale_from_size"]["above"] == "region"


# ── the comparison ───────────────────────────────────────────────────────────

def test_a_comparison_is_declared_symmetric_and_keeps_the_order():
    g = _chain_graph()
    g.add_node(DocumentNode("D.01", "Carta dei pianori"))
    e = g.add_edge("cmp1", "CASTLE", "VILLA", "is_comparable_to")
    e.attributes.update({"role": "supporto", "source": "D.01"})
    out = FR.pattern_relations(g)
    cmp_ = [r for r in out["relations"] if r["kind"] == "comparison"]
    assert len(cmp_) == 1
    r = cmp_[0]
    assert r["status"] == "declared" and (r["a"], r["b"]) == ("CASTLE", "VILLA")
    assert r["declared"]["role"] == "supporto" and r["declared"]["source"]["id"] == "D.01"
    assert r["declared"]["drawn_from"] == "CASTLE"
    # the comparison does not hide the derived order of the same pair
    order = [r for r in out["relations"] if r["kind"] == "order"]
    assert order and order[0]["a"] == "VILLA" and order[0]["b"] == "CASTLE"
    # the open vocabulary grows with the graph
    assert FR.comparison_roles(g) == ["type", "variety", "variant", "support", "exposure", "boundary", "supporto"]  # MICRO-PT10: the three of the landscape


# ── the transitive order ─────────────────────────────────────────────────────

def test_the_order_is_transitive_with_a_depth():
    g = _chain_graph()
    direct = FR.pattern_relations(g, depth=1)
    assert not [r for r in direct["relations"] if r["kind"] == "order"]
    out = FR.pattern_relations(g)
    assert out["depth"] == FR.TRANSITIVE_DEPTH
    (r,) = [r for r in out["relations"] if r["kind"] == "order"]
    assert (r["a"], r["b"], r["status"]) == ("VILLA", "CASTLE", "derived")
    der = r["derived"]
    assert der["transitive"] == 1 and der["direct"] == 0 and der["steps"] == 2
    assert der["paths"] == [["US3", "X2", "US1"]]
    assert der["evidence"] == ["e1", "e2"]
    assert not out["cycles"]


def test_a_mixed_pair_is_a_cycle_with_its_paths():
    g = _chain_graph()
    g.add_node(StratigraphicUnit("US4", "US4"))
    _member(g, "US4", "VILLA")
    g.add_edge("e3", "US4", "US3", "overlies")  # a villa unit ON the castle
    out = FR.pattern_relations(g, lang="it")
    (r,) = [r for r in out["relations"] if r["kind"] == "order"]
    assert r["derived"]["mixed"]
    (c,) = [c for c in out["cycles"] if c["kind"] == "patterns"]
    assert {c["a"], c["b"]} == {"VILLA", "CASTLE"}
    assert ["US3", "X2", "US1"] in c["paths"] and ["US4", "US3"] in c["paths"]
    assert c["text"].startswith("Ciclo tra")


def test_a_cycle_among_the_units_is_said():
    g = _chain_graph()
    g.add_edge("e9", "US1", "US3", "overlies")  # US1 over US3 over X2 over US1
    out = FR.pattern_relations(g)
    units = [c for c in out["cycles"] if c["kind"] == "units"]
    assert units and set(units[0]["paths"][0]) == {"US1", "X2", "US3"}


# ── the source in RDF ────────────────────────────────────────────────────────

def test_the_source_and_the_role_go_to_rdf_and_back(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from rdflib import Namespace, RDF
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = _chain_graph()
    g.add_node(DocumentNode("D.01", "Itinerarium"))
    g.add_node(FunctionalUnitNodeGroup("PLATEAU", "pianoro", scale="territory"))
    cf = g.add_edge("cf", "CASTLE", "VILLA", "changed_from")
    cf.attributes.update({"change_type": "transformation", "source": "D.01"})
    cmp_ = g.add_edge("cmp", "VILLA", "PLATEAU", "is_comparable_to")
    cmp_.attributes.update({"role": "supporto", "source": "D.01"})
    g.add_edge("gen", "VILLA", "CASTLE", "generic_connection")
    path = tmp_path / "pt8.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    store = rdflib.Graph()
    store.parse(str(path), format="turtle")
    EM = Namespace("https://w3id.org/em/ontology#")
    CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    asserts = list(store.subjects(RDF.type, EM.Assertion))
    assert len(asserts) == 2
    for a in asserts:
        assert any(str(o).endswith("/node/D.01") for o in store.objects(a, CRM.P70i_is_documented_in))
    villa = next(s for s in store.subjects() if str(s).endswith("/node/VILLA"))
    plateau = next(s for s in store.subjects() if str(s).endswith("/node/PLATEAU"))
    assert (villa, EM.isComparableTo, plateau) in store
    assert (villa, CRM.P130_shows_features_of, plateau) in store
    back = RDFImporter().parse(str(path))[0]
    by = {(e.edge_source, e.edge_target, e.edge_type): e for e in back.edges}
    cmp2 = by[("VILLA", "PLATEAU", "is_comparable_to")]
    assert cmp2.attributes.get("role") == "supporto" and cmp2.attributes.get("source") == "D.01"
    cf2 = by[("CASTLE", "VILLA", "changed_from")]
    assert cf2.attributes.get("source") == "D.01" and cf2.attributes.get("change_type") == "transformation"
    assert ("VILLA", "CASTLE", "generic_connection") in by
    assert ("VILLA", "PLATEAU", "generic_connection") not in by
    # the assertion is not a node
    assert not [n for n in back.nodes if "assertion" in n.node_id]


# ── the automatic point ──────────────────────────────────────────────────────

def _from_above():
    g = Graph("FA", name="dall'alto")
    g.add_node(DocumentNode("D.02", "Tabula"))
    for fid, name, sc in (("TEMPLE", "Tempio", "building"), ("TEMPLE2", "Tempio 2", "building"),
                          ("CITY", "Città", "territory"), ("CITY2", "Altra città", "territory"),
                          ("PROV", "Provincia", "region"), ("EMPTY", "Vuoto", "building")):
        g.add_node(FunctionalUnitNodeGroup(fid, name, scale=sc))
    _member(g, "TEMPLE", "CITY")
    _member(g, "TEMPLE2", "CITY2")
    _member(g, "CITY", "PROV")
    _member(g, "CITY2", "PROV")
    PR.write_declared(g, "TEMPLE", f"<http://www.opengis.net/def/crs/EPSG/0/3844> POINT (1000 2000)",
                      method="point", source="D.02")
    PR.write_declared(g, "TEMPLE2", f"<http://www.opengis.net/def/crs/EPSG/0/3844> POINT (3000 4000)",
                      method="globe")
    return g


def test_the_automatic_point_climbs_up():
    g = _from_above()
    pts = PR.derived_points(g)
    assert "TEMPLE" not in pts  # declared: the declared wins
    assert pts["CITY"]["point"] == [1000.0, 2000.0] and pts["CITY"]["from"] == ["TEMPLE"]
    assert pts["PROV"]["point"] == [2000.0, 3000.0]
    assert set(pts["PROV"]["from"]) == {"CITY", "CITY2"}
    assert "EMPTY" not in pts
    issues = {(i["kind"], i["node"]) for i in PR.representation_issues(g, lang="it")}
    assert ("no_place", "EMPTY") in issues
    assert ("no_source", "TEMPLE2") in issues
    assert ("no_source", "TEMPLE") not in issues


def test_the_derived_point_made_declared():
    g = _from_above()
    got = PR.declare_derived(g, "CITY", "", source="D.02")
    assert got["form"] == "point"
    d = PR.declared(g, "CITY")
    assert d["method"] == "derived" and d["point"][:2] == [1000.0, 2000.0] and d["source"]["id"] == "D.02"
    assert "CITY" not in PR.derived_points(g)
    with pytest.raises(PR.RepresentationRefused):
        PR.declare_derived(g, "EMPTY", "")


def test_the_matrix_answers_the_automatic_point():
    g = _from_above()
    a = FM.functional_matrix(g, lang="it")
    by = {u["id"]: u for u in a["units"]}
    assert by["CITY"]["representation_derived"]["point"] == [1000.0, 2000.0]
    assert by["TEMPLE"]["representation_derived"] is None and by["TEMPLE"]["representation"]["form"] == "point"
    assert any(i["kind"] == "no_place" for i in a["representation_issues"])
    assert a["comparison_roles"][:3] == ["type", "variety", "variant"]
    assert a["relations"]["depth"] == FR.TRANSITIVE_DEPTH and "cycles" in a["relations"]


# ── from the geometry to the pattern ─────────────────────────────────────────

def test_the_scale_from_the_size():
    assert PR.scale_from_size(None) is None and PR.scale_from_size(0) is None
    assert PR.scale_from_size(3) == "component"
    assert PR.scale_from_size(25) == "room"
    assert PR.scale_from_size(120) == "building"
    assert PR.scale_from_size(600) == "complex"
    assert PR.scale_from_size(4000) == "settlement"  # MICRO-PT10: settlement up to 5000 m
    assert PR.scale_from_size(12000) == "territory"
    assert PR.scale_from_size(60000) == "region"
    sq = "<http://www.opengis.net/def/crs/EPSG/0/3844> POLYGON ((0 0, 300 0, 300 400, 0 400, 0 0))"
    assert round(PR.extent_m(sq)) == 500


def test_a_pattern_from_a_geometry():
    g = _from_above()
    sq = "<http://www.opengis.net/def/crs/EPSG/0/3844> POLYGON ((0 0, 80 0, 80 60, 0 60, 0 0))"
    got = PR.pattern_from_geometry(g, sq, name="Villa del pianoro", parent="CITY", method="sketch")
    assert got["scale"] == "building" and got["scale_proposed"] == "building" and got["extent_m"] == 100.0
    fu = g.find_node_by_id(got["fu_id"])
    assert fu.node_type == "FunctionalUnitNodeGroup" and fu.name == "Villa del pianoro"
    assert PR.declared(g, got["fu_id"])["form"] == "areal"
    assert any(e.edge_type == "is_in_functional_unit" and e.edge_source == got["fu_id"] and e.edge_target == "CITY"
               for e in g.edges)
    # the scale chosen wins over the proposal
    got2 = PR.pattern_from_geometry(g, sq, name="x", scale="complex")
    assert got2["scale"] == "complex" and got2["scale_proposed"] == "building"


def test_a_pattern_for_every_feature():
    g = _from_above()
    from s3dgraphy.nodes.document_node import DocumentNode as D
    g.add_node(D("LAYER", "pianori.geojson"))
    feats = [
        {"index": 0, "type": "Polygon", "coords": [[[0, 0], [400, 0], [400, 300], [0, 300], [0, 0]]],
         "attributes": {"nome": "Pianoro alto", "id": 7}},
        {"index": 1, "type": "Polygon", "coords": [[[0, 0], [20, 0], [20, 10], [0, 0]]],
         "attributes": {"nome": "", "id": 8}},
        {"index": 2, "type": "Point", "coords": [5, 5], "attributes": {"nome": None, "id": 9}},
        {"index": 3, "type": "LineString", "coords": [[0, 0], [1, 1]], "attributes": {"nome": "strada"}},
    ]
    out = PR.patterns_from_features(g, feats, crs=CRS, layer_name="Pianori", name_field="nome",
                                    parent="PROV", source="LAYER", feature_key="id")
    names = [m["name"] for m in out["made"]]
    assert names == ["Pianoro alto", "Pianori 2", "Pianori 3"]  # never a unit number invented
    assert [m["scale"] for m in out["made"]] == ["complex", "room", "building"]
    assert out["skipped"] and out["skipped"][0]["index"] == 3
    for m in out["made"]:
        d = PR.declared(g, m["fu_id"])
        assert d["source"]["id"] == "LAYER" or d["form"] == "point"


def test_a_gis_layer_as_source_is_cited_through_its_document():
    """A GIS layer is a RESOURCE: extracted_from does not take one (a file is
    not a source), so the chain cites the document promoted beside it — before
    PT8 the edge degraded to generic_connection and the source read back was
    the extractor (PT7's bench)."""
    from s3dgraphy.nodes.resource_node import ResourceNode
    g = _from_above()
    lay = ResourceNode("LAYER", "pianori-prova", url="pianori-prova.geojson")
    lay.data["url_type"] = "gis_layer"
    g.add_node(lay)
    sq = "<http://www.opengis.net/def/crs/EPSG/0/3844> POLYGON ((0 0, 80 0, 80 60, 0 60, 0 0))"
    got = PR.pattern_from_geometry(g, sq, name="Pianoro", method="gis_layer", source="LAYER", feature="A", feature_key="name")
    d = PR.declared(g, got["fu_id"])
    assert d["source"]["type"] == "document" and d["source"]["name"] == "pianori-prova"
    assert not [e for e in g.edges if e.edge_type == "generic_connection"]
    doc = d["source"]["id"]
    assert any(e.edge_type == "has_linked_resource" and e.edge_source == doc and e.edge_target == "LAYER" for e in g.edges)
    # a second pattern from the same layer cites the SAME document; a point too
    got2 = PR.pattern_from_geometry(g, "<http://www.opengis.net/def/crs/EPSG/0/3844> POINT (5 5)", name="P", source="LAYER", method="gis_layer")
    assert PR.declared(g, got2["fu_id"])["source"]["id"] == doc
    assert PR.citable_source(g, "LAYER") == doc and PR.citable_source(g, None) is None


def test_reprojection_and_the_same_grid():
    pytest.importorskip("pyproj")
    g = PR.read_geometry("<http://www.opengis.net/def/crs/EPSG/0/3844> POINT (500000 500000)")
    same = PR.in_crs(g, "EPSG:31700")
    assert same is g
    wgs = PR.in_crs(g, "EPSG:4326")
    assert wgs["reprojected_from"] == "EPSG:3844" and 24 < wgs["point"][0] < 26 and 45 < wgs["point"][1] < 47
    back = PR.in_crs({**wgs, "point": [wgs["point"][0], wgs["point"][1]]}, "EPSG:3844")
    assert abs(back["point"][0] - 500000) < 1 and abs(back["point"][1] - 500000) < 1
    bad = PR.in_crs(g, "local")
    assert "error" in bad
