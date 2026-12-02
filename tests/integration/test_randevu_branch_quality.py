"""
TKYS - Quality Assurance (QA-001)
GitHub Issue: #186
Test Alani: Randevu API Branch Coverage

Amac:
Randevu olusturma fonksiyonundaki kritik
yetkilendirme ve cakisma karar yollarini test etmek.
"""

from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from server.sunucu import randevu_olustur


def gelecek_is_gunu_10():
    """Bugünden en az 30 gün sonraki ilk iş günü saat 10:00. Sabit tarih zamanla geçmişte kalır; "+30 gün" ise hafta sonuna denk gelince
    sunucunun hafta sonu kuralı (422) testi kırar, bu yüzden hafta sonu atlanır."""
    gun = datetime.now().replace(hour=10, minute=0, second=0, microsecond=0) + timedelta(days=30)
    while gun.weekday() >= 5:
        gun += timedelta(days=1)
    return gun



def ornek_randevu(psikolog_id=1, oda_id=1):
    baslangic = gelecek_is_gunu_10()

    return SimpleNamespace(
        danisan_kod_id="DAN-2026-9999",
        psikolog_id=psikolog_id,
        oda_id=oda_id,
        baslangic_zamani=baslangic,
        bitis_zamani=baslangic + timedelta(hours=1),
    )

def test_quality_psikolog_baskasi_adina_randevu_olusturamaz():
    """
    QA-001 #186:
    Psikolog sadece kendi adina randevu olusturabilir.
    Beklenen: HTTP 403.
    """

    conn = MagicMock()
    cursor = conn.cursor.return_value

    cursor.fetchone.side_effect = [
        ("PSIKOLOG",),
        (2,),
    ]

    with (
        patch("server.sunucu.psycopg2.connect", return_value=conn),
        patch(
            "server.sunucu.otomatik_danisan_kodu_uret",
            return_value="DAN-2026-9999",
        ),
    ):
        with pytest.raises(HTTPException) as hata:
            randevu_olustur(
                randevu=ornek_randevu(psikolog_id=1),
                kullanici_id=10,
            )

    assert hata.value.status_code == 403

    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()
    conn.close.assert_called_once()


def test_quality_cakisan_randevu_http_409():
    """
    QA-001 #186:
    Cakisan randevu uygulama seviyesinde engellenmeli.
    Beklenen: HTTP 409.
    """

    conn = MagicMock()
    cursor = conn.cursor.return_value

    cursor.fetchone.side_effect = [
        ("ADMIN",),   # Kullanici rolu
        (1,),         # Danisan kodu aktif
        (1,),         # Psikolog aktif
        (1,),         # Oda aktif
        (1,),         # Oda psikoloğa atanmış
        (99,),        # Cakisan randevu bulundu
    ]

    with patch("server.sunucu.psycopg2.connect", return_value=conn):
        with pytest.raises(HTTPException) as hata:
            randevu_olustur(
                randevu=ornek_randevu(),
                kullanici_id=10,
            )

    assert hata.value.status_code == 409

    conn.rollback.assert_called_once()
    conn.commit.assert_not_called()
    conn.close.assert_called_once()
