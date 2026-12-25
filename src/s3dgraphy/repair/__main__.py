"""``python -m s3dgraphy.repair FILE`` — the diagnosis.
``python -m s3dgraphy.repair FILE --out NEW`` — the safe cure, into a new file.

The original is never written: ``--out`` naming it (or the same file under
another path) is refused. Beside the new file the repairer writes
``NEW.repair.json``: what it did, what was lost, and the remnants.

Exit status: 0 nothing to say; 1 faults found (diagnosis) or repaired;
2 the result still does not open, or the command was refused.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import List, Optional

from . import diagnose, repair
from .model import DOES_NOT_OPEN


def _print_findings(findings, out) -> None:
    if not findings:
        print("No faults found.", file=out)
        return
    for f in findings:
        where = f.where.label()
        print(f"[{f.severity}] {f.code}" + (f" ({where})" if where else ""), file=out)
        print(f"    {f.message}", file=out)
        if f.cure:
            print(f"    safe cure: {f.cure}", file=out)
        if f.choices:
            shown = ", ".join(f.choices[:8]) + (" …" if len(f.choices) > 8 else "")
            print(f"    choices (--choose {f.key}=…): {shown}", file=out)


def _same_file(a: str, b: str) -> bool:
    try:
        return os.path.exists(b) and os.path.samefile(a, b)
    except OSError:
        return os.path.realpath(a) == os.path.realpath(b)


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="python -m s3dgraphy.repair",
                                description="Diagnose (and repair, with --out) an em.json.")
    p.add_argument("file")
    p.add_argument("--out", help="write the repaired document to this NEW file")
    p.add_argument("--reference", help="an earlier revision of the same file")
    p.add_argument("--choose", action="append", default=[], metavar="KEY=CHOICE",
                   help="a choice for a fault that needs one (its key or its code)")
    p.add_argument("--force", action="store_true",
                   help="overwrite --out when it exists (never the original)")
    p.add_argument("--json", action="store_true", help="print JSON")
    a = p.parse_args(argv)
    try:
        with open(a.file, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        print(f"Cannot read {a.file}: {exc}", file=sys.stderr)
        return 2
    name = os.path.basename(a.file)
    if not a.out:
        findings = diagnose(data, name=name)
        if a.json:
            print(json.dumps([f.as_dict() for f in findings], ensure_ascii=False, indent=2))
        else:
            _print_findings(findings, sys.stdout)
        if any(f.severity == DOES_NOT_OPEN for f in findings):
            return 2
        return 1 if findings else 0
    if _same_file(a.file, a.out) or os.path.realpath(a.file) == os.path.realpath(a.out):
        print("Refused: --out names the original file. The repairer never writes on "
              "the original; give a new name.", file=sys.stderr)
        return 2
    sidecar = a.out + ".repair.json"
    for target in (a.out, sidecar):
        if os.path.exists(target) and not a.force:
            print(f"Refused: {target} exists (use --force to overwrite it).", file=sys.stderr)
            return 2
    choices = {}
    for c in a.choose:
        k, sep, v = c.partition("=")
        if not sep:
            print(f"Refused: --choose wants KEY=CHOICE, got {c!r}.", file=sys.stderr)
            return 2
        choices[k] = v
    reference = None
    if a.reference:
        try:
            with open(a.reference, "rb") as fh:
                reference = fh.read()
        except OSError as exc:
            print(f"Cannot read {a.reference}: {exc}", file=sys.stderr)
            return 2
    res = repair(data, choices=choices, reference=reference, name=name)
    if res.data is None:
        _print_findings(res.findings, sys.stderr)
        print("Nothing could be written: the file cannot be read"
              + (" without a choice." if any(f.choices for f in res.pending) else "."),
              file=sys.stderr)
        return 2
    with open(a.out, "wb") as fh:
        fh.write(res.data)
    report = res.as_dict()
    report["source"] = os.path.abspath(a.file)
    if a.reference:
        report["reference"] = os.path.abspath(a.reference)
    with open(sidecar, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2, default=str)
        fh.write("\n")
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    else:
        _print_findings(res.findings, sys.stdout)
        print("", file=sys.stdout)
        if not res.changed:
            print(f"Nothing to repair: {a.out} is an identical copy.")
        else:
            print(f"Wrote {a.out}: {len(res.actions)} action(s), {len(res.lost)} thing(s) "
                  f"lost, {len(res.remnants)} remnant(s) — all listed in {sidecar}.")
        if res.pending:
            print(f"{len(res.pending)} fault(s) still need a decision or a look.")
    return 0 if not res.findings else (2 if not res.opens else 1)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
