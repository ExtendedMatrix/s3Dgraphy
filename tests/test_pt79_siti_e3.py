"""MICRO-PT79 (E.D., 19 Dec 2026).

1. pyArchInit from the mapper: **one graph per site**, in one container, as the
   sync does — no fusion by name between sites.
2. The state of conservation in RDF: the projection gives an **E3 Condition
   State** reached by **P44 has condition**, the term of the vocabulary as the
   type of the E3 (as Derynia in D7.1 Fig. 11); the PropertyNode stays.
"""
from __future__ import annotations

import collections
import json
import shutil
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MINI = ROOT / "tests" / "sync" / "fixtures" / "mini_volterra.sqlite"
RAPPORTI = {"overlies", "cuts", "fills", "abuts", "is_after", "equals",
            "is_bonded_to", "generic_connection"}


def _mapping():
    return json.loads((ROOT / "src/s3dgraphy/mappings/pyarchinit/pyarchinit_us_mapping.json")
                      .read_text(encoding="utf-8"))


def _two_sites(tmp_path) -> Path:
    """mini_volterra with its rows copied under a second site: the same unit
    names, the same rapporti, another sito."""
    if not MINI.exists():
        pytest.skip("mini_volterra fixture absent")
    db = tmp_path / "two_sites.sqlite"
    shutil.copy(MINI, db)
    con = sqlite3.connect(db)
    cols = [r[1] for r in con.execute("PRAGMA table_info(us_table)") if r[1] != "id_us"]
    sel = ", ".join("'Altro sito'" if c == "sito" else c for c in cols)
    con.execute(f"INSERT INTO us_table ({', '.join(cols)}) SELECT {sel} FROM us_table")
    con.commit()
    con.close()
    return db


def _triples(g):
    name = {n.node_id: n.name for n in g.nodes}
    return collections.Counter((name[e.edge_source], e.edge_type, name[e.edge_target])
                               for e in g.edges if e.edge_type in RAPPORTI)


def _units(g):
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicNode
    return sorted(n.name for n in g.nodes if isinstance(n, StratigraphicNode))


def test_1_one_graph_per_site_in_one_container(tmp_path):
    from s3dgraphy.mappings.authoring import apply_mapping
    db = _two_sites(tmp_path)
    one = apply_mapping(_mapping(), str(MINI), mode="bake", mapping_name="pyarchinit_us_mapping")
    two = apply_mapping(_mapping(), str(db), mode="bake", mapping_name="pyarchinit_us_mapping")
    assert one["ok"] and two["ok"], (one["errors"], two["errors"])
    # a single site stays one graph, as before
    assert "container" not in one and one["graph"].graph_id == "mapping_preview"
    c = two["container"]
    assert len(c.graphs) == 2
    # MICRO-PT81: the id is the slug of the site, the site the graph's name
    from s3dgraphy.hdto import site_graph_id
    assert [site_graph_id(p["site"]) for p in two["sites"]] == list(c.graphs)
    assert two["graph"] is c.graphs[c.active_graph_id]
    for gid, g in c.graphs.items():
        assert site_graph_id(g.name) == gid        # the graph is named after its site
        # the same units and the same rapporti as the single site: nothing fused
        assert _units(g) == _units(one["graph"])
        assert _triples(g) == _triples(one["graph"])
    # every count is the sum of the parts
    assert two["relations"]["edges_added"] == 2 * one["relations"]["edges_added"]
    assert two["rows"] == 2 * one["rows"] > 0
    # (the second site has no periodizzazione: no epochs of its own) — the
    # nodes added are those of the graphs, less the georeference each is born with
    assert two["nodes_added"] == sum(len(g.nodes) - 1 for g in c.graphs.values())


def test_1_the_graphs_of_the_mapper_are_those_of_the_sync(tmp_path):
    """The (unit, rapporto, unit) triples of each site, and the edges by type,
    are those the sync projects for that site."""
    from s3dgraphy.mappings.authoring import apply_mapping
    from s3dgraphy.sync.graph_projector import GraphProjector
    db = _two_sites(tmp_path)
    out = apply_mapping(_mapping(), str(db), mode="bake", mapping_name="pyarchinit_us_mapping")
    for part in out["sites"]:
        mine = out["container"].graphs[part["graph_id"]]
        theirs = GraphProjector().populate_graph(db, part["site"], include_paradata=False,
                                                 strict_schema=False)
        assert _triples(mine) == _triples(theirs), part["site"]


def test_1_the_container_is_an_em_json_of_n_graphs(tmp_path):
    from s3dgraphy import api
    db = _two_sites(tmp_path)
    out = api.mapping_apply(_mapping(), str(db), mode="volatile",
                            mapping_name="pyarchinit_us_mapping")
    doc = api.container_to_emjson(out["container"])
    # MICRO-PT81: the id is the slug, the site the name — both round-trip
    assert len(doc["graphs"]) == 2 and "altro_sito" in doc["graphs"]
    back, _ = api.load_container(doc)
    assert len(back.graphs) == 2
    name = back.graphs["altro_sito"].name
    assert (name.get("default") if isinstance(name, dict) else name) == "Altro sito"
    # volatile: every unit of every graph carries the stamp
    from s3dgraphy.contract.connector import VOLATILE_KEY
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicNode
    for g in out["container"].graphs.values():
        units = [n for n in g.nodes if isinstance(n, StratigraphicNode)]
        assert units and all(n.data.get(VOLATILE_KEY) for n in units)


# ── 2 · the state of conservation is an E3, reached by P44 ───────────────────

CRM = "http://www.cidoc-crm.org/cidoc-crm/"
CRAQ = "https://w3id.org/extendedmatrix/profile/starc/vocab/condition/craqueleurs"


def _rdf(g):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy import api
    return rdflib, rdflib.Graph().parse(data=api.project_ttl(g), format="turtle")


def _unit_with_states():
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    from s3dgraphy.nodes.property_node import PropertyNode
    g = Graph(graph_id="cs")
    g.add_node(StratigraphicUnit(node_id="us1", name="US1"))
    word = PropertyNode(node_id="p1", name="conservation_state", value="good",
                        property_type="conservation_state")
    term = PropertyNode(node_id="p2", name="conservation_state", value="Craqueleurs",
                        property_type="conservation_state")
    term.data = {"concept": {"concept": CRAQ, "label": "Craqueleurs",
                             "vocabulary": "starc.condition"}}
    for p in (word, term):
        g.add_node(p)
        g.add_edge(f"e_{p.node_id}", "us1", p.node_id, "has_property")
    return g


def test_2_the_state_is_an_e3_of_its_unit_typed_by_its_term():
    g = _unit_with_states()
    rdflib, rdf = _rdf(g)
    U = rdflib.URIRef
    base = "https://w3id.org/em/id/graph/cs/node/"
    unit, p1, p2 = U(base + "us1"), U(base + "p1"), U(base + "p2")
    assert set(rdf.objects(unit, U(CRM + "P44_has_condition"))) == {p1, p2}
    for p in (p1, p2):
        assert (p, rdflib.RDF.type, U(CRM + "E3_Condition_State")) in rdf
    # the term of the vocabulary is the type of the E3 (an E55); a word is not
    assert set(rdf.objects(p2, U(CRM + "P2_has_type"))) == {U(CRAQ)}
    assert (U(CRAQ), rdflib.RDF.type, U(CRM + "E55_Type")) in rdf
    assert not list(rdf.objects(p1, U(CRM + "P2_has_type")))
    # em:hasQualia stays, and no P43: a state is not a dimension (PT77)
    assert not list(rdf.objects(unit, U(CRM + "P43_has_dimension")))


def test_2_the_em_graph_does_not_change_and_the_rdf_comes_back():
    from s3dgraphy import api
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = _unit_with_states()
    before = ({n.node_id for n in g.nodes}, {(e.edge_source, e.edge_type, e.edge_target)
                                             for e in g.edges})
    ttl = api.project_ttl(g)
    assert ({n.node_id for n in g.nodes},
            {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges}) == before
    back = RDFImporter().parse(ttl)
    back = back if isinstance(back, list) else list(back.values()) if isinstance(back, dict) else [back]
    (g2,) = back
    # the graph was written in the older form: the term comes back as a relation (MICRO-VOC1)
    before[1].add(("p2", "crm:P2_has_type", CRAQ))
    assert {(e.edge_source, e.edge_type, e.edge_target) for e in g2.edges} == before[1]
    assert api.project_ttl(g2) and len(set(_rdf(g2)[1])) == len(set(_rdf(g)[1]))


def test_2_an_e3_entity_takes_the_type_and_no_p44_from_itself():
    """Derynia: the GeneralCondition is an E3 entity of the mapper, reached by
    P44 from the icon; its conservation_state property types IT."""
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.property_node import PropertyNode
    from s3dgraphy.nodes.cidoc_entity_node import CidocEntityNode
    g = Graph(graph_id="cs")
    e3 = CidocEntityNode(node_id="c1", name="Craqueleurs", cidoc_class="crm:E3_Condition_State")
    g.add_node(e3)
    p = PropertyNode(node_id="c1_cs", name="conservation_state", value="Craqueleurs",
                     property_type="conservation_state")
    p.data = {"concept": {"concept": CRAQ}}
    g.add_node(p)
    g.add_edge("e1", "c1", "c1_cs", "has_property")
    rdflib, rdf = _rdf(g)
    U = rdflib.URIRef
    c1 = U("https://w3id.org/em/id/graph/cs/node/c1")
    assert set(rdf.objects(c1, U(CRM + "P2_has_type"))) == {U(CRAQ)}
    assert not list(rdf.triples((None, U(CRM + "P44_has_condition"), None)))


def test_2_the_declaration_is_in_the_qualia_datamodel():
    q = json.loads((ROOT / "src/s3dgraphy/JSON_config/em_qualia_types.json").read_text("utf-8"))
    assert q["metadata"]["version"] == "1.6.44"
    found = [x for c in q["qualia_categories"] for s in (c.get("subcategories") or {}).values()
             for x in s.get("qualia") or [] if x.get("id") == "conservation_state"]
    rdf = found[0]["condition_state"]["rdf"]
    assert rdf == {"from_unit": "crm:P44_has_condition", "type": "crm:P2_has_type",
                   "concept_class": "crm:E55_Type"}


def test_2_a_graph_named_after_a_site_is_exported_and_read_back():
    """«Scavo archeologico» is the id of a graph (the sync's, the mapper's):
    rdflib refused it; the IRI now percent-encodes what an IRI may not hold."""
    from s3dgraphy import api
    from s3dgraphy.exporter.rdf_exporter import iri_segment
    from s3dgraphy.importer.rdf_importer import RDFImporter
    assert iri_segment("Scavo archeologico") == "Scavo%20archeologico"
    assert iri_segment("Αρχαιολογική") == "Αρχαιολογική"
    assert iri_segment("3f2a-uuid_ok.1") == "3f2a-uuid_ok.1"
    g = _unit_with_states()
    g.graph_id = "Scavo archeologico"
    back = RDFImporter().parse(api.project_ttl(g))
    back = back if isinstance(back, list) else list(back.values()) if isinstance(back, dict) else [back]
    assert [x.graph_id for x in back] == ["Scavo archeologico"]


# ── 4 · the sign inside the frame: the hammer of the UL, the brush of the
#        pictorial US (visual rules 1.6.73, drafts; 1.6.74, MICRO-PT81:
#        approved, and the pictorial US reads the EM quale layer_nature) ──────

RULES = ROOT / "src/s3dgraphy/JSON_config/em_visual_rules.json"
STARC = "https://w3id.org/extendedmatrix/profile/starc/vocab/types/"
NATURE = "https://w3id.org/extendedmatrix/vocab/layer-nature/"


def _rules():
    return json.loads(RULES.read_text("utf-8"))


def test_4_the_corner_marks_and_the_variant_are_declared_and_approved():
    r = _rules()
    assert r["version"] in ("1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82")  # 1.6.75 MICRO-PT96
    t = r["2d_render_glyph_types"]
    cm = t["corner_marks"]
    # 1.6.80 (MICRO-PYA12): the component's sign on its four types, a draft
    assert cm["by_type"] == {"UL": "mark:hammer", "COMP": "mark:component", "serCOMP": "mark:component",
                             "COMPD": "mark:component", "serCOMPD": "mark:component"}
    assert cm["by_variant"] == {"US:pictorial": "mark:brush"}
    assert cm["placement"]["corner"] == "top_right" and 0 < cm["placement"]["size"] < 0.5
    v = t["variant_glyphs"]["US:pictorial"]
    assert v["of"] == "US" and v["computed"] == "s3dgraphy.pictorial.is_pictorial"
    assert v["corner_mark"] == "mark:brush" and not v.get("draft")
    # MICRO-PT81: the EM quale, no STARC term in the core
    assert v["when_property"]["qualia"] == ["layer_nature"]
    assert not any(STARC in c for c in v["when_property"]["concepts"])
    for key in ("mark:hammer", "mark:brush", "US:pictorial"):
        g = r["2d_glyphs"][key]
        assert not g.get("draft") and not g["source"].startswith("src/2D/bozze/")
    # the redrawn UL took the place of the official one
    assert not (ROOT / "src/s3dgraphy/JSON_config/src/2D/bozze/UL.svg").exists()
    assert "BOZZA" not in (ROOT / "src/s3dgraphy/JSON_config/src/2D/UL.svg").read_text()


def test_4_the_glyphs_are_in_step_with_their_svgs():
    from s3dgraphy.tools.glyphs_from_svg import problems
    assert problems() == []


def _layered():
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    from s3dgraphy.nodes.property_node import PropertyNode
    g = Graph(graph_id="icon")
    for nid in ("support", "paint", "prep"):
        g.add_node(StratigraphicUnit(node_id=nid, name=nid))
    from s3dgraphy.nodes.stratigraphic_node import WorkingUnit
    g.add_node(WorkingUnit(node_id="ul1", name="UL1"))

    def prop(owner, quale, concept=None, value="x"):
        p = PropertyNode(node_id=f"{owner}_{quale}", name=quale, value=value, property_type=quale)
        if concept:
            p.data = {"concept": {"concept": concept}}
        g.add_node(p)
        g.add_edge(f"e_{owner}_{quale}", owner, p.node_id, "has_property")
    # MICRO-PT81: the nature of the layer, the EM term (a concept, or the key)
    prop("paint", "layer_nature", NATURE + "pictorial", "Painting")
    prop("prep", "layer_nature", None, "pictorial")
    prop("support", "type", STARC + "decorationtype/painting", "Painting")  # a STARC term: no longer
    return g


def test_4_a_us_is_pictorial_by_its_layer_nature():
    from s3dgraphy.pictorial import is_pictorial, pictorial_units, corner_mark_of
    g = _layered()
    assert pictorial_units(g) == ["paint", "prep"]
    assert not is_pictorial(g, "support") and not is_pictorial(g, "ul1")
    assert corner_mark_of(g, "paint") == "mark:brush"
    assert corner_mark_of(g, "support") is None
    assert corner_mark_of(g, "ul1") == "mark:hammer"


def test_4_derynia_pictorial_layers_are_those_of_e_d():
    """«a Derynia sono pittoriche le preparazioni, il bolo, la doratura, la
    pittura originale e i ritocchi; il supporto ligneo e la tela restano US
    semplici» — with the starc mapping of em-profiles (sibling checkout)."""
    mapping = ROOT.parent / "em-profiles/profiles/starc/data/mappings/derynia_object.json"
    xml = ROOT.parent / "em-profiles/tests/fixtures/starc/derynia_fig11.xml"
    if not mapping.exists():
        pytest.skip("no em-profiles beside this checkout")
    import xml.etree.ElementTree as ET
    from s3dgraphy import api
    from s3dgraphy.graph import Graph
    from s3dgraphy.pictorial import is_pictorial
    # the fixture of Fig. 11 has no decorations: they are added here in the
    # shape of Object1.xml (positions, types, techniques as CyI writes them)
    tree = ET.parse(xml)
    node = tree.getroot().find("Object")
    if node is None:
        pytest.skip("the Fig. 11 fixture has no Object")
    for tag in ("ObjectDetailedDocumentation", "ObjectDescription", "ObjectSides",
                "ObjectSide", "ObjectSideDecoration"):
        child = node.find(tag)
        node = child if child is not None else ET.SubElement(node, tag)
    deco = node
    for pos, typ, tech in (("Pictorial - original layer", "Painting", "Tempera"),
                           ("Pictorial - inpaint layer", "Painting", "Tempera"),
                           ("Gilding", "Gilding", "Water gilding"),
                           ("Preparation - upper layer", "", ""),
                           ("Preparation - lower layer", "", "")):
        d = ET.SubElement(deco, "Decoration")
        for tag, val in (("DecorationPosition", pos), ("DecorationType", typ),
                         ("DecorationTechnique", tech)):
            ET.SubElement(d, tag).text = val
    import tempfile, os
    tmp = tempfile.NamedTemporaryFile("wb", suffix=".xml", delete=False)
    tree.write(tmp)
    tmp.close()
    try:
        g = Graph(graph_id="icon")
        out = api.mapping_apply(json.loads(mapping.read_text("utf-8")), tmp.name,
                                graph=g, mode="bake")
    finally:
        os.unlink(tmp.name)
    assert out["ok"], out["errors"]
    units = {n.name: is_pictorial(g, n.node_id) for n in g.nodes if n.node_type == "US"}
    assert units.get("Wooden support (pine panel)") is False
    assert units.get("Canvas") is False
    assert units.get("Red bole (preparation of the gilding)") is True
    for name in ("Pictorial - original layer", "Pictorial - inpaint layer", "Gilding",
                 "Preparation - upper layer", "Preparation - lower layer"):
        assert units.get(name) is True, (name, units)
