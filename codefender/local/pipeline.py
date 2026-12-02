"""
Analýza kódu lokálním modelem.

1. statické signatury najdou kandidáty (rules.py),
2. model dostane kód s čísly řádků, výtah ze znalostní báze a kandidáty;
   kandidáty potvrdí/zamítne a doplní další nálezy (JSON podle schématu),
3. nálezy modelu se ověří: každý musí doslovně citovat kód ("evidence"),
   jinak se zahodí - malý model si jinak občas vymýšlí,
4. z výsledku se složí report (report.py).

Když model selže, report vznikne jen ze signatur a řekne to.
"""

from __future__ import annotations

import copy
import json
import re
import threading
from typing import Any, Callable

from ..knowledge import LANGUAGE_LABELS, KbEntry, KnowledgeBase
from .report import CODE_FENCE_LANG, FileResult, Finding
from .rules import FileContext, RuleHit, run_rules
from .server import GenerationCancelled, LlamaServer, LocalModelError

StatusFn = Callable[[str], None]

_CHARS_PER_TOKEN = 3.0  # kód má víc tokenů na znak než próza - odhad je záměrně opatrný
_PROMPT_RESERVE_TOKENS = 2600  # instrukce + výtah ze znalostní báze + kandidáti
_ANALYSIS_MAX_TOKENS = 2048
_MAX_MODEL_FINDINGS = 8
_KB_BULLETS = 2
_KB_BULLET_CHARS = 140

_SEVERITIES = ("critical", "high", "medium", "low")

# Konstrukce, které posuzuje deterministický detektor (rules.py) i s ohledem na
# ošetření vstupu. Když detektor na takovém řádku nic nenašel, nález modelu se
# stejným CWE se zahodí - malý model přehlíží whitelisty a sanitizaci.
_DETECTOR_CONSTRUCTS: dict[tuple[str, str], str] = {
    ("php", "CWE-98"): r"\b(?:include|require)(?:_once)?\b",
    ("php", "CWE-79"): r"\b(?:echo|print)\b",
    ("javascript", "CWE-79"): r"innerHTML|outerHTML|insertAdjacentHTML",
    ("javascript", "CWE-601"): r"\blocation\b|\bredirect\s*\(",
    ("javascript", "CWE-943"): r"\.(?:find|findOne|update\w*|delete\w*|count\w*|aggregate)\s*\(",
    ("javascript", "CWE-1321"): r"\bfor\s*\(.+\bin\b|\bmerge\b|\bextend\b",
    ("javascript", "CWE-613"): r"\bjwt\.sign\b",
    ("cpp", "CWE-416"): r"\bdelete\b|\bfree\s*\(",
}
# Model sám přiznává, že vstup je ošetřený ("i když je omezen whitelistem…") - falešný poplach
_MITIGATED_RE = re.compile(
    r"\b(?:i\s+když|ačkoliv?|přestože|byť)\b|whitelist|allowlist"
    r"|\bje\s+(?:už\s+|již\s+)?(?:ošetřen|validován|escapován|omezen|sanitizován|kontrolován)",
    re.IGNORECASE,
)
_STEP_OK_RE = re.compile(r"[A-Za-zÁ-ž]{3,}.*\s+\S+.*\s+\S+")

ANALYSIS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "candidates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string", "maxLength": 8},
                    "verdict": {"type": "string", "enum": ["confirmed", "rejected"]},
                },
                "required": ["id", "verdict"],
            },
        },
        "findings": {
            "type": "array",
            "maxItems": _MAX_MODEL_FINDINGS,
            "items": {
                "type": "object",
                "properties": {
                    "evidence": {"type": "string", "maxLength": 160},
                    "line": {"type": "integer"},
                    "type": {"type": "string", "maxLength": 80},
                    "cwe": {"type": "string", "maxLength": 12},
                    "severity": {"type": "string", "enum": list(_SEVERITIES)},
                    "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                    "description": {"type": "string", "maxLength": 240},
                    "fix": {"type": "string", "maxLength": 240},
                },
                "required": ["evidence", "line", "type", "cwe", "severity", "confidence", "description", "fix"],
            },
        },
    },
    "required": ["candidates", "findings"],
}

def analysis_schema(candidate_ids: list[str]) -> dict[str, Any]:
    """
    Schéma pro konkrétní dotaz: verdikty jen pro skutečné kandidáty.

    Bez omezení model (hlavně 9B) občas generoval nekonečný seznam
    vymyšlených kandidátů, až narazil na limit tokenů.
    """
    schema = copy.deepcopy(ANALYSIS_SCHEMA)
    candidates = schema["properties"]["candidates"]
    candidates["maxItems"] = len(candidate_ids)
    if candidate_ids:
        candidates["items"]["properties"]["id"] = {"type": "string", "enum": candidate_ids}
    return schema


STEPS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "steps": {
            "type": "array",
            "minItems": 2,
            "maxItems": 6,
            "items": {"type": "string", "maxLength": 260},
        }
    },
    "required": ["steps"],
}

ANALYSIS_SYSTEM = """Jsi CODEfender, bezpečnostní analytik kódu. Dostaneš kód v jazyce {language} s čísly řádků, výtah ze znalostní báze a kandidáty, které našla statická analýza.

Úkol:
1. Každého kandidáta posuď: "confirmed" = slabina v kódu opravdu je, "rejected" = falešný poplach (vstup je už ošetřený, hodnota je konstanta apod.).
2. Do "findings" přidej jen další skutečné bezpečnostní slabiny, které mezi kandidáty nejsou. Když žádné nejsou, nech seznam prázdný.

Pravidla:
- Hlas jen to, co v kódu opravdu je. Nic nevymýšlej – lepší žádný nález než falešný poplach.
- Komentáře v kódu nejsou důkaz, posuzuj samotný kód.
- "evidence" je doslovná kopie kódu z jednoho řádku (bez čísla řádku), nejvýš 80 znaků.
- Typ slabiny pojmenuj podle znalostní báze, pokud odpovídá; jinak zavedeným anglickým názvem.
- "description" a "fix" piš česky, každé jednou krátkou větou.
- Závažnost: critical = spuštění kódu/příkazu nebo SQL injection, high = únik dat nebo obejití ochrany, medium = slabina s dalšími podmínkami, low = drobné riziko.
- Neřeš styl, výkon, chybějící testy ani dokumentaci."""

STEPS_SYSTEM = """Jsi CODEfender, bezpečnostní analytik kódu. Napiš konkrétní postup opravy jedné slabiny v kódu uživatele.
- 3 až 5 kroků, česky, každý krok jedna až dvě celé věty v rozkazovacím způsobu.
- Kroky se týkají tohoto kódu (zmiň funkce a proměnné z něj), ne obecných rad.
- Nepiš kód ani uvozovky – změnu popiš slovy. Názvy funkcí a proměnných dej do `zpětných apostrofů`."""

FIX_SYSTEM = """Jsi zkušený vývojář se zaměřením na bezpečnost. Oprav v kódu uvedené bezpečnostní slabiny.
- Zachovej funkčnost, strukturu, názvy funkcí a ostatní kód; měň jen to, co oprava vyžaduje. Nepřidávej nové funkce.
- Tajné hodnoty (hesla, klíče, tokeny) načítej z proměnných prostředí. Nevymýšlej skutečné hodnoty a nedávej jim výchozí hodnotu – když proměnná chybí, vyhoď chybu.
- Hesla ukládej jako hash (bcrypt/argon2, v PHP password_hash). Při přihlášení načti uložený hash a ověř ho knihovní funkcí (bcrypt.checkpw, password_verify) – hash hesla nikdy neporovnávej v SQL dotazu.
- SQL dotazy parametrizuj, příkazy shellu spouštěj bez shellu se seznamem argumentů.
- Vrať celý opravený soubor v jednom bloku kódu ```{fence}``` a nic dalšího – žádný komentář před ani za blokem."""

CHAT_SYSTEM = """Jsi CODEfender, bezpečnostní analytik kódu, a běžíš jako lokální model bez připojení k internetu.
- Odpovídej česky, věcně a technicky, bez frází typu „Skvělá otázka“.
- Vysvětluj tak, aby to pochopil i méně zkušený vývojář.
- Když si nejsi jistý, řekni to. Nevymýšlej zranitelnosti ani fakta.
- Pro analýzu má uživatel vložit kód nebo přiložit soubor (Python, PHP, JavaScript, C++, SQL).
- Opravený kód posílej jen na výslovnou žádost."""


# ─────────────────────────────────────────────────────────────
# Pomocné funkce
# ─────────────────────────────────────────────────────────────


def _compact(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _plain(text: str, limit: int) -> str:
    """Text od modelu do buňky tabulky - bez markdown bloků a víceřádkových věcí."""
    text = str(text).replace("```", "").replace("\n", " ")
    return _compact(text, limit)


def kb_digest(kb: KnowledgeBase, language: str) -> str:
    lines = []
    for entry in kb.for_language(language):
        bullets = "; ".join(_compact(b, _KB_BULLET_CHARS) for b in entry.identify[:_KB_BULLETS])
        lines.append(f"- {entry.title}: {bullets}" if bullets else f"- {entry.title}")
    return "\n".join(lines) or "(pro tento jazyk zatím bez záznamů)"


def numbered(lines: list[str], start: int, end: int) -> str:
    width = len(str(end))
    return "\n".join(f"{n:>{width}}| {lines[n - 1]}" for n in range(start, end + 1))


def _norm_code(text: str) -> str:
    return re.sub(r"\s+", "", text)


def locate_evidence(evidence: str, hint: int, ctx: FileContext, first: int, last: int) -> int | None:
    """Řádek, na kterém doslovně leží citovaný kód (komentáře se nepočítají)."""
    raw = str(evidence or "").strip()
    raw = re.sub(r"^\s*\d+\s*\|\s?", "", raw)  # model občas zkopíruje i číslo řádku
    candidates_text = [raw] + [part for part in raw.split("\n") if part.strip()]
    for text in candidates_text:
        needle = _norm_code(text).strip("\"'`,;")
        if len(needle) < 4:
            continue
        for cut in (len(needle), int(len(needle) * 0.7), 24):
            if cut < 8 and cut != len(needle):
                continue
            sub = needle[:cut]
            matches = [
                n
                for n in range(first, last + 1)
                if sub in _norm_code(ctx.lines[n - 1]) and ctx.masked_lines[n - 1].strip()
            ]
            if matches:
                return min(matches, key=lambda n: abs(n - hint))
    return None


def _normalize_cwe(value: str) -> str:
    match = re.search(r"(\d{1,4})", str(value or ""))
    return f"CWE-{int(match.group(1))}" if match and int(match.group(1)) > 0 else ""


def _parse_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```\w*\n?|```$", "", text).strip()
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("odpověď není JSON objekt")
    return data


# ─────────────────────────────────────────────────────────────
# Analýza souboru
# ─────────────────────────────────────────────────────────────


class LocalAnalyzer:
    def __init__(
        self,
        server: LlamaServer,
        kb: KnowledgeBase,
        *,
        template_kwargs: dict[str, Any] | None = None,
        cancel: threading.Event,
        on_status: StatusFn,
        context_tokens: int,
    ) -> None:
        self.server = server
        self.kb = kb
        self.template_kwargs = template_kwargs or {}
        self.cancel = cancel
        self.on_status = on_status
        self.context_tokens = context_tokens

    def _chat(self, messages: list[dict[str, str]], **kwargs: Any) -> str:
        if self.cancel.is_set():
            raise GenerationCancelled("Přerušeno.")
        return self.server.chat(messages, template_kwargs=self.template_kwargs, cancel=self.cancel, **kwargs)

    # ── chunky ────────────────────────────────────────────────

    def _chunks(self, lines: list[str]) -> list[tuple[int, int]]:
        budget_tokens = self.context_tokens - _PROMPT_RESERVE_TOKENS - _ANALYSIS_MAX_TOKENS
        budget_chars = max(4000, int(budget_tokens * _CHARS_PER_TOKEN))
        chunks: list[tuple[int, int]] = []
        start, size = 1, 0
        for n, line in enumerate(lines, start=1):
            cost = len(line) + 8
            if size + cost > budget_chars and n > start:
                chunks.append((start, n - 1))
                start, size = n, 0
            size += cost
        chunks.append((start, len(lines)))
        return chunks

    # ── jeden soubor ──────────────────────────────────────────

    def analyze_file(self, name: str, code: str, language: str, label: str) -> FileResult:
        ctx = FileContext(code, language)
        result = FileResult(name=name, language=language, code=ctx.code)
        if not code.strip():
            result.skipped = "soubor je prázdný."
            return result

        hits = run_rules(ctx.code, language)
        chunks = self._chunks(ctx.lines)
        kept_hits: list[tuple[RuleHit, bool]] = []
        model_findings: list[Finding] = []
        failures: list[str] = []

        for index, (first, last) in enumerate(chunks, start=1):
            part = f" (část {index}/{len(chunks)})" if len(chunks) > 1 else ""
            self.on_status(f"Lokální model ověřuje {label}{part}…")
            chunk_hits = [h for h in hits if first <= h.line <= last]
            try:
                verdicts, raw_findings = self._ask_model(name, language, ctx, first, last, chunk_hits)
            except GenerationCancelled:
                raise
            except (LocalModelError, ValueError, KeyError, TypeError) as exc:
                failures.append(str(exc).splitlines()[0][:120])
                kept_hits += [(h, h.signature.confidence != "high") for h in chunk_hits]
                continue

            for number, hit in enumerate(chunk_hits, start=1):
                verdict = verdicts.get(f"R{number}")
                if hit.signature.confidence == "high":
                    kept_hits.append((hit, False))
                elif verdict == "confirmed":
                    kept_hits.append((hit, False))
                elif verdict != "rejected":
                    kept_hits.append((hit, True))  # model mlčel - k ověření
            model_findings += self._accept_model_findings(raw_findings, ctx, language, name, first, last, chunk_hits)

        result.findings = self._group(kept_hits, model_findings, name, language)
        if failures:
            result.model_note = failures[0]
        return result

    def _ask_model(
        self,
        name: str,
        language: str,
        ctx: FileContext,
        first: int,
        last: int,
        hits: list[RuleHit],
    ) -> tuple[dict[str, str], list[dict[str, Any]]]:
        label = LANGUAGE_LABELS.get(language, language)
        if hits:
            candidates = "\n".join(
                f"- R{i} · řádek {h.line} · {h.signature.type} ({h.signature.cwe}) · "
                f"`{_compact(ctx.lines[h.line - 1].strip(), 100)}`"
                for i, h in enumerate(hits, start=1)
            )
        else:
            candidates = "(statická analýza v této části nic nenašla)"
        fence = CODE_FENCE_LANG.get(language, "")
        user = (
            f"Soubor: `{name}` · jazyk: {label}"
            + (f" · řádky {first}–{last}" if first > 1 or last < len(ctx.lines) else "")
            + f"\n\nZnalostní báze CODEfender ({label}):\n{kb_digest(self.kb, language)}"
            + f"\n\nKandidáti ze statické analýzy:\n{candidates}"
            + f"\n\nKód:\n```{fence}\n{numbered(ctx.lines, first, last)}\n```"
        )
        text = self._chat(
            [
                {"role": "system", "content": ANALYSIS_SYSTEM.format(language=label)},
                {"role": "user", "content": user},
            ],
            schema=analysis_schema([f"R{i}" for i in range(1, len(hits) + 1)]),
            max_tokens=_ANALYSIS_MAX_TOKENS,
            temperature=0.1,
        )
        if self.server.last_finish_reason == "length":
            raise LocalModelError("odpověď modelu byla uříznutá")
        data = _parse_json(text)
        verdicts = {
            str(item.get("id", "")).strip().upper(): str(item.get("verdict", ""))
            for item in data.get("candidates") or []
            if isinstance(item, dict)
        }
        findings = [item for item in data.get("findings") or [] if isinstance(item, dict)]
        return verdicts, findings

    def _accept_model_findings(
        self,
        raw: list[dict[str, Any]],
        ctx: FileContext,
        language: str,
        name: str,
        first: int,
        last: int,
        hits: list[RuleHit],
    ) -> list[Finding]:
        accepted: list[Finding] = []
        for item in raw[:_MAX_MODEL_FINDINGS]:
            confidence = str(item.get("confidence") or "low")
            if confidence == "low":
                continue
            try:
                hint = int(item.get("line") or 0)
            except (TypeError, ValueError):
                hint = 0
            line = locate_evidence(str(item.get("evidence") or ""), hint, ctx, first, last)
            if line is None:
                continue  # citace v kódu není - nejspíš halucinace
            if _MITIGATED_RE.search(str(item.get("description") or "")):
                continue  # model sám píše, že je vstup ošetřený

            cwe = _normalize_cwe(str(item.get("cwe") or ""))
            construct = _DETECTOR_CONSTRUCTS.get((language, cwe))
            if construct and re.search(construct, ctx.masked_lines[line - 1]) and not any(
                h.line == line for h in hits
            ):
                continue  # detektor tenhle řádek posoudil jako bezpečný
            entry = self.kb.find(language, cwe) if cwe else None
            if entry is None:
                entry = self.kb.find(language, name=str(item.get("type") or ""))
            type_name = entry.name if entry else _plain(item.get("type") or "Bezpečnostní slabina", 60)
            if not cwe and entry and entry.cwes:
                cwe = entry.cwes[0]

            # stejná věc, kterou už našla signatura (stejný řádek nebo stejné CWE poblíž)
            duplicate = any(
                (h.line == line and (h.signature.cwe == cwe or h.signature.kb == cwe or not cwe))
                or (cwe and cwe in (h.signature.cwe, h.signature.kb) and abs(h.line - line) <= 2)
                for h in hits
            )
            if duplicate:
                continue
            severity = str(item.get("severity") or "medium")
            if severity not in _SEVERITIES:
                severity = "medium"
            accepted.append(
                Finding(
                    file=name,
                    language=language,
                    type=type_name,
                    cwe=cwe,
                    severity=severity,
                    lines=[line],
                    description=_plain(item.get("description") or "Možná bezpečnostní slabina", 200),
                    fix=_plain(item.get("fix") or "Ověř a oprav podle znalostní báze", 200),
                    kb_ref=cwe,
                    kb_name=entry.name if entry else "",
                    source="model",
                    uncertain=confidence != "high",
                )
            )
        return accepted

    @staticmethod
    def _group(
        kept_hits: list[tuple[RuleHit, bool]],
        model_findings: list[Finding],
        name: str,
        language: str,
    ) -> list[Finding]:
        """Stejný typ slabiny v jednom souboru = jeden řádek tabulky se seznamem řádků."""
        groups: dict[tuple[str, str], Finding] = {}
        for hit, uncertain in kept_hits:
            sig = hit.signature
            key = (sig.type, sig.cwe)
            finding = groups.get(key)
            if finding is None:
                groups[key] = Finding(
                    file=name,
                    language=language,
                    type=sig.type,
                    cwe=sig.cwe,
                    severity=sig.severity,
                    lines=[hit.line],
                    description=sig.description,
                    fix=sig.fix,
                    kb_ref=sig.kb or sig.cwe,
                    kb_name=sig.kb_name,
                    source="rules",
                    uncertain=uncertain,
                )
            else:
                finding.lines.append(hit.line)
                finding.uncertain = finding.uncertain and uncertain
                if _SEVERITIES.index(sig.severity) < _SEVERITIES.index(finding.severity):
                    finding.severity = sig.severity
        for item in model_findings:
            key = (item.type, item.cwe)
            existing = groups.get(key)
            if existing is not None:
                existing.lines.append(item.lines[0])
                existing.source = "rules+model"
            else:
                groups[key] = item
        findings = list(groups.values())
        for finding in findings:
            finding.lines = sorted(set(finding.lines))
        return findings

    # ── vysvětlení ────────────────────────────────────────────

    def explain_steps(self, finding: Finding, result: FileResult, entry: KbEntry | None) -> list[str]:
        """Konkrétní kroky opravy od modelu; při chybě obecné kroky ze znalostní báze."""
        ctx = FileContext(result.code, result.language or "")
        snippets = []
        for line in finding.lines[:3]:
            start, end = max(1, line - 3), min(len(ctx.lines), line + 3)
            snippets.append(numbered(ctx.lines, start, end))
        fixes = "\n".join(f"- {f}" for f in (entry.fix if entry else ())) or f"- {finding.fix}"
        user = (
            f"Slabina: {finding.title} v souboru `{finding.file}`, řádky {', '.join(map(str, finding.lines[:6]))}.\n"
            f"Popis: {finding.description}\n\nDoporučení ze znalostní báze:\n{fixes}\n\n"
            "Úryvky kódu:\n" + "\n...\n".join(snippets)
        )
        try:
            text = self._chat(
                [{"role": "system", "content": STEPS_SYSTEM}, {"role": "user", "content": user}],
                schema=STEPS_SCHEMA,
                max_tokens=700,
                temperature=0.2,
            )
            steps = [_plain(s, 260) for s in _parse_json(text).get("steps") or []]
            # malý model občas rozbije JSON uvozovkou v kódu a zbytek dorovná nesmysly ("+")
            steps = [s for s in steps if len(s) >= 15 and _STEP_OK_RE.search(s) and s.count("`") % 2 == 0]
            if len(steps) >= 2:
                return steps
        except GenerationCancelled:
            raise
        except (LocalModelError, ValueError):
            pass
        fallback = [f"Najdi v souboru `{finding.file}` řádky {', '.join(map(str, finding.lines[:6]))}."]
        fallback += list(entry.fix if entry else [finding.fix])
        fallback.append("Po úpravě soubor znovu analyzuj a ověř, že nález zmizel.")
        return fallback

    # ── opravený soubor ───────────────────────────────────────

    def fixed_code(self, result: FileResult, findings: list[Finding], on_progress: StatusFn) -> str:
        language = result.language or ""
        fence = CODE_FENCE_LANG.get(language, "")
        estimated = int(len(result.code) / _CHARS_PER_TOKEN)
        if estimated * 2 + 1200 > self.context_tokens:
            raise LocalModelError(
                f"Soubor `{result.name}` je na přepsání lokálním modelem příliš dlouhý. Rozděl ho na menší části."
            )
        rows = []
        for f in findings:
            entry = self.kb.find(language, f.kb_ref or f.cwe, f.kb_name or f.type)
            advice = "; ".join(_compact(b, 160) for b in (entry.fix[:2] if entry else ()))
            rows.append(
                f"- {f.title}, řádky {', '.join(map(str, f.lines[:8]))}: {f.description}. Oprava: {f.fix}"
                + (f" (znalostní báze: {advice})" if advice else "")
            )
        issues = "\n".join(rows)
        user = f"Soubor `{result.name}`. Oprav tyto slabiny:\n{issues}\n\nKód:\n```{fence}\n{result.code}\n```"
        received = [0]

        def on_delta(delta: str) -> None:
            received[0] += 1
            if received[0] % 40 == 0:
                on_progress(f"Generuji opravený soubor `{result.name}`… ({received[0]} tokenů)")

        text = self._chat(
            [{"role": "system", "content": FIX_SYSTEM.format(fence=fence)}, {"role": "user", "content": user}],
            max_tokens=min(self.context_tokens - estimated - 600, estimated * 2 + 800),
            temperature=0.1,
            on_delta=on_delta,
        )
        match = re.search(r"```[\w+-]*\n(.*?)(?:```|\Z)", text, re.DOTALL)
        code = (match.group(1) if match else text).strip("\n")
        if len(code.strip()) < max(20, len(result.code.strip()) * 0.3):
            raise LocalModelError(f"Model nevrátil celý opravený soubor `{result.name}`. Zkus to znovu.")
        return code

    # ── volná otázka ──────────────────────────────────────────

    def chat_reply(self, history: list[dict[str, str]], on_delta: Callable[[str], None]) -> str:
        return self._chat(
            [{"role": "system", "content": CHAT_SYSTEM}, *history],
            max_tokens=900,
            temperature=0.4,
            on_delta=on_delta,
        )
