"""MICRO-CAP2 — the control points leave in RDF, and the EPSG code is a type
(E.D. 27 Dec 2026; 28 Dec 2026, 10:58)."""
import json

import pytest
from rdflib import RDF, RDFS, BNode, Graph as Store, Literal, URIRef

from s3dgraphy import api
from s3dgraphy.exporter.rdf_control_points import CRM, CRMGEO, CRMSCI, GEO
from s3dgraphy.exporter.rdf_exporter import CRMARCHAEO, EM, PROV, RDFExporter
from s3dgraphy.graph import Graph
from s3dgraphy.importer.rdf_importer import RDFImporter
from s3dgraphy.nodes.annotation_region_node import AnnotationRegionNode
from s3dgraphy.nodes.author_node import AuthorAINode, AuthorNode
from s3dgraphy.nodes.dtc_acquisition_node import DTCAcquisitionNode
from s3dgraphy.nodes.georeferencing_node import GCPSetNode, RegistrationTransformNode
from s3dgraphy.nodes.resource_node import ResourceNode

OGC = "http://www.opengis.net/def/crs/EPSG/0/"
POINTS = [
    {"id": "P01", "world": [553216.123, 4640811.5, 21.0400001],
     "observations": [{"image": "IMG_1.JPG", "pixel": [10.5, 20.25]}], "uncertainty": 0.012},
    {"id": "P02", "world": [-0.5, 2, 3e-7], "local": [1, 2, 3], "excluded": True},
    {"id": "P01", "world": [553220.0, 4640815.0, 22.0]},          # the same label twice
]


def _graph(crs="EPSG:7791", points=POINTS, epsg=None, **kw):
    g = Graph("g")
    g.add_node(GCPSetNode("set", name="Markers", points=json.loads(json.dumps(points)), crs=crs, **kw))
    g.add_node(RegistrationTransformNode("rt", crs=crs))
    g.add_node(ResourceNode("res", "control points"))
    g.add_edge("e1", "rt", "set", "has_gcp_set")
    g.add_edge("e2", "set", "res", "has_linked_resource")
    if epsg is not None:
        _geo(g).data["epsg"] = epsg
    return g


def _geo(g):
    return next(n for n in g.nodes if n.node_type == "geo_position")


def _ttl(g, tmp_path):
    path = str(tmp_path / "g.ttl")
    RDFExporter(path, format="turtle").export_single_graph(g)
    with open(path, encoding="utf-8") as f:
        return f.read()


def _read(ttl):
    imp = RDFImporter()
    return imp.parse(ttl, fmt="turtle")[0], imp


def _store(ttl):
    return Store().parse(data=ttl, format="turtle")


def _iri(store, node_id):
    from rdflib.namespace import DCTERMS
    return next(store.subjects(DCTERMS.identifier, Literal(node_id)))


def _edges(g):
    return sorted((e.edge_source, e.edge_type, e.edge_target) for e in g.edges)


# ── the points ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("crs", ["EPSG:7791", None, "Sistema locale di scavo (m)", "ESRI:102100"])
def test_the_set_comes_back_whole(tmp_path, crs):
    g = _graph(crs, control="camera_positions", accuracy_m=10)
    back, imp = _read(_ttl(g, tmp_path))
    a, b = g.find_node_by_id("set"), back.find_node_by_id("set")
    assert type(b) is GCPSetNode and b.name == a.name
    assert {k: b.data.get(k) for k in ("points", "crs", "control", "accuracy_m")} == \
        {k: a.data.get(k) for k in ("points", "crs", "control", "accuracy_m")}
    assert b.points == a.points and b.crs == a.crs and b.control == a.control
    assert _edges(back) == _edges(g)
    assert len(back.nodes) == len(g.nodes) and not imp.warnings


def test_a_point_is_a_place_with_its_crs_in_the_literal(tmp_path):
    s = _store(_ttl(_graph(), tmp_path))
    place = URIRef(f"{_iri(s, 'set')}/point/1")
    assert (_iri(s, "set"), CRM.P67_refers_to, place) in s
    assert (place, RDF.type, CRM.E53_Place) in s
    where = s.value(place, CRM.P168_place_is_defined_by)
    assert where.datatype == GEO.wktLiteral
    assert str(where) == f"<{OGC}7791> POINT Z (553216.123 4640811.5 21.0400001)"
    crs = URIRef(OGC + "7791")
    assert (_iri(s, "set"), CRM.P67_refers_to, crs) in s
    assert (crs, RDF.type, CRMGEO.SP4_Spatial_Coordinate_Reference_System) in s
    assert str(s.value(crs, RDFS.label)) == "EPSG:7791"


@pytest.mark.parametrize("crs", [None, "Sistema locale di scavo (m)"])
def test_a_system_with_no_epsg_code_gets_no_iri_and_is_not_wgs84(tmp_path, crs):
    ttl = _ttl(_graph(crs), tmp_path)
    s = _store(ttl)
    where = s.value(URIRef(f"{_iri(s, 'set')}/point/1"), CRM.P168_place_is_defined_by)
    # a geo:wktLiteral with no IRI would mean CRS84: here it is a plain text
    assert where.datatype != GEO.wktLiteral and str(where).startswith("POINT Z (")
    systems = list(s.subjects(RDF.type, CRMGEO.SP4_Spatial_Coordinate_Reference_System))
    assert [str(s.value(x, RDFS.label)) for x in systems] == ([crs] if crs else [])
    assert all(isinstance(x, BNode) for x in systems)
    assert "opengis.net/def/crs" not in ttl and "s3dgraphy#crs_" not in ttl


def test_no_private_path_of_a_photograph_leaves(tmp_path):
    points = [{"id": "a", "world": [1, 2, 3], "image": "file:///Users/x/c.jpg", "observations": [
        {"image": i, "pixel": [1, 2]} for i in
        ("/Users/x/foto/IMG_1.JPG", "D:\\rilievo\\IMG_2.JPG", "\\\\nas\\p\\IMG_3.JPG", "cam1/IMG_4.JPG")]}]
    ttl = _ttl(_graph(points=points), tmp_path)
    assert "/Users" not in ttl and "rilievo" not in ttl and "nas" not in ttl and "file:" not in ttl
    p = _read(ttl)[0].find_node_by_id("set").points[0]
    assert [o["image"] for o in p["observations"]] == ["IMG_1.JPG", "IMG_2.JPG", "IMG_3.JPG", "cam1/IMG_4.JPG"]
    assert p["image"] == "c.jpg"


def test_a_point_that_cannot_be_read_is_said(tmp_path):
    g = _graph()
    g.find_node_by_id("set").data["points"][1]["world"] = ["x", 2]     # written by hand
    back, imp = _read(_ttl(g, tmp_path))
    assert [p["id"] for p in back.find_node_by_id("set").points] == ["P01", "P01"]
    assert any("control point P02" in w for w in imp.warnings)


# ── who measured, and when ───────────────────────────────────────────────────

@pytest.mark.parametrize("kind,date,author,known", [
    ("topographic", "2026-05-02", AuthorNode, True), ("gnss_survey", "2026-05-02", AuthorNode, True),
    ("topographic", None, AuthorNode, False), ("topographic", "2026-05-02", None, False),
    ("topographic", "2026-05-02", AuthorAINode, False), ("local_import", "2026-05-02", AuthorNode, False)])
def test_the_determination_is_written_only_when_who_and_when_are_known(tmp_path, kind, date, author, known):
    g = _graph()
    g.add_node(DTCAcquisitionNode("act", dtc_kind=kind, data={"date": date} if date else {}))
    g.add_edge("e3", "act", "res", "dtc_had_output")
    if author:
        g.add_node(author("who", name="A"))
        g.add_edge("e4", "act", "who", "has_author")
    ttl = _ttl(g, tmp_path)
    s = _store(ttl)
    act = _iri(s, "act")
    assert ((act, RDF.type, CRMSCI.S23_Position_Determination) in s) is known
    assert len(list(s.objects(act, CRMSCI.O30_determined_position))) == (3 if known else 0)
    assert "S21_Measurement" not in ttl
    back, _imp = _read(ttl)
    assert type(back.find_node_by_id("act")) is DTCAcquisitionNode
    assert back.find_node_by_id("act").data["dtc_kind"] == kind
    if author is AuthorAINode:                       # a support does not leave (MICRO-SF253c)
        g.remove_edge("e4")
    assert _edges(back) == _edges(g)


# ── has_gcp_set ──────────────────────────────────────────────────────────────

def test_has_gcp_set_leaves_as_declared_and_an_old_file_reads_the_same(tmp_path):
    g = _graph()
    s = _store(_ttl(g, tmp_path))
    pair = (_iri(s, "rt"), _iri(s, "set"))
    assert set(s.predicates(*pair)) == {CRM.P67_refers_to, PROV.wasDerivedFrom}
    for p in list(s.predicates(*pair)):
        s.remove((pair[0], p, pair[1]))
    s.add((pair[0], CRM.P130_shows_features_of, pair[1]))        # as until dev248
    assert ("rt", "has_gcp_set", "set") in _edges(_read(s.serialize(format="turtle"))[0])
    s.add((pair[0], CRMARCHAEO.AP11_has_physical_relation_to, pair[1]))   # a real generic one
    assert ("rt", "generic_connection", "set") in _edges(_read(s.serialize(format="turtle"))[0])


# ── the EPSG code as a type ──────────────────────────────────────────────────

@pytest.mark.parametrize("epsg", [3844, "3844", "EPSG:3844"])
def test_the_epsg_code_is_an_e55_with_the_ogc_iri(tmp_path, epsg):
    s = _store(_ttl(_graph(epsg=epsg), tmp_path))
    geo = next(s.subjects(RDF.type, EM.GeoPositionNode))
    assert list(s.objects(geo, CRM.P2_has_type)) == [URIRef(OGC + "3844")]
    t = URIRef(OGC + "3844")
    assert (t, RDF.type, CRM.E55_Type) in s and str(s.value(t, RDFS.label)) == "EPSG:3844"
    assert _geo(_read(s.serialize(format="turtle"))[0]).data["epsg"] == 3844


def test_a_code_that_is_not_epsg_stays_what_it_is(tmp_path):
    ttl = _ttl(_graph(epsg="ESRI:102100"), tmp_path)
    s = _store(ttl)
    t = s.value(next(s.subjects(RDF.type, EM.GeoPositionNode)), CRM.P2_has_type)
    assert isinstance(t, BNode) and str(s.value(t, RDFS.label)) == "ESRI:102100"
    assert _geo(_read(ttl)[0]).data["epsg"] == "ESRI:102100"


def test_the_text_of_an_older_file_is_still_read(tmp_path):
    s = _store(_ttl(_graph(epsg=3844), tmp_path))
    geo = next(s.subjects(RDF.type, EM.GeoPositionNode))
    s.remove((geo, CRM.P2_has_type, None))
    s.add((geo, CRM.P2_has_type, Literal("EPSG:3844")))
    assert _geo(_read(s.serialize(format="turtle"))[0]).data["epsg"] == 3844


@pytest.mark.parametrize("crs", ["EPSG:3004", "local", "Griglia A"])
def test_the_crs_of_a_measure(tmp_path, crs):
    g = Graph("g")
    g.add_node(AnnotationRegionNode("r", "r", geometry_kind="line", coords=[[0, 0, 0], [3, 0, 0]],
                                    length=3.0, unit="m", crs=crs))
    s = _store(_ttl(g, tmp_path))
    dim = next(s.subjects(RDF.type, CRM.E54_Dimension))
    if crs.startswith("EPSG"):
        assert (dim, CRM.P2_has_type, URIRef(OGC + "3004")) in s and not list(s.objects(dim, EM.crs))
    else:
        assert [str(o) for o in s.objects(dim, EM.crs)] == [crs]
    back = _read(s.serialize(format="turtle"))[0].find_node_by_id("r")
    assert back.crs == crs or crs == "Griglia A"
    if crs.startswith("EPSG"):                       # as written until dev248
        s.remove((dim, CRM.P2_has_type, URIRef(OGC + "3004")))
        s.add((dim, EM.crs, Literal(crs)))
        assert _read(s.serialize(format="turtle"))[0].find_node_by_id("r").crs == crs


def test_the_network_goes_through_emjson_and_rdf_and_back(tmp_path):
    g = _graph(epsg=7791)
    doc = json.loads(json.dumps(api.graph_to_emjson(g)))
    back = _read(api.emjson_to_ttl(doc))[0]
    again = api.load_emjson(json.loads(json.dumps(api.graph_to_emjson(back))))[0]
    assert again.find_node_by_id("set").data["points"] == g.find_node_by_id("set").data["points"]
    assert api.surveys_of(again, "set") == ["res"]
