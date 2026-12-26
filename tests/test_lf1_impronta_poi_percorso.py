"""MICRO-LF1 point 4 (E.D., 26 Dec 2026) · first the fingerprint, then the path.

A file changed, moved, renamed: proposals, never corrections on their own.
The real case: the copies of Templu Mare in old_versions/, where no relative
path is found and one folder up finds them all.
"""
import hashlib
import pathlib

import pytest

from s3dgraphy.container import Container
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.resource_node import ResourceNode
from s3dgraphy.places import relink as L


def sha(b):
    return hashlib.sha256(b).hexdigest()


def _study(*resources):
    g = Graph(graph_id="g")
    for r in resources:
        g.add_node(r)
    return Container(graphs={"g": g}, active_graph_id="g")


def _res(rid, url, body=None):
    return ResourceNode(rid, name=rid, url=url,
                        checksum=f"sha256:{sha(body)}" if body is not None else None,
                        size_bytes=len(body) if body is not None else None)


def _project(tmp_path):
    root = tmp_path / "TM"
    for rel in ("EM/DosCo", "EM/old_versions", "RB", "elsewhere"):
        (root / rel).mkdir(parents=True, exist_ok=True)
    return root


def test_the_old_versions_case_one_folder_up(tmp_path):
    root = _project(tmp_path)
    a, b, c = b"%PDF a", b"%PDF b", b"glb c"
    (root / "EM/DosCo/a.pdf").write_bytes(a)
    (root / "EM/DosCo/b.pdf").write_bytes(b"%PDF b, edited")      # changed since
    (root / "RB/c.glb").write_bytes(c)
    study = _study(_res("a", "DosCo/a.pdf", a), _res("b", "DosCo/b.pdf", b),
                   _res("c", "../RB/c.glb", c), _res("n", "DosCo/nofp.pdf"))
    (root / "EM/DosCo/nofp.pdf").write_bytes(b"?")
    em = root / "EM/old_versions/TM_v14.em.json"
    got = L.propose(study, str(em), walk=False)
    s = got["summary"]
    assert s["found_here"] == 0 and s["missing"] == 4
    assert got["rebase"]["prefix"] == ".." and got["rebase"]["resolves"] == 4
    by = {p["id"]: p for p in got["proposals"]}
    assert by["a"]["kind"] == "rebase" and by["a"]["how"] == "exact" and by["a"]["sure"]
    assert by["a"]["to_locator"] == "../DosCo/a.pdf"
    assert by["c"]["to_locator"] == "../../RB/c.glb"
    assert by["b"]["how"] == "differs" and not by["b"]["sure"]
    assert by["n"]["how"] == "name" and not by["n"]["sure"]
    assert "one folder up" in s["sentence"]


def test_moved_and_renamed_by_fingerprint(tmp_path):
    root = _project(tmp_path)
    a, b = b"bytes of a", b"bytes of b"
    (root / "elsewhere/a.pdf").write_bytes(a)               # moved, same name
    (root / "elsewhere/renamed.pdf").write_bytes(b)         # another name
    (root / "elsewhere/x.pdf").write_bytes(b"other")        # a homonym that is not it
    study = _study(_res("a", "DosCo/a.pdf", a), _res("b", "DosCo/b.pdf", b),
                   _res("x", "DosCo/x.pdf", b"the real x"))
    got = L.propose(study, str(root / "EM/s.em.json"))
    by = {p["id"]: p for p in got["proposals"]}
    assert by["a"]["kind"] == "moved" and by["a"]["how"] == "exact"
    assert by["a"]["to_locator"] == "../elsewhere/a.pdf"
    assert by["b"]["kind"] == "renamed" and by["b"]["sure"]
    assert "x" not in by                                       # a name is not the bytes
    assert got["summary"]["still_missing"] == 1


def test_changed_at_its_path_is_a_new_version(tmp_path):
    root = _project(tmp_path)
    (root / "EM/DosCo/a.pdf").write_bytes(b"today")
    study = _study(_res("a", "DosCo/a.pdf", b"yesterday"))
    got = L.propose(study, str(root / "EM/s.em.json"))
    p = got["proposals"][0]
    assert p["kind"] == "changed" and p["sha256_now"] == f"sha256:{sha(b'today')}"
    assert "nothing is overwritten" in p["proposal"]
    assert L.apply(study, got["proposals"], ["a"], confirmed=True) == \
        ["left a: a changed file is a new version, not a relink"]


def test_nothing_is_written_without_a_yes(tmp_path):
    root = _project(tmp_path)
    (root / "EM/DosCo/a.pdf").write_bytes(b"A")
    study = _study(_res("a", "DosCo/a.pdf", b"A"), _res("z", "DosCo/z.pdf"))
    study.graphs["g"].find_node_by_id("a").data["addresses"] = [
        {"locator": "DosCo/a.pdf"}, {"locator": "s3://em/" + sha(b"A")}]
    got = L.propose(study, str(root / "EM/old_versions/v.em.json"), walk=False)
    node = study.graphs["g"].find_node_by_id("a")
    assert node.data["url"] == "DosCo/a.pdf"
    with pytest.raises(PermissionError):
        L.apply(study, got["proposals"], ["a"], confirmed=False)
    done = L.apply(study, got["proposals"], ["a"], confirmed=True)
    assert done == ["relinked a: DosCo/a.pdf → ../DosCo/a.pdf"]
    assert node.data["url"] == "../DosCo/a.pdf"
    assert node.data["addresses"][0]["locator"] == "../DosCo/a.pdf"
    assert node.data["addresses"][1]["locator"].startswith("s3://")


def test_a_blend_datablock_keeps_its_suffix(tmp_path):
    root = _project(tmp_path)
    (root / "EM/scene.blend").write_bytes(b"BLENDER")
    study = _study(ResourceNode("m", name="m", url="blend://scene.blend#Mesh/Wall"))
    got = L.propose(study, str(root / "EM/old_versions/v.em.json"), walk=False)
    assert got["proposals"][0]["to_locator"] == "blend://../scene.blend#Mesh/Wall"


TM = pathlib.Path.home() / ("Library/CloudStorage/OneDrive-CNR/Dottorato Bucarest/14_EM_1.6_lavoro/"
                            "TempluMare_v2_for_3DR_2026-10-06/EM/old_versions/"
                            "TempluMare_v14.prima-pulizia-2026-12-12.em.json")


def test_the_real_templu_mare_copy(tmp_path):
    if not TM.is_file():
        pytest.skip("Templu Mare's old_versions are not on this computer")
    from s3dgraphy.container import load_container_file
    c, _ = load_container_file(str(TM))
    got = L.propose(c, str(TM), verify=False, walk=False, max_hash_bytes=0)
    s = got["summary"]
    assert s["found_here"] == 0 and s["missing"] > 800
    assert got["rebase"]["prefix"] == ".." and got["rebase"]["resolves"] == s["missing"]
