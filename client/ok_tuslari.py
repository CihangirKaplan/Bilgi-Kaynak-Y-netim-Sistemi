"""Yukarı/Aşağı ok tuşları her sayfada çalışsın.

Fareyle bir tabloya / kaydırma çubuğu olan alana tıklayınca:
  * tabloda satır seçilebiliyorsa ↑/↓ seçili satırı bir önceki/sonraki satıra taşır,
  * seçilemeyen tablolarda ve sayfalarda alanı yukarı/aşağı kaydırır.
Açılır liste, sayı kutusu, çok satırlı metin gibi ok tuşunu kendisi kullanan öğeler ve açık menüler etkilenmez.
`uygulamaya_kur()` uygulama başlarken bir kez çağrılır (donem_ipucu / tarih_kutusu_stili ile aynı yöntem).
"""
import weakref

import shiboken6
from PySide6.QtCore import QEvent, QItemSelectionModel, QObject, Qt
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QAbstractScrollArea, QAbstractSlider, QAbstractSpinBox, QApplication,
    QComboBox, QDateTimeEdit, QPlainTextEdit, QRadioButton, QTextEdit, QTreeView, QWidget,
)

KAYDIRMA_ADIMI = 48     # piksel: bir ok basışında sayfanın kayacağı miktar

# Ok tuşunu zaten kendisi kullanan öğeler (odaktayken dokunulmaz)
_KENDI_KULLANAN = (QComboBox, QAbstractSpinBox, QDateTimeEdit, QTextEdit, QPlainTextEdit, QAbstractSlider, QAbstractItemView)


def _canli(widget):
    return widget is not None and shiboken6.isValid(widget)


def _tiklayinca_odak_alir_mi(widget):
    while widget is not None:
        if widget.focusPolicy() & Qt.ClickFocus:
            return True
        if widget.isWindow():
            break
        widget = widget.parentWidget()
    return False


def _gorunen_satirlar(gorunum):
    model = gorunum.model()
    if model is None:
        return []
    if hasattr(gorunum, "isRowHidden"):
        return [r for r in range(model.rowCount()) if not gorunum.isRowHidden(r)]
    return list(range(model.rowCount()))


def _satir_secilebilir_mi(gorunum):
    return (not isinstance(gorunum, QTreeView)
            and gorunum.selectionMode() != QAbstractItemView.NoSelection
            and bool(_gorunen_satirlar(gorunum)))


def satiri_tasi(gorunum, yon):
    """Seçili satırı yon (+1/-1) kadar taşır; ilk/son satırda durur. Seçili satır yoksa ilk (↓) / son (↑) satır seçilir."""
    satirlar = _gorunen_satirlar(gorunum)
    gecerli = gorunum.currentIndex()
    if gecerli.isValid() and gecerli.row() in satirlar and gorunum.selectionModel().isRowSelected(gecerli.row(), gecerli.parent()):
        yeni = satirlar[max(0, min(len(satirlar) - 1, satirlar.index(gecerli.row()) + yon))]
    else:
        yeni = satirlar[0] if yon > 0 else satirlar[-1]
    sutun = gecerli.column() if gecerli.isValid() else 0
    indeks = gorunum.model().index(yeni, sutun)
    gorunum.selectionModel().setCurrentIndex(indeks, QItemSelectionModel.ClearAndSelect | QItemSelectionModel.Rows)
    gorunum.scrollTo(indeks)


def alani_kaydir(alan, yon):
    cubuk = alan.verticalScrollBar()
    if cubuk is None or cubuk.maximum() <= cubuk.minimum() or not cubuk.isVisibleTo(alan):
        return False
    cubuk.setValue(cubuk.value() + yon * KAYDIRMA_ADIMI)
    return True


def ok_tusunu_uygula(baslangic, yon):
    """baslangic öğesinden yukarı doğru çıkarak ilk uygun tabloyu/kaydırma alanını bulur; işlem yaptıysa True."""
    widget = baslangic
    while widget is not None:
        if isinstance(widget, QAbstractItemView) and _satir_secilebilir_mi(widget):
            satiri_tasi(widget, yon)
            return True
        if isinstance(widget, QAbstractScrollArea) and alani_kaydir(widget, yon):
            return True
        widget = widget.parentWidget()
    return False


class _OkSuzgeci(QObject):
    def __init__(self):
        super().__init__()
        self._son_tiklanan = None
        self._son_imza = None

    def _referans(self):
        return self._son_tiklanan() if self._son_tiklanan is not None else None

    def eventFilter(self, nesne, olay):
        tur = olay.type()
        if tur == QEvent.MouseButtonPress and isinstance(nesne, QWidget):
            self._tiklandi(nesne, olay)
        elif tur == QEvent.KeyPress and olay.key() in (Qt.Key_Up, Qt.Key_Down) and not olay.modifiers():
            if self._tus(olay):
                return True
        return False

    def _tiklandi(self, widget, olay):
        # Aynı fare olayı kabul edilmeyince üst öğelere yayılır; ilk (en içteki) öğeyi referans al
        imza = (olay.timestamp(), olay.globalPosition().toPoint().x(), olay.globalPosition().toPoint().y())
        onceki = self._referans()
        if imza == self._son_imza and _canli(onceki) and onceki is not widget and widget.isAncestorOf(onceki):
            return
        self._son_imza = imza
        self._son_tiklanan = weakref.ref(widget)
        odakli = QApplication.focusWidget()
        # Odak almayan bir yere (NoFocus tablo, boş alan) tıklanınca eski odaktaki öğe (örn. açılır liste) ok tuşunu kapmasın
        if _canli(odakli) and QApplication.activePopupWidget() is None and not _tiklayinca_odak_alir_mi(widget):
            odakli.clearFocus()

    def _tus(self, olay):
        if QApplication.activePopupWidget() is not None:
            return False
        yon = 1 if olay.key() == Qt.Key_Down else -1
        odakli = QApplication.focusWidget()
        if _canli(odakli):
            if isinstance(odakli, _KENDI_KULLANAN) or (isinstance(odakli, QAbstractButton) and isinstance(odakli, QRadioButton)):
                return False
        referans = self._referans()
        if not _canli(referans) or not referans.isVisible():
            referans = odakli if _canli(odakli) else None
        if referans is None:
            return False
        modal = QApplication.activeModalWidget()
        if modal is not None and referans.window() is not modal:
            return False
        return ok_tusunu_uygula(referans, yon)


_SUZGEC = _OkSuzgeci()


def uygulamaya_kur():
    uygulama = QApplication.instance()
    if uygulama is not None:
        uygulama.installEventFilter(_SUZGEC)
