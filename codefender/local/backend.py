"""
LocalBackend - CODEfender nad lokálním modelem (llama.cpp).

Server se spouští při připojení backendu (start aplikace nebo přepnutí AI)
a končí s aplikací. Konverzace se řídí jednoduše podle toho, co uživatel
napíše:

* přiložené soubory / vložený kód → analýza a report,
* číslo nálezu (ID) → vysvětlení: typ problému, řešení, postup,
* "ano" po nabídce / "pošli opravený kód" → opravená verze souboru,
* cokoli jiného → krátká odpověď modelu (streamovaná).
"""

from __future__ import annotations

import re
import threading
from pathlib import Path

from ..acp_client import ModelOption
from ..backend import LOCAL, AnalysisRequest, Backend, BackendError
from ..knowledge import KnowledgeBase, normalize_language
from .pipeline import LocalAnalyzer
from .report import (
    FileResult,
    Finding,
    render_explanation,
    render_fix_question,
    render_fixed_file,
    render_report,
)
from .rules import guess_language, language_for_filename
from .runtime import (
    LocalSetupError,
    Manifest,
    ModelInfo,
    installed_models,
    installed_runtime,
    load_manifest,
    server_log_file,
)
from .server import GenerationCancelled, LlamaServer, LocalModelError

PASTED_NAME = "vlozeny_kod"
_UNSUPPORTED = "jazyk není podporovaný (Python, PHP, JavaScript, C++, SQL)."
_HISTORY_MESSAGES = 6
_WARMUP_PROMPT = "Zahřátí modelu, odpověz OK.\n" + "def check(value):\n    return value * 2 + 1\n" * 90

_ID_MESSAGE_RE = re.compile(
    r"^\s*(?:(?:id|vysvětli|vysvetli|rozepiš|rozepis|popiš|popis|ukaž|ukaz|nález|nalez|číslo|cislo|č\.)\s*)*"
    r"(\d+(?:\s*(?:,|;|\+|&|\ba\b|\band\b|\bi\b)\s*\d+)*)\s*[.!?]?\s*$",
    re.IGNORECASE,
)
_ALL_RE = re.compile(r"^\s*(?:vysvětli\s+|vysvetli\s+|rozepiš\s+|rozepis\s+)?(?:vše|vse|všechny|vsechny|všechno|vsechno|all)\s*[.!]?\s*$", re.I)
_YES_RE = re.compile(
    r"^\s*(?:ano|jo|jj|jop|yes|ok|okay|okej|pošli|posli|chci|prosím|prosim|určitě|urcite|dobře|dobre|klidně|klidne|sure)\b",
    re.IGNORECASE,
)
_FIX_RE = re.compile(r"opraven|\boprav\b|\bfix(?:ed)?\b", re.IGNORECASE)
_NO_RE = re.compile(r"^\s*(?:ne|nechci|no|nope|nepotřebuj\w*|nepotrebuj\w*|nemusíš|nemusis)\b", re.IGNORECASE)
_CODE_MARKERS_RE = re.compile(
    r"<\?php|#\s*include\s*[<\"]|^\s*(?:def|class|import|from)\s+\w|^\s*(?:function|const|let|var)\s+\w"
    r"|\bSELECT\b.+\bFROM\b|\bCREATE\s+(?:TABLE|PROCEDURE)\b",
    re.IGNORECASE | re.MULTILINE,
)


class LocalSetupRequired(BackendError):
    """Chybí runtime nebo model - GUI otevře okno MODELY."""

    def __init__(self, message: str, missing: str) -> None:
        super().__init__(message)
        self.missing = missing


def looks_like_code(text: str) -> bool:
    lines = [line for line in text.splitlines() if line.strip()]
    if _CODE_MARKERS_RE.search(text) and (len(lines) >= 2 or len(text) > 60):
        return True
    codeish = sum(1 for line in lines if re.search(r"[;{}]\s*$|\)\s*:\s*$|=\s*\S|\breturn\b", line))
    return codeish >= 3


class LocalBackend(Backend):
    kind = LOCAL

    def __init__(self, steering_dir: Path, model_id: str = "", device: str = "auto") -> None:
        super().__init__()
        self.steering_dir = Path(steering_dir)
        self.device = device if device in ("auto", "cpu") else "auto"
        self.model_id = model_id
        self.manifest: Manifest | None = None
        self.model: ModelInfo | None = None
        self.server: LlamaServer | None = None
        self.using_gpu = False
        self.context_tokens = 16384
        self._cancel = threading.Event()

        # stav konverzace pro navazující otázky
        self._results: list[FileResult] = []
        self._findings: list[Finding] = []  # index 0 = ID 1
        self._offered_fix: list[str] = []
        self._pending_code = ""
        self._history: list[dict[str, str]] = []

    # ── životní cyklus ────────────────────────────────────────

    def connect(self) -> None:
        try:
            self.manifest = load_manifest()
        except LocalSetupError as exc:
            raise BackendError(str(exc)) from exc
        runtime = installed_runtime(self.manifest)
        if runtime is None:
            raise LocalSetupRequired("Chybí runtime llama.cpp – stáhni ho v okně MODELY.", "runtime")
        models = installed_models(self.manifest)
        if not models:
            raise LocalSetupRequired("Není stažený žádný lokální model – vyber ho v okně MODELY.", "model")
        model = next((m for m in models if m.id == self.model_id), None)
        if model is None:
            model = next((m for m in models if m.id == self.manifest.default_model), models[0])
        self._start(model, runtime[1])

    def _start(self, model: ModelInfo, server_exe: Path) -> None:
        self._cancel.clear()
        attempts = [True, False] if self.device == "auto" else [False]
        last_error: Exception | None = None
        for use_gpu in attempts:
            where = "grafika" if use_gpu else "procesor"
            self.on_status(f"Načítám {model.name} do paměti ({where})…")
            server = LlamaServer(
                server_exe,
                model.path,
                context=model.context,
                use_gpu=use_gpu,
                log_path=server_log_file(),
            )
            try:
                server.start(timeout=420, cancel=self._cancel)
            except GenerationCancelled:
                raise
            except LocalModelError as exc:
                last_error = exc
                self.on_log(f"[local] start ({where}) selhal: {exc}")
                continue

            self.server, self.model, self.using_gpu = server, model, use_gpu
            self.model_id = model.id
            self.context_tokens = server.context_size()
            # první delší prompt kompiluje shadery grafiky (desítky sekund) - ať na
            # to nečeká až první analýza; ~1000 tokenů pokryje i velké dávky
            self.on_status("Zahřívám model… (poprvé to může trvat i minutu)")
            try:
                server.chat(
                    [{"role": "user", "content": _WARMUP_PROMPT}],
                    max_tokens=1,
                    template_kwargs=model.chat_template_kwargs,
                    cancel=self._cancel,
                )
            except GenerationCancelled:
                raise
            except LocalModelError:
                pass
            self.on_models_changed()
            return
        raise LocalModelError(f"Lokální model se nepodařilo spustit.\n\n{last_error}")

    def stop(self) -> None:
        self._cancel.set()
        server, self.server = self.server, None
        if server is not None:
            try:
                server.stop()
            except Exception:  # noqa: BLE001 - zavírání nesmí shodit GUI
                pass

    def cancel(self) -> None:
        self._cancel.set()
        if self.server is not None:
            self.server.cancel_requests()

    # ── modely ────────────────────────────────────────────────

    def _installed(self) -> list[ModelInfo]:
        return installed_models(self.manifest) if self.manifest else []

    def available_models(self) -> list[ModelOption]:
        return [ModelOption(id=m.id, name=m.label, description=m.hint) for m in self._installed()]

    def current_model(self) -> str | None:
        return self.model.id if self.model else None

    def supports_model_switching(self) -> bool:
        return len(self._installed()) > 1

    def set_model(self, model_id: str) -> None:
        model = next((m for m in self._installed() if m.id == model_id), None)
        if model is None or self.manifest is None:
            raise BackendError("Model není stažený.")
        runtime = installed_runtime(self.manifest)
        if runtime is None:
            raise LocalSetupRequired("Chybí runtime llama.cpp.", "runtime")
        if self.server is not None:
            self.server.stop()
            self.server = None
        self._start(model, runtime[1])

    def status_text(self) -> str:
        if self.model is None or self.server is None:
            return "Lokální model neběží"
        where = "GPU" if self.using_gpu else "CPU"
        return f"Offline · {self.model.name} · {where}"

    # ── zpracování zprávy ─────────────────────────────────────

    def analyze(self, request: AnalysisRequest) -> str:
        self._cancel.clear()
        if self.server is None or not self.server.running or self.model is None:
            raise LocalModelError("Lokální model neběží. Otevři MODELY, nebo přepni AI na Kiro.")

        analyzer = LocalAnalyzer(
            self.server,
            KnowledgeBase.load(self.steering_dir),
            template_kwargs=self.model.chat_template_kwargs,
            cancel=self._cancel,
            on_status=self.on_status,
            context_tokens=self.context_tokens,
        )
        try:
            reply = self._dispatch(analyzer, request)
        except GenerationCancelled:
            return "cancelled"
        if reply:
            self.on_text(reply)
        return "end_turn"

    def _dispatch(self, analyzer: LocalAnalyzer, request: AnalysisRequest) -> str:
        if request.files:
            self._pending_code = ""
            return self._analyze_files(analyzer, [(f.name, f.content, None) for f in request.files])

        typed = request.text.strip()

        if self._pending_code:
            language = normalize_language(typed.split()[0] if typed.split() else "")
            if language:
                code, self._pending_code = self._pending_code, ""
                return self._analyze_files(analyzer, [(PASTED_NAME, code, language)])

        if looks_like_code(typed):
            language = guess_language(typed)
            if language is None:
                self._pending_code = typed
                return (
                    "Nepoznal jsem, v jakém jazyce kód je. Napiš ho prosím (Python, PHP, JavaScript, C++ nebo SQL), "
                    "nebo kód přilož jako soubor s příponou."
                )
            self._pending_code = ""
            return self._analyze_files(analyzer, [(PASTED_NAME, typed, language)])

        ids = self._parse_ids(typed)
        if ids:
            return self._explain(analyzer, ids)

        if self._findings and ((_YES_RE.match(typed) and self._offered_fix) or _FIX_RE.search(typed)):
            files = self._offered_fix or list(dict.fromkeys(f.file for f in self._findings))
            return self._fixed(analyzer, files)

        if _NO_RE.match(typed) and self._offered_fix:
            self._offered_fix = []
            return "Rozumím. Až budeš chtít, pošli další kód k analýze."

        return self._chat(analyzer, typed)

    def _parse_ids(self, text: str) -> list[int]:
        if not self._findings or len(text) > 60:
            return []
        if _ALL_RE.match(text):
            return list(range(1, len(self._findings) + 1))
        match = _ID_MESSAGE_RE.match(text)
        if not match:
            return []
        ids = [int(n) for n in re.findall(r"\d+", match.group(1))]
        return [n for n in dict.fromkeys(ids) if 1 <= n <= len(self._findings)]

    # ── analýza ───────────────────────────────────────────────

    def _analyze_files(self, analyzer: LocalAnalyzer, files: list[tuple[str, str, str | None]]) -> str:
        results: list[FileResult] = []
        for index, (name, content, forced) in enumerate(files, start=1):
            language = forced or language_for_filename(name)
            if language is None:
                results.append(FileResult(name=name, language=None, code=content, skipped=_UNSUPPORTED))
                continue
            label = f"`{name}`" + (f" ({index}/{len(files)})" if len(files) > 1 else "")
            results.append(analyzer.analyze_file(name, content, language, label))

        report, findings = render_report(results)
        self._results, self._findings, self._offered_fix = results, findings, []
        self._remember("user", "Analyzuj kód: " + ", ".join(f"`{n}`" for n, _c, _l in files))
        self._remember("assistant", self._analysis_digest())
        return report

    def _analysis_digest(self) -> str:
        if not self._findings:
            return "Analýza nenašla žádné slabiny."
        rows = [
            f"ID {i}: {f.title} v `{f.file}` (řádky {', '.join(map(str, f.lines[:6]))}) – {f.description}"
            for i, f in enumerate(self._findings, start=1)
        ]
        return "Výsledek analýzy:\n" + "\n".join(rows)

    def _result_for(self, finding: Finding) -> FileResult:
        return next(r for r in self._results if r.name == finding.file)

    def _explain(self, analyzer: LocalAnalyzer, ids: list[int]) -> str:
        kb = analyzer.kb
        parts: list[str] = []
        files: list[str] = []
        for number in ids:
            finding = self._findings[number - 1]
            entry = kb.find(finding.language, finding.kb_ref or finding.cwe, finding.kb_name or finding.type)
            self.on_status(f"Připravuji vysvětlení ID {number}…")
            steps = analyzer.explain_steps(finding, self._result_for(finding), entry)
            heading = f"📌 **ID {number}**" if len(ids) > 1 else ""
            parts.append(render_explanation(finding, entry, steps, heading=heading))
            if finding.file not in files:
                files.append(finding.file)
        self._offered_fix = files
        self._remember("user", f"Vysvětli ID {', '.join(map(str, ids))}.")
        self._remember("assistant", "Vysvětlení nálezů " + ", ".join(map(str, ids)) + " odesláno.")
        return "\n\n".join(parts) + "\n\n" + render_fix_question(files)

    def _fixed(self, analyzer: LocalAnalyzer, files: list[str]) -> str:
        outputs: list[str] = []
        for name in files:
            result = next((r for r in self._results if r.name == name), None)
            findings = [f for f in self._findings if f.file == name]
            if result is None or not findings or not result.language:
                continue
            self.on_status(f"Generuji opravený soubor `{name}`…")
            code = analyzer.fixed_code(result, findings, self.on_status)
            outputs.append(render_fixed_file(name, result.language, code))
        self._offered_fix = []
        if not outputs:
            return "V posledně analyzovaných souborech není co opravit."
        self._remember("user", "Pošli opravený kód.")
        self._remember("assistant", "Opravená verze odeslána: " + ", ".join(f"`{n}`" for n in files))
        return "\n\n---\n\n".join(outputs)

    # ── volná otázka ──────────────────────────────────────────

    def _remember(self, role: str, content: str) -> None:
        self._history.append({"role": role, "content": content})
        del self._history[:-_HISTORY_MESSAGES]

    def _chat(self, analyzer: LocalAnalyzer, text: str) -> str:
        self.on_status("Lokální model odpovídá…")
        history = [*self._history, {"role": "user", "content": text}]
        reply = analyzer.chat_reply(history, self.on_text)
        self._remember("user", text)
        self._remember("assistant", reply)
        return ""  # text už odešel po kouscích přes on_text
