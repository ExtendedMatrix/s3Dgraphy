"""Three things a partner's deposit showed (MICRO deposito tre punti, E.D. 14 Dec 2026).

1. **An author without an ORCID is not lost.** A name is a legitimate author
   (the datamodel's `AuthorNode` has the ORCID optional): the statement is
   written with the name as its display value and no `data.orcid`, the report
   says «author without ORCID: kept by name», and the tri-state and the
   signature hold as they do for an ORCID. Same rule on the lot
   (`attribute_batch`), because both go through `declare_statements`.
2. **A lot is one act, also by name.** The id a lot name designates is asked of
   the library (`named_acquisition_id`), the same rule `bucket_acquisition`
   uses — so a door can refuse a photo into a lot of plans before it happens.

The server half (the 409 and the correction through `POST /v1/corpus/append`)
is tested in stratigraph-server.
"""

from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from s3dgraphy import api as em                              # noqa: E402
from s3dgraphy.dtc import named_acquisition_id               # noqa: E402
from s3dgraphy.graph import Graph                            # noqa: E402
from s3dgraphy.nodes.resource_node import ResourceNode       # noqa: E402
from s3dgraphy.rights import AUTHOR_WITHOUT_ORCID            # noqa: E402

ATTRIBUTOR = "0000-0002-1825-0097"
CORRECTOR = "0000-0001-5109-3700"
DIGEST = "sha256:" + "cd" * 32


def graph_with_asset() -> Graph:
    g = Graph(graph_id="g")
    g.add_node(ResourceNode("img", name="Foto US 12", checksum=DIGEST,
                            residency="resident"))
    return g


def as_document(g: Graph) -> dict:
    return {"graphs": {"g": {
        "nodes": [{"id": n.node_id, "node_type": n.node_type, "name": n.name,
                   "data": n.data} for n in g.nodes],
        "edges": [{"id": e.edge_id, "source": e.edge_source,
                   "target": e.edge_target, "edge_type": e.edge_type}
                  for e in g.edges]}}}


def authors(g: Graph):
    return [n for n in g.nodes if n.node_type == "author"]


# ── 1 · an author by name ────────────────────────────────────────────────────

def test_a_name_without_orcid_is_kept_signed_and_said():
    g = graph_with_asset()
    report = em.enrich_asset_dtc(g, DIGEST, attributor=ATTRIBUTOR,
                                 author_name="Enzo Cocca", license="CC-BY-4.0",
                                 at="2026-12-14T10:00:00Z")
    assert report["changed"] == {"author": "declared", "license": "declared"}
    assert report["warnings"] == [AUTHOR_WITHOUT_ORCID]

    (author,) = authors(g)
    assert author.name == "Enzo Cocca"
    assert "orcid" not in author.data, "no iD claimed, not even the sentinel"
    assert author.data["attributed_by"] == ATTRIBUTOR
    assert author.data["attributed_at"] == "2026-12-14T10:00:00Z"

    rights = em.asset_rights(as_document(g), DIGEST)
    assert rights["authors"] == [{"name": "Enzo Cocca", "orcid": None}]


def test_with_an_orcid_nothing_changes_and_nothing_is_warned():
    g = graph_with_asset()
    report = em.enrich_asset_dtc(g, DIGEST, attributor=ATTRIBUTOR,
                                 author=CORRECTOR, author_name="Bruno Rossi")
    assert report["warnings"] == []
    (author,) = authors(g)
    assert author.data["orcid"] == CORRECTOR and author.name == "Bruno Rossi"


def test_the_tri_state_holds_by_name():
    g = graph_with_asset()
    em.enrich_asset_dtc(g, DIGEST, attributor=ATTRIBUTOR, author_name="Enzo Cocca")

    # absent = not touched
    report = em.enrich_asset_dtc(g, DIGEST, attributor=CORRECTOR,
                                 license="CC0-1.0")
    assert "author" not in report["changed"]
    assert authors(g)[0].data["attributed_by"] == ATTRIBUTOR

    # a new name = updated, signed by whoever corrects
    report = em.enrich_asset_dtc(g, DIGEST, attributor=CORRECTOR,
                                 author_name="Vincenzo Cocca")
    assert report["changed"] == {"author": "updated"}
    (author,) = authors(g)
    assert author.name == "Vincenzo Cocca"
    assert author.data["attributed_by"] == CORRECTOR

    # the empty string = retracted
    report = em.enrich_asset_dtc(g, DIGEST, attributor=CORRECTOR, author_name="")
    assert report["changed"] == {"author": "removed"}
    assert authors(g) == []
    assert report["warnings"] == []


def test_a_name_only_correction_does_not_keep_somebody_elses_orcid():
    g = graph_with_asset()
    em.enrich_asset_dtc(g, DIGEST, attributor=ATTRIBUTOR, author=CORRECTOR,
                        author_name="Bruno Rossi")
    em.enrich_asset_dtc(g, DIGEST, attributor=ATTRIBUTOR, author_name="Enzo Cocca")
    (author,) = authors(g)
    assert author.name == "Enzo Cocca"
    assert "orcid" not in author.data


def test_the_lot_takes_an_author_by_name_too():
    g = graph_with_asset()
    lot = em.bucket_acquisition(g, [DIGEST], name="Scavo 2026")
    report = em.attribute_batch(g, lot["acquisition_id"], attributor=ATTRIBUTOR,
                                author_name="Enzo Cocca", license="CC-BY-4.0",
                                propagate=True)
    assert report["changed"]["author"] == "declared"
    assert AUTHOR_WITHOUT_ORCID in report["warnings"]
    # one on the lot, one stamped on the member
    assert [a.name for a in authors(g)] == ["Enzo Cocca", "Enzo Cocca"]
    assert all("orcid" not in a.data for a in authors(g))


# ── 2 · a lot by name ────────────────────────────────────────────────────────

def test_the_name_designates_the_id_the_bucket_uses():
    g = graph_with_asset()
    lot = em.bucket_acquisition(g, [DIGEST], name="Scavo 2026",
                                dtc_kind="photo")
    assert lot["acquisition_id"] == named_acquisition_id(g, "Scavo 2026")
    # …and the id is the graph's: another graph, another lot
    assert named_acquisition_id(Graph(graph_id="h"), "Scavo 2026") \
        != lot["acquisition_id"]


def test_after_an_emjson_round_trip_the_author_still_has_no_orcid():
    """The importer runs AuthorNode's constructor, which writes the datamodel's
    `noorcid` back on a statement written without one: the reader must take
    that sentinel for what it means — no identity — not for an iD."""
    from s3dgraphy.exporter.emjson_exporter import build_emjson
    from s3dgraphy.importer.emjson_importer import parse_emjson

    g = graph_with_asset()
    em.enrich_asset_dtc(g, DIGEST, attributor=ATTRIBUTOR, author_name="Enzo Cocca")
    back, _ = parse_emjson({"header": {"format": "em.json", "version": "1.0"},
                            "graph": build_emjson(g)["graph"]})
    rights = em.asset_rights(as_document(back), DIGEST)
    assert rights["authors"] == [{"name": "Enzo Cocca", "orcid": None}]
