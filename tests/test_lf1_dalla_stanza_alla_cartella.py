"""MICRO-LF1 point 5 (E.D., 26 Dec 2026) · from a room to a folder.

The twin of room_import: graph and files in the standard tree, relative
paths, verified by fingerprint, resumed when cut, the embargo respected (the
closed file stays out and is named). Two outcomes: keep the files here too
(the room stays the place of work) and a standalone study (the folder becomes
it, with the memory of the room and the version of origin).
"""
import datetime
import hashlib
import http.server
import json
import os
import re
import threading

import pytest

from s3dgraphy.container import Container, build_container, load_container_file
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.resource_node import ResourceNode
from s3dgraphy.places import room_export as X
from s3dgraphy.places import roles as R
from s3dgraphy.rights import declare_statements

ROOM = "scavo"
FILES = {"pdf": b"%PDF dossier", "obj": b"o mesh", "glb": b"glTF model", "closed": b"%PDF closed"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Node:
    """A node with two doors: the document and the store (GET by sha256)."""

    def __init__(self, doc, blobs):
        self.doc, self.blobs, self.gets = doc, blobs, []
        node = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path == f"/v1/rooms/{ROOM}/document":
                    body = json.dumps({"doc": node.doc, "cursor": "c42"}).encode()
                else:
                    m = re.match(rf"^/v1/rooms/{ROOM}/asset/sha256:([0-9a-f]{{64}})$", self.path)
                    if not m or m.group(1) not in node.blobs:
                        self.send_response(404)
                        self.end_headers()
                        return
                    node.gets.append(m.group(1))
                    body = node.blobs[m.group(1)]
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def _room_doc(url):
    """A study as room_import leaves it: the store first, the old path kept."""
    g = Graph(graph_id="g1")
    g.name = "Scavo 2026"

    def stored(rid, key, old):
        h = sha(FILES[key])
        r = ResourceNode(rid, name=rid, url=f"{url}/v1/rooms/{ROOM}/asset/sha256:{h}",
                         checksum=f"sha256:{h}", residency="resident")
        r.data["addresses"] = [{"locator": r.data["url"], "residency": "resident"}, {"locator": old}]
        g.add_node(r)
        return r
    stored("d1", "pdf", "DosCo/D.01.pdf")
    stored("d1b", "pdf", "DosCo/D.01.pdf")                   # the same bytes, twice
    stored("m", "obj", "../RB/LOD0/a.obj")
    h = sha(FILES["glb"])
    g.add_node(ResourceNode("v", name="model.glb", url=f"{url}/v1/rooms/{ROOM}/asset/sha256:{h}",
                            checksum=f"sha256:{h}"))           # no path remembered
    stored("c", "closed", "DosCo/D.99.pdf")
    declare_statements(g, "c", attributor="https://orcid.org/0000-0002-1825-0097",
                       embargo="2099-01-01", at="2026-12-26T10:00:00Z")
    g.add_node(ResourceNode("w", name="web", url="https://example.org/x"))
    c = Container(graphs={"g1": g}, active_graph_id="g1")
    return build_container(c)


@pytest.fixture
def node():
    holder = {}
    n = Node(None, {sha(b): b for b in FILES.values()})
    n.doc = _room_doc(n.url)
    holder["n"] = n
    yield n
    n.close()


def test_keep_the_files_here_too(node, tmp_path):
    dest = tmp_path / "Scavo"
    rep = X.room_export(node.url, ROOM, str(dest), mode="keep",
                        today=datetime.date(2026, 12, 26), at="2026-12-26T12:00:00Z")
    assert (dest / "EM/DosCo/D.01.pdf").read_bytes() == FILES["pdf"]
    assert (dest / "RB/LOD0/a.obj").read_bytes() == FILES["obj"]
    assert (dest / "RM/model.glb").read_bytes() == FILES["glb"]
    for rel in ("EM/proxies", "SB", "GIS", "README.md"):
        assert (dest / rel).exists()
    # the embargo: not downloaded, named
    assert not (dest / "EM/DosCo/D.99.pdf").exists()
    assert sha(FILES["closed"]) not in node.gets
    assert [h["id"] for h in rep["withheld"]] == ["c"] and "c" in rep["sentence"]
    assert rep["files"]["downloaded"] == 3 and rep["references"] == 1
    assert sorted(node.gets) == sorted({sha(FILES[k]) for k in ("pdf", "obj", "glb")})
    c, _ = load_container_file(rep["em_json"])
    g = c.graphs["g1"]
    d1 = g.find_node_by_id("d1").data
    assert "/asset/sha256:" in d1["url"]                       # the room stays first
    assert [a["locator"] for a in d1["addresses"]][1] == "DosCo/D.01.pdf"
    assert [a["locator"] for a in g.find_node_by_id("m").data["addresses"]][1] == "../RB/LOD0/a.obj"
    assert "/asset/" in g.find_node_by_id("c").data["url"]
    places = R.study_places(c, em_json=rep["em_json"])
    assert places["declared"] and places["work"] == "room"
    assert c.header["project_tree"] == {"version": "2"}
    assert os.path.isfile(dest / "room-export-report.md")
    # a second run brings nothing
    node.gets.clear()
    again = X.room_export(node.url, ROOM, str(dest), mode="keep", today=datetime.date(2026, 12, 26))
    assert node.gets == [] and again["files"]["journal"] == 3


def test_a_standalone_study(node, tmp_path):
    dest = tmp_path / "Autonomo"
    rep = X.room_export(node.url, ROOM, str(dest), mode="standalone",
                        today=datetime.date(2026, 12, 26), at="2026-12-26T12:00:00Z")
    c, _ = load_container_file(rep["em_json"])
    d1 = c.graphs["g1"].find_node_by_id("d1").data
    assert d1["url"] == "DosCo/D.01.pdf"
    assert "/asset/sha256:" in d1["addresses"][1]["locator"]
    assert c.graphs["g1"].find_node_by_id("v").data["url"] == "../RM/model.glb"
    block = c.header["places"]
    assert block["work"] == "folder"
    assert block["origin"]["room"] == ROOM and block["origin"]["cursor"] == "c42"
    assert block["origin"]["node"] == node.url
    assert R.study_places(c, em_json=rep["em_json"])["work"] == "folder"
    assert "the folder" in rep["sentence"]


def test_a_cut_run_resumes_and_never_overwrites(node, tmp_path):
    dest = tmp_path / "Scavo"
    (dest / "EM/DosCo").mkdir(parents=True)
    (dest / "EM/DosCo/D.01.pdf").write_bytes(b"somebody else's D.01")
    with pytest.raises(X.ExportInterrupted):
        X.room_export(node.url, ROOM, str(dest), mode="keep", stop_after=1,
                      today=datetime.date(2026, 12, 26))
    first = list(node.gets)
    assert len(first) == 1
    rep = X.room_export(node.url, ROOM, str(dest), mode="keep", today=datetime.date(2026, 12, 26))
    assert len(node.gets) == 3                                 # nothing twice
    assert (dest / "EM/DosCo/D.01.pdf").read_bytes() == b"somebody else's D.01"
    renamed = dest / f"EM/DosCo/D.01.{sha(FILES['pdf'])[:8]}.pdf"
    assert renamed.read_bytes() == FILES["pdf"]
    c, _ = load_container_file(rep["em_json"])
    locs = [a["locator"] for a in c.graphs["g1"].find_node_by_id("d1").data["addresses"]]
    assert f"DosCo/D.01.{sha(FILES['pdf'])[:8]}.pdf" in locs


def test_bytes_that_are_not_the_fingerprint_are_refused(node, tmp_path):
    def liar(hexd, dest):
        with open(dest, "wb") as fh:
            fh.write(b"not it")
    rep = X.room_export(node.url, ROOM, str(tmp_path / "S"), mode="keep", download=liar,
                        today=datetime.date(2026, 12, 26))
    assert rep["files"]["failed"] == 3 and rep["files"]["downloaded"] == 0
    assert not (tmp_path / "S/EM/DosCo/D.01.pdf").exists()


def test_after_the_embargo_the_file_comes(node, tmp_path):
    rep = X.room_export(node.url, ROOM, str(tmp_path / "S"), mode="keep",
                        today=datetime.date(2099, 6, 1))
    assert rep["withheld"] == [] and (tmp_path / "S/EM/DosCo/D.99.pdf").is_file()
