"""Danışma öğrencisi kayıtlarının aktif/pasif durumu bağlı kullanıcı hesabıyla eşitlenir.

Eskiden Kullanıcı & Personel sayfasında pasife alınan danışma öğrencisi, Öğrenciler sayfasında "Aktif" kalıyordu. Yeni işlemler sunucuda
birlikte güncelleniyor; bu adım o düzeltmeden önce ayrışmış kayıtları bir kez eşitler. Açık görevi olan öğrenci pasife alınmaz.
Veri düzeltmesi geri alınmaz (hangi kaydın eskiden ayrışık olduğu bilinmez).

Revision ID: d1a9c4e7b250
Revises: c8d2f4a6b913
"""

from alembic import op

revision = "d1a9c4e7b250"
down_revision = "c8d2f4a6b913"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "UPDATE ogrenciler o SET aktif_mi = k.aktif_mi FROM kullanicilar k JOIN roller r ON r.rol_id = k.rol_id "
        "WHERE o.kullanici_id = k.kullanici_id AND r.rol_adi = 'DANISMA_OGRENCISI' AND o.tur::text = 'DANISMA_MASASI' "
        "AND o.aktif_mi IS DISTINCT FROM k.aktif_mi "
        "AND (k.aktif_mi OR NOT EXISTS (SELECT 1 FROM danisma_masasi_oturumlari d WHERE d.ogrenci_id = o.ogrenci_id AND d.bitis_zamani IS NULL))"
    )


def downgrade():
    pass
