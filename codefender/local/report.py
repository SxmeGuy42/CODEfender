"""
Report lokálního režimu - skládá ho aplikace, ne model.

Struktura přesně odpovídá .kiro/steering/output-format.md (souhrn, počty
podle závažnosti, hodnocení rizika, jedna tabulka nálezů, závěrečná otázka;
vysvětlení nálezu ve třech částech; opravená verze souboru). Model dodává
jen data, takže formát nemůže "ujet".
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..knowledge import KbEntry

SEVERITY_LABELS = {
    "critical": "🔴 Kritická",
    "high": "🟠 Vysoká",
    "medium": "🟡 Střední",
    "low": "🟢 Nízká",
}
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}

CODE_FENCE_LANG = {
    "python": "python",
    "php": "php",
    "javascript": "javascript",
    "cpp": "cpp",
    "sql": "sql",
}

TABLE_HEADER = (
    "|📌 ID|📊 Závažnost|⚠️ Typ nebezpečí|🔍 Soubor ➟ řádek|✏️ Popis|🛡️ Doporučené řešení|\n"
    "|-|-|-|-|-|-|"
)
EXPLAIN_QUESTION = "Chceš vysvětlit typ nebezpečí a postup řešení konkrétního problému [stačí napsat ID]?"
CLEAN_LINE = "✅ Tento kód neobsahuje žádné chyby ani bezpečnostní rizika."
LOCAL_NOTE = "Kontrolu provedl lokální model se statickými signaturami – výsledek ber jako orientační."


@dataclass
class Finding:
    file: str
    language: str
    type: str
    cwe: str
    severity: str
    lines: list[int]
    description: str
    fix: str
    kb_ref: str = ""
    kb_name: str = ""
    source: str = "rules"  # rules | model | rules+model
    uncertain: bool = False

    @property
    def title(self) -> str:
        return f"{self.type} ({self.cwe})" if self.cwe else self.type


@dataclass
class FileResult:
    name: str
    language: str | None
    code: str
    findings: list[Finding] = field(default_factory=list)
    skipped: str = ""  # proč se soubor neanalyzoval
    model_note: str = ""  # proč model nálezy neověřil (jen signatury)


def _cell(text: str) -> str:
    return " ".join(str(text).split()).replace("|", "\\|")


def format_lines(lines: list[int], limit: int = 6) -> str:
    ordered = sorted(set(lines))
    shown = ", ".join(str(n) for n in ordered[:limit])
    return shown + (f", … (+{len(ordered) - limit})" if len(ordered) > limit else "")


def sorted_findings(results: list[FileResult]) -> list[Finding]:
    order = {r.name: i for i, r in enumerate(results)}
    findings = [f for r in results for f in r.findings]
    return sorted(findings, key=lambda f: (SEVERITY_ORDER.get(f.severity, 9), order.get(f.file, 0), min(f.lines or [0])))


def _risk_text(result: FileResult) -> str:
    worst = min((SEVERITY_ORDER.get(f.severity, 9) for f in result.findings), default=9)
    types: list[str] = []
    for finding in sorted(result.findings, key=lambda f: SEVERITY_ORDER.get(f.severity, 9)):
        if finding.type not in types:
            types.append(finding.type)
    listed = ", ".join(types[:3]) + (" a další" if len(types) > 3 else "")
    if worst == 0:
        text = f"Kritické riziko – {listed}. Kód v této podobě nenasazuj, kritické nálezy oprav jako první."
    elif worst == 1:
        text = f"Vysoké riziko – {listed}. Doporučuji opravit před nasazením."
    elif worst == 2:
        text = f"Střední riziko – {listed}. Oprava je vhodná, zneužití ale vyžaduje další podmínky."
    else:
        text = f"Nízké riziko – {listed}."
    if result.model_note:
        text += f" Lokální model nálezy neověřil ({result.model_note}), report vychází jen ze statických signatur."
    elif any(f.uncertain for f in result.findings):
        text += " Nálezy označené „k ověření“ závisí na kontextu, který v souboru není vidět."
    return text + " Analýzu provedl lokální model, výsledek ber jako orientační."


def _summary_line(result: FileResult, multi: bool) -> str:
    language = result.language or "?"
    if multi:
        return f"*Analyzovaný soubor* `{result.name}` [{language}]"
    return f"*Analyzovaný soubor* [{language}]"


def _summary(result: FileResult, multi: bool) -> str:
    head = _summary_line(result, multi)
    if not result.findings:
        note = LOCAL_NOTE
        if result.model_note:
            note = f"Lokální model kód neověřil ({result.model_note}) – výsledek vychází jen ze statických signatur."
        return f"{head}\n\n{CLEAN_LINE}\n\n*{note}*"

    counts = {key: 0 for key in SEVERITY_LABELS}
    for finding in result.findings:
        counts[finding.severity] = counts.get(finding.severity, 0) + 1
    rows = "\n\n".join(f"{SEVERITY_LABELS[key]} ➟ [{counts[key]}]" for key in SEVERITY_LABELS)
    return (
        f"{head}\n\n"
        "Celkový počet nálezů dle závažnosti:\n\n"
        f"{rows}\n\n"
        "Celkové hodnocení rizika:\n\n"
        f"*{_risk_text(result)}*"
    )


def render_report(results: list[FileResult]) -> tuple[str, list[Finding]]:
    """Report + nálezy v pořadí jejich ID (index 0 = ID 1)."""
    analyzed = [r for r in results if not r.skipped]
    skipped = [r for r in results if r.skipped]
    multi = len(results) > 1

    parts: list[str] = [f"⚠️ Soubor `{r.name}` jsem přeskočil – {r.skipped}" for r in skipped]
    clean = [r for r in analyzed if not r.findings]
    dirty = [r for r in analyzed if r.findings]
    parts += [_summary(r, multi) for r in clean + dirty]

    findings = sorted_findings(dirty)
    if findings:
        rows = []
        for index, finding in enumerate(findings, start=1):
            description = finding.description
            if finding.uncertain:
                description = f"⚠️ k ověření – {description}"
            rows.append(
                f"|{index}|{SEVERITY_LABELS.get(finding.severity, finding.severity)}|{_cell(finding.type)}"
                f"|{_cell(finding.file)} ➟ {format_lines(finding.lines)}|{_cell(description)}|{_cell(finding.fix)}|"
            )
        parts.append(TABLE_HEADER + "\n" + "\n".join(rows))
        parts.append(EXPLAIN_QUESTION)

    return "\n\n".join(parts), findings


def render_explanation(
    finding: Finding,
    entry: KbEntry | None,
    steps: list[str],
    *,
    heading: str = "",
) -> str:
    """Vysvětlení nálezu: Typ problému, Řešení, Postup (output-format.md bod 3)."""
    kind = f"**{finding.title}**"
    general = entry.description if entry and entry.description else ""
    where = (
        f"V souboru `{finding.file}` na řádku {format_lines(finding.lines)}: {finding.description}."
        if len(finding.lines) == 1
        else f"V souboru `{finding.file}` na řádcích {format_lines(finding.lines)}: {finding.description}."
    )
    problem = f"{kind} – {general}\n\n{where}" if general else f"{kind}\n\n{where}"
    if finding.uncertain:
        problem += "\n\n⚠️ Nález je označený k ověření – záleží na tom, odkud hodnoty skutečně přicházejí."

    solutions = list(entry.fix) if entry and entry.fix else []
    if finding.fix and finding.fix not in solutions:
        solutions.insert(0, finding.fix)
    solution_text = "\n".join(f"- {item}" for item in solutions) or f"- {finding.fix}"

    step_text = "\n".join(f"{i}. {step}" for i, step in enumerate(steps, start=1))

    body = (
        f"**1. Typ problému**\n\n{problem}\n\n"
        f"**2. Řešení**\n\n{solution_text}\n\n"
        f"**3. Postup**\n\n{step_text}"
    )
    return f"{heading}\n\n{body}" if heading else body


def render_fix_question(files: list[str]) -> str:
    names = ", ".join(f"`{name}`" for name in files)
    noun = "opravený soubor" if len(files) == 1 else "opravené soubory"
    return f"Chceš, abych ti poslal {noun} {names}?"


def render_fixed_file(name: str, language: str, code: str) -> str:
    fence = CODE_FENCE_LANG.get(language, "")
    return f"*Opravená verze* `{name}` [{language}]:\n\n```{fence}\n{code.rstrip()}\n```"
