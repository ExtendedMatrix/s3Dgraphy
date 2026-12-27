"""When a model may enter the Space — one judge (MICRO-COL1, E.D. 26 Dec 2026,
23:05, confirmed 27 Dec 2026, 00:12).

The rule, in E.D.'s words: a model whose metric and position are wrong is not
shown — it stays a document; it is corrected first, and then it enters as a
representation model. The exception: in a study that is not georeferenced one
works in a LOCAL system, and that is legitimate.

So the answer depends on two things, the placement and the study:

* **a georeferenced study** (:func:`s3dgraphy.api.georeference_state` is
  ``declared``): all four components measured — scale, levelling,
  orientation, position, each ``control`` or ``prior``;
* **a study that is not georeferenced** (``undeclared``, or the
  ``legacy_default`` «WGS84 at 0,0» nobody said): the SCALE and the LEVELLING
  measured — a model with no scale is in no system, and one that does not know
  which way is up lies in none either; the orientation and the position
  measured, or DECLARED ``arbitrary`` (a local frame is a statement; «I don't
  know» is not one).

A placement by hand is a measure (``prior``) when whoever made it declares
what it rests on. A model admitted in a local system is NOT «placed»
(:func:`s3dgraphy.photogrammetry.is_placed` keeps its meaning: four
measured): it is «in a local system».

Three answers, not two:

* ``admitted`` — the model may be shown;
* ``refused`` — it may not: the components missing, each with its reason;
* ``unsaid`` — a model with NO registration transform at all is not judged:
  the representation models placed in Blender (Templu Mare, the Basilica)
  carry their placement in the mesh, and whoever draws keeps showing them.

When a study becomes georeferenced after its models were placed locally, the
local placements are SIGNALLED, they do not vanish by themselves: reading a
model in force, a placement the local rule admits in a georeferenced study is
``admitted`` with the signal ``local_in_georeferenced_study``. A NEW placement
(the one :func:`promote_model_to_rm` is about to write) is judged by the
study's rule as it is now.

A sensor said on a component it does not measure (``three_point_level``,
the levelling's, on the scale — MICRO-COL2) changes nothing in the answer:
the prior is still a prior, and the answer carries the signal
``sensor_not_for_component``.

A reading: nothing is written. The terms of the origins are em-placement's
(:class:`s3dgraphy.nodes.georeferencing_node.RegistrationTransformNode`).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..nodes.georeferencing_node import RegistrationTransformNode

#: the three answers
ADMITTED, REFUSED, UNSAID = "admitted", "refused", "unsaid"
VERDICTS = (ADMITTED, REFUSED, UNSAID)
#: the two systems a study works in
GEOREFERENCED, LOCAL = "georeferenced", "local"
SYSTEMS = (GEOREFERENCED, LOCAL)
#: what an admitted placement is: four measured, or a local one
PLACED, IN_LOCAL_SYSTEM = "placed", "local"

#: the components that must be MEASURED in a local system
LOCAL_MEASURED = ("scale", "levelling")
#: the components a local system may declare ``arbitrary``
LOCAL_DECLARABLE = ("orientation", "position")

_MEASURED = RegistrationTransformNode.MEASURED_ORIGINS
_ARBITRARY = RegistrationTransformNode.SCALE_ARBITRARY
_COMPONENTS = RegistrationTransformNode.COMPONENTS
_SENSOR_COMPONENTS = RegistrationTransformNode.SENSOR_COMPONENTS

_WHY = {
    ("scale", LOCAL): "a model with no measured scale is in no system",
    ("levelling", LOCAL): "a model that does not know which way is up lies in no system",
    ("orientation", LOCAL): "declare it measured or arbitrary: «I don't know» is not a local frame",
    ("position", LOCAL): "declare it measured or arbitrary: «I don't know» is not a local frame",
}


def study_system(graph: Any) -> Dict[str, Any]:
    """The system the study works in: ``{system, state, epsg}`` —
    ``georeferenced`` when :func:`s3dgraphy.api.georeference_state` is
    ``declared``, otherwise ``local`` (``undeclared``, and the
    ``legacy_default`` «WGS84 at 0,0» that nobody said, which is reported in
    ``state``)."""
    from ..api import _geo_anchor, georeference_state
    state = georeference_state(graph)
    return {"system": GEOREFERENCED if state == "declared" else LOCAL,
            "state": state, "epsg": _geo_anchor(graph)["epsg"]}


def _origins_of(graph: Any, transform: Any) -> Dict[str, Optional[str]]:
    """The four origins: read on the graph when the transform is in it (the
    shape of a transform written before the declarations counts), else the
    transform's own declarations."""
    from .delta import _node, placement_origins_of
    node_id = getattr(transform, "node_id", None)
    if node_id and _node(graph, node_id) is not None:
        return placement_origins_of(graph, node_id)
    return dict(transform.origins)


def _sensors_of(transform: Any) -> Dict[str, str]:
    """The sensor said for each prior: the node's, else its ``data``."""
    said = getattr(transform, "sensors", None)
    if isinstance(said, dict):
        return dict(said)
    data = getattr(transform, "data", None) or {}
    return {c: str(data[f"{c}_sensor"]) for c in _COMPONENTS
            if data.get(f"{c}_sensor")}


def _sensor_signals(transform: Any) -> List[Dict[str, Any]]:
    """A sensor said on a component it does not measure (MICRO-COL2:
    ``three_point_level`` is the levelling's): the prior stays a prior, the
    answer does not change, and it is signalled."""
    out: List[Dict[str, Any]] = []
    for component, sensor in sorted(_sensors_of(transform).items()):
        allowed = _SENSOR_COMPONENTS.get(sensor)
        if allowed is not None and component not in allowed:
            out.append({"code": "sensor_not_for_component",
                        "component": component, "sensor": sensor,
                        "measures": list(allowed)})
    return out


def _missing(origins: Dict[str, Optional[str]], system: str) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for c in _COMPONENTS:
        o = origins.get(c)
        if o in _MEASURED:
            continue
        if system == LOCAL and c in LOCAL_DECLARABLE and o == _ARBITRARY:
            continue
        if system == GEOREFERENCED:
            why = ("in a georeferenced study every component is measured "
                   "(control or prior)")
        else:
            why = _WHY[(c, LOCAL)]
        out.append({"component": c, "origin": o, "why": why})
    return out


def _sentence(verdict: str, system: Dict[str, Any], missing: List[Dict[str, Any]],
              placement: Optional[str], signals: List[Dict[str, Any]]) -> str:
    where = (f"a georeferenced study (EPSG:{system['epsg']})"
             if system["system"] == GEOREFERENCED
             else "a local system (the study is not georeferenced)")
    if verdict == UNSAID:
        return ("no registration transform: the placement is not said here "
                "(it is in the mesh), and it is not judged")
    if verdict == REFUSED:
        named = ", ".join(f"{m['component']} {m['origin'] or 'not declared'}"
                          for m in missing)
        rule = ("all four components measured (control or prior)"
                if system["system"] == GEOREFERENCED else
                "scale and levelling measured, orientation and position "
                "measured or declared arbitrary")
        return (f"not measured enough to enter the Space in {where}: {named}. "
                f"Here it takes {rule}")
    text = ("placed: the four components measured" if placement == PLACED
            else "in a local system: scale and levelling measured")
    text += f", in {where}"
    if signals:
        text += (". The study is georeferenced now and this placement is "
                 "local: it is signalled, to be placed again")
    return text


def space_admission(graph: Any, model_id: Optional[str] = None, *,
                    transform: Optional[RegistrationTransformNode] = None
                    ) -> Dict[str, Any]:
    """May this model enter the Space? (MICRO-COL1, the one judge.)

    With ``transform``: a NEW placement about to be written (the promotion),
    judged by the rule of the study as it is now. Without: the placement IN
    FORCE of ``model_id`` (a 3D resource, or a representation model — read on
    the RM, then on its 3D resources; :func:`s3dgraphy.geometry.registration.
    registration_of`).

    Returns ``{verdict, system, state, epsg, placement, origins, missing
    [{component, origin, why}], signals [{code, …}], transform_id,
    message}``. ``verdict`` is ``admitted``, ``refused`` or ``unsaid`` (no
    registration transform at all: not judged, keep showing it);
    ``placement`` ``placed`` (four measured) or ``local`` (admitted in a
    local system) when admitted. A reading: the graph is not touched.
    """
    system = study_system(graph)
    out: Dict[str, Any] = {"verdict": UNSAID, "system": system["system"],
                           "state": system["state"], "epsg": system["epsg"],
                           "placement": None,
                           "origins": {c: None for c in _COMPONENTS},
                           "missing": [], "signals": [], "transform_id": None}
    reading = transform is None
    if reading:
        transform = _in_force_of(graph, model_id) if model_id else None
    if transform is None:
        out["message"] = _sentence(UNSAID, system, [], None, [])
        return out
    origins = (_origins_of(graph, transform) if reading
               else dict(transform.origins))
    out["origins"] = origins
    out["transform_id"] = getattr(transform, "node_id", None)
    if all(origins.get(c) in _MEASURED for c in _COMPONENTS):
        out.update(verdict=ADMITTED, placement=PLACED)
    else:
        local_missing = _missing(origins, LOCAL)
        if system["system"] == LOCAL:
            if local_missing:
                out.update(verdict=REFUSED, missing=local_missing)
            else:
                out.update(verdict=ADMITTED, placement=IN_LOCAL_SYSTEM)
        elif reading and not local_missing:
            # placed locally, and the study has been georeferenced since (or
            # was written so by hand): signalled, never hidden by itself
            out.update(verdict=ADMITTED, placement=IN_LOCAL_SYSTEM)
            out["signals"].append({
                "code": "local_in_georeferenced_study",
                "components": [c for c in LOCAL_DECLARABLE
                               if origins.get(c) not in _MEASURED]})
        else:
            out.update(verdict=REFUSED,
                       missing=_missing(origins, GEOREFERENCED))
    if system["state"] == "legacy_default":
        out["signals"].append({"code": "legacy_default_frame"})
    off = _sensor_signals(transform)
    out["signals"].extend(off)
    out["message"] = _sentence(out["verdict"], system, out["missing"],
                               out["placement"],
                               [s for s in out["signals"]
                                if s["code"] == "local_in_georeferenced_study"])
    for s in off:
        out["message"] += (f". The {s['component']} says it rests on "
                           f"{s['sensor']}, which measures the "
                           f"{' and the '.join(s['measures'])}: signalled")
    return out


def _in_force_of(graph: Any, model_id: str) -> Any:
    """The placement in force of a model: on the node itself (a resource, its
    asset, its hats — :func:`registration_of`), else, for a representation
    model, on its 3D resources (the first that has one, in the file's order).
    ``None`` when nobody wrote a registration transform."""
    from ..geometry.registration import registration_of
    from .delta import EDGE_LINKED_RESOURCE, _edges, _node
    found, _where = registration_of(graph, model_id)
    if found is not None:
        return found
    for edge in _edges(graph):
        if (getattr(edge, "edge_type", None) == EDGE_LINKED_RESOURCE
                and getattr(edge, "edge_source", None) == model_id):
            target = _node(graph, edge.edge_target)
            if target is None:
                continue
            data = getattr(target, "data", None) or {}
            if data.get("url_type") not in (None, "3d_model") and \
                    data.get("resource_type") not in ("3d_model",):
                continue
            found, _where = registration_of(graph, edge.edge_target)
            if found is not None:
                return found
    return None


__all__ = ["space_admission", "study_system", "VERDICTS", "SYSTEMS",
           "ADMITTED", "REFUSED", "UNSAID", "GEOREFERENCED", "LOCAL",
           "PLACED", "IN_LOCAL_SYSTEM", "LOCAL_MEASURED", "LOCAL_DECLARABLE"]
