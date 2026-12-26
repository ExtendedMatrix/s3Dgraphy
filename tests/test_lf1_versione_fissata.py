"""MICRO-LF1 point 6 (E.D., 26 Dec 2026) · the list of a fixed version.

Every cited file with its fingerprint, size and places; checkable later; ready
for an archive deposit (Zenodo: only the form, no network call).
"""
import datetime
import hashlib
import json
import os
import subprocess

from s3dgraphy.container import Container, pin_version
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.resource_node import ResourceNode
from s3dgraphy.places import manifest as M
from s3dgraphy.rights import declare_statements

ORCID = "https://orcid.org/0000-0002-1825-0097"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def _study(tmp_path):
    root = tmp_path / "Scavo"
    for rel in ("EM/DosCo", "RB", "RM/versions"):
        (root / rel).mkdir(parents=True)
    files = {"EM/DosCo/D.01.pdf": b"%PDF one", "RB/LOD0.obj": b"o mesh",
             "RM/versions/m@lod2-web.glb": b"glb web", "EM/DosCo/D.99.pdf": b"%PDF closed"}
    for rel, body in files.items():
        (root / rel).write_bytes(body)
    g = Graph(graph_id="g1")
    g.name = "Scavo 2026"
    for rid, rel in (("d1", "DosCo/D.01.pdf"), ("m", "../RB/LOD0.obj"),
                     ("v", "../RM/versions/m@lod2-web.glb"), ("c", "DosCo/D.99.pdf")):
        body = files[rel.replace("../", "") if rel.startswith("../") else "EM/" + rel]
        g.add_node(ResourceNode(rid, name=rid, url=rel, checksum=f"sha256:{sha(body)}",
                                size_bytes=len(body)))
    g.add_node(ResourceNode("gone", name="gone", url="DosCo/D.50.pdf",
                            checksum=f"sha256:{sha(b'nowhere')}"))
    declare_statements(g, "c", attributor=ORCID, embargo="2099-01-01", at="2026-12-26T10:00:00Z")
    c = Container(graphs={"g1": g}, active_graph_id="g1")
    return root, c, files


def test_the_list_of_a_fixed_version(tmp_path):
    root, c, files = _study(tmp_path)
    em = str(root / "EM/scavo.em.json")
    pin = pin_version(c, at="2026-12-26T12:00:00Z")
    man = M.fixed_version(c, em_json=em, pin=pin, today=datetime.date(2026, 12, 26),
                          volume_fn=lambda p: {"id": "internal", "internal": True, "label": "HD", "mount": "/"},
                          cloud_fn=lambda p: False)
    assert man["format"] == "em-fixed-version/1"
    assert man["study"]["pin_id"] == pin["id"] and man["study"]["em_json"] == "EM/scavo.em.json"
    paths = [f["path"] for f in man["files"]]
    assert paths == ["EM/DosCo/D.01.pdf", "RB/LOD0.obj", "RM/versions/m@lod2-web.glb"]
    d1 = man["files"][0]
    assert d1["sha256"] == f"sha256:{sha(files['EM/DosCo/D.01.pdf'])}"
    assert d1["md5"] == "md5:" + hashlib.md5(files["EM/DosCo/D.01.pdf"]).hexdigest()
    assert d1["size"] == len(files["EM/DosCo/D.01.pdf"]) and d1["places"][0]["how"] == "size"
    assert [w["resources"] for w in man["withheld"]] == [["c"]]
    assert [n["resources"] for n in man["not_here"]] == [["gone"]]
    assert man["totals"] == {"files": 3, "bytes": sum(f["size"] for f in man["files"]), "withheld": 1,
                             "not_here": 1, "changed_since_stamp": 0, "outside_project": 0}
    # checkable later, also with sha256sum itself
    out = M.write(man, str(root / "EM"))
    assert M.verify(json.load(open(out["json"])), str(root))["ok"]
    try:
        r = subprocess.run(["shasum", "-a", "256", "-c", out["sha256sums"]], cwd=root,
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
    except FileNotFoundError:
        pass
    (root / "RB/LOD0.obj").write_bytes(b"o MESH")                 # same size, other bytes
    (root / "EM/DosCo/D.01.pdf").unlink()
    v = M.verify(man, str(root))
    assert not v["ok"] and v["missing"] == 1 and v["changed"] == 1
    assert M.verify(man, str(root), size_only=True)["changed"] == 0


def test_a_changed_file_is_listed_as_it_is(tmp_path):
    root, c, files = _study(tmp_path)
    (root / "RB/LOD0.obj").write_bytes(b"o mesh, edited")
    man = M.fixed_version(c, em_json=str(root / "EM/scavo.em.json"), check="declared",
                          today=datetime.date(2026, 12, 26),
                          volume_fn=lambda p: {"id": "i", "internal": True, "label": "", "mount": "/"},
                          cloud_fn=lambda p: False)
    obj = next(f for f in man["files"] if f["path"] == "RB/LOD0.obj")
    assert obj["sha256"] == f"sha256:{sha(b'o mesh, edited')}"
    assert obj["changed_since_stamp"] == f"sha256:{sha(files['RB/LOD0.obj'])}"


def test_the_form_of_a_zenodo_deposit(tmp_path):
    root, c, files = _study(tmp_path)
    # the study card reads its authors (here the legacy list on graph.data)
    c.graphs["g1"].data["authors"] = ["Emanuel Demetrescu"]
    pin = pin_version(c, at="2026-12-26T12:00:00Z")
    man = M.fixed_version(c, em_json=str(root / "EM/scavo.em.json"), pin=pin,
                          today=datetime.date(2026, 12, 26),
                          volume_fn=lambda p: {"id": "i", "internal": True, "label": "", "mount": "/"},
                          cloud_fn=lambda p: False)
    dep = M.zenodo_deposit(man)
    md = dep["metadata"]
    assert md["upload_type"] == "dataset" and md["title"].startswith("Scavo 2026")
    assert md["license"] == "cc-by-sa-4.0" and md["publication_date"] == "2026-12-26"
    assert [f["filename"] for f in dep["files"]] == [f["path"] for f in man["files"]]
    assert all(f["checksum"].startswith("md5:") for f in dep["files"])
    assert "DosCo/D.99.pdf" not in json.dumps(dep["files"])
    assert any("embargo" in n for n in dep["notes"])
    assert md["creators"] == [{"name": "Emanuel Demetrescu"}]


def test_creators_carry_the_orcid_and_not_the_ai():
    man = {"study": {"title": "T", "authors": [{"name": "E. D.", "orcid": ORCID},
                                               {"name": "N. N.", "orcid": "noorcid"},
                                               {"name": "Claude", "kind": "ai"}],
                     "version": {"number": 3}, "license": "CC-BY-4.0", "em_json": "EM/t.em.json"},
           "pinned_at": "2026-12-26T12:00:00Z", "files": [], "withheld": [], "not_here": [],
           "totals": {"files": 0}}
    md = M.zenodo_deposit(man)["metadata"]
    assert md["creators"] == [{"name": "E. D.", "orcid": "0000-0002-1825-0097"}, {"name": "N. N."}]
    assert md["title"] == "T (v3)" and md["license"] == "cc-by-4.0" and md["version"] == "3"
