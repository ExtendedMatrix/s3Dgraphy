"""MICRO-PT83 (E.D., 19 Dec 2026) · the mapper in two windows: what the editor
of a mapping file and the import window ask the library (mappings.desk), and
the grammar 1.7 (`voices` of a relation handled by a subsystem)."""

import copy
import json
import shutil
from pathlib import Path

import pytest

from s3dgraphy import api
from s3dgraphy.mappings import annotations as A
from s3dgraphy.mappings import desk as D
from s3dgraphy.mappings.authoring import SCHEMA_VERSION, check_stamp
from s3dgraphy.mappings.contract import check_targets

ROOT = Path(__file__).resolve().parents[1]
PYA = ROOT / "src" / "s3dgraphy" / "mappings" / "pyarchinit" / "pyarchinit_us_mapping.json"
MINI = ROOT / "tests" / "sync" / "fixtures" / "mini_volterra.sqlite"


@pytest.fixture(scope="module")
def pya():
    return json.loads(PYA.read_text(encoding="utf-8"))


def test_grammar_is_1_7_and_the_shipped_mappings_carry_it(pya):
    assert SCHEMA_VERSION == "1.13"  # PYA10; PYA5; PT94: compose; PT85: also
    assert pya["_validated_against"]["schema_version"] == "1.11"  # PYA5; PT94
    # the copy keeps the grammar of its package: additions only (PYA10)
    assert all("additions only" in w for w in check_stamp(pya) if "grammar" in w)


def test_the_counters_are_the_notes_not_closed_by_status(pya):
    # 1.6.9 was 9 · 44 · 15 · 31; 1.6.10 adds the voice «Uguale a», to validate;
    # 1.7.0 (MICRO-PT94): Enzo's description on the 131 columns (certain) and
    # the columns reviewed in his words — 141 · 57 · 33 · 32;
    # 1.6.12 (MICRO-PYA1): E.D.'s decisions of 29 Dec close what they answer;
    # 1.6.14 (MICRO-PYA5): organici and inorganici decided, read when the new ones are empty;
    # 1.6.15 (MICRO-PYA6): the code of a sample, a question and a proposed rule
    # 1.6.16 (package 0.6.0): Enzo's answer on the code of a sample, one note more
    assert D.note_counts(pya) == {"certain": 190, "uncertain": 47, "to_validate": 26, "missing": 21}
    old = copy.deepcopy(pya)
    del old["column_mappings"]["rapporti"]["voices"]
    assert D.note_counts(old) == {"certain": 190, "uncertain": 47, "to_validate": 25, "missing": 21}
    closed = copy.deepcopy(pya)
    closed["column_mappings"]["rapporti"]["voices"]["Uguale a"]["notes"][0]["closed"] = "2026-12-20"
    assert D.note_counts(closed)["to_validate"] == 25


def test_the_band_lists_the_voices_of_rapporti_once_with_their_edge(pya):
    band = [r for r in D.relation_band(pya) if r["kind"] == "voice"]
    voices = [r["source"] for r in band]
    assert len(voices) == len(set(voices)) == 10
    by = {r["source"]: r for r in band}
    assert by["Copre"]["target"] == "overlies" and by["Copre"]["status"] == "certain"
    assert by["Uguale a"]["target"] == "equals" and by["Uguale a"]["status"] == "to_validate"
    assert by["Uguale a"]["path"] == ["column_mappings", "rapporti", "voices", "Uguale a"]


def test_a_voice_note_is_an_entry_of_the_mapping(pya):
    wheres = [w for w, _c, _e in A.entries(pya)]
    assert "column_mappings.rapporti.voices['Uguale a']" in wheres
    assert any(i.get("where", "").endswith("voices['Uguale a']") for i in A.open_items(pya))


def test_the_contract_refuses_a_voice_given_another_edge(pya):
    assert check_targets(pya) == []
    bad = copy.deepcopy(pya)
    bad["column_mappings"]["rapporti"]["voices"]["Copre"] = {"edge_type": "cuts"}
    errs = check_targets(bad)
    assert any("reads it as 'overlies'" in e for e in errs)
    bad2 = copy.deepcopy(pya)
    bad2["column_mappings"]["colore"]["voices"] = {"x": {}}
    assert any("is_relation column handled_by" in e for e in check_targets(bad2))


def test_arrivals_are_grouped_by_family_and_every_line_has_a_status(pya):
    desk = api.mapping_desk(pya)
    fams = {a["key"]: a["family"] for a in desk["arrivals"]}
    assert fams["node:US"] == "em_units"
    assert fams["node:EpochNode"] == "em_time"
    assert fams["quale:color"] == "qualia"
    assert fams["edges:s3dgraphy.rapporti"] == "graph"
    order = [a["family"] for a in desk["arrivals"]]
    assert order == sorted(order, key=D.FAMILIES.index)
    assert {c["status"] for c in desk["connectors"]} <= set(A.NOTE_STATUSES)
    sched = [c for c in desk["connectors"] if c["column"] == "data_rilevazione"]
    assert sched and sched[0]["transforms"][0]["kind"] == "date"
    camp = [c for c in desk["connectors"] if c["column"] == "campioni"][0]
    assert any(t["kind"] == "division" for t in camp["transforms"])
    assert len(desk["excluded"]) == len(pya["excluded_columns"])


def test_propose_by_equal_name_marks_every_connector_to_validate():
    fields = [{"name": n, "samples": []} for n in ("us", "descrizione", "colore", "boh")]
    m = api.mapping_propose(fields, fmt="sqlite", source="/x/demo.sqlite", table="us_table")
    cols = m["column_mappings"]
    assert cols["us"]["node_type"] == "US" and cols["us"]["is_id"]
    assert cols["descrizione"]["is_description"] and cols["descrizione"]["target_id_column"] == "us"
    assert cols["colore"]["property_name"] == "color"
    assert "boh" not in cols
    assert all(c["notes"][0]["status"] == "to_validate" for c in cols.values())
    assert api.mapping_validate(m)["ok"]
    assert check_targets(m) == []


def test_coverage_rank_and_plan_on_a_pyarchinit_database(pya, tmp_path):
    db = tmp_path / "mini.sqlite"
    shutil.copy(MINI, db)
    ranked = api.mapping_rank(str(db), [("pyarchinit", pya), ("xlsx", {"source_settings": {"format_type": "xlsx"},
                                                                       "column_mappings": {}})])
    assert [r["label"] for r in ranked] == ["pyarchinit"]
    assert 0 < ranked[0]["ratio"] <= 1
    plan = api.mapping_import_plan(pya, str(db))
    assert plan["format"] == "sqlite" and plan["table"] == "us_table"
    assert plan["rows"] and plan["rows"] >= sum(g["rows"] or 0 for g in plan["graphs"])
    cov = plan["coverage"]
    assert len(cov["covered"]) + len(cov["excluded"]) + len(cov["out"]) == cov["total"]


def test_a_mapping_file_applies_to_a_table_without_a_registered_name(pya, tmp_path):
    db = tmp_path / "mini.sqlite"
    shutil.copy(MINI, db)
    pv = api.mapping_preview(pya, str(db), rows=2, triples=True)
    assert pv["ok"], pv.get("errors")
    assert 1 <= len(pv["records"]) <= 2
    assert pv["nodes"] and "@prefix" in pv["ttl"]
