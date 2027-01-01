"""MICRO-SF253d (E.D., 1 Jan 2027, 08:15) · a model always has beside it a person
who answers for it, and that person is the author: who used the tool, from the
moment the model writes, with the rule of ``sign_new``. Who checks without
changing does an editorial act (``validated_by``); on a field of the unit it
makes no author (MICRO-SF253e: on a property or a whole node, a coauthor);
who changes the text is a reviser. MICRO-SF253f: before the check the model is
an author of what it wrote, beside who launched it; with no person, an
information «not verified», not a warning."""
import pytest

from s3dgraphy import api, data_to_nodes as D
from s3dgraphy.ai_validation import AIValidationError, is_unvalidated_ai, models_without_person
from s3dgraphy.nodes.property_node import PropertyNode
from test_sf253b_l_autore_dei_nodi import (BRU, DAY, GEN, QWEN, _arcs, _authors, _clocks, _converted,
                                           _load, _node, _revisers, _room)

MODEL = "qwen3-8b"


def _support(g, node_id):
    return [g.find_node_by_id(i).name for i in D.authors_of(g, node_id)["supported_by"]]


def _us_described_by_a_model():
    room = _room(n=20, descrizione=QWEN)
    _node(room, "US1")["data"]["field_clocks"] = _clocks(GEN, 2, "description", "data.authorship.descrizione")
    return _converted(room)


def _bruno(g):
    return D.ensure_author(g, BRU, "Bruno").node_id


# ── 1 · the model writes the description of a unit of the general author ─────

def test_the_model_writes_the_description_and_no_author_edge_is_added():
    g = _us_described_by_a_model()
    assert _arcs(g) == {"US1": {MODEL}}                         # the model, a support; no person
    assert _authors(g, "US1") == {GEN} and _support(g, "US1") == [MODEL]
    assert is_unvalidated_ai(g.find_node_by_id("US1"))           # «da controllare»
    assert models_without_person(g) == []


def test_the_same_through_the_api_with_who_used_the_tool():
    g = _load(_room(n=1))
    ai = D.ensure_ai_author(g, MODEL).node_id
    api.mark_ai_assisted(g, "US1", by=ai, fields=["description"], used_by=GEN)
    api.mark_ai_assisted(g, "P0", by=ai, used_by=GEN)             # whole node, the inherited author
    assert _arcs(g) == {"P0": {GEN}}                  # MICRO-SF253f: nobody above covers P0
    assert _authors(g, "US1") == {GEN} and _authors(g, "P0") == {MODEL, GEN}
    assert _support(g, "US1") == [MODEL] and _support(g, "P0") == []


# ── 2 · Bruno checks a field of the unit (MICRO-SF253e: no coauthor on the unit) ─

@pytest.mark.parametrize("sign", [api.validate_ai, api.verify])
def test_who_checks_without_changing_is_validated_by_and_nothing_else(sign):
    g = _us_described_by_a_model()
    before = _arcs(g)
    sign(g, "US1", _bruno(g), at=DAY.format(5))
    assert g.find_node_by_id("US1").data["validated_by"] == _bruno(g)
    assert _arcs(g) == before
    assert all(_authors(g, i) == {GEN} for i in ["US1", *(f"P{k}" for k in range(20))])
    assert _revisers(g, "US1") == set() and not is_unvalidated_ai(g.find_node_by_id("US1"))


# ── 3 · Bruno changes the text ───────────────────────────────────────────────

def test_who_changes_the_text_is_the_reviser_of_the_property_and_the_unit_stays():
    g = _us_described_by_a_model()
    assert D.add_reviser(g, "P3", _bruno(g), field="description") == [_bruno(g)]
    assert _revisers(g, "P3") == {BRU} and _authors(g, "P3") == {GEN}
    assert _authors(g, "US1") == {GEN} and _revisers(g, "US1") == set()


# ── 4 · Bruno uses the tool, the model creates a whole node ──────────────────

def test_who_used_the_tool_is_the_author_of_the_node_the_model_created():
    g = _load(_room(n=1))
    ai = D.ensure_ai_author(g, MODEL).node_id
    g.add_node(PropertyNode("P9", name="q9", property_type="q9", value="v"))
    g.add_edge("US1_P9", "US1", "P9", "has_property")
    api.mark_ai_assisted(g, "P9", by=ai, used_by=_bruno(g))
    assert _arcs(g) == {"P9": {BRU}} and _authors(g, "P9") == {MODEL, BRU} and _support(g, "P9") == []
    assert _authors(g, "US1") == {GEN}


def test_the_conversion_says_the_same_with_launched_by():
    g = _converted(_room(n=2, box0={**QWEN, "launched_by": BRU}, box1={"by": "human"}))
    assert _authors(g, "P0") == {MODEL, BRU} and _support(g, "P0") == []
    assert BRU in _arcs(g)["P0"] and _authors(g, "US1") == {GEN}


def test_who_used_the_tool_is_never_a_model():
    g = _load(_room(n=1))
    ai = D.ensure_ai_author(g, MODEL).node_id
    with pytest.raises(AIValidationError):
        api.mark_ai_assisted(g, "P0", by=ai, used_by=ai)


# ── 5 · a node written by a model no person launched (MICRO-SF253f) ─────────

def test_a_model_without_a_person_is_its_author_and_an_information_not_a_warning():
    g = _converted(_room(unit_by="", n=2, general=None, box0=QWEN, box1={"by": "human"}))
    assert _authors(g, "P0") == {MODEL} and _support(g, "P0") == []
    assert [r["node"] for r in models_without_person(g)] == ["P0"]
    report = api.validate(g)
    assert not [w for w in report["warnings"] if "model without a person" in w]
    said = [w for w in report["info"] if w.startswith("[not verified]")]
    assert len(said) == 1 and "(P0)" in said[0]
    assert g.get_nodes_by_type("author") == []


def test_the_information_goes_when_a_person_verifies():
    g = _converted(_room(unit_by="", n=2, general=None, box0=QWEN, box1={"by": "human"}))
    D.set_author(g, "US1", BRU)                       # an author above does not cover it
    assert [r["node"] for r in models_without_person(g)] == ["P0"]
    api.validate_ai(g, "P0", _bruno(g), at=DAY.format(5))
    assert models_without_person(g) == [] and _authors(g, "P0") == {BRU} and _support(g, "P0") == [MODEL]
