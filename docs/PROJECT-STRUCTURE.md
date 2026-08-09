# 📂 Struktura projektu CODEfender

Tento dokument popisuje organizaci souborů a složek v projektu.

---

## 📁 Hlavní adresáře

### `app_gradio.py` 
🌐 **Webové rozhraní**
- Gradio aplikace s GUI
- Nahrávání souborů, analýza, zobrazení reportů
- Běží na http://localhost:8080

### `agent/`
🤖 **Jádro AI agenta**
- `graph.py` - LangGraph orchestrace (stavový graf analýzy)
- `state.py` - Definice stavového modelu (AgentState, SecurityFinding)
- `tools/` - Nástroje pro analýzu
  - `static_analysis.py` - SAST nástroje (Bandit, Semgrep, ESLint, Cppcheck)
  - `llm_review.py` - LLM kontextová analýza

### `scripts/`
🔧 **Instalační a spouštěcí skripty**
- `install.ps1` - Instalace Python a Node.js závislostí
- `run-server.ps1` - Spuštění Gradio serveru

### `docs/`
📚 **Dokumentace projektu**
- `START-HERE.md` - Úvodní návod krok za krokem
- `SETUP.md` - Rychlý setup pro zkušené uživatele
- `CHANGELOG.md` - Historie změn a verzí
- `PROJECT-STRUCTURE.md` - Tento soubor

### `test_cases/`
🧪 **Testovací soubory**
- `vulnerable/` - Úmyslně zranitelné kódy pro testování detekce
  - `python/` - SQL injection, command injection
  - `php/` - SQL injection, XSS
  - `javascript/` - XSS, NoSQL injection
  - `cpp/` - Buffer overflow
  - `sql/` - SQL injection patterns
- `clean/` - Bezpečné kódy pro testování false positive
  - `python/` - Secure DB, subprocess
  - `php/` - Secure DB, output
  - `javascript/` - Secure DOM, API
  - `cpp/` - Secure string operations
  - `sql/` - Secure queries

### `.kiro/`
⚙️ **Konfigurace Kiro IDE**
- `steering/` - Instrukce pro chování agenta
  - `product.md` - Účel a cílový uživatel
  - `tech.md` - Technologický stack
  - `structure.md` - Struktura repozitáře
  - `behaviour-persona.md` - Chování a styl komunikace
  - `output-format.md` - Struktura reportů
  - `workflow-postup.md` - Postup analýzy
  - `vulnerabilities-db.md` - Databáze bezpečnostních slabin
- `specs/` - Specifikace projektu
  - `security-web-agent/` - Spec pro webovou aplikaci

### `.vscode/`
🔧 **VS Code / Kiro konfigurace**
- `launch.json` - Debug konfigurace (F5 spuštění)
- `tasks.json` - Tasks (instalace, spuštění serveru)

---

## 📄 Kořenové soubory

| Soubor | Popis |
|--------|-------|
| `requirements.txt` | Python závislosti (Gradio, LangChain, LangGraph...) |
| `package.json` | Node.js závislosti (ESLint toolchain) |
| `.gitignore` | Soubory ignorované Gitem |
| `.env` | API klíče (lokálně, necommituje se) |
| `README.md` | Hlavní dokumentace projektu |

---

## 🔄 Průchod dat aplikací

```
┌─────────────────┐
│  Uživatel       │
│  (prohlížeč)    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  app_gradio.py  │  ◄─── Webové rozhraní
│  (Gradio UI)    │
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  agent/graph.py │  ◄─── LangGraph orchestrace
│  (4 kroky)      │
└────────┬────────┘
         │
         ├──► Krok 1: Identifikace kontextu (detekce jazyka)
         │
         ├──► Krok 2: Statická analýza
         │            │
         │            ├─► agent/tools/static_analysis.py
         │            │   ├─► Bandit (Python)
         │            │   ├─► Semgrep (všechny jazyky)
         │            │   ├─► ESLint (JavaScript)
         │            │   └─► Cppcheck (C/C++)
         │
         ├──► Krok 3: LLM review
         │            │
         │            └─► agent/tools/llm_review.py
         │                └─► Claude/GPT API
         │
         └──► Krok 4: Generování reportu
                      │
                      └─► Formát dle .kiro/steering/output-format.md
```

---

## 🎯 Vstupní body aplikace

### Pro běžné použití:
```powershell
.\scripts\run-server.ps1
```
nebo
```powershell
py app_gradio.py
```

### Pro vývoj v Kiro:
- **F5** - Debug mode
- **Ctrl+Shift+P** → `Tasks: Run Task` → `Run CODEfender Server`

---

## 📝 Závislosti mezi soubory

```
app_gradio.py
  └─► agent/graph.py
       ├─► agent/state.py
       └─► agent/tools/
            ├─► static_analysis.py
            └─► llm_review.py
```

Žádné cyklické závislosti. Čistá hierarchie.

---

## 🔒 Citlivé soubory

⚠️ **Tyto soubory NIKDY necommituj:**
- `.env` - API klíče

✅ **Už v .gitignore:**
- `__pycache__/`
- `node_modules/`
- `.env`
- `*.pyc`
