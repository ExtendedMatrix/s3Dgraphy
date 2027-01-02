"""MICRO-PYA8 (E.D., 29 Dec 2026) · nothing that says something in ``node.data``:
the conversion, once and without losses, the horizons of a container, the span of
an acquisition in RDF, the free licences of a vocabulary."""
import copy
import json

import pytest

from s3dgraphy import api, data_to_nodes as D
from s3dgraphy.container import build_container, parse_container
from s3dgraphy.undeclared import known_keys

ORCID = "0000-0002-1825-0097"


def _n(i, kind, **data):
    return {"id": i, "node_type": kind, "name": i, "description": "", "data": data}


def _e(a, kind, b):
    return {"id": f"{a}_{kind}_{b}", "source": a, "target": b, "edge_type": kind}


def _doc():
    return {"header": {"format": "em.json", "version": "1.1"}, "graph": {
        "graph_id": "g", "name": "g",
        "nodes": [
            _n("US1", "US"),
            _n("P1", "property", property_type="height", value="2", author=ORCID, qualifier="inferred"),
            _n("X1", "extractor", author="Ada Rossi", note="read twice"),
            _n("D1", "document", year="1870"),
            _n("A1", "dtc_acquisition", dtc_kind="photo", operator={"id": ORCID, "label": "Ada Rossi"},
               camera="DJI Mavic 3E", date_first="2026-03-01", date_last="2026-03-04",
               license="CC-BY-4.0", rights_holder="Parco archeologico"),
            _n("R1", "resource", url="a.jpg"),
            _n("S1", "dtc_process", dtc_kind="format_conversion", tool={"name": "Metashape", "version": "2.1"},
               performed_at="2026-03-05"),
        ],
        "edges": [_e("US1", "has_property", "P1"), _e("P1", "has_data_provenance", "X1"),
                  _e("X1", "extracted_from", "D1"), _e("A1", "dtc_had_output", "R1")]}}


def _old_keys(graph):
    return sorted((n.node_type, k) for n in graph.nodes for k in (getattr(n, "data", None) or {})
                  if D.movable(n.node_type, k))


def test_the_opening_moves_everything_once():
    container, warnings = parse_container(_doc())
    g = container.active()
    assert _old_keys(g) == []
    assert g.moved_from_data["noted"] == []
    assert len([w for w in warnings if w.startswith("DATI SPOSTATI NEI NODI")]) == 1
    out = {(e.edge_source, e.edge_type): g.find_node_by_id(e.edge_target) for e in g.edges}
    assert D.author_name(g, g.find_node_by_id("X1")).strip() == "Ada Rossi"
    assert out[("P1", "has_author")].node_id == out[("A1", "has_author")].node_id
    assert str(D.date_of(g, g.find_node_by_id("D1"))) == "1870"
    assert D.qualifier_of(g, g.find_node_by_id("P1")) == "inferred"
    assert out[("A1", "dtc_happened_on_device")].data["model"] == "DJI Mavic 3E"
    assert out[("A1", "has_license")].node_type == "license"
    assert D.rights_holders(g, "A1") == ["Parco archeologico"]
    a = g.find_node_by_id("A1").data
    assert (a["act_start"], a["act_end"]) == ("2026-03-01", "2026-03-04")
    s = g.find_node_by_id("S1").data
    assert s["software"][0]["name"] == "Metashape" and s["date"] == "2026-03-05"
    assert any(e.edge_type == "is_about" and e.edge_target == "X1" for e in g.edges)
    assert not any(e.edge_type == "generic_connection" for e in g.edges)
    # saved and opened again: nothing left to move, the same graph
    doc = build_container(container)
    again, warnings = parse_container(copy.deepcopy(doc))
    assert again.active().moved_from_data["moved"] == {}
    assert {n.node_id for n in again.active().nodes} == {n.node_id for n in g.nodes}


def test_two_people_who_open_the_same_file_make_the_same_nodes():
    a, b = (parse_container(_doc())[0].active() for _ in range(2))
    assert {n.node_id for n in a.nodes} == {n.node_id for n in b.nodes}
    assert {(e.edge_source, e.edge_type, e.edge_target) for e in a.edges} \
        == {(e.edge_source, e.edge_type, e.edge_target) for e in b.edges}


def test_a_value_whose_place_is_taken_becomes_a_note():
    doc = _doc()
    a1 = next(n for n in doc["graph"]["nodes"] if n["id"] == "A1")
    a1["data"]["act_start"] = "2025-01-01"
    g = parse_container(doc)[0].active()
    assert g.find_node_by_id("A1").data["act_start"] == "2025-01-01"
    assert ("A1", "date_first") in g.moved_from_data["noted"]
    assert any("2026-03-01" in (n.description or "") for n in g.nodes if n.node_type == "comment")


def test_only_the_keys_asked_are_moved():
    g, _w = api.load_emjson(_doc())                     # an open document is read as it is
    assert ("extractor", "author") in _old_keys(g)
    done = D.migrate(g, [("extractor", "note")])
    assert done["moved"] == {("extractor", "note"): 1}
    assert ("extractor", "author") in _old_keys(g) and ("extractor", "note") not in _old_keys(g)


def test_a_file_is_converted_and_an_open_document_is_not(tmp_path):
    p = tmp_path / "old.em.json"
    p.write_text(json.dumps(_doc()), encoding="utf-8")
    assert _old_keys(api.load_emjson_file(str(p))[0]) == []
    assert _old_keys(api.load_container_file(str(p))[0].active()) == []
    assert ("dtc_process", "tool") in _old_keys(api.load_emjson(_doc())[0])


def test_no_key_that_moves_is_declared_too():
    """A key is either information with its place, or declared: never both. One
    exception (MICRO-VOC1): a property's ``concept`` moves when it has an IRI, and
    stays, declared, when it is a word alone, that has no place in the graph."""
    from s3dgraphy.nodes.base_node import Node
    for kind in list(Node.node_type_map):
        both = set(D.moves_of(kind)) & set(known_keys(kind) or ())
        both -= {"concept"} if kind == "property" else set()
        assert not both, (kind, both)


def test_the_span_of_an_acquisition_survives_rdf():
    g = parse_container(_doc())[0].active()
    ttl = api.project_ttl(g)
    ttl = ttl if isinstance(ttl, str) else ttl[0]
    assert "2026-03-01" in ttl and "2026-03-04" in ttl


@pytest.mark.parametrize("licence", ["SPDX:GPL-2.0-or-later", "GPL-3.0-only", "GPL-2.0+", "LGPL-3.0-or-later",
                                     "AGPL-3.0-only", "EUPL-1.2", "MPL-2.0", "Apache-2.0", "MIT", "BSD-3-Clause"])
def test_a_free_licence_lets_a_vocabulary_travel(licence):
    from s3dgraphy import vocabularies as V
    assert V.tier_for_license(licence) == "B" and V.free_licence(licence)
    assert V.check_tier("B", licence) is None and V.check_tier("C", licence) is None
    assert V.check_tier("A", licence)


def test_what_is_not_free_stays_here():
    from s3dgraphy import vocabularies as V
    for licence in ("LicenseRef-GPL", "proprietary", "GPL", "", None, "SSPL-1.0", "BUSL-1.1"):
        assert V.tier_for_license(licence) == "C" and not V.free_licence(licence)


def test_a_module_names_the_lists_of_its_file():
    from s3dgraphy.vocabularies import carried_scheme_version as c
    base = "https://example.org/v/us/"
    assert c({base + "2.3/": "1", base + "2.4/": "1"}, base) == (True, "1")
    assert c({base + "2.3/": "1", base + "2.4/": "2"}, base) == (True, "1, 2")
    assert c({base + "2.3/": "1", "https://example.org/v/ut/1/": "1"}, base) == (False, None)
    assert c({}, base) == (False, None)


def _gpl_package(tmp_path, attribution):
    import hashlib
    base = "https://example.org/v/us/"
    ttl = "@prefix s: <http://www.w3.org/2004/02/skos/core#> .\n@prefix o: <http://www.w3.org/2002/07/owl#> .\n"
    for code in ("2.3", "2.4"):
        ttl += (f'<{base}{code}/> a s:ConceptScheme ; o:versionInfo "1.0.0" .\n'
                f'<{base}{code}/a> a s:Concept ; s:inScheme <{base}{code}/> ; s:prefLabel "voce {code}"@it .\n')
    root = tmp_path / "pkg"
    (root / "data").mkdir(parents=True)
    (root / "data" / "us.ttl").write_text(ttl, encoding="utf-8")
    said = f'attribution = "{attribution}"\n' if attribution else ""
    (root / "em-extension.toml").write_text(
        'schema_version = "1.0.0"\nid = "thes"\nversion = "1.0.0"\nname = "Thes"\nmaintainer = "Ada"\n'
        'license = ["SPDX:CC-BY-4.0"]\n[data]\nroot = "data/"\n[[data.vocabularies]]\npath = "us.ttl"\n'
        f'scheme = "{base}"\nversion = "1.0.0"\nlicense = "SPDX:GPL-2.0-or-later"\ntier = "B"\n{said}'
        f'digest = "sha256:{hashlib.sha256(ttl.encode()).hexdigest()}"\n', encoding="utf-8")
    return root, base


def test_a_gpl_module_is_installed_from_inside_with_its_licence(tmp_path, monkeypatch):
    monkeypatch.setenv("EM_VOCABULARIES_DIR", str(tmp_path / "vocab"))
    from s3dgraphy import vocabularies as V
    root, base = _gpl_package(tmp_path, "Ada and the contributors")
    row = V.install_extension_vocabularies(root)["installed"][0]
    assert row["status"] == "ready" and row["license"] == "GPL-2.0-or-later"
    assert row["attribution"] == "Ada and the contributors" and row["schemes"] == [base + "2.3/", base + "2.4/"]
    assert V.vocab_package_bytes(row["id"])            # it may be passed on


def test_a_free_licence_without_its_attribution_is_refused(tmp_path):
    from s3dgraphy import vocabularies as V
    root, _base = _gpl_package(tmp_path, "")
    assert any("attribution" in p for p in V.plan_extension_vocabularies(root)["problems"])
