"""MICRO-RISORSA-FILE, parte 1 — il nodo, l'arco, il packaging.

Decisione di E.D. del 30 set 2026: il ``ResourceNode`` è l'insieme, il
``ResourceFileNode`` è ogni file, e l'arco ``has_file`` porta il ruolo e il
percorso relativo, perché lo stesso file sta in più risorse con percorsi diversi.
"""

import json
from pathlib import Path

import pytest

from s3dgraphy import api
from s3dgraphy.edges.connections_loader import get_connections_datamodel
from s3dgraphy.graph import Graph
from s3dgraphy.nodes import ResourceFileNode, ResourceNode
from s3dgraphy.resources.resolver import make_blend_locator

CONFIG = Path(__file__).resolve().parent.parent / "src" / "s3dgraphy" / "JSON_config"
SHA = "sha256:" + "a" * 64


def _two_files():
    g = Graph("g")
    g.add_node(ResourceNode("res:podio", name="OB_PODIO_LOD1",
                            url_type="3d_model", packaging="file_set"))
    g.add_node(ResourceFileNode("file:obj", url="OB_PODIO_LOD1.obj",
                                checksum=SHA, size_bytes=10,
                                media_type="model/obj"))
    g.add_node(ResourceFileNode("file:jpg", url="textures/T_OB_PODIO_LOD1.jpg"))
    e = g.add_edge("e1", "res:podio", "file:obj", "has_file")
    e.attributes.update(role="entry_point", path="OB_PODIO_LOD1.obj")
    e = g.add_edge("e2", "res:podio", "file:jpg", "has_file")
    e.attributes.update(role="member", path="textures/T_OB_PODIO_LOD1.jpg")
    return g


def test_il_nodo_file_ha_il_suo_tipo_e_scrive_solo_quel_che_riceve():
    f = ResourceFileNode("f", url="a.obj")
    assert f.node_type == "resource_file"
    assert f.data == {"url": "a.obj"}  # niente checksum né peso inventati
    with pytest.raises(ValueError):
        ResourceFileNode("g", size_bytes=-1)


def test_il_datablock_si_legge_dal_locator_blend_e_non_si_scrive_due_volte():
    f = ResourceFileNode("f", blend_file="RB/TempluMare_2021.blend",
                         datablock="OB_PODIO # LOD1")
    assert f.url == make_blend_locator("RB/TempluMare_2021.blend", "Object",
                                       "OB_PODIO # LOD1")
    assert f.blend_file == "RB/TempluMare_2021.blend"
    assert f.datablock == "OB_PODIO # LOD1"
    assert set(f.data) == {"url"}


def test_i_due_packaging_nuovi_sono_validi_e_un_terzo_inventato_no():
    r = ResourceNode("r")
    for p in ("file_set", "datablock"):
        r.set_packaging(p)
        assert r.packaging() == p
    with pytest.raises(ValueError):
        r.set_packaging("tileset")


def test_un_locator_blend_si_legge_datablock_e_un_3tz_archivio():
    assert ResourceNode("a", url=make_blend_locator("x.blend", "Object", "OB")
                        ).effective_packaging() == "datablock"
    assert ResourceNode("b", url="TempluMare.3tz").effective_packaging() == "archive"


def test_l_arco_va_dalla_risorsa_al_file_e_ha_il_suo_inverso():
    dm = get_connections_datamodel()
    assert dm.get_reverse_name("has_file") == "is_file_of"
    raw = json.loads((CONFIG / "s3Dgraphy_connections_datamodel.json").read_text())
    entry = raw["edge_types"]["has_file"]
    assert entry["allowed_connections"] == {"source": ["ResourceNode"],
                                            "target": ["ResourceFileNode"]}
    assert entry["attributes"]["role"]["values"] == ["entry_point", "member"]
    # un file corretto dichiara il file da cui viene
    dd = raw["edge_types"]["dtc_derived_from"]["allowed_connections"]
    assert "ResourceFileNode" in dd["source"] and "ResourceFileNode" in dd["target"]


def test_ruolo_e_percorso_passano_nel_giro_emjson():
    g2, warnings = api.load_emjson(api.graph_to_emjson(_two_files()))
    attrs = {e.edge_target: e.attributes for e in g2.edges
             if e.edge_type == "has_file"}
    assert attrs["file:obj"] == {"role": "entry_point", "path": "OB_PODIO_LOD1.obj"}
    assert attrs["file:jpg"]["role"] == "member"
    f = g2.find_node_by_id("file:obj")
    assert isinstance(f, ResourceFileNode)
    assert f.data == {"url": "OB_PODIO_LOD1.obj", "checksum": SHA,
                      "size_bytes": 10, "media_type": "model/obj"}
    assert not [w for w in warnings if "resource_file" in w]


def test_in_graphml_i_file_non_passano_ed_e_scritto():
    """MISURATO: GraphML non porta né gli attributi degli archi né i nodi di
    risorsa; il datamodel lo dichiara nella descrizione dell'attributo `path`."""
    gm = api.graph_to_graphml(_two_files())
    assert "file:obj" not in gm and "entry_point" not in gm
    raw = json.loads((CONFIG / "s3Dgraphy_connections_datamodel.json").read_text())
    assert "GraphML" in raw["edge_types"]["has_file"]["attributes"]["path"]["description"]


def test_le_versioni_del_datamodel_sono_salite():
    node = json.loads((CONFIG / "s3Dgraphy_node_datamodel.json").read_text())
    conn = json.loads((CONFIG / "s3Dgraphy_connections_datamodel.json").read_text())
    # 1.6.26 dal 5 ott 2026 (H4, gli usi heriverse e aton), 1.6.35 dal 4 ott
    # (D1/D2), 1.6.36 dal 9 ott (la proprietà come fonte), 1.6.37 la sera
    # stessa (l'istanza è una vista); le voci 1.6.17 e 1.6.30 restano nella
    # storia
    assert node["s3Dgraphy_data_model_version"] == "1.6.115"  #   1.6.82 MICRO-PT77;   1.6.81 MICRO-PT75 (HC3, HC4);   1.6.79 MICRO-PT72;   1.6.78 MICRO-PT65 (the CIDOC entity, origin of a work, E73 once, SP10/S4);   1.6.77 MICRO-DM4 (the sample's symbol); 1.6.76 MICRO-DM2 (sample from a find); 1.6.75 MICRO-DM1 (SampleNode); 1.6.74 MICRO-PT54 (the class of a work by its scale, D1 written once); 1.6.73 MICRO-PT50 (GraphNode.language declared, the dataset subtype); 1.6.72 MICRO-PT46 (publication, the literature); 1.6.71 MICRO-PT45 (CommunityNode, E74);1.6.70 MICRO-PT42 (HC10, HC12: la corona); 1.6.69 MICRO-PT21 (la carota nella forma di E.D.);   1.6.68 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà, la posizione ricavata);1.6.67 dal 8 dic 2026 (MICRO-PT16: i punti quota dall'import mappato, spot_height allargato); 1.6.66 dal 8 dic 2026 (MICRO-PT14: l'epoca a cui si riferisce l'estrattore, ExtractorNode data.refers_to); 1.6.65 dal 8 dic 2026 (MICRO-PT13: le origini dei parametri, la carta degli interri, la campagna di carotaggio); 1.6.64 dal 8 dic 2026 (MICRO-PT12: la regione del punto quota, spot_height, collar_elevation, interpolation); 1.6.63 dal 7 dic 2026 (MICRO-PT10: la scala insediamento); 1.6.62 dal 7 dic 2026 (MICRO-PT6: la scala regione); 1.6.61 dal 6 dic 2026 (MICRO-PT3: varietà e variante nel ruolo del pattern); 1.6.60 dal 5 dic 2026 (MICRO-PT2: il ruolo del pattern, FunctionalUnitNodeGroup data.pattern_role); 1.6.59 dal 4 dic 2026 (MICRO-RS1: l'RM senza indirizzo proprio, ResourceNode data.master_confirmed); 1.6.58 dal 4 dic 2026 (MICRO il colore letto umido o asciutto: PropertyNode data.reading_condition); 1.6.57 dal 27 nov 2026 (MICRO pyArchInit seguito: source_code per ogni unità); 1.6.56 dal 23 nov 2026 (MICRO-LG12: PropertyNode data.placeholder, ExtractorNode data.source_strength / source_model); 1.6.55 dal 23 nov 2026 (MICRO-LG11: le unità senza numero); 1.6.54 dal 22 nov 2026 (MICRO-LG6: l'inizio dubbio dell'obliterazione); 1.6.53 dal 22 nov 2026 (MICRO-LG4: la visibilità nel tempo); 1.6.52 dal 21 nov 2026 (MICRO-LG2: l'unità funzionale nel tempo, la scala, le proprietà datate); 1.6.51 dal 18 nov 2026 (i combinatori dichiarati: data.combiner, il valore calcolato); 1.6.50 dal 18 nov 2026 (la superficie, la quota del punto, l'estrattore per punto canonico); 1.6.49 dal 18 nov 2026 (il termine di un campo controllato, PropertyNode.properties.concept allargato); 1.6.48 dal 17 nov 2026 (la definizione è la proprietà, acquired / valid_until); 1.6.47 dal 17 nov 2026 (atti di documentazione, stato del record, segno della scheda); 1.6.46 dal 14 nov 2026 (i membri impliciti, il ruolo, il catalogo); 1.6.45 dal 14 nov 2026 (il tempo dell'atto di estrattori e combiner); 1.6.44 dal 13 nov 2026 (il criterio di RM, RMDoc, RMSF); 1.6.43 dal 12 nov 2026 (il livello dei luoghi di scavo, le impronte); 1.6.42 dal 6 nov 2026 (i due tipi di master); 1.6.41 dal 6 nov 2026 (le unità del Landscape Graph); 1.6.40 dal 6 nov 2026 (i formati GIS di base, la superficie del paesaggio); 1.6.39 dal 30 ott 2026 (il sito, il layer GIS); 1.6.38 dal 25 ott 2026 (il frame di un file); 1.6.37 dal 24 ott 2026 (orizzonti); 1.6.36 dal 23 ott 2026 (la fine dell'unità tipizzata)
    assert "v1.6.17 (MICRO la risorsa e i suoi file" in node["description"]
    assert conn["s3Dgraphy_connections_model_version"] == "1.6.104"  #   1.6.74 MICRO-PT56 (includes_study from a StudyNode: the sub-study);  1.6.71 MICRO-DM1 (sampled_from);1.6.70 MICRO-PT46 (is_referred_to_by, HP25 to a document); 1.6.69 MICRO-PT45 (had_target, identified_with);1.6.68 MICRO-PT43 (HP1 admits the work); 1.6.67 MICRO-PT42 (archi HDT-O: values, initiated, terminated, regards_as_origin, studied_specifically);   1.6.66 dal 11 dic 2026 (MICRO-PT40: la frase di is_in_functional_unit); 1.6.65 dal 8 dic 2026 (MICRO-PT13: le origini dei parametri, la carta degli interri, la campagna di carotaggio); 1.6.64 dal 7 dic 2026 (MICRO-PT8: il confronto fra pattern, la fonte in RDF); 1.6.63 dal 7 dic 2026 (MICRO-PT6: la fonte di un legame dichiarato fra pattern); 1.6.62 dal 27 nov 2026 (MICRO-RUOLI-PERSONE: il ruolo di una persona in un atto); 1.6.61 dal 23 nov 2026 (MICRO-LG11: la USN membro di un'unità funzionale); 1.6.60 dal 22 nov 2026 (MICRO-LG7: la frase di is_after); 1.6.59 dal 22 nov 2026 (MICRO-LG5: has_property da attività e time branch); 1.6.58 dal 22 nov 2026 (MICRO-LG3b: abuts = posteriorità); 1.6.57 dal 22 nov 2026 (MICRO-LG3: il tratteggio fra US dice lo spostamento); 1.6.56 dal 21 nov 2026 (MICRO-LG2: l'unità funzionale nelle connessioni, is_observed_in); 1.6.55 dal 14 nov 2026 (has_sub_resource, insiemi dentro insiemi); 1.6.54 dal 13 nov 2026 (is_on_resource su un file di un insieme); 1.6.53 dal 6 nov 2026 (is_in_district, le unità del paesaggio nella sequenza); 1.6.52 dal 6 nov 2026 (la superficie del paesaggio ha i suoi layer e il suo sito); 1.6.51 dal 28 ott 2026 (proprietà → documento in sola lettura); 1.6.50 dal 30 ott 2026 (il sito porta impronta e layer); 1.6.49 dal 25 ott 2026 (il verso di has_sub_epoch in RDF); 1.6.48 dal 24 ott 2026 (contemporaneità); 1.6.47 dal 24 ott 2026 (orizzonti); 1.6.46 dal 23 ott 2026 (le istanze nelle epoche)
    assert "v1.6.30 (LA RISORSA E I SUOI FILE" in conn["description"]
    entry = node["reference_nodes"]["ResourceFileNode"]
    assert entry["mapping"]["cidoc"] == "crmdig:D1_Digital_Object"
    rules = json.loads((CONFIG / "em_visual_rules.json").read_text())
    assert "FILE" in rules["node_styles"]


def test_il_file_torna_da_rdf_come_file_e_non_come_risorsa(tmp_path):
    """Un'uscita DTC è già `crmdig:D1`: il file ha l'URI suo, `em:ResourceFile`,
    altrimenti in RDF i due si confonderebbero."""
    pytest.importorskip("rdflib")
    from s3dgraphy.exporter.rdf_exporter import RDFExporter
    from s3dgraphy.importer.rdf_importer import RDFImporter
    out = tmp_path / "g.ttl"
    ttl = RDFExporter(str(out), format="turtle").export_single_graph(_two_files())
    back = RDFImporter().parse(ttl)[0]
    assert isinstance(back.find_node_by_id("file:obj"), ResourceFileNode)
    assert isinstance(back.find_node_by_id("res:podio"), ResourceNode)
    assert back.find_node_by_id("file:obj").data.get("checksum") == SHA
    assert any(e.edge_type == "has_file" for e in back.edges)


def test_il_file_ha_il_suo_glifo_dove_lo_legge_emstudio():
    """MICRO-REVISIONE (20 ott 2026): il glifo di FILE è un file dichiarato da
    `node_styles.FILE.2d_file_vect`, come quello di LINK, e sta in cima a
    `src/2D/` col nome del node_type (dove icons.ts e sync-datamodels.sh lo
    trovano). Non è un glifo DTC e non entra in `2d_glyphs`."""
    rules = json.loads((CONFIG / "em_visual_rules.json").read_text())
    vect = rules["node_styles"]["FILE"]["2d_file_vect"]
    assert vect == "src/2D/resource_file.svg"
    assert (CONFIG / vect).is_file()
    assert "BOZZA" not in (CONFIG / vect).read_text()
    assert "resource_file" not in rules["2d_glyphs"]
