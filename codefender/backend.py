"""
Společné rozhraní "AI backendu" - GUI neví, jestli analýzu dělá Kiro přes
kiro-cli, nebo lokální model.

* KiroBackend - obal nad AcpClient (`kiro-cli acp --agent codefender`),
  analýzu řídí steering files v .kiro/steering/.
* LocalBackend (codefender/local/backend.py) - llama.cpp server s lokálním
  modelem, statické signatury a stejná znalostní báze, report skládá aplikace.

Všechny blokující metody se volají z pracovních vláken, callbacky chodí
z vláken backendu - GUI si je převádí do svého vlákna přes Qt signály.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .acp_client import (
    AcpClient,
    AcpError,
    KiroCliNotFoundError,
    ModelOption,
    resource_block,
    text_block,
)

KIRO = "kiro"
LOCAL = "local"

BACKEND_LABELS = {
    KIRO: "Kiro (cloud)",
    LOCAL: "Lokální (offline)",
}


class BackendError(RuntimeError):
    """Chyba backendu, zpráva je určená uživateli."""


@dataclass
class AttachedFile:
    name: str
    content: str
    path: Path | None = None


@dataclass
class AnalysisRequest:
    """Co uživatel odeslal: napsaný text a přiložené soubory."""

    text: str = ""
    files: list[AttachedFile] = field(default_factory=list)

    def default_instruction(self) -> str:
        if len(self.files) == 1:
            return f"Analyzuj přiložený soubor `{self.files[0].name}` a najdi bezpečnostní slabiny."
        names = ", ".join(f"`{f.name}`" for f in self.files)
        return f"Analyzuj přiložené soubory ({names}) a najdi bezpečnostní slabiny."

    @property
    def instruction(self) -> str:
        return self.text.strip() or (self.default_instruction() if self.files else "")


class Backend:
    """Základ backendu - výchozí implementace, které konkrétní backend přepíše."""

    kind = ""
    # jen Kiro posílá návrhy nových slabin v blocích ```codefender-kb```
    emits_kb_proposals = False
    # jen Kiro počítá kredity
    has_credits = False

    def __init__(self) -> None:
        self.on_text: Callable[[str], None] = lambda _text: None
        self.on_tool_call: Callable[[str, str], None] = lambda _title, _status: None
        self.on_status: Callable[[str], None] = lambda _text: None
        self.on_turn_end: Callable[[str], None] = lambda _reason: None
        self.on_permission_request: Callable[[Any, str, list], None] = lambda _rid, _tool, _opts: None
        self.on_models_changed: Callable[[], None] = lambda: None
        self.on_credits_changed: Callable[[], None] = lambda: None
        self.on_log: Callable[[str], None] = lambda _msg: None

    # ── životní cyklus ────────────────────────────────────────

    def connect(self) -> None:
        """Spustí backend a připraví session. Blokuje."""
        raise NotImplementedError

    def stop(self) -> None:
        """Ukončí backend. Nesmí vyhodit výjimku."""

    # ── analýza ───────────────────────────────────────────────

    def analyze(self, request: AnalysisRequest) -> str:
        """Zpracuje zprávu uživatele, text posílá přes on_text. Vrací důvod konce tahu."""
        raise NotImplementedError

    def cancel(self) -> None:
        """Přeruší běžící analýzu."""

    def respond_permission(self, request_id: Any, option_id: str | None) -> None:
        """Odpověď na žádost o povolení nástroje (jen Kiro)."""

    # ── modely ────────────────────────────────────────────────

    def available_models(self) -> list[ModelOption]:
        return []

    def current_model(self) -> str | None:
        return None

    def supports_model_switching(self) -> bool:
        return False

    def set_model(self, model_id: str) -> None:
        raise BackendError("Tento backend neumí přepnout model.")

    # ── stav ──────────────────────────────────────────────────

    def status_text(self) -> str:
        return "Připojeno"

    @property
    def credits_used(self) -> float:
        return 0.0

    @property
    def credit_unit(self) -> str:
        return ""


# ─────────────────────────────────────────────────────────────
# Kiro
# ─────────────────────────────────────────────────────────────


def build_kiro_blocks(request: AnalysisRequest, embedded_context: bool) -> list[dict[str, Any]]:
    """ACP content bloky pro prompt - soubory jdou do textu, resource blok jen když ho agent umí."""
    if not request.files:
        return [text_block(request.text.strip())]

    file_sections = "\n\n".join(
        f"Soubor k analýze: `{f.name}`\n\n```\n{f.content}\n```" for f in request.files
    )
    blocks = [text_block(f"{request.instruction}\n\n{file_sections}")]
    # kiro-cli 2.16.2 embeddedContext neumí - pak by resource blok odmítl
    if embedded_context:
        for f in request.files:
            blocks.append(resource_block(f.path or Path(f.name), f.content))
    return blocks


class KiroBackend(Backend):
    """Kiro agent `codefender` přes kiro-cli (ACP)."""

    kind = KIRO
    emits_kb_proposals = True
    has_credits = True

    def __init__(self, workspace: Path, cli_path: str | None = None) -> None:
        super().__init__()
        self.client = AcpClient(workspace=workspace, cli_path=cli_path)
        # přes lambdy - GUI si callbacky backendu nastavuje až po vytvoření
        self.client.on_text = lambda text: self.on_text(text)
        self.client.on_tool_call = lambda title, status: self.on_tool_call(title, status)
        self.client.on_turn_end = lambda reason: self.on_turn_end(reason)
        self.client.on_permission_request = (
            lambda rid, tool, opts: self.on_permission_request(rid, tool, opts)
        )
        self.client.on_models_changed = lambda: self.on_models_changed()
        self.client.on_credits_changed = lambda: self.on_credits_changed()
        self.client.on_log = lambda message: self.on_log(message)

    def connect(self) -> None:
        try:
            self.client.start()
            self.client.initialize()
            self.client.new_session()
        except AcpError as exc:
            tail = self.client.stderr_tail()
            if tail and not isinstance(exc, KiroCliNotFoundError):
                raise AcpError(f"{exc}\n\nVýstup kiro-cli:\n{tail}") from exc
            raise

    def stop(self) -> None:
        try:
            self.client.stop()
        except Exception:  # noqa: BLE001 - zavírání nesmí shodit GUI
            pass

    def analyze(self, request: AnalysisRequest) -> str:
        blocks = build_kiro_blocks(request, self.client.supports_embedded_context())
        return self.client.prompt(blocks)

    def cancel(self) -> None:
        self.client.cancel()

    def respond_permission(self, request_id: Any, option_id: str | None) -> None:
        self.client.respond_permission(request_id, option_id)

    def available_models(self) -> list[ModelOption]:
        return self.client.available_models()

    def current_model(self) -> str | None:
        return self.client.current_model()

    def supports_model_switching(self) -> bool:
        return self.client.supports_model_switching()

    def set_model(self, model_id: str) -> None:
        self.client.set_model(model_id)

    def status_text(self) -> str:
        name = self.client.agent_info.get("name", "kiro-cli")
        version = self.client.agent_info.get("version", "")
        return f"Připojeno · {name} {version}".strip()

    @property
    def credits_used(self) -> float:
        return self.client.session_credits_used

    @property
    def credit_unit(self) -> str:
        return self.client.credit_unit
