"""İstemci ağ istekleri: bağlantı için en çok 3 sn beklenir (sunucu kapalıyken ekran uzun süre donmaz); oturum olayı yalnızca oturum denetiminde gider."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import patch

from client import api_yoneticisi


class Yanit:
    def __init__(self, veri, durum=200):
        self._veri, self.status_code, self.headers = veri, durum, {}
        self._tkys_oturum_reddedildi = False

    def json(self):
        return self._veri

    def raise_for_status(self):
        pass


def test_zaman_asimi_baglanti_icin_en_cok_3_saniyeye_sinirlanir():
    assert api_yoneticisi.zaman_asimini_hazirla(10) == (3, 10)
    assert api_yoneticisi.zaman_asimini_hazirla(2) == (2, 2)
    assert api_yoneticisi.zaman_asimini_hazirla((5, 20)) == (5, 20)         # çift verilmişse dokunulmaz
    with patch.object(api_yoneticisi.requests, "request", return_value=Yanit([])) as istek:
        api_yoneticisi.ham_istek("GET", "http://x/y", timeout=15)
        api_yoneticisi.ham_istek("GET", "http://x/y")
    assert [c.kwargs["timeout"] for c in istek.call_args_list] == [(3, 15), (3, api_yoneticisi.VARSAYILAN_ZAMAN_ASIMI)]


def test_ham_istek_oturum_olayi_gondermez_oturum_yanitini_isle_gonderir():
    gelen = []
    api_yoneticisi.oturum_olaylari.token_reddedildi.connect(lambda t, n: gelen.append((t, n)))
    yanit = Yanit({"detail": "Token süresi dolmuş."}, 401)
    with patch.object(api_yoneticisi.requests, "request", return_value=yanit):
        api_yoneticisi.ham_istek("GET", "http://x/y", headers={"Authorization": "Bearer abc"})
    assert gelen == []                                                      # ham istek yalnızca HTTP gönderir, oturum olayı yaymaz
    api_yoneticisi.oturum_yanitini_isle(yanit, {"Authorization": "Bearer abc"})
    assert gelen == [("abc", "sure_doldu")] and yanit._tkys_oturum_reddedildi is True
