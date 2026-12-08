"""The extractors placed in the world, for the Space — MICRO-PT14 (E.D., 8 Dec
2026: «estraggo da un carotaggio una serie di punti che sono interpretati;
questi punti sono posizionati nello spazio. Dovrei poterli accendere come
oggetti tridimensionali per poterci modellare sopra. Non è roba di
representation model»).

A READING OF THE GRAPH, nothing computed: which extractors have a place, where
(their region), what they read (their document, its campaign, its date), what
kind they are, whether they already feed a property, and the TIME THEIR
CONTENT REFERS TO (``ExtractorNode.data.refers_to``, node datamodel 1.6.66).

* :func:`placed_extractors` — every extractor whose region has vertices: in
  the WORLD (``frame`` ``world``: an AnnotationRegion with a ``crs``, coords
  [E, N, H] — the spot heights of MICRO-PT12) or on a MODEL (``frame``
  ``model``: the region's vertices in the model's frame, the scene's — the
  readings placed on a georeferenced model). With its top and bottom when the
  reading has both (the heights a spot height is the provenance of).
* :func:`refers_to_of` — the interval FROM A TO B the content refers to, in
  years: the years written, else the epochs' bounds; :func:`overlaps` asks
  whether it meets an interval (an epoch of the Space).
* :func:`set_refers_to` — written by hand or in bulk (``set_by`` hand |
  import): one field of the node, never an edge, never an attribution.

The drawing (a glyph of constant screen size, a vertical stroke, the snap of
the drawing tools) is the tool's: the rule is declared in
``em_visual_rules.render_modes.extractors_in_space`` (1.6.59).
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

#: ``ExtractorNode.data.refers_to`` (node datamodel 1.6.66)
REFERS_KEY = "refers_to"
SET_BY = ("hand", "import")
#: the qualia of the heights a reading gives (a spot height's top and bottom)
HEIGHT_QUALIA = ("elevation_max_absolute", "elevation_min_absolute")


def _type_of(node: Any) -> str:
    return str(getattr(node, "node_type", None) or type(node).__name__)


def _data(node: Any) -> Dict[str, Any]:
    d = getattr(node, "data", None)
    return d if isinstance(d, dict) else {}


def _index(graph: Any) -> Dict[str, Any]:
    out: Dict[Tuple[str, str], List[str]] = {}
    inn: Dict[Tuple[str, str], List[str]] = {}
    for e in graph.edges:
        out.setdefault((e.edge_source, e.edge_type), []).append(e.edge_target)
        inn.setdefault((e.edge_target, e.edge_type), []).append(e.edge_source)
    nodes = {n.node_id: n for n in graph.nodes}
    return {"out": out, "in": inn, "nodes": nodes}


def _removed(node: Any) -> bool:
    d = _data(node)
    return bool(d.get("removed") or d.get("_removed") or getattr(node, "removed", False))


def _num(v: Any) -> Optional[float]:
    if v is None or v == "" or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        from .spatiotemporal import _year  # noqa: PLC0415
        return _year(v)


def _epoch_bounds(graph: Any, epoch_id: Optional[str], ix: Optional[Dict[str, Any]] = None) -> Tuple[Optional[float], Optional[float]]:
    if not epoch_id:
        return None, None
    n = (ix["nodes"].get(epoch_id) if ix else graph.find_node_by_id(epoch_id))
    if n is None:
        return None, None
    return _num(getattr(n, "start_time", None)), _num(getattr(n, "end_time", None))


def refers_to_of(graph: Any, extractor_id: str, *, index: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The time the content of an extractor REFERS TO, as written
    (``data.refers_to``) and resolved in years: ``{from, to, from_epoch,
    to_epoch, uncertainty: {from, to}, set_by, note, years: [from, to]}`` —
    ``years`` the bounds in years (the years written win, else the start of
    ``from_epoch`` and the end of ``to_epoch``; an epoch alone on one side
    stands for both). None when nothing is written: no value is invented."""
    ix = index or _index(graph)
    n = ix["nodes"].get(extractor_id)
    if n is None:
        return None
    r = _refers_raw(ix, n)
    if not isinstance(r, dict) or not any(r.get(k) not in (None, "") for k in ("from", "to", "from_epoch", "to_epoch")):
        return None
    has = lambda k: r.get(k) not in (None, "")  # noqa: E731
    y0, y1 = _num(r.get("from")), _num(r.get("to"))
    # the epochs give the bounds the years do not write; an epoch alone on one
    # side (nothing on the other) stands for both: «in the imperial epoch»
    fe = r.get("from_epoch") if has("from_epoch") else (r.get("to_epoch") if not has("from") and has("to_epoch") else None)
    te = r.get("to_epoch") if has("to_epoch") else (r.get("from_epoch") if not has("to") and has("from_epoch") else None)
    if y0 is None and fe:
        y0 = _epoch_bounds(graph, fe, ix)[0]
    if y1 is None and te:
        y1 = _epoch_bounds(graph, te, ix)[1]
    u = r.get("uncertainty")
    if isinstance(u, dict):
        unc = {"from": _num(u.get("from")), "to": _num(u.get("to"))}
    else:
        v = _num(u)
        unc = {"from": v, "to": v}
    return {"from": r.get("from"), "to": r.get("to"), "from_epoch": r.get("from_epoch"), "to_epoch": r.get("to_epoch"),
            "uncertainty": unc, "set_by": r.get("set_by"), "note": r.get("note"), "years": [y0, y1]}


def _refers_raw(ix: Dict[str, Any], n: Any) -> Optional[Dict[str, Any]]:
    """The interval as written: the property ``refers_to_time`` the extractor
    states (MICRO-PT18), else ``data.refers_to`` (a file before PT18)."""
    from .readings import REFERS_QUALE, _quale  # noqa: PLC0415
    for pid in ix["in"].get((n.node_id, "has_data_provenance"), []):
        p = ix["nodes"].get(pid)
        if p is not None and _type_of(p) == "property" and _quale(p) == REFERS_QUALE:
            v = getattr(p, "value", None)
            v = _data(p).get("value") if v is None else v
            if isinstance(v, dict):
                return v
    r = _data(n).get(REFERS_KEY)
    return r if isinstance(r, dict) else None


def overlaps(years: Sequence[Optional[float]], start: Optional[float], end: Optional[float], *,
             uncertainty: Optional[Dict[str, Optional[float]]] = None) -> bool:
    """Does the interval [from, to] (a bound None = open) meet [start, end]
    (an epoch; None = open)? The uncertainty widens the interval on each side."""
    y0, y1 = (list(years) + [None, None])[:2]
    u = uncertainty or {}
    if y0 is not None and u.get("from"):
        y0 = y0 - float(u["from"])
    if y1 is not None and u.get("to"):
        y1 = y1 + float(u["to"])
    if y0 is not None and y1 is not None and y0 > y1:
        y0, y1 = y1, y0
    if end is not None and y0 is not None and y0 > end:
        return False
    if start is not None and y1 is not None and y1 < start:
        return False
    return True


def set_refers_to(graph: Any, extractor_ids: Iterable[str], *, start: Any = None, end: Any = None,
                  from_epoch: Optional[str] = None, to_epoch: Optional[str] = None,
                  uncertainty: Any = None, set_by: str = "hand", note: Optional[str] = None,
                  only_unset: bool = False) -> Dict[str, Any]:
    """Write ``data.refers_to`` on the extractors (one field of the node:
    never an edge, never an attribution). Nothing given clears it.
    ``only_unset``: leave the ones that already have one (an import in bulk
    does not overwrite what a person wrote). ``{written, cleared, kept,
    refused: [{id, why}]}``."""
    if set_by not in SET_BY:
        raise ValueError(f"set_by is one of {SET_BY}, not {set_by!r}")
    for ep in (from_epoch, to_epoch):
        if ep and graph.find_node_by_id(ep) is None:
            raise KeyError(f"no epoch {ep!r} in this graph")
    val: Dict[str, Any] = {}
    if start not in (None, ""):
        val["from"] = start
    if end not in (None, ""):
        val["to"] = end
    if from_epoch:
        val["from_epoch"] = from_epoch
    if to_epoch:
        val["to_epoch"] = to_epoch
    if uncertainty not in (None, "", {}):
        val["uncertainty"] = uncertainty
    if val:
        val["set_by"] = set_by
        if note:
            val["note"] = note
    from . import readings as R  # noqa: PLC0415
    out: Dict[str, Any] = {"written": [], "cleared": [], "kept": [], "refused": []}
    for xid in extractor_ids:
        n = graph.find_node_by_id(xid)
        if n is None or _type_of(n) != "extractor":
            out["refused"].append({"id": xid, "why": "not an extractor of the graph"})
            continue
        if not isinstance(getattr(n, "data", None), dict):
            n.data = {}
        legacy = n.data.pop(REFERS_KEY, None) if REFERS_KEY in n.data else None
        if isinstance(legacy, dict) and legacy and R._existing(graph, xid, R.REFERS_QUALE) is None:
            # a file before MICRO-PT18: what was written becomes the property first
            R.assert_reading(graph, xid, R.REFERS_QUALE, dict(legacy))
        cur = R._existing(graph, xid, R.REFERS_QUALE)
        if only_unset and cur is not None:
            out["kept"].append(xid)
            continue
        if val:
            # MICRO-PT18: a property the extractor states (provenance); of
            # scope ACT (MICRO-PT21): never tied to a unit — the unit's time
            # is its epoch
            R.assert_reading(graph, xid, R.REFERS_QUALE, dict(val))
            out["written"].append(xid)
        elif cur is not None:
            R.clear_reading(graph, xid, R.REFERS_QUALE)
            out["cleared"].append(xid)
    return out


def _region_vertices(reg: Any) -> List[List[float]]:
    coords = getattr(reg, "coords", None) or _data(reg).get("coords") or []
    out = []
    for c in coords if isinstance(coords, (list, tuple)) else []:
        if isinstance(c, (list, tuple)) and len(c) >= 2:
            try:
                out.append([float(c[0]), float(c[1]), float(c[2]) if len(c) > 2 and c[2] is not None else 0.0])
            except (TypeError, ValueError):
                continue
    return out


def _document_of(ix: Dict[str, Any], xid: str, region: Optional[str]) -> Optional[str]:
    """The document an extractor reads: directly, through its region
    (is_on_resource → a document), or through the model the region is on
    (the document that has that representation model)."""
    nodes = ix["nodes"]
    for t in ix["out"].get((xid, "extracted_from"), []):
        if _type_of(nodes.get(t)) == "document":
            return t
    if region:
        for r in ix["out"].get((region, "is_on_resource"), []):
            if _type_of(nodes.get(r)) == "document":
                return r
            for etype in ("has_representation_model", "has_representation_model_doc"):
                for d in ix["in"].get((r, etype), []):
                    if _type_of(nodes.get(d)) == "document":
                        return d
        rid = _data(nodes.get(region)).get("resource_id") if nodes.get(region) is not None else None
        if rid and _type_of(nodes.get(rid)) == "document":
            return rid
    return None


def _campaigns_by_document(graph: Any, ix: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """document → the DTC acquisition (a campaign: coring, photogrammetric…)
    whose outputs the document cites (acquisition → resource ← document)."""
    out: Dict[str, Dict[str, Any]] = {}
    nodes = ix["nodes"]
    for n in graph.nodes:
        if _type_of(n) != "dtc_acquisition" or _removed(n):
            continue
        for rid in ix["out"].get((n.node_id, "dtc_had_output"), []):
            for d in ix["in"].get((rid, "has_linked_resource"), []):
                if _type_of(nodes.get(d)) == "document" and d not in out:
                    out[d] = {"id": n.node_id, "name": getattr(n, "name", None) or n.node_id,
                              "kind": _data(n).get("dtc_kind")}
    return out


def _heights(ix: Dict[str, Any], xid: str) -> Dict[str, Optional[float]]:
    """The heights of a reading: those it states, else those its place
    combiner wrote from its depths along the core (MICRO-PT21)."""
    from . import readings as R  # noqa: PLC0415
    out: Dict[str, Optional[float]] = {}
    nodes = ix["nodes"]
    pids = list(ix["in"].get((xid, "has_data_provenance"), []))
    c = R.place_combiner_of(None, xid, index=ix)
    if c is not None:
        pids += [p for p in ix["in"].get((c, "has_data_provenance"), [])]
    for pid in pids:
        p = nodes.get(pid)
        if p is None or _type_of(p) != "property":
            continue
        q = getattr(p, "property_type", None) or _data(p).get("property_type") or getattr(p, "name", None)
        if q in HEIGHT_QUALIA and q not in out:
            v = getattr(p, "value", None)
            out[q] = _num(v if v is not None else _data(p).get("value"))
    return out


def _quale(p: Any) -> Optional[str]:
    return getattr(p, "property_type", None) or _data(p).get("property_type") or getattr(p, "name", None)


def _linked(ix: Dict[str, Any], xid: str) -> Dict[str, Any]:
    """Does the extractor already feed a property? Directly
    (property → has_data_provenance → it) or through a combiner that combines
    it and that a property cites. The HEIGHTS a reading gives to its own USD
    (elevation_max/min_absolute of a documentary unit: a spot height's
    values, written with it at import) are its CONTENT, not a link a person
    made: they are ``own`` and do not make it «linked» [MICRO-PT14: the
    filter «già collegato a una proprietà / non ancora» asks for the
    attribution still to do]. ``{linked, properties, units, own}``."""
    nodes = ix["nodes"]
    props = [p for p in ix["in"].get((xid, "has_data_provenance"), []) if _type_of(nodes.get(p)) == "property"]
    for c in ix["in"].get((xid, "combines"), []):
        props += [p for p in ix["in"].get((c, "has_data_provenance"), []) if _type_of(nodes.get(p)) == "property"]
    own, other = [], []
    for p in sorted(set(props)):
        us = ix["in"].get((p, "has_property"), [])
        # MICRO-PT18: what the reading STATES about what it read (its heights,
        # types, category, depths, the time it refers to, its own place) is its
        # content — on its own USD or on no unit yet («to link») — not a link
        if _quale(nodes.get(p)) in _OWN_QUALIA and all(_type_of(nodes.get(u)) == "USD" for u in us):
            own.append(p)
        else:
            other.append(p)
    units = sorted({u for p in other for u in ix["in"].get((p, "has_property"), [])})
    return {"linked": bool(other), "properties": other, "units": units, "own": own}


def _own_qualia() -> Tuple[str, ...]:
    from .readings import POSITION_QUALE, READING_QUALIA  # noqa: PLC0415
    return READING_QUALIA + (POSITION_QUALE,)


_OWN_QUALIA = _own_qualia()


def _kind_of(n: Any, rd: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """The kind of an extractor as the Space colours and filters it: the
    community package's ``em_kind`` (1.6.50), else a spot height's code and
    category (1.6.64), else the ``point_type`` a drawing tool wrote, else none."""
    d = _data(n)
    attrs = getattr(n, "attributes", None) or {}
    sp = d.get("spot_height") if isinstance(d.get("spot_height"), dict) else None
    if rd:
        from .readings import CATEGORY_QUALE, TYPE_QUALIA  # noqa: PLC0415
        if any(q in rd for q in TYPE_QUALIA + (CATEGORY_QUALE,)):
            tmax, tmin, cat = rd.get(TYPE_QUALIA[0]) or {}, rd.get(TYPE_QUALIA[1]) or {}, rd.get(CATEGORY_QUALE) or {}
            sp = {"type_max": tmax.get("value"), "type_min": tmin.get("value"), "category": cat.get("value"),
                  "concept_max": tmax.get("concept"), "concept_min": tmin.get("concept"),
                  "category_concept": cat.get("concept")}
    if d.get("em_kind"):
        return {"kind": str(d["em_kind"]), "family": "package", "code": None, "category": None}
    if sp:
        code = sp.get("type_max") or sp.get("type_min")
        # MICRO-PT16: the concepts the reading's code and category resolve to
        # in their vocabularies (written by the mapped import), so a profile's
        # colour scheme keyed by concept can colour them
        return {"kind": "spot_height", "family": "spot_height",
                "code": str(code).strip().upper() if code else None, "category": sp.get("category"),
                "code_concept": sp.get("concept_max") or sp.get("concept_min") or None,
                "category_concept": sp.get("category_concept") or None}
    pt = attrs.get("point_type") or d.get("point_type")
    if pt:
        return {"kind": f"point_type:{pt}", "family": "drawn", "code": None, "category": None}
    return {"kind": None, "family": None, "code": None, "category": None}


def placed_extractors(graph: Any) -> Dict[str, Any]:
    """Every extractor with a place, for the Space (MICRO-PT14).

    ``{items: [{extractor, name, description, frame (world | model), crs,
    region, on (the node the region is on), kind, family, code, category,
    vertices [[x, y, z]], top, bottom (heights when the reading has both),
    document, document_name, document_date [start, end] (years), campaign
    {id, name, kind} | None, act [start, end], refers_to (refers_to_of) |
    None, linked, properties, units}], documents: [{id, name, date, campaign,
    count}], campaigns: [{id, name, kind, documents, count}], kinds:
    [{kind, family, count}]}`` — ordered by document, then name."""
    from .spatiotemporal import own_time  # noqa: PLC0415
    ix = _index(graph)
    nodes = ix["nodes"]
    camp = _campaigns_by_document(graph, ix)
    items: List[Dict[str, Any]] = []
    doc_date: Dict[str, List[Optional[float]]] = {}
    for n in graph.nodes:
        if _type_of(n) != "extractor" or _removed(n):
            continue
        region = None
        verts: List[List[float]] = []
        for t in ix["out"].get((n.node_id, "extracted_from"), []):
            r = nodes.get(t)
            if r is not None and _type_of(r) == "annotation_region" and not _removed(r):
                vs = _region_vertices(r)
                if vs:
                    region, verts = r, vs
                    break
        from . import readings as R  # noqa: PLC0415
        rd = R.readings_of(graph, n.node_id, index=ix)
        track = None
        if region is None:
            # MICRO-PT18: the place in the world of a reading is DERIVED (its own
            # position, else its document's georeference with the depths along
            # the core), never written
            where = R.reading_position(graph, n.node_id, index=ix)
            if where is None or where.get("source") == "region":
                continue
            top, bot = where.get("top"), where.get("bottom")
            first = top or bot or [where["position"][0], where["position"][1], None]
            verts = [[float(first[0]), float(first[1]), float(first[2]) if first[2] is not None else 0.0]]
            if top and bot and top[2] is not None and bot[2] is not None:
                track = [[float(c) for c in top], [float(c) for c in bot]]
            frame, crs, on = "world", where.get("crs"), None
            doc = _document_of(ix, n.node_id, None)
        else:
            from .nodes.annotation_region_node import is_world_crs  # noqa: PLC0415
            crs = getattr(region, "crs", None) or _data(region).get("crs")
            frame = "world" if is_world_crs(crs) else "model"
            crs = crs if frame == "world" else None
            on = (ix["out"].get((region.node_id, "is_on_resource"), []) or [None])[0]
            doc = _document_of(ix, n.node_id, region.node_id)
        dn = nodes.get(doc) if doc else None
        if doc and doc not in doc_date:
            doc_date[doc] = [own_time(graph, dn, "absolute_time_start"), own_time(graph, dn, "absolute_time_end")] if dn is not None else [None, None]
        hs = _heights(ix, n.node_id)
        top, bottom = hs.get("elevation_max_absolute"), hs.get("elevation_min_absolute")
        d = _data(n)
        k = _kind_of(n, rd)
        ln = _linked(ix, n.node_id)
        items.append({
            "extractor": n.node_id, "name": getattr(n, "name", None) or n.node_id,
            "description": getattr(n, "description", None) or None,
            "frame": frame, "crs": crs, "region": region.node_id if region is not None else None, "on": on,
            **k, "vertices": verts, "top": top, "bottom": bottom, "track": track,
            "document": doc, "document_name": (getattr(dn, "name", None) if dn is not None else None),
            "document_date": doc_date.get(doc, [None, None]) if doc else [None, None],
            "campaign": camp.get(doc) if doc else None,
            "act": [_num(d.get("act_start")), _num(d.get("act_end"))],
            "refers_to": refers_to_of(graph, n.node_id, index=ix),
            **ln,
        })
    items.sort(key=lambda x: (str(x.get("document_name") or "~"), str(x["name"])))
    docs: Dict[str, Dict[str, Any]] = {}
    camps: Dict[str, Dict[str, Any]] = {}
    kinds: Dict[str, Dict[str, Any]] = {}
    for it in items:
        dk = it["document"] or ""
        dd = docs.setdefault(dk, {"id": it["document"], "name": it["document_name"], "date": it["document_date"],
                                  "campaign": (it["campaign"] or {}).get("id"), "count": 0})
        dd["count"] += 1
        if it["campaign"]:
            c = camps.setdefault(it["campaign"]["id"], {**it["campaign"], "documents": [], "count": 0})
            c["count"] += 1
            if it["document"] and it["document"] not in c["documents"]:
                c["documents"].append(it["document"])
        kk = it["kind"] or ""
        kd = kinds.setdefault(kk, {"kind": it["kind"], "family": it["family"], "count": 0})
        kd["count"] += 1
    return {"items": items,
            "documents": sorted(docs.values(), key=lambda x: str(x["name"] or "~")),
            "campaigns": sorted(camps.values(), key=lambda x: str(x["name"])),
            "kinds": sorted(kinds.values(), key=lambda x: str(x["kind"] or "~"))}


def matches(item: Dict[str, Any], filters: Optional[Dict[str, Any]] = None) -> bool:
    """Does a placed extractor pass the Space's filters? ``filters`` =
    ``{documents: [id], campaigns: [id], kinds: [kind], codes: [code],
    categories: [acronym], refers: [start, end] (an epoch's bounds: the
    extractor's refers_to must meet them; one without refers_to does NOT pass),
    document_date: [start, end] (the document's date inside), linked: true |
    false}`` — a key absent or empty does not filter. The same rule the tool
    applies live (EMStudio's extractors-space.ts)."""
    f = filters or {}
    if f.get("documents") and item.get("document") not in f["documents"]:
        return False
    if f.get("campaigns") and (item.get("campaign") or {}).get("id") not in f["campaigns"]:
        return False
    if f.get("kinds") and item.get("kind") not in f["kinds"]:
        return False
    if f.get("codes") and item.get("code") not in f["codes"]:
        return False
    if f.get("categories") and item.get("category") not in f["categories"]:
        return False
    if f.get("linked") is not None and bool(item.get("linked")) != bool(f["linked"]):
        return False
    rf = f.get("refers")
    if rf:
        r = item.get("refers_to")
        if not r:
            return False
        if not overlaps(r["years"], rf[0], rf[1], uncertainty=r.get("uncertainty")):
            return False
    dd = f.get("document_date")
    if dd:
        y0, y1 = (item.get("document_date") or [None, None])[:2]
        y = y0 if y0 is not None else y1
        if y is None:
            return False
        if (dd[0] is not None and y < dd[0]) or (dd[1] is not None and y > dd[1]):
            return False
    return True
