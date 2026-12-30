"""Rapor görüntüleme izinleri: raporlar operasyon izinlerinden ayrıldı; randevu raporu kapsamı rol adına değil izne bağlı.

Sorun: Randevu Raporu "Takvim Görüntüle" izniyle (herkeste var) açılıyordu; Danışma Öğrencisi ve Proje Asistanı tüm psikologların ayrıntılı randevu raporunu
(danışan kodu, yaş grubu, terapi türü, iptal nedeni) görüp Excel'e aktarabiliyordu. Kapsam rol adına bağlıydı: yeni açılan bir rol takvim izniyle her şeyi görürdü.
"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import client.izin_bagimliliklari as ib
import client.main_window as mw
import server.cihaz_raporlari_api as cihaz_raporlari_api
import server.puan_raporu_api as puan_raporu_api
import server.randevu_oda_raporlari_api as rr
import server.yonetim_raporlari_api as yonetim_raporlari_api

KOK = Path(__file__).resolve().parents[2]
MIGRASYON = KOK / "database" / "migrations" / "versions" / "a4c8e2f61d93_rapor_izinleri.py"
TUMU, KENDI = "RANDEVU_RAPORU_TUMU", "RANDEVU_RAPORU_KENDI"


# ------------------------------------------------------------------ sunucu: hangi rapor hangi izinle açılır
def _izinler(uclar):
    return {u[0]: u[-1] for u in uclar}


def test_rapor_uclari_rapor_izinleriyle_korunur():
    assert _izinler(rr.UCLAR)["/api/randevu-raporu"] == (TUMU, KENDI)
    assert _izinler(rr.UCLAR)["/api/randevu-raporu/secenekler"] == (TUMU, KENDI)
    assert _izinler(rr.UCLAR)["/api/oda-kullanimi"] == "ODA_DURUMU_GORUNTULE"                 # takvim/oda ekranı değişmedi
    assert _izinler(puan_raporu_api.UCLAR)["/api/puan-raporu"] == "OGRENCI_FAALIYET_RAPORLARI"
    yonetim = _izinler(yonetim_raporlari_api.UCLAR)
    assert yonetim["/api/ogrenci-raporu"] == yonetim["/api/faaliyet-raporu"] == "OGRENCI_FAALIYET_RAPORLARI"
    assert yonetim["/api/cihaz-rezervasyon-raporu"] == yonetim["/api/bakim-plani-raporu"] == "CIHAZ_RAPORLARI_GORUNTULE"
    assert cihaz_raporlari_api.IZIN_ADI == "CIHAZ_RAPORLARI_GORUNTULE"


def test_hicbir_rapor_ucu_takvim_ya_da_duzenleme_izniyle_acilmaz():
    raporlar = {**_izinler(rr.UCLAR), **_izinler(puan_raporu_api.UCLAR), **_izinler(yonetim_raporlari_api.UCLAR)}
    for yol, izin in raporlar.items():
        if "rapor" in yol:
            izinler = izin if isinstance(izin, tuple) else (izin,)
            assert not {"TAKVIM_GORUNTULE", "FAALIYET_KAYITLARI_DUZENLE", "CIHAZ_ENVANTER_YONET"} & set(izinler), yol


def test_randevu_raporu_cift_izinli_uc_izin_kontrol_biri_ile_baglanir():
    istenen = []
    rr.router_olustur(lambda ad: (istenen.append(ad), lambda: 1)[1], lambda *adlar: (istenen.append(adlar), lambda: 1)[1])
    assert istenen.count((TUMU, KENDI)) == 2
    with pytest.raises(ValueError):
        rr.router_olustur(lambda ad: (lambda: 1))                                                 # çift izinli uç tek izinle kurulamaz


# ------------------------------------------------------------------ sunucu: kapsam izne bağlı
def _rapor(tumu_izni, rol_adi="PSIKOLOG"):
    conn = MagicMock()
    c = conn.cursor.return_value
    c.fetchone.side_effect = [(1 if tumu_izni else 0,), (0,)]
    c.fetchall.return_value = []
    with patch.object(rr, "vt_baglan", return_value=conn):
        rr.randevu_raporu(kullanici_id=42, psikolog_id=7)
    izin_sorgusu = c.execute.call_args_list[0]
    assert "i.izin_adi = %s" in izin_sorgusu.args[0] and izin_sorgusu.args[1] == (42, TUMU)
    return [x for x in c.execute.call_args_list if "FROM randevular r" in x.args[0]][0]


def test_tumu_izni_olmayan_yalniz_kendi_randevularini_raporlar_rol_adi_ne_olursa_olsun():
    sql, params = _rapor(tumu_izni=False).args
    assert "p.kullanici_id = %s" in sql and 42 in params and 7 not in params                 # psikolog süzgeci yok sayılır


def test_tumu_izni_olan_herkesi_ve_secilen_psikologu_raporlar():
    sql, params = _rapor(tumu_izni=True).args
    assert "p.kullanici_id = %s" not in sql and "r.psikolog_id = %s" in sql and 7 in params


def test_kapsam_rol_adiyla_degil_izinle_belirlenir():
    kaynak = (KOK / "server" / "randevu_oda_raporlari_api.py").read_text(encoding="utf-8")
    rapor = kaynak.split("def randevu_raporu(")[1].split("\ndef ")[0]
    secenek = kaynak.split("def randevu_raporu_secenekleri(")[1].split("\ndef ")[0]
    for govde in (rapor, secenek):
        assert "psikolog_rolu_mu" not in govde and "_tum_randevulari_raporlar(cursor, kullanici_id)" in govde


# ------------------------------------------------------------------ migration
def test_migrasyon_zinciri_varsayilanlar_ve_geri_alma():
    kaynak = MIGRASYON.read_text(encoding="utf-8")
    assert 'revision = "a4c8e2f61d93"' in kaynak and 'down_revision = "f6c2d8a4b715"' in kaynak
    assert "i.izin_adi = 'RANDEVU_RAPORU_KENDI' AND UPPER(r.rol_adi) = 'PSIKOLOG'" in kaynak
    assert "i.izin_adi = 'RANDEVU_RAPORU_TUMU' AND UPPER(r.rol_adi) IN ('MEMUR', 'MUDUR')" in kaynak
    assert "DANISMA" not in kaynak.split("def upgrade")[1].split("def downgrade")[0]        # Danışma Öğrencisi'ne rapor verilmez
    assert "y.izin_adi = 'FAALIYET_KAYITLARI_DUZENLE'" in kaynak and "y.izin_adi = 'CIHAZ_ENVANTER_YONET'" in kaynak   # bugünkü erişim korunur
    assert "WHEN UPPER(r.rol_adi) = 'ADMIN' THEN 1" in kaynak and "ELSE 0" in kaynak                                 # özel roller kapalı başlar
    geri = kaynak.split("def downgrade")[1]
    assert "DELETE FROM rol_izinleri" in geri and "DELETE FROM izinler" in geri


def test_zincirde_tek_head_vardir():
    import importlib.util
    spec = importlib.util.spec_from_file_location("tek_head", KOK / "scripts" / "alembic_tek_head_kontrol.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    kod, mesaj = modul.kontrol_et()
    assert kod == 0, mesaj


# ------------------------------------------------------------------ istemci: menü
def _sayfa(ad):
    return next(oge for _, ogeler in mw.MENU for oge in ogeler if oge["ad"] == ad)


def test_menu_raporlari_rapor_izinleriyle_acar():
    assert _sayfa("Randevu Raporları")["izin"] == "Randevu raporlarını görüntüleme"
    sayfa = _sayfa("Öğrenci & Faaliyet Raporları")                      # Öğrenci, Faaliyet, Puan ve Danışma Masası raporları sekme
    assert sayfa["izin"] == "Öğrenci ve faaliyet raporlarını görüntüleme"
    assert set(sayfa["izin_herhangi"]) == {"Öğrenci ve faaliyet raporlarını görüntüleme", "Danışma masası raporlarını görüntüleme"}
    assert mw.IZIN_KODLARI["Cihaz raporlarını görüntüleme"] == ("CIHAZ_RAPORLARI_GORUNTULE",)
    assert "ek_izin" not in _sayfa("Cihaz Raporları")                     # Cihaz uygunluğu iznine bağlı değil


@pytest.mark.parametrize("kodlar, gorur", [
    ({"TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE"}, False),                 # takvim izni artık rapor açmaz
    ({KENDI}, True), ({TUMU}, True), ({KENDI, TUMU}, True), (set(), False),
])
def test_ozel_rolde_randevu_raporu_sayfasi_iki_izinden_biriyle_acilir(kodlar, gorur):
    mw.yetkileri_ayarla("rol_ozel", kodlar)
    try:
        assert mw.izin_var("rol_ozel", "Randevu raporlarını görüntüleme") is gorur
    finally:
        mw.yetkileri_temizle("rol_ozel")


def test_yalniz_kendi_izni_olan_ekranda_psikolog_suzgeci_gizlenir():
    kaynak = (KOK / "client" / "main_window.py").read_text(encoding="utf-8")
    assert 'psikolog_mu=not izin_var(self.aktif_rol, "Tüm randevu raporlarını görüntüleme")' in kaynak
    assert 'psikolog_mu=str(self.aktif_rol).lower() == "psikolog"' not in kaynak


def test_yedek_maskeler_migrasyon_varsayilanlariyla_ayni():
    """Sunucudan izin gelmezse kullanılan elle yazılmış maske, veritabanı varsayılanlarıyla tutarlı olmalı."""
    def acik(ad):
        return {r for r in mw.ROLLER if mw.izin_var(r, ad)}
    assert acik("Tüm randevu raporlarını görüntüleme") == {"memur", "mudur", "admin"}
    assert acik("Kendi randevu raporunu görüntüleme") == {"psikolog", "admin"}
    assert acik("Randevu raporlarını görüntüleme") == {"psikolog", "memur", "mudur", "admin"}         # Danışma Öğr. ve Proje Asist. yok
    assert acik("Öğrenci ve faaliyet raporlarını görüntüleme") == acik("Faaliyet kayıtlarını düzenleme")
    assert acik("Cihaz raporlarını görüntüleme") == acik("Cihaz envanterini yönetme")


# ------------------------------------------------------------------ istemci: Rol & İzin matrisi
def test_randevu_rapor_izinleri_aciklama_notu_alir_ve_bagimsiz_sayilir():
    notlar = ib.izin_notlari()
    assert "yalnızca kişinin KENDİ randevularını" in notlar[KENDI] and "TÜM psikologların" in notlar[TUMU]
    assert {KENDI, TUMU} <= set(ib.BAGIMSIZ_IZINLER)


def test_cihaz_raporu_izni_baska_izne_bagli_degil():
    tablo = ib.tamamlama_tablosu(mw.IZIN_MENUSU, mw.IZIN_KODLARI)
    assert ib.eksik_izinler("CIHAZ_RAPORLARI_GORUNTULE", set(), tablo) == set()          # tek başına yeter: "bağlı izinler de verilsin mi?" sorusu çıkmaz


def test_cihaz_rapor_ekranlari_cihaz_listesini_rapor_izniyle_yukler():
    for dosya in ("cihaz_raporlari_ekrani.py", "cihaz_rezervasyon_raporu_ekrani.py", "bakim_plani_raporu_ekrani.py"):
        kaynak = (KOK / "client" / dosya).read_text(encoding="utf-8")
        assert '/api/cihaz-raporlari/cihazlar"' in kaynak and '/api/cihazlar"' not in kaynak, dosya


def test_cihaz_filtre_listesi_ucu_rapor_izniyle_korunur_ve_yalniz_gerekli_alanlari_doner():
    istenen = []
    router = cihaz_raporlari_api.router_olustur(lambda ad: (istenen.append(ad), lambda: 1)[1])
    assert {r.path for r in router.routes} == {"/api/cihaz-raporlari", "/api/cihaz-raporlari/cihazlar"} and istenen == ["CIHAZ_RAPORLARI_GORUNTULE"] * 2
    conn = MagicMock()
    c = conn.cursor.return_value
    c.fetchall.return_value = [(1, "CHZ-1", "EEG"), (2, "CHZ-2", "EKG")]
    with patch.object(cihaz_raporlari_api, "vt_baglan", return_value=conn):
        assert cihaz_raporlari_api.cihaz_rapor_filtre_listesi(kullanici_id=5) == [
            {"cihaz_id": 1, "envanter_kodu": "CHZ-1", "cihaz_adi": "EEG"}, {"cihaz_id": 2, "envanter_kodu": "CHZ-2", "cihaz_adi": "EKG"}]
    sorgu = c.execute.call_args.args[0]
    assert "seri_no" not in sorgu and "FROM cihazlar" in sorgu


def test_belgeler_guncel():
    satir = next(s for s in (KOK / "user-manuals" / "README.md").read_text(encoding="utf-8").splitlines() if s.startswith("| Randevu Raporları"))
    assert [h.strip() for h in satir.strip("|").split("|")[1:]] == ["✔ (kendi)", "–", "–", "✔ (tümü)", "✔ (tümü)", "✔ (tümü)"]
    assert "Rapor: Tüm Randevular" in (KOK / "user-manuals" / "administrative" / "Sistem_Yoneticisi_Kilavuzu.md").read_text(encoding="utf-8")
