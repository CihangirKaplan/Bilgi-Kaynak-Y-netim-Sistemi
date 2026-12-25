"""Kullanıcı & Personel: "Kullanıcı Düzenle" — kullanıcı adı düzeltme ve aktif/pasif, tek pencerede."""
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtWidgets import QDialog

import client.k_personel_ekranlari as modul
from client.k_personel_ekranlari import KullaniciDuzenleFormu, KullaniciPersonelEkrani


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
    {"personel_id": 13, "kullanici_id": 15, "kullanici_adi": "bir_admin", "personel_kodu": "PER-ADM-001", "rol_adi": "ADMIN",
     "gorunen_ad": "Admin", "aktif_mi": True, "olusturulma_tarihi": None},
]


class Sunucu:
    def __init__(self, ad_cevabi=None):
        self.ad_cevabi = ad_cevabi or cevap({"mesaj": "Kullanıcı adı güncellendi.", "degisti": True})
        self.istekler = []

    def __call__(self, yontem, url, **kwargs):
        if yontem in ("PATCH", "DELETE"):
            self.istekler.append((yontem, url.split("/api", 1)[1], kwargs.get("json")))
            return self.ad_cevabi if url.endswith("/kullanici-adi") else cevap({"yeni_durum": True})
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


class SahteForm:
    def __init__(self, yeni_ad, yeni_aktif, kabul=True):
        self.yeni_ad, self.yeni_aktif, self._kabul = yeni_ad, yeni_aktif, kabul

    def exec(self):
        return QDialog.Accepted if self._kabul else QDialog.Rejected


def duzenle(ekran, sunucu, kullanici_adi, form):
    for satir in range(ekran.tablo.rowCount()):
        if ekran.tablo.item(satir, 1).text() == kullanici_adi:
            ekran.tablo.selectRow(satir)
    with patch.object(modul, "oturum_kontrollu_istek", side_effect=sunucu), patch.object(modul, "KullaniciDuzenleFormu", return_value=form), \
            patch.object(modul.QMessageBox, "warning") as uyari, patch.object(modul.QMessageBox, "critical"), \
            patch.object(modul.QMessageBox, "question", return_value=modul.QMessageBox.Yes) as soru, patch.object(modul, "basari_bildirimi") as bilgi:
        ekran.secili_kullanici_duzenle()
    return uyari, bilgi, soru


def test_form_degisiklik_olmadan_kaydet_kapali_degisince_acilir(tkys_qapplication):
    form = KullaniciDuzenleFormu("Esat Alkan", "Memur", "PER-MEM-001", True)
    assert not form.btn_kaydet.isEnabled()
    form.input_ad.setText("Esat Alkan2")
    assert form.btn_kaydet.isEnabled()
    form.input_ad.setText("Esat Alkan")
    assert not form.btn_kaydet.isEnabled()
    form.combo_durum.setCurrentIndex(1)
    assert form.btn_kaydet.isEnabled()


def test_form_kaydet_boslugu_toparlar_kisa_adi_reddeder(tkys_qapplication):
    form = KullaniciDuzenleFormu("Esat Alkan", "Memur", "PER-MEM-001", True)
    form.input_ad.setText("  Esat    Alkan2 ")
    form.kaydet()
    assert form.result() == QDialog.Accepted and form.yeni_ad == "Esat Alkan2" and form.yeni_aktif is True
    kisa = KullaniciDuzenleFormu("Esat Alkan", "Memur", "PER-MEM-001", True)
    kisa.input_ad.setText("ab")
    kisa.kaydet()
    assert kisa.result() != QDialog.Accepted and not kisa.lbl_hata.isHidden() or kisa.lbl_hata.text()


def test_yalniz_ad_degisince_yalniz_ad_istegi_gider(ekran_ac):
    sunucu = Sunucu()
    ekran = ekran_ac(sunucu)
    _, bilgi, soru = duzenle(ekran, sunucu, "aktif_memur", SahteForm("Aktif Memur", True))
    assert sunucu.istekler == [("PATCH", "/kullanicilar/11/kullanici-adi", {"kullanici_adi": "Aktif Memur"})]
    bilgi.assert_called_once()
    soru.assert_not_called()


def test_yalniz_durum_degisince_onay_sorulmadan_durum_istegi_gider(ekran_ac):
    sunucu = Sunucu()
    ekran = ekran_ac(sunucu)
    _, _, soru = duzenle(ekran, sunucu, "pasif_memur", SahteForm("pasif_memur", True))
    assert [(y, u) for y, u, _ in sunucu.istekler] == [("PATCH", "/kullanicilar/14/durum-degistir")]
    soru.assert_not_called()                                   # Kaydet zaten onaydır


def test_ad_ve_durum_birlikte_once_ad_sonra_durum(ekran_ac):
    sunucu = Sunucu()
    ekran = ekran_ac(sunucu)
    duzenle(ekran, sunucu, "pasif_memur", SahteForm("Pasif Memur", True))
    assert [u for _, u, _ in sunucu.istekler] == ["/kullanicilar/14/kullanici-adi", "/kullanicilar/14/durum-degistir"]


def test_ad_reddedilirse_durum_degistirilmez_ve_neden_gosterilir(ekran_ac):
    sunucu = Sunucu(cevap({"detail": "Bu kullanıcı adı başka bir hesapta kullanılıyor."}, 409))
    ekran = ekran_ac(sunucu)
    uyari, _, _ = duzenle(ekran, sunucu, "pasif_memur", SahteForm("aktif_memur", True))
    assert [u for _, u, _ in sunucu.istekler] == ["/kullanicilar/14/kullanici-adi"]
    assert "başka bir hesapta" in uyari.call_args.args[2]


def test_vazgecilirse_istek_yok_admin_ve_secimsiz_engellenir(ekran_ac):
    sunucu = Sunucu()
    ekran = ekran_ac(sunucu)
    duzenle(ekran, sunucu, "aktif_memur", SahteForm("x yy", False, kabul=False))
    uyari, _, _ = duzenle(ekran, sunucu, "bir_admin", SahteForm("baska", True))
    uyari.assert_called_once()
    ekran.tablo.clearSelection()
    with patch.object(modul.QMessageBox, "warning") as uyari2:
        ekran.secili_kullanici_duzenle()
    uyari2.assert_called_once()
    assert sunucu.istekler == []


def test_eski_sunucuda_uc_yoksa_sunucu_guncel_degil_uyarisi(ekran_ac):
    sunucu = Sunucu(cevap({"detail": "Not Found"}, 404))
    ekran = ekran_ac(sunucu)
    uyari, _, _ = duzenle(ekran, sunucu, "aktif_memur", SahteForm("Yeni Ad", True))
    assert "güncellenip" in uyari.call_args.args[2]


def test_menude_kullanici_duzenle_vardir_aktiflik_duzenle_yoktur():
    from client import main_window
    etiketler = [a[0] for _, ogeler in main_window.MENU for oge in ogeler if oge["ad"] == "Kullanıcı & Personel" for a in oge["aksiyon"]]
    assert "✎  Kullanıcı Düzenle" in etiketler and not any("Aktiflik" in e for e in etiketler)
    assert etiketler[-1] == main_window.KULLANICI_SIL_ETIKETI
