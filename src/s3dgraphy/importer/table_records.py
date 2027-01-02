"""The RECORDS of a database table that is not the table of the units
(MICRO-PYA2, E.D. 29 Dec 2026) — pyArchInit's samples, finds, bags, documents,
structures, sites, epochs, people…

:class:`~s3dgraphy.importer.pyarchinit_importer.PyArchInitImporter` was written
for ``us_table``: every row a stratigraphic unit. A mapping whose
``table_settings`` say ``"reader": "records"`` is read here instead: a row is a
record of the class its id column names (an EM type, or a CIDOC class), and
everything else — properties, places, epochs, groups, persons, linked entities —
is read by the same functions as a unit's row.

Optional keys (a mapping without ``reader`` is read exactly as before):

``table_settings``
    ``reader: "records"``;
    ``record_id``: the template of the node's id when no ``is_passthrough``
    column gives one — ``{column}`` as written, ``{column:format}`` with a
    format of :data:`FORMATS`, ``{@name}`` the record's name. The same record
    read twice, or named first by a unit's row, is one node;
    ``same_as``: the template of the id of a node that, when the graph already
    has it, IS the record (a person who is already an author);
    ``site_column``: the column that names the site, when it is not ``sito``.
``place_chain`` (top level)
    the columns of the administrative places, broadest first: each is in the
    one before it, the record in the last one that has a value.
``study_link`` (top level) ``{edge_type | cidoc}``
    the record hangs off the STUDY of the graph (made, and said, when missing).
on a column
    ``row_link`` ``{table, target_column, match?, mapping?, edge_type | cidoc,
    reverse?, separator?, range?}``: the cell names a row of ANOTHER table;
    the record is linked to the node of that row. ``match`` is ``{column of the
    other table: column of this one}``, asked only when it has a value here. A
    row whose node is not in the graph is counted and said: no node is invented;
    ``is_own``: true — a linked entity that belongs to this record only, never
    found by name (two expenses of 1200 are two amounts);
    ``required``: true — a row with nothing in this column makes no record; or
    ``{"except": [values]}`` — a row with one of these makes none (a day of
    leave is not an activity of the study); in a ``row_link``, ``required:
    true`` — no record when the row it names has no node (a count of no bag);
    ``property_part: "value"`` / ``property_element`` — when the record is
    itself a property (the count of a bag): its value (a number when the cell
    is one), a declared element. ``find_class`` and ``find_part`` are KEYS of
    em-find-class and em-find-part: ``value_terms`` says which word is which
    key, and a word with none stays the source's word. ``concept`` is the term
    that classifies what is counted (the typology, «Ceramica comune»), from
    ``value_terms`` or from the column's ``source_list``: a word with no concept
    is not written, it is counted and said. The three may be a ``constant``;
    ``cell_format: "measures"`` with ``measures`` ``{name, value, unit?,
    qualia}`` — a cell that is a list of measures, ``name`` / ``value`` /
    ``unit`` the positions in each.

The way back is :mod:`s3dgraphy.sync.table_ingestor`.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..mappings import row_rules

READER = "records"

#: the elements a ``property_element`` may name (nodes: PropertyNode.properties)
ELEMENTS = ("find_class", "find_part", "concept")

_FIELD = re.compile(r"\{(@?\w+)(?::(\w+))?\}")

#: how many units an interval («3200-3201») may name
MAX_RANGE = 500


def grouped_as(graph, node_id: str):
    """The group that took the place of the importer's node ``node_id``
    (``importer_id``, written by the projector's grouping), or None."""
    if not str(node_id).startswith("group::"):
        return None
    return next((n for n in graph.nodes if isinstance(getattr(n, "attributes", None), dict)
                 and n.attributes.get("importer_id") == node_id), None)


def cell_text(value: Any) -> str:
    """A cell as text; a whole number without its ``.0`` (a column with
    another affinity in another table)."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _key(value: Any) -> str:
    from .pyarchinit_importer import PyArchInitImporter
    return PyArchInitImporter._slug(value) or "_"


def _code(value: Any) -> str:
    from .pyarchinit_importer import PyArchInitImporter
    return PyArchInitImporter._norm_code(value)


def _site(value: Any) -> str:
    from ..hdto import site_place_id
    return site_place_id(value)


def toponym_id(name: str) -> str:
    """The id of an administrative place: the sync's (``GraphProjector``)."""
    return hashlib.sha1(f"{name}|toponym".encode()).hexdigest()[:32]


#: the formats of a field of an id: ``key`` the slug of a sample's id, ``slug``
#: of a group's, ``code`` a period's number, ``site`` the id of a site's place
FORMATS: Dict[str, Callable[[Any], str]] = {
    "key": _key, "slug": lambda v: row_rules.slug(v) or "_", "code": _code, "site": _site}


def settings_of(mapping: Any) -> Dict[str, Any]:
    from ..mappings.authoring import source_settings
    return source_settings(mapping or {}) or {}


def is_records(mapping: Any) -> bool:
    return isinstance(mapping, dict) and settings_of(mapping).get("reader") == READER


def site_column(mapping: Any) -> str:
    return str(settings_of(mapping).get("site_column") or "sito")


def columns_of(mapping: Dict[str, Any]) -> Dict[str, Any]:
    return {n: c for n, c in (mapping.get("column_mappings") or {}).items()
            if isinstance(c, dict)}


def id_column(mapping: Dict[str, Any]) -> Tuple[Optional[str], Dict[str, Any]]:
    return next(((n, c) for n, c in columns_of(mapping).items() if c.get("is_id")), (None, {}))


def fill_template(template: str, row: Dict[str, Any], name: str = "") -> str:
    def one(match: "re.Match") -> str:
        field, fmt = match.group(1), match.group(2)
        value = name if field == "@name" else cell_text(row.get(field))
        return FORMATS[fmt](value) if fmt else value
    return _FIELD.sub(one, template)


def record_id(mapping: Dict[str, Any], row: Dict[str, Any], name: str) -> Optional[str]:
    """The id of the node of a row: its passthrough column, else the template."""
    for col, cfg in columns_of(mapping).items():
        if cfg.get("is_passthrough") and cell_text(row.get(col)):
            return cell_text(row[col])
    template = settings_of(mapping).get("record_id")
    return fill_template(str(template), row, name) if template else None


def record_class(cfg: Dict[str, Any]):
    """``(class, CIDOC class or None)`` of the records of an id column."""
    if cfg.get("cidoc_direct") and not cfg.get("node_type"):
        from ..cidoc_entities import canonical_class
        from ..nodes.cidoc_entity_node import CidocEntityNode
        return CidocEntityNode, canonical_class(cfg.get("cidoc"))
    from ..nodes.base_node import Node
    from ..utils.utils import get_stratigraphic_node_class
    wanted = str(cfg.get("node_type") or "")
    cls = next((c for c in Node.node_type_map.values()
                if getattr(c, "__name__", None) == wanted), None)
    return cls or get_stratigraphic_node_class(wanted), None


# ── the elements of a count ──────────────────────────────────────────────────

def _key_of(term: Dict[str, Any]) -> str:
    """The key of a concept of an em module: the last part of its URI."""
    return re.split(r"[/#]", str(term["concept"]).rstrip("/#"))[-1]


def _listed(importer, column: Dict[str, Any], word: str) -> Tuple[Any, List[str]]:
    """``(term, labels)`` of a word in the source's own list, when the list is
    installed; ``(None, [])`` otherwise."""
    from types import SimpleNamespace
    from ..mappings import source_lists
    if source_lists.scheme_of(column) is None:
        return None, []
    lookup = importer.__dict__.get("_list_lookup")
    if lookup is None:
        lookup = importer._list_lookup = source_lists.Lookup()
    holder = SimpleNamespace(data={})
    lookup.row([(holder, column, word)])
    term = holder.data.get("concept")
    held = lookup.schemes.get(source_lists.scheme_of(column)) if term else None
    concept = held.source.get(term["concept"]) if held else None
    return term, [text for _lang, text in source_lists.labels_of(concept or {})]


def element_value(importer, column: Dict[str, Any], value: Any) -> Any:
    """What a cell says of an element: the key (or the word, when it has none)
    of a class and a part, the term of a ``concept``; None for nothing."""
    from ..mappings.value_terms import term_for
    if row_rules.is_empty(value):
        return None
    word = str(value).strip()
    term = term_for(column, word)
    if column.get("property_element") == "concept":
        return term or _listed(importer, column, word)[0]
    if term is None:
        # the same word in another language: the source's list knows it
        labels = _listed(importer, column, word)[1]
        term = next((t for t in (term_for(column, text) for text in labels) if t), None)
    return _key_of(term) if term else word


def same_element(a: Any, b: Any) -> bool:
    """Whether two elements say one thing: a term is its concept."""
    def code(x):
        return x.get("concept") if isinstance(x, dict) else x
    return (code(a) or None) == (code(b) or None)


def element_word(column: Dict[str, Any], element: Any, lang: Optional[str] = None) -> Any:
    """The word an element goes back as: the source's own, from ``value_terms``
    (in the language of the database when there is one), else its label."""
    if not element:
        return None
    terms = ((column.get("value_terms") or {}).get("terms") or {}).items()
    words = [(w, t) for w, t in terms if isinstance(t, dict) and t.get("concept") and (
        t["concept"] == element.get("concept") if isinstance(element, dict)
        else _key_of(t) == element)]
    words.sort(key=lambda wt: wt[1].get("lang") != lang)
    if words:
        return words[0][0]
    return element.get("label") or None if isinstance(element, dict) else element


# ── one row ──────────────────────────────────────────────────────────────────

def _count(importer, what: str, sample: str = "") -> None:
    said = importer.__dict__.setdefault("record_skips", {})
    entry = said.setdefault(what, [0, []])
    entry[0] += 1
    if sample and len(entry[1]) < 5:
        entry[1].append(sample)


#: what a column says of the record itself: never a thing the record cites
OF_ITSELF = ("is_id", "is_description", "is_passthrough", "row_link", "is_linked_entity")


def _view(importer, mapping: Dict[str, Any]) -> Dict[str, Any]:
    """The mapping as the membership readers see it: without the columns that
    are of the record itself (a SampleNode, an AuthorNode… would be read as a
    thing it cites), the linked entities, the links to rows and the
    administrative places, each read by its own function."""
    cached = importer.__dict__.get("_records_view")
    if cached is None or cached[0] is not mapping:
        chain = set(mapping.get("place_chain") or ())
        columns = {n: c for n, c in columns_of(mapping).items()
                   if n not in chain and not any(c.get(k) for k in OF_ITSELF)}
        cached = importer.__dict__["_records_view"] = (
            mapping, {**mapping, "column_mappings": columns})
    return cached[1]


def process(importer, row: Dict[str, Any]):
    """The record of one row: its node (found or made), what it says and what
    it is linked to. ``None`` when the row makes none (counted, said at the end)."""
    from ..nodes.document_node import DocumentNode  # noqa: F401 — registers the classes
    from ..terms import convert
    mapping = importer.mapping
    row.setdefault("sito", row.get(site_column(mapping)))
    id_col, cfg = id_column(mapping)
    for col, column in columns_of(mapping).items():
        rule = column.get("required")
        if rule is True and row_rules.is_empty(row.get(col)):
            _count(importer, f"nothing in {col}")
            return None
        if isinstance(rule, dict) and cell_text(row.get(col)) in rule.get("except", ()):
            _count(importer, f"{col} «{cell_text(row.get(col))}», which the mapping leaves out")
            return None
        spec = column.get("row_link")
        if isinstance(spec, dict) and spec.get("required") and not \
                importer.__dict__.get("_links_may_miss") and not _named_nodes(
                importer, spec, row, link_items(spec, row.get(col))[:1]):
            _count(importer, f"{col} names a row of {spec.get('table')} with no node in "
                             f"this graph")
            return None
    if row_rules.is_empty(row.get(id_col)):
        _count(importer, f"nothing in {id_col}, the identifier")
        return None
    row[id_col] = cell_text(row[id_col])
    name = importer._resolve_node_name(row, id_col)
    node_id = record_id(mapping, row, name)
    graph = importer.graph
    rows = importer.__dict__.setdefault("record_rows", {})
    node = graph.find_node_by_id(node_id) if node_id else None
    if node is None and node_id:
        # the group a synchronisation put in its place keeps this id beside its own
        node = grouped_as(graph, node_id)
    same_as = settings_of(mapping).get("same_as")
    if node is None and same_as:
        other = graph.find_node_by_id(fill_template(str(same_as), row, name))
        if other is not None and other.node_id not in rows:
            node = other
    if node is not None and node.node_id in rows:
        _count(importer, "the identity of another row, said once", name)
        return None
    description = next((row.get(n) for n, c in columns_of(mapping).items()
                        if c.get("is_description")), None)
    description = "" if row_rules.is_empty(description) else str(description)
    if node is None:
        if importer._use_existing_graph and len(graph.nodes) > 0:
            if name not in importer.unmatched:
                importer.unmatched.append(name)
            importer.orphans.append({"key_id": name, "payload": {
                "source": "pyarchinit", "row": dict(row)}})
            return None
        node = _make(importer, cfg, row, node_id, name, description)
        if node is None:
            return None
        graph.add_node(node)
        convert(graph, node)                 # the typology of a count: a relation
    elif description and (importer.overwrite or (getattr(node, "description", "") or "")
                          in ("", "Site")):          # hdto.make_site_place's placeholder
        node.description = description
    rows[node.node_id] = dict(row)
    importer.mapping = _view(importer, mapping)
    try:
        columns = importer.mapping["column_mappings"]
        if any(row_rules.makes_property(c) and not row_rules.is_empty(row_rules.cell_of(c, n, row))
               for n, c in columns.items()):
            importer._process_pyarchinit_properties(row, node)
        importer._process_memberships(row, node)
        _measures(importer, columns, row, node)
    finally:
        importer.mapping = mapping
    importer._process_linked_entities(row, node)
    _place_chain(importer, mapping, row, node)
    for col, column in columns_of(mapping).items():
        if isinstance(column.get("row_link"), dict):
            _link_rows(importer, col, column["row_link"], row, node)
    if isinstance(mapping.get("study_link"), dict):
        _link_study(importer, mapping["study_link"], row, node)
    return node


def _make(importer, cfg: Dict[str, Any], row: Dict[str, Any], node_id: Optional[str],
          name: str, description: str):
    import inspect
    import uuid
    cls, cidoc_class = record_class(cfg)
    kwargs: Dict[str, Any] = {"node_id": node_id or str(uuid.uuid4()), "name": name,
                              "description": description}
    if cidoc_class:
        kwargs["cidoc_class"] = cidoc_class
    if cfg.get("location_kind"):
        kwargs["kind"] = cfg["location_kind"]
    later: Dict[str, Any] = {}
    params = inspect.signature(cls.__init__).parameters
    data: Dict[str, Any] = {}
    for col, column in columns_of(importer.mapping).items():
        value = column["constant"] if isinstance(column.get("constant"), str) else row.get(col)
        if row_rules.is_empty(value):
            continue
        if column.get("is_attribute"):
            attr = str(column.get("property_name") or col)
            value = importer._coerce_time(value) if attr.endswith("_time") else str(value).strip()
            if value is not None:
                (kwargs if attr in params else later)[attr] = value
        elif column.get("property_part") == "value":
            value = row_rules.number_or_text(value)
            kwargs["value"] = int(value) if isinstance(value, float) and \
                value.is_integer() else value
        elif column.get("property_element") in ELEMENTS:
            element = element_value(importer, column, value)
            if element is None:
                _count(importer, f"a word of {col} with no concept in its list: it stays "
                                 f"in the database", str(value).strip())
            else:
                data[column["property_element"]] = element
    if cls.__name__ == "PropertyNode":
        kwargs["name"] = kwargs["property_type"] = str(cfg.get("property_name"))
        if data:
            kwargs["data"] = data
        if cfg.get("unit"):
            kwargs.setdefault("data", {})["units"] = cfg["unit"]
    for pname, param in params.items():
        if pname != "self" and pname not in kwargs and param.default is param.empty \
                and param.kind not in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
            _count(importer, f"no {pname}, which a {cls.__name__} requires", name)
            return None
    node = cls(**{k: v for k, v in kwargs.items() if k in params})
    for attr, value in later.items():
        setattr(node, attr, value)
    if cfg.get("place_level"):
        node.attributes.update({"group_kind": cfg.get("location_kind"), "name": name,
                                "level": str(cfg["place_level"]), "group_uuid": node.node_id})
    return node


# ── measures in a cell ───────────────────────────────────────────────────────

def measure_rows(column: Dict[str, Any], value: Any) -> List[Tuple[list, Optional[str], str, str]]:
    """``[(row of the cell, quale, value, unit)]`` of a list of measures; the
    quale is None for a name the mapping gives none."""
    rows = row_rules._literal(value) if not row_rules.is_empty(value) else None
    spec = column.get("measures") or {}
    qualia = {str(k).strip().lower(): v for k, v in (spec.get("qualia") or {}).items()}

    def at(row, key: str) -> str:
        i = spec.get(key)
        return cell_text(row[i]) if isinstance(i, int) and i < len(row) else ""
    out = []
    for row in rows or []:
        if isinstance(row, list) and at(row, "value"):
            out.append((row, qualia.get(at(row, "name").lower()), at(row, "value"),
                        at(row, "unit")))
    return out


def _measures(importer, columns: Dict[str, Any], row: Dict[str, Any], node) -> None:
    for col, column in columns.items():
        if column.get("cell_format") != "measures":
            continue
        seen: Dict[str, int] = {}
        for item, quale, value, unit in measure_rows(column, row.get(col)):
            if not quale:
                _count(importer, f"a measure of {col} whose name has no quale in the mapping",
                       f"{node.name}: {item}")
                continue
            seen[quale] = seen.get(quale, 0) + 1
            suffix = quale if seen[quale] == 1 else f"{quale}_{seen[quale]}"
            importer._create_property(node.node_id, suffix, value, property_type=quale,
                                      unit=unit or None)
            prop = importer.graph.find_node_by_id(f"{node.node_id}_{suffix}")
            if prop is not None:
                prop.name = quale


# ── places ───────────────────────────────────────────────────────────────────

def _edge(graph, edge_id: str, source: str, target: str, edge_type: str):
    found = graph.find_edge_by_id(edge_id)
    return found or graph.add_edge(edge_id=edge_id, edge_source=source,
                                   edge_target=target, edge_type=edge_type)


def _place_chain(importer, mapping: Dict[str, Any], row: Dict[str, Any], node) -> None:
    """The administrative places of the record, the nodes and edges of the sync
    (``GraphProjector._emit_toponym_chain``)."""
    from ..nodes.group_node import LocationNodeGroup
    graph, above = importer.graph, None
    for col in mapping.get("place_chain") or ():
        name = cell_text(row.get(col))
        if not name:
            continue
        uid = toponym_id(name)
        if uid == above:            # a province named as its comune: one place
            continue
        if graph.find_node_by_id(uid) is None:
            level = columns_of(mapping).get(col, {}).get("place_level") or col
            place = LocationNodeGroup(node_id=uid, name=name, kind="toponym",
                                      description=f"Administrative level: {level}")
            place.attributes.update({"group_kind": "toponym", "level": level,
                                     "name": name, "group_uuid": uid})
            graph.add_node(place)
        if above:
            _edge(graph, f"chain_{uid}_{above}", uid, above,
                  "is_in_location").attributes["is_primary"] = False
        above = uid
    if above:
        _edge(graph, f"chain_{node.node_id}_{above}", node.node_id, above,
              "is_in_location").attributes["is_primary"] = False


# ── the link to a row of another table ───────────────────────────────────────

class TargetTable:
    """The rows of another table of the same database, and the node of each."""

    def __init__(self, importer, spec: Dict[str, Any]) -> None:
        self.rows: List[Dict[str, Any]] = []
        self.error: Optional[str] = None
        self.importer = importer
        self.mapping = target_mapping(spec) or {}
        self._index: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        table = str(spec.get("table") or "")
        if not self.mapping:
            self.error = "no installed mapping reads that table: the community package is missing"
            return
        if not importer._is_safe_identifier(table):
            self.error = f"{table!r} is not the name of a table"
            return
        conn = importer._connect()
        try:
            cursor = conn.cursor()
            cursor.execute(f"SELECT * FROM {table}")
            names = [d[0] for d in cursor.description]
            self.rows = [dict(zip(names, r)) for r in cursor.fetchall()]
        except Exception as exc:  # noqa: BLE001 — said: the record stays, unlinked
            self.error = str(exc)
        finally:
            conn.close()

    def find(self, column: str, value: str, match: Dict[str, str]) -> List[Dict[str, Any]]:
        if not any(k[0] == column for k in self._index):
            for row in self.rows:
                self._index.setdefault((column, cell_text(row.get(column))), []).append(row)
        return [r for r in self._index.get((column, value), ())
                if all(cell_text(r.get(c)) == v for c, v in match.items())]

    def node_of(self, row: Dict[str, Any]):
        """The node of a row, by the identity its own mapping gives it; for a
        row with none, by its name."""
        col, _cfg = id_column(self.mapping)
        if not col:
            return None
        own, self.importer.mapping = self.importer.mapping, self.mapping
        try:
            name = self.importer._resolve_node_name(dict(row), col)
            uid = record_id(self.mapping, row, name)
            graph = self.importer.graph
            if uid:
                found = graph.find_node_by_id(uid)
                same_as = settings_of(self.mapping).get("same_as")
                if found is None and same_as:
                    found = graph.find_node_by_id(fill_template(str(same_as), row, name))
                return found
            return self.importer._find_node_by_name(name)
        finally:
            self.importer.mapping = own


def target_mapping(spec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The mapping of the table a ``row_link`` names: the registered one
    (``pyarchinit``) of that name, else the one that reads that table."""
    from ..mappings.authoring import normalize_mapping
    from ..mappings.registry import mapping_registry as reg
    names = [str(spec["mapping"])] if spec.get("mapping") else \
        [m[0] for m in reg.list_available_mappings("pyarchinit")]
    for name in names:
        found = reg.load_mapping(name, "pyarchinit")
        if found and (spec.get("mapping")
                      or settings_of(found).get("table_name") == spec.get("table")):
            return normalize_mapping(found)
    return None


def link_items(spec: Dict[str, Any], cell: Any) -> List[str]:
    """The rows a cell names: one, several with ``separator``, an interval of
    numbers with ``range``."""
    if row_rules.is_empty(cell):
        return []
    out: List[str] = []
    text = cell_text(cell)
    for item in (text.split(str(spec["separator"])) if spec.get("separator") else [text]):
        item = item.strip()
        span = re.fullmatch(r"(\d+)\s*" + re.escape(str(spec["range"])) + r"\s*(\d+)", item) \
            if spec.get("range") else None
        if span and 0 <= int(span.group(2)) - int(span.group(1)) < MAX_RANGE:
            out += [str(n) for n in range(int(span.group(1)), int(span.group(2)) + 1)]
        elif item:
            out.append(item)
    return list(dict.fromkeys(out))


def link_type(spec: Dict[str, Any], source, target) -> Optional[str]:
    """The edge of a ``row_link`` / ``study_link`` between two nodes, when the
    datamodel (or, for a CIDOC relation, the registry) allows it."""
    from ..graph import Graph
    if spec.get("edge_type"):
        edge = str(spec["edge_type"])
        return edge if Graph.validate_connection(source.node_type, target.node_type, edge) else None
    from ..cidoc_entities import canonical_property, relation_verdict
    prop = canonical_property(spec.get("cidoc"))
    if not prop:
        return None

    def of(node):
        return node.node_type if str(node.node_type).startswith("crm") else type(node).__name__
    return prop if relation_verdict(of(source), of(target), prop)[0] else None


def _table_of(importer, spec: Dict[str, Any]) -> TargetTable:
    tables = importer.__dict__.setdefault("_target_tables", {})
    key = (spec.get("table"), spec.get("mapping"))
    if key not in tables:
        tables[key] = TargetTable(importer, spec)
    return tables[key]


def _match(spec: Dict[str, Any], row: Dict[str, Any]) -> Dict[str, str]:
    return {str(t): cell_text(row.get(c)) for t, c in (spec.get("match") or {}).items()
            if cell_text(row.get(c))}


def _named_nodes(importer, spec: Dict[str, Any], row: Dict[str, Any],
                 items: List[str]) -> List[Any]:
    table = _table_of(importer, spec)
    return [n for i in items for n in map(table.node_of, table.find(
        str(spec["target_column"]), i, _match(spec, row))) if n is not None]


def _link_rows(importer, col: str, spec: Dict[str, Any], row: Dict[str, Any], node) -> None:
    items = link_items(spec, row.get(col))
    if not items:
        return
    table = _table_of(importer, spec)
    report = importer.__dict__.setdefault("link_report", {}).setdefault(
        col, {"table": spec.get("table"), "linked": 0, "no_row": [], "no_node": [],
              "ambiguous": [], "error": table.error})
    match = _match(spec, row)
    for item in items:
        rows = table.find(str(spec["target_column"]), item, match)
        said = f"{node.name} → {item}"
        if not rows:
            report["no_row"].append(said)
            continue
        found = {n.node_id: n for n in map(table.node_of, rows) if n is not None}
        pairs = []
        for other in found.values():
            src, tgt = (other, node) if spec.get("reverse") else (node, other)
            edge = link_type(spec, src, tgt)
            if edge:
                pairs.append((src, tgt, edge))
        if len(pairs) != 1:
            report["ambiguous" if pairs else "no_node"].append(said)
            continue
        src, tgt, edge = pairs[0]
        _edge(importer.graph, f"{src.node_id}__{edge}__{tgt.node_id}",
              src.node_id, tgt.node_id, edge)
        report["linked"] += 1


# ── the study ────────────────────────────────────────────────────────────────

def study_of(graph):
    from ..nodes.study_node import StudyNode
    studies = [n for n in graph.nodes if isinstance(n, StudyNode)]
    return next((n for n in studies if (n.data or {}).get("hdto_role") == "study"),
                studies[0] if len(studies) == 1 else None)


def _link_study(importer, spec: Dict[str, Any], row: Dict[str, Any], node) -> None:
    graph = importer.graph
    study = importer.__dict__.get("_study")
    if study is None:
        study = study_of(graph)
        if study is None:
            from ..hdto import declare_hdto
            name = cell_text(row.get("sito"))
            declare_hdto(graph, study={"name": name, "study_kind": "stratigraphic_excavation"})
            study = study_of(graph)
            importer.warnings.append(
                f"The graph declared no study: «{name}» made, a stratigraphic excavation")
        importer._study = study
    src, tgt = (node, study) if spec.get("reverse") else (study, node)
    edge = link_type(spec, src, tgt)
    if edge is None:
        _count(importer, f"{spec.get('edge_type') or spec.get('cidoc')} does not go from a "
                         f"{type(src).__name__} to a {type(tgt).__name__}", node.name)
        return
    _edge(graph, f"{src.node_id}__{edge}__{tgt.node_id}", src.node_id, tgt.node_id, edge)


def report_lines(importer) -> List[str]:
    """What the import says at its end: the rows that made no record, the links."""
    out = [f"{n} rows: {what}" + (f" ({', '.join(some)}{'…' if n > len(some) else ''})"
                                  if some else "")
           for what, (n, some) in (importer.__dict__.get("record_skips") or {}).items()]
    for col, r in (importer.__dict__.get("link_report") or {}).items():
        if r["error"]:
            out.append(f"{col}: table {r['table']} not read ({r['error']})")
            continue
        parts = [f"{r['linked']} linked"]
        for key, words in (("no_row", f"name no row of {r['table']}"),
                           ("no_node", "name a row with no node in this graph that can be "
                                       "linked (import that table first)"),
                           ("ambiguous", "name more than one row, not linked")):
            if r[key]:
                parts.append(f"{len(r[key])} {words}: {', '.join(r[key][:5])}"
                             f"{'…' if len(r[key]) > 5 else ''}")
        out.append(f"{col} → {r['table']}: " + "; ".join(parts))
    return out


# ── the shape of the keys ────────────────────────────────────────────────────

def _check_link(where: str, spec: Any, errors: List[str]) -> None:
    from ..mappings.contract import _property_ok, known_edges
    if bool(spec.get("edge_type")) == bool(spec.get("cidoc")):
        errors.append(f"{where}: name edge_type or cidoc, one of the two")
    elif spec.get("edge_type") and str(spec["edge_type"]) not in known_edges():
        errors.append(f"{where}: edge_type {spec['edge_type']!r} is not an edge of the "
                      f"connections datamodel")
    elif spec.get("cidoc") and not _property_ok(str(spec["cidoc"])):
        errors.append(f"{where}: {spec['cidoc']!r} is not a property of the CIDOC registry")


def check(mapping: Dict[str, Any], columns: Dict[str, Any], errors: List[str],
          warnings: List[str], fmt: str = "sqlite") -> None:
    """The keys of this module on a whole mapping."""
    settings = settings_of(mapping)
    records = settings.get("reader") == READER
    if settings.get("reader") not in (None, READER):
        errors.append(f"table_settings.reader is {READER!r}, or absent (a table of units)")
    used = [f"column {n!r}: {k}" for n, c in columns.items() if isinstance(c, dict)
            for k in ("row_link", "is_own", "required", "property_element") if k in c]
    used += [k for k in ("place_chain", "study_link") if k in mapping]
    used += [f"table_settings.{k}" for k in ("record_id", "same_as", "site_column")
             if k in settings]
    if not records:
        if used:
            errors.append(f"{'; '.join(used)}: read only with table_settings.reader "
                          f"{READER!r}")
        return
    if fmt != "sqlite":
        errors.append("table_settings.reader 'records' reads a database table")
    known = set(columns) | set(mapping.get("excluded_columns") or {})
    for key in ("record_id", "same_as"):
        if key not in settings:
            continue
        for field, form in _FIELD.findall(str(settings[key])):
            if form and form not in FORMATS:
                errors.append(f"table_settings.{key}: {form!r} is not one of "
                              f"{', '.join(FORMATS)}")
            if field != "@name" and field not in known:
                errors.append(f"table_settings.{key}: {field!r} is not a column the mapping "
                              f"maps or excludes")
    if not settings.get("record_id") and not any(
            c.get("is_passthrough") for c in columns.values() if isinstance(c, dict)):
        errors.append("a record needs its identity: table_settings.record_id, or a column "
                      "is_passthrough")
    for col in mapping.get("place_chain") or ():
        if col not in columns:
            errors.append(f"place_chain: {col!r} is not a mapped column")
    if "study_link" in mapping:
        _check_link("study_link", mapping["study_link"], errors)
    is_property = id_column({"column_mappings": columns})[1].get("node_type") == "PropertyNode"
    for name, column in columns.items():
        if not isinstance(column, dict):
            continue
        where = f"column {name!r}"
        if "row_link" in column:
            spec = column["row_link"]
            if not isinstance(spec, dict) or not spec.get("table") or not spec.get("target_column"):
                errors.append(f"{where}: row_link is {{table, target_column, edge_type | "
                              f"cidoc, …}}")
                continue
            _check_link(f"{where}: row_link", spec, errors)
            for own in (spec.get("match") or {}).values():
                if own not in known:
                    errors.append(f"{where}: row_link.match reads {own!r}, a column the "
                                  f"mapping neither maps nor excludes")
        if "required" in column and column["required"] is not True and not (
                isinstance(column["required"], dict)
                and isinstance(column["required"].get("except"), list)):
            errors.append(f"{where}: required is true, or {{\"except\": [values]}}")
        if "is_own" in column and not column.get("is_linked_entity"):
            errors.append(f"{where}: is_own is of a linked entity")
        if (column.get("property_part") == "value" or "property_element" in column) \
                and not is_property:
            errors.append(f"{where}: property_part value and property_element are of a "
                          f"record that is itself a PropertyNode")
        if "property_element" in column and column["property_element"] not in ELEMENTS:
            errors.append(f"{where}: property_element is one of {', '.join(ELEMENTS)}")
