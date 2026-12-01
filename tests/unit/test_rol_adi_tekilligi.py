"""Rol adı tekilliği ve atanabilir rollerin hiyerarşiye göre süzülmesi.

Sorunlar (canlı benzeri denemede görüldü): 'Müdür', 'Proje Asistanı', 'Danışma Öğrencisi' adlarıyla sistem rolleriyle aynı görünen yeni rol
açılabiliyordu ('İdari' ve 'idari' de iki ayrı rol oluyordu); Rol Düzenle'de ad boşlukla boşaltılabiliyor ya da başka rolün adı verilebiliyordu;
Müdür'ün rol listesinde atayamayacağı 'Müdür' rolü görünüyordu. Gerçek veritabanı kullanılmaz; bağlantı taklit edilir.
"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

import server.rol_api as rol_api
from server.modeller import RolGorunenAdModeli, RolModeli

ROLLER = [
    (1, "PSIKOLOG", "Psikolog"), (2, "MEMUR", "Memur"), (3, "MUDUR", "Müdür"), (4, "DANISMA_OGRENCISI", "Danışma Öğrencisi"),
    (5, "PROJE_ASISTANI", "Proje Asistanı"), (6, "ADMIN", "Sistem Admin"), (7, "SEKRETER", "Sekreter"), (8, "İDARI", "İdari"),
]


class SahteImlec:
    """roller tablosunu taklit eder; çalıştırılan sorguları kaydeder."""

    def __init__(self, roller=ROLLER, islem_yapan_rol="ADMIN", guncellenen=None):
        self.roller, self.islem_yapan_rol, self.guncellenen = list(roller), islem_yapan_rol, guncellenen
        self.sorgular, self._son = [], ("", None)

    def execute(self, sql, params=None):
        self.sorgular.append((sql, params))
        self._son = (sql, params)

    def fetchone(self):
        sql, params = self._son
        if "INSERT INTO roller" in sql:
            return (99,)
        if "SELECT r.rol_adi FROM kullanicilar" in sql:
            return (self.islem_yapan_rol,) if self.islem_yapan_rol else None
        if "FROM roller WHERE rol_id = %s FOR UPDATE" in sql:
            r = next(r for r in self.roller if r[0] == params[0])
            return (r[1], True, r[2])
        if "SELECT rol_id FROM kullanicilar" in sql:
            return (6,)
        if "COUNT(*)" in sql:
            return (0,)
        return None

    def fetchall(self):
        sql, _ = self._son
        if "aktif_mi = TRUE" in sql:                               # atanabilir roller (ADMIN hariç)
            return [r for r in self.roller if r[1] != "ADMIN"]
        return list(self.roller)

    def close(self):
        pass


def calistir(fonksiyon, *args, imlec=None, **kwargs):
    imlec = imlec or SahteImlec()
    conn = MagicMock()
    conn.cursor.return_value = imlec
    with patch.object(rol_api, "vt_baglan", return_value=conn), patch.object(rol_api, "denetim_kaydi_olustur"):
        sonuc = fonksiyon(*args, **kwargs)
    return sonuc, imlec, conn


# ------------------------------------------------------------------ anahtar
@pytest.mark.parametrize("a,b", [
    ("Müdür", "MUDUR"), ("İdari", "idari"), ("IDARI", "İdari"), ("Proje Asistanı", "PROJE_ASISTANI"),
    ("Danışma Öğrencisi", "DANISMA_OGRENCISI"), ("  Proje   Asistanı ", "proje asistani"), ("Çağrı Ş", "cagri s"),
])
def test_anahtar_harf_ve_bosluk_farkini_yok_sayar(a, b):
    assert rol_api.rol_adi_anahtari(a) == rol_api.rol_adi_anahtari(b)


def test_anahtar_farkli_adlari_ayirir():
    assert rol_api.rol_adi_anahtari("Müdür") != rol_api.rol_adi_anahtari("Müdür Yardımcısı")


def test_istemci_ve_sunucu_ayni_anahtari_uretir():
    from client.rol_izin_diyaloglari import RolDuzenleDialog
    for ad in ("Müdür", "İdari", "IDARI", "Proje_Asistanı", "  Danışma  Öğrencisi", "ĞÜŞİÖÇ ğüşıöç", "Sekreter-2"):
        assert RolDuzenleDialog.rol_adi_anahtari(ad) == rol_api.rol_adi_anahtari(ad), ad


# ------------------------------------------------------------------ rol oluşturma
@pytest.mark.parametrize("ad", ["Müdür", "müdür", "Proje Asistanı", "Danışma Öğrencisi", "idari", "IDARI", "sekreter", "Sistem Admin", "admin"])
def test_ayni_adli_rol_olusturulamaz(ad):
    with pytest.raises(HTTPException) as hata:
        calistir(rol_api.rol_olustur, RolModeli(rol_adi=ad), kullanici_id=1)
    assert hata.value.status_code == 400 and "zaten var" in hata.value.detail


def test_yeni_ad_eklenir_fazla_bosluk_temizlenir_ve_tablo_kilitlenir():
    sonuc, imlec, conn = calistir(rol_api.rol_olustur, RolModeli(rol_adi="  Müdür   Yardımcısı "), kullanici_id=1)
    assert sonuc["gorunen_ad"] == "Müdür Yardımcısı" and sonuc["rol_adi"] == "MÜDÜR YARDIMCISI"
    sql = [s for s, _ in imlec.sorgular]
    kilit = next(i for i, s in enumerate(sql) if s.startswith("LOCK TABLE roller"))
    ekleme = next(i for i, s in enumerate(sql) if "INSERT INTO roller" in s)
    assert kilit < ekleme                                       # aynı anda iki kişi aynı adı ekleyemesin
    conn.commit.assert_called_once()


def test_es_zamanli_cakismada_500_degil_400():
    imlec = SahteImlec()
    asil = imlec.execute

    def calistir_sql(sql, params=None):
        asil(sql, params)
        if "INSERT INTO roller" in sql:
            import psycopg2
            raise psycopg2.errors.UniqueViolation()
    imlec.execute = calistir_sql
    with pytest.raises(HTTPException) as hata:
        calistir(rol_api.rol_olustur, RolModeli(rol_adi="Yeni Rol"), imlec=imlec, kullanici_id=1)
    assert hata.value.status_code == 400


# ------------------------------------------------------------------ rol düzenleme
@pytest.mark.parametrize("ad", ["   ", "\t"])
def test_rol_adi_bosluklarla_bosaltilamaz(ad):
    with pytest.raises(HTTPException) as hata:
        calistir(rol_api.rol_guncelle, 7, RolGorunenAdModeli(gorunen_ad=ad, aktif_mi=True), kullanici_id=1)
    assert hata.value.status_code == 422


@pytest.mark.parametrize("ad", ["Memur", "memur", "MUDUR", "idari"])
def test_baska_rolun_adi_verilemez(ad):
    with pytest.raises(HTTPException) as hata:
        calistir(rol_api.rol_guncelle, 7, RolGorunenAdModeli(gorunen_ad=ad, aktif_mi=True), kullanici_id=1)
    assert hata.value.status_code == 400 and "zaten var" in hata.value.detail


def test_kendi_adinin_harf_degisikligi_ve_pasife_alma_serbest():
    sonuc, imlec, _ = calistir(rol_api.rol_guncelle, 7, RolGorunenAdModeli(gorunen_ad="SEKRETER ", aktif_mi=False), kullanici_id=1)
    assert sonuc["durum"] == "basarili"
    guncelleme = next(p for s, p in imlec.sorgular if s.startswith("UPDATE roller"))
    assert guncelleme == ("SEKRETER", False, 7)


def test_yeni_benzersiz_ad_kaydedilir():
    sonuc, imlec, _ = calistir(rol_api.rol_guncelle, 7, RolGorunenAdModeli(gorunen_ad="Ön  Büro", aktif_mi=True), kullanici_id=1)
    assert next(p for s, p in imlec.sorgular if s.startswith("UPDATE roller"))[0] == "Ön Büro"


# ------------------------------------------------------------------ atanabilir roller
def _atanabilir(rol):
    sonuc, _, _ = calistir(rol_api.olusturma_rolleri, imlec=SahteImlec(islem_yapan_rol=rol), kullanici_id=5)
    return {r["rol_adi"] for r in sonuc}


def test_mudur_kendi_seviyesindeki_ve_ustundeki_rolleri_gormez():
    roller = _atanabilir("MUDUR")
    assert "MUDUR" not in roller and "ADMIN" not in roller
    assert {"PSIKOLOG", "MEMUR", "SEKRETER", "PROJE_ASISTANI", "DANISMA_OGRENCISI"} <= roller


def test_admin_admin_disindaki_tum_aktif_rolleri_gorur():
    assert _atanabilir("ADMIN") == {r[1] for r in ROLLER if r[1] != "ADMIN"}


def test_degistirme_listesi_de_suzulur():
    sonuc, _, _ = calistir(rol_api.degistirme_rolleri, imlec=SahteImlec(islem_yapan_rol="MUDUR"), kullanici_id=5)
    assert "MUDUR" not in {r["rol_adi"] for r in sonuc}


def test_islem_yapan_bilinmiyorsa_liste_suzulmez():
    sonuc, _, _ = calistir(rol_api._atanabilir_rolleri_getir, imlec=SahteImlec(islem_yapan_rol=None))
    assert {r["rol_adi"] for r in sonuc} == {r[1] for r in ROLLER if r[1] != "ADMIN"}


# ------------------------------------------------------------------ istemci: Rol Düzenle penceresi
def test_rol_duzenle_penceresi_harf_farkli_ayni_adi_yakalar():
    from client.rol_izin_diyaloglari import RolDuzenleDialog
    sahte = MagicMock()
    sahte.roller = [{"rol_id": r[0], "rol_adi": r[1], "gorunen_ad": r[2]} for r in ROLLER]
    sahte.rol_adi_anahtari = RolDuzenleDialog.rol_adi_anahtari
    assert RolDuzenleDialog.rol_var_mi(sahte, "memur", 7)
    assert RolDuzenleDialog.rol_var_mi(sahte, "MUDUR", 7)
    assert RolDuzenleDialog.rol_var_mi(sahte, "idari", 7)
    assert not RolDuzenleDialog.rol_var_mi(sahte, "sekreter", 7)             # kendi adı
    assert not RolDuzenleDialog.rol_var_mi(sahte, "Ön Büro", 7)
