"""MICRO-PT40 (E.D., 11 Dec 2026): the phrase of «is in work» and the twin works.

- connections 1.6.66: ``is_in_functional_unit`` has its ``ui_phrase`` (EN in
  the datamodel, IT in datamodel_translations 1.31), the member first both
  ways; ``is_comparable_to`` keeps none (a comparison carries its role and has
  its own gesture);
- ``functional_units.twins`` and the ``twins`` entry of ``coherence``: same
  name (case apart), same declared scale, same members; nested functional
  units are not compared.

The minimal graphs are SYNTHETIC; TempluMare_v14 is read from a COPY in /tmp
(skipped when the copy is not there).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from s3dgraphy import api
from s3dgraphy import functional_units as FU
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit
from s3dgraphy.tools import datamodel_i18n as i18n

CFG = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"
TEMPLU = Path("/tmp/pt40/T/EM/TempluMare_v14.em.json")


# ── 1 · the phrase ──────────────────────────────────────────────────────────

def test_is_in_functional_unit_has_its_phrase_member_first():
    conn = json.loads((CFG / "s3Dgraphy_connections_datamodel.json").read_text(encoding="utf-8"))
    assert conn["s3Dgraphy_connections_model_version"] == "1.6.101"  #   1.6.74 MICRO-PT56 (includes_study from a StudyNode: the sub-study);  1.6.71 MICRO-DM1 (sampled_from);1.6.70 MICRO-PT46 (is_referred_to_by, HP25 to a document); 1.6.69 MICRO-PT45 (had_target, identified_with);1.6.68 MICRO-PT43
    edge = conn["edge_types"]["is_in_functional_unit"]
    assert edge["ui_phrase"] == {"as_source": "{node} in functional unit {x}",
                                 "as_target": "{x} in functional unit {node}"}
    # the comparison keeps no phrase: its own gesture, with its role
    assert "ui_phrase" not in conn["edge_types"]["is_comparable_to"]


def test_the_phrase_in_italian_and_the_fallback():
    assert i18n.edge_ui_phrase("is_in_functional_unit", "as_source", "it") == "{node} nell'unità funzionale {x}"
    assert i18n.edge_ui_phrase("is_in_functional_unit", "as_target", "it") == "{x} nell'unità funzionale {node}"
    assert i18n.edge_ui_phrase("is_in_functional_unit", "as_target", "fr") == "{x} dans l'unité fonctionnelle {node}"
    tr = json.loads((CFG / "datamodel_translations.json").read_text(encoding="utf-8"))
    assert tr["version"] == "1.55"  # 1.37 before MICRO-PT88


#  1.34 dal 12 dic 2026 (MICRO-PT46: is_referred_to_by); 1.33 dal 12 dic 2026 (MICRO-PT45: CommunityNode, had_target, identified_with, frasi di regards_as_origin); ── 2 · the twins ───────────────────────────────────────────────────────────

def _minimal():
    """Two «Room» (one nested in the Villa, one loose) with the same members;
    a «room» with a different scale; a «Room» with one member less; a nameless
    pair; and a «Hall» pair that differ only by a NESTED unit."""
    g = Graph("PT40", name="twins")
    for fid, name, sc, created in (
            ("VILLA", "Villa", "building", "2026-11-23T10:00:00Z"),
            ("R1", "Room", "room", "2026-11-23T10:00:01Z"),
            ("R2", " room ", "room", "2026-12-07T22:00:00Z"),
            ("R3", "Room", "component", None),
            ("R4", "Room", "room", None),
            ("N1", "", "room", None), ("N2", "", "room", None),
            ("H1", "Hall", None, None), ("H2", "hall", None, "2026-12-01T00:00:00Z"),
            ("NICHE", "Niche", "component", None)):
        fu = FunctionalUnitNodeGroup(fid, name, scale=sc)
        if created:
            if not isinstance(getattr(fu, "data", None), dict):
                fu.data = {}
            fu.data["created_at"] = created
        g.add_node(fu)
    for uid in ("US1", "US2", "US3"):
        g.add_node(StratigraphicUnit(uid, uid))
    FU.nest(g, "R1", "VILLA")
    for fu in ("R1", "R2", "R3"):
        for uid in ("US1", "US2"):
            FU.nest(g, uid, fu)
    FU.nest(g, "US1", "R4")
    for fu in ("N1", "N2", "H1", "H2"):
        FU.nest(g, "US3", fu)
    FU.nest(g, "NICHE", "H1")        # nested: not compared
    return g


def test_twins_the_rule():
    tw = FU.twins(_minimal())
    assert [g["name"] for g in tw] == ["hall", "Room"]  # the name of the oldest
    hall, room = tw
    # the oldest first; one that does not say when last
    assert [u["id"] for u in room["units"]] == ["R1", "R2"]
    assert room["scale"] == "room" and room["members"] == ["US1", "US2"]
    assert room["units"][0]["parents"] == ["VILLA"] and room["units"][1]["parents"] == []
    assert room["units"][0]["created_at"] == "2026-11-23T10:00:01Z"
    assert [u["id"] for u in hall["units"]] == ["H2", "H1"]
    assert hall["scale"] is None and hall["members"] == ["US3"]


def test_coherence_says_the_twins():
    g = _minimal()
    co = FU.coherence(g, lang="it")
    assert [x["name"] for x in co["twins"]] == ["hall", "Room"]  # the name of the oldest
    said = [w for w in co["warnings"] if "sono la stessa" in w]
    assert len(said) == 2 and "«Room»" in said[1] and "2 membri uguali" in said[1]
    en = FU.coherence(g, lang="en")
    assert any("are the same" in w and "no scale" in w for w in en["warnings"])
    # nothing written
    assert len(g.nodes) == len(_minimal().nodes)


def test_no_twins_no_entry_noise():
    g = Graph("PT40b", name="one")
    g.add_node(FunctionalUnitNodeGroup("A", "Room", scale="room"))
    assert FU.twins(g) == []
    assert FU.coherence(g)["twins"] == []


@pytest.mark.skipif(not TEMPLU.exists(), reason="the copy of TempluMare_v14 is not in /tmp/pt40")
def test_templumare_v14_six_rooms_twice():
    graph, _ = api.load_emjson(json.loads(TEMPLU.read_text(encoding="utf-8")))
    tw = FU.twins(graph)
    assert sorted(g["name"] for g in tw) == sorted([
        "Columnade", "Columnade at the entrance", "Courtyard", "Foundations of the temple",
        "Lintel of the columnade", "Temple"])
    for g in tw:
        assert len(g["units"]) == 2 and g["scale"] == "room"
        old, new = g["units"]
        # the series of 23 Nov nested in TempluMare, the copy of 7 Dec outside
        assert old["created_at"].startswith("2026-11-23") and new["created_at"].startswith("2026-12-07")
        tm = graph.find_node_by_id(old["parents"][0])
        assert tm.name == "TempluMare" and new["parents"] == []
    lintel = next(g for g in tw if g["name"] == "Lintel of the columnade")
    assert len(lintel["members"]) == 5
    co = FU.coherence(graph, lang="en")
    assert len(co["twins"]) == 6
    assert sum("are the same" in w for w in co["warnings"]) == 6
