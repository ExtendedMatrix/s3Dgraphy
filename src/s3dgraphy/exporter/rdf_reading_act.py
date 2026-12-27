"""What an extractor did and how a computation was set, in RDF — with the
terms CIDOC already has (MICRO-MIS2 point 3, E.D. 26 Dec 2026, 22:44).

E.D.'s rule: «coniare il meno possibile». A term enters CRMem only to say
what is asserted of the unobserved and on what basis; a SPECIES of a relation
that exists is a type (``crm:P2_has_type``), not a new term. Every path below
was looked up in the files of ``JSON_config/ontologies`` (CIDOC CRM 7.1.3,
CRMinf 1.2.1) and in GeoSPARQL / QUDT, already used by the exporter. No em:
term is minted; the types are E55 individuals under ``s3d:`` (as the qualia
types and the units the exporter already writes), each with its label
verbatim and ``crm:P127_has_broader_term`` its scheme, so a reader knows
which kind of type it is.

==========================  ==================================================
what (em.json)              RDF
==========================  ==================================================
extractor ``point_type``    ``<x> crm:P2_has_type s3d:point_role_<slug>``
                            (E55, broader ``s3d:point_role``)
``purpose`` (extractor,     ``<x> crm:P32_used_general_technique
combiner)                   s3d:technique_<slug>`` (E55, broader
                            ``s3d:technique``)
extractor ``x/y/z``         ``<x> crm:P67_refers_to <x>/scene_point`` (E53
(Blender's frame, Z up)     Place) ``crm:P168_place_is_defined_by
                            "<em:LocalSceneFrame> POINT Z (x z -y)"``
                            (glTF axes, exact; the way back is (x, -z, y))
``read_value``              ``<x>/belief crminf:J4_that <x>/read_value`` (I17:
                            J30 the property, J32 ``crm:P90_has_value``, J31
                            the value, typed)
``read_unit``               ``<x>/belief crminf:J4_that <x>/read_unit`` (I17:
                            J30 the property, J32 ``crm:P91_has_unit``, J31
                            the E58 — QUDT or ``s3d:unit_<u>``)
``read_at``                 ``<x> crm:P4_has_time-span <x>/read_at`` (E52)
                            ``crm:P82_at_some_time_within``
a property's ``data.unit``  ``crm:P91_has_unit`` (already written for an E54
                            quale since PT75): now READ back
parameter / descriptor      ``<c> crm:P33_used_specific_technique
``family``                  <c>/procedure/<family>`` (E29, ``crm:P2_has_type
                            s3d:computation_family_<slug>``)
parameter ``order``         the procedure is an ``rdf:Seq``: the parameter is
                            its ``rdf:_<order+1>`` (and
                            ``crm:P69_has_association_with``)
descriptor ``order``        ``<c>/description/<family>`` (E73, ``rdf:Seq``,
                            ``crm:P67_refers_to`` the procedure):
                            ``rdf:_<order+1>``
``key``                     the ``rdfs:label`` the node already has (every
                            writer names the node after its key)
``origin`` (and ``note``,   ``<p>/assignment`` (E13 Attribute Assignment):
``remembered``,             ``crm:P140_assigned_attribute_to <p>``,
``calibration``)            ``crm:P177_assigned_property_of_type
                            crm:P90_has_value``, ``crm:P2_has_type
                            s3d:parameter_origin_<slug>``, ``crm:P3_has_note``
                            the note; the rest as an ``rdf:JSON`` note
a parameter's value         ``crm:P90_has_value`` typed (number, boolean;
(number, bool, object)      ``rdf:JSON`` for an object or a list)
the tool's own attributes   ``<x> crm:P33_used_specific_technique
of a proxy's extractor      <x>/procedure`` (E29) ``crm:P3_has_note`` one
(``source_rm``,             ``rdf:JSON`` object, as the tool wrote them — how
``pick_rule``…)             the reading was made; only on an extractor with a
                            ``point_type`` or a ``purpose``
==========================  ==================================================

The minted resources carry no ``dcterms:identifier``: a reader never takes
them for nodes. The extractor is a ``crminf:I7_Belief_Adoption`` (⊂ E7
Activity ⊂ E2 Temporal Entity: P32, P33, P4 are legal); ``crm:P67_refers_to``
from an extractor is the exporter's road since 1.6.0 (towards its document and
its region) — CIDOC declares it on E89, the same debt as before.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional, Tuple

from rdflib import Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS, XSD

CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
CRMINF = Namespace("http://www.cidoc-crm.org/extensions/crminf/")
EM = Namespace("https://w3id.org/em/ontology#")
GEO = Namespace("http://www.opengis.net/ont/geosparql#")
S3D = Namespace("https://w3id.org/extendedmatrix/s3dgraphy#")

#: the schemes of the E55 types this module writes (label of the scheme)
SCHEMES = {
    "point_role": "point role",
    "technique": "technique",
    "computation_family": "computation family",
    "parameter_origin": "parameter origin",
}
PARAM_QUALIA = ("computation_parameter", "computation_descriptor")
#: an origin's companions kept in the assignment
ORIGIN_EXTRAS = ("remembered", "calibration")

_RDF_N = re.compile(r"^http://www\.w3\.org/1999/02/22-rdf-syntax-ns#_(\d+)$")


def _slug(text: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(text)).strip("_")
    return s or "unknown"


def _value(node: Any, key: str) -> Any:
    """An element of a node: its data (em.json reads attributes there), else
    its attributes (a node built in memory)."""
    a = getattr(node, "attributes", None)
    d = getattr(node, "data", None)
    if isinstance(a, dict) and a.get(key) is not None:
        return a[key]
    if isinstance(d, dict):
        return d.get(key)
    return None


def _type_iri(scheme: str, label: str, ctx) -> URIRef:
    """The E55 of ``label`` in ``scheme``: labelled verbatim, broader term the
    scheme."""
    t = S3D[f"{scheme}_{_slug(label)}"]
    top = S3D[scheme]
    ctx.add((t, RDF.type, CRM.E55_Type))
    ctx.add((t, RDFS.label, Literal(str(label))))
    ctx.add((t, CRM.P127_has_broader_term, top))
    ctx.add((top, RDF.type, CRM.E55_Type))
    ctx.add((top, RDFS.label, Literal(SCHEMES[scheme])))
    return t


def typed_literal(value: Any) -> Literal:
    """A value as a typed literal: a number, a boolean, a text; an object or
    a list as ``rdf:JSON``."""
    if isinstance(value, (dict, list, tuple)):
        return Literal(json.dumps(value, ensure_ascii=False, sort_keys=False), datatype=RDF.JSON)
    if isinstance(value, bool):
        return Literal(value, datatype=XSD.boolean)
    if isinstance(value, int):
        return Literal(value, datatype=XSD.integer)
    if isinstance(value, float):
        return Literal(value, datatype=XSD.double)
    return Literal(str(value))


def literal_value(lit: Any) -> Any:
    """The inverse of :func:`typed_literal`."""
    if not isinstance(lit, Literal):
        return None
    if lit.datatype == RDF.JSON:
        try:
            return json.loads(str(lit))
        except ValueError:
            return str(lit)
    if lit.datatype in (XSD.boolean, XSD.integer, XSD.double, XSD.decimal, XSD.float, XSD.int, XSD.long):
        v = lit.toPython()
        return v if not isinstance(v, Literal) else str(lit)
    return str(lit)


def _num(v: float) -> str:
    f = float(v)
    return repr(0.0 if f == 0 else f)


def _unit_iri(unit: str, ctx) -> URIRef:
    from .rdf_exporter import MEASURE_UNIT_IRI, _iri_local
    iri = MEASURE_UNIT_IRI.get(unit) or S3D[f"unit_{_iri_local(unit)}"]
    ctx.add((iri, RDF.type, CRM.E58_Measurement_Unit))
    ctx.add((iri, RDFS.label, Literal(unit)))
    return iri


# ── export ───────────────────────────────────────────────────────────────────

#: the keys of an extractor said by the paths above, or not the tool's own
_MAPPED = frozenset({"point_type", "purpose", "x", "y", "z", "read_value", "read_unit", "read_at",
                     "author", "source", "url", "name", "description"})


@lru_cache(maxsize=1)
def _declared_extractor_keys() -> frozenset:
    """The fields the node datamodel declares on an extractor (act_start,
    em_kind, landmark…): they have their own road (or none), never the tool's
    note."""
    import pathlib
    path = pathlib.Path(__file__).resolve().parents[1] / "JSON_config" / "s3Dgraphy_node_datamodel.json"
    try:
        dm = json.loads(path.read_text(encoding="utf-8"))
        return frozenset(dm["paradata_nodes"]["ParadataNode"]["subtypes"]["ExtractorNode"]["properties"])
    except (OSError, ValueError, KeyError, TypeError):
        return frozenset()


def tool_attributes(node: Any) -> Dict[str, Any]:
    """The tool's own attributes of a proxy's extractor (one with a
    ``point_type`` or a ``purpose``): what no path above says."""
    if not (_value(node, "point_type") or _value(node, "purpose")):
        return {}
    from ..crdt import META_KEYS
    skip = _MAPPED | _declared_extractor_keys() | set(META_KEYS)
    out: Dict[str, Any] = {}
    for src in (getattr(node, "data", None), getattr(node, "attributes", None)):
        if isinstance(src, dict):
            for k, v in src.items():
                if k not in skip and not str(k).startswith("_") and v is not None:
                    out[str(k)] = v
    return out


def emit_technique(node: Any, node_iri: URIRef, ctx) -> None:
    purpose = _value(node, "purpose")
    if purpose:
        ctx.add((node_iri, CRM.P32_used_general_technique, _type_iri("technique", purpose, ctx)))


def emit_extractor(graph: Any, node: Any, node_iri: URIRef, node_iri_of, ctx) -> None:
    """An extractor's role, technique, the place it read in the scene and its
    reading of a property."""
    role = _value(node, "point_type")
    if role:
        ctx.add((node_iri, CRM.P2_has_type, _type_iri("point_role", role, ctx)))
    emit_technique(node, node_iri, ctx)
    xyz = [_value(node, k) for k in ("x", "y", "z")]
    try:
        x, y, z = (float(c) for c in xyz)
    except (TypeError, ValueError):
        x = None
    if x is not None:
        place = URIRef(f"{node_iri}/scene_point")
        ctx.add((node_iri, CRM.P67_refers_to, place))
        ctx.add((place, RDF.type, CRM.E53_Place))
        wkt = f"<{EM.LocalSceneFrame}> POINT Z ({_num(x)} {_num(z)} {_num(-y)})"
        ctx.add((place, CRM.P168_place_is_defined_by, Literal(wkt, datatype=GEO.wktLiteral)))
    tool = tool_attributes(node)
    if tool:
        proc = URIRef(f"{node_iri}/procedure")
        ctx.add((node_iri, CRM.P33_used_specific_technique, proc))
        ctx.add((proc, RDF.type, CRM.E29_Design_or_Procedure))
        ctx.add((proc, CRM.P3_has_note, Literal(json.dumps(tool, ensure_ascii=False, default=str),
                                                 datatype=RDF.JSON)))
    data = getattr(node, "data", None) or {}
    if "read_value" not in data and not data.get("read_at"):
        return
    prop_id = next((e.edge_target for e in graph.edges
                    if e.edge_source == node.node_id and e.edge_type == "extracted_from"
                    and getattr(graph.find_node_by_id(e.edge_target), "node_type", None) == "property"), None)
    belief = URIRef(f"{node_iri}/belief")
    if "read_value" in data and data["read_value"] is not None:
        i17 = URIRef(f"{node_iri}/read_value")
        ctx.add((belief, CRMINF.J4_that, i17))
        ctx.add((i17, RDF.type, CRMINF["I17_One-Proposition_Set"]))
        if prop_id:
            ctx.add((i17, CRMINF.J30_has_domain, node_iri_of(prop_id)))
        ctx.add((i17, CRMINF.J32_has_property_type, CRM.P90_has_value))
        ctx.add((i17, CRMINF.J31_has_range, typed_literal(data["read_value"])))
    unit = str(data.get("read_unit") or "").strip()
    if unit:
        i17 = URIRef(f"{node_iri}/read_unit")
        ctx.add((belief, CRMINF.J4_that, i17))
        ctx.add((i17, RDF.type, CRMINF["I17_One-Proposition_Set"]))
        if prop_id:
            ctx.add((i17, CRMINF.J30_has_domain, node_iri_of(prop_id)))
        ctx.add((i17, CRMINF.J32_has_property_type, CRM.P91_has_unit))
        ctx.add((i17, CRMINF.J31_has_range, _unit_iri(unit, ctx)))
    when = data.get("read_at")
    if when:
        ts = URIRef(f"{node_iri}/read_at")
        ctx.add((node_iri, CRM["P4_has_time-span"], ts))
        ctx.add((ts, RDF.type, CRM["E52_Time-Span"]))
        ctx.add((ts, CRM.P82_at_some_time_within, Literal(str(when))))


def _family_members(graph: Any, combiner_id: str) -> Dict[str, Dict[str, List[Tuple[int, str]]]]:
    """{family: {quale: [(order, property id)]}} of the parameters and
    descriptors whose provenance is this combiner."""
    out: Dict[str, Dict[str, List[Tuple[int, str]]]] = {}
    for e in graph.edges:
        if e.edge_target != combiner_id or e.edge_type != "has_data_provenance":
            continue
        p = graph.find_node_by_id(e.edge_source)
        if getattr(p, "node_type", None) != "property":
            continue
        quale = getattr(p, "property_type", None)
        d = getattr(p, "data", None) or {}
        fam = d.get("family")
        if quale not in PARAM_QUALIA or not fam:
            continue
        order = d.get("order")
        out.setdefault(str(fam), {}).setdefault(quale, []).append(
            (order if isinstance(order, int) and order >= 0 else None, p.node_id))
    return out


def emit_combiner(graph: Any, node: Any, node_iri: URIRef, node_iri_of, ctx) -> None:
    """A combiner's technique and, per family, the procedure its parameters
    set and the description its descriptors give, in their order."""
    emit_technique(node, node_iri, ctx)
    for fam, by_quale in sorted(_family_members(graph, node.node_id).items()):
        proc = URIRef(f"{node_iri}/procedure/{_slug(fam)}")
        ctx.add((node_iri, CRM.P33_used_specific_technique, proc))
        ctx.add((proc, RDF.type, CRM.E29_Design_or_Procedure))
        ctx.add((proc, RDF.type, RDF.Seq))
        ctx.add((proc, CRM.P2_has_type, _type_iri("computation_family", fam, ctx)))
        for quale, container in (("computation_parameter", proc),
                                 ("computation_descriptor", URIRef(f"{node_iri}/description/{_slug(fam)}"))):
            members = by_quale.get(quale) or []
            if not members:
                continue
            if container is not proc:
                ctx.add((container, RDF.type, CRM.E73_Information_Object))
                ctx.add((container, RDF.type, RDF.Seq))
                ctx.add((container, CRM.P67_refers_to, proc))
            taken = {o for o, _ in members if o is not None}
            nxt = (max(taken) + 1) if taken else 0
            for order, pid in sorted(members, key=lambda m: (m[0] is None, m[0] or 0, m[1])):
                if order is None:       # no order written: after the others
                    order, nxt = nxt, nxt + 1
                ctx.add((container, RDF[f"_{order + 1}"], node_iri_of(pid)))
                if container is proc:
                    ctx.add((proc, CRM.P69_has_association_with, node_iri_of(pid)))


def emit_parameter(node: Any, node_iri: URIRef, ctx) -> None:
    """A parameter's origin (and its note, what was remembered, the
    calibration): the attribute assignment that set its value."""
    d = getattr(node, "data", None) or {}
    origin = d.get("origin")
    note = d.get("note")
    extras = {k: d[k] for k in ORIGIN_EXTRAS if d.get(k) is not None}
    if not (origin or note or extras):
        return
    a = URIRef(f"{node_iri}/assignment")
    ctx.add((a, RDF.type, CRM.E13_Attribute_Assignment))
    ctx.add((a, CRM.P140_assigned_attribute_to, node_iri))
    ctx.add((a, CRM.P177_assigned_property_of_type, CRM.P90_has_value))
    if origin:
        ctx.add((a, CRM.P2_has_type, _type_iri("parameter_origin", origin, ctx)))
    if note is not None:
        ctx.add((a, CRM.P3_has_note, Literal(str(note))))
    if extras:
        ctx.add((a, CRM.P3_has_note, Literal(json.dumps(extras, ensure_ascii=False), datatype=RDF.JSON)))


# ── import ───────────────────────────────────────────────────────────────────

def _scheme_label(store, t, scheme: str) -> Optional[str]:
    if (t, CRM.P127_has_broader_term, S3D[scheme]) not in store:
        return None
    lab = next(iter(store.objects(t, RDFS.label)), None)
    return str(lab) if lab is not None else None


def read_technique(store, ref) -> Dict[str, Any]:
    for t in sorted(store.objects(ref, CRM.P32_used_general_technique), key=str):
        lab = _scheme_label(store, t, "technique")
        if lab is not None:
            return {"purpose": lab}
    return {}


def _parse_point(wkt: str) -> Optional[List[float]]:
    m = re.search(r"POINT\s*Z\s*\(\s*([^\s)]+)\s+([^\s)]+)\s+([^\s)]+)\s*\)", wkt)
    if not m:
        return None
    try:
        return [float(m.group(i)) for i in (1, 2, 3)]
    except ValueError:
        return None


def read_extractor(store, ref) -> Dict[str, Any]:
    """The inverse of :func:`emit_extractor`: point_type, purpose, x/y/z and
    the reading (read_value, read_unit, read_at), into the extractor's data
    — where an em.json reader puts them."""
    out: Dict[str, Any] = {}
    for t in sorted(store.objects(ref, CRM.P2_has_type), key=str):
        lab = _scheme_label(store, t, "point_role")
        if lab is not None:
            out["point_type"] = lab
            break
    out.update(read_technique(store, ref))
    place = URIRef(f"{ref}/scene_point")
    if (ref, CRM.P67_refers_to, place) in store:
        wkt = next(iter(store.objects(place, CRM.P168_place_is_defined_by)), None)
        pt = _parse_point(str(wkt)) if wkt is not None else None
        if pt:
            gx, gy, gz = pt
            out["x"], out["y"], out["z"] = gx, (0.0 - gz) if gz else 0.0, gy
    proc = URIRef(f"{ref}/procedure")
    if (ref, CRM.P33_used_specific_technique, proc) in store:
        for note in store.objects(proc, CRM.P3_has_note):
            if isinstance(note, Literal) and note.datatype == RDF.JSON:
                try:
                    tool = json.loads(str(note))
                except ValueError:
                    continue
                if isinstance(tool, dict):
                    for k, v in tool.items():
                        out.setdefault(k, v)
    belief = URIRef(f"{ref}/belief")
    rv = URIRef(f"{ref}/read_value")
    if (belief, CRMINF.J4_that, rv) in store:
        lit = next(iter(store.objects(rv, CRMINF.J31_has_range)), None)
        if lit is not None:
            out["read_value"] = literal_value(lit)
    ru = URIRef(f"{ref}/read_unit")
    if (belief, CRMINF.J4_that, ru) in store:
        u = next(iter(store.objects(ru, CRMINF.J31_has_range)), None)
        lab = next(iter(store.objects(u, RDFS.label)), None) if u is not None else None
        if lab is not None:
            out["read_unit"] = str(lab)
    ts = URIRef(f"{ref}/read_at")
    if (ref, CRM["P4_has_time-span"], ts) in store:
        when = next(iter(store.objects(ts, CRM.P82_at_some_time_within)), None)
        if when is not None:
            out["read_at"] = str(when)
    return out


def read_parameter(store, ref, quale: Optional[str]) -> Dict[str, Any]:
    """The inverse of :func:`emit_combiner` / :func:`emit_parameter` for one
    parameter or descriptor: family, key, order, origin and its companions,
    the typed value."""
    out: Dict[str, Any] = {}
    if quale not in PARAM_QUALIA:
        return out
    for s, p in store.subject_predicates(ref):
        m = _RDF_N.match(str(p))
        if not m:
            continue
        proc = s
        if (s, RDF.type, CRM.E73_Information_Object) in store:
            proc = next(iter(store.objects(s, CRM.P67_refers_to)), None)
        fam = None
        if proc is not None:
            for t in store.objects(proc, CRM.P2_has_type):
                fam = _scheme_label(store, t, "computation_family") or fam
        if fam is None:
            continue
        out["family"] = fam
        out["order"] = int(m.group(1)) - 1
        lab = next(iter(store.objects(ref, RDFS.label)), None)
        if lab is not None:
            out["key"] = str(lab)
        break
    a = URIRef(f"{ref}/assignment")
    if (a, CRM.P140_assigned_attribute_to, ref) in store:
        for t in store.objects(a, CRM.P2_has_type):
            lab = _scheme_label(store, t, "parameter_origin")
            if lab is not None:
                out["origin"] = lab
        for note in store.objects(a, CRM.P3_has_note):
            if isinstance(note, Literal) and note.datatype == RDF.JSON:
                try:
                    out.update(json.loads(str(note)))
                except ValueError:
                    pass
            else:
                out["note"] = str(note)
    lits = [o for o in store.objects(ref, CRM.P90_has_value) if isinstance(o, Literal)]
    if lits:
        out["value"] = literal_value(lits[0])
    return out


def is_minted(iri: str) -> bool:
    """A resource this module mints under a node (never a node itself)."""
    return bool(re.search(r"/(scene_point|read_value|read_unit|read_at|assignment|procedure)$", iri)
                or re.search(r"/(procedure|description)/[^/]+$", iri))


def unit_label(store, ref) -> Optional[str]:
    """A property's unit, from its ``crm:P91_has_unit`` (the E58's label)."""
    for u in store.objects(ref, CRM.P91_has_unit):
        lab = next(iter(store.objects(u, RDFS.label)), None)
        if lab is not None:
            return str(lab)
    return None


__all__ = ["tool_attributes", "emit_extractor", "emit_combiner", "emit_parameter", "emit_technique",
           "read_extractor", "read_parameter", "read_technique", "unit_label",
           "typed_literal", "literal_value", "is_minted", "SCHEMES"]
