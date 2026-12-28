"""The working note on a graph (MICRO-COL8, E.D. 28 Dec 2026, 10:27).

The «Comment Node» of the EM manual, in the datamodel since nodes 1.6.102. Its
TEXT is the node's ``description``; ``data`` holds its ``state`` (``open`` or
``resolved``) and its ``date``. What it speaks of is said by ``is_about``, who
wrote it by ``has_author``; where its box is, by the layout. No calculation
reads it: see :mod:`s3dgraphy.notes`.
"""
from typing import Any, Dict, Optional

from .base_node import Node


class CommentNode(Node):
    """A working note, open or resolved. ``node_type = "comment"``."""
    node_type = "comment"

    def __init__(self, node_id: str, name: str = "", description: str = "",
                 data: Optional[Dict[str, Any]] = None):
        super().__init__(node_id=node_id, name=name, description=description)
        self.data = dict(data or {})

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.node_id, "type": self.node_type, "name": self.name,
                "description": self.description, "data": dict(self.data)}
