"""Yeni Duyuru penceresi: okunaklı (koyu Windows temasında da), hazır süre seçenekleri, sayaçlar, önizleme ve doğrulama.

Canlı doğrulamada pencere sistemin koyu temasını alıyor, "Başlık/Metin" yazıları koyu zeminde okunmuyor ve "son geçerlilik" onay kutusu
anlaşılmıyordu. Ağ taklit edilir.
"""
import datetime
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtCore import QDate
from PySide6.QtGui import QColor, QPalette

import client.duyuru_diyaloglari as dd
from client.duyuru_diyaloglari import DuyuruDiyalogu, METIN_UZUNLUGU, SURE_SECENEKLERI


@pytest.fixture
def diyalog(tkys_qapplication):
    d = DuyuruDiyalogu("http://x", "t")
    yield d
    d.close()


def _doldur(d, baslik="Bakım", metin="Yarın 18:00'de bakım var."):
    d.txt_baslik.setText(baslik)
    d.txt_metin.setPlainText(metin)


def test_bos_baslik_ya_da_metinle_yayinla_pasif(diyalog):
    assert not diyalog.btn_yayinla.isEnabled()
    diyalog.txt_baslik.setText("Bakım")
    assert not diyalog.btn_yayinla.isEnabled()                 # metin yok
    diyalog.txt_metin.setPlainText("   ")
    assert not diyalog.btn_yayinla.isEnabled()                 # yalnız boşluk
    diyalog.txt_metin.setPlainText("Yarın bakım var.")
    assert diyalog.btn_yayinla.isEnabled()


def test_metin_siniri_asilinca_yayinla_pasif_ve_sayac_kirmizi(diyalog):
    _doldur(diyalog, metin="x" * METIN_UZUNLUGU)
    assert diyalog.btn_yayinla.isEnabled() and diyalog.lbl_metin_sayac.text() == f"{METIN_UZUNLUGU} / {METIN_UZUNLUGU}"
    assert diyalog.lbl_metin_sayac.objectName() == "sayac"
    diyalog.txt_metin.setPlainText("x" * (METIN_UZUNLUGU + 1))
    assert not diyalog.btn_yayinla.isEnabled() and diyalog.lbl_metin_sayac.objectName() == "sayacAsiri"


def test_sayaclar_yazdikca_guncellenir(diyalog):
    assert diyalog.lbl_baslik_sayac.text() == "0 / 120" and diyalog.lbl_metin_sayac.text() == "0 / 1000"
    _doldur(diyalog, "Bakım", "Merhaba")
    assert diyalog.lbl_baslik_sayac.text() == "5 / 120" and diyalog.lbl_metin_sayac.text() == "7 / 1000"


def test_onizleme_yazdikca_guncellenir(diyalog):
    assert diyalog.lbl_onizleme_baslik.isHidden()
    assert diyalog.lbl_onizleme_metin.objectName() == "onizlemeBos"
    _doldur(diyalog, "Yarın bakım", "18:00 - 19:00")
    assert diyalog.lbl_onizleme_baslik.text() == "Yarın bakım" and not diyalog.lbl_onizleme_baslik.isHidden()
    assert diyalog.lbl_onizleme_metin.text() == "18:00 - 19:00" and diyalog.lbl_onizleme_metin.objectName() == "onizlemeMetin"


def test_varsayilan_sure_suresiz_ve_tarih_kutusu_yalniz_tarih_sec_ile_gorunur(diyalog):
    diyalog.show()
    assert diyalog.sure_grubu.checkedButton().text() == "Süresiz" and diyalog.son_gecerlilik() is None
    assert diyalog.tarih_bitis.isHidden() and "Siz kaldırana kadar" in diyalog.lbl_sure_ipucu.text()
    diyalog.sure_dugmeleri[-1].click()                         # Tarih seç
    assert not diyalog.tarih_bitis.isHidden()
    diyalog.sure_dugmeleri[1].click()                          # 1 gün
    assert diyalog.tarih_bitis.isHidden()


@pytest.mark.parametrize("sira, gun", [(1, 1), (2, 7), (3, 30)])
def test_hazir_sureler_dogru_tarihi_hesaplar(diyalog, sira, gun):
    diyalog.sure_dugmeleri[sira].click()
    beklenen = QDate.currentDate().addDays(gun)
    assert diyalog.son_gecerlilik() == beklenen
    assert beklenen.toString("dd.MM.yyyy") in diyalog.lbl_sure_ipucu.text()


def test_secenekler_ve_sunucuya_giden_govde(diyalog):
    assert [e for e, _ in SURE_SECENEKLERI] == ["Süresiz", "1 gün", "1 hafta", "1 ay", "Tarih seç"]
    _doldur(diyalog)
    yanit = MagicMock(status_code=200, _tkys_oturum_reddedildi=False)

    def gonder(sure_dugmesi_sirasi, tarih=None):
        diyalog.sure_dugmeleri[sure_dugmesi_sirasi].click()
        if tarih is not None:
            diyalog.tarih_bitis.setDate(tarih)
        with patch.object(dd, "oturum_kontrollu_istek", return_value=yanit) as istek, patch.object(dd.QMessageBox, "warning"):
            diyalog.yayinla()
        return istek.call_args.kwargs["json"]

    assert gonder(0)["son_gecerlilik_tarihi"] is None
    assert gonder(2)["son_gecerlilik_tarihi"] == (datetime.date.today() + datetime.timedelta(days=7)).isoformat()
    ozel = QDate.currentDate().addDays(12)
    assert gonder(4, ozel)["son_gecerlilik_tarihi"] == ozel.toPython().isoformat()
    govde = gonder(0)
    assert govde["baslik"] == "Bakım" and govde["metin"] == "Yarın 18:00'de bakım var."


def test_enter_tusu_yanlislikla_yayinlamaz(diyalog):
    for dugme in (diyalog.btn_yayinla, diyalog.btn_vazgec, *diyalog.sure_dugmeleri):
        assert not dugme.autoDefault() and not dugme.isDefault(), dugme.text()


def test_pencere_sistem_temasindan_bagimsiz_acik_renklidir(tkys_qapplication):
    """Koyu temada alan adları ve alanlar okunmaz hâle geliyordu: pencere kendi açık stilini zorlar."""
    app = tkys_qapplication
    onceki = app.palette()
    koyu = QPalette()
    koyu.setColor(QPalette.Window, QColor(30, 30, 30))
    koyu.setColor(QPalette.WindowText, QColor(230, 230, 230))
    koyu.setColor(QPalette.Base, QColor(40, 40, 40))
    koyu.setColor(QPalette.Text, QColor(230, 230, 230))
    app.setPalette(koyu)
    try:
        d = DuyuruDiyalogu("http://x", "t")
        stil = d.styleSheet()
        assert "QDialog { background: #F4F7FC; }" in stil and "QLabel#alanAdi" in stil and "QPlainTextEdit" in stil
        assert "background: white; color: #0F2552" in stil                   # alanların zemin ve yazı rengi sabit
        d.close()
    finally:
        app.setPalette(onceki)


def test_dugmeler_ortak_tabana_altta_eklenir_ve_lambda_yok():
    import inspect
    kaynak = inspect.getsource(dd)
    assert "alt_yerlesim.addLayout(satir)" in kaynak and "connect(lambda" not in kaynak
    assert "QCheckBox" not in kaynak                                         # eski "son geçerlilik" onay kutusu kalktı
