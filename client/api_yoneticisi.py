import os

import requests
from PySide6.QtCore import QObject, Signal

# Sunucunun ana adresi: diğer ekranlarla aynı ayarı (TKYS_API_URL) kullanır, yoksa yerel sunucu.
BASE_URL = os.getenv("TKYS_API_URL", "http://127.0.0.1:8000").rstrip("/") + "/api"


class OturumOlaylari(QObject):
    token_reddedildi = Signal(str, str)


oturum_olaylari = OturumOlaylari()


SEMA_UYUMSUZ_KODU = "SEMA_UYUMSUZ"

# Sunucunun, oturum açıkken hesabı ya da rolü pasife alınan kullanıcıya verdiği 403 mesajları (server/sunucu.py: ROL_PASIF_GIRIS_MESAJI ve hesap mesajı).
PASIF_HESAP_MESAJLARI = frozenset({
    "Kullanıcı hesabı aktif değil.",
    "Rolünüz pasif durumda; sisteme giriş engellendi. Yöneticinize başvurun.",
})

# Ekranın ayrıca süre vermediği istekler için (saniye).
VARSAYILAN_ZAMAN_ASIMI = 15

# Sunucuya hiç ulaşılamıyorsa (kapalı, ağ kopuk) bağlantı için en çok bu kadar beklenir; cevabı bekleme süresi ekranın verdiği süre olarak kalır.
BAGLANTI_ZAMAN_ASIMI = 3


def zaman_asimini_hazirla(zaman_asimi):
    """Tek sayı verilen zaman aşımını (bağlantı, okuma) çiftine çevirir: bağlantı en çok BAGLANTI_ZAMAN_ASIMI sn beklenir. Çift verilmişse olduğu gibi kalır."""
    if isinstance(zaman_asimi, (int, float)) and not isinstance(zaman_asimi, bool):
        return (min(BAGLANTI_ZAMAN_ASIMI, zaman_asimi), zaman_asimi)
    return zaman_asimi


def ham_istek(method, url, **kwargs):
    """Yalnızca HTTP isteğini gönderir (arayüze dokunmaz, bu yüzden arka plan iş parçacığında da güvenle çağrılır). Yanıtın oturum yönetimi
    `oturum_yanitini_isle` ile arayüz iş parçacığında yapılır."""
    kwargs["timeout"] = zaman_asimini_hazirla(kwargs.get("timeout", VARSAYILAN_ZAMAN_ASIMI))
    return requests.request(method, url, **kwargs)


def sema_uyumsuz_detayi(yanit):
    """Sunucu "veritabanı şeması eski" (503 + kod=SEMA_UYUMSUZ) dediyse anlaşılır mesajı, değilse None döndürür."""
    if getattr(yanit, "status_code", None) != 503:
        return None
    try:
        veri = yanit.json()
    except (ValueError, TypeError, AttributeError):
        return None
    if isinstance(veri, dict) and veri.get("kod") == SEMA_UYUMSUZ_KODU and isinstance(veri.get("detail"), str):
        return veri["detail"]
    return None


def oturum_kontrollu_istek(method, url, **kwargs):
    """HTTP istegi gonderir ve token hatalarini bildirir."""

    # Süre verilmeyen isteklerde sunucu takılırsa ekran donmasın.
    yanit = ham_istek(method, url, **kwargs)
    return oturum_yanitini_isle(yanit, kwargs.get("headers"))


def oturum_yanitini_isle(yanit, headers=None):
    """Gelen yanıtı denetler: şema uyumsuzluğunu anlaşılır metne çevirir, token/oturum hatalarında oturum olayını bildirir.

    Arayüzü etkileyebilen bir sinyal gönderdiği için arka plan iş parçacığından DEĞİL, arayüz iş parçacığından çağrılmalıdır."""
    detay = sema_uyumsuz_detayi(yanit)
    if detay:
        # raise_for_status() hatası "503 Server Error: <bu metin> for url: ..." olur; ekranlar bunu olduğu gibi gösterir.
        yanit.reason = detay
        return yanit

    if yanit.status_code not in (401, 403):
        return yanit

    headers = headers or {}

    yetki = next(
        (
            str(deger)
            for anahtar, deger in headers.items()
            if str(anahtar).lower() == "authorization"
        ),
        ""
    )

    if not yetki.lower().startswith("bearer "):
        return yanit

    token = yetki[7:].strip()

    if not token:
        return yanit

    try:
        detay = yanit.json().get("detail", "")
    except (ValueError, TypeError, AttributeError):
        detay = ""

    token_hatalari = {
        "Token süresi dolmuş.",
        "Geçersiz token.",
        "Kullanıcı bulunamadı.",
        # Başka bilgisayardan çıkış yapıldığında (oturum sürümü arttı) ya da parola değiştiğinde/sıfırlandığında sunucu bunu döner.
        "Oturum geçersiz. Yeniden giriş yapınız.",
    }

    if yanit.status_code == 403:
        # 403 yalnızca, açık oturumun hesabı ya da rolü sonradan pasife alındığında oturum hatasıdır (token imzalı kalır ama hiçbir işlemde
        # kullanılamaz). Yetki eksikliği gibi diğer 403'ler oturumu kapatmaz.
        token_hatalari = PASIF_HESAP_MESAJLARI

    if isinstance(detay, str) and detay in token_hatalari:
        yanit._tkys_oturum_reddedildi = True
        oturum_olaylari.token_reddedildi.emit(
            token,
            "sure_doldu" if detay == "Token süresi dolmuş." else "gecersiz"
        )

    return yanit



class OturumSonaErdiHatasi(RuntimeError):
    """Merkezi sistemin yonettigi oturum hatasi."""


def oturum_hatasi_mi(hata_veya_yanit):
    """Merkezi sistemin isaretledigi 401 hatasini tanir."""

    if isinstance(hata_veya_yanit, requests.RequestException):
        yanit = getattr(hata_veya_yanit, "response", None)
    else:
        yanit = hata_veya_yanit

    # Yalnızca oturum_kontrollu_istek'in koyduğu True işareti sayılır (sahte/eksik yanıt nesneleri oturum hatası sanılmaz).
    return getattr(yanit, "_tkys_oturum_reddedildi", False) is True


def hata_detayi_metni(yanit, varsayilan="Bilinmeyen bir hata oluştu."):
    """Sunucunun 'detail' alanını her durumda düz metne çevirir.

    FastAPI doğrulama (422) hatalarında 'detail' bir liste döner; bu liste Qt mesaj kutusuna
    verilirse hata verir ya da ham Python listesi gösterilir. Metin aynen, liste okunur
    cümlelere, sözlük ise 'mesaj' alanına çevrilir.
    """
    try:
        detay = yanit.json().get("detail", varsayilan)
    except Exception:
        return varsayilan
    if isinstance(detay, str):
        return detay or varsayilan
    if isinstance(detay, dict):
        return str(detay.get("mesaj") or varsayilan)
    if isinstance(detay, list):
        parcalar = []
        for oge in detay:
            mesaj = str(oge.get("msg", "")) if isinstance(oge, dict) else str(oge)
            mesaj = mesaj.removeprefix("Value error, ").strip()
            if mesaj:
                parcalar.append(mesaj)
        return "\n".join(parcalar) or "Girilen bilgiler geçersiz. Lütfen kontrol edin."
    return varsayilan


def istek_hatasi_metni(hata, varsayilan="İşlem tamamlanamadı."):
    """Bir istek hatasını kullanıcıya gösterilecek Türkçe metne çevirir.

    Sunucu yanıt verdiyse onun açıklaması (ör. "Onaylanmış görev düzenlenemez."), vermediyse bağlantı mesajı gösterilir;
    "409 Client Error: ... for url: ..." ya da "HTTPConnectionPool(...)" gibi teknik metinler kullanıcıya çıkmaz.
    Ekranın kendi ürettiği hatalar (RuntimeError/ValueError) zaten Türkçe olduğundan olduğu gibi döner."""
    if isinstance(hata, requests.RequestException):
        yanit = getattr(hata, "response", None)
        if yanit is not None:
            return hata_detayi_metni(yanit, api_hata_mesaji(yanit) or varsayilan)
        return api_hata_mesaji(hata=hata)
    if isinstance(hata, (KeyError, TypeError, AttributeError)):
        return "Sunucudan beklenmeyen bir yanıt alındı. Lütfen tekrar deneyin."
    return str(hata) or varsayilan


def api_hata_mesaji(yanit=None, hata=None):
    """API ve bağlantı hatalarını kullanıcı dostu metne dönüştürür.

    Mevcut 401 oturum yönetimi bu fonksiyondan bağımsızdır.
    """
    if hata is not None:
        if isinstance(hata, requests.exceptions.Timeout):
            return "Sunucu yanıt vermedi. Lütfen tekrar deneyin."
        if isinstance(hata, requests.exceptions.ConnectionError):
            return "Sunucuya bağlanılamadı. Bağlantınızı kontrol edin."
        return "İşlem sırasında beklenmeyen bir hata oluştu."

    if yanit is None:
        return "Sunucudan yanıt alınamadı."

    durum = yanit.status_code

    mesajlar = {
        401: "Oturumunuz geçersiz. Lütfen yeniden giriş yapın.",
        403: (
            "Bu işlem için gerekli yetkiniz bulunmamaktadır. "
            "Lütfen sistem yöneticinizle iletişime geçin."
        ),
        404: "İstenen kayıt bulunamadı.",
        408: "İstek zaman aşımına uğradı. Lütfen tekrar deneyin.",
        422: "Girilen bilgiler geçersiz. Lütfen kontrol edin.",
        429: "Çok fazla istek gönderildi. Lütfen daha sonra tekrar deneyin.",
    }

    detay = sema_uyumsuz_detayi(yanit)
    if detay:
        return detay

    if durum in mesajlar:
        return mesajlar[durum]

    if durum >= 500:
        return "Sunucuda bir hata oluştu. Lütfen daha sonra tekrar deneyin."

    if durum >= 400:
        return f"İşlem gerçekleştirilemedi (HTTP {durum})."

    return ""
