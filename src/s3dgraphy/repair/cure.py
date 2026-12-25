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
declared not valid (``RepairResult.invalid_signatures``). Nothing is written in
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
    _trace(doc, rd, res, at)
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
           at: Optional[str]) -> None:
    from ..container import VERSION_KEY, content_digest
    old = doc.get(VERSION_KEY)
    if not isinstance(old, dict):
        if rd.truncated and () in rd.truncated:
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
    if at is None:
        from ..editorial import now_iso
        at = now_iso()
    new = {"number": number + 1, "id": digest}
    if old.get("id"):
        new["was_revision_of"] = old["id"]
    new["modified_at"] = at
    doc[VERSION_KEY] = new
    res.actions.append(Action("repair.version",
        f"The repaired document is version {number + 1} ({digest}), a revision of "
        f"{old.get('id') or 'version ' + str(number)}.", Where(path=(VERSION_KEY,))))
