"""Danışma masası raporu izninin görünen adı "Rapor: Danışma Masası" olur.

Rol & İzin Yönetimi'nde rapor izinleri "Rapor: ..." adıyla tanınır (bkz. a4c8e2f61d93). Danışma Masası Raporları'nı açan DANISMA_OTURUMU_GORUNTULE izni
"Danışma Oturumu Görüntüle" adıyla duruyordu ve rapor olduğu anlaşılmıyordu. Yönetici adı kendisi değiştirmişse dokunulmaz; yalnızca ilk kurulum adı
("Danışma Oturumu Görüntüle") ya da boş ad yenilenir. Geri alma eski adı yazar. Yetkiler değişmez.

Revision ID: b7e3a1c5d842
Revises: a4c8e2f61d93
"""

from alembic import op

revision = "b7e3a1c5d842"
down_revision = "a4c8e2f61d93"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        UPDATE izinler SET gorunen_ad = 'Rapor: Danışma Masası'
        WHERE izin_adi = 'DANISMA_OTURUMU_GORUNTULE' AND (gorunen_ad IS NULL OR gorunen_ad = 'Danışma Oturumu Görüntüle')
    """)


def downgrade():
    op.execute("""
        UPDATE izinler SET gorunen_ad = 'Danışma Oturumu Görüntüle'
        WHERE izin_adi = 'DANISMA_OTURUMU_GORUNTULE' AND gorunen_ad = 'Rapor: Danışma Masası'
    """)
