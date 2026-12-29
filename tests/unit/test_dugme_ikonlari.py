"""Düğmelerdeki emoji/simge önekleri yerine çizgi ikon; silme/iptal düğmeleri koyu gri-lacivert."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

import client.main_window as mw
from client import dugme_ikonlari as dk
from client.tkys_sidebar_refined import PATHS


@pytest.mark.parametrize("etiket,simge,yazi,ikon", [
    ("＋  Yeni Randevu", "＋", "Yeni Randevu", "plus"),
    ("+ Görev Kaydı Ekle", "+", "Görev Kaydı Ekle", "plus"),
    ("✎  Faaliyet Düzenle", "✎", "Faaliyet Düzenle", "pencil"),
    ("🗑️ Faaliyet Sil", "🗑️", "Faaliyet Sil", "trash"),
    ("🗑  Odayı Sil", "🗑", "Odayı Sil", "trash"),
    ("✕  Randevu İptal Et", "✕", "Randevu İptal Et", "close"),
    ("⏸  Aktiflik Düzenle", "⏸", "Aktiflik Düzenle", "pause"),
    ("✎  Kullanıcı Düzenle", "✎", "Kullanıcı Düzenle", "pencil"),
    ("🔁  Rol Ata / Değiştir", "🔁", "Rol Ata / Değiştir", "repeat"),
    ("🏠  Oda Yetkileri", "🏠", "Oda Yetkileri", "door"),                 # aynı simge, yazıya göre uygun ikon
    ("🏠  Ana Sayfa", "🏠", "Ana Sayfa", "home"),
    ("🔑  Parola Sıfırla", "🔑", "Parola Sıfırla", "key"),
    ("🏢  Faaliyet Birimleri", "🏢", "Faaliyet Birimleri", "building"),
    ("📋  Faaliyet Türleri", "📋", "Faaliyet Türleri", "list"),
    ("✓ Seçilen Görevi Onayla", "✓", "Seçilen Görevi Onayla", "check"),
    ("↶ Onayı Geri Al", "↶", "Onayı Geri Al", "undo"),
    ("⟳  Yenile", "⟳", "Yenile", "refresh"),
    ("↻ Raporu Getir", "↻", "Raporu Getir", "refresh"),
    ("⟳  Tekrarlı Ekle…", "⟳", "Tekrarlı Ekle…", "repeat"),
    ("ⓘ  Yardım", "ⓘ", "Yardım", "info"),
    ("←  Önceki", "←", "Önceki", "arrow-left"),
])
def test_simge_yazidan_ayrilir_ve_dogru_ikona_esleir(etiket, simge, yazi, ikon):
    assert dk.simge_ve_yazi(etiket) == (simge, yazi)
    assert dk.ikon_adi(simge, yazi) == ikon
    assert ikon in PATHS                                                 # ikon yan menüyle ortak kayıtta tanımlı


@pytest.mark.parametrize("etiket", ["Yeni Randevu", "Dışa Aktar", "☰", "", "‹", "Sonraki →"])
def test_simgesiz_yazilar_degismez(etiket):
    assert dk.simge_ve_yazi(etiket)[0] is None


def test_dugme_donusturulur_yazidan_simge_cikar_ikon_gelir_ve_ikinci_cagri_zararsiz(tkys_qapplication):
    d = QPushButton("🗑️ Faaliyet Sil")
    assert dk.ikonlu_dugme_yap(d) == "trash"
    assert d.text() == "Faaliyet Sil" and not d.icon().isNull() and d.iconSize().width() == dk.IKON_BOYUTU
    assert dk.ikonlu_dugme_yap(d) is None and d.text() == "Faaliyet Sil"


def test_ikon_rengi_dugmenin_stil_sayfasindaki_yazi_rengini_izler(tkys_qapplication):
    d = QPushButton("＋  Yeni")
    d.setStyleSheet("QPushButton { background: #1D4ED8; color: white; }")
    d.show()
    QApplication.processEvents()
    assert d.palette().buttonText().color().name() == "#ffffff"          # beyaz düğmede beyaz ikon çizilir
    d.close()


def test_uygulama_genelinde_gosterilen_dugme_otomatik_donusur(tkys_qapplication):
    dk.uygulamaya_kur()
    kap = QWidget()
    d = QPushButton("⟳  Yenile", kap)
    kap.show()
    QApplication.processEvents()
    assert d.text() == "Yenile" and not d.icon().isNull()
    kap.close()


def test_tehlikeli_etiketler_yalniz_silme_iptal_pasife_alma():
    tehlikeli = {a[0] for _, ogeler in mw.MENU for oge in ogeler for a in oge.get("aksiyon", []) if dk.etiket_tehlikeli_mi(a[0])}
    assert {dk.simge_ve_yazi(e)[1] for e in tehlikeli} == {"Randevu İptal Et", "Faaliyet Sil", "Odayı Pasife Al", "Odayı Sil", "Hesabı Sil"}
    assert not dk.etiket_tehlikeli_mi("＋  Yeni Randevu") and not dk.etiket_tehlikeli_mi(mw.ODA_AKTIF_ET_ETIKETI)


def test_menudeki_her_eylem_etiketi_ikona_cevrilebilir():
    for _, ogeler in mw.MENU:
        for oge in ogeler:
            for etiket, _ in oge.get("aksiyon", []):
                simge, yazi = dk.simge_ve_yazi(etiket)
                assert simge is not None and yazi, etiket
                assert dk.ikon_adi(simge, yazi) in PATHS, etiket


def test_oda_durum_dugmesi_geciste_ikon_ve_tehlike_stilini_gunceller(tkys_qapplication):
    d = QPushButton("x")
    d.setObjectName("aksiyonTehlike")
    tablo = MagicMock()
    satir = MagicMock(); satir.row.return_value = 0
    tablo.selectionModel.return_value.selectedRows.return_value = [satir]
    tablo.item.return_value.text.return_value = "Pasif"
    sahte = SimpleNamespace(oda_durum_butonu=d, oda_tablosu=tablo, oda_sil_butonu=None)
    mw.AnaPencere.oda_durum_butonunu_guncelle(sahte)
    assert d.text() == "Odayı Aktif Et" and d.objectName() == "aksiyon" and not d.icon().isNull()      # pasif oda: Aktif Et, mavi
    tablo.item.return_value.text.return_value = "Aktif"
    mw.AnaPencere.oda_durum_butonunu_guncelle(sahte)
    assert d.text() == "Odayı Pasife Al" and d.objectName() == "aksiyonTehlike" and not d.icon().isNull()   # aktif oda: Pasife Al, koyu gri-lacivert
