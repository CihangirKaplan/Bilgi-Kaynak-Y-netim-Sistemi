"""Yazarak arama yapılabilen açılır kutu: harf yazdıkça uyan kayıtlar listelenir, ok düğmesi yine tüm listeyi açar.

Yazılan metin bir kayda karşılık gelmiyorsa `currentData()` None döner; böylece ekrandaki yazıdan farklı bir kayıt kaydedilmez.
Büyük/küçük harf ve Türkçe harf ayrımı gözetilmez ("ic" yazınca "İç Tanıtım" bulunur).
"""
from PySide6.QtCore import QEvent, QStringListModel, Qt, QTimer
from PySide6.QtWidgets import QComboBox, QCompleter

_TURKCE = str.maketrans("İIıŞşĞğÜüÖöÇç", "iiissgguuoocc")

LISTE_STILI = """
    QListView { background: white; color: #0F2552; border: 1px solid #C7D9FB; outline: none; font-size: 13px; font-weight: 600; }
    QListView::item { padding: 6px 10px; }
    QListView::item:selected, QListView::item:hover { background: #2563EB; color: white; }
"""


def sade(metin):
    return str(metin or "").translate(_TURKCE).lower().strip()


class AramaliKutu(QComboBox):
    def __init__(self, arama_rolu=None, parent=None):
        """arama_rolu: görünen addan başka aranacak metnin rolü (örn. öğrenci numarasını da içeren tam metin)."""
        super().__init__(parent)
        self._arama_rolu = arama_rolu
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.NoInsert)                # yazılan metin listeye yeni kayıt olarak eklenmez
        self.setCompleter(None)
        self._model = QStringListModel(self)
        self._bulunanlar = []
        self.tamamlayici = QCompleter(self._model, self)
        self.tamamlayici.setCompletionMode(QCompleter.UnfilteredPopupCompletion)      # süzmeyi biz yapıyoruz
        self.tamamlayici.setWidget(self)
        self.tamamlayici.popup().setStyleSheet(LISTE_STILI)
        self.tamamlayici.activated[str].connect(self._secildi)
        self.lineEdit().textEdited.connect(self._yazildi)
        self.lineEdit().installEventFilter(self)
        self.lineEdit().setStyleSheet("QLineEdit, QLineEdit:focus { border: none; background: transparent; padding: 0; margin: 0; }")
        self.currentIndexChanged.connect(self._bos_secimi_ipucuna_cevir)

    def _bos_secimi_ipucuna_cevir(self, i):
        """"Seçiniz..." satırı kutuda silik ipucu olarak durur; kullanıcı silmek zorunda kalmadan yazmaya başlar."""
        if i >= 0 and self.itemData(i) is None:
            self.lineEdit().setPlaceholderText(self.itemText(i))
            self.lineEdit().clear()

    def eslesenler(self, yazilan):
        """Yazılanı içeren kayıtların sıra numaraları; adı yazılanla başlayanlar önce. "Seçiniz..." satırı aranmaz."""
        aranan = sade(yazilan)
        if not aranan:
            return []
        bulunan = []
        for i in range(self.count()):
            if self.itemData(i) is None:
                continue
            ad = sade(self.itemText(i))
            ek = sade(self.itemData(i, self._arama_rolu)) if self._arama_rolu is not None else ""
            if aranan in ad or aranan in ek:
                bulunan.append((not ad.startswith(aranan), i))
        return [i for _, i in sorted(bulunan)]

    def _yazildi(self, yazilan):
        self._bulunanlar = self.eslesenler(yazilan)
        self._model.setStringList([self.itemText(i) for i in self._bulunanlar])
        tam = [i for i in self._bulunanlar if sade(self.itemText(i)) == sade(yazilan)]
        if len(tam) == 1 and tam[0] != self.currentIndex():     # ad eksiksiz yazıldıysa seçili say
            self.setCurrentIndex(tam[0])
        if self._bulunanlar:
            self.tamamlayici.complete()
        else:
            self.tamamlayici.popup().hide()

    def _secildi(self, metin):
        for i in self._bulunanlar:
            if self.itemText(i) == metin:
                self.setCurrentIndex(i)
                self.setEditText(metin)
                return

    def secimi_tamamla(self):
        """Kaydetmeden / rapor almadan önce yazılanı seçime çevirir. Yazı tek bir kayda uyuyorsa o seçilir; kutu boşsa ve "Tümü/Seçiniz"
        satırı varsa o seçilir. Hangi kayıt olduğu belli değilse False döner (yanlışlıkla başka kayıt ya da "tümü" alınmaz)."""
        yazilan = self.lineEdit().text().strip()
        if not yazilan:
            if self.count() and self.itemData(0) is None:
                self.setCurrentIndex(0)
                self._bos_secimi_ipucuna_cevir(0)
                return True
            return False
        i = self.currentIndex()
        if i >= 0 and sade(yazilan) == sade(self.itemText(i)):
            return True
        bulunan = self.eslesenler(yazilan)
        if len(bulunan) != 1:
            return False
        self.setCurrentIndex(bulunan[0])
        self.setEditText(self.itemText(bulunan[0]))
        return True

    def currentText(self):
        """Kutuda yalnız silik ipucu duruyorsa o satırın metni ("Seçiniz...")."""
        metin = super().currentText()
        i = self.currentIndex()
        if not metin and i >= 0 and self.itemData(i) is None:
            return self.itemText(i)
        return metin

    def currentData(self, role=Qt.UserRole):
        i = self.currentIndex()
        if i < 0 or sade(self.currentText()) != sade(self.itemText(i)):
            return None
        return self.itemData(i, role)

    def eventFilter(self, nesne, olay):
        if nesne is self.lineEdit() and olay.type() in (QEvent.FocusIn, QEvent.MouseButtonRelease):
            if not self.lineEdit().hasSelectedText():           # tıklayınca yazı seçilir; yazmaya başlayınca yerine geçer
                QTimer.singleShot(0, self.lineEdit().selectAll)
        return super().eventFilter(nesne, olay)
