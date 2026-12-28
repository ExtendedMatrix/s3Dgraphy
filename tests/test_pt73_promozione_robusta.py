"""MICRO-PT73 (E.D., 19 Dec 2026) · la promozione robusta.

PT71 aveva misurato che la promozione di un'entità CIDOC ad autore NON era
deterministica in due casi: (c) l'ordine «attacca has_author / promuovi» dava
due grafi, (d) una promozione incrociata con una modifica dello stesso nodo
nello stesso secondo o dopo dava due documenti. E.D. ha scelto i due rimedi:

1. la promozione va in UN SOLO VERSO (entità CIDOC → tipo EM): nella fusione
   del tipo un tipo EM vince su una classe CIDOC senza guardare gli orologi
   (``crdt._merge_type``; il gemello è ``mergeType`` in EMStudio ``crdt.ts``,
   con la fixture di parità ``crdt-parity.json``);
2. l'arco ricorda il tipo chiesto: ``Graph.add_edge`` che declassa un arco EM
   verso un'entità CIDOC scrive il tipo chiesto negli ATTRIBUTI DELL'ARCO
   (``requested_edge_type``), e ``promote()`` rigiudica con quello.

Qui la fase 1 di PT71 è rifatta per intero: identità, idempotenza, ordine con
tutte le permutazioni, convergenza in ogni ordine d'arrivo (anche nello stesso
secondo, anche con un arco attaccato da un altro client prima della
promozione), e il viaggio dell'attributo in em.json.
"""

import copy
import itertools
import json

import pytest

from s3dgraphy import cidoc_entities as ce
from s3dgraphy import crdt
from s3dgraphy.container import content_digest
from s3dgraphy.exporter.emjson_exporter import _edge_payload, _node_payload, build_emjson
from s3dgraphy.graph import REQUESTED_EDGE_TYPE, Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.nodes import StratigraphicUnit
from s3dgraphy.nodes.author_node import AuthorNode

ANNA, BRUNO, CARLA = "0000-0002-1825-0097", "0000-0001-5109-3700", "0000-0003-1415-9269"
ORCID = ANNA
T0 = "2026-12-19T10:00:00Z"
TA = "2026-12-19T11:00:00.100Z"
KEEPER = "crm:P49_has_former_or_current_keeper"
HAS_AUTHOR_ID = "u1__has_author__p1"


def _base(cls="crm:E21_Person"):
    g = Graph("pt73")
    g.add_node(StratigraphicUnit("u1", "US1"))
    ce.ensure_entity(g, "Mario Rossi", cls, node_id="p1")
    return g


def _digest(g):
    nodes = sorted((_node_payload(n) for n in g.nodes), key=lambda p: p["id"])
    edges = sorted((_edge_payload(e) for e in g.edges), key=lambda p: p["id"])
    return json.dumps({"n": nodes, "e": edges}, sort_keys=True, ensure_ascii=False)


# ═══ 1 · la fusione del tipo: un solo verso ═══════════════════════════════

def _p(node_type, stamp, by=ANNA):
    return {"id": "P1", "node_type": node_type,
            "data": {"created_at": T0, "created_by": ANNA,
                     "modified_at": stamp, "modified_by": by}}


@pytest.mark.parametrize("cidoc_stamp,em_stamp", [
    ("2026-12-19T11:30:00Z", "2026-12-19T11:00:00Z"),   # the CIDOC side is newer
    ("2026-12-19T11:00:00Z", "2026-12-19T11:00:00Z"),   # the same stamp
    ("2026-12-19T10:30:00Z", "2026-12-19T11:00:00Z"),   # the EM side is newer
], ids=["cidoc-newer", "same-stamp", "em-newer"])
@pytest.mark.parametrize("cls,em", [("crm:E21_Person", "author"),
                                    ("crm:E39_Actor", "author_ai"),
                                    ("crm:E4_Period", "EpochNode")])
def test_1_an_em_type_beats_a_cidoc_class_whatever_the_clocks(cidoc_stamp, em_stamp, cls, em):
    a, b = _p(cls, cidoc_stamp, BRUNO), _p(em, em_stamp)
    assert crdt.merge_payloads(a, b).payload["node_type"] == em
    assert crdt.merge_payloads(b, a).payload["node_type"] == em
    assert crdt.canonical(crdt.merge_payloads(a, b).payload) == \
        crdt.canonical(crdt.merge_payloads(b, a).payload)


def test_1_between_two_em_types_or_two_classes_the_rule_of_before():
    late, early = "2026-12-19T11:30:00Z", "2026-12-19T11:00:00Z"
    assert crdt.merge_payloads(_p("US", early), _p("USV", late)).payload["node_type"] == "USV"
    assert crdt.merge_payloads(_p("USV", late), _p("US", early)).payload["node_type"] == "USV"
    assert crdt.merge_payloads(_p("crm:E21_Person", early),
                               _p("crm:E74_Group", late)).payload["node_type"] == "crm:E74_Group"
    # under one stamp, the greater name, as before
    assert crdt.merge_payloads(_p("US", early), _p("USV", early)).payload["node_type"] == "USV"


# ═══ 2 · l'arco ricorda il tipo chiesto ═══════════════════════════════════

def test_2_add_edge_towards_a_cidoc_entity_remembers_the_type_asked():
    g = _base()
    e = g.add_edge(HAS_AUTHOR_ID, "u1", "p1", "has_author")
    assert e.edge_type == "generic_connection"
    assert e.attributes == {REQUESTED_EDGE_TYPE: "has_author"}


def test_2_only_an_em_type_asked():
    g = _base()
    g.add_node(StratigraphicUnit("u2", "US2"))
    g.add_node(AuthorNode("a1", "Anna", orcid=ANNA))
    # a refused edge between two EM nodes remembers it too (MICRO-EXT2)
    e = g.add_edge("x", "u2", "a1", "has_first_epoch")
    assert e.edge_type == "generic_connection"
    assert e.attributes == {REQUESTED_EDGE_TYPE: "has_first_epoch"}
    # a name nobody knows is a typo, not a request
    assert g.add_edge("z", "u2", "a1", "has_frist_epoch").attributes == {}
    # a generic_connection asked as such: nothing to remember
    e = g.add_edge("y", "u1", "p1", "generic_connection")
    assert e.attributes == {}


def test_2_promote_judges_the_type_asked_and_forgets_it():
    g = _base()
    g.add_edge(HAS_AUTHOR_ID, "u1", "p1", "has_author")
    _, warnings = ce.promote(g, "p1", "AuthorNode", orcid=ORCID)
    e = g.find_edge_by_id(HAS_AUTHOR_ID)
    assert e.edge_type == "has_author" and e.attributes == {} and not warnings


def test_2_a_request_still_refused_stays():
    g = _base("crm:E39_Actor")
    ce.ensure_entity(g, "Bruno", "crm:E21_Person", node_id="p2")
    g.add_edge("x1", "p2", "p1", "has_author")            # E21 → E39, refused
    _, w = ce.promote(g, "p1", "author")
    e = g.find_edge_by_id("x1")
    assert e.edge_type == "generic_connection"
    assert e.attributes == {REQUESTED_EDGE_TYPE: "has_author"}, "p2 is still CIDOC"
    assert w
    _, w = ce.promote(g, "p2", "author")                   # author → author: refused
    e = g.find_edge_by_id("x1")
    assert e.edge_type == "generic_connection"
    assert e.attributes == {REQUESTED_EDGE_TYPE: "has_author"}, "MICRO-EXT2"


def test_2_the_request_travels_in_em_json():
    g = _base()
    g.add_edge(HAS_AUTHOR_ID, "u1", "p1", "has_author")
    doc = build_emjson(g)
    edge = next(e for e in doc["graph"]["edges"] if e["id"] == HAS_AUTHOR_ID)
    assert edge["attributes"] == {REQUESTED_EDGE_TYPE: "has_author"}
    g2, _ = parse_emjson(doc)
    assert g2.find_edge_by_id(HAS_AUTHOR_ID).attributes == {REQUESTED_EDGE_TYPE: "has_author"}
    ce.promote(g2, "p1", "AuthorNode", orcid=ORCID)
    assert g2.find_edge_by_id(HAS_AUTHOR_ID).edge_type == "has_author"


# ═══ 3 · la fase 1 di PT71, rifatta ═══════════════════════════════════════

# (a) identità
@pytest.mark.parametrize("cls", ["crm:E21_Person", "crm:E39_Actor"])
def test_3a_the_id_the_name_and_every_edge_stay(cls):
    g = _base(cls)
    ce.relate(g, "u1", KEEPER, "p1")
    g.add_edge(HAS_AUTHOR_ID, "u1", "p1", "has_author")
    new, warnings = ce.promote(g, "p1", "AuthorNode", orcid=ORCID)
    assert isinstance(new, AuthorNode) and (new.node_id, new.name) == ("p1", "Mario Rossi")
    assert sorted(e.edge_type for e in g.edges) == sorted([KEEPER, "has_author"])
    assert all(REQUESTED_EDGE_TYPE not in e.attributes for e in g.edges)
    assert not warnings
    assert sum(1 for n in g.nodes if n.node_id == "p1") == 1


# (b) idempotenza
def test_3b_twice_is_once():
    g = _base()
    ce.relate(g, "u1", KEEPER, "p1")
    g.add_edge(HAS_AUTHOR_ID, "u1", "p1", "has_author")
    ce.promote(g, "p1", "AuthorNode", orcid=ORCID)
    once = _digest(g)
    with pytest.raises(ValueError, match="not a CIDOC entity"):
        ce.promote(g, "p1", "AuthorNode", orcid=ORCID)
    assert _digest(g) == once


# (c) l'ordine: quattro operazioni, 24 permutazioni
_OPS = {
    "promote": lambda g: ce.promote(g, "p1", "AuthorNode", orcid=ORCID),
    "relate": lambda g: ce.relate(g, "u1", KEEPER, "p1"),
    "has_author": lambda g: g.add_edge(HAS_AUTHOR_ID, "u1", "p1", "has_author"),
    "describe": lambda g: setattr(g.find_node_by_id("p1"), "description", "costruttore"),
}


def test_3c_four_operations_in_every_order_are_one_graph():
    out = {}
    for perm in itertools.permutations(_OPS):
        g = _base()
        for name in perm:
            _OPS[name](g)
        out.setdefault(_digest(g), []).append(perm)
    assert len(out) == 1, f"{len(out)} graphs over 24 orders"
    g = _base()
    for f in _OPS.values():
        f(g)
    e = g.find_edge_by_id(HAS_AUTHOR_ID)
    assert e.edge_type == "has_author" and REQUESTED_EDGE_TYPE not in e.attributes


# (d) la stanza: ogni ordine d'arrivo, due volte
def _room():
    g = _base()
    ce.relate(g, "u1", KEEPER, "p1")
    sec = {"graph_id": "pt73", "name": "pt73",
           "nodes": [_node_payload(n) for n in g.nodes],
           "edges": [_edge_payload(e) for e in g.edges]}
    for n in sec["nodes"]:
        n.setdefault("data", {}).update(created_at=T0, created_by=ANNA)
    return sec


def _promotion(ts, author, to="AuthorNode", orcid=ORCID):
    g = _base()
    ce.relate(g, "u1", KEEPER, "p1")
    kw = {"orcid": orcid} if to in ("AuthorNode", "author") else {}
    new, _ = ce.promote(g, "p1", to, **kw)
    ops = crdt.ops_for_local_change({"op": "add_node", "node": _node_payload(new), "ts": ts})
    for op in ops:
        op["author"] = author
    return ops


def _edit(field, ts, author, value="Mario Rossi (capomastro)"):
    return crdt.make_op("update_field", node_id="p1", field=field, value=value,
                        ts=ts, author=author)


def _has_author_from_another_copy(ts, author):
    """A client that has NOT seen the promotion attaches has_author to the E21:
    its copy keeps it as generic_connection and remembers the type asked."""
    g = _base()
    e = g.add_edge(HAS_AUTHOR_ID, "u1", "p1", "has_author")
    (op,) = crdt.ops_for_local_change({"op": "add_edge", "edge": _edge_payload(e), "ts": ts})
    op["author"] = author
    return op


def _documents(ops):
    docs = {}
    for perm in itertools.permutations(range(len(ops))):
        sec = _room()
        for _ in range(2):                                  # twice: idempotent
            for i in perm:
                crdt.apply_op_to_section(sec, copy.deepcopy(ops[i]))
        docs.setdefault(content_digest({"graphs": {"pt73": sec}, "active_graph_id": "pt73"}),
                        sec)
    return docs


SAME_SECOND = "2026-12-19T11:00:00.500Z"
LATER = "2026-12-19T11:30:00Z"
EARLIER = "2026-12-19T10:30:00Z"

CASES = {
    "two-promotions-later": lambda: _promotion(TA, ANNA) + _promotion("2026-12-19T11:00:00.200Z", BRUNO),
    "two-promotions-same-instant": lambda: _promotion(TA, ANNA) + _promotion(TA, BRUNO),
    "rename-before": lambda: _promotion(TA, ANNA) + [_edit("name", EARLIER, BRUNO)],
    "rename-same-second-other-hand": lambda: _promotion(TA, ANNA) + [_edit("name", SAME_SECOND, BRUNO)],
    "rename-same-second-same-hand": lambda: _promotion(TA, ANNA) + [_edit("name", SAME_SECOND, ANNA)],
    "rename-later": lambda: _promotion(TA, ANNA) + [_edit("name", LATER, BRUNO)],
    "description-later": lambda: _promotion(TA, ANNA) + [_edit("description", LATER, BRUNO)],
    "all-at-once": lambda: (_promotion(TA, ANNA) + _promotion(TA, BRUNO)
                            + [_edit("name", SAME_SECOND, CARLA), _edit("description", LATER, BRUNO),
                               _has_author_from_another_copy(SAME_SECOND, CARLA)]),
}


@pytest.mark.parametrize("case", list(CASES))
def test_3d_every_arrival_order_is_one_document_and_the_type_is_author(case):
    docs = _documents(CASES[case]())
    assert len(docs) == 1, f"{case}: {len(docs)} documents"
    sec = next(iter(docs.values()))
    p1 = next(n for n in sec["nodes"] if n["id"] == "p1")
    assert p1["node_type"] == "author"


def test_3d_an_edge_attached_in_another_copy_keeps_the_request_in_the_room():
    """Measured: the room converges, and the has_author attached to the E21 by a
    client that had not seen the promotion arrives as generic_connection WITH
    the type asked. The room does not judge edges (it merges them): the
    request waits in the edge until a reader judges it — see the report."""
    docs = _documents(_promotion(TA, ANNA) + [_has_author_from_another_copy(SAME_SECOND, BRUNO)])
    assert len(docs) == 1
    sec = next(iter(docs.values()))
    e = next(x for x in sec["edges"] if x["id"] == HAS_AUTHOR_ID)
    assert e["edge_type"] == "generic_connection"
    assert e["attributes"][REQUESTED_EDGE_TYPE] == "has_author"


def _marked(ops):
    """A promotion says it is one on the op (MICRO-PT78, crdt.PROMOTED_FROM),
    as EMStudio's promoteCidocEntity writes it."""
    for op in ops:
        if op.get("op") == "add_node":
            op[crdt.PROMOTED_FROM] = "crm:E21_Person"
    return ops


def test_3e_two_different_promotions_are_signalled_as_a_conflict():
    """MICRO-PT78 (E.D., 19 Dec 2026): the residual of PT73 — two clients
    promote the same entity to two DIFFERENT EM types, a third edits later.
    The merge between two EM types keeps the rule of before (two documents
    may remain); EMStudio SIGNALS the conflict, to be resolved by hand. The
    signal is the same in every order of arrival."""
    ops = (_marked(_promotion(TA, ANNA, to="author"))
           + _marked(_promotion("2026-12-19T11:00:00.200Z", BRUNO, to="community"))
           + [_edit("description", LATER, CARLA)])
    seen = set()
    for perm in itertools.permutations(range(len(ops))):
        got = crdt.type_conflicts([ops[i] for i in perm] * 2)
        seen.add(json.dumps(got, sort_keys=True))
    assert len(seen) == 1
    got = json.loads(next(iter(seen)))
    assert got == {"p1": {"types": ["author", "community"], "by": sorted([ANNA, BRUNO]),
                          "from": "crm:E21_Person"}}


def test_3e_one_type_or_a_later_choice_is_no_conflict():
    same = (_marked(_promotion(TA, ANNA, to="author"))
            + _marked(_promotion("2026-12-19T11:00:00.200Z", BRUNO, to="author")))
    assert crdt.type_conflicts(same) == {}
    two = (_marked(_promotion(TA, ANNA, to="author"))
           + _marked(_promotion("2026-12-19T11:00:00.200Z", BRUNO, to="community")))
    # a deliberate choice afterwards (no marker), newer than both: resolved
    choice = copy.deepcopy(two[0])
    choice.pop(crdt.PROMOTED_FROM)
    choice["ts"], choice["author"] = LATER, CARLA
    assert crdt.type_conflicts(two + [choice]) == {}
    # …an older one does not resolve it
    old = dict(choice, ts=EARLIER)
    assert list(crdt.type_conflicts(two + [old])) == ["p1"]
    # unmarked ops (a retype, a replay) never make a conflict
    plain = copy.deepcopy(two)
    for op in plain:
        op.pop(crdt.PROMOTED_FROM, None)
    assert crdt.type_conflicts(plain) == {}
