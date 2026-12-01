"""Ortak "Dışa Aktar" düğmesi: bütün ekranlarda aynı görünüm (yumuşak pembe çerçeve, indir ikonu), aynı davranış."""
import os
import pathlib
import re

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from client import disa_aktar_dugmesi as modul
from client.disa_aktar_dugmesi import DUGME_ADI, disa_aktar_dugmesi_olustur

KOK = pathlib.Path(__file__).resolve().parents[2]


def test_dugme_gorunumu_metin_ikon_ipucu_ve_yumusak_pembe(tkys_qapplication):
    d = disa_aktar_dugmesi_olustur()
    assert d.text() == "Dışa Aktar" and d.objectName() == DUGME_ADI
    assert not d.icon().isNull() and d.cursor().shape() == Qt.PointingHandCursor
    assert "Excel" in d.toolTip() and "PDF" in d.toolTip()
    assert modul.CERCEVE_RENGI in d.styleSheet() and modul.YAZI_RENGI in d.styleSheet() and modul.UZERINDE_ZEMIN in d.styleSheet()
    assert d.minimumHeight() == 40 and d.isEnabled()


def test_pasif_baslayabilir_ve_tiklayinca_geri_cagrilir(tkys_qapplication):
    sayac = []
    d = disa_aktar_dugmesi_olustur(lambda: sayac.append(1), pasif=True, min_genislik=150, ipucu="özel ipucu")
    assert not d.isEnabled() and d.minimumWidth() == 150 and d.toolTip() == "özel ipucu"
    d.setEnabled(True)
    d.click()
    assert sayac == [1]


def test_pasifken_gri_gorunum_stilde_tanimli(tkys_qapplication):
    stil = disa_aktar_dugmesi_olustur().styleSheet()
    assert re.search(r"QPushButton#disaAktarDugmesi:disabled \{[^}]*" + re.escape(modul.PASIF_YAZI), stil)


def test_hicbir_ekran_kendi_disa_aktar_dugmesini_cizmez_hepsi_ortak_fabrikayi_kullanir():
    """Düğme 8 yerde ayrı ayrı yapılmıştı; yeni bir yer tekrar elle yapmasın."""
    for yol in sorted((KOK / "client").glob("*.py")):
        if yol.name in ("disa_aktar_dugmesi.py", "dugme_ikonlari.py"):
            continue                                          # düğmeyi çizen tek yer
        kaynak = yol.read_text(encoding="utf-8")
        assert not re.search(r'QPushButton\(\s*"[^"]*Dışa Aktar', kaynak), yol.name
        assert "⬇" not in kaynak, yol.name
    kullananlar = [y.name for y in (KOK / "client").glob("*.py") if "disa_aktar_dugmesi_olustur" in y.read_text(encoding="utf-8") and y.name != "disa_aktar_dugmesi.py"]
    for beklenen in ("audit_kayitlari_ekrani.py", "cihaz_raporlari_ekrani.py", "danisma_masasi_raporlari.py", "liste_excel.py", "ogrenci_yonetim_ekrani.py",
                     "puan_raporu_ekrani.py", "randevu_raporlari_ekrani.py", "rapor_sayfasi_taban.py"):
        assert beklenen in kullananlar, beklenen


def test_liste_sayfalarinin_dugmesi_de_ortak_gorunumde(tkys_qapplication):
    from client.liste_excel import excel_dugmesi_olustur
    d = excel_dugmesi_olustur(lambda: None)
    assert d.objectName() == DUGME_ADI and d.text() == "Dışa Aktar"
