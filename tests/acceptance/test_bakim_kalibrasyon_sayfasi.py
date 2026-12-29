"""Bakım ve Kalibrasyon sayfası: eski üç sayfa (Bakım Planları, Bakım Kayıtları, Kalibrasyon) tek sayfada üç sekme.

Sekmeler izne göre gelir, eski sayfa adları ilgili sekmeyi açar, üstte yalnızca açık sekmenin ekleme düğmesi görünür ve
geçmiş listelerinde "sonraki tarih" yalnızca cihazın en son kaydında izlenir."""
import base64
import json
import time
from unittest.mock import patch

import pytest
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

import client.main_window as mw
from client.bakim_kalibrasyon_sayfasi import (
    SEKME_BAKIM, SEKME_KALIBRASYON, SEKME_YAPILACAKLAR, BakimKalibrasyonSayfasi, cihaz_basina_son_kayitlar, sekme_adi,
)


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


# ------------------------------------------------------------------ cihaz başına son kayıt
def test_cihaz_basina_son_kayit_en_yeni_tarihi_esitlikte_buyuk_kimligi_secer():
    kayitlar = [
        {"id": 1, "cihaz_adi": "E-1 - EEG", "t": "2026-01-10"},
        {"id": 2, "cihaz_adi": "E-1 - EEG", "t": "2026-06-01"},           # E-1'in en yenisi
        {"id": 3, "cihaz_adi": "E-2 - Tens", "t": "2026-03-01"},
        {"id": 4, "cihaz_adi": "E-2 - Tens", "t": "2026-03-01"},           # aynı gün: büyük kimlik kazanır
        {"id": 5, "cihaz_adi": "E-3 - TMS", "t": ""},                      # tarihsiz tek kayıt da kendi cihazının son kaydıdır
    ]
    assert cihaz_basina_son_kayitlar(kayitlar, "id", lambda k: k["t"]) == {2, 4, 5}
    assert cihaz_basina_son_kayitlar([], "id", lambda k: k["t"]) == set()


@pytest.mark.parametrize("ad,sekme", [("Bakım Planları", SEKME_YAPILACAKLAR), ("Bakım Kayıtları", SEKME_BAKIM), ("Kalibrasyon", SEKME_KALIBRASYON),
                                      (SEKME_BAKIM, SEKME_BAKIM), ("Arıza Kayıtları", None)])
def test_eski_sayfa_adlari_sekmeye_cevrilir(ad, sekme):
    assert sekme_adi(ad) == sekme


# ------------------------------------------------------------------ sekmeli kap
class SahteEkran(QWidget):
    def __init__(self, yontem):
        super().__init__()
        self.cagri = 0
        setattr(self, yontem, self._yukle)

    def _yukle(self):
        self.cagri += 1


def test_yalniz_verilen_sekmeler_eklenir_ve_tek_sekmede_sekme_cubugu_gizlenir(qt_app):
    tek = BakimKalibrasyonSayfasi({SEKME_KALIBRASYON: SahteEkran("yukle"), SEKME_BAKIM: None})
    assert [tek.sekmeler.tabText(i) for i in range(tek.sekmeler.count())] == [SEKME_KALIBRASYON]
    assert tek.sekmeler.tabBar().isHidden()
    uc = BakimKalibrasyonSayfasi({SEKME_KALIBRASYON: SahteEkran("yukle"), SEKME_BAKIM: SahteEkran("verileri_yukle"),
                                  SEKME_YAPILACAKLAR: SahteEkran("verileri_yukle")})
    assert [uc.sekmeler.tabText(i) for i in range(uc.sekmeler.count())] == [SEKME_YAPILACAKLAR, SEKME_BAKIM, SEKME_KALIBRASYON]
    assert not uc.sekmeler.tabBar().isHidden() and uc.gecerli_sekme() == SEKME_YAPILACAKLAR



def test_sekme_cubugunun_altinda_boydan_boya_cizgi_yok(qt_app):
    """Sekmelerin altındaki ince gri taban çizgisi (Qt'nin varsayılanı) sayfayı ikiye bölüyordu; çizilmez."""
    sayfa = BakimKalibrasyonSayfasi({SEKME_BAKIM: SahteEkran("verileri_yukle"), SEKME_KALIBRASYON: SahteEkran("yukle")})
    assert sayfa.sekmeler.tabBar().drawBase() is False

def test_sekmeyi_ac_eski_adla_calisir_listeyi_yeniler_ve_sinyal_verir(qt_app):
    ekranlar = {SEKME_YAPILACAKLAR: SahteEkran("verileri_yukle"), SEKME_KALIBRASYON: SahteEkran("yukle")}
    sayfa = BakimKalibrasyonSayfasi(ekranlar)
    gelen = []
    sayfa.sekme_degisti.connect(gelen.append)
    assert sayfa.sekmeyi_ac("Kalibrasyon") and sayfa.gecerli_sekme() == SEKME_KALIBRASYON
    assert ekranlar[SEKME_KALIBRASYON].cagri == 1 and gelen == [SEKME_KALIBRASYON]
    assert sayfa.sekmeyi_ac(SEKME_KALIBRASYON) and ekranlar[SEKME_KALIBRASYON].cagri == 2      # zaten açık: yine de güncel veri
    assert not sayfa.sekmeyi_ac("Bakım Kayıtları")                                             # izin yok: sekme yok, hiçbir şey değişmez
    assert sayfa.gecerli_sekme() == SEKME_KALIBRASYON
    sayfa.yenile()
    assert ekranlar[SEKME_KALIBRASYON].cagri == 3 and ekranlar[SEKME_YAPILACAKLAR].cagri == 0


# ------------------------------------------------------------------ gerçek ana pencere
class Yanit:
    def __init__(self, veri):
        self._veri, self.status_code, self.text, self.headers = veri, 200, "[]", {}

    def json(self):
        return self._veri

    def raise_for_status(self):
        pass


def _token():
    yuk = base64.urlsafe_b64encode(json.dumps({"exp": int(time.time()) + 99999}).encode()).decode().rstrip("=")
    return f"a.{yuk}.c"


@pytest.fixture
def pencere(qt_app):
    acik = []

    def kur(izinler):
        durum = {"rol_adi": "MEMUR", "izinler": izinler}

        def sahte_istek(self, method=None, url=None, *a, **k):
            if str(url).endswith("/api/yetkilerim"):
                return Yanit(durum)
            return Yanit([] if any(p in str(url) for p in ("/api/bakim", "/api/kalibrasyon", "/api/cihazlar")) else {})

        yamalar = [patch("requests.sessions.Session.request", sahte_istek), patch.object(mw.QMessageBox, "information"),
                   patch.object(mw.QMessageBox, "warning"), patch.object(mw.QMessageBox, "critical")]
        for y in yamalar:
            y.start()
        ana = mw.AnaPencere(aktif_rol="memur", kullanici_adi="m", token=_token(), kullanici_id=2)
        acik.append((ana, yamalar))
        return ana

    yield kur
    for ana, yamalar in acik:
        ana._yetki_zamanlayici.stop()
        ana._oturum_zamanlayici.stop()
        ana.deleteLater()
        for y in yamalar:
            y.stop()
    mw._SUNUCU_YETKILERI.clear()


def _arti_dugmeler(sayfa_kapi):
    return sorted(d.text().strip() for d in sayfa_kapi.findChildren(QPushButton)
                  if d.text().strip().startswith("＋") and d.isVisibleTo(sayfa_kapi))


TUM_IZINLER = ["CIHAZ_UYGUNLUK_GORUNTULE", "BAKIM_KAYITLARI_GORUNTULE", "BAKIM_KAYITLARI_YONET",
               "KALIBRASYON_KAYITLARI_GORUNTULE", "KALIBRASYON_KAYITLARI_YONET"]


def test_menude_tek_sayfa_var_eski_ad_ilgili_sekmeyi_acar_ve_ust_dugme_sekmeye_gore_degisir(pencere):
    ana = pencere(TUM_IZINLER)
    assert "Bakım ve Kalibrasyon" in ana.nav_btnler
    assert not {"Bakım Kayıtları", "Bakım Planları", "Kalibrasyon"} & set(ana.nav_btnler)

    ana._bildirimden_sayfaya_git("Kalibrasyon")                       # zil / ana panel kartı eski adla gelir
    sayfa = ana.bakim_kalibrasyon_sayfasi
    kapi = ana.stack.currentWidget()
    assert ana.nav_btnler["Bakım ve Kalibrasyon"].isChecked()
    assert sayfa.gecerli_sekme() == SEKME_KALIBRASYON
    assert [sayfa.sekmeler.tabText(i) for i in range(sayfa.sekmeler.count())] == [SEKME_YAPILACAKLAR, SEKME_BAKIM, SEKME_KALIBRASYON]
    assert _arti_dugmeler(kapi) == ["＋  Kalibrasyon Kaydı"]

    sayfa.sekmeyi_ac(SEKME_BAKIM)
    assert _arti_dugmeler(kapi) == ["＋  Bakım Kaydı"]
    sayfa.sekmeyi_ac(SEKME_YAPILACAKLAR)
    assert _arti_dugmeler(kapi) == ["＋  Yeni Plan"]


def test_ctrl_n_acik_sekmenin_ekleme_dugmesine_basar(pencere):
    ana = pencere(TUM_IZINLER)
    ana._bildirimden_sayfaya_git("Bakım Kayıtları")
    basilan = []
    with patch.object(QPushButton, "click", new=lambda d: basilan.append(d.text().strip())):      # gerçek form açılmaz
        assert ana.kisayol_yeni()
        ana.bakim_kalibrasyon_sayfasi.sekmeyi_ac(SEKME_YAPILACAKLAR)
        assert ana.kisayol_yeni()
    assert basilan == ["＋  Bakım Kaydı", "＋  Yeni Plan"]


def test_yalniz_kalibrasyon_izni_olan_bakim_gecmisini_gormez(pencere):
    ana = pencere(["CIHAZ_UYGUNLUK_GORUNTULE", "KALIBRASYON_KAYITLARI_GORUNTULE"])
    assert "Bakım ve Kalibrasyon" in ana.nav_btnler
    assert ana._sayfa_izinli_mi("Kalibrasyon") and not ana._sayfa_izinli_mi("Bakım Kayıtları")
    ana._bildirimden_sayfaya_git("Bakım ve Kalibrasyon")
    sayfa = ana.bakim_kalibrasyon_sayfasi
    assert [sayfa.sekmeler.tabText(i) for i in range(sayfa.sekmeler.count())] == [SEKME_YAPILACAKLAR, SEKME_KALIBRASYON]
    assert _arti_dugmeler(ana.stack.currentWidget()) == []            # yönetme izni yok: ekleme düğmesi yok
    ana._bildirimden_sayfaya_git("Bakım Kayıtları")                   # izinsiz sekme: sayfa açık kalır, sekme değişmez
    assert sayfa.gecerli_sekme() == SEKME_YAPILACAKLAR


def test_bakim_izni_olmayan_rolde_sayfa_hic_yoktur(pencere):
    ana = pencere(["TAKVIM_GORUNTULE"])
    assert "Bakım ve Kalibrasyon" not in ana.nav_btnler
    assert not ana._sayfa_izinli_mi("Bakım Kayıtları") and not ana._sayfa_izinli_mi("Bakım ve Kalibrasyon")


# ------------------------------------------------------------------ yapılacaklar: sıra ve "yapıldı" düğmesi
def test_yapilacaklar_pasif_planlari_en_alta_alir_ve_yapildi_dugmesi_tasir(qt_app):
    import client.bakim_plani_ekranlari as plan_modulu

    def plan(pid, durum, tur="Yıllık bakım", aktif=True):
        return {"plan_id": pid, "cihaz_id": pid, "envanter_kodu": f"E-{pid}", "cihaz_adi": f"Cihaz {pid}", "gorev_turu": tur,
                "periyot_gun": 365, "uyari_suresi_gun": 30, "sonraki_gorev_tarihi": "2027-01-01", "kalan_gun": 5,
                "durum": durum, "aktif_mi": aktif}

    veri = [plan(1, "Pasif", aktif=False), plan(2, "Gecikmiş"), plan(3, "Planlı", tur="Kalibrasyon")]
    with patch.object(plan_modulu, "oturum_kontrollu_istek", return_value=Yanit(veri)):
        e = plan_modulu.BakimPlanlariEkrani("http://x", "t", yetkili_mi=False, bakim_kaydi_yetkili_mi=True, kalibrasyon_kaydi_yetkili_mi=True)
    assert [e.tablo.item(i, 0).data(mw.Qt.UserRole) for i in range(3)] == [2, 3, 1]          # pasif plan en altta
    ipuclari = [[d.toolTip() for d in e.tablo.cellWidget(i, 6).findChildren(QPushButton)] if e.tablo.cellWidget(i, 6) else []
                for i in range(3)]
    assert ipuclari == [["Yapıldı: bakım kaydını gir"], ["Yapıldı: kalibrasyon kaydını gir"], []]   # pasif planda düğme yok
    e.close()
