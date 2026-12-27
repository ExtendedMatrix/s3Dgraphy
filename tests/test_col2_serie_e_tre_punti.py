"""MICRO-COL2 — the model of the series binds every unit, and the three points
have a name (decisions of E.D., 27 Dec 2026, 10:26, «sì a tutte»).

1. the series: SUPERSEDED by MICRO-COL3 (E.D. 27 Dec 2026, 13:00: «RM si
   lega solo alla sua epoca e l'US è visibile in un modello»). The series is
   still read the two ways (``has_documentation``, the landing's shape, and
   ``has_linked_resource`` from a stratigraphic unit, StratiField's series),
   but no unit is bound to the RM any more: the tests below say so, and
   tests/test_col3_rm_epoca_e_us_visibile.py reads the units visible in the
   model; a placed landing gives the same RM-side graph;
2. the epoch: ``epoch -has_representation_model-> RM`` is the form written;
   ``RM -has_first_epoch-> epoch`` of older files is still read;
3. the three points: ``three_point_level`` is a sensor of a prior, the
   levelling's; the judge takes it as measured, and on another component it
   is a signal, not a refusal;
4. promote twice = the same graph.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from s3dgraphy import api
from s3dgraphy.contract.connector import (ConnectorDescriptor, apply_delta_to_graph,
                                         current_versions)
from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.nodes.georeferencing_node import (GeoreferencingError,
                                                 RegistrationTransformNode)
from s3dgraphy.photogrammetry import (PRIOR_SENSORS, ProducedModel,
                                      build_photogrammetry_delta,
                                      promote_model_to_rm, rm_id_for,
                                      space_admission)
from s3dgraphy.photogrammetry.delta import series_units
from s3dgraphy.resources.graph_compose import epochs_of

AUTHOR = "0000-0002-1825-0097"
AT = "2026-12-27T10:30:00Z"
DIGEST = "sha256:" + "c2" * 32
PHOTOS = [f"col2.photo.{n:03d}" for n in range(1, 4)]
UNITS = ["US1", "US2", "US3"]
FOUR = {f"{c}_origin": "prior" for c in RegistrationTransformNode.COMPONENTS}
ARBITRARY = {c: "arbitrary" for c in RegistrationTransformNode.COMPONENTS}
CONFIG = pathlib.Path(api.__file__).resolve().parent / "JSON_config"


def _writer(name="emstudio"):
    return ConnectorDescriptor(name=name, description=name, service="app",
                               host="app-side", transport=["direct"],
                               capabilities=["read-graph", "write-graph"],
                               versions=current_versions(), provenance="derivation")


def _t(tid="t", **over):
    origins = dict(FOUR)
    sensors = over.pop("sensors", {"scale": "measured_distance",
                                   "levelling": "three_point_level"})
    origins.update(over)
    return RegistrationTransformNode(tid, scale=0.5, translation=[1.0, 2.0, 0.0],
                                     sensors=sensors, **origins)


def _load(nodes, edges):
    doc = {"header": {"format": "em.json", "version": "1.0"},
           "graphs": {"g": {"graph_id": "g", "name": "g", "nodes": nodes, "edges": edges}}}
    graph, _ = parse_emjson(doc)
    return graph


def _land(origins, **kw):
    return build_photogrammetry_delta(
        input_resources=PHOTOS, acquisition="acq.col2",
        output_model=ProducedModel(checksum=DIGEST, url=f"asset/{DIGEST}",
                                   media_type="model/gltf-binary", name="Serie US 1-3"),
        author=AUTHOR, at=AT, subjects=UNITS, acquired="2026-12-23",
        document_name="Serie US 1-3", origins=origins, epoch="EP.now", **kw)


def _room_of(run):
    nodes = [{"id": p, "node_type": "resource", "name": p, "data": {}} for p in PHOTOS]
    nodes += [{"id": u, "node_type": "US", "name": u, "data": {}} for u in UNITS]
    nodes += [{"id": "acq.col2", "node_type": "dtc_acquisition", "name": "acq", "data": {}},
              {"id": "EP.now", "node_type": "EpochNode", "name": "Stato attuale",
               "data": {"start_time": 2000}}]
    nodes += list(run.delta.nodes) + [run.delta.process]
    return _load(nodes, list(run.delta.edges))


def _rm_side(edges, rm_id):
    """The edges that touch the RM, without the transform (its id is not the
    same between a landing and a promotion: see the report)."""
    return {e for e in edges if rm_id in (e[0], e[2])}


def _triples(run):
    return {(e["source"], e["edge_type"], e["target"]) for e in run.delta.edges}


# ── 1 · the series ───────────────────────────────────────────────────────────

def test_a_series_of_three_units_is_read_and_no_unit_is_bound_to_the_rm():
    landed = _land(ARBITRARY)
    assert landed.landing == "document"
    g = _room_of(landed)
    run = promote_model_to_rm(g, document_id=landed.document_id, transform=_t(),
                              author=AUTHOR, at=AT, epoch="EP.now")
    assert run.ok, run.message
    for unit in UNITS:   # MICRO-COL3: a unit is visible in the model
        assert (unit, "has_representation_model", run.rm_id) not in _triples(run)
    assert series_units(g, landed.document_id, landed.model_id) == UNITS


def test_a_placed_landing_and_a_promotion_give_the_same_rm_side():
    """The same placement: landing already placed, or landing as a document
    and promoted — the same RM, and on the RM side the same edges (the
    document, the model, the epoch — no unit since MICRO-COL3)."""
    placed = _land({c: "prior" for c in RegistrationTransformNode.COMPONENTS})
    assert placed.landing == "rm"
    landed = _land(ARBITRARY)
    run = promote_model_to_rm(_room_of(landed), document_id=landed.document_id,
                              transform=_t(), author=AUTHOR, at=AT, epoch="EP.now")
    assert run.rm_id == placed.rm_id == rm_id_for(placed.model_id)
    assert _rm_side(_triples(run), run.rm_id) == _rm_side(_triples(placed), placed.rm_id)
    rm_a = next(n for n in placed.delta.nodes if n["id"] == placed.rm_id)
    rm_b = next(n for n in run.delta.nodes if n["id"] == run.rm_id)
    assert (rm_a["node_type"], rm_a["name"], rm_a["description"]) == \
           (rm_b["node_type"], rm_b["name"], rm_b["description"])


def _stratifield_room():
    """StratiField's series: the glb linked to its units, no
    has_documentation; US3 named by an edge and absent; an extractor and a
    shape link the glb too, and are not units."""
    nodes = [{"id": u, "node_type": "US", "name": u, "data": {}} for u in ("US1", "US2")]
    nodes += [{"id": "DOC", "node_type": "document", "name": "D.1 · serie US 1-3", "data": {}},
              {"id": "X1", "node_type": "extractor", "name": "D.1.1", "data": {}},
              {"id": "MODEL", "node_type": "resource", "name": "model",
               "data": {"url": "m.glb", "url_type": "3d_model", "resource_type": "3d_model"}}]
    edges = [{"id": f"e{i}", "source": s, "target": "MODEL", "edge_type": "has_linked_resource"}
             for i, s in enumerate(("US1", "US2", "US3", "DOC", "X1"))]
    return _load(nodes, edges)


def test_the_stratifield_series_is_read_as_emstudio_reads_it():
    g = _stratifield_room()
    assert series_units(g, "DOC", "MODEL") == ["US1", "US2"]
    run = promote_model_to_rm(g, document_id="DOC", model_id="MODEL",
                              transform=_t(), author=AUTHOR, at=AT, epoch="EP.x")
    assert run.ok, run.message
    got = {e[0] for e in _triples(run) if e[1] == "has_representation_model"
           and e[2] == run.rm_id}
    assert got == {"DOC", "EP.x"}      # MICRO-COL3: no unit → RM


def test_a_unit_both_documented_and_linked_is_not_bound_to_the_rm():
    g = _stratifield_room()
    g.add_edge("e_doc", "US1", "DOC", "has_documentation")
    run = promote_model_to_rm(g, document_id="DOC", model_id="MODEL",
                              transform=_t(), author=AUTHOR, at=AT, epoch="EP.x")
    edges = [(e["source"], e["edge_type"], e["target"]) for e in run.delta.edges]
    assert edges.count(("US1", "has_representation_model", run.rm_id)) == 0   # MICRO-COL3


# ── 4 · promote twice = the same graph ──────────────────────────────────────

def _snapshot(g):
    nodes = sorted((n.node_id, n.node_type, json.dumps(getattr(n, "data", {}) or {},
                                                       sort_keys=True, default=str))
                   for n in g.nodes)
    edges = sorted((e.edge_id, e.edge_source, e.edge_type, e.edge_target) for e in g.edges)
    return nodes, edges


def test_promote_twice_is_the_same_graph():
    landed = _land(ARBITRARY)
    g = _room_of(landed)
    first = promote_model_to_rm(g, document_id=landed.document_id, transform=_t(),
                                author=AUTHOR, at=AT, epoch="EP.now")
    assert apply_delta_to_graph(g, _writer(), "write-graph", first.delta, at=AT).ok
    once = _snapshot(g)
    second = promote_model_to_rm(g, document_id=landed.document_id, transform=_t(),
                                 author=AUTHOR, at=AT, epoch="EP.now")
    assert apply_delta_to_graph(g, _writer("stratigraph-node"), "write-graph",
                                second.delta, at=AT).ok
    assert (first.rm_id, first.transform_id) == (second.rm_id, second.transform_id)
    assert _snapshot(g) == once


# ── 2 · the epoch ────────────────────────────────────────────────────────────

def test_the_epoch_is_written_on_the_epoch_and_the_old_form_is_read():
    landed = _land(ARBITRARY)
    run = promote_model_to_rm(_room_of(landed), document_id=landed.document_id,
                              transform=_t(), author=AUTHOR, at=AT, epoch="EP.now")
    assert ("EP.now", "has_representation_model", run.rm_id) in _triples(run)
    assert not any(e[1] == "has_first_epoch" for e in _triples(run))
    g = Graph("g")
    old = _load([{"id": "RM", "node_type": "representation_model", "name": "RM", "data": {}},
                 {"id": "EP", "node_type": "EpochNode", "name": "Roman",
                  "data": {"start_time": -100}}],
                [{"id": "e", "source": "RM", "target": "EP", "edge_type": "has_first_epoch"}])
    assert [e["id"] for e in epochs_of(old, "RM")] == ["EP"]
    assert epochs_of(g, "RM") == []


# ── 3 · the three points ─────────────────────────────────────────────────────

def test_three_point_level_is_a_sensor_of_the_levelling():
    assert "three_point_level" in PRIOR_SENSORS
    assert RegistrationTransformNode.SENSOR_COMPONENTS == {"three_point_level": ("levelling",)}
    t = _t()
    assert t.sensors["levelling"] == "three_point_level" and t.placed


def test_the_judge_takes_the_three_points_as_measured():
    g = _stratifield_room()
    res = space_admission(g, transform=_t())
    assert res["verdict"] == "admitted" and res["placement"] == "placed"
    assert not [s for s in res["signals"] if s["code"] == "sensor_not_for_component"]
    # in a local system too: the levelling from three points, orientation and
    # position arbitrary
    local = space_admission(g, transform=_t(orientation_origin="arbitrary",
                                            position_origin="arbitrary",
                                            sensors={"levelling": "three_point_level"}))
    assert local["verdict"] == "admitted" and local["placement"] == "local"


def test_on_another_component_the_three_points_are_a_signal_not_a_refusal():
    g = _stratifield_room()
    res = space_admission(g, transform=_t(sensors={"scale": "three_point_level"}))
    assert res["verdict"] == "admitted"
    assert [s for s in res["signals"] if s["code"] == "sensor_not_for_component"] == [
        {"code": "sensor_not_for_component", "component": "scale",
         "sensor": "three_point_level", "measures": ["levelling"]}]
    assert "three_point_level" in res["message"] and "signalled" in res["message"]
    # read in force from the graph, the same signal
    t = _t("t.in", sensors={"orientation": "three_point_level"})
    g.add_node(t)
    g.add_edge("e_t", "MODEL", "t.in", "has_registration_transform")
    read = space_admission(g, "MODEL")
    assert read["verdict"] == "admitted"
    assert [(s["component"], s["sensor"]) for s in read["signals"]
            if s["code"] == "sensor_not_for_component"] == [("orientation", "three_point_level")]


def test_the_old_sensors_are_never_signalled():
    g = _stratifield_room()
    res = space_admission(g, transform=_t(sensors={c: "gnss" for c in
                                                   RegistrationTransformNode.COMPONENTS}))
    assert not [s for s in res["signals"] if s["code"] == "sensor_not_for_component"]


def test_the_three_points_still_detail_only_a_prior():
    with pytest.raises(GeoreferencingError):
        _t(levelling_origin="arbitrary")
    with pytest.raises(GeoreferencingError):
        _t(sensors={"levelling": "three_points"})


def test_the_datamodel_and_em_ttl_name_the_value_and_nothing_else():
    dm = json.loads((CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    props = None

    def find(o):
        nonlocal props
        if isinstance(o, dict):
            if o.get("class") == "RegistrationTransformNode":
                props = o["properties"]
                return
            for v in o.values():
                find(v)
        elif isinstance(o, list):
            for v in o:
                find(v)
    find(dm)
    for c in RegistrationTransformNode.COMPONENTS:
        assert props[f"{c}_sensor"]["values"] == list(PRIOR_SENSORS)
    note = props["levelling_sensor"]["note"]
    assert "three_point_level" in note and "messa in piano" in note
    assert "EN:" in note and "IT:" in note
    ttl = (CONFIG / "em.ttl").read_text(encoding="utf-8")
    assert "three_point_level" in ttl
    assert "em:threePointLevel" not in ttl
