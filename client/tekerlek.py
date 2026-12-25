"""Fare tekerleği tarih, saat, sayı ve açılır kutulardaki değeri DEĞİŞTİRMEZ; tekerlek sayfayı kaydırmaya devam eder.

Sayfayı kaydırırken imleç bir tarih alanının üstünden geçince tarih fark edilmeden ilerliyordu. Değer yalnız tıklayarak, yazarak, ok
düğmeleriyle ya da takvimden seçerek değişir. Açık listeler (kutunun açılan seçenekleri) tekerlekle kaydırılmaya devam eder.
`uygulamaya_kur()` uygulama başlarken bir kez çağrılır (ok_tuslari ile aynı yöntem).
"""
from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QAbstractSpinBox, QApplication, QCalendarWidget, QComboBox, QTableView, QWidget


def tekerlek_deger_degistirir(nesne):
    """Tekerlek bu bileşende bir değeri (tarih, saat, sayı, seçim, takvim ayı) değiştirecekse True."""
    if isinstance(nesne, (QAbstractSpinBox, QComboBox)):
        return True
    if isinstance(nesne, QWidget):
        gorunum = nesne.parentWidget()
        if isinstance(gorunum, QTableView) and gorunum.viewport() is nesne:        # takvimin gün tablosu: tekerlek ay atlatıyor
            return isinstance(gorunum.parentWidget(), QCalendarWidget)
    return False


class _TekerlekSuzgeci(QObject):
    def eventFilter(self, nesne, olay):
        if olay.type() == QEvent.Wheel and tekerlek_deger_degistirir(nesne):
            olay.ignore()          # kabul edilmeyen olay üst bileşene geçer: sayfa yine kayar
            return True
        return False


_SUZGEC = _TekerlekSuzgeci()


def uygulamaya_kur():
    uygulama = QApplication.instance()
    if uygulama is not None:
        uygulama.installEventFilter(_SUZGEC)
