"""MICRO «fotogrammetria: i prodotti secondari e l'origine della scala»
(E.D., 23 Dec 2026, 07:15).

1. The photogrammetric act (the crmdig:D7 of ``build_photogrammetry_delta``)
   declares its SECONDARY products — the bare mesh one projects onto, the
   cameras, … — each with a role, a digest, a media type and a residency. They
   live ON the event (``data.products``), not as resources of the room: they are
   made for machines, not consulted by anybody, so they never appear among the
   sources nor in the resources panel. A reader finds them from the model.
2. ``RegistrationTransformNode`` declares where its scale comes from
   (``scale_origin``: control · prior · arbitrary). A reading says whether a model
   is metric; nothing warns, nothing checks (the library declares, it does not
   watch).
"""

from __future__ import annotations

import json

import pytest

from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import _instantiate
from s3dgraphy.nodes.georeferencing_node import (GCPSetNode, GeoreferencingError,
                                                 RegistrationTransformNode)
from s3dgraphy.photogrammetry import (PRODUCT_ROLES, SCALE_ORIGINS,
                                      ProducedModel, ProducedOutput,
                                      build_photogrammetry_delta, is_metric,
                                      model_products, scale_origin_of)

DIGEST = "sha256:" + "ab" * 32
MESH = "sha256:" + "cd" * 32
CAMS = "sha256:" + "ef" * 32
CAMS_EM = "sha256:" + "12" * 32
AUTHOR = "0000-0001-5109-3700"
IMAGES = [f"res.IMG_{n:04d}.JPG" for n in range(1, 11)]


def _model() -> ProducedModel:
    return ProducedModel(checksum=DIGEST, url=f"asset/{DIGEST}",
                         media_type="model/gltf-binary", name="US12 model")


def _products():
    return [ProducedOutput(role="mesh", checksum=MESH, url=f"asset/{MESH}",
                           media_type="model/obj"),
            ProducedOutput(role="cameras", checksum=CAMS, media_type="application/json"),
            # a plain dict is accepted too: the server is across HTTP
            {"role": "cameras", "checksum": CAMS_EM, "media_type": "application/json",
             "name": "cameras.em-camera-set.json"}]


def _gcps() -> GCPSetNode:
    return GCPSetNode(
        "gcp.site.01", crs="EPSG:32633",
        points=[{"id": f"gcp{n:02d}", "world": [100.0 + n, 200.0 + n, 30.0],
                 "observations": [{"image": IMAGES[n], "pixel": [10.0 * n, 20.0]}]}
                for n in range(3)])


def _build(**kwargs):
    base = dict(input_resources=IMAGES, output_model=_model(), author=AUTHOR,
                acquisition="acq.march")
    base.update(kwargs)
    return build_photogrammetry_delta(**base)


def _graph(run) -> Graph:
    """The delta materialised as a reader would find it in a room."""
    g = Graph("g")
    warnings: list = []
    for payload in list(run.delta.nodes) + [run.delta.process]:
        g.add_node(_instantiate(payload["node_type"], payload, warnings))
    # the acquisition, the unit and the photographs are in the room (the
    # campaign document cites the photographs: MICRO «il modello della serie»)
    from s3dgraphy.nodes.base_node import Node
    refs = ["acq.march", "US12"] + [r for e in run.delta.edges
                                    for r in (e["source"], e["target"])]
    for ref in refs:
        if g.find_node_by_id(ref) is None:
            g.add_node(Node(ref, ref))
    for e in run.delta.edges:
        g.add_edge(e["id"], e["source"], e["target"], e["edge_type"])
    assert not warnings, warnings
    return g


# ── 1 · the secondary products ───────────────────────────────────────────────

def test_without_products_the_act_is_as_before():
    run = _build()
    assert run.ok
    assert "products" not in run.delta.process["data"]


def test_the_products_live_on_the_event_with_role_digest_type_residency():
    run = _build(products=_products())
    assert run.ok, run.message
    products = run.delta.process["data"]["products"]
    assert [p["role"] for p in products] == ["mesh", "cameras", "cameras"]
    mesh = products[0]
    assert mesh == {"role": "mesh", "checksum": MESH, "url": f"asset/{MESH}",
                    "media_type": "model/obj", "residency": "resident"}
    by_digest = {p["checksum"]: p for p in products}
    # no url → the digest is the locator, as for the model
    assert by_digest[CAMS]["url"] == CAMS
    assert by_digest[CAMS_EM]["name"] == "cameras.em-camera-set.json"
    # the canonical order: by role as PRODUCT_ROLES lists them, then by digest
    assert [p["checksum"] for p in products] == [MESH, CAMS_EM, CAMS]


def test_the_same_act_declares_the_same_list_whatever_the_order():
    a = _build(products=_products()).delta.process["data"]["products"]
    b = _build(products=list(reversed(_products()))).delta.process["data"]["products"]
    assert a == b


def test_the_products_are_not_nodes_nor_edges_nor_resources():
    plain, rich = _build(), _build(products=_products())
    assert len(rich.delta.nodes) == len(plain.delta.nodes)
    assert len(rich.delta.edges) == len(plain.delta.edges)
    g = _graph(rich)
    resources = [n for n in g.nodes if getattr(n, "node_type", "") == "resource"]
    assert [n.node_id for n in resources] == [rich.model_id]
    for digest in (MESH, CAMS, CAMS_EM):
        assert not any(digest in json.dumps(getattr(n, "data", {}) or {})
                       for n in g.nodes if n.node_id != rich.process_id)


@pytest.mark.parametrize("bad, fragment", [
    ({"role": "texture_atlas", "checksum": MESH}, "role"),
    ({"role": "mesh", "checksum": ""}, "checksum"),
    ({"role": "mesh"}, "checksum"),
])
def test_a_product_that_says_nothing_checkable_is_refused(bad, fragment):
    run = _build(products=[bad])
    assert not run.ok
    assert fragment in run.message


def test_the_same_product_twice_is_one():
    p = ProducedOutput(role="mesh", checksum=MESH)
    run = _build(products=[p, p])
    assert len(run.delta.process["data"]["products"]) == 1


def test_the_roles_are_declared_in_the_datamodel():
    assert {"mesh", "cameras"} <= set(PRODUCT_ROLES)
    raw = json.load(open(_dm_path()))
    prop = raw["dtc_nodes"]["DTCProcessNode"]["properties"]["products"]
    assert prop["roles"] == list(PRODUCT_ROLES)
    assert "crmdig:L11_had_output" in prop["rdf"]


def _dm_path():
    from pathlib import Path
    import s3dgraphy
    return Path(s3dgraphy.__file__).parent / "JSON_config" / "s3Dgraphy_node_datamodel.json"


def test_the_reader_finds_the_mesh_and_the_cameras_from_the_model():
    run = _build(products=_products())
    g = _graph(run)
    mesh = model_products(g, run.model_id, role="mesh")
    assert [p["checksum"] for p in mesh] == [MESH]
    assert mesh[0]["process_id"] == run.process_id
    cams = model_products(g, run.model_id, role="cameras")
    assert {p["checksum"] for p in cams} == {CAMS, CAMS_EM}
    assert len(model_products(g, run.model_id)) == 3
    assert model_products(g, "nobody") == []


def test_the_api_reads_them_too():
    from s3dgraphy import api
    run = _build(products=_products())
    g = _graph(run)
    assert [p["checksum"] for p in api.model_products(g, run.model_id, role="mesh")] == [MESH]
    out = api.build_photogrammetry_delta(
        input_resources=IMAGES, output_model=api.produced_model(DIGEST),
        author=AUTHOR, products=[api.produced_output("mesh", MESH)])
    assert out["ok"] and out["delta"]["process"]["data"]["products"][0]["role"] == "mesh"


def test_the_products_survive_em_json(tmp_path):
    from s3dgraphy.exporter.emjson_exporter import export_emjson
    from s3dgraphy.importer.emjson_importer import import_emjson
    # a PRIOR scale: since «il modello della serie» (23 Dec 2026) a transform
    # with nothing measured is not written, so the round trip carries a prior
    run = _build(products=_products(), scale_origin="prior")
    g = _graph(run)
    path = tmp_path / "g.em.json"
    export_emjson(g, str(path))
    back, _warnings = import_emjson(str(path))
    proc = back.find_node_by_id(run.process_id)
    assert proc.data["products"] == run.delta.process["data"]["products"]
    assert [p["checksum"] for p in model_products(back, run.model_id, role="mesh")] == [MESH]
    tr = back.find_node_by_id(run.transform_id)
    assert isinstance(tr, RegistrationTransformNode)
    assert tr.scale_origin == "prior"
    assert is_metric(back, run.model_id) is True


def _rdf_round_trip(g: Graph, tmp_path):
    import rdflib
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    path = RDFExporter(str(tmp_path / "g.ttl"), format="turtle").export_single_graph(g)
    store = rdflib.Graph()
    store.parse(path, format="turtle")
    imp = RDFImporter()
    graphs = imp.parse(path)
    return store, graphs[0], imp.warnings


def test_the_products_leave_as_outputs_of_the_same_d7_and_come_back(tmp_path):
    from rdflib.namespace import PROV, RDF
    from s3dgraphy.exporter.rdf_exporter import CRMDIG
    run = _build(products=_products(), scale_origin="prior")
    g = _graph(run)
    store, back, warnings = _rdf_round_trip(g, tmp_path)

    proc_iri = next(s for s in store.subjects(RDF.type, CRMDIG.D7_Digital_Machine_Event)
                    if str(s).endswith("/node/" + run.process_id))
    outputs = set(store.objects(proc_iri, CRMDIG.L11_had_output))
    generated = set(store.objects(proc_iri, PROV.generated))
    assert len(outputs) == 4                    # the model + three products
    assert outputs == generated
    products = [o for o in outputs if "/product/" in str(o)]
    assert len(products) == 3
    for o in products:
        assert (o, RDF.type, CRMDIG.D1_Digital_Object) in store
        assert str(o).startswith(str(proc_iri) + "/product/")

    proc = back.find_node_by_id(run.process_id)
    assert proc.data["products"] == run.delta.process["data"]["products"]
    # the products did not become nodes on the way back
    assert len(back.nodes) == len(g.nodes)
    assert not [w for w in warnings if "product" in w.lower()], warnings

    tr = back.find_node_by_id(run.transform_id)
    assert tr.data.get("scale_origin") == "prior"


# ── 2 · where the scale comes from ───────────────────────────────────────────

def test_the_scale_origins_are_three():
    assert SCALE_ORIGINS == ("control", "prior", "arbitrary")
    assert RegistrationTransformNode.SCALE_ORIGINS == SCALE_ORIGINS


def test_the_transform_declares_its_scale_origin_or_says_nothing():
    t = RegistrationTransformNode("t", scale_origin="prior")
    assert t.scale_origin == "prior" and t.data["scale_origin"] == "prior"
    assert t.metric is True
    bare = RegistrationTransformNode("t2")
    assert bare.scale_origin is None and "scale_origin" not in bare.data
    assert bare.metric is False                 # «I don't know» is never metric
    assert RegistrationTransformNode("t3", scale_origin="arbitrary").metric is False
    with pytest.raises(GeoreferencingError):
        RegistrationTransformNode("t4", scale_origin="lidar")


def test_bare_odm_is_local_with_an_arbitrary_scale_in_the_shape():
    """Since «il modello della serie» (23 Dec 2026): an arbitrary scale and
    nothing else measured writes NO transform — the absence is the statement
    — and the model is a document. Never metric."""
    run = _build(scale_origin="arbitrary")
    assert run.ok, run.message
    assert run.transform_id is None and run.landing == "document"
    assert not any(n["node_type"] == "registration_transform" for n in run.delta.nodes)
    assert is_metric(_graph(run), run.model_id) is False


def test_absolute_mode_writes_control():
    run = _build(mode="absolute", gcp_set=_gcps())
    tr = next(n for n in run.delta.nodes if n["id"] == run.transform_id)
    assert tr["data"]["scale_origin"] == "control"
    g = _graph(run)
    assert is_metric(g, run.model_id) is True
    assert scale_origin_of(g, run.transform_id) == "control"


def test_a_prior_is_metric_in_a_local_frame():
    run = _build(scale_origin="prior")
    g = _graph(run)
    assert is_metric(g, run.model_id) is True
    assert not next(n for n in g.nodes if n.node_id == run.transform_id).georeferenced


@pytest.mark.parametrize("kwargs, fragment", [
    (dict(scale_origin="control"), "control"),
    (dict(mode="absolute", scale_origin="arbitrary"), "control"),
    (dict(mode="absolute", scale_origin="prior"), "control"),
    (dict(scale_origin="metres"), "scale_origin"),
    (dict(scale_origin="prior",
          transform=RegistrationTransformNode("x", scale_origin="arbitrary")), "scale"),
])
def test_a_scale_the_shape_does_not_support_is_refused(kwargs, fragment):
    if kwargs.get("mode") == "absolute":
        kwargs = dict(kwargs, gcp_set=_gcps())
    run = _build(**kwargs)
    assert not run.ok
    assert fragment in run.message


def test_a_callers_transform_brings_its_own_scale_origin():
    run = _build(transform=RegistrationTransformNode("x", scale_origin="prior", rms=0.02))
    tr = next(n for n in run.delta.nodes if n["id"] == run.transform_id)
    assert tr["data"]["scale_origin"] == "prior"


def test_undeclared_local_reads_as_i_dont_know_never_metric():
    run = _build()
    assert run.transform_id is None               # nothing said, nothing written
    g = _graph(run)
    assert is_metric(g, run.model_id) is False


def test_an_old_graph_with_control_points_is_read_as_control():
    run = _build(mode="absolute", gcp_set=_gcps())
    g = _graph(run)
    tr = g.find_node_by_id(run.transform_id)
    del tr.data["scale_origin"]                 # written before this MICRO
    tr.scale_origin = None
    assert scale_origin_of(g, run.transform_id) == "control"
    assert is_metric(g, run.model_id) is True


def test_no_transform_is_not_metric():
    g = Graph("g")
    from s3dgraphy.nodes.base_node import Node
    g.add_node(Node("m", "m"))
    assert is_metric(g, "m") is False
    assert is_metric(g, "nobody") is False


def test_the_library_declares_and_does_not_watch():
    # no warning about the scale: what to do with a non-metric model beside a
    # metric one is the assembling tool's decision
    plain, arbitrary = _build(), _build(scale_origin="arbitrary")
    assert arbitrary.warnings == plain.warnings


def test_scale_origin_is_declared_in_the_datamodel_and_em_ttl():
    raw = json.load(open(_dm_path()))
    prop = raw["georeferencing_nodes"]["RegistrationTransformNode"]["properties"]["scale_origin"]
    assert prop["rdf"] == "em:scaleOrigin"
    assert prop["values"] == list(SCALE_ORIGINS)
    from pathlib import Path
    import s3dgraphy
    ttl = (Path(s3dgraphy.__file__).parent / "JSON_config" / "em.ttl").read_text()
    assert "em:scaleOrigin" in ttl and "em:productRole" in ttl
    from s3dgraphy import api
    assert api.is_metric is not None and api.scale_origin_of is not None
