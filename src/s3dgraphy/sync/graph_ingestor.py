"""Bridge from a s3dgraphy Graph back to the PyArchInit SQL tables.

This module hosts the public `GraphIngestor` class (Group C onwards)
and the full exception hierarchy used by both the projector and the
ingestor. All ingestion is atomic (single BEGIN/COMMIT/ROLLBACK).
"""
from __future__ import annotations

from typing import Iterable

# ---------------------------------------------------------------------------
# Mapped columns — the subset of us_table columns the s3dgraphy bridge
# round-trips. Composed of the columns covered by
# pyarchinit_us_mapping.json (5) + the columns added by
# `_enrich_pyarchinit_graph` in graphml_writer.py (7). Anything else
# in us_table (descrizione, foto, profondita, …) is preserved by
# UPDATE selettivo and never overwritten.
# ---------------------------------------------------------------------------
MAPPED_COLUMNS: tuple[str, ...] = (
    # From pyarchinit_us_mapping.json
    "us",
    "d_stratigrafica",
    "d_interpretativa",
    "attivita",
    "struttura",
    # Added by _enrich_pyarchinit_graph
    "sito",
    "area",
    "unita_tipo",
    "periodo_iniziale",
    "fase_iniziale",
    "rapporti",
    "node_uuid",
    # AI04.1: DOC nodes carry a URL/path in s3dgraphy DocumentNode.url
    # → us_table.documentazione (#6 H.4 fix).
    "documentazione",
    # 27 Nov 2026 (MICRO pyArchInit campi in nodi): the columns the graph
    # now says as nodes and edges, read back by unit_row — the other places
    # (is_in_location), the file of a DOC row or of a unit (doc_usv), the
    # final period (survive_in_epoch). Written only where us_table has them.
    "settore",
    "saggio",
    "ambient",
    # 27 Nov 2026 (E.D.): quad_par is a place too (is_in_location, level
    # quadrato — the key of em-place-level; unit_row.place_columns says the
    # column back), no longer a field on the unit's node.
    "quad_par",
    "doc_usv",
    "periodo_finale",
    "fase_finale",
    # 27 Nov 2026 (MICRO ruoli persone, E.D.): the persons, read back from
    # the authors of the unit's acts (unit_row.RowReader.persons) — the
    # recording act → schedatore, the excavation act → direttore_us, the
    # revision act → responsabile_us (pyarchinit_us_mapping 1.6.7).
    "schedatore",
    "direttore_us",
    "responsabile_us",
    # 18 Dec 2026 (MICRO-PT68, E.D.: «rendilo operativo»): every PropertyNode
    # column of pyarchinit_us_mapping 1.6.9 goes back (unit_row.property_columns:
    # the unit's property of that id or quale) — until now the importer made
    # them and the way back dropped them on an INSERT —, the dates of the acts
    # (act_start of the recording / revision / excavation act) and the samples
    # (SampleNode sampled_from the unit). attivita / struttura above are now
    # excluded columns: only an older graph's property still says them.
    "lunghezza_max", "larghezza_media", "altezza_max", "profondita_max",
    "spessore_usm", "colore", "consistenza", "tecnica_muraria_usm",
    "stato_di_conservazione", "affidabilita", "formazione", "orientamento",
    "quota_abs", "quota_relativa", "quota_min_abs", "quota_max_abs",
    "quota_min_rel", "quota_max_rel", "quota_min_usm", "quota_max_usm",
    "inclusi",
    "data_rilevazione", "data_rielaborazione", "anno_scavo",
    "campioni",
    # 22 Dec 2026 (MICRO-PT94, pyarchinit_us_mapping 1.7.0 on Enzo Cocca's
    # descriptions): two columns to decide that became properties, to validate
    # — funz_statica (structural_role), rifinitura_usm (finish)
    "funz_statica", "rifinitura_usm",
)


# ---------------------------------------------------------------------------
# Exception hierarchy (spec §5.1)
# ---------------------------------------------------------------------------
class GraphSyncError(Exception):
    """Base class for all GraphProjector / GraphIngestor errors."""


class GraphIngestError(GraphSyncError):
    """Write-side failure. Always means DB rolled back to pre-call state."""


class CycleDetectedError(GraphIngestError):
    """AI07: recursive walker detected a cycle in yEd folder nesting."""


class SchemaMismatchError(GraphIngestError):
    """us_table.node_uuid column missing (Phase 1 migration not applied).

    Hint: run scripts/migrations/2026_05_node_uuid_backfill.py --apply.
    """


class UnknownUnitaTipoError(GraphIngestError):
    """Graph node has unita_tipo not in the vocabulary.

    Hint: run scripts/migrations/2026_05_us_vocabulary_alignment.py --apply.
    """


class SiteMismatchError(GraphIngestError):
    """Graph contains a node whose attributes['sito'] != populate_list(sito=...)."""


class MissingEpochError(GraphIngestError):
    """One or more EpochNodes reference (periodo, fase) not present in
    periodizzazione_table while create_missing_epochs=False.

    The exception carries `missing: list[tuple[int, str]]` so callers
    can show all the missing keys at once instead of one per call.
    """
    def __init__(self, missing: Iterable[tuple]) -> None:
        self.missing = list(missing)
        super().__init__(
            f"Missing periodizzazione_table rows for: {self.missing}. "
            f"Run with create_missing_epochs=True to auto-create."
        )


# ---------------------------------------------------------------------------
# GraphIngestor (Groups C–D)
# ---------------------------------------------------------------------------
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Optional

from sqlalchemy import text

from .conflict_resolver import ConflictResolver
from .uuid7 import uuid7
from .ingest_result import (
    ConflictRecord, ConflictResolution, IngestResult)
from .yed_rapporti_policy import FolderEdgePolicy


# ---------------------------------------------------------------------------
# yEd-raw override hook (s3dgraphy #10 decoupling)
#
# The yEd-raw import branch historically opened a Qt dialog to collect
# user overrides + folder-edge policy. To keep this module free of
# `qgis.*` / `PyQt*` / `pyarchinit.*` imports (s3dgraphy policy +
# precondition for moving GraphIngestor into the s3dgraphy package),
# the GUI logic is registered from outside via `register_yed_override_hook`.
#
# When no hook is registered (CLI, tests, headless), populate_list()
# uses yE-D defaults: no overrides, FolderEdgePolicy.SKIP.
# ---------------------------------------------------------------------------
@dataclass
class YedOverrideResult:
    """Outcome of the yEd-raw override prompt.

    cancelled=True signals the caller chose to abort the import; the
    other fields are ignored in that case.
    """
    overrides: Optional[dict[str, Any]] = None
    policy: FolderEdgePolicy = FolderEdgePolicy.SKIP
    cancelled: bool = False


YedOverrideHook = Callable[
    [dict, Path, Any, str],  # drafts, graphml_path, handle, sito
    YedOverrideResult,
]

_yed_override_hook: Optional[YedOverrideHook] = None


def register_yed_override_hook(hook: YedOverrideHook) -> None:
    """Install the yEd-raw override hook. Called by host applications
    (e.g. pyArchInit plugin at initGui) to plug in a GUI prompt.
    """
    global _yed_override_hook
    _yed_override_hook = hook


def clear_yed_override_hook() -> None:
    """Remove any registered yEd-raw override hook. Mostly for tests."""
    global _yed_override_hook
    _yed_override_hook = None


class _DryRunRollback(Exception):
    """Internal sentinel to force rollback at end of dry-run.

    PG-C (5.7.2-alpha): required because SQLAlchemy's engine.begin()
    context manager has no conditional rollback — it commits on clean
    exit and rolls back on any exception. To preserve the original
    dry_run semantic (run the whole block then roll back), we raise
    this sentinel at the very end of a dry-run, and swallow it just
    outside the `with` block.
    """

if TYPE_CHECKING:
    import s3dgraphy

log = logging.getLogger("modules.s3dgraphy.sync.graph_ingestor")


#: The tables this ingestor INSERTs into with the serial, and their
#: primary key, for the realignment below.
_SERIAL_PK_TABLES = (
    ("us_table", "id_us"),
    ("periodizzazione_table", "id_perfas"),
)


def _resync_pg_serial_sequences(conn, handle) -> None:
    """Realign each serial sequence to ``MAX(pk)`` before writing.

    A restored PostgreSQL dump leaves its sequences behind the data —
    ``pg_restore`` copies the primary keys and does not reset them — so
    the first auto-key INSERT asks for a value the table already holds
    and PostgreSQL raises ``UniqueViolation`` on the primary key:
    creating the epochs of a new site died on
    ``periodizzazione_table_pkey`` and took the whole ingest with it.

    ``setval`` is not transactional, so the correction stays even when
    the ingest afterwards rolls back (a dry run, or an error). That is
    the right outcome either way: ``MAX(pk)`` is the value the sequence
    should have had. It reads no row and writes none, so nothing that
    is already in the table moves or is renumbered.

    A no-op on SQLite, whose ``AUTOINCREMENT`` corrects itself, and
    best-effort everywhere: a schema without one of these tables (the
    minimal ones the tests build) must not block the ingest.
    """
    if not getattr(handle, "is_postgres", False):
        return
    for table, pk in _SERIAL_PK_TABLES:
        # One SAVEPOINT each: in PostgreSQL a failed statement aborts
        # the whole transaction, so a plain try/except would not
        # recover — every later INSERT would fail with "current
        # transaction is aborted". begin_nested() lets a missing table,
        # column or sequence roll back just this savepoint and leaves
        # the ingest transaction intact.
        try:
            with conn.begin_nested():
                conn.execute(text(
                    "SELECT setval("
                    "pg_get_serial_sequence(:table, :pk), "
                    "GREATEST((SELECT COALESCE(MAX(%s), 0) FROM %s), 1))"
                    % (pk, table)), {"table": table, "pk": pk})
        except Exception:  # pragma: no cover - housekeeping, never fatal
            log.debug("sequence of %s.%s left as it was", table, pk)
def _resolve_target_row(conn, node_uuid, sito, area, us, unita_tipo):
    """Map a graph node onto the ``us_table`` row it must write.

    Returns ``(existing_row | None, effective_node_uuid)``. Three cases:

    * **Same site** — a row with this ``node_uuid`` already lives in
      ``sito``: return it for UPDATE. This is the idempotent
      export → edit → reimport round-trip.
    * **Another site** — the ``node_uuid`` belongs to a row of a
      *different* site, because the graph was built for site A and is
      being delivered to site B. The source row is never touched: the
      lookup moves to the natural key ``(sito, area, us, unita_tipo)``
      inside the target site, so a copy already there is updated in
      place and carries its own identity; when there is none, the
      caller INSERTs a fresh copy with a fresh ``uuid7``.
    * **Unknown** — no row anywhere has it: INSERT, keeping the
      identity the graph carries.

    Without the site in the first lookup the ingestor found the source
    row and wrote ``sito = <target>`` over it, emptying the site the
    graph came from.
    """
    res = conn.execute(
        text("SELECT * FROM us_table WHERE node_uuid = :u AND sito = :s"),
        {"u": node_uuid, "s": sito})
    row = res.fetchone()
    if row is not None:
        return dict(zip(res.keys(), row)), node_uuid
    owner = conn.execute(
        text("SELECT sito FROM us_table WHERE node_uuid = :u LIMIT 1"),
        {"u": node_uuid}).fetchone()
    if owner is None:
        return None, node_uuid
    res = conn.execute(
        text("SELECT * FROM us_table WHERE sito = :s AND area = :a "
             "AND us = :us AND unita_tipo = :ut"),
        {"s": sito, "a": str(area), "us": str(us), "ut": str(unita_tipo)})
    row = res.fetchone()
    if row is not None:
        keys = list(res.keys())
        return dict(zip(keys, row)), row[keys.index("node_uuid")]
    return None, str(uuid7())


class GraphIngestor:
    """Persist a s3dgraphy Graph back to the PyArchInit SQL tables.

    Single atomic transaction (BEGIN/COMMIT/ROLLBACK). Idempotent on
    re-runs against the same input. AI04 always uses
    ConflictResolution.GRAPH_WINS for value diffs.
    """

    def __init__(self, conflict_resolver: ConflictResolver | None = None) -> None:
        self._resolver = conflict_resolver or ConflictResolver()

    def populate_list(
        self,
        graph: "s3dgraphy.Graph",
        db_path,  # Path | DbHandle | str — resolved via _resolve_db_handle shim
        sito: str,
        *,
        dry_run: bool = False,
        create_missing_epochs: bool = False,
        graphml_path: Path | str | None = None,
        sql_apply_groups: bool = False,
    ) -> IngestResult:
        """See spec §3.2 docstring for full contract.

        When *graphml_path* is provided, AI04's custom data-keys
        (`pyarchinit.us`, `pyarchinit.area`, etc. — see
        graphml_writer._embed_pyarchinit_data_keys) are parsed from
        the file and merged into graph node attributes, so the
        round-trip preserves columns that s3dgraphy's own importer
        would otherwise drop.

        AI06 D.2: when *sql_apply_groups* is True (default False), the
        importer parses group folder nodes (``yfiles.foldertype="group"``
        with ``id="grp_..."``) from the GraphML at *graphml_path* (or
        *graph* if it is itself a path-like) and queues
        ``UPDATE us_table SET <kind>=<group_name>`` for every member
        US whose folder maps to a SQL-derived ``group_kind`` (the
        basic 7: area / struttura / attivita / settore / ambient /
        saggio / quad_par). Ad-hoc groups (group_kind not in this set)
        never touch SQL — they always live in the GroupStore (AC-14).

        Convenience: when *graph* is a Path-like (str or Path) instead
        of a Graph, the importer auto-loads it as a Graph via
        s3dgraphy's GraphMLImporter and uses the same path for
        graphml_path. This lets callers pass just the .graphml file.

        PG-C (5.7.2-alpha): ``db_path`` accepts ``Path | DbHandle | str``
        via the ``_resolve_db_handle`` shim from Foundation. Backward
        compat preserved for legacy callers passing a Path.
        """
        # yE-A + yE-B + yE-C + yE-D: yEd-raw detection -> dedicated
        # pipeline dispatch. When graphml_path is provided AND it's a
        # yEd-raw file (no pyarchinit.* keys), classify leaves +
        # extract periods + walk folders, then dispatch to
        # `import_yed_raw()` and RETURN its IngestResult — the legacy
        # `_run()` path is NOT executed for yEd-raw graphmls.
        #
        # yE-D (5.8.0-alpha): branch hook is now a dispatcher. The
        # pyarchinit-projected branch (after this block) is UNCHANGED
        # and remains sacred for AC-2 byte-identical contract.
        _yed_parsed_drafts = None  # legacy carry-over; remains None
        if graphml_path is not None:
            try:
                from .yed_detector import detect_flavor
                if detect_flavor(graphml_path) == "yed-raw":
                    from .yed_classifier import classify_leaves
                    from .yed_table_parser import extract_periods
                    from .yed_group_walker import walk_folders
                    from .yed_import_pipeline import import_yed_raw
                    drafts = {
                        "classified": classify_leaves(graphml_path),
                        "periods":    extract_periods(graphml_path),
                        "folders":    walk_folders(graphml_path),
                    }
                    # Resolve handle just-in-time so import_yed_raw
                    # receives a DbHandle regardless of how the caller
                    # passed db_path (Path / str / DbHandle).
                    from ._db_handle import _resolve_db_handle
                    _yed_handle = _resolve_db_handle(db_path)

                    # yE-E (5.8.2-alpha): when a yEd-raw override hook
                    # is registered (interactive QGIS session via
                    # `register_yed_override_hook`), call it to collect
                    # user overrides + policy. CLI / headless callers
                    # (tests, scripts) leave the hook unset and skip
                    # straight to yE-D defaults.
                    _yed_overrides = None
                    _yed_policy = FolderEdgePolicy.SKIP
                    if _yed_override_hook is not None:
                        _res = _yed_override_hook(
                            drafts, graphml_path,
                            _yed_handle, sito,
                        )
                        if _res.cancelled:
                            return IngestResult(
                                applied=0,
                                inserted=0,
                                updated=0,
                                skipped=0,
                                epochs_created=0,
                                errors=("Import cancelled by user",),
                            )
                        _yed_overrides = _res.overrides
                        _yed_policy = _res.policy

                    # yE-D dispatch + return; NO fall-through to legacy.
                    return import_yed_raw(
                        _yed_handle, graphml_path, sito, drafts,
                        policy=_yed_policy,
                        dry_run=dry_run,
                        overrides=_yed_overrides,
                    )
            except Exception as _e:
                # Defensive fallback: if yEd-raw detection / parsing
                # / dispatch throws unexpectedly (e.g. corrupted
                # graphml), fall through to the legacy path so the
                # existing pyarchinit-projected importers keep
                # working. A normal IngestResult-with-errors return
                # value from import_yed_raw is NOT routed here — it
                # propagates out of the `return` above.
                log.warning(
                    "yEd-raw dispatch failed, falling back to legacy: %s",
                    _e,
                )
        # -- existing pyarchinit-projected path UNCHANGED below --
        # AI06: graph may be a Path-like (graphml file). Auto-load.
        from pathlib import Path as _P
        if isinstance(graph, (str, _P)):
            gpath = _P(graph)
            if graphml_path is None:
                graphml_path = gpath
            try:
                from s3dgraphy.importer.import_graphml import (
                    GraphMLImporter)
            except ImportError:
                from s3dgraphy.importer.graphml_importer import (
                    GraphMLImporter)
            graph = GraphMLImporter(filepath=str(gpath)).parse()
        # 1. Sito parameter must be non-empty (cheap check, do first
        # so we fail fast even when db_path is invalid).
        self._verify_sito(graph, sito)
        # PG-C: resolve shim once at entry, propagate handle to _run/_verify_schema
        # Lazy import to avoid circular: _db_handle imports GraphSyncError from us.
        from ._db_handle import _resolve_db_handle
        handle = _resolve_db_handle(db_path)
        if graphml_path is not None:
            try:
                _hydrate_pyarchinit_data_keys(graph, Path(graphml_path))
            except Exception:
                # Defensive: if hydration fails, the graph still has
                # whatever attributes the s3dgraphy importer preserved.
                pass
        # AI07 Stage B: promote legacy 5.5.x ActivityNodeGroup nodes
        # with spatial group_kind to LocationNodeGroup (in-memory only;
        # emits DeprecationWarning if any). Run after the hydrator so
        # `pyarchinit.<dim>` data keys are visible on node attrs for
        # the fallback detection path.
        try:
            _promote_legacy_activitynodegroup(graph)
        except Exception as _e:
            # Defensive: never block ingestion on a promotion failure.
            import logging as _logging
            _logging.getLogger(__name__).warning(
                "_promote_legacy_activitynodegroup failed, continuing: %s",
                _e,
            )
        # 2. Schema check (accepts handle directly — PG-A shim)
        self._verify_schema(handle)
        # 3. Run the actual ingestion
        return self._run(graph, handle, sito,
                         dry_run=dry_run,
                         create_missing_epochs=create_missing_epochs,
                         graphml_path=graphml_path,
                         sql_apply_groups=sql_apply_groups,
                         _yed_parsed_drafts=_yed_parsed_drafts)

    # ------------------------------------------------------------------ helpers
    def _verify_schema(self, handle) -> None:
        # PG-C (5.7.2-alpha): accepts DbHandle directly from populate_list.
        # The file-existence check is gone (PG has no file); we rely on
        # _columns_of returning empty set on connection / missing-table
        # failure to surface as SchemaMismatchError below.
        from ._db_handle import _columns_of
        try:
            cols = _columns_of(handle.engine, "us_table")
        except Exception as e:
            raise GraphIngestError(f"Cannot read us_table schema: {e}") from e
        if "node_uuid" not in cols:
            raise SchemaMismatchError(
                "us_table.node_uuid column missing — run "
                "scripts/migrations/2026_05_node_uuid_backfill.py --apply")

    def _verify_sito(self, graph, sito: str) -> None:
        """Validate the sito parameter.

        Note: AI04.1 changed semantics — we no longer raise on graph
        nodes carrying a different sito. The user's workflow is "load
        this graph and ingest into MY sito X", so we treat the
        parameter as authoritative. The per-node loop overrides each
        node's sito attribute to *sito* before INSERT/UPDATE.
        """
        if not sito:
            raise SiteMismatchError(
                "sito parameter is mandatory; AI04 only supports "
                "single-site graphs.")

    def _run(self, graph, handle, sito, *, dry_run, create_missing_epochs,
             graphml_path=None, sql_apply_groups=False,
             _yed_parsed_drafts=None):
        inserted = updated = skipped = 0
        epochs_created = 0
        sito_created = False
        applied = 0
        conflicts: list[ConflictRecord] = []
        errors: list[str] = []
        unnumbered: list[str] = []

        # 27 Nov 2026 · one reading of the graph for every row (unit_row)
        from ..unit_row import RowReader
        reader = RowReader(graph)
        from ._db_handle import _columns_of
        try:
            db_cols = set(_columns_of(handle.engine, "us_table"))
        except Exception:
            db_cols = set()
        writable = tuple(c for c in MAPPED_COLUMNS
                         if not db_cols or c in db_cols)

        # Pre-compute per-source rapporti from graph edges so the write
        # path can populate us_table.rapporti as JSON-list-of-lists.
        rapporti_report: dict = {}
        # 27 Nov 2026 (E.D.): ONE edge per relation in the graph, the
        # relation on BOTH rows in us_table — the target row gets the
        # reverse voice («Coperto da», «<», «<<»), as pyArchInit's sheet
        # expects (inverse=True).
        rapporti_by_source = _build_rapporti_from_edges(
            graph, sito, report=rapporti_report, inverse=True)
        # MICRO-LG7: what is not a rapporto is left out and SAID, never
        # dropped in silence (has_same_time above all: pyArchInit has no
        # voice for it yet).
        if rapporti_report.get("excluded"):
            log.info("rapporti: %d written, left out %s",
                     rapporti_report.get("exported", 0),
                     dict(sorted(rapporti_report["excluded"].items())))
        if rapporti_report.get("unnumbered"):
            log.warning("rapporti: towards units declared without a number, left out: %s "
                        "— assign a number first (MICRO-LG11/LG13)",
                        ", ".join(rapporti_report["unnumbered"]))

        # PG-C (5.7.2-alpha): engine.begin() opens an atomic transaction
        # that commits on clean exit / rolls back on exception. Identical
        # semantics to the old sqlite3 BEGIN/COMMIT/ROLLBACK pattern on
        # both SQLite and PostgreSQL backends. dry_run uses the
        # _DryRunRollback sentinel to force rollback at the end.
        try:
            with handle.engine.begin() as conn:
                # Before anything is written: a restored dump's sequences sit
                # behind its rows, and the first INSERT with the serial would
                # collide on the primary key. Runs in a dry run too, which
                # executes the INSERTs before rolling back and would
                # otherwise crash on the preview.
                _resync_pg_serial_sequences(conn, handle)
                # Ensure site_table has a row for `sito` — create if missing.
                count_row = conn.execute(
                    text("SELECT COUNT(*) FROM site_table WHERE sito = :sito"),
                    {"sito": sito},
                ).fetchone()
                if count_row[0] == 0:
                    if not dry_run:
                        conn.execute(
                            text(
                                "INSERT INTO site_table (sito, nazione, regione, "
                                "definizione_sito) VALUES (:sito, '', '', "
                                "'auto-created by AI04 import')"
                            ),
                            {"sito": sito},
                        )
                    sito_created = True
                # the rapporti the site's rows already say, and their language
                site_rapporti = _SiteRapporti(conn, sito)
                for node in graph.nodes:
                    # 27 Nov 2026 · the row is READ FROM THE GRAPH (unit_row):
                    # class, places, documents, epochs, properties — not
                    # from the node's attributes (E.D.: no row fields in
                    # node.data). See _row_payload.
                    payload = _row_payload(reader, node, sito, unnumbered)
                    if payload is None:
                        continue
                    node_uuid, attrs = payload
                    if node_uuid in rapporti_by_source:
                        attrs["rapporti"] = str(rapporti_by_source[node_uuid])
                    # Same resolution as the apply loop below: same-site
                    # UPDATE, another site's row left alone, a copy already in
                    # the target site updated in place.
                    db_row, _eff_uuid = _resolve_target_row(
                        conn, node_uuid, sito, attrs.get("area") or "1",
                        attrs.get("us"), attrs.get("unita_tipo"))
                    if attrs.get("rapporti"):
                        attrs["rapporti"] = site_rapporti.fit(
                            attrs["rapporti"], attrs, db_row)
                    if db_row is None:
                        inserted += 1
                        continue
                    row_changed = False
                    for col in writable:
                        if col not in attrs or col == "node_uuid":
                            # node_uuid is the identity, never a payload: a
                            # copy matched by natural key has its own by
                            # design and a difference there is not a change.
                            continue
                        db_val = db_row.get(col)
                        graph_val = attrs.get(col)
                        if _values_equal(col, db_val, graph_val):
                            continue
                        row_changed = True
                        self._resolver.resolve(
                            db_row=db_row, graph_value=graph_val, field=col)
                        conflicts.append(ConflictRecord(
                            node_uuid=node_uuid, field=col,
                            db_value=db_val, graph_value=graph_val,
                            resolution=ConflictResolution.GRAPH_WINS.value,
                        ))
                    if row_changed:
                        updated += 1
                    else:
                        skipped += 1

                # ---- EpochNode loop ----
                # Read existing (periodo, fase) pairs FOR THIS SITO. The
                # UNIQUE constraint on periodizzazione_table is
                # (sito, periodo, fase) so the same period/phase combo
                # can legitimately exist for a different site.
                existing_epochs = {
                    (r[0], r[1])
                    for r in conn.execute(
                        text(
                            "SELECT CAST(periodo AS TEXT), CAST(fase AS TEXT) "
                            "FROM periodizzazione_table WHERE sito = :sito"
                        ),
                        {"sito": sito},
                    ).fetchall()
                }
                missing_epochs: list[tuple] = []
                for node in graph.nodes:
                    if not _is_epoch_node_local(node):
                        continue
                    # attributes, then data (an epoch read from an em.json
                    # keeps them there), then the id: since #49 the id is
                    # the row's node_uuid and says nothing about the row
                    from ..unit_row import epoch_key
                    periodo, fase = epoch_key(node)
                    if periodo is None:
                        continue
                    key = (str(periodo), str(fase) if fase is not None else "")
                    if key in existing_epochs:
                        continue
                    if create_missing_epochs:
                        epochs_created += 1
                        # Group D writes the actual INSERT here. For dry-run, just count.
                    else:
                        # Coerce periodo back to int for the error payload
                        try:
                            p_int = int(periodo)
                        except (TypeError, ValueError):
                            p_int = periodo
                        missing_epochs.append((p_int, str(fase)))
                if missing_epochs:
                    # rollback now and let the outer except GraphSyncError
                    # branch re-raise (it also calls rollback, which is a
                    # no-op once the transaction is already rolled back).
                    raise MissingEpochError(missing=missing_epochs)

                # ---- Write block (Group D): INSERT new rows + UPDATE existing ----
                # In dry-run mode, this loop is skipped entirely and the
                # transaction is rolled back below. In write mode, we re-walk
                # graph.nodes to replay the same decisions made in the
                # detection loop above, this time issuing actual SQL writes.
                if not dry_run:
                    for node in graph.nodes:
                        payload = _row_payload(reader, node, sito, None)
                        if payload is None:
                            continue
                        node_uuid, attrs = payload
                        # area is part of the UNIQUE constraint
                        # (sito, area, us, unita_tipo) — default to "1"
                        # if the graph doesn't carry it.
                        if "area" not in attrs or attrs["area"] is None:
                            attrs["area"] = "1"
                        # rapporti from edges (#4): walk graph edges grouped
                        # by source node_id and serialise as the pyarchinit
                        # list-of-lists format. Edges-derived takes priority
                        # over a graphml-hydrated rapporti string because
                        # the latter may carry the SOURCE sito (e.g.
                        # "TestSite") which we want overridden to the
                        # target sito.
                        if node_uuid in rapporti_by_source:
                            attrs["rapporti"] = str(
                                rapporti_by_source[node_uuid])
                        elif "rapporti" in attrs and attrs["rapporti"]:
                            # Hydrated string — rewrite the sito in each
                            # rapporto to the target sito.
                            attrs["rapporti"] = _rewrite_rapporti_sito(
                                attrs["rapporti"], sito)
                        # periodizzazione from has_first_epoch edges (#5).
                        p_iniz, f_iniz = _find_first_epoch(
                            graph, node_uuid)
                        if p_iniz is not None and (
                                "periodo_iniziale" not in attrs
                                or not attrs["periodo_iniziale"]):
                            attrs["periodo_iniziale"] = str(p_iniz)
                        if f_iniz is not None and (
                                "fase_iniziale" not in attrs
                                or not attrs["fase_iniziale"]):
                            attrs["fase_iniziale"] = str(f_iniz)
                        existing, eff_uuid = _resolve_target_row(
                            conn, node_uuid, sito, attrs.get("area") or "1",
                            attrs.get("us"), attrs.get("unita_tipo"))
                        if attrs.get("rapporti"):
                            attrs["rapporti"] = site_rapporti.fit(
                                attrs["rapporti"], attrs, existing)
                        col_payload = {col: attrs.get(col)
                                       for col in writable
                                       if col in attrs}
                        col_payload["node_uuid"] = eff_uuid
                        col_payload["sito"] = sito
                        if existing is None:
                            # INSERT. A new row whose unit has no relation
                            # says so as pyArchInit does, «[]» (27 Nov 2026:
                            # it was NULL — the graph knows all its edges)
                            if "rapporti" in writable:
                                col_payload.setdefault("rapporti", "[]")
                            cols = list(col_payload.keys())
                            placeholders = ",".join(f":{c}" for c in cols)
                            col_list = ",".join(cols)
                            conn.execute(
                                text(
                                    f"INSERT INTO us_table ({col_list}) VALUES "
                                    f"({placeholders})"
                                ),
                                {c: col_payload[c] for c in cols},
                            )
                            applied += 1
                        else:
                            # UPDATE selettivo: only the MAPPED_COLUMNS that
                            # actually differ. node_uuid is the identity and
                            # is never rewritten. Any column not in attrs and
                            # any us_table column not in MAPPED_COLUMNS is
                            # left untouched (preserves descrizione, foto,
                            # etc.).
                            db_row = existing
                            diff_cols = []
                            diff_vals = []
                            for col in writable:
                                if col not in attrs or col == "node_uuid":
                                    continue
                                if _values_equal(col, db_row.get(col),
                                                  attrs.get(col)):
                                    continue
                                diff_cols.append(col)
                                diff_vals.append(attrs.get(col))
                            if diff_cols:
                                set_clause = ", ".join(
                                    f"{c} = :{c}" for c in diff_cols)
                                params = {c: v for c, v in zip(diff_cols, diff_vals)}
                                params["__node_uuid"] = eff_uuid
                                conn.execute(
                                    text(
                                        f"UPDATE us_table SET {set_clause} "
                                        f"WHERE node_uuid = :__node_uuid"
                                    ),
                                    params,
                                )
                                applied += 1

                    # Epoch INSERT (D5-B path, write mode only).
                    # Populate cron_iniziale/cron_finale and datazione when
                    # the EpochNode carries them. start_time/end_time are
                    # numeric (year), datazione is the human label.
                    if create_missing_epochs:
                        for node in graph.nodes:
                            if not _is_epoch_node_local(node):
                                continue
                            eattrs = getattr(node, "attributes", None) or {}
                            # attributes, data, then the id (#49: see above)
                            from ..unit_row import epoch_key
                            periodo, fase = epoch_key(node)
                            if periodo is None:
                                continue
                            ekey = (str(periodo),
                                    str(fase) if fase is not None else "")
                            if ekey in existing_epochs:
                                # a row made before #49 (no node_uuid): it
                                # learns the epoch's id, never overwrites one
                                epoch_uuid = _epoch_node_uuid(conn, node)
                                if epoch_uuid:
                                    conn.execute(
                                        text(
                                            "UPDATE periodizzazione_table SET node_uuid = :u "
                                            "WHERE sito = :sito AND CAST(periodo AS TEXT) = :p "
                                            "AND CAST(fase AS TEXT) = :f "
                                            "AND (node_uuid IS NULL OR node_uuid = '')"),
                                        {"u": epoch_uuid, "sito": sito,
                                         "p": ekey[0], "f": ekey[1]})
                                continue
                            # 27 Nov 2026 (E.D.): the row is read from the
                            # EpochNode's own fields (unit_row.epoch_columns):
                            # start_time / end_time, name, description.
                            from ..unit_row import epoch_columns
                            ecols = epoch_columns(node)
                            descrizione = ecols.get("descrizione", "")
                            cron_ini = ecols.get("cron_iniziale")
                            cron_fin = ecols.get("cron_finale")
                            # cron columns are INTEGER in pyarchinit; 0 is
                            # the placeholder of an epoch with no span
                            cron_ini_i = cron_ini if cron_ini not in (None, 0) else None
                            cron_fin_i = cron_fin if cron_fin not in (None, 0) else None
                            # datazione_estesa: the epoch's description,
                            # else its name (external graphs).
                            datazione = (eattrs.get("datazione")
                                         or ecols.get("datazione_estesa")
                                         or descrizione)
                            # The UNIQUE constraint on periodizzazione_table
                            # is (sito, periodo, fase), so populate sito.
                            try:
                                periodo_i = int(periodo)
                            except (TypeError, ValueError):
                                periodo_i = None
                            # #49: the row keeps the epoch's id as its
                            # node_uuid, so the next export names the epoch
                            # as the room does
                            epoch_uuid = _epoch_node_uuid(conn, node)
                            conn.execute(
                                text(
                                    "INSERT INTO periodizzazione_table "
                                    "(sito, periodo, fase, descrizione, "
                                    " cron_iniziale, cron_finale, "
                                    " datazione_estesa"
                                    + (", node_uuid" if epoch_uuid else "") + ") "
                                    "VALUES (:sito, :periodo, :fase, :descrizione, "
                                    " :cron_ini, :cron_fin, :datazione"
                                    + (", :node_uuid" if epoch_uuid else "") + ")"
                                ),
                                {
                                    "sito": sito, "periodo": periodo_i, "fase": fase,
                                    "descrizione": descrizione,
                                    "cron_ini": cron_ini_i, "cron_fin": cron_fin_i,
                                    "datazione": datazione, "node_uuid": epoch_uuid,
                                },
                            )

                # AI06 D.2: optional SQL UPDATE from group folders in the
                # source GraphML. Runs INSIDE the same atomic transaction
                # so a failure here rolls back everything (AI04 contract
                # preserved). Default safe — gated by sql_apply_groups=True.
                if sql_apply_groups and not dry_run and graphml_path:
                    applied += _apply_group_folders_to_sql(
                        conn, Path(graphml_path), sito)

                # PG-C: at the very end of a dry-run, raise the
                # internal sentinel to force engine.begin() to roll
                # back. Clean exit (success path) auto-commits.
                if dry_run:
                    raise _DryRunRollback()
        except _DryRunRollback:
            pass  # dry-run completed; rollback already happened
        except GraphSyncError:
            # engine.begin() already rolled back on the exception path;
            # just re-raise so the caller sees the same error type.
            raise
        except Exception as e:
            raise GraphIngestError(f"Ingest failed: {e}") from e

        return IngestResult(
            applied=applied,
            inserted=inserted, updated=updated, skipped=skipped,
            epochs_created=epochs_created,
            conflicts=tuple(conflicts), errors=tuple(errors),
            dry_run=dry_run,
            parsed_drafts=_yed_parsed_drafts,
            unnumbered=tuple(unnumbered),
        )


# AI06 D.2: SQL columns that map 1:1 to a SQL-derived group_kind.
# Ad-hoc groups (any other kind) NEVER touch SQL — they live in the
# GroupStore graphml file (AC-14).
_GROUP_KIND_TO_COL: frozenset = frozenset({
    "area", "struttura", "attivita", "settore",
    "ambient", "saggio", "quad_par",
})


# AI07: subset of SQL-backed kinds that map to LocationNodeGroup.
# Excludes "attivita" (Q1 — stays as ActivityNodeGroup) and "adhoc"
# (already LocationNodeGroup at projection time).
SQL_BACKED_KINDS_SPATIAL: frozenset = frozenset({
    "area", "struttura", "settore", "ambient", "saggio", "quad_par",
})


# AI07: dimension → s3dgraphy LocationNodeGroup.kind enum value
_DIM_TO_KIND: dict = {
    "area":      "study",
    "settore":   "study",
    "saggio":    "study",
    "quad_par":  "study",
    "struttura": "functional",
    "ambient":   "functional",
}


def _promote_legacy_activitynodegroup(graph) -> int:
    """AI07 Stage B: scan *graph* for ActivityNodeGroup nodes whose
    attributes carry ``group_kind`` ∈ ``SQL_BACKED_KINDS_SPATIAL``, and
    promote them in-memory to ``LocationNodeGroup`` with ``kind`` set
    per :data:`_DIM_TO_KIND`. Also rewires incoming ``is_in_activity``
    edges to ``is_in_location``.

    Detection: looks at ``node.attributes`` for either:

    - direct key ``'group_kind'`` (newer AI07 exports), or
    - any ``'pyarchinit.<dim>'`` key where ``<dim>`` is in
      ``SQL_BACKED_KINDS_SPATIAL`` (legacy 5.5.x exports that retained
      the data attributes through the importer).

    Emits exactly one ``DeprecationWarning`` per call (not per node) if
    any promotion happens. The warning references AI07 / pyarchinit
    5.6.0+ and instructs the user to re-export to migrate the on-disk
    representation.

    Returns: number of nodes promoted.
    """
    import warnings as _warnings
    from s3dgraphy.nodes.group_node import LocationNodeGroup

    promotions: list = []  # list of (old_node, new_node, group_kind)
    for n in list(graph.nodes):
        if type(n).__name__ != "ActivityNodeGroup":
            continue
        attrs = getattr(n, "attributes", None) or {}
        # Try direct group_kind attribute first
        gk = attrs.get("group_kind")
        if not gk:
            # Fallback: find pyarchinit.<dim> key in attributes
            for key in attrs:
                if isinstance(key, str) and key.startswith("pyarchinit."):
                    candidate = key.split(".", 1)[1]
                    if candidate in SQL_BACKED_KINDS_SPATIAL:
                        gk = candidate
                        break
        if gk not in SQL_BACKED_KINDS_SPATIAL:
            continue  # attivita / adhoc / unknown — leave alone
        kind_enum = _DIM_TO_KIND.get(gk, "functional")
        new_node = LocationNodeGroup(
            node_id=n.node_id,
            name=n.name,
            kind=kind_enum,
            description=getattr(n, "description", "") or "",
        )
        new_node.attributes = dict(attrs)
        # Ensure group_kind is also set as a direct attribute
        new_node.attributes["group_kind"] = gk
        # Re-stamp kind/propagation onto attributes (LocationNodeGroup
        # constructor sets these but we just clobbered the dict)
        new_node.attributes["kind"] = kind_enum
        new_node.attributes.setdefault("propagation", "additive")
        promotions.append((n, new_node, gk))

    if not promotions:
        return 0

    # Replace in-place: Graph.nodes is a list — find indices.
    nodes_list = graph.nodes
    for old, new, _gk in promotions:
        try:
            idx = nodes_list.index(old)
            nodes_list[idx] = new
        except ValueError:
            graph.add_node(new)

    # Rewire is_in_activity → is_in_location for promoted targets.
    promoted_ids = {old.node_id for old, _, _ in promotions}
    for e in getattr(graph, "edges", []):
        target = getattr(e, "edge_target", None)
        etype = getattr(e, "edge_type", None)
        if target in promoted_ids and etype == "is_in_activity":
            try:
                e.edge_type = "is_in_location"
            except (AttributeError, TypeError):
                # Edge may freeze edge_type; skip silently.
                pass
    # nodes swapped in place and edges retyped: the indices are stale
    if hasattr(graph, "invalidate_indices"):
        graph.invalidate_indices()

    n_count = len(promotions)
    _warnings.warn(
        f"Found {n_count} legacy ActivityNodeGroup nodes with "
        f"group_kind in {{area, struttura, settore, ambient, saggio, "
        f"quad_par}}. Promoting in-memory to LocationNodeGroup + kind. "
        f"Re-export the file via 'Esporta Extended Matrix' to migrate "
        f"the on-disk representation. AI07 / pyarchinit 5.6.0+.",
        DeprecationWarning,
        stacklevel=2,
    )
    return n_count


def _apply_group_folders_to_sql(conn, graphml_path: Path, sito: str) -> int:
    """AI07: recursive walker — descend yEd folder-in-folder structures
    and apply ``UPDATE us_table SET <kind>=<group_name>`` per
    SQL-backed folder.

    Toponym / unknown / ad-hoc kinds are skipped (AC-14 unchanged).

    Cycle detection: a `visited` set guards against malformed GraphML
    where folder A contains folder B contains folder A.

    Member US identification: prefer ``pyarchinit.node_uuid`` (when
    available, byte-identical match to the DB row); fall back to
    ``(pyarchinit.us, pyarchinit.area, sito)`` (always available
    because the AI03 enrichment writes those onto every strat node
    regardless of strict_schema).
    """
    try:
        from lxml import etree as _ET
    except ImportError:
        return 0

    NS_G = "{http://graphml.graphdrawing.org/xmlns}"
    NS_Y = "{http://www.yworks.com/xml/graphml}"
    try:
        _tree = _ET.parse(str(graphml_path))
    except Exception:
        return 0
    root = _tree.getroot()

    # Build d-key id → group_kind map (for the basic 7 kinds).
    kid_to_kind: dict = {}
    # Resolve other key ids we may need to identify members.
    node_uuid_kid = None
    us_kid = None
    area_kid = None
    sito_kid = None
    for k in root.findall(f"{NS_G}key"):
        attr_name = k.get("attr.name") or ""
        if not attr_name.startswith("pyarchinit."):
            continue
        short = attr_name.split(".", 1)[1]
        if short in _GROUP_KIND_TO_COL:
            kid_to_kind[k.get("id")] = short
        if short == "node_uuid":
            node_uuid_kid = k.get("id")
        elif short == "us":
            us_kid = k.get("id")
        elif short == "area":
            area_kid = k.get("id")
        elif short == "sito":
            sito_kid = k.get("id")

    visited: set = set()

    def _visit_folder(folder_elem) -> int:
        fid = folder_elem.get("id") or ""
        if fid and fid in visited:
            raise CycleDetectedError(
                f"Cycle detected: folder {fid!r} visited twice"
            )
        if fid:
            visited.add(fid)

        # Discover this folder's group_kind + group_name from data
        # entries. Prefer the explicit pyarchinit.<kind> data key; fall
        # back to NodeLabel text if data key has no text (preserves
        # backwards-compat with AI06 writer where the label IS the
        # canonical name and data text mirrors it).
        group_kind = None
        group_name = None
        for d in folder_elem.findall(f"{NS_G}data"):
            kind = kid_to_kind.get(d.get("key"))
            if kind:
                group_kind = kind
                group_name = (d.text or "").strip() or None
                break
        if group_name is None and group_kind is not None:
            nl = folder_elem.find(f".//{NS_Y}GroupNode/{NS_Y}NodeLabel")
            if nl is not None and (nl.text or "").strip():
                group_name = nl.text.strip()

        inner = folder_elem.find(f"{NS_G}graph")
        if inner is None:
            return 0

        local_applied = 0
        # Apply SQL UPDATE for direct US members of this folder
        # (only if group_kind is SQL-backed — toponym/adhoc skipped).
        if group_kind in _GROUP_KIND_TO_COL and group_name:
            for member in inner.findall(f"{NS_G}node"):
                # Skip nested folders — they get walked recursively below
                if member.get("yfiles.foldertype") == "group":
                    continue
                # Identify US member (prefer node_uuid, fall back to
                # us+area).
                node_uuid = None
                us_val = None
                area_val = None
                for md in member.findall(f"{NS_G}data"):
                    kid = md.get("key")
                    txt = (md.text or "").strip()
                    if not txt:
                        continue
                    if kid == node_uuid_kid:
                        node_uuid = txt
                    elif kid == us_kid:
                        us_val = txt
                    elif kid == area_kid:
                        area_val = txt
                if node_uuid:
                    upd_result = conn.execute(
                        text(
                            f"UPDATE us_table SET {group_kind}=:group_name "
                            f"WHERE node_uuid=:node_uuid AND sito=:sito"
                        ),
                        {"group_name": group_name, "node_uuid": node_uuid, "sito": sito},
                    )
                    local_applied += (
                        upd_result.rowcount
                        if upd_result.rowcount and upd_result.rowcount > 0
                        else 0)
                elif us_val:
                    # Fall back to (us, area, sito) match.
                    area_val = area_val or "1"
                    upd_result = conn.execute(
                        text(
                            f"UPDATE us_table SET {group_kind}=:group_name "
                            f"WHERE us=:us AND area=:area AND sito=:sito"
                        ),
                        {"group_name": group_name, "us": us_val,
                         "area": area_val, "sito": sito},
                    )
                    local_applied += (
                        upd_result.rowcount
                        if upd_result.rowcount and upd_result.rowcount > 0
                        else 0)

        # Recurse into nested folders
        for child in inner.findall(f"{NS_G}node"):
            if child.get("yfiles.foldertype") == "group":
                local_applied += _visit_folder(child)

        return local_applied

    applied = 0
    # Walk top-level folders only (nested ones are visited via
    # recursion). A folder is "top-level" if its parent <graph>'s
    # parent is NOT a <node> (i.e. it lives directly under the root
    # <graph>, not inside another folder's inner <graph>).
    for folder in root.iter(f"{NS_G}node"):
        if folder.get("yfiles.foldertype") != "group":
            continue
        parent = folder.getparent()
        if parent is not None and parent.tag == f"{NS_G}graph":
            grandparent = parent.getparent()
            if grandparent is not None and grandparent.tag == f"{NS_G}node":
                # this folder is nested — skip; it'll be visited by its
                # parent
                continue
        applied += _visit_folder(folder)

    return applied


def _values_equal(col: str, a, b) -> bool:
    """Loose equality matching the conventions in graphml_writer
    enrichment. JSON-serialised columns (rapporti) get parse-then-compare."""
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if col == "rapporti":
        # the same RELATIONS, whatever their order, the casing of the voice
        # and its language («copre» / «Copre» / «Covers»): 27 Nov 2026 —
        # measured on mini_volterra, every row was rewritten for a capital
        # letter. Read through parse_rapporti: (edge, target, direction).
        return _rapporti_relations(a) == _rapporti_relations(b)
    if col == "documentazione":
        # the graph says the documentation PRESENT (one document per «Si»):
        # a checklist whose «Si» are the same is the same checklist, its
        # «No» entries untouched (27 Nov 2026)
        from ..unit_row import documentation_entries
        ea, eb = documentation_entries(a), documentation_entries(b)
        if ea or eb:
            return sorted(ea) == sorted(eb)
    if col in ("area", "settore", "saggio", "ambient", "quad_par"):
        # a place's name is the column's value without its padding
        return str(a).strip() == str(b).strip()
    return str(a) == str(b)


def _rapporti_relations(value) -> frozenset:
    """The relations a ``rapporti`` string says, as
    ``(edge_type, target_us, swap)``, or the raw string when unreadable."""
    from .rapporti import parse_rapporti
    try:
        return frozenset((et, str(t).strip(), bool(sw))
                         for et, t, _a, _s, sw in parse_rapporti(value))
    except Exception:                                   # noqa: BLE001
        return frozenset({("?", str(value), False)})


#: the language of a unit's localized code (pyArchInit's UNIT_TYPE_ABBREV):
#: a hint for a row whose rapporti — and whose site's — say no voice yet
_LANG_OF_CODE = {"SU": "en", "WSU": "en", "SE": "de", "MSE": "de",
                 "UE": "es", "UEM": "es", "USZ": "ro", "ΣΜ": "el", "ΤΣΜ": "el"}


def _fact(row_us: str, label, target) -> Optional[tuple]:
    """The relation a rapporti entry of row *row_us* says, as ONE fact
    whichever row says it: ``(a, b, edge)`` in the canonical reading, the
    pair sorted for a symmetric relation. ``None`` when unreadable."""
    from .rapporti import parse_rapporti
    from .graph_projector import _canonical_reading, _SYMMETRIC_RAPPORTI
    parsed = parse_rapporti([[label, target]])
    if not parsed:
        return None
    et, tgt, _a, _s, swap = parsed[0]
    et, swap = _canonical_reading(et, swap)
    a, b = (str(tgt).strip(), str(row_us).strip()) if swap else \
        (str(row_us).strip(), str(tgt).strip())
    if et in _SYMMETRIC_RAPPORTI:
        a, b = sorted((a, b))
    return (a, b, et)


class _SiteRapporti:
    """What the site's rows already say in ``rapporti`` (27 Nov 2026).

    The graph has one edge per relation and the serialiser writes it on both
    rows (``inverse=True``). Two things are read from the DB so that this
    changes no row that was right:

    - a relation the DB says on ONE row only (a site written that way —
      mini_volterra: «1 copre 2», nothing on 2) is not added to the other
      row of an existing row: the DB already says it. A NEW relation goes on
      both;
    - the voice is said in the row's language: the row's own voice for that
      relation, else the language of its voices, else the site's, else the
      language its localized code says (SU → en…), else Italian."""

    def __init__(self, conn, sito):
        from .rapporti import _coerce_to_list, rapporti_language
        self.by_fact: dict = {}
        entries: list = []
        try:
            rows = conn.execute(
                text("SELECT us, rapporti FROM us_table WHERE sito = :sito"),
                {"sito": sito}).fetchall()
        except Exception:                               # noqa: BLE001
            rows = []
        for us, rap in rows:
            u = str(us).strip() if us is not None else ""
            for entry in _coerce_to_list(rap):
                if not (isinstance(entry, (list, tuple)) and len(entry) >= 2):
                    continue
                entries.append(entry)
                f = _fact(u, entry[0], entry[1])
                if f is not None:
                    self.by_fact.setdefault(f, set()).add(u)
        self.language = rapporti_language(entries)

    def fit(self, value: str, attrs: dict, db_row) -> str:
        import ast
        from .rapporti import rapporti_language
        try:
            entries = ast.literal_eval(str(value))
        except (ValueError, SyntaxError):
            return value
        if not isinstance(entries, list):
            return value
        us = str(attrs.get("us") or "").strip()
        db_value = (db_row or {}).get("rapporti") if db_row is not None else None
        if db_row is not None:
            kept = []
            for entry in entries:
                f = (_fact(us, entry[0], entry[1])
                     if isinstance(entry, (list, tuple)) and len(entry) >= 2 else None)
                rows = self.by_fact.get(f, set()) if f else set()
                if rows and us not in rows:
                    continue  # the DB says it on the other row only
                kept.append(entry)
            entries = kept
        lang = (rapporti_language(db_value) or self.language
                or _LANG_OF_CODE.get(str(attrs.get("unita_tipo") or "")))
        return _relabel_like(str(entries), db_value, lang)


def _relabel_like(new_value: str, db_value, lang: Optional[str] = None) -> str:
    """*new_value* with each verbose voice in the language of the row's own
    ``rapporti`` (*db_value*): the node no longer carries the row's string
    (27 Nov 2026), so the language of «Covers» / «Copre» / «Recouvre» is
    read from the row the value goes into. A relation the row does not have
    is said in *lang* (the row's, or its site's, language), else keeps the
    canonical voice."""
    import ast
    from .rapporti import parse_rapporti, RAPPORTI_TO_EDGE_TYPE, voice_in_language
    try:
        new = ast.literal_eval(str(new_value))
        old = ast.literal_eval(str(db_value)) if db_value else []
    except (ValueError, SyntaxError):
        return new_value
    voice_of: dict = {}
    for entry in old if isinstance(old, list) else []:
        if not (isinstance(entry, (list, tuple)) and len(entry) >= 2):
            continue
        label = str(entry[0]).strip()
        et = RAPPORTI_TO_EDGE_TYPE.get(label.lower())
        if et and not label.startswith((">", "<")):
            voice_of[(et, str(entry[1]).strip())] = label[:1].upper() + label[1:].lower()
    out = []
    for entry in new if isinstance(new, list) else []:
        if isinstance(entry, list) and len(entry) >= 2:
            et = RAPPORTI_TO_EDGE_TYPE.get(str(entry[0]).strip().lower())
            voice = voice_of.get((et, str(entry[1]).strip()))
            if voice:
                entry = [voice] + list(entry[1:])
            elif lang:
                entry = [voice_in_language(str(entry[0]), lang)] + list(entry[1:])
        out.append(entry)
    return str(out)


def _is_synthetic_node(node) -> bool:
    """True for a materialised continuity diamond, by name.

    ``transforms.materialize_continuity`` names them
    ``_synth_BR_<label>``, and a round trip through GraphML or em.json can
    hand one back as a plain stratigraphic unit: the class is gone and the
    name is all that is left to recognise it by. Writing it as a unit gave
    rows like ``us = '_synth_BR_1'``.
    """
    for valore in (getattr(node, "name", None),
                   getattr(node, "node_id", None),
                   (getattr(node, "attributes", None) or {}).get("us")):
        if valore is not None and str(valore).startswith("_synth"):
            return True
    return False


def _is_epoch_node_local(node) -> bool:
    return type(node).__name__ == "EpochNode"


# The Italian-rapporti / unit-type / direction tables previously
# defined inline here moved to `s3dgraphy.sync.rapporti` in v1.6
# (single home for the pyArchInit ↔ canonical-edge translation,
# consumed by graph_ingestor, graphml_writer, graph_projector and
# the yEd-import pipeline alike). The names below are kept as
# private re-export aliases so call sites in this file and in
# `yed_import_pipeline.py` (which already imports
# `_select_rapporti_label` from here) keep working unchanged.
#
# AI07/H.5 follow-up: the verbose-Italian / single-arrow /
# double-arrow dispatch is implemented by `_select_rapporti_label`
# (still defined later in this module — that function moves to
# `s3dgraphy.sync.rapporti` in a follow-up commit). It looks at the
# unita_tipo of BOTH source and target nodes:
#   - both ∈ _CANONICAL_UNIT_TYPES → verbose Italian
#   - either ∈ _CONTINUITY_UNIT_TYPES → single arrow `>` / `<`
#   - otherwise (any other non-canonical) → double arrow `>>` / `<<`
from .rapporti import (
    EDGE_TYPE_TO_RAPPORTI_IT as _EDGE_TYPE_TO_RAPPORTI_IT,
    CANONICAL_UNIT_TYPES as _CANONICAL_UNIT_TYPES,
    CONTINUITY_UNIT_TYPES as _CONTINUITY_UNIT_TYPES,
    EDGE_TYPE_DIRECTION_FORWARD as _EDGE_TYPE_DIRECTION_FORWARD,
)


def _hydrate_pyarchinit_data_keys(graph, graphml_path: Path) -> None:
    """Re-parse the GraphML at *graphml_path* via lxml and merge the
    pyarchinit-specific data keys (`pyarchinit.us`, `pyarchinit.area`,
    `pyarchinit.unita_tipo`, etc.) into graph node attributes.

    This is the IMPORT-side counterpart of
    graphml_writer._embed_pyarchinit_data_keys. s3dgraphy's
    GraphMLImporter strips unknown attributes; we recover the
    pyarchinit-specific ones by reading the same XML directly.

    No-op if the GraphML doesn't contain our custom data keys (older
    files / files from non-pyarchinit producers).
    """
    try:
        from lxml import etree
    except ImportError:
        return

    NS_GRAPHML = "http://graphml.graphdrawing.org/xmlns"
    parser = etree.XMLParser(remove_blank_text=False)
    try:
        tree = etree.parse(str(graphml_path), parser)
    except Exception:
        return
    root = tree.getroot()

    # Build keyid → attr_name index for any key whose attr.name
    # starts with 'pyarchinit.'.
    key_id_to_attr: dict[str, str] = {}
    epochs_meta_kid = None
    for k in root.findall(f"{{{NS_GRAPHML}}}key"):
        attr_named = k.get("attr.name") or ""
        if not attr_named.startswith("pyarchinit."):
            continue
        kid = k.get("id")
        if not kid:
            continue
        if attr_named == "pyarchinit.epochs_meta":
            epochs_meta_kid = kid
            continue
        key_id_to_attr[kid] = attr_named[len("pyarchinit."):]

    # Hydrate EpochNodes from the graph-level JSON blob (#5 H.4 fix).
    if epochs_meta_kid:
        graph_el = root.find(f"{{{NS_GRAPHML}}}graph")
        if graph_el is not None:
            for d_el in graph_el.findall(f"{{{NS_GRAPHML}}}data"):
                if d_el.get("key") != epochs_meta_kid:
                    continue
                try:
                    import json as _json
                    epoch_meta_list = _json.loads(d_el.text or "[]")
                except (ValueError, TypeError):
                    epoch_meta_list = []
                for meta in epoch_meta_list:
                    name = meta.get("name", "")
                    if not name:
                        continue
                    # Find the EpochNode in graph.nodes with same name
                    for n in graph.nodes:
                        if (type(n).__name__ == "EpochNode"
                                and getattr(n, "name", "") == name):
                            attrs = getattr(n, "attributes", None)
                            if attrs is None:
                                try:
                                    n.attributes = {}
                                    attrs = n.attributes
                                except Exception:
                                    continue
                            for key in ("periodo", "fase", "cron_iniziale",
                                        "cron_finale", "datazione_estesa"):
                                if (key in meta
                                        and not attrs.get(key)):
                                    attrs[key] = meta[key]
                            break
                # 27 Nov 2026 · cron_* / datazione_estesa are the epoch's
                # own fields (start_time, end_time, description): read in
                # there, only periodo / fase stay in its data
                from ..unit_row import migrate_legacy_epoch_fields
                migrate_legacy_epoch_fields(graph)
                break

    if not key_id_to_attr:
        return

    # Build EMID → graph node lookup
    emid_to_node = {}
    for n in graph.nodes:
        emid = getattr(n, "node_id", None)
        if emid:
            emid_to_node[emid] = n
    known_emids = set(emid_to_node.keys())

    for node_el in root.iter(f"{{{NS_GRAPHML}}}node"):
        emid = None
        for d_el in node_el.findall(f"{{{NS_GRAPHML}}}data"):
            txt = (d_el.text or "").strip()
            if txt and txt in known_emids:
                emid = txt
                break
        if emid is None:
            continue
        n = emid_to_node[emid]
        attrs = getattr(n, "attributes", None)
        if attrs is None:
            try:
                n.attributes = {}
                attrs = n.attributes
            except Exception:
                continue
        for d_el in node_el.findall(f"{{{NS_GRAPHML}}}data"):
            kid = d_el.get("key")
            if kid not in key_id_to_attr:
                continue
            val = (d_el.text or "").strip()
            if val == "":
                continue
            attr_name = key_id_to_attr[kid]
            # Don't overwrite existing attr unless empty
            if attrs.get(attr_name) in (None, ""):
                attrs[attr_name] = val


def _find_first_epoch(graph, node_uuid: str) -> tuple:
    """Walk has_first_epoch edges from *node_uuid* and return the
    `(periodo, fase)` tuple of the linked EpochNode, or `(None, None)`.

    s3dgraphy's GraphMLImporter strips most attributes but preserves
    edge `edge_type`. The EpochNode keeps `node.name` (e.g. "XV secolo")
    and any `attributes['periodo']` / `attributes['fase']` set by the
    projector. When attrs are stripped, fall back to parsing from
    EpochNode.node_id (which the projector formats as
    `epoch_<periodo>_<fase>`).
    """
    by_id = {}
    for n in graph.nodes:
        nid = getattr(n, "node_id", None)
        if nid:
            by_id[nid] = n
    for e in getattr(graph, "edges", None) or []:
        if getattr(e, "edge_type", None) != "has_first_epoch":
            continue
        if getattr(e, "edge_source", None) != node_uuid:
            continue
        target = by_id.get(getattr(e, "edge_target", None))
        if target is None or not _is_epoch_node_local(target):
            continue
        attrs = getattr(target, "attributes", None) or {}
        periodo = attrs.get("periodo")
        fase = attrs.get("fase")
        if periodo is None:
            # Fall back to parsing the node_id format
            tid = getattr(target, "node_id", "") or ""
            m = _re.match(r"^epoch_([^_]+)_(.+?)(_synthetic)?$", str(tid))
            if m:
                periodo, fase = m.group(1), m.group(2)
        return periodo, fase
    return None, None


def _rewrite_rapporti_sito(rapporti_str: str, target_sito: str) -> str:
    """Parse a pyarchinit rapporti list-of-lists string and rewrite
    the sito (4th element of each rapporto) to *target_sito*. Returns
    the re-serialised string. Defensive — returns the input unchanged
    if parsing fails."""
    if not rapporti_str:
        return rapporti_str
    try:
        import ast
        data = ast.literal_eval(str(rapporti_str))
    except (ValueError, SyntaxError):
        return rapporti_str
    if not isinstance(data, list):
        return rapporti_str
    out = []
    for item in data:
        if isinstance(item, list) and len(item) >= 4:
            new_item = list(item)
            new_item[3] = target_sito
            out.append(new_item)
        else:
            out.append(item)
    return str(out)


# The verbose-vs-shorthand dispatch function, the multilingual
# prefix-strip helper, the class-name → unita_tipo table, the
# rapporti serialiser — all moved into the canonical home
# `s3dgraphy.sync.rapporti` in v1.6 (commit 2 of the canonical-edges
# refactor). The names below are kept as private re-export aliases so
# call sites that still import them from `graph_ingestor` keep
# working unchanged — notably the in-file users below and the
# `from .graph_ingestor import _select_rapporti_label` line in
# `yed_import_pipeline.py:1073`.
from .rapporti import (
    S3DGRAPHY_TYPE_TO_UNITA_TIPO as _S3DGRAPHY_TYPE_TO_UNITA_TIPO,
    strip_us_prefix as _strip_us_prefix,
    resolve_unita_tipo_for_dispatch as _resolve_unita_tipo_for_dispatch,
    select_rapporti_label as _select_rapporti_label,
    serialize_rapporti_from_edges as _build_rapporti_from_edges,
)
from ..rapporti import is_declared_unnumbered as _is_declared_unnumbered  # MICRO-LG11/LG13

# The `re` module was historically imported here as `_re` (right above
# the now-extracted `_strip_us_prefix` regex). Two unrelated call
# sites in this file (the epoch-id parser at ~line 673 and the
# periodizzazione-row matcher at ~line 1233) still reach for `_re`,
# so we keep the local alias to avoid name-error regressions.
import re as _re


#: the ids an epoch takes when its row has no node_uuid: the projector's
#: fallback and the pyarchinit importer's own
_EPOCH_FALLBACK_ID = _re.compile(r"^epoch(_|::)")


def _epoch_node_uuid(conn, node):
    """The ``periodizzazione_table.node_uuid`` an epoch's row takes (#49):
    the EpochNode's id, unless it is a fallback name (``epoch_<p>_<f>``,
    ``epoch::…``), the table has no such column, or another row (of another
    site) already holds it — then None, and the row is written without."""
    from ._db_handle import _columns_of
    nid = str(getattr(node, "node_id", "") or "").strip()
    if not nid or _EPOCH_FALLBACK_ID.match(nid):
        return None
    try:
        if "node_uuid" not in _columns_of(conn.engine, "periodizzazione_table"):
            return None
        taken = conn.execute(
            text("SELECT 1 FROM periodizzazione_table WHERE node_uuid = :u LIMIT 1"),
            {"u": nid}).fetchone()
    except Exception:
        return None
    return None if taken else nid


def _row_payload(reader, node, sito, unnumbered):
    """``(node_uuid, columns)`` of the us_table row *node* stands for, or
    ``None`` when it stands for none.

    A row is a unit or a paradata row born from one (``node_uuid``): the
    stratigraphic classes, a DocumentNode that is not one the importer
    GENERATED from a row's columns (the checklist ``<unit>_doc_<label>``,
    the file ``doc::path::…`` — written as rows until 27 Nov 2026: 130 rows
    named «Fotografie», «Planimetrie», «zioni» on pyArchInit's demo), and
    the Combinar / Extractor / property / CON rows, now of their own class,
    when they carry ``node_uuid``. The columns are read from the graph
    (:class:`unit_row.RowReader`), the site is the caller's."""
    from ..unit_row import is_generated_document, is_row_born
    from ..nodes.stratigraphic_node import StratigraphicNode
    type_name = type(node).__name__
    if type_name in _NON_STRAT_TYPES and not (
            type_name in _ROW_BORN_TYPES and is_row_born(node)):
        return None
    # only units, documents and the rows born as paradata: a ResourceNode
    # (the GIS layer the footprints cite) became a row «US» until 27 Nov 2026
    if not (isinstance(node, StratigraphicNode) or type_name == "DocumentNode"
            or is_row_born(node)):
        return None
    if _is_synthetic_node(node):
        return None
    if is_generated_document(node) or reader.is_layer_document(node):
        return None
    attrs = reader.columns(node)
    node_uuid = attrs.get("node_uuid") or getattr(node, "node_id", None)
    if not node_uuid:
        return None
    # MICRO-LG11 / LG13: a unit DECLARED without a number (data.unnumbered)
    # is never written in us_table. Said, not invented.
    if _is_declared_unnumbered(node):
        if unnumbered is not None:
            unnumbered.append(str(getattr(node, "name", "") or node_uuid))
        return None
    if not attrs.get("us"):
        return None
    # the site is the caller's (#3 H.4): a graph made for ANY site goes in
    attrs["sito"] = sito
    legacy_rapporti = None
    for bag in (getattr(node, "attributes", None), getattr(node, "data", None)):
        if isinstance(bag, dict) and bag.get("rapporti"):
            legacy_rapporti = bag["rapporti"]
            break
    if legacy_rapporti and "rapporti" not in attrs:
        attrs["rapporti"] = str(legacy_rapporti)
    return str(node_uuid), attrs


#: Classes skipped unless the node was born from a us_table row (27 Nov
#: 2026): the paradata rows and the CON row now come in with their class.
_ROW_BORN_TYPES: frozenset = frozenset({
    "CombinerNode", "ExtractorNode", "PropertyNode", "ContinuityNode",
})


def _resolve_unita_tipo(node, attrs: dict) -> str | None:
    """Return the unita_tipo for *node*, prefering attrs (set by
    GraphProjector) over s3dgraphy class name (when graphml round-trip
    has stripped attrs)."""
    if attrs.get("unita_tipo"):
        return str(attrs["unita_tipo"])
    # 1.6.12 · a masonry US goes back to pyArchInit as a USM row; 1.6.13 · a
    # coating US as a USR row, or with the code it came in with (USS, WSU…)
    from ..nodes.stratigraphic_node import unit_code
    code = unit_code(node)
    if code:
        return code
    type_name = type(node).__name__
    return _S3DGRAPHY_TYPE_TO_UNITA_TIPO.get(type_name)


# Node types that have no us_table counterpart and must be skipped by
# the per-node loop. EpochNode is in its own loop and intentionally
# excluded from this set so the EpochNode branch can still see it.
# Note: DocumentNode is INCLUDED in the per-node loop (us_table.unita_tipo
# = 'DOC' is supported) — see #6 H.4 fix. The DocumentNode.url value is
# written to us_table.documentazione during INSERT/UPDATE.
_NON_STRAT_TYPES: frozenset[str] = frozenset({
    "EpochNode",
    "GeoPositionNode",
    "PropertyNode",
    "ParadataNodeGroup",
    "AuthorNode",
    "LicenseNode",
    "EmbargoNode",
    "ExtractorNode",
    "CombinerNode",
    "VirtualSpecialFindUnit",  # paradata-only, AI05 territory
    # AI06: Group folder nodes — never written to us_table.
    "GroupNode",
    "ActivityNodeGroup",
    "LocationNodeGroup",       # AI07: new spatial group node class
    "TimeBranchNodeGroup",
    # The graph's own scaffolding. A ContinuityNode is the end of a unit's
    # life, derived from the epochs and synthesised by
    # transforms.materialize_continuity; a GraphNode stands for the document.
    # us_table has no row for either — and no unita_tipo that fits them.
    "ContinuityNode",
    "GraphNode",
    # The HDT-O chain (E.D., 11 Oct 2026: every projected graph declares its
    # study, hdto.declare_hdto): a study, a heritage, a twin, a project are
    # not units, and us_table has no row for them.
    "StudyNode",
    "HeritageEntityNode",
    "HDTNode",
    "ProjectNode",
    # MICRO-PT42: the valuation (HC10) and the declaration (HC12) of a work
    # are acts on value, not units.
    "HeritageValuationNode",
    "HeritageDeclarationEventNode",
    # MICRO-PT45: a group or community (E74) is an actor, not a unit.
    "CommunityNode",
    # MICRO-DM1: a sample (S13) is matter taken from a unit, not a unit.
    "SampleNode",
    # E.D. 23 Dec 2026: a bag of finds holds finds of a unit, it is not a unit.
    "FindsBagNode",
})
