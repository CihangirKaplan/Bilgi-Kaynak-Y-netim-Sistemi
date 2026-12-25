"""Silinen hesabın adı denetim kayıtlarında görünmeye devam eder.

Denetim kayıtları hesabı yalnız numarasıyla tutar ve değiştirilemez (tetikleyici). Saklama süresi dolan danışma öğrencisinin hesabı
silinebilsin diye: silinen hesabın numarası ve kullanıcı adı `silinen_hesaplar` tablosuna yazılır, denetim kayıtlarındaki kullanıcı
numarası yabancı anahtar zorunluluğu olmadan aynen kalır. Geçmiş denetim satırlarına dokunulmaz.

Revision ID: e5b2d7a9c310
Revises: d1a9c4e7b250
"""

from alembic import op

revision = "e5b2d7a9c310"
down_revision = "d1a9c4e7b250"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "CREATE TABLE silinen_hesaplar (kullanici_id INTEGER PRIMARY KEY, kullanici_adi VARCHAR(100) NOT NULL, "
        "silinme_zamani TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    op.execute("ALTER TABLE denetim_kayitlari DROP CONSTRAINT IF EXISTS denetim_kayitlari_kullanici_id_fkey")


def downgrade():
    # NOT VALID: silinmiş hesaplara ait eski denetim satırları geri almayı engellemesin.
    op.execute(
        "ALTER TABLE denetim_kayitlari ADD CONSTRAINT denetim_kayitlari_kullanici_id_fkey "
        "FOREIGN KEY (kullanici_id) REFERENCES kullanicilar(kullanici_id) NOT VALID"
    )
    op.execute("DROP TABLE silinen_hesaplar")
