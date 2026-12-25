"""İzin otomatik tamamlama: bir izin verilirken çalışması için gereken izinler hesaplanır (gerçek menüyle), roller denetlenir, matriste uyarı çıkar."""
from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

import client.izin_bagimliliklari as ib
import client.main_window as mw
import client.sayfalar_rol_izin as sri
from client.main_window import IZIN_KODLARI, ROLLER, izin_var, sayfa_izni_var
# İzin bağları sekme sekme hesaplanır (Bakım ve Kalibrasyon sayfasının sekmeleri ayrı öğedir): uygulamanın kullandığı menü budur.
from client.main_window import IZIN_MENUSU as MENU

TABLO = ib.tamamlama_tablosu(MENU, IZIN_KODLARI)


def eksik(kod, sahip=()):
    return ib.eksik_izinler(kod, set(sahip), TABLO)


def test_randevu_olusturma_takvim_ve_oda_izinlerini_getirir():
    assert eksik("RANDEVU_OLUSTUR") == {"TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE"}
    assert eksik("RANDEVU_DUZENLE") == {"TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE"}
    assert eksik("RANDEVU_IPTAL") == {"TAKVIM_GORUNTULE"}                          # iptal form açmaz: oda izni gerekmez
    assert eksik("RANDEVU_OLUSTUR", {"TAKVIM_GORUNTULE"}) == {"ODA_DURUMU_GORUNTULE"}   # rolde olanlar tekrar istenmez
    assert eksik("RANDEVU_OLUSTUR", {"TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE"}) == set()


@pytest.mark.parametrize("kod", ["TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE", "CIHAZ_UYGUNLUK_GORUNTULE", "AUDIT_KAYITLARI_INCELE",
                                 "FAALIYET_KAYITLARI_DUZENLE", "YONETIM_RAPORLARI_GORUNTULE"])
def test_tek_basina_calisan_goruntuleme_izinleri_yetki_sismesi_yapmaz(kod):
    assert eksik(kod) == set()


def test_oda_yonetimi_izinleri_birbirini_ve_oda_listesini_getirir():
    assert eksik("ODA_EKLE") == {"ODA_DUZENLE", "ODA_DURUMU_GORUNTULE"}
    assert eksik("ODA_DUZENLE") == {"ODA_EKLE", "ODA_DURUMU_GORUNTULE"}
    oge = next(o for _, og in MENU for o in og if o["ad"] == "Oda Yönetimi")
    assert not sayfa_izni_var(_rol("ODA_EKLE", "ODA_DUZENLE"), oge)                # oda listesi izni olmadan sayfa boş açılırdı
    assert sayfa_izni_var(_rol("ODA_EKLE", "ODA_DUZENLE", "ODA_DURUMU_GORUNTULE"), oge)


@pytest.mark.parametrize("kod,beklenen", [
    ("CIHAZ_ENVANTER_YONET", {"CIHAZ_UYGUNLUK_GORUNTULE"}),                          # Cihaz Envanteri sayfası cihaz listesini yükler
    ("CIHAZ_EKLE", {"CIHAZ_ENVANTER_YONET", "CIHAZ_UYGUNLUK_GORUNTULE"}),
    ("BAKIM_KAYITLARI_YONET", {"BAKIM_KAYITLARI_GORUNTULE", "CIHAZ_UYGUNLUK_GORUNTULE"}),
    ("ARIZA_KAYITLARI_YONET", {"CIHAZ_UYGUNLUK_GORUNTULE"}),
    ("CIHAZ_REZERVASYON", {"CIHAZ_UYGUNLUK_GORUNTULE"}),
    ("KULLANICI_PASIFLESTIR", {"KULLANICI_OLUSTUR"}),
])
def test_cihaz_ve_kullanici_dugme_izinleri_gereklerini_getirir(kod, beklenen):
    assert eksik(kod) == beklenen


def _rol(*kodlar):
    mw.yetkileri_ayarla("rol_tamamlama_test", kodlar)
    return "rol_tamamlama_test"


@pytest.fixture(autouse=True)
def _temizle():
    yield
    mw._SUNUCU_YETKILERI.pop("rol_tamamlama_test", None)


def test_tamamlanan_izinlerle_sayfa_ve_dugmeler_gercekten_acilir():
    """Uçtan uca: yalnız 'Randevu oluştur' verilmiş rol + önerilen izinler = Randevu Yönetimi ve Danışanlar sayfaları ve Yeni Randevu düğmesi tam çalışır."""
    kodlar = {"RANDEVU_OLUSTUR"} | eksik("RANDEVU_OLUSTUR")
    rol = _rol(*kodlar)
    ogeler = {o["ad"]: o for _, og in MENU for o in og}
    assert sayfa_izni_var(rol, ogeler["Randevu Yönetimi"]) and sayfa_izni_var(rol, ogeler["Danışanlar"])
    oge = ogeler["Randevu Yönetimi"]
    assert "＋  Yeni Randevu" in [a[0] for a in oge["aksiyon"] if izin_var(rol, a[1]) and all(
        izin_var(rol, e) for e in mw.aksiyon_ek_izinleri(oge, a[0]))]


@pytest.mark.parametrize("rol", ROLLER)
def test_hazir_rollerde_eksik_bagli_izin_yoktur(rol):
    sahip = {k for ad, kodlar in IZIN_KODLARI.items() if izin_var(rol, ad) for k in kodlar}
    assert ib.rol_eksikleri(sahip, TABLO) == set()


def test_rol_eksikleri_yarim_rolu_yakalar():
    assert ib.rol_eksikleri({"RANDEVU_OLUSTUR"}, TABLO) == {"TAKVIM_GORUNTULE", "ODA_DURUMU_GORUNTULE"}
    assert ib.rol_eksikleri({"RANDEVU_OLUSTUR"}, TABLO, tanimli={"TAKVIM_GORUNTULE"}) == {"TAKVIM_GORUNTULE"}   # tanımsız izin önerilmez


# ---------------------------------------------------------------- matris sayfası: uyarı bandı ve tek tuşla tamamlama
IZINLER = [
    {"izin_id": 1, "izin_adi": "TAKVIM_GORUNTULE", "gorunen_ad": "Randevu takvimini görüntüleme"},
    {"izin_id": 2, "izin_adi": "RANDEVU_OLUSTUR", "gorunen_ad": "Randevu oluşturma"},
    {"izin_id": 3, "izin_adi": "ODA_DURUMU_GORUNTULE", "gorunen_ad": "Oda kullanım durumunu görüntüleme"},
]
ROLLER_M = [{"rol_id": 1, "rol_adi": "ROL_YARDIMCI", "gorunen_ad": "Psikolog Yardımcısı"}, {"rol_id": 6, "rol_adi": "ADMIN", "gorunen_ad": "Admin"}]


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def sayfa(qt_app, rol_izin_map):
    s = sri.RolIzinSayfasi(None, "t", "http://s")
    s.matris_tablosunu_doldur({"roller": ROLLER_M, "izinler": IZINLER, "rol_izin_map": rol_izin_map})
    return s


def test_yarim_rol_matriste_uyari_bandi_gosterir(qt_app):
    s = sayfa(qt_app, {"1": [2], "6": [1, 2, 3]})                                  # yardımcıda yalnız Randevu oluşturma
    assert not s.eksik_paneli.isHidden()
    assert "Psikolog Yardımcısı" in s.lbl_eksik.text() and "Oda kullanım durumunu görüntüleme" in s.lbl_eksik.text()
    assert "Admin" not in s.lbl_eksik.text()                                       # ADMIN her zaman tam yetkili


def test_tam_roller_icin_uyari_bandi_gizlidir(qt_app):
    assert sayfa(qt_app, {"1": [1, 2, 3], "6": [1, 2, 3]}).eksik_paneli.isHidden()


def test_tamamla_onayla_eksik_izinleri_rolle_birlikte_gonderir(qt_app):
    s = sayfa(qt_app, {"1": [2], "6": [1, 2, 3]})
    with patch.object(sri, "onay_sor", return_value=True), \
            patch.object(sri, "izinleri_ekle", return_value=True) as ekle, patch.object(s, "verileri_yukle") as yenile:
        s.eksikleri_tamamla()
    assert ekle.call_args.args[4] == {"TAKVIM_GORUNTULE": {1}, "ODA_DURUMU_GORUNTULE": {1}}
    assert yenile.called


def test_tamamla_hayir_denirse_hicbir_sey_gonderilmez(qt_app):
    s = sayfa(qt_app, {"1": [2], "6": [1, 2, 3]})
    with patch.object(sri, "onay_sor", return_value=False), patch.object(sri, "izinleri_ekle") as ekle:
        s.eksikleri_tamamla()
    assert not ekle.called


# ---------------------------------------------------------------- her izin tek tek: ekleme ve kaldırma tutarlılığı
TUM_KODLAR = sorted({k for kodlar in IZIN_KODLARI.values() for k in kodlar})


def test_tum_izinler_bir_arada_tutarlidir():
    assert ib.rol_eksikleri(set(TUM_KODLAR), TABLO) == set()


@pytest.mark.parametrize("kod", TUM_KODLAR)
def test_her_izin_verilince_tamamlananla_birlikte_tutarli_rol_olusur(kod):
    """İzin + önerilen tamamlayıcılar = eksiksiz rol (ikinci bir tamamlama gerekmez, zincirleme dahil)."""
    rol = {kod} | eksik(kod)
    assert ib.rol_eksikleri(rol, TABLO) == set(), kod


@pytest.mark.parametrize("kod", TUM_KODLAR)
def test_her_izin_kaldirilinca_bagli_izinler_de_kalkarsa_rol_tutarli_kalir(kod):
    tum = set(TUM_KODLAR)
    kalan = tum - {kod} - ib.etkilenen_izinler(kod, tum, TABLO)
    assert ib.rol_eksikleri(kalan, TABLO) == set(), kod


def test_kaldirma_etkisi_cihaz_envanterini_de_kapsar():
    """Ekran görüntüsündeki durum: 'Cihaz uygunluğunu görüntüleme' kalkarsa 'Cihaz envanterini yönetme' (sayfa) ve cihaz düğmeleri etkilenir."""
    etkilenen = ib.etkilenen_izinler("CIHAZ_UYGUNLUK_GORUNTULE", set(TUM_KODLAR), TABLO)
    assert {"CIHAZ_ENVANTER_YONET", "CIHAZ_EKLE", "BAKIM_KAYITLARI_YONET", "ARIZA_KAYITLARI_YONET", "CIHAZ_REZERVASYON"} <= etkilenen
    assert "TAKVIM_GORUNTULE" not in etkilenen


def test_eski_tutarsizlik_kaldirmada_etkilenen_sayilmaz():
    """Rolde zaten eksik olan izin (eski hata) kaldırma yüzünden bozulmuş sayılmaz; kullanıcı gereksiz yere uyarılmaz."""
    rol = {"RANDEVU_OLUSTUR", "CIHAZ_UYGUNLUK_GORUNTULE"}                          # RANDEVU_OLUSTUR zaten takvimsiz
    assert "RANDEVU_OLUSTUR" not in ib.etkilenen_izinler("CIHAZ_UYGUNLUK_GORUNTULE", rol, TABLO)


@pytest.mark.parametrize("oge", [o for _, og in MENU for o in og if o["izin"] and IZIN_KODLARI.get(o["izin"])
                                    and o["izin"] not in mw.IZIN_SADECE_ROL], ids=lambda o: o["ad"])      # Danışma masası oturumu yalnız Danışma Öğrencisi rolüne tanımlı
def test_her_sayfa_kapi_izni_ve_tamamlananla_gorunur_ve_dugmeleri_acilir(oge):
    """Sayfanın kapı izinleri + önerilen tamamlayıcılar verilince sayfa görünür; düğme izni + tamamlayıcılar verilince düğme açılır."""
    kapi = set(IZIN_KODLARI[oge["izin"]])
    rol = _rol(*(kapi | {k for kod in kapi for k in eksik(kod)}))
    assert sayfa_izni_var(rol, oge), oge["ad"]
    for etiket, izin in oge["aksiyon"]:
        kodlar = set(IZIN_KODLARI.get(izin, ()))
        if not kodlar:
            continue
        rol = _rol(*(kodlar | {k for kod in kodlar for k in eksik(kod)}))
        assert sayfa_izni_var(rol, oge), (oge["ad"], etiket)
        assert izin_var(rol, izin) and all(izin_var(rol, e) for e in mw.aksiyon_ek_izinleri(oge, etiket)), (oge["ad"], etiket)


# ---------------------------------------------------------------- menüde geçmeyen izinler (öğrenci silme, oda etkinliği yönetme, duyuru, personel)
def test_menude_gecmeyen_her_iznin_bagi_acikca_tanimlidir():
    """Yeni bir izin menüde geçmiyorsa ya bir sayfaya bağlı olduğu (SABIT_ONKOSULLAR) ya da bağımsız olduğu (BAGIMSIZ_IZINLER) yazılmalı;
    aksi halde İzin Düzenle onu 'bağımsız' sanıp eksik izinle verir (öğrenci silme izninde yaşanan hata)."""
    menude = set()
    for _, og in MENU:
        for o in og:
            for ad in [o.get("izin")] + list(o.get("ek_izin", ())) + list(o.get("aksiyon_ek_izin", ())) + [a[1] for a in o.get("aksiyon", [])]:
                menude |= set(IZIN_KODLARI.get(ad, ()))
    tanimsiz = set(TUM_KODLAR) - menude - set(ib.SABIT_ONKOSULLAR) - set(ib.BAGIMSIZ_IZINLER)
    assert not tanimsiz, f"Menüde geçmeyen ve bağı tanımlanmamış izinler: {sorted(tanimsiz)}"


def test_ogrenci_kaydi_silme_ogrenciler_sayfasinin_iznini_getirir():
    assert eksik("OGRENCI_KAYDI_SIL") == {"FAALIYET_KAYITLARI_DUZENLE"}
    assert eksik("OGRENCI_KAYDI_SIL", {"FAALIYET_KAYITLARI_DUZENLE"}) == set()


def test_oda_etkinligi_yonetme_goruntuleme_iznini_getirir():
    assert eksik("ODA_ETKINLIK_YONET") == {"ODA_ETKINLIK_GORUNTULE"}


def test_duyuru_yonetme_ve_personel_tanimlama():
    assert eksik("DUYURU_YONET") == set()                                          # ana panelde, sayfa gerektirmez
    assert eksik("PERSONEL_TANIMLA") == {"KULLANICI_OLUSTUR"}


def test_yeni_baglar_icin_not_vardir_ve_kaldirma_etkisi_hesaplanir():
    notlar = ib.izin_notlari()
    assert "'Öğrenciler'" in notlar["OGRENCI_KAYDI_SIL"] and "'Oda Etkinlikleri'" in notlar["ODA_ETKINLIK_YONET"]
    tum = set(TUM_KODLAR)
    assert "OGRENCI_KAYDI_SIL" in ib.etkilenen_izinler("FAALIYET_KAYITLARI_DUZENLE", tum, TABLO)
    assert "ODA_ETKINLIK_YONET" in ib.etkilenen_izinler("ODA_ETKINLIK_GORUNTULE", tum, TABLO)


# ---------------------------------------------------------------- matriste bağlı izinler yan yana ve aynı renkte
KODLAR_M = {
    1: ("DUYURU_YONET", "Duyuruları yönet"), 2: ("RANDEVU_OLUSTUR", "Randevu oluştur"), 3: ("CIHAZ_EKLE", "Cihaz ekle"),
    4: ("TAKVIM_GORUNTULE", "Takvim görüntüle"), 5: ("ODA_DURUMU_GORUNTULE", "Oda durumu görüntüle"), 6: ("AUDIT_KAYITLARI_INCELE", "Audit incele"),
    7: ("RANDEVU_IPTAL", "Randevu iptal"), 8: ("CIHAZ_ENVANTER_YONET", "Cihaz envanter yönet"), 9: ("CIHAZ_UYGUNLUK_GORUNTULE", "Cihaz uygunluk"),
}
IZINLER_M = [{"izin_id": i, "izin_adi": k, "gorunen_ad": ad} for i, (k, ad) in KODLAR_M.items()]      # bilerek karışık sırada


def matris_sayfasi(qt_app):
    s = sri.RolIzinSayfasi(None, "t", "http://s")
    s.matris_tablosunu_doldur({"roller": ROLLER_M, "izinler": IZINLER_M, "rol_izin_map": {"1": [1, 2, 4, 5], "6": list(KODLAR_M)}})
    return s


def _satirlar(s):
    return [(s.tablo.item(r, 0).toolTip().split("\n")[0], r) for r in range(s.tablo.rowCount())]


def test_gruplama_fonksiyonu_bagli_izinleri_yan_yana_temel_izni_basa_koyar():
    sonuc = ib.izin_gruplari([k for k, _ in KODLAR_M.values()], MENU, IZIN_KODLARI)
    kodlar = [k for k, _ in sonuc]
    grup = dict(sonuc)
    assert grup["TAKVIM_GORUNTULE"] == grup["RANDEVU_OLUSTUR"] == grup["RANDEVU_IPTAL"] == grup["ODA_DURUMU_GORUNTULE"] is not None
    assert grup["CIHAZ_EKLE"] == grup["CIHAZ_ENVANTER_YONET"] == grup["CIHAZ_UYGUNLUK_GORUNTULE"] is not None
    assert grup["RANDEVU_OLUSTUR"] != grup["CIHAZ_EKLE"]
    assert grup["DUYURU_YONET"] is None and grup["AUDIT_KAYITLARI_INCELE"] is None
    assert kodlar.index("TAKVIM_GORUNTULE") < kodlar.index("RANDEVU_OLUSTUR")            # temel izin, ona bağlıdan önce
    assert kodlar.index("CIHAZ_UYGUNLUK_GORUNTULE") < kodlar.index("CIHAZ_EKLE")
    assert kodlar[-2:] == ["DUYURU_YONET", "AUDIT_KAYITLARI_INCELE"]                     # bağımsızlar sonda, kendi sıralarında


def test_her_grup_bitisiktir_arada_baska_grubun_izni_yoktur():
    sonuc = ib.izin_gruplari([k for k, _ in KODLAR_M.values()], MENU, IZIN_KODLARI)
    gorulen, onceki = set(), "yok"
    for _, no in sonuc:
        if no != onceki:
            assert no is None or no not in gorulen, "grup bölünmüş"
            if no is not None:
                gorulen.add(no)
        onceki = no


def test_gruplamada_tum_gercek_izinler_kaybolmaz_ve_tekrarlanmaz():
    karisik = list(reversed(TUM_KODLAR))
    sonuc = ib.izin_gruplari(karisik, MENU, IZIN_KODLARI)
    assert sorted(k for k, _ in sonuc) == sorted(karisik)


def test_matris_satirlari_gruplanmis_sirada_ve_ayni_zemin_renginde(qt_app):
    s = matris_sayfasi(qt_app)
    adlar = [k for k, _ in _satirlar(s)]
    assert adlar.index("TAKVIM_GORUNTULE") < adlar.index("RANDEVU_OLUSTUR")
    assert adlar[-2:] == ["DUYURU_YONET", "AUDIT_KAYITLARI_INCELE"]
    zemin = {k: s.tablo.item(r, 0).background().color().name() for k, r in _satirlar(s)}
    assert zemin["TAKVIM_GORUNTULE"] == zemin["RANDEVU_OLUSTUR"] == zemin["ODA_DURUMU_GORUNTULE"] == zemin["RANDEVU_IPTAL"]
    assert zemin["CIHAZ_EKLE"] == zemin["CIHAZ_UYGUNLUK_GORUNTULE"] and zemin["CIHAZ_EKLE"] != zemin["TAKVIM_GORUNTULE"]
    # rol sütunlarındaki hücreler de aynı zeminde
    r = dict(_satirlar(s))["RANDEVU_OLUSTUR"]
    assert s.tablo.item(r, 1).background().color().name() == zemin["RANDEVU_OLUSTUR"]


def test_bagli_izinlerde_renkli_nokta_vardir_bagimsizlarda_yoktur(qt_app):
    s = matris_sayfasi(qt_app)
    satir = dict(_satirlar(s))
    assert not s.tablo.item(satir["RANDEVU_OLUSTUR"], 0).icon().isNull() and not s.tablo.item(satir["CIHAZ_EKLE"], 0).icon().isNull()
    assert s.tablo.item(satir["DUYURU_YONET"], 0).icon().isNull() and s.tablo.item(satir["AUDIT_KAYITLARI_INCELE"], 0).icon().isNull()


def test_nokta_ipucu_birlikte_calisan_izinleri_listeler_ve_aciklama_satiri_renk_kuralini_soyler(qt_app):
    s = matris_sayfasi(qt_app)
    ipucu = s.tablo.item(dict(_satirlar(s))["RANDEVU_OLUSTUR"], 0).toolTip()
    assert "Birlikte çalışan izinler (aynı renk)" in ipucu and "Takvim görüntüle" in ipucu and "Oda durumu görüntüle" in ipucu
    assert "Cihaz ekle" not in ipucu
    assert "Aynı renkli noktaya" in s.lbl_aciklama.text() and not s.lbl_aciklama.isHidden()


def test_gruplama_secili_izin_kimligini_bozmaz(qt_app):
    s = matris_sayfasi(qt_app)
    r = dict(_satirlar(s))["RANDEVU_OLUSTUR"]
    s.tablo.selectRow(r)
    assert s.secili_izin_id() == 2


def test_bilgi_dugmeli_satirlarda_kap_saydamdir_ad_yazisi_kapanmaz(qt_app):
    """Düğme kabına zemin rengi verilirse opak kalıp iznin adını örter (görüntüde yakalanan hata); kap saydam kalmalı."""
    s = matris_sayfasi(qt_app)
    r = dict(_satirlar(s))["RANDEVU_OLUSTUR"]                                       # notu olan satır: hücrede ⓘ düğmeli kap var
    kap = s.tablo.cellWidget(r, 0)
    assert kap is not None and kap.styleSheet() == "" and not kap.autoFillBackground()
    assert s.tablo.item(r, 0).text() == "Randevu oluştur"


# ---------------------------------------------------------------- yalnızca belirli role anlamlı izinler (Danışma Oturumu Yönet)
ROLLER_K = [
    {"rol_id": 1, "rol_adi": "DANISMA_OGRENCISI", "gorunen_ad": "Danışma Öğrencisi"},
    {"rol_id": 2, "rol_adi": "ROL_DENEME", "gorunen_ad": "deneme"},
    {"rol_id": 6, "rol_adi": "ADMIN", "gorunen_ad": "Sistem Admin"},
]
IZINLER_K = [
    {"izin_id": 1, "izin_adi": "DANISMA_OTURUMU_YONET", "gorunen_ad": "Danışma Oturumu Yönet"},
    {"izin_id": 2, "izin_adi": "AUDIT_KAYITLARI_INCELE", "gorunen_ad": "Audit Kayıtları İncele"},
]
MATRIS_K = {"roller": ROLLER_K, "izinler": IZINLER_K, "rol_izin_map": {"1": [1], "2": [1, 2], "6": [1, 2]}}   # deneme'ye yanlışlıkla verilmiş


def test_kisitli_izin_tablosu_istemcideki_rol_kisitiyla_tutarlidir():
    """İstemci kuralı (IZIN_SADECE_ROL, rol anahtarıyla) ile matris kuralı (teknik rol adıyla) aynı izinleri kapsamalı."""
    istemci = {IZIN_KODLARI[ad][0] for ad in mw.IZIN_SADECE_ROL}
    assert istemci == set(ib.ROL_KISITLI_IZINLER)
    assert mw.IZIN_SADECE_ROL["Danışma masası oturumunu yönetme"] == {"ogrenci"}
    assert ib.ROL_KISITLI_IZINLER["DANISMA_OTURUMU_YONET"][0] == {"DANISMA_OGRENCISI"}


def test_rol_icin_gecerli_mi():
    assert ib.rol_icin_gecerli_mi("DANISMA_OTURUMU_YONET", "DANISMA_OGRENCISI")
    assert ib.rol_icin_gecerli_mi("DANISMA_OTURUMU_YONET", "ADMIN")                  # ADMIN her zaman tam yetkili
    assert not ib.rol_icin_gecerli_mi("DANISMA_OTURUMU_YONET", "ROL_DENEME")
    assert not ib.rol_icin_gecerli_mi("DANISMA_OTURUMU_YONET", "MEMUR")
    assert ib.rol_icin_gecerli_mi("AUDIT_KAYITLARI_INCELE", "ROL_DENEME")           # kısıtı olmayan izin her rolde geçerli


def test_gecersiz_atamalar_yalniz_yanlis_rolu_bulur_admini_saymaz():
    assert ib.gecersiz_atamalar(MATRIS_K) == {2: ["DANISMA_OTURUMU_YONET"]}
    assert ib.gecersiz_atamalar({**MATRIS_K, "rol_izin_map": {"1": [1], "6": [1, 2]}}) == {}


def test_not_yalnizca_danisma_ogrencisi_rolu_icindir_der():
    notu = ib.izin_notlari()["DANISMA_OTURUMU_YONET"]
    assert "Yalnızca Danışma Öğrencisi rolü içindir" in notu and "verilemez" in notu and "'Danışma Masası' sayfasını" in notu


def test_izin_duzenle_diger_roller_kapali_ve_eski_atama_kaydedince_kalkar(qt_app):
    import client.rol_izin_diyaloglari as rid
    d = rid.IzinDuzenleDialog("http://s", "t", 1, ROLLER_K, MATRIS_K)
    ogrenci, deneme = d.rol_checkboxlar[1], d.rol_checkboxlar[2]
    assert ogrenci.isEnabled() and ogrenci.isChecked()
    assert not deneme.isEnabled() and not deneme.isChecked()                          # eski yanlış atama işaretsiz gelir
    assert "(geçerli değil)" in deneme.text() and "yalnızca Danışma Öğrencisi" not in deneme.text()     # kısa etiket; neden ipucunda
    assert "yalnızca Danışma Öğrencisi" in deneme.toolTip() and "Kaydet'e basınca kaldırılır" in deneme.toolTip()
    # Kaydet: deneme artık gönderilen rol listesinde yok (atama kalkar), Danışma Öğrencisi ve Admin korunur
    from unittest.mock import MagicMock
    with patch.object(rid, "oturum_kontrollu_istek", return_value=MagicMock(status_code=200)) as put, \
            patch.object(rid.QMessageBox, "information"), patch.object(rid, "onay_sor", return_value=True):
        d.kaydet()
    assert sorted(put.call_args.kwargs["json"]["verilen_rol_idleri"]) == [1, 6]


def test_izin_duzenle_kisiti_olmayan_izinde_tum_roller_acik(qt_app):
    import client.rol_izin_diyaloglari as rid
    d = rid.IzinDuzenleDialog("http://s", "t", 2, ROLLER_K, MATRIS_K)
    assert all(k.isEnabled() for k in d.rol_checkboxlar.values())


def test_matriste_gecersiz_atama_turuncu_uyari_ve_bantta_listelenir(qt_app):
    s = sri.RolIzinSayfasi(None, "t", "http://s")
    s.matris_tablosunu_doldur(MATRIS_K)
    sat = {s.tablo.item(r, 0).toolTip().split("\n")[0]: r for r in range(s.tablo.rowCount())}["DANISMA_OTURUMU_YONET"]
    sutun = {r["rol_id"]: i for i, r in enumerate(ROLLER_K, start=1)}
    gecersiz, gecerli, bos = s.tablo.item(sat, sutun[2]), s.tablo.item(sat, sutun[1]), s.tablo.item(sat + 1, sutun[2])
    assert gecersiz.text() == "⚠" and "GEÇERSİZ atama" in gecersiz.toolTip() and gecersiz.foreground().color().name() == "#b45309"
    assert gecerli.text() == "✔"
    assert not s.eksik_paneli.isHidden() and "anlamsız izin atamaları" in s.lbl_eksik.text() and "deneme → Danışma Oturumu Yönet" in s.lbl_eksik.text()
    assert s.btn_eksik_tamamla.isHidden()                                              # tek tuşla tamamlama bu uyarı için değil


def test_gecerli_matriste_uyari_bandi_gizli(qt_app):
    s = sri.RolIzinSayfasi(None, "t", "http://s")
    s.matris_tablosunu_doldur({**MATRIS_K, "rol_izin_map": {"1": [1], "2": [2], "6": [1, 2]}})
    assert s.eksik_paneli.isHidden()
