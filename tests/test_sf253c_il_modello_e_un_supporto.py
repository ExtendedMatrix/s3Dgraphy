"""MICRO-SF253c (E.D., 30 Dec 2026, 10:35) · a model is a SUPPORT of a text a person
has verified (MICRO-SF253f, 1 Jan 2027: before the check the model is its author,
beside who launched it; who checks becomes a coauthor: MICRO-SF253e). The D7 of 29 and 30 December 2026 with the act in
``software`` are corrected, and the file saved after it is a new version."""
import json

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
    return _converted(_room(n=2, box0={**QWEN, "launched_by": GEN, **more}, box1={"by": "human"}))


# ── 1 · a model is a support ─────────────────────────────────────────────────

@pytest.mark.parametrize("unit_by, author", [(GEN, GEN), (ADA, ADA)])
def test_the_author_of_an_unchecked_text_is_the_person_who_holds(unit_by, author):
    g = _converted(_room(unit_by=unit_by, n=2, box0={**QWEN, "launched_by": author}, box1={"by": "human"}))
    said = D.authors_of(g, "P0")                      # MICRO-SF253f: before the check, the model
    assert _authors(g, "P0") == {MODEL, author} and said["unverified"] and said["revisers"] == []
    assert _support(g, "P0") == _support(g, "P1") == _support(g, "US1") == []
    assert is_unvalidated_ai(g.find_node_by_id("P0"))
    assert export_view(g)[0].find_node_by_id("P0") is None
    assert MODEL in resolve(g, g.find_node_by_id("P0"), get_rule("author"))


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
    assert _arcs(g) == {} and _authors(g, "P0") == {MODEL} and _support(g, "P0") == []


def test_who_writes_with_a_model_writes_a_support():
    g = _load(_room())
    ai = D.ensure_ai_author(g, MODEL).node_id
    for write in (D.sign_new, D.add_reviser):
        write(g, "P0", ai)
        write(g, "P0", ai)
    assert len(_edges(g, "P0")) == 1 and not _edges(g, "P0")[0].attributes.get("role")
    D.add_reviser(g, "P0", BRU)                       # a person who changes it is a reviser
    assert _authors(g, "P0") == {GEN} and _revisers(g, "P0") == {BRU}


# ── 2 · who checks (MICRO-SF253e: validated_by and a coauthor) ───────────────

@pytest.mark.parametrize("sign", [api.validate_ai, api.verify])
@pytest.mark.parametrize("who, arcs, authors", [(GEN, {MODEL, GEN}, {GEN}), (BRU, {MODEL, GEN, BRU}, {GEN, BRU})])
def test_who_checks_is_a_coauthor_and_the_edge_only_when_different(sign, who, arcs, authors):
    g = _by_a_model()
    person = D.ensure_author(g, who, "Bru").node_id
    sign(g, "P0", person, at=DAY.format(5))
    assert _arcs(g) == {"P0": arcs} and _authors(g, "P0") == authors and _support(g, "P0") == [MODEL]
    assert g.find_node_by_id("P0").data["validated_by"] == person
    assert export_view(g)[0].find_node_by_id("P0") is not None
    sign(g, "P0", person)
    assert _arcs(g) == {"P0": arcs}
    again = _load_doc(api.graph_to_emjson(g))
    assert _authors(again, "P0") == authors and _support(again, "P0") == [MODEL]


@pytest.mark.parametrize("who, arcs", [(GEN, {MODEL, GEN}), (BRU, {MODEL, GEN, BRU})])
def test_the_conversion_says_the_same(who, arcs):
    g = _by_a_model(validated_by=who, validated_at=DAY.format(4))
    assert _arcs(g) == {"P0": arcs} and _support(g, "P0") == [MODEL]


def test_a_reviser_who_checks_becomes_a_coauthor_with_one_edge():
    g = _by_a_model()
    D.add_reviser(g, "P0", BRU)
    api.validate_ai(g, "P0", D.ensure_author(g, BRU, None).node_id)
    assert _authors(g, "P0") == {GEN, BRU} and _revisers(g, "P0") == set()
    assert len(_edges(g, "P0")) == 3


def test_the_review_of_a_text_of_a_person_gives_nobody_an_author():
    g = _load(_room(n=1))
    g.find_node_by_id("P0").data["review_requested"] = True
    api.verify(g, "P0", D.ensure_author(g, BRU, None).node_id)
    assert _arcs(g) == {} and _authors(g, "P0") == {GEN}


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
    ai = D.authors_of(g, "P0")["authors"][0]                       # not verified: the model
    out = RDFExporter(str(tmp_path / "g.ttl"), mode="round_trip").export_single_graph(g)
    said = {str(o) for o in Graph().parse(out).objects(None, URIRef("http://www.w3.org/ns/prov#wasAttributedTo"))}
    assert said and not any(ai in o for o in said)
    back = RDFImporter().parse(out)[0]
    said = D.authors_of(back, "P0")                                 # em:aiAssistedBy says it
    assert said["authors"][0] == ai and said["unverified"]


def test_the_graphml_keeps_the_model_as_a_model():
    g = _by_a_model()
    back = api.graphml_to_graph(api.graph_to_graphml(g))
    back = back[0] if isinstance(back, tuple) else back
    p = next(n for n in back.nodes if n.node_type == "property" and _edges(back, n.node_id))
    assert [n.split()[-1] for n in _support(back, p.node_id)] == [MODEL]      # GraphML drops ai_assisted
    assert all(back.find_node_by_id(a).node_type == "author" for a in D.authors_of(back, p.node_id)["explicit"])


def test_the_other_readers_do_not_name_a_model_as_the_author():
    from s3dgraphy.nodes.epoch_node import EpochNode
    from s3dgraphy.rights import _collect
    from s3dgraphy.stamp.emit import _author_of
    from s3dgraphy.transforms.compact import compact_propagative_metadata
    g = _by_a_model()
    p = g.find_node_by_id("P0")
    assert D.author_name(g, p) == "Gen"               # who launched it, a person
    assert MODEL not in str(_author_of(g, p))
    assert MODEL not in str(_collect("P0", {n.node_id: n for n in g.nodes}, g.edges).get("authors"))
    ai = D.ensure_ai_author(g, MODEL).node_id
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


# ── 5 · the D7 of 29 and 30 December ─────────────────────────────────────────

def _d7(name="create_su", **data):
    return _load(([_n("S1", "dtc_process", name, **data)], []))


def _migrated(g):
    done = D.migrate(g)
    assert D.migrate(g)["moved"] == {}
    return g.find_node_by_id("S1").data, done


def test_the_act_in_software_goes_to_act_name_and_the_program_takes_its_place():
    s, done = _migrated(_d7(software=[{"name": "create_su"}], source="stratigraph-chatbot"))
    assert s["act_name"] == "create_su" and s["software"] == [{"name": "stratigraph-chatbot"}]
    assert done["noted"] == [] and done["moved"] == {("dtc_process", "software"): 1}


def test_a_program_beside_the_act_stays():
    s, done = _migrated(_d7(software=[{"name": "create_su"}, {"name": "StratiField", "version": "1.6.0"}],
                            source="StratiField"))
    assert s["software"] == [{"name": "StratiField", "version": "1.6.0"}] and done["noted"] == []


def test_a_program_nobody_says_leaves_a_note():
    g = _d7(software=[{"name": "create_su"}])
    s, done = _migrated(g)
    assert s["act_name"] == "create_su" and "software" not in s and done["noted"] == [("S1", "software")]
    assert [n.description for n in g.nodes if n.node_type == "comment"] == [
        "software: create_su (the act; the program is not recorded)"]


@pytest.mark.parametrize("name, data", [
    ("create_su", {"act_name": "create_su", "software": [{"name": "StratiField", "version": "1.6.0"}]}),
    ("Tiling", {"software": [{"name": "py3d_tiles"}], "source": "EMStudio"}),       # a program EMStudio runs
    ("py3d_tiles", {"software": [{"name": "py3d_tiles", "version": "7"}]}),
    ("Metashape", {"software": [{"name": "Metashape"}]}),
])
def test_a_program_in_software_is_not_touched(name, data):
    s, done = _migrated(_d7(name, **data))
    assert done["moved"] == {} and {k: s.get(k) for k in data} == data


def test_the_corrected_file_is_a_new_version(tmp_path):
    from s3dgraphy.container import load_container_file, save_container_file
    p = tmp_path / "room.em.json"
    old = _d7(software=[{"name": "create_su"}], source="stratigraph-chatbot")
    c = api.container_of(old)
    save_container_file(c, str(p))
    first = json.loads(p.read_text("utf-8"))["version"]
    assert "act_name" not in json.dumps(json.loads(p.read_text("utf-8"))["graphs"])
    opened, warnings = load_container_file(str(p))
    assert any("dtc_process.software" in w for w in warnings)
    save_container_file(opened, str(p))
    second = json.loads(p.read_text("utf-8"))["version"]
    assert (second["number"], second["was_revision_of"]) == (first["number"] + 1, first["id"])
    save_container_file(load_container_file(str(p))[0], str(p))           # nothing left to correct
    assert json.loads(p.read_text("utf-8"))["version"] == second
