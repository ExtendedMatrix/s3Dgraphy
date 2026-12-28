"""The records of the repairer: a fault, what was done, what was lost, what was
left over. Plain data, JSON-ready (``as_dict``), no behaviour.

MICRO-RIP1 (E.D., 25 Dec 2026): «Riparare non è inventare». Every record here
says WHERE (line and column in the file, or graph and id in the document) and
says it in a sentence an archaeologist can read.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

#: The file cannot be opened (by s3Dgraphy, or by another tool of the family
#: that reads strict JSON: EMStudio, the node, Heriverse).
DOES_NOT_OPEN = "does_not_open"
#: It opens, but the reader silently or noisily drops something.
OPENS_WITH_LOSSES = "opens_with_losses"
#: It opens and keeps everything, but a person should look.
TO_REVIEW = "to_review"

SEVERITIES = (DOES_NOT_OPEN, OPENS_WITH_LOSSES, TO_REVIEW)


def _clean(d: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in d.items() if v not in (None, (), [], {})}


@dataclass(frozen=True)
class Where:
    """Where a fault is: in the FILE (offset, line, column — 1-based) and/or in
    the DOCUMENT (graph id, node/edge id, JSON path as a tuple of keys)."""

    offset: Optional[int] = None
    line: Optional[int] = None
    column: Optional[int] = None
    graph_id: Optional[str] = None
    item_id: Optional[str] = None
    path: Tuple[Any, ...] = ()

    def as_dict(self) -> Dict[str, Any]:
        d = _clean({"offset": self.offset, "line": self.line, "column": self.column,
                    "graph_id": self.graph_id, "item_id": self.item_id})
        if self.path:
            d["path"] = list(self.path)
        return d

    def label(self) -> str:
        bits = []
        if self.line is not None:
            bits.append(f"line {self.line}, column {self.column}")
        if self.graph_id:
            bits.append(f"graph {self.graph_id}")
        if self.item_id:
            bits.append(f"id {self.item_id}")
        if not bits and self.path:
            bits.append("/".join(str(p) for p in self.path))
        return "; ".join(bits)


@dataclass(frozen=True)
class Finding:
    """One fault. ``code`` is stable (see :data:`s3dgraphy.repair.codes.CODES`);
    ``key`` names THIS fault (code + place) and is what a caller uses to pass a
    choice. ``cure`` is the safe cure, if any (applied by :func:`repair`
    without asking); ``choices`` are the cures that need somebody's decision."""

    code: str
    severity: str
    message: str
    where: Where = field(default_factory=Where)
    cure: Optional[str] = None
    choices: Tuple[str, ...] = ()
    key: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return _clean({"code": self.code, "key": self.key, "severity": self.severity,
                       "message": self.message, "where": self.where.as_dict(),
                       "cure": self.cure, "choices": list(self.choices)})


@dataclass(frozen=True)
class Action:
    """Something the repairer did. ``source`` is ``file`` (read from the
    damaged file) or ``reference`` (taken from the earlier revision)."""

    code: str
    message: str
    where: Where = field(default_factory=Where)
    choice: Optional[str] = None
    source: str = "file"

    def as_dict(self) -> Dict[str, Any]:
        return _clean({"code": self.code, "message": self.message,
                       "where": self.where.as_dict(), "choice": self.choice,
                       "source": self.source})


@dataclass(frozen=True)
class Loss:
    """Something that is NOT in the graphs of the repaired document, by name.
    ``kept`` (MICRO-EXT2): the file still holds it, in its ``set_aside``
    section, outside the graphs."""

    code: str
    what: str
    where: Where = field(default_factory=Where)
    kept: bool = False

    def as_dict(self) -> Dict[str, Any]:
        return _clean({"code": self.code, "what": self.what,
                       "where": self.where.as_dict(), "kept": self.kept or None})


@dataclass(frozen=True)
class Remnant:
    """What the repairer could not place, kept as it was: ``text`` (raw
    characters of the file) or ``value`` (a JSON value it read)."""

    code: str
    reason: str
    where: Where = field(default_factory=Where)
    text: Optional[str] = None
    value: Any = None

    def as_dict(self) -> Dict[str, Any]:
        d = _clean({"code": self.code, "reason": self.reason,
                    "where": self.where.as_dict()})
        if self.text is not None:
            d["text"] = self.text
        else:
            d["value"] = self.value
        return d


@dataclass(frozen=True)
class InvalidSignature:
    """A signature the document carries that no longer matches what it signs.
    Declared, never recomputed."""

    what: str
    where: Where = field(default_factory=Where)
    value: Any = None

    def as_dict(self) -> Dict[str, Any]:
        return _clean({"what": self.what, "where": self.where.as_dict(),
                       "value": self.value})


@dataclass
class RepairResult:
    """What :func:`s3dgraphy.repair.repair` returns.

    ``data`` is the new file's bytes — the ORIGINAL bytes, untouched, when
    nothing had to be done (``changed`` False). ``document`` is the parsed new
    document (None when nothing at all could be read). ``findings`` is the
    diagnosis of the input; ``pending`` the faults still there in the output
    (the ones that need somebody's decision)."""

    document: Optional[Dict[str, Any]]
    data: Optional[bytes]
    changed: bool
    findings: List[Finding] = field(default_factory=list)
    actions: List[Action] = field(default_factory=list)
    lost: List[Loss] = field(default_factory=list)
    remnants: List[Remnant] = field(default_factory=list)
    pending: List[Finding] = field(default_factory=list)
    invalid_signatures: List[InvalidSignature] = field(default_factory=list)

    @property
    def opens(self) -> bool:
        return self.document is not None and not any(
            f.severity == DOES_NOT_OPEN for f in self.pending)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "changed": self.changed,
            "opens": self.opens,
            "findings": [f.as_dict() for f in self.findings],
            "actions": [a.as_dict() for a in self.actions],
            "lost": [x.as_dict() for x in self.lost],
            "remnants": [r.as_dict() for r in self.remnants],
            "pending": [f.as_dict() for f in self.pending],
            "invalid_signatures": [s.as_dict() for s in self.invalid_signatures],
        }
