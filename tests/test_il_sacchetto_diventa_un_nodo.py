"""MICRO «il sacchetto diventa un nodo, e il campione riceve le foto» (E.D., 23 Dec 2026).

It replaces decision 2 of MICRO-DM1 (15 Dec 2026: «the bag is a card attached to
the unit, the TMA way, no new node type»). On the field the bag is a thing: it
has a tag, it is photographed, it travels, it ends up in a crate — and nothing
can be linked to what is not a node (StratiField, 22 Dec 2026: the photograph of
a bag was linked to its unit).

1. FindsBagNode (BAG, node_type finds_bag): ``collected_from`` its unit, holder
   of its counts ``finds_count``; a find is ``taken_out_of`` it (replacing the
   property ``from_container``); photographs by ``has_linked_resource``. The
   CIDOC class (crm:E78 Curated Holding, a proposal) is written in ONE place.
2. The sample (SampleNode) receives photographs: a source of
   ``has_linked_resource``, as the units.
3. A graph of the old model is migrated once (``api.migrate_bags``).
"""
from __future__ import annotations

import json
import pathlib

import pytest

from s3dgraphy import api
from s3dgraphy import sampling as S
from s3dgraphy.graph import Graph
from s3dgraphy.nodes import FindsBagNode, SampleNode
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.resource_node import ResourceNode
from s3dgraphy.nodes.stratigraphic_node import (SpecialFindUnit, StratigraphicUnit,
                                                StructuralVirtualStratigraphicUnit)

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = ROOT / "src" / "s3dgraphy" / "JSON_config"


def _load(name):
    return json.loads((CFG / name).read_text(encoding="utf-8"))


def _site() -> Graph:
    g = Graph("bag")
    g.add_node(StratigraphicUnit("US2501", "2501"))
    g.add_node(StratigraphicUnit("US2502", "2502"))
    g.add_node(StructuralVirtualStratigraphicUnit("USV10", "USV10"))
    return g


def _edges(g, edge_type):
    return [(e.edge_source, e.edge_target) for e in g.edges if e.edge_type == edge_type]


# ── the grammar ─────────────────────────────────────────────────────────────

def test_the_bag_is_a_node_type_of_the_datamodel():
    dm = _load("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.114"
    bag = dm["sample_nodes"]["FindsBagNode"]
    assert bag["parent"] == "Node" and bag["abbreviation"] == "BAG"
    for key in ("description", "scope_note", "symbol", "mapping", "properties_note"):
        assert bag[key], key
    assert "NARRATIVE" in bag["scope_note"]
    # the abbreviation collides with no other class
    abbreviations = []

    def walk(o):
        if isinstance(o, dict):
            if "class" in o and "abbreviation" in o:
                abbreviations.append(o["abbreviation"])
            for v in o.values():
                walk(v)
    walk(dm)
    assert abbreviations.count("BAG") == 1
    reg = _load("node_registry.generated.json")
    assert reg["s3Dgraphy_data_model_version"] == "1.6.114"
    assert reg["node_types"]["FindsBagNode"]["parent"] == "Node"
    assert reg["node_types"]["FindsBagNode"]["node_type"] == "finds_bag"
    assert FindsBagNode.node_type == "finds_bag"


def test_the_cidoc_class_of_the_bag_is_said_in_one_place():
    """E78 Curated Holding is a proposal to discuss with Felicetti: the choice
    lives in FindsBagNode.mapping.cidoc and nowhere in the code."""
    dm = _load("s3Dgraphy_node_datamodel.json")
    mapping = dm["sample_nodes"]["FindsBagNode"]["mapping"]
    assert mapping["cidoc"] == "E78 Curated Holding"
    assert "E19" in mapping["alternative"] and "E22" in mapping["alternative"]
    for path in ("sampling.py", "nodes/finds_bag_node.py", "exporter/rdf_exporter.py"):
        text = (ROOT / "src" / "s3dgraphy" / path).read_text(encoding="utf-8")
        assert "E78" not in text, path


def test_the_edges_of_the_bag():
    cd = _load("s3Dgraphy_connections_datamodel.json")
    assert cd["s3Dgraphy_connections_model_version"] == "1.6.101"
    et = cd["edge_types"]
    c = et["collected_from"]
    assert c["allowed_connections"] == {**c["allowed_connections"],
                                        "source": ["FindsBagNode"],
                                        "target": ["StratigraphicUnit", "NegativeStratigraphicUnit"]}
    assert c["reverse"]["name"] == "filled_bag"
    assert c["mapping"]["cidoc"] == "" and c["mapping"]["extension_mapping"] == "em:collectedFrom"
    t = et["taken_out_of"]
    assert t["allowed_connections"]["source"] == ["SpecialFindUnit", "ReusedSpecialFind"]
    assert t["allowed_connections"]["target"] == ["FindsBagNode"]
    assert t["reverse"]["name"] == "gave_find"
    assert t["mapping"]["cidoc"] == "" and t["mapping"]["extension_mapping"] == "em:takenOutOf"
    for edge in ("has_property", "has_author", "has_documentation", "has_linked_resource"):
        assert "FindsBagNode" in et[edge]["allowed_connections"]["source"], edge


def test_the_sample_receives_photographs():
    """Point 2 of the MICRO (E.D., 23 Dec 2026)."""
    cd = _load("s3Dgraphy_connections_datamodel.json")
    assert "SampleNode" in cd["edge_types"]["has_linked_resource"]["allowed_connections"]["source"]
    g = _site()
    S.add_sample(g, "S041", sampled_from=["US2501"])
    g.add_node(ResourceNode("IMG1", "IMG_0041.jpg", url="photos/IMG_0041.jpg"))
    g.add_edge("sample_S041__photo", "sample_S041", "IMG1", "has_linked_resource")
    assert _edges(g, "has_linked_resource") == [("sample_S041", "IMG1")]
    assert not _edges(g, "generic_connection")


def test_em_ttl_declares_the_two_shortcuts_on_e18():
    rdflib = pytest.importorskip("rdflib")
    g = rdflib.Graph()
    g.parse(CFG / "em.ttl", format="turtle")
    EM = rdflib.Namespace("https://w3id.org/em/ontology#")
    CRM = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    for prop in (EM.collectedFrom, EM.takenOutOf):
        assert (prop, rdflib.RDF.type, rdflib.OWL.ObjectProperty) in g
        assert (prop, rdflib.RDFS.domain, CRM.E18_Physical_Thing) in g
        assert (prop, rdflib.RDFS.range, CRM.E18_Physical_Thing) in g
    assert "1.6.64" in {str(o) for o in g.objects(None, rdflib.OWL.versionInfo)}


def test_the_counts_are_the_bags_and_the_old_quale_is_superseded():
    q = _load("em_qualia_types.json")
    assert q["metadata"]["version"] == "1.6.42"
    by_id = {t["id"]: t for c in q["qualia_categories"]
             for s in c["subcategories"].values() for t in s["qualia"]}
    assert "FindsBagNode" in by_id["finds_count"]["description"]
    assert "LEGACY" in by_id["finds_count"]["container"]["note"]
    assert "SUPERSEDED" in by_id["from_container"]["description"]


def test_the_translations_say_the_bag():
    t = _load("datamodel_translations.json")
    langs = t["languages"]
    for lang in langs:
        assert t["entries"]["FindsBagNode"]["label"].get(lang), lang
        assert t["entries"]["FindsBagNode"]["description"].get(lang), lang
        for edge in ("collected_from", "taken_out_of"):
            assert t["edge_types"][edge]["label"].get(lang), (edge, lang)
    assert t["entries"]["FindsBagNode"]["label"]["it"] == "Sacchetto di reperti"


def test_the_glyph_of_the_bag_is_approved():
    """A draft from 1.6.76; approved by E.D. on 1 Jan 2027 (MICRO-PYA13)."""
    vr = _load("em_visual_rules.json")
    assert vr["version"] == "1.6.81"
    assert "finds_bag" in vr["2d_render_glyph_types"]["types"]
    glyph = vr["2d_glyphs"]["finds_bag"]
    assert not glyph.get("draft") and glyph["source"] == "src/2D/hdto/finds_bag.svg"
    assert vr["node_styles"]["BAG"]["2d_file_vect"] == "src/2D/hdto/finds_bag.svg"
    assert "BOZZA" not in (CFG / "src/2D/hdto/finds_bag.svg").read_text(encoding="utf-8")
    assert not (CFG / "src/2D/bozze/finds_bag.svg").exists()


# ── the bag in the graph ────────────────────────────────────────────────────

def test_a31_the_counts_are_properties_of_the_bag_node():
    g = _site()
    S.add_count(g, "US2501", "P031", 12, find_class="pottery")
    S.add_count(g, "US2501", "P031", 2, find_class="pottery", find_part="rim")
    S.add_count(g, "US2501", "P031", 1, find_class="pottery", find_part="base")
    S.add_count(g, "US2501", "P031", 9, find_class="pottery", find_part="body")
    (the_bag,) = S.bags_of(g, "US2501")
    assert isinstance(the_bag, FindsBagNode) and the_bag.name == "P031"
    assert _edges(g, "collected_from") == [(the_bag.node_id, "US2501")]
    assert not S.properties_of(g, "US2501", "finds_count")        # nothing on the unit
    counts = S.properties_of(g, the_bag.node_id, "finds_count")
    assert len(counts) == 4 and all("container" not in p.data for p in counts)
    assert [(r["find_part"], r["count"]) for r in S.bag(g, "US2501", "P031")] == [
        (None, 12), ("base", 1), ("body", 9), ("rim", 2)]
    S.add_count(g, "US2501", "P031", 3, find_class="pottery", find_part="rim")
    assert len(S.properties_of(g, the_bag.node_id, "finds_count")) == 4
    # the bag by its id, as a tool holding the node calls it
    S.add_count(g, None, the_bag.node_id, 4, find_class="glass")
    assert S.bags(g, "US2501")["P031"][0] == {"find_class": "glass", "find_part": None, "count": 4}
    assert not _edges(g, "generic_connection")


def test_two_bags_of_one_unit_and_the_same_name_in_two_units():
    g = _site()
    S.add_count(g, "US2501", "P031", 12, find_class="pottery")
    S.add_count(g, "US2501", "P033", 3, find_class="animal_bone")
    S.add_count(g, "US2502", "P031", 5, find_class="pottery")
    assert sorted(S.bags(g, "US2501")) == ["P031", "P033"]
    assert S.bags(g, "US2502") == {"P031": [{"find_class": "pottery", "find_part": None, "count": 5}]}
    assert len([n for n in g.nodes if isinstance(n, FindsBagNode)]) == 3


def test_the_name_is_written_as_the_user_writes_it():
    g = _site()
    the_bag = S.add_bag(g, "US2501", "Sacchetto 7/B")
    assert the_bag.name == "Sacchetto 7/B"
    assert S.add_bag(g, "US2501", "Sacchetto 7/B") is the_bag
    assert S.unit_of_bag(g, the_bag.node_id) == "US2501"


def test_a_bag_is_not_collected_from_a_hypothesis():
    g = _site()
    with pytest.raises(ValueError):
        S.add_bag(g, "USV10", "P099")
    with pytest.raises(ValueError):
        S.add_bag(g, "US2501", "  ")


def test_a_notable_piece_out_of_the_bag_is_taken_out_of_the_bag_node():
    g = _site()
    S.add_count(g, "US2501", "P031", 12, find_class="pottery")
    sf = S.find_out_of_bag(g, "US2501", "P031", "F031", name="F031")
    assert isinstance(sf, SpecialFindUnit)
    (the_bag,) = S.bags_of(g, "US2501")
    assert _edges(g, "taken_out_of") == [("F031", the_bag.node_id)]
    assert S.bag_of(g, "F031") is the_bag
    assert S.from_container(g, "F031") == "P031"
    assert not S.properties_of(g, "F031", "from_container")      # an edge, not a property
    # a find comes out of one bag: naming another moves the edge
    S.set_from_container(g, "F031", "P032")
    assert [t for s, t in _edges(g, "taken_out_of")] == ["US2501.bag.P032"]
    assert not _edges(g, "generic_connection")


def test_a_photograph_of_the_bag_is_linked_to_the_bag():
    g = _site()
    the_bag = S.add_bag(g, "US2501", "P031")
    g.add_node(ResourceNode("IMG2", "IMG_0031.jpg", url="photos/IMG_0031.jpg"))
    g.add_edge("bag_photo", the_bag.node_id, "IMG2", "has_linked_resource")
    assert _edges(g, "has_linked_resource") == [(the_bag.node_id, "IMG2")]
    assert not _edges(g, "generic_connection")


# ── from the old model ──────────────────────────────────────────────────────

def _old_model() -> Graph:
    """A graph as StratiField and the templates wrote it until 1.6.83."""
    g = _site()
    for key, (container, cls, part, n) in {
            "a": ("P031", "pottery", None, 12), "b": ("P031", "pottery", "rim", 2),
            "c": ("P033", "animal_bone", None, 3), "d": (None, "glass", None, 1)}.items():
        data = {"units": "n", "find_class": cls}
        if container:
            data["container"] = container
        if part:
            data["find_part"] = part
        pid = f"US2501.finds_count.{key}"
        g.add_node(PropertyNode(pid, "finds_count", value=n, property_type="finds_count",
                                description="", data=data))
        g.add_edge(f"has_{key}", "US2501", pid, "has_property")
    g.add_node(SpecialFindUnit("F031", "F031"))
    g.add_edge("F031_part", "F031", "US2501", "is_part_of")
    g.add_node(PropertyNode("F031.from_container", "from_container", value="P031",
                            property_type="from_container", description=""))
    g.add_edge("F031_fc", "F031", "F031.from_container", "has_property")
    return g


def test_the_old_model_is_migrated_once():
    g = _old_model()
    assert api.needs_bag_migration(g)
    report = api.migrate_bags(g)
    assert report["bags_created"] == ["US2501.bag.P031", "US2501.bag.P033"]
    assert report["counts_moved"] == 3 and report["finds_linked"] == 1
    assert [x["node"] for x in report["left"]] == ["US2501.finds_count.d"]   # no container said
    # the same PropertyNodes, re-tied to the bag, without data.container
    assert {p.node_id for p in S.properties_of(g, "US2501.bag.P031", "finds_count")} == {
        "US2501.finds_count.a", "US2501.finds_count.b"}
    assert all("container" not in p.data for p in S.properties_of(g, "US2501.bag.P031", "finds_count"))
    assert S.bags(g, "US2501")["P033"] == [{"find_class": "animal_bone", "find_part": None, "count": 3}]
    assert S.bag_of(g, "F031").node_id == "US2501.bag.P031"
    assert g.find_node_by_id("F031.from_container") is None
    # a count added after the migration replaces the moved one, never doubles it
    S.add_count(g, "US2501", "P031", 4, find_class="pottery", find_part="rim")
    assert len(S.properties_of(g, "US2501.bag.P031", "finds_count")) == 2
    # once: a second run finds nothing to move
    again = api.migrate_bags(g)
    assert again["bags_created"] == [] and again["counts_moved"] == 0 and again["finds_linked"] == 0
    assert not _edges(g, "generic_connection")


def test_from_container_still_reads_a_graph_not_migrated():
    g = _old_model()
    assert S.from_container(g, "F031") == "P031"


# ── em.json and RDF ─────────────────────────────────────────────────────────

def _bagged() -> Graph:
    g = _site()
    S.add_count(g, "US2501", "P031", 12, find_class="pottery")
    S.find_out_of_bag(g, "US2501", "P031", "F031", name="F031")
    return g


def test_the_bag_survives_the_em_json_round_trip():
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    back, _w = parse_emjson(build_emjson(_bagged()))
    the_bag = back.find_node_by_id("US2501.bag.P031")
    assert isinstance(the_bag, FindsBagNode) and the_bag.name == "P031"
    assert S.bags(back, "US2501") == {"P031": [{"find_class": "pottery", "find_part": None,
                                                "count": 12}]}
    assert S.from_container(back, "F031") == "P031"


def test_the_bag_in_rdf_and_back(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import CRM, EM, RDFExporter
    from s3dgraphy.importer.rdf_importer import import_rdf
    path = tmp_path / "bag.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(_bagged())
    rg = rdflib.Graph()
    rg.parse(path, format="turtle")
    node = lambda nid: RDFExporter(str(tmp_path / "x.ttl"))._node_iri("bag", nid)  # noqa: E731
    the_bag = node("US2501.bag.P031")
    assert (the_bag, rdflib.RDF.type, CRM.E78_Curated_Holding) in rg
    assert (the_bag, EM.collectedFrom, node("US2501")) in rg
    assert (node("F031"), EM.takenOutOf, the_bag) in rg
    assert not list(rg.triples((the_bag, CRM.P130_shows_features_of, None)))
    graphs, warnings = import_rdf(str(path))
    back = graphs[0]
    assert isinstance(back.find_node_by_id("US2501.bag.P031"), FindsBagNode)
    assert ("US2501.bag.P031", "US2501") in _edges(back, "collected_from")
    assert ("F031", "US2501.bag.P031") in _edges(back, "taken_out_of")
    assert not [w for w in warnings if "matches no edge type" in w]
