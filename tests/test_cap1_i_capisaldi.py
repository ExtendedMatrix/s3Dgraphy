"""MICRO-CAP1 (E.D., 27 Dec 2026) — the control points of a Metashape project
are KEPT: a resource beside the other assets, with the CRS of the project, the
marker's label as the name of the point, and a version when the network changes.

The project is the fake one of ``test_metashape_project`` (five cameras of San
Pietro) with the markers written here."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET

import pytest

from s3dgraphy import api
from s3dgraphy.graph import Graph
from s3dgraphy.importer.metashape_project import (metashape_to_dtc,
                                                  read_metashape_project)
from s3dgraphy.nodes.georeferencing_node import GCPSetNode
from s3dgraphy.resources.files import revisions_of

from tests.test_metashape_project import build

AT = "2026-12-27T12:00:00Z"
#: (label, coordinates or None, enabled)
NETWORK = [("CH1", (834918.1, 4623949.1, 605.7), True),
           ("CH2", (834930.0, 4623960.0, 606.0), True),
           ("CH3", (834905.0, 4623940.0, 604.0), True),
           ("CH4", (834999.0, 4623999.0, 600.0), False),
           ("target 7", None, True)]
LOCAL = 'LOCAL_CS["Local Coordinates (m)",LOCAL_DATUM["Local Datum",0],UNIT["metre",1]]'
NO_CODE = 'PROJCS["Grid of the site",GEOGCS["WGS 84",DATUM["World Geodetic System 1984"]]]'


def _project(tmp_path, network=NETWORK, reference=...):
    def chunk(root):
        holder = root.find("markers")
        for m in list(holder):
            holder.remove(m)
        for i, (label, xyz, enabled) in enumerate(network):
            m = ET.SubElement(holder, "marker", id=str(i), **({"label": label} if label else {}))
            ref = dict(zip("xyz", map(str, xyz))) if xyz else {}
            ET.SubElement(m, "reference", enabled=str(enabled).lower(), **ref)
        if reference is None:
            root.remove(root.find("reference"))
        elif reference is not ...:
            root.find("reference").text = reference

    def frame(root):
        holder = root.find("markers")
        for m in list(holder):
            holder.remove(m)
        for i in range(len(network)):
            m = ET.SubElement(holder, "marker", marker_id=str(i))
            for cam in ("2", "3"):
                ET.SubElement(m, "location", camera_id=cam, pinned="true",
                              x=str(1000.0 + i), y=str(800.0 + i))
    return read_metashape_project(str(build(tmp_path, chunk=chunk, frame=frame)))


def _write(project, graph=None):
    graph = graph or Graph("g")
    out = metashape_to_dtc(project, graph, at=AT)
    return graph, out, out["control_points"]


def _targets(graph, source, edge_type):
    return [e.edge_target for e in graph.edges
            if e.edge_source == source and e.edge_type == edge_type]


def test_the_network_is_one_resource_with_every_label_and_the_crs(tmp_path):
    graph, out, cp = _write(_project(tmp_path))
    assert (cp["points"], cp["enabled"], cp["crs"]) == (4, 3, "EPSG:7791")
    res = graph.find_node_by_id(cp["resource"])
    assert res.node_type == "resource" and res.data["dtc_kind"] == "points"
    assert res.data["frame"] == {"crs": "EPSG:7791", "shift": [0.0, 0.0, 0.0]}
    assert res.data["primitives"] == {"points": 4} and res.url == ""
    assert res.data["content_digest"].startswith("sha256:") and not res.data.get("checksum")

    gcp = graph.find_node_by_id(cp["gcp_set"])
    assert api.surveys_of(graph, gcp.node_id) == [res.node_id]
    points = {p["id"]: p for p in gcp.data["points"]}
    assert list(points) == ["CH1", "CH2", "CH3", "CH4"]
    assert points["CH1"]["world"] == [834918.1, 4623949.1, 605.7]
    assert points["CH1"]["observations"][0] == {"image": "DJI_0170", "pixel": [1000.0, 800.0]}
    # not enabled: kept, and said
    assert [i for i, p in points.items() if p.get("excluded")] == ["CH4"]
    # a marker with no coordinates is named, not given any
    assert "Without coordinates in the project: target 7" in gcp.description
    assert gcp.data["crs"] == "EPSG:7791"

    # the placement rests on the same set, one for the two models
    assert {p["mode"] for p in out["placements"]} == {"absolute"}
    assert {p["gcp_set"] for p in out["placements"]} == {gcp.node_id}
    for p in out["placements"]:
        assert _targets(graph, p["transform"], "has_gcp_set") == [gcp.node_id]


def test_the_resource_is_born_from_an_act_of_import(tmp_path):
    graph, _out, cp = _write(_project(tmp_path))
    acts = [graph.find_node_by_id(e.edge_source) for e in graph.edges
            if e.edge_type == "dtc_had_output" and e.edge_target == cp["resource"]]
    assert [a.data["dtc_kind"] for a in acts] == ["local_import"]
    assert acts[0].data["created_at"] == AT
    assert acts[0].data["software"][0]["name"] == "Agisoft Metashape"


@pytest.mark.parametrize("enabled, mode", [(3, "absolute"), (2, "local")])
def test_a_disabled_marker_never_counts_for_the_verdict(tmp_path, enabled, mode):
    network = [(label, xyz, i < enabled) for i, (label, xyz, _e) in enumerate(NETWORK[:4])]
    graph, out, cp = _write(_project(tmp_path, network))
    assert {p["mode"] for p in out["placements"]} == {mode}
    assert cp["points"] == 4                    # kept all the same
    if mode == "local":
        assert not [e for e in graph.edges if e.edge_type == "has_gcp_set"]


def test_an_excluded_point_is_not_solved_on_nor_given_to_the_engine():
    seen = [{"image": "a.jpg", "pixel": [1, 2]}]
    gcp = GCPSetNode("g", crs="EPSG:7791", points=[
        {"id": str(i), "world": [i, i, 0], "observations": seen, "excluded": i == 2}
        for i in range(3)])
    assert gcp.solvable is False
    assert len(gcp.gcp_list().splitlines()) == 3        # the CRS and two points


def test_the_system_is_said_as_the_project_says_it(tmp_path):
    for i, (reference, crs, words) in enumerate((
            (None, None, "NOT DECLARED"),
            (LOCAL, None, "a local system of the project"),
            (NO_CODE, "Grid of the site", "with no EPSG code"))):
        folder = tmp_path / str(i)
        folder.mkdir()
        graph, out, cp = _write(_project(folder, reference=reference))
        gcp, res = (graph.find_node_by_id(cp[k]) for k in ("gcp_set", "resource"))
        assert cp["crs"] == crs and gcp.data["crs"] == crs
        assert words in gcp.description and words in res.data["description"]
        if reference == NO_CODE:
            assert res.data["frame"]["note"] == NO_CODE
        else:
            assert "frame" not in res.data
        if reference is None:
            assert any("written as not declared" in w for w in out["warnings"])


def test_no_marker_or_none_with_coordinates_writes_nothing(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    graph, out, cp = _write(_project(tmp_path / "a", []))
    assert cp is None and not [r for r in out["resources"] if r["type"] == "markers"]
    assert not [n for n in graph.nodes if (n.data or {}).get("dtc_kind") == "points"]
    _graph, out, cp = _write(_project(tmp_path / "b", [("target 1", None, True)]))
    assert cp is None and any("control nothing" in w for w in out["warnings"])


def test_the_same_label_twice_is_kept_and_said(tmp_path):
    network = NETWORK[:3] + [("CH1", (1.0, 2.0, 3.0), False), (None, (4.0, 5.0, 6.0), False)]
    graph, out, cp = _write(_project(tmp_path, network))
    ids = [p["id"] for p in graph.find_node_by_id(cp["gcp_set"]).data["points"]]
    assert ids == ["CH1", "CH2", "CH3", "CH1", "4"]     # no label: Metashape's id
    assert any("«CH1» (Metashape ids 0, 3)" in w for w in out["warnings"])


def test_a_network_that_changed_is_a_new_version_and_the_old_stays(tmp_path):
    graph, out, old = _write(_project(tmp_path))
    before = json.dumps(graph.find_node_by_id(old["gcp_set"]).data, sort_keys=True)
    size = (len(graph.nodes), len(graph.edges))
    _write(_project(tmp_path), graph)                   # read again: nothing
    assert (len(graph.nodes), len(graph.edges)) == size

    moved = [(l, tuple(c + 0.03 for c in xyz) if xyz else None, e) for l, xyz, e in NETWORK]
    _graph, again, new = _write(_project(tmp_path, moved), graph)
    assert new["resource"] != old["resource"] and new["gcp_set"] != old["gcp_set"]
    assert new["revision_of"] == old["resource"]
    assert _targets(graph, new["resource"], "dtc_derived_from") == [old["resource"]]
    assert revisions_of(graph, new["resource"]) == [old["resource"], new["resource"]]
    assert json.dumps(graph.find_node_by_id(old["gcp_set"]).data, sort_keys=True) == before
    # the placement did not move: it goes on resting on the points it was solved on
    for p in again["placements"]:
        assert _targets(graph, p["transform"], "has_gcp_set") == [old["gcp_set"]]
    # back to the first network: it is the first resource, no loop
    size = (len(graph.nodes), len(graph.edges))
    _write(_project(tmp_path), graph)
    assert (len(graph.nodes), len(graph.edges)) == size


def test_a_set_written_before_gains_the_resource_and_is_not_doubled(tmp_path):
    import uuid
    from s3dgraphy.importer.metashape_project import asset_locator
    project = _project(tmp_path)
    fresh, _out, cp = _write(project)
    enabled = [dict(p) for p in fresh.find_node_by_id(cp["gcp_set"]).data["points"]
               if not p.get("excluded")]
    chunk = project.chunk()
    old_id = "gcp:" + str(uuid.uuid5(uuid.NAMESPACE_URL,
                                     asset_locator(project, chunk, "markers", chunk.id)))
    graph = Graph("g")
    graph.add_node(GCPSetNode(old_id, name="Markers", points=enabled, crs="EPSG:7791"))
    _g, out, cp = _write(project, graph)
    assert [n.node_id for n in graph.nodes if n.node_type == "gcp_set"] == [old_id]
    assert cp["gcp_set"] == old_id and api.surveys_of(graph, old_id) == [cp["resource"]]
    assert len(graph.find_node_by_id(old_id).data["points"]) == 4


def test_the_network_travels_in_the_emjson(tmp_path):
    graph, _out, cp = _write(_project(tmp_path))
    doc = json.loads(json.dumps(api.graph_to_emjson(graph)))
    back, _warnings = api.load_emjson(doc)
    for key in ("resource", "gcp_set"):
        a, b = graph.find_node_by_id(cp[key]), back.find_node_by_id(cp[key])
        assert a.data == b.data
    assert api.surveys_of(back, cp["gcp_set"]) == [cp["resource"]]
    # read again on the graph that came back: nothing is added
    size = (len(back.nodes), len(back.edges))
    _write(_project(tmp_path), back)
    assert (len(back.nodes), len(back.edges)) == size


def test_no_private_path_of_the_network_reaches_the_rdf(tmp_path):
    graph, _out, cp = _write(_project(tmp_path))
    ttl = api.emjson_to_ttl(api.graph_to_emjson(graph))
    assert cp["resource"] in ttl and "psx://" not in ttl and str(tmp_path) not in ttl
    assert "EPSG:7791" in ttl                   # the system, in the set's words
