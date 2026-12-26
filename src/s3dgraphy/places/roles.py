"""LF1 point 2 · the ROLES of the places.

The policy (E.D., 26 Dec 2026, 11:52): the same bytes are worth the same
wherever they are; what changes is the role of the place —

=============  ==========================================================
``work``       the place of work: ONE per study; the new versions are born
               here (the project folder; the room on the institutional
               node; the room on a field node)
``other``      another place: it keeps the same bytes — redundancy, or work
               without a network (the disk once the study is in a room; a
               room rehydrated; a second node; an external disk)
``archive``    long-term custody, never modified (Zenodo with a DOI, from a
               fixed version)
``reference``  it is somewhere else and we do not answer for it (somebody
               else's NAS, another site)
=============  ==========================================================

DECLARED once per study, in the em.json header (``header.places``), with the
exception per resource; DEDUCED when nothing is written — and then every
deduced role says so (``declared: False`` and the ``reason``)::

    "places": {
      "work": "room",
      "places": [
        {"id": "room", "kind": "room", "node": "https://node.example", "room": "templu"},
        {"id": "folder", "kind": "folder", "where": "."},
        {"id": "disco-esterno", "kind": "volume", "volume": "6F1C…", "label": "LaCie"}
      ],
      "exceptions": [{"resource": "res_master_lod0", "work": "disco-esterno",
                      "why": "the 120 GB master lives on the external disk"}]
    }

The role of a declared place is ``work`` for the one named by ``work`` and
its own ``role`` (default ``other``) for the others. Nothing is written on the
nodes: the declaration is the study's, in its header (no datamodel change).

``residency`` alone is not enough: ``resident`` is today written both for a
copy on the disk and for one in the node's store. :func:`residency_detail`
says, for each address of a resource, what the written ``residency`` MEANS
there — read from the address, never rewritten — so the files that exist stay
as they are.
"""

from __future__ import annotations

import os
import re
import urllib.parse
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROLES = ("work", "other", "archive", "reference")
KINDS = ("folder", "room", "volume", "cloud", "bucket", "archive", "web", "share")
HEADER_KEY = "places"

#: the room's store: ``<node>/v1/rooms/<room>/asset/sha256:<hex>``
_STORE = re.compile(r"^(?P<node>https?://[^?#]+?)/v1/rooms/(?P<room>[^/]+)/asset/sha256:(?P<hex>[0-9a-f]{64})",
                    re.I)
#: an archive with a persistent identifier
_ARCHIVE = re.compile(r"^(?:https?://)?(?:www\.)?(?:zenodo\.org/(?:records?|record|doi)/|doi\.org/10\.|"
                      r"dx\.doi\.org/10\.|sandbox\.zenodo\.org/records?/)|^doi:10\.", re.I)
_SHARE = ("smb://", "afp://", "nfs://", "ftp://")
_CLOUD_SCHEMES = ("onedrive://", "icloud://", "dropbox://", "gdrive://")
_CLOUD_DIRS = ("/Library/CloudStorage/", "/Library/Mobile Documents/", "/Dropbox/", "\\OneDrive")


class PlacesError(ValueError):
    """A declaration that cannot be written; nothing was written."""


# ── what an address is ──────────────────────────────────────────────────────

def store_of(locator: str) -> Optional[Dict[str, str]]:
    """``{node, room, sha256}`` of a room's store address, else None."""
    m = _STORE.match(str(locator or "").strip())
    if not m:
        return None
    return {"node": m.group("node").rstrip("/"), "room": urllib.parse.unquote(m.group("room")),
            "sha256": m.group("hex").lower()}


def cloud_provider(path: str) -> Optional[str]:
    """``onedrive`` / ``icloud`` / ``dropbox`` / ``gdrive`` when a LOCAL path
    lies in a synchronised folder (``~/Library/CloudStorage/OneDrive-CNR/…``),
    else None. Reads the path only."""
    text = str(path or "")
    low = text.lower()
    if "/library/cloudstorage/" in low:
        tail = text[low.index("/library/cloudstorage/") + len("/library/cloudstorage/"):]
        name = tail.split("/", 1)[0].lower()
        for p in ("onedrive", "googledrive", "dropbox", "box", "icloud"):
            if name.startswith(p):
                return {"googledrive": "gdrive"}.get(p, p)
        return name.split("-", 1)[0] or "cloud"
    if "/library/mobile documents/" in low:
        return "icloud"
    if "/dropbox/" in low:
        return "dropbox"
    if "\\onedrive" in low or "/onedrive" in low:
        return "onedrive"
    return None


def address_kind(locator: str) -> str:
    """What an address is, from its text alone: ``node_store`` (a room's
    store), ``disk`` (a path: relative, absolute, ``file://``, ``blend://``),
    ``cloud`` (``onedrive://`` …), ``bucket`` (``s3://``), ``archive`` (Zenodo,
    a DOI), ``share`` (``smb://`` …), ``web`` (http), ``fingerprint`` (only
    ``sha256:…``), ``none``."""
    text = str(locator or "").strip()
    low = text.lower()
    if not text:
        return "none"
    if store_of(text):
        return "node_store"
    if _ARCHIVE.match(text):
        return "archive"
    if low.startswith(_CLOUD_SCHEMES):
        return "cloud"
    if low.startswith("s3://"):
        return "bucket"
    if low.startswith(_SHARE):
        return "share"
    if low.startswith(("http://", "https://")):
        return "web"
    if re.match(r"^(?:sha256:)?[0-9a-f]{64}$", low):
        return "fingerprint"
    return "disk"


#: what a written residency means at an address of each kind
_PRECISE = {
    ("node_store", "resident"): "in_room_store",
    ("disk", "resident"): "on_disk",
    ("cloud", "resident"): "in_synced_cloud",
    ("bucket", "resident"): "in_bucket",
    ("archive", "resident"): "archived",
}


def residency_detail(resource: Any) -> List[Dict[str, Any]]:
    """Every address of a resource with what its residency MEANS there:
    ``[{locator, kind, residency, precise, primary}]``. ``residency`` is what
    the file says (or what :meth:`ResourceNode.effective_residency` gives for
    the primary, when nothing was written), ``precise`` is read from the
    address: ``on_disk``, ``in_room_store``, ``in_synced_cloud``,
    ``in_bucket``, ``archived``, ``elsewhere`` (a reference). A disk path in a
    synchronised folder is ``on_disk`` with ``synced`` the provider. Nothing is
    written."""
    from ..resources.addresses import addresses
    out = []
    eff = None
    try:
        eff = resource.effective_residency()
    except Exception:  # noqa: BLE001 — a node-like without the method
        eff = None
    for a in addresses(resource):
        kind = address_kind(a["locator"])
        written = a.get("residency") or (eff if a.get("primary") else None)
        if kind in ("web", "share", "fingerprint", "none") or written == "reference":
            precise = "elsewhere" if kind != "archive" else "archived"
        else:
            precise = _PRECISE.get((kind, "resident"), "elsewhere")
        row = {"locator": a["locator"], "kind": kind, "residency": written,
               "precise": precise, "primary": bool(a.get("primary"))}
        if kind == "disk" and cloud_provider(a["locator"]):
            row["synced"] = cloud_provider(a["locator"])
        out.append(row)
    return out


# ── the declaration ─────────────────────────────────────────────────────────

def _header(study: Any) -> Dict[str, Any]:
    if isinstance(study, dict):
        h = study.get("header")
        return h if isinstance(h, dict) else study
    h = getattr(study, "header", None)
    return h if isinstance(h, dict) else {}


def declared(study: Any) -> Optional[Dict[str, Any]]:
    """The study's ``header.places`` as written (a copy), or None."""
    block = _header(study).get(HEADER_KEY)
    if not isinstance(block, dict):
        return None
    import copy
    return copy.deepcopy(block)


def _check_place(p: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(p, dict) or not str(p.get("id") or "").strip():
        raise PlacesError(f"a place needs an id: {p!r}")
    kind = p.get("kind")
    if kind not in KINDS:
        raise PlacesError(f"place {p['id']!r}: kind must be one of {list(KINDS)}, got {kind!r}")
    role = p.get("role")
    if role is not None and role not in ROLES:
        raise PlacesError(f"place {p['id']!r}: role must be one of {list(ROLES)}, got {role!r}")
    if kind == "room" and not (p.get("node") and p.get("room")):
        raise PlacesError(f"place {p['id']!r}: a room needs its node and its room")
    return {k: v for k, v in p.items() if v is not None}


def declare(container: Any, places: Iterable[Dict[str, Any]], *, work: str,
            exceptions: Iterable[Dict[str, Any]] = ()) -> Dict[str, Any]:
    """Write ``header.places``: the places, which one is the place of WORK
    (exactly one), and the exceptions per resource (``{resource, work, why?}``:
    for that resource the place of work is another declared place). A place
    that says ``role: work`` and is not ``work`` is refused (one per study);
    so is an exception naming a place that is not declared. Nothing is
    written when anything is refused. → the block written."""
    rows = [_check_place(dict(p)) for p in places]
    ids = [p["id"] for p in rows]
    if len(set(ids)) != len(ids):
        raise PlacesError(f"two places with one id: {ids}")
    if work not in ids:
        raise PlacesError(f"the place of work {work!r} is not among the places {ids}")
    for p in rows:
        if p.get("role") == "work" and p["id"] != work:
            raise PlacesError(f"{p['id']!r} says role work, but the place of work is {work!r}: one per study")
        if p["id"] == work:
            p.pop("role", None)
    exc = []
    for e in exceptions or ():
        if not isinstance(e, dict) or not e.get("resource") or e.get("work") not in ids:
            raise PlacesError(f"an exception needs a resource and a declared place of work: {e!r}")
        exc.append({k: v for k, v in e.items() if v is not None})
    block: Dict[str, Any] = {"work": work, "places": rows}
    if exc:
        block["exceptions"] = exc
    header = getattr(container, "header", None)
    if not isinstance(header, dict):
        header = {}
        container.header = header
    header[HEADER_KEY] = block
    return block


# ── the places a study's addresses name, and their roles ────────────────────

def _project_root(em_json: Optional[str], project_root: Optional[str]) -> Optional[str]:
    if project_root:
        return os.path.abspath(os.path.expanduser(project_root))
    if em_json:
        from ..project_tree import find_project_root
        return find_project_root(em_json) or os.path.dirname(os.path.abspath(em_json))
    return None


def _resources(study: Any) -> List[Any]:
    graphs = []
    if hasattr(study, "graphs") and isinstance(getattr(study, "graphs"), dict):
        graphs = list(study.graphs.values()) + [g for g in (getattr(study, "shelf", None),
                                                           getattr(study, "corpus", None)) if g is not None]
    elif hasattr(study, "nodes"):
        graphs = [study]
    out = []
    for g in graphs:
        for n in getattr(g, "nodes", []) or []:
            if getattr(n, "node_type", "") in ("resource", "resource_file"):
                d = getattr(n, "data", None) or {}
                if isinstance(d, dict) and d.get("removed"):
                    continue
                out.append(n)
    return out


def _locators(node: Any) -> List[str]:
    d = getattr(node, "data", None) or {}
    locs = []
    url = d.get("url") or getattr(node, "url", "") or ""
    if url:
        locs.append(str(url))
    for a in d.get("addresses") or []:
        if isinstance(a, dict) and a.get("locator") and a["locator"] not in locs:
            locs.append(str(a["locator"]))
    if getattr(node, "node_type", "") == "resource_file" and d.get("path") and d["path"] not in locs:
        locs.append(str(d["path"]))
    return locs


def _mount_of(path: str) -> str:
    p = os.path.abspath(path)
    while not os.path.ismount(p):
        parent = os.path.dirname(p)
        if parent == p:
            break
        p = parent
    return p


def place_of_address(locator: str, *, project_root: Optional[str] = None,
                     em_dir: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The PLACE an address belongs to (``{id, kind, …}``), without asking
    anything but the text and, for an absolute path, where its volume is
    mounted. A relative path, or one inside the project, is the project folder
    (``id: folder``); an absolute path elsewhere is the folder of its volume's
    mount (``disk:/Volumes/LaCie``; ``disk:/`` for this computer's disk); a
    store address is its room; a Zenodo/DOI address the archive; http,
    ``smb://`` references by host."""
    kind = address_kind(locator)
    text = str(locator or "").strip()
    if kind == "node_store":
        s = store_of(text)
        return {"id": f"room:{s['node']}|{s['room']}", "kind": "room", "node": s["node"], "room": s["room"]}
    if kind == "archive":
        host = urllib.parse.urlsplit(text if "://" in text else "https://" + text).netloc or "doi"
        return {"id": f"archive:{host}", "kind": "archive", "where": host}
    if kind == "cloud":
        prov = text.split("://", 1)[0].lower()
        return {"id": f"cloud:{prov}", "kind": "cloud", "where": prov, "synced": True}
    if kind == "bucket":
        bucket = text[5:].split("/", 1)[0]
        return {"id": f"bucket:{bucket}", "kind": "bucket", "where": bucket}
    if kind in ("web", "share"):
        host = urllib.parse.urlsplit(text).netloc
        return {"id": f"{kind}:{host}", "kind": kind, "where": host}
    if kind != "disk":
        return None
    path = text
    if path.startswith("blend://"):
        from ..resources.resolver import parse_blend_locator
        parsed = parse_blend_locator(path)
        path = parsed[0] if parsed else ""
    if path.lower().startswith("file://"):
        path = urllib.parse.unquote(urllib.parse.urlsplit(path).path)
    if not path:
        return None
    if not os.path.isabs(path) or path.startswith("//"):
        return {"id": "folder", "kind": "folder", "where": project_root or em_dir or "."}
    full = os.path.normpath(path)
    if project_root and (full == project_root or full.startswith(project_root.rstrip(os.sep) + os.sep)):
        return {"id": "folder", "kind": "folder", "where": project_root}
    mount = _mount_of(full) if os.path.exists(os.path.dirname(full)) else "/"
    return {"id": f"disk:{mount}", "kind": "volume" if mount not in ("/", "/System/Volumes/Data") else "folder",
            "where": mount}


#: the role a place of each kind gets when nothing is declared
_DEFAULT_ROLE = {"folder": "other", "room": "other", "volume": "other", "cloud": "other",
                 "bucket": "other", "archive": "archive", "web": "reference", "share": "reference"}


def study_places(study: Any, *, em_json: Optional[str] = None,
                 project_root: Optional[str] = None,
                 opened_from: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The places of a study and their roles.

    ``opened_from`` is where the tool opened it: ``{"kind": "folder", "where":
    path}`` or ``{"kind": "room", "node": …, "room": …}`` (an ``em_json``
    alone means the folder).

    → ``{work, declared, reason, places: [{id, kind, role, declared, reason,
    resources}], exceptions}``. When ``header.places`` is written it decides
    (``declared: True``), and a place the addresses name that it does not list
    is added with a DEDUCED role (``declared: False``). When nothing is
    written the place of work is deduced:

    * opened from a room → that room;
    * otherwise, when most of the resources that have bytes somewhere point
      at ONE room's store (the study was brought into a room), that room —
      and the folder becomes another place, as E.D.'s table says («il disco
      dopo che lo studio è in una stanza»);
    * otherwise the folder.

    Reads only."""
    root = _project_root(em_json, project_root)
    em_dir = os.path.dirname(os.path.abspath(em_json)) if em_json else None
    found: Dict[str, Dict[str, Any]] = {}
    primary_room: Dict[str, int] = {}
    with_bytes = 0
    for node in _resources(study):
        locs = _locators(node)
        for i, loc in enumerate(locs):
            p = place_of_address(loc, project_root=root, em_dir=em_dir)
            if p is None:
                continue
            row = found.setdefault(p["id"], dict(p, resources=0))
            row["resources"] += 1
            if i == 0 and p["kind"] in ("room", "folder", "volume"):
                with_bytes += 1
                if p["kind"] == "room":
                    primary_room[p["id"]] = primary_room.get(p["id"], 0) + 1
    if opened_from:
        o = dict(opened_from)
        if o.get("kind") == "room":
            pid = f"room:{str(o['node']).rstrip('/')}|{o['room']}"
            found.setdefault(pid, {"id": pid, "kind": "room", "node": str(o["node"]).rstrip("/"),
                                   "room": o["room"], "resources": 0})
        else:
            found.setdefault("folder", {"id": "folder", "kind": "folder",
                                        "where": root or o.get("where") or ".", "resources": 0})
    elif em_json:
        found.setdefault("folder", {"id": "folder", "kind": "folder", "where": root or em_dir,
                                    "resources": 0})

    block = declared(study)
    exceptions: List[Dict[str, Any]] = []
    if block and block.get("work"):
        decl = {p["id"]: p for p in block.get("places") or [] if isinstance(p, dict) and p.get("id")}
        work = str(block["work"])
        out = []
        for pid, p in decl.items():
            row = dict(p)
            row["role"] = "work" if pid == work else (p.get("role") or "other")
            row["declared"] = True
            row["reason"] = "declared in the study's header"
            row["resources"] = found.get(pid, {}).get("resources", 0)
            out.append(row)
        for pid, p in found.items():
            if pid in decl or _same_place(p, decl.values()):
                continue
            out.append(dict(p, role=_DEFAULT_ROLE.get(p["kind"], "reference"), declared=False,
                            reason=f"named by the addresses, not declared: {p['kind']} → "
                                   f"{_DEFAULT_ROLE.get(p['kind'], 'reference')}"))
        exceptions = list(block.get("exceptions") or [])
        return {"work": work, "declared": True, "reason": "declared in the study's header",
                "places": out, "exceptions": exceptions}

    # nothing written: deduce
    if opened_from and opened_from.get("kind") == "room":
        work = f"room:{str(opened_from['node']).rstrip('/')}|{opened_from['room']}"
        reason = "deduced: the study was opened from this room"
    else:
        top = max(primary_room.items(), key=lambda kv: kv[1]) if primary_room else None
        if top and with_bytes and top[1] * 2 > with_bytes:
            work = top[0]
            reason = (f"deduced: {top[1]} of the {with_bytes} resources with bytes point at this "
                      f"room's store first (the study was brought into the room)")
        elif "folder" in found:
            work = "folder"
            reason = "deduced: the study is a folder and its files are in it"
        else:
            work = next(iter(found), "")
            reason = "deduced: the only place the study names"
    out = []
    for pid, p in found.items():
        role = "work" if pid == work else _DEFAULT_ROLE.get(p["kind"], "reference")
        why = reason if pid == work else f"deduced from the address: {p['kind']} → {role}"
        out.append(dict(p, role=role, declared=False, reason=why))
    return {"work": work, "declared": False, "reason": reason, "places": out,
            "exceptions": exceptions}


def _same_place(p: Dict[str, Any], declared_places: Iterable[Dict[str, Any]]) -> bool:
    """A found place that a declared one already names (same room, same
    folder kind)."""
    for d in declared_places:
        if p["kind"] == "room" and d.get("kind") == "room" and \
                str(d.get("node", "")).rstrip("/") == p.get("node") and d.get("room") == p.get("room"):
            return True
        if p["kind"] == "folder" and d.get("kind") == "folder" and p["id"] == "folder":
            return True
    return False


def work_place_for(resource_id: str, places: Dict[str, Any]) -> str:
    """The place of work of ONE resource: its exception when the study wrote
    one, else the study's. ``places`` is what :func:`study_places` gave."""
    for e in places.get("exceptions") or []:
        if e.get("resource") == resource_id:
            return str(e["work"])
    return str(places.get("work") or "")


def role_of(place_id: str, places: Dict[str, Any], resource_id: Optional[str] = None) -> Optional[str]:
    """The role of a place (for one resource, when given: its exception moves
    the place of work)."""
    if resource_id is not None:
        work = work_place_for(resource_id, places)
        if place_id == work:
            return "work"
        if place_id == places.get("work"):
            return "other"
    for p in places.get("places") or []:
        if p["id"] == place_id:
            return p["role"]
    return None
