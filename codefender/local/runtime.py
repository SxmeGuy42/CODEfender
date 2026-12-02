"""
Soubory lokálního režimu: manifest, stažení runtime (llama.cpp) a modelů.

Všechno, co se stahuje, je v manifest.json připnuté na konkrétní verzi
(build llama.cpp, commit repozitáře na Hugging Face) i s kontrolním součtem
SHA-256. Stažený soubor s jiným součtem se smaže a nepoužije.

Data leží v %LOCALAPPDATA%\\CODEfender\\local:
    runtime\\<build>-<varianta>\\llama-server.exe (+ DLL)
    models\\<soubor>.gguf
    downloads\\          rozpracovaná stahování (*.part, navazuje se)
    llama-server.log

Modul neimportuje Qt - volá se z pracovních vláken.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .. import __version__
from ..paths import bundle_dir, user_data_dir

USER_AGENT = f"CODEfender/{__version__}"
SERVER_EXE = "llama-server.exe" if sys.platform == "win32" else "llama-server"
GGUF_MAGIC = b"GGUF"

_HTTP_TIMEOUT_S = 60
_CHUNK_BYTES = 1 << 20
_DISK_RESERVE_BYTES = 500 * 1024 * 1024
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_ALLOWED_HOSTS = ("https://github.com/ggml-org/", "https://huggingface.co/")
_SAFE_FILE_RE = re.compile(r"^[A-Za-z0-9._-]+\.gguf$")

ProgressFn = Callable[[int, int], None]


class LocalSetupError(RuntimeError):
    """Stažení nebo příprava lokálního modelu selhaly. Zpráva je pro uživatele."""


# ─────────────────────────────────────────────────────────────
# Cesty
# ─────────────────────────────────────────────────────────────


def local_dir() -> Path:
    return user_data_dir() / "local"


def models_dir() -> Path:
    return local_dir() / "models"


def runtime_root() -> Path:
    return local_dir() / "runtime"


def downloads_dir() -> Path:
    return local_dir() / "downloads"


def server_log_file() -> Path:
    return local_dir() / "llama-server.log"


def _no_window() -> int:
    if sys.platform == "win32":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


# ─────────────────────────────────────────────────────────────
# Manifest
# ─────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class RuntimeVariant:
    key: str
    label: str
    url: str
    sha256: str
    size: int


@dataclass(frozen=True)
class ModelInfo:
    id: str
    name: str
    file: str
    size: int
    quant: str = ""
    url: str = ""
    sha256: str = ""
    license: str = ""
    source: str = ""
    min_vram_gb: float = 0
    context: int = 16384
    hint: str = ""
    chat_template_kwargs: dict = field(default_factory=dict)
    custom: bool = False  # importovaný .gguf mimo manifest

    @property
    def label(self) -> str:
        quant = f" · {self.quant}" if self.quant else ""
        return f"{self.name}{quant}"

    @property
    def path(self) -> Path:
        return models_dir() / self.file


@dataclass(frozen=True)
class Manifest:
    runtime_name: str
    runtime_release: str
    runtime_build: str
    variants: dict[str, RuntimeVariant]
    models: list[ModelInfo]
    default_model: str

    def model(self, model_id: str) -> ModelInfo | None:
        return next((m for m in self.models if m.id == model_id), None)


def manifest_path() -> Path:
    return bundle_dir() / "codefender" / "local" / "manifest.json"


def _check_url(url: str) -> str:
    if not url.startswith(_ALLOWED_HOSTS):
        raise LocalSetupError(f"Manifest obsahuje nepovolenou adresu: {url}")
    return url


def load_manifest(path: Path | None = None) -> Manifest:
    path = path or manifest_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LocalSetupError(f"Manifest lokálních modelů nejde načíst ({path}): {exc}") from exc

    runtime = data.get("runtime") or {}
    variants: dict[str, RuntimeVariant] = {}
    for key, item in (runtime.get("variants") or {}).items():
        sha = str(item.get("sha256") or "").lower()
        if not _SHA256_RE.match(sha):
            raise LocalSetupError(f"Runtime {key}: neplatný SHA-256 v manifestu.")
        variants[key] = RuntimeVariant(
            key=key,
            label=str(item.get("label") or key),
            url=_check_url(str(item.get("url") or "")),
            sha256=sha,
            size=int(item.get("size") or 0),
        )

    models: list[ModelInfo] = []
    for item in data.get("models") or []:
        sha = str(item.get("sha256") or "").lower()
        file_name = str(item.get("file") or "")
        if not _SHA256_RE.match(sha) or not _SAFE_FILE_RE.match(file_name):
            raise LocalSetupError(f"Model {item.get('id')}: neplatný záznam v manifestu.")
        models.append(
            ModelInfo(
                id=str(item["id"]),
                name=str(item.get("name") or item["id"]),
                quant=str(item.get("quant") or ""),
                file=file_name,
                url=_check_url(str(item.get("url") or "")),
                sha256=sha,
                size=int(item.get("size") or 0),
                license=str(item.get("license") or ""),
                source=str(item.get("source") or ""),
                min_vram_gb=float(item.get("min_vram_gb") or 0),
                context=int(item.get("context") or 16384),
                hint=str(item.get("hint") or ""),
                chat_template_kwargs=dict(item.get("chat_template_kwargs") or {}),
            )
        )

    return Manifest(
        runtime_name=str(runtime.get("name") or "llama.cpp"),
        runtime_release=str(runtime.get("release") or ""),
        runtime_build=str(runtime.get("build") or ""),
        variants=variants,
        models=models,
        default_model=str(data.get("default_model") or (models[0].id if models else "")),
    )


# ─────────────────────────────────────────────────────────────
# Stav instalace
# ─────────────────────────────────────────────────────────────


def runtime_dir(manifest: Manifest, variant: str) -> Path:
    return runtime_root() / f"{manifest.runtime_build}-{variant}"


def find_server_exe(manifest: Manifest, variant: str) -> Path | None:
    folder = runtime_dir(manifest, variant)
    if not folder.is_dir():
        return None
    direct = folder / SERVER_EXE
    if direct.is_file():
        return direct
    return next((p for p in folder.rglob(SERVER_EXE) if p.is_file()), None)


def installed_runtime(manifest: Manifest) -> tuple[str, Path] | None:
    """(varianta, cesta k llama-server) - Vulkan má přednost, umí i CPU."""
    for variant in ("vulkan", "cpu"):
        if variant in manifest.variants:
            exe = find_server_exe(manifest, variant)
            if exe:
                return variant, exe
    return None


def is_model_installed(model: ModelInfo) -> bool:
    try:
        size = model.path.stat().st_size
    except OSError:
        return False
    return size == model.size if model.size and not model.custom else size > 0


def _read_magic(path: Path) -> bytes:
    try:
        with open(path, "rb") as handle:
            return handle.read(4)
    except OSError:
        return b""


def installed_models(manifest: Manifest) -> list[ModelInfo]:
    """Stažené modely z manifestu + ručně importované .gguf soubory."""
    result = [m for m in manifest.models if is_model_installed(m)]
    known = {m.file.lower() for m in manifest.models}
    folder = models_dir()
    if folder.is_dir():
        for path in sorted(folder.glob("*.gguf")):
            if path.name.lower() in known or path.name.lower().startswith("mmproj"):
                continue
            if _read_magic(path) != GGUF_MAGIC:
                continue
            result.append(
                ModelInfo(
                    id=f"custom:{path.name}",
                    name=path.stem,
                    file=path.name,
                    size=path.stat().st_size,
                    hint="Importovaný model (bez ověření kontrolním součtem).",
                    custom=True,
                )
            )
    return result


def find_model(manifest: Manifest, model_id: str) -> ModelInfo | None:
    return next((m for m in installed_models(manifest) if m.id == model_id), None)


# ─────────────────────────────────────────────────────────────
# Stahování
# ─────────────────────────────────────────────────────────────


def _check_disk(folder: Path, needed: int) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(folder).free
    if needed and free < needed + _DISK_RESERVE_BYTES:
        raise LocalSetupError(
            f"Na disku je málo místa: potřeba {needed / 2**30:.1f} GB, volno {free / 2**30:.1f} GB."
        )


def download_file(
    url: str,
    sha256: str,
    size: int,
    target: Path,
    on_progress: ProgressFn,
    cancel: threading.Event,
) -> Path:
    """
    Stáhne soubor a ověří SHA-256. Přerušené stahování naváže (HTTP Range).

    Rozpracovaný soubor leží vedle cíle jako *.part. Při neshodě součtu se
    smaže; při výpadku sítě nebo zrušení zůstane, aby příště šlo navázat.
    """
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    have = part.stat().st_size if part.exists() else 0
    if size and have > size:
        part.unlink()
        have = 0
    _check_disk(target.parent, max(size - have, 0))

    digest = hashlib.sha256()
    if have:
        with open(part, "rb") as handle:
            for chunk in iter(lambda: handle.read(_CHUNK_BYTES), b""):
                if cancel.is_set():
                    raise LocalSetupError("Stahování jsi zrušil.")
                digest.update(chunk)

    if not size or have < size:
        headers = {"User-Agent": USER_AGENT}
        if have:
            headers["Range"] = f"bytes={have}-"
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=_HTTP_TIMEOUT_S) as response:  # noqa: S310 - URL z manifestu
                if have and response.status != 206:
                    # server Range ignoroval - stahuje se znovu od začátku
                    have = 0
                    digest = hashlib.sha256()
                mode = "ab" if have else "wb"
                length = int(response.headers.get("Content-Length") or 0)
                total = size or (have + length)
                received = have
                with open(part, mode) as output:
                    while True:
                        if cancel.is_set():
                            raise LocalSetupError("Stahování jsi zrušil. Příště naváže tam, kde skončilo.")
                        chunk = response.read(_CHUNK_BYTES)
                        if not chunk:
                            break
                        output.write(chunk)
                        digest.update(chunk)
                        received += len(chunk)
                        on_progress(received, total)
        except urllib.error.HTTPError as exc:
            if not (exc.code == 416 and size and have == size):
                raise LocalSetupError(f"Server odmítl stažení (HTTP {exc.code}).") from exc
        except LocalSetupError:
            raise
        except OSError as exc:
            raise LocalSetupError(f"Stahování se přerušilo: {exc}. Zkus to znovu, naváže se.") from exc

    actual = part.stat().st_size
    if size and actual != size:
        if actual > size:
            part.unlink()
        raise LocalSetupError("Stažený soubor nemá očekávanou velikost. Zkus stažení znovu.")
    if digest.hexdigest() != sha256:
        part.unlink()
        raise LocalSetupError("Kontrolní součet staženého souboru nesouhlasí s manifestem. Soubor jsem smazal.")

    os.replace(part, target)
    return target


def _safe_extract(archive: Path, destination: Path) -> None:
    """Rozbalí zip a odmítne položky mimo cílovou složku (Zip Slip)."""
    destination = destination.resolve()
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            name = info.filename.replace("\\", "/")
            target = (destination / name).resolve()
            if name.startswith("/") or ":" in name or not target.is_relative_to(destination):
                raise LocalSetupError(f"Archiv obsahuje nebezpečnou cestu: {info.filename}")
        zf.extractall(destination)


def install_runtime(
    manifest: Manifest,
    variant: str,
    on_progress: ProgressFn,
    cancel: threading.Event,
) -> Path:
    """Stáhne a rozbalí llama.cpp. Vrací cestu k llama-server."""
    info = manifest.variants.get(variant)
    if info is None:
        raise LocalSetupError(f"Runtime „{variant}“ není v manifestu.")

    archive = downloads_dir() / info.url.rsplit("/", 1)[-1]
    download_file(info.url, info.sha256, info.size, archive, on_progress, cancel)

    final = runtime_dir(manifest, variant)
    staging = final.with_name(final.name + ".tmp")
    shutil.rmtree(staging, ignore_errors=True)
    try:
        _safe_extract(archive, staging)
        if not any(staging.rglob(SERVER_EXE)):
            raise LocalSetupError(f"V archivu chybí {SERVER_EXE}.")
        shutil.rmtree(final, ignore_errors=True)
        os.replace(staging, final)
    except (OSError, zipfile.BadZipFile) as exc:
        shutil.rmtree(staging, ignore_errors=True)
        raise LocalSetupError(f"Rozbalení runtime selhalo: {exc}") from exc
    finally:
        try:
            archive.unlink()
        except OSError:
            pass

    exe = find_server_exe(manifest, variant)
    if exe is None:
        raise LocalSetupError(f"Po rozbalení se nenašel {SERVER_EXE}.")
    return exe


def install_model(model: ModelInfo, on_progress: ProgressFn, cancel: threading.Event) -> Path:
    if model.custom or not model.url:
        raise LocalSetupError("Importovaný model nejde stáhnout znovu.")
    return download_file(model.url, model.sha256, model.size, model.path, on_progress, cancel)


def delete_model(model: ModelInfo) -> None:
    for path in (model.path, model.path.with_name(model.path.name + ".part")):
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise LocalSetupError(f"Model nejde smazat (možná ho používá server): {exc}") from exc


def partial_download_size(model: ModelInfo) -> int:
    part = model.path.with_name(model.path.name + ".part")
    try:
        return part.stat().st_size
    except OSError:
        return 0


def import_gguf(source: Path, on_progress: ProgressFn, cancel: threading.Event) -> ModelInfo:
    """Zkopíruje vlastní .gguf do složky modelů (bez ověření součtem - odpovědnost uživatele)."""
    if source.suffix.lower() != ".gguf" or _read_magic(source) != GGUF_MAGIC:
        raise LocalSetupError("Vybraný soubor není model ve formátu GGUF.")
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", source.name)
    target = models_dir() / safe_name
    if target.exists():
        raise LocalSetupError(f"Model {safe_name} už ve složce modelů je.")
    total = source.stat().st_size
    _check_disk(models_dir(), total)

    part = target.with_name(target.name + ".part")
    copied = 0
    try:
        with open(source, "rb") as src, open(part, "wb") as dst:
            for chunk in iter(lambda: src.read(_CHUNK_BYTES * 8), b""):
                if cancel.is_set():
                    raise LocalSetupError("Import jsi zrušil.")
                dst.write(chunk)
                copied += len(chunk)
                on_progress(copied, total)
        os.replace(part, target)
    except (OSError, LocalSetupError) as exc:
        try:
            part.unlink()
        except OSError:
            pass
        if isinstance(exc, LocalSetupError):
            raise
        raise LocalSetupError(f"Import modelu selhal: {exc}") from exc

    return ModelInfo(
        id=f"custom:{target.name}",
        name=target.stem,
        file=target.name,
        size=total,
        hint="Importovaný model (bez ověření kontrolním součtem).",
        custom=True,
    )


# ─────────────────────────────────────────────────────────────
# Zařízení (GPU)
# ─────────────────────────────────────────────────────────────

_DEVICE_RE = re.compile(r"^\s*([A-Za-z]+\d+):\s*(.+?)\s*\((\d+)\s*MiB,\s*(\d+)\s*MiB free\)")


@dataclass(frozen=True)
class GpuDevice:
    id: str
    name: str
    total_mib: int
    free_mib: int


def list_gpu_devices(server_exe: Path) -> list[GpuDevice]:
    """Grafiky, které llama.cpp vidí (`llama-server --list-devices`)."""
    try:
        result = subprocess.run(
            [str(server_exe), "--list-devices"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            stdin=subprocess.DEVNULL,
            cwd=str(server_exe.parent),
            creationflags=_no_window(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    devices = []
    for line in (result.stdout + "\n" + result.stderr).splitlines():
        match = _DEVICE_RE.match(line)
        if match:
            devices.append(GpuDevice(match.group(1), match.group(2), int(match.group(3)), int(match.group(4))))
    return devices


def recommend_model(manifest: Manifest, devices: list[GpuDevice]) -> ModelInfo | None:
    """Největší model z manifestu, který se vejde do volné paměti grafiky (jinak výchozí)."""
    default = manifest.model(manifest.default_model)
    if not devices:
        return default
    free_gb = max(d.free_mib for d in devices) / 1024
    fitting = [m for m in manifest.models if m.min_vram_gb and m.min_vram_gb <= free_gb]
    if not fitting:
        return default
    return max(fitting, key=lambda m: m.min_vram_gb)
