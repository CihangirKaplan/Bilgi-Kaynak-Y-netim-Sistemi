"""Denetim Kayıtları: kısa ekranda (ör. 768 piksellik sunucu monitörü) kompakt düzen; uzun ekranda eski görünüm."""
import json
from unittest.mock import MagicMock, patch

import client.audit_kayitlari_ekrani as modul

OZET = {"toplam_kayit": 268, "basarisiz_giris": 23, "kullanici_islemleri": 110, "bugunku_islemler": 128}


def _kayit(no):
    return {
        "denetim_id": no, "kullanici_id": 1, "kullanici_adi": "admin", "olay_turu": "LOGIN", "hedef_tablo": "kullanicilar", "hedef_kayit_id": no,
        "olusturulma_tarihi": f"2026-11-24T10:{no % 60:02d}:00", "ayrinti": None, "istemci_adresi": "10.0.0.1", "hedef_kullanici_adi": None,
    }


def _ekran():
    def istek(metot, url, **kw):
        m = MagicMock()
        m.status_code = 200
        veri = {"ozet": OZET, "kayitlar": [_kayit(i) for i in range(50)]}
        m.json.return_value = veri
        m.text = json.dumps(veri)
        m._tkys_oturum_reddedildi = False
        m.raise_for_status = lambda: None
        return m

    with patch.object(modul, "oturum_kontrollu_istek", side_effect=istek):
        return modul.AuditKayitlariEkrani("http://x", "t")


def _boyutla(ekran, genislik, yukseklik, app):
    ekran.resize(genislik, yukseklik)
    ekran.show()
    app.processEvents()
    app.processEvents()


def test_kisa_ekranda_kompakt_duzen_tabloya_yer_acar(tkys_qapplication):
    ekran = _ekran()
    _boyutla(ekran, 1366, 650, tkys_qapplication)
    assert ekran._kompakt is True
    # Kartlar kaybolmaz, ince tek satıra iner
    assert all(k.isVisible() for k in ekran._ozet_kartlari)
    assert max(k.height() for k in ekran._ozet_kartlari) < 60
    assert ekran.ozet_degerleri["toplam_kayit"].text() == "268" and ekran.ozet_degerleri["basarisiz_giris"].text() == "23"
    # Önceki düzende bu yükseklikte tablo yalnızca ~216 piksel (4 satır) gösteriyordu.
    assert ekran.tablo.viewport().height() >= 300
    ekran.close()


def test_uzun_ekranda_eski_gorunum_korunur(tkys_qapplication):
    ekran = _ekran()
    _boyutla(ekran, 1450, 800, tkys_qapplication)
    assert ekran._kompakt is False
    assert all(k.isVisible() for k in ekran._ozet_kartlari)
    uzun_yukseklik = min(k.height() for k in ekran._ozet_kartlari)
    _boyutla(ekran, 1450, 600, tkys_qapplication)
    kompakt_yukseklik = max(k.height() for k in ekran._ozet_kartlari)
    assert uzun_yukseklik > kompakt_yukseklik + 15       # yazı ölçüleri ortama göre değişir; karşılaştırma ortamdan bağımsızdır
    _boyutla(ekran, 1450, 800, tkys_qapplication)
    assert ekran.tablo.verticalHeader().defaultSectionSize() == 52
    ekran.close()


def test_boyut_degisince_iki_duzen_arasinda_gecis_yapilir(tkys_qapplication):
    ekran = _ekran()
    _boyutla(ekran, 1450, 800, tkys_qapplication)
    _boyutla(ekran, 1450, 600, tkys_qapplication)
    assert ekran._kompakt is True and ekran.tablo.verticalHeader().defaultSectionSize() == 40
    _boyutla(ekran, 1450, 800, tkys_qapplication)
    assert ekran._kompakt is False and ekran.tablo.rowHeight(0) == 52
    ekran.close()


def test_cok_kisa_ekranda_ust_uste_binme_yerine_kaydirma_cikar(tkys_qapplication):
    ekran = _ekran()
    _boyutla(ekran, 1366, 300, tkys_qapplication)
    assert ekran._kaydirma.verticalScrollBar().maximum() > 0
    ekran.close()
