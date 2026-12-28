"""The container and its graphs: what is wrong, and — with ``apply`` — the
cures that may be applied (the safe ones always, the others only when the
caller chose them).

Works on the JSON document as it is, never through :class:`Graph`: the reader
migrates and normalises on load, and a repairer that went through it would
hand back a different document. The rules about what the reader keeps and what
it drops are the reader's own (``importer.emjson_importer``,
``container.parse_container``), measured (MICRO-RIP1) and mirrored here.
"""

from __future__ import annotations

import copy
import json
import re
import uuid
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Dict, List, Mapping, Optional, Tuple

from .. import aside
from .model import (Action, Finding, InvalidSignature, Loss, Remnant, Where)
from .reading import choice_for, finding, line_col

_ID_AT = re.compile(r'"id"\s*:\s*"((?:[^"\\]|\\.)*)"')


@dataclass
class Exam:
    findings: List[Finding] = field(default_factory=list)
    actions: List[Action] = field(default_factory=list)
    lost: List[Loss] = field(default_factory=list)
    remnants: List[Remnant] = field(default_factory=list)
    invalid: List[InvalidSignature] = field(default_factory=list)
    changed: bool = False


def _canon(v: Any) -> str:
    try:
        return json.dumps(v, sort_keys=True, ensure_ascii=False, default=str)
    except Exception:  # noqa: BLE001
        return repr(v)


class _Locator:
    """Line and column of a record's id in the text, built once on demand."""

    def __init__(self, text: Optional[str]):
        self.text = text
        self.index: Optional[Dict[str, int]] = None
        self.starts: Optional[List[int]] = None

    def _line_col(self, off: int) -> Tuple[int, int]:
        import bisect
        if self.starts is None:
            self.starts = [0] + [m.end() for m in re.finditer("\n", self.text)]
        i = bisect.bisect_right(self.starts, off) - 1
        return i + 1, off - self.starts[i] + 1

    def where(self, graph_id=None, item_id=None, path=()) -> Where:
        line = col = off = None
        if self.text is not None and item_id is not None:
            if self.index is None:
                self.index = {}
                for m in _ID_AT.finditer(self.text):
                    self.index.setdefault(m.group(1), m.start())
            raw = json.dumps(str(item_id), ensure_ascii=False)[1:-1]
            off = self.index.get(raw)
            if off is not None:
                line, col = self._line_col(off)
        return Where(offset=off, line=line, column=col,
                     graph_id=None if graph_id is None else str(graph_id),
                     item_id=None if item_id is None else str(item_id),
                     path=tuple(path))


# ── what the datamodel knows ─────────────────────────────────────────────────

def _node_type_known(t: Any) -> bool:
    if not isinstance(t, str):
        return False
    from ..importer.emjson_importer import (_LEGACY_NODE_TYPE_ALIASES,
                                            _LEGACY_NODE_TYPE_MIGRATIONS)
    from ..nodes.cidoc_entity_node import node_class_for_type
    t = _LEGACY_NODE_TYPE_ALIASES.get(t, t)
    return (t == "Node" or t in _LEGACY_NODE_TYPE_MIGRATIONS
            or node_class_for_type(t) is not None)


def _is_epoch(t: Any) -> bool:
    if not isinstance(t, str):
        return False
    from ..nodes.cidoc_entity_node import node_class_for_type
    from ..nodes.epoch_node import EpochNode
    cls = node_class_for_type(t)
    return isinstance(cls, type) and issubclass(cls, EpochNode)


def _edge_type_known(t: Any) -> bool:
    if not isinstance(t, str):
        return False
    from ..edges import get_connections_datamodel
    from ..edges.edge import _cidoc_property
    return (get_connections_datamodel().get_edge_definition(t) is not None
            or _cidoc_property(t) is not None)


def _ordering():
    from ..diagnostics import _SOURCE_IS_MORE_RECENT, _TARGET_IS_MORE_RECENT
    return _SOURCE_IS_MORE_RECENT | _TARGET_IS_MORE_RECENT


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v


def _label(node: Dict[str, Any]) -> str:
    name = node.get("name")
    nid = node.get("id")
    return f"«{name}» ({nid})" if name not in (None, "") else f"{nid}"


# ── the examination ──────────────────────────────────────────────────────────

def examine(doc: Any, *, choices: Optional[Mapping[str, str]] = None,
            apply: bool = False, text: Optional[str] = None,
            check_version: bool = True) -> Exam:
    """Container and graph faults of ``doc``. With ``apply`` the document is
    changed IN PLACE (the caller hands a copy)."""
    ex = Exam()
    if not isinstance(doc, dict):
        return ex
    ctx = _Ctx(doc, choices or {}, apply, _Locator(text), ex)
    # what the file ALREADY keeps aside, before this repair adds to it
    held = copy.deepcopy(doc.get(aside.SET_ASIDE_KEY))
    ctx.header()
    sections = ctx.sections()
    if sections is None:
        return ex
    for path, key, sec in sections:
        ctx.graph(path, key, sec)
    ctx.set_aside(held)
    ctx.duplicate_graph_ids(sections)
    ctx.active(sections)
    if check_version:
        ctx.version()
    return ex


class _Ctx:
    def __init__(self, doc, choices, apply, loc, ex):
        self.doc = doc
        self.choices = choices
        self.apply = apply
        self.loc = loc
        self.ex = ex

    # helpers
    def find(self, f: Finding) -> Finding:
        self.ex.findings.append(f)
        return f

    def choice(self, code: str, key: str) -> Optional[str]:
        return choice_for(self.choices, code, key) if self.apply else None

    def act(self, code, message, where, choice=None):
        self.ex.actions.append(Action(code, message, where, choice=choice))
        self.ex.changed = True

    def keep_aside(self, code, reason, where, value, lost_what):
        self.ex.remnants.append(Remnant(code, reason, where, value=value))
        self.ex.lost.append(Loss(code, lost_what, where))

    def out_of_graph(self, code, reason, where, value, gid, kind):
        """MICRO-EXT2 · out of the graph and still in the file. It is a remnant
        too, so a caller that reads the remnants (the node, for the files with
        closed rights) finds it as before."""
        section = self.doc.setdefault(aside.SET_ASIDE_KEY, {})
        if not isinstance(section, dict) or not isinstance(section.get(gid, {}), dict):
            return self.keep_aside(code, reason, where, value, reason)
        aside.put(section.setdefault(gid, {}), kind, value)
        self.ex.remnants.append(Remnant(code, reason, where, value=value))
        self.ex.lost.append(Loss(code, f"{reason} (out of the graph, kept in the file)",
                                 where, kept=True))

    # ── header ───────────────────────────────────────────────────────────────
    def header(self) -> None:
        from ..container import is_container
        from ..exporter.emjson_exporter import SCHEMA_VERSION
        from ..importer.emjson_importer import schema_version_of
        doc = self.doc
        if "graphs" in doc and not isinstance(doc["graphs"], dict):
            self._graphs_block()
        container = is_container(doc)
        header = doc.get("header")
        need = (not container) or bool(header)
        bad = None
        if header is not None and not isinstance(header, dict):
            bad = f"The header is a {type(header).__name__}, not an object."
        elif need:
            h = header or {}
            fmt = h.get("format")
            ver = str(h.get("version", ""))
            major = ver.split(".")[0]
            if fmt != "em.json":
                bad = (f"The header does not say this is an em.json "
                       f"(format is {fmt!r}).")
            elif not major.isdigit():
                bad = f"The header's em.json version {ver!r} cannot be read."
            elif int(major) != 1:
                self.find(finding("container.unknown_version",
                    f"This em.json is of version {ver}, and this library reads "
                    f"version 1: it was written by a newer tool. Open it with that tool.",
                    Where(path=("header", "version"))))
        if bad:
            key = "container.header_format"
            self.find(finding(key, bad + " The readers refuse the file.",
                              Where(path=("header",)), choices=("declare",)))
            if self.choice(key, key) == "declare":
                old = header if isinstance(header, dict) else None
                new = dict(old or {})
                if old is None and header is not None:
                    self.ex.remnants.append(Remnant(key, "the header as it was",
                                                    Where(path=("header",)), value=header))
                for k in ("format", "version"):
                    if old is not None and k in old:
                        self.ex.remnants.append(Remnant(key, f"the header's {k} as it was",
                                                        Where(path=("header", k)), value=old[k]))
                new["format"] = "em.json"
                v = str(new.get("version", "")).split(".")[0]
                if not v.isdigit():
                    new["version"] = "1.0"
                doc["header"] = new
                self.act(key, "Declared the header: format em.json"
                         + (", version 1.0 (the reader's own default)."
                            if new.get("version") == "1.0" else "."),
                         Where(path=("header",)), "declare")
        if isinstance(doc.get("header"), dict):
            sv = schema_version_of(doc)
            if sv > SCHEMA_VERSION:
                self.find(finding("container.newer_schema",
                    f"The file is of em.json schema {sv}, newer than this library "
                    f"({SCHEMA_VERSION}): it opens, but fields added later are ignored.",
                    Where(path=("header", "schema_version"))))

    def _graphs_block(self) -> None:
        doc = self.doc
        g = doc["graphs"]
        where = Where(path=("graphs",))
        ids = [s.get("graph_id") for s in g] if isinstance(g, list) and all(
            isinstance(s, dict) for s in g) else None
        if ids and all(isinstance(i, str) and i for i in ids) and len(set(ids)) == len(ids):
            self.find(finding("container.wrong_block",
                "The graphs of the container are written as a list; the format wants "
                "them keyed by their graph_id.", where))
            if self.apply:
                doc["graphs"] = {s["graph_id"]: s for s in g}
                self.act("container.wrong_block", "Keyed the graphs by their graph_id.", where)
        else:
            self.find(finding("container.wrong_block",
                f"The «graphs» block is a {type(g).__name__}, not an object of graphs: "
                f"the file cannot be read as a container.", where, cure="none"))

    # ── sections ─────────────────────────────────────────────────────────────
    def sections(self) -> Optional[List[Tuple[tuple, Optional[str], dict]]]:
        from ..container import is_container
        doc = self.doc
        out = []
        if is_container(doc):
            for k in list(doc["graphs"]):
                sec = doc["graphs"][k]
                if isinstance(sec, dict):
                    out.append((("graphs", k), k, sec))
                    continue
                where = Where(graph_id=str(k), path=("graphs", k))
                self.find(finding("container.wrong_block",
                    f"The member «{k}» of the container is a {type(sec).__name__}, not "
                    f"a graph: the reader skips it.", where,
                    severity="opens_with_losses"))
                if self.apply:
                    self.keep_aside("container.wrong_block", f"the member «{k}» as it was",
                                    where, sec, f"the member «{k}» (not a graph)")
                    del doc["graphs"][k]
                    self.act("container.wrong_block",
                             f"Moved the member «{k}» to the remnants.", where)
            return out
        g = doc.get("graph")
        if not isinstance(g, dict):
            what = "no graph" if g is None else f"a {type(g).__name__} where the graph should be"
            self.find(finding("container.wrong_block",
                f"The document holds {what}: there is nothing to open.",
                Where(path=("graph",)), cure="none"))
            return None
        if not g.get("graph_id"):
            self._graph_id(g)
        return [(("graph",), None, g)]

    def _graph_id(self, g: dict) -> None:
        cands: List[str] = []
        nodes = g.get("nodes") if isinstance(g.get("nodes"), list) else []
        pats = [(r"^geo_(.+)$", "geo_position"), (r"^(.+)_graphroot$", None),
                (r"^(.+)_graph_paradata$", None)]
        for n in nodes:
            if not isinstance(n, dict) or not isinstance(n.get("id"), str):
                continue
            for pat, typ in pats:
                m = re.match(pat, n["id"])
                if m and (typ is None or n.get("node_type") == typ) and m.group(1) not in cands:
                    cands.append(m.group(1))
        key = "container.missing_graph_id"
        where = Where(path=("graph", "graph_id"))
        self.find(finding(key,
            "The graph has no graph_id, and the readers refuse it."
            + (f" The file itself names it in its own node ids: {', '.join(cands)}."
               if cands else " Nothing in the file names it."),
            where, choices=tuple(f"use:{c}" for c in cands)))
        picked = self.choice(key, key)
        if picked and picked.startswith("use:") and picked[4:] in cands:
            g["graph_id"] = picked[4:]
            self.act(key, f"Set the graph_id to {picked[4:]}, as the file's own ids say.",
                     where, picked)

    # ── a graph ──────────────────────────────────────────────────────────────
    def _block(self, sec, path, gid, name) -> list:
        blk = sec.get(name, [])
        where = Where(graph_id=gid, path=path + (name,))
        if isinstance(blk, list):
            return blk
        if blk is None:
            self.find(finding("container.wrong_block",
                f"Graph {gid}: «{name}» is null instead of a list; the reader stops on it.",
                where, cure="read it as an empty list"))
            if self.apply:
                sec[name] = []
                self.act("container.wrong_block", f"Wrote «{name}» as an empty list.", where)
            return []
        if isinstance(blk, dict) and blk and all(isinstance(v, dict) for v in blk.values()):
            self.find(finding("container.wrong_block",
                f"Graph {gid}: «{name}» is an object keyed by id; the format wants a list.",
                where, cure="make it a list; the key is the id"))
            items = []
            for k, v in blk.items():
                v = dict(v)
                v.setdefault("id", k)
                items.append(v)
            if self.apply:
                sec[name] = items
                self.act("container.wrong_block", f"Made «{name}» a list.", where)
            return items
        self.find(finding("container.wrong_block",
            f"Graph {gid}: «{name}» is a {type(blk).__name__}, not a list: the reader "
            f"cannot read the graph.", where, cure="move it to the remnants"))
        if self.apply:
            self.keep_aside("container.wrong_block", f"«{name}» of graph {gid} as it was",
                            where, blk, f"«{name}» of graph {gid}")
            sec[name] = []
            self.act("container.wrong_block", f"Moved «{name}» to the remnants.", where)
        return []

    def graph(self, path, key, sec) -> None:
        gid = str(sec.get("graph_id") or key or "")
        nodes = self._block(sec, path, gid, "nodes")
        edges = self._block(sec, path, gid, "edges")
        drop_nodes: Dict[int, str] = {}
        typed: Dict[int, str] = {}
        by_id: Dict[str, List[int]] = {}
        for i, n in enumerate(nodes):
            where = self.loc.where(gid, n.get("id") if isinstance(n, dict) else None,
                                   path + ("nodes", i))
            if not isinstance(n, dict):
                self.find(finding("container.wrong_block",
                    f"Graph {gid}: node #{i} is a {type(n).__name__}, not a node; the "
                    f"reader cannot read the graph.", where,
                    cure="move it to the remnants"))
                drop_nodes[i] = "not a node"
                continue
            nid = n.get("id")
            if nid in (None, ""):
                self.find(finding("graph.node_without_id",
                    f"Graph {gid}: node #{i} ({n.get('name') or 'no name'}) has no id; "
                    f"the reader sets it aside, and nothing can point to it.", where))
                drop_nodes[i] = "no id"
                continue
            if not n.get("node_type"):
                key_ = f"graph.node_without_type@{gid}:{nid}"
                self.find(finding("graph.node_without_type",
                    f"Graph {gid}: node {_label(n)} has no type; the reader sets it aside, "
                    f"and its edges with it. «untyped» keeps it as an untyped node.",
                    where, key=key_, choices=("untyped",)))
                if self.choice("graph.node_without_type", key_) == "untyped":
                    typed[i] = "Node"
                else:
                    drop_nodes[i] = "no type"
                    continue
            elif not _node_type_known(n.get("node_type")):
                self.find(finding("graph.unknown_node_type",
                    f"Graph {gid}: node {_label(n)} is of type «{n.get('node_type')}», "
                    f"which this library does not know (perhaps a newer version). It is "
                    f"kept as written.", where))
            by_id.setdefault(str(nid), []).append(i)
            if _is_epoch(n.get("node_type")):
                self._epoch(n, gid, where)
        # duplicates and conflicts of ids
        for nid, idx in by_id.items():
            if len(idx) < 2:
                continue
            canon = [_canon(nodes[i]) for i in idx]
            where = self.loc.where(gid, nid, path + ("nodes", idx[1]))
            if len(set(canon)) == 1:
                self.find(finding("graph.duplicate_node",
                    f"Graph {gid}: node {_label(nodes[idx[0]])} is written "
                    f"{len(idx)} times, identical; the copies say nothing more.", where))
                for i in idx[1:]:
                    drop_nodes[i] = "identical copy"
                continue
            key_ = f"graph.node_id_conflict@{gid}:{nid}"
            self.find(finding("graph.node_id_conflict",
                f"Graph {gid}: {len(idx)} different nodes have the id {nid} "
                f"({', '.join(_label(nodes[i]) for i in idx)}). The reader keeps the "
                f"first and sets the others aside. Which one is right is an "
                f"archaeologist's decision.", where, key=key_,
                choices=("keep_first", "keep_last")))
            picked = self.choice("graph.node_id_conflict", key_)
            if picked in ("keep_first", "keep_last"):
                keep = idx[0] if picked == "keep_first" else idx[-1]
                for i in idx:
                    if i != keep:
                        drop_nodes[i] = f"conflict:{picked}"
        # apply to nodes
        if self.apply:
            for i, t in typed.items():
                nodes[i]["node_type"] = t
                w = self.loc.where(gid, nodes[i].get("id"), path + ("nodes", i))
                self.act("graph.node_without_type",
                         f"Graph {gid}: node {_label(nodes[i])} kept as an untyped node.",
                         w, "untyped")
                self._invalidate(nodes[i], gid, w)
            if drop_nodes:
                kept = []
                for i, n in enumerate(nodes):
                    why = drop_nodes.get(i)
                    if why is None:
                        kept.append(n)
                        continue
                    w = self.loc.where(gid, n.get("id") if isinstance(n, dict) else None,
                                       path + ("nodes", i))
                    if why == "identical copy":
                        self.act("graph.duplicate_node",
                                 f"Graph {gid}: dropped an identical copy of node "
                                 f"{_label(n)}.", w)
                        continue
                    code = {"not a node": "container.wrong_block", "no id": "graph.node_without_id",
                            "no type": "graph.node_without_type"}.get(why, "graph.node_id_conflict")
                    label = _label(n) if isinstance(n, dict) else f"#{i}"
                    if why in ("no id", "no type"):
                        self.out_of_graph(code, f"node {label} of graph {gid} ({why})",
                                          w, n, gid, "nodes")
                        self.act(code, f"Graph {gid}: set aside node {label}; it stays in "
                                 f"the file, outside the graph.", w)
                        continue
                    self.keep_aside(code, f"node {label} of graph {gid}", w, n,
                                    f"node {label} of graph {gid} ({why})")
                    self.act(code, f"Graph {gid}: moved node {label} to the remnants.", w,
                             why[9:] if why.startswith("conflict:") else None)
                sec["nodes"] = kept
                nodes = kept
        present = {str(n.get("id")) for i, n in enumerate(nodes)
                   if isinstance(n, dict) and (self.apply or i not in drop_nodes)
                   and n.get("id") not in (None, "")
                   and (n.get("node_type") or (not self.apply and i in typed))}
        names = {str(n.get("id")): n for n in nodes if isinstance(n, dict)}
        self._edges(path, gid, sec, edges, present, names)
        self._links(path, gid, sec, present)

    def _links(self, path, gid, sec, present) -> None:
        from ..links import normalise_link
        links = sec.get("links")
        if not isinstance(links, list):
            return
        kept = []
        for i, raw in enumerate(links):
            link = normalise_link(raw)
            if link is not None and link["source"] in present:
                kept.append(raw)
                continue
            lid = link["id"] if link else f"#{i}"
            why = (f"its source {link['source']} is not a node of this graph" if link
                   else "it is not a link (no source, type or address)")
            where = self.loc.where(gid, link["id"] if link else None, path + ("links", i))
            code = "graph.dangling_link"
            self.find(finding(code, f"Graph {gid}: the link {lid} is set aside by the "
                              f"reader: {why}.", where))
            if self.apply:
                self.out_of_graph(code, f"link {lid} of graph {gid}", where, raw, gid, "links")
                self.act(code, f"Graph {gid}: set aside the link {lid}; it stays in the "
                         f"file, outside the graph.", where)
        if self.apply and len(kept) < len(links):
            sec["links"] = kept

    # ── what the file keeps outside its graphs (MICRO-EXT2) ──────────────────
    def _member_sections(self) -> Dict[str, dict]:
        graphs = self.doc.get("graphs")
        if isinstance(graphs, dict):
            return {str(s.get("graph_id") or k): s for k, s in graphs.items()
                    if isinstance(s, dict)}
        g = self.doc.get("graph")
        return {str(g.get("graph_id") or ""): g} if isinstance(g, dict) else {}

    def set_aside(self, held) -> None:
        """List what the file ALREADY keeps aside and, for a choice, put it
        back: never without one, also when what was missing is there again."""
        if not isinstance(held, dict):
            return
        members = self._member_sections()
        keys = {str(k): str(s.get("graph_id") or k)
                for k, s in (self.doc.get("graphs") or {}).items()
                if isinstance(s, dict)} if isinstance(self.doc.get("graphs"), dict) else {}
        def ids(sec, kind):
            return {str(x["id"]) for x in sec.get(kind) or [] if isinstance(x, dict)
                    and x.get("id") not in (None, "")
                    and (kind != "nodes" or x.get("node_type"))}
        # a node first: the edges that wait for it find it there
        for kind in aside.KINDS:
            code = f"graph.set_aside_{kind[:-1]}"
            for key, entry in held.items():
                items = entry.get(kind) if isinstance(entry, dict) else None
                if not isinstance(items, list):
                    continue
                gid = keys.get(key, key)
                nodes_of = {g: ids(s, "nodes") for g, s in
                            sorted(members.items(), key=lambda x: x[0] != gid)}
                named: Dict[str, int] = {}
                for item in items:
                    iid = str((item.get("id") if isinstance(item, dict) else None) or "")
                    named[iid] = named.get(iid, 0) + 1
                for i, item in enumerate(items):
                    iid = str((item.get("id") if isinstance(item, dict) else None) or "")
                    mark = uuid.uuid5(uuid.NAMESPACE_OID, f"{gid} {_canon(item)}")
                    at = iid if iid and named[iid] == 1 else f"{iid}#{mark.hex[:8]}"
                    say, offers = self._proposal(kind, item, gid, members, nodes_of, ids, mark)
                    where = self.loc.where(gid, iid or None, (aside.SET_ASIDE_KEY, key, kind, i))
                    fkey = f"{code}@{gid}:{at}"
                    what = self._what(kind, item, i)
                    self.find(finding(code, f"Graph {gid}: {what} is set aside, in the file "
                                      f"and outside the graph. {say}", where, key=fkey,
                                      choices=(*offers, "drop")))
                    picked = self.choice(code, fkey)
                    if picked == "drop":
                        self.keep_aside(code, f"{what} set aside of graph {gid}", where, item,
                                        f"{what}, set aside of graph {gid}")
                        self.act(code, f"Graph {gid}: dropped {what} from what is set aside.",
                                 where, picked)
                    elif picked in offers:
                        to, name, value = offers[picked]
                        sec = members[to]
                        if not isinstance(sec.get(name), list):
                            sec[name] = []
                        sec[name].append(value)
                        if name == "nodes":
                            nodes_of[to].add(str(value["id"]))
                        self.act(code, f"Graph {to}: {what} is back in the graph"
                                 + {"untyped": ", untyped", "link": ", as a link between graphs",
                                    "new_id": f", under the id {value.get('id')}"}.get(picked, "")
                                 + ".", where, picked)
                    else:
                        continue
                    self._take_out(key, kind, item)

    @staticmethod
    def _what(kind, item, i) -> str:
        if not isinstance(item, dict):
            return f"{kind[:-1]} #{i}"
        if kind == "nodes":
            return f"node {_label(item) if item.get('id') else item.get('name') or '#' + str(i)}"
        end = item.get("target")
        if isinstance(end, dict):
            end = f"{end.get('graph_id')}::{end.get('node_id')}"
        return (f"the {kind[:-1]} {item.get('id') or '#' + str(i)} ({item.get('source')} "
                f"{item.get('edge_type')} {end})")

    def _proposal(self, kind, item, gid, members, nodes_of, ids, mark):
        """→ (the sentence, {choice: (graph, block, value)}) for one item."""
        if not isinstance(item, dict):
            return "It is not a record: nothing can be made of it.", {}
        if kind == "nodes":
            if gid not in members:
                return f"The graph {gid} is not in this file.", {}
            iid, typ = item.get("id"), item.get("node_type")
            typed = {**item, "node_type": typ or "Node"}
            if iid in (None, ""):
                return ("It has no id: «new_id» gives it one.",
                        {"new_id": (gid, "nodes", {**typed, "id": str(mark)})})
            if str(iid) in nodes_of[gid]:
                return (f"Another node of the graph has the id {iid}: «new_id» puts this one "
                        f"beside it under a new id; the edges of {iid} stay with the other.",
                        {"new_id": (gid, "nodes", {**typed, "id": str(mark)})})
            if not typ:
                return ("It has no type: «untyped» keeps it as an untyped node.",
                        {"untyped": (gid, "nodes", typed)})
            return ("Nothing stands in its way now: «reinstate» puts it back.",
                    {"reinstate": (gid, "nodes", item)})
        if kind == "links":
            from ..links import normalise_link
            link = normalise_link(item)
            if link is None:
                return "It has no source, type or address: nothing can be made of it.", {}
            home = next((g for g, n in nodes_of.items() if link["source"] in n), None)
            if home is None:
                return f"Its source {link['source']} is still in no graph of this file.", {}
            return (f"Its source is in the graph {home}: «reinstate» puts it back.",
                    {"reinstate": (home, "links", item)})
        s, t, typ = item.get("source"), item.get("target"), item.get("edge_type")
        s, t = str(s if s is not None else ""), str(t if t is not None else "")
        both = next((g for g, n in nodes_of.items() if s in n and t in n), None)
        if both is not None:
            value = {**item, "edge_type": typ or "generic_connection"}
            real = str(item.get("id") or f"{s}__{value['edge_type']}__{t}")
            if real in ids(members[both], "edges"):
                return (f"Another edge of the graph {both} has the id {real}: «new_id» puts "
                        f"this one beside it under a new id.",
                        {"new_id": (both, "edges", {**value, "id": str(mark)})})
            if not typ:
                return ("It has no type: «untyped» keeps it as a generic connection.",
                        {"untyped": (both, "edges", value)})
            return (f"Its two ends are in the graph {both}: «reinstate» puts it back.",
                    {"reinstate": (both, "edges", item)})
        a = next((g for g, n in nodes_of.items() if s in n), None)
        b = next((g for g, n in nodes_of.items() if t in n), None)
        if a is not None and b is not None and typ:
            return (f"Its ends are in two graphs, {a} and {b}: «link» makes it a link "
                    f"between them.",
                    {"link": (a, "links", {**item, "target": {"graph_id": b, "node_id": t}})})
        gone = [x or "?" for x, g in ((s, a), (t, b)) if g is None]
        return (f"{', '.join(gone)} is still in no graph of this file." if gone else
                "Its ends are in two graphs and it has no type.", {})

    def _take_out(self, key, kind, item) -> None:
        section = self.doc[aside.SET_ASIDE_KEY]
        entry = section[key]
        entry[kind] = [x for x in entry[kind] if _canon(x) != _canon(item)]
        if not entry[kind]:
            del entry[kind]
        if not entry:
            del section[key]
        if not section:
            del self.doc[aside.SET_ASIDE_KEY]

    def _epoch(self, n, gid, where) -> None:
        data = n.get("data") if isinstance(n.get("data"), dict) else {}
        s, e = data.get("start_time"), data.get("end_time")
        if not (_num(s) and _num(e) and s > e):
            return
        key_ = f"graph.epoch_reversed@{gid}:{n.get('id')}"
        self.find(finding("graph.epoch_reversed",
            f"Graph {gid}: the epoch {_label(n)} starts in {s} and ends in {e}, before "
            f"it starts. «swap» exchanges the two.", where, key=key_, choices=("swap",)))
        if self.choice("graph.epoch_reversed", key_) == "swap":
            data["start_time"], data["end_time"] = e, s
            self.act("graph.epoch_reversed",
                     f"Graph {gid}: the epoch {_label(n)} now runs from {e} to {s}.",
                     where, "swap")
            self._invalidate(n, gid, where)

    def _invalidate(self, n, gid, where) -> None:
        data = n.get("data") if isinstance(n.get("data"), dict) else {}
        if data.get("validated_by"):
            self.ex.invalid.append(InvalidSignature(
                f"the validation of node {_label(n)} in graph {gid} no longer covers "
                f"its content (changed by the repair)", where, data.get("validated_by")))

    def _edges(self, path, gid, sec, edges, present, names) -> None:
        others = self._others(gid)
        drop: Dict[int, Tuple[str, Optional[str]]] = {}
        by_id: Dict[str, List[int]] = {}
        by_rel: Dict[tuple, List[int]] = {}
        for i, e in enumerate(edges):
            eid = e.get("id") if isinstance(e, dict) else None
            where = self.loc.where(gid, eid, path + ("edges", i))
            if not isinstance(e, dict):
                self.find(finding("container.wrong_block",
                    f"Graph {gid}: edge #{i} is a {type(e).__name__}, not an edge; the "
                    f"reader cannot read the graph.", where,
                    cure="move it to the remnants"))
                drop[i] = ("container.wrong_block", None)
                continue
            s, t, typ = e.get("source"), e.get("target"), e.get("edge_type")
            missing = [x for x in (s, t) if x in (None, "") or str(x) not in present]
            if missing:
                elsewhere = [others.get(str(x)) for x in missing if others.get(str(x))]
                if elsewhere:
                    why = (f"its end {missing[0]} is a node of the graph {elsewhere[0]}: "
                           f"an edge cannot cross graphs (a link can)")
                else:
                    why = ("it points to " + ", ".join(str(x) for x in missing)
                           + ", which is not a node of this graph")
                self.find(finding("graph.dangling_edge",
                    f"Graph {gid}: the edge {eid or '#' + str(i)} ({typ}) is set aside by "
                    f"the reader: {why}.", where))
                drop[i] = ("graph.dangling_edge", None)
                continue
            if not typ:
                self.find(finding("graph.edge_without_type",
                    f"Graph {gid}: the edge {eid or '#' + str(i)} from {s} to {t} has no "
                    f"type; the reader sets it aside.", where))
                drop[i] = ("graph.edge_without_type", None)
                continue
            if not _edge_type_known(typ):
                self.find(finding("graph.unknown_edge_type",
                    f"Graph {gid}: the edge {eid or '#' + str(i)} is of type «{typ}», "
                    f"which this library does not know (perhaps a newer version). It is "
                    f"kept as written.", where))
            real_id = str(eid) if eid else f"{s}__{typ}__{t}"
            by_id.setdefault(real_id, []).append(i)
            by_rel.setdefault((str(s), str(typ), str(t)), []).append(i)
        for eid, idx in by_id.items():
            if len(idx) < 2:
                continue
            where = self.loc.where(gid, eid, path + ("edges", idx[1]))
            canon = [_canon(edges[i]) for i in idx]
            if len(set(canon)) == 1:
                self.find(finding("graph.duplicate_edge",
                    f"Graph {gid}: the edge {eid} is written {len(idx)} times, identical.",
                    where))
                for i in idx[1:]:
                    drop[i] = ("graph.duplicate_edge", None)
                continue
            key_ = f"graph.edge_id_conflict@{gid}:{eid}"
            self.find(finding("graph.edge_id_conflict",
                f"Graph {gid}: {len(idx)} different edges have the id {eid}; the reader "
                f"keeps the first and sets the others aside.", where, key=key_,
                choices=("keep_first", "keep_last")))
            picked = self.choice("graph.edge_id_conflict", key_)
            if picked in ("keep_first", "keep_last"):
                keep = idx[0] if picked == "keep_first" else idx[-1]
                for i in idx:
                    if i != keep:
                        drop[i] = ("graph.edge_id_conflict", picked)
        for rel, idx in by_rel.items():
            ids = {str(edges[i].get("id") or "") for i in idx}
            if len(idx) < 2 or len(ids) < 2:
                continue
            first = idx[0]
            key_ = f"graph.duplicate_relation@{gid}:{rel[0]}:{rel[1]}:{rel[2]}"
            where = self.loc.where(gid, edges[idx[1]].get("id"), path + ("edges", idx[1]))
            src, tgt = names.get(rel[0], {"id": rel[0]}), names.get(rel[2], {"id": rel[2]})
            self.find(finding("graph.duplicate_relation",
                f"Graph {gid}: {_label(src)} {rel[1]} {_label(tgt)} is written {len(idx)} "
                f"times, under the ids {', '.join(sorted(ids))}.", where, key=key_,
                choices=("keep_first",)))
            if self.choice("graph.duplicate_relation", key_) == "keep_first":
                for i in idx:
                    if i != first and i not in drop:
                        drop[i] = ("graph.duplicate_relation", "keep_first")
        self._cycles(path, gid, edges, drop, names)
        if self.apply and drop:
            kept = []
            for i, e in enumerate(edges):
                if i not in drop:
                    kept.append(e)
                    continue
                code, choice = drop[i]
                eid = e.get("id") if isinstance(e, dict) else None
                w = self.loc.where(gid, eid, path + ("edges", i))
                label = (f"{eid or '#' + str(i)} ({e.get('source')} {e.get('edge_type')} "
                         f"{e.get('target')})" if isinstance(e, dict) else f"#{i}")
                if code == "graph.duplicate_edge":
                    self.act(code, f"Graph {gid}: dropped an identical copy of the edge "
                             f"{label}.", w)
                    continue
                if code in ("graph.dangling_edge", "graph.edge_without_type"):
                    self.out_of_graph(code, f"edge {label} of graph {gid}", w, e, gid, "edges")
                    self.act(code, f"Graph {gid}: set aside the edge {label}; it stays in "
                             f"the file, outside the graph.", w)
                    continue
                self.keep_aside(code, f"edge {label} of graph {gid}", w, e,
                                f"edge {label} of graph {gid}")
                self.act(code, f"Graph {gid}: moved the edge {label} to the remnants.",
                         w, choice)
            sec["edges"] = kept

    def _others(self, gid) -> Dict[str, str]:
        """node id → the OTHER graph of the container that holds it."""
        out: Dict[str, str] = {}
        graphs = self.doc.get("graphs")
        if not isinstance(graphs, dict):
            return out
        for k, sec in graphs.items():
            if not isinstance(sec, dict):
                continue
            other = str(sec.get("graph_id") or k)
            if other == gid:
                continue
            for n in sec.get("nodes") or [] if isinstance(sec.get("nodes"), list) else []:
                if isinstance(n, dict) and n.get("id") is not None:
                    out.setdefault(str(n["id"]), other)
        return out

    def _cycles(self, path, gid, edges, drop, names) -> None:
        from ..diagnostics import detect_stratigraphic_cycles
        order = _ordering()
        live = []
        for i, e in enumerate(edges):
            if i in drop or not isinstance(e, dict) or e.get("edge_type") not in order:
                continue
            live.append((i, e))
        if not live:
            return
        fake = SimpleNamespace(edges=[SimpleNamespace(
            edge_type=e["edge_type"], edge_source=str(e.get("source")),
            edge_target=str(e.get("target"))) for _, e in live])
        try:
            cycles = detect_stratigraphic_cycles(fake)
        except Exception:  # noqa: BLE001 — never stop a diagnosis on it
            return
        for cyc in cycles:
            members = set(cyc)
            inside = [(i, e) for i, e in live
                      if str(e.get("source")) in members and str(e.get("target")) in members]
            key_ = f"graph.order_cycle@{gid}:{min(members)}"
            where = self.loc.where(gid, min(members), path)
            labels = [_label(names.get(x, {"id": x})) for x in cyc]
            choices = tuple(f"drop:{e.get('id') or i}" for i, e in inside)
            self.find(finding("graph.order_cycle",
                f"Graph {gid}: the stratigraphic order goes round in a circle: "
                f"{' → '.join(labels)} → {labels[0]}. One of these relations is wrong; "
                f"which one is an archaeologist's decision.", where, key=key_,
                choices=choices))
            picked = self.choice("graph.order_cycle", key_)
            if picked and picked in choices:
                target = picked[5:]
                for i, e in inside:
                    if str(e.get("id") or i) == target:
                        drop[i] = ("graph.order_cycle", picked)

    # ── the container ────────────────────────────────────────────────────────
    def duplicate_graph_ids(self, sections) -> None:
        from ..container import (is_dtc_corpus_member, is_periodizations_member,
                                 is_shelf_member)
        if not sections or sections[0][1] is None:
            return
        groups: Dict[str, List[Tuple[tuple, str, dict]]] = {}
        for path, key, sec in sections:
            if (is_shelf_member(sec) or is_periodizations_member(sec)
                    or is_dtc_corpus_member(sec)):
                continue
            groups.setdefault(str(sec.get("graph_id") or key), []).append((path, key, sec))
        taken = set(groups)
        for gid, members in groups.items():
            if len(members) < 2:
                continue
            keys = [k for _, k, _ in members]
            key_ = f"container.duplicate_graph_id@{gid}"
            can_rekey = all(k == gid or k not in taken for k in keys)
            choices = (("member_key",) if can_rekey else ()) + tuple(f"keep:{k}" for k in keys)
            where = Where(graph_id=gid, path=("graphs",))
            self.find(finding("container.duplicate_graph_id",
                f"The members {', '.join(keys)} of the container all say they are the "
                f"graph {gid}: the reader keeps only the last one, without a word.",
                where, key=key_, choices=choices))
            picked = self.choice("container.duplicate_graph_id", key_)
            if picked == "member_key" and can_rekey:
                for _, k, sec in members:
                    if str(sec.get("graph_id") or k) != k:
                        sec["graph_id"] = k
                self.act("container.duplicate_graph_id",
                         f"Each member now has its own key as graph_id ({', '.join(keys)}).",
                         where, picked)
            elif picked and picked.startswith("keep:") and picked[5:] in keys:
                for _, k, sec in members:
                    if k != picked[5:]:
                        w = Where(graph_id=gid, path=("graphs", k))
                        self.keep_aside("container.duplicate_graph_id",
                                        f"the member «{k}» (graph {gid})", w, sec,
                                        f"the member «{k}» of the container (graph {gid})")
                        del self.doc["graphs"][k]
                self.act("container.duplicate_graph_id",
                         f"Kept the member «{picked[5:]}»; the others went to the remnants.",
                         where, picked)

    def active(self, sections) -> None:
        from ..container import (is_dtc_corpus_member, is_periodizations_member,
                                 is_shelf_member)
        if not sections or sections[0][1] is None:
            return
        a = self.doc.get("active_graph_id")
        study = [str(sec.get("graph_id") or k) for _, k, sec in sections
                 if k in (self.doc.get("graphs") or {})
                 and not (is_shelf_member(sec) or is_periodizations_member(sec)
                          or is_dtc_corpus_member(sec))]
        if not isinstance(a, str) or not a or a in study:
            return
        key_ = "container.missing_active_graph"
        where = Where(path=("active_graph_id",))
        choices = tuple(f"use:{g}" for g in study)
        self.find(finding(key_,
            f"The container says the graph in front is {a}, which is not one of its "
            f"graphs; the reader opens {study[0] if study else 'nothing'} instead.",
            where, choices=choices))
        picked = self.choice(key_, key_)
        if picked in choices:
            self.ex.remnants.append(Remnant(key_, "the active graph as it was", where, value=a))
            self.doc["active_graph_id"] = picked[4:]
            self.act(key_, f"The graph in front is now {picked[4:]}.", where, picked)

    def version(self) -> None:
        from ..container import content_digest
        v = self.doc.get("version")
        if not isinstance(v, dict) or not isinstance(v.get("id"), str):
            return
        if not v["id"].startswith("sha256:"):
            return
        try:
            digest = content_digest(self.doc)
        except Exception:  # noqa: BLE001
            return
        if digest != v["id"]:
            self.find(finding("container.version_mismatch",
                f"The file says it is version {v.get('number')} ({v['id']}), but its "
                f"content is not that version any more ({digest}): it was changed outside "
                f"the tools, or damaged.", Where(path=("version", "id"))))
