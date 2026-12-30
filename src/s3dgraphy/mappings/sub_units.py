"""The SUB-UNITS a row describes with some of its columns (MICRO-PYA10, E.D.
30 Dec 2026) — grammar 1.12, read by the import AND by the way back.

A sheet may describe, beside the unit, a part of it: the bricks, the stones and
the binder of a wall each have their material, their shape, their colour. Those
columns are not of the wall: three materials on one unit would be one property
written three times. The key ``sub_units`` of a mapping says so::

    "sub_units": [
      {"name": "laterizi", "display_name": "Laterizi",
       "node_type": "serSU", "edge_type": "is_part_of",
       "when_unit_type": ["USM"],
       "column_mappings": {
         "materiali_lat": {"property_name": "material_type"},
         "colore_lat":    {"property_name": "color"}}}]

* the sub-unit is born only when one of its columns has a value;
* its id is the unit's with the group's name, ``<unit>::sub::<name>``, as a
  property's is: importing again finds the same one. That id, with the
  containment edge towards the unit, is the SIGN of a sub-unit
  (:func:`is_sub_unit`): nothing is written in its ``data``;
* it is not a row: the way back reads its properties into the columns of the
  unit it is part of, makes no unit of it, and no relation of it goes into the
  row's relations.

A unit a person draws by hand and puts in a wall has no such id: it is a unit
of its own, and goes back as one.
"""
from __future__ import annotations

from typing import Any, Dict, Iterator, List, Optional, Tuple

from . import row_rules

KEY = "sub_units"
SIGN = "::sub::"
NODE_TYPE = "serSU"
EDGE_TYPE = "is_part_of"
KEYS = ("name", "display_name", "description", "node_type", "edge_type",
        row_rules.WHEN_UNIT_TYPE, "column_mappings", "notes")

#: what a column of a sub-unit cannot say: it is a quale of the sub-unit
_REFUSED = ("by_unit_kind", row_rules.WHEN_UNIT_TYPE, "compose", "also", "source_column",
            "code_pattern", "is_attribute")


def of(mapping: Any) -> List[Dict[str, Any]]:
    """The sub-units a mapping declares, the malformed ones left out."""
    items = mapping.get(KEY) if isinstance(mapping, dict) else None
    return [s for s in items if isinstance(s, dict) and s.get("name")
            and isinstance(s.get("column_mappings"), dict)] if isinstance(items, list) else []


def columns_in(mapping: Any) -> Dict[str, Dict[str, Any]]:
    """``{column: its entry}`` of every sub-unit of the mapping."""
    return {str(c): cfg for sub in of(mapping) for c, cfg in sub["column_mappings"].items()
            if not str(c).startswith("_") and isinstance(cfg, dict)}


def sub_id(unit_id: str, name: str) -> str:
    return f"{unit_id}{SIGN}{name}"


def unit_id_of(node: Any) -> Optional[str]:
    """The id of the unit a sub-unit is part of, or None when *node* is not a
    sub-unit born from the columns of a row."""
    from ..nodes.stratigraphic_node import StratigraphicNode
    if not isinstance(node, StratigraphicNode):
        return None
    unit, sign, name = str(getattr(node, "node_id", "") or "").rpartition(SIGN)
    return unit if sign and unit and name else None


def is_sub_unit(node: Any) -> bool:
    """Whether *node* is a sub-unit born from the columns of a row: part of
    the unit of that row, never a row nor a unit to count beside it."""
    return unit_id_of(node) is not None


def for_unit(mapping: Any, node: Any) -> Iterator[Tuple[Dict[str, Any], bool]]:
    """``(sub-unit, whether it is of a unit of this type)``."""
    subs = of(mapping)
    if subs:
        code = row_rules.type_of(node)
        for sub in subs:
            yield sub, row_rules.is_of_type(sub, code)


# ── the shape ────────────────────────────────────────────────────────────────

def check(mapping: Dict[str, Any], columns: Dict[str, Any], errors: List[str],
          warnings: List[str], fmt: str = "sqlite") -> None:
    """The shape of ``sub_units``, in sentences."""
    if KEY not in mapping:
        return
    items = mapping[KEY]
    if not isinstance(items, list):
        errors.append(f"{KEY} is a list of sub-units [{{name, node_type, edge_type, "
                      f"column_mappings}}, ...]")
        return
    if fmt != "sqlite":
        warnings.append(f"{KEY} is read from a database table only — a "
                        f"{fmt or 'source of this format'} ignores it")
    from ..importer.table_records import is_records
    if is_records(mapping):
        errors.append(f"{KEY}: the rows of this table are records, not units "
                      f"(table_settings.reader): only a unit has sub-units")
    from .authoring import (_class_of_code, _entity_type, _id_column, allowed_edges,
                            cidoc_index)
    from .contract import known_property_names
    qualia = known_property_names()
    names: set = set()
    owner: Dict[str, str] = {}
    for i, sub in enumerate(items):
        if not isinstance(sub, dict):
            errors.append(f"{KEY}[{i}] is not an object")
            continue
        name = sub.get("name")
        where = f"sub-unit {name!r}" if name else f"{KEY}[{i}]"
        if not isinstance(name, str) or row_rules.slug(name) != name or not name:
            errors.append(f"{where}: name is a short word in lower case, letters, digits "
                          f"and _ («laterizi»): it ends the id of the sub-unit")
        elif name in names:
            errors.append(f"{where}: two sub-units have this name, and would be one node")
        names.add(name)
        for key in sub:
            if key not in KEYS and not str(key).startswith("_"):
                errors.append(f"{where}: {key!r} is not one of {', '.join(KEYS)}")
        row_rules.check_unit_types(where, sub, errors)
        node_type, edge = str(sub.get("node_type") or NODE_TYPE), \
            str(sub.get("edge_type") or EDGE_TYPE)
        klass = _class_of(node_type)
        if klass is None:
            errors.append(f"{where}: node_type {node_type!r} is not a stratigraphic type: "
                          f"a sub-unit is a unit inside another ({NODE_TYPE}, a series)")
        else:
            idc = _id_column(columns)
            unit = _class_of_code(_entity_type(idc, cidoc_index())) if idc else "StratigraphicUnit"
            legal = {e["edge_type"] for e in allowed_edges(klass.__name__, unit)}
            if edge not in legal:
                errors.append(f"{where}: the datamodel does not allow {edge!r} from "
                              f"{klass.__name__} to {unit} (allowed: "
                              f"{', '.join(sorted(legal)) or 'none'})")
        own = sub.get("column_mappings")
        if not isinstance(own, dict) or not own:
            errors.append(f"{where}: column_mappings says which columns describe it, and "
                          f"is missing or empty: it would never be born")
            continue
        seen: Dict[Tuple[str, str], str] = {}
        for col, cfg in own.items():
            if str(col).startswith("_"):
                continue
            here = f"{where}: column {col!r}"
            if not isinstance(cfg, dict):
                errors.append(f"{here} is not an object")
                continue
            if col in columns:
                errors.append(f"{here} is also in column_mappings: a column is of the unit "
                              f"or of its sub-unit, not of both")
            if col in owner and owner[col] != name:
                errors.append(f"{here} is also of the sub-unit {owner[col]!r}")
            owner.setdefault(str(col), str(name))
            refused = [k for k in _REFUSED if k in cfg]
            if not row_rules.makes_property(cfg) or refused:
                errors.append(f"{here}: a column of a sub-unit is one of its qualia "
                              f"(property_name)"
                              + (f", and cannot say {', '.join(refused)}" if refused else ""))
                continue
            row_rules.check(col, cfg, own, errors, warnings, "sqlite")
            quale = str(cfg["property_name"]).lower()
            place = (qualia.get(quale, quale), row_rules.part_of_value(cfg))
            if place in seen:
                errors.append(f"{here}: {seen[place]!r} already gives {cfg['property_name']!r} "
                              f"of this sub-unit: the way back could not tell which of the "
                              f"two columns the value is of")
            seen.setdefault(place, str(col))


def _class_of(node_type: str):
    from ..utils.utils import STRATIGRAPHIC_CLASS_MAP
    klass = STRATIGRAPHIC_CLASS_MAP.get(node_type)
    if klass is None:
        klass = next((c for c in STRATIGRAPHIC_CLASS_MAP.values()
                      if c.__name__ == node_type), None)
    return klass


# ── the import ───────────────────────────────────────────────────────────────

def make(importer: Any, row: Dict[str, Any], unit: Any) -> None:
    """The sub-units of one row, found or made, with their qualia. ``importer``
    is the reader of the table (its graph, how it writes a property)."""
    for sub, applies in for_unit(importer.mapping, unit):
        columns = sub["column_mappings"]
        if not applies:
            importer._not_of_this_type(unit, row, columns)
            continue
        if not row_rules.property_rows(columns, row):
            continue
        klass = _class_of(str(sub.get("node_type") or NODE_TYPE))
        edge_type = str(sub.get("edge_type") or EDGE_TYPE)
        if klass is None or not type(importer.graph).validate_connection(
                klass.node_type, getattr(unit, "node_type", None), edge_type):
            importer.warnings.append(
                f"'{unit.name}' ({type(unit).__name__}): its row's {sub['name']} make no "
                f"sub-unit — the datamodel has no {edge_type} into a {type(unit).__name__}")
            continue
        node_id = sub_id(unit.node_id, sub["name"])
        node = importer.graph.find_node_by_id(node_id)
        if node is None:
            label = str(sub.get("display_name") or sub["name"])
            node = klass(node_id=node_id, name=f"{unit.name} {label}", description="")
            importer.graph.add_node(node)
        edge_id = f"{node_id}_{edge_type}_{unit.node_id}"
        if not importer.graph.find_edge_by_id(edge_id):
            importer.graph.add_edge(edge_id=edge_id, edge_source=node_id,
                                    edge_target=unit.node_id, edge_type=edge_type)
        importer._process_pyarchinit_properties(row, node, columns)
