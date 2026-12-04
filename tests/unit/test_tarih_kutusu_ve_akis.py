"""Tarih kutuları her yerde aynı (beyaz, mavi çerçeve, takvim ikonu); filtre satırı sığmayınca alt satıra iner; açıklama yazısı satırın üstünde."""
import os
import re
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QDate, Qt
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QComboBox, QDateEdit, QDateTimeEdit, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

import client.main_window as mw
import client.yonetim_raporlari_panel as yp
from client import tarih_kutusu_stili
from client.akis_duzeni import AkisDuzeni
from client.donem_ipucu import IPUCU_METNI, ipucunu_satirin_ustune_koy
from client.sayfa_tema import ACILIR_OK_STILI, TARIH_KUTUSU_STILI, liste_sayfasi_stili

KOK = Path(__file__).resolve().parents[2]


# ------------------------------------------------------------------ tarih kutusu stili
def test_takvim_ikonlari_var_gecerli_ve_ok_yerine_takvim_kullanilir():
    for ad in ("tkys_takvim.svg", "tkys_takvim_pasif.svg"):
        yol = KOK / "client" / "assets" / ad
        assert yol.exists() and QSvgRenderer(str(yol)).isValid(), ad
    yollar = re.findall(r'url\("([^"]+)"\)', ACILIR_OK_STILI)
    assert len(yollar) == 4 and all("\\" not in y and Path(y).exists() for y in yollar)
    assert sum("takvim" in y for y in yollar) == 2                           # tarih kutularının oku takvim ikonu
    assert "QDateTimeEdit[calendarPopup=\"true\"]::down-arrow" in ACILIR_OK_STILI


def test_stil_beyaz_zemin_mavi_cerceve_pasifte_gri():
    assert "background: white" in TARIH_KUTUSU_STILI and "#93B4F5" in TARIH_KUTUSU_STILI
    assert re.search(r"QDateTimeEdit:disabled \{[^}]*#F1F5F9", TARIH_KUTUSU_STILI)


def test_gosterilen_her_tarih_kutusuna_ortak_stil_verilir_kendi_stili_olana_dokunulmaz(tkys_qapplication):
    tarih_kutusu_stili.uygulamaya_kur()
    kap = QWidget()
    kap.setStyleSheet("QDateEdit { background: #EAF0FA; border: 1px solid red; }")        # sayfanın eski gri kuralı: widget stili bunu geçer
    yerlesim = QVBoxLayout(kap)
    d1, d2, d3 = QDateEdit(QDate(2026, 12, 1)), QDateTimeEdit(), QDateEdit()
    d3.setStyleSheet("QDateEdit { background: black; }")
    for d in (d1, d2, d3):
        d.setCalendarPopup(True)
        yerlesim.addWidget(d)
    kap.show()
    QApplication.processEvents()
    assert d1.styleSheet() == TARIH_KUTUSU_STILI and d2.styleSheet() == TARIH_KUTUSU_STILI
    assert d3.styleSheet() == "QDateEdit { background: black; }"                         # kendi stiline dokunulmaz
    kap.close()


def test_stil_sayfanin_eski_kuralini_gecer_arka_plan_beyaz(tkys_qapplication):
    tarih_kutusu_stili.uygulamaya_kur()
    kap = QWidget()
    kap.setStyleSheet("QDateEdit { background: #EAF0FA; }")
    d = QDateEdit(QDate(2026, 12, 1), kap)
    d.setCalendarPopup(True)
    kap.show()
    QApplication.processEvents()
    assert d.palette().color(d.backgroundRole()).name() in ("#ffffff", "#eaf0fa") and d.styleSheet() == TARIH_KUTUSU_STILI
    kap.close()


# ------------------------------------------------------------------ akış düzeni
def _akis(genislik, gizli=(), sayi=6, oge_genisligi=120):
    kap = QWidget()
    akis = AkisDuzeni(kap, yatay_bosluk=10, dikey_bosluk=8)
    ogeler = []
    for i in range(sayi):
        d = QPushButton(f"öğe {i}")
        d.setFixedSize(oge_genisligi, 30 + (10 if i == 1 else 0))
        akis.addWidget(d)
        ogeler.append(d)
    for i in gizli:
        ogeler[i].hide()
    kap.resize(genislik, akis.heightForWidth(genislik))
    kap.show()
    QApplication.processEvents()
    return kap, akis, ogeler


def test_genis_alanda_tek_satir_dar_alanda_sigmayanlar_alt_satira_iner(tkys_qapplication):
    kap, akis, ogeler = _akis(1000)
    assert len({o.y() + o.height() // 2 for o in ogeler}) == 1                    # hepsi aynı satırda (dikey ortalı)
    kap.close()
    kap, akis, ogeler = _akis(400)                                                # 120+10 genişlikle satıra 3 öğe sığar
    satirlar = sorted({o.geometry().top() for o in ogeler if o.height() == 30})
    assert len(satirlar) == 2 and ogeler[0].geometry().top() < ogeler[3].geometry().top()
    assert all(o.geometry().right() <= 400 for o in ogeler)
    kap.close()


def test_gizli_ogeler_yer_kaplamaz_ve_gorununce_yer_acilir(tkys_qapplication):
    kap, akis, ogeler = _akis(400, gizli=(1, 2))
    assert ogeler[3].geometry().top() == ogeler[0].geometry().top()               # 0, 3, 4 aynı satırda
    ogeler[1].show(); ogeler[2].show()
    akis.invalidate()
    kap.resize(400, akis.heightForWidth(400))
    QApplication.processEvents()
    assert ogeler[3].geometry().top() > ogeler[0].geometry().top()                # artık alta indi
    kap.close()


def test_yukseklik_genislige_gore_artar_ve_satirdaki_ogeler_dikey_ortalanir(tkys_qapplication):
    kap, akis, ogeler = _akis(1000)
    assert akis.heightForWidth(1000) < akis.heightForWidth(400) < akis.heightForWidth(200)
    # 1. öğe 10 px daha yüksek: diğerleri onun yüksekliğine göre ortalanır
    assert ogeler[0].geometry().center().y() == ogeler[1].geometry().center().y()
    kap.close()


# ------------------------------------------------------------------ Yönetim Raporları filtre kartı
def _filtre_karti(genislik, aralik):
    sinif = yp.YonetimRaporlariEkrani
    sahte = type("S", (QWidget,), {"donem_bilgisi_goster": lambda self: None, "tarih_alanlarini_guncelle": lambda self, m: None,
                                    "_donem_degisti": lambda self, m: None, "_tur_degisti": lambda self, m: None,
                                    "raporu_yukle": lambda self: None, "pdf_kaydet": lambda self: None})()
    kap = QWidget()
    kap.setStyleSheet(liste_sayfasi_stili())                                      # sayfanın gerçek stili ("hayalet" düğmeleri dahil)
    yerlesim = QVBoxLayout(kap)
    sinif.filtreleri_olustur(sahte, yerlesim)
    if aralik:
        sahte.donem.setCurrentText("Tarih Aralığı")
        sahte.tarih_alani.setVisible(True)
    kap.resize(genislik, 10)
    kap.show()
    QApplication.processEvents()
    kap.resize(genislik, kap.sizeHint().height())
    QApplication.processEvents()
    return kap, sahte


def _y(widget, ata):
    return widget.mapTo(ata, widget.rect().center()).y()


def test_yonetim_raporlari_hazir_donemde_tek_satir_tarih_kutulari_gizli(tkys_qapplication):
    kap, s = _filtre_karti(1150, aralik=False)
    assert not s.tarih_alani.isVisible()
    assert abs(_y(s.donem, kap) - _y(s.rapor_turu, kap)) < 4                      # Dönem ve Rapor aynı satırda
    kap.close()


def _gerekli_genislik():
    """Her şeyin tek satıra sığması için gereken kart genişliği. Gerçek öğe boyutlarından hesaplanır, bu yüzden yazı tipinden bağımsızdır
    (CI makinesindeki yazı tipi geliştirici makinesindekinden geniş olabilir)."""
    kap, s = _filtre_karti(3000, aralik=True)
    sol = s.rapor_turu.parentWidget().geometry().right() - s.donem_etiketi.parentWidget().geometry().left()
    dugmeler = s.donem_bilgi_btn.width() + s.yenile_btn.width() + 8 + 8                 # iki düğme + aralarındaki ve sol grupla boşluk
    dis = kap.layout().contentsMargins()                                                 # sınama kabının kenar boşlukları
    kenar = dis.left() + dis.right() + 32                                                # + kartın iç kenar boşlukları (16 + 16)
    kap.close()
    return sol + dugmeler + kenar


def test_tarih_kutusu_kompakt_eskisi_170_px_idi(tkys_qapplication):
    kap, s = _filtre_karti(1400, aralik=True)
    assert s.baslangic.sizeHint().width() <= 150 and s.bitis.sizeHint().width() <= 150
    kap.close()


def test_yonetim_raporlari_yeterli_genislikte_hepsi_tek_satirda_tarih_kutulari_dönemin_yaninda(tkys_qapplication):
    """Kart, öğelerin gerektirdiği genişliğe sahipse Dönem, tarih kutuları, Rapor ve düğmeler yan yana durur; alta ayrı satır açılmaz."""
    gerekli = _gerekli_genislik()
    kap, s = _filtre_karti(gerekli + 12, aralik=True)
    assert s.tarih_alani.isVisible()
    for w in (s.baslangic, s.bitis, s.rapor_turu):
        assert abs(_y(w, kap) - _y(s.donem, kap)) < 4, w                         # hepsi Dönem ile aynı satırda
    assert abs(_y(s.donem_bilgi_btn, kap) - _y(s.donem, kap)) < 14 and abs(_y(s.yenile_btn, kap) - _y(s.donem, kap)) < 14
    assert s.rapor_turu.geometry().right() <= kap.width()
    kap.close()


def test_yonetim_raporlari_sigmayinca_alta_iner_once_rapor_sonra_tarih_grubu(tkys_qapplication):
    gerekli = _gerekli_genislik()
    kap, s = _filtre_karti(gerekli - 60, aralik=True)                              # biraz dar: sığmayan Rapor alta iner
    assert abs(_y(s.baslangic, kap) - _y(s.donem, kap)) < 4                        # tarih kutuları hâlâ Dönem'in yanında
    assert _y(s.rapor_turu, kap) > _y(s.donem, kap) + 10
    kap.close()
    dar, s2 = _filtre_karti(int(gerekli * 0.6), aralik=True)                       # çok dar: tarih grubu da alta iner
    assert _y(s2.rapor_turu, dar) > _y(s2.baslangic, dar) >= _y(s2.donem, dar) and dar.height() > kap.height() - 5
    dar.close()


def test_yazi_satirin_ustunde_hazir_donemde_gorunur_aralikta_kalkar(tkys_qapplication):
    kap, s = _filtre_karti(1150, aralik=False)
    etiket = kap.findChild(QLabel, "donemIpucu")
    assert etiket is not None and etiket.text() == IPUCU_METNI
    assert _y(etiket, kap) < _y(s.donem, kap)                                      # yazı satırın üstünde (ortada değil)
    s.donem.setCurrentText("Tarih Aralığı")
    assert not etiket.isVisible()                                                  # Tarih Aralığı seçilince yazı kalkar, yer açılır
    kap.close()


def test_ipucunu_satirin_ustune_koy_satirdan_once_yerlesir(tkys_qapplication):
    kap = QWidget()
    ana = QVBoxLayout(kap)
    ana.addWidget(QLabel("başlık"))
    satir = QHBoxLayout()
    kutu = QComboBox()
    kutu.addItems(["Bu Ay", "Tarih Aralığı"])
    satir.addWidget(kutu)
    ana.addLayout(satir)
    etiket = ipucunu_satirin_ustune_koy(ana, satir, kutu)
    assert ana.indexOf(etiket) == ana.indexOf(satir) - 1 and etiket.text() == IPUCU_METNI


def test_tarih_araligi_olan_her_ekran_aciklamayi_satirin_ustune_koyar_ortada_degil():
    ekranlar = ["cihaz_raporlari_ekrani", "randevu_raporlari_ekrani", "puan_raporu_ekrani", "rapor_sayfasi_taban", "danisma_masasi_raporlari",
                "audit_kayitlari_ekrani", "oda_etkinlikleri_ekrani"]
    for ad in ekranlar:
        kaynak = (KOK / "client" / f"{ad}.py").read_text(encoding="utf-8")
        assert "ipucunu_satirin_ustune_koy(" in kaynak, ad
    yonetim = (KOK / "client" / "yonetim_raporlari_panel.py").read_text(encoding="utf-8")
    assert "filtre_duzen.addWidget(donem_ipucu_etiketi(self.donem))" in yonetim
    danisma = (KOK / "client" / "danisma_masasi_raporlari.py").read_text(encoding="utf-8")
    assert "filtre_satiri.addWidget(donem_ipucu_etiketi" not in danisma            # satırın ortasında değil


def test_paketlenmis_baslatici_da_tarih_kutusu_ve_donem_ipucu_filtrelerini_kurar():
    kaynak = (KOK / "paketleme" / "istemci_baslat.py").read_text(encoding="utf-8")
    assert "tarih_kutusu_stili.uygulamaya_kur()" in kaynak and "donem_ipucu.uygulamaya_kur()" in kaynak
    login = (KOK / "client" / "login_ekrani.py").read_text(encoding="utf-8")
    assert "tarih_kutusu_stili.uygulamaya_kur()" in login


def test_hayalet_dugmeler_koyu_mavi_dolgulu_beyaz_yazili():
    from client.sayfa_tema import dialog_stili
    for stil in (liste_sayfasi_stili(), ):
        kural = re.search(r"QPushButton#hayalet \{[^}]*\}", stil).group(0)
        assert "qlineargradient" in kural and "#1D4ED8" in kural and "color: white" in kural
        assert "QPushButton#hayalet:hover" in stil and "QPushButton#hayalet:disabled" in stil


def test_tarih_kutusu_kompakt_ve_takvim_ikonuna_yer_birakir():
    assert "min-width: 0px" in TARIH_KUTUSU_STILI and "width: 26px" in TARIH_KUTUSU_STILI                    # eskisi 170 px'e şişiyordu


def test_donem_kutusu_olmayan_rapor_sayfasi_aciklama_eklemeye_calismaz_ve_denetim_kisa_ekranda_gizler():
    taban = (KOK / "client" / "rapor_sayfasi_taban.py").read_text(encoding="utf-8")
    assert "if self.DONEM_VAR:                                                    # Dönem kutusu olmayan" in taban        # Yetki/Bakım Planı raporlarında self.donem yok
    audit = (KOK / "client" / "audit_kayitlari_ekrani.py").read_text(encoding="utf-8")
    assert "self._donem_ipucu = ipucunu_satirin_ustune_koy(" in audit and "ipucu.setVisible(not kompakt)" in audit
