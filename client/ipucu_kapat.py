"""Uygulama genelinde fare üzerine gelince açılan ipucu kutularını (tooltip) kapatır.

Tek bir olay süzgeciyle çalışır: ekranlardaki setToolTip çağrılarına dokunmak gerekmez, sonradan eklenen ipuçları da
otomatik kapsanır. Tek istisna: tablolarda "…" ile kısalan hücre metni, tam metnini ipucu olarak gösterir (client/tablo_tam_metin.py).
"""
from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QWidget


class _IpucuSusturucu(QObject):
    def eventFilter(self, nesne, olay):
        # True dönmek olayı tüketir: Qt'nin kendi ipucu kutusu açılmaz.
        if olay.type() != QEvent.ToolTip or not isinstance(nesne, QWidget):
            return False
        from client.tablo_tam_metin import ipucu_isle
        ipucu_isle(nesne, olay)
        return True


_SUSTURUCU = None


def ipuclarini_kapat():
    """Süzgeci bir kez kurar (tekrar çağrılması zararsızdır)."""
    global _SUSTURUCU
    uygulama = QApplication.instance()
    if uygulama is None or _SUSTURUCU is not None:
        return
    _SUSTURUCU = _IpucuSusturucu(uygulama)
    uygulama.installEventFilter(_SUSTURUCU)
