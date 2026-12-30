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

…and (MICRO «un valore mappato su una classe CIDOC senza tipo EM», E.D. 24 Dec
2026) WHERE what the file maps onto CIDOC lands: a value is a PropertyNode of a
quale that declares its CIDOC reading (a ``cidoc_property`` or a ``cidoc`` class
on a value column must be the quale's), an entity is a node that carries its
class (a linked entity or a ``cidoc_direct`` id with no class is refused).
Nothing here creates a quale: a missing one is proposed in the provider's pull
request, and E.D. decides.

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
#: catalogue number). The decision of 24 Dec 2026 (E.D.): a value is a
#: PropertyNode of a quale that declares its CIDOC reading, and the projection
#: follows the quale — so ``cidoc_property`` must be the property the quale
#: declares (``unit_predicate`` / ``term_unit_predicate``), checked by
#: :func:`_check_cidoc_landing`; the importer reads the quale, not the key.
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


def _compact(term: Any) -> Optional[str]:
    """The compact name of a term of the registry (``E42_Identifier`` →
    ``crm:E42_Identifier``), else the term as written."""
    from .. import cidoc_registry as cr
    text = str(term or "").strip()
    if not text:
        return None
    entry = cr.lookup(text)
    return entry["compact"] if entry else text


@lru_cache(maxsize=1)
def qualia_cidoc() -> Dict[str, Dict[str, Any]]:
    """quale id → ``{"class": compact class or None, "unit_properties":
    frozenset}``: the CIDOC reading a quale DECLARES in em_qualia_types.json
    (``mappings.cidoc_crm`` for the class of its value; ``unit_predicate`` /
    ``term_unit_predicate`` for the property by which the unit holds it). It is
    the reading the RDF projection follows (``rdf_exporter``: the quale's
    class, ``unit_predicate_for``, the terms of a controlled field)."""
    doc = json.loads((files("s3dgraphy") / "JSON_config" / "em_qualia_types.json")
                     .read_text(encoding="utf-8"))
    out: Dict[str, Dict[str, Any]] = {}

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if "id" in node and "data_type" in node:
                m = node.get("mappings") or {}
                props = {_compact(m.get(k)) for k in ("unit_predicate", "term_unit_predicate")}
                out[str(node["id"])] = {"class": _compact(m.get("cidoc_crm")),
                                        "unit_properties": frozenset(p for p in props if p)}
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(doc.get("qualia_categories") or [])
    return out


def _check_cidoc_landing(label: str, column: Dict[str, Any]) -> List[str]:
    """Where what a column maps onto CIDOC lands (MICRO «un valore mappato su
    una classe CIDOC senza tipo EM», E.D. 24 Dec 2026):

    * a VALUE column (it makes a PropertyNode) that names a CIDOC reading —
      ``cidoc_property``, or a ``cidoc`` class — needs a ``property_name`` that
      is a quale DECLARING that reading; the projection follows the quale, so a
      reading the quale does not declare would live in the file only;
    * a plain column naming a class no EM type implements is neither: it must
      say whether it is a value (``property_name``) or an entity
      (``is_linked_entity``);
    * an ENTITY (a linked entity, an id column marked ``cidoc_direct``) with no
      class would be a node that carries nothing: refused.
    """
    from .. import cidoc_registry as cr
    errors: List[str] = []
    cls_term = str(column.get("cidoc") or "").strip()
    cls = _compact(cls_term) if cls_term and _class_ok(cls_term) else None
    prop_term = str(column.get("cidoc_property") or "").strip()
    unit_prop = _compact(prop_term) if prop_term and _property_ok(prop_term) else None

    # an entity with no class
    entity = column.get("is_linked_entity") or (column.get("is_id") and column.get("cidoc_direct"))
    if entity and not column.get("node_type") and not cls_term:
        errors.append(f"{label}: an entity with no class — it would be a node that "
                      f"carries nothing (the old anonymous node, now an E1): name its "
                      f"class with cidoc (a class of the CIDOC registry) or node_type")
        return errors
    if not _becomes_property_node(column):
        return errors

    prop = str(column.get("property_name") or "").strip()
    if not prop:
        if unit_prop:
            errors.append(f"{label}: cidoc_property {prop_term!r} on a value with no "
                          f"property_name — a value is a PropertyNode of a quale that "
                          f"declares its CIDOC reading; name the quale, or propose it "
                          f"in the provider's pull request (E.D. decides)")
        elif cls and not column.get("node_type") and cr.lookup(cls_term) \
                and _no_em_type(cls_term):
            errors.append(f"{label}: cidoc {cls_term!r} is a class no EM type "
                          f"implements, on a column that is neither a value nor an "
                          f"entity — say property_name (a quale that declares "
                          f"{cls}) for a value, or is_linked_entity for an entity")
        return errors
    if not (cls or unit_prop) or prop in RESERVED_PROPERTY_NAMES:
        return errors
    quale_id = known_property_names().get(prop.lower())
    declared = qualia_cidoc().get(str(quale_id or ""))
    if not declared or not declared["class"]:
        errors.append(f"{label}: property_name {prop!r} declares no CIDOC class in "
                      f"em_qualia_types.json, and the column names a CIDOC reading "
                      f"({cls_term or prop_term}) — propose the quale's CIDOC mapping "
                      f"in the provider's pull request (E.D. decides)")
        return errors
    if cls and not (cls == declared["class"]
                    or declared["class"] in set(cr.superclasses(cls) or [])):
        errors.append(f"{label}: cidoc {cls_term!r} is not the class quale "
                      f"{quale_id!r} declares ({declared['class']}) — the projection "
                      f"follows the quale")
    if unit_prop and unit_prop not in declared["unit_properties"]:
        if declared["unit_properties"]:
            said = ", ".join(sorted(declared["unit_properties"]))
            errors.append(f"{label}: cidoc_property {prop_term!r} is not the property "
                          f"by which quale {quale_id!r} is held ({said}) — the "
                          f"projection follows the quale")
        else:
            errors.append(f"{label}: quale {quale_id!r} declares no property by which "
                          f"the unit holds it, so cidoc_property {prop_term!r} would "
                          f"live in the file only — propose it on the quale "
                          f"(unit_predicate) in the provider's pull request (E.D. decides)")
    return errors


def _no_em_type(term: str) -> bool:
    """True when no EM type implements a class by default (cidoc_direct)."""
    from .authoring import _candidates_of, cidoc_index, default_candidate
    return default_candidate(_candidates_of(cidoc_index(), term)) is None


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
        # MICRO-PYA1 · the arrivals by the unit's kind point at targets too
        if isinstance(column.get("by_unit_kind"), dict):
            errors += check_columns(
                {f"{name} ({kind})": arrival
                 for kind, arrival in column["by_unit_kind"].items()}, where)
        node_type = column.get("node_type")
        if node_type and str(node_type) not in known_node_types():
            errors.append(f"{label}: node_type {node_type!r} is not a node type of "
                          f"the EM datamodel (node registry, runtime types, "
                          f"stratigraphic codes)")
        prop = column.get("property_name")
        unknown_quale = bool(
            prop and name not in companions and prop not in RESERVED_PROPERTY_NAMES
            and _becomes_property_node(column)
            and str(prop).lower() not in known_property_names())
        if unknown_quale:
            errors.append(f"{label}: property_name {prop!r} is not a quale of "
                          f"em_qualia_types.json — the PropertyNode it makes would "
                          f"carry a name the language does not declare; propose the "
                          f"quale in the provider's pull request (E.D. decides)")
        # MICRO «cidoc senza tipo EM» (E.D. 24 Dec 2026) · where what the file
        # maps onto CIDOC lands: a value is a PropertyNode of a quale that
        # declares its CIDOC reading, an entity is a node that carries its class
        if not unknown_quale and name not in companions:
            errors += _check_cidoc_landing(label, column)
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
    # mapping schema 1.12 (MICRO-PYA10) · the qualia of the sub-units
    from .sub_units import of as sub_units_of
    for sub in sub_units_of(mapping):
        errors += check_columns(sub["column_mappings"], f"sub-unit {sub['name']!r}: ")
        edge = sub.get("edge_type")
        if edge and str(edge) not in known_edges():
            errors.append(f"sub-unit {sub['name']!r}: edge_type {edge!r} is not an edge of "
                          f"the connections datamodel")
    errors += _check_edge_list(mapping.get("relations"), "relations", "")
    errors += _check_edge_list(mapping.get("epoch_mappings"), "epoch_mappings", "")
    return errors


def validate_file(path: str) -> Dict[str, Any]:
    """``{file, ok, errors, shape_errors, shape_warnings}`` for one mapping file:
    the targets (this module) and the shape (:func:`.authoring.validate_mapping`)."""
    from .authoring import newer_grammar, validate_mapping
    mapping = json.loads(Path(path).read_text(encoding="utf-8"))
    targets = check_targets(mapping)
    shape = validate_mapping(mapping)
    if newer_grammar(mapping):
        # a newer grammar (1.11 on) is said, not refused
        shape = {**shape, "warnings": shape["warnings"] + [f"ignored: {e}" for e in targets]}
        targets = []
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
