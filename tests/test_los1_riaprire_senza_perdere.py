"""MICRO-LOS1 (E.D., 29 Dec 2026): opening an em.json and saving it takes away
no word a person wrote. The value of a property and the reason written beside
it are two texts, and both stay."""

import json

import pytest

from s3dgraphy import data_to_nodes
from s3dgraphy.container import build_container, parse_container
from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.exporter.graphml import GraphMLExporter
from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.importer.import_graphml import GraphMLImporter
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

WHY = "Data messa d'ufficio da Emanuel: da ricontrollare."
DATED = f"1400 — {WHY}"


def _date(value="1400", description=DATED):
    return PropertyNode("E1.start", "absolute_time_start", value=value,
                        description=description, property_type="absolute_time_start")


def _graph():
    g = Graph("G")
    g.add_node(EpochNode("E1", "Fase rinascimentale", 1400, 1600))
    g.add_node(_date())
    g.add_edge("h", "E1", "E1.start", "has_property")
    g.add_node(StratigraphicUnit("US1", "US1", "a wall"))
    g.add_node(PropertyNode("tpq", "absolute_time_start", value="180",
                            description="post 180 d.C. (TPQ dal capitello RSF1)",
                            property_type="absolute_time_start"))
    g.add_edge("h2", "US1", "tpq", "has_property")
    return g


def _nodes(doc):
    secs = list((doc.get("graphs") or {}).values()) or [doc["graph"]]
    return {n["id"]: n for s in secs for n in s.get("nodes") or []}


def test_the_reason_of_an_epoch_s_date_survives_opening_and_saving():
    doc = json.loads(json.dumps(build_emjson(_graph())))
    for _ in range(2):
        doc = json.loads(json.dumps(build_emjson(parse_emjson(doc)[0])))
        n = _nodes(doc)
        assert (n["E1.start"]["data"]["value"], n["E1.start"]["description"]) == ("1400", DATED)
        assert (n["tpq"]["data"]["value"], n["tpq"]["description"]) == (
            "180", "post 180 d.C. (TPQ dal capitello RSF1)")


def test_and_through_a_container():
    first = json.loads(json.dumps(build_emjson(_graph())))
    container, _ = parse_container(first)
    n = _nodes(json.loads(json.dumps(build_container(container))))
    assert n["E1.start"]["description"] == DATED


def test_a_new_value_keeps_the_reason_and_reads_with_it():
    p = _date()
    p.value = "1450"
    assert (p.value, p.description) == ("1450", f"1450 — {WHY}")
    p.value = "1450"
    assert p.description == f"1450 — {WHY}"
    q = _date(description=WHY)              # the reason alone, without the value
    q.value = "1450"
    assert (q.value, q.description) == ("1450", WHY)
    p.value = ""
    assert (p.value, p.description) == ("", WHY)


def test_the_date_written_by_the_library_keeps_reason_and_links():
    g = _graph()
    g.add_edge("p", "E1.start", "tpq", "has_data_provenance", validate=False)
    data_to_nodes.set_date(g, "E1", "1450")
    p = g.find_node_by_id("E1.start")
    assert (p.value, p.description) == ("1450", f"1450 — {WHY}")
    assert g.find_edge_by_id("p") is not None


def test_a_bare_number_written_in_the_description_is_a_new_value():
    p = _date()
    p.description = "1450"
    assert (p.value, p.description) == ("1450", f"1450 — {WHY}")


def test_writing_the_reason_does_not_move_the_value():
    p = _date(description="")
    assert p.description == "1400" and p.own_text() == ""
    p.description = DATED
    assert (p.value, p.own_text()) == ("1400", DATED)
    p.description = "another reason"
    assert (p.value, p.description) == ("1400", "another reason")
    p.description = "1400"
    assert (p.value, p.own_text()) == ("1400", "")


@pytest.mark.parametrize("stale", ["1300", "1400.0"])
def test_a_bare_number_beside_the_value_is_a_stale_mirror(stale):
    p = _date(description=stale)
    assert (p.value, p.description) == ("1400", "1400")


def test_the_reason_survives_a_graphml(tmp_path):
    path = tmp_path / "e.graphml"
    GraphMLExporter(_graph()).export(str(path))
    back = GraphMLImporter(str(path)).parse()
    got = {(n.value, n.description) for n in back.nodes if isinstance(n, PropertyNode)}
    assert ("180", "post 180 d.C. (TPQ dal capitello RSF1)") in got


def test_the_reason_survives_an_rdf(tmp_path):
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    path = tmp_path / "e.ttl"
    RDFExporter(str(path)).export_single_graph(_graph())
    p = RDFImporter().parse(str(path))[0].find_node_by_id("E1.start")
    assert (str(p.value), p.description) == ("1400", DATED)


def test_a_sample_s_note_does_not_become_its_value():
    from s3dgraphy.sampling import set_property
    g = _graph()
    set_property(g, "US1", "material", "tufo")
    p = set_property(g, "US1", "material", "peperino", description="seen on site")
    assert (p.value, p.description) == ("peperino", "seen on site")


def _again(*nodes):
    doc = {"header": {"format": "em.json", "version": "1.1"},
           "graph": {"graph_id": "G", "nodes": list(nodes), "edges": []}}
    return _nodes(json.loads(json.dumps(build_emjson(parse_emjson(doc)[0]))))


def test_the_georeference_keeps_its_name_and_why():
    n = _again({"id": "geo_G", "node_type": "geo_position", "name": "Geo",
                "description": "Shift from the laboratory's SHIFT.txt",
                "data": {"epsg": 31700, "shift_x": 1}})["geo_G"]
    assert (n["name"], n["description"]) == ("Geo", "Shift from the laboratory's SHIFT.txt")


def test_an_author_named_by_the_id_keeps_the_person_s_name():
    n = _again({"id": "A", "node_type": "author", "name": "0000-0002-1825-0097",
                "data": {"name": "Josiah Carberry", "orcid": "0000-0002-1825-0097"}})["A"]
    assert (n["name"], n["data"]["name"]) == ("0000-0002-1825-0097", "Josiah Carberry")


def test_the_unit_of_a_spot_height_and_the_type_of_a_shape_stay():
    n = _again({"id": "R", "node_type": "annotation_region", "name": "R",
                "data": {"geometry_kind": "point", "coords": [[0, 0, 1]], "unit": "m",
                         "value": 1.0}},
               {"id": "S", "node_type": "semantic_shape", "name": "S",
                "data": {"type": "generic"}})
    assert n["R"]["data"]["unit"] == "m"
    assert n["S"]["data"]["type"] == "generic"


def test_a_term_on_a_document_s_property_keeps_its_reason():
    from s3dgraphy.terms import set_term
    n = {"node_type": "property", "description": "seen on site", "data": {"value": "tuff"}}
    set_term(n, {"concept": "http://vocab.getty.edu/aat/300011725", "label": "tufo"})
    assert (n["data"]["value"], n["description"]) == ("tufo", "seen on site")


def _rows(edges=()):
    def row(us, rapporti):
        return {"id": f"u{us}", "node_type": "US", "name": f"1.US{us}",
                "data": {"node_uuid": f"u{us}", "us": us, "area": "1", "sito": "S",
                         "unita_tipo": "US", "rapporti": rapporti}}
    doc = {"header": {"format": "em.json", "version": "1.1"},
           "graph": {"graph_id": "G", "edges": list(edges), "nodes": [
               row("1", "[['copre', '2', '1', 'S'], ['copre', '3', '1', 'S']]"),
               row("2", "[['coperto da', '1', '1', 'S'], ['taglia', '3', '1', 'S']]"),
               row("3", "[]")]}}
    g, warnings = parse_emjson(doc)
    kinds = {"overlies", "is_overlain_by", "cuts", "is_cut_by"}
    return g, {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges
               if e.edge_type in kinds}, warnings


def test_the_rapporti_of_a_pyarchinit_row_become_the_relations_the_file_lacks():
    g, got, _ = _rows()
    assert got == {("u1", "overlies", "u2"), ("u1", "overlies", "u3"), ("u2", "cuts", "u3")}
    assert all("rapporti" not in g.find_node_by_id(u).data for u in ("u1", "u2", "u3"))


def test_a_relation_that_is_not_among_the_file_s_edges_is_kept_as_text():
    g, got, warnings = _rows([{"id": "e", "source": "u1", "target": "u2", "edge_type": "overlies"}])
    assert got == {("u1", "overlies", "u2")}        # it may have been deleted by a person
    assert "'3'" in g.find_node_by_id("u1").data["rapporti"]
    assert any("rapporti 2" in w and "left in data" in w for w in warnings)
