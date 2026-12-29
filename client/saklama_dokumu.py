"""Saklama süresi dolan öğrenci silinmeden önce kayıtlarını Excel ya da PDF olarak indirme penceresi."""
from datetime import date, datetime
from pathlib import Path

from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from client.rapor_cikti import PDF_FILTRESI, XLSX_FILTRESI, cikti_dosyasi
from client.rapor_excel_genel import excel_olustur

TARIH = "dd.mm.yyyy"
TARIH_SAAT = "dd.mm.yyyy hh:mm"


def _gun(metin):
    return date.fromisoformat(metin[:10]) if metin else None


def _an(metin):
    return datetime.fromisoformat(metin) if metin else None


def _gun_metni(metin):
    return _gun(metin).strftime("%d.%m.%Y") if metin else "—"


def dokum_yaz(veri, dosya_yolu, bicim):
    """Sunucunun verdiği öğrenci kayıtlarını seçilen biçimde dosyaya yazar."""
    o = veri["ogrenci"]
    faaliyetler, gorevler = veri.get("faaliyetler", []), veri.get("gorevler", [])
    sureler = [(_an(g["bitis"]) - _an(g["baslangic"])).total_seconds() / 3600 if g["bitis"] else 0 for g in gorevler]
    bilgiler = [
        ("Ad Soyad", o["ad_soyad"], ""),
        ("Öğrenci No", o["ogrenci_numarasi"], ""),
        ("Öğrenci Grubu", o.get("tur_etiketi") or "—", ""),
        ("Telefon", o.get("telefon") or "—", ""),
        ("Bölüm / Sınıf", " / ".join(str(x) for x in (o.get("bolum"), o.get("sinif")) if x) or "—", ""),
        ("Kullanıcı Adı", o.get("kullanici_adi") or "—", ""),
        ("Kayıt Tarihi", _gun_metni(o.get("kayit_tarihi")), ""),
        ("Pasife Alındığı Tarih", _gun_metni(o.get("pasife_alinma_tarihi")), ""),
        ("Faaliyet kaydı", len(faaliyetler), ""),
        ("Toplam puan", sum(f["puan"] for f in faaliyetler), ""),
        ("Görev kaydı", len(gorevler), ""),
        ("Toplam görev süresi (saat)", round(sum(sureler), 2), ""),
        ("Onaylanan görev süresi (saat)", round(sum(s for g, s in zip(gorevler, sureler) if g["onaylandi"]), 2), ""),
    ]
    sayfalar = [
        ("Faaliyetler", [("Tarih", TARIH), ("Faaliyet", None), ("Miktar", None), ("Birim", None), ("Puan", None), ("Açıklama", None)],
         [[_gun(f["tarih"]), f["faaliyet"], f["miktar"], f["birim"], f["puan"], f.get("aciklama") or ""] for f in faaliyetler],
         "Öğrencinin faaliyetleri ve puanları."),
        ("Görev Kayıtları", [("Başlangıç", TARIH_SAAT), ("Bitiş", TARIH_SAAT), ("Süre (saat)", "0.00"), ("Onay Durumu", None)],
         [[_an(g["baslangic"]), _an(g["bitis"]), round(sure, 2), "Onaylandı" if g["onaylandi"] else "Onaylanmadı"]
          for g, sure in zip(gorevler, sureler)],
         "Danışma masası görevleri."),
    ]
    with cikti_dosyasi(dosya_yolu, bicim) as xlsx_yolu:
        excel_olustur(xlsx_yolu, "ÖĞRENCİ KAYIT DÖKÜMÜ",
                      "Saklama süresi dolan öğrencinin silinmeden önce alınan kayıtları. Kişisel veri içerir; yetkisiz kişilerle paylaşmayın.",
                      [], bilgiler, sayfalar)


def kayitlari_indirme_penceresi(ust, veri, stil=""):
    """"Kayıtları indirmek ister misiniz?" penceresi; silmeye devam edilecekse True."""
    pencere = QDialog(ust)
    pencere.setObjectName("ogrenciDialog")
    pencere.setStyleSheet(stil)
    pencere.setWindowTitle("Kayıtları İndir")
    pencere.setMinimumWidth(520)
    ana = QVBoxLayout(pencere)
    ana.setSpacing(12)

    ogrenci = veri["ogrenci"]
    baslik = QLabel("Silmeden önce kayıtları indirmek ister misiniz?")
    baslik.setObjectName("tabloBaslik")
    aciklama = QLabel(
        f"{ogrenci['ad_soyad']}: {len(veri.get('faaliyetler', []))} faaliyet, {len(veri.get('gorevler', []))} görev kaydı. "
        "İsterseniz ikisini de indirebilirsiniz. Dosyada kişisel bilgi vardır; yalnız yetkili kişilerin erişebildiği bir klasöre kaydedin."
    )
    aciklama.setObjectName("aciklama")
    aciklama.setWordWrap(True)
    durum = QLabel("")
    durum.setObjectName("aciklama")
    durum.setWordWrap(True)
    ana.addWidget(baslik)
    ana.addWidget(aciklama)

    indir_satiri = QHBoxLayout()
    excel = QPushButton("Excel olarak indir")
    pdf = QPushButton("PDF olarak indir")
    indir_satiri.addWidget(excel)
    indir_satiri.addWidget(pdf)
    ana.addLayout(indir_satiri)
    ana.addWidget(durum)

    alt = QHBoxLayout()
    vazgec = QPushButton("Vazgeç")
    devam = QPushButton("İndirmeden Devam Et")
    vazgec.setDefault(True)
    alt.addWidget(vazgec)
    alt.addStretch(1)
    alt.addWidget(devam)
    ana.addLayout(alt)
    kaydedilenler = []

    def indir(bicim, filtre):
        numara = "".join(ch for ch in str(ogrenci["ogrenci_numarasi"]) if ch.isalnum()) or "ogrenci"
        ad = f"ogrenci_kaydi_{numara}_{date.today():%Y%m%d}.{bicim}"
        yol, _ = QFileDialog.getSaveFileName(pencere, "Kayıtları Kaydet", ad, filtre)
        if not yol:
            return
        if not yol.lower().endswith(f".{bicim}"):
            yol += f".{bicim}"
        try:
            dokum_yaz(veri, yol, bicim)
        except Exception as hata:                                     # dosya açık, yetki yok, disk dolu: silmeye geçmeden bildirilir
            durum.setText(f"Kaydedilemedi: {hata}")
            return
        kaydedilenler.append(f"✓ {Path(yol).name} kaydedildi")
        durum.setText("\n".join(kaydedilenler))
        devam.setText("Silmeye Devam Et")

    excel.clicked.connect(lambda: indir("xlsx", XLSX_FILTRESI))
    pdf.clicked.connect(lambda: indir("pdf", PDF_FILTRESI))
    vazgec.clicked.connect(pencere.reject)
    devam.clicked.connect(pencere.accept)
    return pencere.exec() == QDialog.Accepted
