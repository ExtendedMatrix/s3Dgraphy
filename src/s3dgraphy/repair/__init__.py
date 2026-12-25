"""The repairer of em.json files (MICRO-RIP1, E.D., 25 Dec 2026).

Until now a damaged em.json either opened or was refused: nothing repaired it.
The format is s3Dgraphy's, so the repairer lives here — the logic, without an
interface — and serves EMStudio, EM Tools, Heriverse and the node alike.

**The principle.** Repairing is not inventing. The repairer saves what can be
read, says what it lost, and adds no unit, relation, date or number the file
does not carry. The original is never touched: the result is a new document.

* :func:`diagnose` — the list of faults (:class:`Finding`), from bytes, text
  or a dict. Never raises.
* :func:`repair` — a new document, what was done, what was lost (by name),
  and the remnants (what could not be placed, kept as it was). Safe cures
  always; the others only by the caller's choice. With ``reference=`` an
  earlier revision fills what the damaged file cannot give.
* ``python -m s3dgraphy.repair file.em.json [--out new.em.json]``.

The stable codes are in :data:`CODES` (``docs/repair.md`` prints them).
"""

from .codes import ACTION_CODES, CODES, Code
from .cure import diagnose, repair
from .model import (DOES_NOT_OPEN, OPENS_WITH_LOSSES, SEVERITIES, TO_REVIEW,
                    Action, Finding, InvalidSignature, Loss, Remnant,
                    RepairResult, Where)

__all__ = [
    "diagnose", "repair",
    "Finding", "Action", "Loss", "Remnant", "InvalidSignature", "RepairResult",
    "Where", "CODES", "ACTION_CODES", "Code",
    "DOES_NOT_OPEN", "OPENS_WITH_LOSSES", "TO_REVIEW", "SEVERITIES",
]
