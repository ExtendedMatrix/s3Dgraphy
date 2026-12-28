"""The colour read moist or dry (MICRO il colore letto umido o asciutto, E.D. 4 Dec 2026).

One quale ``color`` stays; the condition of the sample when the colour was read
is an element of the PropertyNode, ``data.reading_condition`` (node datamodel
1.6.58), the key of a concept of em-reading-condition (moist, dry). Two colours
of one unit, one moist and one dry: they are written, read back, pass the merger
without being merged, and leave in RDF as two observations.
"""
import pytest

from s3dgraphy import api
from s3dgraphy.graph import Graph
from s3dgraphy.merge import GraphMerger
from s3dgraphy.nodes import StratigraphicUnit
from s3dgraphy.nodes.property_node import PropertyNode

RC = "https://w3id.org/extendedmatrix/vocab/reading-condition/"


def _colour(g, pid, value, condition):
    data = {"property_type": "color"}
    if condition:
        data["reading_condition"] = condition
    g.add_node(PropertyNode(pid, "color", value=value, property_type="color", data=data))
    g.add_edge(f"e_{pid}", "us2404", pid, "has_property")


def _graph(*colours):
    g = Graph(graph_id="a28")
    g.add_node(StratigraphicUnit("us2404", "US2404"))
    for pid, value, condition in colours:
        _colour(g, pid, value, condition)
    return g


MOIST = ("p_moist", "7.5YR 4/3", "moist")
DRY = ("p_dry", "10YR 6/3", "dry")


def _colours(g):
    out = {}
    for e in g.edges:
        if e.edge_type == "has_property":
            pn = g.find_node_by_id(e.edge_target)
            if getattr(pn, "property_type", None) == "color":
                out[(pn.data or {}).get("reading_condition")] = pn.value
    return out


def test_THE_DATAMODEL_DECLARES_THE_ELEMENT_AND_THE_QUALE_ACCEPTS_IT():
    import json
    import pathlib
    cfg = pathlib.Path(api.__file__).parent / "JSON_config"
    nodes = json.loads((cfg / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    assert nodes["s3Dgraphy_data_model_version"] == "1.6.101"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.);   1.6.68 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà, la posizione ricavata);1.6.67 dal 8 dic 2026 (MICRO-PT16: i punti quota dall'import mappato, spot_height allargato); 1.6.66 dal 8 dic 2026 (MICRO-PT14: l'epoca a cui si riferisce l'estrattore, ExtractorNode data.refers_to); 1.6.65 dal 8 dic 2026 (MICRO-PT13: le origini dei parametri, la carta degli interri, la campagna di carotaggio); 1.6.64 dal 8 dic 2026 (MICRO-PT12: la regione del punto quota, spot_height, collar_elevation, interpolation); 1.6.63 dal 7 dic 2026 (MICRO-PT10: la scala insediamento); 1.6.62 dal 7 dic 2026 (MICRO-PT6: la scala regione); 1.6.61 dal 6 dic 2026 (MICRO-PT3: varietà e variante nel ruolo del pattern); 1.6.60 dal 5 dic 2026 (MICRO-PT2: il ruolo del pattern, FunctionalUnitNodeGroup data.pattern_role); 1.6.59 dal 4 dic 2026 (MICRO-RS1); 1.6.58 reading_condition
    prop = nodes["paradata_nodes"]["ParadataNode"]["subtypes"]["PropertyNode"]["properties"]
    assert prop["reading_condition"]["em_json"] == "data.reading_condition"
    assert prop["reading_condition"]["scheme"] == "em-reading-condition"
    qualia = json.loads((cfg / "em_qualia_types.json").read_text(encoding="utf-8"))
    assert qualia["metadata"]["version"] == "1.6.39"  # 1.6.26 MICRO-PT21 (scope unit | act); 1.6.25 MICRO-PT18; 1.6.24 MICRO-PT12; 1.6.23 MICRO-PT7
    ids = {q["id"]: q for c in qualia["qualia_categories"]
           for s in (c.get("subcategories") or {}).values() for q in s.get("qualia", [])}
    assert ids["color"]["reading_condition"]["values"] == ["moist", "dry"]
    # ONE quale: no color_moist / color_dry (form (b), not (a))
    assert "color_moist" not in ids and "color_dry" not in ids
    # only color declares it today
    assert [q for q, v in ids.items() if "reading_condition" in v] == ["color"]


def test_TWO_COLOURS_ARE_WRITTEN_AND_READ_BACK_FROM_EM_JSON():
    g, _ = api.load_emjson(api.graph_to_emjson(_graph(MOIST, DRY)))
    assert _colours(g) == {"moist": "7.5YR 4/3", "dry": "10YR 6/3"}


def test_THE_MERGER_DOES_NOT_MERGE_THE_MOIST_AND_THE_DRY_COLOUR():
    old = _graph(MOIST)
    new = _graph(MOIST, DRY)
    conflicts = GraphMerger().compare(old, new)
    colour = [(c.conflict_type, c.field) for c in conflicts if "color" in c.field]
    # the dry colour is ADDED, it is not a change of the moist one
    assert colour == [("qualia_added", "qualia:color@dry")], colour
    GraphMerger().apply_resolutions(old, conflicts, new)
    assert _colours(old) == {"moist": "7.5YR 4/3", "dry": "10YR 6/3"}


def test_A_CHANGED_MOIST_COLOUR_IS_A_CHANGE_OF_THE_MOIST_ONE_ONLY():
    old = _graph(MOIST, DRY)
    new = _graph(("p_moist", "7.5YR 5/4", "moist"), DRY)
    conflicts = GraphMerger().compare(old, new)
    colour = [(c.conflict_type, c.field, c.current_value, c.incoming_value)
              for c in conflicts if "color" in c.field]
    assert colour == [("qualia_changed", "qualia:color@moist", "7.5YR 4/3", "7.5YR 5/4")]


def test_A_COLOUR_WITHOUT_A_CONDITION_KEEPS_ITS_KEY():
    # nothing changes for a colour whose condition is not said
    assert GraphMerger._qualia_key(
        PropertyNode("p", "color", value="bruno", property_type="color")) == "color"


def test_RDF_TWO_OBSERVATIONS_TYPED_BY_THEIR_CONDITION(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    path = RDFExporter(str(tmp_path / "a.ttl"), format="turtle").export_single_graph(
        _graph(MOIST, DRY))
    rg = rdflib.Graph().parse(path, format="turtle")
    crmsci = "http://www.cidoc-crm.org/extensions/crmsci/"
    s4 = rdflib.URIRef(crmsci + "S4_Single_Observation")
    readings = sorted(str(s) for s in rg.subjects(rdflib.RDF.type, s4) if str(s).endswith("/reading"))
    assert len(readings) == 2
    p2 = rdflib.URIRef("http://www.cidoc-crm.org/cidoc-crm/P2_has_type")
    o16 = rdflib.URIRef(crmsci + "O16_observed_value")
    o8i = rdflib.URIRef(crmsci + "O8i_was_observed_by")
    types = {}
    for r in readings:
        r = rdflib.URIRef(r)
        (value,) = list(rg.objects(r, o16))
        assert str(value) + "/reading" == str(r)
        (t,) = list(rg.objects(r, p2))
        types[str(value).rsplit("/", 1)[-1]] = str(t)
        assert len(list(rg.subjects(o8i, r))) == 1
    assert sorted(types.values()) == [RC + "dry", RC + "moist"]
    # the two colours stay two distinct property nodes
    assert len({k for k in types}) == 2


def test_RDF_A_COLOUR_WITHOUT_A_CONDITION_EMITS_NO_OBSERVATION(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    path = RDFExporter(str(tmp_path / "b.ttl"), format="turtle").export_single_graph(
        _graph(("p", "bruno", None)))
    rg = rdflib.Graph().parse(path, format="turtle")
    assert not [s for s in rg.subjects() if str(s).endswith("/reading")]
