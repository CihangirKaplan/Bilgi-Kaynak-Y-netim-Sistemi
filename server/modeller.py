from typing import Annotated, Literal
import datetime
from datetime import date
from pydantic import BaseModel, BeforeValidator, Field, field_validator, model_validator, ConfigDict
from typing import Optional, List
from enum import Enum
from sqlalchemy import Column, Integer, String, Boolean
from sqlalchemy.orm import declarative_base

Base = declarative_base()

LISTE_EN_FAZLA_ID = 200        # oda/rol kimliği listelerinde makul üst sınır (çok büyük listeyle sunucuyu yormayı engeller)


def ogrenci_numarasini_dogrula(deger):
    """Öğrenci numarası yalnızca ASCII rakamlardan oluşur (None geçer; zorunluluğu alan kendi tanımlar)."""
    if deger is not None and not (deger.isascii() and deger.isdigit()):
        raise ValueError("Öğrenci numarası yalnızca rakamlardan oluşmalıdır.")
    return deger


def telefonu_duzenle(deger):
    """Telefon 10 haneli yazılabilir (başına 0 gerekmez): '555 123 45 67'.

    Boşluklar yok sayılır; kayıt her zaman 11 haneli '05551234567' biçiminde saklanır (mevcut öğrenci kayıtlarıyla aynı)."""
    if deger is None:
        return None
    rakamlar = deger.replace(" ", "")
    if len(rakamlar) == 10 and not rakamlar.startswith("0"):
        rakamlar = "0" + rakamlar
    if not (rakamlar.isascii() and rakamlar.isdigit() and len(rakamlar) == 11 and rakamlar.startswith("0")):
        raise ValueError("Telefon numarası 10 haneli olmalıdır, başına 0 yazmanız gerekmez (örn. 555 123 45 67).")
    return rakamlar


def _zaman_coz(deger):
    """Tarih-saat girdisini çözer. Yalnızca ISO 8601 metni (ör. 2026-11-17T10:00:00) ya da datetime kabul edilir.

    Sayı (Unix zamanı) reddedilir: Pydantic sayıyı saat dilimli (UTC) zamana çevirir; başlangıç saat dilimli,
    bitiş saat dilimsiz kalınca sunucuda karşılaştırma hatası (500) oluşuyordu."""
    if isinstance(deger, datetime.datetime):
        return deger
    if isinstance(deger, str):
        return datetime.datetime.fromisoformat(deger.strip().replace("Z", ""))
    raise ValueError("Tarih ve saat metin olarak (YYYY-AA-GGTSS:DD) gönderilmelidir.")


def _naif_zaman(deger):
    """Saat dilimsiz (yerel) zaman: saat dilimi bilgisi taşıyan değer reddedilir."""
    sonuc = _zaman_coz(deger)
    if sonuc.tzinfo is not None:
        raise ValueError("Tarih ve saat, saat dilimi bilgisi içermemelidir.")
    return sonuc


def _ayni_dilim_denetle(*zamanlar):
    """Başlangıç ve bitiş ya ikisi de saat dilimli ya da ikisi de saat dilimsiz olmalı (karıştırılınca karşılaştırılamaz)."""
    dolu = [z for z in zamanlar if z is not None]
    if len({z.tzinfo is None for z in dolu}) > 1:
        raise ValueError("Başlangıç ve bitiş aynı biçimde (ikisi de saat dilimli ya da ikisi de saat dilimsiz) olmalıdır.")


NaifZaman = Annotated[datetime.datetime, BeforeValidator(_naif_zaman)]
ZamanDamgasi = Annotated[datetime.datetime, BeforeValidator(_zaman_coz)]

# ROOM-001: Oda Veritabanı Modeli (SQL Şeması ile Birebir Uyumlu)
class Oda(Base):
    __tablename__ = "odalar"

    oda_id = Column(Integer, primary_key=True, autoincrement=True)
    oda_adi = Column(String(50), unique=True, nullable=False)
    kapasite = Column(Integer, default=1)
    aktif_mi = Column(Boolean, default=True, nullable=False)


# AUTH: Yeni kullanıcı oluşturma modeli
# Kullanıcı adı kuralı server/kullanici_adi_kurali.py'de: İngilizce harf, rakam, . _ - ve 12 Türkçe harf (ç ğ ı ö ş ü Ç Ğ İ Ö Ş Ü); başta/sonda
# harf ya da rakam. Boşluk, görünmez karakter ve Kiril/Yunan gibi Latin'e benzeyen harfler (taklit hesap) kabul edilmez. Ad kaydedilmeden önce
# kırpılır ve Unicode NFC biçimine getirilir.
from server.kullanici_adi_kurali import (  # noqa: E402
    KULLANICI_ADI_DESENI, KULLANICI_ADI_MESAJI, kullanici_adi_uygun_mu, kullanici_adini_normallestir,
)


class KullaniciOlusturModeli(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kullanici_adi: str = Field(min_length=3, max_length=100, pattern=KULLANICI_ADI_DESENI)

    @field_validator("kullanici_adi", mode="before")
    @classmethod
    def kullanici_adini_kirp(cls, deger):
        if not isinstance(deger, str):
            return deger
        deger = kullanici_adini_normallestir(deger)
        # Alan kısıtları (uzunluk, desen) İngilizce ve anlaşılmaz bir hata üretirdi (422); aynı kuralı burada Türkçe bir mesajla bildiriyoruz.
        if not kullanici_adi_uygun_mu(deger):
            raise ValueError(KULLANICI_ADI_MESAJI)
        return deger

    rol_id: int = Field(gt=0)
    oda_idleri: Optional[List[int]] = Field(default_factory=list, max_length=LISTE_EN_FAZLA_ID)

    # Yalnızca danışma öğrencisi rolü için: aynı işlemde öğrenci kaydı da oluşturulur.
    ad_soyad: Optional[str] = Field(default=None, max_length=100)
    ogrenci_numarasi: Optional[str] = Field(default=None, max_length=15)
    telefon: Optional[str] = Field(default=None, max_length=20)

    @field_validator("ad_soyad", "ogrenci_numarasi", "telefon")
    @classmethod
    def bos_metni_none_yap(cls, deger):
        if deger is None:
            return None
        return deger.strip() or None

    @field_validator("ogrenci_numarasi")
    @classmethod
    def ogrenci_numarasi_kontrol(cls, deger):
        return ogrenci_numarasini_dogrula(deger)

    @field_validator("telefon")
    @classmethod
    def telefon_kontrol(cls, deger):
        return telefonu_duzenle(deger)

# ADM-API-004: Personel Oluşturma İstek Modeli
class PersonelOlusturModeli(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kullanici_id: int = Field(gt=0)
    personel_kodu: str = Field(
        min_length=1,
        max_length=50,
        pattern=r"^\s*\S(?:.*\S)?\s*$"
    )

    # Yalnızca danışma öğrencisi rolü için: aynı işlemde öğrenci kaydı da oluşturulur.
    ad_soyad: Optional[str] = Field(default=None, max_length=100)
    ogrenci_numarasi: Optional[str] = Field(default=None, max_length=15)
    telefon: Optional[str] = Field(default=None, max_length=20)

    @field_validator("ad_soyad", "ogrenci_numarasi", "telefon")
    @classmethod
    def bos_metni_none_yap(cls, deger):
        if deger is None:
            return None
        return deger.strip() or None

    @field_validator("ogrenci_numarasi")
    @classmethod
    def ogrenci_numarasi_kontrol(cls, deger):
        return ogrenci_numarasini_dogrula(deger)

    @field_validator("telefon")
    @classmethod
    def telefon_kontrol(cls, deger):
        return telefonu_duzenle(deger)

# İlk girişte zorunlu şifre değiştirme ve mevcut şifreyi güncelleme modeli
class SifreDegistirModeli(BaseModel):
    eski_parola: str = Field(max_length=256)
    yeni_parola: str = Field(min_length=1, max_length=72)       # asıl kurallar server/parola_politikasi.py'de
    yeni_parola_tekrar: str = Field(max_length=256)

    @field_validator("yeni_parola")
    @classmethod
    def parola_72_bayti_gecmesin(cls, deger):
        """bcrypt en fazla 72 BAYT işler; 72 karakterlik bir parola Türkçe harflerle bu sınırı aşıp sunucu hatasına yol açardı."""
        if len(deger.encode("utf-8")) > 72:
            raise ValueError("Parola en fazla 72 bayt olabilir (Türkçe karakterler 2 bayt sayılır); daha kısa bir parola seçin.")
        return deger

# AUTH-002: Role Modeli
class RolModeli(BaseModel):
    rol_id: Optional[int] = None
    rol_adi: str = Field(min_length=1, max_length=50)

# ADM-API-002: Kullanıcı Rol Değiştirme İstek Modeli
class RolDegistirModeli(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rol_id: int = Field(gt=0)
    oda_idleri: Optional[List[int]] = Field(default=None, max_length=LISTE_EN_FAZLA_ID)  # yalnızca psikolog rolüne geçerken (en az bir aktif oda zorunlu)
    ad_soyad: Optional[str] = Field(default=None, max_length=100)
    ogrenci_numarasi: Optional[str] = Field(default=None, max_length=15)
    telefon: Optional[str] = Field(default=None, max_length=20)

    @field_validator("ad_soyad", "ogrenci_numarasi", "telefon")
    @classmethod
    def bos_deger_kontrol(cls, deger):
        return deger.strip() or None if deger is not None else None

    @field_validator("ogrenci_numarasi")
    @classmethod
    def ogrenci_no_kontrol(cls, deger):
        if deger is not None and not (deger.isascii() and deger.isdigit()):
            raise ValueError("Öğrenci numarası yalnızca rakam içermelidir.")
        return deger

    @field_validator("telefon")
    @classmethod
    def telefon_kontrol(cls, deger):
        if deger is None:
            return None
        rakamlar = deger.replace(" ", "")
        if len(rakamlar) == 10 and not rakamlar.startswith("0"):
            rakamlar = "0" + rakamlar
        if not (
            rakamlar.isascii() and rakamlar.isdigit()
            and len(rakamlar) == 11 and rakamlar.startswith("0")
        ):
            raise ValueError("Telefon numarası geçersiz.")
        return rakamlar

# AUTH-004: Login İstek Modeli
class GirisModeli(BaseModel):
    kullanici_adi: str = Field(max_length=100)          # veritabanı: kullanicilar.kullanici_adi VARCHAR(100)
    parola: str = Field(max_length=256)                 # makul üst sınır; 72 bayttan uzun parola zaten "yanlış parola" sayılır

    @field_validator("kullanici_adi", mode="before")
    @classmethod
    def kullanici_adini_nfc_yap(cls, deger):
        """Türkçe harfler bazı klavyelerde iki parçalı (harf + birleşik işaret) gelir; kayıtlı (NFC) adla eşleşsin diye birleştirilir."""
        return kullanici_adini_normallestir(deger) if isinstance(deger, str) else deger


class KullaniciAdiDegistirModeli(BaseModel):
    """Var olan hesabın kullanıcı adını düzeltir (yanlış yazılmışsa). Kural, hesap oluşturmadaki ile aynıdır."""
    model_config = ConfigDict(extra="forbid")
    kullanici_adi: str = Field(min_length=3, max_length=100, pattern=KULLANICI_ADI_DESENI)

    @field_validator("kullanici_adi", mode="before")
    @classmethod
    def kullanici_adini_kirp(cls, deger):
        if not isinstance(deger, str):
            return deger
        deger = kullanici_adini_normallestir(deger)
        if not kullanici_adi_uygun_mu(deger):
            raise ValueError(KULLANICI_ADI_MESAJI)
        return deger


class ParolaSifirlamaTalebiModeli(BaseModel):
    """Giriş yapmadan gönderilen parola sıfırlama talebi: yalnızca kullanıcı adı."""
    model_config = ConfigDict(extra="forbid")

    kullanici_adi: str = Field(min_length=1, max_length=100)

    @field_validator("kullanici_adi")
    @classmethod
    def kullanici_adi_temizle(cls, deger):
        deger = kullanici_adini_normallestir(deger)
        if not deger:
            raise ValueError("Kullanıcı adı boş olamaz.")
        return deger

# ==========================================
# ÖĞRENCİ A MODÜLLERİ (CLI, ROOM, APT)
# ==========================================

# CLI-001: Danışan Kodu Modeli -> danisan_kodlari tablosu
class DanisanKoduModeli(BaseModel):
    danisan_kod_id: str  # Örn: DAN-2026-0001
    ucretli_mi: bool = True
    istisna_turu: str = "YOK"
    aktif_mi: bool = True
    olusturulma_tarihi: Optional[datetime.datetime] = None
    yas_grubu: Optional[str] = None       # COCUK / YETISKIN (kapalı liste)

# APT-001: Randevu Modeli -> randevular tablosu
class RandevuModeli(BaseModel):
    randevu_id: Optional[int] = None
    danisan_kod_id: str
    psikolog_id: int
    oda_id: int
    baslangic_zamani: datetime.datetime
    bitis_zamani: datetime.datetime
    durum: str = "PLANLANDI"
    olusturulma_tarihi: Optional[datetime.datetime] = None

# APT-API-001 / SEC-APT-002: Randevu Oluşturma Modeli

# TKYS_RANDEVU_SAAT_0900_1500
# Randevu saatleri istemcideki saat listesiyle aynıdır (client/randevu_ekranlari.py SAAT_LISTESI): saat başı 09:00 … 15:00, her randevu tam 1 saat.
RANDEVU_ILK_SAAT = 9
RANDEVU_SON_BASLANGIC_SAATI = 15
RANDEVU_SURESI = datetime.timedelta(hours=1)
RANDEVU_SAAT_MESAJI = "Randevular yalnızca 09:00-15:00 arasında, saat başı (09:00, 10:00 … 15:00) başlatılabilir."
RANDEVU_SURE_MESAJI = "Her randevu tam 1 saat sürer."


def randevu_mesai_dogrula(baslangic, bitis):
    """Randevular aynı gün, saat başı 09:00-15:00 arasında başlar ve tam 1 saat sürer."""
    if baslangic.date() != bitis.date():
        raise ValueError(
            "Randevu aynı gün başlayıp bitmelidir."
        )

    if baslangic >= bitis:
        raise ValueError(
            "Bitiş zamanı başlangıçtan sonra olmalıdır."
        )

    saat_basi_mi = baslangic.minute == 0 and baslangic.second == 0 and baslangic.microsecond == 0
    if not (RANDEVU_ILK_SAAT <= baslangic.hour <= RANDEVU_SON_BASLANGIC_SAATI and saat_basi_mi):
        raise ValueError(RANDEVU_SAAT_MESAJI)

    if bitis - baslangic != RANDEVU_SURESI:
        raise ValueError(RANDEVU_SURE_MESAJI)

    return True


class RandevuOlusturModeli(BaseModel):
    danisan_kod_id: str = Field(min_length=1, max_length=50)       # veritabanı: VARCHAR(50)
    psikolog_id: int = Field(gt=0)
    oda_id: int = Field(gt=0)
    baslangic_zamani: NaifZaman
    bitis_zamani: NaifZaman
    gorusme_tipi: Literal["YUZ_YUZE", "ONLINE"] = "YUZ_YUZE"
    terapi_turu: Optional[Literal["OYUN_TERAPISI", "BIREYSEL_TERAPI"]] = None

    @model_validator(mode="after")
    def _randevu_mesai_kontrolu(self):
        randevu_mesai_dogrula(
            self.baslangic_zamani,
            self.bitis_zamani,
        )
        return self


# APT-API-001 / SEC-APT-002: Randevu Güncelleme Modeli
class RandevuGuncelleModeli(BaseModel):
    danisan_kod_id: Optional[str] = Field(
    default=None,
    min_length=1,
    max_length=50,                   # veritabanı: VARCHAR(50)
    pattern=r".*\S.*"
)
    psikolog_id: Optional[int] = Field(default=None, gt=0)
    oda_id: Optional[int] = Field(default=None, gt=0)
    baslangic_zamani: Optional[NaifZaman] = None
    bitis_zamani: Optional[NaifZaman] = None
    gorusme_tipi: Optional[Literal["YUZ_YUZE", "ONLINE"]] = None
    terapi_turu: Optional[Literal["OYUN_TERAPISI", "BIREYSEL_TERAPI"]] = None

# Danışan ve randevu sınıflandırmaları: KAPALI listeler (serbest metin yok - FR-008). İstemcideki listelerle aynı olmalıdır.
YAS_GRUPLARI = {"COCUK": "Çocuk", "YETISKIN": "Yetişkin"}
TERAPI_TURLERI = {"OYUN_TERAPISI": "Oyun terapisi", "BIREYSEL_TERAPI": "Bireysel terapi"}
GORUSME_TIPLERI = {"YUZ_YUZE": "Yüz yüze", "ONLINE": "Çevrimiçi"}
YAS_GRUBUNA_GORE_TERAPILER = {"COCUK": ("OYUN_TERAPISI", "BIREYSEL_TERAPI"), "YETISKIN": ("BIREYSEL_TERAPI",)}


def terapiyi_belirle(yas_grubu, terapi_turu):
    """Yaş grubuna göre terapi: yetişkinde otomatik bireysel terapi, çocukta seçilmelidir. Uygun değilse ValueError."""
    izinli = YAS_GRUBUNA_GORE_TERAPILER.get(yas_grubu)
    if izinli is None:
        raise ValueError("Yaş grubu çocuk ya da yetişkin olmalıdır.")
    if terapi_turu is None:
        if len(izinli) == 1:
            return izinli[0]
        raise ValueError("Çocuk danışan için terapi türü seçilmelidir.")
    if terapi_turu not in izinli:
        raise ValueError("Yetişkin danışan için yalnızca bireysel terapi seçilebilir.")
    return terapi_turu


def randevu_terapisini_belirle(yas_grubu, terapi_turu):
    """Randevunun terapisi danışanın yaş grubuna uymalıdır. Yaş grubu bilinmiyorsa (eski danışan) değer olduğu gibi kabul edilir."""
    if yas_grubu not in YAS_GRUBUNA_GORE_TERAPILER:
        return terapi_turu
    return terapiyi_belirle(yas_grubu, terapi_turu)


class DanisanBilgiModeli(BaseModel):
    """Danışanın yaş grubu (kapalı liste). Terapi türü randevuda tutulur. Bilinmeyen alan reddedilir (FR-008)."""
    model_config = ConfigDict(extra="forbid")

    yas_grubu: Literal["COCUK", "YETISKIN"]


# Randevu iptal nedenleri (kod -> görünen ad). İstemcideki liste ile aynı olmalıdır (test denetler).
IPTAL_NEDENLERI = {
    "DANISAN_TALEBI": "Danışan talebi",
    "PSIKOLOG_MAZERETI": "Psikolog mazereti",
    "ODA_EKIPMAN_SORUNU": "Oda / ekipman sorunu",
    "HATALI_KAYIT": "Hatalı kayıt",
    "DIGER": "Diğer",
}
IPTAL_NOTU_MAX = 100


class RandevuIptalModeli(BaseModel):
    """İptal nedeni (hazır liste) + isteğe bağlı kısa not ('Diğer' için zorunlu).

    Bilinmeyen alan reddedilir: danışan koduna bağlı kayıtta serbest içerik yalnızca bu kısa not olabilir (FR-008).
    """
    model_config = ConfigDict(extra="forbid")

    iptal_nedeni: Literal["DANISAN_TALEBI", "PSIKOLOG_MAZERETI", "ODA_EKIPMAN_SORUNU", "HATALI_KAYIT", "DIGER"]
    iptal_notu: Optional[str] = Field(default=None, max_length=IPTAL_NOTU_MAX)

    @field_validator("iptal_notu")
    @classmethod
    def _notu_temizle(cls, deger):
        if deger is None:
            return None
        deger = deger.strip()
        return deger or None

    @model_validator(mode="after")
    def _diger_icin_not_zorunlu(self):
        if self.iptal_nedeni == "DIGER" and not self.iptal_notu:
            raise ValueError("'Diğer' nedeni için kısa bir açıklama girilmelidir.")
        return self


class RandevuDurumModeli(BaseModel):
    """Başlangıcı geçmiş randevuyu Tamamlandı ya da Gelmedi olarak işaretler."""
    model_config = ConfigDict(extra="forbid")

    durum: Literal["TAMAMLANDI", "GELMEDI"]


def _oda_adini_temizle(deger):
    """Oda adının baş ve sonundaki boşlukları atar; yalnızca boşluktan oluşan ad reddedilir.

    Uzunluk sınırı (1-50) kırpılmış ada uygulanır. Metin olmayan değerler olduğu gibi bırakılır ve tür denetimine takılır."""
    if isinstance(deger, str):
        deger = deger.strip()
        if not deger:
            raise ValueError("Oda adı boş olamaz.")
    return deger


class OdaOlusturModeli(BaseModel):
    oda_adi: str = Field(min_length=1, max_length=50)
    kapasite: int = Field(default=1, ge=1)
    aktif_mi: bool = True

    @field_validator("oda_adi", mode="before")
    @classmethod
    def oda_adi_bos_olamaz(cls, deger):
        return _oda_adini_temizle(deger)


class OdaGuncelleModeli(BaseModel):
    oda_adi: str | None = Field(default=None, min_length=1, max_length=50)
    kapasite: int | None = Field(default=None, ge=1)
    aktif_mi: bool | None = None

    @field_validator("oda_adi", mode="before")
    @classmethod
    def oda_adi_bos_olamaz(cls, deger):
        return _oda_adini_temizle(deger)

class CihazDurumu(str, Enum):
    KULLANIMA_HAZIR = "Kullanima_Hazir"
    REZERVE = "Rezerve"
    KULLANIMDA = "Kullanimda"
    ARIZALI = "Arizali"
    BAKIMDA = "Bakimda"
    KALIBRASYONDA = "Kalibrasyonda"
    KULLANIM_DISI = "Kullanim_Disi"
# ==========================================
# ÖĞRENCİ B MODÜLLERİ (DEVICE, RES)
# ==========================================

# DEVICE-001: Cihaz Çıktı Modeli
class CihazModeli(BaseModel):
    cihaz_id: Optional[int] = None
    envanter_kodu: str
    cihaz_adi: str
    marka_model: Optional[str] = None
    seri_no: Optional[str] = None
    durum: CihazDurumu = CihazDurumu.KULLANIMA_HAZIR

# DEVICE-002: Cihaz Ekleme Modeli (Girdi)
def _cihaz_metni_temizle(deger):
    """Kenar boşlukları atılır; boş metin veritabanına '' değil NULL olarak yazılır (aksi halde ikinci boş seri no 'zaten kullanımda' çıkar)."""
    if isinstance(deger, str):
        return deger.strip() or None
    return deger


def _elle_secilebilir_durum(deger):
    """'Rezerve' ve 'Kullanımda' rezervasyonlardan, 'Arızalı' ise açık arıza kayıtlarından hesaplanır; elle seçilemez.

    'Arızalı' elle seçilebilseydi arıza kaydı olmayan cihaz arızalı, açık arızası olan cihaz "hazır" görünebilirdi (iki sayfa çelişirdi)."""
    if deger in (CihazDurumu.REZERVE, CihazDurumu.KULLANIMDA):
        raise ValueError("'Rezerve' ve 'Kullanımda' durumları elle seçilemez; rezervasyonlardan kendiliğinden hesaplanır.")
    if deger == CihazDurumu.ARIZALI:
        raise ValueError("'Arızalı' durumu elle seçilemez; Arıza Kayıtları sayfasından arıza bildirildiğinde kendiliğinden belirlenir.")
    return deger


class CihazOlusturModeli(BaseModel):
    envanter_kodu: str = Field(min_length=1, max_length=50)
    cihaz_adi: str = Field(min_length=1, max_length=100)
    marka_model: Optional[str] = Field(default=None, max_length=100)
    seri_no: Optional[str] = Field(default=None, max_length=100)
    durum: CihazDurumu = CihazDurumu.KULLANIMA_HAZIR

    @field_validator("durum")
    @classmethod
    def durum_elle_secilebilir_olmali(cls, deger):
        return _elle_secilebilir_durum(deger)

    @field_validator("envanter_kodu", "cihaz_adi", mode="before")
    @classmethod
    def zorunlu_metni_kirp(cls, deger):
        if isinstance(deger, str):
            deger = deger.strip()
            if not deger:
                raise ValueError("Bu alan boş bırakılamaz.")
        return deger

    @field_validator("marka_model", "seri_no", mode="before")
    @classmethod
    def istege_bagli_metni_temizle(cls, deger):
        return _cihaz_metni_temizle(deger)

# DEVICE-003, DEVICE-004, DEVICE-005: Cihaz Güncelleme/Durum Değiştirme Modeli
class CihazGuncelleModeli(BaseModel):
    cihaz_adi: Optional[str] = Field(default=None, min_length=1, max_length=100)
    marka_model: Optional[str] = Field(default=None, max_length=100)
    seri_no: Optional[str] = Field(default=None, max_length=100)
    durum: Optional[CihazDurumu] = None

    @field_validator("durum")
    @classmethod
    def durum_elle_secilebilir_olmali(cls, deger):
        return deger if deger is None else _elle_secilebilir_durum(deger)

    @field_validator("cihaz_adi", mode="before")
    @classmethod
    def ad_kirp(cls, deger):
        if isinstance(deger, str):
            deger = deger.strip()
            if not deger:
                raise ValueError("Cihaz adı boş bırakılamaz.")
        return deger

    @field_validator("marka_model", "seri_no", mode="before")
    @classmethod
    def istege_bagli_metni_temizle(cls, deger):
        return _cihaz_metni_temizle(deger)

REZERVASYON_EN_UZUN_GUN = 30           # tek bir cihaz rezervasyonu en fazla bu kadar gün sürebilir (uzun çalışma için ardışık rezervasyonlar açılır)


def rezervasyon_zaman_sorunu(baslangic, bitis):
    """Cihaz rezervasyonu zaman kuralları: başlangıç ve bitiş saati 08:00-18:00 arasında, süre en fazla REZERVASYON_EN_UZUN_GUN gün.
    (Formdaki saat listesi zaten bu aralıktadır; kural sunucuda da uygulanır.) Sorun varsa kullanıcıya gösterilecek mesajı, yoksa None döndürür."""
    bas_dk = baslangic.hour * 60 + baslangic.minute
    bit_dk = bitis.hour * 60 + bitis.minute
    if not (480 <= bas_dk < 1080) or not (480 < bit_dk <= 1080) or (bit_dk == 1080 and (bitis.second or bitis.microsecond)):
        return "Cihaz rezervasyonları yalnızca 08:00-18:00 saatleri arasında yapılabilir."
    if (bitis - baslangic).days > REZERVASYON_EN_UZUN_GUN:
        return f"Bir rezervasyon en fazla {REZERVASYON_EN_UZUN_GUN} gün sürebilir. Daha uzun çalışmalar için ardışık rezervasyonlar açın."
    return None


# RES-001: Cihaz Rezervasyonu Oluşturma Modeli
class RezervasyonOlusturModeli(BaseModel):
    cihaz_id: int = Field(gt=0)
    bolum_id: Optional[int] = Field(default=None, gt=0)           # rezervasyonu yapan bölüm (eski istemciler göndermeyebilir)
    kullanilacak_oda_id: Optional[int] = Field(default=None, gt=0)
    baslangic_zamani: ZamanDamgasi
    bitis_zamani: ZamanDamgasi
    proje_turu: Optional[str] = Field(default=None, max_length=50)
    proje_adi_aciklamasi: Optional[str] = Field(default=None, max_length=255)

    @field_validator("proje_turu", "proje_adi_aciklamasi", mode="before")
    @classmethod
    def bos_metin_yok_say(cls, deger):
        """Boş ya da yalnızca boşluktan oluşan metin veritabanına '' değil NULL olarak yazılır."""
        if isinstance(deger, str):
            return deger.strip() or None
        return deger

    @model_validator(mode="after")
    def ayni_dilim(self):
        _ayni_dilim_denetle(self.baslangic_zamani, self.bitis_zamani)
        return self

class RezervasyonGuncelleModeli(BaseModel):
    """Mevcut rezervasyonun düzenlenmesi. Cihaz değiştirilemez (başka cihaz için yeni rezervasyon açılır)."""
    model_config = ConfigDict(extra="forbid")

    bolum_id: Optional[int] = Field(default=None, gt=0)
    kullanilacak_oda_id: Optional[int] = Field(default=None, gt=0)
    baslangic_zamani: ZamanDamgasi
    bitis_zamani: ZamanDamgasi
    proje_turu: Optional[str] = Field(default=None, max_length=50)
    proje_adi_aciklamasi: Optional[str] = Field(default=None, max_length=255)

    @field_validator("proje_turu", "proje_adi_aciklamasi", mode="before")
    @classmethod
    def bos_metin_yok_say(cls, deger):
        if isinstance(deger, str):
            return deger.strip() or None
        return deger

    @model_validator(mode="after")
    def ayni_dilim(self):
        if self.baslangic_zamani >= self.bitis_zamani:
            raise ValueError("Bitiş zamanı, başlangıçtan sonra olmalıdır.")
        _ayni_dilim_denetle(self.baslangic_zamani, self.bitis_zamani)
        return self


def _zorunlu_metin(ad):
    """Baş/son boşlukları atar, boş metni reddeder (uzunluk sınırı kırpılmış metne uygulanır)."""
    def temizle(deger):
        if isinstance(deger, str):
            deger = deger.strip()
            if not deger:
                raise ValueError(f"{ad} boş olamaz.")
        return deger
    return temizle


class BolumOlusturModeli(BaseModel):
    """Rezervasyon formundan eklenen yeni bölüm."""
    model_config = ConfigDict(extra="forbid")

    bolum_adi: Annotated[str, BeforeValidator(_zorunlu_metin("Bölüm adı"))] = Field(min_length=1, max_length=150)
    sorumlu_ad_soyad: Annotated[str, BeforeValidator(_zorunlu_metin("Sorumlu adı soyadı"))] = Field(min_length=1, max_length=100)
    iletisim_bilgisi: Optional[str] = Field(default=None, max_length=100)

    @field_validator("iletisim_bilgisi", mode="before")
    @classmethod
    def iletisim_bos_ise_yok(cls, deger):
        if isinstance(deger, str):
            deger = deger.strip() or None
        return deger


class ProjeTuruOlusturModeli(BaseModel):
    """Rezervasyon formundan eklenen yeni proje türü."""
    model_config = ConfigDict(extra="forbid")

    ad: Annotated[str, BeforeValidator(_zorunlu_metin("Proje türü"))] = Field(min_length=1, max_length=50)


# FAIL-001: Arıza Bildirim Modeli
ARIZA_ACILIYETLERI = ("Düşük", "Orta", "Yüksek", "Kritik")
AciliyetTuru = Literal["Düşük", "Orta", "Yüksek", "Kritik"]


class ArizaBildirimModeli(BaseModel):
    cihaz_id: int = Field(gt=0)
    ariza_baslik: str = Field(min_length=3, max_length=150)
    ariza_aciklama: str = Field(min_length=5)
    aciliyet: AciliyetTuru

# FAIL-003: Arıza Güncelleme Modeli
class ArizaGuncelleModeli(BaseModel):
    ariza_baslik: str = Field(min_length=3, max_length=150)
    ariza_aciklama: str = Field(min_length=2)
    aciliyet: AciliyetTuru
    cozuldu_mu: bool # True ise çözüldü, False ise devam ediyor
    cozum_notu: Optional[str] = Field(default=None, max_length=500)    # çözüldüyse: ne yapılarak çözüldü (eski istemciler göndermeyebilir)

    @field_validator("cozum_notu", mode="before")
    @classmethod
    def cozum_notunu_temizle(cls, deger):
        if isinstance(deger, str):
            return deger.strip() or None
        return deger

# ADM-API-004: Personel Güncelleme İstek Modeli
class PersonelGuncelleModeli(BaseModel):
    model_config = ConfigDict(extra="forbid")

    personel_kodu: str | None = Field(
        default=None,
        min_length=1,
        max_length=50,
        pattern=r"^\s*\S(?:.*\S)?\s*$"
    )
    # aktif_mi bilerek YOK: psikolog/personel aktifliği yalnızca kullanıcı durum ucundan (planlı randevu, oda ve danışan kuralları
    # ile birlikte) değişir; burada değişirse bu kurallar atlanır ve personel/kullanıcı kayıtları birbirini tutmaz.

# ==========================================
# KALİBRASYON YÖNETİMİ MODELLERİ (CALB)
# ==========================================
class KalibrasyonOlusturModeli(BaseModel):
    cihaz_id: int = Field(gt=0)
    kalibrasyon_yapan_kurum: str = Field(min_length=1, max_length=100)
    gecerlilik_tarihi: date
    sertifika_no: str = Field(min_length=1, max_length=100)
    kalibrasyon_baslangic_tarihi: date
    kalibrasyon_bitis_tarihi: date
    uyari_suresi_gun: int = Field(default=30, ge=0, le=365)  # sonraki tarihe kaç gün kala uyarılır
    plan_id: Optional[int] = Field(default=None, gt=0)       # bu kaydın yerine getirdiği kalibrasyon planı

    @model_validator(mode="after")
    def bitis_baslangictan_once_olamaz(self):
        if self.kalibrasyon_bitis_tarihi < self.kalibrasyon_baslangic_tarihi:
            raise ValueError("Kalibrasyon bitiş tarihi, başlangıç tarihinden önce olamaz.")
        if self.gecerlilik_tarihi < self.kalibrasyon_bitis_tarihi:
            raise ValueError("Geçerlilik tarihi, kalibrasyon bitiş tarihinden önce olamaz.")
        return self

class KalibrasyonGuncelleModeli(BaseModel):
    kalibrasyon_yapan_kurum: Optional[str] = Field(default=None, min_length=1, max_length=100)
    gecerlilik_tarihi: Optional[date] = None
    sertifika_no: Optional[str] = Field(default=None, min_length=1, max_length=100)
    kalibrasyon_baslangic_tarihi: Optional[date] = None
    kalibrasyon_bitis_tarihi: Optional[date] = None
    uyari_suresi_gun: Optional[int] = Field(default=None, ge=0, le=365)

    @model_validator(mode="after")
    def bitis_baslangictan_once_olamaz(self):
        bas, bit = self.kalibrasyon_baslangic_tarihi, self.kalibrasyon_bitis_tarihi
        if bas is not None and bit is not None and bit < bas:
            raise ValueError("Kalibrasyon bitiş tarihi, başlangıç tarihinden önce olamaz.")
        if bit is not None and self.gecerlilik_tarihi is not None and self.gecerlilik_tarihi < bit:
            raise ValueError("Geçerlilik tarihi, kalibrasyon bitiş tarihinden önce olamaz.")
        return self

# ==========================================
# BAKIM YÖNETİMİ MODELLERİ (MNT)
# ==========================================
BAKIM_MALIYET_EN_FAZLA = 99_999_999.99      # veritabanı: DECIMAL(10, 2)


BAKIM_EN_UZUN_SURE_GUN = 366          # tek bir bakım kaydının başlangıç-bitiş aralığı en fazla bir yıl


def bakim_tarihi_sorunu(baslangic, bitis, sonraki):
    """Bakım tarihleri tutarlı olmalı: bitiş başlangıçtan önce olamaz, aralık bir yılı aşamaz, sonraki bakım bitişten SONRA gelir.
    Sorun varsa kullanıcıya gösterilecek mesajı, yoksa None döndürür."""
    if baslangic is not None and bitis is not None:
        if bitis < baslangic:
            return "Bakım bitiş tarihi, başlangıç tarihinden önce olamaz."
        if (bitis - baslangic).days > BAKIM_EN_UZUN_SURE_GUN:
            return "Bakım süresi bir yılı geçemez. Başlangıç ve bitiş tarihlerini kontrol edin."
    if bitis is not None and sonraki is not None and sonraki <= bitis:
        return "Sonraki bakım tarihi, bakım bitiş tarihinden sonra olmalıdır."
    return None


def bakim_tarihlerini_denetle(baslangic, bitis, sonraki):
    sorun = bakim_tarihi_sorunu(baslangic, bitis, sonraki)
    if sorun:
        raise ValueError(sorun)


class BakimOlusturModeli(BaseModel):
    cihaz_id: int = Field(gt=0)
    # Bakım tarihi artık ayrıca girilmez: her zaman bakım başlangıç tarihidir (eski istemci gönderirse yok sayılıp başlangıca eşitlenir).
    bakim_tarihi: Optional[date] = None
    bakim_yapan_kisi: str = Field(min_length=1, max_length=100)
    yapilan_islem: str = Field(min_length=1)
    maliyet: Optional[float] = Field(default=0.0, ge=0, le=BAKIM_MALIYET_EN_FAZLA)
    bakim_baslangic_tarihi: date
    bakim_bitis_tarihi: date
    sonraki_bakim_tarihi: Optional[date] = None
    uyari_suresi_gun: int = Field(default=30, ge=0, le=365)  # sonraki tarihe kaç gün kala uyarılır
    plan_id: Optional[int] = Field(default=None, gt=0)       # bu kaydın yerine getirdiği bakım planı

    @model_validator(mode="after")
    def bakim_tarihleri_tutarli_olmali(self):
        bakim_tarihlerini_denetle(self.bakim_baslangic_tarihi, self.bakim_bitis_tarihi, self.sonraki_bakim_tarihi)
        self.bakim_tarihi = self.bakim_baslangic_tarihi
        return self

class BakimGuncelleModeli(BaseModel):
    bakim_tarihi: Optional[date] = None  # gönderilse de yok sayılır; başlangıç tarihi değişince sunucu eşitler
    bakim_yapan_kisi: Optional[str] = Field(default=None, min_length=1, max_length=100)
    yapilan_islem: Optional[str] = Field(default=None, min_length=1)
    maliyet: Optional[float] = Field(default=None, ge=0, le=BAKIM_MALIYET_EN_FAZLA)
    bakim_baslangic_tarihi: Optional[date] = None
    bakim_bitis_tarihi: Optional[date] = None
    sonraki_bakim_tarihi: Optional[date] = None
    uyari_suresi_gun: Optional[int] = Field(default=None, ge=0, le=365)

    @model_validator(mode="after")
    def bakim_tarihleri_tutarli_olmali(self):
        bakim_tarihlerini_denetle(self.bakim_baslangic_tarihi, self.bakim_bitis_tarihi, self.sonraki_bakim_tarihi)
        return self


# ==========================================
# BAKIM / KALİBRASYON PLANLARI (müdür konfigürasyonu)
# ==========================================
def _gorev_turu_temizle(deger):
    if deger is None:
        return deger
    deger = deger.strip()
    if len(deger) < 2:
        raise ValueError("Görev türü en az 2 karakter olmalıdır.")
    return deger


class BakimPlaniOlusturModeli(BaseModel):
    """Bir cihaz için tekrarlayan bakım/kalibrasyon planı (tür, periyot, uyarı süresi)."""
    model_config = ConfigDict(extra="forbid")

    cihaz_id: int = Field(gt=0)
    gorev_turu: str = Field(max_length=100)          # örn. "Yıllık bakım", "Kalibrasyon"
    periyot_gun: int = Field(ge=1, le=3650)
    uyari_suresi_gun: int = Field(default=7, ge=0, le=365)
    sonraki_gorev_tarihi: Optional[date] = None      # boşsa bugün + periyot

    _gorev_turu = field_validator("gorev_turu")(_gorev_turu_temizle)

    @model_validator(mode="after")
    def uyari_periyottan_uzun_olamaz(self):
        if self.uyari_suresi_gun > self.periyot_gun:
            raise ValueError("Uyarı süresi periyottan uzun olamaz.")
        return self


class BakimPlaniGuncelleModeli(BaseModel):
    model_config = ConfigDict(extra="forbid")

    gorev_turu: Optional[str] = Field(default=None, max_length=100)
    periyot_gun: Optional[int] = Field(default=None, ge=1, le=3650)
    uyari_suresi_gun: Optional[int] = Field(default=None, ge=0, le=365)
    sonraki_gorev_tarihi: Optional[date] = None
    aktif_mi: Optional[bool] = None

    _gorev_turu = field_validator("gorev_turu")(_gorev_turu_temizle)


class FaaliyetKayitModeli(BaseModel):
    ogrenci_id: int = Field(gt=0)
    faaliyet_id: int = Field(gt=0)
    birim_id: int = Field(gt=0)
    miktar: int = Field(ge=1, le=10000)             # arayüzdeki giriş kutusuyla aynı sınır

class OgrenciEkleModeli(BaseModel):
    ad_soyad: str = Field(min_length=1, max_length=100)            # veritabanı: ogrenciler.ad_soyad VARCHAR(100)
    ogrenci_numarasi: str = Field(min_length=1, max_length=15)     # kullanıcı oluşturmadaki sınırla aynı (DB: VARCHAR(50), geçmiş tablosu 15)
    telefon: Optional[str] = Field(default=None, max_length=20)    # veritabanı: ogrenciler.telefon VARCHAR(20)
    # Danışma Masası öğrencisi giriş hesabı gerektirir; "Kullanıcı & Personel" ekranından kullanıcıyla birlikte oluşturulur.
    tur: Literal["GONULLU", "ASISTAN"]
    bolum: Optional[str] = Field(default=None, max_length=100)     # veritabanı: ogrenciler.bolum VARCHAR(100)
    sinif: Optional[str] = Field(default=None, max_length=20)      # veritabanı: ogrenciler.sinif VARCHAR(20)

    @field_validator("ad_soyad", "ogrenci_numarasi", mode="before")
    @classmethod
    def bosluklari_kirp(cls, deger):
        """Baş/son boşluklar atılır; yalnızca boşluktan oluşan değer 'zorunlu alan' hatası verir."""
        return deger.strip() if isinstance(deger, str) else deger

    @field_validator("bolum", "sinif", "telefon", mode="before")
    @classmethod
    def bos_metni_yok_say(cls, deger):
        if isinstance(deger, str):
            return deger.strip() or None
        return deger

    @field_validator("ogrenci_numarasi")
    @classmethod
    def ogrenci_numarasi_kontrol(cls, deger):
        return ogrenci_numarasini_dogrula(deger)

    @field_validator("telefon")
    @classmethod
    def telefon_kontrol(cls, deger):
        return telefonu_duzenle(deger)

# ==========================================
# DANIŞMA MASASI YÖNETİMİ MODELLERİ
# ==========================================

class DanismaGorevOlusturModeli(BaseModel):
    ogrenci_id: int = Field(gt=0)
    baslangic_zamani: NaifZaman
    bitis_zamani: NaifZaman


class DanismaGorevDuzenleModeli(BaseModel):
    """Tamamlanmış danışma masası görevinin saatlerini düzenleme."""
    model_config = ConfigDict(extra="forbid")

    baslangic_zamani: NaifZaman
    bitis_zamani: NaifZaman

# ==========================================
# SİSTEM YÖNETİMİ MODELLERİ (SYS)
# ==========================================
class FaaliyetBirimIslemModeli(BaseModel):
    birim_adi: str = Field(min_length=1, max_length=50)

class HizliIzinGuncelleModel(BaseModel):
    rol_id: int
    izin_id: int
    aktif_mi: bool

class IzinDuzenleModeli(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gorunen_ad: str = Field(min_length=1, max_length=100)
    verilen_rol_idleri: list[int] = Field(max_length=LISTE_EN_FAZLA_ID)
 
 
class RolGorunenAdModeli(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gorunen_ad: str = Field(min_length=1, max_length=100)
    aktif_mi: bool = Field(default=True)


class DuyuruModeli(BaseModel):
    """Ana panel duyurusu (kişisel veri içermemelidir: yalnızca kurum içi genel bilgi)."""
    model_config = ConfigDict(extra="forbid")

    baslik: str = Field(min_length=1, max_length=120)
    metin: str = Field(min_length=1, max_length=1000)
    son_gecerlilik_tarihi: Optional[date] = None

    @field_validator("baslik", "metin")
    @classmethod
    def bos_olmasin(cls, deger):
        deger = deger.strip()
        if not deger:
            raise ValueError("Bu alan boş olamaz.")
        return deger

    @field_validator("son_gecerlilik_tarihi")
    @classmethod
    def gecmis_olmasin(cls, deger):
        if deger is not None and deger < date.today():
            raise ValueError("Son geçerlilik tarihi geçmişte olamaz.")
        return deger
