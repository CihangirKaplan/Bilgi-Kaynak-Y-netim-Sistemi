"""Dönem açılır listelerinde her seçeneğin yanına kapsadığı tarihleri yazar.

"Bu Hafta", "Geçen Yıl" gibi seçeneklerin hangi günleri kapsadığı listeye bakınca belli olmuyordu. Liste açılınca her seçeneğin sağında,
o sayfanın kendi hesapladığı aralık gri yazıyla görünür (örn. "Bu Ay   1 – 31 Aralık 2026", "Bugün   24 Aralık 2026").

Seçeneğin kendi metni değişmez (yalnızca açılan listede yanına yazı çizilir): sayfaların `currentText() == "Bu Ay"` gibi kontrolleri
aynen çalışır. Aralık her sayfanın kendi dönem hesabından (aralik_bul) alınır; böylece yazılan tarih süzülen tarihle hep aynıdır.
"""
import inspect
import weakref
from datetime import date

from PySide6.QtCore import QDate, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics
from PySide6.QtWidgets import QStyle, QStyledItemDelegate

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
TUM_KAYITLAR = "tüm kayıtlar"
KENDINIZ_SECIN = "başlangıç ve bitişi seçin"
GUN_SAATLERI = "00.00–23.59"          # "Bugün" takvim günüdür (son 24 saat değil)
SECILI_YAZI_RENGI = QColor("#DBEAFE")
ARALIK_BOSLUGU = 28          # seçenek metni ile tarih yazısı arasındaki en az boşluk (px)
SAG_BOSLUK = 12


def _tarih(deger):
    """QDate / date / None -> date ya da None."""
    if deger is None:
        return None
    if isinstance(deger, QDate):
        return deger.toPython() if deger.isValid() else None
    if isinstance(deger, date):
        return deger
    return None


def aralik_metni(bas, bit):
    """(başlangıç, bitiş) -> okunur Türkçe aralık. Aynı gün: "24 Aralık 2026"; aynı ay: "1 – 31 Aralık 2026";
    aynı yıl: "24 Eylül – 24 Aralık 2026"; farklı yıl: "24 Aralık 2025 – 24 Aralık 2026"."""
    bas, bit = _tarih(bas), _tarih(bit)
    if bas is None or bit is None:
        return ""
    if bit < bas:
        bas, bit = bit, bas
    if bas == bit:
        return f"{bas.day} {AYLAR[bas.month - 1]} {bas.year}"
    if (bas.year, bas.month) == (bit.year, bit.month):
        return f"{bas.day} – {bit.day} {AYLAR[bit.month - 1]} {bit.year}"
    if bas.year == bit.year:
        return f"{bas.day} {AYLAR[bas.month - 1]} – {bit.day} {AYLAR[bit.month - 1]} {bit.year}"
    return f"{bas.day} {AYLAR[bas.month - 1]} {bas.year} – {bit.day} {AYLAR[bit.month - 1]} {bit.year}"


def secenek_aciklamasi(metin, aralik_bul):
    """Bir seçeneğin yanına yazılacak metin. aralik_bul(metin) -> (bas, bit) ya da None."""
    sade = (metin or "").strip().casefold()
    if sade in ("tümü", "tüm tarihler"):
        return TUM_KAYITLAR
    if sade in ("tarih aralığı", "özel aralık"):
        return KENDINIZ_SECIN
    try:
        aralik = aralik_bul(metin)
    except Exception:
        return ""
    if not aralik:
        return ""
    yazi = aralik_metni(*aralik)
    if yazi and sade == "bugün":
        return f"{yazi}, {GUN_SAATLERI}"
    return yazi


def _zayif(aralik_bul):
    """Sayfanın yöntemi verilmişse zayıf başvuruyla tutar: açılır liste sayfayı geri tutup bellekten silinmesini engellemesin."""
    if not inspect.ismethod(aralik_bul):
        return aralik_bul
    yontem = weakref.WeakMethod(aralik_bul)

    def cagir(metin):
        hedef = yontem()
        return hedef(metin) if hedef is not None else None

    return cagir


class DonemTarihDelegesi(QStyledItemDelegate):
    """Açılan listede seçeneği her zamanki gibi çizer; kapsadığı tarihleri yalnız üzerine gelinen (vurgulanan) satırın sağına yazar."""

    def __init__(self, aralik_bul, parent=None):
        super().__init__(parent)
        self._aralik_bul = aralik_bul

    def aciklama(self, index):
        return secenek_aciklamasi(index.data(Qt.DisplayRole), self._aralik_bul)

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        secili = bool(option.state & QStyle.State_Selected)       # fare ya da ok tuşuyla üzerine gelinen satır
        ek = self.aciklama(index) if secili else ""
        if not ek:                                                # diğer satırlarda yalnız seçenek adı: liste sade kalır
            return
        painter.save()
        yazi = option.font
        painter.setFont(yazi)
        painter.setPen(SECILI_YAZI_RENGI)
        alan = option.rect.adjusted(0, 0, -SAG_BOSLUK, 0)
        painter.drawText(alan, Qt.AlignRight | Qt.AlignVCenter, ek)
        painter.restore()

    def sizeHint(self, option, index):
        boyut = super().sizeHint(option, index)
        ek = self.aciklama(index)
        if not ek:
            return boyut
        genislik = QFontMetrics(option.font).horizontalAdvance(ek) + ARALIK_BOSLUGU + SAG_BOSLUK
        return QSize(boyut.width() + genislik, boyut.height())


def donem_listesine_tarih_ekle(kutu, aralik_bul):
    """`kutu` (dönem QComboBox'ı) açılınca her seçeneğin yanında tarihleri gösterir. aralik_bul(seçenek metni) -> (bas, bit) | None:
    sayfanın kendi dönem hesabı (seçili öğeden bağımsız, verilen metne göre). Delegeyi döndürür."""
    aralik_bul = _zayif(aralik_bul)
    delege = DonemTarihDelegesi(aralik_bul, kutu)
    kutu.setItemDelegate(delege)
    gorunum = kutu.view()
    olcu = QFontMetrics(kutu.font())
    en_genis = 0
    for i in range(kutu.count()):
        metin = kutu.itemText(i)
        ek = secenek_aciklamasi(metin, aralik_bul)
        en_genis = max(en_genis, olcu.horizontalAdvance(metin) + olcu.horizontalAdvance(ek) + ARALIK_BOSLUGU + SAG_BOSLUK + 40)
    if en_genis:
        gorunum.setMinimumWidth(en_genis)
    return delege
