"""A unit is the result of an event: the sequence is said between the events
(MICRO-CID5 and CID6, E.D. 29 Dec 2026).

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
an INSTANCE of an object        its arrival in that position: a A4 with
                                AP7_produced ``<graph>/embedding/<id>``, a A7
                                with AP18_is_embedding_of the unit. See below
a unit whose birth the RDF      that event: the transformation it came from
already says                    (P123), an entity of the graph (P108, P92…).
                                Never a second one
an A8 (US, USN, USNt, serSU,    its genesis, a A4 with AP7_produced the unit
USV, USD and their series)
a person                        its genesis, a E67 with P98_brought_into_life
another physical thing (UL)     its genesis, a S17 with O17_generated
another persistent item         its genesis, a E63 with P92_brought_into_existence
none of these (a place, an AI)  the node itself, as before: counted in
                                ``stats["sequence_without_genesis"]``
==============================  ================================================

**An instance** is a find (SF, VSF, RSF, serVSF: an E19) or any stratigraphic
unit with a ``changed_from`` towards an earlier one. What its sequence speaks of
is how the object came to be THERE, never how it was made: a Roman statuette
over a medieval floor arrived after the floor. Who made the object is said by
the original instance, if the graph says it. An event that the graph draws as
the passage from the older to the newer (SE) is the arrival: it produced the
embedding, not the object. Only where a BR says that the older was TRANSFORMED
into the newer (E81: another identity) that event is the birth of the newer.

**One object** (``changed_from`` between two instances)::

    <node/newer> crm:P195i_had_presence <presence/newer> .
    <presence/newer> a crm:E93_Presence ; crm:P195_was_a_presence_of <node/older> .

A presence is of one thing only (P195 is many to one): the newer and the older
are the same thing. The two spellings of P195 tell which is the newer.

**A virtual unit** is in the sequence like a real one (E.D.): that it is
supposed is said by the type of the unit, never by its relations.

**An edge drawn on a unit born of a node** (``US2 is_after US0``, US2 arrived by
the event SE1) leaves as ``<genesis/US0> AP28 <SE1>``, the same triple as ``SE1
is_after US0``. A crminf:I17 of the same triple, P129_is_about the two units,
keeps which one was drawn. The edge between a unit and its own birth event
leaves as ``<event> P92_brought_into_existence`` the unit, or its embedding.

**The first epoch** (``has_first_epoch``, MICRO-CID8, E.D. 29 Dec 2026): the same
event falls within the epoch, ``<event> P10_falls_within <epoch>``, for every
genesis and not for the arrivals only. Never the unit: P10 on it would hold its
whole existence inside the epoch, false for a wall that survives and for a
Roman statuette in a medieval layer. On the unit stays
``em:firstAttestedInEpoch``, from which the edge comes back. An event that is a
node of the graph (an SE) and a P10 somebody drew on it: see :func:`write_sequence`.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Callable, Dict, Iterable, List, Set, Tuple

from rdflib import Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF

from .. import cidoc_registry
from ..nodes.stratigraphic_node import StratigraphicNode

CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
CRMINF = Namespace("http://www.cidoc-crm.org/extensions/crminf/")
CRMARCHAEO = Namespace("http://www.cidoc-crm.org/extensions/crmarchaeo/")
CRMSCI = Namespace("http://www.cidoc-crm.org/extensions/crmsci/")
CIDOC_ENTITY = URIRef("https://w3id.org/em/ontology#CidocEntity")

BEFORE = CRMARCHAEO.AP28_occurs_before
SAME_TIME = CRMARCHAEO.AP22_is_equal_in_time_to
WITHIN = CRM.P10_falls_within
FIRST_EPOCH = URIRef("https://w3id.org/em/ontology#firstAttestedInEpoch")
#: the two predicates whose ends are temporal entities
SEQUENCE = (BEFORE, SAME_TIME)
BORN = CRM.P92_brought_into_existence
I17 = CRMINF["I17_One-Proposition_Set"]

A7 = CRMARCHAEO.A7_Embedding
PRODUCED = CRMARCHAEO.AP7_produced
EMBEDS = CRMARCHAEO.AP18_is_embedding_of
E93 = CRM.E93_Presence
PRESENCE_OF, HAD_PRESENCE = CRM.P195_was_a_presence_of, CRM.P195i_had_presence

#: the units that are a proposition set in em.ttl (em:VirtualSU, the VSF): a
#: belief about their existence concludes the unit itself. Not the USD, which is
#: documented and not hypothesized (em.ttl 1.6.63, MICRO-CID7): the range of
#: crminf:J4_that would make it a proposition set again
PROPOSED_UNITS = frozenset({"USVs", "USVn", "VSF", "serUSVs", "serUSVn", "serVSF"})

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

def _classes(exporter: Any, node: Any, iri: URIRef, ctx: Any) -> Set[str]:
    """The CIDOC classes of a node: its types, and the class its em: type
    stands for in the datamodel (a USV/s is an A8, a VSF an E19)."""
    from .rdf_exporter import _resolve_prefixed
    entry = exporter.datamodel._node_class_index.get(type(node).__name__) or {}
    declared = [_resolve_prefixed(c) for c in ((entry.get("mapping") or {}).get("cidoc"),
                                               *((entry.get("em_extension") or {}).get("subclass_of") or ()))]
    found = {cidoc_registry.resolve(str(t))
             for t in [*ctx.objects(iri, RDF.type), *declared] if t is not None}
    return found - {None}


def _beside(exporter: Any, graph_id: str, unit: URIRef, kind: str) -> URIRef:
    """``<graph>/<kind>/<id>`` for ``<graph>/node/<id>``."""
    nodes = str(exporter._node_iri(graph_id, ""))
    return URIRef(f"{nodes[:-len('node/')]}{kind}/{str(unit)[len(nodes):]}")


def write_same_object(exporter: Any, g: Any, newer_id: str, older_id: str, ctx: Any) -> bool:
    """``newer changed_from older`` between two physical things: one object, of
    which the newer is a later presence. False, and nothing written, when it is
    not that: between two functional units (the identity changes: an E81), or an
    end that is no physical thing."""
    ends = []
    for node_id in (newer_id, older_id):
        node, iri = g.find_node_by_id(node_id), exporter._node_iri(g.graph_id, node_id)
        if (node is None or getattr(node, "node_type", "") == "FunctionalUnitNodeGroup"
                or not _is_a(_classes(exporter, node, iri, ctx), "crm:E18_Physical_Thing")):
            return False
        ends.append(iri)
    presence = _beside(exporter, g.graph_id, ends[0], "presence")
    ctx.add((presence, RDF.type, E93))
    ctx.add((ends[0], HAD_PRESENCE, presence))
    ctx.add((presence, PRESENCE_OF, ends[1]))
    return True


def write_embedding(exporter: Any, g: Any, unit: URIRef, ctx: Any) -> URIRef:
    """The unit in its position, what an arrival produces."""
    embedding = _beside(exporter, g.graph_id, unit, "embedding")
    ctx.add((embedding, RDF.type, A7))
    ctx.add((embedding, EMBEDS, unit))
    return embedding


class _Writer:
    def __init__(self, exporter: Any, g: Any, ctx: Any):
        self.x, self.g, self.ctx = exporter, g, ctx
        self.ends: Dict[str, Any] = {}
        self.nodes = str(exporter._node_iri(g.graph_id, ""))
        self.geneses = self.nodes[:-len("node/")] + "genesis/"
        #: the units with an earlier instance
        self.moved = {e.edge_source if e.edge_type == "changed_from" else e.edge_target
                      for e in g.edges if e.edge_type in ("changed_from", "changed_to")}

    def key(self, node: URIRef) -> str:
        """The node's own part of its IRI."""
        return str(node)[len(self.nodes):]

    def iri(self, node_id: str) -> URIRef:
        return self.x._node_iri(self.g.graph_id, node_id)

    def is_instance(self, node: Any, classes: Set[str]) -> bool:
        return (isinstance(node, StratigraphicNode) and _is_a(classes, "crm:E18_Physical_Thing")
                and (node.node_id in self.moved or _is_a(classes, "crm:E19_Physical_Object")))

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
        """``{unit, event, births, result, drawn}`` of one end; the event is the
        node itself when no official property gives it a beginning. ``result``:
        what the event brought into being, the unit or its embedding.
        ``drawn``: the event alone brings back this node when the file is
        read. ``bare``: no event, no official class gives it a beginning."""
        if node_id in self.ends:
            return self.ends[node_id]
        node = self.g.find_node_by_id(node_id)
        unit = self.iri(node_id)
        out = {"unit": unit, "event": unit, "births": [], "result": unit, "drawn": True, "bare": False}
        if node is not None:
            classes = _classes(self.x, node, unit, self.ctx)
            if not _is_a(classes, "crm:E2_Temporal_Entity"):
                made, births = None, self.births(unit)
                if self.is_instance(node, classes) and not any(
                        (e, RDF.type, CRM.E81_Transformation) in self.ctx for e in births):
                    out["result"] = write_embedding(self.x, self.g, unit, self.ctx)
                    made = (CRMARCHAEO.A4_Stratigraphic_Genesis, PRODUCED)
                    births = self.births(out["result"])
                if births:
                    out.update(event=births[0], births=births,
                               drawn=(births[0], DCTERMS.identifier, None) not in self.ctx)
                else:
                    made = made or next((pair for pair in _GENESIS if any(
                        _is_a(classes, r) for r in cidoc_registry.range_of(str(pair[1])))), None)
                    if made is None:
                        out["bare"] = True
                    else:
                        out["event"] = URIRef(self.geneses + self.key(unit))
                        self.ctx.add((out["event"], RDF.type, made[0]))
                        self.ctx.add((out["event"], made[1], out["result"]))
                        self.count("geneses")
        self.ends[node_id] = out
        return out

    def proposition(self, iri: URIRef, s: URIRef, p: URIRef, o: URIRef, about: Iterable[URIRef]) -> None:
        add = self.ctx.add
        add((iri, RDF.type, I17))
        add((iri, CRMINF.J30_has_domain, s))
        add((iri, CRMINF.J32_has_property_type, p))
        add((p, RDF.type, CRM.E55_Type))
        add((iri, CRMINF.J31_has_range, o))
        for unit in about:
            add((iri, CRM.P129_is_about, unit))

    def count(self, key: str) -> None:
        self.x.stats[key] = self.x.stats.get(key, 0) + 1

    def write(self, edges: List[Tuple[str, URIRef, str]]) -> None:
        ends = [(self.end(s), p, self.end(o), s, o) for s, p, o in edges]
        for _bare in {x["unit"] for a, _p, b, _s, _o in ends for x in (a, b) if x["bare"]}:
            self.count("sequence_without_genesis")
        # a triple more than one edge may have given: each edge is then named
        told_apart = {(a["event"], p, b["event"]) for a, p, b, _s, _o in ends
                      if not (a["drawn"] and b["drawn"])}
        for a, p, b, s, o in ends:
            if p == BEFORE and a["unit"] in b["births"]:
                self.ctx.add((a["unit"], BORN, b["result"]))
                continue
            if a["event"] == b["event"]:
                # one birth for the two, and an edge that sets them apart (or
                # says again that they are one): as drawn
                self.ctx.add((self.iri(s), p, self.iri(o)))
                self.count("sequence_within_one_genesis")
                continue
            triple = (a["event"], p, b["event"])
            self.ctx.add(triple)
            if triple in told_apart:
                first, second = (self.key(x["unit"]).replace("--", "-%2D") for x in (a, b))
                self.proposition(URIRef(f"{self.geneses}{_local(p)}/{first}--{second}"), *triple,
                                 about=(a["unit"], b["unit"]))

    def place(self, epochs: List[Tuple[str, str]]) -> None:
        found = []
        for node_id, epoch_id in epochs:
            end = self.end(node_id)
            if end["bare"]:
                self.count("first_epoch_without_event")
            else:
                found.append((end, (end["event"], WITHIN, self.iri(epoch_id))))
        # a P10 somebody drew on the event itself (a CIDOC relation of the graph):
        # named, or the reader would take it for the one written here
        drawn = {t for end, t in found if end["event"] != end["unit"] and t in self.ctx}
        for _end, triple in found:
            self.ctx.add(triple)
        for event, p, epoch in sorted(drawn):
            first, second = (self.key(x).replace("--", "-%2D") for x in (event, epoch))
            self.proposition(URIRef(f"{self.geneses}{_local(p)}/{first}--{second}"),
                             event, p, epoch, about=(event,))


def _local(iri: URIRef) -> str:
    return str(iri).rsplit("/", 1)[-1]


def write_sequence(exporter: Any, g: Any, edges: List[Tuple[str, URIRef, str]], ctx: Any,
                   epochs: Iterable[Tuple[str, str]] = ()) -> None:
    """Write ``edges``, each ``(subject id, AP28 | AP22, object id)`` in the
    direction of the triple. After every other triple of the graph: a birth
    already written is reused.

    Then ``epochs``, each ``(node id, epoch id)``: ``<event> P10_falls_within
    <epoch>``, of the event by which the node came to be in that position, the
    same one the sequence speaks of. What has no official beginning (an AI)
    gets nothing, counted in ``stats["first_epoch_without_event"]``. A P10
    somebody drew between an event of the graph and the same epoch is named by a
    crminf:I17, P129_is_about the event: :func:`derived_epochs` leaves it to be
    read."""
    epochs = list(epochs)
    if edges or epochs:
        writer = _Writer(exporter, g, ctx)
        writer.write(edges)
        writer.place(epochs)


# ── reading ─────────────────────────────────────────────────────────────────

def _results(store: Any, propositions: Iterable[Tuple[Any, Any, Any, Any]] = ()
             ) -> Tuple[Dict[str, Set[str]], Dict[str, Set[str]]]:
    """``({event IRI: what it brought into being, or into its position},
    {embedding IRI: what lies in it})``. ``propositions``: the births said by a
    proposition, as :func:`read_sequence` finds them."""
    forward, inverse = _births()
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
    # what lies in an embedding came there by the event that produced it
    held: Dict[str, Set[str]] = {}
    for emb, u in [*store.subject_objects(EMBEDS),
                   *((e, u) for u, e in store.subject_objects(CRMARCHAEO.AP18i_is_embedded))]:
        held.setdefault(str(emb), set()).add(str(u))
    for us in born.values():
        us |= {u for emb in us & held.keys() for u in held[emb]}
    return born, held


def read_sequence(store: Any, id_of: Dict[str, str], stands: Callable[[str], bool]
                  ) -> Tuple[List[Tuple[str, str, str]], Set[Tuple[str, str, str]]]:
    """The inverse of :func:`write_sequence`: ``([(subject IRI, predicate,
    object IRI)], consumed)``, the relations between NODES that the geneses
    say, and the triples between two nodes that need no other reading.
    ``stands(iri)``: the node may be the end of the edge itself. A relation
    drawn between two nodes, as every release up to 1.6.0.dev251 wrote it, is
    not touched here. An event of another software that produced several units
    says the relation for each. The propositions about a birth are those of the
    virtual units in a file written between CID5 and CID6."""
    forward, _inverse = _births()
    propositions = []
    for i17 in store.subjects(RDF.type, I17):
        p = store.value(i17, CRMINF.J32_has_property_type)
        if p in SEQUENCE or p in forward:
            propositions.append((i17, store.value(i17, CRMINF.J30_has_domain), p,
                                 store.value(i17, CRMINF.J31_has_range)))
    plain = [(s, p, o) for p in SEQUENCE for s, o in store.subject_objects(p)]
    if not plain and not propositions and not any(True for _ in store.subject_objects(BORN)):
        return [], set()

    born, held = _results(store, propositions)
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
    for e, result in store.subject_objects(BORN):
        e, result = str(e), str(result)
        said = {str(p) for p in store.predicates(URIRef(e), URIRef(result)) if p in forward and p != BORN}
        for u in {result} | held.get(result, set()):
            if said and e in id_of and u in id_of and stands(e) and stands(u):
                found.append((e, str(BEFORE), u))
                consumed |= {(e, p, u) for p in said | {str(BORN)}}
    return sorted(set(found)), consumed


def derived_epochs(store: Any, id_of: Dict[str, str]) -> Set[Tuple[str, str, str]]:
    """The P10 between two nodes of the graph that :func:`write_sequence` wrote for
    a unit born of the first (an SE, an event somebody drew): the edge comes back
    from ``em:firstAttestedInEpoch`` on the unit, and this is not a second one.
    Kept, for the usual reading: a P10 of an event that states its own first
    epoch, one a proposition names, and any P10 of a file that still writes it on
    the unit (until 1.6.0.dev258)."""
    plain = [(s, o) for s, o in store.subject_objects(WITHIN)
             if str(s) in id_of and str(o) in id_of and (s, FIRST_EPOCH, o) not in store]
    if not plain:
        return set()
    named = {(store.value(i, CRMINF.J30_has_domain), store.value(i, CRMINF.J31_has_range))
             for i in store.subjects(CRMINF.J32_has_property_type, WITHIN)}
    born, _held = _results(store)
    return {(str(s), str(WITHIN), str(o)) for s, o in plain if (s, o) not in named and any(
        (URIRef(u), FIRST_EPOCH, o) in store and (URIRef(u), WITHIN, o) not in store
        for u in born.get(str(s), ()))}


def read_same_object(store: Any, id_of: Dict[str, str]) -> List[Tuple[str, str]]:
    """The inverse of :func:`write_same_object`: ``[(newer IRI, older IRI)]``. A
    presence that is a node of the graph is somebody's own, not an edge. In a
    store that has added the inverse triples both spellings name both things:
    the newer is then the one the presence takes its name from."""
    found = set()
    for presence in store.subjects(RDF.type, E93):
        if str(presence) in id_of:
            continue
        newer = {str(u) for u in store.subjects(HAD_PRESENCE, presence)}
        older = {str(u) for u in store.objects(presence, PRESENCE_OF)}
        if newer & older:
            newer = {u for u in newer if u.replace("/node/", "/presence/", 1) == str(presence)}
        found |= {(n, o) for n in newer for o in older if n != o and n in id_of and o in id_of}
    return sorted(found)


__all__ = ["BEFORE", "PROPOSED_UNITS", "SAME_TIME", "SEQUENCE", "derived_epochs", "read_same_object",
           "read_sequence", "write_embedding", "write_same_object", "write_sequence"]
