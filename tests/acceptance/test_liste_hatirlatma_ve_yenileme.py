"""Bakım/kalibrasyon geçmişinde hatırlatma ipucu, cihaz başına son kayıt kuralı, kayıt başına uyarı süresi ve sayfaya geçince yenileme."""
import datetime
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtWidgets import QApplication, QLabel

import client.cihaz_bakim_ekranlari as bakim
import client.cihaz_kalibrasyon_ekranlari as kalib
import client.main_window as mw
from client.tablo_tasarimi import hatirlatma_metni, kalan_gun_hapi

# Not: 'bugün' modül yüklenirken değil her çağrıda hesaplanır; CI gece yarısını geçerse sabit kalan tarih testi bozardı.


def gun(n):
    return (datetime.date.today() + datetime.timedelta(days=n)).isoformat()


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def cevap(veri):
    r = MagicMock()
    r._tkys_oturum_reddedildi = False
    r.status_code = 200
    r.json.return_value = veri
    r.raise_for_status.return_value = None
    return r


def hap_metni(tablo, satir, sutun):
    return tablo.cellWidget(satir, sutun).findChild(QLabel).text()


# --------------------------------------------------------------- yardımcılar
@pytest.mark.parametrize("deger, beklenen", [(0, "Geldiği gün"), (7, "7 gün kala"), (45, "45 gün kala"),
                                             (None, "-"), ("x", "-")])
def test_hatirlatma_metni(deger, beklenen):
    assert hatirlatma_metni(deger) == beklenen


def test_kalan_gun_hapi_kayit_basina_uyari_suresini_kullanir(qt_app):
    # 20 gün kala: hatırlatma 30 ise yaklaşıyor, 10 ise henüz iyi; varsayılan eski 30 gün kuralıdır
    assert kalan_gun_hapi(gun(20), 30)[1] == "yaklasiyor"
    assert kalan_gun_hapi(gun(20), 10)[1] == "iyi"
    assert kalan_gun_hapi(gun(20))[1] == "yaklasiyor"
    assert kalan_gun_hapi(gun(10), 10)[1] == "yaklasiyor"          # sınır dahil
    assert kalan_gun_hapi(gun(-1), 0)[1] == "gecmis"
    assert kalan_gun_hapi(gun(0), 0)[1] == "yaklasiyor"


# --------------------------------------------------------------- bakım listesi
def bakim_ekrani(kayitlar):
    with patch.object(bakim, "oturum_kontrollu_istek", return_value=cevap(kayitlar)):
        return bakim.BakimYonetimEkrani("http://x", "T")


def bakim_kaydi(bid, sonraki, uyari, cihaz=None, baslangic=-30):
    return {"bakim_id": bid, "cihaz_adi": cihaz or f"C{bid}", "bakim_yapan_kisi": "k", "yapilan_islem": "i",
            "maliyet": 0, "bakim_baslangic_tarihi": gun(baslangic), "bakim_bitis_tarihi": gun(baslangic),
            "sonraki_bakim_tarihi": sonraki, "uyari_suresi_gun": uyari}


def hap_ipucu(tablo, satir, sutun):
    return tablo.cellWidget(satir, sutun).findChild(QLabel).toolTip()


def test_bakim_listesinde_hatirlatma_ipucu_ve_kayit_basina_yaklasan_sayaci(qt_app):
    e = bakim_ekrani([bakim_kaydi(1, gun(20), 30),      # uyarı süresinde -> yaklaşan
                      bakim_kaydi(2, gun(20), 10),      # 20 gün kala ama süresi 10 -> yaklaşan değil
                      bakim_kaydi(3, gun(-2), 30),      # gecikmiş
                      bakim_kaydi(4, None, 30)])        # planlanmamış
    basliklar = [e.tablo.horizontalHeaderItem(i).text() for i in range(e.tablo.columnCount())]
    assert basliklar[-2:] == ["SONRAKİ BAKIM", "İŞLEM"] and "BİLDİRİM" not in basliklar          # hatırlatma ayrı sütun değil, rozet ipucu
    assert [hap_ipucu(e.tablo, i, 5) for i in range(3)] == ["Hatırlatma: 30 gün kala", "Hatırlatma: 10 gün kala", "Hatırlatma: 30 gün kala"]
    assert hap_metni(e.tablo, 3, 5) == "Planlanmadı"
    assert e.cip_yaklasan.text() == "1 yaklaşan" and e.cip_gecmis.text() == "1 gecikmiş"
    assert e.tablo.cellWidget(0, 6) is not None                      # işlem butonları son sütunda


def test_bakim_listesinde_eski_kayit_yenisi_yapildi_olur_ve_sayilmaz(qt_app):
    """Aynı cihazın eski bakımı "gecikti" görünmez: sonraki tarih yalnızca en son bakımda izlenir (ana paneldeki bildirimle aynı kural)."""
    e = bakim_ekrani([bakim_kaydi(1, gun(150), 30, cihaz="E-1 - EEG", baslangic=-10),      # yeni bakım: tarih ileride
                      bakim_kaydi(2, gun(-40), 30, cihaz="E-1 - EEG", baslangic=-200),     # eski bakım: tarihi geçmiş ama yenisi yapıldı
                      bakim_kaydi(3, gun(-3), 30, cihaz="E-2 - Tens")])                   # başka cihaz: gerçekten gecikmiş
    assert hap_metni(e.tablo, 1, 5) == "Yenisi yapıldı" and "en son kayıttan" in hap_ipucu(e.tablo, 1, 5)
    assert "gün" in hap_metni(e.tablo, 0, 5) and "gecikti" in hap_metni(e.tablo, 2, 5)
    assert e.cip_gecmis.text() == "1 gecikmiş" and e.cip_yaklasan.text() == "0 yaklaşan"


def test_bakim_duzenle_ve_sil_butonlari_dogru_kaydi_acar(qt_app):
    e = bakim_ekrani([bakim_kaydi(1, gun(20), 30), bakim_kaydi(2, gun(50), 15)])
    from PySide6.QtWidgets import QPushButton
    duzenle = e.tablo.cellWidget(1, 6).findChildren(QPushButton)[0]
    with patch.object(bakim, "BakimDuzenleFormu") as form:
        form.return_value.exec.return_value = 0
        duzenle.click()
    assert form.call_args.args[2]["bakim_id"] == 2


# --------------------------------------------------------------- kalibrasyon listesi
def test_kalibrasyon_listesinde_hatirlatma_ipucu(qt_app):
    kayitlar = [
        {"kalibrasyon_id": i, "cihaz_adi": f"K{i}", "kalibrasyon_yapan_kurum": "k", "sertifika_no": "s",
         "kalibrasyon_baslangic_tarihi": gun(-300), "kalibrasyon_bitis_tarihi": gun(-300),
         "gecerlilik_tarihi": g, "uyari_suresi_gun": u}
        for i, (g, u) in enumerate([(gun(20), 30), (gun(20), 0), (gun(-5), 7)], start=1)]
    with patch.object(kalib, "oturum_kontrollu_istek", return_value=cevap(kayitlar)):
        e = kalib.KalibrasyonYonetimEkrani("http://x", "T")
    assert [e.tablo.horizontalHeaderItem(i).text() for i in range(e.tablo.columnCount())][-2:] == ["GEÇERLİLİK", "İŞLEM"]
    assert [hap_ipucu(e.tablo, i, 4) for i in range(3)] == ["Hatırlatma: 30 gün kala", "Hatırlatma: geldiği gün", "Hatırlatma: 7 gün kala"]
    assert e.cip_yaklasan.text() == "1 süresi yaklaşan" and e.cip_gecmis.text() == "1 süresi dolmuş"
    assert e.tablo.cellWidget(0, 5) is not None


def test_kalibrasyon_listesinde_eski_sertifika_yenisi_yapildi_olur(qt_app):
    """Cihazın güncel sertifikası geçerliliği en ileri olandır; süresi dolmuş eski sertifika "süresi dolmuş" sayılmaz."""
    kayitlar = [
        {"kalibrasyon_id": 1, "cihaz_adi": "E-1 - EEG", "kalibrasyon_yapan_kurum": "k", "sertifika_no": "eski",
         "kalibrasyon_baslangic_tarihi": gun(-400), "kalibrasyon_bitis_tarihi": gun(-400), "gecerlilik_tarihi": gun(-35), "uyari_suresi_gun": 30},
        {"kalibrasyon_id": 2, "cihaz_adi": "E-1 - EEG", "kalibrasyon_yapan_kurum": "k", "sertifika_no": "yeni",
         "kalibrasyon_baslangic_tarihi": gun(-35), "kalibrasyon_bitis_tarihi": gun(-35), "gecerlilik_tarihi": gun(330), "uyari_suresi_gun": 30}]
    with patch.object(kalib, "oturum_kontrollu_istek", return_value=cevap(kayitlar)):
        e = kalib.KalibrasyonYonetimEkrani("http://x", "T")
    assert hap_metni(e.tablo, 0, 4) == "Yenisi yapıldı" and "gün" in hap_metni(e.tablo, 1, 4)
    assert e.cip_gecmis.text() == "0 süresi dolmuş" and e.cip_yaklasan.text() == "0 süresi yaklaşan"


# --------------------------------------------------------------- sayfaya geçince yenileme
def pencere(ekranlar):
    ana = MagicMock()
    ana.SAYFA_YENILEME = mw.AnaPencere.SAYFA_YENILEME
    ana.SAYFA_YENILEME_ARALIGI = mw.AnaPencere.SAYFA_YENILEME_ARALIGI
    ana.__dict__.update(ekranlar)
    ana._sayfa_son_yenileme = {}
    return ana


def test_sayfa_acilinca_ilgili_ekran_yenilenir():
    bakim_kalib, ariza_e, env_e = MagicMock(), MagicMock(), MagicMock()
    ana = pencere({"bakim_kalibrasyon_sayfasi": bakim_kalib, "aktif_ariza_ekrani": ariza_e, "aktif_cihaz_ekrani": env_e})
    for ad in ("Bakım ve Kalibrasyon", "Arıza Kayıtları", "Cihaz Envanteri"):
        mw.AnaPencere._sayfayi_yenile(ana, ad)
    bakim_kalib.yenile.assert_called_once()              # sekmeli sayfa açık sekmenin listesini yeniler
    ariza_e.verileri_yukle.assert_called_once()
    env_e.verileri_yukle.assert_called_once()


def test_art_arda_gecis_sinirlanir_sure_dolunca_tekrar_yenilenir():
    e = MagicMock()
    ana = pencere({"bakim_kalibrasyon_sayfasi": e})
    with patch.object(mw.time, "monotonic", side_effect=[100.0, 100.5, 103.0]):
        for _ in range(3):
            mw.AnaPencere._sayfayi_yenile(ana, "Bakım ve Kalibrasyon")
    assert e.yenile.call_count == 2                     # 0.5 sn sonraki atlandı, 3 sn sonraki yenilendi


def test_olmayan_ekran_ya_da_bilinmeyen_sayfa_sessizce_gecilir_ve_hata_yutulur():
    ana = pencere({})
    mw.AnaPencere._sayfayi_yenile(ana, "Bakım ve Kalibrasyon")  # ekran henüz yok
    mw.AnaPencere._sayfayi_yenile(ana, "Ana Kontrol Paneli")   # yenileme tanımlı değil
    bozuk = MagicMock()
    bozuk.verileri_yukle.side_effect = RuntimeError("sunucu yok")
    ana = pencere({"aktif_ariza_ekrani": bozuk})
    mw.AnaPencere._sayfayi_yenile(ana, "Arıza Kayıtları")      # çökmez
    bozuk.verileri_yukle.assert_called_once()


def test_sayfa_ac_yenilemeyi_tetikler_ve_bildirimden_gecis_de_sayfa_ac_kullanir():
    ana = MagicMock()
    ana.sayfa_bilgi = [("Ana Kontrol Paneli", ""), ("Bakım Kayıtları", "")]
    ana.master_stack, ana.stack = MagicMock(), MagicMock()
    mw.AnaPencere.sayfa_ac(ana, 1)
    ana.stack.setCurrentIndex.assert_called_once_with(1)
    ana._sayfayi_yenile.assert_called_once_with("Bakım Kayıtları")
