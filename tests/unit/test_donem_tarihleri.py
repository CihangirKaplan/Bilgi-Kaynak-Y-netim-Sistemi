"""Dönem listelerinde seçeneklerin yanındaki tarih yazısı ve yakından uzağa sıralama."""
import os
from datetime import date

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QDate  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox  # noqa: E402

from client.donem_tarihleri import (  # noqa: E402
    KENDINIZ_SECIN, TUM_KAYITLAR, DonemTarihDelegesi, aralik_metni, donem_listesine_tarih_ekle, secenek_aciklamasi,
)


@pytest.fixture(scope="module")
def uygulama():
    return QApplication.instance() or QApplication([])


def test_aralik_metni_bicimleri():
    assert aralik_metni(date(2026, 12, 24), date(2026, 12, 24)) == "24 Aralık 2026"
    assert aralik_metni(date(2026, 12, 1), date(2026, 12, 31)) == "1 – 31 Aralık 2026"
    assert aralik_metni(date(2026, 9, 24), date(2026, 12, 24)) == "24 Eylül – 24 Aralık 2026"
    assert aralik_metni(date(2025, 12, 24), date(2026, 1, 5)) == "24 Aralık 2025 – 5 Ocak 2026"
    assert aralik_metni(QDate(2025, 1, 1), QDate(2025, 12, 31)) == "1 Ocak – 31 Aralık 2025"
    assert aralik_metni(date(2026, 12, 31), date(2026, 12, 1)) == "1 – 31 Aralık 2026"      # ters verilse de düzgün
    assert aralik_metni(None, None) == ""


def test_secenek_aciklamasi_tumu_ve_ozel():
    assert secenek_aciklamasi("Tümü", lambda m: None) == TUM_KAYITLAR
    assert secenek_aciklamasi("Tüm tarihler", lambda m: None) == TUM_KAYITLAR
    assert secenek_aciklamasi("Tarih Aralığı", lambda m: None) == KENDINIZ_SECIN
    assert secenek_aciklamasi("Özel aralık", lambda m: None) == KENDINIZ_SECIN
    assert secenek_aciklamasi("Bu Ay", lambda m: (None, None)) == ""
    assert secenek_aciklamasi("Bu Ay", lambda m: 1 / 0) == ""                                 # hesap hata verirse liste bozulmaz


def test_delege_secenek_metnini_degistirmez(uygulama):
    kutu = QComboBox()
    kutu.addItems(["Bugün", "Tümü", "Tarih Aralığı"])
    delege = donem_listesine_tarih_ekle(kutu, lambda m: (date(2026, 12, 24), date(2026, 12, 24)) if m == "Bugün" else None)
    assert isinstance(kutu.itemDelegate(), DonemTarihDelegesi)
    assert kutu.itemText(0) == "Bugün" and kutu.currentText() == "Bugün"       # sayfaların metin kontrolleri aynen çalışır
    assert delege.aciklama(kutu.model().index(0, 0)) == "24 Aralık 2026, 00.00–23.59"
    assert delege.aciklama(kutu.model().index(1, 0)) == TUM_KAYITLAR
    assert kutu.view().minimumWidth() > 0


def _secenekler(kutu):
    return [kutu.itemText(i) for i in range(kutu.count())]


def test_sayfa_siralari_ve_varsayilanlari(uygulama):
    """Liste yakından uzağa; 'Tümü' ve 'Tarih Aralığı' sonda. Varsayılan seçili dönem eskisi gibi kalır."""
    from client import audit_kayitlari_ekrani, cihaz_raporlari_ekrani, danisma_masasi_raporlari, oda_etkinlikleri_ekrani
    from client import puan_raporu_ekrani, randevu_ekranlari

    assert puan_raporu_ekrani.DONEMLER == ["Bu Ay", "Son 6 Ay", "Bu Yıl", "Geçen Yıl", "Tümü", "Tarih Aralığı"]
    assert puan_raporu_ekrani.VARSAYILAN_DONEM == "Bu Yıl"
    assert [a for a, _ in randevu_ekranlari.DONEM_SECENEKLERI] == ["bugun", "hafta", "ay", "tumu", "ozel"]
    assert randevu_ekranlari.VARSAYILAN_DONEM == "tumu"
    for modul in (audit_kayitlari_ekrani, cihaz_raporlari_ekrani, danisma_masasi_raporlari, oda_etkinlikleri_ekrani):
        kaynak = open(modul.__file__, encoding="utf-8").read()
        assert 'addItems(["Tümü", "Bugün"' not in kaynak, modul.__name__
        assert '"Tümü", "Tarih Aralığı"' in kaynak or '"Tümü",\n            "Tarih Aralığı"' in kaynak, modul.__name__


def test_oda_etkinlikleri_hazir_aralik():
    from client.oda_etkinlikleri_ekrani import hazir_donem_araligi

    bugun = date(2026, 12, 24)                                                  # perşembe
    assert hazir_donem_araligi("Bugün", bugun) == (bugun, bugun)
    assert hazir_donem_araligi("Bu Hafta", bugun) == (date(2026, 12, 21), date(2026, 12, 27))
    assert hazir_donem_araligi("Bu Ay", bugun) == (date(2026, 12, 1), date(2026, 12, 31))
    assert hazir_donem_araligi("Tümü", bugun) is None


def test_audit_ve_danisma_hazir_aralik():
    from client.audit_kayitlari_ekrani import AuditKayitlariEkrani
    from client.danisma_masasi_raporlari import DanismaMasasiRaporlari

    bugun = QDate.currentDate()
    assert AuditKayitlariEkrani._hazir_aralik("Bugün") == (bugun, bugun)
    assert AuditKayitlariEkrani._hazir_aralik("Son 7 Gün") == (bugun.addDays(-6), bugun)
    assert AuditKayitlariEkrani._hazir_aralik("Son 30 Gün") == (bugun.addDays(-29), bugun)
    assert AuditKayitlariEkrani._hazir_aralik("Tümü") is None
    pazartesi = bugun.addDays(1 - bugun.dayOfWeek())
    assert DanismaMasasiRaporlari._hazir_aralik("Bu Hafta") == (pazartesi, bugun)
    assert DanismaMasasiRaporlari._hazir_aralik("Geçen Hafta") == (pazartesi.addDays(-7), pazartesi.addDays(-1))
    assert DanismaMasasiRaporlari._hazir_aralik("Tarih Aralığı") is None


def test_liste_sayfayi_bellekte_tutmaz(uygulama):
    """Sayfanın yöntemi verilince açılır liste sayfaya güçlü başvuru tutmaz (kapatılan sayfa silinebilir)."""
    import gc
    import weakref

    class Sayfa:
        def aralik(self, metin):
            return date(2026, 12, 24), date(2026, 12, 24)

    sayfa, kutu = Sayfa(), QComboBox()
    kutu.addItems(["Bugün"])
    delege = donem_listesine_tarih_ekle(kutu, sayfa.aralik)
    assert delege.aciklama(kutu.model().index(0, 0)) == "24 Aralık 2026, 00.00–23.59"
    referans = weakref.ref(sayfa)
    del sayfa
    gc.collect()
    assert referans() is None
    assert delege.aciklama(kutu.model().index(0, 0)) == ""


def test_tarih_yalniz_uzerine_gelinen_satirda_cizilir(uygulama):
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

    kutu = QComboBox()
    kutu.addItems(["Bugün"])
    delege = donem_listesine_tarih_ekle(kutu, lambda m: (date(2026, 12, 24), date(2026, 12, 24)))

    def ciz(cizen, durum):
        resim = QImage(420, 30, QImage.Format_ARGB32)
        resim.fill(0xFFFFFFFF)
        secenek = QStyleOptionViewItem()
        secenek.rect = QRect(0, 0, 420, 30)
        secenek.state = durum
        boya = QPainter(resim)
        cizen.paint(boya, secenek, kutu.model().index(0, 0))
        boya.end()
        return resim

    sade = QStyledItemDelegate()
    assert ciz(delege, QStyle.State_Enabled) == ciz(sade, QStyle.State_Enabled)
    vurgulu = QStyle.State_Enabled | QStyle.State_Selected
    assert ciz(delege, vurgulu) != ciz(sade, vurgulu)
