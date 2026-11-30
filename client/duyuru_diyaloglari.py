"""Ana panel duyurusu yayınlama penceresi (yalnızca DUYURU_YONET izni olanlara açılır)."""

from client.diyalog_tabani import KaydirmaliDiyalog
from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QButtonGroup, QDateEdit, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QPushButton, QVBoxLayout)

from client.api_yoneticisi import istek_hatasi_metni, oturum_hatasi_mi, oturum_kontrollu_istek
from client.tablo_tasarimi import FORM_STIL

BASLIK_UZUNLUGU = 120
METIN_UZUNLUGU = 1000

# (düğme yazısı, kaç gün sonra kalkar). None = süresiz, 0 = tarihi kullanıcı seçer.
SURE_SECENEKLERI = (("Süresiz", None), ("1 gün", 1), ("1 hafta", 7), ("1 ay", 30), ("Tarih seç", 0))

DUYURU_STIL = FORM_STIL + """
    QPlainTextEdit {
        background: white; color: #0F2552; border: 1px solid #C7D9FB; border-radius: 10px; padding: 9px 12px; font-size: 13px;
    }
    QPlainTextEdit:focus { border: 2px solid #3B82F6; }
    QLabel#baslik { color: #0F2552; font-size: 19px; font-weight: 800; }
    QLabel#altBaslik { color: #5B6B8C; font-size: 12px; font-weight: 500; }
    QLabel#uyari { color: #854D0E; background: #FEF3C7; border: 1px solid #FDE68A; border-radius: 10px; padding: 9px 12px;
                   font-size: 12px; font-weight: 600; }
    QLabel#alanAdi { color: #1E3A8A; font-size: 13px; font-weight: 800; }
    QLabel#sayac { color: #7B8BAE; font-size: 11px; font-weight: 600; }
    QLabel#sayacAsiri { color: #B91C1C; font-size: 11px; font-weight: 800; }
    QLabel#ipucu { color: #5B6B8C; font-size: 12px; font-weight: 500; }
    QPushButton#sure { background: white; color: #1E3A8A; border: 1px solid #C7D9FB; border-radius: 16px; padding: 7px 14px;
                       font-size: 12px; font-weight: 700; }
    QPushButton#sure:hover { background: #EEF4FF; }
    QPushButton#sure:checked { background: #1D4ED8; color: white; border: 1px solid #1D4ED8; }
    QFrame#onizleme { background: white; border: 1px solid #DCE6FA; border-radius: 12px; }
    QLabel#onizlemeBaslik { color: #0F2552; font-size: 14px; font-weight: 800; }
    QLabel#onizlemeMetin { color: #334155; font-size: 13px; font-weight: 500; }
    QLabel#onizlemeBos { color: #94A3B8; font-size: 13px; font-weight: 500; }
    QLabel#onizlemeEtiket { color: #7B8BAE; font-size: 11px; font-weight: 800; }
    QPushButton#vazgec { background: white; color: #1E3A8A; border: 1px solid #C7D9FB; border-radius: 10px; padding: 11px 22px;
                         font-size: 13px; font-weight: 700; }
    QPushButton#vazgec:hover { background: #EEF4FF; }
    QPushButton#kaydet { padding: 11px 26px; }
    QPushButton#kaydet:disabled { background: #B9C7E6; color: #EEF2FA; }
"""


class DuyuruDiyalogu(KaydirmaliDiyalog):
    """Başlık, metin ve (isteğe bağlı) son geçerlilik tarihi alıp sunucuya gönderir.

    Düzen: açıklama + kişisel bilgi uyarısı, alan adı üstte / sayaç sağda, hazır süre seçenekleri ("Süresiz / 1 gün / 1 hafta / 1 ay / Tarih seç"),
    yazdıkça güncellenen önizleme; başlık ve metin dolmadan ya da sınır aşılınca "Yayınla" pasif kalır. Enter tuşu yanlışlıkla yayınlamaz.
    """

    def __init__(self, api_url, token, parent=None):
        super().__init__(parent)
        self.api_url = api_url
        self.basliklar = {"Authorization": f"Bearer {token}"}
        self.setWindowTitle("Yeni Duyuru")
        self.setMinimumWidth(520)
        self.setStyleSheet(DUYURU_STIL)

        lay, alt_yerlesim = self.kaydirmali_kur(alt_kenar=(24, 12, 24, 16))      # alanlar kaydırılır; düğmeler altta sabit kalır
        lay.setContentsMargins(24, 22, 24, 14)
        lay.setSpacing(12)

        baslik = QLabel("Yeni duyuru")
        baslik.setObjectName("baslik")
        alt_baslik = QLabel("Giriş yapan herkesin ana panelinde görünür.")
        alt_baslik.setObjectName("altBaslik")
        lay.addWidget(baslik)
        lay.addWidget(alt_baslik)
        uyari = QLabel("Kişisel bilgi (danışan adı, telefon vb.) yazmayın.")
        uyari.setObjectName("uyari")
        uyari.setWordWrap(True)
        lay.addWidget(uyari)

        self.txt_baslik = QLineEdit()
        self.txt_baslik.setMaxLength(BASLIK_UZUNLUGU)
        self.txt_baslik.setPlaceholderText("Örn. Yarın sistem bakımı")
        self.txt_baslik.setMinimumHeight(40)
        self.lbl_baslik_sayac = QLabel()
        lay.addLayout(self._alan_satiri("Başlık", self.lbl_baslik_sayac))
        lay.addWidget(self.txt_baslik)

        self.txt_metin = QPlainTextEdit()
        self.txt_metin.setPlaceholderText("Duyuru metni")
        self.txt_metin.setFixedHeight(130)
        self.lbl_metin_sayac = QLabel()
        lay.addLayout(self._alan_satiri("Metin", self.lbl_metin_sayac))
        lay.addWidget(self.txt_metin)

        # ---- ne kadar süre görünsün
        sure_adi = QLabel("Ne kadar süre görünsün?")
        sure_adi.setObjectName("alanAdi")
        lay.addWidget(sure_adi)
        sure_satiri = QHBoxLayout()
        sure_satiri.setSpacing(8)
        self.sure_grubu = QButtonGroup(self)
        self.sure_grubu.setExclusive(True)
        self.sure_dugmeleri = []
        for sira, (etiket, gun) in enumerate(SURE_SECENEKLERI):
            dugme = QPushButton(etiket)
            dugme.setObjectName("sure")
            dugme.setCheckable(True)
            dugme.setCursor(Qt.PointingHandCursor)
            dugme.setAutoDefault(False)
            dugme.setProperty("gun", gun)
            self.sure_grubu.addButton(dugme, sira)
            self.sure_dugmeleri.append(dugme)
            sure_satiri.addWidget(dugme)
        sure_satiri.addStretch(1)
        self.sure_dugmeleri[0].setChecked(True)
        lay.addLayout(sure_satiri)
        self.tarih_bitis = QDateEdit(QDate.currentDate().addDays(7))
        self.tarih_bitis.setCalendarPopup(True)
        self.tarih_bitis.setDisplayFormat("dd.MM.yyyy")
        self.tarih_bitis.setMinimumDate(QDate.currentDate())
        self.tarih_bitis.setMinimumHeight(38)
        self.tarih_bitis.setMaximumWidth(170)
        self.tarih_bitis.hide()
        lay.addWidget(self.tarih_bitis)
        self.lbl_sure_ipucu = QLabel()
        self.lbl_sure_ipucu.setObjectName("ipucu")
        lay.addWidget(self.lbl_sure_ipucu)

        # ---- önizleme
        onizleme_etiketi = QLabel("ÖNİZLEME")
        onizleme_etiketi.setObjectName("onizlemeEtiket")
        lay.addWidget(onizleme_etiketi)
        self.onizleme = QFrame()
        self.onizleme.setObjectName("onizleme")
        kutu = QVBoxLayout(self.onizleme)
        kutu.setContentsMargins(14, 12, 14, 12)
        kutu.setSpacing(4)
        self.lbl_onizleme_baslik = QLabel()
        self.lbl_onizleme_baslik.setObjectName("onizlemeBaslik")
        self.lbl_onizleme_baslik.setWordWrap(True)
        self.lbl_onizleme_metin = QLabel()
        self.lbl_onizleme_metin.setWordWrap(True)
        kutu.addWidget(self.lbl_onizleme_baslik)
        kutu.addWidget(self.lbl_onizleme_metin)
        lay.addWidget(self.onizleme)

        # ---- düğmeler (altta sabit); Enter yanlışlıkla yayınlamasın diye varsayılan düğme yok
        satir = QHBoxLayout()
        satir.setSpacing(10)
        satir.addStretch(1)
        self.btn_vazgec = QPushButton("Vazgeç")
        self.btn_vazgec.setObjectName("vazgec")
        self.btn_vazgec.setCursor(Qt.PointingHandCursor)
        self.btn_vazgec.setAutoDefault(False)
        self.btn_vazgec.clicked.connect(self.reject)
        self.btn_yayinla = QPushButton("Yayınla")
        self.btn_yayinla.setObjectName("kaydet")
        self.btn_yayinla.setCursor(Qt.PointingHandCursor)
        self.btn_yayinla.setAutoDefault(False)
        self.btn_yayinla.clicked.connect(self.yayinla)
        satir.addWidget(self.btn_vazgec)
        satir.addWidget(self.btn_yayinla)
        alt_yerlesim.addLayout(satir)

        self.txt_baslik.textChanged.connect(self._guncelle)
        self.txt_metin.textChanged.connect(self._guncelle)
        self.sure_grubu.idClicked.connect(self._guncelle)
        self.tarih_bitis.dateChanged.connect(self._guncelle)
        self._guncelle()

    @staticmethod
    def _alan_satiri(ad, sayac):
        """"Başlık ............ 12 / 120" satırı: alan adı solda, karakter sayacı sağda."""
        satir = QHBoxLayout()
        etiket = QLabel(ad)
        etiket.setObjectName("alanAdi")
        sayac.setObjectName("sayac")
        satir.addWidget(etiket)
        satir.addStretch(1)
        satir.addWidget(sayac)
        return satir

    def son_gecerlilik(self):
        """Seçili süreye göre son geçerlilik tarihi (QDate) ya da süresizse None."""
        dugme = self.sure_grubu.checkedButton()
        gun = dugme.property("gun") if dugme is not None else None
        if gun is None:
            return None
        if gun == 0:
            return self.tarih_bitis.date()
        return QDate.currentDate().addDays(int(gun))

    def _guncelle(self, *_):
        """Sayaçlar, süre ipucu, önizleme ve "Yayınla" düğmesinin durumunu günceller."""
        baslik = self.txt_baslik.text().strip()
        metin = self.txt_metin.toPlainText().strip()
        self.lbl_baslik_sayac.setText(f"{len(self.txt_baslik.text())} / {BASLIK_UZUNLUGU}")
        asiri = len(self.txt_metin.toPlainText()) > METIN_UZUNLUGU
        self.lbl_metin_sayac.setText(f"{len(self.txt_metin.toPlainText())} / {METIN_UZUNLUGU}")
        self.lbl_metin_sayac.setObjectName("sayacAsiri" if asiri else "sayac")
        self.lbl_metin_sayac.style().unpolish(self.lbl_metin_sayac)
        self.lbl_metin_sayac.style().polish(self.lbl_metin_sayac)

        self.tarih_bitis.setVisible(self.sure_grubu.checkedId() == len(SURE_SECENEKLERI) - 1)
        bitis = self.son_gecerlilik()
        self.lbl_sure_ipucu.setText("Siz kaldırana kadar görünür." if bitis is None
                                    else f"{bitis.toString('dd.MM.yyyy')} tarihinden sonra otomatik kalkar.")

        self.lbl_onizleme_baslik.setText(baslik)
        self.lbl_onizleme_baslik.setVisible(bool(baslik))
        self.lbl_onizleme_metin.setObjectName("onizlemeMetin" if metin else "onizlemeBos")
        self.lbl_onizleme_metin.setText(metin or "Başlık ve metni yazdıkça duyuru burada böyle görünür.")
        self.lbl_onizleme_metin.style().unpolish(self.lbl_onizleme_metin)
        self.lbl_onizleme_metin.style().polish(self.lbl_onizleme_metin)

        self.btn_yayinla.setEnabled(bool(baslik) and bool(metin) and not asiri)

    def yayinla(self):
        baslik = self.txt_baslik.text().strip()
        metin = self.txt_metin.toPlainText().strip()
        if not baslik or not metin:
            QMessageBox.warning(self, "Eksik bilgi", "Başlık ve metin boş bırakılamaz.")
            return
        if len(metin) > METIN_UZUNLUGU:
            QMessageBox.warning(self, "Metin çok uzun", f"Metin en fazla {METIN_UZUNLUGU} karakter olabilir (şu an {len(metin)}).")
            return
        govde = {"baslik": baslik, "metin": metin, "son_gecerlilik_tarihi": None}
        bitis = self.son_gecerlilik()
        if bitis is not None:
            govde["son_gecerlilik_tarihi"] = bitis.toPython().isoformat()
        try:
            yanit = oturum_kontrollu_istek("POST", f"{self.api_url}/api/duyurular", json=govde, headers=self.basliklar, timeout=10)
            if oturum_hatasi_mi(yanit):
                return
            yanit.raise_for_status()
        except Exception as hata:
            QMessageBox.warning(self, "Duyuru yayınlanamadı", istek_hatasi_metni(hata, "Duyuru yayınlanamadı."))
            return
        self.accept()


def duyuru_kaldir(api_url, token, duyuru_id, parent=None):
    """Onay alıp duyuruyu kaldırır; kaldırıldıysa True."""
    cevap = QMessageBox.question(parent, "Duyuruyu kaldır", "Bu duyuru herkesin ana panelinden kaldırılsın mı?",
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
    if cevap != QMessageBox.Yes:
        return False
    try:
        yanit = oturum_kontrollu_istek("DELETE", f"{api_url}/api/duyurular/{int(duyuru_id)}",
                                       headers={"Authorization": f"Bearer {token}"}, timeout=10)
        if oturum_hatasi_mi(yanit):
            return False
        yanit.raise_for_status()
    except Exception as hata:
        QMessageBox.warning(parent, "Duyuru kaldırılamadı", istek_hatasi_metni(hata, "Duyuru kaldırılamadı."))
        return False
    return True
