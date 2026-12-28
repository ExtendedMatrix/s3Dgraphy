"""The stable codes of the repairer. One row per fault: its severity, what
s3Dgraphy's reader does with it today (measured, MICRO-RIP1), the safe cure
(applied without asking) and the choices (applied only when the caller passes
one). A code never changes meaning; a new fault gets a new code.

``docs/repair.md`` prints this table; ``tests/test_repair.py`` checks that
every code here has a fixture.
"""

from __future__ import annotations

from typing import Dict, NamedTuple, Tuple

from .model import DOES_NOT_OPEN, OPENS_WITH_LOSSES, TO_REVIEW


class Code(NamedTuple):
    severity: str
    title: str
    reader_today: str
    safe_cure: str
    choices: Tuple[str, ...]


CODES: Dict[str, Code] = {
    # ── the file ────────────────────────────────────────────────────────────
    "file.empty": Code(
        DOES_NOT_OPEN, "The file is empty",
        "refuses (JSON error)", "none; with a reference, the reference is the document", ()),
    "file.zeros": Code(
        DOES_NOT_OPEN, "The file holds only zero bytes",
        "refuses (JSON error)", "none; with a reference, the reference is the document", ()),
    "file.zero_tail": Code(
        DOES_NOT_OPEN, "The file ends with a run of zero bytes",
        "refuses (JSON error)", "drop the zero bytes, then read what is left", ()),
    "file.zip": Code(
        DOES_NOT_OPEN, "The file is a zip archive, not JSON",
        "refuses (UTF-8 error)", "read the one JSON file inside", ("member:<name>",)),
    "file.bom": Code(
        DOES_NOT_OPEN, "The file starts with a byte-order mark or is UTF-16/UTF-32",
        "refuses (JSON error)", "decode it; the characters do not change", ()),
    "file.encoding": Code(
        DOES_NOT_OPEN, "Some bytes are not UTF-8",
        "refuses (UTF-8 error)",
        "each unreadable byte becomes U+FFFD and is listed as lost", ("cp1252",)),
    "file.conflict_markers": Code(
        DOES_NOT_OPEN, "Git conflict markers are in the file",
        "refuses (JSON error)", "none", ("ours", "theirs")),
    "file.control_characters": Code(
        DOES_NOT_OPEN, "A text value holds a raw control character (a tab, a line break)",
        "refuses (JSON error)", "read it; the character is written escaped", ()),
    "file.truncated": Code(
        DOES_NOT_OPEN, "The file stops in the middle",
        "refuses (JSON error)",
        "keep every complete record before the cut; the cut record goes to the remnants", ()),
    "file.syntax_error": Code(
        DOES_NOT_OPEN, "The file is broken in the middle",
        "refuses (JSON error)",
        "keep every complete record before the break; the rest goes to the remnants", ()),
    "file.trailing_data": Code(
        DOES_NOT_OPEN, "Something follows the end of the document",
        "refuses (JSON error: extra data)",
        "keep the document; what follows goes to the remnants", ()),
    "file.nan": Code(
        DOES_NOT_OPEN, "A number is NaN or Infinity",
        "opens (Python reads it); strict JSON readers refuse", "none", ("null",)),
    "file.duplicate_keys": Code(
        OPENS_WITH_LOSSES, "The same key appears twice in one object",
        "opens; the last value wins, the first is dropped without a word",
        "when the file must be rewritten, the last wins (as every reader does) and "
        "the other goes to the remnants", ("first", "last")),
    "file.onedrive_conflict_copy": Code(
        TO_REVIEW, "The file name looks like a OneDrive conflict copy",
        "opens", "none: compare it with the other copy", ()),
    "file.not_a_document": Code(
        DOES_NOT_OPEN, "The JSON is not an object",
        "refuses", "none; it goes to the remnants", ()),
    # ── the container ───────────────────────────────────────────────────────
    "container.header_format": Code(
        DOES_NOT_OPEN, "The header does not say em.json (or its version is unreadable)",
        "refuses", "none", ("declare",)),
    "container.unknown_version": Code(
        DOES_NOT_OPEN, "The em.json major version is not one this library reads",
        "refuses", "none: open it with a newer tool", ()),
    "container.newer_schema": Code(
        TO_REVIEW, "The schema version is newer than this library",
        "opens; fields it does not know are ignored", "none", ()),
    "container.wrong_block": Code(
        DOES_NOT_OPEN, "A block of the file is of the wrong kind",
        "refuses or skips the block",
        "a list of graphs or of records keyed by id becomes the right kind; "
        "an unreadable block goes to the remnants", ()),
    "container.missing_graph_id": Code(
        DOES_NOT_OPEN, "The graph has no graph_id",
        "refuses", "none", ("use:<graph id>",)),
    "container.duplicate_graph_id": Code(
        OPENS_WITH_LOSSES, "Two graphs of the container have the same graph_id",
        "opens; the later graph replaces the earlier without a word", "none",
        ("member_key", "keep:<member key>")),
    "container.missing_active_graph": Code(
        TO_REVIEW, "The active graph is not in the container",
        "opens the first graph, with a warning", "none", ("use:<graph id>",)),
    "container.version_mismatch": Code(
        TO_REVIEW, "The version id does not match the content",
        "opens", "none: the next save makes a new version", ()),
    # ── the graph ───────────────────────────────────────────────────────────
    "graph.node_without_id": Code(
        OPENS_WITH_LOSSES, "A node has no id",
        "sets it aside in the file, outside the graph, with a warning",
        "the node goes to the file's `set_aside` section", ()),
    "graph.node_without_type": Code(
        OPENS_WITH_LOSSES, "A node has no node_type",
        "sets it aside in the file, outside the graph, with a warning",
        "the node goes to the file's `set_aside` section", ("untyped",)),
    "graph.duplicate_node": Code(
        TO_REVIEW, "The same node is written twice, identical",
        "opens; the copy is ignored", "drop the identical copy", ()),
    "graph.node_id_conflict": Code(
        OPENS_WITH_LOSSES, "Two different nodes have the same id",
        "opens; the first is kept, the second set aside in the file, with a warning",
        "none: an archaeologist decides", ("keep_first", "keep_last")),
    "graph.unknown_node_type": Code(
        TO_REVIEW, "A node type this library does not know",
        "opens; kept as written (it may come from a newer version)", "none", ()),
    "graph.edge_without_type": Code(
        OPENS_WITH_LOSSES, "An edge has no edge_type",
        "sets it aside in the file, outside the graph, with a warning",
        "the edge goes to the file's `set_aside` section", ()),
    "graph.unknown_edge_type": Code(
        TO_REVIEW, "An edge type this library does not know",
        "opens; kept as written (it may come from a newer version)", "none", ()),
    "graph.dangling_edge": Code(
        OPENS_WITH_LOSSES, "An edge points to a node that is not in its graph",
        "sets it aside in the file, outside the graph, with a warning",
        "the edge goes to the file's `set_aside` section", ()),
    "graph.dangling_link": Code(
        OPENS_WITH_LOSSES, "A link between graphs starts from a node that is not in its "
        "graph, or is not a link",
        "sets it aside in the file, outside the graph, with a warning",
        "the link goes to the file's `set_aside` section", ()),
    "graph.duplicate_edge": Code(
        TO_REVIEW, "The same edge is written twice, identical",
        "opens; the copy is refused, with a warning", "drop the identical copy", ()),
    "graph.edge_id_conflict": Code(
        OPENS_WITH_LOSSES, "Two different edges have the same id",
        "opens; the second is set aside in the file, with a warning", "none",
        ("keep_first", "keep_last")),
    "graph.duplicate_relation": Code(
        TO_REVIEW, "The same relation is written twice under two ids",
        "opens; both are kept", "none", ("keep_first",)),
    "graph.order_cycle": Code(
        TO_REVIEW, "The stratigraphic order goes round in a circle",
        "opens; the chronology warns", "none: an archaeologist decides",
        ("drop:<edge id>",)),
    "graph.epoch_reversed": Code(
        TO_REVIEW, "An epoch ends before it starts",
        "opens", "none", ("swap",)),
    # ── what the file keeps outside its graphs (MICRO-EXT2) ─────────────────
    "graph.set_aside_node": Code(
        TO_REVIEW, "The file keeps a node set aside, outside the graph",
        "opens; the node stays in the file, in no graph", "none: it never goes back by itself",
        ("reinstate", "untyped", "new_id", "drop")),
    "graph.set_aside_edge": Code(
        TO_REVIEW, "The file keeps an edge set aside, outside the graph",
        "opens; the edge stays in the file, in no graph", "none: it never goes back by itself",
        ("reinstate", "untyped", "link", "new_id", "drop")),
    "graph.set_aside_link": Code(
        TO_REVIEW, "The file keeps a link between graphs set aside",
        "opens; the link stays in the file, in no graph", "none: it never goes back by itself",
        ("reinstate", "drop")),
    # ── the repairer itself ─────────────────────────────────────────────────
    "repair.reference_unreadable": Code(
        TO_REVIEW, "The reference revision cannot be read either",
        "-", "none: nothing is taken from it", ()),
    "repair.internal": Code(
        TO_REVIEW, "The repairer met something it could not examine",
        "-", "none", ()),
}

#: Codes of ACTIONS that are not faults: what the repairer did on its own.
ACTION_CODES: Dict[str, str] = {
    "repair.from_reference": "a part the file could not give was taken from the reference",
    "repair.version": "the repaired document is a new version of the project",
}


def codes_table_markdown() -> str:
    """The table of the codes, as ``docs/repair.md`` prints it."""
    rows = ["| Code | Severity | The fault | What the reader does today | Safe cure | Choices |",
            "| --- | --- | --- | --- | --- | --- |"]
    for code, c in CODES.items():
        choices = ", ".join(f"`{x}`" for x in c.choices) or "—"
        rows.append(f"| `{code}` | {c.severity} | {c.title} | {c.reader_today} | "
                    f"{c.safe_cure} | {choices} |")
    return "\n".join(rows) + "\n"
