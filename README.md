# 🛡️ CODEfender

Desktopová aplikace pro bezpečnostní analýzu kódu. Agentem je **Kiro** řízené steering files – žádná AI třetí strany, žádné API klíče v kódu.

---

## 🚀 Rychlý start

```powershell
# 1. Nainstaluj Kiro CLI (poskytuje agenta) – Windows 11
irm 'https://cli.kiro.dev/install.ps1' | iex

# 2. Přihlas se (otevře prohlížeč)
kiro-cli login

# 3. Nainstaluj Python závislosti
.\scripts\install.ps1

# 4. Spusť aplikaci
py run.py
```

📖 Detailní návod: [docs/START-HERE.md](docs/START-HERE.md)

---

## 📋 Co aplikace dělá

Analyzuje předložený kód a hledá bezpečnostní slabiny, chyby v kódu a potenciální rizika:

- SQL Injection
- XSS (Cross-Site Scripting)
- Command Injection
- Buffer Overflow (C/C++)
- Hardcoded Secrets
- Broken Access Control
- a další podle znalostní báze v `.kiro/steering/vulnerabilities-db.md`

**Podporované jazyky:** Python, PHP, JavaScript/TypeScript, C++, SQL

Nálezy dostaneš seřazené podle závažnosti v tabulce, ke každému popis a doporučené řešení. Opravený kód agent dodá až po tvém vyžádání.

---

## 🖥️ Jak se používá

1. Spusť `py run.py` – otevře se desktopové okno
2. Vyber **model** v rozbalovacím seznamu vpravo nahoře
3. Vlož kód do vstupního pole (napiš nebo `Ctrl+V`) **nebo** klikni na `PŘILOŽIT SOUBOR`
4. Stiskni `Enter` nebo klikni `ANALYZOVAT`
5. Agent vrátí report s nálezy; napiš ID nálezu pro detailní vysvětlení
6. Požádej o opravený kód, pokud ho chceš

Klávesy: `Enter` = odeslat, `Shift+Enter` = nový řádek, `PŘERUŠIT` = zruší běžící analýzu.

---

## 🏗️ Architektura

```
┌──────────────────────────────┐
│  Desktopová aplikace         │   PySide6 (Qt 6)
│  codefender/app.py           │   chat · soubor · výběr modelu
└──────────────┬───────────────┘
               │ JSON-RPC 2.0 (stdin/stdout)
┌──────────────▼───────────────┐
│  codefender/acp_client.py    │   ACP klient
└──────────────┬───────────────┘
               │ kiro-cli acp --agent codefender
┌──────────────▼───────────────┐
│  Kiro agent                  │   analýza + volba modelu
│  .kiro/agents/codefender.json│   nástroje a permissions
│  .kiro/steering/*.md         │   postup, pravidla, formát výstupu
└──────────────────────────────┘
```

Aplikace **neobsahuje logiku analýzy** – je to jen GUI klient. Veškeré chování agenta určují steering files.

---

## 📁 Struktura projektu

```
CODEfender/
├── .kiro/                          # ⚙️ Konfigurace agenta (jádro)
│   ├── steering/                   #    Pravidla řídící agenta
│   │   ├── product.md              #    účel, jazyky, omezení
│   │   ├── tech.md                 #    technologický stack
│   │   ├── structure.md            #    struktura repozitáře
│   │   ├── behaviour-persona.md    #    persona, tón, zákazy
│   │   ├── workflow-postup.md      #    postup analýzy
│   │   ├── vulnerabilities-db.md   #    znalostní báze slabin
│   │   └── output-format.md        #    formát reportu
│   ├── agents/codefender.json      #    definice agenta
│   └── hooks/                      #    Kiro hooks
├── codefender/                     # 🖥️ Desktopová aplikace
│   ├── app.py                      #    GUI (chat, soubor, model)
│   ├── acp_client.py               #    ACP klient pro kiro-cli
│   ├── ui_theme.py                 #    QSS styl (CRT terminál)
│   ├── test_cases/                 #    testovací kódy
│   │   ├── vulnerable/             #    se záměrnými chybami
│   │   └── clean/                  #    bez chyb (false positive)
│   └── results/                    #    výstupy testování
├── docs/                           # 📚 Dokumentace
├── scripts/                        # 🔧 install.ps1, run-app.ps1
├── run.py                          # ▶️ Spouštěč aplikace
├── requirements.txt                # 📦 Python závislosti
└── package.json                    # 📦 ESLint toolchain
```

---

## 🔧 Technologie

| Vrstva | Nástroj |
|--------|---------|
| Agent | Kiro (`kiro-cli acp`) |
| Protokol | Agent Client Protocol (JSON-RPC 2.0 přes stdio) |
| GUI | PySide6 (Qt 6) |
| Model | volí uživatel v aplikaci; inference zajišťuje Kiro |
| SAST | Bandit, Semgrep, ESLint, Cppcheck, Flawfinder |

Aplikace **nespravuje žádné API klíče** – přístup k modelům řeší přihlášení `kiro-cli`.

---

## 🔒 Bezpečnostní model agenta

Agent `codefender` má záměrně omezená práva (`.kiro/agents/codefender.json`):

| Capability | Nastavení |
|------------|-----------|
| `fs_read` | povoleno |
| `fs_write` | **zakázáno** – agent needituje soubory, opravený kód dodá jako text |
| `shell` | povoleno **jen** pro SAST nástroje (bandit, semgrep, cppcheck, flawfinder, eslint, phpcs) |
| ostatní příkazy | vyžádají potvrzení, nebo jsou blokované (`rm`, `curl`, `sudo`, `git push`, …) |

Aplikace navíc neinzeruje `fs.writeTextFile`, takže zápis je blokovaný i na úrovni protokolu.

---

## 🧪 Testování

**Zranitelné soubory** (agent má chyby najít):
- `codefender/test_cases/vulnerable/python/sql_injection_01.py`
- `codefender/test_cases/vulnerable/php/xss_01.php`
- `codefender/test_cases/vulnerable/javascript/xss_01.js`
- `codefender/test_cases/vulnerable/cpp/buffer_overflow_01.cpp`

**Bezpečné soubory** (kontrola falešných poplachů):
- `codefender/test_cases/clean/python/secure_db_01.py`
- `codefender/test_cases/clean/php/secure_db_01.php`
- `codefender/test_cases/clean/javascript/secure_dom_01.js`
- `codefender/test_cases/clean/cpp/secure_string_01.cpp`

---

## ❓ Řešení problémů

| Problém | Řešení |
|---------|--------|
| `kiro-cli nebyl nalezen` | `irm 'https://cli.kiro.dev/install.ps1' \| iex` |
| `Kiro CLI není přihlášené` | `kiro-cli login`, ověř přes `kiro-cli whoami` |
| `Chyba při analýze: Internal error` | Nejčastěji chybějící přihlášení – viz výše |
| `Chybí PySide6` | `py -m pip install -r requirements.txt` |
| Seznam modelů je krátký/divný | Bez přihlášení Kiro použije fallback seznam |

Log agenta: `%TEMP%\kiro-log\logs\kiro-chat.log`

---

## 📚 Dokumentace

| Dokument | Popis |
|----------|-------|
| [START-HERE.md](docs/START-HERE.md) | Návod krok za krokem |
| [SETUP.md](docs/SETUP.md) | Rychlý setup |
| [PROJECT-STRUCTURE.md](docs/PROJECT-STRUCTURE.md) | Struktura a tok dat |
| [CHANGELOG.md](docs/CHANGELOG.md) | Historie změn |

---

## ⚠️ Upozornění

CODEfender je akademický prototyp, ne náhrada penetračního testu ani bezpečnostního auditu. Výstupy vždy ověř manuální kontrolou.
