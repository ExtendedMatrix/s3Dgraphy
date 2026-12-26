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
    assert _json("s3Dgraphy_node_datamodel.json")["s3Dgraphy_data_model_version"] == "1.6.94"
    assert _json("s3Dgraphy_connections_datamodel.json")["s3Dgraphy_connections_model_version"] == "1.6.85"
    assert _json("em_qualia_types.json")["metadata"]["version"] == "1.6.38"
    assert _json("datamodel_translations.json")["version"] == "1.45"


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


def _ids():
    c = itertools.count()
    return lambda: f"n{next(c)}"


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
    assert base.snapshot(g) == BASELINE["cases"][name]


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
