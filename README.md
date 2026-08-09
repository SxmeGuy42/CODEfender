# 🛡️ CODEfender

Bezpečnostní agent pro analýzu kódu - AI-powered SAST nástroj kombinující statické analyzátory s LLM.

---

## 🚀 Rychlý start

```powershell
# 1. Nainstaluj závislosti
.\scripts\install.ps1

# 2. Vlož API klíč do codefender/agent/graph.py (řádek ~20)

# 3. Spusť server
python run.py

# 4. Otevři http://localhost:8080
```

📖 **Detailní návod:** [docs/START-HERE.md](docs/START-HERE.md)

---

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

---

## 🏗️ Struktura projektu

```
CODEfender/
├── codefender/               # 🤖 CODEfender aplikace
│   ├── agent/                #    AI agent (LangGraph)
│   │   ├── graph.py
│   │   ├── state.py
│   │   ├── steering_loader.py
│   │   └── tools/
│   ├── steering/             # 📋 Instrukce pro agenta
│   │   ├── product.md
│   │   ├── tech.md
│   │   ├── structure.md
│   │   ├── behaviour-persona.md
│   │   ├── workflow-postup.md
│   │   ├── vulnerabilities-db.md
│   │   └── output-format.md
│   ├── test_cases/           #    Testovací soubory
│   ├── results/              #    Výstupy analýz
│   └── app_gradio.py         #    Webové rozhraní
├── docs/                     # 📚 Dokumentace
│   ├── START-HERE.md
│   ├── SETUP.md
│   ├── CHANGELOG.md
│   └── specs/                #    Specifikace projektu
├── kiro/                     # ⚙️ Kiro IDE konfigurace
├── scripts/                  # 🔧 Pomocné skripty
│   ├── install.ps1
│   └── run-server.ps1
├── run.py                    # ▶️ Hlavní spouštěcí skript
├── requirements.txt          # 📦 Python závislosti
└── package.json              # 📦 Node.js závislosti
```

---

## 🚀 Rychlé spuštění z Kiro IDE

### 1️⃣ První instalace

Před prvním spuštěním nainstaluj závislosti:

**Přes Kiro terminál:**
```powershell
pip install -r requirements.txt
npm install
```

### 2️⃣ Nastav API klíč

Edituj soubor `codefender/agent/graph.py` (řádek ~20) a vlož svůj API klíč:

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

#### **Možnost A: PowerShell skript (doporučeno)**
```powershell
.\scripts\run-server.ps1
```

#### **Možnost B: Přes Run & Debug**
1. Stiskni `F5` nebo jdi do Run & Debug (`Ctrl+Shift+D`)
2. Vyber: `🛡️ Run CODEfender Server`
3. Stiskni Play (zelená šipka)

#### **Možnost C: Přímo přes Python**
```powershell
python run.py
```

### 4️⃣ Použití

Otevři http://localhost:8080 v prohlížeči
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
├── app_gradio.py             # Gradio webové rozhraní
├── test_cases/
│   ├── vulnerable/           # Testovací zranitelné soubory
│   └── clean/                # Testovací bezpečné soubory
└── .kiro/
    └── steering/             # Instrukce pro chování agenta
```

## � Dokumentace

- 📖 **[Úvodní návod](docs/START-HERE.md)** - Krok za krokem instalace a použití
- ⚙️ **[Rychlý setup](docs/SETUP.md)** - Zkrácený návod pro zkušené uživatele
- 📝 **[Changelog](docs/CHANGELOG.md)** - Historie změn a verzí
- 🧠 **[Chování agenta](codefender/steering/behaviour-persona.md)** - Styl komunikace a pravidla
- 📊 **[Formát výstupu](codefender/steering/output-format.md)** - Struktura reportů
- 🔍 **[Workflow](codefender/steering/workflow-postup.md)** - Postup analýzy
- 🛡️ **[Databáze zranitelností](codefender/steering/vulnerabilities-db.md)** - Katalog bezpečnostních slabin

---

## �🔧 Technologie

- **Backend:** Python 3.11+, LangChain, LangGraph
- **Frontend:** Gradio
- **LLM:** Anthropic Claude / OpenAI GPT
- **SAST nástroje:**
  - Python: Bandit, Semgrep
  - JavaScript: ESLint + security plugins
  - PHP: Semgrep
  - C/C++: Cppcheck
  - SQL: Pattern matching

## 📝 Použití z kódu

```python
import sys
sys.path.insert(0, 'codefender')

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
- `codefender/test_cases/vulnerable/python/sql_injection_01.py`
- `codefender/test_cases/vulnerable/php/xss_01.php`
- `codefender/test_cases/vulnerable/javascript/xss_01.js`
- `codefender/test_cases/vulnerable/cpp/buffer_overflow_01.cpp`

**Bezpečné soubory (kontrola false positive):**
- `codefender/test_cases/clean/python/secure_db_01.py`
- `codefender/test_cases/clean/php/secure_db_01.php`
- `codefender/test_cases/clean/javascript/secure_dom_01.js`
- `codefender/test_cases/clean/cpp/secure_string_01.cpp`

## 🛑 Zastavení serveru

- V terminálu: `Ctrl+C`
- V Run & Debug: Klikni na červené tlačítko Stop

---

## 📚 Více informací

- Agent je akademický prototyp, ne náhrada penetračního testu
- Vždy ověř nálezy manuální kontrolou
- Opravený kód je generován automaticky - kontroluj před použitím
- Pro lokální použití je API klíč přímo v kódu (`agent/graph.py`)


## 📚 Dokumentace

| Dokument | Popis |
|----------|-------|
| 📖 [START-HERE.md](docs/START-HERE.md) | Úvodní návod krok za krokem |
| ⚙️ [SETUP.md](docs/SETUP.md) | Rychlý setup pro zkušené |
| 📝 [CHANGELOG.md](docs/CHANGELOG.md) | Historie změn a verzí |
| 📂 [PROJECT-STRUCTURE.md](docs/PROJECT-STRUCTURE.md) | Organizace souborů a průchod dat |
| 🔗 [STEERING-INTEGRATION.md](docs/STEERING-INTEGRATION.md) | Integrace steering files do agenta |

### Steering Files (pravidla pro agenta)

| Soubor | Účel |
|--------|------|
| 🧠 [behaviour-persona.md](codefender/steering/behaviour-persona.md) | Definuje chování a styl komunikace agenta |
| 📊 [output-format.md](codefender/steering/output-format.md) | Přesný formát výstupních reportů |
| 🔍 [workflow-postup.md](codefender/steering/workflow-postup.md) | Krok-za-krokem postup analýzy |
| 🛡️ [vulnerabilities-db.md](codefender/steering/vulnerabilities-db.md) | Katalog bezpečnostních slabin a řešení |
| 🎯 [product.md](codefender/steering/product.md) | Účel a cíl projektu |
| 🏗️ [structure.md](codefender/steering/structure.md) | Struktura repozitáře |
| ⚙️ [tech.md](codefender/steering/tech.md) | Technologický stack |

**Jak to funguje:** Agent automaticky načítá všechny steering files z `codefender/steering/` při spuštění a řídí se jimi během analýzy. Pro více informací viz [STEERING-INTEGRATION.md](docs/STEERING-INTEGRATION.md).
