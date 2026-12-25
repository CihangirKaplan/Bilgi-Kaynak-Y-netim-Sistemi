"""Tabloda satır numarası (1, 2, 3 ...) ve kısalan metin için ipucu (tıklayınca kart açılmaz)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QTableWidgetItem

from client import tablo_tam_metin
from client.tablo_tasarimi import SiraNoBasligi, satir_numarasi_goster, tablo_olustur

UZUN = "Shimmer Multi Server Management Sistemi ve Ek Modülleri Kablosuz Veri Toplama Paketi"


@pytest.fixture
def uygulama():
    app = QApplication.instance() or QApplication([])
    yield app


def _tablo(uygulama, metinler, genislik=150):
    tablo = tablo_olustur(["ADI", "KOD"])
    tablo.setRowCount(len(metinler))
    for satir, metin in enumerate(metinler):
        tablo.setItem(satir, 0, QTableWidgetItem(metin))
        tablo.setItem(satir, 1, QTableWidgetItem(f"K{satir}"))
    tablo.horizontalHeader().setSectionResizeMode(0, tablo.horizontalHeader().ResizeMode.Fixed)
    tablo.setColumnWidth(0, genislik)
    tablo.resize(420, 300)
    tablo.show()
    QTest.qWaitForWindowExposed(tablo)
    return tablo


def _tikla(tablo, satir, sutun=0, cift=False):
    nokta = QPoint(tablo.columnViewportPosition(sutun) + 10, tablo.rowViewportPosition(satir) + 8)
    goruntu = tablo.viewport()
    QTest.mouseClick(goruntu, Qt.LeftButton, Qt.NoModifier, nokta)
    if cift:                                           # gerçek sıra: basma, bırakma, çift tıklama olayı, bırakma
        QTest.mouseDClick(goruntu, Qt.LeftButton, Qt.NoModifier, nokta)
        QTest.mouseRelease(goruntu, Qt.LeftButton, Qt.NoModifier, nokta)


def _bekle():
    QTest.qWait(QApplication.doubleClickInterval() + 120)


# ---- satır numarası -------------------------------------------------------------------------------------------------

def test_satir_numarasi_basligi_gorunur_ve_siralidir(uygulama):
    tablo = _tablo(uygulama, ["a", "b", "c", "d"])
    baslik = satir_numarasi_goster(tablo)
    assert isinstance(baslik, SiraNoBasligi) and tablo.verticalHeader() is baslik and baslik.isVisible()
    assert [baslik.sira_no(s) for s in range(4)] == [1, 2, 3, 4]


def test_gizli_satirlar_numarada_bosluk_birakmaz(uygulama):
    tablo = _tablo(uygulama, ["a", "b", "c", "d"])
    baslik = satir_numarasi_goster(tablo)
    tablo.setRowHidden(1, True)                          # örn. "pasif odaları göster" kapalıyken pasif oda gizli
    assert baslik.sira_no(1) == 0
    assert [baslik.sira_no(s) for s in (0, 2, 3)] == [1, 2, 3]


def test_siralayinca_numaralar_yukaridan_asagi_yeniden_dizilir(uygulama):
    tablo = _tablo(uygulama, ["c", "a", "b"])
    baslik = satir_numarasi_goster(tablo)
    tablo.sortItems(0, Qt.AscendingOrder)
    assert [tablo.item(s, 0).text() for s in range(3)] == ["a", "b", "c"]
    assert [baslik.sira_no(s) for s in range(3)] == [1, 2, 3]


def test_satir_yuksekligi_korunur(uygulama):
    tablo = _tablo(uygulama, ["a"])
    onceki = tablo.verticalHeader().defaultSectionSize()
    assert satir_numarasi_goster(tablo).defaultSectionSize() == onceki


# ---- kısalan metin tespiti ------------------------------------------------------------------------------------------

def test_sigmayan_metin_kesilmis_sayilir_sigan_sayilmaz(uygulama):
    tablo = _tablo(uygulama, [UZUN, "Kısa ad"])
    assert tablo_tam_metin.kesilmis_metin(tablo, tablo.model().index(0, 0)) == UZUN
    assert tablo_tam_metin.kesilmis_metin(tablo, tablo.model().index(1, 0)) is None


def test_iki_satira_sigan_metin_kesilmis_sayilmaz(uygulama):
    """Satır yüksekliği iki satıra yeter: "Meta Quest 3 (128GB Kablosuz)" gibi metin tam görünüyordur, kart açılmaz."""
    tablo = _tablo(uygulama, ["Meta Quest 3 (128GB Kablosuz)"], genislik=170)
    assert tablo_tam_metin.kesilmis_metin(tablo, tablo.model().index(0, 0)) is None


def test_bos_hucre_ve_gecersiz_indeks_icin_kart_yok(uygulama):
    tablo = _tablo(uygulama, [""])
    assert tablo_tam_metin.kesilmis_metin(tablo, tablo.model().index(0, 0)) is None
    assert tablo_tam_metin.kesilmis_metin(tablo, tablo.model().index(5, 0)) is None


# ---- tıklayınca kart açılmaz ---------------------------------------------------------------------------------------

def test_kisalan_hucreye_tiklayinca_kart_acilmaz(uygulama):
    tablo = _tablo(uygulama, [UZUN])
    _tikla(tablo, 0)
    _bekle()
    _tikla(tablo, 0, cift=True)
    _bekle()
    from PySide6.QtWidgets import QApplication as A
    assert [w for w in A.topLevelWidgets() if w.objectName() == "tamMetinKarti" and w.isVisible()] == []
    assert not hasattr(tablo_tam_metin, "karti_goster")


def test_cihaz_ve_oda_tablolari_satir_numarasi_kullanir():
    from pathlib import Path
    kok = Path(__file__).resolve().parents[2]
    assert "satir_numarasi_goster(self.tablo)" in (kok / "client/cihaz_ekranlari.py").read_text(encoding="utf-8")
    assert "satir_numarasi_goster(self.oda_tablosu)" in (kok / "client/main_window.py").read_text(encoding="utf-8")


def test_liste_gorunumleri_kapsam_disi_ve_tiklayinca_hata_vermez(uygulama):
    """Açılır kutunun içindeki liste (QListView), QListWidget ve ağaç görünümü tablo değildir: sütun genişliği yoktur, süzgeç onlara dokunmamalı."""
    from PySide6.QtWidgets import QComboBox, QListWidget, QTreeWidget, QTreeWidgetItem

    liste = QListWidget()
    liste.addItems([UZUN, "kısa"])
    agac = QTreeWidget()
    agac.addTopLevelItem(QTreeWidgetItem([UZUN]))
    kutu = QComboBox()
    kutu.addItems([UZUN, "kısa"])
    for pencere in (liste, agac, kutu):
        pencere.resize(200, 120)
        pencere.show()
    QTest.qWaitForWindowExposed(liste)
    gorunumler = [liste, agac, kutu.view()]
    for gorunum in gorunumler:
        assert tablo_tam_metin._gorunum(gorunum.viewport()) is None, type(gorunum).__name__
        # Süzgeç doğrudan çağrılır: istisna fırlatırsa test düşer (PySide, süzgeç içindeki hatayı yalnızca günlüğe yazar).
    for gorunum in (liste, agac):
        QTest.mouseClick(gorunum.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(10, 10))
        QTest.mouseDClick(gorunum.viewport(), Qt.LeftButton, Qt.NoModifier, QPoint(10, 10))


def test_tablo_hala_kapsamda(uygulama):
    tablo = _tablo(uygulama, [UZUN])
    assert tablo_tam_metin._gorunum(tablo.viewport()) is tablo


def _ipucu_iste(tablo, satir, sutun=0):
    """Fare o hücrenin üstünde bekleyince Qt'nin gönderdiği ipucu olayını taklit eder; gösterilen ipucu metnini döndürür."""
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QToolTip

    from PySide6.QtWidgets import QToolTip

    from client.tablo_tam_metin import kesilmis_metin

    QToolTip.hideText()
    indeks = tablo.model().index(satir, sutun)
    nokta = tablo.visualRect(indeks).center()
    from client.ipucu_kapat import ipuclarini_kapat
    ipuclarini_kapat()                                          # uygulamadaki gerçek yol: genel susturucu tabloya devreder
    QApplication.sendEvent(tablo.viewport(), QHelpEvent(QEvent.ToolTip, nokta, tablo.viewport().mapToGlobal(nokta)))
    return QToolTip.text() if QToolTip.isVisible() else ""


def test_kisalan_hucrede_tam_metin_ipucu_olarak_gorunur(uygulama):
    tablo = _tablo(uygulama, [UZUN, "Kısa ad"])
    assert _ipucu_iste(tablo, 0) == UZUN


def test_sigan_metinde_ipucu_cikmaz(uygulama):
    tablo = _tablo(uygulama, [UZUN, "Kısa ad"])
    assert _ipucu_iste(tablo, 1) == ""                     # sığan metinde gereksiz ipucu yok
    assert _ipucu_iste(tablo, 0, sutun=1) == ""            # kod sütunu kısa


def test_hucrenin_kendi_ipucu_olsa_da_kesilen_metin_gorunur(uygulama):
    tablo = _tablo(uygulama, [UZUN, "Kısa ad"])
    tablo.item(0, 0).setToolTip("Özel açıklama")
    assert _ipucu_iste(tablo, 0) == UZUN                   # kesilen adın tamamı her durumda okunabilir
    tablo.item(0, 0).setToolTip(f"{UZUN} - 12345")
    assert _ipucu_iste(tablo, 0) == f"{UZUN} - 12345"      # daha ayrıntılıysa hücrenin ipucu gösterilir
    from PySide6.QtWidgets import QToolTip

    from client.tablo_tam_metin import kesilmis_metin

    QToolTip.hideText()
    tablo.item(1, 0).setToolTip("Kısa ad")
    assert kesilmis_metin(tablo, tablo.model().index(1, 0)) is None          # sığan metinde ipucu yok


def test_liste_gorunumunde_ipucu_olayi_hata_vermez(uygulama):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QListWidget

    liste = QListWidget()
    liste.addItems([UZUN])
    liste.resize(120, 80)
    liste.show()
    QTest.qWaitForWindowExposed(liste)
    nokta = QPoint(10, 10)
    QApplication.sendEvent(liste.viewport(), QHelpEvent(QEvent.ToolTip, nokta, liste.viewport().mapToGlobal(nokta)))


def test_bosluksuz_uzun_ad_satir_kaydirmali_tabloda_da_kesik_sayilir(uygulama):
    """Yetki Raporu'ndaki kullanıcı adı: kalın hücre, satır kaydırma açık, boşluk yok; yana taşar ve "…" olur."""
    from PySide6.QtWidgets import QTableWidget, QTableWidgetItem

    from client.tablo_tam_metin import kesilmis_metin

    tablo = QTableWidget(1, 1)
    tablo.setStyleSheet("QTableWidget { font-size: 16px; } QTableWidget::item { padding: 3px 8px; }")
    hucre = QTableWidgetItem("danışma.ogrencisi")
    yazi = hucre.font()
    yazi.setBold(True)
    hucre.setFont(yazi)
    tablo.setItem(0, 0, hucre)
    tablo.show()
    uygulama.processEvents()
    assert tablo.wordWrap()
    tablo.setColumnWidth(0, 120)
    assert kesilmis_metin(tablo, tablo.model().index(0, 0)) == "danışma.ogrencisi"
    tablo.setColumnWidth(0, 320)
    assert kesilmis_metin(tablo, tablo.model().index(0, 0)) is None
