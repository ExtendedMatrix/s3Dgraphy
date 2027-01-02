"""MICRO-PT16 · spot heights from a mapped table (E.D., 8 Dec 2026: «possono
venire anche da mappe o da testimonianze di quote … un sistema di mapping di
file Excel, perché potrei avere epoche diverse nell'Excel e la cosa va resa
assolutamente modulare»).

* ``s3dgraphy.importer.spot_heights``: a mapping of kind ``spot_heights`` —
  repeated groups of columns declared once, the table category → epoch
  (modular, changed at import, never guessed), the type codes read from a
  vocabulary, the sentinels of «absent», depths or heights (row by row),
  the document and the campaign of a row, the preview and the report;
* the grammar it writes (node datamodel 1.6.67: ``spot_height`` widened);
* ``authoring.validate_mapping`` / ``apply_mapping`` and the registry take it;
* the two example mappings of the package «quote» (em-profiles) on the two
  real tables of the Amba bench, when they are beside.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from s3dgraphy.graph import Graph
from s3dgraphy.importer import spot_heights as S
from s3dgraphy.mappings import authoring as A
from s3dgraphy.nodes.epoch_node import EpochNode

ROOT = Path(__file__).resolve().parents[1]
GH = ROOT.parent
VOCAB = GH / "vocabularies" / "skos" / "spot-height-type.ttl"
PROFILE = GH / "em-profiles" / "profiles" / "quote"
BENCH = GH / "_cc-runs" / "banco-amba"

#: a vocabulary of spot-height types written HERE, so that the tests do not
#: depend on the sibling repository: two codes, the shape of the EM modules
MINI_TTL = """@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix owl:  <http://www.w3.org/2002/07/owl#> .
@prefix em:   <https://example.org/vocab/pq/> .

em: a skos:ConceptScheme ; owl:versionInfo "9.9.9" .

em:pq1 a skos:Concept ; skos:inScheme em: ; skos:notation "Pq1" ;
    skos:prefLabel "sull'interfaccia"@it ; skos:prefLabel "on the interface"@en ;
    skos:scopeNote "relation: on_interface — si interpola"@it .

em:pq2 a skos:Concept ; skos:inScheme em: ; skos:notation "Pq2" ;
    skos:prefLabel "limite inferiore"@it ;
    skos:scopeNote "relation: lower_bound"@it .
"""
SCHEME = "https://example.org/vocab/pq/"


def epochs_graph() -> Graph:
    g = Graph("pt16")
    for i, n, a, b in [("EP.GEO", "Non antropico", -100000, -100), ("EP.ANT", "Antico", -100, 299),
                       ("EP.TA", "Tardoantico", 300, 600), ("EP.MED", "Medievale", 601, 1500),
                       ("EP.MOD", "Moderno", 1800, 2026)]:
        g.add_node(EpochNode(i, n, start_time=a, end_time=b))
    return g


HEADER = ["ID", "X", "Y", "BOCCAF", "MISURA", "FONTE", "CAMPAGNA", "TA", "N_TA",
          "ANT_MAX", "N_ANT_MX", "N_ANT_MN", "ANT_MIN", "GEO", "N_GEO"]


def synthetic_rows():
    """20 rows: three categories (TA, ANT as a tract, GEO), two codes (Pq1,
    Pq2) and an unknown one (PQ9), a row of DEPTHS (S07), a row where every
    height is absent (S13: 0.00), a row without a position (S17), a value
    with a qualifier (S05: «<=21,40»), a comma decimal (S09)."""
    rows = []
    for i in range(1, 21):
        x, y = 1000.0 + i * 10, 2000.0 + i * 5
        collar = 30.0 + i * 0.1
        rows.append([f"S{i:02d}", x, y, collar, "quota", f"Relazione {1 + i % 3}",
                     "Campagna A" if i <= 10 else "Campagna B",
                     collar - 3, "Pq1", collar - 4, "Pq2", "Pq1", collar - 6, collar - 8, "Pq1"])
    rows[4][13] = "<=21,40"                        # S05: an upper bound, as written
    rows[6][4] = "profondità"                      # S07: depths from the collar
    rows[6][7], rows[6][9], rows[6][12], rows[6][13] = 3.0, 4.0, 6.0, 8.5
    rows[8][7] = "26,55"                           # S09: a comma decimal
    rows[12][7:] = [0.0, "", 0.0, "", "", 0.0, 0.0, ""]   # S13: every height absent
    rows[16][1], rows[16][2] = None, None          # S17: no position
    rows[18][8] = "PQ9"                            # S19: a code the vocabulary does not have
    return rows


def write_xlsx(path: Path) -> Path:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "punti"
    ws.append(HEADER)
    for r in synthetic_rows():
        ws.append(r)
    wb.save(path)
    return path


def write_ods(path: Path, header, rows) -> Path:
    """A minimal OpenDocument spreadsheet (content.xml only), as LibreOffice
    writes cells: numbers with office:value, text in text:p, a repeated cell."""
    def cell(v):
        if v is None or v == "":
            return '<table:table-cell table:number-columns-repeated="1"/>'
        if isinstance(v, (int, float)):
            return f'<table:table-cell office:value-type="float" office:value="{v}"><text:p>{v}</text:p></table:table-cell>'
        from xml.sax.saxutils import escape
        return f'<table:table-cell office:value-type="string"><text:p>{escape(str(v))}</text:p></table:table-cell>'
    body = "".join("<table:table-row>" + "".join(cell(v) for v in r) + "</table:table-row>" for r in [header] + rows)
    xml = ('<?xml version="1.0" encoding="UTF-8"?><office:document-content '
           'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
           'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
           'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:spreadsheet>'
           f'<table:table table:name="Foglio1">{body}'
           '<table:table-row table:number-rows-repeated="1048000"><table:table-cell table:number-columns-repeated="1024"/></table:table-row>'
           '</table:table></office:spreadsheet></office:body></office:document-content>')
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        zf.writestr("content.xml", xml)
    return path


def synthetic_mapping(vocab_path: Path) -> dict:
    return {
        "name": "sintetico", "kind": "spot_heights", "version": "1.0",
        "source_settings": {"format_type": "xlsx", "sheet_name": "punti"},
        "spot_heights": {
            "prefix": "syn",
            "record": {"id": "ID", "document": None, "source": "FONTE", "campaign": "CAMPAGNA"},
            "position": {"x": "X", "y": "Y"}, "crs": "EPSG:3004",
            "heights": "absolute",
            "heights_by": {"column": "MISURA", "values": {"profondità": "depth"}},
            "reference": {"column": "BOCCAF", "collar": True, "label": {"it": "boccaforo", "en": "collar"}},
            "absent": [0, "", "nr"],
            "vocabulary": {"scheme": SCHEME, "path": str(vocab_path)},
            "groups": {"top": {"max": "{key}", "type_max": "N_{key}"},
                       "tract": {"max": "{key}_MAX", "type_max": "N_{key}_MX", "type_min": "N_{key}_MN",
                                 "min": "{key}_MIN"}},
            "categories": [{"key": "TA", "group": "top", "label": {"it": "tardoantico"}},
                           {"key": "ANT", "group": "tract"},
                           {"key": "GEO", "group": "top", "natural": True}],
            "epochs": {"TA": "Tardoantico", "ANT": "Antico", "GEO": "Non antropico"},
        }}


@pytest.fixture
def synth(tmp_path):
    v = tmp_path / "pq.ttl"
    v.write_text(MINI_TTL, encoding="utf-8")
    return write_xlsx(tmp_path / "sintetico.xlsx"), synthetic_mapping(v)


# ── the datamodel and the rule ───────────────────────────────────────────────

def test_the_grammar_is_declared():
    dm = json.loads((ROOT / "src/s3dgraphy/JSON_config/s3Dgraphy_node_datamodel.json").read_text(encoding="utf-8"))
    assert dm["s3Dgraphy_data_model_version"] == "1.6.119"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.); 1.6.68 MICRO-PT18
    shape = dm["paradata_nodes"]["ParadataNode"]["subtypes"]["ExtractorNode"]["properties"]["spot_height"]["shape"]
    for k in ("vocabulary", "concept_max", "concept_min", "qualifier_max", "qualifier_min", "reference",
              "text", "source", "record", "natural", "category_concept"):
        assert k in shape, k
    vr = json.loads((ROOT / "src/s3dgraphy/JSON_config/em_visual_rules.json").read_text(encoding="utf-8"))
    assert vr["version"] in ("1.6.60", "1.6.61", "1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "1.6.60" in vr["_changelog"]  # 1.6.61 MICRO-PT19
    d = vr["render_modes"]["extractors_in_space"]["draw_as"]
    # MICRO-PT19: the «circle» of PT16 was a form the language does not have; it is read as the EM glyph
    # MICRO-PT21: no «extruded» on the extractors (the core is the USD's); read as the glyph
    assert d["options"] == ["glyph"] and d["default"] == "glyph" and d["aliases"]["circle"] == "glyph"
    assert d["aliases"]["extruded"] == "glyph" and "extruded" not in d


# ── values ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw, value, low, q", [
    ("45,90", 45.9, None, None), (21.4, 21.4, None, None), ("<=36,90", 36.9, None, "le"),
    ("≥ 3", 3.0, None, "ge"), ("30,80 c.ca", 30.8, None, "approx"), ("45,00 (circa)", 45.0, None, "approx"),
    ("25,00-30,00", 30.0, 25.0, "range"), ("- 3,50 «Dal piano del nuovo fabbricato»", -3.5, None, None),
    ("–1,80", -1.8, None, None)])
def test_values_are_read_as_written(raw, value, low, q):
    p = S.parse_value(raw)
    assert p["value"] == pytest.approx(value) and p["low"] == (None if low is None else pytest.approx(low))
    assert p["qualifier"] == q and not p["problem"]


def test_absent_and_unreadable():
    for v in (0, 0.0, "0,00", "", None, "nr", "NR"):
        assert S.parse_value(v, [0, "", "nr"])["absent"], v
    assert S.parse_value("+ 1,,80")["problem"]
    assert S.parse_value("Basolato")["problem"]


# ── columns: groups declared once, letters, propose ──────────────────────────

def test_a_group_is_declared_once_and_applied_to_many(synth):
    path, m = synth
    src = S.read_source(str(path), m["source_settings"])
    cats = {c["key"]: c for c in S.categories_of(m["spot_heights"], S._Columns(src["header"]))}
    assert set(cats) == {"TA", "ANT", "GEO"}
    assert [src["header"][cats["ANT"]["columns"][r]] for r in ("max", "type_max", "type_min", "min")] == \
        ["ANT_MAX", "N_ANT_MX", "N_ANT_MN", "ANT_MIN"]
    assert src["header"][cats["GEO"]["columns"]["type_max"]] == "N_GEO"


def test_columns_by_letter_and_offset(synth):
    path, m = synth
    m["spot_heights"]["groups"]["by_offset"] = {"max": "+0", "type_max": "+1", "type_min": "+2", "min": "+3"}
    m["spot_heights"]["categories"][1] = {"key": "ANT", "group": "by_offset", "at": "@J"}
    m["spot_heights"]["record"]["id"] = "@A"
    p = S.preview(m, str(path), rows=2)
    assert p["categories"][1]["columns"] == {"max": "ANT_MAX (J)", "type_max": "N_ANT_MX (K)",
                                             "type_min": "N_ANT_MN (L)", "min": "ANT_MIN (M)"}
    assert p["records"][0]["id"] == "S01"


def test_propose_finds_the_repeated_groups():
    amba = ["NOME", "BOCCAF", "MOD", "N_MOD", "AL_M_MAX", "N_AL_M", "AL_M_MIN", "TA", "N_TA", "GEO", "N_GEO",
            "ST_I_MAX", "N_ST_I_MX", "N_ST_I_MN", "ST_I_MIN", "S_A1_MAX", "N_S_A1_MX", "N_S_A1_MN", "S_A1_MIN"]
    pr = S.propose(amba)
    by = {c["key"]: c for c in pr["categories"]}
    assert set(by) == {"MOD", "AL_M", "TA", "GEO", "ST_I", "S_A1"}
    g = by["ST_I"]["group"]
    assert by["S_A1"]["group"] == g and pr["groups"][g] == {
        "max": "{key}_MAX", "min": "{key}_MIN", "type_max": "N_{key}_MX", "type_min": "N_{key}_MN"}
    assert by["MOD"]["group"] == by["TA"]["group"] == by["GEO"]["group"]
    assert by["AL_M"]["columns"] == {"max": "AL_M_MAX", "min": "AL_M_MIN", "type_max": "N_AL_M"}
    # the 2011 sheets: «#st.in.max» is the code column of «st.in.max»
    pr2 = S.propose(["Nome", "TA", "#TA", "st.in.max", "#st.in.max", "#st.in.min", "st.in.min",
                     "st.ant1.max", "#st.ant1.max", "#st.ant1.min", "st.ant1.min"])
    assert {c["key"] for c in pr2["categories"]} == {"TA", "ST_IN", "ST_ANT1"}


# ── the vocabulary ───────────────────────────────────────────────────────────

def test_codes_are_read_from_the_vocabulary(tmp_path):
    v = tmp_path / "pq.ttl"
    v.write_text(MINI_TTL, encoding="utf-8")
    t = S.code_table({"scheme": SCHEME, "path": str(v)})
    assert t["status"] == "read" and t["version"] == "9.9.9"
    assert t["codes"]["PQ1"]["concept"] == SCHEME + "pq1" and t["codes"]["PQ1"]["relation"] == "on_interface"
    assert t["codes"]["PQ2"]["relation"] == "lower_bound"
    # without rdflib, the light reader gives the same
    assert S._skos_codes_text(MINI_TTL, SCHEME)["PQ2"]["concept"] == SCHEME + "pq2"
    assert S.code_table({"scheme": "https://nowhere.example/x/"})["status"] == "not_found"


@pytest.mark.skipif(not VOCAB.exists(), reason="vocabularies not beside")
def test_the_em_vocabulary_is_read_as_it_is():
    t = S.code_table({"scheme": "https://w3id.org/extendedmatrix/vocab/spot-height-type/", "path": str(VOCAB)})
    assert len(t["codes"]) == 11
    assert t["codes"]["PQ3"]["relation"] == "upper_bound" and t["codes"]["PQ11"]["relation"] == "undefined"


# ── the import ───────────────────────────────────────────────────────────────

def test_synthetic_import_and_report(synth):
    path, m = synth
    assert A.validate_mapping(m)["ok"]
    g = epochs_graph()
    rep = S.run(g, m, str(path))
    assert rep["rows"] == 20 and rep["records"] == 19
    assert [s["id"] for s in rep["skipped_rows"]] == ["S13"]
    assert rep["extractors"] == 19 * 3 and rep["placed"] == 18 * 3 and rep["not_placed"] == 3
    assert rep["unknown_codes"] == {"PQ9": 1}
    assert rep["without_time"] == {}
    assert {c["key"]: c["epoch"] for c in rep["categories"]} == {"TA": "EP.TA", "ANT": "EP.ANT", "GEO": "EP.GEO"}
    assert sorted(c["name"] for c in rep["campaigns"]) == ["Campagna A", "Campagna B"]
    # the grammar (MICRO-PT18): document per record with its georeference (the
    # head: absolute_position + CRS), the extractor reads it (the act: the row),
    # what it states are properties with provenance, tied to its USD in its epoch
    from s3dgraphy import readings as R
    x = g.find_node_by_id("syn.S01.TA.x")
    assert set(x.data) <= {"record"} and R.data_keys(g) == []
    rd = R.readings_of(g, "syn.S01.TA.x")
    assert rd["evidence_category"]["value"] == "TA" and rd["evidence_category"]["label"] == "tardoantico"
    assert rd["evidence_type_max"]["value"] == "Pq1"
    assert rd["evidence_type_max"]["concept"] == SCHEME + "pq1" and rd["evidence_type_max"]["vocabulary"]["scheme"] == SCHEME
    assert x.data["record"]["row"] == 2 and x.data["record"]["id"] == "S01" and x.data["record"]["source"] == "Relazione 2"
    assert rd["refers_to_time"]["value"]["from_epoch"] == "EP.TA" and rd["refers_to_time"]["value"]["set_by"] == "import"
    # the second shore: the properties of scope «unit» only (MICRO-PT21)
    assert all(rd[q]["units"] == (["syn.S01.TA"] if not R.is_act(q) else []) for q in rd)
    edges = {(e.edge_source, e.edge_type, e.edge_target) for e in g.edges}
    assert ("syn.S01.TA.x", "extracted_from", "syn.S01") in edges
    assert g.find_node_by_id("syn.S01.TA.r") is None                  # the place is derived, not written
    assert ("syn.S01.TA", "has_first_epoch", "EP.TA") in edges
    assert ("syn.S01.TA.elevation_max_absolute", "has_data_provenance", "syn.S01.TA.x") in edges
    head = R.head_of(g, "syn.S01")
    assert head["crs"] == "EPSG:3004" and head["position"][:2] == [1010.0, 2005.0]
    assert head["position"][2] == pytest.approx(30.1)
    assert "collar_elevation" not in g.find_node_by_id("syn.S01").data
    where = R.reading_position(g, "syn.S01.TA.x")
    assert where["source"] == "document" and where["position"] == [1010.0, 2005.0]
    # S07 gave DEPTHS: heights = collar − depth, and the depths kept as readings
    s07 = R.readings_of(g, "syn.S07.ANT.x")
    assert s07["depth_top"]["value"] == 4.0 and s07["depth_bottom"]["value"] == 6.0
    assert g.find_node_by_id("syn.S07.ANT.elevation_max_absolute").value == pytest.approx(30.7 - 4.0)
    assert g.find_node_by_id("syn.S07.ANT.elevation_min_absolute").value == pytest.approx(30.7 - 6.0)
    # S05: «<=21,40» is an upper bound, kept as such
    s05 = R.readings_of(g, "syn.S05.GEO.x")
    assert s05["elevation_max_absolute"]["qualifier"] == "le" and g.find_node_by_id("syn.S05.GEO.elevation_max_absolute").value == 21.4
    assert s05["origin_type"]["value"] == "natural" and "natural" not in s05["evidence_category"]     # MICRO-PYA8
    # S09: a comma decimal
    assert g.find_node_by_id("syn.S09.TA.elevation_max_absolute").value == pytest.approx(26.55)
    # S17 has no position: nothing places it, the extractor reads its document
    assert R.reading_position(g, "syn.S17.TA.x") is None
    assert ("syn.S17.TA.x", "extracted_from", "syn.S17") in edges
    # S19's code is not in the vocabulary: kept as written, no concept
    s19 = R.readings_of(g, "syn.S19.TA.x")
    assert s19["evidence_type_max"]["value"] == "PQ9" and "concept" not in s19["evidence_type_max"]
    # the stratigraphy inside the core: TA over ANT over GEO where the heights say so
    assert ("syn.S01.TA", "overlies", "syn.S01.ANT") in edges or any(
        e.edge_source == "syn.S01.TA" and e.edge_type == "overlies" for e in g.edges)
    # importing again updates, it does not duplicate
    n = len(g.nodes)
    S.run(g, m, str(path))
    assert len(g.nodes) == n


def test_the_epoch_table_is_changed_at_import_and_never_guessed(synth):
    path, m = synth
    g = epochs_graph()
    # the person moves ANT on «Medievale» and takes TA's epoch away; GEO says a name the graph lacks
    m["spot_heights"]["epochs"]["GEO"] = "Pleistocene"
    rep = S.run(g, m, str(path), epochs={"ANT": "EP.MED", "TA": None})
    cats = {c["key"]: c for c in rep["categories"]}
    assert cats["ANT"]["epoch"] == "EP.MED" and cats["ANT"]["source"] == "import"
    assert cats["TA"]["epoch"] is None and cats["TA"]["without_time"]
    assert cats["GEO"]["epoch"] is None and any("Pleistocene" in w for w in rep["warnings"])
    assert rep["without_time"] == {"TA": 19, "GEO": 19}
    from s3dgraphy import readings as R
    assert "refers_to_time" not in R.readings_of(g, "syn.S01.TA.x")
    assert not any(e.edge_source == "syn.S01.TA" and e.edge_type == "has_first_epoch" for e in g.edges)
    assert any(e.edge_source == "syn.S01.ANT" and e.edge_target == "EP.MED" for e in g.edges)


def test_preview_says_the_nodes_that_will_be_born(synth):
    path, m = synth
    g = epochs_graph()
    n0 = len(g.nodes)
    p = S.preview(m, str(path), graph=g, rows=3)
    assert len(g.nodes) == n0                      # nothing written
    assert p["nodes"] == {"documents": 3, "extractors": 9, "units": 9, "regions": 0, "placed": 9, "campaigns": 1}
    assert p["born"][0]["extractor"] == "syn.S01.TA.x"
    assert p["vocabulary"]["status"] == "read"


def test_validation_says_what_is_missing():
    v = S.validate({"kind": "spot_heights", "spot_heights": {"heights": "depth", "groups": {"g": {"type_max": "N"}},
                                                             "categories": [{"key": "A", "group": "zz"}]}})
    text = " | ".join(v["errors"])
    assert not v["ok"]
    for bit in ("record.id", "reference", "group 'g' reads no height", "no group 'zz'"):
        assert bit in text, bit


def test_apply_mapping_and_registry(synth, tmp_path):
    path, m = synth
    g = epochs_graph()
    out = A.apply_mapping(m, str(path), graph=g, mode="volatile", options={"epochs": {"GEO": None}})
    assert out["ok"] and out["report"]["extractors"] == 57 and out["volatile"]
    assert out["report"]["without_time"] == {"GEO": 19}
    assert any("19" in line for line in out["report_text"]["it"])
    from s3dgraphy.contract.connector import VOLATILE_KEY
    assert g.find_node_by_id("syn.S01.TA.x").data[VOLATILE_KEY].startswith("mapping:")
    assert A.stamp_mapping(m)[A.STAMP_KEY]["node_datamodel"] == "1.6.119"  #   1.6.82 MICRO-PT77; 1.6.81 MICRO-PT75
    # 1.6.72 MICRO-PT46 (publication, the literature); a package's mappings are found by the registry
    from s3dgraphy.mappings.registry import MappingRegistry
    pkg = tmp_path / "pkg"
    (pkg / "mappings").mkdir(parents=True)
    (pkg / "profile.json").write_text(json.dumps({"mappings": [{"id": "x:sintetico", "path": "mappings/sintetico.json"}]}))
    (pkg / "mappings" / "sintetico.json").write_text(json.dumps(m))
    reg = MappingRegistry()
    assert reg.add_profile_mappings(str(pkg)) == [str(pkg / "mappings")]
    assert ("sintetico", "sintetico", "") in reg.list_available_mappings("spot_heights")
    assert reg.load_mapping("sintetico", "spot_heights")["kind"] == "spot_heights"


def test_a_testimony_reads_its_source_and_stays_unplaced(tmp_path):
    v = tmp_path / "pq.ttl"
    v.write_text(MINI_TTL, encoding="utf-8")
    header = ["id.punto", "Rif. Biblio", "Riferimento relativo", "quota s.l.m. Riferimento relativo",
              "quota archeologica", "Cronologia", "tipologia PQ", "quota non antropico"]
    rows = [["A7", "Gatti 1902", "- 3,50 «Dal piano del nuovo fabbricato»", "46,00", "42,50", "", "Pq1", ""],
            ["A8", "Gatti 1902", "- 1,80 «Dal piano del nuovo fabbricato»", "46,00", "44,20", "T.A.", "Pq2", ""],
            ["B4", "Pacetti 1993", "", "", "43,90", "età neroniana", "Pq1", "<=36,90"]]
    ods = write_ods(tmp_path / "celio.ods", header, rows)
    m = {"name": "t", "kind": "spot_heights", "source_settings": {"format_type": "ods", "sheet_name": "Foglio1"},
         "spot_heights": {"prefix": "t", "record": {"id": "id.punto", "document": "Rif. Biblio"},
                          "reference": {"column": "quota s.l.m. Riferimento relativo", "label_column": "Riferimento relativo"},
                          "vocabulary": {"scheme": SCHEME, "path": str(v)},
                          "groups": {"punto": {"max": "quota archeologica", "type_max": "tipologia PQ"}},
                          "category_from": {"column": "Cronologia", "group": "punto", "empty": "senza cronologia"},
                          "categories": [{"key": "GEO", "columns": {"max": "quota non antropico"}, "natural": True}],
                          "epochs": {"T.A.": "Tardoantico", "GEO": "Non antropico"}}}
    assert S.validate(m)["ok"]
    g = epochs_graph()
    rep = S.run(g, m, str(ods))
    assert rep["extractors"] == 4 and rep["placed"] == 0 and rep["not_placed"] == 4
    assert rep["documents"] == 2                   # one per SOURCE, not per row
    assert rep["without_time"] == {"senza cronologia": 1, "età neroniana": 1}
    a7 = g.find_node_by_id("t.A7.senza_cronologia.x")
    from s3dgraphy import readings as R
    rd = R.readings_of(g, a7.node_id)
    assert next(rd[q]["reference"] for q in R.HEIGHT_QUALIA if q in rd) == {
        "label": "- 3,50 «Dal piano del nuovo fabbricato»", "height": 46.0}
    assert a7.data["record"]["id"] == "A7"
    assert any(e.edge_source == a7.node_id and e.edge_type == "extracted_from" and e.edge_target == "t.doc.Gatti_1902"
               for e in g.edges)
    assert R.readings_of(g, "t.B4.GEO.x")["elevation_max_absolute"]["qualifier"] == "le"
    assert rep["stratigraphy"] is None             # a shared document is no core


def test_a_layer_of_polygons_gives_no_position(tmp_path):
    """A centroid is a computation: the core reads points, never computes
    them (s3Dgraphy/CLAUDE.md); the caller passes positions."""
    src = {"header": ["ID", "TA"], "rows": [["P1", 10.0]], "first_row": 2, "positions": {}, "table": "t"}
    m = {"kind": "spot_heights", "spot_heights": {"record": {"id": "ID"}, "position": {"geometry": True},
                                                 "categories": [{"key": "TA", "columns": {"max": "TA"}}]}}
    p = S.plan(m, src)
    assert p["records"][0]["position"] is None
    p = S.plan(m, src, positions={"P1": [5.0, 6.0]})
    assert p["records"][0]["position"] == [5.0, 6.0]


# ── the package «quote» and the real tables of the bench ─────────────────────

def _mapping(name):
    m = json.loads((PROFILE / "data" / "mappings" / f"{name}.json").read_text(encoding="utf-8"))
    if VOCAB.exists():
        m["spot_heights"]["vocabulary"]["path"] = str(VOCAB)
    return m


@pytest.mark.skipif(not PROFILE.exists(), reason="em-profiles not beside")
def test_the_package_mappings_are_valid():
    for name in ("punti_quota_sondaggi", "punti_quota_testimonianze"):
        v = A.validate_mapping(_mapping(name))
        assert v["ok"], (name, v)


AMBA = BENCH / "carotaggi" / "carotaggi_asinaria_fori_v2.shp"
CELIO = BENCH / "sema-T3_2010" / "5_testi" / "Punti quota Celio 8-2-11.ods"


def amba_graph():
    g = Graph("amba")
    for i, n, a, b in [("EP.GEO", "Non antropico", -100000, -101), ("EP.ANT", "Antico (imperiale)", -100, 299),
                       ("EP.TA", "Tardoantico", 300, 600), ("EP.MED", "Medievale", 601, 1500),
                       ("EP.MOD", "Moderno", 1800, 2026)]:
        g.add_node(EpochNode(i, n, start_time=a, end_time=b))
    return g


@pytest.mark.skipif(not (PROFILE.exists() and AMBA.exists() and VOCAB.exists()), reason="bench or package not beside")
def test_amba_through_the_mapping_equals_the_borehole_import():
    """The generic import of the Amba table writes the SAME graph shape as
    paleosurface.import_boreholes (MICRO-PT9–13): same documents, extractors,
    units, regions and the same overlies inside the cores. MICRO-PT17: that
    import is now the plugin of the profile «quote» (quote.boreholes): read
    from the em-profiles beside, skipped when it is not there."""
    import sys
    code = Path(__file__).resolve().parents[2] / "em-profiles" / "profiles" / "quote" / "code"
    if not (code / "quote" / "boreholes.py").exists():
        pytest.skip("the plugin of the profile «quote» is not beside (em-profiles)")
    if str(code) not in sys.path:
        sys.path.insert(0, str(code))
    pytest.importorskip("numpy")
    from quote import boreholes as P
    g1 = amba_graph()
    rep = S.run(g1, _mapping("punti_quota_sondaggi"), str(AMBA), crs="EPSG:3004")
    assert rep["rows"] == 301 and rep["extractors"] == 982 and rep["placed"] == 982
    assert rep["unknown_codes"] == {} and rep["without_time"] == {}
    # two rows write the bottom above the top: kept as written, said
    assert sorted((s["id"], s["key"]) for s in rep["inverted"]) == [("C.C30", "S_A1"), ("E3/9_PZ", "S_A2")]
    tab = P.read_table(str(AMBA))
    cats = [c for c in P.guess_categories(tab["fields"], rows=tab["rows"])]
    ep = {"MOD": "EP.MOD", "AL_M": "EP.MED", "TA": "EP.TA", "AL_A": "EP.ANT", "GEO": "EP.GEO", "ST_I": "EP.ANT",
          "S_A1": "EP.ANT", "S_A2": "EP.ANT", "S_A5": "EP.ANT", "S_MD1": "EP.MED"}
    for c in cats:
        c["epoch"] = ep[c["key"]]
    g2 = amba_graph()
    P.import_boreholes(g2, tab["rows"], {"name": "NOME", "collar": "BOCCAF", "categories": cats, "keep": ["ATTGEO"],
                                         "present": True, "present_epoch": "EP.MOD", "campaign": "CAMPAGNA"},
                       crs="EPSG:3004", table="carotaggi_asinaria_fori_v2.shp")
    # MICRO-PT18: the fields KEPT are properties of the document now (the mapping
    # keeps more of them than the borehole import): compared apart
    # MICRO-VOC1: the borehole import names no term; the mapping does (their nodes)
    from s3dgraphy.terms import is_concept
    ids1 = {n.node_id for n in g1.nodes if ".field." not in n.node_id and not is_concept(n)}
    ids2 = {n.node_id for n in g2.nodes if ".field." not in n.node_id}
    assert ids1 == ids2
    assert {n.node_id for n in g2.nodes if ".field." in n.node_id} <= {n.node_id for n in g1.nodes}
    ov1 = {(e.edge_source, e.edge_target) for e in g1.edges if e.edge_type == "overlies"}
    ov2 = {(e.edge_source, e.edge_target) for e in g2.edges if e.edge_type == "overlies"}
    assert ov1 == ov2 and len(ov1) == rep["stratigraphy"]["edges"]
    for n in g2.nodes:
        if n.node_id.endswith(".elevation_max_absolute") or n.node_id.endswith(".elevation_min_absolute"):
            assert g1.find_node_by_id(n.node_id).value == n.value


@pytest.mark.skipif(not (PROFILE.exists() and CELIO.exists()), reason="bench or package not beside")
def test_celio_testimonies():
    g = amba_graph()
    rep = S.run(g, _mapping("punti_quota_testimonianze"), str(CELIO))
    assert rep["rows"] == 89 and rep["placed"] == 0 and rep["extractors"] == rep["not_placed"] > 100
    assert rep["without_time"]["senza cronologia"] > 50
    assert rep["unknown_codes"] == {}
