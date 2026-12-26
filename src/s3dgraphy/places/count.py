"""LF1 point 3 · IN HOW MANY PLACES each file is.

E.D. (26 Dec 2026, 11:55): «un file è al sicuro quando sta in almeno due
luoghi, di cui uno fuori dal computer. Due cartelle sullo stesso disco sono un
luogo solo. Le versioni che si possono rifare dal loro master non fanno
scattare l'avviso. OneDrive conta come luogo fuori dal computer, ma si dice
"sincronizzato": protegge dal guasto del disco, non dalla cancellazione. La
prima cosa che l'Archivio dice è quanti file stanno in un solo luogo.»

:func:`file_places` answers, for every FINGERPRINT the study names (the same
bytes named by several resources are one file), the places that hold it, when
each was verified and HOW:

* ``bytes``    — the sha256 of the bytes there is the file's, read now (a
                 local file hashed; a room's store answering for the sha256,
                 which is content-addressed);
* ``size``     — the size there is the recorded one (a stat, never a read: a
                 cloud placeholder is never downloaded by this);
* ``present``  — the file is there and there is nothing to compare it with;
* ``declared`` — only an address written in the graph, not asked.

THE PLACES. A place is not a path:

* two paths on the same VOLUME are one place; a volume is recognised by its
  identity (macOS: the volume UUID ``diskutil`` gives; elsewhere the device),
  not by where it is mounted, so an external disk is the same place under
  ``/Volumes/LaCie`` and ``/Volumes/LaCie 1``;
* a folder synchronised by OneDrive (iCloud, Dropbox…) is TWO places — the
  disk and the cloud — and the cloud is said ``synced``; a placeholder whose
  bytes are only in the cloud is not a copy on the disk (it does not count
  there), and is never read;
* a room's store, a bucket, an archive are places off the computer; a web
  page or somebody's NAS is a reference (listed, never counted: we do not
  answer for it).

THE CLASSES. ``master``, ``survey``, ``document`` and ``other`` are kept for
themselves; ``remakeable`` (a distribution, a variant in ``versions/``, a
``<model>@<use>`` name) is remade from its master and never raises the warning.

SAFE = at least two counted places, one of them off the computer (an external
disk, a room, a bucket, an archive, a synchronised cloud). Pure I/O on the
local disk; the node is a callable, so this module never opens a socket.
"""

from __future__ import annotations

import datetime
import hashlib
import os
import plistlib
import re
import subprocess
import sys
import urllib.parse
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from . import roles as R

HOW = ("bytes", "size", "present", "declared")
CLASSES = ("master", "survey", "document", "remakeable", "other")

#: macOS (File Provider: OneDrive in ~/Library/CloudStorage): a dataless file,
#: measured by EMStudio's bridge on this Mac (st_flags 0x40000060, st_blocks 0);
#: Windows: OFFLINE / RECALL_ON_OPEN / RECALL_ON_DATA_ACCESS
_SF_DATALESS = 0x40000000
_WIN_CLOUD_ATTRS = 0x1000 | 0x40000 | 0x400000
_DOC_EXT = (".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".doc", ".docx", ".odt",
            ".txt", ".md", ".xlsx", ".csv", ".heic", ".webp")
_EXTERNAL_MOUNTS = ("/Volumes/", "/media/", "/mnt/", "/run/media/")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def is_cloud_placeholder(path: str) -> bool:
    """A file whose bytes are only in a cloud, from a stat — never a read
    (a read would download it). The rule of EMStudio's bridge
    (``_is_cloud_placeholder``), here so that every tool counts alike."""
    try:
        st = os.stat(path)
    except (OSError, ValueError):
        return False
    import stat as _stat
    if not _stat.S_ISREG(st.st_mode):
        return False
    attrs = getattr(st, "st_file_attributes", 0) or 0
    flags = getattr(st, "st_flags", 0) or 0
    if attrs & _WIN_CLOUD_ATTRS or flags & _SF_DATALESS:
        return True
    blocks = getattr(st, "st_blocks", None)
    return bool(blocks == 0 and st.st_size > 0 and R.cloud_provider(path))


# ── volumes ─────────────────────────────────────────────────────────────────

_VOLUMES: Dict[int, Dict[str, Any]] = {}


def _mount_of(path: str) -> str:
    p = os.path.abspath(path)
    while not os.path.ismount(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return p


def volume_of(path: str) -> Dict[str, Any]:
    """The VOLUME a path is on: ``{id, internal, label, mount}``. ``id`` is
    the volume's identity — on macOS its UUID (``diskutil info``), elsewhere
    ``dev:<st_dev>`` — so the same external disk is one place whatever its
    mount point. ``internal`` False for a removable or external disk (off the
    computer). Cached per device."""
    try:
        dev = os.stat(path).st_dev
    except OSError:
        return {"id": "unknown", "internal": True, "label": "", "mount": ""}
    if dev in _VOLUMES:
        return dict(_VOLUMES[dev])
    mount = _mount_of(path)
    vid, internal, label = f"dev:{dev}", None, os.path.basename(mount) or mount
    if sys.platform == "darwin":
        try:
            raw = subprocess.run(["diskutil", "info", "-plist", mount], capture_output=True,
                                 timeout=10, check=False).stdout
            info = plistlib.loads(raw) if raw else {}
        except Exception:  # noqa: BLE001 — no diskutil: the device stands in
            info = {}
        uuid = info.get("VolumeUUID") or info.get("DiskUUID")
        if uuid:
            vid = f"uuid:{uuid}"
        if "Internal" in info:
            internal = bool(info.get("Internal")) and not bool(info.get("RemovableMedia")) \
                and not bool(info.get("Ejectable"))
        label = info.get("VolumeName") or label
    if internal is None:
        internal = not any(mount.startswith(m) for m in _EXTERNAL_MOUNTS)
    out = {"id": vid, "internal": internal, "label": label, "mount": mount}
    _VOLUMES[dev] = out
    return dict(out)


# ── classes ─────────────────────────────────────────────────────────────────

def file_class(node: Any, locator: str = "") -> str:
    """``master``, ``survey``, ``document``, ``remakeable`` or ``other``:
    the declared tier first (``distribution`` → remakeable, ``master`` →
    master), then the place in the tree (a variant in ``versions/`` or named
    ``<model>@…`` → remakeable; ``DosCo`` or a document's extension →
    document; ``RB`` → survey)."""
    from ..project_tree import parse_variant_name
    d = getattr(node, "data", None) or {}
    tier = str(d.get("tier") or "")
    if tier == "distribution":
        return "remakeable"
    if tier == "master":
        return "master"
    text = str(locator or d.get("url") or "").replace("\\", "/")
    parts = [p for p in text.split("/") if p]
    low = [p.lower() for p in parts]
    if parts and (parse_variant_name(parts[-1]) or "versions" in low[:-1]):
        return "remakeable"
    if any(p.endswith("dosco") for p in low[:-1]) or getattr(node, "node_type", "") == "document" \
            or (parts and low[-1].endswith(_DOC_EXT)):
        return "document"
    if any(p == "rb" or p.endswith("_rb") for p in low[:-1]):
        return "survey"
    return "other"


# ── the count ───────────────────────────────────────────────────────────────

def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _disk_path(locator: str, bases: List[str]) -> Optional[str]:
    from ..resources.locate import local_candidates
    from ..resources.resolver import parse_blend_locator
    look = locator
    if look.startswith("blend://"):
        parsed = parse_blend_locator(look)
        look = parsed[0] if parsed else ""
    if not look:
        return None
    for cand in local_candidates(look, bases):
        if os.path.isfile(cand) or os.path.isdir(cand):
            return cand
    return None


def file_places(study: Any, *, em_json: Optional[str] = None,
                project_root: Optional[str] = None, base_dirs: Iterable[str] = (),
                check: str = "size",
                hasher: Optional[Callable[[str], str]] = None,
                node_has: Optional[Callable[[str, str, str], Optional[bool]]] = None,
                volume_fn: Optional[Callable[[str], Dict[str, Any]]] = None,
                cloud_fn: Optional[Callable[[str], bool]] = None,
                places: Optional[Dict[str, Any]] = None,
                max_hash_bytes: int = 8 << 30,
                now: Optional[str] = None) -> Dict[str, Any]:
    """For every fingerprint of a study, its places. → ``{files: [...],
    summary: {...}}`` (:func:`summarise`).

    ``check``: ``declared`` (only the addresses, nothing asked), ``size``
    (stat the local files and compare the recorded size; the default — it
    never reads bytes), ``bytes`` (hash the local files too, within
    ``max_hash_bytes``; a file beyond the budget falls back to ``size``).
    ``node_has(node, room, hex) -> bool | None`` asks a room's store (None =
    not asked: the store address stays ``declared``). ``volume_fn`` and
    ``cloud_fn`` replace :func:`volume_of` and :func:`is_cloud_placeholder`
    (tests, a tool that knows better). ``places`` is :func:`roles.study_places`
    (computed when not given), whose roles each place carries.

    A file: ``{key, sha256, size, class, resources, names, places: [{id, kind,
    role, where, how, verified_at, off_computer, synced?}], references,
    count, off_computer, safe, remakeable, note?}``. A resource with no
    fingerprint is a file of its own (``key`` its id, ``sha256`` '')."""
    if check not in ("declared", "size", "bytes"):
        raise ValueError("check must be declared, size or bytes")
    from ..project_tree import find_project_root, search_bases
    from ..resources.locate import sha256_hex
    stamp = now or _now()
    hasher = hasher or _sha256_file
    volume_fn = volume_fn or volume_of
    cloud_fn = cloud_fn or is_cloud_placeholder
    root = os.path.abspath(project_root) if project_root else (
        find_project_root(em_json) if em_json else None)
    em_dir = os.path.dirname(os.path.abspath(em_json)) if em_json else None
    bases = ([em_dir] if em_dir else []) + (search_bases(root) if root else []) + \
        [b for b in base_dirs if b]
    places = places or R.study_places(study, em_json=em_json, project_root=root)
    room_roles = {p["id"]: p["role"] for p in places.get("places") or []}
    budget = [max_hash_bytes]
    hashed: Dict[str, str] = {}

    files: Dict[str, Dict[str, Any]] = {}
    for node in R._resources(study):
        d = getattr(node, "data", None) or {}
        hexd = sha256_hex(d.get("checksum"))
        locs = R._locators(node)
        if not hexd:
            for loc in locs:
                s = R.store_of(loc)
                if s:
                    hexd = s["sha256"]
                    break
        if not locs and not hexd:
            continue                        # a set of files: its members count
        key = f"sha256:{hexd}" if hexd else f"id:{node.node_id}"
        size = d.get("size_bytes")
        size = int(size) if isinstance(size, (int, float)) and size > 0 else None
        f = files.setdefault(key, {"key": key, "sha256": f"sha256:{hexd}" if hexd else "",
                                   "size": size, "class": None, "resources": [], "names": [],
                                   "_places": {}, "references": []})
        f["size"] = f["size"] or size
        f["resources"].append(node.node_id)
        nm = str(getattr(node, "name", "") or "")
        if nm and nm not in f["names"]:
            f["names"].append(nm)
        cls = file_class(node, locs[0] if locs else "")
        # the surest class wins: a master named twice stays a master
        order = {c: i for i, c in enumerate(CLASSES)}
        if f["class"] is None or order[cls] < order[f["class"]]:
            f["class"] = cls
        for loc in locs:
            _place_one(f, loc, node=node, hexd=hexd, root=root, bases=bases, check=check,
                       hasher=hasher, hashed=hashed, budget=budget, node_has=node_has,
                       volume_fn=volume_fn, cloud_fn=cloud_fn, room_roles=room_roles,
                       places=places, stamp=stamp)
    out = []
    for f in files.values():
        pl = list(f.pop("_places").values())
        counted = [p for p in pl if p.get("counts")]
        f["places"] = sorted(pl, key=lambda p: (not p.get("counts"), p["id"]))
        f["count"] = len(counted)
        f["off_computer"] = sum(1 for p in counted if p["off_computer"])
        f["safe"] = f["count"] >= 2 and f["off_computer"] >= 1
        f["remakeable"] = f["class"] == "remakeable"
        f["synced_only"] = f["safe"] and all(p.get("synced") for p in counted if p["off_computer"])
        verified = [p for p in counted if p["how"] != "declared"]
        f["certainty"] = "verified" if counted and len(verified) == len(counted) else (
            "partly_declared" if verified else ("declared" if counted else "none"))
        out.append(f)
    out.sort(key=lambda f: (f["safe"] or f["remakeable"], f["count"], f["key"]))
    return {"files": out, "summary": summarise(out), "places": places, "checked_at": stamp,
            "check": check}


def _role_for(place_id: str, kind: str, *, inside: bool, room_roles: Dict[str, str],
              places: Dict[str, Any], resource_id: str) -> str:
    if inside:
        role = R.role_of("folder", places, resource_id)
        return role or "other"
    role = R.role_of(place_id, places, resource_id)
    if role:
        return role
    return R._DEFAULT_ROLE.get(kind, "reference")


def _place_one(f: Dict[str, Any], loc: str, *, node, hexd, root, bases, check, hasher, hashed,
               budget, node_has, volume_fn, cloud_fn, room_roles, places, stamp) -> None:
    kind = R.address_kind(loc)
    rid = node.node_id
    d = getattr(node, "data", None) or {}
    checked = {a.get("locator"): a for a in d.get("addresses") or [] if isinstance(a, dict)}
    a = checked.get(loc) or {}
    declared_at = a.get("checked_at") if a.get("ok") is True else None

    def put(pid: str, row: Dict[str, Any]) -> None:
        old = f["_places"].get(pid)
        rank = {h: i for i, h in enumerate(HOW)}
        if old is None or (row.get("counts") and not old.get("counts")) or \
                (row.get("counts") == old.get("counts") and rank[row["how"]] < rank[old["how"]]):
            f["_places"][pid] = row

    if kind == "node_store":
        s = R.store_of(loc)
        pid = f"room:{s['node']}|{s['room']}"
        has = None
        if node_has is not None:
            try:
                has = node_has(s["node"], s["room"], s["sha256"])
            except Exception:  # noqa: BLE001 — an unreachable node: not asked
                has = None
        if has is False:
            put(pid, {"id": pid, "kind": "room", "where": f"{s['node']} · {s['room']}",
                      "how": "bytes", "verified_at": stamp, "off_computer": True, "counts": False,
                      "role": _role_for(pid, "room", inside=False, room_roles=room_roles,
                                        places=places, resource_id=rid),
                      "note": "the room's store does not have these bytes"})
            return
        put(pid, {"id": pid, "kind": "room", "where": f"{s['node']} · {s['room']}",
                  "how": "bytes" if has else "declared",
                  "verified_at": stamp if has else declared_at, "off_computer": True, "counts": True,
                  "role": _role_for(pid, "room", inside=False, room_roles=room_roles,
                                    places=places, resource_id=rid)})
        return
    if kind in ("web", "share"):
        host = urllib.parse.urlsplit(loc).netloc
        f["references"].append({"locator": loc, "kind": kind, "where": host})
        return
    if kind in ("cloud", "bucket", "archive"):
        p = R.place_of_address(loc)
        role = _role_for(p["id"], p["kind"], inside=False, room_roles=room_roles, places=places,
                         resource_id=rid)
        row = {"id": p["id"], "kind": p["kind"], "where": p.get("where", ""), "how": "declared",
               "verified_at": declared_at, "off_computer": True, "counts": True, "role": role}
        if kind == "cloud":
            row["synced"] = True
        put(p["id"], row)
        return
    if kind != "disk":
        return
    path = _disk_path(loc, bases)
    if path is None:
        return
    inside = bool(root) and os.path.abspath(path).startswith(root.rstrip(os.sep) + os.sep)
    prov = R.cloud_provider(path)
    if os.path.isfile(path) and cloud_fn(path):
        # the bytes are only in the cloud: the disk holds a name, not a copy
        if prov:
            pid = f"cloud:{prov}"
            st_size = os.stat(path).st_size
            how = "size" if f["size"] and st_size == f["size"] else "present"
            put(pid, {"id": pid, "kind": "cloud", "where": prov, "how": how, "verified_at": stamp,
                      "off_computer": True, "counts": True, "synced": True,
                      "role": _role_for(pid, "cloud", inside=False, room_roles=room_roles,
                                        places=places, resource_id=rid),
                      "note": "only in the cloud here: a placeholder on the disk, not counted there"})
        return
    from ..resources.locate import is_empty_copy, sha256_hex
    if os.path.isfile(path) and is_empty_copy(path):
        f.setdefault("note", f"an empty copy at {path}: not counted")
        return
    vol = volume_fn(path)
    pid = f"volume:{vol['id']}"
    how, differs = "present", False
    # a set of files, a tree, a datablock: the digest and the size are of the
    # whole (its members, the structure), not of the entry point found here
    whole = str(d.get("packaging") or "") in ("file_set", "directory", "datablock") or \
        loc.startswith("blend://") or os.path.isdir(path)
    if os.path.isfile(path) and not whole:
        st_size = os.path.getsize(path)
        if check == "bytes" and f["sha256"] and st_size <= budget[0]:
            if path not in hashed:
                budget[0] -= st_size
                try:
                    hashed[path] = sha256_hex(hasher(path))
                except OSError:
                    hashed[path] = ""
            if hashed[path]:
                how = "bytes"
                differs = hashed[path] != f["sha256"].split(":", 1)[1]
        if how == "present" and check in ("size", "bytes") and f["size"]:
            how = "size"
            differs = st_size != f["size"]
        if check == "declared":
            how = "declared"
    elif check == "declared":
        how = "declared"
    row = {"id": pid, "kind": "volume", "where": vol.get("label") or vol.get("mount") or "",
           "mount": vol.get("mount", ""), "path": path, "how": how,
           "verified_at": stamp if how != "declared" else declared_at,
           "off_computer": not vol.get("internal", True), "counts": not differs,
           "role": _role_for(pid, "volume", inside=inside, room_roles=room_roles, places=places,
                             resource_id=rid)}
    if differs:
        row["note"] = "a file is here, but not these bytes (changed?)"
    put(pid, row)
    if prov and not differs:
        cid = f"cloud:{prov}"
        put(cid, {"id": cid, "kind": "cloud", "where": prov, "how": how,
                  "verified_at": row["verified_at"], "off_computer": True, "counts": True,
                  "synced": True,
                  "role": _role_for(cid, "cloud", inside=False, room_roles=room_roles,
                                    places=places, resource_id=rid),
                  "note": "synchronised: protects from a broken disk, not from a deletion"})


def summarise(files: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The study's line: how many files are in ONE place only (the first
    thing the Archive says), how many are safe, how many only on this
    computer, how many are safe only through a synchronised cloud, the
    remakeable ones set aside. → ``{files, single_place, nowhere, safe,
    at_risk, only_this_computer, synced_only, remakeable, by_class, by_place,
    sentence}``."""
    kept = [f for f in files if not f["remakeable"]]
    single = [f for f in kept if f["count"] == 1]
    nowhere = [f for f in kept if f["count"] == 0]
    safe = [f for f in kept if f["safe"]]
    only_here = [f for f in kept if f["count"] >= 1 and f["off_computer"] == 0]
    synced = [f for f in safe if f["synced_only"]]
    by_class: Dict[str, Dict[str, int]] = {}
    for f in files:
        row = by_class.setdefault(f["class"], {"files": 0, "safe": 0, "single_place": 0})
        row["files"] += 1
        row["safe"] += int(f["safe"])
        row["single_place"] += int(f["count"] == 1)
    by_place: Dict[str, int] = {}
    for f in files:
        for p in f["places"]:
            if p.get("counts"):
                by_place[p["id"]] = by_place.get(p["id"], 0) + 1
    at_risk = len(kept) - len(safe)
    sentence = (f"{len(single)} files in one place only"
                + (f", {len(nowhere)} in none" if nowhere else "")
                + f"; {len(safe)} of {len(kept)} safe (two places, one off the computer)"
                + (f", {len(synced)} of them only through a synchronised cloud" if synced else "")
                + (f"; {len(files) - len(kept)} remakeable versions not counted" if len(files) > len(kept) else ""))
    return {"files": len(files), "kept": len(kept), "single_place": len(single),
            "nowhere": len(nowhere), "safe": len(safe), "at_risk": at_risk,
            "only_this_computer": len(only_here), "synced_only": len(synced),
            "remakeable": len(files) - len(kept), "by_class": by_class, "by_place": by_place,
            "sentence": sentence}
