"""The mapping file as the contract of a data provider (SESSIONE registro
CIDOC, 18 Dec 2026): every target a mapping names must exist in the datamodel
or in the CIDOC registry, and the error says which column and which target."""

import json
from pathlib import Path

import pytest

from s3dgraphy.mappings import contract


def _mapping(columns, **extra):
    base = {"table_settings": {"format_type": "sqlite", "table_name": "t"},
            "column_mappings": {"id": {"is_id": True, "node_type": "US"}, **columns}}
    base.update(extra)
    return base


def test_a_good_mapping_holds():
    m = _mapping({
        "colore": {"node_type": "PropertyNode", "property_name": "Color"},
        "doc": {"node_type": "DocumentNode", "cidoc": "E31 Document"},
        # MICRO «cidoc senza tipo EM» (E.D. 24 Dec 2026): the CIDOC reading of a
        # value is its quale's — Definition declares none, inventory_number P48
        "cat": {"node_type": "PropertyNode", "property_name": "inventory_number",
                "cidoc_property": "crm:P48_has_preferred_identifier"},
        "camp": {"cidoc": "crmsci:S13_Sample"},
    }, relations=[{"source_column": "id", "target_column": "doc",
                   "edge_type": "has_documentation"}])
    assert contract.check_targets(m) == []


@pytest.mark.parametrize("column, needle", [
    ({"node_type": "StratigraficUnit"}, "node_type 'StratigraficUnit' is not a node type"),
    ({"node_type": "PropertyNode", "property_name": "Compaction"},
     "property_name 'Compaction' is not a quale"),
    ({"cidoc": "crmsci:S4_Observation"}, "cidoc 'crmsci:S4_Observation' is not a class"),
    ({"cidoc": "P46_is_composed_of"}, "cidoc 'P46_is_composed_of' is not a class"),
    ({"cidoc_property": "E22"}, "cidoc_property 'E22' is not a property"),
    ({"is_linked_entity": True, "cidoc": "E57", "link_cidoc": "P45_consist_of"},
     "link_cidoc 'P45_consist_of' is not a property"),
    ({"is_linked_entity": True, "cidoc": "E57", "link_edge_type": "made_of"},
     "link_edge_type 'made_of' is not an edge"),
])
def test_each_error_names_the_column_and_the_target(column, needle):
    errors = contract.check_targets(_mapping({"col_x": column}))
    assert len(errors) == 1, errors
    assert errors[0].startswith("column 'col_x': ") and needle in errors[0]


def test_edges_in_relations_and_epoch_mappings_are_checked():
    m = _mapping({"b": {"is_relation": True}},
                 relations=[{"source_column": "id", "target_column": "b", "edge_type": "coveres"},
                            {"source_column": "id", "target_column": "b", "cidoc": "P999_nothing"}],
                 epoch_mappings=[{"edge_type": "has_first_epoch"}, {"edge_type": "lives_in"}])
    errors = contract.check_targets(m)
    assert "relations[0]: edge_type 'coveres' is not an edge of the connections datamodel" in errors
    assert any(e.startswith("relations[1]: cidoc 'P999_nothing'") for e in errors)
    assert "epoch_mappings[1]: edge_type 'lives_in' is not an edge of the connections datamodel" in errors
    assert len(errors) == 3


def test_reverse_edges_and_claimed_terms_of_other_ontologies_pass():
    m = _mapping({"b": {"is_relation": True}, "s": {"cidoc": "hdto:HC9_Study"}},
                 relations=[{"source_column": "id", "target_column": "b",
                             "edge_type": "is_overlain_by"}])
    assert contract.check_targets(m) == []


def test_columns_that_are_not_property_nodes_are_not_checked_as_qualia():
    m = _mapping({
        "sito": {"is_filter": True, "property_name": "whatever"},
        "EXTRACTOR": {"node_type": "StratigraphicNode", "property_name": "extractor",
                      "is_attribute": True},
        "PERIOD": {"node_type": "EpochNode", "property_name": "period"},
        "PERIOD_START": {"node_type": "PropertyNode", "property_name": "periodStart"},
        "TYPE": {"node_type": "PropertyNode", "property_name": "usType"},
    })
    assert contract.check_targets(m) == []


def test_a_package_checks_every_record_and_link():
    package = {"source_settings": {"format_type": "xml"},
               "records": [{"key": "us", "record_path": "a",
                            "column_mappings": {"n": {"is_id": True, "node_type": "UZ"}}}],
               "record_links": [{"source": "us", "target": "us", "cidoc": "P46i_forms_part_of"},
                                {"source": "us", "target": "us", "edge_type": "nope"}]}
    errors = contract.check_targets(package)
    assert errors == [
        "records['us'] column 'n': node_type 'UZ' is not a node type of the EM datamodel "
        "(node registry, runtime types, stratigraphic codes)",
        "record_links[1]: edge_type 'nope' is not an edge of the connections datamodel"]


#: What the validator finds in the shipped mappings on 18 Dec 2026, MEASURED
#: and not corrected (a provider's file is changed by its provider, with a PR).
#: The test fails on a new error and on a repaired one — then strike it off.
KNOWN_TARGET_ERRORS = {
    "emdb/generic_specialfind_mapping.json": {"Dimensions", "Conservation"},
    "emdb/site_properties_mapping.json": {
        # Inorganic / Organic Components: struck off by MICRO-PYA1 (qualia 1.6.40)
        "Building Technique", "Measures",
        "Site", "Source PDF", "Source Page", "Notes"},
    "emdb/usm_mapping.json": {"BuildingTechnique"},
    # pyarchinit_us_mapping: struck off by MICRO-PT68 (1.6.9) — consistenza
    # → texture, inclusi / attivita / struttura in excluded_columns
    # source_list: struck off by MICRO-PT99 — Descrizione / TITLE → the
    # document's description, Url → its url, Tipo in excluded_columns
}


def test_the_shipped_mappings_are_measured():
    base = Path(contract.package_mappings()[0]).parent
    while base.name != "mappings":
        base = base.parent
    found = {}
    for path in contract.package_mappings():
        report = contract.validate_file(str(path))
        assert report["shape_errors"] == [], (path, report["shape_errors"])
        names = set()
        for error in report["errors"]:
            assert "property_name '" in error, error
            names.add(error.split("property_name '", 1)[1].split("'", 1)[0])
        if names:
            found[path.relative_to(base).as_posix()] = names
    assert found == KNOWN_TARGET_ERRORS


def test_the_command_line_names_file_and_error(capsys, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(_mapping({"q": {"cidoc": "E999 Nothing"}})), encoding="utf-8")
    assert contract.main([str(bad)]) == 1
    out = capsys.readouterr().out
    assert "FAIL" in out and "column 'q': cidoc 'E999 Nothing' is not a class" in out
