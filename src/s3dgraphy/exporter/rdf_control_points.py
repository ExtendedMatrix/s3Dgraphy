"""The control points of a set, and a reference system as a type, in RDF — with
the terms CIDOC already has (MICRO-CAP2, E.D. 27 and 28 Dec 2026).

No term is minted. Every one below was measured on the official files (CIDOC
CRM 7.1.3, CRMgeo 2.0.1, CRMsci 3.2) and on GeoSPARQL 1.1.

==========================  ==================================================
what (em.json)              RDF
==========================  ==================================================
a point of ``points``       ``<set> crm:P67_refers_to <set>/point/<n>`` (E53
                            Place, ``rdfs:label`` the point's ``id``), n its
                            place in the list, from 1: two points may have the
                            same label
its ``world``               ``crm:P168_place_is_defined_by "<CRS IRI> POINT Z
                            (x y z)"^^geo:wktLiteral``, the numbers in the
                            order of the EPSG register, said on the place by
                            ``dcterms:conformsTo`` (:mod:`.rdf_geometry`,
                            MICRO-CRS2). When the set has no EPSG code
                            the literal is a plain text, ``"POINT Z (x y
                            z)"``: a ``geo:wktLiteral`` with no IRI would mean
                            WGS 84
the rest of the point       ``crm:P3_has_note`` one ``rdf:JSON`` object
(``observations``,          (the photographs by name: never a private path)
``excluded``, ``local``…)
``crs`` of the set          ``<set> crm:P67_refers_to <CRS>`` (``crmgeo:SP4``,
                            ``rdfs:label`` the code): the IRI the OGC
                            publishes for an EPSG code, a blank node with its
                            name for any other. None: nothing is written
``control``, ``accuracy_m`` ``<set> crm:P3_has_note`` one ``rdf:JSON`` object,
                            only when declared
who measured, and when      only when BOTH are known: the measuring act of the
                            survey the set is linked to (``topographic``,
                            ``gnss_survey``) is also a
                            ``crmsci:S23_Position_Determination``, with
                            ``crmsci:O30_determined_position`` each point
an EPSG code as a type      ``crm:P2_has_type <CRS IRI>``, a ``crm:E55_Type``
(``geo_position.epsg``,     labelled «EPSG:3844»; a code that is not EPSG is a
``crs`` of a measure)       blank E55 with its text, no IRI made up
==========================  ==================================================

The points carry no ``dcterms:identifier``: a reader never takes them for nodes.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional

from rdflib import BNode, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS

from ..geometry.wkt import EPSG_PREFIX, WktError, crs_of_iri, position_to_wkt, wkt_point
from .rdf_geometry import GEO, emit_wkt, graph_order
from ..editorial import is_revision

CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
CRMGEO = Namespace("http://www.cidoc-crm.org/extensions/crmgeo/")
CRMSCI = Namespace("http://www.cidoc-crm.org/extensions/crmsci/")

#: what a set says of itself beside its points and its system
SET_KEYS = ("control", "accuracy_m")
_PRIVATE = re.compile(r"^(?:[/\\~]|[A-Za-z]:[/\\]|[A-Za-z][A-Za-z0-9+.-]*://)")


# ── a reference system ───────────────────────────────────────────────────────

def crs_code(value: Any) -> Optional[str]:
    """``3844``, ``"3844"``, ``"epsg:3844"`` → ``"EPSG:3844"``; any other text
    as it is written; nothing → None."""
    text = str(value if value is not None else "").strip()
    m = re.fullmatch(r"(?i)(?:epsg:\s*)?(\d+)", text)
    if m:
        return f"EPSG:{int(m.group(1))}" if int(m.group(1)) else None
    return text or None


def epsg_iri(code: Optional[str]) -> Optional[URIRef]:
    """The IRI the OGC register publishes for an EPSG code, None for the rest."""
    m = re.fullmatch(r"EPSG:(\d+)", code or "")
    return URIRef(EPSG_PREFIX + m.group(1)) if m else None


def _system(code: str, cls: URIRef, ctx):
    ref = epsg_iri(code) or BNode()
    ctx.add((ref, RDF.type, cls))
    ctx.add((ref, RDFS.label, Literal(code)))
    return ref


def emit_crs_type(subject: URIRef, value: Any, ctx) -> None:
    """``subject crm:P2_has_type`` the reference system, an E55."""
    code = crs_code(value)
    if code:
        ctx.add((subject, CRM.P2_has_type, _system(code, CRM.E55_Type, ctx)))


def _code_of(store, ref) -> Optional[str]:
    if isinstance(ref, URIRef):
        return crs_of_iri(str(ref)) if str(ref).startswith(EPSG_PREFIX) else None
    if isinstance(ref, BNode):
        label = next(iter(store.objects(ref, RDFS.label)), None)
        return str(label) if label is not None else None
    return None


def read_crs_type(store, subject) -> Optional[str]:
    """The inverse of :func:`emit_crs_type`; also the text «EPSG:3844» that the
    files written before 28 Dec 2026 carry on the same property."""
    types = sorted(store.objects(subject, CRM.P2_has_type), key=str)
    for t in types:
        code = _code_of(store, t)
        if code:
            return code
    for t in types:
        if isinstance(t, Literal) and str(t).upper().startswith("EPSG:"):
            return str(t)
    return None


# ── export ───────────────────────────────────────────────────────────────────

def _file_name(path: Any) -> str:
    """A photograph as it leaves: a private address (absolute, or with a
    scheme) keeps its last part only."""
    text = str(path)
    return re.split(r"[/\\]", text.rstrip("/\\"))[-1] if _PRIVATE.match(text) else text


def _rest(point: Dict[str, Any]) -> Dict[str, Any]:
    out = {k: v for k, v in point.items() if k not in ("id", "world") and v not in (None, [])}
    if out.get("image"):
        out["image"] = _file_name(out["image"])
    if out.get("observations"):
        out["observations"] = [{**o, "image": _file_name(o.get("image"))}
                               for o in out["observations"]]
    return out


def _json(value: Any) -> Literal:
    return Literal(json.dumps(value, ensure_ascii=False, sort_keys=True), datatype=RDF.JSON)


def _emit_position(place: URIRef, world, code: Optional[str], ctx, report) -> Literal:
    text = position_to_wkt(world, code)
    if epsg_iri(code) is not None:
        return emit_wkt(place, CRM.P168_place_is_defined_by, text, ctx, report)
    where = Literal(text.split("> ", 1)[1])
    ctx.add((place, CRM.P168_place_is_defined_by, where))
    return where


def emit_control_set(graph: Any, node: Any, node_iri: URIRef, node_iri_of, ctx,
                     report=None) -> None:
    """The points of a GCPSetNode, their system, and the act that measured
    them when it is known."""
    data = getattr(node, "data", None) or {}
    code = crs_code(data.get("crs"))
    if code:
        ctx.add((node_iri, CRM.P67_refers_to,
                 _system(code, CRMGEO.SP4_Spatial_Coordinate_Reference_System, ctx)))
    said = {k: data[k] for k in SET_KEYS if data.get(k) is not None}
    if said:
        ctx.add((node_iri, CRM.P3_has_note, _json(said)))
    positions = []
    for n, point in enumerate(data.get("points") or [], 1):
        place = URIRef(f"{node_iri}/point/{n}")
        ctx.add((node_iri, CRM.P67_refers_to, place))
        ctx.add((place, RDF.type, CRM.E53_Place))
        ctx.add((place, RDFS.label, Literal(str(point.get("id")))))
        try:
            positions.append(_emit_position(place, point.get("world"), code, ctx, report))
        except WktError:        # not three numbers: no position is asserted
            pass
        rest = _rest(point)
        if rest:
            ctx.add((place, CRM.P3_has_note, _json(rest)))
    for act in _measuring_acts(graph, node.node_id):
        ctx.add((node_iri_of(act), RDF.type, CRMSCI.S23_Position_Determination))
        for where in positions:
            ctx.add((node_iri_of(act), CRMSCI.O30_determined_position, where))


def _measuring_acts(graph: Any, set_id: str):
    """The acts that measured the points: a digital measurement (crmdig:D11,
    as its kind declares) that output the survey the set is linked to, with a
    person as its author AND a date. A project file read by an importer
    (``local_import``) measured nothing."""
    from ..utils.utils import get_dtc_kind_mapping
    files = {e.edge_target for e in graph.edges
             if e.edge_source == set_id and e.edge_type == "has_linked_resource"}
    if not files:
        return []
    found = set()
    for e in graph.edges:
        if e.edge_type != "dtc_had_output" or e.edge_target not in files:
            continue
        act = graph.find_node_by_id(e.edge_source)
        data = getattr(act, "data", None) or {}
        if getattr(act, "node_type", None) != "dtc_acquisition" or not data.get("date"):
            continue
        if "D11_" not in json.dumps(get_dtc_kind_mapping(data.get("dtc_kind")) or {}):
            continue
        if any(a.edge_type == "has_author" and a.edge_source == act.node_id and not is_revision(a)
               and type(graph.find_node_by_id(a.edge_target)).__name__ == "AuthorNode"
               for a in graph.edges):
            found.add(act.node_id)
    return sorted(found)


# ── import ───────────────────────────────────────────────────────────────────

def _note(store, ref) -> Dict[str, Any]:
    for note in store.objects(ref, CRM.P3_has_note):
        if isinstance(note, Literal) and note.datatype == RDF.JSON:
            try:
                value = json.loads(str(note))
            except ValueError:
                continue
            if isinstance(value, dict):
                return value
    return {}


def read_control_set(store, ref, warn=lambda text: None, doubt=None) -> Dict[str, Any]:
    """The inverse of :func:`emit_control_set`: ``points`` in their order,
    ``crs``, ``control``, ``accuracy_m``. A point that cannot be read is said
    (``warn``), never dropped in silence; ``doubt`` as in
    :func:`.rdf_geometry.graph_order`."""
    out: Dict[str, Any] = {k: v for k, v in _note(store, ref).items() if k in SET_KEYS}
    prefix = f"{ref}/point/"
    places = []
    for o in store.objects(ref, CRM.P67_refers_to):
        if (o, RDF.type, CRMGEO.SP4_Spatial_Coordinate_Reference_System) in store:
            code = _code_of(store, o)
            if code:
                out["crs"] = code
        elif str(o).startswith(prefix) and str(o)[len(prefix):].isdigit():
            places.append((int(str(o)[len(prefix):]), o))
    points = []
    for _n, place in sorted(places):
        where = next(iter(store.objects(place, CRM.P168_place_is_defined_by)), None)
        label = next(iter(store.objects(place, RDFS.label)), None)
        try:
            world = wkt_point(graph_order(store, place, str(where or ""), doubt))[1]
        except (WktError, ValueError):
            world = []
        if len(world) != 3 or label is None:
            warn(f"control point {label or place}: its position is not readable ({where!r})")
            continue
        points.append({"observations": [], **_note(store, place), "id": str(label), "world": world})
    if points:
        out["points"] = points
    return out


__all__ = ["crs_code", "epsg_iri", "emit_crs_type", "read_crs_type", "emit_control_set",
           "read_control_set"]
