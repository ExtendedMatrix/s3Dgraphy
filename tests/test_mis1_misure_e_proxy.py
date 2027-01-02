"""MICRO-MIS1 (E.D., 26 Dec 2026) — «le misure sono dell'oggetto, il proxy le combina».

Point 1: the datamodel says it (nodes 1.6.94, connections 1.6.85, qualia
1.6.38, translations 1.45). The other points are below, one section each.
"""
import json
import pathlib

import pytest

CFG = pathlib.Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"


def _json(name):
    return json.loads((CFG / name).read_text(encoding="utf-8"))


def _quale(q, qid):
    for cat in q["qualia_categories"]:
        for sc in (cat.get("subcategories") or {}).values():
            for qq in sc.get("qualia", []):
                if qq.get("id") == qid:
                    return qq
    return None


# ── point 1 · the datamodel ──────────────────────────────────────────────────

def test_versions_moved():
    assert _json("s3Dgraphy_node_datamodel.json")["s3Dgraphy_data_model_version"] == "1.6.118"
    assert _json("s3Dgraphy_connections_datamodel.json")["s3Dgraphy_connections_model_version"] == "1.6.105"
    assert _json("em_qualia_types.json")["metadata"]["version"] == "1.6.43"
    assert _json("datamodel_translations.json")["version"] == "1.56"


def test_computation_parameter_declares_proxy_construction():
    q = _quale(_json("em_qualia_types.json"), "computation_parameter")
    fam = q["families"]
    assert set(fam) == {"interpolation", "burial_map", "proxy_construction"}
    keys = fam["proxy_construction"]["keys"]
    assert set(keys) == {"head_reading", "pivot", "view_side", "offset", "height", "thickness", "depth"}
    assert keys["pivot"]["values"] == ["bottom", "center", "top"]
    assert "proxy_construction" in q["description"]
    # the origins are those it had
    assert q["attributes"]["origin"] == "declared|remembered|calibrated|default"
    # no new quale: the measures are the ones there were
    for m in ("height", "thickness", "depth", "length"):
        assert _quale(_json("em_qualia_types.json"), m) is not None


def test_descriptions_say_what_a_proxy_combiner_combines():
    conn = _json("s3Dgraphy_connections_datamodel.json")["edge_types"]["extracted_from"]
    assert "PropertyNode" in conn["allowed_connections"]["target"]
    assert "proxy_measure_note" in conn and "NO CYCLE" in conn["proxy_measure_note"]
    nodes = _json("s3Dgraphy_node_datamodel.json")
    comb = nodes["paradata_nodes"]["ParadataNode"]["subtypes"]["CombinerNode"]["description"]
    assert "A COMBINER OF A PROXY" in comb
    assert "v1.6.93 (26 Dec 2026, MICRO-RIP5" in nodes["description"]  # cumulative
    tr = _json("datamodel_translations.json")["entries"]["CombinerNode"]["description"]
    assert tr["en"] == comb
    for lang in ("it", "el", "he", "es", "pl", "ro", "fr", "de"):
        assert "proxy_construction" in tr[lang] and "MICRO-MIS1" in tr[lang]


def test_library_reads_the_family_from_the_datamodel():
    from s3dgraphy.geometry.proxy_recipe import PROXY_FAMILY, proxy_parameter_keys
    assert PROXY_FAMILY == "proxy_construction"
    assert proxy_parameter_keys() == ("head_reading", "pivot", "view_side", "offset", "height", "thickness", "depth")


# ── helpers ──────────────────────────────────────────────────────────────────

import itertools
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "fixtures"))
import make_proxy_points_baseline as base  # noqa: E402

from s3dgraphy.geometry.proxy_points import proxy_from_points  # noqa: E402
from s3dgraphy.geometry import proxy_recipe as pr  # noqa: E402


def _ids(prefix="n"):
    c = itertools.count()
    return lambda: f"{prefix}{next(c)}"


def _graph_with_author():
    from s3dgraphy.nodes.author_node import AuthorNode
    g = base.base_graph()
    g.add_node(AuthorNode("ada", "Ada", "Rossi"))
    return g


def _out(g, nid, t):
    return [e.edge_target for e in g.edges if e.edge_source == nid and e.edge_type == t]


def _wall(g, **kw):
    case = base.CASES["wall_axis"]
    kw.setdefault("new_id", _ids())
    kw.setdefault("read_at", "2026-12-26T15:00:00Z")
    return proxy_from_points(g, "us1", case["points"], purpose=case["purpose"], **kw)


def _has_thickness(g, value, unit, kind="author"):
    from s3dgraphy.nodes.property_node import PropertyNode
    p = PropertyNode("th", "thickness", value=value, property_type="thickness", data={"unit": unit})
    g.add_node(p)
    g.add_edge("us1_hp_th", "us1", "th", "has_property")
    if kind == "author":
        g.add_edge("th_author", "th", "ada", "has_author")
    return p


# ── point 2 · measures and parameters ───────────────────────────────────────

BASELINE = json.loads((pathlib.Path(__file__).resolve().parent / "fixtures" / "proxy-points-dev245.json")
                      .read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(base.CASES))
def test_without_measures_nor_parameters_the_graph_is_dev245s(name):
    g, _res = base.run(proxy_from_points, base.CASES[name])
    now, was = base.snapshot(g), json.loads(json.dumps(BASELINE["cases"][name]))
    # since MICRO-PYA8 the area is a property node, no longer an attribute
    for n in was["nodes"]:
        area = n["attributes"].pop("area_m2", None)
        if area is not None:
            pid = f"{n['id']}.area"
            node = next(x for x in now["nodes"] if x["id"] == pid)
            assert node["value"] == area and node["data"]["unit"] == "m2"
            now["nodes"] = [x for x in now["nodes"] if x["id"] != pid]
            now["edges"] = [e for e in now["edges"] if pid not in (e["source"], e["target"])]
    assert now == was


def test_a_measure_declared_by_a_person_is_written_on_the_unit_and_read_by_the_proxy():
    g = _graph_with_author()
    r = _wall(g, measures=[{"quale": "thickness", "value": 60, "unit": "cm",
                            "source": {"kind": "author", "author_id": "ada"}}])
    assert r.written and not r.conflicts
    pid, xid = r.measure_properties["thickness"], r.measure_extractors["thickness"]
    p = g.find_node_by_id(pid)
    assert p.property_type == "thickness" and p.value == 60.0 and p.data["unit"] == "cm"
    assert pid in _out(g, "us1", "has_property")
    assert _out(g, pid, "has_author") == ["ada"]
    x = g.find_node_by_id(xid)
    assert x.name == "USM1.thickness" and _out(g, xid, "extracted_from") == [pid]
    assert x.data["read_value"] == 60.0 and x.data["read_at"] == "2026-12-26T15:00:00Z"
    combined = _out(g, r.combiner_id, "combines")
    assert xid in combined and all(e in combined for e in r.extractor_ids)
    # the property, its reader: in the unit's paradata group; no incoherence
    members = {e.edge_source for e in g.edges if e.edge_type == "is_in_paradata_nodegroup"
               and e.edge_target == r.group_id}
    assert {pid, xid} <= members
    from s3dgraphy import api
    assert api.validate(g)["ok"]


def test_a_measure_from_a_document_gets_its_extractor():
    g = _graph_with_author()
    r = _wall(g, measures=[{"quale": "height", "value": 2.5, "source": {"kind": "document", "document_id": "d2"}}])
    pid = r.measure_properties["height"]
    (src,) = _out(g, pid, "has_data_provenance")
    assert _out(g, src, "extracted_from") == ["d2"]
    assert g.find_node_by_id(src).name == "D.02.8"   # D.02.7 is there: the next ordinal


def test_a_measure_from_points_already_in_the_graph():
    g = _graph_with_author()
    r = _wall(g, measures=[{"quale": "height", "value": 2.5,
                            "source": {"kind": "points", "extractor_ids": ["spot"]}}])
    assert _out(g, r.measure_properties["height"], "has_data_provenance") == ["spot"]


def test_a_measure_the_unit_already_has_is_read_not_doubled():
    g = _graph_with_author()
    _has_thickness(g, 0.6, "m")
    r = _wall(g, measures=[{"quale": "thickness", "source": {"kind": "property", "property_id": "th"}}])
    assert r.measure_properties == {"thickness": "th"}
    assert [n for n in g.nodes if getattr(n, "property_type", None) == "thickness"] == [g.find_node_by_id("th")]


def test_the_proxys_own_points_are_not_a_source_of_its_measure():
    g = _graph_with_author()
    with pytest.raises(ValueError, match="not the measure that derives"):
        _wall(g, measures=[{"quale": "height", "value": 2.5, "source": {"kind": "points", "point_indices": [2]}}])
    with pytest.raises(ValueError, match="own points"):
        _wall(g, cited_extractors=["spot"],
              measures=[{"quale": "height", "value": 2.5, "source": {"kind": "points", "extractor_ids": ["spot"]}}])


def test_parameters_are_the_combiners_with_their_origin():
    g = _graph_with_author()
    r = _wall(g, parameters={"pivot": "bottom", "head_reading": {"value": "face", "origin": "default"},
                             "thickness": {"value": 0.5, "origin": "default", "note": "the tool's initial value"}})
    from s3dgraphy.readings import read_descriptor
    d = read_descriptor(g, r.combiner_id, "proxy_construction")
    assert d["params"] == {"pivot": "bottom", "head_reading": "face", "thickness": 0.5}
    assert d["params_origin"]["pivot"] == {"origin": "declared"}
    assert d["params_origin"]["thickness"]["origin"] == "default"
    assert len(r.parameter_ids) == 3
    # a parameter is never a property of the unit
    assert not any(getattr(g.find_node_by_id(t), "property_type", "") == "computation_parameter"
                   for t in _out(g, "us1", "has_property"))


@pytest.mark.parametrize("params, words", [
    ({"tension": 1}, "not a key"),
    ({"pivot": "middle"}, "not one of"),
    ({"pivot": {"value": "top", "origin": "guessed"}}, "origin"),
    ({"view_side": [0, 1]}, r"\[x, y, z\]"),
    ({"offset": "2 mm"}, "not a number"),
])
def test_parameters_are_judged_before_writing(params, words):
    g = _graph_with_author()
    n = len(g.nodes)
    with pytest.raises(ValueError, match=words):
        _wall(g, parameters=params)
    assert len(g.nodes) == n


def test_a_measure_is_not_also_a_parameter():
    g = _graph_with_author()
    with pytest.raises(ValueError, match="not also a parameter"):
        _wall(g, measures=[{"quale": "thickness", "value": 0.6, "source": {"kind": "author", "author_id": "ada"}}],
              parameters={"thickness": 0.6})


def test_the_areal_of_the_document_alone_gets_a_combiner_for_its_offset():
    g = _graph_with_author()
    case = dict(base.CASES["areal"])
    r = proxy_from_points(g, "us1", [], new_id=_ids(), parameters={"offset": 0.002},
                          **{k: v for k, v in case.items() if k != "points"})
    assert r.combiner_id and len(r.extractor_ids) == 1
    assert _out(g, r.property_id, "has_data_provenance") == [r.combiner_id]


def test_points_kept_without_annotation_one_extractor_per_role():
    g = _graph_with_author()
    pts = [dict(p, annotated=False) for p in base.CASES["wall_axis"]["points"]]
    r = proxy_from_points(g, "us1", pts, purpose="wall_from_plan", new_id=_ids())
    assert len(r.extractor_ids) == 2
    kinds = {}
    for xid in r.extractor_ids:
        x = g.find_node_by_id(xid)
        (rid,) = [t for t in _out(g, xid, "extracted_from") if t != "d1"]
        kinds[x.attributes["point_type"]] = g.find_node_by_id(rid).data["geometry_kind"]
        assert "x" not in x.attributes
    assert kinds == {"axis": "polyline", "head": "point"}
    with pytest.raises(ValueError, match="no coords"):
        proxy_from_points(g, "us1", [{"document_id": "d1", "x": 0, "y": 0, "z": 0, "annotated": False}])


# ── point 3 · never overwrite ───────────────────────────────────────────────

def test_a_different_measure_writes_nothing_and_says_the_three_ways():
    g = _graph_with_author()
    _has_thickness(g, 60, "cm")
    before = base.snapshot(g)
    r = _wall(g, measures=[{"quale": "thickness", "value": 0.55, "unit": "m",
                            "source": {"kind": "author", "author_id": "ada"}}])
    assert r.written is False and r.property_id == ""
    assert r.conflicts == [{"quale": "thickness", "property_id": "th", "unit_value": 60.0, "unit_unit": "cm",
                            "drawing_value": 0.55, "drawing_unit": "m",
                            "ways": ["use_unit", "correct", "drawing_only"]}]
    assert base.snapshot(g) == before
    assert pr.measure_conflicts(g, "us1", [{"quale": "thickness", "value": 0.55}]) == r.conflicts


def test_sixty_centimetres_are_sixty_hundredths_of_a_metre():
    g = _graph_with_author()
    _has_thickness(g, 60, "cm")
    r = _wall(g, measures=[{"quale": "thickness", "value": 0.60, "unit": "m",
                            "source": {"kind": "author", "author_id": "ada"}}])
    assert r.written and r.measure_properties == {"thickness": "th"}
    assert g.find_node_by_id("th").value == 60


def test_the_way_use_unit_reads_the_units_value():
    g = _graph_with_author()
    _has_thickness(g, 60, "cm")
    r = _wall(g, measures=[{"quale": "thickness", "value": 0.55, "source": {"kind": "author", "author_id": "ada"}}],
              decisions={"thickness": "use_unit"})
    assert r.written and g.find_node_by_id("th").value == 60
    assert g.find_node_by_id(r.measure_extractors["thickness"]).data["read_value"] == 60


def test_the_way_correct_replaces_value_and_source():
    g = _graph_with_author()
    _has_thickness(g, 60, "cm")
    r = _wall(g, measures=[{"quale": "thickness", "value": 0.55, "source": {"kind": "document", "document_id": "d2"}}],
              decisions={"thickness": "correct"})
    p = g.find_node_by_id("th")
    assert p.value == 0.55 and p.data["unit"] == "m"
    assert r.detached == ["ada"] and _out(g, "th", "has_author") == []
    (src,) = _out(g, "th", "has_data_provenance")
    assert _out(g, src, "extracted_from") == ["d2"]


def test_the_way_drawing_only_keeps_a_parameter():
    g = _graph_with_author()
    _has_thickness(g, 60, "cm")
    r = _wall(g, measures=[{"quale": "thickness", "value": 0.55, "source": {"kind": "author", "author_id": "ada"}}],
              decisions={"thickness": "drawing_only"})
    assert r.written and r.measure_properties == {}
    assert g.find_node_by_id("th").value == 60
    from s3dgraphy.readings import read_descriptor
    d = read_descriptor(g, r.combiner_id, "proxy_construction")
    assert d["params"] == {"thickness": 0.55} and d["params_origin"]["thickness"]["origin"] == "declared"


# ── point 4 · the measures from the points of the box ───────────────────────

def _box(g):
    return base.run(proxy_from_points, base.CASES["box"])[1] if g is None else proxy_from_points(
        g, "us1", base.CASES["box"]["points"], purpose="proxy_box_creator", new_id=_ids())


def test_the_box_proposes_length_thickness_height_each_with_its_extractors():
    g = _graph_with_author()
    r = _box(g)
    prop = pr.box_measures(g, "us1")
    assert prop["ok"]
    got = {p["quale"]: p for p in prop["proposals"]}
    assert got["length"]["value"] == 3.0 and got["thickness"]["value"] == 0.6 and got["height"]["value"] == 2.0
    x = r.extractor_ids   # in BOX_ROLES order
    assert got["height"]["source"] == {"kind": "points", "extractor_ids": [x[3], x[4]]}
    assert got["thickness"]["source"]["extractor_ids"] == [x[0], x[1], x[2]]
    assert got["length"]["source"]["extractor_ids"] == [x[0], x[1], x[5], x[6]]
    # a proposal: nothing written
    assert not any(getattr(n, "property_type", None) in ("length", "thickness", "height") for n in g.nodes)


def test_a_proposal_written_rests_on_its_points_and_the_proxy_does_not_combine_it():
    g = _graph_with_author()
    r = _box(g)
    p = next(p for p in pr.box_measures(g, "us1")["proposals"] if p["quale"] == "height")
    w = pr.write_measure(g, "us1", p, new_id=_ids("w"))
    assert w["written"]
    (c,) = _out(g, w["property_id"], "has_data_provenance")
    assert g.find_node_by_id(c).node_type == "combiner"
    assert _out(g, c, "combines") == [r.extractor_ids[3], r.extractor_ids[4]]
    assert c not in _out(g, r.combiner_id, "combines")
    assert w["property_id"] in _out(g, "us1", "has_property")
    # proposed again: it is there
    again = next(p for p in pr.box_measures(g, "us1")["proposals"] if p["quale"] == "height")
    assert again.get("already") == w["property_id"] and "conflict" not in again


def test_a_proposal_against_the_units_measure_is_a_conflict():
    g = _graph_with_author()
    _has_thickness(g, 50, "cm")
    _box(g)
    p = next(p for p in pr.box_measures(g, "us1")["proposals"] if p["quale"] == "thickness")
    assert p["conflict"]["unit_value"] == 50.0
    w = pr.write_measure(g, "us1", p)
    assert w["written"] is False and w["conflicts"][0]["ways"] == ["use_unit", "correct", "drawing_only"]
    with pytest.raises(ValueError, match="drawing_only"):
        pr.write_measure(g, "us1", p, decision="drawing_only")
    w = pr.write_measure(g, "us1", p, decision="correct")
    assert w["written"] and g.find_node_by_id("th").value == 0.6


def test_box_dimensions_refuse_as_emstudio_does():
    pts = [p["coords"] for p in base.CASES["box"]["points"]]
    blender = [[c[0], -c[2], c[1]] for c in pts]
    assert pr.box_dimensions(blender)["ok"]
    flat = list(blender)
    flat[4] = list(flat[3])
    assert pr.box_dimensions(flat) == {"ok": False, "error": "height"}
    assert pr.box_dimensions(blender[:6]) == {"ok": False, "error": "missing"}


# ── point 5 · no cycle ──────────────────────────────────────────────────────

def _thickness_from_the_proxy(g, r):
    """the unit's thickness measured ON its proxy: the cycle, written by hand"""
    from s3dgraphy.nodes.extractor_node import ExtractorNode
    _has_thickness(g, 0.6, "m", kind=None)
    g.add_node(ExtractorNode("on_proxy", "USM1.proxy.1", "the thickness read on the proxy"))
    g.add_edge("op_ef_pg", "on_proxy", r.property_id, "extracted_from")
    g.add_edge("th_hdp_op", "th", "on_proxy", "has_data_provenance")


def test_a_measure_drawn_from_the_proxy_is_refused_with_its_path():
    g = _graph_with_author()
    r = _wall(g)
    _thickness_from_the_proxy(g, r)
    assert pr.measure_cycle(g, "us1", "th") == ["th", "on_proxy", r.property_id]
    with pytest.raises(ValueError, match="passes through the proxy of the same unit.*'thickness' → 'USM1.proxy.1' → 'Proxy Geometry'"):
        _wall(g, measures=[{"quale": "thickness", "source": {"kind": "property", "property_id": "th"}}])


def test_validation_says_the_cycle_of_a_graph_that_has_it():
    from s3dgraphy import api
    from s3dgraphy.nodes.extractor_node import ExtractorNode
    g = _graph_with_author()
    r = _wall(g)
    _thickness_from_the_proxy(g, r)
    g.add_node(ExtractorNode("reads_th", "USM1.thickness", ""))
    g.add_edge("rt_ef_th", "reads_th", "th", "extracted_from")
    g.add_edge("c_combines_rt", r.combiner_id, "reads_th", "combines")
    (rec,) = pr.proxy_measure_cycles(g)
    assert rec["quale"] == "thickness" and rec["path"] == ["th", "on_proxy", r.property_id]
    warnings = api.validate(g)["warnings"]
    assert any(w.startswith("[proxy_measure_cycle]") and "'USM1.proxy.1'" in w for w in warnings)


# ── point 6 · the recipe read back ──────────────────────────────────────────

def test_the_recipe_of_a_wall_says_what_is_missing():
    g = _graph_with_author()
    r = _wall(g)
    rec = pr.proxy_recipe(g, "us1")
    assert rec["tool"] == "wall" and rec["purpose"] == "wall_from_plan" and rec["combiner"] == r.combiner_id
    assert [(p["role"], p["order"], p["annotated"]) for p in rec["points"]] == [
        ("axis", 0, True), ("axis", 1, True), ("head", 2, True)]
    assert rec["points"][1]["blender"] == [4.0, 0.0, 0.0] and rec["points"][1]["coords"] == [4.0, 0.0, 0.0]
    assert rec["missing"] == [{"what": "thickness", "why": "a wall drawn on its axis needs its thickness"}]
    assert rec["defaults"] == ["head_reading", "pivot"] and rec["ready"] is False


def test_the_recipe_with_the_measure_and_the_parameters_is_ready():
    g = _graph_with_author()
    _wall(g, measures=[{"quale": "thickness", "value": 60, "unit": "cm",
                        "source": {"kind": "author", "author_id": "ada"}}],
          parameters={"pivot": "center", "head_reading": "surface"})
    rec = pr.proxy_recipe(g, "us1")
    assert rec["ready"] and rec["defaults"] == []
    assert rec["measures"]["thickness"]["value"] == 60.0 and rec["measures"]["thickness"]["unit"] == "cm"
    assert rec["parameters"]["pivot"] == {"value": "center", "origin": "declared", "from": "parameter"}
    assert all(p["role"] != "thickness" for p in rec["points"])


def test_the_recipe_of_points_kept_without_annotation_keeps_their_order():
    g = _graph_with_author()
    pts = [dict(p, annotated=False) for p in base.CASES["elevation"]["points"]]
    proxy_from_points(g, "us1", pts, purpose="from_elevation", new_id=_ids(),
                      parameters={"depth": {"value": 0.5, "origin": "default"}, "view_side": [0, 0, 1]})
    rec = pr.proxy_recipe(g, "us1")
    assert rec["tool"] == "elevation" and rec["ready"]
    assert [p["blender"] for p in rec["points"]] == [[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [2.0, 0.0, 2.0], [0.0, 0.0, 2.0]]
    assert {p["annotated"] for p in rec["points"]} == {False}
    assert len({p["extractor_id"] for p in rec["points"]}) == 1


def test_the_recipe_of_an_elevation_without_depth_nor_side():
    g, _ = base.run(proxy_from_points, base.CASES["elevation"])
    rec = pr.proxy_recipe(g, "us1")
    assert [m["what"] for m in rec["missing"]] == ["depth", "view_side"]


def test_the_recipe_of_a_box_and_of_an_areal():
    g, _ = base.run(proxy_from_points, base.CASES["box"])
    rec = pr.proxy_recipe(g, "us1")
    assert rec["tool"] == "box" and rec["ready"] and rec["defaults"] == ["pivot"]
    assert [p["role"] for p in rec["points"]] == list(pr.BOX_ROLES)
    g, _ = base.run(proxy_from_points, base.CASES["areal"])
    rec = pr.proxy_recipe(g, "us1")
    assert rec["tool"] == "areal" and rec["ready"] and rec["points"] == []
    assert rec["whole"]["geometry_kind"] == "surface" and rec["whole"]["area"] == pytest.approx(4.0)
    # the old attribute on the extractor is read as it is, said as such
    assert rec["parameters"]["offset"] == {"value": 0.002, "origin": None, "from": "extractor attribute"}


def test_no_proxy_no_recipe():
    g = _graph_with_author()
    rec = pr.proxy_recipe(g, "us1")
    assert rec["missing"] == [{"what": "proxy", "why": "the unit has no «Proxy Geometry»"}] and not rec["ready"]


# ── point 7 · the proxy and the measure that changed ────────────────────────

def test_a_measure_changed_after_the_drawing_is_said_and_nothing_is_redrawn():
    g = _graph_with_author()
    r = _wall(g, measures=[{"quale": "thickness", "value": 60, "unit": "cm",
                            "source": {"kind": "author", "author_id": "ada"}}])
    assert pr.proxy_measure_changes(g) == []
    p = g.find_node_by_id(r.measure_properties["thickness"])
    p.value = 70
    before = base.snapshot(g)
    (ch,) = pr.proxy_measure_changes(g, "us1")
    assert ch == {"code": "proxy_measure_changed", "unit": "us1", "unit_name": "USM1", "quale": "thickness",
                  "property_id": p.node_id, "extractor_id": r.measure_extractors["thickness"],
                  "used": 60.0, "used_unit": "cm", "current": 70.0, "current_unit": "cm",
                  "compared": "quantity"}   # MICRO-MIS2: the unit read, and how it was compared
    assert base.snapshot(g) == before
    # read again (a person confirms): no more change
    from s3dgraphy.property_source import read_property
    read_property(g, r.measure_extractors["thickness"], p.node_id)
    assert pr.proxy_measure_changes(g) == []


# ── point 8 · the areal ─────────────────────────────────────────────────────

def test_the_areals_offset_is_a_parameter_and_wins_over_the_old_attribute():
    g = _graph_with_author()
    case = base.CASES["areal"]
    r = proxy_from_points(g, "us1", [], new_id=_ids(), parameters={"offset": 0.003},
                          **{k: v for k, v in case.items() if k != "points"})
    rec = pr.proxy_recipe(g, "us1")
    assert rec["parameters"]["offset"] == {"value": 0.003, "origin": "declared", "from": "parameter"}
    # the attributes the caller gave stay on the extractor, as before (nothing rewritten)
    assert rec["whole"]["attributes"]["offset_m"] == 0.002 and rec["whole"]["attributes"]["source_rm"] == "RM1"
    assert rec["defaults"] == [] and rec["ready"]
    assert r.region_ids == [rec["whole"]["region_id"]]


def test_area_and_perimeter_are_in_the_region_where_em_tools_reads_them():
    """EM Tools' bridge empkg.areale_from_graph (community_packages/core.py,
    chain_places) reads the region's data.coords, data.area, data.perimeter
    and its is_on_resource — never the extractor's attributes."""
    g, r = base.run(proxy_from_points, base.CASES["areal"])
    (rid,) = r.region_ids
    rd = g.find_node_by_id(rid).data
    assert rd["geometry_kind"] == "surface" and len(rd["coords"]) == 4
    assert rd["area"] == pytest.approx(4.0) and rd["perimeter"] == pytest.approx(8.0)


# ── point 9 · there and back, and the cases shared with EMStudio ─────────────

import make_proxy_measures_parity as parity  # noqa: E402

PARITY = json.loads((pathlib.Path(__file__).resolve().parent / "fixtures" / "proxy-measures-parity.json")
                    .read_text(encoding="utf-8"))


def test_the_parity_file_is_what_its_script_writes():
    assert parity.strip_volatile(PARITY) == parity.strip_volatile(parity.build())


@pytest.mark.parametrize("row", PARITY["cases"], ids=[r["name"] for r in PARITY["cases"]])
def test_the_shared_cases_answer_as_written(row):
    from s3dgraphy.importer.emjson_importer import parse_emjson
    graph, _w = parse_emjson(json.loads(json.dumps(row["graph"])))
    assert parity.answer(graph, row["ask"], row["args"]) == row["expect"]


def _rich():
    g = _graph_with_author()
    pts = [dict(p) for p in base.CASES["wall_axis"]["points"]]
    pts[2]["annotated"] = False
    proxy_from_points(
        g, "us1", pts, purpose="wall_from_plan", new_id=_ids(), read_at="2026-12-26T15:00:00Z",
        measures=[{"quale": "thickness", "value": 60, "unit": "cm", "source": {"kind": "author", "author_id": "ada"}}],
        parameters={"pivot": "center", "head_reading": {"value": "surface", "origin": "default"}})
    return g


def test_the_recipe_survives_emjson():
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    g = _rich()
    back, _w = parse_emjson(json.loads(json.dumps(build_emjson(g))))
    want = json.loads(json.dumps(pr.proxy_recipe(g, "us1")))
    assert json.loads(json.dumps(pr.proxy_recipe(back, "us1"))) == want and want["ready"]


def test_rdf_keeps_the_chain_and_now_what_had_no_term():
    """RDF keeps every node and edge of the chain, the values and the places;
    since MICRO-MIS2 also an extractor's point_type, purpose, x/y/z,
    read_value / read_unit / read_at, a property's data.unit, a parameter's
    family, key, order and origin — by CIDOC terms, no em: term
    (s3dgraphy.exporter.rdf_reading_act). Until MIS2 they were lost (frozen
    here as losses by MIS1)."""
    from s3dgraphy import api
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = _rich()
    back = RDFImporter().parse(api.project_ttl(g))[0]
    edges = lambda G: sorted((e.edge_source, e.edge_type, e.edge_target) for e in G.edges)  # noqa: E731
    assert {n.node_id for n in back.nodes} >= {n.node_id for n in g.nodes}
    assert set(edges(g)) <= set(edges(back))
    rec = pr.proxy_recipe(back, "us1")
    assert [p["coords"] for p in rec["points"]] == [p["coords"] for p in pr.proxy_recipe(g, "us1")["points"]]
    assert rec["measures"]["thickness"]["value"] == 60.0
    # what MIS1 measured as lost comes back (MICRO-MIS2)
    assert json.loads(json.dumps(rec)) == json.loads(json.dumps(pr.proxy_recipe(g, "us1")))
    assert rec["tool"] == "wall" and {p["role"] for p in rec["points"]} == {"axis", "head"}
    assert rec["measures"]["thickness"]["read_value"] == 60.0 and set(rec["parameters"]) == {"pivot", "head_reading"}


def test_graphml_keeps_the_measure_and_its_reader_not_the_places_nor_the_parameters():
    import contextlib
    import io
    import tempfile
    import warnings
    from s3dgraphy.exporter.graphml import GraphMLExporter
    from s3dgraphy.graph import Graph
    from s3dgraphy.importer.import_graphml import GraphMLImporter
    g = _rich()
    path = pathlib.Path(tempfile.mkdtemp()) / "mis1.graphml"
    with warnings.catch_warnings(), contextlib.redirect_stdout(io.StringIO()):
        warnings.simplefilter("ignore")
        GraphMLExporter(g).export(str(path))
        back = GraphMLImporter(str(path), Graph(graph_id="mis1")).parse()
    names = {n.name for n in back.nodes}
    assert {"thickness", "USM1.thickness", "Proxy Geometry", "C.1"} <= names
    assert not any(n.node_type == "annotation_region" for n in back.nodes)
    assert "pivot" not in names
