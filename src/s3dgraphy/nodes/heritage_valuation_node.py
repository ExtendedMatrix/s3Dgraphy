"""The valuation and the declaration — HDT-O HC10 and HC12 (MICRO-PT42).

E.D., 11 Dec 2026 (brain ``decisioni/posizione-stratigrafia-landscape-pattern-
hdt``, fifth round, and ``concetti/patrimonializzazione-tessuto-ed-etichetta``):

* the WORK (``FunctionalUnitNodeGroup``) is a free identity of research; it
  acts as the HC1 of the graph when it is CROWNED;
* the crown is the outcome of at least one HC10 Heritage Valuation in force —
  not of the digital twin. Valuations are plural, typed (the researcher's
  proposal · a community · an institution), dated, and may contradict each
  other; an HC12 Heritage Declaration Event opens (HP16) or closes (HP17) one.

HDT-O v1.1 (https://echoes-eccch.github.io/HDTO-Heritage-Digital-Twin-Ontology/
html/HDT_v1.1.html):

* **HC10 Heritage Valuation** ⊂ E2 Temporal Entity — «the characterizations of
  instances of E70 Thing as instances of HC1 Heritage Entity … an institutional
  fact … It ends with the loss of the heritage entity value, termination of its
  status by the declaring authority or loss of respect of the declaration».
* **HC12 Heritage Declaration Event** ⊂ E13 Attribute Assignment — «statement
  activities that lead to the identification and declaration of instances of
  E70 Thing as instances of HC1 Heritage Entity … carried out by legal
  committees and authorities».

The KIND of a valuation is a type of the EM vocabulary (``crm:P2_has_type``),
not a class, on the model of ``district_kind``. The dates are the dates every
temporal entity of the datamodel has: ``absolute_time_start`` /
``absolute_time_end`` PropertyNodes reached by ``has_property``.
"""
from typing import Any, Dict, Optional

from .base_node import Node

#: The three kinds of a valuation (E.D., 11 Dec 2026): who recognises the value.
VALUATION_KINDS = ("researcher", "community", "institution")


def _act_dict(node: Node) -> Dict[str, Any]:
    return {"id": node.node_id, "type": node.node_type, "name": node.name,
            "description": node.description, "data": dict(node.data)}


class HeritageValuationNode(Node):
    """HC10 Heritage Valuation — the recognition that a work (or an HC1) has
    heritage value. ``data.valuation_kind``: ``researcher`` · ``community`` ·
    ``institution`` (absent = not said)."""
    node_type = "heritage_valuation"

    def __init__(self, node_id: str, name: str = "", description: str = "",
                 valuation_kind: Optional[str] = None,
                 data: Optional[Dict[str, Any]] = None):
        super().__init__(node_id=node_id, name=name, description=description)
        self.data = dict(data or {})
        if valuation_kind is not None:
            if valuation_kind not in VALUATION_KINDS:
                raise ValueError(f"valuation_kind must be one of {VALUATION_KINDS}, "
                                 f"got {valuation_kind!r}")
            self.data["valuation_kind"] = valuation_kind

    @property
    def valuation_kind(self) -> Optional[str]:
        return self.data.get("valuation_kind")

    def to_dict(self) -> Dict[str, Any]:
        return _act_dict(self)


class HeritageDeclarationEventNode(Node):
    """HC12 Heritage Declaration Event — the formal act of an authority that
    initiates (HP16) or terminates (HP17) a valuation."""
    node_type = "heritage_declaration"

    def __init__(self, node_id: str, name: str = "", description: str = "",
                 data: Optional[Dict[str, Any]] = None):
        super().__init__(node_id=node_id, name=name, description=description)
        self.data = dict(data or {})

    def to_dict(self) -> Dict[str, Any]:
        return _act_dict(self)
