"""MICRO-PX10 · the names of the units: a space at the ends is a typo.

E.D., 4 Dec 2026 (a rule of his brain): spaces INSIDE a name are allowed by
design — discouraged at most, never an error; a space at the END (or the
beginning) of a name is a typo, and it goes by itself when a graph is loaded
and when it is saved, noted only in the log. The Basilica had 43 proxies
named ``BSL.xxx `` whose unit could not be found by its exact name.

This is s3Dgraphy's because the importers and the exporter are: an em.json
or a GraphML read here gives names without those spaces, whoever reads it
(EM Tools, the bridge of EMStudio, a script). A name whose trimmed form
another unit already has is left as it is: two units would become one name.

MICRO-PX11 (E.D., 4 Dec 2026 evening): a name becomes a FILE
(``proxies/<code>/<unit>.glb``), so a separator a file name cannot hold
(``/ \\ : * ? " < > |``) goes too, replaced by ``_``; and the space at the end
is always the error — a unit ``US1 `` beside a ``US1`` goes into it. The same
rule lives in EM Tools (``sync_manager.project_files``) and in EMStudio
(``proxy-association.ts``).
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

log = logging.getLogger("s3dgraphy.names")


def trimmed(name: Any) -> Any:
    """``name`` without the white space at its ends (a non-string unchanged)."""
    return name.strip() if isinstance(name, str) else name


#: MICRO-PX11 · the characters a file name cannot hold (Windows' list, which
#: holds the others'): a unit's name becomes a file (``proxies/BSL/<unit>.glb``)
FILE_SEPARATORS = '/\\:*?"<>|'
#: what takes their place in the name (E.D., 4 Dec 2026: «_», what EMStudio
#: and dtcstamp already did)
SEPARATOR_SUBSTITUTE = "_"


def file_safe(name: Any) -> Any:
    """``name`` with each of :data:`FILE_SEPARATORS` replaced by ``_``
    (``30395/30389`` → ``30395_30389``); ``=`` and ``+`` stay: a file can
    hold them. A non-string unchanged."""
    if not isinstance(name, str):
        return name
    return "".join(SEPARATOR_SUBSTITUTE if c in FILE_SEPARATORS else c for c in name)


def clean_name(name: Any) -> Any:
    """The name a unit must have: no space at its ends, no separator a file
    cannot hold (MICRO-PX10 + PX11)."""
    return file_safe(trimmed(name))


def only_cleaned(a: Any, b: Any) -> bool:
    """MICRO-PX11 · ``a`` and ``b`` differ only by the cleaning of a name
    (spaces at the ends, separators): «a cleaned name is not a revision»."""
    return isinstance(a, str) and isinstance(b, str) and clean_name(a) == clean_name(b)


def _merge_into(graph: Any, twin: Any, typo: Any) -> Dict[str, int]:
    """MICRO-PX11 · the unit ``typo`` («US1 ») goes into its ``twin``
    («US1»): its edges pass to the twin (an edge the twin already has, the
    same type and the same other end, is dropped), what the twin leaves empty
    (description, data keys) it takes from ``typo``; ``typo`` leaves the graph."""
    moved = dropped = 0
    have = set()
    for e in graph.edges:
        if e.edge_source == twin.node_id or e.edge_target == twin.node_id:
            have.add((e.edge_source, e.edge_target, e.edge_type))
    keep = []
    for e in graph.edges:
        if e.edge_source != typo.node_id and e.edge_target != typo.node_id:
            keep.append(e)
            continue
        src = twin.node_id if e.edge_source == typo.node_id else e.edge_source
        dst = twin.node_id if e.edge_target == typo.node_id else e.edge_target
        key = (src, dst, e.edge_type)
        if src == dst or key in have:
            dropped += 1
            continue
        e.edge_source, e.edge_target = src, dst
        have.add(key)
        keep.append(e)
        moved += 1
    graph.edges = keep
    if not getattr(twin, "description", "") and getattr(typo, "description", ""):
        twin.description = typo.description
    t_data, y_data = getattr(twin, "data", None), getattr(typo, "data", None)
    if isinstance(t_data, dict) and isinstance(y_data, dict):
        for k, v in y_data.items():
            if k not in t_data or t_data[k] in (None, "", [], {}):
                t_data[k] = v
    graph.nodes = [n for n in graph.nodes if n is not typo]
    try:
        graph.invalidate_indices()
    except AttributeError:
        pass
    return {"moved": moved, "dropped": dropped}


def trim_unit_names(graph: Any, *, when: str = "load") -> Dict[str, List[Dict[str, Any]]]:
    """The stratigraphic units of ``graph`` get the name a unit must have
    (:func:`clean_name`). → ``{"trimmed": [{id, old, new}], "merged": [{id,
    old, into, moved, dropped}], "kept": [{id, old, clash}]}``; one log line
    for each kind of change.

    - MICRO-PX10 · a space at the ends is a typo: it goes.
    - MICRO-PX11 · a separator a file cannot hold becomes ``_``
      (``30395/30389`` → ``30395_30389``), at load and at save.
    - MICRO-PX11 · the space at the end is always the error, the name without
      it wins: ``US1 `` beside ``US1`` goes INTO ``US1`` (:func:`_merge_into`).
    - A name whose cleaned form another unit has for another reason (a
      separator: ``A/B`` beside ``A_B``) is kept as it is and said: two units
      would become one name, and they are not a typo of each other.
    """
    from .nodes.stratigraphic_node import StratigraphicNode
    units = [n for n in getattr(graph, "nodes", []) if isinstance(n, StratigraphicNode)
             and isinstance(getattr(n, "name", None), str)]
    by_name: Dict[str, Any] = {}
    for n in units:
        by_name.setdefault(n.name, n)
    out: Dict[str, List[Dict[str, Any]]] = {"trimmed": [], "merged": [], "kept": []}
    first: Dict[str, str] = {}          # node id → its name before this call
    gone = set()

    def rename(n: Any, new: str) -> None:
        first.setdefault(n.node_id, n.name)
        if by_name.get(n.name) is n:
            del by_name[n.name]
        n.name = new
        by_name.setdefault(new, n)

    # 1 · the spaces at the ends: trimmed, or the unit goes into its twin
    for n in units:
        name = n.name
        clean = name.strip()
        if clean == name or not clean:
            continue
        twin = by_name.get(clean)
        if twin is not None and twin is not n:
            got = _merge_into(graph, twin, n)
            gone.add(n.node_id)
            if by_name.get(name) is n:
                del by_name[name]
            out["merged"].append({"id": n.node_id, "old": name, "into": twin.node_id, **got})
            continue
        rename(n, clean)
    # 2 · a separator a file cannot hold → «_», unless the name is taken
    for n in units:
        if n.node_id in gone:
            continue
        name = n.name
        clean = file_safe(name)
        if clean == name or not clean.strip(SEPARATOR_SUBSTITUTE):
            continue
        twin = by_name.get(clean)
        if twin is not None and twin is not n:
            out["kept"].append({"id": n.node_id, "old": first.get(n.node_id, name), "clash": clean})
            continue
        rename(n, clean)
    for n in units:
        if n.node_id in first and n.node_id not in gone:
            out["trimmed"].append({"id": n.node_id, "old": first[n.node_id], "new": n.name})
    if out["trimmed"]:
        log.info("at %s: %d unit name(s) cleaned (a space at an end, or a separator a file "
                 "cannot hold → «_»): %s%s", when, len(out["trimmed"]),
                 ", ".join(f"{c['old']!r} → {c['new']!r}" for c in out["trimmed"][:8]),
                 " …" if len(out["trimmed"]) > 8 else "")
    for c in out["merged"]:
        log.info("at %s: the unit %r went into its twin %r (the space at the end is the "
                 "error): %d relation(s) moved, %d already there", when, c["old"],
                 c["old"].strip(), c["moved"], c["dropped"])
    if out["kept"]:
        log.info("at %s: %d unit name(s) kept: the cleaned name is another unit's (%s)",
                 when, len(out["kept"]),
                 ", ".join(f"{c['old']!r} ≠ {c['clash']!r}" for c in out["kept"][:8]))
    return out


#: the same, by the name of what it does now
clean_unit_names = trim_unit_names
