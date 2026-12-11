"""Kullanıcı adı kuralı: İngilizce harf ve rakamların yanında 12 Türkçe harf (ç ğ ı ö ş ü Ç Ğ İ Ö Ş Ü) kullanılabilir.
Kelimeler arasına TEK boşluk konabilir ('Fatma BAYRAM'); başta/sonda boşluk, art arda boşluk ve boşluğa benzeyen özel karakterler
(görünmez/geniş boşluklar) kabul edilmez. 'Fatma BAYRAM' ile 'Fatma_BAYRAM' ayrı hesaplardır (iskelette boşluk korunur).

Güvenlik ve tutarlılık için üç ilke:
1. İzin verilen kümenin dışındaki her harf (Kiril, Yunan vb. Latin'e benzeyen harfler) reddedilir; ad kaydedilmeden önce Unicode NFC biçimine
   getirilir ('s' + birleşik çengel gibi iki parçalı yazımlar tek 'ş' olur).
2. Çakışma ve giriş karşılaştırması "iskelet" üzerinden yapılır: Türkçe harfler İngilizce karşılığına, büyük harfler küçüğe çevrilir
   ('Yardımcı' ve 'yardimci' aynı iskelete sahiptir). Böylece 'admın' ile 'admin' gibi birbirine benzeyen iki hesap açılamaz ve
   kullanıcı Türkçe klavyesiz de girebilir.
3. İskelet, veritabanının dil ayarına bağlı LOWER() yerine açık harf tablosuyla çıkarılır: Python ve PostgreSQL (Türkçe ayarlı Windows dahil)
   her zaman aynı sonucu verir. 'I' harfi Türkçe ayarda 'ı' olmaz.
"""
import re
import unicodedata

TURKCE_HARFLER = "çğıöşüÇĞİÖŞÜ"
_TURKCE_KARSILIK = "cgiosucgiosu"                      # TURKCE_HARFLER ile aynı sırada
_BUYUK = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_KUCUK = "abcdefghijklmnopqrstuvwxyz"

_HARF_SINIFI = "A-Za-z0-9" + TURKCE_HARFLER
# Her kelime harf/rakamla başlar ve biter; kelimeler tek bir ASCII boşlukla ayrılır. (Pydantic'in Rust regex motoru için
# bakış ileri/geri kullanılmadı.)
_KELIME = rf"[{_HARF_SINIFI}](?:[{_HARF_SINIFI}._-]*[{_HARF_SINIFI}])?"
KULLANICI_ADI_DESENI = rf"^{_KELIME}(?: {_KELIME})*$"
EN_AZ_UZUNLUK, EN_COK_UZUNLUK = 3, 100

KULLANICI_ADI_MESAJI = (
    "Kullanıcı adı 3-100 karakter olmalı; harf (Türkçe harfler dahil), rakam, nokta, alt çizgi, tire ve kelimeler arasında tek boşluk "
    "içerebilir. Başı ve sonu harf ya da rakam olmalıdır; başta/sonda boşluk ve art arda boşluk olmaz. "
    "Başka dillerin harfleri (Kiril, Yunan vb.) kullanılamaz. Örnek: Fatma BAYRAM"
)

_ISKELET_TABLOSU = str.maketrans(TURKCE_HARFLER + _BUYUK, _TURKCE_KARSILIK + _KUCUK)
_DESEN = re.compile(KULLANICI_ADI_DESENI)


def kullanici_adini_normallestir(ad):
    """Baş/son boşluğu kırpar ve Unicode NFC biçimine getirir. Metin değilse olduğu gibi döner."""
    if not isinstance(ad, str):
        return ad
    return unicodedata.normalize("NFC", ad.strip())


def kullanici_adi_uygun_mu(ad):
    return isinstance(ad, str) and EN_AZ_UZUNLUK <= len(ad) <= EN_COK_UZUNLUK and _DESEN.fullmatch(ad) is not None


def kullanici_iskeleti(ad):
    """Çakışma/giriş karşılaştırma anahtarı: NFC, Türkçe harfler İngilizce karşılığına, büyük harfler küçüğe. Dile ve ayara bağlı değildir."""
    return unicodedata.normalize("NFC", ad).translate(_ISKELET_TABLOSU)


def iskelet_sql(ifade):
    """`kullanici_iskeleti` ile birebir aynı işlemi PostgreSQL'de yapan ifade (LOWER() kullanmaz, dil ayarından etkilenmez).

    `ifade` bir sütun adı ya da '%s' yer tutucusu olabilir. Sabit tablolar koddan gelir, kullanıcı girdisi değildir."""
    return (
        f"translate(translate({ifade}, '{TURKCE_HARFLER}', '{_TURKCE_KARSILIK}'), '{_BUYUK}', '{_KUCUK}')"
    )


def turkce_kucuk(metin):
    """Türkçe kurallarıyla küçük harfe çevirir ('I' → 'ı', 'İ' → 'i'); öneri üretirken kullanılır."""
    return metin.replace("İ", "i").replace("I", "ı").lower()
