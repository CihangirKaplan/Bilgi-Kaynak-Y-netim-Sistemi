"""Oda Etkinlikleri: kısa ekranda (ör. 768 piksellik sunucu monitörü) kompakt düzen; uzun ekranda eski görünüm."""
import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import client.oda_etkinlikleri_ekrani as modul

ODALAR = [{"oda_id": 1, "oda_adi": "EEG Odası", "kapasite": 4}]
PERSONELLER = [{"personel_id": 1, "kullanici_adi": "memur", "personel_kodu": "P1"}]


def _yanit(veri):
    m = MagicMock()
    m.ok = True
    m.status_code = 200
    m.json.return_value = veri
    m.text = json.dumps(veri)
    m._tkys_oturum_reddedildi = False
    return m


def _etkinlik(no, ad, gun=1):
    bas = datetime(2049, 6, 10, 13, 0) + timedelta(days=gun)
    bit = bas + timedelta(hours=1)
    return {
        "etkinlik_id": no, "oda_id": 1, "oda_adi": "EEG Odası", "organize_eden_personel_id": 1, "duzenleyen_adi": "memur",
        "etkinlik_adi": ad, "katilimci_sayisi": 5, "baslangic_zamani": bas.isoformat(), "bitis_zamani": bit.isoformat(),
        "iptal_edildi_mi": False, "gunler": [{"baslangic_zamani": bas.isoformat(), "bitis_zamani": bit.isoformat()}],
    }


def _ekran(tkys_qapplication, etkinlikler):
    veri = {"etkinlikler": etkinlikler, "toplam": len(etkinlikler), "kesildi": False}
    secenek = {"odalar": ODALAR, "personeller": PERSONELLER, "yonetebilir": True}

    def istek(metot, url, **kw):
        return _yanit(secenek if "secenekler" in url else veri)

    with patch.object(modul, "oturum_kontrollu_istek", side_effect=istek):
        return modul.OdaEtkinlikleriEkrani("http://x", "t")


def _boyutla(ekran, genislik, yukseklik, app):
    ekran.resize(genislik, yukseklik)
    ekran.show()
    app.processEvents()
    app.processEvents()


def _liste(n=25):
    return [_etkinlik(i, f"Etkinlik {i}", gun=i) for i in range(1, n + 1)]


def test_kisa_ekranda_kompakt_duzen_listeye_yer_acar(tkys_qapplication):
    ekran = _ekran(tkys_qapplication, _liste())
    _boyutla(ekran, 1366, 800, tkys_qapplication)
    assert ekran._kompakt_duzen.kompakt is False
    uzun_alan = ekran.tablo.viewport().height()
    uzun_kart = min(k.height() for k in ekran._ozet_kartlari)

    _boyutla(ekran, 1366, 650, tkys_qapplication)
    assert ekran._kompakt_duzen.kompakt is True
    assert all(k.isVisible() for k in ekran._ozet_kartlari)                 # kartlar kaybolmaz, ince satıra iner
    assert max(k.height() for k in ekran._ozet_kartlari) < uzun_kart - 15
    assert ekran.tablo.verticalHeader().defaultSectionSize() == 40
    assert ekran.tablo.viewport().height() // 40 >= uzun_alan // 52
    ekran.close()


def test_gecis_iki_yonlu_ve_satir_yuksekligi_geri_gelir(tkys_qapplication):
    ekran = _ekran(tkys_qapplication, _liste())
    _boyutla(ekran, 1366, 600, tkys_qapplication)
    assert ekran._kompakt_duzen.kompakt is True and ekran.tablo.rowHeight(0) == 40
    _boyutla(ekran, 1366, 800, tkys_qapplication)
    assert ekran._kompakt_duzen.kompakt is False and ekran.tablo.rowHeight(0) == 52
    ekran.close()


def test_cok_kisa_ekranda_ust_uste_binme_yerine_kaydirma_cikar(tkys_qapplication):
    ekran = _ekran(tkys_qapplication, _liste())
    _boyutla(ekran, 1366, 300, tkys_qapplication)
    assert ekran._kaydirma.verticalScrollBar().maximum() > 0
    ekran.close()
