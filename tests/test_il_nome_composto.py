"""Il nome composto e la chiave di un'unità, in casa.

Fino al 30 novembre 2026 queste tre regole vivevano due volte, in
StratiGraph Server (`app/numbers.py`) e in StratiField (`app/tools.py`), e due
copie divergono: era la terza volta che qualcuno le riallineava a mano. In
pyArchInit la chiave di un'unità è sito + area + numero, quindi la regola è
dell'ordinatore e non del bisogno di uno strumento.

Le prove sono i casi già misurati dai due consumatori, perché una funzione che
cambia casa deve rispondere come rispondeva: un consumatore che la monta non
deve accorgersene.
"""

from __future__ import annotations

import pytest

import s3dgraphy
from s3dgraphy.importer.unit_numbers import (
    area_of_unit, name_number, unit_key)


# ── il nome composto ────────────────────────────────────────────────────────

@pytest.mark.parametrize("name,atteso", [
    ("1.US2", ("US", "2", "1")),
    ("1.1.USM12", ("USM", "12", "1.1")),
    ("1.SF300", ("SF", "300", "1")),
])
def test_il_nome_dell_importer_si_legge_in_tre_pezzi(name, atteso):
    assert name_number(name) == atteso


@pytest.mark.parametrize("name", ["US2", "", None, "1.", "1.DOC3", "1.pippo"])
def test_quello_che_non_e_un_nome_dell_importer_NON_si_indovina(name):
    """Un nome senza prefisso non è dell'importer; un codice che non è
    un'unità (DOC) non diventa un'unità; e niente si inventa."""
    assert name_number(name) == ("", "", "")


# ── l'area ──────────────────────────────────────────────────────────────────

def _luogo(nid, nome, livello):
    return {"id": nid, "name": nome, "node_type": "group",
            "data": {"level": livello}}


def test_l_area_e_il_luogo_dichiarato_quando_c_e():
    unita = {"id": "u1", "name": "1.1.US1"}
    nodi = {"u1": unita, "a9": _luogo("a9", "Saggio B", "area")}
    archi = [{"edge_type": "is_in_location", "source": "u1", "target": "a9"}]
    assert area_of_unit(unita, nodi, archi) == "Saggio B"


def test_senza_luogo_dichiarato_l_area_e_il_primo_pezzo_del_prefisso():
    unita = {"id": "u1", "name": "1.1.US1"}
    assert area_of_unit(unita, {"u1": unita}, []) == "1"


def test_un_luogo_che_NON_e_un_area_non_conta():
    """Un settore o un sito non sono l'area: il livello si legge, non si
    presume dal fatto che un arco esista."""
    unita = {"id": "u1", "name": "US1"}
    nodi = {"u1": unita, "s3": _luogo("s3", "Settore 3", "sector")}
    archi = [{"edge_type": "is_in_location", "source": "u1", "target": "s3"}]
    assert area_of_unit(unita, nodi, archi) == ""


def test_un_unita_che_non_dice_dove_sta_da_area_vuota():
    unita = {"id": "u1", "name": "US1"}
    assert area_of_unit(unita, {"u1": unita}, []) == ""


# ── la chiave ───────────────────────────────────────────────────────────────

def test_due_unita_con_la_stessa_chiave_sono_in_conflitto():
    assert unit_key({"name": "1.US2"}, "1") == unit_key({"name": "US2"}, "1")


def test_la_stessa_US_in_due_aree_NON_e_in_conflitto():
    assert unit_key({"name": "1.US2"}, "1") != unit_key({"name": "2.US2"}, "2")


def test_un_unita_senza_numero_non_ha_chiave():
    """E non se ne inventa una: una chiave finta farebbe sembrare la stessa
    cosa due unità diverse."""
    assert unit_key({"name": "muro nord"}, "1") == ("", "", "")


# ── la porta ────────────────────────────────────────────────────────────────

def test_si_importano_dalla_libreria_senza_frugare_nell_importer():
    """Il motivo per cui sono tornate a casa: chi le usa è un lettore, non un
    importatore, e non deve conoscere la cartella in cui stanno."""
    for nome in ("number_of_name", "name_number", "area_of_unit", "unit_key"):
        assert hasattr(s3dgraphy, nome), nome
        assert nome in s3dgraphy.__all__, nome
