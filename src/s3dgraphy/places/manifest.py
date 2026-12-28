"""LF1 point 6 · the LIST OF A FIXED VERSION.

The gestures (E.D., 26 Dec 2026): «Fissa una versione · Archivia (Zenodo)».
:func:`s3dgraphy.container.pin_version` freezes the graph (its content digest
is the version's id); this freezes the FILES it cites: every one with its
fingerprint, its size and its places (:mod:`.count`), so that later anybody
can check that what they hold is that version (:func:`verify`), and so that an
archive deposit has its form ready (:func:`zenodo_deposit`: only the form, no
network call).

The manifest (``format: em-fixed-version/1``)::

    {"format": "em-fixed-version/1",
     "study": {"title", "em_json", "version": {number, id, was_revision_of},
               "license", "authors"},
     "pinned_at": "…",
     "files": [{"path": "EM/DosCo/D.01.pdf", "sha256": "sha256:…",
                "md5": "md5:…", "size": 1234, "class": "document",
                "resources": [ids], "places": [{id, kind, how, verified_at}]}],
     "withheld": [{… a file under a running embargo: listed, not deposited}],
     "not_here": [{… a cited file whose bytes are not on this computer}],
     "totals": {files, bytes, withheld, not_here}}

``path`` is relative to the PROJECT (``find_project_root``), with ``/``;
the bytes of every file found here are READ (sha256 and md5 in one pass —
Zenodo lists md5): a fixed version states what is there, not what was once
stamped; a file whose bytes are not the stamped ones is listed with its real
fingerprint and ``changed_since_stamp``. :func:`sha256sums` gives the same
list in the ``sha256sum -c`` form.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
from typing import Any, Callable, Dict, Iterable, List, Optional

from . import roles as R

FORMAT = "em-fixed-version/1"


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _digests(path: str) -> Dict[str, str]:
    s, m = hashlib.sha256(), hashlib.md5()  # noqa: S324 — md5 is Zenodo's listing, not a security check
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            s.update(chunk)
            m.update(chunk)
    return {"sha256": s.hexdigest(), "md5": m.hexdigest()}


def fixed_version(container: Any, *, em_json: str, project_root: Optional[str] = None,
                  pin: Optional[Dict[str, Any]] = None,
                  counted: Optional[Dict[str, Any]] = None,
                  digests: Optional[Callable[[str], Dict[str, str]]] = None,
                  today: Optional[datetime.date] = None,
                  at: Optional[str] = None, **count_kwargs: Any) -> Dict[str, Any]:
    """The manifest of a fixed version of ``container`` (read from
    ``em_json``). ``pin`` is :func:`pin_version`'s answer when the caller
    already pinned (else the container's current version is used as it is,
    never bumped here); ``counted`` is :func:`count.file_places`' answer
    (computed with ``count_kwargs`` when not given). Reads only."""
    from ..container import build_container
    from ..project_tree import find_project_root
    from ..rights import rights_for_digest
    from ..study import study_metadata
    from .count import file_places
    digests = digests or _digests
    root = os.path.abspath(project_root) if project_root else (
        find_project_root(em_json) or os.path.dirname(os.path.abspath(em_json)))
    counted = counted or file_places(container, em_json=em_json, project_root=root, **count_kwargs)
    doc = build_container(container)
    meta = study_metadata(container)
    version = (pin or {}).get("version") or (container.version.as_dict() if container.version else None)
    files: List[Dict[str, Any]] = []
    withheld: List[Dict[str, Any]] = []
    not_here: List[Dict[str, Any]] = []
    seen_paths: Dict[str, Dict[str, Any]] = {}
    for f in counted["files"]:
        recorded = f["sha256"].split(":", 1)[1] if f["sha256"] else ""
        if recorded:
            rights = rights_for_digest(doc, f["sha256"], today=today)
            if rights and rights.get("embargo_active"):
                withheld.append({"sha256": f["sha256"], "resources": f["resources"],
                                 "names": f["names"], "embargo": rights.get("embargo")})
                continue
        # a file here, even with other bytes than its stamp: a fixed version
        # lists what is there (and says it changed)
        local = next((p for p in sorted(f["places"], key=lambda p: not p.get("counts"))
                      if p["kind"] == "volume" and p.get("path") and os.path.isfile(p["path"])), None)
        places = [{k: p.get(k) for k in ("id", "kind", "how", "verified_at", "off_computer", "synced")
                   if p.get(k) is not None} for p in f["places"] if p.get("counts")]
        if local is None:
            not_here.append({"sha256": f["sha256"], "size": f["size"], "resources": f["resources"],
                             "names": f["names"], "class": f["class"], "places": places})
            continue
        path = local["path"]
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        if rel in seen_paths:
            seen_paths[rel]["resources"].extend(r for r in f["resources"]
                                                if r not in seen_paths[rel]["resources"])
            continue
        dg = digests(path)
        row = {"path": rel, "sha256": f"sha256:{dg['sha256']}", "md5": f"md5:{dg['md5']}",
               "size": os.path.getsize(path), "class": f["class"], "resources": list(f["resources"]),
               "places": places}
        if recorded and dg["sha256"] != recorded and not _whole(container, f["resources"]):
            row["changed_since_stamp"] = f["sha256"]
        if rel.startswith("../"):
            row["outside_project"] = True
        seen_paths[rel] = row
        files.append(row)
    files.sort(key=lambda r: r["path"])
    em_rel = os.path.relpath(os.path.abspath(em_json), root).replace(os.sep, "/")
    from ..notes import note_ids
    n_notes = sum(len(note_ids(g)) for g in [*container.graphs.values(), container.shelf] if g is not None)
    return {"format": FORMAT,
            # MICRO-COL8 · the working notes in the em.json: a fixed version is
            # a saving and keeps them; a deposit leaves them out unless asked
            **({"notes": n_notes} if n_notes else {}),
            "study": {"title": meta.get("title"), "em_json": em_rel, "version": version,
                      "license": meta.get("license_effective"), "authors": meta.get("authors") or [],
                      "pin_id": (pin or {}).get("id") or (version or {}).get("id")},
            "pinned_at": (pin or {}).get("pinned_at") or at or _now(),
            "files": files, "withheld": withheld, "not_here": not_here,
            "totals": {"files": len(files), "bytes": sum(r["size"] for r in files),
                       "withheld": len(withheld), "not_here": len(not_here),
                       "changed_since_stamp": sum(1 for r in files if r.get("changed_since_stamp")),
                       "outside_project": sum(1 for r in files if r.get("outside_project"))}}


def _whole(container: Any, ids: Iterable[str]) -> bool:
    """A set, a tree or a datablock: its stamp is of the whole, not of the
    file found."""
    nodes = {n.node_id: n for n in R._resources(container)}
    for i in ids:
        n = nodes.get(i)
        d = getattr(n, "data", None) or {}
        if str(d.get("packaging") or "") in ("file_set", "directory", "datablock") or \
                str(d.get("url") or "").startswith("blend://"):
            return True
    return False


def verify(manifest: Dict[str, Any], root: str, *,
           digests: Optional[Callable[[str], Dict[str, str]]] = None,
           size_only: bool = False) -> Dict[str, Any]:
    """Check a folder against a manifest: every file there, with its size and
    (unless ``size_only``) its sha256. → ``{ok, files, missing, changed,
    rows: [{path, state}]}`` with ``state`` one of ``ok``, ``missing``,
    ``size``, ``changed``."""
    digests = digests or _digests
    root = os.path.abspath(root)
    rows = []
    for f in manifest.get("files") or []:
        full = os.path.join(root, *f["path"].split("/"))
        if not os.path.isfile(full):
            rows.append({"path": f["path"], "state": "missing"})
            continue
        if os.path.getsize(full) != f["size"]:
            rows.append({"path": f["path"], "state": "size"})
            continue
        if not size_only and "sha256:" + digests(full)["sha256"] != f["sha256"]:
            rows.append({"path": f["path"], "state": "changed"})
            continue
        rows.append({"path": f["path"], "state": "ok"})
    bad = [r for r in rows if r["state"] != "ok"]
    return {"ok": not bad, "files": len(rows),
            "missing": sum(1 for r in rows if r["state"] == "missing"),
            "changed": sum(1 for r in rows if r["state"] in ("changed", "size")), "rows": rows}


def sha256sums(manifest: Dict[str, Any]) -> str:
    """The list in the form ``sha256sum -c`` reads (``<hex>  <path>``)."""
    return "".join(f"{f['sha256'].split(':', 1)[1]}  {f['path']}\n" for f in manifest.get("files") or [])


#: SPDX-like licences of the EM files → Zenodo's licence ids
_ZENODO_LICENCES = {"CC-BY-4.0": "cc-by-4.0", "CC BY 4.0": "cc-by-4.0", "CC-BY-SA-4.0": "cc-by-sa-4.0",
                    "CC BY-SA 4.0": "cc-by-sa-4.0", "CC0-1.0": "cc0-1.0", "CC0": "cc0-1.0",
                    "CC-BY-NC-4.0": "cc-by-nc-4.0", "CC-BY-NC-SA-4.0": "cc-by-nc-sa-4.0"}


def deposit_copy(em_json: str, target: str) -> Dict[str, Any]:
    """The em.json to deposit: ``em_json`` without its working notes, written in
    ``target`` (another path: the study's file is never touched). → ``{path,
    size, md5, sha256, notes}``, for ``zenodo_deposit(copy=…)``."""
    from ..dissemination import notes_out_of_emjson
    if os.path.exists(target) and os.path.samefile(em_json, target):
        raise ValueError("the copy to deposit cannot be the study's own file")
    with open(em_json, encoding="utf-8") as fh:
        doc, n = notes_out_of_emjson(json.load(fh))
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)
    dg = _digests(target)
    return {"path": target, "size": os.path.getsize(target), "md5": f"md5:{dg['md5']}",
            "sha256": f"sha256:{dg['sha256']}", "notes": n}


def zenodo_deposit(manifest: Dict[str, Any], *, description: Optional[str] = None,
                   keywords: Iterable[str] = ("Extended Matrix", "stratigraphy", "3D"),
                   publication_date: Optional[str] = None,
                   include_notes: bool = False,
                   copy: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The FORM of a Zenodo deposit for a fixed version — no network call
    (Zenodo's deposit API: ``metadata`` with ``upload_type: dataset``,
    ``creators [{name, orcid}]``, ``license``, ``version``; the files with
    their md5, which Zenodo lists, and their sha256). The files under embargo
    are not in it (they are in the manifest's ``withheld``); the em.json is
    named first. → ``{metadata, files, notes}``.

    ``include_notes`` (MICRO-COL8, :data:`s3dgraphy.dissemination.INCLUDE_NOTES`):
    the working notes of the study are deposited only when asked. When the
    em.json has some and they are not asked for, the file to deposit is
    ``copy``, what :func:`deposit_copy` made; without it the em.json is NOT
    among ``files`` but in ``to_prepare``, so that no note leaves by oversight."""
    study = manifest.get("study") or {}
    version = study.get("version") or {}
    creators = []
    for a in study.get("authors") or []:
        if a.get("kind") == "ai" or not a.get("name"):
            continue
        c = {"name": a["name"]}
        orcid = str(a.get("orcid") or "")
        if orcid and orcid != "noorcid":
            c["orcid"] = orcid.rsplit("/", 1)[-1]
        creators.append(c)
    lic = str(study.get("license") or "")
    meta = {"upload_type": "dataset",
            "title": f"{study.get('title') or 'Extended Matrix study'}"
                     + (f" (v{version['number']})" if version.get("number") else ""),
            "creators": creators,
            "description": description or (
                f"An Extended Matrix study, fixed version {study.get('pin_id') or ''}: the graph "
                f"({study.get('em_json')}) and the {manifest['totals']['files']} files it cites, "
                f"each with its sha256 (the list: em-fixed-version.json)."),
            "version": str(version.get("number") or ""),
            "license": _ZENODO_LICENCES.get(lic, lic.lower() or None),
            "keywords": list(keywords),
            "publication_date": publication_date or (manifest.get("pinned_at") or _now())[:10]}
    meta = {k: v for k, v in meta.items() if v not in (None, "", [])}
    em = study.get("em_json")
    files = sorted(manifest.get("files") or [], key=lambda f: (f["path"] != em, f["path"]))
    out_files = [{"filename": f["path"], "size": f["size"], "checksum": f["md5"], "sha256": f["sha256"]}
                 for f in files]
    notes = []
    to_prepare = []
    if manifest.get("notes") and not include_notes:
        n = manifest["notes"]
        out_files = [f for f in out_files if f["filename"] != em]
        if copy:
            out_files.insert(0, {"filename": em, "size": copy["size"], "checksum": copy["md5"],
                                 "sha256": copy["sha256"], "source": copy["path"]})
            notes.append(f"{n} working notes are not in the deposit: its em.json is a copy without them, "
                         f"with a sha256 of its own")
        else:
            to_prepare.append({"filename": em, "why": "working_notes", "notes": n})
            notes.append(f"{n} working notes are in the em.json: deposit a copy without them "
                         f"(deposit_copy), or ask for them (include_notes)")
    if manifest.get("withheld"):
        notes.append(f"{len(manifest['withheld'])} files under embargo are not in the deposit")
    if manifest.get("not_here"):
        notes.append(f"{len(manifest['not_here'])} cited files are not on this computer")
    if manifest["totals"].get("outside_project"):
        notes.append(f"{manifest['totals']['outside_project']} files are outside the project folder")
    if not creators:
        notes.append("no creator: the study names no author")
    return {"metadata": meta, "files": out_files, "notes": notes,
            **({"to_prepare": to_prepare} if to_prepare else {})}


def write(manifest: Dict[str, Any], folder: str, *, name: str = "em-fixed-version") -> Dict[str, str]:
    """Write ``<name>.json`` and ``SHA256SUMS`` into ``folder``."""
    os.makedirs(folder, exist_ok=True)
    j = os.path.join(folder, f"{name}.json")
    with open(j, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)
    s = os.path.join(folder, "SHA256SUMS")
    with open(s, "w", encoding="utf-8") as fh:
        fh.write(sha256sums(manifest))
    return {"json": j, "sha256sums": s}
