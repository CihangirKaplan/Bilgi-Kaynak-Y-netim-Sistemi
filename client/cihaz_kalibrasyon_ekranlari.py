from client.diyalog_tabani import KaydirmaliDiyalog
import logging
from client.api_yoneticisi import istek_hatasi_metni, hata_detayi_metni
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, QHeaderView,
    QMessageBox, QDialog, QFormLayout, QComboBox, QDateEdit,
    QLineEdit, QFrame
)
from PySide6.QtCore import Qt, QDate
from client.tablo_tasarimi import cihaz_hucresi_uygula, cihaz_ipucu, cihaz_siralama_adi
from client.tablo_siralama import SIRALAMA_ROLU
from client.rezervasyon_cakisma_uyarisi import cakisma_cozumlu_istek
from client.tekrar_uyari_alanlari import TekrarUyariAlanlari
from client.plan_secimi import PlanSecimi
from client.api_yoneticisi import api_hata_mesaji
from client.api_yoneticisi import (
    oturum_kontrollu_istek,
    oturum_hatasi_mi,
)
from client.tablo_tasarimi import hap_sutununu_sigdir, hizli_doldur, daha_fazla_dugmesi
from client.tablo_tasarimi import cift_tikla_ac, satira_kimlik_ata, tehlike_dugmesi
from client.tablo_tasarimi import (FORM_STIL, tablo_olustur, metin_item, islem_butonlari, sil_onayi, sayi_cipi,
                            tarih_goster, kalan_gun_hapi, sayfa_basligi, yenile_butonu_olustur,
                            bos_mesaj_olustur)
from client.bildirim_toast import basari_bildirimi
from client.liste_excel import excel_dugmesi_olustur, tablodan_excele_aktar
from client.liste_siniri import ListeSiniri, daha_fazla_guncelle, kisaltma_ipucu, liste_toplami, toplam_etiketi

from client.bakim_kalibrasyon_sayfasi import cihaz_basina_son_kayitlar, hatirlatma_ipucu_ekle, yenisi_yapildi_hapi

logger = logging.getLogger(__name__)

ISLEM_SUTUNU = 5          # ✎ / 🗑 düğmeleri


def kalibrasyon_sira_anahtari(kayit):
    """Geçerlilik tarihi: ana panel de her cihazın geçerliliği en ileri olan sertifikasına bakar."""
    return str(kayit.get("gecerlilik_tarihi") or "")[:10]

KALIBRASYON_CAKISMA_METINLERI = (
    "Bu tarihlerde rezervasyon var",
    "Cihaz bu tarihlerde kalibrasyonda olacağı için aşağıdaki rezervasyonlarla çakışıyor. "
    "Kalibrasyonu kaydetmek için gerekli olanları iptal edebilirsiniz.",
    "Kalibrasyonu kaydet",
)

class YeniKalibrasyonFormu(KaydirmaliDiyalog):
    def __init__(self, api_url, token, parent=None, cihaz_id=None, plan_id=None):
        """cihaz_id / plan_id verilirse (plandan "kayıt aç" kısayolu) cihaz ve bağlı plan seçili açılır."""
        super().__init__(parent)
        self.api_url = api_url
        self.token = token
        self._on_cihaz_id, self._on_plan_id = cihaz_id, plan_id

        self.setWindowTitle("Yeni Kalibrasyon Kaydı")
        self.setMinimumWidth(450)   # yükseklik içeriğe göre otomatik

        self.setStyleSheet(FORM_STIL)

        layout, alt_yerlesim = self.kaydirmali_kur()      # alanlar kaydırılır; düğmeler altta sabit kalır
        form = QFormLayout()
        form.setSpacing(10)

        self.cmb_cihaz = QComboBox()
        self.txt_kurum = QLineEdit()
        self.txt_kurum.setMaxLength(100)
        self.txt_kurum.setPlaceholderText("Örn: TSE, Kalibro A.Ş...")
        self.txt_sertifika = QLineEdit()
        self.txt_sertifika.setMaxLength(100)
        self.txt_sertifika.setPlaceholderText("Sertifika veya Belge No...")
        self.dt_gecerlilik = QDateEdit(QDate.currentDate().addYears(1))
        self.dt_gecerlilik.setCalendarPopup(True)

        # Başlangıç ve bitiş tarihleri
        self.dt_baslangic = QDateEdit(QDate.currentDate())
        self.dt_baslangic.setCalendarPopup(True)

        self.dt_bitis = QDateEdit(QDate.currentDate())
        self.dt_bitis.setCalendarPopup(True)

        form.addRow("Cihaz (*):", self.cmb_cihaz)
        form.addRow("Yapan Kurum (*):", self.txt_kurum)
        form.addRow("Sertifika No (*):", self.txt_sertifika)
        form.addRow("Başlangıç Tarihi (*):", self.dt_baslangic)
        form.addRow("Bitiş Tarihi (*):", self.dt_bitis)

        # Tekrar aralığı seçilince geçerlilik tarihi bitişe göre hesaplanır; uyarı süresi zil/dashboard içindir.
        self.tekrar = TekrarUyariAlanlari(self.dt_bitis, self.dt_gecerlilik, "Geçerlilik",
                                          varsayilan_ay=12)
        # Cihazın kalibrasyon planı varsa kayıt ona bağlanabilir (tarih ve bildirim plandan gelir).
        self.plan_secimi = PlanSecimi(self.api_url, self.token, True, self.cmb_cihaz, self.dt_bitis, self.tekrar, self)
        self.plan_secimi.satirlari_ekle(form)
        self.tekrar.satirlari_ekle(form, "Geçerlilik sonu:")
        layout.addLayout(form)

        self.btn_kaydet = QPushButton("Kaydet")
        self.btn_kaydet.setObjectName("kaydet")
        self.btn_kaydet.setCursor(Qt.PointingHandCursor)
        self.btn_kaydet.clicked.connect(self.kaydet)
        self.lbl_cihaz_hatasi = QLabel()
        self.lbl_cihaz_hatasi.setWordWrap(True)
        self.lbl_cihaz_hatasi.setStyleSheet("color: #B42318;")
        self.lbl_cihaz_hatasi.hide()
        layout.addWidget(self.lbl_cihaz_hatasi)

        alt_yerlesim.addWidget(self.btn_kaydet)

        self.cihazlari_yukle()
        self.on_secimi_uygula()

    def cihazlari_yukle(self):
        if self.cmb_cihaz is None:
            return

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
                    cihaz["cihaz_id"]
                )

            self.btn_kaydet.setEnabled(True)

        except Exception as hata:
            self.cmb_cihaz.clear()
            self.btn_kaydet.setEnabled(False)
            self.lbl_cihaz_hatasi.setText(api_hata_mesaji(hata=hata))
            self.lbl_cihaz_hatasi.show()

    def on_secimi_uygula(self):
        """Plandan açılmışsa cihazı ve bağlı planı seçili getirir (kullanıcı değiştirebilir)."""
        if self._on_cihaz_id is None:
            return
        sira = self.cmb_cihaz.findData(self._on_cihaz_id)
        if sira < 0:
            return
        self.cmb_cihaz.setCurrentIndex(sira)                           # plan listesi kendiliğinden yenilenir
        if self._on_plan_id is not None:
            plan_sira = self.plan_secimi.cmb_plan.findData(self._on_plan_id)
            if plan_sira >= 0:
                self.plan_secimi.cmb_plan.setCurrentIndex(plan_sira)

    def kaydet(self):
        veri = {
            "cihaz_id": self.cmb_cihaz.currentData(),
            "kalibrasyon_yapan_kurum": self.txt_kurum.text().strip(),
            "sertifika_no": self.txt_sertifika.text().strip(),
            "gecerlilik_tarihi": self.dt_gecerlilik.date().toString("yyyy-MM-dd"),
            "kalibrasyon_baslangic_tarihi": self.dt_baslangic.date().toString("yyyy-MM-dd"),
            "kalibrasyon_bitis_tarihi": self.dt_bitis.date().toString("yyyy-MM-dd"),
            "uyari_suresi_gun": self.tekrar.uyari_suresi()
        }
        if self.plan_secimi.plan_id() is not None:
            veri["plan_id"] = self.plan_secimi.plan_id()
        if not veri["kalibrasyon_yapan_kurum"] or not veri["sertifika_no"]:
            QMessageBox.warning(self, "Uyarı", "Kurum ve Sertifika No zorunludur.")
            return

        try:
            res = cakisma_cozumlu_istek(self, "POST", f"{self.api_url}/api/kalibrasyonlar", veri, {"Authorization": f"Bearer {self.token}"}, *KALIBRASYON_CAKISMA_METINLERI)
            if res is None or oturum_hatasi_mi(res):
                return
            if res.status_code == 201:
                basari_bildirimi(self, "Kalibrasyon kaydı başarıyla eklendi.")
                self.accept()
            else:
                # Sunucunun verdiği neden kullanıcıya gösterilir.
                hata_mesaji = hata_detayi_metni(res, "Kayıt yapılamadı.")
                QMessageBox.warning(self, "Hata", f"Sebep: {hata_mesaji}")
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Sunucu hatası: {istek_hatasi_metni(e)}")

class KalibrasyonDuzenleFormu(KaydirmaliDiyalog):
    def __init__(self, api_url, token, veri, parent=None, sil_fn=None):
        super().__init__(parent)
        self.api_url = api_url
        self.token = token
        self.k_veri = veri
        self.sil_fn = sil_fn                      # verilirse pencerenin altında 'sil' düğmesi görünür

        self.setWindowTitle("Kalibrasyon Kaydını Düzenle")
        self.setMinimumWidth(450)   # yükseklik içeriğe göre otomatik

        self.setStyleSheet(FORM_STIL)

        layout, alt_yerlesim = self.kaydirmali_kur()      # alanlar kaydırılır; düğmeler altta sabit kalır
        form = QFormLayout()
        form.setSpacing(15)

        self.txt_cihaz = QLineEdit(veri.get("cihaz_adi", ""))
        self.txt_cihaz.setReadOnly(True)
        self.txt_kurum = QLineEdit(veri.get("kalibrasyon_yapan_kurum", ""))
        self.txt_kurum.setMaxLength(100)
        self.txt_sertifika = QLineEdit(veri.get("sertifika_no", ""))
        self.txt_sertifika.setMaxLength(100)
        self.dt_gecerlilik = QDateEdit(QDate.fromString(str(veri.get("gecerlilik_tarihi", QDate.currentDate().toString("yyyy-MM-dd")))[:10], "yyyy-MM-dd"))
        self.dt_gecerlilik.setCalendarPopup(True)

        # --- YENİ TARİHLERİ GÜVENLİ ÇEKME ---
        baslangic_str = veri.get("kalibrasyon_baslangic_tarihi") or QDate.currentDate().toString("yyyy-MM-dd")
        bitis_str = veri.get("kalibrasyon_bitis_tarihi") or baslangic_str

        self.dt_baslangic = QDateEdit(QDate.fromString(str(baslangic_str)[:10], "yyyy-MM-dd"))
        self.dt_baslangic.setCalendarPopup(True)

        self.dt_bitis = QDateEdit(QDate.fromString(str(bitis_str)[:10], "yyyy-MM-dd"))
        self.dt_bitis.setCalendarPopup(True)

        form.addRow("Cihaz:", self.txt_cihaz)
        form.addRow("Yapan Kurum (*):", self.txt_kurum)
        form.addRow("Sertifika No (*):", self.txt_sertifika)
        form.addRow("Başlangıç Tarihi (*):", self.dt_baslangic)
        form.addRow("Bitiş Tarihi (*):", self.dt_bitis)

        self.tekrar = TekrarUyariAlanlari(self.dt_bitis, self.dt_gecerlilik, "Geçerlilik",
                                          uyari_suresi=veri.get("uyari_suresi_gun", 30))
        self.tekrar.satirlari_ekle(form, "Geçerlilik sonu:")
        layout.addLayout(form)

        btn = QPushButton("Değişiklikleri Kaydet")
        btn.setObjectName("kaydet")
        btn.setCursor(Qt.PointingHandCursor)
        btn.clicked.connect(self.kaydet)
        alt_yerlesim.addWidget(btn)
        self.btn_sil = None
        if sil_fn:
            self.btn_sil = tehlike_dugmesi("Bu kalibrasyon kaydını sil", self.sil)
            alt_yerlesim.addWidget(self.btn_sil)

    def sil(self):
        if self.sil_fn and self.sil_fn():
            self.accept()

    def kaydet(self):
        veri = {
            "kalibrasyon_yapan_kurum": self.txt_kurum.text().strip(),
            "sertifika_no": self.txt_sertifika.text().strip(),
            "gecerlilik_tarihi": self.dt_gecerlilik.date().toString("yyyy-MM-dd"),
            "kalibrasyon_baslangic_tarihi": self.dt_baslangic.date().toString("yyyy-MM-dd"),
            "kalibrasyon_bitis_tarihi": self.dt_bitis.date().toString("yyyy-MM-dd"),
            "uyari_suresi_gun": self.tekrar.uyari_suresi()
        }
        if not veri["kalibrasyon_yapan_kurum"] or not veri["sertifika_no"]:
            QMessageBox.warning(self, "Uyarı", "Kurum ve Sertifika No zorunludur.")
            return

        try:
            res = cakisma_cozumlu_istek(self, "PUT", f"{self.api_url}/api/kalibrasyonlar/{self.k_veri['kalibrasyon_id']}", veri, {"Authorization": f"Bearer {self.token}"}, *KALIBRASYON_CAKISMA_METINLERI)
            if res is None or oturum_hatasi_mi(res):
                return
            if res.status_code == 200:
                basari_bildirimi(self, "Kalibrasyon kaydı başarıyla güncellendi.")
                self.accept()
            else:
                hata_mesaji = hata_detayi_metni(res, "Güncelleme yapılamadı.")
                QMessageBox.warning(self, "Hata", f"Sebep: {hata_mesaji}")
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Sunucu hatası: {istek_hatasi_metni(e)}")

class KalibrasyonYonetimEkrani(QWidget):
    """Kalibrasyon kayıtlarının listelendiği, aranabilir ve silinebilir tablo ekranı."""
    def __init__(self, api_url, token, yetkili_mi=True):
        super().__init__()
        self.api_url = api_url
        self.token = token
        self.yetkili_mi = yetkili_mi            # False: yalnızca görüntüleme (düzenle/sil düğmeleri ve çift tıkla düzenleme yok)
        self.basliklar = {"Authorization": f"Bearer {token}"}
        self.detaylar = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        self.arama = QLineEdit()
        self.arama.setPlaceholderText("🔍  Cihaz, kurum veya sertifika ara...")
        self.arama.textChanged.connect(self.filtrele)

        self.cip_toplam = sayi_cipi("0 kayıt")
        self.cip_yaklasan = sayi_cipi("0 süresi yaklaşan", "#854D0E", "#FEF3C7")
        self.cip_gecmis = sayi_cipi("0 süresi dolmuş", "#991B1B", "#FEE2E2")
        self.liste_siniri = ListeSiniri()
        self.dahafazla_btn = daha_fazla_dugmesi(self.daha_fazla_yukle)

        layout.addWidget(sayfa_basligi(
            "Kalibrasyon Geçmişi", "Kalibrasyon sertifikaları. Geçerlilik her cihazın en son sertifikasında izlenir.",
            self.arama, yenile_butonu_olustur(self.yukle),
            [self.cip_toplam, self.cip_yaklasan, self.cip_gecmis, self.dahafazla_btn],
            ek_butonlar=[excel_dugmesi_olustur(self.excele_aktar)]))

        self.tablo = tablo_olustur(["CİHAZ", "KURUM", "SERTİFİKA NO", "KALİBRASYON TARİHİ",
                                    "GEÇERLİLİK", "İŞLEM"], ortali=True)
        kb = self.tablo.horizontalHeader()
        kb.setSectionResizeMode(0, QHeaderView.Stretch)
        cihaz_hucresi_uygula(self.tablo, 0)                                    # ad üstte (kalın), envanter kodu altta (gri)
        kb.setSectionResizeMode(1, QHeaderView.Stretch)
        kb.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        kb.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        kb.setSectionResizeMode(4, QHeaderView.Fixed)
        kb.setSectionResizeMode(ISLEM_SUTUNU, QHeaderView.Fixed)
        self.tablo.setColumnWidth(4, 230)
        self.tablo.setColumnWidth(ISLEM_SUTUNU, 110)

        cift_tikla_ac(self.tablo, self.duzenle)                                # satıra çift tıklayınca düzenleme açılır (yalnızca yetkililer: satıra kimlik atanır)
        self.tablo.setColumnHidden(ISLEM_SUTUNU, not self.yetkili_mi)
        self.bos_mesaj = bos_mesaj_olustur("Henüz kalibrasyon kaydı yok.")

        kart = QFrame()
        kart.setObjectName("kart")
        kl = QVBoxLayout(kart)
        kl.setContentsMargins(8, 8, 8, 8)
        kl.addWidget(self.tablo)
        kl.addWidget(self.bos_mesaj)
        layout.addWidget(kart, 1)

        self.yukle()

    def excele_aktar(self):
        """Ekranda görünen kalibrasyon kayıtlarını Excel'e aktarır (arama süzgecine uyanlar)."""
        tablodan_excele_aktar(
            self, self.tablo, "Cihaz Kalibrasyon Kayıtları", "cihaz_kalibrasyon_kayitlari",
            [("Envanter Kodu", 0, "cihaz_kodu"), ("Cihaz Adı", 0, "cihaz_adi"), ("Kurum", 1, "metin"), ("Sertifika No", 2, "metin"),
             ("Kalibrasyon Tarihi", 3, "metin"), ("Geçerlilik", 4, "metin")],
            "KALIBRASYON", self.api_url, self.token,
            filtre_ozeti=[("Arama", self.arama.text().strip() or "Yok")], sayfa_adi="Kalibrasyonlar",
            aciklama="Cihaz kalibrasyon kayıtları (ekranda görünen kayıtlar).",
        )

    def yukle(self):
        self.tablo.setRowCount(0)
        self.detaylar.clear()
        yaklasan = gecmis = 0
        try:
            res = oturum_kontrollu_istek("GET", f"{self.api_url}/api/kalibrasyonlar", headers=self.basliklar, params=self.liste_siniri.parametreler(), timeout=10)
            if oturum_hatasi_mi(res):
                return
            res.raise_for_status()
            kayitlar = res.json()
            toplam = liste_toplami(res, len(kayitlar))
        except Exception as e:
            logger.warning("Kalibrasyon listesi yüklenemedi: %s", e)
            self.bos_mesaj.setText("Kalibrasyon kayıtları yüklenemedi. Sunucu bağlantısını kontrol edin.")
            self.bos_mesaj.show()
            self.tablo.hide()
            return

        guncel = cihaz_basina_son_kayitlar(kayitlar, "kalibrasyon_id", kalibrasyon_sira_anahtari)
        with hizli_doldur(self.tablo):
            self.tablo.setRowCount(len(kayitlar))
            for i, k in enumerate(kayitlar):
                self.detaylar[k["kalibrasyon_id"]] = k

                bas = tarih_goster(k.get("kalibrasyon_baslangic_tarihi") or k.get("islem_tarihi"))
                bit = tarih_goster(k.get("kalibrasyon_bitis_tarihi"))
                tarih_metni = bas if bas == bit else f"{bas} – {bit}"

                cihaz_item = metin_item(k.get("cihaz_adi", ""), kalin=True)
                cihaz_item.setToolTip(cihaz_ipucu(k.get("cihaz_adi", ""), f"Yerine getirilen plan: {k['plan_adi']}" if k.get("plan_adi") else ""))
                cihaz_item.setData(SIRALAMA_ROLU, cihaz_siralama_adi(k.get("cihaz_adi", "")))          # sıralama cihaz adına göre
                self.tablo.setItem(i, 0, cihaz_item)
                self.tablo.setItem(i, 1, metin_item(k.get("kalibrasyon_yapan_kurum", "")))
                self.tablo.setItem(i, 2, metin_item(k.get("sertifika_no", ""), ortala=True))
                self.tablo.setItem(i, 3, metin_item(tarih_metni, ortala=True))

                # Geçerlilik yalnızca cihazın GÜNCEL sertifikasında (geçerliliği en ileri olan; ana paneldeki bildirimle aynı kural) izlenir;
                # eski sertifika "Yenisi yapıldı" olur ve süresi yaklaşan/dolmuş sayısına girmez. Hatırlatma süresi rozetin ipucundadır.
                if k["kalibrasyon_id"] in guncel:
                    widget, durum = kalan_gun_hapi(k.get("gecerlilik_tarihi"), k.get("uyari_suresi_gun", 30))
                    yaklasan += durum == "yaklasiyor"
                    gecmis += durum == "gecmis"
                    hatirlatma_ipucu_ekle(widget, k.get("uyari_suresi_gun"))
                else:
                    widget = yenisi_yapildi_hapi("kalibrasyon")
                self.tablo.setCellWidget(i, 4, widget)

                if self.yetkili_mi:
                    self.tablo.setCellWidget(i, ISLEM_SUTUNU, islem_butonlari(
                        lambda _=False, kid=k["kalibrasyon_id"]: self.duzenle(kid),
                        lambda _=False, kid=k["kalibrasyon_id"]: self.sil(kid)))
                    satira_kimlik_ata(self.tablo, i, k["kalibrasyon_id"])

        self.cip_toplam.setText(toplam_etiketi(len(kayitlar), toplam))
        self.cip_toplam.setToolTip(kisaltma_ipucu(len(kayitlar), toplam))
        daha_fazla_guncelle(self.dahafazla_btn, self.liste_siniri, len(kayitlar), toplam)
        self.cip_yaklasan.setText(f"{yaklasan} süresi yaklaşan")
        self.cip_gecmis.setText(f"{gecmis} süresi dolmuş")
        self.bos_mesaj.setText("Henüz kalibrasyon kaydı yok. Üstteki “Kalibrasyon Kaydı” butonuyla ekleyebilirsiniz.")
        hap_sutununu_sigdir(self.tablo, 4, en_az=120)            # geçerlilik rozeti kesilmesin
        hap_sutununu_sigdir(self.tablo, ISLEM_SUTUNU, en_az=60)  # ✎ / 🗑 düğmeleri sağdan kırpılmasın
        self.bos_mesaj.setVisible(not kayitlar)
        self.tablo.setVisible(bool(kayitlar))
        self.filtrele(self.arama.text())

    def daha_fazla_yukle(self):
        """Listeyi, en yeni kayıtlardan başlayarak ADIM kadar daha uzatır (en çok sunucunun üst sınırına kadar)."""
        self.liste_siniri.artir()
        self.yukle()

    def filtrele(self, metin):
        """Cihaz, kurum ve sertifika sütunlarında arama yapar."""
        aranan = metin.strip().lower()
        for satir in range(self.tablo.rowCount()):
            icerik = " ".join(
                (self.tablo.item(satir, k).text() if self.tablo.item(satir, k) else "")
                for k in (0, 1, 2)).lower()
            self.tablo.setRowHidden(satir, aranan not in icerik)

    def yeni_ekle(self):
        if YeniKalibrasyonFormu(self.api_url, self.token, self).exec():
            self.yukle()

    def duzenle(self, kid):
        if KalibrasyonDuzenleFormu(self.api_url, self.token, self.detaylar[kid], self, sil_fn=lambda: self.sil(kid)).exec():
            self.yukle()

    def sil(self, kid):
        """Onay ister ve kaydı siler; silindiyse True döner (düzenleme penceresi buna bakıp kapanır)."""
        kayit = self.detaylar.get(kid)
        if not kayit:
            return False
        if not sil_onayi(self, "Kalibrasyon Kaydını Sil",
                         f"“{kayit.get('cihaz_adi', '')}” cihazının bu kalibrasyon kaydı silinsin mi?"):
            return False
        try:
            res = oturum_kontrollu_istek("DELETE", f"{self.api_url}/api/kalibrasyonlar/{kid}", headers=self.basliklar, timeout=10)
            if oturum_hatasi_mi(res):
                return False
            if res.status_code == 200:
                self.yukle()
                return True
            hata = hata_detayi_metni(res, "Bilinmeyen hata")
            QMessageBox.warning(self, "Silinemedi", hata)
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Sunucuya ulaşılamadı: {istek_hatasi_metni(e)}")
        return False