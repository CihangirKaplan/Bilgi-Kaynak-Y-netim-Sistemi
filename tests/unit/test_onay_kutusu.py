"""Ortak onay penceresi: düğmeler işlemi söyler, eşit boydadır, Vazgeç/Esc güvenli yoldur, metin seçilemez."""
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox

import client.onay_kutusu as ok


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def _calistir(qt_app, tikla=None, **kw):
    gorulen = {}

    def sahte_exec(kutu):
        gorulen["kutu"] = kutu
        gorulen["dugmeler"] = [b.text() for b in kutu.buttons()]
        gorulen["varsayilan"] = kutu.defaultButton().text()
        gorulen["kacis"] = kutu.escapeButton().text()
        gorulen["etkilesim"] = kutu.textInteractionFlags()
        gorulen["stil"] = kutu.styleSheet()
        if tikla:
            next(b for b in kutu.buttons() if b.text() == tikla).click()
        return 0
    with patch.object(QMessageBox, "exec", sahte_exec):
        sonuc = ok.onay_sor(None, "Başlık", "Metin", "Onayla", **kw)
    return sonuc, gorulen


def test_onay_dugmesine_basilirsa_true(qt_app):
    sonuc, g = _calistir(qt_app, tikla="Onayla")
    assert sonuc is True and sorted(g["dugmeler"]) == ["Onayla", "Vazgeç"]


def test_vazgece_basilirsa_ya_da_kapatilirsa_false(qt_app):
    assert _calistir(qt_app, tikla="Vazgeç")[0] is False
    assert _calistir(qt_app)[0] is False                                             # hiçbir düğmeye basılmadı (pencere kapatıldı)


def test_varsayilan_vazgectir_istenirse_onaydir_ve_esc_her_zaman_vazgectir(qt_app):
    _, g = _calistir(qt_app)
    assert g["varsayilan"] == "Vazgeç" and g["kacis"] == "Vazgeç"
    _, g = _calistir(qt_app, onay_varsayilan=True)
    assert g["varsayilan"] == "Onayla" and g["kacis"] == "Vazgeç"


def test_ozel_vazgec_etiketi_ve_metin_secilemez(qt_app):
    _, g = _calistir(qt_app, vazgec_etiketi="Şimdi değil")
    assert "Şimdi değil" in g["dugmeler"]
    assert g["etkilesim"] == Qt.TextInteractionFlag.NoTextInteraction


def test_dugmeler_esit_genislikte_ve_aralikli_stillenir(qt_app):
    _, g = _calistir(qt_app)
    assert "min-width: 170px" in g["stil"] and "margin: 4px 6px" in g["stil"] and "#onayDugmesi" in g["stil"]
