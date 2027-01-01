"""MICRO-PT46 · the literature of a study and of a work, inherited; the works
inside an areal.

E.D., 12 Dec 2026 (design table of the Study setup desk, ~10:30 and ~10:45):

* an entry of a bibliography is the DocumentNode that exists, typed
  ``publication`` (em_document_types 2.3, Getty AAT 300111999);
* the bond of the LITERATURE (``is_referred_to_by``, CIDOC P67i) is distinct
  from the chain of the paradata; its ANNOTATION is on the edge;
* the study cites (same edge) and produces (HP25, now to a document too);
* the inheritance is COMPUTED (the temple inherits the town's, the town the
  province's), and the cascading view goes from the province to the temple;
* the works inside an areal, «dentro / a cavallo», and the proposals of
  nesting by area, never written.

Every graph here is SYNTHETIC.
"""
from __future__ import annotations

import json
import pathlib

import pytest

from s3dgraphy import bibliography as B
from s3dgraphy import functional_units as FU
from s3dgraphy import heritage as H
from s3dgraphy import pattern_representation as PR
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.nodes.study_node import StudyNode

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "src" / "s3dgraphy" / "JSON_config"
IRI = "<http://www.opengis.net/def/crs/EPSG/0/3844>"
AAT_PUBLICATION = "http://vocab.getty.edu/aat/300111999"


def _json(name):
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


def _square(x0, y0, x1, y1):
    return f"{IRI} POLYGON (({x0} {y0}, {x1} {y0}, {x1} {y1}, {x0} {y1}, {x0} {y0}))"


def _minimal():
    """One work, one publication cited with a note."""
    g = Graph("pt46min")
    g.add_node(FunctionalUnitNodeGroup("W", "Villa", scale="complex"))
    d = B.add_publication(g, "Rossi 2001", url="https://doi.org/10.1000/rossi", node_id="P")
    B.cite(g, "W", d, annotation="La pianta della villa.")
    return g


def _dacia():
    """Dacia (region) ⊃ Sarmizegetusa (settlement) ⊃ Tempio (building), each
    with an areal or a point in EPSG:3844; the same publication (Diaconescu
    2004) annotated differently on the town and on the temple; a study that
    cites one publication and produced another. Outside the nesting: the
    amphitheatre inside the town (to be proposed), the forum across its wall,
    a vicus (a settlement inside the town: not narrower), Apulum elsewhere in
    the province."""
    g = Graph("pt46")
    for fid, name, sc in (("DACIA", "Dacia", "region"), ("SARM", "Sarmizegetusa", "settlement"),
                          ("TEMPIO", "Tempio", "building"), ("ANF", "Anfiteatro", "building"),
                          ("FORUM", "Foro", "building"), ("VICUS", "Vicus", "settlement"),
                          ("APULUM", "Apulum", "settlement")):
        g.add_node(FunctionalUnitNodeGroup(fid, name, scale=sc))
    FU.nest(g, "SARM", "DACIA")
    FU.nest(g, "TEMPIO", "SARM")
    PR.write_declared(g, "DACIA", _square(0, 0, 10000, 10000), method="other")
    PR.write_declared(g, "SARM", _square(4000, 4000, 6000, 6000), method="other")
    PR.write_declared(g, "TEMPIO", f"{IRI} POINT (5000 5000)", method="point")
    PR.write_declared(g, "ANF", f"{IRI} POINT (5500 5500)", method="point")
    PR.write_declared(g, "FORUM", _square(5800, 5000, 6200, 5200), method="other")
    PR.write_declared(g, "VICUS", f"{IRI} POINT (4500 4500)", method="point")
    PR.write_declared(g, "APULUM", f"{IRI} POINT (8000 8000)", method="point")
    B.add_publication(g, "Daicoviciu 1924", node_id="P1")
    B.add_publication(g, "Diaconescu 2004", url="https://doi.org/10.1000/diac", node_id="P2")
    B.add_publication(g, "Schäfer 2014", node_id="P3")
    B.cite(g, "DACIA", "P1", annotation="La provincia: limiti e strade.")
    B.cite(g, "SARM", "P2", annotation="La città: la pianta della colonia.")
    B.cite(g, "TEMPIO", "P2", annotation="Il tempio: la fase di Antonino Pio, pp. 120-131.")
    B.cite(g, "TEMPIO", "P3")
    g.add_node(StudyNode("S", "Studio di Sarmizegetusa"))
    B.add_publication(g, "Oltean 2007", node_id="P4")
    B.add_publication(g, "Demetrescu 2027", node_id="P5")
    B.cite(g, "S", "P4", annotation="Il quadro del paesaggio.")
    B.add_study_product(g, "S", "P5")
    return g


# ── the datamodel ────────────────────────────────────────────────────────────

def test_the_literature_is_an_edge_of_its_own_with_p67i():
    c = _json("s3Dgraphy_connections_datamodel.json")
    assert c["s3Dgraphy_connections_model_version"] == "1.6.103"
    e = c["edge_types"]["is_referred_to_by"]
    assert e["mapping"]["cidoc"] == "P67i_is_referred_to_by"
    assert e["reverse"]["name"] == "refers_to"
    assert e["allowed_connections"]["source"] == ["FunctionalUnitNodeGroup", "StudyNode"]
    assert e["allowed_connections"]["target"] == ["DocumentNode"]
    assert e["attributes"]["annotation"]["natural_language"] is True
    assert e["ui_phrase"] == {"as_source": "{node} referred to in {x}",
                              "as_target": "{node} referring to {x}"}
    # no other edge from a work or a study to a document says P67i
    for name, other in c["edge_types"].items():
        if name == "is_referred_to_by":
            continue
        ac = other.get("allowed_connections") or {}
        if "DocumentNode" in (ac.get("target") or []) and \
                set(ac.get("source") or []) & {"FunctionalUnitNodeGroup", "StudyNode"}:
            assert "P67" not in json.dumps(other.get("mapping")), name
    # HP25 reaches a document too (the products of the study)
    hp25 = c["edge_types"]["study_produced_proposition_set"]
    assert hp25["allowed_connections"]["target"] == ["GraphNode", "DocumentNode"]
    # the annotation leaves on the assertion
    rule = c["declared_source_assertion"]
    assert rule["annotation"] == "crm:P3_has_note"
    assert any("is_referred_to_by" in (s.get("edges") or []) for s in rule["also"])


def test_the_phrases_are_in_every_language():
    t = _json("datamodel_translations.json")
    assert t["version"] == "1.55"  # 1.37 before MICRO-PT88
    row = t["edge_types"]["is_referred_to_by"]
    assert row["ui_phrase_as_source"]["it"] == "{node} di cui si parla in {x}"
    assert row["ui_phrase_as_target"]["it"] == "{node} che parla di {x}"
    for key in ("label", "ui_phrase_as_source", "ui_phrase_as_target"):
        for lang in t["languages"]:
            assert row[key].get(lang), (key, lang)


def test_the_publication_is_a_type_of_document():
    dt = _json("em_document_types.json")
    assert dt["metadata"]["version"] in ("2.3", "2.4", "2.5", "2.6")  # 2.4 MICRO-PT50 (dataset), 2.5 the field journal
    cat = dt["document_types"]["bibliographic_documentation"]
    assert cat["vocabulary_mappings"]["getty_aat"] == "300111999"
    assert cat["subtypes"]["publication"]["vocabulary_mappings"]["getty_aat"] == "300111999"
    dm = _json("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.115"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode);1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50
    props = dm["paradata_nodes"]["ParadataNode"]["subtypes"]["DocumentNode"]["properties"]
    assert props["document_type"]["em_json"] == "data.document_type"
    sub = props["document_subtype"]
    assert sub["em_json"] == "data.document_subtype"
    assert sub["rdf"]["with_concept"] == "crm:P2_has_type"
    assert sub["rdf"]["concepts"]["publication"] == AAT_PUBLICATION
    from s3dgraphy.profiles import core
    types = core.core_document_types()
    assert types["publication"]["category"] == "bibliographic_documentation"
    assert "bibliographic_documentation" in core.core_document_ids()


# ── write ────────────────────────────────────────────────────────────────────

def test_a_publication_is_a_document_with_its_citation_and_doi():
    g = _minimal()
    d = g.find_node_by_id("P")
    assert isinstance(d, DocumentNode)
    assert d.name == "Rossi 2001" and d.url == "https://doi.org/10.1000/rossi"
    assert d.data["document_type"] == "bibliographic_documentation"
    assert d.data["document_subtype"] == "publication"
    assert B.is_publication(d)
    assert set(d.data) == {"document_type", "document_subtype"}   # no other field


def test_cite_is_idempotent_and_updates_the_note():
    g = _minimal()
    n = len(g.edges)
    e = B.cite(g, "W", "P", annotation="Nuova nota.")
    assert len(g.edges) == n and e.attributes["annotation"] == "Nuova nota."
    B.cite(g, "W", "P", annotation="")
    assert "annotation" not in e.attributes
    assert B.uncite(g, "W", "P") and B.bibliography(g, "W") == []
    assert g.find_node_by_id("P") is not None          # the document stays


def test_cite_refuses_what_has_no_literature():
    g = _minimal()
    g.add_node(DocumentNode("D2", "Altro"))
    with pytest.raises(ValueError):
        B.cite(g, "D2", "P")                            # a document cites nothing here
    with pytest.raises(ValueError):
        B.cite(g, "W", "W")                             # the target must be a document
    with pytest.raises(KeyError):
        B.cite(g, "W", "nope")
    with pytest.raises(ValueError):
        B.add_publication(g, "  ")


# ── read: own, inherited, cascade ────────────────────────────────────────────

def test_minimal_case_own_and_nothing_inherited():
    g = _minimal()
    own = B.bibliography(g, "W")
    assert [(b["document"], b["annotation"], b["publication"]) for b in own] == \
        [("P", "La pianta della villa.", True)]
    assert own[0]["url"] == "https://doi.org/10.1000/rossi"
    assert B.inherited_bibliography(g, "W") == []


def test_the_temple_inherits_the_town_and_the_province():
    g = _dacia()
    own = B.bibliography(g, "TEMPIO")
    assert [b["document"] for b in own] == ["P2", "P3"]
    assert own[0]["annotation"] == "Il tempio: la fase di Antonino Pio, pp. 120-131."
    assert own[1]["annotation"] is None
    inh = B.inherited_bibliography(g, "TEMPIO")
    assert [(b["document"], b["from"], b["depth"]) for b in inh] == [("P2", "SARM", 1), ("P1", "DACIA", 2)]
    # the same publication, two annotations: both kept
    assert inh[0]["annotation"] == "La città: la pianta della colonia." and inh[0]["also_own"] is True
    assert inh[1]["path"] == ["TEMPIO", "SARM", "DACIA"] and inh[1]["also_own"] is False
    assert [b["from"] for b in B.inherited_bibliography(g, "SARM")] == ["DACIA"]
    assert B.inherited_bibliography(g, "DACIA") == []


def test_the_inheritance_is_computed_never_written():
    g = _dacia()
    before = sorted(e.edge_id for e in g.edges)
    B.inherited_bibliography(g, "TEMPIO")
    B.bibliography_tree(g, "DACIA")
    H.hdt_slice(g, "SARM")
    assert sorted(e.edge_id for e in g.edges) == before
    assert [b["document"] for b in B.bibliography(g, "TEMPIO")] == ["P2", "P3"]


def test_the_cascade_from_the_province_to_the_temple():
    g = _dacia()
    t = B.bibliography_tree(g, "DACIA")
    assert t["id"] == "DACIA" and [e["document"] for e in t["entries"]] == ["P1"]
    assert [c["id"] for c in t["children"]] == ["SARM"]
    sarm = t["children"][0]
    assert [e["annotation"] for e in sarm["entries"]] == ["La città: la pianta della colonia."]
    assert [c["id"] for c in sarm["children"]] == ["TEMPIO"]
    assert [e["document"] for e in sarm["children"][0]["entries"]] == ["P2", "P3"]
    assert t["total"] == 4 and sarm["total"] == 3
    with pytest.raises(KeyError):
        B.bibliography_tree(g, "P1")


def test_the_reverse_spelling_is_read_too():
    g = _minimal()
    g.add_node(FunctionalUnitNodeGroup("W2", "Torre"))
    e = g.add_edge("P_refers_to_W2", "P", "W2", "refers_to")
    e.attributes["annotation"] = "La torre."
    assert [(b["document"], b["annotation"]) for b in B.bibliography(g, "W2")] == [("P", "La torre.")]
    assert {c["id"] for c in B.cited_by(g, "P")} == {"W", "W2"}


def test_the_study_cites_and_produces_apart():
    g = _dacia()
    sb = B.study_bibliography(g)
    assert sb["study"] == "S"
    assert [(b["document"], b["annotation"]) for b in sb["cited"]] == [("P4", "Il quadro del paesaggio.")]
    assert [p["document"] for p in sb["produced"]] == ["P5"]
    assert sb["graphs"] == []
    e = B.add_study_product(g, "S", "P5")                 # idempotent
    assert sum(1 for x in g.edges if x.edge_type == "study_produced_proposition_set") == 1
    assert e.edge_type == "study_produced_proposition_set"
    with pytest.raises(ValueError):
        B.add_study_product(g, "SARM", "P5")


def test_the_slice_carries_its_own_literature_and_the_inherited_as_context():
    g = _dacia()
    sl = H.hdt_slice(g, "SARM")
    assert sl["bibliography"] == ["P2", "P3"]
    assert {"P2", "P3"} <= set(sl["documents"]) and {"P2", "P3"} <= set(sl["nodes"])
    assert "P1" not in sl["nodes"]
    assert [(c["document"], c["from"]) for c in sl["bibliography_context"]] == [("P1", "DACIA")]
    lit = [eid for eid in sl["edges"] if g.find_edge_by_id(eid).edge_type == "is_referred_to_by"]
    assert len(lit) == 3                                   # SARM→P2, TEMPIO→P2, TEMPIO→P3


# ── RDF and em.json ──────────────────────────────────────────────────────────

def test_the_rdf_says_p67i_the_note_and_the_type(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import EM, HDTO, RDFExporter
    g = _dacia()
    path = tmp_path / "dacia.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    rg = rdflib.Graph()
    rg.parse(str(path), format="turtle")
    ex = RDFExporter(str(tmp_path / "x.ttl"))
    node = lambda nid: ex._node_iri("pt46", nid)  # noqa: E731
    CRM = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    assert (node("TEMPIO"), CRM.P67i_is_referred_to_by, node("P2")) in rg
    assert (node("SARM"), CRM.P67i_is_referred_to_by, node("P2")) in rg
    assert (node("P2"), CRM.P2_has_type, rdflib.URIRef(AAT_PUBLICATION)) in rg
    notes = {}
    for a in rg.subjects(rdflib.RDF.type, EM.Assertion):
        if (a, CRM.P177_assigned_property_of_type, CRM.P67i_is_referred_to_by) in rg:
            notes[str(rg.value(a, CRM.P140_assigned_attribute_to)).rsplit("/", 1)[-1]] = \
                str(rg.value(a, CRM.P3_has_note))
    assert notes["TEMPIO"].startswith("Il tempio") and notes["SARM"].startswith("La città")
    # the uncited-without-note entry (TEMPIO→P3) is not restated
    assert len(notes) == 4                                 # DACIA, SARM, TEMPIO (P2), S
    assert (node("S"), HDTO.HP25_has_created, node("P5")) in rg


def test_the_rdf_round_trip_keeps_the_note_and_the_type(tmp_path):
    pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    path = tmp_path / "dacia.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(_dacia())
    back = RDFImporter().parse(str(path))[0]
    t = {b["document"]: b["annotation"] for b in B.bibliography(back, "TEMPIO")}
    assert t == {"P2": "Il tempio: la fase di Antonino Pio, pp. 120-131.", "P3": None}
    assert B.bibliography(back, "SARM")[0]["annotation"] == "La città: la pianta della colonia."
    assert back.find_node_by_id("P2").data.get("document_subtype") == "publication"
    assert [p["document"] for p in B.study_bibliography(back)["produced"]] == ["P5"]


def test_the_em_json_round_trip_keeps_the_note():
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson
    back, _w = parse_emjson(build_emjson(_dacia()))
    assert [b["annotation"] for b in B.bibliography(back, "TEMPIO")][0].startswith("Il tempio")
    assert B.is_publication(back.find_node_by_id("P2"))
    assert back.find_node_by_id("P2").url == "https://doi.org/10.1000/diac"


# ── the works inside an areal ────────────────────────────────────────────────

def test_the_works_inside_the_town_inside_and_across():
    g = _dacia()
    got = PR.works_within(g, "SARM")
    assert got["areal_from"] == "declared" and got["engine"] == "shapely"
    rel = {w["id"]: (w["relation"], w["nested"]) for w in got["works"]}
    assert rel == {"TEMPIO": ("inside", True), "ANF": ("inside", False),
                   "VICUS": ("inside", False), "FORUM": ("straddling", False)}
    assert [c["id"] for c in got["containing"]] == ["DACIA"]   # the province is around, not within
    assert "APULUM" not in rel
    # «di questo livello»
    assert {w["id"] for w in PR.works_within(g, "SARM", scale="building")["works"]} == {"TEMPIO", "ANF", "FORUM"}
    assert {w["id"] for w in PR.works_within(g, "DACIA", scale="settlement")["works"]} == \
        {"SARM", "VICUS", "APULUM"}


def test_a_point_has_no_inside():
    g = _dacia()
    with pytest.raises(PR.RepresentationRefused):
        PR.works_within(g, "TEMPIO")


def test_the_derived_envelope_is_an_areal_too():
    g = Graph("pt46env")
    g.add_node(FunctionalUnitNodeGroup("AREA", "Area", scale="territory"))
    for i, (x, y) in enumerate(((0, 0), (100, 0), (50, 100))):
        g.add_node(FunctionalUnitNodeGroup(f"S{i}", f"Sito {i}", scale="complex"))
        FU.nest(g, f"S{i}", "AREA")
        PR.write_declared(g, f"S{i}", f"{IRI} POINT ({x} {y})", method="point")
    g.add_node(FunctionalUnitNodeGroup("IN", "Dentro", scale="complex"))
    PR.write_declared(g, "IN", f"{IRI} POINT (50 30)", method="point")
    g.add_node(FunctionalUnitNodeGroup("OUT", "Fuori", scale="complex"))
    PR.write_declared(g, "OUT", f"{IRI} POINT (500 500)", method="point")
    got = PR.works_within(g, "AREA")
    assert got["areal_from"] == "derived"
    rel = {w["id"]: (w["relation"], w["nested"]) for w in got["works"]}
    assert rel["IN"] == ("inside", False) and "OUT" not in rel
    assert rel["S0"] == ("inside", True)                     # on the envelope's border: inside
    assert [p["member"] for p in PR.propose_members_by_area(g, "AREA")["proposals"]] == ["IN"]


def test_the_proposals_are_never_written():
    g = _dacia()
    before = sorted(e.edge_id for e in g.edges)
    got = PR.propose_members_by_area(g, "SARM", lang="it")
    assert sorted(e.edge_id for e in g.edges) == before
    assert [(p["member"], p["container"], p["kind"]) for p in got["proposals"]] == [("ANF", "SARM", "nest")]
    assert "cade dentro l'areale di «Sarmizegetusa»" in got["proposals"][0]["why"]
    assert [s["member"] for s in got["straddling"]] == ["FORUM"]
    assert [h["member"] for h in got["held_back"]] == ["VICUS"]    # not narrower than a settlement
    # accepted with the one door of the nesting, it is proposed no more
    FU.nest(g, "ANF", "SARM")
    assert PR.propose_members_by_area(g, "SARM")["proposals"] == []
    # a container of the work is never proposed (no cycle): the province is around
    assert all(p["member"] != "DACIA" for p in PR.propose_members_by_area(g, "SARM")["proposals"])


def test_without_shapely_the_vertices_answer(monkeypatch):
    g = _dacia()

    def no_shapely():
        from s3dgraphy.api import MissingDependency
        raise MissingDependency("no shapely")
    monkeypatch.setattr(PR, "_shapely", no_shapely)
    got = PR.works_within(g, "SARM")
    assert got["engine"] == "vertices"
    rel = {w["id"]: w["relation"] for w in got["works"]}
    assert rel == {"TEMPIO": "inside", "ANF": "inside", "VICUS": "inside", "FORUM": "straddling"}
    assert [c["id"] for c in got["containing"]] == ["DACIA"]


# ── MICRO-PT47: an entry of a bibliography is outside the D.nn series ───────

def test_a_publication_is_not_proposed_for_the_document_series():
    from s3dgraphy.diagnostics import document_series_hints
    g = _minimal()
    hints = document_series_hints(g)
    assert all(h.get("node_id", h.get("id")) != "P" for h in hints)
    assert "Rossi 2001" not in json.dumps(hints, default=str)
