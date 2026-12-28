"""The simulation of a stratigraphic event, read by its names (MICRO-COL7, E.D.
28 Dec 2026).

A simulation is a DOCUMENT (its files are masters and a consultation copy, its
act a ``process`` of kind ``simulation``); the bodies that move in it are the
SHAPE of the event: ``SE has_semantic_shape → SemanticShape`` with the animated
``.glb``. It is not a representation model: what moves are proxies, some of a
fragment that was found, some of a piece nobody found.

Which is which is said by the NAME of the object in the ``.glb``: the name of a
find (SF) of the graph → that fragment; any other name → a hypothesised piece,
that lives only in the simulation and never becomes a node. Nothing is computed
on the geometry and nothing is written: only the JSON of the file is read.
"""

from __future__ import annotations

from os import PathLike
from pathlib import Path
from typing import Any, Dict, List, Union

from .names import clean_name

__all__ = ["glb_motion", "simulation_pieces"]


def glb_motion(glb: Union[bytes, str, "PathLike[str]"]) -> Dict[str, Any]:
    """The bodies of a ``.glb`` and how long they move:
    ``{bodies: [{name, moving}], duration, clips}``.

    A body is an animated node, or a node with a mesh that hangs from no
    animated one; in the order of the file. ``duration`` in seconds, the last
    key of the longest clip (glTF times start at zero), None when nothing is
    animated; ``clips`` the names of the animations."""
    from .resources.detail import _glb_parts
    js, _bin = _glb_parts(bytes(glb) if isinstance(glb, (bytes, bytearray)) else Path(glb).read_bytes())
    nodes, accessors = js.get("nodes") or [], js.get("accessors") or []
    moving, last, clips = set(), [], []
    for clip in js.get("animations") or []:
        clips.append(str(clip.get("name") or ""))
        samplers = clip.get("samplers") or []
        for channel in clip.get("channels") or []:
            node = (channel.get("target") or {}).get("node")
            if node is None:
                continue
            moving.add(node)
            times = accessors[samplers[channel["sampler"]]["input"]]
            if times.get("max"):
                last.append(float(times["max"][0]))
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children") or []}

    def carried(i: int) -> bool:
        seen = set()
        while i in parent and i not in seen:
            seen.add(i)
            i = parent[i]
            if i in moving:
                return True
        return False

    bodies = [{"name": str(n.get("name") or ""), "moving": i in moving} for i, n in enumerate(nodes)
              if i in moving or ("mesh" in n and not carried(i))]
    return {"bodies": bodies, "duration": max(last) if last else None, "clips": clips}


def simulation_pieces(graph, event_id: str, glb: Union[bytes, str, "PathLike[str]"]) -> Dict[str, Any]:
    """The pieces of the simulation of the event ``event_id``:

    ``{event, units, found, hypothesised, still, missing, duration, clips}`` —
    ``units`` the units the event produces (``changed_from`` the one below it;
    without one, the units ``is_after`` the event); ``found`` ``[{name, node,
    in_unit, moving}]`` the bodies with the name of an SF, ``in_unit`` when it
    ``is_part_of`` one of ``units``; ``hypothesised`` the names of the moving
    bodies that are no SF; ``still`` those of the bodies that are no SF and do
    not move (a floor, a wall: the scene the pieces fall on); ``missing``
    ``[{name, node}]`` the SF of ``units`` the simulation leaves out;
    ``duration`` and ``clips`` as :func:`glb_motion`.

    Names are compared whole, without the white space at their ends and with
    the characters a file cannot hold written as ``_``: ``SF12.001`` is not
    ``SF12``. Read-only."""
    from .resolvers.provenance import EdgeIndex
    from .unit_life import _sequence, passages
    ix = EdgeIndex(graph)
    if ix.nt(event_id) != "SE":
        raise ValueError(f"'{event_id}' is not a stratigraphic event (SE)")
    units = list(dict.fromkeys(p["newer"] for p in passages(graph, index=ix) if p["event"] == event_id)) \
        or list(_sequence(ix)[1].get(event_id, ()))
    inside = [s for u in units for s in ix.sources(u, "is_part_of") if ix.nt(s) == "SF"]
    by_name: Dict[str, str] = {}
    # a find of the unit first, when two of the graph share a name
    for nid in [*inside, *(n for n in ix.nodes if ix.nt(n) == "SF")]:
        name = clean_name(getattr(ix.node(nid), "name", "") or "")
        if name:
            by_name.setdefault(name, nid)
    motion = glb_motion(glb)
    found: List[Dict[str, Any]] = []
    hypothesised, still = [], []
    for body in motion["bodies"]:
        nid = by_name.get(clean_name(body["name"]))
        if nid is not None:
            found.append({"name": body["name"], "node": nid, "in_unit": nid in inside, "moving": body["moving"]})
        else:
            (hypothesised if body["moving"] else still).append(body["name"])
    there = {f["node"] for f in found}
    return {"event": event_id, "units": units, "found": found, "hypothesised": hypothesised, "still": still,
            "missing": [{"name": getattr(ix.node(n), "name", "") or n, "node": n}
                        for n in dict.fromkeys(inside) if n not in there],
            "duration": motion["duration"], "clips": motion["clips"]}
