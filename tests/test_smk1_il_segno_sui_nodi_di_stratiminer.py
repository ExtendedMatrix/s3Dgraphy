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
    assert {r["node"] for r in api.unvalidated_ai(g)} == {ext, prop}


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
