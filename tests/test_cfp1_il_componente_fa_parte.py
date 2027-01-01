"""MICRO-CFP1 · what is put in place forms part of the unit, the find is inside it.

Decisions of E.D., 1 January 2027, 14:01–14:11 (connections 1.6.103). A unit is
the result of an action, and laying is an action: the brick, the capital walled
in again, the series of the courses MAKE the wall; the sherd in the mortar IS IN
it. In RDF an `is_part_of` leaves with one predicate: crmarchaeo:AP21i alone for
a find (SF, VSF, serVSF) inside a US, crm:P46i alone for all the rest. The
em.json does not change, and an RDF written before, with both, is one edge.
"""

import json
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")

from s3dgraphy import cidoc_registry
from s3dgraphy.exporter.rdf_exporter import CRM, CRMARCHAEO, EM, RDFExporter, _Datamodel
from s3dgraphy.graph import Graph
from s3dgraphy.importer.rdf_importer import RDFImporter
from s3dgraphy.nodes import stratigraphic_node as S
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup

P46I, AP21I = CRM.P46i_forms_part_of, CRMARCHAEO.AP21i_is_contained_in
CONN = Path(cidoc_registry.__file__).parent / "JSON_config" / "s3Dgraphy_connections_datamodel.json"

FINDS = [S.SpecialFindUnit, S.VirtualSpecialFindUnit, S.SeriesOfVirtualSpecialFindUnit]
PARTS = [S.ComponentUnit, S.SeriesOfComponentUnit, S.DocumentaryComponentUnit,
         S.SeriesOfDocumentaryComponentUnit, S.ReusedSpecialFind, S.StratigraphicUnit,
         S.DocumentaryStratigraphicUnit, S.SeriesOfStratigraphicUnit,
         S.SeriesOfDocumentaryStratigraphicUnit,
         S.SeriesOfStructuralVirtualStratigraphicUnit,
         S.SeriesOfNonStructuralVirtualStratigraphicUnit, FunctionalUnitNodeGroup]


def _name(cls):
    return cls.__name__


def _pair(source, target, edge="is_part_of"):
    g = Graph("g")
    g.add_node(source("X", "the thing"))
    g.add_node(target("C", "the container"))
    ends = ("X", "C") if edge == "is_part_of" else ("C", "X")
    assert g.add_edge("e", *ends, edge).edge_type == edge
    return g


def _store(g, tmp_path):
    out = RDFExporter(str(tmp_path / "g.ttl"), format="turtle").export_single_graph(g)
    store = rdflib.Graph()
    store.parse(out, format="turtle")
    return store


def _said(store, s="X", o="C"):
    return {p for a, p, b in store if str(a).endswith("/" + s) and str(b).endswith("/" + o)}


def _back(store, tmp_path, name="back.ttl"):
    path = tmp_path / name
    store.serialize(str(path), format="turtle")
    importer = RDFImporter()
    graph = importer.parse(str(path))[0]
    return sorted((e.edge_source, e.edge_type, e.edge_target) for e in graph.edges), importer


@pytest.mark.parametrize("cls", FINDS, ids=_name)
def test_a_find_inside_a_us_is_contained_in_it_and_nothing_more(cls, tmp_path):
    store = _store(_pair(cls, S.StratigraphicUnit), tmp_path)
    assert _said(store) == {AP21I}
    edges, importer = _back(store, tmp_path)
    assert edges == [("X", "is_part_of", "C")]
    assert not [w for w in importer.warnings if "X" in w]


@pytest.mark.parametrize("cls", PARTS, ids=_name)
def test_what_makes_the_us_forms_part_of_it_and_nothing_more(cls, tmp_path):
    store = _store(_pair(cls, S.StratigraphicUnit), tmp_path)
    assert _said(store) == {P46I}
    assert _back(store, tmp_path)[0] == [("X", "is_part_of", "C")]


def test_every_source_the_datamodel_allows_is_either_a_find_or_a_part(tmp_path):
    """Every allowed pair, one predicate each: none left bare, none with both."""
    allowed = json.loads(CONN.read_text("utf-8"))["edge_types"]["is_part_of"]["allowed_connections"]
    # VirtualStratigraphicUnit is the abstract parent: the USV/s stands for it
    classes = {**vars(S), "FunctionalUnitNodeGroup": FunctionalUnitNodeGroup,
               "VirtualStratigraphicUnit": S.StructuralVirtualStratigraphicUnit}
    g, want = Graph("all"), {}
    for i, source in enumerate(allowed["source"]):
        for j, target in enumerate(allowed["target"]):
            a, b = f"s{i}t{j}", f"c{i}t{j}"
            g.add_node(classes[source](a, a))
            g.add_node(classes[target](b, b))
            assert g.add_edge(a + b, a, b, "is_part_of").edge_type == "is_part_of"
            find = source in {c.__name__ for c in FINDS} and target == "StratigraphicUnit"
            want[a, b] = {AP21I if find else P46I}
    store = _store(g, tmp_path)
    got = {k: set() for k in want}
    for s, p, o in store:
        key = (str(s).rsplit("/", 1)[-1], str(o).rsplit("/", 1)[-1])
        if key in got:
            got[key].add(p)
    assert got == want
    assert _back(store, tmp_path)[0] == sorted((a, "is_part_of", b) for a, b in want)


@pytest.mark.parametrize("cls, one", [(S.SpecialFindUnit, AP21I), (S.ComponentUnit, P46I)],
                         ids=["SF", "COMP"])
def test_an_edge_drawn_from_the_container_says_the_same(cls, one, tmp_path):
    assert _said(_store(_pair(cls, S.StratigraphicUnit, "has_part"), tmp_path)) == {one}


def test_the_drums_make_the_column_and_the_column_is_in_the_layer(tmp_path):
    """The drums (SF) form part of the whole column (VSF), read from the other
    side as em:reconstructsFrom; the column inside a US is contained in it."""
    g = Graph("col")
    g.add_node(S.SpecialFindUnit("D1", "drum 1"))
    g.add_node(S.SpecialFindUnit("D2", "drum 2"))
    g.add_node(S.VirtualSpecialFindUnit("COL", "the column"))
    g.add_node(S.StratigraphicUnit("US1", "US 1"))
    for i, (a, b) in enumerate([("D1", "COL"), ("D2", "COL"), ("COL", "US1")]):
        g.add_edge(f"e{i}", a, b, "is_part_of")
    store = _store(g, tmp_path)
    assert _said(store, "D1", "COL") == _said(store, "D2", "COL") == {P46I}
    assert _said(store, "COL", "D1") == {EM.reconstructsFrom}
    assert _said(store, "COL", "US1") == {AP21I}
    assert _back(store, tmp_path)[0] == [
        ("COL", "is_part_of", "US1"), ("D1", "is_part_of", "COL"), ("D2", "is_part_of", "COL")]


@pytest.mark.parametrize("cls", FINDS + PARTS, ids=_name)
def test_an_rdf_written_before_with_both_is_one_edge(cls, tmp_path):
    store = _store(_pair(cls, S.StratigraphicUnit), tmp_path)
    (x, c), = [(s, o) for s, p, o in store if p in (P46I, AP21I)]
    store.add((x, P46I, c))
    store.add((x, AP21I, c))
    assert _back(store, tmp_path)[0] == [("X", "is_part_of", "C")]


def test_the_rule_is_in_the_datamodel_and_says_except():
    dm = _Datamodel()
    assert dm.get_core_condition("is_part_of") == {"unless_extension": True}
    assert dm.get_extension_condition("is_part_of") == {
        "source_node_class": [c.__name__ for c in FINDS],
        "target_node_class": ["StratigraphicUnit"]}
    # the other condition on a core predicate is untouched
    assert dm.get_core_condition("has_property") == {"target_qualia_class": ["E54_Dimension"]}
    # a core that gives way needs an extension to give way to
    for name, entry in dm.connections_datamodel["edge_types"].items():
        mapping = entry.get("mapping") or {}
        if (mapping.get("cidoc_when") or {}).get("unless_extension"):
            assert mapping.get("extension_mapping"), name


def test_crmarchaeo_keeps_the_two_apart_too():
    """The reason written in the rationale: AP21 is no subproperty of P46; the
    thing is part of the EMBEDDING (AP18i under P46i), which is in the unit."""
    assert cidoc_registry.lookup("crmarchaeo:AP21i_is_contained_in")["superproperties"] == []
    assert cidoc_registry.lookup("crmarchaeo:AP18i_is_embedded")["superproperties"] == [
        "crm:P46i_forms_part_of"]
