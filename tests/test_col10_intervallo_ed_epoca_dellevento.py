"""MICRO-COL10 (E.D., 28 Dec 2026, 13:53).

1 · A value may be a range, ``data.range {min, max}``: written once, one text for
every reader, never a middle, warnings and no corrections, P90a / P90b in RDF.
2 · A unit a dated event closes is there in the epoch the event begins in.
"""
import importlib.util
import json
import pathlib

import pytest

from s3dgraphy import api, cidoc_registry
from s3dgraphy.epoch_scope import epoch_presence
from s3dgraphy.unit_life import life_table
from s3dgraphy.value_range import (drop_range, own_value, problems_of, range_of, range_text,
                                   set_range, shown_value)

FIX = pathlib.Path(__file__).resolve().parent / "fixtures"
CFG = pathlib.Path(api.__file__).parent / "JSON_config"
RANGE = {"min": 2.7, "max": 3.2}


def _load(name):
    spec = importlib.util.spec_from_file_location(name, FIX / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


EVENT = _load("event_with_simulation")
PASSAGE = {c["name"]: c for c in json.loads(
    (FIX / "event-passage-parity.json").read_text(encoding="utf-8"))["cases"]}


def _doc(quale="height", description="", unit="m", **data):
    """A US with one property, read by an extractor."""
    if unit:
        data["unit"] = unit
    nodes = [{"id": "E1", "node_type": "EpochNode", "name": "roman", "data": {"start_time": -100, "end_time": 300}},
             {"id": "U1", "node_type": "US", "name": "US1"},
             {"id": "P1", "node_type": "property", "name": quale, "description": description,
              "data": {"property_type": quale, **data}},
             {"id": "X1", "node_type": "extractor", "name": "D.01.01"},
             {"id": "D1", "node_type": "document", "name": "D.01"}]
    edges = [("U1", "has_first_epoch", "E1"), ("U1", "has_property", "P1"),
             ("P1", "has_data_provenance", "X1"), ("X1", "extracted_from", "D1")]
    return {"version": "1.0", "active_graph_id": "g", "graphs": {"g": {
        "graph_id": "g", "name": "g", "nodes": nodes,
        "edges": [{"id": f"{s}_{t}_{o}", "source": s, "edge_type": t, "target": o} for s, t, o in edges]}}}


def _g(**kw):
    kw.setdefault("range", dict(RANGE))
    return api.load_emjson(_doc(**kw))[0]


def _p(g):
    return g.find_node_by_id("P1")


def _rules(g):
    return [w["rule"] for w in api.range_warnings(g)]


# ── 1 · the text ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("rng, unit, it, en", [
    (RANGE, "m", "2,70–3,20 m", "2.70–3.20 m"),
    ({"min": 2.7}, "m", "almeno 2,70 m", "at least 2.70 m"),
    ({"max": 3.2}, "m", "al massimo 3,20 m", "at most 3.20 m"),
    ({"min": 3, "max": 4}, "m", "3–4 m", "3–4 m"),
    ({"min": 27, "max": 32.5}, "cm", "27,0–32,5 cm", "27.0–32.5 cm"),
    ({"min": -3.2, "max": -2.7}, "m", "da -3,20 a -2,70 m", "-3.20 to -2.70 m"),
    ({"min": 3, "max": 3}, None, "3", "3"),
    ({"min": "circa 3", "max": 4}, "m", "circa 3–4 m", "circa 3–4 m"),
    ({}, "m", "", ""), (None, "m", "", "")])
def test_one_text(rng, unit, it, en):
    assert (range_text(rng, unit), api.range_text(rng, unit, lang="en")) == (it, en)


def test_written_once():
    g = _g(value="2.70–3.20")
    assert api.set_range(g, "P1", min=2.7, max=3.2, unit="m") == RANGE
    p = _p(g)
    assert (p.value, p.description, p.data["range"], p.data["unit"]) == (None, "", RANGE, "m")
    assert "value" not in p.data and _rules(g) == []
    with pytest.raises(ValueError):
        set_range(p)
    with pytest.raises(ValueError):
        api.set_range(g, "U1", min=1)


def test_the_description_does_not_become_a_value():
    p = _p(_g(description="as it was laid"))
    assert (p.value, p.description) == (None, "as it was laid")
    p.description = "another word"
    assert p.value is None and shown_value(p, unit=True) == "2.70–3.20 m"
    drop_range(p)
    p.value = 3
    assert range_of(p) is None and p.description == "3"


# ── 1 · the warnings ────────────────────────────────────────────────────────

@pytest.mark.parametrize("data, rules", [
    ({}, []), ({"range": {"min": 2.7}}, []),
    ({"range": {"min": 3.2, "max": 2.7}}, ["range_reversed"]),
    ({"range": {"min": "2.7", "max": 3.2}}, ["range_not_a_number"]),
    ({"range": {"min": True, "max": 3.2}}, ["range_not_a_number"]),
    ({"range": {}}, ["range_empty"]), ({"range": "2.7-3.2"}, ["range_empty"]),
    ({"value": 5}, ["range_and_value"]), ({"value": "500 cm"}, ["range_and_value"]),
    ({"value": "2–3"}, ["range_and_value"]), ({"value": 3}, []), ({"value": "300 cm"}, []),
    ({"value": "2,70–3,20 m"}, []), ({"value": "2.70–3.20"}, []), ({"value": "about three"}, []),
    ({"quale": "absolute_time_start", "unit": None, "range": {"min": 10, "max": 20}}, ["range_where_one_number"]),
    ({"quale": "elevation_max_absolute"}, ["range_where_one_number"])])
def test_what_is_wrong_is_said_and_nothing_is_corrected(data, rules):
    doc = _doc(**{"range": dict(RANGE), **data})
    g, _ = api.load_emjson(json.loads(json.dumps(doc)))
    assert _rules(g) == rules
    said = [w for w in api.validate(g)["warnings"] if w.startswith("[range]")]
    assert len(said) == len(rules)
    was, now = (next(n for n in d["nodes"] if n["id"] == "P1")["data"]
                for d in (doc["graphs"]["g"], api.graph_to_emjson(g)["graph"]))
    assert {k: now.get(k) for k in ("range", "value")} == {k: was.get(k) for k in ("range", "value")}


def test_a_value_beside_the_range_is_shown_with_it():
    p = _p(_g(value=3))
    assert shown_value(p) == "3 (2.70–3.20)" and own_value(p) == 3


# ── 1 · the readers ─────────────────────────────────────────────────────────

def test_em_json_comes_back():
    g = _g(description="as laid")
    again, _ = api.load_emjson(json.loads(json.dumps(api.graph_to_emjson(g))))
    p = _p(again)
    assert (range_of(p), p.data["unit"], p.value, p.description) == (RANGE, "m", None, "as laid")


@pytest.mark.parametrize("rng", [RANGE, {"min": 2.7}, {"max": 3}, {"min": 3, "max": 4}, {"min": "circa 3", "max": 4}])
@pytest.mark.parametrize("quale", ["height", "definition", "absolute_time_start", "my_own_property"])
def test_rdf_comes_back(rng, quale):
    from rdflib import RDF, Graph as Rdf, Namespace
    from s3dgraphy.importer.rdf_importer import import_rdf
    crm = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    g = _g(quale=quale, range=dict(rng), description="as laid")
    ttl = api.project_ttl(g)
    store = Rdf().parse(data=ttl, format="turtle")
    low, high = (list(store.subject_objects(crm[p])) for p in ("P90a_has_lower_value_limit",
                                                              "P90b_has_upper_value_limit"))
    assert [o.toPython() for _, o in low] == [rng[k] for k in ("min",) if k in rng]
    assert [o.toPython() for _, o in high] == [rng[k] for k in ("max",) if k in rng]
    prop = (low or high)[0][0]
    assert (prop, RDF.type, crm.E54_Dimension) in store
    assert not list(store.objects(prop, crm.P90_has_value))       # the description is no value
    assert len(list(store.objects(prop, crm.P91_has_unit))) == 1
    p = _p(import_rdf(ttl)[0][0])
    # MICRO-SMK4: metres on a quale whose default they are (height) are the unit
    # of the graph and come back unwritten; on any other quale they stay
    assert (range_of(p), p.data.get("unit"), p.value, p.description, p.property_type) == (
        rng, None if quale == "height" else "m", None, "as laid", quale)


def test_the_two_terms_are_in_the_registry():
    for t in ("crm:P90a_has_lower_value_limit", "crm:P90b_has_upper_value_limit"):
        assert cidoc_registry.exists(t)
        assert cidoc_registry.domain_of(t) == ["crm:E54_Dimension"]
        assert cidoc_registry.superproperties(t) == ["crm:P90_has_value"]
    dm = json.loads((CFG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    el = dm["paradata_nodes"]["ParadataNode"]["subtypes"]["PropertyNode"]["properties"]["range"]
    assert el["rdf"]["min"] == "crm:P90a_has_lower_value_limit" and "elevation_min_" in el["description"]
    tr = json.loads((CFG / "datamodel_translations.json").read_text(encoding="utf-8"))["node_elements"]["range"]
    assert tr["label"]["it"] == "Intervallo" and tr["label"]["validated_it"] is False
    assert tr["description"]["validated_it"] is False


@pytest.mark.parametrize("description", ["", "as laid"])
def test_graphml_shows_it_and_brings_it_back(description):
    xml = api.graph_to_graphml(_g(description=description))
    assert "2.70–3.20 m" in xml
    back = api.graphml_to_graph(xml)
    back = back[0] if isinstance(back, tuple) else back
    p = next(n for n in back.nodes if getattr(n, "node_type", "") == "property" and n.name == "height")
    assert (range_of(p), p.data.get("unit"), p.value, p.description) == (RANGE, "m", None, description)


def test_the_table_has_the_text_and_the_unit():
    from s3dgraphy.exporter.unified_xlsx_exporter import UnifiedXLSXExporter
    ex = UnifiedXLSXExporter(_g(description="as laid"))
    ex._build_units_rows()
    row = next(r for r in ex._build_claims_rows() if "height" in r)
    assert "2.70–3.20" in row and "m" in row and "as laid" not in row


def test_the_other_readers_show_the_text(tmp_path):
    from s3dgraphy.em.graph import GraphView
    from s3dgraphy.exporter.json_exporter import JSONExporter
    from s3dgraphy.functional_units import uses
    from s3dgraphy.merge.graph_merger import GraphMerger
    from s3dgraphy.narrative.generation import _evidence_brief
    g = _g(description="as laid")
    view = GraphView(g).node("US1").property("height")
    assert (view.value, view.unit, view.range) == ("2.70–3.20", "m", RANGE)
    assert GraphView(g).node("US1").prop("height") == "2.70–3.20"
    assert _evidence_brief(g, "U1")[0]["value"] == "2.70–3.20 m"
    data = JSONExporter(str(tmp_path / "x.json"))._prepare_node_data(_p(g))
    assert data["value"] == "2.70–3.20 m" and data["data"]["range"] == RANGE
    assert GraphMerger._pn_display_value(_p(g)) == "2.70–3.20"
    # a table imported over the graph brings the text back: the same claim, no conflict
    assert GraphMerger().compare(g, _g(range=None, value="2.70–3.20")) == [] or all(
        c.conflict_type != "qualia_changed" for c in GraphMerger().compare(g, _g(range=None, value="2.70–3.20")))
    assert uses(_g(quale="use"), "U1")[0]["value"] == "2.70–3.20 m"


def test_the_row_of_the_unit():
    from s3dgraphy.unit_row import RowReader, property_columns
    col, names = next((c, n) for c, n in sorted(property_columns().items()) if n)
    g = _g(quale=names[0], description="as laid")
    assert RowReader(g).properties(g.find_node_by_id("U1"))[col] == "2.70–3.20"


def test_a_property_as_a_source():
    from s3dgraphy.nodes.extractor_node import ExtractorNode
    from s3dgraphy.property_source import diagnose, message
    g = _g()
    g.add_node(ExtractorNode("X9", "reads it"))
    api.read_property(g, "X9", "P1")
    x, p = g.find_node_by_id("X9"), _p(g)
    assert (x.data["read_value"], x.data["read_unit"]) == (RANGE, "m") and diagnose(g) == []
    p.data.update(range={"min": 270, "max": 320}, unit="cm")            # the same quantity
    assert diagnose(g) == []
    p.data["range"] = {"min": 270, "max": 330}
    (said,) = diagnose(g)
    assert said["code"] == "source_changed" and said["current"] == "270–330"
    assert "2.70–3.20 m" in message(said) and "270–330 cm" in message(said)
    drop_range(p)
    p.value = 3
    assert [r["code"] for r in diagnose(g)] == ["source_changed"]


# ── 1 · who wants one number ────────────────────────────────────────────────

def test_a_combiner_says_it_and_takes_no_middle():
    from s3dgraphy.annotation import combiners as C
    from s3dgraphy.geometry.proxy_recipe import property_measure
    g = _g()
    values, _, missing = C._read(g, [{"quale": "height", "property": "P1"}])
    assert values == [] and missing == ["height (a range, 2.70–3.20 m: one number is needed)"]
    assert property_measure(_p(g)) == (None, "m")


def test_a_proxy_refuses_a_range():
    from s3dgraphy.geometry.proxy_recipe import _correct, _plan_measures, measure_conflicts
    g = _g()
    m = [{"quale": "height", "value": 3, "unit": "m", "source": {"kind": "property", "property_id": "P1"}}]
    assert measure_conflicts(g, "U1", m)[0]["unit_value"] == "2.70–3.20"
    with pytest.raises(ValueError, match="is a range"):
        _plan_measures(g, "U1", [dict(m[0], value=None)], {}, [])
    with pytest.raises(ValueError, match="is a range"):
        _plan_measures(g, "U1", m, {"height": "use_unit"}, [])
    _correct(g, _p(g), 3, "m")
    assert range_of(_p(g)) is None and _p(g).value == 3


@pytest.mark.parametrize("description", ["", "1200"])
def test_a_year_in_a_range_is_not_used_and_said(description):
    from s3dgraphy.spatiotemporal import own_time
    g = _g(quale="absolute_time_start", unit=None, range={"min": 10, "max": 20}, description=description)
    said = []
    assert g.chronology(warnings=said)["U1"]["start"] == -100                # its epoch
    assert [w for w in said if w.startswith("[chronology range]")] and own_time(
        g, g.find_node_by_id("U1"), "absolute_time_start") is None


def test_a_height_in_a_range_is_not_used():
    from s3dgraphy.extractors_space import _heights
    from s3dgraphy.readings import _num, index, readings_of
    g = _g(quale="elevation_max_absolute")
    assert _heights(index(g), "X1") == {"elevation_max_absolute": None}
    assert _num(readings_of(g, "X1")["elevation_max_absolute"]["value"]) is None


def test_who_replaces_the_value_takes_the_range_away():
    from s3dgraphy.readings import _put
    g = _g()
    _put(g, "P1", "height", 3.0)
    assert range_of(_p(g)) is None and _p(g).value == 3.0 and _rules(g) == []


def test_the_example_of_the_ceiling():
    g = EVENT.graph()
    p = g.find_node_by_id("VSF1_height")
    assert (range_text(range_of(p), p.data["unit"]), p.value) == ("2,70–3,20 m", None)
    assert api.range_warnings(g) == []


# ── 2 · the epoch of the event ──────────────────────────────────────────────

@pytest.mark.parametrize("name, unit, epochs", [
    ("start and end: in progress between the two", "VSF1", ["roman", "late"]),
    ("a real unit is closed the same way", "US1", ["roman", "late"]),
    ("a BR linked to the event closes the unit", "US1", ["roman", "late"]),
    ("the event begins exactly with an epoch: the older is not in it", "VSF1", ["roman"]),
    ("the event begins with an epoch, by a BR", "US1", ["roman"]),
    ("the event begins with an epoch, by a BR without epoch", "US1", ["roman"]),
    ("the newer is born two epochs later: every epoch up to the event", "VSF1", ["roman", "late"]),
    ("a chain: two events, three units", "USM2", ["late", "medieval"]),
    ("an event without dates: as after COL6", "VSF1", ["roman"]),
    ("the event after the epoch of the newer: set aside, said", "VSF1", ["roman"]),
    ("an end written on the older is kept, and said", "VSF1", ["roman"])])
def test_the_older_is_there_until_the_event(name, unit, epochs):
    g, _ = api.load_emjson({"version": "1.0", "active_graph_id": "g1",
                            "graphs": {"g1": json.loads(json.dumps(PASSAGE[name]["graph"]))}})
    edges = sorted(e.edge_id for e in g.edges)
    assert life_table(g)[unit]["epochs"] == epochs
    rec = next(r for r in api.epoch_instances(g, unit) if r["id"] == unit)
    assert rec["epochs"] == epochs and rec["written_epochs"] == ["roman" if unit != "USM2" else "late"]
    for ep in ("roman", "late", "medieval", "today"):
        there = epoch_presence(g, ep)
        assert (unit in there["born"] or unit in [s["id"] for s in there["survive"]]) == (ep in epochs)
    assert sorted(e.edge_id for e in g.edges) == edges


def test_the_ceiling_is_seen_in_the_epoch_it_falls_in():
    g = EVENT.graph()
    assert life_table(g)["VSF1"]["epochs"] == ["EP1", "EP2"]
    assert [s["id"] for s in epoch_presence(g, "EP2")["survive"]] == ["VSF1"]
