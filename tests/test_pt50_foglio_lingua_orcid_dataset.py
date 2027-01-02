"""MICRO-PT50 (E.D., 12 Dec 2026, on the reports of PT46, PT47 and PT48).

* THE CROWN «IN ATTESA» APPROVED (src/2D/hdto/crown_pending.svg, no BOZZA, no
  ``draft``) and its names made true: ``crown:researcher`` → ``crown:pending``,
  ``work_crown.glyph_dashed`` → ``glyph_pending``; the PASSAGE declared (the old
  key an alias in ``glyph_key_aliases``, ``glyph_dashed`` kept with the same
  value) until visual rules 1.7.0.
* A VALUATION WITHOUT A KIND IS DASHED: ``variant_glyphs`` takes the dashed
  plate also for ``valuation_kind`` absent (``""`` in a ``when``).
* THE SHEET OF THE HDT-O GLYPHS regenerated: HC1 and HC10 said again, no draft,
  no «Draft».
* THE LANGUAGE OF THE STUDY declared in the datamodel (GraphNode.language,
  ``data.language``, dcterms:language), the road of ``s3dgraphy.language``.
* THE DATASET: em_document_types 2.4 ``dataset`` (DCMI Type Dataset), beside
  ``publication``; ``bibliography.add_dataset``; an entry, outside D.nn.
* THE NAME OF AN ORCID: ``authorities.people.orcid_name`` — the local cache
  first, the public registry once and only when asked.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import re

import pytest

from s3dgraphy import bibliography as B
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.study_node import StudyNode

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG = ROOT / "src" / "s3dgraphy" / "JSON_config"
DCMI_DATASET = "http://purl.org/dc/dcmitype/Dataset"


def _json(name):
    return json.loads((CONFIG / name).read_text(encoding="utf-8"))


# ── 1-2 · the crown «in attesa» approved, the names that say the truth ──────

def test_the_crown_in_attesa_is_approved():
    vr = _json("em_visual_rules.json")
    assert vr["version"] in ("1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "MICRO-PT50" in vr["_changelog"]["1.6.67"]  # 1.6.68 MICRO-PT51
    e = vr["2d_glyphs"]["crown:pending"]
    assert e["source"] == "src/2D/hdto/crown_pending.svg" and not e.get("draft")
    text = (CONFIG / e["source"]).read_text(encoding="utf-8")
    assert "BOZZA" not in text and "APPROVED by E.D." in text
    assert not (CONFIG / "src/2D/bozze/crown_pending.svg").exists()
    v = vr["2d_render_glyph_types"]["variant_glyphs"]["crown:pending"]
    assert v["glyph"] == e["source"] and not v.get("draft")
    assert v["computed"] == "render_modes.work_crown.glyph_pending"
    # nothing of the HDT-O layer is a draft any more (the site's of 1.6.41 is not of it)
    # (1.6.70, MICRO-PT66: the CIDOC entities' glyphs are drafts, not of the HDT-O layer)
    # (1.6.71, MICRO-PT75: the five FAMILY plates of the HDT-O classes with no
    # glyph of their own are new drafts; the approved glyphs of the layer stay approved)
    drafts = [k for k, x in vr["2d_glyphs"].items() if isinstance(x, dict) and x.get("draft")
              and not k.startswith("cidoc:")]
    # (1.6.73, MICRO-PT79: the sign in the corner — US:pictorial, mark:hammer,
    # mark:brush — drafts of the unit glyphs, not of the HDT-O layer; 1.6.74,
    # MICRO-PT81: approved, no longer drafts)
    # mark:component: 1.6.80, the sign of the component (MICRO-PYA12, E.D. 1 Jan 2027)
    # 1.6.81 (MICRO-PYA13, E.D. 1 Jan 2027): every draft approved — the bag, the
    # site, the sign of the component, the CIDOC glyphs
    assert drafts == []
    assert not [k for k, x in vr["2d_glyphs"].items() if isinstance(x, dict) and x.get("draft")]
    # (1.6.72, MICRO-PT77: the five family plates are approved by E.D. — no
    # draft of the HDT-O layer is left)
    assert sorted(k for k in drafts if k.startswith("hdto:")) == []
    fams = ["hdto:conceptual", "hdto:entity", "hdto:event", "hdto:information", "hdto:physical"]
    assert all(k in vr["2d_glyphs"] and not vr["2d_glyphs"][k].get("draft") for k in fams)


def test_the_old_names_are_a_declared_passage():
    vr = _json("em_visual_rules.json")
    assert "crown:researcher" not in vr["2d_glyphs"]
    t = vr["2d_render_glyph_types"]
    assert "crown:researcher" not in t["variant_glyphs"] and "crown:researcher" not in t["aspect"]
    assert t["aspect"]["crown:pending"] == 2.0
    al = t["glyph_key_aliases"]
    assert al["crown:researcher"] == "crown:pending" and "1.7.0" in al["_comment"]
    crown = vr["render_modes"]["work_crown"]
    assert crown["glyph_pending"] == "2d_glyphs.crown:pending"
    assert crown["glyph_dashed"] == crown["glyph_pending"]          # the alias, same value
    assert "1.7.0" in crown["_glyph_dashed_comment"]
    assert "draft_glyphs" not in crown
    # every alias points at a glyph that exists
    for old, new in al.items():
        if not old.startswith("_"):
            assert new in vr["2d_glyphs"], (old, new)


def test_a_valuation_without_a_kind_draws_the_dashed_plate():
    t = _json("em_visual_rules.json")["2d_render_glyph_types"]
    v = t["variant_glyphs"]
    assert {"data.valuation_kind": [""]} in v["heritage_valuation:pending"]["when"]
    assert {"data.valuation_kind": ["researcher"]} in v["heritage_valuation:pending"]["when"]
    assert "EMPTY STRING" in v["_comment"] and "ABSENT" in v["_comment"]
    assert "not stated" in v["heritage_valuation:pending"]["description"]["en"]
    # the solid plate no longer claims the valuations of no kind
    solid = t["hdto_glyphs"]["heritage_valuation"]["description"]
    assert "kind" not in solid["en"] and "natura" not in solid["it"]
    svg = (CONFIG / "src/2D/hdto/heritage_valuation_proposal.svg").read_text(encoding="utf-8")
    assert "no valuation_kind" in svg


def test_the_crown_of_a_valuation_without_a_kind_is_pending():
    """The rule the dashed HC10 follows is the crown's: a kind not said is not
    in full_when_any_kind (s3dgraphy.heritage, unchanged)."""
    crown = _json("em_visual_rules.json")["render_modes"]["work_crown"]
    assert None not in crown["full_when_any_kind"] and "" not in crown["full_when_any_kind"]


# ── 4 · the sheet ────────────────────────────────────────────────────────────

def _sheet_module():
    spec = importlib.util.spec_from_file_location("hdto_glyph_sheet", ROOT / "docs/_tools/hdto_glyph_sheet.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_sheet_says_hc1_and_hc10_as_decided():
    rows = {(k, c): (n, u) for k, c, n, u in _sheet_module().ROWS}
    assert rows[("heritage_entity", "HC1")][1] == (
        "An entity recognised as having heritage value; in EMStudio, a work once it is valued, "
        "or a catalogue entry identified with a work.")
    assert rows[("heritage_valuation", "HC10")][1] == "A valuation by a community or an institution."
    assert rows[("heritage_valuation:pending", "HC10")][1] == (
        "A valuation proposed by the researcher, or one whose kind is not stated: dashed = hypothesis.")
    pend = rows[("crown:pending", "HC10 ▸ work")]
    assert "pending" in pend[0] and "Draft" not in pend[1]


def test_the_sheet_has_no_draft_and_is_up_to_date(tmp_path):
    mod = _sheet_module()
    gl = _json("em_visual_rules.json")["2d_glyphs"]
    assert not [k for k, *_ in mod.ROWS if gl[k].get("draft") or "/bozze/" in gl[k]["source"]]
    committed = (ROOT / "docs/glyphs/hdto-glyphs.svg").read_text(encoding="utf-8")
    mod.OUT = tmp_path / "sheet.svg"
    mod.main()
    # MICRO-PT54 (E.D., 12 Dec 2026) · the footer always says the CURRENT
    # version of the visual rules: a bump of the rules means rerunning the
    # sheet (and reprinting the PDF), even when the drawing is the same
    assert mod.OUT.read_text(encoding="utf-8") == committed, "rerun docs/_tools/hdto_glyph_sheet.py"
    assert "Draft" not in committed and "thing studied" not in committed
    assert f"em_visual_rules {_json('em_visual_rules.json')['version']}," in committed
    assert (ROOT / "docs/glyphs/hdto-glyphs.pdf").stat().st_size > 10000


# ── 5 · the language of the study ────────────────────────────────────────────

def test_the_working_language_is_declared_on_the_graph_node():
    from s3dgraphy.language import STUDY_LANG_KEY
    dm = _json("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.119"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode);1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once);
    p = dm["container_nodes"]["GraphNode"]["properties"]["language"]
    assert p["kind"] == "node_element" and p["em_json"] == f"data.{STUDY_LANG_KEY}"
    assert p["rdf"] == "dcterms:language" and p["cidoc"].startswith("P72_has_language")
    assert "DECLARED, not new" in p["note"]


def test_the_declared_language_is_what_the_library_writes_and_exports(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy import api
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    g = Graph("pt50lang")
    g.add_node(StudyNode("S", "Studio"))
    assert api.set_working_language(g, "ro") == "ro"
    root = next(n for n in g.nodes if n.node_type == "graph")
    assert root.data["language"] == "ro" and api.working_language(g) == "ro"
    with pytest.raises(ValueError):
        api.set_working_language(g, "romanian!")
    path = tmp_path / "lang.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    rg = rdflib.Graph()
    rg.parse(str(path), format="turtle")
    DCT = rdflib.Namespace("http://purl.org/dc/terms/")
    assert any(str(o) == "ro" for o in rg.objects(None, DCT.language))


# ── 7 · the dataset ──────────────────────────────────────────────────────────

def test_the_dataset_is_a_type_of_the_vocabulary_beside_publication():
    dt = _json("em_document_types.json")
    assert dt["metadata"]["version"] in ("2.4", "2.5", "2.6") and "MICRO-PT50" in dt["metadata"]["changelog"]["2.4"]
    subs = dt["document_types"]["bibliographic_documentation"]["subtypes"]
    assert list(subs) == ["publication", "dataset"]
    assert subs["dataset"]["vocabulary_mappings"]["dcmi_type"] == DCMI_DATASET
    sub = _json("s3Dgraphy_node_datamodel.json")["paradata_nodes"]["ParadataNode"]["subtypes"][
        "DocumentNode"]["properties"]["document_subtype"]
    assert sub["rdf"]["concepts"]["dataset"] == DCMI_DATASET
    assert "dataset" in sub["values"] and sub["labels"]["dataset"] == "dataset"
    assert "purl.org on 12 Dec 2026" in sub["note"]


def _study_with_dataset():
    g = Graph("pt50ds")
    g.add_node(StudyNode("S", "Studio di Sarmizegetusa"))
    B.add_publication(g, "Diaconescu 2004", node_id="P")
    B.add_dataset(g, "Demetrescu, E. 2027. Sarmizegetusa, punti quota [dataset]",
                  url="https://doi.org/10.5281/zenodo.0000000", node_id="DS")
    B.add_study_product(g, "S", "P")
    B.add_study_product(g, "S", "DS")
    return g


def test_a_dataset_is_an_entry_the_study_produced():
    g = _study_with_dataset()
    ds = g.find_node_by_id("DS")
    assert ds.data["document_type"] == "bibliographic_documentation"
    assert ds.data["document_subtype"] == "dataset" and ds.url.startswith("https://doi.org/")
    assert B.is_dataset(ds) and B.is_entry(ds) and not B.is_publication(ds)
    prod = {p["document"]: p for p in B.study_bibliography(g)["produced"]}
    assert prod["DS"]["dataset"] and not prod["DS"]["publication"]
    assert prod["P"]["publication"] and not prod["P"]["dataset"]
    with pytest.raises(ValueError):
        B.add_dataset(g, "  ")


def test_a_dataset_is_not_proposed_for_the_document_series():
    from s3dgraphy.diagnostics import document_series_hints
    hints = json.dumps(document_series_hints(_study_with_dataset()), default=str)
    assert "zenodo" not in hints and "punti quota" not in hints


def test_the_rdf_types_the_dataset_with_dcmi(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    path = tmp_path / "ds.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(_study_with_dataset())
    rg = rdflib.Graph()
    rg.parse(str(path), format="turtle")
    CRM = rdflib.Namespace("http://www.cidoc-crm.org/cidoc-crm/")
    node = RDFExporter(str(tmp_path / "x.ttl"))._node_iri("pt50ds", "DS")
    assert (node, CRM.P2_has_type, rdflib.URIRef(DCMI_DATASET)) in rg
    back = RDFImporter().parse(str(path))[0]
    assert back.find_node_by_id("DS").data.get("document_subtype") == "dataset"


# ── 6 · the name of an ORCID ─────────────────────────────────────────────────

CARBERRY = "0000-0002-1825-0097"


def _person(given="Josiah", family="Carberry", credit=None):
    v = lambda x: {"value": x} if x else None  # noqa: E731
    return {"name": {"given-names": v(given), "family-name": v(family), "credit-name": v(credit)}}


def test_orcid_name_offline_first_then_online_once(tmp_path):
    from s3dgraphy.authorities import people as P
    P._MISSES.clear()
    asked = []

    def fetch(url, timeout):
        asked.append(url)
        return _person()
    # offline: nothing in the cache, nothing asked
    assert P.orcid_name(CARBERRY, cache_dir=tmp_path, fetch=fetch) == {"orcid": CARBERRY, "name": None, "source": None}
    assert asked == []
    # online: asked once, from the public API, and kept
    got = P.orcid_name(f"https://orcid.org/{CARBERRY}", online=True, cache_dir=tmp_path, fetch=fetch)
    assert got == {"orcid": CARBERRY, "name": "Josiah Carberry", "source": "orcid"}
    assert asked == [f"https://pub.orcid.org/v3.0/{CARBERRY}/person"]
    cache = json.loads((tmp_path / "orcid_names.json").read_text(encoding="utf-8"))
    assert cache[CARBERRY]["name"] == "Josiah Carberry" and cache[CARBERRY]["source"] == "pub.orcid.org"
    # then the cache answers, offline or online, without asking again
    for online in (False, True):
        assert P.orcid_name(CARBERRY, online=online, cache_dir=tmp_path, fetch=fetch)["source"] == "cache"
    assert len(asked) == 1


def test_orcid_name_no_answer_keeps_the_id(tmp_path):
    from s3dgraphy.authorities import people as P
    P._MISSES.clear()
    asked = []

    def silent(url, timeout):
        asked.append(url)
        return None
    other = "0000-0001-2345-6789"
    assert P.orcid_name(other, online=True, cache_dir=tmp_path, fetch=silent)["name"] is None
    assert P.orcid_name(other, online=True, cache_dir=tmp_path, fetch=silent)["name"] is None
    assert len(asked) == 1                      # a miss is remembered in this process
    assert not (tmp_path / "orcid_names.json").exists()   # and never written to disk
    assert P.orcid_name("not an orcid", online=True, cache_dir=tmp_path, fetch=silent) == \
        {"orcid": None, "name": None, "source": None}


def test_orcid_name_prefers_the_credit_name():
    from s3dgraphy.authorities.people import name_from_person
    assert name_from_person(_person(credit="J. S. Carberry")) == "J. S. Carberry"
    assert name_from_person(_person(given="Josiah", family=None)) == "Josiah"
    assert name_from_person({"name": None}) is None and name_from_person(None) is None


def test_orcid_name_is_in_the_api_and_reads_the_local_directory(tmp_path, monkeypatch):
    from s3dgraphy import api
    from s3dgraphy.authorities import people as P
    monkeypatch.setenv("S3DGRAPHY_AUTHORITIES_DIR", str(tmp_path))
    (tmp_path / P.CACHE_FILE).write_text(json.dumps({CARBERRY: {"name": "Josiah Carberry"}}), encoding="utf-8")
    assert api.orcid_name(CARBERRY) == {"orcid": CARBERRY, "name": "Josiah Carberry", "source": "cache"}
    # the package never carries a cache of names (a person's record is not redistributed)
    assert not list((ROOT / "src/s3dgraphy/authorities/snapshots").glob("orcid*"))
    assert re.search(r"pub\.orcid\.org/v3\.0", P.ORCID_PUBLIC_API)
