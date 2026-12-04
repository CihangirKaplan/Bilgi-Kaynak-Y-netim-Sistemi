"""Randevu Raporları yerleşimi: üst kısım kompakt, "Psikologlara Göre" ve "İptal Nedenleri" tabloları daha çok satır gösterir (1366x768 pencere)."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

import client.randevu_raporlari_ekrani as rr

VERI = {
    "ozet": {"toplam": 21, "danisan_sayisi": 11, "planlandi": 10, "sonucsuz_gecmis": 10, "tamamlandi": 5, "tamamlanma_orani": 0.833,
             "gelmedi": 1, "gelmeme_orani": 0.167, "iptal_edildi": 5},
    "psikologlar": [{"ad": f"psikolog{i}", "toplam": 10 - i, "planlandi": 2, "tamamlandi": 2, "gelmedi": 0, "iptal_edildi": 1} for i in range(8)],
    "iptal_nedenleri": [{"etiket": e, "sayi": 1, "pay": 0.2} for e in ("Kurum kapalı", "Hatalı kayıt", "Psikolog mazereti", "Danışan talebi", "Diğer")],
    "dagilimlar": {"gorusme_tipi": [{"etiket": "Yüz yüze", "sayi": 14, "pay": 0.875}, {"etiket": "Çevrimiçi", "sayi": 2, "pay": 0.125}],
                   "terapi_turu": [{"etiket": "Bireysel terapi", "sayi": 5, "pay": 0.3}, {"etiket": "Oyun terapisi", "sayi": 3, "pay": 0.2}],
                   "yas_grubu": [{"etiket": "Yetişkin", "sayi": 2, "pay": 0.1}, {"etiket": "Çocuk", "sayi": 5, "pay": 0.3}]},
}
SECENEKLER = {"psikologlar": [{"ad_soyad": "psikolog1", "personel_id": 1}], "odalar": [{"oda_adi": "Oda 1", "oda_id": 1}]}


def _yanit(veri):
    m = MagicMock(status_code=200, _tkys_oturum_reddedildi=False)
    m.json.return_value = veri
    m.raise_for_status.return_value = None
    return m


@pytest.fixture(autouse=True)
def sahte_sunucu():
    """Test boyunca ağ istekleri sahte sunucuya gider (aksi hâlde dönem değişince gerçek adrese bağlanılıp test takılır)."""
    def istek(method, url, **kw):
        return _yanit(SECENEKLER if url.endswith("/secenekler") else VERI)

    with patch.object(rr, "oturum_kontrollu_istek", side_effect=istek):
        yield


def _ekran(genislik=1290, yukseklik=650, aralik=True):
    e = rr.RandevuRaporlariEkrani("http://x", "t")
    if aralik:
        e.donem.setCurrentText("Tarih Aralığı")
    QApplication.processEvents()
    e.yenile()
    kap = QWidget()
    yerlesim = QVBoxLayout(kap)
    yerlesim.setContentsMargins(0, 0, 0, 0)
    yerlesim.addWidget(e)
    kap.resize(genislik, yukseklik)
    kap.show()
    QApplication.processEvents()
    QApplication.processEvents()
    return kap, e


def _gorunen_satir(tablo):
    return tablo.viewport().height() // tablo.verticalHeader().defaultSectionSize()


def test_ust_tablolar_1366x768_pencerede_en_az_6_satir_gosterir_eskiden_3(tkys_qapplication):
    """Ölçüm: 7 satır (normal ve geniş yazı tipinde); oran/satır yüksekliği geri alınırsa 5'e düşer. Eskiden 3 satır görünüyordu."""
    kap, e = _ekran()
    assert _gorunen_satir(e.tablo_psikolog) >= 6 and _gorunen_satir(e.tablo_neden) >= 6
    assert _gorunen_satir(e.tablo_yas) >= 2
    kap.close()


def test_ozet_kartlari_kompakt_tek_satirlik_aciklama(tkys_qapplication):
    kap, e = _ekran()
    kart = e.kartlar["toplam"][0].parentWidget()
    assert kart.height() <= 85                                                    # eskiden ~111 px
    assert e.kartlar["toplam"][1].text() == "11 danışan · 10 planlı · 10 sonuçsuz"
    assert "10 geçmiş randevunun sonucu" in e.kartlar["toplam"][1].toolTip()          # uzun açıklama fare ipucunda
    kap.close()


def test_satirlar_sikisik_ve_ust_tablolar_3e_2_oraninda_yer_alir(tkys_qapplication):
    kap, e = _ekran()
    assert e.SATIR_YUKSEKLIGI == 30 and e.tablo_psikolog.verticalHeader().defaultSectionSize() == 30
    ana = e.layout()
    paylar = [ana.stretch(i) for i in range(ana.count()) if ana.itemAt(i).layout() is not None and ana.stretch(i) > 0]
    assert paylar[-2:] == [3, 2]                                                  # Psikologlara Göre/İptal Nedenleri : Görüşme/Terapi/Yaş
    kap.close()


def test_aralik_secilince_aciklama_yazisi_kalkar_hazir_donemde_gorunur(tkys_qapplication):
    kap, e = _ekran(aralik=False)
    yazi = e.findChild(QLabel, "donemIpucu")
    assert yazi is not None and yazi.isVisible()
    e.donem.setCurrentText("Tarih Aralığı")
    assert not yazi.isVisible()
    kap.close()
    kap, e = _ekran(aralik=True)
    assert not e.findChild(QLabel, "donemIpucu").isVisible()                      # tarih aralığında yer tutmaz
    kap.close()
