"""Rol & İzin Yönetimi: tek başına sekme açmayan izinler için uyarı notu.

Notlar menü tanımından otomatik üretilir; bu testler hem üretim mantığını hem de İzin Düzenle penceresi ile
matristeki görünümü doğrular. Gerçek sunucu kullanılmaz.
"""
import pytest
from unittest.mock import MagicMock, patch

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QApplication, QMessageBox, QToolButton

import client.izin_bagimliliklari as ib
import client.main_window as mw
import client.rol_izin_diyaloglari as rid
import client.sayfalar_rol_izin as sri


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


# ================================================================ üretim mantığı (sahte menü)
MENU = [
    ("BÖLÜM", [
        dict(ad="Ana Panel", izin=None, aksiyon=[]),
        dict(ad="Kullanıcılar", izin="Kullanıcı oluşturma",
             aksiyon=[("Oluştur", "Kullanıcı oluşturma"), ("Pasifleştir", "Kullanıcı pasifleştirme")]),
        dict(ad="Odalar", izin="Oda yönetimi", aksiyon=[]),
        dict(ad="Raporlar", izin="Rapor izni", aksiyon=[("Dışa aktar", "Aktarma izni")]),
        dict(ad="Arşiv", izin="Arşiv izni", aksiyon=[("Dışa aktar", "Aktarma izni")]),
    ]),
]
KODLAR = {
    "Kullanıcı oluşturma": ("K_OLUSTUR",), "Kullanıcı pasifleştirme": ("K_PASIF",), "Oda yönetimi": ("ODA_EKLE", "ODA_DUZENLE"),
    "Rapor izni": ("RAPOR",), "Arşiv izni": ("ARSIV",), "Aktarma izni": ("AKTAR",),
}


def test_sayfanin_kendi_izni_not_almaz_dugme_izni_not_alir():
    notlar = ib.bagimlilik_notlari(MENU, KODLAR)
    assert "K_OLUSTUR" not in notlar and "RAPOR" not in notlar and "ARSIV" not in notlar
    assert "K_PASIF" in notlar


def test_dugme_izni_notu_sayfayi_ve_gereken_izni_soyler():
    not_ = ib.bagimlilik_notlari(MENU, KODLAR)["K_PASIF"]
    assert "tek başına yeni bir sekme açmaz" in not_ and "'Kullanıcılar'" in not_ and "Birlikte verilmesi gerekenler" in not_
    assert "  •  Kullanıcı oluşturma: 'Kullanıcılar' sayfasının görünmesi için" in not_


def test_birden_cok_izin_isteyen_sayfada_her_izin_digerini_anar():
    notlar = ib.bagimlilik_notlari(MENU, KODLAR)
    assert "ODA_DUZENLE" in notlar["ODA_EKLE"] and "ODA_EKLE" in notlar["ODA_DUZENLE"]
    assert "'Odalar'" in notlar["ODA_EKLE"] and "birlikte" in notlar["ODA_EKLE"]


def test_ayni_izin_iki_sayfanin_dugmesiyse_ikisi_de_yazilir_ve_gerekenler_listelenir():
    not_ = ib.bagimlilik_notlari(MENU, KODLAR)["AKTAR"]
    assert "'Raporlar' ve 'Arşiv'" in not_ and "Rapor izni: 'Raporlar' sayfasının görünmesi için" in not_ and "Arşiv izni: 'Arşiv' sayfasının görünmesi için" in not_


def test_baska_bir_sayfayi_tek_basina_acan_izin_dugme_olsa_da_not_almaz():
    menu = [("B", [dict(ad="A", izin="X izni", aksiyon=[]), dict(ad="B", izin="Y izni", aksiyon=[("d", "X izni")])])]
    assert "X" not in ib.bagimlilik_notlari(menu, {"X izni": ("X",), "Y izni": ("Y",)})


def test_etiketler_verilirse_notlarda_matristeki_gorunen_adlar_kullanilir():
    notlar = ib.bagimlilik_notlari(MENU, KODLAR, {"K_OLUSTUR": "Yeni kullanıcı kaydı", "ODA_DUZENLE": "Oda bilgisini düzenleme"})
    assert "Yeni kullanıcı kaydı" in notlar["K_PASIF"] and "Oda bilgisini düzenleme" in notlar["ODA_EKLE"]


def test_menuye_yeni_dugme_eklenince_not_kendiliginden_olusur():
    menu = [("B", [dict(ad="Sayfa", izin="Temel", aksiyon=[("Yeni düğme", "Yeni izin")])])]
    notlar = ib.bagimlilik_notlari(menu, {"Temel": ("TEMEL",), "Yeni izin": ("YENI",)})
    assert "YENI" in notlar and "TEMEL" not in notlar


def test_sabit_notlar_menude_karsiligi_olmayan_izinler_icin_eklenir_ve_menu_notunun_ustune_yazmaz():
    notlar = ib.bagimlilik_notlari(MENU, KODLAR)
    assert notlar["IZIN_TANIMLA"] == ib.SABIT_NOTLAR["IZIN_TANIMLA"]
    ozel = ib.bagimlilik_notlari([("B", [dict(ad="S", izin="T", aksiyon=[("d", "P")])])], {"T": ("T",), "P": ("PERSONEL_TANIMLA",)})
    assert "'S'" in ozel["PERSONEL_TANIMLA"]                                  # menüden üretilen not korunur


def test_etiketler_matristen_gorunen_adi_ve_yoksa_teknik_adi_alir():
    matris = {"izinler": [{"izin_adi": "A", "gorunen_ad": "Görünen A"}, {"izin_adi": "B", "gorunen_ad": ""}, {"izin_adi": ""}]}
    assert ib.etiketler_matristen(matris) == {"A": "Görünen A", "B": "B"}
    assert ib.etiketler_matristen(None) == {} and ib.etiketler_matristen({}) == {}


# ================================================================ uygulamanın gerçek menüsü
DUGME_IZINLERI = {
    "KULLANICI_PASIFLESTIR", "ROL_ATAMA_DEGISTIRME", "KULLANICI_PAROLA_SIFIRLA", "CIHAZ_EKLE", "RANDEVU_DUZENLE", "RANDEVU_IPTAL",
    "IZIN_DUZENLE", "ROL_OLUSTUR", "ROL_DUZENLE", "FAALIYET_BIRIMI_DUZENLE",
    "BAKIM_KAYITLARI_YONET", "KALIBRASYON_KAYITLARI_YONET",       # kayıt ekleme/düzenleme/silme düğmeleri; sayfa 'görüntüleme' izniyle açılır
}
SEKME_ACAN_IZINLER = {
    "KULLANICI_OLUSTUR", "ROL_IZIN_YONET", "FAALIYET_KAYITLARI_DUZENLE", "AUDIT_KAYITLARI_INCELE", "BAKIM_KAYITLARI_GORUNTULE",
    "KALIBRASYON_KAYITLARI_GORUNTULE",
}
# Sayfayı açan ama sayfanın yüklediği veri için başka izin de isteyen izinler: yalnızca "birlikte verilmelidir" notu alır, "tek başına sekme açmaz" demez
EK_IZINLI_SEKME_ACANLAR = {"TAKVIM_GORUNTULE", "RANDEVU_OLUSTUR", "ODA_DURUMU_GORUNTULE", "ARIZA_KAYITLARI_YONET"}
# Sekmesini yalnızca başka bir izinle birlikte açan izin: Cihaz Envanteri cihaz listesini Cihaz uygunluğu iznine bağlı yükler.
BIRLIKTE_SEKME_ACANLAR = {"CIHAZ_ENVANTER_YONET"}


def test_gercek_menude_dugme_izinlerinin_hepsi_not_alir():
    notlar = ib.izin_notlari()
    assert DUGME_IZINLERI <= set(notlar)
    assert all("tek başına yeni bir sekme açmaz" in notlar[k] for k in DUGME_IZINLERI)


def test_gercek_menude_kendi_basina_sekme_acan_izinler_not_almaz():
    assert not (SEKME_ACAN_IZINLER & set(ib.izin_notlari()))


def test_ek_izinli_sekme_acan_izinler_yalniz_birlikte_notu_alir():
    notlar = ib.izin_notlari()
    for kod in (EK_IZINLI_SEKME_ACANLAR - {"RANDEVU_OLUSTUR"}) & set(notlar):
        assert "birlikte verilmelidir" in notlar[kod] or "ayrıca verilmelidir" in notlar[kod], kod
    assert "'Danışanlar'" in notlar["RANDEVU_OLUSTUR"]            # düğme izni olduğu için "tek başına sekme açmaz" demesi doğru; ek bağı da yazar
    assert "tek başına yeni bir sekme açmaz" not in notlar["TAKVIM_GORUNTULE"] and "tek başına yeni bir sekme açmaz" not in notlar["ODA_DURUMU_GORUNTULE"]


def test_cihaz_envanteri_uygunluk_izniyle_birlikte_acilir_cihaz_raporu_bagimsizdir():
    notlar = ib.izin_notlari()
    for kod in BIRLIKTE_SEKME_ACANLAR:
        assert "diğer izinlerle birlikte açar" in notlar[kod] and "Cihaz uygunluğunu görüntüleme" in notlar[kod], kod
    assert "CIHAZ_RAPORLARI_GORUNTULE" not in notlar                      # tek başına açılır, başka izne bağlı değildir


def test_gercek_menude_oda_izinleri_birlikte_gerektigini_soyler_ve_menuden_cikmayanlar_sabit_not_alir():
    notlar = ib.izin_notlari()
    assert "birlikte" in notlar["ODA_EKLE"] and "birlikte" in notlar["ODA_DUZENLE"]
    assert {"PERSONEL_TANIMLA", "IZIN_TANIMLA"} <= set(notlar) and "CIHAZ_TAKIP_KONTROL_LISTESI" not in notlar


def test_gercek_menu_degismezi_her_dugme_izni_ya_sekme_acar_ya_not_alir():
    """Menüye bir düğme eklenip izni unutulursa bu test kırılır: kural 'ya sekme açar ya not alır'."""
    notlar = ib.izin_notlari()
    sekme_acanlar = set()
    for _, ogeler in mw.MENU:
        for oge in ogeler:
            kodlar = mw.IZIN_KODLARI.get(oge.get("izin"), ())
            if len(kodlar) == 1:
                sekme_acanlar.add(kodlar[0])
    for _, ogeler in mw.MENU:
        for oge in ogeler:
            for _, izin in oge.get("aksiyon", []):
                for kod in mw.IZIN_KODLARI.get(izin, ()):
                    assert kod in sekme_acanlar or kod in notlar, f"{kod} ({izin}) sekme de açmıyor, notu da yok"


def test_gercek_notlar_matristeki_gorunen_adla_yazilir():
    matris = {"izinler": [{"izin_adi": "KULLANICI_OLUSTUR", "gorunen_ad": "Kullanıcı oluşturma (özel ad)"}]}
    assert "Kullanıcı oluşturma (özel ad)" in ib.izin_notlari(matris)["KULLANICI_PASIFLESTIR"]
    assert ib.not_getir("KULLANICI_PASIFLESTIR") and "tek başına yeni bir sekme açmaz" not in (ib.not_getir("ROL_IZIN_YONET") or "")


# ================================================================ ekran: İzin Düzenle penceresi ve matris
ROLLER = [{"rol_id": 1, "rol_adi": "PSIKOLOG", "gorunen_ad": "Psikolog"}, {"rol_id": 6, "rol_adi": "ADMIN", "gorunen_ad": "Sistem Admin"}]
IZINLER = [
    {"izin_id": 1, "izin_adi": "ROL_IZIN_YONET", "gorunen_ad": "Rol ve izin yönetimi"},
    {"izin_id": 2, "izin_adi": "ROL_ATAMA_DEGISTIRME", "gorunen_ad": "Rol atama veya değiştirme"},
    {"izin_id": 3, "izin_adi": "KULLANICI_OLUSTUR", "gorunen_ad": "Kullanıcı oluşturma"},
]
MATRIS = {"roller": ROLLER, "izinler": IZINLER, "rol_izin_map": {"1": [1], "6": [1, 2, 3]}}


def dialog(izin_id, matris=MATRIS):
    return rid.IzinDuzenleDialog("http://s", "t", izin_id, ROLLER, matris)


def test_dialog_dugme_izninde_not_kutusu_gorunur_ve_metni_dogrudur(qt_app):
    d = dialog(2)
    assert not d.lbl_bagimlilik_notu.isHidden() and d.lbl_bagimlilik_notu.text().startswith("ⓘ")
    assert "'Kullanıcı & Personel'" in d.lbl_bagimlilik_notu.text() and "Kullanıcı oluşturma" in d.lbl_bagimlilik_notu.text()
    assert d.bagimlilik_notu in d.lbl_bagimlilik_notu.text()


def test_dialog_sekme_acan_izinde_not_kutusu_gizli_ve_pencere_normal_boyda(qt_app):
    from PySide6.QtCore import QRect
    from client.diyalog_tabani import KaydirmaliDiyalog
    normal, notlu = dialog(1), dialog(2)
    assert normal.lbl_bagimlilik_notu.isHidden() and normal.bagimlilik_notu is None
    # Pencere boyutu ekran yüksekliğine göre kısılır (KaydirmaliDiyalog); karşılaştırma için yeterince uzun bir ekran varsayılır.
    with patch.object(KaydirmaliDiyalog, "_ekran_alani", lambda self: QRect(0, 0, 1920, 1400)):
        for d in (normal, notlu):
            d.show()
            QApplication.processEvents()
        assert notlu.height() == normal.height() + rid.IzinDuzenleDialog.NOT_EK_YUKSEKLIK
    normal.close(); notlu.close()


def test_dialog_bilinmeyen_izinde_cokmez_ve_not_gostermez(qt_app):
    d = dialog(999)
    assert d.secilen_izin is None and d.lbl_bagimlilik_notu.isHidden()


def test_dialog_rol_kutulari_izin_durumunu_dogru_gosterir_admin_gizli_kalir(qt_app):
    notlu, normal = dialog(2), dialog(1)
    assert set(notlu.rol_checkboxlar) == {1} and notlu.rol_checkboxlar[1].isChecked() is False     # psikolog bu izne sahip değil
    assert normal.rol_checkboxlar[1].isChecked() is True                                          # psikolog takvimi görüyor


def matris_sayfasi(qt_app, matris=MATRIS):
    s = sri.RolIzinSayfasi(token="t", api_url="http://s")
    s._ilk_yukleme_yapildi = True
    s.matris_tablosunu_doldur(matris)
    return s


def test_matriste_notlu_izinlerin_yaninda_bilgi_dugmesi_ve_ipucu_vardir(qt_app):
    s = matris_sayfasi(qt_app)
    # Bağlı izinler (Kullanıcı oluşturma + Rol atama) yan yana ve önde; bağımsız 'Rol ve izin yönetimi' sonda.
    normal, notlu = s.tablo.item(2, 0), s.tablo.item(1, 0)
    assert normal.text() == "Rol ve izin yönetimi" and normal.toolTip() == "ROL_IZIN_YONET"
    assert notlu.text() == "Rol atama veya değiştirme"                              # ad metni değişmez; işaret düğmedir
    assert notlu.toolTip().startswith("ROL_ATAMA_DEGISTIRME\n\n") and "tek başına yeni bir sekme açmaz" in notlu.toolTip()
    assert s.tablo.cellWidget(2, 0) is None and s.tablo.cellWidget(1, 0).findChild(QToolButton, "bilgiDugmesi") is not None


def test_matriste_secili_satirin_izin_kimligi_isaretten_etkilenmez(qt_app):
    s = matris_sayfasi(qt_app)
    s.tablo.selectRow(1)
    assert s.secili_izin_id() == 2


def test_matriste_aciklama_satiri_yalnizca_notlu_izin_varsa_gorunur(qt_app):
    assert not matris_sayfasi(qt_app).lbl_aciklama.isHidden()
    sadece_sekme_acan = {**MATRIS, "izinler": [IZINLER[0], IZINLER[2]]}
    assert matris_sayfasi(qt_app, sadece_sekme_acan).lbl_aciklama.isHidden()


def test_matris_yeniden_dolunca_dugmeler_cogalmaz(qt_app):
    s = matris_sayfasi(qt_app)
    s.matris_tablosunu_doldur(MATRIS)
    s.matris_tablosunu_doldur(MATRIS)
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)              # silinmeye bırakılan eski düğmeler gerçekten silinsin
    assert len(s.tablo.findChildren(QToolButton, "bilgiDugmesi")) == 1 and s.tablo.rowCount() == 3


# ================================================================ görünen adların matristen geldiğini doğrulayan testler
OZEL_MATRIS = {**MATRIS, "izinler": [
    IZINLER[0], IZINLER[1], {"izin_id": 3, "izin_adi": "KULLANICI_OLUSTUR", "gorunen_ad": "Yeni kullanıcı kaydı açma"}]}


def test_not_getir_matristeki_gorunen_adi_kullanir():
    assert "Yeni kullanıcı kaydı açma" in ib.not_getir("ROL_ATAMA_DEGISTIRME", OZEL_MATRIS)
    assert "Kullanıcı oluşturma" in ib.not_getir("ROL_ATAMA_DEGISTIRME")                    # matris verilmezse menü adı


def test_dialog_notta_matristeki_gorunen_adi_kullanir(qt_app):
    d = dialog(2, OZEL_MATRIS)
    assert "Yeni kullanıcı kaydı açma" in d.lbl_bagimlilik_notu.text()


def test_matris_sayfasi_notlarda_ayni_gorunen_adi_kullanir(qt_app):
    s = matris_sayfasi(qt_app, OZEL_MATRIS)
    assert "Yeni kullanıcı kaydı açma" in s.tablo.item(1, 0).toolTip()


# ================================================================ tıklanabilir "i" düğmesi
def test_bilgi_dugmesine_tiklaninca_aciklama_penceresi_acilir(qt_app):
    s = matris_sayfasi(qt_app)
    dugme = s.tablo.cellWidget(1, 0).findChild(QToolButton, "bilgiDugmesi")
    with patch.object(sri, "bilgi_goster") as bilgi:
        dugme.click()
    ebeveyn, baslik, izin_adi, metin = bilgi.call_args.args
    assert baslik == "İzin Hakkında" and izin_adi == "Rol atama veya değiştirme"        # ad kalın başlıkta, not metinde
    assert "tek başına yeni bir sekme açmaz" in metin


def test_bilgi_dugmesi_yuvarlak_mavi_tiklanabilir_gorunur(qt_app):
    dugme = matris_sayfasi(qt_app).tablo.cellWidget(1, 0).findChild(QToolButton, "bilgiDugmesi")
    assert dugme.text() == "i" and dugme.cursor().shape() == Qt.CursorShape.PointingHandCursor
    assert dugme.width() == dugme.height() == 24 and "border-radius: 12px" in dugme.styleSheet() and "hover" in dugme.styleSheet()
    assert "tıklayın" in dugme.toolTip()


def test_her_satirin_dugmesi_kendi_notunu_gosterir(qt_app):
    veri = {**MATRIS, "izinler": IZINLER + [{"izin_id": 4, "izin_adi": "CIHAZ_EKLE", "gorunen_ad": "Cihaz ekleme"}]}
    s = matris_sayfasi(qt_app, veri)
    with patch.object(sri, "bilgi_goster") as bilgi:
        s.tablo.cellWidget(3, 0).findChild(QToolButton).click()
        s.tablo.cellWidget(1, 0).findChild(QToolButton).click()
    ilk, ikinci = bilgi.call_args_list
    assert ilk.args[2] == "Cihaz ekleme" and "'Cihaz Envanteri'" in ilk.args[3]
    assert ikinci.args[2] == "Rol atama veya değiştirme" and "'Kullanıcı & Personel'" in ikinci.args[3]


def test_bilgi_dugmesi_satir_secimini_ve_izin_kimligini_bozmaz(qt_app):
    s = matris_sayfasi(qt_app)
    s.tablo.selectRow(1)
    assert s.secili_izin_id() == 2 and s.tablo.item(1, 0).data(Qt.ItemDataRole.UserRole) == 2


def test_notlu_satirin_sutunu_dugmeye_yer_acar(qt_app):
    s = matris_sayfasi(qt_app)
    assert s.tablo.item(1, 0).sizeHint().width() > s.tablo.fontMetrics().horizontalAdvance("Rol atama veya değiştirme")


def test_aciklama_satiri_dugmeye_gondermede_bulunur(qt_app):
    assert "düğmeye tıklayın" in matris_sayfasi(qt_app).lbl_aciklama.text()


# ================================================================ ön koşul mantığı (sahte menü)
def test_onkosullar_dugme_izinleri_icin_sayfanin_iznini_verir_sekme_acanlar_ve_birlikte_gerekenler_icin_vermez():
    t = ib.onkosullar(MENU, KODLAR)
    assert t["K_PASIF"] == [("Kullanıcılar", ("K_OLUSTUR",))]
    assert "K_OLUSTUR" not in t and "RAPOR" not in t
    assert "ODA_EKLE" not in t and "ODA_DUZENLE" not in t                       # birlikte gerekenler: karşılıklı kilitlenmesin


def test_ayni_izin_iki_sayfanin_dugmesiyse_secenek_olarak_ikisi_de_listelenir_biri_yeter():
    t = ib.onkosullar(MENU, KODLAR)
    assert t["AKTAR"] == [("Raporlar", ("RAPOR",)), ("Arşiv", ("ARSIV",))]
    assert ib.eksik_onkosullar("AKTAR", {"ARSIV"}, t) == []                      # seçeneklerden biri yeterli
    assert ib.eksik_onkosullar("AKTAR", {"BASKA"}, t) == t["AKTAR"]


def test_eksik_onkosullar_sagliyorsa_ya_da_onkosul_yoksa_bos_doner():
    t = ib.onkosullar(MENU, KODLAR)
    assert ib.eksik_onkosullar("K_PASIF", {"K_OLUSTUR", "X"}, t) == []
    assert ib.eksik_onkosullar("K_PASIF", set(), t) == t["K_PASIF"]
    assert ib.eksik_onkosullar("YOK_BOYLE_IZIN", set(), t) == [] and ib.eksik_onkosullar("K_OLUSTUR", set(), t) == []


def test_sabit_onkosul_personel_tanimla_kullanici_olusturmaya_baglidir():
    t = ib.onkosullari_getir()
    assert t["PERSONEL_TANIMLA"] == [("Kullanıcı & Personel", ("KULLANICI_OLUSTUR",))]


def test_onkosul_metni_tek_secenek_birden_cok_kod_ve_alternatifler():
    etiket = {"A": "Birinci", "B": "İkinci"}
    assert ib.onkosul_metni([("S", ("A",))], etiket) == "'Birinci'"
    assert ib.onkosul_metni([("S", ("A", "B"))], etiket) == "'Birinci' ve 'İkinci'"
    assert ib.onkosul_metni([("S", ("A",)), ("T", ("B",))], etiket) == "'Birinci' ya da 'İkinci'"
    assert ib.onkosul_metni([("S", ("X",))]) == "'X'"


def test_gercek_menude_onkosulu_olan_her_izin_notu_da_vardir():
    t, notlar = ib.onkosullari_getir(), ib.izin_notlari()
    assert set(t) <= set(notlar) and {"ROL_ATAMA_DEGISTIRME", "CIHAZ_EKLE", "RANDEVU_DUZENLE"} <= set(t)


# ================================================================ İzin Düzenle: ön koşulu olmayan role izin verilirken uyarı
ROLLER3 = [
    {"rol_id": 1, "rol_adi": "PSIKOLOG", "gorunen_ad": "Psikolog"},
    {"rol_id": 2, "rol_adi": "MEMUR", "gorunen_ad": "Memur"},
    {"rol_id": 6, "rol_adi": "ADMIN", "gorunen_ad": "Sistem Admin"},
]
# Memur "Kullanıcı oluşturma"ya sahip; Psikolog değil. Rol atama (id 2) kimsede yok.
MATRIS3 = {"roller": ROLLER3, "izinler": IZINLER, "rol_izin_map": {"1": [1], "2": [1, 3], "6": [1, 2, 3]}}


def dialog3(izin_id, matris=MATRIS3):
    return rid.IzinDuzenleDialog("http://s", "t", izin_id, ROLLER3, matris)


def isaretle(d, *rol_idleri):
    for rol_id, kutu in d.rol_checkboxlar.items():
        kutu.setChecked(rol_id in rol_idleri)


def test_onkosulu_olmayan_role_bagli_izin_verilmek_istenirse_tamamlama_plani_olusur(qt_app):
    d = dialog3(2)
    isaretle(d, 1)                                                                # Psikolog: Kullanıcı oluşturma yok
    plan = d.tamamlama_plani()
    assert plan == {1: ("Psikolog", ["KULLANICI_OLUSTUR"])}
    metni = d.tamamlama_metni(plan)
    assert "'Rol atama veya değiştirme' izninin çalışması için" in metni and "•  Psikolog: 'Kullanıcı oluşturma'" in metni
    assert "Memur" not in metni and "verilsin mi" in metni


def test_onkosulu_olan_role_verilirken_plan_bos_kalir(qt_app):
    d = dialog3(2)
    isaretle(d, 2)                                                                # Memur: Kullanıcı oluşturma var
    assert d.tamamlama_plani() == {}


def test_birden_cok_role_verilirken_yalnizca_eksigi_olanlar_planlanir(qt_app):
    d = dialog3(2)
    isaretle(d, 1, 2)
    assert list(d.tamamlama_plani()) == [1]


def test_zaten_verilmis_olan_izne_dokunulmaz_eski_tutarsizlik_plani_olusturmaz(qt_app):
    matris = {**MATRIS3, "rol_izin_map": {"1": [1, 2], "2": [1, 3], "6": [1, 2, 3]}}      # Psikolog'da rol atama zaten var
    d = dialog3(2, matris)
    assert d.rol_checkboxlar[1].isChecked()
    assert d.tamamlama_plani() == {}


def test_tek_basina_calisan_izinler_hicbir_sey_eklemez(qt_app):
    d = dialog3(1)                                                                # sekme açan izin: yetki şişmesi olmaz
    isaretle(d, 1, 2)
    assert d.tamamlama_plani() == {}


def test_tamamlanacak_izin_sistemde_tanimsizsa_eklenmez(qt_app):
    matris = {**MATRIS3, "izinler": [IZINLER[0], IZINLER[1]]}                      # KULLANICI_OLUSTUR listede yok
    d = dialog3(2, matris)
    isaretle(d, 1)
    assert d.tamamlama_plani() == {}


def test_bilinmeyen_izinde_plan_bos(qt_app):
    assert dialog3(999).tamamlama_plani() == {}


def test_tamamlama_metninde_gorunen_ad_matristeki_adla_yazilir(qt_app):
    ozel = {**MATRIS3, "izinler": [IZINLER[0], IZINLER[1], {"izin_id": 3, "izin_adi": "KULLANICI_OLUSTUR", "gorunen_ad": "Yeni kullanıcı kaydı açma"}]}
    d = dialog3(2, ozel)
    isaretle(d, 1)
    assert "'Yeni kullanıcı kaydı açma'" in d.tamamlama_metni(d.tamamlama_plani())


def _yanit(durum=200):
    return MagicMock(status_code=durum)


def test_kaydet_eksik_izin_varsa_sorar_hayir_denirse_hicbir_sey_gitmez(qt_app):
    d = dialog3(2)
    isaretle(d, 1)
    with patch.object(rid, "onay_sor", return_value=False) as soru, patch.object(rid, "oturum_kontrollu_istek") as put:
        d.kaydet()
    assert soru.call_args.args[1] == "Bağlı izinler de verilsin mi?" and "Kullanıcı oluşturma" in soru.call_args.args[2]
    assert not put.called and d.result() == 0


def test_kaydet_onaylanirsa_once_eksik_izin_sonra_asil_izin_gonderilir(qt_app):
    d = dialog3(2)
    isaretle(d, 1)
    with patch.object(rid, "onay_sor", return_value=True), patch.object(QMessageBox, "information"), \
            patch.object(rid, "oturum_kontrollu_istek", return_value=_yanit()) as put:
        d.kaydet()
    assert put.call_count == 2
    ilk, ikinci = put.call_args_list
    assert ilk.args[1].endswith("/api/izinler/3")                                  # Kullanıcı oluşturma: mevcut Memur + Psikolog + Admin
    assert sorted(ilk.kwargs["json"]["verilen_rol_idleri"]) == [1, 2, 6]
    assert ikinci.args[1].endswith("/api/izinler/2") and sorted(ikinci.kwargs["json"]["verilen_rol_idleri"]) == [1, 6]


def test_kaydet_eksik_izin_eklenemezse_asil_izin_kaydedilmez(qt_app):
    d = dialog3(2)
    isaretle(d, 1)
    with patch.object(rid, "onay_sor", return_value=True), patch.object(QMessageBox, "warning") as uyari, \
            patch.object(rid, "oturum_kontrollu_istek", return_value=_yanit(500)) as put:
        d.kaydet()
    assert put.call_count == 1 and uyari.call_args.args[1] == "Bağlı İzin Değiştirilemedi" and d.result() == 0


def test_kaydet_eksik_yoksa_soru_cikmaz_normal_kaydeder(qt_app):
    d = dialog3(2)
    isaretle(d, 2)
    with patch.object(rid, "onay_sor") as soru, patch.object(QMessageBox, "information"), \
            patch.object(rid, "oturum_kontrollu_istek", return_value=_yanit()) as put:
        d.kaydet()
    assert not soru.called and put.call_count == 1
    assert sorted(put.call_args.kwargs["json"]["verilen_rol_idleri"]) == [2, 6]    # Memur + korunan Admin


def test_izin_kaldirmak_ya_da_degistirmeden_kaydetmek_plan_olusturmaz(qt_app):
    d = dialog3(2)
    isaretle(d)                                                                    # hiçbir role verilmiyor
    assert d.tamamlama_plani() == {}


# ================================================================ ön koşul izni kaldırılırken uyarı
MATRIS_KALDIRMA = {**MATRIS3, "rol_izin_map": {"1": [1], "2": [1, 2, 3], "6": [1, 2, 3]}}    # Memur: Rol atama + Kullanıcı oluşturma


def test_onkosul_izni_kaldirilirsa_etkilenen_izinler_listelenir(qt_app):
    d = dialog3(3, MATRIS_KALDIRMA)                                                # Kullanıcı oluşturma
    isaretle(d)                                                                    # Memur'dan kaldırılıyor
    mesaj = d.kaldirma_etkisi()
    assert "•  Memur" in mesaj and "'Rol atama veya değiştirme'" in mesaj and "kullanılamaz" in mesaj


def test_etkilenen_izin_yoksa_ya_da_degisiklik_yoksa_kaldirma_uyarisi_cikmaz(qt_app):
    assert dialog3(3, MATRIS3).kaldirma_etkisi() is None                           # değişiklik yok
    d = dialog3(3, MATRIS3)
    isaretle(d)                                                                    # Memur'da bağlı izin yok
    assert d.kaldirma_etkisi() is None


def test_kaldirma_uyarisinda_vazgecilirse_sunucuya_hicbir_sey_gitmez(qt_app):
    d = dialog3(3, MATRIS_KALDIRMA)
    isaretle(d)
    with patch.object(d, "kaldirma_karari", return_value=None) as karar, patch.object(rid, "oturum_kontrollu_istek") as put:
        d.kaydet()
    assert karar.call_count == 1 and "birlikte kaldırılır" in karar.call_args.args[0] and not put.called and d.result() == 0


def test_kaldirmada_birlikte_secilirse_once_bagli_izin_sonra_asil_izin_kaldirilir(qt_app):
    d = dialog3(3, MATRIS_KALDIRMA)
    isaretle(d)
    with patch.object(d, "kaldirma_karari", return_value="birlikte"), patch.object(QMessageBox, "information"), \
            patch.object(rid, "oturum_kontrollu_istek", return_value=_yanit()) as put:
        d.kaydet()
    assert put.call_count == 2
    ilk, ikinci = put.call_args_list
    assert ilk.args[1].endswith("/api/izinler/2") and sorted(ilk.kwargs["json"]["verilen_rol_idleri"]) == [6]      # Rol atama Memur'dan da çıktı
    assert ikinci.args[1].endswith("/api/izinler/3") and sorted(ikinci.kwargs["json"]["verilen_rol_idleri"]) == [6]


def test_kaldirmada_bagli_izin_cikarilamazsa_asil_izin_kaldirilmaz(qt_app):
    d = dialog3(3, MATRIS_KALDIRMA)
    isaretle(d)
    with patch.object(d, "kaldirma_karari", return_value="birlikte"), patch.object(QMessageBox, "warning") as uyari, \
            patch.object(rid, "oturum_kontrollu_istek", return_value=_yanit(500)) as put:
        d.kaydet()
    assert put.call_count == 1 and uyari.call_args.args[1] == "Bağlı İzin Değiştirilemedi" and d.result() == 0


def test_kaldirma_karari_penceresinde_varsayilan_vazgectir_ve_yalniz_iki_secenek_vardir(qt_app):
    d = dialog3(3, MATRIS_KALDIRMA)
    gorulen = {}

    def sahte_exec(kutu):
        gorulen["varsayilan"] = kutu.btn_onay.text() if kutu.btn_onay.isDefault() else kutu.btn_vazgec.text()
        gorulen["dugmeler"] = sorted([kutu.btn_onay.text(), kutu.btn_vazgec.text()])
        return 0                                                                    # hiçbir düğmeye basılmadı: vazgeçildi
    with patch.object(rid.onay_kutusu.OnayKutusu, "exec", sahte_exec):
        assert d.kaldirma_karari("metin") is None
    assert gorulen["varsayilan"] == "Vazgeç"
    assert gorulen["dugmeler"] == sorted(["Bağlı izinlerle birlikte kaldır", "Vazgeç"])      # yarım bırakan "yalnız bunu kaldır" seçeneği yok


# ================================================================ Enter tuşu Kaydet'e basar (İptal'e değil)
def test_diyaloglarda_varsayilan_dugme_kaydettir(qt_app):
    pencereler = [
        rid.RolOlusturDialog("http://s", "t"),
        rid.RolDuzenleDialog("http://s", "t", ROLLER3, MATRIS3["rol_izin_map"]),
        dialog3(1),
    ]
    from PySide6.QtWidgets import QPushButton
    for pencere in pencereler:
        varsayilan = [b for b in pencere.findChildren(QPushButton) if b.isDefault()]
        assert [b.text() for b in varsayilan] in (["Kaydet"], ["Değişiklikleri Kaydet"])
        iptal = next(b for b in pencere.findChildren(QPushButton) if b.text() == "İptal")
        assert not iptal.autoDefault()
