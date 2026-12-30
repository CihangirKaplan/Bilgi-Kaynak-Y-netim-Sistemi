"""Öğrenci & Faaliyet Raporları: dört rapor tek sayfada sekme; izne göre görünür, eski sayfa adları kendi sekmesini açar."""
import pytest
from PySide6.QtWidgets import QLabel, QWidget

import client.main_window as mw
from client.ogrenci_faaliyet_raporlari_sayfasi import (
    OgrenciFaaliyetRaporlariSayfasi, SAYFA_ADI, SEKME_DANISMA, SEKME_FAALIYET, SEKME_OGRENCI, SEKME_PUAN, SEKME_SIRASI, sekme_adi,
)

OF = "Öğrenci ve faaliyet raporlarını görüntüleme"
DM = "Danışma masası raporlarını görüntüleme"


class Rapor(QWidget):
    def __init__(self, ad):
        super().__init__()
        self.ad = ad
        self.yenilendi = 0
        QLabel(ad, self)

    def yenile(self):
        self.yenilendi += 1


@pytest.fixture
def sayfa(tkys_qapplication):
    ekranlar = {ad: Rapor(ad) for ad in SEKME_SIRASI}
    s = OgrenciFaaliyetRaporlariSayfasi(ekranlar)
    s.ekranlar_testi = ekranlar
    return s


def test_dort_sekme_sirasiyla_ve_ilk_sekme_acilir_yenilenir(sayfa):
    assert [sayfa.sekmeler.tabText(i) for i in range(sayfa.sekmeler.count())] == [SEKME_OGRENCI, SEKME_FAALIYET, SEKME_PUAN, SEKME_DANISMA]
    assert sayfa.gecerli_sekme() == SEKME_OGRENCI
    sayfa.yenile()
    assert sayfa.ekranlar_testi[SEKME_OGRENCI].yenilendi == 1 and sayfa.ekranlar_testi[SEKME_PUAN].yenilendi == 0


def test_sekmeye_gecince_o_rapor_yenilenir_ve_eski_sayfa_adlari_sekme_acar(sayfa):
    assert sayfa.sekmeyi_ac("Puan Raporu") and sayfa.gecerli_sekme() == SEKME_PUAN
    assert sayfa.ekranlar_testi[SEKME_PUAN].yenilendi == 1
    assert sayfa.sekmeyi_ac("Danışma Masası Raporları") and sayfa.gecerli_sekme() == SEKME_DANISMA
    assert sekme_adi("Faaliyet Raporu") == SEKME_FAALIYET and sekme_adi("Bilinmeyen") is None
    assert not sayfa.sekmeyi_ac("Bilinmeyen")


def test_yalniz_izinli_sekmeler_gorunur_tek_sekmede_cubuk_gizli(tkys_qapplication):
    yalniz_danisma = OgrenciFaaliyetRaporlariSayfasi({SEKME_DANISMA: Rapor("d")})
    assert yalniz_danisma.sekmeler.count() == 1 and yalniz_danisma.sekmeler.tabBar().isHidden()
    ogrenci_tarafi = OgrenciFaaliyetRaporlariSayfasi({SEKME_OGRENCI: Rapor("o"), SEKME_FAALIYET: Rapor("f"), SEKME_PUAN: Rapor("p")})
    assert ogrenci_tarafi.sekmeler.count() == 3 and not ogrenci_tarafi.sekmeler.tabBar().isHidden()
    assert ogrenci_tarafi.sekmeyi_ac(SEKME_DANISMA) is False


def test_menude_tek_sayfa_iki_izinden_biriyle_acilir():
    oge = mw.menu_ogesi(SAYFA_ADI)
    assert oge is not None and set(oge["izin_herhangi"]) == {OF, DM}
    for eski in ("Puan Raporu", "Öğrenci Raporu", "Faaliyet Raporu", "Danışma Masası Raporları"):
        assert mw.menu_ogesi(eski) is None


@pytest.mark.parametrize("kodlar, gorur", [
    ({"OGRENCI_FAALIYET_RAPORLARI"}, True), ({"DANISMA_OTURUMU_GORUNTULE"}, True),
    ({"OGRENCI_FAALIYET_RAPORLARI", "DANISMA_OTURUMU_GORUNTULE"}, True), (set(), False),
])
def test_ozel_rolde_sayfa_gorunurlugu(kodlar, gorur):
    mw.yetkileri_ayarla("rol_ozel", kodlar)
    try:
        assert mw.sayfa_izni_var("rol_ozel", mw.menu_ogesi(SAYFA_ADI)) is gorur
    finally:
        mw.yetkileri_temizle("rol_ozel")


def test_izin_bagimlilik_menusu_sekmeleri_ayri_ayri_listeler():
    adlar = [o["ad"] for _, ogeler in mw.IZIN_MENUSU for o in ogeler]
    assert SAYFA_ADI not in adlar
    for sekme in (SEKME_OGRENCI, SEKME_FAALIYET, SEKME_PUAN, SEKME_DANISMA):
        assert f"{SAYFA_ADI} › {sekme}" in adlar


def test_sekme_cubugu_boydan_boya_taban_cizgisi_cizmez(sayfa):
    assert sayfa.sekmeler.tabBar().drawBase() is False
