"""Arayüz tutarlılığı: Öğrenciler düğmeleri seçime bağlı, menü adı tek, Denetim işlem seçici ok simgesi, Danışma raporu ortak görünüm."""
import json
from unittest.mock import MagicMock, patch

from PySide6.QtCore import Qt

import client.ogrenci_yonetim_ekrani as ogrenci_modul
import client.audit_kayitlari_ekrani as audit_modul
import client.danisma_masasi_raporlari as danisma_modul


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


def test_ogrenci_dugmeleri_secim_yokken_pasif_secilince_aktif(tkys_qapplication):
    with patch.object(ogrenci_modul, "oturum_kontrollu_istek", return_value=_yanit([_ogrenci(1), _ogrenci(2)])), \
            patch.object(ogrenci_modul.QMessageBox, "information", lambda *a, **k: 0):
        ekran = ogrenci_modul.OgrenciYonetimEkrani("http://x", "t")
        ekran.yenile()
    assert not ekran.aktiflik_btn.isEnabled() and not ekran.detay_btn.isEnabled()
    assert ekran.aktiflik_btn.toolTip()                                      # nedenini söyler
    ekran.tablo.selectRow(0)
    assert ekran.aktiflik_btn.isEnabled() and ekran.detay_btn.isEnabled()
    ekran.tablo.clearSelection()
    assert not ekran.aktiflik_btn.isEnabled()


def test_ogrenci_grup_suzgeci_ilk_secenegi_gruplari_anlatir(tkys_qapplication):
    with patch.object(ogrenci_modul, "oturum_kontrollu_istek", return_value=_yanit([_ogrenci(1)])):
        ekran = ogrenci_modul.OgrenciYonetimEkrani("http://x", "t")
    assert ekran.grup.itemText(0) == "Tüm Gruplar"


def test_pasif_ogrenci_karti_alarm_rengi_degil_notr(tkys_qapplication):
    with patch.object(ogrenci_modul, "oturum_kontrollu_istek", return_value=_yanit([_ogrenci(1)])):
        ekran = ogrenci_modul.OgrenciYonetimEkrani("http://x", "t")
    assert ekran._ozet_renkleri["passive"] == "#64748B"


def test_menu_adi_tek_denetim_kayitlari():
    from client.main_window import MENU
    adlar = [oge["ad"] for _grup, ogeler in MENU for oge in ogeler]
    assert "Denetim Kayıtları" in adlar and "Audit Kayıtları" not in adlar


def test_islem_secici_menusu_dugmeye_bagli_degil_ok_cizilir(tkys_qapplication):
    secici = audit_modul.CokluIslemSecici()
    assert secici.menu() is None                                            # Qt'nin üçgeni/stil kuralı yok; menü tıklamayla açılır
    assert not secici._ok.isNull()


def test_danisma_raporu_ortak_gorunum(tkys_qapplication):
    with patch.object(danisma_modul, "oturum_kontrollu_istek", return_value=_yanit({"ozet": {}, "ogrenci_ozetleri": [], "oturumlar": []})), \
            patch.object(danisma_modul, "oturum_hatasi_mi", return_value=False):
        w = danisma_modul.DanismaMasasiRaporlari("http://x", "t")
    basliklar = [e.text() for e in w.findChildren(danisma_modul.QLabel) if e.objectName() == "baslik"]
    assert basliklar == ["Danışma Masası Raporları"]
    assert w.gorev_tablo.horizontalHeader().defaultAlignment() & Qt.AlignLeft
    assert not w.gorev_tablo.showGrid()
    assert w.gorev_tablo.itemDelegateForColumn(4) is not None and w.gorev_tablo.itemDelegateForColumn(5) is not None


def _gorev_listesi():
    return {"oturumlar": [{"oturum_id": i, "ogrenci_id": 1, "ad_soyad": "Danışma Test Öğrencisi", "ogrenci_numarasi": "D1",
                           "baslangic_zamani": f"2026-11-{i:02d}T10:00:00", "bitis_zamani": f"2026-11-{i:02d}T10:30:00",
                           "toplam_saniye": 1800, "durum": "TAMAMLANDI", "onaylandi_mi": i % 2 == 0} for i in range(1, 13)],
            "ozet": {"toplam": 12, "aktif": 0, "bekleyen": 6, "onaylanan": 6}}


def test_danisma_raporu_kisa_ekranda_listeyi_buyutur(tkys_qapplication):
    with patch.object(danisma_modul, "oturum_kontrollu_istek", return_value=_yanit({"ozet": {}, "ogrenci_ozetleri": [], "oturumlar": []})), \
            patch.object(danisma_modul, "oturum_hatasi_mi", return_value=False):
        w = danisma_modul.DanismaMasasiRaporlari("http://x", "t")
    w.resize(950, 545)
    w.show()
    tkys_qapplication.processEvents()
    kisa = w.gorev_tablo.verticalHeader().defaultSectionSize()
    w.resize(1300, 900)
    tkys_qapplication.processEvents()
    uzun = w.gorev_tablo.verticalHeader().defaultSectionSize()
    assert kisa < uzun                                                      # kısa ekranda satırlar daralır, liste daha çok satır gösterir
    assert w.gorev_tablo.horizontalHeader().sectionResizeMode(0).name == "Stretch"       # öğrenci adı kısaltılmaz


def test_danisma_yonetimi_ortak_gorunum_ve_kisa_ekran(tkys_qapplication):
    import client.danisma_masasi_yonetimi as yonetim_modul
    with patch.object(yonetim_modul, "oturum_kontrollu_istek", return_value=_yanit(_gorev_listesi())):
        w = yonetim_modul.DanismaMasasiYonetimi("http://x", "t")
        w.yenile_timer.stop()
        w.resize(950, 545)
        w.show()
        tkys_qapplication.processEvents()
    basliklar = [e.text() for e in w.findChildren(yonetim_modul.QLabel) if e.objectName() == "baslik"]
    assert basliklar == ["Danışma Masası Yönetimi"]
    assert not w.tablo.showGrid()
    assert w.tablo.verticalHeader().defaultSectionSize() == 36
    assert w.tablo.item(0, 3).text() == "01.11.2026 10:30"                    # saniyesiz: dar pencerede sütunlar sığar
    assert w.ekle_btn.isVisible()


def test_oda_etkinligi_baslangic_ve_bitis_tek_hucrede():
    from client.oda_etkinlikleri_ekrani import aralik_yaz
    assert aralik_yaz("2026-11-19T13:00:00", "2026-11-19T14:00:00") == "19.11.2026 13:00 – 14:00"
    assert aralik_yaz("2026-12-28T13:00:00", "2027-11-25T14:00:00") == "28.12.2026 13:00 – 25.11.2027 14:00"
    assert aralik_yaz(None, None) == "—"
