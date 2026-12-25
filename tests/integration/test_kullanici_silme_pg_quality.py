"""Gerçek PostgreSQL: hiçbir kaydı olmayan PASİF hesap silinebilir; kaydı olan, aktif, ADMIN ve kendi hesabı silinemez.

CI'daki "PostgreSQL Entegrasyon Testleri" işinde (alembic upgrade head sonrası) çalışır; gerçek kayıt oluşturur, sonunda temizler.
"""
import os
from uuid import uuid4

import psycopg2
import pytest
from fastapi.testclient import TestClient

from server.sunucu import VT_AYARLARI, app, mevcut_kullanici_id


def _dogru_veritabani(cursor):
    assert os.getenv("TKYS_PG_TEST_ONAY") == "EVET"
    assert VT_AYARLARI["dbname"] == "crkys_alembic_test"
    cursor.execute("SELECT current_database()")
    assert cursor.fetchone()[0] == "crkys_alembic_test"


def _kullanici(cursor, ad, rol, aktif=True):
    cursor.execute(
        "INSERT INTO kullanicilar (kullanici_adi, parola_hash, rol_id, aktif_mi) "
        "VALUES (%s, 'x', (SELECT rol_id FROM roller WHERE rol_adi = %s), %s) RETURNING kullanici_id", (ad, rol, aktif))
    return cursor.fetchone()[0]


@pytest.fixture
def ortam():
    etiket = uuid4().hex[:10]
    conn = psycopg2.connect(**VT_AYARLARI)
    conn.autocommit = True
    c = conn.cursor()
    _dogru_veritabani(c)
    admin = _kullanici(c, f"ks_a_{etiket}", "ADMIN")
    olusturulan = [admin]
    c.execute("SELECT 1")
    app.dependency_overrides[mevcut_kullanici_id] = lambda: admin
    try:
        yield c, admin, etiket, olusturulan, TestClient(app)
    finally:
        app.dependency_overrides.pop(mevcut_kullanici_id, None)
        c.execute("DELETE FROM ogrenciler WHERE kullanici_id = ANY(%s)", (olusturulan,))
        c.execute("DELETE FROM denetim_kayitlari WHERE kullanici_id = ANY(%s) OR (hedef_tablo IN ('kullanicilar', 'ogrenciler') AND hedef_kayit_id = ANY(%s))",
                  (olusturulan, olusturulan))
        c.execute("DELETE FROM kullanicilar WHERE kullanici_id = ANY(%s)", (olusturulan,))
        conn.close()


def _var_mi(c, kullanici_id):
    c.execute("SELECT 1 FROM kullanicilar WHERE kullanici_id = %s", (kullanici_id,))
    return c.fetchone() is not None


def test_kaydi_olmayan_pasif_hesap_silinir_aktif_olan_silinmez(ortam):
    c, admin, etiket, olusturulan, istemci = ortam
    hedef = _kullanici(c, f"ks_t_{etiket}", "MEMUR", aktif=True)
    olusturulan.append(hedef)

    yanit = istemci.delete(f"/api/kullanicilar/{hedef}")
    assert yanit.status_code == 409 and "pasife alın" in yanit.json()["detail"] and _var_mi(c, hedef)

    c.execute("UPDATE kullanicilar SET aktif_mi = FALSE WHERE kullanici_id = %s", (hedef,))
    yanit = istemci.delete(f"/api/kullanicilar/{hedef}")
    assert yanit.status_code == 200 and not _var_mi(c, hedef)

    # silme denetim kaydına yazılır, kullanıcı adı ve parola özeti yazılmaz
    c.execute("SELECT ayrinti::text FROM denetim_kayitlari WHERE olay_turu = 'DELETE' AND hedef_tablo = 'kullanicilar' AND hedef_kayit_id = %s", (hedef,))
    ayrinti = c.fetchone()[0]
    assert "parola_hash" not in ayrinti.split("maskelenen_alanlar")[0] and f"ks_t_{etiket}" not in ayrinti.split("maskelenen_alanlar")[0]


def test_kaydi_olan_hesap_silinmez(ortam):
    c, admin, etiket, olusturulan, istemci = ortam
    hedef = _kullanici(c, f"ks_k_{etiket}", "MEMUR", aktif=False)
    olusturulan.append(hedef)
    c.execute("INSERT INTO denetim_kayitlari (kullanici_id, olay_turu, hedef_tablo, hedef_kayit_id) VALUES (%s, 'LOGIN', 'kullanicilar', %s)", (hedef, hedef))
    yanit = istemci.delete(f"/api/kullanicilar/{hedef}")
    assert yanit.status_code == 409 and "geçmiş kayıtları var" in yanit.json()["detail"]
    assert _var_mi(c, hedef)


def test_admin_ve_kendi_hesabi_silinemez(ortam):
    c, admin, etiket, olusturulan, istemci = ortam
    assert istemci.delete(f"/api/kullanicilar/{admin}").status_code == 403
    baska_admin = _kullanici(c, f"ks_b_{etiket}", "ADMIN", aktif=False)
    olusturulan.append(baska_admin)
    yanit = istemci.delete(f"/api/kullanicilar/{baska_admin}")
    assert yanit.status_code == 403 and _var_mi(c, baska_admin)
    assert istemci.delete("/api/kullanicilar/999999999").status_code == 404


def test_danisma_ogrencisi_hesabi_ogrenci_kaydiyla_birlikte_silinir(ortam):
    c, admin, etiket, olusturulan, istemci = ortam
    hedef = _kullanici(c, f"ks_o_{etiket}", "DANISMA_OGRENCISI", aktif=False)
    olusturulan.append(hedef)
    c.execute("INSERT INTO ogrenciler (kullanici_id, ad_soyad, ogrenci_numarasi, tur, aktif_mi) VALUES (%s, %s, %s, 'DANISMA_MASASI', FALSE)",
              (hedef, f"Deneme {etiket}", f"KS{etiket}"))
    yanit = istemci.delete(f"/api/kullanicilar/{hedef}")
    assert yanit.status_code == 200
    c.execute("SELECT 1 FROM ogrenciler WHERE kullanici_id = %s", (hedef,))
    assert c.fetchone() is None and not _var_mi(c, hedef)


# ---- kullanıcı adı düzeltme (PATCH /api/kullanicilar/{id}/kullanici-adi) ----
def _ad(c, kullanici_id):
    c.execute("SELECT kullanici_adi FROM kullanicilar WHERE kullanici_id = %s", (kullanici_id,))
    return c.fetchone()[0]


def test_kullanici_adi_duzeltilir_parola_ve_kimlik_ayni_kalir_denetime_adlar_yazilmaz(ortam):
    c, admin, etiket, olusturulan, istemci = ortam
    hedef = _kullanici(c, f"ks_e_{etiket}", "MEMUR")
    olusturulan.append(hedef)
    yeni = f"Düzeltilmiş Ad {etiket}"
    yanit = istemci.patch(f"/api/kullanicilar/{hedef}/kullanici-adi", json={"kullanici_adi": f"  {yeni} "})
    assert yanit.status_code == 200 and yanit.json()["degisti"] is True and _ad(c, hedef) == yeni
    c.execute("SELECT parola_hash FROM kullanicilar WHERE kullanici_id = %s", (hedef,))
    assert c.fetchone()[0] == "x"
    c.execute("SELECT ayrinti::text FROM denetim_kayitlari WHERE olay_turu = 'UPDATE' AND hedef_tablo = 'kullanicilar' AND hedef_kayit_id = %s", (hedef,))
    ayrinti = c.fetchone()[0]
    assert "kullanici_adi_degisti" in ayrinti and etiket not in ayrinti
    # aynı ad tekrar gönderilirse değişiklik yok
    assert istemci.patch(f"/api/kullanicilar/{hedef}/kullanici-adi", json={"kullanici_adi": yeni}).json()["degisti"] is False


def test_baska_hesapla_ayni_iskelete_sahip_ad_reddedilir_kendi_harf_duzeltmesi_serbest(ortam):
    c, admin, etiket, olusturulan, istemci = ortam
    a = _kullanici(c, f"ks_x_{etiket}", "MEMUR")
    b = _kullanici(c, f"ks_y_{etiket}", "MEMUR")
    olusturulan += [a, b]
    yanit = istemci.patch(f"/api/kullanicilar/{b}/kullanici-adi", json={"kullanici_adi": f"KS_X_{etiket}".upper()})
    assert yanit.status_code == 409 and _ad(c, b) == f"ks_y_{etiket}"
    # kendi adının harf biçimini düzeltmek çakışma sayılmaz
    assert istemci.patch(f"/api/kullanicilar/{b}/kullanici-adi", json={"kullanici_adi": f"KS_Y_{etiket}"}).status_code == 200
    assert _ad(c, b) == f"KS_Y_{etiket}"


def test_gecersiz_ad_admin_ve_kendi_hesabi_ad_degistirilemez(ortam):
    c, admin, etiket, olusturulan, istemci = ortam
    hedef = _kullanici(c, f"ks_z_{etiket}", "MEMUR")
    olusturulan.append(hedef)
    for kotu in ("ab", " ", "a  b", "ад мин"):
        assert istemci.patch(f"/api/kullanicilar/{hedef}/kullanici-adi", json={"kullanici_adi": kotu}).status_code == 422
    baska_admin = _kullanici(c, f"ks_w_{etiket}", "ADMIN")
    olusturulan.append(baska_admin)
    assert istemci.patch(f"/api/kullanicilar/{baska_admin}/kullanici-adi", json={"kullanici_adi": "yenisim"}).status_code == 403
    assert istemci.patch(f"/api/kullanicilar/{admin}/kullanici-adi", json={"kullanici_adi": "yenisim"}).status_code == 403
    assert istemci.patch("/api/kullanicilar/999999999/kullanici-adi", json={"kullanici_adi": "yenisim"}).status_code == 404
    assert _ad(c, hedef) == f"ks_z_{etiket}"
