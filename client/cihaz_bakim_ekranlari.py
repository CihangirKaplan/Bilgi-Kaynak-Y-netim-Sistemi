from client.diyalog_tabani import KaydirmaliDiyalog
import logging
import math
from client.api_yoneticisi import istek_hatasi_metni, hata_detayi_metni
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, QHeaderView,
    QMessageBox, QDialog, QFormLayout, QComboBox, QDateEdit,
    QLineEdit, QTextEdit, QFrame
)
from PySide6.QtCore import Qt, QDate, QEvent
from client.tablo_tasarimi import cihaz_hucresi_uygula, cihaz_ipucu, cihaz_siralama_adi
from client.tablo_siralama import SIRALAMA_ROLU
from client.rezervasyon_cakisma_uyarisi import cakisma_cozumlu_istek
from client.tekrar_uyari_alanlari import TekrarUyariAlanlari
from client.plan_secimi import PlanSecimi
from client.api_yoneticisi import (
    oturum_kontrollu_istek,
    oturum_hatasi_mi,
    api_hata_mesaji,
)
from client.tablo_tasarimi import hap_sutununu_sigdir, hizli_doldur, daha_fazla_dugmesi, tablo_dolgusunu_daralt
from client.tablo_tasarimi import cift_tikla_ac, satira_kimlik_ata, tehlike_dugmesi
from client.tablo_tasarimi import (FORM_STIL, tablo_olustur, metin_item, hap, islem_butonlari, sil_onayi,
                            sayi_cipi, tarih_goster, kalan_gun_hapi, sayfa_basligi,
                            yenile_butonu_olustur, bos_mesaj_olustur)
from client.bakim_kalibrasyon_sayfasi import cihaz_basina_son_kayitlar, hatirlatma_ipucu_ekle, yenisi_yapildi_hapi
from client.bildirim_toast import basari_bildirimi
from client.liste_excel import excel_dugmesi_olustur, tablodan_excele_aktar
from client.liste_siniri import ListeSiniri, daha_fazla_guncelle, kisaltma_ipucu, liste_toplami, toplam_etiketi

logger = logging.getLogger(__name__)

ISLEM_SUTUNU = 6          # ✎ / 🗑 düğmeleri


def bakim_sira_anahtari(kayit):
    """Bakımın başlangıç tarihi (yoksa kayıt tarihi): ana paneldeki "her cihazın son bakımı" sıralamasıyla aynı."""
    return str(kayit.get("bakim_baslangic_tarihi") or kayit.get("bakim_tarihi") or "")[:10]

BAKIM_CAKISMA_METINLERI = (
    "Bu tarihlerde rezervasyon var",
    "Cihaz bu tarihlerde bakımda olacağı için aşağıdaki rezervasyonlarla çakışıyor. "
    "Bakımı kaydetmek için gerekli olanları iptal edebilirsiniz.",
    "Bakımı kaydet",
)


def tarihleri_denetle(ust, baslangic, bitis, sonraki):
    """Formdaki bakım tarihlerini sunucuya göndermeden önce denetler; sorun varsa nedenini söyler ve False döner."""
    if bitis < baslangic:
        QMessageBox.warning(ust, "Tarih", "Bakım bitiş tarihi, başlangıç tarihinden önce olamaz.")
        return False
    if baslangic.daysTo(bitis) > 366:
        QMessageBox.warning(ust, "Tarih", "Bakım süresi bir yılı geçemez. Başlangıç ve bitiş tarihlerini kontrol edin.")
        return False
    if sonraki <= bitis:
        QMessageBox.warning(ust, "Tarih", "Sonraki bakım tarihi, bakım bitiş tarihinden sonra olmalıdır.")
        return False
    return True



MALIYET_UYARISI = "Maliyet anlaşılamadı. Yalnızca rakam girin; örnek: 1250 ya da 1.250,50 (boş bırakılırsa 0 TL)."


def maliyet_coz(metin):
    """Maliyet kutusundaki yazıyı sayıya çevirir: 10.000,50 / 10000 / 10,50 / 1250.5 anlaşılır; boş = 0.
    Anlaşılamayan, eksi ya da sonsuz değerde None döner (eskiden sessizce 0 TL kaydediliyordu)."""
    metin = (metin or "").strip().replace(" ", "").replace("₺", "").replace("TL", "").replace("tl", "")
    if not metin:
        return 0.0
    if '.' in metin and ',' in metin:
        metin = metin.replace('.', '').replace(',', '.')
    elif '.' in metin and len(metin.split('.')[-1]) == 3:
        metin = metin.replace('.', '')
    else:
        metin = metin.replace(',', '.')
    try:
        maliyet = float(metin)
    except ValueError:
        return None
    if not math.isfinite(maliyet) or maliyet < 0:
        return None
    return maliyet

class YeniBakimFormu(KaydirmaliDiyalog):
    def __init__(self, api_url, token, parent=None, cihaz_id=None, plan_id=None, islem_metni=None):
        """cihaz_id / plan_id verilirse (plandan "kayıt aç" kısayolu) cihaz ve bağlı plan seçili açılır; islem_metni boş alanı doldurur."""
        super().__init__(parent)
        self.api_url = api_url
        self.token = token
        self._on_cihaz_id, self._on_plan_id, self._on_islem = cihaz_id, plan_id, islem_metni

        self.setWindowTitle("Yeni Bakım Kaydı")
        self.setMinimumWidth(450)   # yükseklik içeriğe göre otomatik

        self.setStyleSheet(FORM_STIL)

        layout, alt_yerlesim = self.kaydirmali_kur()      # alanlar kaydırılır; düğmeler altta sabit kalır

        form_layout = QFormLayout()
        form_layout.setSpacing(10)

        self.cmb_cihaz = QComboBox()
        self.txt_kisi = QLineEdit()
        self.txt_kisi.setMaxLength(100)
        self.txt_islem = QTextEdit()
        self.txt_islem.setMaximumHeight(80)
        self.txt_maliyet = QLineEdit("0")

        # Başlangıç ve bitiş tarihleri
        self.dt_baslangic = QDateEdit(QDate.currentDate())
        self.dt_baslangic.setCalendarPopup(True)

        self.dt_bitis = QDateEdit(QDate.currentDate())
        self.dt_bitis.setCalendarPopup(True)

        self.dt_sonraki_bakim = QDateEdit(QDate.currentDate().addMonths(6))
        self.dt_sonraki_bakim.setCalendarPopup(True)

        form_layout.addRow("Cihaz (*):", self.cmb_cihaz)
        form_layout.addRow("Bakım Yapan Kişi (*):", self.txt_kisi)
        form_layout.addRow("Yapılan İşlem (*):", self.txt_islem)
        form_layout.addRow("Maliyet (₺):", self.txt_maliyet)
        form_layout.addRow("Başlangıç Tarihi (*):", self.dt_baslangic)
        form_layout.addRow("Bitiş Tarihi (*):", self.dt_bitis)

        # Tekrar aralığı seçilince sonraki tarih kendiliğinden hesaplanır; uyarı süresi zil/dashboard içindir.
        self.tekrar = TekrarUyariAlanlari(self.dt_bitis, self.dt_sonraki_bakim, "Sonraki bakım", varsayilan_ay=6)
        # Cihazın bakım planı varsa kayıt ona bağlanabilir (tarih ve bildirim plandan gelir).
        self.plan_secimi = PlanSecimi(self.api_url, self.token, False, self.cmb_cihaz, self.dt_bitis, self.tekrar, self)
        self.plan_secimi.satirlari_ekle(form_layout)
        self.tekrar.satirlari_ekle(form_layout, "Sonraki bakım:")

        layout.addLayout(form_layout)

        self.lbl_cihaz_hatasi = QLabel()
        self.lbl_cihaz_hatasi.setWordWrap(True)
        self.lbl_cihaz_hatasi.setStyleSheet("color: #B42318;")
        self.lbl_cihaz_hatasi.hide()
        layout.addWidget(self.lbl_cihaz_hatasi)

        self.btn_kaydet = QPushButton("Kaydet")
        self.btn_kaydet.setObjectName("kaydet")
        self.btn_kaydet.setCursor(Qt.PointingHandCursor)
        self.btn_kaydet.clicked.connect(self.kaydet)
        self.btn_kaydet.setEnabled(False)
        alt_yerlesim.addWidget(self.btn_kaydet)

        self.cihazlari_yukle()
        self.on_secimi_uygula()

    def cihazlari_yukle(self):
        self.btn_kaydet.setEnabled(False)
        self.cmb_cihaz.clear()
        self.lbl_cihaz_hatasi.hide()

        try:
            cevap = oturum_kontrollu_istek(
                "GET",
                f"{self.api_url}/api/cihazlar",
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=10,
            )

            if oturum_hatasi_mi(cevap):
                return

            if cevap.status_code != 200:
                self.lbl_cihaz_hatasi.setText(api_hata_mesaji(cevap))
                self.lbl_cihaz_hatasi.show()
                return

            cihazlar = cevap.json()

            if not isinstance(cihazlar, list):
                raise ValueError("Geçersiz cihaz listesi")

            if not cihazlar:
                self.lbl_cihaz_hatasi.setText(
                    "Sistemde kayıtlı cihaz bulunmamaktadır."
                )
                self.lbl_cihaz_hatasi.show()
                return

            for cihaz in cihazlar:
                self.cmb_cihaz.addItem(
                    f"{cihaz['envanter_kodu']} - {cihaz['cihaz_adi']}",
                    cihaz["cihaz_id"],
                )

            self.btn_kaydet.setEnabled(True)

        except Exception as hata:
            self.cmb_cihaz.clear()
            self.lbl_cihaz_hatasi.setText(
                api_hata_mesaji(hata=hata)
            )
            self.lbl_cihaz_hatasi.show()

    def on_secimi_uygula(self):
        """Plandan açılmışsa cihazı, bağlı planı ve yapılacak işlemi seçili getirir (kullanıcı değiştirebilir)."""
        if self._on_cihaz_id is not None:
            sira = self.cmb_cihaz.findData(self._on_cihaz_id)
            if sira >= 0:
                self.cmb_cihaz.setCurrentIndex(sira)                   # plan listesi kendiliğinden yenilenir
                if self._on_plan_id is not None:
                    plan_sira = self.plan_secimi.cmb_plan.findData(self._on_plan_id)
                    if plan_sira >= 0:
                        self.plan_secimi.cmb_plan.setCurrentIndex(plan_sira)
        if self._on_islem and not self.txt_islem.toPlainText().strip():
            self.txt_islem.setPlainText(self._on_islem)


    def kaydet(self):
        maliyet = maliyet_coz(self.txt_maliyet.text())
        if maliyet is None:
            QMessageBox.warning(self, "Uyarı", MALIYET_UYARISI)
            return

        veri = {
            "cihaz_id": self.cmb_cihaz.currentData(),
            "bakim_yapan_kisi": self.txt_kisi.text().strip(),
            "yapilan_islem": self.txt_islem.toPlainText().strip(),
            "maliyet": maliyet,
            "bakim_baslangic_tarihi": self.dt_baslangic.date().toString("yyyy-MM-dd"),
            "bakim_bitis_tarihi": self.dt_bitis.date().toString("yyyy-MM-dd"),
            "sonraki_bakim_tarihi": self.dt_sonraki_bakim.date().toString("yyyy-MM-dd"),
            "uyari_suresi_gun": self.tekrar.uyari_suresi()
        }
        if self.plan_secimi.plan_id() is not None:
            veri["plan_id"] = self.plan_secimi.plan_id()

        if not veri["bakim_yapan_kisi"] or not veri["yapilan_islem"]:
            QMessageBox.warning(self, "Uyarı", "Kişi ve Yapılan İşlem alanları zorunludur.")
            return
        if not tarihleri_denetle(self, self.dt_baslangic.date(), self.dt_bitis.date(), self.dt_sonraki_bakim.date()):
            return

        try:
            res = cakisma_cozumlu_istek(self, "POST", f"{self.api_url}/api/bakimlar", veri, {"Authorization": f"Bearer {self.token}"}, *BAKIM_CAKISMA_METINLERI)
            if res is None or oturum_hatasi_mi(res):
                return
            if res.status_code == 201:
                basari_bildirimi(self, "Bakım kaydı başarıyla eklendi.")
                self.accept()
            else:
                # Sunucunun verdiği neden kullanıcıya gösterilir.
                hata_mesaji = hata_detayi_metni(res, "Bilinmeyen Sunucu Hatası")
                QMessageBox.warning(self, "Hata", f"Kayıt yapılamadı!\n\nSebep: {hata_mesaji}")
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Sunucu hatası: {istek_hatasi_metni(e)}")

class BakimDuzenleFormu(KaydirmaliDiyalog):
    def __init__(self, api_url, token, bakim_verisi, parent=None, sil_fn=None):
        super().__init__(parent)
        self.api_url = api_url
        self.token = token
        self.bakim_verisi = bakim_verisi
        self.sil_fn = sil_fn                      # verilirse pencerenin altında 'sil' düğmesi görünür

        self.setWindowTitle("Bakım Kaydını Düzenle")
        self.setMinimumWidth(450)   # yükseklik içeriğe göre otomatik

        self.setStyleSheet(FORM_STIL)

        layout, alt_yerlesim = self.kaydirmali_kur()      # alanlar kaydırılır; düğmeler altta sabit kalır

        form_layout = QFormLayout()
        form_layout.setSpacing(15)

        self.txt_cihaz = QLineEdit(bakim_verisi.get("cihaz_adi", ""))
        self.txt_cihaz.setReadOnly(True)
        self.txt_kisi = QLineEdit(bakim_verisi.get("bakim_yapan_kisi", ""))
        self.txt_kisi.setMaxLength(100)

        maliyet_str = str(bakim_verisi.get("maliyet", "0.0"))
        self.txt_maliyet = QLineEdit(maliyet_str)

        self.txt_islem = QTextEdit(bakim_verisi.get("yapilan_islem", ""))
        self.txt_islem.setMaximumHeight(80)

        # --- TARİHLERİ GÜVENLİ ÇEKME (Hiçbir şekilde patlamaz) ---
        baslangic_str = bakim_verisi.get("bakim_baslangic_tarihi") or bakim_verisi.get("bakim_tarihi") or QDate.currentDate().toString("yyyy-MM-dd")
        bitis_str = bakim_verisi.get("bakim_bitis_tarihi") or baslangic_str
        sonraki_str = bakim_verisi.get("sonraki_bakim_tarihi") or QDate.currentDate().addMonths(6).toString("yyyy-MM-dd")

        self.dt_baslangic = QDateEdit(QDate.fromString(str(baslangic_str)[:10], "yyyy-MM-dd"))
        self.dt_baslangic.setCalendarPopup(True)

        self.dt_bitis = QDateEdit(QDate.fromString(str(bitis_str)[:10], "yyyy-MM-dd"))
        self.dt_bitis.setCalendarPopup(True)

        self.dt_sonraki_bakim = QDateEdit(QDate.fromString(str(sonraki_str)[:10], "yyyy-MM-dd"))
        self.dt_sonraki_bakim.setCalendarPopup(True)

        form_layout.addRow("Cihaz (Değiştirilemez):", self.txt_cihaz)
        form_layout.addRow("Bakımı Yapan Kişi (*):", self.txt_kisi)
        form_layout.addRow("Maliyet (₺):", self.txt_maliyet)
        form_layout.addRow("Yapılan İşlem (*):", self.txt_islem)
        form_layout.addRow("Başlangıç Tarihi (*):", self.dt_baslangic)
        form_layout.addRow("Bitiş Tarihi (*):", self.dt_bitis)

        # Kayıtlı tarih korunur ("Elle gireceğim"); aralık seçilirse bitişe göre yeniden hesaplanır.
        self.tekrar = TekrarUyariAlanlari(self.dt_bitis, self.dt_sonraki_bakim, "Sonraki bakım",
                                          uyari_suresi=bakim_verisi.get("uyari_suresi_gun", 30))
        self.tekrar.satirlari_ekle(form_layout, "Sonraki bakım:")

        layout.addLayout(form_layout)

        btn_kaydet = QPushButton("Değişiklikleri Kaydet")
        btn_kaydet.setObjectName("kaydet")
        btn_kaydet.setCursor(Qt.PointingHandCursor)
        btn_kaydet.clicked.connect(self.kaydet)
        alt_yerlesim.addWidget(btn_kaydet)
        self.btn_sil = None
        if sil_fn:
            self.btn_sil = tehlike_dugmesi("Bu bakım kaydını sil", self.sil)
            alt_yerlesim.addWidget(self.btn_sil)

    def sil(self):
        if self.sil_fn and self.sil_fn():
            self.accept()

    def kaydet(self):
        maliyet = maliyet_coz(self.txt_maliyet.text())
        if maliyet is None:
            QMessageBox.warning(self, "Uyarı", MALIYET_UYARISI)
            return

        veri = {
            "bakim_yapan_kisi": self.txt_kisi.text().strip(),
            "yapilan_islem": self.txt_islem.toPlainText().strip(),
            "maliyet": maliyet,
            "bakim_baslangic_tarihi": self.dt_baslangic.date().toString("yyyy-MM-dd"),
            "bakim_bitis_tarihi": self.dt_bitis.date().toString("yyyy-MM-dd"),
            "sonraki_bakim_tarihi": self.dt_sonraki_bakim.date().toString("yyyy-MM-dd"),
            "uyari_suresi_gun": self.tekrar.uyari_suresi()
        }

        if not veri["bakim_yapan_kisi"] or not veri["yapilan_islem"]:
            QMessageBox.warning(self, "Uyarı", "Kişi ve Yapılan İşlem alanları zorunludur.")
            return
        if not tarihleri_denetle(self, self.dt_baslangic.date(), self.dt_bitis.date(), self.dt_sonraki_bakim.date()):
            return

        try:
            res = cakisma_cozumlu_istek(self, "PUT", f"{self.api_url}/api/bakimlar/{self.bakim_verisi['bakim_id']}", veri, {"Authorization": f"Bearer {self.token}"}, *BAKIM_CAKISMA_METINLERI)
            if res is None or oturum_hatasi_mi(res):
                return
            if res.status_code == 200:
                basari_bildirimi(self, "Bakım kaydı başarıyla güncellendi.")
                self.accept()
            else:
                hata_mesaji = hata_detayi_metni(res, "Bilinmeyen Sunucu Hatası")
                QMessageBox.warning(self, "Hata", f"Güncelleme yapılamadı!\n\nSebep: {hata_mesaji}")
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Sunucu hatası: {istek_hatasi_metni(e)}")

YAPILAN_ISLEM_EN_AZ = 126                                                    # "YAPILAN İŞLEM" başlığı ve iki satırlık metin bu genişlikte kesilmeden okunur


class BakimYonetimEkrani(QWidget):
    """Bakım kayıtlarının listelendiği, aranabilir ve silinebilir tablo ekranı."""
    def __init__(self, api_url, token, yetkili_mi=True):
        super().__init__()
        self.api_url = api_url
        self.token = token
        self.yetkili_mi = yetkili_mi            # False: yalnızca görüntüleme (düzenle/sil düğmeleri ve çift tıkla düzenleme yok)
        self.basliklar = {"Authorization": f"Bearer {token}"}
        self.bakim_detaylari = {}
        self.arayuzu_olustur()

    def arayuzu_olustur(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        self.arama = QLineEdit()
        self.arama.setPlaceholderText("🔍  Cihaz, kişi veya işlem ara...")
        self.arama.textChanged.connect(self.filtrele)

        self.cip_toplam = sayi_cipi("0 kayıt")
        self.cip_yaklasan = sayi_cipi("0 yaklaşan", "#854D0E", "#FEF3C7")
        self.cip_gecmis = sayi_cipi("0 gecikmiş", "#991B1B", "#FEE2E2")
        self.liste_siniri = ListeSiniri()
        self.dahafazla_btn = daha_fazla_dugmesi(self.daha_fazla_yukle)

        layout.addWidget(sayfa_basligi(
            "Bakım Geçmişi", "Yapılan bakımlar. Sonraki bakım tarihi her cihazın en son kaydında izlenir.",
            self.arama, yenile_butonu_olustur(self.verileri_yukle),
            [self.cip_toplam, self.cip_yaklasan, self.cip_gecmis, self.dahafazla_btn],
            ek_butonlar=[excel_dugmesi_olustur(self.excele_aktar)]))

        self.tablo = tablo_olustur(["CİHAZ", "YAPAN KİŞİ", "YAPILAN İŞLEM", "MALİYET",
                                    "BAKIM TARİHİ", "SONRAKİ BAKIM", "İŞLEM"], ortali=True)
        tablo_dolgusunu_daralt(self.tablo, 10)                                 # dar dolgu: 1366 px'te İŞLEM sütunu pencere dışında kalmasın
        self.tablo.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)          # çok dar pencerede bile sağdaki sütunlara kaydırarak ulaşılır
        kb = self.tablo.horizontalHeader()
        kb.setSectionResizeMode(0, QHeaderView.Fixed)                          # uzun cihaz adı sütunu şişirmesin ("…" ile kısalır, ipucunda tam)
        self.tablo.setColumnWidth(0, 165)
        cihaz_hucresi_uygula(self.tablo, 0)                                    # ad üstte (kalın), envanter kodu altta (gri)
        kb.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        kb.setSectionResizeMode(2, QHeaderView.Interactive)                    # genişliği islem_sutununu_ayarla belirler (en az YAPILAN_ISLEM_EN_AZ)
        kb.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        kb.setSectionResizeMode(4, QHeaderView.Fixed)                          # "24.11.2026 – 25.11.2026" iki satıra sarılır; tek satır sütunu şişiriyordu
        self.tablo.setColumnWidth(4, 128)
        kb.setSectionResizeMode(5, QHeaderView.Fixed)
        kb.setSectionResizeMode(ISLEM_SUTUNU, QHeaderView.Fixed)
        self.tablo.setColumnWidth(5, 230)
        self.tablo.setColumnWidth(ISLEM_SUTUNU, 110)

        self.tablo.viewport().installEventFilter(self)                         # tablo genişliği değişince YAPILAN İŞLEM sütunu yeniden ayarlanır
        cift_tikla_ac(self.tablo, self.bakim_duzenle_ac)                       # satıra çift tıklayınca düzenleme açılır (yalnızca yetkililer: satıra kimlik atanır)
        self.tablo.setColumnHidden(ISLEM_SUTUNU, not self.yetkili_mi)
        self.bos_mesaj = bos_mesaj_olustur("Henüz bakım kaydı yok. Üstteki “Bakım Kaydı” butonuyla ekleyebilirsiniz.")

        kart = QFrame()
        kart.setObjectName("kart")
        kl = QVBoxLayout(kart)
        kl.setContentsMargins(8, 8, 8, 8)
        kl.addWidget(self.tablo)
        kl.addWidget(self.bos_mesaj)
        layout.addWidget(kart, 1)

        self.verileri_yukle()

    def excele_aktar(self):
        """Ekranda görünen bakım kayıtlarını Excel'e aktarır (arama süzgecine uyanlar)."""
        tablodan_excele_aktar(
            self, self.tablo, "Cihaz Bakım Kayıtları", "cihaz_bakim_kayitlari",
            [("Envanter Kodu", 0, "cihaz_kodu"), ("Cihaz Adı", 0, "cihaz_adi"), ("Yapan Kişi", 1, "metin"), ("Yapılan İşlem", 2, "metin"),
             ("Maliyet", 3, "metin"), ("Bakım Tarihi", 4, "metin"), ("Sonraki Bakım", 5, "metin")],
            "BAKIM", self.api_url, self.token,
            filtre_ozeti=[("Arama", self.arama.text().strip() or "Yok")], sayfa_adi="Bakımlar",
            aciklama="Cihaz bakım kayıtları (ekranda görünen kayıtlar).",
        )

    def verileri_yukle(self):
        self.tablo.setRowCount(0)
        self.bakim_detaylari.clear()
        yaklasan = gecmis = 0
        try:
            res = oturum_kontrollu_istek("GET", f"{self.api_url}/api/bakimlar", headers=self.basliklar, params=self.liste_siniri.parametreler(), timeout=10)
            if oturum_hatasi_mi(res):
                return
            res.raise_for_status()
            bakimlar = res.json()
            toplam = liste_toplami(res, len(bakimlar))
        except Exception as e:
            logger.warning("Bakım listesi yüklenemedi: %s", e)
            self.bos_mesaj.setText("Bakım kayıtları yüklenemedi. Sunucu bağlantısını kontrol edin.")
            self.bos_mesaj.show()
            self.tablo.hide()
            return

        son_kayitlar = cihaz_basina_son_kayitlar(bakimlar, "bakim_id", bakim_sira_anahtari)
        with hizli_doldur(self.tablo):
            self.tablo.setRowCount(len(bakimlar))
            for i, b in enumerate(bakimlar):
                self.bakim_detaylari[b["bakim_id"]] = b

                maliyet = float(b.get("maliyet") or 0.0)
                maliyet_metni = f"{maliyet:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " ₺"

                bas = tarih_goster(b.get("bakim_baslangic_tarihi") or b.get("bakim_tarihi"))
                bit = tarih_goster(b.get("bakim_bitis_tarihi"))
                tarih_metni = bas if bas == bit else f"{bas} – {bit}"

                cihaz_item = metin_item(b.get("cihaz_adi", ""), kalin=True)
                cihaz_item.setToolTip(cihaz_ipucu(b.get("cihaz_adi", ""), f"Yerine getirilen plan: {b['plan_adi']}" if b.get("plan_adi") else ""))
                cihaz_item.setData(SIRALAMA_ROLU, cihaz_siralama_adi(b.get("cihaz_adi", "")))          # sıralama cihaz adına göre
                cihaz_item.setData(Qt.UserRole, b["bakim_id"])
                self.tablo.setItem(i, 0, cihaz_item)
                self.tablo.setItem(i, 1, metin_item(b.get("bakim_yapan_kisi", "")))
                self.tablo.setItem(i, 2, metin_item(b.get("yapilan_islem", "")))
                self.tablo.setItem(i, 3, metin_item(maliyet_metni, ortala=True))
                self.tablo.setItem(i, 4, metin_item(tarih_metni, ortala=True))

                # Sonraki tarih yalnızca cihazın EN SON bakımında izlenir (ana paneldeki bildirimle aynı kural); eski kayıt "Yenisi yapıldı" olur
                # ve yaklaşan/gecikmiş sayısına girmez. Hatırlatma süresi rozetin ipucundadır.
                sonraki = b.get("sonraki_bakim_tarihi")
                if b["bakim_id"] not in son_kayitlar:
                    widget = yenisi_yapildi_hapi("bakım")
                elif sonraki and sonraki != "Belirtilmedi":
                    widget, durum = kalan_gun_hapi(sonraki, b.get("uyari_suresi_gun", 30))
                    yaklasan += durum == "yaklasiyor"
                    gecmis += durum == "gecmis"
                    hatirlatma_ipucu_ekle(widget, b.get("uyari_suresi_gun"))
                else:
                    widget = hap("Planlanmadı", "#6B7280", "#F3F4F6")
                self.tablo.setCellWidget(i, 5, widget)

                if self.yetkili_mi:
                    self.tablo.setCellWidget(i, ISLEM_SUTUNU, islem_butonlari(
                        lambda _=False, b_id=b["bakim_id"]: self.bakim_duzenle_ac(b_id),
                        lambda _=False, b_id=b["bakim_id"]: self.bakim_sil(b_id)))
                    satira_kimlik_ata(self.tablo, i, b["bakim_id"])

        self.cip_toplam.setText(toplam_etiketi(len(bakimlar), toplam))
        self.cip_toplam.setToolTip(kisaltma_ipucu(len(bakimlar), toplam))
        daha_fazla_guncelle(self.dahafazla_btn, self.liste_siniri, len(bakimlar), toplam)
        self.cip_yaklasan.setText(f"{yaklasan} yaklaşan")
        self.cip_gecmis.setText(f"{gecmis} gecikmiş")
        self.bos_mesaj.setText("Henüz bakım kaydı yok. Üstteki “Bakım Kaydı” butonuyla ekleyebilirsiniz.")
        hap_sutununu_sigdir(self.tablo, 5, en_az=120)            # "Planlanmadı" / "tarih · N gün gecikti" rozeti kesilmesin
        hap_sutununu_sigdir(self.tablo, ISLEM_SUTUNU, en_az=60)  # ✎ / 🗑 düğmeleri sağdan kırpılmasın
        self.islem_sutununu_ayarla()
        self.bos_mesaj.setVisible(not bakimlar)
        self.tablo.setVisible(bool(bakimlar))
        self.filtrele(self.arama.text())

    def daha_fazla_yukle(self):
        """Listeyi, en yeni kayıtlardan başlayarak ADIM kadar daha uzatır (en çok sunucunun üst sınırına kadar)."""
        self.liste_siniri.artir()
        self.verileri_yukle()

    def islem_sutununu_ayarla(self):
        """YAPILAN İŞLEM sütunu kalan genişliği alır ama en az YAPILAN_ISLEM_EN_AZ olur (dar pencerede başlığı ezilip kesilmesin);
        sığmazsa yatay kaydırma çubuğu çıkar ve sağdaki SONRAKİ BAKIM / İŞLEM sütunlarına kaydırarak ulaşılır."""
        kb = self.tablo.horizontalHeader()
        diger = sum(kb.sectionSize(i) for i in range(kb.count()) if i != 2 and not kb.isSectionHidden(i))
        self.tablo.setColumnWidth(2, max(YAPILAN_ISLEM_EN_AZ, self.tablo.viewport().width() - diger))

    def eventFilter(self, kaynak, olay):
        if kaynak is self.tablo.viewport() and olay.type() == QEvent.Resize:
            self.islem_sutununu_ayarla()
        return super().eventFilter(kaynak, olay)

    def filtrele(self, metin):
        """Cihaz, kişi ve işlem sütunlarında arama yapar."""
        aranan = metin.strip().lower()
        for satir in range(self.tablo.rowCount()):
            icerik = " ".join(
                (self.tablo.item(satir, k).text() if self.tablo.item(satir, k) else "")
                for k in (0, 1, 2)).lower()
            self.tablo.setRowHidden(satir, aranan not in icerik)

    def yeni_bakim_ekle(self):
        form = YeniBakimFormu(self.api_url, self.token, self)
        if form.exec():
            self.verileri_yukle()

    def bakim_duzenle_ac(self, bakim_id):
        secili_bakim = self.bakim_detaylari.get(bakim_id)
        if secili_bakim:
            form = BakimDuzenleFormu(self.api_url, self.token, secili_bakim, self, sil_fn=lambda: self.bakim_sil(bakim_id))
            if form.exec():
                self.verileri_yukle()

    def bakim_sil(self, bakim_id):
        """Onay ister ve kaydı siler; silindiyse True döner (düzenleme penceresi buna bakıp kapanır)."""
        kayit = self.bakim_detaylari.get(bakim_id)
        if not kayit:
            return False
        if not sil_onayi(self, "Bakım Kaydını Sil",
                         f"“{kayit.get('cihaz_adi', '')}” cihazının bu bakım kaydı silinsin mi?"):
            return False
        try:
            res = oturum_kontrollu_istek("DELETE", f"{self.api_url}/api/bakimlar/{bakim_id}", headers=self.basliklar, timeout=10)
            if oturum_hatasi_mi(res):
                return False
            if res.status_code == 200:
                self.verileri_yukle()
                return True
            hata = hata_detayi_metni(res, "Bilinmeyen hata")
            QMessageBox.warning(self, "Silinemedi", hata)
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Sunucuya ulaşılamadı: {istek_hatasi_metni(e)}")
        return False