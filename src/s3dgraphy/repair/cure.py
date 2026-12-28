"""The cure: a NEW document, the list of what was done, the named list of
what was lost, and the remnants. The input is never touched.

Two levels. *Safe* cures change no content — they read what the reader
cannot (a byte-order mark, a cut file, a zip), or set aside, intact, what the
reader would drop anyway (a node without id, an edge to nowhere) — and they
are always applied. The cures *to confirm* change content and are applied
only when the caller passes a choice for that fault (``choices``: the
finding's ``key``, or its ``code`` for all the faults of that kind). A cycle
in the stratigraphic order and two different nodes with one id are never
cured unless somebody chooses.

With a ``reference`` (an earlier revision of the same file), the parts of the
damaged file that could not be read are taken from it, each one said
(``Action.source == "reference"``). Where both versions can be read and
differ, the damaged one wins: it is the more recent.

The trace of the act is the project's own history (:mod:`s3dgraphy.container`,
``version``): when the repaired content differs from the content the file's
version signed, the result is a NEW version (``number + 1``) whose
``was_revision_of`` is the old id. The old id is never recomputed: it is
declared not valid (``RepairResult.invalid_signatures``). When the cut took
the version block and a good copy has one, the count goes on from the copy's
number and ``was_revision_of`` is the copy's id (MICRO-RIP4). Every repair
that changes the file also appends a short note to ``header.repairs``
(:func:`repair_note`), with or without a version block. Nothing is written in
``node.data``.
"""

from __future__ import annotations

import copy
import json
from typing import Any, Dict, List, Mapping, Optional

from .examine import examine
from .model import (DOES_NOT_OPEN, Action, Finding, InvalidSignature, Loss,
                    RepairResult, Where)
from .reading import Reading, finding, read


def _internal(exc: BaseException) -> Finding:
    return finding("repair.internal",
                   f"The repairer met something it could not examine "
                   f"({type(exc).__name__}: {exc}). Nothing was changed because of it.")


def diagnose(source: Any, *, name: Optional[str] = None) -> List[Finding]:
    """The faults of an em.json, from its bytes, its text or its parsed dict.

    Every :class:`Finding` has a stable ``code``, a ``where`` (line and column
    in the file, or graph and id), a ``severity`` (``does_not_open`` /
    ``opens_with_losses`` / ``to_review``), an English ``message`` and the
    possible cure (``cure`` safe, ``choices`` to confirm). ``name`` is the
    file's name, when there is one (a OneDrive conflict copy is told by it).
    Never raises."""
    try:
        rd = read(source, name=name)
        out = list(rd.findings)
        if isinstance(rd.doc, dict):
            out.extend(examine(rd.doc, text=rd.text,
                               check_version=not rd.truncated).findings)
        return out
    except Exception as exc:  # noqa: BLE001 — a diagnosis never raises
        return [_internal(exc)]


def repair(source: Any, *, choices: Optional[Mapping[str, str]] = None,
           reference: Any = None, name: Optional[str] = None,
           at: Optional[str] = None) -> RepairResult:
    """Repair an em.json. Returns a :class:`RepairResult`; never raises.

    ``source`` and ``reference`` are bytes, text or a parsed dict. ``choices``
    maps a finding's ``key`` (or ``code``) to one of its ``choices``. ``at`` is
    the instant of the new version (ISO 8601; now when None)."""
    try:
        return _repair(source, dict(choices or {}), reference, name, at)
    except Exception as exc:  # noqa: BLE001 — a repair never raises
        return RepairResult(document=None, data=None, changed=False,
                            findings=[_internal(exc)], pending=[_internal(exc)])


def _repair(source, choices, reference, name, at) -> RepairResult:
    rd = read(source, name=name, choices=choices)
    findings = list(rd.findings)
    if isinstance(rd.doc, dict):
        findings.extend(examine(rd.doc, text=rd.text,
                                check_version=not rd.truncated).findings)
    res = RepairResult(document=None, data=None, changed=False, findings=findings)
    res.actions.extend(rd.actions)
    res.lost.extend(rd.lost)
    res.remnants.extend(rd.remnants)
    doc = copy.deepcopy(rd.doc) if isinstance(rd.doc, dict) else None
    changed = rd.changed
    ref = None

    if reference is not None and not rd.blocked:
        ref = repair(reference).document
        if ref is None:
            res.findings.append(finding("repair.reference_unreadable",
                "The earlier revision given as reference cannot be read either; "
                "nothing was taken from it."))
        elif doc is None and rd.nothing_read:
            doc = copy.deepcopy(ref)
            res.actions.append(Action("repair.from_reference",
                "Nothing of the file could be read: the document is the reference "
                "revision, as it was.", source="reference"))
            changed = True
        elif doc is not None and rd.truncated:
            n = len(res.actions)
            _fill(doc, _counterpart(doc, ref), (), rd.truncated, res.actions)
            changed = changed or len(res.actions) > n

    if doc is None:
        res.pending = [f for f in findings if f.severity == DOES_NOT_OPEN] or findings
        return res

    ex = examine(doc, choices=choices, apply=True, text=rd.text,
                 check_version=False)
    res.actions.extend(ex.actions)
    res.lost.extend(ex.lost)
    res.remnants.extend(ex.remnants)
    res.invalid_signatures.extend(ex.invalid)
    changed = changed or ex.changed

    if not changed:
        res.document = rd.doc
        res.data = _original_bytes(source, rd)
        res.pending = list(findings)
        return res

    res.lost.extend(rd.deferred_lost)
    res.remnants.extend(rd.deferred_remnants)
    if at is None:
        from ..editorial import now_iso
        at = now_iso()
    _trace(doc, rd, res, at, ref)
    _note(doc, res, at)
    res.document = doc
    res.changed = True
    res.data = _serialise(doc, rd)
    res.pending = [f for f in examine(doc, check_version=False).findings]
    return res


def _original_bytes(source, rd: Reading) -> Optional[bytes]:
    if isinstance(source, (bytes, bytearray, memoryview)):
        return bytes(source)
    if isinstance(source, str):
        return source.encode("utf-8")
    return _serialise(rd.doc, rd)


def _serialise(doc: Dict[str, Any], rd: Reading) -> bytes:
    text = json.dumps(doc, ensure_ascii=rd.ensure_ascii, indent=rd.indent,
                      allow_nan=True)
    if rd.final_newline or rd.text is None:
        text += "\n"
    return text.encode("utf-8")


# ── the reference ────────────────────────────────────────────────────────────

def _counterpart(dam: Dict[str, Any], ref: Dict[str, Any]) -> Dict[str, Any]:
    """``ref`` in the shape of ``dam``: legacy or container, members keyed as
    in ``dam`` (matched by graph_id)."""
    ref = dict(ref)
    def gid(sec, k=None):
        return str(sec.get("graph_id") or k) if isinstance(sec, dict) else None
    ref_members: Dict[str, Any] = {}
    if isinstance(ref.get("graphs"), dict):
        for k, sec in ref["graphs"].items():
            ref_members[gid(sec, k)] = sec
    elif isinstance(ref.get("graph"), dict):
        ref_members[gid(ref["graph"])] = ref["graph"]
    if "graphs" in dam and isinstance(dam.get("graphs"), dict):
        by_key: Dict[str, Any] = {}
        for k, sec in dam["graphs"].items():
            g = gid(sec, k)
            if g in ref_members:
                by_key[k] = ref_members.pop(g)
        for g, sec in ref_members.items():
            # a member only the reference has: keyed by its graph_id, in its order
            by_key.setdefault(g, sec)
        ref.pop("graph", None)
        ref["graphs"] = by_key
    elif isinstance(dam.get("graph"), dict):
        g = gid(dam["graph"])
        sec = ref_members.get(g)
        if sec is None and ref_members:
            active = ref.get("active_graph_id")
            sec = ref_members.get(active) or next(iter(ref_members.values()))
        ref.pop("graphs", None)
        if sec is not None:
            ref["graph"] = sec
    return ref


def _fill(dam: Any, ref: Any, path, truncated, actions: List[Action]) -> None:
    """Take from ``ref`` what the cut left out of ``dam`` at ``path``: the keys
    or records that came AFTER the last one ``dam`` still has (those before it
    were read, so their absence is the newer version's)."""
    if path not in truncated:
        return
    label = "/".join(str(p) for p in path) or "the document"
    if isinstance(dam, dict) and isinstance(ref, dict):
        ref_keys = list(ref)
        last = -1
        for k in reversed(list(dam)):
            if k in ref:
                last = ref_keys.index(k)
                break
        for k in ref_keys[last + 1:]:
            if k in dam or (path == () and k == "version"):
                continue
            dam[k] = copy.deepcopy(ref[k])
            actions.append(Action("repair.from_reference",
                f"Took «{k}» of {label} from the reference: the file was cut before it.",
                Where(path=path + (k,)), source="reference"))
        for k in list(dam):
            if path + (k,) in truncated and k in ref:
                _fill(dam[k], ref[k], path + (k,), truncated, actions)
        return
    if isinstance(dam, list) and isinstance(ref, list):
        records = all(isinstance(x, dict) and x.get("id") is not None for x in ref)
        if records:
            pos = {str(x["id"]): i for i, x in enumerate(ref)}
            have = {str(x.get("id")) for x in dam if isinstance(x, dict)}
            last = -1
            for x in reversed(dam):
                if isinstance(x, dict) and str(x.get("id")) in pos:
                    last = pos[str(x.get("id"))]
                    break
            for x in ref[last + 1:]:
                if str(x["id"]) in have:
                    continue
                dam.append(copy.deepcopy(x))
                actions.append(Action("repair.from_reference",
                    f"Took the record {x['id']} of {label} from the reference: the file "
                    f"was cut before it.", Where(item_id=str(x["id"]), path=path),
                    source="reference"))
        elif len(ref) > len(dam):
            extra = copy.deepcopy(ref[len(dam):])
            dam.extend(extra)
            actions.append(Action("repair.from_reference",
                f"Took {len(extra)} item(s) of {label} from the reference: the file was "
                f"cut before them.", Where(path=path), source="reference"))


# ── the trace ────────────────────────────────────────────────────────────────

def _trace(doc: Dict[str, Any], rd: Reading, res: RepairResult,
           at: str, ref: Optional[Dict[str, Any]] = None) -> None:
    from ..container import VERSION_KEY, content_digest
    old = doc.get(VERSION_KEY)
    if not isinstance(old, dict):
        if rd.truncated and () in rd.truncated:
            # MICRO-RIP4 (2): with a good copy beside it, the count goes on from
            # the copy's number and the genealogy points at the copy's id — a
            # true one, that skips the versions between the two
            got = ref.get(VERSION_KEY) if isinstance(ref, dict) else None
            number = got.get("number") if isinstance(got, dict) else None
            if (isinstance(number, int) and not isinstance(number, bool)
                    and got.get("id")):
                new = {"number": number + 1, "id": content_digest(doc),
                       "was_revision_of": got["id"], "modified_at": at}
                doc[VERSION_KEY] = new
                res.actions.append(Action("repair.version",
                    f"The version block came after the cut: the repaired document is "
                    f"version {number + 1} ({new['id']}), a revision of the reference "
                    f"(version {number}, {got['id']}); the versions between the two, "
                    f"if any, are not counted.", Where(path=(VERSION_KEY,)),
                    source="reference"))
                return
            res.lost.append(Loss("repair.version",
                "the version block of the project (it came after the cut): the next "
                "save starts the count again", Where(path=(VERSION_KEY,))))
        return
    number = old.get("number")
    if not isinstance(number, int) or isinstance(number, bool):
        return
    digest = content_digest(doc)
    if old.get("id") == digest:
        return
    if old.get("id"):
        res.invalid_signatures.append(InvalidSignature(
            f"the version id of version {number} no longer matches the content "
            f"(the repaired document is not that version)", Where(path=(VERSION_KEY, "id")),
            old.get("id")))
    new = {"number": number + 1, "id": digest}
    if old.get("id"):
        new["was_revision_of"] = old["id"]
    new["modified_at"] = at
    doc[VERSION_KEY] = new
    res.actions.append(Action("repair.version",
        f"The repaired document is version {number + 1} ({digest}), a revision of "
        f"{old.get('id') or 'version ' + str(number)}.", Where(path=(VERSION_KEY,))))


# ── the note in the header (MICRO-RIP4, 1) ───────────────────────────────────

#: Where a repaired file says it was repaired: ``header.repairs``, a list (a
#: file repaired twice says it twice), one short entry per repair. Not
#: ``header.note`` (a person's free note, which a tool must not overwrite) nor
#: ``header.derived_from`` (where the content came from, which a repair does
#: not change). The header is not content (``container.content_digest`` does
#: not read it), so the note makes no version; the container keeps every
#: header key it does not own, so the importer and the exporter keep it.
REPAIRS_KEY = "repairs"


def repair_note(res: RepairResult, *, at: str) -> Dict[str, Any]:
    """The entry ``header.repairs`` gets for this repair: when, which repairer,
    which ways (``safe``, ``choices``, ``reference``), how many pieces were
    lost, recovered from the reference and set aside, and one English sentence.
    No person's name: the repairer does not know who ran it, and the note is
    about the file."""
    from .. import __version__
    acts = [a for a in res.actions if a.code != "repair.version"]
    chosen = [a for a in acts if a.choice is not None]
    from_ref = [a for a in res.actions if a.source == "reference"
                and a.code != "repair.version"]
    ways: List[str] = []
    if any(a.choice is None and a.source == "file" for a in acts) or res.remnants:
        ways.append("safe")
    if chosen:
        ways.append("choices")
    if from_ref:
        ways.append("reference")
    lost, back, aside = len(res.lost), len(from_ref), len(res.remnants)
    kept = sum(1 for x in res.lost if x.kept)
    gone = lost - kept
    said = {"safe": "safe cures",
            "choices": f"{len(chosen)} choice{'s' if len(chosen) != 1 else ''}",
            "reference": "a good copy"}
    how = ", ".join(said[w] for w in ways) or "nothing but the version"
    sentence = (f"Repaired with s3dgraphy {__version__} ({how}): "
                f"{gone} piece{'s' if gone != 1 else ''} lost, "
                f"{back} recovered from the good copy, {aside} set aside."
                + (f" {kept} of them {'stay' if kept != 1 else 'stays'} in this file, "
                   f"outside its graphs." if kept else ""))
    return {"at": at, "tool": "s3dgraphy.repair", "version": str(__version__),
            "ways": ways, "lost": lost, "recovered": back, "set_aside": aside,
            "note": sentence}


def _note(doc: Dict[str, Any], res: RepairResult, at: str) -> None:
    header = doc.get("header")
    if (header is None or header == {}) and isinstance(doc.get("graphs"), dict):
        # a container without a header (or with an empty one) opens with the
        # reader's default header: written out, so the note has a place — a
        # header that says something must say em.json, and this one says
        # nothing the reader does not already assume
        header = doc["header"] = {"format": "em.json", "version": "1.0"}
    if not isinstance(header, dict):
        return      # a header that is not an object: no place to say it
    entry = repair_note(res, at=at)
    prev = header.get(REPAIRS_KEY)
    header[REPAIRS_KEY] = (list(prev) if isinstance(prev, list) else []) + [entry]
