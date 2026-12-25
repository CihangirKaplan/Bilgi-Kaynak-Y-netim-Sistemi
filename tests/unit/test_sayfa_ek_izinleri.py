"""Sayfa ek izinleri: bir sayfa açılırken yüklediği veriler başka izinler ister (Danışanlar: takvim ve oda listesi; cihaz sayfaları: cihaz listesi;
Eksikse sayfa menüde görünmez, Rol & İzin Yönetimi bağı not ve ön koşul olarak söyler."""
import json
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtWidgets import QApplication

import client.danisanlar_ekrani as danisan_modul
import client.izin_bagimliliklari as ib
import client.main_window as mw
from client.main_window import IZIN_KODLARI, ROLLER, aksiyon_ek_izinleri, izin_var, sayfa_izni_var
# İzin bağları sekme sekme hesaplanır: Bakım ve Kalibrasyon sayfasının sekmeleri (Yapılacaklar, Bakım Geçmişi, Kalibrasyon Geçmişi) ayrı öğedir.
from client.main_window import IZIN_MENUSU as MENU

OGELER = {o["ad"]: o for _, og in MENU for o in og}
BAKIM_SEKMESI = "Bakım ve Kalibrasyon › Bakım Geçmişi"
KALIBRASYON_SEKMESI = "Bakım ve Kalibrasyon › Kalibrasyon Geçmişi"
CIHAZ_SAYFALARI = ["Cihaz Envanteri", "Cihaz Rezervasyonu", BAKIM_SEKMESI, "Bakım ve Kalibrasyon › Yapılacaklar", KALIBRASYON_SEKMESI,
                   "Arıza Kayıtları", "Cihaz Raporları"]


@pytest.fixture
def dinamik_rol():
    """Sunucudan izin kodları verilmiş özel bir rol; bitince izinler temizlenir."""
    rol = "rol_test_ozel"

    def ayarla(*kodlar):
        mw.yetkileri_ayarla(rol, kodlar)
        return rol

    yield ayarla
    mw.yetkileri_temizle(rol) if hasattr(mw, "yetkileri_temizle") else mw._SUNUCU_YETKILERI.pop(rol, None)


def _gorunen(rol):
    return {ad for ad, oge in OGELER.items() if sayfa_izni_var(rol, oge)}


def test_danisanlar_sayfasi_takvim_ve_oda_izni_olmadan_gorunmez(dinamik_rol):
    assert "Danışanlar" not in _gorunen(dinamik_rol("RANDEVU_OLUSTUR"))
    assert "Danışanlar" not in _gorunen(dinamik_rol("RANDEVU_OLUSTUR", "TAKVIM_GORUNTULE"))
    assert "Danışanlar" not in _gorunen(dinamik_rol("RANDEVU_OLUSTUR", "ODA_DURUMU_GORUNTULE"))
    assert "Danışanlar" in _gorunen(dinamik_rol("RANDEVU_OLUSTUR", "TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE"))


def test_yalniz_randevu_olustur_izni_olan_rolde_bos_sayfa_acilmaz(dinamik_rol):
    """Ekran görüntüsündeki durum: yeni rolde yalnızca 'Randevu oluştur' var. Artık Danışanlar menüde görünmez (kırmızı uyarılı sayfa açılmaz)."""
    assert _gorunen(dinamik_rol("RANDEVU_OLUSTUR")) == {"Ana Kontrol Paneli"}


def test_cihaz_envanteri_cihaz_listesi_izni_ister(dinamik_rol):
    oge = OGELER["Cihaz Envanteri"]
    assert not sayfa_izni_var(dinamik_rol("CIHAZ_ENVANTER_YONET"), oge)
    assert sayfa_izni_var(dinamik_rol("CIHAZ_ENVANTER_YONET", "CIHAZ_UYGUNLUK_GORUNTULE"), oge)


@pytest.mark.parametrize("sayfa,kapi", [(BAKIM_SEKMESI, "BAKIM_KAYITLARI_GORUNTULE"), ("Arıza Kayıtları", "ARIZA_KAYITLARI_YONET"),
                                         (KALIBRASYON_SEKMESI, "KALIBRASYON_KAYITLARI_GORUNTULE"), ("Cihaz Rezervasyonu", "CIHAZ_REZERVASYON")])
def test_kayit_sayfalari_cihaz_izni_olmadan_da_acilir_ama_dugme_gizlenir(dinamik_rol, sayfa, kapi):
    """Cihaz listesi bu sayfalarda yalnızca 'yeni kayıt' penceresinde istenir: sayfa görünür kalır, ek izin yoksa yalnız düğme not düşer."""
    oge = OGELER[sayfa]
    if kapi not in {k for kodlar in IZIN_KODLARI.values() for k in kodlar}:
        pytest.skip(kapi)
    assert sayfa_izni_var(dinamik_rol(kapi), oge)
    assert oge["aksiyon_ek_izin"] == ("Cihaz uygunluğunu görüntüleme",)


@pytest.mark.parametrize("rol", ROLLER)
def test_hazir_roller_icin_menu_degismedi(rol):
    """Hazır rollerde (Psikolog, Memur, Müdür...) ek izinlerin hepsi zaten açıktır; bu değişiklik yalnızca özel rolleri etkiler."""
    eskiden = {ad for ad, oge in OGELER.items() if oge["izin"] is None or izin_var(rol, oge["izin"])}
    assert _gorunen(rol) == eskiden


def test_izin_notlari_baglari_soyler():
    notlar = ib.bagimlilik_notlari(MENU, IZIN_KODLARI)
    assert "'Danışanlar'" in notlar["RANDEVU_OLUSTUR"] and "Oda kullanım durumunu görüntüleme" in notlar["RANDEVU_OLUSTUR"]
    assert "Randevu takvimini görüntüleme" in notlar["RANDEVU_OLUSTUR"]
    assert "'Danışanlar'" in notlar["TAKVIM_GORUNTULE"] and "'Danışanlar'" in notlar["ODA_DURUMU_GORUNTULE"]
    cihaz = notlar["CIHAZ_UYGUNLUK_GORUNTULE"]
    assert "'Cihaz Envanteri'" in cihaz
    assert "bu listeyi yüklediği için" in notlar["ARIZA_KAYITLARI_YONET"] and "Cihaz uygunluğunu görüntüleme" in notlar["ARIZA_KAYITLARI_YONET"]


def test_randevu_olusturma_takvim_izni_olmadan_verilemez():
    tablo = ib.onkosullar(MENU, IZIN_KODLARI)
    assert ib.eksik_onkosullar("RANDEVU_OLUSTUR", set(), tablo)
    assert not ib.eksik_onkosullar("RANDEVU_OLUSTUR", {"TAKVIM_GORUNTULE"}, tablo)
    assert ib.eksik_onkosullar("CIHAZ_EKLE", {"CIHAZ_ENVANTER_YONET"}, tablo)         # cihaz listesi izni de gerekir
    assert not ib.eksik_onkosullar("CIHAZ_EKLE", {"CIHAZ_ENVANTER_YONET", "CIHAZ_UYGUNLUK_GORUNTULE"}, tablo)


def test_sayfa_ek_izinleri_sunucu_uclarinin_istedigi_izinleri_kapsar():
    """Gerileme koruması: sayfanın açılışta çağırdığı uçların sunucuda istediği izinler, sayfanın kapı + ek izinlerinde bulunmalı."""
    from server import oda_api, randevu_api, cihaz_api
    from server.yetki_baglama import Hepsi

    def istenen(modul, yol):
        for u in modul.UCLAR:
            if (u[1] if len(u) == 6 else u[0]) == yol and (u[0] == "GET" if len(u) == 6 else True):
                izin = u[4] if len(u) == 6 else (u[3] if len(u) == 4 else u[2])
                return {izin} if isinstance(izin, str) else set(izin)
        raise AssertionError(yol)

    danisan = set(ib.sayfa_kodlari(OGELER["Danışanlar"], IZIN_KODLARI))
    for modul, yol in ((oda_api, "/api/odalar"), (oda_api, "/api/psikologlar"), (randevu_api, "/api/randevular")):
        assert istenen(modul, yol) & danisan, yol
    assert istenen(cihaz_api, "/api/cihazlar") & set(ib.sayfa_kodlari(OGELER["Cihaz Envanteri"], IZIN_KODLARI))


# ---------------------------------------------------------------- Danışanlar sayfasındaki uyarı metni
def _yanit(durum, veri=None, mesaj="Bu işlem için gerekli yetkiniz bulunmamaktadır. Lütfen sistem yöneticinizle iletişime geçin."):
    m = MagicMock()
    m.status_code = durum
    m.json.return_value = veri if veri is not None else {"detail": mesaj}
    m._tkys_oturum_reddedildi = False
    m.text = json.dumps(m.json.return_value)
    return m


def test_danisanlar_sayfasi_403te_eksik_izni_adiyla_soyler(tkys_qapplication):
    def istek(yontem, url, **kw):
        if url.endswith("/api/danisan-kodlari"):
            return _yanit(200, [])
        return _yanit(403)

    with patch.object(danisan_modul, "oturum_kontrollu_istek", side_effect=istek):
        ekran = danisan_modul.DanisanlarEkrani("http://x", "t", 7)
    metin = ekran.lbl_yukleme_hatasi.text()
    assert "/api/" not in metin                                                       # ham uç adı gösterilmez
    assert "'Oda kullanım durumunu görüntüleme'" in metin and "'Randevu takvimini görüntüleme'" in metin
    assert metin.count("'Randevu takvimini görüntüleme'") == 1                        # aynı izin birden çok listede eksik olsa da tek satır
    assert "Sistem yöneticinize bildirin" in metin
    ekran.close()


def test_randevu_formlari_oda_izni_ister_iptal_istemez():
    """Yeni Randevu ve Düzenle pencereleri oda listesini yükler (Oda kullanım durumunu görüntüleme); İptal düğmesi pencere açmaz."""
    oge = OGELER["Randevu Yönetimi"]
    ek = ("Oda kullanım durumunu görüntüleme",)
    assert aksiyon_ek_izinleri(oge, "＋  Yeni Randevu") == ek and aksiyon_ek_izinleri(oge, "✎  Randevu Düzenle") == ek
    assert aksiyon_ek_izinleri(oge, "✕  Randevu İptal Et") == ()
    notlar = ib.bagimlilik_notlari(MENU, IZIN_KODLARI)
    assert "Oda kullanım durumunu görüntüleme" in notlar["RANDEVU_OLUSTUR"] and "Oda kullanım durumunu görüntüleme" in notlar["RANDEVU_DUZENLE"]
    assert "Oda kullanım" not in notlar["RANDEVU_IPTAL"]


def test_randevu_form_dugmeleri_oda_izni_olmadan_gizlenir(dinamik_rol):
    oge = OGELER["Randevu Yönetimi"]
    rol = dinamik_rol("TAKVIM_GORUNTULE", "RANDEVU_OLUSTUR", "RANDEVU_IPTAL")
    gorunen = [a[0] for a in oge["aksiyon"] if izin_var(rol, a[1]) and all(izin_var(rol, e) for e in aksiyon_ek_izinleri(oge, a[0]))]
    assert gorunen == ["✕  Randevu İptal Et"]
    rol = dinamik_rol("TAKVIM_GORUNTULE", "RANDEVU_OLUSTUR", "ODA_DURUMU_GORUNTULE")
    gorunen = [a[0] for a in oge["aksiyon"] if izin_var(rol, a[1]) and all(izin_var(rol, e) for e in aksiyon_ek_izinleri(oge, a[0]))]
    assert gorunen == ["＋  Yeni Randevu"]
