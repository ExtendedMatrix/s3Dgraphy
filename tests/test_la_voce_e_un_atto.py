"""MICRO — La voce è un atto, il documento è l'eccezione (E.D., 1 dic 2026).

Una registrazione (FLAC, Opus, MP3 nel bucket) è la GARANZIA di un atto: la
voce dietro il valore scritto, sul piano della DTC, agganciata alle operazioni
che ha prodotto. Diventa documento solo per promozione esplicita, quando il
suono stesso è ciò che si cita. Questo MICRO dà a quella frase il vocabolario —
tre voci di em_visual_rules 1.6.49, due glifi — e nessun comportamento:

* ``dtc_kinds.acquisition.audio_recording`` — una cattura, crmdig:D2 come la
  fotografia (una macchina fa un oggetto digitale da ciò che ha davanti);
* ``dtc_kinds.device.microphone`` — l'apparato su cui la cattura è avvenuta;
* ``document_content_natures.audio_object`` — la natura del caso promosso.

Prima di 1.6.49 ognuna di queste costruzioni sollevava «must be one of»: le
prove sotto sono scritte per cadere lì, su HEAD dev152.
"""

import json

import pytest

from s3dgraphy.exporter.emjson_exporter import build_emjson
from s3dgraphy.graph import Graph
from s3dgraphy.importer.emjson_importer import parse_emjson
from s3dgraphy.nodes import DocumentNode, DTCAcquisitionNode, ResourceNode
from s3dgraphy.nodes.dtc_device_node import DTCDeviceNode
from s3dgraphy.tools.datamodel_i18n import dtc_kind_label
from s3dgraphy.tools import glyphs_from_svg as tool
from s3dgraphy.utils.utils import (get_dtc_kind_family, get_dtc_kind_mapping,
                                   get_dtc_kinds, get_document_vocabularies)

CRMDIG = "http://www.cidoc-crm.org/extensions/crmdig/"
D2 = CRMDIG + "D2_Digitization_Process"
D12 = CRMDIG + "D12_Data_Transfer_Event"


# ── 1 · la registrazione è una cattura ─────────────────────────────────────

def test_an_audio_recording_acquisition_is_built_and_validated():
    """Su dev152: ValueError «DTCAcquisitionNode dtc_kind must be one of …»."""
    node = DTCAcquisitionNode("acq:voce", name="crea US 105",
                              dtc_kind="audio_recording")
    assert node.data["dtc_kind"] == "audio_recording"
    assert "audio_recording" in get_dtc_kinds()["acquisition"]
    # è fatta dall'atto, come la fotografia — e quindi la legge anche chi
    # chiede ancora l'asse `input` (alias delle catture)
    assert get_dtc_kind_family("audio_recording") == "capture"
    assert "audio_recording" in get_dtc_kinds()["input"]


def test_the_status_is_written_beside_the_kind_not_only_the_format():
    spec = json.loads(tool.RULES.read_text(encoding="utf-8")
                      )["dtc_kinds"]["acquisition"]["audio_recording"]
    text = spec["description"].lower()
    assert "act" in text and "document" in text, "lo statuto, non il formato"
    # il contenitore è della risorsa: nessuna gerarchia di formati qui
    assert not any(k in spec for k in ("formats", "container", "mime"))


def test_its_rdf_class_is_d2_and_not_d12(tmp_path):
    rdflib = pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import DEFAULT_BASE_URI, RDFExporter

    mapping = get_dtc_kind_mapping("audio_recording")
    assert mapping["cidoc"] == "crmdig:D2_Digitization_Process"

    g = Graph(graph_id="voce")
    g.add_node(DTCAcquisitionNode("a0", name="dettatura US 105",
                                  dtc_kind="audio_recording"))
    g.add_node(ResourceNode("r0", name="2026-12-01T09-14.opus",
                            url="https://bucket.example/r0.opus"))
    g.add_edge("e0", "a0", "r0", "dtc_had_output")
    ttl = RDFExporter(str(tmp_path / "v.ttl"),
                      format="turtle").export_single_graph(g)
    rg = rdflib.Graph()
    rg.parse(ttl, format="turtle")
    s = rdflib.URIRef(f"{DEFAULT_BASE_URI}graph/voce/node/a0")
    types = {str(o) for o in rg.objects(s, rdflib.RDF.type)}
    assert D2 in types, types
    assert D12 not in types, "una registrazione non è un trasferimento"


# ── 2 · il microfono è un apparato ─────────────────────────────────────────

def test_the_microphone_is_an_apparatus():
    assert "microphone" in get_dtc_kinds()["device"]
    node = DTCDeviceNode("dev:mic", name="Zoom H1n", dtc_kind="microphone")
    assert node.data["dtc_kind"] == "microphone"


# ── 3 · la natura sonora, per il caso promosso ─────────────────────────────

def test_a_document_with_audio_nature_is_declared_and_read_back():
    natures = get_document_vocabularies()[1]
    assert natures[:2] == ("2d_object", "3d_object"), "l'ordine di sempre"
    assert "audio_object" in natures

    g = Graph(graph_id="promossa")
    g.add_node(DocumentNode("D27", "D.27", "intervista al custode",
                            content_nature="audio_object"))
    g2, warnings = parse_emjson(json.loads(json.dumps(build_emjson(g))))
    assert warnings == []
    doc = g2.find_node_by_id("D27")
    assert doc.data["content_nature"] == "audio_object"
    assert doc.effective_content_nature() == "audio_object"


def test_the_audio_nature_has_no_glyph():
    """L'asse della natura è metadato, non colore."""
    rules = json.loads(tool.RULES.read_text(encoding="utf-8"))
    assert set(rules["document_content_natures"]["audio_object"]) == {"description"}
    assert not any("audio_object" in k for k in rules["2d_glyphs"])


# ── 4 · i due glifi ────────────────────────────────────────────────────────

@pytest.mark.parametrize("key, source", [
    ("dtc:audio_recording", "src/2D/dtc/20_audio_recording.svg"),
    ("dtc:microphone", "src/2D/dtc/11_device_microphone.svg"),
])
def test_the_two_glyphs_are_in_the_block_with_paths_and_viewbox(key, source):
    rules = json.loads(tool.RULES.read_text(encoding="utf-8"))
    entry = rules["2d_glyphs"][key]
    assert entry["source"] == source
    assert entry["viewBox"] == [0, 0, 87.12, 87.12], "la famiglia 2017"
    assert entry["layers"] and all(l["d"] for l in entry["layers"])
    assert not entry.get("draft"), "approvato, non bozza"
    # generato, non scritto a mano: rigenerarlo dà lo stesso
    assert tool.build(rules)[key] == entry


def test_the_microphone_wears_the_family_outline():
    """Il contorno dell'apparato è identico in tutta la famiglia: cambia solo
    il segno interno."""
    g = json.loads(tool.RULES.read_text(encoding="utf-8"))["2d_glyphs"]
    outline = [l["d"] for l in g["dtc:sensor"]["layers"][:6]]
    assert [l["d"] for l in g["dtc:microphone"]["layers"][:6]] == outline


# ── 5 · le etichette ───────────────────────────────────────────────────────

@pytest.mark.parametrize("kind, en, it", [
    ("audio_recording", "Audio recording", "Registrazione audio"),
    ("microphone", "Microphone", "Microfono"),
])
def test_labels(kind, en, it):
    assert dtc_kind_label(kind, "en") == en
    assert dtc_kind_label(kind, "it") == it


# ── 6 · una stanza di prima non cambia di una virgola ──────────────────────

#: scritta da s3Dgraphy 1.6.0.dev152 (em_visual_rules 1.6.48), prima di oggi
OLD_ROOM = {
    "header": {"format": "em.json", "version": "1.1", "schema_version": 2,
               "generator": {"tool": "s3dgraphy", "version": "1.6.0.dev152"},
               "datamodel_versions": {"nodes": "1.6.57", "connections": "1.6.62",
                                      "qualia": "1.6.21"}},
    "graph": {
        "graph_id": "old",
        "nodes": [
            {"id": "geo_old", "node_type": "geo_position", "name": "geo_position",
             "data": {"shift_x": 0.0, "shift_y": 0.0, "shift_z": 0.0,
                      "rotation": 0.0, "rotation_reference": "grid"}},
            {"id": "acq1", "node_type": "dtc_acquisition", "name": "foto",
             "data": {"dtc_kind": "photo"}},
            {"id": "acq2", "node_type": "dtc_acquisition", "name": "scheda",
             "data": {"dtc_kind": "recording_sheet"}},
            {"id": "acq3", "node_type": "dtc_acquisition", "name": "presa",
             "data": {"dtc_kind": "local_import"}},
            {"id": "dev1", "node_type": "dtc_device", "name": "Nikon",
             "data": {"dtc_kind": "camera"}},
            {"id": "D01", "node_type": "document", "name": "D.01",
             "description": "rilievo", "data": {"content_nature": "2d_object"}},
            {"id": "D02", "node_type": "document", "name": "D.02",
             "description": "modello", "data": {"content_nature": "3d_object"}},
            {"id": "r1", "node_type": "resource", "name": "a.jpg",
             "data": {"url": "https://x/a.jpg", "url_type": "External link",
                      "description": ""}},
        ],
        "edges": [{"id": "e1", "edge_type": "dtc_had_output",
                   "source": "acq1", "target": "r1"}],
    },
}


def test_a_room_written_before_today_does_not_change_by_a_comma():
    g, warnings = parse_emjson(json.loads(json.dumps(OLD_ROOM)))
    assert warnings == []
    again = build_emjson(g)
    assert again["graph"] == OLD_ROOM["graph"], "nessuna migrazione, nessun termine riscritto"


def test_the_kinds_that_were_there_keep_their_class():
    assert get_dtc_kind_mapping("photo")["cidoc"] == "crmdig:D2_Digitization_Process"
    assert get_dtc_kind_mapping("gnss_survey")["cidoc"] == "crmdig:D11_Digital_Measurement_Event"
    assert get_dtc_kind_mapping("field_drawing")["cidoc"] == "crm:E65_Creation"
    assert get_dtc_kind_mapping("download") is None
