"""MICRO-SF253g (E.D., 1 Jan 2027, 12:32) · who launched the model is registered
apart, ``launched_by``: in the mark ``authorship.<box>`` of a room, and in
``ai_assisted`` (``mark_ai_assisted(used_by=)``). ``created_by`` says who created the
node, and does not make them an author of a text a model wrote there. Without
``launched_by`` the author is the model alone, «not verified»."""
import pytest

from s3dgraphy import api, data_to_nodes as D
from s3dgraphy.ai_validation import is_unvalidated_ai, launcher_of
from s3dgraphy.resolvers import get_rule, resolve
from test_sf253b_l_autore_dei_nodi import (ADA, BRU, DAY, GEN, QWEN, _arcs, _authors, _clocks, _converted,
                                           _load, _node, _revisers, _room, _who)

MODEL, ANNA, CARLA = "qwen3-8b", ADA, "0000-0003-1419-2405"


def _support(g, node_id):
    return [g.find_node_by_id(i).name for i in D.authors_of(g, node_id)["supported_by"]]


def _person(g, orcid, name):
    return D.ensure_author(g, orcid, name).node_id


def _old_form(launched_by=None, **mark):
    """Anna created P0 on 1 December; the mark of its box is of a model."""
    mark = {**QWEN, **({"launched_by": launched_by} if launched_by else {}), **mark}
    room = _room(n=2, box0=mark, box1={"by": "human"})
    _node(room, "P0")["data"].update(created_by=ANNA, created_at=DAY.format(1),
                                     field_clocks=_clocks(launched_by or BRU, 9, "description"))
    return _converted(room)


def _new_form(launched_by=CARLA):
    """The same through the library: Anna signs the property she creates, a model
    rewrites it."""
    g = _load(_room(n=2))
    D.migrate(g)
    p = g.find_node_by_id("P0")
    p.data["created_by"] = ANNA
    D.sign_new(g, "P0", _person(g, ANNA, "Anna"))
    assert _authors(g, "P0") == {ANNA}
    ai = D.ensure_ai_author(g, MODEL).node_id
    api.mark_ai_assisted(g, "P0", by=ai, model=MODEL,
                         used_by=None if launched_by is None else _person(g, launched_by, "Carla"))
    return g


@pytest.mark.parametrize("made", [lambda: _old_form(CARLA), _new_form])
def test_anna_creates_carla_launches_the_model_and_carla_are_the_authors(made):
    g = made()
    said = D.authors_of(g, "P0")
    assert _authors(g, "P0") == {MODEL, CARLA} and said["unverified"] and said["supported_by"] == []
    assert is_unvalidated_ai(g.find_node_by_id("P0")) and ANNA not in _revisers(g, "P0")
    assert _who(g, g.find_node_by_id("P0").data["ai_assisted"]["launched_by"]) == CARLA
    text = resolve(g, g.find_node_by_id("P0"), get_rule("author"))
    assert MODEL in text and "Anna" not in text and ANNA not in text
    assert _authors(g, "US1") == _authors(g, "P1") == {GEN}


@pytest.mark.parametrize("made", [lambda: _old_form(CARLA), _new_form])
def test_bruno_verifies_carla_and_bruno_the_model_supports(made):
    g = made()
    api.verify(g, "P0", _person(g, BRU, "Bruno"), at=DAY.format(9))
    assert _authors(g, "P0") == {CARLA, BRU} and _support(g, "P0") == [MODEL]
    assert "Anna" not in D.author_name(g, g.find_node_by_id("P0"))
    again = api.load_emjson(api.graph_to_emjson(g))[0]
    assert _authors(again, "P0") == {CARLA, BRU} and _support(again, "P0") == [MODEL]


def test_a_mark_verified_in_the_room_says_the_same():
    g = _old_form(CARLA, validated_by=BRU, validated_at=DAY.format(9))
    assert _authors(g, "P0") == {CARLA, BRU} and _support(g, "P0") == [MODEL]


def test_a_room_without_launched_by_the_model_alone():
    g = _old_form()
    said = D.authors_of(g, "P0")
    assert _authors(g, "P0") == {MODEL} and said["unverified"] and _arcs(g) == {"P0": {MODEL}}
    assert "launched_by" not in g.find_node_by_id("P0").data["ai_assisted"]
    api.verify(g, "P0", _person(g, BRU, "Bruno"), at=DAY.format(9))
    assert _authors(g, "P0") == {BRU} and _support(g, "P0") == [MODEL]


def test_who_created_and_launched_is_an_author_with_one_edge():
    g = _new_form(launched_by=ANNA)
    assert _authors(g, "P0") == {MODEL, ANNA} and _arcs(g) == {"P0": {ANNA}}


def test_who_created_and_then_verifies_is_an_author():
    g = _new_form()
    api.verify(g, "P0", _person(g, ANNA, "Anna"), at=DAY.format(9))
    assert _authors(g, "P0") == {CARLA, ANNA}


def test_who_created_and_changes_the_text_of_the_model_is_a_reviser():
    g = _old_form(CARLA)
    D.add_reviser(g, "P0", _person(g, ANNA, "Anna"), field="description")
    assert _revisers(g, "P0") == {ANNA} and _authors(g, "P0") == {MODEL, CARLA}


def test_the_mark_alone_is_enough_for_authors_of():
    """``launched_by`` written by a tool with no edge beside it, as an iD."""
    g = _load(_room(n=1))
    D.migrate(g)
    _person(g, CARLA, "Carla")
    ai = D.ensure_ai_author(g, MODEL).node_id
    g.find_node_by_id("P0").data["ai_assisted"] = {"by": ai, "launched_by": CARLA}
    assert _who(g, launcher_of(g, g.find_node_by_id("P0")).node_id) == CARLA
    assert _authors(g, "P0") == {MODEL, CARLA} and _arcs(g) == {}
    api.verify(g, "P0", _person(g, BRU, "Bruno"), at=DAY.format(9))
    assert _authors(g, "P0") == {CARLA, BRU}


def test_a_field_of_the_unit_keeps_who_launched_and_the_unit_its_author():
    mark = {**QWEN, "launched_by": CARLA}
    room = _room(n=1, descrizione=mark, box0={"by": "human"})
    _node(room, "US1")["data"]["field_clocks"] = _clocks(CARLA, 2, "description", "data.authorship.descrizione")
    g = _converted(room)
    marker = g.find_node_by_id("US1").data["ai_assisted"]
    assert marker["fields"] == ["description"] and _who(g, marker["launched_by"]) == CARLA
    assert _authors(g, "US1") == _authors(g, "P0") == {GEN} and _arcs(g) == {"US1": {MODEL}}


def test_a_name_nobody_knows_is_not_made_a_person():
    g = _old_form("somebody")
    assert _authors(g, "P0") == {MODEL} and ("US1", "authorship.box0") in g.said["noted"]
    assert not [n for n in g.get_nodes_by_type("author") if n.name == "somebody"]


def test_the_rdf_attributes_the_text_to_who_launched_it(tmp_path):
    pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    for launched_by in (CARLA, ANNA):
        g = _new_form(launched_by)
        out = RDFExporter(str(tmp_path / "g.ttl"), mode="round_trip").export_single_graph(g)
        assert _authors(RDFImporter().parse(out)[0], "P0") == {MODEL, launched_by}


def test_launched_by_is_declared_in_the_datamodel():
    import json
    from pathlib import Path
    import s3dgraphy
    text = (Path(s3dgraphy.__file__).parent / "JSON_config/s3Dgraphy_node_datamodel.json").read_text("utf-8")

    def found(o):
        if isinstance(o, dict):
            return "ai_assisted.launched_by" in o or any(map(found, o.values()))
        return isinstance(o, list) and any(map(found, o))
    assert found(json.loads(text))
