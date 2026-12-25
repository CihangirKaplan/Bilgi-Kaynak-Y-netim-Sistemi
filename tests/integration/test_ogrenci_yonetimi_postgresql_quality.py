
"""TKYS Öğrenci Yönetimi - PostgreSQL salt okunur entegrasyon testleri."""

import uuid
from datetime import date

import psycopg2
import pytest

from server.sunucu import (
    VT_AYARLARI,
    ogrenciler_yonetim_listesi,
    ogrenci_puan_detayi,
)


@pytest.fixture
def pg_conn():
    assert VT_AYARLARI["dbname"] == "crkys_alembic_test"

    conn = psycopg2.connect(**VT_AYARLARI)

    try:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute("SELECT current_database()")
            assert cur.fetchone()[0] == "crkys_alembic_test"

        yield conn

    finally:
        conn.rollback()
        conn.close()


def test_ogrenci_listesi_pg_ile_uyumlu(pg_conn):
    with pg_conn.cursor() as cur:
        cur.execute("""
            SELECT ogrenci_id, ogrenci_numarasi, tur::text
            FROM ogrenciler
            ORDER BY ogrenci_id
        """)
        beklenen = cur.fetchall()

    sonuc = ogrenciler_yonetim_listesi(yetkili_id=1)

    gercek = sorted(
        (
            o["ogrenci_id"],
            o["ogrenci_numarasi"],
            o["tur"],
        )
        for o in sonuc
    )

    assert gercek == beklenen


@pytest.fixture
def puanli_ogrenci():
    """Faaliyeti olan geçici bir öğrenci oluşturur (veritabanı boş olsa da test atlanmaz) ve işi bitince siler."""
    assert VT_AYARLARI["dbname"] == "crkys_alembic_test"
    conn = psycopg2.connect(**VT_AYARLARI)
    conn.autocommit = True
    cur = conn.cursor()
    etiket = uuid.uuid4().hex[:8]
    olusan = {}
    try:
        cur.execute("""
            INSERT INTO ogrenciler (ad_soyad, ogrenci_numarasi, tur)
            VALUES (%s, %s, 'GONULLU') RETURNING ogrenci_id
        """, (f"QA Puan {etiket}", f"QP{etiket}"))
        olusan["ogrenci"] = cur.fetchone()[0]
        cur.execute("INSERT INTO faaliyetler (faaliyet_adi, puan, aktif_mi) VALUES (%s, 7, TRUE) RETURNING faaliyet_id", (f"QA_PUAN_{etiket}",))
        olusan["faaliyet"] = cur.fetchone()[0]
        cur.execute("SELECT birim_id FROM faaliyet_birimleri ORDER BY birim_id LIMIT 1")
        birim = cur.fetchone()
        if birim is None:
            cur.execute("INSERT INTO faaliyet_birimleri (birim_adi) VALUES (%s) RETURNING birim_id", (f"QA_BIRIM_{etiket}",))
            birim = cur.fetchone()
            olusan["birim"] = birim[0]
        cur.execute("""
            INSERT INTO ogrenci_faaliyet_takip (ogrenci_id, faaliyet_id, birim_id, adet, faaliyet_tarihi, kayit_puani)
            VALUES (%s, %s, %s, 3, CURRENT_DATE, 7)
        """, (olusan["ogrenci"], olusan["faaliyet"], birim[0]))
        yield olusan["ogrenci"]
    finally:
        if "ogrenci" in olusan:
            cur.execute("DELETE FROM ogrenci_faaliyet_takip WHERE ogrenci_id = %s", (olusan["ogrenci"],))
            cur.execute("DELETE FROM ogrenciler WHERE ogrenci_id = %s", (olusan["ogrenci"],))
        if "faaliyet" in olusan:
            cur.execute("DELETE FROM faaliyetler WHERE faaliyet_id = %s", (olusan["faaliyet"],))
        if "birim" in olusan:
            cur.execute("DELETE FROM faaliyet_birimleri WHERE birim_id = %s", (olusan["birim"],))
        conn.close()


def test_ogrenci_puanlari_pg_ile_uyumlu(pg_conn, puanli_ogrenci):
    ogrenci_id = puanli_ogrenci
    with pg_conn.cursor() as cur:
        cur.execute("""
            SELECT COALESCE(SUM(t.adet * t.kayit_puani), 0)
            FROM ogrenci_faaliyet_takip t
            JOIN faaliyetler f
                ON f.faaliyet_id = t.faaliyet_id
            WHERE t.ogrenci_id = %s
              AND t.faaliyet_tarihi BETWEEN %s AND %s
        """, (
            ogrenci_id,
            date(2000, 1, 1),
            date(2100, 1, 1),
        ))

        beklenen_puan = float(cur.fetchone()[0])

    sonuc = ogrenci_puan_detayi(
        ogrenci_id=ogrenci_id,
        baslangic=date(2000, 1, 1),
        bitis=date(2100, 1, 1),
        yetkili_id=1,
    )

    assert beklenen_puan == 21.0                      # 3 adet x 7 puan: gerçekten puanı olan veriyle sınanır
    assert sonuc["toplam_puan"] == beklenen_puan


def test_erteleme_gecmisi_tablosu_mevcut(pg_conn):
    with pg_conn.cursor() as cur:
        cur.execute("""
            SELECT to_regclass(
                'public.ogrenci_kayit_erteleme_gecmisi'
            )
        """)

        assert cur.fetchone()[0] is not None


# ------------------------------------------------------------
# Öğrenci Yönetimi - transaction entegrasyon testleri
# ------------------------------------------------------------

from datetime import datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException

import server.sunucu as sunucu
from server import ogrenci_api                         # öğrenci uçları server/ogrenci_api.py'ye taşındı


@pytest.fixture
def gecici_gonullu():
    """Yalnızca test veritabanında geçici öğrenci oluşturur: 2015'ten beri pasif (saklama süresi dolmuş) Gönüllü öğrenci."""

    assert VT_AYARLARI["dbname"] == "crkys_alembic_test"

    numara = "QA" + uuid4().hex[:12]
    conn = psycopg2.connect(**VT_AYARLARI)
    ogrenci_id = None

    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO ogrenciler
                    (ad_soyad, ogrenci_numarasi, tur,
                     aktif_mi, olusturulma_tarihi)
                VALUES (%s, %s, 'GONULLU', FALSE, %s)
                RETURNING ogrenci_id
            """, (
                "QA Geçici Öğrenci",
                numara,
                datetime(2015, 1, 1),
            ))

            ogrenci_id = cur.fetchone()[0]

            # Tetikleyici pasif eklenen öğrencinin pasife alınma tarihini "şimdi" yazar; süresi dolmuş durumu için geriye alınır.
            cur.execute(
                "UPDATE ogrenciler SET pasife_alinma_tarihi = %s WHERE ogrenci_id = %s",
                (datetime(2020, 1, 1), ogrenci_id),
            )

        conn.commit()

        yield ogrenci_id

    finally:
        conn.rollback()

        try:
            if ogrenci_id is not None:
                with conn.cursor() as cur:
                    cur.execute("""
                        SELECT erteleme_id
                        FROM ogrenci_kayit_erteleme_gecmisi
                        WHERE ogrenci_id = %s
                    """, (ogrenci_id,))

                    erteleme_ids = [
                        row[0] for row in cur.fetchall()
                    ]

                    if erteleme_ids:
                        cur.execute("""
                            DELETE FROM denetim_kayitlari
                            WHERE hedef_tablo =
                                'ogrenci_kayit_erteleme_gecmisi'
                              AND hedef_kayit_id = ANY(%s)
                        """, (erteleme_ids,))

                    cur.execute("""
                        DELETE FROM denetim_kayitlari
                        WHERE hedef_tablo = 'ogrenciler'
                          AND hedef_kayit_id = %s
                    """, (ogrenci_id,))

                    cur.execute("""
                        DELETE FROM ogrenci_kayit_erteleme_gecmisi
                        WHERE ogrenci_id = %s
                    """, (ogrenci_id,))

                    cur.execute("""
                        DELETE FROM ogrenciler
                        WHERE ogrenci_id = %s
                    """, (ogrenci_id,))

                conn.commit()

        finally:
            conn.close()


def test_erteleme_ve_audit_birlikte_kaydedilir(gecici_gonullu):
    ogrenci_id = gecici_gonullu
    yeni_tarih = date.today() + timedelta(days=30)

    sonuc = sunucu.ogrenci_silme_ertele(
        ogrenci_id=ogrenci_id,
        veri=sunucu.OgrenciErteleModeli(
            yeni_uyari_tarihi=yeni_tarih
        ),
        yetkili_id=None,
    )

    assert sonuc["ogrenci_id"] == ogrenci_id

    conn = psycopg2.connect(**VT_AYARLARI)

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT erteleme_id, yeni_uyari_tarihi
                FROM ogrenci_kayit_erteleme_gecmisi
                WHERE ogrenci_id = %s
                ORDER BY erteleme_id DESC
                LIMIT 1
            """, (ogrenci_id,))

            erteleme_id, kayitli_tarih = cur.fetchone()

            assert kayitli_tarih == yeni_tarih

            cur.execute("""
                SELECT COUNT(*)
                FROM denetim_kayitlari
                WHERE hedef_tablo =
                    'ogrenci_kayit_erteleme_gecmisi'
                  AND hedef_kayit_id = %s
                  AND olay_turu = 'CREATE'
            """, (erteleme_id,))

            assert cur.fetchone()[0] == 1

    finally:
        conn.rollback()
        conn.close()


def test_erteleme_audit_hatasinda_rollback(gecici_gonullu):
    ogrenci_id = gecici_gonullu

    gercek_audit = sunucu.denetim_kaydi_olustur

    def audit_ve_hata(*args, **kwargs):
        assert kwargs.get("mevcut_cursor") is not None
        gercek_audit(*args, **kwargs)
        raise RuntimeError("QA_ERTELEME_ROLLBACK")

    with patch.object(
        ogrenci_api,
        "denetim_kaydi_olustur",
        side_effect=audit_ve_hata,
    ):
        with pytest.raises(HTTPException) as hata:
            sunucu.ogrenci_silme_ertele(
                ogrenci_id=ogrenci_id,
                veri=sunucu.OgrenciErteleModeli(
                    yeni_uyari_tarihi=(
                        date.today() + timedelta(days=30)
                    )
                ),
                yetkili_id=None,
            )

    assert hata.value.status_code == 500

    conn = psycopg2.connect(**VT_AYARLARI)

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*)
                FROM ogrenci_kayit_erteleme_gecmisi
                WHERE ogrenci_id = %s
            """, (ogrenci_id,))

            assert cur.fetchone()[0] == 0

    finally:
        conn.rollback()
        conn.close()


def test_ertelenen_ogrenci_silinemez(gecici_gonullu):
    ogrenci_id = gecici_gonullu

    sunucu.ogrenci_silme_ertele(
        ogrenci_id=ogrenci_id,
        veri=sunucu.OgrenciErteleModeli(
            yeni_uyari_tarihi=(
                date.today() + timedelta(days=30)
            )
        ),
        yetkili_id=None,
    )

    with pytest.raises(HTTPException) as hata:
        sunucu.ogrenci_saklama_suresi_sil(
            ogrenci_id=ogrenci_id,
            veri=sunucu.OgrenciSilOnayModeli(
                onayla=True
            ),
            yetkili_id=None,
        )

    assert hata.value.status_code == 409


def test_iki_yildir_pasif_gonullu_guvenle_silinir(gecici_gonullu):
    ogrenci_id = gecici_gonullu

    sonuc = sunucu.ogrenci_saklama_suresi_sil(
        ogrenci_id=ogrenci_id,
        veri=sunucu.OgrenciSilOnayModeli(
            onayla=True
        ),
        yetkili_id=None,
    )

    assert sonuc["durum"] == "silindi"

    conn = psycopg2.connect(**VT_AYARLARI)

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*)
                FROM ogrenciler
                WHERE ogrenci_id = %s
            """, (ogrenci_id,))

            assert cur.fetchone()[0] == 0

            cur.execute("""
                SELECT COUNT(*)
                FROM denetim_kayitlari
                WHERE hedef_tablo = 'ogrenciler'
                  AND hedef_kayit_id = %s
                  AND olay_turu = 'DELETE'
            """, (ogrenci_id,))

            assert cur.fetchone()[0] == 1

    finally:
        conn.rollback()
        conn.close()



def test_silinen_ogrencinin_erteleme_gecmisi_de_imha_edilir(gecici_gonullu):
    """Erteleme geçmişi öğrenci numarasını taşır; öğrenciyle birlikte silinmezse kimlik bilgisi geride kalırdı."""
    ogrenci_id = gecici_gonullu
    conn = psycopg2.connect(**VT_AYARLARI)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT ogrenci_numarasi FROM ogrenciler WHERE ogrenci_id = %s", (ogrenci_id,))
            numara = cur.fetchone()[0]
            cur.execute("""
                INSERT INTO ogrenci_kayit_erteleme_gecmisi (ogrenci_id, ogrenci_numarasi, yeni_uyari_tarihi)
                VALUES (%s, %s, CURRENT_DATE - 1)
            """, (ogrenci_id, numara))
        conn.commit()

        sunucu.ogrenci_saklama_suresi_sil(ogrenci_id=ogrenci_id, veri=sunucu.OgrenciSilOnayModeli(onayla=True), yetkili_id=None)

        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM ogrenci_kayit_erteleme_gecmisi WHERE ogrenci_numarasi = %s", (numara,))
            assert cur.fetchone()[0] == 0
            cur.execute("""
                SELECT ayrinti->>'silinen_erteleme_kaydi_sayisi' FROM denetim_kayitlari
                WHERE hedef_tablo = 'ogrenciler' AND hedef_kayit_id = %s AND olay_turu = 'DELETE'
            """, (ogrenci_id,))
            assert cur.fetchone()[0] == "1"
    finally:
        conn.rollback()
        conn.close()


def faaliyet_kaydi_olustur(ogrenci_id):
    """Geçici öğrenciye yalnızca test DB'sinde faaliyet ekle."""
    conn = psycopg2.connect(**VT_AYARLARI)

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT f.faaliyet_id, b.birim_id
                FROM faaliyetler f
                CROSS JOIN faaliyet_birimleri b
                ORDER BY f.faaliyet_id, b.birim_id
                LIMIT 1
            """)

            kayit = cur.fetchone()
            if kayit is None:
                pytest.skip("Faaliyet veya birim bulunmuyor.")

            faaliyet_id, birim_id = kayit

            cur.execute("""
                INSERT INTO ogrenci_faaliyet_takip
                    (ogrenci_id, faaliyet_id, birim_id,
                     adet, faaliyet_tarihi, kayit_puani)
                SELECT %s, f.faaliyet_id, %s,
                       3, CURRENT_DATE, f.puan
                FROM faaliyetler AS f
                WHERE f.faaliyet_id = %s
                RETURNING takip_id
            """, (
                ogrenci_id,
                birim_id,
                faaliyet_id
            ))

            takip_id = cur.fetchone()[0]

        conn.commit()
        return takip_id, faaliyet_id

    finally:
        conn.close()


def faaliyet_sayisi(ogrenci_id):
    conn = psycopg2.connect(**VT_AYARLARI)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*)
                FROM ogrenci_faaliyet_takip
                WHERE ogrenci_id = %s
            """, (ogrenci_id,))
            return cur.fetchone()[0]
    finally:
        conn.rollback()
        conn.close()


def test_faaliyetli_gonullu_faaliyetleriyle_silinir(gecici_gonullu):
    ogrenci_id = gecici_gonullu
    _, faaliyet_id = faaliyet_kaydi_olustur(ogrenci_id)

    try:
        assert faaliyet_sayisi(ogrenci_id) == 1

        sonuc = sunucu.ogrenci_saklama_suresi_sil(
            ogrenci_id=ogrenci_id,
            veri=sunucu.OgrenciSilOnayModeli(onayla=True),
            yetkili_id=None,
        )

        assert sonuc["durum"] == "silindi"
        assert faaliyet_sayisi(ogrenci_id) == 0

        conn = psycopg2.connect(**VT_AYARLARI)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COUNT(*) FROM ogrenciler WHERE ogrenci_id = %s",
                    (ogrenci_id,)
                )
                assert cur.fetchone()[0] == 0

                # Ortak faaliyet tanımı silinmemeli
                cur.execute(
                    "SELECT COUNT(*) FROM faaliyetler WHERE faaliyet_id = %s",
                    (faaliyet_id,)
                )
                assert cur.fetchone()[0] == 1

                cur.execute("""
                    SELECT COUNT(*)
                    FROM denetim_kayitlari
                    WHERE hedef_tablo = 'ogrenciler'
                      AND hedef_kayit_id = %s
                      AND olay_turu = 'DELETE'
                """, (ogrenci_id,))
                assert cur.fetchone()[0] == 1
        finally:
            conn.rollback()
            conn.close()

    finally:
        # Test bir noktada başarısız olursa fixture temizleyebilsin
        conn = psycopg2.connect(**VT_AYARLARI)
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM ogrenci_faaliyet_takip
                    WHERE ogrenci_id = %s
                """, (ogrenci_id,))
            conn.commit()
        finally:
            conn.close()


def test_faaliyet_silme_audit_hatasinda_rollback(gecici_gonullu):
    ogrenci_id = gecici_gonullu
    faaliyet_kaydi_olustur(ogrenci_id)

    try:
        gercek_audit = sunucu.denetim_kaydi_olustur

        def audit_ve_hata(*args, **kwargs):
            gercek_audit(*args, **kwargs)
            raise RuntimeError("QA_FAALIYET_ROLLBACK")

        with patch.object(
            ogrenci_api,
            "denetim_kaydi_olustur",
            side_effect=audit_ve_hata,
        ):
            with pytest.raises(HTTPException) as hata:
                sunucu.ogrenci_saklama_suresi_sil(
                    ogrenci_id=ogrenci_id,
                    veri=sunucu.OgrenciSilOnayModeli(onayla=True),
                    yetkili_id=None,
                )

        assert hata.value.status_code == 500

        # Öğrenci de faaliyeti de geri gelmiş olmalı
        assert faaliyet_sayisi(ogrenci_id) == 1

        conn = psycopg2.connect(**VT_AYARLARI)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COUNT(*) FROM ogrenciler WHERE ogrenci_id = %s",
                    (ogrenci_id,)
                )
                assert cur.fetchone()[0] == 1
        finally:
            conn.rollback()
            conn.close()

    finally:
        conn = psycopg2.connect(**VT_AYARLARI)
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM ogrenci_faaliyet_takip
                    WHERE ogrenci_id = %s
                """, (ogrenci_id,))
            conn.commit()
        finally:
            conn.close()


def test_silme_audit_hatasinda_rollback(gecici_gonullu):
    ogrenci_id = gecici_gonullu
    gercek_audit = sunucu.denetim_kaydi_olustur

    def audit_ve_hata(*args, **kwargs):
        assert kwargs.get("mevcut_cursor") is not None

        gercek_audit(*args, **kwargs)

        raise RuntimeError("QA_SILME_ROLLBACK")

    with patch.object(
        ogrenci_api,
        "denetim_kaydi_olustur",
        side_effect=audit_ve_hata,
    ):
        with pytest.raises(HTTPException) as hata:
            sunucu.ogrenci_saklama_suresi_sil(
                ogrenci_id=ogrenci_id,
                veri=sunucu.OgrenciSilOnayModeli(
                    onayla=True
                ),
                yetkili_id=None,
            )

    assert hata.value.status_code == 500

    conn = psycopg2.connect(**VT_AYARLARI)

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*)
                FROM ogrenciler
                WHERE ogrenci_id = %s
            """, (ogrenci_id,))

            assert cur.fetchone()[0] == 1

            cur.execute("""
                SELECT COUNT(*)
                FROM denetim_kayitlari
                WHERE hedef_tablo = 'ogrenciler'
                  AND hedef_kayit_id = %s
                  AND olay_turu = 'DELETE'
            """, (ogrenci_id,))

            assert cur.fetchone()[0] == 0

    finally:
        conn.rollback()
        conn.close()


# ------------------------------------------------------------------ saklama süresi: pasife alındıktan 2 yıl
def _sql(sorgu, parametre=()):
    conn = psycopg2.connect(**VT_AYARLARI)
    try:
        with conn.cursor() as cur:
            cur.execute(sorgu, parametre)
            sonuc = cur.fetchall() if cur.description else None
        conn.commit()
        return sonuc
    finally:
        conn.close()


def test_pasife_alinma_tarihi_tetikleyici_ile_tutulur(gecici_gonullu):
    ogrenci_id = gecici_gonullu
    # Aktif edilince tarih boşalır.
    _sql("UPDATE ogrenciler SET aktif_mi = TRUE WHERE ogrenci_id = %s", (ogrenci_id,))
    assert _sql("SELECT pasife_alinma_tarihi FROM ogrenciler WHERE ogrenci_id = %s", (ogrenci_id,))[0][0] is None
    # Yeniden pasife alınınca "şimdi" yazılır.
    _sql("UPDATE ogrenciler SET aktif_mi = FALSE WHERE ogrenci_id = %s", (ogrenci_id,))
    assert _sql("SELECT pasife_alinma_tarihi >= NOW() - INTERVAL '1 minute' FROM ogrenciler WHERE ogrenci_id = %s", (ogrenci_id,))[0][0]
    # Pasifken başka bir alan güncellenince tarih değişmez.
    onceki = _sql("SELECT pasife_alinma_tarihi FROM ogrenciler WHERE ogrenci_id = %s", (ogrenci_id,))[0][0]
    _sql("UPDATE ogrenciler SET ad_soyad = 'QA Başka' WHERE ogrenci_id = %s", (ogrenci_id,))
    assert _sql("SELECT pasife_alinma_tarihi FROM ogrenciler WHERE ogrenci_id = %s", (ogrenci_id,))[0][0] == onceki


def test_aktif_ogrenci_eski_olsa_da_silinemez_ve_ertelenemez(gecici_gonullu):
    ogrenci_id = gecici_gonullu
    _sql("UPDATE ogrenciler SET aktif_mi = TRUE WHERE ogrenci_id = %s", (ogrenci_id,))
    with pytest.raises(HTTPException) as silme:
        sunucu.ogrenci_saklama_suresi_sil(ogrenci_id=ogrenci_id, veri=sunucu.OgrenciSilOnayModeli(onayla=True), yetkili_id=None)
    assert silme.value.status_code == 409
    with pytest.raises(HTTPException) as erteleme:
        sunucu.ogrenci_silme_ertele(
            ogrenci_id=ogrenci_id,
            veri=sunucu.OgrenciErteleModeli(yeni_uyari_tarihi=date.today() + timedelta(days=30)),
            yetkili_id=None,
        )
    assert erteleme.value.status_code == 409
    assert _sql("SELECT COUNT(*) FROM ogrenciler WHERE ogrenci_id = %s", (ogrenci_id,))[0][0] == 1


def test_iki_yili_dolmamis_pasif_ogrenci_silinemez(gecici_gonullu):
    ogrenci_id = gecici_gonullu
    _sql("UPDATE ogrenciler SET pasife_alinma_tarihi = NOW() - INTERVAL '1 year 11 months' WHERE ogrenci_id = %s", (ogrenci_id,))
    with pytest.raises(HTTPException) as hata:
        sunucu.ogrenci_saklama_suresi_sil(ogrenci_id=ogrenci_id, veri=sunucu.OgrenciSilOnayModeli(onayla=True), yetkili_id=None)
    assert hata.value.status_code == 409 and "2 yıl" in hata.value.detail


def test_yonetim_listesi_saklama_suresi_pasife_alinmaya_gore(gecici_gonullu):
    ogrenci_id = gecici_gonullu
    liste = {o["ogrenci_id"]: o for o in sunucu.ogrenciler_yonetim_listesi(yetkili_id=None)}
    assert liste[ogrenci_id]["kayit_suresi_doldu"] is True and liste[ogrenci_id]["pasife_alinma_tarihi"].startswith("2020-01-01")
    # Yeniden aktif edilince süre işlemez.
    _sql("UPDATE ogrenciler SET aktif_mi = TRUE WHERE ogrenci_id = %s", (ogrenci_id,))
    liste = {o["ogrenci_id"]: o for o in sunucu.ogrenciler_yonetim_listesi(yetkili_id=None)}
    assert liste[ogrenci_id]["kayit_suresi_doldu"] is False and liste[ogrenci_id]["pasife_alinma_tarihi"] is None


def test_suresi_dolan_danisma_ogrencisi_indirilir_hesabiyla_silinir_adi_denetimde_kalir():
    assert VT_AYARLARI["dbname"] == "crkys_alembic_test"
    ad = "qa_" + uuid4().hex[:10]
    conn = psycopg2.connect(**VT_AYARLARI)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO kullanicilar (kullanici_adi, parola_hash, rol_id, aktif_mi) "
                "SELECT %s, 'x', rol_id, FALSE FROM roller WHERE rol_adi = 'DANISMA_OGRENCISI' RETURNING kullanici_id",
                (ad,),
            )
            kullanici_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO ogrenciler (kullanici_id, ad_soyad, ogrenci_numarasi, tur, aktif_mi) "
                "VALUES (%s, 'QA Danışma', %s, 'DANISMA_MASASI', FALSE) RETURNING ogrenci_id",
                (kullanici_id, ad),
            )
            ogrenci_id = cur.fetchone()[0]
            cur.execute("UPDATE ogrenciler SET pasife_alinma_tarihi = %s WHERE ogrenci_id = %s", (datetime(2020, 1, 1), ogrenci_id))
            cur.execute(
                "INSERT INTO danisma_masasi_oturumlari (ogrenci_id, baslangic_zamani, bitis_zamani) VALUES (%s, %s, %s)",
                (ogrenci_id, datetime(2020, 1, 1, 9), datetime(2020, 1, 1, 10)),
            )
            cur.execute("INSERT INTO denetim_kayitlari (kullanici_id, olay_turu) VALUES (%s, 'LOGIN')", (kullanici_id,))
        conn.commit()

        from server.ogrenci_api import ogrenci_saklama_dokumu
        dokum = ogrenci_saklama_dokumu(ogrenci_id=ogrenci_id, yetkili_id=None)
        assert dokum["ogrenci"]["kullanici_adi"] == ad and len(dokum["gorevler"]) == 1 and dokum["faaliyetler"] == []

        sonuc = sunucu.ogrenci_saklama_suresi_sil(ogrenci_id=ogrenci_id, veri=sunucu.OgrenciSilOnayModeli(onayla=True), yetkili_id=None)
        assert sonuc["durum"] == "silindi" and sonuc["hesap_silindi"] is True

        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM ogrenciler WHERE ogrenci_id = %s", (ogrenci_id,))
            assert cur.fetchone()[0] == 0
            cur.execute("SELECT COUNT(*) FROM danisma_masasi_oturumlari WHERE ogrenci_id = %s", (ogrenci_id,))
            assert cur.fetchone()[0] == 0
            cur.execute("SELECT COUNT(*) FROM kullanicilar WHERE kullanici_id = %s", (kullanici_id,))
            assert cur.fetchone()[0] == 0
            cur.execute("SELECT s.kullanici_adi FROM denetim_kayitlari d JOIN silinen_hesaplar s ON s.kullanici_id = d.kullanici_id "
                        "WHERE d.kullanici_id = %s AND d.olay_turu = 'LOGIN'", (kullanici_id,))
            assert cur.fetchone()[0] == ad                                  # denetim kaydında ad görünmeye devam eder
    finally:
        conn.rollback()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM danisma_masasi_oturumlari WHERE ogrenci_id IN (SELECT ogrenci_id FROM ogrenciler WHERE ogrenci_numarasi = %s)", (ad,))
            cur.execute("DELETE FROM ogrenciler WHERE ogrenci_numarasi = %s", (ad,))
            cur.execute("DELETE FROM kullanicilar WHERE kullanici_adi = %s", (ad,))
            cur.execute("DELETE FROM silinen_hesaplar WHERE kullanici_adi = %s", (ad,))
        conn.commit()
        conn.close()
