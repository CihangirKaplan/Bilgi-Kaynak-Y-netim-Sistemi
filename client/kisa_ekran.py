"""Kısa ekranlar (ör. 768 piksellik monitörler) için ortak yardımcılar.

Liste sayfalarında üstteki bölümler (başlık, süzgeçler, dört özet kartı) tabloya çok az yer bırakıyordu. Çalışma alanı bu yüksekliğin
altına inince sayfalar kompakt düzene geçer; uzun ekranda eski görünüm korunur.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QBoxLayout, QFrame, QScrollArea, QVBoxLayout, QWidget

KOMPAKT_ESIK = 700          # çalışma alanı yüksekliği (piksel): bunun altı kompakt


def kaydirmali_icerik(sayfa, ad="sayfaIcerigi"):
    """Sayfanın içeriğini, yalnızca sığmadığında kayan bir alana koyar ve içerik bileşenini döndürür.

    Ekran çok kısaysa bölümler üst üste binmek yerine sayfa kayar; yeterli ekranda kaydırma çubuğu çıkmaz."""
    dis = QVBoxLayout(sayfa)
    dis.setContentsMargins(0, 0, 0, 0)
    kaydirma = QScrollArea()
    kaydirma.setWidgetResizable(True)
    kaydirma.setFrameShape(QFrame.NoFrame)
    kaydirma.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    kaydirma.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollArea > QWidget > QWidget { background: transparent; }")
    icerik = QWidget()
    icerik.setObjectName(ad)
    kaydirma.setWidget(icerik)
    dis.addWidget(kaydirma)
    return icerik, kaydirma


def ozet_kartlarini_kompakt(kartlar, degerler, renkler, kompakt):
    """Özet kartları kaybolmaz: kompakt modda ince tek satıra iner (etiket solda, değer yanında, küçük yazı).

    kartlar: kart bileşenleri; degerler: {anahtar: değer etiketi}; renkler: {anahtar: renk}; üçü de aynı sırada."""
    for kart, anahtar in zip(kartlar, renkler):
        renk = renkler[anahtar]
        yatay = kart.layout()                                    # [renkli şerit] [etiket + değer]
        yatay.setContentsMargins(*((12, 6, 14, 6) if kompakt else (16, 14, 18, 14)))
        yatay.setSpacing(10 if kompakt else 14)
        dikey = yatay.itemAt(1).layout()
        dikey.setDirection(QBoxLayout.LeftToRight if kompakt else QBoxLayout.TopToBottom)
        dikey.setSpacing(10 if kompakt else 2)
        degerler[anahtar].setStyleSheet(
            f"QLabel#ozetDeger {{ color: {renk}; font-size: 20px; }}" if kompakt else f"QLabel#ozetDeger {{ color: {renk}; }}"
        )
