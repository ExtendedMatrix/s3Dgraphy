"""MICRO-LF1 point 1 (E.D., 26 Dec 2026) · the standard tree has a version.

Versions are data; the study declares which one it follows (without a
declaration: today's); a new version knows where things were in the old one;
the numbered forms (06_EM, 05_RB, 07_SB of the Basilica) are recognised.
"""
import os
import pathlib

import pytest

from s3dgraphy import project_tree as PT
from s3dgraphy.container import Container, build_container, parse_container
from s3dgraphy.graph import Graph
from s3dgraphy.places import tree as T


def _mk(root, *rels):
    for rel in rels:
        (root / rel).mkdir(parents=True, exist_ok=True)
    return root


def test_the_versions_are_data_and_the_current_is_today_s_tree():
    assert T.version_ids() == ["1", "2"]
    assert T.current_version() == "2"
    # project_tree's constants ARE the current version: one tree, not two
    assert tuple(T.standard_dirs_of_current()) == PT.STANDARD_DIRS
    assert "GIS" not in T.top_names("1") and "GIS" in T.top_names("2")
    with pytest.raises(T.TreeVersionError):
        T.version("99")


def test_a_study_declares_its_version_and_without_it_follows_today_s():
    c = Container(graphs={"g": Graph(graph_id="g")}, active_graph_id="g")
    assert T.declared_version(c) == {"version": "2", "declared": False, "known": True}
    T.declare_version(c, "1")
    doc = build_container(c)
    assert doc["header"]["project_tree"] == {"version": "1"}
    back, _ = parse_container(doc)
    assert T.declared_version(back) == {"version": "1", "declared": True, "known": True}
    # a newer version this library does not know: said, today's used to look
    doc["header"]["project_tree"] = {"version": "7"}
    got = T.declared_version(doc)
    assert got["known"] is False and got["written"] == "7" and got["version"] == "2"
    with pytest.raises(T.TreeVersionError):
        T.declare_version(c, "7")


def test_create_and_distance(tmp_path):
    made = T.create(str(tmp_path), "Uno", vid="1")
    root = pathlib.Path(made["root"])
    assert made["version"] == "1" and not (root / "GIS").exists()
    assert T.distance(str(root), "1")["standard"]
    d2 = T.distance(str(root), "2")
    assert d2["missing_dirs"] == ["GIS"] and d2["score"] == 1 and not d2["standard"]
    assert T.guess_version(str(root))["version"] == "1"
    made2 = T.create(str(tmp_path), "Due")
    assert made2["version"] == "2" and T.distance(made2["root"])["standard"]
    assert T.guess_version(made2["root"])["version"] == "2"


def test_the_numbered_forms_are_recognised(tmp_path):
    root = _mk(tmp_path / "Basilica", "06_EM/DosCo", "06_EM/proxies", "05_RB", "07_SB",
               "01_Archival_Sources", "10_Presentations")
    rec = T.recognise(str(root))
    assert rec["mapping"]["EM"] == "06_EM"
    assert rec["mapping"]["EM/DosCo"] == "06_EM/DosCo"
    assert rec["mapping"]["RB"] == "05_RB" and rec["mapping"]["SB"] == "07_SB"
    assert rec["mapping"]["RM"] is None
    assert set(rec["numbered"]) == {"EM", "RB", "SB"}
    dist = T.distance(str(root))
    assert set(dist["missing_dirs"]) == {"RM", "GIS"}
    assert dist["renamed"]["RB"] == "05_RB"
    assert "01_Archival_Sources" in dist["extra_dirs"]
    assert T.actual_path("RB/Cesium/t.3tz", str(root)) == "05_RB/Cesium/t.3tz"
    assert T.canonical_path("05_RB/Cesium/t.3tz", str(root)) == "RB/Cesium/t.3tz"
    # the project of an em.json in 06_EM is found, and the resolver's bases
    # are the real folders
    em = root / "06_EM" / "Basilica.em.json"
    em.write_text("{}")
    assert PT.find_project_root(str(em)) == str(root)
    bases = PT.search_bases(str(root))
    assert bases[0] == str(root / "06_EM") and str(root / "05_RB") in bases


def test_a_plain_name_wins_and_two_numbered_are_said(tmp_path):
    root = _mk(tmp_path / "p", "EM", "03_EM", "05_RB", "08_RB")
    rec = T.recognise(str(root))
    assert rec["mapping"]["EM"] == "EM" and "EM" not in rec["numbered"]
    assert rec["ambiguous"]["RB"] == ["05_RB", "08_RB"]


def test_a_new_version_knows_where_things_were():
    data = T.versions_data()
    data["versions"].append({
        "id": "3", "previous": "2", "date": "2027-01-01", "source": "test",
        "moved": {"EM/DosCo": "DOC", "GIS": "EM/GIS"},
        "dirs": [{"rel": r} for r in ("EM", "DOC", "EM/proxies", "RB", "SB", "RM", "EM/GIS")],
        "files": [], "variants_dir": "versions"})
    data["current"] = "3"
    assert T.translate("EM/DosCo/D.01.jpg", "1", data=data) == "DOC/D.01.jpg"
    assert T.translate("GIS/strade.gpkg", "2", "3", data=data) == "EM/GIS/strade.gpkg"
    assert T.translate("RB/LOD0.obj", "1", data=data) == "RB/LOD0.obj"
    # and back
    assert T.translate("DOC/D.01.jpg", "3", "1", data=data) == "EM/DosCo/D.01.jpg"
    # the shipped table is not touched by a caller's copy
    assert T.current_version() == "2"


def test_the_real_basilica_tree_is_recognised():
    root = pathlib.Path.home() / "Library/CloudStorage/OneDrive-CNR/0_RACCOLTA_CNR/Basilica Iuilia General"
    if not (root / "06_EM").is_dir():
        pytest.skip("the Basilica's folder is not on this computer")
    rec = T.recognise(str(root))
    assert rec["mapping"]["EM"] == "06_EM" and rec["mapping"]["RB"] == "05_RB"
    assert PT.find_project_root(str(root / "06_EM" / "Basilica.em.json")) == str(root)


def test_the_doors_in_the_api(tmp_path):
    from s3dgraphy import api
    assert api.em_tree_versions()["current"] == "2"
    root = T.create(str(tmp_path), "P")["root"]
    assert api.em_tree_distance(root)["standard"]
    for name in ("study_places", "declare_study_places", "file_places", "propose_relinks",
                 "apply_relinks", "room_export", "fixed_version_manifest",
                 "verify_fixed_version", "zenodo_deposit_form"):
        assert callable(getattr(api, name)), name
