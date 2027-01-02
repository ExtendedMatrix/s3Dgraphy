"""MICRO-PT82 (E.D., 19 Dec 2026, «concordo» on the questions of PT81) — the
nature of the layer, its closures.

1. **A seventh term, support** (the panel, the canvas, the bearing wall of a
   painting) in ``layer_nature`` (qualia 1.6.32), translated (1.37).
2. **The module em-layer-nature** of the vocabularies repository is named by
   the quale; its IRIs are the quale's (checked when the sibling checkout is
   there).
3. **The term as the object of P2**: <unit> crm:P2_has_type <term IRI> for the
   qualia whose unit predicate is P2 (type, layer_nature), and back.
4. **USR → coating, USM → construction**: the genre of the sheet proposes the
   nature at import, never over the source's own.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "src/s3dgraphy/JSON_config"
NATURE = "https://w3id.org/extendedmatrix/vocab/layer-nature/"
CRM = "http://www.cidoc-crm.org/cidoc-crm/"


def _quale(qid):
    q = json.loads((CONFIG / "em_qualia_types.json").read_text("utf-8"))
    return q, next(x for c in q["qualia_categories"] for s in c["subcategories"].values()
                   for x in s["qualia"] if x["id"] == qid)


# ── 1 · support ───────────────────────────────────────────────────────────────

def test_1_support_is_the_seventh_term():
    q, ln = _quale("layer_nature")
    assert q["metadata"]["version"] == "1.6.44"
    assert ln["values"][-1] == "support" and len(ln["values"]) == 7
    assert ln["terms"]["support"]["concept"] == NATURE + "support"
    assert "canvas" in ln["terms"]["support"]["description"]
    assert "support" in ln["scope_note"]


def test_1_support_is_translated():
    from s3dgraphy.tools import datamodel_i18n as i18n
    assert i18n.qualia_value_label("layer_nature", "support", "it") == "Supporto"
    assert i18n.qualia_value_label("layer_nature", "support", "en") == "Support"
    tr = json.loads((CONFIG / "datamodel_translations.json").read_text("utf-8"))
    row = tr["qualia"]["layer_nature"]["value_support"]
    assert all(row.get(l) for l in tr["languages"])


# ── 2 · the SKOS module ───────────────────────────────────────────────────────

def test_2_the_quale_names_its_module():
    _q, ln = _quale("layer_nature")
    assert ln["vocabulary_source"] == "em-layer-nature"
    assert ln["vocabulary"]["module"] == "em-layer-nature"
    assert ln["vocabulary"]["version"] == "0.1.0"


def test_2_the_module_has_the_quale_s_terms():
    rdflib = pytest.importorskip("rdflib")
    ttl = ROOT.parent / "vocabularies" / "skos" / "layer-nature.ttl"
    if not ttl.exists():
        pytest.skip("no sibling vocabularies checkout")
    g = rdflib.Graph().parse(ttl, format="turtle")
    SKOS = rdflib.namespace.SKOS
    _q, ln = _quale("layer_nature")
    for key, t in ln["terms"].items():
        c = rdflib.URIRef(t["concept"])
        assert (c, rdflib.RDF.type, SKOS.Concept) in g
        assert str(next(g.objects(c, SKOS.notation))) == key
        langs = {o.language for o in g.objects(c, SKOS.prefLabel)}
        assert {"en", "it", "el", "he", "es", "pl", "ro", "fr", "de"} <= langs


# ── 3 · the term as the object of P2 ──────────────────────────────────────────

def _unit_with(props):
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.property_node import PropertyNode
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    g = Graph(graph_id="pt82")
    g.add_node(StratigraphicUnit(node_id="u1", name="US1"))
    for pid, quale, value, concept in props:
        p = PropertyNode(node_id=pid, name=quale, value=value, property_type=quale)
        if concept:
            p.data = {"concept": {"concept": concept, "label": value}}
        g.add_node(p)
        g.add_edge(f"e_{pid}", "u1", pid, "has_property")
    return g


TYPE_TERM = "https://w3id.org/extendedmatrix/vocab/test-types/wall"


def _ttl(g):
    from s3dgraphy import api
    return api.project_ttl(g)


def test_3_the_unit_has_the_term_as_its_type():
    rdflib = pytest.importorskip("rdflib")
    g = _unit_with([("u1_ln", "layer_nature", "coating", NATURE + "coating"),
                    ("u1_t", "type", "wall", TYPE_TERM),
                    ("u1_t2", "type", "a word", None)])
    rdf = rdflib.Graph().parse(data=_ttl(g), format="turtle")
    U = rdflib.URIRef
    node = "https://w3id.org/em/id/graph/pt82/node/"
    P2 = U(CRM + "P2_has_type")
    assert (U(node + "u1"), P2, U(NATURE + "coating")) in rdf
    assert (U(node + "u1"), P2, U(TYPE_TERM)) in rdf
    assert (U(NATURE + "coating"), rdflib.RDF.type, U(CRM + "E55_Type")) in rdf
    # the property is typed by its term, for the reader
    assert (U(node + "u1_ln"), P2, U(NATURE + "coating")) in rdf
    # with a term the property is no longer the object of P2; without, it is
    assert (U(node + "u1"), P2, U(node + "u1_ln")) not in rdf
    assert (U(node + "u1"), P2, U(node + "u1_t2")) in rdf


def test_3_the_term_comes_back_and_is_not_a_definition(tmp_path):
    pytest.importorskip("rdflib")
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = _unit_with([("u1_ln", "layer_nature", "coating", NATURE + "coating"),
                    ("u1_t", "type", "wall", TYPE_TERM),
                    ("u1_t2", "type", "a word", None)])
    f = tmp_path / "g.ttl"
    f.write_text(_ttl(g), encoding="utf-8")
    imp = RDFImporter()
    back = imp.parse(str(f))
    back = back if hasattr(back, "nodes") else next(iter(back.values())) \
        if isinstance(back, dict) else back[0]
    ln = back.find_node_by_id("u1_ln")
    from s3dgraphy.terms import term_of
    assert term_of(ln, back)["concept"] == NATURE + "coating"
    assert term_of(back.find_node_by_id("u1_t"), back)["concept"] == TYPE_TERM
    assert term_of(back.find_node_by_id("u1_t2"), back) is None
    assert "definition" not in (getattr(back.find_node_by_id("u1"), "data", None) or {})
    assert not [w for w in imp.warnings if "matches no edge type" in w]


# ── 4 · the genre of the sheet proposes the nature ────────────────────────────

def test_4_the_rule_is_declared_on_the_quale():
    _q, ln = _quale("layer_nature")
    rule = ln["proposed_from"]
    assert rule["element"] == "stratigraphic_kind"
    assert rule["values"] == {"coating": "coating", "masonry": "construction"}


def _xlsx(tmp_path, rows, extra_cols=()):
    openpyxl = pytest.importorskip("openpyxl")
    from s3dgraphy.importer.unified_xlsx_importer import UnifiedXLSXImporter
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Units"
    ws.append(["ID", "TYPE", "NAME"])
    for r in rows:
        ws.append(r)
    for s in ("Epochs", "Claims", "Authors", "Documents"):
        wb.create_sheet(s).append(["ID"])
    p = tmp_path / "u.xlsx"
    wb.save(p)
    return UnifiedXLSXImporter(str(p), graph_id="x").parse()


def _natures(g):
    out = {}
    for e in g.edges:
        if e.edge_type != "has_property":
            continue
        p = g.find_node_by_id(e.edge_target)
        if getattr(p, "property_type", None) == "layer_nature":
            out.setdefault(g.find_node_by_id(e.edge_source).name, []).append(p)
    return out


def test_4_usr_proposes_coating_usm_construction(tmp_path):
    g = _xlsx(tmp_path, [("USR101", "USR", "intonaco"), ("USS101", "USS", "plaster"),
                         ("USM101", "USM", "muro"), ("US5", "US", "strato")])
    n = _natures(g)
    assert [p.value for p in n["USR101"]] == ["coating"]
    assert [p.value for p in n["USS101"]] == ["coating"]
    assert [p.value for p in n["USM101"]] == ["construction"]
    assert "US5" not in n
    from s3dgraphy.terms import term_of
    c = term_of(n["USR101"][0], g)
    assert c["concept"] == NATURE + "coating" and c["vocabulary"] == "em-layer-nature"
    # no field in data of the unit
    for u in g.nodes:
        assert "layer_nature" not in (getattr(u, "data", None) or {})


def test_4_never_over_the_source_s_nature_and_once_only():
    from s3dgraphy.graph import Graph
    from s3dgraphy.layer_nature import propose_from_kind
    from s3dgraphy.nodes.property_node import PropertyNode
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit, set_kind
    g = Graph(graph_id="k")
    for nid in ("a", "b"):
        g.add_node(set_kind(StratigraphicUnit(node_id=nid, name=nid), "coating"))
    p = PropertyNode(node_id="b_said", name="layer_nature", value="pictorial",
                     property_type="layer_nature")
    g.add_node(p)
    g.add_edge("e", "b", "b_said", "has_property")
    first = propose_from_kind(g)
    assert [(x["unit"], x["nature"]) for x in first] == [("a", "coating")]
    assert propose_from_kind(g) == []                      # a second import adds nothing
    assert [x.value for x in _natures(g)["b"]] == ["pictorial"]


def test_4_the_mapper_reports_the_proposals(tmp_path):
    """The generic importer (mapping_apply) writes and reports them."""
    from s3dgraphy.graph import Graph
    from s3dgraphy.layer_nature import propose_from_kind
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit, set_kind
    g = Graph(graph_id="m")
    g.add_node(set_kind(StratigraphicUnit(node_id="m1", name="USM1"), "masonry"))
    out = propose_from_kind(g, ["m1"])
    assert out == [{"unit": "m1", "kind": "masonry", "nature": "construction",
                    "property": "m1_layer_nature",
                    # MICRO-PT84 · the sign of the proposal
                    "extractor": "m1_layer_nature_proposal"}]
    import inspect
    from s3dgraphy.mappings import authoring
    assert "layer_nature_proposed" in inspect.getsource(authoring.apply_mapping)
