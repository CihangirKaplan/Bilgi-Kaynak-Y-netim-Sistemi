"""Bütün ekranların tek tek incelenmesinde bulunan küçük sorunların düzeltmeleri:
zil satırlarının sağdan kesilmemesi, zildeki kişisel satırın düzgün Türkçe cümle olması, pencere başlıklarında iç kod (APT-002, ROOM-001)
olmaması ve bakım maliyetinde anlaşılamayan yazının sessizce 0 TL kaydedilmemesi."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QPushButton

from client.bildirim_paneli import BildirimPaneli, BildirimSatiri, satirlara_bol
from client.cihaz_bakim_ekranlari import maliyet_coz
from client.main_window import gunluk_bildirim_metni


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


# ------------------------------------------------------------------ zildeki kişisel satır
@pytest.mark.parametrize("ad,bugun,yarin,beklenen", [
    ("randevunuz", 2, 0, "Bugün 2 randevunuz var"),
    ("randevunuz", 0, 1, "Yarın 1 randevunuz var"),
    ("randevunuz", 2, 1, "Bugün 2, yarın 1 randevunuz var"),
    ("cihaz rezervasyonunuz", 0, 3, "Yarın 3 cihaz rezervasyonunuz var"),
])
def test_zildeki_gunluk_satir_duzgun_cumledir(ad, bugun, yarin, beklenen):
    assert gunluk_bildirim_metni(ad, bugun, yarin) == beklenen


def test_cihaz_rezervasyonu_satiri_yine_cihaz_ikonuyla_gorunur():
    from client.bildirim_ikonlari import bildirim_ikonu
    assert bildirim_ikonu("Günlük", gunluk_bildirim_metni("cihaz rezervasyonunuz", 0, 1))[1] == "chip"
    assert bildirim_ikonu("Günlük", gunluk_bildirim_metni("randevunuz", 1, 0))[1] == "calendar"


# ------------------------------------------------------------------ zil satırları sağdan kesilmez
def test_satirlara_bol_kelime_kaybetmez_ve_uc_satiri_gecmez():
    sigar = lambda s: len(s) <= 25
    assert satirlara_bol("kısa metin", sigar) == ["kısa metin"]
    satirlar = satirlara_bol("CHZ-003 - Sanal Gerçeklik Gözlüğü — Bakım (5 gün gecikti)", sigar)
    assert len(satirlar) == 3 and all(sigar(s) for s in satirlar) and " ".join(satirlar).split() == "CHZ-003 - Sanal Gerçeklik Gözlüğü — Bakım (5 gün gecikti)".split()
    uzun = satirlara_bol(" ".join(["kelime"] * 40), sigar)
    assert len(uzun) == 3 and uzun[-1].endswith("…") and all(sigar(s) for s in uzun)
    assert satirlara_bol("Çokçokçokçokçokçokuzunkelime", sigar)[0].endswith("…")


def test_uzun_bildirim_alt_satira_gecer_ok_gorunur_satir_uzar(qt_app):
    uzun = "CHZ-008 - Çok Kanallı Uzun Adlı Polisomnografi Kayıt ve Analiz Sistemi — Kalibrasyon (12 gün kaldı)"
    panel = BildirimPaneli([("Cihaz Uyarıları", "2 açık arıza kaydı çözüm bekliyor.", "Arıza Kayıtları"),
                            ("Cihaz Uyarıları", uzun, "Bakım ve Kalibrasyon")], 2, False, lambda hedef: None)
    kisa_satir, uzun_satir = panel.findChildren(BildirimSatiri)
    assert kisa_satir.text() == "2 açık arıza kaydı çözüm bekliyor.   →"                 # sığan satır aynen kalır
    assert "\n" in uzun_satir.text() and uzun_satir.text().endswith("→")
    assert uzun_satir.text().replace("\n", " ").replace("   →", "").split() == uzun.split()  # hiçbir kelime kaybolmaz
    olcu = uzun_satir.fontMetrics()
    genislik = panel.width() - 2 * 12 - 2 - 2 * 16 - 4 - BildirimSatiri.YATAY_PAY
    assert all(olcu.horizontalAdvance(s) <= genislik for s in uzun_satir.text().split("\n"))
    assert uzun_satir.sizeHint().height() > kisa_satir.sizeHint().height() >= 45           # iki satırlık yazı kırpılmaz
    assert uzun_satir.toolTip() == uzun                                                    # tam metin ipucunda da var
    panel.deleteLater()


def test_okudum_dugmeli_duyuru_satiri_daha_dar_sigdirilir(qt_app):
    metin = "Cuma günü bütün cihazların bakımı yapılacaktır, lütfen hazırlıklı olun"
    panel = BildirimPaneli([("Duyurular", metin, "Ana Kontrol Paneli", {"duyuru_id": 7})], 1, False, lambda hedef: None,
                           duyuru_okundu=lambda kimlik: True)
    satir = panel.findChildren(BildirimSatiri)[0]
    okudum = panel.findChild(QPushButton, "duyuruOkunduDugmesi")
    genislik = panel.width() - 2 * 12 - 2 - 2 * 16 - 4 - okudum.sizeHint().width() - 6 - BildirimSatiri.YATAY_PAY
    assert all(satir.fontMetrics().horizontalAdvance(s) <= genislik for s in satir.text().split("\n"))
    satir.click()                                                                          # satır yine tıklanabilir
    panel.deleteLater()


# ------------------------------------------------------------------ pencere başlıklarında iç kod yok
def test_yeni_oda_ve_yeni_randevu_pencere_basliginda_ic_kod_yok():
    kok = os.path.join(os.path.dirname(__file__), "..", "..", "client")
    for dosya, kod in (("oda_yonetimi.py", "ROOM-001"), ("randevu_ekranlari.py", "APT-002")):
        with open(os.path.join(kok, dosya), encoding="utf-8") as f:
            satirlar = [s for s in f if "setWindowTitle" in s]
        assert satirlar and not any(kod in s for s in satirlar), dosya


# ------------------------------------------------------------------ bakım maliyeti
@pytest.mark.parametrize("metin,beklenen", [
    ("", 0.0), ("  ", 0.0), ("0", 0.0), ("1250", 1250.0), ("1.250", 1250.0), ("1.250,50", 1250.5),
    ("10,50", 10.5), ("1250.5", 1250.5), ("850.0", 850.0), ("1 250 TL", 1250.0), ("₺300", 300.0),
])
def test_maliyet_turkce_yazimlari_anlar(metin, beklenen):
    assert maliyet_coz(metin) == pytest.approx(beklenen)


@pytest.mark.parametrize("metin", ["bin lira", "12a", "-5", "nan", "inf", "1,2,3"])
def test_anlasilamayan_maliyet_sessizce_sifir_olmaz(metin):
    assert maliyet_coz(metin) is None


def test_bakim_formu_anlasilamayan_maliyette_uyarir_ve_kaydetmez(qt_app):
    from unittest.mock import patch
    import client.cihaz_bakim_ekranlari as cbe
    with patch.object(cbe.YeniBakimFormu, "cihazlari_yukle", lambda self: None):                # sunucuya bağlanmadan açılır
        form = cbe.YeniBakimFormu("http://sunucu", "belirtec")
    form.txt_kisi.setText("Ece Yılmaz")
    form.txt_islem.setPlainText("Periyodik bakım")
    form.txt_maliyet.setText("bin lira")
    with patch.object(cbe.QMessageBox, "warning") as uyari, patch.object(cbe, "cakisma_cozumlu_istek") as istek:
        form.kaydet()
    assert uyari.call_args[0][2] == cbe.MALIYET_UYARISI and not istek.called          # sunucuya hiç gitmez
    form.deleteLater()
