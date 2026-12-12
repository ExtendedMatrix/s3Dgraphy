"""The group or community — crm:E74 Group (MICRO-PT45).

E.D., 12 Dec 2026 (answer d.2 to the report of MICRO-PT42): a node for the
group or the community, beside the :class:`~s3dgraphy.nodes.author_node.
AuthorNode`, in the family of the actors and of the rights. HDT-O v1.1 points
two properties of an HC10 Heritage Valuation at an E74 Group:

* **HP12 regards as origin** — the group for which the valued thing is direct
  heritage, by originating, being created, valued or maintained in it (the
  valuation of the Al-Aqsa Mosque regards as origin the Muslim worshippers);
* **HP13 had target** — the group expected to value the thing as heritage
  following the declaration (the Cypriot and Greek population for the Icon of
  the Nativity; for UNESCO, the nations under the UN).

Until MICRO-PT42 the only actor of the datamodel was the AuthorNode (E21
Person): a person is not a group, and a reasoner reading the range of HP12
would have typed one as the other. A community has no field of its own beyond
the name and the description: who it is, is said in words.
"""
from typing import Any, Dict, Optional

from .base_node import Node


class CommunityNode(Node):
    """A group or a community (crm:E74 Group): the worshippers of a sanctuary,
    the population of a town, the nations of a convention. ``node_type =
    "community"``."""
    node_type = "community"

    def __init__(self, node_id: str, name: str = "", description: str = "",
                 data: Optional[Dict[str, Any]] = None):
        super().__init__(node_id=node_id, name=name, description=description)
        self.data = dict(data or {})

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.node_id, "type": self.node_type, "name": self.name,
                "description": self.description, "data": dict(self.data)}
