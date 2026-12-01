"""Yeni Öğrenci Ekle penceresi: telefon alanı ipucu ile örneği çelişmez, yazdıkça biçimlenir; pencere okunaklı ve kullanışlı.

Canlı doğrulamada telefon alanı "Örn: 05551234567 (başına 0 yazmadan 10 hane de olur)" diyordu: örnek 0 ile başlıyor, açıklama 0'sız yaz diyor.
"Kullanıcı & Personel" ekranındaki gibi "(555) 123 45 67" biçimi kullanılır. Ağ taklit edilir.
"""
import inspect
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtTest import QTest

import client.ogrenci_dialog as od
from client.ogrenci_dialog import OgrenciEkleDialog, TELEFON_IPUCU


@pytest.fixture
def dialog(tkys_qapplication):
    d = OgrenciEkleDialog("http://x", "t", kullanici_sayfasi_acilabilir=True)
    d.show()
    yield d
    d.close()


def _yanit(durum=200):
    y = MagicMock(status_code=durum, _tkys_oturum_reddedildi=False)
    y.json.return_value = {}
    return y


def _yaz(d, telefon):
    d.le_telefon.setFocus()
    QTest.keyClicks(d.le_telefon, telefon)


def _kaydet(d):
    with patch.object(od, "oturum_kontrollu_istek", return_value=_yanit()) as istek, patch.object(od, "basari_bildirimi"), \
            patch.object(od.QMessageBox, "warning") as uyari:
        d.kaydet_tiklandi()
    return istek, uyari


def test_telefon_ornegi_ve_aciklamasi_celismez(dialog):
    ornek = dialog.le_telefon.placeholderText()
    assert ornek == "(555) 123 45 67"                         # örnek 0 ile başlamaz
    assert not ornek.lstrip("( ").startswith("0") and "05551234567" not in ornek
    assert "0 yazmanız gerekmez" in TELEFON_IPUCU and dialog.lbl_telefon_ipucu.text() == TELEFON_IPUCU
    assert "(Örn: 555 123 45 67)" in od.TELEFON_HATASI          # hata metnindeki örnek de aynı biçimde, 0'sız


@pytest.mark.parametrize("yazilan", ["5551234567", "05551234567", "555 123 45 67", "(555) 123 45 67", "0555 123 45 67"])
def test_telefon_yazdikca_ayni_bicime_girer_ve_11_hane_gonderilir(dialog, yazilan):
    dialog.le_ad_soyad.setText("Ayşe Kaya")
    dialog.le_ogrenci_no.setText("2310001")
    _yaz(dialog, yazilan)
    assert dialog.le_telefon.text() == "(555) 123 45 67"
    istek, uyari = _kaydet(dialog)
    uyari.assert_not_called()
    assert istek.call_args.kwargs["json"]["telefon"] == "05551234567"


def test_eksik_hane_kirmizi_ipucu_gosterir_tamamlaninca_normale_doner(dialog):
    _yaz(dialog, "55512")
    assert dialog.lbl_telefon_ipucu.text() == "5 / 10 hane yazıldı." and dialog.lbl_telefon_ipucu.objectName() == "ipucuHata"
    _yaz(dialog, "34567")
    assert dialog.lbl_telefon_ipucu.text() == TELEFON_IPUCU and dialog.lbl_telefon_ipucu.objectName() == "ipucu"


def test_eksik_haneli_telefon_kaydedilmez_ve_uyari_ayni_kurali_soyler(dialog):
    dialog.le_ad_soyad.setText("Ayşe Kaya")
    dialog.le_ogrenci_no.setText("2310001")
    _yaz(dialog, "55512")
    istek, uyari = _kaydet(dialog)
    istek.assert_not_called()
    assert "10 haneli" in uyari.call_args.args[2] and "başına 0 yazmanız gerekmez" in uyari.call_args.args[2]


def test_telefon_bos_birakilabilir(dialog):
    dialog.le_ad_soyad.setText("Ayşe Kaya")
    dialog.le_ogrenci_no.setText("2310001")
    istek, uyari = _kaydet(dialog)
    assert istek.call_args.kwargs["json"]["telefon"] == ""


def test_telefon_alanina_harf_yazilamaz_ve_ogrenci_no_yalniz_rakam(dialog):
    _yaz(dialog, "5a5b5")
    assert dialog.le_telefon.text() == "(555"
    dialog.le_ogrenci_no.setFocus()
    QTest.keyClicks(dialog.le_ogrenci_no, "12ab3")
    assert dialog.le_ogrenci_no.text() == "123"


def test_pencere_sistem_temasindan_bagimsiz_acik_renklidir(dialog):
    stil = dialog.styleSheet()
    assert "QDialog { background: #F4F7FC; }" in stil and "QLabel#alanAdi" in stil
    assert "QFrame#bilgiKutusu QLabel#bilgiRozeti" in stil          # rozet, kutudaki genel etiket kuralı yüzünden düz yazı kalmasın


def test_danisma_masasi_bilgisi_ve_baglanti_dugmesi_korunur_emoji_yok(dialog):
    assert "Kullanıcı & Personel" in dialog.lbl_bilgi.text() and "Danışma Öğrencisi" in dialog.lbl_bilgi.text()
    assert dialog.btn_kullanici_sayfasi.text() == "Kullanıcı && Personel sayfasına git" and not dialog.btn_kullanici_sayfasi.isHidden()
    kaynak = inspect.getsource(od)
    assert not any(e in kaynak for e in ("👥", "ℹ", "📞"))


def test_enter_tusu_yanlislikla_kaydetmez(dialog):
    for dugme in (dialog.btn_kaydet, dialog.btn_vazgec, dialog.btn_kullanici_sayfasi):
        assert not dugme.autoDefault() and not dugme.isDefault(), dugme.text()


def test_alan_adlari_ve_zorunlu_alan_isaretleri(dialog):
    etiketler = [e.text() for e in dialog.findChildren(od.QLabel) if e.objectName() == "alanAdi"]
    assert etiketler == ["Ad Soyad (*)", "Öğrenci No (*)", "Öğrenci Türü (*)", "Telefon", "Bölüm", "Sınıf"]
