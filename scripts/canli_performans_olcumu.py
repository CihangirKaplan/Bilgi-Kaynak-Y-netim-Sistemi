"""Canlı sunucu performans ölçümü (SALT OKUNUR: yalnızca GET istekleri; veritabanında hiçbir şeyi değiştirmez).

İki şey ölçer:
  1) Tek tek uçlar: ekranların açılışta çağırdığı uçların süresi (medyan), ağdan geçen boyut ve yanıtın sıkıştırılıp sıkıştırılmadığı.
  2) Eşzamanlı kullanım: N sanal kullanıcı, gerçek ekran açılışlarını (Danışanlar, Randevu Yönetimi, Ana panel...) birkaç düşünme
     süresiyle art arda yapar; yanıt süresinin medyanı ve %95/%99'u ile hata sayısı raporlanır (GO/NO-GO "performans" maddesi).

KULLANIM (proje klasöründe, sanal ortam açıkken). Sunucu bilgisayarından ölçerseniz ağ süresi sıfıra yakın çıkar; GERÇEK sonuç için
aynı komutu bir İSTEMCİ bilgisayardan (okul Wi-Fi'ı) da çalıştırın:

    python scripts/canli_performans_olcumu.py --adres https://172.24.4.66:8443 --ca C:\\TKYS\\sertifika\\sertifika.pem --hesap admin

  --istemci N   eşzamanlı sanal kullanıcı sayısı (varsayılan 10)      --sure S     yük süresi, saniye (varsayılan 20)
  --tekrar K    her ucun tek tek ölçüm sayısı (varsayılan 5)          --kanit DOSYA  sonuçların yazılacağı dosya

Parola komut satırına yazılmaz: betik gizli olarak sorar (ya da TKYS_OLCUM_PAROLA ortam değişkeninden okur). Çıktıda parola ve oturum
anahtarı (token) YAZILMAZ. Tek bir oturum açılır (denetim kaydına tek LOGIN satırı düşer). Yetkisi olmayan uçlar (403) "YETKİ YOK" yazılır
ve istatistiğe katılmaz; tüm ekranları ölçmek için Admin hesabı kullanın.

Çıkış kodu: 0 = hata yok ve %95 gecikme sınırın altında, 1 = hata var ya da sınır aşıldı, 2 = kullanım/giriş hatası.
"""
import argparse
import datetime
import getpass
import math
import os
import random
import statistics
import sys
import threading
import time

import requests

ZAMAN_ASIMI = 30
P95_SINIRI_MS = 1000          # bunun üstü: NO-GO işareti
P95_UYARI_MS = 500            # bunun üstü: dikkat

# (ad, yol şablonu). {ay_once} {bugun} {hafta_sonra} {hafta_once} yer tutucuları tarihle doldurulur. Yalnızca GET.
TEK_UCLAR = [
    ("Giriş sonrası izinler", "/api/yetkilerim"),
    ("Ana panel özeti", "/api/dashboard/ozet"),
    ("Bugünkü randevular", "/api/dashboard/bugunku-randevular"),
    ("Duyurular", "/api/duyurular"),
    ("Psikologlar", "/api/psikologlar"),
    ("Odalar", "/api/odalar"),
    ("Danışan kodları", "/api/danisan-kodlari"),
    ("Randevular (1 ay)", "/api/randevular?baslangic={ay_once}&bitis={hafta_sonra}"),
    ("Oda kullanımı (hafta)", "/api/oda-kullanimi?baslangic={hafta_once}&bitis={hafta_sonra}"),
    ("Faaliyet kayıtları", "/api/faaliyet-kayitlari?limit=1000"),
    ("Rezervasyonlar", "/api/rezervasyonlar"),
    ("Cihazlar", "/api/cihazlar"),
    ("Öğrenciler", "/api/ogrenciler-yonetim"),
    ("Denetim kayıtları (200)", "/api/audit-kayitlari?limit=200"),
    ("Randevu raporu (1 yıl)", "/api/randevu-raporu?baslangic={yil_once}&bitis={bugun}"),
    ("Rol-izin matrisi", "/api/rol-izin-matrisi"),
    ("Sistem durumu", "/api/sistem-durumu"),
]

# Kullanıcıların ekranları açarken art arda yaptığı istekler (her biri bir ekran açılışı).
EKRANLAR = [
    ["/api/psikologlar", "/api/danisan-randevu-sayilari", "/api/randevular?baslangic={ay_once}&bitis={hafta_sonra}", "/api/danisan-kodlari", "/api/odalar"],
    ["/api/psikologlar", "/api/odalar", "/api/randevular?baslangic={ay_once}&bitis={hafta_sonra}"],
    ["/api/oda-kullanimi?baslangic={hafta_once}&bitis={hafta_sonra}"],
    ["/api/dashboard/ozet", "/api/dashboard/bugunku-randevular", "/api/duyurular", "/api/dashboard/benim-gunum", "/api/dashboard/yaklasan-islemler"],
    ["/api/faaliyet-kayitlari?limit=1000"],
    ["/api/yetkilerim"],
]


def tarihler(bugun=None):
    bugun = bugun or datetime.date.today()
    g = lambda gun: (bugun + datetime.timedelta(days=gun)).isoformat()
    return {"bugun": g(0), "ay_once": g(-30), "yil_once": g(-365), "hafta_once": g(-7), "hafta_sonra": g(7)}


def yolu_doldur(sablon, tarih):
    return sablon.format(**tarih)


def yuzdelik(sirali, oran):
    """Sıralı listede verilen oranın (0-1) yuvarlanmış yukarı değeri; boş listede 0."""
    if not sirali:
        return 0.0
    return sirali[min(len(sirali) - 1, max(0, math.ceil(len(sirali) * oran) - 1))]


class Cikti:
    """Ekrana ve kanıt dosyasına parola/token içermeyen satırlar yazar."""

    def __init__(self, dosya_yolu):
        self.dosya = open(dosya_yolu, "w", encoding="utf-8") if dosya_yolu else None

    def yaz(self, metin=""):
        print(metin, flush=True)
        if self.dosya:
            self.dosya.write(metin + "\n")
            self.dosya.flush()

    def kapat(self):
        if self.dosya:
            self.dosya.close()


def tek_tek_olc(oturum, adres, tarih, tekrar, cikti):
    cikti.yaz(f"{'uç':28} {'medyan ms':>9} {'ağdaki KB':>10} {'sıkıştırma':>11}")
    yavaslar = []
    for ad, sablon in TEK_UCLAR:
        yol = yolu_doldur(sablon, tarih)
        sureler, kod, boyut, kodlama = [], None, 0, "-"
        for _ in range(tekrar):
            t = time.perf_counter()
            try:
                yanit = oturum.get(adres + yol, timeout=ZAMAN_ASIMI)
            except requests.RequestException as hata:
                cikti.yaz(f"{ad:28} BAĞLANTI HATASI: {type(hata).__name__}")
                kod = None
                break
            sureler.append((time.perf_counter() - t) * 1000)
            kod = yanit.status_code
            boyut = int(yanit.headers.get("content-length") or len(yanit.content))
            kodlama = yanit.headers.get("content-encoding", "yok")
        if kod is None:
            continue
        if kod in (401, 403):
            cikti.yaz(f"{ad:28} {'YETKİ YOK':>9}")
            continue
        if kod != 200:
            cikti.yaz(f"{ad:28} HTTP {kod}")
            continue
        medyan = statistics.median(sureler)
        cikti.yaz(f"{ad:28} {medyan:9.0f} {boyut / 1024:10.1f} {kodlama:>11}")
        if medyan > 300:
            yavaslar.append((ad, medyan))
    return yavaslar


def yuk_testi(oturum_uretici, adres, tarih, istemci, sure, rng=random):
    """istemci sayıda iş parçacığı, sure saniye boyunca ekran açılışlarını yapar. (gecikmeler_ms, hata_sayisi, toplam_istek, gecen_sn)"""
    gecikmeler, hatalar, kilit = [], [0], threading.Lock()
    bitis = time.time() + sure

    def sanal_kullanici():
        oturum = oturum_uretici()
        while time.time() < bitis:
            for sablon in rng.choice(EKRANLAR):
                t = time.perf_counter()
                try:
                    tamam = oturum.get(adres + yolu_doldur(sablon, tarih), timeout=ZAMAN_ASIMI).status_code == 200
                except requests.RequestException:
                    tamam = False
                ms = (time.perf_counter() - t) * 1000
                with kilit:
                    gecikmeler.append(ms)
                    if not tamam:
                        hatalar[0] += 1
            time.sleep(rng.uniform(1.0, 3.0))                      # kullanıcının ekrana bakma süresi

    is_parcaciklari = [threading.Thread(target=sanal_kullanici) for _ in range(istemci)]
    baslangic = time.time()
    for parca in is_parcaciklari:
        parca.start()
    for parca in is_parcaciklari:
        parca.join()
    return gecikmeler, hatalar[0], len(gecikmeler), time.time() - baslangic


def yuk_ozeti(gecikmeler, hatalar, toplam, gecen, istemci, cikti):
    """Özeti yazar; (gecti_mi, p95) döndürür."""
    sirali = sorted(gecikmeler)
    p50, p95, p99 = statistics.median(sirali) if sirali else 0.0, yuzdelik(sirali, 0.95), yuzdelik(sirali, 0.99)
    cikti.yaz(f"{istemci} eşzamanlı kullanıcı, {gecen:.0f} sn: {toplam} istek ({toplam / max(gecen, 0.001):.1f} istek/sn), hata: {hatalar}")
    cikti.yaz(f"gecikme: medyan {p50:.0f} ms | %95 {p95:.0f} ms | %99 {p99:.0f} ms | en yavaş {(sirali[-1] if sirali else 0):.0f} ms")
    gecti = hatalar == 0 and p95 < P95_SINIRI_MS
    if hatalar:
        cikti.yaz(f"SONUÇ: HATA VAR ({hatalar} istek başarısız) → incelenmeli")
    elif p95 >= P95_SINIRI_MS:
        cikti.yaz(f"SONUÇ: YAVAŞ (%95 gecikme {p95:.0f} ms ≥ {P95_SINIRI_MS} ms) → NO-GO değerlendirmesi")
    elif p95 >= P95_UYARI_MS:
        cikti.yaz(f"SONUÇ: KABUL EDİLEBİLİR ama dikkat (%95 gecikme {p95:.0f} ms ≥ {P95_UYARI_MS} ms)")
    else:
        cikti.yaz(f"SONUÇ: İYİ (hata yok, %95 gecikme {p95:.0f} ms < {P95_UYARI_MS} ms)")
    return gecti, p95


class Oturum(requests.Session):
    """Sertifikayı HER istekte açıkça verir: requests, REQUESTS_CA_BUNDLE ortam değişkenini oturum ayarının üstüne yazar
    (istemci uygulaması da bu değişkeni kendisi ayarlar); açıkça verilen sertifika bu ezilmeden korunur."""

    def __init__(self, ca=None):
        super().__init__()
        self.ca = ca

    def request(self, method, url, **kwargs):
        if self.ca:
            kwargs.setdefault("verify", self.ca)
        return super().request(method, url, **kwargs)


def oturum_olustur(adres, ca, token):
    oturum = Oturum(ca)
    oturum.headers["Authorization"] = f"Bearer {token}"
    return oturum


def giris_yap(adres, ca, hesap, parola):
    yanit = requests.post(adres + "/api/login", json={"kullanici_adi": hesap, "parola": parola},
                          timeout=ZAMAN_ASIMI, verify=ca or True)
    if yanit.status_code != 200:
        raise RuntimeError(f"giriş başarısız (HTTP {yanit.status_code})")
    return yanit.json()["access_token"]


def main(argv=None):
    ayrisim = argparse.ArgumentParser(description="TKYS canlı performans ölçümü (salt okunur)")
    ayrisim.add_argument("--adres", default=os.getenv("TKYS_API_URL", "").rstrip("/"), help="sunucu adresi, örn. https://172.24.4.66:8443")
    ayrisim.add_argument("--ca", default=os.getenv("TKYS_CA_BUNDLE"), help="sertifika.pem yolu (kendi imzalı sertifika için)")
    ayrisim.add_argument("--hesap", required=True, help="ölçüm için giriş yapılacak hesap (tüm ekranlar için Admin)")
    ayrisim.add_argument("--istemci", type=int, default=10)
    ayrisim.add_argument("--sure", type=int, default=20)
    ayrisim.add_argument("--tekrar", type=int, default=5)
    ayrisim.add_argument("--kanit", default=f"canli_performans_{datetime.datetime.now():%Y%m%d_%H%M}.txt")
    arg = ayrisim.parse_args(argv)
    if not arg.adres or not (1 <= arg.istemci <= 200) or arg.sure < 5 or arg.tekrar < 1:
        print("Kullanım hatası: --adres gerekli; --istemci 1-200, --sure en az 5, --tekrar en az 1 olmalı.", file=sys.stderr)
        return 2

    parola = os.getenv("TKYS_OLCUM_PAROLA") or getpass.getpass(f"{arg.hesap} parolası: ")
    try:
        token = giris_yap(arg.adres, arg.ca, arg.hesap, parola)
    except (RuntimeError, requests.RequestException) as hata:
        print(f"Giriş yapılamadı: {hata}", file=sys.stderr)
        return 2

    cikti = Cikti(arg.kanit)
    tarih = tarihler()
    cikti.yaz(f"TKYS canlı performans ölçümü — {datetime.datetime.now():%d.%m.%Y %H:%M} — {arg.adres}")
    cikti.yaz("(yalnızca GET istekleri; veri değiştirilmez)\n")
    cikti.yaz("== 1) Tek tek uçlar ==")
    oturum = oturum_olustur(arg.adres, arg.ca, token)
    yavaslar = tek_tek_olc(oturum, arg.adres, tarih, arg.tekrar, cikti)
    if yavaslar:
        cikti.yaz("300 ms üstü uçlar: " + ", ".join(f"{ad} ({ms:.0f} ms)" for ad, ms in yavaslar))
    cikti.yaz(f"\n== 2) {arg.istemci} eşzamanlı kullanıcı, {arg.sure} sn ==")
    gecikmeler, hatalar, toplam, gecen = yuk_testi(lambda: oturum_olustur(arg.adres, arg.ca, token), arg.adres, tarih, arg.istemci, arg.sure)
    gecti, _ = yuk_ozeti(gecikmeler, hatalar, toplam, gecen, arg.istemci, cikti)
    cikti.yaz(f"\nKanıt dosyası: {arg.kanit}")
    cikti.kapat()
    return 0 if gecti else 1


if __name__ == "__main__":
    sys.exit(main())
