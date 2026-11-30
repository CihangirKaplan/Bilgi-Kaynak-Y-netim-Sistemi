"""Sunucuya ulaşılamadığında ana panel ve zil: ekran kilitlenmez, durum açıkça söylenir; "Benim Günüm" boş metni role uygundur."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import socket
import threading
import time
from unittest.mock import MagicMock, patch

import pytest
import requests
from PySide6.QtWidgets import QApplication, QLabel

import client.dashboard_ekrani as dashboard
from client.bildirim_paneli import BildirimPaneli
from client.dashboard_ekrani import DashboardEkrani
from test_sayfa_basligi_ust_cubukta import pencere_ac, qt_app, sayfaya_git, yetki_tablosunu_koru  # noqa: F401


def _yazilar(kutu):
    return [e.text() for e in kutu.findChildren(QLabel)]


def _pano(**kw):
    p = DashboardEkrani("http://x", "T", **kw)
    p.zamanlayici.stop()
    return p


def _yanit(veri):
    y = MagicMock(status_code=200, _tkys_oturum_reddedildi=False)
    y.json.return_value = veri
    y.raise_for_status.return_value = None
    return y


# ------------------------------------------------------------------ ana panel: sunucu yok
@pytest.mark.parametrize("hata", [requests.ConnectionError("kapalı"), requests.Timeout("cevap yok")])
def test_ag_hatasinda_tek_istek_denenir_uyari_gorunur_yenileme_sikilasir(qt_app, hata):
    istek = MagicMock(side_effect=hata)
    with patch.object(dashboard, "oturum_kontrollu_istek", istek):
        p = _pano(cihaz_ozeti=True, rezervasyon_paneli=True, etkinlik_paneli=True)
    assert istek.call_count == 1                                       # eskiden her panel için ayrı ayrı beklenirdi (7+ istek x 10 sn)
    assert not p.sunucu_uyarisi.isHidden() and "Sunucuya ulaşılamıyor" in p.lbl_sunucu_uyarisi.text()
    assert p.zamanlayici.interval() == DashboardEkrani.AG_HATASI_YENILEME_ARALIGI_MS
    p.close()


def test_istek_zaman_asimi_kisa_baglanti_ve_sinirli_okuma_olarak_verilir(qt_app):
    istek = MagicMock(side_effect=requests.ConnectionError("kapalı"))
    with patch.object(dashboard, "oturum_kontrollu_istek", istek):
        p = _pano(cihaz_ozeti=False)
    assert istek.call_args.kwargs["timeout"] == (DashboardEkrani.BAGLANTI_ZAMAN_ASIMI, DashboardEkrani.OKUMA_ZAMAN_ASIMI) == (3, 10)
    p.close()


def test_sunucu_hatasi_ag_hatasi_sayilmaz_diger_paneller_yuklenmeye_devam_eder(qt_app):
    bozuk = MagicMock(status_code=500, _tkys_oturum_reddedildi=False)
    bozuk.raise_for_status.side_effect = requests.HTTPError("500")
    istek = MagicMock(return_value=bozuk)
    with patch.object(dashboard, "oturum_kontrollu_istek", istek):
        p = _pano(cihaz_ozeti=False)
    assert istek.call_count > 1 and p.sunucu_uyarisi.isHidden()           # yalnızca bağlantı/zaman aşımı "sunucu yok" demektir
    p.close()


def test_baglanti_gelince_uyari_kalkar_ve_normal_sikliga_donulur(qt_app):
    with patch.object(dashboard, "oturum_kontrollu_istek", MagicMock(side_effect=requests.ConnectionError("kapalı"))):
        p = _pano(cihaz_ozeti=False)
        assert not p.sunucu_uyarisi.isHidden()
    with patch.object(dashboard, "oturum_kontrollu_istek", MagicMock(return_value=_yanit([]))):
        p.yenile()
    assert p.sunucu_uyarisi.isHidden() and p.zamanlayici.interval() == DashboardEkrani.YENILEME_ARALIGI_MS
    p.close()


def test_gercek_takili_sunucuda_yenileme_tek_bekleme_ile_biter_uyari_cikar(qt_app):
    """Bağlantıyı kabul edip hiç cevap vermeyen sunucu: tek bir okuma zaman aşımı beklenir (eskiden her istek için ayrı)."""
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(50)
    kabul = []

    def dinle():
        while True:
            try:
                kabul.append(srv.accept())
            except OSError:
                return

    threading.Thread(target=dinle, daemon=True).start()
    try:
        with patch.object(DashboardEkrani, "OKUMA_ZAMAN_ASIMI", 1):
            baslangic = time.monotonic()
            p = DashboardEkrani(f"http://127.0.0.1:{srv.getsockname()[1]}", "T", cihaz_ozeti=True, rezervasyon_paneli=True, etkinlik_paneli=True)
            gecen = time.monotonic() - baslangic
        p.zamanlayici.stop()
        assert gecen < 4 and len(kabul) == 1                              # 1 sn zaman aşımı x tek istek (7+ istek olsaydı 7+ sn)
        assert not p.sunucu_uyarisi.isHidden()
        p.close()
    finally:
        srv.close()


# ------------------------------------------------------------------ "Benim Günüm" boş metni
def _gunum_panel(**kw):
    def getir(self, yol):
        return {"randevular": [], "rezervasyonlar": []} if yol == "/api/dashboard/benim-gunum" else ([] if yol != "/api/dashboard/ozet" else {})
    with patch.object(DashboardEkrani, "_getir", getir):
        return _pano(**kw)


@pytest.mark.parametrize("randevu, rezervasyon, beklenen", [
    (True, False, "Bugün ve yarın için size ait randevu yok."),                                  # psikolog
    (False, True, "Bugün ve yarın için size ait cihaz rezervasyonu yok."),                       # memur, proje asistanı, müdür, admin
    (True, True, "Bugün ve yarın için size ait randevu ya da cihaz rezervasyonu yok."),
    (False, False, "Bugün ve yarın için size ait kayıt yok."),                                   # danışma öğrencisi
])
def test_benim_gunum_bos_metni_yalnizca_kisinin_sahip_olabilecegi_turu_soyler(qt_app, randevu, rezervasyon, beklenen):
    p = _gunum_panel(cihaz_ozeti=False, randevusu_olabilir=randevu, rezervasyon_yapabilir=rezervasyon)
    yazilar = _yazilar(p.panel_benim_gunum)
    assert beklenen in yazilar
    assert ("randevu" in beklenen) == randevu and ("cihaz rezervasyonu" in beklenen) == rezervasyon
    p.close()


def test_benim_gunum_varsayilan_eski_metni_korur(qt_app):
    p = _gunum_panel(cihaz_ozeti=False)
    assert "Bugün ve yarın için size ait randevu ya da cihaz rezervasyonu yok." in _yazilar(p.panel_benim_gunum)
    p.close()


@pytest.mark.parametrize("rol, izinler, randevu, rezervasyon", [
    ("psikolog", ["TAKVIM_GORUNTULE"], True, False),
    ("memur", ["TAKVIM_GORUNTULE", "CIHAZ_REZERVASYON"], False, True),
    ("memur", ["TAKVIM_GORUNTULE"], False, False),
])
def test_ana_pencere_role_ve_izne_gore_panele_bildirir(pencere_ac, rol, izinler, randevu, rezervasyon):
    ana = pencere_ac(izinler, rol=rol)
    assert ana.istatistik_paneli.randevusu_olabilir is randevu
    assert ana.istatistik_paneli.rezervasyon_yapabilir is rezervasyon


# ------------------------------------------------------------------ zil
def _zil(hata, sunucu_yok, bildirimler=()):
    panel = BildirimPaneli(bildirimler=list(bildirimler), toplam=len(bildirimler), hata=hata, sayfa_ac=lambda *_: None, sunucu_yok=sunucu_yok)
    return panel, _yazilar(panel)


def test_zil_sunucu_yokken_acikca_soyler_ve_bekleyen_bildirim_yok_demez(qt_app):
    panel, yazilar = _zil(hata=True, sunucu_yok=True)
    assert any("Sunucuya ulaşılamıyor" in y for y in yazilar)
    assert not any("Bekleyen bildirim yok." in y for y in yazilar)
    assert "Bildirimler yüklenemedi" in yazilar and "Bekleyen bildirim bulunmuyor" not in yazilar          # altbaşlık da yanıltmaz
    panel.close()


def test_zil_kismi_hatada_eski_uyariyi_gosterir_yine_bekleyen_yok_demez(qt_app):
    panel, yazilar = _zil(hata=True, sunucu_yok=False)
    assert any("Bazı bildirimler yüklenemedi." in y for y in yazilar) and not any("Sunucuya ulaşılamıyor" in y for y in yazilar)
    assert not any("Bekleyen bildirim yok." in y for y in yazilar)
    panel.close()


def test_zil_hatasiz_ve_bos_iken_bekleyen_bildirim_yok_der(qt_app):
    panel, yazilar = _zil(hata=False, sunucu_yok=False)
    assert any("Bekleyen bildirim yok." in y for y in yazilar)
    panel.close()


def test_zile_art_arda_basinca_sunucu_yoksa_her_basista_yeniden_beklenmez(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    yenile = MagicMock()
    ana._bildirimleri_yenile = yenile
    ana._bildirimler, ana._bildirim_sayisi, ana._bildirim_hata = [], 0, True                  # önceki (başarısız) yenilemenin sonucu
    ana._bildirim_sunucu_yok, ana._son_bildirim_ag_hatasi = True, time.monotonic()           # sunucuya ulaşılamadığı az önce anlaşıldı
    ana._bildirim_menusunu_ac()
    ana._bildirim_popup.close()
    yenile.assert_not_called()
    ana._son_bildirim_ag_hatasi = time.monotonic() - 60                                       # yeterince zaman geçti: yeniden denenir
    ana._bildirim_menusunu_ac()
    ana._bildirim_popup.close()
    yenile.assert_called_once()
