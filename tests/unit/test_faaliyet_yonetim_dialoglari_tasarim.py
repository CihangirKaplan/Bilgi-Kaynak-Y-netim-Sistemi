"""Faaliyet Türleri ve Faaliyet Birimleri yönetim pencereleri: ortak (açık tema) tasarım ve davranış.

Gerçek sunucu kullanılmaz; ağ istekleri taklit edilir.
"""
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

import client.birim_dialog as birim_modulu
import client.faaliyet_turleri_dialog as tur_modulu


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def yanit(kod=200, govde=None):
    r = MagicMock()
    r.status_code = kod
    r.json.return_value = govde if govde is not None else []
    return r


class Sunucu:
    def __init__(self, liste, kod=200):
        self.liste, self.kod, self.istekler = liste, kod, []

    def __call__(self, metot, url, **kw):
        self.istekler.append((metot, url, kw.get("json")))
        if metot == "GET":
            return yanit(200, list(self.liste))
        return yanit(self.kod, {"mesaj": "tamam"})


@pytest.fixture
def tur_sunucu():
    s = Sunucu([{"id": 1, "ad": "Seminer", "puan": 10}, {"id": 2, "ad": "Rehberlik", "puan": 5}], kod=201)
    with patch.object(tur_modulu, "oturum_kontrollu_istek", s), patch.object(tur_modulu, "oturum_hatasi_mi", return_value=False), \
            patch.object(tur_modulu, "basari_bildirimi"):
        yield s


@pytest.fixture
def birim_sunucu():
    s = Sunucu([{"id": 1, "ad": "SAAT"}, {"id": 2, "ad": "KISI"}])
    with patch.object(birim_modulu, "oturum_kontrollu_istek", s), patch.object(birim_modulu, "oturum_hatasi_mi", return_value=False), \
            patch.object(birim_modulu, "basari_bildirimi"):
        yield s


def tur_penceresi():
    return tur_modulu.FaaliyetTurleriDialog("http://s", "t", None)


def birim_penceresi():
    return birim_modulu.BirimYonetimDialog("http://s", "t", None)


# ------------------------------------------------------------------ ortak tasarım
@pytest.mark.parametrize("modul_stili", [tur_modulu.STIL, birim_modulu.BIRIM_STIL])
def test_stil_acik_temayi_zorlar_ve_ortak_form_stilini_icerir(modul_stili):
    from client.tablo_tasarimi import FORM_STIL
    assert modul_stili.startswith(FORM_STIL) and "QDialog { background: #F4F7FC; }" in modul_stili


def test_pencerelerde_emoji_yok():
    for yol in (tur_modulu.__file__, birim_modulu.__file__):
        kaynak = open(yol, encoding="utf-8").read()
        assert not any(ord(c) > 0x2000 and c not in "→−–·…’‘“”" for c in kaynak), yol


def test_listeler_dikey_satir_basligi_gostermez(qt_app, tur_sunucu, birim_sunucu):
    assert not tur_penceresi().tablo.verticalHeader().isVisible()
    assert not birim_penceresi().tablo.verticalHeader().isVisible()


def test_butonlar_enter_ile_tetiklenmez(qt_app, tur_sunucu, birim_sunucu):
    t, b = tur_penceresi(), birim_penceresi()
    for dugme in (t.ekle_btn, t.duzenle_btn, b.btn_ekle, b.btn_duzenle, b.btn_sil):
        assert not dugme.autoDefault()


def test_duzenle_ve_sil_secim_olmadan_pasif(qt_app, tur_sunucu, birim_sunucu):
    t, b = tur_penceresi(), birim_penceresi()
    assert not t.duzenle_btn.isEnabled() and not b.btn_duzenle.isEnabled() and not b.btn_sil.isEnabled()
    t.tablo.selectRow(0)
    b.tablo.selectRow(0)
    assert t.duzenle_btn.isEnabled() and b.btn_duzenle.isEnabled() and b.btn_sil.isEnabled()


def test_adet_etiketi_listeyi_sayar(qt_app, tur_sunucu, birim_sunucu):
    assert tur_penceresi().lbl_adet.text() == "(2)" and birim_penceresi().lbl_adet.text() == "(2)"


# ------------------------------------------------------------------ faaliyet türleri
def test_puan_kutusunda_ok_dugmeleri_gizli_ve_sinir_sunucuyla_ayni(qt_app, tur_sunucu):
    p = tur_penceresi()
    assert p.puan.maximum() == tur_modulu.FAALIYET_PUANI_EN_FAZLA and "up-button" in tur_modulu.STIL


def test_tur_ekle_ad_alaninda_enter_ile_gonderir_ve_formu_temizler(qt_app, tur_sunucu):
    p = tur_penceresi()
    assert p.puan.value() == 0                                          # yeni tür varsayılan 0 puanla başlar
    p.ad.setText("  Konferans ")
    p.puan.setValue(7)
    p.ad.returnPressed.emit()
    assert ("POST", "http://s/api/faaliyetler", {"faaliyet_adi": "Konferans", "puan": 7}) in tur_sunucu.istekler
    assert p.ad.text() == "" and p.puan.value() == 0


def test_tur_ekle_bos_adi_gondermez(qt_app, tur_sunucu):
    p = tur_penceresi()
    with patch.object(QMessageBox, "warning") as uyari:
        p.ekle_btn.click()
    uyari.assert_called_once()
    assert not [i for i in tur_sunucu.istekler if i[0] == "POST"]


# ------------------------------------------------------------------ birimler
def test_birim_ekle_gonderir_temizler_ve_bos_adi_reddeder(qt_app, birim_sunucu):
    p = birim_penceresi()
    with patch.object(QMessageBox, "warning") as uyari:
        p.btn_ekle.click()
    uyari.assert_called_once()
    assert not [i for i in birim_sunucu.istekler if i[0] == "POST"]
    p.txt_yeni_ad.setText(" adet ")
    p.txt_yeni_ad.returnPressed.emit()
    assert ("POST", "http://s/api/faaliyet-birimleri", {"birim_adi": "adet"}) in birim_sunucu.istekler
    assert p.txt_yeni_ad.text() == ""


def test_birim_adi_degistir_put_gonderir_degismediyse_gondermez(qt_app, birim_sunucu):
    p = birim_penceresi()
    p.tablo.selectRow(0)
    with patch.object(p, "_ad_sor", return_value=("SAAT", True)):
        p.btn_duzenle.click()
    assert not [i for i in birim_sunucu.istekler if i[0] == "PUT"]
    with patch.object(p, "_ad_sor", return_value=("Süre", True)):
        p.btn_duzenle.click()
    assert ("PUT", "http://s/api/faaliyet-birimleri/1", {"birim_adi": "Süre"}) in birim_sunucu.istekler


def test_birim_sil_onay_olmadan_silmez_onayla_siler(qt_app, birim_sunucu):
    p = birim_penceresi()
    p.tablo.selectRow(1)
    with patch.object(QMessageBox, "exec", new=lambda kutu: 0), patch.object(
            QMessageBox, "clickedButton", new=lambda kutu: [d for d in kutu.buttons() if d.text() == "Vazgeç"][0]):
        p.btn_sil.click()
    assert not [i for i in birim_sunucu.istekler if i[0] == "DELETE"]
    with patch.object(QMessageBox, "exec", new=lambda kutu: 0), patch.object(
            QMessageBox, "clickedButton", new=lambda kutu: [d for d in kutu.buttons() if d.text() == "Evet, sil"][0]):
        p.btn_sil.click()
    assert ("DELETE", "http://s/api/faaliyet-birimleri/2", None) in birim_sunucu.istekler


def test_birim_adi_penceresi_mevcut_adi_gosterir(qt_app, birim_sunucu):
    p = birim_penceresi()
    with patch.object(QDialog, "exec", return_value=QDialog.Accepted):
        ad, onay = p._ad_sor("SAAT")
    assert ad == "SAAT" and onay is True
