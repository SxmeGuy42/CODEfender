# 🛡️ CODEfender

Bezpečnostní agent pro analýzu kódu - AI-powered SAST nástroj kombinující statické analyzátory s LLM.

## 📋 Popis

CODEfender analyzuje nahraný kód a identifikuje:
- SQL Injection
- XSS (Cross-Site Scripting)
- Command Injection
- Buffer Overflow (C/C++)
- Hardcoded Secrets
- Broken Access Control
- A další bezpečnostní slabiny

**Podporované jazyky:** Python, PHP, JavaScript/TypeScript, C/C++, SQL

## 🚀 Rychlé spuštění z Kiro IDE

### 1️⃣ První instalace

Před prvním spuštěním nainstaluj závislosti:

**Přes Kiro terminál:**
```powershell
pip install -r requirements.txt
npm install
```

### 2️⃣ Nastav API klíč

Edituj soubor `agent/graph.py` (řádek ~20) a vlož svůj API klíč:

```python
ANTHROPIC_API_KEY = "sk-ant-tvůj-klíč-zde"
# nebo
OPENAI_API_KEY = "sk-tvůj-klíč-zde"
```

**Kde získat API klíč:**
- Anthropic: https://console.anthropic.com/
- OpenAI: https://platform.openai.com/

### 3️⃣ Spuštění serveru

Máš několik možností:

#### **Možnost A: Přes Command Palette (doporučeno)**
1. Stiskni `Ctrl+Shift+P`
2. Napiš: `Tasks: Run Task`
3. Vyber: `Run CODEfender Server`
4. Server se spustí a otevře prohlížeč na http://localhost:8000

#### **Možnost B: Přes Run & Debug**
1. Stiskni `F5` nebo jdi do Run & Debug (`Ctrl+Shift+D`)
2. Vyber: `🛡️ Run CODEfender Server`
3. Stiskni Play (zelená šipka)

#### **Možnost C: Přes PowerShell skript**
V Kiro terminálu:
```powershell
.\run-server.ps1
```

#### **Možnost D: Manuálně**
```powershell
chainlit run app.py -w
```

### 4️⃣ Použití

1. Otevři http://localhost:8000 v prohlížeči
2. Nahraj soubor s kódem pomocí 📎 tlačítka
3. Agent automaticky provede analýzu
4. Zobrazí se strukturovaný report s nálezy
5. Napiš ID číslo nálezu pro detailní vysvětlení
6. Napiš "oprav" pro generování opravené verze

## 🏗️ Struktura projektu

```
CODEfender/
├── agent/
│   ├── graph.py              # LangGraph orchestrace
│   ├── state.py              # Stavový model
│   └── tools/
│       ├── static_analysis.py    # SAST nástroje
│       └── llm_review.py         # LLM analýza
├── app.py                    # Chainlit webové rozhraní
├── test_cases/
│   ├── vulnerable/           # Testovací zranitelné soubory
│   └── clean/                # Testovací bezpečné soubory
├── .chainlit/
│   └── config.toml           # Konfigurace UI
├── public/
│   ├── theme.json            # Barevné schéma
│   └── stylesheet.css        # Vlastní CSS
└── .kiro/
    └── steering/             # Instrukce pro chování agenta
```

## 🔧 Technologie

- **Backend:** Python 3.11+, LangChain, LangGraph
- **Frontend:** Chainlit (chat UI)
- **LLM:** Anthropic Claude / OpenAI GPT
- **SAST nástroje:**
  - Python: Bandit, Semgrep
  - JavaScript: ESLint + security plugins
  - PHP: Semgrep
  - C/C++: Cppcheck
  - SQL: Pattern matching

## 📝 Použití z kódu

```python
from agent.graph import analyze_code

# Načti soubor
with open('test.py', 'r') as f:
    content = f.read()

# Spusť analýzu
result = analyze_code(
    file_content=content,
    file_name='test.py'
)

# Zobraz report
print(result['report'])
```

## 🧪 Testování

Vyzkoušej agenta na testovacích souborech:

**Zranitelné soubory:**
- `test_cases/vulnerable/python/sql_injection_01.py`
- `test_cases/vulnerable/php/xss_01.php`
- `test_cases/vulnerable/javascript/xss_01.js`
- `test_cases/vulnerable/cpp/buffer_overflow_01.cpp`

**Bezpečné soubory (kontrola false positive):**
- `test_cases/clean/python/secure_db_01.py`
- `test_cases/clean/php/secure_db_01.php`
- `test_cases/clean/javascript/secure_dom_01.js`
- `test_cases/clean/cpp/secure_string_01.cpp`

## 🛑 Zastavení serveru

- V terminálu: `Ctrl+C`
- V Run & Debug: Klikni na červené tlačítko Stop

## 📚 Více informací

- Chování agenta: `.kiro/steering/behaviour-persona.md`
- Formát výstupu: `.kiro/steering/output-format.md`
- Postup analýzy: `.kiro/steering/workflow-postup.md`
- Databáze zranitelností: `.kiro/steering/vulnerabilities-db.md`

## ⚠️ Poznámky

- Agent je akademický prototyp, ne náhrada penetračního testu
- Vždy ověř nálezy manuální kontrolou
- Opravený kód je generován automaticky - kontroluj před použitím
- Pro lokální použití je API klíč přímo v kódu (`agent/graph.py`)
