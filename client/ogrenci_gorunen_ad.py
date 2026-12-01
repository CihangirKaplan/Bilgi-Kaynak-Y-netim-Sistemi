"""TKYS - Öğrenci listelerinde yalnızca ad görünür; numara ve tür ipucunda kalır.

Aynı adı taşıyan iki öğrenci karışmasın diye yalnızca o durumda numaranın son 4 hanesi eklenir.
"""
import re
from collections import Counter


def ogrenci_ad_ve_no(metin):
    """Sunucunun öğrenci metninden ("Ad Soyad - [numara] (tür)") ad ve numarayı ayırır; biçim tanınmazsa metnin kendisi ad sayılır."""
    eslesme = re.match(r"^(.*) - \[([^\]]*)\](?: \([^)]*\))?$", str(metin or "").strip())
    if eslesme:
        return eslesme.group(1).strip(), eslesme.group(2).strip()
    return str(metin or "").strip(), ""


def gorunen_adlar(ad_no_ciftleri):
    """[(ad, numara), ...] -> aynı sırada görünen yazılar: yalnızca ad; aynı ad birden fazla ise "Ad (…1234)"."""
    ciftler = list(ad_no_ciftleri)
    tekrar = {ad for ad, sayi in Counter(ad for ad, _ in ciftler).items() if sayi > 1}
    return [f"{ad} (…{str(no)[-4:]})" if ad in tekrar and no else ad for ad, no in ciftler]
