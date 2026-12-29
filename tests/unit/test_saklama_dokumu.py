"""Saklama süresi dolan öğrencinin kayıtları silinmeden önce Excel ve PDF olarak indirilebilir."""
from openpyxl import load_workbook
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QDialog, QPushButton

from client import saklama_dokumu

app = QApplication.instance() or QApplication([])

VERI = {
    "ogrenci": {"ad_soyad": "Ayşe Kaya", "ogrenci_numarasi": "2310001", "tur_etiketi": "Danışma Masası Öğrencisi", "telefon": "0555",
                "bolum": "Psikoloji", "sinif": "3", "kullanici_adi": "ayse.k", "kayit_tarihi": "2023-09-01T10:00:00",
                "pasife_alinma_tarihi": "2024-01-15T09:00:00"},
    "faaliyetler": [{"tarih": "2023-10-05", "faaliyet": "Yüz Yüze Anket", "miktar": 3, "birim": "KİŞİ", "puan": 15.0, "aciklama": None}],
    "gorevler": [{"baslangic": "2023-10-06T09:00:00", "bitis": "2023-10-06T11:30:00", "onaylandi": True}],
}


def test_excel_dokumu_bilgileri_faaliyetleri_ve_gorevleri_icerir(tmp_path):
    yol = tmp_path / "d.xlsx"
    saklama_dokumu.dokum_yaz(VERI, str(yol), "xlsx")
    kitap = load_workbook(yol)
    assert kitap.sheetnames == ["Özet", "Faaliyetler", "Görev Kayıtları"]
    metin = [str(h.value) for satir in kitap["Özet"].iter_rows() for h in satir]
    assert "Ayşe Kaya" in metin and "2310001" in metin and "15.01.2024" in metin
    assert metin.count("Ayşe Kaya") == 1 and "Onaylanan görev süresi (saat)" in metin
    assert kitap["Faaliyetler"].max_row == 2 and kitap["Görev Kayıtları"].cell(2, 3).value == 2.5


def test_pdf_dokumu_olusur(tmp_path):
    yol = tmp_path / "d.pdf"
    saklama_dokumu.dokum_yaz(VERI, str(yol), "pdf")
    assert yol.read_bytes().startswith(b"%PDF") and yol.stat().st_size > 1000
    assert [p.name for p in tmp_path.iterdir()] == ["d.pdf"]             # geçici Excel dosyası kalmaz


def _pencerede(eylem):
    def calis():
        pencere = next(w for w in app.topLevelWidgets() if isinstance(w, QDialog) and w.isVisible())
        eylem(pencere, {d.text(): d for d in pencere.findChildren(QPushButton)})
    QTimer.singleShot(0, calis)


def test_vazgec_silmeyi_durdurur_indirince_dugme_silmeye_devam_olur(tmp_path, monkeypatch):
    _pencerede(lambda pencere, dugme: dugme["Vazgeç"].click())
    assert saklama_dokumu.kayitlari_indirme_penceresi(None, VERI) is False

    secilen = iter([str(tmp_path / "a.xlsx"), str(tmp_path / "a.pdf")])
    monkeypatch.setattr(saklama_dokumu.QFileDialog, "getSaveFileName", lambda *a, **k: (next(secilen), ""))

    def indir(pencere, dugme):
        dugme["Excel olarak indir"].click()
        dugme["PDF olarak indir"].click()
        devam = dugme["İndirmeden Devam Et"]
        assert devam.text() == "Silmeye Devam Et"
        devam.click()

    _pencerede(indir)
    assert saklama_dokumu.kayitlari_indirme_penceresi(None, VERI) is True
    assert (tmp_path / "a.xlsx").exists() and (tmp_path / "a.pdf").exists()
