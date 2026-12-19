"""MICRO-PT73 · fase 2 di PT71: l'AI fuori da E39, e una persona = un nodo.

4. em:Author ⊂ prov:Agent soltanto; AuthorAINode mappato su prov:SoftwareAgent,
   senza E39 — e SENZA ricadere su E21 Person per eredità Python.
5. (a) stesso iD persistente → automatico, un nodo; (b) solo il nome → una
   proposta, nessuna fusione; la conferma → un nodo, con chi e quando.
"""

import pytest

from s3dgraphy import api, cidoc_entities as ce, cidoc_registry
from s3dgraphy import person_identity as pi
from s3dgraphy.graph import REQUESTED_EDGE_TYPE, Graph
from s3dgraphy.nodes import StratigraphicUnit
from s3dgraphy.nodes.author_node import AuthorAINode, AuthorNode

ANNA, BRUNO = "0000-0002-1825-0097", "0000-0001-5109-3700"
KEEPER = "crm:P49_has_former_or_current_keeper"
P48 = "crm:P48_has_preferred_identifier"


# ── 4 · l'AI fuori da E39 ────────────────────────────────────────────────────

def test_4_an_ai_author_has_no_cidoc_class_and_not_the_parent_s_e21():
    assert ce.classes_of_type("author_ai") == ()
    assert ce.classes_of_type("author") == ("crm:E21_Person",)
    ok, why = ce.relation_verdict("US", "author_ai", KEEPER)
    assert not ok and "no CIDOC class" in why
    assert ce.relation_verdict("US", "author", KEEPER)[0]


def test_4_the_registry_no_longer_answers_an_ai_for_e39_nor_for_e77():
    e39 = cidoc_registry.em_types_for("crm:E39_Actor")
    assert e39["em_types"] == [] and e39["cidoc_direct"]
    assert [v["em_type"] for v in e39["em_types_via_subclass"]] == ["AuthorNode", "CommunityNode"]
    e77 = cidoc_registry.em_types_for("crm:E77_Persistent_Item")
    assert all(v["em_type"] != "AuthorAINode" for v in e77["em_types_via_subclass"])


def test_4_the_mapper_offers_the_ai_for_a_software_agent():
    cat = {e["cidoc"]: e for e in api.mapping_target_catalog()}
    assert cat["prov:SoftwareAgent"]["em_type"] == "AuthorAINode"
    assert "AuthorAINode" not in __import__("s3dgraphy.mappings.authoring",
                                            fromlist=["x"]).NOT_A_DEFAULT


def test_4_the_rdf_types_of_an_ai_author_in_the_sample_files():
    import os
    here = os.path.join(os.path.dirname(__file__), "fixtures", "vitruvio")
    for name in ("vitruvio_publish.ttl", "vitruvio_round_trip.ttl"):
        text = open(os.path.join(here, name), encoding="utf-8").read()
        block = text.split("/node/claude> a ", 1)[1].split(" ;", 1)[0]
        assert "crm:E39_Actor" not in block and "prov:SoftwareAgent" in block, name
        assert "em:AIAuthor" in block


# ── 5a · lo stesso iD: automatico ────────────────────────────────────────────

def _graph():
    g = Graph("pt73b")
    g.add_node(StratigraphicUnit("u1", "US1"))
    g.add_node(AuthorNode("ed", name="Mario", orcid=ANNA, surname="Rossi"))
    ce.ensure_entity(g, "Mario Rossi", "crm:E21_Person", node_id="p1")
    ce.relate(g, "u1", KEEPER, "p1")
    return g


def _give_id(g, node_id, text, ident_id="id1"):
    ce.ensure_entity(g, text, "crm:E42_Identifier", node_id=ident_id)
    ce.relate(g, node_id, P48, ident_id)


@pytest.mark.parametrize("form", [ANNA, f"https://orcid.org/{ANNA}", f"orcid:{ANNA.replace('-', '')}"])
def test_5a_the_same_orcid_makes_one_node(form):
    g = _graph()
    g.add_edge("u1__has_author__p1", "u1", "p1", "has_author")   # asked before
    _give_id(g, "p1", form)
    out = pi.identify_by_persistent_id(g)
    assert [o["merged"] for o in out] == [True] and out[0]["ids"] == [f"orcid:{ANNA}"]
    assert g.find_node_by_id("p1") is None
    types = {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges}
    assert ("u1", KEEPER, "ed") in types and ("u1", "has_author", "ed") in types
    assert ("ed", P48, "id1") in types
    assert all(REQUESTED_EDGE_TYPE not in e.attributes for e in g.edges)
    assert pi.identify_by_persistent_id(g) == [], "twice is once"


def test_5a_viaf_isni_wikidata_on_both_sides():
    for left, right in [("https://viaf.org/viaf/12345", "viaf:12345"),
                        ("isni:0000 0001 2345 6789", "https://isni.org/isni/0000000123456789"),
                        ("https://www.wikidata.org/wiki/Q42", "wd:q42")]:
        g = _graph()
        _give_id(g, "p1", left, "i1")
        _give_id(g, "ed", right, "i2")
        out = pi.identify_by_persistent_id(g)
        assert out and out[0]["merged"], left


def test_5a_an_id_of_two_authors_is_ambiguous_and_left_alone():
    g = _graph()
    g.add_node(AuthorNode("ed2", name="M.", orcid=ANNA, surname="R."))
    _give_id(g, "p1", ANNA)
    out = pi.identify_by_persistent_id(g)
    assert out == [{"entity": "p1", "authors": ["ed", "ed2"], "ids": [f"orcid:{ANNA}"],
                    "merged": False, "reason": "the same iD names two authors"}]
    assert g.find_node_by_id("p1") is not None


def test_5a_an_isni_is_not_an_orcid_and_a_group_is_not_a_person():
    g = _graph()
    _give_id(g, "p1", f"isni:{ANNA}")          # same digits, another scheme
    assert pi.identify_by_persistent_id(g) == []
    g2 = _graph()
    ce.ensure_entity(g2, "Rossi & co.", "crm:E74_Group", node_id="grp")
    _give_id(g2, "grp", ANNA)
    assert pi.identify_by_persistent_id(g2) == []


# ── 5b · solo il nome: una proposta ──────────────────────────────────────────

def test_5b_the_name_only_is_a_proposal_and_nothing_moves():
    g = _graph()
    before = len(g.nodes), len(g.edges)
    assert pi.identify_by_persistent_id(g) == []
    cands = pi.same_person_candidates(g)
    assert cands == [{"entity": "p1", "author": "ed", "reason": "same name",
                      "name": "Mario Rossi", "author_name": "Mario"}]
    assert (len(g.nodes), len(g.edges)) == before


def test_5b_two_different_orcids_are_two_people_even_with_one_name():
    g = _graph()
    _give_id(g, "p1", BRUNO)
    assert pi.same_person_candidates(g) == []


def test_5b_accents_case_and_order_of_the_name():
    g = _graph()
    ce.ensure_entity(g, "ROSSI, Mário", "crm:E39_Actor", node_id="p2")
    assert {c["entity"] for c in pi.same_person_candidates(g)} == {"p1", "p2"}


def test_5b_the_confirmation_is_one_node_with_who_and_when():
    g = _graph()
    with pytest.raises(ValueError, match="who confirms"):
        pi.confirm_same_person(g, "p1", "ed", by=None)
    act = pi.confirm_same_person(g, "p1", "ed", by=BRUNO, at="2026-12-19T12:00:00Z")
    assert act["merged"] and act["confirmed_by"] == BRUNO
    assert act["confirmed_at"] == "2026-12-19T12:00:00Z"
    assert g.find_node_by_id("p1") is None
    assert any(e.edge_type == KEEPER and e.edge_target == "ed" for e in g.edges)
    assert pi.same_person_candidates(g) == []


def test_5b_the_api_says_the_same():
    g = _graph()
    assert api.persons_candidates(g) == pi.same_person_candidates(g)
    assert api.persons_identify(g) == []
    assert api.persons_confirm(g, "p1", "ed", by=ANNA)["merged"]
