"""Faaliyet birimleri yönetim penceresi: listele, ekle, yeniden adlandır, sil (liste yönetimi; form tabanı gerektirmez)."""

from client.api_yoneticisi import (
    hata_detayi_metni,
    istek_hatasi_metni,
    oturum_kontrollu_istek,
    oturum_hatasi_mi,
)
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QFrame,
    QTableWidgetItem, QHeaderView, QMessageBox, QLabel, QLineEdit
)
from PySide6.QtCore import Qt
from client.bildirim_toast import basari_bildirimi
from client.tablo_tasarimi import FORM_STIL, tablo_olustur

# Açık tema zorlanır: Windows koyu temasında yazılar/kutular okunmaz hale gelmesin.
BIRIM_STIL = FORM_STIL + """
QLabel#baslik { color: #0F2552; font-size: 19px; font-weight: 800; }
QLabel#altBaslik { color: #5B6B8C; font-size: 12px; font-weight: 500; }
QLabel#alanAdi { color: #1E3A8A; font-size: 13px; font-weight: 800; }
QLabel#ipucu { color: #5B6B8C; font-size: 12px; font-weight: 500; }
QLabel#bolumBasligi { color: #0F2552; font-size: 14px; font-weight: 800; }
QFrame#kart { background: white; border: 1px solid #DCE6FA; border-radius: 14px; }
QFrame#kart QLabel { background: transparent; }
QPushButton#birincil { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #1D4ED8, stop:1 #3B82F6); color: white; border: none;
                       border-radius: 10px; padding: 10px 20px; font-size: 13px; font-weight: 800; }
QPushButton#birincil:hover { background: #1E40AF; }
QPushButton#birincil:disabled { background: #B9C7E6; color: #EEF2FA; }
QPushButton#ikincil { background: white; color: #1E3A8A; border: 1px solid #C7D9FB; border-radius: 10px; padding: 10px 18px;
                      font-size: 13px; font-weight: 700; }
QPushButton#ikincil:hover { background: #EEF4FF; }
QPushButton#ikincil:disabled { color: #9AA9C7; background: #F3F6FC; }
QPushButton#tehlike { background: white; color: #B91C1C; border: 1px solid #FCA5A5; border-radius: 10px; padding: 10px 18px;
                      font-size: 13px; font-weight: 700; }
QPushButton#tehlike:hover { background: #FEF2F2; }
QPushButton#tehlike:disabled { color: #D8A9A9; background: #F8F3F3; border: 1px solid #EBD3D3; }
QPushButton#tehlikeOnay { background: #DC2626; color: white; border: none; border-radius: 10px; padding: 10px 20px;
                          font-size: 13px; font-weight: 800; }
QPushButton#tehlikeOnay:hover { background: #B91C1C; }
"""


def _dugme(metin, nesne_adi, tiklama=None):
    dugme = QPushButton(metin)
    dugme.setObjectName(nesne_adi)
    dugme.setAutoDefault(False)                 # Enter tuşu yanlışlıkla düğmeye basmasın
    dugme.setCursor(Qt.PointingHandCursor)
    if tiklama is not None:
        dugme.clicked.connect(tiklama)
    return dugme


class BirimYonetimDialog(QDialog):
    """Birimleri listeler; yeni birim ekler, seçili birimi yeniden adlandırır ya da siler.

    Düzen: başlık + açıklama, temiz liste (satıra çift tıklayınca ad düzenlenir), altta "Yeni birim ekle" kartı. Ad alanında Enter
    eklemeyi tetikler; silmeden önce onay istenir.
    """

    def __init__(self, api_url, token, parent=None):
        super().__init__(parent)
        self.api_url = api_url
        self.token = token

        self.setWindowTitle("Faaliyet Birimleri Yönetimi")
        self.setMinimumSize(520, 560)
        self.setStyleSheet(BIRIM_STIL)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(12)

        baslik = QLabel("Faaliyet birimleri")
        baslik.setObjectName("baslik")
        aciklama = QLabel("Faaliyet kaydında miktarın yanında görünen ölçü birimleri (örn. SAAT, KİŞİ).")
        aciklama.setObjectName("altBaslik")
        aciklama.setWordWrap(True)
        layout.addWidget(baslik)
        layout.addWidget(aciklama)

        liste_satiri = QHBoxLayout()
        liste_baslik = QLabel("Kayıtlı birimler")
        liste_baslik.setObjectName("bolumBasligi")
        self.lbl_adet = QLabel("")
        self.lbl_adet.setObjectName("ipucu")
        liste_satiri.addWidget(liste_baslik)
        liste_satiri.addWidget(self.lbl_adet)
        liste_satiri.addStretch(1)
        self.btn_duzenle = _dugme("Adı değiştir", "ikincil", self.birim_duzenle)
        self.btn_duzenle.setToolTip("Listeden bir birim seçin (çift tıklamak da adı değiştirmeyi açar).")
        self.btn_sil = _dugme("Sil", "tehlike", self.birim_sil)
        self.btn_sil.setToolTip("Listeden bir birim seçin. Kayıtlarda kullanılan birimler silinemez.")
        liste_satiri.addWidget(self.btn_duzenle)
        liste_satiri.addWidget(self.btn_sil)
        layout.addLayout(liste_satiri)

        self.tablo = tablo_olustur(["ID", "Birim Adı"])
        self.tablo.setMinimumHeight(220)
        ust = self.tablo.horizontalHeader()
        ust.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        ust.setSectionResizeMode(1, QHeaderView.Stretch)
        self.tablo.cellDoubleClicked.connect(lambda *_: self.birim_duzenle())
        self.tablo.itemSelectionChanged.connect(self._secime_gore_dugmeler)
        layout.addWidget(self.tablo, 1)

        kart = QFrame()
        kart.setObjectName("kart")
        kart_lay = QVBoxLayout(kart)
        kart_lay.setContentsMargins(16, 14, 16, 14)
        kart_lay.setSpacing(8)
        kart_baslik = QLabel("Yeni birim ekle")
        kart_baslik.setObjectName("bolumBasligi")
        kart_lay.addWidget(kart_baslik)
        satir = QHBoxLayout()
        satir.setSpacing(10)
        self.txt_yeni_ad = QLineEdit()
        self.txt_yeni_ad.setMaxLength(50)
        self.txt_yeni_ad.setMinimumHeight(40)
        self.txt_yeni_ad.setPlaceholderText("Örn. SAAT, KİŞİ, ADET")
        self.txt_yeni_ad.returnPressed.connect(self.birim_ekle)
        self.btn_ekle = _dugme("Ekle", "birincil", self.birim_ekle)
        satir.addWidget(self.txt_yeni_ad, 1)
        satir.addWidget(self.btn_ekle)
        kart_lay.addLayout(satir)
        layout.addWidget(kart)

        alt = QHBoxLayout()
        alt.addStretch(1)
        alt.addWidget(_dugme("Kapat", "ikincil", self.accept))
        layout.addLayout(alt)

        self._secime_gore_dugmeler()
        self.verileri_yukle()

    def _secime_gore_dugmeler(self):
        """Adı değiştir / Sil düğmeleri yalnız bir birim seçiliyken tıklanabilir."""
        secili = bool(self.tablo.selectionModel().selectedRows())
        self.btn_duzenle.setEnabled(secili)
        self.btn_sil.setEnabled(secili)

    def verileri_yukle(self):
        self.tablo.setRowCount(0)
        headers = {"Authorization": f"Bearer {self.token}"}
        try:
            res = oturum_kontrollu_istek("GET", f"{self.api_url}/api/faaliyet-birimleri", headers=headers)
            if oturum_hatasi_mi(res):
                return
            if res.status_code == 200:
                birimler = res.json()
                self.tablo.setRowCount(len(birimler))
                self.lbl_adet.setText(f"({len(birimler)})")
                self._secime_gore_dugmeler()
                for i, b in enumerate(birimler):
                    item_id = QTableWidgetItem(str(b["id"]))
                    item_id.setTextAlignment(Qt.AlignCenter)
                    item_ad = QTableWidgetItem(b["ad"])
                    self.tablo.setItem(i, 0, item_id)
                    self.tablo.setItem(i, 1, item_ad)
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Veriler yüklenemedi: {istek_hatasi_metni(e)}")

    def birim_ekle(self):
        yeni_ad = self.txt_yeni_ad.text().strip()
        if not yeni_ad:
            QMessageBox.warning(self, "Eksik Bilgi", "Birim adı boş olamaz.")
            return
        headers = {"Authorization": f"Bearer {self.token}"}
        payload = {"birim_adi": yeni_ad}
        self.btn_ekle.setEnabled(False)
        try:
            res = oturum_kontrollu_istek("POST", f"{self.api_url}/api/faaliyet-birimleri", json=payload, headers=headers)
            if oturum_hatasi_mi(res):
                return
            if res.status_code == 200:
                basari_bildirimi(self, "Yeni birim eklendi.")
                self.txt_yeni_ad.clear()
                self.verileri_yukle()
            else:
                QMessageBox.warning(self, "Hata", hata_detayi_metni(res, "Eklenemedi."))
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Bağlantı hatası: {istek_hatasi_metni(e)}")
        finally:
            self.btn_ekle.setEnabled(True)

    def _ad_sor(self, eski_ad):
        """Yeniden adlandırma penceresi; (yeni ad, onaylandı mı) döndürür."""
        pencere = QDialog(self)
        pencere.setWindowTitle("Birim Adını Değiştir")
        pencere.setMinimumWidth(420)
        pencere.setStyleSheet(BIRIM_STIL)
        lay = QVBoxLayout(pencere)
        lay.setContentsMargins(24, 22, 24, 18)
        lay.setSpacing(10)
        baslik = QLabel("Birim adını değiştir")
        baslik.setObjectName("baslik")
        ipucu = QLabel("Değişiklik, bu birimi kullanan tüm kayıtlarda görünür.")
        ipucu.setObjectName("altBaslik")
        ipucu.setWordWrap(True)
        etiket = QLabel("Yeni ad")
        etiket.setObjectName("alanAdi")
        alan = QLineEdit(eski_ad)
        alan.setMaxLength(50)
        alan.setMinimumHeight(40)
        alan.selectAll()
        alan.returnPressed.connect(pencere.accept)
        butonlar = QHBoxLayout()
        butonlar.setSpacing(10)
        butonlar.addStretch(1)
        butonlar.addWidget(_dugme("Vazgeç", "ikincil", pencere.reject))
        butonlar.addWidget(_dugme("Kaydet", "birincil", pencere.accept))
        for parca in (baslik, ipucu, etiket, alan):
            lay.addWidget(parca)
        lay.addSpacing(6)
        lay.addLayout(butonlar)
        onay = pencere.exec() == QDialog.Accepted
        return alan.text(), onay

    def birim_duzenle(self):
        secili = self.tablo.selectionModel().selectedRows()

        if not secili:
            QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen adını değiştirmek istediğiniz birimi listeden seçin.")
            return

        satir = secili[0].row()
        birim_id = int(self.tablo.item(satir, 0).text())
        eski_ad = self.tablo.item(satir, 1).text()

        yeni_ad, ok = self._ad_sor(eski_ad)

        if ok and yeni_ad.strip() and yeni_ad.strip() != eski_ad:
            headers = {"Authorization": f"Bearer {self.token}"}
            payload = {"birim_adi": yeni_ad.strip()}
            try:
                res = oturum_kontrollu_istek("PUT", f"{self.api_url}/api/faaliyet-birimleri/{birim_id}", json=payload, headers=headers)
                if oturum_hatasi_mi(res):
                    return
                if res.status_code == 200:
                    basari_bildirimi(self, "Birim adı güncellendi.")
                    self.verileri_yukle()
                else:
                    QMessageBox.warning(self, "Hata", hata_detayi_metni(res, "Güncellenemedi."))
            except Exception as e:
                QMessageBox.critical(self, "Hata", f"Bağlantı hatası: {istek_hatasi_metni(e)}")

    def birim_sil(self):
        secili = self.tablo.selectionModel().selectedRows()
        if not secili:
            QMessageBox.warning(self, "Seçim Yapılmadı", "Lütfen silmek istediğiniz birimi tablodan seçin!")
            return

        satir = secili[0].row()
        birim_id = int(self.tablo.item(satir, 0).text())
        birim_adi = self.tablo.item(satir, 1).text()

        # Silme onayı: açık temada, kırmızı onay düğmesiyle; varsayılan düğme "Vazgeç"tir.
        soru = QMessageBox(self)
        soru.setWindowTitle("Silme Onayı")
        soru.setIcon(QMessageBox.Question)
        soru.setText(f"'{birim_adi}' birimi silinsin mi?")
        soru.setInformativeText("Bu işlem geri alınamaz.")
        soru.setStyleSheet(BIRIM_STIL)
        evet = soru.addButton("Evet, sil", QMessageBox.YesRole)
        evet.setObjectName("tehlikeOnay")
        vazgec = soru.addButton("Vazgeç", QMessageBox.NoRole)
        vazgec.setObjectName("ikincil")
        soru.setDefaultButton(vazgec)
        soru.exec()
        cevap = QMessageBox.Yes if soru.clickedButton() is evet else QMessageBox.No


        if cevap == QMessageBox.Yes:
            headers = {"Authorization": f"Bearer {self.token}"}
            try:
                res = oturum_kontrollu_istek("DELETE", f"{self.api_url}/api/faaliyet-birimleri/{birim_id}", headers=headers)
                if oturum_hatasi_mi(res):
                    return
                if res.status_code == 200:
                    basari_bildirimi(self, "Birim silindi.")
                    self.verileri_yukle()
                else:
                    QMessageBox.warning(self, "Kritik Uyarı", hata_detayi_metni(res, "Silinemedi."))
            except Exception as e:
                QMessageBox.critical(self, "Hata", f"Bağlantı hatası: {istek_hatasi_metni(e)}")