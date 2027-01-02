"""MICRO-PT45 · HDT-O: the official namespace, the group, the identification,
the glyphs of the valuation.

E.D., 12 Dec 2026 (answers to the questions of the report of MICRO-PT42):

* d.1 — the hdto: prefix is the namespace HDT-O v1.1 publishes,
  ``http://isl.ics.forth.gr/ontology/echoes/``; no migration (no HDT-O triple
  had been published with the placeholder);
* d.2 — a node for the group or the community (crm:E74 Group) beside the
  author: HP12 regards as origin and HP13 had target reach it;
* d.3 — an HC1 that comes from outside is IDENTIFIED with a work: an
  attribution with its author and its date (em:Assertion), never owl:sameAs;
  its valuations crown the work;
* d.4 — the glyphs of HC10 and HC12 and the crown: drafts from the HC1 façade.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from s3dgraphy import heritage as H
from s3dgraphy.graph import Graph
from s3dgraphy.nodes import AuthorNode, CommunityNode, HeritageEntityNode
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "src" / "s3dgraphy" / "JSON_config"
ECHOES = "http://ontology.culturalheritagecloud.eu/hdto/"  # MICRO-PT77 (FORTH's is now a read alias)
PLACEHOLDER = "w3id.org/hdto"


def _json(name):
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


def _edge(g, s, t, et):
    e = g.add_edge(f"{s}__{et}__{t}", s, t, et)
    assert e.edge_type == et, (s, t, et, e.edge_type)       # not degraded
    return e


def _venus():
    """The Temple of Venus: a work of the graph with one unit; an entry of the
    ECCCH catalogue (HC1 from outside) identified with it by a researcher in
    2026 on a document; a UNESCO-like institutional valuation of the HC1,
    regarding as origin the people of Rome and addressed to the nations; a
    researcher's proposal on a second work, Porticus."""
    g = Graph("venus")
    g.add_node(FunctionalUnitNodeGroup("W", "Tempio di Venere e Roma"))
    g.add_node(FunctionalUnitNodeGroup("P", "Porticus"))
    g.add_node(StratigraphicUnit("US1", "US1"))
    _edge(g, "US1", "W", "is_in_functional_unit")
    g.add_node(HeritageEntityNode("ECCCH_42", "Temple of Venus and Roma (ECCCH)"))
    g.add_node(AuthorNode("A", name="Emanuel", surname="Demetrescu"))
    g.add_node(DocumentNode("D", "Scheda di identificazione"))
    H.add_community(g, "Popolazione di Roma", node_id="ROMA")
    H.add_community(g, "Le nazioni della Convenzione", node_id="NAZ")
    H.identify_with_work(g, "ECCCH_42", "W", author="A", date="2026", source="D")
    H.add_valuation(g, "ECCCH_42", kind="institution", start=1980, node_id="V1",
                    name="Iscrizione nella lista", origin=["ROMA"], target_groups=["NAZ"])
    H.add_valuation(g, "P", kind="researcher", start=2026, node_id="V2", name="Proposta")
    return g


# ── d.1 · the namespace ──────────────────────────────────────────────────────

def test_the_hdto_namespace_is_the_published_one():
    from s3dgraphy.exporter.rdf_exporter import HDTO, PREFIX_MAP
    assert str(HDTO) == ECHOES
    assert str(PREFIX_MAP["hdto"]) == ECHOES
    for f in ("hdto_extension.ttl", "em.ttl", "s3Dgraphy_node_datamodel.json",
              "s3Dgraphy_connections_datamodel.json"):
        text = (CONFIG / f).read_text(encoding="utf-8")
        assert f"<{ECHOES}>" in text or ECHOES in text, f
    for f in ("hdto_extension.ttl", "em.ttl"):
        text = (CONFIG / f).read_text(encoding="utf-8")
        assert f"@prefix hdto:      <{ECHOES}> ." in text, f
    # the placeholder is gone from every source of truth and from the fixtures
    # (it survives only as history in the notes of the datamodels and of the ttl)
    assert PLACEHOLDER not in (ROOT / "src" / "s3dgraphy" / "exporter" / "rdf_exporter.py").read_text()
    for fx in (ROOT / "tests" / "fixtures" / "vitruvio").glob("*.ttl"):
        assert PLACEHOLDER not in fx.read_text(encoding="utf-8"), fx.name
    hdto = (CONFIG / "hdto_extension.ttl").read_text(encoding="utf-8")
    assert "Namespace placeholder" not in hdto and "is a placeholder pending" not in hdto


def test_the_ttl_parse_and_the_terms_have_v11_local_names():
    rdflib = pytest.importorskip("rdflib")
    g = rdflib.Graph()
    g.parse(str(CONFIG / "hdto_extension.ttl"))
    E = rdflib.Namespace(ECHOES)
    R = rdflib.RDF
    OWL = rdflib.OWL
    for term in ("HP12_regards_as_origin", "HP13_had_target", "HP14_values",
                 "HP16_initiated", "HP17_terminated", "HP26_studied_specifically"):
        assert (E[term], R.type, OWL.ObjectProperty) in g, term
    CRM = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    assert (E.HP13_had_target, rdflib.RDFS.range, CRM.E74_Group) in g


# ── d.2 · the group ──────────────────────────────────────────────────────────

def test_the_datamodel_declares_the_community_beside_the_author():
    dm = _json("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.120"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode);1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50
    c = dm["rights_nodes"]["CommunityNode"]
    assert c["mapping"]["cidoc"] == "E74 Group"
    assert set(c["properties"]) == {"name", "description"}      # no field of its own
    assert "AuthorNode" in dm["rights_nodes"]
    assert CommunityNode("c").node_type == "community"


def test_hp12_and_hp13_reach_the_group_not_the_author():
    c = _json("s3Dgraphy_connections_datamodel.json")
    assert c["s3Dgraphy_connections_model_version"] == "1.6.105"
    et = c["edge_types"]
    for k, iri, rev in (("regards_as_origin", "hdto:HP12_regards_as_origin", "is_regarded_as_origin_by"),
                        ("had_target", "hdto:HP13_had_target", "was_community_for")):
        assert et[k]["mapping"]["cidoc"] == iri, k
        assert et[k]["allowed_connections"] == {"source": ["HeritageValuationNode"],
                                                "target": ["CommunityNode"]}, k
        assert et[k]["reverse"]["name"] == rev, k
        assert set(et[k]["ui_phrase"]) == {"as_source", "as_target"}, k
    assert et["regards_as_origin"]["allowed_connections"]["target"] != ["AuthorNode"]
    g = _venus()
    bad = g.add_edge("bad", "V1", "A", "regards_as_origin")     # a person is not a group
    assert bad.edge_type != "regards_as_origin"


def test_the_writer_puts_the_groups_on_the_valuation():
    g = _venus()
    out = {(e.edge_type, e.edge_target) for e in g.edges if e.edge_source == "V1"}
    assert ("regards_as_origin", "ROMA") in out and ("had_target", "NAZ") in out
    with pytest.raises(KeyError):
        H.add_valuation(g, "W", kind="community", origin=["A"])  # an author is not a community


# ── d.3 · the identification ─────────────────────────────────────────────────

def test_the_identification_is_an_attribution_with_author_and_date():
    c = _json("s3Dgraphy_connections_datamodel.json")
    iw = c["edge_types"]["identified_with"]
    # the rule only (PT98 wrote a «_note» beside it: never a series)
    assert {k: v for k, v in iw["allowed_connections"].items() if not k.startswith("_")} == {"source": ["HeritageEntityNode"],
                                         "target": ["FunctionalUnitNodeGroup", "SpecialFindUnit",
                                                    "ReusedSpecialFind"]}  # PT72: the movable object
    assert iw["mapping"]["cidoc"] == "em:identifiedWith"
    assert "sameAs" not in iw["mapping"]["cidoc"]
    assert set(iw["attributes"]) == {"author", "date", "source"}
    rule = c["declared_source_assertion"]
    assert rule["author"] == "crm:P14_carried_out_by" and rule["date"] == "crm:P4_has_time-span"
    also = [a for a in rule["also"] if "identified_with" in a["edges"]]
    assert also and also[0]["always"] is True
    ident = H.identifications(_venus())
    assert ident == [{"entity": "ECCCH_42", "work": "W", "edge": "ECCCH_42__identified_with__W",
                      "author": "A", "date": "2026", "source": "D"}]


def test_the_valuations_of_the_identified_hc1_crown_the_work():
    g = _venus()
    crowned = {c["work"]: c for c in H.crowned_works(g)}
    assert set(crowned) == {"W", "P"}
    w = crowned["W"]
    assert w["identified"] == ["ECCCH_42"] and w["in_force"] == ["V1"]
    assert w["valuations"][0]["via"] == "ECCCH_42" and w["valuations"][0]["kind"] == "institution"
    assert "via" not in crowned["P"]["valuations"][0]
    assert H.is_crowned(g, "W")
    # without the identification the work is not crowned
    g.edges = [e for e in g.edges if e.edge_type != "identified_with"]
    g._ids_stale = True
    assert not H.is_crowned(g, "W")


def test_the_identification_drawn_from_the_work_counts_too():
    g = _venus()
    g.edges = [e for e in g.edges if e.edge_type != "identified_with"]
    g._ids_stale = True
    _edge(g, "W", "ECCCH_42", "has_identified_heritage_entity")
    assert H.identified_entities(g, "W") == ["ECCCH_42"]
    assert H.is_crowned(g, "W")


def test_the_slice_of_the_work_holds_the_identified_hc1_and_its_valuation():
    sl = H.hdt_slice(_venus(), "W")
    assert sl["identified"] == ["ECCCH_42"]
    assert "V1" in sl["valuations"]
    for nid in ("ECCCH_42", "V1", "A", "D", "ROMA", "NAZ"):
        assert nid in sl["nodes"], nid
    assert "V2" not in sl["nodes"]                       # the other work's


def test_coherence_warns_an_identification_without_author():
    g = _venus()
    assert H.heritage_coherence(g)["identifications_without_author"] == []
    g.add_node(HeritageEntityNode("ECCCH_7", "Porticus (ECCCH)"))
    H.identify_with_work(g, "ECCCH_7", "P")
    coh = H.heritage_coherence(g, lang="it")
    assert coh["identifications_without_author"] == ["ECCCH_7__identified_with__P"]
    assert any("non dice chi la afferma" in w for w in coh["warnings"])


def test_the_writer_refuses_what_is_not_an_hc1_or_a_work():
    g = _venus()
    with pytest.raises(KeyError):
        H.identify_with_work(g, "US1", "W")
    with pytest.raises(KeyError):
        H.identify_with_work(g, "ECCCH_42", "US1")


# ── RDF ──────────────────────────────────────────────────────────────────────

def test_the_rdf_restates_the_identification_as_an_assertion(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import EM, HDTO, RDFExporter
    g = _venus()
    path = tmp_path / "venus.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    text = path.read_text(encoding="utf-8")
    assert ECHOES in text and PLACEHOLDER not in text
    rg = rdflib.Graph()
    rg.parse(str(path), format="turtle")
    ex = RDFExporter(str(tmp_path / "x.ttl"))
    node = lambda nid: ex._node_iri("venus", nid)  # noqa: E731
    CRM = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    OWL = rdflib.OWL
    hc1, work = node("ECCCH_42"), node("W")
    assert (hc1, EM.identifiedWith, work) in rg
    assert (hc1, OWL.sameAs, work) not in rg
    asts = list(rg.subjects(CRM.P140_assigned_attribute_to, hc1))
    assert len(asts) == 1
    a = asts[0]
    assert (a, rdflib.RDF.type, EM.Assertion) in rg
    assert (a, CRM.P141_assigned, work) in rg
    assert (a, CRM.P177_assigned_property_of_type, EM.identifiedWith) in rg
    assert (a, CRM.P14_carried_out_by, node("A")) in rg
    assert (a, CRM.P70i_is_documented_in, node("D")) in rg
    ts = rg.value(a, CRM["P4_has_time-span"])
    assert ts is not None and str(rg.value(ts, CRM.P82_at_some_time_within)) == "2026"
    # the groups of the valuation (HP12, HP13) and the group is an E74
    assert (node("V1"), HDTO.HP12_regards_as_origin, node("ROMA")) in rg
    assert (node("V1"), HDTO.HP13_had_target, node("NAZ")) in rg
    assert (node("ROMA"), rdflib.RDF.type, CRM.E74_Group) in rg


def test_an_identification_without_attributes_is_still_an_assertion(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import EM, RDFExporter
    g = _venus()
    g.add_node(HeritageEntityNode("ECCCH_7", "Porticus (ECCCH)"))
    H.identify_with_work(g, "ECCCH_7", "P")
    path = tmp_path / "p.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    rg = rdflib.Graph()
    rg.parse(str(path), format="turtle")
    CRM = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    hc1 = [s for s in rg.subjects(EM.identifiedWith, None) if str(s).endswith("ECCCH_7")]
    assert hc1 and list(rg.subjects(CRM.P140_assigned_attribute_to, hc1[0]))


def test_the_rdf_round_trip_keeps_who_and_when(tmp_path):
    pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    path = tmp_path / "venus.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(_venus())
    back = RDFImporter().parse(str(path))[0]
    ids = [e for e in back.edges if e.edge_type in ("identified_with", "has_identified_heritage_entity")]
    assert len(ids) == 1
    assert ids[0].attributes.get("author") == "A"
    assert ids[0].attributes.get("date") == "2026"
    assert ids[0].attributes.get("source") == "D"
    assert isinstance(back.find_node_by_id("ROMA"), CommunityNode)
    assert {c["work"] for c in H.crowned_works(back)} == {"W", "P"}


def test_the_hdt_of_the_identified_work_carries_its_hc1(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import EM, HDTO, RDFExporter, export_hdt_to_rdf
    path = export_hdt_to_rdf(_venus(), "W", str(tmp_path / "w.trig"), format="trig")
    text = pathlib.Path(path).read_text(encoding="utf-8")
    assert ECHOES in text and PLACEHOLDER not in text
    ds = rdflib.Dataset()
    ds.parse(path, format="trig")
    ex = RDFExporter(str(tmp_path / "x.ttl"))
    ctx = ds.graph(ex.hdt_slice_iri("venus", "W"))
    node = lambda nid: ex._node_iri("venus", nid)  # noqa: E731
    assert (node("W"), rdflib.RDF.type, HDTO.HC1_Heritage_Entity) in ctx
    assert (node("ECCCH_42"), EM.identifiedWith, node("W")) in ctx
    assert (node("V1"), HDTO.HP14_values, node("ECCCH_42")) in ctx


def test_the_em_json_round_trip_keeps_the_community_and_the_attribution():
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    back, _w = parse_emjson(build_emjson(_venus()))
    assert isinstance(back.find_node_by_id("NAZ"), CommunityNode)
    e = back.find_edge_by_id("ECCCH_42__identified_with__W")
    assert e is not None and e.attributes.get("author") == "A" and e.attributes.get("date") == "2026"
    assert H.is_crowned(back, "W")


# ── d.4 · the glyphs ─────────────────────────────────────────────────────────

def test_the_glyphs_are_drawn_from_the_hc1_facade():
    """PT45 drew them as drafts; PT48 (E.D., 12 Dec 2026) approved all but the
    crown «in attesa», redrawn as an outline and still a draft
    (tests/test_pt48_glifi_approvati_corona_chiara.py)."""
    vr = _json("em_visual_rules.json")
    assert vr["version"] in ("1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "1.6.65" in vr["_changelog"]
    gl = vr["2d_glyphs"]
    for key, src, draft in (("heritage_valuation", "hdto/heritage_valuation.svg", False),
                            ("heritage_valuation:pending", "hdto/heritage_valuation_proposal.svg", False),
                            ("heritage_declaration", "hdto/heritage_declaration.svg", False),
                            ("community", "2D/community.svg", False),
                            ("crown", "hdto/crown.svg", False),
                            ("crown:pending", "hdto/crown_pending.svg", False)):   # PT50: approved, renamed
        assert bool(gl[key].get("draft")) is draft and gl[key]["source"].endswith(src), key
        assert ("BOZZA" in (CONFIG / gl[key]["source"]).read_text(encoding="utf-8")) is draft, key
    # the HC1 family: the same ink and grey as the façade, no other colour
    hc1 = {(l.get("fill") or l.get("stroke")) for l in gl["heritage_entity"]["layers"]}
    for key in ("heritage_valuation", "heritage_valuation:pending", "heritage_declaration",
                "crown", "crown:pending"):
        cols = {(l.get("fill") or l.get("stroke")) for l in gl[key]["layers"]}
        assert cols <= hc1, (key, cols - hc1)
    # the pediment of the façade is in each of them (same triangle, scaled)
    t = vr["2d_render_glyph_types"]
    assert {"heritage_valuation", "heritage_declaration", "community"} <= set(t["types"])
    # PT50 (visual rules 1.6.67): a valuation of no stated kind takes the dashed plate too
    assert t["variant_glyphs"]["heritage_valuation:pending"]["when"] == [{"data.valuation_kind": ["researcher"]},
                                                                           {"data.valuation_kind": [""]}]
    crown = vr["render_modes"]["work_crown"]
    assert crown["full_when_any_kind"] == ["community", "institution"]
