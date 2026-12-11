"""Tabloda sığmayan (sonu "…" ile kısalan ya da satırdan taşan) metni, hücreye TIKLAYINCA tam olarak gösterir.

Uzun cihaz adı, marka/model, oda adı gibi metinler sütuna sığmadığında kesiliyordu; tam metni görmenin yolu yoktu. Artık kısalmış
bir hücreye tıklanınca fare imlecinin yanında küçük bir kart açılır (üstte sütun adı, altında tam metin). Karttan dışarı tıklanınca
ya da Esc ile kapanır. Metin seçilip kopyalanabilir.
Sığan metinlerde, hücre bileşeni (rozet, düğme) içeren hücrelerde ve başlıklarda bir şey olmaz. Çift tıklama (kaydı açma) bozulmaz:
kart, çift tıklama süresi dolunca ve ikinci tıklama gelmediyse açılır.
Ayrıca kısalmış bir hücrenin üzerinde fare bekleyince tam metin ipucu (tooltip) olarak da görünür; hücrenin kendi ipucu varsa ona dokunulmaz.
`uygulamaya_kur()` uygulama başlarken bir kez çağrılır (ok_tuslari / donem_ipucu ile aynı yöntem); tüm tablolar kapsanır.
"""
import re

import shiboken6
from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QTableView, QToolTip, QVBoxLayout, QWidget

EN_GENIS = 460                    # kartın en geniş hali (px); daha uzun metin satırlara bölünür
VARSAYILAN_YATAY_DOLGU = 16       # hücre stil sayfasında dolgu yoksa sağ+sol toplamı
VARSAYILAN_DIKEY_DOLGU = 12
TOLERANS = 2                      # yazı tipi yuvarlama farkları için pay (px)

KART_STILI = """
    QFrame#tamMetinKarti { background: white; border: 1px solid #C7D9FB; border-radius: 10px; }
    QLabel#tamMetinSutun { color: #6B7FA8; font-size: 11px; font-weight: 800; background: transparent; }
    QLabel#tamMetinYazi { color: #0F2552; font-size: 14px; font-weight: 600; background: transparent; }
"""

_DOLGU = re.compile(r"::item\s*\{[^}]*?padding:\s*(\d+)px(?:\s+(\d+)px)?")


def _canli(nesne):
    return nesne is not None and shiboken6.isValid(nesne)


def _dolgular(gorunum):
    """(yatay toplam, dikey toplam): tablonun `::item { padding: dikey yatay }` kuralından; yoksa varsayılan."""
    eslesme = _DOLGU.search(gorunum.styleSheet() or "")
    if not eslesme:
        return VARSAYILAN_YATAY_DOLGU, VARSAYILAN_DIKEY_DOLGU
    dikey = int(eslesme.group(1))
    yatay = int(eslesme.group(2)) if eslesme.group(2) else dikey
    return 2 * yatay, 2 * dikey


def kesilmis_metin(gorunum, indeks):
    """Hücrenin metni sütuna/satıra sığmıyorsa tam metni, sığıyorsa (ya da hücrede metin yoksa) None döndürür."""
    if not indeks.isValid() or gorunum.indexWidget(indeks) is not None:
        return None
    metin = indeks.data(Qt.DisplayRole)
    if metin is None or not str(metin).strip():
        return None
    metin = str(metin)
    yazi = indeks.data(Qt.FontRole)
    olcu = QFontMetrics(yazi if yazi is not None else gorunum.font())
    yatay, dikey = _dolgular(gorunum)
    genislik = max(gorunum.columnWidth(indeks.column()) - yatay, 1)
    if gorunum.wordWrap():
        kutu = olcu.boundingRect(QRect(0, 0, genislik, 100000), int(Qt.TextWordWrap), metin)
        sigar = kutu.height() <= gorunum.rowHeight(indeks.row()) - dikey + TOLERANS
    else:
        sigar = olcu.horizontalAdvance(metin) <= genislik
    return None if sigar else metin


def sutun_adi(gorunum, sutun):
    ust = getattr(gorunum, "horizontalHeaderItem", None)
    if ust is not None:
        oge = ust(sutun)
        if oge is not None and oge.text().strip():
            return oge.text().strip()
    return ""


class TamMetinKarti(QFrame):
    """Fare imlecinin yanında açılan, tam metni gösteren küçük kart (dışarı tıklayınca kapanır)."""

    def __init__(self, metin, sutun=""):
        super().__init__(None, Qt.Popup | Qt.FramelessWindowHint)
        self.setObjectName("tamMetinKarti")
        self.setStyleSheet(KART_STILI)
        yerlesim = QVBoxLayout(self)
        yerlesim.setContentsMargins(14, 10, 14, 12)
        yerlesim.setSpacing(4)
        if sutun:
            baslik = QLabel(sutun)
            baslik.setObjectName("tamMetinSutun")
            yerlesim.addWidget(baslik)
        self.yazi = QLabel(metin)
        self.yazi.setObjectName("tamMetinYazi")
        self.yazi.setWordWrap(True)
        self.yazi.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.yazi.setMaximumWidth(EN_GENIS)
        yerlesim.addWidget(self.yazi)
        self.setMaximumWidth(EN_GENIS + 28)

    def keyPressEvent(self, olay):
        if olay.key() == Qt.Key_Escape:
            self.close()
            return
        super().keyPressEvent(olay)

    def goster(self, genel_nokta):
        self.adjustSize()
        konum = genel_nokta + QPoint(0, 18)
        ekran = QApplication.screenAt(genel_nokta) or QApplication.primaryScreen()
        if ekran is not None:
            alan = ekran.availableGeometry()
            konum.setX(max(alan.left() + 4, min(konum.x(), alan.right() - self.width() - 4)))
            if konum.y() + self.height() > alan.bottom() - 4:                       # alta sığmıyorsa imlecin üstüne aç
                konum.setY(max(alan.top() + 4, genel_nokta.y() - self.height() - 10))
        self.move(konum)
        self.show()


_acik_kart = None


def acik_kart():
    """Şu an açık olan kart (yoksa None)."""
    return _acik_kart if _canli(_acik_kart) and _acik_kart.isVisible() else None


def karti_goster(metin, sutun, genel_nokta):
    global _acik_kart
    if _canli(_acik_kart):
        _acik_kart.close()
    _acik_kart = TamMetinKarti(metin, sutun)
    _acik_kart.setAttribute(Qt.WA_DeleteOnClose, True)
    _acik_kart.goster(genel_nokta)
    return _acik_kart


def ipucu_isle(nesne, olay):
    """Genel ipucu susturucusu (client/ipucu_kapat.py) tarafından çağrılır: nesne bir tablonun içerik alanıysa ve hücre metni
    "…" ile kısalmışsa tam metni ipucu olarak gösterir. Hücrenin kendi ipucu varsa ya da metin sığıyorsa hiçbir şey göstermez."""
    gorunum = _TamMetinSuzgeci._gorunum(nesne)
    if gorunum is None:
        return False
    indeks = gorunum.indexAt(olay.pos())
    if not indeks.isValid() or indeks.data(Qt.ToolTipRole):
        return False
    metin = kesilmis_metin(gorunum, indeks)
    if metin is None:
        return False
    QToolTip.showText(olay.globalPos(), metin, gorunum.viewport())
    return True


class _TamMetinSuzgeci(QObject):
    def __init__(self):
        super().__init__()
        self._zamanlayici = QTimer(self)
        self._zamanlayici.setSingleShot(True)
        self._zamanlayici.timeout.connect(self._ac)
        self._bekleyen = None
        self._cift_tiklandi = False

    @staticmethod
    def _gorunum(nesne):
        """`nesne` bir TABLONUN (QTableView/QTableWidget) içerik alanıysa o tabloyu, değilse None döndürür.

        Liste ve ağaç görünümleri (açılır kutuların listesi, QListWidget) sütun genişliği/satır yüksekliği olmadığı için kapsam dışıdır."""
        if isinstance(nesne, QWidget):
            gorunum = nesne.parentWidget()
            if isinstance(gorunum, QTableView) and gorunum.viewport() is nesne:
                return gorunum
        return None

    def eventFilter(self, nesne, olay):
        tur = olay.type()
        if tur not in (QEvent.MouseButtonDblClick, QEvent.MouseButtonRelease, QEvent.MouseButtonPress):
            return False
        gorunum = self._gorunum(nesne)
        if gorunum is None:
            return False
        if tur == QEvent.MouseButtonDblClick:
            self._zamanlayici.stop()
            self._bekleyen = None
            self._cift_tiklandi = True               # çift tıklamanın ikinci bırakma olayı yeni bir kart açmasın
        elif tur == QEvent.MouseButtonPress:
            self._zamanlayici.stop()                  # yeni tıklama başladı: önceki hücrenin bekleyen kartı iptal
        elif olay.button() == Qt.LeftButton:
            if self._cift_tiklandi:
                self._cift_tiklandi = False
            else:
                self._planla(gorunum, olay.position().toPoint(), olay.globalPosition().toPoint())
        return False

    def _planla(self, gorunum, nokta, genel):
        indeks = gorunum.indexAt(nokta)
        metin = kesilmis_metin(gorunum, indeks)
        if metin is None:
            self._bekleyen = None
            return
        self._bekleyen = (gorunum, sutun_adi(gorunum, indeks.column()), metin, genel)
        self._zamanlayici.start(QApplication.doubleClickInterval() + 40)

    def _ac(self):
        bekleyen, self._bekleyen = self._bekleyen, None
        if bekleyen is None or not _canli(bekleyen[0]) or not bekleyen[0].isVisible():
            return
        _gorunum, sutun, metin, genel = bekleyen
        karti_goster(metin, sutun, genel)


_SUZGEC = _TamMetinSuzgeci()


def uygulamaya_kur():
    uygulama = QApplication.instance()
    if uygulama is not None:
        uygulama.installEventFilter(_SUZGEC)
