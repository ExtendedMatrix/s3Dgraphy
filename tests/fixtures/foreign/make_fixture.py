"""The file of an extension nobody has: `python make_fixture.py` writes
`simx.em.json` beside this script. «simx» is invented (MICRO-EXT1)."""
import json
from pathlib import Path

HERE = Path(__file__).parent
IRI = "https://example.org/em-profiles/simx"

DOC = {
    "header": {
        "format": "em.json", "version": "1.1", "schema_version": 3,
        "generator": {"tool": "simx-studio", "version": "0.3.0"},
        "datamodel_versions": {"nodes": "1.6.103", "connections": "1.6.89", "simx": "0.3.0"},
        "ontology_versions": {"SIMX-O": "2.1"},
        "profiles": [{"iri": IRI, "version": "0.3.0", "simx_channel": "beta"}],
        "simx": {"solver": "xpbd", "seed": 7},
        "title": "A study with an extension",
    },
    "graphs": {
        "G1": {
            "graph_id": "G1", "name": "Trench 1",
            "data": {"language": "en", "simx:units": "SI"},
            "simx_runs": [{"id": "run-1", "steps": 240, "note": None}],
            "nodes": [
                {"id": "geo_G1", "node_type": "geo_position", "name": "geo_position",
                 "data": {"epsg": 3844, "shift_x": 0.0, "shift_y": 0.0, "shift_z": 0.0,
                          "rotation": 0.0, "rotation_reference": "grid_north"}},
                {"id": "us1", "node_type": "US", "name": "US1", "description": "A wall",
                 "data": {"simx:mass": 1200.5, "simx:tags": ["a", {"b": None}],
                          "symbolic_load": 3},
                 "simx_pin": {"x": 1}},
                {"id": "us2", "node_type": "US", "name": "US2", "description": "A floor"},
                {"id": "sim1", "node_type": "simx:simulation", "name": "SIM.01",
                 "description": "The collapse",
                 "data": {"gravity": 9.81, "pieces": [1, 2, 3], "shape": "cube",
                          "symbol": "S", "font_size": 9, "name": "inner", "id": "inner",
                          "description": "inner", "node_type": "inner", "attributes": {"k": 1},
                          "CALCUL_START_T": -10, "nothing": None, "empty": ""},
                 "simx_state": {"t": 0.5}},
                {"id": "sim2", "node_type": "simx:simulation"},
                {"id": "old1", "node_type": "pluginX:Simulation", "name": "SIM.02",
                 "data": {"gravita": 9.81, "pezzi": [1, 2, 3]}},
            ],
            "edges": [
                {"id": "e1", "edge_type": "is_after", "source": "us1", "target": "us2",
                 "attributes": {"simx:confidence": 0.9}, "simx_weight": 0.5},
                {"id": "e2", "edge_type": "simx:simulates", "source": "sim1", "target": "us1",
                 "attributes": {"k": 1}, "data": {"k": [1, {"z": None}]}},
                {"id": "e3", "edge_type": "simx:follows", "source": "sim2", "target": "sim1"},
                {"id": "e4", "edge_type": "simx:touches", "source": "us1", "target": "us2"},
                {"id": "e5", "edge_type": "is_after", "source": "sim1", "target": "us2"},
                {"id": "e6", "edge_type": "pluginX:simulates", "source": "old1", "target": "us1"},
            ],
            "links": [
                {"id": "l1", "edge_type": "simx:compares", "source": "us1",
                 "target": {"graph_id": "G2", "node_id": "us9", "simx_at": "t0"},
                 "attributes": {"k": 1}, "simx_score": 0.2},
            ],
            "layout": {"positions": {"us1": {"x": 0, "y": 0}, "sim1": {"x": 9, "y": 9}},
                       "simx_zoom": 2},
        },
        "G2": {
            "graph_id": "G2", "name": "Trench 2",
            "nodes": [
                {"id": "geo_G2", "node_type": "geo_position", "name": "geo_position",
                 "data": {"epsg": 3844, "shift_x": 0.0, "shift_y": 0.0, "shift_z": 0.0,
                          "rotation": 0.0, "rotation_reference": "grid_north"}},
                {"id": "us9", "node_type": "US", "name": "US9"},
            ],
            "edges": [],
        },
        "simx-cache": ["not", "a", "graph"],
    },
    "active_graph_id": "G1",
    "vocabularies": {
        "used": {"simx-materials": {"version": "3", "license": "CC0-1.0",
                                    "terms": {"simx:oak": {"pref": {"en": "oak"}}}}},
        "simx_policy": "strict",
    },
    "presentation": {"simx_camera": {"fov": 50}, "active_colour_scheme": {"G1": "simx:stress"}},
    "simx_results": {"run-1": {"residual": 1e-06}},
}

if __name__ == "__main__":
    (HERE / "simx.em.json").write_text(
        json.dumps(DOC, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
