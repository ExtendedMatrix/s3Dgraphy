"""«Nothing in the result that was not in the original» (MICRO-RIP1), as a
predicate: shared by the repairer's tests and the measurement on real files."""

from __future__ import annotations

import math
from typing import Any, List, Optional


def _same_scalar(a: Any, b: Any) -> bool:
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    return type(a) is type(b) and a == b


#: The repair's own trace: the version block and the note in the header
#: (MICRO-RIP4). A header the original did not have, written only to hold the
#: note, is the reader's default (``format`` em.json, ``version`` 1.0).
TRACE_PATHS = (("header", "repairs"),)


def is_part_of(res: Any, orig: Any, path=(), why: Optional[List[str]] = None,
               skip_root=("version",)) -> bool:
    """True when every value of ``res`` is in ``orig`` at the same place.
    Lists of records (dicts with an ``id``) are matched by id; other lists by
    position. The root keys in ``skip_root`` (the version) and the paths in
    :data:`TRACE_PATHS` (the note of the repair) are not compared."""
    why = why if why is not None else []
    if isinstance(res, dict):
        if not isinstance(orig, dict):
            why.append(f"{path}: dict vs {type(orig).__name__}")
            return False
        if path == () and "header" in res and "header" not in orig and isinstance(
                res["header"], dict) and set(res["header"]) <= {"format", "version", "repairs"}:
            res = {k: v for k, v in res.items() if k != "header"}
        for k, v in res.items():
            if path == () and k in skip_root:
                continue
            if path + (k,) in TRACE_PATHS:
                continue
            if k not in orig:
                why.append(f"{path + (k,)}: not in the original")
                return False
            if not is_part_of(v, orig[k], path + (k,), why, skip_root):
                return False
        return True
    if isinstance(res, list):
        if not isinstance(orig, list):
            why.append(f"{path}: list vs {type(orig).__name__}")
            return False
        if res and all(isinstance(x, dict) and "id" in x for x in res) and all(
                isinstance(x, dict) for x in orig):
            by_id = {}
            for x in orig:
                by_id.setdefault(str(x.get("id")), []).append(x)
            for x in res:
                cands = by_id.get(str(x.get("id")))
                if not cands or not any(is_part_of(x, c, path + (x.get("id"),), [], skip_root)
                                        for c in cands):
                    why.append(f"{path + (x.get('id'),)}: no such record in the original")
                    return False
            return True
        if len(res) > len(orig):
            why.append(f"{path}: longer than the original")
            return False
        return all(is_part_of(a, b, path + (i,), why, skip_root)
                   for i, (a, b) in enumerate(zip(res, orig)))
    if not _same_scalar(res, orig):
        why.append(f"{path}: {res!r} != {orig!r}")
        return False
    return True
