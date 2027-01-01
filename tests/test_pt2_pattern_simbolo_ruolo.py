"""MICRO-PT2 (E.D., 4 Dec 2026): the pattern's SYMBOL in the visual rules, its
ROLE as an open vocabulary.

- em_visual_rules 1.6.51: ``node_styles.FunctionalUnitNodeGroup`` (circle,
  radius by members, braces when open, sub-patterns as circles, the border the
  strength of the source, exemplar single / type double, content not known
  «?» without fill, the shared member's mark) and
  ``edge_style.is_in_functional_unit``;
- node datamodel 1.6.60: ``FunctionalUnitNodeGroup.properties.pattern_role``,
  beside ``scale`` and by the same mechanism (a TYPE, crm:P2_has_type →
  em:PatternRole*), but OPEN: a value it does not list is kept, never refused;
- em.ttl 1.6.32: the two concepts;
- the Functional Matrix answers the role of each unit.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from s3dgraphy.graph import Graph
from s3dgraphy.functional_matrix import functional_matrix
from s3dgraphy.functional_units import PATTERN_ROLES, role_of
from s3dgraphy.nodes.group_node import FUNCTIONAL_SCALES, FunctionalUnitNodeGroup

CFG = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"


def _json(name):
    return json.loads((CFG / name).read_text(encoding="utf-8"))


def _hex(v):
    return isinstance(v, str) and v.startswith("#") and len(v) == 7 and int(v[1:], 16) >= 0


def test_the_visual_rules_carry_the_pattern_symbol():
    rules = _json("em_visual_rules.json")
    # 1.6.52 (MICRO-PT3) builds on it: the canvas box, four roles, the icon
    assert rules["version"] in ("1.6.51", "1.6.52", "1.6.53", "1.6.54", "1.6.55", "1.6.56", "1.6.57", "1.6.58", "1.6.59", "1.6.60", "1.6.61", "1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82")
    assert "1.6.51" in rules["_changelog"]
    fu = rules["node_styles"]["FunctionalUnitNodeGroup"]
    st = fu["style"]
    assert st["shape"] == "circle"
    # plain sRGB hex: the palette, the canvas and em-core read it as any type
    assert _hex(st["fill_color"]) and _hex(st["border_color"])
    # no shape_bbox / shape_scale: the box of a pattern is `pattern.canvas_box`
    # (MICRO-PT3), sized by its members, not a geometry of the style
    assert "shape_bbox" not in st and "shape_scale" not in st
    p = fu["pattern"]
    assert p["radius"] == {"base": 12, "per_sqrt_member": 2.4, "min": 14, "max": 36}
    assert p["closed"]["fill_from"] == "border" and 0 < p["closed"]["fill_opacity"] < 1
    assert p["open"]["shape"] == "braces"
    assert p["sub_patterns"]["shape"] == "circle" and p["sub_patterns"]["max_depth"] == 2
    ev = fu["evidence_modifiers"]
    assert ev["stratigraphic"]["border_from"] == "US"
    assert ev["documentary"]["border_from"] == "USD"
    assert ev["reconstructive"]["border_from"] == "USVs"
    assert ev["symbol"] == {"border_color": "#8C8C8C", "border_style": "dotted"}
    for key in ("US", "USD", "USVs"):
        assert key in rules["node_styles"], key
    roles = fu["role_modifiers"]
    assert roles["exemplar"]["border_line"] == "single"
    assert roles["type"]["border_line"] == "double" and roles["type"]["inner_gap"] > 0
    assert set(k for k in roles if not k.startswith("_")) == set(PATTERN_ROLES)
    assert fu["content_modifiers"]["unknown"] == {"fill_color": "none", "label_inside": "?"}
    # 1.6.64 MICRO-PT22: no number on the instances (`count` until 1.6.63)
    assert fu["shared_member"]["mark"] == "none" and fu["shared_member"]["min_patterns"] == 2


def test_the_membership_edge_has_its_style():
    es = _json("em_visual_rules.json")["edge_style"]
    e = es["is_in_functional_unit"]
    assert e["style"]["line_style"] == "dotted" and _hex(e["style"]["color"])
    assert e["label"] == "Is in Functional Unit"  # the datamodel's name of the relation
    assert "pre-existing gap" not in es["is_in_representation_model_group"]["_comment"]


def test_the_role_lives_where_the_scale_lives():
    dm = _json("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.116"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.);   1.6.68 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà, la posizione ricavata);1.6.67 dal 8 dic 2026 (MICRO-PT16: i punti quota dall'import mappato, spot_height allargato); 1.6.66 dal 8 dic 2026 (MICRO-PT14: l'epoca a cui si riferisce l'estrattore, ExtractorNode data.refers_to); 1.6.65 dal 8 dic 2026 (MICRO-PT13: le origini dei parametri, la carta degli interri, la campagna di carotaggio); 1.6.64 dal 8 dic 2026 (MICRO-PT12: la regione del punto quota, spot_height, collar_elevation, interpolation); 1.6.63 dal 7 dic 2026 (MICRO-PT10: la scala insediamento); 1.6.62 dal 7 dic 2026 (MICRO-PT6: la scala regione); 1.6.61 MICRO-PT3: variety, variant
    props = dm["group_nodes"]["GroupNode"]["subtypes"]["FunctionalUnitNodeGroup"]["properties"]
    scale, role = props["scale"], props["pattern_role"]
    # the same mechanism: a node element, an enum, a TYPE on crm:P2_has_type
    for k in ("kind", "value"):
        assert role[k] == scale[k]
    assert role["rdf"]["with_concept"] == scale["rdf"]["with_concept"] == "crm:P2_has_type"
    assert role["rdf"]["concept_class"] == "crm:E55_Type"
    assert role["em_json"] == "data.pattern_role"
    assert tuple(role["values"]) == PATTERN_ROLES == ("exemplar", "type", "variety", "variant")
    assert role["rdf"]["concepts"]["exemplar"] == "em:PatternRoleExemplar"
    assert role["rdf"]["concepts"]["type"] == "em:PatternRoleType"
    # …but OPEN, unlike the scale
    assert role["open"] is True and "open" not in scale
    ttl = (CFG / "em.ttl").read_text(encoding="utf-8")
    assert 'owl:versionInfo "1.6.65"' in ttl  # 1.6.37: em:ValuationByResearcher, em:ValuationByCommunity, em:ValuationByInstitution (MICRO-PT42, 12 Dec); 1.6.36: em:FunctionalScaleSettlement, em:ComparisonRole* (MICRO-PT10, 7 Dec); 1.6.35 MICRO-PT8; 1.6.34: em:FunctionalScaleRegion (MICRO-PT6, 7 Dec); 1.6.33 MICRO-PT3
    for c in ("em:PatternRoleExemplar", "em:PatternRoleType"):
        assert f"{c}\n    a crm:E55_Type" in ttl
    assert dm["referenced_ontology_versions"]["CRMem"]["version"] == "1.6.65"
    # no new class
    reg = _json("node_registry.generated.json")
    assert not any("Pattern" in k for k in reg["node_types"])


def test_the_role_is_open_and_never_refused():
    assert FunctionalUnitNodeGroup("t", "peristilio", pattern_role="type").pattern_role == "type"
    assert FunctionalUnitNodeGroup("e", "tempio").pattern_role is None
    # a term the vocabulary does not list: kept as written (the scale refuses)
    # («variant» was the example until MICRO-PT3 made it a term of the vocabulary)
    odd = FunctionalUnitNodeGroup("v", "prototipo", pattern_role="prototype ")
    assert odd.pattern_role == "prototype" and role_of(odd) == "prototype"
    with pytest.raises(ValueError):
        FunctionalUnitNodeGroup("x", "x", pattern_role="  ")
    with pytest.raises(ValueError):
        FunctionalUnitNodeGroup("x", "x", scale="edificio")
    assert "type" not in FUNCTIONAL_SCALES


def _two_patterns():
    g = Graph("G")
    from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
    for uid in ("SU1", "SU2", "SU3"):
        g.add_node(StratigraphicUnit(uid, uid))
    temple = FunctionalUnitNodeGroup("T", "tempio", scale="building", pattern_role="exemplar")
    peri = FunctionalUnitNodeGroup("P", "peristilio", scale="room", pattern_role="type")
    ruin = FunctionalUnitNodeGroup("R", "rudere", scale="building")
    for n in (temple, peri, ruin):
        g.add_node(n)
    for m, f in (("SU1", "T"), ("SU2", "T"), ("SU2", "R"), ("SU3", "P"), ("SU2", "P")):
        g.add_edge(f"{m}-{f}", m, f, "is_in_functional_unit")
    return g


def test_the_functional_matrix_answers_the_role_and_the_shared_members():
    a = functional_matrix(_two_patterns())
    by = {u["id"]: u for u in a["units"]}
    assert by["T"]["role"] == "exemplar" and by["P"]["role"] == "type" and by["R"]["role"] is None
    assert a["how"]["P"]["role"] == "type"
    # a network, not a tree: SU2 is read by three patterns
    assert sorted(a["readers"]["SU2"]) == ["P", "R", "T"]
    assert a["readers"]["SU1"] == ["T"]


def test_the_role_round_trips_through_emjson():
    from s3dgraphy.container import Container, build_container, parse_container
    doc = build_container(Container(graphs={"G": _two_patterns()}, active_graph_id="G", header={"title": "t"}))
    again, warnings = parse_container(json.loads(json.dumps(doc)))
    assert warnings == []
    back = again.graphs["G"]
    assert back.find_node_by_id("P").data.get("pattern_role") == "type"
    assert back.find_node_by_id("T").data.get("pattern_role") == "exemplar"
    assert "pattern_role" not in (back.find_node_by_id("R").data or {})


def test_the_role_projects_as_a_type_and_comes_back(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from rdflib import Namespace, RDF
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = _two_patterns()
    g.find_node_by_id("R").data["pattern_role"] = "prototype"  # open: kept, not projected
    path = tmp_path / "pt2.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    store = rdflib.Graph()
    store.parse(str(path), format="turtle")
    CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    EM = Namespace("https://w3id.org/em/ontology#")

    def iri(nid):
        return next(s for s in store.subjects(RDF.type, None) if str(s).endswith("/node/" + nid))

    assert (iri("P"), CRM.P2_has_type, EM.PatternRoleType) in store
    assert (iri("T"), CRM.P2_has_type, EM.PatternRoleExemplar) in store
    assert (iri("P"), CRM.P2_has_type, EM.FunctionalScaleRoom) in store
    assert not any(str(o).startswith(str(EM) + "PatternRole") for o in store.objects(iri("R"), CRM.P2_has_type))
    back = {n.node_id: n for n in RDFImporter().parse(str(path))[0].nodes}
    assert back["P"].data.get("pattern_role") == "type"
    assert back["T"].data.get("pattern_role") == "exemplar"
    assert back["P"].data.get("scale") == "room"


def test_the_zoom_of_the_landscape_answers_the_role_too():
    from s3dgraphy.functional_zoom import identities_view
    view = identities_view(_two_patterns())
    rows = {r["id"]: r for r in view["rows"]}
    assert rows["T"]["role"] == "exemplar" and rows["R"]["role"] is None
