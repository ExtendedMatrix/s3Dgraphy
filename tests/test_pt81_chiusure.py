"""MICRO-PT81 (E.D., 19 Dec 2026) — the closures of PT79 and PT80.

1. **The nature of the layer, a general EM quale**: ``layer_nature`` (qualia
   1.6.31), a closed list of EM terms with «pictorial» among them, translated
   EN/IT; the visual rule ``US:pictorial`` reads it instead of the eight STARC
   terms of 1.6.73 (no community term in the core, no field in ``data``).
2. **The UL with the hammer in the corner approved**, US:pictorial and the two
   signs out of the drafts; below a frame 16 px high the sign is not drawn.
3. **The ids of the pyArchInit graphs**: a slug of the site, the same in the
   mapper and in the sync; the site stays the graph's name.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "src/s3dgraphy/JSON_config"
MINI = ROOT / "tests" / "sync" / "fixtures" / "mini_volterra.sqlite"
NATURE = "https://w3id.org/extendedmatrix/vocab/layer-nature/"


def _quale(qid):
    q = json.loads((CONFIG / "em_qualia_types.json").read_text("utf-8"))
    return q, next(x for c in q["qualia_categories"] for s in c["subcategories"].values()
                   for x in s["qualia"] if x["id"] == qid)


# ── 1 · the quale ─────────────────────────────────────────────────────────────

def test_1_the_quale_layer_nature_is_declared_with_its_terms():
    q, ln = _quale("layer_nature")
    assert q["metadata"]["version"] == "1.6.44"  # 1.6.32 MICRO-PT82: support
    assert ln["data_type"] == "controlled_vocabulary"
    assert ln["values"] == ["natural_deposit", "anthropic_deposit", "construction",
                            "coating", "pictorial", "protective", "support"]  # support: MICRO-PT82
    assert list(ln["terms"]) == ln["values"]
    assert ln["terms"]["pictorial"]["concept"] == NATURE + "pictorial"
    assert all(t["concept"].startswith(NATURE) for t in ln["terms"].values())
    assert ln["vocabulary"]["scheme"] == NATURE
    # RDF as the quale type: the unit has the term as its type
    assert ln["mappings"]["cidoc_crm"] == "E55_Type"
    assert ln["mappings"]["unit_predicate"] == "crm:P2_has_type"
    assert ln["references"], "the values come from the literature"


def test_1_the_quale_and_its_terms_are_translated():
    from s3dgraphy.tools import datamodel_i18n as i18n
    assert i18n.qualia_label("layer_nature", "it") == "Natura dello strato"
    assert i18n.qualia_label("layer_nature", "en") == "Layer Nature"
    assert i18n.qualia_value_label("layer_nature", "pictorial", "it") == "Pittorico"
    assert i18n.qualia_value_label("layer_nature", "pictorial", "en") == "Pictorial"
    assert i18n.qualia_value_label("layer_nature", "natural_deposit", "it") == "Deposito naturale"
    assert i18n.qualia_value_label("layer_nature", "nope", "it") is None
    tr = json.loads((CONFIG / "datamodel_translations.json").read_text("utf-8"))
    assert tr["version"] == "1.56"  #  1.38 dal 20 dic 2026 (MICRO-PT88: node_elements.research_question, la domanda dello studio EN + IT); 1.37 MICRO-PT82: value_support


def test_1_the_unit_has_its_nature_as_a_type_in_rdf():
    """As the quale type: <unit> crm:P2_has_type <the term> when the property
    carries one (MICRO-PT82, qualia 1.6.32), else <the PropertyNode>, an E55."""
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy import api
    g = _icon()
    rdf = rdflib.Graph().parse(data=api.project_ttl(g), format="turtle")
    U = rdflib.URIRef
    CRM = "http://www.cidoc-crm.org/cidoc-crm/"
    node = "https://w3id.org/em/id/graph/icon/node/"
    assert (U(node + "bole"), U(CRM + "P2_has_type"), U(NATURE + "pictorial")) in rdf
    assert (U(node + "bole_ln"), rdflib.RDF.type, U(CRM + "E55_Type")) in rdf
    assert (U(node + "paint"), U(CRM + "P2_has_type"), U(node + "paint_ln")) in rdf


# ── 1 · the rule reads the quale ──────────────────────────────────────────────

RULES = CONFIG / "em_visual_rules.json"


def _rules():
    return json.loads(RULES.read_text("utf-8"))


def test_1_the_rule_names_the_em_quale_not_a_community():
    r = _rules()
    assert r["version"] in ("1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82")  # 1.6.75 MICRO-PT96
    v = r["2d_render_glyph_types"]["variant_glyphs"]["US:pictorial"]
    w = v["when_property"]
    assert w["qualia"] == ["layer_nature"]
    assert w["values"] == ["pictorial"]
    assert w["concepts"] == [NATURE + "pictorial"]
    assert not any("/profile/" in c for c in w["concepts"])   # no community term


def _icon():
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.property_node import PropertyNode
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit, WorkingUnit
    g = Graph(graph_id="icon")
    for nid in ("support", "bole", "paint", "plaster"):
        g.add_node(StratigraphicUnit(node_id=nid, name=nid))
    g.add_node(WorkingUnit(node_id="ul", name="UL1"))

    def nature(owner, value, concept=None):
        p = PropertyNode(node_id=f"{owner}_ln", name="layer_nature", value=value,
                         property_type="layer_nature")
        if concept:
            p.data = {"concept": {"concept": concept}}
        g.add_node(p)
        g.add_edge(f"e_{owner}", owner, p.node_id, "has_property")
    nature("bole", "Red bole", NATURE + "pictorial")      # a mapping: the word + the term
    nature("paint", "pictorial")                           # a menu: the key
    nature("plaster", "coating", NATURE + "coating")       # another nature
    return g


def test_1_a_us_is_pictorial_by_its_nature_term_or_key():
    from s3dgraphy.pictorial import corner_mark_of, is_pictorial, pictorial_units
    g = _icon()
    assert pictorial_units(g) == ["bole", "paint"]
    assert not is_pictorial(g, "support") and not is_pictorial(g, "plaster")
    assert corner_mark_of(g, "bole") == "mark:brush"
    assert corner_mark_of(g, "ul") == "mark:hammer"
    assert corner_mark_of(g, "plaster") is None


def test_1_no_field_in_data_of_the_unit():
    g = _icon()
    for nid in ("bole", "paint"):
        assert "layer_nature" not in (getattr(g.find_node_by_id(nid), "data", None) or {})


# ── 2 · approved, and not drawn below 16 px ───────────────────────────────────

def test_2_the_signs_and_the_pictorial_us_are_approved():
    r = _rules()
    t = r["2d_render_glyph_types"]
    assert not t["variant_glyphs"]["US:pictorial"].get("draft")
    marks = t["corner_marks"]["marks"]
    assert marks["mark:hammer"]["glyph"] == "src/2D/marks/hammer.svg"
    assert marks["mark:brush"]["glyph"] == "src/2D/marks/brush.svg"
    for key in ("mark:hammer", "mark:brush", "US:pictorial"):
        assert not marks.get(key, {}).get("draft")
        g = r["2d_glyphs"][key]
        assert not g.get("draft") and "bozze" not in g["source"]
        assert (CONFIG / g["source"]).is_file()
    assert t["corner_marks"]["placement"]["min_height_px"] == 16
    ul = (CONFIG / "src/2D/UL.svg").read_text("utf-8")
    assert "BOZZA" not in ul and "corner" in ul.lower()
    for name in ("UL.svg", "US_pictorial.svg", "hammer.svg", "brush.svg"):
        assert not (CONFIG / "src/2D/bozze" / name).exists(), name


def test_2_the_reprinted_sheet():
    svg = (ROOT / "docs/glyphs/pt81-signs.svg").read_text("utf-8")
    assert "approved (MICRO-PT81)" in svg and "12 PX" in svg
    assert (ROOT / "docs/glyphs/pt81-signs.pdf").is_file()


# ── 3 · the slug of the site ──────────────────────────────────────────────────

def test_3_the_slug():
    from s3dgraphy.hdto import site_graph_id
    assert site_graph_id("Scavo archeologico") == "scavo_archeologico"
    assert site_graph_id("Città di Castello") == "citta_di_castello"
    assert site_graph_id("  Area  A / 2 ") == "area_a_2"
    assert site_graph_id("TestSite") == "testsite"
    assert site_graph_id("Αρχαιολογική Ανασκαφή") == "αρχαιολογικη_ανασκαφη"
    assert site_graph_id("Archäologische Ausgrabung") == "archaologische_ausgrabung"
    assert site_graph_id("Săpătură Arheologică") == "sapatura_arheologica"
    assert site_graph_id("Scavo archeologico") == site_graph_id("Scavo archeologico")
    assert site_graph_id("···").startswith("site_")


def _two_sites(tmp_path) -> Path:
    db = tmp_path / "two.sqlite"
    shutil.copy(MINI, db)
    con = sqlite3.connect(db)
    cols = [r[1] for r in con.execute("PRAGMA table_info(us_table)")]
    rows = con.execute("SELECT * FROM us_table").fetchall()
    i_sito = cols.index("sito")
    pk = cols[0]
    top = con.execute(f"SELECT MAX({pk}) FROM us_table").fetchone()[0] or 0
    for k, row in enumerate(rows, 1):
        row = list(row)
        row[0] = top + k
        row[i_sito] = "Scavo archeologico"
        if "node_uuid" in cols:
            row[cols.index("node_uuid")] = None
        if "entity_uuid" in cols:
            row[cols.index("entity_uuid")] = None
        con.execute(f"INSERT INTO us_table VALUES ({','.join('?' * len(row))})", row)
    con.commit()
    con.close()
    return db


def test_3_the_mapper_and_the_sync_give_one_id(tmp_path):
    from s3dgraphy.mappings.authoring import apply_mapping
    from s3dgraphy.sync.graph_projector import GraphProjector
    mapping = json.loads((ROOT / "src/s3dgraphy/mappings/pyarchinit/pyarchinit_us_mapping.json")
                         .read_text("utf-8"))
    db = _two_sites(tmp_path)
    out = apply_mapping(mapping, str(db), mode="bake", mapping_name="pyarchinit_us_mapping")
    assert out["ok"], out["errors"]
    c = out["container"]
    assert sorted(c.graphs) == ["scavo_archeologico", "testsite"]
    assert c.graphs["scavo_archeologico"].name == "Scavo archeologico"
    for part in out["sites"]:
        theirs = GraphProjector().populate_graph(db, part["site"], include_paradata=False,
                                                 strict_schema=False)
        assert theirs.graph_id == part["graph_id"]
        assert theirs.name == part["site"]


def test_3_the_writer_reads_the_site_from_the_name_not_the_id():
    from s3dgraphy.graph import Graph
    from s3dgraphy.sync.graphml_writer import _site_name_of
    g = Graph(graph_id="scavo_archeologico", name="Scavo archeologico")
    assert _site_name_of(g) == "Scavo archeologico"
    g.name = {"default": "Scavo archeologico"}             # an em.json reloaded
    assert _site_name_of(g) == "Scavo archeologico"
