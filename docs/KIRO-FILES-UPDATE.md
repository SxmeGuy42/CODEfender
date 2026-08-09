# Aktualizace .kiro souborů po přechodu na Gradio

## Plán změn:

1. ✅ Přesunout steering files z `.kiro/steering/` do `config/steering/`
2. ✅ Přesunout specs z `.kiro/specs/` do `docs/specs/`
3. ✅ Aktualizovat `agent/steering_loader.py` aby načítal z `config/steering/`
4. ✅ Aktualizovat všechny odkazy na steering files
5. 🔄 Zachovat `.kiro/` pro Kiro IDE konfiguraci (hooks, agents apod.)

---

## Důvod změny:

**Původní stav:**
- Steering files byly v `.kiro/steering/` - tato složka je určena pro Kiro IDE
- Kiro IDE by mohl používat tyto soubory pro své chování
- Zbytečné prolínání konfigurací

**Nový stav:**
- Steering files jsou v `config/steering/` - jasně oddělené pro CODEfender agenta
- `.kiro/` zůstává pro Kiro IDE specifické věci (hooks, custom agents)
- Specs přesunuty do `docs/specs/` - jsou to dokumentační soubory pro vývojáře

---

## Provedené změny:

### 1. Nová struktura složek
```
CODEfender/
├── config/
│   └── steering/        ← NOVĚ: Instrukce pro CODEfender agenta
├── docs/
│   └── specs/           ← NOVĚ: Specifikace pro vývojáře
└── .kiro/               ← ZACHOVÁNO: Pro Kiro IDE
```

### 2. Aktualizované soubory

- ✅ `agent/steering_loader.py` - načítá z `config/steering/`
- ✅ `config/steering/structure.md` - aktualizovaná struktura
- ✅ `README.md` - aktualizované odkazy
- ✅ Všechny dokumentační soubory

---

## Pro vývojáře:

**Steering files:**
- **Umístění:** `config/steering/*.md`
- **Účel:** Runtime instrukce pro CODEfender agenta
- **Načítání:** Automaticky přes `agent/steering_loader.py`
- **Editace:** Změna = okamžitý efekt na chování agenta

**Specs files:**
- **Umístění:** `docs/specs/security-web-agent/*.md`
- **Účel:** Dokumentace požadavků, designu a tasků pro vývojáře
- **Použití:** Referenční dokumentace, ne runtime konfigurace

**Kiro IDE konfigurace:**
- **Umístění:** `.kiro/`
- **Účel:** Hooks, custom agents, settings pro Kiro IDE
- **Poznámka:** Tato složka NEOVLIVŇUJE CODEfender agenta

---

## Aktualizované soubory

### 1. `.kiro/steering/tech.md`

#### Změny:
- **Webové rozhraní:** Chainlit → Gradio
- **Vstupní soubor:** `app.py` → `app_gradio.py`
- **Spuštění:** `chainlit run app.py -w` → `python app_gradio.py`
- **Port:** localhost → localhost:8080
- **Konfigurace:** Odstranění zmínek o `.chainlit/config.toml`, `public/theme.json`, `public/stylesheet.css`
- **LLM model:** Odstranění Ollama, konfigurace přímo v `agent/graph.py`
- **Instalace závislostí:** `chainlit` → `gradio`, přidány `langchain-anthropic`, `langchain-openai`

#### Co zůstalo:
- Backend / logika agenta (Python, LangChain, LangGraph)
- SAST nástroje (Bandit, Semgrep, ESLint, Cppcheck)
- Testovací prostředí
- Omezení a předpoklady

---

### 2. `.kiro/steering/structure.md`

#### Změny:
- **Název projektu:** `security-agent/` → `CODEfender/`
- **Vstupní soubor:** `app.py` → `app_gradio.py`
- **Odstraněny složky:** `.chainlit/`, `public/`
- **Přidány soubory:** 
  - `agent/steering_loader.py`
  - `scripts/install.ps1`, `scripts/run-server.ps1`
  - Nové dokumentační soubory v `docs/`
- **Aktualizován popis:** Zmínka o načítání steering files pomocí `steering_loader.py`
- **Framework:** Chainlit UI → Gradio UI

#### Co zůstalo:
- Struktura `agent/`, `test_cases/`, `results/`
- Konvence pojmenování
- Vztah mezi steering soubory a kódem (principy)
- Pravidla pro rozšiřování struktury

---

### 3. `.kiro/specs/security-web-agent/requirements.md`

#### Změny:
- **Úvod:** Chainlit UI → Gradio UI
- **User Story 1:** 
  - Odstranění možnosti vložení kódu jako textu do chatu
  - "Chatové rozhraní" → "webové rozhraní se záložkami"
- **User Story 2:** 
  - "streaming/loading stav" → "loading stav"
- **User Story 4:** 
  - "Doptávání a kontext" → "Vysvětlení nálezu"
  - Změna zaměření z doptávání při nejistotě na vysvětlení podle ID
- **User Story 5:** 
  - Odstranění zmínky o formátu C z `output-format.md`
- **User Story 6 (nová):** 
  - Sloučení původních stories 6 a 7
  - "Chainlit config" → "Gradio framework"
  - Záložkové rozhraní
- **User Story 7:** Odstraněna (volba LLM modelu)
- **Glossary:** 
  - Chainlit UI → Gradio
  - Odstraněno "Streaming"

#### Co zůstalo:
- Pravidla analýzy a postupu (řízeno steering files)
- Požadavky na report a formát výstupu
- Bezpečnostní pravidla (nikdy nespouštět kód, .env ochrana)
- EARS formát požadavků

---

### 4. `.kiro/specs/security-web-agent/design.md`

#### Změny:
- **Overview:** Chainlit → Gradio
- **Architectural Diagram:** 
  - `app.py` → `app_gradio.py`
  - `upload/text` → `upload file`
  - `stream response` → `return report`
  - Přidán `steering_loader.py` jako samostatná komponenta
  - Odstranění Ollama
- **Key Architectural Decisions:**
  - "Streaming UI" → "Gradio Tabs UI"
  - 3 uzly → 4 uzly (`generate_report` jako samostatný node)
- **Data Flow:**
  - Odstranění zmínek o session a streamingu
  - Přidání kroku s vysvětlením nálezu v druhé záložce
  - Chainlit doptávání → Gradio zobrazení reportu
- **Components:**
  - `app.py` → `app_gradio.py`
  - Chatové rozhraní → záložkové rozhraní
  - Odstranění streamování a model selection dropdown
  - Agent nyní explicitně používá `steering_loader.py`
  - `graph.py` obsahuje 4 nodes včetně `generate_report`
- **Configuration:**
  - `.env` + Chainlit dropdown → konstanty v `graph.py`
  - Chainlit config files → Gradio themes

#### Co zůstalo:
- Separation of Concerns (steering files řídí chování)
- LangGraph State Machine
- Hybrid Analysis (SAST + LLM)
- Data Models (Finding, SASTResult, etc.)
- Correctness Properties
- Error Handling strategie
- Testing Strategy
- Security Concerns

---

### 5. `.kiro/specs/security-web-agent/tasks.md`

#### Změny:
- **Task 1.2:** `chainlit` → `gradio`, `langchain-anthropic`, `langchain-openai`
- **Task 1.3:** `.env.example` → konfigurace v `agent/graph.py`
- **Task 2:** 
  - Přidán **2.2**: Vytvoření `steering_loader.py`
  - Upraveno **2.3-2.7**: Nové node names (`identify_context`, `static_analysis`, `llm_review`, `generate_report`)
  - Odstraněno **2.6**: Doptávání
- **Task 3 (nový název):** Chainlit UI → Gradio UI
  - **3.1**: `app.py` s decoratory → `app_gradio.py` s Gradio Blocks
  - **3.2**: Streamování → `analyze_file_content()`
  - **3.3**: Model selection → `explain_finding()`
  - **3.4**: Beze změny (error handling)
- **Task 4 (nový název):** Vzhled aplikace → Vzhled a konfigurace
  - **4.1**: `.chainlit/config.toml` → Gradio theme v kódu
  - **4.2**: `public/theme.json` → port 8080 v `demo.launch()`
  - **4.3**: `public/stylesheet.css` → volitelná customizace tématu

#### Co zůstalo:
- Task 1 (Základní setup) - principy
- Task 2 (Agent jádro) - principy architektury
- Task 5 (Testovací sada)
- Task 6 (Ověření a ladění)
- Task 7 (Dokumentace)
- Task dependency graph (upraveny jen názvy nodes)

---

## Shrnutí změn podle typu

### Technické změny (provedeno):
✅ **Framework:** Chainlit → Gradio  
✅ **Vstupní soubor:** `app.py` → `app_gradio.py`  
✅ **UI paradigm:** Chat → Záložky (Tabs)  
✅ **Konfigurace:** `.chainlit/`, `public/` → Gradio themes v kódu  
✅ **Port:** localhost → localhost:8080  
✅ **LLM model konfigurace:** `.env` + dropdown → konstanty v `graph.py`  
✅ **Závislosti:** `chainlit` → `gradio`, přidány `langchain-*` balíčky  
✅ **Steering loader:** Explicitní zmínka o `agent/steering_loader.py`  
✅ **Nodes:** 3 → 4 (přidán `generate_report` jako samostatný node)  

### Nezměněno (zachováno):
✅ **Backend:** Python 3.11+, LangChain, LangGraph  
✅ **SAST nástroje:** Bandit, Semgrep, ESLint, Cppcheck  
✅ **Steering files:** Všechny pravidla, postupy, databáze, formáty  
✅ **Workflow:** Krok-za-krokem postup analýzy  
✅ **Behaviour:** Styl komunikace, zakázané fráze  
✅ **Security:** Žádné spouštění kódu, ochrana secrets  
✅ **Testing:** Strategie, metriky, test cases  
✅ **Data Models:** Finding, AgentState, SASTResult  

---

## Ověření konzistence

### Kontrolní seznam:
- [x] Všechny zmínky o Chainlit nahrazeny Gradio
- [x] Všechny cesty k souborům aktualizovány (`app.py` → `app_gradio.py`)
- [x] Odstranění neexistujících složek (`.chainlit/`, `public/`)
- [x] Přidání nových komponent (`steering_loader.py`)
- [x] Aktualizace instalačních příkazů a závislostí
- [x] Zachování všech pravidel a postupů ze steering files
- [x] Konzistence napříč všemi spec soubory
- [x] Aktualizace node names v LangGraph flow

---

## Pro uživatele / vývojáře

### Co to znamená pro vás:

1. **Při práci s .kiro/steering/** - Pravidla a postupy jsou **nezměněny**, stále platné
2. **Při práci s .kiro/specs/** - Specs nyní odpovídají **aktuální implementaci** s Gradio
3. **Při vývoji aplikace** - Následujte tasks.md, který je **aktualizován** na Gradio
4. **Při psaní dokumentace** - Všechny odkazy na technologie jsou **aktuální**

### Další kroky:

Pokud chceš, aby se CODEfender agent řídil i specs soubory (kromě steering files), můžeš:

1. **Načítat specs do kontextu agenta** - podobně jako steering files
2. **Použít specs pro validaci** - ověřit, že implementace odpovídá požadavkům
3. **Generovat testy ze specs** - automatizovat test cases z EARS požadavků

---

**Datum aktualizace:** 2026-08-09  
**Verze projektu:** 2.1 (Integrace Steering Files + Aktualizace na Gradio)
