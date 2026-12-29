"""What a series' model BECOMES in the room (MICRO «il modello della serie»,
E.D. 23 Dec 2026 18:55 and 20:15, with the four components of 24 Dec).

The rule, measured here without an engine:

* a reconstruction lands ONE campaign document — the series — with the
  photographs as its files (not sub-documents), the date of the shots on it
  (``data.absolute_time_start`` and ``data.acquired``), and each unit of the
  series pointing at it with ``has_documentation``;
* a PLACED model (the four components measured, control or prior —
  :func:`s3dgraphy.photogrammetry.is_placed`) becomes a representation model:
  ``Document → has_representation_model → RM``, ``US → has_representation_model
  → RM``, ``RM → has_linked_resource → model``, the placement on the model, and
  the epoch that holds it (``Epoch → has_representation_model → RM``);
* a model NOT placed stays a document: the glb is a file of the campaign
  document, no RM, no epoch, and no transform that states a placement which is
  not there (a transform is written only when at least one component IS
  measured: a LiDAR scale is a fact worth keeping);
* the D7 is the same in both branches;
* the secondary products are reachable from the document and from the RM;
* a document-model is promoted to an RM later, with the placement of whoever
  places it (:func:`promote_model_to_rm`).

The verses were read in the connections datamodel first: ``has_representation_model``
goes FROM EpochNode / StratigraphicNode / DocumentNode TO the RM;
``has_documentation`` FROM the unit TO the DocumentNode; ``has_linked_resource``
FROM the document or the RM TO the ResourceNode; ``has_registration_transform``
FROM the ResourceNode.
"""

from __future__ import annotations

from s3dgraphy.edges.connection_resolver import connection_allowed_by_type
from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.nodes.georeferencing_node import (GCPSetNode,
                                                 RegistrationTransformNode)
from s3dgraphy.photogrammetry import (ProducedModel, ProducedOutput,
                                      build_photogrammetry_delta, is_metric,
                                      is_placed, model_products,
                                      present_state_epoch, promote_model_to_rm)

DIGEST = "sha256:" + "cd" * 32
AUTHOR = "0000-0002-1825-0097"
PHOTOS = [f"serie.x.photo.{n:03d}" for n in range(1, 6)]
AT = "2026-12-23T14:05:09Z"
SHOT = {"start": "2026-12-23T13:40:02+01:00", "end": "2026-12-23T13:51:40+01:00"}
ARBITRARY = {c: "arbitrary" for c in RegistrationTransformNode.COMPONENTS}


def _gcps():
    return GCPSetNode(
        "gcp.serie", crs="EPSG:32633",
        points=[{"id": f"g{n}", "world": [100.0 + n, 200.0 + n, 30.0],
                 "observations": [{"image": PHOTOS[n], "pixel": [10.0, 20.0]},
                                  {"image": PHOTOS[n + 1], "pixel": [11.0, 21.0]}]}
                for n in range(3)])


def _build(**kwargs):
    base = dict(input_resources=PHOTOS, acquisition="acq.serie",
                output_model=ProducedModel(checksum=DIGEST, url=f"asset/{DIGEST}",
                                           media_type="model/gltf-binary",
                                           name="Serie US 42 · model"),
                author=AUTHOR, at=AT, subjects=["US42", "US43"], acquired=SHOT,
                document_name="Serie US 42",
                products=[ProducedOutput("mesh", "sha256:" + "01" * 32),
                          ProducedOutput("cameras", "sha256:" + "02" * 32)])
    base.update(kwargs)
    return build_photogrammetry_delta(**base)


def _edges(run):
    return {(e["source"], e["edge_type"], e["target"]) for e in run.delta.edges}


def _types(run):
    return {n["id"]: n["node_type"] for n in run.delta.nodes}


def _graph(run, extra_nodes=(), extra_edges=()):
    """The delta applied to a room that holds the photos, the units and the
    acquisition — read back as a Graph, the way a consumer reads it."""
    nodes = [{"id": p, "node_type": "resource", "name": p, "data": {}} for p in PHOTOS]
    nodes += [{"id": u, "node_type": "US", "name": u, "data": {}} for u in ("US42", "US43")]
    nodes += [{"id": "acq.serie", "node_type": "dtc_acquisition", "name": "Serie",
               "data": {"dtc_kind": "photo"}}]
    nodes += list(extra_nodes)
    nodes += list(run.delta.nodes) + [run.delta.process]
    doc = {"header": {"format": "em.json", "version": "1.0"},
           "graphs": {"g": {"graph_id": "g", "name": "g", "nodes": nodes,
                            "edges": list(run.delta.edges) + list(extra_edges)}}}
    graph, _warnings = parse_emjson(doc)
    return graph


# ── 0 · the verses, read and not assumed ─────────────────────────────────────

def test_the_datamodel_admits_every_edge_the_landing_writes():
    for st, tt, et in (("US", "document", "has_documentation"),
                       ("document", "resource", "has_linked_resource"),
                       ("document", "representation_model", "has_representation_model"),
                       ("US", "representation_model", "has_representation_model"),
                       ("EpochNode", "representation_model", "has_representation_model"),
                       ("representation_model", "resource", "has_linked_resource"),
                       ("resource", "registration_transform", "has_registration_transform")):
        assert connection_allowed_by_type(st, tt, et), (st, et, tt)
    # and the verse towards the unit is FROM the unit: the reverse is refused
    assert not connection_allowed_by_type("representation_model", "US",
                                          "has_representation_model")
    assert not connection_allowed_by_type("document", "US", "has_documentation")


# ── 1 · not placed: a document of the campaign, and nothing invented ─────────

def test_a_model_not_placed_lands_as_a_document_with_no_rm_no_epoch_no_transform():
    run = _build(mode="local", origins=ARBITRARY)
    assert run.ok, run.message
    assert run.landing == "document" and run.placed is False
    types = _types(run)
    assert types[run.document_id] == "document"
    assert "representation_model" not in types.values()
    assert "EpochNode" not in types.values()
    assert "registration_transform" not in types.values()
    assert run.rm_id is None and run.epoch_id is None and run.transform_id is None
    edges = _edges(run)
    assert (run.document_id, "has_linked_resource", run.model_id) in edges
    for unit in ("US42", "US43"):
        assert (unit, "has_documentation", run.document_id) in edges
        # the old shortcut unit → model is gone: the unit reaches the model
        # through the document that holds it
        assert (unit, "has_linked_resource", run.model_id) not in edges
    assert not any(e[1] == "has_registration_transform" for e in edges)
    assert any("document" in w and "not placed" in w for w in run.warnings)


def test_undeclared_origins_are_not_placed_either():
    run = _build(mode="local")
    assert run.ok and run.landing == "document" and run.transform_id is None


def test_the_campaign_is_one_document_with_the_photographs_as_its_files():
    run = _build(mode="local", origins=ARBITRARY)
    docs = [n for n in run.delta.nodes if n["node_type"] == "document"]
    assert len(docs) == 1
    edges = _edges(run)
    for photo in PHOTOS:
        assert (run.document_id, "has_linked_resource", photo) in edges
    doc = docs[0]
    assert doc["name"] == "Serie US 42"
    dated = [n for n in run.delta.nodes if n["name"] == "absolute_time_start"]      # MICRO-PYA8
    assert [n["data"]["value"] for n in dated] == ["2026-12-23"]
    assert (run.document_id, "has_property", dated[0]["id"]) in edges
    assert doc["data"]["acquired"] == SHOT


def test_the_same_series_converges_on_the_same_document():
    a, b = _build(mode="local", origins=ARBITRARY), _build(mode="local", origins=ARBITRARY)
    assert a.document_id == b.document_id


def test_a_measured_scale_alone_is_kept_but_does_not_make_an_rm():
    """A LiDAR scale is a fact: the transform says it. The model is still not
    placed, so it stays a document."""
    run = _build(mode="local", origins={"scale": "prior", "levelling": "arbitrary",
                                        "orientation": "arbitrary",
                                        "position": "arbitrary"},
                 sensors={"scale": "lidar"})
    assert run.ok, run.message
    assert run.landing == "document" and run.rm_id is None
    assert run.transform_id is not None
    g = _graph(run)
    assert is_metric(g, run.model_id) and not is_placed(g, run.model_id)


def test_the_d7_is_the_same_in_both_branches():
    doc = _build(mode="local", origins=ARBITRARY)
    rm = _build(mode="absolute", gcp_set=_gcps(),
                epoch={"name": "Stato attuale", "start_time": 2026})
    assert doc.process_id == rm.process_id
    keep = ("dtc_kind", "tool", "image_count", "products")
    assert ({k: doc.delta.process["data"].get(k) for k in keep}
            == {k: rm.delta.process["data"].get(k) for k in keep})
    for run in (doc, rm):
        edges = _edges(run)
        assert (run.process_id, "dtc_had_output", run.model_id) in edges
        assert (run.process_id, "dtc_had_input", "acq.serie") in edges


# ── 2 · placed: a representation model, in its epoch ─────────────────────────

def test_a_placed_model_becomes_an_rm_of_the_units_the_document_and_the_epoch():
    run = _build(mode="absolute", gcp_set=_gcps(), epoch="EP.now")
    assert run.ok, run.message
    assert run.landing == "rm" and run.placed is True
    types = _types(run)
    assert types[run.rm_id] == "representation_model"
    edges = _edges(run)
    assert (run.document_id, "has_representation_model", run.rm_id) in edges
    assert (run.rm_id, "has_linked_resource", run.model_id) in edges
    assert (run.model_id, "has_registration_transform", run.transform_id) in edges
    assert ("EP.now", "has_representation_model", run.rm_id) in edges
    for unit in ("US42", "US43"):
        # MICRO-COL3: a unit is visible in the model, not bound to its RM
        assert (unit, "has_representation_model", run.rm_id) not in edges
        assert (unit, "has_documentation", run.document_id) in edges
    assert run.epoch_id == "EP.now"
    rm = next(n for n in run.delta.nodes if n["id"] == run.rm_id)
    assert rm["data"]["acquired"] == SHOT


def test_four_priors_place_a_model_without_a_crs():
    run = _build(mode="local", origins={c: "prior" for c in ARBITRARY})
    assert run.ok and run.landing == "rm"


def test_a_new_present_state_epoch_travels_in_the_delta():
    run = _build(mode="absolute", gcp_set=_gcps(),
                 epoch={"name": "Stato attuale", "start_time": 2026})
    epochs = [n for n in run.delta.nodes if n["node_type"] == "EpochNode"]
    assert len(epochs) == 1 and epochs[0]["id"] == run.epoch_id
    assert epochs[0]["data"]["start_time"] == 2026
    assert (run.epoch_id, "has_representation_model", run.rm_id) in _edges(run)


def test_the_whole_landing_reads_back_as_placed():
    run = _build(mode="absolute", gcp_set=_gcps(), epoch="EP.now")
    g = _graph(run, [{"id": "EP.now", "node_type": "EpochNode", "name": "now",
                      "data": {"start_time": 2026}}])
    assert is_placed(g, run.model_id)


# ── 3 · the products, from the document and from the RM ──────────────────────

def test_the_bare_mesh_and_the_cameras_are_found_from_the_document():
    run = _build(mode="local", origins=ARBITRARY)
    g = _graph(run)
    roles = sorted(p["role"] for p in model_products(g, run.document_id))
    assert roles == ["cameras", "mesh"]
    assert [p["role"] for p in model_products(g, run.document_id, role="mesh")] == ["mesh"]


def test_the_products_are_found_from_the_rm_too():
    run = _build(mode="absolute", gcp_set=_gcps(), epoch="EP.now")
    g = _graph(run, [{"id": "EP.now", "node_type": "EpochNode", "name": "now",
                      "data": {"start_time": 2026}}])
    assert sorted(p["role"] for p in model_products(g, run.rm_id)) == ["cameras", "mesh"]


# ── 4 · the epoch «stato attuale» ────────────────────────────────────────────

def test_present_state_epoch_uses_the_one_that_covers_the_date():
    g = Graph("g")
    from s3dgraphy.nodes.epoch_node import EpochNode
    g.add_node(EpochNode("EP.old", "Età romana", -100, 400))
    g.add_node(EpochNode("EP.mod", "Oggi", 2020, 2030))
    got = present_state_epoch(g, SHOT)
    assert got["epoch_id"] == "EP.mod" and got["node"] is None


def test_present_state_epoch_is_made_when_none_covers_the_date():
    g = Graph("g")
    from s3dgraphy.nodes.epoch_node import EpochNode
    g.add_node(EpochNode("EP.old", "Età romana", -100, 400))
    got = present_state_epoch(g, SHOT)
    assert got["node"]["node_type"] == "EpochNode"
    assert got["node"]["name"] == "Stato attuale"
    assert got["node"]["data"]["start_time"] == 2026
    assert got["epoch_id"] == got["node"]["id"]


# ── 5 · the promotion, done later by whoever places it ───────────────────────

def _placed(**over):
    origins = {f"{c}_origin": "prior" for c in RegistrationTransformNode.COMPONENTS}
    origins.update(over)
    return RegistrationTransformNode("placed", scale=0.48,
                                     translation=[1.0, 2.0, 0.5], **origins)


def test_promote_turns_the_document_model_into_an_rm_with_the_placement_given():
    landed = _build(mode="local", origins=ARBITRARY)
    g = _graph(landed)
    assert not is_placed(g, landed.model_id)
    run = promote_model_to_rm(g, document_id=landed.document_id,
                              transform=_placed(), author=AUTHOR, at=AT)
    assert run.ok, run.message
    edges = _edges(run)
    assert (landed.document_id, "has_representation_model", run.rm_id) in edges
    assert (run.rm_id, "has_linked_resource", landed.model_id) in edges
    assert (landed.model_id, "has_registration_transform", run.transform_id) in edges
    for unit in ("US42", "US43"):   # MICRO-COL3: no unit → RM
        assert (unit, "has_representation_model", run.rm_id) not in edges
    # no epoch covers 2026 in this room: «stato attuale» is born with the RM
    assert run.epoch_id and (run.epoch_id, "has_representation_model", run.rm_id) in edges
    # the same RM id the landing would have given a placed model
    assert run.rm_id == _build(mode="local", origins={c: "prior" for c in ARBITRARY}).rm_id

    after = _graph(landed, run.delta.nodes, run.delta.edges)
    assert is_placed(after, landed.model_id)


def test_promote_finds_the_model_from_the_document_alone():
    landed = _build(mode="local", origins=ARBITRARY)
    run = promote_model_to_rm(_graph(landed), document_id=landed.document_id,
                              transform=_placed(), author=AUTHOR, epoch="EP.x")
    assert run.ok and run.model_id == landed.model_id


def test_promote_refuses_a_placement_that_does_not_place():
    # MICRO-COL1: this room is not georeferenced, so an ARBITRARY orientation
    # is a local system (admitted, see test_col1_sistema_locale.py); an
    # undeclared one, or an arbitrary levelling, is still refused
    landed = _build(mode="local", origins=ARBITRARY)
    run = promote_model_to_rm(_graph(landed), document_id=landed.document_id,
                              transform=RegistrationTransformNode(
                                  "placed", scale=0.48, scale_origin="prior",
                                  levelling_origin="prior",
                                  position_origin="prior"),
                              author=AUTHOR)
    assert not run.ok and "orientation" in run.message
    run = promote_model_to_rm(_graph(landed), document_id=landed.document_id,
                              transform=_placed(levelling_origin="arbitrary"),
                              author=AUTHOR)
    assert not run.ok and "levelling" in run.message
    run = promote_model_to_rm(_graph(landed), document_id=landed.document_id,
                              transform=None, author=AUTHOR)
    assert not run.ok


def test_promote_refuses_a_document_that_is_not_there():
    landed = _build(mode="local", origins=ARBITRARY)
    run = promote_model_to_rm(_graph(landed), document_id="nope",
                              transform=_placed(), author=AUTHOR)
    assert not run.ok and "nope" in run.message


# ── 6 · the api says it, for EMStudio (PT113) ────────────────────────────────

def test_the_api_offers_the_promotion_and_the_epoch():
    from s3dgraphy import api
    landed = _build(mode="local", origins=ARBITRARY)
    g = _graph(landed)
    out = api.promote_model_to_rm(g, document_id=landed.document_id,
                                  transform=api.registration_transform(
                                      scale=0.5, scale_origin="prior",
                                      levelling_origin="prior",
                                      orientation_origin="prior",
                                      position_origin="prior",
                                      sensors={"scale": "measured_distance"}),
                                  author=AUTHOR)
    assert out["ok"] and out["landing"] == "rm" and out["rm_id"]
    assert api.present_state_epoch(g, "2026-12-23")["created"] is True
    built = api.build_photogrammetry_delta(
        input_resources=PHOTOS, output_model=api.produced_model(DIGEST),
        author=AUTHOR, acquisition="acq.serie", origins=ARBITRARY,
        subjects=["US42"])
    assert built["landing"] == "document" and built["document_id"]


def test_the_epoch_present_state_epoch_makes_is_what_the_landing_takes():
    """The server chooses the epoch with present_state_epoch and hands its
    answer to the landing as it is: the node payload must be taken."""
    chosen = present_state_epoch(Graph("g"), SHOT)
    run = _build(mode="absolute", gcp_set=_gcps(), epoch=chosen["node"])
    assert run.ok, run.message
    assert run.epoch_id == chosen["epoch_id"]
    epoch = next(n for n in run.delta.nodes if n["node_type"] == "EpochNode")
    assert epoch["name"] == "Stato attuale" and epoch["data"]["start_time"] == 2026
