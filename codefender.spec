# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec pro CODEfender.exe. Spouštět přes scripts/build-exe.ps1,
# který nejdřív vygeneruje ikonu a informace o verzi do build/assets/.

from pathlib import Path

ROOT = Path(SPECPATH)
ASSETS = ROOT / "build" / "assets"

# přibalí se jen konfigurace agenta; aplikace ji při startu zkopíruje
# do %LOCALAPPDATA%\CODEfender\workspace (viz codefender/paths.py)
datas = [
    (str(path), str(path.parent.relative_to(ROOT)))
    for sub in ("agents", "steering")
    for path in sorted((ROOT / ".kiro" / sub).rglob("*"))
    if path.is_file() and path.suffix.lower() in (".json", ".md")
]
# manifest lokálního režimu (připnuté verze llama.cpp a modelů); runtime ani
# modely se nepřibalují - stahují se až v okně MODELY
datas.append((str(ROOT / "codefender" / "local" / "manifest.json"), "codefender/local"))

a = Analysis(
    [str(ROOT / "run.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CODEfender",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # UPX zvyšuje počet falešných poplachů antivirů
    console=False,  # okenní aplikace, bez černé konzole
    icon=str(ASSETS / "codefender.ico"),
    version=str(ASSETS / "version_info.txt"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="CODEfender",
)
