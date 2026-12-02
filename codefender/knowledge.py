"""
Znalostní báze CODEfenderu.

Čte `vulnerabilities-db.md` (hlavní databáze, spravuje ji člověk) a
`agent-vulnerabilities-db.md` (nové slabiny, které objevil agent) a umí do
druhého souboru bezpečně přidat nový záznam.

Agent do souborů sám nezapisuje. Kiro CLI nemá nástroj, který by šel omezit
na jediný soubor, a hlavně by agenta mohl k zápisu navést i text uvnitř
analyzovaného kódu (prompt injection → otrávená znalostní báze). Agent proto
novou slabinu jen navrhne strojově čitelným blokem

    ```codefender-kb
    {"language": "python", "name": "...", "cwe": "CWE-22", ...}
    ```

na konci odpovědi. Aplikace blok z odpovědi odstraní, návrh ověří (formát,
délky, CWE, duplicity), nechá ho potvrdit uživatelem a teprve potom ho
zapíše. Stejné soubory čte i lokální model (viz codefender/local/).

Modul neimportuje Qt.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path

MAIN_DB_NAME = "vulnerabilities-db.md"
AGENT_DB_NAME = "agent-vulnerabilities-db.md"

LANGUAGES = ("python", "php", "javascript", "cpp", "sql")

LANGUAGE_LABELS = {
    "python": "Python",
    "php": "PHP",
    "javascript": "JavaScript",
    "cpp": "C++",
    "sql": "SQL",
}

# nadpisy sekcí v agent-vulnerabilities-db.md
AGENT_SECTION_TITLES = {
    "python": "PYTHON",
    "php": "PHP",
    "javascript": "JAVASCRIPT / NODE.JS",
    "cpp": "C++",
    "sql": "SQL",
}

PLACEHOLDER = "*(Budou přidány nové slabiny, které agent během analýz objeví)*"

KB_BLOCK_TAG = "codefender-kb"
# víc návrhů v jedné odpovědi nedává smysl - spíš to značí, že se model zacyklil
MAX_PROPOSALS_PER_REPLY = 3

_LANGUAGE_ALIASES = {
    "python": "python",
    "py": "python",
    "php": "php",
    "javascript": "javascript",
    "js": "javascript",
    "typescript": "javascript",
    "ts": "javascript",
    "node": "javascript",
    "node.js": "javascript",
    "cpp": "cpp",
    "c++": "cpp",
    "c": "cpp",
    "sql": "sql",
    "tsql": "sql",
    "t-sql": "sql",
}

# ─────────────────────────────────────────────────────────────
# Parser markdownu
# ─────────────────────────────────────────────────────────────

_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_SECTION_RE = re.compile(r"^##\s+\*\*(.+?)\*\*\s*$")
_ENTRY_RE = re.compile(
    r"^####\s+\*\*\s*(\d+)\.\s+(.+?)\s*\*\*\s*(?:\[NOVÁ\s*[-–]\s*(\d{4}-\d{2}-\d{2})\])?\s*$"
)
_EMPTY_HEADING_RE = re.compile(r"^####\s*$")
_REFS_RE = re.compile(r"^(.*?)\s*\(([^()]*)\)\s*$")
_REF_OK_RE = re.compile(r"^(?:CWE-\d{1,5}|A\d{2}:\d{4})$", re.IGNORECASE)
_FIELD_RE = re.compile(r"^\*\*(Popis|Jak identifikovat|Jak vyřešit):\*\*\s*(.*)$")
_BULLET_RE = re.compile(r"^\s*[*-]\s+(.*\S)\s*$")
# v hlavní DB jsou znaky escapované několikanásobně (\\\\\\\* → *)
_UNESCAPE_RE = re.compile(r"\\+([*_\[\]])")


@dataclass(frozen=True)
class KbEntry:
    """Jeden záznam znalostní báze."""

    language: str
    number: int
    name: str
    refs: tuple[str, ...]  # ("CWE-89",), ("CWE-284", "A01:2025"), nebo ()
    description: str
    identify: tuple[str, ...]
    fix: tuple[str, ...]
    source: str  # "main" | "agent"
    added: str = ""  # datum z [NOVÁ - YYYY-MM-DD]

    @property
    def cwes(self) -> tuple[str, ...]:
        return tuple(r.upper() for r in self.refs if r.upper().startswith("CWE-"))

    @property
    def title(self) -> str:
        """'SQL Injection (CWE-89)' - jak je záznam nadepsaný v databázi."""
        return f"{self.name} ({', '.join(self.refs)})" if self.refs else self.name


def language_from_heading(title: str) -> str | None:
    """Nadpis sekce ('JAVASCRIPT / NODE.JS', 'SQL (napříč jazyky)') → id jazyka."""
    t = _unescape(title).strip().upper()
    if t.startswith("PYTHON"):
        return "python"
    if t.startswith("PHP"):
        return "php"
    if t.startswith(("JAVASCRIPT", "TYPESCRIPT")):
        return "javascript"
    if t.startswith(("C++", "CPP", "C/C++")):
        return "cpp"
    if t.startswith("SQL"):
        return "sql"
    return None


def normalize_language(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    return _LANGUAGE_ALIASES.get(value.strip().lower())


def _unescape(text: str) -> str:
    return _UNESCAPE_RE.sub(r"\1", text)


def _strip_front_matter(text: str) -> str:
    if not text.startswith("---"):
        return text
    end = text.find("\n---", 3)
    if end < 0:
        return text
    newline = text.find("\n", end + 4)
    return text[newline + 1 :] if newline >= 0 else ""


def _split_refs(heading: str) -> tuple[str, tuple[str, ...]]:
    """'Broken Access Control (CWE-284, A01:2025)' → ('Broken Access Control', ('CWE-284', 'A01:2025'))."""
    match = _REFS_RE.match(heading)
    if match:
        refs = tuple(part.strip() for part in match.group(2).split(",") if part.strip())
        if refs and all(_REF_OK_RE.match(ref) for ref in refs):
            return match.group(1).strip(), tuple(ref.upper() for ref in refs)
    return heading.strip(), ()


def parse_kb(text: str, source: str) -> list[KbEntry]:
    """
    Vytáhne záznamy z markdownu znalostní báze.

    Bloky kódu (```) se přeskakují - v agent-vulnerabilities-db.md je
    v nich šablona a ilustrační příklad, které se jako záznam nepočítají.
    """
    entries: list[KbEntry] = []
    language: str | None = None
    current: dict | None = None
    field: str | None = None
    in_fence = False

    def finish() -> None:
        nonlocal current
        if current is not None:
            entries.append(
                KbEntry(
                    language=current["language"],
                    number=current["number"],
                    name=current["name"],
                    refs=current["refs"],
                    description=current["description"].strip(),
                    identify=tuple(current["identify"]),
                    fix=tuple(current["fix"]),
                    source=source,
                    added=current["added"],
                )
            )
        current = None

    for raw in _strip_front_matter(text).splitlines():
        line = raw.rstrip()
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        section = _SECTION_RE.match(line)
        if section:
            finish()
            language = language_from_heading(section.group(1))
            field = None
            continue

        heading = _ENTRY_RE.match(line)
        if heading and language:
            finish()
            name, refs = _split_refs(_unescape(heading.group(2)))
            current = {
                "language": language,
                "number": int(heading.group(1)),
                "name": name,
                "refs": refs,
                "description": "",
                "identify": [],
                "fix": [],
                "added": heading.group(3) or "",
            }
            field = None
            continue
        if line.startswith("#### ") or _EMPTY_HEADING_RE.match(line) or line.startswith("# "):
            finish()  # prázdný nebo cizí nadpis ukončí rozepsaný záznam
            field = None
            continue
        if current is None:
            continue

        field_match = _FIELD_RE.match(line.strip())
        if field_match:
            key, rest = field_match.group(1), _unescape(field_match.group(2).strip())
            if key == "Popis":
                field = "description"
                current["description"] = rest
            else:
                field = "identify" if key == "Jak identifikovat" else "fix"
                if rest:
                    current[field].append(rest)
            continue

        bullet = _BULLET_RE.match(line)
        if bullet and field in ("identify", "fix"):
            current[field].append(_unescape(bullet.group(1)))
        elif line.strip() and field == "description":
            current["description"] += " " + _unescape(line.strip())

    finish()
    return entries


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8-sig")  # BOM po úpravě v Poznámkovém bloku
    except (OSError, UnicodeDecodeError):
        return ""


def _norm_name(name: str) -> str:
    """Porovnávací tvar názvu - bez diakritiky, velikosti písmen a interpunkce."""
    decomposed = unicodedata.normalize("NFKD", name.casefold())
    return "".join(ch for ch in decomposed if ch.isalnum())


class KnowledgeBase:
    """Obě databáze dohromady. Vytváří se vždy čerstvě ze souborů."""

    def __init__(self, entries: list[KbEntry]) -> None:
        self.entries = entries

    @classmethod
    def load(cls, steering_dir: Path) -> "KnowledgeBase":
        main = parse_kb(_read(steering_dir / MAIN_DB_NAME), "main")
        agent = parse_kb(_read(steering_dir / AGENT_DB_NAME), "agent")
        return cls(main + agent)

    def for_language(self, language: str) -> list[KbEntry]:
        return [e for e in self.entries if e.language == language]

    def find(self, language: str, ref: str = "", name: str = "") -> KbEntry | None:
        """Záznam podle CWE/OWASP id nebo názvu - nejdřív v daném jazyce, pak kdekoli."""
        ref = (ref or "").strip().upper()
        wanted = _norm_name(name) if name else ""
        for pool in (self.for_language(language), self.entries):
            for entry in pool:
                if ref and ref in entry.refs:
                    return entry
            if wanted:
                for entry in pool:
                    if _norm_name(entry.name) == wanted:
                        return entry
        return None

    def next_number(self, language: str) -> int:
        numbers = [e.number for e in self.for_language(language)]
        return max(numbers, default=0) + 1

    def find_duplicate(self, proposal: "KbProposal") -> KbEntry | None:
        """Stejná slabina pro stejný jazyk - podle CWE nebo názvu."""
        wanted = _norm_name(proposal.name)
        for entry in self.for_language(proposal.language):
            if proposal.cwe in entry.cwes or _norm_name(entry.name) == wanted:
                return entry
        return None


# ─────────────────────────────────────────────────────────────
# Návrh nové slabiny od agenta
# ─────────────────────────────────────────────────────────────


class KbProposalError(ValueError):
    """Návrh nejde zapsat. Zpráva je určená uživateli."""


@dataclass(frozen=True)
class KbProposal:
    language: str
    name: str
    cwe: str
    description: str
    identify: tuple[str, ...]
    fix: tuple[str, ...]

    @property
    def title(self) -> str:
        return f"{self.name} ({self.cwe})"


_CWE_RE = re.compile(r"^CWE-(\d{1,4})$")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\u2028\u2029]")
# v názvu nesmí být nic, co by rozbilo nadpis '#### **N. Název (CWE-X)**'
_NAME_FORBIDDEN_RE = re.compile(r"[*`|#\[\]<>\\{}]")
# markdown, který by v bodu seznamu založil nový blok (nadpis, citace, tabulka, oddělovač)
_BLOCK_START_RE = re.compile(r"^(?:#+|>+|\|+|-{3,}|={3,}|[*+-]\s)\s*")

_LIMITS = {
    "name": (3, 80),
    "description": (10, 400),
    "item": (3, 240),
}
_MAX_ITEMS = 6


def _clean_text(value: object, field: str, limits: tuple[int, int]) -> str:
    if not isinstance(value, str):
        raise KbProposalError(f"pole „{field}“ musí být text")
    text = _CONTROL_RE.sub(" ", value.replace("\r", " ").replace("\n", " ").replace("\t", " "))
    if "```" in text or "~~~" in text:
        raise KbProposalError(f"pole „{field}“ obsahuje blok kódu")
    text = re.sub(r"\s{2,}", " ", text).strip()
    while True:
        stripped = _BLOCK_START_RE.sub("", text, count=1).strip()
        if stripped == text:
            break
        text = stripped
    low, high = limits
    if len(text) < low:
        raise KbProposalError(f"pole „{field}“ je prázdné nebo příliš krátké")
    if len(text) > high:
        raise KbProposalError(f"pole „{field}“ je delší než {high} znaků")
    return text


def _clean_items(value: object, field: str) -> tuple[str, ...]:
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or not value:
        raise KbProposalError(f"pole „{field}“ musí být neprázdný seznam")
    if len(value) > _MAX_ITEMS:
        raise KbProposalError(f"pole „{field}“ má víc než {_MAX_ITEMS} bodů")
    return tuple(_clean_text(item, field, _LIMITS["item"]) for item in value)


def parse_proposal(raw: str) -> KbProposal:
    """JSON z bloku ```codefender-kb``` → ověřený návrh. Vyhodí KbProposalError."""
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise KbProposalError(f"blok není platný JSON ({exc.__class__.__name__})") from exc
    if not isinstance(data, dict):
        raise KbProposalError("blok musí obsahovat JSON objekt")

    language = normalize_language(data.get("language"))
    if language is None:
        raise KbProposalError("nepodporovaný jazyk (python/php/javascript/cpp/sql)")

    raw_cwe = data.get("cwe")
    if isinstance(raw_cwe, list) and raw_cwe:
        raw_cwe = raw_cwe[0]  # model občas pošle seznam - bere se první CWE
    cwe = str(raw_cwe or "").strip().upper().replace(" ", "")
    match = _CWE_RE.match(cwe)
    if not match or int(match.group(1)) == 0:
        raise KbProposalError("chybí platné CWE ve tvaru CWE-číslo")

    name = _clean_text(data.get("name"), "name", _LIMITS["name"])
    name = _NAME_FORBIDDEN_RE.sub("", name).strip()
    # CWE se do nadpisu doplňuje samo - v názvu by bylo dvakrát
    name = re.sub(r"\s*\(\s*CWE-\d+\s*\)\s*$", "", name, flags=re.IGNORECASE).strip()
    if len(name) < _LIMITS["name"][0]:
        raise KbProposalError("název slabiny je prázdný")

    return KbProposal(
        language=language,
        name=name,
        cwe=f"CWE-{int(match.group(1))}",
        description=_clean_text(data.get("description"), "description", _LIMITS["description"]),
        identify=_clean_items(data.get("identify"), "identify"),
        fix=_clean_items(data.get("fix"), "fix"),
    )


# ─────────────────────────────────────────────────────────────
# Bloky ```codefender-kb``` v odpovědi agenta
# ─────────────────────────────────────────────────────────────

_KB_BLOCK_RE = re.compile(
    rf"^[ \t]*```[ \t]*{KB_BLOCK_TAG}[ \t]*\n(.*?)^[ \t]*```[ \t]*$\n?",
    re.MULTILINE | re.DOTALL,
)
_KB_OPEN_RE = re.compile(rf"^[ \t]*```[ \t]*{KB_BLOCK_TAG}\b", re.MULTILINE)
_OPEN_PREFIX = f"```{KB_BLOCK_TAG}"


def split_kb_blocks(text: str, *, streaming: bool = False) -> tuple[str, list[str]]:
    """
    Oddělí bloky ```codefender-kb``` od textu odpovědi.

    Vrací (text bez bloků, obsahy bloků). Neuzavřený blok se skryje celý -
    během streamování ještě není dopsaný, po skončení je stejně neplatný.
    """
    text = text.replace("\r\n", "\n")
    blocks = [m.group(1).strip() for m in _KB_BLOCK_RE.finditer(text)]
    clean = _KB_BLOCK_RE.sub("", text)

    unfinished = _KB_OPEN_RE.search(clean)
    if unfinished:
        clean = clean[: unfinished.start()]
    elif streaming:
        # poslední řádek může být začátek značky ("```codef") - neblikat s ním
        last_newline = clean.rfind("\n")
        tail = clean[last_newline + 1 :].strip()
        if len(tail) >= 4 and _OPEN_PREFIX.startswith(tail):
            clean = clean[: last_newline + 1]

    return clean.rstrip() if blocks or unfinished else clean, blocks


# ─────────────────────────────────────────────────────────────
# Zápis do agent-vulnerabilities-db.md
# ─────────────────────────────────────────────────────────────


def render_entry(number: int, proposal: KbProposal, day: str) -> list[str]:
    """Záznam ve stejném tvaru jako ukázka v agent-vulnerabilities-db.md."""
    lines = [
        f"#### **{number}. {proposal.name} ({proposal.cwe})** [NOVÁ - {day}]",
        "",
        f"**Popis:** {proposal.description}",
        "**Jak identifikovat:**",
    ]
    lines += [f"* {item}" for item in proposal.identify]
    lines += ["", "**Jak vyřešit:**"]
    lines += [f"* {item}" for item in proposal.fix]
    return lines


def _scan_structure(lines: list[str]) -> tuple[list[tuple[int, str | None]], list[int]]:
    """Indexy nadpisů '## **…**' (s jazykem) a oddělovačů '---' mimo bloky kódu."""
    headings: list[tuple[int, str | None]] = []
    rules: list[int] = []
    in_fence = False
    for index, line in enumerate(lines):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        section = _SECTION_RE.match(line.rstrip())
        if section:
            headings.append((index, language_from_heading(section.group(1))))
        elif line.strip() == "---":
            rules.append(index)
    return headings, rules


@dataclass(frozen=True)
class WrittenEntry:
    number: int
    proposal: KbProposal
    path: Path

    @property
    def title(self) -> str:
        return self.proposal.title


def prepare_entry(steering_dir: Path, proposal: KbProposal) -> tuple[int, KbEntry | None]:
    """Číslo, které záznam dostane, a případná existující duplicita (čte soubory znovu)."""
    kb = KnowledgeBase.load(steering_dir)
    return kb.next_number(proposal.language), kb.find_duplicate(proposal)


def append_agent_entry(
    steering_dir: Path,
    proposal: KbProposal,
    *,
    today: date | None = None,
) -> WrittenEntry:
    """
    Přidá návrh do agent-vulnerabilities-db.md pod sekci jeho jazyka.

    Duplicity a číslování se kontrolují proti aktuálnímu obsahu obou souborů.
    Zástupný text prázdné sekce se odstraní. Zápis je atomický (dočasný
    soubor + přejmenování), konce řádků zůstávají jako v originále.
    """
    path = steering_dir / AGENT_DB_NAME
    try:
        original = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise KbProposalError(f"soubor {AGENT_DB_NAME} nejde přečíst: {exc}") from exc

    number, duplicate = prepare_entry(steering_dir, proposal)
    if duplicate is not None:
        where = "hlavní databázi" if duplicate.source == "main" else AGENT_DB_NAME
        raise KbProposalError(f"slabina už je v {where} jako „{duplicate.title}“")

    newline = "\r\n" if "\r\n" in original else "\n"
    lines = original.replace("\r\n", "\n").split("\n")
    day = (today or date.today()).isoformat()
    entry_lines = render_entry(number, proposal, day)

    headings, rules = _scan_structure(lines)
    start = next((i for i, lang in headings if lang == proposal.language), None)

    if start is None:
        # sekce jazyka chybí - založí se za poslední jazykovou sekcí
        language_headings = [i for i, lang in headings if lang]
        if language_headings:
            last = language_headings[-1]
            stops = [i for i, _ in headings if i > last] + [i for i in rules if i > last]
            insert_at = min(stops) if stops else len(lines)
        else:
            insert_at = len(lines)
        block = ["", f"## **{AGENT_SECTION_TITLES[proposal.language]}**", "", *entry_lines, ""]
        lines[insert_at:insert_at] = block
    else:
        stops = [i for i, _ in headings if i > start] + [i for i in rules if i > start]
        end = min(stops) if stops else len(lines)
        body = [line for line in lines[start + 1 : end] if line.strip() != PLACEHOLDER]
        while body and not body[0].strip():
            body.pop(0)
        while body and not body[-1].strip():
            body.pop()
        new_body = [""] + (body + [""] if body else []) + entry_lines + [""]
        lines[start + 1 : end] = new_body

    text = newline.join(lines)
    temp = path.with_name(path.name + ".tmp")
    try:
        temp.write_text(text, encoding="utf-8", newline="")
        os.replace(temp, path)
    except OSError as exc:
        try:
            temp.unlink()
        except OSError:
            pass
        raise KbProposalError(f"zápis do {AGENT_DB_NAME} selhal: {exc}") from exc

    return WrittenEntry(number=number, proposal=proposal, path=path)
