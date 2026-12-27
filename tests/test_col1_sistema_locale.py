"""MICRO-COL1 — when a model may enter the Space: the local system (E.D., 26
Dec 2026 23:05, confirmed 27 Dec 2026 00:12).

1. one judge, :func:`s3dgraphy.photogrammetry.space_admission`: georeferenced
   study → four components measured; not georeferenced → scale and levelling
   measured, orientation and position measured or DECLARED arbitrary; a local
   placement read in a study georeferenced since is signalled, not hidden;
2. :func:`promote_model_to_rm` asks the judge; ``is_placed`` / ``is_metric``
   keep their meaning (an RM in a local system is not «placed»);
3. an RM with no registration transform is not judged (``unsaid``) — proved
   on copies of the real files (Templu Mare v17, the Basilica);
4. the same placement written twice gives the same RM, the same transform,
   and the history intact;
5. the cases shared with EMStudio and StratiGraph Server.
"""

from __future__ import annotations

import json
import pathlib
import shutil
import sys

import pytest

from s3dgraphy import api
from s3dgraphy.contract.connector import (ConnectorDescriptor, apply_delta_to_graph,
                                         current_versions)
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.nodes.georeferencing_node import RegistrationTransformNode
from s3dgraphy.photogrammetry import (is_metric, is_placed, promote_model_to_rm,
                                      rm_id_for, space_admission)

FIX = pathlib.Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(FIX))
import make_space_admission_parity as parity  # noqa: E402

PARITY = json.loads((FIX / "space-admission-parity.json").read_text())
AUTHOR = "0000-0002-1825-0097"
LOCAL = {"scale_origin": "prior", "levelling_origin": "prior",
         "orientation_origin": "arbitrary", "position_origin": "arbitrary"}
FOUR = {f"{c}_origin": "prior" for c in RegistrationTransformNode.COMPONENTS}


def _room(study: str):
    """A room with a campaign document holding one glb, no RM yet."""
    geo = parity.GEO[study]
    doc = {"header": {"format": "em.json", "version": "1.0"},
           "graphs": {"g": {"graph_id": "g", "name": "g", "nodes": [
               {"id": "geo_g", "node_type": "geo_position", "name": "geo", "data": dict(geo)},
               {"id": "US42", "node_type": "US", "name": "US42", "data": {}},
               {"id": "doc", "node_type": "document", "name": "Serie US 42",
                "data": {"acquired": "2026-12-23", "absolute_time_start": "2026-12-23"}},
               {"id": "glb", "node_type": "resource", "name": "US 42 · model",
                "data": {"url": "us42.glb", "url_type": "3d_model",
                         "resource_type": "3d_model"}}],
               "edges": [{"id": "e1", "source": "doc", "target": "glb",
                          "edge_type": "has_linked_resource"},
                         {"id": "e2", "source": "US42", "target": "doc",
                          "edge_type": "has_documentation"}]}}}
    graph, _ = parse_emjson(doc)
    return graph


def _writer(name="emstudio"):
    return ConnectorDescriptor(name=name, description=name, service="app",
                               host="app-side", transport=["direct"],
                               capabilities=["read-graph", "write-graph"],
                               versions=current_versions(), provenance="derivation")


def _t(tid="t", scale=0.5, **origins):
    return RegistrationTransformNode(tid, scale=scale, translation=[1.0, 2.0, 0.0],
                                     **origins)


# ── 1 · the one judge ────────────────────────────────────────────────────────

def test_a_local_frame_is_admitted_only_where_the_study_is_not_georeferenced():
    local = space_admission(_room("local"), transform=_t(**LOCAL))
    assert local["verdict"] == "admitted" and local["placement"] == "local"
    assert local["system"] == "local" and "local system" in local["message"]
    geo = space_admission(_room("georeferenced"), transform=_t(**LOCAL))
    assert geo["verdict"] == "refused" and geo["system"] == "georeferenced"
    assert [m["component"] for m in geo["missing"]] == ["orientation", "position"]
    assert "EPSG:32633" in geo["message"]


def test_undeclared_is_not_arbitrary():
    res = space_admission(_room("local"),
                          transform=_t(scale_origin="prior", levelling_origin="prior",
                                       orientation_origin="arbitrary"))
    assert res["verdict"] == "refused"
    assert res["missing"] == [{"component": "position", "origin": None,
                               "why": res["missing"][0]["why"]}]
    assert "not declared" in res["message"]


@pytest.mark.parametrize("over", [{"scale_origin": "arbitrary"}, {"scale_origin": None},
                                  {"levelling_origin": "arbitrary"},
                                  {"levelling_origin": None}])
def test_scale_and_levelling_must_be_measured_even_locally(over):
    origins = {**LOCAL, **over}
    res = space_admission(_room("local"), transform=_t(**origins))
    assert res["verdict"] == "refused"
    assert [m["component"] for m in res["missing"]] == [list(over)[0].split("_")[0]]


def test_a_study_georeferenced_since_signals_its_local_placements():
    """Read in force, a local placement in a georeferenced study is shown and
    signalled; a NEW one is refused there."""
    g = _room("georeferenced")
    t = _t("t.local", **LOCAL)
    g.add_node(t)
    g.add_edge("e_t", "glb", "t.local", "has_registration_transform")
    res = space_admission(g, "glb")
    assert res["verdict"] == "admitted" and res["placement"] == "local"
    assert [s["code"] for s in res["signals"]] == ["local_in_georeferenced_study"]
    assert res["signals"][0]["components"] == ["orientation", "position"]
    assert "signalled" in res["message"]


# ── 2 · the promotion asks the judge; placed keeps its meaning ───────────────

def test_promote_admits_a_local_system_and_does_not_call_it_placed():
    g = _room("local")
    run = promote_model_to_rm(g, document_id="doc", transform=_t(**LOCAL),
                              author=AUTHOR, at="2026-12-27T09:00:00Z")
    assert run.ok, run.message
    assert run.placed is False and run.admission["placement"] == "local"
    assert run.rm_id == rm_id_for("glb") and "local system" in run.message
    rm = next(n for n in run.delta.nodes if n["id"] == run.rm_id)
    assert rm["description"] == "photogrammetric model in a local system"
    out = apply_delta_to_graph(g, _writer(), "write-graph", run.delta)
    assert out.ok, out
    assert not is_placed(g, "glb") and is_metric(g, "glb")
    assert space_admission(g, run.rm_id)["placement"] == "local"
    # the api door says the same
    d = api.promote_model_to_rm(_room("local"), document_id="doc",
                                transform=_t(**LOCAL), author=AUTHOR)
    assert d["ok"] and d["placed"] is False and d["admission"]["verdict"] == "admitted"


def test_promote_refuses_naming_the_components_and_the_system():
    run = promote_model_to_rm(_room("georeferenced"), document_id="doc",
                              transform=_t(**LOCAL), author=AUTHOR)
    assert not run.ok
    assert "orientation arbitrary" in run.message and "position arbitrary" in run.message
    assert "georeferenced study (EPSG:32633)" in run.message
    assert run.admission["verdict"] == "refused"
    run = promote_model_to_rm(_room("local"), document_id="doc",
                              transform=_t(levelling_origin="prior",
                                           orientation_origin="arbitrary",
                                           position_origin="arbitrary"),
                              author=AUTHOR)
    assert not run.ok and "scale not declared" in run.message
    assert "local system" in run.message


def test_four_measured_are_placed_in_both_systems():
    for study in ("local", "georeferenced"):
        run = promote_model_to_rm(_room(study), document_id="doc",
                                  transform=_t(**FOUR), author=AUTHOR)
        assert run.ok and run.placed is True
        rm = next(n for n in run.delta.nodes if n["id"] == run.rm_id)
        assert rm["description"] == "placed photogrammetric model"


def test_placed_again_without_the_scale_leaves_the_view_not_the_graph():
    """Re-placing does not inherit (25 Dec): a later placement with no scale is
    refused on reading; the RM and its links stay."""
    g = _room("local")
    run = promote_model_to_rm(g, document_id="doc", transform=_t(**FOUR),
                              author=AUTHOR, at="2026-12-20T09:00:00Z")
    apply_delta_to_graph(g, _writer(), "write-graph", run.delta,
                         at="2026-12-20T09:00:00Z")
    assert space_admission(g, run.rm_id)["verdict"] == "admitted"
    t2 = _t("t.again", scale=0.7, levelling_origin="prior",
            orientation_origin="prior", position_origin="prior")
    t2.data["created_at"] = "2026-12-27T09:00:00Z"
    g.add_node(t2)
    g.add_edge("e_again", "glb", "t.again", "has_registration_transform")
    res = space_admission(g, run.rm_id)
    assert res["verdict"] == "refused" and res["transform_id"] == "t.again"
    assert res["missing"][0]["component"] == "scale"
    links = {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges}
    assert ("doc", "has_representation_model", run.rm_id) in links
    assert (run.rm_id, "has_linked_resource", "glb") in links
    # MICRO-COL3: the unit stays on the document (visible in the model)
    assert ("US42", "has_documentation", "doc") in links
    assert ("US42", "has_representation_model", run.rm_id) not in links


# ── 3 · an RM with no registration is not judged: the real files ─────────────

REAL = [pathlib.Path.home() / "Library/CloudStorage/OneDrive-CNR/Dottorato Bucarest/"
        "14_EM_1.6_lavoro/TempluMare_v2_for_3DR_2026-10-06/EM/TempluMare_v17.em.json",
        pathlib.Path.home() / "Library/CloudStorage/OneDrive-CNR/0_RACCOLTA_CNR/"
        "Basilica Iuilia General/06_EM/Basilica.em.json"]


@pytest.mark.parametrize("path", REAL, ids=["templu_mare_v17", "basilica"])
def test_the_rms_placed_in_blender_are_unsaid(path, tmp_path):
    if not path.exists():
        pytest.skip(f"{path} absent")
    copy = tmp_path / path.name                      # a copy: the real file is read only
    shutil.copy(path, copy)
    g, _ = api.load_emjson_file(str(copy))
    rms = [n.node_id for n in g.nodes if n.node_type == "representation_model"]
    assert rms
    verdicts = {space_admission(g, rm)["verdict"] for rm in rms}
    assert verdicts == {"unsaid"}
    # both studies are georeferenced: judged by the four-components rule they
    # would all vanish — which is why no transform means «not said»
    assert api.georeference_state(g) == "declared"


def test_no_registration_but_a_hand_matrix_is_unsaid_too():
    g = _room("georeferenced")
    g.find_node_by_id("glb").data["transform"] = {"location": [1, 2, 3]}
    assert space_admission(g, "glb")["verdict"] == "unsaid"


# ── 4 · the same placement written twice ─────────────────────────────────────

def test_the_same_placement_from_emstudio_and_from_the_node_is_one():
    g = _room("local")
    # an older placement of the same model, provenance
    old = _t("t.old", scale=0.3, **LOCAL)
    old.data["created_at"] = "2026-12-01T09:00:00Z"
    g.add_node(old)
    g.add_edge("e_old", "glb", "t.old", "has_registration_transform")
    first = promote_model_to_rm(g, document_id="doc", transform=_t(**LOCAL),
                                author=AUTHOR, at="2026-12-27T09:00:00Z")
    a = apply_delta_to_graph(g, _writer("emstudio"), "write-graph", first.delta,
                             at="2026-12-27T09:00:00Z")
    second = promote_model_to_rm(g, document_id="doc", transform=_t(**LOCAL),
                                 author=AUTHOR, at="2026-12-27T09:05:00Z")
    b = apply_delta_to_graph(g, _writer("stratigraph-node"), "write-graph",
                             second.delta, at="2026-12-27T09:05:00Z")
    assert a.ok and b.ok
    assert first.rm_id == second.rm_id == rm_id_for("glb")
    assert first.transform_id == second.transform_id
    assert b.data["applied"]["nodes"] == 0
    assert set(b.data["unchanged"]) >= {first.transform_id}
    rms = [n for n in g.nodes if n.node_type == "representation_model"]
    assert len(rms) == 1
    on = [e.edge_target for e in g.edges
          if e.edge_type == "has_registration_transform" and e.edge_source == "glb"]
    assert sorted(on) == sorted(["t.old", first.transform_id])
    t = g.find_node_by_id(first.transform_id)
    assert (t.data.get("created_at") or getattr(t, "created_at", None) or "").startswith("2026-12-27T09:00")


def test_same_numbers_other_origins_is_another_statement():
    g = _room("local")
    one = promote_model_to_rm(g, document_id="doc", transform=_t(**LOCAL), author=AUTHOR)
    two = promote_model_to_rm(g, document_id="doc", transform=_t(**FOUR), author=AUTHOR)
    assert one.transform_id != two.transform_id and one.rm_id == two.rm_id


# ── 5 · the shared cases ─────────────────────────────────────────────────────

def test_the_parity_file_is_what_its_script_writes():
    assert PARITY == json.loads(json.dumps(parity.build(), ensure_ascii=False))


@pytest.mark.parametrize("row", PARITY["cases"], ids=[r["name"] for r in PARITY["cases"]])
def test_every_shared_case(row):
    assert parity.answer(row["graph"], row["ask"]) == row["expect"]


def test_the_shared_cases_cover_what_the_micro_names():
    names = " ".join(r["name"] for r in PARITY["cases"])
    for what in ("georeferenced", "local", "placed again without the scale",
                 "no registration transform", "signalled", "not declared"):
        assert what in names, what
    verdicts = {r["expect"]["verdict"] for r in PARITY["cases"]}
    assert verdicts == {"admitted", "refused", "unsaid"}
