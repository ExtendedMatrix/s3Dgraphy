"""MICRO «la carta d'identità del modello» (E.D., 25 Dec 2026).

A 3D model made with another tool enters with an identity card — who made it,
when, with what (device, app, software and version), what it represents, the
four components of its placement — read from the file where possible
(:func:`read_model_card`), turned into DTC (:func:`build_model_card_delta`)
and read back from the graph (:func:`model_card_of`). Synthetic glb, ply and
usdz files, built here.
"""

from __future__ import annotations

import json
import struct
import zipfile
from io import BytesIO

from s3dgraphy import api
from s3dgraphy.contract.connector import validate_delta
from s3dgraphy.edges.connection_resolver import connection_allowed_by_type
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.model_card import (FIELDS, FROM_FILE, FROM_GRAPH, TO_ASK,
                                  ModelCard, build_model_card_delta,
                                  model_card_of, read_model_card)
from s3dgraphy.photogrammetry import (ProducedModel, build_photogrammetry_delta,
                                      is_metric, is_placed)

AUTHOR = "0000-0000-0000-001X"
AT = "2026-12-25T10:00:00Z"
DIGEST = "sha256:" + "ab" * 32


# ── the three formats, synthetic ─────────────────────────────────────────────

def _glb(doc: dict) -> bytes:
    chunk = json.dumps(doc).encode("utf-8")
    chunk += b" " * (-len(chunk) % 4)
    body = struct.pack("<I4s", len(chunk), b"JSON") + chunk
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body


def _ply(comments) -> bytes:
    head = ["ply", "format ascii 1.0", *comments, "element vertex 1",
            "property float x", "property float y", "property float z",
            "end_header", "0 0 0"]
    return ("\n".join(head) + "\n").encode("latin-1")


def _usdz(usda: str) -> bytes:
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        z.writestr("scan.usda", usda)
    return buf.getvalue()


LIDAR_GLB = _glb({
    "asset": {"version": "2.0", "generator": "Scaniverse 3.2.1",
              "extras": {"author": "Ada Rossi", "captureDate": "2026-12-20",
                         "deviceModel": "iPad Pro", "make": "Apple",
                         "geolocation": {"latitude": 41.89, "longitude": 12.49},
                         "trueHeading": 187.5}},
    "scenes": [{"nodes": []}]})


# ── 1 · what the file says ───────────────────────────────────────────────────

def test_a_lidar_glb_says_who_when_with_what_and_where():
    card = read_model_card(LIDAR_GLB, "scan.glb")
    assert card.format == "glb"
    assert card.made_by == {"name": "Ada Rossi"}
    assert card.date == "2026-12-20"
    assert card.device == {"make": "Apple", "model": "iPad Pro"}
    assert card.app == {"name": "Scaniverse", "version": "3.2.1"}
    assert card.unit == "m"
    assert card.method == "lidar"
    assert card.file_hints == {"heading": 187.5, "latitude": 41.89, "longitude": 12.49}
    # LiDAR: in scale and levelled; the heading and the GNSS improve the rest
    assert card.placement == {
        "scale": {"origin": "prior", "sensor": "lidar"},
        "levelling": {"origin": "prior", "sensor": "imu_gravity"},
        "orientation": {"origin": "prior", "sensor": "compass"},
        "position": {"origin": "prior", "sensor": "gnss"}}
    assert set(card.sources) == set(FIELDS)
    assert card.sources["made_by"] == FROM_FILE
    assert card.sources["software"] == TO_ASK
    assert card.sources["represents"] == TO_ASK
    assert card.to_ask() == ["software", "represents"]


def test_a_bare_glb_leaves_everything_to_ask_but_the_unit():
    card = read_model_card(_glb({"asset": {"version": "2.0"}}), "x.glb")
    assert card.unit == "m"
    assert card.method is None and card.placement == {}
    assert card.sources["unit"] == FROM_FILE
    assert all(card.sources[f] == TO_ASK for f in FIELDS if f != "unit")


def test_a_ply_header_is_read_from_its_comments():
    raw = _ply(["comment Created by Polycam 4.0", "comment author Bruno Neri",
                "comment date 2026-11-02", "comment heading 90",
                "comment unit m"])
    card = read_model_card(raw, "scan.ply")
    assert card.format == "ply"
    assert card.app == {"name": "Polycam", "version": "4.0"}
    assert card.made_by == {"name": "Bruno Neri"}
    assert card.date == "2026-11-02"
    assert card.unit == "m"
    assert card.method == "lidar"
    assert card.placement["orientation"] == {"origin": "prior", "sensor": "compass"}
    assert card.placement["position"] == {"origin": "arbitrary"}
    assert card.sources["placement.position"] == FROM_FILE


def test_a_usdz_text_layer_gives_its_unit_creator_and_custom_data():
    usda = ('#usda 1.0\n(\n    metersPerUnit = 0.01\n    upAxis = "Y"\n'
            '    customLayerData = {\n        string creator = "3d Scanner App 2.1"\n'
            '        string author = "Carla Bianchi"\n'
            '        double latitude = 45.1\n        double longitude = 9.2\n    }\n)\n')
    card = read_model_card(_usdz(usda), "room.usdz")
    assert card.format == "usdz"
    assert card.unit == "cm"
    assert card.app == {"name": "3d Scanner App", "version": "2.1"}
    assert card.made_by == {"name": "Carla Bianchi"}
    assert card.method == "lidar"
    assert card.placement["position"] == {"origin": "prior", "sensor": "gnss"}


def test_bytes_that_are_no_model_give_an_empty_card():
    card = read_model_card(b"not a model at all", "x.bin")
    assert card.format is None
    assert card.to_ask() == list(FIELDS)
    # a zip that does not say usdz is not read as one
    assert read_model_card(_usdz("#usda 1.0\n"), "x.zip").format is None


# ── 2 · the card into the graph ──────────────────────────────────────────────

def _room(run, extra=()):
    nodes = [{"id": u, "node_type": "US", "name": u, "data": {}} for u in ("US1", "US2")]
    nodes += list(extra) + list(run.delta.nodes)
    doc = {"header": {"format": "em.json", "version": "1.0"},
           "graphs": {"g": {"graph_id": "g", "name": "g", "nodes": nodes,
                            "edges": list(run.delta.edges)}}}
    graph, _ = parse_emjson(doc)
    return graph


def _types(run):
    return {n["id"]: n["node_type"] for n in run.delta.nodes}


def test_a_lidar_card_becomes_resource_capture_device_maker_placement_units():
    card = read_model_card(LIDAR_GLB, "scan.glb")
    card.represents = ["US1", "US2"]
    run = build_model_card_delta(card, checksum=DIGEST, filename="scan.glb",
                                 author=AUTHOR, at=AT)
    assert run.ok, run.message
    types = _types(run)
    assert types[run.model_id] == "resource"
    assert types[run.acquisition_id] == "dtc_acquisition"
    assert types[run.device_id] == "dtc_device"
    assert types[run.author_id] == "author"
    assert types[run.transform_id] == "registration_transform"
    assert run.process_id is None          # the app scanned: no processing said
    acq = next(n for n in run.delta.nodes if n["id"] == run.acquisition_id)
    assert acq["data"]["dtc_kind"] == "laserscanner"
    assert acq["data"]["date"] == "2026-12-20"
    assert acq["data"]["software"] == [{"name": "Scaniverse", "version": "3.2.1"}]
    dev = next(n for n in run.delta.nodes if n["id"] == run.device_id)
    assert dev["data"]["dtc_kind"] == "scanner"
    edges = {(e["source"], e["edge_type"], e["target"]) for e in run.delta.edges}
    assert (run.acquisition_id, "dtc_had_output", run.model_id) in edges
    assert (run.acquisition_id, "dtc_happened_on_device", run.device_id) in edges
    assert (run.acquisition_id, "has_author", run.author_id) in edges
    assert (run.model_id, "has_registration_transform", run.transform_id) in edges
    assert ("US1", "has_linked_resource", run.model_id) in edges
    assert ("US2", "has_linked_resource", run.model_id) in edges
    # the model id is the photogrammetric delta's: the same bytes, one node
    assert run.model_id == ProducedModel(checksum=DIGEST).identifier()


def test_every_edge_the_card_writes_is_in_the_connections_datamodel():
    card = ModelCard.from_dict({
        "made_by": "Ada Rossi", "date": "2026-12-20", "method": "photogrammetry",
        "device": {"make": "Nikon", "model": "D850"},
        "software": {"name": "ReconstructionTool", "version": "2.1"},
        "represents": ["US1"],
        "placement": {"scale": {"origin": "prior", "sensor": "measured_distance"}}})
    run = build_model_card_delta(card, checksum=DIGEST, author=AUTHOR, at=AT)
    assert run.ok, run.message
    assert validate_delta(run.delta) == []
    types = {**_types(run), "US1": "US"}
    for e in run.delta.edges:
        assert connection_allowed_by_type(types[e["source"]], types[e["target"]],
                                          e["edge_type"]), e


def test_photogrammetry_has_the_photo_capture_as_input_of_the_process():
    card = {"method": "photogrammetry", "made_by": {"name": "Ada Rossi"},
            "date": "2026-10-01", "device": {"make": "Nikon", "model": "D850"},
            "software": {"name": "ReconstructionTool", "version": "2.1"}}
    run = build_model_card_delta(card, checksum=DIGEST, author=AUTHOR, at=AT)
    proc = next(n for n in run.delta.nodes if n["id"] == run.process_id)
    acq = next(n for n in run.delta.nodes if n["id"] == run.acquisition_id)
    assert proc["data"]["dtc_kind"] == "photogrammetry"
    assert proc["data"]["software"] == [{"name": "ReconstructionTool", "version": "2.1"}]
    assert acq["data"]["dtc_kind"] == "photo"
    edges = {(e["source"], e["edge_type"], e["target"]) for e in run.delta.edges}
    assert (run.process_id, "dtc_had_input", run.acquisition_id) in edges
    assert (run.process_id, "dtc_had_output", run.model_id) in edges
    assert (run.acquisition_id, "dtc_had_output", run.model_id) not in edges
    dev = next(n for n in run.delta.nodes if n["id"] == run.device_id)
    assert dev["data"]["dtc_kind"] == "camera"
    # the maker is the author of both steps
    assert (run.acquisition_id, "has_author", run.author_id) in edges
    assert (run.process_id, "has_author", run.author_id) in edges
    # no component declared → no transform
    assert run.transform_id is None
    assert not any(e["edge_type"] == "has_registration_transform" for e in run.delta.edges)


def test_an_existing_model_has_one_process_with_the_maker_and_the_date():
    run = build_model_card_delta({"method": "existing", "made_by": "Dino Verdi",
                                  "date": "2019"}, checksum=DIGEST, author=AUTHOR)
    assert run.acquisition_id is None and run.process_id
    proc = next(n for n in run.delta.nodes if n["id"] == run.process_id)
    assert proc["data"]["date"] == "2019"
    assert "dtc_kind" not in proc["data"]       # not stated, not invented


def test_a_card_with_nothing_but_the_file_writes_only_the_resource():
    run = build_model_card_delta(ModelCard(), checksum=DIGEST, author=AUTHOR)
    assert run.ok
    assert [n["node_type"] for n in run.delta.nodes] == ["resource"]
    assert run.delta.edges == []


def test_an_arbitrary_component_alone_writes_no_registration():
    # MICRO «cinque ritocchi» (E.D. 25 Dec 2026), point 5: nothing measured,
    # no registration — as the photogrammetric landing (was: written)
    run = build_model_card_delta({"placement": {"position": {"origin": "arbitrary"}}},
                                 checksum=DIGEST, author=AUTHOR)
    assert run.ok and run.transform_id is None
    assert any("nothing is measured" in w for w in run.warnings)


def test_the_refusals():
    assert not build_model_card_delta({}, checksum="").ok
    assert "method" in build_model_card_delta({"method": "laser"}, checksum=DIGEST).message
    assert not build_model_card_delta({"placement": {"tilt": {"origin": "prior"}}},
                                      checksum=DIGEST).ok
    assert not build_model_card_delta({"placement": {"scale": {"origin": "measured"}}},
                                      checksum=DIGEST).ok
    no = build_model_card_delta({"placement": {"scale": {"origin": "control"}}},
                                checksum=DIGEST)
    assert not no.ok and "control" in no.message
    # a sensor on a component that is not a prior: the node's own rule
    assert not build_model_card_delta(
        {"placement": {"scale": {"origin": "arbitrary", "sensor": "lidar"}}},
        checksum=DIGEST).ok
    assert not build_model_card_delta(
        {"placement": {"scale": {"origin": "prior", "sensor": "tape"}}},
        checksum=DIGEST).ok
    graph = _room(build_model_card_delta({}, checksum=DIGEST))
    assert not build_model_card_delta({"represents": ["US9"]}, checksum=DIGEST,
                                      graph=graph).ok


def test_a_known_maker_is_the_graph_s_own_author():
    existing = {"id": "auth.ada", "node_type": "author", "name": "Ada Rossi",
                "data": {"orcid": "0000-0002-1825-0097"}}
    graph = _room(build_model_card_delta({}, checksum=DIGEST), extra=[existing])
    run = build_model_card_delta(
        {"method": "lidar", "made_by": {"name": "A. Rossi",
                                        "orcid": "https://orcid.org/0000-0002-1825-0097"}},
        checksum="sha256:" + "cd" * 32, graph=graph)
    assert run.author_id == "auth.ada"
    assert "auth.ada" not in _types(run)


def test_the_same_card_twice_is_the_same_delta():
    card = read_model_card(LIDAR_GLB, "scan.glb")
    a = build_model_card_delta(card, checksum=DIGEST, author=AUTHOR, at=AT)
    b = build_model_card_delta(card, checksum=DIGEST, author=AUTHOR, at=AT)
    assert a.delta.as_dict() == b.delta.as_dict()


# ── 3 · the card, read back ──────────────────────────────────────────────────

def test_the_card_comes_back_from_the_graph():
    card = read_model_card(LIDAR_GLB, "scan.glb")
    card.represents = ["US1"]
    run = build_model_card_delta(card, checksum=DIGEST, filename="scan.glb",
                                 author=AUTHOR, at=AT)
    graph = _room(run)
    back = model_card_of(graph, run.model_id)
    assert back.made_by == {"name": "Ada Rossi"}
    assert back.date == "2026-12-20"
    assert back.method == "lidar"
    assert back.device == {"make": "Apple", "model": "iPad Pro"}
    assert back.app == {"name": "Scaniverse", "version": "3.2.1"}
    assert back.software is None
    assert back.represents == ["US1"]
    assert back.placement == card.placement
    assert back.format == "glb"
    # MICRO «cinque ritocchi»: the graph keeps where each field came from and
    # the unit (was: graph, and the unit to ask)
    assert back.sources["made_by"] == FROM_FILE
    assert back.sources["software"] == TO_ASK
    assert back.unit == "m" and back.sources["unit"] == FROM_FILE
    assert is_placed(graph, run.model_id) and is_metric(graph, run.model_id)
    # the api doors are the same functions
    assert api.model_card_of(graph, run.model_id).as_dict() == back.as_dict()
    assert api.read_model_card(LIDAR_GLB, "scan.glb").as_dict() == \
        read_model_card(LIDAR_GLB, "scan.glb").as_dict()
    assert api.build_model_card_delta(card, checksum=DIGEST, filename="scan.glb",
                                      author=AUTHOR, at=AT).delta.as_dict() == run.delta.as_dict()


def test_a_photogrammetry_card_comes_back_with_its_software():
    run = build_model_card_delta(
        {"method": "photogrammetry", "made_by": {"name": "Ada Rossi",
                                                 "orcid": "0000-0002-1825-0097"},
         "date": "2026-10-01", "software": {"name": "ReconstructionTool", "version": "2.1"},
         "represents": ["US2"]}, checksum=DIGEST, author=AUTHOR, at=AT)
    back = model_card_of(_room(run), run.model_id)
    assert back.method == "photogrammetry"
    assert back.software == {"name": "ReconstructionTool", "version": "2.1"}
    assert back.made_by == {"name": "Ada Rossi", "orcid": "0000-0002-1825-0097"}
    assert back.date == "2026-10-01"
    assert back.placement == {}


def test_a_model_of_the_photogrammetric_landing_has_a_card_too():
    run = build_photogrammetry_delta(
        input_resources=["photo.1", "photo.2", "photo.3"],
        output_model=ProducedModel(checksum=DIGEST, media_type="model/gltf-binary"),
        author=AUTHOR, at=AT, subjects=["US1"], acquired="2026-12-01",
        tool={"name": "engine", "version": "3.5"},
        origins={"scale": "prior"}, sensors={"scale": "lidar"})
    nodes = [{"id": p, "node_type": "resource", "name": p, "data": {}}
             for p in ("photo.1", "photo.2", "photo.3")]
    nodes += [{"id": "US1", "node_type": "US", "name": "US1", "data": {}}]
    nodes += list(run.delta.nodes) + [run.delta.process]
    doc = {"header": {"format": "em.json", "version": "1.0"},
           "graphs": {"g": {"graph_id": "g", "name": "g", "nodes": nodes,
                            "edges": list(run.delta.edges)}}}
    graph, _ = parse_emjson(doc)
    back = model_card_of(graph, run.model_id)
    assert back.method == "photogrammetry"
    assert back.software == {"name": "engine", "version": "3.5"}
    assert back.represents == ["US1"]         # through the campaign document
    assert back.placement == {"scale": {"origin": "prior", "sensor": "lidar"}}
    assert back.format == "glb"


def test_no_card_for_a_node_that_is_not_there():
    assert model_card_of(_room(build_model_card_delta({}, checksum=DIGEST)), "nope") is None
