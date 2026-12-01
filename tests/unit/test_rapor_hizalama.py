"""Raporlarda başlık/değer hizası (Excel ve PDF) ve arıza metninin tekrar etmemesi."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import date, datetime

import pytest
from openpyxl import load_workbook
from PySide6.QtWidgets import QApplication

import client.rapor_cikti as rapor_cikti
from client.rapor_excel import excel_dosyasi_olustur
from client.rapor_excel_genel import excel_olustur
from server.cihaz_raporlari_api import ariza_metni


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    return QApplication.instance() or QApplication([])


VERI = {"ozet": {"bakim_sayisi": 1, "toplam_bakim_maliyeti": 1000.0, "kalibrasyon_sayisi": 0, "ariza_sayisi": 1},
        "cihazlar": [{"cihaz_id": 1, "envanter_kodu": "C-1", "cihaz_adi": "EEG", "marka_model": None, "durum": "Bakimda",
                      "sonraki_bakim_tarihi": None, "son_kalibrasyon": None}],
        "bakimlar": [{"cihaz_id": 1, "cihaz": "C-1 - EEG", "bakim_tarihi": "2026-11-24", "bakim_baslangic_tarihi": "2026-11-24",
                      "bakim_bitis_tarihi": "2026-11-30", "bakim_yapan_kisi": "Ali", "yapilan_islem": "Filtre", "maliyet": 1000.0,
                      "sonraki_bakim_tarihi": None}],
        "kalibrasyonlar": [],
        "arizalar": [{"cihaz_id": 1, "cihaz": "C-1 - EEG", "bildirim_tarihi": "2026-11-20T09:00:00", "bildiren_personel": "Ayşe",
                      "ariza_aciklamasi": "Ekran gitti", "durum": "Açık", "cozum_tarihi": None}]}


def _durum_sayfasi(tmp_path):
    yol = str(tmp_path / "c.xlsx")
    excel_dosyasi_olustur(VERI, [("Dönem", "Tümü")], yol, bugun=date(2026, 11, 27))
    kitap = load_workbook(yol)
    return yol, [s for s in kitap.worksheets if s.title != "Özet"][0] if len(kitap.worksheets) > 1 else kitap.worksheets[0]


def _baslik_satiri(sayfa, ilk_baslik):
    for satir in sayfa.iter_rows():
        if satir[0].value == ilk_baslik:
            return satir
    raise AssertionError(ilk_baslik)


def test_durum_raporunda_sayi_ve_tarih_basliklari_degerle_ayni_hizada(tmp_path):
    _, sayfa = _durum_sayfasi(tmp_path)
    baslik = _baslik_satiri(sayfa, "Cihaz")                       # BAKIM — Devam eden tablosunun sütun başlıkları
    deger = sayfa.cell(row=baslik[0].row + 1, column=1).row
    for sutun in range(1, 8):
        b, d = sayfa.cell(row=baslik[0].row, column=sutun), sayfa.cell(row=deger, column=sutun)
        if b.value in (None, ""):
            continue
        if isinstance(d.value, (int, float, datetime)):
            assert b.alignment.horizontal == "center" == d.alignment.horizontal, b.value      # sayı/tarih: başlık da ortada
        else:
            assert b.alignment.horizontal == "left" == d.alignment.horizontal, b.value        # metin: ikisi solda


def test_pdf_durum_tablosunda_baslik_ve_deger_ayni_hizayi_kullanir(tmp_path):
    yol, _ = _durum_sayfasi(tmp_path)
    kod = rapor_cikti._tablo_html("DURUM", [s for s in load_workbook(yol).worksheets if s.title != "Özet"][0])
    assert "align='right'" not in kod                              # serbest düzenli sayfada hücreler Excel hizasını izler (sağa dayalı sayı kalmaz)
    assert "align='center'" in kod and "align='left'" in kod


def test_genel_rapor_tablo_basligi_metin_sutununda_solda_sayida_ortada(tmp_path):
    yol = str(tmp_path / "g.xlsx")
    excel_olustur(yol, "R", "a", [], [("Aktarılan Kayıt", 2, "x")], [("Liste", [("Ad", None), ("Puan", None)], [["a", 1], ["b", 2]], "r")])
    sayfa = load_workbook(yol)["Liste"]
    assert sayfa["A1"].alignment.horizontal == "left" and sayfa["B1"].alignment.horizontal == "center"


@pytest.mark.parametrize("baslik,aciklama,beklenen", [
    ("Ekran gitti", "Ekran gitti", "Ekran gitti"),                    # aynı metin tekrar edilmez
    ("Ekran gitti", "  ekran gitti ", "Ekran gitti"),
    ("Ekran gitti", "Panel boş", "Ekran gitti: Panel boş"),
    ("Ekran gitti", None, "Ekran gitti"),
    (None, "Panel boş", "Panel boş"),
])
def test_ariza_metni_baslik_ve_aciklamayi_tekrarlamaz(baslik, aciklama, beklenen):
    assert ariza_metni(baslik, aciklama) == beklenen


def test_serbest_duzenli_tabloda_gorunmez_olcu_satiri_bolum_basligini_tablodan_ayirmaz(tmp_path):
    """Bölüm başlığı sayfanın dibinde yalnız kalmasın: görünmez ilk satır da başlıkla birlikte (zincirde) tutulur."""
    from openpyxl import Workbook
    from PySide6.QtGui import QTextDocument
    from PySide6.QtCore import QSizeF
    kitap = Workbook()
    sayfa = kitap.active
    sayfa.title = "Durum"
    sayfa.append(["DURUM RAPORU"])
    sayfa.append(["Cihaz", "Gün", None])                       # boş başlık hücresi: tablo serbest düzenli sayılır
    sayfa.append(["A", 1, None])
    belge = QTextDocument()
    belge.setDefaultFont(rapor_cikti._yazi_tipi(8.5))
    belge.setPageSize(QSizeF(2000, 2_000_000))
    belge.setHtml(f"<html><body>{rapor_cikti._tablo_html('Durum', sayfa)}</body></html>")
    parcalar, _ = rapor_cikti._parcalar(belge)
    tablo_parcalari = [p for p in parcalar if p.tablo is not None]
    veri_tablosu = [p for p in tablo_parcalari if p.tablo == 1]                  # tablo 0 = bölüm başlığı şeridi
    assert veri_tablosu[0].satir == 0 and veri_tablosu[0].sonraki_ile           # görünmez ölçü satırı başlıkla birlikte tutulur
