"""What cannot stand in a graph, and stays in the file (MICRO-EXT2, E.D., 28 Dec 2026).

An edge with an end that is not in its graph, a node without an id or a type:
the specification (em.json, §4 rule 3) forbids writing them in a graph, and
until today the reader dropped them, so the next save lost them. They are now
**set aside**: a section of the file of their own, outside every graph, every
computation, every export and the digest of the version::

    "set_aside": {"<graph id>": {"nodes": [...], "edges": [...], "links": [...]}}

Each item is what the file said, verbatim. In memory it stays with the graph it
comes from (``graph.set_aside``, there only when there is something), so it
follows the graph in a merge or a move. **Nothing goes back by itself**, not
even when the missing end appears again: :mod:`s3dgraphy.repair` lists the
items and proposes the cure.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, Iterable, List, Mapping, Optional

#: the section of the em.json
SET_ASIDE_KEY = "set_aside"
KINDS = ("nodes", "edges", "links")


def held(graph: Any) -> Dict[str, Any]:
    """What is set aside of ``graph``: ``{nodes, edges, links}``, the lists
    that are there. Empty when there is nothing."""
    out = getattr(graph, "set_aside", None)
    return out if isinstance(out, dict) else {}


def put(where: Dict[str, Any], kind: str, item: Any) -> bool:
    """Add ``item`` to the list ``kind`` of ``where``, once."""
    from .crdt import canonical
    items = where.setdefault(kind, [])
    if not isinstance(items, list):
        items = where[kind] = [items]     # a shape we do not know: kept inside
    key = canonical(item)
    if any(canonical(i) == key for i in items):
        return False
    items.append(copy.deepcopy(item))
    return True


def fold(mine: Dict[str, Any], theirs: Mapping[str, Any]) -> Dict[str, Any]:
    """Join two entries: every item of both, each once; a key nobody knows is
    kept."""
    from .crdt import canonical
    for key, value in theirs.items():
        have = mine.get(key)
        if key in KINDS and isinstance(value, list) and isinstance(have, (list, type(None))):
            here = have if have is not None else mine.setdefault(key, [])
            seen = {canonical(i) for i in here}
            for item in value:
                if canonical(item) not in seen:
                    seen.add(canonical(item))
                    here.append(copy.deepcopy(item))
        elif key not in mine:
            mine[key] = copy.deepcopy(value)
    return mine


def fold_graphs(mine: Any, theirs: Any) -> None:
    """What is set aside of ``theirs`` joins what is set aside of ``mine``."""
    if held(theirs):
        mine.set_aside = fold(copy.deepcopy(held(mine)), held(theirs))


def entry_of(doc: Any, *ids: Optional[str]) -> Dict[str, Any]:
    """The entry of a graph in a document, by member id or by graph id."""
    section = doc.get(SET_ASIDE_KEY) if isinstance(doc, Mapping) else None
    out: Dict[str, Any] = {}
    for i in dict.fromkeys(str(i) for i in ids if i):
        if isinstance(section, Mapping) and isinstance(section.get(i), Mapping):
            fold(out, section[i])
    return out


def section(entries: Iterable[Any]) -> Dict[str, Any]:
    """The section of the file from ``(graph id, entry)`` pairs; empty when
    nothing is set aside."""
    out: Dict[str, Any] = {}
    for gid, entry in entries:
        if not isinstance(entry, Mapping):
            out.setdefault(gid, copy.deepcopy(entry))
        elif any(entry.values()) and isinstance(out.get(gid, {}), dict):
            fold(out.setdefault(gid, {}), entry)
    return out


def count(entry: Mapping[str, Any]) -> Dict[str, int]:
    return {k: len(entry[k]) for k in KINDS
            if isinstance(entry.get(k), list) and entry[k]}


def sentence(entries: Iterable[Mapping[str, Any]]) -> Optional[str]:
    """The one sentence of a file that already keeps something aside."""
    from .foreign import _count
    total: Dict[str, int] = {}
    for entry in entries:
        for k, n in count(entry).items():
            total[k] = total.get(k, 0) + n
    if not total:
        return None
    parts: List[str] = [_count(total[k], k[:-1]) for k in KINDS if k in total]
    return (f"this file keeps {', '.join(parts)} set aside, outside its graphs: "
            f"s3dgraphy.repair lists them and proposes the cure")
