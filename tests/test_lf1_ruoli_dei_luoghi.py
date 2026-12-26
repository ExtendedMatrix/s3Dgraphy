"""MICRO-LF1 point 2 (E.D., 26 Dec 2026) · the roles of the places.

Work (one per study), other place, archive, reference: declared once per
study with the exception per resource; deduced when not written, and said to
be deduced. `residency` alone is not enough: made precise, the files that
exist untouched.
"""
import pytest

from s3dgraphy.container import Container, build_container, parse_container
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.resource_node import ResourceNode
from s3dgraphy.places import roles as R

NODE = "https://node.example"
HEX = "a" * 64
HEX2 = "b" * 64


def store(hexd, room="templu"):
    return f"{NODE}/v1/rooms/{room}/asset/sha256:{hexd}"


def _study(*resources):
    g = Graph(graph_id="g")
    for r in resources:
        g.add_node(r)
    return Container(graphs={"g": g}, active_graph_id="g")


def _res(rid, url, *, residency=None, addresses=None, checksum=None):
    r = ResourceNode(rid, name=rid, url=url, residency=residency, checksum=checksum)
    if addresses:
        r.data["addresses"] = addresses
    return r


def test_address_kinds():
    assert R.address_kind(store(HEX)) == "node_store"
    assert R.address_kind("DosCo/D.01.jpg") == "disk"
    assert R.address_kind("../RB/x.glb") == "disk"
    assert R.address_kind("blend://../RM/a.blend#Mesh/x") == "disk"
    assert R.address_kind("onedrive://Dottorato/x.pdf") == "cloud"
    assert R.address_kind("https://zenodo.org/records/123/files/x.pdf") == "archive"
    assert R.address_kind("https://doi.org/10.5281/zenodo.123") == "archive"
    assert R.address_kind("smb://nas.local/share/x") == "share"
    assert R.address_kind("https://example.org/page") == "web"
    assert R.address_kind("s3://em/" + HEX) == "bucket"
    assert R.cloud_provider("/Users/x/Library/CloudStorage/OneDrive-CNR/a/b.pdf") == "onedrive"
    assert R.cloud_provider("/Users/x/Documents/b.pdf") is None


def test_residency_is_made_precise_without_rewriting_it():
    r = _res("r1", store(HEX), residency="resident", checksum=f"sha256:{HEX}",
             addresses=[{"locator": store(HEX), "residency": "resident"},
                        {"locator": "DosCo/D.01.jpg", "residency": "resident"}])
    before = dict(r.data)
    rows = R.residency_detail(r)
    assert [(x["kind"], x["precise"]) for x in rows] == [("node_store", "in_room_store"),
                                                         ("disk", "on_disk")]
    assert rows[0]["primary"] and not rows[1]["primary"]
    assert r.data == before
    od = _res("r2", "/Users/x/Library/CloudStorage/OneDrive-CNR/p/D.01.jpg")
    row = R.residency_detail(od)[0]
    assert row["precise"] == "on_disk" and row["synced"] == "onedrive"
    ref = _res("r3", "https://example.org/x")
    assert R.residency_detail(ref)[0]["precise"] == "elsewhere"


def test_deduced_folder_is_the_place_of_work(tmp_path):
    em = tmp_path / "EM" / "s.em.json"
    em.parent.mkdir()
    c = _study(_res("r1", "DosCo/D.01.jpg"), _res("r2", "https://example.org/x"),
               _res("r3", "https://zenodo.org/records/9/files/x.pdf"))
    got = R.study_places(c, em_json=str(em))
    assert got["work"] == "folder" and got["declared"] is False
    roles = {p["id"]: (p["role"], p["declared"]) for p in got["places"]}
    assert roles["folder"] == ("work", False)
    assert roles["web:example.org"] == ("reference", False)
    assert roles["archive:zenodo.org"] == ("archive", False)
    assert all("deduced" in p["reason"] for p in got["places"])


def test_a_study_brought_into_a_room_works_in_the_room(tmp_path):
    em = tmp_path / "EM" / "s.em.json"
    em.parent.mkdir()
    rs = [_res(f"r{i}", store(f"{i:064x}"), residency="resident",
               addresses=[{"locator": store(f"{i:064x}"), "residency": "resident"},
                          {"locator": f"DosCo/D.{i}.jpg"}]) for i in range(3)]
    got = R.study_places(_study(*rs), em_json=str(em))
    pid = f"room:{NODE}|templu"
    assert got["work"] == pid and "brought into the room" in got["reason"]
    roles = {p["id"]: p["role"] for p in got["places"]}
    assert roles["folder"] == "other"
    # opened from the room says so directly
    got = R.study_places(_study(_res("x", "DosCo/a.pdf")),
                         opened_from={"kind": "room", "node": NODE + "/", "room": "templu"})
    assert got["work"] == pid and "opened from this room" in got["reason"]


def test_declared_once_with_an_exception_per_resource(tmp_path):
    c = _study(_res("master", "/Volumes/LaCie/TM/LOD0.obj"), _res("d1", "DosCo/a.pdf"),
               _res("w", "https://example.org/x"))
    block = R.declare(c, [
        {"id": "room", "kind": "room", "node": NODE, "room": "templu"},
        {"id": "folder", "kind": "folder", "where": "."},
        {"id": "lacie", "kind": "volume", "volume": "UUID-1", "label": "LaCie"},
        {"id": "zenodo", "kind": "archive", "where": "zenodo.org", "role": "archive"},
    ], work="room", exceptions=[{"resource": "master", "work": "lacie", "why": "120 GB"}])
    assert block["work"] == "room"
    doc = build_container(c)
    back, _ = parse_container(doc)
    got = R.study_places(back, em_json=str(tmp_path / "EM" / "s.em.json"))
    assert got["declared"] is True and got["work"] == "room"
    roles = {p["id"]: (p["role"], p["declared"]) for p in got["places"]}
    assert roles["room"] == ("work", True) and roles["folder"] == ("other", True)
    assert roles["zenodo"] == ("archive", True)
    # a place the addresses name and the declaration does not: deduced, and said
    assert roles["web:example.org"] == ("reference", False)
    assert R.work_place_for("master", got) == "lacie"
    assert R.work_place_for("d1", got) == "room"
    assert R.role_of("lacie", got, "master") == "work"
    assert R.role_of("room", got, "master") == "other"


def test_one_place_of_work_only_and_nothing_written_on_refusal():
    c = _study()
    with pytest.raises(R.PlacesError):
        R.declare(c, [{"id": "a", "kind": "folder", "role": "work"},
                      {"id": "b", "kind": "folder"}], work="b")
    with pytest.raises(R.PlacesError):
        R.declare(c, [{"id": "a", "kind": "folder"}], work="zzz")
    with pytest.raises(R.PlacesError):
        R.declare(c, [{"id": "a", "kind": "room"}], work="a")
    with pytest.raises(R.PlacesError):
        R.declare(c, [{"id": "a", "kind": "folder"}], work="a",
                  exceptions=[{"resource": "x", "work": "nope"}])
    assert "places" not in c.header
