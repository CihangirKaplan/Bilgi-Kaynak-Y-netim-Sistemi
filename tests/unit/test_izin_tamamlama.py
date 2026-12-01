"""İzin otomatik tamamlama: bir izin verilirken çalışması için gereken izinler hesaplanır (gerçek menüyle), roller denetlenir, matriste uyarı çıkar."""
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

import client.izin_bagimliliklari as ib
import client.main_window as mw
import client.sayfalar_rol_izin as sri
from client.main_window import IZIN_KODLARI, MENU, ROLLER, izin_var, sayfa_izni_var

TABLO = ib.tamamlama_tablosu(MENU, IZIN_KODLARI)


def eksik(kod, sahip=()):
    return ib.eksik_izinler(kod, set(sahip), TABLO)


def test_randevu_olusturma_takvim_ve_oda_izinlerini_getirir():
    assert eksik("RANDEVU_OLUSTUR") == {"TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE"}
    assert eksik("RANDEVU_DUZENLE") == {"TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE"}
    assert eksik("RANDEVU_IPTAL") == {"TAKVIM_GORUNTULE"}                          # iptal form açmaz: oda izni gerekmez
    assert eksik("RANDEVU_OLUSTUR", {"TAKVIM_GORUNTULE"}) == {"ODA_DURUMU_GORUNTULE"}   # rolde olanlar tekrar istenmez
    assert eksik("RANDEVU_OLUSTUR", {"TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE"}) == set()


@pytest.mark.parametrize("kod", ["TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE", "CIHAZ_UYGUNLUK_GORUNTULE", "CIHAZ_ENVANTER_YONET", "AUDIT_KAYITLARI_INCELE",
                                 "FAALIYET_KAYITLARI_DUZENLE", "YONETIM_RAPORLARI_GORUNTULE"])
def test_tek_basina_calisan_goruntuleme_izinleri_yetki_sismesi_yapmaz(kod):
    assert eksik(kod) == set()


def test_oda_yonetimi_izinleri_birbirini_ve_oda_listesini_getirir():
    assert eksik("ODA_EKLE") == {"ODA_DUZENLE", "ODA_DURUMU_GORUNTULE"}
    assert eksik("ODA_DUZENLE") == {"ODA_EKLE", "ODA_DURUMU_GORUNTULE"}
    oge = next(o for _, og in MENU for o in og if o["ad"] == "Oda Yönetimi")
    assert not sayfa_izni_var(_rol("ODA_EKLE", "ODA_DUZENLE"), oge)                # oda listesi izni olmadan sayfa boş açılırdı
    assert sayfa_izni_var(_rol("ODA_EKLE", "ODA_DUZENLE", "ODA_DURUMU_GORUNTULE"), oge)


@pytest.mark.parametrize("kod,beklenen", [
    ("CIHAZ_EKLE", {"CIHAZ_ENVANTER_YONET", "CIHAZ_UYGUNLUK_GORUNTULE"}),
    ("BAKIM_KAYITLARI_YONET", {"BAKIM_KAYITLARI_GORUNTULE", "CIHAZ_UYGUNLUK_GORUNTULE"}),
    ("ARIZA_KAYITLARI_YONET", {"CIHAZ_UYGUNLUK_GORUNTULE"}),
    ("CIHAZ_REZERVASYON", {"CIHAZ_UYGUNLUK_GORUNTULE"}),
    ("KULLANICI_PASIFLESTIR", {"KULLANICI_OLUSTUR"}),
])
def test_cihaz_ve_kullanici_dugme_izinleri_gereklerini_getirir(kod, beklenen):
    assert eksik(kod) == beklenen


def _rol(*kodlar):
    mw.yetkileri_ayarla("rol_tamamlama_test", kodlar)
    return "rol_tamamlama_test"


@pytest.fixture(autouse=True)
def _temizle():
    yield
    mw._SUNUCU_YETKILERI.pop("rol_tamamlama_test", None)


def test_tamamlanan_izinlerle_sayfa_ve_dugmeler_gercekten_acilir():
    """Uçtan uca: yalnız 'Randevu oluştur' verilmiş rol + önerilen izinler = Randevu Yönetimi ve Danışanlar sayfaları ve Yeni Randevu düğmesi tam çalışır."""
    kodlar = {"RANDEVU_OLUSTUR"} | eksik("RANDEVU_OLUSTUR")
    rol = _rol(*kodlar)
    ogeler = {o["ad"]: o for _, og in MENU for o in og}
    assert sayfa_izni_var(rol, ogeler["Randevu Yönetimi"]) and sayfa_izni_var(rol, ogeler["Danışanlar"])
    oge = ogeler["Randevu Yönetimi"]
    assert "＋  Yeni Randevu" in [a[0] for a in oge["aksiyon"] if izin_var(rol, a[1]) and all(
        izin_var(rol, e) for e in mw.aksiyon_ek_izinleri(oge, a[0]))]


@pytest.mark.parametrize("rol", ROLLER)
def test_hazir_rollerde_eksik_bagli_izin_yoktur(rol):
    sahip = {k for ad, kodlar in IZIN_KODLARI.items() if izin_var(rol, ad) for k in kodlar}
    assert ib.rol_eksikleri(sahip, TABLO) == set()


def test_rol_eksikleri_yarim_rolu_yakalar():
    assert ib.rol_eksikleri({"RANDEVU_OLUSTUR"}, TABLO) == {"TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE"}
    assert ib.rol_eksikleri({"RANDEVU_OLUSTUR"}, TABLO, tanimli={"TAKVIM_GORUNTULE"}) == {"TAKVIM_GORUNTULE"}   # tanımsız izin önerilmez


# ---------------------------------------------------------------- matris sayfası: uyarı bandı ve tek tuşla tamamlama
IZINLER = [
    {"izin_id": 1, "izin_adi": "TAKVIM_GORUNTULE", "gorunen_ad": "Randevu takvimini görüntüleme"},
    {"izin_id": 2, "izin_adi": "RANDEVU_OLUSTUR", "gorunen_ad": "Randevu oluşturma"},
    {"izin_id": 3, "izin_adi": "ODA_DURUMU_GORUNTULE", "gorunen_ad": "Oda kullanım durumunu görüntüleme"},
]
ROLLER_M = [{"rol_id": 1, "rol_adi": "ROL_YARDIMCI", "gorunen_ad": "Psikolog Yardımcısı"}, {"rol_id": 6, "rol_adi": "ADMIN", "gorunen_ad": "Admin"}]


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def sayfa(qt_app, rol_izin_map):
    s = sri.RolIzinSayfasi(None, "t", "http://s")
    s.matris_tablosunu_doldur({"roller": ROLLER_M, "izinler": IZINLER, "rol_izin_map": rol_izin_map})
    return s


def test_yarim_rol_matriste_uyari_bandi_gosterir(qt_app):
    s = sayfa(qt_app, {"1": [2], "6": [1, 2, 3]})                                  # yardımcıda yalnız Randevu oluşturma
    assert not s.eksik_paneli.isHidden()
    assert "Psikolog Yardımcısı" in s.lbl_eksik.text() and "Oda kullanım durumunu görüntüleme" in s.lbl_eksik.text()
    assert "Admin" not in s.lbl_eksik.text()                                       # ADMIN her zaman tam yetkili


def test_tam_roller_icin_uyari_bandi_gizlidir(qt_app):
    assert sayfa(qt_app, {"1": [1, 2, 3], "6": [1, 2, 3]}).eksik_paneli.isHidden()


def test_tamamla_onayla_eksik_izinleri_rolle_birlikte_gonderir(qt_app):
    s = sayfa(qt_app, {"1": [2], "6": [1, 2, 3]})
    with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes), \
            patch.object(sri, "izinleri_ekle", return_value=True) as ekle, patch.object(s, "verileri_yukle") as yenile:
        s.eksikleri_tamamla()
    assert ekle.call_args.args[4] == {"TAKVIM_GORUNTULE": {1}, "ODA_DURUMU_GORUNTULE": {1}}
    assert yenile.called


def test_tamamla_hayir_denirse_hicbir_sey_gonderilmez(qt_app):
    s = sayfa(qt_app, {"1": [2], "6": [1, 2, 3]})
    with patch.object(QMessageBox, "question", return_value=QMessageBox.No), patch.object(sri, "izinleri_ekle") as ekle:
        s.eksikleri_tamamla()
    assert not ekle.called
