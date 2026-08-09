# 📝 Changelog - CODEfender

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
