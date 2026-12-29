"""MICRO-LAB1 (E.D., 29 Dec 2026) · the relation written on a yEd line counts
more than the style of the line."""
import json

import pytest

from s3dgraphy import api
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.reconcile import YED_LINE, ReconcileError
from s3dgraphy.yed_labels import written_relation
from test_gen1_le_generiche_si_riconciliano import box, line, read, unit, yed

GENERIC = "generic_connection"


def sheet(*lines, more="", keys=""):
    return yed(unit("n0", "US1") + unit("n1", "US2", 100) + unit("n2", "US3", 200) + more
               + "".join(lines), keys)


def by_line(graph):
    return {e.attributes["original_edge_id"]: e for e in graph.edges if "original_edge_id" in e.attributes}


def two_readings(warnings):
    return [w for w in warnings if "says two things" in w]


def state(graph):
    return json.dumps(api.graph_to_emjson(graph), ensure_ascii=False)


def by_the_style(xml):
    """The graph as it was converted before: the style alone. The labels are
    hidden from the importer, and the em.json has no trace of them."""
    old, _, _ = read(xml.replace("<y:EdgeLabel>", "<y:Was>").replace("</y:EdgeLabel>", "</y:Was>"))
    return parse_emjson(json.loads(state(old)))[0]


# ── 1 · the label is read ────────────────────────────────────────────────────

@pytest.mark.parametrize("label, relation", [
    ("si lega a", "bonded_to"), (" Si  Lega\na ", "bonded_to"), ("Connected to", "bonded_to"),
    ("bonds with", "bonded_to"), ("Copre", "overlies"), ("covered by", "is_overlain_by"),
    ("Uguale a", "equals"), ("si lega a · copia di", "bonded_to"),
    ("si lega a · copre", None), ("VERIFICARE", None), ("", None), (None, None)])
def test_what_a_label_says(label, relation):
    assert written_relation(label) == relation


def test_the_sign_of_the_palette_is_a_bond_and_no_chronology():
    g, w, ids = read(sheet(line("e0", "n0", "n1", "line", "none", "si lega a"), line("e1", "n1", "n2", "line")))
    bond, plain = by_line(g)["e0"], by_line(g)["e1"]
    assert (bond.edge_type, bond.edge_source, bond.edge_target) == ("bonded_to", ids["US1"], ids["US2"])
    assert bond.attributes[YED_LINE]["label"] == "si lega a" and "origin" not in bond.attributes
    assert plain.edge_type == "is_after" and YED_LINE not in plain.attributes
    assert not two_readings(w)                      # a plain line without arrows orders nothing


@pytest.mark.parametrize("style, arrow, label, relation, drawn", [
    ("line", "standard", "si lega a", "bonded_to", "is_after"),
    ("dotted", "none", "si lega a", "bonded_to", "changed_from"),
    ("dashed", "standard", "copre", "overlies", "has_data_provenance"),
    ("line", "standard", "coperto da", "is_overlain_by", "is_after"),
    ("double_line", "none", "copre", "overlies", "has_same_time")])
def test_two_readings_the_written_one_and_a_warning(style, arrow, label, relation, drawn):
    g, w, _ = read(sheet(line("e0", "n0", "n1", style, arrow, label)))
    assert by_line(g)["e0"].edge_type == relation
    [said] = two_readings(w)
    assert all(x in said for x in ("US1", "US2", f"«{label}»", relation, drawn))


@pytest.mark.parametrize("style, arrow, label, relation", [
    ("line", "standard", "copre", "overlies"), ("line", "none", "taglia", "cuts"),
    ("double_line", "standard", "uguale a", "equals"), ("dashed_spaced", "standard", "copre", "overlies")])
def test_no_warning_when_the_two_agree(style, arrow, label, relation):
    g, w, _ = read(sheet(line("e0", "n0", "n1", style, arrow, label)))
    assert by_line(g)["e0"].edge_type == relation and not two_readings(w)


def test_an_arrow_the_other_way_is_said():
    xml = sheet(line("e0", "n0", "n1", "line", "none", "copre")).replace('source="none" target="none"',
                                                                        'source="standard" target="none"')
    g, w, _ = read(xml)
    assert by_line(g)["e0"].edge_type == "overlies"
    assert "the arrow the other way" in two_readings(w)[0]


# ── 2 · a label nobody knows ─────────────────────────────────────────────────

def test_an_unknown_label_changes_nothing_and_stays():
    g, w, _ = read(sheet(line("e0", "n0", "n1", "line", label="VERIFICARE")))
    e = by_line(g)["e0"]
    assert e.edge_type == "is_after" and e.attributes[YED_LINE]["label"] == "VERIFICARE"
    assert e.attributes["origin"] == "imported" and not two_readings(w)
    xml = api.graph_to_graphml(parse_emjson(json.loads(state(g)))[0])
    assert "VERIFICARE</" in xml
    g2, _, _ = read(xml)
    assert [x.attributes[YED_LINE]["label"] for x in g2.edges if x.edge_type == "is_after"] == ["VERIFICARE"]


# ── 3 · not admitted between the two ─────────────────────────────────────────

def test_a_relation_the_rules_refuse_waits_with_what_was_written():
    g, _, ids = read(sheet(line("e0", "n0", "n3", "line", "none", "si lega a"),
                           more=box("n3", "MURO", unit("n3::n0", "US8", 300))))
    e = by_line(g)["e0"]
    assert (e.edge_type, e.attributes["requested_edge_type"]) == (GENERIC, "bonded_to")
    found = {d["kind"]: d for d in api.to_reconcile(g)["decisions"]}
    assert found["connection"]["requested"] == "bonded_to" and found["connection"]["labels"] == {"si lega a": 1}
    # the box is a masonry: the line takes what is written on it, and keeps it
    r = api.reconcile(g, [{"key": found["group"]["key"], "answer": "role", "role": "US"}])
    [bond] = [x for x in g.edges if x.edge_type == "bonded_to"]
    assert r.followed == {"bonded_to": 1} and bond.edge_target == ids["MURO"]
    assert bond.attributes[YED_LINE]["label"] == "si lega a"


# ── 5 · there and back ───────────────────────────────────────────────────────

def test_label_and_relation_go_round():
    lines = (line("e0", "n0", "n1", "line", "none", "si lega a"), line("e1", "n1", "n2", "line", label="copre"))
    g, _, ids = read(sheet(*lines))

    def said(graph):
        return {(e.edge_source, e.edge_type, e.edge_target, e.attributes[YED_LINE]["label"])
                for e in graph.edges if YED_LINE in e.attributes}
    want = {(ids["US1"], "bonded_to", ids["US2"], "si lega a"), (ids["US2"], "overlies", ids["US3"], "copre")}
    assert said(g) == want
    g1, _ = parse_emjson(json.loads(state(g)))
    xml = api.graph_to_graphml(g1)
    assert xml.count("si lega a</") == 1 and xml.count("copre</") == 1
    g2, w, _ = read(xml)
    assert said(g1) == said(g2) == want and not two_readings(w)
    # a tool that drops our side channel still leaves the drawing
    g3, _, _ = read(xml.replace('attr.name="_s3d_physical_relations"', 'attr.name="other"')
                    .replace('attr.name="physical_relationships"', 'attr.name="other2"'))
    # (a bond has no direction, and its line is drawn from the lesser id)
    ends = lambda rows: {(frozenset((a, b)), typ, label) for a, typ, b, label in rows}  # noqa: E731
    assert ends(said(g3)) == ends(want)


def test_an_order_drawn_from_the_other_end_has_no_label_that_would_lie():
    g, _, ids = read(sheet(line("e0", "n0", "n1", "line", "none", "coperto da")))
    xml = api.graph_to_graphml(g)
    assert "coperto da</" not in xml                # the line goes from US2 to US1
    g2, _, _ = read(xml)
    [e] = [e for e in g2.edges if e.edge_type == "is_overlain_by"]
    assert (e.edge_source, e.edge_target) == (ids["US1"], ids["US2"])


def test_a_generic_somebody_wrote_on_in_yed_is_read_again():
    g, _, _ = read(sheet(line("e0", "n0", "n1", "dashed_spaced", "none", "copia di")))
    xml = api.graph_to_graphml(g)
    assert GENERIC in {e.edge_type for e in read(xml)[0].edges}
    g2, _, _ = read(xml.replace("copia di</", "si lega a</"))
    assert [e.edge_type for e in g2.edges if YED_LINE in e.attributes] == ["bonded_to"]


def test_the_packed_strings_of_the_nodes_do_not_erase_a_written_line():
    keys = ('<key attr.name="physical_relationships" attr.type="string" for="node" id="d13"/>'
            '<key attr.name="EMID" attr.type="string" for="node" id="d7"/>')
    strings = unit("n9", "US9", 300).replace("</node>", "<data key=\"d7\">nine</data>"
                                              "<data key=\"d13\">[['Copre', '3']]</data></node>")
    g, _, _ = read(sheet(line("e0", "n0", "n1", "line", "none", "si lega a"), more=strings, keys=keys))
    assert {"bonded_to", "overlies"} <= {e.edge_type for e in g.edges}


def test_the_other_reader_of_the_lines_agrees():
    import xml.etree.ElementTree as ET
    from s3dgraphy.sync.yed_rapporti_policy import yed_line_edge_type
    root = ET.fromstring(sheet(line("e0", "n0", "n1", "line", "none", "si lega a"), line("e1", "n1", "n2", "line")))
    assert [yed_line_edge_type(e) for e in root.iter("{http://graphml.graphdrawing.org/xmlns}edge")] \
        == ["bonded_to", "is_after"]


def test_the_line_is_not_projected_to_rdf():
    pytest.importorskip("rdflib")
    g, _, _ = read(sheet(line("e0", "n0", "n1", "line", "none", "si lega a")))
    ttl = api.project_ttl(g)
    assert "bondedTo" in ttl and YED_LINE not in ttl


# ── 4 · a graph converted before ─────────────────────────────────────────────

def old_sheet():
    return sheet(line("e0", "n0", "n1", "line", "none", "si lega a"), line("e1", "n1", "n2", "dotted", "none", "si lega a"),
                 line("e2", "n0", "n2", "line", label="VERIFICARE"), line("e3", "n2", "n3", "line", "none", "si lega a"),
                 line("e4", "n0", "gone", "line", "none", "si lega a"),
                 more=box("n3", "MURO", unit("n3::n0", "US8", 300)))


def test_the_plan_lists_and_changes_nothing():
    g = by_the_style(old_sheet())
    before = state(g)
    plan = api.yed_label_plan(g, old_sheet())
    assert state(g) == before and not plan["kept"]
    assert plan["counts"] == {"labelled": 4, "right": 0, "missing": 1, "by_change": {
        "is_after → bonded_to": 1, "changed_from → bonded_to": 1, f"{GENERIC} → {GENERIC}": 1}}
    assert [(c["names"], c["admitted"], c["contradiction"]) for c in plan["changes"]] == [
        (["US1", "US2"], True, None), (["US2", "US3"], True, "changed_from"), (["US3", "MURO"], False, None)]
    json.dumps(plan)                                # a bridge can send it


def test_the_plan_applied_is_a_fresh_import_and_can_be_taken_back():
    g, fresh = by_the_style(old_sheet()), read(old_sheet())[0]
    before = state(g)
    r = api.apply_yed_label_plan(g, api.yed_label_plan(g, old_sheet()))

    def said(graph):
        return {(e.edge_source, e.edge_type, e.edge_target, json.dumps(e.attributes, sort_keys=True))
                for e in graph.edges if "original_edge_id" in e.attributes and e.attributes["original_edge_id"] != "e2"}
    assert said(g) == said(fresh)
    assert not api.yed_label_plan(g, old_sheet())["changes"]
    assert {o["op"] for o in r.ops()} == {"remove_edge", "add_edge"}
    api.undo_reconcile(g, r)
    assert state(g) == before


def test_only_the_chosen_ones_and_never_what_a_person_said():
    g = by_the_style(old_sheet())
    mine = by_line(g)["e1"]
    mine.edge_type = "cuts"
    by_line(g)["e0"].attributes["origin"] = "user"
    plan = api.yed_label_plan(g, old_sheet())
    assert [k["from"] for k in plan["kept"]] == ["is_after", "cuts"] and len(plan["changes"]) == 1
    before = state(g)
    with pytest.raises(ReconcileError, match="no edge"):
        api.apply_yed_label_plan(g, plan, edges=[mine.edge_id])
    api.apply_yed_label_plan(g, plan, edges=[])
    assert state(g) == before
    g.remove_edge(plan["changes"][0]["edge"])
    with pytest.raises(ReconcileError, match="make it again"):
        api.apply_yed_label_plan(g, plan)
