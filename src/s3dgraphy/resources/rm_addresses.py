"""An RM carries no address of its own — the address is on its resource.

Decided by E.D. (4 Dec 2026, brain: *Il master è un padre senza autorità*):
**a representation model does not carry ``url`` / ``tileset_path``**. It has a
resource (``has_linked_resource``) with its files and its versions; the
locator lives on the resource and on its files, and nowhere else. Before this
an RM written by EM Tools' «Add Cesium Tileset» (and EMStudio's copy of it)
carried the locator twice: on the RM and on the resource — two statements
that can disagree (UX1 p.17: «mi aspettavo un ResourceNode e non direttamente
un path»).

:func:`migrate_rm_addresses` is the one-shot reading of an old em.json, run by
the importer: for each hat (an RM, an RMDoc, an RMSF or an RM container) with
an address of its own,

* a linked resource (or one of its files) has the same locator → the RM's copy
  is a DUPLICATE and goes (``Survey_2015_egm2008`` of Templu Mare is this case);
* no linked resource has it → a resource is MADE for it, with its file, and
  linked: ``tier: distribution`` (a geometry one can edit is a distribution, a
  tileset is an alternative — and an alternative is a distribution that cannot
  be edited, read from its packaging, see :mod:`s3dgraphy.resources.family`);
* the address leaves the RM. ``is_tileset`` stays: it is not an address, it
  says what the model is (the Inspector's «· tileset» reads it).

Nothing is lost: an address that does not coincide with the resource that is
there becomes a resource of its own beside it, and the log says so. Idempotent:
a graph with no address on its hats is a no-op. One warning says how many.
"""

from __future__ import annotations

import os
import uuid
from typing import Any, Dict, List, Optional

from .files import _data, _is_resource, _node, add_resource, resource_files

#: the hats whose own address is read away (alternatives rule: ``hats``)
HAT_TYPES = ("representation_model", "representation_model_doc",
             "representation_model_sf", "RepresentationModelNodeGroup")
#: the address fields an old hat may carry
ADDRESS_KEYS = ("tileset_path", "url")
EDGE_HAS_LINKED = "has_linked_resource"

_NS = uuid.uuid5(uuid.NAMESPACE_URL, "https://extendedmatrix.org/s3dgraphy/rm-address")


def norm_locator(u: Any) -> str:
    """A locator as compared: normalised, ``\\`` → ``/``, lower case, without
    its leading ``./`` / ``../``. The same reading as ``door._norm``."""
    v = os.path.normpath(str(u or "").strip()).replace("\\", "/").lower()
    while v.startswith("../") or v.startswith("./"):
        v = v[3:] if v.startswith("../") else v[2:]
    return "" if v in (".", "") else v


def addresses_of(node) -> List[str]:
    """The distinct addresses a hat carries in its own data (tileset first)."""
    d = _data(node)
    out: List[str] = []
    seen = set()
    for k in ADDRESS_KEYS:
        v = d.get(k)
        if isinstance(v, str) and v.strip() and norm_locator(v) not in seen:
            seen.add(norm_locator(v))
            out.append(v.strip())
    return out


def _linked_resources(graph, hat_id: str) -> List[str]:
    return [e.edge_target for e in graph.edges
            if e.edge_type == EDGE_HAS_LINKED and e.edge_source == hat_id
            and _node(graph, e.edge_target) is not None
            and _is_resource(_node(graph, e.edge_target))]


def _locators_of(graph, res_id: str) -> set:
    out = {norm_locator(_data(_node(graph, res_id)).get("url"))}
    try:
        for f in resource_files(graph, res_id):
            node = f.get("node")
            if node is not None:
                out.add(norm_locator(getattr(node, "url", "") or _data(node).get("url")))
            out.add(norm_locator(f.get("path")))
    except ValueError:
        pass
    out.discard("")
    return out


def _packaging_for(url: str, tileset: bool) -> str:
    low = url.lower()
    if low.endswith(".3tz") or (tileset and low.endswith(".zip")):
        return "archive"
    if low.endswith("tileset.json"):
        return "directory"
    return "file"


def _media_for(url: str) -> Optional[str]:
    low = url.lower()
    if low.endswith(".3tz"):
        return "application/vnd.maxar.archive.3tz+zip"
    if low.endswith("tileset.json"):
        return "application/json"
    return None


def resource_id_for(hat_id: str, url: str) -> str:
    """The id of the resource made for a hat's old address: stable, so two
    loads of the same file make the same resource."""
    return str(uuid.uuid5(_NS, f"{hat_id}|{norm_locator(url)}"))


def migrate_rm_addresses(graph) -> Dict[str, Any]:
    """Move the addresses of the hats onto resources (module docstring).

    Returns ``{moved: [{hat, url, resource}], duplicates: [{hat, url,
    resource}], warnings: [str]}`` — ``moved`` the resources made, ``duplicates``
    the copies dropped because the linked resource already had them."""
    moved: List[Dict[str, str]] = []
    dups: List[Dict[str, str]] = []
    differ: List[str] = []
    for node in list(graph.nodes):
        if getattr(node, "node_type", "") not in HAT_TYPES:
            continue
        addrs = addresses_of(node)
        if not addrs:
            continue
        d = _data(node)
        tileset = bool(d.get("is_tileset")) or any(
            k == "tileset_path" and d.get(k) for k in ADDRESS_KEYS)
        linked = _linked_resources(graph, node.node_id)
        known = {rid: _locators_of(graph, rid) for rid in linked}
        for url in addrs:
            want = norm_locator(url)
            hit = next((rid for rid, locs in sorted(known.items()) if want in locs), None)
            if hit is not None:
                dups.append({"hat": node.node_id, "url": url, "resource": hit})
                continue
            if linked:
                differ.append(f"{getattr(node, 'name', '') or node.node_id}: {url}")
            is_ts = tileset and (d.get("tileset_path") == url or url.lower().endswith((".3tz", "tileset.json")))
            rid = resource_id_for(node.node_id, url)
            if _node(graph, rid) is None:
                spec: Dict[str, Any] = {"path": url}
                media = _media_for(url)
                if media:
                    spec["media_type"] = media
                add_resource(graph, name=str(getattr(node, "name", "") or os.path.basename(url)),
                             kind="3d_model", tier="distribution", files=[spec],
                             packaging=_packaging_for(url, is_ts), resource_id=rid)
            eid = f"{node.node_id}_has_linked_resource_{rid}"
            if graph.find_edge_by_id(eid) is None:
                graph.add_edge(eid, node.node_id, rid, EDGE_HAS_LINKED)
            known[rid] = _locators_of(graph, rid)
            moved.append({"hat": node.node_id, "url": url, "resource": rid})
        for k in ADDRESS_KEYS:
            d.pop(k, None)
        if hasattr(node, "url") and not callable(getattr(node, "url")):
            try:
                delattr(node, "url")
            except AttributeError:
                pass
    warnings: List[str] = []
    if moved or dups:
        hats = len({m["hat"] for m in moved} | {x["hat"] for x in dups})
        warnings.append(
            f"RM address: {hats} representation model(s) carried their own url / "
            f"tileset_path — {len(dups)} the same as their resource's (dropped), "
            f"{len(moved)} moved onto a new resource (tier distribution); the next "
            f"save writes the address on the resources only")
    if differ:
        warnings.append("RM address differing from the linked resource, kept as a "
                        "resource of its own: " + "; ".join(differ))
    return {"moved": moved, "duplicates": dups, "warnings": warnings}
