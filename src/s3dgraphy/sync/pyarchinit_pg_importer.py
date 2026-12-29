"""DbHandle-aware reader replacing upstream PyArchInitImporter on PG.

PG-Bv2 milestone (5.7.9-alpha): completes the PostgreSQL graphml
export gap left by PG-B (phase3-pgcompat-b-export-5.7.1-alpha,
2026-05-10). PG-B flipped 5 SQL helpers in graph_projector.py but
missed the orchestrator populate_graph() which still called the
upstream PyArchInitImporter (sqlite3-only). This module is the
α-narrow replacement: only used when handle.is_postgres; SQLite
keeps the upstream importer to preserve AC-2 byte-identical
baseline.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import text

from ._db_handle import DbHandle

if TYPE_CHECKING:
    from s3dgraphy import Graph


def _load_mapping(mapping_name: str) -> dict:
    """The mapping, from the registry: the installed package's before the
    copy at the old path (MICRO-PYA1)."""
    from ..mappings.registry import mapping_registry
    mapping = mapping_registry.load_mapping(mapping_name, "pyarchinit")
    if mapping is None:
        raise FileNotFoundError(f"mapping JSON not found: {mapping_name}")
    return mapping


def import_from_pg(
    handle: DbHandle,
    sito: str,
    mapping_name: str = "pyarchinit_us_mapping",
) -> "Graph":
    """Build a stratigraphic Graph from a PG us_table via SQLAlchemy.

    No longer used by GraphProjector (#37), which reads PostgreSQL with
    PyArchInitImporter(connection_url=...) like SQLite. Kept for direct
    callers: its node ids are the US numbers, not node_uuid.

    Replaces the upstream PyArchInitImporter call in
    graph_projector.populate_graph() when backend is PG. Mirrors
    the upstream contract (StratigraphicNode + PropertyNode +
    has_property edges) for the subset pyarchinit actually uses.

    Args:
        handle: DbHandle for the PG database
        sito: site identifier (us_table.sito value)
        mapping_name: mapping JSON name in
            ext_libs/s3dgraphy/mappings/pyarchinit/<name>.json

    Returns:
        s3dgraphy.Graph (unregistered, caller sets graph_id +
        registers).
    """
    from s3dgraphy import Graph
    from s3dgraphy.nodes.property_node import PropertyNode
    from s3dgraphy.utils.utils import apply_legacy_kind, get_stratigraphic_node_class

    mapping = _load_mapping(mapping_name)
    table = mapping["table_settings"]["table_name"]
    col_mappings = mapping["column_mappings"]

    id_col = next(
        (col for col, spec in col_mappings.items() if spec.get("is_id")),
        None,
    )
    if id_col is None:
        raise ValueError(
            f"mapping {mapping_name!r} has no column with is_id=true"
        )
    desc_col = next(
        (col for col, spec in col_mappings.items()
         if spec.get("is_description")),
        None,
    )
    from ..mappings import row_rules

    graph = Graph(graph_id="temp_graph")  # caller renames

    with handle.engine.connect() as conn:
        rows = conn.execute(
            text(f"SELECT * FROM {table} WHERE sito = :sito"),
            {"sito": sito},
        ).mappings().all()

    for row in rows:
        if row.get(id_col) in (None, ""):
            continue
        node_name = str(row[id_col])
        unita_tipo = row.get("unita_tipo") or "US"
        try:
            node_cls = get_stratigraphic_node_class(unita_tipo)
        except Exception:
            from s3dgraphy.nodes.stratigraphic_node import (
                StratigraphicNode,
            )
            node_cls = StratigraphicNode
        description = str(row[desc_col]) if (
            desc_col and row.get(desc_col) is not None
        ) else ""
        strat_node = node_cls(
            node_id=node_name,
            name=node_name,
            description=description,
        )
        apply_legacy_kind(strat_node, unita_tipo)
        try:
            graph.add_node(strat_node, overwrite=True)
        except Exception:
            pass

        columns = row_rules.columns_for(col_mappings, row_rules.kind_of(strat_node))
        for item in row_rules.property_rows(columns, dict(row)):
            name = item["name"]
            prop_id = f"{node_name}_{item['suffix']}"
            # without a description of its own the node's mirrors the value
            said = {} if item["description"] is None else {"description": item["description"]}
            prop_node = PropertyNode(
                node_id=prop_id,
                name=name,
                value=item["value"] if item["value"] is not None else "",
                property_type=name,
                data={"range": item["range"]} if item["range"] else {},
                **said,
            )
            try:
                graph.add_node(prop_node, overwrite=True)
                graph.add_edge(
                    edge_id=f"{node_name}_has_{item['suffix']}",
                    edge_source=node_name,
                    edge_target=prop_id,
                    edge_type="has_property",
                )
            except Exception:
                pass

    return graph
