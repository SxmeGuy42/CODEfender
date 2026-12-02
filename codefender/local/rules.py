"""
Spouštění statických signatur nad kódem.

Před porovnáním se zamaskují komentáře (a v Pythonu docstringy) - mezery
místo textu, konce řádků zůstávají, takže čísla řádků sedí. Testovací
soubory mají v komentářích nápovědy typu "NEBEZPEČNÉ: eval()", ty nesmí
signaturu spustit. Řetězce se nemaskují - SQL injection se pozná právě
podle obsahu řetězce.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable

from .signatures import SIGNATURES, Signature

EXTENSION_LANGUAGES = {
    ".py": "python",
    ".pyw": "python",
    ".php": "php",
    ".phtml": "php",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "javascript",
    ".tsx": "javascript",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".c": "cpp",
    ".h": "cpp",
    ".hpp": "cpp",
    ".hh": "cpp",
    ".sql": "sql",
}

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


@dataclass(frozen=True)
class RuleHit:
    signature: Signature
    line: int  # 1-based

    @property
    def key(self) -> tuple[str, int]:
        return self.signature.id, self.line


# ─────────────────────────────────────────────────────────────
# Jazyk
# ─────────────────────────────────────────────────────────────


def language_for_filename(name: str) -> str | None:
    dot = name.rfind(".")
    return EXTENSION_LANGUAGES.get(name[dot:].lower()) if dot >= 0 else None


_GUESSES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("php", re.compile(r"<\?php|\$_(?:GET|POST|REQUEST|SESSION)\b")),
    ("cpp", re.compile(r"^\s*#\s*include\s*[<\"]|\bstd::|\bint\s+main\s*\(|\bprintf\s*\(", re.MULTILINE)),
    ("python", re.compile(r"^\s*(?:def\s+\w+\s*\(.*\)\s*(?:->\s*[^:]+)?:|import\s+\w+|from\s+[\w.]+\s+import\b)", re.MULTILINE)),
    (
        "javascript",
        re.compile(r"\b(?:const|let|var)\s+[\w${]|\bfunction\s*\w*\s*\(|=>|\brequire\s*\(|\bdocument\.|\bconsole\.log\b"),
    ),
    (
        "sql",
        re.compile(
            r"^\s*(?:SELECT\b|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|CREATE\s+(?:TABLE|PROCEDURE|FUNCTION|VIEW)|GRANT\b|DECLARE\s+@)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
)


def guess_language(code: str) -> str | None:
    """Odhad jazyka u vloženého textu bez názvu souboru."""
    for language, pattern in _GUESSES:
        if pattern.search(code):
            return language
    return None


# ─────────────────────────────────────────────────────────────
# Maskování komentářů
# ─────────────────────────────────────────────────────────────


def _blank(chars: list[str], start: int, end: int) -> None:
    for k in range(start, min(end, len(chars))):
        if chars[k] not in "\r\n":
            chars[k] = " "


def _skip_string(code: str, i: int, quote: str) -> int:
    """Index za koncem řetězce začínajícího na code[i] (uvozovka `quote`)."""
    n = len(code)
    if code.startswith(quote * 3, i) and quote in "\"'":
        end = code.find(quote * 3, i + 3)
        while end != -1 and code[end - 1] == "\\":
            end = code.find(quote * 3, end + 1)
        return n if end == -1 else end + 3
    j = i + 1
    while j < n:
        ch = code[j]
        if ch == "\\":
            j += 2
            continue
        if ch == quote:
            return j + 1
        if ch == "\n" and quote != "`":
            return j  # neuzavřený řetězec končí s řádkem
        j += 1
    return n


def mask_comments(code: str, language: str) -> str:
    chars = list(code)
    n = len(code)
    i = 0
    hash_comments = language in ("python", "php")
    slash_comments = language in ("javascript", "cpp", "php")  # // do konce řádku
    block_comments = language in ("javascript", "cpp", "php", "sql")  # /* … */
    dash_comments = language == "sql"
    quotes = "\"'`" if language == "javascript" else "\"'"

    while i < n:
        ch = code[i]
        nxt = code[i + 1] if i + 1 < n else ""

        if ch in quotes:
            end = _skip_string(code, i, ch)
            if language == "python" and code.startswith(ch * 3, i):
                line_start = code.rfind("\n", 0, i) + 1
                before = code[line_start:i].strip().lstrip("rRbBuUfF")
                if not before:  # docstring / samostatný řetězec = komentář
                    _blank(chars, i, end)
            i = end
            continue

        if (hash_comments and ch == "#" and not (language == "php" and nxt == "[")) or (
            (slash_comments and ch == "/" and nxt == "/") or (dash_comments and ch == "-" and nxt == "-")
        ):
            end = code.find("\n", i)
            end = n if end == -1 else end
            _blank(chars, i, end)
            i = end
            continue

        if block_comments and ch == "/" and nxt == "*":
            end = code.find("*/", i + 2)
            end = n if end == -1 else end + 2
            _blank(chars, i, end)
            i = end
            continue

        i += 1

    return "".join(chars)


# ─────────────────────────────────────────────────────────────
# Kontext souboru
# ─────────────────────────────────────────────────────────────


class FileContext:
    def __init__(self, code: str, language: str) -> None:
        self.language = language
        self.code = code.replace("\r\n", "\n").replace("\r", "\n")
        self.lines = self.code.split("\n")
        self.masked = mask_comments(self.code, language)
        self.masked_lines = self.masked.split("\n")
        self._line_starts = [0]
        for index, ch in enumerate(self.masked):
            if ch == "\n":
                self._line_starts.append(index + 1)

    def line_of(self, offset: int) -> int:
        """1-based číslo řádku pro index do textu."""
        lo, hi = 0, len(self._line_starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self._line_starts[mid] <= offset:
                lo = mid
            else:
                hi = mid - 1
        return lo + 1

    def call_text(self, open_paren: int, limit: int = 4000) -> str:
        """Text volání od '(' po odpovídající ')' (i přes víc řádků)."""
        depth = 0
        text = self.masked
        for index in range(open_paren, min(len(text), open_paren + limit)):
            if text[index] == "(":
                depth += 1
            elif text[index] == ")":
                depth -= 1
                if depth == 0:
                    return text[open_paren : index + 1]
        return text[open_paren : open_paren + limit]

    def block_after(self, line_index: int, max_lines: int = 30) -> list[tuple[int, str]]:
        """Řádky za daným řádkem až do konce aktuálního bloku { }."""
        result = []
        depth = 0
        for j in range(line_index + 1, min(len(self.masked_lines), line_index + 1 + max_lines)):
            line = self.masked_lines[j]
            result.append((j, line))
            depth += line.count("{") - line.count("}")
            if depth < 0:
                break
        return result


@lru_cache(maxsize=None)
def _compiled(pattern: str, ignore_case: bool) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE if ignore_case else 0)


# ─────────────────────────────────────────────────────────────
# Detektory (víc kontextu než jeden řádek)
# ─────────────────────────────────────────────────────────────

_STRING_LITERAL_RE = re.compile(r"""^(?:"[^"\n]*"|'[^'\n]*'|`[^`$\n]*`)\s*;?$""")
_JS_SANITIZERS = r"DOMPurify\.sanitize|sanitizeHtml|escapeHtml|xss\(|\.sanitize\("


def _php_echo_xss(ctx: FileContext) -> list[int]:
    hits = []
    sanitizers = r"htmlspecialchars|htmlentities|strip_tags|intval|\(int\)|json_encode|filter_var|filter_input|esc_html|number_format"
    for index, line in enumerate(ctx.masked_lines):
        match = re.search(r"(?i)(?<![\w$>])(?:echo|print)\b(.*)", line)
        if not match:
            continue
        expr = match.group(1)
        if re.search(sanitizers, expr, re.IGNORECASE):
            continue
        if re.search(r"\$_(?:GET|POST|REQUEST|COOKIE|SERVER)\b", expr):
            hits.append(index + 1)
            continue
        for var in re.findall(r"\$([A-Za-z_]\w*)", expr):
            if var == "this":
                continue
            assigned_safe = re.search(rf"\${var}\s*=\s*(?:{sanitizers})", ctx.masked, re.IGNORECASE)
            if assigned_safe:
                continue
            from_request = re.search(rf"\${var}\s*=[^;\n]*\$_(?:GET|POST|REQUEST|COOKIE)", ctx.masked)
            if from_request or "<" in expr:
                hits.append(index + 1)
                break
    return hits


def _php_include_var(ctx: FileContext) -> list[int]:
    hits = []
    for index, line in enumerate(ctx.masked_lines):
        match = re.search(
            r"(?i)\b(?:include|require)(?:_once)?\b\s*\(?\s*(\$_(?:GET|POST|REQUEST|COOKIE)\b|\$([A-Za-z_]\w*))",
            line,
        )
        if not match:
            continue
        if match.group(2) is None:
            hits.append(index + 1)
            continue
        var = match.group(2)
        whitelisted = re.search(
            rf"in_array\s*\(\s*\${var}\b|array_key_exists\s*\(\s*\${var}\b|isset\s*\(\s*\$\w+\s*\[\s*\${var}\s*\]"
            rf"|\${var}\s*=\s*basename\s*\(|switch\s*\(\s*\${var}\s*\)|match\s*\(\s*\${var}\s*\)",
            ctx.masked,
            re.IGNORECASE,
        )
        from_request = re.search(rf"\${var}\s*=[^;\n]*\$_(?:GET|POST|REQUEST|COOKIE)", ctx.masked)
        if from_request and not whitelisted:
            hits.append(index + 1)
    return hits


def _js_innerhtml(ctx: FileContext) -> list[int]:
    hits = []
    for index, line in enumerate(ctx.masked_lines):
        match = re.search(r"\.(?:innerHTML|outerHTML)\s*\+?=\s*(.+)$|\.insertAdjacentHTML\s*\([^,\n]+,\s*(.+)\)", line)
        if not match:
            continue
        rhs = (match.group(1) or match.group(2) or "").strip().rstrip(";").strip()
        if not rhs or _STRING_LITERAL_RE.match(rhs) or re.search(_JS_SANITIZERS, rhs):
            continue
        ident = re.fullmatch(r"[\w$.]+", rhs)
        if ident and re.search(rf"\b{re.escape(rhs)}\s*=\s*[^;\n]*(?:{_JS_SANITIZERS})", ctx.masked):
            continue
        hits.append(index + 1)
    return hits


def _js_open_redirect(ctx: FileContext) -> list[int]:
    hits = []
    tainted_sources = r"URLSearchParams|location\.(?:search|hash)|req\.(?:query|params|body)|document\.referrer|window\.name"
    validated = re.search(r"allowed\w*\.includes\s*\(|whitelist|allowlist|startsWith\s*\(\s*['\"`]/", ctx.masked, re.IGNORECASE)
    for index, line in enumerate(ctx.masked_lines):
        match = re.search(
            r"\b(?:window\.|document\.)?location(?:\.href)?\s*=(?!=)\s*([^;\n]+)|\blocation\.(?:assign|replace)\s*\(\s*([^)\n]+)\)|\bres\.redirect\s*\(\s*([^)\n]+)\)",
            line,
        )
        if not match:
            continue
        rhs = (match.group(1) or match.group(2) or match.group(3) or "").strip()
        if _STRING_LITERAL_RE.match(rhs):
            continue
        if re.search(tainted_sources, rhs):
            tainted = True
        else:
            name = re.match(r"[\w$.]+", rhs)
            tainted = bool(name) and bool(
                re.search(rf"\b{re.escape(name.group(0))}\s*=\s*[^;\n]*(?:{tainted_sources})", ctx.masked)
            )
        if tainted and not validated:
            hits.append(index + 1)
    return hits


def _js_jwt_no_expiry(ctx: FileContext) -> list[int]:
    hits = []
    for match in re.finditer(r"\bjwt\.sign\s*\(", ctx.masked):
        call = ctx.call_text(match.end() - 1)
        if not re.search(r"expiresIn|\bexp\s*:", call):
            hits.append(ctx.line_of(match.start()))
    return hits


def _destructured_names(text: str) -> list[str]:
    names = []
    for part in text.split(","):
        part = part.split("=")[0].strip()
        if ":" in part:
            part = part.split(":", 1)[1].strip()
        if re.fullmatch(r"[A-Za-z_$][\w$]*", part):
            names.append(part)
    return names


def _js_nosql_injection(ctx: FileContext) -> list[int]:
    tainted: set[str] = set()
    for match in re.finditer(r"\b(?:const|let|var)\s*\{([^}]*)\}\s*=\s*req\.(?:body|query)\b", ctx.masked):
        tainted.update(_destructured_names(match.group(1)))
    for match in re.finditer(
        r"\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*req\.(?:body|query)(?:\.[\w$]+|\[[^\]\n]+\])?\s*[;\n]",
        ctx.masked,
    ):
        tainted.add(match.group(1))
    if not tainted:
        return []

    hits = []
    methods = r"find|findOne|findOneAndUpdate|findOneAndDelete|findOneAndReplace|updateOne|updateMany|deleteOne|deleteMany|countDocuments|count|aggregate|where|exists"
    for match in re.finditer(rf"\.(?:{methods})\s*\(", ctx.masked):
        call = ctx.call_text(match.end() - 1)
        used = [v for v in tainted if re.search(rf"(?<![\w$.]){re.escape(v)}(?![\w$])", call)]
        if not used:
            continue
        unsafe = [
            v
            for v in used
            if not re.search(
                rf"typeof\s+{re.escape(v)}\s*!==?\s*['\"`]string|String\(\s*{re.escape(v)}\s*\)|\$eq\s*:\s*{re.escape(v)}",
                ctx.masked,
            )
        ]
        if unsafe and not re.search(r"mongo-sanitize|express-mongo-sanitize|sanitizeFilter", ctx.masked):
            hits.append(ctx.line_of(match.start()))
    return hits


def _js_prototype_pollution(ctx: FileContext) -> list[int]:
    hits = []
    for index, line in enumerate(ctx.masked_lines):
        match = re.search(r"\bfor\s*\(\s*(?:const|let|var)\s+([\w$]+)\s+in\s+[\w$.]+\s*\)", line)
        if not match:
            continue
        key = re.escape(match.group(1))
        body = "\n".join(text for _, text in ctx.block_after(index, 25))
        if re.search(rf"\[\s*{key}\s*\]\s*=(?!=)", body) and not re.search(
            r"__proto__|constructor|prototype|hasOwnProperty|Object\.hasOwn", body
        ):
            hits.append(index + 1)
    return hits


def _cpp_use_after_free(ctx: FileContext) -> list[int]:
    hits = []
    for index, line in enumerate(ctx.masked_lines):
        match = re.search(r"\bdelete(?:\s*\[\s*\])?\s+([A-Za-z_]\w*)\s*;|\bfree\s*\(\s*([A-Za-z_]\w*)\s*\)\s*;", line)
        if not match:
            continue
        var = re.escape(match.group(1) or match.group(2))
        for j, text in ctx.block_after(index, 40):
            if re.search(rf"\b{var}\s*=(?!=)", text):
                break  # nová hodnota (např. nullptr)
            if re.search(rf"\bdelete(?:\s*\[\s*\])?\s+{var}\s*;|\bfree\s*\(\s*{var}\s*\)", text):
                hits.append(j + 1)  # double free
                break
            if re.search(rf"(?<![\w)\]])\*\s*{var}\b|\b{var}\s*->|\b{var}\s*\[", text):
                hits.append(j + 1)
                break
    return hits


_CPP_PRIMITIVE = r"(?:unsigned\s+|signed\s+)?(?:int|long(?:\s+long)?|short|char|float|double|bool|size_t|u?int(?:8|16|32|64)_t)"


def _cpp_uninitialized(ctx: FileContext) -> list[int]:
    hits = []
    for index, line in enumerate(ctx.masked_lines):
        match = re.match(rf"^\s+{_CPP_PRIMITIVE}\s+([A-Za-z_]\w*)\s*;", line)
        if not match:
            continue
        var = re.escape(match.group(1))
        for j, text in ctx.block_after(index, 25):
            if re.search(
                rf"\b{var}\s*(?:[-+*/%&|^]?=)(?!=)|>>\s*{var}\b|&\s*{var}\b|\b{var}\s*(?:\+\+|--)|(?:\+\+|--)\s*{var}\b",
                text,
            ):
                break
            if re.search(rf"\b{var}\b", text):
                hits.append(j + 1)
                break
    return hits


DETECTORS: dict[str, Callable[[FileContext], list[int]]] = {
    "php_echo_xss": _php_echo_xss,
    "php_include_var": _php_include_var,
    "js_innerhtml": _js_innerhtml,
    "js_open_redirect": _js_open_redirect,
    "js_jwt_no_expiry": _js_jwt_no_expiry,
    "js_nosql_injection": _js_nosql_injection,
    "js_prototype_pollution": _js_prototype_pollution,
    "cpp_use_after_free": _cpp_use_after_free,
    "cpp_uninitialized": _cpp_uninitialized,
}


# ─────────────────────────────────────────────────────────────
# Spuštění
# ─────────────────────────────────────────────────────────────


def signatures_for(language: str) -> list[Signature]:
    return [s for s in SIGNATURES if s.language == language]


def run_rules(code: str, language: str) -> list[RuleHit]:
    """Všechny zásahy signatur pro daný jazyk, seřazené podle řádku."""
    ctx = FileContext(code, language)
    hits: list[RuleHit] = []
    for sig in signatures_for(language):
        if sig.require_file and not re.search(sig.require_file, ctx.masked):
            continue
        if sig.unless_file and re.search(sig.unless_file, ctx.masked):
            continue

        if sig.detector:
            lines = DETECTORS[sig.detector](ctx)
        else:
            pattern = _compiled(sig.pattern, sig.ignore_case)
            skip = _compiled(sig.unless_line, False) if sig.unless_line else None
            lines = [
                index + 1
                for index, line in enumerate(ctx.masked_lines)
                if pattern.search(line) and not (skip and skip.search(line))
            ]

        if sig.once_per_file:
            lines = lines[:1]
        hits.extend(RuleHit(sig, line) for line in sorted(set(lines)))

    hits.sort(key=lambda h: (h.line, SEVERITY_ORDER.get(h.signature.severity, 9)))
    return hits
