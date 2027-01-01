"""MICRO-DM2 — a sample taken from a find (E.D., 15 Dec 2026, 16:55).

Open decision 3 of the DM1 report, answered yes: ``sampled_from`` admits as a
target also a SpecialFindUnit (SF) and a ReusedSpecialFind (RSF) — the
residues in a vessel, the mortar on a reused element — beside the unit and the
cut. Still refused towards the virtual units (USV, VSF and their series): a
sample is taken only from real matter. The RDF projection is the same: an S2
Sample Taking with O3 sampled from towards the find.
"""
from __future__ import annotations

import json
import pathlib

import pytest

from s3dgraphy import sampling as S
from s3dgraphy.graph import Graph
from s3dgraphy.nodes import SampleNode
from s3dgraphy.nodes.stratigraphic_node import (ReusedSpecialFind, SpecialFindUnit,
                                                StratigraphicUnit,
                                                StructuralVirtualStratigraphicUnit,
                                                VirtualSpecialFindUnit)

CFG = pathlib.Path(__file__).resolve().parents[1] / "src" / "s3dgraphy" / "JSON_config"


def _site() -> Graph:
    g = Graph("dm2")
    g.add_node(StratigraphicUnit("US2601", "2601"))
    g.add_node(SpecialFindUnit("SF12", "12"))          # the jar with residues inside
    g.add_node(ReusedSpecialFind("RSF3", "3"))         # the reused column drum, mortar on it
    g.add_node(StructuralVirtualStratigraphicUnit("USV9", "9"))
    g.add_node(VirtualSpecialFindUnit("VSF4", "4"))
    return g


def test_the_datamodel_admits_the_find_and_not_the_hypothesis():
    cd = json.loads((CFG / "s3Dgraphy_connections_datamodel.json").read_text(encoding="utf-8"))
    assert cd["s3Dgraphy_connections_model_version"] == "1.6.104"
    target = cd["edge_types"]["sampled_from"]["allowed_connections"]["target"]
    assert target == ["StratigraphicUnit", "NegativeStratigraphicUnit",
                      "SpecialFindUnit", "ReusedSpecialFind",
                      "ComponentUnit"]   # 1.6.101, MICRO-PYA13: the observed component
    assert not any("Virtual" in t for t in target)
    assert S.SAMPLE_SOURCES == tuple(target)
    # the projection is unchanged
    m = cd["edge_types"]["sampled_from"]["mapping"]
    assert m["extension_mapping"] == "em:sampledFrom"
    assert m["projection"]["from_event_to_source"] == "crmsci:O3_sampled_from"


def test_a_sample_from_an_sf_passes():
    g = _site()
    s = S.add_sample(g, "S050", sampled_from=["SF12"], planned_analysis=["radiocarbon"])
    assert S.sources_of(g, s.node_id) == ["SF12"]
    assert [x.node_id for x in S.samples_from(g, "SF12")] == ["sample_S050"]
    e = next(e for e in g.edges if e.edge_source == s.node_id and e.edge_target == "SF12")
    assert e.edge_type == "sampled_from"


def test_a_sample_from_an_rsf_passes():
    g = _site()
    s = S.add_sample(g, "S051", sampled_from=["RSF3"])
    assert S.sources_of(g, s.node_id) == ["RSF3"]
    # written raw, the datamodel accepts it as well
    g.add_node(SampleNode("SY", "SY"))
    assert g.add_edge("SY__sampled_from__RSF3", "SY", "RSF3", "sampled_from").edge_type == "sampled_from"


def test_a_sample_from_a_find_and_its_unit_together():
    g = _site()
    s = S.add_sample(g, "S052", sampled_from=["SF12", "US2601"])
    assert sorted(S.sources_of(g, s.node_id)) == ["SF12", "US2601"]


@pytest.mark.parametrize("virtual", ["USV9", "VSF4"])
def test_a_sample_from_a_virtual_unit_is_refused(virtual):
    g = _site()
    with pytest.raises(KeyError):
        S.add_sample(g, "S099", sampled_from=[virtual])
    g.add_node(SampleNode("SX", "SX"))
    e = g.add_edge(f"SX__sampled_from__{virtual}", "SX", virtual, "sampled_from")
    assert e.edge_type == "generic_connection"


def test_the_taking_from_a_find_is_the_same_s2(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import CRMSCI, EM, RDFExporter
    g = _site()
    S.add_sample(g, "S050", sampled_from=["SF12"], taken_on="2026-12-15")
    path = tmp_path / "dm2.ttl"
    RDFExporter(str(path), format="turtle").export_single_graph(g)
    rg = rdflib.Graph()
    rg.parse(path, format="turtle")
    node = lambda nid: RDFExporter(str(tmp_path / "x.ttl"))._node_iri("dm2", nid)  # noqa: E731
    sample = node("sample_S050")
    taking = rdflib.URIRef(f"{sample}/taking")
    assert (taking, rdflib.RDF.type, CRMSCI.S2_Sample_Taking) in rg
    assert (taking, CRMSCI.O5_removed, sample) in rg
    assert (taking, CRMSCI.O3_sampled_from, node("SF12")) in rg
    assert (sample, EM.sampledFrom, node("SF12")) in rg
