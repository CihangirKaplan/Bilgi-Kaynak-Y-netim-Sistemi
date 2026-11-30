"""Ağ isteklerini arayüzü KİLİTLEMEDEN arka planda çalıştırır.

Neden: ana panel, zil ve yetki denetimi sürekli (dakikada bir) sunucuya sorar. Bu istekler arayüz iş parçacığında yapılınca sunucu kapalı ya da yavaşken
pencere donuyor, fare "dönüyor" ve nedeni belli olmuyordu. Burada istekler ayrı bir iş parçacığında yapılır, sonuç arayüz iş parçacığında teslim edilir;
ekran hiçbir koşulda ağı beklemez.

Güvenlik düzeni (acil kapatma): ortam değişkeni TKYS_ARKA_PLAN=0 verilirse eski (arayüzde, eşzamanlı) çalışma biçimi kullanılır.
"""
import logging
import os
import time

import requests
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, Signal, Slot

from client.api_yoneticisi import ham_istek

logger = logging.getLogger(__name__)

ARKA_PLAN_ISCI_SAYISI = 4
_HAVUZ = QThreadPool()
_HAVUZ.setMaxThreadCount(ARKA_PLAN_ISCI_SAYISI)
_TUTULAN = set()          # iş bitene kadar sinyal ve alıcı nesneleri bellekte tutulur
_KAPANIS_BAGLANDI = False


def arka_plan_acik_mi():
    """Varsayılan açık; TKYS_ARKA_PLAN=0 (ya da hayir/kapali) ile eski eşzamanlı davranışa dönülür."""
    return os.getenv("TKYS_ARKA_PLAN", "1").strip().lower() not in ("0", "hayir", "hayır", "kapali", "kapalı", "false")


class AgDurumu:
    """Sunucuya ulaşılabiliyor mu? Arka plan yenilemeleri günceller; kendi zamanlayıcısı olan diğer ekranlar sunucunun kapalı olduğu biliniyorsa
    boşuna bağlantı denemez (bekleyip arayüzü kilitlemez)."""
    GECERLILIK_SANIYE = 90          # bilgi bu kadar sonra eskir (yenileyen kimse kalmadıysa kalıcı "yok" olmasın)

    def __init__(self):
        self._yok_zamani = None

    def yok_bildir(self):
        self._yok_zamani = time.monotonic()

    def var_bildir(self):
        self._yok_zamani = None

    def yok_mu(self):
        return self._yok_zamani is not None and time.monotonic() - self._yok_zamani < self.GECERLILIK_SANIYE


ag_durumu = AgDurumu()


class _Sinyal(QObject):
    bitti = Signal(object)


class _Alici(QObject):
    """Arayüz iş parçacığında yaşar; sonucu sahibine teslim eder (sahibi kapanmışsa teslim edilmez)."""

    def __init__(self, tamamlandi, sahip):
        super().__init__()
        self._tamamlandi = tamamlandi
        self._sahip = sahip

    @Slot(object)
    def al(self, sonuc):
        _TUTULAN.discard(self)
        try:
            if self._sahip is not None:
                from shiboken6 import isValid
                if not isValid(self._sahip):
                    return
            self._tamamlandi(sonuc)
        except Exception:                       # olay döngüsünü bozmasın; neden günlüğe yazılır
            logger.exception("Arka plan sonucu işlenemedi")


def _calistir(islev, sinyal):
    try:
        sonuc = islev()
    except BaseException as hata:               # hata da nesne olarak teslim edilir; arayüz kendi karar verir
        sonuc = hata
    try:
        sinyal.bitti.emit(sonuc)
    except RuntimeError:                        # uygulama kapanırken nesne silinmiş olabilir
        pass


class _Is(QRunnable):
    def __init__(self, islev, sinyal):
        super().__init__()
        self._islev = islev
        self._sinyal = sinyal

    def run(self):
        _calistir(self._islev, self._sinyal)


def arka_planda(islev, tamamlandi, sahip=None):
    """`islev()` arka plan iş parçacığında çalışır (arayüze DOKUNMAMALI); dönüş değeri (hata olursa hata nesnesi) `tamamlandi(sonuc)` ile
    arayüz iş parçacığında teslim edilir. `sahip` (bir Qt nesnesi) kapanmışsa sonuç atılır."""
    global _KAPANIS_BAGLANDI
    if not _KAPANIS_BAGLANDI:                    # uygulama kapanırken sürmekte olan istekler kısa süre beklenir (yarım kalmış iş parçacığı bırakılmaz)
        from PySide6.QtWidgets import QApplication
        uygulama = QApplication.instance()
        if uygulama is not None:
            uygulama.aboutToQuit.connect(lambda: _HAVUZ.waitForDone(3000))
            _KAPANIS_BAGLANDI = True
    sinyal = _Sinyal()
    alici = _Alici(tamamlandi, sahip)
    sinyal.bitti.connect(alici.al, Qt.QueuedConnection)
    _TUTULAN.add(alici)
    alici._sinyal = sinyal                       # sinyal nesnesi alıcıyla birlikte yaşar
    _HAVUZ.start(_Is(islev, sinyal))


def toplu_getir(api_url, basliklar, yollar, zaman_asimi=(3, 10)):
    """Arka plan iş parçacığında: yolları art arda GET ile alır. {yol: yanıt | hata}. Bir yolda bağlantı/zaman aşımı hatası olursa kalan yollar
    HİÇ denenmez (aynı hata yazılır): kapalı sunucuda tek bekleme olur. Yanıtlar ham gelir; oturum yönetimi arayüz iş parçacığında yapılır."""
    sonuclar = {}
    ag_hatasi = None
    for yol in dict.fromkeys(yollar):
        if ag_hatasi is not None:
            sonuclar[yol] = ag_hatasi
            continue
        try:
            sonuclar[yol] = ham_istek("GET", f"{api_url}{yol}", headers=basliklar, timeout=zaman_asimi)
        except (requests.ConnectionError, requests.Timeout) as hata:
            ag_hatasi = hata
            sonuclar[yol] = hata
        except Exception as hata:
            sonuclar[yol] = hata
    return sonuclar


def bekle(kosul, saniye=5.0):
    """Yalnızca testler için: olay döngüsünü işleterek koşulun gerçekleşmesini bekler."""
    from PySide6.QtWidgets import QApplication
    bitis = time.monotonic() + saniye
    while time.monotonic() < bitis:
        QApplication.processEvents()
        if kosul():
            return True
        time.sleep(0.01)
    QApplication.processEvents()
    return bool(kosul())
