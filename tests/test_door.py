"""MICRO-E-PORTA-VERSIONI-COLORI p.1 · «Porta dentro…»: one door, a document always dated."""
import pytest

from s3dgraphy.door import bring_in, kind_of, tropy_plan
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.representation_node import RepresentationModelNode
from s3dgraphy.resources.files import add_resource
from s3dgraphy.resources.graph_compose import tileset_master


def _g():
    g = Graph("t")
    g.add_node(EpochNode("e2015", name="2015", start_time=2015, end_time=2015))
    g.add_node(EpochNode("e2", name="II A.D.", start_time=100, end_time=200))
    g.add_node(DocumentNode("D1", name="D.01"))
    # a tileset that is an RM without a document (Survey_2015_egm2008 in v10)
    add_resource(g, resource_id="ts", name="Survey_2015_egm2008", files=[{"path": "../RB/cesium/Survey_2015_egm2008.3tz"}])
    g.add_node(RepresentationModelNode("rmts", name="Survey_2015_egm2008"))
    g.add_edge("rmts~ts", "rmts", "ts", "has_linked_resource")
    g.add_edge("e~rmts", "e2015", "rmts", "has_representation_model")
    return g


def test_kinds():
    assert kind_of("a/b/x.3tz") == "tileset" and kind_of("t/tileset.json") == "tileset"
    assert kind_of("x.OBJ") == "model" and kind_of("x.dxf") == "dxf" and kind_of("x.shp") == "vector"
    assert kind_of("x.jpg") == "image" and kind_of("x.jpg", georeferenced=True) == "raster"
    assert kind_of("s.em.json") == "graph" and kind_of("p.tpy") == "tropy"


def test_the_date_is_always_asked():
    with pytest.raises(ValueError, match="Quando"):
        bring_in(_g(), [{"path": "x.obj"}], title="x")


def test_a_tileset_already_there_is_published_not_duplicated_and_its_source_declared():
    g = _g()
    n0 = len([n for n in g.nodes if n.node_type == "representation_model"])
    out = bring_in(g, [{"path": "../RB/cesium/Survey_2015_egm2008.3tz"},
                       {"path": "../RB/2015_nuovo_obj_epsgcorretto/T.obj", "role": "source"}],
                   title="Rilievo 2015 (EPSG corretto)", date="2015", epoch_id="e2015")
    assert out["document_born"] and out["document_name"] == "D.02"
    doc = g.find_node_by_id(out["document_id"])
    assert doc.description == "Rilievo 2015 (EPSG corretto)" and doc.data["absolute_time_start"] == "2015"
    assert len([n for n in g.nodes if n.node_type == "representation_model"]) == n0
    ts = out["items"][0]
    assert ts["reused"] and ts["model_id"] == "rmts"
    assert any(e.edge_source == out["document_id"] and e.edge_target == "rmts" and e.edge_type == "has_representation_model" for e in g.edges)
    assert tileset_master(g, "ts")["declared"]
    # the document gets no epoch from the door
    assert not any(e.edge_source == out["document_id"] and e.edge_type in ("has_first_epoch", "survive_in_epoch") for e in g.edges)


def test_the_epoch_it_represents_goes_to_the_model_never_to_the_document_date():
    g = _g()
    out = bring_in(g, [{"path": "rec/temple.glb"}], title="Ricostruzione", date="2026-03-01", epoch_id="e2")
    mid = out["items"][0]["model_id"]
    assert any(e.edge_source == "e2" and e.edge_target == mid and e.edge_type == "has_representation_model" for e in g.edges)
    assert g.find_node_by_id(out["document_id"]).data["absolute_time_start"] == "2026-03-01"


def test_an_existing_document_confirms_its_date_and_rmdoc_role():
    g = _g()
    g.find_node_by_id("D1").data["absolute_time_start"] = "2014"
    out = bring_in(g, [{"path": "x.obj", "role": "rmdoc"}], document_id="D1", date="2015")
    assert not out["document_born"] and g.find_node_by_id("D1").data["absolute_time_start"] == "2015"
    assert out["warnings"] and "2014" in out["warnings"][0]
    mid = out["items"][0]["model_id"]
    assert g.find_node_by_id(mid).node_type == "representation_model_doc"


def test_tropy_plan_marks_rows_without_date_and_merges():
    rows = tropy_plan([{"title": "D.01", "date": "2015", "photos": ["a.jpg"]}, {"title": "Scavo", "photos": []}], _g())
    assert rows[0]["merge_with"] == "D1" and not rows[0]["missing_date"]
    assert rows[1]["missing_date"] and rows[1]["merge_with"] is None


def test_a_dropped_tileset_passes_by_the_door_with_what_its_preview_read(tmp_path):
    """MICRO-F p.2 · the tileset dropped on the Viewer / the Space: its packaging,
    digest and size reach the resource (resident), a drop with no path is said
    «name only»; the epoch goes to the model, the date to the document."""
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.epoch_node import EpochNode
    from s3dgraphy import door
    g = Graph("g")
    g.add_node(EpochNode("ep", "II A.D.", start_time=100, end_time=200))
    z = tmp_path / "disco.zip"
    z.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
    r = door.bring_in(g, [{"path": str(z), "url": "disco.zip", "kind": "tileset", "checksum": "sha256:ab", "size_bytes": 22}],
                      title="Rilievo", date="2015", epoch_id="ep")
    it = r["items"][0]
    res = g.find_node_by_id(it["resource_id"])
    assert it["kind"] == "tileset" and it["role"] == "rm"
    assert res.data.get("packaging") == "archive" and res.data.get("residency") == "resident"
    rm = g.find_node_by_id(it["model_id"])
    # MICRO-RS1 · the address is on the resource, not on the RM; a tileset is
    # an alternative (a distribution one cannot edit), never a master
    assert rm.data["is_tileset"] and "tileset_path" not in rm.data and "url" not in rm.data
    assert res.data.get("url") == "disco.zip" and res.data.get("tier") == "distribution"
    assert any(e.edge_source == "ep" and e.edge_target == rm.node_id for e in g.edges)
    assert g.find_node_by_id(r["document_id"]).data["absolute_time_start"] == "2015"
    r2 = door.bring_in(g, [{"path": "T/tileset.json", "kind": "tileset", "packaging": "directory", "name_only": True}],
                       title="T", date="2016")
    res2 = g.find_node_by_id(r2["items"][0]["resource_id"])
    assert res2.data.get("packaging") == "directory" and "name only" in res2.data.get("locator_note", "")


# MICRO-COR06 · a DosCo folder through the same door (the «Resources» window absorbed)

def test_dosco_plan_one_row_per_file_the_files_of_one_id_one_document():
    from s3dgraphy.door import dosco_plan
    shelf = [
        {"resource_id": "r-b", "key_id": "D.12", "filename": "D.12_b.jpg", "rel_path": "D.12_b.jpg"},
        {"resource_id": "r-a", "key_id": "D.12", "filename": "D.12_a.jpg", "rel_path": "D.12_a.jpg"},
        {"resource_id": "r-m", "key_id": "D.20", "filename": "D.20.obj", "rel_path": "sub/D.20.obj"},
        {"resource_id": "", "key_id": "D.30", "filename": "D.30.pdf", "rel_path": "D.30.pdf"},
    ]
    rows = dosco_plan(shelf, _g())
    assert [(r["key_id"], r["filename"], r["first"]) for r in rows] == [
        ("D.12", "D.12_b.jpg", True), ("D.12", "D.12_a.jpg", False), ("D.20", "D.20.obj", True)]
    assert rows[2]["kind"] == "model" and rows[2]["roles"] == ["rm", "rmdoc"] and rows[0]["roles"] == []


def test_bring_in_dosco_adopts_the_id_writes_date_and_licence(tmp_path):
    from s3dgraphy.door import bring_in_dosco
    g = _g()
    got = bring_in_dosco(g, [
        {"path": str(tmp_path / "D.12_a.jpg"), "url": "DosCo/D.12_a.jpg", "key_id": "D.12", "resource_id": "fs-uuid-12",
         "date": "2019-05-03", "license": "CC-BY-4.0"},
        {"path": str(tmp_path / "D.12_b.jpg"), "url": "DosCo/D.12_b.jpg", "key_id": "D.12", "resource_id": "fs-uuid-12b",
         "date": "2019-05-03", "license": "CC-BY-4.0"},
    ])
    [d] = got["documents"]
    assert d["document_id"] == "fs-uuid-12" and d["born"] and d["document_name"] == "D.12" and len(d["items"]) == 2
    doc = g.find_node_by_id("fs-uuid-12")
    assert doc.node_type == "document" and doc.data["absolute_time_start"] == "2019-05-03"
    lic = [e.edge_target for e in g.edges if e.edge_source == "fs-uuid-12" and e.edge_type == "has_license"]
    assert lic and g.find_node_by_id(lic[0]).data.get("license_type") == "CC-BY-4.0"
    files = [e.edge_target for e in g.edges if e.edge_source == "fs-uuid-12" and e.edge_type == "has_linked_resource"]
    assert len(files) == 2


def test_bring_in_dosco_refuses_a_row_without_date_and_writes_nothing():
    from s3dgraphy.door import bring_in_dosco
    g = _g()
    n0, e0 = len(g.nodes), len(g.edges)
    with pytest.raises(ValueError, match="D.40"):
        bring_in_dosco(g, [{"path": "a.jpg", "key_id": "D.41", "resource_id": "x1", "date": "2020"},
                           {"path": "b.jpg", "key_id": "D.40", "resource_id": "x2", "date": " "}])
    assert (len(g.nodes), len(g.edges)) == (n0, e0)


def test_bring_in_dosco_into_the_document_of_the_same_name():
    from s3dgraphy.door import bring_in_dosco
    g = _g()
    got = bring_in_dosco(g, [{"path": "D.01_x.jpg", "key_id": "D.01", "resource_id": "fs-1", "date": "2001"}])
    assert got["documents"][0]["document_id"] == "D1" and not got["documents"][0]["born"]
    assert g.find_node_by_id("fs-1") is None
