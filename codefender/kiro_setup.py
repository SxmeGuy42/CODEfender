"""
Instalace a přihlášení Kiro CLI přímo z aplikace, bez terminálu.

Kiro nemá veřejné API pro přístup k modelům, takže CODEfender dál běží přes
kiro-cli. Tenhle modul jen schovává terminál:

* instalace stáhne oficiální MSI balík Kiro CLI a ověří jeho SHA-256
  podle manifestu Kiro (stejný postup jako oficiální install.ps1),
* přihlášení spustí `kiro-cli login`, které samo otevře prohlížeč.

ACP metoda `authenticate` se použít nedá - kiro-cli ji nepodporuje
("Method not found") a v `authMethods` jen odkazuje na `kiro-cli login`.

Modul neimportuje Qt - callbacky se volají z pracovních vláken a GUI
si je převádí do svého vlákna přes signály (viz account_dialog.py).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import __version__
from .acp_client import check_login, find_kiro_cli

DOWNLOAD_BASE = "https://prod.download.cli.kiro.dev/stable"
MANIFEST_URL = f"{DOWNLOAD_BASE}/latest/manifest.json"
MANUAL_INSTALL_COMMAND = "irm 'https://cli.kiro.dev/install.ps1' | iex"
USER_AGENT = f"CODEfender/{__version__}"

_HTTP_TIMEOUT_S = 60
_MANIFEST_LIMIT_BYTES = 1_000_000
_CHUNK_BYTES = 1 << 20

# cesta k balíku z manifestu musí zůstat pod DOWNLOAD_BASE - žádné "..", URL ani lomítko na začátku
_SAFE_DOWNLOAD_RE = re.compile(r"^[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$")
_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_VERSION_RE = re.compile(r"\d+\.\d+\.\d+")

# výstup `kiro-cli login`: ANSI sekvence + spinner (▰▱). Přes rouru na Windows
# spinner dorazí jako mojibake "Γû░"/"Γû▒" (launcher překóduje výstup přes OEM stránku).
_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
_SPINNER_RE = re.compile(r"(?:[\u25b0\u25b1]|\u0393\u00fb[\u2591\u2592])+")
_DEVICE_CODE_RE = re.compile(r"\bCode:\s*([A-Z0-9]{4,}-[A-Z0-9]{4,})\b")

# Windows Installer návratové kódy, které má smysl vysvětlit
_MSI_MESSAGES = {
    1602: "Instalaci jsi zrušil.",
    1603: "Instalace selhala (Windows Installer, chyba 1603).",
    1618: "Právě běží jiná instalace. Počkej, až doběhne, a zkus to znovu.",
    1625: "Instalaci zablokovala zásada systému.",
}

# přihlášení jednorázovým kódem (device flow) - když nefunguje návrat z prohlížeče
LOGIN_CODE_METHODS: dict[str, tuple[str, list[str]]] = {
    "github": ("GitHub", ["--social", "github", "--use-device-flow"]),
    "google": ("Google", ["--social", "google", "--use-device-flow"]),
    "builder-id": ("AWS Builder ID", ["--license", "free", "--use-device-flow"]),
}


class SetupError(RuntimeError):
    """Instalace ani přihlášení se nepovedly. Zpráva je určená uživateli."""


def _no_window() -> int:
    # bez tohohle by u konzolových procesů vyskočilo černé okno vedle GUI
    if sys.platform == "win32":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return 0


def _unlink(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def clean_cli_text(text: str) -> str:
    """Odstraní ANSI sekvence a spinner z výstupu kiro-cli."""
    return _SPINNER_RE.sub("", _ANSI_RE.sub("", text or "")).strip()


def parse_device_code(line: str) -> str | None:
    """Vytáhne jednorázový kód z řádku typu 'Code: ABCD-EFGH'."""
    match = _DEVICE_CODE_RE.search(line or "")
    return match.group(1) if match else None


# ─────────────────────────────────────────────────────────────
# Stav instalace a přihlášení
# ─────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class SetupState:
    cli_path: str | None
    cli_version: str
    logged_in: bool
    login_detail: str

    @property
    def ready(self) -> bool:
        return bool(self.cli_path) and self.logged_in


def cli_version(cli_path: str) -> str:
    """Verze kiro-cli ('2.16.2'), nebo prázdný řetězec."""
    try:
        result = subprocess.run(
            [cli_path, "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            stdin=subprocess.DEVNULL,
            creationflags=_no_window(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    match = _VERSION_RE.search(result.stdout or "")
    return match.group(0) if match else ""


def detect_state() -> SetupState:
    """Zjistí, jestli je kiro-cli nainstalované a přihlášené. Blokuje - volat mimo GUI vlákno."""
    cli_path = find_kiro_cli()
    if not cli_path:
        return SetupState(None, "", False, "")
    logged_in, detail = check_login(cli_path)
    return SetupState(cli_path, cli_version(cli_path), logged_in, clean_cli_text(detail))


# ─────────────────────────────────────────────────────────────
# Instalace
# ─────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class InstallerInfo:
    version: str
    url: str
    sha256: str
    size: int


def _open_url(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=_HTTP_TIMEOUT_S)  # noqa: S310 - pevná https URL


def fetch_installer_info() -> InstallerInfo:
    """Přečte manifest Kiro CLI a vybere uživatelský MSI balík pro Windows x64."""
    try:
        with _open_url(MANIFEST_URL) as response:
            manifest = json.loads(response.read(_MANIFEST_LIMIT_BYTES).decode("utf-8"))
    except (OSError, ValueError) as exc:  # URLError i JSONDecodeError
        raise SetupError(f"Nepodařilo se zjistit aktuální verzi Kiro CLI: {exc}") from exc

    for package in manifest.get("packages") or []:
        key = (package.get("os"), package.get("architecture"), package.get("kind"), package.get("variant"))
        # "full" = instalace pro aktuálního uživatele, nepotřebuje administrátora
        if key != ("windows", "x86_64", "msi", "full"):
            continue
        download = str(package.get("download") or "")
        sha256 = str(package.get("sha256") or "")
        if ".." in download or not _SAFE_DOWNLOAD_RE.match(download) or not _SHA256_RE.match(sha256):
            raise SetupError("Manifest Kiro CLI má neočekávaný formát, instalaci jsem pro jistotu zastavil.")
        return InstallerInfo(
            version=str(manifest.get("version") or "?"),
            url=f"{DOWNLOAD_BASE}/{download}",
            sha256=sha256.lower(),
            size=int(package.get("size") or 0),
        )

    raise SetupError("V manifestu Kiro CLI chybí instalátor pro Windows x64.")


def download_installer(
    info: InstallerInfo,
    on_progress: Callable[[int, int], None],
    cancel: threading.Event,
) -> Path:
    """Stáhne MSI do TEMP a ověří SHA-256. Při neshodě soubor smaže."""
    safe_version = re.sub(r"[^0-9A-Za-z._-]", "_", info.version)
    target = Path(tempfile.gettempdir()) / f"codefender-kiro-cli-{safe_version}.msi"
    partial = target.with_name(target.name + ".part")
    digest = hashlib.sha256()
    received = 0

    try:
        with _open_url(info.url) as response, open(partial, "wb") as output:
            total = int(response.headers.get("Content-Length") or info.size or 0)
            while True:
                if cancel.is_set():
                    raise SetupError("Stahování jsi zrušil.")
                chunk = response.read(_CHUNK_BYTES)
                if not chunk:
                    break
                output.write(chunk)
                digest.update(chunk)
                received += len(chunk)
                on_progress(received, total)
    except SetupError:
        _unlink(partial)
        raise
    except OSError as exc:
        _unlink(partial)
        raise SetupError(f"Stažení instalátoru selhalo: {exc}") from exc

    if digest.hexdigest() != info.sha256:
        _unlink(partial)
        raise SetupError(
            "Kontrolní součet staženého instalátoru nesouhlasí s manifestem Kiro. "
            "Soubor jsem smazal a nic neinstaluji."
        )

    os.replace(partial, target)
    return target


def run_installer(msi_path: Path) -> None:
    """Spustí Windows Installer. /passive ukáže jen průběh, na nic se neptá."""
    try:
        result = subprocess.run(
            ["msiexec", "/i", str(msi_path), "/passive", "/norestart"],
            timeout=1800,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SetupError(f"Instalátor nešel spustit: {exc}") from exc
    finally:
        _unlink(msi_path)

    if result.returncode in (0, 3010):  # 3010 = hotovo, doporučen restart
        return
    raise SetupError(_MSI_MESSAGES.get(result.returncode, f"Instalace skončila chybou {result.returncode}."))


def install_kiro_cli(
    on_stage: Callable[[str], None],
    on_progress: Callable[[int, int], None],
    cancel: threading.Event,
) -> str:
    """Celá instalace. Vrací cestu k nainstalovanému kiro-cli. Blokuje."""
    on_stage("Zjišťuji aktuální verzi Kiro CLI…")
    info = fetch_installer_info()

    on_stage(f"Stahuji Kiro CLI {info.version}…")
    msi_path = download_installer(info, on_progress, cancel)

    on_stage("Instaluji Kiro CLI… (Windows zobrazí vlastní okno s průběhem)")
    run_installer(msi_path)

    # PATH běžícího procesu se po instalaci neobnoví - find_kiro_cli zkouší i známé cesty
    cli_path = find_kiro_cli()
    if not cli_path:
        raise SetupError("Instalace doběhla, ale kiro-cli se nepodařilo najít. Spusť aplikaci znovu.")
    return cli_path


# ─────────────────────────────────────────────────────────────
# Přihlášení / odhlášení
# ─────────────────────────────────────────────────────────────


def _kill_tree(process: subprocess.Popen) -> None:
    # kiro-cli.exe je launcher, který spouští další proces - zabít je potřeba celý strom
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                capture_output=True,
                timeout=15,
                creationflags=_no_window(),
            )
            return
        except (OSError, subprocess.TimeoutExpired):
            pass
    try:
        process.kill()
    except OSError:
        pass


class LoginSession:
    """
    Jeden běh `kiro-cli login` na pozadí.

    Bez parametrů kiro-cli otevře přihlašovací portál Kiro v prohlížeči
    (GitHub, Google, AWS Builder ID, organizace). S device flow vypíše
    jednorázový kód, který uživatel potvrdí v prohlížeči.
    """

    def __init__(
        self,
        cli_path: str,
        args: list[str],
        *,
        on_output: Callable[[str], None],
        on_code: Callable[[str], None],
        on_finished: Callable[[bool, str], None],
    ) -> None:
        self.cli_path = cli_path
        self.args = list(args)
        self._on_output = on_output
        self._on_code = on_code
        self._on_finished = on_finished
        self._process: subprocess.Popen[str] | None = None
        self._cancelled = False

    @property
    def running(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def start(self) -> None:
        try:
            self._process = subprocess.Popen(
                [self.cli_path, "login", *self.args],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=_no_window(),
            )
        except OSError as exc:
            raise SetupError(f"Přihlášení nešlo spustit: {exc}") from exc
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self) -> None:
        process = self._process
        if process is None or process.stdout is None:
            return
        previous = ""
        recent: list[str] = []
        try:
            for raw in process.stdout:
                line = clean_cli_text(raw)
                # spinner posílá stejný text pořád dokola
                if not line or line == previous:
                    continue
                previous = line
                code = parse_device_code(line)
                if code:
                    self._on_code(code)
                recent.append(line)
                del recent[:-6]
                self._on_output(line)
        except (OSError, ValueError):
            pass
        return_code = process.wait()

        if self._cancelled:
            self._on_finished(False, "Přihlášení jsi zrušil.")
        elif return_code == 0:
            self._on_finished(True, "")
        else:
            detail = "\n".join(recent[-3:]) or f"kiro-cli login skončilo chybou {return_code}."
            self._on_finished(False, detail)

    def cancel(self) -> None:
        self._cancelled = True
        if self._process is not None:
            _kill_tree(self._process)


def logout(cli_path: str) -> tuple[bool, str]:
    """`kiro-cli logout`. Vrací (úspěch, výstup)."""
    try:
        result = subprocess.run(
            [cli_path, "logout"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            stdin=subprocess.DEVNULL,
            creationflags=_no_window(),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    return result.returncode == 0, clean_cli_text(result.stdout or result.stderr or "")
