"""s3dgraphy.photogrammetry — what a reconstruction MEANS.

One module, and what is NOT in it is the point: no REST client, no task queue,
no zip. Driving an engine is node-side plumbing and lives in StratiGraph Server;
this side owns the semantics — the DTC genesis, the two modes as two shapes of
the graph, and the refusals that stop a graph from claiming a registration that
did not happen.

The types the delta is made of (``GCPSetNode``, ``RegistrationTransformNode``)
live where every other node class lives, in :mod:`s3dgraphy.nodes`.
"""

from .delta import (EDGE_DERIVED_FROM, EDGE_HAD_INPUT, EDGE_HAD_OUTPUT,
                    EDGE_HAS_GCP_SET, EDGE_HAS_TRANSFORM, MODEL_KIND, MODES,
                    PLACEMENT_COMPONENTS, PRIOR_SENSORS,
                    PROCESS_KIND, PRODUCT_ROLES, SCALE_ORIGINS,
                    PhotogrammetryDelta, ProducedModel, ProducedOutput,
                    PRESENT_STATE, build_photogrammetry_delta, is_metric,
                    is_placed, model_products, placement_origins_of,
                    present_state_epoch, promote_model_to_rm, rm_id_for,
                    scale_origin_of)

from .admission import space_admission, study_system

__all__ = [
    "space_admission", "study_system",
    "build_photogrammetry_delta", "ProducedModel", "ProducedOutput",
    "PhotogrammetryDelta", "MODES", "PROCESS_KIND", "MODEL_KIND",
    "PRODUCT_ROLES", "SCALE_ORIGINS", "PLACEMENT_COMPONENTS", "PRIOR_SENSORS",
    "model_products", "scale_origin_of", "is_metric",
    "placement_origins_of", "is_placed",
    "present_state_epoch", "promote_model_to_rm", "rm_id_for", "PRESENT_STATE",
    "EDGE_HAS_TRANSFORM", "EDGE_HAS_GCP_SET",
    "EDGE_HAD_INPUT", "EDGE_HAD_OUTPUT", "EDGE_DERIVED_FROM",
]
