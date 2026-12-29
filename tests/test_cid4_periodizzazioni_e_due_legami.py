"""MICRO-CID4 (E.D., 28 Dec 2026, 17:04): the periodizations leave with the
project and with the study that uses them, each a graph of its own, and come
back marked; dtc_derived_from and was_revision_of are said by PROV-O with
crm:P67 beside it, no longer by crmdig:L21, whose domain is an event."""

import json
import sys
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from s3dgraphy import api, cidoc_registry                                   # noqa: E402
from s3dgraphy import periodization as P                                    # noqa: E402
from s3dgraphy.container import Container                                   # noqa: E402
from s3dgraphy.exporter.rdf_exporter import CRM, CRMDIG, PROV, RDFExporter  # noqa: E402
from s3dgraphy.graph import Graph                                           # noqa: E402
from s3dgraphy.importer.rdf_importer import RDFImporter                     # noqa: E402
from s3dgraphy.nodes.author_node import AuthorNode                          # noqa: E402
from s3dgraphy.nodes.epoch_node import EpochNode                            # noqa: E402
from s3dgraphy.nodes.resource_node import ResourceNode                      # noqa: E402
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit            # noqa: E402

BASE = "https://w3id.org/em/id/graph/"
L21 = CRMDIG.L21_used_as_derivation_source


def _member():
    pg = P.new_periodizations()
    P.add_periodization(pg, "Secoli", node_id="PA", source="PeriodO")
    P.add_horizon(pg, "PA", "H1 Impero", -27, 235, node_id="A1")
    P.add_horizon(pg, "PA", "H2 Tardoantico", 235, 568, node_id="A2", enabled=False)
    P.add_periodization(pg, "Preistoria", node_id="PB", active=True)
    P.add_horizon(pg, "PB", "Bronzo", -2300, -950, node_id="B1")
    return pg


def _study(start=100, end=200, graph_id="study"):
    g = Graph(graph_id=graph_id, name="Study")
    g.add_node(EpochNode("EP", "I fase", start, end))
    g.add_node(StratigraphicUnit("US1", "US1", ""))
    g.add_edge("e", "US1", "EP", "has_first_epoch")
    return g


def _project(**graphs):
    return Container(graphs=graphs or {"study": _study()}, periodizations=_member())


def _quads(path):
    store = rdflib.ConjunctiveGraph()
    store.parse(str(path), format="nquads")
    return {str(c.identifier): set(c) for c in store.contexts() if len(c)}


def _rows(g):
    return (sorted((n.node_id, n.node_type, n.name) for n in g.nodes
                   if n.node_type != "geo_position"),
            sorted((e.edge_source, e.edge_type, e.edge_target) for e in g.edges))


# ── 1 · the periodizations leave ─────────────────────────────────────────────

def test_a_project_writes_each_periodization_as_a_graph_and_the_study_as_before(tmp_path):
    c = _project()
    alone = api.container_to_ttl(Container(graphs=c.graphs), str(tmp_path / "a.nq"), format="nquads")
    whole = api.container_to_ttl(c, str(tmp_path / "b.nq"), format="nquads")
    before, after = _quads(alone), _quads(whole)
    assert set(after) - set(before) == {BASE + "periodizations/PA", BASE + "periodizations/PB"}
    assert before[BASE + "study"] == after[BASE + "study"]


def test_they_come_back_in_their_place(tmp_path):
    c = _project(study=_study(), other=_study(graph_id="other"))
    back, warnings = api.ttl_to_container(api.container_to_ttl(c, str(tmp_path / "c.ttl")))
    assert not warnings
    assert set(back.graphs) == {"study", "other"}
    assert P.is_periodizations(back.periodizations)
    assert back.periodizations.graph_id == "periodizations"
    assert _rows(back.periodizations) == _rows(c.periodizations)
    assert len({e.edge_id for e in back.periodizations.edges}) == 3
    # and the file it makes is read as a project with them
    again = api.load_container(json.loads(json.dumps(api.container_to_emjson(back))))[0]
    assert {p["name"] for p in api_list(again)} == {"Secoli", "Preistoria"}
    assert again.graphs.keys() == back.graphs.keys()


def api_list(container):
    return P.list_periodizations(container)


@pytest.mark.parametrize("start, end, used", [
    (100, 200, ["PA"]), (-1000, 100, ["PA", "PB"]), (300, 400, ["PA"]),   # A2 is not enabled
    (1500, 1600, []), (None, None, [])])
def test_a_study_uses_the_periodizations_it_falls_in(start, end, used):
    assert P.used_periodizations(_project(), _study(start, end)) == used


@pytest.mark.parametrize("data", [{"declared_horizon": "H2–H3?"}, {"anchors": [{"id": "A1"}]}])
def test_a_study_without_dates_uses_the_one_it_names(data):
    g = _study(None, None)
    g.find_node_by_id("US1").data = data
    assert P.used_periodizations(_project(), g) == ["PA"]


def test_a_single_study_leaves_with_the_ones_it_uses(tmp_path):
    c = _project()
    a, b = (RDFExporter(str(tmp_path / f"{n}.nq"), format="nquads") for n in "ab")
    before = _quads(a.export_single_graph(c.graphs["study"]))
    after = _quads(b.export_single_graph(c.graphs["study"], container=c))
    assert set(after) - set(before) == {BASE + "periodizations/PA"}
    assert before[BASE + "study"] == after[BASE + "study"]
    study, periods = RDFImporter().parse(api.project_ttl(c.graphs["study"], container=c))
    assert study.graph_id == "study"                      # the study is still the first
    assert [p["name"] for p in P.list_periodizations(periods)] == ["Secoli"]


def test_the_member_and_an_emjson_of_the_project_do_the_same():
    c = _project()
    ttl = api.project_ttl(c.graphs["study"], container=c.periodizations)
    assert len(RDFImporter().parse(ttl)) == 2
    assert len(RDFImporter().parse(api.emjson_to_ttl(api.container_to_emjson(c)))) == 2
    assert len(RDFImporter().parse(api.emjson_to_ttl(api.graph_to_emjson(c.graphs["study"])))) == 1


def test_what_is_tied_to_a_periodization_goes_with_it_and_a_loose_horizon_is_said(tmp_path):
    from s3dgraphy.nodes.periodization_node import HorizonNode
    c = _project()
    pg = c.periodizations
    pg.add_node(AuthorNode("AU", name="Anna"))
    pg.add_edge("x", "PA", "AU", "generic_connection")
    pg.add_edge("y", "A1", "PB", P.MEMBERSHIP_EDGE)          # a horizon of both
    pg.add_node(HorizonNode("LOOSE", "Senza periodizzazione", 0, 1))
    parts, loose = P.split_periodizations(pg)
    ids = {p.graph_id: {n.node_id for n in p.nodes} for p in parts}
    assert ids == {"periodizations/PA": {"PA", "A1", "A2", "AU"},
                   "periodizations/PB": {"PB", "B1", "A1"}}
    assert "LOOSE" in {n.node_id for n in loose}
    ex = RDFExporter(str(tmp_path / "c.ttl"))
    ex.export_container(c)
    assert ex.report.as_dict()["not_carried"]["nodes"] == {"horizon": 1}
    back = RDFImporter().parse_container(str(tmp_path / "c.ttl")).periodizations
    assert sorted(n.node_id for n in back.nodes if n.node_type != "geo_position") == [
        "A1", "A2", "AU", "B1", "PA", "PB"]
    assert len([e for e in back.edges if e.edge_type == P.MEMBERSHIP_EDGE]) == 4


def test_a_deleted_periodization_is_not_published(tmp_path):
    c = _project()
    c.periodizations.find_node_by_id("PB").data["removed"] = {
        "ts": "2026-12-28T10:00:00Z", "by": "anna"}
    kept = RDFImporter().parse_container(api.container_to_ttl(c, str(tmp_path / "a.ttl")))
    assert len(P.list_periodizations(kept)) == 2
    out = api.container_to_ttl(c, str(tmp_path / "b.ttl"), mode="publish")
    assert "Bronzo" not in Path(out).read_text(encoding="utf-8")


def test_a_project_without_them_is_as_before(tmp_path):
    c = Container(graphs={"study": _study()})
    back = RDFImporter().parse_container(api.container_to_ttl(c, str(tmp_path / "c.ttl")))
    assert back.periodizations is None and set(back.graphs) == {"study"}


# ── 2 · the importer recognises one ──────────────────────────────────────────

def test_the_member_alone_is_recognised(tmp_path):
    path = tmp_path / "m.ttl"
    RDFExporter(str(path)).export_single_graph(_member())     # as before CID4
    back, = RDFImporter().parse(str(path))
    assert back.graph_id == "periodizations"
    assert {p["name"]: [h["name"] for h in p["horizons"]] for p in P.list_periodizations(back)} == {
        "Secoli": ["H1 Impero", "H2 Tardoantico"], "Preistoria": ["Bronzo"]}
    assert "active_periodization" not in back.data            # left out, like the colour


def test_a_study_that_holds_a_periodization_stays_a_study(tmp_path):
    g = _study()
    g.add_node(P.PeriodizationNode("PX", "Dentro"))
    path = tmp_path / "s.ttl"
    RDFExporter(str(path)).export_single_graph(g)
    back, = RDFImporter().parse(str(path))
    assert not P.is_periodizations(back) and back.graph_id == "study"


def test_they_are_not_poured_into_a_study():
    c = _project()
    ttl = api.project_ttl(c.graphs["study"], container=c)
    into, importer = Graph(graph_id="mine"), RDFImporter()
    importer.parse(ttl, into_graph=into)
    assert into.find_node_by_id("US1") and not into.find_node_by_id("PA")
    assert any("periodization" in w for w in importer.warnings)


# ── 3 · the two links ────────────────────────────────────────────────────────

def _chain():
    g = Graph(graph_id="dtc")
    for i in ("old", "new", "both", "cites"):
        g.add_node(ResourceNode(i, name=i))
    g.add_edge("1", "new", "old", "dtc_derived_from")
    g.add_edge("2", "both", "new", "dtc_derived_from")
    g.add_edge("3", "both", "new", "was_revision_of")
    g.add_edge("4", "both", "old", "was_revision_of")
    g.add_edge("5", "cites", "old", "crm:P67_refers_to")       # a reference, not a derivation
    return g


def _edges(g):
    return sorted((e.edge_source, e.edge_type, e.edge_target) for e in g.edges)


def test_the_two_links_leave_by_prov_and_p67():
    out = rdflib.Graph().parse(data=api.project_ttl(_chain()), format="turtle")
    iri = {i: rdflib.URIRef(f"{BASE}dtc/node/{i}") for i in ("old", "new", "both", "cites")}
    said = lambda a, b: set(out.predicates(iri[a], iri[b]))      # noqa: E731
    assert said("new", "old") == {PROV.wasDerivedFrom, CRM.P67_refers_to}
    assert said("both", "old") == {PROV.wasRevisionOf, CRM.P67_refers_to}
    assert said("cites", "old") == {CRM.P67_refers_to}
    assert not list(out.triples((None, L21, None)))


def _written_before(ttl):
    """The same file as connections 1.6.91 wrote it: L21 where P67 is now."""
    out = rdflib.Graph().parse(data=ttl, format="turtle")
    for a, p, b in list(out):
        if p in (PROV.wasDerivedFrom, PROV.wasRevisionOf):
            out.remove((a, CRM.P67_refers_to, b))
            out.add((a, L21, b))
    return out


@pytest.mark.parametrize("old", [False, True])
def test_both_forms_come_back_the_same(old):
    ttl = api.project_ttl(_chain())
    if old:
        ttl = _written_before(ttl).serialize(format="turtle")
        assert "L21_used_as_derivation_source" in ttl
    importer = RDFImporter()
    back, = importer.parse(ttl, fmt="turtle")
    assert _edges(back) == _edges(_chain())
    assert not importer.warnings


def test_l21_alone_is_still_a_derivation():
    out = _written_before(api.project_ttl(_chain()))
    out.remove((None, PROV.wasDerivedFrom, None))
    out.remove((None, PROV.wasRevisionOf, None))
    back, = RDFImporter().parse(out.serialize(format="turtle"), fmt="turtle")
    assert ("new", "dtc_derived_from", "old") in _edges(back)


@pytest.mark.parametrize("edge", ["dtc_derived_from", "was_revision_of", "has_gcp_set"])
def test_the_cidoc_property_of_a_link_accepts_its_source(edge):
    """The name exists AND the source may stand there: what CID2 did not ask."""
    doc = json.loads((Path(api.__file__).parent / "JSON_config" /
                      "s3Dgraphy_connections_datamodel.json").read_text(encoding="utf-8"))
    prop = doc["edge_types"][edge]["mapping"]["cidoc"]
    domain, = cidoc_registry.domain_of(prop)
    assert cidoc_registry.is_a("crm:E73_Information_Object", domain)
    assert not cidoc_registry.is_a("crm:E73_Information_Object",
                                   *cidoc_registry.domain_of("crmdig:L21_used_as_derivation_source"))
