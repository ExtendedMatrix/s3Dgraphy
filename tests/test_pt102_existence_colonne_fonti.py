"""MICRO-PT102 — `existence` in the vocabulary, the columns of the source list.

E.D., 23 Dec 2026, 06:39: «Sì a tutto e ok alle proposte alle 4 domande» (the
questions of the PT99 and PT100 reports).

1. `existence` is a quale (qualia 1.6.35, epistemic › assertion): a statement
   in words, de facto required for the units reconstructed by typology; the
   graphs that wrote `existence` or `esistenza` without the quale stay valid and
   are read as it, never rewritten.
2. The columns of the source list: «original id.» → a property of the document
   with the quale inventory_number; «Notes» after the description (the
   comparison on the composed text: never twice, a later note is a difference);
   «Type» → a table of correspondences onto the document's closed fields in the
   mapping (value_terms {"fields": …}, grammar 1.10) — a value without an entry
   does not enter and the plan lists it; «Url» as it is.
"""

import json

import pytest

from s3dgraphy import api
from s3dgraphy.datamodel import JSON_CONFIG
from s3dgraphy.graph import Graph
from s3dgraphy.importer import source_list as SL
from s3dgraphy.mappings import value_terms as VT
from s3dgraphy.mappings.authoring import SCHEMA_VERSION, validate_mapping
from s3dgraphy.terms import quale_of

openpyxl = pytest.importorskip("openpyxl")


def _qualia():
    return json.loads((JSON_CONFIG / "em_qualia_types.json").read_text(encoding="utf-8"))


def _translations():
    return json.loads((JSON_CONFIG / "datamodel_translations.json").read_text(encoding="utf-8"))


# ── 1. existence ────────────────────────────────────────────────────────────

def test_existence_is_a_quale_of_the_epistemic_family():
    q = _qualia()
    assert q["metadata"]["version"] == "1.6.37"
    epi = next(c for c in q["qualia_categories"] if c["id"] == "epistemic")
    entry = next(x for x in epi["subcategories"]["assertion"]["qualia"] if x["id"] == "existence")
    assert entry["data_type"] == "string" and entry["natural_language"] is True
    assert entry["mappings"]["cidoc_crm"] == "crminf:I4_Proposition_Set"
    for word in ("USV/n", "VSF", "serUSVn", "serVSF", "not a yes/no"):
        assert word in entry["description"]


@pytest.mark.parametrize("name", ["existence", "Existence", "esistenza", "Esistenza"])
def test_the_graphs_already_written_are_read_as_the_quale(name):
    assert quale_of(name) == "existence"


def test_existence_is_labelled_in_every_language():
    tr = _translations()
    assert tr["version"] == "1.43"
    label = tr["qualia"]["existence"]["label"]
    assert label["it"] == "Esistenza"
    for lang in tr["languages"]:
        assert label.get(lang), lang
    assert tr["qualia_subcategories"]["assertion"]["label"]["it"]
    assert tr["property_names"]["esistenza"]["label"]["en"] == "Existence"


def test_the_qualia_list_offers_existence_by_its_name():
    from s3dgraphy.tools.datamodel_i18n import qualia_label
    assert qualia_label("existence", "it") == "Esistenza"


@pytest.mark.parametrize("name", ["existence", "esistenza"])
def test_the_belief_holds_the_virtual_unit_whatever_the_name(tmp_path, name):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import export_single_graph_to_rdf
    from s3dgraphy.nodes.extractor_node import ExtractorNode
    from s3dgraphy.nodes.property_node import PropertyNode
    from s3dgraphy.utils.utils import get_stratigraphic_node_class
    g = Graph(graph_id="pt102")
    unit = get_stratigraphic_node_class("USVn")("u1", "USV100", description="a column")
    prop = PropertyNode("p1", name, value="the cuttings in the stylobate")
    ext = ExtractorNode("e1", "D.01.01", description="the cuttings")
    for n in (unit, prop, ext):
        g.add_node(n)
    g.add_edge("x1", "u1", "p1", "has_property")
    g.add_edge("x2", "p1", "e1", "has_data_provenance")
    out = tmp_path / "g.ttl"
    export_single_graph_to_rdf(g, str(out))
    store = rdflib.Graph().parse(str(out))
    targets = {str(o) for _s, p, o in store if str(p).endswith("J4_that")}
    assert any(t.endswith("u1") for t in targets), targets
    # the file is not rewritten: the property keeps the name it had
    assert prop.name == name


# ── 2. the grammar: value_terms onto the datamodel's closed fields ───────────

def test_the_grammar_says_the_closed_fields():
    assert SCHEMA_VERSION == "1.10"
    allowed = VT.closed_fields("DocumentNode")
    assert "3d_object" in allowed["content_nature"]
    assert "3d_model" in allowed["document_subtype"]
    assert VT.closed_fields("PropertyNode") == {}


def test_a_field_or_a_term_the_datamodel_does_not_have_is_refused():
    col = {"node_type": "DocumentNode", "value_terms": {"terms": {
        "3D": {"fields": {"content_nature": "4d_object"}},
        "x": {"fields": {"colour": "red"}},
        "y": {"fields": {"document_type": "bibliographic_documentation",
                         "document_subtype": "3d_model"}}}}}
    errors, _w = VT.check("Type", col)
    assert any("4d_object" in e for e in errors)
    assert any("'colour'" in e for e in errors)
    assert any("subtype '3d_model' is of 'spatial_documentation'" in e for e in errors)


def test_a_value_without_correspondence_has_no_fields():
    col = {"node_type": "DocumentNode", "value_terms": {"terms": {
        "Photo": {"fields": {"content_nature": "2d_object"}}}}}
    assert VT.is_fields_column(col)
    assert VT.fields_for(col, " photo ") == {"content_nature": "2d_object"}
    assert VT.fields_for(col, "Analisi documentale") is None
    assert VT.unmapped_values(col, ["Photo", "Analisi documentale"]) == ["Analisi documentale"]


@pytest.mark.parametrize("name", ["em_sourcelist_en", "em_sourcelist_it"])
def test_the_source_list_mappings_hold(name):
    from s3dgraphy.mappings import mapping_registry
    m = mapping_registry.load_mapping(name, "source_list")
    assert validate_mapping(m)["errors"] == []
    assert m["_validated_against"]["schema_version"] == "1.10"
    typ = m["column_mappings"]["Tipo" if name.endswith("_it") else "Type"]
    terms = typ["value_terms"]["terms"]
    # English and Italian side by side, from the values measured
    for v in ("3D", "Photo", "engraving", "Perspective drawing", "immagini;testo",
              "PDF file", "Rilievo fotografico", "incisione"):
        assert VT.fields_for(typ, v), v
    # MICRO-PT104 (E.D. 23 Dec 2026): read as a text, the fields of «Text»
    assert VT.fields_for(typ, "Analisi documentale") == VT.fields_for(typ, "Text")
    assert "Diario di scavo" not in terms


# ── 3. the source list ───────────────────────────────────────────────────────

HEADER = ["Name", "Description", "Url", "Property that can validate", "original id.",
          "Type", "Preview", "Notes"]


def _book(path, rows, header=HEADER):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "sources"
    ws.append(header)
    for r in rows:
        ws.append(r)
    wb.save(path)
    return str(path)


def _docs(g):
    return {n.name: n for n in g.nodes if n.node_type == "document"}


ROWS = [
    ["D.01", "Photogrammetric model", "Demetrescu 2015", "geometry", None, "3D", None, None],
    ["D.02", "Dodwell's engraving", "Cifarelli 2004, p. 26", "shape", "ASR, Fondo Disegni, b.12",
     "engraving", None, "Converted to svg"],
    ["D.03", "Excavation diary", "http://example.org/d3", None, None, "Diario di scavo",
     None, None],
    ["D.04", "Archive analysis", None, None, None, "Analisi documentale", None, None],
]


def test_the_columns_enter_as_decided(tmp_path):
    path = _book(tmp_path / "s.xlsx", ROWS)
    g = Graph(graph_id="g")
    r = api.source_list_apply(g, path)
    d = _docs(g)
    assert d["D.02"].description == "Dodwell's engraving\n\nNotes: Converted to svg"
    assert d["D.02"].url == "Cifarelli 2004, p. 26"
    assert d["D.01"].data["content_nature"] == "3d_object"
    assert d["D.01"].data["document_type"] == "spatial_documentation"
    assert d["D.01"].data["document_subtype"] == "3d_model"
    assert d["D.02"].data["content_nature"] == "2d_object"
    # no correspondence: nothing enters, and the plan says it
    assert not {"content_nature", "document_subtype"} & set(d["D.03"].data)
    assert [(u["value"], u["names"]) for u in r["unmapped_terms"]] == [
        ("Diario di scavo", ["D.03"])]
    # MICRO-PT104: «Analisi documentale» is a text
    assert d["D.04"].data["content_nature"] == "2d_object"
    # original id. → a property of the document, quale inventory_number
    props = [g.find_node_by_id(e.edge_target) for e in g.edges
             if e.edge_type == "has_property" and e.edge_source == d["D.02"].node_id]
    assert [(p.name, p.property_type, p.value) for p in props] == [
        ("inventory_number", "inventory_number", "ASR, Fondo Disegni, b.12")]
    # two columns stay in the sheet, said
    assert {e["column"] for e in r["excluded"]} == {"Property that can validate"}


def test_the_same_list_again_changes_nothing(tmp_path):
    path = _book(tmp_path / "s.xlsx", ROWS)
    g = Graph(graph_id="g")
    api.source_list_apply(g, path)
    n, e = len(g.nodes), len(g.edges)
    p = api.source_list_plan(path, graph=g)
    assert p["counts"]["new"] == 0 and p["counts"]["different"] == 0
    again = api.source_list_apply(g, path)
    assert again["dtc_id"] is None
    assert (len(g.nodes), len(g.edges)) == (n, e)
    # the note is never added twice
    assert _docs(g)["D.02"].description.count("Converted to svg") == 1


def test_a_note_written_later_is_a_difference(tmp_path):
    g = Graph(graph_id="g")
    api.source_list_apply(g, _book(tmp_path / "a.xlsx", ROWS))
    later = [list(r) for r in ROWS]
    later[0][7] = "Reprocessed in 2024"
    later[0][4] = "INV 7"
    path = _book(tmp_path / "b.xlsx", later)
    p = api.source_list_plan(path, graph=g)
    diffs = {x["field"]: x for d in p["different"] for x in d["diffs"]}
    assert diffs["description"]["kind"] == "conflict"
    assert diffs["description"]["sheet"].endswith("Notes: Reprocessed in 2024")
    assert diffs["inventory_number"]["kind"] == "fill"
    r = api.source_list_apply(g, path, take_sheet=["D.01:description"])
    d = _docs(g)["D.01"]
    assert d.description == "Photogrammetric model\n\nNotes: Reprocessed in 2024"
    assert SL.graph_value(d, "inventory_number", g) == "INV 7"
    assert {(x["name"], x["field"]) for x in r["filled"]} == {("D.01", "inventory_number")}


def test_the_italian_list_says_note_and_types_in_italian(tmp_path):
    header = ["Nome", "Descrizione", "Url", "Proprietà che può validare", "id. originario",
              "Tipo", "Anteprima", "Note"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "sources"
    ws.append(["San Pietro"])
    ws.append(header)
    ws.append(["D.01", "Pianta del 1764", None, None, "ASR b.3", "Pianta", None, "ridisegnata"])
    path = tmp_path / "it.xlsx"
    wb.save(path)
    g = Graph(graph_id="g")
    r = api.source_list_apply(g, str(path))
    assert r["mapping"] == "em_sourcelist_it"
    d = _docs(g)["D.01"]
    assert d.description == "Pianta del 1764\n\nNote: ridisegnata"
    assert d.data["document_subtype"] == "technical_drawing"
    assert SL.graph_value(d, "inventory_number", g) == "ASR b.3"


def test_the_generic_importer_reads_the_table_too(tmp_path):
    """The XLSX importer of the mappings honours the same table: the closed
    fields on the node, no property «Type», a value without an entry warned."""
    from s3dgraphy.mappings import mapping_registry
    header = ["Nome", "Descrizione", "Url", "Proprietà che può validare", "id. originario",
              "Tipo", "Anteprima"]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "sources"
    ws.append(["San Pietro"])
    ws.append(header)
    ws.append(["D.01", "Rilievo", None, None, None, "3D", None])
    ws.append(["D.02", "Diario", None, None, None, "Diario di scavo", None])
    ws.append(["D.03", "Analisi", None, None, None, "Analisi documentale", None])
    path = tmp_path / "it.xlsx"
    wb.save(path)
    mapping = mapping_registry.load_mapping("em_sourcelist_it", "source_list")
    g = Graph(graph_id="sl")
    res = api.mapping_apply(mapping, str(path), graph=g, mapping_name="em_sourcelist_it")
    assert res["ok"], res["errors"]
    d = _docs(g)
    assert d["D.01"].data.get("content_nature") == "3d_object"
    assert "content_nature" not in d["D.02"].data
    assert not any(n.node_type == "property" and n.name in ("Tipo", "Type") for n in g.nodes)
    assert any("Diario di scavo" in w for w in res.get("warnings") or []), res.get("warnings")
    assert d["D.03"].data.get("content_nature") == "2d_object"     # MICRO-PT104
