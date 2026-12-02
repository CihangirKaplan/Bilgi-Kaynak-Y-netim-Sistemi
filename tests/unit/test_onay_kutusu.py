"""Ortak onay penceresi: düğmeler işlemi söyler, eşit boydadır, Vazgeç/Esc güvenli yoldur, metin seçilemez, pencere ekrana yayılmaz."""
from unittest.mock import patch

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog

import client.onay_kutusu as ok

UZUN_METIN = ("'Faaliyet Kayıtları Düzenle' izni kaldırılırsa aşağıdaki izinler rolde kalsa da kullanılamaz hale gelir "
              "(bulundukları sayfa ya da düğme açılmaz):\n\n  •  deneme: 'Öğrenci Kaydını Kalıcı Sil'\n\n"
              "Tutarlı kalması için bu izinler de aynı rollerden birlikte kaldırılır. Devam edilsin mi?")


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def _calistir(qt_app, tikla=None, metin="Metin", **kw):
    gorulen = {}

    def sahte_exec(kutu):
        kutu.show()
        QApplication.processEvents()
        gorulen["kutu"] = kutu
        gorulen["genislik"] = kutu.width()
        gorulen["varsayilan"] = kutu.btn_onay.text() if kutu.btn_onay.isDefault() else kutu.btn_vazgec.text()
        if tikla == "esc":
            kutu.reject()
        elif tikla:
            {"onay": kutu.btn_onay, "vazgec": kutu.btn_vazgec}[tikla].click()
        else:
            kutu.close()                                                             # çarpıyla kapatma
        return kutu.result()
    with patch.object(ok.OnayKutusu, "exec", sahte_exec):
        sonuc = ok.onay_sor(None, "Başlık", metin, "Onayla", **kw)
    return sonuc, gorulen


def test_onay_dugmesine_basilirsa_true(qt_app):
    sonuc, g = _calistir(qt_app, tikla="onay")
    assert sonuc is True and g["kutu"].btn_onay.text() == "Onayla" and g["kutu"].btn_vazgec.text() == "Vazgeç"


def test_vazgec_esc_ya_da_kapatma_false(qt_app):
    assert _calistir(qt_app, tikla="vazgec")[0] is False
    assert _calistir(qt_app, tikla="esc")[0] is False
    assert _calistir(qt_app)[0] is False


def test_varsayilan_vazgectir_istenirse_onaydir(qt_app):
    assert _calistir(qt_app)[1]["varsayilan"] == "Vazgeç"
    assert _calistir(qt_app, onay_varsayilan=True)[1]["varsayilan"] == "Onayla"


def test_ozel_vazgec_etiketi_ve_metin_secilemez(qt_app):
    _, g = _calistir(qt_app, vazgec_etiketi="Şimdi değil")
    assert g["kutu"].btn_vazgec.text() == "Şimdi değil"
    assert g["kutu"].lbl_metin.textInteractionFlags() == Qt.TextInteractionFlag.NoTextInteraction


def test_dugmeler_esit_boyda_ve_onay_mavi(qt_app):
    _, g = _calistir(qt_app)
    k = g["kutu"]
    assert k.btn_onay.size() == k.btn_vazgec.size() and k.btn_onay.width() == ok.DUGME_GENISLIGI
    assert "#2563EB" in ok.STIL and k.btn_onay.objectName() == "onayDugmesi"


def test_uzun_metinde_pencere_ekrana_yayilmaz_ikon_ve_metin_yan_yanadir(qt_app):
    """Mac'te QMessageBox 1200+ piksele yayılıyor, ikon ile metin kopuyordu; kendi yerleşimimizde genişlik metin + düğmelerle sınırlı."""
    _, g = _calistir(qt_app, metin=UZUN_METIN)
    k = g["kutu"]
    assert g["genislik"] <= ok.METIN_GENISLIGI + 44 + 16 + 26 * 2 + 4              # metin + ikon + boşluklar
    assert k.lbl_metin.width() == ok.METIN_GENISLIGI and k.lbl_metin.wordWrap()
    ikon_sag = k.lbl_ikon.mapTo(k, k.lbl_ikon.rect().topRight()).x()
    metin_sol = k.lbl_metin.mapTo(k, k.lbl_metin.rect().topLeft()).x()
    assert 0 <= metin_sol - ikon_sag <= 40                                          # ikon metne bitişik, arada boşluk yok
    assert k.windowTitle() == "Başlık"


def test_kutu_modal_bir_dialogdur(qt_app):
    k = ok.OnayKutusu(None, "b", "m", "Onayla", "Vazgeç", False)
    assert isinstance(k, QDialog) and k.isModal()


# ---------------------------------------------------------------- bilgi kutusu (ⓘ penceresi)
def test_bilgi_kutusu_tek_dugme_kalin_baslik_ve_ayni_stil(qt_app):
    gorulen = {}

    def sahte_exec(kutu):
        kutu.show()
        QApplication.processEvents()
        gorulen["kutu"] = kutu
        gorulen["genislik"] = kutu.width()
        kutu.btn_onay.click()
        return kutu.result()
    with patch.object(ok.OnayKutusu, "exec", sahte_exec):
        ok.bilgi_goster(None, "İzin Hakkında", "Randevu Düzenle", UZUN_METIN)
    k = gorulen["kutu"]
    assert k.windowTitle() == "İzin Hakkında" and k.lbl_baslik.text() == "Randevu Düzenle" and k.btn_onay.text() == "Tamam"
    assert k.btn_vazgec.isHidden() and k.btn_onay.isDefault()                      # yalnız "Tamam"
    assert k.lbl_metin.textInteractionFlags() == Qt.TextInteractionFlag.NoTextInteraction
    assert gorulen["genislik"] <= ok.METIN_GENISLIGI + 44 + 16 + 26 * 2 + 4        # onay kutusu gibi ekrana yayılmaz


def test_onay_kutusunda_baslik_etiketi_yoktur_bilgi_kutusunda_vardir(qt_app):
    assert ok.OnayKutusu(None, "b", "m", "Onayla", "Vazgeç", False).lbl_baslik is None
    assert ok.OnayKutusu(None, "b", "m", "Tamam", "", True, bilgi_basligi="Ad").lbl_baslik.text() == "Ad"
