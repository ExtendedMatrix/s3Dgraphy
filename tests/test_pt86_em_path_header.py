"""MICRO-PT86 (E.D., 20 Dec 2026) · the path of the study in the header.

`header.em_path` keeps how a study began in EMStudio — the door chosen at the
start, the materials the author said they had (each `in` or `pending`), the
facets, where the path came from. It is metadata of the CONTAINER, not a field
of a node's data (guardrail of CLAUDE.local.md): the schema declares it, the
reader ignores it, and every writer keeps it (SPEC §4, rule 5).
"""
import json
from pathlib import Path

import pytest

from s3dgraphy.container import build_container, load_container_file, parse_container, save_container_file

jsonschema = pytest.importorskip("jsonschema")

SPEC = Path(__file__).resolve().parents[1] / "spec" / "em-json"
SCHEMA = json.loads((SPEC / "em.v1.1.schema.json").read_text(encoding="utf-8"))
V11 = jsonschema.Draft202012Validator(SCHEMA)
SAMPLE = SPEC / "conformance" / "01-minimal.em.json"

PATH = {
    "door": "reconstruct",
    "have": [{"id": "drawings", "state": "pending"}, {"id": "3d-survey", "state": "in"}],
    "facets": ["matrix", "graph", "landscape"],
    "from": "extendedmatrix.org/find-your-path",
    "at": "2026-12-20",
}


def _doc():
    doc = json.loads(SAMPLE.read_text(encoding="utf-8"))
    doc["header"]["em_path"] = json.loads(json.dumps(PATH))
    return doc


def test_the_schema_declares_the_path():
    prop = SCHEMA["$defs"]["header"]["properties"]["em_path"]
    assert prop["required"] == ["door"]
    assert set(prop["properties"]) == {"door", "have", "facets", "from", "at"}
    assert prop["properties"]["have"]["items"]["properties"]["state"]["enum"] == ["in", "pending"]
    V11.validate(_doc())


def test_a_wrong_state_is_refused_by_the_schema():
    doc = _doc()
    doc["header"]["em_path"]["have"][0]["state"] = "maybe"
    assert list(V11.iter_errors(doc))


def test_the_path_survives_a_round_trip(tmp_path):
    container, _ = parse_container(_doc())
    out = build_container(container)
    assert out["header"]["em_path"] == PATH
    V11.validate(out)
    f = tmp_path / "study.em.json"
    f.write_text(json.dumps(_doc()), encoding="utf-8")
    loaded, _ = load_container_file(str(f))
    save_container_file(loaded, str(f))
    again = json.loads(f.read_text(encoding="utf-8"))
    assert again["header"]["em_path"] == PATH


def test_no_path_no_key():
    container, _ = parse_container(json.loads(SAMPLE.read_text(encoding="utf-8")))
    assert "em_path" not in build_container(container)["header"]
