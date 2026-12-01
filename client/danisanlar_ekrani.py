"""
Danışanlar sayfası: psikoloğa göre danışanlar, bilgileri, randevu özeti ve geçmişi.

Danışanlar projede bilerek yalnızca bir kodla tutulur (kişisel veri yoktur, FR-008). Bu sayfa yalnızca kod,
ücret, istisna türü, aktiflik, oluşturan psikolog ve randevu bilgilerini gösterir.

Görünürlük sunucuda uygulanır: psikolog yalnızca kendi oluşturduğu danışanları görür; diğer roller psikolog seçerek
o psikologun danışanlarını ya da tümünü görür.
"""

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QFormLayout, QFrame, QGridLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton, QSplitter, QStackedWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from client.api_yoneticisi import oturum_hatasi_mi, oturum_kontrollu_istek
from client.api_yoneticisi import api_hata_mesaji
from PySide6.QtWidgets import QDialog
from client.danisan_bilgi_diyalogu import DanisanBilgiDialog
from client.liste_excel import excel_dugmesi_olustur, listeyi_excele_aktar
from client.siniflandirma import yas_etiketi
from client.randevu_ekranlari import (
    DURUM_ETIKETLERI, DURUM_RENKLERI, RandevuAnaEkrani,
    ara_normalle, randevu_zamani, tarih_saat_metinleri,
)
from client.tablo_siralama import siralanabilir_yap
from client.tablo_tasarimi import ortak_liste_stili_uygula

ISTISNA_ETIKETLERI = {"YOK": "Yok", "KANSER": "Kanser hastası", "SEHIT_GAZI": "Şehit / gazi yakını"}
DANISAN_TABLO_BASLIKLARI = ["Danışan Kodu", "Psikolog", "Yaş Grubu", "Ücret", "Randevu", "Durum"]
GECMIS_TABLO_BASLIKLARI = ["Tarih", "Saat", "Oda", "Durum"]
BOLUMLER = [("Bilgiler", 0), ("Özet", 1), ("Randevular", 2)]


# ------------------------------------------------------------------ saf yardımcılar
def istisna_etiketi(kod):
    if not kod:
        return "Yok"
    return ISTISNA_ETIKETLERI.get(kod, str(kod).replace("_", " ").capitalize())


def tarih_metni(deger):
    zaman = randevu_zamani(deger)
    return zaman.strftime("%d.%m.%Y") if zaman else "-"


def randevulari_danisana_gore(randevular):
    gruplar = {}
    for r in randevular:
        gruplar.setdefault(r.get("danisan_kod_id"), []).append(r)
    return gruplar


def danisan_ozeti(randevular, simdi):
    """Durum sayıları, ilk randevu, son (geçmişteki en yakın) randevu ve sıradaki planlı randevu."""
    sayilar = {durum: 0 for durum in DURUM_ETIKETLERI}
    for r in randevular:
        if r.get("durum") in sayilar:
            sayilar[r["durum"]] += 1
    gecerli = [(randevu_zamani(r.get("baslangic_zamani")), r) for r in randevular if r.get("durum") != "IPTAL_EDILDI"]
    zamanlar = sorted(z for z, _ in gecerli if z is not None)
    gecmis = [z for z in zamanlar if z < simdi]
    gelecek = sorted(z for z, r in gecerli if z is not None and z >= simdi and r.get("durum") == "PLANLANDI")
    return {
        "sayilar": sayilar,
        "toplam": len(randevular),
        "ilk": zamanlar[0] if zamanlar else None,
        "son": gecmis[-1] if gecmis else None,
        "siradaki": gelecek[0] if gelecek else None,
    }


def danisan_satir_metinleri(danisan, psikolog_adi, randevu_sayisi):
    """Tablodaki bir satırın görünen metinleri, sütun sırasıyla (DANISAN_TABLO_BASLIKLARI).

    Tablo bu metinlerle çizilir ve arama bu metinler üzerinden yapılır: yeni bir sütun buraya eklenince aranabilir olur.
    """
    return (
        str(danisan.get("danisan_kod_id") or ""),
        psikolog_adi,
        yas_etiketi(danisan.get("yas_grubu")),
        "Ücretli" if danisan.get("ucretli_mi") else "Ücretsiz",
        str(randevu_sayisi),
        "Aktif" if danisan.get("aktif_mi", True) else "Pasif",
    )


def danisanlari_filtrele(danisanlar, psikolog_adlari, arama="", randevu_sayilari=None):
    """Arama: tabloda görünen tüm sütunlar (Türkçe karakter ve büyük/küçük harf duyarsız)."""
    aranan = ara_normalle(arama).strip()
    if not aranan:
        return list(danisanlar)
    sayilar = randevu_sayilari or {}
    sonuc = []
    for danisan in danisanlar:
        psikolog_id = danisan.get("olusturan_psikolog_id")
        psikolog = psikolog_adlari.get(psikolog_id, f"Psikolog #{psikolog_id}" if psikolog_id is not None else "-")
        metinler = danisan_satir_metinleri(danisan, psikolog, sayilar.get(danisan.get("danisan_kod_id"), 0))
        if aranan in ara_normalle(" ".join(m for m in metinler if m != "-")):
            sonuc.append(danisan)
    return sonuc


SAYFA_STILI = """
    QLineEdit, QComboBox {
        background-color: white; border: 1px solid #CBD5E1; border-radius: 8px;
        padding: 7px 10px; color: #0F172A; font-size: 13px;
    }
    QLineEdit:focus, QComboBox:focus { border: 1px solid #3B82F6; }
    /* Ana pencerenin genel stili her açılır kutuya min-width: 170px verir; bu sayfada geçersiz kılınır. */
    QComboBox { min-width: 120px; }
    QPushButton#btn_yenile {
        background-color: white; border: 1px solid #CBD5E1; border-radius: 8px;
        padding: 7px 14px; color: #1E293B; font-weight: bold;
    }
    QPushButton#btn_yenile:hover { background-color: #F1F5F9; }
    QPushButton#segment {
        background-color: white; border: 1px solid #CBD5E1; border-radius: 8px;
        padding: 7px 16px; color: #475569; font-weight: bold;
    }
    QPushButton#segment:checked { background-color: #0A1F5C; border: 1px solid #0A1F5C; color: white; }
    QLabel#lbl_sayac { color: #64748B; font-size: 12px; font-weight: bold; }
    QCheckBox { color: #475569; font-weight: bold; }
    QPushButton#btn_durum {
        background-color: white; border: 1px solid #CBD5E1; border-radius: 8px; padding: 7px 14px;
        color: #475569; font-weight: bold;
    }
    QPushButton#btn_durum:hover { background-color: #F1F5F9; }
    QLabel#lbl_danisan_kodu { color: #0A1F5C; font-size: 18px; font-weight: bold; }
    QLabel#lbl_alt_baslik { color: #64748B; font-size: 12px; }
    QLabel#lbl_secim_yok { color: #64748B; font-size: 14px; font-weight: bold; }
    QFrame#detay_kutusu { background-color: white; border: 1px solid #D0D7E5; border-radius: 8px; }
    QLabel#alan_adi { color: #64748B; font-weight: bold; }
    QLabel#alan_degeri { color: #0F172A; }
"""


class DanisanlarEkrani(QWidget):
    """Psikolog seçilince onun danışanları listelenir; danışan seçilince bilgileri, özeti ve geçmişi düğmelerle görülür."""

    def __init__(self, api_url, token, mevcut_psikolog_id):
        super().__init__()
        self.api_url = api_url
        self.token = token
        self.mevcut_psikolog_id = mevcut_psikolog_id
        self.danisanlar = []
        self._son_danisan_filtre_id = None
        self.randevular = []
        self.psikolog_adlari = {}
        self.pasif_psikologlar = set()          # adı gösterilen ama artık aktif olmayan (pasif / başka role geçmiş) psikologlar
        self.oda_adlari = {}
        self.randevu_gruplari = {}      # danışan kodu -> randevu listesi (yalnızca açılmış/yüklenmiş danışanlar; sayılar için randevu_sayilari)
        self.randevu_sayilari = {}      # danışan kodu -> toplam randevu sayısı (hafif sunucu özeti)
        self._randevular_tek_tek = False  # True: randevu geçmişi danışan seçilince istenir; False: eski sunucu, tümü baştan yüklendi

        kok = QVBoxLayout(self)
        kok.setContentsMargins(0, 0, 0, 0)
        kok.setSpacing(10)
        kok.addLayout(self._ust_cubuk())

        self._yukleme_hatalari = {}
        self.lbl_yukleme_hatasi = QLabel()
        self.lbl_yukleme_hatasi.setObjectName("danisanYuklemeHatasi")
        self.lbl_yukleme_hatasi.setWordWrap(True)
        self.lbl_yukleme_hatasi.setStyleSheet(
            "color: #B42318; padding: 8px; font-size: 12px;"
        )
        self.lbl_yukleme_hatasi.hide()
        kok.addWidget(self.lbl_yukleme_hatasi)

        self.bolucu = QSplitter(Qt.Horizontal)
        self.bolucu.setChildrenCollapsible(False)
        self.bolucu.addWidget(self._liste_paneli())
        self.bolucu.addWidget(self._detay_paneli())
        self.bolucu.setStretchFactor(0, 1)           # eskiden 3:2 idi: dar ekranda randevu geçmişi tablosunda oda adı sıkışıp kısalıyordu
        self.bolucu.setStretchFactor(1, 1)
        kok.addWidget(self.bolucu, 1)

        self.setStyleSheet(SAYFA_STILI)
        self._detay_goster(None)
        self.verileri_cek()

    # ------------------------------------------------------------------ arayüz
    def _ust_cubuk(self):
        cubuk = QHBoxLayout()
        cubuk.setSpacing(8)

        self.cmb_psikolog = QComboBox()
        self.cmb_psikolog.addItem("Tüm psikologlar", None)
        self.cmb_psikolog.currentIndexChanged.connect(self._psikolog_degisti)

        self.arama = QLineEdit()
        self.arama.setPlaceholderText("Ara: kod, psikolog, yaş grubu, durum...")
        self.arama.setClearButtonEnabled(True)
        self.arama.setMinimumWidth(160)
        self.arama.textChanged.connect(self.tabloyu_guncelle)

        self.lbl_sayac = QLabel("")
        self.lbl_sayac.setObjectName("lbl_sayac")

        self.chk_pasif = QCheckBox("Pasifleri göster")
        self.chk_pasif.toggled.connect(lambda *_: self._danisanlari_yukle())

        self.btn_yenile = QPushButton("⟳  Yenile")
        self.btn_yenile.setObjectName("btn_yenile")
        self.btn_yenile.setCursor(Qt.PointingHandCursor)
        self.btn_yenile.clicked.connect(self.verileri_cek)

        cubuk.addWidget(self.cmb_psikolog)
        cubuk.addWidget(self.arama, 1)
        cubuk.addWidget(self.chk_pasif)
        cubuk.addWidget(self.lbl_sayac)
        self.btn_excel = excel_dugmesi_olustur(self.excele_aktar)
        self.btn_excel.setStyleSheet(self.btn_excel.styleSheet().replace("padding: 10px 18px", "padding: 7px 14px"))
        cubuk.addWidget(self.btn_excel)
        cubuk.addWidget(self.btn_yenile)
        return cubuk

    def _liste_paneli(self):
        self.tablo = QTableWidget()
        siralanabilir_yap(self.tablo)
        self.tablo.setColumnCount(len(DANISAN_TABLO_BASLIKLARI))
        self.tablo.setHorizontalHeaderLabels(DANISAN_TABLO_BASLIKLARI)
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tablo.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)  # kod kırpılmasın
        self.tablo.verticalHeader().setVisible(False)
        self.tablo.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tablo.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tablo.setSelectionMode(QAbstractItemView.SingleSelection)
        ortak_liste_stili_uygula(self.tablo)
        self.tablo.itemSelectionChanged.connect(self._secim_degisti)
        self.tablo.setMinimumWidth(360)
        return self.tablo

    def _detay_paneli(self):
        kutu = QFrame()
        kutu.setObjectName("detay_kutusu")
        kutu.setMinimumWidth(470)
        yerlesim = QVBoxLayout(kutu)
        yerlesim.setContentsMargins(14, 14, 14, 14)
        yerlesim.setSpacing(10)

        self.lbl_secim_yok = QLabel("Ayrıntıları görmek için bir danışan seçin.")
        self.lbl_secim_yok.setObjectName("lbl_secim_yok")
        self.lbl_secim_yok.setAlignment(Qt.AlignCenter)
        self.lbl_secim_yok.setWordWrap(True)
        yerlesim.addWidget(self.lbl_secim_yok, 1)

        self.detay_icerik = QWidget()
        icerik = QVBoxLayout(self.detay_icerik)
        icerik.setContentsMargins(0, 0, 0, 0)
        icerik.setSpacing(10)

        baslik = QHBoxLayout()
        basliklar = QVBoxLayout()
        self.lbl_kod = QLabel("")
        self.lbl_kod.setObjectName("lbl_danisan_kodu")
        self.lbl_alt = QLabel("")
        self.lbl_alt.setObjectName("lbl_alt_baslik")
        basliklar.addWidget(self.lbl_kod)
        basliklar.addWidget(self.lbl_alt)
        baslik.addLayout(basliklar, 1)
        self.btn_durum = QPushButton("Pasife Al")
        self.btn_durum.setObjectName("btn_durum")
        self.btn_durum.setCursor(Qt.PointingHandCursor)
        self.btn_durum.clicked.connect(self.durum_degistir)
        baslik.addWidget(self.btn_durum, 0, Qt.AlignTop)
        icerik.addLayout(baslik)

        dugmeler = QHBoxLayout()
        dugmeler.setSpacing(6)
        self.bolum_dugmeleri = QButtonGroup(self)
        self.bolum_dugmeleri.setExclusive(True)
        self.btn_bolumler = {}
        for etiket, sira in BOLUMLER:
            dugme = QPushButton(etiket)
            dugme.setObjectName("segment")
            dugme.setCheckable(True)
            dugme.setCursor(Qt.PointingHandCursor)
            self.bolum_dugmeleri.addButton(dugme, sira)
            dugmeler.addWidget(dugme)
            self.btn_bolumler[etiket] = dugme
        dugmeler.addStretch()
        self.btn_bolumler["Bilgiler"].setChecked(True)
        self.bolum_dugmeleri.idClicked.connect(lambda sira: self.bolumler.setCurrentIndex(sira))
        icerik.addLayout(dugmeler)

        self.bolumler = QStackedWidget()
        self.bolumler.addWidget(self._bilgiler_sayfasi())
        self.bolumler.addWidget(self._ozet_sayfasi())
        self.bolumler.addWidget(self._gecmis_sayfasi())
        icerik.addWidget(self.bolumler, 1)
        yerlesim.addWidget(self.detay_icerik, 1)
        return kutu

    @staticmethod
    def _alan_etiketi(metin, adi):
        etiket = QLabel(metin)
        etiket.setObjectName(adi)
        return etiket

    def _bilgiler_sayfasi(self):
        sayfa = QWidget()
        form = QFormLayout(sayfa)
        form.setContentsMargins(0, 8, 0, 0)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(10)
        self.bilgi_alanlari = {}
        for anahtar, ad in (("kod", "Danışan kodu"), ("ucret", "Ücret durumu"), ("istisna", "İstisna türü"),
                            ("yas", "Yaş grubu"), ("durum", "Durum"), ("psikolog", "Oluşturan psikolog"), ("tarih", "Oluşturulma tarihi")):
            deger = self._alan_etiketi("", "alan_degeri")
            deger.setTextInteractionFlags(Qt.TextSelectableByMouse)
            self.bilgi_alanlari[anahtar] = deger
            form.addRow(self._alan_etiketi(ad, "alan_adi"), deger)
        self.btn_bilgi_duzenle = QPushButton("Bilgileri Düzenle")
        self.btn_bilgi_duzenle.setObjectName("btn_durum")
        self.btn_bilgi_duzenle.setCursor(Qt.PointingHandCursor)
        self.btn_bilgi_duzenle.clicked.connect(self.bilgileri_duzenle)
        duzenle_satiri = QHBoxLayout()
        duzenle_satiri.addWidget(self.btn_bilgi_duzenle)
        duzenle_satiri.addStretch()
        form.addRow(duzenle_satiri)
        return sayfa

    def _ozet_sayfasi(self):
        sayfa = QWidget()
        yerlesim = QVBoxLayout(sayfa)
        yerlesim.setContentsMargins(0, 8, 0, 0)
        yerlesim.setSpacing(12)
        kartlar = QGridLayout()
        kartlar.setSpacing(8)
        self.ozet_sayilari = {}
        for sira, durum in enumerate(("PLANLANDI", "TAMAMLANDI", "GELMEDI", "IPTAL_EDILDI")):
            arka, yazi = DURUM_RENKLERI[durum]
            kart = QFrame()
            kart.setStyleSheet(f"QFrame {{ background-color: {arka}; border-radius: 10px; }}")
            kart.setMinimumHeight(66)   # sayı ve ad kırpılmasın
            k_yerlesim = QVBoxLayout(kart)
            k_yerlesim.setContentsMargins(12, 6, 12, 6)
            k_yerlesim.setSpacing(0)
            sayi = QLabel("0")
            sayi.setAlignment(Qt.AlignCenter)
            sayi.setStyleSheet(f"color: {yazi}; font-size: 22px; font-weight: bold; background: transparent;")
            ad = QLabel(DURUM_ETIKETLERI[durum])
            ad.setAlignment(Qt.AlignCenter)
            ad.setStyleSheet(f"color: {yazi}; font-size: 12px; font-weight: bold; background: transparent;")
            k_yerlesim.addWidget(sayi)
            k_yerlesim.addWidget(ad)
            kartlar.addWidget(kart, sira // 2, sira % 2)
            self.ozet_sayilari[durum] = sayi
        yerlesim.addLayout(kartlar)

        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(8)
        self.ozet_alanlari = {}
        for anahtar, ad in (("toplam", "Toplam randevu"), ("ilk", "İlk randevu"),
                            ("son", "Son randevu"), ("siradaki", "Sıradaki randevu")):
            deger = self._alan_etiketi("-", "alan_degeri")
            self.ozet_alanlari[anahtar] = deger
            form.addRow(self._alan_etiketi(ad, "alan_adi"), deger)
        yerlesim.addLayout(form)
        yerlesim.addStretch()
        return sayfa

    def _gecmis_sayfasi(self):
        self.gecmis_tablosu = QTableWidget()
        self.gecmis_tablosu.setColumnCount(len(GECMIS_TABLO_BASLIKLARI))
        self.gecmis_tablosu.setHorizontalHeaderLabels(GECMIS_TABLO_BASLIKLARI)
        baslik = self.gecmis_tablosu.horizontalHeader()
        baslik.setSectionResizeMode(QHeaderView.ResizeToContents)
        baslik.setSectionResizeMode(2, QHeaderView.Stretch)   # oda adı kalan yeri alır; rozet ve tarih kırpılmaz
        self.gecmis_tablosu.verticalHeader().setVisible(False)
        self.gecmis_tablosu.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.gecmis_tablosu.setSelectionBehavior(QAbstractItemView.SelectRows)
        ortak_liste_stili_uygula(self.gecmis_tablosu)
        return self.gecmis_tablosu

    # ------------------------------------------------------------------ veri
    def _yukleme_durumu(self, yol, mesaj=None):
        if mesaj:
            self._yukleme_hatalari[yol] = mesaj
        else:
            self._yukleme_hatalari.pop(yol, None)

        metin = "\n".join(dict.fromkeys(self._yukleme_hatalari.values()))        # aynı izin birden çok listede eksikse tek satır
        if metin:
            metin += (
                "\nListe yenilenemedi; gösterilen bilgiler "
                "güncel olmayabilir."
            )

        self.lbl_yukleme_hatasi.setText(metin)
        self.lbl_yukleme_hatasi.setVisible(bool(metin))

    # Sayfanın yüklediği listeler ve bunları sunucudan alabilmek için gereken izinler (menüdeki `ek_izin` ile aynı).
    GEREKLI_IZINLER = {
        "/api/odalar": "Oda kullanım durumunu görüntüleme",
        "/api/psikologlar": "Randevu takvimini görüntüleme",
        "/api/randevular": "Randevu takvimini görüntüleme",
        "/api/danisan-randevu-sayilari": "Randevu takvimini görüntüleme",
    }

    def _yetki_mesaji(self, yol, mesaj):
        """403'te ham uç adı ve genel yetki cümlesi yerine hangi iznin eksik olduğunu söyler."""
        izin = self.GEREKLI_IZINLER.get(yol.split("?")[0])
        if izin is None:
            return f"{yol}: {mesaj}"
        return f"Rolünüzde '{izin}' izni yok; bu izin olmadan sayfa tam çalışmaz. Sistem yöneticinize bildirin."

    def _api_liste_getir(self, yol, params=None):
        try:
            cevap = oturum_kontrollu_istek(
                "GET",
                f"{self.api_url}{yol}",
                params=params,
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=5,
            )

            if oturum_hatasi_mi(cevap):
                return None

            if cevap.status_code != 200:
                self._yukleme_durumu(
                    yol,
                    self._yetki_mesaji(yol, api_hata_mesaji(cevap)) if cevap.status_code == 403 else f"{yol}: {api_hata_mesaji(cevap)}",
                )
                return None

            veri = cevap.json()
            if (
                not isinstance(veri, list)
                or not all(isinstance(k, dict) for k in veri)
            ):
                raise ValueError("Geçersiz liste yanıtı")

            self._yukleme_durumu(yol)
            return veri

        except Exception as hata:
            self._yukleme_durumu(
                yol, f"{yol}: {api_hata_mesaji(hata=hata)}"
            )
            return None

    def _sozluk_cek(self, yol, anahtar, deger, onceki):
        liste = self._api_liste_getir(yol)
        if liste is None:
            return onceki
        try:
            return {k[anahtar]: k[deger] for k in liste}
        except (KeyError, TypeError):
            self._yukleme_durumu(
                yol, f"{yol}: Sunucudan beklenmeyen veri alındı."
            )
            return onceki


    def _psikologlari_yukle(self):
        """Psikolog kutusunu doldurur; giriş yapan kişi psikologsa kendi adına kilitlenir."""
        # Pasif ya da başka role geçmiş eski psikologlar da gelir ("Psikolog #19" yerine gerçek ad); filtrede "(pasif)" yazar.
        liste = self._api_liste_getir("/api/psikologlar", params={"pasifler_dahil": "true"})
        if liste is not None:
            try:
                self.psikolog_adlari = {k["personel_id"]: k["ad_soyad"] for k in liste}
                self.pasif_psikologlar = {k["personel_id"] for k in liste if k.get("aktif_mi") is False}
            except (KeyError, TypeError):
                self._yukleme_durumu("/api/psikologlar", "/api/psikologlar: Sunucudan beklenmeyen veri alındı.")
        secili = self.cmb_psikolog.currentData()
        self.cmb_psikolog.blockSignals(True)
        self.cmb_psikolog.clear()
        self.cmb_psikolog.addItem("Tüm psikologlar", None)
        for personel_id, ad in self.psikolog_adlari.items():
            self.cmb_psikolog.addItem(f"{ad} (pasif)" if personel_id in self.pasif_psikologlar else ad, personel_id)
        kendisi = self.cmb_psikolog.findData(self.mevcut_psikolog_id)
        if self.mevcut_psikolog_id is not None and kendisi >= 0:
            self.cmb_psikolog.setCurrentIndex(kendisi)
            self.cmb_psikolog.setEnabled(False)
        else:
            self.cmb_psikolog.setEnabled(True)
            self.cmb_psikolog.setCurrentIndex(max(self.cmb_psikolog.findData(secili), 0))
        self.cmb_psikolog.blockSignals(False)

    def _api_sozluk_getir(self, yol):
        """Sözlük döndüren hafif uç (danışan -> sayı). Yanıt sözlük değilse (eski sunucu: 404 ya da liste) None döner; hata ekranda gösterilmez."""
        try:
            cevap = oturum_kontrollu_istek("GET", f"{self.api_url}{yol}", headers={"Authorization": f"Bearer {self.token}"}, timeout=10)
            if oturum_hatasi_mi(cevap) or cevap.status_code != 200:
                return None
            veri = cevap.json()
            if isinstance(veri, dict) and all(isinstance(k, str) and isinstance(v, int) for k, v in veri.items()):
                return veri
        except Exception:
            pass
        return None

    def _randevulari_yukle(self):
        """Randevu sayıları hafif bir uçtan gelir; geçmiş, danışan seçilince yalnızca o danışan için istenir.
        (Eskiden tüm randevu geçmişi tek istekte çekiliyordu: yıllar içinde onlarca MB olup 5 sn'lik zaman aşımını aşıyor ve sunucuyu donduruyordu.)
        Sunucu eskiyse (özet ucu yoksa) önceki davranışa dönülür."""
        sayilar = self._api_sozluk_getir("/api/danisan-randevu-sayilari")
        if sayilar is not None:
            self._randevular_tek_tek = True
            self.randevu_sayilari = sayilar
            self.randevu_gruplari = {}
            self._yukleme_durumu("/api/randevular")
            return
        self._randevular_tek_tek = False
        liste = self._api_liste_getir("/api/randevular")
        if liste is not None:
            self.randevular = liste
        self.randevu_gruplari = randevulari_danisana_gore(self.randevular)
        self.randevu_sayilari = {k: len(v) for k, v in self.randevu_gruplari.items()}

    def _danisan_randevulari(self, kod):
        """Bir danışanın randevuları (önbellekte yoksa yalnızca o danışan için sunucudan istenir)."""
        if kod not in self.randevu_gruplari and self._randevular_tek_tek and kod is not None:
            liste = self._api_liste_getir("/api/randevular", params={"danisan_kod_id": kod})
            if liste is None:
                return []                      # yüklenemedi: ekranda hata satırı çıkar, önbelleğe yazılmaz (sonraki seçimde yeniden denenir)
            self.randevu_gruplari[kod] = liste
        return self.randevu_gruplari.get(kod, [])


    def _danisanlari_yukle(self):
        params = {}
        psikolog_id = self.cmb_psikolog.currentData()
        if psikolog_id is not None:
            params["psikolog_id"] = int(psikolog_id)

        if self.chk_pasif.isChecked():
            params["pasifler_dahil"] = "true"

        liste = self._api_liste_getir(
            "/api/danisan-kodlari", params=params
        )

        if liste is not None:
            self.danisanlar = liste
            self._son_danisan_filtre_id = psikolog_id
        elif psikolog_id != self._son_danisan_filtre_id:
            # Farklı psikoloğa geçildiğinde eski psikoloğun
            # danışanlarını yeni seçimin altında gösterme.
            self.danisanlar = []

        self.tabloyu_guncelle()


    def verileri_cek(self, *_):
        self.oda_adlari = self._sozluk_cek("/api/odalar", "oda_id", "oda_adi", self.oda_adlari)
        self._psikologlari_yukle()
        self._randevulari_yukle()
        self._danisanlari_yukle()

    def _psikolog_degisti(self, *_):
        self._danisanlari_yukle()

    # ------------------------------------------------------------------ liste
    @staticmethod
    def _hucre(metin):
        oge = QTableWidgetItem(metin)
        oge.setTextAlignment(Qt.AlignCenter)
        return oge

    def _psikolog_adi(self, psikolog_id):
        return self.psikolog_adlari.get(psikolog_id, f"Psikolog #{psikolog_id}" if psikolog_id is not None else "-")

    def secili_danisan(self):
        secili = self.tablo.selectionModel().selectedRows()
        if not secili:
            return None
        oge = self.tablo.item(secili[0].row(), 0)
        return oge.data(Qt.UserRole) if oge is not None else None

    def tabloyu_guncelle(self, *_):
        onceki = (self.secili_danisan() or {}).get("danisan_kod_id")
        liste = danisanlari_filtrele(self.danisanlar, self.psikolog_adlari, self.arama.text(), self.randevu_sayilari)

        self.gorunen_danisanlar = list(liste)   # Excel'e aktarılan, ekranda görünen danışanlar
        self.tablo.blockSignals(True)
        self.tablo.setRowCount(0)
        self.tablo.setRowCount(len(liste))
        for satir, danisan in enumerate(liste):
            kod = danisan.get("danisan_kod_id")
            randevu_sayisi = self.randevu_sayilari.get(kod, 0)
            metinler = danisan_satir_metinleri(danisan, self._psikolog_adi(danisan.get("olusturan_psikolog_id")), randevu_sayisi)
            kod_hucresi = self._hucre(metinler[0])
            kod_hucresi.setData(Qt.UserRole, danisan)
            hucreler = (kod_hucresi, *(self._hucre(m) for m in metinler[1:]))
            for sutun, oge in enumerate(hucreler):
                if not danisan.get("aktif_mi", True):
                    oge.setForeground(QColor("#94A3B8"))     # pasif danışanlar sönük görünür
                self.tablo.setItem(satir, sutun, oge)
            self.tablo.setRowHeight(satir, 38)
            if kod == onceki:
                self.tablo.selectRow(satir)
        self.tablo.blockSignals(False)

        self.lbl_sayac.setText(f"{len(liste)} danışan")
        self._secim_degisti()

    def _secim_degisti(self):
        self._detay_goster(self.secili_danisan())

    def excele_aktar(self):
        """Ekranda görünen danışanları (yalnızca kod; ad/soyad yoktur) Excel'e aktarır."""
        liste = getattr(self, "gorunen_danisanlar", [])
        satirlar = []
        for danisan in liste:
            sayi = self.randevu_sayilari.get(danisan.get("danisan_kod_id"), 0)
            metin = danisan_satir_metinleri(danisan, self._psikolog_adi(danisan.get("olusturan_psikolog_id")), sayi)
            satirlar.append([*metin[:4], sayi, metin[5]])
        filtre = [
            ("Psikolog", self.cmb_psikolog.currentText()),
            ("Pasifler", "Dahil" if self.chk_pasif.isChecked() else "Hariç"),
            ("Arama", self.arama.text().strip() or "Yok"),
        ]
        listeyi_excele_aktar(
            self, "Danışan Listesi", "danisan_listesi",
            [("Danışan Kodu", None), ("Psikolog", None), ("Yaş Grubu", None), ("Ücret", None),
             ("Randevu", "0"), ("Durum", None)],
            satirlar, filtre, sayfa_adi="Danışanlar",
            aciklama="Danışanlar sayfasında ekranda görünen danışan kodları. Kişisel bilgi (ad, telefon) içermez.",
            kayit={"api_url": self.api_url, "token": self.token, "liste": "DANISAN"},
        )

    # ------------------------------------------------------------------ işlemler
    @staticmethod
    def _hata_metni(cevap):
        try:
            detay = cevap.json().get("detail")
        except Exception:
            detay = None
        if isinstance(detay, str) and cevap.status_code in (403, 404, 409):
            return detay
        return api_hata_mesaji(cevap)

    def bilgileri_duzenle(self):
        """Seçili danışanın yaş grubunu düzenler (eski danışanlar buradan tamamlanır)."""
        danisan = self.secili_danisan()
        if danisan is None:
            return
        simdi = datetime.now()
        planli_oyun = sum(
            1 for r in self._danisan_randevulari(danisan.get("danisan_kod_id"))
            if r.get("durum") == "PLANLANDI" and r.get("terapi_turu") == "OYUN_TERAPISI"
            and (randevu_zamani(r.get("baslangic_zamani")) or simdi) > simdi
        )
        pencere = DanisanBilgiDialog(self.api_url, self.token, danisan, self, planli_oyun_randevu_sayisi=planli_oyun)
        if pencere.exec() == QDialog.Accepted:
            self.verileri_cek()

    def durum_degistir(self):
        """Seçili danışanı pasife alır / yeniden aktif eder (silme yoktur; randevu geçmişi korunur)."""
        danisan = self.secili_danisan()
        if danisan is None:
            return
        kod = danisan.get("danisan_kod_id")
        aktif_olacak = not danisan.get("aktif_mi", True)
        if aktif_olacak:
            soru = f"{kod} yeniden aktif edilsin mi?"
        else:
            soru = f"{kod} pasife alınsın mı?\n\nPasif danışana yeni randevu verilemez. Geçmiş randevuları korunur."
        if QMessageBox.question(self, "Onay", soru, QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            cevap = oturum_kontrollu_istek(
                "PATCH",
                f"{self.api_url}/api/danisan-kodlari/{kod}/durum",
                params={"aktif_mi": "true" if aktif_olacak else "false"},
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=5,
            )
            if oturum_hatasi_mi(cevap):
                return
            if cevap.status_code == 200:
                self.verileri_cek()
                return
            QMessageBox.warning(self, "İşlem Yapılamadı", self._hata_metni(cevap))
        except Exception as hata:
            QMessageBox.warning(self, "Bağlantı Hatası", api_hata_mesaji(hata=hata))

    # ------------------------------------------------------------------ ayrıntı
    def _detay_goster(self, danisan):
        secili_var = danisan is not None
        self.lbl_secim_yok.setVisible(not secili_var)
        self.detay_icerik.setVisible(secili_var)
        if not secili_var:
            return

        kod = danisan.get("danisan_kod_id")
        psikolog = self._psikolog_adi(danisan.get("olusturan_psikolog_id"))
        self.lbl_kod.setText(str(kod))
        self.lbl_alt.setText(f"Oluşturan psikolog: {psikolog}")
        self.btn_durum.setText("Pasife Al" if danisan.get("aktif_mi", True) else "Aktife Al")

        self.bilgi_alanlari["kod"].setText(str(kod))
        self.bilgi_alanlari["ucret"].setText("Ücretli" if danisan.get("ucretli_mi") else "Ücretsiz")
        self.bilgi_alanlari["istisna"].setText(istisna_etiketi(danisan.get("istisna_turu")))
        self.bilgi_alanlari["yas"].setText(yas_etiketi(danisan.get("yas_grubu")))
        self.bilgi_alanlari["durum"].setText("Aktif" if danisan.get("aktif_mi", True) else "Pasif")
        self.bilgi_alanlari["psikolog"].setText(psikolog)
        self.bilgi_alanlari["tarih"].setText(tarih_metni(danisan.get("olusturulma_tarihi")))

        randevular = self._danisan_randevulari(kod)
        ozet = danisan_ozeti(randevular, datetime.now())
        for durum, sayi in self.ozet_sayilari.items():
            sayi.setText(str(ozet["sayilar"][durum]))
        self.ozet_alanlari["toplam"].setText(str(ozet["toplam"]))
        for anahtar in ("ilk", "son", "siradaki"):
            zaman = ozet[anahtar]
            self.ozet_alanlari[anahtar].setText(zaman.strftime("%d.%m.%Y %H:%M") if zaman else "-")

        self._gecmisi_doldur(randevular)

    def _gecmisi_doldur(self, randevular):
        # Qt eski hücre bileşenlerini hemen silmez; gizlemezsek eski rozetlerin hayaleti kalır.
        for satir in range(self.gecmis_tablosu.rowCount()):
            eski = self.gecmis_tablosu.cellWidget(satir, 3)
            if eski is not None:
                eski.hide()
        self.gecmis_tablosu.setRowCount(0)
        sirali = sorted(randevular, key=lambda r: randevu_zamani(r.get("baslangic_zamani")) or datetime.min, reverse=True)
        self.gecmis_tablosu.setRowCount(len(sirali))
        for satir, r in enumerate(sirali):
            tarih, saat = tarih_saat_metinleri(r.get("baslangic_zamani"), r.get("bitis_zamani"))
            oda = self.oda_adlari.get(r.get("oda_id"), f"Oda #{r.get('oda_id')}")
            durum_hucresi = self._hucre("")
            durum_hucresi.setToolTip(DURUM_ETIKETLERI.get(r.get("durum"), str(r.get("durum") or "")))
            oda_hucresi = self._hucre(oda)
            oda_hucresi.setToolTip(oda)                       # dar panelde oda adı kısalırsa tamamı üzerine gelince görünür
            for sutun, oge in enumerate((self._hucre(tarih), self._hucre(saat), oda_hucresi, durum_hucresi)):
                self.gecmis_tablosu.setItem(satir, sutun, oge)
            kap, _ = RandevuAnaEkrani._durum_rozeti(r.get("durum"))
            kap.layout().setContentsMargins(6, 0, 6, 0)        # tablo stilinin hücre iç boşluğundan sonra rozete dikeyde de yer kalsın (alt kenarı kesiliyordu)
            self.gecmis_tablosu.setCellWidget(satir, 3, kap)
            self.gecmis_tablosu.setRowHeight(satir, 36)
        self._durum_sutununu_sigdir()

    def _durum_sutununu_sigdir(self):
        """Durum sütunu en geniş rozete göre ayarlanır. Hücre bileşenini ölçmeyen otomatik boyut, "Tamamlandı" gibi uzun durumları
        iki yandan kırpıyordu; kalan yeri oda adı alır."""
        tablo = self.gecmis_tablosu
        genislik = 0
        for satir in range(tablo.rowCount()):
            kap = tablo.cellWidget(satir, 3)
            if kap is not None:
                genislik = max(genislik, kap.layout().sizeHint().width())
        baslik = tablo.horizontalHeader()
        baslik.setSectionResizeMode(3, QHeaderView.Fixed)
        tablo.setColumnWidth(3, genislik + 40)
        tablo.doItemsLayout()                                   # hücre bileşenleri yeni sütun genişliğine hemen uyar
        # Tablo stili hücreye iç boşluk koyar (sütun, hücre bileşeninden geniştir): farkı ölçüp sütunu tam gereken genişliğe indiriyoruz.
        ilk = next((tablo.cellWidget(s, 3) for s in range(tablo.rowCount()) if tablo.cellWidget(s, 3) is not None), None)
        if ilk is not None:
            ic_bosluk = max(0, tablo.columnWidth(3) - ilk.width())
            tablo.setColumnWidth(3, max(genislik + ic_bosluk, baslik.sectionSizeHint(3)))
            tablo.doItemsLayout()
