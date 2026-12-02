"""
Statické signatury lokálního režimu.

Píše je a kontroluje člověk - model ani agent je negenerují (regex od
modelu by mohl být chybný nebo zranitelný vůči ReDoS). Každá signatura
odkazuje na záznam znalostní báze přes `kb` (CWE nebo OWASP id), odkud se
při vysvětlení nálezu bere popis a postup opravy.

Signatura s `detector` nemá regex - kontrolu dělá stejnojmenná funkce
v rules.py (potřebuje víc kontextu než jeden řádek).

Pole:
    pattern        regex na jeden řádek (komentáře jsou už zamaskované)
    require_file   signatura platí, jen když soubor obsahuje tento regex
    unless_file    signatura neplatí, když soubor obsahuje tento regex
    unless_line    řádek se přeskočí, když obsahuje tento regex
    once_per_file  hlásí se jen první výskyt v souboru
    confidence     high = vzor je jednoznačný, medium = záleží na kontextu
                   (lokální model ho může zamítnout jako falešný poplach)

Regexy záměrně nepoužívají vnořené kvantifikátory (ReDoS) a pracují jen
v rámci jednoho řádku.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Signature:
    id: str
    language: str
    type: str
    cwe: str
    severity: str  # critical | high | medium | low
    description: str
    fix: str
    pattern: str = ""
    detector: str = ""
    kb: str = ""
    kb_name: str = ""
    confidence: str = "high"
    require_file: str = ""
    unless_file: str = ""
    unless_line: str = ""
    once_per_file: bool = False
    ignore_case: bool = False


# SQL klíčová slova uvnitř řetězce - "WHERE" stačí, dotaz se často skládá po částech
_SQL_KW_DQ = r'(?=[^"\n]*\b(?:SELECT\b[^"\n]*\bFROM|INSERT\s+INTO|UPDATE\b[^"\n]*\bSET|DELETE\s+FROM|WHERE)\b)'
_SQL_KW_SQ = r"(?=[^'\n]*\b(?:SELECT\b[^'\n]*\bFROM|INSERT\s+INTO|UPDATE\b[^'\n]*\bSET|DELETE\s+FROM|WHERE)\b)"


def _sql_string(extra_dq: str = "", extra_sq: str = "") -> str:
    """Řetězcový literál ("…" nebo '…') se SQL klíčovým slovem a volitelnou další podmínkou."""
    return "(?:\"" + _SQL_KW_DQ + extra_dq + "[^\"\\n]*\"|'" + _SQL_KW_SQ + extra_sq + "[^'\\n]*')"


_SECRET_NAME = r"(?:password|passwd|pwd|secret|token|api_?key|apikey|private_?key|access_?key|client_?secret)"
# URL bez přihlašovacích údajů, šablony a placeholdery nejsou tajemství
_NOT_A_SECRET = r"""(?i)[:=]\s*[rbuf]?["'`](?:https?://(?![^/"'`\s]*:[^@/"'`\s]*@)|\$\{|\{\{|%\(|<|your|xxx|changeme|example)"""

SIGNATURES: tuple[Signature, ...] = (
    # ── Python ────────────────────────────────────────────────
    Signature(
        id="py-sqli-fstring",
        language="python",
        type="SQL Injection",
        cwe="CWE-89",
        severity="critical",
        pattern=r"(?<![\w])(?:[rR][fF]|[fF][rR]?)" + _sql_string(r'(?=[^"\n]*\{)', r"(?=[^'\n]*\{)"),
        ignore_case=True,
        description="SQL dotaz se skládá přes f-string – hodnota proměnné se vloží přímo do SQL",
        fix="Parametrizovaný dotaz: cursor.execute(\"… WHERE id = ?\", (hodnota,))",
    ),
    Signature(
        id="py-sqli-percent",
        language="python",
        type="SQL Injection",
        cwe="CWE-89",
        severity="critical",
        pattern=_sql_string(r'(?=[^"\n]*%[sdr])', r"(?=[^'\n]*%[sdr])") + r"\s*%\s*[\w(\[]",
        ignore_case=True,
        description="SQL dotaz se skládá operátorem % – vstup se vloží přímo do SQL",
        fix="Hodnoty předávat jako parametry cursor.execute(sql, params), ne formátováním řetězce",
    ),
    Signature(
        id="py-sqli-concat",
        language="python",
        type="SQL Injection",
        cwe="CWE-89",
        severity="critical",
        pattern=_sql_string() + r"\s*(?:\+\s*(?![\"'])[\w(]|\.format\s*\()",
        ignore_case=True,
        description="SQL dotaz se skládá spojováním řetězců nebo .format()",
        fix="Parametrizovaný dotaz nebo ORM místo skládání SQL z řetězců",
    ),
    Signature(
        id="py-cmdi-os",
        language="python",
        type="Command Injection",
        cwe="CWE-78",
        severity="critical",
        pattern=(
            r"\bos\.(?:system|popen)\s*\(\s*(?:(?:[rR][fF]|[fF][rR]?)[\"'][^\"'\n]*\{"
            r"|(?![\"'])[\w.\[\]]+\s*[),+%]|[\"'][^\"'\n]*[\"']\s*(?:\+|%|\.format))"
        ),
        description="Shellový příkaz v os.system()/os.popen() obsahuje proměnnou",
        fix="subprocess.run([...], shell=False) s argumenty jako list a validací vstupu",
    ),
    Signature(
        id="py-cmdi-shell-true",
        language="python",
        type="Command Injection",
        cwe="CWE-78",
        severity="critical",
        pattern=(
            r"\bsubprocess\.\w+\s*\(\s*(?:(?:[rR][fF]|[fF][rR]?)[\"'][^\"'\n]*\{"
            r"|(?![\"'\[])[\w.]+\s*[,)]|[\"'][^\"'\n]*[\"']\s*(?:\+|%|\.format))[^\n]*\bshell\s*=\s*True"
        ),
        description="subprocess se shell=True a příkazem složeným z proměnné",
        fix="shell=False a příkaz jako list argumentů, vstup validovat whitelistem",
    ),
    Signature(
        id="py-cmdi-getoutput",
        language="python",
        type="Command Injection",
        cwe="CWE-78",
        severity="critical",
        pattern=r"\bsubprocess\.(?:getoutput|getstatusoutput)\s*\(\s*(?![\"'][^\"'\n]*[\"']\s*\))",
        description="subprocess.getoutput() vždy spouští shell – příkaz obsahuje proměnnou",
        fix="subprocess.run([...], shell=False, capture_output=True)",
    ),
    Signature(
        id="py-eval",
        language="python",
        type="Code Injection (eval/exec)",
        cwe="CWE-95",
        kb="CWE-78",
        severity="critical",
        pattern=r"(?<![\w.])(?:eval|exec)\s*\(\s*(?![)\"'\s])",
        description="eval()/exec() spouští kód z proměnné – útočník může spustit libovolný Python",
        fix="Nepoužívat eval()/exec() na vstup; whitelist povolených akcí nebo ast.literal_eval()",
    ),
    Signature(
        id="py-hardcoded-secret",
        language="python",
        type="Hardcoded Secrets",
        cwe="CWE-798",
        kb="CWE-259",
        severity="high",
        pattern=r"^\s*[\w.]*" + _SECRET_NAME + r"\w*\s*[:=]\s*[rbu]?[\"'][^\"'\n]{4,}[\"']",
        unless_line=_NOT_A_SECRET,
        ignore_case=True,
        description="Heslo, token nebo API klíč je natvrdo v kódu",
        fix="Načítat z proměnných prostředí (os.getenv) nebo trezoru, klíč zneplatnit",
    ),
    Signature(
        id="py-weak-password-hash",
        language="python",
        type="Slabé hashování hesel",
        cwe="CWE-327",
        severity="high",
        pattern=(
            r"\bhashlib\.(?:md5|sha1)\s*\([^\n]*pass|pass\w*\s*=\s*hashlib\.(?:md5|sha1)\b"
            r"|\bhashlib\.new\s*\(\s*[\"'](?:md5|sha1)[\"'][^\n]*pass"
        ),
        ignore_case=True,
        description="Heslo se hashuje rychlým algoritmem MD5/SHA1 bez soli",
        fix="bcrypt nebo argon2 (bcrypt.hashpw / argon2.PasswordHasher)",
    ),
    Signature(
        id="py-pickle",
        language="python",
        type="Insecure Deserialization",
        cwe="CWE-502",
        severity="high",
        confidence="medium",
        pattern=r"\b(?:pickle|cPickle|dill)\.(?:loads?|Unpickler)\s*\(",
        description="pickle při deserializaci nedůvěryhodných dat spustí libovolný kód",
        fix="Pro data zvenku JSON; pickle jen pro vlastní podepsaná data (HMAC)",
    ),
    Signature(
        id="py-yaml-load",
        language="python",
        type="Insecure Deserialization",
        cwe="CWE-502",
        severity="high",
        pattern=r"\byaml\.(?:unsafe_load|load_all|load)\s*\((?![^\n]*Loader\s*=\s*(?:yaml\.)?C?SafeLoader)",
        description="yaml.load() bez SafeLoader umí vytvořit libovolné Python objekty",
        fix="yaml.safe_load()",
    ),
    Signature(
        id="py-debug",
        language="python",
        type="Security Misconfiguration (debug režim)",
        cwe="CWE-489",
        kb="A02:2025",
        severity="medium",
        pattern=r"^\s*DEBUG\s*=\s*True\b|\.run\s*\([^\n]*\bdebug\s*=\s*True",
        description="Zapnutý debug režim odhaluje stack trace a v Flasku i interaktivní konzoli",
        fix="DEBUG=False v produkci, hodnotu brát z konfigurace prostředí",
    ),
    Signature(
        id="py-tls-verify",
        language="python",
        type="Vypnuté ověření TLS certifikátu",
        cwe="CWE-295",
        severity="medium",
        pattern=r"\bverify\s*=\s*False\b",
        description="HTTPS požadavek neověřuje certifikát serveru (riziko MITM)",
        fix="Nechat verify=True, případně zadat cestu k CA certifikátu",
    ),
    # ── PHP ───────────────────────────────────────────────────
    Signature(
        id="php-sqli-interp",
        language="php",
        type="SQL Injection",
        cwe="CWE-89",
        severity="critical",
        pattern=(
            r'"(?=[^"\n]*\b(?:SELECT\b[^"\n]*\bFROM|INSERT\s+INTO|UPDATE\b[^"\n]*\bSET|DELETE\s+FROM|WHERE)\b)'
            r'(?=[^"\n]*\$\{?[A-Za-z_])[^"\n]*"'
        ),
        ignore_case=True,
        description="Proměnná je vložená přímo do SQL řetězce",
        fix="PDO/MySQLi prepared statement s bind parametry",
    ),
    Signature(
        id="php-sqli-concat",
        language="php",
        type="SQL Injection",
        cwe="CWE-89",
        severity="critical",
        pattern=_sql_string() + r"\s*\.\s*\$",
        ignore_case=True,
        description="SQL dotaz se skládá tečkovou konkatenací s proměnnou",
        fix="PDO/MySQLi prepared statement s bind parametry",
    ),
    Signature(
        id="php-cmdi",
        language="php",
        type="Command Injection",
        cwe="CWE-77",
        severity="critical",
        pattern=(
            r"(?<![\w>:$])(?:system|exec|shell_exec|passthru|popen|proc_open|pcntl_exec)\s*\("
            r"(?![^)\n]*escapeshellarg)[^)\n]*\$|`[^`\n]*\$[A-Za-z_][^`\n]*`"
        ),
        ignore_case=True,
        description="Shellový příkaz obsahuje neošetřenou proměnnou",
        fix="Vyhnout se shellu, jinak escapeshellarg() a whitelist hodnot",
    ),
    Signature(
        id="php-eval",
        language="php",
        type="Remote Code Execution (eval)",
        cwe="CWE-95",
        severity="critical",
        pattern=r"(?<![\w>:$])(?:eval|assert)\s*\(\s*\$|preg_replace\s*\(\s*[\"'][^\"'\n]*/e[\"']",
        ignore_case=True,
        description="eval() spouští PHP kód z proměnné – vzdálené spuštění kódu",
        fix="eval() nepoužívat; whitelist akcí místo spouštění kódu",
    ),
    Signature(
        id="php-unserialize",
        language="php",
        type="Insecure Deserialization",
        cwe="CWE-502",
        severity="high",
        confidence="medium",
        pattern=r"(?<![\w>:$])unserialize\s*\(\s*\$",
        ignore_case=True,
        description="unserialize() nad daty zvenku umožní POP chain útok",
        fix="json_decode() místo unserialize(), případně allowed_classes => false",
    ),
    Signature(
        id="php-weak-password-hash",
        language="php",
        type="Slabé hashování hesel",
        cwe="CWE-327",
        severity="high",
        pattern=r"\b(?:md5|sha1)\s*\(\s*\$\w*pass|\$\w*pass\w*\s*=\s*(?:md5|sha1)\s*\(",
        ignore_case=True,
        description="Heslo se hashuje přes MD5/SHA1",
        fix="password_hash() a password_verify()",
    ),
    Signature(
        id="php-hardcoded-secret",
        language="php",
        type="Hardcoded Secrets",
        cwe="CWE-798",
        kb="CWE-259",
        severity="high",
        pattern=(
            r"^\s*(?:(?:public|private|protected|const|static|var)\s+)*\$?\w*" + _SECRET_NAME
            + r"\w*\s*=\s*[\"'][^\"'\n]{4,}[\"']"
            r"|define\s*\(\s*[\"']\w*(?:PASSWORD|SECRET|KEY|TOKEN)\w*[\"']\s*,\s*[\"'][^\"'\n]{4,}[\"']"
        ),
        unless_line=_NOT_A_SECRET,
        ignore_case=True,
        description="Heslo nebo API klíč je natvrdo v kódu",
        fix="Načítat z proměnných prostředí (getenv) mimo repozitář",
    ),
    Signature(
        id="php-db-credentials",
        language="php",
        type="Hardcoded Secrets",
        cwe="CWE-798",
        kb="CWE-259",
        severity="high",
        pattern=(
            r"\b(?:mysqli_connect|mysql_connect|new\s+mysqli)\s*\(\s*[\"'][^\"'\n]*[\"']\s*,"
            r"\s*[\"'][^\"'\n]*[\"']\s*,\s*[\"'][^\"'\n]+[\"']"
        ),
        ignore_case=True,
        description="Přihlašovací údaje k databázi jsou natvrdo v kódu",
        fix="Údaje k DB načítat z prostředí (getenv) nebo konfigurace mimo web root",
    ),
    Signature(
        id="php-session-fixation",
        language="php",
        type="Session Fixation",
        cwe="CWE-384",
        severity="medium",
        pattern=r"\$_SESSION\s*\[\s*[\"'](?:user|uid|logged|auth|is_admin|role|login)\w*[\"']\s*\]\s*=",
        require_file=r"(?i)function\s+\w*login\w*\s*\(",
        unless_file=r"session_regenerate_id\s*\(",
        once_per_file=True,
        ignore_case=True,
        description="Po přihlášení se nevolá session_regenerate_id() – útočník může podstrčit session ID",
        fix="session_regenerate_id(true) hned po úspěšném přihlášení",
    ),
    Signature(
        id="php-type-juggling",
        language="php",
        type="Type Juggling",
        cwe="CWE-697",
        severity="medium",
        confidence="medium",
        pattern=r"\$\w*(?:password|passwd|token|hash|secret|signature)\w*(?:\[[^\]\n]*\])?\s*==(?!=)|[^=!<>]==\s*\$\w*(?:password|passwd|token|hash|secret)\b",
        ignore_case=True,
        description="Bezpečnostní hodnota se porovnává volným == (type juggling)",
        fix="Striktní === nebo hash_equals() pro tokeny a hashe",
    ),
    Signature(
        id="php-open-redirect",
        language="php",
        type="Open Redirect",
        cwe="CWE-601",
        severity="medium",
        pattern=r"header\s*\(\s*[\"']Location:\s*[\"']?\s*\.\s*\$|header\s*\(\s*\"Location:\s*\$",
        ignore_case=True,
        description="Přesměrování na adresu převzatou z proměnné bez kontroly",
        fix="Whitelist cílových cest/domén, ideálně jen relativní cesty",
    ),
    Signature(
        id="php-mass-assignment",
        language="php",
        type="Mass Assignment",
        cwe="CWE-915",
        severity="high",
        pattern=r"\bextract\s*\(\s*\$_(?:GET|POST|REQUEST|COOKIE)|\$\$\w+\s*=",
        ignore_case=True,
        description="Vstup z requestu přepisuje libovolné proměnné",
        fix="Explicitně vybírat povolená pole, extract() na vstup nepoužívat",
    ),
    Signature(
        id="php-xss",
        language="php",
        type="Cross-Site Scripting – XSS",
        cwe="CWE-79",
        severity="high",
        detector="php_echo_xss",
        description="Výstup do HTML bez htmlspecialchars() – útočník vloží vlastní JavaScript",
        fix="htmlspecialchars($x, ENT_QUOTES, 'UTF-8') u každého výstupu",
    ),
    Signature(
        id="php-file-inclusion",
        language="php",
        type="Local/Remote File Inclusion",
        cwe="CWE-98",
        severity="critical",
        detector="php_include_var",
        description="include/require s cestou z requestu – načtení libovolného souboru",
        fix="Whitelist povolených stránek, nikdy cestu přímo ze vstupu",
    ),
    # ── JavaScript / Node.js ──────────────────────────────────
    Signature(
        id="js-xss-innerhtml",
        language="javascript",
        type="Cross-Site Scripting – XSS",
        cwe="CWE-79",
        severity="high",
        detector="js_innerhtml",
        description="Do innerHTML/outerHTML jde neošetřená hodnota",
        fix="textContent, nebo sanitizace přes DOMPurify.sanitize()",
    ),
    Signature(
        id="js-xss-document-write",
        language="javascript",
        type="Cross-Site Scripting – XSS",
        cwe="CWE-79",
        severity="high",
        pattern=r"\bdocument\.write(?:ln)?\s*\((?!\s*[\"'][^\"'\n+]*[\"']\s*\))",
        description="document.write() vypisuje hodnotu z proměnné jako HTML",
        fix="Vytvořit element a nastavit textContent",
    ),
    Signature(
        id="js-eval",
        language="javascript",
        type="Code Injection (eval)",
        cwe="CWE-95",
        kb="CWE-502",
        severity="critical",
        pattern=r"(?<![\w.$])eval\s*\(\s*(?![)\"'`\s])|\bnew\s+Function\s*\(",
        description="eval()/new Function() spustí libovolný JavaScript z proměnné",
        fix="eval() nepoužívat; JSON.parse() pro data, whitelist pro akce",
    ),
    Signature(
        id="js-sqli",
        language="javascript",
        type="SQL Injection",
        cwe="CWE-89",
        severity="critical",
        pattern=(
            _sql_string() + r"\s*\+\s*(?![\"'`])[\w$(]"
            r"|`(?=[^`\n]*\b(?:SELECT\b[^`\n]*\bFROM|INSERT\s+INTO|UPDATE\b[^`\n]*\bSET|DELETE\s+FROM|WHERE)\b)"
            r"(?=[^`\n]*\$\{)[^`\n]*`"
        ),
        ignore_case=True,
        description="SQL dotaz se skládá z proměnné (konkatenace nebo template literal)",
        fix="Parametrizovaný dotaz (db.query('… WHERE id = ?', [id])) nebo ORM",
    ),
    Signature(
        id="js-hardcoded-secret",
        language="javascript",
        type="Hardcoded Secrets",
        cwe="CWE-798",
        severity="high",
        pattern=r"\b(?:const|let|var)\s+\w*" + _SECRET_NAME + r"\w*\s*=\s*[\"'`][^\"'`\n]{6,}[\"'`]",
        unless_line=_NOT_A_SECRET,
        ignore_case=True,
        description="Secret, token nebo API klíč je natvrdo v kódu",
        fix="process.env + .env mimo repozitář, uniklý klíč zneplatnit",
    ),
    Signature(
        id="js-credentials-url",
        language="javascript",
        type="Hardcoded Secrets",
        cwe="CWE-798",
        severity="high",
        pattern=r"[\"'`][a-z][\w+.-]*://[^/\s:\"'`@]+:[^@/\s\"'`]+@",
        ignore_case=True,
        description="Připojovací řetězec obsahuje jméno a heslo",
        fix="Údaje do proměnných prostředí, ne do zdrojového kódu",
    ),
    Signature(
        id="js-nosql-injection",
        language="javascript",
        type="NoSQL Injection",
        cwe="CWE-943",
        kb="CWE-89",
        severity="critical",
        detector="js_nosql_injection",
        description="Hodnota z req.body jde bez kontroly typu do MongoDB dotazu ({\"$gt\": \"\"})",
        fix="Ověřit typ (typeof === 'string'), převést String() nebo použít mongo-sanitize",
    ),
    Signature(
        id="js-prototype-pollution",
        language="javascript",
        type="Prototype Pollution",
        cwe="CWE-1321",
        severity="high",
        detector="js_prototype_pollution",
        description="Rekurzivní merge kopíruje klíče bez kontroly __proto__/constructor",
        fix="Přeskočit klíče __proto__, constructor, prototype; Object.create(null)",
    ),
    Signature(
        id="js-missing-authz",
        language="javascript",
        type="Broken Access Control",
        cwe="CWE-862",
        kb="CWE-284",
        severity="high",
        pattern=r"\b(?:app|router)\.(?:delete|put|patch)\s*\(\s*[\"'`][^\"'`\n]+[\"'`]\s*,\s*(?:async\s+)?(?:\(|function\b|[\w$]+\s*=>)",
        description="Endpoint měnící data nemá autentizaci ani kontrolu oprávnění",
        fix="Auth middleware a kontrola vlastnictví objektu na serveru",
    ),
    Signature(
        id="js-jwt-no-expiry",
        language="javascript",
        type="Broken Authentication (JWT bez expirace)",
        cwe="CWE-613",
        kb="CWE-287",
        severity="medium",
        detector="js_jwt_no_expiry",
        description="jwt.sign() bez expiresIn – token platí navždy",
        fix="Krátká expirace (expiresIn: '1h') a silný secret z prostředí",
    ),
    Signature(
        id="js-login-rate-limit",
        language="javascript",
        type="Chybějící rate limiting",
        cwe="CWE-307",
        kb="CWE-287",
        severity="medium",
        confidence="medium",
        pattern=r"\b(?:app|router)\.post\s*\(\s*[\"'`][^\"'`\n]*(?:login|signin|auth)[^\"'`\n]*[\"'`]",
        unless_file=r"(?i)rate-?limit|limiter|slowDown|express-brute",
        once_per_file=True,
        ignore_case=True,
        description="Přihlášení nemá omezení počtu pokusů – hrubá síla na hesla",
        fix="express-rate-limit na přihlašovací endpoint",
    ),
    Signature(
        id="js-open-redirect",
        language="javascript",
        type="Open Redirect",
        cwe="CWE-601",
        severity="medium",
        detector="js_open_redirect",
        description="Přesměrování na adresu z URL parametru bez kontroly",
        fix="Whitelist domén (new URL(x).hostname) nebo jen relativní cesty",
    ),
    Signature(
        id="js-cors-wildcard",
        language="javascript",
        type="CORS – libovolný origin",
        cwe="CWE-942",
        severity="medium",
        pattern=r"\borigin\s*:\s*[\"'`]\*[\"'`]",
        require_file=r"credentials\s*:\s*true",
        description="CORS povoluje všechny domény a zároveň posílá credentials",
        fix="Konkrétní seznam povolených originů",
    ),
    Signature(
        id="js-localstorage-secret",
        language="javascript",
        type="Citlivá data v localStorage",
        cwe="CWE-922",
        severity="low",
        pattern=r"\blocalStorage\.setItem\s*\(\s*[\"'`][\w-]*(?:token|auth|jwt|session|password|secret|user|credential)[\w-]*[\"'`]",
        ignore_case=True,
        description="Token nebo osobní data v localStorage přečte každý skript na stránce (XSS)",
        fix="HttpOnly cookie pro tokeny, citlivá data v prohlížeči neukládat",
    ),
    Signature(
        id="js-child-process",
        language="javascript",
        type="Command Injection",
        cwe="CWE-78",
        severity="critical",
        pattern=r"\b(?:exec|execSync)\s*\(\s*(?:`[^`\n]*\$\{|[\"'][^\"'\n]*[\"']\s*\+|[\w$.]+\s*[,)])",
        require_file=r"child_process",
        description="child_process.exec() spouští shell s příkazem z proměnné",
        fix="execFile()/spawn() s polem argumentů a bez shellu",
    ),
    # ── C++ ───────────────────────────────────────────────────
    Signature(
        id="cpp-strcpy",
        language="cpp",
        type="Buffer Overflow",
        cwe="CWE-120",
        kb="CWE-121",
        severity="critical",
        pattern=r"(?<![\w.>:])(?:strcpy|strcat|wcscpy|wcscat|lstrcpy\w*|lstrcat\w*)\s*\(",
        description="strcpy()/strcat() kopíruje bez kontroly délky cílového bufferu",
        fix="std::string, případně strncpy/snprintf s velikostí bufferu",
    ),
    Signature(
        id="cpp-gets",
        language="cpp",
        type="Buffer Overflow",
        cwe="CWE-242",
        kb="CWE-121",
        severity="critical",
        pattern=r"(?<![\w.>:])gets\s*\(",
        description="gets() nemá žádnou kontrolu délky vstupu",
        fix="std::getline(std::cin, s) nebo fgets(buf, sizeof(buf), stdin)",
    ),
    Signature(
        id="cpp-sprintf",
        language="cpp",
        type="Buffer Overflow",
        cwe="CWE-120",
        kb="CWE-121",
        severity="high",
        pattern=r"(?<![\w.>:])v?sprintf\s*\(",
        description="sprintf() zapisuje bez omezení velikosti bufferu",
        fix="snprintf(buf, sizeof(buf), …) nebo std::format/std::string",
    ),
    Signature(
        id="cpp-scanf-s",
        language="cpp",
        type="Buffer Overflow",
        cwe="CWE-120",
        kb="CWE-121",
        severity="high",
        pattern=r"\b(?:scanf|sscanf|fscanf)\s*\([^\n]*%s",
        description="%s ve scanf nemá omezenou délku",
        fix="Šířka pole (%19s) nebo std::cin >> std::string",
    ),
    Signature(
        id="cpp-format-string",
        language="cpp",
        type="Format String Vulnerability",
        cwe="CWE-134",
        severity="high",
        pattern=(
            r"(?<![\w.>:])v?printf\s*\(\s*(?![\"'])[\w.\->\[\]]+\s*\)"
            r"|(?<![\w.>:])v?fprintf\s*\(\s*[\w.\->]+\s*,\s*(?![\"'])[\w.\->\[\]]+\s*\)"
            r"|\bsyslog\s*\(\s*\w+\s*,\s*(?![\"'])[\w.\->\[\]]+\s*\)"
        ),
        description="Proměnná je použitá jako formátovací řetězec printf()",
        fix="printf(\"%s\", text)",
    ),
    Signature(
        id="cpp-system",
        language="cpp",
        type="Command Injection",
        cwe="CWE-78",
        severity="critical",
        pattern=r"(?<![\w.>:])(?:system|popen|_popen|_wsystem|WinExec)\s*\(\s*(?![\"'])",
        description="system()/popen() spouští příkaz složený z proměnné",
        fix="execve()/CreateProcess s explicitními argumenty, vstup validovat",
    ),
    Signature(
        id="cpp-int-overflow",
        language="cpp",
        type="Integer Overflow",
        cwe="CWE-190",
        severity="high",
        pattern=(
            r"\b(?:unsigned\s+int|unsigned|int|long|short|u?int32_t|u?int16_t)\s+\w+\s*=\s*[\w.\->]+\s*\*\s*sizeof\s*\("
            r"|\bmalloc\s*\(\s*[\w.\->]+\s*\*\s*[\w.\->]+\s*\)"
        ),
        description="Velikost alokace se násobí bez kontroly přetečení",
        fix="Kontrola count > SIZE_MAX / sizeof(T) nebo std::vector",
    ),
    Signature(
        id="cpp-use-after-free",
        language="cpp",
        type="Use-After-Free",
        cwe="CWE-416",
        severity="critical",
        detector="cpp_use_after_free",
        description="Pointer se používá po delete/free",
        fix="std::unique_ptr, po uvolnění pointer = nullptr",
    ),
    Signature(
        id="cpp-uninitialized",
        language="cpp",
        type="Uninitialized Variable Usage",
        cwe="CWE-908",
        severity="medium",
        detector="cpp_uninitialized",
        description="Proměnná se čte dřív, než dostala hodnotu",
        fix="Inicializovat při deklaraci (int value = 0;)",
    ),
    # ── SQL ───────────────────────────────────────────────────
    Signature(
        id="sql-dynamic-concat",
        language="sql",
        type="SQL Injection",
        cwe="CWE-89",
        severity="critical",
        pattern=r"\bSET\s+@\w+\s*\+?=\s*N?'[^\n]*'\s*\+\s*@\w+|\bEXEC(?:UTE)?\s*\(\s*N?'[^\n]*'\s*\+\s*@",
        require_file=r"(?i)\bEXEC(?:UTE)?\b",
        ignore_case=True,
        description="Dynamické SQL se skládá konkatenací parametru a pak spouští přes EXEC",
        fix="sp_executesql s parametry (@params) místo skládání řetězce",
    ),
    Signature(
        id="sql-excessive-grant",
        language="sql",
        type="Nadměrná oprávnění databázového účtu",
        cwe="CWE-250",
        kb_name="Nadměrná oprávnění databázového účtu",
        severity="high",
        pattern=(
            r"\bGRANT\s+(?:ALL\b|CONTROL\b|ALTER\b|DROP\b|IMPERSONATE\b|TAKE\s+OWNERSHIP\b"
            r"|CREATE\s+(?:TABLE|PROCEDURE|VIEW|USER|LOGIN|DATABASE)\b)"
            r"|\bsp_addrolemember\s+N?'db_owner'|\bALTER\s+(?:SERVER\s+)?ROLE\s+(?:db_owner|sysadmin)\s+ADD\s+MEMBER"
        ),
        ignore_case=True,
        description="Aplikační účet dostává práva, která nepotřebuje (DROP/ALTER/ALL)",
        fix="Least privilege – jen SELECT/INSERT/UPDATE na potřebné tabulky",
    ),
    Signature(
        id="sql-plaintext-password",
        language="sql",
        type="Heslo uložené v čitelné podobě",
        cwe="CWE-256",
        kb="CWE-327",
        severity="high",
        pattern=r"^\s*\[?(?:password|passwd|pwd|heslo)\]?\s+N?(?:VAR)?CHAR\s*\(",
        ignore_case=True,
        description="Sloupec pro heslo ukládá text, ne hash",
        fix="Ukládat jen hash (bcrypt/argon2) do sloupce PasswordHash",
    ),
    Signature(
        id="sql-unencrypted-sensitive",
        language="sql",
        type="Nešifrovaná citlivá data",
        cwe="CWE-311",
        severity="high",
        pattern=r"^\s*\[?(?:card_?number|credit_?card\w*|cc_?number|cvv|cvc|ssn|rodne_?cislo)\]?\s+N?(?:VAR)?CHAR\s*\(",
        ignore_case=True,
        description="Číslo karty / CVV se ukládá nešifrovaně",
        fix="Šifrování sloupce (Always Encrypted / ENCRYPTBYKEY), CVV neukládat vůbec",
    ),
    Signature(
        id="sql-xp-cmdshell",
        language="sql",
        type="Command Injection (xp_cmdshell)",
        cwe="CWE-78",
        severity="critical",
        pattern=r"\bsp_configure\s+N?'xp_cmdshell'\s*,\s*1\b|\bEXEC(?:UTE)?\s+(?:master\.(?:dbo)?\.)?xp_cmdshell\b",
        ignore_case=True,
        description="xp_cmdshell spouští příkazy operačního systému z SQL",
        fix="xp_cmdshell vypnout (sp_configure 'xp_cmdshell', 0) a nepoužívat",
    ),
)
