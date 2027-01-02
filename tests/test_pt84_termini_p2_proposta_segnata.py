"""MICRO-PT84 (E.D., 19 Dec 2026, «procedi» on the questions of the PT82
report) — the terms of the other qualia in RDF, and the proposal that carries
a sign.

1. **The term of a controlled field** (qualia 1.6.33, ``metadata.term_rule``):
   <property> crm:P2_has_type <term> for every controlled quale with a term;
   the qualia tied to their unit by another predicate (legal_status and
   access_conditions P104, conservation_status P44) keep it, the term on the
   property; the material says it of the unit too, <unit> crm:P45_consists_of
   <term> (E57). And back, as data.concept, without warnings.
2. **The proposed nature carries a sign**: an extractor «from the genre of the
   sheet», extracted_from the unit itself, no author; a person who changes or
   confirms it takes it away (``settle_proposal``).
3. **The sync proposes nothing**: said in its docstrings; the AI03 baseline is
   the one of tests/sync (unchanged, run by the suite).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "src/s3dgraphy/JSON_config"
CRM = "http://www.cidoc-crm.org/cidoc-crm/"
AAT = "http://vocab.getty.edu/aat/"
NODE = "https://w3id.org/em/id/graph/pt84/node/"


def _qualia():
    return json.loads((CONFIG / "em_qualia_types.json").read_text("utf-8"))


def _quale(qid):
    q = _qualia()
    return next(x for c in q["qualia_categories"] for s in c["subcategories"].values()
                for x in s["qualia"] if x["id"] == qid)


# ── 1 · the term of a controlled field ────────────────────────────────────────

def test_1_the_rule_is_declared():
    q = _qualia()
    assert q["metadata"]["version"] == "1.6.44"
    rule = q["metadata"]["term_rule"]
    assert rule["rdf"] == {"from_property": "crm:P2_has_type", "term_class": "crm:E55_Type"}
    assert set(rule["not_for"]) == {"type", "layer_nature", "conservation_state"}
    m = _quale("material_type")["mappings"]
    assert m["term_unit_predicate"] == "crm:P45_consists_of"
    assert m["term_class"] == "crm:E57_Material"
    # the material says its term of the unit; since 1.6.34 (MICRO-PT85) also
    # the function (P103) and the depicted subject (P62), on a functional unit
    others = [x["id"] for c in q["qualia_categories"] for s in c["subcategories"].values()
              for x in s["qualia"] if (x.get("mappings") or {}).get("term_unit_predicate")]
    # and since 1.6.40 (MICRO-PYA1) the inclusions and the components
    assert sorted(others) == ["iconographic_subject", "inclusions", "inorganic_components",
                              "material_type", "organic_components", "primary_function",
                              "secondary_functions"]


def test_1_p45_is_a_live_crm_property_with_the_right_domain():
    reg = json.loads((CONFIG / "cidoc_registry/crm.generated.json").read_text("utf-8"))
    p45 = reg["properties"]["P45_consists_of"]
    assert p45["domain"] == ["crm:E18_Physical_Thing"]
    assert p45["range"] == ["crm:E57_Material"]


def _graph():
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.property_node import PropertyNode
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    g = Graph(graph_id="pt84")
    g.add_node(StratigraphicUnit(node_id="u1", name="US1"))
    rows = [("u1_m", "material_type", "material_type", "marmo", AAT + "300011443"),
            ("u1_m2", "Material", None, "calce", AAT + "300011864"),
            ("u1_l", "legal_status", "legal_status", "vincolato", AAT + "300435428"),
            ("u1_a", "access_conditions", "access_conditions", "aperto", AAT + "300435429"),
            ("u1_c", "conservation_status", "conservation_status", "buono", AAT + "300400000"),
            ("u1_f", "primary_function", "primary_function", "muro", AAT + "300002469"),
            ("u1_w", "material_type", "material_type", "una parola", None)]
    for pid, name, ptype, value, concept in rows:
        p = PropertyNode(node_id=pid, name=name, value=value, property_type=ptype)
        if concept:
            p.data = {"concept": {"concept": concept, "label": value}}
        g.add_node(p)
        g.add_edge(f"e_{pid}", "u1", pid, "has_property")
    return g


def _rdf(g):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy import api
    return rdflib.Graph().parse(data=api.project_ttl(g), format="turtle")


def test_1_the_term_goes_on_the_property_and_the_material_on_the_unit():
    rdflib = pytest.importorskip("rdflib")
    U = rdflib.URIRef
    r = _rdf(_graph())
    P2, P45 = U(CRM + "P2_has_type"), U(CRM + "P45_consists_of")
    # every controlled field with a term: the property is typed by it
    for pid, t in (("u1_m", "300011443"), ("u1_m2", "300011864"), ("u1_l", "300435428"),
                   ("u1_a", "300435429"), ("u1_c", "300400000"), ("u1_f", "300002469")):
        assert (U(NODE + pid), P2, U(AAT + t)) in r, pid
    # the right and the state: their predicate to the unit stays, the term
    # is never the unit's
    assert (U(NODE + "u1"), U(CRM + "P104_is_subject_to"), U(NODE + "u1_l")) in r
    assert (U(NODE + "u1"), U(CRM + "P44_has_condition"), U(NODE + "u1_c")) in r
    for t in ("300435428", "300435429", "300400000", "300002469"):
        assert (U(NODE + "u1"), None, U(AAT + t)) not in r, t
    # the material: the unit consists of the term, an E57
    assert (U(NODE + "u1"), P45, U(AAT + "300011443")) in r
    assert (U(NODE + "u1"), P45, U(AAT + "300011864")) in r     # Material → material_type
    assert (U(AAT + "300011443"), rdflib.RDF.type, U(CRM + "E57_Material")) in r
    assert (U(AAT + "300002469"), rdflib.RDF.type, U(CRM + "E55_Type")) in r
    # a word is not a concept
    assert not list(r.objects(U(NODE + "u1_w"), P2))


def test_1_the_term_comes_back_without_warnings(tmp_path):
    pytest.importorskip("rdflib")
    from s3dgraphy import api
    from s3dgraphy.importer.rdf_importer import RDFImporter
    from s3dgraphy.terms import term_of
    f = tmp_path / "g.ttl"
    f.write_text(api.project_ttl(_graph()), encoding="utf-8")
    imp = RDFImporter()
    back = imp.parse(str(f))
    back = back if hasattr(back, "nodes") else next(iter(back.values())) \
        if isinstance(back, dict) else back[0]
    for pid, t in (("u1_m", "300011443"), ("u1_m2", "300011864"), ("u1_l", "300435428"),
                   ("u1_c", "300400000"), ("u1_f", "300002469")):
        assert term_of(back.find_node_by_id(pid), back)["concept"] == AAT + t, pid
    assert term_of(back.find_node_by_id("u1_w"), back) is None
    assert getattr(back.find_node_by_id("u1"), "definition", None) in (None, "")
    # no second edge from P104 / P44 / P45 (P44 of conservation_status was
    # «matches no edge type» since 1.6.29)
    assert sorted(e.edge_type for e in back.edges) == ["crm:P2_has_type"] * 6 + ["has_property"] * 7
    assert imp.warnings == []


# ── 2 · the proposal carries a sign ───────────────────────────────────────────

def _proposed():
    from s3dgraphy.graph import Graph
    from s3dgraphy.layer_nature import propose_from_kind
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit, set_kind
    g = Graph(graph_id="pt84")
    g.add_node(set_kind(StratigraphicUnit(node_id="r1", name="USR1"), "coating"))
    g.add_node(set_kind(StratigraphicUnit(node_id="m1", name="USM1"), "masonry"))
    return g, propose_from_kind(g)


def test_2_the_proposal_has_its_extractor_from_the_unit():
    from s3dgraphy.layer_nature import proposal_of
    g, out = _proposed()
    assert {(x["unit"], x["nature"]) for x in out} == {("r1", "coating"), ("m1", "construction")}
    sign = proposal_of(g, "r1_layer_nature")
    assert sign == {"property": "r1_layer_nature", "extractor": "r1_layer_nature_proposal",
                    "unit": "r1", "kind": "coating"}
    x = g.find_node_by_id(sign["extractor"])
    assert x.node_type == "extractor" and x.name == "USR1.1"
    assert "genre of the sheet" in x.description and "coating" in x.description
    edges = {(e.edge_source, e.edge_target, e.edge_type) for e in g.edges}
    assert ("r1_layer_nature", "r1_layer_nature_proposal", "has_data_provenance") in edges
    assert ("r1_layer_nature_proposal", "r1", "extracted_from") in edges
    # no field in data: of the unit, of the property, of the extractor
    assert x.data == {}
    assert g.find_node_by_id("r1_layer_nature").data == {}
    # the shapes are the datamodel's
    from s3dgraphy import api
    issues = [i for i in api.validate(g).get("errors", [])
              if "proposal" in str(i) or "extract" in str(i)]
    assert issues == []


def test_2_an_authored_or_other_extractor_is_not_a_proposal():
    from s3dgraphy.layer_nature import proposal_of
    from s3dgraphy.nodes.author_node import AuthorNode
    g, _ = _proposed()
    g.add_node(AuthorNode(node_id="a1", name="E.D."))
    g.add_edge("x_a", "m1_layer_nature_proposal", "a1", "has_author")
    assert proposal_of(g, "m1_layer_nature") is None          # a person's choice
    assert proposal_of(g, "r1_layer_nature") is not None
    assert proposal_of(g, "r1") is None                       # not a property


def test_2_a_person_who_changes_or_confirms_takes_the_sign_away():
    from s3dgraphy.layer_nature import proposal_of, settle_proposal
    g, _ = _proposed()
    n = len(g.nodes)
    assert settle_proposal(g, "r1_layer_nature") is True
    assert proposal_of(g, "r1_layer_nature") is None
    assert g.find_node_by_id("r1_layer_nature_proposal") is None
    assert len(g.nodes) == n - 1
    assert not [e for e in g.edges if "r1_layer_nature_proposal" in (e.edge_source, e.edge_target)]
    assert g.find_node_by_id("r1_layer_nature").value == "coating"   # the value stays
    assert settle_proposal(g, "r1_layer_nature") is False


def test_2_the_sign_survives_the_rdf_round_trip(tmp_path):
    pytest.importorskip("rdflib")
    from s3dgraphy import api
    from s3dgraphy.importer.rdf_importer import RDFImporter
    from s3dgraphy.layer_nature import proposal_of
    g, _ = _proposed()
    f = tmp_path / "g.ttl"
    f.write_text(api.project_ttl(g), encoding="utf-8")
    imp = RDFImporter()
    back = imp.parse(str(f))
    back = back if hasattr(back, "nodes") else next(iter(back.values())) \
        if isinstance(back, dict) else back[0]
    assert proposal_of(back, "r1_layer_nature")["extractor"] == "r1_layer_nature_proposal"
    assert not [w for w in imp.warnings if "matches no edge type" in w]


def test_2_the_xlsx_importer_signs_its_proposals(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from s3dgraphy.importer.unified_xlsx_importer import UnifiedXLSXImporter
    from s3dgraphy.layer_nature import proposal_of
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Units"
    ws.append(["ID", "TYPE", "NAME"])
    ws.append(("USR101", "USR", "intonaco"))
    for s in ("Epochs", "Claims", "Authors", "Documents"):
        wb.create_sheet(s).append(["ID"])
    p = tmp_path / "u.xlsx"
    wb.save(p)
    g = UnifiedXLSXImporter(str(p), graph_id="x").parse()
    props = [n for n in g.nodes if getattr(n, "property_type", None) == "layer_nature"]
    assert len(props) == 1
    assert proposal_of(g, props[0].node_id)["kind"] == "coating"


# ── 3 · the sync proposes nothing ─────────────────────────────────────────────

def test_3_the_sync_says_it_proposes_nothing():
    from s3dgraphy.importer.pyarchinit_importer import PyArchInitImporter
    from s3dgraphy.sync.graph_projector import GraphProjector
    assert "PROPOSES NOTHING" in GraphProjector.__doc__
    assert "AI03" in GraphProjector.__doc__
    assert "No nature of the layer is proposed here" in PyArchInitImporter.parse.__doc__
    import inspect
    from s3dgraphy.sync import graph_projector
    assert "propose_from_kind(" not in inspect.getsource(graph_projector).replace(
        "``s3dgraphy.layer_nature.propose_from_kind``", "")
