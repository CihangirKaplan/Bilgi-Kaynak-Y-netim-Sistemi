import functools
import os

import requests
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFontMetrics, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
                               QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout, QWidget)

import client.izin_bagimliliklari as izin_bagimliliklari
from client.onay_kutusu import onay_sor
from client.api_yoneticisi import hata_detayi_metni, oturum_hatasi_mi, oturum_kontrollu_istek
from client.rol_izin_diyaloglari import BAGLANTI_HATASI_METNI, izinleri_ekle


def rol_etiketi(rol):
    """Veritabanındaki görünen adı kullanır, yoksa teknik adı okunur hale getirir."""
    ad = rol.get("gorunen_ad") or rol["rol_adi"].replace("_", " ").title()
    return ad.replace(" ", "\n", 1)  # başlıkta iki satıra böl


# Birbirine bağlı izinler (aynı grup): aynı renkli nokta + çok açık aynı renk zemin. (nokta rengi, zemin rengi)
GRUP_RENKLERI = [
    ("#2563EB", "#EEF4FF"), ("#16A34A", "#EEF9F1"), ("#D97706", "#FFF6E9"),
    ("#7C3AED", "#F5F0FE"), ("#DB2777", "#FDF1F6"), ("#0891B2", "#EAF7FA"),
]                                              # zeminler birbirine yakın yumuşaklıkta: hiçbir grup diğerlerinden baskın durmaz
SATIR_RENKLERI = ("#FFFFFF", "#F6F7F9")        # bağımsız izinler: nötr beyaz / çok açık gri (hiçbir grup rengine benzemez)
BOS_HUCRE_RENGI = "#B8C4D3"                    # "—" işareti: renkli zeminde de okunur


def grup_noktasi(renk):
    """Satırın başındaki, grubun rengini taşıyan yuvarlak."""
    harita = QPixmap(16, 16)
    harita.fill(Qt.GlobalColor.transparent)
    cizici = QPainter(harita)
    cizici.setRenderHint(QPainter.RenderHint.Antialiasing)
    cizici.setBrush(QColor(renk))
    cizici.setPen(Qt.PenStyle.NoPen)
    cizici.drawEllipse(2, 2, 12, 12)
    cizici.end()
    return QIcon(harita)


def izin_etiketi(izin):
    return izin.get("gorunen_ad") or izin["izin_adi"].replace("_", " ").title()


# Tek bir stil bloğu: setStyleSheet her çağrıldığında öncekini tamamen siler.
STIL = """
QTableWidget {
    background-color: white;
    alternate-background-color: #F3F7FF;
    color: #0A1F5C;
    border: 1px solid #D0D7E5;
    border-radius: 8px;
    gridline-color: #E2E8F0;
    outline: none;
    selection-background-color: #2563EB;
    selection-color: white;
}
QTableWidget::item { padding: 4px; }
QHeaderView::section {
    background-color: #0A1F5C;
    color: white;
    font-weight: 800;
    padding: 8px;
    border: none;
    border-right: 1px solid #1D4ED8;
    border-bottom: 1px solid #1D4ED8;
}
"""


class RolIzinSayfasi(QWidget):
    """Rol-izin matrisi (SALT OKUNUR).

    İzinleri değiştirmek için 'İzin Düzenle' penceresi kullanılır.
    Satıra tıklanırsa o izin, pencere açıldığında hazır seçili gelir.
    """

    def __init__(self, ebeveyn=None, token="", api_url=None):
        super().__init__(ebeveyn)
        self.token = token
        self.api_url = (api_url or os.getenv("TKYS_API_URL", "http://127.0.0.1:8000")).rstrip("/")
        self.matris_verisi = None
        self.roller = []          # main_window.rol_duzenle_diyalog_ac bunları kullanır
        self.rol_izin_map = {}
        self._ilk_yukleme_yapildi = False

        self.ana_layout = QVBoxLayout(self)
        self.ana_layout.setContentsMargins(0, 0, 0, 0)

        # Tek başına sekme açmayan izinler "ⓘ" ile işaretlenir; ayrıntı satırın üzerine gelince ve İzin Düzenle'de görünür.
        self.lbl_aciklama = QLabel(
            "Yanında mavi \"i\" düğmesi olan izinler, başka izinlerle birlikte verilmelidir "
            "(tek başına yeni bir sekme açmayabilir ya da bir sayfanın görünmesi için başka izinler de gerekir). "
            "Açıklamayı görmek için düğmeye tıklayın."
        )
        self.lbl_aciklama.setStyleSheet("color: #7A5200; font-size: 12px; padding: 2px 4px 8px 4px;")
        self.lbl_aciklama.setWordWrap(True)
        self.lbl_aciklama.hide()
        self.ana_layout.addWidget(self.lbl_aciklama)

        # Eksik bağlı izni olan roller (ör. "Randevu oluştur" var ama "Oda kullanım durumunu görüntüleme" yok): uyarı ve tek tuşla tamamlama.
        self.eksik_paneli = QWidget()
        eksik_duzen = QHBoxLayout(self.eksik_paneli)
        eksik_duzen.setContentsMargins(4, 0, 4, 8)
        self.lbl_eksik = QLabel()
        self.lbl_eksik.setObjectName("eksikIzinUyarisi")
        self.lbl_eksik.setWordWrap(True)
        self.lbl_eksik.setStyleSheet("color: #8A1C1C; font-size: 12px; font-weight: 600;")
        self.btn_eksik_tamamla = QPushButton("Eksik izinleri tamamla…")
        self.btn_eksik_tamamla.setObjectName("eksikIzinTamamla")
        self.btn_eksik_tamamla.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_eksik_tamamla.clicked.connect(self.eksikleri_tamamla)
        eksik_duzen.addWidget(self.lbl_eksik, 1)
        eksik_duzen.addWidget(self.btn_eksik_tamamla, 0)
        self.eksik_paneli.hide()
        self.ana_layout.addWidget(self.eksik_paneli)
        self.eksik_planlar = {}   # {izin kodu: {rol_id}} tamamlanacaklar

        self.tablo = QTableWidget()
        self.ana_layout.addWidget(self.tablo)

        self.tablo.setStyleSheet(STIL)
        self.tablo.verticalHeader().setVisible(False)
        self.tablo.verticalHeader().setDefaultSectionSize(40)
        self.tablo.horizontalHeader().setMinimumHeight(56)
        self.tablo.horizontalHeader().setMinimumSectionSize(110)
        self.tablo.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tablo.setAlternatingRowColors(False)             # satır renkleri elle verilir: bağlı izinler grup rengiyle, diğerleri değişmeli
        self.tablo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tablo.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tablo.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tablo.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

    def showEvent(self, event):
        """Veri, sayfa ilk kez görüntülendiğinde çekilir (giriş sırasında değil)."""
        super().showEvent(event)
        if not self._ilk_yukleme_yapildi:
            self._ilk_yukleme_yapildi = True
            self.verileri_yukle()

    def verileri_yukle(self):
        try:
            yanit = oturum_kontrollu_istek(
                "GET",
                f"{self.api_url}/api/rol-izin-matrisi",
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=5,
            )
        except requests.exceptions.RequestException:
            QMessageBox.critical(self, "Bağlantı Hatası", BAGLANTI_HATASI_METNI)
            return

        if oturum_hatasi_mi(yanit):              # oturum sona erdi: ana pencere giriş ekranına döner
            return

        if yanit.status_code != 200:
            QMessageBox.warning(
                self, "Rol ve İzinler Alınamadı", hata_detayi_metni(yanit, "Rol ve izin listesi alınamadı.")
            )
            return

        self.matris_tablosunu_doldur(yanit.json())

    def matris_tablosunu_doldur(self, matris_verisi):
        self.matris_verisi = matris_verisi
        roller = matris_verisi["roller"]
        izinler = matris_verisi["izinler"]
        rol_izin_map = matris_verisi["rol_izin_map"]  # {"rol_id": [izin_id, ...]}
        self.roller = roller
        self.rol_izin_map = rol_izin_map

        self.tablo.clear()
        self.tablo.setRowCount(len(izinler))
        self.tablo.setColumnCount(len(roller) + 1)
        self.tablo.setHorizontalHeaderLabels(
            ["İzin Adı / Roller"] + [rol_etiketi(rol) for rol in roller]
        )

        self._eksik_rolleri_denetle(matris_verisi)

        notlar = izin_bagimliliklari.izin_notlari(matris_verisi)

        # Bağlı izinler yan yana ve aynı renkte: hangi iznin hangisiyle birlikte verileceği bir bakışta görünür.
        izin_adi_haritasi = {izin["izin_adi"]: izin for izin in izinler if izin.get("izin_adi")}
        siralama = izin_bagimliliklari.izin_gruplarini_getir(list(izin_adi_haritasi))
        grup_no = dict(siralama)
        izinler = [izin_adi_haritasi[kod] for kod, _ in siralama] + [i for i in izinler if not i.get("izin_adi")]
        gruplar = {}
        for kod, no in siralama:
            if no is not None:
                gruplar.setdefault(no, []).append(izin_etiketi(izin_adi_haritasi[kod]))
        self.tablo.setRowCount(len(izinler))

        aciklama = (
            "Yanında mavi \"i\" düğmesi olan izinler, başka izinlerle birlikte verilmelidir "
            "(tek başına yeni bir sekme açmayabilir ya da bir sayfanın görünmesi için başka izinler de gerekir). "
            "Açıklamayı görmek için düğmeye tıklayın."
        )
        if gruplar:
            aciklama += " Aynı renkli noktaya ve zemine sahip izinler birbirine bağlıdır; yan yana listelenir."
        self.lbl_aciklama.setText(aciklama)
        self.lbl_aciklama.setVisible(bool(gruplar) or any(izin["izin_adi"] in notlar for izin in izinler))

        bagimsiz_sayac = 0
        for satir, izin in enumerate(izinler):
            izin_id = izin["izin_id"]
            no = grup_no.get(izin.get("izin_adi"))
            if no is not None:
                nokta_rengi, zemin_rengi = GRUP_RENKLERI[no % len(GRUP_RENKLERI)]
            else:
                nokta_rengi, zemin_rengi = None, SATIR_RENKLERI[bagimsiz_sayac % 2]
                bagimsiz_sayac += 1
            zemin = QBrush(QColor(zemin_rengi))

            izin_notu = notlar.get(izin["izin_adi"])
            izin_item = QTableWidgetItem(izin_etiketi(izin))
            izin_item.setData(Qt.ItemDataRole.UserRole, izin_id)
            izin_item.setToolTip(
                izin["izin_adi"]
                + (f"\n\nBirlikte çalışan izinler (aynı renk): {', '.join(gruplar[no])}" if no is not None else "")
                + (f"\n\n{izin_notu}" if izin_notu else "")
            )  # teknik ad + grup + not
            if nokta_rengi:
                izin_item.setIcon(grup_noktasi(nokta_rengi))
            izin_item.setBackground(zemin)
            yazi = izin_item.font()
            yazi.setBold(True)
            izin_item.setFont(yazi)
            if izin_notu:
                # Metnin sağında "i" düğmesine yer aç; sütun genişliği bu ölçüye göre ayarlanır.
                izin_item.setSizeHint(QSize(QFontMetrics(yazi).horizontalAdvance(izin_item.text()) + 56 + (22 if nokta_rengi else 0), 40))
            self.tablo.setItem(satir, 0, izin_item)
            if izin_notu:
                self.tablo.setCellWidget(satir, 0, self._bilgi_dugmesi(izin, izin_notu))   # kap saydam kalır: altındaki ad yazısı ve satır zemini görünür

            for sutun, rol in enumerate(roller, start=1):
                verilmis = izin_id in rol_izin_map.get(str(rol["rol_id"]), [])
                kisit = izin_bagimliliklari.izin_kisiti(izin.get("izin_adi"))
                gecersiz = bool(kisit) and not izin_bagimliliklari.rol_icin_gecerli_mi(izin.get("izin_adi"), rol.get("rol_adi"))

                hucre = QTableWidgetItem("⚠" if gecersiz and verilmis else "✔" if verilmis else "—")
                hucre.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                hucre.setForeground(QColor("#B45309" if gecersiz and verilmis else "#1D4ED8" if verilmis else BOS_HUCRE_RENGI))
                hucre.setBackground(zemin)
                if verilmis:
                    yazi = hucre.font()
                    yazi.setBold(True)
                    hucre.setFont(yazi)
                durum = "izin verilmiş" if verilmis else "izin verilmemiş"
                if gecersiz:
                    durum = (f"GEÇERSİZ atama: bu izin yalnızca {kisit[1]} rolünde çalışır. İzin Düzenle'de açıp Kaydet'e basınca kaldırılır."
                             if verilmis else f"bu izin yalnızca {kisit[1]} rolü için geçerli")
                hucre.setToolTip(f"{rol.get('gorunen_ad') or rol['rol_adi']}: {durum}")
                self.tablo.setItem(satir, sutun, hucre)

        baslik = self.tablo.horizontalHeader()
        baslik.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        for i in range(1, len(roller) + 1):
            baslik.setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch)

    def _eksik_rolleri_denetle(self, matris_verisi):
        """Sahip olduğu izinlerin işe yaraması için başka izni eksik olan rolleri bulur (ADMIN hariç; ADMIN her zaman tam yetkilidir)."""
        tablo = izin_bagimliliklari.tamamlama_tablosunu_getir()
        etiketler = izin_bagimliliklari.etiketler_matristen(matris_verisi)
        id_kod = {i["izin_id"]: i["izin_adi"] for i in matris_verisi["izinler"]}
        self.eksik_planlar = {}
        satirlar = []
        for rol in matris_verisi["roller"]:
            if str(rol.get("rol_adi", "")).strip().upper() == "ADMIN":
                continue
            sahip = {id_kod[i] for i in matris_verisi["rol_izin_map"].get(str(rol["rol_id"]), []) if i in id_kod}
            eksik = izin_bagimliliklari.rol_eksikleri(sahip, tablo, set(etiketler))
            if not eksik:
                continue
            for kod in eksik:
                self.eksik_planlar.setdefault(kod, set()).add(rol["rol_id"])
            satirlar.append(f"{rol.get('gorunen_ad') or rol['rol_adi']} ({', '.join(etiketler.get(k, k) for k in sorted(eksik))})")
        # Yalnızca belirli role anlamlı izin başka bir rolde işaretliyse (ör. 'deneme' rolünde Danışma Oturumu Yönet): hiçbir işe yaramaz.
        gecersiz = izin_bagimliliklari.gecersiz_atamalar(matris_verisi)
        rol_adlari = {r["rol_id"]: r.get("gorunen_ad") or r["rol_adi"] for r in matris_verisi["roller"]}
        gecersiz_satirlar = [
            f"{rol_adlari[rol_id]} → {', '.join(etiketler.get(k, k) for k in kodlar)}"
            for rol_id, kodlar in gecersiz.items()
        ]
        metinler = []
        if satirlar:
            metinler.append("⚠ Eksik bağlı izni olan roller: " + "; ".join(satirlar))
        if gecersiz_satirlar:
            metinler.append(
                "⚠ Bu role anlamsız izin atamaları (hiçbir işe yaramaz): " + "; ".join(gecersiz_satirlar)
                + ". Kaldırmak için İzin Düzenle'de o izni açıp Kaydet'e basın."
            )
        self.lbl_eksik.setText("\n".join(metinler))
        self.btn_eksik_tamamla.setVisible(bool(satirlar))          # tek tuşla tamamlama yalnızca eksik bağlı izinler için
        self.eksik_paneli.setVisible(bool(metinler))

    def eksikleri_tamamla(self, tiklandi=False):
        """Eksik bağlı izinleri onayla tamamlar (her rol için eksikleri sayar), sonra matrisi yeniler."""
        if not self.eksik_planlar or not self.matris_verisi:
            return
        etiketler = izin_bagimliliklari.etiketler_matristen(self.matris_verisi)
        rol_adlari = {r["rol_id"]: r.get("gorunen_ad") or r["rol_adi"] for r in self.roller}
        satirlar = "\n".join(
            f"  •  {etiketler.get(kod, kod)} → " + ", ".join(sorted(rol_adlari.get(r, str(r)) for r in roller))
            for kod, roller in sorted(self.eksik_planlar.items())
        )
        if not onay_sor(self, "Eksik izinler tamamlansın mı?",
                        f"Aşağıdaki izinler ilgili rollere verilecek:\n\n{satirlar}\n\nOnaylıyor musunuz?",
                        "Eksik izinleri ver", onay_varsayilan=True):
            return
        if izinleri_ekle(self, self.api_url, self.token, self.matris_verisi, self.eksik_planlar):
            self.verileri_yukle()

    def _bilgi_dugmesi(self, izin, izin_notu):
        """Satırın sağ kenarında duran, tıklayınca açıklamayı gösteren yuvarlak "i" düğmesi."""
        kap = QWidget()
        duzen = QHBoxLayout(kap)
        duzen.setContentsMargins(0, 0, 12, 0)
        duzen.addStretch(1)

        dugme = QToolButton()
        dugme.setObjectName("bilgiDugmesi")
        dugme.setText("i")
        dugme.setFixedSize(24, 24)
        dugme.setCursor(Qt.CursorShape.PointingHandCursor)
        dugme.setToolTip("Açıklamayı görmek için tıklayın")
        dugme.setStyleSheet(
            "QToolButton#bilgiDugmesi { background: #EAF1FF; color: #1D4ED8; border: 2px solid #93B4F5; "
            "border-radius: 12px; font-size: 13px; font-weight: 900; } "
            "QToolButton#bilgiDugmesi:hover { background: #2563EB; color: white; border-color: #2563EB; }"
        )
        dugme.clicked.connect(functools.partial(self._notu_goster, izin_etiketi(izin), izin_notu))
        duzen.addWidget(dugme, 0, Qt.AlignmentFlag.AlignVCenter)
        return kap

    def _notu_goster(self, izin_adi, izin_notu, tiklandi=False):
        QMessageBox.information(self, "İzin Hakkında", f"{izin_adi}\n\n{izin_notu}")

    def secili_izin_id(self):
        """Tabloda seçili satırdaki iznin ID'si; seçim yoksa None."""
        secili = self.tablo.selectionModel().selectedRows()
        if not secili:
            return None
        oge = self.tablo.item(secili[0].row(), 0)
        return oge.data(Qt.ItemDataRole.UserRole) if oge else None