"""MICRO-PT9 (decisions of E.D., 7 Dec 2026, evening): the palaeosurface of an
epoch, derived; the spot heights and the interpolation in the grammar that
exists; the gradient of evidence as a RENDER MODE (visual rules 1.6.55); the
borehole table; the classification of the spot heights (vocabulary
em-spot-height-type 0.1.0)."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pytest

from s3dgraphy import paleosurface as P
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.base_node import load_json_mapping
from s3dgraphy.nodes.document_node import DocumentNode
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.extractor_node import ExtractorNode
from s3dgraphy.nodes.property_node import PropertyNode
from s3dgraphy.nodes.stratigraphic_node import (DocumentaryStratigraphicUnit, NegativeStratigraphicUnit,
                                                StratigraphicUnit, StructuralVirtualStratigraphicUnit)

ROOT = Path(__file__).resolve().parents[1]
VOCABS = ROOT.parent / "vocabularies"
CRS = "EPSG:3004"


def _spot(g, xid, name, doc, usd, x, y, z, code, *, cat="GEO", zmin=None, code_min=None, epoch=None):
    """A spot height through the grammar (node datamodel 1.6.64, MICRO-PT12):
    USD → property → has_data_provenance → extractor → extracted_from → its
    REGION (a point in the world) → is_on_resource → document."""
    from s3dgraphy.nodes.annotation_region_node import AnnotationRegionNode
    g.add_node(ExtractorNode(xid, name, data={P.SPOT_KEY: {"type_max": code, "type_min": code_min, "category": cat}}))
    g.add_node(AnnotationRegionNode(f"{xid}.r", name, geometry_kind="point", coords=[[x, y, z]], crs=CRS,
                                    resource_id=doc))
    g.add_edge(f"{xid}_on", f"{xid}.r", doc, "is_on_resource")
    g.add_edge(f"{xid}_from", xid, f"{xid}.r", "extracted_from")
    if g.find_node_by_id(usd) is None:
        g.add_node(DocumentaryStratigraphicUnit(usd, usd))
        if epoch:
            g.add_edge(f"{usd}_ep", usd, epoch, "has_first_epoch")
    for q, v in (("elevation_max_absolute", z), ("elevation_min_absolute", zmin)):
        if v is None:
            continue
        pid = f"{usd}.{xid}.{q}"
        g.add_node(PropertyNode(pid, q, value=v, property_type=q))
        g.add_edge(f"{usd}_{pid}", usd, pid, "has_property")
        g.add_edge(f"{pid}_prov", pid, xid, "has_data_provenance")


def bench():
    """SYNTHETIC. A US in section (US1, the Roman ground), cut by a pit
    (US2−, Roman, open in the Roman epoch) filled by US3 in the modern epoch;
    a modern fill US4 over everything. Two cores
    (C1, C2) and a geophysical survey (GPR) give 8 spot heights of the top of
    the Roman ground: 5 PQ1, one PQ2 (the cut), one PQ3 (core too short), one
    PQ5 (a wall top). Two epochs."""
    g = Graph("PT9", name="paleosuperficie")
    g.add_node(EpochNode("EP.R", "Romana", 0, 400))
    g.add_node(EpochNode("EP.M", "Moderna", 1800, 2000))
    g.add_node(StratigraphicUnit("US1", "US1"))
    g.add_node(NegativeStratigraphicUnit("US2", "US2"))
    g.add_node(StratigraphicUnit("US3", "US3"))
    g.add_node(StratigraphicUnit("US4", "US4"))
    for u, ep in (("US1", "EP.R"), ("US2", "EP.R"), ("US3", "EP.M"), ("US4", "EP.M")):
        g.add_edge(f"{u}_ep", u, ep, "has_first_epoch")
    g.add_edge("c1", "US2", "US1", "cuts")
    g.add_edge("f1", "US3", "US2", "fills")
    g.add_edge("o1", "US4", "US1", "overlies")
    g.add_edge("o2", "US4", "US3", "overlies")
    for d, n in (("D.C1", "Carotaggio C1"), ("D.C2", "Carotaggio C2"), ("D.GPR", "Georadar 2019")):
        g.add_node(DocumentNode(d, n))
    pts = [("X1", "C1 tetto", "D.C1", 0.0, 0.0, 20.0, "PQ1"),
           ("X2", "C2 tetto", "D.C2", 40.0, 5.0, 21.0, "PQ1"),
           ("X3", "GPR a", "D.GPR", 10.0, 35.0, 20.6, "PQ1"),
           ("X4", "GPR b", "D.GPR", 38.0, 40.0, 21.8, "PQ1"),
           ("X5", "GPR c", "D.GPR", 22.0, 18.0, 20.9, "Pq1"),
           ("X6", "C1 taglio", "D.C1", 20.0, 2.0, 19.0, "PQ2"),
           ("X7", "C2 corto", "D.C2", 30.0, 30.0, 22.5, "PQ3"),
           ("X8", "GPR muro", "D.GPR", 25.0, 25.0, 21.4, "PQ5")]
    for xid, name, doc, x, y, z, code in pts:
        _spot(g, xid, name, doc, f"USD.{xid}", x, y, z, code, epoch="EP.R")
    return g


# ── the visual rules: render modes ───────────────────────────────────────────

def test_render_modes_in_the_visual_rules():
    rules = load_json_mapping("em_visual_rules.json")
    assert rules["version"] in ("1.6.55", "1.6.56", "1.6.57", "1.6.58", "1.6.59", "1.6.60", "1.6.61", "1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "1.6.55" in rules["_changelog"]  # 1.6.56 MICRO-PT10
    rm = rules["render_modes"]
    assert set(rm) >= {"binary", "evidence_gradient", "point_glyph", "spot_glyphs", "core", "fill_map"}
    eg = rm["evidence_gradient"]
    assert eg["from"] == {"node_style": "USD", "key": "border_color"}
    assert eg["to"] == {"node_style": "USVs", "key": "border_color"}
    assert eg["anchor"] == "combines" and eg["radius_m"] > 0 and eg["curve"] in eg["curves"]
    # the colours are TAKEN from the families, not written again
    ns = rules["node_styles"]
    assert ns[eg["from"]["node_style"]]["style"]["border_color"] == "#D86400"
    assert ns[eg["to"]["node_style"]]["style"]["border_color"] == "#248FE7"
    assert rm["point_glyph"]["size_px"] > 0 and rm["core"]["min_radius_px"] > 0
    sg = rm["spot_glyphs"]
    assert {sg[k]["shape"] for k in ("on_interface", "lower_bound", "upper_bound", "structure", "undefined")} == \
        {"disc", "arrow_up", "arrow_down", "square", "ring"}
    # not the style of a node type: no node_styles entry carries a gradient
    assert not any("evidence_gradient" in json.dumps(v) for v in ns.values())
    assert P.render_rules()["evidence_gradient"]["radius_m"] == eg["radius_m"]


def test_the_datamodel_declares_the_spot_height():
    dm = load_json_mapping("s3Dgraphy_node_datamodel.json")
    assert dm["s3Dgraphy_data_model_version"] == "1.6.116"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.);   1.6.68 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà, la posizione ricavata);1.6.67 dal 8 dic 2026 (MICRO-PT16: i punti quota dall'import mappato, spot_height allargato); 1.6.66 dal 8 dic 2026 (MICRO-PT14: l'epoca a cui si riferisce l'estrattore, ExtractorNode data.refers_to); 1.6.65 dal 8 dic 2026 (MICRO-PT13: le origini dei parametri, la carta degli interri, la campagna di carotaggio); 1.6.64 MICRO-PT12: proposed in PT9, declared in PT12
    ext = dm["paradata_nodes"]["ParadataNode"]["subtypes"]["ExtractorNode"]["properties"]
    assert P.SPOT_KEY in ext and "position" not in json.dumps(ext[P.SPOT_KEY]["shape"])


# ── the classification of the spot heights ───────────────────────────────────


@pytest.mark.skipif(not (VOCABS / "skos" / "spot-height-type.ttl").exists(), reason="vocabularies not beside")
def test_the_table_follows_the_vocabulary():
    ttl = (VOCABS / "skos" / "spot-height-type.ttl").read_text(encoding="utf-8")
    assert f'owl:versionInfo "{P.SPOT_TYPES_VERSION}"' in ttl
    card = (VOCABS / "schemes" / "em-spot-height-type.yaml").read_text(encoding="utf-8")
    assert P.SPOT_TYPES_SCHEME in card

    def members(coll):
        m = re.search(rf"em:{coll} a skos:Collection.*?skos:member ([^.]*) \.", ttl, re.S)
        return {s.strip().replace("em:pq", "PQ") for s in m.group(1).split(",")}
    assert members("terrain") == {k for k, v in P.SPOT_TYPES.items() if v["group"] == "terrain"}
    assert members("structures") == {k for k, v in P.SPOT_TYPES.items() if v["group"] == "structure"}
    assert members("undefined") == {k for k, v in P.SPOT_TYPES.items() if v["group"] == "undefined"}
    for k, v in P.SPOT_TYPES.items():
        assert f'skos:scopeNote "relation: {v["relation"]}' in ttl.split(f"em:{k.lower()} a skos:Concept")[1].split("dct:source")[0]


# ── the palaeosurface of an epoch ────────────────────────────────────────────

def test_spot_heights_read_through_the_grammar():
    g = bench()
    sp = {s["extractor"]: s for s in P.spot_heights(g)}
    assert len(sp) == 8
    assert sp["X1"]["document"] == "D.C1" and sp["X1"]["units"] == ["USD.X1"] and sp["X1"]["z"] == 20.0
    assert sp["X5"]["code"] == "PQ1"  # «Pq1» kept as written, read as PQ1
    assert sp["X6"]["relation"] == "lower_bound" and sp["X7"]["relation"] == "upper_bound"
    assert sp["X8"]["group"] == "structure"


def test_epoch_paleosurface_changes_with_the_epoch():
    g = bench()
    r = P.epoch_paleosurface(g, "EP.R")
    roles = {p["unit"]: p["role"] for p in r["portions"]}
    assert roles["US1"] == "top" and roles["US2"] == "cut"
    assert "US3" not in roles  # the pit is filled only in the modern epoch
    assert all(roles[f"USD.X{i}"] == "point" for i in range(1, 9))
    fam = {p["unit"]: p["family"] for p in r["portions"]}
    assert fam["US1"] == "stratigraphic" and fam["USD.X1"] == "documentary"
    assert "US4" not in roles  # modern: not alive
    m = P.epoch_paleosurface(g, "EP.M")
    roles_m = {p["unit"]: p["role"] for p in m["portions"]}
    covered = {c["unit"]: c["covered_by"] for c in m["covered"]}
    assert roles_m.get("US4") == "top"
    assert covered["US1"] == ["US4"] and covered["US3"] == ["US4"] and covered["US2"] == ["US3"]
    assert "US1" not in roles_m
    assert r["horizon"] == (0, 400) and m["name"] == "Moderna"


def test_nothing_is_written_by_reading():
    g = bench()
    n0, e0 = len(g.nodes), len(g.edges)
    P.epoch_paleosurface(g, "EP.R")
    P.spot_heights(g)
    assert (len(g.nodes), len(g.edges)) == (n0, e0)


# ── the interpolation: a combiner and its USV/s ──────────────────────────────


# ── the gradient of evidence (a render mode) ─────────────────────────────────

def test_evidence_weight():
    assert P.evidence_weight(0, 25) == 1.0 and P.evidence_weight(25, 25) == 0.0 and P.evidence_weight(None, 25) == 0.0
    for curve in ("linear", "smoothstep", "exponential"):
        ws = [P.evidence_weight(d, 25, curve) for d in (0, 5, 10, 20, 30)]
        assert ws == sorted(ws, reverse=True) and ws[-1] == 0.0


# ── the boreholes table ──────────────────────────────────────────────────────


# ── rasters computed elsewhere ───────────────────────────────────────────────


# ── the em.json keeps it all ─────────────────────────────────────────────────
