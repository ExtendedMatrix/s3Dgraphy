# s3Dgraphy/importer/pyarchinit_importer.py

import re
from typing import Dict, Any, List, Optional, Tuple
from .base_importer import BaseImporter, redact_dsn
import logging
import sqlite3
import os
from ..graph import Graph
from ..nodes.base_node import Node
from ..nodes.property_node import DEFINITION_PROPERTY, PropertyNode
from ..nodes.stratigraphic_node import StratigraphicNode

logger = logging.getLogger(__name__)


def _settings_of(mapping) -> Dict[str, Any]:
    """``source_settings`` or ``table_settings`` of a mapping (MICRO-PT68)."""
    from ..mappings.authoring import source_settings
    return source_settings(mapping or {}) or {}
from ..utils.utils import apply_legacy_kind, get_stratigraphic_node_class
from ..multigraph.multigraph import multi_graph_manager
from .. import documentation_checklist
from ..mappings import row_rules, source_lists, sub_units
from ..terms import clear_term
from . import table_records
from ..value_range import drop_range, set_range

# Conservative SQLite identifier whitelist: letters, digits, underscore.
# Used to guard table names and filter column names interpolated into
# query strings (values always go through paramstyle binding).
_SAFE_IDENT_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')

# Recognized connection URL prefixes for dialect detection.
_PG_URL_PREFIXES = ("postgresql://", "postgresql+psycopg2://",
                    "postgres://")
_SQLITE_URL_PREFIX = "sqlite:///"


class PyArchInitImporter(BaseImporter):
    def __init__(self, filepath: Optional[str] = None,
                 mapping_name: str = None, overwrite: bool = False,
                 existing_graph=None,
                 filters: Optional[Dict[str, Any]] = None,
                 *,
                 connection_url: Optional[str] = None,
                 footprints: Optional[bool] = None,
                 layer_url: Optional[str] = None):
        """
        Initialize pyArchInit importer with mapping configuration.

        Args:
            filepath: Path to a SQLite database (legacy / default path).
                Mutually exclusive with ``connection_url``. When given,
                it is internally promoted to ``sqlite:///<abspath>`` so
                downstream code uses a single URL-based representation.
            mapping_name: Name of the JSON mapping file to use.
            overwrite: If True, overwrites existing nodes.
            existing_graph: Existing graph instance to use.
                If None, creates new unregistered graph with temporary
                ID. The caller (EM-tools) is responsible for setting
                proper graph_id and registering it in
                MultiGraphManager.
            filters: Optional dict of {column_name: value} to restrict
                the imported rows. Combined with AND. Each column is
                whitelisted against the mapping's column_mappings, then
                bound as a parameterized SQL value — safe against
                injection. Placeholder syntax adapts to the dialect
                (``?`` on SQLite, ``%s`` on PostgreSQL).
            connection_url: SQLAlchemy-style connection URL. Mutually
                exclusive with ``filepath``. Supported schemes:
                ``sqlite:///<abspath>``,
                ``postgresql://user:pass@host:port/dbname`` (or the
                ``postgres://`` alias / ``postgresql+psycopg2://`` form).
                For PostgreSQL, ``psycopg2-binary`` must be installed
                (``pip install s3dgraphy[postgres]``); a friendly
                ``ImportError`` fires on first connection attempt if
                it isn't.
            footprints: read the GIS layers the mapping declares
                (``footprint_layers``) and write the FOOTPRINTS of the site,
                the areas, the saggi and the CUTS (never of a positive unit:
                its geometry is the proxy). ``None`` (default) follows the
                mapping; ``False`` skips them. See
                :mod:`.pyarchinit_footprints`; the counts are in
                ``self.footprint_report``.
            layer_url: the locator written on each layer resource — the
                address in a node's bucket when the caller has one; default
                the database's local path.

        Raises:
            ValueError: If both ``filepath`` and ``connection_url`` are
                given, if neither is given, or if ``connection_url``
                uses an unsupported scheme.
        """
        # Mutually exclusive + at-least-one validation.
        if filepath is not None and connection_url is not None:
            raise ValueError(
                "Pass either filepath= or connection_url=, not both."
            )
        if filepath is None and connection_url is None:
            raise ValueError(
                "Either filepath= or connection_url= is required."
            )

        # Resolve dialect + canonical URL + the path-or-URL string we
        # hand to BaseImporter as `filepath` (diagnostic-friendly).
        if filepath is not None:
            abs_path = os.path.abspath(filepath)
            self._dialect = "sqlite"
            self._connection_url = f"{_SQLITE_URL_PREFIX}{abs_path}"
            _base_filepath = filepath
        else:
            if connection_url.startswith(_PG_URL_PREFIXES):
                self._dialect = "postgres"
            elif connection_url.startswith(_SQLITE_URL_PREFIX):
                self._dialect = "sqlite"
            else:
                raise ValueError(
                    "Unsupported connection_url scheme: "
                    f"{redact_dsn(repr(connection_url))}. "
                    "Use sqlite:///<path>, postgresql://..., "
                    "or postgres://..."
                )
            self._connection_url = connection_url
            # BaseImporter uses filepath for diagnostics + abspath
            # normalization. SQLite URLs reduce to a real path; PG URLs
            # are passed through verbatim.
            if self._dialect == "sqlite":
                _base_filepath = connection_url[
                    len(_SQLITE_URL_PREFIX):
                ]
            else:
                _base_filepath = connection_url

        super().__init__(
            filepath=_base_filepath,
            mapping_name=mapping_name,
            overwrite=overwrite,
            filters=filters,
        )

        if existing_graph:
            # Use provided graph (EM_ADVANCED mode)
            self.graph = existing_graph
            self.graph_id = existing_graph.graph_id
            self._use_existing_graph = True
            # print(f"PyArchInitImporter: Using provided graph '{self.graph_id}'")
        else:
            # Create new UNREGISTERED graph (3DGIS mode)
            # Caller must set proper graph_id and register it
            self.graph = Graph(graph_id="temp_graph")
            self._use_existing_graph = False
            # print(f"PyArchInitImporter: Created new unregistered graph (caller must register)")

        # Structured list of rows whose stratigraphic node name could
        # not be matched in the host graph (only meaningful in
        # enriching mode). Each entry is ``{"key_id": str, "payload":
        # dict}``. Neutral data exposed to any caller; the EMtools
        # Hybrid-C adapter maps it to graph.attributes['aux_orphans'].
        self.orphans = []
        #: MICRO-PT78 · the persons this import merged into an author by ORCID
        #: (person_identity.merge_on_import): [{entity, entity_name, author,
        #: author_name, orcid}]
        self.persons_merged: List[Dict[str, Any]] = []
        #: MICRO-PYA9 · unit → the entries of its documentation checklist kept
        #: as working notes, neither a yes nor a reference
        self.checklist_notes: Dict[str, List[str]] = {}
        #: MICRO-PYA11 · type of row (DOC, Extractor, Combinar…) → how many
        #: entries of its checklist make nothing: it admits no document
        self.checklist_aside: Dict[str, int] = {}

        #: MICRO-PYA5 · the lists of the source in SKOS, opened at the first
        #: column that names one
        self._list_lookup: Optional[source_lists.Lookup] = None
        # (sito, area, us) → node id of every row imported or enriched: the
        # key a pyArchInit layer (pyunitastratigrafiche) names a unit by
        self._unit_index: Dict[Tuple[str, str, str], str] = {}
        #: (sito, area, us, unita_tipo) → node id of every row imported or
        #: enriched: the projector's way from a row to its node (27 Nov 2026)
        self.row_index: Dict[Tuple[str, str, str, str], str] = {}
        self._sites_seen: set = set()
        self._footprints = footprints
        self._layer_url = layer_url
        self.footprint_report: Optional[Dict[str, Any]] = None
        # 15 Nov 2026 · every row CLASSIFIED (unit_numbers): a unit, not a
        # unit (with the class its code names), or ambiguous — counted here
        # and said in the warnings. Nothing is written on the node: the
        # unit's number is read from its NAME (E.D., 12 Nov 2026).
        from .unit_numbers import new_report
        self.numbering_report: Dict[str, Any] = new_report()

        self.validate_mapping()

    # ------------------------------------------------------------------
    # Backend abstraction (#9 multi-backend)
    # ------------------------------------------------------------------
    def _connect(self):
        """Open a DB-API 2 connection for the active dialect.

        Returns a connection that the caller must close. For SQLite,
        uses the stdlib ``sqlite3``. For PostgreSQL, uses
        ``psycopg2`` and raises a friendly ``ImportError`` if the
        extras are missing.
        """
        if self._dialect == "sqlite":
            return sqlite3.connect(self.filepath)
        # PostgreSQL path. Probe psycopg2 lazily so SQLite-only
        # callers never pay the import cost (and don't need the wheel).
        try:
            import psycopg2  # noqa: F401
        except ImportError as e:  # pragma: no cover
            raise ImportError(
                "PostgreSQL backend requires psycopg2-binary. "
                "Install via: pip install s3dgraphy[postgres]"
            ) from e
        import psycopg2
        return psycopg2.connect(self._psycopg2_dsn())

    def _psycopg2_dsn(self) -> str:
        """Normalize the connection URL for ``psycopg2.connect()``.

        ``psycopg2`` doesn't understand SQLAlchemy-style driver
        suffixes (e.g. ``postgresql+psycopg2://``): it parses the
        scheme literally and rejects the ``+psycopg2`` part with
        "invalid dsn". The write side of the bridge
        (``s3dgraphy.sync`` via SQLAlchemy) naturally produces those
        URLs, so a caller wiring the *same* connection string into
        both the read side (here) and the write side would otherwise
        hit a silent failure on the read.

        Stripping the ``+<driver>`` token lets one URL flow into both
        without every caller having to know the dialect-prefix
        convention. ``postgresql+psycopg2://`` → ``postgresql://`` and
        ``postgres+psycopg2://`` → ``postgres://`` — both accepted by
        psycopg2. Plain ``postgresql://`` / ``postgres://`` pass
        through untouched.
        """
        url = self._connection_url
        scheme, sep, rest = url.partition("://")
        if sep and "+" in scheme:
            scheme = scheme.split("+", 1)[0]
            return f"{scheme}://{rest}"
        return url

    def _qmark(self) -> str:
        """Parameter placeholder for the active dialect (``?`` / ``%s``)."""
        return "?" if self._dialect == "sqlite" else "%s"

    def _resolve_node_name(self, row_dict: Dict[str, Any], id_column: str) -> str:
        """Compose the human-readable node name for ``row_dict``.

        When the mapping declares ``table_settings.node_name_template``
        (1.6+), the template is interpreted as a Python str.format-style
        string with ``{column_name}`` placeholders. Each placeholder is
        substituted with the corresponding row value.

        Empty / ``None`` components are **omitted** from the composite
        name and the resulting double-dots are collapsed to single
        dots, with leading/trailing dots stripped — so a template
        ``{area}.{unita_tipo}.{us}`` against a row with
        ``area='A', unita_tipo='', us='101'`` yields ``'A.101'``,
        not ``'A..101'``.

        If no template is declared, fall back to the pre-1.6 behaviour:
        ``str(row_dict[id_column])``.
        """
        settings = _settings_of(getattr(self, 'mapping', None))
        # MICRO-PT94 · grammar 1.9: ``name_compose`` (a composition: parts,
        # separator falling with an empty part, first non-empty, case, zeros,
        # substitutions) wins over the template; its ``site_code`` part is the
        # code given at import (``compose_params``), empty when none was given
        spec = settings.get('name_compose')
        if isinstance(spec, dict):
            from ..mappings import compose as _compose
            composed = _compose.value(spec, row_dict,
                                      getattr(self, 'compose_params', None) or {})
            return composed or str(row_dict[id_column])
        template = settings.get('node_name_template')
        if not template:
            return str(row_dict[id_column])

        def _resolve(match):
            col = match.group(1)
            value = row_dict.get(col)
            if value is None:
                return ''
            text = str(value).strip()
            return text  # may be '' — collapsed below

        composed = re.sub(r"\{(\w+)\}", _resolve, template)
        # Collapse runs of separator dots created by empty components,
        # then strip leading/trailing dots.
        composed = re.sub(r"\.{2,}", ".", composed)
        composed = composed.strip(".")
        # If every component was empty, fall back to the bare id value
        # (defensive — better an ambiguous bare-id node than an empty
        # name that would silently collide across rows).
        if not composed:
            return str(row_dict[id_column])
        return composed

    def _settings(self) -> Dict[str, Any]:
        """The mapping's source block: ``source_settings`` (the generalised
        schema an editor writes — EMStudio's mapper) or ``table_settings``
        (every mapping before it). MICRO-PT68: a mapping written from scratch
        in the mapper on a SQLite table was refused («Table name not
        specified») because only ``table_settings`` was read."""
        return _settings_of(getattr(self, 'mapping', None))

    def process_row(self, row_dict: Dict[str, Any]) -> Optional[Node]:
        """Process a row from pyArchInit database"""
        self._fill_also(row_dict)          # MICRO-PT85 · grammar 1.8 (also)
        if table_records.is_records(self.mapping):
            # MICRO-PYA2 · a table that is not the units': a row is a record of
            # the class its id column names, never a stratigraphic unit
            return table_records.process(self, row_dict)
        try:
            # 1️⃣ Get ID column and convert if numeric
            id_column = self._get_id_column()
            if isinstance(row_dict.get(id_column), (int, float)):
                row_dict[id_column] = str(row_dict[id_column])

            # Compose node name: honor table_settings.node_name_template
            # (1.6+) when present, otherwise fall back to the bare id
            # value. Empty / None components are omitted from the
            # composite name.
            node_name = self._resolve_node_name(row_dict, id_column)
            # MICRO-PT94 · the label only makes a unit UNIQUE: two rows (two
            # keys of us_table) with one label are said, never renumbered
            duplicate = self._note_label(node_name, row_dict)
            
            # print(f"\n=== Processing pyArchInit row ===")
            # print(f"Node name from DB: {node_name}")
            
            # 2️⃣ Check if we're enriching existing graph
            is_enriching_existing = self._use_existing_graph and len(self.graph.nodes) > 0
            # print(f"Enriching existing graph: {is_enriching_existing}")
            
            # 3️⃣ Try to find existing node by NAME (not ID!)
            existing_node = self._find_node_by_name(node_name)
            if duplicate and not is_enriching_existing:
                # a unit this import made from ANOTHER row: two units, never
                # one — the second keeps its own node (the label is said twice)
                existing_node = None
            
            if existing_node:
                # ✅ Node found in existing graph: only add properties
                # print(f"✓ Found existing node: {existing_node.name} (ID: {existing_node.node_id})")
                # print(f"  → Adding properties to existing node")
                
                # Get description from mapping
                desc_column = self._get_description_column()
                description = row_dict.get(desc_column) if desc_column else None
                
                # Update description if overwrite is enabled
                if self.overwrite and description:
                    existing_node.description = str(description)
                
                # Process properties for existing node, then enrich it with
                # the row's spatial / temporal / documentary / authorship
                # context. Enriching mode (EM_ADVANCED) attaches pyArchInit
                # memberships onto the matched host EM node, not just flat
                # properties.
                self._process_pyarchinit_properties(row_dict, existing_node)
                self._process_memberships(row_dict, existing_node)
                self._index_unit(row_dict, existing_node)
                self._number_unit(row_dict, existing_node)
                return existing_node
                
            elif is_enriching_existing:
                # ❌ Enriching mode but node not found → SKIP this row
                warning_msg = f"Node '{node_name}' not found in existing graph - SKIPPED"
                self.warnings.append(warning_msg)
                # …and on the list the report reads, beside the richer `orphans`
                # below: `unmatched` is the same fact in the shape every importer
                # answers in, so "which rows found nothing" has ONE answer
                # whatever the source was (base_importer.__init__).
                if node_name not in self.unmatched:
                    self.unmatched.append(node_name)
                # Record the orphan as neutral data. The EMtools
                # Hybrid-C adapter promotes these into
                # graph.attributes['aux_orphans']; other consumers
                # (CLI, headless viewers) can inspect self.orphans
                # directly.
                self.orphans.append({
                    "key_id": node_name,
                    "payload": {"source": "pyarchinit",
                                "row": dict(row_dict)},
                })
                return None
                
            else:
                # ✅ Creating new graph → create new stratigraphic node
                # print(f"✓ Creating new stratigraphic node: {node_name}")
                
                # Get description from mapping
                desc_column = self._get_description_column()
                description = row_dict.get(desc_column) if desc_column else "pyarchinit element"
                # Get node type from id column mapping
                id_col_config = self.mapping['column_mappings'][id_column]
                strat_type = id_col_config.get('node_type', 'US')
                _ut = str(row_dict.get('unita_tipo') or '').strip()
                # 27 Nov 2026 (E.D.: what a row says is nodes and edges, not
                # node.data) · the row's own unita_tipo DECIDES THE CLASS:
                # a USVs row is a StructuralVirtualStratigraphicUnit, an SF a
                # SpecialFindUnit, a CON a ContinuityNode, a Combinar a
                # CombinerNode… Measured on pyArchInit's demo: every row but
                # the two voids came in as a StratigraphicUnit and only
                # data.unita_tipo told a USVs from a US — so a reader of the
                # em.json (EMStudio, Heriverse) saw 51 US. The code that the
                # class does not say back (a localized SU / SE, a code with
                # no class) is kept as the node's ``source_code``.
                node_class, extra = self._class_of_row(_ut, strat_type)
                if row_rules.is_empty(description):
                    description = self._definition_as_description(
                        row_dict, node_class) or description

                # Create new node. Identity: if a column is flagged
                # ``is_passthrough`` (e.g. node_uuid / EMid, UUID v7), carry its
                # value into node_id so export->edit->re-import is idempotent;
                # otherwise mint a fresh UUID (legacy behaviour).
                import uuid
                pt_col = self._get_passthrough_column()
                pt_val = row_dict.get(pt_col) if pt_col else None
                node_id = (str(pt_val).strip()
                           if pt_val is not None and str(pt_val).strip()
                           else str(uuid.uuid4()))
                new_node = node_class(
                    node_id=node_id,
                    name=node_name,
                    description=self._description_of(description),
                    **extra
                )
                # the row's own unita_tipo says the genre (USM, USR, USS…):
                # the mapping's node_type is the class, always 'US' here.
                # Measured 1.6.13: before, only the mapping's type was read,
                # and a USM row from SQLite came in as a plain US.
                apply_legacy_kind(new_node, _ut or strat_type)
                self._keep_source_code(new_node, _ut)
                # a DOC row's file is the document's own address (doc_usv):
                # the document itself, never a second one beside it
                if type(new_node).__name__ == 'DocumentNode':
                    _file = str(row_dict.get('doc_usv') or '').strip()
                    if _file and not getattr(new_node, 'url', None):
                        new_node.url = _file
                
                self.graph.add_node(new_node)
                # print(f"  → Node created with ID: {new_node.node_id}")

                # Process properties for new node, then attach all
                # non-property memberships (location / epoch / document /
                # author).
                self._process_pyarchinit_properties(row_dict, new_node)
                self._process_memberships(row_dict, new_node)
                self._index_unit(row_dict, new_node)
                self._number_unit(row_dict, new_node)
                return new_node

        except KeyError as e:
            self.warnings.append(f"Missing required column: {str(e)}")
            raise

    #: MICRO-PT94 · the keys of the row a label is said for
    _LABEL_KEY = ("sito", "area", "settore", "unita_tipo", "us")

    def _note_label(self, label: str, row_dict: Dict[str, Any]) -> bool:
        """Remember which row made ``label``; ``True`` when another row
        (another key of us_table) made it first — a duplicate label."""
        rows = self.__dict__.setdefault("label_rows", {})
        key = {k: str(row_dict.get(k) if row_dict.get(k) is not None else "").strip()
               for k in self._LABEL_KEY}
        seen = rows.setdefault(str(label), [])
        if key in seen:
            return False
        seen.append(key)
        return len(seen) > 1

    def label_duplicates(self) -> List[Dict[str, Any]]:
        """MICRO-PT94 · ``[{label, rows: [{sito, area, settore, unita_tipo,
        us}]}]`` — the labels more than one row of this import produced. The
        import does not renumber nor invent: the list is what a person reads."""
        from ..mappings.compose import duplicates
        return duplicates(self.__dict__.get("label_rows") or {})

    #: the unita_tipo that make their own class (the two voids, POL6)
    _VOID_TYPES = ("USN", "USNt")

    #: the paradata rows of us_table and their classes (27 Nov 2026)
    _PARADATA_ROW_CLASSES = {
        "DOC": ("..nodes.document_node", "DocumentNode"),
        "Combinar": ("..nodes.combiner_node", "CombinerNode"),
        "Extractor": ("..nodes.extractor_node", "ExtractorNode"),
        "property": ("..nodes.property_node", "PropertyNode"),
    }

    def _class_of_row(self, unita_tipo: str, strat_type: str):
        """``(class, extra constructor kwargs)`` for a row of *unita_tipo*.

        The paradata codes give their paradata class; a stratigraphic code
        (localized US / USM codes read through their canonical form) gives
        its stratigraphic class; an unknown or empty code gives the mapping's
        class (``US``). ``CON`` is the continuity node (``BR``)."""
        import importlib
        from ..rapporti import canonical_unita_tipo
        if unita_tipo in self._PARADATA_ROW_CLASSES:
            mod, cls = self._PARADATA_ROW_CLASSES[unita_tipo]
            klass = getattr(importlib.import_module(mod, __package__), cls)
            extra = {"property_type": "string"} if cls == "PropertyNode" else {}
            return klass, extra
        code = canonical_unita_tipo(unita_tipo) if unita_tipo else strat_type
        if code == "CON":
            code = "BR"
        from ..utils.utils import STRATIGRAPHIC_CLASS_MAP
        from ..nodes.stratigraphic_node import KIND_OF_CODE
        if code in STRATIGRAPHIC_CLASS_MAP or code in KIND_OF_CODE:
            return get_stratigraphic_node_class(code), {}
        return get_stratigraphic_node_class(strat_type), {}

    def _link_allowed(self, node: Node, target_type: str, edge_type: str) -> bool:
        """Whether the connections datamodel lets *edge_type* go from *node*
        to a *target_type*. A paradata row (Combinar, Extractor, property)
        has no ``has_property`` nor ``survive_in_epoch`` (27 Nov 2026):
        Graph.add_edge would have turned them into generic connections —
        counted in the warnings instead, once per row and edge."""
        if Graph.validate_connection(getattr(node, "node_type", None),
                                     target_type, edge_type):
            return True
        said = self.__dict__.setdefault("_not_linked", set())
        key = (node.node_id, edge_type)
        if key not in said:
            said.add(key)
            self.warnings.append(
                f"'{node.name}' ({type(node).__name__}): its row's "
                f"{edge_type} not linked — the datamodel has no {edge_type} "
                f"out of a {type(node).__name__}")
        return False

    @staticmethod
    def _keep_source_code(node: Node, unita_tipo: str) -> None:
        """Keep the row's code on the node when its class (and kind) do not
        say it back: a localized ``SU`` / ``SE`` / ``UE`` / ``ΣΜ`` US, a code
        the library has no class for — and pyArchInit's ``CON``, whose node
        is the EM continuity node, EM code ``BR`` (E.D., 27 Nov 2026).
        ``source_code`` is the node element the masonry / coating codes
        already used (datamodel 1.6.13), widened to every unit in 1.6.57."""
        from ..unit_row import keeps_source_code
        if keeps_source_code(node, unita_tipo):
            node.source_code = unita_tipo

    @staticmethod
    def _description_of(description: Any) -> str:
        """The unit's description: the row's ``descrizione`` (mapping 1.6.12;
        ``d_stratigrafica`` until 1.6.11). An empty one stays empty — it was
        written «None» (27 Nov 2026)."""
        if description is None:
            return ""
        return str(description)

    def _definition_as_description(self, row_dict: Dict[str, Any], node_class) -> Any:
        """MICRO-PYA1 · a paradata row (a document, a combiner…) can hold no
        property, so no ``definition``: when its description column is empty,
        the definition's column is its description, as it was until 1.6.11."""
        if Graph.validate_connection(getattr(node_class, "node_type", None),
                                     "property", "has_property"):
            return None
        for col, config in (self.mapping.get('column_mappings') or {}).items():
            if (row_rules.makes_property(config) and "property_part" not in config
                    and str(config.get("property_name")).lower() == DEFINITION_PROPERTY):
                return row_dict.get(col)
        return None

    def _columns_for(self, node: Node) -> Dict[str, Any]:
        """The mapping's columns as a unit of this kind reads them
        (``by_unit_kind``: a wall's ``quad_par`` is its face, not a square) and
        as one of its type does (``when_unit_type``: the length of a wall)."""
        return row_rules.columns_of_unit(self.mapping.get('column_mappings') or {}, node)

    def _number_unit(self, row_dict: Dict[str, Any], node: Node) -> None:
        """The row CLASSIFIED (15 Nov 2026, unit_numbers): ``unita_tipo`` and
        ``us`` say whether it is a unit (the mapping's node_type when the row
        has no code), not a unit, or cannot be told. Nothing is written on the
        node — the number is in the NAME the template made (``1.US2``), the
        identifier (E.D., 12 Nov 2026: no ``data.us``). What is not a unit, or
        ambiguous, is said in ``numbering_report`` and in the warnings."""
        from .unit_numbers import number_of, record
        id_column = self._get_id_column()
        code = (str(row_dict.get('unita_tipo') or '').strip()
                or self.mapping['column_mappings'][id_column].get('node_type', 'US'))
        verdict = number_of(code, row_dict.get(id_column))
        label = str(getattr(node, "name", "") or "")
        record(self.numbering_report, label, verdict)
        if verdict["status"] == "numbered":
            return
        if verdict["status"] == "not_unit":
            self.warnings.append(
                f"'{label}': unita_tipo '{verdict['code']}' names "
                f"{verdict['class']} (not a unit): no unit number "
                f"(the node is still a {type(node).__name__})")
        else:
            self.warnings.append(f"'{label}': no unit number, {verdict['reason']}")

    def _index_unit(self, row_dict: Dict[str, Any], node: Node) -> None:
        key = tuple(str(row_dict.get(c) if row_dict.get(c) is not None else "").strip()
                    for c in ("sito", "area", "us"))
        self._unit_index[key] = node.node_id
        # the ROW's node, by the UNIQUE key of us_table (sito, area, us,
        # unita_tipo): (sito, area, us) alone names two units when a Combinar
        # 900 and a US 900 share the area (#40)
        self.row_index[key + (str(row_dict.get("unita_tipo") or "").strip(),)] = node.node_id
        if key[0]:
            self._sites_seen.add(key[0])

    def _footprint_sites(self) -> set:
        """The sites whose features are read: the filter's, else the rows'."""
        f = (self.filters or {}).get("sito")
        return {str(f).strip()} if f else set(self._sites_seen)

    def _read_footprints(self, conn) -> None:
        cfg = self.mapping.get("footprint_layers")
        if self._footprints is False or not cfg or cfg.get("enabled") is False:
            return
        from .pyarchinit_footprints import FootprintReader
        try:
            self.footprint_report = FootprintReader(
                self, conn, cfg, layer_url=self._layer_url).run()
        except Exception as e:  # noqa: BLE001 — the rows are imported; the drawings are extra
            logger.warning("pyArchInit footprints not read", exc_info=True)
            self.warnings.append(f"Footprints not read: {redact_dsn(e)}")
            return
        r = self.footprint_report
        self.warnings.append(
            f"Footprints: {r['site_with_footprint']} site, {r['places_with_footprint']} "
            f"places, {r['cuts_with_footprint']} cuts; {r['positive_units_excluded']} "
            f"positive-unit polygons left to the proxy; {r['layers_registered']} layers")
        self.warnings += r["warnings"]

    def _process_pyarchinit_properties(self, row_dict: Dict[str, Any], strat_node: Node,
                                       columns: Optional[Dict[str, Any]] = None):
        """
        Process property columns for a stratigraphic node.
        Only creates properties if they have non-empty values.
        ``columns``: the ones of a sub-unit of the row (MICRO-PYA10).
        """
        # print(f"\n  Processing properties for node: {strat_node.name}")
        if not self._link_allowed(strat_node, "property", "has_property"):
            return
        
        # MICRO-PT68 · the PropertyNode carries its QUALE as property_type
        # (the id of em_qualia_types.json: «Construction Technique» →
        # construction_technique), so the CIDOC class resolves exactly — the
        # resolver lowercases but does not turn spaces into underscores, and
        # «Conservation State» found no class. The node's id and name stay
        # the mapping's property_name (ids already in rooms do not move).
        from ..mappings.contract import known_property_names
        quale_of = known_property_names()
        # MICRO-PYA1 · the rules of the file (two limits of one value, the
        # description of a property, a cell that is a list, an arrival by the
        # unit's kind) are read by row_rules, the same for the way back. A
        # property is made only for a cell that says something; a 0 is a value.
        own = None
        columns, to_concepts = columns or self._columns_for(strat_node), []
        for item in row_rules.property_rows(columns, row_dict):
            listed = columns.get(item["column"])
            property_id = f"{strat_node.node_id}_{item['suffix']}"
            if item["range"] and item["value"] is not None and item["column"]:
                # MICRO-ENZ1 · a single value and its limits in one row (quota_abs
                # beside quota_min_abs / quota_max_abs): the limits are read,
                # the value stays in the database, and it is said
                same = self.__dict__.setdefault("value_and_limits", {})
                same[item["column"]] = same.get(item["column"], 0) + 1
            existing_prop = self.graph.find_node_by_id(property_id)
            if (existing_prop is None and self._use_existing_graph
                    and item["name"].lower() == DEFINITION_PROPERTY):
                # the host's unit may have its definition already: one, not two
                if own is None:
                    own = self.graph.get_property_nodes_for_node(strat_node.node_id)
                existing_prop = next((p for p in own if str(
                    getattr(p, "property_type", "") or p.name).lower()
                    == DEFINITION_PROPERTY), None)
            if existing_prop is not None:
                if self.overwrite:
                    drop_range(existing_prop)
                    was = existing_prop.value
                    self._write_property(existing_prop, item)
                    if item["value"] is not None:
                        if existing_prop.value != was:
                            clear_term(existing_prop, self.graph)    # the concept of the older word
                        to_concepts.append((existing_prop, listed, item["value"]))
                continue
            property_node = PropertyNode(
                node_id=property_id, name=item["name"],
                description=item["value"] or "", value=item["value"] or "",
                property_type=quale_of.get(item["name"].lower(), item["name"]),
                data={"unit": item["unit"]} if item.get("unit") else None)
            self._write_property(property_node, item)
            to_concepts.append((property_node, listed, item["value"]))
            self.graph.add_node(property_node)
            edge_id = f"{strat_node.node_id}_has_property_{property_id}"
            if not self.graph.find_edge_by_id(edge_id):
                self.graph.add_edge(
                    edge_id=edge_id, edge_source=strat_node.node_id,
                    edge_target=property_id, edge_type="has_property")
        # MICRO-PYA5 · the word chosen from a list, tied to its concept
        if any(source_lists.scheme_of(c) for _p, c, _w in to_concepts):
            if self._list_lookup is None:
                self._list_lookup = source_lists.Lookup()
            self._list_lookup.row(to_concepts, self.graph)

    @property
    def list_report(self) -> Dict[str, Dict[str, Any]]:
        """``{scheme: {code, name, found, unknown, ambiguous, absent}}`` — the
        values of the columns with a list, by what became of them."""
        return self._list_lookup.report if self._list_lookup else {}

    @staticmethod
    def _write_property(prop: PropertyNode, item: Dict[str, Any]) -> None:
        """What a row says of one property: its value (mirrored in the
        description), its limits, or its own description."""
        if item["value"] is not None:
            prop.value = item["value"]          # the description follows it
        if item["description"] is not None:
            # an interpretation with no definition is read as the definition:
            # a PropertyNode mirrors its description into an empty value
            prop.description = item["description"]
        if item["range"]:
            set_range(prop, **item["range"])

    def _get_passthrough_column(self) -> Optional[str]:
        """Column whose value becomes the node_id (identity passthrough).

        A mapping column flagged ``"is_passthrough": true`` carries a stable
        external id (pyArchInit ``node_uuid`` == s3dgraphy ``EMid``, UUID v7)
        straight into ``node_id`` so export -> edit -> re-import is idempotent
        instead of minting a fresh uuid4 each run.
        """
        for col_name, col_config in self.mapping.get('column_mappings', {}).items():
            if col_config.get('is_passthrough', False):
                return col_name
        return None

    def _process_location_memberships(self, row_dict: Dict[str, Any], strat_node: Node):
        """Columns flagged ``node_type == 'LocationNodeGroup'`` become ONE shared
        :class:`LocationNodeGroup` each (deduped by kind+value across rows), linked
        from ``strat_node`` via an ``is_in_location`` edge.

        A sector/area is an identitary place (CIDOC E53 Place), not a per-row
        string property: N US in 'Sector 1' point at a single LocationNodeGroup,
        not N copies. See mappings/pyarchinit/pyarchinit_us_mapping.json.
        """
        from ..nodes.group_node import LocationNodeGroup

        valid_kinds = getattr(
            LocationNodeGroup, "VALID_KINDS", ("toponym", "study", "functional"))
        for col_name, col_config in self._columns_for(strat_node).items():
            if col_config.get('node_type') != 'LocationNodeGroup':
                continue
            value = row_dict.get(col_name, '')
            if not (value and str(value).strip()):
                continue
            kind = col_config.get('location_kind', 'study')
            if kind not in valid_kinds:
                self.warnings.append(
                    f"location_kind '{kind}' for column '{col_name}' not in "
                    f"{valid_kinds}; falling back to 'study'.")
                kind = 'study'
            loc_name = str(value).strip()
            # Dedup across rows, but keep distinct location dimensions: area "1"
            # and settore "1" are different places that merely share a label, so
            # the source column is part of the identity (not just kind+value).
            loc_id = f"loc::{col_name}::{kind}::{loc_name}"
            if self.graph.find_node_by_id(loc_id) is None:
                loc = LocationNodeGroup(
                    node_id=loc_id, name=loc_name, kind=kind,
                    description=col_config.get('description', ''))
                # nodes 1.6.43 · a place says its level, so a reader (a map,
                # a context box) tells a saggio from an area without parsing
                # an id. Mapping 1.6.8 (E.D., 27 Nov 2026): the level is the
                # key of em-place-level the mapping gives (place_level:
                # quad_par → quadrato, ambient → ambiente), not the column's
                # name; a mapping without it: the column, on a study place.
                # The id keeps the column (loc::<column>::…): ids published
                # since dev143 stay stable.
                level = col_config.get('place_level')
                if level:
                    loc.attributes['level'] = str(level)
                elif kind == 'study':
                    loc.attributes['level'] = col_name
                self.graph.add_node(loc)
            edge_id = f"{strat_node.node_id}_is_in_location_{loc_id}"
            if not self.graph.find_edge_by_id(edge_id):
                self.graph.add_edge(
                    edge_id=edge_id, edge_source=strat_node.node_id,
                    edge_target=loc_id, edge_type="is_in_location")

    # ------------------------------------------------------------------
    # Tier-2 memberships (epoch / document / author) — mirror the
    # location handler above. Each is independent, deduplicates its shared
    # targets across rows, and links them from the stratigraphic node with
    # the appropriate semantic edge. See _tier2_pending_handlers in
    # mappings/pyarchinit/pyarchinit_us_mapping.json and issue #26.
    # ------------------------------------------------------------------

    #: The answers of the 'documentazione' checklist that are a yes, folded
    #: (``documentation_checklist.fold``): the one list, not a copy of it.
    _AFFIRMATIVE = documentation_checklist.YES_WORDS

    @staticmethod
    def _slug(text: Any) -> str:
        """Id-safe slug: lowercase alphanumeric runs joined by '_'.

        Used to fold a person name or documentation label into a stable,
        readable node-id fragment (``Luca Mandolesi`` -> ``luca_mandolesi``).
        """
        return re.sub(r'[^a-z0-9]+', '_', str(text).strip().lower()).strip('_')

    @staticmethod
    def _norm_code(value: Any) -> str:
        """Canonicalize a period/phase code so the values SQLite returns
        from the periodizzazione table compare equal to those in us_table.

        pyArchInit's ``fase`` column has NUMERIC affinity, so SQLite hands
        back ``int 2`` for ``'2'`` and ``float 2.1`` for the sub-phase
        ``'2.1'``, while us_table (TEXT affinity) keeps ``'2'`` / ``'2.1'``
        as strings. Both sides are folded to one canonical token:

          - ``2`` / ``'2'`` / ``2.0`` / ``'02'``  -> ``'2'``   (integer-valued)
          - ``2.1`` / ``'2.1'`` / ``'2.10'``       -> ``'2.1'`` (genuine sub-phase)
          - ``'A'`` / ``'II'``                      -> ``'A'`` / ``'II'`` (non-numeric)

        Integer-valued forms collapse together, but a real sub-phase must
        NOT collapse onto its integer period: ``'2.1'`` and ``'2'`` are
        different phases of period 2 with different time spans.
        """
        if value is None:
            return ""
        s = str(value).strip()
        if not s:
            return ""
        try:
            f = float(s)
        except (TypeError, ValueError):
            return s  # non-numeric code (e.g. 'A') — keep as-is
        # repr() gives the shortest round-trip float text, so the float
        # SQLite returns and the string us_table stores map identically
        # ('2.10' and 2.1 both -> '2.1').
        return str(int(f)) if f.is_integer() else repr(f)

    @staticmethod
    def _coerce_time(value: Any) -> Optional[int]:
        """Coerce a chronology value to an integer year, or None.

        Negative values (BC years) are preserved; empty / non-numeric
        values return None so the caller can skip an EpochNode that lacks a
        usable time span.
        """
        if value is None:
            return None
        s = str(value).strip()
        if not s:
            return None
        try:
            return int(float(s))
        except (ValueError, TypeError):
            return None

    def _process_memberships(self, row_dict: Dict[str, Any], strat_node: Node):
        """Attach every non-property membership to ``strat_node``.

        Centralizes the wiring so the new-node and the enriching
        (node-found) branches of :meth:`process_row` stay in lock-step:
        a pyArchInit row contributes its spatial, temporal, documentary
        and authorship context in both modes, not only when minting a new
        node.
        """
        self._process_location_memberships(row_dict, strat_node)
        self._process_epoch_memberships(row_dict, strat_node)
        self._process_document_memberships(row_dict, strat_node)
        self._process_author_memberships(row_dict, strat_node)
        self._process_sample_memberships(row_dict, strat_node)
        self._process_group_memberships(row_dict, strat_node)
        self._process_unit_entities(row_dict, strat_node)
        sub_units.make(self, row_dict, strat_node)
        own = self._columns_for(strat_node)
        # MICRO-PYA12 · one measure, two columns: the fallback is read, not lost
        fallback = {o for cfg in own.values() if isinstance(cfg, dict)
                    for o in cfg.get(row_rules.SAME_MEASURE) or ()}
        self._not_of_this_type(strat_node, row_dict, {
            c: cfg for c, cfg in (self.mapping.get('column_mappings') or {}).items()
            if c not in own and c not in fallback})
        for read, other in row_rules.same_measure_conflicts(own, row_dict):
            code = row_rules.type_of(strat_node) or '?'
            said = self.__dict__.setdefault('same_measure', {})
            said[(read, other, code)] = said.get((read, other, code), 0) + 1
        self._count_excluded(row_dict)

    def _process_unit_entities(self, row_dict: Dict[str, Any], strat_node: Node) -> None:
        """MICRO-PYA10 · a column whose value is a CIDOC entity of its own
        (``soprintendenza``: a group, E74) makes or finds it and links the unit
        to it, as the other tables' columns do. Until then the units' table
        accepted such a column when it validated, and made nothing of it."""
        if self.__dict__.get('_entities_of') is not self.mapping:
            from ..mappings.authoring import linked_columns
            self._entities_of, self._entity_columns = self.mapping, linked_columns(self.mapping)
        if not self._entity_columns:
            return
        own = self._columns_for(strat_node)
        mine = {c: cfg for c, cfg in self._entity_columns.items() if c in own}
        # MICRO-PYA12 · `link_from_act`: the link leaves from the unit's act of
        # that kind (P14 from the excavation, E7), found or made — the unit is
        # not an activity
        by_act: Dict[str, Dict[str, Any]] = {}
        for c, cfg in list(mine.items()):
            if cfg.get('link_from_act'):
                by_act.setdefault(cfg['link_from_act'], {})[c] = mine.pop(c)
        self._process_linked_entities(row_dict, strat_node, mine)
        for kind, columns in by_act.items():
            if not any(not self._is_invalid_id(row_dict.get(c)) for c in columns):
                continue
            act = self._unit_act(strat_node, kind, row_dict)
            if act is not None:
                self._process_linked_entities(row_dict, act, columns)

    def _unit_act(self, strat_node: Node, kind: str, row_dict: Dict[str, Any]):
        """The unit's act of *kind* (``is_in_activity``, ``data.act_kind``): the
        one the persons' columns made, or a new one (:meth:`_act_of`)."""
        for e in self.graph.edges:
            if e.edge_type == "is_in_activity" and e.edge_source == strat_node.node_id:
                act = self.graph.find_node_by_id(e.edge_target)
                if act is not None and (getattr(act, 'data', None) or {}).get('act_kind') == kind:
                    return act
        if not self._link_allowed(strat_node, "ActivityNodeGroup", "is_in_activity"):
            return None
        site = str(row_dict.get('sito') or '').strip()
        return self.graph.find_node_by_id(self._act_of(strat_node, kind, site, None, None, None))

    def _linked_entity_id(self, value: str, node_class, cidoc_class=None) -> Optional[str]:
        """An entity the units name has a stable id: projecting the same table
        again gives the same node. The records keep the ids they had."""
        if table_records.is_records(self.mapping):
            return None
        return f"entity::{cidoc_class or node_class.__name__}::{value}"

    def _not_of_this_type(self, node: Node, row_dict: Dict[str, Any],
                          columns: Dict[str, Any]) -> None:
        """MICRO-PYA10 · the columns with a value that are not of a unit of this
        type (``when_unit_type``): not read, counted, said at the end."""
        code = None
        for col in columns:
            if not row_rules.is_empty(row_dict.get(col)) and not str(col).startswith('_'):
                code = code or row_rules.type_of(node) or '?'
                said = self.__dict__.setdefault('not_of_type', {})
                said[(col, code)] = said.get((col, code), 0) + 1

    def _count_excluded(self, row_dict: Dict[str, Any]) -> None:
        """MICRO-PT68 · a column the mapping EXCLUDES (``excluded_columns``,
        mapping schema 1.1) does not travel: it stays in the database. Count
        the rows where it holds a value, for one warning at the end."""
        excluded = self.mapping.get('excluded_columns') or {}
        if not excluded:
            return
        counts = self.__dict__.setdefault('excluded_counts', {})
        # an older field read in place of the empty one that replaced it
        # (when_empty) did travel
        read = row_rules.read_when_empty(self.mapping.get('column_mappings') or {}, row_dict)
        for col in excluded:
            if str(col).startswith('_') or col in read:
                continue
            value = row_dict.get(col)
            if value is not None and str(value).strip() not in ('', '[]'):
                counts[col] = counts.get(col, 0) + 1

    def _process_sample_memberships(self, row_dict: Dict[str, Any],
                                    strat_node: Node) -> None:
        """MICRO-PT68 · a column with ``node_type: SampleNode`` names the
        SAMPLES taken from the unit (pyArchInit ``campioni``, ICCD 2021
        CAMPIONATURE): one :class:`SampleNode` per code, split on the
        column's ``separator``, found or made by site and code
        (``sample::<site>::<code>``), and the canonical edge
        ``sampled_from`` from the sample to the unit (MICRO-DM1/DM3) — the
        shape of the ICCD sheet's ``campionature``. A row that is not a
        unit (paradata) takes no sample."""
        from ..nodes.sample_node import SampleNode
        site = str(row_dict.get('sito') or '').strip()
        for col_name, col_config in self.mapping.get(
                'column_mappings', {}).items():
            if col_config.get('node_type') != 'SampleNode':
                continue
            items = row_rules.cell_items(
                row_dict.get(col_name), str(col_config.get('separator') or ','))
            codes = [c for c in items if row_rules.is_code(c, col_config)]
            # MICRO-PYA1 (E.D., 29 Dec 2026): a code is a sample taken and
            # recorded; the name of a material is not — it makes no node and
            # does not move by itself, it is said at the end
            for word in items:
                if word not in codes:
                    said = self.__dict__.setdefault('not_sample_codes', {})
                    rows = said.setdefault((col_name, word), [])
                    rows.append(strat_node.name)
            if not codes:
                continue
            if not Graph.validate_connection('sample', getattr(
                    strat_node, 'node_type', None), 'sampled_from'):
                said = self.__dict__.setdefault('_not_linked', set())
                key = (strat_node.node_id, 'sampled_from')
                if key not in said:
                    said.add(key)
                    self.warnings.append(
                        f"'{strat_node.name}' ({type(strat_node).__name__}): "
                        f"its row's samples not linked — the datamodel has no "
                        f"sampled_from into a {type(strat_node).__name__}")
                continue
            for code in codes:
                sample_id = f"sample::{self._slug(site) or '_'}::{self._slug(code)}"
                if self.graph.find_node_by_id(sample_id) is None:
                    self.graph.add_node(SampleNode(node_id=sample_id, name=code))
                edge_id = f"{sample_id}_sampled_from_{strat_node.node_id}"
                if not self.graph.find_edge_by_id(edge_id):
                    self.graph.add_edge(
                        edge_id=edge_id, edge_source=sample_id,
                        edge_target=strat_node.node_id,
                        edge_type="sampled_from")

    def _process_group_memberships(self, row_dict: Dict[str, Any],
                                   strat_node: Node) -> None:
        """MICRO-PYA1 (E.D., 29 Dec 2026) · a column with ``node_type:
        ActivityNodeGroup`` (and no ``act_kind``: that is a person's act) or
        ``FunctionalUnitNodeGroup`` names the GROUP the unit is in —
        ``attivita`` the activity, ``struttura`` the work. One shared node per
        name and column (``group::<column>::<site>::<name>``), several when
        the cell names several (``separator``)."""
        from ..nodes.group_node import ActivityNodeGroup, FunctionalUnitNodeGroup
        classes = {"ActivityNodeGroup": ActivityNodeGroup,
                   "FunctionalUnitNodeGroup": FunctionalUnitNodeGroup}
        site = row_rules.slug(row_dict.get('sito') or '') or '_'
        for col_name, col_config in self._columns_for(strat_node).items():
            klass = classes.get(col_config.get('node_type'))
            if klass is None or any(col_config.get(k) for k in ("is_id", "act_kind")):
                continue
            names = row_rules.cell_items(row_dict.get(col_name), col_config.get('separator'))
            edge_type = row_rules.GROUP_EDGES[klass.__name__]
            if not names or not self._link_allowed(strat_node, klass.node_type, edge_type):
                continue
            for name in names:
                group_id = f"group::{col_name}::{site}::{name}"
                if self.graph.find_node_by_id(group_id) is None:
                    self.graph.add_node(klass(node_id=group_id, name=name))
                edge_id = f"{strat_node.node_id}_{edge_type}_{group_id}"
                if not self.graph.find_edge_by_id(edge_id):
                    self.graph.add_edge(edge_id=edge_id, edge_source=strat_node.node_id,
                                        edge_target=group_id, edge_type=edge_type)

    def _sample_word_lines(self) -> List[str]:
        """One line per word of a sample column that is not a code."""
        out = []
        for (col, word), units in sorted((self.__dict__.get('not_sample_codes') or {}).items()):
            out.append(
                f"{col}: «{word}» ({len(units)} rows: {', '.join(units[:5])}"
                f"{'…' if len(units) > 5 else ''}) non è un codice di campione: se è un "
                f"materiale, va negli inclusi")
        return out

    def _get_periodization_index(
            self, join_cfg: Dict[str, Any]) -> Dict[Tuple[str, str, str],
                                                     Tuple[Any, Any, Any]]:
        """Lazy, per-table cache mapping ``(site, period, phase)`` to
        ``(start_time, end_time, name)`` read from the pyArchInit
        periodizzazione table.

        EpochNode requires a concrete start/end span, but us_table only
        carries period/phase *codes*. This index resolves those codes with
        a single cheap full scan of the periodizzazione table (cached on
        the instance), so :meth:`_process_epoch_memberships` does one dict
        lookup per row instead of N SQL joins.

        A missing / unreadable table degrades gracefully to an empty index
        (epochs are then skipped, each with a warning) rather than aborting
        the whole import. Identifier names are whitelisted before
        interpolation, consistent with the rest of this importer.
        """
        table = join_cfg.get('table')
        if not table:
            return {}
        if not hasattr(self, '_period_index_cache'):
            self._period_index_cache: Dict[str, Dict] = {}
        if table in self._period_index_cache:
            return self._period_index_cache[table]

        index: Dict[Tuple[str, str, str], Tuple[Any, Any, Any]] = {}
        site_col = join_cfg.get('site_column', 'sito')
        per_col = join_cfg.get('period_column', 'periodo')
        pha_col = join_cfg.get('phase_column', 'fase')
        start_col = join_cfg.get('start_column', 'cron_iniziale')
        end_col = join_cfg.get('end_column', 'cron_finale')
        name_col = join_cfg.get('name_column', 'descrizione')

        for ident in (table, site_col, per_col, pha_col,
                      start_col, end_col, name_col):
            if not self._is_safe_identifier(ident):
                self.warnings.append(
                    f"Unsafe periodization identifier {ident!r}; "
                    f"epoch memberships skipped.")
                self._period_index_cache[table] = index
                return index

        conn = None
        try:
            conn = self._connect()
            cursor = conn.cursor()
            cursor.execute(
                f"SELECT {site_col}, {per_col}, {pha_col}, "
                f"{start_col}, {end_col}, {name_col} FROM {table}")
            for site, period, phase, start, end, name in cursor.fetchall():
                key = (str(site).strip() if site is not None else "",
                       self._norm_code(period), self._norm_code(phase))
                index[key] = (start, end, name)
        except Exception as e:  # missing table, bad schema, etc.
            self.warnings.append(
                f"Could not read periodization table '{table}': {e}. "
                f"Epoch memberships skipped.")
        finally:
            if conn is not None:
                conn.close()

        self._period_index_cache[table] = index
        return index

    def _process_epoch_memberships(self, row_dict: Dict[str, Any],
                                   strat_node: Node):
        """Resolve the row's period/phase codes into shared
        :class:`EpochNode`\\ s and link them from ``strat_node``.

        Driven by the mapping's top-level ``epoch_mappings`` list. Each
        entry names a ``period_column`` / ``phase_column`` pair, the
        ``edge_type`` to use (``has_first_epoch`` for the initial period,
        ``survive_in_epoch`` for the final one), and a ``join`` block
        describing the periodizzazione lookup. An epoch is shared across
        all rows that resolve to the same ``(site, period, phase)`` —
        exactly as a sector is shared in
        :meth:`_process_location_memberships`.
        """
        epoch_mappings = self.mapping.get('epoch_mappings', [])
        if not epoch_mappings:
            return
        from ..nodes.epoch_node import EpochNode

        for em in epoch_mappings:
            per_col = em.get('period_column')
            pha_col = em.get('phase_column')
            join_cfg = em.get('join', {})
            if not (per_col and pha_col and join_cfg):
                continue
            edge_type = em.get('edge_type', 'has_first_epoch')
            site_col = em.get('site_column', 'sito')
            if not self._link_allowed(strat_node, "EpochNode", edge_type):
                continue

            per_val = row_dict.get(per_col)
            if not (per_val and str(per_val).strip()):
                continue  # no period code on this row -> no epoch
            site_val = row_dict.get(site_col, '')
            site_n = str(site_val).strip() if site_val is not None else ""
            per_n = self._norm_code(per_val)
            pha_n = self._norm_code(row_dict.get(pha_col))

            span = self._get_periodization_index(join_cfg).get(
                (site_n, per_n, pha_n))
            if span is None:
                self.warnings.append(
                    f"No periodization row for site={site_n!r} "
                    f"period={per_n!r} phase={pha_n!r} "
                    f"(US '{strat_node.name}'); skipping {edge_type} edge.")
                continue
            start_raw, end_raw, name_raw = span
            start = self._coerce_time(start_raw)
            end = self._coerce_time(end_raw)
            if start is None or end is None:
                self.warnings.append(
                    f"Periodization row site={site_n!r} period={per_n!r} "
                    f"phase={pha_n!r} lacks a start/end time; EpochNode "
                    f"requires both — skipping (US '{strat_node.name}').")
                continue

            epoch_name = (str(name_raw).strip() if name_raw
                          else f"P{per_n}F{pha_n}")
            epoch_id = f"epoch::{site_n}::{per_n}::{pha_n}"
            if self.graph.find_node_by_id(epoch_id) is None:
                self.graph.add_node(EpochNode(
                    node_id=epoch_id, name=epoch_name,
                    start_time=start, end_time=end))
            edge_id = f"{strat_node.node_id}_{edge_type}_{epoch_id}"
            if not self.graph.find_edge_by_id(edge_id):
                self.graph.add_edge(
                    edge_id=edge_id, edge_source=strat_node.node_id,
                    edge_target=epoch_id, edge_type=edge_type)

    def _process_author_memberships(self, row_dict: Dict[str, Any],
                                    strat_node: Node):
        """Columns flagged ``node_type == 'AuthorNode'`` name a PERSON, the
        author of an ACT of the unit's documentation (E.D., 27 Nov 2026:
        «first the acts, then the roles only for what is missing»).

        The person is ONE shared :class:`AuthorNode` (``author::<slug>``,
        deduped by name across rows). The act is an
        :class:`ActivityNodeGroup` with ``data.act_kind`` (the column's
        ``act_kind``, a key of em-documentation-act); the unit
        ``is_in_activity`` of it and the act ``has_author`` the person —
        the shape of ``templates/iccd-us-2021`` (anchors ``recording_act``,
        ``excavation_activity``, ``revision_act``) that EMStudio and
        StratiField read:

        - ``recording`` / ``revision``: one act per unit
          (``act::<kind>::<unit id>``);
        - ``excavation``: shared by the units of the same site, year (the
          column's ``act_year_column``, the act's ``act_start``) and person
          (``act::excavation::<site>::<year>::<person>``) — a unit says
          its director and the way back reads it, never the director of
          another unit of the same campaign.

        A ``person_role`` on the column (a key of em-person-role) goes on
        the ``has_author`` edge as ``attributes.role`` (connections
        1.6.62): the role the act's kind does not say. The same person in
        different roles on different units is right on each: the role is
        on the act of that unit, not on the person. Until mapping 1.6.6 the
        edge went unit -> person and the role was the person's
        description, the first one met.
        """
        from ..nodes.author_node import AuthorNode
        from ..nodes.group_node import ActivityNodeGroup

        site = str(row_dict.get('sito') or '').strip()
        for col_name, col_config in self.mapping.get(
                'column_mappings', {}).items():
            if col_config.get('node_type') != 'AuthorNode':
                continue
            value = row_dict.get(col_name, '')
            kind = col_config.get('act_kind')
            # MICRO-PT68 · the DATE of the act (``act_date_column``: the
            # recording's data_rilevazione, the revision's
            # data_rielaborazione) is its ``act_start``, as the row has it
            # (an ISO date). An act the row dates but names nobody for is
            # still an act: it is made without an author.
            date_col = col_config.get('act_date_column') if kind else None
            act_date = row_dict.get(date_col) if date_col else None
            act_date = (str(act_date).strip()
                        if act_date is not None and str(act_date).strip() else None)
            if not (value and str(value).strip()):
                if act_date and kind and kind != 'excavation':
                    self._act_of(strat_node, kind, site, None, act_date, None)
                continue
            person = str(value).strip()
            author_id = f"author::{self._slug(person)}"
            if self.graph.find_node_by_id(author_id) is None:
                # a mapping without acts keeps its old description (the role
                # of the first column met); with acts the role is on the act
                old_role = None if kind else col_config.get('author_role')
                self.graph.add_node(AuthorNode(
                    node_id=author_id, name=person,
                    description=(f"pyArchInit {old_role}: {person}" if old_role
                                 else f"pyArchInit: {person}")))
            if not kind:
                # a mapping without acts (before 1.6.7): the old shape
                self._link_author(strat_node, author_id)
                continue
            if not self._link_allowed(strat_node, "ActivityNodeGroup",
                                      "is_in_activity"):
                continue
            year = None
            year_col = col_config.get('act_year_column')
            if year_col:
                year = self._coerce_time(row_dict.get(year_col))
            act_id = self._act_of(strat_node, kind, site, person, act_date, year)
            role = col_config.get('person_role')
            edge_id = (f"{act_id}_has_author_{author_id}"
                       + (f"_as_{role}" if role else ""))
            if not self.graph.find_edge_by_id(edge_id):
                edge = self.graph.add_edge(
                    edge_id=edge_id, edge_source=act_id,
                    edge_target=author_id, edge_type="has_author")
                if role:
                    edge.attributes['role'] = role

    def _act_of(self, strat_node: Node, kind: str, site: str,
                person: Optional[str], act_date: Optional[str],
                year: Optional[int]) -> str:
        """The act of *kind* the unit is in — found or made, the unit
        ``is_in_activity`` of it; its id (see
        :meth:`_process_author_memberships`). ``act_start`` is the year of
        an excavation, the date of a recording or a revision."""
        from ..nodes.group_node import ActivityNodeGroup
        if kind == 'excavation':
            act_id = (f"act::excavation::{self._slug(site) or '_'}::"
                      f"{'' if year is None else year}::"
                      f"{self._slug(person or '')}")
            act_name = " ".join(x for x in (
                "excavation", site, "" if year is None else str(year)) if x)
        else:
            act_id = f"act::{kind}::{strat_node.node_id}"
            act_name = f"{kind} {strat_node.name}"
        act = self.graph.find_node_by_id(act_id)
        if act is None:
            act = ActivityNodeGroup(node_id=act_id, name=act_name)
            act.data['act_kind'] = kind
            self.graph.add_node(act)
        start = year if kind == 'excavation' else (act_date or year)
        if start is not None and act.data.get('act_start') in (None, ''):
            act.data['act_start'] = start
        edge_id = f"{strat_node.node_id}_is_in_activity_{act_id}"
        if not self.graph.find_edge_by_id(edge_id):
            self.graph.add_edge(
                edge_id=edge_id, edge_source=strat_node.node_id,
                edge_target=act_id, edge_type="is_in_activity")
        return act_id

    def _link_author(self, strat_node: Node, author_id: str) -> None:
        """``has_author`` unit -> person, deduped (a mapping column with no
        ``act_kind``)."""
        edge_id = f"{strat_node.node_id}_has_author_{author_id}"
        if not self.graph.find_edge_by_id(edge_id):
            self.graph.add_edge(
                edge_id=edge_id, edge_source=strat_node.node_id,
                edge_target=author_id, edge_type="has_author")

    def _process_document_memberships(self, row_dict: Dict[str, Any],
                                      strat_node: Node):
        """Columns flagged ``node_type == 'DocumentNode'`` become
        :class:`DocumentNode`\\ s linked via ``has_documentation`` (CRMdig).
        The ``doc_format`` key selects how the column value is interpreted:

        - ``pyarchinit_checklist`` — value is a Python-literal list of
          ``[label, flag]`` pairs (the pyArchInit ``documentazione``
          field). Each pair whose flag is a yes (``'Si'``) or a reference
          (``'Tav. 3'``) yields one *per-US* DocumentNode named after the
          documentation type, any other flag a working note on the US. These
          are presence assertions ("photographic documentation exists for
          this US"), so identity is (US, type) — node-scoped, not shared.
        - ``path`` — value is a single file reference (``doc_usv``). The
          file is a real, shareable document, so it is deduped by path
          across rows and carries the path as its ``url``.
        """
        is_document = type(strat_node).__name__ == 'DocumentNode'
        for col_name, col_config in self.mapping.get(
                'column_mappings', {}).items():
            if col_config.get('node_type') != 'DocumentNode':
                continue
            value = row_dict.get(col_name, '')
            if not (value and str(value).strip()):
                continue
            doc_format = col_config.get('doc_format', 'path')
            # 27 Nov 2026 · a DOC row's file is the document itself (its url,
            # set in process_row): a second DocumentNode beside it would be
            # the same document twice.
            if is_document and doc_format == 'path':
                continue
            # has_documentation goes out of a unit (connections datamodel:
            # StratigraphicNode / SpecialFindUnit / VirtualStratigraphicUnit);
            # a paradata row (Combinar, Extractor, DOC, property) has no edge
            # for its checklist — said, not drawn: one line for each type of
            # row at the end of the import (MICRO-PYA11).
            if not isinstance(strat_node, StratigraphicNode):
                if doc_format == 'pyarchinit_checklist':
                    documentation_checklist.set_aside(
                        self.checklist_aside, strat_node,
                        documentation_checklist.read(value))
                    continue
                self.warnings.append(
                    f"'{strat_node.name}' ({type(strat_node).__name__}): "
                    f"{col_name} not linked — has_documentation does not go "
                    f"out of a {type(strat_node).__name__}")
                continue
            if doc_format == 'pyarchinit_checklist':
                self._add_checklist_documents(value, col_config, strat_node)
            elif doc_format == 'path':
                self._add_path_document(value, col_config, strat_node)
            else:
                self.warnings.append(
                    f"Unknown doc_format '{doc_format}' for column "
                    f"'{col_name}'; skipping.")

    def _link_document(self, doc_node: Node, strat_node: Node):
        """Add ``doc_node`` if new and link it from ``strat_node`` with a
        deduplicated ``has_documentation`` edge."""
        if self.graph.find_node_by_id(doc_node.node_id) is None:
            self.graph.add_node(doc_node)
        edge_id = f"{strat_node.node_id}_has_documentation_{doc_node.node_id}"
        if not self.graph.find_edge_by_id(edge_id):
            self.graph.add_edge(
                edge_id=edge_id, edge_source=strat_node.node_id,
                edge_target=doc_node.node_id, edge_type="has_documentation")

    def _add_checklist_documents(self, value: Any,
                                 col_config: Dict[str, Any],
                                 strat_node: Node):
        """The entries of a pyArchInit ``documentazione`` cell: a document
        for a yes or a reference, a working note for any other answer
        (:func:`s3dgraphy.documentation_checklist.write`)."""
        from ..nodes.document_node import DOCUMENT_CONTENT_NATURES
        content_nature = col_config.get('doc_content_nature_default')
        if (content_nature is not None
                and content_nature not in DOCUMENT_CONTENT_NATURES):
            self.warnings.append(
                f"doc_content_nature_default '{content_nature}' not in "
                f"{DOCUMENT_CONTENT_NATURES}; ignoring.")
            content_nature = None

        noted = documentation_checklist.write(
            self.graph, strat_node, value, content_nature=content_nature,
            overwrite=self.overwrite)
        if noted:
            self.checklist_notes.setdefault(
                str(strat_node.name or strat_node.node_id), []).extend(noted)

    def _add_path_document(self, value: Any, col_config: Dict[str, Any],
                           strat_node: Node):
        """Create / reuse a shared DocumentNode for a single file reference
        (deduped by path; basename used as the human label)."""
        from ..nodes.document_node import DocumentNode
        path = str(value).strip()
        # pyArchInit stores Windows-style 'DosCo\\file.ext'; split on either
        # separator so the label is the bare filename on any platform.
        base = re.split(r'[\\/]', path)[-1] or path
        self._link_document(
            DocumentNode(
                node_id=f"doc::path::{path}", name=base,
                description=f"pyArchInit document reference: {path}",
                url=path),
            strat_node)

    def _get_description_column(self) -> Optional[str]:
        """Get description column from mapping"""
        for col_name, col_config in self.mapping.get('column_mappings', {}).items():
            if col_config.get('is_description', False):
                return col_name
        return None

    @staticmethod
    def _is_safe_identifier(name: str) -> bool:
        """Whitelist check for a SQL identifier (table or column name).

        We refuse anything that isn't a plain ``[A-Za-z_][A-Za-z0-9_]*``
        token. SQLite's ? placeholders only bind *values*, not
        identifiers, so any identifier we interpolate into a query
        string must be vetted here first.
        """
        return bool(name) and _SAFE_IDENT_RE.match(name) is not None

    def _get_table_name(self) -> str:
        """Return the SQLite table name from the mapping's table_settings."""
        table_settings = self._settings()
        table_name = table_settings.get('table_name')
        if not table_name:
            raise ValueError("Table name not specified in mapping configuration")
        if not self._is_safe_identifier(table_name):
            raise ValueError(f"Unsafe table_name in mapping: {table_name!r}")
        return table_name

    def _build_select_query(self, table_name: str) -> Tuple[str, List[Any]]:
        """Build the ``SELECT * FROM ...`` query with optional WHERE.

        Filter columns are whitelisted against ``column_mappings`` (so a
        caller can't slip an arbitrary column name into the SQL) and
        against the static identifier whitelist; filter *values* go
        through ? parameter binding.

        Returns:
            (query_string, params_list) ready for ``cursor.execute``.
        """
        if not self.filters:
            return f"SELECT * FROM {table_name}", []

        where_fragments = []
        params: List[Any] = []
        qmark = self._qmark()
        for col, value in self.filters.items():
            # Defense in depth: validate against mapping + ident regex.
            self._validate_filter_column(col)
            if not self._is_safe_identifier(col):
                raise ValueError(f"Unsafe filter column name: {col!r}")
            where_fragments.append(f"{col} = {qmark}")
            params.append(value)

        where_clause = " AND ".join(where_fragments)
        return f"SELECT * FROM {table_name} WHERE {where_clause}", params

    def get_distinct_values(self, column: str) -> List[Any]:
        """Return sorted distinct non-null values for ``column``.

        Issues ``SELECT DISTINCT {column} FROM {table} ORDER BY {column}``
        on the configured table. The column name is whitelisted against
        the mapping's ``column_mappings`` before being interpolated.

        Args:
            column: Column to enumerate. Must appear in the mapping.

        Returns:
            Sorted list of distinct values (NULLs excluded).
        """
        self._validate_filter_column(column)
        if not self._is_safe_identifier(column):
            raise ValueError(f"Unsafe column name: {column!r}")
        table_name = self._get_table_name()

        conn = self._connect()
        try:
            cursor = conn.cursor()
            cursor.execute(
                f"SELECT DISTINCT {column} FROM {table_name} "
                f"WHERE {column} IS NOT NULL ORDER BY {column}"
            )
            return [row[0] for row in cursor.fetchall()]
        finally:
            conn.close()

    def parse(self) -> Graph:
        """Parse pyArchInit database using mapping configuration.

        The connection is closed whatever happens (#27: on a failure it
        leaked). A failure is logged — with the traceback, on this module's
        logger, no longer printed to stderr — and raised to the caller as an
        ``ImportError`` chained to its cause.

        No nature of the layer is proposed here (MICRO-PT84, decision 3):
        this is also the road of the pyArchInit SYNC, which mirrors
        pyArchInit (``sync.graph_projector.GraphProjector``); the mapper's
        ``apply_mapping`` proposes it on its own.
        """
        conn = None
        # MICRO-PT78 · the nodes this import makes: a person among them with the
        # ORCID of an author of the graph becomes that author
        before_import = {n.node_id for n in self.graph.nodes}
        try:
            # print("\n=== Starting PyArchInit Import ===")
            conn = self._connect()
            cursor = conn.cursor()
            
            # Debug del mapping
            # print(f"\nMapping configuration:")
            # print(f"Filepath: {self.filepath}")
            # print(f"Table settings: {self.mapping.get('table_settings', {})}")
            # print(f"Column mappings: {self.mapping.get('column_mappings', {})}")
            
            # Get table name from mapping
            table_settings = self._settings()
            table_name = table_settings.get('table_name')
            
            if not table_name:
                raise ValueError("Table name not specified in mapping configuration")
            
            # print(f"\nReading from table: {table_name}")
            if table_settings.get('reader') not in (None, table_records.READER):
                # MICRO-PYA5 · read as units, the rows of a table nobody here
                # knows how to read would become units nobody dug
                self.warnings.append(
                    f"{table_name}: not read — table_settings.reader "
                    f"{table_settings['reader']!r} is not known to this version of s3Dgraphy")
                return self.graph

            # Validate table_name against the mapping: it comes from the
            # JSON, not from the user, but we still refuse anything that
            # looks like it could break out of an identifier (defense in
            # depth — the JSON itself could be user-supplied).
            if not self._is_safe_identifier(table_name):
                raise ValueError(
                    f"Unsafe table_name in mapping: {table_name!r}"
                )

            # Build SELECT with optional WHERE clause for filters. Column
            # names are whitelisted via the mapping; values go through ?
            # parameter binding (no string interpolation of user data).
            query, params = self._build_select_query(table_name)
            cursor.execute(query, params)
            columns = [description[0] for description in cursor.description]
            # print(f"Columns found: {columns}")
            
            rows = cursor.fetchall()
            # print(f"Total rows to process: {len(rows)}")
            
            successful_rows = 0
            skipped_rows = 0
            error_rows = 0
            
            # Process each row
            for idx, row in enumerate(rows, 1):
                try:
                    # Convert row to dictionary
                    row_dict = dict(zip(columns, row))
                    
                    # Process the row
                    result = self.process_row(row_dict)
                    
                    if result is not None:
                        successful_rows += 1
                        if (successful_rows % 10) == 0:
                            pass
                            # print(f"Processed {successful_rows} rows...")
                    else:
                        skipped_rows += 1
                        
                except Exception as e:
                    error_rows += 1
                    error_msg = f"Error processing row {idx}: {str(e)}"
                    self.warnings.append(error_msg)
                    # print(f"❌ {error_msg}")
            
            
            # Summary
            # print(f"\n=== Import Summary ===")
            # print(f"Total rows: {len(rows)}")
            # print(f"✓ Successfully imported: {successful_rows}")
            # print(f"⊘ Skipped: {skipped_rows}")
            # print(f"✗ Errors: {error_rows}")
            # print(f"Final graph size: {len(self.graph.nodes)} nodes, {len(self.graph.edges)} edges")
            
            # Add to warnings for UI
            self.warnings.append(f"\nImport summary:")
            self.warnings.append(f"Successfully imported: {successful_rows}/{len(rows)}")
            if skipped_rows > 0:
                self.warnings.append(f"Skipped rows (not in graph): {skipped_rows}")
            if error_rows > 0:
                self.warnings.append(f"Errors: {error_rows}")
            if table_records.is_records(self.mapping):
                self.rows_read = len(rows)
                self.warnings.extend(table_records.report_lines(self))
            else:
                nr = self.numbering_report
                self.warnings.append(
                    f"Unit numbers: {nr['numbered']} numbered, "
                    f"{len(nr['not_unit'])} rows that are not units, "
                    f"{len(nr['ambiguous'])} ambiguous")

            counts = self.__dict__.get('excluded_counts') or {}
            if counts:
                self.warnings.append(
                    "Columns the mapping excludes stay in the database "
                    "(excluded_columns; see their notes): " + ", ".join(
                        f"{c} ({n} rows)" for c, n in sorted(counts.items())))

            counts = self.__dict__.get('same_measure') or {}
            if counts:
                self.warnings.append(
                    "Two columns of one measure, both filled with different values: the "
                    "column of the unit's type is read, the other stays in the database "
                    "(when_unit_type, grammar 1.13): " + ", ".join(
                        f"{a} over {b} on {code} ({n} rows)"
                        for (a, b, code), n in sorted(counts.items())))

            counts = self.__dict__.get('value_and_limits') or {}
            if counts:
                self.warnings.append(
                    "A single value and the limits of the same measure in one row: the "
                    "limits are read, the value stays in the database: " + ", ".join(
                        f"{c} ({n} rows)" for c, n in sorted(counts.items())))

            counts = self.__dict__.get('not_of_type') or {}
            if counts:
                self.warnings.append(
                    "Values not read, because the mapping gives the column to units of "
                    "another type, or gives this type a column of its own "
                    "(when_unit_type); they stay in the database: " + ", ".join(
                        f"{c} on {code} ({n} rows)" for (c, code), n in sorted(counts.items())))

            self.warnings.extend(self._sample_word_lines())
            self.warnings.extend(documentation_checklist.warning(self.checklist_notes))
            self.warnings.extend(documentation_checklist.aside_warning(self.checklist_aside))
            if self._list_lookup is not None:
                self.warnings.extend(self._list_lookup.lines())

            self._read_footprints(conn)
            self._finish_relative_chronology("imported")
            from ..person_identity import merge_on_import
            fused = merge_on_import(
                self.graph, [n.node_id for n in self.graph.nodes
                             if n.node_id not in before_import])
            self.persons_merged = fused["merged"]
            self.warnings.extend(fused["lines"] + fused["ambiguous_lines"])
            return self.graph
            
        except Exception as e:
            logger.error("pyArchInit import from %s failed",
                         redact_dsn(self.filepath), exc_info=True)
            raise ImportError(
                f"Error parsing pyArchInit database: {redact_dsn(e)}") from e
        finally:
            if conn is not None:
                conn.close()
