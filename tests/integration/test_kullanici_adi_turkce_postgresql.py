"""Kullanıcı adında Türkçe harf: gerçek PostgreSQL ile çakışma, giriş, parola talebi ve öneri (dil ayarından bağımsız 'iskelet' karşılaştırması)."""
import unicodedata
from contextlib import closing
from uuid import uuid4

import psycopg2
import pytest
from fastapi import HTTPException

from server.guvenlik import parola_hashle
from server.kullanici_adi_kurali import iskelet_sql, kullanici_iskeleti
from server.kullanici_api import musait_kullanici_adi
from server.modeller import GirisModeli, KullaniciOlusturModeli
from server.sunucu import VT_AYARLARI, giris_yap, kullanici_olustur

TEST_DB = "crkys_alembic_test"
PAROLA = "Zx9!kQp7wLm"


def _baglan():
    return closing(psycopg2.connect(**VT_AYARLARI))


@pytest.fixture
def ortam(monkeypatch):
    assert VT_AYARLARI["dbname"] == TEST_DB
    etiket = uuid4().hex[:8]
    from server import rol_hiyerarsisi
    monkeypatch.setitem(rol_hiyerarsisi.ROL_SEVIYELERI, f"QA TR {etiket}".upper(), rol_hiyerarsisi.ROL_SEVIYELERI["MUDUR"])
    adlar = []
    with _baglan() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT rol_id FROM roller WHERE rol_adi = 'MEMUR';")
            memur_rol = cur.fetchone()[0]
            cur.execute("SELECT izin_adi, izin_id FROM izinler WHERE izin_adi = ANY(%s);", (["KULLANICI_OLUSTUR", "ROL_ATAMA_DEGISTIRME", "PERSONEL_TANIMLA"],))
            izinler = dict(cur.fetchall())
            cur.execute("INSERT INTO roller (rol_adi) VALUES (%s) RETURNING rol_id;", (f"QA_TR_{etiket}",))
            yapan_rol = cur.fetchone()[0]
            for izin_id in izinler.values():
                cur.execute("INSERT INTO rol_izinleri (rol_id, izin_id, izin_var) VALUES (%s, %s, 1);", (yapan_rol, izin_id))
            yapan_adi = f"qa_tr_{etiket}_yapan"
            cur.execute("INSERT INTO kullanicilar (kullanici_adi, parola_hash, rol_id) VALUES (%s, %s, %s) RETURNING kullanici_id;",
                        (yapan_adi, "qa-gecici-hash", yapan_rol))
            yapan_id = cur.fetchone()[0]
            cur.execute("INSERT INTO personel (kullanici_id, personel_kodu) VALUES (%s, %s);", (yapan_id, f"QATR-{etiket}"))
        conn.commit()
    adlar.append(yapan_adi)
    try:
        yield {"etiket": etiket, "yapan_id": yapan_id, "memur_rol": memur_rol, "adlar": adlar}
    finally:
        with _baglan() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM denetim_kayitlari WHERE kullanici_id = %s OR hedef_kayit_id IN "
                            "(SELECT kullanici_id FROM kullanicilar WHERE kullanici_adi = ANY(%s));", (yapan_id, adlar))
                cur.execute("DELETE FROM personel WHERE kullanici_id IN (SELECT kullanici_id FROM kullanicilar WHERE kullanici_adi = ANY(%s));", (adlar,))
                cur.execute("DELETE FROM kullanicilar WHERE kullanici_adi = ANY(%s);", (adlar,))
                cur.execute("DELETE FROM rol_izinleri WHERE rol_id = %s;", (yapan_rol,))
                cur.execute("DELETE FROM roller WHERE rol_id = %s;", (yapan_rol,))
            conn.commit()


def _olustur(ortam, ad):
    sonuc = kullanici_olustur(KullaniciOlusturModeli(kullanici_adi=ad, rol_id=ortam["memur_rol"]), kullanici_id=ortam["yapan_id"])
    ortam["adlar"].append(unicodedata.normalize("NFC", ad.strip()))
    return sonuc


def _parola_ata(ad):
    with _baglan() as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE kullanicilar SET parola_hash = %s, ilk_giris_mi = FALSE, gecici_parola_bitis = NULL WHERE kullanici_adi = %s;",
                        (parola_hashle(PAROLA), ad))
        conn.commit()


def test_sql_iskeleti_python_ile_birebir_ayni():
    ornekler = ["admin", "ADMIN", "admın", "ADMİN", "Işık", "IŞIK", "ışık", "İSTANBUL", "ÇağlaŞÜ", "sec_psikolog_yardımcısı", "Ömer.Üstün", "Iİıi"]
    with _baglan() as conn, conn.cursor() as cur:
        for ad in ornekler:
            cur.execute(f"SELECT {iskelet_sql('%s')}", (ad,))
            assert cur.fetchone()[0] == kullanici_iskeleti(ad), ad


def test_turkce_adli_kullanici_olusur_ve_benzer_adlar_cakisir(ortam):
    ad = f"yardımcı_{ortam['etiket']}"
    assert _olustur(ortam, ad)["kullanici_id"]
    for benzer in (ad.upper(), ad.replace("ı", "i"), ad.replace("ı", "i").upper(), ad.replace("ı", "I")):
        with pytest.raises(HTTPException) as hata:
            _olustur(ortam, benzer)
        assert hata.value.status_code == 409, benzer
    # Türkçe harflerle yazılmış farklı bir ad ise ayrı hesap olabilir
    assert _olustur(ortam, f"yardımcılık_{ortam['etiket']}")["kullanici_id"]


def test_giris_turkce_ad_ingilizce_karsiligi_buyuk_harf_ve_nfd_ile_calisir(ortam):
    ad = f"şükrü.ağaç_{ortam['etiket']}"
    _olustur(ortam, ad)
    _parola_ata(ad)
    nfd = unicodedata.normalize("NFD", ad)
    assert nfd != ad                                                    # gerçekten iki parçalı yazım
    for yazim in (ad, ad.upper(), ad.replace("ş", "s").replace("ü", "u").replace("ğ", "g").replace("ç", "c").replace("ı", "i"), nfd):
        cevap = giris_yap(GirisModeli(kullanici_adi=yazim, parola=PAROLA))
        assert cevap["access_token"], yazim
    with pytest.raises(HTTPException) as hata:
        giris_yap(GirisModeli(kullanici_adi=ad, parola="Yanlis!Parola99"))
    assert hata.value.status_code == 401


def test_musait_kullanici_adi_iskelet_uzerinden_dolulugu_bakar(ortam):
    taban = f"yardımcı{ortam['etiket']}"
    _olustur(ortam, taban)
    onerilen = musait_kullanici_adi(temel=taban.replace("ı", "i").upper())["kullanici_adi"]
    assert onerilen == taban.replace("ı", "i").upper().replace("I", "ı") + "2" or onerilen.endswith("2")
    assert kullanici_iskeleti(onerilen) != kullanici_iskeleti(taban)    # dolu adın iskeletiyle çakışmayan bir ad önerilir


def test_bosluklu_ad_olusur_giris_yapar_ve_alt_cizgili_adla_cakismaz(ortam):
    """'Fatma BAYRAM' tek boşlukla açılır; büyük/küçük ve Türkçe harf farkıyla çakışır, 'Fatma_BAYRAM' ise ayrı hesaptır."""
    e = ortam["etiket"]
    ad = f"Fatma BAYRAM {e}"
    assert _olustur(ortam, ad)["kullanici_id"]
    _parola_ata(ad)
    for benzer in (ad.upper(), ad.lower(), f"fatma bayram {e}".upper()):
        with pytest.raises(HTTPException) as hata:
            _olustur(ortam, benzer)
        assert hata.value.status_code == 409, benzer
    assert _olustur(ortam, f"Fatma_BAYRAM_{e}")["kullanici_id"]         # alt çizgili ad ayrı hesap
    assert _olustur(ortam, f"FatmaBAYRAM {e}")["kullanici_id"]           # boşluksuz yazım da ayrı hesap
    for yazim in (ad, ad.upper(), f" {ad} "):
        assert giris_yap(GirisModeli(kullanici_adi=yazim, parola=PAROLA))["access_token"], yazim
    with pytest.raises(HTTPException) as hata:
        giris_yap(GirisModeli(kullanici_adi=f"Fatma  BAYRAM {e}", parola=PAROLA))            # içeride çift boşluk: ad bulunamaz
    assert hata.value.status_code in (401, 422)
