"""The transition copies of the mappings that moved to a community package
(MICRO-PYA1, E.D. 29 Dec 2026).

    python -m s3dgraphy.tools.transition_mappings [--em-profiles DIR] [--check]

The mapping of a data provider lives in its package of ``em-profiles``
(``profiles/<id>/data/mappings``); that is the only file edited by hand. A tool
that still opens the old path inside this library (pyArchInit reads
``mappings/pyarchinit/pyarchinit_us_mapping.json``) finds there a COPY this
command writes: the package's file, plus ``_generated_from`` (package, version,
digest of the source) and ``_deprecated``. The registry prefers the installed
package to the copy. ``--check`` writes nothing and exits 1 when a copy is not
the one its source gives.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

MAPPINGS = Path(__file__).resolve().parents[1] / "mappings"

#: package id → the copies kept at the old paths: (file in the package, old path)
COPIES = {
    "pyarchinit": [("mappings/pyarchinit_us_mapping.json",
                    "pyarchinit/pyarchinit_us_mapping.json")],
}

MARK = "_generated_from"
DEPRECATED = ("Transition copy, generated: do not edit. The mapping lives in the community "
              "package «{package}» of em-profiles; install it with «python -m "
              "s3dgraphy.extensions install <the package's archive or folder>» and the registry reads it from there. "
              "This path will be removed once its readers open the package.")


def content_digest(data: Dict[str, Any]) -> str:
    """Of the mapping, whatever the layout of its file."""
    text = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


def source_of(copy: Dict[str, Any]) -> Dict[str, Any]:
    """The package's mapping inside a transition copy."""
    return {k: v for k, v in copy.items() if k not in (MARK, "_deprecated")}


def make_copy(source: Dict[str, Any], package: str, version: str, path: str) -> Dict[str, Any]:
    return {**source,
            MARK: {"package": package, "package_version": version, "path": path,
                   "digest": content_digest(source)},
            "_deprecated": DEPRECATED.format(package=package)}


def write_text(copy: Dict[str, Any]) -> str:
    return json.dumps(copy, ensure_ascii=False, indent=2) + "\n"


def default_em_profiles() -> Path:
    return Path(__file__).resolve().parents[4] / "em-profiles"


def run(em_profiles: Path, check: bool = False) -> List[str]:
    """The paths written (``check``: the ones that differ)."""
    out = []
    for package, rows in COPIES.items():
        data = em_profiles / "profiles" / package / "data"
        version = json.loads((data / "profile.json").read_text(encoding="utf-8"))["version"]
        for path, old in rows:
            source = json.loads((data / path).read_text(encoding="utf-8"))
            text = write_text(make_copy(source, package, version, path))
            target = MAPPINGS / old
            if target.is_file() and target.read_text(encoding="utf-8") == text:
                continue
            if not check:
                target.write_text(text, encoding="utf-8")
            out.append(str(target))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--em-profiles", default=None, help="default: the checkout beside this one")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    base = Path(args.em_profiles) if args.em_profiles else default_em_profiles()
    if not (base / "profiles").is_dir():
        print(f"{base}: not a checkout of em-profiles", file=sys.stderr)
        return 2
    changed = run(base, args.check)
    for path in changed:
        print(("differs  " if args.check else "written  ") + path)
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    sys.exit(main())
