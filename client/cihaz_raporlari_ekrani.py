"""TKYS - Cihaz Raporları (Salt Okunur): bakım, kalibrasyon ve arıza kayıtları; Cihaz Rezervasyon ve Geciken Bakım Planı raporları ek sekmelerdir."""

from datetime import datetime

import requests
from client.donem_ipucu import ipucunu_satirin_ustune_koy
from client.donem_tarihleri import donem_listesine_tarih_ekle
from client.disa_aktar_dugmesi import disa_aktar_dugmesi_olustur
from client.tablo_tasarimi import cihaz_hucresi_uygula, cihaz_ipucu
from client.api_yoneticisi import (
    istek_hatasi_metni,
    oturum_kontrollu_istek,
    oturum_hatasi_mi,
)

from client.rapor_excel import excel_dosyasi_olustur
from client.rapor_cikti import bicim_adi, cikti_dosyasi, kayit_yolu_sec
from client.tablo_tasarimi import OrtaliTablo
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


def _rezervasyon_raporu(api_url, token):
    from client.cihaz_rezervasyon_raporu_ekrani import CihazRezervasyonRaporuEkrani
    return CihazRezervasyonRaporuEkrani(api_url, token)


def _bakim_plani_raporu(api_url, token):
    from client.bakim_plani_raporu_ekrani import BakimPlaniRaporuEkrani
    return BakimPlaniRaporuEkrani(api_url, token)


# (sekme başlığı, ekranı üreten fonksiyon)
EK_SEKMELER = [
    ("Cihaz Rezervasyonu", _rezervasyon_raporu),
    ("Geciken Bakım Planları", _bakim_plani_raporu),
]


class CihazRaporlariEkrani(QWidget):
    def __init__(self, api_url, token, parent=None):
        super().__init__(parent)

        self.api_url = api_url.rstrip("/")
        self.token = token
        self._cihazlar_yuklendi = False
        self._son_veri = None
        self._son_filtre = []

        self._arayuz_kur()
        self.yenile()

    def _headers(self):
        return {"Authorization": f"Bearer {self.token}"}

    @staticmethod
    def _tarih(deger):
        if not deger:
            return "—"
        try:
            parca = datetime.fromisoformat(deger)
        except ValueError:
            return str(deger)
        if len(str(deger)) <= 10 or (parca.hour, parca.minute, parca.second) == (0, 0, 0):
            return parca.strftime("%d.%m.%Y")                # saat yoksa ya da gece yarısıysa (yalnız tarih tutulan alanlar) "00:00" yazılmaz
        return parca.strftime("%d.%m.%Y %H:%M")

    @staticmethod
    def _para(deger):
        return f"{float(deger or 0):,.2f} ₺".replace(",", "X").replace(".", ",").replace("X", ".")

    def _tablo_olustur(self, basliklar):
        tablo = OrtaliTablo()
        tablo.setColumnCount(len(basliklar))
        tablo.setHorizontalHeaderLabels(basliklar)
        tablo.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tablo.setSelectionBehavior(QAbstractItemView.SelectRows)
        tablo.setSelectionMode(QAbstractItemView.SingleSelection)
        tablo.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tablo.verticalHeader().setVisible(False)
        tablo.verticalHeader().setDefaultSectionSize(36)
        tablo.setStyleSheet("""
            QTableWidget {
                background: white;
                gridline-color: #E3EAF5;
                color: #243653;
                border: 1px solid #E3EAF5;
            }
            QTableWidget::item { padding: 4px 16px; }
            QHeaderView::section {
                background: #E8F0FF;
                color: #16294B;
                font-weight: bold;
                padding: 9px 5px;
                border: none;
                border-right: 1px solid #D6E2F3;
                border-bottom: 1px solid #D6E2F3;
            }
        """)
        return tablo

    def _arayuz_kur(self):
        self.setObjectName("cihazRaporlari")
        self.setStyleSheet("""
            QWidget#cihazRaporlari {
                background: #EAF0FA;
            }
            /* Uygulama genelindeki "min-width: 170px" kutuları 226-248 px'e şişirip süzgeç satırını 1366 px'e sığmaz hâle getiriyordu
               (Dönem kutusu "Başlangıç:" etiketinin, Cihaz kutusu "Raporu Getir" düğmesinin üstüne biniyordu). */
            QComboBox {
                min-width: 90px;
                padding: 8px 10px;
            }
            QComboBox::drop-down {
                width: 18px;
            }
            QPushButton {
                background: #285CE6;
                color: white;
                border-radius: 8px;
                padding: 10px 18px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #1E4BC5;
            }
        """)

        ana = QVBoxLayout(self)
        ana.setContentsMargins(20, 16, 20, 20)
        ana.setSpacing(13)

        # Filtreler ve özet kartları yalnızca ilk üç sekmeye (bakım/kalibrasyon/arıza) aittir; diğer sekmelerin kendi süzgeçleri vardır
        self.ust_alan = QWidget()
        ust_duzen = QVBoxLayout(self.ust_alan)
        ust_duzen.setContentsMargins(0, 0, 0, 0)
        ust_duzen.setSpacing(13)

        filtre_satiri = QHBoxLayout()

        filtre_satiri.addWidget(QLabel("Dönem:"))
        self.donem = QComboBox()
        self.donem.addItems(["Bugün", "Bu Hafta", "Bu Ay", "Tümü", "Tarih Aralığı"])     # yakından uzağa
        self.donem.setCurrentText("Tümü")
        donem_listesine_tarih_ekle(self.donem, self._donem_araligi)
        self.donem.currentIndexChanged.connect(self._donem_degisti)
        filtre_satiri.addWidget(self.donem)

        self.baslangic_etiketi = QLabel("Başlangıç:")
        filtre_satiri.addWidget(self.baslangic_etiketi)
        self.baslangic = QDateEdit()
        self.baslangic.setCalendarPopup(True)
        self.baslangic.setDisplayFormat("dd.MM.yyyy")
        self.baslangic.setDate(QDate.currentDate().addDays(-30))
        self.baslangic.dateChanged.connect(self._tarih_degisti)
        filtre_satiri.addWidget(self.baslangic)

        self.bitis_etiketi = QLabel("Bitiş:")
        filtre_satiri.addWidget(self.bitis_etiketi)
        self.bitis = QDateEdit()
        self.bitis.setCalendarPopup(True)
        self.bitis.setDisplayFormat("dd.MM.yyyy")
        self.bitis.setDate(QDate.currentDate())
        self.bitis.dateChanged.connect(self._tarih_degisti)
        filtre_satiri.addWidget(self.bitis)
        self._tarih_kutularini_ayarla()                   # varsayılan dönem "Tümü": tarih kutuları süzgece etki etmediği için pasif

        filtre_satiri.addWidget(QLabel("Cihaz:"))
        self.cihaz_sec = QComboBox()
        self.cihaz_sec.addItem("Tüm Cihazlar", None)
        self.cihaz_sec.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)   # uzun cihaz adı satırı şişirmesin (ad "…" ile kısalmaz, açılır listede tam)
        self.cihaz_sec.setMinimumContentsLength(9)
        filtre_satiri.addWidget(self.cihaz_sec, 1)

        yenile_btn = QPushButton("↻ Raporu Getir")
        yenile_btn.clicked.connect(self.yenile)
        filtre_satiri.addWidget(yenile_btn)

        self.excel_btn = disa_aktar_dugmesi_olustur(pasif=True)
        self.excel_btn.clicked.connect(self.excel_aktar)
        filtre_satiri.addWidget(self.excel_btn)

        ust_duzen.addLayout(filtre_satiri)
        ipucunu_satirin_ustune_koy(ust_duzen, filtre_satiri, self.donem)      # açıklama: satırın üstünde

        # Özet kartları
        kart_satiri = QHBoxLayout()
        kart_satiri.setSpacing(12)
        self.kartlar = {}

        for anahtar, baslik, renk in [
            ("bakim_sayisi", "Bakım Kaydı", "#16294B"),
            ("toplam_bakim_maliyeti", "Toplam Bakım Maliyeti", "#16294B"),
            ("kalibrasyon_sayisi", "Kalibrasyon Kaydı", "#285CE6"),
            ("ariza_sayisi", "Arıza Kaydı", "#B86B08"),
            ("acik_ariza_sayisi", "Açık Arıza", "#C0392B"),
        ]:
            kart = QFrame()
            kart.setStyleSheet("""
                QFrame {
                    background: white;
                    border: 1px solid #E3EAF5;
                    border-radius: 10px;
                }
                QLabel {
                    border: none;
                }
            """)
            icerik = QVBoxLayout(kart)
            icerik.setContentsMargins(15, 12, 15, 12)

            etiket = QLabel(baslik)
            etiket.setStyleSheet("color: #697993; font-size: 12px;")
            deger = QLabel("0")
            deger.setStyleSheet(f"color: {renk}; font-size: 24px; font-weight: bold;")

            icerik.addWidget(etiket)
            icerik.addWidget(deger)
            self.kartlar[anahtar] = deger
            kart_satiri.addWidget(kart, 1)

        ust_duzen.addLayout(kart_satiri)
        ana.addWidget(self.ust_alan)

        # Sekmeler
        self.rapor_sekmeleri = QTabWidget()
        self.rapor_sekmeleri.setStyleSheet("""
            QTabWidget::pane {
                background: white;
                border: 1px solid #DCE5F3;
                border-radius: 8px;
            }
            QTabBar::tab {
                background: #E3ECFA;
                color: #617493;
                padding: 12px 24px;
                margin-right: 5px;
                font-weight: bold;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
            }
            QTabBar::tab:selected {
                background: white;
                color: #16294B;
                border-bottom: 3px solid #285CE6;
            }
            QTabBar::tab:hover {
                color: #285CE6;
            }
        """)

        self.bakim_tablo = self._sekme_ekle("Bakım Geçmişi", [
            "Cihaz", "Bakım Tarihi", "Yapan Kişi", "Yapılan İşlem", "Maliyet", "Sonraki Bakım"
        ])
        self.kalibrasyon_tablo = self._sekme_ekle("Kalibrasyon", [
            "Cihaz", "Kalibrasyon Tarihi", "Kurum", "Sertifika No", "Geçerlilik Tarihi"
        ])
        self.ariza_tablo = self._sekme_ekle("Arızalar", [
            "Cihaz", "Bildirim Tarihi", "Bildiren", "Açıklama", "Durum", "Çözüm Tarihi"
        ])

        # Ek sekmeler: kendi süzgeç çubuğu ve Excel düğmesi olan hazır rapor sayfaları. İlk açılışta (tembel) oluşturulur,
        # her seçildiğinde güncel veriyle yenilenir.
        self._ek_sekmeler = {}
        for baslik, uretici in EK_SEKMELER:
            self._ek_sekme_yer_tutucu(baslik, uretici)
        self.rapor_sekmeleri.currentChanged.connect(self._sekme_degisti)

        ana.addWidget(self.rapor_sekmeleri, 1)

    def _ek_sekme_yer_tutucu(self, baslik, uretici):
        kap = QScrollArea()
        kap.setWidgetResizable(True)
        kap.setFrameShape(QFrame.NoFrame)
        kap.setStyleSheet("QScrollArea { background: transparent; }")
        sira = self.rapor_sekmeleri.addTab(kap, baslik)
        self._ek_sekmeler[sira] = {"kap": kap, "uretici": uretici, "ekran": None}

    def _sekme_degisti(self, sira):
        """İlk üç sekmede üstteki süzgeç/kartlar görünür; ek rapor sekmelerinde kendi süzgeçleri kullanılır."""
        ek = self._ek_sekmeler.get(sira)
        self.ust_alan.setVisible(ek is None)
        if ek is None:
            return
        if ek["ekran"] is None:
            ek["ekran"] = ek["uretici"](self.api_url, self.token)
            ek["kap"].setWidget(ek["ekran"])
        else:
            ek["ekran"].yenile()

    def ek_sekme_ekrani(self, baslik):
        """Test ve dış çağrılar için: başlığa göre ek rapor ekranı (henüz açılmadıysa None)."""
        for sira, ek in self._ek_sekmeler.items():
            if self.rapor_sekmeleri.tabText(sira) == baslik:
                return ek["ekran"]
        return None

    def _sekme_ekle(self, baslik, kolonlar):
        sayfa = QWidget()
        duzen = QVBoxLayout(sayfa)
        duzen.setContentsMargins(12, 12, 12, 12)
        tablo = self._tablo_olustur(kolonlar)
        cihaz_hucresi_uygula(tablo, 0)                                         # ad üstte (kalın), envanter kodu altta (gri)
        duzen.addWidget(tablo)
        self.rapor_sekmeleri.addTab(sayfa, baslik)
        return tablo

    def _donem_araligi(self, secim=None):
        """Seçili (ya da verilen) dönemin (başlangıç, bitiş) tarihlerini döndürür; 'Tümü' için (None, None)."""
        bugun = QDate.currentDate()
        secim = secim or self.donem.currentText()

        if secim == "Bugün":
            return bugun, bugun
        if secim == "Bu Hafta":
            return bugun.addDays(1 - bugun.dayOfWeek()), bugun
        if secim == "Bu Ay":
            return QDate(bugun.year(), bugun.month(), 1), bugun
        if secim == "Tarih Aralığı":
            return self.baslangic.date(), self.bitis.date()
        return None, None

    def _tarih_kutularini_ayarla(self):
        """Dönem "Tümü" iken tarih kutuları hiçbir şeyi süzmez; etkin ve dolu görünmesi yanıltıcıydı, bu yüzden pasif gösterilir."""
        etkin = self.donem.currentText() != "Tümü"
        for parca in (self.baslangic, self.bitis, self.baslangic_etiketi, self.bitis_etiketi):
            parca.setEnabled(etkin)

    def _donem_degisti(self, *args):
        """Hazır bir dönem seçilince tarih kutuları o dönemin tarihlerini göstersin."""
        self._tarih_kutularini_ayarla()
        bas, bit = self._donem_araligi()
        if bas is None or self.donem.currentText() == "Tarih Aralığı":
            return
        for kutu, tarih in ((self.baslangic, bas), (self.bitis, bit)):
            kutu.blockSignals(True)
            kutu.setDate(tarih)
            kutu.blockSignals(False)

    def _tarih_degisti(self, *args):
        """Tarih elle değiştirilince dönem otomatik 'Tarih Aralığı' olur."""
        if self.donem.currentText() != "Tarih Aralığı":
            self.donem.setCurrentText("Tarih Aralığı")

    def _parametreler(self):
        params = {}

        bas, bit = self._donem_araligi()
        if self.donem.currentText() == "Tarih Aralığı" and bit < bas:
            raise ValueError("Bitiş tarihi başlangıçtan önce olamaz.")


        if bas is not None:
            params["baslangic_tarihi"] = bas.toString("yyyy-MM-dd")
            params["bitis_tarihi"] = bit.toString("yyyy-MM-dd")

        cihaz_id = self.cihaz_sec.currentData()
        if cihaz_id is not None:
            params["cihaz_id"] = cihaz_id

        return params

    def _cihazlari_yukle(self):
        """Cihaz filtresini yalnızca ilk yüklemede doldurur; hata olursa rapor yine çalışır."""
        try:
            yanit = oturum_kontrollu_istek("GET",
                f"{self.api_url}/api/cihaz-raporlari/cihazlar", headers=self._headers(), timeout=15
            )
            if oturum_hatasi_mi(yanit):
                return
            yanit.raise_for_status()
            for cihaz in yanit.json():
                self.cihaz_sec.addItem(
                    f"{cihaz['envanter_kodu']} - {cihaz['cihaz_adi']}", cihaz["cihaz_id"]
                )
            self._cihazlar_yuklendi = True
        except (requests.RequestException, ValueError, KeyError):
            pass

    def _hucre(self, tablo, satir, sutun, deger, renk=None):
        hucre = QTableWidgetItem(str(deger))
        hucre.setFlags(hucre.flags() & ~Qt.ItemIsEditable)
        if renk:
            hucre.setForeground(QColor(renk))
        if sutun == 0:
            font = hucre.font()
            font.setBold(True)
            hucre.setFont(font)
            hucre.setToolTip(cihaz_ipucu(str(deger)))                          # "…" ile kısalan ad/kod ipucunda tam
        tablo.setItem(satir, sutun, hucre)

    def _tabloyu_doldur(self, tablo, satirlar, renkler=None):
        tablo.setRowCount(len(satirlar))
        for satir, degerler in enumerate(satirlar):
            for sutun, deger in enumerate(degerler):
                renk = renkler.get((sutun, deger)) if renkler else None
                self._hucre(tablo, satir, sutun, deger, renk)

    def _filtre_ozeti(self, params):
        if "baslangic_tarihi" in params:
            donem = f"{self._tarih(params['baslangic_tarihi'])} - {self._tarih(params['bitis_tarihi'])}"
        else:
            donem = "Tümü"
        return [
            ("Dönem", donem),
            ("Cihaz", self.cihaz_sec.currentText()),
        ]

    def excel_aktar(self):
        if self._son_veri is None:
            QMessageBox.information(self, "Dışa Aktar", "Önce raporu getirin.")
            return

        dosya_yolu, bicim = kayit_yolu_sec(self, "Raporu Kaydet", f"cihaz_raporu_{datetime.now().strftime('%Y%m%d_%H%M')}")
        if not dosya_yolu:
            return

        try:
            with cikti_dosyasi(dosya_yolu, bicim) as xlsx_yolu:
                excel_dosyasi_olustur(self._son_veri, self._son_filtre, xlsx_yolu)
        except (OSError, RuntimeError) as hata:
            QMessageBox.warning(self, "Kaydedilemedi", f"Dosya kaydedilemedi. Aynı adlı dosya başka bir programda (Excel, PDF okuyucu) açık olabilir ya da klasöre yazma izniniz olmayabilir.\n{hata}")
            return

        QMessageBox.information(self, "Dışa Aktar", f"Rapor {bicim_adi(bicim)} olarak kaydedildi:\n{dosya_yolu}")

    def sayfa_gosterildi(self):
        """Sayfaya her dönüşte açık sekmenin verisi güncellenir: ilk üç sekme ortak süzgeçle, ek sekmeler (rezervasyon, geciken plan) kendi verisiyle.
        Böylece başka sayfada (bakım, arıza, rezervasyon) yapılan değişiklik raporlara kendiliğinden yansır."""
        ek = self._ek_sekmeler.get(self.rapor_sekmeleri.currentIndex())
        if ek is None:
            self.yenile()
        elif ek["ekran"] is not None:
            ek["ekran"].yenile()

    def yenile(self):
        try:
            params = self._parametreler()
        except ValueError as hata:
            QMessageBox.warning(self, "Geçersiz Tarih", str(hata))
            return

        if not self._cihazlar_yuklendi:
            self._cihazlari_yukle()

        try:
            yanit = oturum_kontrollu_istek("GET",
                f"{self.api_url}/api/cihaz-raporlari",
                headers=self._headers(),
                params=params,
                timeout=15,
            )
            if oturum_hatasi_mi(yanit):
                return
            yanit.raise_for_status()
            veri = yanit.json()
        except (requests.RequestException, ValueError) as hata:
            QMessageBox.warning(
                self, "Rapor Hatası", f"Rapor bilgileri alınamadı:\n{istek_hatasi_metni(hata)}"
            )
            return

        # Excel çıktısı ekranda gösterilen (son çekilen) veriyle ve o anki filtrelerle üretilir.
        self._son_veri = veri
        self._son_filtre = self._filtre_ozeti(params)
        self.excel_btn.setEnabled(True)

        ozet = veri.get("ozet", {})
        for anahtar, etiket in self.kartlar.items():
            deger = ozet.get(anahtar, 0)
            if anahtar == "toplam_bakim_maliyeti":
                deger = self._para(deger)
            etiket.setText(str(deger))

        self._tabloyu_doldur(self.bakim_tablo, [
            [
                b["cihaz"],
                self._tarih(b["bakim_tarihi"]),
                b.get("bakim_yapan_kisi") or "—",
                b.get("yapilan_islem") or "—",
                self._para(b["maliyet"]),
                self._tarih(b["sonraki_bakim_tarihi"]),
            ]
            for b in veri.get("bakimlar", [])
        ])

        self._tabloyu_doldur(self.kalibrasyon_tablo, [
            [
                k["cihaz"],
                self._tarih(k.get("kalibrasyon_baslangic_tarihi") or k["islem_tarihi"]),
                k.get("kalibrasyon_yapan_kurum") or "—",
                k.get("sertifika_no") or "—",
                self._tarih(k["gecerlilik_tarihi"]),
            ]
            for k in veri.get("kalibrasyonlar", [])
        ])

        self._tabloyu_doldur(
            self.ariza_tablo,
            [
                [
                    a["cihaz"],
                    self._tarih(a["bildirim_tarihi"]),
                    a.get("bildiren_personel") or "—",
                    a.get("ariza_aciklamasi") or "—",
                    a["durum"],
                    self._tarih(a["cozum_tarihi"]),
                ]
                for a in veri.get("arizalar", [])
            ],
            renkler={(4, "Açık"): "#C0392B", (4, "Çözüldü"): "#16803C"},
        )