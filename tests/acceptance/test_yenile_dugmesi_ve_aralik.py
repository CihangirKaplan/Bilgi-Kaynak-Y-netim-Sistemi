"""Yenile düğmesi (üst çubuk, her sayfada) ve 30 saniyelik otomatik yenileme.

Canlı doğrulama (30.11.2026): başka kullanıcının yaptığı değişiklik (duyuru, görev, arıza) diğerlerinin ekranına en geç 60 sn sonra
yansıyordu ve bazı sayfalarda "Yenile" düğmesi yoktu. Ağ taklit edilir; gerçek ana pencere açılır.
"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import re
from types import SimpleNamespace
from unittest.mock import MagicMock

import client.main_window as mw
from client.dashboard_ekrani import DashboardEkrani
from test_sayfa_basligi_ust_cubukta import pencere_ac, qt_app, sayfaya_git, yetki_tablosunu_koru  # noqa: F401


def test_yenileme_araliklari_30_saniye(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    assert DashboardEkrani.YENILEME_ARALIGI_MS == 30_000
    assert mw.AnaPencere.BILDIRIM_YENILEME_ARALIGI_MS == 30_000
    assert ana._bildirim_timer.interval() == 30_000                          # zil gerçekten bu aralıkla çalışır
    assert DashboardEkrani.AG_HATASI_YENILEME_ARALIGI_MS < DashboardEkrani.YENILEME_ARALIGI_MS    # bağlantı yokken daha sık dener


def test_ust_cubukta_yenile_dugmesi_var_ve_f5_ile_ayni_isi_yapar(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    assert ana.btn_yenile.toolTip() == "Sayfayı yenile (F5)"
    assert not ana.btn_yenile.icon().isNull()
    assert ana.act_yenile.isVisible()
    ana.kisayol_yenile = MagicMock(return_value=True)
    ana.btn_yenile.click()
    ana.kisayol_yenile.assert_called_once()


def test_yenile_dugmesi_acik_sayfayi_zorla_yeniler(pencere_ac):
    """Ana panelin kendi Yenile düğmesi yoktur: üstteki düğme açık sayfayı (2 sn sınırına takılmadan) yeniler."""
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    assert ana._aktif_sayfa()[0] == "Ana Kontrol Paneli" and ana.act_yenile.isVisible()
    cagri = []
    ana.istatistik_paneli = SimpleNamespace(yenile=lambda: cagri.append(1))
    ana._sayfayi_yenile("Ana Kontrol Paneli", zorla=True)                       # sınır başlar
    onceki = len(cagri)
    ana.btn_yenile.click()                                                      # sınır yok sayılır
    assert len(cagri) == onceki + 1


def test_f5_kendi_yenile_dugmesi_olan_sayfayi_da_yeniler(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    sayfaya_git(ana, "Randevu Yönetimi")
    cagri = []
    ana.randevu_ana_ekrani.verileri_cek = lambda *a: cagri.append(1)
    ana._sayfayi_yenile("Randevu Yönetimi")
    onceki = len(cagri)
    assert ana.kisayol_yenile() is True
    assert len(cagri) == onceki + 1


def test_yenile_dugmesi_zili_de_yeniler(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    assert ana.act_yenile.isVisible()
    ana._bildirimleri_yenile = MagicMock()
    ana.btn_yenile.click()
    ana._bildirimleri_yenile.assert_called_once()


def test_kayitsiz_sayfalar_yalniz_elle_yenilemede_yenilenir(pencere_ac):
    """Ana panel, Faaliyet Kayıtları, Danışma Masası, Rol & İzin gibi sayfalar sayfa açılışında yeniden yüklenmez (kendi düzenleri var),
    ama Yenile düğmesi/F5 ile hemen yenilenir."""
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    cagrilar = []
    ana.faaliyet_tablosunu_guncelle = lambda *a: cagrilar.append("faaliyet")
    ana.istatistik_paneli = SimpleNamespace(yenile=lambda: cagrilar.append("panel"))
    ana.danisma_ekrani = SimpleNamespace(yenile=lambda: cagrilar.append("danisma"))
    ana.rol_izin_sayfasi = SimpleNamespace(verileri_yukle=lambda: cagrilar.append("rol"))
    for ad in ("Faaliyet Kayıtları", "Ana Kontrol Paneli", "Danışma Masası", "Rol & İzin Yönetimi"):
        ana._sayfayi_yenile(ad)                                               # otomatik: yok sayılır
    assert cagrilar == []
    for ad in ("Faaliyet Kayıtları", "Ana Kontrol Paneli", "Danışma Masası", "Rol & İzin Yönetimi"):
        ana._sayfayi_yenile(ad, zorla=True)
    assert cagrilar == ["faaliyet", "panel", "danisma", "rol"]


def test_yenileme_hatasi_yenile_dugmesini_bozmaz(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    sayfaya_git(ana, "Randevu Yönetimi")

    def hata(*a):
        raise RuntimeError("sunucu yok")
    ana.randevu_ana_ekrani.verileri_cek = hata
    ana._bildirimleri_yenile = MagicMock(side_effect=RuntimeError("zil hatası"))
    assert ana.kisayol_yenile() is True                                        # hata yutulur, arayüz çökmez


def test_menudeki_her_sayfanin_yenileme_kaydi_var():
    """Yeni bir sayfa eklenirse unutulmasın: her menü sayfası otomatik ya da elle yenileme kaydında olmalı."""
    sayfalar = [oge["ad"] for _, ogeler in mw.MENU for oge in ogeler]
    kayitsiz = [ad for ad in sayfalar if ad not in mw.AnaPencere.SAYFA_YENILEME and ad not in mw.AnaPencere.SAYFA_ELLE_YENILEME]
    assert kayitsiz == []


def test_elle_yenileme_kayitlari_gercek_metotlara_isaret_eder():
    """Kayıttaki ekran özniteliği ve metot adı kaynak kodda gerçekten var (yazım hatası sessizce hiçbir şey yapmazdı)."""
    kaynak = {}
    for dosya in ("main_window", "danisma_masasi_ekrani", "danisma_masasi_yonetimi", "danisma_masasi_raporlari", "audit_kayitlari_ekrani",
                  "sayfalar_rol_izin", "dashboard_ekrani"):
        with open(f"client/{dosya}.py", encoding="utf-8") as f:
            kaynak[dosya] = f.read()
    tum = "\n".join(kaynak.values())
    for ad, (ekran, yontem) in mw.AnaPencere.SAYFA_ELLE_YENILEME.items():
        assert re.search(rf"def {yontem}\(", tum), (ad, yontem)
        if ekran is not None:
            assert re.search(rf"self\.{ekran}\s*=", kaynak["main_window"]), (ad, ekran)


# ------------------------------------------------------------------ aynı sayfada iki Yenile düğmesi olmasın
def _sayfa(*dugme_metinleri):
    from PySide6.QtWidgets import QPushButton, QVBoxLayout, QWidget
    sayfa = QWidget()
    lay = QVBoxLayout(sayfa)
    for metin in dugme_metinleri:
        lay.addWidget(QPushButton(metin))
    sayfa.show()
    return sayfa


def test_sayfanin_kendi_yenile_dugmesi_varsa_ust_dugme_gizlenir(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    for metin in ("⟳  Yenile", "Yenile", "Listeyi yenile", "YENİLE"):
        sayfa = _sayfa("＋  Yeni", metin)
        ana._aktif_sayfa = lambda s=sayfa: ("Deneme", s)
        ana._ust_yenile_dugmesini_guncelle()
        assert not ana.act_yenile.isVisible(), metin


def test_sayfanin_kendi_yenile_dugmesi_yoksa_ust_dugme_gorunur(pencere_ac):
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    ana.act_yenile.setVisible(False)
    sayfa = _sayfa("＋  Yeni Kayıt", "Dışa Aktar")
    ana._aktif_sayfa = lambda: ("Deneme", sayfa)
    ana._ust_yenile_dugmesini_guncelle()
    assert ana.act_yenile.isVisible()


def test_gizli_yenile_dugmesi_sayilmaz(pencere_ac):
    from PySide6.QtWidgets import QPushButton
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    sayfa = _sayfa("＋  Yeni")
    gizli = QPushButton("Yenile", sayfa)
    gizli.hide()
    ana._aktif_sayfa = lambda: ("Deneme", sayfa)
    ana._ust_yenile_dugmesini_guncelle()
    assert ana.act_yenile.isVisible()                                      # sayfada görünen Yenile yok: üstteki kalır


def test_sayfa_degisince_ust_dugme_duruma_gore_gorunur_ya_da_gizlenir(pencere_ac):
    """Gerçek sayfalar: kendi Yenile düğmesi olan sayfada üstteki gizli, olmayanda görünür (hiçbir sayfada iki düğme yok)."""
    from PySide6.QtWidgets import QPushButton
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    gorunen = {}
    for ad in ("Randevu Yönetimi", "Danışanlar", "Oda Kullanımı", "Ana Kontrol Paneli"):
        try:
            sayfaya_git(ana, ad)
        except Exception:
            continue
        sayfa = ana.stack.currentWidget()
        kendi = sum(1 for d in sayfa.findChildren(QPushButton) if "yenile" in d.text().casefold() and d.isVisibleTo(sayfa))
        ust = ana.act_yenile.isVisible()
        gorunen[ad] = (kendi, ust)
        assert (kendi == 0) == ust, (ad, kendi, ust)
    assert gorunen, "hiçbir sayfa açılamadı"


# ------------------------------------------------------------------ F5 her sayfada
def test_f5_tusu_ana_panelde_de_calisir(pencere_ac):
    """Eskiden F5 ana panelde (ve yenileme kaydı olmayan sayfalarda) hiçbir şey yapmıyordu. Kısayolun kendisi tetiklenir
    (çevrimdışı/ekransız ortamda gerçek tuş basışı pencere etkin olmadığından iletilmez)."""
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    cagri = []
    ana.istatistik_paneli = SimpleNamespace(yenile=lambda: cagri.append(1))
    ana._bildirimleri_yenile = MagicMock()
    f5 = [k for k in ana._kisayollar if k.key().toString() == "F5"]
    assert len(f5) == 1
    f5[0].activated.emit()
    assert cagri == [1] and ana._bildirimleri_yenile.called


def test_f5_menudeki_her_sayfada_true_doner_ve_kayitli_metodu_cagirir(pencere_ac):
    """Her menü sayfası için: sayfa açıkken F5 (kisayol_yenile) o sayfanın kayıtlı yenileme metodunu çağırır."""
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    cagri = []

    def ad_ile(ad):
        return lambda *a, **k: cagri.append(ad)

    for ad, (ekran, yontem) in {**mw.AnaPencere.SAYFA_YENILEME, **mw.AnaPencere.SAYFA_ELLE_YENILEME}.items():
        hedef = ana if ekran is None else SimpleNamespace()
        setattr(hedef, yontem, ad_ile(ad))
        if ekran is not None:
            setattr(ana, ekran, hedef)
        ana._aktif_sayfa = lambda ad=ad: (ad, None)
        ana._bildirimleri_yenile = MagicMock()
        cagri.clear()
        assert ana.kisayol_yenile() is True, ad
        assert cagri == [ad], (ad, cagri)


def test_sayfanin_kendi_yenile_dugmesine_f5_ipucu_eklenir_var_olan_ipucuna_dokunulmaz(pencere_ac):
    from PySide6.QtWidgets import QPushButton
    ana = pencere_ac(["TAKVIM_GORUNTULE"])
    sayfa = _sayfa("⟳  Yenile", "Yenile")
    dugmeler = sayfa.findChildren(QPushButton)
    dugmeler[1].setToolTip("Listeyi sunucudan yeniden getirir")
    ana._aktif_sayfa = lambda: ("Deneme", sayfa)
    ana._ust_yenile_dugmesini_guncelle()
    assert dugmeler[0].toolTip() == "Sayfayı yenile (F5)"
    assert dugmeler[1].toolTip() == "Listeyi sunucudan yeniden getirir"
