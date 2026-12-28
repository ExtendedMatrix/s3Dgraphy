"""MICRO-RIP1 · the repairer of em.json files (s3dgraphy.repair).

Every fault of the MICRO has its fixture in tests/fixtures/repair (written by
make_fixtures.py). Repairing is not inventing: nothing in a result that was not
in the original, a sound file comes out byte for byte, repairing twice is
repairing once, and cycles and id conflicts are never cured by themselves.
"""

from __future__ import annotations

import contextlib
import io
import copy
import json
import os
import subprocess
import sys

import pytest

from s3dgraphy.container import parse_container
from s3dgraphy.repair import (CODES, DOES_NOT_OPEN, diagnose, repair)

sys.path.insert(0, os.path.dirname(__file__))
from repair_subset import is_part_of  # noqa: E402

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "repair")
AT = "2026-12-25T21:00:00Z"


def raw(name):
    with open(os.path.join(FIX, name), "rb") as fh:
        return fh.read()


def opens(data):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        c, w = parse_container(json.loads(data.decode("utf-8")))
    return c, w


def codes(findings):
    return {f.code for f in findings}


# ── every fault has its fixture, and is found ────────────────────────────────

def _fixture_of(code):
    stem = code.replace(".", "-")
    return sorted(n for n in os.listdir(FIX)
                  if n == f"{stem}.em.json" or n.startswith(f"{stem}__"))


FAULTS = [c for c in CODES if not c.startswith("repair.")]


@pytest.mark.parametrize("code", FAULTS)
def test_every_fault_has_a_fixture_and_is_found(code):
    names = _fixture_of(code)
    assert names, f"no fixture for {code}"
    for name in names:
        found = diagnose(raw(name), name=name)
        assert code in codes(found), (name, [f.code for f in found])
        for f in found:
            assert f.severity in (DOES_NOT_OPEN, "opens_with_losses", "to_review")
            assert f.message and f.key and f.code in CODES
            d = f.as_dict()
            json.dumps(d)


def test_the_fixtures_are_what_the_generator_writes():
    sys.path.insert(0, FIX)
    try:
        import make_fixtures
    finally:
        sys.path.remove(FIX)
    for name, data in make_fixtures.fixtures().items():
        assert raw(name) == data, name


@pytest.mark.parametrize("name", ["sound.em.json", "sound-container.em.json"])
def test_a_sound_file_comes_out_identical(name):
    data = raw(name)
    assert diagnose(data) == []
    r = repair(data, at=AT)
    assert r.changed is False and r.data == data and r.actions == []
    opens(data)


def test_diagnose_never_raises():
    for junk in (b"\xff\xfe\x00", b"{", b"[", b"null", b"{\"graphs\": 3}", "}{", 42, None,
                 {"graph": []}, {"graphs": {"a": {"nodes": {"x": 1}}}}, b"PK\x03\x04junk",
                 b"<<<<<<< a\n=======\n>>>>>>> b\n", {"header": "x", "graph": {"nodes": [1]}}):
        out = diagnose(junk)
        assert isinstance(out, list)
        r = repair(junk)
        assert r is not None


# ── the safe cure ────────────────────────────────────────────────────────────

SAFE_OPENS = [
    "file-zero_tail.em.json", "file-zip.em.json", "file-bom__utf8.em.json",
    "file-bom__utf16.em.json", "file-encoding.em.json", "file-control_characters.em.json",
    "file-truncated.em.json", "file-syntax_error.em.json", "file-trailing_data.em.json",
    "container-wrong_block__graphs_list.em.json", "container-wrong_block__member.em.json",
    "container-wrong_block__edges_null.em.json", "container-wrong_block__node.em.json",
    "graph-node_without_id.em.json", "graph-node_without_type.em.json",
    "graph-duplicate_node.em.json", "graph-dangling_edge.em.json",
    "graph-edge_without_type.em.json", "graph-duplicate_edge.em.json",
    "graph-dangling_link.em.json",
]


@pytest.mark.parametrize("name", SAFE_OPENS)
def test_the_safe_cure_makes_it_open_and_is_idempotent(name):
    data = raw(name)
    r = repair(data, name=name, at=AT)
    assert r.changed and r.data != data
    _, warnings = opens(r.data)
    assert not [w for w in warnings if "skipped" in w], warnings
    again = repair(r.data, name=name, at="2026-12-26T00:00:00Z")
    assert again.changed is False and again.data == r.data
    for a in r.actions:
        assert a.message


def test_the_original_is_never_touched():
    data = raw("file-truncated.em.json")
    copy = bytes(data)
    repair(data, at=AT)
    assert data == copy
    doc = json.loads(raw("graph-dangling_edge.em.json"))
    before = json.dumps(doc, sort_keys=True)
    r = repair(doc, at=AT)
    assert json.dumps(doc, sort_keys=True) == before and r.changed


def test_a_cut_file_keeps_what_it_holds_and_names_what_it_lost():
    data = raw("file-truncated.em.json")
    r = repair(data, at=AT)
    sound = json.loads(raw("sound.em.json"))
    assert is_part_of(r.document, sound)
    ids = [n["id"] for n in r.document["graph"]["nodes"]]
    assert ids == ["geo_rip1", "us1", "us2"]
    lost = " ".join(x.what for x in r.lost)
    assert "us3" in lost
    assert any(x.text and x.text.lstrip(",\n ").startswith("{") for x in r.remnants)
    assert r.remnants[0].text and data.decode().endswith(r.remnants[0].text)


def test_unreadable_bytes_are_lost_by_name_or_read_by_choice():
    data = raw("file-encoding.em.json")
    r = repair(data, at=AT)
    assert "�" in r.document["graph"]["nodes"][1]["description"]
    assert any("e0" in x.what for x in r.lost)
    r = repair(data, choices={"file.encoding": "cp1252"}, at=AT)
    assert r.document["graph"]["nodes"][1]["description"].endswith("(à spina)")


def test_what_follows_the_document_goes_to_the_remnants():
    r = repair(raw("file-trailing_data.em.json"), at=AT)
    assert r.remnants[0].text.strip() == '{"header": {"format": "em.json"}}'
    assert is_part_of(r.document, json.loads(raw("sound.em.json")))


# ── the choices ──────────────────────────────────────────────────────────────

def test_conflict_markers_need_a_choice():
    data = raw("file-conflict_markers.em.json")
    r = repair(data, at=AT)
    assert r.document is None and r.data is None
    assert r.pending and r.pending[0].choices == ("ours", "theirs")
    for side, word in (("ours", "burnt"), ("theirs", "repaired")):
        r = repair(data, choices={"file.conflict_markers": side}, at=AT)
        assert r.document["graph"]["nodes"][1]["description"].endswith(word)
        opens(r.data)
        assert any(x.text for x in r.remnants)


def test_a_node_id_conflict_is_never_cured_by_itself():
    data = raw("graph-node_id_conflict.em.json")
    r = repair(data, at=AT)
    assert r.changed is False and r.data == data
    assert "graph.node_id_conflict" in codes(r.pending)
    key = next(f.key for f in r.findings if f.code == "graph.node_id_conflict")
    r = repair(data, choices={key: "keep_last"}, at=AT)
    names = [n["name"] for n in r.document["graph"]["nodes"] if n["id"] == "us2"]
    assert names == ["US2 (another)"]
    assert [x.value["name"] for x in r.remnants] == ["US2"]
    assert "graph.node_id_conflict" not in codes(r.pending)


def test_a_cycle_is_never_cured_by_itself():
    data = raw("graph-order_cycle.em.json")
    r = repair(data, at=AT)
    assert r.changed is False
    f = next(f for f in r.findings if f.code == "graph.order_cycle")
    assert set(f.choices) == {"drop:e1", "drop:e2", "drop:e4"}
    assert "US1" in f.message and "US3" in f.message
    r = repair(data, choices={f.key: "drop:e4"}, at=AT)
    assert [e["id"] for e in r.document["graph"]["edges"]] == ["e1", "e2", "e3"]
    assert r.remnants[0].value["id"] == "e4"
    assert "graph.order_cycle" not in codes(r.pending)


@pytest.mark.parametrize("name, choice, check", [
    ("graph-epoch_reversed.em.json", {"graph.epoch_reversed": "swap"},
     lambda d: d["graph"]["nodes"][4]["data"] == {"start_time": -100, "end_time": 400}),
    ("file-nan.em.json", {"file.nan": "null"},
     lambda d: d["graph"]["nodes"][4]["data"]["end_time"] is None),
    ("file-duplicate_keys.em.json", {"file.duplicate_keys": "first"},
     lambda d: d["graph"]["nodes"][2]["name"] == "US2"),
    ("container-header_format.em.json", {"container.header_format": "declare"},
     lambda d: d["header"]["format"] == "em.json"),
    ("container-missing_graph_id.em.json", {"container.missing_graph_id": "use:rip1"},
     lambda d: d["graph"]["graph_id"] == "rip1"),
    ("container-duplicate_graph_id.em.json",
     {"container.duplicate_graph_id": "member_key"},
     lambda d: d["graphs"]["rip2"]["graph_id"] == "rip2"),
    ("container-missing_active_graph.em.json",
     {"container.missing_active_graph": "use:rip2"},
     lambda d: d["active_graph_id"] == "rip2"),
    ("graph-node_without_type.em.json", {"graph.node_without_type": "untyped"},
     lambda d: d["graph"]["nodes"][-1]["node_type"] == "Node"
     and len(d["graph"]["edges"]) == 4),
    ("graph-edge_id_conflict.em.json", {"graph.edge_id_conflict": "keep_last"},
     lambda d: [e["target"] for e in d["graph"]["edges"] if e["id"] == "e1"] == ["us3"]),
    ("graph-duplicate_relation.em.json", {"graph.duplicate_relation": "keep_first"},
     lambda d: [e["id"] for e in d["graph"]["edges"]] == ["e1", "e2", "e3"]),
])
def test_a_choice_is_applied_and_said(name, choice, check):
    r = repair(raw(name), choices=choice, at=AT)
    assert r.changed and check(r.document), r.as_dict()
    assert any(a.choice for a in r.actions)
    opens(r.data)
    assert repair(r.data, at=AT).changed is False


def test_a_choice_outside_the_offered_ones_does_nothing():
    data = raw("graph-order_cycle.em.json")
    r = repair(data, choices={"graph.order_cycle": "drop:e3"}, at=AT)
    assert r.changed is False


def test_an_unknown_type_is_kept_and_said():
    data = raw("graph-unknown_node_type.em.json")
    r = repair(data, at=AT)
    assert r.changed is False
    f = next(f for f in r.findings if f.code == "graph.unknown_node_type")
    assert "newer version" in f.message and "kept" in f.message


# ── the reference ────────────────────────────────────────────────────────────

def test_the_reference_gives_back_what_the_cut_took():
    r = repair(raw("file-truncated.em.json"), reference=raw("sound.em.json"), at=AT)
    assert [n["id"] for n in r.document["graph"]["nodes"]] == [
        "geo_rip1", "us1", "us2", "us3", "ep1"]
    assert len(r.document["graph"]["edges"]) == 3
    taken = [a for a in r.actions if a.source == "reference"]
    assert {a.where.item_id for a in taken if a.where.item_id} >= {"us3", "ep1"}
    assert any("edges" in a.message for a in taken)


def test_where_both_versions_read_and_differ_the_damaged_one_wins():
    newer = json.loads(raw("sound.em.json"))
    newer["graph"]["nodes"][1]["description"] = "Floor, revised"
    older = json.loads(raw("sound.em.json"))
    older["graph"]["nodes"].insert(2, {"id": "us0", "node_type": "US", "name": "US0"})
    data = json.dumps(newer, indent=2).encode()
    cut = data[: data.index(b'"name": "US3"')]
    r = repair(cut, reference=json.dumps(older).encode(), at=AT)
    nodes = {n["id"]: n for n in r.document["graph"]["nodes"]}
    assert nodes["us1"]["description"] == "Floor, revised"
    # us0 sits BEFORE the last node the damaged file still has: deleted in the
    # newer version, not brought back
    assert "us0" not in nodes and "us3" in nodes


def test_an_empty_file_with_a_reference_is_the_reference():
    ref = raw("sound-container.em.json")
    for name in ("file-empty.em.json", "file-zeros.em.json"):
        r = repair(raw(name), reference=ref, at=AT)
        doc = copy.deepcopy(r.document)
        note = doc["header"].pop("repairs")
        assert doc == json.loads(ref)
        assert r.actions[-1].source == "reference"
        assert note[-1]["ways"] == ["reference"] and note[-1]["recovered"] == 1


# ── the trace ────────────────────────────────────────────────────────────────

def test_the_repair_is_a_new_version_and_the_old_id_is_declared_not_valid():
    from s3dgraphy.container import content_digest
    doc = json.loads(raw("sound-container.em.json"))
    doc["version"] = {"number": 4, "id": content_digest(doc),
                      "was_revision_of": "sha256:aaaaaaaaaaaa",
                      "modified_at": "2026-12-20T10:00:00Z"}
    doc["graphs"]["rip1"]["edges"].append(
        {"id": "x", "edge_type": "is_after", "source": "us1", "target": "nowhere"})
    old_id = content_digest({k: v for k, v in doc.items()})
    doc["version"]["id"] = old_id
    r = repair(json.dumps(doc, indent=2).encode(), at=AT)
    v = r.document["version"]
    assert v["number"] == 5 and v["was_revision_of"] == old_id and v["modified_at"] == AT
    assert v["id"] == content_digest(r.document)
    assert [s.value for s in r.invalid_signatures] == [old_id]
    assert "container.version_mismatch" not in codes(diagnose(r.data))


def test_a_sound_file_with_a_stale_version_is_left_alone():
    data = raw("container-version_mismatch.em.json")
    r = repair(data, at=AT)
    assert r.changed is False and r.data == data


def _data_keys(doc):
    secs = []
    if isinstance(doc.get("graph"), dict):
        secs = [doc["graph"]]
    elif isinstance(doc.get("graphs"), dict):
        secs = list(doc["graphs"].values())
    elif isinstance(doc.get("graphs"), list):
        secs = doc["graphs"]
    keys = set()
    for sec in secs:
        nodes = sec.get("nodes") if isinstance(sec, dict) else None
        for n in nodes if isinstance(nodes, list) else []:
            if isinstance(n, dict) and isinstance(n.get("data"), dict):
                keys |= set(n["data"])
    return keys


def test_no_new_field_in_node_data():
    for name in os.listdir(FIX):
        if not name.endswith(".em.json"):
            continue
        r = repair(raw(name), at=AT)
        if r.document is None or not r.changed:
            continue
        try:
            orig = json.loads(raw(name).decode("utf-8", "replace").lstrip("\ufeff"))
        except Exception:  # noqa: BLE001 — the unreadable ones are cut-tested
            continue
        assert _data_keys(r.document) <= _data_keys(orig), name


# ── cut in 200 places ────────────────────────────────────────────────────────

def _cuts(data, n=200):
    return sorted({max(1, (len(data) * k) // (n + 1)) for k in range(1, n + 1)})


@pytest.mark.parametrize("name", ["sound-container.em.json", "../TempluMare.em.json"])
def test_cut_in_200_places_always_an_outcome_never_more_than_the_original(name):
    data = raw(name)
    orig = json.loads(data)
    for p in _cuts(data):
        r = repair(data[:p], at=AT)
        assert r is not None
        if r.document is None:
            continue
        why = []
        assert is_part_of(r.document, orig, why=why), (p, why)
        assert repair(r.data, at=AT).data == r.data, p


REAL = os.environ.get("S3DGRAPHY_REPAIR_REAL_FILES", "")


@pytest.mark.skipif(not REAL, reason="set S3DGRAPHY_REPAIR_REAL_FILES to copies of real files "
                                     "(os.pathsep-separated) to cut them in 200 places")
@pytest.mark.parametrize("path", [p for p in REAL.split(os.pathsep) if p])
def test_real_files_cut_in_200_places(path):
    with open(path, "rb") as fh:
        data = fh.read()
    orig = json.loads(data)
    assert repair(data, at=AT).data == data
    for p in _cuts(data):
        r = repair(data[:p], at=AT)
        if r.document is None:
            continue
        assert is_part_of(r.document, orig), p
        assert repair(r.data, at=AT).data == r.data, p


# ── the command line ─────────────────────────────────────────────────────────

def _cli(*args, cwd=None):
    return subprocess.run([sys.executable, "-m", "s3dgraphy.repair", *args],
                          capture_output=True, text=True, cwd=cwd)


def test_the_command_line(tmp_path):
    src = tmp_path / "rip1.em.json"
    src.write_bytes(raw("file-truncated.em.json"))
    p = _cli(str(src))
    assert p.returncode == 2 and "file.truncated" in p.stdout
    p = _cli(str(src), "--out", str(src))
    assert p.returncode == 2 and "never writes on the original" in p.stderr
    out = tmp_path / "rip1-repaired.em.json"
    p = _cli(str(src), "--out", str(out))
    assert p.returncode == 1, p.stderr
    assert src.read_bytes() == raw("file-truncated.em.json")
    opens(out.read_bytes())
    report = json.loads((tmp_path / "rip1-repaired.em.json.repair.json").read_text())
    assert report["changed"] and report["remnants"] and report["lost"]
    p = _cli(str(src), "--out", str(out))
    assert p.returncode == 2 and "exists" in p.stderr
    sound = tmp_path / "sound.em.json"
    sound.write_bytes(raw("sound.em.json"))
    assert _cli(str(sound)).returncode == 0
    copy = tmp_path / "copy.em.json"
    assert _cli(str(sound), "--out", str(copy)).returncode == 0
    assert copy.read_bytes() == raw("sound.em.json")
    link = tmp_path / "same.em.json"
    os.symlink(sound, link)
    assert _cli(str(sound), "--out", str(link), "--force").returncode == 2


def test_the_docs_print_the_codes_as_they_are():
    from s3dgraphy.repair.codes import codes_table_markdown
    path = os.path.join(os.path.dirname(__file__), "..", "docs", "repair.md")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    block = text.split("<!-- codes:start -->\n", 1)[1].split("<!-- codes:end -->", 1)[0]
    assert block == codes_table_markdown()
