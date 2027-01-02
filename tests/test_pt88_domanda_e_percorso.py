"""MICRO-PT88 (E.D., 20 Dec 2026) · the research question of a study, and the
schema of the path file.

1. «La domanda di ricerca è una proprietà dello studio»: StudyNode declares
   ``research_question`` among its ``fields`` (node datamodel 1.6.83), text in
   a natural language, labelled EN + IT in datamodel_translations
   (``node_elements``, 1.38), projected as crm:P17_was_motivated_by →
   crm:E89_Propositional_Object (crm:P190) and read back. A study that kept its
   question in the description gets a PROPOSAL, never a rewrite.
2. The schema of ``.empath.json`` lives in spec/em-json beside em.json 1.1 and
   is published by the same script.
"""
import json
from pathlib import Path

import pytest

from s3dgraphy import api
from s3dgraphy.graph import Graph
from s3dgraphy.hdto import declare_hdto, read_hdto, research_question_proposal
from s3dgraphy.nodes.study_node import StudyNode

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "src" / "s3dgraphy" / "JSON_config"
SPEC = ROOT / "spec" / "em-json"
QUESTION = "When was the nave rebuilt, and with which materials?"


def _dm():
    return json.loads((CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))


# ── 1 · the datamodel ──────────────────────────────────────────────────────

def test_the_question_is_a_declared_field_of_the_study():
    dm = _dm()
    assert dm["s3Dgraphy_data_model_version"] == "1.6.119"
    field = dm["hdto_nodes"]["StudyNode"]["fields"]["research_question"]
    assert field["type"] == "string" and field["required"] is False
    assert field["natural_language"] is True
    assert field["label"] == "Research question"
    assert field["mapping"]["cidoc"] == "crm:P17_was_motivated_by → crm:E89_Propositional_Object"
    # not a node element of a unit, not a quale: a field of the study only
    unit = dm["stratigraphic_nodes"]["StratigraphicNode"]["properties"]
    assert "research_question" not in unit


def test_p17_admits_a_study_and_e89_exists():
    from s3dgraphy import cidoc_registry
    p17 = cidoc_registry.lookup("P17_was_motivated_by")
    e89 = cidoc_registry.lookup("E89_Propositional_Object")
    assert p17 and e89
    assert "E7" in json.dumps(p17)          # domain E7 Activity; HC9 ⊑ E65 ⊑ E7


def test_the_label_is_translated_en_and_it():
    from s3dgraphy.tools import datamodel_i18n as I18N
    tr = json.loads((CONFIG / "datamodel_translations.json").read_text(encoding="utf-8"))
    assert tr["version"] == "1.56"
    assert I18N.node_element_label("research_question", "en") == "Research question"
    assert I18N.node_element_label("research_question", "it") == "Domanda di ricerca"
    assert I18N.translate("node_elements", "research_question", "scope_note", "it").startswith("USARE")


# ── the node, the chain ────────────────────────────────────────────────────

def test_the_node_writes_it_only_when_said():
    assert "research_question" not in StudyNode("s1").data
    assert StudyNode("s2", research_question=QUESTION).data["research_question"] == QUESTION


def _study_graph(question=QUESTION, description=""):
    g = Graph(graph_id="pt88")
    study = {"name": "Nave", "code": "NV26"}
    if question:
        study["research_question"] = question
    declare_hdto(g, study=study, about={"name": "Church"})
    if description:
        s = next(n for n in g.nodes if n.node_type == "study")
        s.description = description
    return g


def test_declare_and_read_the_question():
    g = _study_graph()
    assert read_hdto(g)["study"]["research_question"] == QUESTION
    assert read_hdto(_study_graph(question=None))["study"]["research_question"] is None


# ── RDF ────────────────────────────────────────────────────────────────────

def test_rdf_projects_p17_e89_p190_and_reads_it_back():
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.importer.rdf_importer import import_rdf
    g = _study_graph()
    ttl = api.project_ttl(g)
    store = rdflib.Graph().parse(data=ttl, format="turtle")
    CRM = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    rows = list(store.query(
        "SELECT ?s ?q ?t WHERE { ?s <%s> ?q . ?q a <%s> ; <%s> ?t }"
        % (CRM.P17_was_motivated_by, CRM.E89_Propositional_Object,
           CRM.P190_has_symbolic_content)))
    assert len(rows) == 1 and str(rows[0][2]) == QUESTION
    # the minted proposition is not a node: no dcterms:identifier
    DCT = rdflib.namespace.DCTERMS
    assert (rows[0][1], DCT.identifier, None) not in store
    graphs, warnings = import_rdf(ttl, fmt="turtle")
    back = [n for gg in graphs for n in gg.nodes if n.node_type == "study"]
    assert back and back[0].data.get("research_question") == QUESTION
    assert not [w for w in warnings if "P17" in w or "research_question" in w]


def test_no_question_no_triple():
    pytest.importorskip("rdflib")
    ttl = api.project_ttl(_study_graph(question=None))
    assert "P17_was_motivated_by" not in ttl


# ── the gentle migration ───────────────────────────────────────────────────

def test_a_question_in_the_description_is_proposed_not_moved():
    g = _study_graph(question=None,
                     description="Trench in the nave. Why was the floor raised? Two campaigns.")
    prop = research_question_proposal(g)
    assert prop == {"study_id": prop["study_id"], "question": "Why was the floor raised?",
                    "from": "description"}
    s = next(n for n in g.nodes if n.node_type == "study")
    assert "research_question" not in s.data            # nothing written


def test_no_proposal_when_said_or_absent():
    assert research_question_proposal(_study_graph(description="Why? ")) is None
    assert research_question_proposal(_study_graph(question=None,
                                                   description="No question here.")) is None
    assert research_question_proposal(Graph(graph_id="empty")) is None


# ── 2 · the schema of the path file ────────────────────────────────────────

jsonschema = pytest.importorskip("jsonschema")
PATH_SCHEMA = json.loads((SPEC / "em-path.v1.schema.json").read_text(encoding="utf-8"))
V = jsonschema.Draft202012Validator(PATH_SCHEMA)


def test_the_path_schema_is_well_formed_and_versioned():
    jsonschema.Draft202012Validator.check_schema(PATH_SCHEMA)
    assert PATH_SCHEMA["$id"] == "https://w3id.org/extendedmatrix/schemas/em-path.v1.schema.json"
    assert PATH_SCHEMA["properties"]["version"]["const"] == 1
    assert PATH_SCHEMA["properties"]["kind"]["const"] == "em-path"


def test_the_path_schema_accepts_what_the_writers_write():
    site = {"kind": "em-path", "version": 1, "door": "reconstruct",
            "have": ["drawings", "3d-survey", "hdt"],
            "from": "extendedmatrix.org/find-your-path"}
    assert not list(V.iter_errors(site))
    fixture = ROOT.parent / "EMStudio" / "frontend" / "testdata" / "reconstruct.empath.json"
    if fixture.is_file():
        assert not list(V.iter_errors(json.loads(fixture.read_text(encoding="utf-8"))))


@pytest.mark.parametrize("bad", [
    {"kind": "em-path", "version": 1, "door": "dig-a-hole"},
    {"kind": "em.json", "version": 1, "door": "inspect"},
    {"kind": "em-path", "version": 2, "door": "inspect"},
    {"kind": "em-path", "version": 1},
    {"kind": "em-path", "version": 1, "door": "inspect", "extra": True},
])
def test_the_path_schema_refuses(bad):
    assert list(V.iter_errors(bad))


def test_the_doors_are_those_of_the_header():
    """The seven doors of the file are the seven of header.em_path (em.json 1.1)."""
    v11 = json.loads((SPEC / "em.v1.1.schema.json").read_text(encoding="utf-8"))
    said = v11["$defs"]["header"]["properties"]["em_path"]["properties"]["door"]["description"]
    assert set(PATH_SCHEMA["properties"]["door"]["enum"]) == {d.strip() for d in said.split("|")}


def test_the_publisher_publishes_it():
    import importlib.util
    spec = importlib.util.spec_from_file_location("publish_site", SPEC / "tools" / "publish_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert "em-path.v1.schema.json" in mod.SCHEMAS
    index = mod._schemas_index("abc1234")
    assert 'href="em-path.v1.schema.json"' in index and "em-path 1" in index
    copy = json.loads(mod._schema_copy("em-path.v1.schema.json", "abc1234"))
    assert copy["$comment"].startswith("PUBLISHED COPY") and "em-path.v1.schema.json" in copy["$comment"]
