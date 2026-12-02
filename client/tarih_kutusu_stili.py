"""TKYS - Tüm tarih kutularında aynı görünüm.

Her ekranın kendi stil sayfası tarih kutusunu (QDateEdit/QDateTimeEdit) ayrı ayrı biçimlendirdiğinden bazı sayfalarda kutu gri ve köşeli kalıyordu.
Burada gösterilen her tarih kutusuna ortak stil (sayfa_tema.TARIH_KUTUSU_STILI) kendi stil sayfası olarak verilir; widget'ın kendi stil sayfası üst
stil sayfalarından önceliklidir, böylece sayfa/pencere stilinden bağımsız her yerde aynı görünüm elde edilir. Kendi stil sayfası zaten olan kutuya dokunulmaz.
"""
from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QDateTimeEdit

from client.sayfa_tema import TARIH_KUTUSU_STILI


class TarihKutusuSuzgeci(QObject):
    def eventFilter(self, nesne, olay):
        if olay.type() == QEvent.Show and isinstance(nesne, QDateTimeEdit) and not nesne.styleSheet():
            nesne.setStyleSheet(TARIH_KUTUSU_STILI)
        return False


_SUZGEC = TarihKutusuSuzgeci()


def uygulamaya_kur():
    uygulama = QApplication.instance()
    if uygulama is not None:
        uygulama.installEventFilter(_SUZGEC)
