# s3dgraphy/diagnostics.py
"""Chronology diagnostics: claim attribution and cycle detection.

The AI-assisted extraction pipeline (DP-02 / StratiMiner) can produce two
classes of incoherence:

1. **Paradoxical seeds** — a PropertyNode declares a date that is
   inconsistent with the stratigraphic order. The Hard policy in
   :meth:`Graph._propagate_tpq_taq` already preserves the declared seed
   and warns, but doesn't say *who made the claim*.

2. **Stratigraphic cycles** — ``is_after`` / ``overlies`` / ``cuts`` /
   ``fills`` forming a loop (A is_after B is_after C is_after A), which
   is physically impossible. These loops are almost always an AI
   extraction error: the BFS in ``_propagate_tpq_taq`` handles them via
   a ``visited`` set so nothing crashes, but the user must be told.

This module provides two orthogonal utilities:

* :func:`attribute_temporal_claim` walks the paradata chain to find the
  agent responsible for a temporal PropertyNode:

  - ``PN → has_author``: the claim was directly attributed.
  - otherwise: find the paradata group that contains the PN, look at
    the sibling ExtractorNodes and walk their ``has_author`` (an
    AuthorAINode for AI-derived claims, an AuthorNode for claims
    transcribed from the document author).

  Returns a tuple ``(display_text, kind, author_uuid_or_None)`` where
  ``kind`` is one of ``"author"`` (claim transcribed from the PDF
  author), ``"extractor"`` (claim derived by an AI extractor), or
  ``"unknown"``.

* :func:`detect_stratigraphic_cycles` returns every non-trivial cycle
  in the stratigraphic order, together with the attribution for each
  involved node, so the user can pinpoint which extractor(s) produced
  the loop.

Both functions are side-effect-free; they do not mutate the graph.
:meth:`Graph._propagate_tpq_taq` now includes the attribution in its
paradox warnings, and :meth:`Graph.calculate_chronology` runs a cycle
detection pass before propagation and reports the cycles under the
``[stratigraphic cycle]`` tag.
"""

from typing import List, Optional, Tuple


# Edge families used for stratigraphic order: the connections datamodel's
# (`implies`, 1.6.47), the same sets Graph reads — no longer a copy to keep in
# sync by hand.
def _ordering_sets():
    from .edges import get_connections_datamodel
    ordering = get_connections_datamodel().ordering_edges()
    return (frozenset(n for n, d in ordering.items() if d),
            frozenset(n for n, d in ordering.items() if not d))


_SOURCE_IS_MORE_RECENT, _TARGET_IS_MORE_RECENT = _ordering_sets()


# ---------------------------------------------------------------------------
# Attribution
# ---------------------------------------------------------------------------

def _format_author_display(author_node):
    """Mirror of builtin_rules._format_author, kept local to avoid a
    circular import at module-load time.
    """
    if author_node is None:
        return None
    desc = (getattr(author_node, "description", "") or "").strip()
    if desc:
        return desc
    data = getattr(author_node, "data", {}) or {}
    name = data.get("name")
    surname = data.get("surname")
    if name and name != "noname" and surname and surname != "nosurname":
        # MICRO-K §B5: never the surname twice (a name that already carries it)
        from .person_name import compose_name
        return compose_name(name, surname)
    if name and name != "noname":
        return name
    if surname and surname != "nosurname":
        return surname
    return getattr(author_node, "name", None)


def _is_author_ai(node):
    if node is None:
        return False
    for base in type(node).__mro__:
        if base.__name__ == "AuthorAINode":
            return True
    return False


def _is_author_node(node):
    if node is None:
        return False
    # Matches AuthorNode and its subclasses (AuthorAINode).
    for base in type(node).__mro__:
        if base.__name__ == "AuthorNode":
            return True
    return False


def _author_kind(author_node):
    """Classify an author node as 'extractor' (AI-derived) or 'author'
    (human, transcribed from a document).
    """
    if _is_author_ai(author_node):
        return "extractor"
    if _is_author_node(author_node):
        return "author"
    return "unknown"


def _has_author_target(graph, origin_uuid):
    """Return the first AuthorNode/AuthorAINode reachable from
    ``origin_uuid`` via ``has_author``, or None.
    """
    for edge in graph.edges:
        if edge.edge_source != origin_uuid or edge.edge_type != "has_author" \
                or is_revision(edge) or only_created(graph, edge):
            continue
        tgt = graph.find_node_by_id(edge.edge_target)
        if _is_author_node(tgt):
            return tgt
    return None


def _containing_paradata_groups(graph, node_uuid):
    """ParadataNodeGroup UUIDs that contain ``node_uuid`` via an
    ``is_in_paradata_nodegroup`` edge.
    """
    groups = []
    for edge in graph.edges:
        if edge.edge_source != node_uuid or edge.edge_type != "is_in_paradata_nodegroup":
            continue
        grp = graph.find_node_by_id(edge.edge_target)
        if grp is not None and grp.__class__.__name__ == "ParadataNodeGroup":
            groups.append(grp.node_id)
    return groups


def _sibling_extractors_in_group(graph, group_uuid):
    """ExtractorNode instances that live in the same paradata group."""
    out = []
    for edge in graph.edges:
        if edge.edge_target != group_uuid or edge.edge_type != "is_in_paradata_nodegroup":
            continue
        node = graph.find_node_by_id(edge.edge_source)
        if node is None:
            continue
        for base in type(node).__mro__:
            if base.__name__ == "ExtractorNode":
                out.append(node)
                break
    return out


def _find_temporal_propertynode(graph, strat_node, temporal_type):
    """Return the PropertyNode declaring ``temporal_type`` on
    ``strat_node`` (directly via ``has_property``), or None.
    """
    from .nodes.property_node import PropertyNode

    for edge in graph.edges:
        if (edge.edge_source != strat_node.node_id
                or edge.edge_type != "has_property"):
            continue
        pn = graph.find_node_by_id(edge.edge_target)
        if not isinstance(pn, PropertyNode):
            continue
        if pn.property_type != temporal_type and pn.name != temporal_type:
            continue
        return pn
    return None


def _provenance_targets(graph, origin_uuid):
    """Yield the nodes reachable from ``origin_uuid`` via
    ``has_data_provenance`` outgoing edges. Typically ExtractorNode or
    CombinerNode. Used as the xlsx-sourced analogue of the
    is_in_paradata_nodegroup walk.
    """
    for edge in graph.edges:
        if edge.edge_source != origin_uuid or edge.edge_type != "has_data_provenance":
            continue
        tgt = graph.find_node_by_id(edge.edge_target)
        if tgt is not None:
            yield tgt


def _combines_targets(graph, origin_uuid):
    """Yield the ExtractorNodes combined by ``origin_uuid`` (a
    CombinerNode), via ``combines`` outgoing edges.
    """
    for edge in graph.edges:
        if edge.edge_source != origin_uuid or edge.edge_type != "combines":
            continue
        tgt = graph.find_node_by_id(edge.edge_target)
        if tgt is not None:
            yield tgt


def attribute_property_node(graph, property_node) -> Tuple[Optional[str], str, Optional[str]]:
    """Return ``(display_text, kind, author_uuid)`` for a PropertyNode.

    Resolution order (first hit wins):

    1. Direct: ``property_node → has_author → AuthorNode``.
    2. Via provenance chain: ``PN → has_data_provenance → Extractor →
       has_author`` (xlsx pipeline) or through a CombinerNode
       (``PN → has_data_provenance → Combiner → combines → Extractor →
       has_author``). This is how the ``UnifiedXLSXImporter`` wires
       attribution in the in-memory graph *before* the exporter bakes
       the paradata into yEd groups.
    3. Via paradata group siblings (yEd-sourced graphs): find groups
       containing the PropertyNode, then sibling ExtractorNodes in those
       groups; follow their ``has_author`` edges.

    If none of the lookups yields an author, returns
    ``(None, "unknown", None)``. ``AuthorAINode`` → kind ``"extractor"``;
    ``AuthorNode`` → kind ``"author"``.
    """
    if property_node is None:
        return None, "unknown", None

    # Step 1: direct has_author
    direct = _has_author_target(graph, property_node.node_id)
    if direct is not None:
        return _format_author_display(direct), _author_kind(direct), direct.node_id

    # Step 2: walk the provenance chain (has_data_provenance →
    # Extractor|Combiner → has_author, possibly via combines)
    for prov in _provenance_targets(graph, property_node.node_id):
        author = _has_author_target(graph, prov.node_id)
        if author is not None:
            return _format_author_display(author), _author_kind(author), author.node_id
        # If the provenance is a Combiner, walk further to its extractors
        if prov.__class__.__name__ == "CombinerNode":
            for ext in _combines_targets(graph, prov.node_id):
                author = _has_author_target(graph, ext.node_id)
                if author is not None:
                    return _format_author_display(author), _author_kind(author), author.node_id

    # Step 3: walk sibling extractors in containing paradata groups
    # (yEd-sourced graphs where paradata is visually grouped)
    for group_uuid in _containing_paradata_groups(graph, property_node.node_id):
        for ext in _sibling_extractors_in_group(graph, group_uuid):
            author = _has_author_target(graph, ext.node_id)
            if author is not None:
                return _format_author_display(author), _author_kind(author), author.node_id

    return None, "unknown", None


def attribute_temporal_claim(graph, strat_node, temporal_type) -> Tuple[Optional[str], str, Optional[str]]:
    """Attribute the temporal claim (``absolute_time_start`` /
    ``absolute_time_end``) on ``strat_node`` to an author or extractor.

    Finds the PropertyNode of the given temporal type attached to
    ``strat_node`` via ``has_property``, then delegates to
    :func:`attribute_property_node`. Returns
    ``(None, "unknown", None)`` when no such PropertyNode exists.
    """
    pn = _find_temporal_propertynode(graph, strat_node, temporal_type)
    if pn is None:
        return None, "unknown", None
    return attribute_property_node(graph, pn)


def format_attribution(graph, strat_node, temporal_type) -> str:
    """Short human-readable attribution suffix, e.g. ``"[attributed to
    StratiMiner-v1 (extractor)]"``, or an empty string when the claim
    cannot be attributed. Intended for inclusion in warning strings.
    """
    text, kind, _uuid = attribute_temporal_claim(graph, strat_node, temporal_type)
    if text is None:
        return ""
    return f" [attributed to {text} ({kind})]"


# ---------------------------------------------------------------------------
# Stratigraphic cycle detection
# ---------------------------------------------------------------------------

def _build_more_recent_graph(graph):
    """Adjacency ``{node_id: [more_recent_node_ids]}`` from stratigraphic
    edges, matching the semantics of :meth:`Graph._propagate_tpq_taq`.
    """
    adj = {}
    for edge in graph.edges:
        if edge.edge_type in _SOURCE_IS_MORE_RECENT:
            # source is more recent than target ⇒ target → source
            adj.setdefault(edge.edge_target, []).append(edge.edge_source)
        elif edge.edge_type in _TARGET_IS_MORE_RECENT:
            # target is more recent than source ⇒ source → target
            adj.setdefault(edge.edge_source, []).append(edge.edge_target)
    return adj


def detect_stratigraphic_cycles(graph) -> List[List[str]]:
    """Return a list of stratigraphic cycles. Each cycle is a list of
    ``node_id`` strings in traversal order; the first id is repeated
    implicitly at the end (not included). Self-loops (A → A) are
    included as one-element cycles.

    Uses iterative Tarjan SCC over the "more recent than" adjacency:
    a non-trivial SCC (size ≥ 2) is a cycle. Nodes that only sit on a
    self-loop are also reported.
    """
    adj = _build_more_recent_graph(graph)

    # Collect every node that participates in the stratigraphic graph.
    nodes = set(adj.keys())
    for nbrs in adj.values():
        nodes.update(nbrs)

    # Tarjan's SCC, iterative to avoid recursion limits on deep graphs.
    index_of = {}
    lowlink = {}
    on_stack = set()
    stack: List[str] = []
    sccs: List[List[str]] = []
    counter = [0]

    for root in nodes:
        if root in index_of:
            continue

        # Simulate recursion with an explicit stack of (node, neighbor_iter)
        work = [(root, iter(adj.get(root, [])))]
        index_of[root] = counter[0]
        lowlink[root] = counter[0]
        counter[0] += 1
        stack.append(root)
        on_stack.add(root)

        while work:
            node, it = work[-1]
            advanced = False
            for nb in it:
                if nb not in index_of:
                    index_of[nb] = counter[0]
                    lowlink[nb] = counter[0]
                    counter[0] += 1
                    stack.append(nb)
                    on_stack.add(nb)
                    work.append((nb, iter(adj.get(nb, []))))
                    advanced = True
                    break
                elif nb in on_stack:
                    lowlink[node] = min(lowlink[node], index_of[nb])
            if not advanced:
                # Pop: all neighbors visited
                if lowlink[node] == index_of[node]:
                    scc: List[str] = []
                    while True:
                        w = stack.pop()
                        on_stack.discard(w)
                        scc.append(w)
                        if w == node:
                            break
                    # A trivial SCC (single node with no self-loop) is not
                    # a cycle; include it only if there is a self-edge.
                    if len(scc) > 1:
                        sccs.append(list(reversed(scc)))
                    else:
                        lone = scc[0]
                        if lone in adj.get(lone, []):
                            sccs.append([lone])
                work.pop()
                if work:
                    parent = work[-1][0]
                    lowlink[parent] = min(lowlink[parent], lowlink[node])

    return sccs


# ---------------------------------------------------------------------------
# Paradata group coherence
# ---------------------------------------------------------------------------

def paradata_group_incoherences(graph) -> List[dict]:
    """PropertyNodes that sit in the ParadataNodeGroup of X without being X's.

    Every node that accepts properties receives them DIRECTLY
    (``X —has_property→ P``, connections datamodel 1.6.21). The group is a
    grouping on top of that, not a passage: it lets something be connected to
    the whole set of X's properties at once, or to one of them. So a property
    in X's group (``P —is_in_paradata_nodegroup→ G`` and
    ``X —has_paradata_nodegroup→ G``) with no ``X —has_property→ P`` is a group
    that says more than the graph does — the shape v1.6.1 wrote for an epoch's
    ``absolute_time_*`` before has_property accepted an EpochNode.

    Only PropertyNode members are checked: extractors, combiners and documents
    live in a group as the property's provenance, not as the owner's
    properties. Returns one record per (owner, property) pair,
    ``{owner, owner_name, group, property, property_name}``; read-only.
    """
    by_id = {n.node_id: n for n in graph.nodes}
    owned = set()
    owners_of: dict = {}
    for e in graph.edges:
        if e.edge_type == "has_property":
            owned.add((e.edge_source, e.edge_target))
        elif e.edge_type == "has_paradata_nodegroup":
            owners_of.setdefault(e.edge_target, []).append(e.edge_source)
    out: List[dict] = []
    for e in graph.edges:
        if e.edge_type != "is_in_paradata_nodegroup":
            continue
        prop = by_id.get(e.edge_source)
        if prop is None or getattr(prop, "node_type", None) != "property":
            continue
        for owner_id in owners_of.get(e.edge_target, ()):
            if (owner_id, prop.node_id) in owned:
                continue
            owner = by_id.get(owner_id)
            out.append({
                "owner": owner_id,
                "owner_name": getattr(owner, "name", owner_id),
                "group": e.edge_target,
                "property": prop.node_id,
                "property_name": prop.name,
            })
    return out


# ---------------------------------------------------------------------------
# An extractor that reads from a unit (connections 1.6.24)
# ---------------------------------------------------------------------------

def _property_key(prop) -> str:
    ptype = getattr(prop, "property_type", None)
    if not ptype or ptype == "string":
        ptype = getattr(prop, "name", None) or ""
    return str(ptype)


def extraction_source_hints(graph) -> List[dict]:
    """Extractors that read from a unit which does not have the property fed.

    ``extracted_from`` takes a StratigraphicNode since connections 1.6.24: an
    extractor may read FROM A UNIT that itself has the property (E.D.
    2026-09-29). When the unit read from has no property of the same name
    (``property_type``, else ``name``) as a property the extractor feeds, the
    reading may still be right — the unit is simply not described yet — so
    this is a SUGGESTION and never an issue: ``api.validate`` lists it under
    ``info``.

    A property is fed by an extractor directly (``P —has_data_provenance→ E``)
    or through a combiner (``P —has_data_provenance→ C —combines→ E``).
    One record per (extractor, unit, property):
    ``{extractor, extractor_name, unit, unit_name, property, property_name}``.
    Read-only.
    """
    from .nodes.stratigraphic_node import StratigraphicNode
    from .nodes.property_node import PropertyNode

    by_id = {n.node_id: n for n in graph.nodes}
    out_edges: dict = {}
    for e in graph.edges:
        out_edges.setdefault((e.edge_source, e.edge_type), []).append(e.edge_target)
    fed_by: dict = {}          # extractor id → [property]
    for e in graph.edges:
        if e.edge_type != "has_data_provenance":
            continue
        prop = by_id.get(e.edge_source)
        if not isinstance(prop, PropertyNode):
            continue
        head = by_id.get(e.edge_target)
        if head is None:
            continue
        if getattr(head, "node_type", None) == "combiner":
            heads = out_edges.get((head.node_id, "combines"), [])
        else:
            heads = [head.node_id]
        for ext_id in heads:
            fed_by.setdefault(ext_id, []).append(prop)

    def unit_keys(unit_id):
        return {_property_key(by_id[t])
                for t in out_edges.get((unit_id, "has_property"), [])
                if isinstance(by_id.get(t), PropertyNode)}

    out: List[dict] = []
    for e in graph.edges:
        if e.edge_type != "extracted_from":
            continue
        unit = by_id.get(e.edge_target)
        if not isinstance(unit, StratigraphicNode):
            continue
        ext = by_id.get(e.edge_source)
        has = unit_keys(unit.node_id)
        for prop in fed_by.get(e.edge_source, []):
            key = _property_key(prop)
            if key in has:
                continue
            out.append({
                "extractor": e.edge_source,
                "extractor_name": getattr(ext, "name", e.edge_source),
                "unit": unit.node_id,
                "unit_name": getattr(unit, "name", unit.node_id),
                "property": prop.node_id,
                "property_name": key,
            })
    return out


def read_only_edge_hints(graph) -> List[dict]:
    """Edges a file carries that the datamodel reads but no tool creates.

    Connections 1.6.51 (E.D., 28 Oct 2026): ``has_documentation`` from a
    PropertyNode to a DocumentNode is read from old files (BUGFIX-CONN3) and
    created by no tool — in EM the chain is explicit, property → extractor
    (``has_data_provenance``) → document (``extracted_from``). Connections
    1.6.86 (MICRO-COL3, E.D. 27 Dec 2026): ``has_representation_model`` from
    a stratigraphic unit to an RM, the same way — a unit is visible in a
    model, the RM is the model of an epoch. A SUGGESTION,
    never an issue: ``api.validate`` lists it under ``info``. The file is not
    touched. One record per edge:
    ``{edge, edge_type, source, source_name, target, target_name}``.
    Read-only.
    """
    from .edges.connection_resolver import connection_read_only
    by_id = {n.node_id: n for n in graph.nodes}
    out: List[dict] = []
    for e in graph.edges:
        src, tgt = by_id.get(e.edge_source), by_id.get(e.edge_target)
        if src is None or tgt is None:
            continue
        try:
            read_only = connection_read_only(src, tgt, e.edge_type)
        except Exception:  # pragma: no cover — an edge type the datamodel lacks
            read_only = False
        if read_only:
            out.append({"edge": e.edge_id, "edge_type": e.edge_type,
                        "source": src.node_id,
                        "source_name": getattr(src, "name", "") or src.node_id,
                        "target": tgt.node_id,
                        "target_name": getattr(tgt, "name", "") or tgt.node_id})
    return out


# ---------------------------------------------------------------------------
# An edge whose source is a text, not a node (MICRO-PT10, E.D. 7 Dec 2026)
# ---------------------------------------------------------------------------

def edge_source_hints(graph) -> List[dict]:
    """The edges whose ``attributes.source`` is NOT the id of a node of the
    graph — a bibliographic citation typed in, a name, an id of a node no
    longer there: the declared relations between patterns (is_after,
    has_same_time, changed_from, is_comparable_to, connections 1.6.63 / 1.6.64)
    want the id of a DocumentNode or ExtractorNode, so the source leaves to RDF
    (em:Assertion, crm:P70i). An INFORMATION with its action, «turn it into a
    document», never an issue and never a refusal: ``api.validate`` lists it
    under ``info``; the edge is kept as written. One record per edge:
    ``{edge, edge_type, source, target, text, action}`` (``action``
    ``make_document``). Read-only."""
    ids = {n.node_id for n in graph.nodes}
    out: List[dict] = []
    for e in graph.edges:
        attrs = getattr(e, "attributes", None)
        if not isinstance(attrs, dict):
            continue
        src = attrs.get("source")
        if not isinstance(src, str) or not src.strip() or src in ids:
            continue
        out.append({"edge": e.edge_id, "edge_type": e.edge_type,
                    "source": e.edge_source, "target": e.edge_target,
                    "text": src, "action": "make_document"})
    return out


# ---------------------------------------------------------------------------
# Units without a number (node datamodel 1.6.55, MICRO-LG11)
# ---------------------------------------------------------------------------

def unnumbered_hints(graph) -> List[dict]:
    """The stratigraphic units WITHOUT a number: «unit without a number:
    assign one» (MICRO-LG11, E.D. 23 Nov 2026).

    ``kind`` ``declared`` — the unit says so (``data.unnumbered``, node
    datamodel 1.6.55): recognised and recorded, its number not assigned
    yet; ``name_without_number`` — not declared, but nothing in its name
    is a number (:func:`s3dgraphy.rapporti.us_number_of`): it goes to
    pyArchInit with its name, and the warning asks for a number (MICRO-LG13:
    only a DECLARED unit is kept out of the export). A WARNING, never a correction: no
    number is ever invented, the number is assigned by a person. The
    continuity node (BR) is not a unit with a number and is not listed.
    One record per unit: ``{unit, name, kind}``. Read-only."""
    from .rapporti import is_declared_unnumbered, is_unnumbered_unit
    out: List[dict] = []
    for n in graph.nodes:
        if not is_unnumbered_unit(n):
            continue
        out.append({"unit": n.node_id,
                    "name": getattr(n, "name", "") or n.node_id,
                    "kind": "declared" if is_declared_unnumbered(n) else "name_without_number"})
    return out


# ---------------------------------------------------------------------------
# Documents named outside the D.nn series (MICRO-FOTO-DOCUMENTI-BBOX, C)
# ---------------------------------------------------------------------------

import re as _re
from .editorial import is_revision, only_created

#: the series a document's name follows: D.<n> (D.01, D.115)
DOCUMENT_SERIES_RE = _re.compile(r"^D\.(\d+)$")


def _series_number(name) -> Optional[int]:
    m = DOCUMENT_SERIES_RE.match(str(name or "").strip())
    return int(m.group(1)) if m else None


def _former_names(node) -> List[str]:
    """The names a node had before: ``data.former_names`` (a list) and
    ``data.former_name`` (one), oldest first, without repeats."""
    data = getattr(node, "data", None) or {}
    out: List[str] = []
    many = data.get("former_names")
    if isinstance(many, (list, tuple)):
        out.extend(str(x) for x in many if str(x or "").strip())
    one = data.get("former_name")
    if isinstance(one, str) and one.strip():
        out.append(one.strip())
    return [x for i, x in enumerate(out) if x not in out[:i]]


def document_series_hints(graph) -> List[dict]:
    """The documents whose name is OUTSIDE the D.nn series, each with the name
    proposed and what follows it (E.D., 13 Nov 2026: the TM003…TM045 tables of
    the Templu Mare make the documentary chain hard to read).

    The series is D.<n>; an extractor's D.<n>.<mm> is a sub-level of its
    document, never a document. A document already in the series is never
    reported, nor an entry of a bibliography (a document typed
    ``publication`` or ``dataset``, named by its citation: MICRO-PT47, PT50). The name PROPOSED is the ``former_name`` when it is in the series
    and free (no other node bears it, no other proposal took it), else the first
    next D.<n> (:func:`..document_names.next_document_name`, the highest + 1:
    MICRO-F p.3), written with the graph's padding (D.01…D.70 → D.71). Its extractors
    follow (TM015.01 → D.115.01) ONLY when they already read
    ``<document>.<nn>``; the others are listed, not renamed.

    One record per document, in the graph's order:
    ``{document, name, suggestion, from_former_name, extractors: [{id, from, to}],
    extractors_kept: [{id, name}]}``. Read-only.
    """
    by_id = {n.node_id: n for n in graph.nodes}
    docs = [n for n in graph.nodes if getattr(n, "node_type", "") == "document"]
    names = {str(getattr(n, "name", "") or "").strip() for n in graph.nodes}
    from .document_names import next_document_name
    proposed: List[str] = []
    taken = set(names)
    out: List[dict] = []
    from .bibliography import is_entry
    for doc in docs:
        name = str(getattr(doc, "name", "") or "").strip()
        if _series_number(name) is not None:
            continue
        # MICRO-PT47: an ENTRY of a bibliography (typed ``publication``,
        # MICRO-PT46) is named by its citation, not in the series
        if is_entry(doc):      # MICRO-PT50: a dataset is an entry too
            continue
        suggestion, from_former = None, False
        for former in reversed(_former_names(doc)):
            k = _series_number(former)
            if k is not None and former not in taken:
                suggestion, from_former = former, True
                break
        if suggestion is None:
            suggestion = next_document_name(graph, after=proposed)
            while suggestion in taken:
                proposed.append(suggestion)
                suggestion = next_document_name(graph, after=proposed)
        proposed.append(suggestion)
        taken.add(suggestion)
        moved, kept = [], []
        prefix = f"{name}." if name else None
        for e in graph.edges:
            if e.edge_type != "extracted_from" or e.edge_target != doc.node_id:
                continue
            x = by_id.get(e.edge_source)
            if x is None or getattr(x, "node_type", "") != "extractor":
                continue
            xname = str(getattr(x, "name", "") or "").strip()
            tail = xname[len(prefix):] if prefix and xname.startswith(prefix) else None
            if tail and tail.isdigit():
                moved.append({"id": x.node_id, "from": xname, "to": f"{suggestion}.{tail}"})
            else:
                kept.append({"id": x.node_id, "name": xname})
        out.append({"document": doc.node_id, "name": name, "suggestion": suggestion,
                    "from_former_name": from_former,
                    "extractors": moved, "extractors_kept": kept})
    return out


def rename_documents_to_series(graph, documents: Optional[List[str]] = None,
                               dry_run: bool = True) -> List[dict]:
    """Apply :func:`document_series_hints` — to the given documents, or to all.

    The old name is kept: in ``data.former_name`` when the node has none (or
    had the proposed one there), else appended to ``data.former_names``. The
    extractors that follow are renamed with their old name kept the same way.
    No edge is touched. With ``dry_run`` (the default) nothing is written: the
    records are the preview. Returns the records applied.
    """
    hints = document_series_hints(graph)
    if documents is not None:
        want = set(documents)
        hints = [h for h in hints if h["document"] in want]
    if dry_run:
        return hints
    by_id = {n.node_id: n for n in graph.nodes}

    def keep_old(node, old: str, new: str) -> None:
        data = node.data if isinstance(getattr(node, "data", None), dict) else {}
        node.data = data
        former = data.get("former_name")
        if not former or former == new:
            data["former_name"] = old
        else:
            many = list(data.get("former_names") or [])
            if old not in many and old != former:
                many.append(old)
            data["former_names"] = many

    for h in hints:
        doc = by_id[h["document"]]
        keep_old(doc, h["name"], h["suggestion"])
        doc.name = h["suggestion"]
        for x in h["extractors"]:
            node = by_id.get(x["id"])
            if node is not None:
                keep_old(node, x["from"], x["to"])
                node.name = x["to"]
    return hints
