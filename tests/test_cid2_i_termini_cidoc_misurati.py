"""MICRO-CID2 (go of E.D., 28 Dec 2026, 10:28): the datamodel cites only terms
that exist, and the RDF exporter writes only `em:` terms em.ttl declares."""

import ast
import json
import sys
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from s3dgraphy import cidoc_registry as cr                      # noqa: E402
from s3dgraphy.datamodel import JSON_CONFIG                     # noqa: E402
from s3dgraphy.exporter.rdf_exporter import EM, RDFExporter     # noqa: E402
from s3dgraphy.graph import Graph                               # noqa: E402
from s3dgraphy.importer.rdf_importer import RDFImporter         # noqa: E402

AXES = ("shift_x", "shift_y", "shift_z", "rotation")
EXPORTER = JSON_CONFIG.parent / "exporter"

#: Written by the exporter and not declared in em.ttl. Empty since MICRO-CID3
#: (E.D., 28 Dec 2026, 15:19): em:embargoUntil and em:pendingValidation, the two
#: that were left, are declared.
KNOWN_UNDECLARED = set()


@pytest.fixture(scope="module")
def ttl():
    return rdflib.Graph().parse(str(JSON_CONFIG / "em.ttl"), format="turtle")


def _find(name):
    doc = json.loads((JSON_CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    return next(s[name]["properties"] for s in doc.values()
                if isinstance(s, dict) and isinstance(s.get(name), dict))


@pytest.mark.parametrize("node, field, iri", [
    ("PeriodizationNode", "source", "crm:P70i_is_documented_in"),
    ("HorizonNode", "color", "crm:P90_has_value")])
def test_the_iri_and_its_explanation_are_apart(node, field, iri):
    entry = _find(node)[field]
    assert entry["rdf"] == iri and cr.exists(iri)
    assert entry["note"].strip()


def test_the_anchor_declares_what_the_exporter_writes(ttl):
    props = _find("GeoPositionNode")
    for axis in AXES:
        assert props[axis] == f"em:{axis}"
        assert (EM[axis], rdflib.RDF.type, rdflib.OWL.DatatypeProperty) in ttl
        assert (EM[axis], rdflib.RDFS.domain, EM.GeoPositionNode) in ttl


def test_the_anchor_leaves_with_the_same_triples_and_comes_back(tmp_path):
    values = dict(shift_x=315000.5, shift_y=-2.25, shift_z=0.0, rotation=12.5)
    g = Graph("cid2")
    node = next(n for n in g.nodes if n.node_type == "geo_position")
    node.data.update(epsg=3844, **values)
    path = tmp_path / "anchor.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)

    out = rdflib.Graph().parse(str(path), format="turtle")
    subject = next(out.subjects(rdflib.RDF.type, EM.GeoPositionNode))
    written = {str(p)[len(EM):]: o.toPython()
               for p, o in out.predicate_objects(subject) if str(p).startswith(str(EM))}
    assert written == values

    back = RDFImporter().parse(str(path))[0]
    again = next(n for n in back.nodes if n.node_type == "geo_position")
    assert {a: again.data[a] for a in AXES} == values


def test_every_em_term_the_exporter_names_is_declared(ttl):
    declared = {str(s)[len(EM):] for s in ttl.subjects() if str(s).startswith(str(EM))}
    named = set()
    for module in ("rdf_exporter.py", "rdf_reading_act.py", "rdf_control_points.py",
                   "rdf_geometry.py", "rdf_genesis.py"):
        for n in ast.walk(ast.parse((EXPORTER / module).read_text(encoding="utf-8"))):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "EM":
                named.add(n.attr)
    # EM[local]: the tables the exporter runs over
    named |= {local for _k, local in RDFExporter.TRANSFORM_VECTORS}
    named |= {local for _k, local, _t in RDFExporter.VERSION_MEASURES}
    named |= {f"{c}{end}" for c in ("scale", "levelling", "orientation", "position")
              for end in ("Origin", "Sensor")}
    named |= set(AXES)
    assert len(named) > 80
    assert named - declared == KNOWN_UNDECLARED
