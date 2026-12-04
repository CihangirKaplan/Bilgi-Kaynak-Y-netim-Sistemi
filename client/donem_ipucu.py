"""'Tarih Aralığı' seçeneğini fark ettiren ipuçları.

Dönem listelerinde başlangıç/bitiş kutuları yalnızca 'Tarih Aralığı' seçilince açılır; sayfaya bakınca bunun nerede olduğu belli olmuyordu.
- `donem_ipucu_etiketi`: Dönem satırının ÜSTÜNE konan küçük açıklama. Hazır dönem seçiliyken «Tarih Aralığı»nı seçmeyi söyler; 'Tarih Aralığı'
  seçilince (tarih kutuları zaten görünür) kalkar. Satırın ortasında değil, üstünde durur.
- `DonemIpucuSuzgeci`: uygulama genelinde, 'Tarih Aralığı' öğesi olan her açılır listeye fare ipucu ekler (sayfa sayfa kod gerekmez).
"""
from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QApplication, QComboBox, QLabel

OZEL_DONEM = "Tarih Aralığı"
IPUCU_METNI = "Kendi tarihlerinizi seçmek için «Tarih Aralığı»nı seçin"
ETIKET_STILI = "QLabel#donemIpucu { color: #5072A6; font-size: 12px; font-weight: 600; background: transparent; }"


def donem_ipucu_etiketi(donem_kutusu):
    """Dönem satırının üstüne konacak açıklama etiketini döndürür: hazır dönem seçiliyken görünür, "Tarih Aralığı" seçilince gizlenir."""
    etiket = QLabel()
    etiket.setObjectName("donemIpucu")
    etiket.setStyleSheet(ETIKET_STILI)

    def guncelle(*_):
        etiket.setText(IPUCU_METNI)
        etiket.setVisible(donem_kutusu.currentText() != OZEL_DONEM)       # "Tarih Aralığı" seçilince tarih kutuları zaten ortada: yazı kalkar, yer açılır

    donem_kutusu.currentTextChanged.connect(guncelle)
    donem_kutusu.setToolTip(IPUCU_METNI)
    guncelle()
    return etiket


def ipucunu_satirin_ustune_koy(ust_duzen, satir_duzeni, donem_kutusu):
    """`satir_duzeni` (Dönem kutusunu içeren satır, `ust_duzen` içinde) için açıklama etiketini satırın hemen ÜSTÜNE ekler ve döndürür."""
    etiket = donem_ipucu_etiketi(donem_kutusu)
    ust_duzen.insertWidget(ust_duzen.indexOf(satir_duzeni), etiket)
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
