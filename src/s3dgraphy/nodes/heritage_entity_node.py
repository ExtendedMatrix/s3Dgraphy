"""
HeritageEntityNode — Heritage Entity node (HDT-O HC1).

Represents an HC1 Heritage Entity as defined in the Heritage Digital Twin
Ontology (HDT-O), ECHOES Deliverable D7.1 (May 2024): any real-world entity
socially recognized as having cultural, historical or scientific value
(heritage status is an attributed ROLE, context-dependent and dynamic).

It is the real-world referent that an HC2 Heritage Digital Twin (HDTNode) is
a digital twin OF. It completes the canonical HDT-O containment chain that
s3Dgraphy expresses:

    HC1 (HeritageEntityNode) ─HP1 has_digital_twin→ HC2 (HDTNode)
        ─HP33 contains_proposition_set→ HC16 (em:EMGraph / GraphNode)

Granularity connector (declared in s3Dgraphy_connections_datamodel.json):

* has_digital_twin  — Node → HDTNode  (HP1)  ← a HeritageEntityNode is a
  valid source (it is a Node subclass), so no new edge type is needed.

HDT-O view: this class is part of the HDT-O layer, not the stratigrapher
palette (like HDTNode / GraphNode) — it is authored in HDT-aware tooling and
projected to RDF, but does not appear in the default EM node palette.
"""
from .base_node import Node


class HeritageEntityNode(Node):
    """
    HC1 Heritage Entity (HDT-O / ECHOES D7.1).

    Attributes:
        entity_kind (str, optional): free label for the kind of heritage
            entity (e.g. "monument", "site", "landscape"). The HC3 Tangible /
            HC4 Intangible specializations are the two subclasses below
            (MICRO-PT75); this general HC1 node covers the case where the
            source does not say. In a graph the kind is a node, reached with
            crm:P2_has_type (s3dgraphy.data_to_nodes.set_kind): given here, it
            waits in data until the graph is next opened.
        authority_refs (list, optional): external authority identifiers for
            the entity (Getty TGN, Wikidata, …) — populated by the P1-D
            authority resolver when available.
    """
    node_type = "heritage_entity"

    def __init__(self, node_id, name="Unnamed Heritage Entity", description="",
                 entity_kind=None, authority_refs=None):
        super().__init__(node_id=node_id, name=name, description=description)
        self.data = {"authority_refs": authority_refs or []}
        if entity_kind is not None:      # until it is in a graph: see the docstring
            self.data["entity_kind"] = entity_kind

    def to_dict(self):
        return {
            "id": self.node_id,
            "type": self.node_type,
            "name": self.name,
            "description": self.description,
            "data": self.data,
        }


class TangibleHeritageEntityNode(HeritageEntityNode):
    """HC3 Tangible Heritage Entity (HDT-O 1.1, ⊂ HC1, ⊂ crm:E18 Physical Thing).

    MICRO-PT75 (E.D., 19 Dec 2026): a MATERIAL heritage entity — the icon of
    the Nativity of Derynia (ECHOES D7.1, Fig. 11). Its class is carried the way
    a CIDOC entity carries it: the ``node_type`` IS the compact class of the
    registry (``hdto:HC3_Tangible_Heritage_Entity``), no field in ``data``. As
    an E18 it takes the CIDOC relations of a physical thing (P43, P44, P45, P46,
    P50, P53, P138i …, judged by the registry) and ``has_property`` for its
    qualia; P108i was produced by is admitted by the datamodel
    (``mapping.admitted_properties``), as D7.1 draws it.
    """
    node_type = "hdto:HC3_Tangible_Heritage_Entity"


class IntangibleHeritageEntityNode(HeritageEntityNode):
    """HC4 Intangible Heritage Entity (HDT-O 1.1, ⊂ HC1, ⊂ crm:E89 Propositional Object).

    MICRO-PT75: expressions, traditions, practices, beliefs — «Orthodox beliefs
    and faith symbolic representations» of D7.1 Fig. 11, reached from an HC3 by
    hdto:HP5_has_intangible_heritage_entity. ``node_type`` is the compact class.
    """
    node_type = "hdto:HC4_Intangible_Heritage_Entity"
