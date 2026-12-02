"""
Připraví soubory pro sestavení .exe do build/assets/:

* codefender.ico    - ikona aplikace ve všech velikostech (z codefender/app_icon.py)
* version_info.txt  - údaje ve Vlastnostech souboru (název, verze, autor)

Spouští ho scripts/build-exe.ps1. Nic z toho se necommituje (build/ je v .gitignore).
"""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "build" / "assets"

APP_NAME = "CODEfender"
APP_AUTHOR = "Tomáš Červenka"
APP_DESCRIPTION = "CODEfender – bezpečnostní analýza kódu"

sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")  # bez okna, i na serveru bez displeje


def build_icon(target: Path) -> None:
    from PIL import Image
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QGuiApplication

    from codefender.app_icon import ICON_SIZES, render_icon_image

    _app = QGuiApplication.instance() or QGuiApplication([APP_NAME])

    images = []
    for size in ICON_SIZES:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        render_icon_image(size).save(buffer, "PNG")
        images.append(Image.open(io.BytesIO(bytes(buffer.data()))).convert("RGBA"))

    # každá velikost je vykreslená zvlášť - menší ikony nejsou rozmazaný zmenšenina 256 px
    largest = images[-1]
    largest.save(
        target,
        format="ICO",
        sizes=[(size, size) for size in ICON_SIZES],
        append_images=images[:-1],
    )


def build_version_info(target: Path, version: str) -> None:
    parts = [int(p) for p in version.split(".")[:4] if p.isdigit()]
    numbers = tuple((parts + [0, 0, 0, 0])[:4])
    strings = {
        "CompanyName": APP_AUTHOR,
        "FileDescription": APP_DESCRIPTION,
        "FileVersion": version,
        "InternalName": APP_NAME,
        "LegalCopyright": f"© 2026 {APP_AUTHOR}",
        "OriginalFilename": f"{APP_NAME}.exe",
        "ProductName": APP_NAME,
        "ProductVersion": version,
    }
    entries = ",\n".join(f"          StringStruct({k!r}, {v!r})" for k, v in strings.items())
    target.write_text(
        f"""# vygenerováno scripts/build_assets.py
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={numbers},
    prodvers={numbers},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0),
  ),
  kids=[
    StringFileInfo([
      StringTable('040504B0', [
{entries}
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [0x0405, 1200])]),
  ],
)
""",
        encoding="utf-8",
    )


def main() -> int:
    from codefender import __version__

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    icon_path = OUT_DIR / "codefender.ico"
    version_path = OUT_DIR / "version_info.txt"
    build_icon(icon_path)
    build_version_info(version_path, __version__)
    print(f"ikona:  {icon_path}")
    print(f"verze:  {version_path} ({__version__})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
