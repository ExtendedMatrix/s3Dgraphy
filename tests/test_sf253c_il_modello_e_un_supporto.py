"""MICRO-SF253c (E.D., 30 Dec 2026, 10:35) · a model is a SUPPORT, never an author:
the author of the text it wrote is the person who holds for the node, until who
checks it becomes the author."""
import pytest

from s3dgraphy import api, data_to_nodes as D
from s3dgraphy.ai_validation import export_view, is_unvalidated_ai
from s3dgraphy.resolvers import get_rule, resolve
from test_sf253b_l_autore_dei_nodi import (ADA, BRU, DAY, GEN, QWEN, _arcs, _authors, _clocks, _converted,
                                           _edges, _load, _load_doc, _n, _e, _node, _revisers, _room)

MODEL = "qwen3-8b"


def _support(g, node_id):
    return [g.find_node_by_id(i).name for i in D.authors_of(g, node_id)["supported_by"]]


def _by_a_model(**more):
    return _converted(_room(n=2, box0={**QWEN, **more}, box1={"by": "human"}))


# ── 1 · a model is a support ─────────────────────────────────────────────────

@pytest.mark.parametrize("unit_by, author", [(GEN, GEN), (ADA, ADA)])
def test_the_author_of_an_unchecked_text_is_the_person_who_holds(unit_by, author):
    g = _converted(_room(unit_by=unit_by, n=2, box0=QWEN, box1={"by": "human"}))
    said = D.authors_of(g, "P0")
    assert _authors(g, "P0") == {author} and said["explicit"] == [] and said["revisers"] == []
    assert _support(g, "P0") == [MODEL] and _support(g, "P1") == _support(g, "US1") == []
    assert is_unvalidated_ai(g.find_node_by_id("P0"))
    assert export_view(g)[0].find_node_by_id("P0") is None
    assert MODEL not in resolve(g, g.find_node_by_id("P0"), get_rule("author"))


def test_an_explicit_author_holds_beside_the_support_whatever_role_the_file_wrote():
    for role in (None, "author", "revisore"):
        room = _room(n=1)
        room[0].append(_n("AI", "author_ai", MODEL, model=MODEL))
        room[1].append({**_e("P0", "has_author", "AI"), "attributes": {"role": role} if role else {}})
        g = _load(room)
        assert _authors(g, "P0") == {GEN} and _support(g, "P0") == [MODEL] and _revisers(g, "P0") == set()
        D.set_author(g, "P0", "Livio", replace=True)
        assert _authors(g, "P0") == {"Livio"} and _support(g, "P0") == [MODEL]
        D.set_author(g, "P0", "AI", replace=True, role=D.ROLE_AUTHOR)       # nobody's place
        assert _authors(g, "P0") == {"Livio"}


def test_a_model_is_not_the_general_author_of_a_graph():
    room = _room(n=1)
    room[0].append(_n("AI", "author_ai", MODEL))
    room[1].append(_e("AI", "is_in_paradata_nodegroup", "PDG"))
    assert _authors(_load(room), "US1") == {GEN}


def test_the_marker_alone_says_the_support():
    g = _load(_room(n=1))
    ai = D.ensure_ai_author(g, MODEL).node_id
    api.mark_ai_assisted(g, "P0", by=ai)
    assert _arcs(g) == {} and _support(g, "P0") == [MODEL]


def test_who_writes_with_a_model_writes_a_support():
    g = _load(_room())
    ai = D.ensure_ai_author(g, MODEL).node_id
    for write in (D.sign_new, D.add_reviser):
        write(g, "P0", ai)
        write(g, "P0", ai)
    assert len(_edges(g, "P0")) == 1 and not _edges(g, "P0")[0].attributes.get("role")
    D.add_reviser(g, "P0", BRU)                       # a person who changes it is a reviser
    assert _authors(g, "P0") == {GEN} and _revisers(g, "P0") == {BRU}


# ── 3 · an author who changes the node stays the author ──────────────────────

@pytest.mark.parametrize("unit_by", [GEN, ADA])
def test_an_author_inherited_or_explicit_is_never_a_reviser_too(unit_by):
    room = _room(unit_by=unit_by)
    for i in ("US1", "P4"):
        _node(room, i)["data"]["field_clocks"] = _clocks(unit_by, 3, "description")
    g = _converted(room)
    before = _arcs(g)
    for i in ("US1", "P4"):
        assert D.add_reviser(g, i, unit_by, field="description") == []
    assert _arcs(g) == before == ({} if unit_by == GEN else {"US1": {ADA}})


# ── RDF and GraphML ──────────────────────────────────────────────────────────

def test_the_rdf_does_not_attribute_the_node_to_a_model(tmp_path):
    pytest.importorskip("rdflib")
    from rdflib import Graph, URIRef
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = _by_a_model()
    D.sign_new(g, "US1", ADA)
    ai = D.authors_of(g, "P0")["supported_by"][0]
    out = RDFExporter(str(tmp_path / "g.ttl"), mode="round_trip").export_single_graph(g)
    said = {str(o) for o in Graph().parse(out).objects(None, URIRef("http://www.w3.org/ns/prov#wasAttributedTo"))}
    assert said and not any(ai in o for o in said)
    back = RDFImporter().parse(out)[0]
    assert D.authors_of(back, "P0")["supported_by"] == [ai]        # em:aiAssistedBy says it


def test_the_graphml_keeps_the_model_as_a_model():
    g = _by_a_model()
    back = api.graphml_to_graph(api.graph_to_graphml(g))
    back = back[0] if isinstance(back, tuple) else back
    p = next(n for n in back.nodes if n.node_type == "property" and _edges(back, n.node_id))
    assert [n.split()[-1] for n in _support(back, p.node_id)] == [MODEL]
    assert D.authors_of(back, p.node_id)["explicit"] == []


def test_the_other_readers_do_not_name_a_model_as_the_author():
    from s3dgraphy.nodes.epoch_node import EpochNode
    from s3dgraphy.rights import _collect
    from s3dgraphy.stamp.emit import _author_of
    from s3dgraphy.transforms.compact import compact_propagative_metadata
    g = _by_a_model()
    p = g.find_node_by_id("P0")
    assert D.author_name(g, p) is None and _author_of(g, p) is None
    assert "authors" not in _collect("P0", {n.node_id: n for n in g.nodes}, g.edges)
    ai = D.authors_of(g, "P0")["supported_by"][0]
    D.sign_new(g, "US1", ai)
    D.set_author(g, "US1", GEN)
    g.add_node(EpochNode("E1", "I", 0, 1))
    g.add_edge("first", "US1", "E1", "has_first_epoch")
    D.add_reviser(g, "US1", BRU)
    compact_propagative_metadata(g)
    assert _support(g, "US1") == [MODEL] and _revisers(g, "US1") == {BRU}
    assert _authors(g, "US1") == {GEN} and D.authors_of(g, "E1")["explicit"] in ([], ["GEN"])
    note = D.add_note(g, "US1", "to look at")
    D.sign_new(g, note, ai)
    row = api.notes(g)[0]
    assert row["authors"] == [] and [a["name"] for a in row["supported_by"]] == [MODEL]
