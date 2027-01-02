"""No information in ``node.data``: it is a node or an edge (MICRO-PYA8).

The rule of E.D. (27 Nov and 29 Dec 2026): what SAYS something of the world —
an author, a date, a licence, an instrument, a place, a note — is a node of the
graph or an edge, never nested in ``data``. In ``data`` stay the technical keys
and the node elements the datamodel declares.

The library itself used to write 44 such keys. Three things are here, so that
nobody else has to know where a fact went:

* **the writers** — :func:`set_author`, :func:`sign_new`, :func:`sign_check`, :func:`add_reviser`, :func:`set_date`, :func:`set_device`,
  :func:`set_license`, :func:`set_rights_holder`, :func:`set_record_field`,
  :func:`set_kind`, :func:`set_site_position`, :func:`set_qualifier`,
  :func:`add_software`: every importer and tool of the library goes through them;
* **the readers** — :func:`date_of`, :func:`record_field`,
  :func:`declared_horizon`, :func:`kind_of_entity`, :func:`site_position`,
  :func:`qualifier_of`, :func:`rights_holders`: the new form, then the old key;
* **the conversion** — :func:`migrate` brings a graph read from an older file to
  the new form, in place, idempotently; the em.json reader calls it.
  :func:`link_horizons` is its second half, on a container: only there are the
  horizons.

Nothing is lost: a value whose place is already taken by another value becomes a
working note about the node (:mod:`s3dgraphy.notes`), and is counted. The ids of
what is made are derived from the node and the value, so two people who open the
same old file make the same nodes.

======================  ==========================  ==============================
node                    key                         where it goes
======================  ==========================  ==============================
any that has_author     author                      has_author → AuthorNode
any that has_author     authorship.<box>            has_author of the NODES of
                                                    the record: who created one,
                                                    when not who it inherits; who
                                                    changed it, role revisore; a
                                                    model, a support; ai_assisted
AuthorNode              role                        attributes.role of has_author
DTC acquisition         agent, operator             has_author
DTC acquisition         camera, device, sensor      dtc_happened_on_device
DTC acquisition         date_first / taken_from,    data.act_start, data.act_end
                        date_last / taken_to
DTC acquisition         license                     has_license
DTC acquisition         rights_holder               crm:P105_right_held_by, from
                                                    what the acquisition gave
DTC acquisition         method; tool                data.technique; data.software
DTC process             tool                        data.software, a program;
                                                    data.act_name, an act
DTC process             software, the name of an    data.act_name; data.software
                        act (29-30 Dec 2026)        the program its source names
DTC process             performed_at; notes         data.date; the description
DocumentNode            date, year,                 has_property
                        absolute_time_start         absolute_time_start
EmbargoNode             until_date                  data.embargo_end
ExtractorNode           note                        CommentNode is_about
ExtractorNode           area_m2                     property area, read by it
FunctionalUnit, UT      declared_horizon            is_in_horizon (a link of the
                                                    container), else record_field
FunctionalUnit, UT      where, revision,            has_property record_field
                        declared_evidence,
                        alternative_reading
UT                      note                        CommentNode is_about
GraphNode               site_position               has_property absolute_position
HeritageEntityNode      entity_kind                 crm:P2_has_type → E55_Type
NarrativeNode           license                     has_license
PropertyNode            concept                     crm:P2_has_type → the node of
                                                    the term (:mod:`s3dgraphy.terms`)
PropertyNode            date                        act_start of its extractor
PropertyNode            natural                     property origin_type
PropertyNode            qualifier                   attributes.qualifier of
                                                    has_data_provenance
StudyNode               authors; date               has_author; has_property
                                                    absolute_time_start
======================  ==========================  ==============================
"""

from __future__ import annotations

import json
import re
import uuid
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from .editorial import REVISER, is_model, is_revision, says_author
from .resolvers.builtin_rules import authors_of

_NS = uuid.uuid5(uuid.NAMESPACE_URL, "https://w3id.org/em/data-to-nodes")

HORIZON_EDGE = "is_in_horizon"
RIGHT_HELD_BY = "crm:P105_right_held_by"
START = "absolute_time_start"
FIELD = "record_field"
#: the words of the Landscape Matrix table kept as read, on the row's node
RECORD_FIELDS = ("where", "declared_evidence", "revision", "alternative_reading")
QUALIFIERS = ("le", "ge", "approx", "range")


def _id(*parts: Any) -> str:
    return str(uuid.uuid5(_NS, "|".join(str(p) for p in parts)))


def _data(node: Any) -> Dict[str, Any]:
    d = getattr(node, "data", None)
    if not isinstance(d, dict):
        d = {}
        try:
            node.data = d
        except AttributeError:
            pass
    return d


def _empty(v: Any) -> bool:
    return v is None or v == "" or v == [] or v == {}


def _text(v: Any) -> str:
    if isinstance(v, str):
        return v.strip()
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False, sort_keys=True)
    return str(v)


def _out(graph: Any, node_id: str, edge_type: str) -> List[Any]:
    return list(graph.indices.edges_by_source_type.get((node_id, edge_type), []))


def _in(graph: Any, node_id: str, edge_type: str) -> List[Any]:
    return [e for e in graph.indices.edges_by_target.get(node_id, [])
            if e.edge_type == edge_type]


def _targets(graph: Any, node_id: str, edge_type: str) -> List[Any]:
    found = (graph.find_node_by_id(e.edge_target) for e in _out(graph, node_id, edge_type))
    return [n for n in found if n is not None]


def _link(graph: Any, a: str, edge_type: str, b: str) -> Any:
    """The edge a → b of this type: the one there, else a new one."""
    for e in _out(graph, a, edge_type):
        if e.edge_target == b:
            return e
    eid = f"{a}__{edge_type}__{b}"
    return graph.find_edge_by_id(eid) or graph.add_edge(eid, a, b, edge_type)


def _node_of(graph: Any, node: Any) -> Any:
    found = graph.find_node_by_id(node) if isinstance(node, str) else node
    if found is None:
        raise KeyError(f"no node {node!r} in this graph")
    return found


# ── who ──────────────────────────────────────────────────────────────────────

_AI = re.compile(r"^ai[._ -]|\b(claude|gpt|gemini|llama|mistral|copilot)\b", re.I)


def _people(who: Any) -> List[Tuple[Optional[str], Optional[str]]]:
    """``[(orcid, name)]`` of what somebody wrote as an author: an iD, a name,
    ``{id, label}``, a list. «A; B» are two; «A, B» are two only when each part
    is a whole name, because «Demetrescu, E.» is one."""
    from .editorial import normalize_orcid
    if _empty(who):
        return []
    if isinstance(who, (list, tuple)):
        return [p for w in who for p in _people(w)]
    if isinstance(who, dict):
        raw = who.get("id") or who.get("orcid")
        orcid = normalize_orcid(raw)
        name = _text(who.get("label") or who.get("name") or "") or (
            _text(raw) if raw and not orcid else None)
        return [(orcid, name)] if orcid or name else []
    text = _text(who)
    orcid = normalize_orcid(text) if re.fullmatch(
        r"(https?://(www\.)?orcid\.org/|orcid:)?\s*[0-9]{4}-?[0-9]{4}-?[0-9]{4}-?[0-9]{3}[0-9Xx]/?",
        text, re.I) else None
    if orcid:
        return [(orcid, None)]
    parts = [p.strip() for p in text.split(";") if p.strip()]
    if len(parts) > 1:
        return [p for t in parts for p in _people(t)]
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if len(parts) > 1 and all(" " in p or _AI.search(p) for p in parts):
        return [(None, p) for p in parts]
    return [(None, text)] if text else []


def ensure_author(graph: Any, orcid: Optional[str], name: Optional[str]) -> Any:
    """The AuthorNode of this person: the one with the same iD, else the only
    one with exactly this name, else a new one (id from the iD or the name, as
    :mod:`s3dgraphy.model_card` makes it). The iD may be written on the author or
    be its ``crm:E42_Identifier``: one person, one node (MICRO-SF253b)."""
    from .editorial import normalize_orcid
    from .model_card import stable_id
    from .nodes.author_node import AuthorAINode, AuthorNode
    from .person_identity import ID_RELATIONS, _fold, _names_of_author, persistent_ids
    known = graph.get_nodes_by_type("author") + graph.get_nodes_by_type("author_ai")
    if orcid:
        for n in known:
            if normalize_orcid(_data(n).get("orcid")) == orcid:
                return n
        for n in known:
            if any(_out(graph, n.node_id, rel) for rel in ID_RELATIONS) \
                    and f"orcid:{orcid}" in persistent_ids(graph, n):
                return n
    elif name:
        same = [n for n in known if _fold(name) in _names_of_author(n)]
        if len(same) == 1:
            return same[0]
    folded = " ".join((name or "").lower().split())
    node_id = stable_id("author", orcid or folded)
    there = graph.find_node_by_id(node_id)
    if there is not None:
        return there
    if name and not orcid and _AI.search(name):
        node = AuthorAINode(node_id, name=name, model=name)
    else:
        node = AuthorNode(node_id, name=name or orcid, orcid=orcid or "noorcid")
    if not orcid:
        node.data.pop("orcid", None)          # «no iD», said by the key being absent
    return graph.add_node(node)


def _author_ids(g: Any, who: Any) -> List[str]:
    """The author nodes of who is named, by id or as somebody wrote them."""
    known = g.find_node_by_id(who) if isinstance(who, str) else None
    if getattr(known, "node_type", None) in ("author", "author_ai"):
        return [known.node_id]
    return [ensure_author(g, o, n).node_id for o, n in _people(who)]


def ensure_ai_author(graph: Any, model: Any) -> Any:
    """The AuthorAINode of this model: the one that says it, else a new one. A
    mark that names no model has the one node of «a model, not said which»."""
    from .model_card import stable_id
    from .nodes.author_node import AuthorAINode
    model = _text(model or "")
    for n in graph.get_nodes_by_type("author_ai"):
        if model and model in (_data(n).get("model"), n.name):
            return n
    node_id = stable_id("author", f"ai|{model.lower()}")
    there = graph.find_node_by_id(node_id)
    if there is not None:
        return there
    node = AuthorAINode(node_id, name=model or "AI (model not recorded)", model=model)
    node.data.pop("orcid", None)
    return graph.add_node(node)


#: the roles of ``has_author`` beside a node that is not an act: whose it is, who
#: answers for it; and :data:`~s3dgraphy.editorial.REVISER`, who changed it
ROLE_AUTHOR, ROLE_RESPONSIBLE = "author", "responsible"


def _attribute(graph: Any, node_id: str, author_id: str, role: Optional[str] = None) -> None:
    """``has_author`` as an attribution. Between two nodes there is one edge: of
    who had only changed the node and is now its author, the author is said. A
    model is a support, said by its own type: its edge has no role."""
    edge = _link(graph, node_id, "has_author", author_id)
    if _is_model(graph, author_id):
        edge.attributes.pop("role", None)
        return
    if is_revision(edge):
        edge.attributes.pop("role")
    if role and not edge.attributes.get("role"):
        edge.attributes["role"] = role


def set_author(graph: Any, node: Any, who: Any, *, replace: bool = False,
               role: Optional[str] = None) -> List[str]:
    """What a source, or a person, DECLARES about whose this node is:
    ``has_author`` → an AuthorNode, one per person, written as declared; it takes
    the place of the author the node inherits. ``who`` an ORCID iD, a name,
    ``{id, label}`` or a list of them; the id of an author node of the graph too.
    ``replace`` takes the former authors away (not who changed the node, nor the
    models that helped): only for the explicit gesture of a person. ``role`` is written on the edge
    (:data:`ROLE_AUTHOR`, :data:`ROLE_RESPONSIBLE`). → the ids of the author nodes.

    Who signs what they do does not declare: :func:`sign_new` for the node they
    create, :func:`add_reviser` for the node of another they change."""
    node = _node_of(graph, node)
    found = _author_ids(graph, who)
    if replace and not all(_is_model(graph, a) for a in found):
        graph.remove_edges([e.edge_id for e in _out(graph, node.node_id, "has_author")
                            if e.edge_target not in found and says_author(graph, e)])
    for aid in found:
        _attribute(graph, node.node_id, aid)
        if role and not _is_model(graph, aid):
            _link(graph, node.node_id, "has_author", aid).attributes["role"] = role
    return found


def _is_model(graph: Any, author_id: str) -> bool:
    return is_model(graph.find_node_by_id(author_id))


def _support(graph: Any, node_id: str, ids: Iterable[str]) -> List[str]:
    """The models among ``ids`` written as supports; → the persons left."""
    persons = []
    for aid in ids:
        if _is_model(graph, aid):
            _attribute(graph, node_id, aid)
        else:
            persons.append(aid)
    return persons


def _persons(graph: Any, ids: Iterable[str]) -> List[str]:
    from .resolvers.builtin_rules import person_key
    return [person_key(graph.find_node_by_id(i)) for i in ids]


def sign_new(graph: Any, node: Any, who: Any, *, role: Optional[str] = None) -> List[str]:
    """Who CREATED this node (MICRO-SF253b, E.D. 30 Dec 2026): ``has_author`` only
    when it is not who the node inherits already; on a text of a model, who
    launched it always (MICRO-SF253f: there the inheritance stops). A model always, and as a support:
    the author stays the person who holds for the node (MICRO-SF253c). To be called
    when the node has its place: a property inherits from its unit once the unit
    ``has_property`` it. → the ids of the authors that hold now."""
    from .resolvers.builtin_rules import is_model_text
    node = _node_of(graph, node)
    found, said = _support(graph, node.node_id, _author_ids(graph, who)), authors_of(graph, node)
    own = said["explicit"] or is_model_text(node)     # a text of a model: nobody above covers it
    known = set(_persons(graph, said["explicit"] if is_model_text(node) else said["authors"]))
    new = set(_persons(graph, found))
    if found and (new - known if own else new != known):
        for aid, one in zip(found, _persons(graph, found)):
            if one not in known or not own:
                _attribute(graph, node.node_id, aid, role)
    return authors_of(graph, node)["authors"]


def sign_check(graph: Any, node: Any, who: Any) -> List[str]:
    """Who CHECKED the text of a model becomes a COAUTHOR of the node they checked
    (MICRO-SF253e, E.D. 1 Jan 2027, 08:35; corrects MICRO-SF253d): a model answers
    for nothing, a person does. ``has_author`` with the role ``author``, only when
    they are not an author of the node already, explicit or inherited. Who holds
    for the node stays beside them: an explicit edge takes the place of the
    inherited author, so the inherited persons are written too, except on a text
    of a model (MICRO-SF253f, E.D. 1 Jan 2027, 09:10): there the inheritance had
    stopped, the authors were the model and who launched it (an edge already), and
    after the check they are who launched it and who checked. The model passes to
    ``supported_by``.

    Only the node checked: a node the model wrote whole, or a property (its text
    is the node). When the model wrote only some fields of another node (the
    description kept on the unit itself), an edge there would make them the author
    of the whole unit, and of the properties that inherit from it, so nothing is
    written and ``validated_by`` says who checked. A node that admits no author is
    left alone. → the authors now."""
    from .graph import Graph
    from .ai_validation import is_ai_assisted, touched_fields
    node = _node_of(graph, node)
    found = [a for a in _author_ids(graph, who) if not _is_model(graph, a)]
    said = authors_of(graph, node)
    if not found or set(_persons(graph, found)) <= set(_persons(graph, said["authors"])) \
            or not Graph.validate_connection(node.node_type, "author", "has_author"):
        return said["authors"]
    if touched_fields(node) is not None and node.node_type != "property":
        return said["authors"]
    if not said["explicit"] and not is_ai_assisted(node):
        for aid in said["inherited"]:
            _attribute(graph, node.node_id, aid, ROLE_AUTHOR)
    for aid in found:
        _attribute(graph, node.node_id, aid, ROLE_AUTHOR)
    return authors_of(graph, node)["authors"]


#: what counts as changing a node (E.D., 30 Dec 2026): its value, its
#: description, its name. Never where it stands, its colour, its layout.
CONTENT_FIELDS = ("name", "description", "value", "data.value", "data.definition")


def add_reviser(graph: Any, node: Any, who: Any, *, field: Optional[str] = None) -> List[str]:
    """Who CHANGED the content of a node of another (MICRO-SF253b, E.D. 30 Dec
    2026, 09:28): ``has_author`` with the role ``revisore``. It adds up, never takes
    the author's place, is not inherited; the author the node inherits stays
    implicit. Whoever is an author of the node, or created it, stays that and is not
    a reviser of it too; a model that changes a text is a support. ``field`` the field changed: one that is not content
    (:data:`CONTENT_FIELDS`) adds nobody. → the ids of the revisers now."""
    node = _node_of(graph, node)
    said = authors_of(graph, node)
    if field is None or field in CONTENT_FIELDS:
        creator = _person(_data(node).get("created_by"))
        own = said["authors"] or (_author_ids(graph, creator) if creator is not None else [])
        known = set(_persons(graph, [*own, *said["revisers"]]))
        for aid in _support(graph, node.node_id, _author_ids(graph, who)):
            if _persons(graph, [aid])[0] not in known:
                _link(graph, node.node_id, "has_author", aid).attributes["role"] = REVISER
    return authors_of(graph, node)["revisers"]


def set_rights_holder(graph: Any, node: Any, who: Any) -> List[str]:
    """Who holds the rights on this thing: ``crm:P105_right_held_by``. A person
    with an iD is their AuthorNode; a name alone is a ``crm:E39_Actor``, which
    may be a person or a body."""
    from . import cidoc_entities as C
    node, out = _node_of(graph, node), []
    parts = _people(who) if not isinstance(who, str) else (
        [p for p in _people(who) if p[0]] or [(None, _text(who))])
    for orcid, name in parts:
        held = ensure_author(graph, orcid, name) if orcid else C.ensure_entity(
            graph, name, "crm:E39_Actor", node_id=_id("actor", name))
        _link(graph, node.node_id, RIGHT_HELD_BY, held.node_id)
        out.append(held.node_id)
    return out


def rights_holders(graph: Any, node_id: str) -> List[str]:
    """The names of who holds the rights on a thing, or on what a DTC step gave."""
    ids = [node_id] + [e.edge_target for e in _out(graph, node_id, "dtc_had_output")]
    return list(dict.fromkeys(
        str(n.name) for i in ids for n in _targets(graph, i, RIGHT_HELD_BY)))


def set_license(graph: Any, node: Any, code: Any, *, url: Any = None) -> Optional[str]:
    """The licence of this node: ``has_license`` → a LicenseNode, one per code."""
    from .nodes.license_node import LicenseNode
    node, code = _node_of(graph, node), _text(code)
    if not code:
        return None
    for lic in _targets(graph, node.node_id, "has_license"):
        if code in (lic.name, _data(lic).get("license_type")):
            return lic.node_id
    lid = _id("license", code, _text(url or ""))
    if graph.find_node_by_id(lid) is None:
        graph.add_node(LicenseNode(lid, name=code, license_type=code, url=_text(url or "")))
    _link(graph, node.node_id, "has_license", lid)
    return lid


# ── when, where, with what ───────────────────────────────────────────────────

def _property(graph: Any, owner_id: str, quale: str, name: Optional[str] = None) -> Any:
    for p in _targets(graph, owner_id, "has_property"):
        if getattr(p, "node_type", None) == "property" and \
                quale in (getattr(p, "property_type", None), p.name) and \
                (name is None or p.name == name):
            return p
    return None


def _set_property(graph: Any, owner: Any, quale: str, value: Any, *,
                  name: Optional[str] = None, attrs: Optional[Dict[str, Any]] = None) -> Any:
    from .nodes.property_node import PropertyNode
    p = _property(graph, owner.node_id, quale, name)
    if p is None:
        pid = _id("property", owner.node_id, quale, name or "")
        p = graph.find_node_by_id(pid) or graph.add_node(PropertyNode(
            pid, name or quale, value=value, property_type=quale,
            data={"property_type": quale, "value": value, **(attrs or {})}))
        _link(graph, owner.node_id, "has_property", pid)
    else:
        p.value = value
        _data(p)["value"] = value
        _data(p).update(attrs or {})
    return p


def set_date(graph: Any, node: Any, value: Any, quale: str = START) -> Optional[str]:
    """When a document (a study) came into being: its own property
    ``absolute_time_start``, corrected when it is there. → the property's id."""
    if _empty(value):
        return None
    return _set_property(graph, _node_of(graph, node), quale, value).node_id


def date_of(graph: Any, node: Any, quale: str = START) -> Any:
    """The date a document says of itself, as written: the property, else the
    key of an older file. None when it says none."""
    node = _node_of(graph, node)
    p = _property(graph, node.node_id, quale)
    if p is not None:
        for v in (getattr(p, "value", None), _data(p).get("value"), getattr(p, "description", None)):
            if not _empty(v):
                return v
    for key in (quale, "date", "year") if quale == START else (quale,):
        if not _empty(_data(node).get(key)):
            return _data(node)[key]
    return None


def set_device(graph: Any, step: Any, *, make: Any = None, model: Any = None,
               serial: Any = None, label: Any = None) -> Optional[str]:
    """The apparatus a DTC step happened on (:func:`s3dgraphy.dtc.devices.attach_device`).
    ``label`` is what the project calls it, kept as its alternative label when it
    says more than the name. → the device's id."""
    from .dtc.devices import attach_device
    step = _node_of(graph, step)
    if not any(_text(x or "") for x in (make, model, serial)):
        model, label = label, None
    if not any(_text(x or "") for x in (make, model, serial)):
        return None
    did = attach_device(graph, step.node_id, make=make, model=model, serial=serial)["device_id"]
    label = _text(label or "")
    device = graph.find_node_by_id(did)
    if label and label.lower() != str(device.name).lower():
        from .nodes.property_node import PropertyNode
        pid = _id("device-label", did, label)
        if graph.find_node_by_id(pid) is None:
            graph.add_node(PropertyNode(pid, "alternative_label", value=label,
                                        property_type="alternative_label",
                                        data={"property_type": "alternative_label", "value": label}))
        _link(graph, did, "has_property", pid)
    return did


def add_software(data: Dict[str, Any], tool: Any, *, first: bool = False) -> bool:
    """``tool`` (a name, or ``{name, version…}``) in the ``software`` of a DTC
    step: the entry of that name completed, else a new one (``first``: before
    the others, the one a card shows). False when ``tool``
    says no name."""
    entry = ({k: v for k, v in tool.items() if not _empty(v)} if isinstance(tool, dict)
             else {"name": _text(tool)} if not _empty(tool) else {})
    if not entry.get("name"):
        return False
    listed = data.get("software")
    listed = [dict(s) if isinstance(s, dict) else {"name": _text(s)}
              for s in (listed if isinstance(listed, list) else [listed] if listed else [])]
    for s in listed:
        if s.get("name") == entry["name"] and all(s.get(k, v) == v for k, v in entry.items()):
            s.update(entry)
            break
    else:
        listed.insert(0, entry) if first else listed.append(entry)
    data["software"] = listed
    return True


def software_name(data: Dict[str, Any]) -> Optional[str]:
    """The first software of a DTC step, else the ``tool`` of an older file."""
    listed = data.get("software")
    for s in (listed if isinstance(listed, list) else []):
        name = s.get("name") if isinstance(s, dict) else s
        if name:
            return str(name)
    tool = data.get("tool")
    name = tool.get("name") if isinstance(tool, dict) else tool
    return str(name) if name else None


def set_site_position(graph: Any, node: Any, position: Any) -> Optional[str]:
    """Where on Earth the study's site is: the property ``absolute_position`` of
    its GraphNode, ``[E, N]`` (longitude, latitude) with ``data.crs``. NOT a
    GeoPositionNode: that is the anchor of the 3D scene, one for a graph. None
    when ``position`` is not one."""
    try:
        at = [float(position["lon"]), float(position["lat"])]
    except (KeyError, TypeError, ValueError):
        return None
    p = _set_property(graph, _node_of(graph, node), "absolute_position", at,
                      attrs={"crs": _text(position.get("crs") or "") or "EPSG:4326"})
    return p.node_id


def site_position(graph: Any, node: Any) -> Optional[Dict[str, Any]]:
    """``{lat, lon, crs}`` of a GraphNode, or None."""
    p = _property(graph, node.node_id, "absolute_position") if graph is not None else None
    try:
        if p is not None:
            value = p.value if isinstance(p.value, (list, tuple)) else _data(p).get("value")
            if isinstance(value, str):            # what the RDF gives back
                value = json.loads(value)
            return {"lat": float(value[1]), "lon": float(value[0]),
                    "crs": _text(_data(p).get("crs") or "") or "EPSG:4326"}
        old = _data(node).get("site_position")
        return {"lat": float(old["lat"]), "lon": float(old["lon"]),
                "crs": _text(old.get("crs") or "") or "EPSG:4326"}
    except (KeyError, IndexError, TypeError, ValueError):
        return None


# ── what a row of a table says ───────────────────────────────────────────────

def set_record_field(graph: Any, node: Any, field: str, value: Any) -> Optional[str]:
    """A field of the record a node was read from, kept as read: a property
    ``record_field`` whose name is the field."""
    if _empty(value):
        return None
    return _set_property(graph, _node_of(graph, node), FIELD, value, name=field,
                         attrs={"field": field}).node_id


def record_field(graph: Any, node: Any, field: str) -> Any:
    """The field as read: the property, else the key of an older file."""
    p = _property(graph, node.node_id, FIELD, field)
    return p.value if p is not None else _data(node).get(field)


def declared_horizon(graph: Any, node: Any) -> Any:
    """The horizon the source declares, as it writes it («H1–H3?»)."""
    for link in getattr(graph, "links", None) or []:
        if link["source"] == node.node_id and link["edge_type"] == HORIZON_EDGE:
            written = (link.get("attributes") or {}).get("as_written")
            if written:
                return written
    return record_field(graph, node, "declared_horizon")


def link_horizons(container: Any) -> int:
    """The declared horizons of a container's studies, tied to the horizons they
    name: ``is_in_horizon`` → HorizonNode, a link between the study's graph and
    the periodizations (:mod:`s3dgraphy.links`), one for each horizon of a span
    («H1–H3» is three), with ``as_written`` and, for a «?», ``uncertain``.

    The horizon is found by the code its name begins with, in the only
    periodization that has them all, else in the active one. What finds none
    stays the property it was. Idempotent. → how many nodes were tied."""
    from .functional_zoom import horizon_codes
    from .links import add_link
    from .periodization import active_periodization, list_periodizations
    everyone = list_periodizations(container) if container.periodizations is not None else []
    if not everyone:
        return 0
    active = (active_periodization(container) or {}).get("id")
    pid, tied = container.periodizations.graph_id, 0
    tables = []
    for item in everyone:
        by_code: Dict[int, List[str]] = {}
        for h in item["horizons"]:
            for c in horizon_codes(h["name"])[0]:
                by_code.setdefault(c, []).append(h["id"])
        tables.append((item["id"], by_code))
    # add_link looks its ends up among the container's graphs
    class _Both:
        graphs = {**container.graphs, pid: container.periodizations}
    for gid, graph in container.graphs.items():
        done = []
        for p in graph.get_nodes_by_type("property"):
            if getattr(p, "property_type", None) != FIELD or p.name != "declared_horizon":
                continue
            codes, uncertain = horizon_codes(p.value)
            whole = [t for t in tables if codes and codes <= set(t[1])]
            if len(whole) > 1:
                whole = [t for t in whole if t[0] == active]
            owners = [e.edge_source for e in _in(graph, p.node_id, "has_property")]
            if len(whole) != 1 or not owners or any(
                    not graph.validate_connection(graph.find_node_by_id(o).node_type,
                                                  "horizon", HORIZON_EDGE) for o in owners):
                continue
            attrs = {"as_written": str(p.value), **({"uncertain": True} if uncertain else {})}
            for owner in owners:
                for hid in dict.fromkeys(h for c in sorted(codes) for h in whole[0][1][c]):
                    add_link(_Both, (gid, owner), (pid, hid), HORIZON_EDGE, attributes=attrs)
                tied += 1
            done.append(p.node_id)
        for node_id in done:
            graph.remove_node(node_id)
    return tied


def set_kind(graph: Any, node: Any, kind: Any) -> Optional[str]:
    """The free kind of a heritage entity: ``crm:P2_has_type`` → a
    ``crm:E55_Type`` of that name."""
    from . import cidoc_entities as C
    if _empty(kind):
        return None
    node, kind = _node_of(graph, node), _text(kind)
    e55 = C.ensure_entity(graph, kind, "crm:E55_Type", node_id=_id("type", kind))
    _link(graph, node.node_id, "crm:P2_has_type", e55.node_id)
    return e55.node_id


def kind_of_entity(graph: Any, node: Any) -> Optional[str]:
    """The kind of a heritage entity: its type, else the key of an older file."""
    for t in _targets(graph, node.node_id, "crm:P2_has_type"):
        if t.name:
            return str(t.name)
    old = _data(node).get("entity_kind")
    return str(old) if old else None


# ── how a value was read ─────────────────────────────────────────────────────

def set_qualifier(graph: Any, prop: Any, qualifier: Any) -> int:
    """How the value stands to what the source writes («<= 36,90» → ``le``): an
    attribute of the edge that says where it was read. The value stays the
    number the source gives, so no computation changes. None withdraws it.
    → how many edges say it."""
    prop = _node_of(graph, prop)
    edges = _out(graph, prop.node_id, "has_data_provenance")
    for e in edges:
        if _empty(qualifier):
            e.attributes.pop("qualifier", None)
        else:
            e.attributes["qualifier"] = str(qualifier)
    return len(edges)


def qualifier_of(graph: Any, prop: Any) -> Optional[str]:
    prop = _node_of(graph, prop)
    for e in _out(graph, prop.node_id, "has_data_provenance"):
        if e.attributes.get("qualifier"):
            return e.attributes["qualifier"]
    return _data(prop).get("qualifier") or None


def settle(graph: Any, node: Any) -> Dict[str, Any]:
    """The conversion for ONE node just written from an open dictionary (the
    ``metadata`` of a lot, a stamp): what is a fact goes to its node or edge."""
    return migrate(graph, nodes=[_node_of(graph, node)])


def property_payload(owner_id: str, value: Any, quale: str = START) -> Tuple[Dict[str, Any], Tuple[str, str, str]]:
    """For a delta, which makes no node: the same property :func:`set_date`
    writes, as a payload, and its edge ``(source, target, type)``."""
    pid = _id("property", owner_id, quale, "")
    return ({"id": pid, "node_type": "property", "name": quale, "description": str(value),
             "data": {"property_type": quale, "value": value}}, (owner_id, pid, "has_property"))


def author_name(graph: Any, node: Any) -> Optional[str]:
    """Who made it, as one text («A; B»), else what an older file writes. Persons:
    a model is no author."""
    names = [str(a.name) for e in _out(graph, node.node_id, "has_author") if says_author(graph, e)
             for a in [graph.find_node_by_id(e.edge_target)] if a is not None and a.name] if graph is not None else []
    old = _data(node).get("author")
    return "; ".join(names) or (_text(old) if not _empty(old) else None)


def cited_of(graph: Any, node: Any) -> Dict[str, str]:
    """``{author, year}`` of a source, for a bibliography: only what it says."""
    if graph is None or graph.find_node_by_id(node.node_id) is None:
        return {}
    when = date_of(graph, node)
    said = {"author": author_name(graph, node), "year": None if when is None else str(when)}
    return {k: v for k, v in said.items() if v}


def add_note(graph: Any, node: Any, text: Any) -> str:
    """A working note about the node, open, without a date nobody wrote."""
    from .nodes.comment_node import CommentNode
    from .notes import OPEN, attach
    node, text = _node_of(graph, node), _text(text)
    nid = _id("note", node.node_id, text)
    if graph.find_node_by_id(nid) is None:
        graph.add_node(CommentNode(nid, description=text, data={"state": OPEN}))
    attach(graph, nid, node.node_id)
    return nid


# ── the conversion ───────────────────────────────────────────────────────────
#
# A move takes (graph, node, value) and returns True when the value has its
# place; False when the place is taken or the value is not one: it is a note then.

Move = Callable[[Any, Any, Any], bool]


def _put(key: str) -> Move:
    """Into a node element the datamodel declares, when it is free."""
    def move(graph: Any, node: Any, value: Any) -> bool:
        data = _data(node)
        if _empty(data.get(key)):
            data[key] = value
            return True
        return _text(data[key]) == _text(value)
    return move


def _put_text(key: str) -> Move:
    put = _put(key)
    return lambda g, n, v: put(g, n, _text(v))


def _author(g: Any, n: Any, v: Any) -> bool:
    return bool(set_author(g, n, v))


def _record_properties(g: Any, owner: Any) -> List[Any]:
    """The properties of a record, and the properties of these."""
    seen, queue, out = {owner.node_id}, [owner.node_id], []
    while queue:
        for p in _targets(g, queue.pop(0), "has_property"):
            if p.node_id not in seen and getattr(p, "node_type", None) == "property":
                seen.add(p.node_id)
                queue.append(p.node_id)
                out.append(p)
    return out


def _clock(node: Any, field: str) -> Dict[str, Any]:
    clocks = _data(node).get("field_clocks")
    clock = clocks.get(field) if isinstance(clocks, dict) else None
    return clock if isinstance(clock, dict) else {}


def _person(who: Any) -> Any:
    return None if _empty(who) or _text(who).lower() == "noorcid" else who


def _said_by_model(mark: Any) -> bool:
    return isinstance(mark, dict) and "ai" in (mark.get("by"), mark.get("composed_by"))


#: the texts a unit keeps on itself
_OWN_TEXTS = ("description", "data.definition")


def _written_by(g: Any, owner: Any, box: str) -> Tuple[List[Tuple[Any, Optional[List[str]]]], bool]:
    """What a box of the sheet wrote, ``[(node, fields or None for all of it)]``,
    and whether the file says so. The property that carries the box's sign
    (``data.scheda.field``); else the text written in the same instant as the
    mark, on the record or on a property of it (a box may rewrite the property of
    another); else, for a box that is no link and no relation, any text the record
    keeps on itself, and this is a guess."""
    from .rapporti import RAPPORTI_TO_EDGE_TYPE
    properties = _record_properties(g, owner)
    ids = {owner.node_id, *(p.node_id for p in properties)}
    signed = [p for p in properties for s in [_data(p).get("scheda")]
              if isinstance(s, dict) and s.get("field") == box and s.get("of") in (None, *ids)]
    if signed:
        return [(p, None) for p in signed], True
    if f"scheda_links.{box}" in _data(owner) or box.replace("_", " ").lower() in RAPPORTI_TO_EDGE_TYPE:
        return [], False
    clock = _clock(owner, f"data.authorship.{box}")
    if clock.get("ts"):
        own = [f for f in _OWN_TEXTS if _clock(owner, f) == clock]
        if own:
            return [(owner, own)], True
        same = [p for p in properties if any(_clock(p, f) == clock for f in CONTENT_FIELDS)]
        if same:
            return [(p, None) for p in same], True
    own = [f for f in _OWN_TEXTS
           if not _empty(getattr(owner, f.replace("data.", ""), None) or _data(owner).get(f.replace("data.", "")))]
    return ([(owner, own)] if own else []), False


def _sign_creator(g: Any, node: Any, role: Optional[str] = None) -> None:
    """Who created a node whose author nobody has written yet."""
    creator = _person(_data(node).get("created_by"))
    written = [e.attributes.get("role") for e in _out(g, node.node_id, "has_author") if says_author(g, e)]
    if creator is not None and all(said == ROLE_RESPONSIBLE for said in written):
        sign_new(g, node, creator, role=role)


def _sign_record(g: Any, owner: Any) -> None:
    """The people of a record and of its properties, from the NODES and never from
    the boxes, so that two sheets on the same unit say the same: who created each
    node, when it is not who it inherits; then who last wrote its content, a
    reviser. The hand a model wrote with is neither, and who created a node is not
    the author of the text a model wrote there (MICRO-SF253g)."""
    from .ai_validation import ai_marker, touched_fields
    from .resolvers.builtin_rules import is_model_text
    helped: Dict[str, Optional[List[str]]] = {}        # the fields a model wrote, None = all

    def model_wrote(node: Any, fields: Optional[List[str]]) -> None:
        there = helped.get(node.node_id, [])
        helped[node.node_id] = None if fields is None or there is None else there + fields

    nodes = [owner, *_record_properties(g, owner)]
    for node in nodes:
        if ai_marker(node) is not None:
            model_wrote(node, touched_fields(node))
    for key, mark in _data(owner).items():             # the marks not converted yet
        if str(key).startswith("authorship.") and _said_by_model(mark):
            for node, fields in _written_by(g, owner, key.split(".", 1)[1])[0]:
                model_wrote(node, fields)
    for node in nodes:
        if helped.get(node.node_id, ()) is not None and not is_model_text(node):
            _sign_creator(g, node, ROLE_AUTHOR if node is owner else None)
    for node in nodes:
        touched = helped.get(node.node_id, ())
        clocks = [] if touched is None else [_clock(node, f) for f in CONTENT_FIELDS if f not in touched]
        for clock in sorted((c for c in clocks if _person(c.get("by"))), key=lambda c: str(c.get("ts") or "")):
            add_reviser(g, node, clock["by"])


def _launcher(g: Any, mark: Dict[str, Any]) -> Optional[str]:
    """The author node of who launched the model, as the mark says it: the id of an
    author of the graph, or an ORCID iD. Else None, and nobody is invented."""
    from .editorial import normalize_orcid
    who = _person(mark.get("launched_by"))
    known = g.find_node_by_id(who) if isinstance(who, str) else None
    if getattr(known, "node_type", None) == "author":
        return known.node_id
    orcid = normalize_orcid(who) if known is None and who is not None else None
    return ensure_author(g, orcid, None).node_id if orcid else None


def _model_helped(g: Any, node: Any, fields: Optional[List[str]], ai: str, mark: Dict[str, Any]) -> bool:
    """``ai_assisted`` of a node, and its check. False when the node says
    something else already and the mark has to be kept beside. A node has ONE check:
    with a text checked and one not, the node is not checked, so the public exports
    go on leaving both out."""
    from .ai_validation import ai_marker
    data, there = _data(node), ai_marker(node)
    checked = None if _empty(mark.get("validated_by")) else _author_ids(g, mark["validated_by"])[0]
    was_checked = data.get("validated_by")
    new = {"by": ai, **({"model": mark["model"]} if mark.get("model") else {}),
           **({"fields": sorted(fields)} if fields else {})}
    launched = _launcher(g, mark)
    if launched:
        new["launched_by"] = launched
    fits = (there is None or there.get("by") == ai) and bool(launched or _empty(mark.get("launched_by")))
    if there is not None:
        both = there.get("fields") and fields and sorted({*there["fields"], *fields})
        new = {**({"launched_by": launched} if launched else {}),
               **{k: v for k, v in there.items() if k != "fields"}, **({"fields": both} if both else {})}
        fits = fits and launched in (None, new.get("launched_by"))      # one launcher for a node
    data["ai_assisted"] = new
    if there is None and checked and not was_checked:
        data["validated_by"] = checked
        if mark.get("validated_at"):
            data["validated_at"] = mark["validated_at"]
    elif was_checked and not checked:                  # one check for a node: this text has not had it
        add_note(g, node, f"validated_by: {_text(was_checked)} {_text(data.get('validated_at') or '')}".strip())
        for key in ("validated_by", "validated_at", "validated_auth"):
            data.pop(key, None)
    elif checked != was_checked:                       # the check there is stays as it is
        return False
    return fits


def _authorship(box: str) -> Move:
    """``authorship.<box>`` of StratiField (MICRO-SF253b, E.D. 30 Dec 2026):
    ``{by: human | ai, model?, composed_by?, launched_by?, validated_by?, validated_at?}``.

    The author belongs to the NODES, never to the box, which depends on how the
    sheet is laid out. People: :func:`_sign_record`; a mark «human» adds nothing to
    it and goes. A model: its AuthorAINode is always written, a support, whether it
    created the node or changed it (MICRO-SF253c); ``ai_assisted`` keeps the text out
    of the public exports until a person checks it, and who checked it is
    ``validated_by`` and a coauthor of the node checked (:func:`sign_check`,
    MICRO-SF253e, E.D. 1 Jan 2027). Beside the model, who launched it: ``launched_by``, an id
    or an ORCID iD, with the rule of :func:`sign_new` (MICRO-SF253g, E.D. 1 Jan 2027,
    12:32). Without it the model alone: ``created_by`` says who created the node, and
    is no evidence of who launched the model. A mark of a model on a
    relation has no node: it is kept in a working note."""
    def move(g: Any, owner: Any, mark: Any) -> bool:
        if not isinstance(mark, dict) or mark.get("by") not in ("human", "ai"):
            return False
        fits = _said_by_model(mark) or _empty(mark.get("validated_by"))
        if _said_by_model(mark):
            _data(owner)[f"authorship.{box}"] = mark    # still pending, for _sign_record
            try:
                _sign_record(g, owner)
            finally:
                del _data(owner)[f"authorship.{box}"]
            written, fits = _written_by(g, owner, box)
            ai = ensure_ai_author(g, mark.get("model")).node_id if written else None
            for node, fields in written:
                _support(g, node.node_id, [ai])
                fits = _model_helped(g, node, fields, ai, mark) and fits
                launched = _launcher(g, mark)
                if fields is None and launched:       # the model wrote it whole: who launched it,
                    sign_new(g, node, launched)       # once marked, where nobody above covers it
                if not _empty(mark.get("validated_by")):
                    sign_check(g, node, mark["validated_by"])
        _sign_record(g, owner)
        return fits
    return move


def _author_role(g: Any, n: Any, v: Any) -> bool:
    edges = [e for e in _in(g, n.node_id, "has_author") if not is_revision(e)]
    if any(e.attributes.get("role") not in (None, "", v) for e in edges):
        return False
    for e in edges:
        e.attributes["role"] = _text(v)
    return bool(edges)


def _device(g: Any, n: Any, v: Any) -> bool:
    done = False
    for one in v if isinstance(v, list) else [v]:
        if isinstance(one, dict):
            done = bool(set_device(g, n, make=one.get("make"), model=one.get("model"),
                                   serial=one.get("serial"),
                                   label=one.get("label") or one.get("name"))) or done
        elif not _empty(one):
            done = bool(set_device(g, n, model=_text(one))) or done
    return done


def _sensor(g: Any, n: Any, v: Any) -> bool:
    """The label the project gives the camera: of the device already there."""
    devices = _targets(g, n.node_id, "dtc_happened_on_device")
    if len(devices) != 1:
        return _device(g, n, v)
    d = _data(devices[0])
    set_device(g, n, make=d.get("make"), model=d.get("model"), serial=d.get("serial"), label=v)
    return True


def _license(g: Any, n: Any, v: Any) -> bool:
    url = _data(n).pop("rights_url", None)
    return bool(set_license(g, n, v, url=url))


def _holder(g: Any, n: Any, v: Any) -> bool:
    given = _targets(g, n.node_id, "dtc_had_output")
    for thing in given:
        set_rights_holder(g, thing, v)
    return bool(given)


def _method(g: Any, n: Any, v: Any) -> bool:
    """The free word of the gesture; one that only repeats the kind is said already."""
    return _text(v) == _data(n).get("dtc_kind") or _put_text("technique")(g, n, v)


def _tool(g: Any, n: Any, v: Any) -> bool:
    return add_software(_data(n), v)


#: the name of an act as a tool calls it: ``create_su``, ``attach_photo_to_su``
_ACT = re.compile(r"[a-z][a-z0-9]*(_[a-z0-9]+)+")


def is_act_name(node: Any, tool: Any) -> bool:
    """Whether the ``tool`` of an older D7 names the ACT and not the program
    (MICRO-SF253, E.D. 30 Dec 2026). All three: a bare name, with no version
    nor anything else beside it; lower case words tied by ``_``; and the step
    confirms it, because it has that same name or because its ``source`` names
    another program. When in doubt it is a program."""
    entry = {k: v for k, v in tool.items() if not _empty(v)} if isinstance(tool, dict) else {"name": tool}
    name = _text(entry.get("name") or "")
    if set(entry) != {"name"} or not _ACT.fullmatch(name):
        return False
    return name == str(getattr(node, "name", "") or "") or _text(_data(node).get("source") or name) != name


def act_in_software(node: Any) -> Any:
    """The entry of ``software`` that names the ACT, in a D7 of 29 or 30 December
    2026 (MICRO-SF253c, E.D. 30 Dec 2026), else None. Stricter than
    :func:`is_act_name`, because ``software`` is the right place of a program: the
    step has to have that same name and not say its ``act_name`` elsewhere."""
    data = _data(node)
    listed = data.get("software")
    if not isinstance(listed, list) or not _empty(data.get("act_name")):
        return None
    name = str(getattr(node, "name", "") or "")
    for entry in listed:
        said = entry.get("name") if isinstance(entry, dict) else entry
        if name and said == name and is_act_name(node, entry):
            return entry
    return None


def _act_out_of_software(g: Any, node: Any) -> Optional[bool]:
    """``software: [{name: create_su}]`` → ``act_name``, and in ``software`` the
    program. None when there is nothing to correct, False when the step does not say
    which program it was: a working note keeps that."""
    entry = act_in_software(node)
    if entry is None:
        return None
    data = _data(node)
    data["act_name"] = str(node.name)
    data["software"] = [s for s in data["software"] if s is not entry]
    if _text(data.get("source") or node.name) != node.name:
        add_software(data, data["source"], first=True)
    if data["software"]:
        return True
    del data["software"]
    add_note(g, node, f"software: {node.name} (the act; the program is not recorded)")
    return False


def _process_tool(g: Any, n: Any, v: Any) -> bool:
    if not is_act_name(n, v):
        return _tool(g, n, v)
    data = _data(n)
    add_software(data, data.get("source"))       # the program, where the step says it
    return _put_text("act_name")(g, n, v["name"] if isinstance(v, dict) else v)


def _description(g: Any, n: Any, v: Any) -> bool:
    lines = [_text(x) for x in (v if isinstance(v, list) else [v]) if not _empty(x)]
    have = str(getattr(n, "description", "") or "")
    n.description = "\n".join(([have] if have else []) + [x for x in lines if x not in have])
    return True


def _date(g: Any, n: Any, v: Any) -> bool:
    there = date_of(g, n) if _property(g, n.node_id, START) is not None else None
    if there is None:
        return bool(set_date(g, n, v))
    a, b = _text(there), _text(v)
    return a == b or a.startswith(f"{b}-")       # «2015» beside «2015-03-02»


def _note(g: Any, n: Any, v: Any) -> bool:
    for one in v if isinstance(v, list) else [v]:
        add_note(g, n, one)
    return True


def _area(g: Any, n: Any, v: Any) -> bool:
    from .readings import _existing, assert_reading
    if _existing(g, n.node_id, "area"):
        return False
    assert_reading(g, n.node_id, "area", v, attrs={"unit": "m2"})
    return True


def _field(name: str) -> Move:
    def move(g: Any, n: Any, v: Any) -> bool:
        p = _property(g, n.node_id, FIELD, name)
        return p.value == v if p is not None else bool(set_record_field(g, n, name, v))
    return move


def _horizon(g: Any, n: Any, v: Any) -> bool:
    there = declared_horizon(g, n) if _data(n).pop("declared_horizon", None) is not None else None
    return there == v if there else bool(set_record_field(g, n, "declared_horizon", v))


def _site(g: Any, n: Any, v: Any) -> bool:
    if _property(g, n.node_id, "absolute_position") is not None:
        return site_position(g, n) == site_position(None, _Only(v))
    if set_site_position(g, n, v) is None:
        return False
    more = {k: x for k, x in v.items() if k not in ("lat", "lon", "crs") and not _empty(x)}
    if more:
        _property(g, n.node_id, "absolute_position").description = _text(more)
    return True


class _Only:
    """A stand-in GraphNode that holds only an old position."""
    def __init__(self, position: Any) -> None:
        self.data = {"site_position": position}


def _reading_date(g: Any, n: Any, v: Any) -> bool:
    """The day a value was read is the act of the extractor that read it."""
    read_by = [x for x in _targets(g, n.node_id, "has_data_provenance")
               if getattr(x, "node_type", None) == "extractor"]
    return len(read_by) == 1 and _put("act_start")(g, read_by[0], v)


def _natural(g: Any, n: Any, v: Any) -> bool:
    if v is not True:
        return v is False                         # «not natural» was never written: absent
    from .readings import assert_reading, link_reading
    read_by = [x for x in _targets(g, n.node_id, "has_data_provenance")
               if getattr(x, "node_type", None) == "extractor"]
    for x in read_by:
        assert_reading(g, x.node_id, "origin_type", "natural")
        for e in _in(g, n.node_id, "has_property"):
            link_reading(g, x.node_id, e.edge_source, qualia=("origin_type",))
    return bool(read_by)


def _qualifier(g: Any, n: Any, v: Any) -> bool:
    return bool(set_qualifier(g, n, v))


def _term(g: Any, n: Any, v: Any) -> bool:
    from .terms import convert
    _data(n)["concept"] = v
    return convert(g, n)


def _stays(graph: Any, node: Any, key: str) -> bool:
    """A value that has no place in the graph and is no mistake: a term with no
    IRI (a label alone) is a word, and a word is not a concept."""
    from .terms import convertible
    return key == "concept" and node.node_type == "property" and not convertible(node, graph)


#: ``{class: {key: move}}``, in the order they are done
MOVES: Dict[str, Dict[str, Move]] = {
    "AuthorNode": {"role": _author_role},
    "DTCAcquisitionNode": {
        "agent": _author, "operator": _author,
        "device": _device, "camera": _device, "sensor": _sensor,
        "taken_from": _put("act_start"), "date_first": _put("act_start"),
        "taken_to": _put("act_end"), "date_last": _put("act_end"),
        "license": _license, "rights_holder": _holder,
        "method": _method, "tool": _tool},
    "DTCProcessNode": {"operator": _author, "tool": _process_tool, "performed_at": _put("date"),
                       "notes": _description},
    "DocumentNode": {START: _date, "date": _date, "year": _date},
    "EmbargoNode": {"until_date": _put("embargo_end")},
    "ExtractorNode": {"note": _note, "area_m2": _area},
    "FunctionalUnitNodeGroup": {"declared_horizon": _horizon,
                                **{k: _field(k) for k in RECORD_FIELDS}},
    "LandscapeUnitNode": {"declared_horizon": _horizon, "note": _note,
                          **{k: _field(k) for k in RECORD_FIELDS}},
    "GraphNode": {"site_position": _site},
    "HeritageEntityNode": {"entity_kind": lambda g, n, v: bool(set_kind(g, n, v))},
    "NarrativeNode": {"license": _license},
    "PropertyNode": {"concept": _term, "date": _reading_date, "natural": _natural, "qualifier": _qualifier},
    "StudyNode": {"authors": _author, "date": _date},
}


def moves_of(node_type: Any) -> Dict[str, Move]:
    """``{key: move}`` for the nodes of a type: what the conversion takes out of
    their ``data``. A key that ends in ``.*`` is a family of flat keys, and has
    the maker of the move of one of them (``authorship.*``)."""
    from .graph import Graph
    from .nodes.cidoc_entity_node import node_class_for_type
    from .undeclared import known_keys
    cls = node_class_for_type(node_type)
    if cls is None:
        return {}
    out: Dict[str, Move] = {}
    for klass in cls.__mro__:
        for key, move in MOVES.get(klass.__name__, {}).items():
            out.setdefault(key, move)
    if "author" not in (known_keys(node_type) or ()) \
            and Graph.validate_connection(node_type, "author", "has_author"):
        out["author"] = _author
        out["authorship.*"] = _authorship
    return out


def movable(node_type: Any, key: str) -> bool:
    """Whether :func:`migrate` has a place for this key of these nodes."""
    moves = moves_of(node_type)
    return key in moves or ("." in key and f"{key.split('.', 1)[0]}.*" in moves)


def migrate(graph: Any, keys: Optional[Iterable[Tuple[str, str]]] = None, *,
            nodes: Optional[Iterable[Any]] = None) -> Dict[str, Any]:
    """The information an older file keeps in ``node.data``, moved to nodes and
    edges, in place. ``keys`` limits it to some ``(node_type, key)`` (a family is
    ``authorship.*``, one of it ``authorship.colore``), ``nodes`` to some nodes.

    → ``{moved: {(node_type, key): how many}, noted: [(node id, key)], warnings}``:
    ``noted`` are the values whose place held another value, or that are not of
    the form expected; each is a working note about its node. Idempotent."""
    only = None if keys is None else {tuple(k) for k in keys}
    moved: Dict[Tuple[str, str], int] = {}
    noted: List[Tuple[str, str]] = []
    table: Dict[str, Dict[str, Move]] = {}
    for node in list(graph.nodes if nodes is None else nodes):
        kind = getattr(node, "node_type", None)
        if not isinstance(kind, str):
            continue
        if kind not in table:
            table[kind] = moves_of(kind)
        stores = [s for s in (getattr(node, "data", None), getattr(node, "attributes", None))
                  if isinstance(s, dict)]
        if kind == "dtc_process" and (only is None or (kind, "software") in only):
            done = _act_out_of_software(graph, node)
            if done is not None:
                moved[(kind, "software")] = moved.get((kind, "software"), 0) + 1
                if not done:
                    noted.append((node.node_id, "software"))
        for entry, make in table[kind].items():
            family = entry.endswith(".*")
            names = ([entry] if not family else
                     list(dict.fromkeys(k for s in stores for k in s if str(k).startswith(entry[:-1]))))
            for key in names:
                if only is not None and not {(kind, key), (kind, entry)} & only:
                    continue
                if not family and _stays(graph, node, key):
                    continue
                move = make(key[len(entry) - 1:]) if family else make
                values = [s.pop(key) for s in stores if key in s]
                for value in [v for i, v in enumerate(values) if not _empty(v) and v not in values[:i]]:
                    if not move(graph, node, value):
                        add_note(graph, node, f"{key}: {_text(value)}")
                        noted.append((node.node_id, key))
                    moved[(kind, entry)] = moved.get((kind, entry), 0) + 1
    return {"moved": moved, "noted": noted, "warnings": [sentence(moved, noted)] if moved else []}


def sentence(moved: Dict[Tuple[str, str], int], noted: List[Any]) -> str:
    """The one line of an opening."""
    names = sorted({f"{t}.{k}" for t, k in moved})
    shown = ", ".join(names[:6]) + ("…" if len(names) > 6 else "")
    text = (f"DATI SPOSTATI NEI NODI — {sum(moved.values())} informazioni che il file teneva in "
            f"node.data ora sono nodi e archi ({shown}); il prossimo salvataggio le scrive così.")
    if noted:
        text += (f" {len(noted)} non avevano un posto libero (c'era già un altro valore, o la forma "
                 f"non è quella attesa): sono note di lavoro sul loro nodo.")
    return text


def sentence_of(graphs: Iterable[Any]) -> Optional[str]:
    """One line for the graphs of a container, read together."""
    moved: Dict[Tuple[str, str], int] = {}
    noted: List[Any] = []
    for graph in graphs:
        said = getattr(graph, "moved_from_data", None) or {}
        for key, n in (said.get("moved") or {}).items():
            moved[key] = moved.get(key, 0) + n
        noted.extend(said.get("noted") or [])
    return sentence(moved, noted) if moved else None


__all__ = [
    "MOVES", "HORIZON_EDGE", "RIGHT_HELD_BY", "CONTENT_FIELDS", "REVISER", "ROLE_AUTHOR", "ROLE_RESPONSIBLE", "add_note", "add_reviser", "add_software", "author_name", "authors_of", "cited_of", "date_of", "declared_horizon",
    "act_in_software", "ensure_ai_author", "ensure_author", "is_act_name", "kind_of_entity", "link_horizons", "migrate", "movable", "moves_of", "property_payload",
    "qualifier_of", "record_field", "rights_holders", "sentence", "sentence_of", "set_author", "set_date",
    "set_device", "set_kind", "set_license", "set_qualifier", "set_record_field",
    "set_rights_holder", "set_site_position", "settle", "sign_check", "sign_new", "site_position", "software_name",
]
