"""MICRO-COL4 — the name of the RM in the ontology, and «visible» includes the
measure (decisions of E.D., 27 Dec 2026, 16:50).

1. ``em:StratigraphicRepresentation`` keeps its IRI, its label is «Epoch
   Representation Model»;
2. a stratigraphic unit measured on a model, with no areal, is visible in it;
   ``properties`` says which property.
"""
from __future__ import annotations

import itertools
import json
import pathlib

import rdflib
from rdflib.namespace import OWL, RDF, RDFS

from s3dgraphy import api
from s3dgraphy.geometry.proxy_recipe import write_measure
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.visible_in import models_showing, units_visible_in

CFG = pathlib.Path(__file__).resolve().parent.parent / "src" / "s3dgraphy" / "JSON_config"
EM = rdflib.Namespace("https://w3id.org/em/ontology#")


def test_the_label_is_the_epoch_s_and_the_iri_is_the_same():
    g = rdflib.Graph().parse(CFG / "em.ttl", format="turtle")
    term = EM.StratigraphicRepresentation
    assert (term, RDF.type, OWL.Class) in g
    assert list(g.objects(term, RDFS.label)) == [rdflib.Literal("Epoch Representation Model", lang="en")]
    (comment,) = g.objects(term, RDFS.comment)
    assert "The label changed on 27 December 2026" in comment and "the IRI did not" in comment
    # nobody else carries the old label, and no second class was born
    assert rdflib.Literal("Stratigraphic Representation Model", lang="en") not in set(g.objects(None, RDFS.label))
    assert (EM.EpochRepresentation, None, None) not in g


def test_the_datamodel_names_the_same_iri():
    dm = json.loads((CFG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    text = json.dumps(dm)
    assert '"uri": "em:StratigraphicRepresentation"' in text


def _measured():
    """US1 with a thickness taken on the model M — between two points clicked
    on it — and nothing drawn; US2 of the same room, not measured."""
    nodes = [{"id": u, "node_type": "US", "name": u, "data": {}} for u in ("US1", "US2")]
    nodes.append({"id": "M", "node_type": "resource", "name": "rilievo.glb",
                  "data": {"url": "r.glb", "resource_type": "3d_model"}})
    nodes += [{"id": x, "node_type": "extractor", "name": x, "data": {}} for x in ("X1", "X2")]
    g, _ = parse_emjson({"header": {"format": "em.json", "version": "1.0"},
                         "graphs": {"g": {"graph_id": "g", "name": "g", "nodes": nodes, "edges": []}}})
    api.place_reading(g, "X1", "M", {"geometry_kind": "point", "vertices": [[0.0, 0.0, 0.0]]})
    api.place_reading(g, "X2", "M", {"geometry_kind": "point", "vertices": [[0.0, 0.0, 0.6]]})
    ids = (f"w{n}" for n in itertools.count())
    out = write_measure(g, "US1", {"quale": "thickness", "value": 0.6, "unit": "m",
                                   "source": {"kind": "points", "extractor_ids": ["X1", "X2"]}},
                        new_id=lambda: next(ids))
    assert out["written"] and not out["warnings"]
    return g, out["property_id"]


def test_a_unit_measured_on_a_model_with_no_areal_is_visible_in_it():
    g, thickness = _measured()
    # nothing drawn: two points, no areal, no shape, no other bond to the model
    kinds = {n.data.get("geometry_kind") for n in g.nodes if n.node_type == "annotation_region"}
    assert kinds == {"point"}
    assert not [n for n in g.nodes if n.node_type == "semantic_shape"]
    assert {e.edge_type for e in g.edges if e.edge_source == "US1"} == {"has_property"}

    assert units_visible_in(g, "M") == [{"unit": "US1", "name": "US1", "via": ["annotation"],
                                         "properties": [thickness]}]
    assert g.find_node_by_id(thickness).name == "thickness"
    assert models_showing(g, "US1") == [{"model": "M", "name": "rilievo.glb", "via": ["annotation"]}]
    assert models_showing(g, "US2") == []


def test_the_decision_is_said_where_the_reading_is():
    import s3dgraphy.visible_in as v
    for text in (v.__doc__, v.units_visible_in.__doc__):
        assert "27 December 2026" in text and "areal" in text
