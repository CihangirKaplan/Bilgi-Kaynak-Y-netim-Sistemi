"""Kopyalama: tabloda Ctrl+C / sağ tık menüsü, düz yazıların fareyle seçilebilmesi (tıklanabilir alanlara dokunulmaz)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QContextMenuEvent, QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QPushButton, QTableWidgetItem, QVBoxLayout, QWidget

from client import kopyalama
from client.tablo_tasarimi import tablo_olustur


@pytest.fixture
def uygulama():
    app = QApplication.instance() or QApplication([])
    kopyalama.uygulamaya_kur()
    yield app
    app.removeEventFilter(kopyalama._SUZGEC)
    QGuiApplication.clipboard().clear()


def _tablo(uygulama):
    tablo = tablo_olustur(["ADI", "KOD"])
    tablo.setRowCount(3)
    for satir, (ad, kod) in enumerate([("Ayşe\tYılmaz", "A1"), ("Burak", "B2"), ("Ceren\nKaya", "C3")]):
        tablo.setItem(satir, 0, QTableWidgetItem(ad))
        tablo.setItem(satir, 1, QTableWidgetItem(kod))
    tablo.resize(400, 250)
    tablo.show()
    QTest.qWaitForWindowExposed(tablo)
    return tablo


def _ctrl_c(tablo):
    QTest.keyClick(tablo, Qt.Key_C, Qt.ControlModifier)


def test_ctrl_c_tek_satir_seciliyken_yalniz_gecerli_hucreyi_kopyalar(uygulama):
    tablo = _tablo(uygulama)
    tablo.selectRow(1)
    tablo.setCurrentCell(1, 1)
    _ctrl_c(tablo)
    assert QGuiApplication.clipboard().text() == "B2"


def test_ctrl_c_birden_cok_satiri_satir_satir_kopyalar_ve_sekme_satir_sonu_bozmaz(uygulama):
    tablo = _tablo(uygulama)
    tablo.setSelectionMode(tablo.SelectionMode.ExtendedSelection)
    tablo.selectAll()
    _ctrl_c(tablo)
    assert QGuiApplication.clipboard().text() == "Ayşe Yılmaz\tA1\nBurak\tB2\nCeren Kaya\tC3"


def test_secim_yokken_ctrl_c_panoya_dokunmaz(uygulama):
    tablo = _tablo(uygulama)
    tablo.clearSelection()
    tablo.setCurrentIndex(tablo.model().index(-1, -1))
    QGuiApplication.clipboard().setText("eski")
    _ctrl_c(tablo)
    assert QGuiApplication.clipboard().text() == "eski"


def _sag_tik(tablo, satir, sutun):
    nokta = tablo.visualRect(tablo.model().index(satir, sutun)).center()
    kopyalama._acik_menu = None
    QApplication.sendEvent(tablo.viewport(), QContextMenuEvent(QContextMenuEvent.Mouse, nokta, tablo.viewport().mapToGlobal(nokta)))
    return kopyalama._acik_menu


def test_sag_tik_menusu_hucre_ve_satir_kopyalar(uygulama):
    tablo = _tablo(uygulama)
    menu = _sag_tik(tablo, 1, 1)
    eylemler = {e.text(): e for e in menu.actions()}
    assert set(eylemler) >= {"Hücreyi Kopyala", "Satırı Kopyala"}
    eylemler["Hücreyi Kopyala"].trigger()
    assert QGuiApplication.clipboard().text() == "B2"
    eylemler["Satırı Kopyala"].trigger()
    assert QGuiApplication.clipboard().text() == "Burak\tB2"
    menu.close()


def test_bos_alana_sag_tik_menu_acmaz(uygulama):
    tablo = _tablo(uygulama)
    kopyalama._acik_menu = None
    nokta = QPoint(5, tablo.viewport().height() - 2)
    QApplication.sendEvent(tablo.viewport(), QContextMenuEvent(QContextMenuEvent.Mouse, nokta, tablo.viewport().mapToGlobal(nokta)))
    assert kopyalama._acik_menu is None


def _goster(widget):
    widget.show()
    QTest.qWaitForWindowExposed(widget)
    return widget


def test_duz_yazi_fareyle_secilebilir_olur(uygulama):
    etiket = _goster(QLabel("Cihaz adı: EEG Seti"))
    assert etiket.textInteractionFlags() & Qt.TextSelectableByMouse


def test_dugme_icindeki_ve_tiklanabilir_kart_yazilari_secilebilir_olmaz(uygulama):
    class TiklanirKart(QFrame):
        def mousePressEvent(self, olay):
            super().mousePressEvent(olay)

    kart = TiklanirKart()
    ic = QLabel("Kart yazısı", kart)
    QVBoxLayout(kart).addWidget(ic)
    imlecli = QFrame()
    imlecli.setCursor(Qt.PointingHandCursor)
    imlecli_yazi = QLabel("El imleçli", imlecli)
    QVBoxLayout(imlecli).addWidget(imlecli_yazi)
    dugme = QPushButton()
    dugme_yazisi = QLabel("Düğme yazısı", dugme)
    baglantili = QLabel('<a href="x">bağlantı</a>')
    eslesen = QLabel("Ad:")
    alan = QLabel("alan")
    eslesen.setBuddy(alan)
    for parca in (kart, imlecli, dugme, baglantili, eslesen):
        _goster(parca)
    for etiket in (ic, imlecli_yazi, dugme_yazisi, baglantili, eslesen):
        assert not etiket.textInteractionFlags() & Qt.TextSelectableByMouse, etiket.text()


def test_alt_sinif_etiket_ve_bos_yazi_dokunulmaz(uygulama):
    class Ozel(QLabel):
        pass

    assert not _goster(Ozel("Özel etiket")).textInteractionFlags() & Qt.TextSelectableByMouse
    assert not _goster(QLabel("   ")).textInteractionFlags() & Qt.TextSelectableByMouse


def test_baslatici_dosyalari_kopyalamayi_kuruyor():
    from pathlib import Path
    kok = Path(__file__).resolve().parents[2]
    for dosya in ("client/login_ekrani.py", "paketleme/istemci_baslat.py"):
        assert "kopyalama.uygulamaya_kur()" in (kok / dosya).read_text(encoding="utf-8"), dosya
