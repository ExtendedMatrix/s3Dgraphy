"""LF1 point 1 · the standard tree HAS A VERSION.

Decided by E.D. (26 Dec 2026, 11:52): «l'albero delle cartelle è uno standard
con una versione. Potrà cambiare: lo studio dichiara quale versione segue, e un
file che dichiara la versione vecchia si ritrova lo stesso. Le forme numerate
(``06_EM``, ``05_RB``, ``07_SB`` della Basilica) si riconoscono.»

* The versions are DATA (``JSON_config/em_project_tree_versions.json``): a
  new version is a new entry there, not code. Each says which folders it has
  and, in ``moved``, where the folders of the version before it went.
* A study declares the version it follows in its em.json header,
  ``header.project_tree = {"version": "2"}``; without a declaration it follows
  the current one (:func:`declared_version` says which and whether it was
  written).
* A folder is RECOGNISED (:func:`recognise`): which top folder of it is which
  folder of the tree, plainly named (``EM``) or numbered (``06_EM``), and how
  far it is from a version (:func:`distance`).
* A path written under an old version is TRANSLATED to the new one
  (:func:`translate`), and a path of the tree is mapped onto the folder's real
  names (:func:`actual_path`: ``RB/x.glb`` → ``05_RB/x.glb``).

:mod:`s3dgraphy.project_tree` keeps the tree of today (``STANDARD_DIRS``,
which is version ``current`` — a test keeps the two equal) and uses
:func:`recognise` to find a numbered project. Reads only, except
:func:`create`, which delegates to the one creator there is.
"""

from __future__ import annotations

import copy
import json
import os
import re
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional, Tuple

#: the key of the declaration in the em.json header
HEADER_KEY = "project_tree"
_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "JSON_config", "em_project_tree_versions.json")


class TreeVersionError(ValueError):
    """A version that the data does not have."""


@lru_cache(maxsize=1)
def _load() -> Dict[str, Any]:
    with open(_DATA, encoding="utf-8") as fh:
        return json.load(fh)


def versions_data(data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The whole table of versions (a copy). ``data`` replaces the shipped one
    (a test, a community that reads another table)."""
    return copy.deepcopy(data if data is not None else _load())


def current_version(data: Optional[Dict[str, Any]] = None) -> str:
    """The id of the version a study with no declaration follows."""
    return str(versions_data(data)["current"])


def version(vid: Optional[str] = None, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """One version (``None`` → the current one); a version the table does not
    have is refused, with the ones it has."""
    table = versions_data(data)
    vid = str(vid) if vid not in (None, "") else str(table["current"])
    for v in table["versions"]:
        if str(v["id"]) == vid:
            return v
    raise TreeVersionError(f"the tree has no version {vid!r}: it has "
                           f"{[v['id'] for v in table['versions']]}")


def version_ids(data: Optional[Dict[str, Any]] = None) -> List[str]:
    return [str(v["id"]) for v in versions_data(data)["versions"]]


def dirs_of(vid: Optional[str] = None, data: Optional[Dict[str, Any]] = None) -> List[Tuple[str, str]]:
    """``[(rel, what)]`` of a version, in the order of the tree."""
    return [(d["rel"], d.get("what", "")) for d in version(vid, data)["dirs"]]


def top_names(vid: Optional[str] = None, data: Optional[Dict[str, Any]] = None) -> List[str]:
    """The top folders of a version (``EM``, ``RB`` …), in order."""
    out: List[str] = []
    for rel, _ in dirs_of(vid, data):
        top = rel.split("/", 1)[0]
        if top not in out:
            out.append(top)
    return out


# ── the declaration ──────────────────────────────────────────────────────────

def _header_of(study: Any) -> Dict[str, Any]:
    if isinstance(study, dict):
        return study.get("header") if isinstance(study.get("header"), dict) else study
    header = getattr(study, "header", None)
    return header if isinstance(header, dict) else {}


def declared_version(study: Any, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Which version of the tree a study follows: ``{version, declared,
    known}``. ``study`` is a Container, an em.json document or its header.
    ``declared`` False → nothing was written and the current version is
    meant; ``known`` False → the file declares a version this library does not
    have (a newer one): it is said, and the current one is used to look."""
    block = _header_of(study).get(HEADER_KEY)
    vid = str(block.get("version")) if isinstance(block, dict) and block.get("version") else ""
    if not vid:
        return {"version": current_version(data), "declared": False, "known": True}
    known = vid in version_ids(data)
    return {"version": vid if known else current_version(data), "declared": True,
            "known": known, **({} if known else {"written": vid})}


def declare_version(container: Any, vid: Optional[str] = None,
                    data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Write ``header.project_tree.version`` on a container (``None`` → the
    current version). Refuses a version the table does not have."""
    v = version(vid, data)
    header = getattr(container, "header", None)
    if not isinstance(header, dict):
        header = {}
        container.header = header
    block = dict(header.get(HEADER_KEY) or {})
    block["version"] = str(v["id"])
    header[HEADER_KEY] = block
    return block


# ── recognising a folder ─────────────────────────────────────────────────────

def _numbered_re(data: Optional[Dict[str, Any]] = None):
    spec = versions_data(data).get("numbered") or {}
    flags = re.I if spec.get("case_insensitive", True) else 0
    return re.compile(spec.get("pattern") or r"^(?P<number>\d{1,3}[a-z]?)[ _.-]+(?P<name>.+)$", flags)


def match_top(name: str, canonical: str, data: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """``"plain"`` when ``name`` IS ``canonical`` (case-insensitive),
    ``"numbered"`` when it is a numbered form of it (``06_EM``), else None."""
    if name.lower() == canonical.lower():
        return "plain"
    m = _numbered_re(data).match(name)
    if m and m.group("name").strip().lower() == canonical.lower():
        return "numbered"
    return None


def _listdir(root: str) -> List[str]:
    try:
        return sorted(e.name for e in os.scandir(root) if e.is_dir() and not e.name.startswith("."))
    except OSError:
        return []


def recognise(root: str, vid: Optional[str] = None,
              data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Which folder of ``root`` is which folder of the tree.

    → ``{root, version, mapping: {canonical rel: actual rel or None},
    numbered: [canonical tops written numbered], ambiguous: {top: [names]}}``.
    A plain name wins over a numbered one; two numbered candidates for one
    top (``05_RB`` and ``08_RB``) are ``ambiguous`` and the first is used.
    Sub-folders (``EM/DosCo``) are looked for inside the actual top folder,
    plainly or numbered. Reads only."""
    root = os.path.abspath(os.path.expanduser(root))
    v = version(vid, data)
    names = _listdir(root)
    tops: Dict[str, Optional[str]] = {}
    numbered: List[str] = []
    ambiguous: Dict[str, List[str]] = {}
    for top in top_names(v["id"], data):
        plain = [n for n in names if match_top(n, top, data) == "plain"]
        num = [n for n in names if match_top(n, top, data) == "numbered"]
        if plain:
            tops[top] = plain[0]
        elif num:
            tops[top] = num[0]
            numbered.append(top)
            if len(num) > 1:
                ambiguous[top] = num
        else:
            tops[top] = None
    mapping: Dict[str, Optional[str]] = {}
    for rel, _ in dirs_of(v["id"], data):
        parts = rel.split("/")
        actual = tops.get(parts[0])
        if actual is None:
            mapping[rel] = None
            continue
        here = actual
        for sub in parts[1:]:
            subs = _listdir(os.path.join(root, *here.split("/")))
            hit = next((n for n in subs if match_top(n, sub, data) == "plain"), None) or \
                next((n for n in subs if match_top(n, sub, data) == "numbered"), None)
            if hit is None:
                here = None
                break
            here = f"{here}/{hit}"
        mapping[rel] = here
    return {"root": root, "version": str(v["id"]), "mapping": mapping,
            "numbered": numbered, "ambiguous": ambiguous}


def em_folder(root: str, data: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """The actual ``EM`` folder of a project (``EM`` or ``06_EM``), absolute,
    or None."""
    rel = recognise(root, data=data)["mapping"].get("EM")
    return os.path.join(os.path.abspath(root), *rel.split("/")) if rel else None


def is_em_folder_name(name: str, data: Optional[Dict[str, Any]] = None) -> bool:
    """``EM`` or a numbered form of it (``06_EM``)."""
    return match_top(name, "EM", data) is not None


def distance(root: str, vid: Optional[str] = None,
             data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """How far ``root`` is from a version of the tree.

    → ``{version, standard, missing_dirs, missing_files, numbered, renamed:
    {canonical: actual}, extra_dirs, ambiguous, score}``. ``standard`` is True
    when every folder is there under its plain name and nothing is missing;
    a numbered folder is RECOGNISED (it is in ``renamed``) and not missing,
    but the tree is then not ``standard``. ``extra_dirs`` are the top folders
    the version does not know (kept as they are: they are the study's). The
    ``score`` is the number of differences (0 = the tree itself)."""
    rec = recognise(root, vid, data)
    v = version(rec["version"], data)
    missing = [rel for rel, act in rec["mapping"].items() if act is None]
    renamed = {rel: act for rel, act in rec["mapping"].items() if act and act != rel}
    known = {a.split("/", 1)[0] for a in rec["mapping"].values() if a}
    extra = [n for n in _listdir(rec["root"]) if n not in known]
    missing_files = [f for f in v.get("files") or [] if not os.path.isfile(os.path.join(rec["root"], f))]
    return {"version": rec["version"], "standard": not missing and not renamed,
            "missing_dirs": missing, "missing_files": missing_files,
            "numbered": rec["numbered"], "renamed": renamed, "extra_dirs": extra,
            "ambiguous": rec["ambiguous"],
            "score": len(missing) + len(renamed) + len(missing_files)}


def guess_version(root: str, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The version a folder that declares nothing is closest to: the one with
    the fewest missing folders, the current one on a tie. → ``{version,
    deduced: True, distances: {id: score}}``."""
    cur = current_version(data)
    scores = {vid: len(distance(root, vid, data)["missing_dirs"]) for vid in version_ids(data)}
    best = min(scores.values())
    vid = cur if scores.get(cur) == best else next(v for v, s in scores.items() if s == best)
    return {"version": vid, "deduced": True, "distances": scores}


# ── paths across versions and names ─────────────────────────────────────────

def _chain(from_vid: str, to_vid: str, data: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """The versions after ``from_vid`` up to ``to_vid``, in order."""
    out: List[Dict[str, Any]] = []
    here = version(to_vid, data)
    while str(here["id"]) != str(from_vid):
        out.append(here)
        prev = here.get("previous")
        if prev in (None, ""):
            raise TreeVersionError(f"version {to_vid!r} does not descend from {from_vid!r}")
        here = version(prev, data)
    return list(reversed(out))


def translate(rel: str, from_vid: str, to_vid: Optional[str] = None,
              data: Optional[Dict[str, Any]] = None) -> str:
    """A path written under version ``from_vid`` as version ``to_vid`` writes
    it (``None`` → current): every ``moved`` entry on the way is applied to
    the longest matching folder prefix. A path whose folders did not move is
    returned as it is. Going BACK (from a newer to an older version) applies
    the moves in reverse."""
    to_vid = str(to_vid) if to_vid else current_version(data)
    from_vid = str(from_vid)
    text = str(rel or "").replace("\\", "/")
    if from_vid == to_vid:
        return text
    try:
        steps = [(v.get("moved") or {}) for v in _chain(from_vid, to_vid, data)]
    except TreeVersionError:
        steps = [{new: old for old, new in (v.get("moved") or {}).items()}
                 for v in reversed(_chain(to_vid, from_vid, data))]
    for moved in steps:
        for old in sorted(moved, key=len, reverse=True):
            if text == old or text.startswith(old.rstrip("/") + "/"):
                text = moved[old].rstrip("/") + text[len(old.rstrip("/")):]
                break
    return text


def actual_path(rel: str, root: str, vid: Optional[str] = None,
                data: Optional[Dict[str, Any]] = None) -> str:
    """A path of the tree (``RB/LOD1/x.glb``) as it is in THIS folder
    (``05_RB/LOD1/x.glb`` in the Basilica): the longest folder of the tree
    that prefixes it is replaced by its real name. Unchanged when the folder
    is not there."""
    text = str(rel or "").replace("\\", "/")
    mapping = recognise(root, vid, data)["mapping"]
    for canon in sorted(mapping, key=len, reverse=True):
        act = mapping[canon]
        if act and (text == canon or text.startswith(canon + "/")):
            return act + text[len(canon):]
    return text


def canonical_path(actual: str, root: str, vid: Optional[str] = None,
                   data: Optional[Dict[str, Any]] = None) -> str:
    """The reverse of :func:`actual_path`: ``05_RB/x.glb`` → ``RB/x.glb``."""
    text = str(actual or "").replace("\\", "/")
    mapping = recognise(root, vid, data)["mapping"]
    for canon, act in sorted(mapping.items(), key=lambda kv: len(kv[1] or ""), reverse=True):
        if act and (text == act or text.startswith(act + "/")):
            return canon + text[len(act):]
    return text


# ── creating ────────────────────────────────────────────────────────────────

def create(parent: str, name: str, *, vid: Optional[str] = None, licence: str = "CC BY 4.0",
           existing_ok: bool = False, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A new project with the folders of version ``vid`` (``None`` → current),
    by :func:`s3dgraphy.project_tree.create_project` (one creator). An existing
    folder is never touched unless ``existing_ok``, and then only what is
    missing is added. → ``{root, made, kept, version}``."""
    from .. import project_tree as PT
    v = version(vid, data)
    dirs = tuple((d["rel"], d.get("what", "")) for d in v["dirs"])
    out = PT.create_project(parent, name, licence=licence, existing_ok=existing_ok, dirs=dirs)
    out["version"] = str(v["id"])
    return out


def standard_dirs_of_current() -> Tuple[Tuple[str, str], ...]:
    """The current version's folders as :data:`project_tree.STANDARD_DIRS`
    writes them (the test that keeps the two equal reads this)."""
    return tuple(dirs_of())


def iter_tops(root: str, data: Optional[Dict[str, Any]] = None) -> Iterable[Tuple[str, str]]:
    """``(canonical top, actual name)`` of the tops that are there."""
    rec = recognise(root, data=data)
    for canon, act in rec["mapping"].items():
        if "/" not in canon and act:
            yield canon, act
