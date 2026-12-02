from client.diyalog_tabani import KaydirmaliDiyalog
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QComboBox,
                               QLabel, QLineEdit, QPushButton, QMessageBox, 
                               QGraphicsDropShadowEffect,QCheckBox, QScrollArea, 
                               QWidget)
from PySide6.QtCore import Qt, QPropertyAnimation, Property, QRect, QRectF
import requests
from PySide6.QtGui import QColor, QPainter, QPen
from client.api_yoneticisi import hata_detayi_metni, oturum_hatasi_mi, oturum_kontrollu_istek
from client.bildirim_toast import basari_bildirimi

import client.izin_bagimliliklari as izin_bagimliliklari
import client.onay_kutusu as onay_kutusu
from client.onay_kutusu import onay_sor

BAGLANTI_HATASI_METNI = (
    "Sunucuya ulaşılamadı. Sunucunun açık olduğunu ve ağ bağlantınızı kontrol edip tekrar deneyin."
)


def enter_ile_kaydet(btn_kaydet, btn_iptal):
    """Pencerede Enter tuşu Kaydet'e basar. (Varsayılan düğme belirtilmezse Qt ilk düğmeye, yani İptal'e basar
    ve yazılan bilgi kaybolur.)"""
    btn_iptal.setAutoDefault(False)
    btn_iptal.setDefault(False)
    btn_kaydet.setAutoDefault(True)
    btn_kaydet.setDefault(True)


class OkluAcilirKutu(QComboBox):
    """Sağında aşağı ok çizilen açılır kutu: stil sayfası oku gizlediği için kutu düz metin alanı gibi görünüyordu."""

    def paintEvent(self, olay):
        super().paintEvent(olay)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        kalem = QPen(QColor("#64748B"))
        kalem.setWidthF(2.0)
        p.setPen(kalem)
        x = self.width() - 22
        y = self.height() / 2 - 2
        p.drawLine(x - 5, y, x, y + 5)
        p.drawLine(x, y + 5, x + 5, y)
        p.end()


def _izin_rollerini_degistir(ebeveyn, api_url, token, matris_verisi, degisiklikler, ekle):
    """Her izin kodu için rol listesini günceller: ekle=True ise rollere eklenir, False ise rollerden çıkarılır.

    Sunucu her izin için tam rol listesini bekler: mevcut roller (±) değişiklik + ADMIN (ADMIN her zaman korunur). Bir istek başarısız
    olursa durur, kullanıcıya nedenini söyler ve False döner. degisiklikler: {izin kodu: {rol_id, ...}}."""
    izinler = {i["izin_adi"]: i for i in matris_verisi.get("izinler", [])}
    harita = matris_verisi.get("rol_izin_map", {})
    adminler = {
        int(r["rol_id"]) for r in matris_verisi.get("roller", [])
        if str(r.get("rol_adi", "")).strip().upper() == "ADMIN"
    }
    headers = {"Authorization": f"Bearer {token}"}
    for kod, roller in degisiklikler.items():
        izin = izinler.get(kod)
        if not izin:
            continue                                           # sistemde tanımsız izin değiştirilemez
        mevcut = {int(rid) for rid, idler in harita.items() if izin["izin_id"] in idler}
        roller = {int(r) for r in roller}
        yeni = (mevcut | roller) if ekle else (mevcut - roller)
        payload = {
            "gorunen_ad": izin.get("gorunen_ad") or izin["izin_adi"],
            "verilen_rol_idleri": sorted(yeni | adminler),
        }
        try:
            yanit = oturum_kontrollu_istek("PUT", f"{api_url}/api/izinler/{izin['izin_id']}", json=payload, headers=headers, timeout=15)
        except requests.RequestException:
            QMessageBox.critical(ebeveyn, "Bağlantı Hatası", BAGLANTI_HATASI_METNI)
            return False
        if oturum_hatasi_mi(yanit):
            return False
        if yanit.status_code != 200:
            QMessageBox.warning(ebeveyn, "Bağlı İzin Değiştirilemedi",
                                hata_detayi_metni(yanit, f"'{payload['gorunen_ad']}' izni güncellenemedi; asıl izin kaydedilmedi."))
            return False
    return True


def izinleri_ekle(ebeveyn, api_url, token, matris_verisi, eklemeler):
    """eklemeler: {izin kodu: {rol_id}} (mevcut roller korunur). Hepsi eklenirse True."""
    return _izin_rollerini_degistir(ebeveyn, api_url, token, matris_verisi, eklemeler, True)


def izinleri_cikar(ebeveyn, api_url, token, matris_verisi, cikarmalar):
    """cikarmalar: {izin kodu: {rol_id}} (ADMIN'den hiçbir zaman çıkarılmaz). Hepsi çıkarılırsa True."""
    return _izin_rollerini_degistir(ebeveyn, api_url, token, matris_verisi, cikarmalar, False)


class RolOlusturDialog(QDialog):
    def __init__(self, api_url, token, ebeveyn=None):
        super().__init__(ebeveyn)
        self.api_url = api_url
        self.token = token
        self.setWindowTitle("TKYS — Yeni Rol Oluştur")
        self.setFixedSize(400, 260)
        self.setStyleSheet("QDialog { background-color: #F8FAFC; }")
        self.arayuzu_olustur()

    def arayuzu_olustur(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)
        
        # --- ÜST BAŞLIK KARTI ---
        baslik_layout = QHBoxLayout()
        
        ikon = QLabel("🛡️")
        ikon.setStyleSheet("font-size: 24px; background: #DBEAFE; border-radius: 12px; padding: 8px;")
        ikon.setAlignment(Qt.AlignCenter)
        
        baslik_metin = QVBoxLayout()
        baslik_metin.setSpacing(2)
        ana_baslik = QLabel("Yeni Rol Oluştur")
        ana_baslik.setStyleSheet("font-size: 18px; font-weight: 900; color: #0A1F5C;")
        alt_baslik = QLabel("Sisteme yeni bir yetki grubu tanımlayın")
        alt_baslik.setStyleSheet("font-size: 12px; color: #6B7FA8;")
        
        baslik_metin.addWidget(ana_baslik)
        baslik_metin.addWidget(alt_baslik)
        
        baslik_layout.addWidget(ikon)
        baslik_layout.addLayout(baslik_metin)
        baslik_layout.addStretch()
        layout.addLayout(baslik_layout)

        # --- FORM ALANI ---
        form_layout = QVBoxLayout()
        form_layout.setSpacing(6)
        
        lbl_rol = QLabel("ROL ADI")
        lbl_rol.setStyleSheet("font-size: 11px; font-weight: 800; color: #8A9BC0; letter-spacing: 1px;")
        
        self.rol_adi_input = QLineEdit()
        self.rol_adi_input.setPlaceholderText("Örn: Klinik Sorumlusu")
        self.rol_adi_input.setStyleSheet("""
            QLineEdit {
                background-color: white;
                color: #0A1F5C;
                border: 2px solid #E2E8F0;
                border-radius: 10px;
                padding: 8px 14px; /* Dikey boşluk 12px'den 8px'e düşürüldü */
                min-height: 24px;  /* Yazının sığması için minimum yükseklik eklendi */
                font-size: 14px;
                font-weight: 700;
            }
            QLineEdit:focus {
                border: 2px solid #3B82F6;
                background-color: #F0F9FF;
            }
        """)
        golge_ekle(self.rol_adi_input, blur=15, alpha=15, dy=3)
        
        form_layout.addWidget(lbl_rol)
        form_layout.addWidget(self.rol_adi_input)
        layout.addLayout(form_layout)
        
        layout.addStretch()

        # --- BUTONLAR ---
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        
        btn_iptal = QPushButton("İptal")
        btn_iptal.setCursor(Qt.PointingHandCursor)
        btn_iptal.setStyleSheet("""
            QPushButton {
                background-color: white;
                color: #64748B;
                border: 2px solid #E2E8F0;
                border-radius: 10px;
                padding: 12px 0;
                font-weight: 800;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #F1F5F9; color: #0F172A; }
        """)
        
        btn_kaydet = QPushButton("Kaydet")
        btn_kaydet.setCursor(Qt.PointingHandCursor)
        btn_kaydet.setStyleSheet("""
            QPushButton {
                background-color: #2563EB;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 12px 0;
                font-weight: 800;
                font-size: 13px;
            }
            QPushButton:hover { background-color: #1D4ED8; }
            QPushButton:pressed { background-color: #1E3A8A; }
        """)
        golge_ekle(btn_kaydet)
        
        btn_iptal.clicked.connect(self.reject)
        btn_kaydet.clicked.connect(self.kaydet_tetikle)
        enter_ile_kaydet(btn_kaydet, btn_iptal)
        
        btn_layout.addWidget(btn_iptal, 1)
        btn_layout.addWidget(btn_kaydet, 2) 
        layout.addLayout(btn_layout)

    def kaydet_tetikle(self):
        rol_adi = self.rol_adi_input.text().strip()
        if not rol_adi:
            QMessageBox.warning(self, "Eksik Bilgi", "Lütfen rol adını giriniz.")
            return
            
        payload = {"rol_adi": rol_adi}
        headers = {"Authorization": f"Bearer {self.token}"}
        hedef_url = f"{self.api_url}/api/roller" 
        
        try:
            res = oturum_kontrollu_istek("POST", hedef_url, json=payload, headers=headers, timeout=15)
        except requests.RequestException:
            QMessageBox.critical(self, "Bağlantı Hatası", BAGLANTI_HATASI_METNI)
            return
        if oturum_hatasi_mi(res):                 # oturum sona erdi: ana pencere giriş ekranına döner
            self.reject()
            return
        if res.status_code in (200, 201):
            basari_bildirimi(self, f"'{rol_adi}' rolü başarıyla oluşturuldu.")
            self.accept()
        else:
            QMessageBox.warning(self, "Rol Oluşturulamadı", hata_detayi_metni(res, "Rol oluşturulamadı."))


def golge_ekle(widget, blur=15, alpha=15, dy=3):
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(0, dy)
    eff.setColor(QColor(10, 31, 92, alpha))
    widget.setGraphicsEffect(eff)

# --- KAYAN ANAHTAR (TOGGLE SWITCH) SINIFI ---
class KayanAnahtar(QCheckBox):
    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        self.setFixedSize(46, 24) # Butonun genişlik ve yüksekliği
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pozisyon = 2 # Kapalı haldeki başlangıç pozisyonu

    @Property(float)
    def pozisyon(self):
        return self._pozisyon

    @pozisyon.setter
    def pozisyon(self, pos):
        self._pozisyon = pos
        self.update()

    def hitButton(self, pos):
        return self.contentsRect().contains(pos)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Arka plan rengi
        p.setPen(Qt.PenStyle.NoPen)
        kutu = QRect(0, 0, self.width(), self.height())
        if self.isChecked():
            p.setBrush(QColor("#2563EB")) # Aktifse mavi
        else:
            p.setBrush(QColor("#CBD5E1")) # Pasifse gri
        p.drawRoundedRect(kutu, 12, 12)

        # Kayan beyaz yuvarlak
        p.setBrush(QColor("white"))
        p.drawEllipse(QRectF(self._pozisyon, 2, 20, 20))

    def nextCheckState(self):
        super().nextCheckState()
        # Kayma animasyonu
        self.anim = QPropertyAnimation(self, b"pozisyon")
        self.anim.setDuration(200) # Milisaniye cinsinden kayma hızı
        self.anim.setEndValue(24 if self.isChecked() else 2)
        self.anim.start()

# --- ROL DÜZENLE DİYALOĞU ---
# --- ROL DÜZENLE DİYALOĞU ---
class RolDuzenleDialog(KaydirmaliDiyalog):
    def __init__(self, api_url, token, roller, rol_izin_map, ebeveyn=None):
        super().__init__(ebeveyn)
        self.api_url = api_url
        self.token = token
        self.roller = roller
        self.rol_izin_map = rol_izin_map
        
        self.setWindowTitle("TKYS — Rol Düzenle")
        self.setMinimumWidth(450)
        self.setStyleSheet("QDialog { background-color: #F8FAFC; }")
        
        self.arayuzu_olustur()
        
        if self.roller:
            self.rol_secildi()
            
    def arayuzu_olustur(self):
        layout, alt_yerlesim = self.kaydirmali_kur(tercih_boyut=(450, 380))      # alanlar kaydırılır; düğmeler altta sabit kalır
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        
        # --- ÜST BAŞLIK KARTI ---
        baslik_layout = QHBoxLayout()
        
        ikon = QLabel("✏️")
        ikon.setStyleSheet("font-size: 24px; background: #E0E7FF; border-radius: 12px; padding: 8px;")
        ikon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        baslik_metin = QVBoxLayout()
        baslik_metin.setSpacing(2)
        ana_baslik = QLabel("Rol Düzenle")
        ana_baslik.setStyleSheet("font-size: 18px; font-weight: 900; color: #0A1F5C;")
        alt_baslik = QLabel("Sistemdeki mevcut rolü ve durumunu güncelleyin")
        alt_baslik.setStyleSheet("font-size: 12px; color: #6B7FA8;")
        
        baslik_metin.addWidget(ana_baslik)
        baslik_metin.addWidget(alt_baslik)
        
        baslik_layout.addWidget(ikon)
        baslik_layout.addLayout(baslik_metin)
        baslik_layout.addStretch()
        layout.addLayout(baslik_layout)

        # --- FORM ALANI ---
        form_layout = QVBoxLayout()
        form_layout.setSpacing(12)
        
        # Rol Seçimi
        lbl_secim = QLabel("DÜZENLENECEK ROL")
        lbl_secim.setStyleSheet("font-size: 11px; font-weight: 800; color: #8A9BC0; letter-spacing: 1px;")
        
        self.combo_roller = OkluAcilirKutu()
        for rol in self.roller:
            if rol["rol_adi"].upper() == "ADMIN":
                continue
            self.combo_roller.addItem(rol.get("gorunen_ad") or rol["rol_adi"], userData=rol["rol_id"])
        self.combo_roller.currentIndexChanged.connect(self.rol_secildi)
        self.combo_roller.setStyleSheet("""
            QComboBox {
                background-color: white; color: #0A1F5C;
                border: 2px solid #E2E8F0; border-radius: 10px;
                padding: 8px 14px; min-height: 24px;
                font-size: 14px; font-weight: 700;
            }
            QComboBox:focus { border: 2px solid #3B82F6; background-color: #F0F9FF; }
            QComboBox::drop-down { border: none; width: 30px; }
        """)
        golge_ekle(self.combo_roller)
        
        # Görünen Ad (ETİKET GÜNCELLENDİ)
        lbl_ad = QLabel("ROL ADI DÜZENLE")
        lbl_ad.setStyleSheet("font-size: 11px; font-weight: 800; color: #8A9BC0; letter-spacing: 1px; margin-top: 5px;")
        
        self.input_ad = QLineEdit()
        self.input_ad.setStyleSheet("""
            QLineEdit {
                background-color: white; color: #0A1F5C;
                border: 2px solid #E2E8F0; border-radius: 10px;
                padding: 8px 14px; min-height: 24px;
                font-size: 14px; font-weight: 700;
            }
            QLineEdit:focus { border: 2px solid #3B82F6; background-color: #F0F9FF; }
        """)
        golge_ekle(self.input_ad)
        
        # Aktiflik Durumu
        lbl_aktiflik = QLabel("DURUM (AKTİF/PASİF)")
        lbl_aktiflik.setStyleSheet("font-size: 11px; font-weight: 800; color: #8A9BC0; letter-spacing: 1px; margin-top: 5px;")
        
        anahtar_satiri = QHBoxLayout()
        self.switch_aktif = KayanAnahtar() # Önceki mesajda eklediğimiz sınıf
        
        self.lbl_durum_metin = QLabel("Aktif")
        self.lbl_durum_metin.setStyleSheet("font-size: 14px; font-weight: 700; color: #2563EB;")
        self.switch_aktif.toggled.connect(self.durum_metni_guncelle)
        
        anahtar_satiri.addWidget(self.switch_aktif)
        anahtar_satiri.addWidget(self.lbl_durum_metin)
        anahtar_satiri.addStretch()
        
        form_layout.addWidget(lbl_secim)
        form_layout.addWidget(self.combo_roller)
        form_layout.addWidget(lbl_ad)
        form_layout.addWidget(self.input_ad)
        form_layout.addWidget(lbl_aktiflik)
        form_layout.addLayout(anahtar_satiri)
        
        layout.addLayout(form_layout)
        layout.addStretch()

        # --- BUTONLAR ---
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        
        btn_iptal = QPushButton("İptal")
        btn_iptal.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_iptal.setStyleSheet("""
            QPushButton {
                background-color: white; color: #64748B;
                border: 2px solid #E2E8F0; border-radius: 10px;
                padding: 12px 0; font-weight: 800; font-size: 13px;
            }
            QPushButton:hover { background-color: #F1F5F9; color: #0F172A; }
        """)
        btn_iptal.clicked.connect(self.reject)
        
        self.btn_kaydet = QPushButton("Kaydet")
        self.btn_kaydet.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_kaydet.setStyleSheet("""
            QPushButton {
                background-color: #2563EB; color: white;
                border: none; border-radius: 10px;
                padding: 12px 0; font-weight: 800; font-size: 13px;
            }
            QPushButton:hover { background-color: #1D4ED8; }
            QPushButton:pressed { background-color: #1E3A8A; }
        """)
        self.btn_kaydet.clicked.connect(self.rol_kaydet)
        golge_ekle(self.btn_kaydet)
        enter_ile_kaydet(self.btn_kaydet, btn_iptal)
        
        btn_layout.addWidget(btn_iptal, 1)
        btn_layout.addWidget(self.btn_kaydet, 2)
        alt_yerlesim.addLayout(btn_layout)

    def durum_metni_guncelle(self, durum):
        if durum:
            self.lbl_durum_metin.setText("Aktif")
            self.lbl_durum_metin.setStyleSheet("font-size: 14px; font-weight: 700; color: #2563EB;")
        else:
            self.lbl_durum_metin.setText("Pasif")
            self.lbl_durum_metin.setStyleSheet("font-size: 14px; font-weight: 700; color: #94A3B8;")

    def rol_secildi(self):
        rol_id = self.combo_roller.currentData()
        rol_adi = self.combo_roller.currentText()
        self.input_ad.setText(rol_adi)
        
        aktif_durumu = True
        for rol in self.roller:
            if rol["rol_id"] == rol_id:
                aktif_durumu = rol.get("aktif_mi", True)
                break
                
        self.switch_aktif.setChecked(aktif_durumu)
        self.switch_aktif._pozisyon = 24 if aktif_durumu else 2
        self.durum_metni_guncelle(aktif_durumu)

    # Sunucudaki rol_adi_anahtari ile aynı kural: büyük/küçük harf, Türkçe harf (ı/i, ş/s, ö/o, ü/u, ç/c, ğ/g), alt çizgi ve fazla boşluk farkı yok sayılır.
    _ANAHTAR_TABLOSU = str.maketrans("çğıöşüÇĞİÖŞÜABCDEFGHIJKLMNOPQRSTUVWXYZ", "cgiosucgiosuabcdefghijklmnopqrstuvwxyz")

    @classmethod
    def rol_adi_anahtari(cls, ad):
        return " ".join(str(ad or "").replace("_", " ").split()).translate(cls._ANAHTAR_TABLOSU)

    def rol_var_mi(self, gorunen_ad, rol_id):
        """Başka bir rolün görünen adı ya da teknik adı (harf farkı gözetmeden) aynıysa True. Sunucu da aynı kontrolü yapar."""
        anahtar = self.rol_adi_anahtari(gorunen_ad)
        for rol in self.roller:
            if rol["rol_id"] != rol_id and anahtar in (self.rol_adi_anahtari(rol.get("gorunen_ad")), self.rol_adi_anahtari(rol.get("rol_adi"))):
                return True
        return False
            
    def rol_kaydet(self):
        rol_id = self.combo_roller.currentData()
        yeni_ad = " ".join(self.input_ad.text().split())
        
        if not yeni_ad:
            QMessageBox.warning(self, "Uyarı", "Rol adı boş olamaz.")
            return
        if self.rol_var_mi(yeni_ad, rol_id):
            QMessageBox.warning(self, "Uyarı", f"'{yeni_ad}' adında başka bir rol var. Büyük/küçük harf ve Türkçe harf farkı (ı/i, ü/u vb.) ayrı ad sayılmaz.")
            return
    
        # Pasif rol = o roldeki kullanıcılar sisteme giremez: pasife almadan önce kaç kişinin etkileneceği söylenir ve onay istenir.
        eski_rol = next((r for r in self.roller if r.get("rol_id") == rol_id), {})
        if eski_rol.get("aktif_mi", True) and not self.switch_aktif.isChecked():
            sayi = eski_rol.get("aktif_kullanici_sayisi", 0)
            if sayi:
                metin = (f"'{yeni_ad}' rolünde {sayi} aktif kullanıcı var ve bunların sisteme girişi engellenecek.\n\n"
                         "Rolü pasife almak istiyor musunuz?")
            else:
                metin = f"'{yeni_ad}' rolü pasife alınacak (bu rolde aktif kullanıcı yok).\n\nDevam edilsin mi?"
            if QMessageBox.question(self, "Rolü Pasife Al", metin, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                return

        headers = {"Authorization": f"Bearer {self.token}"}
        data = {
            "gorunen_ad": yeni_ad,
            "aktif_mi": self.switch_aktif.isChecked()
        }
        try:
            yanit = oturum_kontrollu_istek("PUT", f"{self.api_url}/api/roller/{rol_id}", json=data, headers=headers, timeout=15)
        except requests.RequestException:
            QMessageBox.critical(self, "Bağlantı Hatası", BAGLANTI_HATASI_METNI)
            return
        if oturum_hatasi_mi(yanit):
            self.reject()
            return
        if yanit.status_code == 200:
            self.accept()
        else:
            QMessageBox.warning(self, "Rol Güncellenemedi", hata_detayi_metni(yanit, "Rol güncellenemedi."))

class IzinDuzenleDialog(KaydirmaliDiyalog):
    NOT_EK_YUKSEKLIK = 110       # not kutusu görününce pencerenin uzayacağı miktar (px)

    def __init__(self, api_url, token, izin_id, roller, matris_verisi, ebeveyn=None):
        super().__init__(ebeveyn)
        self.api_url = api_url
        self.token = token
        self.izin_id = izin_id
        self.roller = roller              # Sistemdeki tüm roller
        self.matris_verisi = matris_verisi # Mevcut izin-rol eşleşmeleri
        
        # Seçilen iznin detayını bulalım
        self.secilen_izin = None
        for izin in matris_verisi.get("izinler", []):
            if izin["izin_id"] == izin_id:
                self.secilen_izin = izin
                break

        # Bu izin tek başına sekme açmıyorsa (örn. bir sayfanın içindeki düğmeyi açıyorsa) yöneticiye not gösterilir.
        self.bagimlilik_notu = None
        if self.secilen_izin:
            self.bagimlilik_notu = izin_bagimliliklari.not_getir(self.secilen_izin["izin_adi"], matris_verisi)

        self.setWindowTitle("TKYS — İzin ve Rol Yetki Düzenleme")
        self.setMinimumWidth(480)
        self.setStyleSheet("QDialog { background-color: #F8FAFC; }")
        
        self.rol_checkboxlar = {} # Hangi rolde hangi checkbox var tutmak için
        self.arayuzu_olustur()
        self.verileri_doldur()

    def arayuzu_olustur(self):
        layout, alt_yerlesim = self.kaydirmali_kur(tercih_boyut=(480, 550 + (self.NOT_EK_YUKSEKLIK if self.bagimlilik_notu else 0)))      # alanlar kaydırılır; düğmeler altta sabit kalır
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        
        # --- ÜST BAŞLIK ---
        baslik_layout = QHBoxLayout()
        ikon = QLabel("⚙️")
        ikon.setStyleSheet("font-size: 24px; background: #E0E7FF; border-radius: 12px; padding: 8px;")
        ikon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        baslik_metin = QVBoxLayout()
        baslik_metin.setSpacing(2)
        ana_baslik = QLabel("İzin & Rol Yetkilerini Düzenle")
        ana_baslik.setStyleSheet("font-size: 16px; font-weight: 900; color: #0A1F5C;")
        alt_baslik = QLabel("Seçilen iznin hangi rollerde geçerli olacağını ayarlayın")
        alt_baslik.setStyleSheet("font-size: 11px; color: #6B7FA8;")
        
        baslik_metin.addWidget(ana_baslik)
        baslik_metin.addWidget(alt_baslik)
        baslik_layout.addWidget(ikon)
        baslik_layout.addLayout(baslik_metin)
        baslik_layout.addStretch()
        layout.addLayout(baslik_layout)

        # --- FORM / İZİN BİLGİSİ ---
        form_layout = QVBoxLayout()
        form_layout.setSpacing(8)
        
        lbl_ad = QLabel("DÜZENLENEN İZİN")
        lbl_ad.setStyleSheet("font-size: 11px; font-weight: 800; color: #8A9BC0; letter-spacing: 1px;")
        
        self.input_izin_adi = QLineEdit()
        self.input_izin_adi.setReadOnly(True) # İzin adı sadece okunur (salt okunur)
        self.input_izin_adi.setStyleSheet("""
            QLineEdit {
                background-color: #F1F5F9; color: #0A1F5C;
                border: 2px solid #E2E8F0; border-radius: 10px;
                padding: 8px 14px; font-size: 14px; font-weight: 700;
            }
        """)
        
        form_layout.addWidget(lbl_ad)
        form_layout.addWidget(self.input_izin_adi)
        layout.addLayout(form_layout)

        # --- BAĞIMLILIK NOTU (yalnızca gerekiyorsa) ---
        self.lbl_bagimlilik_notu = QLabel(f"ⓘ  {self.bagimlilik_notu}" if self.bagimlilik_notu else "")
        self.lbl_bagimlilik_notu.setObjectName("bagimlilikNotu")
        self.lbl_bagimlilik_notu.setWordWrap(True)
        self.lbl_bagimlilik_notu.setStyleSheet(
            "QLabel#bagimlilikNotu { background-color: #FFF7E0; color: #7A5200; border: 1px solid #F2D58A; "
            "border-radius: 10px; padding: 10px 12px; font-size: 12px; }"
        )
        self.lbl_bagimlilik_notu.setVisible(bool(self.bagimlilik_notu))
        layout.addWidget(self.lbl_bagimlilik_notu)

        # --- ROLLER VE KUTUCUKLAR (KAYDIRILABİLİR ALAN) ---
        lbl_roller_baslik = QLabel("BU İZNİN GEÇERLİ OLACAĞI ROLLER")
        lbl_roller_baslik.setStyleSheet("font-size: 11px; font-weight: 800; color: #8A9BC0; letter-spacing: 1px; margin-top: 5px;")
        layout.addWidget(lbl_roller_baslik)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: 2px solid #E2E8F0; border-radius: 10px; background-color: white; }")
        
        scroll_icerik = QWidget()
        self.grid_roller = QVBoxLayout(scroll_icerik)
        self.grid_roller.setContentsMargins(16, 16, 16, 16)
        self.grid_roller.setSpacing(10)

        # Roller için dinamik checkboxlar oluşturuluyor
        rol_izin_map = self.matris_verisi.get("rol_izin_map", {})
        
        for rol in self.roller:
            rol_id = rol["rol_id"]
            rol_adi_teknik = rol["rol_adi"].upper()
            
            # --- ADMIN ROLÜNÜ BURADA FİLTRELİYORUZ ---
            if rol_adi_teknik == "ADMIN":
                continue
            gorunen_rol_adi = rol.get("gorunen_ad") or rol["rol_adi"]
            
            chk = QCheckBox(gorunen_rol_adi)
            chk.setStyleSheet("""
                QCheckBox { font-size: 13px; font-weight: 700; color: #0A1F5C; spacing: 8px; }
                QCheckBox::indicator { width: 18px; height: 18px; border-radius: 4px; border: 2px solid #CBD5E1; background: white; }
                QCheckBox::indicator:checked { background: #2563EB; border-color: #2563EB; }
            """)
            
            # Bu izin bu rolde var mı kontrol et
            verilmis = self.izin_bu_rolde_var_mi(rol_id, rol_izin_map)
            chk.setChecked(verilmis)
            # Yalnızca belirli role anlamlı izin (örn. Danışma Oturumu Yönet): diğer roller kapalı; eski geçersiz atama kaydedince kalkar.
            kisit = izin_bagimliliklari.izin_kisiti(self.secilen_izin["izin_adi"]) if self.secilen_izin else None
            if kisit and not izin_bagimliliklari.rol_icin_gecerli_mi(self.secilen_izin["izin_adi"], rol_adi_teknik):
                chk.setChecked(False)
                chk.setEnabled(False)
                chk.setText(f"{gorunen_rol_adi}   (geçerli değil)")          # nedeni yukarıdaki not ve ipucu söyler; her satırda tekrarlanmaz
                chk.setToolTip(f"Bu izin yalnızca {kisit[1]} rolü için çalışır; bu role verilemez."
                               + (" Rolde eski bir atama var, Kaydet'e basınca kaldırılır." if verilmis else ""))
                chk.setStyleSheet(chk.styleSheet() + "QCheckBox { color: #94A3B8; font-weight: 600; }")
            
            self.rol_checkboxlar[rol_id] = chk
            self.grid_roller.addWidget(chk)

        # self.grid_roller.addStretch()
        scroll.setWidget(scroll_icerik)
        layout.addWidget(scroll)

        # --- BUTONLAR ---
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        
        btn_iptal = QPushButton("İptal")
        btn_iptal.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_iptal.setStyleSheet("""
            QPushButton {
                background-color: white; color: #64748B;
                border: 2px solid #E2E8F0; border-radius: 10px;
                padding: 12px 0; font-weight: 800; font-size: 13px;
            }
            QPushButton:hover { background-color: #F1F5F9; color: #0F172A; }
        """)
        btn_iptal.clicked.connect(self.reject)
        
        self.btn_kaydet = QPushButton("Değişiklikleri Kaydet")
        self.btn_kaydet.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_kaydet.setStyleSheet("""
            QPushButton {
                background-color: #2563EB; color: white;
                border: none; border-radius: 10px;
                padding: 12px 0; font-weight: 800; font-size: 13px;
            }
            QPushButton:hover { background-color: #1D4ED8; }
        """)
        self.btn_kaydet.clicked.connect(self.kaydet)
        enter_ile_kaydet(self.btn_kaydet, btn_iptal)

        btn_layout.addWidget(btn_iptal, 1)
        btn_layout.addWidget(self.btn_kaydet, 2)
        alt_yerlesim.addLayout(btn_layout)

    def izin_bu_rolde_var_mi(self, rol_id, rol_izin_map):
        # rol_izin_map sözlüğünde str(rol_id) anahtar olarak saklanıyor olabilir
        izin_listesi = rol_izin_map.get(str(rol_id)) or rol_izin_map.get(rol_id, [])
        return self.izin_id in izin_listesi

    def _rolun_izin_kodlari(self, rol_id):
        """Rolün şu an sahip olduğu izinlerin kodları (matris verisinden)."""
        harita = self.matris_verisi.get("rol_izin_map", {})
        idler = set(harita.get(str(rol_id)) or harita.get(rol_id, []))
        id_kod = {izin["izin_id"]: izin["izin_adi"] for izin in self.matris_verisi.get("izinler", [])}
        return {id_kod[i] for i in idler if i in id_kod}

    def tamamlama_plani(self):
        """Bu kayıtta YENİ işaretlenen rollerde, izin işe yarasın diye ayrıca verilmesi gereken izinler.

        Dönüş: {rol_id: (rol adı, [eksik izin kodları])}; sorun yoksa boş sözlük. Zaten verilmiş olanlara dokunulmaz."""
        if not self.secilen_izin:
            return {}
        kod = self.secilen_izin["izin_adi"]
        tablo = izin_bagimliliklari.tamamlama_tablosunu_getir()
        tanimli = set(izin_bagimliliklari.etiketler_matristen(self.matris_verisi))
        harita = self.matris_verisi.get("rol_izin_map", {})
        plan = {}
        for rol in self.roller:
            rol_id = rol["rol_id"]
            kutu = self.rol_checkboxlar.get(rol_id)
            if kutu is None or not kutu.isChecked() or self.izin_bu_rolde_var_mi(rol_id, harita):
                continue                                           # yalnızca bu kayıtta yeni verilen roller
            eksik = izin_bagimliliklari.eksik_izinler(kod, self._rolun_izin_kodlari(rol_id), tablo, tanimli)
            if eksik:
                plan[rol_id] = (rol.get("gorunen_ad") or rol["rol_adi"], sorted(eksik))
        return plan

    def tamamlama_metni(self, plan):
        etiketler = izin_bagimliliklari.etiketler_matristen(self.matris_verisi)
        izin_adi = etiketler.get(self.secilen_izin["izin_adi"], self.secilen_izin["izin_adi"])
        satirlar = "\n".join(
            f"  •  {ad}: " + ", ".join(f"'{etiketler.get(k, k)}'" for k in kodlar) for ad, kodlar in plan.values()
        )
        return (
            f"'{izin_adi}' izninin çalışması için aşağıdaki roller şu izinlere de ihtiyaç duyuyor "
            f"(yoksa sayfa ya da düğme açılmaz):\n\n{satirlar}\n\n"
            f"Bu izinler de bu rollere verilsin mi?"
        )

    def eksik_izinleri_ekle(self, plan):
        """Plandaki izinleri rollere ekler; hata olursa False (ana izin kaydedilmez)."""
        eklemeler = {}
        for rol_id, (_, kodlar) in plan.items():
            for kod in kodlar:
                eklemeler.setdefault(kod, set()).add(rol_id)
        return izinleri_ekle(self, self.api_url, self.token, self.matris_verisi, eklemeler)

    def kaldirma_plani(self):
        """Bu kayıtta izni KALDIRILAN rollerde, bu yüzden işe yaramaz hale gelecek diğer izinler: {rol_id: (rol adı, [izin kodları])}.

        Örnek: 'Cihaz uygunluğunu görüntüleme' kaldırılırsa 'Cihaz envanterini yönetme' (Cihaz Envanteri sayfası) ve cihaz düğmeleri çalışmaz.
        Zaten eksik olanlara dokunulmaz; zincirleme hesaplanır."""
        if not self.secilen_izin:
            return {}
        kod = self.secilen_izin["izin_adi"]
        tablo = izin_bagimliliklari.tamamlama_tablosunu_getir()
        harita = self.matris_verisi.get("rol_izin_map", {})
        plan = {}
        for rol in self.roller:
            rol_id = rol["rol_id"]
            kutu = self.rol_checkboxlar.get(rol_id)
            if kutu is None or kutu.isChecked() or not self.izin_bu_rolde_var_mi(rol_id, harita):
                continue                                           # yalnızca bu kayıtta kaldırılan roller
            etkilenen = izin_bagimliliklari.etkilenen_izinler(kod, self._rolun_izin_kodlari(rol_id), tablo)
            if etkilenen:
                plan[rol_id] = (rol.get("gorunen_ad") or rol["rol_adi"], sorted(etkilenen))
        return plan

    def kaldirma_metni(self, plan):
        etiketler = izin_bagimliliklari.etiketler_matristen(self.matris_verisi)
        kod = self.secilen_izin["izin_adi"]
        satirlar = "\n".join(
            f"  •  {ad}: " + ", ".join(f"'{etiketler.get(k, k)}'" for k in kodlar) for ad, kodlar in plan.values()
        )
        return (
            f"'{etiketler.get(kod, kod)}' izni kaldırılırsa aşağıdaki izinler rolde kalsa da kullanılamaz hale gelir "
            f"(bulundukları sayfa ya da düğme açılmaz):\n\n{satirlar}\n\n"
            f"Tutarlı kalması için bu izinler de aynı rollerden birlikte kaldırılır. Devam edilsin mi?"
        )

    def kaldirma_etkisi(self):
        """Uyarı metni (görüntüleme/test için); etkilenen izin yoksa None."""
        plan = self.kaldirma_plani()
        return self.kaldirma_metni(plan) if plan else None

    def kaldirma_karari(self, metin):
        """'birlikte' (bağlı izinlerle birlikte kaldır) ya da None (vazgeç). Bağlı izni rolde bırakan yarım seçenek yoktur."""
        return "birlikte" if onay_sor(self, "Bağlı izinler etkilenecek", metin, "Bağlı izinlerle birlikte kaldır") else None

    def verileri_doldur(self):
        if self.secilen_izin:
            ad = self.secilen_izin.get("gorunen_ad") or self.secilen_izin["izin_adi"]
            self.input_izin_adi.setText(ad)

    def kaydet(self):
        # 0. İzin, rolde olmayan başka izinlere bağlıysa (ör. Randevu oluştur: takvim ve oda listesi) önce sor, onaylanırsa birlikte ver
        plan = self.tamamlama_plani()
        if plan:
            if not onay_sor(self, "Bağlı izinler de verilsin mi?", self.tamamlama_metni(plan),
                            "Bağlı izinleri de ver", onay_varsayilan=True):
                return                                             # vazgeçti: hiçbir şey kaydedilmez
            if not self.eksik_izinleri_ekle(plan):
                return

        # 0b. Kaldırılan izin, rolün başka izinlerinin ön koşuluysa onları etkiler: bağlı izinlerle birlikte kaldırmayı sor (yarım bırakma seçeneği yok)
        kaldirma = self.kaldirma_plani()
        if kaldirma:
            karar = self.kaldirma_karari(self.kaldirma_metni(kaldirma))
            if karar is None:
                return                                             # vazgeçti: hiçbir şey kaydedilmez
            cikarmalar = {}
            for rol_id, (_, kodlar) in kaldirma.items():
                for kod in kodlar:
                    cikarmalar.setdefault(kod, set()).add(rol_id)
            if not izinleri_cikar(self, self.api_url, self.token, self.matris_verisi, cikarmalar):
                return                                             # bağlı izin kaldırılamadıysa asıl izin de kaldırılmaz

        # 1. Hangi rollerin tikli olduğunu bulalım
        verilen_rol_idleri = []
        for rol_id, chk in self.rol_checkboxlar.items():
            if chk.isChecked():
                verilen_rol_idleri.append(int(rol_id))

        # ADMIN arayüzde gizlidir ancak backend tam rol listesini bekler.
        # ADMIN izni her kaydetme işleminde korunmalıdır.
        admin_rol_idleri = [
            int(rol["rol_id"])
            for rol in self.roller
            if str(rol.get("rol_adi", "")).strip().upper() == "ADMIN"
        ]

        if not admin_rol_idleri:
            QMessageBox.warning(
                self,
                "Hata",
                "ADMIN rolü yüklenemedi. İzinler kaydedilemedi."
            )
            return

        for admin_id in admin_rol_idleri:
            if admin_id not in verilen_rol_idleri:
                verilen_rol_idleri.append(admin_id)

        # 2. Sunucunun beklediği JSON gövdesini (payload) hazırlayalım
        gorunen_ad = self.input_izin_adi.text().strip()
        payload = {
            "gorunen_ad": gorunen_ad,
            "verilen_rol_idleri": verilen_rol_idleri
        }

        headers = {"Authorization": f"Bearer {self.token}"}
        try:
            # Sunucudaki PUT rotası: /api/izinler/{izin_id}
            yanit = oturum_kontrollu_istek("PUT", f"{self.api_url}/api/izinler/{self.izin_id}", json=payload, headers=headers, timeout=15)
        except requests.RequestException:
            QMessageBox.critical(self, "Bağlantı Hatası", BAGLANTI_HATASI_METNI)
            return
        if oturum_hatasi_mi(yanit):
            self.reject()
            return
        if yanit.status_code == 200:
            basari_bildirimi(self, "İzin yetkileri başarıyla güncellendi.")
            self.accept()
        else:
            QMessageBox.warning(self, "İzin Güncellenemedi", hata_detayi_metni(yanit, "İzin güncellenemedi."))