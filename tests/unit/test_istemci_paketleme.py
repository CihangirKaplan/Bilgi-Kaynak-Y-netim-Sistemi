"""Windows istemci kurulum paketi (paketleme/): başlatıcının ayar okuması ve paket tariflerinin tutarlılığı.

Derleme (PyInstaller/Inno Setup) Windows'ta yapılır; burada yalnızca CI'da denetlenebilen kısım sınanır:
ayar dosyası kuralları, ortam değişkenlerinin kurulması ve tariflerin projedeki gerçek dosyalara uyumu.
"""
import importlib.util
import re
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[2]
PAKET = KOK / "paketleme"
SERT = "-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----\n"


@pytest.fixture(scope="module")
def baslat():
    spec = importlib.util.spec_from_file_location("istemci_baslat_deneme", PAKET / "istemci_baslat.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def ini_yaz(klasor, adres="https://10.0.0.5:8443", sertifika="sertifika.pem", ad="ayarlar.ini", bom=False):
    klasor.mkdir(parents=True, exist_ok=True)
    metin = f"[sunucu]\nadres = {adres}\n" + (f"sertifika = {sertifika}\n" if sertifika else "")
    (klasor / ad).write_bytes((b"\xef\xbb\xbf" if bom else b"") + metin.encode("utf-8"))
    if sertifika and not Path(sertifika).is_absolute():
        (klasor / sertifika).write_text(SERT)
    return klasor / ad


class TestAyarOkuma:
    def test_adres_ve_goreli_sertifika_ini_klasorune_gore_cozulur(self, baslat, tmp_path):
        yol = ini_yaz(tmp_path)
        assert baslat.ayarlari_oku(yol) == ("https://10.0.0.5:8443", str(tmp_path / "sertifika.pem"))

    def test_adres_sonundaki_egik_cizgi_kirpilir(self, baslat, tmp_path):
        yol = ini_yaz(tmp_path, adres="https://10.0.0.5:8443/")
        assert baslat.ayarlari_oku(yol)[0] == "https://10.0.0.5:8443"

    def test_sertifikasiz_http_adresi_gecerli(self, baslat, tmp_path):
        yol = ini_yaz(tmp_path, adres="http://127.0.0.1:8000", sertifika=None)
        assert baslat.ayarlari_oku(yol) == ("http://127.0.0.1:8000", None)

    def test_notepad_bom_li_dosya_okunur(self, baslat, tmp_path):
        yol = ini_yaz(tmp_path, bom=True)
        assert baslat.ayarlari_oku(yol)[0] == "https://10.0.0.5:8443"

    @pytest.mark.parametrize("adres", ["", "172.24.4.66:8443", "ftp://x"])
    def test_gecersiz_adres_hata_verir(self, baslat, tmp_path, adres):
        yol = ini_yaz(tmp_path, adres=adres, sertifika=None)
        with pytest.raises(baslat.AyarHatasi, match="geçerli bir sunucu adresi"):
            baslat.ayarlari_oku(yol)

    def test_olmayan_sertifika_hata_verir(self, baslat, tmp_path):
        yol = tmp_path / "ayarlar.ini"
        yol.write_text("[sunucu]\nadres = https://10.0.0.5:8443\nsertifika = yok.pem\n")
        with pytest.raises(baslat.AyarHatasi, match="Sertifika dosyası bulunamadı"):
            baslat.ayarlari_oku(yol)

    def test_mutlak_sertifika_yolu_oldugu_gibi_kullanilir(self, baslat, tmp_path):
        sert = tmp_path / "baska" / "s.pem"
        sert.parent.mkdir()
        sert.write_text(SERT)
        yol = tmp_path / "ayarlar.ini"
        yol.write_text(f"[sunucu]\nadres = https://10.0.0.5:8443\nsertifika = {sert}\n")
        assert baslat.ayarlari_oku(yol)[1] == str(sert)

    def test_ornek_ayar_dosyasi_gecerli_bicimde(self, baslat, tmp_path):
        (tmp_path / "ayarlar.ini").write_text((PAKET / "ayarlar.ornek.ini").read_text(encoding="utf-8"), encoding="utf-8")
        (tmp_path / "sertifika.pem").write_text(SERT)
        adres, sertifika = baslat.ayarlari_oku(tmp_path / "ayarlar.ini")
        assert adres.startswith("https://") and sertifika.endswith("sertifika.pem")


class TestAyarDosyasiOnceligi:
    def test_aday_sirasi_ortam_sonra_kullanici_sonra_uygulama_klasoru(self, baslat, tmp_path):
        ortam = {"TKYS_AYAR_DOSYASI": str(tmp_path / "ozel.ini"), "LOCALAPPDATA": str(tmp_path / "yerel")}
        adaylar = baslat.ayar_dosyasi_adaylari(ortam, tmp_path / "uygulama")
        assert adaylar == [tmp_path / "ozel.ini", tmp_path / "yerel" / "TKYS" / "ayarlar.ini", tmp_path / "uygulama" / "ayarlar.ini"]

    def test_kullanici_ayari_uygulama_klasorundekini_ezer(self, baslat, tmp_path):
        ini_yaz(tmp_path / "uygulama", adres="https://eski:8443")
        ini_yaz(tmp_path / "yerel" / "TKYS", adres="https://yeni:8443")
        bulunan = baslat.ayar_dosyasini_bul({"LOCALAPPDATA": str(tmp_path / "yerel")}, tmp_path / "uygulama")
        assert baslat.ayarlari_oku(bulunan)[0] == "https://yeni:8443"

    def test_yalniz_uygulama_klasorunde_varsa_o_kullanilir(self, baslat, tmp_path):
        ini_yaz(tmp_path / "uygulama")
        assert baslat.ayar_dosyasini_bul({}, tmp_path / "uygulama") == tmp_path / "uygulama" / "ayarlar.ini"

    def test_hicbiri_yoksa_bakilan_yerler_mesajda_yazar(self, baslat, tmp_path):
        with pytest.raises(baslat.AyarHatasi) as hata:
            baslat.ayar_dosyasini_bul({"LOCALAPPDATA": str(tmp_path / "yerel")}, tmp_path / "uygulama")
        mesaj = str(hata.value)
        assert str(tmp_path / "yerel" / "TKYS" / "ayarlar.ini") in mesaj and str(tmp_path / "uygulama" / "ayarlar.ini") in mesaj


class TestOrtamKurulumu:
    def test_adres_ve_sertifika_ortam_degiskenlerine_yazilir(self, baslat, tmp_path):
        ini_yaz(tmp_path)
        ortam = {}
        baslat.ortami_hazirla(ortam, tmp_path)
        assert ortam["TKYS_API_URL"] == "https://10.0.0.5:8443"
        assert ortam["TKYS_CA_BUNDLE"] == str(tmp_path / "sertifika.pem")

    def test_ortamda_adres_varsa_ayar_dosyasina_bakilmaz(self, baslat, tmp_path):
        ortam = {"TKYS_API_URL": "http://127.0.0.1:8000"}
        baslat.ortami_hazirla(ortam, tmp_path / "yok")      # ayar dosyası olmasa da hata vermez
        assert ortam == {"TKYS_API_URL": "http://127.0.0.1:8000"}

    def test_ortamdaki_sertifika_ezilmez(self, baslat, tmp_path):
        ini_yaz(tmp_path)
        ortam = {"TKYS_CA_BUNDLE": "C:\\baska.pem"}
        baslat.ortami_hazirla(ortam, tmp_path)
        assert ortam["TKYS_CA_BUNDLE"] == "C:\\baska.pem" and ortam["TKYS_API_URL"] == "https://10.0.0.5:8443"

    def test_ayar_yoksa_hata_ve_ortam_degismez(self, baslat, tmp_path):
        ortam = {}
        with pytest.raises(baslat.AyarHatasi):
            baslat.ortami_hazirla(ortam, tmp_path)
        assert ortam == {}


class TestKonsolsuzCalisma:
    """Konsolsuz exe'de sys.stdout/sys.stderr None'dır (ilk Windows denemesinde açılışta çökme: 'sys.stderr is None')."""

    def test_none_akislar_log_dosyasina_baglanir(self, baslat, tmp_path, monkeypatch):
        monkeypatch.setattr("sys.stdout", None)
        monkeypatch.setattr("sys.stderr", None)
        baslat.konsolsuz_ortami_hazirla(tmp_path)
        import sys
        assert sys.stdout is not None and sys.stderr is not None and sys.stderr.fileno() >= 0
        print("deneme-cikti")
        sys.stdout.flush()
        assert "deneme-cikti" in (tmp_path / "istemci_konsol.log").read_text(encoding="utf-8")

    def test_var_olan_akislara_dokunulmaz(self, baslat, tmp_path, monkeypatch):
        import io, sys
        cikti, hata = io.StringIO(), io.StringIO()
        monkeypatch.setattr("sys.stdout", cikti)
        monkeypatch.setattr("sys.stderr", hata)
        baslat.konsolsuz_ortami_hazirla(tmp_path)
        assert sys.stdout is cikti and sys.stderr is hata and not (tmp_path / "istemci_konsol.log").exists()

    def test_log_klasoru_yazilamazsa_devnull_kullanilir(self, baslat, tmp_path, monkeypatch):
        dosya = tmp_path / "dosya"
        dosya.write_text("x")                                  # klasör yerine dosya: mkdir başarısız olur
        monkeypatch.setattr("sys.stdout", None)
        monkeypatch.setattr("sys.stderr", None)
        baslat.konsolsuz_ortami_hazirla(dosya / "alt")
        import sys
        assert sys.stderr is not None and sys.stderr.fileno() >= 0

    def test_istemci_modulu_akissiz_ortamda_ice_aktarilabilir(self, tmp_path):
        """Gerçek hata: akışlar None iken client.login_ekrani içe aktarılırken faulthandler.enable() çöküyordu."""
        import subprocess, sys, os
        kod = ("import sys, importlib.util as u\n"
               "sys.stdout = sys.stderr = None\n"
               f"s = u.spec_from_file_location('b', r'{PAKET / 'istemci_baslat.py'}'); m = u.module_from_spec(s); s.loader.exec_module(m)\n"
               f"m.konsolsuz_ortami_hazirla(r'{tmp_path}')\n"
               "import client.login_ekrani\n")
        ortam = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(KOK)}
        sonuc = subprocess.run([sys.executable, "-c", kod], env=ortam, capture_output=True, text=True, timeout=120)
        assert sonuc.returncode == 0, sonuc.stderr[-800:]

    def test_akissiz_ortamda_duzeltme_olmadan_ice_aktarma_calismaz(self):
        """Düzeltmenin gerekliliğinin kanıtı: akışlar None iken (düzeltme uygulanmadan) içe aktarma çöker."""
        import subprocess, sys, os
        kod = "import sys\nsys.stdout = sys.stderr = None\nimport client.login_ekrani\n"
        ortam = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(KOK)}
        sonuc = subprocess.run([sys.executable, "-c", kod], env=ortam, capture_output=True, text=True, timeout=120)
        assert sonuc.returncode != 0

    def test_main_ilk_is_olarak_akislari_hazirlar(self):
        govde = (PAKET / "istemci_baslat.py").read_text(encoding="utf-8").split("def main():", 1)[1]
        assert govde.index("konsolsuz_ortami_hazirla()") < govde.index("ortami_hazirla()")


class TestTariflerinTutarliligi:
    def test_baslatici_ana_pencereyi_login_ekraniyla_ayni_sirada_kurar(self):
        """Başlatıcı client/login_ekrani.py'deki `__main__` bloğunun kopyasıdır; bloğa yapılan eklemeler
        paket sürümünde de yapılmalı: aynı çağrılar aynı sırada olmalı."""
        kaynak = (KOK / "client" / "login_ekrani.py").read_text(encoding="utf-8")
        blok = kaynak.split('if __name__ == "__main__":', 1)[1]
        paket = (PAKET / "istemci_baslat.py").read_text(encoding="utf-8").split("def main():", 1)[1]
        cagrilar = ["gunlugu_kur()", "QApplication(sys.argv)", "turkce_ceviriyi_yukle(app)", 'app.setStyle("Fusion")',
                    "app.setStyleSheet(ACILIR_OK_STILI + KAYDIRMA_CUBUGU_STILI)", "LoginEkrani()", "pencere.show()", "app.exec()"]
        for metin in (blok, paket):
            konumlar = [metin.index(c) for c in cagrilar]
            assert konumlar == sorted(konumlar), "çağrı sırası değişmiş"

    def test_istemci_moduller_ortam_kurulduktan_sonra_ice_aktarilir(self):
        """TKYS_API_URL modül yüklenirken okunur; başlatıcının üst düzeyinde client içe aktarımı olmamalı."""
        ust = (PAKET / "istemci_baslat.py").read_text(encoding="utf-8").split("def main():", 1)[0]
        assert not re.search(r"^(from|import)\s+client", ust, re.MULTILINE)

    def test_spec_assets_klasorunu_ayni_yola_koyar(self):
        spec = (PAKET / "TKYS.spec").read_text(encoding="utf-8")
        assert '"client", "assets"' in spec and (KOK / "client" / "assets" / "tkys_travma_logo.png").is_file()

    def test_spec_sunucu_ve_veritabani_kodunu_pakete_almaz(self):
        spec = (PAKET / "TKYS.spec").read_text(encoding="utf-8")
        for ad in ("server", "database", "alembic", "psycopg2", "pytest"):
            assert f'"{ad}"' in spec

    def test_istemci_sunucu_veritabani_kodunu_ice_aktarmaz(self):
        """Spec bunları pakete almaz; istemci içe aktarırsa paket açılışta çökerdi."""
        for dosya in (KOK / "client").rglob("*.py"):
            for satir in dosya.read_text(encoding="utf-8").splitlines():
                assert not re.match(r"\s*(from|import)\s+(server|database|scripts|alembic|sqlalchemy|psycopg2|fastapi)\b", satir), (dosya, satir)

    def test_kurulum_betigi_ayarlari_ezmez_ve_surumu_disaridan_alir(self):
        iss = (PAKET / "kurulum.iss").read_text(encoding="ascii")
        assert re.search(r"ayarlar\.ini.*onlyifdoesntexist", iss) and "#error" in iss
        assert re.search(r"hazir\\sertifika\.pem", iss) and "dist\\TKYS" in iss

    def test_derleme_betigi_surumu_client_surum_py_den_okur_ve_ozel_anahtari_reddeder(self):
        ps1 = (PAKET / "istemci_paketi_olustur.ps1").read_bytes()
        assert all(bayt < 128 for bayt in ps1), "ASCII olmalı (Windows PowerShell 5.1 BOM'suz UTF-8'i bozar)"
        metin = ps1.decode("ascii")
        assert "client\\surum.py" in metin and "PRIVATE KEY" in metin and "kurulum.iss" in metin
        assert (KOK / "client" / "surum.py").is_file()

    def test_iss_dosyasi_ascii(self):
        (PAKET / "kurulum.iss").read_bytes().decode("ascii")

    def test_simge_dosyasi_gecerli_ico(self):
        veri = (PAKET / "tkys.ico").read_bytes()
        assert veri[:4] == b"\x00\x00\x01\x00"

    def test_derleme_ciktilari_git_disinda(self):
        ignore = (KOK / ".gitignore").read_text(encoding="utf-8")
        for yol in ("paketleme/build/", "paketleme/dist/", "paketleme/hazir/", "paketleme/cikti/"):
            assert yol in ignore
