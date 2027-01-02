# s3Dgraphy/importer/base_importer.py

from abc import ABC, abstractmethod
import json
import os
import logging
import re as _re
from typing import Dict, Any, Optional
from ..graph import Graph
from ..nodes.base_node import Node
from ..nodes.property_node import PropertyNode
from ..edges import Edge
from ..utils.utils import apply_legacy_kind, get_stratigraphic_node_class
from typing import Dict, Any, Optional
from ..value_range import drop_range

# Configurazione logging opzionale per debug
logger = logging.getLogger(__name__)

#: `scheme://user:password@` — also after `os.path.abspath`, which folds the
#: two slashes of a DSN into one (`/cwd/postgresql:/user:password@host/db`)
_DSN_PASSWORD = _re.compile(r"([A-Za-z][A-Za-z0-9+.\-]*:/{1,2}[^:/@\s]*:)[^@\s]*(@)")


def redact_dsn(text) -> str:
    """`text` with the password of any DSN in it replaced by ``***``.

    ``postgresql://enzo:secret@db.example/site`` →
    ``postgresql://enzo:***@db.example/site``: the user, the host and the
    database stay readable, which is what a log is for (#27: the DSN reached
    the DEBUG log whole, password included).
    """
    return _DSN_PASSWORD.sub(r"\1***\2", str(text))


#: The four directed physical relations plus the two symmetric ones — the SEED
#: of the set below, and the only part still written by hand. Their reverses and
#: their older spellings are not listed: the datamodel declares them (`reverse`,
#: `spelling_of`) and repeating them here is how the two lists come to disagree.
#:
#: The symmetric pair is seeded in its CANONICAL spelling, `bonded_to` / `equals`.
#: The older spellings `is_bonded_to` / `is_physically_equal_to` — the same
#: relations, one `em.ttl` property per pair — come in through `spelling_of`, so
#: a mapping naming either spelling turns that column into an edge and never into
#: a property. Until 2026-09-27 only the older spelling was seeded, and a mapping
#: naming the canonical one without `is_relation` lost the relation to a
#: PropertyNode (measured, report 2026-10-18-MICRO-i-nomi-dei-legami-fisici);
#: no mapping on disk names the canonical pair, so none changes behaviour.
_STRATIGRAPHIC_SEED = (
    "overlies", "cuts", "fills", "abuts",
    "bonded_to", "equals",
)


def _stratigraphic_edge_types() -> frozenset:
    """The seed CLOSED under the datamodel's `reverse` and `spelling_of` — the
    truth table is the datamodel, never a second dictionary of inverses or of
    aliases in this repo.

    Falls back to the historical literal if the datamodel cannot be read, because
    an importer that suddenly stopped recognising `is_overlain_by` would fail by
    making properties out of relations, which looks like a mapping mistake.
    """
    names = set(_STRATIGRAPHIC_SEED)
    try:
        from ..edges.connections_loader import get_connections_datamodel

        datamodel = get_connections_datamodel()
        for name in _STRATIGRAPHIC_SEED:
            reverse = datamodel.get_reverse_name(name)
            if reverse:
                names.add(reverse)
            names.update(datamodel.spellings(name))
    except Exception:                                  # noqa: BLE001
        names.update({"is_overlain_by", "is_cut_by", "is_filled_by",
                      "is_abutted_by", "is_bonded_to",
                      "is_physically_equal_to"})
    return frozenset(names)


#: The edges whose target column is ALREADY an edge and must not also become a
#: PropertyNode. Twelve stratigraphic relations (ten until 2026-09-27, when the
#: canonical spelling of the two symmetric bonds joined the seed), and the list lived twice
#: inside this file (once in `_process_properties`, once in
#: `_process_stratigraphic_relations`) plus a mirrored copy in
#: `mappings/authoring.py`. One name, imported by all three: two copies of a rule
#: are two rules waiting to disagree — and since REV1 (2026-09-19) the reverse
#: half is not written down at all, it is derived.
STRATIGRAPHIC_EDGE_TYPES = _stratigraphic_edge_types()


def _canonical_relation(source_id: str, target_id: str, edge_type: str):
    """One relation, brought to the direction the datamodel calls canonical.

    Returns `(source_id, target_id, edge_type, is_symmetric)`.

    A US card records the same physical fact from both sides — row 1 says
    "copre 2", row 2 says "coperto da 1" — and until now that made TWO edges for
    one fact, `1 -overlies-> 2` and `2 -is_overlain_by-> 1`. Swapping the ends of
    the reverse makes the second edge BE the first, and the deterministic
    `{source}_{type}_{target}` id collapses them without a dedup pass.

    A symmetric relation (`reverse: null` in the datamodel — `bonded_to`,
    `equals`, `has_same_time`, …) is NOT swapped: there is no canonical direction
    to bring it to, so the pair is deduplicated unordered instead, by the caller.
    An older spelling of one (`is_bonded_to`, `spelling_of: bonded_to`) comes
    back under its canonical name, the ends as they were.

    An unknown edge type is returned untouched: this function canonicalises, it
    does not validate — `Graph.add_edge` is still the one that refuses.
    """
    try:
        from ..edges.connections_loader import get_connections_datamodel

        entry = get_connections_datamodel().get_edge_definition(edge_type)
    except Exception:                                  # noqa: BLE001
        entry = None
    if not entry:
        return source_id, target_id, edge_type, False
    if entry.get("is_symmetric"):
        # an older spelling (`spelling_of`) is the same relation: stored under
        # the canonical name, ends unchanged — there is no direction to swap
        return (source_id, target_id,
                str(entry.get("spelling_of") or edge_type), True)
    if entry.get("is_canonical"):
        return source_id, target_id, edge_type, False
    canonical = str(entry.get("canonical_name") or edge_type)
    return target_id, source_id, canonical, False


def _as_integer_text(value) -> str:
    """`"2.0"` → `"2"`, anything else unchanged.

    A spreadsheet's id is a NUMBER to pandas the moment one cell in the column is
    blank, and "2.0" is not what anybody wrote in it.
    """
    text = str(value).strip()
    if text.endswith(".0") and text[:-2].lstrip("-").isdigit():
        return text[:-2]
    return text


def _isna(value) -> bool:
    """Is this a missing value? — WITHOUT requiring pandas.

    The two row-cleaning helpers below used `pd.isna`, and that made the whole
    mapping layer depend on pandas even for sources that have nothing to do with
    a dataframe. Measured: applying an **XML** mapping through the em-bridge
    failed with `No module named 'pandas'` on every record — and the bridge
    sidecar excludes pandas ON PURPOSE (it is a 12 MB dependency for the xlsx
    path alone, see EMStudio's `build-bridge.sh`). So an XML import was
    impossible in exactly the build meant to run it.

    pandas is still used when it is THERE, because it knows about `NaT`, masked
    values and numpy scalars, and a hand-rolled check would quietly disagree with
    it on a dataframe. Absent, the float-NaN identity (`x != x`) is the whole of
    what a non-dataframe source can produce.
    """
    try:
        import pandas as pd                        # noqa: PLC0415 — optional
    except ImportError:
        return value != value if isinstance(value, float) else False
    try:
        result = pd.isna(value)
    except (TypeError, ValueError):
        return False
    # pd.isna on a list/array answers elementwise; a row value that is a
    # sequence is not "missing", and `bool(array)` would raise
    return bool(result) if isinstance(result, bool) or getattr(
        result, "ndim", 0) == 0 else False


#: MICRO-PT55 · what a node class REQUIRES beyond its name when it is born as a
#: LINKED ENTITY — a value named in a source, with nothing else known. A place
#: a partner's record names is a toponym (its external, administrative
#: identity: LocationNodeGroup.VALID_KINDS); a period has no dates yet (None).
#: Any other required argument is None.
LINKED_ENTITY_REQUIRED: Dict[str, Dict[str, Any]] = {
    "LocationNodeGroup": {"kind": "toponym"},
    "EpochNode": {"start_time": None, "end_time": None},
}


def _required_kwargs(node_class, given_names) -> Dict[str, Any]:
    """The required arguments of ``node_class`` beyond ``given_names``, filled
    from :data:`LINKED_ENTITY_REQUIRED` (None when it says nothing) — for a
    node born from a value of a source with nothing else known."""
    import inspect
    try:
        params = inspect.signature(node_class.__init__).parameters
    except (TypeError, ValueError):
        return {}
    given = LINKED_ENTITY_REQUIRED.get(getattr(node_class, '__name__', ''), {})
    out: Dict[str, Any] = {}
    for pname, param in params.items():
        if pname == "self" or pname in given_names:
            continue
        if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
            continue
        if param.default is param.empty:
            out[pname] = given.get(pname)
    return out


#: MICRO-PT72 · the quale a record's KEY is written as: another label of the
#: element in a source (P1_is_identified_by), no field in data.
KEY_QUALE = "alternative_label"


def _declared_quale(cfg: Dict[str, Any]) -> Optional[str]:
    """The quale id a column's ``property_name`` names, or None (MICRO-PT65)."""
    name = (cfg or {}).get('property_name')
    if not name:
        return None
    try:
        from ..mappings.contract import known_property_names
        return known_property_names().get(str(name).strip().lower())
    except Exception:                                # noqa: BLE001 — no qualia file: the old way
        return None


def _cidoc_class_of(cfg: Dict[str, Any]) -> Optional[str]:
    """The CIDOC class a column names (``cidoc``), in its compact name — the
    class a CidocEntityNode is born with (MICRO-PT65). None when the column
    names no class of the registry: MICRO «cidoc senza tipo EM» (E.D. 24 Dec
    2026) closes the old fallback to E1, a node that carried nothing — the
    importer refuses such a column (the mapping contract and validate_mapping
    refuse it before an import gets here)."""
    from ..nodes.cidoc_entity_node import canonical_class
    return canonical_class(cfg.get('cidoc_resolved_from') or cfg.get('cidoc'))


def linked_entity_class(cfg: Dict[str, Any]):
    """The class a linked entity is born with, and the name the datamodel gives
    its type (what ``allowed_connections`` is written in) — for a CIDOC entity,
    its CIDOC class (MICRO-PT65). The import and the way back read it here."""
    from ..nodes.base_node import Node as _Node
    node_type = cfg.get('node_type')
    if not node_type or cfg.get('cidoc_direct'):
        from ..nodes.cidoc_entity_node import CidocEntityNode
        cls = _cidoc_class_of(cfg)
        if cls is None:                  # MICRO «cidoc senza tipo EM»: no E1
            return None, None
        return CidocEntityNode, cls
    cls = next((c for c in _Node.node_type_map.values()
                if getattr(c, '__name__', None) == node_type), None)
    if cls is None:
        cls = get_stratigraphic_node_class(node_type)
    return cls, str(node_type)


def linked_entity_edge(cfg: Dict[str, Any], record_node: Node, entity_type: str):
    """``(edge, why)``: the edge from the record to its linked entity — the one
    named, when the datamodel allows it between the two types, else its CIDOC
    property, else ``generic_connection``, and then ``why`` says it."""
    # the CLASS name: what the registry and allowed_connections are keyed by
    # (a node's own node_type may be a short tag, «heritage_entity»)
    record_type = type(record_node).__name__
    wanted = cfg.get('link_edge_type')
    # a CIDOC entity is a CidocEntityNode for the EM datamodel (generic
    # edges only); its class answers for the CIDOC relation below
    from ..nodes.cidoc_entity_node import is_cidoc_class_type
    em_entity_type = "CidocEntityNode" if is_cidoc_class_type(entity_type) else entity_type
    record_cidoc = record_node.node_type
    if cfg.get('link_reverse'):
        # MICRO-PT72 · the edge goes from the entity to the record
        record_type, em_entity_type = em_entity_type, record_type
        record_cidoc, entity_type = entity_type, record_node.node_type
    try:
        from ..mappings.authoring import allowed_edges, cidoc_index
        legal = {e["edge_type"] for e in allowed_edges(record_type, em_entity_type)}
        if not wanted and cfg.get('link_cidoc'):
            props = cidoc_index()["properties"].get(str(cfg['link_cidoc']).strip()) or []
            # the first EM edge of that property the datamodel allows here
            wanted = next((p["edge_type"] for p in props if p["edge_type"] in legal),
                          props[0]["edge_type"] if props else None)
    except Exception:                          # noqa: BLE001 — no datamodel: say so below
        legal = set()
    if wanted and wanted in legal:
        return wanted, None
    # MICRO-PT65 · no EM edge: the CIDOC property itself, as a CIDOC
    # relation, when the registry's domain and range allow it
    from ..cidoc_entities import canonical_property, relation_verdict
    prop = canonical_property(cfg.get('link_cidoc'))
    ok, why = (relation_verdict(record_cidoc, entity_type, prop)
               if prop else (False, "no CIDOC property named"))
    if ok:
        return prop, None
    said = cfg.get('link_cidoc') or wanted or "no property"
    return "generic_connection", (
        f"{said} has no EM edge the datamodel allows "
        f"from {record_type} to {entity_type}, and no CIDOC relation ({why}) "
        f"— linked by generic_connection")


def _require_record_class(cfg: Dict[str, Any], column: str) -> str:
    """The class of a record born a CIDOC entity, or ValueError in prose."""
    cls = _cidoc_class_of(cfg)
    if cls is None:
        raise ValueError(
            f"column {column!r}: the id is a CIDOC entity with no class of the "
            f"registry ({cfg.get('cidoc')!r}) — no node is made without its class; "
            f"name it with cidoc in the mapping file")
    return cls


class BaseImporter(ABC):
    """
    Abstract base class for all importers.
    Supports both mapped and automatic property creation modes.
    """
    def __init__(self, filepath: str, mapping_name: str = None, id_column: str = None,
                overwrite: bool = False, filters: Optional[Dict[str, Any]] = None,
                graph: Optional[Graph] = None):
        """
        Initialize the importer.

        Args:
            filepath: Path to the file to import
            mapping_name: Name of the mapping configuration to use
            id_column: Name of the ID column when not using mapping
            overwrite: If True, overwrites existing property values
            filters: Optional dict of {column_name: value} pairs used to
                restrict the imported rows. Filters are combined with AND
                semantics. Only columns marked ``is_filter: true`` in the
                mapping JSON are expected to appear here, but the base class
                does not enforce that — subclass implementations decide how
                to apply each filter (SQL WHERE, pandas mask, etc.).
                A value of ``None`` or an empty dict disables filtering.
            mode: Either "3DGIS" or "EM_ADVANCED"
        """
        if mapping_name is None and id_column is None:
            raise ValueError("Either mapping_name or id_column must be provided")
        
        # ✅ FIX: Converti percorso relativo in assoluto
        import os
        try:
            # Se siamo in Blender, usa bpy.path.abspath
            import bpy
            self.filepath = bpy.path.abspath(filepath)
            logger.debug("Converted filepath using bpy.path.abspath: %s -> %s",
                         redact_dsn(filepath), redact_dsn(self.filepath))
        except ImportError:
            # Se non siamo in Blender, usa os.path.abspath standard
            self.filepath = os.path.abspath(filepath)
            logger.debug("Converted filepath using os.path.abspath: %s -> %s",
                         redact_dsn(filepath), redact_dsn(self.filepath))
        
        # Verifica che il file esista
        #if not os.path.exists(self.filepath):
        #    raise FileNotFoundError(f"File not found: {self.filepath} (original path: {filepath})")
            
        self.id_column = id_column
        self.mapping = self._load_mapping(mapping_name) if mapping_name else None
        self.overwrite = overwrite

        # Optional row-level filters (column -> value). AND semantics.
        # Subclasses apply these in their parse() implementation.
        self.filters = dict(filters) if filters else {}

        # ✅ AGGIUNTA: Cache l'ID column una sola volta
        self._cached_id_column = None

        # BUGFIX-XLSXIMPORTER (2026-08-06): initialize self.graph HERE, exactly as
        # import_graphml.py:134 — accept an existing graph (import INTO it) or make
        # a new one. `parse()` uses self.graph.add_node/add_edge/find_node_by_id,
        # but this was left commented ("initialized by the child class") and the
        # XLSX importer never did, so parse() raised `no attribute 'graph'`.
        self.graph = graph if graph is not None else Graph(graph_id="imported_graph")
        #: the edges the graph had before this import: the origin of the
        #: relative chronology is written only on what the import adds
        self._edges_before = {e.edge_id for e in self.graph.edges}
        self.warnings = []
        from ..mappings.authoring import newer_grammar
        newer = newer_grammar(self.mapping)
        if newer:                      # MICRO-PYA5: said, and the rest is read
            self.warnings.append(newer)
        #: The key values of the rows that matched NO node in the host graph,
        #: in the order they were read, each once.
        #:
        #: Only enrich-only mode fills it (`_use_existing_graph`), because only
        #: there is a row allowed to find nothing: everywhere else an unknown key
        #: CREATES its node, and "unmatched" would name every row of the file.
        #:
        #: It exists because the alternative was measured and is the worse one: a
        #: graph attached to a spreadsheet whose key column has a typo used to
        #: gain a unit nobody excavated, in silence. A list the caller can show is
        #: how "US 99999 is not in this graph" reaches the person who typed it.
        self.unmatched: list = []

    def _load_mapping(self, mapping_name: str) -> Dict[str, Any]:
        """Load the JSON mapping file using the mapping registry."""
        if mapping_name is None:
            return None
            
        logger.debug(f"Loading mapping: {mapping_name}")
        
        # Import registry
        from ..mappings import mapping_registry
        
        # Try different mapping types in order
        # (AUX-COMPLETE 2026-08-06: source_list added — bibliographic sources → Documents)
        mapping_types = ['pyarchinit', 'emdb', 'generic', 'source_list']
        
        for mapping_type in mapping_types:
            logger.debug(f"Trying mapping type: {mapping_type}")
            mapping = mapping_registry.load_mapping(mapping_name, mapping_type)
            if mapping:
                logger.debug(f"Mapping loaded successfully from {mapping_type}")
                logger.debug(f"Keys in mapping: {list(mapping.keys())}")
                logger.debug(f"Column mappings: {list(mapping.get('column_mappings', {}).keys())}")
                # MICRO-PT85 · grammar 1.8: the other arrivals of a column
                # (`also`) as entries of their own, read from that column
                from ..mappings.authoring import expand_mapping_also
                return expand_mapping_also(mapping)
        
        raise FileNotFoundError(f"Mapping file {mapping_name} not found in any registered directories")

    @abstractmethod
    def parse(self) -> Graph:
        """Parse the input file and create nodes/edges in the graph."""
        pass

    def _get_id_column(self):
        """Get ID column from mapping or use provided id_column."""
        
        # ✅ AGGIUNTA: Usa cache per evitare ripetizioni
        if self._cached_id_column is not None:
            return self._cached_id_column
            
        logger.debug("Getting ID column")
        logger.debug(f"Mapping present: {self.mapping is not None}")
        
        if self.mapping:
            # 🔄 Nuovo formato: cerca in column_mappings per is_id: true
            for col_name, col_config in self.mapping.get('column_mappings', {}).items():
                if col_config.get('is_id', False):
                    logger.debug(f"Found ID column: {col_name}")
                    self._cached_id_column = col_name
                    return col_name
                    
        logger.debug(f"Using provided id_column: {self.id_column}")
        
        # ✅ AGGIUNTA: Salva in cache anche l'id_column fornito
        self._cached_id_column = self.id_column
        return self.id_column

    def _get_description_column(self) -> Optional[str]:
        """Get description column from mapping if available."""
        if self.mapping:
            # 🔄 Nuovo formato: cerca in column_mappings per is_description: true
            for col_name, col_config in self.mapping.get('column_mappings', {}).items():
                if col_config.get('is_description', False):
                    logger.debug(f"Found description column: {col_name}")
                    return col_name
        return None

    # ------------------------------------------------------------------
    # Filter discovery API (1.6)
    # ------------------------------------------------------------------
    def get_filter_columns(self) -> list:
        """Return column specs flagged as filter candidates in the mapping.

        A column is a filter candidate when its entry in ``column_mappings``
        contains ``"is_filter": true``. The returned list lets a consumer
        application (CLI, GUI, web form, etc.) discover at import time which
        columns should be exposed as user-selectable filters.

        Each entry is a shallow copy of the mapping's column spec with a
        ``"column"`` key added that holds the original column name. The
        spec dict is returned verbatim so callers can read whichever fields
        they care about (``display_name``, ``filter_required``, ``node_type``,
        ``description``, ...).

        Returns:
            list of dict, one per filter-candidate column. Empty list when
            no mapping is loaded or no column is marked as filter.
        """
        result = []
        if not self.mapping:
            return result
        for col_name, col_config in self.mapping.get('column_mappings', {}).items():
            if not col_config.get('is_filter', False):
                continue
            entry = dict(col_config)
            entry['column'] = col_name
            # Surface defaults explicitly so consumers don't have to .get()
            entry.setdefault('filter_required', False)
            entry.setdefault('display_name', col_name)
            result.append(entry)
        return result

    def get_distinct_values(self, column: str) -> list:
        """Return sorted distinct values for a column in the source data.

        Used by consumer applications to populate filter dropdowns
        ("show me the list of sites available in this database, so the user
        can pick one before import"). The implementation is format-specific
        (SQLite ``SELECT DISTINCT``, pandas ``Series.unique``, ...) and must
        be provided by subclasses.

        Args:
            column: Name of the column whose distinct values to enumerate.

        Returns:
            Sorted list of distinct non-null values. Type depends on the
            backing format (strings for SQLite TEXT columns, native python
            scalars for pandas, ...).

        Raises:
            NotImplementedError: Always, in the base class. Subclasses must
                override.
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} must implement get_distinct_values()"
        )

    def _validate_filter_column(self, column: str) -> None:
        """Validate that ``column`` is a known mapping column.

        Defends against caller-supplied column names being interpolated into
        a SQL query string. The check is conservative: the column must
        appear as a key in ``column_mappings``. Raises ValueError if not.

        Args:
            column: Column name to validate.

        Raises:
            ValueError: If the column is not declared in the mapping.
        """
        if not self.mapping:
            raise ValueError(
                f"Cannot validate column '{column}': no mapping loaded"
            )
        col_mappings = self.mapping.get('column_mappings', {})
        if column not in col_mappings:
            raise ValueError(
                f"Column '{column}' is not declared in column_mappings. "
                f"Known columns: {sorted(col_mappings.keys())}"
            )

    def _get_node_type_from_id_column(self) -> str:
        """Get node type from ID column configuration or use default."""
        if self.mapping:
            # Cerca il tipo nella configurazione della colonna ID
            id_column = self._get_id_column()
            if id_column:
                column_config = self.mapping.get('column_mappings', {}).get(id_column, {})
                node_type = column_config.get('node_type')
                if node_type:
                    logger.debug(f"Found node_type from ID column: {node_type}")
                    return node_type
            
            # Fallback: cerca stratigraphic_type globale (formato legacy)
            strat_type = self.mapping.get('stratigraphic_type')
            if strat_type:
                logger.debug(f"Using global stratigraphic_type: {strat_type}")
                return strat_type
        
        # Default
        logger.debug("Using default node type: US")
        return 'US'

    def _is_invalid_id(self, value) -> bool:
        """Check if a value is invalid (NaN, None, empty string)."""
        if value is None:
            return True
        if _isna(value):
            return True
        if str(value).strip() == '':
            return True
        if str(value).lower() in ['nan', 'null', 'none']:
            return True
        
        return False

    def _clean_value_for_ui(self, value):
        """Clean any value to be safe for Blender UI (always returns string)."""
        if value is None or _isna(value):
            return ""
        
        # Convert to string and clean
        str_value = str(value).strip()
        
        # Handle specific bad values
        if str_value.lower() in ['nan', 'null', 'none']:
            return ""
            
        return str_value

    def process_row(self, row_data: Dict[str, Any]) -> Optional[Node]:
        """Process a row using either mapping or automatic mode."""
        self._fill_also(row_data)
        try:
            # ✅ AGGIUNTA: Filtra valori NaN PRIMA del processing
            id_column = self._get_id_column()
            if id_column not in row_data:
                raise KeyError(f"ID column '{id_column}' not found in data")
            
            # ✅ AGGIUNTA: Gestione valori NaN
            row_id = row_data[id_column]
            if self._is_invalid_id(row_id):
                raise ValueError(f"Invalid ID value: {row_id}")
            
            # Processo esistente
            if self.mapping:
                return self._process_row_mapped(row_data)
            else:
                return self._process_row_automatic(row_data)
                
        except Exception as e:
            logger.error(f"Error processing row: {e}")
            logger.error(f"Row data: {row_data}")
            raise

    def _fill_also(self, row_data: Dict[str, Any]) -> Dict[str, Any]:
        """MICRO-PT85 (grammar 1.8) · the value of a column under the name of
        every other arrival that reads it (``name#2`` with ``source_column``,
        :func:`s3dgraphy.mappings.authoring.expand_also`), in place."""
        columns = (self.mapping or {}).get('column_mappings') if isinstance(self.mapping, dict) else None
        if columns and isinstance(row_data, dict):
            from ..mappings.authoring import fill_also
            fill_also(row_data, columns)
            # MICRO-PT94 · grammar 1.9: a composed arrival (``compose``) gets
            # its value from the row's columns and the import's parameters
            from ..mappings import compose as _compose
            _compose.fill(row_data, columns, getattr(self, 'compose_params', None) or {})
        return row_data

    def _process_row_mapped(self, row_data: Dict[str, Any]) -> Optional[Node]:
        """Process a row with explicit mapping configuration."""
        
        # Get ID and target name  
        id_column = self._get_id_column()
        raw_id = row_data[id_column]

        # ✅ Clean ID value per UI
        target_name = self._clean_value_for_ui(raw_id)

        # ✅ Skip if ID è invalid dopo pulizia
        if not target_name:
            self.warnings.append(f"Row skipped: invalid ID value")
            return None
        
        #print(f"Processing row for ID: {target_name}")
        
        # ✅ Check if we're working with existing graph (MappedXLSXImporter with existing_graph)
        is_enriching_existing = getattr(self, '_use_existing_graph', False)
        
        # MICRO-PT72 · the record's KEY (is_key) recognises it across files
        # BEFORE its name; a keyed record not found by key is matched by name
        # among the nodes of its own class only (in Derynia the heritage
        # entity and the object it is identified with share one name)
        record_key = self._record_key(row_data)
        existing_node = self._find_by_key(record_key) if record_key else None
        if existing_node is not None:
            if existing_node.name != target_name:
                self.warnings.append(
                    f"record {target_name!r} recognised by its key {record_key!r} in the node "
                    f"named {existing_node.name!r} (a reference): the record's name is kept")
                existing_node.name = target_name
                self._names = None
                self._absorb_named_twin(existing_node, record_key)
        elif record_key or getattr(self, 'match_by_class', False):
            # MICRO-PT72 · a keyed record, or a record of a PACKAGE (each record
            # kind has its class): a node of another class with the same name
            # is not this record
            existing_node = self._find_record_by_name(target_name)
        else:
            # ✅ Try to find existing node by name
            existing_node = self._find_node_by_name(target_name)

        if existing_node:
            if record_key:
                self._write_key(existing_node, record_key)
            #print(f"Found existing node: {existing_node.name} (ID: {existing_node.node_id})")
            # Process properties for existing node
            self._process_properties(row_data, existing_node.node_id, existing_node)
            self._process_linked_entities(row_data, existing_node)
            return existing_node
            
        elif is_enriching_existing:
            # We're enriching existing graph but node not found - SKIP this row.
            # Skipping is right; skipping SILENTLY is not, and the warning alone
            # is prose the UI cannot count. The key goes on a list of its own.
            if target_name not in self.unmatched:
                self.unmatched.append(target_name)
            self.warnings.append(f"Node '{target_name}' not found in existing graph - SKIPPED")
            #print(f"SKIPPED: Node '{target_name}' not found in existing graph")
            return None
            
        else:
            # We're creating new graph - create new node
            #print(f"Creating new node: {target_name}")
            
            description_column = self._get_description_column()
            description = str(row_data.get(description_column, '')) if description_column else ''
            
            # Determine node type from TYPE column if available
            type_column = None
            for col_name, col_config in self.mapping.get('column_mappings', {}).items():
                if col_config.get('property_name') == 'usType':
                    type_column = col_name
                    break

            strat_type = self.mapping.get('stratigraphic_type', 'US')  # default
            if type_column and type_column in row_data:
                excel_type = self._clean_value_for_ui(row_data[type_column])
                if excel_type:
                    strat_type = excel_type

            node_class = get_stratigraphic_node_class(strat_type)
            _by_value = self._class_by_value(target_name)     # MICRO-PT72
            # BUGFIX-XLSXIMPORTER (2026-08-06): honour the node_type DECLARED on the
            # ID column (e.g. a source_list maps ID → DocumentNode). Resolved by
            # class name from Node.node_type_map. A stratigraphic ID column keeps
            # the long-standing get_stratigraphic_node_class default, so existing
            # mappings (usm / pyarchinit / generic) are unchanged.
            _id_nt = self._get_node_type_from_id_column()
            if _id_nt and _id_nt not in ('US', 'StratigraphicUnit', 'StratigraphicNode'):
                from ..nodes.base_node import Node
                _resolved = next(
                    (c for c in Node.node_type_map.values()
                     if getattr(c, '__name__', None) == _id_nt), None)
                if _resolved is not None:
                    node_class = _resolved
                else:
                    # MICRO-PT67 · a STRATIGRAPHIC CODE on the ID column (E25
                    # Human-Made Feature → UL, normalize_mapping's own answer)
                    # was dropped here and the record was born a plain US
                    from ..utils.utils import STRATIGRAPHIC_CLASS_MAP
                    if _id_nt in STRATIGRAPHIC_CLASS_MAP:
                        node_class = get_stratigraphic_node_class(_id_nt)
                        strat_type = _id_nt
            # MICRO-PT54 · an ID column mapped to a CIDOC class no EM type
            # implements by default (cidoc_direct, e.g. E39 Actor) is never a
            # stratigraphic unit (PT53, gap 16). MICRO-PT65 · it is the CIDOC
            # entity that CARRIES its class (no more a mute generic Node)
            _id_cfg = (self.mapping or {}).get('column_mappings', {}).get(self._get_id_column() or '', {}) or {}
            _direct = bool(_id_cfg.get('cidoc_direct')) and not _id_cfg.get('node_type')
            if _by_value is not None:
                # MICRO-PT72 · class_by_value: the class the value names wins
                node_class, strat_type, _cidoc_by_value = _by_value
                _direct = _cidoc_by_value is not None
                # the id column's own declared value (cidoc_via) belongs to ITS class
                _id_cfg = {k: v for k, v in _id_cfg.items() if k != 'cidoc_via'}
                if _direct:
                    _id_cfg = dict(_id_cfg, cidoc=_cidoc_by_value, cidoc_resolved_from=None)

            import uuid
            if _direct:
                from ..nodes.cidoc_entity_node import CidocEntityNode
                new_node = CidocEntityNode(
                    node_id=str(uuid.uuid4()), name=target_name,
                    cidoc_class=_require_record_class(_id_cfg, self._get_id_column() or ''),
                    description=description)
            else:
                # MICRO-PT67 · a record of a class that REQUIRES more than its
                # name (LocationNodeGroup: kind) is born as a linked entity of
                # that class is (LINKED_ENTITY_REQUIRED): Locations.xml of
                # Derynia was skipped whole («missing … 'kind'»)
                new_node = node_class(
                    node_id=str(uuid.uuid4()),
                    name=target_name,
                    description=description,
                    **_required_kwargs(node_class, ("node_id", "name", "description"))
                )
            if not _direct:
                apply_legacy_kind(new_node, strat_type)
            # MICRO-PT54 · the declared value that makes the node the class the
            # author picked (E22 Human-Made Object → a work whose scale is
            # building): a field the datamodel declares, nothing new in data
            _via = _id_cfg.get('cidoc_via')
            if isinstance(_via, dict) and _via:
                if getattr(new_node, 'data', None) is None:
                    new_node.data = {}
                for _k, _v in _via.items():
                    new_node.data.setdefault(str(_k), _v)

            self.graph.add_node(new_node)
            if record_key:
                self._write_key(new_node, record_key)
            self._process_properties(row_data, new_node.node_id, new_node)
            self._process_linked_entities(row_data, new_node)
            return new_node

    def _process_row_automatic(self, row_data: Dict[str, Any]) -> Node:
        """Process a row creating properties for all non-ID columns."""

        id_column = self._get_id_column()
        node_id = str(row_data[id_column])

        # ✅ Check if Description column exists and use it
        description = f"Automatically imported node {node_id}"  # Default
        if 'Description' in row_data and not self._is_invalid_id(row_data['Description']):
            description = str(row_data['Description'])

        # Create basic node
        base_attrs = {
            'node_id': node_id,
            'name': node_id,  # Use ID as name in automatic mode
            'description': description
        }
        
        # Use default stratigraphic node class
        node_class = get_stratigraphic_node_class('US')

        # ✅ Try to find by name first (for existing graph enrichment)
        existing_node = self._find_node_by_name(node_id)

        # If not found by name, try by ID (backward compatibility)
        if not existing_node:
            existing_node = self.graph.find_node_by_id(node_id)        
        
        if existing_node:
            if self.overwrite:
                existing_node.name = base_attrs['name']
                self._names = None          # the name index no longer holds (#27)
                existing_node.description = base_attrs['description']
                self.warnings.append(f"Updated existing node: {node_id}")
            strat_node = existing_node
        else:
            strat_node = node_class(
                node_id=node_id,
                name=base_attrs['name'],
                description=base_attrs['description']
            )
            self.graph.add_node(strat_node)
        
        # Create properties for all non-ID and non-Description columns
        for col_name, col_value in row_data.items():
            if col_name not in [id_column, 'Description'] and not self._is_invalid_id(col_value):
                self._create_property(node_id, col_name, col_value)
        
        return strat_node

    def _process_properties(self, row_data: Dict[str, Any], node_id: str, strat_node: Node):
        """Process properties based on mapping configuration.

        Skips columns that are handled elsewhere:
        - Relationship columns (OVERLIES, CUTS, etc.) → handled by _process_stratigraphic_relations()
        - Epoch columns (PERIOD, PHASE, SUBPHASE) → handled by _process_epochs()
        - Epoch companion columns (PERIOD_START, PERIOD_END, etc.) → consumed by _process_epochs()
        - Attribute columns (EXTRACTOR, DOCUMENT) → stored as node attributes for ParadataNodeGroup
        """

        # 🔄 Supporta sia nuovo che vecchio formato, ma in modo semplice
        if 'column_mappings' in self.mapping:
            # Formato nuovo: tutte le colonne che non sono speciali diventano proprietà
            id_column = self._get_id_column()
            description_column = self._get_description_column()

            # Build skip set: columns handled elsewhere
            skip_columns = set()

            # 1. Relationship columns (handled in _process_stratigraphic_relations)
            for rel in self.mapping.get('relations', []):
                if rel.get('edge_type') in STRATIGRAPHIC_EDGE_TYPES:
                    skip_columns.add(rel['target_column'])
            # …and any column that DECLARES itself a relation. Opt-in, and that
            # is the whole design: a column saying `is_relation: true` names
            # another record, so it is an edge and nothing else. Without the flag
            # nothing changes — no mapping on disk declares it today, so every
            # existing import produces byte-identical output (measured).
            #
            # The alternative was widening the stratigraphic edges above to
            # every edge type, which would have silently changed what every
            # mapping on disk produces. The flag is the version of this change
            # that can be adopted one mapping at a time.
            for col_name, col_config in self.mapping.get('column_mappings', {}).items():
                if col_config.get('is_relation'):
                    skip_columns.add(col_name)
                # MICRO-PT55 · a LINKED ENTITY is a node of its own, made (or
                # found) by `_process_linked_entities` — never also a property
                if col_config.get('is_linked_entity'):
                    skip_columns.add(col_name)
                # MICRO-PT72 · the record's KEY is written as alternative_label
                # (_write_key); a column of MEASURES makes its own properties
                if col_config.get('is_key') or col_config.get('measures'):
                    skip_columns.add(col_name)

            # 2. Epoch columns and their START/END companions (handled in _process_epochs)
            epoch_base_columns = set()
            for col_name, col_config in self.mapping.get('column_mappings', {}).items():
                if col_config.get('node_type') == 'EpochNode':
                    skip_columns.add(col_name)
                    epoch_base_columns.add(col_name)
            # Skip epoch START/END companion columns
            for col_name, col_config in self.mapping.get('column_mappings', {}).items():
                prop_name = col_config.get('property_name', '')
                if prop_name.endswith(('Start', 'End')):
                    base = col_name.rsplit('_', 1)[0] if '_' in col_name else col_name
                    if base in epoch_base_columns:
                        skip_columns.add(col_name)

            for col_name, col_config in self.mapping.get('column_mappings', {}).items():
                # Skip ID and description columns
                if col_name in [id_column, description_column]:
                    continue
                if col_config.get('is_id', False) or col_config.get('is_description', False):
                    continue
                # Skip columns handled elsewhere (relations, epochs)
                if col_name in skip_columns:
                    continue

                # MICRO-PT102 (grammar 1.10) · a table of correspondences onto
                # the datamodel's CLOSED fields (value_terms {"fields": …}):
                # the node's declared fields, never a property; a value with no
                # correspondence does not enter and is counted
                from ..mappings.value_terms import is_fields_column, fields_for
                if is_fields_column(col_config):
                    raw = row_data.get(col_name)
                    value = self._clean_value_for_ui(raw) if raw is not None else ''
                    if value:
                        found = fields_for(col_config, value)
                        if found:
                            if getattr(strat_node, 'data', None) is None:
                                strat_node.data = {}
                            for _k, _v in found.items():
                                strat_node.data[_k] = _v
                        else:
                            self.warnings.append(
                                f"{col_name} {value!r} of {getattr(strat_node, 'name', '')!r}: "
                                f"no correspondence in the mapping — not imported")
                    continue

                # 3. Attribute columns → store as node attribute, not PropertyNode
                #    (EXTRACTOR, DOCUMENT → consumed by GraphMLExporter for ParadataNodeGroup)
                if col_config.get('is_attribute', False):
                    if col_name in row_data and not self._is_invalid_id(row_data[col_name]):
                        prop_name = col_config.get('property_name', col_name)
                        value = self._clean_value_for_ui(row_data[col_name])
                        if value:
                            setattr(strat_node, prop_name, value)
                    continue

                # 4. Regular property columns → PropertyNode (e.g., DESCRIPTION via display_name)
                if col_name in row_data:
                    prop_value = row_data[col_name]
                    if not self._is_invalid_id(prop_value):
                        # Usa display_name se disponibile
                        prop_name = col_config.get('display_name', col_name)
                        # MICRO-PT65 · a VALUE is a PropertyNode of a QUALE: when
                        # the column names one (property_name, the contract), the
                        # node's property_type is the quale — what the RDF
                        # projection reads its CIDOC property from — and the
                        # name stays the one shown
                        self._create_property(node_id, prop_name, prop_value,
                                              property_type=_declared_quale(col_config),
                                              unit=self._unit_of(col_config, row_data))
                        # MICRO-PT66 · the value mapped onto a vocabulary term
                        self._write_value_term(f"{node_id}_{prop_name}", col_config,
                                               self._clean_value_for_ui(prop_value))

        elif 'property_columns' in self.mapping:
            # Formato legacy
            prop_columns = self.mapping.get('property_columns', {})
            for prop_name, col_name in prop_columns.items():
                if col_name in row_data:
                    prop_value = row_data[col_name]
                    if not self._is_invalid_id(prop_value):
                        self._create_property(node_id, prop_name, prop_value)

        # MICRO-PT72 · the measures (value and unit into dimension qualia)
        if 'column_mappings' in self.mapping:
            self._process_measures(row_data, node_id)

    # ── MICRO-PT72 · keys, class by value, measures ──────────────────────────

    def _record_key(self, row_data: Dict[str, Any]) -> str:
        """The record's key: the value of its ``is_key`` column, or ''."""
        for col_name, cfg in ((self.mapping or {}).get('column_mappings') or {}).items():
            if isinstance(cfg, dict) and cfg.get('is_key'):
                value = row_data.get(col_name)
                return '' if self._is_invalid_id(value) else str(self._clean_value_for_ui(value) or '')
        return ''

    def _key_index(self) -> list:
        """``[(key, node)]`` — the keys written on the nodes (alternative_label
        PropertyNodes reached by has_property), rebuilt when the graph grew."""
        sig = (len(self.graph.nodes), len(self.graph.edges))
        cache = getattr(self, '_keys_cache', None)
        if cache is not None and cache[0] == sig:
            return cache[1]
        props = {n.node_id: n for n in self.graph.nodes
                 if getattr(n, 'node_type', None) == 'property'
                 and getattr(n, 'property_type', None) == KEY_QUALE}
        out = []
        for e in self.graph.edges:
            if e.edge_type == 'has_property' and e.edge_target in props:
                owner = self.graph.find_node_by_id(e.edge_source)
                if owner is not None:
                    out.append((str(getattr(props[e.edge_target], 'value', '') or ''), owner))
        self._keys_cache = (sig, out)
        return out

    def _absorb_named_twin(self, node, key: str) -> None:
        """MICRO-PT75 · a record found by its KEY in a node a reference made
        (named «Nativity» by an examination) takes the record's name; a node of
        the SAME class born BY NAME before it (the valuation names the icon by
        its full title, with no key) is the same record: its edges move onto
        the keyed node and it goes. Only a twin with no key of its own."""
        twins = [n for n in self.graph.nodes
                 if n is not node and n.name == node.name
                 and type(n) is type(node) and n.node_type == node.node_type]
        if not twins:
            return
        keyed = {id(owner) for _w, owner in self._key_index()}
        for twin in twins:
            if id(twin) in keyed:
                continue
            for e in [e for e in self.graph.edges
                      if twin.node_id in (e.edge_source, e.edge_target)]:
                src = node.node_id if e.edge_source == twin.node_id else e.edge_source
                tgt = node.node_id if e.edge_target == twin.node_id else e.edge_target
                eid = f"{src}__{e.edge_type}__{tgt}"
                if src != tgt and not self.graph.find_edge_by_id(eid) and not any(
                        x.edge_source == src and x.edge_target == tgt and x.edge_type == e.edge_type
                        for x in self.graph.edges):
                    added = self.graph.add_edge(eid, src, tgt, e.edge_type, keep_unknown=True)
                    attrs = getattr(e, 'attributes', None) or {}
                    if attrs:
                        added.attributes.update(attrs)
            self.graph.remove_node(twin.node_id)
            self._names = None
            self._linked_index = None
            self.warnings.append(
                f"record {node.name!r} (key {key!r}): the node of the same name and class a file "
                f"had made by name is the same record — its links joined the keyed node")

    def _find_by_key(self, key: str):
        """The node whose written key names the same record (key_matches)."""
        from ..mappings.authoring import key_matches
        for written, node in self._key_index():
            if key_matches(written, key):
                return node
        return None

    def _write_key(self, node, key: str) -> None:
        """The key on the node, as its quale alternative_label: written once; a
        longer key that ends the one written (the record's own identifier
        after a reference's ``Organization/2``) replaces it."""
        from ..mappings.authoring import key_matches
        prop_id = f"{node.node_id}_{KEY_QUALE}"
        prop = self.graph.find_node_by_id(prop_id)
        if prop is not None:
            old = str(getattr(prop, 'value', '') or '')
            if key_matches(old, key) and len(key) > len(old):
                prop.value = key                # the description follows it
            return
        # a node that may not carry a property (has_property not allowed from
        # its type: a DTC device) keeps no key — said, never a generic edge
        if not self.graph.validate_connection(node.node_type, 'property', 'has_property'):
            self.warnings.append(f"key {key!r} of {node.name!r} not written: has_property is not "
                                 f"allowed from {type(node).__name__} — found by name only")
            return
        self._create_property(node.node_id, KEY_QUALE, key, property_type=KEY_QUALE)
        self.keys_written = getattr(self, 'keys_written', 0) + 1

    def _find_record_by_name(self, name: str):
        """The first node named ``name`` that is of the class this record is
        born with (an instance of it; a CIDOC entity of the same CIDOC class)."""
        node_class, _strat, cidoc = self._record_class(name)
        for node in self.graph.nodes:
            if not (node.name == name or self._original_name(node) == name):
                continue
            if cidoc is not None:
                if getattr(node, 'node_type', None) == cidoc:
                    return node
            elif isinstance(node, node_class):
                return node
        return None

    def _class_by_value(self, value: str):
        """``(node_class, strat_type, cidoc_class)`` the id column's
        ``class_by_value`` names for this value, or None."""
        id_cfg = ((self.mapping or {}).get('column_mappings') or {}).get(self._get_id_column() or '', {}) or {}
        cbv = id_cfg.get('class_by_value') or {}
        if value not in cbv:
            return None
        from ..mappings.authoring import resolve_class_term
        got = resolve_class_term(cbv[value])
        if got is None:
            return None
        if got['em_type'] is None:
            from ..nodes.cidoc_entity_node import CidocEntityNode
            return CidocEntityNode, None, got['cidoc']
        if got['strat']:
            return get_stratigraphic_node_class(got['em_type']), got['em_type'], None
        from ..nodes.base_node import Node as _Node
        cls = next(c for c in _Node.node_type_map.values() if getattr(c, '__name__', None) == got['em_type'])
        return cls, None, None

    def _record_class(self, value: str):
        """``(node_class, strat_type, cidoc_class)`` a record with this id value
        is born with (class_by_value, else the id column's class)."""
        got = self._class_by_value(value)
        if got is not None:
            return got
        id_cfg = ((self.mapping or {}).get('column_mappings') or {}).get(self._get_id_column() or '', {}) or {}
        if id_cfg.get('cidoc_direct') and not id_cfg.get('node_type'):
            from ..nodes.cidoc_entity_node import CidocEntityNode
            return CidocEntityNode, None, _require_record_class(id_cfg, self._get_id_column() or '')
        nt = self._get_node_type_from_id_column()
        from ..nodes.base_node import Node as _Node
        cls = next((c for c in _Node.node_type_map.values() if getattr(c, '__name__', None) == nt), None)
        return (cls or get_stratigraphic_node_class(nt)), None, None

    def _unit_of(self, cfg: Dict[str, Any], row_data: Dict[str, Any]) -> Optional[str]:
        """The unit of a property's value: ``unit`` (fixed) or the value of
        ``unit_column`` in this row."""
        if cfg.get('unit'):
            return str(cfg['unit'])
        col = cfg.get('unit_column')
        if col and not self._is_invalid_id(row_data.get(col)):
            return str(self._clean_value_for_ui(row_data.get(col)) or '') or None
        return None

    def _process_measures(self, row_data: Dict[str, Any], node_id: str) -> None:
        """Every column with ``measures``: one PropertyNode per measure, of the
        dimension quale its name maps to, the number as value, ``data.unit``.
        The reader hands the measures of a record as a JSON list of
        ``{name, value, unit}`` (XMLImporter)."""
        import json as _json
        from ..mappings.contract import known_property_names
        known = known_property_names()
        for col_name, cfg in ((self.mapping or {}).get('column_mappings') or {}).items():
            if not isinstance(cfg, dict) or not isinstance(cfg.get('measures'), dict):
                continue
            raw = row_data.get(col_name)
            if self._is_invalid_id(raw):
                continue
            try:
                items = _json.loads(raw) if isinstance(raw, str) else raw
            except ValueError:
                continue
            qualia = {str(k).strip().lower(): v for k, v in (cfg['measures'].get('qualia') or {}).items()}
            for item in items or []:
                name = str((item or {}).get('name') or '').strip()
                value = str((item or {}).get('value') or '').strip()
                if not name or not value:
                    continue
                quale = qualia.get(name.lower())
                qid = known.get(str(quale or '').lower())
                if not qid:
                    self.warnings.append(f"measure {name!r} of column {col_name!r}: no quale "
                                         f"in measures.qualia — not imported")
                    continue
                prop_name = qid
                k = 2
                while self.graph.find_node_by_id(f"{node_id}_{prop_name}") is not None and \
                        str(getattr(self.graph.find_node_by_id(f"{node_id}_{prop_name}"), 'value', '')) != value:
                    prop_name = f"{qid}_{k}"
                    k += 1
                self._create_property(node_id, prop_name, value, property_type=qid,
                                      unit=str(item.get('unit') or '').strip() or None)
                self.measures_written = getattr(self, 'measures_written', 0) + 1

    # ── MICRO-PT55 · the fifth role: a linked entity ─────────────────────────

    def _process_linked_entities(self, row_data: Dict[str, Any], record_node: Node,
                                 columns: Optional[Dict[str, Any]] = None) -> None:
        """Every column that says ``is_linked_entity: true`` makes (or finds) a
        node of ITS class and links the record to it.

        The column's class is the one the author picked (``cidoc``), already
        resolved by ``normalize_mapping`` to the EM type that implements it
        (``node_type``) — or marked ``cidoc_direct`` when none does, and then
        the node is a :class:`CidocEntityNode` of THAT class (MICRO-PT65).

        * **found by name, in the same graph and of the same type** — for a
          CIDOC entity, of the same CLASS: «Cyprus» twice is one place, «stone»
          in a hundred records is one material, and «Gilding» the type and
          «Gilding» the material stay two;
        * **a list in one value** («stone, wood») is one node per item, when
          the column declares its ``separator``;
        * **an empty value makes nothing**;
        * the edge is the one the column names (``link_edge_type``, or the EM
          edge of its CIDOC property ``link_cidoc``) **when the datamodel allows
          it** between the record and the entity; else the CIDOC property
          itself, as a CIDOC relation, when the registry's domain and range
          allow it (MICRO-PT65); otherwise ``generic_connection``, said once
          per column in the warnings.

        Opt-in: a mapping with no such column is read exactly as before.
        ``columns``: the ones to read, when they are not all the mapping's.
        """
        if columns is None:
            columns = (self.mapping or {}).get('column_mappings', {}) or {}
        # MICRO-PT75 (schema 1.5) · a column with `link_from` hangs from the
        # entity another linked-entity column made: those come first, in the
        # order of the mapping, then the ones that hang from them
        linked = [(n, c) for n, c in columns.items()
                  if isinstance(c, dict) and c.get('is_linked_entity')]
        ordered, placed = [], set()
        pending = list(linked)
        while pending:
            progress = False
            for item in list(pending):
                parent = item[1].get('link_from')
                if not parent or parent in placed:
                    ordered.append(item)
                    placed.add(item[0])
                    pending.remove(item)
                    progress = True
            if not progress:                     # a cycle or a parent that is not linked
                ordered += pending
                break
        made: Dict[str, list] = {}
        for col_name, cfg in ordered:
            parent_col = cfg.get('link_from')
            if parent_col:
                for parent in made.get(parent_col) or ():
                    made.setdefault(col_name, []).extend(
                        self._link_entity_column(row_data, col_name, cfg, parent))
                continue
            made[col_name] = self._link_entity_column(row_data, col_name, cfg, record_node)

    def _link_entity_column(self, row_data: Dict[str, Any], col_name: str,
                            cfg: Dict[str, Any], record_node: Node) -> list:
        """One linked-entity column of one record: the entities it makes or
        finds, linked to ``record_node`` (the record, or with ``link_from`` the
        entity it hangs from). Returns them."""
        out: list = []
        # MICRO-PT75 · a value the mapping states (`constant`)
        raw = cfg['constant'] if isinstance(cfg.get('constant'), str) \
            else row_data.get(col_name)
        if self._is_invalid_id(raw):
            return out
        text = self._clean_value_for_ui(raw)
        sep = cfg.get('separator')
        # MICRO-PT67 · the repeated siblings of an XML (`repeated: true`)
        # arrive joined by REPEAT_JOIN: each is an item, then split by the
        # declared separator as before
        from ..mappings.authoring import REPEAT_JOIN
        chunks = text.split(REPEAT_JOIN)
        items = [v.strip() for chunk in chunks for v in (chunk.split(sep) if sep else [chunk])]
        seen = []
        for item in items:
            if item and item not in seen:
                seen.append(item)
        if not seen:
            return out
        node_class, type_name = self._linked_entity_class(cfg)
        if node_class is None:
            # MICRO «cidoc senza tipo EM» (E.D. 24 Dec 2026) · an entity with no
            # class is not made: said once per column, the values stay in the source
            said = getattr(self, '_classless_said', None)
            if said is None:
                said = self._classless_said = set()
            if col_name not in said:
                said.add(col_name)
                self.warnings.append(
                    f"linked entity {col_name!r}: no class of the CIDOC registry "
                    f"({cfg.get('cidoc')!r}) — no node is made without its class; "
                    f"the values stay in the source")
            return out
        # MICRO-PT77 · `link: false`: a stated entity made, not linked (the
        # value relations link it — an epoch belongs to strata, not to the record)
        unlinked = cfg.get('link') is False
        edge_type = None if unlinked else \
            self._linked_entity_edge(col_name, cfg, record_node, type_name)
        cidoc_class = type_name if getattr(node_class, '__name__', '') == 'CidocEntityNode' else None
        keys = self._linked_keys(row_data, col_name, cfg, chunks, sep, seen)
        reverse = bool(cfg.get('link_reverse'))
        for value in seen:
            # MICRO-PT72 · the KEY of the record it cites, before the name
            key = keys.get(value, '')
            entity = self._find_by_key(key) if key else None
            # MICRO-PYA2 · `is_own`: an entity of this record only (an amount of
            # money), never the one of the same name, with an id of its own
            own = f"{record_node.node_id}::{col_name}" + (
                f"::{seen.index(value)}" if len(seen) > 1 else "") if cfg.get('is_own') else None
            if own:
                entity = self.graph.find_node_by_id(own)
            elif entity is None:
                entity = self._find_linked_entity(value, node_class, cidoc_class)
            if entity is record_node:
                # never the record itself: in Derynia a decoration named
                # «Gilding» has the type «Gilding», and two generic nodes
                # with one name are two things (measured, MICRO-PT55)
                entity = None
                self.warnings.append(
                    f"linked entity {col_name!r}: {value!r} is also the record's own "
                    f"name — a node of its own, not the record")
            if entity is None and not own:
                own = self._linked_entity_id(value, node_class, cidoc_class)
                entity = self.graph.find_node_by_id(own) if own else None
            if entity is None:
                entity = self._new_linked_entity(value, node_class, cfg, cidoc_class, own)
                self.linked_entities_created = getattr(self, 'linked_entities_created', 0) + 1
            if key:
                self._write_key(entity, key)
            src, tgt = (entity, record_node) if reverse else (record_node, entity)
            edge_id = f"{src.node_id}__{edge_type}__{tgt.node_id}"
            if not unlinked and not self.graph.find_edge_by_id(edge_id):
                self.graph.add_edge(edge_id, src.node_id, tgt.node_id, edge_type)
            self._linked_entity_term(entity, cfg, value)
            out.append(entity)
        return out

    def _linked_keys(self, row_data: Dict[str, Any], col_name: str, cfg: Dict[str, Any],
                     chunks: list, sep, seen: list) -> Dict[str, str]:
        """``{value: key}`` for a linked entity that declares ``key`` (MICRO-PT72):
        the reader hands the key values in ``<column>#key``, aligned with the
        repeated siblings (REPEAT_JOIN); a chunk split by a separator into
        several values names no single record, so its items get no key."""
        spec = cfg.get('key')
        if not isinstance(spec, dict) or not spec.get('path'):
            return {}
        raw = row_data.get(f"{col_name}#key")
        if raw is None:
            raw = row_data.get(str(spec['path']))
        if self._is_invalid_id(raw):
            return {}
        from ..mappings.authoring import REPEAT_JOIN, reference_key
        key_chunks = str(raw).split(REPEAT_JOIN)
        out: Dict[str, str] = {}
        for i, chunk in enumerate(chunks):
            if i >= len(key_chunks):
                break
            values = [v.strip() for v in (chunk.split(sep) if sep else [chunk]) if v.strip()]
            if len(values) == 1 and values[0] in seen:
                k = reference_key(key_chunks[i], spec.get('scope'))
                if k:
                    out.setdefault(values[0], k)
        return out

    # ── MICRO-PT66 · a source value onto a term of a vocabulary ──────────────

    def _write_value_term(self, prop_id: str, cfg: Dict[str, Any], value: Any) -> None:
        """The term ``value_terms`` maps this source value to, tied to the
        PropertyNode ``prop_id`` (``crm:P2_has_type``; the value stays the
        source's word). Nothing when the column maps no term for it."""
        from ..mappings.value_terms import term_for
        term = term_for(cfg, value)
        if term is None:
            return
        prop = self.graph.find_node_by_id(prop_id)
        if prop is None:
            return
        from ..terms import set_term
        set_term(prop, term, write_value=False, graph=self.graph)
        self.value_terms_written = getattr(self, 'value_terms_written', 0) + 1

    def _linked_entity_term(self, entity: Node, cfg: Dict[str, Any], value: str) -> None:
        """A linked entity's term travels on a PropertyNode of the quale the
        column names (``value_terms.quale``), linked with ``has_property`` —
        the entity itself keeps nothing in ``data`` (a CidocEntityNode)."""
        from ..mappings.value_terms import carrier_quale, term_for
        if term_for(cfg, value) is None:
            return
        quale = carrier_quale(cfg)
        if not quale:
            return
        self._create_property(entity.node_id, quale, value, property_type=quale)
        self._write_value_term(f"{entity.node_id}_{quale}", cfg, value)

    def _linked_entity_class(self, cfg: Dict[str, Any]):
        return linked_entity_class(cfg)

    def _linked_entity_edge(self, col_name: str, cfg: Dict[str, Any],
                            record_node: Node, entity_type: str) -> str:
        """:func:`linked_entity_edge`, said once per column and type of record."""
        cache = self.__dict__.setdefault('_linked_edges', {})
        key = (col_name, type(record_node).__name__)
        if key not in cache:
            cache[key], why = linked_entity_edge(cfg, record_node, entity_type)
            if why:
                self.warnings.append(f"linked entity {col_name!r}: {why}")
        return cache[key]

    def _linked_entity_id(self, value: str, node_class, cidoc_class=None) -> Optional[str]:
        """The id a new linked entity takes when its importer gives it a stable
        one (None: a fresh uuid)."""
        return None

    def _find_linked_entity(self, name: str, node_class, cidoc_class=None):
        """A node of this class with this name, already in the graph — through
        an index per class, built once and kept by `_new_linked_entity` (a scan
        per value would make an import of a thousand records quadratic). A CIDOC
        entity is found by name AND CIDOC class (MICRO-PT65)."""
        from ..terms import is_concept
        index = getattr(self, '_linked_index', None)
        if index is None or getattr(self, '_linked_index_len', -1) != len(self.graph.nodes):
            # nodes came in some other way (a record, another importer): read again
            index = self._linked_index = {}
            self._linked_index_len = len(self.graph.nodes)
        key = (node_class, cidoc_class)
        names = index.get(key)
        if names is None:
            names = index[key] = {}
            for node in self.graph.nodes:
                # a vocabulary's term is known by its IRI, never by its word
                if type(node) is node_class and not is_concept(node) and (
                        cidoc_class is None or node.node_type == cidoc_class):
                    for key in (node.name, self._original_name(node)):
                        if key and key not in names:
                            names[key] = node
        return names.get(name)

    def _new_linked_entity(self, name: str, node_class, cfg: Dict[str, Any],
                           cidoc_class=None, own_id: Optional[str] = None):
        import inspect
        import uuid
        node_id = own_id or str(uuid.uuid4())
        kwargs: Dict[str, Any] = {"node_id": node_id, "name": name}
        try:
            params = inspect.signature(node_class.__init__).parameters
        except (TypeError, ValueError):
            params = {}
        if "description" in params:
            kwargs["description"] = ""
        if cidoc_class:
            kwargs["cidoc_class"] = cidoc_class
        # what a class REQUIRES beyond its name, for an entity named in a source
        given = LINKED_ENTITY_REQUIRED.get(getattr(node_class, '__name__', ''), {})
        for pname, param in params.items():
            if pname in ("self", "node_id", "name", "description") or pname in kwargs:
                continue
            if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
                continue
            if param.default is param.empty:
                kwargs[pname] = given.get(pname)
        # MICRO-PT77 · the dates of a period the mapping states (schema 1.6)
        if getattr(node_class, '__name__', '') == 'EpochNode' and isinstance(cfg.get('constant'), str):
            for key, pname in (('start', 'start_time'), ('end', 'end_time')):
                if isinstance(cfg.get(key), (int, float)) and pname in params:
                    kwargs[pname] = cfg[key]
        node = node_class(**kwargs)
        via = cfg.get('cidoc_via')
        if isinstance(via, dict) and via:
            if getattr(node, 'data', None) is None:
                node.data = {}
            for k, v in via.items():
                node.data.setdefault(str(k), v)
        self.graph.add_node(node)
        index = getattr(self, '_linked_index', None)
        if index is not None and (node_class, cidoc_class) in index:
            index[(node_class, cidoc_class)].setdefault(name, node)
            self._linked_index_len = len(self.graph.nodes)
        return node

    def _create_property(self, node_id: str, prop_name: str, prop_value: Any,
                         property_type: Optional[str] = None, unit: Optional[str] = None):
        """Create a property node and connect it to the parent node."""
        
        # ✅ Skip se valore non valido
        if self._is_invalid_id(prop_value):
            logger.debug(f"Skipping property {prop_name} with invalid value: {prop_value}")
            return

        # ✅ Clean property value per UI
        clean_value = self._clean_value_for_ui(prop_value)
        clean_name = self._clean_value_for_ui(prop_name)
        
        if not clean_value or not clean_name:
            # Skip empty properties
            return None        
            
        prop_id = f"{node_id}_{prop_name}"
        existing_prop = self.graph.find_node_by_id(prop_id)

        logger.debug(f"Creating property: {prop_name}")
        logger.debug(f"Property value: {prop_value}")
        
        if existing_prop:
            if self.overwrite:
                drop_range(existing_prop)
                existing_prop.value = prop_value
                self.warnings.append(f"Updated existing property: {prop_id}")
        else:
            # Create new property
            prop_node = PropertyNode(
                node_id=prop_id,
                name=prop_name,
                description=str(prop_value),
                value=str(prop_value),
                property_type=property_type or prop_name,
                data={"unit": unit} if unit else {},
                url="",
            )
            
            self.graph.add_node(prop_node)

            # Create edge only if it doesn't exist
            edge_id = f"{node_id}_has_property_{prop_id}"
            if not self.graph.find_edge_by_id(edge_id):
                self.graph.add_edge(
                    edge_id=edge_id,
                    edge_source=node_id,
                    edge_target=prop_id,
                    edge_type="has_property"
                )

    def display_warnings(self):
        """Display all accumulated warnings."""
        if self.warnings:
            # print("\nWarnings during import:")
            for warning in self.warnings:
                pass
                # print(f"- {warning}")

    def validate_mapping(self):
        """Validate the mapping configuration if present."""
        if not self.mapping:
            return
            
        # Semplice validazione: deve avere almeno column_mappings
        if 'column_mappings' not in self.mapping:
            # Se non ha column_mappings, potrebbe essere formato legacy - accettalo
            return
        
        # Se ha column_mappings, deve avere almeno un ID
        id_columns = []
        for col_name, col_config in self.mapping.get('column_mappings', {}).items():
            if col_config.get('is_id', False):
                id_columns.append(col_name)
        
        if not id_columns:
            raise ValueError("No ID column found in mapping configuration")

    def get_statistics(self) -> Dict[str, Any]:
        """Get import statistics."""
        stats = {
            'total_nodes': len(self.graph.nodes) if hasattr(self, 'graph') and self.graph else 0,
            'total_edges': len(self.graph.edges) if hasattr(self, 'graph') and self.graph else 0,
            'warnings_count': len(self.warnings),
            'mode': self.mode,
            'mapping_used': self.mapping is not None,
            'id_column': self._get_id_column()
        }
        return stats

    def _source_settings(self) -> Dict[str, Any]:
        """The mapping's source block — `source_settings`, or the older
        `table_settings`. Read here rather than imported from
        `mappings.authoring` so the importer keeps no import back into the
        authoring layer (which imports THIS module for
        `STRATIGRAPHIC_EDGE_TYPES`)."""
        mapping = self.mapping or {}
        settings = mapping.get("source_settings")
        if not isinstance(settings, dict) or not settings:
            settings = mapping.get("table_settings")
        return settings if isinstance(settings, dict) else {}

    def _find_node_by_name(self, target_name: str):
        """
        Find existing node by name in current graph.
        Used when working with existing graphs (node matching by name instead of ID).

        The FIRST node, in list order, whose name or ``original_name`` is
        ``target_name`` — through an index (#27): the linear scan per row made
        an import O(n²) (2.8 s of a 10 s projection of 1,020 units).
        """
        pos = self._name_lookup().get(target_name)
        if pos is None:
            return None
        node = self.graph.nodes[pos]
        if node.name == target_name or self._original_name(node) == target_name:
            return node
        # renamed outside the importer's knowledge: the scan, and a fresh index
        self._names = None
        for node in self.graph.nodes:
            if node.name == target_name or self._original_name(node) == target_name:
                return node
        return None

    @staticmethod
    def _original_name(node):
        return (getattr(node, 'attributes', None) or {}).get('original_name')

    def _name_lookup(self) -> dict:
        """``{name: position of its first node}``, kept in step with
        ``graph.nodes``: extended when nodes were appended, rebuilt when the
        list was replaced or changed otherwise (``add_node(overwrite=True)``
        removes and appends, so the last node changes)."""
        nodes = self.graph.nodes
        cache = getattr(self, '_names', None)
        n = len(nodes)
        if (cache is not None and cache['list'] is nodes and cache['len'] <= n
                and (cache['len'] == 0 or nodes[cache['len'] - 1] is cache['last'])):
            start = cache['len']
        else:
            cache = {'list': nodes, 'map': {}, 'len': 0, 'last': None}
            start = 0
        names = cache['map']
        for i in range(start, n):
            node = nodes[i]
            for key in (node.name, self._original_name(node)):
                if key is not None and key not in names:
                    names[key] = i
        cache['len'], cache['last'] = n, (nodes[n - 1] if n else None)
        self._names = cache
        return names

    def _process_stratigraphic_relations(self):
        """Second pass: create topological Edge objects from relationship columns.

        These edges are INTERMEDIATE data: they are NOT exported directly to GraphML.
        Instead, the GraphMLExporter uses TemporalInferenceEngine to derive
        minimal 'is_after' temporal edges from these topological relationships.

        Called after all nodes are created (two-pass approach), so target nodes exist.
        Uses the 'relations' array from the mapping JSON to identify
        which columns contain stratigraphic relationships and their edge types.

        This is the ONE place a relation read from a legacy table enters the
        graph, which is why the reverse-canonicalisation lives here and not in
        `Graph.add_edge`: everything else that writes edges (import_graphml,
        merge, contract, the crdt ops) stays bit-identical.
        """
        if not self.mapping:
            return

        relations = self.mapping.get('relations', [])
        if not relations:
            return

        if not hasattr(self, '_stored_rows') or not self._stored_rows:
            return

        # Build lookup: relationship columns → edge_type. Two ways in, and the
        # second is the opt-in:
        #
        #  * one of the twelve STRATIGRAPHIC edges — how it has always worked;
        #  * a column that DECLARES `is_relation: true` — then whatever edge the
        #    mapping names is created, `is_after` and `has_documentation`
        #    included. Skipping this half would make the flag a way to LOSE data:
        #    the column stops becoming a property (above) and, without this,
        #    would not become an edge either. "Edge-only" has to mean the edge
        #    exists.
        columns = self.mapping.get('column_mappings', {})
        rel_columns = {}
        for rel in relations:
            target = rel.get('target_column')
            edge_type = rel.get('edge_type')
            if not target or not edge_type:
                continue
            declared = bool((columns.get(target) or {}).get('is_relation'))
            if edge_type in STRATIGRAPHIC_EDGE_TYPES or declared:
                rel_columns[target] = edge_type

        if not rel_columns:
            return

        # OPT-IN, and it stays opt-in until EMStudio and Heriverse are aligned:
        # `source_settings.canonicalize_reverse: true`. Off, this loop writes
        # exactly the edges it wrote yesterday, so no mapping on disk changes
        # behaviour by being upgraded. On, a reverse relation is stored as its
        # canonical with the ends swapped — see `_canonical_relation`.
        canonicalize = bool(self._source_settings().get("canonicalize_reverse"))

        edges_created = 0
        for row_data in self._stored_rows:
            source_name = self._clean_value_for_ui(row_data.get(self._get_id_column(), ''))
            source_node = self._find_node_by_name(source_name)
            if not source_node:
                continue

            for col_name, edge_type in rel_columns.items():
                if col_name not in row_data or self._is_invalid_id(row_data[col_name]):
                    continue

                target_ids_str = str(row_data[col_name])
                for target_id in target_ids_str.split(','):
                    target_id = target_id.strip()
                    if not target_id:
                        continue

                    target_node = self._find_node_by_name(target_id)
                    if target_node is None:
                        # PANDAS TYPES COLUMNS, and a relation column with one
                        # blank cell becomes float64 — so `2` arrives as `2.0`
                        # and matches no node called "2". Measured by the
                        # csv↔xlsx parity test: the same data, the same mapping,
                        # one edge missing on the spreadsheet side.
                        #
                        # Retried ONLY where a warning was about to be emitted,
                        # so no import that works today can change.
                        target_node = self._find_node_by_name(
                            _as_integer_text(target_id))
                    if target_node:
                        src_id = source_node.node_id
                        tgt_id = target_node.node_id
                        stored_type = edge_type
                        symmetric = False
                        if canonicalize:
                            src_id, tgt_id, stored_type, symmetric = (
                                _canonical_relation(src_id, tgt_id, edge_type))
                        edge_id = f"{src_id}_{stored_type}_{tgt_id}"
                        # a symmetric relation has no canonical direction, so the
                        # two ways it can be written are deduplicated as an
                        # UNORDERED pair — the only case the deterministic id
                        # cannot collapse on its own
                        mirror_id = f"{tgt_id}_{stored_type}_{src_id}"
                        already = self.graph.find_edge_by_id(edge_id) or (
                            symmetric and self.graph.find_edge_by_id(mirror_id))
                        if not already:
                            try:
                                self.graph.add_edge(edge_id, src_id, tgt_id,
                                                    stored_type)
                                edges_created += 1
                            except ValueError as e:
                                self.warnings.append(f"Edge warning: {e}")
                    else:
                        self.warnings.append(
                            f"Relation {edge_type}: target '{target_id}' not found for source '{source_name}'"
                        )

        logger.info(f"Stratigraphic relations: {edges_created} topological edges created")

    def _finish_relative_chronology(self, origin: str = "imported",
                                    derive: bool = True) -> None:
        """Close an import: the ORIGIN on the relative-chronology edges it
        added, then the derived relative chronology (connections 1.6.47).

        A table read from another software is ``imported``; the relation a
        table NAMES (is_after, has_same_time, changed_from) is the source's.
        Then, as E.D. asks for imported tables («si ricava»), the ``is_after``
        the physical relations imply and no chain already gives are added,
        marked ``derived`` — :func:`s3dgraphy.temporal.derive_relative_chronology`.
        """
        from ..temporal import derive_relative_chronology, mark_origin
        before = getattr(self, "_edges_before", set())
        mark_origin(self.graph, origin,
                    edges=[e for e in self.graph.edges if e.edge_id not in before])
        if derive:
            derive_relative_chronology(self.graph, write=True,
                                       warnings=self.warnings)

    def _process_epochs(self):
        """Second pass: create EpochNode objects from PERIOD/PHASE/SUBPHASE columns.

        Identifies columns with node_type: "EpochNode" in the mapping,
        creates unique EpochNode instances (deduplicated by name+start+end),
        and links them to stratigraphic nodes via 'has_first_epoch' edges.

        Called after all stratigraphic nodes are created (two-pass approach).
        """
        if not self.mapping:
            return

        if not hasattr(self, '_stored_rows') or not self._stored_rows:
            return

        # Identify epoch columns from mapping
        epoch_columns = []
        for col_name, col_config in self.mapping.get('column_mappings', {}).items():
            # MICRO-PT55 · a period that is a LINKED ENTITY is made by
            # _process_linked_entities, with the edge its mapping names
            if col_config.get('is_linked_entity'):
                continue
            if col_config.get('node_type') == 'EpochNode':
                epoch_columns.append(col_name)

        if not epoch_columns:
            return

        # Map epoch name columns to their START/END siblings
        epoch_config = {}
        for col in epoch_columns:
            start_col = f"{col}_START"
            end_col = f"{col}_END"
            epoch_config[col] = {'start': start_col, 'end': end_col}

        # Track created epochs to avoid duplicates
        created_epochs = {}  # key: "col_name_start_end" → EpochNode

        import uuid as uuid_mod
        from ..nodes.epoch_node import EpochNode as EpochNodeClass

        epochs_created = 0
        epoch_edges_created = 0

        for row_data in self._stored_rows:
            source_name = self._clean_value_for_ui(row_data.get(self._get_id_column(), ''))
            source_node = self._find_node_by_name(source_name)
            if not source_node:
                continue

            for epoch_col, config in epoch_config.items():
                if epoch_col not in row_data or self._is_invalid_id(row_data[epoch_col]):
                    continue

                epoch_name = self._clean_value_for_ui(row_data[epoch_col])
                if not epoch_name:
                    continue

                start_time = row_data.get(config['start'], None)
                end_time = row_data.get(config['end'], None)

                # Clean numeric values
                if self._is_invalid_id(start_time):
                    start_time = None
                if self._is_invalid_id(end_time):
                    end_time = None

                # Dedup key includes column name (PERIOD vs PHASE can have same name)
                epoch_key = f"{epoch_col}_{epoch_name}_{start_time}_{end_time}"

                if epoch_key not in created_epochs:
                    epoch_node = EpochNodeClass(
                        node_id=str(uuid_mod.uuid4()),
                        name=epoch_name,
                        start_time=float(start_time) if start_time is not None else None,
                        end_time=float(end_time) if end_time is not None else None,
                        description=f"{epoch_col}: {epoch_name}"
                    )
                    epoch_node.epoch_level = epoch_col.lower()  # "period", "phase", "subphase"
                    self.graph.add_node(epoch_node)
                    created_epochs[epoch_key] = epoch_node
                    epochs_created += 1

                # Link stratigraphic node to epoch via has_first_epoch
                epoch_node = created_epochs[epoch_key]
                edge_id = f"{source_node.node_id}_has_first_epoch_{epoch_node.node_id}"
                if not self.graph.find_edge_by_id(edge_id):
                    try:
                        self.graph.add_edge(edge_id, source_node.node_id,
                                          epoch_node.node_id, 'has_first_epoch')
                        epoch_edges_created += 1
                    except ValueError as e:
                        self.warnings.append(f"Epoch edge warning: {e}")

        logger.info(f"Epochs: {epochs_created} EpochNode created, {epoch_edges_created} has_first_epoch edges")