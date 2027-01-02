"""MICRO-ENZ1, point 1 (E.D., 2 Jan 2027) · the readers of the library read the
concept from the node E55 (``crm:P2_has_type``, nodes 1.6.119, MICRO-VOC1),
never from ``data.concept``.

The three STARC reds of em-profiles came from the package's tests, which still
looked for the term in ``data.concept``; the library's readers were already on
the relation. These proofs keep them there: a graph whose terms are relations,
with no ``data.concept`` anywhere, is read the same.
"""
from __future__ import annotations

from s3dgraphy.graph import Graph
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
from s3dgraphy.terms import TERM_EDGE, is_concept, set_term, term_of

PICTORIAL = "https://w3id.org/extendedmatrix/vocab/layer-nature/pictorial"
SUPPORT = "https://w3id.org/extendedmatrix/vocab/layer-nature/support"


def _unit_with_nature(concept: str, value: str):
    g = Graph("enz1")
    us = StratigraphicUnit(node_id="us1", name="US1")
    g.add_node(us)
    p = PropertyNode(node_id="us1.nature", name="layer_nature", description=value,
                     value=value, property_type="layer_nature", data={})
    g.add_node(p)
    g.add_edge("us1_has_property_nature", "us1", "us1.nature", "has_property")
    set_term(p, {"concept": concept, "label": value, "lang": "en",
                 "vocabulary": "em-layer-nature"}, write_value=False, graph=g)
    return g, us, p


def test_the_term_is_a_relation_and_not_in_data():
    g, _us, p = _unit_with_nature(SUPPORT, "Wooden support")
    assert "concept" not in (p.data or {})
    edges = [e for e in g.edges if e.edge_source == p.node_id and e.edge_type == TERM_EDGE]
    assert [e.edge_target for e in edges] == [SUPPORT]
    assert is_concept(g.find_node_by_id(SUPPORT))
    assert term_of(p, g)["concept"] == SUPPORT


def test_is_pictorial_reads_the_concept_node():
    from s3dgraphy.pictorial import is_pictorial, pictorial_terms
    # a value that is not the key «pictorial»: only the concept says it
    g, us, p = _unit_with_nature(PICTORIAL, "Pittura murale")
    assert "concept" not in (p.data or {})
    assert pictorial_terms(g, us.node_id) == [PICTORIAL]
    assert is_pictorial(g, us.node_id)
    g2, us2, _ = _unit_with_nature(SUPPORT, "Tavola")
    assert not is_pictorial(g2, us2.node_id)


def test_the_proposed_nature_is_a_relation():
    from s3dgraphy.layer_nature import QUALE, propose_from_kind
    from s3dgraphy.nodes.stratigraphic_node import STRATIGRAPHIC_KIND
    g = Graph("enz1b")
    us = StratigraphicUnit(node_id="usm1", name="USM1")
    setattr(us, STRATIGRAPHIC_KIND, "masonry")
    g.add_node(us)
    out = propose_from_kind(g)       # a masonry record proposes «construction»
    assert out, out
    prop = g.find_node_by_id(out[0]["property"])
    assert prop.property_type == QUALE
    assert "concept" not in (prop.data or {})
    assert term_of(prop, g) is not None


def test_no_library_module_reads_data_concept_without_the_graph():
    """Every call of term_of / terms_of in the library passes the graph: with the
    node alone the answer on a converted graph is «no term», silently (VOC1)."""
    import pathlib
    import re
    root = pathlib.Path(__file__).resolve().parents[1] / "src" / "s3dgraphy"
    bad = []
    call = re.compile(r"\bterms?_of\(\s*[\w.\[\]\"']+\s*\)")
    for path in root.rglob("*.py"):
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if call.search(line) and "def " not in line:
                bad.append(f"{path.relative_to(root)}:{i}: {line.strip()}")
    assert not bad, bad
