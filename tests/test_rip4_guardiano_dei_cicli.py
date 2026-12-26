"""MICRO-RIP4 (5) · one guardian of cycles in time for everybody:
s3dgraphy.temporal.no_cycle, pure, the twin of EMStudio's no-cycle.ts.

The relations that count are the datamodel's (ordering_edges, same_time_edges
plus has_same_time); a relation is refused when it closes a road with at least
one order; a knot already in the data is left alone; nobody who imports is
blocked. tests/fixtures/no-cycle-parity.json holds the answers both guardians
give (checked against no-cycle.ts, MICRO-RIP4 report: 989 of 989 alike).
"""

from __future__ import annotations

import importlib.util
import json
import os
import random

import pytest

from s3dgraphy.edges.connections_loader import get_connections_datamodel
from s3dgraphy.temporal import (CycleIndex, CycleRefusal, check_relations,
                                would_close_cycle)
from s3dgraphy.temporal.no_cycle import relation_kind, time_relations

FIX = os.path.join(os.path.dirname(__file__), "fixtures")
PARITY = os.path.join(FIX, "no-cycle-parity.json")


def _maker():
    spec = importlib.util.spec_from_file_location(
        "make_no_cycle_parity", os.path.join(FIX, "make_no_cycle_parity.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── the relations that count ─────────────────────────────────────────────────

def test_the_relations_are_the_datamodels():
    dm = get_connections_datamodel()
    k = time_relations()
    assert {n: v[1] for n, v in k.items() if v[0] == "order"} == dm.ordering_edges()
    assert {n for n, v in k.items() if v[0] == "same"} == set(dm.same_time_edges()) | {"has_same_time"}
    for name in ("is_part_of", "changed_from", "contrasts_with", "has_first_epoch",
                 "has_property", "extracted_from"):
        assert relation_kind(name) is None, name
    assert relation_kind("is_before") == ("order", False)
    assert relation_kind("cuts") == ("order", True)


# ── the parity with no-cycle.ts ──────────────────────────────────────────────

def test_the_parity_fixture_is_what_its_generator_writes():
    with open(PARITY, encoding="utf-8") as fh:
        assert fh.read() == _maker().text()


def test_the_guardian_gives_the_answers_of_the_parity_fixture():
    mk = _maker()
    with open(PARITY, encoding="utf-8") as fh:
        fx = json.load(fh)
    for c in fx["cases"]:
        got = check_relations(CycleIndex(c["nodes"], c["edges"]),
                              [tuple(r) for r in c["relations"]])
        assert mk.answer(got) == c["expect"], c["name"]
    rc = fx["random"]
    ix = CycleIndex(rc["nodes"], rc["edges"])
    refused = 0
    for r, want in zip(rc["relations"], rc["expect"]):
        got = mk.answer(check_relations(ix, [tuple(r)]))
        assert got == want, r
        refused += got is not None
    assert refused > 20


# ── the cases, said ──────────────────────────────────────────────────────────

NODES = [{"id": x, "node_type": "US"} for x in "ABCDX"]


def E(s, t, et="is_after", eid=None):
    return {"id": eid or f"{s}_{et}_{t}", "source": s, "target": t, "edge_type": et}


def test_a_direct_contradiction_and_its_sentence():
    r = would_close_cycle({"nodes": NODES, "edges": [E("B", "A")]}, "A", "B")
    assert isinstance(r, CycleRefusal)
    assert (r.kind, r.newer, r.older) == ("order", "A", "B")
    assert r.direct["id"] == "B_is_after_A"
    assert r.sentence() == "A cannot come after B: B already comes after A."
    assert r.units() == ["B", "A"]


def test_a_long_road_said_whole():
    g = {"nodes": NODES, "edges": [E("B", "C"), E("C", "X", "has_same_time"), E("X", "A")]}
    r = would_close_cycle(g, "A", "B")
    assert r.direct is None
    assert r.road_words() == "B → C = X → A"
    assert r.sentence() == "A cannot come after B: B already comes after A — B → C = X → A."
    assert r.as_dict()["road"][1]["rel"] == "same"


def test_contemporary_with_an_older_one():
    r = would_close_cycle({"nodes": NODES, "edges": [E("A", "B"), E("B", "C")]},
                          "C", "A", "has_same_time")
    assert r.kind == "same" and (r.newer, r.older) == ("A", "C")
    assert "cannot be contemporary with" in r.sentence(lambda i: f"US{i}")


def test_a_unit_with_itself():
    assert would_close_cycle({"nodes": NODES, "edges": []}, "A", "A").kind == "self"
    assert would_close_cycle({"nodes": NODES, "edges": []}, "A", "A", "bonded_to").kind == "self"


def test_what_orders_nothing_passes():
    g = {"nodes": NODES, "edges": [E("A", "B")]}
    assert would_close_cycle(g, "B", "A", "is_part_of") is None
    assert would_close_cycle(g, "B", "A", "contrasts_with") is None


def test_a_knot_already_there_is_left_alone_and_a_new_one_refused():
    ix = CycleIndex(NODES, [E("A", "B"), E("B", "A", "is_after", "BA")])
    assert ix.knots() == 1
    assert check_relations(ix, [("A", "B", "cuts")]) is None
    assert check_relations(ix, [("C", "D")]) is None
    assert check_relations(ix, [("B", "C"), ("C", "A")]) is not None


def test_on_a_graph_object_too():
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    g = Graph(graph_id="g")
    for x in ("US1", "US2", "US3"):
        g.add_node(StratigraphicUnit(node_id=x, name=x))
    g.add_edge("e1", "US1", "US2", "is_after")
    g.add_edge("e2", "US2", "US3", "cuts")
    r = would_close_cycle(g, "US3", "US1", "overlies")
    assert r is not None and r.road_words() == "US1 → US2 → US3"
    assert would_close_cycle(g, "US1", "US3") is None
    # pure: nothing written
    assert len(g.edges) == 2


def test_on_an_em_json_document():
    doc = {"header": {"format": "em.json", "version": "1.0"},
           "graph": {"graph_id": "g", "nodes": NODES, "edges": [E("A", "B")]}}
    assert would_close_cycle(doc, "B", "A") is not None


def test_who_imports_is_not_blocked():
    from s3dgraphy.container import parse_container
    from s3dgraphy.diagnostics import detect_stratigraphic_cycles
    doc = {"header": {"format": "em.json", "version": "1.0"},
           "graph": {"graph_id": "g",
                     "nodes": [{"id": x, "node_type": "US", "name": x} for x in "AB"],
                     "edges": [E("A", "B"), E("B", "A")]}}
    c, _ = parse_container(doc)
    g = c.active()
    assert len(g.edges) == 2 and detect_stratigraphic_cycles(g)
    assert CycleIndex.of(g).knots() == 1


@pytest.mark.parametrize("seed", range(8))
def test_refused_exactly_when_a_new_knot_would_be_made(seed):
    """On a graph without knots, a relation is refused iff adding it makes one."""
    rnd = random.Random(seed)
    ids = [f"u{i}" for i in range(25)]
    order = ids[:]
    rnd.shuffle(order)
    rank = {u: i for i, u in enumerate(order)}
    edges = []
    for i in range(40):     # a consistent graph: newer → older by rank
        a, b = rnd.sample(ids, 2)
        if rank[a] < rank[b]:
            a, b = b, a
        et = rnd.choice(["is_after", "cuts", "overlies", "is_before", "has_same_time"])
        if et == "is_before":
            a, b = b, a
        if et == "has_same_time":
            continue
        edges.append(E(a, b, et, f"e{i}"))
    nodes = [{"id": u, "node_type": "US"} for u in ids]
    assert CycleIndex(nodes, edges).knots() == 0
    for _ in range(150):
        s, t = rnd.sample(ids, 2)
        et = rnd.choice(["is_after", "is_before", "has_same_time", "fills", "bonded_to"])
        refused = would_close_cycle({"nodes": nodes, "edges": edges}, s, t, et) is not None
        knotted = CycleIndex(nodes, edges + [E(s, t, et, "new")]).knots() > 0
        assert refused == knotted, (s, t, et)
