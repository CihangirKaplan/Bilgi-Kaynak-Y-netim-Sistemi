"""Ortak onay penceresi: iki düğmeli (Vazgeç / onay), kendi yerleşimiyle çizilir (QMessageBox'ın yerleşimi kontrol edilemiyor).

Platformun yerel Evet/Hayır kutusu hem düğmeleri küçük ve bitişik çiziyor hem de uzun metinde pencereyi ekran genişliğine yayıp ikonu ile metni
birbirinden koparıyor. Burada ikon solda, metin yanında sabit genişlikte, iki düğme altta sağda eşit boyda ve aralıklıdır; düğme adları işlemi
söyler (örn. "Bağlı izinleri de ver"), onay düğmesi mavi, Vazgeç nötrdür. Metin seçilemez; Esc her zaman Vazgeç'tir."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLayout, QPushButton, QStyle, QVBoxLayout

METIN_GENISLIGI = 460
DUGME_GENISLIGI = 190
DUGME_YUKSEKLIGI = 38

STIL = """
QDialog#onayKutusu { background-color: #F8FAFC; }
QDialog#onayKutusu QLabel#onayMetni { color: #0A1F5C; font-size: 13px; }
QDialog#onayKutusu QLabel#onayBasligi { color: #0A1F5C; font-size: 14px; font-weight: 800; }
QDialog#onayKutusu QPushButton {
    border-radius: 8px; border: 1px solid #CBD5E1; background: white; color: #0A1F5C; font-weight: 700; padding: 0 16px;
}
QDialog#onayKutusu QPushButton:hover { background: #EAF1FF; border-color: #93B4F5; }
QDialog#onayKutusu QPushButton#onayDugmesi { background: #2563EB; color: white; border: 1px solid #2563EB; }
QDialog#onayKutusu QPushButton#onayDugmesi:hover { background: #1D4ED8; }
"""


class OnayKutusu(QDialog):
    def __init__(self, ebeveyn, baslik, metin, onay_etiketi, vazgec_etiketi, onay_varsayilan, bilgi_basligi=None):
        """bilgi_basligi verilirse bu bir BİLGİ kutusudur: bilgi ikonu, kalın başlık, tek düğme (Vazgeç yok)."""
        super().__init__(ebeveyn)
        self.setObjectName("onayKutusu")
        self.setWindowTitle(baslik)
        self.setModal(True)
        self.setStyleSheet(STIL)

        self.lbl_ikon = QLabel()
        simge = QStyle.StandardPixmap.SP_MessageBoxInformation if bilgi_basligi else QStyle.StandardPixmap.SP_MessageBoxQuestion
        self.lbl_ikon.setPixmap(self.style().standardIcon(simge).pixmap(40, 40))
        self.lbl_ikon.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.lbl_ikon.setFixedWidth(44)

        self.lbl_metin = QLabel(metin)
        self.lbl_metin.setObjectName("onayMetni")
        self.lbl_metin.setWordWrap(True)
        self.lbl_metin.setFixedWidth(METIN_GENISLIGI)
        self.lbl_metin.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)   # metin seçilip mavi boyanmasın
        self.lbl_metin.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        self.btn_vazgec = QPushButton(vazgec_etiketi)
        self.btn_onay = QPushButton(onay_etiketi)
        self.btn_onay.setObjectName("onayDugmesi")
        for dugme in (self.btn_vazgec, self.btn_onay):
            dugme.setFixedSize(DUGME_GENISLIGI, DUGME_YUKSEKLIGI)
            dugme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_vazgec.setVisible(not bilgi_basligi)                # bilgi kutusunda yalnız "Tamam" vardır
        self.btn_vazgec.clicked.connect(self.reject)                 # Esc ve pencereyi kapatma da reject'tir
        self.btn_onay.clicked.connect(self.accept)
        (self.btn_onay if onay_varsayilan else self.btn_vazgec).setDefault(True)
        (self.btn_onay if onay_varsayilan else self.btn_vazgec).setFocus()

        metin_blogu = QVBoxLayout()
        metin_blogu.setSpacing(8)
        self.lbl_baslik = None
        if bilgi_basligi:
            self.lbl_baslik = QLabel(bilgi_basligi)
            self.lbl_baslik.setObjectName("onayBasligi")
            self.lbl_baslik.setWordWrap(True)
            self.lbl_baslik.setFixedWidth(METIN_GENISLIGI)
            self.lbl_baslik.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
            metin_blogu.addWidget(self.lbl_baslik)
        metin_blogu.addWidget(self.lbl_metin)

        ust = QHBoxLayout()
        ust.setSpacing(16)
        ust.addWidget(self.lbl_ikon, 0, Qt.AlignmentFlag.AlignTop)
        ust.addLayout(metin_blogu, 1)

        alt = QHBoxLayout()
        alt.setSpacing(14)
        alt.addStretch(1)
        alt.addWidget(self.btn_vazgec)
        alt.addWidget(self.btn_onay)

        ana = QVBoxLayout(self)
        ana.setContentsMargins(26, 24, 26, 20)
        ana.setSpacing(22)
        ana.addLayout(ust)
        ana.addLayout(alt)
        ana.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)   # pencere içeriğe göre boyanır, ekrana yayılmaz


def onay_sor(ebeveyn, baslik, metin, onay_etiketi, vazgec_etiketi="Vazgeç", onay_varsayilan=False):
    """Kullanıcı onay düğmesine bastıysa True; Vazgeç, Esc ya da pencereyi kapatma False döner.

    onay_varsayilan: Enter tuşunun hangi düğmeye basacağı. Geri alınması zor işlemlerde (silme, kaldırma) False (Vazgeç) bırakın."""
    kutu = OnayKutusu(ebeveyn, baslik, metin, onay_etiketi, vazgec_etiketi, onay_varsayilan)
    return kutu.exec() == QDialog.DialogCode.Accepted


def bilgi_goster(ebeveyn, baslik, ust_baslik, metin, dugme="Tamam"):
    """Tek düğmeli bilgi penceresi (yerel QMessageBox.information yerine): kalın başlık + metin + "Tamam"."""
    kutu = OnayKutusu(ebeveyn, baslik, metin, dugme, "", True, bilgi_basligi=ust_baslik)
    kutu.exec()
