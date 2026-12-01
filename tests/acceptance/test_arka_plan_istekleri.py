"""Ağ istekleri arka plan iş parçacığında: sunucu kapalı/yavaş olsa da ekran donmaz (ana panel, zil, yetki denetimi, Danışma Masası zamanlayıcıları)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import socket
import threading
import time
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import requests
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QLabel

import client.arka_plan as arka
import client.dashboard_ekrani as dashboard
import client.main_window as mw
from client import api_yoneticisi
from client.arka_plan import AgDurumu, ag_durumu, arka_plan_acik_mi, arka_planda, bekle, toplu_getir
from client.dashboard_ekrani import DashboardEkrani
from test_sayfa_basligi_ust_cubukta import pencere_ac, qt_app, sayfaya_git, yetki_tablosunu_koru  # noqa: F401


class Yanit:
    def __init__(self, veri, durum=200):
        self._veri, self.status_code, self.headers = veri, durum, {}
        self._tkys_oturum_reddedildi = False

    def json(self):
        return self._veri

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


VERI = {
    "/api/duyurular": [],
    "/api/dashboard/benim-gunum": {"randevular": [], "rezervasyonlar": [], "isler": []},
    "/api/dashboard/ozet": {"aktif_cihaz": 3, "toplam_cihaz": 4, "bakimdaki_cihaz": 1, "kalibrasyondaki_cihaz": 0, "arizali_cihaz": 0, "acik_ariza_sayisi": 0},
}


def sahte_istek(bekleme=0.0, kayit=None):
    def istek(method, url, **kwargs):
        if kayit is not None:
            kayit.append((url, threading.current_thread() is threading.main_thread()))
        if bekleme:
            time.sleep(bekleme)
        yol = url.split("://", 1)[1].split("/", 1)[1]
        yol = "/" + yol
        return Yanit(VERI.get(yol.split("?")[0], []))
    return istek


@pytest.fixture(autouse=True)
def arka_plan_acik(monkeypatch):
    monkeypatch.setenv("TKYS_ARKA_PLAN", "1")
    ag_durumu.var_bildir()
    yield
    ag_durumu.var_bildir()


def _yenilemeyi_bekle(pano, saniye=8):
    assert bekle(lambda: not pano._yukleniyor and not pano._yeniden_iste, saniye), "arka plan yüklemesi bitmedi"


# ------------------------------------------------------------------ altyapı
def test_arka_plan_varsayilan_kapali_ve_ortam_degiskeniyle_acilir(monkeypatch):
    """Windows'ta (Python 3.14) tam doğrulanana dek varsayılan KAPALI; TKYS_ARKA_PLAN=1 ile açılır."""
    monkeypatch.delenv("TKYS_ARKA_PLAN", raising=False)
    assert arka_plan_acik_mi() is False
    for acik in ("1", "evet", "açık", "acik", "true", " 1 ", "ON"):
        monkeypatch.setenv("TKYS_ARKA_PLAN", acik)
        assert arka_plan_acik_mi() is True
    for kapali in ("0", "hayir", "kapali", "false", "", " 0 ", "bilinmeyen"):
        monkeypatch.setenv("TKYS_ARKA_PLAN", kapali)
        assert arka_plan_acik_mi() is False


def test_sonuc_arayuz_is_parcacaginda_teslim_edilir_is_ayri_parcacikta_calisir(qt_app):
    is_parcacigi, teslim_parcacigi = [], []
    arka_planda(lambda: is_parcacigi.append(threading.current_thread()) or 42, lambda s: teslim_parcacigi.append((threading.current_thread(), s)))
    assert bekle(lambda: bool(teslim_parcacigi))
    assert is_parcacigi[0] is not threading.main_thread()
    assert teslim_parcacigi[0] == (threading.main_thread(), 42)


def test_arka_plan_hatasi_nesne_olarak_teslim_edilir_olay_dongusu_bozulmaz(qt_app):
    sonuc = []
    arka_planda(lambda: (_ for _ in ()).throw(ValueError("patladı")), sonuc.append)
    assert bekle(lambda: bool(sonuc)) and isinstance(sonuc[0], ValueError)


def test_yuzlerce_is_ust_uste_hepsi_arayuz_parcacaginda_teslim_edilir_nesne_bellekte_kalmaz(qt_app):
    """Windows çökmesinin (0xc0000374: Qt nesnesi arka plan iş parçacığında/çöp toplayıcıda silinmesi) tekrarını önler: istek başına Qt nesnesi yok,
    köprü tek; iş bitince kayıtlar boşalır. Sürekli çöp toplama ve kısa/uzun işler karışık."""
    import gc
    from PySide6.QtCore import QObject
    kopru = arka._kopruyu_al()
    onceki_nesne_sayisi = len([o for o in gc.get_objects() if isinstance(o, QObject)])
    gelen, teslim_parcaciklari = [], set()

    def teslim(sonuc):
        teslim_parcaciklari.add(threading.current_thread())
        gelen.append(sonuc)

    TOPLAM = 400
    for i in range(TOPLAM):
        arka_planda((lambda n=i: (time.sleep(0.001 * (n % 3)), n)[1]), teslim)
        if i % 25 == 0:
            gc.collect()
            QApplication.processEvents()
    assert bekle(lambda: len(gelen) == TOPLAM, saniye=30)
    gc.collect()
    QApplication.processEvents()
    assert sorted(gelen) == list(range(TOPLAM))
    assert teslim_parcaciklari == {threading.main_thread()}
    assert kopru._isler == {}                       # teslim edilen her iş köprüden çıkarıldı
    assert arka._KOPRU is kopru                     # köprü tek ve kalıcı
    sonraki_nesne_sayisi = len([o for o in gc.get_objects() if isinstance(o, QObject)])
    assert sonraki_nesne_sayisi <= onceki_nesne_sayisi + 5    # istek başına Qt nesnesi sızmaz


def test_isler_sirayla_ve_ayri_kimliklerle_kaydedilir_ayni_sonuc_iki_kez_teslim_edilmez(qt_app):
    kopru = arka._kopruyu_al()
    gelen = []
    arka_planda(lambda: "a", gelen.append)
    arka_planda(lambda: "b", gelen.append)
    assert bekle(lambda: len(gelen) == 2)
    assert sorted(gelen) == ["a", "b"]
    kopru._teslim(1, "tekrar")                       # eski/bilinmeyen kimlik: sessizce yok sayılır
    QApplication.processEvents()
    assert sorted(gelen) == ["a", "b"]


def test_isciler_python_is_parcacigi_daemon_ve_kalici_qt_havuzu_kullanilmaz(qt_app):
    """İşçiler Qt havuz iş parçacığı değil, kalıcı Python (daemon) iş parçacıklarıdır; sayıları sabit kalır."""
    sonuc = []
    arka_planda(lambda: threading.current_thread(), sonuc.append)
    assert bekle(lambda: bool(sonuc))
    isci = sonuc[0]
    assert isinstance(isci, threading.Thread) and isci.daemon and isci.name.startswith("tkys-ag-")
    sayi = len(arka._ISCILER)
    for _ in range(30):
        arka_planda(lambda: 1, lambda s: None)
    assert bekle(lambda: not arka._KOPRU._isler)
    assert len(arka._ISCILER) == sayi == arka.ARKA_PLAN_ISCI_SAYISI
    assert not hasattr(arka, "_HAVUZ")


def test_dongusel_cop_yalnizca_arayuz_is_parcaciginda_toplanir_isciler_gc_calistirmaz(qt_app):
    """Windows çökmesinin kök nedeni: Python'un döngüsel çöp toplayıcısı işçi iş parçacığında tetiklenip Qt nesnelerini yanlış iş parçacığında siliyordu.
    İşçide çok sayıda döngüsel çöp üretilir; sonlandırıcılar (__del__) yalnızca arayüz iş parçacığında çalışmalıdır."""
    import gc
    gc.enable()                                         # testlerde GC varsayılan kapalıdır (conftest); gerçek uygulamadaki gibi açık başla
    sonlandiran = []

    class Cop:
        def __init__(self):
            self.kendisi = self                        # döngü: yalnızca GC toplayabilir

        def __del__(self):
            sonlandiran.append(threading.current_thread())

    def cop_uret():
        for _ in range(30000):                          # varsayılan GC eşiğini (700 nesne) defalarca aşar
            Cop()
        return "bitti"

    sonuc = []
    arka_planda(cop_uret, sonuc.append)
    assert bekle(lambda: bool(sonuc), saniye=20)
    assert gc.isenabled() is False                      # otomatik GC kapalı
    assert not [t for t in sonlandiran if t is not threading.main_thread()]    # işçide hiçbir nesne sonlandırılmadı
    arka._KOPRU._gc_calistir()                          # arayüzdeki zamanlayıcının yaptığı iş
    gc.collect()
    assert sonlandiran and all(t is threading.main_thread() for t in sonlandiran)


def test_gc_zamanlayicisi_arayuz_is_parcacaginda_calisir_ve_aralik_ayarlidir(qt_app):
    import gc
    gc.enable()
    arka_planda(lambda: 1, lambda s: None)
    assert gc.isenabled() is False                      # otomatik GC kapatıldı; döngüsel çöpü yalnızca bu zamanlayıcı toplar
    zamanlayici = arka._KOPRU._gc_zamanlayici
    assert zamanlayici.isActive() and zamanlayici.interval() == arka.GC_ARALIGI_MS
    assert zamanlayici.thread() is QApplication.instance().thread()
    assert arka._KOPRU.thread() is QApplication.instance().thread()


def test_isciler_qt_ye_hic_dokunmaz_sinyal_yayinlamaz_sonuc_yalnizca_python_kuyrugundan_gelir(qt_app):
    """Windows çökmesinin dersi: iş parçacıkları arası Qt sinyaliyle Python nesnesi taşımak bellek bozuyordu. İşçi kodu saf Python olmalı."""
    from PySide6.QtCore import QObject, Signal
    for islev in (arka._isci_dongusu, arka._calistir):
        kullanilan = set(islev.__code__.co_names)                       # işlevin gerçekten başvurduğu adlar (açıklama satırları sayılmaz)
        assert not {"emit", "Signal", "connect", "QTimer", "QObject", "QApplication", "_KOPRU", "kopru"} & kullanilan, kullanilan
        assert not [ad for ad in kullanilan if ad.startswith("Q")]
    assert arka._calistir.__code__.co_names == ("BaseException", "_SONUCLAR", "put") or "_SONUCLAR" in arka._calistir.__code__.co_names
    assert not [ad for ad, v in vars(arka._Kopru).items() if isinstance(v, Signal)]        # köprüde sinyal yok
    assert issubclass(arka._Kopru, QObject)

    gelen = []
    kopru = arka._kopruyu_al()
    arka_planda(lambda: "x", gelen.append)
    arka._SONUCLAR.put((10_000_000, "kimsenin degil"))                 # bilinmeyen kimlik: sessizce yok sayılır
    assert bekle(lambda: gelen == ["x"])
    assert kopru._isler == {}


def test_sonuc_kuyrugu_yalnizca_arayuz_zamanlayicisiyla_bosaltilir_is_bitince_zamanlayici_durur(qt_app):
    kopru = arka._kopruyu_al()
    serbest = threading.Event()
    gelen = []
    arka_planda(lambda: serbest.wait(5) and 7, gelen.append)
    assert kopru._zamanlayici.isActive() and kopru._zamanlayici.interval() == arka.KUYRUK_ARALIGI_MS     # iş varken kuyruk yoklanır
    QApplication.processEvents()
    assert gelen == []                                                  # iş sürerken teslim yok
    serbest.set()
    assert bekle(lambda: gelen == [7])
    assert bekle(lambda: not kopru._zamanlayici.isActive())             # iş kalmayınca boşta yoklama yapılmaz (verimli)


def test_sonuc_gecikmesi_gozle_fark_edilmez(qt_app):
    """Kısa bir iş, arayüze en geç birkaç yoklama aralığında teslim edilir."""
    olcumler = []
    for _ in range(10):
        bas = time.monotonic()
        bitti = []
        arka_planda(lambda: 1, lambda s: bitti.append(time.monotonic()))
        assert bekle(lambda: bool(bitti))
        olcumler.append(bitti[0] - bas)
    assert max(olcumler) < 0.3, olcumler


def test_sahibi_kapanmissa_sonuc_atilir_hata_vermez(qt_app):
    etiket = QLabel("x")
    gelen, serbest = [], threading.Event()
    arka_planda(lambda: serbest.wait(2) and 1, gelen.append, sahip=etiket)
    etiket.deleteLater()
    QApplication.sendPostedEvents(None, 0)
    from PySide6.QtCore import QEvent
    QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    serbest.set()
    bekle(lambda: False, 0.5)
    assert gelen == []


def test_toplu_getir_ilk_ag_hatasindan_sonra_kalan_yollari_denemez(qt_app):
    istek = MagicMock(side_effect=requests.ConnectionError("kapalı"))
    with patch.object(arka, "ham_istek", istek):
        sonuc = toplu_getir("http://x", {}, ["/a", "/b", "/c", "/a"])
    assert istek.call_count == 1 and list(sonuc) == ["/a", "/b", "/c"]
    assert all(isinstance(v, requests.ConnectionError) for v in sonuc.values())


def test_toplu_getir_zaman_asimi_da_ag_hatasi_sayilir_ama_diger_hatalar_degil(qt_app):
    istek = MagicMock(side_effect=requests.Timeout("cevap yok"))
    with patch.object(arka, "ham_istek", istek):
        toplu_getir("http://x", {}, ["/a", "/b"])
    assert istek.call_count == 1
    istek = MagicMock(side_effect=[ValueError("bozuk"), Yanit([])])
    with patch.object(arka, "ham_istek", istek):
        sonuc = toplu_getir("http://x", {}, ["/a", "/b"])
    assert istek.call_count == 2 and isinstance(sonuc["/a"], ValueError) and sonuc["/b"].status_code == 200


def test_ag_durumu_yok_bildirilir_temizlenir_ve_eskir():
    d = AgDurumu()
    assert d.yok_mu() is False
    d.yok_bildir()
    assert d.yok_mu() is True
    d.var_bildir()
    assert d.yok_mu() is False
    d.yok_bildir()
    with patch.object(arka.time, "monotonic", return_value=time.monotonic() + AgDurumu.GECERLILIK_SANIYE + 1):
        assert d.yok_mu() is False                                         # yenileyen kalmazsa kalıcı "yok" olmaz


# ------------------------------------------------------------------ istek katmanı
def test_zaman_asimi_baglanti_icin_en_cok_3_saniyeye_sinirlanir():
    assert api_yoneticisi.zaman_asimini_hazirla(10) == (3, 10)
    assert api_yoneticisi.zaman_asimini_hazirla(2) == (2, 2)
    assert api_yoneticisi.zaman_asimini_hazirla((5, 20)) == (5, 20)         # çift verilmişse dokunulmaz
    with patch.object(api_yoneticisi.requests, "request", return_value=Yanit([])) as istek:
        api_yoneticisi.ham_istek("GET", "http://x/y", timeout=15)
        api_yoneticisi.ham_istek("GET", "http://x/y")
    assert [c.kwargs["timeout"] for c in istek.call_args_list] == [(3, 15), (3, api_yoneticisi.VARSAYILAN_ZAMAN_ASIMI)]


def test_ham_istek_oturum_olayi_gondermez_oturum_yanitini_isle_gonderir():
    gelen = []
    api_yoneticisi.oturum_olaylari.token_reddedildi.connect(lambda t, n: gelen.append((t, n)))
    yanit = Yanit({"detail": "Token süresi dolmuş."}, 401)
    with patch.object(api_yoneticisi.requests, "request", return_value=yanit):
        api_yoneticisi.ham_istek("GET", "http://x/y", headers={"Authorization": "Bearer abc"})
    assert gelen == []                                                      # arka plan iş parçacığında arayüze sinyal gitmez
    api_yoneticisi.oturum_yanitini_isle(yanit, {"Authorization": "Bearer abc"})
    assert gelen == [("abc", "sure_doldu")] and yanit._tkys_oturum_reddedildi is True


# ------------------------------------------------------------------ ana panel
def test_ana_panel_arka_planda_yuklenir_olusturma_ani_ag_beklemez_sonra_cizilir(qt_app):
    kayit = []
    with patch.object(arka, "ham_istek", sahte_istek(bekleme=0.4, kayit=kayit)):
        t0 = time.monotonic()
        p = DashboardEkrani("http://x", "T", cihaz_ozeti=True, rezervasyon_paneli=True, etkinlik_paneli=True, arka_plan=True)
        olusturma = time.monotonic() - t0
        p.zamanlayici.stop()
        assert olusturma < 0.3                                              # eşzamanlı olsaydı 7+ istek x 0.4 sn
        _yenilemeyi_bekle(p)
    assert p.kartlar["aktif_cihaz"][0].text() == "3"                        # veri geldi ve çizildi
    assert kayit and all(not ana for _, ana in kayit)                      # istekler arayüz iş parçacığında DEĞİL, arka planda yapıldı
    assert p.sunucu_uyarisi.isHidden()
    p.close()


def test_ana_panel_beklerken_olay_dongusu_calisir_yani_ekran_donmaz(qt_app):
    sayac = {"n": 0}

    def say():
        sayac["n"] += 1
        QTimer.singleShot(20, say)

    say()
    with patch.object(arka, "ham_istek", sahte_istek(bekleme=0.5)):
        p = DashboardEkrani("http://x", "T", cihaz_ozeti=False, arka_plan=True)
        p.zamanlayici.stop()
        _yenilemeyi_bekle(p)
    assert sayac["n"] >= 10                                                 # 1+ sn'lik beklemede zamanlayıcı onlarca kez çalıştı
    p.close()


def test_gercek_cevap_vermeyen_sunucuda_ekran_donmaz_uyari_cikar_ag_durumu_yok(qt_app):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(50)
    tutulan = []

    def dinle():
        while True:
            try:
                tutulan.append(srv.accept())
            except OSError:
                return

    threading.Thread(target=dinle, daemon=True).start()
    try:
        with patch.object(DashboardEkrani, "OKUMA_ZAMAN_ASIMI", 1):
            t0 = time.monotonic()
            p = DashboardEkrani(f"http://127.0.0.1:{srv.getsockname()[1]}", "T", cihaz_ozeti=True, rezervasyon_paneli=True, etkinlik_paneli=True, arka_plan=True)
            p.zamanlayici.stop()
            assert time.monotonic() - t0 < 0.5                              # çağrı hemen döndü
            _yenilemeyi_bekle(p)
        assert len(tutulan) == 1 and not p.sunucu_uyarisi.isHidden() and ag_durumu.yok_mu()
        p.close()
    finally:
        srv.close()


def test_gercek_http_sunucusuyla_uctan_uca_arka_planda_yuklenir_ve_cizilir(qt_app):
    """Sahte yok: gerçek bir HTTP sunucusu, gerçek `requests`; istekler arka plan iş parçacığında gider, yetki başlığı taşınır, ekran çizilir."""
    import json
    from http.server import BaseHTTPRequestHandler, HTTPServer

    gelen = []

    class Isleyici(BaseHTTPRequestHandler):
        def do_GET(self):
            gelen.append((self.path, self.headers.get("Authorization")))
            govde = json.dumps(VERI.get(self.path.split("?")[0], [])).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(govde)))
            self.end_headers()
            self.wfile.write(govde)

        def log_message(self, *a):
            pass

    sunucu = HTTPServer(("127.0.0.1", 0), Isleyici)
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    try:
        p = DashboardEkrani(f"http://127.0.0.1:{sunucu.server_port}", "GERCEK-TOKEN", cihaz_ozeti=True, arka_plan=True)
        p.zamanlayici.stop()
        _yenilemeyi_bekle(p)
        assert p.kartlar["aktif_cihaz"][0].text() == "3" and p.sunucu_uyarisi.isHidden()
        assert {yol for yol, _ in gelen} == set(p._istek_yollari())
        assert all(baslik == "Bearer GERCEK-TOKEN" for _, baslik in gelen)
        p.close()
    finally:
        sunucu.shutdown()


def test_baglanti_gelince_uyari_kalkar_ag_durumu_temizlenir(qt_app):
    with patch.object(arka, "ham_istek", MagicMock(side_effect=requests.ConnectionError("kapalı"))):
        p = DashboardEkrani("http://x", "T", cihaz_ozeti=False, arka_plan=True)
        p.zamanlayici.stop()
        _yenilemeyi_bekle(p)
    assert not p.sunucu_uyarisi.isHidden() and ag_durumu.yok_mu()
    with patch.object(arka, "ham_istek", sahte_istek()):
        p.yenile()
        _yenilemeyi_bekle(p)
    assert p.sunucu_uyarisi.isHidden() and not ag_durumu.yok_mu()
    p.close()


def test_yukleme_surerken_yenileme_istenirse_bitince_bir_kez_daha_yuklenir(qt_app):
    kayit = []
    with patch.object(arka, "ham_istek", sahte_istek(bekleme=0.2, kayit=kayit)):
        p = DashboardEkrani("http://x", "T", cihaz_ozeti=False, arka_plan=True)
        p.zamanlayici.stop()
        p.yenile()
        p.yenile()                                                          # ikisi de ilk yükleme sürerken
        _yenilemeyi_bekle(p)
    sorgu_sayisi = len(p._istek_yollari())
    assert len(kayit) == 2 * sorgu_sayisi                                  # tam iki yükleme turu (art arda üç değil, eşzamanlı çakışma da değil)
    p.close()


def test_yuklenirken_gun_secici_degisirse_eski_sonuc_atilir_yeni_aralik_yuklenir(qt_app):
    kayit = []
    yedek = MagicMock(side_effect=AssertionError("arka plan yolunda çizim ağa dokunmamalı"))      # eşzamanlı ağ çağrısı yapılırsa test patlar
    with patch.object(arka, "ham_istek", sahte_istek(bekleme=0.25, kayit=kayit)), patch.object(dashboard, "oturum_kontrollu_istek", yedek):
        p = DashboardEkrani("http://x", "T", cihaz_ozeti=False, arka_plan=True)
        p.zamanlayici.stop()
        p.aralik_sec("yarin")                                              # ilk (bugün) yükleme sürerken
        _yenilemeyi_bekle(p)
    assert any("aralik=yarin" in url for url, _ in kayit)
    assert p.aralik == "yarin" and p._onbellek is None
    yedek.assert_not_called()
    assert p.sunucu_uyarisi.isHidden() and not ag_durumu.yok_mu()           # eski aralığın sonucu yenisine karışmadı
    p.close()


@pytest.mark.parametrize("cihaz", [True, False])
@pytest.mark.parametrize("rezervasyon", [True, False])
@pytest.mark.parametrize("etkinlik", [True, False])
@pytest.mark.parametrize("parola", [True, False])
@pytest.mark.parametrize("aralik", ["bugun", "yarin", "hafta"])
def test_onceden_alinan_yollar_ciziminin_gercekte_istedigi_yollarla_ayni(qt_app, cihaz, rezervasyon, etkinlik, parola, aralik, monkeypatch):
    """`_istek_yollari` ile `verileri_yukle`nin gerçekten istediği yollar birebir aynı olmalı: biri değişip öbürü unutulursa çizim ağa dokunmak zorunda kalır."""
    monkeypatch.setenv("TKYS_ARKA_PLAN", "0")
    istenen = []

    def getir(self, yol):
        istenen.append(yol)
        return VERI.get(yol.split("?")[0], [])

    with patch.object(DashboardEkrani, "_getir", getir):
        p = DashboardEkrani("http://x", "T", cihaz_ozeti=cihaz, rezervasyon_paneli=rezervasyon, etkinlik_paneli=etkinlik, parola_talepleri_goster=parola)
        p.zamanlayici.stop()
        istenen.clear()
        p.aralik = aralik
        p.yenile()
    assert sorted(set(istenen)) == sorted(set(p._istek_yollari()))
    p.close()


def test_onbellekte_olmayan_yol_ag_yerine_hata_ile_degil_normal_yolla_alinir(qt_app):
    """Çizim sırasında listede olmayan bir yol istenirse (olmamalı) uygulama çökmez: eşzamanlı yola düşer."""
    with patch.object(dashboard, "oturum_kontrollu_istek", MagicMock(return_value=Yanit([]))):
        p = DashboardEkrani("http://x", "T", cihaz_ozeti=False, arka_plan=False)
    p.zamanlayici.stop()
    p._onbellek = {}
    with patch.object(dashboard, "oturum_kontrollu_istek", MagicMock(return_value=Yanit([1]))) as istek:
        assert p._getir("/api/x") == [1]
    istek.assert_called_once()
    p.close()


# ------------------------------------------------------------------ zil ve yetki denetimi
def test_zil_arka_planda_yenilenir_cagri_ag_beklemez_sonra_sayi_ve_dugme_guncellenir(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    ana._bildirim_yukleniyor = False
    veri = dict(VERI, **{"/api/dashboard/benim-gunum": {"randevular": [{"gun": "bugun"}, {"gun": "bugun"}], "rezervasyonlar": [], "isler": []}})

    def istek(method, url, **kw):
        time.sleep(0.4)
        return Yanit(veri.get("/" + url.split("://", 1)[1].split("/", 1)[1], []))

    with patch.object(arka, "ham_istek", istek):
        t0 = time.monotonic()
        ana._bildirimleri_yenile()
        assert time.monotonic() - t0 < 0.3                                  # ağı beklemedi
        assert bekle(lambda: not ana._bildirim_yukleniyor and any("randevunuz" in m[1].lower() for m in ana._bildirimler), 8)
    assert ana._bildirim_sayisi >= 1 and ana.btn_bildirim.text().strip("!").strip() != ""


def test_zil_sunucu_yokken_acik_uyari_ag_durumu_yok_ve_arayuz_hemen_doner(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    with patch.object(arka, "ham_istek", MagicMock(side_effect=requests.ConnectionError("kapalı"))):
        ana._bildirimleri_yenile()
        assert bekle(lambda: getattr(ana, "_bildirim_sunucu_yok", False) is True, 8)
    assert ana._bildirim_hata is True and ag_durumu.yok_mu()


def test_zile_basinca_panel_hemen_acilir_yenileme_arkada_surer(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    with patch.object(arka, "ham_istek", sahte_istek(bekleme=0.5)):
        t0 = time.monotonic()
        ana._bildirim_menusunu_ac()
        assert time.monotonic() - t0 < 0.3 and ana._bildirim_popup.isVisible()
        ana._bildirim_popup.close()
        bekle(lambda: not getattr(ana, "_bildirim_yukleniyor", False), 8)


@pytest.mark.parametrize("izinler", [
    ["TAKVIM_GORUNTULE"],
    ["TAKVIM_GORUNTULE", "CIHAZ_ENVANTER_YONET", "ARIZA_KAYITLARI_YONET", "BAKIM_KAYITLARI_YONET", "KALIBRASYON_KAYITLARI_YONET"],
    ["TAKVIM_GORUNTULE", "RANDEVU_DUZENLE", "FAALIYET_KAYITLARI_DUZENLE", "AUDIT_KAYITLARI_INCELE", "DANISMA_OTURUMU_YONET", "KULLANICI_PAROLA_SIFIRLA", "KULLANICI_OLUSTUR"],
])
def test_zilin_onceden_toplanan_yollari_gercek_hesaplamanin_istedigi_yollarla_ayni(pencere_ac, monkeypatch, izinler):
    ana = pencere_ac(izinler)
    monkeypatch.setenv("TKYS_ARKA_PLAN", "0")
    istenen = []

    def istek(method, url, **kw):
        istenen.append("/" + url.split("://", 1)[1].split("/", 1)[1])
        return Yanit([])

    with patch.object(mw, "oturum_kontrollu_istek", istek):
        ana._bildirimleri_yenile()
    assert ana._bildirim_yollari() == istenen                              # kuru çalışma ayni yolları aynı sırayla toplar


def test_kuru_calisma_ekrani_ve_bildirim_durumunu_degistirmez(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE", "CIHAZ_ENVANTER_YONET"])
    ana._bildirimler, ana._bildirim_sayisi, ana._bildirim_hata = [("Günlük", "x", "Ana Kontrol Paneli")], 7, True
    metin = ana.btn_bildirim.text()
    ana._bildirim_yollari()
    assert (ana._bildirimler, ana._bildirim_sayisi, ana._bildirim_hata) == ([("Günlük", "x", "Ana Kontrol Paneli")], 7, True)
    assert ana.btn_bildirim.text() == metin


def test_yetki_denetimi_arka_planda_ag_beklemez_sonuc_gelince_uygulanir(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    uygulanan = []
    ana._yeni_yetkileri_uygula = uygulanan.append
    ana._yetki_atlanan_tur = 0
    ana._yetki_istegi_suruyor = False

    def istek(method, url, **kw):
        time.sleep(0.4)
        return Yanit({"rol_adi": "MEMUR", "izinler": ["TAKVIM_GORUNTULE", "ODA_EKLE"]})

    with patch.object(mw, "ham_istek", istek), patch.object(QApplication, "activeModalWidget", return_value=None):
        t0 = time.monotonic()
        ana._yetkileri_denetle()
        assert time.monotonic() - t0 < 0.3 and ana._yetki_istegi_suruyor is True
        assert bekle(lambda: bool(uygulanan), 8)
    assert uygulanan[0]["izinler"] == ["TAKVIM_GORUNTULE", "ODA_EKLE"] and ana._yetki_istegi_suruyor is False


def test_yetki_denetimi_ag_hatasinda_sessiz_kalir_bayrak_temizlenir_birkac_tur_atlanir(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    ana._yetki_atlanan_tur = 0
    ana._yetki_istegi_suruyor = False
    durum = MagicMock()                                                    # ana pencerenin kendi arka plan yüklemeleri ortak durumu da güncelliyor: ayrı izlenir
    with patch.object(mw, "ham_istek", MagicMock(side_effect=requests.ConnectionError("kapalı"))), patch.object(mw, "ag_durumu", durum), \
            patch.object(QApplication, "activeModalWidget", return_value=None):
        ana._yetkileri_denetle()
        assert bekle(lambda: ana._yetki_atlanan_tur > 0, 8)
    assert ana._yetki_istegi_suruyor is False
    durum.yok_bildir.assert_called_once()


# ------------------------------------------------------------------ Danışma Masası zamanlayıcıları
def test_danisma_zamanlayicilari_sunucu_kapaliyken_baglanti_denemez():
    from client.danisma_masasi_ekrani import DanismaMasasiEkrani
    from client.danisma_masasi_yonetimi import DanismaMasasiYonetimi
    ekran = SimpleNamespace(durum_yenile=MagicMock())
    yonetim = SimpleNamespace(isVisible=lambda: True, yenile=MagicMock())
    ag_durumu.yok_bildir()
    DanismaMasasiEkrani._zamanlayicidan_durum_yenile(ekran)
    with patch.object(QApplication, "activeModalWidget", return_value=None):
        DanismaMasasiYonetimi._otomatik_yenile(yonetim)
    ekran.durum_yenile.assert_not_called()
    yonetim.yenile.assert_not_called()
    ag_durumu.var_bildir()                                                  # sunucu geri geldi: zamanlayıcılar yeniden çalışır
    DanismaMasasiEkrani._zamanlayicidan_durum_yenile(ekran)
    with patch.object(QApplication, "activeModalWidget", return_value=None):
        DanismaMasasiYonetimi._otomatik_yenile(yonetim)
    ekran.durum_yenile.assert_called_once()
    yonetim.yenile.assert_called_once_with(sessiz=True)
