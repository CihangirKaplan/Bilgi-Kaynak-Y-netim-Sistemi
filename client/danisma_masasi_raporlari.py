"""TKYS - Danışma Masası Raporları (Salt Okunur)."""

from datetime import datetime

import requests
from client.aramali_kutu import AramaliKutu
from client.ogrenci_gorunen_ad import gorunen_adlar
from client.donem_tarihleri import donem_listesine_tarih_ekle
from client.disa_aktar_dugmesi import disa_aktar_dugmesi_olustur
from client.danisma_rapor_excel import excel_dosyasi_olustur
from client.donem_ipucu import ipucunu_satirin_ustune_koy
from client.kisa_ekran import KompaktDuzen, kaydirmali_icerik
from client.sayfa_tema import ACILIR_OK_STILI, DurumRozetiDelegate, TABLO_STILI, liste_sayfasi_stili, ozet_karti_olustur
from client.rapor_cikti import bicim_adi, cikti_dosyasi, kayit_yolu_sec
from client.api_yoneticisi import (
    oturum_kontrollu_istek,
    oturum_hatasi_mi,
    istek_hatasi_metni,
)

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
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


# Durum hücreleri diğer sayfalardaki gibi renkli rozet olarak çizilir (hücre metni değişmez).
ROZET_RENKLERI = {
    "Tamamlandı": ("#15803D", "#DCFCE7"),
    "Devam Ediyor": ("#1D4ED8", "#DBEAFE"),
    "Onaylandı": ("#15803D", "#DCFCE7"),
    "Onay Bekliyor": ("#B45309", "#FEF3C7"),
    "Aktif": ("#15803D", "#DCFCE7"),
    "Pasif": ("#B91C1C", "#FEE2E2"),
}


class DanismaMasasiRaporlari(QWidget):
    NAVY = "#16294B"
    BLUE = "#285CE6"

    def __init__(self, api_url, token, parent=None):
        super().__init__(parent)

        self.api_url = api_url.rstrip("/")
        self.token = token
        self._son_veri = None
        self._son_filtre = []

        self._arayuz_kur()
        self.yenile()

    def _headers(self):
        return {
            "Authorization": f"Bearer {self.token}"
        }

    @staticmethod
    def _sure(saniye):
        dakika = max(0, int(saniye or 0)) // 60
        return f"{dakika // 60} sa {dakika % 60:02d} dk"

    @staticmethod
    def _tarih(deger):
        if not deger:
            return "—"
        return datetime.fromisoformat(deger).strftime(
            "%d.%m.%Y %H:%M"
        )

    def _tablo_olustur(self, basliklar):
        tablo = QTableWidget()
        tablo.setColumnCount(len(basliklar))
        tablo.setHorizontalHeaderLabels(basliklar)
        tablo.setAlternatingRowColors(False)
        tablo.setEditTriggers(
            QAbstractItemView.NoEditTriggers
        )
        tablo.setSelectionBehavior(
            QAbstractItemView.SelectRows
        )
        tablo.setSelectionMode(
            QAbstractItemView.SingleSelection
        )
        # Öğrenci adı kalan genişliği alır (kısaltılmaz); diğer sütunlar içeriğine göre boyutlanır.
        tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        tablo.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        tablo.horizontalHeader().setMinimumSectionSize(110)
        tablo.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        tablo.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        tablo.verticalHeader().setVisible(False)
        tablo.verticalHeader().setDefaultSectionSize(48)
        tablo.setShowGrid(False)
        tablo.setFrameShape(QFrame.NoFrame)
        tablo.setFocusPolicy(Qt.NoFocus)
        tablo.setStyleSheet(TABLO_STILI)
        return tablo

    def _arayuz_kur(self):
        self.setStyleSheet("""
            QWidget#danismaRaporlari {
                background: #EAF0FA;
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
        self.setObjectName("danismaRaporlari")
        self.setStyleSheet(self.styleSheet() + '''
            QComboBox#danismaDonem {
                min-width: 170px;
            }
            QComboBox#danismaOgrenci {
                min-width: 300px;
            }
            QLabel#filtreEtiket {
                color: #4B5E7E;
                font-size: 13px;
                font-weight: 600;
                background: transparent;
            }
            QLabel#donemOzeti {
                color: #71829D;
                font-size: 12px;
                background: transparent;
            }
            QComboBox, QDateEdit {
                background: #FFFFFF;
                color: #243653;
                border: 1px solid #D1DDED;
                border-radius: 8px;
                padding: 6px 10px;
                min-height: 26px;
                font-size: 13px;
            }
            QComboBox:hover, QDateEdit:hover { border: 1px solid #93B4F5; }
            QComboBox:focus, QDateEdit:focus { border: 1px solid #2563EB; }
            QDateEdit:disabled { background: #F1F5FB; color: #8192AD; }
            QComboBox::drop-down, QDateEdit::drop-down { border: none; width: 26px; }
        ''' + liste_sayfasi_stili() + ACILIR_OK_STILI)

        # Ekran kısaysa (ör. 768 piksellik monitör) içerik kayan bir alana konur; yeterli ekranda kaydırma çubuğu çıkmaz.
        icerik, self._kaydirma = kaydirmali_icerik(self, "danismaIcerik")
        ana = QVBoxLayout(icerik)
        ana.setContentsMargins(24, 20, 24, 18)
        ana.setSpacing(16)

        # Başlık ve ana işlem (diğer liste sayfalarıyla aynı düzen)
        ust = QHBoxLayout()
        ust.setSpacing(16)
        basliklar = QVBoxLayout()
        basliklar.setSpacing(3)
        sayfa_baslik = QLabel("Danışma Masası Raporları")
        sayfa_baslik.setObjectName("baslik")
        sayfa_alt = QLabel("Danışma masası öğrencilerinin görev kayıtları, çalışma süreleri ve onay durumları.")
        sayfa_alt.setObjectName("altBaslik")
        basliklar.addWidget(sayfa_baslik)
        basliklar.addWidget(sayfa_alt)
        ust.addLayout(basliklar, 1)
        ana.addLayout(ust)

        # Filtreler
        filtre_satiri = QHBoxLayout()
        filtre_satiri.setSpacing(10)

        def filtre_etiketi(yazi):
            etiket = QLabel(yazi)
            etiket.setObjectName("filtreEtiket")
            return etiket

        filtre_satiri.addWidget(filtre_etiketi("Dönem"))
        self.donem = QComboBox()
        self.donem.addItems([          # yakından uzağa
            "Bugün",
            "Bu Hafta",
            "Geçen Hafta",
            "Tümü",
            "Tarih Aralığı"
        ])
        self.donem.setCurrentText("Tümü")
        donem_listesine_tarih_ekle(self.donem, self._hazir_aralik)
        self.donem.currentIndexChanged.connect(
            self._tarih_alanlari
        )
        self.donem.setObjectName("danismaDonem")
        self.donem.setFixedWidth(180)
        filtre_satiri.addWidget(self.donem)

        # Başlangıç/bitiş yalnızca "Tarih Aralığı" seçilince görünür (hazır dönemlerde tarihler alttaki satırda yazılıdır).
        self.tarih_alani = QWidget()
        tarih_satiri = QHBoxLayout(self.tarih_alani)
        tarih_satiri.setContentsMargins(0, 0, 0, 0)
        tarih_satiri.setSpacing(10)

        tarih_satiri.addWidget(filtre_etiketi("Başlangıç"))
        self.baslangic = QDateEdit()
        self.baslangic.setCalendarPopup(True)
        self.baslangic.setDisplayFormat("dd.MM.yyyy")
        self.baslangic.setDate(
            QDate.currentDate().addDays(-7)
        )
        self.baslangic.setFixedWidth(140)
        tarih_satiri.addWidget(self.baslangic)

        tarih_satiri.addWidget(filtre_etiketi("Bitiş"))
        self.bitis = QDateEdit()
        self.bitis.setCalendarPopup(True)
        self.bitis.setDisplayFormat("dd.MM.yyyy")
        self.bitis.setDate(QDate.currentDate())
        self.bitis.setFixedWidth(140)
        tarih_satiri.addWidget(self.bitis)
        filtre_satiri.addWidget(self.tarih_alani)

        filtre_satiri.addWidget(filtre_etiketi("Öğrenci"))
        self.ogrenci_sec = AramaliKutu(Qt.ToolTipRole)          # ad ya da numara yazarak aranır
        self.ogrenci_sec.addItem("Tüm Öğrenciler", None)
        self.ogrenci_sec.setObjectName("danismaOgrenci")
        self.ogrenci_sec.setMinimumWidth(300)
        self.ogrenci_sec.setMaximumWidth(460)          # geniş ekranda yana doğru aşırı uzamasın
        filtre_satiri.addWidget(self.ogrenci_sec)
        filtre_satiri.addStretch(1)                    # "Raporu Getir" eskisi gibi sağ uçta

        yenile_btn = QPushButton("↻ Raporu Getir")
        yenile_btn.clicked.connect(self.yenile)
        filtre_satiri.addWidget(yenile_btn)

        # Cihaz raporlarındaki düğmeyle aynı görünüm ve davranış.
        self.excel_btn = disa_aktar_dugmesi_olustur(pasif=True)
        self.excel_btn.clicked.connect(self.excel_aktar)

        ust.addWidget(self.excel_btn, 0, Qt.AlignTop)

        ana.addLayout(filtre_satiri)
        self._donem_ipucu = ipucunu_satirin_ustune_koy(ana, filtre_satiri, self.donem)            # açıklama: satırın üstünde (ortada değil)
        self.donem_ozeti = QLabel("")
        self.donem_ozeti.setObjectName("donemOzeti")
        ana.addWidget(self.donem_ozeti)
        self._tarih_alanlari()

        # Özet kartları
        kart_satiri = QHBoxLayout()
        kart_satiri.setSpacing(12)

        self.kartlar = {}
        self._ozet_kartlari = []
        self._ozet_renkleri = {}

        for anahtar, baslik, renk in [
            ("toplam_gorev", "Toplam Görev", "#16294B"),
            ("devam_eden", "Devam Eden", "#285CE6"),
            ("onay_bekleyen", "Onay Bekleyen", "#B86B08"),
            ("onaylanan", "Onaylanan", "#16803C"),
            ("toplam_calisma_saniye",
             "Toplam Çalışma Süresi", "#16294B"),
            ("onaylanan_calisma_saniye",
             "Onaylı Çalışma Süresi", "#16803C"),
        ]:
            kart, deger = ozet_karti_olustur(baslik, renk)
            self.kartlar[anahtar] = deger
            self._ozet_kartlari.append(kart)
            self._ozet_renkleri[anahtar] = renk
            kart_satiri.addWidget(kart, 1)

        ana.addLayout(kart_satiri)

        # Excel aktarımı (sayfa başlığındaki düğme) her iki rapor sekmesi için ortaktır.

        # İki sekmeli raporlama alanı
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

        # 1. sekme: Görev Kayıtları
        gorev_sayfasi = QWidget()
        gorev_layout = QVBoxLayout(gorev_sayfasi)
        self._gorev_duzeni = gorev_layout
        gorev_layout.setContentsMargins(12, 12, 12, 12)

        self.gorev_tablo = self._tablo_olustur([
            "Öğrenci",
            "Başlangıç",
            "Bitiş",
            "Çalışma Süresi",
            "Görev Durumu",
            "Onay Durumu"
        ])

        for sutun in (4, 5):
            self.gorev_tablo.setItemDelegateForColumn(sutun, DurumRozetiDelegate(ROZET_RENKLERI, self.gorev_tablo))
        gorev_layout.addWidget(self.gorev_tablo)

        self.rapor_sekmeleri.addTab(
            gorev_sayfasi, "Görev Kayıtları"
        )

        # 2. sekme: Öğrencilere Göre Raporlar
        ogrenci_sayfasi = QWidget()
        ogrenci_layout = QVBoxLayout(ogrenci_sayfasi)
        self._ogrenci_duzeni = ogrenci_layout
        ogrenci_layout.setContentsMargins(12, 12, 12, 12)

        self.ogrenci_tablo = self._tablo_olustur([
            "Öğrenci",
            "Öğrenci No",
            "Güncel Durum",
            "Görev",
            "Onay Bekleyen",
            "Onaylanan",
            "Toplam Süre",
            "Onaylı Süre"
        ])

        self.ogrenci_tablo.setItemDelegateForColumn(2, DurumRozetiDelegate(ROZET_RENKLERI, self.ogrenci_tablo))
        ogrenci_layout.addWidget(self.ogrenci_tablo)

        self.rapor_sekmeleri.addTab(
            ogrenci_sayfasi, "Öğrencilere Göre Raporlar"
        )

        # Görev kayıtları varsayılan olarak açık olsun.
        self.rapor_sekmeleri.setCurrentIndex(0)
        ana.addWidget(self.rapor_sekmeleri, 1)

        # Kısa ekranda başlık alt yazısı gizlenir, boşluklar ve satırlar daralır: liste daha çok satır gösterir. Altı kart tek satıra sığmadığı için kartlar yan yana kalır, yalnızca alçalır.
        self._kompakt_duzen = KompaktDuzen(
            ana, sayfa_alt, filtre_satiri, [], {}, {}, self.gorev_tablo, satir_yuksekligi=48,
        )
        self._kompakt_duzen.guncelle(self.height())

    def _kompakt_guncelle(self):
        self._kompakt_duzen.guncelle(self.height())
        satir = 36 if self._kompakt_duzen.kompakt else 48
        for tablo in (self.gorev_tablo, self.ogrenci_tablo):
            tablo.verticalHeader().setDefaultSectionSize(satir)
            for sira in range(tablo.rowCount()):
                tablo.setRowHeight(sira, satir)
        for duzen in (self._gorev_duzeni, self._ogrenci_duzeni):
            duzen.setContentsMargins(*((6, 4, 6, 4) if self._kompakt_duzen.kompakt else (12, 12, 12, 12)))
        kompakt = bool(self._kompakt_duzen.kompakt)
        for kart, anahtar in zip(self._ozet_kartlari, self._ozet_renkleri):
            kart.layout().setContentsMargins(*((12, 6, 14, 6) if kompakt else (16, 14, 18, 14)))
            self.kartlar[anahtar].setStyleSheet(
                f"QLabel#ozetDeger {{ color: {self._ozet_renkleri[anahtar]}; font-size: 20px; }}" if kompakt
                else f"QLabel#ozetDeger {{ color: {self._ozet_renkleri[anahtar]}; }}"
            )

    def resizeEvent(self, olay):
        super().resizeEvent(olay)
        self._kompakt_guncelle()

    def showEvent(self, olay):
        super().showEvent(olay)
        self._kompakt_guncelle()

    @staticmethod
    def _hazir_aralik(secim):
        """Hazır dönemin (ilk gün, son gün) QDate çifti; 'Tümü' / 'Tarih Aralığı' için None."""
        bugun = QDate.currentDate()
        if secim == "Bugün":
            return bugun, bugun
        if secim == "Bu Hafta":
            return bugun.addDays(1 - bugun.dayOfWeek()), bugun
        if secim == "Geçen Hafta":
            bu_hafta = bugun.addDays(1 - bugun.dayOfWeek())
            return bu_hafta.addDays(-7), bu_hafta.addDays(-1)
        return None

    def _tarih_alanlari(self, *args):
        secim = self.donem.currentText()
        hazir = self._hazir_aralik(secim)
        if hazir is not None:
            self.baslangic.setDate(hazir[0])
            self.bitis.setDate(hazir[1])

        ozel = secim == "Tarih Aralığı"
        self.baslangic.setEnabled(ozel)
        self.bitis.setEnabled(ozel)
        self.tarih_alani.setVisible(ozel)
        if secim == "Tümü":
            self.donem_ozeti.setText("Seçilen dönem: tüm kayıtlar")
        else:
            self.donem_ozeti.setText(
                f"Seçilen dönem: {self.baslangic.date().toString('dd.MM.yyyy')} – {self.bitis.date().toString('dd.MM.yyyy')}"
            )

    def _parametreler(self):
        secim = self.donem.currentText()
        params = {}
        hazir = self._hazir_aralik(secim)

        if hazir is not None:
            bas, bit = hazir

        elif secim == "Tarih Aralığı":
            bas = self.baslangic.date()
            bit = self.bitis.date()

            if bit < bas:
                raise ValueError(
                    "Bitiş tarihi başlangıçtan önce olamaz."
                )

        else:
            bas = bit = None

        if bas is not None:
            params["baslangic_tarihi"] = bas.toString(
                "yyyy-MM-dd"
            )
            params["bitis_tarihi"] = bit.toString(
                "yyyy-MM-dd"
            )

        ogrenci_id = self.ogrenci_sec.currentData()
        if ogrenci_id is not None:
            params["ogrenci_id"] = ogrenci_id

        return params

    def _ogrenci_listesini_guncelle(self, ogrenciler, tam_liste):
        """Öğrenci filtresini gelen raporla eşitler; pasife alınan / yeniden aktif edilen öğrencinin adı hemen buna göre yazılır.

        Rapor tek öğrenciye süzülmüşse (tam_liste=False) liste korunur, yalnız gelen öğrencinin adı güncellenir."""
        kutu = self.ogrenci_sec
        gorunenler = gorunen_adlar((o["ad_soyad"], o["ogrenci_numarasi"]) for o in ogrenciler)   # yalnızca ad; aynı adlılarda numaranın son 4 hanesi
        if tam_liste:
            while kutu.count() > 1:
                kutu.removeItem(kutu.count() - 1)
        for ogrenci, gorunen in zip(ogrenciler, gorunenler):
            if ogrenci.get("aktif_mi") is False:
                gorunen += " (pasif)"
            sira = kutu.findData(ogrenci["ogrenci_id"])
            if sira < 0:
                kutu.addItem(gorunen, ogrenci["ogrenci_id"])
                sira = kutu.count() - 1
            elif not tam_liste:
                gorunen = gorunen if kutu.itemText(sira).endswith(" (pasif)") != gorunen.endswith(" (pasif)") else kutu.itemText(sira)
                kutu.setItemText(sira, gorunen)
                if sira == kutu.currentIndex():
                    kutu.setEditText(gorunen)
            kutu.setItemData(sira, f"{ogrenci['ad_soyad']} - {ogrenci['ogrenci_numarasi']}", Qt.ToolTipRole)

    def _hucre(self, tablo, satir, sutun, deger, renk=None):
        hucre = QTableWidgetItem(str(deger))
        hucre.setFlags(
            hucre.flags() & ~Qt.ItemIsEditable
        )

        if renk:
            hucre.setForeground(QColor(renk))

        if sutun == 0:
            font = hucre.font()
            font.setBold(True)
            hucre.setFont(font)

        tablo.setItem(satir, sutun, hucre)

    @staticmethod
    def _ogrenci_durumu(ogrenci):
        aktif = ogrenci.get("aktif_mi")
        if aktif is None:
            return "—"          # eski sunucu bu alanı göndermez
        return "Aktif" if aktif else "Pasif"

    def _filtre_ozeti(self, params):
        if "baslangic_tarihi" in params:
            gun = lambda metin: QDate.fromString(metin, "yyyy-MM-dd").toString("dd.MM.yyyy")
            donem = f"{gun(params['baslangic_tarihi'])} - {gun(params['bitis_tarihi'])}"
        else:
            donem = "Tümü"
        return [
            ("Dönem", donem),
            ("Öğrenci", self.ogrenci_sec.currentText()),
        ]

    def excel_aktar(self):
        if self._son_veri is None:
            QMessageBox.information(self, "Dışa Aktar", "Önce raporu getirin.")
            return

        dosya_yolu, bicim = kayit_yolu_sec(self, "Raporu Kaydet", f"danisma_masasi_raporu_{datetime.now().strftime('%Y%m%d_%H%M')}")
        if not dosya_yolu:
            return

        try:
            with cikti_dosyasi(dosya_yolu, bicim) as xlsx_yolu:
                excel_dosyasi_olustur(self._son_veri, self._son_filtre, xlsx_yolu)
        except (OSError, RuntimeError) as hata:
            QMessageBox.warning(self, "Kaydedilemedi", f"Dosya kaydedilemedi. Aynı adlı dosya başka bir programda (Excel, PDF okuyucu) açık olabilir ya da klasöre yazma izniniz olmayabilir.\n{hata}")
            return

        QMessageBox.information(self, "Dışa Aktar", f"Rapor {bicim_adi(bicim)} olarak kaydedildi:\n{dosya_yolu}")

    def yenile(self):
        if not self.ogrenci_sec.secimi_tamamla():
            QMessageBox.information(self, "Öğrenci Seçin", "Yazdığınız ada uyan tek bir öğrenci bulunamadı. Listeden bir öğrenci seçin.")
            return
        try:
            params = self._parametreler()
        except ValueError as hata:
            QMessageBox.warning(
                self, "Geçersiz Tarih", str(hata)
            )
            return

        try:
            yanit = oturum_kontrollu_istek("GET",
                f"{self.api_url}/api/danisma/raporlar",
                headers=self._headers(),
                params=params,
                timeout=15
            )
            if oturum_hatasi_mi(yanit):
                return
            yanit.raise_for_status()
            veri = yanit.json()

        except (requests.RequestException, ValueError) as hata:
            QMessageBox.warning(
                self,
                "Rapor Hatası",
                f"Rapor bilgileri alınamadı:\n{istek_hatasi_metni(hata)}"
            )
            return

        # Excel çıktısı ekranda gösterilen (son çekilen) veriyle ve o anki filtrelerle üretilir.
        self._son_veri = veri
        self._son_filtre = self._filtre_ozeti(params)
        self.excel_btn.setEnabled(True)

        ozet = veri.get("ozet", {})

        for anahtar, etiket in self.kartlar.items():
            deger = ozet.get(anahtar, 0)

            if anahtar in (
                "toplam_calisma_saniye",
                "onaylanan_calisma_saniye"
            ):
                deger = self._sure(deger)

            etiket.setText(str(deger))

        ogrenciler = veri.get("ogrenci_ozetleri", [])

        self._ogrenci_listesini_guncelle(ogrenciler, tam_liste="ogrenci_id" not in params)

        self.ogrenci_tablo.setRowCount(len(ogrenciler))

        for satir, ogrenci in enumerate(ogrenciler):
            degerler = [
                ogrenci["ad_soyad"],
                ogrenci["ogrenci_numarasi"],
                self._ogrenci_durumu(ogrenci),
                ogrenci["toplam_gorev"],
                ogrenci["onay_bekleyen"],
                ogrenci["onaylanan"],
                self._sure(ogrenci["toplam_saniye"]),
                self._sure(ogrenci["onaylanan_saniye"])
            ]

            for sutun, deger in enumerate(degerler):
                self._hucre(
                    self.ogrenci_tablo,
                    satir, sutun, deger,
                    "#C0392B" if deger == "Pasif" else None
                )

        oturumlar = veri.get("oturumlar", [])
        self.gorev_tablo.setRowCount(len(oturumlar))

        for satir, oturum in enumerate(oturumlar):
            tamamlandi = (
                oturum.get("bitis_zamani") is not None
            )
            onaylandi = oturum.get("onaylandi_mi", False)

            degerler = [
                oturum.get("ad_soyad", ""),
                self._tarih(oturum["baslangic_zamani"]),
                self._tarih(oturum.get("bitis_zamani")),
                (
                    self._sure(oturum["toplam_saniye"])
                    if tamamlandi else "Devam Ediyor"
                ),
                "Tamamlandı" if tamamlandi else "Devam Ediyor",
                (
                    "Onaylandı" if onaylandi
                    else "Onay Bekliyor" if tamamlandi
                    else "—"
                )
            ]

            for sutun, deger in enumerate(degerler):
                renk = None

                if sutun == 4:
                    renk = (
                        "#16803C" if tamamlandi else "#285CE6"
                    )
                elif sutun == 5:
                    renk = (
                        "#16803C" if onaylandi else "#B86B08"
                    )

                self._hucre(
                    self.gorev_tablo,
                    satir, sutun, deger, renk
                )
