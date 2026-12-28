"""MICRO-MIS2 — the unit of the value read, and what is lost in RDF
(E.D. 26 Dec 2026, 22:44, «Confermo le sei proposte»).

1. read_unit beside read_value and read_at: the comparison is of quantities.
2. The old source after a correction: detached, listed; who no longer needs it.
3. RDF: the reading, the point's role and place, the tool, the property's
   unit, a parameter's family, key, order and origin — CIDOC terms, no em: term.
4. There and back: the proxy's recipe (wall, elevation, box, areal) and an
   interpolation, em.json → RDF → em.json.
"""
import itertools
import json
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "fixtures"))

import make_proxy_points_baseline as base  # noqa: E402
from s3dgraphy.geometry import proxy_recipe as pr  # noqa: E402
from s3dgraphy.geometry.proxy_points import proxy_from_points  # noqa: E402
from s3dgraphy.nodes.author_node import AuthorNode  # noqa: E402
from s3dgraphy.nodes.extractor_node import ExtractorNode  # noqa: E402
from s3dgraphy.nodes.property_node import PropertyNode  # noqa: E402
from s3dgraphy.property_source import (READ_UNIT, READ_VALUE, message, property_unit,  # noqa: E402
                                       read_property, same_reading, source_changed)
from s3dgraphy.quantities import same_quantity  # noqa: E402

AT = "2026-12-27T10:00:00Z"
BY_ADA = {"kind": "author", "author_id": "ada"}


def _ids(prefix="n"):
    c = itertools.count()
    return lambda: f"{prefix}{next(c)}"


def _graph():
    g = base.base_graph()
    g.add_node(AuthorNode("ada", "Ada", "Rossi"))
    return g


def _wall(g, **kw):
    case = base.CASES["wall_axis"]
    pts = kw.pop("points", case["points"])
    return proxy_from_points(g, "us1", pts, purpose=case["purpose"], new_id=_ids(), read_at=AT, **kw)


def _reader(g, prop_id, xid="R1"):
    g.add_node(ExtractorNode(xid, "USM2.thickness", "reads the thickness of USM1"))
    read_property(g, xid, prop_id, at=AT)
    return g.find_node_by_id(xid)


def _thickness(g, value=60, unit="cm", pid="th"):
    g.add_node(PropertyNode(pid, "thickness", value=value, property_type="thickness", data={"unit": unit}))
    g.add_edge(f"us1_hp_{pid}", "us1", pid, "has_property")
    return g.find_node_by_id(pid)


# ── point 1 · read_unit ─────────────────────────────────────────────────────

def test_the_datamodel_declares_the_reading_and_says_why():
    from s3dgraphy import datamodel  # noqa: F401
    path = pathlib.Path(__file__).resolve().parents[1] / "src/s3dgraphy/JSON_config/s3Dgraphy_node_datamodel.json"
    dm = json.loads(path.read_text(encoding="utf-8"))
    assert dm["s3Dgraphy_data_model_version"] == "1.6.106"
    props = dm["paradata_nodes"]["ParadataNode"]["subtypes"]["ExtractorNode"]["properties"]
    for k in ("read_value", "read_unit", "read_at"):
        assert props[k]["em_json"] == f"data.{k}"
        assert "ACT OF READING, not a statement about the thing read" in props[k]["note"]
    assert "MICRO-MIS2" in dm["description"]


def test_read_property_writes_the_unit_of_every_property_that_has_one():
    g = _graph()
    x = _reader(g, _thickness(g).node_id)
    assert x.data[READ_VALUE] == 60 and x.data[READ_UNIT] == "cm" and x.data["read_at"] == AT
    # the unit written in the value
    g.add_node(PropertyNode("h", "height", value="2,50 m", property_type="height"))
    x2 = _reader(g, "h", "R2")
    assert x2.data[READ_UNIT] == "m"
    # data.measure.value_unit wins
    g.add_node(PropertyNode("w", "width", value=3, property_type="width",
                            data={"measure": {"value_number": 3, "value_unit": "mm"}, "unit": "cm"}))
    assert property_unit(g.find_node_by_id("w")) == "mm"
    # a property without a unit: no read_unit; a re-reading after the unit is gone removes it
    g.add_node(PropertyNode("mat", "material", value="quercia", property_type="material"))
    x3 = _reader(g, "mat", "R3")
    assert READ_UNIT not in x3.data
    g.find_node_by_id("th").data.pop("unit")
    read_property(g, "R1", "th", at=AT)
    assert READ_UNIT not in g.find_node_by_id("R1").data


def test_same_quantity_compares_magnitudes_not_numbers():
    assert same_quantity(60, "cm", 0.6, "m")
    assert not same_quantity(60, "cm", 60, "m")
    assert same_quantity("0,60", "m", "60", "cm")
    assert same_quantity(1, "l", 1000, "cm3") and same_quantity(2, "kg", 2000, "g")
    assert not same_quantity(1, "m", 1, "kg")                  # two dimensions
    assert same_quantity(5, "Mohs", 5, "Mohs") and not same_quantity(5, "Mohs", 6, "Mohs")
    assert not same_quantity(5, "Mohs", 5, "HV")               # unknown units: number and unit
    assert same_quantity("quercia", None, "quercia", None)


def test_source_changed_60_cm_then_0_60_m_is_not_a_change_60_m_is():
    g = _graph()
    p = _thickness(g)
    _reader(g, p.node_id)
    assert source_changed(g) == []
    p.value, p.data["unit"] = 0.6, "m"
    assert source_changed(g) == []
    p.value = 60
    (rec,) = source_changed(g)
    assert (rec["read"], rec["read_unit"], rec["current"], rec["current_unit"], rec["compared"]) == \
        (60, "cm", 60, "m", "quantity")
    assert message(rec).endswith("as '60 cm', it is now '60 m'")


def test_an_old_extractor_without_read_unit_behaves_as_before_and_says_it():
    g = _graph()
    p = _thickness(g)
    x = _reader(g, p.node_id)
    x.data.pop(READ_UNIT)                       # a reading written before 1.6.95
    p.value, p.data["unit"] = 0.6, "m"
    (rec,) = source_changed(g)                  # as before: the text changed
    assert rec["compared"] == "unit_not_read" and rec["read_unit"] is None
    assert "read before 1.6.95, without its unit" in message(rec)
    p.value = 60                                # as before: the same text is no change
    assert source_changed(g) == []
    assert same_reading(x.data, p) == (True, "unit_not_read")
    # a property that never had a unit is compared as always, and says nothing
    g.add_node(PropertyNode("mat", "material", value="quercia", property_type="material"))
    x3 = _reader(g, "mat", "R3")
    g.find_node_by_id("mat").value = "castagno"
    (rec2,) = [r for r in source_changed(g) if r["node"] == "R3"]
    assert rec2["compared"] == "value" and "1.6.95" not in message(rec2)
    assert same_reading(x3.data, g.find_node_by_id("mat")) == (False, "value")


def test_the_proxy_compares_the_quantities_too():
    g = _graph()
    r = _wall(g, measures=[{"quale": "thickness", "value": 60, "unit": "cm", "source": BY_ADA}])
    x = g.find_node_by_id(r.measure_extractors["thickness"])
    assert x.data[READ_UNIT] == "cm"
    p = g.find_node_by_id(r.measure_properties["thickness"])
    p.value, p.data["unit"] = 0.6, "m"
    assert pr.proxy_measure_changes(g) == []
    m = pr.proxy_recipe(g, "us1")["measures"]["thickness"]
    assert (m["read_value"], m["read_unit"], m["changed"], m["compared"]) == (60.0, "cm", False, "quantity")
    p.value = 60
    (ch,) = pr.proxy_measure_changes(g)
    assert (ch["used"], ch["used_unit"], ch["current"], ch["current_unit"]) == (60.0, "cm", 60, "m")


def test_the_cases_shared_with_emstudio_include_the_unit_read():
    doc = json.loads((HERE / "fixtures" / "proxy-measures-parity.json").read_text(encoding="utf-8"))
    names = [c["name"] for c in doc["cases"]]
    assert sum("MIS2" in n for n in names) == 4
    by = {c["name"]: c for c in doc["cases"]}
    assert by["7 · MIS2 · only the unit changed: 60 cm then 0.60 m is not a change"]["expect"] == []
    (legacy,) = [c for c in doc["cases"] if "before 1.6.95" in c["name"]]
    assert legacy["expect"][0]["compared"] == "unit_not_read"


# ── point 2 · the old source after a correction ─────────────────────────────

def _with_old_source(g):
    """a thickness of 60 cm read on D.02 by an extractor with its region, and
    declared by Ada; D.02 and Ada are used elsewhere too"""
    from s3dgraphy.annotation.reading import place_reading
    p = _thickness(g)
    g.add_node(ExtractorNode("old_x", "D.02.1", "the thickness read on the plan"))
    g.add_edge("ox_ef_d2", "old_x", "d2", "extracted_from")
    place_reading(g, "old_x", "d2", {"geometry_kind": "point", "vertices": [[1.0, 0.0, 0.0]]})
    g.add_edge("th_hdp_ox", p.node_id, "old_x", "has_data_provenance")
    g.add_edge("th_author", p.node_id, "ada", "has_author")
    return p


def test_a_correction_detaches_the_old_source_and_says_who_no_longer_needs_it():
    from s3dgraphy import api
    g = _graph()
    p = _with_old_source(g)
    r = _wall(g, measures=[{"quale": "thickness", "value": 0.55, "unit": "m",
                            "source": {"kind": "document", "document_id": "d1"}}],
              decisions={"thickness": "correct"})
    assert r.written and set(r.detached) == {"old_x", "ada"}
    # the old nodes stay in the graph, detached
    assert g.find_node_by_id("old_x") is not None and g.find_node_by_id("ada") is not None
    assert not [e for e in g.edges if e.edge_source == p.node_id and e.edge_target in ("old_x", "ada")]
    region = next(e.edge_target for e in g.edges if e.edge_source == "old_x" and e.edge_type == "extracted_from"
                  and g.find_node_by_id(e.edge_target).node_type == "annotation_region")
    before = base.snapshot(g)
    out = api.unused_detached(g, r.detached)
    assert base.snapshot(g) == before                      # never removed here
    assert {(u["id"], u["via"]) for u in out["unused"]} == {("old_x", "old_x"), ("ada", "ada"), (region, "old_x")}
    assert "d2" not in {u["id"] for u in out["unused"]}   # a document is a source in its own right
    assert out["still_used"] == [] and out["missing"] == []


def test_a_detached_node_somebody_else_leans_on_is_still_used():
    g = _graph()
    _with_old_source(g)
    g.add_node(PropertyNode("h", "height", value=2.5, property_type="height", data={"unit": "m"}))
    g.add_edge("h_author", "h", "ada", "has_author")              # Ada declares the height too
    g.add_node(ExtractorNode("R9", "USM9.thickness", ""))
    g.add_edge("r9_ef_ox", "R9", "old_x", "extracted_from")        # somebody reads the old extractor
    r = _wall(g, measures=[{"quale": "thickness", "value": 0.55, "unit": "m",
                            "source": {"kind": "document", "document_id": "d1"}}],
              decisions={"thickness": "correct"})
    from s3dgraphy.property_source import unused_detached
    out = unused_detached(g, r.detached + ["nobody"])
    by = {s["id"]: s["by"] for s in out["still_used"]}
    assert by == {"old_x": ["R9"], "ada": ["h"]} and out["unused"] == [] and out["missing"] == ["nobody"]


def test_without_ids_every_extractor_and_combiner_nobody_uses_is_proposed():
    from s3dgraphy.property_source import unused_detached
    g = _graph()
    _wall(g, measures=[{"quale": "thickness", "value": 60, "unit": "cm", "source": BY_ADA}])
    # a drawn proxy uses all its chain; the base graph's spot reading is used by nobody
    assert [u["id"] for u in unused_detached(g)["unused"]] == ["spot"]
    g.add_node(ExtractorNode("lone", "D.01.9", "a reading nobody uses"))
    g.add_edge("lone_ef_d1", "lone", "d1", "extracted_from")
    assert sorted(u["id"] for u in unused_detached(g)["unused"]) == ["lone", "spot"]


# ── point 3 · RDF: the CIDOC road of what was lost ──────────────────────────

ONTO = pathlib.Path(__file__).resolve().parents[1] / "src/s3dgraphy/JSON_config/ontologies"

#: every term the table uses, with the domain and range the files declare
TABLE = {
    "P2_has_type": ("E1_CRM_Entity", "E55_Type"),
    "P32_used_general_technique": ("E7_Activity", "E55_Type"),
    "P33_used_specific_technique": ("E7_Activity", "E29_Design_or_Procedure"),
    "P67_refers_to": ("E89_Propositional_Object", "E1_CRM_Entity"),
    "P168_place_is_defined_by": ("E53_Place", "Literal"),
    "P90_has_value": ("E54_Dimension", "Literal"),
    "P91_has_unit": ("E54_Dimension", "E58_Measurement_Unit"),
    "P4_has_time-span": ("E2_Temporal_Entity", "E52_Time-Span"),
    "P82_at_some_time_within": ("E52_Time-Span", "Literal"),
    "P127_has_broader_term": ("E55_Type", "E55_Type"),
    "P69_has_association_with": ("E29_Design_or_Procedure", "E29_Design_or_Procedure"),
    "P140_assigned_attribute_to": ("E13_Attribute_Assignment", "E1_CRM_Entity"),
    "P177_assigned_property_of_type": ("E13_Attribute_Assignment", "E55_Type"),
    "P3_has_note": ("E1_CRM_Entity", "Literal"),
    "J4_that": ("I2_Belief", "I4_Proposition_Set"),
    "J30_has_domain": ("I17_One-Proposition_Set", "E1_CRM_Entity"),
    "J31_has_range": ("I17_One-Proposition_Set", "E1_CRM_Entity"),
    "J32_has_property_type": ("I17_One-Proposition_Set", "E55_Type"),
}


def _onto():
    rdflib = pytest.importorskip("rdflib")
    g = rdflib.Graph()
    for f in ("CIDOC_CRM_v7.1.3.rdfs", "CRMinf_v1.2.1.rdf"):
        g.parse(str(ONTO / f), format="xml")
    return rdflib, g


def test_every_term_of_the_table_is_in_the_ontology_files_with_its_domain_and_range():
    rdflib, g = _onto()
    from rdflib.namespace import RDFS
    local = lambda u: str(u).rsplit("/", 1)[-1].rsplit("#", 1)[-1]  # noqa: E731
    for term, (dom, rng) in TABLE.items():
        subj = [s for s in set(g.subjects()) if isinstance(s, rdflib.URIRef) and local(s) == term]
        assert subj, term
        assert [local(o) for o in g.objects(subj[0], RDFS.domain)] == [dom], term
        assert [local(o) for o in g.objects(subj[0], RDFS.range)] == [rng], term
    # the classes the extractor and the combiner are: activities and temporal entities
    def supers(name):
        s = next(x for x in set(g.subjects()) if local(x) == name)
        out, todo = set(), [s]
        while todo:
            for o in g.objects(todo.pop(), RDFS.subClassOf):
                if local(o) not in out:
                    out.add(local(o))
                    todo.append(o)
        return out
    assert {"E7_Activity", "E2_Temporal_Entity"} <= supers("I7_Belief_Adoption")
    assert {"E7_Activity", "E2_Temporal_Entity"} <= supers("I5_Inference_Making")
    assert "I4_Proposition_Set" in supers("I17_One-Proposition_Set")


def test_no_em_term_is_minted():
    ttl = (pathlib.Path(__file__).resolve().parents[1] / "src/s3dgraphy/JSON_config/em.ttl").read_text(encoding="utf-8")
    assert 'owl:versionInfo "1.6.62"' in ttl and "v1.6.54 (2026-12-27, MICRO-MIS2" in ttl
    src = (pathlib.Path(__file__).resolve().parents[1] / "src/s3dgraphy/exporter/rdf_reading_act.py").read_text(
        encoding="utf-8")
    import re
    assert not re.search(r"EM\[|EM\.(?!LocalSceneFrame)", src)    # only em:LocalSceneFrame, which exists


def _rich():
    g = _graph()
    pts = [dict(p) for p in base.CASES["wall_axis"]["points"]]
    pts[2]["annotated"] = False
    _wall(g, points=pts, measures=[{"quale": "thickness", "value": 60, "unit": "cm", "source": BY_ADA}],
          parameters={"pivot": "center", "head_reading": {"value": "surface", "origin": "default"}})
    return g


def test_the_triples_of_the_reading_the_role_the_place_the_tool_the_procedure():
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy import api
    from s3dgraphy.exporter.rdf_reading_act import CRM, CRMINF, S3D
    store = rdflib.Graph().parse(data=api.project_ttl(_rich()), format="turtle")
    node = lambda nid: rdflib.URIRef(f"https://w3id.org/em/id/graph/mis1/node/{nid}")  # noqa: E731
    lab = lambda t: str(store.value(t, rdflib.RDFS.label))  # noqa: E731
    # n0: the first axis point
    (role,) = store.objects(node("n0"), CRM.P2_has_type)
    assert lab(role) == "axis" and (role, CRM.P127_has_broader_term, S3D.point_role) in store
    (tech,) = store.objects(node("n0"), CRM.P32_used_general_technique)
    assert lab(tech) == "wall_from_plan"
    place = rdflib.URIRef(f"{node('n1')}/scene_point")
    assert (node("n1"), CRM.P67_refers_to, place) in store
    assert str(store.value(place, CRM.P168_place_is_defined_by)).endswith("POINT Z (4.0 0.0 0.0)")
    # n5 reads the thickness: value, unit, time
    rv, ru = rdflib.URIRef(f"{node('n5')}/read_value"), rdflib.URIRef(f"{node('n5')}/read_unit")
    assert {(rdflib.URIRef(f"{node('n5')}/belief"), CRMINF.J4_that, x) in store for x in (rv, ru)} == {True}
    assert store.value(rv, CRMINF.J30_has_domain) == node("n4")
    assert store.value(rv, CRMINF.J32_has_property_type) == CRM.P90_has_value
    assert store.value(rv, CRMINF.J31_has_range).toPython() == 60.0
    assert lab(store.value(ru, CRMINF.J31_has_range)) == "cm"
    assert str(store.value(store.value(node("n5"), CRM["P4_has_time-span"]), CRM.P82_at_some_time_within)) == AT
    # the combiner's procedure of the family proxy_construction, its parameters in order, their origin
    proc = store.value(node("n3"), CRM.P33_used_specific_technique)
    assert lab(store.value(proc, CRM.P2_has_type)) == "proxy_construction"
    assert store.value(proc, rdflib.RDF["_1"]) == node("n3.proxy_construction.param.pivot")
    assert store.value(proc, rdflib.RDF["_2"]) == node("n3.proxy_construction.param.head_reading")
    a = rdflib.URIRef(f"{node('n3.proxy_construction.param.head_reading')}/assignment")
    assert lab(store.value(a, CRM.P2_has_type)) == "default"
    # minted resources are never nodes
    from rdflib.namespace import DCTERMS
    for minted in (place, rv, ru, proc, a):
        assert store.value(minted, DCTERMS.identifier) is None


# ── point 4 · there and back ────────────────────────────────────────────────

def _em(g):
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    return parse_emjson(json.loads(json.dumps(build_emjson(g), default=str)))[0]


def _there_and_back(g):
    """em.json → RDF → em.json: (the graph read from em.json, the graph back)"""
    pytest.importorskip("rdflib")
    from s3dgraphy import api
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g1 = _em(g)
    imp = RDFImporter()
    g2 = imp.parse(api.project_ttl(g1))[0]
    assert not [w for w in imp.warnings if "matches no edge type" in w]
    return g1, _em(g2)


def _recipe(g):
    return json.loads(json.dumps(pr.proxy_recipe(g, "us1"), default=str))


@pytest.mark.parametrize("tool", ["wall", "elevation", "box", "areal"])
def test_the_recipe_of_every_tool_comes_back_whole_from_rdf(tool):
    g = _graph()
    if tool == "wall":
        g = _rich()
    else:
        case = dict(base.CASES[tool])
        extra = {"elevation": {"parameters": {"depth": {"value": 0.5, "origin": "default"}, "view_side": [0, 0, 1]}},
                 "box": {"parameters": {"pivot": "bottom"}},
                 "areal": {"parameters": {"offset": 0.003}}}[tool]
        proxy_from_points(g, "us1", case.pop("points"), new_id=_ids(), **case, **extra)
    g1, g3 = _there_and_back(g)
    want = _recipe(g1)
    assert _recipe(g3) == want and want["tool"] == {"wall": "wall", "elevation": "elevation", "box": "box",
                                                     "areal": "areal"}[tool]
    if tool == "wall":
        m = want["measures"]["thickness"]
        assert (m["read_value"], m["read_unit"], m["read_at"], m["unit"]) == (60.0, "cm", AT, "cm")
        assert {p["role"] for p in want["points"]} == {"axis", "head"}
        assert want["parameters"]["head_reading"] == {"value": "surface", "origin": "default", "from": "parameter"}
    if tool == "elevation":
        assert want["parameters"]["view_side"]["value"] == [0, 0, 1]
    if tool == "areal":
        assert want["whole"]["attributes"] == {"source_rm": "RM1", "area_m2": 4.0, "offset_m": 0.002}
    # the extractors' and the parameters' data come back as they were
    for n in g1.nodes:
        if n.node_type in ("extractor", "combiner") or getattr(n, "property_type", None) == "computation_parameter":
            back = g3.find_node_by_id(n.node_id)
            want_d = {k: v for k, v in (n.data or {}).items() if k not in base.STAMPS}
            got_d = {k: v for k, v in (back.data or {}).items() if k not in base.STAMPS}
            assert {k: got_d.get(k) for k in want_d} == want_d, n.node_id


def test_an_interpolation_comes_back_whole_from_rdf():
    import make_mis2_rdf_before as before
    from s3dgraphy import readings
    from s3dgraphy.graph import Graph
    from s3dgraphy.nodes.combiner_node import CombinerNode
    g = Graph(graph_id="pt18")
    g.add_node(CombinerNode("c1", "C.interp", "an interpolation"))
    readings.write_descriptor(g, "c1", "interpolation", before.INTERPOLATION)
    g1, g3 = _there_and_back(g)
    want = readings.read_descriptor(g1, "c1", "interpolation")
    assert readings.read_descriptor(g3, "c1", "interpolation") == want
    assert want["params"] == {"tension": 0.4, "smoothing": 0, "normalise": True, "power": 2}
    assert want["params_origin"]["tension"] == {"origin": "calibrated", "note": "leave-one-out",
                                                "calibration": {"rmse": 0.12}}
    assert want["grid"] == {"cell": 11.5, "nx": 10} and want["checks"] == ["a", "b"]
    for n in g1.nodes:
        if getattr(n, "property_type", None) in ("computation_parameter", "computation_descriptor"):
            back = g3.find_node_by_id(n.node_id)
            for k in ("family", "key", "order", "origin", "note", "calibration", "value"):
                assert (back.data or {}).get(k) == (n.data or {}).get(k), (n.node_id, k)


def test_the_rdf_files_of_before_are_read_as_before():
    """Turtle written by the library before MIS2 (c6cc3e1f): today's reader
    reads the same nodes, data and edges — and, from the crm:P91_has_unit the
    file of before already carried, the measure's unit."""
    pytest.importorskip("rdflib")
    import make_mis2_rdf_before as before
    doc = json.loads((HERE / "fixtures" / "mis2-rdf-before.json").read_text(encoding="utf-8"))
    assert set(doc["cases"]) == {"wall", "elevation", "box", "areal", "interpolation"}
    for name, row in doc["cases"].items():
        now, was = before.read(row["ttl"]), row["read"]
        assert now["edges"] == was["edges"] and now["warnings"] == was["warnings"], name
        assert set(now["nodes"]) == set(was["nodes"]), name
        for nid, a in was["nodes"].items():
            b = now["nodes"][nid]
            added = {k: v for k, v in b["data"].items() if k not in a["data"]}
            assert {k: b["data"].get(k) for k in a["data"]} == a["data"], (name, nid)
            assert added == ({"unit": "cm"} if (name, nid) == ("wall", "n4") else {}), (name, nid, added)
