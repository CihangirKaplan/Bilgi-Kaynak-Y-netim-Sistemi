"""Cihaz hücresi ("KOD · Ad", iki satırlı) seçili satırda okunur kalır.

Hata (canlı doğrulama, 30.11.2026): tablolarda seçili satırın zemini açık mavi (#EEF4FF) iken hücre temsilcisi yazıyı paletin "vurgu yazısı"
(beyaz) rengiyle çiziyordu; cihaz adı ve kodu zeminde kayboluyordu. Ana panel, Cihaz Rezervasyonları, bakım, kalibrasyon, arıza ve rapor
sayfalarının hepsi bu temsilciyi kullanır.
"""
import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionViewItem, QTableWidgetItem

from client.tablo_tasarimi import CihazHucresiDelegate, TABLO_STIL, cihaz_hucresi_uygula, tablo_olustur


def _tablo(stil=None):
    tablo = tablo_olustur(["SAAT", "CİHAZ"])
    if stil is not None:
        tablo.setStyleSheet(stil)
    cihaz_hucresi_uygula(tablo, 1)
    tablo.setRowCount(2)
    for satir, (saat, cihaz) in enumerate([("12:00", "SEC-TEST-01 · SEC Test Cihazı"), ("14:00", "EEG-02 · EEG Seti")]):
        tablo.setItem(satir, 0, QTableWidgetItem(saat))
        tablo.setItem(satir, 1, QTableWidgetItem(cihaz))
    tablo.resize(600, 220)
    tablo.show()
    QApplication.processEvents()
    return tablo


def _en_koyu_yazi(tablo, satir):
    """Cihaz hücresinin görüntüsündeki en koyu pikselin parlaklığı (0 koyu .. 255 beyaz). Yazı koyuysa küçük, zemin renginde ya da beyazsa büyük."""
    goruntu = tablo.viewport().grab().toImage()
    kutu = tablo.visualRect(tablo.model().index(satir, 1))
    en_koyu = 255
    for y in range(kutu.top() + 4, kutu.bottom() - 4):
        for x in range(kutu.left() + 8, kutu.right() - 8):
            en_koyu = min(en_koyu, QColor(goruntu.pixel(x, y)).lightness())
    return en_koyu


def test_secili_satirda_cihaz_yazisi_koyu_kalir(tkys_qapplication):
    tablo = _tablo()
    tablo.selectRow(0)
    QApplication.processEvents()
    assert _en_koyu_yazi(tablo, 0) < 120, "seçili satırda cihaz yazısı zeminde kayboluyor (beyaz yazı)"
    assert _en_koyu_yazi(tablo, 1) < 120                      # seçili olmayan satır (karşılaştırma)


def test_secili_yazi_rengi_tablonun_kuralindan_alinir(tkys_qapplication):
    class Stil:
        def __init__(self, metin): self.metin = metin
        def styleSheet(self): return self.metin
    palet = QApplication.palette()
    assert CihazHucresiDelegate.secili_yazi_rengi(Stil(TABLO_STIL), palet) == QColor("#0F2552")
    assert CihazHucresiDelegate.secili_yazi_rengi(Stil("QTableWidget::item:selected { background: #123456; color: #FFF; }"), palet) == QColor("#FFFFFF")
    # background-color ya da selection-color yazı rengi sayılmaz
    assert CihazHucresiDelegate.secili_yazi_rengi(Stil("QTableWidget::item:selected { background-color: #112233; }"), palet) == palet.highlightedText().color()


def test_kural_yoksa_palet_vurgu_yazisi_kullanilir(tkys_qapplication):
    class Stil:
        def styleSheet(self): return "QTableWidget { color: #000000; }"
    palet = QApplication.palette()
    assert CihazHucresiDelegate.secili_yazi_rengi(Stil(), palet) == palet.highlightedText().color()
    assert CihazHucresiDelegate.secili_yazi_rengi(None, palet) == palet.highlightedText().color()


def test_koyu_zeminli_tabloda_secili_yazi_acik_kalir(tkys_qapplication):
    """Koyu seçim zemini kullanan bir tablo bozulmasın: kural açık yazı veriyorsa yazı açık (beyaz) çizilir."""
    koyu = TABLO_STIL.replace("QTableWidget::item:selected { background: #EEF4FF; color: #0F2552; }",
                              "QTableWidget::item:selected { background: #1E3A8A; color: #FFFFFF; }")
    tablo = _tablo(koyu)
    tablo.selectRow(0)
    QApplication.processEvents()
    goruntu = tablo.viewport().grab().toImage()
    kutu = tablo.visualRect(tablo.model().index(0, 1))
    en_acik = max(QColor(goruntu.pixel(x, y)).lightness()
                  for y in range(kutu.top() + 4, kutu.bottom() - 4) for x in range(kutu.left() + 8, kutu.right() - 8))
    assert en_acik > 200
