"""Kullanıcı & Personel ekranı: "Hesabı Sil" — yalnızca pasif, ADMIN olmayan hesap; onaydan sonra DELETE; sunucu reddini aynen gösterir."""
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtWidgets import QMessageBox

import client.k_personel_ekranlari as modul
from client.k_personel_ekranlari import KullaniciPersonelEkrani


def cevap(veri, durum=200):
    yanit = MagicMock()
    yanit.status_code = durum
    yanit.json.return_value = veri
    yanit.text = str(veri)
    yanit._tkys_oturum_reddedildi = False
    return yanit


PERSONEL = [
    {"personel_id": 9, "kullanici_id": 11, "kullanici_adi": "aktif_memur", "personel_kodu": "PER-MEM-001", "rol_adi": "MEMUR",
     "gorunen_ad": "Memur", "aktif_mi": True, "olusturulma_tarihi": None},
    {"personel_id": 12, "kullanici_id": 14, "kullanici_adi": "pasif_memur", "personel_kodu": "PER-MEM-002", "rol_adi": "MEMUR",
     "gorunen_ad": "Memur", "aktif_mi": False, "olusturulma_tarihi": None},
    {"personel_id": 13, "kullanici_id": 15, "kullanici_adi": "pasif_admin", "personel_kodu": "PER-ADM-001", "rol_adi": "ADMIN",
     "gorunen_ad": "Admin", "aktif_mi": False, "olusturulma_tarihi": None},
]


class Sunucu:
    def __init__(self, silme_cevabi=None):
        self.silme_cevabi = silme_cevabi or cevap({"mesaj": "Hesap silindi."})
        self.silmeler = []

    def __call__(self, yontem, url, **kwargs):
        if yontem == "DELETE":
            self.silmeler.append(url)
            return self.silme_cevabi
        if url.endswith("/api/personel"):
            return cevap(PERSONEL)
        return cevap([])


@pytest.fixture
def ekran_ac(tkys_qapplication):
    acilanlar = []

    def ac(sunucu):
        with patch.object(modul, "oturum_kontrollu_istek", side_effect=sunucu):
            ekran = KullaniciPersonelEkrani("http://testserver", "TOKEN")
        acilanlar.append(ekran)
        return ekran

    yield ac
    for e in acilanlar:
        e.close()


def sil(ekran, sunucu, kullanici_adi, onay=True):
    for satir in range(ekran.tablo.rowCount()):
        if ekran.tablo.item(satir, 1).text() == kullanici_adi:
            ekran.tablo.selectRow(satir)
    rol = QMessageBox.DestructiveRole if onay else QMessageBox.RejectRole
    with patch.object(modul, "oturum_kontrollu_istek", side_effect=sunucu), \
            patch.object(modul.QMessageBox, "exec"), \
            patch.object(modul.QMessageBox, "clickedButton", return_value=object()), \
            patch.object(modul.QMessageBox, "buttonRole", return_value=rol), \
            patch.object(modul.QMessageBox, "warning") as uyari, \
            patch.object(modul.QMessageBox, "critical") as kritik, \
            patch.object(modul, "basari_bildirimi") as bilgi:
        ekran.secili_kullanici_sil()
    return uyari, bilgi, kritik


def test_secim_yoksa_uyarir_ve_istek_atmaz(ekran_ac):
    sunucu = Sunucu()
    ekran = ekran_ac(sunucu)
    ekran.tablo.clearSelection()
    with patch.object(modul.QMessageBox, "warning") as uyari:
        ekran.secili_kullanici_sil()
    uyari.assert_called_once()
    assert sunucu.silmeler == []


def test_pasif_hesap_onaydan_sonra_silinir(ekran_ac):
    sunucu = Sunucu()
    ekran = ekran_ac(sunucu)
    uyari, bilgi, _ = sil(ekran, sunucu, "pasif_memur")
    assert [u.rsplit("/api", 1)[1] for u in sunucu.silmeler] == ["/kullanicilar/14"]
    bilgi.assert_called_once()
    uyari.assert_not_called()


def test_vazgecilirse_istek_atilmaz(ekran_ac):
    sunucu = Sunucu()
    ekran = ekran_ac(sunucu)
    sil(ekran, sunucu, "pasif_memur", onay=False)
    assert sunucu.silmeler == []


def test_aktif_hesap_icin_pasife_alin_uyarisi_ve_istek_yok(ekran_ac):
    sunucu = Sunucu()
    ekran = ekran_ac(sunucu)
    uyari, _, _ = sil(ekran, sunucu, "aktif_memur")
    uyari.assert_called_once()
    assert "pasife alın" in uyari.call_args.args[2] and sunucu.silmeler == []


def test_admin_hesabi_icin_istek_atilmaz(ekran_ac):
    sunucu = Sunucu()
    ekran = ekran_ac(sunucu)
    uyari, _, _ = sil(ekran, sunucu, "pasif_admin")
    uyari.assert_called_once()
    assert sunucu.silmeler == []


def test_sunucunun_409_nedeni_kullaniciya_aynen_gosterilir(ekran_ac):
    detay = "Bu hesabın geçmiş kayıtları var (randevu, rezervasyon, denetim kaydı vb.); silinemez."
    sunucu = Sunucu(cevap({"detail": detay}, 409))
    ekran = ekran_ac(sunucu)
    uyari, bilgi, kritik = sil(ekran, sunucu, "pasif_memur")
    uyari.assert_called_once()
    assert detay in uyari.call_args.args[2]
    bilgi.assert_not_called()
    kritik.assert_not_called()


def test_menude_hesabi_sil_dugmesi_kullanici_pasiflestirme_iznine_baglidir():
    from client import main_window
    aksiyonlar = [a for _, ogeler in main_window.MENU for oge in ogeler if oge["ad"] == "Kullanıcı & Personel" for a in oge["aksiyon"]]
    assert (main_window.KULLANICI_SIL_ETIKETI, "Kullanıcı pasifleştirme") in aksiyonlar
    assert main_window.KULLANICI_SIL_ETIKETI == "🗑  Hesabı Sil"


def test_eski_sunucuda_uc_yoksa_zaten_silinmis_denmez(ekran_ac):
    sunucu = Sunucu(cevap({"detail": "Not Found"}, 404))
    ekran = ekran_ac(sunucu)
    uyari, _, _ = sil(ekran, sunucu, "pasif_memur")
    uyari.assert_called_once()
    assert "güncel" in uyari.call_args.args[1].lower() or "güncellen" in uyari.call_args.args[2]


def test_sunucu_kullanici_bulunamadi_derse_zaten_silinmis_denir(ekran_ac):
    sunucu = Sunucu(cevap({"detail": "Kullanıcı bulunamadı."}, 404))
    ekran = ekran_ac(sunucu)
    with patch.object(modul.QMessageBox, "information") as bilgi_kutusu:
        sil(ekran, sunucu, "pasif_memur")
    bilgi_kutusu.assert_called_once()
    assert "zaten silinmiş" in bilgi_kutusu.call_args.args[2]
