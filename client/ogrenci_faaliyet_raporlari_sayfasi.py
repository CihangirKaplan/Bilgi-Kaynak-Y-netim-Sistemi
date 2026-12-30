"""Öğrenci & Faaliyet Raporları: Öğrenci, Faaliyet, Puan ve Danışma Masası raporları tek sayfada, dört sekmede.

Her sekme eski bir rapor sayfasıdır ve ekranı aynen korunur (süzgeç, özet kartlar, tablo, Excel/PDF). Sekmeler izne göre eklenir:
Öğrenci, Faaliyet ve Puan raporları "Öğrenci ve faaliyet raporlarını görüntüleme" iznine, Danışma Masası "Danışma masası raporlarını görüntüleme"
iznine bağlıdır; yalnızca bir sekmeye izni olan kullanıcı sekme çubuğu görmez. Eski sayfa adları kendi sekmesini açar: bkz. SEKME_TAKMA_ADLARI.
"""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import QTabWidget, QVBoxLayout, QWidget

from client.bakim_kalibrasyon_sayfasi import SEKME_STILI

SAYFA_ADI = "Öğrenci & Faaliyet Raporları"
SEKME_OGRENCI = "Öğrenci"
SEKME_FAALIYET = "Faaliyet"
SEKME_PUAN = "Puan"
SEKME_DANISMA = "Danışma Masası"
SEKME_SIRASI = (SEKME_OGRENCI, SEKME_FAALIYET, SEKME_PUAN, SEKME_DANISMA)

IZIN_OGRENCI_FAALIYET = "Öğrenci ve faaliyet raporlarını görüntüleme"
IZIN_DANISMA = "Danışma masası raporlarını görüntüleme"
SEKME_IZINLERI = {
    SEKME_OGRENCI: IZIN_OGRENCI_FAALIYET, SEKME_FAALIYET: IZIN_OGRENCI_FAALIYET,
    SEKME_PUAN: IZIN_OGRENCI_FAALIYET, SEKME_DANISMA: IZIN_DANISMA,
}
# Sayfayı açan izinlerden herhangi biri yeter (sayfa, görebildiği sekmelerle açılır).
SAYFA_IZINLERI = (IZIN_OGRENCI_FAALIYET, IZIN_DANISMA)

# Eski sayfa adı ya da sekme adı -> sekme.
SEKME_TAKMA_ADLARI = {
    "Öğrenci Raporu": SEKME_OGRENCI, SEKME_OGRENCI: SEKME_OGRENCI,
    "Faaliyet Raporu": SEKME_FAALIYET, SEKME_FAALIYET: SEKME_FAALIYET,
    "Puan Raporu": SEKME_PUAN, SEKME_PUAN: SEKME_PUAN,
    "Danışma Masası Raporları": SEKME_DANISMA, SEKME_DANISMA: SEKME_DANISMA,
}


def sekme_adi(ad):
    """Eski sayfa adı / sekme adı -> sekme adı; tanınmayan ad için None."""
    return SEKME_TAKMA_ADLARI.get(ad)


class OgrenciFaaliyetRaporlariSayfasi(QWidget):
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
        self.sekmeler.tabBar().setDrawBase(False)                          # sekmelerin üstünde/altında boydan boya ince gri çizgi çizilmez
        self.sekmeler.tabBar().setVisible(len(self.ekranlar) > 1)          # tek sekme kalırsa sekme çubuğu gereksiz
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
            self.yenile()
        else:
            self.sekmeler.setCurrentWidget(ekran)         # _sekme_degisti yeniler
        return True

    def yenile(self):
        """Açık sekmenin raporunu yeniden yükler (sayfa açılışı, F5, Yenile)."""
        ekran = self.ekranlar.get(self.gecerli_sekme())
        yontem = getattr(ekran, "yenile", None) if ekran is not None else None
        if yontem is not None:
            yontem()

    def _sekme_degisti(self, _indeks):
        self.yenile()                                      # sekmeye geçince rapor güncel veriyle yüklenir
        self.sekme_degisti.emit(self.gecerli_sekme() or "")
