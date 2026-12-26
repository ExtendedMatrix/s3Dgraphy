"""MICRO-MIS1 (E.D., 26 Dec 2026) — «le misure sono dell'oggetto, il proxy le combina».

Point 1: the datamodel says it (nodes 1.6.94, connections 1.6.85, qualia
1.6.38, translations 1.45). The other points are below, one section each.
"""
import json
import pathlib

import pytest

CFG = pathlib.Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"


def _json(name):
    return json.loads((CFG / name).read_text(encoding="utf-8"))


def _quale(q, qid):
    for cat in q["qualia_categories"]:
        for sc in (cat.get("subcategories") or {}).values():
            for qq in sc.get("qualia", []):
                if qq.get("id") == qid:
                    return qq
    return None


# ── point 1 · the datamodel ──────────────────────────────────────────────────

def test_versions_moved():
    assert _json("s3Dgraphy_node_datamodel.json")["s3Dgraphy_data_model_version"] == "1.6.94"
    assert _json("s3Dgraphy_connections_datamodel.json")["s3Dgraphy_connections_model_version"] == "1.6.85"
    assert _json("em_qualia_types.json")["metadata"]["version"] == "1.6.38"
    assert _json("datamodel_translations.json")["version"] == "1.45"


def test_computation_parameter_declares_proxy_construction():
    q = _quale(_json("em_qualia_types.json"), "computation_parameter")
    fam = q["families"]
    assert set(fam) == {"interpolation", "burial_map", "proxy_construction"}
    keys = fam["proxy_construction"]["keys"]
    assert set(keys) == {"head_reading", "pivot", "view_side", "offset", "height", "thickness", "depth"}
    assert keys["pivot"]["values"] == ["bottom", "center", "top"]
    assert "proxy_construction" in q["description"]
    # the origins are those it had
    assert q["attributes"]["origin"] == "declared|remembered|calibrated|default"
    # no new quale: the measures are the ones there were
    for m in ("height", "thickness", "depth", "length"):
        assert _quale(_json("em_qualia_types.json"), m) is not None


def test_descriptions_say_what_a_proxy_combiner_combines():
    conn = _json("s3Dgraphy_connections_datamodel.json")["edge_types"]["extracted_from"]
    assert "PropertyNode" in conn["allowed_connections"]["target"]
    assert "proxy_measure_note" in conn and "NO CYCLE" in conn["proxy_measure_note"]
    nodes = _json("s3Dgraphy_node_datamodel.json")
    comb = nodes["paradata_nodes"]["ParadataNode"]["subtypes"]["CombinerNode"]["description"]
    assert "A COMBINER OF A PROXY" in comb
    assert "v1.6.93 (26 Dec 2026, MICRO-RIP5" in nodes["description"]  # cumulative
    tr = _json("datamodel_translations.json")["entries"]["CombinerNode"]["description"]
    assert tr["en"] == comb
    for lang in ("it", "el", "he", "es", "pl", "ro", "fr", "de"):
        assert "proxy_construction" in tr[lang] and "MICRO-MIS1" in tr[lang]
