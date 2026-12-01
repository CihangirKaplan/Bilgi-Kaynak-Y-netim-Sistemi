"""'Tarih Aralığı' seçeneğini fark ettiren ipuçları.

Dönem listelerinde başlangıç/bitiş kutuları yalnızca 'Tarih Aralığı' seçilince açılır; sayfaya bakınca bunun nerede olduğu belli olmuyordu.
- `donem_ipucu_etiketi`: Dönem listesinin yanında, hazır dönem seçiliyken görünen küçük yazı.
- `DonemIpucuSuzgeci`: uygulama genelinde, 'Tarih Aralığı' öğesi olan her açılır listeye fare ipucu ekler (sayfa sayfa kod gerekmez).
"""
from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QComboBox, QLabel

OZEL_DONEM = "Tarih Aralığı"
IPUCU_METNI = "Kendi tarihlerinizi seçmek için «Tarih Aralığı»nı seçin"


def donem_ipucu_etiketi(donem_kutusu):
    """Dönem listesinin yanına konacak ipucu etiketini döndürür; hazır dönem seçiliyken görünür, 'Tarih Aralığı'nda gizlenir."""
    etiket = QLabel(IPUCU_METNI)
    etiket.setObjectName("donemIpucu")
    etiket.setStyleSheet("QLabel#donemIpucu { color: #71829D; font-size: 12px; font-style: italic; background: transparent; }")

    def guncelle(*_):
        etiket.setVisible(donem_kutusu.currentText() != OZEL_DONEM)

    donem_kutusu.currentTextChanged.connect(guncelle)
    donem_kutusu.setToolTip(IPUCU_METNI)
    guncelle()
    return etiket


class DonemIpucuSuzgeci(QObject):
    """Gösterilen her açılır listede 'Tarih Aralığı' öğesi varsa ve ipucu yoksa fare ipucunu ekler."""

    def eventFilter(self, nesne, olay):
        if olay.type() == QEvent.Show and isinstance(nesne, QComboBox) and not nesne.toolTip():
            if any(nesne.itemText(i) == OZEL_DONEM for i in range(nesne.count())):
                nesne.setToolTip(IPUCU_METNI)
        return False


_SUZGEC = DonemIpucuSuzgeci()


def uygulamaya_kur():
    uygulama = QApplication.instance()
    if uygulama is not None:
        uygulama.installEventFilter(_SUZGEC)
