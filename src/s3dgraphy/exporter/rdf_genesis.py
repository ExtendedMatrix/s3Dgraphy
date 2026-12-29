"""A unit is the result of an event: the sequence is said between the geneses
(MICRO-CID5, E.D. 29 Dec 2026).

``is_after`` and ``has_same_time`` leave as crmarchaeo:AP28 and AP22, whose two
ends are temporal entities. A wall is not one: the event of its construction is.
Only the RDF knows these events, the graph has no node for them. The genesis of
``<graph>/node/<id>`` is ``<graph>/genesis/<id>``, always the same (the id comes
last, so that they all share one namespace: with ``<unit>/genesis`` rdflib took
five times as long to write the Turtle of 800 units):

==============================  ================================================
the end of the edge             what stands in the triple
==============================  ================================================
an event (SE, TSU, BR)          itself
a unit whose birth the RDF      that event: the SE that produced it (AP7), the
already says                    transformation it came from (P123), an entity of
                                the graph (P108, P92…). Never a second one
an A8 (US, USN, USNt, serSU)    its genesis, a A4 with AP7_produced the unit
a person                        its genesis, a E67 with P98_brought_into_life
another physical thing (SF)     its genesis, a S17 with O17_generated
another persistent item         its genesis, a E63 with P92_brought_into_existence
a virtual unit                  its genesis, with no type and no property: it
                                is supposed, see below
none of these (a place, an AI)  the node itself, as before: counted in
                                ``stats["sequence_without_genesis"]``
==============================  ================================================

**A virtual unit** is a proposition set (em:VirtualSU ⊂ crminf:I4) and its birth
is part of what it proposes. So nothing about it is stated: the birth and each
relation it enters are crminf:I17 One-Proposition Sets (J30 domain, J32
property, J31 range), components (P148) of the unit. Who believes the unit
believes them.

**An edge drawn on a unit born of a node** (``US2 is_after US0``, US2 born of the
event SE1) leaves as ``<genesis/US0> AP28 <SE1>``, the same triple as ``SE1
is_after US0``. An I17 of the same triple, P129_is_about the two units, keeps
which one was drawn. The edge between a unit and its own birth event leaves as
``<event> P92_brought_into_existence <unit>``.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Callable, Dict, Iterable, List, Set, Tuple

from rdflib import Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF

from .. import cidoc_registry

CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
CRMINF = Namespace("http://www.cidoc-crm.org/extensions/crminf/")
CRMARCHAEO = Namespace("http://www.cidoc-crm.org/extensions/crmarchaeo/")
CRMSCI = Namespace("http://www.cidoc-crm.org/extensions/crmsci/")
CIDOC_ENTITY = URIRef("https://w3id.org/em/ontology#CidocEntity")

BEFORE = CRMARCHAEO.AP28_occurs_before
SAME_TIME = CRMARCHAEO.AP22_is_equal_in_time_to
#: the two predicates whose ends are temporal entities
SEQUENCE = (BEFORE, SAME_TIME)
BORN = CRM.P92_brought_into_existence
I17 = CRMINF["I17_One-Proposition_Set"]

#: the units that are a proposition set in em.ttl (em:VirtualSU, the VSF): the
#: USD too, that the datamodel counts among the real ones
PROPOSED_UNITS = frozenset({"USVs", "USVn", "USD", "VSF", "serUSVs", "serUSVn", "serUSD", "serVSF"})

#: the class of the event and its property towards the unit, most specific
#: first: the first whose range one class of the unit is in
_GENESIS = ((CRMARCHAEO.A4_Stratigraphic_Genesis, CRMARCHAEO.AP7_produced),
            (CRM.E67_Birth, CRM.P98_brought_into_life),
            (CRMSCI.S17_Physical_Genesis, CRMSCI.O17_generated),
            (CRM.E63_Beginning_of_Existence, BORN))


@lru_cache(maxsize=1)
def _births() -> Tuple[frozenset, frozenset]:
    """``(event → thing, thing → event)``: the properties by which the CIDOC
    family says that an event brought a thing into being."""
    roots = {"crm:P92_brought_into_existence", "crmsci:O17_generated"}
    forward, inverse = set(), set()
    for name in cidoc_registry.properties():
        if name in roots or roots & set(cidoc_registry.superproperties(name)):
            entry = cidoc_registry.lookup(name)
            forward.add(URIRef(entry["iri"]))
            back = cidoc_registry.lookup(entry.get("inverse"))
            if back:
                inverse.add(URIRef(back["iri"]))
    return frozenset(forward), frozenset(inverse)


def _is_a(classes: Iterable[str], wanted: str) -> bool:
    return any(cidoc_registry.is_a(c, wanted) for c in classes)


# ── writing ─────────────────────────────────────────────────────────────────

class _Writer:
    def __init__(self, exporter: Any, g: Any, ctx: Any):
        self.x, self.g, self.ctx = exporter, g, ctx
        self.ends: Dict[str, Any] = {}
        self.nodes = str(exporter._node_iri(g.graph_id, ""))
        self.geneses = self.nodes[:-len("node/")] + "genesis/"

    def key(self, node: URIRef) -> str:
        """The node's own part of its IRI."""
        return str(node)[len(self.nodes):]

    def iri(self, node_id: str) -> URIRef:
        return self.x._node_iri(self.g.graph_id, node_id)

    def classes(self, node: Any, iri: URIRef) -> Set[str]:
        """The CIDOC classes of a node: its types, and the class its em: type
        stands for in the datamodel (a USV/s is an A8)."""
        dm = self.x.datamodel
        entry = dm._node_class_index.get(type(node).__name__) or {}
        from .rdf_exporter import _resolve_prefixed
        declared = _resolve_prefixed((entry.get("mapping") or {}).get("cidoc"))
        found = {cidoc_registry.resolve(str(t))
                 for t in [*self.ctx.objects(iri, RDF.type), declared] if t is not None}
        return found - {None}

    def births(self, unit: URIRef) -> List[URIRef]:
        """The events the RDF already says the unit was born of."""
        forward, inverse = _births()
        out = {e for e, p in self.ctx.subject_predicates(unit) if p in forward}
        out |= {e for p, e in self.ctx.predicate_objects(unit)
                if p in inverse and (e, RDF.type, CIDOC_ENTITY) in self.ctx}
        return sorted(e for e in out if isinstance(e, URIRef) and _is_a(
            {cidoc_registry.resolve(str(t)) for t in self.ctx.objects(e, RDF.type)} - {None},
            "crm:E5_Event"))

    def end(self, node_id: str) -> Dict[str, Any]:
        """``{unit, event, births, supposed, drawn}`` of one end; the event is
        the node itself when no official property gives it a beginning.
        ``drawn``: the event alone brings back this node when the file is
        read."""
        if node_id in self.ends:
            return self.ends[node_id]
        node = self.g.find_node_by_id(node_id)
        unit = self.iri(node_id)
        out = {"unit": unit, "event": unit, "births": [], "supposed": False, "drawn": True}
        if node is not None:
            classes = self.classes(node, unit)
            births = self.births(unit)
            if _is_a(classes, "crm:E2_Temporal_Entity"):
                pass
            elif births:
                out = {"unit": unit, "event": births[0], "births": births, "supposed": False,
                       "drawn": (births[0], DCTERMS.identifier, None) not in self.ctx}
            else:
                made = next((pair for pair in _GENESIS if any(
                    _is_a(classes, r) for r in cidoc_registry.range_of(str(pair[1])))), None)
                if made is not None:
                    out = {"unit": unit, "event": URIRef(self.geneses + self.key(unit)), "births": [],
                           "supposed": getattr(node, "node_type", "") in PROPOSED_UNITS, "drawn": True}
                    self.genesis(out, *made)
                else:
                    self.count("sequence_without_genesis")
        self.ends[node_id] = out
        return out

    def genesis(self, end: Dict[str, Any], klass: URIRef, made: URIRef) -> None:
        if end["supposed"]:
            self.proposition(end["unit"], URIRef(f"{self.geneses}{_local(made)}/{self.key(end['unit'])}"),
                             end["event"], made, end["unit"])
        else:
            self.ctx.add((end["event"], RDF.type, klass))
            self.ctx.add((end["event"], made, end["unit"]))
        self.count("geneses_supposed" if end["supposed"] else "geneses")

    def proposition(self, holder: URIRef | None, iri: URIRef, s: URIRef, p: URIRef, o: URIRef,
                    about: Iterable[URIRef] = ()) -> None:
        add = self.ctx.add
        add((iri, RDF.type, I17))
        add((iri, CRMINF.J30_has_domain, s))
        add((iri, CRMINF.J32_has_property_type, p))
        add((p, RDF.type, CRM.E55_Type))
        add((iri, CRMINF.J31_has_range, o))
        if holder is not None:
            add((holder, CRM.P148_has_component, iri))
        for unit in about:
            add((iri, CRM.P129_is_about, unit))

    def count(self, key: str) -> None:
        self.x.stats[key] = self.x.stats.get(key, 0) + 1

    def write(self, edges: List[Tuple[str, URIRef, str]]) -> None:
        ends = [(self.end(s), p, self.end(o), s, o) for s, p, o in edges]
        # a triple more than one edge may have given: each edge is then named
        told_apart = {(a["event"], p, b["event"]) for a, p, b, _s, _o in ends
                      if not (a["drawn"] and b["drawn"])}
        for a, p, b, s, o in ends:
            if p == BEFORE and a["unit"] in b["births"]:
                self.ctx.add((a["unit"], BORN, b["unit"]))
                continue
            if a["event"] == b["event"]:
                # one birth for the two, and an edge that sets them apart (or
                # says again that they are one): as drawn
                self.ctx.add((self.iri(s), p, self.iri(o)))
                self.count("sequence_within_one_genesis")
                continue
            supposed = a["supposed"] or b["supposed"]
            triple = (a["event"], p, b["event"])
            if not supposed:
                self.ctx.add(triple)
            if supposed or triple in told_apart:
                holder = b if b["supposed"] else a if a["supposed"] else None
                first, second = (self.key(x["unit"]).replace("--", "-%2D") for x in (a, b))
                name = f"{self.geneses}{_local(p)}/{first}--{second}"
                about = () if a["drawn"] and b["drawn"] and triple not in told_apart else (a["unit"], b["unit"])
                self.proposition(holder and holder["unit"], URIRef(name), a["event"], p, b["event"], about)


def _local(iri: URIRef) -> str:
    return str(iri).rsplit("/", 1)[-1]


def write_sequence(exporter: Any, g: Any, edges: List[Tuple[str, URIRef, str]], ctx: Any) -> None:
    """Write ``edges``, each ``(subject id, AP28 | AP22, object id)`` in the
    direction of the triple. After every other triple of the graph: a birth
    already written is reused."""
    if edges:
        _Writer(exporter, g, ctx).write(edges)


# ── reading ─────────────────────────────────────────────────────────────────

def read_sequence(store: Any, id_of: Dict[str, str], stands: Callable[[str], bool]
                  ) -> Tuple[List[Tuple[str, str, str]], Set[Tuple[str, str, str]]]:
    """The inverse of :func:`write_sequence`: ``([(subject IRI, predicate,
    object IRI)], consumed)``, the relations between NODES that the geneses
    say, and the triples between two nodes that need no other reading.
    ``stands(iri)``: the node may be the end of the edge itself. A relation
    drawn between two nodes, as every release up to 1.6.0.dev251 wrote it, is
    not touched here. An event of another software that produced several units
    says the relation for each."""
    forward, inverse = _births()
    propositions = []
    for i17 in store.subjects(RDF.type, I17):
        p = store.value(i17, CRMINF.J32_has_property_type)
        if p in SEQUENCE or p in forward:
            propositions.append((i17, store.value(i17, CRMINF.J30_has_domain), p,
                                 store.value(i17, CRMINF.J31_has_range)))
    plain = [(s, p, o) for p in SEQUENCE for s, o in store.subject_objects(p)]
    if not plain and not propositions and not any(True for _ in store.subject_objects(BORN)):
        return [], set()

    born: Dict[str, Set[str]] = {}
    for p in forward:
        for e, u in store.subject_objects(p):
            born.setdefault(str(e), set()).add(str(u))
    for p in inverse:
        for u, e in store.subject_objects(p):
            born.setdefault(str(e), set()).add(str(u))
    for _i, e, p, u in propositions:
        if p in forward:
            born.setdefault(str(e), set()).add(str(u))
    units = {e: sorted(u for u in us if u in id_of and stands(u)) for e, us in born.items()}

    def nodes(end: Any) -> List[str]:
        end = str(end)
        return [end] if end in id_of and stands(end) else units.get(end, [])

    found: List[Tuple[str, str, str]] = []
    consumed: Set[Tuple[str, str, str]] = set()
    explained: Set[Tuple[str, str, str]] = set()
    for i17, s, p, o in propositions:
        if p not in SEQUENCE:
            continue
        about = {str(u) for u in store.objects(i17, CRM.P129_is_about)}
        if about:
            explained.add((str(s), str(p), str(o)))
            a_side = [n for n in {str(s), *units.get(str(s), [])} if n in about and n in id_of]
            b_side = [n for n in {str(o), *units.get(str(o), [])} if n in about and n in id_of]
        else:
            a_side, b_side = nodes(s), nodes(o)
        found += [(a, str(p), b) for a in a_side for b in b_side if a != b]
    for s, p, o in plain:
        triple = (str(s), str(p), str(o))
        ends = [t for t in (triple[0], triple[2]) if t in id_of]
        if triple in explained:
            consumed.add(triple)
        elif len(ends) == 2 and (all(map(stands, ends)) or not any(map(stands, ends))):
            continue            # between two nodes: read as it always was
        else:
            consumed.add(triple)
            found += [(a, str(p), b) for a in nodes(s) for b in nodes(o) if a != b]
    # a unit and its own birth event, tied by an edge
    for e, u in store.subject_objects(BORN):
        e, u = str(e), str(u)
        if e in id_of and u in id_of and stands(e) and stands(u):
            said = {str(p) for p in store.predicates(URIRef(e), URIRef(u)) if p in forward and p != BORN}
            if said:
                found.append((e, str(BEFORE), u))
                consumed |= {(e, p, u) for p in said | {str(BORN)}}
    return sorted(set(found)), consumed


__all__ = ["BEFORE", "PROPOSED_UNITS", "SAME_TIME", "SEQUENCE", "read_sequence", "write_sequence"]
