"""Kaydedilmemiş değişiklik uyarısı (KaydirmaliDiyalog): kullanıcı yazınca/seçince Vazgeç/Esc/X önce sorar; Kaydet, program içi doldurma ve
sorusuz_kapat sormaz; küçük pencereler uyarıyı kapatabilir."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock, patch

import pytest
from PySide6.QtCore import QDate, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QCheckBox, QComboBox, QDateEdit, QDialog, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QTableView

import client.diyalog_tabani as taban
from client.diyalog_tabani import KaydirmaliDiyalog


class Form(KaydirmaliDiyalog):
    def __init__(self):
        super().__init__()
        yerlesim, alt = self.kaydirmali_kur()
        self.ad = QLineEdit()
        self.secim = QComboBox()
        self.secim.addItems(["a", "b"])
        self.onay = QCheckBox("x")
        self.not_alani = QPlainTextEdit()
        self.tarih = QDateEdit()
        for w in (self.ad, self.secim, self.onay, self.not_alani, self.tarih):
            yerlesim.addWidget(w)
        self.iptal = QPushButton("Vazgeç")
        self.iptal.clicked.connect(self.reject)
        self.kaydet = QPushButton("Kaydet")
        self.kaydet.clicked.connect(self.accept)
        alt.addWidget(self.iptal)
        alt.addWidget(self.kaydet)


class Kucuk(Form):
    DEGISIKLIK_UYARISI = False


@pytest.fixture
def uygulama():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _ac(sinif=Form):
    f = sinif()
    f.show()
    QTest.qWaitForWindowExposed(f)
    return f


def _kutu(basilacak):
    """QMessageBox.exec'i sahte: sorulduğunu sayar, istenen düğmeyi 'tıklanmış' yapar."""
    sorulan = []

    def exec_(self):
        sorulan.append(self.text())
        for d in self.buttons():
            if d.text() == basilacak:
                self._tiklanan = d
    return sorulan, patch.object(QMessageBox, "exec", exec_), patch.object(QMessageBox, "clickedButton", lambda self: getattr(self, "_tiklanan", None))


def test_degisiklik_yokken_vazgec_sormaz(uygulama):
    f = _ac()
    sorulan, a, b = _kutu("Değişiklikleri At ve Kapat")
    with a, b:
        f.reject()
    assert sorulan == [] and f.result() == QDialog.Rejected


def test_program_ici_doldurma_degisiklik_sayilmaz(uygulama):
    f = _ac()
    f.ad.setText("yüklendi")
    f.secim.setCurrentIndex(1)
    f.onay.setChecked(True)
    f.not_alani.setPlainText("sunucudan geldi")
    sorulan, a, b = _kutu("Değişiklikleri At ve Kapat")
    with a, b:
        f.reject()
    assert sorulan == []


def test_yazinca_sorar_duzenlemeye_don_pencereyi_acik_birakir(uygulama):
    f = _ac()
    QTest.keyClicks(f.ad, "abc")
    sorulan, a, b = _kutu("Düzenlemeye Dön")
    with a, b:
        f.reject()
    assert len(sorulan) == 1 and f.isVisible() and f.degisti_mi()


def test_yazinca_sorar_atmayi_secerse_kapanir(uygulama):
    f = _ac()
    QTest.keyClicks(f.ad, "abc")
    sorulan, a, b = _kutu("Değişiklikleri At ve Kapat")
    with a, b:
        f.reject()
    assert len(sorulan) == 1 and not f.isVisible() and f.result() == QDialog.Rejected


def test_kullanici_secimi_ve_onay_kutusu_degisiklik_sayilir(uygulama):
    f = _ac()
    f.secim.activated.emit(1)
    assert f.degisti_mi()
    g = _ac()
    g.onay.click()
    assert g.degisti_mi()


def test_esc_ve_x_de_sorar(uygulama):
    f = _ac()
    QTest.keyClicks(f.ad, "a")
    sorulan, a, b = _kutu("Düzenlemeye Dön")
    with a, b:
        QTest.keyClick(f, Qt.Key_Escape)
        f.close()
    assert len(sorulan) == 2 and f.isVisible()


def test_kaydet_sormaz_sorusuz_kapat_sormaz(uygulama):
    f = _ac()
    QTest.keyClicks(f.ad, "a")
    sorulan, a, b = _kutu("Düzenlemeye Dön")
    with a, b:
        f.accept()
    assert sorulan == [] and f.result() == QDialog.Accepted
    g = _ac()
    QTest.keyClicks(g.ad, "a")
    with a, b:
        g.sorusuz_kapat()
    assert sorulan == [] and not g.isVisible()


def test_uyari_kapali_pencere_sormaz(uygulama):
    f = _ac(Kucuk)
    QTest.keyClicks(f.ad, "a")
    sorulan, a, b = _kutu("Düzenlemeye Dön")
    with a, b:
        f.reject()
    assert sorulan == [] and not f.isVisible()


def test_sonradan_eklenen_alan_da_dinlenir(uygulama):
    f = _ac()
    yeni = QLineEdit()
    f.icerik.layout().addWidget(yeni)
    QTest.qWait(30)
    QTest.keyClicks(yeni, "x")
    assert f.degisti_mi()


def _oda_formu(**ek):
    from client.oda_yonetimi import OdaFormu
    return OdaFormu("http://testserver", "TOKEN", **ek)


def _randevu_olustur():
    import client.randevu_ekranlari as re_
    with patch.object(re_, "oturum_kontrollu_istek", side_effect=OSError):
        return re_.RandevuOlusturFormu("http://testserver", "TOKEN", 11)


def _randevu_duzenle():
    import client.randevu_ekranlari as re_
    eski = {"randevu_id": 1, "danisan_kod_id": "DAN-2026-0001", "psikolog_id": 11, "oda_id": 1,
            "baslangic_zamani": "2027-02-01T10:00:00", "bitis_zamani": "2027-02-01T11:00:00", "gorusme_tipi": "YUZ_YUZE", "terapi_turu": None}
    with patch.object(re_, "oturum_kontrollu_istek", side_effect=OSError):
        return re_.RandevuDuzenleFormu("http://testserver", "TOKEN", 11, 1, eski)


@pytest.fixture
def sessiz():
    """Form açılırken sunucuya ulaşılamadı uyarıları testte pencere açmasın."""
    with patch.object(QMessageBox, "critical"), patch.object(QMessageBox, "warning"):
        yield


@pytest.mark.parametrize("kur", [_oda_formu, _randevu_olustur, _randevu_duzenle])
def test_oda_ve_randevu_formlari_degisiklik_varsa_sorar_yoksa_sormaz(uygulama, sessiz, kur):
    f = _ac(kur)
    sorulan, a, b = _kutu("Düzenlemeye Dön")
    with a, b:
        f.close()
    assert sorulan == [] and not f.isVisible()                      # hiçbir şey değişmedi: doğrudan kapanır

    f = _ac(kur)
    f.findChildren(QComboBox)[0].activated.emit(0) if f.findChildren(QComboBox) else QTest.keyClicks(f.in_oda_adi, "Oda 9")
    with a, b:
        f.close()
    assert len(sorulan) == 1 and f.isVisible()                      # Düzenlemeye Dön: pencere açık kalır
    sorulan, a, b = _kutu("Değişiklikleri At ve Kapat")
    with a, b:
        f.close()
    assert len(sorulan) == 1 and not f.isVisible()


def test_oda_formu_kaydedince_sormadan_kapanir(uygulama, sessiz):
    import client.oda_yonetimi as oda
    f = _ac(_oda_formu)
    QTest.keyClicks(f.in_oda_adi, "Oda 9")
    sorulan, a, b = _kutu("Düzenlemeye Dön")
    yanit = MagicMock(status_code=201, _tkys_oturum_reddedildi=False)
    with a, b, patch.object(oda, "oturum_kontrollu_istek", return_value=yanit), patch.object(oda, "basari_bildirimi"):
        f.odayi_kaydet()
    assert sorulan == [] and not f.isVisible()


def test_randevu_formlarinda_kayit_sonrasi_sorusuz_kapanis_kullanilir():
    import inspect
    import client.randevu_ekranlari as re_
    for sinif in (re_.RandevuOlusturFormu, re_.RandevuDuzenleFormu):
        kaynak = inspect.getsource(sinif)
        assert "self.sorusuz_kapat()" in kaynak and "self.close()" not in kaynak


def test_takvimden_secilen_tarih_degisiklik_sayilir(uygulama):
    f = _ac()
    f.tarih.setDate(QDate(2026, 12, 29))
    f.tarih.setCalendarPopup(True)
    assert not f.degisti_mi()                                       # program içi doldurma sayılmaz
    f.ad.setFocus()
    QTest.mouseClick(f.tarih, Qt.LeftButton, pos=QPoint(f.tarih.width() - 8, f.tarih.height() // 2))
    gunler = f.tarih.calendarWidget().findChild(QTableView)
    hucre = next(gunler.model().index(s, k) for s in range(2, 5) for k in range(1, 8) if gunler.model().index(s, k).data() == 17)
    QTest.mouseClick(gunler.viewport(), Qt.LeftButton, pos=gunler.visualRect(hucre).center())
    assert f.tarih.date() == QDate(2026, 12, 17) and f.degisti_mi()


def test_rol_olustur_oturum_bitmisken_kaydet_hata_vermez_kapanir(uygulama):
    import client.rol_izin_diyaloglari as rol
    f = rol.RolOlusturDialog("http://testserver", "TOKEN")
    f.show()
    f.rol_adi_input.setText("Deneme")
    with patch.object(rol, "oturum_kontrollu_istek", return_value=MagicMock(status_code=401, _tkys_oturum_reddedildi=True)):
        f.kaydet_tetikle()
    assert not f.isVisible()


def test_sorusuz_kapat_kullanan_her_sinifta_yontem_var():
    """sorusuz_kapat çağıran pencere onu bir tabandan almalı (yoksa oturum bitince AttributeError verir)."""
    import ast
    from pathlib import Path
    eksik = []
    for yol in Path(taban.__file__).parent.glob("*.py"):
        for sinif in [d for d in ast.walk(ast.parse(yol.read_text(encoding="utf-8"))) if isinstance(d, ast.ClassDef)]:
            cagiriyor = any(isinstance(d, ast.Attribute) and d.attr == "sorusuz_kapat" and getattr(d.value, "id", "") == "self" for d in ast.walk(sinif))
            tabanlar = {getattr(t, "id", "") for t in sinif.bases}
            if cagiriyor and not tabanlar & {"KaydirmaliDiyalog", "UyariliPencere"}:
                eksik.append(f"{yol.name}:{sinif.name}")
    assert eksik == []


def test_oturum_bitince_acik_formlar_sorusuz_kapanir(uygulama, sessiz):
    """Ana pencere oturum kapanırken bağımsız formları da (Randevu Düzenle dahil) soru sormadan kapatır."""
    import client.main_window as mw
    dialog, oda, randevu = _ac(), _ac(_oda_formu), _ac(_randevu_duzenle)
    for f in (dialog, oda, randevu):
        f.degisiklik_isaretle()
    sahte = MagicMock(spec=["findChildren", "oda_ekle_penceresi", "randevu_ana_ekrani"])
    sahte.findChildren.side_effect = lambda tur, *a: [dialog] if tur is QDialog else []
    sahte.oda_ekle_penceresi, sahte.randevu_ana_ekrani.duzenle_formu = oda, randevu
    sorulan, a, b = _kutu("Düzenlemeye Dön")
    with a, b:
        mw.AnaPencere._oturum_pencerelerini_temizle(sahte)
    assert sorulan == [] and not any(f.isVisible() for f in (dialog, oda, randevu))
