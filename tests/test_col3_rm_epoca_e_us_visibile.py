"""MICRO-COL3 — the RM is of an epoch, the unit is visible in a model; and four
touches before dev248 (decisions of E.D., 27 Dec 2026, 13:00 and 13:40).

1. «RM si lega solo alla sua epoca e l'US è visibile in un modello,
   microrilievo incluso»: the definitions (node datamodel 1.6.97, connections
   1.6.86, em.ttl 1.6.56), ``StratigraphicNode → RM`` read only, nobody writes
   it (landing, promotion, change of kind), one reading of the units visible
   in a model (:mod:`s3dgraphy.visible_in`), the model card uses it;
2. one id for the same placement: a placed landing and a promotion;
3. a measure computed from points is written to the millimetre;
4. the seven-point box says when its points disagree with the unit's measure;
5. a stable id re-created in the second of its removal (crdt parity).
"""
from __future__ import annotations

import itertools
import json
import pathlib
import sys

import pytest

from s3dgraphy import api, crdt
from s3dgraphy.contract.connector import (ConnectorDescriptor, apply_delta_to_graph,
                                         current_versions)
from s3dgraphy.edges.connection_resolver import connection_allowed, connection_read_only
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.nodes.georeferencing_node import RegistrationTransformNode
from s3dgraphy.photogrammetry import (ProducedModel, build_photogrammetry_delta,
                                      promote_model_to_rm)
from s3dgraphy.photogrammetry.delta import placement_id
from s3dgraphy.visible_in import VIA, models_showing, units_visible_in

HERE = pathlib.Path(__file__).resolve().parent
CFG = HERE.parent / "src" / "s3dgraphy" / "JSON_config"
AUTHOR = "0000-0002-1825-0097"
AT = "2026-12-27T14:00:00Z"
DIGEST = "sha256:" + "c3" * 32
PHOTOS = [f"col3.photo.{n:03d}" for n in range(1, 4)]
UNITS = ["US1", "US2", "US3"]
FOUR = {c: "prior" for c in RegistrationTransformNode.COMPONENTS}
ARBITRARY = {c: "arbitrary" for c in RegistrationTransformNode.COMPONENTS}


def _json(name):
    return json.loads((CFG / name).read_text(encoding="utf-8"))


def _writer(name="emstudio"):
    return ConnectorDescriptor(name=name, description=name, service="app",
                               host="app-side", transport=["direct"],
                               capabilities=["read-graph", "write-graph"],
                               versions=current_versions(), provenance="derivation")


def _t(tid="t"):
    return RegistrationTransformNode(tid, scale=0.5, translation=[1.0, 2.0, 0.0],
                                     sensors={"scale": "measured_distance"},
                                     **{f"{c}_origin": o for c, o in FOUR.items()})


def _load(nodes, edges):
    doc = {"header": {"format": "em.json", "version": "1.0"},
           "graphs": {"g": {"graph_id": "g", "name": "g", "nodes": nodes, "edges": edges}}}
    graph, _ = parse_emjson(doc)
    return graph


def _land(origins, transform=None):
    return build_photogrammetry_delta(
        input_resources=PHOTOS, acquisition="acq.col3",
        output_model=ProducedModel(checksum=DIGEST, url=f"asset/{DIGEST}",
                                   media_type="model/gltf-binary", name="Microrilievo US 1-3"),
        author=AUTHOR, at=AT, subjects=UNITS, acquired="2026-12-23",
        document_name="Microrilievo US 1-3", origins=origins, epoch="EP.now",
        transform=transform)


def _room_of(run, *, linked=()):
    nodes = [{"id": p, "node_type": "resource", "name": p, "data": {}} for p in PHOTOS]
    nodes += [{"id": u, "node_type": "US", "name": u, "data": {}} for u in UNITS]
    nodes += [{"id": "acq.col3", "node_type": "dtc_acquisition", "name": "acq", "data": {}},
              {"id": "EP.now", "node_type": "EpochNode", "name": "Stato attuale",
               "data": {"start_time": 2000}}]
    nodes += list(run.delta.nodes) + [run.delta.process]
    edges = list(run.delta.edges)
    edges += [{"id": f"lk{i}", "source": u, "target": run.model_id, "edge_type": "has_linked_resource"}
              for i, u in enumerate(linked)]
    return _load(nodes, edges)


def _triples_of(g):
    return {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges}


def _triples(run):
    return {(e["source"], e["edge_type"], e["target"]) for e in run.delta.edges}


# ── 1a · the definitions ─────────────────────────────────────────────────────

def test_versions_moved():
    assert _json("s3Dgraphy_node_datamodel.json")["s3Dgraphy_data_model_version"] == "1.6.115"
    assert _json("s3Dgraphy_connections_datamodel.json")["s3Dgraphy_connections_model_version"] == "1.6.103"
    assert _json("datamodel_translations.json")["version"] == "1.55"
    assert 'owl:versionInfo "1.6.65"' in (CFG / "em.ttl").read_text(encoding="utf-8")


def test_the_rm_is_the_model_of_an_epoch_in_every_language():
    text = (CFG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8")
    assert "Representation model of an epoch" in text
    assert "Always linked to the represented node via crm:P138_represents" not in text
    tr = _json("datamodel_translations.json")["entries"]["RepresentationModelNode"]["description"]
    assert tr["en"].startswith("Representation model of an epoch")
    assert tr["it"].startswith("Modello di rappresentazione di un'epoca")
    for lang in ("el", "he", "es", "pl", "ro", "fr", "de"):
        assert "has_representation_model" in tr[lang] and tr[f"validated_{lang}"] is False


def test_the_edge_says_epoch_to_rm_and_the_unit_is_read_only():
    edges = _json("s3Dgraphy_connections_datamodel.json")["edge_types"]
    hrm = edges["has_representation_model"]
    assert hrm["description"].startswith("Connects an epoch with its representation model")
    allowed = hrm["allowed_connections"]
    assert allowed["read_only_sources"] == ["StratigraphicNode"]
    assert "StratigraphicNode" in allowed["source"]           # still read
    assert "OLD form" in edges["has_first_epoch"]["allowed_connections"]["_representation_model_note"]
    # RMDoc and RMSF keep their case
    assert edges["has_representation_model_sf"]["allowed_connections"]["source"][0] == "SpecialFindUnit"
    assert "read_only_sources" not in edges["has_representation_model_doc"]["allowed_connections"]


def test_em_ttl_comments_follow_and_no_term_is_new():
    ttl = (CFG / "em.ttl").read_text(encoding="utf-8")
    block = ttl[ttl.index("em:StratigraphicRepresentation\n"):]
    block = block[:block.index(" .\n")]
    assert "The representation model of an EPOCH" in block and "the IRI is kept" in block
    assert "em:unitVisibleIn" not in ttl and "em:VisibleIn" not in ttl


def test_a_unit_pointing_at_an_rm_is_read_and_said_never_refused():
    from s3dgraphy.nodes.representation_node import RepresentationModelNode
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    from s3dgraphy.nodes.epoch_node import EpochNode
    us, rm = StratigraphicUnit("US9", name="US9"), RepresentationModelNode("RM9", name="RM9")
    assert connection_allowed(us, rm, "has_representation_model")
    assert connection_read_only(us, rm, "has_representation_model")
    ep = EpochNode("E1", name="E1", start_time=0, end_time=10)
    assert not connection_read_only(ep, rm, "has_representation_model")
    g = _load([{"id": "US9", "node_type": "US", "name": "US9", "data": {}},
               {"id": "RM9", "node_type": "representation_model", "name": "RM9", "data": {}}],
              [{"id": "e", "source": "US9", "target": "RM9", "edge_type": "has_representation_model"}])
    out = api.validate(g)
    assert not out["issues"]
    said = [i for i in out["info"] if "US9" in i and "representation model" in i]
    assert said and "visible in a model" in said[0]


# ── 1c · nobody writes it ────────────────────────────────────────────────────

def test_a_placed_landing_binds_no_unit_to_the_rm():
    run = _land(FOUR)
    assert run.landing == "rm"
    t = _triples(run)
    for u in UNITS:
        assert (u, "has_documentation", run.document_id) in t
        assert (u, "has_representation_model", run.rm_id) not in t
    assert ("EP.now", "has_representation_model", run.rm_id) in t
    assert (run.document_id, "has_representation_model", run.rm_id) in t


def test_promote_binds_no_unit_and_every_bond_of_the_units_stays():
    landed = _land(ARBITRARY)
    g = _room_of(landed, linked=["US1"])
    before = _triples_of(g)
    run = promote_model_to_rm(g, document_id=landed.document_id, transform=_t(),
                              author=AUTHOR, at=AT, epoch="EP.now")
    assert run.ok, run.message
    assert not any(e[1] == "has_representation_model" and e[0] in UNITS for e in _triples(run))
    assert apply_delta_to_graph(g, _writer(), "write-graph", run.delta, at=AT).ok
    after = _triples_of(g)
    assert before <= after                                   # nothing lost
    for u in UNITS:
        assert (u, "has_documentation", landed.document_id) in after
    assert ("US1", "has_linked_resource", landed.model_id) in after
    rows = {r["unit"]: r["via"] for r in units_visible_in(g, landed.model_id)}
    assert rows == {"US1": ["linked_resource", "documentation"],
                    "US2": ["documentation"], "US3": ["documentation"]}


def test_a_change_of_kind_to_rm_binds_the_find_to_the_model_not_to_the_rm():
    from s3dgraphy import epoch_scope as ES
    g = _load([{"id": "SF1", "node_type": "SF", "name": "SF1", "data": {}},
               {"id": "M", "node_type": "representation_model_sf", "name": "capitello", "data": {}},
               {"id": "R", "node_type": "resource", "name": "capitello.glb",
                "data": {"url": "c.glb", "resource_type": "3d_model"}}],
              [{"id": "a", "source": "SF1", "target": "M", "edge_type": "has_representation_model_sf"},
               {"id": "b", "source": "M", "target": "R", "edge_type": "has_linked_resource"}])
    plan = ES.plan_model_kind(g, "M", "RM")
    assert {"source": "SF1", "target": "R", "edge_type": "has_linked_resource"} in plan["add"]
    assert not any(a["edge_type"] == "has_representation_model" and a["source"] == "SF1"
                   for a in plan["add"])
    ES.convert_model_kind(g, "M", "RM")
    assert [r["unit"] for r in units_visible_in(g, "R")] == ["SF1"]


def test_a_change_of_kind_with_no_resource_and_no_document_says_it_drops():
    from s3dgraphy import epoch_scope as ES
    g = _load([{"id": "SF1", "node_type": "SF", "name": "SF1", "data": {}},
               {"id": "M", "node_type": "representation_model_sf", "name": "m", "data": {}}],
              [{"id": "a", "source": "SF1", "target": "M", "edge_type": "has_representation_model_sf"}])
    plan = ES.plan_model_kind(g, "M", "RM")
    assert plan["dropped"][0]["reason"] == "rm-represents-no-unit"


# ── 1d · the units visible in a model ────────────────────────────────────────

def _visible_room():
    """A model held by an RM and a document; US1 annotated on the model (region
    → extractor → combiner → property), US2 linked to the model, US3
    documented by the document, US4 in the old form (→ RM), US5 everything,
    US6 absent (named by an edge), a sample documented (not a unit), a
    removed edge (not counted)."""
    nodes = [{"id": u, "node_type": "US", "name": u, "data": {}} for u in ("US1", "US2", "US3", "US4", "US5")]
    nodes += [
        {"id": "DOC", "node_type": "document", "name": "D.1", "data": {}},
        {"id": "RM", "node_type": "representation_model", "name": "rilievo", "data": {}},
        {"id": "EP", "node_type": "EpochNode", "name": "Stato attuale", "data": {"start_time": 2000}},
        {"id": "MODEL", "node_type": "resource", "name": "rilievo.glb",
         "data": {"url": "r.glb", "resource_type": "3d_model"}},
        {"id": "PHOTO", "node_type": "resource", "name": "p.jpg", "data": {"url": "p.jpg"}},
        {"id": "REG", "node_type": "annotation_region", "name": "region", "data": {"geometry_kind": "point"}},
        {"id": "X", "node_type": "extractor", "name": "D.1.1", "data": {}},
        {"id": "C", "node_type": "combiner", "name": "C.1", "data": {}},
        {"id": "P1", "node_type": "property", "name": "thickness", "data": {}},
        {"id": "P5", "node_type": "property", "name": "height", "data": {}},
        {"id": "S1", "node_type": "sample", "name": "campione 1", "data": {}},
        {"id": "OTHER", "node_type": "resource", "name": "altro.glb", "data": {"url": "o.glb"}},
    ]
    E = [("RM", "MODEL", "has_linked_resource"), ("DOC", "RM", "has_representation_model"),
         ("EP", "RM", "has_representation_model"), ("DOC", "PHOTO", "has_linked_resource"),
         ("REG", "MODEL", "is_on_resource"), ("X", "REG", "extracted_from"),
         ("C", "X", "combines"), ("P1", "C", "has_data_provenance"), ("US1", "P1", "has_property"),
         ("US2", "MODEL", "has_linked_resource"), ("US3", "DOC", "has_documentation"),
         ("US4", "RM", "has_representation_model"),
         ("P5", "X", "has_data_provenance"), ("US5", "P5", "has_property"),
         ("US5", "MODEL", "has_linked_resource"), ("US5", "DOC", "has_documentation"),
         ("US5", "RM", "has_representation_model"),
         ("US6", "MODEL", "has_linked_resource"), ("S1", "DOC", "has_documentation"),
         ("US4", "OTHER", "has_linked_resource")]
    edges = [{"id": f"e{i}", "source": s, "target": t, "edge_type": k} for i, (s, t, k) in enumerate(E)]
    edges.append({"id": "gone", "source": "US3", "target": "MODEL", "edge_type": "has_linked_resource",
                  "attributes": {"removed": {"ts": "2026-12-27T10:00:00.000Z"}}})
    return _load(nodes, edges)


def test_the_units_visible_in_a_model_each_once_each_with_where_it_is_known_from():
    g = _visible_room()
    rows = units_visible_in(g, "MODEL")
    got = {r["unit"]: r["via"] for r in rows}
    assert got == {"US1": ["annotation"], "US5": list(VIA), "US2": ["linked_resource"],
                   "US3": ["documentation"], "US4": ["representation_model"]}
    # annotation first (in the order the readings are met), then the others
    assert [r["unit"] for r in rows] == ["US5", "US1", "US2", "US3", "US4"]
    by = {r["unit"]: r for r in rows}
    assert by["US1"]["properties"] == ["P1"] and by["US5"]["properties"] == ["P5"]
    assert by["US3"]["documents"] == ["DOC"] and by["US4"]["rms"] == ["RM"]
    assert "S1" not in got and "US6" not in got           # not a unit; absent


def test_the_inverse_the_models_a_unit_is_visible_in():
    g = _visible_room()
    assert models_showing(g, "US3") == [{"model": "MODEL", "name": "rilievo.glb", "via": ["documentation"]}]
    # US4 links OTHER itself, and points at MODEL's RM in the old form
    assert [(m["model"], m["via"]) for m in models_showing(g, "US4")] == \
        [("OTHER", ["linked_resource"]), ("MODEL", ["representation_model"])]
    assert models_showing(g, "S1") == []
    assert units_visible_in(g, "PHOTO") == [{"unit": "US3", "name": "US3", "via": ["documentation"],
                                             "documents": ["DOC"]},
                                            {"unit": "US5", "name": "US5", "via": ["documentation"],
                                             "documents": ["DOC"]}]


def test_a_model_can_show_units_without_being_an_rm_and_an_rm_can_show_none():
    g = _load([{"id": "US1", "node_type": "US", "name": "US1", "data": {}},
               {"id": "M", "node_type": "resource", "name": "m.glb", "data": {"resource_type": "3d_model"}},
               {"id": "RM", "node_type": "representation_model", "name": "rm", "data": {}},
               {"id": "M2", "node_type": "resource", "name": "m2.glb", "data": {"resource_type": "3d_model"}},
               {"id": "EP", "node_type": "EpochNode", "name": "E", "data": {"start_time": 0}}],
              [{"id": "a", "source": "US1", "target": "M", "edge_type": "has_linked_resource"},
               {"id": "b", "source": "RM", "target": "M2", "edge_type": "has_linked_resource"},
               {"id": "c", "source": "EP", "target": "RM", "edge_type": "has_representation_model"}])
    assert [r["unit"] for r in units_visible_in(g, "M")] == ["US1"]
    assert units_visible_in(g, "M2") == []


def test_the_model_card_reads_the_units_visible_in_and_loses_nothing():
    from s3dgraphy.model_card import model_card_of
    g = _visible_room()
    rep = model_card_of(g, "MODEL").represents
    for u in ("US1", "US2", "US3", "US4", "US5"):
        assert u in rep
    # US3 is new to the card (its document publishes the RM: before, the card
    # read only a document holding the model itself); and what the card read
    # before stays — a sample a document holding the model documents
    assert "S1" not in rep
    g.add_edge("doc_holds", "DOC", "MODEL", "has_linked_resource")
    assert "S1" in model_card_of(g, "MODEL").represents


# ── 2 · one id for the same placement ────────────────────────────────────────

def test_a_placed_landing_and_a_promotion_with_the_same_placement_are_one_transform():
    placed = _land(FOUR, transform=_t())
    assert placed.landing == "rm"
    assert placed.transform_id == placement_id(placed.model_id, _t())
    g = _room_of(placed)
    run = promote_model_to_rm(g, document_id=placed.document_id, model_id=placed.model_id,
                              transform=_t(), author=AUTHOR, at=AT, epoch="EP.now")
    assert run.ok, run.message
    assert run.transform_id == placed.transform_id and run.rm_id == placed.rm_id
    assert apply_delta_to_graph(g, _writer("stratigraph-node"), "write-graph", run.delta, at=AT).ok
    transforms = [n for n in g.nodes if n.node_type == "registration_transform"]
    assert [n.node_id for n in transforms] == [placed.transform_id]


def test_a_landing_not_placed_keeps_the_id_it_always_had():
    from s3dgraphy.contract.core import stable_id
    run = _land({"scale": "prior", "levelling": "arbitrary", "orientation": "arbitrary",
                 "position": "arbitrary"})
    assert run.landing == "document"
    assert run.transform_id == stable_id("registration", run.model_id, "local")


# ── 3 · measures from points, to the millimetre ──────────────────────────────

sys.path.insert(0, str(HERE / "fixtures"))
import make_proxy_points_baseline as base  # noqa: E402
from s3dgraphy.geometry import proxy_recipe as pr  # noqa: E402
from s3dgraphy.geometry.proxy_points import proxy_from_points  # noqa: E402


def _ids(prefix="n"):
    c = itertools.count()
    return lambda: f"{prefix}{next(c)}"


def _graph():
    from s3dgraphy.nodes.author_node import AuthorNode
    g = base.base_graph()
    g.add_node(AuthorNode("ada", "Ada", "Rossi"))
    return g


def _box(g):
    return proxy_from_points(g, "us1", base.CASES["box"]["points"], purpose="proxy_box_creator",
                             new_id=_ids())


def _thickness(g, value, unit, pid="th"):
    from s3dgraphy.nodes.property_node import PropertyNode
    p = PropertyNode(pid, "thickness", value=value, property_type="thickness", data={"unit": unit})
    g.add_node(p)
    g.add_edge(f"us1_hp_{pid}", "us1", pid, "has_property")
    g.add_edge(f"{pid}_author", pid, "ada", "has_author")
    return p


@pytest.mark.parametrize("unit,value,written", [("m", 0.60437, 0.604), ("cm", 60.437, 60.4),
                                                ("mm", 604.37, 604.0), ("m", 0.6005, 0.601)])
def test_a_measure_computed_from_points_is_written_to_the_millimetre(unit, value, written):
    g = _graph()
    r = _box(g)
    w = pr.write_measure(g, "us1", {"quale": "depth", "value": value, "unit": unit,
                                    "source": {"kind": "points", "extractor_ids": r.extractor_ids[3:5]}},
                         new_id=_ids("w"))
    assert w["written"]
    assert g.find_node_by_id(w["property_id"]).value == written


def test_a_measure_a_person_declares_is_never_rounded():
    g = _graph()
    w = pr.write_measure(g, "us1", {"quale": "depth", "value": 0.60437, "unit": "m",
                                    "source": {"kind": "author", "author_id": "ada"}}, new_id=_ids("w"))
    assert g.find_node_by_id(w["property_id"]).value == 0.60437


def test_the_comparison_with_the_units_measure_is_at_the_millimetre():
    g = _graph()
    r = _box(g)
    _thickness(g, 0.6004, "m")
    src = {"kind": "points", "extractor_ids": r.extractor_ids[0:3]}
    same = pr.write_measure(g, "us1", {"quale": "thickness", "value": 0.6001, "unit": "m", "source": src})
    assert same["written"] is False and not same["conflicts"] and same["property_id"] == "th"
    other = pr.write_measure(g, "us1", {"quale": "thickness", "value": 0.6012, "unit": "m", "source": src})
    assert other["conflicts"][0]["drawing_value"] == 0.601
    # a person's measure is compared as before, below a tenth of a millimetre
    by_hand = pr.measure_conflicts(g, "us1", [{"quale": "thickness", "value": 0.6001, "unit": "m",
                                               "source": {"kind": "author", "author_id": "ada"}}])
    assert by_hand and by_hand[0]["drawing_value"] == 0.6001


def test_the_box_proposes_to_the_millimetre_and_its_points_stay_exact():
    g = _graph()
    _box(g)
    props = {p["quale"]: p["value"] for p in pr.box_measures(g, "us1")["proposals"]}
    assert props == {"length": 3.0, "thickness": 0.6, "height": 2.0}
    rec = pr.proxy_recipe(g, "us1")
    assert all(p["blender"] is None or all(isinstance(c, float) for c in p["blender"]) for p in rec["points"])


# ── 4 · the box says when its points disagree ────────────────────────────────

def test_the_box_keeps_its_points_and_the_difference_is_read():
    g = _graph()
    _thickness(g, 50, "cm")
    _box(g)
    p = next(p for p in pr.box_measures(g, "us1")["proposals"] if p["quale"] == "thickness")
    kept = pr.write_measure(g, "us1", p, decision="use_unit")
    assert kept["written"] is False and g.find_node_by_id("th").value == 50
    diff = api.proxy_measure_differences(g)
    assert diff == [{"code": "box_points_differ", "unit": "us1", "unit_name": diff[0]["unit_name"],
                     "quale": "thickness", "property_id": "th", "unit_value": 50.0, "unit_unit": "cm",
                     "points_value": 0.6, "points_unit": "m", "extractor_ids": p["source"]["extractor_ids"],
                     "roles": ["Alignment Start", "Alignment End", "Thickness"]}]
    # distinct from «the measure changed after»
    assert all(c["code"] != "box_points_differ" for c in api.proxy_measure_changes(g))


def test_a_box_that_agrees_or_a_wall_says_nothing():
    g = _graph()
    _thickness(g, 60, "cm")
    _box(g)
    assert pr.proxy_measure_differences(g, "us1") == []
    g2, _ = base.run(proxy_from_points, base.CASES["wall_axis"])
    assert pr.proxy_measure_differences(g2) == []


# ── 5 · born again in the second of its removal ──────────────────────────────

import make_crdt_rebirth_parity as rebirth  # noqa: E402

FIXTURE = HERE / "fixtures" / "crdt-parity-rebirth.json"


def test_the_rebirth_parity_file_is_what_its_script_writes():
    assert FIXTURE.read_text(encoding="utf-8") == rebirth.render()


def test_every_rebirth_case_lands_where_the_file_says():
    cases = json.loads(FIXTURE.read_text(encoding="utf-8"))["cases"]
    by = {}
    for c in cases:
        got = rebirth.run(c["section"], c["ops"], of=c["of"])
        assert got == c["expect"], c["name"]
        by[c["name"]] = got
    alive = [c["expect"]["alive"] for c in cases]
    assert alive == [True, False, False, True, False, True, True, True, False, True, False]
    once = by["an old client re-creates it 400 ms after the removal, in the same second: alive"]
    assert by["re-created twice (the same op again): the same state"]["digest"] == once["digest"]


def test_the_op_is_not_rewritten_by_the_rebirth():
    sec = {"graph_id": "g", "nodes": [], "edges": []}
    ops = [rebirth.add("100"), rebirth.remove("300"), rebirth.add("700")]
    crdt.apply_op_to_section(sec, ops[0])
    crdt.apply_op_to_section(sec, ops[1])
    crdt.apply_op_to_section(sec, ops[2])
    assert "field_clocks" not in (ops[2]["node"].get("data") or {})
    assert sec["nodes"][0]["data"]["field_clocks"]["name"]["ts"] == "2026-12-27T12:00:00.700Z"
