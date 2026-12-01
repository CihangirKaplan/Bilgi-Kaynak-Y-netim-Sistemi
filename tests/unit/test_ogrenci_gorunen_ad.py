"""Öğrenci listelerinde yalnızca ad: ortak yardımcı ve Danışma Masası (görev ekleme, görev düzenleme, rapor süzgeci)."""
import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock, patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QDialog, QLabel, QWidget

import client.danisma_masasi_yonetimi as yonetim
from client.ogrenci_gorunen_ad import gorunen_adlar, ogrenci_ad_ve_no

OGRENCILER = [
    {"ogrenci_id": 1, "ad_soyad": "sec_ogrenci", "ogrenci_numarasi": "1000000000", "tur_etiketi": "Danışma Masası Öğrencisi"},
    {"ogrenci_id": 2, "ad_soyad": "Ahmet Yavuz", "ogrenci_numarasi": "234567890098765", "tur_etiketi": "Asistan Öğrenci"},
]


def test_gorunen_adlar_yalnizca_ad_aynı_adlilarda_numara_sonu():
    assert gorunen_adlar([("Ayşe", "1111"), ("Ali", "2222")]) == ["Ayşe", "Ali"]
    assert gorunen_adlar([("Ayşe", "2201001"), ("Ayşe", "2209999"), ("Ali", "3")]) == ["Ayşe (…1001)", "Ayşe (…9999)", "Ali"]
    assert gorunen_adlar([("Ayşe", ""), ("Ayşe", "")]) == ["Ayşe", "Ayşe"]                  # numara yoksa ek yapılamaz
    assert ogrenci_ad_ve_no("Ahmet Yavuz - [234567890098765] (Asistan Öğrenci)") == ("Ahmet Yavuz", "234567890098765")


def _yanit(veri):
    m = MagicMock(); m.status_code = 200; m.json.return_value = veri; m.text = json.dumps(veri); m._tkys_oturum_reddedildi = False
    return m


class _Sahte(QWidget):
    api_url = "http://x"

    def _headers(self):
        return {}

    def yenile(self):
        pass


def test_yeni_gorev_penceresinde_ogrenci_kutusu_yalnizca_adi_gosterir(tkys_qapplication, monkeypatch):
    yakalanan = {}
    monkeypatch.setattr(QDialog, "exec", lambda self: yakalanan.setdefault("pencere", self) and 0)
    with patch.object(yonetim, "oturum_kontrollu_istek", return_value=_yanit({"ogrenciler": OGRENCILER})):
        yonetim.DanismaMasasiYonetimi.yeni_gorev_penceresi(_Sahte())
    kutu = yakalanan["pencere"].findChild(QComboBox)
    assert [kutu.itemText(i) for i in range(kutu.count())] == ["sec_ogrenci", "Ahmet Yavuz"]
    assert kutu.itemData(0) == 1 and kutu.itemData(1) == 2                                  # kayıt kimlikle gider
    assert kutu.itemData(0, Qt.ToolTipRole) == "sec_ogrenci - 1000000000 (Danışma Masası Öğrencisi)"
    assert not any("-" in kutu.itemText(i) or "(" in kutu.itemText(i) for i in range(kutu.count()))


def test_gorev_duzenlemede_ogrenci_etiketi_yalnizca_adi_gosterir():
    kaynak = open(os.path.join(os.path.dirname(yonetim.__file__), "danisma_masasi_yonetimi.py"), encoding="utf-8").read()
    assert "QLabel(oturum.get(\"ad_soyad\", \"\"))" in kaynak and "ogrenci_numarasi', '')}\"\n        )\n        ogrenci.setObjectName" not in kaynak


def test_rapor_suzgecinde_ogrenci_yalnizca_adi_gosterir_numara_ipucunda():
    kaynak = open(os.path.join(os.path.dirname(yonetim.__file__), "danisma_masasi_raporlari.py"), encoding="utf-8").read()
    assert "gorunen_adlar(" in kaynak and "Qt.ToolTipRole" in kaynak
    assert "f\"{ogrenci['ad_soyad']} - \"\n                    f\"{ogrenci['ogrenci_numarasi']}\"," not in kaynak
