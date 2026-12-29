"""The alternatives of a 3D object — the common hat.

Decided by E.D. (17 Oct 2026, «lo stesso cappello»): ONE mechanism for three
reasons. A SET OF ALTERNATIVES is the group of 3D resources that represent the
same thing, with the same coverage, in different forms:

* ``lod`` — the chain of levels of detail;
* ``fidelity`` — the master at full resolution against the versions derived
  from it;
* ``packaging`` — meshes in pieces against a tileset of the whole.

A viewer lights ONE alternative per set: by hand, by use, or by distance. Each
alternative carries its uses (``data.use``), the tileset too.

THE CRITERION IS THE HAT. The semantic link of a 3D object sits once, on its
ASSET (the master resource): the node that reaches it with
``has_linked_resource`` — which RM it is, hence its epochs and units. The
versions inherit it without copying it (decision of 3 Oct 2026,
:func:`s3dgraphy.resources.versions.inherited_links`). **Two resources are
alternatives if and only if they have the same hat.** It is a declaration: it
is not deduced from the DTC — a tileset and the models can be siblings of one
survey without one replacing the other (this corrects the rule of 16 Oct 2026,
«the tileset alternative of the container, from the DTC»).

TWO NESTED LEVELS:

* the RM, one object: master, LODs and other formats of that piece;
* the CONTAINER (``RepresentationModelNodeGroup``), the set of the survey: a
  tileset that covers the whole container is hatted by THE CONTAINER
  (connections 1.6.41), not by an RM of its own. Choosing the tileset switches
  the members off; choosing the members switches the tileset off; each member
  then chooses its LOD. A tileset that is one piece among the others keeps an
  RM of its own: it is a MEMBER, not an alternative.

Partial coverage: the covered part becomes a SUB-CONTAINER
(:func:`make_subcontainer`; ``is_in_representation_model_group`` already
admits a group as source) and the tileset is the alternative of that. The
criterion is always «same coverage», never «more or less».

Alternatives do not cross epochs: the epoch is on the hat.

ONTOLOGY, as an explanation and not as a mapping: the distinction of
FRBR/LRMoo between content and manifestations. The RM, or the container, is
the content; master, LODs and tileset are sibling manifestations of it; the
files are the items. «Alternative» is not a class: it is computed from the
common hat, as the instances are computed in the view.

The rule is data: ``em_visual_rules.json`` → ``alternatives`` (1.6.37), read
here; the cases EMStudio and Heriverse pass too are
``JSON_config/alternative_cases.json``.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional, Sequence

from .files import _data, _is_resource, _node
from .versions import asset_of

EDGE_HAT = "has_linked_resource"
EDGE_MEMBER = "is_in_representation_model_group"
GROUP_NODE_TYPE = "RepresentationModelNodeGroup"


@lru_cache(maxsize=1)
def alternatives_rule() -> Dict[str, Any]:
    """The ``alternatives`` block of ``em_visual_rules.json``."""
    from ..nodes.base_node import load_json_mapping
    rules = load_json_mapping("em_visual_rules.json") or {}
    return dict(rules.get("alternatives") or {})


def _rule(rule: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    r = rule or alternatives_rule()
    if not r:
        raise RuntimeError("em_visual_rules.json has no `alternatives` block")
    return r


def _hat_kind(node, rule: Dict[str, Any]) -> Optional[str]:
    """``rm`` | ``container`` | None: whether ``node`` can hat a 3D asset."""
    nt = str(getattr(node, "node_type", "") or "")
    hats = rule.get("hats") or {}
    if nt in (hats.get("container") or ()):
        return "container"
    if nt in (hats.get("rm") or ()):
        return "rm"
    return None


def _is_3d(node, rule: Dict[str, Any]) -> bool:
    return _is_resource(node) and \
        str(_data(node).get("url_type") or "") in (rule.get("file_types") or ())


def is_tileset(data: Dict[str, Any], rule: Optional[Dict[str, Any]] = None) -> bool:
    """A resource is a tileset by what it DECLARES (the rule's ``tileset``):
    a 3D Tiles archive media type, ``packaging: directory``, or a locator
    ending in ``.3tz`` or ``tileset.json``. A plain zip is not one (its
    version unpacked may be: then the ASSET is a tileset, see
    :func:`alternative_sets`)."""
    r = _rule(rule).get("tileset") or {}
    url = str((data or {}).get("url") or "")
    if (data or {}).get("media_type") in (r.get("media_types") or ()):
        return True
    if (data or {}).get("packaging") in (r.get("packaging") or ()):
        return True
    return any(re.search(p, url, re.I) for p in (r.get("url_patterns") or ()))


# ── who hats what ────────────────────────────────────────────────────────────

def hats_of(graph, res_id: str, rule: Optional[Dict[str, Any]] = None) -> List[str]:
    """The hats of the asset ``res_id`` belongs to: the RMs and containers
    reaching the ASSET with ``has_linked_resource``, sorted. One is the rule;
    two is the ``two_hats`` diagnosis of :func:`alternative_sets`."""
    r = _rule(rule)
    asset = asset_of(graph, res_id)
    out = set()
    for e in graph.edges:
        if e.edge_type == EDGE_HAT and e.edge_target == asset:
            src = _node(graph, e.edge_source)
            if src is not None and _hat_kind(src, r):
                out.add(e.edge_source)
    return sorted(out)


def _linked_3d_assets(graph, hat_id: str, rule: Dict[str, Any]) -> List[str]:
    out = set()
    for e in graph.edges:
        if e.edge_type == EDGE_HAT and e.edge_source == hat_id:
            res = _node(graph, e.edge_target)
            if res is not None and _is_3d(res, rule):
                out.add(asset_of(graph, e.edge_target))
    return sorted(out)


def declare_alternative(graph, resource_or_rm_id: str, hat_id: str, *,
                        drop_rm: bool = True,
                        rule: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Make ``hat_id`` (an RM or an RM container) the hat of a 3D asset —
    «Fa da alternativa a…».

    ``resource_or_rm_id`` is a resource (any version: its ASSET is hatted) or
    the RM that hats it today (its 3D assets move). The edge
    ``hat -has_linked_resource-> asset`` is written once, on the master; the
    hats it had before LOSE their edge to it, so the asset never has two hats.
    An RM left without any linked resource is removed with its edges when
    ``drop_rm`` (default): it only existed to hat the asset, and its epoch and
    document links say nothing a container's members do not say — they are
    returned in ``dropped_links`` and, when one of its epochs is not an epoch
    of the container's members, a warning says it.

    Idempotent. Returns ``{hat, assets, added, removed_hats, dropped_rm,
    dropped_links, warnings}``."""
    r = _rule(rule)
    hat = _node(graph, hat_id)
    if hat is None or not _hat_kind(hat, r):
        raise ValueError(f"{hat_id!r} is neither a representation model nor an RM container")
    start = _node(graph, resource_or_rm_id)
    if start is None:
        raise ValueError(f"{resource_or_rm_id!r} is not a node of this graph")
    if _is_resource(start):
        assets = [asset_of(graph, resource_or_rm_id)]
    elif _hat_kind(start, r):
        assets = _linked_3d_assets(graph, resource_or_rm_id, r)
        if not assets:
            raise ValueError(f"{resource_or_rm_id!r} hats no 3D resource")
    else:
        raise ValueError(f"{resource_or_rm_id!r} is neither a resource nor a hat")
    if hat_id in assets:
        raise ValueError("a resource cannot hat itself")
    added, removed, dropped, links, warnings = [], [], [], [], []
    for asset in assets:
        for old in hats_of(graph, asset, r):
            if old == hat_id:
                continue
            for e in list(graph.edges):
                if e.edge_type == EDGE_HAT and e.edge_source == old and e.edge_target == asset:
                    graph.remove_edge(e.edge_id)
            removed.append(old)
        # a version that carried a copy of the link loses it too: the hat is
        # said once, on the master (3 Oct 2026)
        if not any(e.edge_type == EDGE_HAT and e.edge_source == hat_id and e.edge_target == asset
                   for e in graph.edges):
            graph.add_edge(f"{hat_id}_{EDGE_HAT}_{asset}", hat_id, asset, EDGE_HAT)
            added.append(asset)
    member_epochs = set(_epochs(graph, hat_id, r)) if _hat_kind(hat, r) == "container" else None
    for old in sorted(set(removed)):
        still = [e for e in graph.edges if e.edge_type == EDGE_HAT and e.edge_source == old]
        node = _node(graph, old)
        if still or not drop_rm or node is None or _hat_kind(node, r) != "rm":
            continue
        for e in graph.edges:
            if old in (e.edge_source, e.edge_target):
                other = e.edge_target if e.edge_source == old else e.edge_source
                links.append({"edge_type": e.edge_type, "other": other,
                              "name": getattr(_node(graph, other), "name", other)})
        if member_epochs is not None:
            for ep in _epochs(graph, old, r):
                if ep not in member_epochs:
                    warnings.append(
                        f"{getattr(node, 'name', old)!r} was in the epoch "
                        f"{getattr(_node(graph, ep), 'name', ep)!r}, where no member of "
                        f"{getattr(hat, 'name', hat_id)!r} is: the alternative now follows "
                        f"the members' epochs")
        graph.remove_node(old)
        dropped.append(old)
    return {"hat": hat_id, "assets": assets, "added": added,
            "removed_hats": sorted(set(removed)), "dropped_rm": dropped,
            "dropped_links": links, "warnings": warnings}


def group_id_for(label: str, doc_id: str = "") -> str:
    """The id of a container: the rule of EM Tools (``group_nodes.
    group_node_id_for``), so both write the same node — from the document when
    there is one, else from the label."""
    if doc_id:
        return f"{doc_id}_rmgroup"
    slug = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in (label or "unnamed"))
    return f"rmgroup_{slug}"


def members_of(graph, group_id: str, *, deep: bool = False) -> List[str]:
    """The members of a container (models and sub-containers), in edge order;
    with ``deep`` the MODELS only, sub-containers opened."""
    direct = []
    for e in graph.edges:
        if e.edge_type == EDGE_MEMBER and e.edge_target == group_id and e.edge_source not in direct:
            direct.append(e.edge_source)
    if not deep:
        return direct
    out, seen = [], {group_id}
    for m in direct:
        node = _node(graph, m)
        if getattr(node, "node_type", "") == GROUP_NODE_TYPE:
            if m not in seen:
                seen.add(m)
                out += [x for x in members_of(graph, m, deep=True) if x not in out]
        elif m not in out:
            out.append(m)
    return out


def containers_of(graph, node_id: str) -> List[str]:
    """Every container ``node_id`` (a model or a container) is in, in graph
    order. Membership is m:n (E.D., 23 Oct 2026): a model of «Survey 2015» can
    also be in «Reconstruction, 2nd c. AD»."""
    out: List[str] = []
    for e in graph.edges:
        if e.edge_type == EDGE_MEMBER and e.edge_source == node_id \
                and e.edge_target not in out:
            out.append(e.edge_target)
    return out


def container_of(graph, node_id: str) -> Optional[str]:
    """The FIRST container ``node_id`` is in, or None (see
    :func:`containers_of` for all of them)."""
    found = containers_of(graph, node_id)
    return found[0] if found else None


def make_subcontainer(graph, parent_id: str, member_ids: Sequence[str], label: str,
                      *, group_id: Optional[str] = None) -> Dict[str, Any]:
    """The covered part of a container as a container of its own, INSIDE it:
    a new ``RepresentationModelNodeGroup`` that is a member of ``parent_id``,
    and the given members moved into it (they leave the parent, they are
    still under it through the sub-container). Only the membership in
    ``parent_id`` moves: a member that is also in other containers stays in
    them (membership is m:n, E.D. 23 Oct 2026). A tileset covering only those
    members is then the alternative of the sub-container
    (:func:`declare_alternative`).

    Members not directly in ``parent_id`` are refused and listed. Returns
    ``{group_id, created, moved, refused}``."""
    from ..nodes.group_node import RepresentationModelNodeGroup
    parent = _node(graph, parent_id)
    if getattr(parent, "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{parent_id!r} is not an RM container")
    gid = group_id or group_id_for(label)
    node = _node(graph, gid)
    created = node is None
    if created:
        graph.add_node(RepresentationModelNodeGroup(node_id=gid, name=label or gid,
                                                    description=""))
    elif getattr(node, "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{gid!r} exists and is not an RM container")
    if parent_id not in containers_of(graph, gid):
        graph.add_edge(f"{gid}_{EDGE_MEMBER}_{parent_id}", gid, parent_id, EDGE_MEMBER)
    moved, refused = [], []
    for m in member_ids:
        if parent_id not in containers_of(graph, m) or m == gid:
            refused.append(m)
            continue
        for e in list(graph.edges):
            if e.edge_type == EDGE_MEMBER and e.edge_source == m \
                    and e.edge_target == parent_id:
                graph.remove_edge(e.edge_id)
        graph.add_edge(f"{m}_{EDGE_MEMBER}_{gid}", m, gid, EDGE_MEMBER)
        moved.append(m)
    return {"group_id": gid, "created": created, "moved": moved, "refused": refused}


def _epochs_reaching(graph, ids, rule: Dict[str, Any]) -> List[str]:
    want = set(ids)
    types = set(rule.get("epoch_types") or ())
    out = []
    for e in graph.edges:
        if e.edge_type == rule.get("epoch_edge") and e.edge_target in want:
            src = _node(graph, e.edge_source)
            if src is not None and str(getattr(src, "node_type", "")) in types \
                    and e.edge_source not in out:
                out.append(e.edge_source)
    return sorted(out)


def container_own_epochs(graph, group_id: str,
                         rule: Optional[Dict[str, Any]] = None) -> List[str]:
    """The epochs a container states of ITSELF (the rule's ``container_epochs``):
    an epoch reaching it with ``epoch_edge`` — nothing else.

    MICRO-D-GIS-DOCUMENTI p.6 (E.D. 15 Nov 2026, «la data/epoca del documento
    non passa mai al container»; em_visual_rules 1.6.47): the Document that
    publishes the container gives it neither its epochs (``has_first_epoch`` /
    ``survive_in_epoch`` of the Document) nor its date. Until 1.6.46 the
    wrapping Document's epochs were read too: on TempluMare v10 accepting
    «Published by D.09?» put «Reconstruction II AC» in 2015, D.09's epoch."""
    r = _rule(rule)
    return sorted(set(_epochs_reaching(graph, [group_id], r)))


def _epochs(graph, hat_id: str, rule: Dict[str, Any]) -> List[str]:
    """The epochs of a hat: those reaching it with the rule's ``epoch_edge``;
    for a container, its members' — where its alternative is drawn. A container
    whose members have no epoch (or that has no member yet: a tileset of the
    whole survey and no mesh) takes its OWN (:func:`container_own_epochs`, E.D.
    25 Oct 2026): without them its alternative would lie in no epoch and be seen
    nowhere."""
    node = _node(graph, hat_id)
    if getattr(node, "node_type", "") != GROUP_NODE_TYPE:
        return _epochs_reaching(graph, [hat_id], rule)
    # (MICRO-TESTATE-COERENTI p.11 changed the container's OWN epoch — what it
    # declares —, not this: where its alternative is drawn stays where its members
    # are, as the page's alternatives.ts reads it)
    out = _epochs_reaching(graph, members_of(graph, hat_id, deep=True), rule)
    return out or container_own_epochs(graph, hat_id, rule)


# ── the sets of alternatives ─────────────────────────────────────────────────

def _box_volume(b) -> float:
    (x0, y0, z0), (x1, y1, z1) = b
    return max(0.0, x1 - x0) * max(0.0, y1 - y0) * max(0.0, z1 - z0)


def _box_union(boxes):
    lo = [min(b[0][i] for b in boxes) for i in range(3)]
    hi = [max(b[1][i] for b in boxes) for i in range(3)]
    return (lo, hi)


def _box_inter(a, b):
    lo = [max(a[0][i], b[0][i]) for i in range(3)]
    hi = [min(a[1][i], b[1][i]) for i in range(3)]
    return (lo, hi)


#: Two boxes cover «the same» when their intersection over union reaches this:
#: a tileset and the meshes it was cut from never coincide to the millimetre
#: (Templu Mare: IoU 0.97 between the tileset's tiles and the RB meshes,
#: Heriverse report of 16 Oct 2026).
SAME_COVERAGE_IOU = 0.9


def _entry_of(graph, e: Dict[str, Any], asset: str, tileset_asset: bool) -> Dict[str, Any]:
    out = dict(e)
    out["asset_id"] = asset
    out["current"] = e["id"]
    out["tileset"] = bool(tileset_asset)
    return out


def alternative_sets(graph, *, bounds: Optional[Dict[str, Any]] = None,
                     rule: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """For every hat (an RM or an RM container) the set of its alternative
    resources, nested, with the diagnoses. A view: nothing is written.

    Returns ``{sets, warnings, counts}``:

    * ``sets`` — the top level: the containers that are in no container, and
      the RMs that are in none. Each set is ``{hat, hat_kind ("rm" |
      "container"), name, node_type, epochs, assets, alternatives, reasons,
      members, covers, coverage, parent}``:

      - ``alternatives``: the master and the versions of each asset the hat
        reaches, as :func:`versions_of` gives them (``id`` the CURRENT
        revision, also in ``current``; ``lod_level`` computed; ``use``;
        ``measures``…) plus ``asset_id``, ``tileset`` (the asset is a tileset:
        one of its resources declares it, :func:`is_tileset`) and ``reason``;
      - ``reasons``: those present in the set — ``fidelity`` (a master and a
        version derived from it), ``lod`` (two levels of one chain),
        ``packaging`` (a tileset beside meshes; for a container, its own
        alternative against its members); an entry's ``reason`` is
        ``packaging`` for a tileset in such a set, ``fidelity`` for a master,
        ``lod`` for a version;
      - ``members`` (containers): the sets of its members, models and
        sub-containers, UNDER it — choosing one of the container's own
        alternatives switches all of them off; ``covers``: the models under it,
        sub-containers opened;
      - ``coverage``: ``whole`` | ``partial`` (some models outside: the
        covered ones make a sub-container) | ``more`` (every model inside and
        the alternative much larger: the alternative of a larger container)
        | ``unmeasured`` — measured only
        on ``bounds`` (``{node or resource id: [[x0,y0,z0],[x1,y1,z1]]}``, the
        boxes a consumer that loaded the files has: no box is written in the
        graph), ``None`` for an RM or a container without alternatives;
      - ``parent``: the container whose set holds this one, or None.

    * ``warnings`` — ``{code, message, cure, hat, ids}``, ``code`` one of
      ``two_hats``, ``partial_coverage``, ``epochs``.
    * ``counts`` — ``{sets, with_alternatives, containers, by_reason,
      entries}``: every set at every level, those with two or more
      alternatives or a container's own, the containers, the sets per reason.
    """
    from .versions import versions_of
    r = _rule(rule)
    by_id = {n.node_id: n for n in graph.nodes}
    hat_assets: Dict[str, List[str]] = {}
    asset_hats: Dict[str, List[str]] = {}
    direct_on_version: List[tuple] = []      # (facet, version, asset)
    for e in graph.edges:
        if e.edge_type != EDGE_HAT:
            continue
        src, res = by_id.get(e.edge_source), by_id.get(e.edge_target)
        if src is None or res is None or not _hat_kind(src, r) or not _is_3d(res, r):
            continue
        asset = asset_of(graph, e.edge_target)
        if asset != e.edge_target:
            direct_on_version.append((e.edge_source, e.edge_target, asset))
        hat_assets.setdefault(e.edge_source, [])
        if asset not in hat_assets[e.edge_source]:
            hat_assets[e.edge_source].append(asset)
        asset_hats.setdefault(asset, [])
        if e.edge_source not in asset_hats[asset]:
            asset_hats[asset].append(e.edge_source)

    versions: Dict[str, List[Dict[str, Any]]] = {}
    tileset_asset: Dict[str, bool] = {}
    for asset in sorted(asset_hats):
        entries = versions_of(graph, asset)
        versions[asset] = entries
        tileset_asset[asset] = any(is_tileset(_data(by_id[x["id"]]), r)
                                   for x in entries if x["id"] in by_id)

    warnings: List[Dict[str, Any]] = []
    epochs_of: Dict[str, List[str]] = {}

    def epochs(hat_id):
        if hat_id not in epochs_of:
            epochs_of[hat_id] = _epochs(graph, hat_id, r)
        return epochs_of[hat_id]

    def name(i):
        return str(getattr(by_id.get(i), "name", "") or i)

    def build(hat_id: str, parent: Optional[str], seen: set) -> Dict[str, Any]:
        node = by_id[hat_id]
        kind = _hat_kind(node, r)
        assets = sorted(hat_assets.get(hat_id, []))
        alts: List[Dict[str, Any]] = []
        for a in assets:
            alts += [_entry_of(graph, e, a, tileset_asset[a]) for e in versions[a]]
        members: List[Dict[str, Any]] = []
        covers: List[str] = []
        if kind == "container":
            for m in members_of(graph, hat_id):
                mn = by_id.get(m)
                if mn is None or m in seen or not _hat_kind(mn, r):
                    continue
                seen.add(m)
                sub = build(m, hat_id, seen)
                members.append(sub)
                covers += sub["covers"] if sub["hat_kind"] == "container" else [m]
        mixed = any(x["tileset"] for x in alts) and (
            kind == "container" or any(not x["tileset"] for x in alts))
        reasons = []
        for x in alts:
            x["reason"] = ("packaging" if x["tileset"] and mixed
                           else "fidelity" if x["master"] else "lod")
        by_asset: Dict[str, List[Dict[str, Any]]] = {}
        for x in alts:
            by_asset.setdefault(x["asset_id"], []).append(x)
        if any(any(x["master"] for x in xs) and any(not x["master"] for x in xs)
               for xs in by_asset.values()):
            reasons.append("fidelity")
        if any(len({x["lod_level"] for x in xs if not x["master"]}) >= 2
               for xs in by_asset.values()):
            reasons.append("lod")
        if mixed:
            reasons.append("packaging")
        coverage = None
        if kind == "container" and alts:
            coverage = "unmeasured"
            if bounds:
                alt_box = next((bounds[i] for i in [hat_id] + [x["id"] for x in alts]
                                + assets if i in bounds), None)
                boxes = {m: bounds[m] for m in covers if m in bounds}
                if alt_box is not None and boxes and len(boxes) == len(covers):
                    union = _box_union(list(boxes.values()))
                    inter = _box_volume(_box_inter(alt_box, union))
                    iou = inter / max(1e-12, _box_volume(alt_box) + _box_volume(union) - inter)
                    inside = [m for m, b in boxes.items()
                              if all(alt_box[0][i] <= (b[0][i] + b[1][i]) / 2 <= alt_box[1][i]
                                     for i in range(3))]
                    if iou >= SAME_COVERAGE_IOU:
                        coverage = "whole"
                    elif len(inside) == len(covers):
                        # every model inside, and the alternative much larger: it
                        # covers MORE than the container — the alternative of a
                        # larger one, never «more or less» (E.D. 17 Oct 2026)
                        coverage = "more"
                        warnings.append({
                            "code": "partial_coverage", "hat": hat_id, "ids": sorted(inside),
                            "message": f"the alternative of {name(hat_id)!r} covers more than "
                                       f"its {len(covers)} models (boxes, IoU {iou:.2f})",
                            "cure": "put in the container every model the alternative covers, "
                                    "or declare it on the container that holds them"})
                    else:
                        coverage = "partial"
                        warnings.append({
                            "code": "partial_coverage", "hat": hat_id, "ids": sorted(inside),
                            "message": f"the alternative of {name(hat_id)!r} covers "
                                       f"{len(inside)} of its {len(covers)} models "
                                       f"(boxes, IoU {iou:.2f})",
                            "cure": "make a sub-container of the covered models "
                                    "(make_subcontainer) and declare the alternative "
                                    "its own (declare_alternative)"})
        if kind == "container" and alts and len(epochs(hat_id)) > 1:
            warnings.append({
                "code": "epochs", "hat": hat_id, "ids": epochs(hat_id),
                "message": f"{name(hat_id)!r} has an alternative and its members lie in "
                           f"{len(epochs(hat_id))} epochs ({', '.join(name(x) for x in epochs(hat_id))}): "
                           f"an alternative does not cross epochs",
                "cure": "one sub-container per epoch, each with its own alternative"})
        out = {"hat": hat_id, "hat_kind": kind, "name": name(hat_id),
               "node_type": str(getattr(node, "node_type", "") or ""),
               "epochs": epochs(hat_id), "assets": assets, "alternatives": alts,
               "reasons": reasons, "members": members,
               "covers": covers if kind == "container" else [hat_id],
               "coverage": coverage, "parent": parent}
        if kind == "container":
            # MICRO-ASSETS-LIVELLI · the choice written in the graph, by use
            out["active"] = active_choices(graph, hat_id)
        return out

    seen: set = set()
    top: List[Dict[str, Any]] = []
    containers = sorted(i for i, n in by_id.items() if _hat_kind(n, r) == "container")
    for c in containers:
        if container_of(graph, c) is None and c not in seen:
            seen.add(c)
            top.append(build(c, None, seen))
    for h in sorted(hat_assets):
        if h not in seen and _hat_kind(by_id[h], r) == "rm":
            seen.add(h)
            top.append(build(h, None, seen))
    # a model in a container that is itself in a loop of containers, or a
    # container member of a node that is not one: still a set, at the top
    for h in sorted(hat_assets):
        if h not in seen:
            seen.add(h)
            top.append(build(h, None, seen))

    for asset, hats in sorted(asset_hats.items()):
        if len(hats) < 2:
            continue
        kinds = {h: _hat_kind(by_id[h], r) for h in hats}
        if tileset_asset.get(asset) and "container" in kinds.values() and "rm" in kinds.values():
            message = (f"the tileset {name(asset)!r} has two hats: the container "
                       f"{', '.join(repr(name(h)) for h in hats if kinds[h] == 'container')} and "
                       f"the RM {', '.join(repr(name(h)) for h in hats if kinds[h] == 'rm')}")
            cure = ("if it covers the whole container, it is its alternative: remove the RM's "
                    "link (declare_alternative onto the container); if it is one piece among "
                    "the others, it is a member: remove the container's link")
        else:
            message = (f"{name(asset)!r} has {len(hats)} hats "
                       f"({', '.join(repr(name(h)) for h in hats)}): one object, one hat")
            cure = "keep the hat that says what it represents and remove the other links"
        warnings.append({"code": "two_hats", "hat": hats[0], "ids": sorted(hats) + [asset],
                         "message": message, "cure": cure})
    for facet, version, asset in direct_on_version:
        for hat in asset_hats.get(asset, []):
            if hat == facet:
                continue
            if set(epochs(hat)) != set(epochs(facet)):
                warnings.append({
                    "code": "epochs", "hat": hat, "ids": [facet, version, asset],
                    "message": f"{name(version)!r}, a version of {name(asset)!r}, is linked by "
                               f"{name(facet)!r} in another epoch than its hat {name(hat)!r}: "
                               f"two alternatives of one hat in different epochs",
                    "cure": "the hat is said once, on the master: remove the link on the "
                            "version (or make it an asset of its own with its own hat)"})

    flat = list(iter_sets({"sets": top}))
    by_reason = {k: sum(1 for s in flat if k in s["reasons"]) for k in r.get("reasons") or ()}
    counts = {"sets": len(flat),
              "with_alternatives": sum(1 for s in flat if len(s["alternatives"]) >= 2
                                       or (s["hat_kind"] == "container" and s["alternatives"])),
              "containers": sum(1 for s in flat if s["hat_kind"] == "container"),
              "by_reason": by_reason,
              "entries": sum(len(s["alternatives"]) for s in flat)}
    return {"sets": top, "warnings": warnings, "counts": counts}


def iter_sets(result: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    """Every set of :func:`alternative_sets`, containers before their
    members, depth first."""
    stack = list(reversed(result.get("sets") or []))
    while stack:
        s = stack.pop()
        yield s
        stack.extend(reversed(s.get("members") or []))


def find_set(result: Dict[str, Any], hat_id: str) -> Optional[Dict[str, Any]]:
    """The set whose hat is ``hat_id``, at any level, or None."""
    return next((s for s in iter_sets(result) if s["hat"] == hat_id), None)


# ── the choice, at both levels ───────────────────────────────────────────────

def _declares(s: Dict[str, Any], use: str) -> bool:
    return any(not x.get("master") and use in (x.get("use") or [])
               for x in s.get("alternatives") or [])


def _members_declare(s: Dict[str, Any], use: str) -> bool:
    return any(_declares(m, use) or _members_declare(m, use) for m in s.get("members") or [])


def choose_alternative(aset: Dict[str, Any], use: Any,
                       prefer_level: Optional[str] = None,
                       force: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The one alternative to light in a set of :func:`alternative_sets`.

    * An RM set: :func:`choose_version` on its alternatives, with ``level:
      "rm"``.
    * A container set: the container's own alternative (a tileset of the
      whole) when one of its versions declares ANY of the uses — the version
      chosen with the uses in order, ``level: "container"``, the members go
      off (MICRO of 17 Oct: «a livello di contenitore, il tileset se c'è
      un'alternativa con uso adatto al viewer»); else the members (``level:
      "members"``, ``use`` the first use one of them declares), each with its
      master when none declares any. ``force``
      (``"container"`` | ``"members"``) is the hand choice and overrides the
      use. With ``level: "members"`` the answer has ``members: {hat: choice}``,
      each member choosing with the same uses. A container with an
      alternative and NO member lights the alternative whatever the uses
      (E.D. 25 Oct 2026), unless ``force="members"``.

    Returns ``{entry, reason, use, note, level, hat, members}``."""
    from .versions import choose_version
    uses = [use] if isinstance(use, str) else list(use or [])
    hat = aset.get("hat")
    if force is None and aset.get("hat_kind") == "container":
        # MICRO-ASSETS-LIVELLI (E.D., 13 Nov 2026) · the choice the graph
        # keeps for these uses (:func:`set_active_alternative`) is the hand's
        force = active_of(aset.get("active") or {}, uses)
    if aset.get("hat_kind") != "container":
        ch = choose_version(aset.get("alternatives") or [], uses, prefer_level)
        if ch is None:
            return None
        return {**ch, "level": "rm", "hat": hat, "members": None}

    def members(note=""):
        out = {m["hat"]: choose_alternative(m, uses, prefer_level)
               for m in aset.get("members") or []}
        return {"entry": None, "reason": "members", "use": None, "note": note,
                "level": "members", "hat": hat, "members": out}

    own = aset.get("alternatives") or []
    if own and not aset.get("members") and force != "members":
        # E.D. 25 Oct 2026 · a container with an alternative and no member: the
        # alternative is all there is to light, whatever the uses declare
        ch = choose_version(own, uses, prefer_level)
        note = "" if force == "container" else "no members: the container's alternative"
        return {**ch, "note": ch.get("note") or note,
                "level": "container", "hat": hat, "members": None}
    if force == "container" and own:
        ch = choose_version(own, uses, prefer_level)
        return {**ch, "level": "container", "hat": hat, "members": None}
    if force == "members" or not own:
        out = members("chosen by hand" if force == "members" else "")
        out["use"] = None if force == "members" else next(
            (u for u in uses if _members_declare(aset, u)), None)
        return out
    if any(_declares(aset, u) for u in uses):
        ch = choose_version(own, uses, prefer_level)
        return {**ch, "level": "container", "hat": hat, "members": None}
    out = members()
    out["use"] = next((u for u in uses if _members_declare(aset, u)), None)
    if out["use"] is None:
        out["note"] = f"no version for {', '.join(uses) or 'no use'}: the members, each with its master"
    return out


# ── MICRO-ASSETS-LIVELLI · the active alternative, kept in the graph ─────────
#
# E.D., 13 Nov 2026: inside a container the meshes and the tileset are, by
# default, ALTERNATIVES of each other — one is seen, or the other. The person
# may change the one lit for a use, and the choice is written in the graph,
# where every reader (EMStudio, EM Tools, Heriverse) finds the same answer: a
# property of the CONTAINER, ``data.active_alternative`` (node datamodel,
# RepresentationModelNodeGroup.properties.active_alternative), a map from a
# use — or a target of Archive › Assets (``mobile``, ``web``, ``desk``) — to
# ``"container"`` (its own alternative, the tileset) or ``"members"`` (the
# models, each with its version); ``"*"`` for every use not named. No key: the
# rule of :func:`choose_alternative` (the tileset when it declares the use).

ACTIVE_KEY = "active_alternative"
ACTIVE_WHICH = ("container", "members")


def active_choices(graph, group_id: str) -> Dict[str, str]:
    """The choices a container keeps, ``{use: "container" | "members"}``
    (only well-formed entries)."""
    node = _node(graph, group_id)
    raw = _data(node).get(ACTIVE_KEY) if node is not None else None
    if not isinstance(raw, dict):
        return {}
    return {str(k): str(v) for k, v in raw.items() if v in ACTIVE_WHICH}


def active_of(choices: Dict[str, str], uses: Iterable[str]) -> Optional[str]:
    """The choice for these uses: the first use named, else ``"*"``, else
    None (the rule decides)."""
    for u in list(uses or []):
        if u in choices:
            return choices[u]
    return choices.get("*")


def set_active_alternative(graph, group_id: str, which: Optional[str],
                           use: str = "*") -> Dict[str, Any]:
    """Write which alternative a container lights for ``use`` (``"*"``: every
    use not named): ``"container"`` (its own alternative, the tileset) or
    ``"members"`` (its models); ``None`` takes the choice away (the rule
    decides again). Idempotent. → ``{group, use, which, choices}``."""
    node = _node(graph, group_id)
    if getattr(node, "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{group_id!r} is not an RM container")
    if which is not None and which not in ACTIVE_WHICH:
        raise ValueError(f"which is one of {ACTIVE_WHICH} or None, not {which!r}")
    d = _data(node)
    choices = active_choices(graph, group_id)
    if which is None:
        choices.pop(str(use), None)
    else:
        choices[str(use)] = which
    if choices:
        d[ACTIVE_KEY] = choices
    else:
        d.pop(ACTIVE_KEY, None)
    return {"group": group_id, "use": use, "which": which, "choices": dict(choices)}


# ── MICRO-ASSETS-LIVELLI · the containers by hand (Archive › Assets) ─────────
#
# A row dragged onto a container, a container made from a selection: the
# graph's own gestures, so that EMStudio's page carries no rule of its own.
# Membership is m:n (E.D. 23 Oct 2026); the file on disk never moves — the
# graph changes, not the tree of folders.

def put_in_container(graph, node_id: str, group_id: str, *,
                     move_from: Optional[str] = None) -> Dict[str, Any]:
    """``node_id`` (a model or a container) becomes a MEMBER of ``group_id``
    (``is_in_representation_model_group``). With ``move_from`` it leaves that
    container (a move); without, it is added and keeps the others (m:n).
    A container cannot enter itself nor one of its own members. Idempotent.
    → ``{node, group, added, left}``."""
    group = _node(graph, group_id)
    if getattr(group, "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{group_id!r} is not an RM container")
    node = _node(graph, node_id)
    if node is None:
        raise ValueError(f"{node_id!r} is not a node of this graph")
    if node_id == group_id or (getattr(node, "node_type", "") == GROUP_NODE_TYPE
                               and group_id in _inside(graph, node_id)):
        raise ValueError(f"{getattr(node, 'name', node_id)!r} cannot enter a container it holds")
    left = []
    if move_from and move_from != group_id:
        for e in list(graph.edges):
            if e.edge_type == EDGE_MEMBER and e.edge_source == node_id and e.edge_target == move_from:
                graph.remove_edge(e.edge_id)
                left.append(move_from)
    added = group_id not in containers_of(graph, node_id)
    if added:
        graph.add_edge(f"{node_id}_{EDGE_MEMBER}_{group_id}", node_id, group_id, EDGE_MEMBER)
    return {"node": node_id, "group": group_id, "added": added, "left": left}


def _inside(graph, group_id: str) -> List[str]:
    """Every container under ``group_id`` (its sub-containers, deep)."""
    out, todo = [], [group_id]
    while todo:
        g = todo.pop()
        for m in members_of(graph, g):
            if getattr(_node(graph, m), "node_type", "") == GROUP_NODE_TYPE and m not in out:
                out.append(m)
                todo.append(m)
    return out


def new_document(graph, name: str, *, description: str = "", date: Any = None,
                 author_id: Optional[str] = None, epoch_id: Optional[str] = None,
                 node_id: Optional[str] = None) -> str:
    """MICRO-SPAZIO-CONTAINER p.2 · a Document born to publish a survey («the
    document as the handle», E.D. 13 Nov 2026): its name (the study's D.nn,
    chosen by the caller), what it documents (``description``), when it came
    into being (``data.absolute_time_start``, the node's own field, as the
    GraphML importer keeps it), its author (``has_author`` to an existing
    AuthorNode) and the epoch it is born in (``has_first_epoch``: the
    Document's own; the container it publishes does NOT take it,
    MICRO-D-GIS-DOCUMENTI p.6 — :func:`create_container` gives the container
    the epoch directly).
    → the new node's id."""
    import uuid
    from ..nodes.document_node import DocumentNode
    name = str(name or "").strip()
    if not name:
        raise ValueError("a document needs a name")
    for ref, kind in ((author_id, None), (epoch_id, "EpochNode")):
        if ref and _node(graph, ref) is None:
            raise ValueError(f"{ref!r} is not a node of this graph")
        if ref and kind and getattr(_node(graph, ref), "node_type", "") != kind:
            raise ValueError(f"{ref!r} is not an epoch")
    nid = node_id or str(uuid.uuid4())
    graph.add_node(DocumentNode(node_id=nid, name=name, description=str(description or ""), data={}))
    if date not in (None, ""):
        from ..data_to_nodes import set_date
        set_date(graph, nid, date)
    if author_id:
        graph.add_edge(f"{nid}_has_author_{author_id}", nid, author_id, "has_author")
    if epoch_id:
        graph.add_edge(f"{nid}_has_first_epoch_{epoch_id}", nid, epoch_id, "has_first_epoch")
    return nid


def create_container(graph, label: str, *, epoch_id: Optional[str] = None,
                     document_id: Optional[str] = None,
                     members: Sequence[str] = (), group_id: Optional[str] = None,
                     document: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A new RM container named ``label``: its epoch reaches it with
    ``has_representation_model`` (EpochNode → container, admitted by the
    connections datamodel; :func:`container_own_epochs` reads it — the
    «default» epochs, the members keep theirs), the Document that publishes it
    the same (Document → container, as «Survey 2015» under D.01), and
    ``members`` put in it (added: m:n). The id follows :func:`group_id_for`
    (from the document when given), ``-2``… when taken.
    → ``{group_id, created, members}``."""
    from ..nodes.group_node import RepresentationModelNodeGroup
    label = str(label or "").strip()
    if not label:
        raise ValueError("a container needs a name")
    doc_born = None
    if document and not document_id:
        # MICRO-SPAZIO-CONTAINER p.2 · a new Document, born with the container
        doc_born = document_id = new_document(graph, str(document.get("name") or ""),
                                              description=str(document.get("description") or label),
                                              date=document.get("date"), author_id=document.get("author") or None,
                                              epoch_id=epoch_id)
    for ref, kind in ((epoch_id, "EpochNode"), (document_id, None)):
        if ref and _node(graph, ref) is None:
            raise ValueError(f"{ref!r} is not a node of this graph")
        if ref and kind and getattr(_node(graph, ref), "node_type", "") != kind:
            raise ValueError(f"{ref!r} is not an epoch")
    gid = group_id or group_id_for(label, document_id or "")
    base, n = gid, 2
    while _node(graph, gid) is not None:
        gid = f"{base}-{n}"
        n += 1
    graph.add_node(RepresentationModelNodeGroup(node_id=gid, name=label, description=""))
    for src in (epoch_id, document_id):
        if src:
            graph.add_edge(f"{src}_has_representation_model_{gid}", src, gid,
                           "has_representation_model")
    put = [m for m in members if put_in_container(graph, m, gid)["added"]]
    return {"group_id": gid, "created": True, "members": put, "document_born": doc_born}


# ── MICRO-SPAZIO-CONTAINER · a survey's epochs, said and aligned ─────────────

def _is_tileset_hat(graph, hat_id: str, rule: Dict[str, Any]) -> bool:
    for a in _linked_3d_assets(graph, hat_id, rule):
        if is_tileset(_data(_node(graph, a)), rule):
            return True
        for e in graph.edges:
            if e.edge_type == EDGE_HAT and e.edge_source == hat_id and is_tileset(_data(_node(graph, e.edge_target)), rule):
                return True
    return False


def container_epoch_check(graph, group_id: str,
                          rule: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """What a container says of its epochs, for Archive › Assets and the
    Outliner.

    MICRO-TESTATE-COERENTI p.11 (E.D. 13 Nov 2026, 17:05, «come in EM Tools: usavo
    il container per assegnare epoche in blocco, poi metto modelli specifici
    nelle epoche che voglio»): a container has an epoch only when it
    DECLARES one (:func:`container_own_epochs`: an epoch reaching it; never
    the Document publishing it, MICRO-D-GIS-DOCUMENTI p.6) — never by the tileset it holds nor by its
    members (until this MICRO the reference took its tilesets' epochs too:
    Survey2015 lay in 2015 «di risulta»). A member WITHOUT an epoch of its
    own lives in the container's (the assignment in block: ``follows``); a
    member WITH one lives there by its own choice (``own_choice``) — a
    legitimate override, not an error, so nothing is «out of step» any more
    (``mismatched`` stays, always empty, for the clients of 1.6.0.dev111).
    A view: nothing is written. → ``{group, name, documents, own, reference
    (= own), tilesets, members: [{id, name, epochs, follows, own_choice,
    ok}], following, own_choice, mismatched, no_epoch}`` — ``no_epoch`` when
    neither the container nor any member lies in an epoch."""
    r = _rule(rule)
    node = _node(graph, group_id)
    if getattr(node, "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{group_id!r} is not an RM container")
    docs = sorted({e.edge_source for e in graph.edges
                   if e.edge_type == "has_representation_model" and e.edge_target == group_id
                   and str(getattr(_node(graph, e.edge_source), "node_type", "")) == "document"})
    own = container_own_epochs(graph, group_id, r)
    members = [m for m in members_of(graph, group_id, deep=True)]
    tiles = [m for m in members if _is_tileset_hat(graph, m, r)]
    rows, following, chosen = [], [], []
    for m in members:
        eps = _epochs_reaching(graph, [m], r)
        follows = not eps
        choice = bool(eps) and set(eps) != set(own)
        rows.append({"id": m, "name": str(getattr(_node(graph, m), "name", "") or m), "epochs": eps,
                     "follows": follows, "own_choice": choice, "ok": True})
        (following if follows else chosen if choice else []).append(m)
    no_epoch = not own and not _epochs_reaching(graph, members, r)
    return {"group": group_id, "name": str(getattr(node, "name", "") or group_id), "documents": docs,
            "own": own, "reference": list(own), "tilesets": tiles, "members": rows,
            "following": following, "own_choice": chosen, "mismatched": [], "no_epoch": no_epoch}


def container_checks(graph, rule: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """:func:`container_epoch_check` for every container of the graph."""
    return [container_epoch_check(graph, n.node_id, rule) for n in graph.nodes
            if getattr(n, "node_type", "") == GROUP_NODE_TYPE]


def align_member_epochs(graph, group_id: str, *, dry_run: bool = False,
                        rule: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """«Segui il container» for every member with an epoch of its own
    (MICRO-TESTATE-COERENTI p.11): each loses its epoch edges (``epoch_edge``)
    and so lives in the container's declared epoch. Asked with a preview
    (``dry_run``) and a confirmation. Refused when the container declares no
    epoch: the members would fall out of every epoch. → ``{group,
    reference, changes: [{id, name, removed, added}]}``."""
    r = _rule(rule)
    chk = container_epoch_check(graph, group_id, r)
    ref = chk["reference"]
    if not ref:
        raise ValueError(f"{chk['name']!r} declares no epoch: its members would lie in none")
    changes = []
    for row in chk["members"]:
        if not row["own_choice"]:
            continue
        changes.append({"id": row["id"], "name": row["name"], "removed": list(row["epochs"]), "added": []})
        if dry_run:
            continue
        for e in list(graph.edges):
            if e.edge_type == r.get("epoch_edge") and e.edge_target == row["id"] and e.edge_source in row["epochs"]:
                graph.remove_edge(e.edge_id)
    return {"group": group_id, "reference": ref, "changes": changes, "dry_run": dry_run}


def rename_container(graph, group_id: str, label: str) -> Dict[str, Any]:
    """A container's name (its id stays)."""
    node = _node(graph, group_id)
    if getattr(node, "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{group_id!r} is not an RM container")
    label = str(label or "").strip()
    if not label:
        raise ValueError("a container needs a name")
    old = node.name
    node.name = label
    return {"group": group_id, "old": old, "name": label}


def empty_container(graph, group_id: str) -> Dict[str, Any]:
    """Every member leaves the container (their other containers, epochs and
    documents stay); its own alternative (``has_linked_resource``) stays
    with it. → ``{group, left}``."""
    if getattr(_node(graph, group_id), "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{group_id!r} is not an RM container")
    left = []
    for e in list(graph.edges):
        if e.edge_type == EDGE_MEMBER and e.edge_target == group_id:
            graph.remove_edge(e.edge_id)
            left.append(e.edge_source)
    return {"group": group_id, "left": left}


def remove_container(graph, group_id: str) -> Dict[str, Any]:
    """An EMPTY container goes, with its edges (its epochs, its document, the
    container it is in). One with members, or with an alternative of its own,
    is refused: empty it first, or move its alternative."""
    if getattr(_node(graph, group_id), "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{group_id!r} is not an RM container")
    if members_of(graph, group_id):
        raise ValueError("the container is not empty: empty it first")
    if any(e.edge_type == EDGE_HAT and e.edge_source == group_id for e in graph.edges):
        raise ValueError("the container has an alternative of its own: move it to another first")
    graph.remove_node(group_id)
    return {"group": group_id, "removed": True}


# ── MICRO-TESTATE-COERENTI p.9 · a container completed and changed after ─────

def leave_container(graph, node_id: str, group_id: str) -> Dict[str, Any]:
    """``node_id`` leaves ``group_id`` (its other containers, epochs and
    documents stay): the Outliner's drag out of a container. → ``{node,
    group, left}``."""
    if getattr(_node(graph, group_id), "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{group_id!r} is not an RM container")
    left = False
    for e in list(graph.edges):
        if e.edge_type == EDGE_MEMBER and e.edge_source == node_id and e.edge_target == group_id:
            graph.remove_edge(e.edge_id)
            left = True
    return {"node": node_id, "group": group_id, "left": left}


def unpublish_container(graph, group_id: str, document_id: str) -> Dict[str, Any]:
    """The Document no longer publishes the container (its edge
    ``has_representation_model`` → container goes; the Document stays, with
    what else it publishes). → ``{group, document, removed}``."""
    if getattr(_node(graph, group_id), "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{group_id!r} is not an RM container")
    removed = False
    for e in list(graph.edges):
        if e.edge_type == "has_representation_model" and e.edge_source == document_id and e.edge_target == group_id:
            graph.remove_edge(e.edge_id)
            removed = True
    return {"group": group_id, "document": document_id, "removed": removed}


def remove_alternative(graph, group_id: str, resource_id: str) -> Dict[str, Any]:
    """The container no longer hats the asset of ``resource_id``: its edge
    ``has_linked_resource`` goes. The asset is left WITHOUT a hat — it is drawn
    nowhere until it gets one again (:func:`declare_alternative`, or an RM):
    the answer says it. → ``{group, asset, removed, warnings}``."""
    if getattr(_node(graph, group_id), "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{group_id!r} is not an RM container")
    asset = asset_of(graph, resource_id)
    removed = False
    for e in list(graph.edges):
        if e.edge_type == EDGE_HAT and e.edge_source == group_id and e.edge_target in (asset, resource_id):
            graph.remove_edge(e.edge_id)
            removed = True
    warn = [] if hats_of(graph, asset) else [f"{getattr(_node(graph, asset), 'name', asset)!r} has no hat now: "
                                            f"it is drawn in no epoch until it gets one"]
    return {"group": group_id, "asset": asset, "removed": removed, "warnings": warn}


def container_links(graph, group_id: str, rule: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The four bonds of a container, as they are, and a SUGGESTION for each
    empty one computed from the graph (the card «Completa il container»):

    * ``documents`` who publishes it (Document → ``has_representation_model``
      → container); suggestion: the Document that already publishes most of
      its members (at least half) — «D.01 pubblica già 9 delle 10 mesh»;
    * ``epochs`` the epochs it declares (:func:`container_own_epochs`);
      suggestion: the epoch most of its members are in, else the epoch the
      container's name says — never the Document's date or epoch
      (MICRO-D-GIS-DOCUMENTI p.6);
    * ``alternatives`` the assets it hats; suggestion: a TILESET hatted by an
      RM outside the container published by the same Document, or whose
      declared master is the container's members (the same content) — never
      for an epoch alone (MICRO-D-GIS-DOCUMENTI p.7);
    * ``members`` its members (direct).

    Each suggestion ``{id, name, why: {code, n, of}}`` or None. A view."""
    r = _rule(rule)
    node = _node(graph, group_id)
    if getattr(node, "node_type", "") != GROUP_NODE_TYPE:
        raise ValueError(f"{group_id!r} is not an RM container")
    name = lambda i: str(getattr(_node(graph, i), "name", "") or i)  # noqa: E731
    is_doc = lambda i: str(getattr(_node(graph, i), "node_type", "")) == "document"  # noqa: E731
    docs = sorted({e.edge_source for e in graph.edges if e.edge_type == "has_representation_model"
                   and e.edge_target == group_id and is_doc(e.edge_source)})
    own = container_own_epochs(graph, group_id, r)
    alts = _linked_3d_assets(graph, group_id, r)
    members = members_of(graph, group_id)
    deep = members_of(graph, group_id, deep=True)
    sug: Dict[str, Any] = {"document": None, "epoch": None, "alternative": None}
    # the document
    count: Dict[str, int] = {}
    for e in graph.edges:
        if e.edge_type == "has_representation_model" and e.edge_target in deep and is_doc(e.edge_source):
            count[e.edge_source] = count.get(e.edge_source, 0) + 1
    if not docs and count:
        best = max(sorted(count), key=lambda d: count[d])
        if count[best] * 2 >= len(deep):
            sug["document"] = {"id": best, "name": name(best),
                               "why": {"code": "publishes-members", "n": count[best], "of": len(deep)}}
    # the epoch — never the Document's date or epoch (MICRO-D-GIS-DOCUMENTI
    # p.6, E.D. 15 Nov 2026): the epoch most of its members are in, else the
    # epoch its name says
    doc_for = docs[0] if docs else (sug["document"] or {}).get("id")
    if not own:
        eps: Dict[str, int] = {}
        for m in deep:
            for x in _epochs_reaching(graph, [m], r):
                eps[x] = eps.get(x, 0) + 1
        if eps:
            best = max(sorted(eps), key=lambda x: eps[x])
            sug["epoch"] = {"id": best, "name": name(best),
                            "why": {"code": "members-epoch", "n": eps[best], "of": len(deep)}}
        else:
            # an empty container named after its year («Survey2013»): the
            # epoch of that name, else the narrowest epoch holding the year
            label = name(group_id)
            epn = [n for n in graph.nodes if str(getattr(n, "node_type", "")) == "EpochNode"]
            hit = [n for n in epn if str(n.name) and re.search(rf"(?<!\d){re.escape(str(n.name))}(?!\d)", label)]
            if not hit:
                m = re.search(r"(?<!\d)(\d{3,4})(?!\d)", label)
                if m:
                    y = float(m.group(1))
                    hit = sorted((n for n in epn if getattr(n, "start_time", None) is not None
                                  and getattr(n, "end_time", None) is not None
                                  and float(n.start_time) <= y <= float(n.end_time)),
                                 key=lambda n: float(n.end_time) - float(n.start_time))
            if hit:
                sug["epoch"] = {"id": hit[0].node_id, "name": name(hit[0].node_id),
                                "why": {"code": "container-name"}}
    # the alternative — MICRO-D-GIS-DOCUMENTI p.7 (E.D. 15 Nov 2026): a
    # tileset is suggested only when THE SAME DOCUMENT publishes it, or when it
    # has THE SAME MEMBERS (its declared master — the meshes it was tiled from
    # — is exactly the meshes of the container's members: the same content).
    # Never for an epoch alone (until dev.124 a shared epoch scored +1 and
    # Survey_2015_egm2008 was offered to «Reconstruction II AC»); else no
    # suggestion, and the field stays «nessuna».
    if not alts:
        want_docs = set(docs) | ({doc_for} if doc_for else set())
        from .graph_compose import tileset_master
        mine = set()
        for m in deep:
            mine |= set(_linked_3d_assets(graph, m, r))
        best, why = None, None
        for n in graph.nodes:
            if _hat_kind(n, r) != "rm" or n.node_id in deep or not _is_tileset_hat(graph, n.node_id, r):
                continue
            if any(e.edge_type == "has_representation_model" and e.edge_target == n.node_id and e.edge_source in want_docs
                   for e in graph.edges):
                best, why = n.node_id, "same-document"
                break
            if mine and why is None:
                for t in _linked_3d_assets(graph, n.node_id, r):
                    if not is_tileset(_data(_node(graph, t)), r):
                        continue
                    try:
                        srcs = {asset_of(graph, x["id"]) for x in tileset_master(graph, t)["sources"]}
                    except ValueError:
                        continue
                    if srcs and srcs == mine:
                        best, why = n.node_id, "same-members"
                        break
        if best:
            sug["alternative"] = {"id": best, "name": name(best), "why": {"code": why}}
    return {"group": group_id, "name": name(group_id),
            "documents": [{"id": d, "name": name(d)} for d in docs],
            "epochs": [{"id": x, "name": name(x)} for x in own],
            "alternatives": [{"id": a, "name": name(a)} for a in alts],
            "members": [{"id": m, "name": name(m)} for m in members],
            "suggestions": sug}
