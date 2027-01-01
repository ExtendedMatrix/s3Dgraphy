# s3Dgraphy/nodes/__init__.py

"""
Initialization for the s3Dgraphy nodes module.

This module provides classes for various node types, which are essential components 
of the s3Dgraphy graph structure, including stratigraphic, document, activity, 
property nodes, and more.
"""

from .base_node import Node
from .stratigraphic_node import (
    StratigraphicNode, WorkingUnit,
    StratigraphicUnit, NegativeStratigraphicUnit,
    TransformationStratigraphicUnit,
    StructuralVirtualStratigraphicUnit, NonStructuralVirtualStratigraphicUnit,
    SpecialFindUnit, VirtualSpecialFindUnit, ReusedSpecialFind,
    DocumentaryStratigraphicUnit,
    SeriesOfStratigraphicUnit, SeriesOfDocumentaryStratigraphicUnit,
    SeriesOfStructuralVirtualStratigraphicUnit,
    SeriesOfNonStructuralVirtualStratigraphicUnit,
    SeriesOfVirtualSpecialFindUnit,
    ComponentUnit, SeriesOfComponentUnit,
    DocumentaryComponentUnit, SeriesOfDocumentaryComponentUnit,
    ContinuityNode, StratigraphicEventNode, UnknownNode,
)
from .epoch_node import EpochNode
from .property_node import PropertyNode
from .document_node import DocumentNode
from .combiner_node import CombinerNode
from .extractor_node import ExtractorNode
from .group_node import (
    GroupNode,
    ActivityNodeGroup,
    ParadataNodeGroup,
    TimeBranchNodeGroup,
    LocationNodeGroup,
    FunctionalUnitNodeGroup,
    RepresentationModelNodeGroup,
)
from .paradata_node import ParadataNode
from .geo_position_node import GeoPositionNode
from .representation_node import (RepresentationModelNode,
                                  RepresentationModelDocNode,
                                  RepresentationModelSpecialFindNode)
from .author_node import AuthorNode, AuthorAINode
# MICRO-PT45 (E.D. 12 Dec 2026): the group or community (crm:E74 Group), beside
# the author — the target of HDT-O HP12 regards as origin and HP13 had target.
from .community_node import CommunityNode
# MICRO-DM1 (E.D. 15 Dec 2026): the sample (crmsci:S13 Sample), taken from a
# unit or a cut (sampled_from); the taking projects as an S2 in RDF.
from .sample_node import SampleNode
# MICRO «il sacchetto diventa un nodo» (E.D. 23 Dec 2026): the bag of finds,
# collected_from its unit, holder of its counts; a find is taken_out_of it.
from .finds_bag_node import FindsBagNode
# MICRO-PT65 (E.D. 18 Dec 2026): a node of a CIDOC-family class no EM type
# implements; its node_type IS the class (crm:E74_Group).
from .cidoc_entity_node import CidocEntityNode
from .resource_node import ResourceNode
# …and each FILE of a resource (E.D. 2026-09-30): the resource is the set, the
# file is the member, reached by has_file. Implicit when there is only one.
from .resource_file_node import ResourceFileNode
# …and the TRANSLATION of a text field (E.D. 2026-10-01): the original stays a
# string in its field, each translation is a node of its own (crm:E33, P73).
from .translation_node import TranslationNode
from .embargo_node import EmbargoNode
from .license_node import LicenseNode
from .graph_node import GraphNode
from .hdt_node import HDTNode
from .heritage_entity_node import (HeritageEntityNode, IntangibleHeritageEntityNode,
                                   TangibleHeritageEntityNode)
# MICRO-PT42 (E.D. 11 Dec 2026): the valuation (HC10) and the declaration
# (HC12) — the crown of a work is computed from them (s3dgraphy.heritage).
from .heritage_valuation_node import (HeritageValuationNode,
                                      HeritageDeclarationEventNode,
                                      VALUATION_KINDS)
from .study_node import StudyNode
from .project_node import ProjectNode
from .semantic_shape_node import SemanticShapeNode
# 2D annotator (semantics first): a region of ONE IMAGE, in normalised image
# coordinates. Deliberately NOT a SemanticShapeNode — that one is 3D geometry of
# the SCENE (SP5, where a thing is), this one is E36 Visual Item (which part of
# which picture). See the class docstring for why one class could not be both.
from .annotation_region_node import AnnotationRegionNode, AnnotationRegionError
# Georeferencing (2026-08-29, photogrammetry connector): the CONTROL and the
# SOLUTION that place a reconstructed model in the world. Additive — no existing
# family changed.
from .georeferencing_node import (GCPSetNode, RegistrationTransformNode,
                                  GeoreferencingError)
# MICRO-GIS-BASE (6 Nov 2026): the ground surface of a landscape (a DEM and its
# image, two gis_layer resources) — a geometry of the place, not its identity.
from .landscape_surface_node import LandscapeSurfaceNode
# MICRO-LANDSCAPE-ONTOLOGIA (6 Nov 2026): the units of the Landscape Graph —
# the topographic unit, its negative, the district (D-LG4).
from .landscape_unit_node import (LandscapeUnitNode, TopographicUnitNode,
                                  NegativeTopographicUnitNode, DistrictNode)
# DTC substrate profile (ECHOES). Two event classes: DTCProcessNode (genesis /
# transformation, crmdig:D7) and DTCAcquisitionNode (acquisition / ingestion,
# crmdig:D12 ⊂ D7). Both the INPUT and the OUTPUT are Resources (ResourceNode, E73/D1)
# — see dtc_had_input / dtc_had_output (target ResourceNode). DTCInputNode/
# DTCOutputNode were retired.
from .dtc_node import DTCNode
from .dtc_process_node import DTCProcessNode
from .dtc_acquisition_node import DTCAcquisitionNode
# …and the APPARATUS the step happened on (crmdig:D8), which is NOT one of those
# two: a DTC node is a STEP and a device is a thing in the world. It hangs off
# the event by dtc_happened_on_device (L12), never off the input or the output.
from .dtc_device_node import DTCDeviceNode
# The shared measures of time (E.D., 24 Oct 2026): a periodization (E32) lists
# its horizons (crmgeo:SP10). They live at the level of the CONTAINER, in the
# member `graphs.periodizations` — see s3dgraphy.periodization.
from .periodization_node import PeriodizationNode, HorizonNode
# EM Narrative (DP-79): the story told over the graph. Chapters and blocks are
# ordered STRUCTURES carried by the node, not nodes themselves — see the module
# docstring for why.
from .narrative_node import (
    NarrativeNode, Chapter, Block, NarrativeError,
    NARRATIVE_VIEW_TYPES, NARRATIVE_BLOCK_TYPES,
    BLOCK_PROSE, BLOCK_EMBED, BLOCK_HEADING, HEADING_LEVELS,
)

# The working note, the Comment Node of the EM manual (MICRO-COL8)
from .comment_node import CommentNode

# Define what is available for import when using 'from nodes import *'
__all__ = [
    "Node",
    "CommentNode",
    "NarrativeNode",
    "Chapter",
    "Block",
    "NarrativeError",
    "NARRATIVE_VIEW_TYPES",
    "NARRATIVE_BLOCK_TYPES",
    "BLOCK_PROSE",
    "BLOCK_EMBED",
    "BLOCK_HEADING",
    "HEADING_LEVELS",
    "StratigraphicNode",
    "WorkingUnit",
    "StratigraphicUnit",
    "NegativeStratigraphicUnit",
    "TransformationStratigraphicUnit",
    "StructuralVirtualStratigraphicUnit",
    "NonStructuralVirtualStratigraphicUnit",
    "SpecialFindUnit",
    "VirtualSpecialFindUnit",
    "ReusedSpecialFind",
    "DocumentaryStratigraphicUnit",
    "SeriesOfStratigraphicUnit",
    "SeriesOfDocumentaryStratigraphicUnit",
    "SeriesOfStructuralVirtualStratigraphicUnit",
    "SeriesOfNonStructuralVirtualStratigraphicUnit",
    "SeriesOfVirtualSpecialFindUnit",
    "ComponentUnit",
    "SeriesOfComponentUnit",
    "DocumentaryComponentUnit",
    "SeriesOfDocumentaryComponentUnit",
    "ContinuityNode",
    "StratigraphicEventNode",
    "UnknownNode",
    "EpochNode",
    "PropertyNode",
    "DocumentNode",
    "CombinerNode",
    "ExtractorNode",
    "GroupNode",
    "ActivityNodeGroup",
    "ParadataNodeGroup",
    "TimeBranchNodeGroup",
    "LocationNodeGroup",
    "FunctionalUnitNodeGroup",
    "RepresentationModelNodeGroup",
    "ParadataNode",
    "GeoPositionNode",
    "RepresentationModelNode",
    "RepresentationModelDocNode",
    "RepresentationModelSpecialFindNode",
    "AuthorNode",
    "AuthorAINode",
    "CommunityNode",
    "SampleNode",
    "FindsBagNode",
    "CidocEntityNode",
    "ResourceNode",
    "ResourceFileNode",
    "TranslationNode",
    "EmbargoNode",
    "LicenseNode",
    "GraphNode",
    "HDTNode",
    "HeritageEntityNode",
    "TangibleHeritageEntityNode",
    "IntangibleHeritageEntityNode",
    "HeritageValuationNode",
    "HeritageDeclarationEventNode",
    "VALUATION_KINDS",
    "StudyNode",
    "ProjectNode",
    "SemanticShapeNode",
    "AnnotationRegionNode",
    "GCPSetNode",
    "RegistrationTransformNode",
    "LandscapeSurfaceNode",
    "LandscapeUnitNode",
    "TopographicUnitNode",
    "NegativeTopographicUnitNode",
    "DistrictNode",
    "GeoreferencingError",
    "AnnotationRegionError",
    "DTCNode",
    "DTCProcessNode",
    "DTCAcquisitionNode",
    "DTCDeviceNode",
    "PeriodizationNode",
    "HorizonNode",
]
