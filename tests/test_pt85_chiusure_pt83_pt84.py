"""MICRO-PT85 (E.D., 19 Dec 2026, «mi torna, procedi» on the questions of the
PT83 and PT84 reports) — the closures.

2. **More than one arrival for a column of a table** (mapping grammar 1.8,
   ``also``): the grammar reads it, the contract checks it, the importers
   apply every arrival (csv, xlsx, sqlite), the desk draws one connector each.
3. **Transformations**: the existing keys, said in the grammar's documentation.
5. **The band «Relazioni»**: every row says the arc of the Matrix born of the
   relation (``matrix``), read from the connections datamodel's ``implies``.
9. **P103 and P62 on the functional units** (qualia 1.6.34): the predicate to
   the unit only where its RDF class falls within the predicate's domain.
"""
from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

import pytest

from s3dgraphy.mappings import authoring as A
from s3dgraphy.mappings import desk as D
from s3dgraphy.mappings.contract import check_targets

ROOT = Path(__file__).resolve().parents[1]
CRM = "http://www.cidoc-crm.org/cidoc-crm/"
AAT = "http://vocab.getty.edu/aat/"
NODE = "https://w3id.org/em/id/graph/pt85/node/"


def _mapping(fmt: str, **settings):
    return {"name": "pt85", "version": "1.0",
            "source_settings": {"format_type": fmt, **settings},
            "column_mappings": {
                "us": {"is_id": True, "node_type": "US"},
                "colore": {"property_name": "color",
                           "also": [{"property_name": "texture",
                                     "notes": [{"text": "the same word, read as texture",
                                                "author": "E.D.", "date": "2026-12-19",
                                                "status": "to_validate"}]}]}}}


ROWS = [("1", "rosso"), ("2", "giallo")]


def _props(graph):
    out = {}
    for n in graph.nodes:
        if getattr(n, "node_type", None) == "property":
            out.setdefault(getattr(n, "property_type", None), []).append(str(n.value))
    return {k: sorted(v) for k, v in out.items()}


# ── 2 · the grammar ──────────────────────────────────────────────────────────

def test_2_the_grammar_is_1_8():
    assert A.SCHEMA_VERSION == "1.13"  # PYA10
    for f in (ROOT / "src/s3dgraphy/mappings").rglob("*.json"):
        m = json.loads(f.read_text("utf-8"))
        if isinstance(m, dict) and "_validated_against" in m:
            # the transition copy has the number of its package (PYA10)
            grammar = "1.11" if f.name == "pyarchinit_us_mapping.json" else "1.13"
            assert m["_validated_against"]["schema_version"] == grammar, f.name


def test_2_also_expands_into_entries_reading_the_column():
    cols = A.expand_also(_mapping("csv")["column_mappings"])
    assert list(cols) == ["us", "colore", "colore#2"]
    assert "also" not in cols["colore"]
    assert cols["colore#2"]["source_column"] == "colore"
    assert cols["colore#2"]["property_name"] == "texture"
    assert cols["colore#2"]["display_name"] == "texture"
    # a block without also comes back as it is
    plain = {"a": {"is_id": True}}
    assert A.expand_also(plain) is plain
    # a name already taken (an XML's #2) is skipped
    taken = {"x": {"source_path": "x", "property_name": "color",
                   "also": [{"property_name": "texture"}]},
             "x#2": {"source_path": "x", "property_name": "finish"}}
    out = A.expand_also(taken)
    assert out["x#3"]["source_path"] == "x" and out["x#3"]["source_column"] == "x"


def test_2_validation_and_contract():
    m = _mapping("csv")
    assert A.validate_mapping(m)["ok"]
    assert check_targets(m) == []
    bad = _mapping("csv")
    bad["column_mappings"]["colore"]["also"] = [{"is_id": True, "property_name": "texture"},
                                               {"notes": []}, "x"]
    errs = A.validate_mapping(bad)["errors"]
    assert any("also[0] carries is_id" in e for e in errs)
    assert any("also[1] arrives nowhere" in e for e in errs)
    assert any("also[2] is not an object" in e for e in errs)
    wrong = _mapping("csv")
    wrong["column_mappings"]["colore"]["also"] = [{"property_name": "no_such_quale_pt85"}]
    assert any("no_such_quale_pt85" in e for e in check_targets(wrong))


def test_2_notes_of_an_arrival_are_entries():
    from s3dgraphy.mappings.annotations import entries
    where = [w for w, _n, _e in entries(_mapping("csv"))]
    assert "column_mappings.colore.also[0]" in where


def test_2_the_csv_importer_applies_every_arrival(tmp_path):
    src = tmp_path / "t.csv"
    with src.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["us", "colore"])
        w.writerows(ROWS)
    r = A.apply_mapping(_mapping("csv"), str(src), mode="bake")
    assert r["ok"], r["errors"]
    props = _props(r["graph"])
    assert props["color"] == props["texture"] == ["giallo", "rosso"]


def test_2_the_xlsx_importer_applies_every_arrival(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    src = tmp_path / "t.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Foglio1"
    ws.append(["us", "colore"])
    for row in ROWS:
        ws.append(list(row))
    wb.save(src)
    # the xlsx path loads its mapping BY NAME from the registry (save, then
    # apply): the registry's reading expands `also` as well
    from s3dgraphy.mappings import mapping_registry
    m = _mapping("xlsx", sheet_name="Foglio1")
    reg = tmp_path / "reg"
    reg.mkdir()
    (reg / "pt85xlsx_mapping.json").write_text(json.dumps(m), encoding="utf-8")
    mapping_registry.add_mapping_directory("generic", str(reg))
    r = A.apply_mapping(m, str(src), mode="bake", mapping_name="pt85xlsx_mapping")
    assert r["ok"], r["errors"]
    props = _props(r["graph"])
    assert props["color"] == props["texture"] == ["giallo", "rosso"]
    assert not [w for w in r["warnings"] if "colore#2" in w]


def test_2_the_sqlite_importer_applies_every_arrival(tmp_path):
    src = tmp_path / "t.sqlite"
    con = sqlite3.connect(src)
    con.execute("CREATE TABLE us_table (us TEXT, colore TEXT)")
    con.executemany("INSERT INTO us_table VALUES (?, ?)", ROWS)
    con.commit()
    con.close()
    r = A.apply_mapping(_mapping("sqlite", table_name="us_table"), str(src), mode="bake")
    assert r["ok"], r["errors"]
    props = _props(r["graph"])
    assert props["color"] == props["texture"] == ["giallo", "rosso"]


def test_2_the_desk_draws_one_connector_per_arrival():
    out = D.arrivals_and_connectors(_mapping("csv"))
    mine = [c for c in out["connectors"] if c["column"] == "colore"]
    assert [c["arrival"] for c in mine] == ["quale:color", "quale:texture"]
    second = mine[1]
    assert second["path"] == ["column_mappings", "colore", "also", 0]
    assert second["status"] == "to_validate"
    assert second["id"] == "colore+1→quale:texture"


def test_3_transformations_are_the_existing_keys():
    doc = (ROOT / "docs/importers/mapping_schema.rst").read_text("utf-8")
    assert "``also``" in doc
    assert "No ``transform`` key" in doc or "no ``transform`` key" in doc
    assert "No ``transform`` key is added" in A.__doc__


# ── 5 · the band says the arc of the Matrix ──────────────────────────────────

def test_5_matrix_arc_from_the_datamodel():
    assert D.matrix_arc("overlies") == {"edge": "is_after", "reading": "after"}
    assert D.matrix_arc("is_overlain_by") == {"edge": "is_after", "reading": "before"}
    assert D.matrix_arc("cuts")["reading"] == "after"
    assert D.matrix_arc("equals") == {"edge": "has_same_time", "reading": "same"}
    assert D.matrix_arc("has_property") is None
    assert D.matrix_arc(None) is None


def test_5_every_band_row_of_pyarchinit_says_its_arc():
    m = json.loads((ROOT / "src/s3dgraphy/mappings/pyarchinit/pyarchinit_us_mapping.json")
                   .read_text("utf-8"))
    band = {r["source"]: r for r in D.relation_band(m) if r["kind"] == "voice"}
    assert band["Copre"]["target"] == "overlies"
    assert band["Copre"]["matrix"] == {"edge": "is_after", "reading": "after"}
    assert band["Coperto da"]["matrix"]["reading"] == "before"
    assert band["Uguale a"]["matrix"]["edge"] == "has_same_time"
    assert all("matrix" in r for r in D.relation_band(m))


# ── 9 · P103 and P62 on the functional units ─────────────────────────────────

def _graph():
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
    from s3dgraphy.nodes.property_node import PropertyNode
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    g = Graph(graph_id="pt85")
    g.add_node(StratigraphicUnit(node_id="u1", name="US1"))
    g.add_node(FunctionalUnitNodeGroup(node_id="fu1", name="Cappella"))
    rows = [("primary_function", "300054290"), ("secondary_functions", "300054296"),
            ("iconographic_subject", "300380253"), ("construction_technique", "300053620"),
            ("material_type", "300011443"), ("color", "300126225")]
    for owner in ("u1", "fu1"):
        for q, t in rows:
            p = PropertyNode(node_id=f"{owner}_{q}", name=q, value=q, property_type=q)
            p.data = {"concept": {"concept": AAT + t, "label": q}}
            g.add_node(p)
            g.add_edge(f"e_{owner}_{q}", owner, p.node_id, "has_property")
    return g


def test_9_the_qualia_declare_p103_and_p62():
    q = json.loads((ROOT / "src/s3dgraphy/JSON_config/em_qualia_types.json").read_text("utf-8"))
    assert q["metadata"]["version"] == "1.6.44"
    by = {x["id"]: x for c in q["qualia_categories"] for s in c["subcategories"].values()
          for x in s["qualia"]}
    assert by["primary_function"]["mappings"]["term_unit_predicate"] == "crm:P103_was_intended_for"
    assert by["secondary_functions"]["mappings"]["term_unit_predicate"] == "crm:P103_was_intended_for"
    assert by["iconographic_subject"]["mappings"]["term_unit_predicate"] == "crm:P62_depicts"
    assert "term_unit_predicate" not in by["construction_technique"]["mappings"]


def test_9_p103_p62_on_the_functional_unit_only():
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy import api
    U = rdflib.URIRef
    r = rdflib.Graph().parse(data=api.project_ttl(_graph()), format="turtle")
    P103, P62, P45 = U(CRM + "P103_was_intended_for"), U(CRM + "P62_depicts"), U(CRM + "P45_consists_of")
    fu, us = U(NODE + "fu1"), U(NODE + "u1")
    assert (fu, P103, U(AAT + "300054290")) in r
    assert (fu, P103, U(AAT + "300054296")) in r
    assert (fu, P62, U(AAT + "300380253")) in r
    # the US is an E18, not an E71: the term stays on the property
    assert not list(r.objects(us, P103)) and not list(r.objects(us, P62))
    assert (U(NODE + "u1_primary_function"), U(CRM + "P2_has_type"), U(AAT + "300054290")) in r
    # the material on both (E18); no production minted for the technique
    assert (us, P45, U(AAT + "300011443")) in r and (fu, P45, U(AAT + "300011443")) in r
    assert not [s for s in r.subjects() if str(s).endswith("/production")]


def test_9_the_terms_come_back_without_warnings(tmp_path):
    pytest.importorskip("rdflib")
    from s3dgraphy import api
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = _graph()
    f = tmp_path / "g.ttl"
    f.write_text(api.project_ttl(g), encoding="utf-8")
    imp = RDFImporter()
    back = imp.parse(str(f))
    back = back if hasattr(back, "nodes") else next(iter(back.values())) \
        if isinstance(back, dict) else back[0]
    assert not imp.warnings
    from s3dgraphy.terms import convert, term_of
    assert term_of(back.find_node_by_id("fu1_primary_function"), back)["concept"] == AAT + "300054290"
    for p in list(g.nodes):
        convert(g, p)                                   # the graph was written in the older form
    assert len(back.edges) == len(g.edges)
