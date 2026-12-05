"""Ana panel: oturum bittiğinde (sunucu 401 "Oturum geçersiz" döner) panel çökmez, her bölüm "yüklenemedi" der; oturum bildirimini genel oturum yönetimi gösterir."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock, patch

import pytest

import client.dashboard_ekrani as dashboard
from client.api_yoneticisi import OturumSonaErdiHatasi
from client.dashboard_ekrani import DashboardEkrani
from test_sayfa_basligi_ust_cubukta import qt_app  # noqa: F401


def _pano(**kw):
    p = DashboardEkrani("http://x", "T", **kw)
    p.zamanlayici.stop()
    return p


def _oturum_bitti_yaniti():
    """Sunucunun 401 + "Oturum geçersiz" cevabı; istemci bunu oturum hatası olarak işaretler (`_tkys_oturum_reddedildi`)."""
    y = MagicMock(status_code=401, _tkys_oturum_reddedildi=True)
    y.json.return_value = {"detail": "Oturum geçersiz. Yeniden giriş yapınız."}
    return y


@pytest.mark.parametrize("kw", [
    {},
    {"cihaz_ozeti": True},
    {"cihaz_ozeti": True, "rezervasyon_paneli": True, "etkinlik_paneli": True, "duyuru_yonetebilir": True},
])
def test_oturum_bitince_hicbir_yukleyici_cokmez(qt_app, kw):
    """Eskiden `_getir` None döndürüp `self.ozet.get(...)` / `len(None)` ile "Beklenmeyen hata" penceresine yol açıyordu."""
    p = _pano(**kw)
    with patch.object(dashboard, "oturum_kontrollu_istek", return_value=_oturum_bitti_yaniti()):
        p.verileri_yukle()
        p.yenile()


def test_getir_oturum_bitince_none_degil_oturum_hatasi_firlatir(qt_app):
    p = _pano()
    p._ag_yok = False                           # oluşturulurken sahte adrese bağlanılamadığı için işaretlenmişti
    with patch.object(dashboard, "oturum_kontrollu_istek", return_value=_oturum_bitti_yaniti()):
        with pytest.raises(OturumSonaErdiHatasi):
            p._getir("/api/dashboard/ozet")


def test_ozet_yukle_none_gelse_bile_kartlara_dokunmaz(qt_app):
    p = _pano(cihaz_ozeti=True)
    anahtarlar = ("aktif_cihaz", "bakimdaki_cihaz", "kalibrasyondaki_cihaz", "arizali_cihaz")
    onceki = [p.kartlar[k][0].text() for k in anahtarlar]
    with patch.object(DashboardEkrani, "_getir", return_value=None):
        p._ozet_yukle()
    assert [p.kartlar[k][0].text() for k in anahtarlar] == onceki
