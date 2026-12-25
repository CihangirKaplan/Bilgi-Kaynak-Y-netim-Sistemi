"""Rol & İzin matrisinde rapor izinleri bir arada durur; Danışma Masası rapor izni 'Rapor: ...' adını alır."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import importlib.util
from pathlib import Path

import client.izin_bagimliliklari as ib
import client.main_window as mw

KOK = Path(__file__).resolve().parents[2]
MIGRASYON = KOK / "database" / "migrations" / "versions" / "b7e3a1c5d842_rapor_izni_adlari.py"
TUM_KODLAR = sorted({k for kodlar in mw.IZIN_KODLARI.values() for k in kodlar} | {"DUYURU_YONET", "IZIN_TANIMLA"})


def _sonuc(kodlar):
    return ib.izin_gruplari(kodlar, mw.IZIN_MENUSU, mw.IZIN_KODLARI)


def test_bagimsiz_rapor_izinleri_listenin_sonunda_tek_blok_ve_sirali():
    sonuc = _sonuc(list(reversed(TUM_KODLAR)))                         # girdi sırası ne olursa olsun
    kodlar = [k for k, _ in sonuc]
    mevcut = [k for k in ib.RAPOR_IZIN_SIRASI if k in kodlar]
    assert ib.RAPOR_IZIN_SIRASI == ("RANDEVU_RAPORU_KENDI", "RANDEVU_RAPORU_TUMU", "OGRENCI_FAALIYET_RAPORLARI", "CIHAZ_RAPORLARI_GORUNTULE",
                                    "DANISMA_OTURUMU_GORUNTULE", "YONETIM_RAPORLARI_GORUNTULE")      # blokta olması gereken altı rapor izni
    assert mevcut == list(ib.RAPOR_IZIN_SIRASI)                            # beşi de matriste var
    assert kodlar[-len(mevcut):] == mevcut                             # en sonda, tanımlı sırayla
    assert all(dict(sonuc)[k] is None for k in mevcut)                 # bağımsız: renk grubu yok


def test_rapor_cihaz_bagimsizdir_cihaz_grubuna_karismaz_rapor_blogundadir():
    grup = dict(_sonuc(TUM_KODLAR))
    assert grup["CIHAZ_RAPORLARI_GORUNTULE"] is None                    # Cihaz uygunluğuna bağlı değil: renk grubu yok
    assert grup["CIHAZ_UYGUNLUK_GORUNTULE"] is not None and grup["CIHAZ_UYGUNLUK_GORUNTULE"] == grup["CIHAZ_EKLE"]
    assert "CIHAZ_RAPORLARI_GORUNTULE" in ib.RAPOR_IZIN_SIRASI


def test_diger_bagimsiz_izinler_rapor_blogundan_once_gelir():
    kodlar = [k for k, _ in _sonuc(TUM_KODLAR)]
    ilk_rapor = min(kodlar.index(k) for k in ib.RAPOR_IZIN_SIRASI if k in kodlar)
    for k in ("AUDIT_KAYITLARI_INCELE", "DUYURU_YONET", "DANISMA_OTURUMU_YONET"):
        if k in kodlar:
            assert kodlar.index(k) < ilk_rapor, k


def test_gruplamada_hicbir_izin_kaybolmaz_ve_tekrarlanmaz():
    assert sorted(k for k, _ in _sonuc(TUM_KODLAR)) == sorted(TUM_KODLAR)


def test_migrasyon_zinciri_ve_yalniz_kurulum_adini_degistirir():
    kaynak = MIGRASYON.read_text(encoding="utf-8")
    assert 'revision = "b7e3a1c5d842"' in kaynak and 'down_revision = "a4c8e2f61d93"' in kaynak
    yukari = kaynak.split("def upgrade")[1].split("def downgrade")[0]
    assert "'Rapor: Danışma Masası'" in yukari and "gorunen_ad IS NULL OR gorunen_ad = 'Danışma Oturumu Görüntüle'" in yukari   # yöneticinin adına dokunulmaz
    assert "izin_var" not in kaynak and "rol_izinleri" not in kaynak                                                       # yetkiler değişmez
    assert "'Danışma Oturumu Görüntüle'" in kaynak.split("def downgrade")[1]


def test_zincirde_tek_head_vardir():
    spec = importlib.util.spec_from_file_location("tek_head", KOK / "scripts" / "alembic_tek_head_kontrol.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    kod, mesaj = modul.kontrol_et()
    assert kod == 0, mesaj
