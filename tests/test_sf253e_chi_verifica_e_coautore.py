"""MICRO-SF253e (E.D., 1 Jan 2027, 08:35) · who checks becomes a COAUTHOR; the
model is an author without responsibility: before the check among the authors,
after it a support (``supported_by``, MICRO-SF253f). Who launched it is the author of the node it wrote
(the rule of ``sign_new``); while nobody checks, the text stays «not verified»;
who checks is ``validated_by`` AND a coauthor of the node checked — only that
node, never the whole unit nor its other properties."""
from s3dgraphy import api, data_to_nodes as D
from s3dgraphy.ai_validation import is_unvalidated_ai
from s3dgraphy.nodes.property_node import PropertyNode
from test_sf253b_l_autore_dei_nodi import ADA, BRU, DAY, _arcs, _authors, _converted, _load, _node, _room, _clocks

MODEL = "qwen3-8b"
ANNA, CARLA = ADA, "0000-0003-1419-2405"


def _support(g, node_id):
    return [g.find_node_by_id(i).name for i in D.authors_of(g, node_id)["supported_by"]]


def _person(g, orcid, name):
    return D.ensure_author(g, orcid, name).node_id


def _anna_launches_the_model_on_the_description():
    """A unit of Anna with 5 properties; the property ``definition`` carries the
    interpretation (its description), which Anna has a model write."""
    g = _load(_room(unit_by=ANNA, n=5))
    D.migrate(g)
    g.add_node(PropertyNode("DEF", name="definition", property_type="definition", value="fossa"))
    g.add_edge("US1_DEF", "US1", "DEF", "has_property")
    ai = D.ensure_ai_author(g, MODEL).node_id
    api.mark_ai_assisted(g, "DEF", by=ai, fields=["description"], used_by=_person(g, ANNA, "Anna"))
    return g


def _unchanged(g):
    return _authors(g, "US1") == {ANNA} and all(_authors(g, f"P{k}") == {ANNA} for k in range(5))


def test_anna_launches_the_model_she_and_the_model_are_the_authors_not_verified():
    g = _anna_launches_the_model_on_the_description()
    assert _arcs(g) == {"US1": {ANNA}, "DEF": {ANNA}}         # MICRO-SF253f: nobody above covers DEF
    assert _authors(g, "DEF") == {MODEL, ANNA} and _support(g, "DEF") == []
    assert is_unvalidated_ai(g.find_node_by_id("DEF"))


def test_bruno_checks_and_becomes_a_coauthor_of_the_description_only():
    for sign in (api.validate_ai, api.verify):
        g = _anna_launches_the_model_on_the_description()
        sign(g, "DEF", _person(g, BRU, "Bruno"), at=DAY.format(5))
        p = g.find_node_by_id("DEF")
        assert p.data["validated_by"] == _person(g, BRU, "Bruno") and p.data["validated_at"] == DAY.format(5)
        assert _arcs(g) == {"US1": {ANNA}, "DEF": {ANNA, BRU}}
        assert _authors(g, "DEF") == {ANNA, BRU} and _support(g, "DEF") == [MODEL]
        assert _unchanged(g) and not is_unvalidated_ai(p)
        roles = {(e.attributes or {}).get("role") for e in g.edges
                 if e.edge_type == "has_author" and e.edge_source == "DEF"
                 and g.find_node_by_id(e.edge_target).node_type == "author"}
        assert roles <= {None, "author"}              # who launched it (None), who checked
        again = _load_doc(api.graph_to_emjson(g))
        assert _authors(again, "DEF") == {ANNA, BRU} and _support(again, "DEF") == [MODEL]


def _load_doc(doc):
    return api.load_emjson(doc)[0]


def test_anna_herself_checks_only_validated_by():
    g = _anna_launches_the_model_on_the_description()
    api.validate_ai(g, "DEF", _person(g, ANNA, "Anna"), at=DAY.format(5))
    assert _arcs(g) == {"US1": {ANNA}, "DEF": {ANNA}} and _authors(g, "DEF") == {ANNA}
    assert not is_unvalidated_ai(g.find_node_by_id("DEF")) and _unchanged(g)


def test_the_model_creates_a_whole_node_launched_by_carla_and_bruno_checks():
    g = _load(_room(unit_by=ANNA, n=1))
    D.migrate(g)
    ai = D.ensure_ai_author(g, MODEL).node_id
    g.add_node(PropertyNode("P9", name="q9", property_type="q9", value="v"))
    g.add_edge("US1_P9", "US1", "P9", "has_property")
    api.mark_ai_assisted(g, "P9", by=ai, used_by=_person(g, CARLA, "Carla"))
    assert _arcs(g)["P9"] == {CARLA}
    api.validate_ai(g, "P9", _person(g, BRU, "Bruno"), at=DAY.format(5))
    assert _arcs(g)["P9"] == {CARLA, BRU}
    assert _authors(g, "P9") == {CARLA, BRU} and _support(g, "P9") == [MODEL]
    assert _authors(g, "US1") == {ANNA}


def test_a_text_kept_on_a_unit_with_properties_gives_no_edge():
    """The description written on the unit itself: an edge there would make Bruno
    the author of the whole unit and of its properties, so only validated_by."""
    room = _room(unit_by=ANNA, n=3, descrizione={"by": "ai", "model": MODEL})
    _node(room, "US1")["data"]["field_clocks"] = _clocks(ANNA, 2, "description", "data.authorship.descrizione")
    g = _converted(room)
    api.validate_ai(g, "US1", _person(g, BRU, "Bruno"), at=DAY.format(5))
    assert g.find_node_by_id("US1").data["validated_by"] == _person(g, BRU, "Bruno")
    assert _arcs(g) == {"US1": {ANNA, MODEL}}
    assert _authors(g, "US1") == {ANNA} and all(_authors(g, f"P{k}") == {ANNA} for k in range(3))


def test_the_conversion_says_the_same():
    checked = {"by": "ai", "model": MODEL, "launched_by": ANNA, "validated_by": BRU, "validated_at": DAY.format(4)}
    g = _converted(_room(unit_by=ANNA, n=2, box0=checked, box1={"by": "human"}))
    assert _arcs(g)["P0"] == {MODEL, ANNA, BRU}
    assert _authors(g, "P0") == {ANNA, BRU} and _authors(g, "P1") == _authors(g, "US1") == {ANNA}


def test_who_changes_without_checking_stays_a_reviser():
    g = _anna_launches_the_model_on_the_description()
    D.add_reviser(g, "DEF", _person(g, BRU, "Bruno"), field="description")
    assert D.authors_of(g, "DEF")["revisers"] == [_person(g, BRU, "Bruno")]
    assert _authors(g, "DEF") == {MODEL, ANNA} and is_unvalidated_ai(g.find_node_by_id("DEF"))


def test_a_text_kept_on_a_unit_without_properties_gives_no_edge_either():
    g = _load(_room(unit_by=ANNA, n=0))
    D.migrate(g)
    ai = D.ensure_ai_author(g, MODEL).node_id
    api.mark_ai_assisted(g, "US1", by=ai, fields=["description"])
    api.verify(g, "US1", _person(g, BRU, "Bruno"), at=DAY.format(5))
    assert _arcs(g) == {"US1": {ANNA}} and _authors(g, "US1") == {ANNA}
