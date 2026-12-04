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
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

log = logging.getLogger("s3dgraphy.names")


def trimmed(name: Any) -> Any:
    """``name`` without the white space at its ends (a non-string unchanged)."""
    return name.strip() if isinstance(name, str) else name


def trim_unit_names(graph: Any, *, when: str = "load") -> Dict[str, List[Dict[str, str]]]:
    """The stratigraphic units of ``graph`` whose names begin or end with a
    space are renamed without it. → ``{"trimmed": [{id, old, new}],
    "kept": [{id, old, clash}]}``; one log line when anything changed."""
    from .nodes.stratigraphic_node import StratigraphicNode
    units = [n for n in getattr(graph, "nodes", []) if isinstance(n, StratigraphicNode)]
    taken = {n.name for n in units if isinstance(getattr(n, "name", None), str)}
    out: Dict[str, List[Dict[str, str]]] = {"trimmed": [], "kept": []}
    for n in units:
        name = getattr(n, "name", None)
        if not isinstance(name, str):
            continue
        clean = name.strip()
        if clean == name or not clean:
            continue
        if clean in taken:
            out["kept"].append({"id": n.node_id, "old": name, "clash": clean})
            continue
        n.name = clean
        taken.add(clean)
        out["trimmed"].append({"id": n.node_id, "old": name, "new": clean})
    if out["trimmed"]:
        log.info("at %s: %d unit name(s) with a space at an end, trimmed: %s%s", when,
                 len(out["trimmed"]), ", ".join(repr(c["old"]) for c in out["trimmed"][:8]),
                 " …" if len(out["trimmed"]) > 8 else "")
    if out["kept"]:
        log.info("at %s: %d unit name(s) with a space at an end kept: the trimmed name "
                 "is another unit's (%s)", when, len(out["kept"]),
                 ", ".join(repr(c["old"]) for c in out["kept"][:8]))
    return out
