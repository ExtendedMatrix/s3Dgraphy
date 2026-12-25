"""MICRO «la collocazione in vigore, chi colloca, i tre livelli di luogo»
(E.D., 25 Dec 2026, 08:31).

1. A model may carry several placements (``RegistrationTransformNode``):
   placing it again adds a new one, the old stay as provenance. Only the one
   IN FORCE — the LAST ADDED, the one ``registration_of`` reads — says whether
   the model is metric (``is_metric``) and placed (``is_placed``). «Last
   added» is read from the graph: the latest birth stamp (``created_at``),
   then the order of the file.
3. Who placed it and when are the birth stamps every Node carries
   (``created_by`` em:createdBy, ``created_at`` prov:generatedAtTime): the
   photogrammetry delta writes them on the transform, and RDF carries them.
"""

from __future__ import annotations

import json
from pathlib import Path

import s3dgraphy
from s3dgraphy import api
from s3dgraphy.geometry.registration import (registration_in_force,
                                             registration_of)
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.georeferencing_node import RegistrationTransformNode
from s3dgraphy.nodes.resource_node import ResourceNode
from s3dgraphy.photogrammetry import (ProducedModel, build_photogrammetry_delta,
                                      is_metric, is_placed)

CONFIG = Path(s3dgraphy.__file__).parent / "JSON_config"
AUTHOR = "0000-0000-0000-001X"
DIGEST = "sha256:" + "cd" * 32

FOUR_CONTROL = dict(scale_origin="control", levelling_origin="control",
                    orientation_origin="control", position_origin="control")


def _model(*transforms: RegistrationTransformNode, model: str = "res.model") -> Graph:
    """A model with its placements, the edges in the order given."""
    g = Graph("g")
    g.add_node(ResourceNode(node_id=model, name="model", url="asset/x"))
    for t in transforms:
        g.add_node(t)
        g.add_edge(f"{model}__{t.node_id}", model, t.node_id, "has_registration_transform")
    return g


def _rt(node_id: str, at=None, **kwargs) -> RegistrationTransformNode:
    t = RegistrationTransformNode(node_id, **kwargs)
    if at is not None:
        t.data["created_at"] = at
    return t


# ── 1 · the placement in force ───────────────────────────────────────────────

def test_a_scale_nobody_knows_after_a_measured_one_is_not_metric():
    """The case of the MICRO, red before: control first, then «not known»."""
    g = _model(_rt("rt.1", scale_origin="control"),
               _rt("rt.2", scale_origin="arbitrary"))
    assert is_metric(g, "res.model") is False
    assert api.is_metric(g, "res.model") is False


def test_an_undeclared_scale_after_a_measured_one_is_not_metric_either():
    g = _model(_rt("rt.1", scale_origin="control"), _rt("rt.2"))
    assert is_metric(g, "res.model") is False


def test_a_measured_scale_after_an_arbitrary_one_is_metric():
    g = _model(_rt("rt.1", scale_origin="arbitrary"), _rt("rt.2", scale_origin="prior"))
    assert is_metric(g, "res.model") is True


def test_placed_is_read_on_the_placement_in_force():
    placed = _rt("rt.gcp", **FOUR_CONTROL)
    by_hand = _rt("rt.hand", scale_origin="control")     # the other three unsaid
    assert is_placed(_model(placed), "res.model") is True
    assert is_placed(_model(placed, by_hand), "res.model") is False
    assert api.is_placed(_model(placed, by_hand), "res.model") is False
    # going back to the control placement = a NEW transform, last added
    again = _rt("rt.again", **FOUR_CONTROL)
    assert is_placed(_model(placed, by_hand, again), "res.model") is True


def test_in_force_is_the_one_registration_of_reads():
    a, b = _rt("rt.1", scale_origin="control"), _rt("rt.2", scale_origin="arbitrary")
    g = _model(a, b)
    node, where = registration_of(g, "res.model")
    assert node is b and where == "res.model"
    assert registration_in_force(g, "res.model") is b


def test_the_birth_stamp_wins_over_the_order_of_the_edges():
    """An em.json whose edges were reordered (or an RDF round trip, which
    keeps no order) still says which placement came last."""
    newer = _rt("rt.newer", at="2026-12-25T08:31:00Z", scale_origin="arbitrary")
    older = _rt("rt.older", at="2026-12-24T19:00:00+01:00", scale_origin="control")
    g = _model(newer, older)                              # the older listed last
    assert registration_in_force(g, "res.model") is newer
    assert registration_of(g, "res.model")[0] is newer
    assert is_metric(g, "res.model") is False


def test_stamps_in_different_zones_are_compared_as_instants():
    # 09:00+01:00 is 08:00Z: earlier than 08:30Z
    a = _rt("rt.a", at="2026-12-25T08:30:00Z", scale_origin="prior")
    b = _rt("rt.b", at="2026-12-25T09:00:00+01:00", scale_origin="arbitrary")
    assert registration_in_force(_model(a, b), "res.model") is a


def test_equal_stamps_and_no_stamps_fall_back_to_the_order_of_the_file():
    t = "2026-12-25T08:31:00Z"
    a, b = _rt("rt.a", at=t), _rt("rt.b", at=t)
    assert registration_in_force(_model(a, b), "res.model") is b
    assert registration_in_force(_model(b, a), "res.model") is a
    c, d = _rt("rt.c"), _rt("rt.d")
    assert registration_in_force(_model(c, d), "res.model") is d


def test_a_stamped_placement_beats_an_unstamped_one():
    stamped = _rt("rt.s", at="2026-12-25T08:31:00Z", scale_origin="control")
    bare = _rt("rt.bare", scale_origin="arbitrary")
    assert registration_in_force(_model(stamped, bare), "res.model") is stamped
    assert registration_in_force(_model(bare, stamped), "res.model") is stamped


def test_a_stamp_that_is_not_an_instant_counts_as_none():
    odd = _rt("rt.odd", at="yesterday", scale_origin="arbitrary")
    good = _rt("rt.good", at="2026-12-20T10:00:00Z", scale_origin="prior")
    assert registration_in_force(_model(good, odd), "res.model") is good


def test_no_placement_reads_nothing():
    g = _model()
    assert registration_in_force(g, "res.model") is None
    assert is_metric(g, "res.model") is False and is_placed(g, "res.model") is False


def test_the_library_declares_and_does_not_watch():
    # no warning anywhere: two placements that disagree are history, not an error
    run = build_photogrammetry_delta(
        input_resources=["res.IMG_0001.JPG"], author=AUTHOR,
        output_model=ProducedModel(checksum=DIGEST, url=f"asset/{DIGEST}",
                                   media_type="model/gltf-binary"),
        scale_origin="arbitrary")
    assert not any("force" in w or "vigore" in w for w in run.warnings)


def test_the_datamodel_says_it():
    raw = json.loads((CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    rt = raw["georeferencing_nodes"]["RegistrationTransformNode"]
    assert "IN FORCE" in rt["description"] and "LAST ADDED" in rt["description"]
    assert "created_by" in rt["description"] and "created_at" in rt["description"]


# ── 3 · who placed it, and when ──────────────────────────────────────────────

def test_who_and_when_are_the_birth_stamps_the_delta_writes(tmp_path):
    import rdflib
    from rdflib.namespace import PROV
    from s3dgraphy.exporter.rdf_exporter import EM, RDFExporter
    from s3dgraphy.importer.emjson_importer import _instantiate

    at = "2026-12-25T08:31:00+00:00"
    run = build_photogrammetry_delta(
        input_resources=["res.IMG_0001.JPG"], author=AUTHOR, at=at,
        output_model=ProducedModel(checksum=DIGEST, url=f"asset/{DIGEST}",
                                   media_type="model/gltf-binary"),
        scale_origin="prior")
    assert run.ok, run.message
    payload = next(n for n in run.delta.nodes if n["id"] == run.transform_id)
    assert payload["data"]["created_by"] == AUTHOR
    assert payload["data"]["created_at"] == at
    # the stamps are Node's, not fields of the transform
    raw = json.loads((CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    props = raw["georeferencing_nodes"]["RegistrationTransformNode"]["properties"]
    assert "created_by" not in props and "created_at" not in props

    warnings: list = []
    g = Graph("g")
    g.add_node(_instantiate(payload["node_type"], payload, warnings))
    path = RDFExporter(str(tmp_path / "g.ttl"), format="turtle").export_single_graph(g)
    store = rdflib.Graph().parse(path, format="turtle")
    iri = next(s for s in store.subjects(EM.scaleOrigin, None))
    assert str(store.value(iri, EM.createdBy)).endswith(AUTHOR)
    assert str(store.value(iri, PROV.generatedAtTime)) == at
