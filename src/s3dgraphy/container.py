"""The em.json CONTAINER — a project is one file holding one or more graphs.

The decision (E.D., 2026-08-13): **an em.json/emj is always a container**::

    {
      "header": {...},
      "graphs": {
        "<graph id>": { "nodes": [...], "edges": [...] },
        "shelf":      { ... em_collection: "ShelfGraph" },
        "dtc":        { ... em_collection: "DTCCorpus" }
      },
      "active_graph_id": "<graph id>",
      "layout": { ...the active graph's layout, a copy... }
    }

**One layout per graph (2026-10-02).** Each member carries its own arrangement
INSIDE its section, ``graphs.<id>.layout`` (positions, lanes, canvas, folded
groups — the single-graph ``layout`` object, unchanged). The file-level
``layout`` stays, written as a COPY of the active graph's, for whoever reads only
that (Heriverse, the files written before today). Reading:
``graphs.<id>.layout`` when the member has one; otherwise the file-level
``layout`` goes to ONE graph — the one whose nodes it positions, else the
active one (or the only one); the other graphs of an old file have no arrangement and are laid out afresh, which the reader
says once. Until today the file had ONE layout for every graph, and whichever
graph was saved first gave it away: measured on San Pietro, the layout in the
file was an empty seed's and the real graph had lost every position.
``EMStudio/frontend/src/container.ts`` applies the same rule, and the shared
fixture ``tests/fixtures/container-layout-parity.json`` keeps the two equal.

A study is one or more graphs plus its shelf and its **documentation** (the DTC
corpus, 2026-08-17: acquisitions, transformations and the resources they are
about — a forest that shares its leaves, and ontologically not a matrix); a
single graph is a **container-of-one**. This is the shape **Heriverse already reads**, so writing
it means Heriverse does not change — the format was not invented here, it was
adopted.

Why it matters beyond tidiness: the project becomes **one portable file**, and
"integrate later" becomes a local operation. You work offline on your own emj,
somebody else works on theirs, and afterwards one container takes in the other's
graphs — nodes shared between them merge **by UUID**, which s3Dgraphy has always
been able to do (`add_node(overwrite=True)`). No server, no session, no lock.

**P3 (2026-08-13) — the merge is now DATED and the conflicts are VISIBLE.**
Two divergent edits of the same node no longer resolve as "whoever arrived
last": the editorial stamps decide (`modified_at`, falling back to
`created_at`), the more recent version wins, and every contested node is
recorded in `MergeReport.conflicts` saying *who overwrote whom, and when*.
Deciding by date rather than by arrival makes the result **independent of the
order you merge in** — A into B and B into A land on the same project, which is
the least a collaboration tool owes you.

**P4.1 (2026-08-13) — the merge is a CRDT, and P3's missing piece arrived.**
The algebra moved to :mod:`s3dgraphy.crdt`: **OR-Set** for presence (with
tombstones) and **LWW-per-field** for content, clocks = the editorial stamps.
What that buys, concretely: two people who edited DIFFERENT fields of the same
node now keep **both** edits — the field-level fusion P3 had to declare as a
limit. Only a field they both wrote is a decision, and it is reported per field.

What this module deliberately does NOT do:

* **real-time transport.** The relay (StratiGraph Server: fan-out + op-log + presence) is
  P4.2, and the client is P4.3. The algebra converges without a coordinator,
  which is exactly why it can be built and proved first, on a table.
* **tombstone GC.** Deletions stay as marks; compacting them belongs to the
  snapshot pass (P4.2), when it is knowable that every client is past the point.
* **manual conflict resolution UI**: this module produces the record; deciding
  what to do about it belongs upstream, where a person is.

Reading accepts BOTH shapes, always: the legacy single-graph document (which is
every file written before today) opens as a container-of-one, and nothing on
anybody's disk breaks.
"""

from __future__ import annotations

import copy
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import aside, crdt, foreign
from .graph import REQUESTED_EDGE_TYPE, Graph
from .graph_names import graph_name, written_name
from .notes import IMPORTED_NOTES, imported_notes

#: The key that makes a document a container.
GRAPHS_KEY = "graphs"

#: Where a member keeps its own arrangement: ``graphs.<id>.layout``.
LAYOUT_KEY = "layout"

#: The conventional member id of the project shelf. Any id works — the marker
#: (`graph.data["em_collection"] == "ShelfGraph"`) is what identifies it — but
#: this is the one Heriverse uses, so writing it keeps the two aligned.
SHELF_MEMBER_ID = "shelf"


# ── P3 · light-weight project versioning ─────────────────────────────────────
#
# The key under which the project's version travels in the file. Deliberately
# NOT inside `header`: the header describes the FORMAT (em.json version,
# datamodel stamps) and this describes the WORK. Two different questions, and a
# reader looking for "which version of the study is this" should not have to
# know how the format numbers itself.
VERSION_KEY = "version"


@dataclass
class ProjectVersion:
    """Which revision of the project this file is — the light-weight kind.

    Four fields and no event log: a counter you can say out loud ("v3"), a
    stable id of THIS content, the id of the version it grew out of, and when.
    That is enough to answer "what did I merge, and against what do I compare",
    and to pin something citable — which is what a project needs before it needs
    a full history.

    NOT the DTC. A transformation chain records how a digital object was MADE
    (crmdig:D7 and friends); this records that a document changed. Using the DTC
    to track the DTC would be a category error and an unreadable graph.
    """

    number: int = 1
    #: content digest of this version, `sha256:<12 hex>` — the algorithm travels
    #: with the value, as everywhere else in EM (see the shelf checksum)
    id: str = ""
    was_revision_of: Optional[str] = None
    modified_at: Optional[str] = None
    #: the keys of the block nobody here knows, written back (MICRO-EXT1)
    foreign: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"number": self.number}
        if self.id:
            out["id"] = self.id
        if self.was_revision_of:
            out["was_revision_of"] = self.was_revision_of
        if self.modified_at:
            out["modified_at"] = self.modified_at
        return foreign.put_back(out, self.foreign)

    @staticmethod
    def from_dict(raw: Any) -> Optional["ProjectVersion"]:
        if not isinstance(raw, dict):
            return None
        try:
            number = int(raw.get("number") or 1)
        except (TypeError, ValueError):
            number = 1
        return ProjectVersion(
            number=number,
            id=str(raw.get("id") or ""),
            was_revision_of=(str(raw["was_revision_of"])
                             if raw.get("was_revision_of") else None),
            modified_at=(str(raw["modified_at"]) if raw.get("modified_at") else None),
            foreign=foreign.leftover(
                raw, ("number", "id", "was_revision_of", "modified_at")),
        )

    def label(self) -> str:
        """"v3 (from v2)" — the sentence a status bar wants."""
        if self.was_revision_of:
            return f"v{self.number} (from {self.was_revision_of[:15]})"
        return f"v{self.number}"


def content_digest(doc: Dict[str, Any]) -> str:
    """`sha256:<12 hex>` over the project's CONTENT.

    The graphs and which one was active — NOT the layout, not the presentation
    (the colour schemes: a way of looking, MICRO-T), and not the version
    block itself. Moving a box is not a new version of a study, and hashing the
    version block would make every hash depend on the previous one for no gain.

    This is what decides whether a save is a new version: "did the content
    change" is then MEASURED rather than assumed, and pressing save three times
    on an unchanged project does not invent three revisions.
    """
    import hashlib

    # a member's own layout is arrangement, not content: moving a box inside
    # one graph of a project is no more a revision than it was at file level
    graphs = {
        gid: ({k: v for k, v in section.items() if k != LAYOUT_KEY}
              if isinstance(section, dict) else section)
        for gid, section in (doc.get(GRAPHS_KEY) or {}).items()
    }
    payload = {
        GRAPHS_KEY: graphs,
        "active_graph_id": doc.get("active_graph_id"),
    }
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(blob).hexdigest()[:12]


@dataclass
class Container:
    """One project: its graphs, its shelf, and which graph was in front.

    The shelf is kept OUT of `graphs` in memory and written back INTO it on
    save. Two reasons: a caller iterating the study's graphs should not have to
    remember to skip the shelf every time (the bug that would cause is a shelf
    rendered as a stratigraphic matrix), and "is there a shelf?" should be a
    field, not a search.
    """

    graphs: Dict[str, Graph] = field(default_factory=dict)
    shelf: Optional[Graph] = None
    #: The DOCUMENTATION member (`em_collection: "DTCCorpus"`) — acquisitions,
    #: transformations and the resources they are about. Kept out of `graphs` for
    #: exactly the reason the shelf is: a caller iterating the study's graphs must
    #: not have to remember to skip it, and the bug that would cause is a
    #: provenance forest rendered as a stratigraphic matrix. See
    #: :mod:`s3dgraphy.dtc.corpus`.
    corpus: Optional[Graph] = None
    #: The SHARED MEASURES OF TIME (E.D., 24 Oct 2026): periodizations and their
    #: horizons, nodes of the multigraph at the level of the container
    #: (`em_collection: "Periodizations"`). Kept out of `graphs` like the shelf
    #: and the corpus; None = the project has none, and nothing is written.
    #: See :mod:`s3dgraphy.periodization`.
    periodizations: Optional[Graph] = None
    active_graph_id: Optional[str] = None
    header: Dict[str, Any] = field(default_factory=dict)
    #: The ACTIVE graph's layout, for a caller that has one graph and one
    #: arrangement (``export_emjson``). Used only for the active graph, and only
    #: when ``layouts`` has no entry for it — it is never given to another graph.
    layout: Dict[str, Any] = field(default_factory=dict)
    #: One layout per graph id (``graphs.<id>.layout`` in the file). A graph with
    #: no entry has no arrangement and is laid out afresh by whoever draws it.
    layouts: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    #: P3 · which revision of the work this is (None = never versioned; the
    #: first write gives it a v1 rather than pretending it always had one)
    version: Optional[ProjectVersion] = None
    #: MICRO-T (E.D., 18 Nov 2026) · ways of LOOKING at the graphs: the named
    #: colour schemes and the one each graph uses (``presentation`` in the
    #: file, :mod:`s3dgraphy.presentation`). Not content: the digest does not
    #: see it. Empty = nothing is written.
    presentation: Dict[str, Any] = field(default_factory=dict)
    #: MICRO-U (E.D., 18 Nov 2026) · the VOCABULARIES the values use, declared
    #: like the fonts of a document (``vocabularies`` in the file,
    #: :func:`s3dgraphy.terms.declare`): recomputed from the terms on the nodes
    #: at every write; ``{"embed": True}`` asks for the copy of the terms used.
    #: Not content: the digest does not see it (the terms themselves are on the
    #: nodes, and those it sees). Nothing is written when no value has a term.
    vocabularies: Dict[str, Any] = field(default_factory=dict)
    #: MICRO-PL03 (W1) · the COMMUNITY PACKAGES the file declares
    #: (``header.profiles``), activated when it was read: a
    #: :class:`s3dgraphy.profiles.ProfileOverlay` (None = none declared), and
    #: the declared ones not installed here (``[{iri, version}]``) — the file
    #: opens all the same. Not content; the header carries the declaration.
    profiles: Any = None
    profiles_missing: List[Dict[str, Any]] = field(default_factory=list)
    #: MICRO-EXT1 (E.D., 28 Dec 2026) · WHAT WAS NOT UNDERSTOOD AND IS KEPT:
    #: the top-level keys nobody here knows, the members that could not be read
    #: (``{member id: section}``, verbatim), the vocabularies declared for values
    #: only an extension reads. :func:`build_container` writes them back.
    foreign: Dict[str, Any] = field(default_factory=dict)
    unread_members: Dict[str, Any] = field(default_factory=dict)
    vocabularies_unread: Dict[str, Any] = field(default_factory=dict)
    #: MICRO-EXT2 (E.D., 28 Dec 2026) · the ``set_aside`` entries of graphs that
    #: are not here as graphs; those of a graph stay with it
    #: (``graph.set_aside``, :mod:`s3dgraphy.aside`).
    set_aside: Dict[str, Any] = field(default_factory=dict)
    #: MICRO-COL12 (E.D., 28 Dec 2026) · the ids of the notes already taken from
    #: a GraphML, those deleted since included (``imported_notes`` in the file,
    #: :data:`s3dgraphy.notes.IMPORTED_NOTES`). A graph just imported has its
    #: own (``graph.imported_notes``); the file has one list for all.
    imported_notes: List[str] = field(default_factory=list)
    #: the count of what the reading met and does not know
    #: (:class:`s3dgraphy.foreign.Unknown`), for a panel that lists it
    unknown: Any = None

    def graph_ids(self) -> List[str]:
        return list(self.graphs.keys())

    def active(self) -> Optional[Graph]:
        if self.active_graph_id and self.active_graph_id in self.graphs:
            return self.graphs[self.active_graph_id]
        return next(iter(self.graphs.values()), None)

    def is_single(self) -> bool:
        """A container-of-one — the shape a legacy file opens as."""
        return len(self.graphs) == 1

    def layout_of(self, graph_id: Optional[str]) -> Optional[Dict[str, Any]]:
        """The layout of ONE graph, or None when it has none.

        `layouts` first; the convenience `layout` only for the active graph. A
        graph is never handed another graph's arrangement — that was the bug.
        """
        if graph_id is None:
            return None
        own = None
        if graph_id in self.layouts:
            own = self.layouts[graph_id]
        elif self.layout and graph_id == (self.active_graph_id or next(iter(self.graphs), None)):
            own = self.layout
        # MICRO-LAY1 · with the layout groups as the graph has them now
        from .layout_groups import into_layout
        return into_layout(own, self.graphs.get(graph_id))


def is_container(doc: Any) -> bool:
    """True when the document carries the `graphs` map.

    Structural, not heuristic: either the key is there with a dict in it, or the
    document is a legacy single-graph one. Nothing is guessed from content.
    """
    return isinstance(doc, dict) and isinstance(doc.get(GRAPHS_KEY), dict)


def is_shelf_member(graph_section: Any) -> bool:
    """Is this member the shelf? Read from the marker, never from the member id
    — an id is a name somebody chose, the marker is what the graph says it is."""
    data = (graph_section or {}).get("data") if isinstance(graph_section, dict) else None
    if isinstance(data, dict) and data.get("em_collection") == "ShelfGraph":
        return True
    # a Graph object rather than a section
    data = getattr(graph_section, "data", None)
    return isinstance(data, dict) and data.get("em_collection") == "ShelfGraph"


def is_periodizations_member(graph_section: Any) -> bool:
    """Is this member the periodizations (the horizons)? The MARKER, like the
    shelf and the corpus — :func:`s3dgraphy.periodization.is_periodizations`."""
    from .periodization import is_periodizations
    return is_periodizations(graph_section)


def is_dtc_corpus_member(graph_section: Any) -> bool:
    """Is this member the DTC corpus? Same rule as the shelf — the MARKER, never
    the member id. Delegated to :func:`s3dgraphy.dtc.corpus.is_dtc_corpus` so
    there is one definition of what a corpus is."""
    from .dtc.corpus import is_dtc_corpus
    return is_dtc_corpus(graph_section)


def resolve_layouts(graph_ids: List[str],
                    own: Dict[str, Dict[str, Any]],
                    file_layout: Dict[str, Any],
                    active_graph_id: Optional[str],
                    node_ids: Optional[Dict[str, Iterable[str]]] = None,
                    ) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    """Which layout each graph of a file gets, and which ones get none.

    THE reading rule, the same as ``container.ts::resolveLayouts``:

    1. a member that carries ``graphs.<id>.layout`` keeps its own;
    2. otherwise the file-level ``layout`` goes to ONE graph and to no other: in a
       file written before per-graph layouts it was the arrangement of one graph,
       and giving it to the rest was the bug. That graph is the one whose nodes
       the layout positions (``node_ids``, most positions wins) — NOT simply the
       active one: an old file kept the layout of the graph laid out LAST, which
       may be a seed that is not the active graph (San Pietro, dev.17: the seed's
       three positions went to the real graph, which then saved them as its own
       and was never laid out). Ties, a layout with no positions, or no
       ``node_ids`` → the ACTIVE graph, or the only one;
    3. the remaining graphs get nothing and are laid out afresh. They are
       returned as ``fresh`` only for an OLD file — one with a layout to give and
       no member carrying its own: there, a graph's positions may have been lost
       to another's, and that is worth saying once. In a file written with
       per-graph layouts a graph without one simply has none (never laid out),
       and saying so at every open would be noise.
    """
    layouts: Dict[str, Dict[str, Any]] = {}
    fresh: List[str] = []
    heir = active_graph_id if active_graph_id in graph_ids else (
        graph_ids[0] if graph_ids else None)
    if len(graph_ids) == 1:
        heir = graph_ids[0]
    elif file_layout and node_ids:
        placed = set((file_layout.get("positions") or {}).keys())
        counts = {gid: len(placed & set(node_ids.get(gid) or ()))
                  for gid in graph_ids if gid not in own}
        best = max(counts.values(), default=0)
        if best > 0 and counts.get(heir, 0) < best:
            heir = next(gid for gid in graph_ids if counts.get(gid, 0) == best)
    for gid in graph_ids:
        if gid in own:
            layouts[gid] = own[gid]
        elif gid == heir and file_layout:
            layouts[gid] = file_layout
        elif file_layout and not own:
            fresh.append(gid)
    return layouts, fresh


def layout_fresh_warning(fresh: List[str]) -> str:
    """The one sentence about the graphs of an old file that had no layout."""
    return (f"{len(fresh)} graph(s) of this file carry no layout of their own "
            f"(written before per-graph layouts): laid out afresh — "
            f"{', '.join(fresh)}")


def parse_container(doc: Dict[str, Any], *,
                    project_root: Optional[str] = None,
                    move_data: bool = True) -> Tuple[Container, List[str]]:
    """Read a container OR a legacy single-graph document.

    `project_root` is the project folder (the file's), handed to the load-time
    migrations that need one — the place of a 3D reading writes its .glb there.
    `move_data`: see :func:`~s3dgraphy.importer.emjson_importer.parse_emjson`.

    Returns ``(container, warnings)``. A legacy document becomes a
    container-of-one — the same object, so every caller downstream has one shape
    to handle instead of two.
    """
    from .importer.emjson_importer import EmJsonImportError, parse_emjson

    warnings: List[str] = []
    if not isinstance(doc, dict):
        raise EmJsonImportError("not an em.json document")

    header = dict(doc.get("header") or {})
    file_layout = doc.get(LAYOUT_KEY)
    file_layout = dict(file_layout) if isinstance(file_layout, dict) else {}

    from .presentation import read_presentation
    presentation, pres_warnings = read_presentation(doc)
    warnings.extend(pres_warnings)
    from .terms import read_section as read_vocabularies
    vocabularies = read_vocabularies(doc)
    profiles, profiles_missing = _activate_profiles(header, warnings)
    unknown = foreign.Unknown()
    kept = _keep_document(doc, unknown)
    kept["imported_notes"] = imported_notes(doc)

    if not is_container(doc):
        # LEGACY single-graph: read it with the reader that has always read it,
        # then wrap. No second parser, no drift between the two paths.
        graph, graph_warnings = parse_emjson(doc, project_root=project_root,
                                             unknown=unknown, move_data=move_data)
        warnings.extend(graph_warnings)
        _say_unknown(unknown, header, profiles, warnings)
        from .data_to_nodes import sentence_of
        from .reconcile import notice
        moved = sentence_of([graph])
        if moved:
            warnings.append(moved)
        warnings.extend(_say_undeclared([graph]))
        waiting = notice([graph])
        if waiting:
            warnings.append(waiting)
        apart = doc.get(aside.SET_ASIDE_KEY)
        apart = dict(apart) if isinstance(apart, dict) else {}
        said = aside.sentence(v for v in apart.values() if isinstance(v, dict))
        if said:
            warnings.append(said)
        if isinstance(apart.get(str(graph.graph_id)), dict):
            del apart[str(graph.graph_id)]
        container = Container(set_aside=copy.deepcopy(apart),
            graphs={graph.graph_id: graph},
            active_graph_id=graph.graph_id,
            header=header,
            layouts={graph.graph_id: file_layout} if file_layout else {},
            version=ProjectVersion.from_dict(doc.get(VERSION_KEY)),
            presentation=presentation,
            vocabularies=vocabularies,
            profiles=profiles,
            profiles_missing=profiles_missing,
            unknown=unknown, **kept,
        )
        return container, warnings

    container = Container(header=header,
                          version=ProjectVersion.from_dict(doc.get(VERSION_KEY)),
                          presentation=presentation, vocabularies=vocabularies,
                          profiles=profiles, profiles_missing=profiles_missing,
                          unknown=unknown, **kept)
    own_layouts: Dict[str, Dict[str, Any]] = {}
    node_ids: Dict[str, List[str]] = {}
    members = doc[GRAPHS_KEY]
    apart = doc.get(aside.SET_ASIDE_KEY)
    apart = dict(apart) if isinstance(apart, dict) else {}
    was_aside = [v for v in apart.values() if isinstance(v, dict)]
    for member_id, section in members.items():
        if not isinstance(section, dict):
            container.unread_members[member_id] = section
            unknown.sections.append(f"graphs.{member_id}")
            continue
        written, own = section, section.get(LAYOUT_KEY)
        section = {k: v for k, v in section.items() if k != LAYOUT_KEY}
        # Each member is parsed by the SAME single-graph reader, by handing it a
        # one-graph document. The alternative — a second parser for members —
        # would be a second place for the em.json semantics to live.
        member_doc = {
            "header": header or {"format": "em.json", "version": "1.0"},
            "graph": {**section, "graph_id": section.get("graph_id") or member_id},
        }
        graph_id = member_doc["graph"]["graph_id"]
        entry = aside.entry_of(doc, member_id, graph_id)
        if entry:
            member_doc[aside.SET_ASIDE_KEY] = {str(graph_id): entry}
        try:
            graph, member_warnings = parse_emjson(member_doc,
                                                  project_root=project_root,
                                                  study=doc, unknown=unknown,
                                                  move_data=move_data)
        except Exception as exc:
            # One unreadable member must not lose the rest of the project — nor
            # be lost itself at the next save (MICRO-EXT1).
            container.unread_members[member_id] = written
            warnings.append(f"container member '{member_id}' not readable: {exc}; "
                            f"kept in the file as it is")
            continue
        special = (is_shelf_member(section) or is_periodizations_member(section)
                   or is_dtc_corpus_member(section))
        taken = (container.shelf if is_shelf_member(section)
                 else container.periodizations if is_periodizations_member(section)
                 else container.corpus if special
                 else container.graphs.get(graph.graph_id))
        if taken is not None:
            # a second shelf, or a second graph with the same id, used to
            # replace the first without a word
            container.unread_members[member_id] = written
            warnings.append(f"container member '{member_id}': this file already has "
                            f"'{taken.graph_id}' in its place; not read, kept in the "
                            f"file as it is")
            continue
        warnings.extend(member_warnings)
        for i in (str(member_id), str(graph_id)):
            if isinstance(apart.get(i), dict):
                del apart[i]            # it is the graph's now
        if own is not None and (special or not isinstance(own, dict)):
            # only a study graph has an arrangement here
            graph.foreign = {**foreign.kept(graph), LAYOUT_KEY: own}
        if is_shelf_member(section):
            container.shelf = graph
        elif is_periodizations_member(section):
            # the horizons: shared by every graph, a matrix of none
            container.periodizations = graph
        elif is_dtc_corpus_member(section):
            # the DOCUMENTATION member: a forest of provenance, not a matrix.
            # Routed like the shelf so `container.graphs` stays "the study's
            # graphs" and nothing has to remember to skip it.
            container.corpus = graph
        else:
            container.graphs[graph.graph_id] = graph
            node_ids[graph.graph_id] = [
                str(n.get("id")) for n in (section.get("nodes") or [])
                if isinstance(n, dict) and n.get("id") is not None]
            if isinstance(own, dict):
                own_layouts[graph.graph_id] = dict(own)

    active = doc.get("active_graph_id")
    if isinstance(active, str) and active in container.graphs:
        container.active_graph_id = active
    else:
        if isinstance(active, str) and active:
            warnings.append(
                f"active_graph_id '{active}' is not a member of this container; "
                f"falling back to the first graph")
        container.active_graph_id = next(iter(container.graphs), None)

    container.layouts, fresh = resolve_layouts(
        list(container.graphs), own_layouts, file_layout, container.active_graph_id,
        node_ids)
    if fresh:
        warnings.append(layout_fresh_warning(fresh))
    from .layout_groups import read as read_layout_groups
    for gid, its_layout in container.layouts.items():        # MICRO-LAY1
        warnings.extend(read_layout_groups(container.graphs[gid], its_layout))

    if not container.graphs and (container.shelf is not None
                                 or container.corpus is not None):
        held = " and ".join(
            [w for w in ("a shelf" if container.shelf is not None else "",
                         "a DTC corpus" if container.corpus is not None else "")
             if w])
        warnings.append(
            f"this container holds {held} and no study graph — readable, but "
            f"there is no matrix to draw")
    container.set_aside = copy.deepcopy(apart)
    _say_unknown(unknown, header, profiles, warnings)
    from .reconcile import notice
    everyone = [*container.graphs.values(), container.shelf, container.corpus,
                container.periodizations]
    # MICRO-PYA8 · the horizons a table declares, tied to the horizons of the
    # project; and one warning for all that moved out of node.data
    from .data_to_nodes import link_horizons, sentence_of
    if move_data:
        link_horizons(container)
    moved = sentence_of(everyone)
    if moved:
        warnings.append(moved)
    warnings.extend(_say_undeclared(everyone))
    waiting = notice(everyone)
    if waiting:
        warnings.append(waiting)
    said = aside.sentence(was_aside)
    if said:
        warnings.append(said)
    return container, warnings


def _say_undeclared(graphs: List[Any]) -> List[str]:
    """MICRO-PYA1 · one warning for the file, its graphs together."""
    from .undeclared import joined, sentence, undeclared_data
    said = sentence(joined(undeclared_data(g) for g in graphs if g is not None))
    return [said] if said else []


def _keep_document(doc: Dict[str, Any], unknown: Any) -> Dict[str, Any]:
    """What the file says outside its graphs and nobody here reads, for the
    :class:`Container` to hold (MICRO-EXT1)."""
    from .presentation import PRESENTATION_KEY
    from .terms import VOCABULARIES_KEY, unread_section, used_terms
    extra = foreign.leftover(doc, foreign.DOCUMENT_KEYS)
    # a section we know in a shape we do not
    for key in (LAYOUT_KEY, VERSION_KEY, PRESENTATION_KEY, VOCABULARIES_KEY,
                aside.SET_ASIDE_KEY):
        if doc.get(key) is not None and not isinstance(doc[key], dict):
            extra[key] = doc[key]
    if doc.get(IMPORTED_NOTES) is not None and not isinstance(doc[IMPORTED_NOTES], list):
        extra[IMPORTED_NOTES] = doc[IMPORTED_NOTES]
    unknown.sections.extend(extra)
    vocabularies: Dict[str, Any] = {}
    if isinstance(doc.get(VOCABULARIES_KEY), dict):
        members = doc.get(GRAPHS_KEY)
        members = list(members.values()) if isinstance(members, dict) else [doc.get("graph")]
        vocabularies = unread_section(
            doc, used_terms([m for m in members if isinstance(m, dict)]))
        unknown.sections.extend(f"{VOCABULARIES_KEY}.{v}"
                                for v in vocabularies.get("used") or {})
    return {"foreign": extra, "vocabularies_unread": vocabularies}


def _say_unknown(unknown: Any, header: Dict[str, Any], profiles: Any,
                 warnings: List[str]) -> None:
    """The one sentence about what is not known, and the one about the relations
    the rules do not admit. The first names the packages that wrote it, so
    their own «not installed» line is not said a second time."""
    refused = unknown.refused_sentence()
    if refused:
        warnings.append(refused)
    if not unknown:
        return
    authors = unknown.authors(header.get("profiles"), profiles)
    from .profiles.problems import WARNING, Problem
    said = {Problem("profile_missing", WARNING, "",
                    {"iri": a["iri"], "version": a["version"]}).text("en")
            for a in authors if not a["installed"]}
    warnings[:] = [w for w in warnings if w not in said]
    warnings.append(unknown.sentence(authors))


def _activate_profiles(header: Dict[str, Any], warnings: List[str]):
    """MICRO-PL03 · the packages of ``header.profiles``, activated: ``(overlay,
    missing)``. A missing package is said and never refuses the file; a
    failure of the machine's folder is said and never stops the reading."""
    declared = header.get("profiles")
    if not declared:
        return None, []
    try:
        from .profiles import activate
        overlay, missing, problems = activate(declared)
    except Exception as exc:  # noqa: BLE001 — the file is read without packages
        warnings.append(f"community packages not activated: {exc}")
        return None, []
    warnings.extend(p.text("en") for p in problems)
    return overlay, missing


def _declare_profiles(header: Dict[str, Any], graphs: Dict[str, Any],
                      container: "Container") -> None:
    """MICRO-PL03 (REPORT G6) · ``header.profiles``: what the file declared,
    plus the package of every prefix its content uses. Nothing is written
    when there is none, so a file without packages stays what it was."""
    declared = header.get("profiles")
    if declared is not None and not isinstance(declared, list):
        return                        # not the form we know: left as written
    try:
        from .profiles import declare
        out = declare(graphs.values(), declared, container.profiles)
    except Exception:  # noqa: BLE001 — never lose a save to the packages' folder
        out = list(declared or []) if isinstance(declared, list) else []
    if out:
        header["profiles"] = out
    else:
        header.pop("profiles", None)


def _member_section(graph: Graph) -> Dict[str, Any]:
    """A graph as a container member: the `graph` section of the single-graph
    document, reusing the one builder there is."""
    from .exporter.emjson_exporter import build_emjson
    return build_emjson(graph)["graph"]


def build_container(container: Container) -> Dict[str, Any]:
    """Serialise a container. Always the `graphs` shape, even for one graph.

    The shelf goes back into `graphs` under its conventional id — that is where
    Heriverse looks for it, and keeping it elsewhere would make the file we write
    a dialect of the format we adopted.
    """
    from .exporter.emjson_exporter import build_emjson

    graphs: Dict[str, Any] = {}
    for graph_id, graph in container.graphs.items():
        graphs[graph_id] = _member_section(graph)
        own = container.layout_of(graph_id)
        if own:
            graphs[graph_id][LAYOUT_KEY] = own
    if container.shelf is not None:
        shelf_id = container.shelf.graph_id or SHELF_MEMBER_ID
        graphs[shelf_id] = _member_section(container.shelf)
    if container.corpus is not None:
        from .dtc.corpus import DTC_CORPUS_MEMBER_ID
        corpus_id = container.corpus.graph_id or DTC_CORPUS_MEMBER_ID
        graphs[corpus_id] = _member_section(container.corpus)
    if container.periodizations is not None and any(
            getattr(n, "node_type", None) == "periodization" or foreign.is_foreign_node(n)
            for n in container.periodizations.nodes):
        # written only when there is something to measure with: an em.json
        # without horizons stays exactly what it was
        from .periodization import PERIODIZATIONS_MEMBER_ID
        pid = container.periodizations.graph_id or PERIODIZATIONS_MEMBER_ID
        graphs[pid] = _member_section(container.periodizations)

    # The header comes from the single-graph builder, so the format/version/
    # datamodel stamps are written in exactly ONE place.
    any_graph = (container.active() or container.shelf or container.corpus
                 or Graph(graph_id="empty"))
    header = build_emjson(any_graph)["header"]
    # …and everything ELSE the caller put in the header survives the write.
    #
    # The builder owns the keys that describe the FORMAT and nothing more. What a
    # header also carries is the caller's: `visibility` (which decides whether a
    # study is served without a token — StratiGraph Server reads it for rooms, StratiGraph Catalog
    # for studies), `title`, `description`. Rebuilding the header from scratch
    # DROPPED them, so a container that said "public" came back from its own file
    # saying nothing, and the default is restricted — a study quietly
    # unpublishing itself on save. The caller's keys go in first and the format
    # stamps overwrite them, so a document loaded from an old file is rewritten
    # with the CURRENT format version rather than the one it was born with.
    if isinstance(container.header, dict) and container.header:
        merged = dict(container.header)
        if "profiles" in merged:
            header.pop("profiles", None)       # the file's declaration, not a graph's copy
        for key in ("datamodel_versions", "ontology_versions"):
            # an extension may say there which vocabulary of ITS OWN it follows
            if isinstance(merged.get(key), dict):
                header[key] = {**merged[key], **header[key]}
        merged.update(header)
        header = merged
    _declare_profiles(header, graphs, container)
    doc: Dict[str, Any] = {"header": header, GRAPHS_KEY: graphs}
    active = container.active_graph_id or next(iter(container.graphs), None)
    if active:
        doc["active_graph_id"] = active
    # the file-level copy, for whoever reads only that: the ACTIVE graph's
    active_layout = container.layout_of(active)
    if active_layout:
        doc[LAYOUT_KEY] = active_layout
    if container.version is not None:
        doc[VERSION_KEY] = container.version.as_dict()
    # MICRO-T · the presentation, when there is one: how the graphs are looked at
    from .presentation import PRESENTATION_KEY, section as presentation_section
    pres = presentation_section(container.presentation)
    if pres:
        doc[PRESENTATION_KEY] = pres
    # MICRO-U · the vocabularies the values use, like a document's fonts
    from .terms import VOCABULARIES_KEY, declare, with_unread
    vocabs = with_unread(declare(graphs.values(), container.vocabularies),
                         container.vocabularies_unread)
    if vocabs:
        doc[VOCABULARIES_KEY] = vocabs
    # MICRO-EXT2 · what cannot stand in a graph, in a section of its own
    members = list(container.graphs.items()) + [
        (g.graph_id, g) for g in (container.shelf, container.corpus, container.periodizations)
        if g is not None]
    apart = aside.section([(i, aside.held(g)) for i, g in members]
                          + list(container.set_aside.items()))
    if apart:
        doc[aside.SET_ASIDE_KEY] = apart
    # MICRO-COL12 · the notes already taken from a GraphML, one list for the file
    taken = imported_notes(container, *(g for _i, g in members))
    if taken:
        doc[IMPORTED_NOTES] = taken
    # MICRO-EXT1 · …and what was not understood goes back as it was
    foreign.put_back(graphs, container.unread_members)
    return foreign.put_back(doc, container.foreign)


def bump_version(container: Container, *, at: Optional[str] = None) -> ProjectVersion:
    """Advance the project's version IF the content changed. Returns the version.

    The digest decides. An unchanged project keeps the version it had — a save
    is not an edit, and a counter that measured how often somebody pressed ⌘S
    would tell you nothing about the work.

    A change records `was_revision_of` pointing at the digest it grew out of:
    that chain is `prov:wasRevisionOf` in the RDF projection, and it is the
    thread a citation follows backwards.
    """
    doc = build_container(container)
    digest = content_digest(doc)
    current = container.version
    if current is not None and current.id == digest:
        return current
    stamp = at
    if stamp is None:
        from .editorial import now_iso
        stamp = now_iso()
    container.version = ProjectVersion(
        number=(current.number + 1) if current is not None else 1,
        id=digest,
        was_revision_of=(current.id or None) if current is not None else None,
        modified_at=stamp,
        foreign=dict(current.foreign) if current is not None else {},
    )
    return container.version


def pin_version(container: Container, *, at: Optional[str] = None) -> Dict[str, Any]:
    """Freeze the project as it stands — the snapshot a citation can point at.

    Returns ``{"id", "pinned_at", "version", "document"}`` where `document` is a
    complete, self-contained container document. Immutable by construction
    rather than by promise: it is a serialised copy, so later edits to the live
    container cannot reach into it.

    The id is the CONTENT digest, so two pins of the same content are the same
    pin — pinning twice by accident does not create two citable things that
    claim to be different.

    DECLARED LIMIT: this is the snapshot, not the identifier. Minting a DOI/PID
    belongs to the Catalog; what this guarantees is that there is something
    stable for it to mint *for*.
    """
    version = bump_version(container, at=at)
    doc = build_container(container)
    stamp = at
    if stamp is None:
        from .editorial import now_iso
        stamp = now_iso()
    return {
        "id": version.id,
        "pinned_at": stamp,
        "version": version.as_dict(),
        "document": json.loads(json.dumps(doc, ensure_ascii=False)),
    }


def load_container_file(path: str) -> Tuple[Container, List[str]]:
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    return parse_container(doc, project_root=os.path.dirname(os.path.abspath(path)))


def save_container_file(container: Container, path: str, *,
                        bump: bool = True) -> str:
    """Write the project. P3 · a save that CHANGES THE CONTENT is a new version.

    `bump=False` writes without touching the version — for the callers that are
    exporting a copy rather than saving the work (a snapshot, a conversion),
    where advancing the project's revision would be a lie about what happened.
    """
    if bump:
        bump_version(container)
    doc = build_container(container)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")
    return str(target)


def container_of(graph: Graph, *, shelf: Optional[Graph] = None) -> Container:
    """Wrap one graph as a container-of-one — the everyday case."""
    return Container(graphs={graph.graph_id: graph},
                     shelf=shelf,
                     active_graph_id=graph.graph_id)


# ── integrate later ─────────────────────────────────────────────────────────

# ── P3 · the dated merge and its record ──────────────────────────────────────

#: Which reason decided a contested node.
#:
#: ``newer``      — the stamps differ and the more recent version won.
#: ``tie``        — the two stamps are the same instant; a stable tie-break
#:                  decided (see `_pick_winner`), and the flag says so.
#: ``unstamped``  — at least one side carries no editorial stamp, so the DATE
#:                  DID NOT DECIDE. The incoming version is kept (the previous
#:                  behaviour), and this reason exists so nobody reads that as a
#:                  judgement: an absent stamp is unknown, not older.
CONFLICT_REASONS = ("newer", "tie", "unstamped")


@dataclass
class Conflict:
    """One node two people edited — with who won, who lost, and why.

    The whole point of P3. `merged_nodes` could already tell you *how many*
    nodes were touched twice; this says WHICH, and names the two hands, so the
    sentence a person reads is "B (11:30) overwrote A (10:00) on node X" instead
    of "3 nodes merged".
    """

    node_id: str
    reason: str
    winner: Dict[str, Any] = field(default_factory=dict)   # {"by":…, "at":…, "side":…}
    loser: Dict[str, Any] = field(default_factory=dict)
    #: which fields actually diverged (`name`, `description`, `data.value`, …) —
    #: not a diff, a pointer to where to look
    field_hint: List[str] = field(default_factory=list)
    #: the losing version, verbatim, so upstream can offer "keep A's version"
    #: without having to have kept the other file open
    loser_payload: Optional[Dict[str, Any]] = None
    #: P4.1 · WHICH field this outcome is about. A node two people edited in
    #: different places now yields one entry per contested field instead of one
    #: verdict on the whole node — the difference between "your description was
    #: overwritten" and "your node was overwritten".
    field: Optional[str] = None
    #: the value that lost, for that field
    loser_value: Any = None

    def as_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "node_id": self.node_id,
            "reason": self.reason,
            "winner": dict(self.winner),
            "loser": dict(self.loser),
        }
        if self.field:
            out["field"] = self.field
            out["loser_value"] = self.loser_value
        if self.field_hint:
            out["field_hint"] = list(self.field_hint)
        if self.loser_payload is not None:
            out["loser_payload"] = self.loser_payload
        return out


@dataclass
class MergeReport:
    """What a merge did, in the terms somebody would want to check.

    Not a boolean: after taking in a colleague's file you want to know which
    graphs arrived, which were already yours, and how many nodes were the SAME
    node seen twice. A merge that only says "ok" is a merge you cannot audit.

    P3 · `merged_nodes` stays the COUNT of same-UUID encounters; `conflicts` is
    the list of the ones where the two versions actually diverged.
    """

    added_graphs: List[str] = field(default_factory=list)
    merged_graphs: List[str] = field(default_factory=list)
    merged_nodes: int = 0
    added_nodes: int = 0
    added_edges: int = 0
    shelf_added: int = 0
    shelf_merged: int = 0
    #: the DOCUMENTATION member (`DTCCorpus`): how many nodes arrived, and how
    #: many were the same node seen twice. Counted separately from the graphs
    #: because a merge that brought a colleague's provenance and one that only
    #: brought their units are different events to a reader.
    corpus_added: int = 0
    corpus_merged: int = 0
    conflicts: List[Conflict] = field(default_factory=list)
    #: P4.1 · presence outcomes: how many nodes/edges came out DELETED, and how
    #: many a later edit brought back. A resurrection is deliberate and must be
    #: visible — that is the whole reason tombstones exist.
    removed_nodes: int = 0
    resurrected_nodes: int = 0
    removed_edges: int = 0
    warnings: List[str] = field(default_factory=list)
    #: MICRO-PT78 · the persons of the incoming project merged into an author
    #: by ORCID (person_identity.merge_on_import): [{graph, entity,
    #: entity_name, author, author_name, orcid}]
    persons_merged: List[Dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {
            "added_graphs": list(self.added_graphs),
            "merged_graphs": list(self.merged_graphs),
            "merged_nodes": self.merged_nodes,
            "added_nodes": self.added_nodes,
            "added_edges": self.added_edges,
            "shelf_added": self.shelf_added,
            "shelf_merged": self.shelf_merged,
            "conflicts": [c.as_dict() for c in self.conflicts],
            "removed_nodes": self.removed_nodes,
            "resurrected_nodes": self.resurrected_nodes,
            "removed_edges": self.removed_edges,
            "warnings": list(self.warnings),
            "persons_merged": [dict(m) for m in self.persons_merged],
        }


def _node_snapshot(node: Any) -> Dict[str, Any]:
    """The node as the em.json exporter writes it — one serializer, not two."""
    from .exporter.emjson_exporter import _node_payload
    return _node_payload(node)


def _content_of(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """The snapshot WITHOUT the editorial stamps.

    Two versions that differ only in when they were saved are not a conflict:
    nobody's work is at stake, and reporting one would train people to ignore
    the list. So divergence is judged on content, and the stamps are only how
    the winner is chosen.
    """
    from .editorial import FIELDS as EDITORIAL_FIELDS

    out = {k: v for k, v in snapshot.items() if k != "data"}
    data = snapshot.get("data")
    if isinstance(data, dict):
        stripped = {k: v for k, v in data.items() if k not in EDITORIAL_FIELDS}
        if stripped:
            out["data"] = stripped
    return out


def _diverging_fields(a: Dict[str, Any], b: Dict[str, Any]) -> List[str]:
    """Where the two versions differ, named for a human ("data.value")."""
    hints: List[str] = []
    for key in sorted(set(a) | set(b)):
        if key == "data":
            continue
        if a.get(key) != b.get(key):
            hints.append(key)
    da = a.get("data") if isinstance(a.get("data"), dict) else {}
    db = b.get("data") if isinstance(b.get("data"), dict) else {}
    for key in sorted(set(da) | set(db)):
        if da.get(key) != db.get(key):
            hints.append(f"data.{key}")
    return hints


def _stamp_of(node: Any) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """``(instant, by, which)`` — the editorial stamp that dates a node.

    `modified_at` when there is one, else `created_at`: the last hand is what a
    merge is comparing, and a node nobody has edited since creation is dated by
    its creation. `which` says which of the two answered, because a report that
    compares a modification against a creation should be able to say so.
    """
    data = getattr(node, "data", None)
    if not isinstance(data, dict):
        return None, None, None
    if data.get("modified_at"):
        return str(data["modified_at"]), data.get("modified_by"), "modified_at"
    if data.get("created_at"):
        return str(data["created_at"]), data.get("created_by"), "created_at"
    return None, None, None


def _instant(text: Optional[str]):
    """An ISO-8601 stamp as a comparable, timezone-aware datetime, or None.

    Naive stamps are read as UTC rather than refused: they are the ordinary
    output of a tool that did not think about zones, and treating them as
    unstamped would throw away real ordering information.
    """
    if not text:
        return None
    from datetime import datetime, timezone
    try:
        parsed = datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _pick_winner(mine: Any, theirs: Any) -> Tuple[str, str]:
    """Which version of a contested node survives, and why.

    Returns ``(side, reason)`` where side is ``"mine"`` or ``"theirs"``.

    By DATE, not by arrival — that is what makes the outcome the same whichever
    file you open first. When the two instants are identical the date cannot
    decide, so a stable tie-break does: the smaller editor iD wins, and failing
    that the smaller serialisation. It is arbitrary, and it is *declared*
    arbitrary by `reason="tie"` — what it must not be is random, or dependent on
    merge order, because then two people merging the same two files would end up
    with different projects and no way to tell.
    """
    mine_at, mine_by, _ = _stamp_of(mine)
    theirs_at, theirs_by, _ = _stamp_of(theirs)
    a, b = _instant(mine_at), _instant(theirs_at)
    if a is None or b is None:
        # the date did not decide: keep the historical behaviour (incoming wins)
        # and say that it was not a judgement
        return "theirs", "unstamped"
    if a > b:
        return "mine", "newer"
    if b > a:
        return "theirs", "newer"
    key_mine = str(mine_by or "")
    key_theirs = str(theirs_by or "")
    if key_mine != key_theirs:
        return ("mine", "tie") if key_mine < key_theirs else ("theirs", "tie")
    dump_mine = json.dumps(_node_snapshot(mine), sort_keys=True, ensure_ascii=False)
    dump_theirs = json.dumps(_node_snapshot(theirs), sort_keys=True, ensure_ascii=False)
    return ("mine", "tie") if dump_mine <= dump_theirs else ("theirs", "tie")


def _write_payload(target: Graph, node_id: str, payload: Dict[str, Any],
                   report: MergeReport) -> None:
    """Put a merged payload back into the graph as a node.

    Re-instantiated from the payload with the em.json importer's own constructor
    dispatch, rather than assigning field by field: the payload IS the em.json
    shape, so rebuilding from it guarantees the object and the file agree. A
    class that refuses the payload keeps the old object and says so — losing a
    node because a constructor was fussy would be worse than a stale field.
    """
    from .importer.emjson_importer import _instantiate

    warnings: List[str] = []
    node = _instantiate(payload.get("node_type"), payload, warnings)
    report.warnings.extend(warnings)
    if node is None:
        report.warnings.append(
            f"node '{node_id}': merged payload could not be rebuilt; kept the "
            f"previous version")
        return
    target.add_node(node, overwrite=True)


def _merge_graph_into(target: Graph, incoming: Graph, report: MergeReport) -> None:
    """Fold `incoming` into `target`, keyed by UUID — a CRDT merge (P4.1).

    A node id IS the identity (that is what the UUID ids were for; ADR-002 §6
    says offline merges were the reason). So a node already present is the same
    node, and the two versions are merged by the algebra in
    :mod:`s3dgraphy.crdt`: **OR-Set** for presence (tombstones included) and
    **LWW-per-field** for content, with the editorial stamps as clocks.

    What P3 could not do and this does: two people who edited DIFFERENT fields of
    the same node now keep **both** edits. Only a field they both wrote is a
    decision, and then it is reported per field — which is why
    `report.conflicts` is now a list of field outcomes rather than of whole
    nodes.

    The winner keeps ITS OWN stamps: never re-stamped with the session running
    the merge (AUDIT1's rule for work that arrives from elsewhere).

    Edges are identified by their (source, type, target) triple — the only
    definition of "the same edge" that survives two people minting ids
    independently — and carry their own tombstones.
    """
    names = (graph_name(target), graph_name(incoming))
    existing_nodes = {n.node_id for n in target.nodes}
    for node in list(incoming.nodes):
        if node.node_id in existing_nodes:
            report.merged_nodes += 1
            mine = target.find_node_by_id(node.node_id)
            snap_mine = _node_snapshot(mine) if mine is not None else {}
            snap_theirs = _node_snapshot(node)
            outcome = crdt.merge_payloads(snap_mine, snap_theirs)
            if crdt.canonical(outcome.payload) != crdt.canonical(snap_mine):
                _write_payload(target, node.node_id, outcome.payload, report)
            for field_outcome in outcome.fields:
                report.conflicts.append(Conflict(
                    node_id=field_outcome.node_id,
                    reason=field_outcome.reason,
                    winner=dict(field_outcome.winner),
                    loser=dict(field_outcome.loser),
                    field_hint=[field_outcome.field],
                    loser_payload=(snap_theirs
                                   if field_outcome.winner.get("side") == "mine"
                                   else snap_mine),
                    field=field_outcome.field,
                    loser_value=field_outcome.loser_value,
                ))
            if outcome.removed:
                report.removed_nodes += 1
            if outcome.resurrected:
                report.resurrected_nodes += 1
        else:
            target.add_node(node)
            existing_nodes.add(node.node_id)
            report.added_nodes += 1

    def relation(e):
        return (e.edge_source, foreign.relation_of(e), e.edge_target)

    existing_edges = {relation(e): e for e in target.edges}
    generic = {(e.edge_source, e.edge_target): e for e in target.edges
               if e.edge_type == "generic_connection"}
    existing_edge_ids = {getattr(e, "edge_id", None) for e in target.edges}
    for edge in list(incoming.edges):
        key = relation(edge)
        if key not in existing_edges and edge.edge_type == "generic_connection":
            # the same edge saved before the type asked was remembered: one of
            # the two copies says only «generic», under the same id
            twin = generic.get((edge.edge_source, edge.edge_target))
            if (twin is not None and twin.edge_id == edge.edge_id
                    and "generic_connection" in (key[1], relation(twin)[1])):
                if key[1] != "generic_connection":
                    twin.attributes[REQUESTED_EDGE_TYPE] = key[1]
                existing_edges[key] = twin
        if key in existing_edges:
            # P4.1 · the same relation on both sides: the tombstones decide, so a
            # deletion is not undone by the mere presence of the edge elsewhere
            _merge_edge_tombstones(existing_edges[key], edge, report)
            _fold_foreign(existing_edges[key], edge)
            continue
        edge_id = getattr(edge, "edge_id", None)
        # two independent authors can mint the same edge id for different edges;
        # keep the relation and give it a free id rather than dropping it
        while edge_id in existing_edge_ids:
            edge_id = f"{edge_id}_merged"
        try:
            target.add_edge(edge_id, edge.edge_source, edge.edge_target, edge.edge_type,
                            keep_unknown=True)
        except ValueError as exc:
            report.warnings.append(f"edge {key} not merged: {exc}")
            continue
        new_edge = next((e for e in target.edges
                         if getattr(e, "edge_id", None) == edge_id), None)
        if new_edge is not None:
            incoming_attrs = getattr(edge, "attributes", None)
            if isinstance(incoming_attrs, dict) and incoming_attrs:
                attrs = getattr(new_edge, "attributes", None)
                if isinstance(attrs, dict):
                    attrs.update(incoming_attrs)
            _fold_foreign(new_edge, edge)
        existing_edges[key] = new_edge if new_edge is not None else edge
        existing_edge_ids.add(edge_id)
        report.added_edges += 1
    # MICRO-GN1: a name written on the graph node has been settled with the
    # nodes; without one the header of ours stays, and the other is said
    if names[1] and not names[0] and not graph_name(target):
        target.name = names[1]
    elif all(names) and names[0] != names[1] and written_name(target) is None:
        report.warnings.append(
            f"graph {target.graph_id!r}: the two copies call it «{names[0]}» and «{names[1]}», "
            f"and neither name says when it was given; kept «{graph_name(target)}»")
    _fold_foreign(target, incoming)
    aside.fold_graphs(target, incoming)
    from .layout_groups import fold as fold_layout_groups
    fold_layout_groups(target, incoming)
    taken = imported_notes(target, incoming)
    if taken:
        target.imported_notes = taken


def _fold_foreign(mine: Any, theirs: Any) -> None:
    """The unknown keys of the other copy join ours (MICRO-EXT1)."""
    if foreign.kept(theirs):
        extra = dict(foreign.kept(mine))
        foreign.fold(extra, foreign.kept(theirs))
        mine.foreign = extra


def _merge_edge_tombstones(mine: Any, theirs: Any, report: MergeReport) -> None:
    """Resolve the presence of ONE relation both sides know about."""
    mine_attrs = getattr(mine, "attributes", None)
    if not isinstance(mine_attrs, dict):
        return
    theirs_attrs = getattr(theirs, "attributes", None) or {}
    a = crdt.Clock.from_dict(mine_attrs.get(crdt.REMOVED_KEY))
    b = crdt.Clock.from_dict(theirs_attrs.get(crdt.REMOVED_KEY)
                             if isinstance(theirs_attrs, dict) else None)
    if not a.stamped and not b.stamped:
        return
    mark = crdt.newer(a, b)
    mine_attrs[crdt.REMOVED_KEY] = mark.as_dict()
    report.removed_edges += 1


def merge_graph_into(target: Graph, incoming: Graph,
                     report: Optional[MergeReport] = None) -> MergeReport:
    """La porta pubblica su :func:`_merge_graph_into` — un grafo dentro un altro.

    Aggiunta quando il timbro (`s3dgraphy.stamp`) ha avuto bisogno di piegare un
    frammento dentro un grafo: un timbro riassorbito **è** un merge per UUID, e
    scriverne un secondo nel modulo del timbro avrebbe voluto dire due algoritmi
    per «lo stesso nodo visto due volte» — che è la malattia che i tombstone e
    l'algebra CRDT sono costati per curare una volta sola.

    Non cambia niente di come il merge funziona: è lo stesso corpo, con un nome
    che si può chiamare da fuori e un `report` che si può omettere quando chi
    chiama ne vuole uno nuovo.
    """
    outcome = report if report is not None else MergeReport()
    _merge_graph_into(target, incoming, outcome)
    return outcome


def merge_into_container(container: Container, other: Container) -> MergeReport:
    """Take in another project's graphs — the offline "integrate later".

    ADDITIVE by design: a graph you do not have is added whole; a graph you both
    have is merged by UUID. The shelf merges into the project shelf the same way,
    so two people who collected the same photograph end up with one entry.

    P3 · contested nodes are resolved by DATE (the more recent editorial stamp
    wins) and every one of them is listed in `report.conflicts` with who
    overwrote whom. Declared limit: the unit is the NODE, not the field — two
    people who edited different parts of the same node do not get both edits,
    they get the newer node and a conflict entry naming the other. Field-level
    fusion needs a common ancestor and is P4.
    """
    report = MergeReport()
    from .person_identity import merge_on_import
    for graph_id, incoming in other.graphs.items():
        if graph_id in container.graphs:
            host = container.graphs[graph_id]
            before = {n.node_id for n in host.nodes}
            _merge_graph_into(host, incoming, report)
            report.merged_graphs.append(graph_id)
            # MICRO-PT78 · a person that arrived with the other project and
            # carries the ORCID of an author of this graph becomes that author
            fused = merge_on_import(host, [n.node_id for n in host.nodes
                                           if n.node_id not in before])
            report.persons_merged.extend(
                {"graph": graph_id, **{k: m[k] for k in ("entity", "entity_name", "author",
                                                         "author_name", "orcid")}}
                for m in fused["merged"])
            report.warnings.extend(fused["ambiguous_lines"])
        else:
            container.graphs[graph_id] = incoming
            # …with its own arrangement: a graph that arrives whole arrives laid out
            theirs = other.layout_of(graph_id)
            if theirs:
                container.layouts[graph_id] = theirs
            report.added_graphs.append(graph_id)
            report.added_nodes += len(list(incoming.nodes))
            report.added_edges += len(list(incoming.edges))
            # MICRO-PT78 · a graph that arrives whole: its persons with the
            # ORCID of one of its authors (the rule, at the import of an em.json)
            fused = merge_on_import(incoming, [n.node_id for n in incoming.nodes])
            report.persons_merged.extend(
                {"graph": graph_id, **{k: m[k] for k in ("entity", "entity_name", "author",
                                                         "author_name", "orcid")}}
                for m in fused["merged"])
            report.warnings.extend(fused["ambiguous_lines"])

    if other.shelf is not None:
        if container.shelf is None:
            container.shelf = other.shelf
            report.shelf_added = len(list(other.shelf.nodes))
        else:
            before = len(list(container.shelf.nodes))
            shelf_report = MergeReport()
            _merge_graph_into(container.shelf, other.shelf, shelf_report)
            report.shelf_added = len(list(container.shelf.nodes)) - before
            report.shelf_merged = shelf_report.merged_nodes
            # a shelf entry two people described differently is contested like
            # any other node — the list is one list, or half the conflicts are
            # invisible for no reason a user could guess
            report.conflicts.extend(shelf_report.conflicts)
            report.warnings.extend(shelf_report.warnings)

    # …and the DOCUMENTATION, which used to be dropped on the floor: a colleague
    # whose file carried a DTC corpus had it silently discarded, so the
    # provenance of the very assets their graphs referred to did not arrive.
    # Same additive per-UUID merge as a graph — one photograph documented by two
    # people is one entry.
    if other.corpus is not None:
        if container.corpus is None:
            container.corpus = other.corpus
            report.corpus_added = len(list(other.corpus.nodes))
        else:
            before = len(list(container.corpus.nodes))
            corpus_report = MergeReport()
            _merge_graph_into(container.corpus, other.corpus, corpus_report)
            report.corpus_added = len(list(container.corpus.nodes)) - before
            report.corpus_merged = corpus_report.merged_nodes
            report.conflicts.extend(corpus_report.conflicts)
            report.warnings.extend(corpus_report.warnings)

    # …and the HORIZONS (24 Oct 2026): the same additive per-UUID merge — two
    # people's periodizations become the project's set of periodizations.
    if other.periodizations is not None:
        if container.periodizations is None:
            container.periodizations = other.periodizations
        else:
            per_report = MergeReport()
            _merge_graph_into(container.periodizations, other.periodizations,
                              per_report)
            report.conflicts.extend(per_report.conflicts)
            report.warnings.extend(per_report.warnings)

    _merge_unread(container, other, report)

    if container.active_graph_id not in container.graphs:
        container.active_graph_id = next(iter(container.graphs), None)
    # P3 · integrating somebody else's graphs makes a new version of the
    # project. The digest still decides: a merge that changed nothing (you
    # already had it all) is not a revision, and would only make the number
    # lie about how much has happened.
    bump_version(container)
    return report


def _merge_unread(container: Container, other: Container, report: MergeReport) -> None:
    """What the other file declared or carried and nobody here knows comes with
    its graphs (MICRO-EXT1): the packages it declares, its unknown sections, the
    vocabularies of its extensions, the members that could not be read."""
    theirs = other.header.get("profiles") if isinstance(other.header, dict) else None
    mine = container.header.get("profiles")
    if isinstance(theirs, list) and (mine is None or isinstance(mine, list)):
        out = list(mine or [])
        out.extend(e for e in theirs if e not in out)
        if out:
            container.header["profiles"] = out
    foreign.fold(container.foreign, other.foreign)
    container.set_aside = aside.section([*container.set_aside.items(),
                                         *other.set_aside.items()])
    container.imported_notes = imported_notes(container, other)
    from .terms import with_unread
    container.vocabularies_unread = with_unread(container.vocabularies_unread,
                                                other.vocabularies_unread)
    for member_id, section in other.unread_members.items():
        if member_id not in container.unread_members and member_id not in container.graphs:
            container.unread_members[member_id] = section
        elif container.unread_members.get(member_id) != section:
            report.warnings.append(f"container member '{member_id}' of the other file could "
                                   f"not be read and its place is taken here: not brought in")


def apart_from_graphs(loaded: Container, before: Optional[Container] = None) -> Container:
    """What a file holds beside its study graphs and its shelf, as a container
    without them: whoever keeps the graphs elsewhere (the multigraph manager)
    puts them back with ``dataclasses.replace(apart, graphs=…, shelf=…)``.

    ``before`` — the same, of what was already open: a file ADDED to it brings
    its own, and neither loses anything. The loaded container is not touched."""
    import dataclasses
    apart = dataclasses.replace(
        loaded, graphs={}, shelf=None, header=copy.deepcopy(dict(loaded.header or {})),
        layouts=dict(loaded.layouts), foreign=copy.deepcopy(loaded.foreign),
        unread_members=dict(loaded.unread_members),
        set_aside=copy.deepcopy(loaded.set_aside),
        imported_notes=list(loaded.imported_notes),
        vocabularies_unread=copy.deepcopy(loaded.vocabularies_unread))
    if before is None:
        return apart
    _merge_unread(apart, before, MergeReport())
    apart.layouts = {**before.layouts, **apart.layouts}
    for name in ("corpus", "periodizations"):
        mine, theirs = getattr(apart, name), getattr(before, name)
        if mine is None:
            setattr(apart, name, theirs)
        elif theirs is not None and theirs is not mine:
            joined = copy.deepcopy(mine)
            _merge_graph_into(joined, theirs, MergeReport())
            setattr(apart, name, joined)
    return apart


#: the id of the graph :func:`merge_graphs` returns
MERGED_GRAPH_ID = "merged"


def merge_graphs(container: Container,
                 graph_ids: Optional[Iterable[str]] = None
                 ) -> Tuple[Graph, Dict[str, Any]]:
    """One graph for the overall view of several graphs of ``container`` —
    the site whole again, after :meth:`GraphProjector.populate_container`
    made one graph per saggio (s3Dgraphy#36).

    Each saggio is a study of its own (E.D., 12 Oct 2026): its graph carries
    a copy of the paradata it shares with the others (documents, authors,
    epochs, places), with the SAME id. Summing the graphs counts those twice;
    this does not:

    * **nodes** united by id — the identity of a node shared between graphs
      is its id, never its label (two documents named «D.01» in two studies
      may be two documents, and stay two);
    * **edges** deduplicated by ``(source, type, target)``, the definition of
      «the same relation» :func:`_merge_graph_into` uses;
    * **links** (:mod:`s3dgraphy.links`) between two merged graphs become
      ordinary edges, with the link's id, type and attributes; a link whose
      other end is not among them stays out, and the report names it.

    The first graph (in ``graph_ids`` order, else the container's) gives the
    version of a node; when another graph has the same id with different
    content (the editorial stamps aside, as in a merge), the report says so
    — node, graphs, which one was kept, which fields diverge. It does not
    choose in silence. The same for an edge whose attributes differ.

    Reads only: the container, its graphs and their links are not touched
    (the merged graph holds copies), and nothing is written to file.

    Returns ``(graph, report)``; ``report`` is a dict: ``graphs``,
    ``nodes_in`` / ``nodes`` / ``nodes_merged`` (rows read, nodes kept, copies
    folded), the same three for ``edges``, ``links_resolved``,
    ``links_unresolved`` (one sentence each), ``conflicts`` (nodes),
    ``edge_conflicts``, ``warnings``.
    """
    from .links import links_of_graph

    ids = list(graph_ids) if graph_ids is not None else container.graph_ids()
    unknown = [gid for gid in ids if gid not in container.graphs]
    if unknown:
        raise ValueError(f"no graph {', '.join(map(repr, unknown))} in this container")

    merged = Graph(MERGED_GRAPH_ID, name="merged view")
    # the graph nodes it holds are of the graphs it comes from: none names it
    merged.name_is_its_own = True
    auto_geo = [n.node_id for n in merged.nodes]
    report: Dict[str, Any] = {
        "graphs": list(ids), "nodes_in": 0, "nodes": 0, "nodes_merged": 0,
        "edges_in": 0, "edges": 0, "edges_merged": 0,
        "links_resolved": 0, "links_unresolved": [],
        "conflicts": [], "edge_conflicts": [], "warnings": []}

    nodes: Dict[str, Any] = {}
    origin: Dict[str, str] = {}
    content: Dict[str, Dict[str, Any]] = {}
    contested: Dict[str, Dict[str, Any]] = {}
    for gid in ids:
        for node in container.graphs[gid].nodes:
            report["nodes_in"] += 1
            snap = _content_of(_node_snapshot(node))
            if node.node_id not in nodes:
                nodes[node.node_id] = copy.deepcopy(node)
                origin[node.node_id] = gid
                content[node.node_id] = snap
                continue
            report["nodes_merged"] += 1
            if snap == content[node.node_id]:
                continue
            entry = contested.get(node.node_id)
            if entry is None:
                entry = contested[node.node_id] = {
                    "node_id": node.node_id, "name": getattr(node, "name", None),
                    "kept_from": origin[node.node_id],
                    "graphs": [origin[node.node_id]], "fields": []}
                report["conflicts"].append(entry)
            entry["graphs"].append(gid)
            for name in _diverging_fields(content[node.node_id], snap):
                if name not in entry["fields"]:
                    entry["fields"].append(name)

    edges: Dict[Tuple[str, str, str], Any] = {}
    edge_origin: Dict[Tuple[str, str, str], str] = {}
    edge_ids = set()

    def take(edge, gid: str) -> None:
        key = (edge.edge_source, foreign.relation_of(edge), edge.edge_target)
        attrs = getattr(edge, "attributes", None) or {}
        if key in edges:
            report["edges_merged"] += 1
            if attrs != (getattr(edges[key], "attributes", None) or {}):
                report["edge_conflicts"].append({
                    "edge": list(key), "edge_id": edges[key].edge_id,
                    "kept_from": edge_origin[key], "other": gid})
            return
        edge_id = edge.edge_id
        # two graphs may have minted the same id for two relations
        while edge_id in edge_ids:
            edge_id = f"{edge_id}_merged"
        kept = copy.deepcopy(edge)
        kept.edge_id = edge_id
        edges[key], edge_origin[key] = kept, gid
        edge_ids.add(edge_id)

    for gid in ids:
        for edge in container.graphs[gid].edges:
            report["edges_in"] += 1
            take(edge, gid)

    from .edges import Edge
    chosen = set(ids)
    for gid in ids:
        for link in links_of_graph(container.graphs[gid]):
            target = link["target"]
            where = f"link '{link['id']}' of the graph '{gid}'"
            if target["graph_id"] not in chosen:
                report["links_unresolved"].append(
                    f"{where}: the graph '{target['graph_id']}' is not merged")
                continue
            if link["source"] not in nodes or target["node_id"] not in nodes:
                missing = (link["source"] if link["source"] not in nodes
                           else target["node_id"])
                report["links_unresolved"].append(f"{where}: no node '{missing}'")
                continue
            try:
                edge = Edge(link["id"], link["source"], target["node_id"],
                            link["edge_type"], as_written=True)
            except ValueError as exc:
                report["links_unresolved"].append(f"{where}: {exc}")
                continue
            edge.attributes = dict(link.get("attributes") or {})
            report["edges_in"] += 1
            report["links_resolved"] += 1
            take(edge, gid)

    # Graph() makes a geo position of its own; the members bring theirs
    if any(getattr(n, "node_type", None) == "geo_position" for n in nodes.values()):
        for node_id in auto_geo:
            if node_id not in nodes:
                merged.remove_node(node_id)
    merged.nodes = list(merged.nodes) + [n for i, n in nodes.items()
                                         if merged.find_node_by_id(i) is None]
    merged.edges = list(edges.values())
    report["nodes"] = len(nodes)
    report["edges"] = len(edges)
    return merged, report
