"""LF1 point 5 · FROM A ROOM TO A FOLDER: the twin of ``room_import``.

The audit (E.D., 26 Dec 2026): «uscire da una stanza: non c'è una strada che
porti grafo e file in una cartella». This is that road, here, pure Python,
testable without a node (the node's two doors are callables).

The rules, mirrored from :mod:`s3dgraphy.room_import`:

1. **The graph and its files land in the standard tree** (the version the
   study declares, or today's): every file the room's store holds goes back to
   the path it had before it went up when the room remembers it (the second
   address ``room_import`` kept: ``DosCo/D.01.pdf``, ``../RB/LOD0/a.obj``) and
   that path stays inside the project; otherwise to the folder of the tree its
   kind belongs to (:func:`s3dgraphy.project_tree._place_of`), under its name.
2. **Relative paths**, written from the em.json's folder (``EM/``).
3. **Verified by fingerprint**: every file is downloaded to ``<file>.part``,
   its sha256 compared with the one asked for, and only then renamed. A file
   already there with the same bytes is not downloaded again; a file there
   with OTHER bytes is never overwritten — the downloaded one gets its own
   name (``<stem>.<hex8><ext>``) and the report says so.
4. **Restart**: a journal (``.em_room_export.json`` in the project) remembers
   what landed; a cut run starts again where it was.
5. **The embargo is respected**: a file under a running embargo
   (:func:`s3dgraphy.rights.rights_for_digest`) stays out — not downloaded —
   and the report NAMES it; its resource keeps the room's address.

Two outcomes, distinct (E.D.):

* ``keep`` — *tenere i file anche qui*: the place of work stays the room; the
  folder becomes another place. Each resource keeps the room's address first
  and gains the folder's path as a second address of the same bytes;
  ``header.places`` says so.
* ``standalone`` — *esportare uno studio autonomo*: the place of work becomes
  the folder. Each resource's first address is the folder's path, the room's
  stays as a second address; ``header.places.origin`` remembers the room, the
  node, the room's cursor and the study's version of origin.

The em.json is written with ``bump=False``: an export is a copy, not a new
revision of the work.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import roles as R

JOURNAL_NAME = ".em_room_export.json"
REPORT_NAME = "room-export-report"
MODES = ("keep", "standalone")


class ExportInterrupted(RuntimeError):
    """The run stopped; the journal keeps what landed, a second run resumes."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ── the node's two doors (callables, so a test needs no node) ───────────────

def default_document(node: str, room: str, token: Optional[str]) -> Dict[str, Any]:
    """``GET …/document`` → ``{doc, cursor}``."""
    from ..room_import import node as nodeio
    return nodeio.fetch_document(node, room, token)


def default_download(node: str, room: str, token: Optional[str]) -> Callable[[str, str], None]:
    """``GET …/asset/sha256:<hex>`` streamed into a file."""
    import urllib.request
    from ..room_import import node as nodeio

    def get(hexd: str, dest: str) -> None:
        req = urllib.request.Request(nodeio.asset_url(node, room, hexd), method="GET",
                                     headers=nodeio._headers(token))
        with nodeio._urlopen(req, timeout=300) as resp, open(dest, "wb") as out:
            while True:
                block = resp.read(1 << 20)
                if not block:
                    break
                out.write(block)
    return get


# ── the journal ─────────────────────────────────────────────────────────────

class Journal:
    """What landed: ``files`` hex → ``{rel, size, mtime_ns, at}``."""

    def __init__(self, path: str, *, node: str, room: str):
        self.path = path
        data: Dict[str, Any] = {}
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    data = json.load(fh) or {}
            except (OSError, ValueError):
                data = {}
        if data.get("node") != node.rstrip("/") or data.get("room") != room:
            data = {}
        self.data = data or {"version": 1, "node": node.rstrip("/"), "room": room, "files": {}}
        self.data.setdefault("files", {})

    def landed(self, hexd: str, full: str) -> bool:
        got = self.data["files"].get(hexd)
        if not got:
            return False
        try:
            st = os.stat(full)
        except OSError:
            return False
        return got.get("size") == st.st_size and got.get("mtime_ns") == st.st_mtime_ns

    def note(self, hexd: str, rel: str, full: str) -> None:
        st = os.stat(full)
        self.data["files"][hexd] = {"rel": rel, "size": st.st_size, "mtime_ns": st.st_mtime_ns,
                                    "at": _now()}

    def flush(self) -> None:
        tmp = self.path + ".part"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)


# ── the plan ────────────────────────────────────────────────────────────────

def _inside(rel: str) -> bool:
    return bool(rel) and not rel.startswith("../") and rel != ".." and not os.path.isabs(rel)


def _target_rel(node: Any, store_loc: str, root: str, tree_version: str) -> str:
    """Where a stored file lands, relative to the PROJECT: the path the room
    remembers when it stays inside the project, else the tree's folder for
    its kind, under its name."""
    import posixpath
    from ..project_tree import _destination
    d = getattr(node, "data", None) or {}
    remembered = []
    for a in d.get("addresses") or []:
        if isinstance(a, dict) and a.get("locator") and a["locator"] != store_loc:
            remembered.append(str(a["locator"]))
    if getattr(node, "node_type", "") == "resource_file" and d.get("path"):
        remembered.insert(0, str(d["path"]))
    for loc in remembered:
        if R.address_kind(loc) != "disk" or loc.startswith("blend://"):
            continue
        text = loc.replace("\\", "/")
        if os.path.isabs(text):
            continue
        # written from EM/ (where room_import's em.json was): to the project
        rel = posixpath.normpath(posixpath.join("EM", text.lstrip("/")))
        if _inside(rel):
            return rel
    name = ""
    for loc in remembered:
        name = posixpath.basename(loc.replace("\\", "/").split("#", 1)[0])
        if name:
            break
    if not name:
        name = str(getattr(node, "name", "") or "").strip().replace("/", "_") or node.node_id
        media = str(d.get("media_type") or "")
        from mimetypes import guess_extension
        ext = guess_extension(media) if media else None
        if ext and not name.lower().endswith(ext):
            name += ext
    folder = _destination(name) or "EM/DosCo"
    return f"{folder}/{name}"


def plan(doc: Dict[str, Any], *, node: str, room: str, root: str,
         today: Optional[datetime.date] = None) -> Dict[str, Any]:
    """What would land where: ``{container, rows, withheld, references,
    tree_version}``. ``rows``: one per resource whose bytes are in THIS room's
    store — ``{id, graph_id, sha256, store, rel}``; ``withheld``: the ones
    under a running embargo (named: id, name, embargo); ``references``: the
    resources whose bytes are elsewhere (they stay as they are). Reads
    only."""
    from ..container import parse_container
    from ..rights import rights_for_digest
    from ..room_base import live_document
    from .tree import declared_version
    live = live_document(doc)
    container, warnings = parse_container(live)
    tv = declared_version(container)["version"]
    rows: List[Dict[str, Any]] = []
    withheld: List[Dict[str, Any]] = []
    references = 0
    seen_rel: Dict[str, str] = {}
    graphs = list(container.graphs.items()) + [
        (str(g.graph_id or k), g) for k, g in (("shelf", container.shelf), ("dtc", container.corpus))
        if g is not None]
    base = node.rstrip("/")
    for gid, graph in graphs:
        for n in graph.nodes:
            if getattr(n, "node_type", "") not in ("resource", "resource_file"):
                continue
            d = getattr(n, "data", None) or {}
            if d.get("removed"):
                continue
            store = None
            for loc in R._locators(n):
                s = R.store_of(loc)
                if s and s["room"] == room and s["node"].rstrip("/") == base:
                    store = (loc, s["sha256"])
                    break
            if store is None:
                if R._locators(n):
                    references += 1
                continue
            loc, hexd = store
            rights = rights_for_digest(live, f"sha256:{hexd}", today=today)
            if rights and rights.get("embargo_active"):
                withheld.append({"id": n.node_id, "graph_id": gid,
                                 "name": str(getattr(n, "name", "") or ""),
                                 "sha256": f"sha256:{hexd}", "embargo": rights.get("embargo")})
                continue
            rel = _target_rel(n, loc, root, tv)
            # two different files may not land on one path
            if rel in seen_rel and seen_rel[rel] != hexd:
                stem, ext = os.path.splitext(rel)
                rel = f"{stem}.{hexd[:8]}{ext}"
            seen_rel.setdefault(rel, hexd)
            rows.append({"id": n.node_id, "graph_id": gid, "name": str(getattr(n, "name", "") or ""),
                         "sha256": hexd, "store": loc, "rel": rel,
                         "node_type": n.node_type})
    return {"container": container, "rows": rows, "withheld": withheld,
            "references": references, "tree_version": tv, "warnings": list(warnings or [])}


# ── the run ─────────────────────────────────────────────────────────────────

def _land(hexd: str, rel: str, root: str, journal: Journal, get: Callable[[str, str], None],
          hasher: Callable[[str], str]) -> Tuple[str, str]:
    """Bring one file; → ``(rel actually used, what happened)``: ``journal``
    (landed before), ``here`` (the same bytes were there), ``downloaded``,
    ``renamed`` (other bytes were at the path: never overwritten)."""
    full = os.path.join(root, *rel.split("/"))
    if journal.landed(hexd, full):
        return rel, "journal"
    if os.path.isfile(full):
        if hasher(full) == hexd:
            journal.note(hexd, rel, full)
            return rel, "here"
        stem, ext = os.path.splitext(rel)
        rel = f"{stem}.{hexd[:8]}{ext}"
        full = os.path.join(root, *rel.split("/"))
        if os.path.isfile(full) and hasher(full) == hexd:
            journal.note(hexd, rel, full)
            return rel, "here"
        how = "renamed"
    else:
        how = "downloaded"
    os.makedirs(os.path.dirname(full), exist_ok=True)
    part = full + ".part"
    get(hexd, part)
    got = hasher(part)
    if got != hexd:
        os.remove(part)
        raise ValueError(f"the bytes received for {rel} are not sha256:{hexd} (got sha256:{got})")
    os.replace(part, full)
    journal.note(hexd, rel, full)
    return rel, how


def room_export(node: str, room: str, dest: str, *, mode: str = "keep",
                token: Optional[str] = None, name: Optional[str] = None,
                document: Optional[Dict[str, Any]] = None,
                fetch_document: Optional[Callable[[str, str, Optional[str]], Dict[str, Any]]] = None,
                download: Optional[Callable[[str, str], None]] = None,
                hasher: Optional[Callable[[str], str]] = None,
                today: Optional[datetime.date] = None,
                stop_after: Optional[int] = None,
                at: Optional[str] = None) -> Dict[str, Any]:
    """A room → a folder (``dest`` is the project folder, made when it is not
    there; the standard tree is completed, nothing in it is overwritten).

    ``mode``: ``keep`` (the room stays the place of work) or ``standalone``
    (the folder becomes it). ``document`` is the room's ``{doc, cursor}`` when
    the caller already has it; else ``fetch_document(node, room, token)``.
    ``download(hex, dest_path)`` replaces the store's GET. ``stop_after``
    (tests: a cut run) stops after that many files, raising
    :class:`ExportInterrupted` with the journal written.

    → the report: ``{mode, em_json, root, files: {downloaded, here, journal,
    renamed, failed}, bytes, withheld: [...], references, paths: [...],
    places, origin?}``; written beside the project as ``room-export-report.json``
    and ``.md``."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    from ..container import save_container_file
    from ..resources.addresses import _write, addresses
    from .tree import create, declare_version
    hasher = hasher or _sha256_file
    answer = document if document is not None else (fetch_document or default_document)(node, room, token)
    doc = answer.get("doc") if isinstance(answer, dict) and "doc" in answer else answer
    cursor = answer.get("cursor") if isinstance(answer, dict) else None
    root = os.path.abspath(os.path.expanduser(dest))
    p = plan(doc, node=node, room=room, root=root, today=today)
    container = p["container"]
    parent, base_name = os.path.split(root)
    create(parent, base_name, vid=p["tree_version"], existing_ok=True)
    journal = Journal(os.path.join(root, JOURNAL_NAME), node=node, room=room)
    get = download or default_download(node, room, token)
    counts = {"downloaded": 0, "here": 0, "journal": 0, "renamed": 0, "failed": 0}
    failed: List[Dict[str, Any]] = []
    landed: Dict[str, str] = {}
    failed_hex: set = set()
    total_bytes = 0
    done = 0
    try:
        for row in p["rows"]:
            hexd = row["sha256"]
            if hexd in landed:
                row["rel_used"] = landed[hexd]
                continue
            if hexd in failed_hex:
                continue
            try:
                rel, how = _land(hexd, row["rel"], root, journal, get, hasher)
            except ExportInterrupted:
                raise
            except Exception as exc:  # noqa: BLE001 — one file is a line, not the end
                counts["failed"] += 1
                failed_hex.add(hexd)
                failed.append({"id": row["id"], "rel": row["rel"], "error": str(exc)})
                continue
            counts[how] += 1
            landed[hexd] = rel
            row["rel_used"] = rel
            if how in ("downloaded", "renamed"):
                total_bytes += os.path.getsize(os.path.join(root, *rel.split("/")))
            done += 1
            if done % 25 == 0:
                journal.flush()
            if stop_after is not None and done >= stop_after:
                journal.flush()
                raise ExportInterrupted(f"stopped after {done} files; run again to resume")
    finally:
        journal.flush()

    # the graph: the folder's paths, written from EM/
    em_dir = os.path.join(root, "EM")
    nodes: Dict[str, Any] = {}
    for g in list(container.graphs.values()) + [x for x in (container.shelf, container.corpus) if x is not None]:
        for n in g.nodes:
            nodes[n.node_id] = n
    paths = []
    for row in p["rows"]:
        if "rel_used" not in row:
            continue
        n = nodes.get(row["id"])
        if n is None:
            continue
        full = os.path.join(root, *row["rel_used"].split("/"))
        rel_em = os.path.relpath(full, em_dir).replace(os.sep, "/")
        paths.append({"id": row["id"], "rel": row["rel_used"], "locator": rel_em})
        d = n.data
        if n.node_type == "resource_file":
            # a FILE of a set has no addresses of its own: ``path`` is its
            # place on the disk; standalone, its url is that path too (the
            # room is remembered by the study's origin, the file by its sha256)
            d["path"] = rel_em
            if mode == "standalone":
                d["url"] = rel_em
            continue
        current = [a for a in addresses(n) if a["locator"] != rel_em]
        store_entry = next((a for a in current if a["locator"] == row["store"]), {"locator": row["store"]})
        others = [a for a in current if a["locator"] != row["store"]]
        folder_entry = {"locator": rel_em, "residency": "resident"}
        if mode == "standalone":
            d["url"] = rel_em
            d["residency"] = "resident"
            _write(n, [folder_entry, dict(store_entry, residency="resident")] + others)
        else:
            _write(n, [dict(store_entry), folder_entry] + others)

    room_place = {"id": "room", "kind": "room", "node": node.rstrip("/"), "room": room}
    folder_place = {"id": "folder", "kind": "folder", "where": "."}
    stamp = at or _now()
    origin = None
    if mode == "standalone":
        R.declare(container, [folder_place, room_place], work="folder")
        origin = {"node": node.rstrip("/"), "room": room, "cursor": cursor,
                  "version": container.version.as_dict() if container.version else None,
                  "exported_at": stamp}
        container.header[R.HEADER_KEY]["origin"] = origin
    else:
        R.declare(container, [room_place, folder_place], work="room")
    declare_version(container, p["tree_version"])
    stem = name or _study_name(container, room)
    em_json = os.path.join(em_dir, f"{stem}.em.json")
    save_container_file(container, em_json, bump=False)

    report = {"mode": mode, "node": node.rstrip("/"), "room": room, "root": root, "em_json": em_json,
              "tree_version": p["tree_version"], "files": counts, "bytes": total_bytes,
              "failed": failed, "withheld": p["withheld"], "references": p["references"],
              "paths": paths, "places": container.header[R.HEADER_KEY], "at": stamp,
              "warnings": p["warnings"]}
    if origin:
        report["origin"] = origin
    report["sentence"] = sentence(report)
    write_report(report, root)
    return report


def _study_name(container: Any, room: str) -> str:
    g = container.active()
    nm = getattr(g, "name", "") if g is not None else ""
    if isinstance(nm, dict):
        nm = nm.get("default") or next(iter(nm.values()), "")
    nm = str(nm or room).strip()
    return "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in nm) or room


def sentence(report: Dict[str, Any]) -> str:
    f = report["files"]
    held = report["withheld"]
    return (f"{f['downloaded'] + f['renamed']} files brought here, {f['here'] + f['journal']} already here"
            + (f", {f['renamed']} beside a different file of the same name" if f["renamed"] else "")
            + (f", {f['failed']} failed" if f["failed"] else "")
            + (f"; {len(held)} under embargo left in the room: " + ", ".join(h["name"] or h["id"] for h in held)
               if held else "")
            + f"; the place of work is {'the folder' if report['mode'] == 'standalone' else 'the room'}")


def markdown(report: Dict[str, Any]) -> str:
    lines = [f"# Room → folder ({report['mode']})", "",
             f"- room: `{report['room']}` on {report['node']}",
             f"- folder: `{report['root']}` (tree version {report['tree_version']})",
             f"- em.json: `{os.path.relpath(report['em_json'], report['root'])}`",
             f"- {report['sentence']}", ""]
    if report["withheld"]:
        lines += ["## Under embargo (left in the room)", ""]
        lines += [f"- {h['name'] or h['id']} — {h['sha256']} — embargo {h['embargo']}" for h in report["withheld"]]
        lines.append("")
    if report["failed"]:
        lines += ["## Failed", ""] + [f"- {x['rel']}: {x['error']}" for x in report["failed"]] + [""]
    lines += ["## Files", "", "| resource | path |", "|---|---|"]
    lines += [f"| {x['id']} | `{x['rel']}` |" for x in report["paths"]]
    return "\n".join(lines) + "\n"


def write_report(report: Dict[str, Any], root: str) -> Tuple[str, str]:
    j = os.path.join(root, REPORT_NAME + ".json")
    m = os.path.join(root, REPORT_NAME + ".md")
    with open(j, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1, default=str)
    with open(m, "w", encoding="utf-8") as fh:
        fh.write(markdown(report))
    return j, m
