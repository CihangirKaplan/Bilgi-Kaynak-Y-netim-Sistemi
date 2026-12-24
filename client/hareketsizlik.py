"""20 dakika boyunca fare ya da klavye kullanılmazsa oturum kapanır (45 dakikalık oturum süresine ek olarak).

İstemcide ölçülür: sunucu bunu bilemez, çünkü ekranlar kendiliğinden yenilendiği için istek gelmeye devam eder.
"""
import time

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QApplication

HAREKETSIZLIK_SINIRI_SN = 20 * 60
MESAJ = (
    f"{HAREKETSIZLIK_SINIRI_SN // 60} dakika boyunca işlem yapılmadığı için oturumunuz kapatıldı.\n\n"
    "Uygulamayı kullanmaya devam etmek için lütfen yeniden giriş yapın."
)

_KULLANICI_OLAYLARI = {
    QEvent.KeyPress, QEvent.MouseButtonPress, QEvent.MouseButtonDblClick, QEvent.Wheel,
    QEvent.TouchBegin, QEvent.NativeGesture,
}
_FARE_HAREKETLERI = {QEvent.MouseMove, QEvent.HoverMove}


class HareketsizlikIzleyici(QObject):
    def __init__(self, parent=None, saat=time.time):
        super().__init__(parent)
        self._saat = saat                       # duvar saati: bilgisayar uyurken geçen süre de sayılır
        self._imlec = None
        self.sifirla()

    def sifirla(self):
        self._son_hareket = self._saat()

    def suresi_doldu(self):
        return self._saat() - self._son_hareket >= HAREKETSIZLIK_SINIRI_SN

    def eventFilter(self, nesne, olay):
        tur = olay.type()
        if tur in _FARE_HAREKETLERI:
            imlec = QCursor.pos()
            if imlec == self._imlec:            # ekran yenilenince imlecin altında doğan olay hareket sayılmaz
                return False
            self._imlec = imlec
        elif tur not in _KULLANICI_OLAYLARI:
            return False
        if not self.suresi_doldu():             # süre dolduktan sonra ilk dokunuş oturumu canlandırmaz
            self.sifirla()
        return False


_IZLEYICI = None


def izlemeyi_baslat():
    """Uygulama genelindeki tek izleyiciyi kurar ve süreyi baştan başlatır (her girişte çağrılır)."""
    global _IZLEYICI
    uygulama = QApplication.instance()
    if _IZLEYICI is None or _IZLEYICI.parent() is not uygulama:
        _IZLEYICI = HareketsizlikIzleyici(uygulama)
        uygulama.installEventFilter(_IZLEYICI)
    _IZLEYICI.sifirla()
    return _IZLEYICI
