# -*- mode: python ; coding: utf-8 -*-
# PyInstaller: buduje wersję EXE (katalog dist-exe/DAMA-Wyceny/). Uruchamiaj przez scripts/build_exe.bat.
from pathlib import Path

ROOT = Path(SPECPATH).parent
block_cipher = None

a = Analysis(
    [str(ROOT / "backend" / "run_dama.py")],
    pathex=[str(ROOT / "backend")],
    datas=[
        (str(ROOT / "frontend" / "dist"), "frontend/dist"),
        (str(ROOT / "backend" / "app" / "db" / "migrations"), "app/db/migrations"),
    ],
    hiddenimports=["uvicorn.logging", "uvicorn.loops.auto", "uvicorn.protocols.http.auto", "uvicorn.lifespan.on", "multipart"],
    excludes=["tkinter", "pytest"],
    cipher=block_cipher,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="DAMA-Wyceny", console=True, icon=None)
coll = COLLECT(exe, a.binaries, a.zipfiles, a.datas, name="DAMA-Wyceny")
