"""MICRO-CID3 (E.D., 28 Dec 2026, 15:19): em:embargoUntil and
em:pendingValidation are declared; a horizon leaves in RDF with its dates, a
periodization with its source, and both come back."""

import json
import sys
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from s3dgraphy import periodization as P                                  # noqa: E402
from s3dgraphy.datamodel import JSON_CONFIG                               # noqa: E402
from s3dgraphy.exporter.rdf_exporter import CRM, EM, RDFExporter          # noqa: E402
from s3dgraphy.importer.rdf_importer import RDFImporter                   # noqa: E402

RDF, RDFS, OWL = rdflib.RDF, rdflib.RDFS, rdflib.OWL
BEGIN, END = CRM["P82a_begin_of_the_begin"], CRM["P82b_end_of_the_end"]


def _entry(name):
    doc = json.loads((JSON_CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    return next(s[name]["properties"] for s in doc.values()
                if isinstance(s, dict) and isinstance(s.get(name), dict))


def _member(source="EM-tools CronoFilter"):
    pg = P.new_periodizations()
    P.add_periodization(pg, "Secoli", node_id="PA", source=source)
    P.add_horizon(pg, "PA", "Impero", -27, 235.5, color="#e67e22", node_id="H1")
    P.add_horizon(pg, "PA", "Fino a oggi", 568, None, node_id="H2")
    P.add_horizon(pg, "PA", "Prima", None, -27, node_id="H3")
    P.add_horizon(pg, "PA", "Senza date", None, None, node_id="H4")
    P.add_horizon(pg, "PA", "Anno zero", 0, 0, node_id="H5")
    return pg


def _export(pg, tmp_path):
    path = tmp_path / "p.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(pg)
    return path, rdflib.Graph().parse(str(path), format="turtle")


def _of(store, node_id):
    return next(store.subjects(rdflib.DCTERMS.identifier, rdflib.Literal(node_id)))


@pytest.mark.parametrize("term, domain, node, field", [
    ("embargoUntil", EM.EMGraph, "GraphNode", "embargo"),
    ("pendingValidation", EM.Narrative, "NarrativeNode", "pending_validation")])
def test_the_two_terms_are_declared_and_cited(term, domain, node, field):
    ttl = rdflib.Graph().parse(str(JSON_CONFIG / "em.ttl"), format="turtle")
    assert (EM[term], RDF.type, OWL.DatatypeProperty) in ttl
    assert set(ttl.objects(EM[term], RDFS.domain)) == {domain}
    assert {l.language for l in ttl.objects(EM[term], RDFS.label)} == {"en", "it"}
    assert _entry(node)[field]["rdf"] == f"em:{term}"


def test_the_datamodel_no_longer_names_a_term_that_does_not_exist():
    assert _entry("HorizonNode")["order"].startswith("not projected")


def test_a_horizon_leaves_with_its_dates_and_nothing_of_the_screen(tmp_path):
    _path, out = _export(_member(), tmp_path)
    limits = {h: ([o.toPython() for o in out.objects(_of(out, h), BEGIN)],
                  [o.toPython() for o in out.objects(_of(out, h), END)])
              for h in ("H1", "H2", "H3", "H4", "H5")}
    assert limits == {"H1": ([-27.0], [235.5]), "H2": ([568.0], []), "H3": ([], [-27.0]),
                      "H4": ([], []), "H5": ([0.0], [0.0])}
    assert not list(out.objects(_of(out, "H1"), CRM.P90_has_value))
    assert "e67e22" not in _path.read_text(encoding="utf-8")


@pytest.mark.parametrize("source, is_iri", [
    ("EM-tools CronoFilter", False),
    ("Coarelli 2012, «Palatium», p. 14", False),
    ("http://n2t.net/ark:/99152/p0qhb66", True),
    ("https://example.org/a%20b", True),
    ("https://example.org/a b", False),
    ("https://example.org/ and the notes of 1931", False)])
def test_the_source_is_a_document_and_comes_back(tmp_path, source, is_iri):
    path, out = _export(_member(source), tmp_path)
    doc, = out.objects(_of(out, "PA"), CRM.P70i_is_documented_in)
    assert (doc, RDF.type, CRM.E31_Document) in out
    assert (str(doc) == source) is is_iri
    back = RDFImporter().parse(str(path))[0]
    assert back.find_node_by_id("PA").data["source"] == source


def test_a_periodization_without_source_says_nothing(tmp_path):
    path, out = _export(_member(None), tmp_path)
    assert not list(out.triples((None, CRM.P70i_is_documented_in, None)))
    assert "source" not in RDFImporter().parse(str(path))[0].find_node_by_id("PA").data


def test_round_trip(tmp_path):
    pg = _member()
    path, first = _export(pg, tmp_path)
    importer = RDFImporter()
    back = importer.parse(str(path))[0]
    assert not importer.warnings

    def rows(g):
        return sorted((n.node_id, type(n).__name__, n.name, n.start_time, n.end_time)
                      for n in g.nodes if n.node_type == "horizon")
    assert rows(back) == rows(pg)
    assert all(isinstance(v, float) for r in rows(back) for v in r[3:] if v is not None)
    assert sorted((e.edge_source, e.edge_target) for e in back.edges
              if e.edge_type == P.MEMBERSHIP_EDGE) == \
        sorted((e.edge_source, e.edge_target) for e in pg.edges
               if e.edge_type == P.MEMBERSHIP_EDGE)
    (tmp_path / "again").mkdir()
    _p, second = _export(back, tmp_path / "again")
    assert set(first) == set(second)


def test_a_source_written_as_a_text_is_read(tmp_path):
    path, out = _export(_member(None), tmp_path)
    out.add((_of(out, "PA"), CRM.P70i_is_documented_in, rdflib.Literal("PeriodO")))
    back = RDFImporter().parse(out.serialize(format="turtle"), fmt="turtle")[0]
    assert back.find_node_by_id("PA").data["source"] == "PeriodO"
