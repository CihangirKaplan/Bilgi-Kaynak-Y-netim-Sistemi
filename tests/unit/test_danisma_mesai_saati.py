"""Danışma masası görevi 08:00-18:00 içinde olur; bitirme her saatte serbesttir."""
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from client import danisma_masasi_yonetimi as istemci
from server import danisma_masasi_api as sunucu


def z(gun, saat, dakika=0):
    return datetime(2026, 12, gun, saat, dakika)


@pytest.mark.parametrize("bas, bit, disi", [
    (z(23, 8), z(23, 18), False),
    (z(23, 9, 15), z(23, 12), False),
    (z(23, 7, 59), z(23, 12), True),
    (z(23, 12), z(23, 18, 1), True),
    (z(23, 18, 38), z(23, 23, 38), True),
    (z(22, 17), z(23, 9), True),
])
def test_mesai_siniri_sunucu_ve_istemcide_ayni(bas, bit, disi):
    assert sunucu.danisma_gorevi_mesai_disi_mi(bas, bit) is disi
    assert istemci.gorev_saati_mesai_disi_mi(bas, bit) is disi


def test_mesaj_ve_saatler_sunucu_ile_istemcide_ayni():
    assert istemci.GOREV_MESAI_MESAJI == sunucu.DANISMA_MESAI_MESAJI
    assert (istemci.GOREV_MESAI_BASLANGIC, istemci.GOREV_MESAI_BITIS) == (sunucu.DANISMA_MESAI_BASLANGIC, sunucu.DANISMA_MESAI_BITIS)


@pytest.mark.parametrize("simdi", [z(23, 7, 30), z(23, 18, 0), z(23, 23, 38)])
def test_mesai_disinda_gorev_baslatilamaz(simdi):
    with patch.object(sunucu, "_simdi", return_value=simdi), patch.object(sunucu, "vt_baglan", MagicMock()) as baglan:
        with pytest.raises(HTTPException) as hata:
            sunucu.danisma_oturumu_baslat(kullanici_id=1)
    assert hata.value.status_code == 409 and hata.value.detail == sunucu.DANISMA_MESAI_DISI_BASLATMA_MESAJI
    baglan.assert_not_called()


@pytest.mark.parametrize("simdi, beklenen", [
    (z(23, 10, 30), (z(23, 9, 30), z(23, 10, 30))),
    (z(23, 8, 20), (z(23, 8), z(23, 8, 20))),
    (z(23, 23, 38), (z(23, 17), z(23, 18))),
    (z(23, 7, 0), (z(22, 17), z(22, 18))),
])
def test_yeni_kayit_formu_mesai_icinde_acilir(simdi, beklenen):
    assert istemci.varsayilan_gorev_zamani(simdi) == beklenen
    assert not istemci.gorev_saati_mesai_disi_mi(*beklenen)


def test_mesai_disina_tasan_gorev_listede_uyari_alir():
    assert istemci.gorev_uyarisi({"mesai_disi": True, "uzun_gorev": False}) == istemci.MESAI_DISI_IPUCU
    assert istemci.gorev_uyarisi({"mesai_disi": True, "uzun_gorev": True}) == istemci.UZUN_GOREV_IPUCU
    assert istemci.gorev_uyarisi({"mesai_disi": False, "uzun_gorev": False}) == ""
