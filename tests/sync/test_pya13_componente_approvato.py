"""MICRO-PYA13 (E.D. 1 Jan 2027) — the component approved.

1. Every draft of the visual rules is approved (1.6.81): out of src/2D/bozze/,
   no ``draft``, no BOZZA; what stays in bozze/ is study material no rule names.
2. The binder is a SERIES: in the pyArchInit piece bricks, stone and binder are
   all ``serCOMP``, told apart only by their definition. The way back takes a
   component of the group's TYPE only: a single COMP (one joint measured on its
   own) is not the binder's series, even when it says «Legante», and stays
   loose; a component with no definition that no group can take stays loose.
5. ``sampled_from`` reaches the OBSERVED component (COMP, serCOMP) — the sample
   of mortar from the binder — never the documentary one (COMPD, serCOMPD).
"""
import copy
import json
from pathlib import Path

import pytest

from s3dgraphy import sampling as S
from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.nodes.stratigraphic_node import (ComponentUnit, DocumentaryComponentUnit,
                                                SeriesOfComponentUnit,
                                                SeriesOfDocumentaryComponentUnit,
                                                StratigraphicUnit)
from s3dgraphy.unit_row import RowReader

from tests.sync.test_pya10_sottounita import MAPPING, WALL, _db, _hand_made, _import, _unit

CONFIG = Path(__file__).resolve().parents[2] / "src" / "s3dgraphy" / "JSON_config"

#: the piece of MICRO-PYA13: the three groups are series
PIECE = copy.deepcopy(MAPPING)
PIECE["sub_units"][1].update(name="legante", display_name="Legante", node_type="serCOMP",
                             edge_type="is_part_of", definition="Legante",
                             when_unit_type=["USM"])
PIECE["sub_units"][0]["definition"] = "Laterizi"


# ── 1 · the drafts approved ──────────────────────────────────────────────────

def test_no_draft_is_left_in_the_visual_rules():
    vr = json.loads((CONFIG / "em_visual_rules.json").read_text("utf-8"))
    assert vr["version"] in ("1.6.81", "1.6.82") and "MICRO-PYA13" in vr["_changelog"]["1.6.81"]
    found = []

    def walk(o, path):
        if isinstance(o, dict):
            if o.get("draft") is True:
                found.append(path)
            for k, v in o.items():
                if k.startswith("_"):
                    continue                          # the history may name bozze/
                if isinstance(v, str) and "/bozze/" in v:
                    found.append(f"{path}/{k}")
                walk(v, f"{path}/{k}")
    walk(vr, "")
    assert found == []


def test_what_stays_in_bozze_is_study_material_no_rule_names():
    left = sorted(p.name for p in (CONFIG / "src/2D/bozze").iterdir())
    assert all(n.startswith(("cidoc_dln_", "emn_", "mark_")) for n in left), left
    text = (CONFIG / "em_visual_rules.json").read_text("utf-8")
    vr = json.loads(text)
    for name in left:                                  # no rule points at them
        assert f'"src/2D/bozze/{name}"' not in json.dumps(
            {k: v for k, v in vr.items() if not k.startswith("_")})


@pytest.mark.parametrize("path", [
    "src/2D/marks/component.svg", "src/2D/COMP.svg", "src/2D/serCOMP.svg",
    "src/2D/COMPD.svg", "src/2D/serCOMPD.svg", "src/2D/site.svg",
    "src/2D/hdto/finds_bag.svg", "src/2D/UT.svg", "src/2D/UT0.svg", "src/2D/district.svg",
    "src/2D/cidoc/cidoc_actor.svg", "src/2D/cidoc/cidoc_crm_E74_Group.svg"])
def test_an_approved_file_says_so(path):
    text = (CONFIG / path).read_text("utf-8")
    assert "BOZZA" not in text and "DRAFT" not in text and "approv" in text


def test_the_sheet_of_the_component_is_a_document():
    root = CONFIG.parents[2]
    assert (root / "docs/glyphs/pya12-component.svg").is_file()
    assert not (CONFIG / "src/2D/bozze/componente").exists()


# ── 2 · the binder is a series ───────────────────────────────────────────────

def test_the_piece_imports_three_series(tmp_path):
    g, _ = _import(_db(tmp_path), PIECE)
    wall = _unit(g, "1")
    reader = RowReader(g, PIECE)
    cols = reader.columns(wall)
    assert cols["colore_lat"] == "Rosso" and cols["tipo_legante_usm"] == "Malta"
    parts = [n for n in g.nodes if isinstance(n, ComponentUnit)]
    assert sorted(type(n).__name__ for n in parts) == ["SeriesOfComponentUnit"] * 2
    assert reader.loose_components == {}


def test_a_single_joint_is_not_the_binder_even_when_it_says_legante(tmp_path):
    """E.D.: a joint measured on its own is a COMP, not the mapping's series."""
    g, _ = _import(_db(tmp_path), PIECE)
    wall = _unit(g, "1")
    joint = _hand_made(g, wall, ComponentUnit, "Legante", node_id="joint")
    reader = RowReader(g, PIECE)
    cols = reader.columns(wall)
    assert cols["tipo_legante_usm"] == "Malta"           # the series, not the joint
    assert "Nero" not in str(cols.get("col_legante"))
    assert reader.loose_components == {joint.node_id: wall.node_id}


def test_a_series_without_definition_no_group_can_take_stays_loose(tmp_path):
    db = _db(tmp_path, {**WALL, "materiali_lat": None, "colore_lat": None,
                        "tipo_legante_usm": None, "col_legante": None})
    g, _ = _import(db, PIECE)
    wall = _unit(g, "1")
    _hand_made(g, wall, SeriesOfComponentUnit)          # two serCOMP groups: which?
    reader = RowReader(g, PIECE)
    assert "colore_lat" not in reader.columns(wall)
    assert reader.loose_components == {"hand": wall.node_id}


def test_a_series_that_says_what_it_is_goes_to_its_group(tmp_path):
    db = _db(tmp_path, {**WALL, "tipo_legante_usm": None, "col_legante": None})
    g, _ = _import(db, PIECE)
    wall = _unit(g, "1")
    _hand_made(g, wall, SeriesOfComponentUnit, "legante")
    reader = RowReader(g, PIECE)
    cols = reader.columns(wall)
    assert cols["col_legante"] and "Nero" in str(cols["col_legante"])
    assert cols["colore_lat"] == "Rosso" and reader.loose_components == {}


# ── 5 · the sample from the component ───────────────────────────────────────

def _wall_with_binder():
    g = Graph("g")
    g.add_node(StratigraphicUnit("usm1", "USM1", ""))
    g.add_node(SeriesOfComponentUnit("binder", "USM1 legante", ""))
    g.add_node(ComponentUnit("joint", "USM1 giunto", ""))
    g.add_node(DocumentaryComponentUnit("doc", "USM1 legante (relazione 1932)", ""))
    g.add_node(SeriesOfDocumentaryComponentUnit("docs", "USM1 corsi (rilievo 1932)", ""))
    for cid in ("binder", "joint", "doc", "docs"):
        g.add_edge(f"{cid}-in", cid, "usm1", "is_part_of")
    return g


def test_the_datamodel_admits_the_observed_component_only():
    cdm = json.loads((CONFIG / "s3Dgraphy_connections_datamodel.json").read_text("utf-8"))
    assert cdm["s3Dgraphy_connections_model_version"] == "1.6.105"
    target = cdm["edge_types"]["sampled_from"]["allowed_connections"]["target"]
    assert "ComponentUnit" in target and "DocumentaryComponentUnit" not in target
    ndm = json.loads((CONFIG / "s3Dgraphy_node_datamodel.json").read_text("utf-8"))
    assert ndm["s3Dgraphy_data_model_version"] == "1.6.119"
    assert not issubclass(DocumentaryComponentUnit, ComponentUnit)
    assert issubclass(SeriesOfComponentUnit, ComponentUnit)


def test_a_sample_of_mortar_from_the_binder():
    g = _wall_with_binder()
    sample = S.add_sample(g, "S041", sampled_from=["binder"])
    assert S.sources_of(g, sample.node_id) == ["binder"]
    assert [n.node_id for n in S.samples_from(g, "binder")] == [sample.node_id]
    e = [e for e in g.edges if e.edge_type == "sampled_from"]
    assert [(x.edge_source, x.edge_target) for x in e] == [(sample.node_id, "binder")]
    S.add_sample(g, "S042", sampled_from=["joint"])          # a single component too
    # it survives the em.json round trip, not rewritten to a generic connection
    graph, _ = parse_emjson(json.loads(json.dumps(build_emjson(g), default=str)))
    kinds = {(x.edge_source, x.edge_target): x.edge_type for x in graph.edges}
    assert kinds[(sample.node_id, "binder")] == "sampled_from"


@pytest.mark.parametrize("cid", ["doc", "docs"])
def test_no_sample_from_a_document(cid):
    g = _wall_with_binder()
    with pytest.raises(KeyError):
        S.add_sample(g, "S050", sampled_from=[cid])
    assert not Graph.validate_connection("sample", g.find_node_by_id(cid).node_type,
                                         "sampled_from")
