"""MICRO-PT104 (E.D., 23 Dec 2026, «Sì a tutto» on the questions of the PT102
report) — EXISTENCE, EXPECTED ON SIX TYPES ALIKE; THE CLASS OF A QUALE FOR ITS
ALIASES.

* CIDOC unchanged: existence stays a ``crminf:I4_Proposition_Set``;
* the description no longer splits «de facto required» (USV/n, VSF, series)
  from «expected» (USD): USD, serUSD, USV/n, VSF, serUSVn, serVSF stand
  together;
* ``expected_for`` (qualia 1.6.37) is a declarative field of a quale: the node
  types, written as in the node datamodel, on which it is expected. Read by
  :func:`s3dgraphy.terms.expected_for` / :func:`~s3dgraphy.terms.expected_qualia`,
  checked by :func:`~s3dgraphy.terms.check_expected_for`; it refuses and warns
  of nothing;
* the RDF exporter gives the class of a quale to the names the qualia file
  reads as it (``property_names``: esistenza, material), for all of them; the
  round trip loses nothing.
"""
import json

import pytest

from s3dgraphy import terms as T
from s3dgraphy.datamodel import JSON_CONFIG
from s3dgraphy.graph import Graph

SIX = ("USD", "serUSD", "USVn", "VSF", "serUSVn", "serVSF")


def _qualia():
    return json.loads((JSON_CONFIG / "em_qualia_types.json").read_text(encoding="utf-8"))


def _existence():
    q = _qualia()
    epi = next(c for c in q["qualia_categories"] if c["id"] == "epistemic")
    return next(x for x in epi["subcategories"]["assertion"]["qualia"] if x["id"] == "existence")


# ── 1. the vocabulary ───────────────────────────────────────────────────────

def test_the_rule_is_declared_and_the_version_moves():
    meta = _qualia()["metadata"]
    assert meta["version"] == "1.6.37"
    assert "expected_for" in meta["expected_for_rule"]
    assert "MICRO-PT104" in meta["changelog"]


def test_existence_is_expected_on_the_six_types_alike():
    e = _existence()
    assert tuple(e["expected_for"]) == SIX
    assert e["mappings"]["cidoc_crm"] == "crminf:I4_Proposition_Set"
    assert "DE FACTO REQUIRED" not in e["description"]
    assert "de facto required" not in e["description"].lower()
    for word in ("USD", "serUSD", "USV/n", "VSF", "serUSVn", "serVSF"):
        assert word in e["description"], word


def test_the_readers():
    assert T.expected_for("existence") == SIX
    assert T.expected_for("Esistenza") == SIX          # by the alias too
    assert T.expected_for("height") == ()
    assert T.expected_for("no such quale") == ()
    for t in SIX:
        assert "existence" in T.expected_qualia(t), t
    for t in ("US", "USVs", "SF", "RSF", "TSU", "", None):
        assert "existence" not in T.expected_qualia(t), t


def test_every_expected_for_names_a_stratigraphic_type():
    assert T.check_expected_for() == []


def test_a_wrong_name_is_found(monkeypatch):
    table, aliases = T._qualia_table()
    fake = dict(table)
    fake["zz_probe"] = {"id": "zz_probe", "data_type": "string", "expected_for": ["USV/n", "US", "US"]}
    fake["zz_probe2"] = {"id": "zz_probe2", "data_type": "string", "expected_for": "USD"}
    monkeypatch.setattr(T, "_qualia_table", lambda: (fake, aliases))
    problems = T.check_expected_for()
    assert any("'USV/n'" in p for p in problems)
    assert any("repeats" in p for p in problems)
    assert any("zz_probe2" in p and "list" in p for p in problems)


def test_nothing_is_refused_or_warned_when_it_is_missing():
    """expected_for is declarative: a USV/n without existence validates as before."""
    from s3dgraphy import api
    from s3dgraphy.utils.utils import get_stratigraphic_node_class
    g = Graph(graph_id="pt104")
    g.add_node(get_stratigraphic_node_class("USVn")("u1", "USV100", description="a column"))
    report = api.validate(g)
    text = json.dumps(report, default=str).lower()
    assert "existence" not in text


# ── 2. the class of a quale for its aliases (RDF) ───────────────────────────

def _graph():
    from s3dgraphy.nodes.property_node import PropertyNode
    from s3dgraphy.utils.utils import get_stratigraphic_node_class
    g = Graph(graph_id="pt104")
    for nid, t, nm in (("u1", "US", "US1"), ("u2", "USVn", "USV100"), ("u3", "USD", "USD5")):
        g.add_node(get_stratigraphic_node_class(t)(nid, nm, description="x"))
    props = [("p1", "u1", "material", "travertine"), ("p2", "u2", "esistenza", "the cuttings"),
             ("p3", "u3", "Esistenza", "the drawing of 1764"), ("p4", "u1", "material_type", "tufa"),
             ("p5", "u2", "existence", "a column")]
    for pid, uid, nm, v in props:
        g.add_node(PropertyNode(pid, nm, value=v))
        g.add_edge("h" + pid, uid, pid, "has_property")
    return g, props


def test_the_alias_takes_the_class_of_its_quale_and_comes_back(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import export_single_graph_to_rdf
    from s3dgraphy.importer.rdf_importer import import_rdf
    g, props = _graph()
    out = tmp_path / "g.ttl"
    export_single_graph_to_rdf(g, str(out))
    store = rdflib.Graph().parse(str(out))

    def classes(pid):
        return {str(o).rsplit("/", 1)[-1] for s in store.subjects() if str(s).endswith("/" + pid)
                for o in store.objects(s, rdflib.RDF.type)}

    assert "E57_Material" in classes("p1") and "E57_Material" in classes("p4")
    for pid in ("p2", "p3", "p5"):
        assert "I4_Proposition_Set" in classes(pid), pid
    for pid in ("p1", "p2", "p3"):
        assert not any(c.endswith("#Qualia") for c in classes(pid)), pid

    graphs, _warnings = import_rdf(str(out))
    back = {n.node_id.rsplit("/", 1)[-1]: n for n in graphs[0].nodes}
    for pid, uid, name, value in props:
        assert back[pid].name == name
        assert back[pid].value == value
    edges = {(e.edge_source.rsplit("/", 1)[-1], e.edge_type, e.edge_target.rsplit("/", 1)[-1])
             for e in graphs[0].edges}
    for pid, uid, *_ in props:
        assert (uid, "has_property", pid) in edges


def test_the_datamodel_reader_knows_the_aliases():
    from s3dgraphy.exporter.rdf_exporter import _Datamodel
    dm = _Datamodel()
    assert dm.qualia_class("esistenza") == "crminf:I4_Proposition_Set"
    assert dm.qualia_class("Material") == dm.qualia_class("material_type")
    assert str(dm.get_qualia_crm_iri("Paradata.esistenza")).endswith("I4_Proposition_Set")
    assert dm.get_qualia_crm_iri("no such name") is None
