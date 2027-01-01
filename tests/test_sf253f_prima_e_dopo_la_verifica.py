"""MICRO-SF253f (E.D., 1 Jan 2027, 09:10) · before and after the check. BEFORE, the
author of what a model wrote is the model, «not verified», and the general author
(or the author inherited) does not cover it: for that node the inheritance stops.
Who launched it, when a person did, is an author beside it; an automatic process
leaves the model alone, and that is no defect. Who checks becomes an author, or a
coauthor beside who launched it, of that node only. AFTER, the authors are persons
and the model is ``supported_by``. The unit and its other properties stay of the
general author."""
import pytest

from s3dgraphy import api, data_to_nodes as D
from s3dgraphy.ai_validation import is_unvalidated_ai, models_without_person
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.resolvers import get_rule, resolve
from test_sf253b_l_autore_dei_nodi import ADA, BRU, DAY, GEN, QWEN, _authors, _converted, _load, _node, _room

MODEL = "qwen3-8b"
ANNA = ADA


def _support(g, node_id):
    return [g.find_node_by_id(i).name for i in D.authors_of(g, node_id)["supported_by"]]


def _person(g, orcid, name):
    return D.ensure_author(g, orcid, name).node_id


def _the_model_writes_a_property(launched_by=None):
    """A unit of the general author with 3 properties; a model writes a fourth."""
    g = _load(_room(n=3))
    ai = D.ensure_ai_author(g, MODEL).node_id
    g.add_node(PropertyNode("P9", name="q9", property_type="q9", value="said by a model"))
    g.add_edge("US1_P9", "US1", "P9", "has_property")
    who = None if launched_by is None else _person(g, launched_by, "Anna")
    api.mark_ai_assisted(g, "P9", by=ai, used_by=who)
    return g


def _the_rest_is_of_the_general_author(g):
    return _authors(g, "US1") == {GEN} and all(_authors(g, f"P{k}") == {GEN} for k in range(3))


def _no_defect(g):
    return not [w for w in api.validate(g)["warnings"] if "model" in w and "person" in w]


def test_an_automatic_process_the_model_is_the_author_and_not_verified():
    g = _the_model_writes_a_property()
    said = D.authors_of(g, "P9")
    assert _authors(g, "P9") == {MODEL} and said["unverified"] and said["inherited"] == []
    assert GEN not in _authors(g, "P9") and _support(g, "P9") == []
    assert is_unvalidated_ai(g.find_node_by_id("P9"))
    assert resolve(g, g.find_node_by_id("P9"), get_rule("author")) == MODEL
    assert _no_defect(g) and [r["node"] for r in models_without_person(g)] == ["P9"]
    assert any(i.startswith("[not verified]") and "(P9)" in i for i in api.validate(g)["info"])
    assert _the_rest_is_of_the_general_author(g)


def test_anna_launches_it_the_model_and_anna_not_verified():
    g = _the_model_writes_a_property(launched_by=ANNA)
    said = D.authors_of(g, "P9")
    assert _authors(g, "P9") == {MODEL, ANNA} and said["unverified"] and _support(g, "P9") == []
    assert models_without_person(g) == [] and _no_defect(g)
    assert _the_rest_is_of_the_general_author(g)


@pytest.mark.parametrize("sign", [api.validate_ai, api.verify])
def test_bruno_checks_anna_and_bruno_the_model_supports(sign):
    g = _the_model_writes_a_property(launched_by=ANNA)
    bruno = _person(g, BRU, "Bruno")
    sign(g, "P9", bruno, at=DAY.format(5))
    said = D.authors_of(g, "P9")
    assert _authors(g, "P9") == {ANNA, BRU} and not said["unverified"] and _support(g, "P9") == [MODEL]
    assert g.find_node_by_id("P9").data["validated_by"] == bruno
    assert MODEL not in resolve(g, g.find_node_by_id("P9"), get_rule("author"))
    assert _the_rest_is_of_the_general_author(g)
    again = api.load_emjson(api.graph_to_emjson(g))[0]
    assert _authors(again, "P9") == {ANNA, BRU} and _support(again, "P9") == [MODEL]


def test_an_automatic_process_then_bruno_checks_bruno_alone():
    g = _the_model_writes_a_property()
    api.validate_ai(g, "P9", _person(g, BRU, "Bruno"), at=DAY.format(5))
    assert _authors(g, "P9") == {BRU} and _support(g, "P9") == [MODEL]
    assert models_without_person(g) == [] and _the_rest_is_of_the_general_author(g)


def test_the_conversion_says_the_same():
    """StratiField: ``created_by`` is who launched the sheet; none, an automatic process."""
    def room(launched_by, box0):
        r = _room(n=2, box0=box0, box1={"by": "human"})
        data = _node(r, "P0")["data"]
        data.pop("created_by")
        if launched_by:
            data["created_by"] = launched_by
        return _converted(r)

    auto = room(None, QWEN)
    assert _authors(auto, "P0") == {MODEL} and _authors(auto, "P1") == _authors(auto, "US1") == {GEN}
    assert _authors(room(ANNA, QWEN), "P0") == {MODEL, ANNA}
    checked = {**QWEN, "validated_by": BRU, "validated_at": DAY.format(4)}
    for launched_by, authors in ((None, {BRU}), (ANNA, {ANNA, BRU})):
        g = room(launched_by, checked)
        assert _authors(g, "P0") == authors and _support(g, "P0") == [MODEL]
        assert _authors(g, "US1") == {GEN}


def test_who_changes_without_checking_stays_a_reviser():
    g = _the_model_writes_a_property()
    D.add_reviser(g, "P9", _person(g, BRU, "Bruno"), field="value")
    assert D.authors_of(g, "P9")["revisers"] == [_person(g, BRU, "Bruno")]
    assert _authors(g, "P9") == {MODEL} and is_unvalidated_ai(g.find_node_by_id("P9"))
