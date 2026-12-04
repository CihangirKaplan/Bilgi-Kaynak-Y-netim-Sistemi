"""Yanıt sıkıştırma: büyük liste yanıtları gzip ile gider, küçükler ve başlıklar bozulmaz; kapatma ayarı çalışır."""
import gzip
import json

import pytest
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient
from starlette.middleware.gzip import GZipMiddleware

import server.sunucu as sunucu


def mini_uygulama():
    uyg = FastAPI()
    uyg.add_middleware(GZipMiddleware, **sunucu.SIKISTIRMA_AYARLARI)

    @uyg.get("/buyuk")
    def buyuk(response: Response):
        response.headers["X-Toplam-Kayit"] = "9999"
        return [{"id": i, "ad_soyad": f"Öğrenci {i}", "faaliyet_adi": "Dış Tanıtım Görüşmesi", "tarih": "11.08.2026"} for i in range(2000)]

    @uyg.get("/kucuk")
    def kucuk():
        return {"durum": "calisiyor"}
    return uyg


def test_buyuk_yanit_gzip_ile_gider_ve_cok_kuculur():
    c = TestClient(mini_uygulama())
    sikistirilmis = c.get("/buyuk", headers={"Accept-Encoding": "gzip"})
    ham = c.get("/buyuk", headers={"Accept-Encoding": "identity"})
    assert sikistirilmis.headers["content-encoding"] == "gzip" and "content-encoding" not in ham.headers
    assert int(sikistirilmis.headers["content-length"]) * 8 < len(ham.content)             # en az 8 kat küçük
    assert sikistirilmis.json() == ham.json()                                              # içerik aynı (istemci kendiliğinden açar)


def test_kucuk_yanita_dokunulmaz_ve_ozel_baslik_korunur():
    c = TestClient(mini_uygulama())
    assert "content-encoding" not in c.get("/kucuk", headers={"Accept-Encoding": "gzip"}).headers
    assert c.get("/buyuk", headers={"Accept-Encoding": "gzip"}).headers["X-Toplam-Kayit"] == "9999"   # liste sınırı bildirimi kaybolmaz


def test_istemci_gzip_istemezse_sikistirilmaz():
    assert "content-encoding" not in TestClient(mini_uygulama()).get("/buyuk", headers={"Accept-Encoding": "identity"}).headers


def test_gercek_uygulamada_sikistirma_varsayilan_aciktir_ve_ayar_degeri_makul():
    assert GZipMiddleware in [m.cls for m in sunucu.app.user_middleware]
    assert sunucu.SIKISTIRMA_AYARLARI == {"minimum_size": 1024, "compresslevel": 5}         # 9 yerine 5: CPU maliyeti düşük, kazanç neredeyse aynı


@pytest.mark.parametrize("deger, beklenen", [(None, True), ("1", True), ("", True), ("0", False), (" 0 ", False)])
def test_kapatma_ayari(monkeypatch, deger, beklenen):
    if deger is None:
        monkeypatch.delenv("TKYS_YANIT_SIKISTIRMA", raising=False)
    else:
        monkeypatch.setenv("TKYS_YANIT_SIKISTIRMA", deger)
    assert sunucu.yanit_sikistirma_acik_mi() is beklenen
