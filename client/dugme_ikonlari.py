"""TKYS - Düğmelerdeki emoji/simge önekleri yerine tutarlı çizgi ikonlar.

Düğme yazıları "＋  Yeni Randevu", "🗑️ Faaliyet Sil", "⟳  Yenile" gibi bir simgeyle başlıyordu; renkli emojiler her bilgisayarda farklı ve çirkin
görünüyor, düz simgeler ise yan menüdeki çizgi ikonlarla uyumsuzdu. Burada baştaki simge, yan menüyle aynı ikon kaydındaki (tkys_sidebar_refined.PATHS)
çizgi ikonla değiştirilir ve yazıdan çıkarılır. Dönüştürme uygulama genelinde, düğme ilk gösterildiğinde otomatik yapılır (sayfa sayfa kod gerekmez);
sonradan yazısı değişen düğmelerde `ikonlu_dugme_yap` elle çağrılır.
"""
from PySide6.QtCore import QEvent, QObject, QSize
from PySide6.QtGui import QIcon, QPalette
from PySide6.QtWidgets import QApplication, QPushButton

from client.ikon_kutusu import ikon_pixmap

IKON_BOYUTU = 16
SIMGE_OZELLIGI = "tkysSimge"
PASIF_RENK = "#94A3B8"
TEHLIKELI_IKONLAR = frozenset({"trash", "close"})          # silme / iptal / pasife alma: koyu gri-lacivert "tehlike" düğmesi

# Baştaki simge -> ikon adı
SIMGE_IKONLARI = {
    "＋": "plus", "+": "plus", "✎": "pencil", "✕": "close", "⏸": "pause", "🔁": "repeat", "🏠": "home", "🔑": "key", "🏢": "building",
    "📋": "list", "🗑": "trash", "🗑️": "trash", "✓": "check", "✔": "check", "⟳": "refresh", "↻": "refresh", "⟲": "refresh", "↶": "undo",
    "🔎": "search", "⬇": "download", "ⓘ": "info", "←": "arrow-left", "◀": "arrow-left",
}
# Aynı simgeyi paylaşan düğmelerde yazıya bakarak daha uygun ikon seçilir
YAZI_IKONLARI = (("Oda Yetkileri", "door"), ("Tekrarlı", "repeat"), ("Önceki", "arrow-left"))


def simge_ve_yazi(metin):
    """("＋", "Yeni Randevu") gibi baştaki simgeyi ve geri kalan yazıyı ayırır; tanınan simge yoksa (None, metin)."""
    temiz = (metin or "").strip()
    if not temiz:
        return None, metin
    ilk, _, kalan = temiz.partition(" ")
    for aday in (ilk, temiz[:2], temiz[:1]):
        if aday in SIMGE_IKONLARI:
            return aday, temiz[len(aday):].strip()
    return None, metin


def ikon_adi(simge, yazi):
    for parca, ad in YAZI_IKONLARI:
        if parca in yazi and simge in ("🏠", "⟳", "↻", "←", "◀"):
            return ad
    return SIMGE_IKONLARI[simge]


def ikonu_olustur(ad, renk):
    ikon = QIcon()
    ikon.addPixmap(ikon_pixmap(ad, renk, IKON_BOYUTU), QIcon.Normal)
    ikon.addPixmap(ikon_pixmap(ad, PASIF_RENK, IKON_BOYUTU), QIcon.Disabled)
    return ikon


def ikonlu_dugme_yap(dugme):
    """Düğmenin yazısı tanınan bir simgeyle başlıyorsa simgeyi çizgi ikona çevirir. Çevrilen ikon adını (yoksa None) döndürür."""
    simge, yazi = simge_ve_yazi(dugme.text())
    if simge is None or not yazi:
        return None
    ad = ikon_adi(simge, yazi)
    renk = dugme.palette().color(QPalette.ButtonText).name()      # stil sayfasındaki yazı rengi (açık zeminde koyu, mavi düğmede beyaz)
    dugme.setText(yazi)
    dugme.setProperty(SIMGE_OZELLIGI, simge)                       # özgün simge saklanır: kısayollar ("＋ Yeni ..." düğmesine Ctrl+N) yazıya değil buna bakar
    dugme.setIcon(ikonu_olustur(ad, renk))
    dugme.setIconSize(QSize(IKON_BOYUTU, IKON_BOYUTU))
    return ad


class DugmeIkonSuzgeci(QObject):
    """Gösterilen her QPushButton'un baştaki simgesini çizgi ikona çevirir."""

    def eventFilter(self, nesne, olay):
        if olay.type() == QEvent.Show and isinstance(nesne, QPushButton):
            ikonlu_dugme_yap(nesne)
        return False


_SUZGEC = DugmeIkonSuzgeci()


def uygulamaya_kur():
    uygulama = QApplication.instance()
    if uygulama is not None:
        uygulama.installEventFilter(_SUZGEC)


def tehlike_stili_ayarla(dugme, tehlikeli, normal="aksiyon", tehlike="aksiyonTehlike"):
    """Düğmeyi silme/iptal türü (koyu gri-lacivert) ya da normal (mavi) stile alır ve stili yeniler."""
    ad = tehlike if tehlikeli else normal
    if dugme.objectName() != ad:
        dugme.setObjectName(ad)
        dugme.style().unpolish(dugme)
        dugme.style().polish(dugme)


def etiket_tehlikeli_mi(etiket):
    """Menü etiketi ("🗑️ Faaliyet Sil", "✕  Randevu İptal Et") silme/iptal/pasife alma türünde mi?"""
    simge, yazi = simge_ve_yazi(etiket)
    return simge is not None and ikon_adi(simge, yazi) in TEHLIKELI_IKONLAR
