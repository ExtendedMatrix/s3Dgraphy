"""MICRO-RS1 (E.D., 4 Dec 2026, «il master è un padre senza autorità»).

A · an RM carries no address of its own: an old ``url`` / ``tileset_path`` is
    moved onto its resource at load (made when missing, dropped when it is a
    duplicate), em.json schema_version 3, nothing lost in a round trip;
B · the master is proposed (the most resolved version WITH COLOUR), confirmed
    by the person, may be absent; the geometry without colour is for print;
B2 · the density rule, one function, its edges;
C · tileset = alternative (read, no new tier), polygonal geometry = distribution.
"""

import json
import os
from pathlib import Path

import pytest

from s3dgraphy.exporter.emjson_exporter import SCHEMA_VERSION, export_emjson
from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import import_emjson
from s3dgraphy.nodes.group_node import RepresentationModelNodeGroup
from s3dgraphy.nodes.representation_node import RepresentationModelNode
from s3dgraphy.resources.family import (DENSITY_FLOOR, PIECE_CAP, confirm_master,
                                        density_check, family_of, mark_as_print,
                                        master_density, version_class)
from s3dgraphy.resources.files import add_resource
from s3dgraphy.resources.rm_addresses import migrate_rm_addresses
from s3dgraphy.resources.versions import add_version


# ── B2 · the density rule, on its edges ─────────────────────────────────────

@pytest.mark.parametrize("area,regime,density,polygons,tiles", [
    (999, "full", 10_000, 9_990_000, 1),
    (1_000, "full", 10_000, 10_000_000, 1),
    (1_001, "descending", 10_000_000 / 1_001, 10_000_000, 1),
    (2_000, "descending", 5_000, 10_000_000, 1),
    (10_000, "descending", 1_000, 10_000_000, 1),
    (20_000, "descending", 500, 10_000_000, 1),
    (50_000, "tiles", 500, 8_333_333, 3),
])
def test_the_density_of_the_master_on_its_edges(area, regime, density, polygons, tiles):
    r = master_density(area)
    assert r["regime"] == regime
    assert r["density"] == pytest.approx(density)
    assert r["polygons"] == polygons and r["polygons"] <= PIECE_CAP
    assert r["tiles_needed"] == tiles
    assert r["density"] >= DENSITY_FLOOR
    # the territory is not implemented: the function says it, beyond the floor only
    assert ("territorial" in r["territory_note"]) == (regime == "tiles")


def test_the_density_refuses_what_is_not_an_area():
    for bad in (0, -5, "x", None, float("inf")):
        with pytest.raises(ValueError):
            master_density(bad)


def test_within_the_cap_or_split():
    assert density_check(6_000_000, 600)["within_cap"] is True
    assert density_check(6_000_000, 600)["split"] is False
    over = density_check(12_000_000, 800)
    assert over["within_cap"] is False and over["split"] is True
    big = density_check(9_000_000, 50_000)
    assert big["within_cap"] is True and big["split"] is True and "3 tiles" in big["why"]
    assert density_check(None, 500)["within_cap"] is None


# ── A · the RM's address moves onto its resource ───────────────────────────

def _rm(g, rid, name, **data):
    rm = RepresentationModelNode(rid, name=name)
    rm.data.update(data)
    g.add_node(rm)
    return rm


def test_a_duplicate_address_is_dropped_from_the_rm():
    g = Graph("g")
    _rm(g, "rm", "Survey_2015_egm2008", url="../RB/cesium/Survey_2015_egm2008.3tz",
        tileset_path="../RB/cesium/Survey_2015_egm2008.3tz", is_tileset=True)
    res = add_resource(g, name="Survey_2015_egm2008", kind="3d_model", packaging="archive",
                       files=[{"path": "../RB/cesium/Survey_2015_egm2008.3tz"}])
    g.add_edge("l", "rm", res.node_id, "has_linked_resource")
    out = migrate_rm_addresses(g)
    rm = g.find_node_by_id("rm")
    assert "url" not in rm.data and "tileset_path" not in rm.data and rm.data["is_tileset"]
    assert out["moved"] == [] and len(out["duplicates"]) == 1
    assert "1 representation model" in out["warnings"][0]
    assert len([n for n in g.nodes if n.node_type == "resource"]) == 1
    assert migrate_rm_addresses(g) == {"moved": [], "duplicates": [], "warnings": []}


def test_an_address_without_a_resource_becomes_one():
    g = Graph("g")
    _rm(g, "rm", "TempluMare_2013", url="tiles/T.3tz", tileset_path="tiles/T.3tz", is_tileset=True)
    _rm(g, "m2", "Podio", url="models/podio.glb")
    out = migrate_rm_addresses(g)
    assert len(out["moved"]) == 2
    by_hat = {m["hat"]: g.find_node_by_id(m["resource"]) for m in out["moved"]}
    ts, mesh = by_hat["rm"], by_hat["m2"]
    assert ts.data["url"] == "tiles/T.3tz" and ts.data["packaging"] == "archive"
    assert ts.data["tier"] == "distribution" and version_class(ts.data) == "alternative"
    assert mesh.data["url"] == "models/podio.glb" and mesh.data["packaging"] == "file"
    assert version_class(mesh.data) == "distribution"
    for hat, res in by_hat.items():
        assert any(e.edge_source == hat and e.edge_target == res.node_id
                   and e.edge_type == "has_linked_resource" for e in g.edges)
        assert "url" not in g.find_node_by_id(hat).data


def test_an_address_that_differs_from_the_resource_is_kept_beside_it():
    g = Graph("g")
    _rm(g, "rm", "X", url="a/new.glb")
    res = add_resource(g, name="X", kind="3d_model", files=[{"path": "a/old.glb"}])
    g.add_edge("l", "rm", res.node_id, "has_linked_resource")
    out = migrate_rm_addresses(g)
    assert len(out["moved"]) == 1 and any("differing" in w for w in out["warnings"])
    urls = {n.data.get("url") for n in g.nodes if n.node_type == "resource"}
    assert urls == {"a/old.glb", "a/new.glb"}


def test_the_round_trip_loses_nothing_and_writes_schema_3(tmp_path):
    g = Graph("g")
    _rm(g, "rm", "Survey", url="../RB/S.3tz", tileset_path="../RB/S.3tz", is_tileset=True)
    res = add_resource(g, name="Survey", kind="3d_model", packaging="archive",
                       files=[{"path": "../RB/S.3tz"}])
    g.add_edge("l", "rm", res.node_id, "has_linked_resource")
    _rm(g, "m2", "Podio", url="models/podio.glb")
    old = tmp_path / "old.em.json"
    export_emjson(g, str(old))          # written as an older tool would: the RM's address in
    doc = json.loads(old.read_text())
    doc["header"]["schema_version"] = 2
    old.write_text(json.dumps(doc))
    g1, w1 = import_emjson(str(old))
    assert any("RM address" in w for w in w1)
    new = tmp_path / "new.em.json"
    export_emjson(g1, str(new))
    d1 = json.loads(new.read_text())
    assert d1["header"]["schema_version"] == SCHEMA_VERSION == 3
    nodes = [n for gr in d1["graphs"].values() for n in gr["nodes"]]
    for n in nodes:
        if n["node_type"] == "representation_model":
            assert "url" not in n.get("data", {}) and "tileset_path" not in n.get("data", {})
    urls = {n["data"].get("url") for n in nodes if n["node_type"] == "resource"}
    assert {"../RB/S.3tz", "models/podio.glb"} <= urls
    g2, w2 = import_emjson(str(new))
    assert not any("RM address" in w for w in w2)
    assert len(g2.nodes) == len(g1.nodes) and len(g2.edges) == len(g1.edges)


RS1_DATA = os.environ.get("RS1_DATA")  # a folder with COPIES of the datasets, never OneDrive


@pytest.mark.skipif(not RS1_DATA, reason="RS1_DATA: a folder with copies of Templu Mare and Basilica")
@pytest.mark.parametrize("name", ["TempluMare_v13.em.json", "Basilica.em.json"])
def test_the_round_trip_on_the_copies_of_the_datasets(name, tmp_path):
    src = Path(RS1_DATA) / name
    if not src.exists():
        pytest.skip(f"{src} missing")
    assert "OneDrive" not in str(src.resolve())
    raw = json.loads(src.read_text())
    before = set()
    res_before = set()
    for gr in raw["graphs"].values():
        for n in gr["nodes"]:
            d = n.get("data") or {}
            if n["node_type"] in ("representation_model", "RepresentationModelNodeGroup"):
                before |= {d[k] for k in ("url", "tileset_path") if d.get(k)}
            if n["node_type"] in ("resource", "resource_file") and d.get("url"):
                res_before.add(d["url"])
    g1, _ = import_emjson(str(src))
    out = tmp_path / name
    export_emjson(g1, str(out))
    d1 = json.loads(out.read_text())
    after = set()
    for gr in d1["graphs"].values():
        for n in gr["nodes"]:
            d = n.get("data") or {}
            if n["node_type"] in ("representation_model", "RepresentationModelNodeGroup"):
                assert not d.get("url") and not d.get("tileset_path")
            if n["node_type"] in ("resource", "resource_file") and d.get("url"):
                after.add(d["url"])
    assert before <= after and res_before <= after
    g2, _ = import_emjson(str(out))
    assert len(g2.nodes) == len(g1.nodes) and len(g2.edges) == len(g1.edges)


# ── B · the master proposed, confirmed, absent ─────────────────────────────

def _family():
    """An RM whose resource is a very dense mesh without colour, with a
    textured lod0 and a lod1, and a tileset alternative."""
    g = Graph("g")
    _rm(g, "rm", "Podio")
    vhr = add_resource(g, name="Podio VHR", kind="3d_model", tier="master",
                       files=[{"path": "podio_vhr.ply"}], primitives={"faces": 40_000_000})
    vhr.data["master_kind"] = "very_high_resolution"
    g.add_edge("l", "rm", vhr.node_id, "has_linked_resource")
    l0 = add_version(g, vhr.node_id, level="LOD0",
                     files=[{"path": "podio.obj"}, {"path": "podio.mtl"}, {"path": "podio_T.png"}],
                     packaging="file_set", primitives={"faces": 6_000_000})
    l1 = add_version(g, l0["version_id"], level="LOD1", files=[{"path": "podio_l1.glb"}],
                     primitives={"faces": 1_500_000}, use=["web"])
    ts = add_resource(g, name="Podio tileset", kind="3d_model", tier="master", packaging="archive",
                      files=[{"path": "podio.3tz"}])
    g.add_edge("l2", "rm", ts.node_id, "has_linked_resource")
    return g, vhr.node_id, l0["version_id"], l1["version_id"], ts.node_id


def test_the_master_proposed_is_the_most_resolved_with_colour():
    g, vhr, l0, l1, ts = _family()
    fam = family_of(g, "rm")
    m = fam["master"]
    assert m["state"] == "proposed" and m["id"] == l0 and m["color_verified"]
    assert m["density"]["within_cap"] is True
    classes = {r["id"]: r["class"] for r in fam["versions"]}
    assert classes[ts] == "alternative"            # a tileset is never a master
    assert fam["alternatives"][0]["id"] == ts
    assert vhr in fam["print_candidates"]           # without colour, denser: for print
    assert {r["id"] for r in fam["distributions"]} >= {l1}


def test_confirm_and_mark_as_print():
    g, vhr, l0, l1, ts = _family()
    with pytest.raises(ValueError):
        confirm_master(g, ts)                       # not editable
    with pytest.raises(ValueError):
        confirm_master(g, vhr)                      # no colour
    out = confirm_master(g, l0, by="0000-0002-1825-0097", at="2026-12-04T10:00:00Z")
    assert out["after"]["tier"] == "master" and out["after"]["master_kind"] == "complete"
    fam = family_of(g, "rm")
    assert fam["master"]["state"] == "confirmed" and fam["master"]["id"] == l0
    p = mark_as_print(g, vhr)
    d = g.find_node_by_id(vhr).data
    assert p["after"]["tier"] == "distribution" and "print" in d["use"]
    assert "master_kind" not in d
    assert vhr not in family_of(g, "rm")["print_candidates"]
    with pytest.raises(ValueError):
        mark_as_print(g, ts)


def test_no_master_is_a_legitimate_state():
    g = Graph("g")
    _rm(g, "rm", "Survey_2015_egm2008", is_tileset=True)
    ts = add_resource(g, name="Survey_2015_egm2008", kind="3d_model", packaging="archive",
                      files=[{"path": "S.3tz"}])
    g.add_edge("l", "rm", ts.node_id, "has_linked_resource")
    m = family_of(g, "rm")["master"]
    assert m["state"] == "absent" and m["id"] is None
    assert m["note"] == "master not available: the head of the family is Survey_2015_egm2008"


def test_a_container_lists_its_tiles_with_their_levels():
    g, vhr, l0, l1, ts = _family()
    g.add_node(RepresentationModelNodeGroup("c", name="Survey2015"))
    g.add_edge("m", "rm", "c", "is_in_representation_model_group")
    fam = family_of(g, "c")
    assert fam["kind"] == "container" and fam["master"]["state"] == "absent"
    tile = fam["tiles"][0]
    assert tile["id"] == "rm" and tile["master_state"] == "proposed"
    assert "lod0" in tile["levels"] and "lod1" in tile["levels"]
