"""
CODEfender - spouštěč desktopové aplikace.

Vlastní analýzu neřeší, jen nabootuje GUI. Analyzuje agent Kiro `codefender`
(steering files v .kiro/) nebo lokální model (codefender/local/).
"""

import sys
from pathlib import Path

# aby šel importovat balíček `codefender`, když se skript spustí z rootu
sys.path.insert(0, str(Path(__file__).resolve().parent))


def _redirect_missing_streams() -> None:
    """
    .exe bez konzole nemá stdout/stderr (jsou None) - výpisy a tracebacky
    by se ztratily a zápis přímo do sys.stderr by aplikaci shodil.
    Přesměrujeme je do %LOCALAPPDATA%\\CODEfender\\codefender.log.
    """
    if sys.stdout is not None and sys.stderr is not None:
        return
    from codefender.paths import log_file

    path = log_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        stream = open(path, "a", encoding="utf-8", buffering=1)  # noqa: SIM115 - žije do konce procesu
    except OSError:
        return
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream


def _fail(message: str) -> int:
    print(f"\n❌ {message}\n", file=sys.stderr)
    return 1


def main() -> int:
    _redirect_missing_streams()
    print("🛡️  CODEfender - bezpečnostní analýza kódu")
    print("=" * 50)

    try:
        from codefender.app import main as run_app
    except ImportError as exc:
        # nejčastější případ - chybí PySide6, dej uživateli konkrétní radu
        if "PySide6" in str(exc):
            return _fail(
                "Chybí PySide6 (GUI framework desktopové aplikace).\n"
                "   Nainstaluj závislosti:  py -m pip install -r requirements.txt"
            )
        return _fail(f"Aplikaci nelze naimportovat: {exc}")

    return run_app()


if __name__ == "__main__":
    sys.exit(main())
