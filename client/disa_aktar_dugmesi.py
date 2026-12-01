"""TKYS - Ortak "Dışa Aktar" düğmesi: bütün liste ve rapor sayfalarında aynı görünüm.

Beyaz zemin, yumuşak pembe çerçeve, koyu pembe yazı ve çizgi "indir" ikonu; üzerine gelince çok açık pembe dolgu; etkin değilken gri
(rapor henüz getirilmemişken). Renkler tek yerden (aşağıdaki sabitler) değişir. Düğmeye basınca Excel ya da PDF seçilir (rapor_cikti.bicim_sec).
"""
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QPushButton

from client.ikon_kutusu import ikon_pixmap

YAZI_RENGI = "#BE185D"          # koyu pembe: yazı ve ikon (açık zeminde okunaklı)
CERCEVE_RENGI = "#F9A8D4"       # yumuşak pembe çerçeve
UZERINDE_ZEMIN = "#FDF2F8"      # fare üzerindeyken çok açık pembe
UZERINDE_CERCEVE = "#F472B6"
BASILI_ZEMIN = "#FCE7F3"
PASIF_YAZI, PASIF_ZEMIN, PASIF_CERCEVE = "#94A3B8", "#F1F5F9", "#E2E8F0"

VARSAYILAN_IPUCU = "Ekranda görünen kayıtları Excel (.xlsx) ya da PDF olarak kaydet"
DUGME_ADI = "disaAktarDugmesi"

STIL = (
    f"QPushButton#{DUGME_ADI} {{ background: white; color: {YAZI_RENGI}; border: 1.5px solid {CERCEVE_RENGI}; border-radius: 10px; "
    "padding: 0 18px; font-size: 13px; font-weight: 800; } "
    f"QPushButton#{DUGME_ADI}:hover {{ background: {UZERINDE_ZEMIN}; border-color: {UZERINDE_CERCEVE}; }} "
    f"QPushButton#{DUGME_ADI}:pressed {{ background: {BASILI_ZEMIN}; }} "
    f"QPushButton#{DUGME_ADI}:disabled {{ background: {PASIF_ZEMIN}; color: {PASIF_YAZI}; border-color: {PASIF_CERCEVE}; }}"
)


def _ikon():
    ikon = QIcon()
    ikon.addPixmap(ikon_pixmap("download", YAZI_RENGI, 18), QIcon.Normal)
    ikon.addPixmap(ikon_pixmap("download", PASIF_YAZI, 18), QIcon.Disabled)
    return ikon


def disa_aktar_dugmesi_olustur(tikla=None, ipucu=VARSAYILAN_IPUCU, pasif=False, yukseklik=40, min_genislik=None):
    """Ortak 'Dışa Aktar' düğmesi. `tikla` (tercihen bir ekranın yöntemi; lambda verilmemeli) verilirse tıklanınca çağrılır; `pasif=True` raporlarda rapor gelene dek etkin değildir."""
    dugme = QPushButton("Dışa Aktar")
    dugme.setObjectName(DUGME_ADI)
    dugme.setIcon(_ikon())
    dugme.setIconSize(QSize(18, 18))
    dugme.setToolTip(ipucu)
    dugme.setCursor(Qt.PointingHandCursor)
    dugme.setStyleSheet(STIL)
    if yukseklik:
        dugme.setMinimumHeight(yukseklik)
    if min_genislik:
        dugme.setMinimumWidth(min_genislik)
    dugme.setEnabled(not pasif)
    if tikla is not None:
        # Doğrudan bağlanır: sarmalayan bir lambda sayfayı (ekranı) güçlü şekilde tutar; program kapanırken PySide iç içe lambda'ları yok ederken
        # aynı pencere yeniden yok edilmeye çalışılıp bellek bozulabiliyordu. `tikla` bir yöntemse Qt alıcıyı zayıf bağlar.
        dugme.clicked.connect(tikla)
    return dugme
