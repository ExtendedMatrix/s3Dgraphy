"""MICRO-SMK1 (E.D., 1 Jan 2027, 13:38) · what a model wrote carries the mark
``ai_assisted`` also when it comes from StratiMiner or from a source an AI proposed
for the proxy, beside the edge to its AuthorAINode: «not verified» until a person
verifies it, the author above does not cover it (MICRO-SF253f), and who launched
it only when somebody says it (MICRO-SF253g). ``api.verify`` signs an older node
that has the edge to a model and no mark."""
from s3dgraphy import api, data_to_nodes as D, proxy_status as PS
from s3dgraphy.ai_validation import ai_marker, is_unvalidated_ai
from s3dgraphy.importer.emjson_importer import materialize_graph_scope
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

from test_stratiminer_api import _write_workbook

BRUNO = "0000-0002-1694-233X"

_SHEETS = {
    "Units": [("U1", "US", "Wall West")],
    "Epochs": [],
    "Claims": [
        # an extractor the model wrote
        ("U1", "length", "14.5", "", "m", "The wall is 14.5 m long (p. 3)", "D.01", "AI.01"),
        # a property the model declared, with no extractor
        ("U1", "material_type", "tuff", "", "", "", "", "AI.01"),
        # an extractor a person wrote
        ("U1", "width", "0.6", "", "m", "Measured on site", "D.01", "A.01"),
    ],
    "Authors": [
        ("A.01", "author", "Jane Roe", "", "ISPC-CNR"),
        ("AI.01", "extractor", "StratiMiner (Claude)", "", ""),
    ],
    "Documents": [("D.01", "report.pdf", "Excavation Report", "2024", "A.01",
                   "analytical", "2d_object", "observable")],
}


def _imported(tmp_path):
    g, warnings, _ = api.em_data_to_graph(_write_workbook(tmp_path / "em_data.xlsx", _SHEETS), graph_id="smk1")
    materialize_graph_scope(g, author="General Author")
    gen = [n.node_id for n in g.get_nodes_by_type("author") if n.name == "General Author"]
    assert gen, warnings
    return g, gen[0]


def _by_name(g, kind, name):
    return next(n for n in g.nodes if n.node_type == kind and n.name == name)


def _model_nodes(g):
    ai = _by_name(g, "author_ai", "AI.01").node_id
    ext = next(e.edge_source for e in g.edges
               if e.edge_type == "has_author" and e.edge_target == ai
               and g.find_node_by_id(e.edge_source).node_type == "extractor")
    prop = next(n.node_id for n in g.nodes if n.node_type == "property" and n.name == "material_type")
    return ai, ext, prop


def test_stratiminer_marks_what_the_model_wrote(tmp_path):
    g, gen = _imported(tmp_path)
    ai, ext, prop = _model_nodes(g)
    for nid in (ext, prop):
        node = g.find_node_by_id(nid)
        assert ai_marker(node) == {"by": ai} and is_unvalidated_ai(node)
        said = D.authors_of(g, nid)
        assert said["authors"] == [ai] and said["unverified"] and said["inherited"] == []
        assert gen not in said["authors"] and said["supported_by"] == []
    # what a person wrote keeps its author, and the unit the general author
    human = next(e.edge_source for e in g.edges if e.edge_type == "has_author"
                 and e.edge_target == _by_name(g, "author", "A.01").node_id
                 and g.find_node_by_id(e.edge_source).node_type == "extractor")
    assert ai_marker(g.find_node_by_id(human)) is None
    assert D.authors_of(g, _by_name(g, "US", "U1").node_id)["authors"] == [gen]
    # MICRO-SMK3 (E.D. 1 Jan 2027, 15:38): the value «14.5» above the extractor of
    # the model is the model's too, so it waits for a person as well
    length = next(n.node_id for n in g.nodes if n.node_type == "property" and n.name == "length")
    assert ai_marker(g.find_node_by_id(length)) == {"by": ai}
    assert {r["node"] for r in api.unvalidated_ai(g)} == {ext, prop, length}


def test_a_person_verifies_and_becomes_the_author(tmp_path):
    g, gen = _imported(tmp_path)
    ai, ext, prop = _model_nodes(g)
    bruno = D.ensure_author(g, BRUNO, "Bruno").node_id
    for nid in (ext, prop):
        api.verify(g, nid, bruno, at="2027-01-01T14:00:00Z")
        said = D.authors_of(g, nid)
        assert said["authors"] == [bruno] and said["supported_by"] == [ai] and not said["unverified"]
    again = api.load_emjson(api.graph_to_emjson(g))[0]
    for nid in (ext, prop):
        said = D.authors_of(again, nid)
        assert said["authors"] == [bruno] and said["supported_by"] == [ai]


def test_a_forced_export_read_back_keeps_the_mark_and_loses_the_sign(tmp_path):
    g, _ = _imported(tmp_path)
    ai, ext, _prop = _model_nodes(g)
    text = g.find_node_by_id(ext).description
    out = tmp_path / "forced.xlsx"
    from s3dgraphy.exporter.unified_xlsx_exporter import write_unified_xlsx
    write_unified_xlsx(g, str(out), include_unvalidated=True)
    back, _w, _s = api.em_data_to_graph(str(out), graph_id="smk1b")
    ext2 = next(n for n in back.nodes if n.node_type == "extractor" and "14.5 m" in (n.description or ""))
    assert ext2.description == text and is_unvalidated_ai(ext2)


def _old_node(tmp_path):
    """A document imported before this MICRO: the edge to the model, no mark."""
    g, gen = _imported(tmp_path)
    ai, ext, prop = _model_nodes(g)
    for nid in (ext, prop):
        g.find_node_by_id(nid).data.pop("ai_assisted")
    return g, gen, ai, ext, prop


def test_an_old_node_with_only_the_edge_to_the_model_is_verified(tmp_path):
    g, gen, ai, ext, prop = _old_node(tmp_path)
    before = D.authors_of(g, ext)
    assert before["authors"] == [gen] and before["supported_by"] == [ai]     # left as it is
    bruno = D.ensure_author(g, BRUNO, "Bruno").node_id
    for nid in (ext, prop):
        api.verify(g, nid, bruno)
        said = D.authors_of(g, nid)
        assert said["authors"] == [bruno] and said["supported_by"] == [ai] and gen not in said["authors"]
        assert g.find_node_by_id(nid).data["validated_by"] == bruno


def test_a_node_without_a_model_is_still_refused(tmp_path):
    import pytest
    from s3dgraphy.ai_validation import AIValidationError
    g, *_ = _old_node(tmp_path)
    bruno = D.ensure_author(g, BRUNO, "Bruno").node_id
    with pytest.raises(AIValidationError):
        api.verify(g, _by_name(g, "US", "U1").node_id, bruno)


# ── the proxy: a source an AI proposed ───────────────────────────────────────

def _proxy_graph(accepted_by=True):
    g = Graph("px")
    g.add_node(StratigraphicUnit("US1", "SU001"))
    g.add_node(DocumentNode("D1", "D.01"))
    materialize_graph_scope(g, author="General Author")
    gen = next(n.node_id for n in g.get_nodes_by_type("author") if n.name == "General Author")
    anna = D.ensure_author(g, "0000-0001-5109-3700", "Anna").node_id if accepted_by else None
    res = PS.accept_proposal(g, {"unit": "US1", "document": "D1", "note": "the plan shows it",
                                 "author_ai": {"model": "qwen3-8b", "date": "2027-01-01"}},
                             accepted_by=anna)
    return g, gen, anna, res["extractor_id"], PS.ai_author(g, "qwen3-8b")


def test_a_source_an_ai_proposed_carries_the_mark():
    g, gen, anna, x, ai = _proxy_graph()
    node = g.find_node_by_id(x)
    assert ai_marker(node)["by"] == ai and ai_marker(node)["launched_by"] == anna
    said = D.authors_of(g, x)
    assert set(said["authors"]) == {ai, anna} and said["unverified"] and gen not in said["authors"]
    bruno = D.ensure_author(g, BRUNO, "Bruno").node_id
    api.verify(g, x, bruno)
    said = D.authors_of(g, x)
    assert set(said["authors"]) == {anna, bruno} and said["supported_by"] == [ai]


def test_a_source_an_automatic_process_accepted_has_the_model_alone():
    g, gen, _anna, x, ai = _proxy_graph(accepted_by=False)
    said = D.authors_of(g, x)
    assert said["authors"] == [ai] and said["unverified"] and "launched_by" not in ai_marker(g.find_node_by_id(x))


def test_accepting_again_does_not_undo_a_verification():
    g, gen, anna, x, ai = _proxy_graph()
    bruno = D.ensure_author(g, BRUNO, "Bruno").node_id
    api.verify(g, x, bruno)
    PS.accept_proposal(g, {"unit": "US1", "document": "D1", "note": "the plan shows it",
                           "author_ai": {"model": "qwen3-8b", "date": "2027-01-01"}},
                       accepted_by=anna, strength="probable")
    assert g.find_node_by_id(x).data["validated_by"] == bruno


# ── em:aiLaunchedBy (E.D., 1 Jan 2027, 14:09) ────────────────────────────────

def _launched():
    """Carla launched a model that wrote only the description of US1 (no has_author
    there) and a property of it whole."""
    from s3dgraphy.nodes.property_node import PropertyNode
    g = Graph("lb")
    g.add_node(StratigraphicUnit("US1", "SU001", description="a layer of collapse"))
    g.add_node(PropertyNode("P1", "definition", value="collapse", property_type="definition"))
    g.add_edge("hp", "US1", "P1", "has_property")
    materialize_graph_scope(g, author="General Author")
    carla = D.ensure_author(g, "0000-0003-1419-2405", "Carla").node_id
    ai = D.ensure_ai_author(g, "qwen3-8b").node_id
    api.mark_ai_assisted(g, "US1", by=ai, model="qwen3-8b", fields=["description"], used_by=carla)
    api.mark_ai_assisted(g, "P1", by=ai, model="qwen3-8b", used_by=carla)
    assert not any(e.edge_type == "has_author" and e.edge_source == "US1" for e in g.edges)
    return g, carla, ai


def test_ai_launched_by_goes_to_rdf_and_comes_back(tmp_path):
    import pytest
    pytest.importorskip("rdflib")
    from rdflib import Graph as RDF
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g, carla, ai = _launched()
    out = RDFExporter(str(tmp_path / "g.ttl"), mode="round_trip").export_single_graph(g)
    triples = list(RDF().parse(out).triples((None, None, None)))
    launched = [(s, o) for s, p, o in triples if str(p).endswith("aiLaunchedBy")]
    assert len(launched) == 2, launched                             # the unit too, with no has_author
    back = RDFImporter().parse(out)[0]
    for nid in ("US1", "P1"):
        node = back.find_node_by_id(nid)
        assert ai_marker(node)["launched_by"] == carla and ai_marker(node)["by"] == ai
    said = D.authors_of(back, "P1")
    assert set(said["authors"]) == {ai, carla} and said["unverified"]
    assert ai_marker(back.find_node_by_id("US1"))["fields"] == ["description"]


def test_ai_launched_by_is_declared_in_em_ttl():
    import pytest
    rdflib = pytest.importorskip("rdflib")
    from importlib import resources
    ttl = resources.files("s3dgraphy").joinpath("JSON_config/em.ttl").read_text("utf-8")
    o = rdflib.Graph().parse(data=ttl, format="turtle")
    EM = rdflib.Namespace(next(str(n) for p, n in o.namespaces() if p == "em"))
    term = EM.aiLaunchedBy
    assert (term, rdflib.RDF.type, rdflib.OWL.ObjectProperty) in o
    assert {l.language for l in o.objects(term, rdflib.RDFS.label)} == {"en", "it"}
    assert {c.language for c in o.objects(term, rdflib.RDFS.comment)} == {"en", "it"}
    assert (term, rdflib.RDFS.range, EM.HumanAuthor) in o
