"""Faaliyet türleri yönetim penceresi: listele, ekle, düzenle (liste yönetimi; form tabanı gerektirmez)."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFrame,
    QLabel, QPushButton, QTableWidgetItem,
    QHeaderView, QMessageBox,
    QLineEdit, QSpinBox
)

from client.api_yoneticisi import (
    oturum_kontrollu_istek,
    oturum_hatasi_mi
)
from client.bildirim_toast import basari_bildirimi
from client.tablo_tasarimi import FORM_STIL, tablo_olustur


# Sunucudaki FAALIYET_PUANI_EN_FAZLA ile aynı olmalıdır (puan x miktar çarpımı veritabanı sınırını aşmasın).
FAALIYET_PUANI_EN_FAZLA = 10_000

# Açık tema zorlanır: Windows koyu temasında yazılar/kutular okunmaz hale gelmesin.
STIL = FORM_STIL + """
QSpinBox { background: white; color: #0F2552; border: 1px solid #C7D9FB; border-radius: 10px; padding: 0px 12px;
           font-size: 13px; font-weight: 700; }
QSpinBox:focus { border: 2px solid #3B82F6; }
QSpinBox::up-button, QSpinBox::down-button { width: 0px; height: 0px; border: none; }
QSpinBox QLineEdit { background: transparent; color: #0F2552; border: none; padding: 0; }
QLabel#baslik { color: #0F2552; font-size: 19px; font-weight: 800; }
QLabel#altBaslik { color: #5B6B8C; font-size: 12px; font-weight: 500; }
QLabel#alanAdi { color: #1E3A8A; font-size: 13px; font-weight: 800; }
QLabel#ipucu { color: #5B6B8C; font-size: 12px; font-weight: 500; }
QLabel#bolumBasligi { color: #0F2552; font-size: 14px; font-weight: 800; }
QLabel#bosListe { color: #94A3B8; font-size: 13px; font-weight: 500; }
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
"""


def puan_kutusu(deger=0):
    """Puan için sayı kutusu (okları gizli; Windows'ta bozuk çiziliyordu). Üst sınır sunucuyla aynıdır."""
    kutu = QSpinBox()
    kutu.setRange(0, FAALIYET_PUANI_EN_FAZLA)
    kutu.setValue(deger)
    kutu.setMinimumHeight(40)
    kutu.setAlignment(Qt.AlignCenter)
    kutu.setToolTip(f"0 - {FAALIYET_PUANI_EN_FAZLA:,}".replace(",", "."))
    return kutu


def alan(ad, kutu):
    """Alan adı üstte, giriş kutusu altta."""
    lay = QVBoxLayout()
    lay.setSpacing(4)
    etiket = QLabel(ad)
    etiket.setObjectName("alanAdi")
    lay.addWidget(etiket)
    lay.addWidget(kutu)
    return lay


class FaaliyetTurleriDialog(QDialog):
    """Faaliyet türlerini listeler; yeni tür ekler, seçili türün adını/puanını düzenler.

    Düzen: başlık + açıklama, temiz liste (satıra çift tıklayınca düzenleme açılır), altta "Yeni faaliyet türü" kartı. Enter tuşu
    yanlışlıkla kayıt eklemez; ad alanında Enter eklemeyi tetikler.
    """

    def __init__(self, api_url, token, parent=None):
        super().__init__(parent)

        self.api_url = api_url
        self.token = token

        self.setWindowTitle("Faaliyet Türleri Yönetimi")
        self.setMinimumSize(640, 640)
        self.setStyleSheet(STIL)

        ana = QVBoxLayout(self)
        ana.setContentsMargins(24, 22, 24, 18)
        ana.setSpacing(12)

        baslik = QLabel("Faaliyet türleri ve puanları")
        baslik.setObjectName("baslik")
        aciklama = QLabel("Her faaliyet türünün puanı, kayıttaki miktarla çarpılarak öğrencinin puanına eklenir.")
        aciklama.setObjectName("altBaslik")
        aciklama.setWordWrap(True)
        ana.addWidget(baslik)
        ana.addWidget(aciklama)

        liste_baslik_satiri = QHBoxLayout()
        liste_baslik = QLabel("Kayıtlı türler")
        liste_baslik.setObjectName("bolumBasligi")
        self.lbl_adet = QLabel("")
        self.lbl_adet.setObjectName("ipucu")
        liste_baslik_satiri.addWidget(liste_baslik)
        liste_baslik_satiri.addWidget(self.lbl_adet)
        liste_baslik_satiri.addStretch(1)
        self.duzenle_btn = QPushButton("Seçili türü düzenle")
        self.duzenle_btn.setObjectName("ikincil")
        self.duzenle_btn.setAutoDefault(False)
        self.duzenle_btn.setCursor(Qt.PointingHandCursor)
        self.duzenle_btn.setToolTip("Listeden bir tür seçin (çift tıklamak da düzenlemeyi açar).")
        self.duzenle_btn.clicked.connect(self.faaliyet_duzenle)
        liste_baslik_satiri.addWidget(self.duzenle_btn)
        ana.addLayout(liste_baslik_satiri)

        self.tablo = tablo_olustur(["ID", "Faaliyet Türü", "Puan"])
        self.tablo.setMinimumHeight(250)
        ust = self.tablo.horizontalHeader()
        ust.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        ust.setSectionResizeMode(1, QHeaderView.Stretch)
        ust.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tablo.cellDoubleClicked.connect(lambda *_: self.faaliyet_duzenle())
        self.tablo.itemSelectionChanged.connect(self._secime_gore_dugme)
        ana.addWidget(self.tablo, 1)

        kart = QFrame()
        kart.setObjectName("kart")
        kart_lay = QVBoxLayout(kart)
        kart_lay.setContentsMargins(16, 14, 16, 14)
        kart_lay.setSpacing(10)
        form_baslik = QLabel("Yeni faaliyet türü ekle")
        form_baslik.setObjectName("bolumBasligi")
        kart_lay.addWidget(form_baslik)

        self.ad = QLineEdit()
        self.ad.setMaxLength(100)
        self.ad.setMinimumHeight(40)
        self.ad.setPlaceholderText("Örn. Seminer katılımı")
        self.ad.returnPressed.connect(self.faaliyet_ekle)

        self.puan = puan_kutusu(0)
        self.puan.setMinimumWidth(110)

        satir = QHBoxLayout()
        satir.setSpacing(12)
        satir.addLayout(alan("Faaliyet adı", self.ad), 4)
        satir.addLayout(alan("Puan", self.puan), 1)
        kart_lay.addLayout(satir)

        self.ekle_btn = QPushButton("Ekle")
        self.ekle_btn.setObjectName("birincil")
        self.ekle_btn.setAutoDefault(False)
        self.ekle_btn.setCursor(Qt.PointingHandCursor)
        self.ekle_btn.clicked.connect(self.faaliyet_ekle)
        kart_lay.addWidget(self.ekle_btn, 0, Qt.AlignRight)
        ana.addWidget(kart)

        alt = QHBoxLayout()
        alt.addStretch(1)
        kapat_btn = QPushButton("Kapat")
        kapat_btn.setObjectName("ikincil")
        kapat_btn.setAutoDefault(False)
        kapat_btn.setCursor(Qt.PointingHandCursor)
        kapat_btn.clicked.connect(self.accept)
        alt.addWidget(kapat_btn)
        ana.addLayout(alt)

        self._secime_gore_dugme()
        self.verileri_yukle()

    def _secime_gore_dugme(self):
        """Düzenle düğmesi yalnız bir tür seçiliyken tıklanabilir."""
        self.duzenle_btn.setEnabled(bool(self.tablo.selectionModel().selectedRows()))

    def _istek(self, metot, yol, **kwargs):
        headers = {
            "Authorization": f"Bearer {self.token}"
        }

        try:
            cevap = oturum_kontrollu_istek(
                metot,
                f"{self.api_url}{yol}",
                headers=headers,
                timeout=10,
                **kwargs
            )

            if oturum_hatasi_mi(cevap):
                return None

            return cevap

        except Exception:
            QMessageBox.warning(
                self,
                "Bağlantı Hatası",
                "Sunucuya bağlanılamadı."
            )
            return None

    def verileri_yukle(self):
        cevap = self._istek(
            "GET",
            "/api/faaliyetler"
        )

        if cevap is None:
            return

        if cevap.status_code != 200:
            QMessageBox.warning(
                self,
                "Hata",
                "Faaliyet türleri yüklenemedi."
            )
            return

        faaliyetler = cevap.json()

        self.tablo.setRowCount(len(faaliyetler))
        self.lbl_adet.setText(f"({len(faaliyetler)})")
        self._secime_gore_dugme()

        for satir, faaliyet in enumerate(faaliyetler):
            alanlar = [
                str(faaliyet["id"]),
                faaliyet["ad"],
                str(faaliyet["puan"])
            ]

            for sutun, deger in enumerate(alanlar):
                item = QTableWidgetItem(deger)

                if sutun != 1:
                    item.setTextAlignment(Qt.AlignCenter)

                self.tablo.setItem(
                    satir, sutun, item
                )

    def faaliyet_ekle(self):
        ad = self.ad.text().strip()
        puan = self.puan.value()

        if not ad:
            QMessageBox.warning(
                self,
                "Eksik Bilgi",
                "Faaliyet adı boş olamaz."
            )
            return

        self.ekle_btn.setEnabled(False)

        try:
            cevap = self._istek(
                "POST",
                "/api/faaliyetler",
                json={
                    "faaliyet_adi": ad,
                    "puan": puan
                }
            )

            if cevap is None:
                return

            if cevap.status_code == 201:
                basari_bildirimi(self, "Yeni faaliyet türü eklendi.")

                self.ad.clear()
                self.puan.setValue(0)
                self.verileri_yukle()

            else:
                try:
                    mesaj = cevap.json().get(
                        "detail",
                        "Faaliyet türü eklenemedi."
                    )
                except ValueError:
                    mesaj = "Faaliyet türü eklenemedi."

                QMessageBox.warning(
                    self,
                    "Hata",
                    str(mesaj)
                )

        finally:
            self.ekle_btn.setEnabled(True)


    def faaliyet_duzenle(self):
        secili = self.tablo.selectionModel().selectedRows()

        if not secili:
            QMessageBox.warning(
                self,
                "Faaliyet Seç",
                "Lütfen düzenlemek istediğiniz faaliyet türünü seçin."
            )
            return

        satir = secili[0].row()

        faaliyet_id = int(self.tablo.item(satir, 0).text())
        eski_ad = self.tablo.item(satir, 1).text()
        eski_puan = int(self.tablo.item(satir, 2).text())

        pencere = QDialog(self)
        pencere.setWindowTitle("Faaliyet Türünü Düzenle")
        pencere.setMinimumWidth(440)
        pencere.setStyleSheet(STIL)

        ana = QVBoxLayout(pencere)
        ana.setContentsMargins(24, 22, 24, 18)
        ana.setSpacing(12)

        baslik = QLabel("Faaliyet türünü düzenle")
        baslik.setObjectName("baslik")
        ana.addWidget(baslik)
        ipucu = QLabel("Puanı değiştirirseniz geçmiş kayıtların da güncellenip güncellenmeyeceğini soracağız.")
        ipucu.setObjectName("altBaslik")
        ipucu.setWordWrap(True)
        ana.addWidget(ipucu)

        ad_alani = QLineEdit(eski_ad)
        ad_alani.setMaxLength(100)
        ad_alani.setMinimumHeight(40)
        puan_alani = puan_kutusu(eski_puan)

        satir = QHBoxLayout()
        satir.setSpacing(12)
        satir.addLayout(alan("Faaliyet adı", ad_alani), 4)
        satir.addLayout(alan("Puan", puan_alani), 1)
        ana.addLayout(satir)

        vazgec_btn = QPushButton("Vazgeç")
        vazgec_btn.setObjectName("ikincil")
        vazgec_btn.setAutoDefault(False)
        vazgec_btn.setCursor(Qt.PointingHandCursor)
        vazgec_btn.clicked.connect(pencere.reject)
        kaydet_btn = QPushButton("Kaydet")
        kaydet_btn.setObjectName("birincil")
        kaydet_btn.setAutoDefault(False)
        kaydet_btn.setCursor(Qt.PointingHandCursor)
        butonlar = QHBoxLayout()
        butonlar.setSpacing(10)
        butonlar.addStretch(1)
        butonlar.addWidget(vazgec_btn)
        butonlar.addWidget(kaydet_btn)
        ana.addLayout(butonlar)

        def kaydet():
            yeni_ad = ad_alani.text().strip()
            yeni_puan = puan_alani.value()

            if not yeni_ad:
                QMessageBox.warning(
                    pencere,
                    "Eksik Bilgi",
                    "Faaliyet adı boş olamaz."
                )
                return

            if yeni_ad == eski_ad and yeni_puan == eski_puan:
                pencere.reject()
                return

            gecmisi_guncelle = False

            if yeni_puan != eski_puan:
                soru = QMessageBox(pencere)
                soru.setWindowTitle(
                    "Geçmiş Faaliyet Puanları"
                )
                soru.setIcon(QMessageBox.Question)
                soru.setText(
                    f"{eski_ad} faaliyetinin puanı "
                    f"{eski_puan} → {yeni_puan} "
                    "olarak değiştirilecek."
                )
                soru.setInformativeText(
                    "Bu değişiklik geçmiş öğrenci "
                    "faaliyet kayıtlarını da etkilesin mi?\n\n"
                    "Geçmiş Puanları Güncelle: "
                    "Eski kayıtların puanları da "
                    "yeni değere çevrilir.\n\n"
                    "Geçmiş Puanları Koru: "
                    "Eski kayıtlar aynı kalır, "
                    "yeni kayıtlar yeni puanı kullanır."
                )

                guncelle_btn = soru.addButton(
                    "Geçmiş Puanları Güncelle",
                    QMessageBox.ActionRole
                )

                koru_btn = soru.addButton(
                    "Geçmiş Puanları Koru",
                    QMessageBox.ActionRole
                )

                vazgec_btn = soru.addButton(
                    "Vazgeç",
                    QMessageBox.RejectRole
                )

                soru.setDefaultButton(vazgec_btn)
                soru.exec()

                secim = soru.clickedButton()

                if secim == guncelle_btn:
                    gecmisi_guncelle = True
                elif secim == koru_btn:
                    gecmisi_guncelle = False
                else:
                    return

            kaydet_btn.setEnabled(False)

            try:
                cevap = self._istek(
                    "PUT",
                    f"/api/faaliyetler/{faaliyet_id}",
                    json={
                        "faaliyet_adi": yeni_ad,
                        "puan": yeni_puan,
                        "gecmis_puanlari_guncelle": gecmisi_guncelle
                    }
                )

                if cevap is None:
                    return

                if cevap.status_code == 200:
                    pencere.accept()
                    self.verileri_yukle()

                    basari_bildirimi(self, "Faaliyet türü başarıyla güncellendi.")
                else:
                    try:
                        mesaj = cevap.json().get(
                            "detail",
                            "Faaliyet türü güncellenemedi."
                        )
                    except ValueError:
                        mesaj = "Faaliyet türü güncellenemedi."

                    QMessageBox.warning(
                        pencere,
                        "Hata",
                        str(mesaj)
                    )

            finally:
                kaydet_btn.setEnabled(True)

        kaydet_btn.clicked.connect(kaydet)
        ad_alani.returnPressed.connect(kaydet)

        pencere.exec()
