"""Fare tekerleği değeri değiştirmez, Ctrl+C tek hücre kopyalar, kesilen ad ipucunda görünür, pasiflik rapora ve eski kayda yansır."""
from pathlib import Path

from PySide6.QtCore import QDate, QPoint, QPointF, Qt
from PySide6.QtWidgets import (
    QApplication, QCalendarWidget, QComboBox, QDateEdit, QScrollArea, QSpinBox, QTableView, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from client import kopyalama, tekerlek
from client.aramali_kutu import AramaliKutu

KOK = Path(__file__).resolve().parents[2]
app = QApplication.instance() or QApplication([])


def _cevir(hedef, adim=-120):
    """Gerçek fare olayı gibi pencereden gönderilir (elle sendEvent olayı üst bileşene geçmez)."""
    from PySide6.QtTest import QTest
    yer = QPointF(hedef.mapTo(hedef.window(), hedef.rect().center()))
    QTest.wheelEvent(hedef.window().windowHandle(), yer, QPoint(0, adim))
    app.processEvents()


def test_tekerlek_tarih_sayi_ve_secim_kutusunu_degistirmez_sayfa_kayar():
    tekerlek.uygulamaya_kur()
    alan = QScrollArea()
    govde = QWidget()
    yerlesim = QVBoxLayout(govde)
    tarih, sayi, kutu, aramali = QDateEdit(QDate(2026, 6, 15)), QSpinBox(), QComboBox(), AramaliKutu()
    sayi.setValue(5)
    for k in (kutu, aramali):
        k.addItem("A", 1)
        k.addItem("B", 2)
        k.setCurrentIndex(1)
    for w in (tarih, sayi, kutu, aramali):
        yerlesim.addWidget(w)
    yerlesim.addStretch(1)                                            # kutular üstte dursun
    govde.setMinimumHeight(1500)
    alan.setWidget(govde)
    alan.resize(300, 250)
    alan.show()
    app.processEvents()
    for hedef in (tarih, tarih.lineEdit(), sayi, kutu, aramali, aramali.lineEdit()):
        alan.verticalScrollBar().setValue(0)
        app.processEvents()
        _cevir(hedef)
        assert alan.verticalScrollBar().value() > 0, hedef             # sayfa yine kaydı
    assert tarih.date() == QDate(2026, 6, 15) and sayi.value() == 5
    assert kutu.currentIndex() == 1 and aramali.currentIndex() == 1


def test_tekerlek_takvimde_ay_atlatmaz():
    tekerlek.uygulamaya_kur()
    takvim = QCalendarWidget()
    takvim.setSelectedDate(QDate(2026, 6, 15))
    takvim.setCurrentPage(2026, 6)
    takvim.show()
    app.processEvents()
    _cevir(takvim.findChild(QTableView).viewport())
    assert (takvim.yearShown(), takvim.monthShown()) == (2026, 6)


def test_iki_baslatici_da_tekerlek_suzgecini_kurar():
    for yol in ("client/login_ekrani.py", "paketleme/istemci_baslat.py"):
        assert "tekerlek.uygulamaya_kur()" in (KOK / yol).read_text(encoding="utf-8"), yol


def test_odak_almayan_tabloda_ctrl_c_yalniz_tiklanan_hucreyi_kopyalar():
    from PySide6.QtTest import QTest
    kopyalama.uygulamaya_kur()
    tablo = QTableWidget(2, 2)
    tablo.setFocusPolicy(Qt.NoFocus)
    tablo.setSelectionBehavior(QTableWidget.SelectRows)
    for s, (ad, no) in enumerate((("Ayşe", "100"), ("Burak", "200"))):
        tablo.setItem(s, 0, QTableWidgetItem(ad))
        tablo.setItem(s, 1, QTableWidgetItem(no))
    tablo.resize(400, 200)
    tablo.show()
    app.processEvents()
    assert tablo.focusPolicy() == Qt.ClickFocus
    QTest.mouseClick(tablo.viewport(), Qt.LeftButton, pos=tablo.visualItemRect(tablo.item(1, 1)).center())
    QTest.keyClick(tablo, Qt.Key_C, Qt.ControlModifier)
    assert QApplication.clipboard().text() == "200"


def test_yazilan_tek_kayda_uyuyorsa_secilir_belirsizse_secilmez():
    kutu = AramaliKutu()
    kutu.addItem("Tüm Öğrenciler", None)
    kutu.addItem("Ali Kaya", 1)
    kutu.addItem("Ali Demir", 2)
    assert kutu.secimi_tamamla() and kutu.currentData() is None          # boş kutu = tümü
    kutu.lineEdit().setText("ali")
    assert not kutu.secimi_tamamla()
    kutu.lineEdit().setText("dem")
    assert kutu.secimi_tamamla() and kutu.currentData() == 2


def test_rapor_ogrenci_listesi_pasifligi_gosterir():
    from client.danisma_masasi_raporlari import DanismaMasasiRaporlari as Ekran
    kutu = AramaliKutu(Qt.ToolTipRole)
    kutu.addItem("Tüm Öğrenciler", None)
    sahte = type("S", (), {"ogrenci_sec": kutu})()
    ogr = [{"ogrenci_id": 1, "ad_soyad": "Ali Kaya", "ogrenci_numarasi": "100", "aktif_mi": True}]
    Ekran._ogrenci_listesini_guncelle(sahte, ogr, True)
    kutu.setCurrentIndex(1)
    ogr[0]["aktif_mi"] = False
    Ekran._ogrenci_listesini_guncelle(sahte, ogr, False)                  # öğrenci seçiliyken pasife alındı
    assert kutu.currentText() == "Ali Kaya (pasif)" and kutu.currentData() == 1
    ogr[0]["aktif_mi"] = True
    Ekran._ogrenci_listesini_guncelle(sahte, ogr, False)
    assert kutu.currentText() == "Ali Kaya" and kutu.count() == 2
    Ekran._ogrenci_listesini_guncelle(sahte, [], True)
    assert kutu.count() == 1


def test_eski_ayrisik_kayitlari_esitleyen_gecis_adimi_var():
    kaynak = (KOK / "database/migrations/versions/d1a9c4e7b250_danisma_ogrencisi_aktiflik_esitle.py").read_text(encoding="utf-8")
    assert 'down_revision = "c8d2f4a6b913"' in kaynak and "SET aktif_mi = k.aktif_mi" in kaynak
