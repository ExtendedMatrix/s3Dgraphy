"""room_base: the base a database client keeps of a room, its cursor, and the
room read as live (#45, points 1 and 2). Against a fake node that speaks
``GET /document`` and ``GET /ops?after=`` like stratigraph-server."""
from __future__ import annotations

import copy
import http.server
import json
import threading
import urllib.parse

import pytest

from s3dgraphy import api
from s3dgraphy import room_base as rb

TS = "2026-12-15T10:00:%02dZ"


def _unit(uid, name, second):
    return api.make_op("add_node", id=uid, node={"id": uid, "node_type": "US", "name": name,
                                                  "data": {"lang": "und"}},
                       ts=TS % second, author="a")


def _edge(eid, src, tgt, second):
    return api.make_op("add_edge", id=eid, source=src, target=tgt, edge_type="is_after",
                       ts=TS % second, author="a")


class FakeRoom:
    """A one- or two-graph room: a log of ``(graph_id, op)``; the document is
    the log applied; the cursor is ``epoch:seq``."""

    def __init__(self, graphs=("g1",)):
        self.graphs = list(graphs)
        self.log = []
        self.epoch = "e1"
        self.requests = []

    def add(self, op, graph_id="g1"):
        self.log.append((graph_id, op))

    def document(self):
        doc = {"graphs": {g: {"nodes": [], "edges": []} for g in self.graphs}}
        for g, op in self.log:
            api.apply_op(doc["graphs"][g], copy.deepcopy(op))
        return {"doc": doc, "cursor": f"{self.epoch}:{len(self.log)}"}

    def feed(self, after, limit):
        epoch, _, seq = after.partition(":")
        if epoch != self.epoch:
            return {"granted": False, "reason": "feed_incomplete", "detail": "read the document",
                    "operations": []}
        start = int(seq)
        page = self.log[start:start + limit]
        end = start + len(page)
        return {"granted": True, "after": after, "cursor": f"{self.epoch}:{end}",
                "has_more": end < len(self.log),
                "operations": [{"graph_id": g, "op": copy.deepcopy(o)} for g, o in page]}


@pytest.fixture
def node():
    room = FakeRoom()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            url = urllib.parse.urlparse(self.path)
            room.requests.append(url.path + ("?" + url.query if url.query else ""))
            assert self.headers.get("Authorization") == "Bearer T"
            if url.path == "/v1/rooms/r1/document":
                body = room.document()
            elif url.path == "/v1/rooms/r1/ops":
                q = urllib.parse.parse_qs(url.query)
                body = room.feed(q["after"][0], int(q["limit"][0]))
            else:
                self.send_error(404)
                return
            data = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", room
    srv.shutdown()


def _same(a, b):
    """Same content; the order of nodes and edges in the lists is not meaning."""
    def norm(doc):
        return {g: {k: sorted(sec.get(k) or [], key=lambda x: x["id"]) for k in ("nodes", "edges")}
                for g, sec in doc["graphs"].items()}
    return norm(a) == norm(b)


def _ids(doc, graph="g1"):
    sec = doc["graphs"][graph]
    return sorted(n["id"] for n in sec["nodes"]), sorted(e["id"] for e in sec["edges"])


def test_first_read_is_full_then_incremental(node, tmp_path):
    url, room = node
    room.add(_unit("u1", "US 1", 1))
    room.add(_unit("u2", "US 2", 2))
    room.add(_edge("e12", "u1", "u2", 3))
    store = rb.BaseStore(str(tmp_path))
    key = ("db", "site", url, "r1")

    answer, how = rb.room_now(url, "r1", "T", store.load(key))
    assert how == {"read": "full", "reason": "no_base"}
    store.save(key, answer["doc"], answer["cursor"], how="pull")

    room.add(_unit("u3", "US 3", 4))
    room.add(_edge("e23", "u2", "u3", 5))
    answer, how = rb.room_now(url, "r1", "T", store.load(key))
    assert how["read"] == "incremental" and how["operations"] == 2 and how["applied"] == 2
    assert _same(answer["doc"], room.document()["doc"])            # same as reading it whole
    assert answer["cursor"] == "e1:5"
    assert room.requests[-1].startswith("/v1/rooms/r1/ops?after=e1%3A3")


def test_the_feed_is_read_page_by_page(node, tmp_path, monkeypatch):
    url, room = node
    room.add(_unit("u0", "US 0", 0))
    base = room.document()
    for i in range(1, 8):
        room.add(_unit(f"u{i}", f"US {i}", i))
    feed = rb.ops_after(url, "r1", "T", base["cursor"], page=3)
    assert feed["granted"] and len(feed["operations"]) == 7 and feed["cursor"] == "e1:8"
    assert sum("/ops?" in r for r in room.requests) == 3


def test_a_refused_cursor_reads_the_document(node, tmp_path):
    url, room = node
    room.add(_unit("u1", "US 1", 1))
    base = {"doc": room.document()["doc"], "cursor": "e0:1"}      # an old epoch: log pruned
    answer, how = rb.room_now(url, "r1", "T", base)
    assert how == {"read": "full", "reason": "feed_incomplete"}
    assert answer["cursor"] == "e1:1"
    refused = rb.ops_after(url, "r1", "T", "e0:1")
    assert refused["cursor"] is None and not refused["granted"]   # no cursor from a refusal


def test_a_graph_added_after_the_base_forces_a_full_read(node):
    url, room = node
    room.add(_unit("u1", "US 1", 1))
    base = room.document()
    room.graphs.append("g2")
    room.add(_unit("v1", "US 1", 2), graph_id="g2")
    answer, how = rb.room_now(url, "r1", "T", base)
    assert how == {"read": "full", "reason": "new_graph"}
    assert "g2" in answer["doc"]["graphs"]


def test_live_document_hides_tombstones_and_dangling_edges(node):
    url, room = node
    room.add(_unit("u1", "US 1", 1))
    room.add(_unit("u2", "US 2", 2))
    room.add(_unit("u3", "US 3", 3))
    room.add(_edge("e12", "u1", "u2", 4))
    room.add(_edge("e23", "u2", "u3", 5))
    room.add(api.make_op("remove_edge", id="e12", ts=TS % 6, author="b"))
    room.add(api.make_op("remove_node", id="u3", ts=TS % 7, author="b"))
    raw = room.document()["doc"]
    assert len(raw["graphs"]["g1"]["edges"]) == 2               # tombstones stay in the document
    live = rb.live_document(raw)
    assert _ids(live) == (["u1", "u2"], [])                     # e12 removed, e23 dangling on u3
    assert len(raw["graphs"]["g1"]["edges"]) == 2               # the input is not changed


def test_advance_takes_what_was_sent_and_not_what_others_sent(node, tmp_path):
    url, room = node
    room.add(_unit("u1", "US 1", 1))
    store = rb.BaseStore(str(tmp_path))
    key = ("db", "site", url, "r1")
    first = room.document()
    store.save(key, first["doc"], first["cursor"], how="pull")

    room.add(_unit("x1", "US 90", 2))                             # a colleague, not pulled
    mine = [_unit("u2", "US 2", 3), _edge("e12", "u1", "u2", 4)]
    for op in mine:                                               # we send
        room.add(op)
    base = store.load(key)
    store.save(key, rb.advance(base["doc"], mine, graph_id="g1"), base["cursor"], how="send")

    after_send = store.load(key)
    assert _ids(after_send["doc"]) == (["u1", "u2"], ["e12"])     # ours in, the colleague's not
    assert after_send["cursor"] == "e1:1"                         # cursor not moved

    answer, how = rb.room_now(url, "r1", "T", after_send)
    assert how["read"] == "incremental" and how["operations"] == 3   # ours come back, harmlessly
    assert _same(answer["doc"], room.document()["doc"])


def test_advance_accepts_feed_shaped_items():
    section = {"graphs": {"g1": {"nodes": [], "edges": []}, "g2": {"nodes": [], "edges": []}}}
    out = rb.advance(section, [{"graph_id": "g2", "op": _unit("v1", "US 1", 1)}])
    assert _ids(out, "g2") == (["v1"], []) and _ids(out, "g1") == ([], [])
    assert section["graphs"]["g2"]["nodes"] == []                 # a copy


def test_store_round_trip_extra_and_forget(tmp_path):
    store = rb.BaseStore(str(tmp_path))
    key = ("sqlite:/x.sqlite", "Site", "https://node", "r1")
    assert store.load(key) is None
    folder = store.save(key, {"graphs": {}}, "e1:4", how="pull", not_here=["con500"])
    state = store.load(key)
    assert state["cursor"] == "e1:4" and state["how"] == "pull"
    assert state["not_here"] == ["con500"] and state["key"] == list(key)
    assert not [f for f in (tmp_path / folder.split("/")[-1]).iterdir() if f.suffix == ".part"]
    assert store.folder(key) != store.folder(key[:-1] + ("r2",))
    store.forget(key)
    assert store.load(key) is None


def test_section_of():
    one = {"graphs": {"g1": {"nodes": []}}}
    two = {"graphs": {"g1": {"nodes": []}, "g2": {"nodes": [1]}}}
    assert rb.section_of(one, None) is one["graphs"]["g1"]
    assert rb.section_of(one, "zz") is None                       # never the wrong graph
    assert rb.section_of(two, "g2") is two["graphs"]["g2"]
    assert rb.section_of(two, None) is None
    listed = {"graphs": [{"graph_id": "a", "nodes": []}, {"graph_id": "b", "nodes": []}]}
    assert rb.section_of(listed, "b") is listed["graphs"][1]
