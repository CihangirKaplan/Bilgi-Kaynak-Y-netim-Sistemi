"""Faaliyet birimlerinin ilk kurulumdaki ASCII adları Türkçe karakterli olur: KISI -> KİŞİ, GUN -> GÜN, DAKIKA -> DAKİKA.

İlk kurulum birimleri Türkçe karaktersiz ekliyordu ve ekranda "KISI" görünüyordu. Aynı adlı Türkçe karakterli birim zaten varsa dokunulmaz
(çakışma olmaz). Birime bağlı kayıtlar birim numarasıyla bağlıdır, bu yüzden ad değişimi onları etkilemez. Geri alma eski ASCII adları yazar.

Revision ID: c8d2f4a6b913
Revises: b7e3a1c5d842
"""

from alembic import op

revision = "c8d2f4a6b913"
down_revision = "b7e3a1c5d842"
branch_labels = None
depends_on = None

_ADLAR = (("KISI", "KİŞİ"), ("GUN", "GÜN"), ("DAKIKA", "DAKİKA"))


def _donustur(eski, yeni):
    op.execute(
        f"UPDATE faaliyet_birimleri SET birim_adi = '{yeni}' WHERE birim_adi = '{eski}' "
        f"AND NOT EXISTS (SELECT 1 FROM faaliyet_birimleri WHERE birim_adi = '{yeni}')"
    )


def upgrade():
    for eski, yeni in _ADLAR:
        _donustur(eski, yeni)


def downgrade():
    for eski, yeni in _ADLAR:
        _donustur(yeni, eski)
