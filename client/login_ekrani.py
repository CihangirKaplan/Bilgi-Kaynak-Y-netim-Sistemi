import os
import sys
import requests
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QFrame, QPushButton, QCheckBox, QGraphicsDropShadowEffect, QMessageBox
)
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QPixmap
from client.main_window import AnaPencere, dinamik_rol_tanimla
from client import donem_ipucu, kopyalama, tarih_kutusu_stili, tekerlek, ok_tuslari
from client.sayfa_tema import ACILIR_OK_STILI, KAYDIRMA_CUBUGU_STILI
from client.sifre_degistir_ekrani import SifreDegistirEkrani
from client.parola_talebi_dialog import ParolaTalebiDialog
from client.istemci_gunlugu import GUNLUK_DOSYASI, gunlugu_kur
import faulthandler
import logging
faulthandler.enable()

logger = logging.getLogger(__name__)


def hata_yakala(tip, deger, tb):
    # Teknik ayrıntı (hata dökümü) günlüğe yazılır; kullanıcıya yalnızca anlaşılır bir mesaj gösterilir.
    logger.error("Beklenmeyen hata", exc_info=(tip, deger, tb))
    QMessageBox.critical(
        None,
        "Beklenmeyen Hata",
        "Beklenmeyen bir hata oluştu; son işleminiz tamamlanmamış olabilir.\n\n"
        "Sorun tekrar ederse sistem sorumlusuna bildirin.\n"
        f"Ayrıntılar: {GUNLUK_DOSYASI}",
    )

sys.excepthook = hata_yakala

# ======================================================================
#  TEMA VE SABİTLER
# ======================================================================
API_URL = os.getenv("TKYS_API_URL", "http://127.0.0.1:8000") # Sunucu adresimiz
# Sunucu HTTPS'i kendi kendine imzalı ya da kurum sertifikasıyla veriyorsa: TKYS_CA_BUNDLE=<sertifika.pem yolu>.
# requests kütüphanesi bu sertifikayı REQUESTS_CA_BUNDLE üzerinden güvenilir sayar (doğrulama kapatılmaz).
if os.getenv("TKYS_CA_BUNDLE"):
    os.environ["REQUESTS_CA_BUNDLE"] = os.environ["TKYS_CA_BUNDLE"]

STIL = """
QWidget#kok {
    background: #E8F0FB;
    font-family: Arial;
}

QFrame#loginKart {
    background: #FFFFFF;
    border-radius: 22px;
}

QFrame#marka {
    background: qlineargradient(
        x1:0, y1:0, x2:1, y2:1,
        stop:0 #082856,
        stop:0.50 #0B428E,
        stop:1 #086DE2
    );
    border-top-left-radius: 22px;
    border-bottom-left-radius: 22px;
}

QLabel#neuLogo {
    background: transparent;
}

QLabel#logoYazi {
    color: white;
    background: transparent;
    font-size: 33px;
    font-weight: 800;
    letter-spacing: 3px;
}

QLabel#markaBaslik {
    color: #E7F1FF;
    background: transparent;
    font-size: 17px;
    font-weight: 600;
}

QLabel#markaAltBilgi {
    color: #BAD6FC;
    background: transparent;
    font-size: 11px;
}

QFrame#form {
    background: white;
    border-top-right-radius: 22px;
    border-bottom-right-radius: 22px;
}

QLabel#hosgeldin {
    color: #102A56;
    font-size: 27px;
    font-weight: 800;
    background: transparent;
}

QLabel#hosgeldinAlt {
    color: #7187A7;
    font-size: 13px;
    background: transparent;
}

QLabel#etiket {
    color: #325381;
    font-size: 11px;
    font-weight: 700;
    background: transparent;
}

QLineEdit {
    background: #F8FAFF;
    color: #102A56;
    border: 1px solid #CCDDF2;
    border-radius: 10px;
    padding: 12px 14px;
    font-size: 14px;
}

QLineEdit:hover {
    border: 1px solid #98B9E7;
}

QLineEdit:focus {
    background: white;
    border: 2px solid #2776DD;
}


/* TKYS_LOGIN_CHECKBOX_V1 */
QCheckBox {
    color: #516B91;
    font-size: 12px;
    spacing: 9px;
    background: transparent;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border: 1px solid #96B0D1;
    border-radius: 5px;
    background: #FFFFFF;
}

QCheckBox::indicator:hover {
    border: 1px solid #3578D4;
    background: #F0F6FF;
}

QCheckBox::indicator:checked {
    background: #1554B7;
    border: 1px solid #1554B7;
    image: url("__TKYS_CHECK_ICON__");
}

QCheckBox::indicator:disabled {
    background: #E5EAF2;
    border: 1px solid #C5D1E0;
}

QLabel#hata {
    color: #A92828;
    background: #FEEBEC;
    border-radius: 8px;
    padding: 9px 12px;
    font-size: 12px;
    font-weight: 600;
}

QPushButton#giris {
    background: #1554B7;
    color: white;
    border: none;
    border-radius: 10px;
    padding: 13px;
    font-size: 14px;
    font-weight: 700;
}

QPushButton#giris:hover {
    background: #2068D3;
}

QPushButton#giris:pressed {
    background: #0E408F;
}

QPushButton#giris:disabled {
    background: #9CB5D8;
    color: #F8FAFF;
}

QLabel#guvenlik {
    color: #899BB4;
    font-size: 11px;
    background: transparent;
}
"""

ONAY_ISARETI_DOSYASI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "tkys_checkbox_check.svg")


def stil_olustur(ikon_yolu=ONAY_ISARETI_DOSYASI):
    """Giriş ekranı stilini üretir. QSS'te url("...") içindeki ters bölüler kaçış dizisi sayıldığından (Windows yollarında
    stilin geri kalanı sessizce uygulanmaz) yol ileri bölülü yazılır."""
    return STIL.replace("__TKYS_CHECK_ICON__", str(ikon_yolu).replace("\\", "/"))


class LoginEkrani(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("kok")
        self.setWindowTitle("TKYS — Güvenli Giriş")
        self.setFixedSize(980, 620)
        self.setProperty("ortalama_kapali", True)    # ana pencere içerik alanına göre değil, ekranın ortasına açılır
        from client.ipucu_kapat import ipuclarini_kapat
        ipuclarini_kapat()
        self.setStyleSheet(stil_olustur())
        self.ana_pencere = None

        kok = QVBoxLayout(self)
        kok.setContentsMargins(40, 40, 40, 40)

        kart = QFrame()
        kart.setObjectName("loginKart")
        golge = QGraphicsDropShadowEffect(kart)
        golge.setBlurRadius(50)
        golge.setOffset(0, 14)
        golge.setColor(QColor(10, 31, 92, 70))
        kart.setGraphicsEffect(golge)
        kl = QHBoxLayout(kart)
        kl.setContentsMargins(0, 0, 0, 0)
        kl.setSpacing(0)

        # SOL: MARKA PANELİ — TKYS_LOGIN_TASARIM_V1
        marka = QFrame()
        marka.setObjectName("marka")
        marka.setFixedWidth(380)

        ml = QVBoxLayout(marka)
        ml.setContentsMargins(32, 34, 32, 30)
        ml.setSpacing(0)

        logo_dosyasi = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "assets",
            "tkys_travma_logo.png"
        )

        pix = QPixmap(logo_dosyasi)

        if pix.isNull():
            raise FileNotFoundError(
                f"Giriş logosu yüklenemedi: {logo_dosyasi}"
            )

        ml.addStretch(2)

        logo = QLabel()
        logo.setObjectName("neuLogo")
        logo.setAlignment(Qt.AlignCenter)

        logo.setPixmap(
            pix.scaled(
                152,
                152,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation
            )
        )

        ml.addWidget(logo)
        ml.addSpacing(19)

        sistem = QLabel("TKYS")
        sistem.setObjectName("logoYazi")
        sistem.setAlignment(Qt.AlignCenter)

        ml.addWidget(sistem)
        ml.addSpacing(8)

        baslik = QLabel("Travma Kaynak\nYönetim Sistemi")
        baslik.setObjectName("markaBaslik")
        baslik.setAlignment(Qt.AlignCenter)

        ml.addWidget(baslik)
        ml.addStretch(3)

        alt_bilgi = QLabel(
            "NEÜ TRAUM  •  Kurumsal Yönetim Sistemi"
        )
        alt_bilgi.setObjectName("markaAltBilgi")
        alt_bilgi.setAlignment(Qt.AlignCenter)

        ml.addWidget(alt_bilgi)
        kl.addWidget(marka)

        # SAĞ: FORM
        form = QFrame()
        form.setObjectName("form")
        fl = QVBoxLayout(form)
        fl.setContentsMargins(54, 48, 54, 36)
        fl.setSpacing(6)

        h1 = QLabel("Hoş Geldiniz")
        h1.setObjectName("hosgeldin")
        h2 = QLabel("Yetkili hesabınızla devam edin.")
        h2.setObjectName("hosgeldinAlt")
        fl.addWidget(h1)
        fl.addWidget(h2)
        fl.addSpacing(22)

        e1 = QLabel("KULLANICI ADI")
        e1.setObjectName("etiket")
        self.kullanici_input = QLineEdit()
        self.kullanici_input.setPlaceholderText("Kullanıcı adınızı girin")
        fl.addWidget(e1)
        fl.addWidget(self.kullanici_input)
        fl.addSpacing(10)

        e2 = QLabel("ŞİFRE")
        e2.setObjectName("etiket")
        self.sifre_input = QLineEdit()
        self.sifre_input.setEchoMode(QLineEdit.Password)
        self.sifre_input.setPlaceholderText("••••••••")
        fl.addWidget(e2)
        fl.addWidget(self.sifre_input)

        self.goster = QCheckBox("Şifreyi göster")
        self.goster.toggled.connect(
            lambda v: self.sifre_input.setEchoMode(QLineEdit.Normal if v else QLineEdit.Password))
        fl.addSpacing(4)

        sifre_secenekleri = QHBoxLayout()
        sifre_secenekleri.setSpacing(8)

        sifre_secenekleri.addWidget(self.goster)
        sifre_secenekleri.addStretch()

        self.sifremi_unuttum_btn = QPushButton(
            "Şifremi Unuttum?"
        )

        self.sifremi_unuttum_btn.setCursor(
            Qt.PointingHandCursor
        )

        self.sifremi_unuttum_btn.setFlat(True)

        self.sifremi_unuttum_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                color: #1554B7;
                font-size: 12px;
                font-weight: 600;
                padding: 4px;
            }

            QPushButton:hover {
                color: #0E408F;
                text-decoration: underline;
            }
        """)

        self.sifremi_unuttum_btn.clicked.connect(
            self.sifremi_unuttum_bilgisi
        )

        sifre_secenekleri.addWidget(
            self.sifremi_unuttum_btn
        )

        fl.addLayout(sifre_secenekleri)

        self.hata_lbl = QLabel("")
        self.hata_lbl.setObjectName("hata")
        self.hata_lbl.setWordWrap(True)
        self.hata_lbl.hide()
        fl.addSpacing(6)
        fl.addWidget(self.hata_lbl)

        fl.addSpacing(10)
        self.giris_btn = QPushButton("GÜVENLİ OTURUM AÇ")
        self.giris_btn.setObjectName("giris")
        self.giris_btn.setCursor(Qt.PointingHandCursor)
        self.giris_btn.clicked.connect(self.giris_yap)
        fl.addWidget(self.giris_btn)

        fl.addStretch()
        g = QLabel("🔒  Yetkisiz erişim denemeleri kayıt altına alınır.")
        g.setObjectName("guvenlik")
        g.setAlignment(Qt.AlignCenter)
        fl.addWidget(g)
        kl.addWidget(form, 1)

        kok.addWidget(kart)

        self.kullanici_input.returnPressed.connect(self.sifre_input.setFocus)
        self.sifre_input.returnPressed.connect(self.giris_yap)
        self.kullanici_input.setFocus()

    def sifremi_unuttum_bilgisi(self):
        """Parolasını unutan kullanıcı için talep penceresini açar (yazdığı kullanıcı adı hazır gelir)."""
        pencere = ParolaTalebiDialog(API_URL, self.kullanici_input.text().strip(), self)
        pencere.exec()

    def hata_goster(self, metin):
        self.hata_lbl.setText("⚠  " + metin)
        self.hata_lbl.show()

    def rol_adindan_koda(self, rol_id, rol_adi=None):
        roller = {
            1: "psikolog",
            2: "memur",
            3: "mudur",
            4: "ogrenci",
            5: "asistan",
            6: "admin",
        }
        if type(rol_id) is not int or rol_id <= 0:
            return None
        if rol_id in roller:
            return roller[rol_id]
        if not isinstance(rol_adi, str) or not rol_adi.strip():
            return None
        return f"rol_{rol_id}"

    def giris_yap(self):
        kullanici = self.kullanici_input.text().strip()
        sifre = self.sifre_input.text()

        if not kullanici or not sifre:
            self.hata_goster("Kullanıcı adı ve şifre boş bırakılamaz.")
            return

        try:
            cevap = requests.post(
                f"{API_URL}/api/login",
                json={"kullanici_adi": kullanici, "parola": sifre},
                timeout=5
            )
            
            if not cevap.text.strip():
                 self.hata_goster(f"Sunucudan beklenen yanıt alınamadı (kod {cevap.status_code}). Lütfen tekrar deneyin; sorun sürerse sistem sorumlusuna bildirin.")
                 return
                 
            veri = cevap.json()

            if cevap.status_code == 200 and veri.get("durum") == "basarili":
                
                # 1. İlk giriş şifre değiştirme kontrolü
                if veri.get("sifre_degistirme_gerekli") is True:
                    self.sifre_penceresi = SifreDegistirEkrani(veri.get("access_token"))
                    self.sifre_penceresi.sifre_degistirildi.connect(self.ilk_giris_sifresi_degisti)
                    self.sifre_penceresi.iptal_edildi.connect(self.ilk_giris_iptal)
                    self.sifre_penceresi.show()
                    self.hide()
                    return

                # 2. Rol kontrolü
                r_id = veri.get("rol_id")
                aktif_rol = self.rol_adindan_koda(r_id, veri.get("rol_adi"))

                if not aktif_rol:
                    QMessageBox.warning(self, "Yetki Hatası", "Sisteme erişim yetkiniz veya tanımlı bir rolünüz bulunmamaktadır.")
                    return

                # 3. Hataları sıfırla ve ana pencereyi aç
                self.hata_lbl.hide()

                dinamik_rol_tanimla(
                    aktif_rol, veri.get("rol_adi")
                )
                self.ana_pencere = AnaPencere(
                    aktif_rol=aktif_rol,
                    kullanici_adi=veri.get("kullanici_adi"),
                    token=veri.get("access_token"),
                    kullanici_id=veri.get("personel_id") or veri.get("kullanici_id")
                )
                
                self.ana_pencere.oturum_kapatildi.connect(self.oturum_kapandi)
                self.ana_pencere.showMaximized()

                self.kullanici_input.clear()
                self.sifre_input.clear()
                self.goster.setChecked(False)
                self.hide()

            elif cevap.status_code == 429:
                sure = cevap.headers.get("Retry-After", "")
                saniye = int(sure) if sure.isdigit() else 60
                self.kilitle(saniye)
            elif cevap.status_code == 403:
                hata_mesaji = veri.get("detail", "Erişim reddedildi.")
                QMessageBox.warning(self, "Giriş Engellendi", hata_mesaji)
                self.sifre_input.clear()
                self.sifre_input.setFocus()
                return
            else:
                self.hata_goster(veri.get("detail", "Giriş başarısız."))
                self.sifre_input.clear()
                self.sifre_input.setFocus()

        except requests.exceptions.SSLError:
            self.hata_goster(
                f"Güvenli bağlantı kurulamadı: sunucu sertifikası doğrulanamadı ({API_URL}). "
                "Sertifika dosyasını (TKYS_CA_BUNDLE) ve sunucu adresini kontrol edin; sorun sürerse sistem sorumlusuna bildirin."
            )
        except requests.exceptions.ConnectionError:
            self.hata_goster(
                f"Sunucuya bağlanılamadı ({API_URL}). Ağ bağlantınızı ve sunucu adresini kontrol edin; sorun sürerse sistem sorumlusuna bildirin."
            )
        except requests.exceptions.Timeout:
            self.hata_goster(
                "Sunucu yanıt vermedi. Lütfen tekrar deneyin."
            )
        except Exception:
            self.hata_goster(
                "Giriş işlemi tamamlanamadı. Lütfen tekrar deneyin."
            )

    def ilk_giris_sifresi_degisti(self):
        self.sifre_penceresi.close()
        self.kullanici_input.clear()
        self.sifre_input.clear()
        self.goster.setChecked(False)
        self.hata_lbl.hide()
        self.show()
        self.kullanici_input.setFocus()

    def ilk_giris_iptal(self):
        self.sifre_input.clear()
        self.goster.setChecked(False)
        self.show()
        self.sifre_input.setFocus()

    def ekrana_ortala(self):
        """Giriş penceresini bulunduğu (yoksa imlecin olduğu) ekranın çalışma alanının tam ortasına taşır."""
        ekran = (self.screen() if self.isVisible() else None) or QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if ekran is None:
            return
        alan = ekran.availableGeometry()
        cerceve = self.frameGeometry()
        sol = alan.center().x() - cerceve.width() // 2
        ust = alan.center().y() - cerceve.height() // 2
        self.move(max(alan.left(), sol), max(alan.top(), ust))

    def oturum_kapandi(self):
        self.kullanici_input.setFocus()
        self.show()
        self.ekrana_ortala()
        QTimer.singleShot(0, self.ekrana_ortala)    # çerçeve boyutu kesinleşince bir kez daha

    def kilitle(self, saniye):
        import time

        if hasattr(self, "zamanlayici"):
            self.zamanlayici.stop()

        self.kilit_bitis_monotonik = time.monotonic() + max(1, saniye)

        self.giris_btn.setEnabled(False)
        self.kullanici_input.setEnabled(False)
        self.sifre_input.setEnabled(False)

        self.zamanlayici = QTimer(self)
        self.zamanlayici.timeout.connect(self.kilit_guncelle)
        self.kilit_guncelle()
        self.zamanlayici.start(1000)

    def kilit_guncelle(self):
        import time
        import math

        kalan = max(
            0,
            math.ceil(self.kilit_bitis_monotonik - time.monotonic())
        )

        if kalan == 0:
            self.zamanlayici.stop()
            self.giris_btn.setEnabled(True)
            self.kullanici_input.setEnabled(True)
            self.sifre_input.setEnabled(True)
            self.hata_lbl.hide()
            self.kullanici_input.setFocus()
            return

        dakika, saniye = divmod(kalan, 60)

        self.hata_goster(
            f"Çok fazla hatalı deneme. "
            f"{dakika:02d}:{saniye:02d} sonra tekrar deneyebilirsiniz."
        )


if __name__ == "__main__":
    from client.qt_dil import turkce_ceviriyi_yukle
    gunlugu_kur()
    app = QApplication(sys.argv)
    if not turkce_ceviriyi_yukle(app):
        logger.warning("Qt Türkçe çevirisi yüklenemedi.")
    app.setStyle("Fusion")
    app.setStyleSheet(ACILIR_OK_STILI + KAYDIRMA_CUBUGU_STILI)      # uygulama genelinde: ana pencereye bağlı olmayan pencereler dahil tüm açılır kutularda aşağı ok
    tarih_kutusu_stili.uygulamaya_kur()                              # tüm tarih kutularında ortak görünüm
    donem_ipucu.uygulamaya_kur()                                     # 'Tarih Aralığı' öğesi olan her açılır listeye fare ipucu
    ok_tuslari.uygulamaya_kur()                      # yukarı/aşağı ok: tabloda satır değiştirir, sayfada kaydırır
    kopyalama.uygulamaya_kur()                       # tabloda Ctrl+C / sağ tık Kopyala; düz yazılar fareyle seçilebilir
    tekerlek.uygulamaya_kur()                        # fare tekerleği tarih/sayı/seçim kutularının değerini değiştirmez
    pencere = LoginEkrani()
    pencere.show()
    sys.exit(app.exec())