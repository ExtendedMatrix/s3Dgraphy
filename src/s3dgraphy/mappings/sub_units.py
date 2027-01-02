"""The SUB-UNITS a row describes with some of its columns (MICRO-PYA10, E.D.
30 Dec 2026; MICRO-PYA12, E.D. 30 Dec 2026 and 1 Jan 2027) — grammar 1.13,
read by the import AND by the way back.

A sheet may describe, beside the unit, a part of it: the bricks, the stones and
the binder of a wall each have their material, their shape, their colour. Those
columns are not of the wall: three materials on one unit would be one property
written three times. The key ``sub_units`` of a mapping says so::

    "sub_units": [
      {"name": "laterizi", "display_name": "Laterizi",
       "node_type": "serCOMP", "edge_type": "is_part_of",
       "definition": "Laterizi",
       "when_unit_type": ["USM"],
       "column_mappings": {
         "materiali_lat": {"property_name": "material_type"},
         "colore_lat":    {"property_name": "color"}}}]

* a sub-unit is a COMPONENT (node datamodel 1.6.112: ``COMP``, ``serCOMP``,
  ``COMPD``, ``serCOMPD``; ``COMP`` when the mapping does not say), part of the
  unit (``is_part_of``), born only when one of its columns has a value;
* its id is stable and OPAQUE, as for the other nodes (a uuid5 of the unit and
  of the group): importing again finds the same one, and the id says nothing;
* it SAYS WHICH GROUP it is by its ``definition`` PropertyNode (the quale
  ``definition``; the group's ``definition``, by default its display name): the
  import writes it, a person may write it on a component drawn by hand;
* the way back RECOGNISES it FROM THE CONNECTOR (:func:`match`): a component
  that ``is_part_of`` the unit of the row, OF THE GROUP'S TYPE, whose
  definition is the group's (its term, or its words); a component with no
  definition only when its type leaves one group possible. Its qualia go into
  the columns of the row; it is not a row, and no relation of it goes into the
  row's relations.

MICRO-PYA13 (E.D. 1 Jan 2027): the binder is a SERIES (``serCOMP``: the
courses of mortar of a facing come back the same along the wall), so in the
pyArchInit piece bricks, stone and binder are all ``serCOMP`` and only their
definition tells them apart; a component with no definition that no group can
take stays loose, counted and said. The type counts: a single ``COMP`` — one
joint measured on its own — is not the binder's series even when its
definition says «Legante», and stays loose beside it.

A serSU drawn by hand in a wall is a UNIT, not a component: it goes back as a
row of its own (the family's serSU with a sheet of its own). A component the
groups do not recognise is not a row either (a component stays out of the
tabular lists, :mod:`s3dgraphy.components`): it is counted and said.

Until grammar 1.12 the sub-unit was a serSU whose id ``<unit>::sub::<name>`` was
its sign (MICRO-PYA10): E.D., 30 Dec 2026, «una cosa non pulita». The id says
nothing any more.
"""
from __future__ import annotations

import uuid
from typing import Any, Callable, Dict, Iterator, List, Optional, Sequence, Tuple

from . import row_rules

KEY = "sub_units"
NODE_TYPE = "COMP"
EDGE_TYPE = "is_part_of"
DEFINITION = "definition"
KEYS = ("name", "display_name", "description", "node_type", "edge_type", DEFINITION,
        row_rules.WHEN_UNIT_TYPE, "column_mappings", "notes")
#: the namespace of the ids of the sub-units (uuid5 of the unit and the group)
_NS = uuid.uuid5(uuid.NAMESPACE_URL, "https://w3id.org/extendedmatrix/mapping/sub-unit")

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
    """The id of the sub-unit *name* of the unit *unit_id*: stable (importing
    again finds the same node) and opaque (it says nothing)."""
    return str(uuid.uuid5(_NS, f"{unit_id}|{name}"))


def node_type_of(sub: Dict[str, Any]) -> str:
    return str(sub.get("node_type") or NODE_TYPE)


def definition_of(sub: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    """``(words, term)`` the group's components say they are: the group's
    ``definition`` — a string, or ``{"value", "concept"}`` — or its display
    name, or its name."""
    d = sub.get(DEFINITION)
    if isinstance(d, dict):
        return str(d.get("value") or sub.get("display_name") or sub["name"]), \
            (str(d["concept"]) if d.get("concept") else None)
    return str(d or sub.get("display_name") or sub["name"]), None


def _fold(text: Any) -> str:
    return " ".join(str(text or "").split()).casefold()


def is_sub_unit(node: Any) -> bool:
    """Whether *node* may be a sub-unit of a row: a component. Which group it
    is, and of which unit, is said by :func:`match` from the connector."""
    from ..components import is_component
    return is_component(node)


def match(mapping: Any, unit: Any, parts: Sequence[Any],
          says: Callable[[Any], Tuple[str, Optional[str]]]) -> Dict[str, Any]:
    """``{group name: component}``: the components *parts* (those that
    ``is_part_of`` *unit*) recognised as the sub-units the mapping declares
    for a unit of this type. *says* gives ``(definition words, term)`` of a
    component. Always of the group's node_type (MICRO-PYA13: a single COMP
    is not a series); first by the definition (the term, or the words, case
    and spaces aside); then a component with no definition, only when its
    type leaves one group possible. A component matches one group at most."""
    subs = [s for s, applies in for_unit(mapping, unit) if applies]
    found: Dict[str, Any] = {}
    free = list(parts)
    said = {id(p): says(p) for p in free}
    for sub in subs:
        words, term = definition_of(sub)
        kind = node_type_of(sub)
        for p in free:
            if getattr(p, "node_type", None) != kind:
                continue
            pw, pt = said[id(p)]
            if (term and pt and pt == term) or (pw and _fold(pw) == _fold(words)):
                found[sub["name"]] = p
                free.remove(p)
                break
    left = [s for s in subs if s["name"] not in found]
    for sub in left:
        kind = node_type_of(sub)
        groups = [s for s in left if node_type_of(s) == kind and s["name"] not in found]
        quiet = [p for p in free if getattr(p, "node_type", None) == kind
                 and not any(said[id(p)])]
        if len(groups) == 1 and len(quiet) == 1:
            found[sub["name"]] = quiet[0]
            free.remove(quiet[0])
    return found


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
    said: Dict[str, Tuple[str, Optional[str]]] = {}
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
        from ..components import COMPONENT_TYPES, is_component
        if klass is None or not is_component(klass):
            errors.append(f"{where}: node_type {node_type!r} is not a component: a sub-unit is "
                          f"a part of the unit that is neither a find nor a unit of its own — "
                          f"{', '.join(COMPONENT_TYPES)} (grammar 1.13; the serSU of 1.12 is "
                          f"serCOMP)")
        else:
            idc = _id_column(columns)
            unit = _class_of_code(_entity_type(idc, cidoc_index())) if idc else "StratigraphicUnit"
            legal = {e["edge_type"] for e in allowed_edges(klass.__name__, unit)}
            if edge not in legal:
                errors.append(f"{where}: the datamodel does not allow {edge!r} from "
                              f"{klass.__name__} to {unit} (allowed: "
                              f"{', '.join(sorted(legal)) or 'none'})")
        d = sub.get(DEFINITION)
        if d is not None and not (isinstance(d, str) and d.strip()) and not (
                isinstance(d, dict) and (d.get("value") or d.get("concept"))
                and set(d) <= {"value", "concept"}):
            errors.append(f"{where}: definition is what its components say they are — a "
                          f"word («Laterizi») or {{\"value\", \"concept\"}}")
        elif isinstance(name, str) and name:
            words, term = definition_of(sub)
            for other, (ow, ot) in said.items():
                if _fold(ow) == _fold(words) or (term and ot == term):
                    errors.append(f"{where}: its definition is also the sub-unit {other!r}'s: "
                                  f"the way back could not tell their components apart")
            said[name] = (words, term)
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
    is the reader of the table (its graph, how it writes a property). A
    component already part of the unit that the groups recognise
    (:func:`match`: one drawn by hand, one made by an earlier import) is the
    one that is filled, never a second beside it."""
    graph = importer.graph
    known: Optional[Dict[str, Any]] = None
    for sub, applies in for_unit(importer.mapping, unit):
        columns = sub["column_mappings"]
        if not applies:
            importer._not_of_this_type(unit, row, columns)
            continue
        if not row_rules.property_rows(columns, row):
            continue
        klass = _class_of(node_type_of(sub))
        edge_type = str(sub.get("edge_type") or EDGE_TYPE)
        if klass is None or not type(graph).validate_connection(
                klass.node_type, getattr(unit, "node_type", None), edge_type):
            importer.warnings.append(
                f"'{unit.name}' ({type(unit).__name__}): its row's {sub['name']} make no "
                f"sub-unit — the datamodel has no {edge_type} into a {type(unit).__name__}")
            continue
        node = graph.find_node_by_id(sub_id(unit.node_id, sub["name"]))
        if node is None:
            if known is None:
                from ..components import parts_of
                known = match(importer.mapping, unit, parts_of(graph, unit.node_id),
                              lambda p: says_of_graph(graph, p))
            node = known.get(sub["name"])
        if node is None:
            label = str(sub.get("display_name") or sub["name"])
            node = klass(node_id=sub_id(unit.node_id, sub["name"]),
                         name=f"{unit.name} {label}", description="")
            graph.add_node(node)
        if not any(e.edge_type == edge_type and e.edge_source == node.node_id
                   and e.edge_target == unit.node_id for e in graph.edges):
            graph.add_edge(edge_id=f"{node.node_id}_{edge_type}_{unit.node_id}",
                           edge_source=node.node_id, edge_target=unit.node_id,
                           edge_type=edge_type)
        if not any(says_of_graph(graph, node)):
            _write_definition(graph, node, sub)
        importer._process_pyarchinit_properties(row, node, columns)


def says_of_graph(graph: Any, node: Any) -> Tuple[str, Optional[str]]:
    """``(definition words, term)`` of a component of a :class:`Graph`."""
    from ..nodes.property_node import DEFINITION_PROPERTY
    from ..terms import term_of
    for p in graph.get_property_nodes_for_node(node.node_id):
        if str(getattr(p, "property_type", "") or getattr(p, "name", "")).lower() \
                == DEFINITION_PROPERTY:
            return str(getattr(p, "value", "") or ""), \
                (term_of(p, graph) or {}).get("concept")
    return "", None


def _write_definition(graph: Any, node: Any, sub: Dict[str, Any]) -> None:
    """The component says which group it is: its ``definition`` PropertyNode."""
    from ..nodes.property_node import PropertyNode, DEFINITION_PROPERTY
    words, term = definition_of(sub)
    pid = f"{node.node_id}_{DEFINITION_PROPERTY}"
    if graph.find_node_by_id(pid) is None:
        prop = graph.add_node(PropertyNode(node_id=pid, name=DEFINITION_PROPERTY, value=words,
                                           property_type=DEFINITION_PROPERTY))
        if term:
            from ..terms import set_term
            set_term(prop, {"concept": term}, write_value=False, graph=graph)
    eid = f"{node.node_id}_has_property_{pid}"
    if not graph.find_edge_by_id(eid):
        graph.add_edge(edge_id=eid, edge_source=node.node_id, edge_target=pid,
                       edge_type="has_property")
