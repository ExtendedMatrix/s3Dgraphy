"""Two descriptive qualia of the stratigraphic unit, asked for by the DAI record.

iDAI.field's Layer carries `featureForm` (the shape in plan or section) and
`featureBorders` (how sharp the limits are). s3Dgraphy had no quale for either,
so the DAI template left them `none` + blocked on D7/D8. Qualia 1.6.2 adds
`feature_shape` and `boundary_distinctness` (proposed by Cowork for E.D., 28 Sep
2026). What is defended:

* both are registered once, as controlled vocabularies, where they were put
  (spatial / material) — a template's `vocabulary` verdict can name them;
* the mappings claim only what is evident: AAT for the shape, none for the
  boundary (said, not forgotten);
* each carries a rationale and an example, like the qualia shown by the picker;
* the version and the changelog say so;
* TRAD1 knows them in every language, as drafts (never validated by this commit).
"""

import json

import pytest

from s3dgraphy.tools import datamodel_i18n as t

NEW = {"feature_shape": "spatial", "boundary_distinctness": "material"}


@pytest.fixture(scope="module")
def qualia_doc():
    return t._load(t.QUALIA)


def _index(doc):
    out = {}
    for cat in doc["qualia_categories"]:
        for sid, sub in cat["subcategories"].items():
            for q in sub["qualia"]:
                out.setdefault(q["id"], []).append((sid, q))
    return out


@pytest.mark.parametrize("qid,subcategory", NEW.items())
def test_registered_once_where_it_was_put(qualia_doc, qid, subcategory):
    found = _index(qualia_doc).get(qid, [])
    assert [sid for sid, _ in found] == [subcategory]


@pytest.mark.parametrize("qid", NEW)
def test_a_controlled_vocabulary_with_why_and_a_case(qualia_doc, qid):
    (_, q), = _index(qualia_doc)[qid]
    assert q["data_type"] == "controlled_vocabulary"
    assert q["values"] and all(isinstance(v, str) for v in q["values"])
    for key in ("name", "description", "rationale", "example"):
        assert q.get(key), f"{qid} has no {key}"
    assert q["mappings"]["cidoc_crm"] == "E55_Type"


def test_mappings_claim_only_what_is_evident(qualia_doc):
    idx = _index(qualia_doc)
    shape = idx["feature_shape"][0][1]["mappings"]
    border = idx["boundary_distinctness"][0][1]["mappings"]
    assert shape["getty_aat"] == "300056273"       # shape (form attribute)
    assert "getty_aat" not in border                # none evident — and said:
    assert "AAT" in border["mapping_note"]


def test_the_version_and_the_changelog_say_so(qualia_doc):
    meta = qualia_doc["metadata"]
    # 1.6.7 dal 5 ott 2026 (alternative_label, A1), 1.6.8 dal 9 ott 2026
    # (property_names); la voce 1.6.2 resta nella storia
    # 1.6.9 dal 10 ott 2026 (owner_names di nascita e scomparsa)
    # 1.6.11 dal 12 nov 2026 (chi porta un'impronta); 1.6.10 dal 30 ott 2026 (footprint, il sito)
    assert meta["version"] == "1.6.26"  # 1.6.26 MICRO-PT21 (scope unit | act); 1.6.25 dal 8 dic 2026 (MICRO-PT18: le letture come proprietà); 1.6.24 dal 8 dic 2026 (MICRO-PT12: palaeosurface); 1.6.23 dal 7 dic 2026 (MICRO-PT7: footprint sul pattern, il POINT); 1.6.22 dal 4 dic 2026 (MICRO il colore letto umido o asciutto: color.reading_condition); 1.6.21 dal 23 nov 2026 (MICRO-PX1c: proxy_status to_refine, la forma semantica senza documento); 1.6.20 dal 23 nov 2026 (MICRO-LG12: proxy_status, il proxy non ancora disegnato); 1.6.19 dal 22 nov 2026 (MICRO-LG8: obliteration, lo strato che oblitera); 1.6.18 dal 22 nov 2026 (MICRO-LG7: property_names observation); 1.6.17 dal 22 nov 2026 (MICRO-LG6: property_names obliteration sostituisce visibility); 1.6.16 dal 22 nov 2026 (MICRO-LG5: visibility, propagazione e _covering_note); 1.6.15 dal 22 nov 2026 (MICRO-LG4: property_names visibility); 1.6.14 dal 21 nov 2026 (MICRO-LG2: property_names use e phase); 1.6.13 dal 17 nov 2026 (la definizione è la proprietà, alias tolto); 1.6.12 (interpretation, definition alias)
    head = meta["changelog"].split(" v1.6.2:", 1)[1].split(" v1.6.1:")[0]
    assert "feature_shape" in head and "boundary_distinctness" in head
    assert "proposte da Cowork per E.D., 28 set 2026, dalla scheda DAI" in head


@pytest.mark.parametrize("qid", NEW)
def test_every_trad1_language_has_a_draft_label(qid):
    doc = json.loads(t.TRANSLATIONS.read_text(encoding="utf-8"))
    label = doc["qualia"][qid]["label"]
    for lang in t.LANGUAGES[1:]:
        assert label.get(lang), f"{qid} has no {lang} label"
        assert label[f"validated_{lang}"] is False
    assert t.qualia_label(qid, "de")
    assert t.check() == 0
