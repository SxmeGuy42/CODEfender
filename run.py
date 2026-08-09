"""
CODEfender - hlavní spouštěcí skript.

Spustí desktopovou aplikaci. Analýzu provádí Kiro agent `codefender`
(definovaný v `.kiro/agents/codefender.json`), který se řídí steering files
v `.kiro/steering/`.
"""

import sys
from pathlib import Path

# Workspace root musí být na sys.path, aby fungoval import balíčku `codefender`
sys.path.insert(0, str(Path(__file__).resolve().parent))


def _fail(message: str) -> int:
    print(f"\n❌ {message}\n", file=sys.stderr)
    return 1


def main() -> int:
    print("🛡️  CODEfender - bezpečnostní analýza kódu")
    print("=" * 50)

    try:
        from codefender.app import main as run_app
    except ImportError as exc:
        if "PySide6" in str(exc):
            return _fail(
                "Chybí PySide6 (GUI framework desktopové aplikace).\n"
                "   Nainstaluj závislosti:  py -m pip install -r requirements.txt"
            )
        return _fail(f"Aplikaci nelze naimportovat: {exc}")

    return run_app()


if __name__ == "__main__":
    sys.exit(main())
