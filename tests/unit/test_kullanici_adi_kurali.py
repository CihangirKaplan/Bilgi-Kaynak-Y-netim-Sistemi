"""Kullanıcı adı kuralı: 12 Türkçe harf serbest, taklit harfler yasak; çakışma ve giriş 'iskelet' üzerinden (Python ve SQL aynı sonucu verir)."""
import unicodedata

import pytest
from pydantic import ValidationError

import client.k_personel_ekranlari as istemci
import server.kullanici_adi_kurali as kural
from server.kullanici_adi_kurali import (
    KULLANICI_ADI_MESAJI, iskelet_sql, kullanici_adi_uygun_mu, kullanici_adini_normallestir, kullanici_iskeleti, turkce_kucuk,
)
from server.modeller import GirisModeli, KullaniciOlusturModeli, ParolaSifirlamaTalebiModeli
from server.parola_politikasi import parola_ihlalleri


@pytest.mark.parametrize("ad", ["ali", "çağrı", "Işık.Çelik", "ÖMER_ÜSTÜN", "sec_psikolog_yardımcısı", "İpek-Ğümüş", "ş1ü", "x" * 100, "a1b",
                                " Fatma BAYRAM".strip(), "Fatma BAYRAM", "ali veli", "Ayşe Nur Yılmaz", "a b", "Ali.Veli Kaya", "x " * 49 + "x"])
def test_gecerli_adlar(ad):
    assert kullanici_adi_uygun_mu(ad)
    assert KullaniciOlusturModeli(kullanici_adi=ad, rol_id=2).kullanici_adi == ad


@pytest.mark.parametrize("ad", [
    "ab", "x" * 101, ".ali", "ali.", "_ali", "ali_", "-ali", "ali-", "ali@x", "ali/veli", "a\tb", "ali\x00",
    "аli", "alι", "ɑli", "ali̇", "ʻali", "ali​veli", "ａli",     # Kiril a, Yunan iota, Latin alfa, birleşik nokta, kesme, sıfır genişlik, tam genişlik a
])
def test_gecersiz_adlar_turkce_mesajla_reddedilir(ad):
    assert not kullanici_adi_uygun_mu(ad)
    with pytest.raises(ValidationError) as hata:
        KullaniciOlusturModeli(kullanici_adi=ad, rol_id=2)
    assert KULLANICI_ADI_MESAJI in str(hata.value)


@pytest.mark.parametrize("ad", [
    " ali veli", "ali veli ", "ali  veli", "ali   veli", "ali veli  ", "ali .veli", "ali. veli", "ali -veli", "ali_ veli", "ali _veli",
    "ali veli.", ".ali veli", "ali\u00a0veli", "ali\u2003veli", "ali\u3000veli", "ali\tveli", "ali\nveli", "ali\u200bveli",
    "a" + " " * 98 + "b", "ali  ", "  ali", "a li x ", "x " * 50,
])
def test_bosluk_yalnizca_kelimeler_arasinda_tek_ve_ascii_olabilir(ad):
    """Baş/son boşluk, art arda boşluk, noktalamaya bitişik boşluk ve boşluğa benzeyen özel karakterler (NBSP, geniş boşluk) reddedilir."""
    assert not kullanici_adi_uygun_mu(ad)


def test_model_bas_son_bosluğu_kirpar_ama_icerideki_cift_bosluğu_reddeder():
    assert KullaniciOlusturModeli(kullanici_adi="  Fatma BAYRAM  ", rol_id=2).kullanici_adi == "Fatma BAYRAM"
    assert GirisModeli(kullanici_adi=" Fatma BAYRAM ", parola="x").kullanici_adi == "Fatma BAYRAM"
    with pytest.raises(ValidationError):
        KullaniciOlusturModeli(kullanici_adi="Fatma  BAYRAM", rol_id=2)


def test_bosluklu_ad_ile_alt_cizgili_ad_ayri_hesaptir():
    """İskelette boşluk korunur: 'Fatma BAYRAM' ve 'Fatma_BAYRAM' çakışmaz; yalnızca büyük/küçük harf ve Türkçe harf farkı çakışır."""
    assert kullanici_iskeleti("Fatma BAYRAM") == "fatma bayram"
    assert kullanici_iskeleti("Fatma BAYRAM") != kullanici_iskeleti("Fatma_BAYRAM")
    assert kullanici_iskeleti("Fatma BAYRAM") != kullanici_iskeleti("FatmaBAYRAM")
    assert kullanici_iskeleti("fatma bayram") == kullanici_iskeleti("FATMA BAYRAM")
    assert kullanici_iskeleti("Işık Çelik") == kullanici_iskeleti("isik celik")


def test_istemci_temizleme_bosluklari_teke_indirir():
    assert istemci._kullanici_adi_temizle("  Fatma   BAYRAM  ") == "Fatma BAYRAM"
    assert istemci._kullanici_adi_temizle("Fatma\u00a0BAYRAM") == "Fatma BAYRAM"
    assert istemci._kullanici_adi_temizle("ali . veli") == "ali veli"
    assert istemci.kullanici_adi_hatasi("Fatma BAYRAM") is None
    metin, oneri = istemci.kullanici_adi_hatasi("Fatma  BAYRAM")
    assert oneri == "Fatma BAYRAM" and "Fatma BAYRAM" in metin


def test_nfd_yazim_nfc_ye_cevrilir_ve_kabul_edilir():
    nfd = unicodedata.normalize("NFD", "şükrü")
    assert nfd != "şükrü" and len(nfd) > len("şükrü")
    model = KullaniciOlusturModeli(kullanici_adi=nfd, rol_id=2)
    assert model.kullanici_adi == "şükrü" and len(model.kullanici_adi) == 5
    assert GirisModeli(kullanici_adi=nfd, parola="x").kullanici_adi == "şükrü"
    assert ParolaSifirlamaTalebiModeli(kullanici_adi=nfd).kullanici_adi == "şükrü"
    assert kullanici_adini_normallestir("  ali ") == "ali"


def test_iskelet_turkce_harf_ve_buyuk_kucuk_harfi_birlestirir():
    assert kullanici_iskeleti("Yardımcı") == kullanici_iskeleti("yardimci") == kullanici_iskeleti("YARDIMCI") == "yardimci"
    assert kullanici_iskeleti("admın") == kullanici_iskeleti("ADMİN") == kullanici_iskeleti("Admin") == "admin"
    assert kullanici_iskeleti("ÇağlaŞÜ") == "caglasu"
    assert kullanici_iskeleti("a1-b_c.d") == "a1-b_c.d"                     # rakam ve ayırıcılar değişmez
    assert kullanici_iskeleti("Iİıi") == "iiii"                              # Türkçe'deki dört i/ı biçimi aynı iskelete iner


def test_iskelet_dil_ayarindan_bagimsiz_sabit_tabloyla_cikar():
    """'I'.lower() Türkçe ayarda 'ı' olurdu; iskelet açık tablo kullandığı için hiçbir ortamda değişmez."""
    assert "lower" not in iskelet_sql("x").lower()
    assert iskelet_sql("%s").count("%s") == 1
    assert kural.TURKCE_HARFLER == "çğıöşüÇĞİÖŞÜ" and len(kural._TURKCE_KARSILIK) == len(kural.TURKCE_HARFLER)


def test_turkce_kucuk_harf_kurali():
    assert turkce_kucuk("IŞIK İSTANBUL") == "ışık istanbul"


def test_parola_kullanici_adini_turkce_harfsiz_yazimla_da_iceremez():
    assert "Şifre kullanıcı adınızı içeremez." in parola_ihlalleri("Zx9yardimci!Q", "yardımcı")
    assert "Şifre kullanıcı adınızı içeremez." in parola_ihlalleri("Zx9YARDIMCI!Q", "Yardımcı")
    assert "Şifre kullanıcı adınızı içeremez." not in parola_ihlalleri("Zx9!kQp7wLm", "Yardımcı")


def test_istemci_ve_sunucu_ayni_kurali_kullanir():
    """İstemci sunucuya gitmeden önce denetler; iki kural ayrışırsa kullanıcı anlaşılmaz hata görür. Bu test ayrışmayı yakalar."""
    assert istemci.KULLANICI_ADI_DESENI.pattern == kural.KULLANICI_ADI_DESENI
    assert istemci.TURKCE_HARFLER == kural.TURKCE_HARFLER
    for ad in ["ali", "çağrı", "ab", "ali veli", "аli", "Işık.Çelik", "ali.", "x" * 101, "Fatma BAYRAM", "ali  veli", " ali", "ali ", "ali\u00a0veli", "a b"]:
        assert (istemci.kullanici_adi_hatasi(ad) is None) == kullanici_adi_uygun_mu(ad), ad
    assert istemci.turkce_kucuk("İİIı") == kural.turkce_kucuk("İİIı")
