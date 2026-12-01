"""Dönem listesindeki 'Tarih Aralığı' ipucu, Danışma Masası Raporları'nın sade tarih alanı ve her sayfadaki açılır listelerin kutunun altında açılması."""
import json
from unittest.mock import MagicMock, patch

from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QStyle, QWidget, QVBoxLayout

import client.danisma_masasi_raporlari as modul
from client import donem_ipucu, login_ekrani, main_window
from client.donem_ipucu import ARALIK_IPUCU_METNI, IPUCU_METNI, donem_ipucu_etiketi
from client.sayfa_tema import ACILIR_OK_STILI


def _donem_kutusu():
    kutu = QComboBox()
    kutu.addItems(["Tümü", "Bugün", "Tarih Aralığı"])
    return kutu


def test_ipucu_etiketi_her_zaman_gorunur_metni_secime_gore_degisir(tkys_qapplication):
    """Açıklama satırın üstünde durur ve hep görünür: hazır dönemde «Tarih Aralığı»nı seçmeyi, Tarih Aralığı'nda tarihleri seçmeyi söyler."""
    kutu = _donem_kutusu()
    ust = QWidget()
    yerlesim = QVBoxLayout(ust)
    yerlesim.addWidget(kutu)
    etiket = donem_ipucu_etiketi(kutu)
    yerlesim.addWidget(etiket)
    ust.show()
    QApplication.processEvents()
    assert etiket.isVisible() and etiket.text() == IPUCU_METNI
    kutu.setCurrentText("Tarih Aralığı")
    assert etiket.isVisible() and etiket.text() == ARALIK_IPUCU_METNI
    kutu.setCurrentText("Bugün")
    assert etiket.isVisible() and etiket.text() == IPUCU_METNI
    assert kutu.toolTip() == IPUCU_METNI
    ust.close()


def test_suzgec_tarih_araligi_olan_her_listeye_ipucu_ekler(tkys_qapplication):
    donem_ipucu.uygulamaya_kur()
    kutu = _donem_kutusu()
    diger = QComboBox()
    diger.addItems(["Aktif", "Pasif"])
    ust = QWidget()
    yerlesim = QVBoxLayout(ust)
    yerlesim.addWidget(kutu)
    yerlesim.addWidget(diger)
    ust.show()
    QApplication.processEvents()
    assert kutu.toolTip() == IPUCU_METNI
    assert diger.toolTip() == ""                       # 'Tarih Aralığı' öğesi olmayan liste etkilenmez
    ust.close()


def _danisma_raporu():
    def istek(*a, **k):
        m = MagicMock()
        m.status_code = 200
        m.json.return_value = {"ozet": {}, "gorevler": [], "ogrenciler": []}
        m.text = json.dumps({})
        m._tkys_oturum_reddedildi = False
        m.raise_for_status = lambda: None
        return m

    with patch.object(modul, "oturum_kontrollu_istek", side_effect=istek):
        return modul.DanismaMasasiRaporlari("http://x", "t")


def test_danisma_raporlari_tarih_kutulari_yalniz_tarih_araliginda_gorunur(tkys_qapplication):
    ekran = _danisma_raporu()
    ekran.resize(1100, 600)
    ekran.show()
    QApplication.processEvents()
    assert ekran.donem.currentText() == "Tümü"
    assert not ekran.tarih_alani.isVisible()
    assert ekran.donem_ozeti.text() == "Seçilen dönem: tüm kayıtlar"
    assert any(e.text() == IPUCU_METNI and e.isVisible() for e in ekran.findChildren(QLabel))

    ekran.donem.setCurrentText("Bu Hafta")
    assert not ekran.tarih_alani.isVisible()
    assert ekran.donem_ozeti.text().startswith("Seçilen dönem: ") and "–" in ekran.donem_ozeti.text()

    ekran.donem.setCurrentText("Tarih Aralığı")
    assert ekran.tarih_alani.isVisible() and ekran.baslangic.isEnabled() and ekran.bitis.isEnabled()
    assert not any(e.text() == IPUCU_METNI and e.isVisible() for e in ekran.findChildren(QLabel))
    ekran.close()


def test_filtre_etiketleri_ortak_tema_ile_ayni_gorunur(tkys_qapplication):
    ekran = _danisma_raporu()
    adlar = {e.text() for e in ekran.findChildren(QLabel) if e.objectName() == "filtreEtiket"}
    assert {"Dönem", "Başlangıç", "Bitiş", "Öğrenci"} <= adlar


def test_her_sayfadaki_acilir_liste_kutunun_altinda_acilir(tkys_qapplication):
    """Sayfanın kendi stil sayfası olsa da, uygulama genelindeki kural geçerli kalır (kaydırma oklu kısa liste çıkmaz)."""
    assert "combobox-popup: 0" in main_window.STIL
    assert "combobox-popup: 0" in ACILIR_OK_STILI
    uygulama = QApplication.instance()
    onceki = uygulama.styleSheet()
    uygulama.setStyleSheet(ACILIR_OK_STILI)
    try:
        sayfa = QWidget()
        sayfa.setStyleSheet("QComboBox { background: white; border: 1px solid #D1DDED; padding: 6px; }")
        yerlesim = QVBoxLayout(sayfa)
        kutu = _donem_kutusu()
        yerlesim.addWidget(kutu)
        sayfa.show()
        QApplication.processEvents()
        assert kutu.style().styleHint(QStyle.SH_ComboBox_Popup, None, kutu) == 0
        sayfa.close()
    finally:
        uygulama.setStyleSheet(onceki)
