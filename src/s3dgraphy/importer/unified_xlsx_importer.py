"""
UnifiedXLSXImporter — single-file xlsx importer for the Extended Matrix.

Reads a ``em_data.xlsx`` file produced by StratiMiner (DP-02) and builds a
complete s3dgraphy Graph in memory: stratigraphic units, epochs, qualia,
relations, and the full paradata chain (PropertyNode → ExtractorNode →
DocumentNode, with AuthorNode / AuthorAINode attached to the extractor or
directly to the PropertyNode).

Unlike the legacy two-file pipeline (MappedXLSXImporter + QualiaImporter),
this importer consumes a single workbook with five typed sheets:

  1. ``Units``     — stratigraphic unit declarations (ID, TYPE, NAME).
  2. ``Epochs``    — swimlane declarations (ID, NAME, START, END, COLOR,
                      optional PARENT).
  3. ``Claims``    — long-table, one row per claim about a unit/epoch:
                      qualia values, epoch assignment, stratigraphic
                      relations, each with its own attribution.
  4. ``Authors``   — normalized catalog of claim authors (human A.xx or
                      AI AI.xx).
  5. ``Documents`` — normalized catalog of source PDFs/reports.

The schema and semantics are described in the template
``s3dgraphy/templates/em_data_template.xlsx``.

Claim row semantics
-------------------

Each Claims row is one of:

* **Scalar qualia** (``PROPERTY_TYPE`` ∈ {definition, material_type,
  length, width, height, shape, conservation_state, comparanda,
  interpretation, ...}):
  creates a ``PropertyNode`` attached to ``TARGET_ID`` via
  ``has_property``. ``VALUE`` is the qualia content.

* **Inherited qualia** (a scalar ``PROPERTY_TYPE`` WITH a ``TARGET2_ID``):
  ``TARGET_ID`` instantiates the property that ``TARGET2_ID`` owns (a USV/s
  taking the ``material`` of the US it completes). No second PropertyNode is
  minted: ``TARGET_ID —has_property→`` the original's property, marked
  ``inherited`` (``s3dgraphy.ownership``). ``VALUE`` is a copy for the reader,
  used only to choose when the original has several properties of that type;
  the attribution columns are ignored (the chain belongs to the property).
  Written by the exporter for a property with several owners.

* **Temporal qualia** (``PROPERTY_TYPE`` ∈ {``absolute_time_start``,
  ``absolute_time_end``}):
  same as scalar, but the PropertyNode's ``property_type`` is set so
  the DP-32 resolver and A.1 compaction pick it up.

* **Epoch membership** (``PROPERTY_TYPE`` = ``has_first_epoch``,
  or the deprecated alias ``belongs_to_epoch`` — kept for backward
  compat with prompt ≤ v5.2): creates a ``has_first_epoch`` edge
  from ``TARGET_ID`` (unit) to
  the Epochs row identified by ``VALUE`` or ``TARGET2_ID``.

* **Stratigraphic relation** (``PROPERTY_TYPE`` ∈ ``_RELATION_TYPES``):
  creates a directed edge from ``TARGET_ID`` to ``TARGET2_ID`` with
  that edge_type. ``is_part_of`` goes the same way (child → container)
  but is containment, not order.

An Epochs row with an empty ``START`` or ``END`` gets ``None`` for that
bound — unknown, never 0.

An Epochs row may name a ``PARENT`` (the ``ID`` of another epoch): the
importer writes ``has_sub_epoch`` PARENT → epoch. The nesting is an
ASSERTION of the table and is never inferred from START/END — 166–180
sitting inside 101–200 proves nothing on its own. An unknown PARENT, a
self-reference or a cycle is a warning and no edge.

Claims about an epoch (``TARGET_ID`` = an Epochs.ID, e.g.
``absolute_time_start``) attach DIRECTLY: ``EpochNode —has_property→
PropertyNode`` with the same extractor/document/author/combiner chain as a
unit's claims (connections datamodel 1.6.21). No ParadataNodeGroup is
created: a group is a grouping a consumer may add later, not a passage.

Attribution
-----------

For every claim row, one or two attribution triples
``(EXTRACTOR_i, SOURCE_i, AUTHOR_i)`` may be present.

``SOURCE_i`` is generic: it names what the extractor read, and the importer
resolves the kind from the id — a ``Documents.ID`` (a document wins when the
two catalogs share an id), else a ``Units.ID`` (an extractor may read from a
unit: connections 1.6.24). An annotation region (``AnnotationRegionNode``) is
also a legitimate source, but the workbook has no sheet that declares one, so
its id cannot resolve here and is reported like any unknown source. An id
that resolves to nothing is a warning and the extractor stays without its
source, as an unknown document always did. ``DOCUMENT_i`` is the older name
of the same column, still read — as ``SOURCE_i``, never lost — for the sheets
already written; the exporter writes ``SOURCE_i``.

* If ``EXTRACTOR_i`` populated: create an ExtractorNode with that text,
  link ``ExtractorNode → extracted_from → <the source>`` and
  ``PropertyNode → has_data_provenance → ExtractorNode``; the extractor is
  named ``<source>.<nn>`` whatever the source's kind. If
  ``AUTHOR_i`` is also populated, link
  ``ExtractorNode → has_author → AuthorNode/AuthorAINode`` (subclass
  chosen from ``AUTHOR_KIND_i`` and the Authors sheet).
* If ``EXTRACTOR_i`` is empty but ``AUTHOR_i`` is populated: attach
  ``has_author`` directly to the PropertyNode (claim stated without
  an AI extraction step — e.g. the user declared it themselves).
* If both extractor_1 and extractor_2 populated AND
  ``COMBINER_REASONING`` present: create a ``CombinerNode`` between
  the PropertyNode and the two extractors (``PropertyNode →
  has_data_provenance → CombinerNode``, ``CombinerNode → combines →
  ExtractorNode_i``).

For relational claims the extractor chain hangs off the edge's
``attributes`` dict (``authored_by_id`` / ``authored_by_kind`` /
``document_id``) rather than creating nodes — edges are the natural
subject of a relational claim's attribution.
"""

import os
import uuid
from typing import Dict, List, Optional, Tuple

import pandas as pd

from ..graph import Graph
from ..nodes.stratigraphic_node import StratigraphicUnit
from ..nodes.epoch_node import EpochNode
from ..nodes.author_node import AuthorNode, AuthorAINode
from ..nodes.document_node import (
    DocumentNode, DOCUMENT_ROLES, DOCUMENT_CONTENT_NATURES,
    DOCUMENT_GEOMETRIES,
)
from ..nodes.extractor_node import ExtractorNode
from ..nodes.combiner_node import CombinerNode
from ..nodes.property_node import PropertyNode
from ..utils.utils import apply_legacy_kind, get_stratigraphic_node_class
from ..value_range import shown_value


# Edge types that a Claims row may declare as a relation (TARGET_ID →
# TARGET2_ID). The ORDER relations are kept in sync with
# Graph._SOURCE_IS_MORE_RECENT / _TARGET_IS_MORE_RECENT and the yEd palette
# conventions.
#
# ``is_part_of`` is here too but is NOT an order relation: it is the nesting
# axis (Graph.CONTAINMENT_EDGE — a hearth inside a layer, a reused block walled
# into a channel), child → container, the same verso the GraphML importer gives
# a node drawn inside a group. It must never be added to the MORE_RECENT sets.
# Before it was listed, an ``is_part_of`` row fell through to the qualia branch
# and became a PropertyNode with an empty VALUE: the containment vanished
# without a warning.
_RELATION_TYPES = frozenset({
    "is_after", "is_before",
    "overlies", "is_overlain_by",
    "cuts", "is_cut_by",
    "fills", "is_filled_by",
    "abuts", "is_abutted_by",
    "bonded_to", "equals",
    "has_same_time", "contrasts_with", "changed_from",
    "is_part_of",
})



def _canonical_spelling(prop_type: str) -> str:
    """The name the datamodel writes for this PROPERTY_TYPE: an older spelling
    (`spelling_of`) comes back as its canonical, anything else unchanged —
    reverses included, which `_RELATION_TYPES` already lists and the edge keeps.
    Asked of the datamodel so that no second alias table lives here."""
    from ..edges.connections_loader import get_connections_datamodel
    entry = get_connections_datamodel().get_edge_definition(prop_type) or {}
    return str(entry.get("spelling_of") or prop_type)


# Property types that mean "temporal seed for chronology resolver"
_TEMPORAL_PROPERTIES = frozenset({"absolute_time_start", "absolute_time_end"})

#: MICRO-LG3b · the documentary units, for which «observed in a campaign» is a
#: window of dating (:meth:`UnifiedXLSXImporter._mark_observed_in_campaigns`).
_DOCUMENTARY_TYPES = frozenset({"USD", "serUSD"})

# Namespace for the derived node/edge ids (see UnifiedXLSXImporter._mint).
# A fixed, arbitrary UUID: its only job is to keep these uuid5 values from
# colliding with uuid5 values some other producer derives from the same
# strings. It must NEVER change — every id this importer has ever written
# depends on it.
_ID_NAMESPACE = uuid.UUID("6f1a2c94-0b8e-5d3a-9c47-a1b2c3d4e5f6")


class UnifiedXLSXImporter:
    """Import a unified ``em_data.xlsx`` file into a fresh s3dgraphy Graph.

    Usage::

        importer = UnifiedXLSXImporter("em_data.xlsx", graph_id="great_temple")
        graph = importer.parse()

    After ``parse()``:

    * ``importer.graph`` is the populated Graph (also returned).
    * ``importer.warnings`` collects non-fatal issues (unknown references,
      duplicate declarations, ...). They are also appended to
      ``graph.warnings``.
    * ``importer.stats`` reports how many rows of each sheet were read
      and how many nodes/edges were created.
    """

    # Expected sheet names. The importer fails fast if any is missing.
    _SHEETS = ("Units", "Epochs", "Claims", "Authors", "Documents")

    #: The columns each sheet carries, in the order the extraction prompt
    #: describes them (``data/StratiMiner_Extraction_Prompt.md``, Sheets 1-5).
    #:
    #: The importer itself reads cells BY NAME and does not need this; it exists
    #: for the other direction — a *writer* materialising the table from
    #: extracted rows (the Path-A materialiser, or a hand-built fixture) has to
    #: put the header row somewhere, and the only defensible somewhere is next
    #: to the code that consumes it. The alternative, parsing the markdown
    #: tables out of the prompt template at runtime, makes prose load-bearing.
    #:
    #: ``test_stratiminer_api.py`` asserts every name here appears in the
    #: template, so the two descriptions cannot drift apart in silence.
    _COLUMNS = {
        "Units": ("ID", "TYPE", "NAME"),
        "Epochs": ("ID", "NAME", "START", "END", "COLOR", "PARENT"),
        "Authors": ("ID", "KIND", "DISPLAY_NAME", "ORCID", "AFFILIATION"),
        "Documents": ("ID", "FILENAME", "TITLE", "YEAR", "AUTHOR_IDS",
                      "ROLE", "CONTENT_NATURE", "GEOMETRY"),
        "Claims": ("TARGET_ID", "TARGET2_ID", "PROPERTY_TYPE", "VALUE",
                   "UNITS", "COMBINER_REASONING",
                   "EXTRACTOR_1", "SOURCE_1", "AUTHOR_1", "AUTHOR_KIND_1",
                   "EXTRACTOR_2", "SOURCE_2", "AUTHOR_2", "AUTHOR_KIND_2"),
    }

    #: Columns a sheet MAY carry that the extraction prompt does not ask of the
    #: model: they are written by whoever launches StratiMiner, not by the model,
    #: so they are declared here and not in ``_COLUMNS`` (which the template and
    #: the prompt describe, ``test_stratiminer_api.py``). A sheet without them
    #: imports as before.
    #:
    #: ``Authors.LAUNCHED_BY`` (MICRO-SMK2, E.D. 1 Jan 2027, 15:31), on the row of
    #: a model (``KIND`` = ``extractor``): who launched it, an ``ID`` of the
    #: Authors sheet (``A.xx``) or an ORCID iD. What that model wrote is marked
    #: with ``used_by`` = that person: ``ai_assisted.launched_by`` and an author
    #: beside the model until somebody verifies (MICRO-SF253f/g).
    _OPTIONAL_COLUMNS = {
        "Authors": ("LAUNCHED_BY",),
    }

    #: Older names a sheet already written may carry, read as the canonical
    #: column without the "consider updating" warning the drift aliases get:
    #: they were right when the sheet was written. When a sheet has both, the
    #: canonical wins cell by cell and the old one fills its blanks — a value
    #: is never dropped, and a disagreement is a warning.
    _LEGACY_COLUMNS: Dict[str, Dict[str, str]] = {
        "Claims": {"DOCUMENT_1": "SOURCE_1", "DOCUMENT_2": "SOURCE_2"},
    }

    #: Sheet order for a written workbook: catalogs before the long table, as
    #: the prompt presents them, so a human opening the file reads it in the
    #: order it was explained. Reading order is ``_SHEETS`` and is a different
    #: concern (dependencies first).
    _WRITE_ORDER = ("Units", "Epochs", "Authors", "Documents", "Claims")

    def __init__(self, filepath: str, graph_id: Optional[str] = None):
        self.filepath = filepath
        self.graph_id = graph_id or os.path.splitext(
            os.path.basename(filepath))[0]
        self.graph = Graph(graph_id=self.graph_id)
        self.warnings: List[str] = []
        self.stats: Dict[str, int] = {}

        # Lookup maps populated during parse.
        self._author_by_id: Dict[str, object] = {}
        # Authors.LAUNCHED_BY of a model row: AuthorAINode id -> what the cell says.
        self._launched_by_cell: Dict[str, str] = {}
        # the ORCID column of the human rows, to find who LAUNCHED_BY names by iD
        self._author_by_orcid: Dict[str, object] = {}
        # model id -> who LAUNCHED_BY names once resolved (None: nobody, warned)
        self._launcher_resolved: Dict[str, Optional[str]] = {}
        self._document_by_id: Dict[str, DocumentNode] = {}
        self._epoch_by_id: Dict[str, EpochNode] = {}
        self._unit_by_id: Dict[str, object] = {}
        # Scalar rows with a TARGET2_ID: inherited properties, linked last.
        self._inherited_rows: List[tuple] = []
        # MICRO-LG3 · observed in a campaign: each document's (year, role),
        # and the documents each unit's claims cite.
        self._doc_meta: Dict[str, tuple] = {}
        self._unit_docs: Dict[str, List[str]] = {}

        # Counters for generating paradata serials on the fly (for
        # extractor / combiner short codes).
        self._extractor_counters: Dict[str, int] = {}
        self._combiner_counter = 0

    # ------------------------------------------------------------------
    # Identity
    # ------------------------------------------------------------------

    def _mint(self, kind: str, key: str) -> str:
        """A node/edge id DERIVED from the row's own identifier, not minted at
        random.

        The whole point of ``em_data.xlsx`` as an intermediate is that the step
        from table to graph is reproducible: edit one cell, re-import, and get
        the same document apart from what you changed. With ``uuid4`` that was
        false in the way that is hardest to notice — the graph looked right, but
        every id was new, so two generations of the same table could not be
        diffed or merged, and anything keyed on ``node_id`` (a saved layout, an
        annotation, an EMStudio ``from-sketch`` arrangement) silently detached
        on every re-run.

        The sheets already carry the stable key this needs: ``U1``, ``E1``,
        ``A.01``, ``D.01``, and for synthesised paradata the short code the
        parser assigns in reading order (``C.01``, ``D.01.02``).

        ``graph_id`` is part of the key on purpose. Without it two different
        sites that both number a unit ``U1`` would mint the SAME uuid, and
        merging their graphs would collapse two distinct units into one — a
        quiet data loss, far worse than the cost paid here: renaming the
        workbook (``graph_id`` defaults to its basename) re-mints the ids, so
        pass an explicit ``graph_id`` when the file name is not stable.
        """
        return str(uuid.uuid5(_ID_NAMESPACE,
                              f"{self.graph_id}|{kind}|{key}"))

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def parse(self) -> Graph:
        if not os.path.exists(self.filepath):
            raise FileNotFoundError(f"Unified xlsx not found: {self.filepath}")

        sheets = self._load_sheets()
        self.stats["rows_units"] = len(sheets["Units"])
        self.stats["rows_epochs"] = len(sheets["Epochs"])
        self.stats["rows_claims"] = len(sheets["Claims"])
        self.stats["rows_authors"] = len(sheets["Authors"])
        self.stats["rows_documents"] = len(sheets["Documents"])

        # Order matters: catalogs first, then skeleton, then claims.
        self._parse_authors(sheets["Authors"])
        self._parse_documents(sheets["Documents"])
        self._parse_epochs(sheets["Epochs"])
        self._parse_units(sheets["Units"])
        self._parse_claims(sheets["Claims"])
        self._mark_observed_in_campaigns()

        # connections 1.6.47 · the relations a person wrote in the EM template
        # are the user's; then the is_after the physical ones imply, derived
        from ..temporal import derive_relative_chronology, mark_origin
        mark_origin(self.graph, "user")
        derive_relative_chronology(self.graph, write=True, warnings=self.warnings)

        # MICRO-PT82 · the genre of a unit (USR, USM) proposes the nature of
        # the layer where the sheet says none (qualia 1.6.32, proposed_from)
        from ..layer_nature import propose_from_kind
        self.stats["layer_nature_proposed"] = len(propose_from_kind(self.graph))

        self.stats["nodes_total"] = len(self.graph.nodes)
        self.stats["edges_total"] = len(self.graph.edges)

        # Merge local warnings into the graph so downstream consumers
        # (diagnostics, UI) see them uniformly.
        for w in self.warnings:
            self.graph.warnings.append(w)

        return self.graph

    # ------------------------------------------------------------------
    # Sheet loading
    # ------------------------------------------------------------------

    # Per-sheet column aliases. AI agents (and legacy xlsx files) drift
    # toward variant spellings like ``UNIT_ID`` instead of ``ID``,
    # ``DOC_ID_1`` instead of ``SOURCE_1`` or a surplus ``CLAIM_ID``
    # first column. Normalising on load means every parser downstream
    # can read canonical names without worrying about drift.
    _COLUMN_ALIASES: Dict[str, Dict[str, str]] = {
        "Units": {
            "UNIT_ID": "ID",
            "UNITS_ID": "ID",
            "UNIT_TYPE": "TYPE",
        },
        "Epochs": {
            "EPOCH_ID": "ID",
            "EPOCHS_ID": "ID",
            "PARENT_ID": "PARENT",
            "PARENT_EPOCH": "PARENT",
        },
        "Authors": {
            "AUTHOR_ID": "ID",
            "AUTHORS_ID": "ID",
            "AUTHOR_KIND": "KIND",
        },
        "Documents": {
            "DOC_ID": "ID",
            "DOCUMENT_ID": "ID",
            "DOCUMENTS_ID": "ID",
            # EM 1.6 three-axis classification — canonical columns are
            # ROLE, CONTENT_NATURE, GEOMETRY.
            "DOCUMENT_ROLE": "ROLE",
            "DOC_ROLE": "ROLE",
            "NATURE": "CONTENT_NATURE",
            "CONTENT": "CONTENT_NATURE",
            "DOC_CONTENT_NATURE": "CONTENT_NATURE",
            "DOC_GEOMETRY": "GEOMETRY",
        },
        "Claims": {
            # Per-triple document / author variants.
            "DOC_ID_1": "SOURCE_1",
            "DOCUMENT_ID_1": "SOURCE_1",
            "DOC_1": "SOURCE_1",
            "SOURCE_ID_1": "SOURCE_1",
            "DOC_ID_2": "SOURCE_2",
            "DOCUMENT_ID_2": "SOURCE_2",
            "DOC_2": "SOURCE_2",
            "SOURCE_ID_2": "SOURCE_2",
            "AUTHOR_ID_1": "AUTHOR_1",
            "AUTHOR_ID_2": "AUTHOR_2",
            # Surplus first column some AIs add for row-level keys; harmless,
            # rename to a reserved slot so it does not collide.
            "CLAIM_ID": "_CLAIM_ID",
        },
    }

    def _load_sheets(self) -> Dict[str, pd.DataFrame]:
        sheets = pd.read_excel(
            self.filepath,
            sheet_name=None,
            engine="openpyxl",
            keep_default_na=True,
        )
        missing = [s for s in self._SHEETS if s not in sheets]
        if missing:
            raise ValueError(
                f"Missing required sheets in {self.filepath}: "
                f"{', '.join(missing)}. Expected: {', '.join(self._SHEETS)}."
            )
        for sheet_name, legacy in self._LEGACY_COLUMNS.items():
            self._read_legacy_columns(sheet_name, sheets[sheet_name], legacy)
        normalised: List[str] = []
        for sheet_name, aliases in self._COLUMN_ALIASES.items():
            df = sheets[sheet_name]
            rename = {col: aliases[col] for col in df.columns
                      if col in aliases and aliases[col] not in df.columns}
            if rename:
                df.rename(columns=rename, inplace=True)
                pairs = ", ".join(f"{src}→{dst}" for src, dst in rename.items())
                normalised.append(f"{sheet_name} ({pairs})")
        if normalised:
            self.warnings.append(
                "Column-name aliases accepted (consider updating your "
                "StratiMiner prompt to use canonical names): "
                + "; ".join(normalised)
            )
        return sheets

    def _read_legacy_columns(self, sheet_name: str, df: pd.DataFrame,
                             legacy: Dict[str, str]) -> None:
        """Fold each older column into its canonical one, in place."""
        for old, new in legacy.items():
            if old not in df.columns:
                continue
            if new not in df.columns:
                df.rename(columns={old: new}, inplace=True)
                continue
            df[new] = df[new].astype(object)
            for idx in df.index:
                a, b = _str(df.at[idx, new]), _str(df.at[idx, old])
                if b and not a:
                    df.at[idx, new] = b
                elif a and b and a != b:
                    self.warnings.append(
                        f"{sheet_name} row {idx + 2}: {new}={a!r} and "
                        f"{old}={b!r} disagree; kept {new}.")
            df.drop(columns=[old], inplace=True)

    # ------------------------------------------------------------------
    # Parsers
    # ------------------------------------------------------------------

    def _parse_authors(self, df: pd.DataFrame) -> None:
        for _, row in df.iterrows():
            aid = _str(row.get("ID"))
            if not aid:
                continue
            kind = (_str(row.get("KIND")) or "").lower()
            display = _str(row.get("DISPLAY_NAME"))
            orcid = _str(row.get("ORCID"))
            affil = _str(row.get("AFFILIATION"))

            # The KIND column is authoritative; the ID prefix (A./AI.) is
            # a convention check but not enforced.
            if kind == "extractor":
                cls = AuthorAINode
            elif kind == "author":
                cls = AuthorNode
            else:
                # Fall back to ID prefix, then default to human author.
                cls = AuthorAINode if aid.upper().startswith("AI.") else AuthorNode
                self.warnings.append(
                    f"Author '{aid}' has missing/unknown KIND '{row.get('KIND')!r}'; "
                    f"defaulted to {cls.__name__} based on ID prefix."
                )

            # Compose a description with the extra metadata.
            desc_parts = []
            if display:
                desc_parts.append(display)
            if orcid:
                desc_parts.append(f"ORCID:{orcid}")
            if affil:
                desc_parts.append(affil)
            description = " | ".join(desc_parts) if desc_parts else ""

            node = cls(node_id=self._mint("author", aid), name=aid,
                       description=description)
            self.graph.add_node(node)
            self._author_by_id[aid] = node
            from ..editorial import normalize_orcid
            if cls is AuthorNode and normalize_orcid(orcid):
                self._author_by_orcid.setdefault(normalize_orcid(orcid), node)
            launched = _str(row.get("LAUNCHED_BY"))
            if launched and cls is AuthorAINode:
                self._launched_by_cell[node.node_id] = launched
            elif launched:
                self.warnings.append(
                    f"Author '{aid}': LAUNCHED_BY is said on the row of a model "
                    f"(KIND extractor), '{aid}' is a person; ignored.")

    def _normalise_doc_axis(self, raw, allowed, doc_id: str,
                             column_label: str) -> Optional[str]:
        """Lowercase + validate a row value for a three-axis
        classification column. Returns ``None`` for empty cells and
        for values that do not match the allowed vocabulary (with a
        warning appended so the user can fix the xlsx).
        """
        s = _str(raw)
        if not s:
            return None
        v = s.strip().lower()
        if v in allowed:
            return v
        self.warnings.append(
            f"Document '{doc_id}': unknown {column_label} value "
            f"{s!r} — expected one of {list(allowed)}. Ignored."
        )
        return None

    def _parse_documents(self, df: pd.DataFrame) -> None:
        for _, row in df.iterrows():
            did = _str(row.get("ID"))
            if not did:
                continue
            filename = _str(row.get("FILENAME"))
            title = _str(row.get("TITLE"))
            year = _str(row.get("YEAR"))
            author_ids = _str(row.get("AUTHOR_IDS"))

            # EM 1.6 three-axis classification. Normalise to lowercase
            # and validate against the canonical vocabularies; unknown
            # values are ignored with a warning rather than aborting
            # the whole import.
            role = self._normalise_doc_axis(
                row.get("ROLE"), DOCUMENT_ROLES, did, "ROLE")
            content_nature = self._normalise_doc_axis(
                row.get("CONTENT_NATURE"), DOCUMENT_CONTENT_NATURES,
                did, "CONTENT_NATURE")
            geometry = self._normalise_doc_axis(
                row.get("GEOMETRY"), DOCUMENT_GEOMETRIES,
                did, "GEOMETRY")

            desc_parts = [p for p in (filename, title, year) if p]
            doc = DocumentNode(
                node_id=self._mint("document", did), name=did,
                description=" | ".join(desc_parts),
                role=role,
                content_nature=content_nature,
                geometry=geometry,
            )
            self.graph.add_node(doc)
            self._document_by_id[did] = doc
            self._doc_meta[did] = (_num(row.get("YEAR")), role)

            # Link document to its author(s) — one has_author edge each.
            if author_ids:
                for aid in _split_ids(author_ids):
                    author = self._author_by_id.get(aid)
                    if author is None:
                        self.warnings.append(
                            f"Document '{did}' references unknown author '{aid}'"
                        )
                        continue
                    self.graph.add_edge(
                        edge_id=f"{doc.node_id}_has_author_{author.node_id}",
                        edge_source=doc.node_id,
                        edge_target=author.node_id,
                        edge_type="has_author",
                    )

    def _parse_epochs(self, df: pd.DataFrame) -> None:
        parents: Dict[str, str] = {}
        for _, row in df.iterrows():
            eid = _str(row.get("ID"))
            if not eid:
                continue
            name = _str(row.get("NAME")) or eid
            start = _num(row.get("START"))
            end = _num(row.get("END"))
            color = _str(row.get("COLOR"))

            # An empty START/END is an UNKNOWN bound and stays None. It used to
            # become 0, which is not "unknown" but "the year 0": an undated
            # «pre-Roman» epoch read as 0–0, and the chronology resolver (which
            # skips None but takes min/max over numbers) propagated that year to
            # every unit in the lane. None is the contract the GraphML importer
            # already uses for undated swimlanes; the em.json exporter omits it.
            epoch = EpochNode(
                node_id=self._mint("epoch", eid),
                name=name,
                start_time=start,
                end_time=end,
            )
            if color:
                if hasattr(epoch, "color"):
                    epoch.color = color
                if hasattr(epoch, "attributes"):
                    epoch.attributes["fill_color"] = color
            self.graph.add_node(epoch)
            self._epoch_by_id[eid] = epoch
            parent = _str(row.get("PARENT"))
            if parent:
                parents[eid] = parent

        # Second pass, once every epoch exists: a PARENT may be declared on a
        # later row than its child.
        for eid, parent in parents.items():
            self._link_sub_epoch(eid, parent, parents)

    def _link_sub_epoch(self, eid: str, parent: str,
                        parents: Dict[str, str]) -> None:
        """``has_sub_epoch`` PARENT → ``eid``, when PARENT is a declared epoch.

        Only what the table states: no nesting is ever deduced from the
        numbers. A PARENT that is missing, the epoch itself, or that closes a
        loop (A in B in A) is refused with a warning — the epoch stays a
        top-level one, which is exactly what it was before the column existed.
        """
        if parent == eid:
            self.warnings.append(
                f"Epoch '{eid}': PARENT is the epoch itself; no has_sub_epoch.")
            return
        parent_node = self._epoch_by_id.get(parent)
        if parent_node is None:
            self.warnings.append(
                f"Epoch '{eid}': PARENT '{parent}' is not declared in Epochs; "
                f"no has_sub_epoch.")
            return
        seen, cur = {eid}, parent
        while cur in parents:
            if cur in seen:
                self.warnings.append(
                    f"Epoch '{eid}': PARENT '{parent}' closes a cycle of "
                    f"sub-epochs; no has_sub_epoch.")
                return
            seen.add(cur)
            cur = parents[cur]
        child = self._epoch_by_id[eid]
        self.graph.add_edge(
            edge_id=self._mint("sub_epoch", f"{parent}|{eid}"),
            edge_source=parent_node.node_id,
            edge_target=child.node_id,
            edge_type="has_sub_epoch",
        )

    def _parse_units(self, df: pd.DataFrame) -> None:
        for idx, row in df.iterrows():
            uid = _str(row.get("ID"))
            if not uid:
                continue
            type_str = _str(row.get("TYPE")) or "US"
            name = _str(row.get("NAME")) or uid

            cls = get_stratigraphic_node_class(type_str)
            unit_id = self._mint("unit", uid)
            # Robust instantiation: try with (node_id, name, description)
            try:
                node = cls(node_id=unit_id, name=uid,
                           description=name if name != uid else "")
            except TypeError:
                node = cls(node_id=unit_id, name=uid)
            apply_legacy_kind(node, type_str)
            self._keep_unvalidated_mark(node, "description", idx + 2)
            self.graph.add_node(node)
            self._unit_by_id[uid] = node

    def _keep_unvalidated_mark(self, node, field, line) -> None:
        """A forced export writes «⚠︎» before a value no person verified
        (ai_validation). Read back, the mark comes off the value and goes on
        the node as ``ai_assisted`` without a verification — so a round trip
        through a forced xlsx does not turn AI content into human content. The
        details of the help (model, prompt) did not travel and are not
        invented."""
        from ..ai_validation import AI_ASSISTED, _data, strip_mark
        clean, marked = strip_mark(getattr(node, field, None))
        if not marked:
            return
        setattr(node, field, clean)
        marker = _data(node).setdefault(AI_ASSISTED, {})
        marker.setdefault("fields", [])
        if field not in marker["fields"]:
            marker["fields"].append(field)
        self.warnings.append(
            f"Row {line}: '{node.name}' {field} was exported as not validated "
            f"by a person; it is read back as AI-assisted and unverified.")

    def _parse_claims(self, df: pd.DataFrame) -> None:
        for idx, row in df.iterrows():
            target_id = _str(row.get("TARGET_ID"))
            if not target_id:
                continue
            prop_type = _str(row.get("PROPERTY_TYPE"))
            if not prop_type:
                self.warnings.append(
                    f"Row {idx + 2}: target '{target_id}' has no PROPERTY_TYPE; skipping."
                )
                continue

            target_node = (self._unit_by_id.get(target_id)
                           or self._epoch_by_id.get(target_id))
            if target_node is None:
                self.warnings.append(
                    f"Row {idx + 2}: TARGET_ID '{target_id}' not declared in "
                    f"Units or Epochs; skipping."
                )
                continue

            value = row.get("VALUE")
            value_str = _value_text(value)
            target2 = _str(row.get("TARGET2_ID"))
            if target_id in self._unit_by_id:
                docs = self._unit_docs.setdefault(target_id, [])
                for col in ("SOURCE_1", "SOURCE_2"):
                    did = _str(row.get(col))
                    if did and did not in docs:
                        docs.append(did)

            # Dispatch by semantic class of PROPERTY_TYPE.
            # ``has_first_epoch`` is the canonical name (matches the graph
            # edge type); ``belongs_to_epoch`` is kept as a deprecated alias
            # for xlsx files written against prompt v5.2 and earlier.
            if prop_type in ("has_first_epoch", "belongs_to_epoch"):
                if prop_type == "belongs_to_epoch":
                    self.warnings.append(
                        f"Row {idx + 2}: PROPERTY_TYPE 'belongs_to_epoch' is "
                        f"deprecated — use 'has_first_epoch' instead "
                        f"(accepted for backward compat)."
                    )
                self._handle_belongs_to_epoch(
                    target_node, target2 or value_str, row, idx + 2)
            elif _canonical_spelling(prop_type) in _RELATION_TYPES:
                # an older spelling (`is_bonded_to`, the datamodel's
                # `spelling_of`) is the same relation: it becomes the canonical
                # edge. Until 2026-09-27 it fell to the qualia branch and became
                # a PropertyNode, without a warning.
                self._handle_relation(
                    target_node, target2, _canonical_spelling(prop_type),
                    row, idx + 2)
            elif target2:
                # A scalar row that names a second endpoint is an INHERITED
                # property (ownership.py): TARGET_ID instantiates the property
                # TARGET2_ID owns. Resolved after every row is read, because
                # the original's row may come later in the sheet.
                self._inherited_rows.append(
                    (target_node, target2, prop_type, value_str, row, idx + 2))
            else:
                # Scalar or temporal qualia.
                self._handle_qualia(
                    target_node, prop_type, value, row, idx + 2)
        self._resolve_inherited_rows()

    def _mark_observed_in_campaigns(self) -> None:
        """OBSERVED, THEREFORE ALIVE THEN (MICRO-LG3, E.D. 22 Nov 2026): a
        unit described in the report of a campaign was alive at least in that
        campaign. A rule of the IMPORTER, not a claim of the extractor.

        The campaign comes from the Documents sheet: a document of ROLE
        ``analytical`` (the excavation report, the primary source) with a
        YEAR is the report of the campaign of that year.

        MICRO-LG3b (E.D., 22 Nov 2026, «l'appartenenza basta; il documento
        serve alle USD»): the rule is for the units whose life the document
        TELLS something about, not for a unit that is still there (its life
        already runs from its birth to today — the edge would be redundant):

        - a DOCUMENTARY unit (USD, serUSD): the document shows it in that
          campaign, so it was alive then — a window of dating;
        - a REAL unit closed by a continuity (BR), or by the unit that
          ``changed_from`` it (MICRO-COL6): the document that still
          shows it in that year («nel 2006 c'era ancora») is a LOWER BOUND
          of its disappearance: the BR cannot be earlier — if it is,
          :meth:`Graph.chronology` warns ``[chronology window]``.

        Every other real unit (US, SF, RSF… with no BR) gets nothing.

        MICRO-LG7 (E.D., 22 Nov 2026): such a unit, cited by a claim
        (SOURCE_1 / SOURCE_2) of an analytical document with a YEAR, gets an
        OBSERVATION — a record of its own, INDEPENDENT OF THE EPOCHS
        (:mod:`s3dgraphy.observation`): a PropertyNode ``observation`` with
        the year (``data.valid_from = valid_to = YEAR``), ``origin:
        derived``, and its paradata (an ExtractorNode that says the rule,
        ``extracted_from`` the document). Until then a ``survive_in_epoch``
        towards the narrowest epoch containing the year, not written when that
        epoch was already the unit's (the limit of LG3b: the lower bound of
        that year was lost) and impossible when no epoch contained the year.
        Now the record is written ALWAYS, epoch or not.
        :meth:`Graph.chronology` reads it as a WINDOW of life (rule
        ``observed``, the year), never as a birth: «it existed at least until
        YEAR» — a BR before it gives ``[chronology window]``."""
        from ..observation import add_observation
        from ..resolvers.provenance import EdgeIndex
        from ..unit_life import closed_by, is_real
        ix = EdgeIndex(self.graph)
        added = 0
        for uid, docs in self._unit_docs.items():
            unit = self._unit_by_id[uid]
            if not is_real(unit):
                continue
            if (getattr(unit, "node_type", "") not in _DOCUMENTARY_TYPES
                    and closed_by(self.graph, unit.node_id, index=ix) is None):
                continue                      # still there: redundant (LG3b)
            for did in docs:
                year, role = self._doc_meta.get(did, (None, None))
                if year is None or role != "analytical":
                    continue
                doc = self._document_by_id.get(did)
                res = add_observation(
                    self.graph, unit.node_id, float(year),
                    document_id=getattr(doc, "node_id", None),
                    value=f"{did} ({float(year):g})", origin="derived")
                if res["created"]:
                    added += 1
        self.stats["observed_in_campaign"] = added

    def _resolve_inherited_rows(self) -> None:
        """Link each inheriting row to the property its original owner has.

        The property is found by (original owner, PROPERTY_TYPE), narrowed by
        VALUE when the original carries more than one of that type. Nothing to
        link to — an unknown owner, no such property, an ambiguity VALUE does
        not settle — is a warning, and the row becomes an ordinary claim of its
        own so its value is not lost.
        """
        from ..ownership import inherit_property
        rows, self._inherited_rows = self._inherited_rows, []
        for target_node, target2, prop_type, value_str, row, line in rows:
            orig = (self._unit_by_id.get(target2)
                    or self._epoch_by_id.get(target2))
            candidates = []
            if orig is not None:
                for e in self.graph.edges:
                    if (e.edge_type != "has_property"
                            or e.edge_source != orig.node_id):
                        continue
                    pn = self.graph.find_node_by_id(e.edge_target)
                    if isinstance(pn, PropertyNode) and pn.property_type == prop_type:
                        candidates.append(pn)
                if len(candidates) > 1 and value_str:
                    same = [pn for pn in candidates if str(shown_value(pn) or "") == value_str]
                    if same:
                        candidates = same
            if orig is None or len(candidates) != 1:
                why = ("is not declared in Units or Epochs" if orig is None
                       else f"has {len(candidates)} '{prop_type}' properties")
                self.warnings.append(
                    f"Row {line}: '{target_node.name}' inherits '{prop_type}' "
                    f"from '{target2}', which {why}; the row is read as a "
                    f"claim of its own.")
                self._handle_qualia(target_node, prop_type, value_str, row, line)
                continue
            inherit_property(
                self.graph, target_node.node_id, candidates[0].node_id,
                edge_id=f"{target_node.node_id}_has_prop_{candidates[0].node_id}")

    # ------------------------------------------------------------------
    # Claim handlers
    # ------------------------------------------------------------------

    def _handle_belongs_to_epoch(self, unit_node, epoch_ref, row, line):
        if not epoch_ref:
            self.warnings.append(
                f"Row {line}: belongs_to_epoch row for '{unit_node.name}' "
                f"has no VALUE or TARGET2_ID pointing to an Epochs.ID; skipping."
            )
            return
        epoch = self._epoch_by_id.get(epoch_ref)
        if epoch is None:
            self.warnings.append(
                f"Row {line}: unknown epoch '{epoch_ref}' referenced by "
                f"'{unit_node.name}' — skipping has_first_epoch edge."
            )
            return
        edge_id = f"{unit_node.node_id}_first_{epoch.node_id}"
        self.graph.add_edge(
            edge_id=edge_id,
            edge_source=unit_node.node_id,
            edge_target=epoch.node_id,
            edge_type="has_first_epoch",
        )

    def _handle_relation(self, source_node, target_id, rel_type, row, line):
        if not target_id:
            self.warnings.append(
                f"Row {line}: relational claim '{rel_type}' on '{source_node.name}' "
                f"is missing TARGET2_ID; skipping."
            )
            return
        target_node = (self._unit_by_id.get(target_id)
                       or self._epoch_by_id.get(target_id))
        if target_node is None:
            self.warnings.append(
                f"Row {line}: TARGET2_ID '{target_id}' not declared; "
                f"cannot create '{rel_type}' edge."
            )
            return
        edge_id = self._mint(
            "rel", f"{source_node.node_id}|{rel_type}|{target_node.node_id}")
        self.graph.add_edge(
            edge_id=edge_id,
            edge_source=source_node.node_id,
            edge_target=target_node.node_id,
            edge_type=rel_type,
        )
        # Attach attribution as edge metadata (no graph nodes created).
        edge = next(e for e in self.graph.edges if e.edge_id == edge_id)
        self._annotate_edge_attribution(edge, row)

    def _handle_qualia(self, target_node, prop_type, value, row, line):
        value_str = _value_text(value)
        # The unit goes in data.unit, the key of the datamodel (PT72), and only
        # when it differs from the unit of the graph (MICRO-SMK3, E.D. 1 Jan
        # 2027, 17:06): «14.5» + «m» is 14.5 in metres, written without a unit;
        # «60» + «cm» keeps data.unit = cm. Until 1.6.115 it went in
        # attributes["units"] (em.json data.units), still read as the same key.
        units = _str(row.get("UNITS"))
        if units and _is_graph_unit(units, self.graph):
            units = ""
        pn = PropertyNode(
            # The row's line number is part of the key: a target may legitimately
            # carry two claims of the same property_type (two measurements, two
            # readings), and keying on target+type alone would mint one id for
            # both — the second would overwrite the first instead of standing
            # beside it.
            node_id=self._mint(
                "property", f"{target_node.node_id}|{prop_type}|{line}"),
            name=prop_type,
            property_type=prop_type,
            value=value_str or "",
            description="",
        )
        if units:
            pn.data["unit"] = units
        self._keep_unvalidated_mark(pn, "value", line)
        self.graph.add_node(pn)
        # has_property edge from the target to the property
        self.graph.add_edge(
            edge_id=f"{target_node.node_id}_has_prop_{pn.node_id}",
            edge_source=target_node.node_id,
            edge_target=pn.node_id,
            edge_type="has_property",
        )
        self._attach_attribution_chain(pn, row, line)

    # ------------------------------------------------------------------
    # Attribution machinery
    # ------------------------------------------------------------------

    def _attach_attribution_chain(self, property_node, row, line):
        """Build the ExtractorNode / DocumentNode / AuthorNode chain
        around ``property_node`` using the two optional triples
        (EXTRACTOR_i, SOURCE_i, AUTHOR_i) in the Claims row.
        """
        triples = list(self._iter_attribution_triples(row, line))

        if not triples:
            return
        self._build_attribution_chain(property_node, triples, row)
        self._mark_value_of_models(property_node, triples, row)

    def _mark_value_of_models(self, property_node, triples, row):
        """The value above extractors ALL written by a model is the model's too
        (MICRO-SMK3, E.D. 1 Jan 2027, 15:38, on question 1 of SMK1): the property
        gets the mark, with the same ``by`` and, when the sheet says it, the
        same ``launched_by`` (``Authors.LAUNCHED_BY``), so it stays unverified
        and out of the public exports until a person verifies it. With one
        extractor of a person, or without an author, or a person who declared
        the property itself, no mark. Extractors of different models: the
        model of the first extractor in the row is ``by`` (one model per mark);
        the others stay the authors of their extractors."""
        from ..ai_validation import is_ai_assisted
        combined = len(triples) > 1 and bool(_str(row.get("COMBINER_REASONING")))
        written = [t for t in triples if t["extractor_text"] or combined]   # each one an extractor
        if not written or is_ai_assisted(property_node):
            return
        models = [self._author_by_id.get(t["author_id"]) if t["author_id"] else None for t in written]
        if not all(isinstance(m, AuthorAINode) for m in models):
            return
        for t in triples:
            if t not in written and t["author_id"]:
                if not isinstance(self._author_by_id.get(t["author_id"]), AuthorAINode):
                    return                                     # a person declared the value
        self._mark_model_text(property_node, models[0])

    def _build_attribution_chain(self, property_node, triples, row):

        # Case A: 1 triple → single-source chain.
        # Case B: 2 triples + COMBINER_REASONING → combiner chain.
        combiner_text = _str(row.get("COMBINER_REASONING"))

        if len(triples) == 1 or not combiner_text:
            for triple in triples:
                self._build_single_source(property_node, triple)
            return

        # Combiner: one CombinerNode fronting the two extractors.
        self._combiner_counter += 1
        comb = CombinerNode(
            # Keyed on the short code, which the parser assigns in reading
            # order — stable for a given workbook, which is the contract here.
            node_id=self._mint("combiner", f"C.{self._combiner_counter:02d}"),
            name=f"C.{self._combiner_counter:02d}",
            description=combiner_text,
        )
        self.graph.add_node(comb)
        self.graph.add_edge(
            edge_id=f"{property_node.node_id}_prov_{comb.node_id}",
            edge_source=property_node.node_id,
            edge_target=comb.node_id,
            edge_type="has_data_provenance",
        )
        for triple in triples:
            ext = self._create_extractor(triple, parent_origin=comb)
            self.graph.add_edge(
                edge_id=f"{comb.node_id}_combines_{ext.node_id}",
                edge_source=comb.node_id,
                edge_target=ext.node_id,
                edge_type="combines",
            )
            self._attach_author_to_origin(ext, triple)

    def _iter_attribution_triples(self, row, line):
        for suffix in ("_1", "_2"):
            ext_text = _str(row.get(f"EXTRACTOR{suffix}"))
            source_id = _str(row.get(f"SOURCE{suffix}"))
            author_id = _str(row.get(f"AUTHOR{suffix}"))
            kind = (_str(row.get(f"AUTHOR_KIND{suffix}")) or "").lower()
            if not (ext_text or author_id):
                continue
            yield {
                "extractor_text": ext_text,
                "source_id": source_id,
                "author_id": author_id,
                "author_kind": kind,
                "line": line,
            }

    def _build_single_source(self, property_node, triple):
        """Create the ExtractorNode / DocumentNode / has_author chain
        for a single-source row, or attach has_author directly to the
        PropertyNode when no extractor text is provided.
        """
        if not triple["extractor_text"]:
            # Author-only declaration: skip the extractor node, attach
            # has_author directly to the PropertyNode.
            self._attach_author_to_origin(property_node, triple)
            return

        ext = self._create_extractor(triple, parent_origin=property_node)
        self.graph.add_edge(
            edge_id=f"{property_node.node_id}_prov_{ext.node_id}",
            edge_source=property_node.node_id,
            edge_target=ext.node_id,
            edge_type="has_data_provenance",
        )
        self._attach_author_to_origin(ext, triple)

    def _create_extractor(self, triple, parent_origin):
        """Create an ExtractorNode named ``<source>.<nn>`` (``D.01.02`` for a
        document, ``US5.01`` for a unit), ``nn`` the per-source sequence.
        When SOURCE_i is missing, uses the generic prefix ``D.00``.
        """
        doc_node = None
        doc_short = "D.00"
        if triple["source_id"]:
            doc_node = self._resolve_source(triple["source_id"])
            if doc_node is None:
                self.warnings.append(
                    f"Row {triple['line']}: unknown SOURCE '{triple['source_id']}' "
                    f"(neither a Documents.ID nor a Units.ID); "
                    f"extractor will be orphaned from its source."
                )
            else:
                doc_short = doc_node.name

        counter = self._extractor_counters.get(doc_short, 0) + 1
        self._extractor_counters[doc_short] = counter
        ext_short = f"{doc_short}.{counter:02d}"

        ext = ExtractorNode(
            node_id=self._mint("extractor", ext_short),
            name=ext_short,
            description=triple["extractor_text"],
        )
        self.graph.add_node(ext)

        if doc_node is not None:
            self.graph.add_edge(
                edge_id=f"{ext.node_id}_from_{doc_node.node_id}",
                edge_source=ext.node_id,
                edge_target=doc_node.node_id,
                edge_type="extracted_from",
            )
        return ext

    def _resolve_source(self, source_id: str):
        """What ``SOURCE_i`` names: the kind is read from the id. A document
        wins when the two catalogs share an id; then a unit. None otherwise
        (an annotation region included: no sheet declares one)."""
        return (self._document_by_id.get(source_id)
                or self._unit_by_id.get(source_id))

    def _attach_author_to_origin(self, origin_node, triple):
        """Attach a has_author edge from ``origin_node`` (ExtractorNode
        or PropertyNode) to the AuthorNode/AuthorAINode identified by
        ``AUTHOR_i``. Warns if the author id is unknown.
        """
        author_id = triple["author_id"]
        if not author_id:
            return
        author = self._author_by_id.get(author_id)
        if author is None:
            self.warnings.append(
                f"Row {triple['line']}: unknown AUTHOR '{author_id}'; "
                f"skipping has_author edge."
            )
            return
        # Sanity-check kind against the node class.
        kind = triple.get("author_kind")
        expected_kind = (
            "extractor" if isinstance(author, AuthorAINode) else "author"
        )
        if kind and kind != expected_kind:
            self.warnings.append(
                f"Row {triple['line']}: AUTHOR_KIND='{kind}' for '{author_id}' "
                f"disagrees with the author's declared kind '{expected_kind}' "
                f"in the Authors sheet; using the Authors sheet as truth."
            )
        self.graph.add_edge(
            edge_id=f"{origin_node.node_id}_has_author_{author.node_id}",
            edge_source=origin_node.node_id,
            edge_target=author.node_id,
            edge_type="has_author",
        )
        if isinstance(author, AuthorAINode):
            self._mark_model_text(origin_node, author)

    def _mark_model_text(self, node, model):
        """What a model wrote (an extractor, or a property it declared) carries
        the mark ``ai_assisted`` beside the edge to its AuthorAINode (MICRO-SMK1,
        E.D. 1 Jan 2027, 13:38): until a person verifies it, its author is the
        model and the author above does not cover it (MICRO-SF253f). The sheet
        says who launched the model only in ``Authors.LAUNCHED_BY`` (MICRO-SMK2):
        then that person is ``used_by`` (``launched_by`` and an author beside the
        model); without it there is no ``launched_by`` (MICRO-SF253g): it is never
        inferred. A «⚠︎» a forced export wrote in front of the text comes off,
        the mark says it now."""
        from ..ai_validation import mark_ai_assisted, strip_mark
        field = "value" if getattr(node, "node_type", None) == "property" else "description"
        clean, marked = strip_mark(getattr(node, field, None))
        if marked:
            setattr(node, field, clean)
        mark_ai_assisted(self.graph, node, by=model.node_id,
                         model=(getattr(model, "data", None) or {}).get("model") or None,
                         used_by=self._launcher(model))

    def _launcher(self, model):
        """Who ``Authors.LAUNCHED_BY`` names for ``model``: the id of a person of
        the Authors sheet, found by ``ID`` or by ``ORCID``; an ORCID iD the sheet
        does not have, as it is (the mark keeps the iD, MICRO-SF253g); None when
        the cell is empty, or names a model or nobody (a warning, once)."""
        from ..editorial import normalize_orcid
        cell = self._launched_by_cell.get(model.node_id)
        if not cell:
            return None
        resolved = self._launcher_resolved
        if model.node_id in resolved:
            return resolved[model.node_id]
        who = self._author_by_id.get(cell)
        orcid = normalize_orcid(cell)
        answer = None
        if isinstance(who, AuthorAINode):
            self.warnings.append(
                f"Author '{model.name}': LAUNCHED_BY '{cell}' is a model; who "
                f"launched a model is a person. Ignored.")
        elif who is not None:
            answer = who.node_id
        elif orcid:
            known = self._author_by_orcid.get(orcid)
            answer = known.node_id if known is not None else orcid
        else:
            self.warnings.append(
                f"Author '{model.name}': LAUNCHED_BY '{cell}' is neither an ID of "
                f"the Authors sheet nor an ORCID iD. Ignored.")
        resolved[model.node_id] = answer
        return answer

    def _annotate_edge_attribution(self, edge, row):
        """Relational claims don't get a PropertyNode; instead, we store
        the attribution on the edge's ``attributes`` dict so downstream
        consumers (diagnostics, UI) can still trace who asserted the
        relation.
        """
        for suffix in ("_1", "_2"):
            author_id = _str(row.get(f"AUTHOR{suffix}"))
            if not author_id:
                continue
            key_author = f"authored_by{suffix}"
            key_kind = f"authored_kind{suffix}"
            key_doc = f"document{suffix}"
            edge.attributes[key_author] = author_id
            kind = (_str(row.get(f"AUTHOR_KIND{suffix}")) or "").lower()
            if kind:
                edge.attributes[key_kind] = kind
            doc = _str(row.get(f"DOCUMENT{suffix}"))
            if doc:
                edge.attributes[key_doc] = doc


# ---------------------------------------------------------------------------
# Tiny helpers (string coercion without pandas NaN surprises)
# ---------------------------------------------------------------------------

def _str(v) -> str:
    """Return a trimmed string form of ``v``, treating NaN / None / empty
    as an empty string.
    """
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    s = str(v).strip()
    return "" if s.lower() in ("nan", "none") else s


def _value_text(v) -> str:
    """The text of a VALUE cell: an integer stays an integer. pandas reads a
    column with empty cells as floats, and «60» arrived as «60.0» (MICRO-SMK3)."""
    if isinstance(v, float) and not isinstance(v, bool) and v == v and v.is_integer() and abs(v) < 1e15:
        return str(int(v))
    return _str(v)


def _is_graph_unit(unit: str, graph) -> bool:
    """Is ``unit`` the unit of the graph for its dimension (m, m2, m3 by
    default, MICRO-SMK3)? Then a value in it needs no unit written."""
    from ..quantities import POWERS, UNITS, canonical, graph_unit
    u = canonical(unit)
    return u in UNITS and UNITS[u][0] in POWERS and u == graph_unit(graph) + POWERS[UNITS[u][0]]


def _num(v) -> Optional[float]:
    """Return a float for numeric inputs; None for empties / NaN / garbage."""
    s = _str(v)
    if not s:
        return None
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def _split_ids(s: str) -> List[str]:
    """Split a comma/semicolon-separated id string."""
    out = []
    for part in s.replace(";", ",").split(","):
        part = part.strip()
        if part:
            out.append(part)
    return out
