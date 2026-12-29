from unittest.mock import MagicMock, patch

from PySide6.QtWidgets import QDialog

from client import oda_etkinlikleri_ekrani as ekran


def test_sunucu_reddederse_ayni_form_yeniden_acilir():
    form = MagicMock()
    form.exec.side_effect = [QDialog.Accepted, QDialog.Accepted]
    sayfa = MagicMock()
    sayfa.istek.side_effect = [ValueError("Seçilen oda bu saatlerde dolu."), {"etkinlik_id": 1}]
    with patch.object(ekran, "OdaEtkinlikFormu", return_value=form) as sinif, patch.object(ekran.QMessageBox, "warning") as uyari:
        ekran.OdaEtkinlikleriEkrani.ekle(sayfa)
    assert sinif.call_count == 1 and form.exec.call_count == 2 and uyari.call_count == 1
    sayfa.yenile.assert_called_once()
