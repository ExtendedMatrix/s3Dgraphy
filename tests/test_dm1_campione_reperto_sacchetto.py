"""MICRO-DM1 — the sample, the find and the bag (E.D., 15 Dec 2026, 15:25).

Decision 1: the sample is a node type of its own (crmsci:S13 Sample), tied to
the unit or the cut by ``sampled_from``; the taking stays in the node as its
properties and projects in RDF as a crmsci:S2 Sample Taking. The sampling group
is an identifier plus a «control sample» mark: no group node.

Decision 2: the single find stays an SF (and RSF); the bag is not a node — a
count of finds is a PropertyNode ``finds_count`` on the unit (container, class,
part: the ICCD Tabella Materiali); a notable piece out of a bag becomes an SF
that declares its bag (``from_container``, a property, not an edge).
REPLACED on 23 Dec 2026 by E.D. (MICRO «il sacchetto diventa un nodo»): the
bag is a FindsBagNode holding its counts, the find is ``taken_out_of`` it —
the two tests of the bag below are reversed accordingly, the details in
tests/test_il_sacchetto_diventa_un_nodo.py.

The phrases are those of the T7.3 kit (stratigraph-templates
phrasebook/phrases.csv, A31–A42).
"""
from __future__ import annotations

import json
import pathlib

import pytest

from s3dgraphy import sampling as S
from s3dgraphy.graph import Graph
from s3dgraphy.merge.graph_merger import GraphMerger
from s3dgraphy.nodes import SampleNode
from s3dgraphy.nodes.author_node import AuthorNode
from s3dgraphy.nodes.stratigraphic_node import (NegativeStratigraphicUnit,
                                                SpecialFindUnit, StratigraphicUnit,
                                                StructuralVirtualStratigraphicUnit)

CFG = pathlib.Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"


def _load(name):
    return json.loads((CFG / name).read_text(encoding="utf-8"))


def _site() -> Graph:
    g = Graph("dm1")
    for nid, name in (("US2601", "2601"), ("US2602", "2602"), ("US2605", "2605"),
                      ("US2606", "2606"), ("US2501", "2501")):
        g.add_node(StratigraphicUnit(nid, name))
    g.add_node(NegativeStratigraphicUnit("USN2604", "2604"))
    g.add_node(AuthorNode("ER", "Elisa", "Rossi"))
    return g


# ── the datamodel ───────────────────────────────────────────────────────────

def test_the_sample_is_a_node_type_of_its_own_mapped_on_s13():
    dm = _load("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.117"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4); 1.6.77 MICRO-DM4 (the sample's symbol)
    s = dm["sample_nodes"]["SampleNode"]
    assert s["parent"] == "Node"
    assert s["mapping"]["cidoc"] == "crmsci:S13_Sample"
    assert s["em_extension"]["uri"] == "crmsci:S13_Sample"
    assert s["em_extension"]["subclass_of"] == ["crmsci:S11_Amount_of_Matter"]
    # no node element of its own: the taking is properties, never data
    assert all(isinstance(v, str) for v in s["properties"].values())
    reg = _load("node_registry.generated.json")
    assert reg["node_types"]["SampleNode"] == {
        "parent": "Node", "node_type": "sample",
        "description": reg["node_types"]["SampleNode"]["description"]}
    assert SampleNode.node_type == "sample"


def test_the_glyph_of_the_sample_is_the_hdto_plate_with_a_test_tube():
    """Until MICRO-DM4 the glyph was a declared placeholder («to be defined»,
    no visual rule). E.D. decided it on 15 Dec 2026, 17:14 (MICRO-DM4): the
    HDT-O plate with a test tube, the control sample dashed. The rule exists
    and points to src/2D/hdto/sample.svg and sample_control.svg; the detailed
    checks are in tests/test_dm4_glifo_del_campione.py."""
    dm = _load("s3Dgraphy_node_datamodel.json")
    symbol = dm["sample_nodes"]["SampleNode"]["symbol"]
    assert not symbol.startswith("to be defined") and "src/2D/hdto/sample.svg" in symbol
    vr = _load("em_visual_rules.json")
    assert vr["2d_glyphs"]["sample"]["source"] == "src/2D/hdto/sample.svg"
    assert vr["2d_glyphs"]["sample:control"]["source"] == "src/2D/hdto/sample_control.svg"
    assert vr["node_styles"]["SMP"]["2d_file_vect"] == "src/2D/hdto/sample.svg"


def test_sampled_from_goes_from_the_sample_to_the_unit_or_the_cut():
    cd = _load("s3Dgraphy_connections_datamodel.json")
    assert cd["s3Dgraphy_connections_model_version"] == "1.6.104"
    e = cd["edge_types"]["sampled_from"]
    assert e["allowed_connections"]["source"] == ["SampleNode"]
    # the find (SF, RSF) joins since 1.6.72 (MICRO-DM2): tests/test_dm2_campione_da_reperto.py
    assert e["allowed_connections"]["target"][:2] == ["StratigraphicUnit", "NegativeStratigraphicUnit"]
    assert e["reverse"]["name"] == "was_sampled_by"
    assert e["mapping"]["cidoc"] == ""                     # no CRMsci shortcut: a decision
    assert e["mapping"]["extension_mapping"] == "em:sampledFrom"
    assert e["mapping"]["projection"]["event"] == "crmsci:S2_Sample_Taking"
    for edge in ("has_property", "has_author", "has_documentation"):
        assert "SampleNode" in cd["edge_types"][edge]["allowed_connections"]["source"], edge


def test_em_ttl_declares_the_shortcut():
    rdflib = pytest.importorskip("rdflib")
    g = rdflib.Graph()
    g.parse(CFG / "em.ttl", format="turtle")
    EM = rdflib.Namespace("https://w3id.org/em/ontology#")
    SCI = rdflib.Namespace("http://www.cidoc-crm.org/extensions/crmsci/")
    CRM = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    assert (EM.sampledFrom, rdflib.RDF.type, rdflib.OWL.ObjectProperty) in g
    assert (EM.sampledFrom, rdflib.RDFS.domain, SCI.S13_Sample) in g
    assert (EM.sampledFrom, rdflib.RDFS.range, CRM.E18_Physical_Thing) in g
    assert not list(g.objects(EM.sampledFrom, rdflib.RDFS.subPropertyOf))


def test_the_qualia_of_the_sample_and_of_the_finds_are_registered():
    q = _load("em_qualia_types.json")
    assert q["metadata"]["version"] == "1.6.43"
    by_id = {t["id"]: t for c in q["qualia_categories"]
             for s in c["subcategories"].values() for t in s["qualia"]}
    for quale in ("planned_analysis", "sampling_group", "control_sample",
                  "finds_count", "from_container", "recovery_state"):
        assert quale in by_id, quale
    assert by_id["planned_analysis"]["vocabulary_source"] == "em-sample-analysis"
    assert by_id["recovery_state"]["values"] == ["in_situ", "lifted"]
    assert "ml" in by_id["volume"]["units"]               # A40: «50 millilitres»
    for el in ("container", "find_class", "find_part"):
        assert el in by_id["finds_count"], el
    dm = _load("s3Dgraphy_node_datamodel.json")
    props = dm["paradata_nodes"]["ParadataNode"]["subtypes"]["PropertyNode"]["properties"] \
        if "subtypes" in dm["paradata_nodes"]["ParadataNode"] else None
    if props is None:   # PropertyNode is nested elsewhere: find it
        def find(o):
            if isinstance(o, dict):
                if o.get("class") == "PropertyNode":
                    return o
                for v in o.values():
                    r = find(v)
                    if r:
                        return r
        props = find(dm)["properties"]
    for el in ("container", "find_class", "find_part"):
        assert props[el]["kind"] == "node_element" and props[el]["em_json"] == f"data.{el}"
        assert props[el]["applies_when"] == {"quale_accepts": el}


def test_the_translations_say_the_sample_in_italian():
    t = _load("datamodel_translations.json")
    assert t["entries"]["SampleNode"]["label"]["it"] == "Campione"
    assert t["edge_types"]["sampled_from"]["label"]["it"] == "Prelevato da"
    assert t["qualia"]["control_sample"]["label"]["it"] == "Campione di controllo"


# ── the sample in the graph ─────────────────────────────────────────────────

def test_a37_a_sample_of_sediment_for_flotation():
    g = _site()
    s = S.add_sample(g, "S041", sampled_from=["US2601"], taken_by=["ER"], taken_on="2026-12-15",
                     weight=(10, "kg"), material="sediment", planned_analysis=["flotation"],
                     position="beside the southern section")
    assert isinstance(s, SampleNode) and s.name == "S041" and s.data == {}
    assert [e.edge_type for e in g.edges if e.edge_type == "generic_connection"] == []
    assert S.sources_of(g, s.node_id) == ["US2601"]
    assert [x.node_id for x in S.samples_from(g, "US2601")] == [s.node_id]
    w = S.properties_of(g, s.node_id, "weight")[0]
    assert w.value == 10 and w.data["units"] == "kg"
    assert S.properties_of(g, s.node_id, "absolute_time_start")[0].value == "2026-12-15"
    assert S.properties_of(g, s.node_id, "planned_analysis")[0].value == "flotation"
    assert any(e.edge_type == "has_author" and e.edge_target == "ER" for e in g.edges)


def test_a40_a_sample_from_the_fill_of_a_cut_two_sources_and_millilitres():
    g = _site()
    s = S.add_sample(g, "S044", sampled_from=["US2605", "USN2604"], volume=(50, "ml"),
                     planned_analysis=["pollen"])
    assert sorted(S.sources_of(g, s.node_id)) == ["US2605", "USN2604"]
    assert S.properties_of(g, s.node_id, "volume")[0].data["units"] == "ml"


def test_a42_the_weight_not_measured_is_said_not_guessed():
    g = _site()
    s = S.add_sample(g, "S046", sampled_from=["US2605"], volume=(2.5, "l"),
                     not_measured=["weight"])
    # the box stays empty — no number is guessed — and the sample says why
    assert S.properties_of(g, s.node_id, "weight") == []
    assert S.properties_of(g, s.node_id, "observations")[0].value == "weight not measured"
    assert S.properties_of(g, s.node_id, "volume")[0].value == 2.5
    with pytest.raises(ValueError):
        S.add_sample(g, "S047", sampled_from=["US2605"], weight=(1, "kg"), not_measured=["weight"])


def test_a41_the_control_sample_joins_the_group_of_another():
    g = _site()
    S.add_sample(g, "S044", sampled_from=["US2605"], sampling_group="G-2604")
    s45 = S.add_sample(g, "S045", sampled_from=["US2606"], control=True)
    assert S.link_to_group_of(g, s45.node_id, "sample_S044") == "G-2604"
    assert {x.name for x in S.samples_in_group(g, "G-2604")} == {"S044", "S045"}
    assert S.is_control(g, s45.node_id) and not S.is_control(g, "sample_S044")
    assert not any(type(n).__name__.endswith("Group") for n in g.nodes)   # no group node


def test_two_planned_analyses_are_two_claims():
    g = _site()
    s = S.add_sample(g, "S042", sampled_from=["US2602"], material="charcoal",
                     planned_analysis=["radiocarbon", {"concept": "https://w3id.org/"
                                       "extendedmatrix/vocab/sample-analysis/anthracology",
                                       "label": "anthracology"}])
    vals = sorted(p.value for p in S.properties_of(g, s.node_id, "planned_analysis"))
    assert vals == ["anthracology", "radiocarbon"]
    keys = {GraphMerger._qualia_key(p) for p in S.properties_of(g, s.node_id, "planned_analysis")}
    assert len(keys) == 2


def test_a_sample_is_not_taken_from_a_hypothesis():
    g = _site()
    g.add_node(StructuralVirtualStratigraphicUnit("USV9", "9"))
    with pytest.raises(KeyError):
        S.add_sample(g, "S099", sampled_from=["USV9"])
    with pytest.raises(ValueError):
        S.add_sample(g, "S098", sampled_from=[])
    # written raw, the datamodel refuses it and the graph says so
    g.add_node(SampleNode("SX", "SX"))
    e = g.add_edge("SX__sampled_from__USV9", "SX", "USV9", "sampled_from")
    assert e.edge_type == "generic_connection"


def test_the_sample_survives_the_em_json_round_trip():
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    g = _site()
    S.add_sample(g, "S043", sampled_from=["US2602"], orientation={"azimuth": 0, "tilt": 0},
                 planned_analysis=["micromorphology"])
    back, _w = parse_emjson(build_emjson(g))
    assert isinstance(back.find_node_by_id("sample_S043"), SampleNode)
    assert S.sources_of(back, "sample_S043") == ["US2602"]


# ── the RDF projection: the taking as an S2 ─────────────────────────────────

def _ttl(g, tmp_path):
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    path = tmp_path / "dm1.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    return path


def test_the_taking_is_written_as_an_s2(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import CRM, CRMSCI, EM, RDFExporter
    g = _site()
    S.add_sample(g, "S044", sampled_from=["US2605", "USN2604"], taken_by=["ER"],
                 taken_on="2026-12-15", volume=(50, "ml"))
    path = _ttl(g, tmp_path)
    rg = rdflib.Graph()
    rg.parse(path, format="turtle")
    ex = RDFExporter(str(tmp_path / "x.ttl"))
    node = lambda nid: ex._node_iri("dm1", nid)  # noqa: E731
    sample, taking = node("sample_S044"), rdflib.URIRef(f"{node('sample_S044')}/taking")
    assert (sample, rdflib.RDF.type, CRMSCI.S13_Sample) in rg
    assert (taking, rdflib.RDF.type, CRMSCI.S2_Sample_Taking) in rg
    assert (taking, CRMSCI.O5_removed, sample) in rg
    assert (taking, CRMSCI.O3_sampled_from, node("US2605")) in rg
    assert (taking, CRMSCI.O3_sampled_from, node("USN2604")) in rg
    assert (taking, CRM.P14_carried_out_by, node("ER")) in rg
    ts = rdflib.URIRef(f"{taking}/time")
    assert (taking, CRM["P4_has_time-span"], ts) in rg
    assert (ts, CRM.P82_at_some_time_within, rdflib.Literal("2026-12-15")) in rg
    assert (sample, EM.sampledFrom, node("US2605")) in rg
    # one taking, not one per source; no P130 fallback for the edge
    assert len(list(rg.subjects(rdflib.RDF.type, CRMSCI.S2_Sample_Taking))) == 1
    assert not list(rg.triples((sample, CRM.P130_shows_features_of, None)))


def test_the_rdf_round_trip_gives_the_sample_back_and_not_the_taking(tmp_path):
    pytest.importorskip("rdflib")
    from s3dgraphy.importer.rdf_importer import import_rdf
    g = _site()
    S.add_sample(g, "S044", sampled_from=["US2605", "USN2604"], taken_by=["ER"],
                 taken_on="2026-12-15", sampling_group="G1")
    graphs, warnings = import_rdf(str(_ttl(g, tmp_path)))
    back = graphs[0]
    assert isinstance(back.find_node_by_id("sample_S044"), SampleNode)
    assert sorted(S.sources_of(back, "sample_S044")) == ["US2605", "USN2604"]
    assert S.sampling_group_of(back, "sample_S044") == "G1"
    assert not [n for n in back.nodes if "taking" in n.node_id]
    assert not [w for w in warnings if "taking" in w]


# ── the find and the bag ────────────────────────────────────────────────────

def test_a31_the_bag_is_a_node_holding_its_counts():
    """Reversed on 23 Dec 2026 (E.D.): four counts and ONE bag node, not four
    counts on the unit."""
    g = _site()
    n_nodes = len([n for n in g.nodes if not isinstance(n, type(None))])
    S.add_count(g, "US2501", "P031", 12, find_class="pottery")
    S.add_count(g, "US2501", "P031", 2, find_class="pottery", find_part="rim")
    S.add_count(g, "US2501", "P031", 1, find_class="pottery", find_part="base")
    S.add_count(g, "US2501", "P031", 9, find_class="pottery", find_part="body")
    rows = S.bag(g, "US2501", "P031")
    assert [(r["find_part"], r["count"]) for r in rows] == [(None, 12), ("base", 1),
                                                           ("body", 9), ("rim", 2)]
    # four PropertyNodes and one bag node
    assert len(g.nodes) == n_nodes + 5
    (bag,) = S.bags_of(g, "US2501")
    keys = {GraphMerger._qualia_key(p) for p in S.properties_of(g, bag.node_id, "finds_count")}
    assert len(keys) == 4
    # the same container, class and part again replace the count
    S.add_count(g, "US2501", "P031", 3, find_class="pottery", find_part="rim")
    assert len(S.properties_of(g, bag.node_id, "finds_count")) == 4
    assert [r["count"] for r in S.bag(g, "US2501", "P031") if r["find_part"] == "rim"] == [3]


def test_a33_animal_bone_counted_and_the_marked_one_out_of_the_bag():
    g = _site()
    S.add_count(g, "US2501", "P033", 3, find_class="animal_bone")
    (row,) = S.bags(g, "US2501")["P033"]
    assert row == {"find_class": "animal_bone", "find_part": None, "count": 3}


def test_a_notable_piece_out_of_the_bag_becomes_an_sf_that_names_its_bag():
    g = _site()
    S.add_count(g, "US2501", "P031", 12, find_class="pottery")
    sf = S.find_out_of_bag(g, "US2501", "P031", "F031", name="F031")
    assert isinstance(sf, SpecialFindUnit)
    assert any(e.edge_type == "is_part_of" and e.edge_source == "F031" and e.edge_target == "US2501"
               for e in g.edges)
    assert S.from_container(g, "F031") == "P031"
    assert "from_container" not in (getattr(sf, "data", None) or {})   # never data
    # since 23 Dec 2026 an edge towards the bag node, not a property
    assert [e.edge_type for e in g.edges if e.edge_source == "F031"] == ["is_part_of", "taken_out_of"]
    assert not [e for e in g.edges if e.edge_type == "generic_connection"]


def test_a34_the_vessel_left_in_situ():
    g = _site()
    g.add_node(SpecialFindUnit("F034", "F034"))
    S.set_recovery_state(g, "F034", "in_situ")
    assert S.properties_of(g, "F034", "recovery_state")[0].value == "in_situ"
    S.set_recovery_state(g, "F034", "lifted")
    assert [p.value for p in S.properties_of(g, "F034", "recovery_state")] == ["lifted"]
    with pytest.raises(ValueError):
        S.set_recovery_state(g, "F034", "redeposited")    # the way it lay is not this
