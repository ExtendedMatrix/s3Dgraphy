"""The bag of finds — a node of its own (MICRO «il sacchetto diventa un nodo»).

E.D., 23 Dec 2026, replacing the decision of 15 Dec 2026 (MICRO-DM1, decision
2: «the bag is a card attached to the unit, the TMA way, no new node type»).
On the field the bag is a thing: it has a tag, it is photographed, it travels,
it ends up in a crate. Nothing can be linked to what is not a node — a
photograph, a label, a place — so the bag becomes one.

* Its NAME is the bag's number as the recorder writes it (P031).
* It is ``collected_from`` the unit its finds were collected from (connections
  1.6.81), as a sample is ``sampled_from`` its unit.
* Its COUNTS are its own PropertyNodes ``finds_count`` (em_qualia_types
  1.6.36), class and part as the PropertyNode's ``data.find_class`` /
  ``data.find_part`` (the logic of the ICCD Tabella Materiali, TMA): no more
  counts on the unit.
* A notable piece taken out of it becomes a find of its own (SF, RSF) that is
  ``taken_out_of`` the bag (it replaces the property ``from_container``).
* Photographs and files: ``has_linked_resource``; documents:
  ``has_documentation``.

The CIDOC class is written in ONE place, the node datamodel
(``sample_nodes.FindsBagNode.mapping.cidoc``, a proposal to discuss with
Felicetti); nothing in the code names it.

The glyph is src/2D/hdto/finds_bag.svg, approved by E.D. on 1 Jan 2027
(MICRO-PYA13; a draft since 23 Dec 2026).
"""
from typing import Any, Dict, Optional

from .base_node import Node


class FindsBagNode(Node):
    """A bag of finds collected from a unit, holder of its counts.

    «Bag P031 of unit 2501, 12 sherds». ``node_type = "finds_bag"``. Its name
    is the bag's number as written on it."""
    node_type = "finds_bag"

    def __init__(self, node_id: str, name: str = "", description: str = "",
                 data: Optional[Dict[str, Any]] = None):
        super().__init__(node_id=node_id, name=name, description=description)
        self.data = dict(data or {})

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.node_id, "type": self.node_type, "name": self.name,
                "description": self.description, "data": dict(self.data)}
