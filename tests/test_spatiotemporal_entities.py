"""Documents, authors and units are spatiotemporal entities.

Decision (E.D., 10 Oct 2026, «le entità spaziotemporali»): «Documenti, autori e
unità stratigrafiche sono entità spaziotemporali e dovrebbero avere tutto il
potenziale e la formalità delle US: start, end, posizione nel grafo matrix».

The case behind it is Templu Mare: Alexandru Diaconescu, who passed away years
ago, is the author of the 2013 notes (D.05) and of the interpretations read
from them; his life has a start and an end like a unit, said with a decent word
(«scomparso», never «terminato»), and the notes he wrote are after the 2013
campaign they describe.

Defended here: the widened edges (connections 1.6.38), the chronology over the
three classes, the owner labels of the time qualia (em_qualia_types 1.6.9,
translations 1.10), the author drawn as an instance (em_visual_rules 1.6.34),
the profile a client reads to place an entity in the matrix, the round trip.
"""

import json

import pytest

from s3dgraphy import api
from s3dgraphy.graph import Graph
from s3dgraphy.nodes import (DocumentNode, EpochNode, ExtractorNode,
                             PropertyNode, StratigraphicUnit)
from s3dgraphy.nodes.author_node import AuthorAINode, AuthorNode
from s3dgraphy.nodes.group_node import ParadataNodeGroup
from s3dgraphy.spatiotemporal import (is_spatiotemporal, spatiotemporal_classes,
                                      time_label)
from s3dgraphy.tools.datamodel_i18n import qualia_label
from s3dgraphy.nodes.base_node import load_json_mapping


def _templu():
    """SU001 in the Roman epoch; the 2013 campaign report D.12 is after SU001;
    Diaconescu (born 1940s, passed away) wrote D.05, which is after D.12."""
    g = Graph(graph_id="tm")
    g.add_node(EpochNode("EP_ROM", "II A.D.", start_time=100, end_time=199))
    g.add_node(EpochNode("EP_XX", "XX sec", start_time=1900, end_time=2013))
    g.add_node(StratigraphicUnit(node_id="SU001", name="SU001", description=""))
    g.add_edge("e1", "SU001", "EP_ROM", "has_first_epoch")
    g.add_node(DocumentNode("D12", "D.12", description="Cronica 2013"))
    g.add_node(DocumentNode("D05", "D.05", description="Diaconescu 2013"))
    g.add_node(AuthorNode("AD", name="Alexandru Diaconescu", first_name="Alexandru",
                          surname="Diaconescu"))
    for pid, ptype, value, owner in (
            ("P_D12_S", "absolute_time_start", "2014", "D12"),
            ("P_AD_S", "absolute_time_start", "1950", "AD"),
            ("P_AD_E", "absolute_time_end", "2019", "AD")):
        g.add_node(PropertyNode(node_id=pid, name=ptype, property_type=ptype,
                                value=value, description=""))
        g.add_edge(f"hp_{pid}", owner, pid, "has_property")
    g.add_edge("s1", "D12", "SU001", "is_after")
    g.add_edge("s2", "D05", "D12", "has_same_time")
    g.add_edge("a1", "D05", "AD", "has_author")
    g.add_edge("ep_ad", "AD", "EP_XX", "has_first_epoch")
    g.add_edge("ep_d05", "D05", "EP_XX", "has_first_epoch")
    return g


# ── 1 · the datamodel says it ────────────────────────────────────────────────

def test_the_datamodel_names_the_three_classes():
    dm = load_json_mapping("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.108"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.);   1.6.68 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà, la posizione ricavata);1.6.67 dal 8 dic 2026 (MICRO-PT16: i punti quota dall'import mappato, spot_height allargato); 1.6.66 dal 8 dic 2026 (MICRO-PT14: refers_to); 1.6.65 dal 8 dic 2026 (MICRO-PT13: le origini dei parametri, la carta degli interri, la campagna di carotaggio); 1.6.64 dal 8 dic 2026 (MICRO-PT12: la regione del punto quota, spot_height, collar_elevation, interpolation); 1.6.63 dal 7 dic 2026 (MICRO-PT10: la scala insediamento); 1.6.62 dal 7 dic 2026 (MICRO-PT6: la scala regione); 1.6.61 dal 6 dic 2026 (MICRO-PT3: varietà e variante nel ruolo del pattern); 1.6.60 dal 5 dic 2026 (MICRO-PT2: il ruolo del pattern, FunctionalUnitNodeGroup data.pattern_role); 1.6.59 dal 4 dic 2026 (MICRO-RS1: l'RM senza indirizzo proprio, ResourceNode data.master_confirmed); 1.6.58 dal 4 dic 2026 (MICRO il colore letto umido o asciutto: PropertyNode data.reading_condition); 1.6.57 MICRO pyArchInit seguito (source_code for every unit); 1.6.56 the proxy not drawn yet (MICRO-LG12, 23 Nov); 1.6.55 units without a number (MICRO-LG11, 23 Nov); 1.6.54 the doubtful start of an obliteration (MICRO-LG6, 22 Nov); 1.6.53 the windows of visibility (MICRO-LG4, 22 Nov); 1.6.52 the functional unit in time: declared life, scale, dated properties (MICRO-LG2, 21 Nov); 1.6.51 the declared combiners, data.combiner and the computed value (18 Nov); 1.6.50 the surface, the elevation of a point, one extractor per canonical point (18 Nov); 1.6.49 the term of a controlled field, PropertyNode.properties.concept widened (18 Nov); 1.6.48 the definition is the property, acquired / valid_until (17 Nov); 1.6.47 the acts of documentation, the record status, the sheet sign (17 Nov); 1.6.46 the implicit members, the media role, the catalogue (14 Nov); 1.6.45 the act time of extractors and combiners (14 Nov); 1.6.44 the criterion of RM, RMDoc, RMSF (13 Nov); 1.6.43 the operational levels and the footprints of saggi and cuts (12 Nov); 1.6.42 the two kinds of master (6 Nov); 1.6.41 the units of the Landscape Graph (6 Nov); 1.6.40 the base GIS formats and the landscape surface (6 Nov); 1.6.39 the site and the GIS layer (30 Oct); 1.6.38 the frame of a file (25 Oct); 1.6.27 introduced them; 1.6.36 the end of a unit typed (23 Oct); 1.6.37 periodizations (24 Oct)
    # 1.6.41: the units of the Landscape Graph, through their parent
    assert spatiotemporal_classes() == ("StratigraphicNode", "DocumentNode", "AuthorNode",
                                        "LandscapeUnitNode")


@pytest.mark.parametrize("edge,src,tgt", [
    ("has_property", "author", "property"),
    ("has_property", "author_ai", "property"),
    ("has_first_epoch", "author", "EpochNode"),
    ("survive_in_epoch", "document", "EpochNode"),
    ("survive_in_epoch", "author", "EpochNode"),
    ("is_after", "document", "US"),
    ("is_after", "US", "document"),
    ("is_after", "author", "document"),
    ("has_same_time", "document", "author"),
    ("is_in_activity", "author", "ActivityNodeGroup"),
])
def test_the_temporal_edges_admit_documents_and_authors(edge, src, tgt):
    assert Graph.validate_connection(src, tgt, edge), (edge, src, tgt)


@pytest.mark.parametrize("edge", ["overlies", "cuts", "fills", "abuts", "is_part_of",
                                  "changed_from"])
def test_matter_stays_between_units(edge):
    """A person does not cover a layer: the physical relations and containment
    are not widened."""
    for src, tgt in (("document", "US"), ("author", "US"), ("US", "author")):
        assert not Graph.validate_connection(src, tgt, edge), (edge, src, tgt)


def test_the_edges_are_added_without_warnings():
    g = _templu()
    assert not [w for w in g.warnings if "not allowed" in w], g.warnings
    assert {e.edge_type for e in g.edges} >= {"is_after", "has_same_time",
                                              "has_property", "has_first_epoch"}


# ── 2 · the chronology dates the three ───────────────────────────────────────

def test_documents_and_authors_are_dated_like_units():
    chron = _templu().chronology()
    # written
    assert chron["AD"]["start"] == 1950 and chron["AD"]["start_rule"] == "written"
    assert chron["AD"]["end"] == 2019 and chron["AD"]["end_rule"] == "written"
    assert chron["D12"]["start"] == 2014 and chron["D12"]["start_rule"] == "written"
    # epoch
    assert chron["D05"]["end"] == 2013 and chron["D05"]["end_rule"] == "epoch"
    # tpq along is_after: the report is after the unit it reports
    assert chron["SU001"]["start"] == 100
    d12 = chron["D12"]
    assert d12["start_source"] == "P_D12_S"


def test_a_document_after_a_unit_takes_its_terminus_post_quem():
    g = Graph(graph_id="tpq")
    g.add_node(EpochNode("EP", "ep", start_time=300, end_time=400))
    g.add_node(StratigraphicUnit(node_id="US1", name="US1", description=""))
    g.add_edge("e", "US1", "EP", "has_first_epoch")
    g.add_node(DocumentNode("D1", "D.1"))
    g.add_edge("s", "D1", "US1", "is_after")
    chron = g.chronology()
    assert chron["D1"]["start"] == 300
    assert chron["D1"]["start_rule"] == "tpq"
    assert chron["D1"]["start_source"] == "US1"
    assert chron["D1"]["start_relation"] == "is_after"


def test_a_paradox_on_a_person_is_reported_not_overwritten():
    """An author written as born in 1950 cannot be after a unit that starts in
    1980: the written date stays, the warning says so (Hard policy)."""
    g = _templu()
    g.add_node(EpochNode("EP_N", "late", start_time=1980, end_time=1990))
    g.add_node(StratigraphicUnit(node_id="US9", name="US9", description=""))
    g.add_edge("e9", "US9", "EP_N", "has_first_epoch")
    g.add_edge("s9", "AD", "US9", "is_after")
    sink = []
    chron = g.chronology(warnings=sink)
    assert chron["AD"]["start"] == 1950
    assert any("Alexandru Diaconescu" in w and "paradox" in w for w in sink), sink


# ── 3 · the words ────────────────────────────────────────────────────────────

def test_a_person_is_born_and_passes_away():
    assert qualia_label("absolute_time_start", "it", owner="author") == "Data di nascita"
    assert qualia_label("absolute_time_end", "it", owner="author") == "Data di scomparsa"
    assert qualia_label("absolute_time_end", "en", owner="author") == "Date of death"
    assert "termin" not in qualia_label("absolute_time_end", "it", owner="author").lower()


def test_a_model_is_released_and_retired():
    assert qualia_label("absolute_time_start", "en", owner="author_ai") == "Release date"
    assert qualia_label("absolute_time_end", "en", owner="author_ai") == "Retirement date"


def test_a_unit_keeps_its_own_words():
    assert qualia_label("absolute_time_end", "it") == "Data di fine"
    assert qualia_label("absolute_time_end", "it", owner="US") == "Data di fine"
    assert time_label("absolute_time_end", StratigraphicUnit(node_id="u", name="u",
                                                             description=""), "it") == "Data di fine"


def test_the_label_reads_the_node_itself():
    ad = AuthorNode("AD", name="Alexandru Diaconescu")
    assert time_label("absolute_time_end", ad, "it") == "Data di scomparsa"
    bot = AuthorAINode("AI1", name="AI.01")
    assert time_label("absolute_time_start", bot, "it") == "Data di rilascio"


def test_the_owner_names_come_from_the_qualia_file():
    q = load_json_mapping("em_qualia_types.json")
    assert q["metadata"]["version"] == "1.6.41"  # 1.6.26 MICRO-PT21 (scope unit | act); 1.6.25 MICRO-PT18;  # 1.6.24 dal 8 dic 2026 (MICRO-PT12: palaeosurface); 1.6.23 dal 7 dic 2026 (MICRO-PT7: footprint sul pattern, il POINT); 1.6.22 dal 4 dic 2026 (MICRO il colore letto umido o asciutto: color.reading_condition); 1.6.21 proxy_status to_refine (MICRO-PX1c, 23 Nov); 1.6.20 proxy_status (MICRO-LG12, 23 Nov); 1.6.19 the layer that obliterates (MICRO-LG8, 22 Nov); 1.6.18 observation, a record of its own (MICRO-LG7, 22 Nov); 1.6.17 obliteration replaces visibility (MICRO-LG6, 22 Nov); 1.6.16 visibility: propagation, time vs stratigraphy (MICRO-LG5, 22 Nov); 1.6.15 property name visibility (MICRO-LG4, 22 Nov); 1.6.14 property names use and phase (MICRO-LG2, 21 Nov); 1.6.13 the definition is the property, the alias withdrawn (17 Nov); 1.6.12 interpretation, definition its alias (17 Nov); 1.6.11 who carries a footprint (12 Nov); 1.6.10 footprint (30 Oct)
    t = load_json_mapping("datamodel_translations.json")
    assert t["version"] == "1.53"  #  1.38 dal 20 dic 2026 (MICRO-PT88: node_elements.research_question, la domanda dello studio EN + IT);  1.34 dal 12 dic 2026 (MICRO-PT46: is_referred_to_by); 1.33 dal 12 dic 2026 (MICRO-PT45: CommunityNode, had_target, identified_with, frasi di regards_as_origin); 1.32 dal 12 dic 2026 (MICRO-PT42: HC10, HC12, archi HDT-O EN + IT);  1.31 dal 11 dic 2026 (MICRO-PT40: ui_phrase di is_in_functional_unit EN + IT); 1.30 dal 8 dic 2026 (MICRO-PT13: dtc_kinds map_algebra, coring); 1.29 palaeosurface, interpolation (MICRO-PT12, 8 Dec); 1.28 dtc_kinds audio_recording, microphone (MICRO la voce è un atto, 1 Dec); 1.27 proxy_status value_to_refine (MICRO-PX1c, 23 Nov); 1.26 property_names.proxy_status (MICRO-LG12, 23 Nov); 1.25 node_elements.unnumbered (MICRO-LG11, 23 Nov); 1.24 obliteration scope note (MICRO-LG8, 22 Nov); 1.23 is_after phrase, observation (MICRO-LG7, 22 Nov); 1.22 obliteration texts EN + IT (MICRO-LG6, 22 Nov); 1.21 visibility texts EN + IT (MICRO-LG5, 22 Nov); 1.20 visibility: label, texts, values (MICRO-LG4, 22 Nov); 1.19 description and scope_note of changed_from (MICRO-LG3, 22 Nov); 1.18 is_observed_in, property_names use and phase (MICRO-LG2, 21 Nov); 1.17 property_names.interpretation; 1.16 master_kinds; 1.10 introduced them; 1.11 study_took_place_at; 1.14 end_reasons; 1.15 horizons
    assert t["qualia"]["absolute_time_end"]["label_author"]["en"] == "Date of death"


# ── 4 · the place in the matrix ──────────────────────────────────────────────

def test_the_three_are_spatiotemporal_and_the_rest_is_not():
    g = _templu()
    for nid in ("SU001", "D12", "AD"):
        assert is_spatiotemporal(g.find_node_by_id(nid)), nid
    assert is_spatiotemporal(AuthorAINode("x", name="AI.01"))
    assert not is_spatiotemporal(g.find_node_by_id("P_AD_S"))
    assert not is_spatiotemporal(g.find_node_by_id("EP_ROM"))


def test_the_profile_places_an_author_in_the_matrix():
    g = _templu()
    p = api.spatiotemporal_profile(g, "AD")
    assert p["node_type"] == "author"
    assert (p["start"], p["end"]) == (1950, 2019)
    assert p["first_epoch"] == "EP_XX" and p["epochs"] == ["EP_XX"]
    d12 = api.spatiotemporal_profile(g, "D12")
    assert d12["after"] == ["SU001"]
    assert d12["same_time"] == ["D05"]
    su = api.spatiotemporal_profile(g, "SU001")
    assert su["before"] == ["D12"]
    assert api.spatiotemporal_profile(g, "P_AD_S") is None
    assert api.spatiotemporal_profile(g, "nope") is None


# ── 5 · the author as an instance (a view) ───────────────────────────────────

def _group_reading_d05():
    g = _templu()
    g.add_node(ParadataNodeGroup("PD", "USV104_PD"))
    g.add_node(ExtractorNode("X1", "D.05.05", description="modulo di 15 piedi"))
    g.add_edge("x1", "X1", "D05", "extracted_from")
    g.add_edge("x2", "X1", "AD", "has_author")
    g.add_edge("m1", "X1", "PD", "is_in_paradata_nodegroup")
    return g


def test_the_author_of_a_reading_is_drawn_in_the_group():
    g = _group_reading_d05()
    recs = {r["kind"]: r for r in api.view_instances(g, "PD")}
    assert set(recs) == {"document", "author"}
    a = recs["author"]
    assert a["master"] == "AD" and a["id"] == "AD##PD"
    assert a["owner"] == "EP_XX" and a["owner_kind"] == "epoch"
    assert a["readers"] == ["X1"]


def test_an_author_member_of_the_group_is_not_drawn_twice():
    g = _group_reading_d05()
    g.add_edge("m2", "AD", "PD", "is_in_paradata_nodegroup")
    kinds = [r["kind"] for r in api.view_instances(g, "PD")]
    assert "author" not in kinds


def test_the_instance_writes_nothing():
    g = _group_reading_d05()
    before = (len(g.nodes), len(g.edges))
    api.view_instances(g, "PD")
    assert (len(g.nodes), len(g.edges)) == before


# ── 5b · the master in the epoch of its date (E.D., 11 Oct 2026) ──────────────
# «Un autore ha un master che sta nell'epoca della sua data: absolute_time_start
# se c'è, altrimenti absolute_time_end, altrimenti has_first_epoch.»

def _diaconescu(start=None, end="2021", declared=None):
    g = Graph(graph_id="tm")
    g.add_node(EpochNode("EP_ROM", "II A.D.", start_time=100, end_time=199))
    g.add_node(EpochNode("EP_POST", "Post antiquity", start_time=200, end_time=1800))
    g.add_node(EpochNode("EP_XX", "XX sec", start_time=1801, end_time=2013))
    g.add_node(AuthorNode("AD", name="Alexandru Diaconescu", first_name="Alexandru",
                          surname="Diaconescu"))
    for pid, ptype, value in (("P_S", "absolute_time_start", start),
                              ("P_E", "absolute_time_end", end)):
        if value is None:
            continue
        g.add_node(PropertyNode(node_id=pid, name=ptype, property_type=ptype,
                                value=value, description=""))
        g.add_edge(f"hp_{pid}", "AD", pid, "has_property")
    if declared:
        g.add_edge("ep", "AD", declared, "has_first_epoch")
    return g


def test_the_start_decides_the_epoch():
    assert api.entity_epoch(_diaconescu(start="1950"), "AD") == "EP_XX"


def test_without_a_start_the_end_decides():
    assert api.entity_epoch(_diaconescu(end="1700"), "AD") == "EP_POST"


def test_a_date_beats_the_declared_epoch():
    assert api.entity_epoch(_diaconescu(start="150", declared="EP_XX"), "AD") == "EP_ROM"


def test_a_date_out_of_every_epoch_keeps_the_declared_one():
    assert api.entity_epoch(_diaconescu(end="2021", declared="EP_POST"), "AD") == "EP_POST"


def test_a_date_out_of_every_epoch_without_one_goes_to_the_nearest():
    """Templu Mare: Diaconescu passed away in 2021, «XX sec» ends in 2013."""
    assert api.entity_epoch(_diaconescu(end="2021-09-28"), "AD") == "EP_XX"


def test_no_date_and_no_epoch_is_nowhere():
    assert api.entity_epoch(_diaconescu(end=None), "AD") is None
    assert api.entity_epoch(_diaconescu(end=None, declared="EP_ROM"), "AD") == "EP_ROM"
    assert api.entity_epoch(_diaconescu(), "EP_XX") is None
    assert api.entity_epoch(_diaconescu(), "nope") is None


def test_the_instance_badge_is_the_epoch_of_the_date():
    g = _diaconescu(end="2021")
    g.add_node(ParadataNodeGroup("PD", "USV104_PD"))
    g.add_node(ExtractorNode("X1", "D.05.05", description="modulo di 15 piedi"))
    g.add_edge("x2", "X1", "AD", "has_author")
    g.add_edge("m1", "X1", "PD", "is_in_paradata_nodegroup")
    (a,) = api.view_instances(g, "PD")
    assert (a["kind"], a["owner"], a["owner_kind"], a["owner_name"]) == \
        ("author", "EP_XX", "epoch", "XX sec")


# ── 6 · the round trip ───────────────────────────────────────────────────────

def test_an_author_with_a_life_survives_em_json(tmp_path):
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    g = _templu()
    doc = build_emjson(g)
    g2, warnings = parse_emjson(json.loads(json.dumps(doc)))
    assert not [w for w in warnings if "not allowed" in w], warnings
    chron = g2.chronology()
    assert (chron["AD"]["start"], chron["AD"]["end"]) == (1950, 2019)
    assert {(e.edge_source, e.edge_type, e.edge_target) for e in g2.edges} >= {
        ("D12", "is_after", "SU001"), ("AD", "has_first_epoch", "EP_XX"),
        ("AD", "has_property", "P_AD_E")}
