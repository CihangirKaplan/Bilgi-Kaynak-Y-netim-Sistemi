"""TKYS - Sığmayan öğeleri bir alt satıra indiren akış düzeni (Qt'nin FlowLayout örneğinden uyarlandı).

Filtre satırlarında öğeler (Dönem, Başlangıç, Bitiş, Rapor ...) yan yana dizilir; pencere daraldığında ya da "Tarih Aralığı" seçilip satır uzayınca
sığmayan öğeler bir alt satıra iner. Gizli öğeler (örn. hazır dönemde tarih kutuları) yer kaplamaz.
"""
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout, QSizePolicy


class AkisDuzeni(QLayout):
    def __init__(self, parent=None, yatay_bosluk=10, dikey_bosluk=8):
        super().__init__(parent)
        self._ogeler = []
        self._yatay = yatay_bosluk
        self._dikey = dikey_bosluk
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, oge):
        self._ogeler.append(oge)
        self.invalidate()

    def count(self):
        return len(self._ogeler)

    def itemAt(self, indeks):
        return self._ogeler[indeks] if 0 <= indeks < len(self._ogeler) else None

    def takeAt(self, indeks):
        return self._ogeler.pop(indeks) if 0 <= indeks < len(self._ogeler) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, genislik):
        return self._yerlestir(QRect(0, 0, genislik, 0), uygula=False)

    def setGeometry(self, kutu):
        super().setGeometry(kutu)
        self._yerlestir(kutu, uygula=True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        boyut = QSize()
        for oge in self._ogeler:
            if not oge.isEmpty():
                boyut = boyut.expandedTo(oge.minimumSize())
        kenar = self.contentsMargins()
        return boyut + QSize(kenar.left() + kenar.right(), kenar.top() + kenar.bottom())

    def _yerlestir(self, kutu, uygula):
        kenar = self.contentsMargins()
        alan = kutu.adjusted(kenar.left(), kenar.top(), -kenar.right(), -kenar.bottom())
        satirlar, satir, x, satir_yuksekligi = [], [], alan.x(), 0
        for oge in self._ogeler:
            if oge.isEmpty():                                   # gizli öğe yer kaplamaz
                continue
            boyut = oge.sizeHint()
            if satir and x + boyut.width() > alan.right() + 1:
                satirlar.append((satir, satir_yuksekligi))
                satir, x, satir_yuksekligi = [], alan.x(), 0
            satir.append((oge, boyut, x))
            x += boyut.width() + self._yatay
            satir_yuksekligi = max(satir_yuksekligi, boyut.height())
        if satir:
            satirlar.append((satir, satir_yuksekligi))
        y = alan.y()
        for satir, yukseklik in satirlar:
            if uygula:
                for oge, boyut, ox in satir:                    # satırdaki öğeler dikey ortalanır (etiket ile kutu aynı hizada)
                    oge.setGeometry(QRect(QPoint(ox, y + (yukseklik - boyut.height()) // 2), boyut))
            y += yukseklik + self._dikey
        toplam = (y - self._dikey - alan.y()) if satirlar else 0
        return toplam + kenar.top() + kenar.bottom()
