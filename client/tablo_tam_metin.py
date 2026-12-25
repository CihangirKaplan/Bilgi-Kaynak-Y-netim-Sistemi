"""Tabloda sığmayan (sonu "…" ile kısalan ya da satırdan taşan) metni, hücrenin üzerinde fare bekleyince ipucu olarak gösterir.

Uzun cihaz adı, marka/model, oda adı gibi metinler sütuna sığmadığında kesilir; tam metin ipucu kutusunda görünür. Sığan metinlerde,
hücre bileşeni (rozet, düğme) içeren hücrelerde ve başlıklarda bir şey gösterilmez.
Hücrenin kendi ipucu kesilen metni de içeriyorsa (ör. ad + numara) o daha ayrıntılı ipucu gösterilir. Tıklayınca açılan bir kart yoktur.
`ipucu_isle` genel ipucu susturucusundan (client/ipucu_kapat.py) çağrılır; ayrıca bir kurulum gerekmez. Yalnız tablolar (QTableView) kapsanır.
"""
import re

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import QStyle, QTableView, QToolTip, QWidget

VARSAYILAN_YATAY_DOLGU = 16       # hücre stil sayfasında dolgu yoksa sağ+sol toplamı
VARSAYILAN_DIKEY_DOLGU = 12
TOLERANS = 2                      # yazı tipi yuvarlama farkları için pay (px)

_DOLGU = re.compile(r"::item\s*\{[^}]*?padding:\s*(\d+)px(?:\s+(\d+)px)?")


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
    # Hücreye yalnız "kalın" gibi bir özellik verilmişse boyut ve yazı ailesi tablonunkidir (ekranda böyle çizilir).
    olcu = QFontMetrics(QFont(yazi).resolve(gorunum.font()) if yazi is not None else gorunum.font())
    yatay, dikey = _dolgular(gorunum)
    ic_bosluk = 2 * (gorunum.style().pixelMetric(QStyle.PM_FocusFrameHMargin, None, gorunum) + 1)   # Qt metni bu kadar daha dar çizer
    genislik = max(gorunum.columnWidth(indeks.column()) - yatay - ic_bosluk, 1)
    if gorunum.wordWrap():
        kutu = olcu.boundingRect(QRect(0, 0, genislik, 100000), int(Qt.TextWordWrap), metin)
        # Boşluksuz uzun ad (kullanıcı adı gibi) alt satıra bölünemez: yüksekliği sığar ama yana taşıp "…" olur.
        sigar = kutu.height() <= gorunum.rowHeight(indeks.row()) - dikey + TOLERANS and kutu.width() <= genislik + TOLERANS
    else:
        sigar = olcu.horizontalAdvance(metin) <= genislik
    return None if sigar else metin


def ipucu_isle(nesne, olay):
    """Genel ipucu susturucusu (client/ipucu_kapat.py) tarafından çağrılır: nesne bir tablonun içerik alanıysa ve hücre metni
    "…" ile kısalmışsa tam metni ipucu olarak gösterir. Metin sığıyorsa (hücrenin kendi ipucu olsa da) hiçbir şey göstermez."""
    gorunum = _gorunum(nesne)
    if gorunum is None:
        return False
    indeks = gorunum.indexAt(olay.pos())
    if not indeks.isValid():
        return False
    metin = kesilmis_metin(gorunum, indeks)
    if metin is None:
        return False
    ozel = str(indeks.data(Qt.ToolTipRole) or "")
    if metin.strip() in ozel:
        metin = ozel
    QToolTip.showText(olay.globalPos(), metin, gorunum.viewport())
    return True


def _gorunum(nesne):
    """`nesne` bir TABLONUN (QTableView/QTableWidget) içerik alanıysa o tabloyu, değilse None döndürür.

    Liste ve ağaç görünümleri sütun genişliği/satır yüksekliği olmadığı için kapsam dışıdır."""
    if isinstance(nesne, QWidget):
        gorunum = nesne.parentWidget()
        if isinstance(gorunum, QTableView) and gorunum.viewport() is nesne:
            return gorunum
    return None
