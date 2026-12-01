"""Ağ isteklerini arayüzü KİLİTLEMEDEN arka planda çalıştırır.

Neden: ana panel, zil ve yetki denetimi sürekli (dakikada bir) sunucuya sorar. Bu istekler arayüz iş parçacığında yapılınca sunucu kapalı ya da yavaşken
pencere donuyor, fare "dönüyor" ve nedeni belli olmuyordu. Burada istekler ayrı bir iş parçacığında yapılır, sonuç arayüz iş parçacığında teslim edilir;
ekran hiçbir koşulda ağı beklemez.

Qt/PySide güvenliği (Windows'ta görülen 0xc0000374 bellek bozulması çökmesinin dersi):
- İşçiler Qt'nin değil Python'un kendi iş parçacıklarıdır (kalıcı, "daemon"); Qt havuz iş parçacığı her işte Python durumu oluşturup yok etmez.
- Python'un döngüsel çöp toplayıcısı (GC) herhangi bir iş parçacığında tetiklenebilir; işçiler ağ kodu çalıştırıp çok nesne ürettiğinden GC işçide çalışıp
  başka iş parçacığında yaşayan Qt nesnelerini (zamanlayıcılı pencereler) yanlış iş parçacığında silebilirdi. Bu yüzden otomatik GC kapatılır ve döngüsel
  çöp toplama yalnızca arayüz iş parçacığında, zamanlayıcıyla yapılır.
- İşçiler Qt'ye HİÇ dokunmaz (sinyal bile yaymaz): sonuçlar sıradan bir Python kuyruğuna konur, arayüzdeki zamanlayıcı kuyruğu boşaltıp sahiplerin geri çağrılarını çalıştırır.
  (Qt sinyaliyle iş parçacıkları arası Python nesnesi taşımak Windows'ta Python 3.14 + PySide6 ile bellek bozulmasına yol açtı.)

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
from PySide6.QtCore import QObject, QTimer, Slot

from client.api_yoneticisi import ham_istek

logger = logging.getLogger(__name__)

ARKA_PLAN_ISCI_SAYISI = 4
KUYRUK_ARALIGI_MS = 50          # iş varken sonuç kuyruğunun arayüzde boşaltılma sıklığı (gözle fark edilmez)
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
    """Arka plan işçilerinin sonuçlarını arayüze teslim eden TEK, kalıcı nesne; arayüz iş parçacığında yaşar.

    İşçiler Qt'ye HİÇ dokunmaz: sonucu sıradan bir Python kuyruğuna (`_SONUCLAR`) koyarlar. Bu nesne, iş varken kısa aralıklarla (50 ms) kuyruğu arayüz
    iş parçacığında boşaltır ve sahiplerin geri çağrılarını çalıştırır. Qt sinyaliyle iş parçacıkları arası Python nesnesi taşımak Windows'ta (Python 3.14 +
    PySide6) bellek bozulmasına yol açtığından bilerek kullanılmaz; iş parçacıkları arasındaki tek köprü kuyruktur."""

    def __init__(self):
        super().__init__()
        self._isler = {}                          # kimlik -> (tamamlandi, sahip, islev); yalnızca arayüz iş parçacığında okunur/yazılır
        self._sayac = 0
        self._gc_turu = 0
        self._zamanlayici = QTimer(self)          # sonuç kuyruğunu boşaltır; yalnızca iş varken çalışır
        self._zamanlayici.setInterval(KUYRUK_ARALIGI_MS)
        self._zamanlayici.timeout.connect(self._sonuclari_isle)
        self._gc_zamanlayici = QTimer(self)       # döngüsel çöp toplama YALNIZCA arayüz iş parçacığında çalışır
        self._gc_zamanlayici.setInterval(GC_ARALIGI_MS)
        self._gc_zamanlayici.timeout.connect(self._gc_calistir)
        self._gc_zamanlayici.start()

    def kaydet(self, tamamlandi, sahip, islev):
        self._sayac += 1
        self._isler[self._sayac] = (tamamlandi, sahip, islev)
        if not self._zamanlayici.isActive():
            self._zamanlayici.start()
        return self._sayac

    @Slot()
    def _gc_calistir(self):
        self._gc_turu += 1
        gc.collect() if self._gc_turu % TAM_GC_HER == 0 else gc.collect(1)

    @Slot()
    def _sonuclari_isle(self):
        """Bitmiş işlerin sonuçlarını arayüz iş parçacığında teslim eder; bekleyen iş kalmadıysa zamanlayıcıyı durdurur."""
        while True:
            try:
                kimlik, sonuc = _SONUCLAR.get_nowait()
            except queue.Empty:
                break
            self._teslim(kimlik, sonuc)
        if not self._isler:
            self._zamanlayici.stop()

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
_KUYRUK = queue.SimpleQueue()                      # arayüz -> işçi: (kimlik, işlev)
_SONUCLAR = queue.SimpleQueue()                    # işçi -> arayüz: (kimlik, sonuç)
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
    """İşçi iş parçacığı: yalnızca saf Python (Qt'ye dokunmaz)."""
    while True:
        kimlik, islev = _KUYRUK.get()
        _calistir(kimlik, islev)
        del kimlik, islev                         # bir sonraki işi beklerken eski işe tutunmaz


def _calistir(kimlik, islev):
    try:
        sonuc = islev()
    except BaseException as hata:                 # hata da nesne olarak teslim edilir; arayüz kendi karar verir
        sonuc = hata
    _SONUCLAR.put((kimlik, sonuc))


def arka_planda(islev, tamamlandi, sahip=None):
    """`islev()` arka plan iş parçacığında çalışır (arayüze DOKUNMAMALI); dönüş değeri (hata olursa hata nesnesi) `tamamlandi(sonuc)` ile
    arayüz iş parçacığında teslim edilir. `sahip` (bir Qt nesnesi) kapanmışsa sonuç atılır. Yalnızca arayüz iş parçacığından çağrılır."""
    kopru = _kopruyu_al()
    kimlik = kopru.kaydet(tamamlandi, sahip, islev)
    _KUYRUK.put((kimlik, islev))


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
