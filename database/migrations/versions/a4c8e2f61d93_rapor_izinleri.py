"""Rapor görüntüleme izinleri: raporlar operasyon (düzenleme) izinlerinden ayrıldı; randevu raporu kapsamı izne bağlandı.

Önce: Randevu Raporu "Takvim Görüntüle" izniyle açılıyordu (bu izin herkeste var); Danışma Öğrencisi, Proje Asistanı, Memur ve Müdür
tüm psikologların ayrıntılı randevu raporunu (danışan kodu, yaş grubu, terapi türü, iptal nedeni) görüyor ve Excel'e aktarabiliyordu.
Öğrenci/Faaliyet/Puan raporları "Faaliyet Kayıtları Düzenle", cihaz raporları "Cihaz Envanter Yönet" izniyle açılıyordu.

Yeni izinler ve varsayılanları:
- RANDEVU_RAPORU_KENDI  (Rapor: Kendi Randevuları): Psikolog, Admin. Yalnız kendi randevularını raporlar.
- RANDEVU_RAPORU_TUMU   (Rapor: Tüm Randevular): Memur, Müdür, Admin. Tüm psikologların randevularını raporlar.
- OGRENCI_FAALIYET_RAPORLARI (Rapor: Öğrenci ve Faaliyet): bugün "Faaliyet Kayıtları Düzenle" izni olan roller (erişim değişmez).
- CIHAZ_RAPORLARI_GORUNTULE  (Rapor: Cihaz): bugün "Cihaz Envanter Yönet" izni olan roller (erişim değişmez).
Yeni oluşturulan özel roller hiçbir raporu görmez; Rol & İzin Yönetimi'nden verilir. Matriste rapor izinleri "Rapor: ..." adıyla
tanınır; görünen adı hiç verilmemiş (matriste "Yonetim Raporlari Goruntule" diye çıkan) YONETIM_RAPORLARI_GORUNTULE da "Rapor: Yönetim" olur.

Revision ID: a4c8e2f61d93
Revises: f6c2d8a4b715
"""

from alembic import op

revision = "a4c8e2f61d93"
down_revision = "f6c2d8a4b715"
branch_labels = None
depends_on = None

# (izin adı, açıklama, görünen ad)
IZINLER = (
    ("RANDEVU_RAPORU_KENDI", "Randevu raporunda yalnızca kendi randevularını görme ve Excel/PDF'e aktarma", "Rapor: Kendi Randevuları"),
    ("RANDEVU_RAPORU_TUMU", "Randevu raporunda tüm psikologların randevularını görme ve Excel/PDF'e aktarma", "Rapor: Tüm Randevular"),
    ("OGRENCI_FAALIYET_RAPORLARI", "Puan, öğrenci ve faaliyet raporlarını görme ve Excel/PDF'e aktarma", "Rapor: Öğrenci ve Faaliyet"),
    ("CIHAZ_RAPORLARI_GORUNTULE", "Bakım/kalibrasyon/arıza, cihaz rezervasyon ve bakım planı raporlarını görme ve aktarma", "Rapor: Cihaz"),
)


def upgrade():
    baglanti = op.get_bind()
    for izin_adi, aciklama, gorunen_ad in IZINLER:
        baglanti.exec_driver_sql(
            "INSERT INTO izinler (izin_adi, aciklama, gorunen_ad) VALUES (%s, %s, %s) ON CONFLICT (izin_adi) DO NOTHING",
            (izin_adi, aciklama, gorunen_ad),
        )

    # Yönetim raporları izninin görünen adı hiç verilmemişse rapor izinleriyle aynı biçimde adlandırılır (yönetici adı değiştirdiyse dokunulmaz).
    op.execute("UPDATE izinler SET gorunen_ad = 'Rapor: Yönetim' WHERE izin_adi = 'YONETIM_RAPORLARI_GORUNTULE' AND gorunen_ad IS NULL")

    # Her rol için satır açılır (yoksa); varsayılan değer aşağıdaki kurallarla verilir.
    op.execute("""
        INSERT INTO rol_izinleri (rol_id, izin_id, izin_var)
        SELECT r.rol_id, i.izin_id,
               CASE
                 WHEN UPPER(r.rol_adi) = 'ADMIN' THEN 1
                 WHEN i.izin_adi = 'RANDEVU_RAPORU_KENDI' AND UPPER(r.rol_adi) = 'PSIKOLOG' THEN 1
                 WHEN i.izin_adi = 'RANDEVU_RAPORU_TUMU' AND UPPER(r.rol_adi) IN ('MEMUR', 'MUDUR') THEN 1
                 WHEN i.izin_adi = 'OGRENCI_FAALIYET_RAPORLARI' AND EXISTS (
                      SELECT 1 FROM rol_izinleri x JOIN izinler y ON y.izin_id = x.izin_id
                      WHERE x.rol_id = r.rol_id AND x.izin_var = 1 AND y.izin_adi = 'FAALIYET_KAYITLARI_DUZENLE') THEN 1
                 WHEN i.izin_adi = 'CIHAZ_RAPORLARI_GORUNTULE' AND EXISTS (
                      SELECT 1 FROM rol_izinleri x JOIN izinler y ON y.izin_id = x.izin_id
                      WHERE x.rol_id = r.rol_id AND x.izin_var = 1 AND y.izin_adi = 'CIHAZ_ENVANTER_YONET') THEN 1
                 ELSE 0
               END
        FROM roller r
        CROSS JOIN izinler i
        WHERE i.izin_adi IN ('RANDEVU_RAPORU_KENDI', 'RANDEVU_RAPORU_TUMU', 'OGRENCI_FAALIYET_RAPORLARI', 'CIHAZ_RAPORLARI_GORUNTULE')
        ON CONFLICT (rol_id, izin_id) DO NOTHING
    """)


def downgrade():
    op.execute("UPDATE izinler SET gorunen_ad = NULL WHERE izin_adi = 'YONETIM_RAPORLARI_GORUNTULE' AND gorunen_ad = 'Rapor: Yönetim'")
    op.execute("""
        DELETE FROM rol_izinleri WHERE izin_id IN (SELECT izin_id FROM izinler WHERE izin_adi IN
            ('RANDEVU_RAPORU_KENDI', 'RANDEVU_RAPORU_TUMU', 'OGRENCI_FAALIYET_RAPORLARI', 'CIHAZ_RAPORLARI_GORUNTULE'))
    """)
    op.execute("""
        DELETE FROM izinler WHERE izin_adi IN
            ('RANDEVU_RAPORU_KENDI', 'RANDEVU_RAPORU_TUMU', 'OGRENCI_FAALIYET_RAPORLARI', 'CIHAZ_RAPORLARI_GORUNTULE')
    """)
