"""Faaliyet kaydı penceresi: öğrenci kutusunda yalnızca ad görünür (numara ve tür ipucunda kalır)."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock, patch

from PySide6.QtCore import Qt

import client.faaliyet_dialog as dialog_modulu
from client.faaliyet_dialog import TAM_METIN_ROLU, ogrenci_ad_ve_no

OGRENCILER = [
    {"id": 1, "metin": "Ahmet Yavuz - [234567890098765] (Asistan Öğrenci)", "tur": "ASISTAN"},
    {"id": 2, "metin": "Perihan Kaya - [23456776543218] (Asistan Öğrenci)", "tur": "ASISTAN"},
    {"id": 3, "metin": "sec_ogrenci - [1000000000] (Danışma Masası Öğrencisi)", "tur": "DANISMA_MASASI"},
]
FAALIYETLER = [{"id": 2, "ad": "Online Anket", "puan": 1}]
BIRIMLER = [{"id": 1, "ad": "KISI"}]


def _yanit(veri):
    m = MagicMock()
    m.status_code = 200
    m.json.return_value = veri
    m.text = json.dumps(veri)
    m._tkys_oturum_reddedildi = False
    return m


def _pencere(ogrenciler=OGRENCILER, mevcut_veri=None):
    def istek(method, url, **kwargs):
        if url.endswith("/api/ogrenciler-liste"):
            return _yanit(ogrenciler)
        if url.endswith("/api/faaliyetler"):
            return _yanit(FAALIYETLER)
        if url.endswith("/api/faaliyet-birimleri"):
            return _yanit(BIRIMLER)
        return _yanit([])
    with patch.object(dialog_modulu, "oturum_kontrollu_istek", side_effect=istek):
        return dialog_modulu.FaaliyetEkleDialog("http://x", "t", None, mevcut_veri=mevcut_veri)


def test_ad_ve_numara_metinden_ayrilir_bicim_tanınmazsa_metin_ad_sayilir():
    assert ogrenci_ad_ve_no("Ahmet Yavuz - [234567890098765] (Asistan Öğrenci)") == ("Ahmet Yavuz", "234567890098765")
    assert ogrenci_ad_ve_no("Ali - Can Veli - [123]") == ("Ali - Can Veli", "123")          # adın içindeki tire karışmaz
    assert ogrenci_ad_ve_no("Ayşe - [2201002]") == ("Ayşe", "2201002")                       # tür etiketi yoksa da
    assert ogrenci_ad_ve_no("düz metin") == ("düz metin", "")
    assert ogrenci_ad_ve_no(None) == ("", "")


def test_kutuda_yalnizca_ad_gorunur_numara_ve_tur_gorunmez(tkys_qapplication):
    p = _pencere()
    metinler = [p.cb_ogrenci.itemText(i) for i in range(p.cb_ogrenci.count())]
    assert metinler == ["Öğrenci Seçiniz...", "Ahmet Yavuz", "Perihan Kaya", "sec_ogrenci"]
    assert not any("[" in m or "(" in m for m in metinler)


def test_ayrinti_fare_ustune_gelince_ipucunda_ve_tam_metin_rolunde_durur(tkys_qapplication):
    p = _pencere()
    i = p.cb_ogrenci.findData(1)
    assert p.cb_ogrenci.itemData(i, Qt.ToolTipRole) == OGRENCILER[0]["metin"]
    assert p.cb_ogrenci.itemData(i, TAM_METIN_ROLU) == OGRENCILER[0]["metin"]
    assert p.cb_ogrenci.itemData(0, Qt.ToolTipRole) is None                                 # "Öğrenci Seçiniz..." satırında ipucu yok


def test_ayni_adli_iki_ogrenci_karismaz_yalnizca_o_durumda_numara_sonu_eklenir(tkys_qapplication):
    p = _pencere([
        {"id": 1, "metin": "Ayşe Kaya - [2201001] (Gönüllü)", "tur": "GONULLU"},
        {"id": 2, "metin": "Ayşe Kaya - [2209999] (Asistan Öğrenci)", "tur": "ASISTAN"},
        {"id": 3, "metin": "Mehmet Demir - [3301000] (Gönüllü)", "tur": "GONULLU"},
    ])
    metinler = [p.cb_ogrenci.itemText(i) for i in range(1, p.cb_ogrenci.count())]
    assert metinler == ["Ayşe Kaya (…1001)", "Ayşe Kaya (…9999)", "Mehmet Demir"]
    assert len(set(metinler)) == len(metinler)


def test_ozet_satiri_yalnizca_adi_gosterir_ve_kayit_kimlikle_gider(tkys_qapplication):
    p = _pencere()
    p.cb_ogrenci.setCurrentIndex(p.cb_ogrenci.findData(2))
    p.cb_faaliyet.setCurrentIndex(1)
    p.cb_birim.setCurrentIndex(1)
    p.sb_miktar.setValue(3)
    ozet = p.lbl_ozet.text()
    assert "Perihan Kaya" in ozet and "[" not in ozet and "23456776543218" not in ozet
    assert p.cb_ogrenci.currentData() == 2                                                   # gönderilen değer kimliktir, görünen metin değil


def test_duzenlemede_kimlik_ve_kimliksiz_eski_veri_yine_dogru_ogrenciyi_secer(tkys_qapplication):
    kimlikli = _pencere(mevcut_veri={"takip_id": "5", "ogrenci_adi": "Perihan Kaya", "ogrenci_no": "23456776543218", "faaliyet_adi": "Online Anket",
                                     "miktar": "1", "birim_adi": "KISI", "ogrenci_id": 2, "faaliyet_id": 2, "birim_id": 1})
    assert kimlikli.cb_ogrenci.currentData() == 2 and kimlikli.cb_ogrenci.currentText() == "Perihan Kaya"
    kimliksiz = _pencere(mevcut_veri={"takip_id": "5", "ogrenci_adi": "Ahmet Yavuz", "ogrenci_no": "234567890098765", "faaliyet_adi": "Online Anket",
                                      "miktar": "1", "birim_adi": "KISI"})
    assert kimliksiz.cb_ogrenci.currentData() == 1                                           # eski veri: tam metinle eşleşir


def test_pasif_ogrenci_listede_yoksa_adiyla_pasif_notu_eklenip_secilir(tkys_qapplication):
    p = _pencere(mevcut_veri={"takip_id": "5", "ogrenci_adi": "Eski Öğrenci", "ogrenci_no": "1900001", "faaliyet_adi": "Online Anket",
                              "miktar": "1", "birim_adi": "KISI", "ogrenci_id": 99, "faaliyet_id": 2, "birim_id": 1})
    assert p.cb_ogrenci.currentData() == 99 and p.cb_ogrenci.currentText() == "Eski Öğrenci (pasif)"
