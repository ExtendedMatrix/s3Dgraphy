"""MICRO-COL9 (E.D., 28 Dec 2026, 11:36): the library and the app give one
answer — the epochs a unit lives in, and the models it is visible in."""
from __future__ import annotations

import importlib.util
import json
import pathlib

import pytest

from s3dgraphy import api
from s3dgraphy.resolvers.provenance import EdgeIndex
from s3dgraphy.spatiotemporal import geometry_source
from s3dgraphy.unit_life import unit_life
from s3dgraphy.visible_in import is_model, models_showing, units_visible_in

FIX = pathlib.Path(__file__).parent / "fixtures"


def _cases(name):
    return {c["name"]: c for c in json.loads((FIX / name).read_text(encoding="utf-8"))["cases"]}


def _load(graph):
    return api.load_emjson({"version": "1.0", "active_graph_id": "g1",
                            "graphs": {"g1": json.loads(json.dumps(graph))}})[0]


CHAINS, MODELS = _cases("epoch-instances-parity.json"), _cases("models-showing-parity.json")
STALE = "the moved unit no longer lives in the epochs still written on it"


def test_the_moved_unit_lives_until_the_new_one_and_the_written_epochs_stay_readable():
    g = _load(CHAINS[STALE]["graph"])
    before = [(e.edge_id, e.edge_source, e.edge_type, e.edge_target) for e in g.edges]
    old, new = api.epoch_instances(g, "US12")
    assert (old["epochs"], old["written_epochs"]) == (["roman"], ["roman", "late", "today"])
    assert (new["epochs"], new["written_epochs"]) == (["late", "today"], ["late"])
    assert [(e.edge_id, e.edge_source, e.edge_type, e.edge_target) for e in g.edges] == before


@pytest.mark.parametrize("name", list(CHAINS))
def test_every_shared_chain_says_the_computed_life(name):
    g = _load(CHAINS[name]["graph"])
    rows = api.epoch_instances(g, CHAINS[name]["ask"])
    for r in rows:
        assert r["epochs"] == (unit_life(g, r["id"])["epochs"] or r["written_epochs"])
        assert geometry_source(g, r["id"]) == r["geometry_from"]
    assert api.epoch_instances(g, CHAINS[name]["ask"], index=EdgeIndex(g)) == rows


def test_what_is_lived_and_what_is_only_written():
    def said(name):
        row = CHAINS[name]["expect"][0]
        return row["epochs"], row["written_epochs"]
    assert said("born in one epoch: the old one is there only") == (["late"], ["late", "today"])
    assert said("a virtual unit lives in its epoch: the survival written is not lived") == (["roman"], ["roman", "late"])
    assert said("closed by a continuity: the epochs between are lived") == (["roman", "late"], ["roman", "today"])
    assert said("no birth epoch: what is written is its only word") == (["late"], ["late"])
    assert said("a survival written towards an epoch without dates is lived: it is the only word") == \
        (["roman", "late", "today", "undated"], ["roman", "undated", "today"])      # MICRO-COL12


def test_a_functional_unit_has_no_life_of_its_own_only_what_is_written():
    g = _load({"graph_id": "g1", "name": "g", "nodes": [
        {"id": "a", "node_type": "EpochNode", "name": "a", "data": {"start_time": 0, "end_time": 100}},
        {"id": "b", "node_type": "EpochNode", "name": "b", "data": {"start_time": 100, "end_time": 200}},
        {"id": "FU", "node_type": "FunctionalUnitNodeGroup", "name": "FU", "data": {}}], "edges": [
        {"id": "1", "source": "FU", "target": "a", "edge_type": "has_first_epoch"},
        {"id": "2", "source": "FU", "target": "b", "edge_type": "survive_in_epoch"}]})
    (r,) = api.epoch_instances(g, "FU")
    assert r["epochs"] == r["written_epochs"] == ["a", "b"]


def test_a_photograph_is_not_a_model():
    c = MODELS["a photograph the unit links is not a model"]
    g = _load(c["graph"])
    assert models_showing(g, "US1") == []
    # asked about the photograph itself, the unit is still said
    assert [r["unit"] for r in units_visible_in(g, "photo")] == ["US1"]
    row = MODELS["everything linked: a model by its type, its RM, its address or its name"]
    assert [m["model"] for m in row["expect"]] == ["said", "glb", "held", "tiles", "blend", "named"]
    assert MODELS["the unit is outlined on a photograph"]["expect"] == []
    assert [m["model"] for m in MODELS["the unit is measured on a model"]["expect"]] == ["glb"]
    assert is_model(g, "RM") and not is_model(g, "US1") and not is_model(g, "nobody")


def test_the_shared_file_is_what_its_script_writes():
    spec = importlib.util.spec_from_file_location("make_models_showing_parity", FIX / "make_models_showing_parity.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert (FIX / "models-showing-parity.json").read_text(encoding="utf-8") == mod.text()


def test_the_italian_sentence_says_ancora_esistente_and_the_status_does_not_change():
    g = _load(CHAINS["a unit outside any chain"]["graph"])
    life = unit_life(g, "US1")
    assert life["status"] == "still_existing"
    assert life["why"] == "viva da roman, nessun continuity → ancora esistente, fino a oggi"
