"""LF1 point 4 · FIRST THE FINGERPRINT, THEN THE PATH.

The policy (E.D., 26 Dec 2026, 11:52): «un file si cerca prima per impronta,
poi per percorso. Percorso rotto e impronta nota: EMStudio lo cerca e propone;
la persona conferma.» And: «se un file cambia fuori dal luogo di lavoro, non
sovrascrive niente: si propone come versione nuova.»

The real case: the copies of Templu Mare in ``EM/old_versions/`` — an em.json
moved one folder down, every relative path written for ``EM/``: 0 of 870
paths are found from where the file now is, and every one is found ONE FOLDER
UP. The fingerprints are there, so the files can be recognised, not guessed.

:func:`propose` reads a study against the folder of its em.json, as a relative
path means, and PROPOSES:

* ``changed``  — the path is there, the bytes are not the recorded ones: a new
                 version to make (never an overwrite: :func:`apply` refuses it);
* ``moved``    — the bytes are found elsewhere under the same name;
* ``renamed``  — the bytes are found under another name;
* ``rebase``   — the paths of many files are found from another folder
                 (``..``): ONE proposal for the group, and each file's own;
* ``path_only`` — a file with the same path or name, nothing to recognise it
                 by (no fingerprint): possible, never sure.

Each proposal says HOW it was recognised (``exact`` = same sha256; ``size`` =
same size, the bytes not read within the budget; ``name`` = the name only;
``differs`` = the path is there with other bytes) and ``sure`` (exact only). Nothing is written: :func:`apply` writes only the
proposals a person accepted, by id, and only into the study in memory (the
caller saves).
"""

from __future__ import annotations

import os
import posixpath
from typing import Any, Callable, Dict, Iterable, List, Optional

from . import roles as R

KINDS = ("changed", "moved", "renamed", "rebase", "path_only")
HOW = ("exact", "size", "name", "differs")


def _sha256_file(path: str) -> str:
    from .count import _sha256_file as h
    return h(path)


def _strict(locator: str, em_dir: str) -> Optional[str]:
    """Where a disk locator points from the folder of its em.json, as written:
    an absolute path is itself, a relative one is read against ``em_dir``.
    None for an address that is not a disk path."""
    import urllib.parse
    text = str(locator or "").strip()
    if R.address_kind(text) != "disk":
        return None
    if text.startswith("blend://"):
        from ..resources.resolver import parse_blend_locator
        parsed = parse_blend_locator(text)
        text = parsed[0] if parsed else ""
    if text.lower().startswith("file://"):
        text = urllib.parse.unquote(urllib.parse.urlsplit(text).path)
    if not text:
        return None
    if os.path.isabs(text) and not text.startswith("//"):
        return os.path.normpath(text)
    return os.path.normpath(os.path.join(em_dir, text.lstrip("/").replace("\\", "/")))


def _rel_locator(path: str, em_dir: str) -> str:
    """A path written relative to the em.json's folder, with ``/``."""
    try:
        rel = os.path.relpath(path, em_dir)
    except ValueError:                       # another drive (Windows)
        return path
    return rel.replace(os.sep, "/")


def _rewrite_locator(old: str, new_rel: str) -> str:
    """The new locator, keeping a ``blend://…#Type/name`` datablock suffix."""
    if old.startswith("blend://") and "#" in old:
        return "blend://" + new_rel + old[old.index("#"):]
    return new_rel


def propose(study: Any, em_json: str, *, folders: Optional[Iterable[str]] = None,
            hasher: Optional[Callable[[str], str]] = None, verify: bool = True,
            max_hash_bytes: int = 4 << 30, max_up: int = 3,
            walk: bool = True) -> Dict[str, Any]:
    """The proposals for a study read from ``em_json``'s folder. → ``{proposals,
    rebase, summary}``.

    ``verify`` hashes the files found at their path whose fingerprint the graph
    recorded (``changed``); ``folders`` are walked for the files not found
    (default: the project of the em.json, or its folder's parent); ``max_up``
    is how many folders up a group rebase is tried; ``walk`` False skips the
    walk (only the rebase). Bytes are read within ``max_hash_bytes``; beyond
    it a file is recognised by its size and said so."""
    from ..project_tree import find_project_root
    from ..resources.locate import sha256_hex
    from ..resources.moved import _walk
    hasher = hasher or _sha256_file
    em_dir = os.path.dirname(os.path.abspath(em_json))
    budget = [max_hash_bytes]
    cache: Dict[str, str] = {}

    def digest(path: str) -> str:
        if path in cache:
            return cache[path]
        try:
            size = os.path.getsize(path)
        except OSError:
            return ""
        if size > budget[0]:
            return ""
        budget[0] -= size
        try:
            cache[path] = sha256_hex(hasher(path))
        except OSError:
            cache[path] = ""
        return cache[path]

    rows: List[Dict[str, Any]] = []
    for node in R._resources(study):
        d = getattr(node, "data", None) or {}
        hexd = sha256_hex(d.get("checksum"))
        size = d.get("size_bytes")
        whole = str(d.get("packaging") or "") in ("file_set", "directory", "datablock")
        for loc in R._locators(node):
            path = _strict(loc, em_dir)
            if path is None:
                continue
            rows.append({"node": node, "id": node.node_id, "name": str(getattr(node, "name", "") or ""),
                         "locator": loc, "path": path, "sha256": "" if whole or loc.startswith("blend://") else hexd,
                         "size": int(size) if isinstance(size, (int, float)) and size > 0 and not whole else 0})
            break                           # the first disk address is the one read
    proposals: List[Dict[str, Any]] = []
    missing: List[Dict[str, Any]] = []
    found_here = 0
    for r in rows:
        if os.path.exists(r["path"]):
            found_here += 1
            if verify and r["sha256"] and os.path.isfile(r["path"]):
                now = digest(r["path"])
                if now and now != r["sha256"]:
                    proposals.append({"kind": "changed", "id": r["id"], "name": r["name"],
                                      "locator": r["locator"], "path": r["path"], "how": "exact",
                                      "sure": True, "sha256_was": f"sha256:{r['sha256']}",
                                      "sha256_now": f"sha256:{now}",
                                      "proposal": "a new version of the file: nothing is overwritten"})
            continue
        missing.append(r)

    # 1 · the group: the same paths, from a folder above
    rebase = None
    if missing:
        best = None
        up = em_dir
        for level in range(1, max_up + 1):
            parent = os.path.dirname(up)
            if parent == up:
                break
            up = parent
            prefix = "/".join([".."] * level)
            hits = sum(1 for r in missing if not os.path.isabs(_loc_text(r["locator"]))
                       and os.path.exists(os.path.normpath(os.path.join(up, _loc_text(r["locator"])))))
            if hits and (best is None or hits > best["resolves"]):
                best = {"from": em_dir, "to": up, "prefix": prefix, "resolves": hits, "of": len(missing)}
        rebase = best

    # 2 · each missing file: the fingerprint first (at the rebased path, then
    #     anywhere in the folders), then the path
    unresolved: List[Dict[str, Any]] = []
    for r in missing:
        cand = None
        text = _loc_text(r["locator"])
        if rebase and not os.path.isabs(text):
            p = os.path.normpath(os.path.join(rebase["to"], text))
            if os.path.exists(p):
                cand = p
        if cand is not None:
            how, sure = _recognise(cand, r, digest)
            if how in ("exact", "size") or not r["sha256"]:
                proposals.append(_prop("rebase", r, cand, em_dir, how if r["sha256"] else "name",
                                       sure and bool(r["sha256"]), rebase=rebase["prefix"]))
                continue
        unresolved.append(r)

    if unresolved and walk:
        tops = list(folders) if folders is not None else [find_project_root(em_json) or os.path.dirname(em_dir)]
        by_name, by_size = _walk([t for t in tops if t], 400_000)
        for r in unresolved:
            name = posixpath.basename(_loc_text(r["locator"]).replace("\\", "/")).lower()
            best = None
            pool: Dict[str, bool] = {p: True for p in by_name.get(name, [])}
            if r["sha256"] and r["size"]:
                for p in by_size.get(r["size"], []):
                    pool.setdefault(p, False)
            for p, named in sorted(pool.items(), key=lambda kv: (not kv[1], kv[0])):
                if r["sha256"]:
                    if digest(p) == r["sha256"]:
                        best = ("moved" if named else "renamed", p, "exact", True)
                        break
                    if named and best is None and r["size"] and os.path.getsize(p) == r["size"] \
                            and digest(p) == "":
                        best = ("moved", p, "size", False)
                elif named and best is None:
                    best = ("path_only", p, "name", False)
            if best:
                kind, p, how, sure = best
                proposals.append(_prop(kind, r, p, em_dir, how, sure))
    # 3 · the path is there from the folder above, the bytes are other ones:
    #     proposed all the same, said «differs» (changed since the stamp)
    proposed = {p["id"] for p in proposals}
    for r in unresolved:
        if r["id"] in proposed or not rebase:
            continue
        text = _loc_text(r["locator"])
        p = os.path.normpath(os.path.join(rebase["to"], text)) if not os.path.isabs(text) else ""
        if p and os.path.exists(p):
            prop = _prop("rebase", r, p, em_dir, "differs", False, rebase=rebase["prefix"])
            prop["note"] = "the path is there, the bytes are not the recorded ones: changed since its stamp"
            proposals.append(prop)
    by_kind = {k: sum(1 for p in proposals if p["kind"] == k) for k in KINDS}
    proposed_ids = {p["id"] for p in proposals if p["kind"] != "changed"}
    summary = {"paths": len(rows), "found_here": found_here, "missing": len(missing),
               "proposed": len(proposed_ids), "sure": sum(1 for p in proposals if p["sure"] and p["kind"] != "changed"),
               "still_missing": len(missing) - len(proposed_ids), "by_kind": by_kind,
               "sentence": (f"{found_here} of {len(rows)} paths found from {os.path.basename(em_dir)}/"
                            + (f"; {rebase['resolves']} of the {len(missing)} missing are found "
                               f"from {rebase['prefix']}/ (one folder up)" if rebase and rebase['prefix'] == '..' else
                               (f"; {rebase['resolves']} of the {len(missing)} missing are found from "
                                f"{rebase['prefix']}/" if rebase else ""))
                            + (f"; {by_kind['changed']} changed since their stamp" if by_kind['changed'] else ""))}
    return {"proposals": proposals, "rebase": rebase, "summary": summary, "em_dir": em_dir}


def _loc_text(locator: str) -> str:
    if locator.startswith("blend://"):
        from ..resources.resolver import parse_blend_locator
        parsed = parse_blend_locator(locator)
        return parsed[0] if parsed else ""
    return locator


def _recognise(path: str, r: Dict[str, Any], digest) -> tuple:
    if not os.path.isfile(path) or not r["sha256"]:
        return ("name", False)
    got = digest(path)
    if got:
        return ("exact", True) if got == r["sha256"] else ("differs", False)
    if r["size"] and os.path.getsize(path) == r["size"]:
        return ("size", False)
    return ("name", False)


def _prop(kind: str, r: Dict[str, Any], path: str, em_dir: str, how: str, sure: bool,
          rebase: Optional[str] = None) -> Dict[str, Any]:
    out = {"kind": kind, "id": r["id"], "name": r["name"], "locator": r["locator"],
           "to_path": path, "to_locator": _rewrite_locator(r["locator"], _rel_locator(path, em_dir)),
           "how": how, "sure": sure}
    if rebase:
        out["rebase"] = rebase
    return out


def apply(study: Any, proposals: Iterable[Dict[str, Any]], accept: Iterable[str], *,
          confirmed: bool) -> List[str]:
    """Write the proposals a person ACCEPTED (by resource id) into the study
    in memory: the old locator is replaced by the new one where it was (the
    ``url``, an address, a file's ``path``). ``confirmed`` must be True (a
    proposal is not a decision). A ``changed`` proposal is never applied here:
    it is a new version, made by the tool with the person. → the lines of
    what was done."""
    if not confirmed:
        raise PermissionError("a relink is a proposal: nothing is written without a yes")
    wanted = set(accept)
    nodes = {n.node_id: n for n in R._resources(study)}
    done: List[str] = []
    for p in proposals:
        if p["id"] not in wanted:
            continue
        if p["kind"] == "changed":
            done.append(f"left {p['id']}: a changed file is a new version, not a relink")
            continue
        node = nodes.get(p["id"])
        if node is None:
            done.append(f"left {p['id']}: not in the study")
            continue
        d = node.data
        old, new = p["locator"], p["to_locator"]
        hit = False
        if d.get("url") == old:
            d["url"] = new
            hit = True
        for a in d.get("addresses") or []:
            if isinstance(a, dict) and a.get("locator") == old:
                a["locator"] = new
                hit = True
        if d.get("path") == old:
            d["path"] = new
            hit = True
        done.append(f"relinked {p['id']}: {old} → {new}" if hit
                    else f"left {p['id']}: {old} is no longer its address")
    return done
