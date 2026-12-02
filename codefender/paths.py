"""
Cesty aplikace.

Ze zdrojáků (`python run.py`) je všechno v repozitáři. V zabalené .exe verzi
(PyInstaller) leží přibalená data v read-only složce `sys._MEIPASS`, takže
konfiguraci agenta (.kiro/) zkopírujeme do zapisovatelné složky uživatele.
Kiro CLI ji potřebuje jako pracovní adresář a aplikace do ní zapisuje nové
slabiny, které agent navrhne (agent-vulnerabilities-db.md).
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sys
from pathlib import Path

APP_NAME = "CODEfender"

IS_FROZEN = bool(getattr(sys, "frozen", False))

# podsložky .kiro/, které aplikace potřebuje - nic jiného se nepřibaluje
KIRO_SUBDIRS = ("agents", "steering")

# soubor, který se plní za běhu (nové slabiny od agenta) - při aktualizaci ho nepřepisujeme
AGENT_OWNED_FILES = {"agent-vulnerabilities-db.md"}

_BUNDLE_HASH_FILE = ".bundle-hash"


def bundle_dir() -> Path:
    """Kde leží přibalená data (.kiro/). Ve vývoji kořen repozitáře."""
    if IS_FROZEN:
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent.parent


def user_data_dir() -> Path:
    """%LOCALAPPDATA%\\CODEfender - data, která patří uživateli."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / APP_NAME


def agent_workspace() -> Path:
    """Pracovní adresář pro `kiro-cli acp` - musí obsahovat .kiro/agents a .kiro/steering."""
    if IS_FROZEN:
        return user_data_dir() / "workspace"
    return bundle_dir()


def steering_dir() -> Path:
    """Steering files agenta včetně znalostní báze (čte je Kiro i lokální model)."""
    return agent_workspace() / ".kiro" / "steering"


def browse_start_dir() -> Path:
    """Výchozí složka pro výběr souborů a export reportu."""
    if not IS_FROZEN:
        return bundle_dir()  # ve vývoji jsou po ruce test_cases/
    documents = Path.home() / "Documents"
    return documents if documents.is_dir() else Path.home()


def log_file() -> Path:
    """Log .exe verze - bez konzole by se jinak diagnostika ztratila."""
    return user_data_dir() / "codefender.log"


def _bundled_kiro_files() -> list[Path]:
    root = bundle_dir() / ".kiro"
    files: list[Path] = []
    for sub in KIRO_SUBDIRS:
        folder = root / sub
        if folder.is_dir():
            files.extend(p for p in folder.rglob("*") if p.is_file())
    return sorted(files)


def _bundle_hash(files: list[Path], root: Path) -> str:
    digest = hashlib.sha256()
    for path in files:
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def prepare_agent_workspace() -> Path:
    """
    Připraví pracovní adresář agenta a vrátí ho.

    Ve vývoji nic nedělá. V .exe zkopíruje přibalené .kiro/ do
    %LOCALAPPDATA%\\CODEfender\\workspace, ale jen když se přibalený obsah
    změnil (nová verze aplikace). Kontroluje se otisk obsahu, ne číslo
    verze - jinak by se upravená pravidla při stejné verzi nepropsala.
    Soubor, který plní agent, zůstává zachovaný.
    """
    workspace = agent_workspace()
    if not IS_FROZEN:
        return workspace

    source_root = bundle_dir() / ".kiro"
    files = _bundled_kiro_files()
    if not files:
        raise OSError(f"V aplikaci chybí konfigurace agenta ({source_root}).")

    target_root = workspace / ".kiro"
    stamp = workspace / _BUNDLE_HASH_FILE
    expected = _bundle_hash(files, source_root)
    current = stamp.read_text(encoding="utf-8").strip() if stamp.is_file() else ""
    if current == expected and (target_root / "agents" / "codefender.json").is_file():
        return workspace

    bundled = {p.relative_to(source_root) for p in files}

    # pravidla, která v nové verzi zmizela, by agent jinak dál načítal
    for sub in KIRO_SUBDIRS:
        folder = target_root / sub
        if not folder.is_dir():
            continue
        for existing in folder.rglob("*"):
            if not existing.is_file() or existing.name in AGENT_OWNED_FILES:
                continue
            if existing.suffix.lower() in (".md", ".json") and existing.relative_to(target_root) not in bundled:
                existing.unlink()

    for source in files:
        relative = source.relative_to(source_root)
        target = target_root / relative
        if target.name in AGENT_OWNED_FILES and target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    stamp.write_text(expected, encoding="utf-8")
    return workspace
