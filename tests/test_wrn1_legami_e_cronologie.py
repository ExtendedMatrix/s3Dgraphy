"""MICRO-WRN1 (E.D., 29 December 2026): the bonds and the sequence that
contradict each other, and the date outside the first epoch, are said by the
validation. s3dgraphy.temporal.contradictions, api.time_records, api.validate."""

import importlib.util
import json
import os

import pytest

from s3dgraphy import api
from s3dgraphy.temporal.contradictions import time_contradictions, units_outside_first_epoch

FIX = os.path.join(os.path.dirname(__file__), "fixtures")
PARITY = os.path.join(FIX, "time-records-parity.json")

_spec = importlib.util.spec_from_file_location(
    "make_time_records_parity", os.path.join(FIX, "make_time_records_parity.py"))
mk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mk)

with open(PARITY, encoding="utf-8") as _fh:
    TEXT = _fh.read()
CASES = {c["name"]: c for c in json.loads(TEXT)["cases"]}


def graph_of(section):
    return api.load_emjson({"header": {"format": "em.json", "version": "1.1"}, "graph": section})[0]


def study(units, *edges):
    return graph_of({"graph_id": "g", "name": "g", "nodes": mk.units(units), "edges": [mk.E(*e) for e in edges]})


BASILICA = ("USM36 USM44 USM46 USM52 USM53", ("USM44", "is_after", "USM53"), ("USM46", "bonded_to", "USM44"),
            ("USM46", "bonded_to", "USM52"), ("USM36", "bonded_to", "USM52"), ("USM36", "bonded_to", "USM53"))


def test_the_parity_fixture_is_what_its_generator_writes():
    assert TEXT == mk.text()


def test_the_whole_chain_is_said_once():
    (r,) = time_contradictions(study(*BASILICA))
    assert (r["code"], r["level"]) == ("time.contemporary_and_ordered", "error")
    chain = "USM44 = USM46 = USM52 = USM36 = USM53"
    assert chain in r["message"] and chain in r["message_en"]
    assert set(r["nodes"]) == {"USM36", "USM44", "USM46", "USM52", "USM53"}
    assert [s["rel"] for s in r["chain"]] == ["after"] + ["same"] * 4
    assert all(s["edges"][0]["id"] for s in r["chain"])


@pytest.mark.parametrize("order", ["is_after", "cuts", "overlies", "fills", "abuts"])
@pytest.mark.parametrize("same", ["bonded_to", "equals", "has_same_time", "is_bonded_to", "is_physically_equal_to"])
def test_every_relation_the_datamodel_puts_in_time_counts(order, same):
    (r,) = time_contradictions(study("A B", ("A", order, "B"), ("B", same, "A")))
    assert r["code"] == "time.contemporary_and_ordered"


@pytest.mark.parametrize("name, codes", [
    ("nothing wrong", []), ("the bonds alone contradict nothing", []),
    ("contrasts_with says nothing in time", []), ("a removed relation is not read", []),
    ("two contradictions apart: two records", ["time.contemporary_and_ordered"] * 2),
    ("one bond, two sequences that lean on it: one record, the other relations counted",
     ["time.contemporary_and_ordered"]),
    ("the order alone goes round", ["time.order_cycle"]),
    ("a cycle, and a bond that hangs on it: the cycle is said, once", ["time.order_cycle"])])
def test_one_record_for_one_contradiction(name, codes):
    assert [r["code"] for r in CASES[name]["expect"]] == codes


def test_a_removed_unit_is_not_read():
    g = study("A B", ("A", "is_after", "B"), ("A", "bonded_to", "B"))
    g.find_node_by_id("B").data = {"removed": {"ts": "2026-12-29T10:00:00Z", "by": "x"}}
    from s3dgraphy.dissemination import is_removed_node
    assert is_removed_node(g.find_node_by_id("B"))
    assert time_contradictions(g) == []


def test_a_unit_after_itself():
    g = study("A")
    from s3dgraphy.edges.edge import Edge
    g.edges.append(Edge("loop", "A", "A", "is_after"))
    (r,) = time_contradictions(g)
    assert r["code"] == "time.order_cycle" and r["cures"][0]["edges"] == ["loop"]


@pytest.mark.parametrize("name", [n for n, c in CASES.items() if any("chain" in r for r in c["expect"])])
def test_a_cure_does_what_it_says(name):
    """Each cure applied by hand to a copy: with ``resolves`` nothing is left of
    that knot; a change never leaves its own chain standing."""
    section = CASES[name]["graph"]
    for rec in CASES[name]["expect"]:
        for cure in rec["cures"]:
            edges = []
            for e in section["edges"]:
                if e["id"] not in cure["edges"]:
                    edges.append(e)
                elif cure["action"] == "reverse":
                    edges.append({**e, "source": e["target"], "target": e["source"]})
                elif cure["action"] == "change":
                    edges.append({**e, "source": cure["source"], "target": cure["target"],
                                  "edge_type": cure["edge_type"]})
            left = [r for r in time_contradictions(graph_of({**section, "edges": edges}))
                    if set(r["knot"]) & set(rec["knot"])]
            if name.startswith("a cycle, and a bond"):
                continue        # the bond is asked again once the cycle is cured
            assert (left == []) == cure["resolves"], cure["label"]


def test_the_validation_says_the_contradiction_as_an_error_and_changes_nothing():
    g = study(*BASILICA)
    before = json.dumps(api.graph_to_emjson(g)["graph"], sort_keys=True, default=str)
    out = api.validate(g)
    assert out["ok"] is False
    said = [i for i in out["issues"] if i.startswith("[time.contemporary_and_ordered]")]
    assert said == [api.record_sentence(out["records"][0])] and said[0].endswith("(USM44)")
    assert not any("time." in w for w in out["warnings"])
    assert json.dumps(api.graph_to_emjson(g)["graph"], sort_keys=True, default=str) == before


def test_the_date_outside_the_first_epoch_is_a_warning():
    """The rule and the cases of EMStudio's check-pt150-page, and two more."""
    g = graph_of(CASES["the date and the first epoch (check-pt150-page)"]["graph"])
    rows = {r["node"]: r for r in units_outside_first_epoch(g)}
    assert set(rows) == {"US1", "US3", "US5", "USV8", "SF9", "US13", "US14"}
    r = rows["US1"]
    assert r["message"] == ("US1 comincia nel 450, fuori da roman (0–300), la sua prima epoca: "
                            "cambia l'epoca o la data")
    assert r["message_en"] == ("US1 begins in 450, outside roman (0–300), its first epoch: "
                               "change the epoch or the date")
    assert r["holding"] == ["EP_L2", "EP_L"] and rows["USV8"]["holding"] == []
    assert [c["action"] for c in r["cures"]] == ["change_epoch", "change_epoch", "change_date"]
    out = api.validate(g)
    assert out["ok"] is True and out["issues"] == []
    assert sum(w.startswith("[time.date_outside_first_epoch]") for w in out["warnings"]) == 7


def test_the_study_of_the_tests_is_clean():
    with open(os.path.join(FIX, "TempluMare.em.json"), encoding="utf-8") as fh:
        assert api.time_records(api.load_emjson(json.load(fh))[0]) == []
