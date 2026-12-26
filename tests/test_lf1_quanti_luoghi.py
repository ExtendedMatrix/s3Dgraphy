"""MICRO-LF1 point 3 (E.D., 26 Dec 2026, 11:55) · in how many places each file is.

«Al sicuro» = at least two places, one of them off the computer. Two paths on
one volume are one place; an OneDrive folder is disk + cloud (synced); a
placeholder without bytes does not count on the disk; the remakeable versions
do not raise the warning; an external disk is recognised by its volume
identity, not its path.
"""
import hashlib
import os

from s3dgraphy.container import Container
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.resource_node import ResourceNode
from s3dgraphy.places import count as C

NODE = "https://node.example"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def _study(*resources):
    g = Graph(graph_id="g")
    for r in resources:
        g.add_node(r)
    return Container(graphs={"g": g}, active_graph_id="g")


def _res(rid, url, body=None, *, addresses=None, tier=None, size=True):
    r = ResourceNode(rid, name=rid, url=url, tier=tier,
                     checksum=f"sha256:{sha(body)}" if body is not None else None,
                     size_bytes=len(body) if (body is not None and size) else None)
    if addresses:
        r.data["addresses"] = [{"locator": a} for a in addresses]
    return r


def _project(tmp_path, cloud=False):
    base = tmp_path / ("Library/CloudStorage/OneDrive-CNR" if cloud else "work")
    root = base / "Scavo"
    for rel in ("EM/DosCo", "RB", "RM/versions"):
        (root / rel).mkdir(parents=True, exist_ok=True)
    return root


def _volumes(mapping):
    """A fake volume identity: by path prefix."""
    def fn(path):
        for prefix, vol in mapping.items():
            if str(path).startswith(str(prefix)):
                return dict(vol, mount=str(prefix))
        return {"id": "internal", "internal": True, "label": "Macintosh HD", "mount": "/"}
    return fn


def test_two_paths_on_one_disk_are_one_place_and_not_safe(tmp_path):
    root = _project(tmp_path)
    body = b"%PDF the dossier"
    (root / "EM/DosCo/D.01.pdf").write_bytes(body)
    (root / "RB/D.01.pdf").write_bytes(body)
    c = _study(_res("d1", "DosCo/D.01.pdf", body, addresses=["../RB/D.01.pdf"]))
    r = C.file_places(c, em_json=str(root / "EM/s.em.json"), volume_fn=_volumes({}),
                      cloud_fn=lambda p: False)
    f = r["files"][0]
    assert f["count"] == 1 and not f["safe"] and f["class"] == "document"
    assert f["places"][0]["how"] == "size"
    s = r["summary"]
    assert s["single_place"] == 1 and s["only_this_computer"] == 1
    assert s["sentence"].startswith("1 files in one place only")


def test_an_external_disk_is_a_place_by_its_identity(tmp_path):
    root = _project(tmp_path)
    body = b"OBJ master"
    (root / "RB/LOD0.obj").write_bytes(body)
    ext = tmp_path / "Volumes" / "LaCie 1"
    ext.mkdir(parents=True)
    (ext / "LOD0.obj").write_bytes(body)
    c = _study(_res("m", "../RB/LOD0.obj", body, tier="master", addresses=[str(ext / "LOD0.obj")]))
    vol = _volumes({ext: {"id": "uuid:LACIE", "internal": False, "label": "LaCie"}})
    r = C.file_places(c, em_json=str(root / "EM/s.em.json"), volume_fn=vol, cloud_fn=lambda p: False,
                      check="bytes")
    f = r["files"][0]
    assert f["safe"] and f["count"] == 2 and f["off_computer"] == 1 and f["class"] == "master"
    ids = {p["id"]: p for p in f["places"]}
    assert ids["volume:uuid:LACIE"]["how"] == "bytes" and ids["volume:uuid:LACIE"]["off_computer"]
    assert f["certainty"] == "verified"


def test_onedrive_is_disk_plus_cloud_synced_and_a_placeholder_does_not_count(tmp_path):
    root = _project(tmp_path, cloud=True)
    body = b"JPEG photo"
    (root / "EM/DosCo/D.02.jpg").write_bytes(body)
    (root / "EM/DosCo/D.03.jpg").write_bytes(b"x" * 10)
    c = _study(_res("d2", "DosCo/D.02.jpg", body), _res("d3", "DosCo/D.03.jpg", b"x" * 10))
    placeholder = lambda p: p.endswith("D.03.jpg")  # noqa: E731
    r = C.file_places(c, em_json=str(root / "EM/s.em.json"), volume_fn=_volumes({}),
                      cloud_fn=placeholder)
    by = {f["resources"][0]: f for f in r["files"]}
    d2 = by["d2"]
    assert d2["safe"] and d2["synced_only"]
    kinds = sorted(p["kind"] for p in d2["places"])
    assert kinds == ["cloud", "volume"]
    cloud = next(p for p in d2["places"] if p["kind"] == "cloud")
    assert cloud["synced"] and "deletion" in cloud["note"]
    d3 = by["d3"]
    assert d3["count"] == 1 and [p["kind"] for p in d3["places"]] == ["cloud"]
    assert "placeholder" in d3["places"][0]["note"]
    assert r["summary"]["synced_only"] == 1


def test_the_room_and_the_declared_places(tmp_path):
    root = _project(tmp_path)
    body = b"GLB model"
    hexd = sha(body)
    (root / "RM/model.glb").write_bytes(body)
    store = f"{NODE}/v1/rooms/scavo/asset/sha256:{hexd}"
    c = _study(_res("m", store, body, addresses=["../RM/model.glb", "https://example.org/m.glb",
                                                 "https://zenodo.org/records/1/files/m.glb"]))
    em = str(root / "EM/s.em.json")
    asked = []

    def node_has(node, room, h):
        asked.append((node, room, h))
        return True
    r = C.file_places(c, em_json=em, volume_fn=_volumes({}), cloud_fn=lambda p: False,
                      node_has=node_has)
    f = r["files"][0]
    assert asked == [(NODE, "scavo", hexd)]
    ids = {p["id"]: p for p in f["places"]}
    room = ids[f"room:{NODE}|scavo"]
    assert room["how"] == "bytes" and room["role"] == "work"     # brought into the room
    assert ids["archive:zenodo.org"]["how"] == "declared"
    assert f["references"][0]["where"] == "example.org"           # listed, not counted
    assert f["count"] == 3 and f["safe"] and f["certainty"] == "partly_declared"
    # the store says it does not have them: not counted
    r = C.file_places(c, em_json=em, volume_fn=_volumes({}), cloud_fn=lambda p: False,
                      node_has=lambda n, rm, h: False)
    room = next(p for p in r["files"][0]["places"] if p["kind"] == "room")
    assert room["counts"] is False and r["files"][0]["count"] == 2


def test_remakeable_versions_do_not_raise_the_warning(tmp_path):
    root = _project(tmp_path)
    (root / "RM/versions/m@lod2-web.glb").write_bytes(b"glb web")
    (root / "RM/d.glb").write_bytes(b"dist")
    c = _study(_res("v", "../RM/versions/m@lod2-web.glb", b"glb web"),
               _res("d", "../RM/d.glb", b"dist", tier="distribution"))
    r = C.file_places(c, em_json=str(root / "EM/s.em.json"), volume_fn=_volumes({}),
                      cloud_fn=lambda p: False)
    assert all(f["remakeable"] for f in r["files"])
    s = r["summary"]
    assert s["remakeable"] == 2 and s["single_place"] == 0 and s["at_risk"] == 0


def test_changed_bytes_are_not_the_file(tmp_path):
    root = _project(tmp_path)
    (root / "EM/DosCo/D.04.pdf").write_bytes(b"new bytes!")
    c = _study(_res("d", "DosCo/D.04.pdf", b"old bytes!"))
    r = C.file_places(c, em_json=str(root / "EM/s.em.json"), volume_fn=_volumes({}),
                      cloud_fn=lambda p: False, check="bytes")
    f = r["files"][0]
    assert f["count"] == 0 and "changed" in f["places"][0]["note"]


def test_same_bytes_named_twice_are_one_file(tmp_path):
    root = _project(tmp_path)
    body = b"one pdf"
    (root / "EM/DosCo/a.pdf").write_bytes(body)
    c = _study(_res("a", "DosCo/a.pdf", body), _res("b", "DosCo/a.pdf", body))
    r = C.file_places(c, em_json=str(root / "EM/s.em.json"), volume_fn=_volumes({}),
                      cloud_fn=lambda p: False, check="declared")
    assert len(r["files"]) == 1 and r["files"][0]["resources"] == ["a", "b"]
    assert r["files"][0]["places"][0]["how"] == "declared"


def test_the_volume_of_this_computer_has_an_identity():
    vol = C.volume_of(os.path.expanduser("~"))
    assert vol["id"] and vol["id"] != "unknown" and vol["internal"] is True
