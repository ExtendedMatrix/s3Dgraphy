"""MICRO-PT54 (E.D., 12 Dec 2026) · the answers to PT51–PT53 that live here.

1. a work takes its CIDOC class from its declared scale (node datamodel
   1.6.74, ``scale.mapping.cidoc_by_value``), the rule of the kinds of an
   acquisition: a region or a territory is an E27 Site (⊂ E26), a building an
   E22, every other scale and no scale the default E24; em:FunctionalUnit is an
   E18, so a reader gets only the class written on the work. RDF and the
   mapper's catalog read it;
2. «E39 Actor» in the catalog is not an AI author by default: CIDOC-direct,
   AuthorAINode still offered; a direct record is the generic Node, never a US;
3. D1 written once (``crmdig:D1_Digital_Object``), the old spelling accepted;
4. the em.json schema names ``header.kind`` ``hdt``.
"""
from __future__ import annotations

import json
import pathlib

import pytest

from s3dgraphy import api
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.mappings import authoring as A

ROOT = pathlib.Path(__file__).resolve().parents[1]
CFG = ROOT / "src/s3dgraphy/JSON_config"
rdflib = pytest.importorskip("rdflib")
CRM = "http://www.cidoc-crm.org/cidoc-crm/"


def _dm():
    return json.loads((CFG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))


# ── 1 · the class of a work ─────────────────────────────────────────────────

def test_the_scale_declares_the_class_and_the_work_is_an_e18():
    dm = _dm()
    assert dm["s3Dgraphy_data_model_version"] == "1.6.102"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4); 1.6.77 MICRO-DM4 (the sample's symbol)
    fu = dm["group_nodes"]["GroupNode"]["subtypes"]["FunctionalUnitNodeGroup"]
    assert fu["mapping"]["cidoc"] == "E24 Physical Human-Made Thing"          # the default
    assert fu["em_extension"]["subclass_of"] == ["crm:E18_Physical_Thing"]
    by = fu["properties"]["scale"]["mapping"]["cidoc_by_value"]
    assert by["territory"]["cidoc"] == by["region"]["cidoc"] == "E27 Site"
    assert by["building"]["cidoc"] == "E22 Human-Made Object"
    assert set(by) <= set(fu["properties"]["scale"]["values"])
    assert "settlement" not in by and "component" not in by
    ttl = (CFG / "em.ttl").read_text(encoding="utf-8")
    block = ttl.split("em:FunctionalUnit\n", 1)[1].split("\n\n", 1)[0]
    assert "rdfs:subClassOf crm:E18_Physical_Thing" in block and "E24" not in block.split("rdfs:comment")[0]


def _types(tmp_path):
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    g = Graph("pt54")
    for i, sc in enumerate([None, "territory", "region", "building", "settlement"]):
        g.add_node(FunctionalUnitNodeGroup(node_id=f"w{i}", name=f"W{i}", scale=sc))
    p = tmp_path / "w.ttl"
    RDFExporter(str(p), format="turtle").export_single_graph(g)
    r = rdflib.Graph()
    r.parse(str(p), format="turtle")
    out = {}
    for s, o in r.subject_objects(rdflib.RDF.type):
        out.setdefault(str(s).rsplit("/", 1)[-1], set()).add(str(o))
    return p, out


def test_rdf_writes_the_class_of_the_declared_scale(tmp_path):
    _p, t = _types(tmp_path)
    E = lambda c: CRM + c
    assert E("E24_Physical_Human-Made_Thing") in t["w0"] and E("E18_Physical_Thing") in t["w0"]
    for w in ("w1", "w2"):                     # territory, region: a site, not made by hand
        assert {E("E27_Site"), E("E26_Physical_Feature")} <= t[w]
        assert E("E24_Physical_Human-Made_Thing") not in t[w]
    assert {E("E22_Human-Made_Object"), E("E24_Physical_Human-Made_Thing")} <= t["w3"]
    assert E("E24_Physical_Human-Made_Thing") in t["w4"] and E("E27_Site") not in t["w4"]


def test_the_work_comes_back_as_a_work_with_its_scale(tmp_path):
    from s3dgraphy.importer.rdf_importer import import_rdf
    p, _t = _types(tmp_path)
    graphs = import_rdf(str(p))[0]
    g = graphs[0] if isinstance(graphs, list) else graphs
    works = {n.node_id: n for n in g.nodes if n.node_id.startswith("w")}
    assert {type(n).__name__ for n in works.values()} == {"FunctionalUnitNodeGroup"}
    assert works["w1"].data.get("scale") == "territory" and works["w3"].data.get("scale") == "building"


def test_the_catalog_offers_the_classes_of_the_types_with_the_value():
    cat = {e["cidoc"]: e for e in api.mapping_target_catalog()}
    assert cat["E22 Human-Made Object"]["em_type"] == "FunctionalUnitNodeGroup"
    assert cat["E22 Human-Made Object"]["via"] == {"scale": "building"}
    assert cat["E27 Site"]["via"] == {"scale": "territory"}        # territory first (E.D. 13 Dec, MICRO-PT65)
    assert "via" not in cat["E24 Physical Human-Made Thing"]


XML = """<?xml version="1.0"?><root>
<Actor><Name>The Cyprus Institute</Name></Actor>
<Building><Name>Ayios Ioannis</Name></Building></root>"""


def _apply(tmp_path, rec, cidoc):
    src = tmp_path / "s.xml"
    src.write_text(XML, encoding="utf-8")
    m = {"source_settings": {"format_type": "xml", "record_path": f"/root/{rec}"},
         "column_mappings": {"Name": {"source_path": "Name", "is_id": True, "cidoc": cidoc}}}
    return m, api.mapping_apply(m, str(src), mode="bake")["graph"]


def test_a_record_mapped_to_e22_is_a_building(tmp_path):
    m, g = _apply(tmp_path, "Building", "E22 Human-Made Object")
    assert api.mapping_normalize(m)["column_mappings"]["Name"]["cidoc_via"] == {"scale": "building"}
    (n,) = [n for n in g.nodes if n.name == "Ayios Ioannis"]
    assert type(n).__name__ == "FunctionalUnitNodeGroup" and n.data == {"scale": "building"}


# ── 2 · E39 is not an AI ────────────────────────────────────────────────────

def test_e39_is_cidoc_direct_and_the_ai_author_is_only_a_candidate(tmp_path):
    # MICRO-PT73 (nodes 1.6.80): the AI author left E39 — no EM type claims the
    # class any more, so it is not in the catalog of the datamodel's classes;
    # a field mapped to it is still a CIDOC entity, never an AI
    catalog = {e["cidoc"]: e for e in api.mapping_target_catalog()}
    assert "E39 Actor" not in catalog
    sw = catalog["prov:SoftwareAgent"]
    assert sw["em_candidates"] == ["AuthorAINode"]
    m, g = _apply(tmp_path, "Actor", "E39 Actor")
    col = api.mapping_normalize(m)["column_mappings"]["Name"]
    assert col.get("cidoc_direct") is True and "node_type" not in col
    assert any("no EM node type implements 'E39 Actor'" in w
               for w in api.mapping_validate(m)["warnings"])
    (n,) = [n for n in g.nodes if n.name == "The Cyprus Institute"]
    assert type(n).__name__ == "CidocEntityNode" and n.node_type == "crm:E39_Actor"  # never a US; PT65: its class carried
    # named explicitly, the AI author is still there
    m["column_mappings"]["Name"]["node_type"] = "AuthorAINode"
    assert api.mapping_normalize(m)["column_mappings"]["Name"]["node_type"] == "AuthorAINode"


# ── 3 · D1 once ─────────────────────────────────────────────────────────────

def test_d1_is_written_once_and_the_old_spelling_reads_as_before():
    dm = _dm()
    spelled = set()

    def walk(o):
        if isinstance(o, dict):
            if "class" in o and isinstance(o.get("mapping"), dict):
                spelled.add(o["mapping"].get("cidoc"))
            for v in o.values():
                walk(v)
    walk(dm)
    assert "D1 Digital Object" not in spelled and "crmdig:D1_Digital_Object" in spelled
    assert dm["cidoc_spelling_transitions"]["D1 Digital Object"]["now"] == "crmdig:D1_Digital_Object"
    d1 = [e for e in api.mapping_target_catalog() if "D1_" in e["cidoc"] or e["cidoc"].startswith("D1 ")]
    assert [e["cidoc"] for e in d1] == ["crmdig:D1_Digital_Object"]
    assert d1[0]["em_type"] == "ResourceFileNode"
    assert {"RepresentationModelNode", "RepresentationModelDocNode",
            "RepresentationModelSpecialFindNode"} <= set(d1[0]["em_candidates"])

    def resolved(c):
        m = {"source_settings": {"format_type": "xml", "record_path": "/r"},
             "column_mappings": {"x": {"source_path": "x", "is_id": True, "cidoc": c}}}
        assert api.mapping_validate(m)["warnings"] == []
        return api.mapping_normalize(m)["column_mappings"]["x"]["node_type"]
    assert resolved("D1 Digital Object") == "RepresentationModelNode"     # as it did
    assert resolved("crmdig:D1_Digital_Object") == "ResourceFileNode"


# ── 4 · the kind of an HDT document ─────────────────────────────────────────

def test_the_schema_names_the_hdt_kind():
    schema = json.loads((ROOT / "spec/em-json/em.v1.1.schema.json").read_text(encoding="utf-8"))
    found = []

    def walk(o):
        if isinstance(o, dict):
            k = (o.get("properties") or {}).get("kind")
            if isinstance(k, dict) and "landscape" in str(k.get("description")):
                found.append(k["description"])
            for v in o.values():
                walk(v)
    walk(schema)
    (kind,) = found
    for k in ("site (the default)", "landscape", "element", "hdt"):
        assert k in kind
    assert "`hdt`" in (ROOT / "spec/em-json/SPEC-1.2-ED.md").read_text(encoding="utf-8")
