"""Kaydedilmemiş değişiklik uyarısı (KaydirmaliDiyalog): kullanıcı yazınca/seçince Vazgeç/Esc/X önce sorar; Kaydet, program içi doldurma ve
sorusuz_kapat sormaz; küçük pencereler uyarıyı kapatabilir."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QCheckBox, QComboBox, QDateEdit, QDialog, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton

import client.diyalog_tabani as taban
from client.diyalog_tabani import KaydirmaliDiyalog


class Form(KaydirmaliDiyalog):
    def __init__(self):
        super().__init__()
        yerlesim, alt = self.kaydirmali_kur()
        self.ad = QLineEdit()
        self.secim = QComboBox()
        self.secim.addItems(["a", "b"])
        self.onay = QCheckBox("x")
        self.not_alani = QPlainTextEdit()
        self.tarih = QDateEdit()
        for w in (self.ad, self.secim, self.onay, self.not_alani, self.tarih):
            yerlesim.addWidget(w)
        self.iptal = QPushButton("Vazgeç")
        self.iptal.clicked.connect(self.reject)
        self.kaydet = QPushButton("Kaydet")
        self.kaydet.clicked.connect(self.accept)
        alt.addWidget(self.iptal)
        alt.addWidget(self.kaydet)


class Kucuk(Form):
    DEGISIKLIK_UYARISI = False


@pytest.fixture
def uygulama():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _ac(sinif=Form):
    f = sinif()
    f.show()
    QTest.qWaitForWindowExposed(f)
    return f


def _kutu(basilacak):
    """QMessageBox.exec'i sahte: sorulduğunu sayar, istenen düğmeyi 'tıklanmış' yapar."""
    sorulan = []

    def exec_(self):
        sorulan.append(self.text())
        for d in self.buttons():
            if d.text() == basilacak:
                self._tiklanan = d
    return sorulan, patch.object(QMessageBox, "exec", exec_), patch.object(QMessageBox, "clickedButton", lambda self: getattr(self, "_tiklanan", None))


def test_degisiklik_yokken_vazgec_sormaz(uygulama):
    f = _ac()
    sorulan, a, b = _kutu("Değişiklikleri At ve Kapat")
    with a, b:
        f.reject()
    assert sorulan == [] and f.result() == QDialog.Rejected


def test_program_ici_doldurma_degisiklik_sayilmaz(uygulama):
    f = _ac()
    f.ad.setText("yüklendi")
    f.secim.setCurrentIndex(1)
    f.onay.setChecked(True)
    f.not_alani.setPlainText("sunucudan geldi")
    sorulan, a, b = _kutu("Değişiklikleri At ve Kapat")
    with a, b:
        f.reject()
    assert sorulan == []


def test_yazinca_sorar_duzenlemeye_don_pencereyi_acik_birakir(uygulama):
    f = _ac()
    QTest.keyClicks(f.ad, "abc")
    sorulan, a, b = _kutu("Düzenlemeye Dön")
    with a, b:
        f.reject()
    assert len(sorulan) == 1 and f.isVisible() and f.degisti_mi()


def test_yazinca_sorar_atmayi_secerse_kapanir(uygulama):
    f = _ac()
    QTest.keyClicks(f.ad, "abc")
    sorulan, a, b = _kutu("Değişiklikleri At ve Kapat")
    with a, b:
        f.reject()
    assert len(sorulan) == 1 and not f.isVisible() and f.result() == QDialog.Rejected


def test_kullanici_secimi_ve_onay_kutusu_degisiklik_sayilir(uygulama):
    f = _ac()
    f.secim.activated.emit(1)
    assert f.degisti_mi()
    g = _ac()
    g.onay.click()
    assert g.degisti_mi()


def test_esc_ve_x_de_sorar(uygulama):
    f = _ac()
    QTest.keyClicks(f.ad, "a")
    sorulan, a, b = _kutu("Düzenlemeye Dön")
    with a, b:
        QTest.keyClick(f, Qt.Key_Escape)
        f.close()
    assert len(sorulan) == 2 and f.isVisible()


def test_kaydet_sormaz_sorusuz_kapat_sormaz(uygulama):
    f = _ac()
    QTest.keyClicks(f.ad, "a")
    sorulan, a, b = _kutu("Düzenlemeye Dön")
    with a, b:
        f.accept()
    assert sorulan == [] and f.result() == QDialog.Accepted
    g = _ac()
    QTest.keyClicks(g.ad, "a")
    with a, b:
        g.sorusuz_kapat()
    assert sorulan == [] and not g.isVisible()


def test_uyari_kapali_pencere_sormaz(uygulama):
    f = _ac(Kucuk)
    QTest.keyClicks(f.ad, "a")
    sorulan, a, b = _kutu("Düzenlemeye Dön")
    with a, b:
        f.reject()
    assert sorulan == [] and not f.isVisible()


def test_sonradan_eklenen_alan_da_dinlenir(uygulama):
    f = _ac()
    yeni = QLineEdit()
    f.icerik.layout().addWidget(yeni)
    QTest.qWait(30)
    QTest.keyClicks(yeni, "x")
    assert f.degisti_mi()


def test_oturum_bitince_ana_pencere_formlari_sorusuz_kapatir():
    import inspect
    import client.main_window as mw
    assert 'getattr(pencere, "sorusuz_kapat", pencere.reject)()' in inspect.getsource(mw)
