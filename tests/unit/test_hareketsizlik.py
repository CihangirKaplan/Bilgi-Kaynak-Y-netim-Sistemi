"""20 dakika hareketsizlikte oturum kapanır; 45 dakikalık oturum süresi ayrıca geçerlidir."""
import time
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent

from client import hareketsizlik
from client.main_window import AnaPencere


class _Saat:
    an = 1000.0

    def __call__(self):
        return self.an


def _tus():
    return QKeyEvent(QEvent.KeyPress, Qt.Key_A, Qt.NoModifier)


def test_yirmi_dakika_dolunca_sure_biter_ve_hareket_sureyi_bastan_baslatir(tkys_qapplication):
    saat = _Saat()
    izleyici = hareketsizlik.HareketsizlikIzleyici(saat=saat)
    saat.an += 19 * 60
    assert not izleyici.suresi_doldu()
    izleyici.eventFilter(None, _tus())
    saat.an += 19 * 60
    assert not izleyici.suresi_doldu()
    saat.an += 60
    assert izleyici.suresi_doldu()


def test_sure_dolduktan_sonraki_dokunus_oturumu_canlandirmaz(tkys_qapplication):
    saat = _Saat()
    izleyici = hareketsizlik.HareketsizlikIzleyici(saat=saat)
    saat.an += 21 * 60                                      # örneğin bilgisayar uykudan yeni açıldı
    izleyici.eventFilter(None, _tus())
    assert izleyici.suresi_doldu()


def test_ekran_yenileme_olaylari_hareket_sayilmaz(tkys_qapplication):
    saat = _Saat()
    izleyici = hareketsizlik.HareketsizlikIzleyici(saat=saat)
    saat.an += 21 * 60
    izleyici.eventFilter(None, QEvent(QEvent.Paint))
    izleyici.eventFilter(None, QEvent(QEvent.Timer))
    assert izleyici.suresi_doldu()


def _pencere(bosta, token_bitis):
    return SimpleNamespace(
        _oturum_kapatiliyor=False, _token_bitis_zamani=token_bitis, oturum_kapat=MagicMock(),
        _oturum_zamanlayici=MagicMock(), _oturum_pencerelerini_temizle=MagicMock(),
        _hareketsizlik=SimpleNamespace(suresi_doldu=lambda: bosta),
    )


def test_ana_pencere_iki_kuraldan_biri_dolunca_kapanir(tkys_qapplication):
    for bosta, kalan, kapanir in ((False, 600, False), (True, 600, True), (False, -1, True)):
        pencere = _pencere(bosta, time.time() + kalan)
        with patch("client.main_window.QMessageBox.information") as bilgi:
            AnaPencere._oturum_suresini_kontrol_et(pencere)
        assert pencere.oturum_kapat.called is kapanir and bilgi.called is kapanir
