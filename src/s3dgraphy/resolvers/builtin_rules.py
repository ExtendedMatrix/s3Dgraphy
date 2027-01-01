# s3dgraphy/resolvers/builtin_rules.py
"""Built-in PropagationRules registered at import time.

- ``absolute_time_start`` / ``absolute_time_end``: feed Layer B (TPQ/TAQ closure)
  and reproduce the behavior of the previous hardcoded
  ``Graph._calculate_base_chronology``.
- ``author`` / ``license`` / ``embargo``: rights metadata. Node- and
  swimlane-level getters follow ``has_author`` / ``has_license`` /
  ``has_embargo`` edges. Graph-level (MIG1-A / DP-65): read the AuthorNode /
  LicenseNode / EmbargoNode MEMBERS of the graph-scope ParadataNodeGroup owned
  by the graph-self node (``GraphNode``); the legacy ``graph.attributes`` read
  is gone (clean cut — one reader per scope). A one-shot importer migration
  materialises legacy ``graph.data`` fields into these nodes.
"""

from .property_resolver import PropagationRule, register_rule


# ---------------------------------------------------------------------------
# Chronology — Layer A seed getters
# ---------------------------------------------------------------------------

def _node_temporal_property_found(graph, node, property_type):
    """``(value, PropertyNode)`` for the first dated PropertyNode of the given
    type attached to ``node``, or None.

    Mirrors Graph._find_temporal_property: matches by ``property_type`` OR by
    node name, and falls back to ``description`` when ``value`` is empty
    (GraphML imports sometimes put the numeric value in description).
    """
    try:
        edges = graph.get_connected_edges(node.node_id)
    except Exception:
        return None
    return _dated_property(graph, edges, node.node_id, property_type)


def _dated_property(graph, edges, node_id, property_type):
    """:func:`_node_temporal_property_found` among ``edges``: who walks many
    nodes gives the edges of an index, instead of asking the whole graph."""
    from ..nodes.property_node import PropertyNode  # local import breaks cycle

    for edge in edges:
        if edge.edge_type != "has_property" or edge.edge_source != node_id:
            continue
        prop = graph.find_node_by_id(edge.edge_target)
        if not isinstance(prop, PropertyNode):
            continue
        if prop.property_type != property_type and prop.name != property_type:
            continue

        raw = prop.value
        if (raw is None or raw == "") and prop.description and not (prop.data or {}).get("range"):
            # GraphML-style storage in description
            try:
                float(prop.description)
                raw = prop.description
            except (ValueError, TypeError):
                raw = None

        if raw is None or raw == "":
            continue
        try:
            return float(raw), prop
        except (ValueError, TypeError):
            continue
    return None


def _node_temporal_property(graph, node, property_type):
    """The value of :func:`_node_temporal_property_found`, or None."""
    found = _node_temporal_property_found(graph, node, property_type)
    return found[0] if found is not None else None


# ---------------------------------------------------------------------------
# Containment terminus post quem — READ-TIME, nothing is written
# ---------------------------------------------------------------------------

def _contained_in(graph, node):
    """The nodes this one contains: the source end of its ``is_part_of`` edges.

    A SERIES contains nothing here (MICRO-PT98, connections 1.6.80): what is
    part of a series (the column USV146 of the series of the columns USV145,
    the VSF its serVSF repeats) is one of its REPETITIONS, not a find in a
    deposit — a column added by a later restoration does not make the series
    later. The series keeps its own dating (its epochs); as a MEMBER of a unit
    (the brick courses of the wall US 12) it dates that unit as any member."""
    from ..classification import is_series
    if is_series(getattr(node, "node_type", "") or ""):
        return []
    members = []
    for edge in getattr(graph, "edges", []) or []:
        if getattr(edge, "edge_type", None) != "is_part_of":
            continue
        if getattr(edge, "edge_target", None) != node.node_id:
            continue
        member = graph.find_node_by_id(edge.edge_source)
        if member is not None:
            members.append(member)
    return members


def _changed_from(graph, node):
    """The original this node is a later state of: the target of its
    ``changed_from`` edge (RSF100b ``changed_from`` SF100), or None."""
    for edge in getattr(graph, "edges", []) or []:
        if (getattr(edge, "edge_type", None) == "changed_from"
                and getattr(edge, "edge_source", None) == node.node_id):
            original = graph.find_node_by_id(edge.edge_target)
            if original is not None:
                return original
    return None


def member_start(graph, member):
    """The start a CONTAINED member brings to its container: ``(value, original)``.

    Three readings, in order, and the order is the rule (E.D., 28 Sep 2026):

    1. a start WRITTEN on the member itself (its own ``absolute_time_start``);
    2. if the member is a later state of something (``changed_from``, the reused
       capital RSF100b ← SF100), the start written on the original — or, when
       nothing is written there either, the epoch the ORIGINAL was born in. The
       instance's own epoch is never read: it is the time of the REUSE, i.e. the
       time of the very wall it would date, and a wall cannot be its own TPQ;
    3. otherwise the member's resolved start (written or epoch), as before.

    ``original`` is the node the value was read on when it is not the member
    (case 2), else None. ``(None, None)`` when nothing is dated.
    """
    from .property_resolver import resolve, get_rule

    own = _node_temporal_property(graph, member, "absolute_time_start")
    if own is not None:
        return own, None

    back = {member.node_id}
    last = None
    x = _changed_from(graph, member)
    while x is not None and x.node_id not in back:
        back.add(x.node_id)
        last = x
        written = _node_temporal_property(graph, x, "absolute_time_start")
        if written is not None:
            return written, x
        x = _changed_from(graph, x)
    if last is not None:
        v = resolve(graph, last, get_rule("absolute_time_start"))
        return (float(v), last) if v is not None else (None, None)

    v = resolve(graph, member, get_rule("absolute_time_start"))
    return (float(v), None) if v is not None else (None, None)


def containment_tpq_detail(graph, node, _seen=None):
    """Like :func:`containment_tpq`, with the original the date was read on.

    Returns ``(value, witness_member, original_or_None)`` or ``None``.
    """
    seen = set(_seen or ())
    if node.node_id in seen:
        return None
    seen.add(node.node_id)

    best = None
    for member in _contained_in(graph, node):
        candidates = []
        value, original = member_start(graph, member)
        if value is not None:
            candidates.append((value, member, original))
        nested = containment_tpq_detail(graph, member, seen)
        if nested is not None:
            candidates.append((nested[0], member, nested[2]))
        for cand in candidates:
            if best is None or cand[0] > best[0]:
                best = cand
    return best


def containment_tpq(graph, node, _seen=None):
    """Terminus post quem a node gets from what it contains, computed on read.

    The oldest rule in the trade, and the reason finds are recorded by locus at
    all: a deposit cannot have formed BEFORE the most recent thing found in it.
    An Umayyad sherd in a layer says the layer is Umayyad or later; the Iron Age
    sherd beside it says nothing, because it was already old when it arrived.

    It is a READING, not a value. Nothing is written to the node and nothing
    reaches the document: change a find's epoch, or move it to another locus,
    and the next call answers differently.

    Recurses through nested containment (a fragment inside a reconstructed
    whole, that whole inside a unit), with a visited set so that a containment
    cycle in bad data returns instead of spinning. A member with no date of its
    own is read through ``changed_from`` on its original (:func:`member_start`).

    Returns ``(value, witness_node)``, or ``None`` when nothing inside is dated.
    Only the start is read: a find dates the earliest moment the deposit can
    have formed and says nothing about the latest, so no terminus ante quem is
    inferred from residual material.
    """
    found = containment_tpq_detail(graph, node, _seen)
    return (found[0], found[1]) if found is not None else None


def _containment_tpq_node(graph, node):
    found = containment_tpq(graph, node)
    return found[0] if found else None


def _absolute_time_start_node(graph, node):
    return _node_temporal_property(graph, node, "absolute_time_start")


def _absolute_time_end_node(graph, node):
    return _node_temporal_property(graph, node, "absolute_time_end")


def _epoch_start(graph, epoch):
    """Swimlane-level start for chronology.

    A PropertyNode named ``absolute_time_start`` attached to the EpochNode
    via ``has_property`` (typically placed inside an SL_PD free paradata
    group, auto-edged by the importer) wins over the header
    ``epoch.start_time`` declared in the yEd swimlane title. The two
    declarations should agree; when they don't, the importer also emits
    a ``[chronology mismatch]`` warning so the user can reconcile the
    source.
    """
    pn_val = _node_temporal_property(graph, epoch, "absolute_time_start")
    if pn_val is not None:
        return pn_val
    val = getattr(epoch, "start_time", None)
    return float(val) if val is not None else None


def _epoch_end(graph, epoch):
    """Swimlane-level end for chronology. Mirrors :func:`_epoch_start`: a
    PropertyNode ``absolute_time_end`` on the Epoch wins over the header
    ``epoch.end_time``.
    """
    pn_val = _node_temporal_property(graph, epoch, "absolute_time_end")
    if pn_val is not None:
        return pn_val
    val = getattr(epoch, "end_time", None)
    return float(val) if val is not None else None


CHRONOLOGY_START_RULE = PropagationRule(
    id="absolute_time_start",
    label="Chronology — start",
    node_getter=_absolute_time_start_node,
    swimlane_getter=_epoch_start,
    swimlane_aggregate=min,   # earliest start across all connected epochs
    # No graph-level default for chronology today.
)


CHRONOLOGY_END_RULE = PropagationRule(
    id="absolute_time_end",
    label="Chronology — end",
    node_getter=_absolute_time_end_node,
    swimlane_getter=_epoch_end,
    swimlane_aggregate=max,   # latest end across all connected epochs
)


# ---------------------------------------------------------------------------
# Author — stub ready for DP-51. Node/swimlane getters are inert for now.
# ---------------------------------------------------------------------------

def _first_connected_target(graph, node, edge_type, target_cls_name):
    """First node connected via ``edge_type`` matching ``target_cls_name``
    (or any of its superclasses), or None.
    """
    for t in _all_connected_targets(graph, node, edge_type, target_cls_name):
        return t
    return None


def _all_connected_targets(graph, node, edge_type, target_cls_name, wanted=None):
    """All nodes connected via ``edge_type`` matching ``target_cls_name``
    (or any of its superclasses), by the edges ``wanted`` accepts when given.
    Yields in stable edge order.
    """
    try:
        edges = list(graph.indices.edges_by_source_type.get((node.node_id, edge_type), ()))
    except Exception:
        return
    for edge in edges:
        target = graph.find_node_by_id(edge.edge_target)
        if target is None or (wanted is not None and not wanted(edge)):
            continue
        for base in type(target).__mro__:
            if base.__name__ == target_cls_name:
                yield target
                break


# Users of the yEd palette (1.5 dev9+ convention) store a short code as the
# AuthorNode name (e.g. ``A.01``) and the full human data (name, surname,
# ORCID) in the description. Keeping the description as the display value
# matches what the user wants to see in every panel.

def _format_author(author_node):
    """Stable display string for an AuthorNode/AuthorAINode.

    Precedence:
      1. ``description`` — the human-readable content filled in yEd
         (e.g. ``Giulia Rossi, ORCID:0000-...``). This is the canonical
         display according to the 1.5 dev9 palette convention.
      2. ``data["name"] + data["surname"]`` — populated by the legacy
         AuthorNode constructor when explicit first/last names are set.
      3. ``node.name`` — the short code (``A.01``, ``AI.01``) as last
         resort, so at least the identifier appears in the UI.
    """
    if author_node is None:
        return None

    description = (getattr(author_node, "description", "") or "").strip()
    if description:
        return description

    data = getattr(author_node, "data", {}) or {}
    name = data.get("name")
    surname = data.get("surname")
    # Skip sentinel defaults from the legacy constructor
    if name and name != "noname" and surname and surname != "nosurname":
        # MICRO-K §B5: never the surname twice (a name that already carries it)
        from ..person_name import compose_name
        return compose_name(name, surname)
    if name and name != "noname":
        return name
    if surname and surname != "nosurname":
        return surname

    return getattr(author_node, "name", None)


_AUTHOR_SEPARATOR = " ; "


def person_key(author_node):
    """What makes two author nodes ONE person: the same ORCID iD, else the node
    itself (a name alone never does: :mod:`s3dgraphy.person_identity`)."""
    from ..editorial import normalize_orcid
    data = getattr(author_node, "data", None) or {}
    return normalize_orcid(data.get("orcid")) or author_node.node_id


def _one_per_person(authors):
    """The author nodes in their order, one per person; None when there is none."""
    first = {}
    for author in authors:
        first.setdefault(person_key(author), author)
    return list(first.values()) or None


def _explicit_authors(graph, origin):
    """The authors written ON ``origin`` (``has_author``); who only changed it is
    not one (:func:`~s3dgraphy.editorial.is_revision`), nor is a model."""
    from ..editorial import says_author
    return _one_per_person(_all_connected_targets(graph, origin, "has_author", "AuthorNode",
                                                  lambda e: says_author(graph, e)))


def _revisers(graph, origin):
    """Who changed the content of ``origin``, one per person."""
    from ..editorial import is_model, is_revision
    return _one_per_person(a for a in _all_connected_targets(graph, origin, "has_author", "AuthorNode", is_revision)
                           if not is_model(a))


def _supports(graph, origin):
    """The models that helped with ``origin``: its ``has_author`` to an
    AuthorAINode, whatever role an older file wrote there, and ``ai_assisted.by``."""
    from ..ai_validation import ai_marker
    from ..editorial import is_model
    said = [*_all_connected_targets(graph, origin, "has_author", "AuthorAINode"),
            graph.find_node_by_id((ai_marker(origin) or {}).get("by") or "")]
    return list(dict.fromkeys(a.node_id for a in said if a is not None and is_model(a)))


def unverified_models(graph, node):
    """The models that are the authors of ``node`` because nobody has verified what
    they wrote (MICRO-SF253f, E.D. 1 Jan 2027, 09:10): the node is ``ai_assisted``
    without ``validated_by``, and the model wrote it whole or it is a property (its
    text is the node). There the inheritance stops: the general author, or the
    author of the unit, does not cover a text of a model nobody has verified. Some
    fields of another node (the description kept on the unit) leave the node to
    who holds for it. → the ids of the models, or an empty list."""
    from ..ai_validation import is_validated
    return [] if is_validated(node) or not is_model_text(node) else _supports(graph, node)


def is_model_text(node):
    """A text a model wrote, checked or not: the node is ``ai_assisted`` and the
    model wrote it whole, or it is a property (its text is the node). Who holds
    for it is who launched the model and who checked it, never an author above
    (MICRO-SF253f)."""
    from ..ai_validation import is_ai_assisted, touched_fields
    return is_ai_assisted(node) and (touched_fields(node) is None
                                     or getattr(node, "node_type", None) == "property")


def _graph_authors(graph):
    """The general authors of the graph: the AuthorNode members of the
    graph-scope PDG (DP-65), never a model. MIG1-A clean cut:
    ``graph.attributes`` is not read."""
    from ..editorial import is_model
    return _one_per_person(a for a in _graph_scope_members(graph, "AuthorNode") if not is_model(a))


def _join_authors(authors):
    """The display string of some authors (several: ``_AUTHOR_SEPARATOR``)."""
    return _AUTHOR_SEPARATOR.join(dict.fromkeys(
        text for text in map(_format_author, authors or ()) if text)) or None


def _author_level(graph, node):
    """The authors of a node, or of an epoch, as text."""
    attrs = getattr(node, "attributes", None) or {}
    if attrs.get("author"):
        return attrs["author"]
    models = [graph.find_node_by_id(m) for m in unverified_models(graph, node)]
    return _join_authors([*models, *_launchers(graph, node), *(_explicit_authors(graph, node) or ())])


def _launchers(graph, node):
    """Who launched the model that wrote the text of ``node``
    (``ai_assisted.launched_by``, MICRO-SF253g), when no ``has_author`` says it."""
    from ..ai_validation import ai_marker, launcher_of
    if not (ai_marker(node) or {}).get("launched_by") or not is_model_text(node):
        return []
    who = launcher_of(graph, node)
    known = {person_key(a) for a in _explicit_authors(graph, node) or ()}
    return [] if who is None or person_key(who) in known else [who]


def _graph_scope_members(graph, target_cls_name):
    """Members of the graph-scope ParadataNodeGroup matching ``target_cls_name``.

    MIG1-A / DP-65: the graph-self node (``GraphNode``, node_type ``graph``)
    owns a graph-scope ``ParadataNodeGroup`` via ``has_paradata_nodegroup``; the
    author / licence / embargo metadata live as ``AuthorNode`` / ``LicenseNode``
    / ``EmbargoNode`` MEMBERS of that group (``is_in_paradata_nodegroup``),
    replacing the legacy ``graph.attributes`` fields. Yields matching member
    nodes (subclass-aware) in stable edge order.
    """
    try:
        roots = graph.get_nodes_by_type("graph")
    except Exception:
        return
    for root in roots:
        for edge in graph.indices.edges_by_source_type.get((root.node_id, "has_paradata_nodegroup"), ()):
            pdg = graph.find_node_by_id(edge.edge_target)
            if pdg is None:
                continue
            for medge in graph.indices.edges_by_target_type.get((pdg.node_id, "is_in_paradata_nodegroup"), ()):
                member = graph.find_node_by_id(medge.edge_source)
                if member is None:
                    continue
                for base in type(member).__mro__:
                    if base.__name__ == target_cls_name:
                        yield member
                        break


AUTHOR_RULE = PropagationRule(
    id="author",
    label="Author",
    node_getter=_author_level,
    swimlane_getter=_author_level,
    graph_getter=lambda graph: _join_authors(_graph_authors(graph)),
)


def authors_of(graph, node):
    """Who the authors of a node are: THE rule, written here once (MICRO-SF253b,
    E.D. 30 Dec 2026). The levels are those of :data:`AUTHOR_RULE`, which gives
    the same answer as text.

    ``{authors, explicit, inherited, revisers, supported_by, level, origin,
    chain}``, the first five lists of author node ids, one per person:

    * ``explicit`` — the ``has_author`` of the node itself; not of who only
      created it, when a model launched by somebody else has written its text
      since (:func:`~s3dgraphy.editorial.only_created`, MICRO-SF253g);
    * ``inherited`` — what the node says when it has none: a property takes the
      authors of its unit, a unit those of its epoch, else the general authors
      of the graph. ``level``, ``origin`` and ``chain`` say from where, as
      :func:`~s3dgraphy.resolvers.provenance.resolve_provenance` does;
    * ``authors`` — whose the node is: the explicit, which take the place of the
      inherited, else the inherited. On a text of a model, who launched it too
      (``ai_assisted.launched_by``), even when no edge says it;
    * ``revisers`` — who changed its content (role ``revisore``): apart, never
      inherited, never in the place of an author;
    * ``supported_by`` — the models that helped a text a person has verified
      (MICRO-SF253c; MICRO-SF253f, E.D. 1 Jan 2027, 09:10): after the verification
      the authors are persons and the model is a support, never a reviser. Apart
      and never inherited, as the revisers;
    * ``unverified`` — True while a model is an author (:func:`unverified_models`):
      BEFORE the verification the author of what a model wrote is the model, in
      ``authors`` beside the persons written on the node (who launched it), and
      the inheritance stops there: ``inherited`` is empty, nobody above covers
      it. ``supported_by`` is empty then: the model is among the authors.

    Accepts a node or an id. Read only."""
    from .provenance import LiveEdgeIndex, resolve_provenance
    nid = node if isinstance(node, str) else node.node_id
    node = graph.find_node_by_id(nid)
    if node is None:
        raise KeyError(f"no node {nid!r} in this graph")

    def above(g, n):
        return None if n.node_id == nid else _explicit_authors(g, n)

    said = resolve_provenance(graph, node, PropagationRule(
        id="authors_above", node_getter=above, swimlane_getter=above,
        graph_getter=_graph_authors), index=LiveEdgeIndex(graph))
    explicit = [a.node_id for a in _explicit_authors(graph, node) or ()]
    revisers = [a.node_id for a in _revisers(graph, node) or ()]
    models = unverified_models(graph, node)
    launched = [a.node_id for a in _launchers(graph, node)]
    if models:                                        # the model's, until a person verifies
        return {"authors": models + launched + explicit, "explicit": explicit, "inherited": [],
                "revisers": revisers, "supported_by": [], "unverified": True,
                "level": "node", "origin": nid, "chain": [nid]}
    inherited = [a.node_id for a in said["value"] or ()]
    return {"authors": launched + explicit or inherited, "explicit": explicit, "inherited": inherited,
            "revisers": revisers, "supported_by": _supports(graph, node), "unverified": False,
            "level": said["level"], "origin": said["origin"], "chain": said["chain"]}


# ---------------------------------------------------------------------------
# License — node-level via has_license, graph-level legacy via canvas header
# ---------------------------------------------------------------------------

def _format_license(license_node):
    if license_node is None:
        return None
    data = getattr(license_node, "data", {}) or {}
    t = data.get("license_type")
    url = data.get("url")
    if t and url:
        return f"{t} ({url})"
    return t or url or getattr(license_node, "name", None)


def _license_node_level(graph, node):
    if hasattr(node, "attributes") and node.attributes.get("license"):
        return node.attributes["license"]
    return _format_license(_first_connected_target(graph, node, "has_license", "LicenseNode"))


def _license_swimlane_level(graph, epoch):
    attrs = getattr(epoch, "attributes", {}) or {}
    if attrs.get("license"):
        return attrs["license"]
    return _format_license(_first_connected_target(graph, epoch, "has_license", "LicenseNode"))


def _license_graph_level(graph):
    """Graph-scope licence = first ``LicenseNode`` member of the graph-scope PDG
    (DP-65). MIG1-A clean cut from ``graph.attributes['license']``."""
    for lic in _graph_scope_members(graph, "LicenseNode"):
        v = _format_license(lic)
        if v:
            return v
    return None


LICENSE_RULE = PropagationRule(
    id="license",
    label="License",
    node_getter=_license_node_level,
    swimlane_getter=_license_swimlane_level,
    graph_getter=_license_graph_level,
)


# ---------------------------------------------------------------------------
# Embargo — node-level via has_embargo (can be direct or chained via license)
# ---------------------------------------------------------------------------

def _format_embargo(embargo_node):
    if embargo_node is None:
        return None
    data = getattr(embargo_node, "data", {}) or {}
    start = data.get("embargo_start") or getattr(embargo_node, "embargo_start", None)
    end = data.get("embargo_end") or getattr(embargo_node, "embargo_end", None)
    reason = data.get("reason") or getattr(embargo_node, "reason", "")
    if start and end:
        return f"{start}..{end}" + (f" ({reason})" if reason else "")
    if start:
        return f"from {start}" + (f" ({reason})" if reason else "")
    return getattr(embargo_node, "name", None)


def _embargo_node_level(graph, node):
    if hasattr(node, "attributes") and node.attributes.get("embargo"):
        return node.attributes["embargo"]
    return _format_embargo(_first_connected_target(graph, node, "has_embargo", "EmbargoNode"))


def _embargo_swimlane_level(graph, epoch):
    attrs = getattr(epoch, "attributes", {}) or {}
    if attrs.get("embargo"):
        return attrs["embargo"]
    return _format_embargo(_first_connected_target(graph, epoch, "has_embargo", "EmbargoNode"))


def _embargo_graph_level(graph):
    """Graph-scope embargo = first ``EmbargoNode`` member of the graph-scope PDG
    (DP-65). MIG1-A clean cut from ``graph.attributes['embargo']``."""
    for emb in _graph_scope_members(graph, "EmbargoNode"):
        v = _format_embargo(emb)
        if v:
            return v
    return None


EMBARGO_RULE = PropagationRule(
    id="embargo",
    label="Embargo",
    node_getter=_embargo_node_level,
    swimlane_getter=_embargo_swimlane_level,
    graph_getter=_embargo_graph_level,
)


# ---------------------------------------------------------------------------
# Register on import
# ---------------------------------------------------------------------------

CONTAINMENT_TPQ_RULE = PropagationRule(
    id="containment_tpq",
    label="Terminus post quem from contained objects",
    # Node level only, and deliberately: this is not a scope that falls back to
    # the swimlane or the canvas. Either something dated is inside this node, or
    # the reading has nothing to say.
    node_getter=_containment_tpq_node,
)


for _r in (CHRONOLOGY_START_RULE, CHRONOLOGY_END_RULE,
           AUTHOR_RULE, LICENSE_RULE, EMBARGO_RULE,
           CONTAINMENT_TPQ_RULE):
    register_rule(_r)
