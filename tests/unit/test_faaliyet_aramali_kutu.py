"""Faaliyet kaydında yazarak arama, ortalı sayılar, "Toplam puan" ve kesilen adın ipucu."""
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QTableWidget, QTableWidgetItem

from client.aramali_kutu import AramaliKutu
from client.faaliyet_turleri_dialog import puan_kutusu
from client.tablo_tam_metin import kesilmis_metin
from client.tablo_tasarimi import ortak_liste_stili_uygula

TAM = Qt.UserRole + 2


def _kutu():
    kutu = AramaliKutu(arama_rolu=TAM)
    kutu.addItem("Seçiniz...", None)
    for i, (ad, tam) in enumerate([("İç Tanıtım Görüşmesi", "x"), ("Online Anket", "x"), ("Ayşe", "Ayşe - [2310]"), ("Kaya", "Kaya - [99]")], 1):
        kutu.addItem(ad, i)
        kutu.setItemData(i, tam, TAM)
    return kutu


def test_yazinca_uyanlar_listelenir_turkce_harf_ve_numara_ile(tkys_qapplication):
    kutu = _kutu()
    assert [kutu.itemData(i) for i in kutu.eslesenler("ic")] == [1]
    assert [kutu.itemData(i) for i in kutu.eslesenler("a")] == [3, 1, 2, 4]          # "a" ile başlayan önce
    assert [kutu.itemData(i) for i in kutu.eslesenler("2310")] == [3]
    assert kutu.eslesenler("seç") == [] and kutu.eslesenler("") == []


def test_yarim_yazi_secim_sayilmaz_tam_ad_ve_listeden_secim_sayilir(tkys_qapplication):
    kutu = _kutu()
    kutu.setCurrentIndex(2)
    assert kutu.currentData() == 2
    kutu.lineEdit().selectAll()
    QTest.keyClicks(kutu.lineEdit(), "onl")
    assert kutu.currentData() is None                                        # ekranda "onl" yazarken eski kayıt gönderilmez
    kutu._secildi("Online Anket")
    assert kutu.currentData() == 2 and kutu.currentText() == "Online Anket"
    kutu.lineEdit().selectAll()
    QTest.keyClicks(kutu.lineEdit(), "kaya")
    assert kutu.currentData() == 4 and kutu.count() == 5                     # yeni kayıt eklenmez


def test_secim_yokken_kutu_bos_ve_ipuclu_yazilan_dogrudan_aranir(tkys_qapplication):
    kutu = _kutu()
    assert kutu.lineEdit().text() == "" and kutu.lineEdit().placeholderText() == "Seçiniz..."
    QTest.keyClicks(kutu.lineEdit(), "onl")
    assert kutu._model.stringList() == ["Online Anket"]
    kutu.setCurrentIndex(0)
    kutu.setCurrentIndex(2)
    assert kutu.currentText() == "Online Anket"


def test_puan_kutusu_ortali(tkys_qapplication):
    assert puan_kutusu(5).alignment() & Qt.AlignHCenter


def test_qt_nin_kestigi_her_ad_ipucu_verir(tkys_qapplication):
    tablo = QTableWidget(1, 1)
    ortak_liste_stili_uygula(tablo)
    ad = "Danışma Test Öğrencisi"
    tablo.setItem(0, 0, QTableWidgetItem(ad))
    tablo.ensurePolished()
    genislik = tablo.fontMetrics().horizontalAdvance(ad) + 20 + 2             # dolguya sığar ama Qt'nin iç boşluğuyla kesilir
    tablo.setColumnWidth(0, genislik)
    assert kesilmis_metin(tablo, tablo.model().index(0, 0)) == ad
    tablo.setColumnWidth(0, genislik + 40)
    assert kesilmis_metin(tablo, tablo.model().index(0, 0)) is None
