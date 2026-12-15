"""The sample — CRMsci S13 Sample (MICRO-DM1).

E.D., 15 Dec 2026, 15:25 (decision 1 of the rationale «campione, reperto,
promemoria, bozza», brain ``progetti/stratigraph/design/em-design-razionale-
cinque-decisioni-20261215``): the sample is a node type of its own, mapped on
CRMsci S13 Sample, with an edge towards the unit (or the cut, or — since connections 1.6.72,
MICRO-DM2 — the find, SF or RSF) it was taken from (``sampled_from``).

CRMsci 3.2 (https://cidoc-crm.org/extensions/crmsci/rdfs/3.2/CRMsci_v3.2.rdf):

* **S13 Sample** ⊂ S11 Amount of Matter — «instances of S11 Amount of Matter
  taken from some instance of S10 Material Substantial», representative of it
  or kept for further analysis;
* **S2 Sample Taking** ⊂ S1 Matter Removal — the activity that takes it:
  ``O3 sampled from`` (→ S10 Material Substantial), ``O5 removed`` (→ S13).

THE TAKING STAYS IN THE NODE. Its date, who took it, where and how oriented,
how much (a quantity with its unit; the box may stay empty and say so) are the
sample's own PROPERTIES — PropertyNodes reached by ``has_property`` and the
author by ``has_author``, never fields of ``data`` (the rule of E.D., 8 Dec
2026). The working graph stays lean: no act node. The RDF projection writes the
taking as an S2 of its own (``<sample>/taking``: O3 towards the unit, O5
towards the sample), so interoperability is complete without a second node.

THE SAMPLING GROUP is an identifier carried by each sample (the quale
``sampling_group``) plus the mark «control sample» (the quale
``control_sample``): no group node until a tool asks for one. The PLANNED
ANALYSIS is a term of the SKOS module ``em-sample-analysis`` of
stratigraph-templates (the quale ``planned_analysis``): flotation,
radiocarbon, micromorphology, pollen…

The glyph is NOT decided (an open decision for E.D., DM1): the datamodel
declares the symbol «to be defined» and no visual rule is written.
"""
from typing import Any, Dict, Optional

from .base_node import Node


class SampleNode(Node):
    """A sample taken from a unit, a cut or a find (crmsci:S13 Sample): sediment for
    flotation, charcoal for radiocarbon, an oriented block for micromorphology.
    ``node_type = "sample"``. Its name is the sample's number (S041)."""
    node_type = "sample"

    def __init__(self, node_id: str, name: str = "", description: str = "",
                 data: Optional[Dict[str, Any]] = None):
        super().__init__(node_id=node_id, name=name, description=description)
        self.data = dict(data or {})

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.node_id, "type": self.node_type, "name": self.name,
                "description": self.description, "data": dict(self.data)}
