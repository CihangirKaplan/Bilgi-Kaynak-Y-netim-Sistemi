from client.diyalog_tabani import KaydirmaliDiyalog
from PySide6.QtCore import QRegularExpression, Qt
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QVBoxLayout)
from client.api_yoneticisi import (
    hata_detayi_metni,
    istek_hatasi_metni,
    oturum_kontrollu_istek,
    oturum_hatasi_mi,
)
from client.bildirim_toast import basari_bildirimi
from client.k_personel_ekranlari import telefon_bicimle, telefon_normalle
from client.tablo_tasarimi import FORM_STIL

DANISMA_OGRENCISI_BILGISI = (
    "Danışma Masası öğrencileri bu pencereden eklenemez. Danışma Masası görevleri için öğrencinin giriş hesabı "
    "gerekir; öğrenciyi “Kullanıcı & Personel” sayfasından “Danışma Öğrencisi” rolüyle oluşturun."
)
TELEFON_IPUCU = "Başına 0 yazmanız gerekmez; yazdıkça biçimlenir."
TELEFON_HATASI = "Telefon numarası 10 haneli olmalıdır, başına 0 yazmanız gerekmez.\n(Örn: 555 123 45 67)"

OGRENCI_STIL = FORM_STIL + """
    QLabel#baslik { color: #0F2552; font-size: 19px; font-weight: 800; }
    QLabel#altBaslik { color: #5B6B8C; font-size: 12px; font-weight: 500; }
    QLabel#alanAdi { color: #1E3A8A; font-size: 12px; font-weight: 800; }
    QLabel#ipucu { color: #7B8BAE; font-size: 11px; font-weight: 500; }
    QLabel#ipucuHata { color: #B91C1C; font-size: 11px; font-weight: 700; }
    QLabel#ulkeKodu { background: #EAF0FA; color: #1E3A8A; border: 1px solid #C7D9FB; border-radius: 10px; padding: 9px 12px;
                      font-size: 13px; font-weight: 800; }
    QFrame#bilgiKutusu { background: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 12px; }
    QFrame#bilgiKutusu QLabel { background: transparent; color: #1E3A8A; font-size: 12px; font-weight: 600; border: none; }
    QFrame#bilgiKutusu QLabel#bilgiRozeti { background: #2563EB; color: white; border-radius: 10px; font-size: 12px; font-weight: 800; }
    QPushButton#baglanti { background: white; color: #1D4ED8; border: 1px solid #93C5FD; border-radius: 9px; padding: 8px 14px;
                           font-size: 12px; font-weight: 800; }
    QPushButton#baglanti:hover { background: #DBEAFE; }
    QPushButton#vazgec { background: white; color: #1E3A8A; border: 1px solid #C7D9FB; border-radius: 10px; padding: 11px 22px;
                         font-size: 13px; font-weight: 700; }
    QPushButton#vazgec:hover { background: #EEF4FF; }
    QPushButton#kaydet { padding: 11px 26px; }
    QPushButton#kaydet:disabled { background: #B9C7E6; color: #EEF2FA; }
"""


class OgrenciEkleDialog(KaydirmaliDiyalog):
    """Gönüllü ya da asistan öğrenci ekler. Telefon, "Kullanıcı & Personel" ekranındaki gibi yazdıkça "(555) 123 45 67" biçimine girer."""

    def __init__(self, api_url, token, parent=None, kullanici_sayfasi_acilabilir=False):
        super().__init__(parent)
        self.api_url = api_url
        self.token = token
        self.sayfa_istendi = False      # "Kullanıcı & Personel sayfasına git" düğmesine basıldı mı (pencereyi açan ekran bakar)
        self.setWindowTitle("Yeni Öğrenci Ekle")
        self.setMinimumWidth(500)
        self.setStyleSheet(OGRENCI_STIL)

        layout, alt_yerlesim = self.kaydirmali_kur(alt_kenar=(24, 12, 24, 16))      # alanlar kaydırılır; düğmeler altta sabit kalır
        layout.setContentsMargins(24, 22, 24, 14)
        layout.setSpacing(12)

        baslik = QLabel("Yeni öğrenci")
        baslik.setObjectName("baslik")
        alt_baslik = QLabel("Gönüllü ya da asistan öğrenci ekleyin. Yıldızlı (*) alanlar zorunludur.")
        alt_baslik.setObjectName("altBaslik")
        alt_baslik.setWordWrap(True)
        layout.addWidget(baslik)
        layout.addWidget(alt_baslik)

        # Form elemanları ve kısıtlamalar
        self.le_ad_soyad = QLineEdit()
        self.le_ad_soyad.setMaxLength(100)       # veritabanı: ogrenciler.ad_soyad VARCHAR(100)
        self.le_ad_soyad.setPlaceholderText("Örn. Ayşe Kaya")

        self.le_ogrenci_no = QLineEdit()
        self.le_ogrenci_no.setMaxLength(15)
        self.le_ogrenci_no.setValidator(QRegularExpressionValidator(QRegularExpression(r"[0-9]*")))
        self.le_ogrenci_no.setPlaceholderText("Yalnızca rakam")

        self.cb_tur = QComboBox()
        self.cb_tur.addItem("Gönüllü Öğrenci", "GONULLU")
        self.cb_tur.addItem("Asistan Öğrenci", "ASISTAN")

        self.le_telefon = QLineEdit()
        self.le_telefon.setMaxLength(15)         # "(555) 123 45 67" en uzun biçimdir
        self.le_telefon.setValidator(QRegularExpressionValidator(QRegularExpression(r"[0-9 ()]*")))
        self.le_telefon.setPlaceholderText("(555) 123 45 67")
        self.le_telefon.textEdited.connect(self._telefonu_bicimle)

        self.le_bolum = QLineEdit()
        self.le_bolum.setMaxLength(100)          # veritabanı: ogrenciler.bolum VARCHAR(100)
        self.le_bolum.setPlaceholderText("Örn. Psikoloji")
        self.le_sinif = QLineEdit()
        self.le_sinif.setMaxLength(20)           # veritabanı: ogrenciler.sinif VARCHAR(20)
        self.le_sinif.setPlaceholderText("Örn. 3")

        for alan in (self.le_ad_soyad, self.le_ogrenci_no, self.le_telefon, self.le_bolum, self.le_sinif):
            alan.setMinimumHeight(40)
        self.cb_tur.setMinimumHeight(40)

        izgara = QGridLayout()
        izgara.setHorizontalSpacing(14)
        izgara.setVerticalSpacing(10)
        izgara.addLayout(self._alan("Ad Soyad (*)", self.le_ad_soyad), 0, 0, 1, 2)
        izgara.addLayout(self._alan("Öğrenci No (*)", self.le_ogrenci_no), 1, 0)
        izgara.addLayout(self._alan("Öğrenci Türü (*)", self.cb_tur), 1, 1)
        telefon_satiri = QHBoxLayout()
        telefon_satiri.setSpacing(8)
        ulke_kodu = QLabel("+90")
        ulke_kodu.setObjectName("ulkeKodu")
        ulke_kodu.setAlignment(Qt.AlignCenter)
        telefon_satiri.addWidget(ulke_kodu)
        telefon_satiri.addWidget(self.le_telefon, 1)
        self.lbl_telefon_ipucu = QLabel(TELEFON_IPUCU)
        self.lbl_telefon_ipucu.setObjectName("ipucu")
        izgara.addLayout(self._alan("Telefon", telefon_satiri, self.lbl_telefon_ipucu), 2, 0, 1, 2)
        izgara.addLayout(self._alan("Bölüm", self.le_bolum), 3, 0)
        izgara.addLayout(self._alan("Sınıf", self.le_sinif), 3, 1)
        izgara.setColumnStretch(0, 1)
        izgara.setColumnStretch(1, 1)
        layout.addLayout(izgara)

        # Danışma Masası öğrencisi giriş hesabı gerektirdiği için buradan eklenmez; kullanıcıyı doğru sayfaya yönlendiririz.
        self.bilgi_kutusu = QFrame()
        self.bilgi_kutusu.setObjectName("bilgiKutusu")
        bilgi_duzeni = QVBoxLayout(self.bilgi_kutusu)
        bilgi_duzeni.setContentsMargins(14, 12, 14, 12)
        bilgi_duzeni.setSpacing(10)
        ust = QHBoxLayout()
        ust.setSpacing(10)
        rozet = QLabel("i")
        rozet.setObjectName("bilgiRozeti")
        rozet.setAlignment(Qt.AlignCenter)
        rozet.setFixedSize(20, 20)
        self.lbl_bilgi = QLabel(DANISMA_OGRENCISI_BILGISI)
        self.lbl_bilgi.setWordWrap(True)
        ust.addWidget(rozet, 0, Qt.AlignTop)
        ust.addWidget(self.lbl_bilgi, 1)
        bilgi_duzeni.addLayout(ust)
        self.btn_kullanici_sayfasi = QPushButton("Kullanıcı && Personel sayfasına git")   # düğmede tek & kısayol işaretidir, && yazılır
        self.btn_kullanici_sayfasi.setObjectName("baglanti")
        self.btn_kullanici_sayfasi.setCursor(Qt.PointingHandCursor)
        self.btn_kullanici_sayfasi.setAutoDefault(False)
        self.btn_kullanici_sayfasi.clicked.connect(self._kullanici_sayfasina_git)
        self.btn_kullanici_sayfasi.setVisible(bool(kullanici_sayfasi_acilabilir))    # sayfaya yetkisi yoksa düğme gösterilmez
        bilgi_duzeni.addWidget(self.btn_kullanici_sayfasi, 0, Qt.AlignLeft)
        layout.addWidget(self.bilgi_kutusu)

        # Düğmeler altta sabit; Enter yanlışlıkla kaydetmesin diye varsayılan düğme yok
        satir = QHBoxLayout()
        satir.setSpacing(10)
        satir.addStretch(1)
        self.btn_vazgec = QPushButton("Vazgeç")
        self.btn_vazgec.setObjectName("vazgec")
        self.btn_vazgec.setCursor(Qt.PointingHandCursor)
        self.btn_vazgec.setAutoDefault(False)
        self.btn_vazgec.clicked.connect(self.reject)
        self.btn_kaydet = QPushButton("Öğrenciyi Kaydet")
        self.btn_kaydet.setObjectName("kaydet")
        self.btn_kaydet.setCursor(Qt.PointingHandCursor)
        self.btn_kaydet.setAutoDefault(False)
        self.btn_kaydet.clicked.connect(self.kaydet_tiklandi)
        satir.addWidget(self.btn_vazgec)
        satir.addWidget(self.btn_kaydet)
        alt_yerlesim.addLayout(satir)

    @staticmethod
    def _alan(ad, alan, ipucu=None):
        """Alan adı üstte, alan altında (varsa ipucu en altta)."""
        kutu = QVBoxLayout()
        kutu.setSpacing(5)
        etiket = QLabel(ad)
        etiket.setObjectName("alanAdi")
        kutu.addWidget(etiket)
        if isinstance(alan, QHBoxLayout):
            kutu.addLayout(alan)
        else:
            kutu.addWidget(alan)
        if ipucu is not None:
            kutu.addWidget(ipucu)
        return kutu

    def _telefonu_bicimle(self, metin):
        """Yazarken "5551234567" -> "(555) 123 45 67"; başa yazılan 0 yok sayılır. Eksik/fazla hane anında kırmızı ipucuyla gösterilir."""
        bicimli = telefon_bicimle(metin)
        self.le_telefon.setText(bicimli)
        rakam = sum(c.isdigit() for c in bicimli)
        hata = 0 < rakam < 10
        self.lbl_telefon_ipucu.setText(f"{rakam} / 10 hane yazıldı." if hata else TELEFON_IPUCU)
        self.lbl_telefon_ipucu.setObjectName("ipucuHata" if hata else "ipucu")
        self.lbl_telefon_ipucu.style().unpolish(self.lbl_telefon_ipucu)
        self.lbl_telefon_ipucu.style().polish(self.lbl_telefon_ipucu)

    def _kullanici_sayfasina_git(self):
        """Pencereyi kapatır; sayfayı pencereyi açan ekran açar (sayfa_istendi işaretine bakarak)."""
        self.sayfa_istendi = True
        self.sorusuz_kapat()

    def kaydet_tiklandi(self):
        ad_soyad = self.le_ad_soyad.text().strip()
        ogrenci_no = self.le_ogrenci_no.text().strip()
        telefon = self.le_telefon.text().strip()

        # 1. Boş Alan Kontrolü
        if not ad_soyad or not ogrenci_no:
            QMessageBox.warning(self, "Uyarı", "Yıldızlı (*) alanların doldurulması zorunludur.")
            return

        # 2. Öğrenci Numarası Kontrolü (Sadece Rakam Olmalı)
        if not ogrenci_no.isdigit():
            QMessageBox.warning(self, "Uyarı", "Öğrenci numarası sadece rakamlardan oluşmalıdır. Harf giremezsiniz!")
            return

        # 3. Telefon Kontrolü: sunucu ve "Kullanıcı & Personel" ekranıyla aynı kural. 10 hane (başında 0 olmadan) ya da 11 hane (0 ile);
        #    yazım biçimi ("(555) 123 45 67", boşluklu, parantezli) fark etmez; kayıt her zaman 11 haneli gönderilir.
        if telefon:
            telefon = telefon_normalle(telefon)
            if len(telefon) != 11 or not telefon.startswith("0"):
                QMessageBox.warning(self, "Uyarı", TELEFON_HATASI)
                return

        # Her şey kurallara uygunsa veritabanı için paketi hazırla
        payload = {
            "ad_soyad": ad_soyad,
            "ogrenci_numarasi": ogrenci_no,
            "telefon": telefon,
            "tur": self.cb_tur.currentData(),
            "bolum": self.le_bolum.text().strip(),
            "sinif": self.le_sinif.text().strip()
        }

        self.btn_kaydet.setEnabled(False)                # istek sürerken çift tıklama ikinci kayıt göndermesin
        try:
            headers = {"Authorization": f"Bearer {self.token}"}
            res = oturum_kontrollu_istek("POST", f"{self.api_url}/api/ogrenci-ekle", json=payload, headers=headers)
            if oturum_hatasi_mi(res):
                return

            if res.status_code == 200:
                basari_bildirimi(self, "Öğrenci sisteme başarıyla eklendi!")
                self.accept()
            else:
                # Sunucunun açıklaması gösterilir (yinelenen numara, geçersiz alan, yetki...).
                QMessageBox.warning(self, "Hata", hata_detayi_metni(res, "Öğrenci kaydedilemedi."))
        except Exception as e:
            QMessageBox.critical(self, "Bağlantı Hatası", f"Sunucuya ulaşılamadı: {istek_hatasi_metni(e)}")
        finally:
            self.btn_kaydet.setEnabled(True)