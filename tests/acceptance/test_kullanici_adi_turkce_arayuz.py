"""Kullanıcı oluşturma ekranı: Türkçe harfli ad sunucuya gider; uygunsuz ad (boşluk, Kiril...) gönderilmeden açıklamayla ve öneriyle uyarılır."""
from unittest.mock import MagicMock

import pytest
from PySide6.QtWidgets import QMessageBox

import client.k_personel_ekranlari as modul
from client.k_personel_ekranlari import KullaniciOlusturFormu, kullanici_adi_hatasi, kullanici_adi_oner, sunucu_hata_mesaji


@pytest.mark.parametrize("ad", ["sec_psikolog_yardımcısı", "çağrı", "Işık.Çelik"])
def test_turkce_harfli_adlar_uygun(ad):
    assert kullanici_adi_hatasi(ad) is None


def test_cift_bosluklu_ad_icin_oneri_uretilir():
    metin, oneri = kullanici_adi_hatasi("Ayşe  Yılmaz")
    assert oneri == "Ayşe Yılmaz" and "Önerilen ad: Ayşe Yılmaz" in metin and "Türkçe harfler dahil" in metin


def test_tek_bosluklu_ad_uygundur():
    assert kullanici_adi_hatasi("Ayşe Yılmaz") is None and kullanici_adi_hatasi("Fatma BAYRAM") is None


def test_kiril_harfi_olan_ad_kabul_edilmez_ve_adi_bozan_oneri_yapilmaz():
    metin, oneri = kullanici_adi_hatasi("аli.veli")                     # ilk harf Kiril 'а'
    assert oneri is None and "Kiril" in metin and "Önerilen" not in metin


def test_cok_kisa_ad_icin_oneri_yok():
    metin, oneri = kullanici_adi_hatasi("a")
    assert oneri is None and "3-100 karakter" in metin


def test_oneri_turkce_harfleri_korur():
    assert kullanici_adi_oner("Ayşe Yılmaz") == "ayşe.yılmaz"
    assert kullanici_adi_oner("Işıl İpek") == "ışıl.ipek"


def test_sunucu_422_gerekcesi_gosterilir():
    cevap = MagicMock()
    cevap.json.return_value = {"detail": [{"msg": "Value error, Kullanıcı adı 3-100 karakter olmalı."}]}
    assert sunucu_hata_mesaji(cevap, "Sunucu hatası: Kod 422") == "Kullanıcı adı 3-100 karakter olmalı."


@pytest.fixture
def form(monkeypatch, tkys_qapplication):
    monkeypatch.setattr(modul, "atanabilir_rolleri_yukle", lambda api_url, token, combo, islem: combo.addItem("Psikolog Yardımcısı", 7))
    monkeypatch.setattr(modul.requests, "get", MagicMock(side_effect=OSError("sunucu yok")))
    pencere = KullaniciOlusturFormu("http://testserver", "TOKEN")
    pencere.combo_rol.setCurrentIndex(pencere.combo_rol.findData(7))
    yield pencere
    pencere.close()


def _kaydet(form, monkeypatch, ad, cevap=None):
    istekler, uyarilar = [], []

    def istek(yontem, url, **kw):
        istekler.append((yontem, url, kw))
        yanit = cevap or MagicMock(status_code=201)
        yanit._tkys_oturum_reddedildi = False
        if cevap is None:
            yanit.json.return_value = {"kullanici_id": 5, "personel_kodu": "PER-001", "gecici_parola": "Gecici!1234"}
        return yanit

    monkeypatch.setattr(modul, "oturum_kontrollu_istek", istek)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: uyarilar.append(a[2]) or 0)
    monkeypatch.setattr(QMessageBox, "critical", lambda *a, **k: uyarilar.append(a[2]) or 0)
    form.input_kullanici_adi.setText(ad)
    form.kaydet()
    return [i for i in istekler if i[0] == "POST"], uyarilar


def test_turkce_harfli_ad_sunucuya_gonderilir(form, monkeypatch):
    posts, uyarilar = _kaydet(form, monkeypatch, "sec_psikolog_yardımcısı")
    assert uyarilar == [] and len(posts) == 1
    assert posts[0][2]["json"]["kullanici_adi"] == "sec_psikolog_yardımcısı"


def test_uygunsuz_ad_gonderilmeden_uyarilir_ve_oneri_kutuya_yazilir(form, monkeypatch):
    posts, uyarilar = _kaydet(form, monkeypatch, "sec  psikolog")          # art arda iki boşluk
    assert posts == []
    assert len(uyarilar) == 1 and "Önerilen ad: sec psikolog" in uyarilar[0]
    assert form.input_kullanici_adi.text() == "sec psikolog"


def test_tek_bosluklu_ad_sunucuya_oldugu_gibi_gider(form, monkeypatch):
    posts, uyarilar = _kaydet(form, monkeypatch, "Fatma BAYRAM")
    assert len(posts) == 1 and posts[0][2]["json"]["kullanici_adi"] == "Fatma BAYRAM" and uyarilar == []


def test_sunucu_422_verirse_gerekce_gosterilir(form, monkeypatch):
    cevap = MagicMock(status_code=422)
    cevap.json.return_value = {"detail": [{"msg": "Value error, Kullanıcı adı 3-100 karakter olmalı."}]}
    posts, uyarilar = _kaydet(form, monkeypatch, "abc", cevap)
    assert len(posts) == 1 and uyarilar == ["Kullanıcı adı 3-100 karakter olmalı."]
