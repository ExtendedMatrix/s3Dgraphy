"""MICRO-PT94 (E.D., 22 Dec 2026): the pyArchInit mapping rebuilt on Enzo
Cocca's descriptions of the fields, the label composed with the site's code,
the grammar of composition (mapping grammar 1.9).

* the composition: empty parts fall with their separator, the first non-empty,
  zeros in front, substitutions, case, an unknown operation refused;
  ``node_name_template`` is a composition (same labels on the demo database);
* the mapping 1.7.0: valid, the contract, Enzo's description on every column of
  us_table with its source, the thesaurus list (source_list), the system
  columns, the voices of rapporti untouched;
* read by the code of TODAY — pyArchInit's own copy of the library, in a
  process of its own, when the checkout is there;
* the demo database (read only, copied): units, composed labels, the site's
  code in the study, the duplicates said and not renumbered;
* the way back unchanged on the columns that did not change.
"""
from __future__ import annotations

import copy
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from s3dgraphy import api
from s3dgraphy.mappings import annotations as A
from s3dgraphy.mappings import compose as C
from s3dgraphy.mappings import contract
from s3dgraphy.mappings.authoring import (SCHEMA_VERSION, apply_mapping, site_code_proposal,
                                          validate_mapping)

MAPPING = (Path(api.__file__).parent / "mappings" / "pyarchinit"
           / "pyarchinit_us_mapping.json")
PYA = Path.home() / "Documents" / "GitHub" / "pyarchinit_stratigraph"
DEMO = PYA / "resources" / "dbfiles" / "pyarchinit_db.sqlite"
SITE = "Scavo archeologico"


def _mapping():
    return json.loads(MAPPING.read_text(encoding="utf-8"))


@pytest.fixture
def demo(tmp_path):
    """The demo database of pyArchInit, COPIED (read only at its place)."""
    if not DEMO.is_file():
        pytest.skip("pyarchinit_stratigraph's demo database is not here")
    for suffix in ("", "-shm", "-wal"):
        src = Path(str(DEMO) + suffix)
        if src.exists():
            shutil.copy2(src, tmp_path / ("demo.sqlite" + suffix))
    return tmp_path / "demo.sqlite"


# ── the composition ──────────────────────────────────────────────────────────

LABEL = {"parts": [{"param": "site_code"}, {"column": "area"}, {"column": "settore"},
                   {"parts": [{"column": "unita_tipo"}, {"column": "us"}], "separator": ""}],
         "separator": "."}


def test_empty_parts_fall_with_their_separator():
    row = {"area": "1", "settore": "1", "unita_tipo": "USM", "us": "102"}
    assert C.value(LABEL, row, {"site_code": "GT16"}) == "GT16.1.1.USM102"
    assert C.value(LABEL, {**row, "settore": "  "}, {"site_code": "GT16"}) == "GT16.1.USM102"
    # no site code given: the part falls, as before
    assert C.value(LABEL, row) == "1.1.USM102"
    assert C.value(LABEL, {"us": "7"}) == "7"


def test_the_first_non_empty_zeros_substitution_and_case():
    spec = {"parts": [{"first_of": ["quota_abs", "quota_relativa"]},
                      {"column": "us", "pad": 4},
                      {"column": "area", "replace": {"Area 1": "a1"}, "case": "upper"}],
            "separator": "|"}
    assert C.value(spec, {"quota_abs": "", "quota_relativa": "-0.20", "us": "12",
                          "area": "Area 1"}) == "-0.20|0012|A1"
    assert C.value(spec, {"quota_abs": "488.27", "us": "12345", "area": "B"}) == "488.27|12345|B"
    # a value not in the table stays; zeros never on an empty part
    assert C.value({"column": "us", "pad": 3}, {"us": ""}) == ""
    assert C.value({"column": "a", "case": "lower"}, {"a": "USM"}) == "usm"


def test_an_unknown_operation_is_refused():
    bad = {"parts": [{"column": "us", "eval": "1+1"}], "separator": "."}
    errors = C.check(bad)
    assert errors and "unknown operation 'eval'" in errors[0]
    with pytest.raises(ValueError):
        C.value(bad, {"us": "1"})
    assert C.check({"parts": [{"param": "year"}]})          # an unknown parameter
    assert C.check({"parts": [{"column": "a", "text": "b"}]})  # two sources
    assert C.check({"column": "a", "pad": True})
    # the validator of the mapping says it too, on the label and on an arrival
    m = _mapping()
    m["table_settings"]["name_compose"] = bad
    m["column_mappings"]["etichetta"] = {"property_name": "color", "compose": {"column": "x", "upper": 1}}
    verdict = validate_mapping(m)
    assert not verdict["ok"]
    assert any("name_compose" in e and "eval" in e for e in verdict["errors"])
    assert any("'etichetta'" in e and "upper" in e for e in verdict["errors"])


def test_node_name_template_is_a_composition():
    spec = C.from_template("{area}.{settore}.{unita_tipo}{us}")
    assert spec == {"parts": [{"column": "area"}, {"column": "settore"},
                              {"parts": [{"column": "unita_tipo"}, {"column": "us"}],
                               "separator": ""}], "separator": "."}
    assert C.from_template("S{us}")["parts"] == [{"parts": [{"text": "S"}, {"column": "us"}],
                                                   "separator": ""}]


def test_the_template_and_its_composition_give_the_same_labels(demo):
    from s3dgraphy.importer.pyarchinit_importer import PyArchInitImporter
    m = _mapping()
    imp = PyArchInitImporter(str(demo), "pyarchinit_us_mapping")
    only_template = copy.deepcopy(m)
    only_template["table_settings"].pop("name_compose")
    imp.mapping = only_template
    spec = C.from_template(m["table_settings"]["node_name_template"])
    con = sqlite3.connect(demo)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute("SELECT * FROM us_table")]
    con.close()
    assert len(rows) == 510
    for row in rows:
        assert imp._resolve_node_name(dict(row), "us") == (C.value(spec, row) or str(row["us"]))
        # the 1.7.0 composition without a site code: the same label
        assert C.value(m["table_settings"]["name_compose"], row) == C.value(spec, row)


def test_a_composed_arrival_is_derived_and_imported(tmp_path):
    csv = tmp_path / "t.csv"
    csv.write_text("ID,area,colore\n1,A,Bruno\n2,,Grigio\n", encoding="utf-8")
    m = {"name": "t", "source_settings": {"format_type": "csv"},
         "column_mappings": {
             "ID": {"is_id": True, "node_type": "US"},
             "colore": {"property_name": "color"},
             "luogo": {"property_name": "Interpretation", "compose": {
                 "parts": [{"param": "site_code"}, {"column": "area", "replace": {"A": "Area A"}}],
                 "separator": " · "}}}}
    assert validate_mapping(m)["ok"]
    assert C.is_derived(m["column_mappings"]["luogo"]) and not C.is_derived(m["column_mappings"]["colore"])
    out = apply_mapping(m, str(csv), mode="bake", options={"site_code": "T1"})
    assert out["ok"], out
    values = sorted(str(n.value) for n in out["graph"].nodes
                    if type(n).__name__ == "PropertyNode" and n.name == "luogo")
    assert values == ["T1", "T1 · Area A"]
    from s3dgraphy.hdto import study_code
    assert study_code(out["graph"]) == "T1"
    # a composed arrival may not be the identity
    bad = copy.deepcopy(m)
    bad["column_mappings"]["luogo"]["is_key"] = True
    assert not validate_mapping(bad)["ok"]


# ── the mapping 1.7.0 ────────────────────────────────────────────────────────

def test_the_mapping_keeps_the_grammar_and_the_contract():
    m = _mapping()
    assert m["version"] == "1.6.16"  # MICRO-PYA1: 1.7.0 was the 1.6.11
    assert m["version_equivalences"] == {"1.7.0": "1.6.11"}
    assert SCHEMA_VERSION == "1.13"
    assert m["_validated_against"]["schema_version"] == "1.11"  # PYA10: the copy keeps the number of its package
    report = validate_mapping(m)
    assert (report["ok"], report["errors"]) == (True, [])
    # MICRO-ENZ1 (qualia 1.6.44): the copy names the seven deprecated elevation
    # qualia until the package takes the new form (the piece is in the ENZ1
    # report); each is said, nothing else
    said = sorted(w.split("'")[1] for w in report["warnings"])
    assert said == sorted(("quota_relativa", "quota_min_abs", "quota_max_abs", "quota_min_rel",
                           "quota_max_rel", "quota_min_usm", "quota_max_usm")), report["warnings"]
    assert all("is deprecated — write property_name 'elevation'" in w for w in report["warnings"])
    assert contract.validate_file(str(MAPPING))["ok"]
    assert A.check_notes(m) == []
    # the template stays for the readers of 1.8 and older (pyArchInit's copy)
    ts = m["table_settings"]
    assert ts["node_name_template"] == "{area}.{settore}.{unita_tipo}{us}"
    assert C.params_of(ts["name_compose"]) == ["site_code"]
    # every value of column_mappings is an object: the pg importer reads spec.get
    assert all(isinstance(v, dict) for v in m["column_mappings"].values())


def test_every_column_carries_enzo_s_description_with_its_source(demo):
    m = _mapping()
    con = sqlite3.connect(demo)
    cols = [r[1] for r in con.execute("PRAGMA table_info(us_table)")]
    con.close()
    assert len(cols) == 131
    known = set(A.mapped_columns(m)) | set(A.excluded_columns(m))
    assert [c for c in cols if c not in known] == []
    texts = json.dumps(m, ensure_ascii=False)
    for c in cols:
        entry = (m["column_mappings"].get(c) or m["excluded_columns"].get(c))
        if entry is None:          # read beside an entry (epochs, the acts' dates)
            assert f'"{c}: «' in texts, c
            continue
        enzo = [n for n in entry["notes"] if n["text"].startswith("«")
                and n["text"].endswith("(dizionario dei campi pyArchInit, E. Cocca, 2026)")]
        assert len(enzo) == 1 and enzo[0]["status"] == "certain", c


def test_the_thesaurus_lists_are_said_not_imported():
    m = _mapping()
    with_list = {c: e["source_list"] for block in ("column_mappings", "excluded_columns")
                 for c, e in m[block].items() if "source_list" in e}
    side = [c for c in ("periodo_iniziale", "fase_iniziale", "periodo_finale", "fase_finale",
                        "anno_scavo", "data_rilevazione", "data_rielaborazione")]
    assert side  # none of them is linked to a thesaurus in Enzo's sheet
    assert len(with_list) == 49
    assert with_list["d_stratigrafica"] == {"code": "2.3", "name": "Definizione stratigrafica",
                                            "open": True,  # PYA5: the scheme it is published as
                                            "scheme": "https://w3id.org/extendedmatrix/vocab/"
                                                      "pyarchinit/us/2.3/"}
    assert with_list["colore"]["code"] == "201.201"
    # a wrong shape is refused
    bad = _mapping()
    bad["column_mappings"]["colore"]["source_list"] = {"code": 2.3}
    assert not validate_mapping(bad)["ok"]


def test_system_columns_and_the_reviewed_ones():
    m = _mapping()
    ex = m["excluded_columns"]
    for c in ("id_us", "version_number", "editing_by", "editing_since", "last_modified_by",
              "last_modified_timestamp", "audit_trail", "entity_uuid"):
        assert any(n["text"].startswith("Campo di sistema") and n["status"] == "certain"
                   for n in ex[c]["notes"]), c
    cols = m["column_mappings"]
    assert cols["funz_statica"]["property_name"] == "structural_role"
    assert cols["rifinitura_usm"]["property_name"] == "finish"
    for c in ("funz_statica", "rifinitura_usm"):
        assert A.status_of(cols[c]) in ("to_validate", "uncertain"), c
        assert any(n["status"] == "to_validate" and "MICRO-PT94" in n["text"]
                   for n in cols[c]["notes"])
    # the voices of rapporti as they were (is_after has its own MICRO)
    rap = cols["rapporti"]
    assert rap["handled_by"] == "s3dgraphy.rapporti" and list(rap["voices"]) == ["Uguale a"]
    assert [n["author"] for n in rap["voices"]["Uguale a"]["notes"]] == ["MICRO-PT83 (Claude Code, for E.D.)"]
    # E.D.'s note of 21 Dec (the Desktop copy) is carried
    assert any(n.get("orcid") == "0000-0002-5065-7970" and "concatenazione" in n["text"]
               for n in cols["unita_tipo"]["notes"])


# ── read by the code of today (pyArchInit's copy) ────────────────────────────

_PROBE = r"""
import json, sys
import s3dgraphy
assert "pyarchinit_stratigraph" in s3dgraphy.__file__, s3dgraphy.__file__
from s3dgraphy.importer.pyarchinit_importer import PyArchInitImporter
from s3dgraphy.sync import pyarchinit_pg_importer as pg
from s3dgraphy.sync._db_handle import DbHandle
from pathlib import Path
m = json.load(open(sys.argv[1], encoding="utf-8"))
imp = PyArchInitImporter(sys.argv[2], "pyarchinit_us_mapping")
imp.mapping = m
g = imp.parse()
pg._load_mapping = lambda name: m
g2 = pg.import_from_pg(DbHandle.from_path(Path(sys.argv[2])), sys.argv[3])
print(json.dumps({"version": s3dgraphy.__version__, "nodes": len(g.nodes),
                  "names": sorted(n.name for n in g2.nodes if type(n).__name__ != "PropertyNode"),
                  "props": len([n for n in g2.nodes if type(n).__name__ == "PropertyNode"])}))
"""


def test_pyarchinit_s_own_copy_reads_the_new_mapping(demo, tmp_path):
    vendored = PYA / "ext_libs"
    if not (vendored / "s3dgraphy" / "sync" / "pyarchinit_pg_importer.py").is_file():
        pytest.skip("pyarchinit_stratigraph's vendored s3dgraphy is not here")
    probe = tmp_path / "probe.py"
    probe.write_text(_PROBE, encoding="utf-8")
    env = {**os.environ, "PYTHONPATH": str(vendored)}
    run = subprocess.run([sys.executable, str(probe), str(MAPPING), str(demo), SITE],
                         capture_output=True, text=True, env=env, cwd=str(tmp_path), timeout=300)
    assert run.returncode == 0, run.stderr[-2000:]
    out = json.loads(run.stdout.strip().splitlines()[-1])
    assert out["version"] != api.__name__ and out["nodes"] > 3000
    # its pg importer names a unit by its number (the code of today): the 51 rows
    assert len(out["names"]) >= 51 and "102" in out["names"] and "1" in out["names"]


# ── the demo database: units, labels, the site's code, duplicates ────────────

def test_the_demo_database_with_the_site_s_code(demo):
    out = apply_mapping(_mapping(), str(demo), mode="bake",
                        options={"site_codes": {SITE: "SA"}})
    assert out["ok"], out["errors"]
    assert len(out["sites"]) == 10 and out["label_duplicates"] == []
    graphs = {g.name: g for g in out["container"].graphs.values()}
    g = graphs[SITE]
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicNode
    from s3dgraphy.hdto import study_code, is_code_proposed
    labels = sorted(n.name for n in g.nodes if isinstance(n, StratigraphicNode))
    assert len(labels) == 45
    assert "SA.1.1.US1" in labels and "SA.1.USM6" in labels and "SA.1.USVs102" in labels
    assert all(label.startswith("SA.") for label in labels)
    # the code is written where the graph keeps it: the study's, confirmed
    assert study_code(g) == "SA" and not is_code_proposed(g)
    assert site_code_proposal(g) == "SA"
    # a site with no code given: the labels as before, no study made for it
    other = graphs["Archaeological Excavation"]
    assert study_code(other) is None
    assert any(n.name == "1.1.SU1" for n in other.nodes)
    assert next(p for p in out["sites"] if p["site"] == SITE)["site_code"] == "SA"


def test_two_rows_with_one_label_are_said_and_kept_apart(demo):
    con = sqlite3.connect(demo)
    con.execute("UPDATE us_table SET area='2' WHERE sito=? AND us='2'", (SITE,))
    con.execute("UPDATE us_table SET us='1' WHERE sito=? AND us='2'", (SITE,))
    con.commit()
    con.close()
    m = _mapping()
    # a label without the area: area 1 / US1 and area 2 / US1 make one label
    m["table_settings"]["name_compose"] = {
        "parts": [{"param": "site_code"},
                  {"parts": [{"column": "unita_tipo"}, {"column": "us"}], "separator": ""}],
        "separator": "."}
    out = apply_mapping(m, str(demo), mode="bake", options={"site_codes": {SITE: "SA"}})
    assert out["ok"], out["errors"]
    dups = [d for d in out["label_duplicates"] if d["site"] == SITE]
    assert [d["label"] for d in dups] == ["SA.US1"]
    assert sorted(r["area"] for r in dups[0]["rows"]) == ["1", "2"]
    assert any("not renumbered" in w and "SA.US1" in w for w in out["warnings"])
    g = next(g for g in out["container"].graphs.values() if g.name == SITE)
    # two units, never one: nothing renumbered, nothing merged
    assert len([n for n in g.nodes if n.name == "SA.US1"]) == 2


def test_the_way_back_is_unchanged_on_the_columns_that_did_not_change(demo, tmp_path):
    """Import a site with 1.7.0, write it back into an emptied table: every
    column that travelled before comes back as it was."""
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    from s3dgraphy.sync.graph_ingestor import GraphIngestor
    from s3dgraphy.sync.graph_projector import GraphProjector
    graph = GraphProjector().populate_graph(demo, SITE)
    g2, _w = parse_emjson(json.loads(json.dumps(build_emjson(graph))))
    ins = tmp_path / "ins.sqlite"
    shutil.copy2(demo, ins)
    con = sqlite3.connect(ins)
    con.execute("DELETE FROM us_table WHERE sito=?", (SITE,))
    con.commit()
    con.close()
    GraphIngestor().populate_list(g2, ins, sito=SITE, dry_run=False)

    def rows(db):
        c = sqlite3.connect(db)
        c.row_factory = sqlite3.Row
        out = {(r["area"], r["us"], r["unita_tipo"]): dict(r) for r in
               c.execute("SELECT * FROM us_table WHERE sito=?", (SITE,))}
        c.close()
        return out
    before, after = rows(demo), rows(ins)
    assert set(after) == set(before)
    same = ("colore", "consistenza", "lunghezza_max", "larghezza_media", "altezza_max",
            "quota_abs", "quota_relativa", "affidabilita", "formazione",
            "tecnica_muraria_usm", "stato_di_conservazione", "orientamento",
            "d_stratigrafica", "d_interpretativa", "schedatore", "direttore_us",
            "funz_statica", "rifinitura_usm")
    norm = lambda v: "" if v is None else str(v).strip()  # noqa: E731
    for key, row in before.items():
        if row["unita_tipo"] not in ("US", "USM"):
            continue
        for col in same:
            b, a = norm(row[col]), norm(after[key][col])
            try:
                b, a = float(b), float(a)
            except ValueError:
                pass
            assert a == b, (key, col, row[col], after[key][col])


# ── what the editor of the mapping file reads ────────────────────────────────

def test_the_desk_says_the_label_and_previews_three_true_rows(demo):
    desk = api.mapping_desk(_mapping())
    label = desk["label"]
    assert label["from_template"] is False and label["params"] == ["site_code"]
    assert label["columns"] == ["area", "settore", "unita_tipo", "us"] and label["errors"] == []
    # an older mapping: its template read as a composition
    old = _mapping()
    old["table_settings"].pop("name_compose")
    assert api.mapping_desk(old)["label"]["from_template"] is True
    fields = api.mapping_source_fields(str(demo), table="us_table")["fields"]
    got = api.mapping_compose_preview(label["compose"], fields, {"site_code": "GT16"})
    assert got == ["GT16.1.1.US1", "GT16.1.US2", "GT16.1.US3"]
    assert api.mapping_compose_check({"parts": [{"column": "us", "zfill": 3}]})


def test_the_import_plan_asks_the_site_s_code(demo):
    plan = api.mapping_import_plan(_mapping(), str(demo))
    assert plan["asks"] == ["site_code"] and plan["per_site"] and len(plan["graphs"]) == 10
    assert plan["label_sample"] == ["1.1.US1", "1.US2", "1.US3"]
