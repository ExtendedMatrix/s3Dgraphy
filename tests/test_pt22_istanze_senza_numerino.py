"""MICRO-PT22 (E.D., 8 Dec 2026, «procedi» on questions 1–2 of the report of
MICRO-PT20) · the instances without a number, the contact only physical.

- visual rules 1.6.64: ``node_styles.FunctionalUnitNodeGroup.shared_member.mark``
  count → none. A unit in more than one pattern is instanced in each; no sign
  counts its patterns; selecting one instance lights them all (EMStudio).
- :mod:`s3dgraphy.functional_relations`: the CONTACT between two patterns
  (MICRO-PT6) is born from the physical relations between their units only,
  never from the units they share (``derived.shared`` is gone). No relation
  takes its place.
"""
from __future__ import annotations

import json
from pathlib import Path

from s3dgraphy import functional_matrix as FM
from s3dgraphy import functional_relations as FR
from s3dgraphy.graph import Graph
from s3dgraphy.nodes.epoch_node import EpochNode
from s3dgraphy.nodes.group_node import FunctionalUnitNodeGroup
from s3dgraphy.nodes.stratigraphic_node import StratigraphicUnit

CFG = Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"
VR = json.loads((CFG / "em_visual_rules.json").read_text(encoding="utf-8"))


def _member(g, uid, fid):
    g.add_edge(f"{uid}_in_{fid}", uid, fid, "is_in_functional_unit")


def _two_patterns(*, physical: bool) -> Graph:
    """SYNTHETIC. Pattern A (U1, U2, S) and pattern B (U3, U4, S): S is in
    both. With ``physical`` U2 is bonded to U3 (a physical relation that is
    not an order); without it the two share S and nothing else."""
    g = Graph("PT22", name="pt22")
    g.add_node(EpochNode("EP", "Romana", 0, 400))
    for uid in ("U1", "U2", "U3", "U4", "S"):
        g.add_node(StratigraphicUnit(uid, uid))
        g.add_edge(f"{uid}_fe", uid, "EP", "has_first_epoch")
    for fid, name in (("A", "a"), ("B", "b")):
        g.add_node(FunctionalUnitNodeGroup(fid, name, scale="building"))
    for uid in ("U1", "U2", "S"):
        _member(g, uid, "A")
    for uid in ("U3", "U4", "S"):
        _member(g, uid, "B")
    if physical:
        g.add_edge("bond", "U2", "U3", "bonded_to")
    return g


def _contacts(g):
    return [r for r in FR.pattern_relations(g)["relations"] if r["kind"] == FR.CONTACT]


def test_visual_rules_say_no_number():
    assert VR["version"] in ("1.6.64", "1.6.65", "1.6.66", "1.6.67", "1.6.68", "1.6.69", "1.6.70", "1.6.71", "1.6.72", "1.6.73", "1.6.74", "1.6.75", "1.6.76", "1.6.77", "1.6.78", "1.6.79", "1.6.80", "1.6.81", "1.6.82") and "1.6.64" in VR["_changelog"]  # 1.6.65 MICRO-PT45
    sm = VR["node_styles"]["FunctionalUnitNodeGroup"]["shared_member"]
    assert sm["mark"] == "none" and sm["min_patterns"] == 2
    assert set(sm) == {"_comment", "mark", "min_patterns"}   # no new key, no new sign


def test_shared_units_alone_make_no_contact():
    g = _two_patterns(physical=False)
    assert FR.derived_pairs(g)["contact"] == {}
    assert _contacts(g) == []


def test_a_physical_relation_makes_the_contact():
    g = _two_patterns(physical=True)
    (c,) = _contacts(g)
    assert (c["a"], c["b"]) == ("A", "B") and c["status"] == FR.DERIVED
    assert c["derived"] == {"physical": ["bond"], "n_physical": 1}
    assert "shared" not in c["derived"]


def test_a_physical_relation_through_the_shared_unit_is_no_contact():
    """S is in both patterns: a relation from S is inside each, not between them"""
    g = _two_patterns(physical=False)
    g.add_edge("bond_s", "S", "U3", "bonded_to")
    assert _contacts(g) == []


def test_the_functional_matrix_answers_no_shared_contact():
    g = _two_patterns(physical=False)
    a = FM.functional_matrix(g)
    assert not [r for r in a["relations"]["relations"] if r["kind"] == FR.CONTACT]
    json.dumps(a)
