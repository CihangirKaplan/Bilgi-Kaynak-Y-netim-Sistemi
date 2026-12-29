from collections import OrderedDict

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QScrollArea,
    QGraphicsDropShadowEffect, QLayout, QSizePolicy
)

from client.bildirim_ikonlari import (
    AMBER, GRI, MAVI, YESIL, bildirim_ikonu, cizgi_ikonu, emojisiz, grup_basligi, ikon_boyutu,
)
from client.ikon_kutusu import ikon_pixmap


def _ikonlu_baslik(ikon, renk, metin, stil):
    """Küçük çizgi ikon + yazı (emoji yok)."""
    kap = QWidget()
    satir = QHBoxLayout(kap)
    satir.setContentsMargins(0, 0, 0, 0)
    satir.setSpacing(8)
    resim = QLabel()
    resim.setPixmap(ikon_pixmap(ikon, renk, 16))
    resim.setFixedSize(16, 16)
    satir.addWidget(resim)
    yazi = QLabel(metin)
    yazi.setStyleSheet(stil)
    satir.addWidget(yazi)
    satir.addStretch()
    return kap


def satirlara_bol(metin, sigar_mi, en_fazla_satir=3):
    """Metni kelime sınırından satırlara böler; her satır sigar_mi(satir) True dönecek kadar kısadır.
    Satır sayısı sınırı aşılırsa son satır '…' ile biter. Tek başına sığmayan uzun kelime de '…' ile kısaltılır."""
    satirlar, simdiki = [], ""
    for kelime in metin.split():
        aday = f"{simdiki} {kelime}" if simdiki else kelime
        if sigar_mi(aday) or not simdiki:
            simdiki = aday
        else:
            satirlar.append(simdiki)
            simdiki = kelime
    if simdiki:
        satirlar.append(simdiki)
    if len(satirlar) > en_fazla_satir:
        satirlar = satirlar[:en_fazla_satir]
        satirlar[-1] += " …"
    for i, satir in enumerate(satirlar):
        while not sigar_mi(satir) and len(satir) > 1:
            satir = satir[:-2].rstrip() + "…"
        satirlar[i] = satir
    return satirlar


class BildirimSatiri(QPushButton):
    """Zildeki tıklanabilir satır. Uzun metin sağdan kesilmez, alt satıra geçer (en fazla 3 satır); "→" hep görünür.
    Tam metin ipucunda (tooltip) da durur. Satırın genişliği panelden bilinir: metni_sigdir(genislik) bir kez çağrılır."""

    OK = "   →"
    YATAY_PAY = 12 * 2 + 2 + 16 + 10            # stildeki padding (12+12) + kenarlık + ikon (16) + ikon boşluğu ve güvenlik payı

    def __init__(self, metin, parent=None):
        super().__init__(metin + self.OK, parent)
        self._tam_metin = metin
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)     # genişliği panel belirler, metnin uzunluğu değil

    def metni_sigdir(self, satir_genisligi):
        """Metni verilen satır genişliğine göre alt satırlara böler (yazı tipi stil uygulandıktan sonra ölçülür)."""
        self.ensurePolished()
        genislik = satir_genisligi - self.YATAY_PAY
        if genislik <= 40:
            return
        olcu = self.fontMetrics()
        ok_payi = olcu.horizontalAdvance(self.OK)
        satirlar = satirlara_bol(self._tam_metin, lambda s: olcu.horizontalAdvance(s) + ok_payi <= genislik)
        self.setText("\n".join(satirlar) + self.OK)
        self.updateGeometry()

    def sizeHint(self):
        """Satır sayısı arttıkça düğme uzar (yazı üstten/alttan kırpılmaz); en az 45 px."""
        oneri = super().sizeHint()
        satir_sayisi = self.text().count("\n") + 1
        gereken = satir_sayisi * self.fontMetrics().lineSpacing() + 12 * 2 + 2 + 6        # padding + kenarlık + pay
        return QSize(oneri.width(), max(oneri.height(), gereken, 45))

    def minimumSizeHint(self):
        return QSize(0, self.sizeHint().height())


class BildirimPaneli(QFrame):
    """TKYS merkezi bildirim acilir paneli."""

    def __init__(self, bildirimler, toplam, hata, sayfa_ac, parent=None, duyuru_okundu=None, sunucu_yok=False):
        """bildirimler: (grup, metin, hedef) ya da (grup, metin, hedef, ek) satırları. Duyurular grubunda ek={"duyuru_id": n} varsa satırın yanında
        "Okudum" düğmesi çıkar; düğme duyuru_okundu(duyuru_id) işlevini çağırır (True dönerse satır kalkar). Duyuru silinmez, yalnızca bu kullanıcıdan gizlenir."""
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._sayfa_ac = sayfa_ac
        self._duyuru_okundu = duyuru_okundu
        self._toplam = toplam
        self.setObjectName("bildirimPaneli")
        self.setFixedWidth(440)

        self.setStyleSheet("""
            QFrame#bildirimPaneli {
                background: transparent;
                border: none;
            }
            QFrame#bildirimKart {
                background: #FFFFFF;
                border: 1px solid #DCE5F2;
                border-radius: 14px;
            }
            QScrollArea {
                background: white;
                border: none;
            }
            QPushButton#bildirimSatiri {
                background: #F5F8FE;
                color: #102A56;
                border: 1px solid #E5ECF7;
                border-radius: 9px;
                padding: 12px;
                text-align: left;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton#bildirimSatiri:hover {
                background: #E7F0FF;
                border-color: #B7CCF0;
            }
            QPushButton#bildirimKapat {
                background: transparent;
                color: #6B7FA8;
                border: none;
                font-size: 16px;
                font-weight: 700;
            }
            QPushButton#bildirimKapat:hover {
                color: #102A56;
            }
            QPushButton#duyuruOkunduDugmesi {
                background: #DCFCE7;
                color: #166534;
                border: none;
                border-radius: 9px;
                padding: 6px 10px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton#duyuruOkunduDugmesi:hover {
                background: #BBF7D0;
            }
        """)

        dis = QVBoxLayout(self)
        dis.setContentsMargins(12, 12, 12, 12)
        dis.setSpacing(0)

        kart = QFrame(self)
        kart.setObjectName("bildirimKart")
        dis.addWidget(kart)

        golge = QGraphicsDropShadowEffect(self)
        golge.setBlurRadius(20)
        golge.setOffset(0, 3)
        golge.setColor(QColor(20, 43, 77, 45))
        kart.setGraphicsEffect(golge)

        ana = QVBoxLayout(kart)
        ana.setContentsMargins(16, 14, 16, 14)
        ana.setSpacing(12)

        baslik_satiri = QHBoxLayout()

        baslik = _ikonlu_baslik(
            "bell", MAVI, f"Bildirimler ({toplam})",
            "color: #102A56; font-size: 16px; font-weight: 800;"
        )
        self._baslik_etiketi = baslik.findChildren(QLabel)[-1]
        baslik_satiri.addWidget(baslik)
        baslik_satiri.addStretch()

        kapat = QPushButton()
        kapat.setIcon(cizgi_ikonu("close", "#6B7FA8", 14))
        kapat.setIconSize(QSize(14, 14))
        kapat.setObjectName("bildirimKapat")
        kapat.setFixedWidth(28)
        kapat.setCursor(Qt.PointingHandCursor)
        kapat.clicked.connect(self.close)
        baslik_satiri.addWidget(kapat)

        ana.addLayout(baslik_satiri)

        self._hata = bool(hata)
        aciklama = QLabel(self._aciklama_metni(toplam))
        aciklama.setStyleSheet(
            "color: #6B7FA8; font-size: 12px;"
        )
        self._aciklama_etiketi = aciklama
        ana.addWidget(aciklama)

        kaydirma = QScrollArea()
        kaydirma.setWidgetResizable(True)
        kaydirma.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        kaydirma.setFrameShape(QFrame.NoFrame)

        icerik = QWidget()
        liste = QVBoxLayout(icerik)
        liste.setSizeConstraint(QLayout.SetMinAndMaxSize)
        liste.setContentsMargins(0, 2, 4, 2)
        liste.setSpacing(8)

        gruplar = OrderedDict()

        for oge in bildirimler:
            grup, metin, hedef = oge[:3]
            gruplar.setdefault(grup, []).append((metin, hedef, (oge[3] if len(oge) > 3 else None) or {}))   # 3. öğe: ek bilgi (örn. duyuru kimliği)

        if "Sistem" in gruplar:
            gruplar.move_to_end("Sistem")           # sistem uyarıları (yedek vb.) her zaman en altta

        satir_sayisi = 0

        for grup, satirlar in gruplar.items():
            if grup == "Danışma Masası":
                satirlar = [(m, h, {}) for m, h in self._ogrenci_bildirimlerini_grupla([(m, h) for m, h, _ in satirlar])]

            baslik_metni, grup_ikonu, grup_rengi = grup_basligi(grup)

            grup_baslik = _ikonlu_baslik(
                grup_ikonu, GRI, baslik_metni,
                "color: #5072A6; font-size: 11px; font-weight: 800; padding: 8px 0 4px 0;"
            )
            liste.addWidget(grup_baslik)

            for metin, hedef, ek in satirlar:
                temiz, ikon_adi, ikon_rengi = bildirim_ikonu(grup, metin)
                buton = BildirimSatiri(temiz)
                buton.setIcon(cizgi_ikonu(ikon_adi, ikon_rengi))
                buton.setIconSize(ikon_boyutu())
                buton.setObjectName("bildirimSatiri")
                # en az 45 px yükseklik BildirimSatiri.sizeHint içinde (açık minimumHeight, alt satıra geçen yazının boyunu ezerdi)
                buton.setToolTip(metin)
                buton.setCursor(Qt.PointingHandCursor)

                buton.clicked.connect(
                    lambda _=False, h=hedef: self._git(h)
                )

                duyuru_id = ek.get("duyuru_id")
                if duyuru_id is not None and self._duyuru_okundu is not None:
                    satir_kap = QWidget()
                    satir_lay = QHBoxLayout(satir_kap)
                    satir_lay.setContentsMargins(0, 0, 0, 0)
                    satir_lay.setSpacing(6)
                    satir_lay.addWidget(buton, 1)
                    okundu = QPushButton("Okudum")
                    okundu.setIcon(cizgi_ikonu("circle-check", "#166534"))
                    okundu.setIconSize(ikon_boyutu())
                    okundu.setObjectName("duyuruOkunduDugmesi")
                    okundu.setProperty("duyuru_id", duyuru_id)
                    okundu.setToolTip("Okundu olarak işaretle: duyuru sizin için gizlenir (silinmez, diğer kullanıcılarda kalır)")
                    okundu.setCursor(Qt.PointingHandCursor)
                    okundu.setMinimumHeight(45)
                    okundu.clicked.connect(self._okundu_tiklandi)          # lambda yok: düğme kimliği özellikten okunur
                    satir_lay.addWidget(okundu, 0)
                    liste.addWidget(satir_kap)
                else:
                    liste.addWidget(buton)
                satir_sayisi += 1

        if not bildirimler and not hata:               # yükleme hatası varken "Bekleyen bildirim yok" denmez (yanıltıcı olur)
            bos = _ikonlu_baslik(
                "circle-check", YESIL, "Bekleyen bildirim yok.",
                "color: #16803C; font-size: 13px;"
            )
            bos.layout().setContentsMargins(14, 14, 14, 14)
            liste.addWidget(bos)

        if hata:
            uyari = _ikonlu_baslik(
                "warning", AMBER,
                ("Sunucuya ulaşılamıyor; bildirimler yüklenemedi." if sunucu_yok else "Bazı bildirimler yüklenemedi."),
                "color: #B45309; font-size: 12px;"
            )
            uyari.setObjectName("sunucuYokUyarisi" if sunucu_yok else "bildirimHataUyarisi")
            if sunucu_yok:
                uyari.setToolTip("Sunucu kapalı olabilir ya da ağ bağlantınız kesilmiş olabilir. Bağlantı gelince bildirimler kendiliğinden yenilenir. "
                                 "Sorun sürerse sistem sorumlusuna bildirin.")
            uyari.layout().setContentsMargins(10, 10, 10, 10)
            liste.addWidget(uyari)

        kaydirma.setWidget(icerik)

        self._kaydirma, self._icerik, self._liste, self._dis = kaydirma, icerik, liste, dis
        ana.addWidget(kaydirma)
        self._satirlari_sigdir()
        self._yuksekligi_ayarla()

    def _satirlari_sigdir(self):
        """Panel genişliği sabit (440): her satırın genişliği önceden bilinir; uzun yazı bu genişliğe göre alt satıra geçer.
        Kaydırma çubuğunun yeri her zaman ayrılır (çok bildirimde çubuk çıkınca satır daralmasın)."""
        cubuk = max(self._kaydirma.verticalScrollBar().sizeHint().width(), 12)
        govde = self.width() - 2 * 12 - 2 - 2 * 16 - 4 - cubuk            # dış boşluk, kart kenarlığı, kart iç boşluğu, liste sağ boşluğu
        for satir in self._icerik.findChildren(BildirimSatiri):
            genislik = govde
            kardes = satir.parentWidget().findChild(QPushButton, "duyuruOkunduDugmesi") if satir.parentWidget() is not self._icerik else None
            if kardes is not None:
                kardes.ensurePolished()
                genislik -= kardes.sizeHint().width() + 6                   # yanındaki "Okudum" düğmesi ve aradaki boşluk
            satir.metni_sigdir(genislik)

    def _yuksekligi_ayarla(self):
        """Az bildirimde kompakt, çok bildirimde kaydırılabilir (alt satıra geçen bildirimlerin boyu da hesaba katılır)."""
        self._liste.invalidate()                                # satırların yeni yüksekliği (sizeHint) okunsun
        self._liste.activate()
        self._icerik.adjustSize()
        icerik_yuksekligi = self._icerik.sizeHint().height()
        self._kaydirma.setFixedHeight(min(340, max(50, icerik_yuksekligi + 6)))
        self._dis.activate()
        self.adjustSize()

    @staticmethod
    def _ogrenci_bildirimlerini_grupla(satirlar):
        """Ayni ogrencinin bekleyen gorevlerini tek satirda toplar."""

        gruplar = OrderedDict()
        digerleri = []

        for metin, hedef in satirlar:
            temiz, _ = emojisiz(metin)
            if " — Görev onayı bekliyor" in temiz:
                ad = temiz.split(
                    " — Görev onayı bekliyor", 1
                )[0]

                anahtar = (ad, hedef)
                gruplar[anahtar] = gruplar.get(anahtar, 0) + 1
            else:
                digerleri.append((metin, hedef))

        sonuc = []

        for (ad, hedef), adet in gruplar.items():
            if adet == 1:
                metin = f"{ad} — Görev onayı bekliyor"
            else:
                metin = f"{ad} — {adet} görev onay bekliyor"

            sonuc.append((metin, hedef))

        return sonuc + digerleri

    def _okundu_tiklandi(self):
        """"Okudum": işlev başarılıysa satır kalkar ve sayaç bir azalır (duyuru silinmez)."""
        dugme = self.sender()
        if dugme is None or self._duyuru_okundu is None:
            return
        if not self._duyuru_okundu(dugme.property("duyuru_id")):
            return
        satir = dugme.parentWidget()
        if satir is not None:
            satir.hide()
            satir.deleteLater()
        self._toplam = max(0, self._toplam - 1)
        self._baslik_etiketi.setText(f"Bildirimler ({self._toplam})")
        self._aciklama_etiketi.setText(self._aciklama_metni(self._toplam))

    def _aciklama_metni(self, toplam):
        """Başlığın altındaki özet. Yükleme hatası varken ve bildirim yokken "bekleyen bildirim bulunmuyor" denmez (yanıltıcı olur)."""
        if toplam:
            return f"{toplam} bildirim işlem bekliyor"
        return "Bildirimler yüklenemedi" if self._hata else "Bekleyen bildirim bulunmuyor"

    def _git(self, hedef):
        self.close()
        self._sayfa_ac(hedef)
