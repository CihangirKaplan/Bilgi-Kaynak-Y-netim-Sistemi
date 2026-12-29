"""Üst çubuktaki sayfa araması: yalnız kullanıcının menüsündeki sayfaları arar (kayıt aramaz, sunucuya gitmez)."""
from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QKeySequence, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QCompleter, QLineEdit

from client.tkys_sidebar_refined import PAGE_ICONS, svg_icon

_SADE = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def sade(metin):
    """Büyük/küçük ve Türkçe harf farkını kaldırır: "Öğrenciler" ile "ogrenci" eşleşir."""
    return (metin or "").replace("İ", "i").replace("I", "ı").lower().translate(_SADE).strip()


def eslesen_sayfalar(sayfalar, aranan):
    """Aranan her sözcükle başlayan bir kelimesi olan sayfalar; adı aranan metinle başlayanlar önce."""
    metin = sade(aranan)
    if not metin:
        return []
    bulunan = [ad for ad in sayfalar if all(any(k.startswith(s) for k in sade(ad).split()) for s in metin.split())]
    return sorted(bulunan, key=lambda ad: not sade(ad).startswith(metin))


class SayfaArama(QLineEdit):
    def __init__(self, sayfalar, ac, parent=None):
        """sayfalar(): menüdeki sayfa adları; ac(ad): sayfayı açar."""
        super().__init__(parent)
        self._sayfalar, self._ac = sayfalar, ac
        self.setObjectName("sayfaArama")
        self.setPlaceholderText("Sayfa ara")
        self.setToolTip(f"Sayfaya git ({QKeySequence('Ctrl+K').toString(QKeySequence.NativeText)})")
        self.addAction(svg_icon("search", "#7FA3DA"), QLineEdit.LeadingPosition)
        self.setClearButtonEnabled(True)
        self.setFixedSize(230, 38)
        self.setStyleSheet(
            "QLineEdit#sayfaArama { background: #163B75; color: white; border: 1px solid #3A5F99; border-radius: 19px;"
            " padding: 0px 8px; font-size: 13px; font-weight: 600; }"
            "QLineEdit#sayfaArama:hover { background: #1D467F; border: 1px solid #5C82BC; }"
            "QLineEdit#sayfaArama:focus { background: white; color: #0F2552; border: 2px solid #5B8DEF; }"
        )
        self._model = QStandardItemModel(self)
        tamamlayici = QCompleter(self._model, self)
        tamamlayici.setCompletionMode(QCompleter.UnfilteredPopupCompletion)     # süzme eslesen_sayfalar ile yapılır
        tamamlayici.setMaxVisibleItems(6)
        liste = tamamlayici.popup()
        liste.setIconSize(QSize(15, 15))
        liste.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        liste.setStyleSheet(
            "QListView { background: white; color: #0F2552; border: 1px solid #C7D9FB; padding: 4px; font-size: 12px;"
            " font-weight: 600; outline: 0; }"
            "QListView::item { padding: 5px 6px; border-radius: 6px; }"
            "QListView::item:hover, QListView::item:selected { background: #E6F0FF; color: #0B4FC4; }"
        )
        tamamlayici.activated[str].connect(self.sec)
        self.setCompleter(tamamlayici)
        self.textEdited.connect(self._oner)
        self.returnPressed.connect(self._ilkini_ac)

    def _oner(self, metin):
        self._model.clear()
        for ad in eslesen_sayfalar(self._sayfalar(), metin)[:6]:
            self._model.appendRow(QStandardItem(svg_icon(PAGE_ICONS.get(ad, "file"), "#2457A2"), ad))
        if self._model.rowCount():
            self.completer().complete()
        else:
            self.completer().popup().hide()

    def _ilkini_ac(self):
        bulunan = eslesen_sayfalar(self._sayfalar(), self.text())
        if bulunan:
            self.sec(bulunan[0])

    def sec(self, ad):
        self._ac(ad)
        QTimer.singleShot(0, self._kapat)          # QCompleter seçilen adı kutuya yazdıktan sonra temizlenir

    def _kapat(self):
        self.clear()
        self.clearFocus()

    def keyPressEvent(self, olay):
        if olay.key() == Qt.Key_Escape:
            self._kapat()
            return
        super().keyPressEvent(olay)
