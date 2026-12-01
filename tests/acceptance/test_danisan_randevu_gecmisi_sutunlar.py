"""Danışanlar > Randevular sekmesi: durum rozeti ve oda adı kırpılmaz (dar ekranlarda 'Tamamlandı' iki yandan kesiliyor, oda adı 'sec_o...' kalıyordu)."""
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtWidgets import QApplication, QLabel

import client.danisanlar_ekrani as modul
import client.randevu_ekranlari as rmodul
from client.danisanlar_ekrani import DanisanlarEkrani

KOD = "DAN-2026-0001"
UZUN_ODA = "Gorusme Odasi Deneme-1"


def _zaman(gun, saat=10):
    taban = datetime.now().replace(hour=saat, minute=0, second=0, microsecond=0)
    return (taban + timedelta(days=gun)).isoformat()


def _randevu(no, durum, gun):
    return {"randevu_id": no, "danisan_kod_id": KOD, "psikolog_id": 3, "oda_id": 2, "durum": durum,
            "baslangic_zamani": _zaman(gun), "bitis_zamani": _zaman(gun, 11)}


def _cevap(veri):
    yanit = MagicMock()
    yanit.status_code = 200
    yanit.json.return_value = veri
    yanit._tkys_oturum_reddedildi = False
    return yanit


def _sunucu(metot, url, **kwargs):
    if url.endswith("/api/danisan-kodlari"):
        return _cevap([{"danisan_kod_id": KOD, "ucretli_mi": True, "istisna_turu": "YOK", "aktif_mi": True,
                        "olusturulma_tarihi": _zaman(-30), "olusturan_psikolog_id": 3}])
    if url.endswith("/api/randevular"):
        return _cevap([_randevu(1, "PLANLANDI", 1), _randevu(2, "TAMAMLANDI", -1), _randevu(3, "GELMEDI", -2), _randevu(4, "IPTAL_EDILDI", -3)])
    if url.endswith("/api/psikologlar"):
        return _cevap([{"personel_id": 3, "ad_soyad": "Ayşe Yılmaz", "kullanici_id": 103}])
    if url.endswith("/api/odalar"):
        return _cevap([{"oda_id": 2, "oda_adi": UZUN_ODA, "kapasite": 1, "aktif_mi": True}])
    return _cevap([])


@pytest.fixture(autouse=True)
def sunucu_yamasi():
    with patch.object(modul, "oturum_kontrollu_istek", side_effect=_sunucu), patch.object(rmodul, "oturum_kontrollu_istek", side_effect=_sunucu):
        yield


def _ekran(genislik=1100, yukseklik=650):
    ekran = DanisanlarEkrani("http://testserver", "TOKEN", 11)
    ekran.resize(genislik, yukseklik)
    ekran.show()
    QApplication.processEvents()
    kodlar = [ekran.tablo.item(i, 0).text() for i in range(ekran.tablo.rowCount())]
    ekran.tablo.selectRow(kodlar.index(KOD))
    QApplication.processEvents()
    QApplication.processEvents()
    return ekran


def test_durum_rozetleri_hucreye_tam_sigar(tkys_qapplication):
    ekran = _ekran()
    tablo = ekran.gecmis_tablosu
    assert tablo.rowCount() == 4
    for satir in range(4):
        kap = tablo.cellWidget(satir, 3)
        rozet = kap.findChild(QLabel)
        assert kap.width() >= rozet.sizeHint().width()                    # hücre rozetten dar olursa kenarlar kırpılır
        assert kap.height() >= rozet.sizeHint().height()                  # alt kenar kesilmez
        assert rozet.width() >= rozet.sizeHint().width()
    ekran.close()


def test_oda_adi_tamamen_gorunur_ve_ipucunda_tam_ad_var(tkys_qapplication):
    ekran = _ekran()
    tablo = ekran.gecmis_tablosu
    metin = tablo.item(0, 2).text()
    assert metin == UZUN_ODA
    assert tablo.item(0, 2).toolTip() == UZUN_ODA
    sigan = tablo.fontMetrics().horizontalAdvance(metin) + 24             # yazı + hücre iç boşluğu
    assert tablo.columnWidth(2) >= sigan, (tablo.columnWidth(2), sigan)
    ekran.close()


def test_detay_paneli_liste_ile_esit_pay_alir(tkys_qapplication):
    ekran = _ekran(genislik=1050)
    sol, sag = ekran.bolucu.sizes()
    assert sag >= 470 and abs(sol - sag) < 120, (sol, sag)
    ekran.close()
