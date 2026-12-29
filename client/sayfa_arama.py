"""Üst çubuktaki sayfa araması: yalnız kullanıcının menüsündeki sayfaları arar (kayıt aramaz, sunucuya gitmez)."""
from PySide6.QtCore import QStringListModel, Qt, QTimer
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QCompleter, QLineEdit

_SADE = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def sade(metin):
    """Büyük/küçük ve Türkçe harf farkını kaldırır: "Öğrenciler" ile "ogrenci" eşleşir."""
    return (metin or "").replace("İ", "i").replace("I", "ı").lower().translate(_SADE).strip()


def eslesen_sayfalar(sayfalar, aranan):
    """Aranan sözcüklerin hepsini içeren sayfalar; adı aranan metinle başlayanlar önce."""
    metin = sade(aranan)
    if not metin:
        return []
    bulunan = [ad for ad in sayfalar if all(s in sade(ad) for s in metin.split())]
    return sorted(bulunan, key=lambda ad: not sade(ad).startswith(metin))


class SayfaArama(QLineEdit):
    def __init__(self, sayfalar, ac, parent=None):
        """sayfalar(): menüdeki sayfa adları; ac(ad): sayfayı açar."""
        super().__init__(parent)
        self._sayfalar, self._ac = sayfalar, ac
        self.setObjectName("sayfaArama")
        self.setPlaceholderText(f"Sayfa ara  ({QKeySequence('Ctrl+K').toString(QKeySequence.NativeText)})")
        self.setClearButtonEnabled(True)
        self.setFixedSize(200, 36)
        self.setStyleSheet(
            "QLineEdit#sayfaArama { background: #244574; color: white; border: 1px solid #385A87; border-radius: 9px;"
            " padding: 0px 10px; font-size: 13px; }"
            "QLineEdit#sayfaArama:focus { background: white; color: #0F2552; border: 1px solid #93B4F5; }"
        )
        self._model = QStringListModel(self)
        tamamlayici = QCompleter(self._model, self)
        tamamlayici.setCompletionMode(QCompleter.UnfilteredPopupCompletion)     # süzme eslesen_sayfalar ile yapılır
        tamamlayici.popup().setStyleSheet(
            "QListView { background: white; color: #0F2552; border: 1px solid #C7D9FB; padding: 4px; font-size: 13px; }"
            "QListView::item { padding: 7px 8px; }"
            "QListView::item:selected { background: #EAF2FF; color: #0F2552; }"
        )
        tamamlayici.activated[str].connect(self.sec)
        self.setCompleter(tamamlayici)
        self.textEdited.connect(self._oner)
        self.returnPressed.connect(self._ilkini_ac)

    def _oner(self, metin):
        self._model.setStringList(eslesen_sayfalar(self._sayfalar(), metin))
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
