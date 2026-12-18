"""MICRO-PT71 (E.D., 18 Dec 2026, 20:40–21:00) · fase 1: la misura.

«Autore» è il ruolo EM di un attore CIDOC. Prima di scrivere la regola «una
persona, un nodo» (un'entità E21/E39 letta da una scheda che diventa l'autore
con lo stesso iD) si misura che la PROMOZIONE di PT65 (entità CIDOC → tipo EM,
identità conservata) sia deterministica e robusta:

  (a) l'id del nodo non cambia;
  (b) promuovere due volte dà lo stesso grafo;
  (c) l'esito non dipende dall'ordine delle operazioni (3 op, 6 permutazioni);
  (d) due client che promuovono insieme in una stanza (s3dgraphy.crdt)
      convergono allo stesso documento in ogni ordine di arrivo.

Misurato il 18 Dec 2026: (a) e (b) tengono; (c) e (d) NON tengono, ciascuna su
un caso preciso. I due casi sono qui come ``xfail(strict=True)``: il giorno in
cui la causa è riparata il test passa e pytest lo dice (XPASS → rosso), e il
marcatore va tolto. Fino ad allora la fase 2 (em.ttl, datamodel, la regola di
identificazione) non si scrive: il MICRO lo chiede.
"""

import copy
import itertools
import json

import pytest

from s3dgraphy import cidoc_entities as ce
from s3dgraphy import crdt
from s3dgraphy.container import content_digest
from s3dgraphy.exporter.emjson_exporter import _edge_payload, _node_payload
from s3dgraphy.graph import Graph
from s3dgraphy.nodes import StratigraphicUnit
from s3dgraphy.nodes.author_node import AuthorNode

ORCID = "0000-0002-1825-0097"
ANNA, BRUNO = "0000-0002-1825-0097", "0000-0001-5109-3700"
T0 = "2026-12-18T10:00:00Z"
TA = "2026-12-18T11:00:00.100Z"
TB = "2026-12-18T11:00:00.200Z"
KEEPER = "crm:P49_has_former_or_current_keeper"


def _base(cls="crm:E21_Person"):
    g = Graph("pt71")
    g.add_node(StratigraphicUnit("u1", "US1"))
    ce.ensure_entity(g, "Mario Rossi", cls, node_id="p1")
    return g


def _digest(g):
    nodes = sorted((_node_payload(n) for n in g.nodes), key=lambda p: p["id"])
    edges = sorted((_edge_payload(e) for e in g.edges), key=lambda p: p["id"])
    return json.dumps({"n": nodes, "e": edges}, sort_keys=True, ensure_ascii=False)


# ── (a) l'id non cambia ────────────────────────────────────────────────────

@pytest.mark.parametrize("cls", ["crm:E21_Person", "crm:E39_Actor"])
def test_a_promotion_to_author_keeps_the_id_and_the_edges(cls):
    g = _base(cls)
    ce.relate(g, "u1", KEEPER, "p1")
    before = [(e.edge_id, e.edge_type) for e in g.edges]
    new, warnings = ce.promote(g, "p1", "AuthorNode", orcid=ORCID)
    assert isinstance(new, AuthorNode) and new.node_id == "p1"
    assert new.name == "Mario Rossi" and new.data["orcid"] == ORCID
    assert [(e.edge_id, e.edge_type) for e in g.edges] == before and not warnings
    assert sum(1 for n in g.nodes if n.node_id == "p1") == 1


# ── (b) due volte = una ────────────────────────────────────────────────────

def test_b_a_second_promotion_leaves_the_graph_as_it_is():
    g = _base()
    ce.relate(g, "u1", KEEPER, "p1")
    ce.promote(g, "p1", "AuthorNode", orcid=ORCID)
    once = _digest(g)
    # the second call REFUSES (the node is no longer a CIDOC entity) and
    # touches nothing: the graph is the same. Measured: idempotent in effect,
    # not in the answer — a caller has to catch the refusal.
    with pytest.raises(ValueError, match="not a CIDOC entity"):
        ce.promote(g, "p1", "AuthorNode", orcid=ORCID)
    assert _digest(g) == once


# ── (c) l'ordine delle operazioni ──────────────────────────────────────────

_PROMOTE = lambda g: ce.promote(g, "p1", "AuthorNode", orcid=ORCID)  # noqa: E731
_RELATE = lambda g: ce.relate(g, "u1", KEEPER, "p1")  # noqa: E731
_DESCRIBE = lambda g: setattr(g.find_node_by_id("p1"), "description", "costruttore")  # noqa: E731
_HAS_AUTHOR = lambda g: g.add_edge("u1__has_author__p1", "u1", "p1", "has_author")  # noqa: E731


def _results(ops):
    out = set()
    for perm in itertools.permutations(ops):
        g = _base()
        for op in perm:
            op(g)
        out.add(_digest(g))
    return out


def test_c_promote_relate_describe_in_any_order_is_one_graph():
    assert len(_results((_PROMOTE, _RELATE, _DESCRIBE))) == 1


@pytest.mark.xfail(strict=True, reason=(
    "MICRO-PT71 fase 1 (c): an EM edge added to the CIDOC entity BEFORE its "
    "promotion (has_author towards an E21) is refused and kept as "
    "generic_connection; promote() re-judges the edge with the type it now "
    "carries (generic_connection), not with the one asked, so 3 orders of 6 "
    "end with generic_connection and 3 with has_author"))
def test_c_promote_relate_has_author_in_any_order_is_one_graph():
    assert len(_results((_PROMOTE, _RELATE, _HAS_AUTHOR))) == 1


# ── (d) due client in una stanza ───────────────────────────────────────────

def _room():
    g = _base()
    ce.relate(g, "u1", KEEPER, "p1")
    sec = {"graph_id": "pt71", "name": "pt71",
           "nodes": [_node_payload(n) for n in g.nodes],
           "edges": [_edge_payload(e) for e in g.edges]}
    for n in sec["nodes"]:
        n.setdefault("data", {}).update(created_at=T0, created_by=ANNA)
    return sec


def _promotion_ops(ts, author):
    """A client promotes in its own copy and sends what changed through the
    door every client uses: the promoted node as ``add_node``, same id."""
    g = _base()
    ce.relate(g, "u1", KEEPER, "p1")
    new, _ = ce.promote(g, "p1", "AuthorNode", orcid=ORCID)
    ops = crdt.ops_for_local_change({"op": "add_node", "node": _node_payload(new), "ts": ts})
    for op in ops:
        op["author"] = author
    return ops


def _documents(ops):
    digests = set()
    for perm in itertools.permutations(range(len(ops))):
        sec = _room()
        for _ in range(2):                     # twice: idempotent at the room
            for i in perm:
                crdt.apply_op_to_section(sec, copy.deepcopy(ops[i]))
        digests.add(content_digest({"graphs": {"pt71": sec}, "active_graph_id": "pt71"}))
    return digests


@pytest.mark.parametrize("tb", [TB, TA], ids=["later", "same-instant"])
def test_d_two_clients_promoting_together_converge(tb):
    assert len(_documents(_promotion_ops(TA, ANNA) + _promotion_ops(tb, BRUNO))) == 1


def test_d_a_rename_dated_before_the_promotion_converges():
    ops = [crdt.make_op("update_field", node_id="p1", field="name",
                        value="Mario Rossi (capomastro)", ts="2026-12-18T10:30:00Z",
                        author=BRUNO)]
    assert len(_documents(_promotion_ops(TA, ANNA) + ops)) == 1


@pytest.mark.xfail(strict=True, reason=(
    "MICRO-PT71 fase 1 (d): a promotion travels as add_node with a new "
    "node_type, and the CRDT settles a type by the NODE stamp (crdt._merge_type, "
    "EMStudio crdt.ts mergeType), written at the second: a concurrent edit of "
    "any field in the same second as the promotion or after it, arriving "
    "first, keeps (or ties) the node stamp and the type stays crm:E21_Person "
    "— the other order gives author. Two copies of one room, two documents "
    "(and the E21 copy carries data.orcid)"))
@pytest.mark.parametrize("field,ts,author", [
    ("name", "2026-12-18T11:00:00.500Z", BRUNO),          # same second, another hand
    ("name", "2026-12-18T11:00:00.500Z", ANNA),           # same second, the same hand
    ("name", "2026-12-18T11:30:00Z", BRUNO),              # after
    ("description", "2026-12-18T11:30:00Z", BRUNO),       # after, another field
], ids=["same-second-other", "same-second-same-hand", "later-name", "later-description"])
def test_d_a_promotion_and_a_concurrent_edit_converge(field, ts, author):
    ops = [crdt.make_op("update_field", node_id="p1", field=field,
                        value="Mario Rossi (capomastro)", ts=ts, author=author)]
    assert len(_documents(_promotion_ops(TA, ANNA) + ops)) == 1
