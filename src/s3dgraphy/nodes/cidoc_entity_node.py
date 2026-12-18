"""The CIDOC entity: a node of a CIDOC-family class no EM type implements.

«Tutto CIDOC richiamabile tramite s3Dgraphy» (E.D., 18 Dec 2026, MICRO-PT65):
a mapping may name ANY class of the registry (:mod:`s3dgraphy.cidoc_registry`,
CIDOC-CRM 7.1.3, CRMarchaeo, CRMsci, CRMdig, CRMinf, CRMgeo). When a graph uses
one that no EM type implements — an institution («SABAP - Bologna», E74 Group),
a material as a thing, a type — the node that is born is THIS one, and it
carries its class.

How it carries it, without a new field in ``data`` (the rule of the MICRO): the
class IS the node's declared type. An instance's ``node_type`` is the compact
name of its class (``crm:E74_Group``), so em.json writes it where every node
writes its type, the GraphML side channel and the RDF projection read it from
there, and a reader that meets a type spelt ``<prefix>:<local>`` of the
registry knows which Python class to build (:func:`node_class_for_type`).
``cidoc_entity`` — the class attribute — is only the key the class is
registered under; an instance never keeps it.

One node per identity: name AND class (the importers find «Gilding» the type
and «Gilding» the material as two nodes). Promotion to an EM type, by an act of
interpretation, keeps the identity: :func:`s3dgraphy.cidoc_entities.promote`.
"""

from __future__ import annotations

from typing import Optional

from .base_node import Node

#: the class an entity takes when none is said (the top of the family)
DEFAULT_CLASS = "crm:E1_CRM_Entity"


def canonical_class(term: Optional[str]) -> Optional[str]:
    """The compact name of a CLASS of the registry, or None."""
    if not term:
        return None
    from .. import cidoc_registry
    entry = cidoc_registry.lookup(term)
    if not entry or entry["kind"] != "class":
        return None
    return entry["compact"]


def is_cidoc_class_type(node_type: Optional[str]) -> bool:
    """True when a node_type is a class of the CIDOC registry written as its
    compact name (``crm:E74_Group``) — the type of a :class:`CidocEntityNode`."""
    if not isinstance(node_type, str) or ":" not in node_type:
        return False
    return canonical_class(node_type) == node_type


class CidocEntityNode(Node):
    """A node of a CIDOC-family class with no EM type; ``node_type`` is the class."""

    node_type = "cidoc_entity"

    def __init__(self, node_id, name, cidoc_class: Optional[str] = None,
                 description: str = ""):
        super().__init__(node_id, name, description)
        compact = canonical_class(cidoc_class or DEFAULT_CLASS)
        if compact is None:
            raise ValueError(f"{cidoc_class!r} is not a class of the CIDOC registry")
        self.node_type = compact

    @property
    def cidoc_class(self) -> str:
        return self.node_type

    @property
    def family(self) -> str:
        from .. import cidoc_registry
        return cidoc_registry.family_of(self.node_type) or "entity"

    def to_dict(self):
        return {"id": self.node_id, "name": self.name, "node_type": self.node_type,
                "description": self.description, "family": self.family}


def node_class_for_type(node_type: Optional[str]):
    """The Python class of a node_type: the registered one, or
    :class:`CidocEntityNode` for a class of the CIDOC registry; None otherwise."""
    cls = Node.node_type_map.get(node_type) if node_type else None
    if cls is not None:
        return cls
    if is_cidoc_class_type(node_type):
        return CidocEntityNode
    if isinstance(node_type, str) and ":" in node_type and canonical_class(node_type):
        return CidocEntityNode            # a non-canonical spelling of a class
    return None
