"""Üst çubuktaki sayfa araması."""
from PySide6.QtWidgets import QApplication

from client.sayfa_arama import SayfaArama, eslesen_sayfalar

app = QApplication.instance() or QApplication([])
SAYFALAR = ["Ana Kontrol Paneli", "Öğrenciler", "Arıza Kayıtları", "Danışma Masası"]


def test_turkce_harf_ve_buyuk_kucuk_farki_gozetilmez():
    assert eslesen_sayfalar(SAYFALAR, "OGRENCI") == ["Öğrenciler"]
    assert eslesen_sayfalar(SAYFALAR, "ariza kay") == ["Arıza Kayıtları"]
    assert eslesen_sayfalar(SAYFALAR, "  ") == [] and eslesen_sayfalar(SAYFALAR, "rapor") == []
    assert eslesen_sayfalar(SAYFALAR, "a") == ["Ana Kontrol Paneli", "Arıza Kayıtları"]     # yalnız kelime başı


def test_enter_ilk_eslesen_sayfayi_acar_menude_olmayan_acilmaz():
    acilan = []
    kutu = SayfaArama(lambda: SAYFALAR, acilan.append)
    kutu.setText("danis")
    kutu.returnPressed.emit()
    kutu.setText("denetim")
    kutu.returnPressed.emit()
    assert acilan == ["Danışma Masası"]
