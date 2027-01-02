"""The way back of the tables that are not the units' (MICRO-PYA2, E.D. 29 Dec
2026): from the graph to the pyArchInit table a mapping with ``reader:
"records"`` reads, DERIVED from that same file as the units' is
(:mod:`s3dgraphy.unit_row`, MICRO-PYA1).

What goes back is what CHANGED. The table is read again into an empty graph by
the same importer, and every record is read back twice with the same function
(:meth:`RecordReader.row`): from that graph and from the one given. A column is
written when the two readings differ — so a graph nobody touched writes
nothing, whatever the format of its cells, and a column the mapping does not
read is never touched.

Never written, and said in the report:

* a value the graph no longer has (``cleared``): a graph imported with an older
  mapping lacks a column without anybody having emptied it. ``clear=True``
  writes the empty cell;
* a column of the graph that cannot be told in one cell (``unsaid``): two
  values where the table has one, a list whose rows say more than the graph;
* composed and stated columns (``compose``, ``constant``), as for the units.

Nodes of the record's class with no row are listed (``new``); a row is made only
for the ids ``insert`` names — a graph holds documents and places of many other
sources, and which of them are records of this table is a person's to say.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

from ..importer import table_records as tr
from ..mappings import compose, row_rules
from ..mappings.authoring import newer_grammar
from ..mappings.source_lists import Words, database_language
from ..terms import term_of
from ..editorial import is_model, is_revision


@dataclass
class TableReport:
    """What the way back of one table did (or, with ``dry_run``, would do)."""
    table: str
    rows: int = 0
    matched: int = 0
    absent: int = 0
    updated: int = 0
    inserted: int = 0
    changes: List[Dict[str, Any]] = field(default_factory=list)
    cleared: List[Dict[str, Any]] = field(default_factory=list)
    unsaid: List[Dict[str, Any]] = field(default_factory=list)
    new: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    dry_run: bool = False


class Several(Exception):
    """More than one value where the table has one cell."""


class RecordReader:
    """The columns of a record, read from the nodes and edges of a graph."""

    def __init__(self, graph, mapping: Dict[str, Any], importer) -> None:
        self.graph, self.mapping, self.importer = graph, mapping, importer
        self.words = Words()
        self.columns = tr.columns_of(mapping)
        self._out: Dict[str, List[Any]] = {}
        self._in: Dict[str, List[Any]] = {}
        for e in graph.edges:
            self._out.setdefault(e.edge_source, []).append(e)
            self._in.setdefault(e.edge_target, []).append(e)
        self._rows_of: Dict[Any, Dict[str, List[Dict[str, Any]]]] = {}

    def near(self, node, edge_type: str, reverse: bool = False) -> List[Any]:
        edges = (self._in if reverse else self._out).get(node.node_id, ())
        found = [self.graph.find_node_by_id(e.edge_source if reverse else e.edge_target)
                 for e in edges if e.edge_type == edge_type and not is_revision(e)]
        return [n for n in found if n is not None and not (edge_type == "has_author" and is_model(n))]

    @staticmethod
    def _one(values: List[Any]) -> Any:
        distinct = list(dict.fromkeys(tr.cell_text(v) for v in values))
        if len(distinct) > 1:
            raise Several(", ".join(distinct))
        return distinct[0] if distinct else None

    def _names(self, nodes: List[Any], separator: Optional[str]) -> Optional[str]:
        names = list(dict.fromkeys(n.name for n in nodes))
        return row_rules.write_items(names, as_list=False, separator=separator) \
            if separator and names else self._one(names)

    def properties(self, node, quale_name: str) -> List[Any]:
        from ..mappings.contract import known_property_names
        quale = known_property_names().get(quale_name.lower(), quale_name)
        found = [p for p in self.near(node, "has_property")
                 if quale in (getattr(p, "property_type", None), p.name)]
        exact = [p for p in found if p.node_id == f"{node.node_id}_{quale_name}"]
        return found if len(found) < 2 or not exact else exact + [
            p for p in found if p not in exact]

    def row(self, node, raw: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, str]]:
        """``(values, unsaid)`` of a record: ``raw`` is its row in the table (the
        cells that are lists are rewritten in place). A column with nothing in
        the graph is None."""
        out: Dict[str, Any] = {}
        unsaid: Dict[str, str] = {}
        for col, cfg in self.columns.items():
            if cfg.get("is_id") or cfg.get("is_passthrough") or cfg.get("is_relation") \
                    or cfg.get("source_column") or "constant" in cfg or compose.is_derived(cfg):
                continue
            try:
                for name, value in self._column(col, cfg, node, raw).items():
                    out[name] = value
            except Several as exc:
                unsaid[col] = str(exc)
        for em in self.mapping.get("epoch_mappings") or ():
            try:
                out.update(self._epoch(em, node))
            except Several as exc:
                unsaid[str(em.get("period_column"))] = str(exc)
        chain = self.mapping.get("place_chain") or ()
        if chain:
            out.update(self._chain(chain, node))
        return out, unsaid

    def _column(self, col: str, cfg: Dict[str, Any], node, raw) -> Dict[str, Any]:
        kind = cfg.get("node_type")
        if cfg.get("is_description"):
            return {col: getattr(node, "description", None) or None}
        if cfg.get("is_attribute"):
            return {col: getattr(node, str(cfg.get("property_name") or col), None)}
        if cfg.get("property_part") == "value":
            return {col: getattr(node, "value", None)}
        if cfg.get("property_element"):
            element = (getattr(node, "data", None) or {}).get(cfg["property_element"])
            if cfg["property_element"] == "concept":
                element = term_of(node, self.graph)
            # a cell that already says it, in its own word, stays as it is
            if tr.same_element(element, tr.element_value(self.importer, cfg, raw.get(col))):
                return {col: raw.get(col)}
            return {col: tr.element_word(cfg, element, self.words.lang)}
        if isinstance(cfg.get("row_link"), dict):
            return self._row_link(col, cfg["row_link"], node, raw)
        if cfg.get("cell_format") == "measures":
            return self._measures(col, cfg, node, raw)
        if row_rules.makes_property(cfg):
            return self._property(col, cfg, node, raw)
        if cfg.get("is_linked_entity"):
            return {col: self._names(self._entities(col, cfg, node), cfg.get("separator"))}
        if kind == "LocationNodeGroup" and col not in (self.mapping.get("place_chain") or ()):
            level = str(cfg.get("place_level") or col)
            return {col: self._names([p for p in self.near(node, "is_in_location") if (
                p.node_id.startswith(f"loc::{col}::")
                or (getattr(p, "attributes", None) or {}).get("level") == level)], None)}
        if kind == "AuthorNode":
            return self._author(col, cfg, node)
        if kind in row_rules.GROUP_EDGES and not cfg.get("act_kind"):
            return {col: self._names(self.near(node, row_rules.GROUP_EDGES[kind]),
                                     cfg.get("separator"))}
        return {}

    def _property(self, col, cfg, node, raw) -> Dict[str, Any]:
        props = self.properties(node, str(cfg["property_name"]))
        if cfg.get("cell_format") == "list":
            terms = [str(self.words.of(p, cfg, p.value, self.graph)) for p in props]
            cell = raw.get(col)
            had = row_rules.cell_items(cell)
            # a term the cell already says in its own language stays so
            terms = list(dict.fromkeys(next(
                (o for o in had if self.words.same(cfg, o, t)), t) for t in terms))
            if set(terms) == set(had):
                return {col: None if row_rules.is_empty(cell) else cell}
            rows = row_rules._literal(cell) or []
            if any(isinstance(r, (list, tuple)) and len(r) > 1 for r in rows):
                raise Several("the rows of the list say more than the graph: "
                              + ", ".join(terms))
            return {col: row_rules.write_items(terms, as_list=True) if terms else None}
        if not props:
            return {col: None}
        if len(props) > 1 and props[0].node_id != f"{node.node_id}_{cfg['property_name']}":
            raise Several(", ".join(str(p.value) for p in props))
        prop = props[0]
        if cfg.get("range_limit"):
            from ..value_range import range_of
            return {col: (range_of(prop) or {}).get(cfg["range_limit"])}
        if cfg.get("property_part") == "description":
            text = getattr(prop, "description", "") or ""
            return {col: None if text == str(prop.value) else text}
        word = self.words.of(prop, cfg, prop.value, self.graph)
        return {col: raw[col] if self.words.same(cfg, raw.get(col), word) else word}

    def _measures(self, col, cfg, node, raw) -> Dict[str, Any]:
        """The cell with the numbers of the graph: a measure keeps its row."""
        cell = raw.get(col)
        if row_rules.is_empty(cell):
            return {col: None}
        rows = row_rules._literal(cell)
        at, seen, touched = cfg["measures"]["value"], {}, False
        for item, quale, value, _unit in tr.measure_rows(cfg, cell):
            if not quale:
                continue
            seen[quale] = seen.get(quale, 0) + 1
            suffix = quale if seen[quale] == 1 else f"{quale}_{seen[quale]}"
            prop = self.graph.find_node_by_id(f"{node.node_id}_{suffix}")
            if prop is not None and tr.cell_text(prop.value) != value:
                for one in rows:
                    if one == item:
                        one[at], touched = tr.cell_text(prop.value), True
                        break
        return {col: str(rows) if touched else cell}

    def _entities(self, col, cfg, node) -> List[Any]:
        parents = [node]
        if cfg.get("link_from"):
            parents = self._entities(cfg["link_from"], self.columns[cfg["link_from"]], node)
        cls, type_name = self.importer._linked_entity_class(cfg)
        found = []
        for parent in parents:
            edge = self.importer._linked_entity_edge(col, cfg, parent, type_name)
            found += [n for n in self.near(parent, edge, bool(cfg.get("link_reverse")))
                      if type(n) is cls and (getattr(cls, "__name__", "") != "CidocEntityNode"
                                             or n.node_type == type_name)]
        return found

    def _author(self, col, cfg, node) -> Dict[str, Any]:
        kind = cfg.get("act_kind")
        if not kind:
            return {col: self._names(self.near(node, "has_author"), None)}
        acts = [a for a in self.near(node, "is_in_activity")
                if (getattr(a, "data", None) or {}).get("act_kind") == kind]
        out = {col: self._names([p for a in acts for p in self.near(a, "has_author")], None)}
        if cfg.get("act_date_column"):
            out[cfg["act_date_column"]] = self._one(
                [a.data["act_start"] for a in acts if a.data.get("act_start")])
        return out

    def _epoch(self, em, node) -> Dict[str, Any]:
        from ..unit_row import epoch_key
        keys = list(dict.fromkeys(epoch_key(e) for e in self.near(
            node, em.get("edge_type", "has_first_epoch"))))
        keys = [k for k in keys if k[0] is not None]
        if len(keys) > 1:
            raise Several(", ".join("/".join(map(str, k)) for k in keys))
        period, phase = keys[0] if keys else (None, None)
        return {em["period_column"]: period, em["phase_column"]: phase}

    def _chain(self, chain, node) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        levels = {str(self.columns[c].get("place_level") or c): c for c in chain}
        at, seen = [node], set()
        while at:
            here = at.pop()
            for place in self.near(here, "is_in_location"):
                level = (getattr(place, "attributes", None) or {}).get("level")
                if place.node_id not in seen and level in levels:
                    seen.add(place.node_id)
                    out[levels[level]] = place.name
                    at.append(place)
        return out

    def _row_link(self, col, spec, node, raw) -> Dict[str, Any]:
        """The cell that names the rows of the nodes the record is linked to:
        the cell as it is while it names them, with the columns that place them
        (``match``) when they moved. Nothing linked says nothing: the other
        table may not be in the graph."""
        edge = spec.get("edge_type")
        if not edge:
            from ..cidoc_entities import canonical_property
            edge = canonical_property(spec.get("cidoc"))
        linked = {n.node_id for n in self.near(node, edge, bool(spec.get("reverse")))}
        index = self._target_index(spec)
        site = tr.site_column(self.mapping)
        here = {theirs: tr.cell_text(raw.get(ours)) for theirs, ours in
                (spec.get("match") or {}).items() if ours == site}
        rows = [r for i in linked for r in index.get(i, ())
                if all(tr.cell_text(r.get(c)) == v or not v for c, v in here.items())]
        if not rows:
            return {}
        target, match = str(spec["target_column"]), spec.get("match") or {}
        named = list(dict.fromkeys(tr.cell_text(r.get(target)) for r in rows))
        cell = raw.get(col)
        out: Dict[str, Any] = {}
        items = tr.link_items(spec, cell)
        if set(named) <= set(items) and (len(named) == len(items) or spec.get("range")):
            out[col] = cell
        elif len(named) == 1 or spec.get("separator"):
            out[col] = f"{spec.get('separator') or ''} ".join(
                [i for i in items if i in named] + [n for n in named if n not in items])
        else:
            raise Several(", ".join(named))
        for theirs, ours in match.items():
            if ours == site:
                continue
            values = {tr.cell_text(r.get(theirs)) for r in rows}
            if len(values) == 1 and tr.cell_text(raw.get(ours)):
                out[ours] = values.pop()
        return out

    def _target_index(self, spec) -> Dict[str, List[Dict[str, Any]]]:
        key = (spec.get("table"), spec.get("mapping"))
        if key not in self._rows_of:
            graph, self.importer.graph = self.importer.graph, self.graph
            try:
                table = tr.TargetTable(self.importer, spec)
                pairs = [(table.node_of(r), r) for r in table.rows]
            finally:
                self.importer.graph = graph
            index: Dict[str, List[Dict[str, Any]]] = {}
            for node, row in pairs:
                if node is not None:
                    index.setdefault(node.node_id, []).append(row)
            self._rows_of[key] = index
        return self._rows_of[key]


def _same(value: Any, old: Any, cell: Any) -> bool:
    """Whether two readings of a cell say one thing: as text, or as numbers
    where the cell holds a number («99» and 99.0; not «01» and «1» in a text)."""
    if tr.cell_text(value) == tr.cell_text(old):
        return True
    if not isinstance(cell, (int, float)) or row_rules.is_empty(value) or row_rules.is_empty(old):
        return False
    return row_rules.number_or_text(value) == row_rules.number_or_text(old)


def _typed(value: Any, like: Any) -> Any:
    """A value as the column holds the others: a number where the cell was one."""
    if isinstance(like, (int, float)) and not isinstance(like, bool):
        number = row_rules.number_or_text(value)
        if isinstance(number, float) and isinstance(like, int) and number.is_integer():
            return int(number)
        return number
    return tr.cell_text(value)


class TableIngestor:
    """Writes to a pyArchInit table what a graph says of its records.

    ``mapping`` is the file (a dict) or the name of a registered one."""

    def __init__(self, mapping: Any) -> None:
        from ..mappings.authoring import normalize_mapping
        if isinstance(mapping, str):
            from ..mappings.registry import mapping_registry
            name, mapping = mapping, mapping_registry.load_mapping(mapping, "pyarchinit")
            if mapping is None:
                raise ValueError(f"no registered mapping {name!r}")
        self.mapping = normalize_mapping(mapping)
        if not tr.is_records(self.mapping):
            raise ValueError("a mapping of a table of records (table_settings.reader "
                             "'records'); the table of the units goes back by GraphIngestor")

    def _read_again(self, handle, site: Optional[str]):
        """The table read into an empty graph by its own importer."""
        from ..graph import Graph
        from ..importer.pyarchinit_importer import PyArchInitImporter
        url = str(handle.conn_str)
        importer = PyArchInitImporter(
            connection_url=url, mapping_name="pyarchinit_us_mapping",
            filters={tr.site_column(self.mapping): site} if site and tr.site_column(
                self.mapping) in tr.columns_of(self.mapping) else None)
        importer.mapping = self.mapping
        importer.graph = Graph(graph_id="table_as_it_is")
        importer._use_existing_graph = False
        importer._links_may_miss = True            # the other tables are not read here
        importer._connect = handle.engine.raw_connection
        conn = importer._connect()
        try:
            cursor = conn.cursor()
            cursor.execute(*importer._build_select_query(importer._get_table_name()))
            names = [d[0] for d in cursor.description]
            rows = [dict(zip(names, r)) for r in cursor.fetchall()]
        finally:
            conn.close()
        pairs = []
        for row in rows:
            node = importer.process_row(dict(row))
            if node is not None:
                pairs.append((row, node))
        return importer, rows, pairs

    def _in_graph(self, graph, node, row: Dict[str, Any]):
        found = graph.find_node_by_id(node.node_id) or tr.grouped_as(graph, node.node_id)
        same_as = tr.settings_of(self.mapping).get("same_as")
        if found is None and same_as:
            found = graph.find_node_by_id(tr.fill_template(str(same_as), row, node.name))
        return found

    def update(self, graph, db: Any, *, site: Optional[str] = None, dry_run: bool = False,
               clear: bool = False, insert: Iterable[str] = (),
               language: Optional[str] = None) -> TableReport:
        """Write what changed. ``db`` is what the sync takes (a path as
        ``sqlite:///…``, an engine, pyArchInit's db manager); ``site`` limits it
        to the rows of one site. ``language`` is the one the database is written
        in: a value tied to a concept of its list goes back as the word of that
        language (not given: the language of the database's thesaurus, when it
        has one only; else the word of the graph)."""
        from sqlalchemy import inspect, text
        from ._db_handle import _resolve_db_handle
        handle = _resolve_db_handle(db)
        table = str(tr.settings_of(self.mapping)["table_name"])
        report = TableReport(table=table, dry_run=dry_run)
        newer = newer_grammar(self.mapping)
        if newer:
            report.warnings.append(newer)
        if language is None:
            with handle.engine.connect() as conn:
                language = database_language(conn)
        key = (inspect(handle.engine).get_pk_constraint(table) or {}).get(
            "constrained_columns") or []
        if len(key) != 1:
            # a table a migration made again has lost its key: its first column,
            # when it tells every row from the others
            key = [c["name"] for c in inspect(handle.engine).get_columns(table)][:1]
            with handle.engine.connect() as conn:
                every, distinct = conn.execute(text(
                    f"SELECT COUNT(*), COUNT(DISTINCT {key[0]}) FROM {table}")).fetchone()
            if every != distinct:
                report.errors.append(f"{table}: no column tells a row from the others, "
                                     f"nothing written")
                return report
        importer, rows, pairs = self._read_again(handle, site)
        report.rows = len(rows)
        was = RecordReader(importer.graph, self.mapping, importer)
        now = RecordReader(graph, self.mapping, importer)
        now.words = Words(language)
        columns = set(rows[0]) if rows else {
            c["name"] for c in inspect(handle.engine).get_columns(table)}
        matched, writes = set(), []
        for row, node in pairs:
            here = self._in_graph(graph, node, row)
            if here is None:
                report.absent += 1
                continue
            report.matched += 1
            matched.add(here.node_id)
            before, _ = was.row(node, row)
            after, unsaid = now.row(here, row)
            for col, why in unsaid.items():
                report.unsaid.append({"record": here.name, "column": col, "why": why})
            change = {}
            for col, value in after.items():
                # a link reads from the row itself what the table says today
                old = row.get(col) if col not in before else before[col]
                if col not in columns or _same(value, old, row.get(col)):
                    continue
                if col in unsaid:
                    continue
                entry = {"record": here.name, "column": col, "was": row.get(col), "is": value}
                if row_rules.is_empty(value):
                    report.cleared.append(entry)
                    if clear:
                        change[col] = None
                    continue
                report.changes.append(entry)
                change[col] = _typed(value, row.get(col))
            if change:
                writes.append((row[key[0]], change))
        cfg = tr.id_column(self.mapping)[1]
        cls, cidoc_class = tr.record_class(cfg)
        for node in graph.nodes:
            if type(node) is cls and node.node_id not in matched and (
                    not cidoc_class or node.node_type == cidoc_class) and (
                    cls.__name__ != "PropertyNode"
                    or node.property_type == cfg.get("property_name")) and (
                    not cfg.get("place_level")
                    or node.attributes.get("level") == cfg["place_level"]):
                report.new.append(node.node_id)
        inserts = self._new_rows(graph, now, report, columns, site, list(insert)) \
            if insert else []
        report.updated, report.inserted = len(writes), len(inserts)
        if dry_run or not (writes or inserts):
            return report
        with handle.engine.begin() as conn:        # all of it, or nothing
            for uid, change in writes:
                conn.execute(text(f"UPDATE {table} SET "
                                  + ", ".join(f"{c} = :{c}" for c in change)
                                  + f" WHERE {key[0]} = :__key"), {**change, "__key": uid})
            for row in inserts:
                conn.execute(text(f"INSERT INTO {table} ({', '.join(row)}) VALUES ("
                                  + ", ".join(f":{c}" for c in row) + ")"), row)
        return report

    def _new_rows(self, graph, reader: RecordReader, report: TableReport, columns,
                  site: Optional[str], wanted: List[str]) -> List[Dict[str, Any]]:
        id_col, _cfg = tr.id_column(self.mapping)
        if not site:
            report.errors.append("new nodes are inserted in a site: name it (site=)")
            return []
        out = []
        for uid in wanted:
            if uid not in report.new:
                report.errors.append(f"{uid}: not a record of {report.table} without a row")
                continue
            node = graph.find_node_by_id(uid)
            values, _unsaid = reader.row(node, {})
            row = {c: tr.cell_text(v) for c, v in values.items()
                   if c in columns and not row_rules.is_empty(v)}
            row[id_col] = getattr(node, "name", "")
            row[tr.site_column(self.mapping)] = site
            if reader.importer._resolve_node_name(dict(row), id_col) != node.name:
                report.errors.append(f"«{node.name}»: the name of a record is composed of "
                                     f"more columns, no row made")
                continue
            for col, cfg in tr.columns_of(self.mapping).items():
                if cfg.get("is_passthrough") and col in columns:
                    row[col] = uid
            out.append(row)
        return out
