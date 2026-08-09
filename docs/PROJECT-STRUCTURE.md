# Struktura projektu CODEfender

## 📁 Přehled složek

```
CODEfender/
│
├── 📦 config/                       Runtime konfigurace
│   └── steering/                    Instrukce pro CODEfender agenta
│       ├── product.md               Účel a cíl agenta
│       ├── tech.md                  Technologický stack
│       ├── structure.md             Struktura projektu
│       ├── behaviour-persona.md     Styl komunikace agenta
│       ├── workflow-postup.md       Postup analýzy
│       ├── vulnerabilities-db.md    Katalog slabin
│       └── output-format.md         Formát výstupu
│
├── 🤖 agent/                        Logika AI agenta
│   ├── graph.py                     LangGraph orchestrace
│   ├── state.py                     Stavový model
│   ├── steering_loader.py           Načítání config/steering/
│   └── tools/
│       ├── static_analysis.py       SAST nástroje
│       └── llm_review.py            LLM analýza
│
├── 🌐 app_gradio.py                 Webové rozhraní (Gradio)
│
├── 🧪 test_cases/                   Testovací soubory
│   ├── vulnerable/                  Zranitelné kódy
│   │   ├── python/
│   │   ├── php/
│   │   ├── javascript/
│   │   ├── cpp/
│   │   └── sql/
│   └── clean/                       Bezpečné kódy
│       ├── python/
│       ├── php/
│       ├── javascript/
│       ├── cpp/
│       └── sql/
│
├── 📊 results/                      Výstupy testování (prázdné)
│
├── 🔧 scripts/                      Pomocné skripty
│   ├── install.ps1                  Instalace závislostí
│   └── run-server.ps1               Spuštění serveru
│
├── 📚 docs/                         Dokumentace
│   ├── START-HERE.md                Úvodní návod
│   ├── SETUP.md                     Rychlý setup
│   ├── CHANGELOG.md                 Historie změn
│   ├── PROJECT-STRUCTURE.md         Tento soubor
│   ├── STEERING-INTEGRATION.md      Integrace steering files
│   ├── STEERING-FILES-SUMMARY.md    Průvodce steering files
│   ├── DATA-FLOW.md                 Diagram toku dat
│   ├── KIRO-FILES-UPDATE.md         Historie aktualizací
│   ├── PROJECT-REORGANIZATION.md    Reorganizace projektu
│   ├── REORGANIZATION-SUMMARY.md    Shrnutí reorganizace
│   └── specs/                       Specifikace (pro vývojáře)
│       └── security-web-agent/
│           ├── requirements.md
│           ├── design.md
│           └── tasks.md
│
├── ⚙️ .kiro/                        Konfigurace Kiro IDE
│   ├── README.md                    Účel této složky
│   ├── hooks/                       Kiro IDE hooks
│   └── agents/                      Custom Kiro agents
│
├── 📦 requirements.txt              Python závislosti
├── 📦 package.json                  Node.js závislosti
├── 🔒 .env                          API klíče (necommituje se)
├── 🚫 .gitignore                    Git ignore pravidla
└── 📖 README.md                     Hlavní dokumentace
```

---

## 🎯 Účel jednotlivých složek

### 📦 `config/`
**Účel:** Runtime konfigurace aplikace  
**Pro koho:** CODEfender agent  
**Kdy se načítá:** Při každé analýze kódu  

### 🤖 `agent/`
**Účel:** Implementace AI agenta  
**Obsah:** LangGraph orchestrace, tools, state management  
**Technologie:** Python, LangChain, LangGraph  

### 🧪 `test_cases/`
**Účel:** Testovací datová sada  
**Struktura:** 
- `vulnerable/` - kódy s úmyslnými chybami
- `clean/` - bezpečné kódy (kontrola false positive)
**Jazyky:** Python, PHP, JavaScript, C++, SQL  

### 📊 `results/`
**Účel:** Výstupy testování a metriky  
**Očekávaný obsah:** `evaluation.csv`, metriky přesnosti  
**Status:** Prázdná (připraveno pro budoucí použití)  

### 🔧 `scripts/`
**Účel:** Pomocné skripty pro instalaci a spuštění  
**Obsah:**
- `install.ps1` - instalace závislostí
- `run-server.ps1` - spuštění Gradio serveru  

### 📚 `docs/`
**Účel:** Dokumentace projektu  
**Pro koho:** Vývojáři, uživatelé  
**Typy dokumentů:**
- Návody (START-HERE, SETUP)
- Dokumentace architektury (STEERING-INTEGRATION, DATA-FLOW)
- Historie (CHANGELOG, REORGANIZATION)
- Specifikace (specs/)  

### ⚙️ `.kiro/`
**Účel:** Konfigurace Kiro IDE  
**Pro koho:** Kiro IDE  
**DŮLEŽITÉ:** Tato složka NEOVLIVŇUJE CODEfender agenta  

---

## 🔄 Tok dat v projektu

```
                        Uživatel
                           |
                           | nahraje soubor
                           v
                    app_gradio.py
                           |
                           | předá agentovi
                           v
                    agent/graph.py
                           |
            ┌──────────────┼──────────────┐
            v              v              v
    steering_loader.py  static_      llm_review.py
    (načte config/)     analysis.py
            |              |              |
            v              v              v
    System prompt      SAST nálezy    LLM analýza
            |              |              |
            └──────────────┴──────────────┘
                           |
                           v
                  Vygenerovaný report
                           |
                           | zobrazí
                           v
                    app_gradio.py
                           |
                           | zobrazí
                           v
                        Uživatel
```

---

## 📋 Separace odpovědností

| Složka | Runtime | Dokumentace | IDE Config |
|--------|---------|-------------|------------|
| `config/` | ✅ | ❌ | ❌ |
| `agent/` | ✅ | ❌ | ❌ |
| `docs/` | ❌ | ✅ | ❌ |
| `.kiro/` | ❌ | ❌ | ✅ |

---

## 🧩 Závislosti mezi složkami

```
app_gradio.py
    ↓
agent/graph.py
    ↓
    ├── agent/steering_loader.py → config/steering/
    ├── agent/tools/static_analysis.py
    └── agent/tools/llm_review.py → config/steering/
```

**Klíčové závislosti:**
- `agent/graph.py` → `agent/steering_loader.py`
- `agent/steering_loader.py` → `config/steering/*.md`
- `agent/tools/llm_review.py` → `agent/steering_loader.py`

**Žádná závislost na:**
- `.kiro/` (nezávislé na Kiro IDE)
- `docs/specs/` (dokumentace, ne runtime)

---

## 🔍 Hledání souborů

### "Kde je konfigurace agenta?"
→ `config/steering/`

### "Kde je dokumentace požadavků?"
→ `docs/specs/security-web-agent/requirements.md`

### "Kde je implementace agenta?"
→ `agent/graph.py`, `agent/state.py`

### "Kde jsou testovací soubory?"
→ `test_cases/vulnerable/` a `test_cases/clean/`

### "Kde se ukládají výsledky?"
→ `results/` (aktuálně prázdná)

### "Kde jsou Kiro IDE nastavení?"
→ `.kiro/` (nezávislá složka)

---

## 🎓 Konvence

### Pojmenování souborů:
- **Python:** `snake_case.py` (např. `steering_loader.py`)
- **Markdown:** `kebab-case.md` (např. `output-format.md`)
- **Scripts:** `kebab-case.ps1` (např. `run-server.ps1`)

### Pojmenování složek:
- **Všechny:** `lowercase` (např. `test_cases`, `config`)
- **Výjimka:** `.kiro` (s tečkou pro IDE)

### Struktura steering files:
- **Frontmatter:** Volitelný (původně pro Kiro IDE)
- **Formát:** Markdown
- **Encoding:** UTF-8

---

## 🚀 Rychlá orientace

**Jsem vývojář a chci:**

| Úkol | Kde hledat |
|------|-----------|
| Změnit chování agenta | `config/steering/` |
| Implementovat nový tool | `agent/tools/` |
| Přidat test case | `test_cases/vulnerable/` nebo `test_cases/clean/` |
| Aktualizovat dokumentaci | `docs/` |
| Přidat Kiro hook | `.kiro/hooks/` |
| Změnit UI | `app_gradio.py` |

**Jsem uživatel a chci:**

| Úkol | Kde hledat |
|------|-----------|
| Naučit se používat CODEfender | `docs/START-HERE.md` |
| Rychle nastavit | `docs/SETUP.md` |
| Pochopit jak funguje agent | `docs/STEERING-INTEGRATION.md` |
| Vidět co se změnilo | `docs/CHANGELOG.md` |

---

**Poslední aktualizace:** Verze 2.2 (2026-08-09)  
**Status:** ✅ Aktuální
