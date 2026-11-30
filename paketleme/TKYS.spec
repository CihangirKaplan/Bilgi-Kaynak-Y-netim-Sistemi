# -*- mode: python ; coding: utf-8 -*-
# PyInstaller tarifi: TKYS istemcisi (klasör biçimi). Derleme: paketleme\istemci_paketi_olustur.ps1
# Elle: python -m PyInstaller paketleme\TKYS.spec --noconfirm --distpath paketleme\dist --workpath paketleme\build
import os

KOK = os.path.abspath(os.path.join(SPECPATH, ".."))
SIMGE = os.path.join(SPECPATH, "tkys.ico")

a = Analysis(
    [os.path.join(SPECPATH, "istemci_baslat.py")],
    pathex=[KOK],
    binaries=[],
    # client/assets, kodda Path(__file__).parent / "assets" ile okunur: paket içinde de aynı yerde durmalı.
    datas=[(os.path.join(KOK, "client", "assets"), os.path.join("client", "assets"))],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    # İstemci sunucu/veritabanı kodunu kullanmaz; pakete girmesin.
    excludes=["server", "database", "scripts", "tests", "pytest", "alembic", "sqlalchemy", "psycopg2",
              "fastapi", "uvicorn", "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TKYS",
    console=False,                      # konsol penceresi açılmasın
    icon=SIMGE if os.path.exists(SIMGE) else None,
    version=None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="TKYS")
