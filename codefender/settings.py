"""
Uživatelské nastavení aplikace - %LOCALAPPDATA%\\CODEfender\\settings.json.

Pamatuje si zvolený AI backend (Kiro / lokální model), lokální model
a zařízení, na kterém model běží. Poškozený soubor se ignoruje.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .paths import user_data_dir

BACKENDS = ("kiro", "local")
DEVICES = ("auto", "cpu")


@dataclass
class AppSettings:
    backend: str = "kiro"
    local_model: str = ""
    local_device: str = "auto"  # auto = GPU (Vulkan), při chybě CPU; cpu = jen procesor


def settings_file() -> Path:
    return user_data_dir() / "settings.json"


def load_settings() -> AppSettings:
    try:
        # utf-8-sig: soubor upravený v Poznámkovém bloku / PowerShellu mívá BOM
        data = json.loads(settings_file().read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return AppSettings()
    if not isinstance(data, dict):
        return AppSettings()
    settings = AppSettings()
    if data.get("backend") in BACKENDS:
        settings.backend = data["backend"]
    if isinstance(data.get("local_model"), str):
        settings.local_model = data["local_model"][:200]
    if data.get("local_device") in DEVICES:
        settings.local_device = data["local_device"]
    return settings


def save_settings(settings: AppSettings) -> None:
    path = settings_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + ".tmp")
        temp.write_text(json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp, path)
    except OSError:
        pass  # nastavení je pohodlí navíc, nesmí shodit aplikaci
