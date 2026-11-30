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


class _Kopru(QObject):
    """Arka plan iş parçacıkları ile arayüz arasındaki TEK, kalıcı köprü. Arayüz iş parçacığında oluşturulur ve uygulama boyunca yaşar.

    Neden tek nesne: istek başına geçici Qt nesneleri (sinyal/alıcı) üretince bunlar bazen arka plan iş parçacığında ya da çöp toplayıcıda silinip
    Windows'ta bellek bozulmasına ("QBasicTimer::stop ... different thread", çıkış kodu 0xc0000374) yol açıyordu. Şimdi iş parçacıkları yalnızca
    bu nesnenin sinyalini yayar; hiçbir Qt nesnesi arka plan iş parçacığında oluşturulmaz, silinmez ya da bırakılmaz."""
    bitti = Signal(int, object)

    def __init__(self):
        super().__init__()
        self._isler = {}                          # kimlik -> (tamamlandi, sahip, is nesnesi); yalnızca arayüz iş parçacığında okunur/yazılır
        self._sayac = 0
        self.bitti.connect(self._teslim, Qt.QueuedConnection)

    def kaydet(self, tamamlandi, sahip, is_nesnesi):
        self._sayac += 1
        self._isler[self._sayac] = (tamamlandi, sahip, is_nesnesi)
        return self._sayac

    @Slot(int, object)
    def _teslim(self, kimlik, sonuc):
        tamamlandi, sahip, _is_nesnesi = self._isler.pop(kimlik, (None, None, None))
        if tamamlandi is None:
            return
        try:
            if sahip is not None:
                from shiboken6 import isValid
                if not isValid(sahip):            # sahibi kapanmışsa sonuç atılır
                    return
            tamamlandi(sonuc)
        except Exception:                         # olay döngüsünü bozmasın; neden günlüğe yazılır
            logger.exception("Arka plan sonucu işlenemedi")


_KOPRU = None


def _kopruyu_al():
    """Köprüyü (ilk çağrıda, arayüz iş parçacığında) oluşturur; uygulama kapanırken sürmekte olan istekler kısa süre beklenir."""
    global _KOPRU
    if _KOPRU is None:
        from PySide6.QtWidgets import QApplication
        uygulama = QApplication.instance()
        _KOPRU = _Kopru()
        if uygulama is not None:
            if _KOPRU.thread() is not uygulama.thread():
                _KOPRU.moveToThread(uygulama.thread())
            uygulama.aboutToQuit.connect(lambda: _HAVUZ.waitForDone(3000))
    return _KOPRU


class _Is(QRunnable):
    """Havuzda çalışır. Otomatik silinmez: nesne, sonuç arayüzde teslim edilene dek köprüde tutulur ve orada (arayüz iş parçacığında) bırakılır."""

    def __init__(self, islev, kopru, kimlik):
        super().__init__()
        self.setAutoDelete(False)
        self._islev = islev
        self._kopru = kopru
        self._kimlik = kimlik

    def run(self):
        try:
            sonuc = self._islev()
        except BaseException as hata:             # hata da nesne olarak teslim edilir; arayüz kendi karar verir
            sonuc = hata
        try:
            self._kopru.bitti.emit(self._kimlik, sonuc)
        except RuntimeError:                      # uygulama kapanırken nesne silinmiş olabilir
            pass


def arka_planda(islev, tamamlandi, sahip=None):
    """`islev()` arka plan iş parçacığında çalışır (arayüze DOKUNMAMALI); dönüş değeri (hata olursa hata nesnesi) `tamamlandi(sonuc)` ile
    arayüz iş parçacığında teslim edilir. `sahip` (bir Qt nesnesi) kapanmışsa sonuç atılır. Yalnızca arayüz iş parçacığından çağrılır."""
    kopru = _kopruyu_al()
    is_nesnesi = _Is(islev, kopru, 0)
    is_nesnesi._kimlik = kopru.kaydet(tamamlandi, sahip, is_nesnesi)
    _HAVUZ.start(is_nesnesi)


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
