"""MICRO «gli stati della collocazione di un modello, e i GCP del rilievo»
(E.D., 24 Dec 2026).

1. A placement (``RegistrationTransformNode``) has FOUR components, each with
   its own origin: the SCALE, the LEVELLING (the rotations about X and Y), the
   ORIENTATION (the rotation about Z, the north) and the POSITION (X, Y, Z).
   The origin is ``control`` (ground control points), ``prior`` (a sensor or a
   known measure — a LiDAR, the gravity of an IMU, a compass, a GNSS, a
   measured distance — with the sensor said if one wants) or ``arbitrary``;
   absent = «I don't know». ``scale_origin`` is the scale component, as before.
   A model is PLACED («collocato») when one of its placements has all four
   origins measured: ``api.is_placed`` says so.
2. The components, the origins and the sensors are a SKOS module of the
   vocabularies (em-placement), pointed at by the datamodel.
3. A control set is BORN FROM A SURVEY: the GCPSetNode is linked to the file of
   the survey (the total station's file, the CSV of the points) by
   ``has_linked_resource``; each point has a name and coordinates; the
   observations on the photographs are added later.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import s3dgraphy
from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import _instantiate
from s3dgraphy.nodes.georeferencing_node import (GCPSetNode, GeoreferencingError,
                                                 RegistrationTransformNode)
from s3dgraphy.photogrammetry import (PLACEMENT_COMPONENTS, PRIOR_SENSORS,
                                      SCALE_ORIGINS, ProducedModel,
                                      build_photogrammetry_delta, is_metric,
                                      is_placed, placement_origins_of,
                                      scale_origin_of)

CONFIG = Path(s3dgraphy.__file__).parent / "JSON_config"
DIGEST = "sha256:" + "ab" * 32
AUTHOR = "0000-0001-5109-3700"
IMAGES = [f"res.IMG_{n:04d}.JPG" for n in range(1, 11)]

SURVEY_CSV = """punto;est;nord;quota;codice
GCP1;834918,10;4623949,10;605,70;chiodo
GCP2;834930,00;4623960,00;606,00;chiodo
GCP3;834905,00;4623940,00;604,00;picchetto
GCP2;1;2;3;doppione
"""


def _build(**kwargs):
    base = dict(input_resources=IMAGES, author=AUTHOR, acquisition="acq.march",
                output_model=ProducedModel(checksum=DIGEST, url=f"asset/{DIGEST}",
                                           media_type="model/gltf-binary"))
    base.update(kwargs)
    return build_photogrammetry_delta(**base)


def _graph(run) -> Graph:
    g = Graph("g")
    warnings: list = []
    for payload in list(run.delta.nodes) + [run.delta.process]:
        g.add_node(_instantiate(payload["node_type"], payload, warnings))
    from s3dgraphy.nodes.base_node import Node
    g.add_node(Node("acq.march", "acq.march"))
    # the photographs and the units are in the room the delta lands in
    # (MICRO «il modello della serie»: the campaign document cites them)
    for e in run.delta.edges:
        for ref in (e["source"], e["target"]):
            if g.find_node_by_id(ref) is None:
                g.add_node(Node(ref, ref))
    for e in run.delta.edges:
        g.add_edge(e["id"], e["source"], e["target"], e["edge_type"])
    assert not warnings, warnings
    return g


def _gcps() -> GCPSetNode:
    return GCPSetNode(
        "gcp.site.01", crs="EPSG:32633",
        points=[{"id": f"gcp{n:02d}", "world": [100.0 + n, 200.0 + n, 30.0],
                 "observations": [{"image": IMAGES[n], "pixel": [10.0 * n, 20.0]}]}
                for n in range(3)])


def _placed_graph(transform: RegistrationTransformNode, model: str = "res.model") -> Graph:
    from s3dgraphy.nodes.resource_node import ResourceNode
    g = Graph("g")
    g.add_node(ResourceNode(node_id=model, name="model", url="asset/x"))
    g.add_node(transform)
    g.add_edge(f"{model}__rt", model, transform.node_id, "has_registration_transform")
    return g


# ── 1 · four components, each with its origin ────────────────────────────────

def test_the_components_are_four_and_the_origins_the_scale_ones():
    assert PLACEMENT_COMPONENTS == ("scale", "levelling", "orientation", "position")
    assert RegistrationTransformNode.COMPONENTS == PLACEMENT_COMPONENTS
    assert RegistrationTransformNode.ORIGINS == SCALE_ORIGINS == ("control", "prior", "arbitrary")
    assert PRIOR_SENSORS == ("lidar", "imu_gravity", "compass", "gnss", "measured_distance",
                             "three_point_level")


def test_each_component_declares_its_origin_or_says_nothing():
    t = RegistrationTransformNode("t", scale_origin="prior", levelling_origin="prior",
                                  orientation_origin="arbitrary")
    assert t.origins == {"scale": "prior", "levelling": "prior",
                         "orientation": "arbitrary", "position": None}
    assert t.data["levelling_origin"] == "prior"
    assert t.data["orientation_origin"] == "arbitrary"
    assert "position_origin" not in t.data            # absent = «I don't know»
    assert t.levelling_origin == "prior" and t.position_origin is None


def test_the_origins_are_read_back_from_data():
    t = RegistrationTransformNode("t", data={"position_origin": "prior",
                                             "position_sensor": "gnss"})
    assert t.origins["position"] == "prior" and t.sensors == {"position": "gnss"}


@pytest.mark.parametrize("kwargs", [
    dict(levelling_origin="gravity"),
    dict(position_origin="gnss"),
    dict(orientation_origin="north"),
])
def test_an_origin_outside_the_three_is_refused(kwargs):
    with pytest.raises(GeoreferencingError):
        RegistrationTransformNode("t", **kwargs)


def test_the_sensor_details_a_prior_and_only_a_prior():
    t = RegistrationTransformNode("t", scale_origin="prior",
                                  sensors={"scale": "lidar"})
    assert t.data["scale_sensor"] == "lidar" and t.sensors == {"scale": "lidar"}
    # without the sensor a prior is still a prior: the detail is optional
    assert RegistrationTransformNode("t2", scale_origin="prior").sensors == {}
    with pytest.raises(GeoreferencingError):     # a sensor on a control
        RegistrationTransformNode("t3", scale_origin="control", sensors={"scale": "lidar"})
    with pytest.raises(GeoreferencingError):     # a sensor nobody declared prior
        RegistrationTransformNode("t4", sensors={"orientation": "compass"})
    with pytest.raises(GeoreferencingError):     # a sensor outside the vocabulary
        RegistrationTransformNode("t5", position_origin="prior", sensors={"position": "astrolabe"})
    with pytest.raises(GeoreferencingError):     # a component that does not exist
        RegistrationTransformNode("t6", sensors={"colour": "lidar"})


def test_scale_origin_stays_the_scale_component():
    t = RegistrationTransformNode("t", scale_origin="arbitrary")
    assert t.scale_origin == "arbitrary" == t.origins["scale"]
    assert t.metric is False
    g = _placed_graph(t)
    assert placement_origins_of(g, "t")["scale"] == scale_origin_of(g, "t") == "arbitrary"


def test_lidar_in_scale_but_not_levelled_nor_oriented_nor_positioned():
    """The example of the MICRO: a LiDAR scan gives the scale, nothing else."""
    t = RegistrationTransformNode("rt.lidar", scale_origin="prior",
                                  levelling_origin="arbitrary",
                                  orientation_origin="arbitrary",
                                  position_origin="arbitrary",
                                  sensors={"scale": "lidar"})
    g = _placed_graph(t)
    assert placement_origins_of(g, "rt.lidar") == {
        "scale": "prior", "levelling": "arbitrary",
        "orientation": "arbitrary", "position": "arbitrary"}
    assert is_metric(g, "res.model") is True          # in scale…
    assert is_placed(g, "res.model") is False         # …but not placed
    assert t.placed is False


def test_lidar_with_unsaid_components_is_not_placed_either():
    t = RegistrationTransformNode("rt", scale_origin="prior", sensors={"scale": "lidar"})
    g = _placed_graph(t)
    assert placement_origins_of(g, "rt") == {"scale": "prior", "levelling": None,
                                             "orientation": None, "position": None}
    assert is_placed(g, "res.model") is False         # «I don't know» is not measured


def test_four_measured_priors_place_a_model_even_in_a_local_frame():
    t = RegistrationTransformNode(
        "rt", scale_origin="prior", levelling_origin="prior",
        orientation_origin="prior", position_origin="prior",
        sensors={"scale": "lidar", "levelling": "imu_gravity",
                 "orientation": "compass", "position": "gnss"})
    g = _placed_graph(t)
    assert is_placed(g, "res.model") is True and t.placed is True
    assert t.georeferenced is False                   # placed ≠ in a named CRS


def test_placed_needs_one_placement_with_all_four():
    # two placements of one model, each with two measured components: the
    # model is not placed — a placement is one solution, not a sum
    a = RegistrationTransformNode("a", scale_origin="prior", levelling_origin="prior")
    b = RegistrationTransformNode("b", orientation_origin="prior", position_origin="prior")
    g = _placed_graph(a)
    g.add_node(b)
    g.add_edge("res.model__b", "res.model", "b", "has_registration_transform")
    assert is_placed(g, "res.model") is False


def test_no_placement_is_not_placed():
    g = Graph("g")
    assert is_placed(g, "nobody") is False
    assert placement_origins_of(g, "nobody") == {c: None for c in PLACEMENT_COMPONENTS}


def test_absolute_mode_writes_control_on_all_four():
    run = _build(mode="absolute", gcp_set=_gcps())
    assert run.ok, run.message
    tr = next(n for n in run.delta.nodes if n["id"] == run.transform_id)
    for c in PLACEMENT_COMPONENTS:
        assert tr["data"][f"{c}_origin"] == "control"
    g = _graph(run)
    assert is_placed(g, run.model_id) is True


def test_local_mode_says_only_what_it_is_told():
    run = _build(scale_origin="prior", sensors={"scale": "lidar"})
    assert run.ok, run.message
    tr = next(n for n in run.delta.nodes if n["id"] == run.transform_id)
    assert tr["data"]["scale_origin"] == "prior"
    assert tr["data"]["scale_sensor"] == "lidar"
    for c in ("levelling", "orientation", "position"):
        assert f"{c}_origin" not in tr["data"]
    assert is_placed(_graph(run), run.model_id) is False


@pytest.mark.parametrize("kwargs, fragment", [
    (dict(mode="absolute", transform=RegistrationTransformNode(
        "x", crs="EPSG:32633", orientation_origin="prior")), "orientation"),
    (dict(transform=RegistrationTransformNode("x", position_origin="control")), "position"),
    (dict(origins={"levelling": "control"}), "levelling"),
    (dict(origins={"heading": "prior"}), "heading"),
])
def test_an_origin_the_shape_does_not_support_is_refused(kwargs, fragment):
    if kwargs.get("mode") == "absolute":
        kwargs = dict(kwargs, gcp_set=_gcps())
    run = _build(**kwargs)
    assert not run.ok
    assert fragment in run.message


def test_the_delta_takes_the_other_origins_too():
    run = _build(scale_origin="prior",
                 origins={"levelling": "prior", "orientation": "prior", "position": "prior"},
                 sensors={"scale": "lidar", "levelling": "imu_gravity",
                          "orientation": "compass", "position": "gnss"})
    assert run.ok, run.message
    assert is_placed(_graph(run), run.model_id) is True


def test_an_old_graph_with_control_points_is_read_as_control_on_all_four():
    run = _build(mode="absolute", gcp_set=_gcps())
    g = _graph(run)
    tr = g.find_node_by_id(run.transform_id)
    for c in PLACEMENT_COMPONENTS:                    # written before this MICRO
        tr.data.pop(f"{c}_origin", None)
        setattr(tr, f"{c}_origin", None)
    assert placement_origins_of(g, run.transform_id) == {c: "control" for c in PLACEMENT_COMPONENTS}
    assert is_placed(g, run.model_id) is True


def test_a_fit_by_points_without_scale_did_not_take_the_scale_from_the_control():
    from s3dgraphy.geometry.registration import fit_points, registration_nodes
    local = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]]
    world = [[10, 20, 30], [11, 20, 30], [10, 21, 30], [10, 20, 31]]
    pts = [{"id": f"p{i}", "local": l, "world": w} for i, (l, w) in enumerate(zip(local, world))]
    fit = fit_points(local, world, scale=False, ids=[p["id"] for p in pts])
    out = registration_nodes(fit, pts, crs="EPSG:32633", transform_id="rt", gcp_id="gcp")
    g = Graph("g")
    warnings: list = []
    for payload in out["nodes"]:
        g.add_node(_instantiate(payload["node_type"], payload, warnings))
    for e in out["edges"]:
        g.add_edge("e", e["source"], e["target"], e["edge_type"])
    origins = placement_origins_of(g, "rt")
    assert origins["levelling"] == origins["orientation"] == origins["position"] == "control"
    assert origins["scale"] is None                   # the scale is the model's own
    fit2 = fit_points(local, world, scale=True, ids=[p["id"] for p in pts])
    out2 = registration_nodes(fit2, pts, crs="EPSG:32633", transform_id="rt2", gcp_id="gcp2")
    tr = next(n for n in out2["nodes"] if n["id"] == "rt2")
    assert all(tr["data"][f"{c}_origin"] == "control" for c in PLACEMENT_COMPONENTS)


def test_the_origins_survive_em_json(tmp_path):
    from s3dgraphy.exporter.emjson_exporter import export_emjson
    from s3dgraphy.importer.emjson_importer import import_emjson
    run = _build(scale_origin="prior", origins={"levelling": "prior", "position": "arbitrary"},
                 sensors={"scale": "lidar", "levelling": "imu_gravity"})
    g = _graph(run)
    path = tmp_path / "g.em.json"
    export_emjson(g, str(path))
    back, _w = import_emjson(str(path))
    tr = back.find_node_by_id(run.transform_id)
    assert isinstance(tr, RegistrationTransformNode)
    assert tr.origins == {"scale": "prior", "levelling": "prior",
                          "orientation": None, "position": "arbitrary"}
    assert tr.sensors == {"scale": "lidar", "levelling": "imu_gravity"}


def test_the_origins_leave_for_rdf_and_come_back(tmp_path):
    import rdflib
    from s3dgraphy.exporter.rdf_exporter import EM, RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    run = _build(scale_origin="prior", origins={"levelling": "prior", "orientation": "arbitrary",
                                                "position": "prior"},
                 sensors={"scale": "lidar", "levelling": "imu_gravity", "position": "gnss"})
    g = _graph(run)
    path = RDFExporter(str(tmp_path / "g.ttl"), format="turtle").export_single_graph(g)
    store = rdflib.Graph().parse(path, format="turtle")
    iri = next(s for s in store.subjects(EM.levellingOrigin, None))
    assert str(store.value(iri, EM.orientationOrigin)) == "arbitrary"
    assert str(store.value(iri, EM.positionSensor)) == "gnss"
    imp = RDFImporter()
    back = imp.parse(path)[0]
    tr = back.find_node_by_id(run.transform_id)
    assert tr.data["levelling_origin"] == "prior"
    assert tr.data["position_sensor"] == "gnss"
    assert tr.data["orientation_origin"] == "arbitrary"
    assert tr.data["scale_sensor"] == "lidar"


def test_the_library_declares_and_does_not_watch():
    plain = _build()
    lidar = _build(scale_origin="prior", sensors={"scale": "lidar"})
    assert lidar.warnings == plain.warnings


def test_the_api_says_it():
    from s3dgraphy import api
    t = api.registration_transform("rt", scale_origin="prior", levelling_origin="prior",
                                   orientation_origin="prior", position_origin="prior",
                                   sensors={"position": "gnss"})
    g = _placed_graph(t)
    assert api.is_placed(g, "res.model") is True
    assert api.placement_origins_of(g, "rt")["position"] == "prior"


# ── 2 · the vocabulary, pointed at by the datamodel ──────────────────────────

def _rt_props():
    raw = json.loads((CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    return raw["georeferencing_nodes"]["RegistrationTransformNode"]["properties"]


def test_the_datamodel_declares_the_four_origins_and_their_sensors():
    props = _rt_props()
    for c in PLACEMENT_COMPONENTS:
        o = props[f"{c}_origin"]
        assert o["em_json"] == f"data.{c}_origin"
        assert o["values"] == list(SCALE_ORIGINS)
        assert o["rdf"] == f"em:{c}Origin"
        assert o["scheme"] == "em-placement"
        s = props[f"{c}_sensor"]
        assert s["em_json"] == f"data.{c}_sensor"
        assert s["values"] == list(PRIOR_SENSORS)
        assert s["rdf"] == f"em:{c}Sensor"
        assert s["scheme"] == "em-placement"
    ttl = (CONFIG / "em.ttl").read_text(encoding="utf-8")
    for c in PLACEMENT_COMPONENTS:
        assert f"\nem:{c}Origin\n" in ttl and f"\nem:{c}Sensor\n" in ttl


VOCAB = Path(s3dgraphy.__file__).resolve().parents[3] / "vocabularies"


#: keys s3Dgraphy writes whose SKOS concept is not in em-placement yet: the
#: entry is ready in a report, to be carried to the vocabularies — strike a key
#: off once it is there (three_point_level, MICRO-COL2, was carried on 27 Dec 2026)
AWAITING_VOCABULARY: set = set()


@pytest.mark.skipif(not (VOCAB / "skos" / "placement.ttl").exists(),
                    reason="the vocabularies repository is not beside this one")
def test_the_skos_module_holds_the_keys_the_graph_writes():
    import rdflib
    from rdflib.namespace import SKOS
    g = rdflib.Graph().parse(VOCAB / "skos" / "placement.ttl", format="turtle")
    notations = {str(o) for o in g.objects(None, SKOS.notation)}
    assert set(PLACEMENT_COMPONENTS) <= notations
    assert set(SCALE_ORIGINS) <= notations
    assert set(PRIOR_SENSORS) - AWAITING_VOCABULARY <= notations
    # a key carried there is struck off here: the list only shrinks
    assert not (AWAITING_VOCABULARY & notations), \
        f"{AWAITING_VOCABULARY & notations} is in em-placement now: strike it off"
    for c in g.subjects(SKOS.notation, None):
        langs = {o.language for o in g.objects(c, SKOS.prefLabel)}
        assert {"it", "en"} <= langs
        assert {o.language for o in g.objects(c, SKOS.definition)} >= {"it", "en"}


# ── 3 · the control set is born from a survey ────────────────────────────────

def test_the_points_of_a_survey_csv_become_a_control_set():
    from s3dgraphy import api
    out = api.gcp_set_from_survey(SURVEY_CSV, "gcp.rilievo.1", crs="EPSG:7791",
                                  survey="res.rilievo.csv")
    gcp = out["gcp_set"]
    assert isinstance(gcp, GCPSetNode)
    assert [p["id"] for p in gcp.points] == ["GCP1", "GCP2", "GCP3"]
    assert gcp.points[0]["world"] == [834918.10, 4623949.10, 605.70]
    assert all(p["observations"] == [] for p in gcp.points)   # added later
    assert gcp.crs == "EPSG:7791"
    assert gcp.solvable is False                      # nobody has seen them yet
    assert [s["line"] for s in out["skipped"]] == [5]  # the second GCP2, said
    assert out["edges"] == [{"source": "gcp.rilievo.1", "target": "res.rilievo.csv",
                             "edge_type": "has_linked_resource"}]


def test_a_survey_with_no_point_is_refused():
    from s3dgraphy import api
    with pytest.raises(GeoreferencingError):
        api.gcp_set_from_survey("nothing here\n", "gcp.x")


def test_the_edge_to_the_survey_is_admitted_and_read_back():
    from s3dgraphy import api
    from s3dgraphy.nodes.resource_node import ResourceNode
    out = api.gcp_set_from_survey(SURVEY_CSV, "gcp.1", crs="EPSG:7791",
                                  survey="res.rilievo.csv")
    g = Graph("g")
    g.add_node(ResourceNode(node_id="res.rilievo.csv", name="rilievo.csv", url="rilievo.csv"))
    g.add_node(out["gcp_set"])
    for e in out["edges"]:
        g.add_edge("gcp.1__survey", e["source"], e["target"], e["edge_type"])
    assert api.surveys_of(g, "gcp.1") == ["res.rilievo.csv"]
    raw = json.loads((CONFIG / "s3Dgraphy_connections_datamodel.json").read_text(encoding="utf-8"))
    hlr = raw["edge_types"]["has_linked_resource"]["allowed_connections"]
    assert "GCPSetNode" in hlr["source"]


def test_the_observations_are_added_later():
    from s3dgraphy import api
    gcp = api.gcp_set_from_survey(SURVEY_CSV, "gcp.1", crs="EPSG:7791")["gcp_set"]
    for n, pid in enumerate(["GCP1", "GCP2", "GCP3"]):
        gcp.add_observation(pid, f"IMG_{n}.JPG", [100.0 + n, 200.0])
    assert gcp.points[1]["observations"] == [{"image": "IMG_1.JPG", "pixel": [101.0, 200.0]}]
    assert gcp.data["points"][1]["observations"]           # the payload follows
    assert gcp.solvable is True
    with pytest.raises(GeoreferencingError):
        gcp.add_observation("GCP9", "IMG_0.JPG", [1.0, 2.0])  # no such point
    with pytest.raises(GeoreferencingError):
        gcp.add_observation("GCP1", "", [1.0, 2.0])           # no photograph
    with pytest.raises(GeoreferencingError):
        gcp.add_observation("GCP1", "IMG_0.JPG", [1.0])       # no [x, y]
