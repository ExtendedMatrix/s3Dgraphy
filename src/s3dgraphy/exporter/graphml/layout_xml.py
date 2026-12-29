"""The layout groups in a GraphML (MICRO-LAY1, E.D. 29 Dec 2026).

A layout group leaves as a yEd folder without a colour of the EM palette, and
its **sign** is the graph-level key ``_s3d_layout_groups``: the list of the
groups with their ids. A folder whose id is in the list is read back as a layout
group; any other folder without a role is a group to reconcile, as always.

yEd nests a node in one folder only, and there an activity or a container (that
say something) come first: the members that are drawn elsewhere, and the groups
with no folder at all, are in the key alone. What the drawing shows counts more
than the key: a node put in the folder in yEd is a member, one taken out is not,
a folder taken away is a group dissolved.

``ET`` is the caller's, as in :mod:`.generic_xml`.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from .generic_xml import _dump, _load, declare
from .notes_xml import NS_G

KEY_ID, ATTR_NAME = "d_s3d_layout_groups", "_s3d_layout_groups"
#: only in the key: has the group a folder, and who was drawn in it
FOLDER, DRAWN = "folder", "drawn"


def plan(groups: List[Dict[str, Any]], drawable: Set[str]) -> List[Dict[str, Any]]:
    """The groups that get a folder, the outer ones first, each with ``drawn``:
    its members that are placed in it (``drawable``: the nodes that no other box
    holds). A group with nothing to draw in it, or in the groups inside it, has
    no folder."""
    by_id = {g["id"]: g for g in groups}
    drawn = {g["id"]: [m for m in g["members"] if m in drawable] for g in groups}
    wanted: Set[str] = set()
    depth: Dict[str, int] = {}
    for g in groups:
        line = [g["id"]]
        while by_id[line[-1]].get("parent"):
            line.append(by_id[line[-1]]["parent"])
        depth[g["id"]] = len(line)
        if drawn[g["id"]]:
            wanted.update(line)
    return [{**g, DRAWN: drawn[g["id"]]} for g in sorted(groups, key=lambda g: depth[g["id"]])
            if g["id"] in wanted]


def write(ET: Any, root: Any, graph_elem: Any, groups: Optional[List[Dict[str, Any]]],
          folders: Dict[str, List[str]]) -> None:
    """Write the key, in the place of an older one. ``folders``: group id → who
    is drawn in its folder."""
    key = next((k.get("id") for k in root.findall(f"{NS_G}key") if k.get("attr.name") == ATTR_NAME), None)
    for d in [d for d in graph_elem.findall(f"{NS_G}data") if key and d.get("key") == key]:
        graph_elem.remove(d)
    if not groups:
        return
    declare(ET, root, ATTR_NAME, KEY_ID, "graph")
    d = ET.Element(f"{NS_G}data")
    d.set("key", key or KEY_ID)
    d.text = _dump({"groups": [{**g, FOLDER: g["id"] in folders, DRAWN: folders.get(g["id"], [])}
                               for g in groups]})
    graph_elem.insert(0, d)


def read(root: Any) -> List[Dict[str, Any]]:
    """The groups of the key; empty when the file has none."""
    key = next((k.get("id") for k in root.findall(f"{NS_G}key") if k.get("attr.name") == ATTR_NAME), None)
    for g in root.findall(f"{NS_G}graph") if key else ():
        for d in g.findall(f"{NS_G}data"):
            if d.get("key") == key:
                found = _load(d.text).get("groups")
                return [r for r in found if isinstance(r, dict) and isinstance(r.get("id"), str)
                        ] if isinstance(found, list) else []
    return []


def as_drawn(groups: Iterable[Dict[str, Any]], folders: Dict[str, Tuple[str, List[str], Optional[str]]]
             ) -> List[Dict[str, Any]]:
    """The groups of the key, corrected by the drawing. ``folders``: group id →
    ``(name, ids of the nodes in it, id of the layout folder around it)``."""
    out = []
    for g in groups:
        rec = {k: v for k, v in g.items() if k not in (FOLDER, DRAWN)}
        members = [str(m) for m in g.get("members") or []]
        if g["id"] in folders:
            name, inside, around = folders[g["id"]]
            was = set(g.get(DRAWN) or [])
            members = [m for m in members if m in inside or m not in was]
            members += [m for m in inside if m not in members]
            rec["name"] = name or rec.get("name") or ""
            if around:
                rec["parent"] = around
            else:
                rec.pop("parent", None)
        elif g.get(FOLDER):
            continue                                # ungrouped in yEd
        out.append({**rec, "members": members})
    return out
