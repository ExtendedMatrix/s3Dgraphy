"""MICRO-PT10 (E.D., 7 Dec 2026, evening): the s3Dgraphy side of points 9–12.

- node datamodel 1.6.63: the scale «settlement» (IT «insediamento») between
  territory and complex (em.ttl 1.6.36 em:FunctionalScaleSettlement), the
  Landscape Matrix CSV, the scale from the size (visual rules 1.6.56);
- the roles of a comparison: support · exposure · boundary suggested
  (connections, version unchanged; em.ttl em:ComparisonRole*);
- NO CYCLE in the containment: the descendants, the candidates, the guarded
  nesting by every route of the library, ``api.validate`` an ISSUE with the path;
- ``api.validate``: an edge whose source is not a node → INFO «turn it into a
  document»;
- the derived ENVELOPE climbs up as the automatic point;
- the STATUS of the representation (declared / derived / none) in the
  functional matrix, «remove its own → back to derived»;
- the inside and the outside: areals with holes, «Clip with…» (shapely).

Every graph here is SYNTHETIC.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from s3dgraphy import api
from s3dgraphy import functional_matrix as FM
from s3dgraphy import functional_relations as FR
from s3dgraphy import functional_units as FU
from s3dgraphy import pattern_representation as PR
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.base_node import load_json_mapping
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.group_node import FUNCTIONAL_SCALES, FunctionalUnitNodeGroup
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

CFG = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"
IRI = "<http://www.opengis.net/def/crs/EPSG/0/3844>"


def _templu():
    """Templu v14 in small: the City (settlement) over TempluMare (complex),
    which holds the Temple (building) and the Courtyard, the Temple holds the
    Columnade (component); the Province above; a pattern with no scale."""
    g = Graph("PT10", name="templu")
    for fid, name, sc in (("PROV", "Provincia", "region"), ("CITY", "Sarmizegetusa", "settlement"),
                          ("TM", "TempluMare", "complex"), ("TEMPLE", "Temple", "building"),
                          ("COURT", "Courtyard", "building"), ("COL", "Columnade", "component"),
                          ("LOOSE", "Senza scala", None)):
        g.add_node(FunctionalUnitNodeGroup(fid, name, scale=sc))
    FU.nest(g, "CITY", "PROV")
    FU.nest(g, "TM", "CITY")
    FU.nest(g, "TEMPLE", "TM")
    FU.nest(g, "COURT", "TM")
    FU.nest(g, "COL", "TEMPLE")
    g.add_node(StratigraphicUnit("US1", "US1"))
    FU.nest(g, "US1", "COL")
    return g


# ── 1 · the scale «settlement» ───────────────────────────────────────────────

def test_settlement_sits_between_territory_and_complex():
    assert FUNCTIONAL_SCALES == ("region", "territory", "settlement", "complex", "building", "room", "component")
    dm = load_json_mapping("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] in ("1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.78", "1.6.78", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82", "1.6.83", "1.6.84", "1.6.85", "1.6.86", "1.6.87", "1.6.88", "1.6.89", "1.6.93", "1.6.94", "1.6.95", "1.6.96", "1.6.97", "1.6.98", "1.6.99", "1.6.100", "1.6.101", "1.6.102", "1.6.103", "1.6.104", "1.6.105", "1.6.106", "1.6.107", "1.6.108", "1.6.109", "1.6.110", "1.6.111", "1.6.112", "1.6.113", "1.6.114", "1.6.115", "1.6.116", "1.6.117", "1.6.118", "1.6.119", "1.6.120")  # 1.6.64 MICRO-PT12; 1.6.65 MICRO-PT13
    assert dm["referenced_ontology_versions"]["CRMem"]["version"] == "1.6.67"
    sc = dm["group_nodes"]["GroupNode"]["subtypes"]["FunctionalUnitNodeGroup"]["properties"]["scale"]
    assert tuple(sc["values"]) == FUNCTIONAL_SCALES
    assert sc["labels"]["settlement"] == "settlement"
    assert sc["rdf"]["concepts"]["settlement"] == "em:FunctionalScaleSettlement"
    ttl = (CFG / "em.ttl").read_text(encoding="utf-8")
    assert 'owl:versionInfo "1.6.67"' in ttl
    assert "em:FunctionalScaleSettlement\n    a crm:E55_Type" in ttl
    assert '"scala dell\'unità funzionale: insediamento"@it' in ttl
    assert FunctionalUnitNodeGroup("c", "Città", scale="settlement").data["scale"] == "settlement"
    # the step above, the PT5 proposal: above a complex, a settlement
    assert FU.wider_scale("complex") == "settlement" and FU.wider_scale("settlement") == "territory"
    assert FU.wider_scale("region") is None and FU.wider_scale(None) is None


def test_settlement_in_the_scale_from_the_size_and_the_csv():
    rules = json.loads((CFG / "em_visual_rules.json").read_text(encoding="utf-8"))
    assert rules["version"] in ("1.6.56", "1.6.57", "1.6.58", "1.6.59", "1.6.60", "1.6.61", "1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "1.6.56" in rules["_changelog"]  # 1.6.57 MICRO-PT12
    bounds = rules["node_styles"]["FunctionalUnitNodeGroup"]["pattern"]["representation"]["scale_from_size"]["bounds"]
    assert [b[0] for b in bounds] == ["component", "room", "building", "complex", "settlement", "territory"]
    assert dict(bounds)["settlement"] == 5000
    assert PR.scale_from_size(600) == "complex"
    assert PR.scale_from_size(2500) == "settlement"
    assert PR.scale_from_size(12000) == "territory"
    assert [b[0] for b in PR.DEFAULT_SCALE_BOUNDS] == [b[0] for b in bounds]
    from s3dgraphy.importer.landscape_matrix_csv import SCALES_IT
    assert SCALES_IT["insediamento"] == "settlement"


def test_settlement_round_trips_through_rdf(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from rdflib import Namespace
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = _templu()
    path = tmp_path / "pt10.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    store = rdflib.Graph()
    store.parse(str(path), format="turtle")
    CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    EM = Namespace("https://w3id.org/em/ontology#")
    city = next(s for s in store.subjects() if str(s).endswith("/node/CITY"))
    assert (city, CRM.P2_has_type, EM.FunctionalScaleSettlement) in store
    back = {n.node_id: n for n in RDFImporter().parse(str(path))[0].nodes}
    assert back["CITY"].data.get("scale") == "settlement"


# ── 2 · the roles of a comparison ────────────────────────────────────────────

def test_support_exposure_boundary_are_suggested_not_mandatory():
    conn = load_json_mapping("s3Dgraphy_connections_datamodel.json")
    assert conn["s3Dgraphy_connections_model_version"] == "1.6.105"  #   1.6.74 MICRO-PT56 (includes_study from a StudyNode: the sub-study);  1.6.71 MICRO-DM1 (sampled_from);1.6.70 MICRO-PT46 (is_referred_to_by, HP25 to a document); 1.6.69 MICRO-PT45 (had_target, identified_with);1.6.68 MICRO-PT43 (HP1 admits the work); 1.6.67 MICRO-PT42 (archi HDT-O: values, initiated, terminated, regards_as_origin, studied_specifically);   1.6.66 dal 11 dic 2026 (MICRO-PT40: la frase di is_in_functional_unit); 1.6.65 dal 8 dic 2026 (MICRO-PT13: le origini dei parametri, la carta degli interri, la campagna di carotaggio); unchanged, as decided
    role = conn["edge_types"]["is_comparable_to"]["attributes"]["role"]
    assert role["vocabulary"] == "open" and role["required"] is False
    assert role["suggested_values"] == ["type", "variety", "variant", "support", "exposure", "boundary"]
    labels = role["suggested_labels"]
    assert {k: (v["en"], v["it"]) for k, v in labels.items() if k in ("support", "exposure", "boundary")} == {
        "support": ("support", "supporto"), "exposure": ("exposure", "esposizione"), "boundary": ("boundary", "confine")}
    ttl = (CFG / "em.ttl").read_text(encoding="utf-8")
    for term, it in (("Support", "supporto"), ("Exposure", "esposizione"), ("Boundary", "confine")):
        assert f"em:ComparisonRole{term}\n    a crm:E55_Type" in ttl
        assert f'"ruolo del confronto: {it}"@it' in ttl
    # still open: any other word is kept and offered
    g = _templu()
    e = g.add_edge("cmp", "TEMPLE", "COURT", "is_comparable_to")
    e.attributes["role"] = "affaccio"
    assert FR.comparison_roles(g) == ["type", "variety", "variant", "support", "exposure", "boundary", "affaccio"]


# ── 3 · no cycle in the containment ──────────────────────────────────────────

def test_descendants_and_candidates():
    g = _templu()
    assert FU.pattern_descendants(g, "TM") == ["TEMPLE", "COURT", "COL"]
    assert FU.pattern_descendants(g, "COL") == []
    # E.D.'s case: the new pattern above TempluMare must not be offered
    # Columnade, Courtyard, Temple — nor TempluMare itself
    cand = FU.nest_candidates(g, "TM")
    ids = [c["id"] for c in cand]
    assert not {"TM", "TEMPLE", "COURT", "COL"} & set(ids)
    # by default only WIDER scales; the unknown scale is kept, last
    assert ids == ["CITY", "PROV", "LOOSE"]
    assert cand[0]["contains"] is True and cand[-1]["scale_known"] is False
    # any scale: the narrower ones that are not descendants come in
    assert {c["id"] for c in FU.nest_candidates(g, "COURT", higher_only=False)} == {"PROV", "CITY", "TM", "TEMPLE", "COL", "LOOSE"}
    assert [c["id"] for c in FU.nest_candidates(g, "COURT")] == ["TM", "CITY", "PROV", "LOOSE"]
    # a pattern with no scale: every non-descendant
    assert {c["id"] for c in FU.nest_candidates(g, "LOOSE")} == {"PROV", "CITY", "TM", "TEMPLE", "COURT", "COL"}
    # a unit (not a pattern): every pattern
    assert len(FU.nest_candidates(g, "US1")) == 7


def test_the_guarded_nesting_refuses_the_cycle():
    g = _templu()
    n = len(g.edges)
    with pytest.raises(FU.ContainmentCycle) as exc:
        FU.nest(g, "TM", "COL")  # TempluMare inside its own Columnade
    assert exc.value.path == ["COL", "TEMPLE", "TM"]
    assert "cycle" in str(exc.value)
    with pytest.raises(FU.ContainmentCycle) as exc:
        FU.nest(g, "CITY", "CITY")
    assert exc.value.path == ["CITY"]
    with pytest.raises(FU.ContainmentCycle):
        FU.nest(g, "PROV", "COL")
    assert len(g.edges) == n and not FU.containment_cycles(g)
    # already inside: the edge that is there, nothing added
    e = FU.nest(g, "TEMPLE", "TM")
    assert e.edge_target == "TM" and len(g.edges) == n
    with pytest.raises(ValueError):
        FU.nest(g, "TEMPLE", "US1")  # a unit is not a container
    # a sideways move is not a cycle
    FU.nest(g, "COL", "COURT")
    assert len(g.edges) == n + 1


def test_every_route_of_the_library_and_the_validation():
    """The routes that nest in s3Dgraphy: functional_units.nest (above),
    pattern_from_geometry / patterns_from_features (parent), the AI proposals
    (parent), clip_areals(write=True) (parent). Graph.add_edge and the CRDT stay
    PRIMITIVES (a reader must load a file as it is; a state-dependent refusal
    would make the CRDT's result depend on the order of the operations): what
    they let through, api.validate says as an ERROR with its path."""
    g = _templu()
    sq = f"{IRI} POLYGON ((0 0, 80 0, 80 60, 0 60, 0 0))"
    got = PR.pattern_from_geometry(g, sq, name="Pronao", parent="TEMPLE", method="sketch")
    assert got["fu_id"] in FU.children(g, "TEMPLE")
    with pytest.raises(KeyError):
        PR.pattern_from_geometry(g, sq, name="x", parent="NOPE")
    # the AI proposals: a new pattern holding TempluMare, «part of» Columnade
    from s3dgraphy.functional_proposals import parse_ai_reply
    reply = json.dumps({"units": [
        {"key": "k1", "name": "Città sacra", "scale": "settlement", "function": "culto",
         "members": ["TM"], "parent": "COL"},
        {"key": "k2", "name": "A", "scale": "building", "function": "x", "members": ["US1"], "parent": "k3"},
        {"key": "k3", "name": "B", "scale": "building", "function": "x", "members": ["US1"], "parent": "k2"},
        {"key": "k4", "name": "Ok", "scale": "settlement", "function": "x", "members": ["TM"], "parent": "PROV"}]})
    out = parse_ai_reply(g, reply, lang="it")
    by = {p["key"]: p for p in out["proposals"]}
    assert by["k1"]["parent"] is None and "Columnade" in by["k1"]["parent_refused"]
    assert by["k4"]["parent"] == "PROV" and "parent_refused" not in by["k4"]
    assert (by["k2"]["parent"] is None) != (by["k3"]["parent"] is None)  # the loop is broken once
    # the primitive: let through, then said by validate as an issue with its path
    assert api.validate(g)["ok"]
    g.add_edge("loop", "PROV", "COL", "is_in_functional_unit")
    v = api.validate(g)
    assert not v["ok"]
    (msg,) = [i for i in v["issues"] if i.startswith("containment cycle")]
    assert "PROV" in msg and "COL" in msg and "TEMPLE" in msg and "'Provincia'" in msg
    assert FU.containment_cycles(g) and FU.containment_cycles(g)[0][0] == FU.containment_cycles(g)[0][-1]


def test_a_cycle_already_in_a_file_loads_and_is_an_error():
    g = _templu()
    doc = api.graph_to_emjson(g)
    section = doc["graph"]
    # the CRDT takes the edge (convergence does not depend on the order)
    r = api.apply_op(section, api.make_op("add_edge", id="cyc", edge_type="is_in_functional_unit",
                                          source="CITY", target="TEMPLE"))
    assert r["applied"] is True
    back, _w = api.load_emjson(doc)
    v = api.validate(back)
    assert any(i.startswith("containment cycle") and "CITY" in i and "TEMPLE" in i for i in v["issues"])
    # the candidates stay sane in a cyclic file
    assert "CITY" not in [c["id"] for c in FU.nest_candidates(back, "CITY")]
    assert PR.representation_statuses(back)  # no endless recursion


# ── 4 · a source that is not a node ──────────────────────────────────────────

def test_a_source_that_is_not_a_node_is_an_information():
    g = _templu()
    g.add_node(DocumentNode("D.01", "Itinerarium"))
    ok = g.add_edge("cmp1", "TEMPLE", "COURT", "is_comparable_to")
    ok.attributes.update({"role": "support", "source": "D.01"})
    bad = g.add_edge("cmp2", "TM", "PROV", "is_comparable_to")
    bad.attributes.update({"role": "boundary", "source": "Daicoviciu 1975, p. 12"})
    v = api.validate(g)
    assert v["ok"]  # never an issue, never a refusal
    (msg,) = [i for i in v["info"] if "not a node" in i]
    assert "cmp2" in msg and "Daicoviciu 1975, p. 12" in msg and "turn it into a document" in msg
    from s3dgraphy.diagnostics import edge_source_hints
    (h,) = edge_source_hints(g)
    assert h["edge"] == "cmp2" and h["action"] == "make_document"
    assert g.find_edge_by_id("cmp2") is not None


# ── 5 · the derived envelope climbs up ───────────────────────────────────────

def _places():
    g = _templu()
    g.add_node(DocumentNode("D.02", "Rilievo"))
    PR.write_declared(g, "TEMPLE", f"{IRI} POLYGON ((100 100, 140 100, 140 160, 100 160, 100 100))",
                      method="sketch", source="D.02")
    PR.write_declared(g, "COURT", f"{IRI} POINT (300 300)", method="point")
    return g


def test_the_envelope_holds_the_sub_patterns_places_climbing_up():
    g = _places()
    pts = PR.derived_points(g)
    tm = pts["TM"]
    # the Temple's whole areal and the Courtyard's point, not only the centres
    env = {tuple(p) for p in tm["envelope"]}
    assert {(100.0, 100.0), (140.0, 100.0), (300.0, 300.0), (100.0, 160.0)} <= env
    assert tm["bbox"] == [100.0, 100.0, 300.0, 300.0]
    assert round(tm["extent_m"]) == 283
    assert set(tm["from"]) == {"TEMPLE", "COURT"}
    # the City and the Province, which have no geometry, climb up from TempluMare
    assert pts["CITY"]["bbox"] == tm["bbox"] and pts["PROV"]["bbox"] == tm["bbox"]
    assert pts["CITY"]["point"] == tm["point"]
    assert "places" not in tm


# ── 6 · the status of the representation ─────────────────────────────────────

def test_the_status_declared_derived_none():
    g = _places()
    st = PR.representation_statuses(g, lang="it")
    assert st["TEMPLE"]["status"] == "declared" and st["TEMPLE"]["form"] == "areal"
    assert st["TEMPLE"]["source"]["id"] == "D.02" and st["TEMPLE"]["warning"] is None
    assert st["COURT"]["status"] == "declared" and st["COURT"]["warning"] == "no_source"
    assert "SENZA FONTE" in st["COURT"]["text"]
    assert st["TM"]["status"] == "derived" and st["TM"]["from"] == ["TEMPLE", "COURT"] and st["TM"]["n"] == 2
    assert st["TM"]["n_patterns"] == 2 and st["TM"]["n_units"] == 0
    assert st["COL"]["status"] == "derived" and st["COL"]["from"] == ["US1"] and st["COL"]["n_units"] == 1
    assert st["CITY"]["status"] == "derived" and st["CITY"]["from"] == ["TM"]
    assert st["LOOSE"]["status"] == "none" and "senza luogo" in st["LOOSE"]["text"]
    en = PR.representation_status(g, "TM")
    assert en["text"].startswith("Derived representation") and "2 sub-pattern(s)" in en["text"]
    rules = json.loads((CFG / "em_visual_rules.json").read_text(encoding="utf-8"))
    rep = rules["node_styles"]["FunctionalUnitNodeGroup"]["pattern"]["representation"]
    assert [rep["status"][k]["sign"] for k in PR.STATUSES] == ["full", "frame", "empty"]
    assert rep["status"]["none"]["glyph"] == "?"
    assert rep["derived"]["hides_sub_patterns"] is False
    assert rep["derived"]["becomes_point"] == "when_sub_patterns_cluster"


def test_the_matrix_answers_the_status():
    g = _places()
    a = FM.functional_matrix(g, lang="en")
    by = {u["id"]: u for u in a["units"]}
    s = by["TM"]["representation_status"]
    assert set(s) >= {"status", "from", "n", "source"}
    assert s["status"] == "derived" and s["n"] == 2
    assert by["TEMPLE"]["representation_status"]["status"] == "declared"
    assert by["LOOSE"]["representation_status"]["status"] == "none"
    assert by["TM"]["representation_derived"]["envelope"]


def test_make_the_derived_declared_and_back():
    g = _places()
    got = PR.declare_derived(g, "TM", "", source="D.02")
    assert got["form"] == "point"
    assert PR.representation_status(g, "TM")["status"] == "declared"
    removed = PR.remove_own(g, "TM")
    assert removed["form"] == "point" and removed["method"] == "derived" and removed["sources"] == ["D.02"]
    assert removed["wkt"].endswith(")") and removed["status"] == "derived"
    assert PR.declared(g, "TM") is None
    assert g.find_node_by_id("D.02") is not None  # the source stays
    assert PR.remove_own(g, "TM") is None
    # undo: the removed wkt written back
    PR.write_declared(g, "TM", removed["wkt"], method=removed["method"], source=removed["sources"][0])
    assert PR.representation_status(g, "TM")["status"] == "declared"


# ── 7 · the inside and the outside ───────────────────────────────────────────

RING = "(0 0, 1000 0, 1000 1000, 0 1000, 0 0)"
HOLE = "(400 400, 600 400, 600 600, 400 600, 400 400)"


def test_an_areal_with_a_hole_everywhere():
    g = _templu()
    for wkt in (f"{IRI} POLYGON ({RING}, {HOLE})",
                f"{IRI} MULTIPOLYGON (({RING}, {HOLE}), ((2000 0, 2100 0, 2100 100, 2000 100, 2000 0)))"):
        PR.write_declared(g, "CITY", wkt, method="sketch")
        d = PR.declared(g, "CITY")
        assert d["form"] == "areal" and len(d["polygons"][0]) == 2  # the hole kept
        assert PR.read_geometry(d["wkt"])["polygons"][0][1][0] == [400.0, 400.0]
        assert round(PR.extent_m(d["wkt"])) >= 1414
        pts = PR.derived_points(g)
        assert pts["PROV"]["from"] == ["CITY"]
    assert PR.read_geometry(d["wkt"])["shape"] == "MULTIPOLYGON"


def test_the_gis_import_keeps_the_holes():
    g = _templu()
    outer = [[0, 0], [1000, 0], [1000, 1000], [0, 1000], [0, 0]]
    hole = [[400, 400], [400, 600], [600, 600], [600, 400], [400, 400]]
    other = [[2000, 0], [2000, 100], [2100, 100], [2100, 0], [2000, 0]]
    feats = [
        # a GeoJSON / shapefile Polygon: outer then hole
        {"index": 0, "type": "Polygon", "coords": [outer, hole], "attributes": {"n": "Urbs"}},
        # a shapefile with two parts and a hole, the hole LAST: grouped by containment
        {"index": 1, "type": "Polygon", "coords": [outer, other, hole], "attributes": {"n": "Due"}},
        # a GeoJSON MultiPolygon as read (the rings flattened)
        {"index": 2, "type": "MultiPolygon", "coords": [outer, hole, other], "attributes": {"n": "Multi"}},
        # a GeoPackage feature with its structure
        {"index": 3, "type": "MultiPolygon", "coords": [outer, hole, other],
         "polygons": [[outer, hole], [other]], "attributes": {"n": "Gpkg"}},
    ]
    out = PR.patterns_from_features(g, feats, crs="EPSG:3844", layer_name="Mura", name_field="n", parent="PROV")
    shapes = {}
    for m in out["made"]:
        d = PR.declared(g, m["fu_id"])
        shapes[m["name"]] = [len(p) for p in d["polygons"]]
    assert shapes == {"Urbs": [2], "Due": [2, 1], "Multi": [2, 1], "Gpkg": [2, 1]}
    assert PR.group_rings([hole, outer]) == [[outer, hole]]


def test_clip_the_city_with_the_walls():
    pytest.importorskip("shapely")
    g = _templu()
    g.add_node(DocumentNode("D.05", "Carta della città"))
    g.add_node(DocumentNode("D.06", "Rilievo delle mura"))
    g.add_node(FunctionalUnitNodeGroup("WALLS", "Mura", scale="complex"))
    FU.nest(g, "WALLS", "CITY")
    PR.write_declared(g, "CITY", f"{IRI} POLYGON ({RING})", method="sketch", source="D.05")
    PR.write_declared(g, "WALLS", f"{IRI} POLYGON ((300 300, 700 300, 700 700, 300 700, 300 300))",
                      method="sketch", source="D.06")
    got = PR.clip_areals(g, "CITY", "WALLS")
    assert got["written"] is None  # by default nothing is written
    assert got["sources"] == ["D.05", "D.06"] and got["crs"] == "EPSG:3844"
    ins, outs = got["inside"], got["outside"]
    assert ins["operation"] == "intersection" and ins["area"] == 160000.0 and not ins["empty"]
    assert outs["operation"] == "difference" and outs["area"] == 840000.0
    assert len(outs["polygons"]) == 1 and len(outs["polygons"][0]) == 2  # the suburb: a ring with a hole
    assert PR.read_geometry(outs["wkt"])["form"] == "areal"
    # written: two new patterns inside the City, citing both sources
    n0 = len(FU.children(g, "CITY"))
    got = PR.clip_areals(g, "CITY", "WALLS", write=True, inside_name="Intra moenia", outside_name="Extra moenia")
    w_in, w_out = got["written"]["inside"], got["written"]["outside"]
    assert len(FU.children(g, "CITY")) == n0 + 2
    for w, op in ((w_in, "intersection"), (w_out, "difference")):
        d = PR.declared(g, w["fu_id"])
        assert d["method"] == "clip" and [s["id"] for s in d["sources"]] == ["D.05", "D.06"]
        prop = g.find_node_by_id(d["property_id"])
        assert prop.data["representation"]["clip"] == {"operation": op, "a": "CITY", "b": "WALLS"}
        assert PR.representation_status(g, w["fu_id"])["status"] == "declared"
    assert g.find_node_by_id(w_out["fu_id"]).name == "Extra moenia"
    assert len(PR.declared(g, w_out["fu_id"])["polygons"][0]) == 2
    # walls outside the city: nothing inside, the city whole outside
    PR.write_declared(g, "WALLS", f"{IRI} POLYGON ((5000 5000, 5100 5000, 5100 5100, 5000 5000))", method="sketch")
    far = PR.clip_areals(g, "CITY", "WALLS")
    assert far["inside"]["empty"] and far["inside"]["wkt"] is None and far["outside"]["area"] == 1e6
    # a point has no inside
    PR.write_declared(g, "WALLS", f"{IRI} POINT (5 5)", method="point")
    with pytest.raises(PR.RepresentationRefused):
        PR.clip_areals(g, "CITY", "WALLS")
    with pytest.raises(PR.RepresentationRefused):
        PR.clip_areals(g, "CITY", "TM")


def test_clip_without_shapely_says_how_to_install(monkeypatch):
    import builtins
    real = builtins.__import__

    def no_shapely(name, *a, **k):
        if name == "shapely" or name.startswith("shapely."):
            raise ImportError("no shapely")
        return real(name, *a, **k)

    g = _templu()
    PR.write_declared(g, "CITY", f"{IRI} POLYGON ({RING})", method="sketch")
    PR.write_declared(g, "TM", f"{IRI} POLYGON ({HOLE})", method="sketch")
    monkeypatch.setattr(builtins, "__import__", no_shapely)
    with pytest.raises(api.MissingDependency, match=r"s3dgraphy\[geo\]"):
        PR.clip_areals(g, "CITY", "TM")
