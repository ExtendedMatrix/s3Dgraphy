"""MICRO-RIP4 (1, 2) · a repaired file says it was repaired, and the version
number lost in the cut is taken back from a good copy.

The note is ``header.repairs``: one short entry per repair (when, which
repairer, which ways, how many pieces lost, recovered and set aside, one
English sentence, no person's name). The header is not content, so the note
makes no version; the container keeps it through the importer and the
exporter, also in a file without a ``version`` block.
"""

from __future__ import annotations

import copy
import json
import os

import s3dgraphy
from s3dgraphy.container import (build_container, content_digest,
                                 load_container_file, parse_container,
                                 save_container_file)
from s3dgraphy.repair import repair
from s3dgraphy.repair.cure import REPAIRS_KEY

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "repair")
AT = "2026-12-26T09:00:00Z"
KEYS = {"at", "tool", "version", "ways", "lost", "recovered", "set_aside", "note"}


def raw(name):
    with open(os.path.join(FIX, name), "rb") as fh:
        return fh.read()


def _versioned(number=4):
    doc = json.loads(raw("sound-container.em.json"))
    doc["version"] = {"number": number, "id": content_digest(doc),
                      "modified_at": "2026-12-20T10:00:00Z"}
    return doc


def _dangling_container(header=None):
    """sound-container with one relation towards a node that is not there."""
    doc = json.loads(raw("sound-container.em.json"))
    if header is not None:
        doc["header"] = header
    gid = doc["active_graph_id"]
    doc["graphs"][gid]["edges"].append({"id": "x", "edge_type": "is_after",
                                        "source": "us1", "target": "nowhere"})
    return json.dumps(doc, indent=2).encode("utf-8")


def _cut_in_the_edges(doc):
    """The doc with one more relation, written and cut inside its edges (the
    version block, at the end, is lost)."""
    newer = copy.deepcopy(doc)
    gid = newer["active_graph_id"]
    edges = newer["graphs"][gid]["edges"]
    edges.append(dict(edges[0], id="e_new"))
    text = json.dumps(newer, indent=2)
    at = text.index('"e_new"')
    return text[:at].encode("utf-8"), newer


# ── 1 · the note ─────────────────────────────────────────────────────────────

def test_a_repaired_file_says_when_with_what_and_how_much():
    r = repair(raw("file-truncated.em.json"), at=AT)
    assert r.changed
    notes = r.document["header"][REPAIRS_KEY]
    assert len(notes) == 1
    n = notes[0]
    assert set(n) == KEYS
    assert n["at"] == AT
    assert n["tool"] == "s3dgraphy.repair"
    assert n["version"] == s3dgraphy.__version__
    assert n["ways"] == ["safe"]
    assert n["lost"] == len(r.lost) and n["set_aside"] == len(r.remnants)
    assert n["recovered"] == 0
    assert n["note"].startswith(f"Repaired with s3dgraphy {s3dgraphy.__version__} (safe cures)")


def test_the_note_names_nobody():
    r = repair(raw("file-duplicate_keys.em.json"),
               choices={"file.duplicate_keys": "first"}, at=AT)
    n = r.document["header"][REPAIRS_KEY][-1]
    assert "choices" in n["ways"]
    # only what the repairer knows: numbers, its name and version, the instant
    text = n["note"]
    for word in ("E.D.", "Demetrescu", "orcid", "by "):
        assert word not in text
    assert set(n) == KEYS


def test_a_sound_file_gets_no_note_and_stays_byte_for_byte():
    data = raw("sound-container.em.json")
    r = repair(data, at=AT)
    assert not r.changed and r.data == data
    assert REPAIRS_KEY not in r.document["header"]


def test_a_file_without_a_version_block_says_it_too_and_gets_no_version():
    data = raw("file-truncated.em.json")
    assert b'"version": {' not in data
    r = repair(data, at=AT)
    assert "version" not in r.document          # no «first version» invented
    assert r.document["header"][REPAIRS_KEY][0]["at"] == AT


def test_the_note_leaves_the_persons_note_and_derived_from_alone():
    doc = json.loads(raw("graph-dangling_edge.em.json"))
    doc["header"]["note"] = "v11: a person's note"
    doc["header"]["derived_from"] = "earlier.em.json (version 3)"
    r = repair(json.dumps(doc, indent=1).encode(), at=AT)
    h = r.document["header"]
    assert h["note"] == "v11: a person's note"
    assert h["derived_from"] == "earlier.em.json (version 3)"
    assert len(h[REPAIRS_KEY]) == 1


def test_a_second_repair_adds_its_note_and_a_repair_of_nothing_adds_none():
    first = repair(_dangling_container(), at=AT)
    again = repair(first.data, at="2026-12-27T09:00:00Z")
    assert not again.changed and again.data == first.data
    doc = json.loads(first.data)
    gid = doc["active_graph_id"]
    doc["graphs"][gid]["edges"].append({"id": "y", "edge_type": "is_after",
                                        "source": "us1", "target": "nowhere"})
    second = repair(json.dumps(doc, indent=1).encode(), at="2026-12-27T09:00:00Z")
    notes = second.document["header"][REPAIRS_KEY]
    assert [n["at"] for n in notes] == [AT, "2026-12-27T09:00:00Z"]


def test_the_note_makes_no_version():
    r = repair(_dangling_container(), at=AT)
    without = copy.deepcopy(r.document)
    without["header"].pop(REPAIRS_KEY)
    assert content_digest(without) == content_digest(r.document)


def test_the_importer_and_the_exporter_keep_the_note(tmp_path):
    r = repair(_dangling_container(), at=AT)
    note = r.document["header"][REPAIRS_KEY]
    container, _ = parse_container(copy.deepcopy(r.document))
    assert build_container(container)["header"][REPAIRS_KEY] == note
    path = tmp_path / "repaired.em.json"
    path.write_bytes(r.data)
    c2, _ = load_container_file(str(path))
    out = tmp_path / "saved.em.json"
    save_container_file(c2, str(out))
    assert json.loads(out.read_text())["header"][REPAIRS_KEY] == note


def test_a_legacy_single_graph_file_keeps_the_note_through_the_container():
    r = repair(raw("file-truncated.em.json"), at=AT)
    assert "graph" in r.document            # the legacy shape
    container, _ = parse_container(copy.deepcopy(r.document))
    doc = build_container(container)
    assert doc["header"][REPAIRS_KEY] == r.document["header"][REPAIRS_KEY]


def test_an_empty_header_of_a_container_becomes_the_readers_default():
    r = repair(_dangling_container(header={}), at=AT)
    h = r.document["header"]
    assert h["format"] == "em.json" and h["version"] == "1.0"
    container, warnings = parse_container(copy.deepcopy(r.document))
    assert container.graphs
    assert not [w for w in warnings if "skipped" in w]


# ── 2 · the version number lost in the cut ───────────────────────────────────

def test_with_a_good_copy_the_count_goes_on_from_the_copys_number():
    ref = _versioned(4)
    cut, _ = _cut_in_the_edges(ref)
    r = repair(cut, reference=json.dumps(ref).encode(), at=AT)
    v = r.document["version"]
    assert v["number"] == 5
    assert v["was_revision_of"] == ref["version"]["id"]
    assert v["id"] == content_digest(r.document)
    assert v["modified_at"] == AT
    assert not r.invalid_signatures
    act = [a for a in r.actions if a.code == "repair.version"]
    assert act and act[0].source == "reference"
    assert not [l for l in r.lost if l.code == "repair.version"]
    n = r.document["header"][REPAIRS_KEY][-1]
    assert "reference" in n["ways"] and n["recovered"] >= 1


def test_without_a_good_copy_the_lost_version_is_said():
    ref = _versioned(4)
    cut, _ = _cut_in_the_edges(ref)
    r = repair(cut, at=AT)
    assert "version" not in r.document
    assert [l for l in r.lost if l.code == "repair.version"]


def test_a_good_copy_without_a_version_gives_no_number():
    ref = json.loads(raw("sound-container.em.json"))
    cut, _ = _cut_in_the_edges(ref)
    r = repair(cut, reference=json.dumps(ref).encode(), at=AT)
    assert "version" not in r.document
    assert [l for l in r.lost if l.code == "repair.version"]
