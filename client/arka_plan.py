"""Ağ isteklerini arayüzü KİLİTLEMEDEN arka planda çalıştırır.

Neden: ana panel, zil ve yetki denetimi sürekli (dakikada bir) sunucuya sorar. Bu istekler arayüz iş parçacığında yapılınca sunucu kapalı ya da yavaşken
pencere donuyor, fare "dönüyor" ve nedeni belli olmuyordu. Burada istekler ayrı bir iş parçacığında yapılır, sonuç arayüz iş parçacığında teslim edilir;
ekran hiçbir koşulda ağı beklemez.

Qt/PySide güvenliği (Windows'ta görülen 0xc0000374 bellek bozulması çökmesinin dersi):
- İşçiler Qt'nin değil Python'un kendi iş parçacıklarıdır (kalıcı, "daemon"); Qt havuz iş parçacığı her işte Python durumu oluşturup yok etmez.
- Python'un döngüsel çöp toplayıcısı (GC) herhangi bir iş parçacığında tetiklenebilir; işçiler ağ kodu çalıştırıp çok nesne ürettiğinden GC işçide çalışıp
  başka iş parçacığında yaşayan Qt nesnelerini (zamanlayıcılı pencereler) yanlış iş parçacığında silebilirdi. Bu yüzden otomatik GC kapatılır ve döngüsel
  çöp toplama yalnızca arayüz iş parçacığında, zamanlayıcıyla yapılır.
- İşçiler hiçbir Qt/pencere nesnesine dokunmaz, oluşturmaz ya da bırakmaz; tek ortak nesne, arayüzde yaşayan kalıcı köprünün sinyalidir.

Varsayılan KAPALI: ortam değişkeni TKYS_ARKA_PLAN=1 (evet/açık) verilirse arka plan çalışma biçimi açılır; aksi hâlde istekler eskisi gibi arayüzde (eşzamanlı)
yapılır. Windows'ta (Python 3.14) tam doğrulandıktan sonra varsayılan açılacaktır.
"""
import gc
import logging
import os
import queue
import threading
import time

import requests
from PySide6.QtCore import QObject, QTimer, Qt, Signal, Slot

from client.api_yoneticisi import ham_istek

logger = logging.getLogger(__name__)

ARKA_PLAN_ISCI_SAYISI = 4
GC_ARALIGI_MS = 2000            # arayüz iş parçacığında döngüsel çöp toplama sıklığı
TAM_GC_HER = 15                 # her bu kadar turda bir tam toplama (öbürlerinde yalnızca genç nesiller)
_ACIK_DEGERLER = ("1", "evet", "açık", "acik", "true", "on")


def arka_plan_acik_mi():
    """Varsayılan KAPALI; TKYS_ARKA_PLAN=1 (evet/açık/true) ile arka plan çalışma biçimi açılır."""
    return os.getenv("TKYS_ARKA_PLAN", "0").strip().lower() in _ACIK_DEGERLER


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
    İşçiler yalnızca bu nesnenin sinyalini yayar; hiçbir Qt nesnesi arka plan iş parçacığında oluşturulmaz, silinmez ya da bırakılmaz."""
    bitti = Signal(int, object)

    def __init__(self):
        super().__init__()
        self._isler = {}                          # kimlik -> (tamamlandi, sahip, islev); yalnızca arayüz iş parçacığında okunur/yazılır
        self._sayac = 0
        self._gc_turu = 0
        self.bitti.connect(self._teslim, Qt.QueuedConnection)
        self._gc_zamanlayici = QTimer(self)       # döngüsel çöp toplama YALNIZCA arayüz iş parçacığında çalışır
        self._gc_zamanlayici.setInterval(GC_ARALIGI_MS)
        self._gc_zamanlayici.timeout.connect(self._gc_calistir)
        self._gc_zamanlayici.start()

    def kaydet(self, tamamlandi, sahip, islev):
        self._sayac += 1
        self._isler[self._sayac] = (tamamlandi, sahip, islev)
        return self._sayac

    @Slot()
    def _gc_calistir(self):
        self._gc_turu += 1
        gc.collect() if self._gc_turu % TAM_GC_HER == 0 else gc.collect(1)

    @Slot(int, object)
    def _teslim(self, kimlik, sonuc):
        tamamlandi, sahip, _islev = self._isler.pop(kimlik, (None, None, None))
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
_KUYRUK = queue.SimpleQueue()
_ISCILER = []


def _kopruyu_al():
    """Köprüyü (ilk çağrıda, arayüz iş parçacığında) oluşturur, otomatik GC'yi kapatır ve işçileri başlatır."""
    global _KOPRU
    if _KOPRU is None:
        from PySide6.QtWidgets import QApplication
        uygulama = QApplication.instance()
        _KOPRU = _Kopru()
        if uygulama is not None and _KOPRU.thread() is not uygulama.thread():
            _KOPRU.moveToThread(uygulama.thread())
    gc.disable()                                  # otomatik GC her iş parçacığında tetiklenebilir; yerine arayüzdeki zamanlayıcı toplar
    while len(_ISCILER) < ARKA_PLAN_ISCI_SAYISI:
        isci = threading.Thread(target=_isci_dongusu, name=f"tkys-ag-{len(_ISCILER) + 1}", daemon=True)
        isci.start()
        _ISCILER.append(isci)
    return _KOPRU


def _isci_dongusu():
    while True:
        kopru, kimlik, islev = _KUYRUK.get()
        _calistir(kopru, kimlik, islev)
        del kopru, kimlik, islev                  # bir sonraki işi beklerken eski işe tutunmaz


def _calistir(kopru, kimlik, islev):
    try:
        sonuc = islev()
    except BaseException as hata:                 # hata da nesne olarak teslim edilir; arayüz kendi karar verir
        sonuc = hata
    try:
        kopru.bitti.emit(kimlik, sonuc)
    except RuntimeError:                          # uygulama kapanırken nesne silinmiş olabilir
        pass


def arka_planda(islev, tamamlandi, sahip=None):
    """`islev()` arka plan iş parçacığında çalışır (arayüze DOKUNMAMALI); dönüş değeri (hata olursa hata nesnesi) `tamamlandi(sonuc)` ile
    arayüz iş parçacığında teslim edilir. `sahip` (bir Qt nesnesi) kapanmışsa sonuç atılır. Yalnızca arayüz iş parçacığından çağrılır."""
    kopru = _kopruyu_al()
    kimlik = kopru.kaydet(tamamlandi, sahip, islev)
    _KUYRUK.put((kopru, kimlik, islev))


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
