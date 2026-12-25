"""TKYS istemci başlatıcısı (Windows kurulum paketinin giriş noktası).

Sunucu adresi ve sertifika yolu, uygulama koduna dokunmadan bir ayar dosyasından (ayarlar.ini) okunur ve
`TKYS_API_URL` / `TKYS_CA_BUNDLE` ortam değişkenlerine yazılır; istemci bu ikisini zaten bu adlarla okur.

Ayar dosyası şu sırayla aranır (ilk bulunan kullanılır):
  1. TKYS_AYAR_DOSYASI ortam değişkeni (deneme/geliştirme)
  2. %LOCALAPPDATA%\\TKYS\\ayarlar.ini   (kullanıcıya özel düzeltme; yönetici izni gerekmez)
  3. Uygulamanın yanındaki ayarlar.ini    (kurulumun yazdığı varsayılan)

TKYS_API_URL zaten ortamda tanımlıysa ayar dosyası onu ezmez (geliştirici/sistem yöneticisi geçersiz kılması).

Örnek ayarlar.ini:
    [sunucu]
    adres = https://172.24.4.66:8443
    sertifika = sertifika.pem
"""

import configparser
import os
import sys
from pathlib import Path


class AyarHatasi(Exception):
    """Ayar dosyası yok ya da geçersiz; mesaj kullanıcıya gösterilir."""


def uygulama_klasoru():
    """Donmuş (exe) uygulamada exe'nin klasörü, kaynaktan çalışırken bu dosyanın klasörü."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def ayar_dosyasi_adaylari(ortam=None, klasor=None):
    ortam = os.environ if ortam is None else ortam
    klasor = Path(klasor) if klasor else uygulama_klasoru()
    adaylar = []
    if ortam.get("TKYS_AYAR_DOSYASI"):
        adaylar.append(Path(ortam["TKYS_AYAR_DOSYASI"]))
    yerel = ortam.get("LOCALAPPDATA")
    if yerel:
        adaylar.append(Path(yerel) / "TKYS" / "ayarlar.ini")
    adaylar.append(klasor / "ayarlar.ini")
    return adaylar


def ayar_dosyasini_bul(ortam=None, klasor=None):
    adaylar = ayar_dosyasi_adaylari(ortam, klasor)
    for aday in adaylar:
        if aday.is_file():
            return aday
    raise AyarHatasi(
        "Ayar dosyası (ayarlar.ini) bulunamadı.\n\nBakılan yerler:\n- " + "\n- ".join(str(a) for a in adaylar)
        + "\n\nKurulumu yeniden çalıştırın ya da sistem sorumlusuna bildirin."
    )


def ayarlari_oku(yol):
    """ayarlar.ini içinden (adres, sertifika_yolu veya None) döndürür; geçersizse AyarHatasi."""
    okuyucu = configparser.ConfigParser(interpolation=None)
    try:
        okuyucu.read(yol, encoding="utf-8-sig")
    except (OSError, configparser.Error) as hata:
        raise AyarHatasi(f"Ayar dosyası okunamadı: {yol}\n\n{hata}") from hata
    adres = okuyucu.get("sunucu", "adres", fallback="").strip().rstrip("/")
    if not adres.lower().startswith(("http://", "https://")):
        raise AyarHatasi(
            f"Ayar dosyasında geçerli bir sunucu adresi yok: {yol}\n\n"
            "[sunucu] bölümünde adres = https://sunucu-adresi:8443 biçiminde yazılmalı."
        )
    sertifika = okuyucu.get("sunucu", "sertifika", fallback="").strip()
    if sertifika:
        sertifika_yolu = Path(sertifika)
        if not sertifika_yolu.is_absolute():
            sertifika_yolu = Path(yol).resolve().parent / sertifika_yolu
        if not sertifika_yolu.is_file():
            raise AyarHatasi(
                f"Sertifika dosyası bulunamadı: {sertifika_yolu}\n\n"
                "Kurulumu yeniden çalıştırın ya da sistem sorumlusuna bildirin."
            )
        return adres, str(sertifika_yolu)
    return adres, None


def ortami_hazirla(ortam=None, klasor=None):
    """Ayar dosyasını okuyup ortam değişkenlerini kurar. Değişiklik yapılan ortamı döndürür."""
    ortam = os.environ if ortam is None else ortam
    if ortam.get("TKYS_API_URL"):
        return ortam
    adres, sertifika = ayarlari_oku(ayar_dosyasini_bul(ortam, klasor))
    ortam["TKYS_API_URL"] = adres
    if sertifika and not ortam.get("TKYS_CA_BUNDLE"):
        ortam["TKYS_CA_BUNDLE"] = sertifika
    return ortam


def konsolsuz_ortami_hazirla(klasor=None):
    """Konsolsuz (windowed) exe'de sys.stdout ve sys.stderr None'dır. client/login_ekrani.py içe aktarılırken
    `faulthandler.enable()` bu yüzden "RuntimeError: sys.stderr is None" ile çöker ve print() çağrıları sessizce kaybolur.
    Bu akışlar None ise %LOCALAPPDATA%\\TKYS\\istemci_konsol.log dosyasına bağlanır (yazılamazsa os.devnull'a):
    çökme dökümü (faulthandler) ve print çıktıları böylece kaybolmaz."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        klasor = Path(klasor) if klasor else Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "TKYS"
        klasor.mkdir(parents=True, exist_ok=True)
        hedef = open(klasor / "istemci_konsol.log", "a", encoding="utf-8", buffering=1)
    except OSError:
        hedef = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = hedef
    if sys.stderr is None:
        sys.stderr = hedef


def hata_goster(mesaj):
    """Pencere açılmadan önce de görünür (uygulama konsolsuz olduğundan sessizce kapanmasın)."""
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
        uygulama = QApplication.instance() or QApplication(sys.argv)
        QMessageBox.critical(None, "TKYS — Başlatılamadı", mesaj)
        del uygulama
    except Exception:
        print(mesaj, file=sys.stderr)


def main():
    konsolsuz_ortami_hazirla()
    try:
        ortami_hazirla()
    except AyarHatasi as hata:
        hata_goster(str(hata))
        return 2

    # İstemci modülleri sunucu adresini içe aktarılırken okur: ortam kurulduktan SONRA içe aktarılmalı.
    from PySide6.QtWidgets import QApplication
    from client.istemci_gunlugu import gunlugu_kur
    from client.login_ekrani import LoginEkrani
    from client.qt_dil import turkce_ceviriyi_yukle
    from client.sayfa_tema import ACILIR_OK_STILI, KAYDIRMA_CUBUGU_STILI
    from client import donem_ipucu, kopyalama, tarih_kutusu_stili, tekerlek, ok_tuslari

    gunlugu_kur()
    app = QApplication(sys.argv)
    turkce_ceviriyi_yukle(app)
    app.setStyle("Fusion")
    app.setStyleSheet(ACILIR_OK_STILI + KAYDIRMA_CUBUGU_STILI)
    donem_ipucu.uygulamaya_kur()                     # 'Tarih Aralığı' öğesi olan açılır listelere fare ipucu (normal başlatıcıdaki gibi)
    tarih_kutusu_stili.uygulamaya_kur()              # tüm tarih kutularında ortak görünüm
    ok_tuslari.uygulamaya_kur()                      # yukarı/aşağı ok: tabloda satır değiştirir, sayfada kaydırır
    kopyalama.uygulamaya_kur()                       # tabloda Ctrl+C / sağ tık Kopyala; düz yazılar fareyle seçilebilir
    tekerlek.uygulamaya_kur()                        # fare tekerleği tarih/sayı/seçim kutularının değerini değiştirmez
    pencere = LoginEkrani()
    pencere.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
