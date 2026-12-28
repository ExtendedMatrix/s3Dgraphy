"""MICRO «il diario e tre difetti» (E.D. 15 Dec 2026, points 1 and 3 of the
rationale of the seven decisions).

1. THE DIARY IS A DOCUMENT. The field journal is a DocumentNode typed
   ``field_documentation`` / ``field_journal`` (em_document_types 2.5): the
   type is a fourth datum, declared and optional, from the vocabulary of the
   document types (SKOS em-document-type of ExtendedMatrix/vocabularies), not
   a closed list in the code. No new node type.
2. THE MODE IS SAID IN THE TECHNIQUE: ``command`` / ``comando``, ``diary`` /
   ``diario`` (docs/dtc-profile.md).
3. THREE DEFECTS: the state of recovery is of a movable object (an RSF is
   refused); a find out of a bag needs the bag (None refused as well as
   empty); the property is written by a public ``sampling.set_property``.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from s3dgraphy import api
from s3dgraphy import sampling as S
from s3dgraphy.graph import Graph
from s3dgraphy.mappings.value_terms import closed_fields
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.stratigraphic_node import (ReusedSpecialFind, SpecialFindUnit,
                                                StratigraphicUnit)
from s3dgraphy.profiles.core import core_document_types

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG = ROOT / "src" / "s3dgraphy" / "JSON_config"


def _types():
    return json.loads((CONFIG / "em_document_types.json").read_text(encoding="utf-8"))


# ── 1 · the diary is a document ─────────────────────────────────────────────

def test_the_field_journal_is_a_type_of_document():
    doc = _types()
    assert doc["metadata"]["version"] in ("2.5", "2.6")
    assert "field_journal" in doc["metadata"]["changelog"]["2.5"]
    field = doc["document_types"]["field_documentation"]
    assert list(field["subtypes"]) == ["field_journal", "record_sheet", "excavation_report"]
    assert field["vocabulary_mappings"]["cidoc_crm"] == {"class": "E31_Document",
                                                         "property": "P70_documents"}
    journal = field["subtypes"]["field_journal"]
    assert "GUARANTEE of the act" in journal["description"]
    assert "FILES of the document" in journal["description"]
    assert "oral_source" in doc["document_types"]["historical_documentation"]["subtypes"]


def test_nothing_is_invented_no_aat_from_memory():
    doc = _types()["document_types"]
    for entry in (doc["field_documentation"], *doc["field_documentation"]["subtypes"].values(),
                  doc["historical_documentation"]["subtypes"]["oral_source"]):
        assert entry["vocabulary_mappings"]["getty_aat"] is None
        assert "never from memory" in entry["vocabulary_mappings"]["_getty_aat_note"]


def test_the_type_is_read_by_the_vocabulary_not_by_a_list_in_the_code():
    allowed = closed_fields("DocumentNode")
    assert "field_documentation" in allowed["document_type"]
    assert {"field_journal", "record_sheet", "excavation_report", "oral_source"} \
        <= set(allowed["document_subtype"])
    core = core_document_types()
    assert core["field_journal"]["category"] == "field_documentation"
    assert core["oral_source"]["category"] == "historical_documentation"


def test_no_new_node_type_and_the_three_axes_untouched():
    nodes = json.loads((CONFIG / "s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    text = json.dumps(nodes)
    assert "FieldJournal" not in text and "DiaryNode" not in text
    assert "FOURTH datum" in DocumentNode.__doc__ and "field_journal" in DocumentNode.__doc__


def test_the_type_travels_with_the_other_data_in_emjson():
    g = Graph("diario")
    g.add_node(DocumentNode("D.01", "D.01", description="Giornale di scavo 2026",
                            role="analytical", content_nature="2d_object",
                            data={"document_type": "field_documentation",
                                  "document_subtype": "field_journal"}))
    g2, _ = api.load_emjson(api.graph_to_emjson(g))
    d = g2.find_node_by_id("D.01")
    assert (d.data["document_type"], d.data["document_subtype"]) == \
        ("field_documentation", "field_journal")
    assert d.data["role"] == "analytical" and d.data["content_nature"] == "2d_object"


# ── 2 · the mode is said in the technique ───────────────────────────────────

def test_the_two_words_of_the_mode_are_written_in_the_dtc_profile():
    text = (ROOT / "docs" / "dtc-profile.md").read_text(encoding="utf-8")
    i = text.index("A recording is an act, not a document")
    j = text.index("The mode of a recording is said in the technique")
    assert j > i
    part = text[j:j + 2000]
    for word in ("`command` / `comando`", "`diary` / `diario`", "transformation.technique",
                 "unknown", "MODE_WORDS", "field_journal"):
        assert word in part, word


# ── 3a · the state of recovery is of a movable object ───────────────────────

def _site() -> Graph:
    g = Graph("difetti")
    g.add_node(StratigraphicUnit("US1", "1"))
    g.add_node(SpecialFindUnit("SF1", "F001"))
    g.add_node(ReusedSpecialFind("RSF1", "R001"))
    return g


def test_an_sf_is_left_in_situ_or_lifted():
    g = _site()
    S.set_recovery_state(g, "SF1", "lifted")
    assert [p.value for p in S.properties_of(g, "SF1", "recovery_state")] == ["lifted"]


def test_an_rsf_is_neither_in_situ_nor_lifted_and_says_why():
    g = _site()
    for state in S.RECOVERY_STATES:
        with pytest.raises(ValueError) as err:
            S.set_recovery_state(g, "RSF1", state)
        assert "spolium in a wall" in str(err.value) and "movable" in str(err.value)
    assert S.properties_of(g, "RSF1", "recovery_state") == []


def test_what_is_not_a_find_has_no_state_of_recovery():
    g = _site()
    for nid in ("US1", "nobody"):
        with pytest.raises(KeyError):
            S.set_recovery_state(g, nid, "lifted")
    assert S.properties_of(g, "US1", "recovery_state") == []


# ── 3b · a find out of a bag needs the bag ──────────────────────────────────

@pytest.mark.parametrize("container", ["", "   ", None])
def test_no_bag_no_find_out_of_it(container):
    g = _site()
    before = {n.node_id for n in g.nodes}
    with pytest.raises(ValueError) as err:
        S.find_out_of_bag(g, "US1", container, "SF9")
    assert "needs the bag" in str(err.value)
    assert {n.node_id for n in g.nodes} == before          # nothing written, no bag «None»
    with pytest.raises(ValueError):
        S.set_from_container(g, "SF1", container, unit_id="US1")
    assert not [e for e in g.edges if e.edge_type == S.TAKEN_OUT_OF]


def test_with_its_bag_the_find_comes_out_as_before():
    g = _site()
    f = S.find_out_of_bag(g, "US1", "P031", "SF9")
    assert isinstance(f, SpecialFindUnit)
    assert S.from_container(g, "SF9") == "P031"


# ── 3c · the property has a public name ─────────────────────────────────────

def test_set_property_is_public_and_the_old_name_its_alias():
    assert "set_property" in S.__all__
    assert S._property is S.set_property
    g = _site()
    pn = S.set_property(g, "SF1", "material_type", "bronze")
    assert pn.node_id == "SF1.material_type" and pn.value == "bronze"
    again = S.set_property(g, "SF1", "material_type", "copper alloy")
    assert again is pn and pn.value == "copper alloy"
    assert [e.edge_type for e in g.edges if e.edge_target == pn.node_id] == ["has_property"]
