"""The notes a GraphML has and the study made from it has not (MICRO-COL11,
E.D. 28 Dec 2026, 15:19).

Until MICRO-COL8 the GraphML importer skipped the yellow boxes, so the studies
opened before 28 December 2026 lost their working notes. :func:`plan` says what
would come back, :func:`recover` puts it in a copy of the em.json document.

**Only the notes.** The document is edited as it is written, never loaded into a
graph and saved again: that would bring the migrations of the reader with it.
What is added is the note, its ``is_about`` and its ``has_author``, and, when
the document counts its versions, a new version. An author the study has not is
said, not added.

**A link only where the line is** (or where our own exporter wrote it in the
GraphML) and the node is found without doubt: by its id, else by its type and
name, when one node only has them on each side. Otherwise the note comes in
without that link, and the plan says the name looked for and why.

**Again does not double.** A note is recognised by its id (the EMID yEd keeps,
else the id computed from text and place), whatever the study made of it since;
else by an identical text. The study wins, nothing of it is touched.

**A note taken away by hand does not come back** (MICRO-COL12, E.D. 28 Dec 2026,
17:04). The file keeps the ids of the notes already taken
(:data:`s3dgraphy.notes.IMPORTED_NOTES`): one of them that is no longer in the
study was removed there, also when all were, and is WITHHELD until asked for by
``include``. A note the list has not is new, written in yEd later, and comes in
— unless nobody can tell: a study with notes taken before the list existed, or a
list with ids this file no longer has (a note without an EMID, moved in yEd, gets
another id). Then it is withheld as well. :func:`recover` puts every note of the
GraphML in the list.
"""

from __future__ import annotations

import contextlib
import copy
import io
import os
import tempfile
from collections import Counter
from typing import Any, Dict, Iterable, List, Optional, Tuple, Union

from .notes import (ABOUT, AUTHOR, IMPORTED_NOTES, NOTE_TYPE, imported_notes, note_boxes,
                    note_title, set_note_boxes)

#: What happens to a note of the GraphML.
ADD, PRESENT, REMOVED, WITHHELD, TAKEN = "add", "present", "removed", "withheld", "id_taken"

ALL = "all"

#: Below this share of the GraphML's nodes found in the study, it is another
#: study's file (the Basilica against the Great Temple: 7 of 2959, epochs and
#: documents with the same name; against its own studies: all of them).
MIN_SHARE = 0.1


def _name(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get("default") or next(iter(value.values()), "")
    return str(value or "").strip()


def _text(value: Any) -> str:
    return " ".join(_name(value).split())


def _key(node_type: Any, name: Any, data: Any) -> Tuple[str, str, str]:
    """What tells a node from another when the id does not: its type, its name
    and, for a person, the surname."""
    return str(node_type or ""), _name(name), _name((data or {}).get("surname"))


# ── the two sides ────────────────────────────────────────────────────────────

class _Sheet:
    """The GraphML, read by the importer: the graph, and every line that
    touches a note, those to a node the importer left out included."""

    def __init__(self, graphml: Union[str, bytes], filename: Optional[str] = None):
        from .graph import Graph
        from .importer.import_graphml import GraphMLImporter, _G_NS
        raw = graphml.encode("utf-8") if isinstance(graphml, str) else graphml
        fd, path = tempfile.mkstemp(suffix=".graphml")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(raw)
            imp = GraphMLImporter(path, Graph(graph_id="imported_graph"), filename or "")
            with contextlib.redirect_stdout(io.StringIO()):      # it narrates
                self.graph = imp.parse()
        finally:
            os.unlink(path)
        self.nodes = {n.node_id: n for n in self.graph.nodes}
        self.notes = [n for n in self.graph.nodes if n.node_type == NOTE_TYPE]
        self.rects, self.groups = imp.note_rects, imp.note_groups
        #: the nodes somebody drew: not the graph's own, that every file has
        self.drawn = [i for i in self.rects if i in self.nodes and self.nodes[i].node_type != NOTE_TYPE]
        self.keys = Counter(_key(n.node_type, n.name, getattr(n, "data", None))
                            for n in self.graph.nodes)
        self.names = Counter(_name(n.name) for n in self.graph.nodes)

        ids = {n.node_id for n in self.notes}
        #: (note id, target id | None, name, edge type, edge id, attributes)
        self.links: List[Tuple[str, Optional[str], str, str, str, Dict[str, Any]]] = []
        for e in self.graph.edges:
            if e.edge_source in ids and e.edge_type in (ABOUT, AUTHOR):
                other = self.nodes.get(e.edge_target)
                name = note_title(other) if e.edge_target in ids else _name(getattr(other, "name", ""))
                self.links.append((e.edge_source, e.edge_target, name, e.edge_type, e.edge_id,
                                   dict(getattr(e, "attributes", None) or {})))
        # a line to a node the importer left out made no edge
        left_out = {}
        for el in imp.graphml_tree.findall(f".//{_G_NS}node"):
            if el.get("id") not in imp.id_mapping:
                with contextlib.redirect_stdout(io.StringIO()):
                    try:
                        left_out[el.get("id")] = _name(imp.EM_extract_node_name(el)[0])
                    except Exception:  # noqa: BLE001 — a shape nobody reads has no name
                        left_out[el.get("id")] = ""
        self.names.update(n for n in left_out.values() if n)
        for el in imp.graphml_tree.findall(f".//{_G_NS}edge"):
            ends = (el.get("source"), el.get("target"))
            for a, b in (ends, ends[::-1]):
                note = imp.id_mapping.get(a)
                if note in ids and b in left_out:
                    self.links.append((note, None, left_out[b], ABOUT, "", {
                        "original_edge_id": el.get("id"), "original_source_id": ends[0],
                        "original_target_id": ends[1], "origin": "imported"}))


class _Study:
    """The sections of an em.json document that hold a graph of the study."""

    def __init__(self, doc: Dict[str, Any]):
        from .container import (is_container, is_dtc_corpus_member, is_periodizations_member,
                                is_shelf_member)
        from .crdt import is_removed
        if is_container(doc):
            self.sections = {gid: s for gid, s in doc["graphs"].items() if isinstance(s, dict)
                             and not (is_shelf_member(s) or is_periodizations_member(s)
                                      or is_dtc_corpus_member(s))}
        elif isinstance(doc, dict) and isinstance(doc.get("graph"), dict):
            s = doc["graph"]
            self.sections = {str(s.get("graph_id") or s.get("id") or "graph"): s}
        else:
            raise ValueError("not an em.json document: it has no graph")
        self.nodes: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self.by_key: Dict[str, Dict[Tuple[str, str, str], List[str]]] = {}
        self.by_name: Dict[str, Dict[str, List[str]]] = {}
        self.gone = set()
        for gid, s in self.sections.items():
            nodes = self.nodes[gid] = {n["id"]: n for n in s.get("nodes") or []
                                       if isinstance(n, dict) and n.get("id")}
            keys = self.by_key[gid] = {}
            names = self.by_name[gid] = {}
            for nid, n in nodes.items():
                if is_removed(n):
                    self.gone.add((gid, nid))
                    continue
                keys.setdefault(_key(n.get("node_type"), n.get("name"), n.get("data")), []).append(nid)
                names.setdefault(_name(n.get("name")), []).append(nid)

    def where(self, nid: str, first: str) -> Optional[str]:
        """The graph that has the node, ``first`` before the others; a graph
        where it is alive before one that keeps its trace only."""
        order = [first] + [g for g in self.nodes if g != first]
        have = [g for g in order if nid in self.nodes[g]]
        return next((g for g in have if (g, nid) not in self.gone), have[0] if have else None)


# ── finding a node ───────────────────────────────────────────────────────────

def _find(sheet: _Sheet, study: _Study, gid: str, target: Optional[str], name: str
          ) -> Tuple[Optional[str], Optional[str], str, str]:
    """→ (graph id, node id, how, why not). ``how``: ``id`` or ``name``."""
    node = sheet.nodes.get(target) if target else None
    if target:
        where = study.where(target, gid)
        if where is not None:
            if (where, target) in study.gone:
                return None, None, "", "removed_in_study"
            return where, target, "id", ""
    if not name:
        return None, None, "", "no_name"
    if node is not None:
        key = _key(node.node_type, node.name, getattr(node, "data", None))
        seen, hits = sheet.keys[key], study.by_key[gid].get(key, [])
    else:                                            # left out by the importer
        seen, hits = sheet.names[name], study.by_name[gid].get(name, [])
    if not hits:
        same_name = study.by_name[gid].get(name, [])
        return None, None, "", "other_type" if same_name else "not_in_study"
    if seen > 1:
        return None, None, "", "ambiguous_in_graphml"
    if len(hits) > 1:
        return None, None, "", "ambiguous_in_study"
    if hits[0] in sheet.nodes:                       # that one is another node here
        return None, None, "", "ambiguous_in_graphml"
    return gid, hits[0], "name", ""


#: Why a link was not rebuilt.
REASONS = {
    "removed_in_study": "the node was removed from the study",
    "no_name": "the node has no name in the GraphML and its id is not in the study",
    "not_in_study": "the study has no node with this name",
    "other_type": "the study has a node with this name, of another type",
    "ambiguous_in_study": "the study has more than one node with this name",
    "ambiguous_in_graphml": "the GraphML has more than one node with this name",
    "note_not_in_study": "it is a note that is not taken",
}


def _choose_graph(sheet: _Sheet, study: _Study, graph_id: Optional[str]) -> Tuple[str, int]:
    if graph_id is not None:
        if graph_id not in study.sections:
            raise ValueError(f"no graph {graph_id!r} in the study: one of {sorted(study.sections)}")
    others = sheet.drawn
    score = {}
    for gid in study.sections:
        score[gid] = sum(1 for n in others if n in study.nodes[gid]
                         or _find(sheet, study, gid, n, _name(sheet.nodes[n].name))[0] == gid)
    if graph_id is not None:
        return graph_id, score[graph_id]
    best = max(score.values(), default=0)
    if best < max(1, MIN_SHARE * len(others)):
        raise ValueError(f"only {best} of the {len(others)} nodes of this GraphML are in the study: is it "
                         f"the right file? To take its notes all the same, name the graph: one of "
                         f"{sorted(study.sections)}")
    winners = [g for g, s in score.items() if s == best]
    if len(winners) > 1:
        raise ValueError(f"more than one graph of the study matches the GraphML: name one of {winners}")
    return winners[0], best


# ── the plan ─────────────────────────────────────────────────────────────────

def _work(doc: Dict[str, Any], graphml: Union[str, bytes], graph_id: Optional[str],
          include: Union[str, Iterable[str]], filename: Optional[str]
          ) -> Tuple[Dict[str, Any], Dict[str, Dict[str, List[Any]]]]:
    from .exporter.emjson_exporter import _node_payload
    study, sheet = _Study(doc), _Sheet(graphml, filename)
    ids = [n.node_id for n in sheet.notes]
    wanted = set(ids) if include == ALL else {include} if isinstance(include, str) else set(include)
    if wanted - set(ids):
        raise ValueError(f"no such note in the GraphML: {sorted(wanted - set(ids))}")
    additions: Dict[str, Dict[str, List[Any]]] = {}
    if not ids:
        return {"graph_id": graph_id, "nodes_found": 0, "nodes_in_graphml": 0, "notes": [],
                "counts": {}, "boxes": {}}, additions
    gid, found = _choose_graph(sheet, study, graph_id)

    # 1 · which are in the study already
    status: Dict[str, str] = {}
    known: Dict[str, Tuple[str, str]] = {}           # note of the sheet → (graph, note of the study)
    how: Dict[str, str] = {}
    claimed = set()
    for nid in ids:
        where = study.where(nid, gid)
        if where is None:
            continue
        if study.nodes[where][nid].get("node_type") != NOTE_TYPE:
            status[nid] = TAKEN
            continue
        known[nid], how[nid] = (where, nid), "id"
        claimed.add((where, nid))
    by_text: Dict[str, List[Tuple[str, str]]] = {}
    for g in [gid] + [g for g in study.nodes if g != gid]:
        for nid, n in study.nodes[g].items():
            if n.get("node_type") == NOTE_TYPE and (g, nid) not in claimed and _text(n.get("description")):
                by_text.setdefault(_text(n.get("description")), []).append((g, nid))
    for n in sheet.notes:
        same = by_text.get(_text(n.description)) if n.node_id not in known and n.node_id not in status else None
        if same:
            known[n.node_id], how[n.node_id] = same.pop(0), "text"
    for nid, at in known.items():
        status[nid] = REMOVED if at in study.gone else PRESENT
    taken = set(imported_notes(doc))                 # MICRO-COL12
    met = bool(known) or bool(taken & set(ids))      # was this file taken before?
    doubt = met and bool(set(known) - taken or taken - set(ids))
    why_withheld: Dict[str, str] = {}
    for nid in ids:
        if nid not in status:
            why = "taken_before" if nid in taken else "not_known" if doubt else ""
            status[nid] = WITHHELD if why and nid not in wanted else ADD
            if status[nid] == WITHHELD:
                why_withheld[nid] = why

    # 2 · what the new ones are about
    used = {e.get("id") for s in study.sections.values()
            for e in list(s.get("edges") or []) + list(s.get("links") or []) if isinstance(e, dict)}
    new = {"nodes": [], "edges": [], "links": []}
    rows: List[Dict[str, Any]] = []
    for n in sheet.notes:
        nid = n.node_id
        row: Dict[str, Any] = {"id": nid, "status": status[nid], "title": note_title(n),
                               "text": n.description, "state": n.data.get("state"),
                               "date": n.data.get("date"), "study_id": None, "recognised_by": how.get(nid),
                               "why_withheld": why_withheld.get(nid),
                               "about": [], "authors": [], "not_linked": []}
        rows.append(row)
        if nid in known:
            row["study_id"] = known[nid][1]
            continue                                  # the study wins: nothing to say of its links
        done = set()
        for note, target, name, kind, edge_id, attrs in sheet.links:
            if note != nid:
                continue
            node = sheet.nodes.get(target) if target else None
            why = ""
            if target in status:                      # a note about a note
                if target in known and status[target] == PRESENT:
                    where, hit, by = known[target][0], known[target][1], how[target]
                elif status[target] == ADD:
                    where, hit, by = gid, target, "id"
                else:
                    where, hit, by, why = None, None, "", "note_not_in_study"
            else:
                where, hit, by, why = _find(sheet, study, gid, target, name)
            what = {"name": name, "node_type": getattr(node, "node_type", None), "edge_type": kind}
            if hit is None:
                row["not_linked"].append(dict(what, why=why, reason=REASONS[why]))
                continue
            if (kind, where, hit) in done:
                continue
            done.add((kind, where, hit))
            there = study.nodes[where].get(hit) or {}
            row["authors" if kind == AUTHOR else "about"].append(
                {"id": hit, "name": _name(there.get("name")) or name,
                 "node_type": there.get("node_type") or what["node_type"], "graph_id": where, "found_by": by})
            if status[nid] != ADD:
                continue
            if not edge_id or edge_id in used:
                edge_id = f"{nid}_{kind}_{hit}"
            used.add(edge_id)
            edge: Dict[str, Any] = {"id": edge_id, "edge_type": kind, "source": nid,
                                    "target": hit if where == gid else {"graph_id": where, "node_id": hit}}
            if attrs:
                edge["attributes"] = attrs
            new["edges" if where == gid else "links"].append(edge)
        if status[nid] == ADD:
            new["nodes"].append(_node_payload(n))
    if new["nodes"]:
        additions[gid] = new

    # 3 · where they were drawn, beside a node the study has
    here = {}
    for t in sheet.drawn:
        where, hit, _by, _why = _find(sheet, study, gid, t, _name(sheet.nodes[t].name))
        if where == gid:
            here[t] = hit
    set_note_boxes(sheet.graph, {k: r for k, r in sheet.rects.items() if k in here or k in status},
                   sheet.groups)
    boxes = {}
    for nid, box in note_boxes(sheet.graph).items():
        if box["beside"]:
            box["beside"]["node"] = here[box["beside"]["node"]]
        if box["group"]:
            box["group"] = here.get(box["group"])
        boxes[known[nid][1] if nid in known else nid] = box
    counts = Counter(status[i] for i in ids)
    return {"graph_id": gid, "nodes_found": found,
            "nodes_in_graphml": len(sheet.drawn), "notes": rows,
            "counts": {k: counts[k] for k in (ADD, PRESENT, WITHHELD, REMOVED, TAKEN) if counts[k]},
            "boxes": boxes}, additions


def plan(doc: Dict[str, Any], graphml: Union[str, bytes], *, graph_id: Optional[str] = None,
         include: Union[str, Iterable[str]] = (), filename: Optional[str] = None) -> Dict[str, Any]:
    """What :func:`recover` would do. Writes nothing::

        {graph_id, nodes_found, nodes_in_graphml,   # of those drawn: is it the right file?
         counts: {add, present, withheld, removed, id_taken},   # those not zero
         notes: [{id, status, title, text, state, date,
                  study_id, recognised_by,          # "id" | "text", if in the study
                  why_withheld,                     # "taken_before" | "not_known"
                  about, authors: [{id, name, node_type, graph_id, found_by}],
                  not_linked: [{name, node_type, edge_type, why, reason}]}],
         boxes}                                     # as notes.note_boxes, ids of the study

    ``status``: ``add``; ``present`` in the study, which is left as it is;
    ``removed`` there, with its trace; ``withheld``, see the module;
    ``id_taken``, its id is another node of the study. ``boxes`` has every note
    of the file, so an editor can ask again after the notes are in.

    ``graph_id``: the graph of the study, when more than one could be it.
    ``include``: the ids of withheld notes to take all the same, or ``"all"``.
    ``filename``: the name of the GraphML, that the notes keep in
    ``data.imported_from``."""
    return _work(doc, graphml, graph_id, include, filename)[0]


def recover(doc: Dict[str, Any], graphml: Union[str, bytes], *, graph_id: Optional[str] = None,
            include: Union[str, Iterable[str]] = (), at: Optional[str] = None,
            filename: Optional[str] = None
            ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """The document with the notes marked ``add`` by :func:`plan` → ``(new
    document, plan)``. ``doc`` is not touched. A document that counts its
    versions gets the next one (``at``: its instant), as at every save that
    changes the content. The list of the notes already taken gains every note of
    the GraphML, and is not content: with nothing to add, the first time, only
    the list changes; then the copy is equal to ``doc``."""
    from .container import GRAPHS_KEY, VERSION_KEY, content_digest, is_container
    report, additions = _work(doc, graphml, graph_id, include, filename)
    out = copy.deepcopy(doc)
    for gid, new in additions.items():
        section = out[GRAPHS_KEY][gid] if is_container(out) else out["graph"]
        for key, items in new.items():
            if items:
                section[key] = list(section.get(key) or []) + items
    version = out.get(VERSION_KEY)
    if additions and is_container(out) and isinstance(version, dict):
        from .container import ProjectVersion
        from .editorial import now_iso
        old = ProjectVersion.from_dict(version)
        version.update(number=old.number + 1, id=content_digest(out), modified_at=at or now_iso())
        if old.id:
            version["was_revision_of"] = old.id
    seen = imported_notes(doc, [r["id"] for r in report["notes"] if r["status"] != TAKEN])
    if seen != imported_notes(doc) and isinstance(out.get(IMPORTED_NOTES, []), list):
        out[IMPORTED_NOTES] = seen
    return out, report


# ── files ────────────────────────────────────────────────────────────────────

def dump_like(doc: Dict[str, Any], raw: str) -> str:
    """``doc`` as JSON in the layout of ``raw``, the text it was read from: a
    file that gains twelve notes differs by twelve notes."""
    import json
    first = raw.lstrip("\ufeff \t\r\n")[1:]
    line = first.split("\n", 2)
    indent: Optional[Union[int, str]] = None
    if len(line) > 1 and not line[0].strip():
        lead = line[1][:len(line[1]) - len(line[1].lstrip())]
        indent = lead or None
    compact = indent is None and '":' in raw and '": ' not in raw[:2000]
    text = json.dumps(doc, ensure_ascii=raw.isascii() and "\\u" in raw, indent=indent,
                      separators=(",", ":") if compact else None)
    return text + ("\n" if raw.endswith("\n") else "")


def format_plan(report: Dict[str, Any], *, done: bool = False) -> str:
    """The plan in words, for a terminal."""
    if not report["notes"]:
        return "The GraphML has no notes."
    words = {ADD: "added" if done else "to add", PRESENT: "already in the study, left as it is",
             "taken_before": "withheld: already taken once and no longer in the study, so removed there "
                             "(--include to take it again)",
             "not_known": "withheld: not in the study, and nobody can tell whether it was removed there "
                          "or written in the GraphML later (--include to take it)",
             REMOVED: "removed from the study: it does not come back",
             TAKEN: "its id belongs to another node of the study: left out"}
    out = [f"graph {report['graph_id']}: {report['nodes_found']} of the "
           f"{report['nodes_in_graphml']} nodes of the GraphML are in it",
           ", ".join(f"{v} {k}" for k, v in report["counts"].items())]
    for r in report["notes"]:
        out += ["", f"[{r['status']}] {r['id']}  {words[r['why_withheld'] or r['status']]}"]
        out += ["    " + l for l in str(r["text"] or "").splitlines()]
        if r["study_id"]:
            continue
        for a in r["about"]:
            out.append(f"    about: {a['name']} ({a['node_type']}), found by its {a['found_by']}")
        for a in r["authors"]:
            out.append(f"    author: {a['name']}")
        for a in r["not_linked"]:
            out.append(f"    not linked ({a['edge_type']}): «{a['name']}», {a['reason']}")
        if not r["about"]:
            out.append("    not attached" + ("" if any(a["edge_type"] == ABOUT for a in r["not_linked"])
                                             else ": no line leaves it in the GraphML"))
    return "\n".join(out)


__all__ = ["ADD", "PRESENT", "REMOVED", "WITHHELD", "TAKEN", "ALL", "REASONS", "plan", "recover",
           "dump_like", "format_plan"]
