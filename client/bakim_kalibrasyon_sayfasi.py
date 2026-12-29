"""Bakım ve Kalibrasyon: eski üç sayfa (Bakım Planları, Bakım Kayıtları, Kalibrasyon) tek sayfada, üç sekmede.

- Yapılacaklar: bakım/kalibrasyon planları; en acil iş en üstte, yapılan iş satırdaki ✔ ile kaydedilir (plan kendiliğinden ilerler).
- Bakım Geçmişi / Kalibrasyon Geçmişi: yapılmış işler. "Sonraki tarih" yalnızca cihazın EN SON kaydında izlenir; eski kayıtlar "Yenisi yapıldı" görünür.

Sekmeler izne göre eklenir: bakım kaydı görme izni olmayan "Bakım Geçmişi"ni, kalibrasyon izni olmayan "Kalibrasyon Geçmişi"ni görmez.
Eski sayfa adları (bildirim, ana panel kartı, Cihaz Uygunluğu kısayolu) kendi sekmesini açar: bkz. SEKME_TAKMA_ADLARI.
"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

from client.tablo_tasarimi import hap, hatirlatma_metni

SAYFA_ADI = "Bakım ve Kalibrasyon"
SEKME_YAPILACAKLAR = "Yapılacaklar"
SEKME_BAKIM = "Bakım Geçmişi"
SEKME_KALIBRASYON = "Kalibrasyon Geçmişi"
SEKME_SIRASI = (SEKME_YAPILACAKLAR, SEKME_BAKIM, SEKME_KALIBRASYON)

# Eski sayfa adı ya da sekme adı -> sekme. Bildirimler ve kısayollar bu adlarla gelir; hepsi bu sayfanın ilgili sekmesini açar.
SEKME_TAKMA_ADLARI = {
    "Bakım Planları": SEKME_YAPILACAKLAR, SEKME_YAPILACAKLAR: SEKME_YAPILACAKLAR,
    "Bakım Kayıtları": SEKME_BAKIM, SEKME_BAKIM: SEKME_BAKIM,
    "Kalibrasyon": SEKME_KALIBRASYON, SEKME_KALIBRASYON: SEKME_KALIBRASYON,
}
# Sekmeyi görmek için gereken izin (sayfanın kendisi bu üç izinden herhangi biriyle açılır).
SEKME_IZINLERI = {
    SEKME_YAPILACAKLAR: "Bakım/kalibrasyon planlarını görüntüleme",
    SEKME_BAKIM: "Bakım kayıtlarını görüntüleme",
    SEKME_KALIBRASYON: "Kalibrasyon kayıtlarını görüntüleme",
}
# Sekmeye göre üstte görünen ekleme düğmesi (diğer sekmelerin düğmeleri gizlenir, böylece üstte tek "＋" kalır).
SEKME_DUGMESI = {
    SEKME_YAPILACAKLAR: "＋  Yeni Plan",
    SEKME_BAKIM: "＋  Bakım Kaydı",
    SEKME_KALIBRASYON: "＋  Kalibrasyon Kaydı",
}
# Sekmedeki ekranın listeyi yeniden yükleyen metodu.
YENILEME_METODLARI = {SEKME_YAPILACAKLAR: "verileri_yukle", SEKME_BAKIM: "verileri_yukle", SEKME_KALIBRASYON: "yukle"}

SEKME_STILI = """
    QTabWidget::pane { border: none; background: transparent; top: -1px; }
    QTabBar::tab {
        background: #E3ECFA; color: #617493; padding: 10px 22px; margin-right: 6px;
        font-weight: bold; font-size: 13px; border-top-left-radius: 10px; border-top-right-radius: 10px;
    }
    QTabBar::tab:selected { background: white; color: #16294B; border-bottom: 3px solid #285CE6; }
    QTabBar::tab:hover { color: #285CE6; }
"""


def sekme_adi(ad):
    """Eski sayfa adı / sekme adı -> sekme adı; tanınmayan ad için None."""
    return SEKME_TAKMA_ADLARI.get(ad)


def cihaz_basina_son_kayitlar(kayitlar, kimlik_anahtari, sira_anahtari):
    """Her cihazın EN SON kaydının kimlikleri. `sira_anahtari(kayit)` büyük olan daha yenidir; eşitlikte büyük kimlik kazanır.

    Ana paneldeki bildirimler de her cihaz için yalnızca son kaydın tarihine bakar; liste ekranı aynı kuralı kullanır, böylece eski bir kaydın
    "gecikti" rozeti yeni bakım yapılmış cihazı gecikmiş göstermez."""
    en_yeni = {}
    for kayit in kayitlar:
        cihaz = kayit.get("cihaz_adi", "")
        anahtar = (sira_anahtari(kayit), kayit.get(kimlik_anahtari) or 0)
        if cihaz not in en_yeni or anahtar > en_yeni[cihaz][0]:
            en_yeni[cihaz] = (anahtar, kayit.get(kimlik_anahtari))
    return {kimlik for _, kimlik in en_yeni.values()}


YENISI_YAPILDI = "Yenisi yapıldı"


def yenisi_yapildi_hapi(tur):
    """Cihazın daha yeni bir kaydı olduğu için tarihi artık izlenmeyen eski kaydın gri rozeti. `tur`: "bakım" / "kalibrasyon"."""
    return hap(YENISI_YAPILDI, "#6B7280", "#F3F4F6",
               ipucu=f"Bu cihaza daha sonra yeni {tur} kaydı girildi. Takip en son kayıttan yapılır.")


def hatirlatma_ipucu_ekle(rozet, uyari_gun):
    """Tarih rozetine hatırlatma süresini ipucu olarak ekler (eski "BİLDİRİM" sütununun yerine)."""
    metin = hatirlatma_metni(uyari_gun)
    if metin == "-":
        return
    ipucu = f"Hatırlatma: {metin.lower()}"
    rozet.setToolTip(ipucu)
    for etiket in rozet.findChildren(QLabel):
        etiket.setToolTip(ipucu)


class BakimKalibrasyonSayfasi(QWidget):
    """Sekmeli kap: ekranlar dışarıda kurulur (yetkiler ana pencerede bilinir), burada sekmelere yerleştirilir."""

    sekme_degisti = Signal(str)

    def __init__(self, ekranlar, parent=None):
        """`ekranlar`: {sekme adı: ekran}. Yalnızca verilen sekmeler (izinli olanlar) eklenir, sıra SEKME_SIRASI'dır."""
        super().__init__(parent)
        self.ekranlar = {ad: ekranlar[ad] for ad in SEKME_SIRASI if ekranlar.get(ad) is not None}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.sekmeler = QTabWidget()
        self.sekmeler.setDocumentMode(True)
        self.sekmeler.setStyleSheet(SEKME_STILI)
        for ad, ekran in self.ekranlar.items():
            self.sekmeler.addTab(ekran, ad)
        self.sekmeler.tabBar().setVisible(len(self.ekranlar) > 1)          # tek sekme kalırsa sekme çubuğu gereksiz
        self.sekmeler.tabBar().setDrawBase(False)                          # sekmelerin altında boydan boya ince gri çizgi çizilmez
        self.sekmeler.currentChanged.connect(self._sekme_degisti)
        lay.addWidget(self.sekmeler, 1)

    def gecerli_sekme(self):
        indeks = self.sekmeler.currentIndex()
        return self.sekmeler.tabText(indeks) if indeks >= 0 else None

    def sekmeyi_ac(self, ad):
        """Sekmeyi (ya da eski sayfa adına karşılık gelen sekmeyi) öne getirir. Sekme yoksa (izin yok) False."""
        hedef = sekme_adi(ad) or ad
        ekran = self.ekranlar.get(hedef)
        if ekran is None:
            return False
        if self.sekmeler.currentWidget() is ekran:
            self.yenile()                         # zaten açık: güncel veriyle yeniden yüklensin
        else:
            self.sekmeler.setCurrentWidget(ekran)  # _sekme_degisti yeniler
        return True

    def yenile(self):
        """Açık sekmenin listesini yeniden yükler (sayfa açılışı, F5, Yenile)."""
        ad = self.gecerli_sekme()
        ekran = self.ekranlar.get(ad)
        yontem = getattr(ekran, YENILEME_METODLARI.get(ad, ""), None) if ekran is not None else None
        if yontem is not None:
            yontem()

    def _sekme_degisti(self, _indeks):
        # Bir sekmede yapılan kayıt ötekini etkiler (bakım kaydı planı ilerletir): sekmeye geçince liste güncel veriyle yüklenir.
        self.yenile()
        self.sekme_degisti.emit(self.gecerli_sekme() or "")
