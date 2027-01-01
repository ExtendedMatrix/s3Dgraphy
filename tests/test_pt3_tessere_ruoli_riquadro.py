"""MICRO-PT3 (E.D., 5–6 Dec 2026): the pattern's icon, its box in the Matrix
canvas, four roles.

- em_visual_rules 1.6.52: ``pattern.canvas_box`` (the box of a pattern drawn as a
  node: the circle of ``pattern.radius`` from its members, its name under it,
  read by EMStudio's em-core), ``role_modifiers`` variety / variant (the double
  border, the inner line dashed / dotted; type solid);
- the icon: ``src/2D/FunctionalUnitNodeGroup.svg`` (the «tessere»), resolved by
  the type's name like its group siblings — no declaration, replaceable;
- node datamodel 1.6.61: ``pattern_role`` exemplar · type · variety · variant,
  still OPEN; em.ttl 1.6.33 the two concepts.
"""

from __future__ import annotations

import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from s3dgraphy.graph import Graph
from s3dgraphy.nodes.group_node import PATTERN_ROLES, FunctionalUnitNodeGroup

CFG = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"


def _json(name):
    return json.loads((CFG / name).read_text(encoding="utf-8"))


def test_the_rules_carry_the_canvas_box_and_four_roles():
    rules = _json("em_visual_rules.json")
    assert rules["version"] in ("1.6.52", "1.6.53", "1.6.54", "1.6.55", "1.6.56", "1.6.57", "1.6.58", "1.6.59", "1.6.60", "1.6.61", "1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82")  # 1.6.53 MICRO-PT7: the representation; 1.6.54 MICRO-PT8; 1.6.55 MICRO-PT9; 1.6.56 MICRO-PT10
    assert "1.6.52" in rules["_changelog"]
    fu = rules["node_styles"]["FunctionalUnitNodeGroup"]
    cb = fu["pattern"]["canvas_box"]
    # the members are counted on the membership edge the connections declare
    assert cb["members_edge"] == "is_in_functional_unit"
    conns = _json("s3Dgraphy_connections_datamodel.json")
    assert "is_in_functional_unit" in json.dumps(conns)
    assert cb["label_band"] > 0 and cb["min_width"] >= 2 * fu["pattern"]["radius"]["min"]
    roles = fu["role_modifiers"]
    assert set(k for k in roles if not k.startswith("_")) == set(PATTERN_ROLES)
    assert roles["exemplar"]["border_line"] == "single"
    # the three patterns of comparison: a double border, the inner line the
    # distance from the type
    inner = {k: (roles[k]["border_line"], roles[k]["inner_style"]) for k in ("type", "variety", "variant")}
    assert inner == {"type": ("double", "solid"), "variety": ("double", "dashed"), "variant": ("double", "dotted")}


def test_the_canvas_box_grows_with_the_members_as_emcore_reads_it():
    """The formula em-core applies (EMStudio crates/em-core geometry.rs,
    PatternBox), written once more here from the rules alone."""
    fu = _json("em_visual_rules.json")["node_styles"]["FunctionalUnitNodeGroup"]["pattern"]
    r, cb = fu["radius"], fu["canvas_box"]

    def box(n):
        rad = min(r["max"], max(r["min"], r["base"] + r["per_sqrt_member"] * math.sqrt(n)))
        return max(2 * rad, cb["min_width"]), 2 * rad + cb["label_band"]

    assert box(0)[1] == 2 * r["min"] + cb["label_band"]
    assert box(26)[1] > box(3)[1] > box(0)[1]       # the stores of the castle > the villa
    assert box(10_000)[1] == 2 * r["max"] + cb["label_band"]


def test_the_pattern_has_its_icon_by_name():
    svg = CFG / "src" / "2D" / "FunctionalUnitNodeGroup.svg"
    assert svg.is_file()
    root = ET.fromstring(svg.read_text(encoding="utf-8"))
    assert root.get("viewBox") == "0 0 512 512"
    text = svg.read_text(encoding="utf-8")
    # the group convention: a white glyph for the coloured header
    assert "#ffffff" in text and "currentColor" not in text
    # three full tiles and an empty one (the unit the pattern makes one wait for)
    ns = "{http://www.w3.org/2000/svg}"
    rects = root.iter(f"{ns}rect")
    fills = [rc.get("fill") for rc in rects]
    assert fills.count("none") == 1 and len(fills) == 4
    # resolved by the type's name: no style declares it (replaceable by a file)
    style = _json("em_visual_rules.json")["node_styles"]["FunctionalUnitNodeGroup"]
    assert not any(k in style for k in ("2d_file_vect", "2d_file_rast", "file_2d"))
    # the GraphML label prefixes are another table: a pattern has no image node
    assert "FunctionalUnitNodeGroup" not in json.dumps(_json("em_palette_icons.json"))


def test_the_role_vocabulary_is_the_triad_and_stays_open():
    dm = _json("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.115"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.);   1.6.68 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà, la posizione ricavata);1.6.67 dal 8 dic 2026 (MICRO-PT16: i punti quota dall'import mappato, spot_height allargato); 1.6.66 dal 8 dic 2026 (MICRO-PT14: l'epoca a cui si riferisce l'estrattore, ExtractorNode data.refers_to); 1.6.65 dal 8 dic 2026 (MICRO-PT13: le origini dei parametri, la carta degli interri, la campagna di carotaggio); 1.6.64 dal 8 dic 2026 (MICRO-PT12: la regione del punto quota, spot_height, collar_elevation, interpolation); 1.6.63 dal 7 dic 2026 (MICRO-PT10: la scala insediamento); 1.6.62 MICRO-PT6: la scala regione
    role = dm["group_nodes"]["GroupNode"]["subtypes"]["FunctionalUnitNodeGroup"]["properties"]["pattern_role"]
    assert tuple(role["values"]) == PATTERN_ROLES == ("exemplar", "type", "variety", "variant")
    assert role["labels"]["variety"] == "variety" and role["labels"]["variant"] == "variant"
    assert role["rdf"]["concepts"]["variety"] == "em:PatternRoleVariety"
    assert role["rdf"]["concepts"]["variant"] == "em:PatternRoleVariant"
    assert role["open"] is True
    ttl = (CFG / "em.ttl").read_text(encoding="utf-8")
    assert 'owl:versionInfo "1.6.65"' in ttl
    for c in ("em:PatternRoleVariety", "em:PatternRoleVariant"):
        assert f"{c}\n    a crm:E55_Type" in ttl
    # no new class
    reg = _json("node_registry.generated.json")
    assert not any("Pattern" in k for k in reg["node_types"])
    # a value outside the vocabulary is still kept
    assert FunctionalUnitNodeGroup("x", "x", pattern_role="prototype").pattern_role == "prototype"


def test_variety_and_variant_project_and_come_back(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from rdflib import Namespace
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    g = Graph("G")
    g.add_node(FunctionalUnitNodeGroup("A", "peristilio con vasca", scale="room", pattern_role="variety"))
    g.add_node(FunctionalUnitNodeGroup("B", "peristilio chiuso", scale="room", pattern_role="variant"))
    path = tmp_path / "pt3.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    store = rdflib.Graph()
    store.parse(str(path), format="turtle")
    CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    EM = Namespace("https://w3id.org/em/ontology#")
    objs = {str(o) for o in store.objects(None, CRM.P2_has_type)}
    assert str(EM.PatternRoleVariety) in objs and str(EM.PatternRoleVariant) in objs
    back = {n.node_id: n for n in RDFImporter().parse(str(path))[0].nodes}
    assert back["A"].data.get("pattern_role") == "variety"
    assert back["B"].data.get("pattern_role") == "variant"
