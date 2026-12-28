"""One person, one node (MICRO-PT71 point 5, written by MICRO-PT73, E.D. 18–19 Dec 2026).

«Autore» is the EM role of a CIDOC actor. A person read from a record (the
builder, the owner, the keeper: PT65/PT66) is a CIDOC entity ``crm:E21_Person``
or ``crm:E39_Actor``; the same person may already be in the graph as an
:class:`~s3dgraphy.nodes.author_node.AuthorNode`. The rule:

(a) **automatic only with an identical persistent identifier.** An entity that
    carries the same iD as ONE human author becomes that author: its edges are
    reattached to the author (each judged again with the type it asked, see
    :data:`s3dgraphy.graph.REQUESTED_EDGE_TYPE`), the entity leaves, no
    duplicate is left. :func:`identify_by_persistent_id`.
(b) **with the name only, never automatic.** :func:`same_person_candidates`
    lists the pairs with the reason; a person decides, and the confirmation
    (:func:`confirm_same_person`) is an act recorded with who and when. Without
    it, the two nodes stay two.

Where an iD is, without a new field in ``data`` (the rule of the MICRO): on an
author, ``data.orcid`` (the field AuthorNode declares, mapped to
``crm:P48_has_preferred_identifier``); on any person node, a CIDOC entity
``crm:E42_Identifier`` reached by ``crm:P48_has_preferred_identifier`` or
``crm:P1_is_identified_by``, whose name is the iD (an ORCID, a VIAF, an ISNI,
a Wikidata item, in any of the forms people paste). The scheme is read from the
form; a bare sixteen-character ``0000-0000-0000-000X`` is an ORCID.

Who and when of the confirmation: the editorial stamp of the author node
(``data.modified_by`` / ``modified_at``, em:modifiedBy — the mechanism the
datamodel already has for the hand of a change). It is the last hand, so a
later edit overwrites it; in a room the operation stays in the room's register
(who, when). E.D., 19 Dec 2026 (MICRO-PT78, question 1 of PT73): the stamp and
the register are the form of the act — no durable term of its own.

At import (MICRO-PT78): :func:`merge_on_import` is rule (a) where the
importers end — ``mappings.authoring.apply_mapping`` (the mapper, every
format), ``PyArchInitImporter.parse`` and ``container.merge_into_container``
(an em.json brought into a project) — with an identical ORCID only, for the
nodes the import made only, one line of the report per merge.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

#: the classes of a CIDOC entity that may be a person (exactly these: an E74
#: Group is an actor and not a person)
PERSON_CLASSES = ("crm:E21_Person", "crm:E39_Actor")
#: the relations that reach an identifier
ID_RELATIONS = ("crm:P48_has_preferred_identifier", "crm:P1_is_identified_by")
ID_CLASS = "crm:E42_Identifier"

_PATTERNS = (
    ("orcid", re.compile(r"orcid(?:\.org/|:)\s*([0-9]{4}-?[0-9]{4}-?[0-9]{4}-?[0-9]{3}[0-9Xx])", re.I)),
    ("isni", re.compile(r"isni(?:\.org/isni/|:)\s*([0-9 -]{15,22}[0-9Xx])", re.I)),
    ("viaf", re.compile(r"viaf(?:\.org/viaf/|:)\s*([0-9]+)", re.I)),
    ("wikidata", re.compile(r"(?:wikidata\.org/(?:wiki|entity)/|wd:|wikidata:)\s*(Q[0-9]+)", re.I)),
    ("orcid", re.compile(r"^\s*([0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9Xx])\s*$")),
)


def normalize_identifier(text: Any) -> Optional[str]:
    """``"<scheme>:<value>"`` for an iD in any of the forms people paste, or
    None. Schemes: orcid, isni, viaf, wikidata."""
    if not text:
        return None
    s = str(text).strip()
    for scheme, rx in _PATTERNS:
        m = rx.search(s)
        if not m:
            continue
        v = m.group(1)
        if scheme in ("orcid", "isni"):
            v = re.sub(r"[^0-9Xx]", "", v).upper()
            if len(v) != 16:
                continue
            if scheme == "orcid":
                v = f"{v[0:4]}-{v[4:8]}-{v[8:12]}-{v[12:16]}"
        elif scheme == "wikidata":
            v = v.upper()
        return f"{scheme}:{v}"
    return None


def _is_author(node) -> bool:
    return getattr(node, "node_type", None) == "author"


def _is_person_entity(node) -> bool:
    from .nodes.cidoc_entity_node import CidocEntityNode
    return isinstance(node, CidocEntityNode) and node.node_type in PERSON_CLASSES


def persistent_ids(graph, node) -> Set[str]:
    """The persistent identifiers a node carries (see the module)."""
    out: Set[str] = set()
    data = getattr(node, "data", None) or {}
    if _is_author(node):
        from .editorial import normalize_orcid
        orcid = normalize_orcid(data.get("orcid"))
        if orcid:
            out.add(f"orcid:{orcid}")
    for e in graph.edges:
        if e.edge_source != node.node_id or e.edge_type not in ID_RELATIONS:
            continue
        target = graph.find_node_by_id(e.edge_target)
        if target is not None and getattr(target, "node_type", None) == ID_CLASS:
            found = normalize_identifier(target.name)
            if found:
                out.add(found)
    return out


def _fold(text: Any) -> str:
    s = unicodedata.normalize("NFKD", str(text or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w\s]", " ", s.casefold()).split())


def _names_of_author(node) -> Set[str]:
    data = getattr(node, "data", None) or {}
    name = _fold(node.name)
    surname = data.get("surname")
    surname = "" if surname in (None, "", "nosurname") else _fold(surname)
    out = {name} if name else set()
    if surname:
        out.add(f"{name} {surname}".strip())
        out.add(f"{surname} {name}".strip())
    return {n for n in out if n}


# ── (a) the same iD: automatic ───────────────────────────────────────────────

def identify_by_persistent_id(graph, *, by: Any = None,
                              at: Optional[str] = None,
                              entity_ids: Optional[Iterable[str]] = None,
                              schemes: Optional[Iterable[str]] = None) -> List[Dict[str, Any]]:
    """Make every person entity that carries the same iD as ONE human author
    that author (one node). An iD shared with two authors is ambiguous and is
    left alone (``merged: False``, said). Deterministic: entities in id order.
    Returns what happened, one dict per entity met.

    ``entity_ids`` limits the entities looked at (an importer passes the nodes
    IT made: MICRO-PT78); ``schemes`` limits the iDs compared (``("orcid",)``
    at import)."""
    allowed = None if schemes is None else {str(s) for s in schemes}

    def _ids(node) -> Set[str]:
        found = persistent_ids(graph, node)
        return found if allowed is None else {i for i in found if i.split(":", 1)[0] in allowed}

    authors: Dict[str, List[str]] = {}
    for n in graph.nodes:
        if _is_author(n):
            for pid in _ids(n):
                authors.setdefault(pid, []).append(n.node_id)
    out: List[Dict[str, Any]] = []
    only = None if entity_ids is None else set(entity_ids)
    entities = sorted((n for n in graph.nodes if _is_person_entity(n)
                       and (only is None or n.node_id in only)), key=lambda n: n.node_id)
    for ent in entities:
        ids = sorted(_ids(ent))
        hits = sorted({a for pid in ids for a in authors.get(pid, ())})
        if not hits:
            continue
        shared = [pid for pid in ids if authors.get(pid)]
        if len(hits) > 1:
            out.append({"entity": ent.node_id, "authors": hits, "ids": shared,
                        "merged": False, "reason": "the same iD names two authors"})
            continue
        author = graph.find_node_by_id(hits[0])
        warnings = merge_into_author(graph, ent.node_id, author.node_id, by=by, at=at)
        out.append({"entity": ent.node_id, "authors": hits, "ids": shared,
                    "merged": True, "reason": f"same persistent iD {shared[0]}",
                    "warnings": warnings})
    return out


# ── (a) at import: the importers' hook (MICRO-PT78) ──────────────────────────

def merge_on_import(graph, new_node_ids: Iterable[str], *, by: Any = None,
                    at: Optional[str] = None) -> Dict[str, Any]:
    """Rule (a) where an importer ends (MICRO-PT78, E.D. 19 Dec 2026: «fusione
    automatica per ORCID all'importazione … solo con iD identico»).

    Two cases, both decided by an IDENTICAL ORCID iD and nothing else:

    1. a human author THIS import made (the mapper makes an E21 column an
       AuthorNode, the EM type of the class; its iD comes as an E42 reached by
       P48, or in ``data.orcid``) with the ORCID of an author that was already
       in the graph becomes that author; two authors born in the same import
       with one ORCID become the first of them (graph order). An ORCID that
       names two authors already there is ambiguous: nothing is merged, it is
       said;
    2. a person entity (E21/E39) this import made with the ORCID of one author
       becomes that author (:func:`identify_by_persistent_id`).

    Only the nodes born in the import (``new_node_ids``) ever leave: a node
    already in the graph is left to the person (the inspector's «Make one
    node»), so an import never removes a node it did not make — which keeps
    the delta an editor receives an addition. The author that stays keeps its
    own data; the edges of the one that leaves are reattached to it.

    Returns ``{merged: [{entity, entity_name, author, author_name, orcid}],
    ambiguous: [...], lines: [one sentence per merge, EN], ambiguous_lines:
    [one per iD naming two authors]}``; the line is the report's «merged with
    the author X by ORCID»."""
    new = set(new_node_ids)
    names = {n.node_id: n.name for n in graph.nodes}
    merged: List[Dict[str, Any]] = []
    ambiguous: List[Dict[str, Any]] = []
    lines: List[str] = []
    ambiguous_lines: List[str] = []

    def _orcids(node) -> List[str]:
        return sorted(i.split(":", 1)[1] for i in persistent_ids(graph, node)
                      if i.startswith("orcid:"))

    def _said(entity_id: str, author_id: str, orcid: str, warnings: List[str]) -> None:
        author = graph.find_node_by_id(author_id)
        row = {"entity": entity_id, "entity_name": names.get(entity_id),
               "author": author_id, "author_name": author.name, "orcid": orcid,
               "warnings": warnings}
        merged.append(row)
        lines.append(f"'{row['entity_name']}' merged with the author '{author.name}' "
                     f"by ORCID {orcid}")

    # 1 · an author born here with the ORCID of an author
    holders: Dict[str, List[str]] = {}
    for n in graph.nodes:
        if _is_author(n):
            for orcid in _orcids(n):
                holders.setdefault(orcid, []).append(n.node_id)
    for orcid in sorted(holders):
        ids = holders[orcid]
        old = [i for i in ids if i not in new]
        fresh = [i for i in ids if i in new and graph.find_node_by_id(i) is not None]
        if not fresh or (not old and len(fresh) < 2):
            continue
        if len(old) > 1:
            for f in fresh:
                ambiguous.append({"entity": f, "authors": old, "ids": [f"orcid:{orcid}"],
                                  "merged": False, "reason": "the same iD names two authors"})
                ambiguous_lines.append(f"'{names.get(f, f)}': the ORCID {orcid} names "
                                       f"{len(old)} authors; not merged")
            continue
        keep = old[0] if old else fresh[0]
        for f in fresh:
            if f == keep or graph.find_node_by_id(f) is None or graph.find_node_by_id(keep) is None:
                continue
            _said(f, keep, orcid, merge_into_author(graph, f, keep, by=by, at=at))

    # 2 · a person entity born here with the ORCID of an author
    found = identify_by_persistent_id(graph, by=by, at=at,
                                      entity_ids=[i for i in new if graph.find_node_by_id(i) is not None],
                                      schemes=("orcid",))
    for f in found:
        orcid = f["ids"][0].split(":", 1)[1] if f.get("ids") else ""
        if not f.get("merged"):
            ambiguous.append(f)
            ambiguous_lines.append(f"'{names.get(f['entity'], f['entity'])}': the ORCID "
                                   f"{orcid} names {len(f['authors'])} authors; not merged")
            continue
        _said(f["entity"], f["authors"][0], orcid, f.get("warnings") or [])
    return {"merged": merged, "ambiguous": ambiguous, "lines": lines,
            "ambiguous_lines": ambiguous_lines}


# ── (b) the name only: a proposal ────────────────────────────────────────────

def same_person_candidates(graph) -> List[Dict[str, Any]]:
    """The pairs (person entity, human author) that MAY be one person, each with
    the reason. Never acts. Pairs whose iDs of one scheme disagree are not
    proposed (two ORCIDs are two people). Sorted by entity, then author."""
    out: List[Dict[str, Any]] = []
    authors = sorted((n for n in graph.nodes if _is_author(n)), key=lambda n: n.node_id)
    for ent in sorted((n for n in graph.nodes if _is_person_entity(n)), key=lambda n: n.node_id):
        name = _fold(ent.name)
        if not name:
            continue
        eids = persistent_ids(graph, ent)
        for a in authors:
            if name not in _names_of_author(a):
                continue
            aids = persistent_ids(graph, a)
            if eids & aids:
                continue            # the same iD: (a) does it, not a proposal
            schemes_e = {i.split(":", 1)[0]: i for i in eids}
            schemes_a = {i.split(":", 1)[0]: i for i in aids}
            if any(schemes_e[s] != schemes_a[s] for s in set(schemes_e) & set(schemes_a)):
                continue            # two different iDs of one scheme: two people
            out.append({"entity": ent.node_id, "author": a.node_id,
                        "reason": "same name", "name": ent.name,
                        "author_name": a.name})
    return out


def confirm_same_person(graph, entity_id: str, author_id: str, *, by: Any,
                        at: Optional[str] = None) -> Dict[str, Any]:
    """A person confirms that the entity IS the author: one node (the author's),
    the entity's edges reattached, the act recorded with who (``by``, an ORCID
    iD) and when (``at``, default now) as the author's editorial stamp.
    Refuses without ``by``, and a pair that is not an entity and a human
    author."""
    from .editorial import normalize_orcid
    who = normalize_orcid(by)
    if not who:
        raise ValueError("a confirmation is an act: it needs who confirms (an ORCID iD)")
    ent, author = graph.find_node_by_id(entity_id), graph.find_node_by_id(author_id)
    if not _is_person_entity(ent):
        raise ValueError(f"{entity_id!r} is not a person entity ({', '.join(PERSON_CLASSES)})")
    if not _is_author(author):
        raise ValueError(f"{author_id!r} is not a human author")
    warnings = merge_into_author(graph, entity_id, author_id, by=who, at=at)
    stamps = getattr(author, "data", {}) or {}
    return {"entity": entity_id, "author": author_id, "merged": True,
            "confirmed_by": stamps.get("modified_by"), "confirmed_at": stamps.get("modified_at"),
            "warnings": warnings}


# ── the merge ────────────────────────────────────────────────────────────────

def merge_into_author(graph, entity_id: str, author_id: str, *, by: Any = None,
                      at: Optional[str] = None) -> List[str]:
    """The entity leaves; every edge that touched it is reattached to the author
    with the same id, judged again with the type it asked (an edge between the
    two disappears; an edge the author already has is not doubled). The
    author's description is taken from the entity only when it has none. With
    ``by``, the author is stamped as modified (who and when)."""
    from .editorial import stamp_modified
    from .foreign import relation_of
    from .graph import REQUESTED_EDGE_TYPE
    ent, author = graph.find_node_by_id(entity_id), graph.find_node_by_id(author_id)
    if ent is None or author is None:
        raise ValueError("both nodes must exist")
    touching = [e for e in graph.edges if entity_id in (e.edge_source, e.edge_target)]
    if not (author.description or "").strip() and (ent.description or "").strip():
        author.description = ent.description
    graph.remove_node(entity_id)
    warnings: List[str] = []
    for e in sorted(touching, key=lambda x: x.edge_id):
        src = author_id if e.edge_source == entity_id else e.edge_source
        tgt = author_id if e.edge_target == entity_id else e.edge_target
        if src == tgt:
            continue
        attrs = dict(getattr(e, "attributes", None) or {})
        asked = attrs.pop(REQUESTED_EDGE_TYPE, None) or e.edge_type
        if any(x.edge_source == src and x.edge_target == tgt
               and asked in (x.edge_type, relation_of(x))
               for x in graph.edges):
            continue
        before = len(graph.warnings)
        added = graph.add_edge(e.edge_id, src, tgt, asked)
        if added.edge_type != asked:
            warnings.append(f"{e.edge_id}: {asked} does not hold towards the author; "
                            f"kept as generic_connection")
        del graph.warnings[before:]
        for k, v in attrs.items():
            added.attributes.setdefault(k, v)
    if by is not None:
        stamp_modified(author, by=by, at=at)
    return warnings
