"""MICRO «ritirare una collocazione e tenere l'unità del file» (decisions of
E.D., 25 Dec 2026):

1. a correction of the identity card that brings every component to
   ``arbitrary`` (or to «I don't know») on a model with a measured placement
   in force WITHDRAWS it: a new registration, the last added and so the one in
   force, with who, when and why; the old one stays as provenance, is_placed is
   false again and the card read back says «to be placed»;
2. the unit is on the model's resource (a property of the file), with or
   without a registration; the card reads it back, and still reads the unit a
   dev242 graph kept in the registration's raw values.
"""

from __future__ import annotations

import json
import struct

import pytest

from s3dgraphy import api
from s3dgraphy.contract.connector import validate_delta
from s3dgraphy.geometry.registration import registration_in_force
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.model_card import (DECLARED, FROM_FILE, TO_ASK, ModelCard,
                                  build_model_card_delta, model_card_of,
                                  placement_withdrawn_of, read_model_card)
from s3dgraphy.photogrammetry import is_placed

IMPORTER = "0000-0000-0000-001X"
CORRECTOR = "0000-0000-0000-002X"
AT = "2026-12-25T10:00:00Z"
LATER = "2026-12-25T18:30:00Z"
LATEST = "2026-12-26T09:00:00Z"
DIGEST = "sha256:" + "ab" * 32
COMPONENTS = ("scale", "levelling", "orientation", "position")


def _glb(doc: dict) -> bytes:
    chunk = json.dumps(doc).encode("utf-8")
    chunk += b" " * (-len(chunk) % 4)
    body = struct.pack("<I4s", len(chunk), b"JSON") + chunk
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body


#: a phone LiDAR scan with a compass and a GNSS fix: all four components prior
LIDAR_GLB = _glb({
    "asset": {"version": "2.0", "generator": "Scaniverse 3.2.1",
              "extras": {"author": "Ada Rossi", "captureDate": "2026-12-20",
                         "deviceModel": "iPad Pro", "make": "Apple",
                         "geolocation": {"latitude": 41.89, "longitude": 12.49,
                                         "altitude": 21.5},
                         "trueHeading": 187.5}}})


def _doc(nodes, edges):
    base = [{"id": "US1", "node_type": "US", "name": "US1", "data": {}}]
    return {"header": {"format": "em.json", "version": "1.0"},
            "graphs": {"g": {"graph_id": "g", "name": "g",
                             "nodes": base + nodes, "edges": edges}}}


def _apply(*runs, extra_nodes=(), extra_edges=()):
    """The graph after applying the runs in order, as a tool applies a card:
    a node already there takes the new fields of its data (the resource's
    unit and field_sources on a correction), an edge is added once."""
    nodes, order, edges, seen = {}, [], [], set()
    for n in list(extra_nodes):
        nodes[n["id"]] = json.loads(json.dumps(n))
        order.append(n["id"])
    for run in runs:
        for n in run.delta.nodes:
            if n["id"] in nodes:
                nodes[n["id"]]["data"].update(json.loads(json.dumps(n.get("data") or {})))
            else:
                nodes[n["id"]] = json.loads(json.dumps(n))
                order.append(n["id"])
    for e in list(extra_edges) + [e for run in runs for e in run.delta.edges]:
        key = (e["source"], e["edge_type"], e["target"])
        if key not in seen:
            seen.add(key)
            edges.append(e)
    graph, _ = parse_emjson(_doc([nodes[i] for i in order], edges))
    return graph


def _node(run, node_id):
    return next(n for n in run.delta.nodes if n["id"] == node_id)


def _placed_run():
    card = read_model_card(LIDAR_GLB, "scan.glb")
    card.represents = ["US1"]
    run = build_model_card_delta(card, checksum=DIGEST, author=IMPORTER, at=AT)
    assert run.ok and run.transform_id
    return card, run


def _corrected(card: ModelCard, origin):
    """The same card, every component corrected to ``origin`` (None = «I
    don't know»)."""
    again = ModelCard.from_dict(card.as_dict())
    again.placement = ({c: {"origin": origin} for c in COMPONENTS}
                       if origin else {})
    for c in COMPONENTS:
        again.sources[f"placement.{c}"] = DECLARED if origin else TO_ASK
    return again


# ── 1 · the withdrawal of a placement ────────────────────────────────────────

def test_the_lidar_card_places_the_model_first():
    _, run = _placed_run()
    g = _apply(run)
    assert is_placed(g, run.model_id)
    assert model_card_of(g, run.model_id).placed is True
    assert model_card_of(g, run.model_id).withdrawn is None


def test_correcting_to_arbitrary_withdraws_the_placement_in_force():
    card, run = _placed_run()
    g = _apply(run)
    fix = build_model_card_delta(_corrected(card, "arbitrary"), checksum=DIGEST,
                                 author=CORRECTOR, at=LATER, graph=g,
                                 reason="the compass of the phone was not calibrated")
    assert fix.ok, fix.message
    assert fix.withdrawn_id == run.transform_id
    assert fix.transform_id and fix.transform_id != run.transform_id
    assert any("withdrawn" in w for w in fix.warnings)
    assert validate_delta(fix.delta) == []
    act = _node(fix, fix.transform_id)
    assert act["node_type"] == "registration_transform"
    # who, when, why — the birth stamps and the description
    assert act["data"]["created_by"] == CORRECTOR
    assert act["data"]["created_at"] == LATER
    assert run.transform_id in act["description"]
    assert "the compass of the phone was not calibrated" in act["description"]
    # the origins as said, no sensor, the file's own frame
    for c in COMPONENTS:
        assert act["data"][f"{c}_origin"] == "arbitrary"
        assert not act["data"].get(f"{c}_sensor")
    assert {"source": run.model_id, "target": fix.transform_id,
            "edge_type": "has_registration_transform"}.items() <= next(
        e for e in fix.delta.edges if e["target"] == fix.transform_id).items()

    g2 = _apply(run, fix)
    assert registration_in_force(g2, run.model_id).node_id == fix.transform_id
    assert not is_placed(g2, run.model_id)
    old = g2.find_node_by_id(run.transform_id)            # never edited:
    assert old is not None                                 # provenance
    assert old.data["position_origin"] == "prior"
    assert old.data["created_at"] == AT

    back = model_card_of(g2, run.model_id)
    assert back.placed is False                            # «da collocare»
    assert back.withdrawn == {
        "placement": run.transform_id, "act": fix.transform_id,
        "by": CORRECTOR, "at": LATER, "why": act["description"]}
    assert back.placement == {c: {"origin": "arbitrary"} for c in COMPONENTS}
    assert back.sources["placement.scale"] == DECLARED
    # the raw values of the file are still the file's
    assert back.file_hints["heading"] == 187.5


def test_correcting_to_i_dont_know_withdraws_it_too_and_reads_to_ask():
    card, run = _placed_run()
    g = _apply(run)
    fix = build_model_card_delta(_corrected(card, None), checksum=DIGEST,
                                 author=CORRECTOR, at=LATER, graph=g)
    assert fix.ok and fix.withdrawn_id == run.transform_id
    act = _node(fix, fix.transform_id)
    for c in COMPONENTS:
        assert not act["data"].get(f"{c}_origin")
    assert "nothing is measured" in act["description"]     # the default why
    g2 = _apply(run, fix)
    back = model_card_of(g2, run.model_id)
    assert back.placed is False
    assert back.placement == {}
    assert all(back.sources[f"placement.{c}"] == TO_ASK for c in COMPONENTS)
    assert back.withdrawn["placement"] == run.transform_id
    assert placement_withdrawn_of(g2, run.model_id) == back.withdrawn
    assert api.placement_withdrawn_of(g2, run.model_id) == back.withdrawn


def test_a_withdrawal_is_written_once():
    card, run = _placed_run()
    g2 = _apply(run, build_model_card_delta(
        _corrected(card, "arbitrary"), checksum=DIGEST, author=CORRECTOR,
        at=LATER, graph=_apply(run)))
    again = build_model_card_delta(_corrected(card, "arbitrary"), checksum=DIGEST,
                                   author=CORRECTOR, at=LATEST, graph=g2)
    assert again.ok and again.transform_id is None and again.withdrawn_id is None
    assert any("measures nothing already" in w for w in again.warnings)


def test_without_the_graph_nothing_is_withdrawn_and_the_card_says_so():
    card, _ = _placed_run()
    fix = build_model_card_delta(_corrected(card, "arbitrary"), checksum=DIGEST,
                                 author=CORRECTOR, at=LATER)
    assert fix.ok and fix.transform_id is None and fix.withdrawn_id is None
    assert any("without the graph" in w for w in fix.warnings)


def test_a_new_model_with_nothing_measured_still_writes_no_registration():
    card = read_model_card(LIDAR_GLB, "scan.glb")
    card = _corrected(card, "arbitrary")
    g = _apply(extra_nodes=())
    run = build_model_card_delta(card, checksum=DIGEST, author=IMPORTER, at=AT, graph=g)
    assert run.ok and run.transform_id is None and run.withdrawn_id is None


def test_a_withdrawal_not_later_than_the_placement_is_refused():
    card, run = _placed_run()
    fix = build_model_card_delta(_corrected(card, "arbitrary"), checksum=DIGEST,
                                 author=CORRECTOR, at="2026-12-24T00:00:00Z",
                                 graph=_apply(run))
    assert not fix.ok and "not later" in fix.message


def test_a_withdrawal_with_no_instant_is_stamped_now():
    card, run = _placed_run()
    fix = build_model_card_delta(_corrected(card, "arbitrary"), checksum=DIGEST,
                                 author=CORRECTOR, graph=_apply(run))
    assert fix.ok
    stamp = _node(fix, fix.transform_id)["data"]["created_at"]
    assert stamp and stamp > AT
    assert registration_in_force(_apply(run, fix), run.model_id).node_id == fix.transform_id


def test_placing_again_as_before_is_a_new_act_in_force():
    card, run = _placed_run()
    fix = build_model_card_delta(_corrected(card, "arbitrary"), checksum=DIGEST,
                                 author=CORRECTOR, at=LATER, graph=_apply(run))
    g2 = _apply(run, fix)
    again = build_model_card_delta(card, checksum=DIGEST, author=CORRECTOR,
                                   at=LATEST, graph=g2)
    assert again.ok and again.withdrawn_id is None
    # the same origins as the withdrawn one, but not its node: that one keeps
    # its old birth stamp and could not be in force again
    assert again.transform_id not in (run.transform_id, fix.transform_id)
    g3 = _apply(run, fix, again)
    assert registration_in_force(g3, run.model_id).node_id == again.transform_id
    assert is_placed(g3, run.model_id)
    assert model_card_of(g3, run.model_id).withdrawn is None


def test_a_measured_correction_withdraws_nothing():
    card, run = _placed_run()
    fixed = ModelCard.from_dict(card.as_dict())
    fixed.placement["position"] = {"origin": "arbitrary"}
    fix = build_model_card_delta(fixed, checksum=DIGEST, author=CORRECTOR,
                                 at=LATER, graph=_apply(run))
    assert fix.ok and fix.withdrawn_id is None and fix.transform_id
    g2 = _apply(run, fix)
    assert not is_placed(g2, run.model_id)                 # a component arbitrary
    assert model_card_of(g2, run.model_id).withdrawn is None  # but measured: not withdrawn


def test_the_withdrawal_goes_to_rdf_and_comes_back():
    card, run = _placed_run()
    fix = build_model_card_delta(_corrected(card, "arbitrary"), checksum=DIGEST,
                                 author=CORRECTOR, at=LATER, graph=_apply(run),
                                 reason="wrong north")
    back = _reimport(_ttl(_apply(run, fix)))
    assert registration_in_force(back, run.model_id).node_id == fix.transform_id
    assert not is_placed(back, run.model_id)
    w = placement_withdrawn_of(back, run.model_id)
    assert w["placement"] == run.transform_id and w["act"] == fix.transform_id
    assert "wrong north" in (w["why"] or "")


# ── 2 · the unit on the model's resource ─────────────────────────────────────

def test_the_unit_is_declared_on_the_resource():
    from importlib import resources
    path = resources.files("s3dgraphy") / "JSON_config" / "s3Dgraphy_node_datamodel.json"
    dm = json.loads(path.read_text(encoding="utf-8"))
    prop = dm["reference_nodes"]["ResourceNode"]["properties"]["unit"]
    assert prop["em_json"] == "data.unit"
    assert prop["rdf"] == "em:coordinateUnit"
    ttl = (resources.files("s3dgraphy") / "JSON_config" / "em.ttl").read_text(encoding="utf-8")
    assert "em:coordinateUnit\n    a owl:DatatypeProperty" in ttl
    note = dm["georeferencing_nodes"]["RegistrationTransformNode"]["properties"]["raw_values"]["note"]
    assert "1.6.91" in note


def test_the_unit_goes_on_the_resource_not_on_the_registration():
    card, run = _placed_run()
    model = _node(run, run.model_id)
    assert model["data"]["unit"] == "m"
    assert model["data"]["field_sources"]["unit"] == FROM_FILE
    t = _node(run, run.transform_id)
    assert "unit" not in t["data"]["raw_values"]
    assert "unit" not in t["data"]["field_sources"]


def test_the_unit_stays_with_no_registration():
    run = build_model_card_delta({"method": "existing", "made_by": "Dino Verdi",
                                  "unit": "cm"}, checksum=DIGEST, author=IMPORTER, at=AT)
    assert run.transform_id is None
    assert _node(run, run.model_id)["data"]["unit"] == "cm"
    back = model_card_of(_apply(run), run.model_id)
    assert back.unit == "cm" and back.sources["unit"] == DECLARED
    assert back.placed is False


def test_the_unit_stays_after_a_withdrawal():
    card, run = _placed_run()
    fix = build_model_card_delta(_corrected(card, "arbitrary"), checksum=DIGEST,
                                 author=CORRECTOR, at=LATER, graph=_apply(run))
    back = model_card_of(_apply(run, fix), run.model_id)
    assert back.unit == "m" and back.sources["unit"] == FROM_FILE


def _dev242(run):
    """The run as dev242 wrote it: the unit in the registration's raw values
    and its source in the registration's field_sources, none on the resource."""
    nodes = json.loads(json.dumps(run.delta.nodes))
    for n in nodes:
        d = n.get("data") or {}
        if n["id"] == run.model_id:
            d.pop("unit", None)
            (d.get("field_sources") or {}).pop("unit", None)
        if n["id"] == run.transform_id:
            d["raw_values"] = {"unit": "m", **(d.get("raw_values") or {})}
            d["field_sources"] = {**(d.get("field_sources") or {}), "unit": FROM_FILE}
    return nodes


def test_a_dev242_graph_still_reads_its_unit_from_the_registration():
    _, run = _placed_run()
    g, _ = parse_emjson(_doc(_dev242(run), run.delta.edges))
    back = model_card_of(g, run.model_id)
    assert back.unit == "m" and back.sources["unit"] == FROM_FILE


def test_a_dev242_graph_withdrawn_keeps_reading_the_old_unit():
    card, run = _placed_run()
    old = _dev242(run)
    g, _ = parse_emjson(_doc(old, run.delta.edges))
    nounit = _corrected(card, "arbitrary")
    nounit.unit = None
    nounit.sources["unit"] = TO_ASK
    fix = build_model_card_delta(nounit, checksum=DIGEST, author=CORRECTOR,
                                 at=LATER, graph=g)
    assert fix.withdrawn_id == run.transform_id
    g2 = _apply(fix, extra_nodes=[n for n in old if n["id"] != "US1"],
                extra_edges=run.delta.edges)
    back = model_card_of(g2, run.model_id)
    assert back.placed is False and back.withdrawn["placement"] == run.transform_id
    assert back.unit == "m" and back.sources["unit"] == FROM_FILE


def test_the_unit_goes_to_rdf_and_comes_back():
    run = build_model_card_delta({"method": "existing", "unit": "mm"},
                                 checksum=DIGEST, author=IMPORTER, at=AT)
    ttl = _ttl(_apply(run))
    assert "coordinateUnit" in ttl
    back = _reimport(ttl)
    assert back.find_node_by_id(run.model_id).data["unit"] == "mm"


def _ttl(graph) -> str:
    import os
    import tempfile
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "g.ttl")
        RDFExporter(path, format="turtle").export_single_graph(graph)
        return open(path, encoding="utf-8").read()


def _reimport(ttl):
    import os
    import tempfile
    from s3dgraphy.importer.rdf_importer import RDFImporter
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "g.ttl")
        open(path, "w", encoding="utf-8").write(ttl)
        importer = RDFImporter()
        graphs = importer.parse(path)
    assert len(graphs) == 1, importer.warnings
    return graphs[0]
