"""MICRO-SF253b (E.D., 30 Dec 2026, with the correction of 09:28) · the author
belongs to the NODES: the general author of the graph holds, a property inherits
from its unit, an explicit author takes the place of the inherited one. Who
changes the content of a node of another is its reviser (role ``revisore``):
apart, adding up, never inherited."""
import copy
import json
from pathlib import Path

import pytest

from s3dgraphy import api, data_to_nodes as D
from s3dgraphy.resolvers import get_rule, resolve

GEN, ADA, BRU = "0000-0002-1825-0097", "0000-0001-5109-3700", "0000-0002-1694-233X"
DAY = "2026-12-0{}T08:00:00Z"


def _n(i, kind, name=None, **data):
    return {"id": i, "node_type": kind, "name": name or i, "description": "", "data": data}


def _e(a, kind, b):
    return {"id": f"{a}_{kind}_{b}", "source": a, "target": b, "edge_type": kind}


def _clocks(by, day, *fields):
    return {f: {"ts": DAY.format(day), "by": by} for f in fields}


def _room(unit_by=GEN, props_by=None, n=20, box="box{}", general=GEN, **marks):
    """A graph with its general author, a unit and ``n`` properties, each written
    by its box; ``marks`` the ``authorship.<box>`` (by default all «human»)."""
    marks = marks or {**{box.format(i): {"by": "human"} for i in range(n)}, "descrizione": {"by": "human"}}
    unit = _n("US1", "US", created_by=unit_by, created_at=DAY.format(1),
              **{f"authorship.{k}": v for k, v in marks.items()})
    unit["description"] = "a layer"
    nodes = [_n("G", "graph"), _n("PDG", "ParadataNodeGroup"), unit]
    edges = [_e("G", "has_paradata_nodegroup", "PDG")]
    if general:
        nodes.append(_n("GEN", "author", "Gen", orcid=general))
        edges.append(_e("GEN", "is_in_paradata_nodegroup", "PDG"))
    for i in range(n):
        nodes.append(_n(f"P{i}", "property", f"q{i}", property_type=f"q{i}", value="v", created_by=props_by or unit_by,
                        scheda={"template": "t", "field": box.format(i), "of": "US1"}))
        nodes[-1]["description"] = "v"
        edges.append(_e("US1", "has_property", f"P{i}"))
    return nodes, edges


def _load(room):
    nodes, edges = room
    return api.load_emjson({"header": {"format": "em.json", "version": "1.1"}, "graph": {
        "graph_id": "g", "name": "g", "nodes": nodes, "edges": edges}})[0]


def _node(room, i):
    return next(n for n in room[0] if n["id"] == i)


def _converted(room):
    g = _load(room)
    g.said = D.migrate(g)
    assert not any(str(k).startswith("authorship.") for n in g.nodes for k in (n.data or {}))
    before = _arcs(g)
    assert D.migrate(g)["moved"] == {} and _arcs(g) == before
    return g


def _who(g, node_id):
    n = g.find_node_by_id(node_id)
    orcid = n.data.get("orcid")
    return orcid if orcid and orcid != "noorcid" else n.name


def _rev(who):
    return f"{who} revisore"


def _arcs(g):
    """The edges written: ``{node: {who, who + " revisore"}}``."""
    out = {}
    for e in g.edges:
        if e.edge_type == "has_author":
            role = (e.attributes or {}).get("role")
            assert role in (None, "author", "revisore")
            who = _who(g, e.edge_target)
            out.setdefault(e.edge_source, set()).add(_rev(who) if role == "revisore" else who)
    return out


def _revisers(g, node_id):
    return {_who(g, a) for a in D.authors_of(g, node_id)["revisers"]}


def _authors(g, node_id):
    return {_who(g, a) for a in D.authors_of(g, node_id)["authors"]}


# ── the four proofs of E.D. ──────────────────────────────────────────────────

def test_a_unit_and_twenty_properties_of_the_general_author_have_no_edge():
    g = _converted(_room())
    assert _arcs(g) == {}
    assert _authors(g, "US1") == _authors(g, "P7") == {GEN}
    assert len(g.get_nodes_by_type("author")) == 1 and g.said["noted"] == []


def test_a_unit_created_by_another_has_one_edge_and_its_properties_inherit():
    g = _converted(_room(unit_by=ADA))
    assert _arcs(g) == {"US1": {ADA}}
    assert all(_authors(g, f"P{i}") == {ADA} for i in range(20))
    said = D.authors_of(g, "P3")
    assert said["explicit"] == [] and (said["level"], said["origin"]) == ("master", "US1")


def test_who_changes_a_property_of_the_general_author_is_its_reviser():
    room = _room()
    _node(room, "P4")["data"]["field_clocks"] = _clocks(BRU, 2, "description")
    g = _converted(room)
    assert _arcs(g) == {"P4": {_rev(BRU)}}
    assert _authors(g, "P4") == _authors(g, "US1") == {GEN}
    assert _revisers(g, "P4") == {BRU} and _revisers(g, "US1") == set()


def test_the_interpretation_of_a_book_stays_of_the_book():
    room = _room()                                   # GEN typed it, and corrected a slip later
    room[0].append(_n("BOOK", "author", "Livio"))
    room[1].append(_e("P4", "has_author", "BOOK"))
    _node(room, "P4")["data"]["field_clocks"] = _clocks(GEN, 2, "description")
    g = _converted(room)
    assert _arcs(g) == {"P4": {"Livio", _rev(GEN)}}
    assert _authors(g, "P4") == {"Livio"} and _revisers(g, "P4") == {GEN}


def test_the_reviser_of_a_unit_is_not_on_the_properties_that_inherit():
    room = _room()
    _node(room, "US1")["data"]["field_clocks"] = _clocks(BRU, 2, "description")
    g = _converted(room)
    assert _arcs(g) == {"US1": {_rev(BRU)}}
    for i in ("US1", "P0", "P19"):
        assert _authors(g, i) == {GEN}
        assert _revisers(g, i) == ({BRU} if i == "US1" else set())


def test_the_same_unit_read_with_two_sheets_has_the_same_authors():
    answers = []
    for box in ("box{}", "casella_{}_di_un_altra_scheda"):
        for signed in (True, False):                # the marks of one, the signs of the other
            room = _room(unit_by=ADA, box=box)
            _node(room, "P4")["data"]["field_clocks"] = _clocks(BRU, 2, "description")
            if not signed:
                for n in room[0]:
                    n["data"].pop("scheda", None)
            answers.append(_arcs(_converted(room)))
    assert answers == [{"US1": {ADA}, "P4": {_rev(BRU)}}] * 4


# ── the rule, for who writes ─────────────────────────────────────────────────

def test_the_text_rule_and_the_list_are_one():
    g = _converted(_room(unit_by=ADA))
    for n in ("US1", "P1", "PDG"):
        names = [g.find_node_by_id(a).name for a in D.authors_of(g, n)["authors"]]
        assert resolve(g, g.find_node_by_id(n), get_rule("author")) == " ; ".join(names)
    with pytest.raises(KeyError):
        D.authors_of(g, "nobody")


def test_who_creates_signs_only_when_different():
    g = _load(_room())
    assert D.sign_new(g, "P1", GEN) == ["GEN"] and _arcs(g) == {}
    D.sign_new(g, "P1", ADA)
    assert _arcs(g) == {"P1": {ADA}}
    D.sign_new(g, "US1", BRU)
    D.sign_new(g, "P2", GEN)                         # not who it would inherit now
    assert _arcs(g) == {"P1": {ADA}, "US1": {BRU}, "P2": {GEN}}


def test_revisers_add_up_and_leave_the_author_where_it_is():
    g = _load(_room())
    assert D.add_reviser(g, "P1", GEN) == [] and _arcs(g) == {}      # it is theirs
    D.add_reviser(g, "P1", ADA)
    D.add_reviser(g, "P1", BRU)
    D.add_reviser(g, "P1", {"id": f"https://orcid.org/{ADA}", "label": "Ada"})
    assert _arcs(g) == {"P1": {_rev(ADA), _rev(BRU)}} and len(_edges(g, "P1")) == 2
    D.set_author(g, "P1", BRU, replace=True)         # declared: from reviser to author
    assert _arcs(g) == {"P1": {BRU, _rev(ADA)}} and _authors(g, "P1") == {BRU}


def test_the_responsible_stays_beside_the_author():
    g = _load(_room(unit_by=ADA))
    D.set_author(g, "US1", BRU, role=D.ROLE_RESPONSIBLE)
    D.migrate(g)
    assert {(_who(g, e.edge_target), e.attributes["role"]) for e in _edges(g, "US1")} == {
        (ADA, "author"), (BRU, "responsible")}


def _edges(g, node_id):
    return [e for e in g.edges if e.edge_source == node_id and e.edge_type == "has_author"]


def test_who_created_a_node_nobody_signed_is_not_its_reviser():
    g = _load(_room(unit_by=ADA, general=None))
    assert D.add_reviser(g, "US1", ADA) == []
    D.add_reviser(g, "US1", BRU)
    assert _arcs(g) == {"US1": {_rev(BRU)}} and _authors(g, "US1") == set()


@pytest.mark.parametrize("field", ["data.position", "data.color", "data.layout", "data.scheda"])
def test_where_it_stands_and_its_colour_are_not_content(field):
    room = _room()
    for i in ("US1", "P4"):
        _node(room, i)["data"]["field_clocks"] = _clocks(BRU, 2, field)
        _node(room, i)["data"]["modified_by"] = BRU
    g = _converted(room)
    D.add_reviser(g, "P1", BRU, field=field)
    assert _arcs(g) == {}
    D.add_reviser(g, "P1", BRU, field="description")
    assert _arcs(g) == {"P1": {_rev(BRU)}}


def test_one_node_for_one_person():
    room = _room(unit_by=f"https://orcid.org/{ADA}", props_by=ADA)
    _node(room, "P1")["data"]["field_clocks"] = _clocks(BRU, 2, "description")
    _node(room, "P2")["data"]["field_clocks"] = _clocks(BRU.lower(), 3, "data.value")
    g = _converted(room)
    assert sorted(_who(g, n.node_id) for n in g.get_nodes_by_type("author")) == sorted([GEN, ADA, BRU])


def test_two_nodes_of_one_person_are_read_as_one():
    room = _room()
    room[0].append(_n("GEN2", "author", "Gen again", orcid=f"https://orcid.org/{GEN}"))
    room[1].append(_e("GEN2", "is_in_paradata_nodegroup", "PDG"))
    assert D.authors_of(_load(room), "US1")["authors"] == ["GEN"]


def test_the_em_api_follows_the_rule():
    import s3dgraphy.em as em
    from s3dgraphy.em.host import ScriptHost
    g = _load(_room(n=1))
    for who, value in ((GEN, "brown"), (GEN, "red"), (ADA, "red"), (ADA, "grey")):
        em.host.install(ScriptHost(g, author=who))
        with em.write("colour") as tx:
            pid = tx.set_property("US1", "color", value)
        assert _arcs(g) == ({pid: {_rev(ADA)}} if value == "grey" else {})


# ── a model ──────────────────────────────────────────────────────────────────

QWEN = {"by": "ai", "model": "qwen3-8b"}
BY_GEN = {**QWEN, "launched_by": GEN}              # who launched it: MICRO-SF253g


def _public(g):
    from s3dgraphy.ai_validation import export_view
    return export_view(g)[0]


def test_a_model_is_always_written_and_its_text_stays_out_until_checked():
    g = _converted(_room(n=2, box0=BY_GEN, box1={"by": "human"}))
    assert _arcs(g) == {"P0": {"qwen3-8b", GEN}}       # who launched it: MICRO-SF253f, g
    assert _public(g).find_node_by_id("P0") is None and _public(g).find_node_by_id("P1") is not None


def test_the_public_rdf_leaves_out_what_a_model_wrote(tmp_path):
    pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    room = _room(n=2, box0=QWEN, box1={"by": "human"}, descrizione=QWEN)
    for i, text in (("P0", "said by a model"), ("P1", "said by a person"), ("US1", "described by a model")):
        _node(room, i)["description"] = text
        _node(room, i)["data"].pop("value", None)
    out = RDFExporter(str(tmp_path / "room.ttl"), mode="publish")
    ttl = Path(out.export_single_graph(_converted(room))).read_text("utf-8")
    assert "said by a person" in ttl and "by a model" not in ttl


def test_who_checks_is_validated_by_and_the_model_stays():
    checked = {"by": "human", "composed_by": "ai", "model": "qwen3-8b", "launched_by": GEN, "validated_by": BRU,
               "validated_at": DAY.format(4)}
    g = _converted(_room(n=2, box0=checked, box1={"by": "human"}))
    p = g.find_node_by_id("P0")
    assert _arcs(g) == {"P0": {"qwen3-8b", GEN, BRU}} and g.said["noted"] == []      # MICRO-SF253e
    assert _authors(g, "P0") == {GEN, BRU}
    assert _who(g, p.data["validated_by"]) == BRU and p.data["validated_at"] == DAY.format(4)
    assert _public(g).find_node_by_id("P0") is not None


def test_a_model_that_changes_the_property_of_a_person_is_a_support():
    room = _room(n=2, box0=QWEN)
    _node(room, "P0")["data"]["field_clocks"] = _clocks(BRU, 2, "description")   # the hand it wrote with
    assert _arcs(_converted(room)) == {"P0": {"qwen3-8b"}}         # its creator is not the author (SF253g)


def test_a_model_that_changes_what_is_of_a_book_leaves_it_of_the_book():
    room = _room(n=1, box0=QWEN)
    room[0].append(_n("BOOK", "author", "Livio"))
    room[1].append(_e("P0", "has_author", "BOOK"))
    _node(room, "P0")["data"]["field_clocks"] = _clocks(GEN, 2, "description")
    assert _arcs(_converted(room)) == {"P0": {"Livio", "qwen3-8b"}}


def test_two_texts_checked_by_two_persons_stay_checked():
    by = lambda who: {"by": "human", "composed_by": "ai", "model": "qwen3-8b", "validated_by": who}  # noqa: E731
    room = _room(n=0, definizione=by(ADA), descrizione=by(BRU))
    _node(room, "US1")["data"]["definition"] = "a fill"
    _node(room, "US1")["data"]["field_clocks"] = {
        **_clocks(GEN, 2, "description", "data.authorship.descrizione"),
        **_clocks(GEN, 3, "data.definition", "data.authorship.definizione")}
    g = _converted(room)
    assert _public(g).find_node_by_id("US1").description == "a layer"
    assert _who(g, g.find_node_by_id("US1").data["validated_by"]) == ADA
    assert g.said["noted"] == [("US1", "authorship.descrizione")]       # the other check is kept


def test_the_description_a_model_wrote_stays_out_and_the_unit_does_not():
    for first in ("descrizione", "box0"):           # whichever mark comes first
        marks = {"descrizione": QWEN, "box0": {"by": "human"}}
        room = _room(n=1, **{k: marks[k] for k in sorted(marks, key=lambda k: k != first)})
        _node(room, "US1")["data"]["field_clocks"] = _clocks(BRU, 2, "description", "data.authorship.descrizione")
        g = _converted(room)
        assert g.said["noted"] == [] and _arcs(g) == {"US1": {"qwen3-8b"}}
        assert g.find_node_by_id("US1").data["ai_assisted"]["fields"] == ["description"]
        out = _public(g).find_node_by_id("US1")
        assert out is not None and not out.description


def test_a_text_that_is_only_guessed_stays_out_and_the_mark_is_kept():
    g = _converted(_room(n=0, descrizione=QWEN))
    assert g.said["noted"] == [("US1", "authorship.descrizione")]
    assert not _public(g).find_node_by_id("US1").description


def test_a_box_that_rewrites_the_property_of_another_is_found():
    room = _room(n=1, interpretazione=QWEN, box0={"by": "human"})
    _node(room, "US1")["data"]["field_clocks"] = _clocks(BRU, 2, "data.authorship.interpretazione")
    _node(room, "P0")["data"]["field_clocks"] = _clocks(BRU, 2, "description")
    g = _converted(room)
    assert _arcs(g) == {"P0": {"qwen3-8b"}} and _public(g).find_node_by_id("P0") is None


def test_an_unchecked_text_is_not_checked_by_the_check_of_another():
    checked = {"by": "human", "composed_by": "ai", "model": "qwen3-8b", "validated_by": BRU}
    for marks in ({"definizione": checked, "descrizione": QWEN}, {"descrizione": QWEN, "definizione": checked}):
        room = _room(n=0, **marks)
        unit = _node(room, "US1")
        unit["data"]["definition"] = "a fill"
        unit["data"]["field_clocks"] = {**_clocks(ADA, 2, "description", "data.authorship.descrizione"),
                                        **_clocks(ADA, 3, "data.definition", "data.authorship.definizione")}
        g = _converted(room)
        out = _public(g).find_node_by_id("US1")
        assert not out.description and not out.definition
        assert _arcs(g)["US1"] == {"qwen3-8b"}          # a field of the unit: no coauthor on it (MICRO-SF253e)


# ── a relation, a place, what is not of the form ─────────────────────────────

def test_a_relation_and_a_place_give_nobody_an_author():
    room = _room(n=0, copre=QWEN, localita=QWEN, uguale_a={"by": "human"}, altro="?")
    _node(room, "US1")["data"]["scheda_links.localita"] = ["L1"]
    room[0].append(_n("US2", "US", created_by=BRU))
    room[1].append({**_e("US1", "overlies", "US2"), "attributes": {"created_by": ADA, "created_at": DAY.format(2)}})
    g = _converted(room)
    assert _arcs(g) == {}
    assert g.said["noted"] == [("US1", f"authorship.{k}") for k in ("copre", "localita", "altro")]
    # who wrote the relation is on the edge, and the file keeps it
    again = _load_doc(api.graph_to_emjson(g))
    assert [e.attributes["created_by"] for e in again.edges if e.edge_type == "overlies"] == [ADA]


def _load_doc(doc):
    return api.load_emjson(copy.deepcopy(doc))[0]


def test_only_what_is_asked_and_nothing_on_an_open_document(tmp_path):
    room = _room(unit_by=ADA, n=2)
    g = _load(room)
    assert "authorship.box0" in g.find_node_by_id("US1").data
    assert D.movable("US", "authorship.box0") and not D.movable("US", "authorship")
    D.migrate(g, [("US", "authorship.box0")])
    assert "authorship.box1" in g.find_node_by_id("US1").data
    D.migrate(g, [("US", "authorship.*")])
    assert _arcs(g) == {"US1": {ADA}}
    p = tmp_path / "room.em.json"                    # opening a FILE converts
    p.write_text(json.dumps({"header": {"format": "em.json", "version": "1.1"}, "graph": {
        "graph_id": "g", "name": "g", "nodes": room[0], "edges": room[1]}}), "utf-8")
    opened = api.load_emjson_file(str(p))[0]
    assert _arcs(opened) == _arcs(_load_doc(api.graph_to_emjson(opened))) == {"US1": {ADA}}


# ── who reads the authors does not take a reviser for one ────────────────────

def _revised(tmp_path=None):
    room = _room(unit_by=ADA, n=1)
    _node(room, "P0")["data"]["field_clocks"] = _clocks(BRU, 2, "description")
    _node(room, "US1")["data"]["field_clocks"] = _clocks(BRU, 2, "description")
    return _converted(room)


def test_the_file_keeps_the_revisers():
    again = _load_doc(api.graph_to_emjson(_revised()))
    assert _arcs(again) == {"US1": {ADA, _rev(BRU)}, "P0": {_rev(BRU)}}


def test_the_rdf_does_not_attribute_the_node_to_who_changed_it(tmp_path):
    pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from rdflib import Graph, URIRef
    g = _revised()
    for mode in ("round_trip", "publish"):
        out = RDFExporter(str(tmp_path / f"{mode}.ttl"), mode=mode).export_single_graph(g)
        said = {str(o) for _s, o in Graph().parse(out).subject_objects(
            URIRef("http://www.w3.org/ns/prov#wasAttributedTo"))}
        bru = next(n for n in g.get_nodes_by_type("author") if n.data.get("orcid") == BRU)
        assert said and not any(bru.node_id in o for o in said)


def test_the_graphml_does_not_make_an_author_of_a_reviser():
    back = api.graphml_to_graph(api.graph_to_graphml(_revised()))
    back = back[0] if isinstance(back, tuple) else back
    p = next(n for n in back.nodes if n.node_type == "property")
    assert not _edges(back, p.node_id)
    assert not [n for n in back.nodes if n.node_type == "author" and BRU in f"{n.name} {n.description} {n.data}"]


def test_the_other_readers_leave_the_revisers_aside():
    from s3dgraphy.diagnostics import attribute_property_node
    from s3dgraphy.rights import _collect
    g = _revised()
    assert attribute_property_node(g, g.find_node_by_id("P0"))[0] is None
    assert D.author_name(g, g.find_node_by_id("US1")) == ADA
    found = _collect("US1", {n.node_id: n for n in g.nodes}, g.edges)
    assert [a["orcid"] for a in found["authors"]] == [ADA]
