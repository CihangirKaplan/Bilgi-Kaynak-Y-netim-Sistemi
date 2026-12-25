"""Uygulama genelinde kopyalama: tablolarda Ctrl+C ve sağ tık "Kopyala"; ekrandaki düz yazılar fareyle seçilebilir.

- Tablo: Ctrl+C tıklanan HÜCREYİ kopyalar; birden çok satır seçiliyse seçilen satırları (sütunlar sekmeyle ayrılır, Excel'e olduğu gibi yapışır).
  Sağ tık menüsü: tıklanan hücreyi ya da seçili satırları kopyalar. Hücre düzenleme kutusu açıkken normal metin kopyalama sürer.
- Yazılar: düz `QLabel` metinleri fareyle seçilip kopyalanabilir (sağ tık "Kopyala" da çıkar). Tıklanınca bir şey yapan alanlara dokunulmaz: düğme,
  tıklanabilir kart (kendi fare olayı olan ya da el imleci taşıyan üst bileşen), liste/tablo içi, bağlantı ya da etiket-alan eşleşmesi olan yazılar.
`uygulamaya_kur()` uygulama başlarken bir kez çağrılır (ok_tuslari ile aynı yöntem).
"""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QGuiApplication, QKeySequence
from PySide6.QtWidgets import (
    QAbstractButton, QAbstractItemView, QAbstractSpinBox, QApplication, QComboBox, QHeaderView, QLabel, QMenu, QTabBar, QTableView, QWidget,
)

_ENGELLEYEN_UST = (QAbstractButton, QAbstractItemView, QHeaderView, QTabBar, QMenu, QComboBox, QAbstractSpinBox)
_FARE_OLAYLARI = ("mousePressEvent", "mouseReleaseEvent", "mouseDoubleClickEvent")


def hucre_metni(gorunum, indeks):
    """Hücrenin görünen metni (sekme/satır sonu boşluğa çevrilir, böylece tablo biçimi bozulmaz)."""
    metin = indeks.data(Qt.DisplayRole)
    if metin is None:
        return ""
    return " ".join(str(metin).split())


def secili_metin(gorunum):
    """Seçili hücreler satır satır, sütunlar sekmeyle ayrılmış metin; seçim yoksa geçerli hücre. Boşsa ''."""
    indeksler = sorted(gorunum.selectedIndexes(), key=lambda i: (i.row(), i.column()))
    if not indeksler and gorunum.currentIndex().isValid():
        indeksler = [gorunum.currentIndex()]
    satirlar = {}
    for indeks in indeksler:
        if gorunum.isColumnHidden(indeks.column()):
            continue
        satirlar.setdefault(indeks.row(), []).append(hucre_metni(gorunum, indeks))
    return "\n".join("\t".join(hucreler) for _, hucreler in sorted(satirlar.items()))


def ctrl_c_metni(gorunum):
    """Tek satır seçiliyken yalnız geçerli (tıklanan) hücre; birden çok satır seçiliyken seçilenlerin tümü."""
    indeks = gorunum.currentIndex()
    if indeks.isValid() and not gorunum.isColumnHidden(indeks.column()) and len({i.row() for i in gorunum.selectedIndexes()}) <= 1:
        return hucre_metni(gorunum, indeks)
    return secili_metin(gorunum)


MENU_STILI = """
    QMenu { background: #FFFFFF; border: 1px solid #D6E2F8; border-radius: 10px; padding: 5px; }
    QMenu::item { color: #0F2552; background: transparent; padding: 7px 16px; border-radius: 6px; font-size: 12px; font-weight: 600; }
    QMenu::item:selected { background: #E8F0FF; color: #1D4ED8; }
"""


def _panoya(metin):
    QGuiApplication.clipboard().setText(metin)


def _tablo_icerik_alani(nesne):
    if isinstance(nesne, QWidget):
        gorunum = nesne.parentWidget()
        if isinstance(gorunum, QTableView) and gorunum.viewport() is nesne:
            return gorunum
    return None


def _fareyle_tiklanir_mi(widget):
    """Bileşen ya da üst bileşenleri tıklanınca bir şey yapıyorsa True (kopyalama bunun yerine geçmez)."""
    pencere = widget.window()
    ust = widget
    while ust is not None:
        if isinstance(ust, _ENGELLEYEN_UST) and ust is not widget:
            return True
        if ust.cursor().shape() == Qt.PointingHandCursor:
            return True
        if any(ad in vars(ust) for ad in _FARE_OLAYLARI):                        # örnek üzerinde atanmış fare olayı
            return True
        for sinif in type(ust).__mro__:
            if sinif.__module__.split(".")[0] in ("PySide6", "shiboken6", "builtins"):
                break
            if any(ad in vars(sinif) for ad in _FARE_OLAYLARI):                  # Python'da yazılmış sınıf fare olayını ele alıyor
                return True
        if ust is pencere:
            break
        ust = ust.parentWidget()
    return False


def yazi_secilebilir_yap(etiket):
    """Uygunsa düz yazıyı fareyle seçilebilir yapar; yapıldıysa True."""
    if type(etiket) is not QLabel or etiket.textInteractionFlags() & Qt.TextSelectableByMouse:
        return False                                                       # alt sınıf (kendi davranışı olabilir) ya da zaten seçilebilir
    metin = etiket.text()
    if not metin.strip() or etiket.buddy() is not None or etiket.openExternalLinks() or "<a " in metin.lower():
        return False
    if etiket.cursor().shape() != Qt.ArrowCursor or _fareyle_tiklanir_mi(etiket):
        return False
    etiket.setTextInteractionFlags(etiket.textInteractionFlags() | Qt.TextSelectableByMouse)
    return True


class _KopyalamaSuzgeci(QObject):
    def eventFilter(self, nesne, olay):
        tur = olay.type()
        if tur == QEvent.Show:
            if type(nesne) is QLabel:
                yazi_secilebilir_yap(nesne)
            elif isinstance(nesne, QTableView) and nesne.focusPolicy() == Qt.NoFocus:
                nesne.setFocusPolicy(Qt.ClickFocus)      # odak almayan tabloya tuş gitmez; Ctrl+C için tıklayınca odaklanır
            return False
        if tur == QEvent.KeyPress and isinstance(nesne, QTableView) and olay.matches(QKeySequence.Copy):
            metin = ctrl_c_metni(nesne)
            if metin:
                _panoya(metin)
                return True
            return False
        if tur == QEvent.ContextMenu:
            gorunum = _tablo_icerik_alani(nesne)
            if gorunum is not None:
                return self._menu(gorunum, olay)
        return False

    @staticmethod
    def _menu(gorunum, olay):
        indeks = gorunum.indexAt(olay.pos())
        if not indeks.isValid():
            return False
        menu = QMenu(gorunum)
        menu.setWindowFlags(menu.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WA_TranslucentBackground, True)          # köşeler yuvarlak görünsün
        menu.setStyleSheet(MENU_STILI)
        hucre = hucre_metni(gorunum, indeks)
        if hucre:
            menu.addAction("Hücreyi Kopyala", lambda: _panoya(hucre))
        satir = "\t".join(hucre_metni(gorunum, gorunum.model().index(indeks.row(), s))
                          for s in range(gorunum.model().columnCount()) if not gorunum.isColumnHidden(s))
        if satir.strip():
            menu.addAction("Satırı Kopyala", lambda: _panoya(satir))
        secili = secili_metin(gorunum)
        if secili and len(gorunum.selectionModel().selectedRows()) > 1:
            menu.addAction("Seçilenleri Kopyala", lambda: _panoya(secili))
        if menu.isEmpty():
            return False
        global _acik_menu
        menu.setAttribute(Qt.WA_DeleteOnClose, True)
        _acik_menu = menu
        menu.popup(olay.globalPos())
        return True


_acik_menu = None
_SUZGEC = _KopyalamaSuzgeci()


def uygulamaya_kur():
    uygulama = QApplication.instance()
    if uygulama is not None:
        uygulama.installEventFilter(_SUZGEC)
