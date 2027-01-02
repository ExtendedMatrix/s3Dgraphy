"""MICRO-SMK6 (E.D., 1 Jan 2027, 22:31: yes to questions 1 and 2 of SMK5) · litres
and millilitres leave with their QUDT name: l → unit:L, ml → unit:MilliL (names
checked on http://qudt.org/vocab/unit/ on 2 Jan 2027). Before they left as
s3d:unit_l, s3d:unit_ml. They come back as the same units, from a Turtle
written before too. The note of AnnotationRegionNode.area lists FT2."""
import json
import re
from pathlib import Path

import pytest

rdflib = pytest.importorskip("rdflib")
from rdflib import Namespace, RDF, RDFS, URIRef  # noqa: E402
from rdflib.namespace import DCTERMS  # noqa: E402

import s3dgraphy  # noqa: E402
from s3dgraphy import api  # noqa: E402
from s3dgraphy.exporter.rdf_exporter import MEASURE_UNIT_IRI, RDFExporter  # noqa: E402
from s3dgraphy.graph import Graph  # noqa: E402
from s3dgraphy.importer.rdf_importer import RDFImporter  # noqa: E402
from s3dgraphy.nodes.annotation_region_node import area_unit  # noqa: E402
from s3dgraphy.nodes.property_node import PropertyNode  # noqa: E402
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit  # noqa: E402
from s3dgraphy.quantities import UNITS, declare_graph_unit  # noqa: E402

CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
QUDT = "http://qudt.org/vocab/unit/"
LITRES = {"l": "L", "ml": "MilliL"}


def _graph(unit=None):
    g = Graph(graph_id="smk6")
    g.add_node(StratigraphicUnit(node_id="US1", name="US1", description="a pit"))
    for nid, value, u in (("vl", "12", "l"), ("vml", "750", "ml"), ("v0", "3", None)):
        p = PropertyNode(node_id=nid, name="volume", property_type="volume", value=value, description="")
        if u:
            p.data["unit"] = u
        g.add_node(p)
        g.add_edge(f"e_{nid}", "US1", nid, "has_property")
    if unit:
        declare_graph_unit(g, unit)
    return g


def _export(g, tmp_path):
    out = RDFExporter(str(tmp_path / "g.ttl"), mode="round_trip").export_single_graph(g)
    return out, rdflib.Graph().parse(out)


def _doc(g):
    """The em.json, its nodes and edges in one order (edge ids are minted again)."""
    def walk(d):
        if isinstance(d, dict):
            if "nodes" in d and "edges" in d:
                d["edges"] = sorted((e["edge_type"], e["source"], e["target"]) for e in d["edges"])
                d["nodes"] = sorted(d["nodes"], key=lambda n: n["id"])
                return
            d = list(d.values())
        for v in d if isinstance(d, list) else ():
            walk(v)
    doc = json.loads(json.dumps(api.graph_to_emjson(g), default=str))
    walk(doc)
    return doc


@pytest.mark.parametrize("short,local", sorted(LITRES.items()))
def test_it_leaves_with_its_qudt_iri(tmp_path, short, local):
    iri = URIRef(QUDT + local)
    assert MEASURE_UNIT_IRI[short] == iri
    _, s = _export(_graph(), tmp_path)
    ref = next(r for r, o in s.subject_objects(DCTERMS.identifier) if str(o) == f"v{short}")
    assert list(s.objects(ref, CRM.P91_has_unit)) == [iri]
    assert (iri, RDF.type, CRM.E58_Measurement_Unit) in s
    assert [str(o) for o in s.objects(iri, RDFS.label)] == [short]
    assert not [o for o in s.objects(None, CRM.P91_has_unit) if "unit_" in str(o)]


@pytest.mark.parametrize("unit", [None, "cm", "ft"])
def test_em_json_rdf_em_json_is_the_same(tmp_path, unit):
    g = _graph(unit)
    before = _doc(g)
    back = RDFImporter().parse(_export(g, tmp_path)[0])[0]
    assert back.find_node_by_id("vl").data["unit"] == "l"
    assert back.find_node_by_id("vml").data["unit"] == "ml"
    assert "unit" not in back.find_node_by_id("v0").data
    assert _doc(back) == before


def test_a_turtle_written_before_is_read_the_same(tmp_path, monkeypatch):
    for u in LITRES:
        monkeypatch.delitem(MEASURE_UNIT_IRI, u)
    g = _graph()
    out, s = _export(g, tmp_path)
    assert {str(o).rsplit("/", 1)[-1].rsplit("#", 1)[-1] for o in s.objects(None, CRM.P91_has_unit)} == {"unit_l", "unit_ml", "M3"}
    monkeypatch.undo()
    assert _doc(RDFImporter().parse(out)[0]) == _doc(g)


def test_every_length_area_and_volume_has_a_qudt_name():
    assert {u for u, (dim, _) in UNITS.items() if dim in ("length", "area", "volume")} <= set(MEASURE_UNIT_IRI)


def test_the_note_of_the_area_lists_its_units():
    path = Path(s3dgraphy.__file__).parent / "JSON_config" / "s3Dgraphy_node_datamodel.json"
    text = path.read_text("utf-8")
    listed = re.search(r'"area": "[^"]*QUDT ([^)]*)\)"', text).group(1).split(" | ")
    assert listed == ["M2", "CentiM2", "MilliM2", "KiloM2", "FT2"]
    assert {QUDT + u for u in listed} == {str(MEASURE_UNIT_IRI[area_unit(u)]) for u in ("m", "cm", "mm", "km", "ft")}
