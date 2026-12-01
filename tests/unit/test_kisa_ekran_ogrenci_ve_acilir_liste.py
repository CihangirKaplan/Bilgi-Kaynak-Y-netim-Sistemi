"""Kısa ekran: Öğrenciler sayfası kompakt düzene geçer; açılır listeler her zaman kutunun altında açılır (kaydırma oklu kısa liste yok)."""
import json
from unittest.mock import MagicMock, patch

from PySide6.QtWidgets import QApplication, QComboBox, QStyle

import client.ogrenci_yonetim_ekrani as modul
from client.sayfa_tema import ACILIR_OK_STILI, liste_sayfasi_stili


def _yanit(veri):
    m = MagicMock()
    m.status_code = 200
    m.json.return_value = veri
    m.text = json.dumps(veri)
    m._tkys_oturum_reddedildi = False
    return m


def _ogrenci(no):
    return {
        "ogrenci_id": no, "ad_soyad": f"Ogrenci {no}", "ogrenci_numarasi": f"23100{no:03d}", "tur": "GONULLU", "tur_etiketi": "Gönüllü Öğrenci",
        "aktif_mi": True, "kullanici_id": None, "kullanici_adi": None, "rol_adi": None, "telefon": None,
        "olusturulma_tarihi": "2026-11-27T10:00:00", "kayit_suresi_doldu": False, "ertelemeye_kadar": None, "ertelendi_mi": False,
    }


def _ekran(adet=30):
    with patch.object(modul, "oturum_kontrollu_istek", return_value=_yanit([_ogrenci(i) for i in range(1, adet + 1)])), \
            patch.object(modul.QMessageBox, "information", lambda *a, **k: 0):
        ekran = modul.OgrenciYonetimEkrani("http://x", "t")
        ekran.yenile()
    return ekran


def _boyutla(ekran, genislik, yukseklik, app):
    ekran.resize(genislik, yukseklik)
    ekran.show()
    app.processEvents()
    app.processEvents()


def test_ogrenci_sayfasi_kisa_ekranda_daha_cok_satir_gosterir(tkys_qapplication):
    ekran = _ekran()
    _boyutla(ekran, 1366, 800, tkys_qapplication)
    uzun_alan = ekran.tablo.viewport().height()
    assert ekran._kompakt is False and all(k.isVisible() for k in ekran._ozet_kartlari)

    _boyutla(ekran, 1366, 650, tkys_qapplication)
    assert ekran._kompakt is True
    assert all(k.isVisible() for k in ekran._ozet_kartlari)                 # kartlar kaybolmaz, ince satıra iner
    assert max(k.height() for k in ekran._ozet_kartlari) < 60
    assert ekran.tablo.verticalHeader().defaultSectionSize() == 40
    # 150 piksel daha kısa ekranda bile liste alanı, eski düzene göre daha çok satır sığacak kadar büyük kalır
    assert ekran.tablo.viewport().height() // 40 >= uzun_alan // 52
    ekran.close()


def test_ogrenci_sayfasi_gecis_iki_yonlu(tkys_qapplication):
    ekran = _ekran()
    _boyutla(ekran, 1366, 600, tkys_qapplication)
    assert ekran._kompakt is True and ekran.tablo.rowHeight(0) == 40
    _boyutla(ekran, 1366, 800, tkys_qapplication)
    assert ekran._kompakt is False and ekran.tablo.rowHeight(0) == 52
    ekran.close()


def test_ogrenci_sayfasi_cok_kisa_ekranda_kaydirma_cikar(tkys_qapplication):
    ekran = _ekran()
    _boyutla(ekran, 1366, 300, tkys_qapplication)
    assert ekran._kaydirma.verticalScrollBar().maximum() > 0
    ekran.close()


def test_acilir_liste_kutunun_altinda_acilir_kaydirma_oklari_yok(tkys_qapplication):
    """Windows'ta varsayılan davranış listeyi seçili öğenin üstüne oturtup kısaltıyor ve kaydırma okları gösteriyordu.
    Stil kuralı `combobox-popup: 0` bunu kapatır; Qt stil ipucu da 0 döner."""
    assert "combobox-popup: 0" in ACILIR_OK_STILI and "combobox-popup: 0" in liste_sayfasi_stili()
    kutu = QComboBox()
    kutu.addItems(["Tüm Öğrenciler", "Gönüllü Öğrenci", "Danışma Masası Öğrencisi", "Asistan Öğrenci"])
    kutu.setStyleSheet(ACILIR_OK_STILI)
    assert kutu.style().styleHint(QStyle.SH_ComboBox_Popup, None, kutu) == 0
