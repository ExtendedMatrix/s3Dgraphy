"""MICRO-ENZ1, point 3 (E.D., 2 Jan 2027) · the elevations are ABSOLUTE, one quale
with its limits.

«Si lavora in quote assolute; minimo e massimo sono i due limiti di una stessa
misura, e si chiamano quota, non altezza.» One quale ``elevation`` (absolute,
metres); a lowest and a highest elevation are its limits (``data.range``, a
column's ``range_limit``); the column of a wall is told by ``when_unit_type``
(one measure, PYA12). The seven ``elevation_*`` qualia are deprecated, not
removed, each with what replaces it (qualia 1.6.44). The mapping below is a
small one of invented columns shaped as pyArchInit's ``quota_*``, never the
package of the partner (its piece is in the ENZ1 report).
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from s3dgraphy.mappings.authoring import validate_mapping
from s3dgraphy.terms import deprecated_quale, quale_of
from s3dgraphy.unit_row import RowReader

import tests.sync.test_pya10_sottounita as P

QUALIA = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config" / "em_qualia_types.json"
SEVEN = ("elevation_relative", "elevation_min_absolute", "elevation_max_absolute",
         "elevation_min_relative", "elevation_max_relative", "elevation_min_usm",
         "elevation_max_usm")
QUOTA = ("quota_abs", "quota_min_abs", "quota_max_abs", "quota_min_usm", "quota_max_usm")

MAPPING = copy.deepcopy(P.MAPPING)
MAPPING["sub_units"] = []
MAPPING["column_mappings"].update({
    "quota_abs": {"property_name": "elevation"},
    "quota_min_abs": {"property_name": "elevation", "range_limit": "min"},
    "quota_max_abs": {"property_name": "elevation", "range_limit": "max"},
    "quota_min_usm": {"property_name": "elevation", "range_limit": "min",
                      "when_unit_type": ["USM"]},
    "quota_max_usm": {"property_name": "elevation", "range_limit": "max",
                      "when_unit_type": ["USM"]},
})


def _entries():
    out = {}

    def walk(o):
        if isinstance(o, dict):
            if "id" in o and "data_type" in o:
                out[o["id"]] = o
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(json.loads(QUALIA.read_text(encoding="utf-8")))
    return out


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "NEW", P.NEW + QUOTA)

    def make(wall, layer):
        return P._db(tmp_path, {**P.WALL, **wall}, {**P.LAYER, **layer})
    return make


def _elevation(graph, us):
    unit = P._unit(graph, us)
    props = [p for p in RowReader(graph, MAPPING)._targets(unit, "has_property")
             if p.property_type == "elevation"]
    assert len(props) == 1, props
    return props[0]


# ── the declaration ─────────────────────────────────────────────────────────

def test_one_absolute_elevation_and_seven_deprecated():
    q = _entries()
    e = q["elevation"]
    assert "deprecated" not in e
    assert e["default_unit"] == "m"
    assert "absolute" in e["description"].lower() and "limits" in e["description"]
    for name in SEVEN:
        assert name in q, name                          # not removed
        assert q[name]["deprecated"].startswith("1.6.44 (MICRO-ENZ1")
        assert q[name]["replaced_by"]["quale"] == "elevation"
        assert quale_of(name) == name                   # still read
    assert q["elevation_min_absolute"]["replaced_by"] == {"quale": "elevation", "range_limit": "min"}
    assert q["elevation_max_usm"]["replaced_by"] == {
        "quale": "elevation", "range_limit": "max", "when_unit_type": ["USM"]}
    assert q["elevation_relative"]["replaced_by"] == {"quale": "elevation"}


def test_no_quale_of_elevation_was_added():
    assert sorted(k for k in _entries() if k.startswith("elevation")) == sorted(
        ("elevation",) + SEVEN)


def test_deprecated_quale_says_what_replaces_it():
    assert deprecated_quale("elevation") is None
    assert deprecated_quale("Length") is None
    d = deprecated_quale("elevation_min_usm")
    assert (d["quale"], d["range_limit"], d["when_unit_type"]) == ("elevation", "min", ["USM"])


def test_a_mapping_that_names_a_deprecated_quale_is_told():
    m = copy.deepcopy(MAPPING)
    m["column_mappings"]["quota_min_usm"] = {"property_name": "elevation_min_usm"}
    report = validate_mapping(m)
    assert report["ok"], report["errors"]
    said = [w for w in report["warnings"] if "deprecated" in w]
    assert len(said) == 1
    assert "'quota_min_usm'" in said[0] and "'elevation'" in said[0] \
        and "range_limit 'min'" in said[0] and "when_unit_type ['USM']" in said[0]


def test_the_new_form_validates_without_a_word_on_elevation():
    report = validate_mapping(MAPPING)
    assert report["ok"], report["errors"]
    assert not [w for w in report["warnings"] if "quota" in w or "elevation" in w]


# ── reading and going back ──────────────────────────────────────────────────

def test_min_and_max_are_the_limits_of_one_elevation(db):
    g, _ = P._import(db({}, {"quota_min_abs": "8.5", "quota_max_abs": "9.4"}), MAPPING)
    p = _elevation(g, "2")
    assert p.data["range"] == {"min": 8.5, "max": 9.4}
    assert p.value in (None, "")
    assert "unit" not in p.data                      # metres, the unit of the graph
    back = RowReader(g, MAPPING).columns(P._unit(g, "2"))
    assert {k: v for k, v in back.items() if k.startswith("quota")} == {
        "quota_min_abs": "8.5", "quota_max_abs": "9.4"}


def test_a_wall_reads_its_own_columns_one_measure(db):
    g, warnings = P._import(db({"quota_min_abs": "10.1", "quota_max_abs": "11.0",
                                "quota_min_usm": "10.2", "quota_max_usm": "12.5"}, {}), MAPPING)
    assert _elevation(g, "1").data["range"] == {"min": 10.2, "max": 12.5}
    assert any("quota_min_usm over quota_min_abs on USM (1 rows)" in w
               and "quota_max_usm over quota_max_abs on USM (1 rows)" in w for w in warnings)
    back = RowReader(g, MAPPING).columns(P._unit(g, "1"))
    assert {k: v for k, v in back.items() if k.startswith("quota")} == {
        "quota_min_usm": "10.2", "quota_max_usm": "12.5"}


def test_a_wall_with_the_columns_of_every_unit_only(db):
    g, _ = P._import(db({"quota_min_abs": "10.1", "quota_max_abs": "11.0"}, {}), MAPPING)
    assert _elevation(g, "1").data["range"] == {"min": 10.1, "max": 11.0}


def test_a_single_elevation_goes_back_to_its_own_column_only(db):
    g, _ = P._import(db({}, {"quota_abs": "9.0"}), MAPPING)
    p = _elevation(g, "2")
    assert float(p.value) == 9.0 and "range" not in (p.data or {})
    back = RowReader(g, MAPPING).columns(P._unit(g, "2"))
    # never also as the maximum: quota_max_abs is a limit nobody said
    quote = {k: v for k, v in back.items() if k.startswith("quota")}
    assert list(quote) == ["quota_abs"] and float(quote["quota_abs"]) == 9.0


def test_a_single_value_and_its_limits_in_one_row_the_limits_are_read_and_it_is_said(db):
    g, warnings = P._import(db({}, {"quota_abs": "9.0", "quota_min_abs": "8.5",
                                    "quota_max_abs": "9.4"}), MAPPING)
    assert _elevation(g, "2").data["range"] == {"min": 8.5, "max": 9.4}
    assert any(w.startswith("A single value and the limits of the same measure")
               and "quota_abs (1 rows)" in w for w in warnings)
    back = RowReader(g, MAPPING).columns(P._unit(g, "2"))
    # the two limits never go into the column of the single value as text
    assert "quota_abs" not in back
