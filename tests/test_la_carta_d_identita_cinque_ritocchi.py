"""MICRO «la carta d'identità del modello, cinque ritocchi» (decisions of
E.D., 25 Dec 2026), one test group per point:

1. the date is declared on every DTC step, and acquired_of and the card read it;
2. the raw values (unit, compass, GPS) stay in the graph, on the registration;
3. where each field came from (file / declared) is in the graph and comes back;
4. a phone's LiDAR stays a device.scanner;
5. no registration when nothing is measured.
"""

from __future__ import annotations

import json
import struct

from rdflib import Graph as RDFGraph

from s3dgraphy.attribution import acquired_of, acquisition_dates
from s3dgraphy.contract.connector import validate_delta
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.model_card import (DECLARED, FROM_FILE, FROM_GRAPH, TO_ASK,
                                  ModelCard, build_model_card_delta,
                                  model_card_of, read_model_card)

AUTHOR = "0000-0000-0000-001X"
AT = "2026-12-25T10:00:00Z"
DIGEST = "sha256:" + "ef" * 32


def _glb(doc: dict) -> bytes:
    chunk = json.dumps(doc).encode("utf-8")
    chunk += b" " * (-len(chunk) % 4)
    body = struct.pack("<I4s", len(chunk), b"JSON") + chunk
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body


LIDAR_GLB = _glb({
    "asset": {"version": "2.0", "generator": "Scaniverse 3.2.1",
              "extras": {"author": "Ada Rossi", "captureDate": "2026-12-20",
                         "deviceModel": "iPad Pro", "make": "Apple",
                         "geolocation": {"latitude": 41.89, "longitude": 12.49,
                                         "altitude": 21.5},
                         "trueHeading": 187.5}}})


def _graph(run, extra=()):
    nodes = [{"id": "US1", "node_type": "US", "name": "US1", "data": {}}]
    nodes += [{"id": "RM1", "node_type": "representation_model", "name": "RM1", "data": {}}]
    nodes += list(extra) + list(run.delta.nodes)
    edges = list(run.delta.edges) + [
        {"id": "rm_link", "source": "RM1", "target": run.model_id,
         "edge_type": "has_linked_resource"}]
    doc = {"header": {"format": "em.json", "version": "1.0"},
           "graphs": {"g": {"graph_id": "g", "name": "g", "nodes": nodes, "edges": edges}}}
    graph, _ = parse_emjson(doc)
    return graph


def _node(run, node_id):
    return next(n for n in run.delta.nodes if n["id"] == node_id)


def _datamodel():
    from importlib import resources
    path = resources.files("s3dgraphy") / "JSON_config" / "s3Dgraphy_node_datamodel.json"
    return json.loads(path.read_text(encoding="utf-8"))


# ── 1 · the date on every DTC step ───────────────────────────────────────────

def test_the_date_is_declared_on_both_dtc_steps():
    dm = _datamodel()
    for cls in ("DTCAcquisitionNode", "DTCProcessNode"):
        prop = dm["dtc_nodes"][cls]["properties"]["date"]
        assert prop["em_json"] == "data.date"
        assert "P4_has_time-span" in prop["rdf"]
        assert "1.6.90" in prop["note"]


def test_acquired_of_reads_the_capture_date():
    run = build_model_card_delta(read_model_card(LIDAR_GLB, "scan.glb"),
                                 checksum=DIGEST, author=AUTHOR, at=AT)
    graph = _graph(run)
    got = acquired_of(graph, "RM1")
    assert got["from"] == "dtc" and got["start"] == 2026.0
    assert got["by"] == run.acquisition_id


def test_acquired_of_reads_the_process_date_of_a_model_with_no_capture():
    run = build_model_card_delta({"method": "existing", "made_by": "Dino Verdi",
                                  "date": "2019-05-04"}, checksum=DIGEST, author=AUTHOR, at=AT)
    assert run.acquisition_id is None
    graph = _graph(run)
    got = acquired_of(graph, "RM1")
    assert got["from"] == "dtc" and got["start"] == 2019.0
    assert got["by"] == run.process_id
    # the model's resource itself may be asked
    assert acquisition_dates(graph, run.model_id)["start"] == 2019.0
    # and the card reads it back
    assert model_card_of(graph, run.model_id).date == "2019-05-04"


def test_a_capture_date_wins_over_the_process_date():
    run = build_model_card_delta({"method": "photogrammetry", "date": "2024-03-01",
                                  "software": {"name": "Recon", "version": "1"}},
                                 checksum=DIGEST, author=AUTHOR, at=AT)
    nodes = []
    for n in run.delta.nodes:
        if n["id"] == run.process_id:
            n = {**n, "data": {**n["data"], "date": "2025-06-01"}}
        nodes.append(n)
    run.delta.nodes[:] = nodes
    got = acquired_of(_graph(run), "RM1")
    assert got["start"] == 2024.0 and got["by"] == run.acquisition_id


def test_the_date_of_a_step_goes_to_rdf_and_comes_back():
    run = build_model_card_delta({"method": "existing", "date": "2019-05-04",
                                  "made_by": "Dino Verdi"}, checksum=DIGEST,
                                 author=AUTHOR, at=AT)
    ttl = _ttl(_graph(run))
    g = RDFGraph().parse(data=ttl, format="turtle")
    assert any("P4_has_time-span" in str(p) for _, p, _ in g)
    assert any(str(o) == "2019-05-04" for _, _, o in g)
    back = _reimport(ttl)
    proc = back.find_node_by_id(run.process_id)
    assert proc.data.get("date") == "2019-05-04"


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


# ── 2 · the raw values on the registration ───────────────────────────────────

def test_the_raw_values_stay_beside_the_origins_they_make_true():
    run = build_model_card_delta(read_model_card(LIDAR_GLB, "scan.glb"),
                                 checksum=DIGEST, author=AUTHOR, at=AT)
    t = _node(run, run.transform_id)
    # since nodes 1.6.91 the unit is on the model's resource, not here
    # (MICRO «ritirare la collocazione e l'unità»)
    assert t["data"]["raw_values"] == {"heading": 187.5, "latitude": 41.89,
                                       "longitude": 12.49, "altitude": 21.5}
    assert _node(run, run.model_id)["data"]["unit"] == "m"
    assert t["data"]["orientation_origin"] == "prior"
    assert t["data"]["orientation_sensor"] == "compass"
    assert t["data"]["position_sensor"] == "gnss"
    # values as read, not a placement: the parameters stay the file's frame
    assert t["data"].get("translation") in (None, [0.0, 0.0, 0.0], [0, 0, 0])
    assert validate_delta(run.delta) == []
    back = model_card_of(_graph(run), run.model_id)
    assert back.unit == "m"
    assert back.file_hints == {"heading": 187.5, "latitude": 41.89,
                               "longitude": 12.49, "altitude": 21.5}


def test_the_raw_values_are_declared_on_the_registration():
    dm = _datamodel()
    props = dm["georeferencing_nodes"]["RegistrationTransformNode"]["properties"]
    assert props["raw_values"]["rdf"] == "em:rawValues"
    assert set(props["raw_values"]["shape"]) == {"unit", "heading", "latitude",
                                                 "longitude", "altitude"}
    assert props["field_sources"]["rdf"] == "em:fieldSources"


# ── 3 · where each field came from ───────────────────────────────────────────

def test_each_field_says_whether_it_was_read_or_declared():
    card = read_model_card(LIDAR_GLB, "scan.glb")
    card.software = {"name": "Cleaner", "version": "1.0"}     # said by whoever imports
    card.sources["software"] = DECLARED
    card.represents = ["US1"]
    card.sources["represents"] = DECLARED
    card.date = "2026-12-21"                                    # corrected by hand,
    card.sources["date"] = DECLARED                             # so declared
    run = build_model_card_delta(card, checksum=DIGEST, author=AUTHOR, at=AT)
    model = _node(run, run.model_id)
    assert model["data"]["field_sources"] == {
        "made_by": FROM_FILE, "date": DECLARED, "method": FROM_FILE,
        "device": FROM_FILE, "app": FROM_FILE, "software": DECLARED,
        "unit": FROM_FILE, "represents": DECLARED}
    t = _node(run, run.transform_id)
    assert t["data"]["field_sources"] == {
        "placement.scale": FROM_FILE, "placement.levelling": FROM_FILE,
        "placement.orientation": FROM_FILE, "placement.position": FROM_FILE}
    back = model_card_of(_graph(run), run.model_id)
    assert back.sources["made_by"] == FROM_FILE
    assert back.sources["date"] == DECLARED
    assert back.sources["software"] == DECLARED
    assert back.sources["represents"] == DECLARED
    assert back.sources["placement.position"] == FROM_FILE
    assert back.sources["unit"] == FROM_FILE


def test_a_value_with_no_source_is_declared_and_an_absent_one_is_not_written():
    run = build_model_card_delta({"method": "existing", "made_by": "Dino Verdi"},
                                 checksum=DIGEST, author=AUTHOR, at=AT)
    assert _node(run, run.model_id)["data"]["field_sources"] == {
        "made_by": DECLARED, "method": DECLARED}
    back = model_card_of(_graph(run), run.model_id)
    assert back.sources["date"] == TO_ASK


def test_a_graph_without_sources_reads_graph():
    run = build_model_card_delta({"method": "existing", "made_by": "Dino Verdi"},
                                 checksum=DIGEST, author=AUTHOR, at=AT)
    _node(run, run.model_id)["data"].pop("field_sources")
    back = model_card_of(_graph(run), run.model_id)
    assert back.sources["made_by"] == FROM_GRAPH


def test_the_sources_and_raw_values_go_to_rdf_and_come_back():
    card = read_model_card(LIDAR_GLB, "scan.glb")
    card.represents = ["US1"]
    run = build_model_card_delta(card, checksum=DIGEST, author=AUTHOR, at=AT)
    ttl = _ttl(_graph(run))
    assert "rawValues" in ttl and "fieldSources" in ttl
    back = _reimport(ttl)
    t = back.find_node_by_id(run.transform_id)
    assert t.data["raw_values"]["heading"] == 187.5
    assert t.data["field_sources"]["placement.scale"] == FROM_FILE
    m = back.find_node_by_id(run.model_id)
    assert m.data["field_sources"]["made_by"] == FROM_FILE
    acq = back.find_node_by_id(run.acquisition_id)
    assert acq.data["date"] == "2026-12-20"


# ── 4 · a phone's LiDAR is a scanner ─────────────────────────────────────────

def test_a_phone_lidar_is_a_scanner():
    run = build_model_card_delta(read_model_card(LIDAR_GLB, "scan.glb"),
                                 checksum=DIGEST, author=AUTHOR, at=AT)
    assert _node(run, run.device_id)["data"]["dtc_kind"] == "scanner"
    assert _node(run, run.acquisition_id)["data"]["dtc_kind"] == "laserscanner"


# ── 5 · no registration when nothing is measured ─────────────────────────────

def test_every_component_arbitrary_writes_no_registration():
    placement = {c: {"origin": "arbitrary"} for c in
                 ("scale", "levelling", "orientation", "position")}
    run = build_model_card_delta({"method": "photogrammetry", "placement": placement,
                                  "unit": "m"}, checksum=DIGEST, author=AUTHOR, at=AT)
    assert run.ok and run.transform_id is None
    assert not any(n["node_type"] == "registration_transform" for n in run.delta.nodes)
    assert not any(e["edge_type"] == "has_registration_transform" for e in run.delta.edges)
    assert any("nothing is measured" in w for w in run.warnings)


def test_no_component_said_writes_no_registration():
    run = build_model_card_delta({"method": "existing", "made_by": "X"},
                                 checksum=DIGEST, author=AUTHOR, at=AT)
    assert run.transform_id is None
    assert not any("nothing is measured" in w for w in run.warnings)


def test_one_prior_is_enough_and_the_arbitrary_ones_are_kept_beside_it():
    run = build_model_card_delta(
        {"placement": {"scale": {"origin": "prior", "sensor": "measured_distance"},
                       "orientation": {"origin": "arbitrary"}}},
        checksum=DIGEST, author=AUTHOR, at=AT)
    t = _node(run, run.transform_id)
    assert t["data"]["scale_origin"] == "prior"
    assert t["data"]["orientation_origin"] == "arbitrary"


def test_a_bare_photogrammetric_glb_keeps_its_unit_on_the_resource():
    # dev242 lost it (no registration, no unit); since nodes 1.6.91 the unit is
    # a property of the file (MICRO «ritirare la collocazione e l'unità»)
    card = read_model_card(_glb({"asset": {"version": "2.0", "generator": "Recon 1.0"}}), "m.glb")
    card.method = "photogrammetry"
    run = build_model_card_delta(card, checksum=DIGEST, author=AUTHOR, at=AT)
    assert run.transform_id is None
    back = model_card_of(_graph(run), run.model_id)
    assert back.unit == "m" and back.sources["unit"] == FROM_FILE


def test_a_sensor_on_an_arbitrary_component_is_still_refused():
    run = build_model_card_delta(
        {"placement": {"scale": {"origin": "arbitrary", "sensor": "lidar"}}},
        checksum=DIGEST)
    assert not run.ok and "sensor" in run.message


def test_model_card_class_shape():
    # + placed, withdrawn: read back only (MICRO «ritirare la collocazione e
    # l'unità», 25 Dec 2026)
    assert set(ModelCard().as_dict()) == {
        "made_by", "date", "method", "device", "app", "software", "process_kind",
        "unit", "represents", "placement", "file_hints", "format", "sources",
        "placed", "withdrawn"}
