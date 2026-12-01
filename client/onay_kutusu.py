"""Ortak onay penceresi: iki düğmeli (Vazgeç / onay), aynı boyda ve aralıklı, metni seçilemez.

Platformun yerel Evet/Hayır kutusu düğmeleri küçük ve bitişik çiziyor, hangisinin ne yaptığı da belirsiz kalıyor ("Hayır" neyi reddediyor?).
Burada düğme adları işlemi söyler (örn. "Bağlı izinleri de ver"), onay düğmesi mavi, Vazgeç yanında nötr durur."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox

STIL = """
QMessageBox { background-color: #F8FAFC; }
QMessageBox QLabel { color: #0A1F5C; font-size: 13px; min-width: 380px; max-width: 520px; }
QMessageBox QPushButton {
    min-width: 170px; min-height: 36px; padding: 0 18px; margin: 4px 6px;
    border-radius: 8px; border: 1px solid #CBD5E1; background: white; color: #0A1F5C; font-weight: 700;
}
QMessageBox QPushButton:hover { background: #EAF1FF; border-color: #93B4F5; }
QMessageBox QPushButton#onayDugmesi { background: #2563EB; color: white; border: 1px solid #2563EB; }
QMessageBox QPushButton#onayDugmesi:hover { background: #1D4ED8; }
"""


def onay_sor(ebeveyn, baslik, metin, onay_etiketi, vazgec_etiketi="Vazgeç", onay_varsayilan=False):
    """Kullanıcı onay düğmesine bastıysa True; Vazgeç, Esc ya da pencereyi kapatma False döner.

    onay_varsayilan: Enter tuşunun hangi düğmeye basacağı. Geri alınması zor işlemlerde (silme, kaldırma) False (Vazgeç) bırakın."""
    kutu = QMessageBox(ebeveyn)
    kutu.setIcon(QMessageBox.Question)
    kutu.setWindowTitle(baslik)
    kutu.setText(metin)
    vazgec = kutu.addButton(vazgec_etiketi, QMessageBox.RejectRole)
    onay = kutu.addButton(onay_etiketi, QMessageBox.AcceptRole)
    onay.setObjectName("onayDugmesi")                                           # stilden ÖNCE: stil kimliğe göre uygulanır
    kutu.setStyleSheet(STIL)
    kutu.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)     # metin seçilip mavi boyanmasın (stilden SONRA: stil bu ayarı sıfırlar)
    kutu.setDefaultButton(onay if onay_varsayilan else vazgec)
    kutu.setEscapeButton(vazgec)
    kutu.exec()
    return kutu.clickedButton() is onay
