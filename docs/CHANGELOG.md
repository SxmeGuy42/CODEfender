# 📝 Changelog - CODEfender

## Verze 4.1 - Úklid zbytků webové architektury (2026-08-09)

### ❌ Odstraněno
- **`docs/specs/security-web-agent/`** – specs (`design.md`, `requirements.md`, `tasks.md`)
  popisující starou webovou architekturu (Gradio UI + LangGraph agent + Chainlit),
  která byla v v4.0 zcela nahrazena Kiro agentem a desktopovou aplikací
- **`docs/specs/legacy-web-app/`** a celá složka `docs/specs/` (po odstranění obsahu
  zůstala prázdná)
- `codefender/__pycache__/` – zbytkové zkompilované soubory

### 🔄 Změněno
- `docs/PROJECT-STRUCTURE.md` – odstraněn odkaz na neexistující `docs/specs/`

---

## Verze 4.0 - Kiro jako agent + desktopová aplikace (2026-08-09)

Zásadní změna architektury: agentem už není vlastní LangGraph pipeline s API klíčem
třetí strany, ale **Kiro** řízené steering files. Webové rozhraní nahradila
desktopová aplikace.

### ✅ Přidáno
- **`codefender/acp_client.py`** – klient Agent Client Protocol (JSON-RPC 2.0 přes stdio)
  spouští `kiro-cli acp --agent codefender`
- **`codefender/app.py`** – desktopové GUI v PySide6: chat, vložení textu,
  přiložení souboru, výběr modelu
- **`codefender/ui_theme.py`** – QSS styl (retro CRT terminál)
- **`.kiro/agents/codefender.json`** – definice agenta `codefender`
  (nástroje, permissions, welcomeMessage)
- **Výběr modelu v aplikaci** – seznam se načítá z ACP session, přepnutí bez zásahu do kódu
- **Detekce nepřihlášeného `kiro-cli`** – aplikace upozorní a poradí `kiro-cli login`
  místo nejasné chyby „Internal error“
- **Dialog pro povolení nástroje** – uživatel rozhoduje o nástrojích mimo whitelist
- `scripts/run-app.ps1`

### 🔄 Změněno
- **Steering files přesunuty:** `codefender/steering/` → **`.kiro/steering/`**
  (aby je Kiro skutečně načítalo)
- **Opraven rozbitý YAML frontmatter** ve steering files (`\---` → `---`);
  `vulnerabilities-db.md` frontmatter neměl vůbec, takže se nenačítal
- **`product.md`, `tech.md`, `structure.md`** – aktualizovány technické a strukturní
  informace (desktop místo webu, Kiro místo LangChain/API klíčů)
- **`behaviour-persona.md`, `workflow-postup.md`, `vulnerabilities-db.md`,
  `output-format.md`** – obsah pravidel **nezměněn**, upraven jen frontmatter
- `run.py` – spouští desktopovou aplikaci
- `requirements.txt` – PySide6 + SAST nástroje; bez gradio/langchain/langgraph
- `.vscode/launch.json`, `tasks.json` – desktopová aplikace
- `scripts/install.ps1` – kontroluje i Kiro CLI

### ❌ Odstraněno
- **Gradio webové rozhraní** – `codefender/app_gradio.py`
- **Vlastní agent** – `codefender/agent/` (`graph.py`, `state.py`,
  `steering_loader.py`, `tools/static_analysis.py`, `tools/llm_review.py`)
- **Závislosti:** gradio, langchain, langgraph, langchain-anthropic, langchain-openai
- **`.env`** – aplikace už nepracuje s API klíči
- `kiro/` (nahrazeno `.kiro/`), `scripts/run-server.ps1`
- Obsolete dokumentace popisující starou architekturu: `DATA-FLOW.md`,
  `FINAL-STRUCTURE.md`, `KIRO-FILES-UPDATE.md`, `PROJECT-REORGANIZATION.md`,
  `REORGANIZATION-SUMMARY.md`, `STEERING-FILES-SUMMARY.md`, `STEERING-INTEGRATION.md`
- `docs/{design,requirements,tasks}.md` přesunuty do `docs/specs/legacy-web-app/`

### 🔒 Bezpečnost
- Agent má **zakázaný zápis** do souborů (`fs_write` = deny); opravený kód dodává
  jako text v chatu
- `shell` je povolený **jen** pro SAST nástroje (bandit, semgrep, cppcheck,
  flawfinder, eslint, phpcs); destruktivní příkazy jsou v denylistu
- Klient neinzeruje `fs.writeTextFile` ani `terminal` – zápis blokovaný i na
  úrovni protokolu
- **Odstraněn hardcoded API klíč** ze stromu (byl v `agent/graph.py`).
  ⚠️ Klíč zůstává v git historii (commit `630ff3c`) – je nutné ho revokovat.

### 🐛 Opraveno
- `session/prompt` používá pole `prompt` (ne `content`) – ověřeno proti
  kiro-cli 2.16.2, které jinak vrací `missing field 'prompt'`
- `resource` ContentBlock se posílá jen když agent hlásí
  `promptCapabilities.embeddedContext: true` (kiro-cli 2.16.2 ho nepodporuje)
- Výběr modelu funguje na obou API: standardní `session/set_config_option`
  i legacy `session/set_model`

### ⚠️ Nový předpoklad
Aplikace vyžaduje nainstalované a **přihlášené** Kiro CLI:

```powershell
irm 'https://cli.kiro.dev/install.ps1' | iex
kiro-cli login
```

---

## Verze 3.1 - Steering do codefender/ (2026-08-09)

### 🔄 Změněno
- **Steering files přesunuty:** `steering/` → `codefender/steering/`
- **Důvod:** Logicky patří k CODEfender aplikaci, čistší root struktura

### 📝 Aktualizace
- ✅ `codefender/agent/steering_loader.py` - změněna cesta na `codefender/steering/`
- ✅ `codefender/steering/structure.md` - nová struktura projektu
- ✅ `README.md` - aktualizovány odkazy na steering files
- ✅ Všechny dokumentační soubory

### 🎯 Výhody
- Čistší root (méně top-level složek)
- Steering files logicky součástí aplikace
- Snadnější distribuce celé `codefender/` složky

---

## Verze 3.0 - Finální top-level struktura (2026-08-09)

### 🔄 Změněno
- **Kompletní reorganizace do top-level složek**
- **CODEfender aplikace:** `agent/`, `test_cases/`, `results/`, `app_gradio.py` → `codefender/`
- **Steering files:** `config/steering/` → `steering/` (jasně viditelná top-level složka)
- **Kiro IDE:** `.kiro/` → `kiro/` (bez tečky, viditelná složka)

### ✅ Přidáno
- ✅ **`run.py`** - hlavní spouštěcí skript v root
- ✅ **`kiro/README.md`** - vysvětlení účelu kiro složky
- ✅ **`docs/FINAL-STRUCTURE.md`** - dokumentace finální struktury

### ❌ Odstraněno
- ❌ `.kiro/` (přesunuto do `kiro/`)
- ❌ Staré duplikované složky v root (`agent/`, `config/`, `test_cases/`, `results/`)

### 🎯 Důvod
- Jasná top-level organizace
- Okamžitě viditelné účely složek
- `steering/` jasně viditelná pro editaci
- `codefender/` uzavřená aplikace
- `kiro/` viditelná (ne skrytá s tečkou)

### 📝 Aktualizace
- ✅ `codefender/agent/steering_loader.py` - načítá z `steering/`
- ✅ `steering/structure.md` - nová struktura
- ✅ `README.md` - nové cesty
- ✅ `scripts/run-server.ps1` - spouští `run.py`

---

## Verze 2.2 - Reorganizace projektu (2026-08-09)

### 🔄 Změněno
- **Steering files přesunuty:** `.kiro/steering/` → `config/steering/`
- **Specs přesunuty:** `.kiro/specs/` → `docs/specs/`
- **`agent/steering_loader.py`** - aktualizována cesta k steering files
- **`config/steering/structure.md`** - aktualizována struktura projektu
- **README.md** - aktualizovány všechny odkazy na steering files a specs

### 📝 Dokumentace
- ✅ **[PROJECT-REORGANIZATION.md](PROJECT-REORGANIZATION.md)** - kompletní popis reorganizace
- ✅ **[KIRO-FILES-UPDATE.md](KIRO-FILES-UPDATE.md)** - aktualizován s informací o nové struktuře

### 🎯 Důvod
- Jasné oddělení: `config/` pro CODEfender, `.kiro/` pro Kiro IDE
- Steering files nyní jasně patří CODEfender agentovi
- Specs v `docs/` jako dokumentace pro vývojáře

---

## Verze 2.1 - Integrace Steering Files (2026-08-09)

### ✅ Přidáno
- **`agent/steering_loader.py`** - modul pro automatické načítání steering files
- Funkce `load_steering_files()` - načítá všechny .md soubory ze steering složky
- Funkce `build_system_prompt()` - sestavuje kompletní system prompt pro LLM
- **[STEERING-INTEGRATION.md](STEERING-INTEGRATION.md)** - dokumentace integrace

### 🔄 Změněno
- **`agent/tools/llm_review.py`** - nyní používá steering files pro tvorbu promptů
- **`agent/graph.py`** - report přesně odpovídá formátu z `output-format.md`
- LLM agent se nyní řídí:
  - `behaviour-persona.md` - styl komunikace
  - `workflow-postup.md` - postup analýzy
  - `vulnerabilities-db.md` - znalostní báze slabin
  - `output-format.md` - struktura výstupu

### 🧹 Úklid projektu
- Odstraněna prázdná složka `.files`
- Odstraněny všechny `__pycache__` složky (automaticky generované)
- Složka `results/` zachována pro budoucí metriky

### 📝 Dokumentace
- Aktualizován README.md s informacemi o steering files
- Přidána tabulka všech steering files
- Vysvětlení, jak agent používá steering files

---

## Verze 2.0 - Přechod na Gradio (2026-08-07)

### ✅ Přidáno
- **Gradio webové rozhraní** (`app_gradio.py`) - stabilnější a jednodušší než Chainlit
- Záložkové UI s oddělenými sekcemi pro analýzu a vysvětlení
- Podpora Python 3.14 bez problémů s event loop

### ❌ Odstraněno
- **Chainlit** - mělo problémy s Python 3.14 a asyncio
- `app.py` (původní Chainlit aplikace)
- `.chainlit/` adresář a konfigurace
- `chainlit.md`
- `public/` složka (theme.json, stylesheet.css)
- Testovací soubory: `test_simple.py`, `test_imports.py`, `run_app.py`
- `start.ps1` (nahrazeno `run-server.ps1`)
- Chainlit z `requirements.txt`

### 🔄 Změněno
- **Web framework:** Chainlit → Gradio
- **Port:** 8000 → 8080
- **Spouštění:** `chainlit run app.py` → `py app_gradio.py`
- Aktualizovány všechny dokumentační soubory (README, SETUP, START-HERE)
- Aktualizovány VS Code tasky a launch konfigurace

### 🐛 Opraveno
- Problémy s asyncio event loop v Python 3.14
- Prázdná stránka při spuštění serveru
- Konflikty portů

---

## Verze 1.0 - Počáteční release

### ✅ Funkce
- LangGraph orchestrace s 4 kroky analýzy
- Statická analýza (Bandit, Semgrep, ESLint, Cppcheck)
- LLM kontextová analýza
- Podpora 5 jazyků (Python, PHP, JS, C++, SQL)
- Testovací sada vulnerable/clean kódů
- Steering files pro chování agenta
