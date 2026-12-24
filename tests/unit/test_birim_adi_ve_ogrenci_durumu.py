"""Faaliyet birimi adı Türkçe karakterle yazılır/gösterilir; Danışma Öğrencisi hesabı pasife alınınca öğrenci kaydı da pasif olur."""
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from client.gorunum_bicimleri import birim_goster
from server import faaliyet_birimleri_api
from server.ortak_yardimcilar import turkce_buyuk
from server.sunucu import FaaliyetBirimIslemModeli, kullanici_durum_degistir


def test_turkce_buyuk():
    assert turkce_buyuk("kişi") == "KİŞİ"
    assert turkce_buyuk("ılık gün") == "ILIK GÜN"
    assert turkce_buyuk("Saat") == "SAAT"
    assert turkce_buyuk(None) == ""


def test_birim_ekle_kisi_yazilinca_kisi_buyuk_harfle_kaydedilir():
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.fetchone.side_effect = [None, (9,)]
    with patch.object(faaliyet_birimleri_api, "vt_baglan", return_value=conn), \
            patch("server.denetim.denetim_kaydi_olustur"):
        faaliyet_birimleri_api.faaliyet_birimi_ekle(FaaliyetBirimIslemModeli(birim_adi="kişi"), yetkili_id=1)
    eklenen = [c.args for c in cursor.execute.call_args_list if c.args[0].lstrip().upper().startswith("INSERT INTO FAALIYET_BIRIMLERI")]
    assert eklenen and eklenen[0][1] == ("KİŞİ",)


@pytest.mark.parametrize("ham,beklenen", [("KISI", "Kişi"), ("KİŞİ", "Kişi"), ("SAAT", "Saat"), ("GÜN", "Gün"), ("DAKİKA", "Dakika"), ("ÖZEL", "ÖZEL")])
def test_birim_goster_hem_eski_hem_turkce_adlari_okunur_yazar(ham, beklenen):
    assert birim_goster(ham) == beklenen


def test_birim_adlari_migrasyonu_ascii_adlari_turkceye_cevirir():
    from pathlib import Path
    kaynak = (Path(__file__).resolve().parents[2] / "database/migrations/versions/c8d2f4a6b913_birim_adlari_turkce_karakter.py").read_text(encoding="utf-8")
    for eski, yeni in (("KISI", "KİŞİ"), ("GUN", "GÜN"), ("DAKIKA", "DAKİKA")):
        assert f'("{eski}", "{yeni}")' in kaynak
    assert 'revision = "c8d2f4a6b913"' in kaynak and 'down_revision = "b7e3a1c5d842"' in kaynak


def _db(aktif, ogrenci, acik_oturum=False):
    conn = MagicMock()
    cursor = conn.cursor.return_value
    cursor.rowcount = 0
    fetchone = [("MUDUR",), ("DANISMA_OGRENCISI", aktif), ogrenci]
    if ogrenci is not None and ogrenci[1] != (not aktif) and aktif:
        fetchone.append((1,) if acik_oturum else None)          # pasife alınırken açık görev sorgusu
    cursor.fetchone.side_effect = fetchone
    cursor.fetchall.side_effect = [[], [], [], []]
    return conn, cursor


def _calistir(conn):
    with patch("server.sunucu.psycopg2.connect", return_value=conn):
        return kullanici_durum_degistir(kullanici_id=5, veri=None, islem_yapan_id=10)


def _sorgular(cursor):
    return [c.args for c in cursor.execute.call_args_list]


def test_danisma_ogrencisi_pasife_alininca_ogrenci_kaydi_da_pasif_olur():
    conn, cursor = _db(aktif=True, ogrenci=(7, True))
    assert _calistir(conn)["yeni_durum"] is False
    assert any("UPDATE ogrenciler SET aktif_mi" in a[0] and a[1] == (False, 7) for a in _sorgular(cursor))
    conn.commit.assert_called_once()


def test_danisma_ogrencisi_aktif_edilince_ogrenci_kaydi_da_aktif_olur():
    conn, cursor = _db(aktif=False, ogrenci=(7, False))
    assert _calistir(conn)["yeni_durum"] is True
    assert any("UPDATE ogrenciler SET aktif_mi" in a[0] and a[1] == (True, 7) for a in _sorgular(cursor))


def test_acik_gorevi_olan_danisma_ogrencisi_pasife_alinamaz():
    conn, cursor = _db(aktif=True, ogrenci=(7, True), acik_oturum=True)
    with pytest.raises(HTTPException) as hata:
        _calistir(conn)
    assert hata.value.status_code == 409 and "açık görevi" in hata.value.detail
    assert not any("UPDATE kullanicilar" in a[0] for a in _sorgular(cursor))
    conn.commit.assert_not_called()


def test_ogrenci_kaydi_zaten_ayni_durumdaysa_dokunulmaz():
    conn, cursor = _db(aktif=True, ogrenci=(7, False))
    _calistir(conn)
    assert not any("UPDATE ogrenciler" in a[0] for a in _sorgular(cursor))
