"""Öğrenci faaliyet kaydı penceresi (yeni kayıt ve düzenleme)."""

from client.aramali_kutu import AramaliKutu
from client.diyalog_tabani import KaydirmaliDiyalog
from client.ogrenci_gorunen_ad import gorunen_adlar, ogrenci_ad_ve_no      # ogrenci_ad_ve_no: eski içe aktarmalar için burada da erişilebilir
import logging
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QSpinBox, QVBoxLayout
from client.api_yoneticisi import (
    hata_detayi_metni,
    istek_hatasi_metni,
    oturum_kontrollu_istek,
    oturum_hatasi_mi,
)
from client.bildirim_toast import basari_bildirimi
from client.tablo_tasarimi import FORM_STIL

logger = logging.getLogger(__name__)

PUAN_ROLU = Qt.UserRole + 1          # faaliyet türü satırında puanı taşır (özet kutusu için)
TAM_METIN_ROLU = Qt.UserRole + 2     # öğrenci satırında sunucunun verdiği tam metin ("Ad - [no] (tür)"): ipucu ve eski kayıt eşleştirmesi için




FAALIYET_STIL = FORM_STIL + """
    QComboBox QLineEdit, QComboBox QLineEdit:focus { background: transparent; color: #0F2552; border: none; padding: 0;
                          font-size: 13px; font-weight: 700; selection-background-color: #2563EB; selection-color: white; }
    QComboBox::drop-down { border: none; width: 30px; subcontrol-origin: padding; subcontrol-position: center right; }
    QSpinBox { background: white; color: #0F2552; border: 1px solid #C7D9FB; border-radius: 10px; padding: 0px 10px;
               font-size: 14px; font-weight: 700; }
    QSpinBox:focus { border: 2px solid #3B82F6; }
    QSpinBox::up-button, QSpinBox::down-button { width: 0px; height: 0px; border: none; }   /* kendi eksi/artı düğmelerimiz var */
    QSpinBox QLineEdit { background: transparent; color: #0F2552; border: none; padding: 0; selection-background-color: #2563EB; selection-color: white; }
    QLabel#baslik { color: #0F2552; font-size: 19px; font-weight: 800; }
    QLabel#altBaslik { color: #5B6B8C; font-size: 12px; font-weight: 500; }
    QLabel#alanAdi { color: #1E3A8A; font-size: 13px; font-weight: 800; }
    QPushButton#btnKisayol, QPushButton#btnYeniOgr { background: transparent; color: #1D4ED8; border: none; padding: 2px 4px;
                                                      font-size: 12px; font-weight: 700; }
    QPushButton#btnKisayol:hover, QPushButton#btnYeniOgr:hover { color: #1E40AF; text-decoration: underline; }
    QPushButton#adim { background: white; color: #1E3A8A; border: 1px solid #C7D9FB; border-radius: 10px; font-size: 18px;
                       font-weight: 800; min-width: 40px; max-width: 40px; min-height: 40px; max-height: 40px; }
    QPushButton#adim:hover { background: #EEF4FF; }
    QFrame#ozet { background: #EEF4FF; border: 1px solid #DCE6FA; border-radius: 12px; }
    QLabel#ozetEtiket { color: #7B8BAE; font-size: 11px; font-weight: 800; }
    QLabel#ozetMetin { color: #0F2552; font-size: 13px; font-weight: 700; }
    QLabel#ozetBos { color: #94A3B8; font-size: 13px; font-weight: 500; }
    QPushButton#vazgec { background: white; color: #1E3A8A; border: 1px solid #C7D9FB; border-radius: 10px; padding: 11px 22px;
                         font-size: 13px; font-weight: 700; }
    QPushButton#vazgec:hover { background: #EEF4FF; }
    QPushButton#kaydet { padding: 11px 26px; }
"""


class FaaliyetEkleDialog(KaydirmaliDiyalog):
    """Öğrenciye faaliyet kaydı ekler ya da var olan kaydı düzenler.

    Düzen: başlık + açıklama, her alanın adı üstte, listede olmayan kayıt için alan adının sağında küçük "+ Yeni ..." bağlantısı,
    miktar için eksi/artı düğmeleri ve seçimlere göre güncellenen "Kayıt özeti" kutusu. Enter tuşu yanlışlıkla kaydetmez.
    """

    # mevcut_veri verilirse pencere düzenleme modunda açılır.
    def __init__(self, api_url, token, parent=None, mevcut_veri=None, birim_yonetebilir=False):
        super().__init__(parent)
        self.api_url = api_url
        self.token = token
        self.mevcut_veri = mevcut_veri  # Gelen veriyi sınıfın hafızasına alıyoruz
        # Faaliyet birimlerini yalnızca bu izne sahip kullanıcı ekleyebilir (sunucu da aynı izni ister);
        # izni olmayana "Yeni birim" bağlantısı hiç gösterilmez.
        self.birim_yonetebilir = birim_yonetebilir
        duzenleme = bool(self.mevcut_veri)

        self.setWindowTitle("Öğrenci Faaliyetini Düzenle" if duzenleme else "Öğrenci Faaliyet Kaydı")
        self.setMinimumWidth(520)
        self.setStyleSheet(FAALIYET_STIL)

        lay, alt_yerlesim = self.kaydirmali_kur(alt_kenar=(24, 12, 24, 16))      # alanlar kaydırılır; düğmeler altta sabit kalır
        lay.setContentsMargins(24, 22, 24, 14)
        lay.setSpacing(10)

        baslik = QLabel("Faaliyet kaydını düzenle" if duzenleme else "Yeni faaliyet kaydı")
        baslik.setObjectName("baslik")
        alt_baslik = QLabel("Kaydı güncelleyince öğrencinin puanı da güncellenir." if duzenleme
                            else "Öğrencinin yaptığı faaliyeti seçin; puan miktara göre hesaplanır.")
        alt_baslik.setObjectName("altBaslik")
        lay.addWidget(baslik)
        lay.addWidget(alt_baslik)
        lay.addSpacing(4)

        # Üçünde de elle yazarak aranabilir; ok düğmesi tüm listeyi açar.
        self.cb_ogrenci = AramaliKutu(arama_rolu=TAM_METIN_ROLU)        # ad ya da öğrenci numarasıyla
        self.cb_faaliyet = AramaliKutu()
        self.cb_birim = AramaliKutu()
        for kutu in (self.cb_ogrenci, self.cb_faaliyet, self.cb_birim):
            kutu.setMinimumHeight(40)

        self.btn_yeni_ogrenci = self._kisayol_dugmesi("+ Yeni öğrenci", "btnYeniOgr",
                                                      "Listede olmayan öğrenciyi Öğrenciler sayfasında ekleyin.",
                                                      self.yeni_ogrenci_ekle_formunu_ac)
        self.btn_yeni_faaliyet_turu = self._kisayol_dugmesi("+ Yeni faaliyet türü", "btnKisayol",
                                                            "Listede olmayan bir faaliyet türünü ekleyin; form açık kalır.",
                                                            self.faaliyet_turleri_penceresini_ac)
        self.btn_yeni_birim = self._kisayol_dugmesi("+ Yeni birim", "btnKisayol",
                                                    "Listede olmayan bir birimi ekleyin; form açık kalır.",
                                                    self.birimler_penceresini_ac)
        # Düzenleme modunda ve (birim için) yetkisi olmayanlarda kısayollar hiç gösterilmez.
        if duzenleme:
            self.btn_yeni_ogrenci.hide()
            self.btn_yeni_faaliyet_turu.hide()
        if duzenleme or not self.birim_yonetebilir:
            self.btn_yeni_birim.hide()

        lay.addLayout(self._alan("Öğrenci", self.cb_ogrenci, self.btn_yeni_ogrenci))
        lay.addLayout(self._alan("Faaliyet türü", self.cb_faaliyet, self.btn_yeni_faaliyet_turu))

        self.sb_miktar = QSpinBox()
        self.sb_miktar.setRange(1, 10000)
        self.sb_miktar.setMinimumHeight(40)
        self.sb_miktar.setAlignment(Qt.AlignCenter)
        self.btn_eksi = self._adim_dugmesi("−", -1)
        self.btn_arti = self._adim_dugmesi("+", 1)
        miktar_satiri = QHBoxLayout()
        miktar_satiri.setSpacing(8)
        miktar_satiri.addWidget(self.btn_eksi)
        miktar_satiri.addWidget(self.sb_miktar, stretch=1)
        miktar_satiri.addWidget(self.btn_arti)

        alt_satir = QHBoxLayout()
        alt_satir.setSpacing(14)
        birim_kutusu = self._alan("Birim", self.cb_birim, self.btn_yeni_birim)
        miktar_kutusu = QVBoxLayout()
        miktar_kutusu.setSpacing(4)
        miktar_etiketi = QLabel("Miktar")
        miktar_etiketi.setObjectName("alanAdi")
        miktar_kutusu.addWidget(miktar_etiketi)
        miktar_kutusu.addLayout(miktar_satiri)
        alt_satir.addLayout(birim_kutusu, 3)
        alt_satir.addLayout(miktar_kutusu, 2)
        lay.addLayout(alt_satir)

        self.ozet_kutusu = QFrame()
        self.ozet_kutusu.setObjectName("ozet")
        ozet_lay = QVBoxLayout(self.ozet_kutusu)
        ozet_lay.setContentsMargins(14, 10, 14, 10)
        ozet_lay.setSpacing(3)
        ozet_etiket = QLabel("KAYIT ÖZETİ")
        ozet_etiket.setObjectName("ozetEtiket")
        self.lbl_ozet = QLabel()
        self.lbl_ozet.setWordWrap(True)
        ozet_lay.addWidget(ozet_etiket)
        ozet_lay.addWidget(self.lbl_ozet)
        lay.addSpacing(4)
        lay.addWidget(self.ozet_kutusu)

        self.btn_vazgec = QPushButton("Vazgeç")
        self.btn_vazgec.setObjectName("vazgec")
        self.btn_vazgec.setAutoDefault(False)
        self.btn_vazgec.setCursor(Qt.PointingHandCursor)
        self.btn_vazgec.clicked.connect(self.reject)
        # Buton ismini moda göre ayarlıyoruz
        self.btn_kaydet = QPushButton("Güncelle" if duzenleme else "Kaydet")
        self.btn_kaydet.setObjectName("kaydet")
        self.btn_kaydet.setAutoDefault(False)
        self.btn_kaydet.setCursor(Qt.PointingHandCursor)
        self.btn_kaydet.clicked.connect(self.kaydet_tiklandi)
        dugme_satiri = QHBoxLayout()
        dugme_satiri.setSpacing(10)
        dugme_satiri.addStretch(1)
        dugme_satiri.addWidget(self.btn_vazgec)
        dugme_satiri.addWidget(self.btn_kaydet)
        alt_yerlesim.addLayout(dugme_satiri)

        for kutu in (self.cb_ogrenci, self.cb_faaliyet, self.cb_birim):
            kutu.currentIndexChanged.connect(self.ozeti_guncelle)
            kutu.editTextChanged.connect(self.ozeti_guncelle)
        self.sb_miktar.valueChanged.connect(self.ozeti_guncelle)

        self.verileri_yukle()
        self.ozeti_guncelle()

    # ------------------------------------------------------------------ yerleşim yardımcıları
    @staticmethod
    def _kisayol_dugmesi(metin, nesne_adi, ipucu, tiklama):
        dugme = QPushButton(metin)
        dugme.setObjectName(nesne_adi)
        dugme.setToolTip(ipucu)
        dugme.setAutoDefault(False)
        dugme.setCursor(Qt.PointingHandCursor)
        dugme.clicked.connect(tiklama)
        return dugme

    def _adim_dugmesi(self, yazi, adim):
        dugme = QPushButton(yazi)
        dugme.setObjectName("adim")
        dugme.setAutoDefault(False)
        dugme.setCursor(Qt.PointingHandCursor)
        dugme.setToolTip("Miktarı azalt" if adim < 0 else "Miktarı artır")
        dugme.clicked.connect(lambda _=False, a=adim: self.sb_miktar.setValue(self.sb_miktar.value() + a))
        return dugme

    @staticmethod
    def _alan(ad, kutu, kisayol=None):
        """Alan adı solda, varsa kısayol bağlantısı sağda; altında giriş kutusu."""
        kutu_lay = QVBoxLayout()
        kutu_lay.setSpacing(4)
        etiket_satiri = QHBoxLayout()
        etiket = QLabel(ad)
        etiket.setObjectName("alanAdi")
        etiket_satiri.addWidget(etiket)
        etiket_satiri.addStretch(1)
        if kisayol is not None:
            etiket_satiri.addWidget(kisayol)
        kutu_lay.addLayout(etiket_satiri)
        kutu_lay.addWidget(kutu)
        return kutu_lay

    def ozeti_guncelle(self, *_):
        """Seçimlere göre "Ayşe · Seminer · 3 SAAT · Toplam puan: 30" özetini yazar; eksik seçim varsa ipucu gösterir."""
        ogrenci, faaliyet, birim = (self.cb_ogrenci.currentData(), self.cb_faaliyet.currentData(), self.cb_birim.currentData())
        if ogrenci is None or faaliyet is None or birim is None:
            self.lbl_ozet.setObjectName("ozetBos")
            self.lbl_ozet.setText("Öğrenci, faaliyet türü ve birim seçince özet burada görünür.")
        else:
            puan = self.cb_faaliyet.currentData(PUAN_ROLU)
            miktar = self.sb_miktar.value()
            parcalar = [self.cb_ogrenci.currentText(), self.cb_faaliyet.currentText().rsplit(" (", 1)[0], f"{miktar} {self.cb_birim.currentText()}"]
            if isinstance(puan, int):
                parcalar.append(f"Toplam puan: {puan * miktar}")
            self.lbl_ozet.setObjectName("ozetMetin")
            self.lbl_ozet.setText("  ·  ".join(parcalar))
        self.lbl_ozet.style().unpolish(self.lbl_ozet)
        self.lbl_ozet.style().polish(self.lbl_ozet)

    def ogrencileri_yukle(self):
        self.cb_ogrenci.clear()
        headers = {"Authorization": f"Bearer {self.token}"}
        try:
            res_ogr = oturum_kontrollu_istek("GET", f"{self.api_url}/api/ogrenciler-liste", headers=headers)
            if oturum_hatasi_mi(res_ogr):
                return
            if res_ogr.status_code == 200:
                self.cb_ogrenci.addItem("Öğrenci Seçiniz...", None)
                liste = res_ogr.json()
                gorunenler = gorunen_adlar(ogrenci_ad_ve_no(ogr["metin"]) for ogr in liste)    # yalnızca ad; aynı adlılarda numaranın son 4 hanesi
                for ogr, gorunen in zip(liste, gorunenler):
                    self.cb_ogrenci.addItem(gorunen, ogr["id"])
                    indeks = self.cb_ogrenci.count() - 1
                    self.cb_ogrenci.setItemData(indeks, ogr["metin"], TAM_METIN_ROLU)
                    self.cb_ogrenci.setItemData(indeks, ogr["metin"], Qt.ToolTipRole)
        except Exception as e:
            logger.warning("Öğrenci listesi yüklenemedi: %s", e)

    def faaliyet_turlerini_yukle(self):
        """Faaliyet türü listesini yeniler. Oturum süresi dolduysa False döner."""
        self.cb_faaliyet.clear()
        headers = {"Authorization": f"Bearer {self.token}"}
        try:
            res_faaliyet = oturum_kontrollu_istek("GET", f"{self.api_url}/api/faaliyetler", headers=headers)
            if oturum_hatasi_mi(res_faaliyet):
                return False
            if res_faaliyet.status_code == 200:
                self.cb_faaliyet.addItem("Seçiniz...", None)
                for f in res_faaliyet.json():
                    self.cb_faaliyet.addItem(f"{f['ad']} ({f['puan']} Puan)", f["id"])
                    self.cb_faaliyet.setItemData(self.cb_faaliyet.count() - 1, f["puan"], PUAN_ROLU)
        except Exception as e:
            logger.warning("Faaliyet türleri yüklenemedi: %s", e)
        return True

    def birimleri_yukle(self):
        """Birim listesini yeniler. Oturum süresi dolduysa False döner."""
        self.cb_birim.clear()
        headers = {"Authorization": f"Bearer {self.token}"}
        try:
            res_birim = oturum_kontrollu_istek("GET", f"{self.api_url}/api/faaliyet-birimleri", headers=headers)
            if oturum_hatasi_mi(res_birim):
                return False
            if res_birim.status_code == 200:
                self.cb_birim.addItem("Seçiniz...", None)
                for b in res_birim.json():
                    self.cb_birim.addItem(b["ad"], b["id"])
        except Exception as e:
            logger.warning("Faaliyet birimleri yüklenemedi: %s", e)
        return True

    @staticmethod
    def _idler(combo):
        return {combo.itemData(i) for i in range(combo.count()) if combo.itemData(i) is not None}

    def _listeyi_yenile_ve_yeniyi_sec(self, combo, yukle):
        """Listeyi yeniden yükler. Yönetim penceresinde yeni kayıt eklendiyse onu seçer, eklenmediyse önceki seçimi korur."""
        onceki_secim = combo.currentData()
        eski_idler = self._idler(combo)
        if yukle() is False:
            return
        yeni_idler = self._idler(combo) - eski_idler
        hedef = max(yeni_idler) if yeni_idler else onceki_secim
        if hedef is not None:
            index = combo.findData(hedef)
            if index >= 0:
                combo.setCurrentIndex(index)

    def faaliyet_turleri_penceresini_ac(self):
        """Faaliyet Türleri yönetim penceresini açar; kapanınca liste yenilenir ve eklenen tür seçilir."""
        from client.faaliyet_turleri_dialog import FaaliyetTurleriDialog
        FaaliyetTurleriDialog(self.api_url, self.token, self).exec()
        self._listeyi_yenile_ve_yeniyi_sec(self.cb_faaliyet, self.faaliyet_turlerini_yukle)

    def birimler_penceresini_ac(self):
        """Faaliyet Birimleri yönetim penceresini açar; kapanınca liste yenilenir ve eklenen birim seçilir."""
        from client.birim_dialog import BirimYonetimDialog
        BirimYonetimDialog(self.api_url, self.token, self).exec()
        self._listeyi_yenile_ve_yeniyi_sec(self.cb_birim, self.birimleri_yukle)

    def verileri_yukle(self):
        self.ogrencileri_yukle()

        if self.faaliyet_turlerini_yukle() is False:
            return
        if self.birimleri_yukle() is False:
            return

        # Düzenleme modunda açılır kutular kaydın mevcut değerleriyle doldurulur.
        if self.mevcut_veri:
            veri = self.mevcut_veri
            self._mevcut_degeri_sec(
                self.cb_ogrenci, veri.get("ogrenci_id"),
                lambda metin: f"{veri.get('ogrenci_adi', '')} - [{veri.get('ogrenci_no', '')}]" in metin,
                yedek_metin=f"{veri.get('ogrenci_adi', '')} (pasif)",
            )
            self._mevcut_degeri_sec(
                self.cb_faaliyet, veri.get("faaliyet_id"),
                lambda metin: metin.startswith(f"{veri.get('faaliyet_adi', '')} ("),
            )
            self._mevcut_degeri_sec(
                self.cb_birim, veri.get("birim_id"),
                lambda metin: metin == veri.get("birim_adi", ""),
            )
            self.sb_miktar.setValue(int(veri["miktar"]))

    @staticmethod
    def _mevcut_degeri_sec(combo, kimlik, ada_uyar, yedek_metin=None):
        """Kaydın öğrenci/faaliyet/birim değerini açılır kutuda seçer.

        Kimlik biliniyorsa onunla eşleşir (aynı ada sahip kayıtlar karışmaz). Kimlik listede yoksa (örn. pasife alınmış öğrenci)
        ve yedek_metin verilmişse o kayıt listeye eklenip seçilir; böylece "Güncelle" kaydı başka birine kaydırmaz.
        Kimlik hiç yoksa (eski veri) tam ad eşleşmesine bakılır."""
        if kimlik is not None:
            indeks = combo.findData(kimlik)
            if indeks < 0 and yedek_metin:
                combo.addItem(yedek_metin, kimlik)
                indeks = combo.count() - 1
                combo.setItemData(indeks, yedek_metin, TAM_METIN_ROLU)
            if indeks >= 0:
                combo.setCurrentIndex(indeks)
            return
        for i in range(combo.count()):
            if combo.itemData(i) is not None and ada_uyar(combo.itemData(i, TAM_METIN_ROLU) or combo.itemText(i)):
                combo.setCurrentIndex(i)
                return

    def yeni_ogrenci_ekle_formunu_ac(self):
        ana_pencere = self.parent()

        if not hasattr(
            ana_pencere, "ogrenciler_sayfasina_git"
        ):
            QMessageBox.warning(
                self,
                "Uyarı",
                "Öğrenciler sayfasına geçilemiyor."
            )
            return

        self.sorusuz_kapat()

        QTimer.singleShot(
            0,
            lambda: ana_pencere.ogrenciler_sayfasina_git(
                yeni_ekle=True
            )
        )

    def kaydet_tiklandi(self):
        ogrenci_id = self.cb_ogrenci.currentData()
        faaliyet_id = self.cb_faaliyet.currentData()
        birim_id = self.cb_birim.currentData()
        miktar = self.sb_miktar.value()

        if not ogrenci_id or not faaliyet_id or not birim_id:
            QMessageBox.warning(self, "Uyarı", "Lütfen öğrenci, faaliyet ve birim alanlarını doldurunuz.")
            return

        payload = {
            "ogrenci_id": ogrenci_id,
            "faaliyet_id": faaliyet_id,
            "birim_id": birim_id,
            "miktar": miktar
        }

        try:
            headers = {"Authorization": f"Bearer {self.token}"}
            
            if hasattr(self, 'mevcut_veri') and self.mevcut_veri:
                # EĞER DÜZENLEME MODUYSA PUT (GÜNCELLEME) İSTEĞİ AT
                takip_id = str(self.mevcut_veri["takip_id"]).strip() # Görünmez boşlukları temizle
                hedef_url = f"{self.api_url.rstrip('/')}/api/faaliyet-kayitlari/{takip_id}" # Adresi güvenli hale getir
                
                
                res = oturum_kontrollu_istek("PUT", hedef_url, json=payload, headers=headers)
                if oturum_hatasi_mi(res):
                    return
            else:
                # EĞER NORMAL MODSA POST (YENİ EKLEME) İSTEĞİ AT
                res = oturum_kontrollu_istek("POST", f"{self.api_url}/api/faaliyet-kayitlari", json=payload, headers=headers)
                if oturum_hatasi_mi(res):
                    return
            
            if res.status_code == 200:
                basari_bildirimi(self, res.json().get("mesaj", "İşlem başarıyla tamamlandı!"))
                self.accept()
            else:
                QMessageBox.critical(self, "Hata", f"İşlem başarısız oldu.\n{hata_detayi_metni(res)}")
        except Exception as e:
            QMessageBox.critical(self, "Bağlantı Hatası", f"Sunucuya ulaşılamadı: {istek_hatasi_metni(e)}")