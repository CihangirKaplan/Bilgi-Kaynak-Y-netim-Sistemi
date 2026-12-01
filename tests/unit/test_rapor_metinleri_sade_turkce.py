"""Raporlama sayfalarının ve Excel/PDF çıktılarının yazıları sade, anlaşılır Türkçe olsun.

Canlı doğrulamada raporlarda "Süzgece uyan öğrenci sayısı", "Psikolog Bazlı", "rapora dahil edildi", "dönem sınırlarına kırpılmış" gibi ağır sözler
görüldü. Bu test, kullanıcıya görünen rapor metinlerinde bu sözlerin geri gelmesini engeller (kod yorumları ve iç adlar kapsam dışıdır).
"""
import ast
import re
from pathlib import Path

import pytest

ISTEMCI = Path(__file__).resolve().parents[2] / "client"
RAPOR_DOSYALARI = [
    "ogrenci_raporu_ekrani", "faaliyet_raporu_ekrani", "bakim_plani_raporu_ekrani", "cihaz_rezervasyon_raporu_ekrani", "oda_kullanim_raporu_ekrani",
    "randevu_rapor_excel", "randevu_raporlari_ekrani", "puan_rapor_excel", "puan_raporu_ekrani", "danisma_rapor_excel", "danisma_masasi_raporlari",
    "rapor_excel", "rapor_excel_genel", "cihaz_raporlari_ekrani", "audit_excel", "audit_kayitlari_ekrani", "yetki_raporu_ekrani",
    "rapor_sayfasi_taban", "yonetim_raporlari_panel", "liste_excel", "hakkinda_dialog",
]
YASAK = [
    (r"süzgeç", "süzgeç"), (r"süzer", "süzer"), (r"\bbazlı\b", "bazlı"), (r"rapora dahil", "rapora dahil"), (r"kırpıl", "kırpılmış"),
    (r"oluşturulduğu an\b", "oluşturulduğu an"), (r"\bSAYFA REHBERİ\b", "SAYFA REHBERİ"), (r"KVKK", "KVKK"),
]


def _gorunen_metinler(dosya):
    """Dosyadaki yorum olmayan, docstring olmayan metin sabitleri (kullanıcıya gidebilecek yazılar)."""
    agac = ast.parse((ISTEMCI / f"{dosya}.py").read_text(encoding="utf-8"))
    docstringler = {id(n.body[0].value) for n in ast.walk(agac)
                    if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
                    and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant)}
    return [(n.lineno, n.value) for n in ast.walk(agac)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstringler]


@pytest.mark.parametrize("dosya", RAPOR_DOSYALARI)
def test_gorunen_rapor_metinlerinde_agir_soz_yok(dosya):
    sorunlar = []
    for satir, metin in _gorunen_metinler(dosya):
        for desen, ad in YASAK:
            if re.search(desen, metin, re.IGNORECASE if ad != "KVKK" else 0) and "QPushButton" not in metin and "px;" not in metin:
                sorunlar.append(f"{dosya}.py:{satir} '{ad}': {metin[:80]!r}")
    assert not sorunlar, "\n".join(sorunlar)


def test_ozet_aciklamalari_kisa_kalir():
    """Özet sayfalarındaki açıklama sütunu (3. sütun) okunur uzunlukta: 130 karakteri geçen açıklama bu dosyalarda yok."""
    uzun = []
    for dosya in ("ogrenci_raporu_ekrani", "faaliyet_raporu_ekrani", "bakim_plani_raporu_ekrani", "cihaz_rezervasyon_raporu_ekrani",
                  "oda_kullanim_raporu_ekrani", "randevu_rapor_excel", "puan_rapor_excel", "danisma_rapor_excel", "audit_excel", "yetki_raporu_ekrani"):
        for satir, metin in _gorunen_metinler(dosya):
            for parca in metin.split("\n"):                                 # açılır notlarda her satır ayrı sayılır
                if "." in parca and " " in parca and len(parca) > 130 and not parca.startswith(("QPush", "background")):
                    uzun.append(f"{dosya}.py:{satir} ({len(parca)}): {parca[:70]!r}")
    assert not uzun, "\n".join(uzun)
