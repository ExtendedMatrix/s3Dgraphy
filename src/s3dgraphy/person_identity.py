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
later edit overwrites it: the report of MICRO-PT73 asks E.D. whether the act
needs a durable form of its own.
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
                              at: Optional[str] = None) -> List[Dict[str, Any]]:
    """Make every person entity that carries the same iD as ONE human author
    that author (one node). An iD shared with two authors is ambiguous and is
    left alone (``merged: False``, said). Deterministic: entities in id order.
    Returns what happened, one dict per entity met."""
    authors: Dict[str, List[str]] = {}
    for n in graph.nodes:
        if _is_author(n):
            for pid in persistent_ids(graph, n):
                authors.setdefault(pid, []).append(n.node_id)
    out: List[Dict[str, Any]] = []
    entities = sorted((n for n in graph.nodes if _is_person_entity(n)), key=lambda n: n.node_id)
    for ent in entities:
        ids = sorted(persistent_ids(graph, ent))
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
        if any(x.edge_source == src and x.edge_target == tgt and x.edge_type == asked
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
