"""Yukarı/Aşağı ok tuşları: tabloda satır değiştirir, seçilemeyen alanlarda kaydırır, kendi ok kullanan öğelere dokunmaz."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QLabel, QLineEdit, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from client import ok_tuslari
from client.tablo_tasarimi import tablo_olustur


@pytest.fixture
def uygulama():
    app = QApplication.instance() or QApplication([])
    ok_tuslari.uygulamaya_kur()
    yield app
    app.removeEventFilter(ok_tuslari._SUZGEC)


def _tablo(satir=30):
    tablo = tablo_olustur(["A", "B"])            # Qt.NoFocus + SingleSelection: gerçek ekranlardaki tablo
    tablo.setRowCount(satir)
    for r in range(satir):
        tablo.setItem(r, 0, QTableWidgetItem(f"a{r}"))
        tablo.setItem(r, 1, QTableWidgetItem(f"b{r}"))
    return tablo


def _tikla(widget, satir=None):
    hedef = widget.viewport() if hasattr(widget, "viewport") else widget
    nokta = QPoint(10, 10)
    if satir is not None:
        nokta = QPoint(10, widget.rowViewportPosition(satir) + 5)
    QTest.mouseClick(hedef, Qt.LeftButton, Qt.NoModifier, nokta)


def _sayfa(*cocuklar, boy=300):
    sayfa = QWidget()
    duzen = QVBoxLayout(sayfa)
    for c in cocuklar:
        duzen.addWidget(c)
    sayfa.resize(420, boy)
    sayfa.show()
    QApplication.processEvents()
    return sayfa


def _tus(widget, tus, kere=1):
    for _ in range(kere):
        QTest.keyClick(widget, tus)


def test_tabloda_asagi_yukari_secili_satiri_tasir(uygulama):
    tablo = _tablo()
    sayfa = _sayfa(tablo)
    _tikla(tablo, 2)
    assert tablo.currentRow() == 2
    _tus(sayfa, Qt.Key_Down)
    assert tablo.currentRow() == 3 and [i.row() for i in tablo.selectedIndexes()] == [3, 3]
    _tus(sayfa, Qt.Key_Down, 2)
    assert tablo.currentRow() == 5
    _tus(sayfa, Qt.Key_Up)
    assert tablo.currentRow() == 4


def test_tablo_ilk_ve_son_satirda_durur(uygulama):
    tablo = _tablo(5)
    sayfa = _sayfa(tablo)
    _tikla(tablo, 0)
    _tus(sayfa, Qt.Key_Up, 3)
    assert tablo.currentRow() == 0
    _tus(sayfa, Qt.Key_Down, 10)
    assert tablo.currentRow() == 4


def test_secim_yokken_asagi_ilk_satiri_secer(uygulama):
    tablo = _tablo()
    sayfa = _sayfa(tablo)
    _tikla(tablo)
    tablo.clearSelection()
    tablo.setCurrentCell(-1, -1)
    _tus(sayfa, Qt.Key_Down)
    assert tablo.currentRow() == 0


def test_secili_satir_gorunur_kalir(uygulama):
    tablo = _tablo(60)
    sayfa = _sayfa(tablo)
    _tikla(tablo, 0)
    _tus(sayfa, Qt.Key_Down, 40)
    assert tablo.currentRow() == 40
    assert tablo.verticalScrollBar().value() > 0
    assert tablo.visualRect(tablo.model().index(40, 0)).isValid() and tablo.viewport().rect().contains(tablo.visualRect(tablo.model().index(40, 0)).center())


def test_secilemeyen_tablo_kaydirilir(uygulama):
    tablo = _tablo(60)
    tablo.setSelectionMode(QAbstractItemView.NoSelection)
    sayfa = _sayfa(tablo)
    _tikla(tablo)
    _tus(sayfa, Qt.Key_Down, 3)
    assert tablo.verticalScrollBar().value() > 0
    _tus(sayfa, Qt.Key_Up, 10)
    assert tablo.verticalScrollBar().value() == 0


def test_kaydirma_alaninda_asagi_yukari_kaydirir(uygulama):
    icerik = QWidget()
    duzen = QVBoxLayout(icerik)
    for i in range(60):
        duzen.addWidget(QLabel(f"satır {i}"))
    alan = QScrollArea()
    alan.setWidgetResizable(True)
    alan.setWidget(icerik)
    sayfa = _sayfa(alan)
    _tikla(alan)
    _tus(sayfa, Qt.Key_Down, 4)
    kayma = alan.verticalScrollBar().value()
    assert kayma > 0
    _tus(sayfa, Qt.Key_Up, 2)
    assert 0 < alan.verticalScrollBar().value() < kayma


def test_aciklama_etiketine_tiklayinca_ustteki_alan_kayar(uygulama):
    etiket = QLabel("açıklama")
    icerik = QWidget()
    duzen = QVBoxLayout(icerik)
    duzen.addWidget(etiket)
    for i in range(60):
        duzen.addWidget(QLabel(f"satır {i}"))
    alan = QScrollArea()
    alan.setWidgetResizable(True)
    alan.setWidget(icerik)
    sayfa = _sayfa(alan)
    QTest.mouseClick(etiket, Qt.LeftButton)
    _tus(sayfa, Qt.Key_Down, 2)
    assert alan.verticalScrollBar().value() > 0


def test_acilir_liste_odaktayken_dokunulmaz(uygulama):
    kutu = QComboBox()
    kutu.addItems(["a", "b", "c"])
    tablo = _tablo()
    sayfa = _sayfa(kutu, tablo)
    kutu.setFocus()
    QApplication.processEvents()
    _tus(kutu, Qt.Key_Down)
    assert kutu.currentIndex() == 1            # kutu kendi ok davranışını korur
    assert tablo.currentRow() in (-1, 0) and not tablo.selectedIndexes()


def test_tabloya_tiklayinca_eski_acilir_liste_oku_kapmaz(uygulama):
    kutu = QComboBox()
    kutu.addItems(["a", "b", "c"])
    tablo = _tablo()
    sayfa = _sayfa(kutu, tablo)
    kutu.setFocus()
    QApplication.processEvents()
    _tikla(tablo, 1)
    _tus(sayfa, Qt.Key_Down)
    assert kutu.currentIndex() == 0
    assert tablo.currentRow() == 2


def test_degistirici_tusla_calismaz(uygulama):
    tablo = _tablo()
    sayfa = _sayfa(tablo)
    _tikla(tablo, 2)
    QTest.keyClick(sayfa, Qt.Key_Down, Qt.ShiftModifier)
    assert tablo.currentRow() == 2


def test_yazi_kutusu_odaktayken_sayfa_tabloyu_tasir(uygulama):
    arama = QLineEdit()
    tablo = _tablo()
    sayfa = _sayfa(arama, tablo)
    _tikla(tablo, 1)
    arama.setFocus()
    QApplication.processEvents()
    _tus(arama, Qt.Key_Down)
    assert tablo.currentRow() == 2             # arama kutusunda ↓ boşa gitmez, son tıklanan tabloyu gezdirir
