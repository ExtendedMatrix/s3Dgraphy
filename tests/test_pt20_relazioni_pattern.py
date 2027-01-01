"""MICRO-PT20 (E.D., 8 Dec 2026) · the view of patterns: the time in vertical, a
nested pattern once, no contemporaneity.

E.D.: «il tempo in verticale, dove possibile» — «non metterei tutte queste
relazioni e non farei tempistiche in sovrapposizione, perché abbiamo deciso di
istanziare più volte i nodi che stanno in gruppi diversi». Visual rules 1.6.62
declare it (`node_styles.FunctionalUnitNodeGroup.pattern.relations`); EMStudio's
`scripts/check-pattern-time.mjs` holds the drawing.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CFG = ROOT / "src/s3dgraphy/JSON_config"
VR = json.loads((CFG / "em_visual_rules.json").read_text(encoding="utf-8"))
REL = VR["node_styles"]["FunctionalUnitNodeGroup"]["pattern"]["relations"]
CONN = json.loads((CFG / "s3Dgraphy_connections_datamodel.json").read_text(encoding="utf-8"))


def test_version():
    assert VR["version"] in ("1.6.62", "1.6.63", "1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "1.6.62" in VR["_changelog"]


def test_time_in_vertical():
    assert REL["time_axis"] == "vertical"
    assert REL["order"] == {"direction": "down", "from": "later", "head_on": "earlier"}
    assert REL["not_temporal"] == "side"


def test_a_nested_pattern_once():
    assert REL["nested"] == "once"


def test_no_contemporaneity_in_the_view():
    assert REL["hidden"] == ["same_time"]


def test_nothing_new_in_the_language():
    """a declaration of layout: no edge type, no sign, no key of the shared mark added"""
    assert "is_after" in json.dumps(CONN) and "has_same_time" in json.dumps(CONN)
    assert set(REL) == {"_comment", "time_axis", "order", "not_temporal", "nested", "hidden"}
    # «count» in PT20 (question 1 of its report); «none» since 1.6.64 (MICRO-PT22)
    assert VR["node_styles"]["FunctionalUnitNodeGroup"]["shared_member"]["mark"] in ("count", "none")
