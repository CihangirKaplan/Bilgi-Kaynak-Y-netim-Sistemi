"""scripts/canli_performans_olcumu.py: salt okunur ölçüm (yalnızca GET), sızıntısız çıktı, sınır kararları ve sertifikanın her istekte verilmesi."""
import importlib.util
import pathlib
from unittest.mock import MagicMock

import pytest
import requests

YOL = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "canli_performans_olcumu.py"
ozellik = importlib.util.spec_from_file_location("canli_performans_olcumu", YOL)
betik = importlib.util.module_from_spec(ozellik)
ozellik.loader.exec_module(betik)

GIZLI_TOKEN = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.GizliImza"
GIZLI_PAROLA = "Cok-Gizli-Parola-2026!"


class SahteOturum:
    """Sunucu gibi davranır; her çağrıyı kaydeder. `kod` ile tüm yanıtların durumu seçilir."""
    cagrilar = []

    def __init__(self, kod=200):
        self.kod = kod

    def get(self, url, **kw):
        SahteOturum.cagrilar.append(("GET", url))
        y = MagicMock(status_code=self.kod, content=b"x" * 2048, headers={"content-length": "2048", "content-encoding": "gzip"})
        return y


@pytest.fixture(autouse=True)
def hazirla(monkeypatch):
    SahteOturum.cagrilar = []
    saat = [1000.0]

    def sahte_saat():
        saat[0] += 0.5                                                       # her okumada yarım saniye ilerler: yük adımı gerçek süreyi beklemez
        return saat[0]
    monkeypatch.setattr(betik.time, "sleep", lambda _s: None)               # düşünme süreleri testi bekletmesin
    monkeypatch.setattr(betik.time, "time", sahte_saat)
    monkeypatch.setattr(betik, "giris_yap", lambda *a: GIZLI_TOKEN)
    monkeypatch.setenv("TKYS_OLCUM_PAROLA", GIZLI_PAROLA)


def calistir(monkeypatch, tmp_path, kod=200, ek=()):
    monkeypatch.setattr(betik, "oturum_olustur", lambda *a: SahteOturum(kod))
    kanit = tmp_path / "kanit.txt"
    cikis = betik.main(["--adres", "https://s:8443", "--hesap", "admin", "--istemci", "2", "--sure", "5", "--tekrar", "2", "--kanit", str(kanit), *ek])
    return cikis, kanit.read_text(encoding="utf-8")


def test_yuzdelik_sinirlari():
    assert betik.yuzdelik([], 0.95) == 0.0
    assert betik.yuzdelik([7], 0.99) == 7
    assert betik.yuzdelik(list(range(1, 101)), 0.95) == 95 and betik.yuzdelik(list(range(1, 101)), 0.99) == 99


def test_tum_yol_sablonlari_tarihle_dolar_ve_yalniz_api_yollaridir():
    tarih = betik.tarihler()
    sablonlar = [s for _, s in betik.TEK_UCLAR] + [s for ekran in betik.EKRANLAR for s in ekran]
    for sablon in sablonlar:
        yol = betik.yolu_doldur(sablon, tarih)
        assert yol.startswith("/api/") and "{" not in yol, sablon
    assert tarih["ay_once"] < tarih["bugun"] < tarih["hafta_sonra"]


def test_hicbir_yol_veri_degistiren_uc_degildir():
    """Araç salt okunurdur: ölçülen yollarda yazma/silme eylemi (iptal, sil, olustur...) bulunmamalı."""
    for sablon in [s for _, s in betik.TEK_UCLAR] + [s for ekran in betik.EKRANLAR for s in ekran]:
        assert not any(k in sablon for k in ("/iptal", "/sil", "/olustur", "/baslat", "/bitir", "/onayla", "/parola-sifirla"))


def test_yalniz_get_istegi_atilir_ve_cikti_parola_token_icermez(monkeypatch, tmp_path, capsys):
    cikis, kanit = calistir(monkeypatch, tmp_path)
    ekran = capsys.readouterr().out
    assert cikis == 0 and SahteOturum.cagrilar and {m for m, _ in SahteOturum.cagrilar} == {"GET"}
    for metin in (kanit, ekran):
        assert GIZLI_TOKEN not in metin and GIZLI_PAROLA not in metin and "Bearer" not in metin
    assert "SONUÇ: İYİ" in kanit and "gzip" in kanit and "yalnızca GET istekleri" in kanit


def test_hata_varsa_cikis_kodu_bir(monkeypatch, tmp_path):
    cikis, kanit = calistir(monkeypatch, tmp_path, kod=500)
    assert cikis == 1 and "HATA VAR" in kanit


def test_yetkisiz_uclar_yetki_yok_yazilir_istatistige_katilmaz(monkeypatch, tmp_path):
    cikis, kanit = calistir(monkeypatch, tmp_path, kod=403)
    assert "YETKİ YOK" in kanit and "hata: " in kanit
    assert cikis == 1                                                                # yük adımında 403 hata sayılır: hesabın yetkisi yetersiz


@pytest.mark.parametrize("p95, hata, beklenen_cumle, gecti", [
    (120, 0, "SONUÇ: İYİ", True), (700, 0, "KABUL EDİLEBİLİR", True), (1500, 0, "YAVAŞ", False), (50, 3, "HATA VAR", False)])
def test_yuk_ozeti_karari(p95, hata, beklenen_cumle, gecti):
    cikti = betik.Cikti(None)
    yazilan = []
    cikti.yaz = lambda m="": yazilan.append(m)
    sonuc, _ = betik.yuk_ozeti([10.0] * 50 + [float(p95)] * 50, hata, 100, 10.0, 5, cikti)
    assert sonuc is gecti and any(beklenen_cumle in s for s in yazilan)


@pytest.mark.parametrize("arguman", [["--istemci", "0"], ["--istemci", "500"], ["--sure", "1"], ["--tekrar", "0"]])
def test_gecersiz_degerler_kullanim_hatasi_verir(arguman):
    assert betik.main(["--adres", "https://s:8443", "--hesap", "admin", *arguman]) == 2


def test_adres_yoksa_kullanim_hatasi(monkeypatch):
    monkeypatch.delenv("TKYS_API_URL", raising=False)
    assert betik.main(["--hesap", "admin"]) == 2


def test_giris_basarisizsa_cikis_kodu_iki(monkeypatch, tmp_path):
    def reddet(*a):
        raise RuntimeError("giriş başarısız (HTTP 401)")
    monkeypatch.setattr(betik, "giris_yap", reddet)
    assert betik.main(["--adres", "https://s:8443", "--hesap", "admin", "--kanit", str(tmp_path / "k.txt")]) == 2


def test_sertifika_her_istekte_acikca_verilir_ortam_degiskeni_ezmez(monkeypatch):
    """requests, REQUESTS_CA_BUNDLE'ı oturum ayarının üstüne yazar; bu yüzden sertifika her istekte `verify` olarak geçmeli (canlı denemede yaşanan hata)."""
    gorulen = {}

    def sahte_istek(self, method, url, **kw):
        gorulen.update(kw)
        return MagicMock(status_code=200)
    monkeypatch.setattr(requests.Session, "request", sahte_istek)
    betik.Oturum("C:\\TKYS\\sertifika\\sertifika.pem").get("https://s:8443/api/saglik")
    assert gorulen["verify"] == "C:\\TKYS\\sertifika\\sertifika.pem"
    gorulen.clear()
    betik.Oturum(None).get("https://s:8443/api/saglik")
    assert "verify" not in gorulen                                                         # sertifika verilmediyse varsayılan davranış
