"""THE MAPPING FILE AS A CONTRACT — every target it names must exist.

## Why (E.D., 15 Dec 2026)

Every data provider lives in its own mapping file inside s3Dgraphy
(``mappings/<provider>/``). The file is the only contract between the
provider's database and the graph: a column the file does not name does not
travel, it stays in the database it came from; ``node.data`` carries technical
keys only (rule of 27 Nov 2026). A provider's work is to PROPOSE rows to the
file, with a pull request — and this module is what reads the proposal.

## What it checks

:func:`validate_mapping` in :mod:`.authoring` checks a mapping's SHAPE (an id,
a format, relations between mapped columns, edges the datamodel allows between
two types). This module checks its TARGETS: every name the file points at must
be declared somewhere the library knows —

* ``node_type`` → a node type of the EM datamodel (a class of the node
  registry, its runtime type, or a stratigraphic code);
* ``property_name`` of a PropertyNode column → a quale of
  ``em_qualia_types.json`` (its id, its name, or a declared property name);
* ``edge_type`` / ``link_edge_type`` (columns, relations, ``epoch_mappings``,
  ``record_links``) → an edge of the connections datamodel, reverses included;
* ``cidoc`` (a class) and ``cidoc_property`` / ``link_cidoc`` / a relation's
  ``cidoc`` (a property) → a term of the CIDOC-family registry
  (:mod:`s3dgraphy.cidoc_registry`) or a term the datamodels claim (HDT-O,
  PROV-O, CRMem).

…and (mapping schema 1.1, MICRO-PT68, E.D. 18 Dec 2026: «il mapping non è più
muto») that its ANNOTATIONS are well formed: ``notes`` on the file and on any
entry, each with a ``status`` (certain · uncertain · to_validate · missing),
and ``excluded_columns``, the columns said on purpose not to travel, each with
the note that says why (:mod:`.annotations`). Importers ignore both; an
importer warns when an excluded column holds values.

Every error is a sentence that names the column and the target, so a provider
reading the CI log knows which row of the PR to fix.

Run it on files::

    python -m s3dgraphy.mappings.contract path/to/mapping.json …
    python -m s3dgraphy.mappings.contract --package      # every shipped mapping
"""

from __future__ import annotations

import argparse
import json
import sys
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set

#: the keys of a column whose value is a CIDOC-family CLASS
CLASS_KEYS = ("cidoc",)
#: the keys of a column whose value is a CIDOC-family PROPERTY. ``cidoc_property``
#: is the opt-in addition of 18 Dec 2026: the property by which the record's
#: entity holds the column's value (``crm:P48_has_preferred_identifier`` for a
#: catalogue number). It is read by this validator and by an editor; the
#: importer does not act on it yet (what such a value becomes in the graph is
#: the open decision of the same day).
PROPERTY_KEYS = ("cidoc_property", "link_cidoc")

#: property names the importer READS as instructions rather than writing as a
#: quale: ``usType`` names the column that chooses the stratigraphic class
#: (``base_importer``: «Determine node type from TYPE column»)
RESERVED_PROPERTY_NAMES = ("usType",)

#: columns whose value is not a node and not a property: their name is not a target
_NOT_A_PROPERTY = ("is_id", "is_filter", "is_passthrough", "is_relation",
                   "is_description", "is_linked_entity")


@lru_cache(maxsize=1)
def known_node_types() -> frozenset:
    """Every string a mapping may write as ``node_type``."""
    from ..utils.utils import STRATIGRAPHIC_CLASS_MAP, KIND_OF_CODE
    from .authoring import _registry
    names: Set[str] = set(STRATIGRAPHIC_CLASS_MAP) | set(KIND_OF_CODE)
    for cls, info in _registry().items():
        names.add(cls)
        if info.get("node_type"):
            names.add(str(info["node_type"]))
    return frozenset(names)


@lru_cache(maxsize=1)
def known_property_names() -> Dict[str, str]:
    """lower-cased property name → the quale id it stands for."""
    doc = json.loads((files("s3dgraphy") / "JSON_config" / "em_qualia_types.json")
                     .read_text(encoding="utf-8"))
    out: Dict[str, str] = {}

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if "id" in node and "data_type" in node:
                out[str(node["id"]).lower()] = str(node["id"])
                if node.get("name"):
                    out.setdefault(str(node["name"]).lower(), str(node["id"]))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(doc.get("qualia_categories") or [])
    for name, spec in (doc.get("property_names") or {}).items():
        if not name.startswith("_") and isinstance(spec, dict):
            out.setdefault(name.lower(), str(spec.get("quale") or name))
    return out


@lru_cache(maxsize=1)
def known_edges() -> frozenset:
    from .authoring import _connections_loader
    return frozenset(_connections_loader().get_all_edge_names())


@lru_cache(maxsize=1)
def _claimed() -> Dict[str, Set[str]]:
    """The class and property names the datamodels themselves write (HDT-O,
    PROV-O, CRMem included): a mapping may name what the datamodel names."""
    from .authoring import cidoc_index
    index = cidoc_index()
    return {"classes": set(index["classes"]), "properties": set(index["properties"])}


def _class_ok(value: str) -> bool:
    from .. import cidoc_registry as cr
    entry = cr.lookup(value)
    if entry:
        return entry["kind"] == "class"
    return value in _claimed()["classes"]


def _property_ok(value: str) -> bool:
    from .. import cidoc_registry as cr
    entry = cr.lookup(value)
    if entry:
        return entry["kind"] == "property"
    return value in _claimed()["properties"]


def _becomes_property_node(column: Dict[str, Any]) -> bool:
    if any(column.get(flag) for flag in _NOT_A_PROPERTY):
        return False
    if column.get("is_attribute"):
        return False
    return str(column.get("node_type") or "PropertyNode") == "PropertyNode"


def _epoch_companions(columns: Dict[str, Any]) -> Set[str]:
    """The START/END columns of an EpochNode column, which the importer consumes
    for the epoch's span (``base_importer._process_properties``, same rule)."""
    bases = {n for n, c in columns.items()
             if isinstance(c, dict) and c.get("node_type") == "EpochNode"}
    out = set()
    for name, column in columns.items():
        if isinstance(column, dict) and str(column.get("property_name") or "").endswith(("Start", "End")):
            if (name.rsplit("_", 1)[0] if "_" in name else name) in bases:
                out.add(name)
    return out


def check_columns(columns: Dict[str, Any], where: str = "") -> List[str]:
    """The target errors of one ``column_mappings`` block."""
    errors: List[str] = []
    # MICRO-PT85 · grammar 1.8: every arrival of `also` is checked as an entry
    from .authoring import expand_also
    columns = expand_also(columns or {})
    companions = _epoch_companions(columns or {})
    for name, column in (columns or {}).items():
        if str(name).startswith("_") or not isinstance(column, dict):
            continue
        label = f"{where}column {name!r}"
        node_type = column.get("node_type")
        if node_type and str(node_type) not in known_node_types():
            errors.append(f"{label}: node_type {node_type!r} is not a node type of "
                          f"the EM datamodel (node registry, runtime types, "
                          f"stratigraphic codes)")
        prop = column.get("property_name")
        if prop and name not in companions and prop not in RESERVED_PROPERTY_NAMES \
                and _becomes_property_node(column) \
                and str(prop).lower() not in known_property_names():
            errors.append(f"{label}: property_name {prop!r} is not a quale of "
                          f"em_qualia_types.json — the PropertyNode it makes would "
                          f"carry a name the language does not declare")
        for key in CLASS_KEYS:
            value = str(column.get(key) or "").strip()
            if value and not _class_ok(value):
                errors.append(f"{label}: {key} {value!r} is not a class of the CIDOC "
                              f"registry nor one the datamodel declares")
        for key in PROPERTY_KEYS:
            value = str(column.get(key) or "").strip()
            if value and not _property_ok(value):
                errors.append(f"{label}: {key} {value!r} is not a property of the "
                              f"CIDOC registry nor one the datamodel declares")
        edge = column.get("link_edge_type")
        if edge and str(edge) not in known_edges():
            errors.append(f"{label}: link_edge_type {edge!r} is not an edge of the "
                          f"connections datamodel")
    return errors


def _check_edge_list(items: Iterable[Any], key: str, where: str) -> List[str]:
    errors: List[str] = []
    for i, item in enumerate(items or []):
        if not isinstance(item, dict):
            continue
        edge = item.get("edge_type")
        if edge and str(edge) not in known_edges():
            errors.append(f"{where}{key}[{i}]: edge_type {edge!r} is not an edge of "
                          f"the connections datamodel")
        prop = str(item.get("cidoc") or "").strip()
        if prop and not _property_ok(prop):
            errors.append(f"{where}{key}[{i}]: cidoc {prop!r} is not a property of "
                          f"the CIDOC registry nor one the datamodel declares")
    return errors


def check_targets(mapping: Dict[str, Any]) -> List[str]:
    """Every target error of a mapping, in prose — and (mapping schema 1.1,
    MICRO-PT68) every shape error of its notes and of ``excluded_columns``
    (:func:`.annotations.check_notes`). Empty: the contract holds."""
    from .authoring import is_package
    from .annotations import check_notes, entries
    from .value_terms import check as check_terms
    errors: List[str] = list(check_notes(mapping))
    # mapping schema 1.7 (MICRO-PT83) · the voices of a relation handled by a
    # subsystem: their shape, and never an edge other than the subsystem's
    from .desk import check_voices
    errors += check_voices(mapping)
    # mapping schema 1.2 (MICRO-PT66) · the shape of every column's value_terms
    for where, name, col in entries(mapping):
        if name is not None and not where.startswith("excluded_columns."):
            errors += [f"{where}: {e}" for e in check_terms(name, col)[0]]
    if is_package(mapping):
        for record in mapping.get("records") or []:
            where = f"records[{record.get('key')!r}] "
            errors += check_columns(record.get("column_mappings") or {}, where)
            errors += _check_edge_list(record.get("relations"), "relations", where)
        errors += _check_edge_list(mapping.get("record_links"), "record_links", "")
        return errors
    errors += check_columns(mapping.get("column_mappings") or {})
    errors += _check_edge_list(mapping.get("relations"), "relations", "")
    errors += _check_edge_list(mapping.get("epoch_mappings"), "epoch_mappings", "")
    return errors


def validate_file(path: str) -> Dict[str, Any]:
    """``{file, ok, errors, shape_errors, shape_warnings}`` for one mapping file:
    the targets (this module) and the shape (:func:`.authoring.validate_mapping`)."""
    from .authoring import validate_mapping
    mapping = json.loads(Path(path).read_text(encoding="utf-8"))
    targets = check_targets(mapping)
    shape = validate_mapping(mapping)
    return {"file": str(path), "ok": not targets and shape["ok"], "errors": targets,
            "shape_errors": shape["errors"], "shape_warnings": shape["warnings"]}


def package_mappings() -> List[Path]:
    """Every mapping file shipped in the package (the provider folders and the
    two annotated templates)."""
    base = Path(str(files("s3dgraphy.mappings")))
    return sorted(p for p in base.rglob("*.json") if "__pycache__" not in p.parts)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="*")
    parser.add_argument("--package", action="store_true",
                        help="check every mapping shipped in the package")
    args = parser.parse_args(argv)
    paths = [Path(p) for p in args.files] + (package_mappings() if args.package else [])
    failed = 0
    for path in paths:
        report = validate_file(str(path))
        status = "ok" if report["ok"] else "FAIL"
        print(f"{status}  {path}")
        for line in report["errors"]:
            print(f"   target: {line}")
        for line in report["shape_errors"]:
            print(f"   shape:  {line}")
        failed += 0 if report["ok"] else 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
