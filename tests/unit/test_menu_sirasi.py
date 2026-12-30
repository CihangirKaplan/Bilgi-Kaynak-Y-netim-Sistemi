"""Sol menü sırası: raporlar grupların sonunda toplanır."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from client.main_window import MENU


def _gruplar():
    return {ad: [oge["ad"] for oge in ogeler] for ad, ogeler in MENU}


def test_yonetim_ve_denetimde_oda_yonetimi_basta_yonetim_raporlari_en_altta():
    adlar = _gruplar()["YÖNETİM & DENETİM"]
    assert adlar[0] == "Oda Yönetimi"
    assert adlar[-1] == "Yönetim Raporları ve İstatistikler"
    assert sorted(adlar) == sorted(["Oda Yönetimi", "Kullanıcı & Personel", "Denetim Kayıtları", "Yetki Raporu", "Sistem Durumu",
                                    "Yönetim Raporları ve İstatistikler"])               # hiçbir öğe kaybolmadı


def test_ogrenci_ve_faaliyet_grubunda_dort_rapor_tek_sayfada_grubun_sonunda():
    adlar = _gruplar()["ÖĞRENCİ & FAALİYET YÖNETİMİ"]
    assert adlar[-1] == "Öğrenci & Faaliyet Raporları"
    assert adlar[:5] == ["Öğrenciler", "Faaliyet Kayıtları", "Danışma Masası", "Danışma Masası Yönetimi", "Oda Etkinlikleri"]
    assert len(adlar) == 6
    assert not {"Puan Raporu", "Öğrenci Raporu", "Faaliyet Raporu", "Danışma Masası Raporları"} & set(adlar)       # artık sekme


def test_menu_ogeleri_tekrarsiz_ve_diger_gruplar_degismedi():
    gruplar = _gruplar()
    tum = [ad for adlar in gruplar.values() for ad in adlar]
    assert len(tum) == len(set(tum))
    assert gruplar["GENEL BAKIŞ"] == ["Ana Kontrol Paneli", "Oda Kullanımı", "Oda Kullanım Raporu"]
    assert gruplar["KLİNİK OPERASYON"] == ["Randevu Yönetimi", "Danışanlar", "Randevu Raporları"]
    assert gruplar["CİHAZ YAŞAM DÖNGÜSÜ"][-1] == "Cihaz Raporları"
